from __future__ import annotations

from pathlib import Path
import json
from typing import Any

from rich.console import Console
from rich.table import Table

console = Console()


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def print_report(run_dir: Path) -> None:
    metrics_path = run_dir / "metrics.json"
    alerts_path = run_dir / "alerts.json"

    if not metrics_path.exists():
        raise FileNotFoundError(f"Missing metrics.json: {metrics_path}")
    if not alerts_path.exists():
        raise FileNotFoundError(f"Missing alerts.json: {alerts_path}")

    metrics = load_json(metrics_path)
    alerts = load_json(alerts_path)

    totals = metrics.get("totals", {})
    console.print("\n[bold]FinAgent Report[/bold]")
    console.print(f"Run folder: {run_dir}")

    # Totals table
    t = Table(title="Totals", show_header=True, header_style="bold")
    t.add_column("Income")
    t.add_column("Expenses")
    t.add_column("Net")
    t.add_row(
        f"{totals.get('income', 0):.2f}",
        f"{totals.get('expenses', 0):.2f}",
        f"{totals.get('net', 0):.2f}",
    )
    console.print(t)

    # Top categories
    top_cats = metrics.get("top_categories", [])
    t2 = Table(title="Top Categories (Expenses)", show_header=True, header_style="bold")
    t2.add_column("Category")
    t2.add_column("Amount")
    for item in top_cats[:10]:
        t2.add_row(str(item.get("category")), f"{float(item.get('amount', 0)):.2f}")
    console.print(t2)

    # Alerts
    t3 = Table(title=f"Alerts ({len(alerts)})", show_header=True, header_style="bold")
    t3.add_column("Severity")
    t3.add_column("Type")
    t3.add_column("Message")
    for a in alerts:
        t3.add_row(str(a.get("severity")), str(a.get("type")), str(a.get("message")))
    console.print(t3)
