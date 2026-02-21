from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class NotesConfig:
    directory: Path = field(default_factory=lambda: Path.home() / "notes")


@dataclass
class ReposConfig:
    directories: list[Path] = field(
        default_factory=lambda: [Path.home() / "projects", Path.home() / "work"]
    )


@dataclass
class DatabaseConfig:
    path: Path = field(default_factory=lambda: Path.home() / "workspace.db")


@dataclass
class ScratchConfig:
    path: Path = field(default_factory=lambda: Path.home() / "workspace-scratch.md")


@dataclass
class SecurityConfig:
    allowed_roots: list[Path] = field(default_factory=lambda: [Path.home()])
    max_file_read_bytes: int = 1_048_576  # 1MB


@dataclass
class Config:
    notes: NotesConfig = field(default_factory=NotesConfig)
    repos: ReposConfig = field(default_factory=ReposConfig)
    database: DatabaseConfig = field(default_factory=DatabaseConfig)
    scratch: ScratchConfig = field(default_factory=ScratchConfig)
    security: SecurityConfig = field(default_factory=SecurityConfig)


def _expand(p: str) -> Path:
    return Path(p).expanduser().resolve()


def load_config(config_path: Path | None = None) -> Config:
    """Load configuration from config.toml, falling back to defaults."""
    if config_path is None:
        config_path = Path(__file__).resolve().parent.parent.parent / "config.toml"

    if not config_path.exists():
        return Config()

    with open(config_path, "rb") as f:
        raw = tomllib.load(f)

    cfg = Config()

    if "notes" in raw:
        cfg.notes.directory = _expand(raw["notes"].get("directory", "~/notes"))

    if "repos" in raw:
        dirs = raw["repos"].get("directories", ["~/projects", "~/work"])
        cfg.repos.directories = [_expand(d) for d in dirs]

    if "database" in raw:
        cfg.database.path = _expand(raw["database"].get("path", "~/workspace.db"))

    if "scratch" in raw:
        cfg.scratch.path = _expand(raw["scratch"].get("path", "~/workspace-scratch.md"))

    if "security" in raw:
        sec = raw["security"]
        roots = sec.get("allowed_roots", ["~"])
        cfg.security.allowed_roots = [_expand(r) for r in roots]
        cfg.security.max_file_read_bytes = sec.get("max_file_read_bytes", 1_048_576)

    return cfg
