from __future__ import annotations

from pathlib import Path
import pandas as pd

from finagent.providers.base import StatementProvider


class CsvProvider(StatementProvider):
    def load(self, path: Path) -> pd.DataFrame:
        # tenta UTF-8 e fallback para latin-1 (comum em CSVs BR)
        encodings = ["utf-8", "utf-8-sig", "latin-1"]
        last_err: Exception | None = None

        for enc in encodings:
            try:
                # sep autodetect com python engine
                return pd.read_csv(path, encoding=enc, sep=None, engine="python")
            except Exception as e:
                last_err = e

        raise RuntimeError(f"Failed to read CSV {path}. Last error: {last_err}")
