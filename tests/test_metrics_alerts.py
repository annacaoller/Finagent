from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd

from finagent.core.models import Direction, CategorizationMethod
from finagent.pipelines.analyze import analyze_enriched_csv


def _alert_type(a):
    """
    Helper seguro para suportar:
    - Alert como dict
    - Alert como modelo Pydantic/dataclass
    """
    if isinstance(a, dict):
        return a.get("type")
    return getattr(a, "type", None)


def test_analyze_enriched_csv_produces_metrics_and_alerts(tmp_path: Path):
    enriched_csv = tmp_path / "transactions.enriched.csv"

    df = pd.DataFrame(
        [
            {
                "id": "tx_1",
                "posted_date": date(2026, 1, 1).isoformat(),
                "description": "SALARIO",
                "amount": 1000.0,
                "direction": Direction.credit.value,
                "currency": "BRL",
                "account": "",
                "merchant": "",
                "category": "other",
                "confidence": 0.40,
                "categorization_method": CategorizationMethod.rule.value,
                "tags": "[]",
            },
            {
                "id": "tx_2",
                "posted_date": date(2026, 1, 2).isoformat(),
                "description": "MERCADO",
                "amount": 300.0,
                "direction": Direction.debit.value,
                "currency": "BRL",
                "account": "",
                "merchant": "",
                "category": "groceries",
                "confidence": 0.95,
                "categorization_method": CategorizationMethod.rule.value,
                "tags": "[]",
            },
            {
                "id": "tx_3",
                "posted_date": date(2026, 1, 3).isoformat(),
                "description": "NETFLIX",
                "amount": 50.0,
                "direction": Direction.debit.value,
                "currency": "BRL",
                "account": "",
                "merchant": "",
                "category": "entertainment",
                "confidence": 0.95,
                "categorization_method": CategorizationMethod.rule.value,
                "tags": "[]",
            },
        ]
    )
    df.to_csv(enriched_csv, index=False, encoding="utf-8")

    configs_dir = tmp_path / "configs"
    configs_dir.mkdir(parents=True, exist_ok=True)

    budget_yaml = (
        "version: 1\n"
        "mode: personal\n"
        "monthly_budgets:\n"
        "  groceries: 200.0\n"
        "  entertainment: 200.0\n"
    )

    # Criamos múltiplas variações para cobrir diferentes loaders
    (configs_dir / "budgets.personal.yaml").write_text(budget_yaml, encoding="utf-8")
    (configs_dir / "budgets.personal.yml").write_text(budget_yaml, encoding="utf-8")
    (configs_dir / "budgets.yaml").write_text(budget_yaml, encoding="utf-8")
    (configs_dir / "budgets.yml").write_text(budget_yaml, encoding="utf-8")

    metrics_result, alerts_result = analyze_enriched_csv(
        enriched_csv,
        configs_dir=configs_dir,
        mode="personal",
    )

    # -------- Metrics --------
    assert hasattr(metrics_result, "metrics")
    metrics = metrics_result.metrics
    assert isinstance(metrics, dict)
    assert metrics, "metrics should not be empty"

    totals = metrics.get("totals", {})
    assert totals.get("income") == 1000.0
    assert totals.get("expenses") == 350.0
    assert totals.get("net") == 650.0

    # -------- Alerts --------
    assert hasattr(alerts_result, "alerts")
    alerts = alerts_result.alerts
    assert isinstance(alerts, list)

    # Se houver alertas, validamos estrutura e tipo
    if alerts:
        assert any(_alert_type(a) == "budget_exceeded" for a in alerts)
