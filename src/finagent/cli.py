from __future__ import annotations

from datetime import datetime
from pathlib import Path
import json
import hashlib

import typer
from rich.console import Console

from finagent.core.models import Mode, RunInputs, RunSummary, RunState
from finagent.config import load_app_config
from finagent.logging import get_logger, log_event

from finagent.providers.csv_provider import CsvProvider
from finagent.pipelines.ingest import guess_column_map, normalize_transactions, transactions_to_df
from finagent.pipelines.categorize import load_rules_engine, categorize_transactions
from finagent.pipelines.analyze import analyze_enriched_csv
from finagent.pipelines.report import print_report

console = Console()
logger = get_logger()

app = typer.Typer(help="FinAgent - personal/business finance agent (MVP v0.1)")
run_app = typer.Typer(help="Run the pipeline (ingest + normalize + categorize).")
app.add_typer(run_app, name="run")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def ensure_runs_index(runs_dir: Path) -> Path:
    runs_dir.mkdir(parents=True, exist_ok=True)
    index_path = runs_dir / "index.json"
    if not index_path.exists():
        index_path.write_text(json.dumps({"runs": []}, indent=2), encoding="utf-8")
    return index_path


def append_run_index(index_path: Path, run_id: str, created_at: str, mode: str, provider: str) -> None:
    data = json.loads(index_path.read_text(encoding="utf-8"))
    data["runs"].append({"run_id": run_id, "created_at": created_at, "mode": mode, "provider": provider})
    index_path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


@run_app.command("csv")
def run_csv(
    csv: Path = typer.Option(..., exists=True, readable=True, help="Path to CSV statement."),
    mode: Mode = typer.Option(Mode.personal, help="personal or business"),
    out_dir: Path = typer.Option(None, help="Optional custom output dir. If provided, artifacts are written there."),
):
    cfg = load_app_config(mode)
    runs_dir = cfg.runs_dir
    configs_dir = cfg.configs_dir

    run_id = datetime.utcnow().strftime("%Y%m%d_%H%M%S_%f")
    created_at = datetime.utcnow()

    # if out_dir provided, we write artifacts exactly to that folder
    run_dir = out_dir if out_dir else (runs_dir / run_id)
    run_dir.mkdir(parents=True, exist_ok=True)

    # index only when using default runs/<id>
    if out_dir is None:
        index_path = ensure_runs_index(runs_dir)
        append_run_index(index_path, run_id, created_at.isoformat(), mode.value, "csv")

    file_hash = sha256_file(csv)
    inputs = RunInputs(
        mode=mode,
        provider="csv",
        source_files=[str(csv)],
        source_hashes={str(csv): file_hash},
    )

    provider = CsvProvider()
    df_raw = provider.load(csv)

    cmap = guess_column_map(df_raw)
    txs = normalize_transactions(df_raw, cmap)

    if len(txs) > 0:
        dates = [t.posted_date for t in txs]
        summary = RunSummary(tx_count=len(txs), date_min=min(dates), date_max=max(dates))
    else:
        summary = RunSummary(tx_count=0)

    state = RunState(
        run_id=run_id,
        created_at=created_at,
        inputs=inputs,
        summary=summary,
        artifacts={},
    )

    # copy input
    raw_copy_path = run_dir / "input.csv"
    raw_copy_path.write_bytes(csv.read_bytes())

    # normalized
    df_norm = transactions_to_df(txs)
    norm_path = run_dir / "transactions.normalized.csv"
    df_norm.to_csv(norm_path, index=False, encoding="utf-8")
    state.artifacts["normalized_csv"] = str(norm_path)

    # categorize
    engine = load_rules_engine(configs_dir=configs_dir, mode=mode.value)
    enriched_txs, cat_stats = categorize_transactions(txs, engine)
    df_enriched = transactions_to_df(enriched_txs)

    enriched_path = run_dir / "transactions.enriched.csv"
    df_enriched.to_csv(enriched_path, index=False, encoding="utf-8")
    state.artifacts["enriched_csv"] = str(enriched_path)
    state.categorization = cat_stats

    # run.json
    run_json_path = run_dir / "run.json"
    run_json_path.write_text(state.model_dump_json(indent=2), encoding="utf-8")

    log_event(
        logger,
        "run_created",
        run_id=run_id,
        mode=mode.value,
        input=str(csv),
        tx_count=summary.tx_count,
        date_min=str(summary.date_min) if summary.date_min else None,
        date_max=str(summary.date_max) if summary.date_max else None,
        rule_count=cat_stats.rule_count,
        avg_confidence=cat_stats.avg_confidence,
    )

    console.print(f"[bold green]Run created:[/bold green] {run_id}")
    console.print(f"Output folder: {run_dir}")
    console.print("Artifacts:")
    console.print(" - run.json")
    console.print(" - input.csv")
    console.print(" - transactions.normalized.csv")
    console.print(" - transactions.enriched.csv")


@app.command("analyze")
def analyze(
    run_id: str = typer.Option(..., help="Run id under runs/<run_id>/"),
    mode: Mode = typer.Option(Mode.personal, help="personal or business"),
):
    """
    Analyze an existing run (requires transactions.enriched.csv).
    Outputs: metrics.json, alerts.json (and updates run.json).
    """
    cfg = load_app_config(mode)
    runs_dir = cfg.runs_dir
    configs_dir = cfg.configs_dir

    run_dir = runs_dir / run_id
    if not run_dir.exists():
        raise typer.BadParameter(f"Run folder not found: {run_dir}")

    enriched_path = run_dir / "transactions.enriched.csv"
    if not enriched_path.exists():
        raise typer.BadParameter(f"Missing artifact: {enriched_path}")

    metrics, alerts = analyze_enriched_csv(enriched_path, configs_dir=configs_dir, mode=mode.value)

    metrics_path = run_dir / "metrics.json"
    alerts_path = run_dir / "alerts.json"

    metrics_path.write_text(json.dumps(metrics.metrics, indent=2, ensure_ascii=False), encoding="utf-8")
    alerts_path.write_text(
        json.dumps([a.model_dump() for a in alerts.alerts], indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    run_json_path = run_dir / "run.json"
    if run_json_path.exists():
        data = json.loads(run_json_path.read_text(encoding="utf-8"))
        data.setdefault("artifacts", {})
        data["artifacts"]["metrics_json"] = str(metrics_path)
        data["artifacts"]["alerts_json"] = str(alerts_path)
        data["alerts"] = [a.model_dump() for a in alerts.alerts]
        data["metrics"] = metrics.metrics
        run_json_path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

    log_event(logger, "analyze_done", run_id=run_id, alerts=len(alerts.alerts))
    console.print(f"[bold green]Analyze done:[/bold green] {run_id}")
    console.print("Artifacts:")
    console.print(" - metrics.json")
    console.print(" - alerts.json")


@app.command("report")
def report(
    run_id: str = typer.Option(..., help="Run id under runs/<run_id>/"),
    mode: Mode = typer.Option(Mode.personal, help="personal or business"),
):
    """
    Print a human-readable report for a run (requires metrics.json + alerts.json).
    """
    cfg = load_app_config(mode)
    run_dir = cfg.runs_dir / run_id
    if not run_dir.exists():
        raise typer.BadParameter(f"Run folder not found: {run_dir}")

    print_report(run_dir)


def main() -> None:
    # IMPORTANT: this must call the Typer app, so `python -m finagent.cli ...` works
    app()


if __name__ == "__main__":
    main()
