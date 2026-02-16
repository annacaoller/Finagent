from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any, Optional

import pandas as pd

from finagent.core.models import Direction, Transaction


@dataclass(frozen=True)
class CsvColumnMap:
    date: str
    description: str
    amount: str
    direction: str
    account: Optional[str] = None
    currency: Optional[str] = None


def _to_date(v: Any) -> date:
    return pd.to_datetime(v).date()


def normalize_csv_statement(
    df_raw: pd.DataFrame,
    column_map: CsvColumnMap,
) -> tuple[pd.DataFrame, list[Transaction], dict[str, object]]:
    df = df_raw.copy()

    def col(name: Optional[str]) -> Optional[pd.Series]:
        if not name:
            return None
        if name not in df.columns:
            return None
        return df[name]

    dates = df[column_map.date].map(_to_date)
    descriptions = df[column_map.description].astype(str)
    amounts = df[column_map.amount].astype(float)
    directions = df[column_map.direction].astype(str)

    currency_col = col(column_map.currency)
    account_col = col(column_map.account)

    txs: list[Transaction] = []
    rows: list[dict[str, object]] = []

    for i in range(len(df)):
        d = dates.iloc[i]
        desc = descriptions.iloc[i]
        amt = float(amounts.iloc[i])

        dir_str = str(directions.iloc[i]).strip().lower()
        direction = Direction.credit if dir_str == "credit" else Direction.debit

        curr = str(currency_col.iloc[i]) if currency_col is not None else "BRL"
        acc = str(account_col.iloc[i]) if account_col is not None else ""

        t = Transaction(
            id="",  # seu pipeline real pode sobrescrever/gerar; aqui mantemos string pra tipagem
            posted_date=d,
            description=desc,
            amount=amt,
            direction=direction,
            currency=curr,
            account=acc if acc and acc != "nan" else None,
            merchant=None,
            tags=[],
        )
        txs.append(t)

        rows.append(
            {
                "id": t.id,
                "posted_date": t.posted_date.isoformat(),
                "description": t.description,
                "amount": t.amount,
                "direction": t.direction.value,
                "currency": t.currency,
                "account": t.account or "",
                "merchant": "",
                "category": "",
                "confidence": "",
                "categorization_method": "",
                "tags_json": "[]",
            }
        )

    df_norm = pd.DataFrame(rows)

    meta: dict[str, object] = {
        "tx_count": len(txs),
        "date_min": min(dates).isoformat() if len(dates) else None,
        "date_max": max(dates).isoformat() if len(dates) else None,
        "currency": "BRL",
    }
    return df_norm, txs, meta
