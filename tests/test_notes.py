from pathlib import Path

import pytest

from workspace_mcp.config import Config, NotesConfig
from workspace_mcp.tools import notes as notes_mod


class FakeMCP:
    """Minimal stand-in that captures registered tools."""

    def __init__(self):
        self._tools: dict[str, callable] = {}
        self._resources: dict[str, callable] = {}

    def tool(self):
        def decorator(fn):
            self._tools[fn.__name__] = fn
            return fn
        return decorator

    def resource(self, uri: str):
        def decorator(fn):
            self._resources[uri] = fn
            return fn
        return decorator


@pytest.fixture
def notes_dir(tmp_path: Path) -> Path:
    d = tmp_path / "notes"
    d.mkdir()
    (d / "hello.md").write_text("# Hello\n\nThis is a test note about Python programming.\n")
    (d / "world.md").write_text("# World\n\nAnother note about travel and Python.\n")
    sub = d / "subdir"
    sub.mkdir()
    (sub / "nested.md").write_text("# Nested\n\nA deeply nested note.\n")
    return d


@pytest.fixture
def mcp_tools(notes_dir: Path):
    config = Config(notes=NotesConfig(directory=notes_dir))
    fake = FakeMCP()
    notes_mod.register(fake, config)
    return fake


def test_list_notes_resource(mcp_tools, notes_dir):
    result = mcp_tools._resources["notes://list"]()
    assert "hello.md" in result
    assert "world.md" in result
    assert "subdir/nested.md" in result


def test_search_notes_finds_matches(mcp_tools):
    result = mcp_tools._tools["search_notes"]("Python")
    assert "hello.md" in result
    assert "world.md" in result
    # "nested.md" should NOT appear (doesn't mention Python)
    assert "nested.md" not in result


def test_search_notes_no_results(mcp_tools):
    result = mcp_tools._tools["search_notes"]("nonexistent_term_xyz")
    assert "No results found" in result


def test_search_notes_relevance_ranking(mcp_tools, notes_dir):
    # Add a file with the term repeated many times
    (notes_dir / "frequent.md").write_text("Python Python Python Python Python\n")
    result = mcp_tools._tools["search_notes"]("Python")
    # "frequent.md" should appear first due to higher frequency
    idx_frequent = result.index("frequent.md")
    idx_hello = result.index("hello.md")
    assert idx_frequent < idx_hello


def test_read_note(mcp_tools):
    result = mcp_tools._tools["read_note"]("hello.md")
    assert "# Hello" in result
    assert "Python programming" in result


def test_read_note_not_found(mcp_tools):
    result = mcp_tools._tools["read_note"]("does_not_exist.md")
    assert "not found" in result.lower()


def test_read_note_path_traversal(mcp_tools):
    result = mcp_tools._tools["read_note"]("../../etc/passwd")
    assert "not allowed" in result.lower() or "not found" in result.lower()


def test_create_note(mcp_tools, notes_dir):
    result = mcp_tools._tools["create_note"]("My New Note", "Some content here.")
    assert "Created" in result
    created = notes_dir / "My-New-Note.md"
    assert created.exists()
    content = created.read_text()
    assert "# My New Note" in content
    assert "Some content here." in content


def test_create_note_duplicate(mcp_tools, notes_dir):
    mcp_tools._tools["create_note"]("Unique", "First")
    result = mcp_tools._tools["create_note"]("Unique", "Second")
    assert "already exists" in result.lower()
