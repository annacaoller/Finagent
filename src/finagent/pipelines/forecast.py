from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any

import pandas as pd


@dataclass(frozen=True)
class ForecastResult:
    """
    Minimal forecasting output for v0.3 (rules-based, baseline).

    `forecast` is a dict with:
      - "history_monthly": list[dict] monthly totals by category
      - "forecast_next_month": list[dict] next month forecast by category
      - "assumptions": dict for transparency
    """
    forecast: dict[str, Any]


def _ensure_month_col(df: pd.DataFrame, posted_date_col: str = "posted_date") -> pd.DataFrame:
    """
    Ensure a 'month' column exists in YYYY-MM format.

    Avoid pandas `.dt.*` because Pylance frequently flags it as unknown.
    """
    out = df.copy()

    if "month" in out.columns:
        out["month"] = out["month"].astype(str)
        return out

    dt = pd.to_datetime(out[posted_date_col], errors="coerce")
    out["month"] = dt.map(lambda x: x.strftime("%Y-%m") if pd.notna(x) else "")

    return out


def _monthly_totals(df: pd.DataFrame) -> pd.DataFrame:
    """
    Aggregate monthly totals per category (debits only).
    Expects columns: month, category, amount, optionally direction.
    """
    work = df.copy()

    if "direction" in work.columns:
        work = work[work["direction"].astype(str).str.lower().eq("debit")]

    work["amount"] = pd.to_numeric(work["amount"], errors="coerce").fillna(0.0)
    work["category"] = work["category"].astype(str).fillna("other")
    work["month"] = work["month"].astype(str)

    # Use agg with named output to avoid rename/reset_index typing warnings
    monthly = (
        work.groupby(["month", "category"], as_index=False)
        .agg(monthly_amount=("amount", "sum"))
    )

    return monthly


def _infer_next_month_str(month_strs: list[str]) -> str:
    """
    Given existing YYYY-MM strings, infer the next month as YYYY-MM.
    """
    parsed: list[pd.Timestamp] = []
    for m in month_strs:
        try:
            parsed.append(pd.to_datetime(f"{m}-01", errors="raise"))
        except Exception:
            continue

    if parsed:
        last = max(parsed)
    else:
        last = pd.Timestamp(date.today().replace(day=1))

    next_month = (last + pd.offsets.MonthBegin(1)).to_pydatetime()
    return f"{next_month.year:04d}-{next_month.month:02d}"


def forecast_from_enriched(
    enriched_csv: str,
    mode: str,
    configs_dir: str | None = None,
) -> ForecastResult:
    """
    Baseline forecasting for v0.3.

    Reads transactions.enriched.csv and produces:
    - monthly history totals by category (expenses)
    - naive next month forecast per category based on mean of last up to 3 months
    """
    _ = configs_dir  # reserved for later (scenario configs, horizons, etc.)

    df = pd.read_csv(enriched_csv)

    required = {"posted_date", "category", "amount"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Missing required columns in enriched CSV: {sorted(missing)}")

    df = _ensure_month_col(df, posted_date_col="posted_date")
    monthly = _monthly_totals(df)

    history = monthly.sort_values(["month", "category"]).to_dict(orient="records")

    months_sorted = sorted([m for m in monthly["month"].astype(str).unique() if m])
    last3 = months_sorted[-3:] if len(months_sorted) >= 3 else months_sorted

    recent = monthly[monthly["month"].isin(last3)].copy() if last3 else monthly.copy()

    if recent.empty:
        return ForecastResult(
            forecast={
                "history_monthly": history,
                "forecast_next_month": [],
                "assumptions": {
                    "method": "mean_last_n_months",
                    "n_months": 0,
                    "note": "No debit/expense rows found to forecast.",
                    "mode": mode,
                },
            }
        )

    per_cat = (
        recent.groupby("category", as_index=False)
        .agg(forecast_amount=("monthly_amount", "mean"))
    )

    next_month = _infer_next_month_str(months_sorted)

    forecast_rows = per_cat.sort_values("category").to_dict(orient="records")
    for r in forecast_rows:
        r["month"] = next_month

    return ForecastResult(
        forecast={
            "history_monthly": history,
            "forecast_next_month": forecast_rows,
            "assumptions": {
                "method": "mean_last_n_months",
                "n_months": len(last3),
                "months_used": last3,
                "mode": mode,
                "note": "Naive baseline: averages last N months of expenses per category.",
            },
        }
    )
