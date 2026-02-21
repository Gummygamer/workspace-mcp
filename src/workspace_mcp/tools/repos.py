from __future__ import annotations

import subprocess
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from workspace_mcp.config import Config


def _run_git(cwd: Path, *args: str) -> str:
    """Run a git command and return stdout, or an error string."""
    try:
        result = subprocess.run(
            ["git", *args],
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=15,
        )
        return result.stdout.strip()
    except FileNotFoundError:
        return "Error: git is not installed."
    except subprocess.TimeoutExpired:
        return "Error: git command timed out."


def _find_repos(directories: list[Path]) -> list[Path]:
    """Find git repositories (directories containing .git) one level deep."""
    repos: list[Path] = []
    for d in directories:
        if not d.exists():
            continue
        # Check if the directory itself is a repo
        if (d / ".git").exists():
            repos.append(d)
        # Check subdirectories
        try:
            for child in sorted(d.iterdir()):
                if child.is_dir() and (child / ".git").exists():
                    repos.append(child)
        except PermissionError:
            continue
    return repos


def register(mcp: FastMCP, config: Config) -> None:
    repo_dirs = config.repos.directories

    @mcp.tool()
    def list_repos() -> str:
        """List all detected git repositories with name, path, current branch, and last commit."""
        repos = _find_repos(repo_dirs)
        if not repos:
            return "No git repositories found in the configured directories."

        parts: list[str] = []
        for repo in repos:
            branch = _run_git(repo, "rev-parse", "--abbrev-ref", "HEAD")
            last_commit = _run_git(repo, "log", "-1", "--oneline")
            parts.append(
                f"- **{repo.name}**\n"
                f"  Path: {repo}\n"
                f"  Branch: {branch}\n"
                f"  Last commit: {last_commit}"
            )
        return "\n".join(parts)

    @mcp.tool()
    def repo_summary(repo_path: str) -> str:
        """Get a summary of a git repository including directory tree, recent commits, and status.

        Args:
            repo_path: Absolute path to the git repository root.
        """
        rp = Path(repo_path).expanduser().resolve()
        if not rp.exists() or not (rp / ".git").exists():
            return f"Error: {repo_path} is not a valid git repository."

        sections: list[str] = []

        # Recent commits
        log = _run_git(rp, "log", "--oneline", "-10")
        sections.append(f"## Recent Commits\n```\n{log}\n```")

        # Modified / untracked files
        status = _run_git(rp, "status", "--short")
        sections.append(f"## Working Tree Status\n```\n{status or '(clean)'}\n```")

        # Directory tree (respect .gitignore via git ls-files)
        tracked = _run_git(rp, "ls-files")
        if tracked:
            # Limit output to first 100 lines
            lines = tracked.splitlines()
            tree_str = "\n".join(lines[:100])
            if len(lines) > 100:
                tree_str += f"\n... and {len(lines) - 100} more files"
            sections.append(f"## Tracked Files\n```\n{tree_str}\n```")

        return "\n\n".join(sections)

    @mcp.tool()
    def search_code(pattern: str, repo_path: str | None = None) -> str:
        """Search across repositories for a string pattern.

        Uses ripgrep (rg) if available, falling back to Python regex search.

        Args:
            pattern: Search pattern (string or regex).
            repo_path: Optional specific repo path to search. If omitted, searches all repos.
        """
        if repo_path:
            repos = [Path(repo_path).expanduser().resolve()]
        else:
            repos = _find_repos(repo_dirs)

        if not repos:
            return "No repositories found to search."

        # Try ripgrep first
        all_results: list[str] = []
        for rp in repos:
            if not rp.exists():
                continue
            try:
                result = subprocess.run(
                    ["rg", "--no-heading", "--line-number", "--max-count", "50", pattern],
                    cwd=rp,
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
                if result.stdout.strip():
                    all_results.append(f"## {rp.name}\n```\n{result.stdout.strip()}\n```")
            except FileNotFoundError:
                # ripgrep not available — fall back to Python
                all_results.extend(_python_search(rp, pattern))
                break
            except subprocess.TimeoutExpired:
                all_results.append(f"## {rp.name}\nSearch timed out.")

        if not all_results:
            return f"No results found for pattern: {pattern}"
        return "\n\n".join(all_results)


def _python_search(repo: Path, pattern: str) -> list[str]:
    """Fallback text search using Python."""
    import re

    results: list[str] = []
    try:
        compiled = re.compile(pattern, re.IGNORECASE)
    except re.error:
        return [f"Invalid regex pattern: {pattern}"]

    match_lines: list[str] = []
    count = 0
    for fp in repo.rglob("*"):
        if count >= 50:
            break
        if not fp.is_file() or fp.stat().st_size > 1_000_000:
            continue
        # Skip hidden and common non-code dirs
        parts = fp.relative_to(repo).parts
        if any(p.startswith(".") or p in {"node_modules", "__pycache__", "venv"} for p in parts):
            continue
        try:
            text = fp.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for i, line in enumerate(text.splitlines(), 1):
            if compiled.search(line):
                rel = fp.relative_to(repo)
                match_lines.append(f"{rel}:{i}:{line.rstrip()}")
                count += 1
                if count >= 50:
                    break

    if match_lines:
        results.append(f"## {repo.name}\n```\n" + "\n".join(match_lines) + "\n```")
    return results
