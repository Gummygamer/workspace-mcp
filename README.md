# workspace-mcp

A personal MCP (Model Context Protocol) server that turns your local files and tools into an AI-queryable workspace. Connect it to Claude Desktop, Claude Code, Cursor, or any MCP-compatible client and let the AI search your notes, browse repos, query databases, and more — all locally.

## Installation

### Using uv (recommended)

```bash
cd workspace-mcp
uv pip install -e .
```

### Using pip

```bash
cd workspace-mcp
pip install -e .
```

## Configuration

Copy the example config and edit it:

```bash
cp config.example.toml config.toml
```

Edit `config.toml` to match your system:

```toml
[notes]
directory = "~/notes"              # Where your markdown notes live

[repos]
directories = ["~/projects", "~/work"]  # Directories to scan for git repos

[database]
path = "~/workspace.db"            # SQLite database path

[scratch]
path = "~/workspace-scratch.md"    # Quick-capture scratch pad

[security]
allowed_roots = ["~"]              # Directories the file browser can access
max_file_read_bytes = 1048576      # Max file read size (1MB)
```

All settings have sensible defaults — the server works without a config file.

## Connecting to Clients

### Claude Desktop

Add to your `claude_desktop_config.json` (usually at `~/.config/claude/claude_desktop_config.json` on Linux or `~/Library/Application Support/Claude/claude_desktop_config.json` on macOS):

```json
{
  "mcpServers": {
    "workspace": {
      "command": "python",
      "args": ["-m", "workspace_mcp"],
      "cwd": "/path/to/workspace-mcp"
    }
  }
}
```

Or if using uv:

```json
{
  "mcpServers": {
    "workspace": {
      "command": "uv",
      "args": ["run", "workspace-mcp"],
      "cwd": "/path/to/workspace-mcp"
    }
  }
}
```

### Claude Code

```bash
claude mcp add workspace -- python -m workspace_mcp
```

Or with uv:

```bash
claude mcp add workspace -- uv run workspace-mcp
```

Make sure to run these from the `workspace-mcp` directory, or provide the full path.

### Cursor

Open Cursor settings and add an MCP server:

- **Name:** `workspace`
- **Command:** `python -m workspace_mcp`
- **Working directory:** `/path/to/workspace-mcp`

## Available Tools & Resources

### Resources

| Resource | Description |
|----------|-------------|
| `notes://list` | Lists all markdown files in your notes directory |

### Tools

| Tool | Description |
|------|-------------|
| `search_notes` | Full-text search across all markdown notes with relevance ranking |
| `read_note` | Read the full content of a specific note |
| `create_note` | Create a new markdown note with a title and content |
| `list_repos` | List all detected git repos with branch and last commit info |
| `repo_summary` | Get directory tree, recent commits, and status for a repo |
| `search_code` | Search across repos using ripgrep (or Python fallback) |
| `list_tables` | List all SQLite database tables with their schemas |
| `query_db` | Execute read-only SQL queries (SELECT only) |
| `describe_table` | Get column info, row count, and sample data for a table |
| `browse_directory` | List files and directories with metadata |
| `read_file` | Read text file contents (rejects binary, enforces size limit) |
| `file_info` | Get detailed file metadata (size, dates, MIME type, line count) |
| `capture` | Append a timestamped entry to the scratch pad |
| `read_scratch` | Read the current scratch pad contents |
| `clear_scratch` | Archive the scratch pad and start fresh |

## Try It Out

Once connected, try these prompts with your AI client:

- "Search my notes for anything about Python decorators"
- "List all my git repos and tell me which ones have uncommitted changes"
- "Show me the schema of my database and give me a summary of each table"
- "Browse my home directory and tell me what's there"
- "Read the README from my project at ~/projects/my-app"
- "Capture a quick note: remember to review the PR tomorrow"
- "Search my codebase for uses of `async def`"
- "What tables are in my database? Show me a sample from each one"
- "Create a new note called 'Meeting Notes' with today's agenda items"
- "Show me my scratch pad — what have I captured recently?"

## Running Tests

```bash
uv pip install pytest
pytest
```

## Security

- File access is restricted to configured `allowed_roots` directories
- SQL queries are limited to SELECT statements only
- Path traversal attacks are blocked
- Binary files are rejected from read operations
- File reads are capped at a configurable size limit
