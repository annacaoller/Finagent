from __future__ import annotations

import json
from pathlib import Path

from finagent.pipelines.report import build_report, write_report


def _write_json(p: Path, obj) -> None:
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def test_build_report_reads_artifacts_and_writes_outputs(tmp_path: Path):
    run_dir = tmp_path / "run_1"
    run_dir.mkdir(parents=True, exist_ok=True)

    _write_json(
        run_dir / "run.json",
        {
            "run_id": "run_1",
            "inputs": {"mode": "personal", "provider": "csv", "source_files": ["x.csv"], "source_hashes": {}},
            "summary": {"tx_count": 3, "date_min": "2026-01-01", "date_max": "2026-01-03", "currency": "BRL"},
        },
    )

    _write_json(
        run_dir / "metrics.json",
        {
            "metrics": {
                "totals": {"income": 1000.0, "expenses": 350.0, "net": 650.0},
                "expenses_by_category": {"groceries": 300.0, "entertainment": 50.0},
            }
        },
    )

    _write_json(
        run_dir / "alerts.json",
        {
            "alerts": [
                {"severity": "high", "type": "budget_exceeded", "message": "Budget exceeded for groceries", "category": "groceries"}
            ]
        },
    )

    _write_json(
        run_dir / "forecast.json",
        {
            "forecast": {
                "forecast_next_month": [
                    {"month": "2026-02", "category": "groceries", "forecast_amount": 300.0},
                    {"month": "2026-02", "category": "entertainment", "forecast_amount": 50.0},
                ],
                "assumptions": {"method": "mean_last_n_months", "n_months": 1},
            }
        },
    )

    result = build_report(run_dir, mode="personal")
    assert isinstance(result.report, dict)
    assert result.report["schema_version"] == "1"
    assert result.report["totals"]["income"] == 1000.0
    assert result.report["totals"]["expenses"] == 350.0
    assert result.report["totals"]["net"] == 650.0
    assert isinstance(result.report["alerts"], list)
    assert "Forecast" in result.text

    out_json, out_pretty, out_txt = write_report(run_dir, result)
    assert out_json.exists()
    assert out_pretty.exists()
    assert out_txt.exists()
