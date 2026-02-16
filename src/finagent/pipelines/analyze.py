from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd
import yaml
from pydantic import BaseModel

from finagent.core.models import Direction, Transaction


def _safe_float(x: Any, default: float = 0.0) -> float:
    try:
        if x is None:
            return default
        if isinstance(x, str) and x.strip() == "":
            return default
        return float(x)
    except Exception:
        return default


def _as_str_or_none(x: Any) -> str | None:
    if x is None:
        return None
    if isinstance(x, float) and pd.isna(x):
        return None
    s = str(x).strip()
    return s if s else None


def _parse_tags_cell(v: Any) -> list[str]:
    """
    tags can come from CSV as:
      - list
      - string like "['a','b']"
      - JSON string like '["a","b"]'
      - empty / NaN
    """
    if v is None:
        return []
    if isinstance(v, float) and pd.isna(v):
        return []
    if isinstance(v, list):
        return [str(x) for x in v]
    if isinstance(v, str):
        s = v.strip()
        if not s:
            return []
        try:
            parsed = json.loads(s)
            if isinstance(parsed, list):
                return [str(x) for x in parsed]
        except Exception:
            pass

        if s.startswith("[") and s.endswith("]"):
            inner = s[1:-1].strip()
            if not inner:
                return []
            parts = [p.strip() for p in inner.split(",")]
            out: list[str] = []
            for p in parts:
                p2 = p.strip().strip("'").strip('"').strip()
                if p2:
                    out.append(p2)
            return out

        return [s]

    return [str(v)]


def df_to_transactions(df: pd.DataFrame) -> list[Transaction]:
    records = df.to_dict(orient="records")
    cleaned: list[dict[str, Any]] = []

    for r in records:
        # df.to_dict can type keys as Hashable; normalize keys to str for pyright
        rr: dict[str, Any] = {str(k): v for k, v in dict(r).items()}

        rr["id"] = str(rr.get("id", "")).strip()
        rr["posted_date"] = rr.get("posted_date")

        rr["description"] = str(rr.get("description", "")).strip()
        rr["amount"] = _safe_float(rr.get("amount"), 0.0)

        rr["currency"] = str(rr.get("currency", "BRL") or "BRL").strip()

        rr["account"] = _as_str_or_none(rr.get("account"))
        rr["merchant"] = _as_str_or_none(rr.get("merchant"))

        rr["direction"] = rr.get("direction")

        rr["category"] = _as_str_or_none(rr.get("category"))
        conf = rr.get("confidence")
        rr["confidence"] = None if conf is None or (isinstance(conf, float) and pd.isna(conf)) else float(conf)

        rr["categorization_method"] = _as_str_or_none(rr.get("categorization_method"))

        rr["tags"] = _parse_tags_cell(rr.get("tags"))

        cleaned.append(rr)

    return [Transaction.model_validate(r) for r in cleaned]


def compute_metrics(txs: list[Transaction]) -> dict:
    income = 0.0
    expenses = 0.0

    expenses_by_category: dict[str, float] = {}
    expenses_by_merchant: dict[str, float] = {}

    for t in txs:
        amt = float(t.amount)

        if t.direction == Direction.credit:
            income += amt
        else:
            expenses += amt
            cat = t.category or "other"
            expenses_by_category[cat] = expenses_by_category.get(cat, 0.0) + amt

            merch = (t.merchant or t.description or "").strip()
            if merch:
                expenses_by_merchant[merch] = expenses_by_merchant.get(merch, 0.0) + amt

    net = income - expenses

    top_categories = sorted(
        [{"category": k, "amount": v} for k, v in expenses_by_category.items()],
        key=lambda x: x["amount"],
        reverse=True,
    )[:10]

    top_merchants = sorted(
        [{"merchant": k, "amount": v} for k, v in expenses_by_merchant.items()],
        key=lambda x: x["amount"],
        reverse=True,
    )[:10]

    return {
        "totals": {"income": round(income, 2), "expenses": round(expenses, 2), "net": round(net, 2)},
        "expenses_by_category": {k: round(v, 2) for k, v in expenses_by_category.items()},
        "top_categories": top_categories,
        "top_merchants": top_merchants,
    }


def _load_monthly_budgets(configs_dir: Path, mode: str) -> dict[str, float]:
    candidates = [
        configs_dir / f"budgets.{mode}.yaml",
        configs_dir / "budgets.yaml",
    ]
    path = next((p for p in candidates if p.exists()), None)
    if path is None:
        return {}

    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except Exception:
        return {}

    mb = data.get("monthly_budgets", {}) or {}
    out: dict[str, float] = {}
    for k, v in mb.items():
        try:
            out[str(k)] = float(v)
        except Exception:
            continue
    return out


def generate_budget_alerts(metrics: dict, budgets: dict[str, float]) -> list[dict]:
    alerts: list[dict] = []
    expenses_by_category = metrics.get("expenses_by_category", {}) or {}

    for cat, spent in expenses_by_category.items():
        if cat not in budgets:
            continue
        budget = budgets[cat]
        if float(spent) > float(budget):
            alerts.append(
                {
                    "type": "budget_exceeded",
                    "category": cat,
                    "spent": round(float(spent), 2),
                    "budget": round(float(budget), 2),
                    "severity": "high",
                }
            )
    return alerts


class MetricsResult(BaseModel):
    metrics: Dict[str, Any]


class AlertsResult(BaseModel):
    alerts: List[Dict[str, Any]]


def analyze_enriched_csv(enriched_csv: Path, configs_dir: Path, mode: str) -> tuple[MetricsResult, AlertsResult]:
    df = pd.read_csv(enriched_csv, encoding="utf-8")
    txs = df_to_transactions(df)

    metrics = compute_metrics(txs)

    budgets = _load_monthly_budgets(configs_dir, mode)
    alerts = generate_budget_alerts(metrics, budgets)

    return MetricsResult(metrics=metrics), AlertsResult(alerts=alerts)
