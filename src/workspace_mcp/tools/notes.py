from __future__ import annotations

from collections import Counter
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from workspace_mcp.config import Config
from workspace_mcp.utils import search_text


def register(mcp: FastMCP, config: Config) -> None:
    notes_dir = config.notes.directory

    @mcp.resource("notes://list")
    def list_notes() -> str:
        """List all markdown files in the notes directory (recursively)."""
        if not notes_dir.exists():
            return f"Notes directory does not exist: {notes_dir}"
        files = sorted(notes_dir.rglob("*.md"))
        if not files:
            return "No markdown files found."
        return "\n".join(str(f.relative_to(notes_dir)) for f in files)

    @mcp.tool()
    def search_notes(query: str) -> str:
        """Search across all markdown notes for a query string.

        Returns matching filenames, matched lines with surrounding context (±3 lines),
        and results ranked by relevance (term frequency).
        """
        if not notes_dir.exists():
            return f"Notes directory does not exist: {notes_dir}"

        files = list(notes_dir.rglob("*.md"))
        if not files:
            return "No markdown files found."

        file_results: list[tuple[int, str, list[dict]]] = []

        for fp in files:
            try:
                content = fp.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue

            matches = search_text(content, query)
            if matches:
                # Simple relevance: count of query occurrences (case-insensitive)
                freq = content.lower().count(query.lower())
                rel_path = str(fp.relative_to(notes_dir))
                file_results.append((freq, rel_path, matches))

        if not file_results:
            return f"No results found for: {query}"

        # Sort by frequency descending
        file_results.sort(key=lambda x: x[0], reverse=True)

        parts: list[str] = []
        for freq, rel_path, matches in file_results:
            parts.append(f"## {rel_path} (relevance: {freq})")
            for m in matches:
                parts.append(f"Line {m['line_number']}:")
                parts.append(m["context"])
                parts.append("")
        return "\n".join(parts)

    @mcp.tool()
    def read_note(path: str) -> str:
        """Read the full content of a markdown note.

        Args:
            path: Relative file path within the notes directory.
        """
        target = (notes_dir / path).resolve()
        # Ensure the target is inside the notes directory
        if not str(target).startswith(str(notes_dir.resolve())):
            return "Error: path traversal outside notes directory is not allowed."
        if not target.exists():
            return f"Note not found: {path}"
        try:
            return target.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as e:
            return f"Error reading note: {e}"

    @mcp.tool()
    def create_note(title: str, content: str) -> str:
        """Create a new markdown note.

        Args:
            title: Note title (used as filename, spaces replaced with dashes).
            content: Markdown content for the note body.
        """
        safe_name = title.strip().replace(" ", "-").replace("/", "-")
        if not safe_name:
            return "Error: title cannot be empty."
        filename = f"{safe_name}.md"
        target = (notes_dir / filename).resolve()
        if not str(target).startswith(str(notes_dir.resolve())):
            return "Error: invalid title (path traversal detected)."

        notes_dir.mkdir(parents=True, exist_ok=True)

        if target.exists():
            return f"Error: a note named '{filename}' already exists."

        body = f"# {title}\n\n{content}\n"
        target.write_text(body, encoding="utf-8")
        return f"Created note: {filename}"
