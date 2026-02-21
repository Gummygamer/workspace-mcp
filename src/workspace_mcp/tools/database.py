from __future__ import annotations

import re
import sqlite3
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from workspace_mcp.config import Config

_SELECT_RE = re.compile(r"^\s*SELECT\b", re.IGNORECASE)
_DANGEROUS_RE = re.compile(
    r"^\s*(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|REPLACE|ATTACH|DETACH|PRAGMA\s+\w+\s*=)\b",
    re.IGNORECASE,
)


def _get_conn(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    return conn


def register(mcp: FastMCP, config: Config) -> None:
    db_path = config.database.path

    @mcp.tool()
    def list_tables() -> str:
        """List all tables in the SQLite database with their schemas."""
        if not db_path.exists():
            return f"Database file does not exist: {db_path}"

        conn = _get_conn(db_path)
        try:
            tables = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
            ).fetchall()
            if not tables:
                return "No tables found in the database."

            parts: list[str] = []
            for (name,) in tables:
                schema = conn.execute(
                    f"SELECT sql FROM sqlite_master WHERE name=?", (name,)
                ).fetchone()
                parts.append(f"### {name}\n```sql\n{schema[0]}\n```")
            return "\n\n".join(parts)
        finally:
            conn.close()

    @mcp.tool()
    def query_db(sql: str) -> str:
        """Execute a read-only SQL query (SELECT only) and return results.

        Non-SELECT statements are rejected for safety.

        Args:
            sql: A SELECT SQL query to execute.
        """
        if not db_path.exists():
            return f"Database file does not exist: {db_path}"

        if _DANGEROUS_RE.match(sql):
            return "Error: only SELECT queries are allowed. Write operations are blocked."
        if not _SELECT_RE.match(sql):
            return "Error: only SELECT queries are allowed."

        conn = _get_conn(db_path)
        try:
            cursor = conn.execute(sql)
            rows = cursor.fetchall()
            if not rows:
                return "Query returned no results."
            columns = [desc[0] for desc in cursor.description]
            result_dicts = [dict(zip(columns, row)) for row in rows]

            # Format as a readable table
            parts: list[str] = [f"**{len(result_dicts)} row(s) returned**\n"]
            parts.append("| " + " | ".join(columns) + " |")
            parts.append("| " + " | ".join("---" for _ in columns) + " |")
            for rd in result_dicts[:100]:  # Limit to 100 rows
                parts.append("| " + " | ".join(str(rd[c]) for c in columns) + " |")
            if len(result_dicts) > 100:
                parts.append(f"\n... truncated ({len(result_dicts)} total rows)")
            return "\n".join(parts)
        except sqlite3.Error as e:
            return f"SQL error: {e}"
        finally:
            conn.close()

    @mcp.tool()
    def describe_table(table_name: str) -> str:
        """Describe a database table: columns, types, row count, and a 5-row sample.

        Args:
            table_name: Name of the table to describe.
        """
        if not db_path.exists():
            return f"Database file does not exist: {db_path}"

        # Sanitize table name to prevent injection
        if not re.match(r"^[a-zA-Z_][a-zA-Z0-9_]*$", table_name):
            return "Error: invalid table name."

        conn = _get_conn(db_path)
        try:
            # Check table exists
            exists = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
                (table_name,),
            ).fetchone()
            if not exists:
                return f"Table '{table_name}' does not exist."

            # Column info
            cols = conn.execute(f"PRAGMA table_info({table_name})").fetchall()
            col_info = "\n".join(
                f"  - {row['name']} ({row['type'] or 'ANY'})"
                + (" PRIMARY KEY" if row["pk"] else "")
                for row in cols
            )

            # Row count
            count = conn.execute(f"SELECT COUNT(*) FROM [{table_name}]").fetchone()[0]

            # Sample rows
            sample_rows = conn.execute(f"SELECT * FROM [{table_name}] LIMIT 5").fetchall()
            if sample_rows:
                columns = [desc[0] for desc in conn.execute(f"SELECT * FROM [{table_name}] LIMIT 0").description]
                sample_lines = ["| " + " | ".join(columns) + " |"]
                sample_lines.append("| " + " | ".join("---" for _ in columns) + " |")
                for row in sample_rows:
                    sample_lines.append("| " + " | ".join(str(v) for v in row) + " |")
                sample_str = "\n".join(sample_lines)
            else:
                sample_str = "(empty table)"

            return (
                f"## {table_name}\n\n"
                f"**Columns:**\n{col_info}\n\n"
                f"**Row count:** {count}\n\n"
                f"**Sample (up to 5 rows):**\n{sample_str}"
            )
        except sqlite3.Error as e:
            return f"SQL error: {e}"
        finally:
            conn.close()
