from __future__ import annotations

import mimetypes
from datetime import datetime, timezone
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from workspace_mcp.config import Config
from workspace_mcp.utils import is_text_file, validate_path


def register(mcp: FastMCP, config: Config) -> None:
    allowed_roots = config.security.allowed_roots
    max_read = config.security.max_file_read_bytes

    @mcp.tool()
    def browse_directory(path: str) -> str:
        """List files and directories at a given path with metadata (size, modified date, type).

        Args:
            path: Absolute path to the directory to browse.
        """
        target = Path(path).expanduser()
        try:
            resolved = validate_path(target, allowed_roots)
        except ValueError as e:
            return str(e)

        if not resolved.exists():
            return f"Directory does not exist: {path}"
        if not resolved.is_dir():
            return f"Not a directory: {path}"

        entries: list[str] = []
        try:
            children = sorted(resolved.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))
        except PermissionError:
            return f"Permission denied: {path}"

        for child in children:
            try:
                stat = child.stat()
                mtime = datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).strftime(
                    "%Y-%m-%d %H:%M"
                )
                if child.is_dir():
                    entries.append(f"  [DIR]  {child.name}/  (modified: {mtime})")
                else:
                    size = _human_size(stat.st_size)
                    entries.append(f"  [FILE] {child.name}  ({size}, modified: {mtime})")
            except OSError:
                entries.append(f"  [?]    {child.name}  (unable to read metadata)")

        if not entries:
            return f"Directory is empty: {path}"
        header = f"Contents of {resolved}:\n"
        return header + "\n".join(entries)

    @mcp.tool()
    def read_file(path: str) -> str:
        """Read and return the content of a text file.

        Binary files are rejected. Files larger than the configured limit are truncated.

        Args:
            path: Absolute path to the file to read.
        """
        target = Path(path).expanduser()
        try:
            resolved = validate_path(target, allowed_roots)
        except ValueError as e:
            return str(e)

        if not resolved.exists():
            return f"File does not exist: {path}"
        if not resolved.is_file():
            return f"Not a file: {path}"
        if not is_text_file(resolved):
            return f"Cannot read binary file: {path}"

        size = resolved.stat().st_size
        if size > max_read:
            # Read up to the limit
            try:
                content = resolved.read_bytes()[:max_read].decode("utf-8", errors="replace")
                return f"(truncated to {_human_size(max_read)} of {_human_size(size)})\n\n{content}"
            except OSError as e:
                return f"Error reading file: {e}"
        try:
            return resolved.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            return f"Cannot decode file as UTF-8: {path}"
        except OSError as e:
            return f"Error reading file: {e}"

    @mcp.tool()
    def file_info(path: str) -> str:
        """Return detailed metadata about a file (size, dates, MIME type, line count).

        Args:
            path: Absolute path to the file.
        """
        target = Path(path).expanduser()
        try:
            resolved = validate_path(target, allowed_roots)
        except ValueError as e:
            return str(e)

        if not resolved.exists():
            return f"Path does not exist: {path}"

        stat = resolved.stat()
        mtime = datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).strftime(
            "%Y-%m-%d %H:%M:%S UTC"
        )
        ctime = datetime.fromtimestamp(stat.st_ctime, tz=timezone.utc).strftime(
            "%Y-%m-%d %H:%M:%S UTC"
        )
        mime, _ = mimetypes.guess_type(str(resolved))

        info_parts = [
            f"**Path:** {resolved}",
            f"**Type:** {'directory' if resolved.is_dir() else 'file'}",
            f"**Size:** {_human_size(stat.st_size)}",
            f"**Modified:** {mtime}",
            f"**Created:** {ctime}",
            f"**MIME type:** {mime or 'unknown'}",
        ]

        if resolved.is_file() and is_text_file(resolved):
            try:
                line_count = sum(1 for _ in open(resolved, encoding="utf-8", errors="replace"))
                info_parts.append(f"**Line count:** {line_count}")
            except OSError:
                pass

        return "\n".join(info_parts)


def _human_size(nbytes: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if nbytes < 1024:
            return f"{nbytes:.1f} {unit}" if unit != "B" else f"{nbytes} B"
        nbytes /= 1024
    return f"{nbytes:.1f} TB"
