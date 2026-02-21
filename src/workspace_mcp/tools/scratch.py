from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from workspace_mcp.config import Config


def register(mcp: FastMCP, config: Config) -> None:
    scratch_path = config.scratch.path

    @mcp.tool()
    def capture(text: str) -> str:
        """Append a timestamped entry to the scratch pad.

        Args:
            text: The text to capture.
        """
        scratch_path.parent.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now(tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        entry = f"\n---\n**{timestamp}**\n\n{text}\n"

        if not scratch_path.exists():
            scratch_path.write_text(f"# Scratch Pad\n{entry}", encoding="utf-8")
        else:
            with open(scratch_path, "a", encoding="utf-8") as f:
                f.write(entry)

        return f"Captured at {timestamp}."

    @mcp.tool()
    def read_scratch() -> str:
        """Return the current contents of the scratch pad."""
        if not scratch_path.exists():
            return "Scratch pad is empty (file does not exist yet)."
        content = scratch_path.read_text(encoding="utf-8")
        if not content.strip():
            return "Scratch pad is empty."
        return content

    @mcp.tool()
    def clear_scratch() -> str:
        """Archive the current scratch pad (rename with date suffix) and start fresh."""
        if not scratch_path.exists():
            return "Scratch pad is already empty."

        timestamp = datetime.now(tz=timezone.utc).strftime("%Y%m%d-%H%M%S")
        archive_name = scratch_path.with_name(
            f"{scratch_path.stem}-{timestamp}{scratch_path.suffix}"
        )
        scratch_path.rename(archive_name)
        return f"Archived scratch pad to {archive_name.name}. Scratch pad is now empty."
