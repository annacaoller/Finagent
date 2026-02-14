import pandas as pd
from pathlib import Path

from finagent.pipelines.analyze import df_to_transactions


def test_df_to_transactions_handles_nan_and_string_tags(tmp_path: Path):
    df = pd.DataFrame(
        [
            {
                "id": "1",
                "posted_date": "2026-01-02",
                "description": "TEST",
                "amount": 10.0,
                "direction": "debit",
                "currency": "BRL",
                "account": float("nan"),
                "merchant": float("nan"),
                "category": "other",
                "confidence": 0.4,
                "categorization_method": "rule",
                "tags": "['default']",
            }
        ]
    )

    txs = df_to_transactions(df)
    assert len(txs) == 1
    assert txs[0].account is None or txs[0].account == ""
    assert txs[0].merchant is None or txs[0].merchant == ""
    assert txs[0].tags == ["default"]
