"""Application settings (TZ 4.3), loaded from ``SNEGOPLAN_*`` environment vars."""

from __future__ import annotations

from pathlib import Path

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# src/shiftplan/core/config.py -> shiftplan -> src -> <repo>
REPO_ROOT = Path(__file__).resolve().parents[3]
DATA_DIR = REPO_ROOT / "data"
WEB_DIST_DIR = REPO_ROOT / "web" / "dist"

ENGINES = ("swgi", "hgs", "lns")


class Settings(BaseSettings):
    """Runtime configuration for the API and the CLI."""

    model_config = SettingsConfigDict(
        env_prefix="SNEGOPLAN_",
        extra="ignore",
        case_sensitive=False,
    )

    host: str = "127.0.0.1"
    port: int = 8080
    token: str | None = None
    data_dir: Path = Field(default_factory=lambda: DATA_DIR)
    hgs_bin: str | None = None
    default_engine: str = "swgi"
    plan_concurrency: int = 2
    max_body_mb: int = 32
    allowed_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://127.0.0.1:5173"]
    )
    tiles_proxy: bool = False
    tiles_cache_max_mb: int = 500
    analytics_db: Path = Field(default_factory=lambda: DATA_DIR / "analytics.sqlite")

    @field_validator("default_engine")
    @classmethod
    def _check_engine(cls, value: str) -> str:
        if value not in ENGINES:
            raise ValueError(f"unknown engine {value!r}; expected one of {', '.join(ENGINES)}")
        return value

    @model_validator(mode="after")
    def _resolve_paths(self) -> Settings:
        self.data_dir = Path(self.data_dir).expanduser().resolve()
        if "analytics_db" not in self.model_fields_set:
            self.analytics_db = self.data_dir / "analytics.sqlite"
        else:
            self.analytics_db = Path(self.analytics_db).expanduser().resolve()
        return self

    @property
    def max_body_bytes(self) -> int:
        return self.max_body_mb * 1024 * 1024
