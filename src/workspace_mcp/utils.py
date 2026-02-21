from __future__ import annotations

import mimetypes
from pathlib import Path


def validate_path(target: Path, allowed_roots: list[Path]) -> Path:
    """Resolve *target* and verify it lives under one of *allowed_roots*.

    Returns the resolved path on success; raises ValueError on traversal attempts.
    """
    resolved = target.expanduser().resolve()
    for root in allowed_roots:
        root_resolved = root.expanduser().resolve()
        if resolved == root_resolved or str(resolved).startswith(str(root_resolved) + "/"):
            return resolved
    raise ValueError(
        f"Access denied: {resolved} is outside the allowed directories "
        f"({', '.join(str(r) for r in allowed_roots)})"
    )


def is_text_file(path: Path) -> bool:
    """Heuristic check for whether a file is likely a text file."""
    mime, _ = mimetypes.guess_type(str(path))
    if mime is not None:
        return mime.startswith("text/") or mime in {
            "application/json",
            "application/xml",
            "application/javascript",
            "application/x-yaml",
            "application/toml",
            "application/x-sh",
        }
    # Fall back to trying to read a small chunk
    try:
        with open(path, "rb") as f:
            chunk = f.read(8192)
        chunk.decode("utf-8")
        return True
    except (UnicodeDecodeError, OSError):
        return False


def search_text(content: str, query: str, context_lines: int = 3) -> list[dict]:
    """Search *content* for *query* (case-insensitive) and return matches with context.

    Each match dict contains: line_number, matched_line, context (surrounding lines).
    """
    lines = content.splitlines()
    query_lower = query.lower()
    results: list[dict] = []

    for i, line in enumerate(lines):
        if query_lower in line.lower():
            start = max(0, i - context_lines)
            end = min(len(lines), i + context_lines + 1)
            results.append(
                {
                    "line_number": i + 1,
                    "matched_line": line,
                    "context": "\n".join(lines[start:end]),
                }
            )

    return results
