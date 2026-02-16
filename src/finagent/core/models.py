from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, ConfigDict, field_validator


class Mode(str, Enum):
    personal = "personal"
    business = "business"


class Direction(str, Enum):
    debit = "debit"
    credit = "credit"


class CategorizationMethod(str, Enum):
    rule = "rule"
    llm = "llm"
    none = "none"


class Transaction(BaseModel):
    """
    Core transaction object used across the pipeline.

    Important behavior:
    - posted_date accepts date or ISO date string
    - tags accepts list[str] or a JSON-like string (e.g. "[]", "['x']")
    - account/merchant can be None or empty string
    """

    model_config = ConfigDict(extra="ignore")

    id: str
    posted_date: date
    description: str
    amount: float
    direction: Direction
    currency: str = "BRL"

    account: Optional[str] = None
    merchant: Optional[str] = None

    category: Optional[str] = None
    confidence: Optional[float] = None
    categorization_method: Optional[CategorizationMethod] = None
    tags: List[str] = Field(default_factory=list)

    @field_validator("posted_date", mode="before")
    @classmethod
    def _parse_posted_date(cls, v: Any) -> date:
        if isinstance(v, date):
            return v
        if isinstance(v, datetime):
            return v.date()
        if isinstance(v, str):
            return date.fromisoformat(v.strip())
        raise TypeError("posted_date must be a date or ISO date string (YYYY-MM-DD)")

    @field_validator("id", mode="before")
    @classmethod
    def _coerce_id(cls, v: Any) -> str:
        # CSV/DF can sometimes infer ints; keep it safe
        if v is None:
            raise ValueError("id is required")
        return str(v)

    @field_validator("account", "merchant", mode="before")
    @classmethod
    def _coerce_optional_str(cls, v: Any) -> Optional[str]:
        # pandas may provide NaN floats; also accept empty strings
        if v is None:
            return None
        try:
            # NaN check without numpy dependency
            if isinstance(v, float) and v != v:
                return None
        except Exception:
            pass
        s = str(v).strip()
        return s if s else None

    @field_validator("tags", mode="before")
    @classmethod
    def _parse_tags(cls, v: Any) -> List[str]:
        if v is None:
            return []
        if isinstance(v, list):
            return [str(x) for x in v]
        if isinstance(v, str):
            s = v.strip()
            if not s:
                return []
            # common formats from csv: "[]", "['x']", '["x"]'
            if s.startswith("[") and s.endswith("]"):
                inner = s[1:-1].strip()
                if not inner:
                    return []
                # naive split that works for simple tags; avoids ast.literal_eval risks
                parts = [p.strip().strip("'").strip('"') for p in inner.split(",")]
                return [p for p in parts if p]
            # fallback: single tag string
            return [s]
        # fallback: coerce to single tag
        return [str(v)]


class RunInputs(BaseModel):
    model_config = ConfigDict(extra="ignore")

    mode: Mode
    provider: str
    source_files: List[str] = Field(default_factory=list)
    source_hashes: Dict[str, str] = Field(default_factory=dict)
    params: Dict[str, Any] = Field(default_factory=dict)


class RunSummary(BaseModel):
    model_config = ConfigDict(extra="ignore")

    tx_count: int
    date_min: date
    date_max: date
    currency: str = "BRL"


class CategorizationStats(BaseModel):
    model_config = ConfigDict(extra="ignore")

    rule_count: int = 0
    llm_count: int = 0
    avg_confidence: Optional[float] = None


class RunState(BaseModel):
    """
    Durable run state saved into run.json.
    Keep it stable for portfolio value.
    """

    model_config = ConfigDict(extra="ignore")

    run_id: str
    created_at: datetime
    inputs: RunInputs
    summary: RunSummary
    categorization: CategorizationStats = Field(default_factory=CategorizationStats)

    metrics: Dict[str, Any] = Field(default_factory=dict)
    alerts: List[Dict[str, Any]] = Field(default_factory=list)
    recommendations: List[Dict[str, Any]] = Field(default_factory=list)

    artifacts: Dict[str, str] = Field(default_factory=dict)


class MetricsResult(BaseModel):
    model_config = ConfigDict(extra="ignore")
    metrics: Dict[str, Any]


class AlertsResult(BaseModel):
    model_config = ConfigDict(extra="ignore")
    alerts: List[Dict[str, Any]]


@dataclass(frozen=True)
class RuleMatch:
    category: str
    confidence: float
    tags: List[str]
    method: str  # "merchant_map" | "regex" | "keyword" | "default"


def now_run_id(ts: Optional[datetime] = None) -> str:
    t = ts or datetime.now()
    # stable + sortable
    return t.strftime("%Y%m%d_%H%M%S_%f")
