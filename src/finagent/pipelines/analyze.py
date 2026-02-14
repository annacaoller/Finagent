from __future__ import annotations

from pathlib import Path
from typing import Dict, Any
import json

import pandas as pd

from finagent.config import load_yaml
from finagent.core.models import Transaction
from finagent.core.metrics import compute_metrics, MetricsResult
from finagent.core.alerts import build_alerts, AlertsResult


def load_monthly_budgets(configs_dir: Path, mode: str) -> Dict[str, float]:
    path = configs_dir / f"budgets.{mode}.yaml"
    if not path.exists():
        return {}
    data = load_yaml(path)
    monthly = data.get("monthly", {}) or {}
    # robustez: converter valores para float
    return {str(k): float(v) for k, v in monthly.items()}


def df_to_transactions(df: pd.DataFrame) -> list[Transaction]:
    import math
    import ast

    def to_none_if_nan(v):
        # pandas nan é float e math.isnan funciona
        if v is None:
            return None
        if isinstance(v, float) and math.isnan(v):
            return None
        return v

    def parse_tags(v):
        v = to_none_if_nan(v)
        if v is None:
            return []
        if isinstance(v, list):
            return v
        if isinstance(v, str):
            s = v.strip()
            if not s:
                return []
            # CSV atual salva como "['a', 'b']" -> literal_eval
            try:
                parsed = ast.literal_eval(s)
                if isinstance(parsed, list):
                    return [str(x) for x in parsed]
            except Exception:
                pass
            # fallback: string única
            return [s]
        # fallback qualquer
        return [str(v)]

    records = df.to_dict(orient="records")
    cleaned = []
    for r in records:
        r = dict(r)

        # campos que podem vir como NaN
        r["account"] = to_none_if_nan(r.get("account"))
        r["merchant"] = to_none_if_nan(r.get("merchant"))

        # tags: string -> list
        r["tags"] = parse_tags(r.get("tags"))

        cleaned.append(r)

    return [Transaction.model_validate(r) for r in cleaned]



def analyze_enriched_csv(enriched_csv: Path, configs_dir: Path, mode: str) -> tuple[MetricsResult, AlertsResult]:
    df = pd.read_csv(enriched_csv)
    txs = df_to_transactions(df)

    budgets = load_monthly_budgets(configs_dir, mode)
    metrics = compute_metrics(txs)
    alerts = build_alerts(txs, budgets)
    return metrics, alerts
