from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class ReportResult:
    """
    v0.4 report output.

    report is a JSON-serializable dict.
    text is a human-readable report string.
    """

    report: dict[str, Any]
    text: str


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: Path, obj: Any, pretty: bool = False) -> None:
    if pretty:
        path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=False), encoding="utf-8")
    else:
        path.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")


def _ensure_exists(path: Path, what: str) -> None:
    if not path.exists():
        raise FileNotFoundError(f"Missing {what}: {path}")


def _iso_now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _safe_get_summary(run_state: dict[str, Any]) -> dict[str, Any]:
    summary = run_state.get("summary")
    return summary if isinstance(summary, dict) else {}


def _safe_get_inputs(run_state: dict[str, Any]) -> dict[str, Any]:
    inputs = run_state.get("inputs")
    return inputs if isinstance(inputs, dict) else {}


def build_report(run_dir: Path, mode: str) -> ReportResult:
    """
    Build report.json + report.txt contents from existing run artifacts.

    Required artifacts:
      - run.json
      - metrics.json
      - alerts.json
      - forecast.json (optional: if missing, forecast section will be empty)

    This function does NOT recompute anything.
    """
    run_dir = Path(run_dir)

    run_json = run_dir / "run.json"
    metrics_json = run_dir / "metrics.json"
    alerts_json = run_dir / "alerts.json"
    forecast_json = run_dir / "forecast.json"

    _ensure_exists(run_json, "artifact")
    _ensure_exists(metrics_json, "artifact")
    _ensure_exists(alerts_json, "artifact")

    run_state = _read_json(run_json)
    metrics_obj = _read_json(metrics_json)
    alerts_obj = _read_json(alerts_json)

    # Forecast is optional for report (but recommended)
    forecast_obj: dict[str, Any] | None = None
    if forecast_json.exists():
        forecast_obj = _read_json(forecast_json)

    run_id = str(run_state.get("run_id") or run_dir.name)

    summary = _safe_get_summary(run_state)
    inputs = _safe_get_inputs(run_state)

    # Coverage
    coverage = {
        "tx_count": summary.get("tx_count"),
        "date_min": summary.get("date_min"),
        "date_max": summary.get("date_max"),
        "currency": summary.get("currency"),
    }

    # Totals and categories from metrics.json
    # Current pipeline uses MetricsResult(metrics={...})
    metrics_payload = metrics_obj.get("metrics") if isinstance(metrics_obj, dict) else None
    if not isinstance(metrics_payload, dict):
        metrics_payload = metrics_obj if isinstance(metrics_obj, dict) else {}

    raw_totals = metrics_payload.get("totals")
    totals: dict[str, Any]
    if isinstance(raw_totals, dict):
        totals = raw_totals
    else:
        totals = {}
    expenses_by_category = metrics_payload.get("expenses_by_category")
    if not isinstance(expenses_by_category, dict):
        expenses_by_category = {}

    top_expense_categories = [
        {"category": str(cat), "amount": float(amt)}
        for cat, amt in sorted(expenses_by_category.items(), key=lambda kv: float(kv[1]), reverse=True)
        if float(amt) != 0.0
    ][:10]

    # Alerts from alerts.json
    alerts_payload = alerts_obj.get("alerts") if isinstance(alerts_obj, dict) else None
    if not isinstance(alerts_payload, list):
        alerts_payload = []

    # Forecast section
    forecast_next_month: list[dict[str, Any]] = []
    forecast_assumptions: dict[str, Any] = {}
    if isinstance(forecast_obj, dict):
        f = forecast_obj.get("forecast")
        if isinstance(f, dict):
            nxt = f.get("forecast_next_month")
            if isinstance(nxt, list):
                forecast_next_month = [x for x in nxt if isinstance(x, dict)]
            ass = f.get("assumptions")
            if isinstance(ass, dict):
                forecast_assumptions = ass

    report_obj: dict[str, Any] = {
        "schema_version": "1",
        "run_id": run_id,
        "mode": mode,
        "generated_at": _iso_now(),
        "coverage": coverage,
        "totals": {
            "income": float(totals.get("income", 0.0) or 0.0),
            "expenses": float(totals.get("expenses", 0.0) or 0.0),
            "net": float(totals.get("net", 0.0) or 0.0),
        },
        "top_expense_categories": top_expense_categories,
        "alerts": alerts_payload,
        "forecast_next_month": forecast_next_month,
        "forecast_assumptions": forecast_assumptions,
        "artifacts": {
            "run_json": "run.json",
            "metrics_json": "metrics.json",
            "alerts_json": "alerts.json",
            "forecast_json": "forecast.json" if (forecast_obj is not None) else None,
            "report_json": "report.json",
            "report_txt": "report.txt",
        },
        "inputs": inputs,
    }

    text = _render_report_text(report_obj)
    return ReportResult(report=report_obj, text=text)


def _render_report_text(report_obj: dict[str, Any]) -> str:
    run_id = report_obj.get("run_id", "")
    mode = report_obj.get("mode", "")
    cov = report_obj.get("coverage", {}) if isinstance(report_obj.get("coverage"), dict) else {}
    totals = report_obj.get("totals", {}) if isinstance(report_obj.get("totals"), dict) else {}

    lines: list[str] = []
    lines.append("FinAgent Report")
    lines.append(f"Run ID: {run_id}")
    lines.append(f"Mode: {mode}")
    lines.append(f"Generated at: {report_obj.get('generated_at', '')}")
    lines.append("")

    lines.append("Coverage")
    lines.append(f"Transactions: {cov.get('tx_count')}")
    lines.append(f"Date range: {cov.get('date_min')} to {cov.get('date_max')}")
    lines.append(f"Currency: {cov.get('currency')}")
    lines.append("")

    lines.append("Totals")
    lines.append(f"Income: {totals.get('income'):.2f}")
    lines.append(f"Expenses: {totals.get('expenses'):.2f}")
    lines.append(f"Net: {totals.get('net'):.2f}")
    lines.append("")

    lines.append("Top Expense Categories")
    top = report_obj.get("top_expense_categories")
    if isinstance(top, list) and top:
        for row in top:
            if isinstance(row, dict):
                cat = row.get("category", "")
                amt = float(row.get("amount", 0.0) or 0.0)
                lines.append(f"- {cat}: {amt:.2f}")
    else:
        lines.append("(none)")
    lines.append("")

    lines.append("Alerts")
    alerts = report_obj.get("alerts")
    if isinstance(alerts, list) and alerts:
        for a in alerts:
            if isinstance(a, dict):
                sev = a.get("severity", "")
                typ = a.get("type", "")
                msg = a.get("message", "")
                lines.append(f"- [{sev}] {typ}: {msg}")
    else:
        lines.append("(none)")
    lines.append("")

    lines.append("Forecast (Next Month)")
    frows = report_obj.get("forecast_next_month")
    if isinstance(frows, list) and frows:
        for r in frows:
            if isinstance(r, dict):
                m = r.get("month", "")
                cat = r.get("category", "")
                amt = float(r.get("forecast_amount", 0.0) or 0.0)
                lines.append(f"- {m} {cat}: {amt:.2f}")
    else:
        lines.append("(none)")
    lines.append("")

    return "\n".join(lines)


def write_report(run_dir: Path, result: ReportResult) -> tuple[Path, Path, Path]:
    """
    Writes:
      - report.json
      - report.pretty.json
      - report.txt
    Returns the paths.
    """
    run_dir = Path(run_dir)
    out_json = run_dir / "report.json"
    out_pretty = run_dir / "report.pretty.json"
    out_txt = run_dir / "report.txt"

    _write_json(out_json, result.report, pretty=False)
    _write_json(out_pretty, result.report, pretty=True)
    out_txt.write_text(result.text, encoding="utf-8")

    return out_json, out_pretty, out_txt
