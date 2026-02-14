from __future__ import annotations

from pathlib import Path
from typing import Any, Dict
import os
import yaml
from pydantic import BaseModel, Field, ConfigDict

from finagent.core.models import Mode


class AppConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mode: Mode = Mode.personal
    openai_api_key: str | None = Field(default=None, description="Read from env OPENAI_API_KEY.")
    configs_dir: Path = Path("configs")
    runs_dir: Path = Path("runs")


def load_yaml(path: Path) -> Dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"Config file not found: {path}")
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Invalid YAML format (expected mapping): {path}")
    return data


def load_app_config(mode: Mode) -> AppConfig:
    return AppConfig(
        mode=mode,
        openai_api_key=os.getenv("OPENAI_API_KEY"),
    )
