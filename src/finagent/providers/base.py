from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import List

import pandas as pd

from finagent.core.models import Transaction


class StatementProvider(ABC):
    """
    Base abstraction for any statement source.

    A provider is responsible for:
    - reading raw source data
    - returning a normalized pandas DataFrame
    - converting rows into Transaction objects

    The rest of the pipeline must not depend on the original format.
    """

    def __init__(self, source: Path):
        self.source = Path(source)

    @abstractmethod
    def load_raw(self) -> pd.DataFrame:
        """
        Load raw file into a pandas DataFrame.
        """
        raise NotImplementedError

    @abstractmethod
    def normalize(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Transform raw DataFrame into canonical schema expected by Transaction.
        Must produce columns compatible with Transaction model.
        """
        raise NotImplementedError

    def to_transactions(self) -> List[Transaction]:
        """
        Full pipeline: raw -> normalized -> Transaction objects.
        """
        raw = self.load_raw()
        normalized = self.normalize(raw)
        records = normalized.to_dict(orient="records")
        return [Transaction.model_validate(r) for r in records]
