import subprocess
import sys
from pathlib import Path


def test_cli_run_and_analyze_smoke(tmp_path: Path):
    # cria um CSV mínimo no tmp
    csv = tmp_path / "stmt.csv"
    csv.write_text(
        "posted_date,description,amount,direction,currency\n"
        "2026-01-02,SALARIO,1000,credit,BRL\n"
        "2026-01-03,NETFLIX,50,debit,BRL\n",
        encoding="utf-8",
    )

    # roda "run csv" com out_dir controlado
    run_dir = tmp_path / "run"
    cmd = [
        sys.executable,
        "-m",
        "finagent.cli",
        "run",
        "csv",
        "--csv",
        str(csv),
        "--mode",
        "personal",
        "--out-dir",
        str(run_dir),
    ]
    p = subprocess.run(cmd, capture_output=True, text=True)
    assert p.returncode == 0, f"stdout={p.stdout}\nstderr={p.stderr}"

    # mais robusto: acha enriched mesmo se futuramente criar subpastas
    matches = list(run_dir.rglob("transactions.enriched.csv"))
    assert matches, f"transactions.enriched.csv not found under {run_dir}. stdout={p.stdout} stderr={p.stderr}"
