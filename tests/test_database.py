import sqlite3
from pathlib import Path

import pytest

from workspace_mcp.config import Config, DatabaseConfig
from workspace_mcp.tools import database as db_mod


class FakeMCP:
    def __init__(self):
        self._tools: dict[str, callable] = {}

    def tool(self):
        def decorator(fn):
            self._tools[fn.__name__] = fn
            return fn
        return decorator

    def resource(self, uri: str):
        def decorator(fn):
            return fn
        return decorator


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    p = tmp_path / "test.db"
    conn = sqlite3.connect(str(p))
    conn.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT, email TEXT)")
    conn.execute("INSERT INTO users VALUES (1, 'Alice', 'alice@example.com')")
    conn.execute("INSERT INTO users VALUES (2, 'Bob', 'bob@example.com')")
    conn.execute("INSERT INTO users VALUES (3, 'Charlie', 'charlie@example.com')")
    conn.execute("CREATE TABLE orders (id INTEGER PRIMARY KEY, user_id INTEGER, amount REAL)")
    conn.execute("INSERT INTO orders VALUES (1, 1, 99.99)")
    conn.execute("INSERT INTO orders VALUES (2, 2, 49.50)")
    conn.commit()
    conn.close()
    return p


@pytest.fixture
def mcp_tools(db_path: Path):
    config = Config(database=DatabaseConfig(path=db_path))
    fake = FakeMCP()
    db_mod.register(fake, config)
    return fake


def test_list_tables(mcp_tools):
    result = mcp_tools._tools["list_tables"]()
    assert "orders" in result
    assert "users" in result


def test_query_db_select(mcp_tools):
    result = mcp_tools._tools["query_db"]("SELECT name, email FROM users WHERE id = 1")
    assert "Alice" in result
    assert "alice@example.com" in result


def test_query_db_all_rows(mcp_tools):
    result = mcp_tools._tools["query_db"]("SELECT * FROM users")
    assert "3 row(s)" in result
    assert "Alice" in result
    assert "Bob" in result
    assert "Charlie" in result


def test_query_db_rejects_insert(mcp_tools):
    result = mcp_tools._tools["query_db"]("INSERT INTO users VALUES (99, 'Evil', 'evil@bad.com')")
    assert "only SELECT" in result


def test_query_db_rejects_delete(mcp_tools):
    result = mcp_tools._tools["query_db"]("DELETE FROM users WHERE id = 1")
    assert "only SELECT" in result


def test_query_db_rejects_drop(mcp_tools):
    result = mcp_tools._tools["query_db"]("DROP TABLE users")
    assert "only SELECT" in result


def test_query_db_rejects_update(mcp_tools):
    result = mcp_tools._tools["query_db"]("UPDATE users SET name='Hacked' WHERE id=1")
    assert "only SELECT" in result


def test_query_db_rejects_alter(mcp_tools):
    result = mcp_tools._tools["query_db"]("ALTER TABLE users ADD COLUMN age INTEGER")
    assert "only SELECT" in result


def test_query_db_rejects_create(mcp_tools):
    result = mcp_tools._tools["query_db"]("CREATE TABLE evil (id INTEGER)")
    assert "only SELECT" in result


def test_query_db_rejects_attach(mcp_tools):
    result = mcp_tools._tools["query_db"]("ATTACH DATABASE ':memory:' AS evil")
    assert "only SELECT" in result


def test_describe_table(mcp_tools):
    result = mcp_tools._tools["describe_table"]("users")
    assert "users" in result
    assert "name" in result
    assert "email" in result
    assert "3" in result  # row count


def test_describe_table_invalid_name(mcp_tools):
    result = mcp_tools._tools["describe_table"]("users; DROP TABLE users")
    assert "invalid table name" in result.lower()


def test_describe_table_not_found(mcp_tools):
    result = mcp_tools._tools["describe_table"]("nonexistent")
    assert "does not exist" in result.lower()
