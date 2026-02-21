from pathlib import Path

import pytest

from workspace_mcp.config import Config, SecurityConfig
from workspace_mcp.tools import filesystem as fs_mod
from workspace_mcp.utils import validate_path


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
def workspace(tmp_path: Path) -> Path:
    """Create a sample workspace directory."""
    (tmp_path / "readme.txt").write_text("Hello world\nLine 2\nLine 3\n")
    (tmp_path / "data.bin").write_bytes(b"\x00\x01\x02\xff\xfe")
    sub = tmp_path / "subdir"
    sub.mkdir()
    (sub / "code.py").write_text("print('hello')\n")
    return tmp_path


@pytest.fixture
def mcp_tools(workspace: Path):
    config = Config(
        security=SecurityConfig(
            allowed_roots=[workspace],
            max_file_read_bytes=1_048_576,
        )
    )
    fake = FakeMCP()
    fs_mod.register(fake, config)
    return fake


# --- Path validation tests ---

def test_validate_path_inside_root(workspace: Path):
    result = validate_path(workspace / "readme.txt", [workspace])
    assert result == (workspace / "readme.txt").resolve()


def test_validate_path_traversal_blocked(workspace: Path):
    with pytest.raises(ValueError, match="Access denied"):
        validate_path(workspace / ".." / ".." / "etc" / "passwd", [workspace])


def test_validate_path_absolute_outside(workspace: Path):
    with pytest.raises(ValueError, match="Access denied"):
        validate_path(Path("/etc/passwd"), [workspace])


def test_validate_path_symlink_traversal(workspace: Path):
    # Create a symlink that points outside the allowed root
    evil_link = workspace / "evil_link"
    try:
        evil_link.symlink_to("/etc")
    except OSError:
        pytest.skip("Cannot create symlinks")
    with pytest.raises(ValueError, match="Access denied"):
        validate_path(evil_link / "passwd", [workspace])


# --- Browse directory tests ---

def test_browse_directory(mcp_tools, workspace):
    result = mcp_tools._tools["browse_directory"](str(workspace))
    assert "readme.txt" in result
    assert "subdir" in result


def test_browse_directory_outside_allowed(mcp_tools):
    result = mcp_tools._tools["browse_directory"]("/etc")
    assert "Access denied" in result


# --- Read file tests ---

def test_read_file_text(mcp_tools, workspace):
    result = mcp_tools._tools["read_file"](str(workspace / "readme.txt"))
    assert "Hello world" in result


def test_read_file_binary_rejected(mcp_tools, workspace):
    result = mcp_tools._tools["read_file"](str(workspace / "data.bin"))
    assert "binary" in result.lower()


def test_read_file_outside_allowed(mcp_tools):
    result = mcp_tools._tools["read_file"]("/etc/passwd")
    assert "Access denied" in result


def test_read_file_not_found(mcp_tools, workspace):
    result = mcp_tools._tools["read_file"](str(workspace / "nope.txt"))
    assert "does not exist" in result.lower()


# --- File info tests ---

def test_file_info(mcp_tools, workspace):
    result = mcp_tools._tools["file_info"](str(workspace / "readme.txt"))
    assert "readme.txt" in result
    assert "Line count" in result


def test_file_info_outside_allowed(mcp_tools):
    result = mcp_tools._tools["file_info"]("/etc/passwd")
    assert "Access denied" in result


# --- Size limit test ---

def test_read_file_size_limit(tmp_path: Path):
    """Verify that files larger than max_file_read_bytes get truncated."""
    big_file = tmp_path / "big.txt"
    big_file.write_text("A" * 5000)

    config = Config(
        security=SecurityConfig(
            allowed_roots=[tmp_path],
            max_file_read_bytes=100,
        )
    )
    fake = FakeMCP()
    fs_mod.register(fake, config)
    result = fake._tools["read_file"](str(big_file))
    assert "truncated" in result.lower()
