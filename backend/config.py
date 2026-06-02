"""
Runtime configuration — user settings persisted to config.json.

All pipeline nodes and discovery scrapers read from load_config() so that
a settings save in the UI is reflected in the very next pipeline run without
a server restart.
"""
import json
import os
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, field_validator

CONFIG_PATH = Path(__file__).parent / "config.json"

CITIES = ["Bangalore", "Delhi", "Gurugram", "Pune", "Hyderabad", "Chennai"]

EXPERIENCE_OPTIONS = {
    "Fresher (0-1 yr)": 1,
    "Junior (0-2 yrs)": 2,
    "Entry-level (0-3 yrs)": 3,
}

DEFAULT_TECH_STACK = [
    "FastAPI", "Agentic AI", "LLMs", "React",
    "Zustand", "Context API", "TanStack Query", "MERN",
]

DEFAULT_CONFIG = {
    "experience_label": "Junior (0-2 yrs)",
    "experience_max_years": 2,
    "cities": ["Bangalore"],
    "tech_stack": DEFAULT_TECH_STACK,
    "cvs": [],
}


class CVMeta(BaseModel):
    id: str            # "cv_0", "cv_1", "cv_2"
    label: str         # user-defined name e.g. "Frontend Engineer"
    filename: str      # original uploaded filename
    is_active: bool = True


class AppConfig(BaseModel):
    experience_label: str = "Junior (0-2 yrs)"
    experience_max_years: int = 2
    cities: list[str] = ["Bangalore"]
    tech_stack: list[str] = DEFAULT_TECH_STACK
    cvs: list[CVMeta] = []
    config_version: int = 1

    @field_validator("experience_max_years")
    @classmethod
    def exp_years_positive(cls, v: int) -> int:
        if v < 0:
            raise ValueError("experience_max_years must be >= 0")
        return v

    @field_validator("cities")
    @classmethod
    def cities_not_empty(cls, v: list[str]) -> list[str]:
        if not v:
            raise ValueError("cities must have at least one entry")
        return v

    @field_validator("tech_stack")
    @classmethod
    def tech_stack_valid(cls, v: list[str]) -> list[str]:
        cleaned = [t.strip() for t in v if t.strip()]
        if not cleaned:
            raise ValueError("tech_stack must have at least one entry")
        return cleaned


# ---------------------------------------------------------------------------
# Module-level cache — invalidated when config.json mtime changes
# ---------------------------------------------------------------------------

_cached_config: Optional[AppConfig] = None
_cached_mtime: float = 0.0


def load_config() -> AppConfig:
    global _cached_config, _cached_mtime

    if not CONFIG_PATH.exists():
        _write_default()

    mtime = CONFIG_PATH.stat().st_mtime
    if _cached_config is None or mtime != _cached_mtime:
        try:
            data = json.loads(CONFIG_PATH.read_text())
            _cached_config = AppConfig(**data)
        except Exception:
            _cached_config = AppConfig()
        _cached_mtime = mtime

    return _cached_config


def save_config(config: AppConfig) -> None:
    global _cached_config, _cached_mtime
    # Atomic write: write to temp file then rename to avoid partial reads
    tmp = CONFIG_PATH.with_suffix(".json.tmp")
    tmp.write_text(config.model_dump_json(indent=2))
    tmp.replace(CONFIG_PATH)
    _cached_config = config
    _cached_mtime = CONFIG_PATH.stat().st_mtime


def _write_default() -> None:
    tmp = CONFIG_PATH.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(DEFAULT_CONFIG, indent=2))
    tmp.replace(CONFIG_PATH)
