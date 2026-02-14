from __future__ import annotations

from datetime import date, datetime
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field, ConfigDict


class Mode(str, Enum):
    personal = "personal"
    business = "business"


class Direction(str, Enum):
    debit = "debit"   # saída (gasto)
    credit = "credit" # entrada (receita/estorno)


class CategorizationMethod(str, Enum):
    rule = "rule"
    llm = "llm"
    manual = "manual"


class Transaction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    posted_date: date
    description: str
    amount: float = Field(..., description="Positive number in currency units.")
    direction: Direction

    currency: str = "BRL"
    account: Optional[str] = None

    merchant: Optional[str] = None
    category: Optional[str] = None
    confidence: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    categorization_method: Optional[CategorizationMethod] = None
    tags: List[str] = Field(default_factory=list)


class AlertSeverity(str, Enum):
    low = "low"
    medium = "medium"
    high = "high"


class AlertType(str, Enum):
    spike = "spike"
    budget_exceeded = "budget_exceeded"
    duplicate_subscription = "duplicate_subscription"
    unusual_merchant = "unusual_merchant"


class Alert(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: AlertType
    severity: AlertSeverity
    message: str
    evidence: Dict[str, Any] = Field(default_factory=dict)


class Recommendation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str
    rationale: str
    estimated_impact: Optional[float] = None  # currency units if available
    effort: str = "low"  # low/medium/high (string to keep it simple in v0.1)
    priority: int = Field(..., ge=1, le=10)


class RunInputs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mode: Mode
    provider: str  # "csv"
    source_files: List[str]
    source_hashes: Dict[str, str] = Field(default_factory=dict)


class RunSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tx_count: int
    date_min: Optional[date] = None
    date_max: Optional[date] = None
    currency: str = "BRL"


class CategorizationStats(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rule_count: int = 0
    llm_count: int = 0
    avg_confidence: Optional[float] = None


class RunState(BaseModel):
    model_config = ConfigDict(extra="forbid")

    run_id: str
    created_at: datetime
    inputs: RunInputs
    summary: RunSummary

    categorization: CategorizationStats = Field(default_factory=CategorizationStats)
    metrics: Dict[str, Any] = Field(default_factory=dict)
    alerts: List[Alert] = Field(default_factory=list)
    recommendations: List[Recommendation] = Field(default_factory=list)

    artifacts: Dict[str, str] = Field(default_factory=dict)
