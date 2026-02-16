from pathlib import Path
from datetime import date

import pandas as pd

from finagent.pipelines.forecast import forecast_from_enriched


def test_forecast_from_enriched_basic(tmp_path: Path):
    enriched_csv = tmp_path / "transactions.enriched.csv"

    df = pd.DataFrame(
        [
            {
                "id": "tx1",
                "posted_date": date(2026, 1, 1).isoformat(),
                "description": "MERCADO",
                "amount": 200.0,
                "direction": "debit",
                "currency": "BRL",
                "account": "",
                "merchant": "",
                "category": "groceries",
                "confidence": 0.95,
                "categorization_method": "rule",
                "tags": "[]",
            },
            {
                "id": "tx2",
                "posted_date": date(2026, 2, 1).isoformat(),
                "description": "MERCADO",
                "amount": 300.0,
                "direction": "debit",
                "currency": "BRL",
                "account": "",
                "merchant": "",
                "category": "groceries",
                "confidence": 0.95,
                "categorization_method": "rule",
                "tags": "[]",
            },
        ]
    )

    df.to_csv(enriched_csv, index=False, encoding="utf-8")

    result = forecast_from_enriched(
        enriched_csv=str(enriched_csv),
        mode="personal",
        configs_dir=None,
    )

    assert hasattr(result, "forecast")
    forecast = result.forecast

    assert "history_monthly" in forecast
    assert "forecast_next_month" in forecast
    assert "assumptions" in forecast

    assert isinstance(forecast["history_monthly"], list)
    assert isinstance(forecast["forecast_next_month"], list)

    # Deve existir forecast para groceries
    assert any(
        row.get("category") == "groceries"
        for row in forecast["forecast_next_month"]
    )
