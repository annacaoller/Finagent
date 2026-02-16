from __future__ import annotations

import json
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Optional

import pandas as pd
import typer
from rich.console import Console
from rich.table import Table

from finagent.core.config import AppConfig, Mode
from finagent.core.models import Direction, Transaction
from finagent.pipelines.analyze import analyze_enriched_csv
from finagent.pipelines.categorize import categorize_transactions, load_rules_engine
from finagent.pipelines.normalize import CsvColumnMap, normalize_csv_statement
from finagent.utils.fs import ensure_dir, write_json

from finagent.pipelines.forecast import forecast_from_enriched


app = typer.Typer(no_args_is_help=True, add_completion=True)
run_app = typer.Typer(no_args_is_help=True, add_completion=False)
console = Console()


def _cat_method_str(t: Transaction) -> str:
    """
    Evita Pylance reclamar de `.value` quando categorization_method pode ser None.
    """
    m = t.categorization_method
    if m is None:
        return ""
    v = getattr(m, "value", None)
    return str(v) if v is not None else str(m)


def _transactions_to_enriched_df(txs: list[Transaction]) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    for t in txs:
        rows.append(
            {
                "id": str(t.id),
                "posted_date": t.posted_date.isoformat(),
                "description": t.description,
                "amount": float(t.amount),
                "direction": t.direction.value if isinstance(t.direction, Direction) else str(t.direction),
                "currency": t.currency,
                "account": t.account or "",
                "merchant": t.merchant or "",
                "category": t.category or "",
                "confidence": float(t.confidence) if t.confidence is not None else "",
                "categorization_method": _cat_method_str(t),
                "tags": json.dumps(t.tags or [], ensure_ascii=False),
            }
        )
    return pd.DataFrame(rows)


@run_app.command("csv")
def run_csv(
    csv: Path = typer.Option(..., "--csv", exists=True, dir_okay=False, readable=True),
    mode: Mode = typer.Option(Mode.personal, "--mode"),
    out_dir: Optional[Path] = typer.Option(None, "--out-dir"),
    configs_dir: Path = typer.Option(Path("configs"), "--configs-dir"),
):
    cfg = AppConfig(mode=mode)

    run_id = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    run_dir = out_dir if out_dir is not None else (cfg.runs_dir / run_id)
    ensure_dir(run_dir)

    df_raw = pd.read_csv(csv)

    cmap = CsvColumnMap(
        date="posted_date",
        description="description",
        amount="amount",
        direction="direction",
        account=None,
        currency="currency",
    )

    df_norm, txs, meta = normalize_csv_statement(df_raw=df_raw, column_map=cmap)

    (run_dir / "input.csv").write_text(df_raw.to_csv(index=False), encoding="utf-8")
    (run_dir / "transactions.normalized.csv").write_text(df_norm.to_csv(index=False), encoding="utf-8")

    engine = load_rules_engine(configs_dir=configs_dir, mode=mode.value)
    enriched_txs, cat_stats = categorize_transactions(txs, engine)

    df_enriched = _transactions_to_enriched_df(enriched_txs)
    (run_dir / "transactions.enriched.csv").write_text(df_enriched.to_csv(index=False), encoding="utf-8")

    run_json = {
        "run_id": run_id,
        "mode": mode.value,
        "input": str(csv),
        "artifacts": {
            "input_csv": str(run_dir / "input.csv"),
            "normalized_csv": str(run_dir / "transactions.normalized.csv"),
            "enriched_csv": str(run_dir / "transactions.enriched.csv"),
        },
        "summary": meta,
        "categorization": asdict(cat_stats),
    }
    write_json(run_dir / "run.json", run_json)

    console.print(
        json.dumps(
            {
                "event": "run_created",
                "run_id": run_id,
                "mode": mode.value,
                "input": str(csv),
                **(meta or {}),
                "rule_count": cat_stats.rule_count,
                "avg_confidence": cat_stats.avg_confidence,
            },
            ensure_ascii=False,
        )
    )


@app.command("analyze")
def analyze(
    run_id: str = typer.Option(..., "--run-id"),
    mode: Mode = typer.Option(Mode.personal, "--mode"),
    configs_dir: Path = typer.Option(Path("configs"), "--configs-dir"),
    runs_dir: Path = typer.Option(Path("runs"), "--runs-dir"),
):
    run_dir = runs_dir / run_id
    enriched_path = run_dir / "transactions.enriched.csv"
    if not enriched_path.exists():
        raise typer.BadParameter(f"Missing artifact: {enriched_path}")

    metrics_result, alerts_result = analyze_enriched_csv(enriched_path, configs_dir=configs_dir, mode=mode.value)
    write_json(run_dir / "metrics.json", metrics_result.model_dump())
    write_json(run_dir / "alerts.json", alerts_result.model_dump())

    console.print(json.dumps({"event": "analyze_done", "run_id": run_id, "alerts": len(alerts_result.alerts)}))


@app.command("report")
def report(
    run_id: str = typer.Option(..., "--run-id"),
    runs_dir: Path = typer.Option(Path("runs"), "--runs-dir"),
):
    run_dir = runs_dir / run_id
    metrics_path = run_dir / "metrics.json"
    alerts_path = run_dir / "alerts.json"
    if not metrics_path.exists():
        raise typer.BadParameter(f"Missing artifact: {metrics_path}")
    if not alerts_path.exists():
        raise typer.BadParameter(f"Missing artifact: {alerts_path}")

    metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
    alerts = json.loads(alerts_path.read_text(encoding="utf-8"))

    console.print("")
    console.print("FinAgent Report")
    console.print(f"Run folder: {run_dir}")

    totals = metrics.get("metrics", {}).get("totals", {})
    income = float(totals.get("income", 0.0))
    expenses = float(totals.get("expenses", 0.0))
    net = float(totals.get("net", 0.0))

    t1 = Table(title="Totals")
    t1.add_column("Income")
    t1.add_column("Expenses")
    t1.add_column("Net")
    t1.add_row(f"{income:.2f}", f"{expenses:.2f}", f"{net:.2f}")
    console.print(t1)

    top_cats = metrics.get("metrics", {}).get("expenses_by_category", {})
    t2 = Table(title="Top Categories (Expenses)")
    t2.add_column("Category")
    t2.add_column("Amount")
    for cat, amt in sorted(top_cats.items(), key=lambda kv: kv[1], reverse=True)[:10]:
        t2.add_row(str(cat), f"{float(amt):.2f}")
    console.print(t2)

    alert_list = alerts.get("alerts", [])
    t3 = Table(title=f"Alerts ({len(alert_list)})")
    t3.add_column("Severity")
    t3.add_column("Type")
    t3.add_column("Message")
    for a in alert_list[:20]:
        t3.add_row(str(a.get("severity", "")), str(a.get("type", "")), str(a.get("message", "")))
    console.print(t3)
    console.print("")

@app.command("forecast")
def forecast(
    run_id: str = typer.Option(..., "--run-id", help="Run id folder name under runs/."),
    mode: Mode = typer.Option(Mode.personal, "--mode", help="personal or business"),
    configs_dir: Path = typer.Option(Path("configs"), "--configs-dir", help="Configs directory (default: configs/)"),
    runs_dir: Path = typer.Option(Path("runs"), "--runs-dir", help="Runs directory (default: runs/)"),
) -> None:
    """
    Generate a baseline next-month forecast from an existing run (transactions.enriched.csv).

    Writes:
      - forecast.json
      - forecast.pretty.json
    """
    run_dir = runs_dir / run_id
    enriched_path = run_dir / "transactions.enriched.csv"
    if not enriched_path.exists():
        raise typer.BadParameter(f"Missing artifact: {enriched_path}")

    result = forecast_from_enriched(
        enriched_csv=str(enriched_path),
        mode=mode.value,
        configs_dir=str(configs_dir),
    )

    forecast_path = run_dir / "forecast.json"
    forecast_pretty_path = run_dir / "forecast.pretty.json"

    # result.forecast é dict[str, Any]
    forecast_path.write_text(json.dumps(result.forecast, ensure_ascii=False), encoding="utf-8")
    forecast_pretty_path.write_text(json.dumps(result.forecast, ensure_ascii=False, indent=2), encoding="utf-8")

    # Console output (minimal, professional)
    next_rows = result.forecast.get("forecast_next_month", [])
    assumptions = result.forecast.get("assumptions", {})

    typer.echo(json.dumps(
        {"event": "forecast_done", "run_id": run_id, "rows": len(next_rows), "method": assumptions.get("method")},
        ensure_ascii=False,
    ))

    if next_rows:
        table = Table(title="Forecast (Next Month) - Expenses by Category")
        table.add_column("Month", justify="left")
        table.add_column("Category", justify="left")
        table.add_column("Forecast Amount", justify="right")

        for r in next_rows:
            table.add_row(str(r.get("month", "")), str(r.get("category", "")), f"{float(r.get('forecast_amount', 0.0)):.2f}")

        console = Console()
        console.print(table)

    typer.echo("Artifacts:")
    typer.echo(" - forecast.json")
    typer.echo(" - forecast.pretty.json")


def main() -> None:
    app.add_typer(run_app, name="run", help="Run the pipeline (ingest + normalize + categorize).")
    app()


if __name__ == "__main__":
    main()
