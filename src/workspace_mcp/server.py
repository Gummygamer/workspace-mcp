from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from workspace_mcp.config import load_config
from workspace_mcp.tools import database, filesystem, notes, repos, scratch


def create_server() -> FastMCP:
    """Create and configure the workspace MCP server."""
    config = load_config()

    mcp = FastMCP(
        "workspace-mcp",
        instructions=(
            "Personal workspace MCP server providing access to local notes, "
            "git repositories, a SQLite database, the file system, and a scratch pad."
        ),
    )

    notes.register(mcp, config)
    repos.register(mcp, config)
    database.register(mcp, config)
    filesystem.register(mcp, config)
    scratch.register(mcp, config)

    return mcp


def main() -> None:
    server = create_server()
    server.run()


if __name__ == "__main__":
    main()
