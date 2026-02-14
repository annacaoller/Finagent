from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path
import re
import uuid

import pandas as pd
from dateutil import parser as date_parser

from finagent.core.models import Direction, Transaction

import json
from finagent.core.models import Transaction



@dataclass
class CsvColumnMap:
    date: str
    description: str
    amount: str
    direction: str | None = None   # opcional: se existir uma coluna "debit/credit"
    account: str | None = None
    currency: str | None = None


DATE_CANDIDATES = {"date", "data", "posted_date", "dt"}
DESC_CANDIDATES = {"description", "descricao", "histórico", "historico", "memo", "details"}
AMOUNT_CANDIDATES = {"amount", "valor", "value", "montante"}
DIRECTION_CANDIDATES = {"direction", "tipo", "debit_credit", "dc"}


def _normalize_col_name(name: str) -> str:
    return re.sub(r"\s+", "_", name.strip().lower())


def guess_column_map(df: pd.DataFrame) -> CsvColumnMap:
    cols = {_normalize_col_name(c): c for c in df.columns}

    def pick(cands: set[str]) -> str:
        for k, original in cols.items():
            if k in cands:
                return original
        # tenta contains (ex: "transaction_date")
        for k, original in cols.items():
            if any(c in k for c in cands):
                return original
        raise ValueError(f"Could not find required column among: {sorted(cands)}. Found: {list(df.columns)}")

    date_col = pick(DATE_CANDIDATES)
    desc_col = pick(DESC_CANDIDATES)
    amt_col = pick(AMOUNT_CANDIDATES)

    direction_col = None
    for k, original in cols.items():
        if k in DIRECTION_CANDIDATES or any(c in k for c in DIRECTION_CANDIDATES):
            direction_col = original
            break

    return CsvColumnMap(date=date_col, description=desc_col, amount=amt_col, direction=direction_col)


def parse_date(value) -> date:
    if pd.isna(value):
        raise ValueError("Date is NaN")

    if isinstance(value, (pd.Timestamp,)):
        return value.date()

    s = str(value).strip()

    # ISO (YYYY-MM-DD) -> parse ISO direto
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        return date_parser.isoparse(s).date()

    # BR (dd/mm/yyyy etc.) -> dayfirst=True
    dt = date_parser.parse(s, dayfirst=True)
    return dt.date()



def parse_amount(value) -> float:
    if pd.isna(value):
        raise ValueError("Amount is NaN")
    s = str(value).strip()
    # normaliza BR: "1.234,56" -> "1234.56"
    s = s.replace(".", "").replace(",", ".")
    return float(s)


def infer_direction(amount: float) -> Direction:
    # convenção interna: amount sempre positivo; direção define sinal original
    return Direction.debit if amount < 0 else Direction.credit


def normalize_transactions(df_raw: pd.DataFrame, cmap: CsvColumnMap) -> list[Transaction]:
    txs: list[Transaction] = []

    for _, row in df_raw.iterrows():
        posted_date = parse_date(row[cmap.date])
        description = str(row[cmap.description]).strip()

        raw_amt = parse_amount(row[cmap.amount])

        # se o CSV tiver direção separada, usamos. senão inferimos pelo sinal do valor.
        if cmap.direction and not pd.isna(row[cmap.direction]):
            d = str(row[cmap.direction]).strip().lower()
            if d in {"d", "debit", "debito", "saída", "saida"}:
                direction = Direction.debit
                amount = abs(raw_amt)
            elif d in {"c", "credit", "credito", "entrada"}:
                direction = Direction.credit
                amount = abs(raw_amt)
            else:
                # fallback pelo sinal
                direction = infer_direction(raw_amt)
                amount = abs(raw_amt)
        else:
            direction = infer_direction(raw_amt)
            amount = abs(raw_amt)

        txs.append(
            Transaction(
                id=str(uuid.uuid4()),
                posted_date=posted_date,
                description=description,
                amount=amount,
                direction=direction,
            )
        )
    return txs


def transactions_to_df(txs: list[Transaction]) -> pd.DataFrame:
    rows = []
    for t in txs:
        d = t.model_dump()

        # normalizar opcionais para evitar NaN no CSV
        if d.get("account") is None:
            d["account"] = ""
        if d.get("merchant") is None:
            d["merchant"] = ""

        # serializar tags como JSON string para round-trip seguro
        tags = d.get("tags")
        d["tags_json"] = json.dumps(tags or [], ensure_ascii=False)

        # opcional: remove a coluna tags (lista) para não virar "['x']"
        d.pop("tags", None)

        rows.append(d)

    return pd.DataFrame(rows)
