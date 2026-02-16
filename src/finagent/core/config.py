from __future__ import annotations

import os
from dataclasses import dataclass
from enum import Enum
from pathlib import Path


class Mode(str, Enum):
    personal = "personal"
    business = "business"


@dataclass(frozen=True)
class AppConfig:
    mode: Mode = Mode.personal
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    configs_dir: Path = Path("configs")
    runs_dir: Path = Path("runs")
