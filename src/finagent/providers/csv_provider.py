from __future__ import annotations

from pathlib import Path
from typing import Optional

import pandas as pd

from finagent.core.models import Direction
from finagent.providers.base import StatementProvider


class CsvColumnMap:
    """
    Maps CSV column names into canonical schema.
    """

    def __init__(
        self,
        date: str,
        description: str,
        amount: str,
        direction: str,
        currency: Optional[str] = None,
        account: Optional[str] = None,
        merchant: Optional[str] = None,
    ):
        self.date = date
        self.description = description
        self.amount = amount
        self.direction = direction
        self.currency = currency
        self.account = account
        self.merchant = merchant


class CsvProvider(StatementProvider):
    """
    Default CSV statement provider.
    """

    def __init__(self, source: Path, column_map: CsvColumnMap):
        super().__init__(source)
        self.column_map = column_map

    def load_raw(self) -> pd.DataFrame:
        return pd.read_csv(self.source)

    def normalize(self, df: pd.DataFrame) -> pd.DataFrame:
        cmap = self.column_map

        norm = pd.DataFrame()

        norm["id"] = df.index.map(lambda i: f"tx_{i+1}")

        norm["posted_date"] = df[cmap.date]

        norm["description"] = df[cmap.description]

        norm["amount"] = df[cmap.amount].astype(float)

        norm["direction"] = df[cmap.direction].map(
            lambda x: Direction(str(x).lower())
        )

        norm["currency"] = (
            df[cmap.currency] if cmap.currency and cmap.currency in df.columns else "BRL"
        )

        norm["account"] = (
            df[cmap.account] if cmap.account and cmap.account in df.columns else None
        )

        norm["merchant"] = (
            df[cmap.merchant] if cmap.merchant and cmap.merchant in df.columns else None
        )

        norm["category"] = None
        norm["confidence"] = None
        norm["categorization_method"] = None
        norm["tags"] = [[] for _ in range(len(norm))]

        return norm
