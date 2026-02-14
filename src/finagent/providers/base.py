from __future__ import annotations
from abc import ABC, abstractmethod
from pathlib import Path
import pandas as pd


class StatementProvider(ABC):
    @abstractmethod
    def load(self, path: Path) -> pd.DataFrame:
        """Return a raw dataframe from the statement file."""
        raise NotImplementedError
