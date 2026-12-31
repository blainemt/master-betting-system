#!/usr/bin/env python3
"""FBQ-988 — Kalshi-vs-sportsbook divergence at entry on real legs.

Research-only reproducibility driver. The completed derived tables live in
research/freebuff_runs/fbq988_work/. Default mode rebuilds the report artifacts
from final_eval.json; --full reruns the staged analysis scripts in order from
the saved intermediates (no raw data mutation, no bets, no network/API calls).

Outputs:
  research/freebuff_runs/fbq988_env_kalshi_vs_book_divergence_at_entry_real_legs.md
  research/freebuff_runs/fbq988_env_kalshi_vs_book_divergence_at_entry_real_legs.json
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / "research" / "freebuff_runs" / "fbq988_work"
REPORT = ROOT / "research" / "freebuff_runs" / "fbq988_env_kalshi_vs_book_divergence_at_entry_real_legs"

STAGES = [
    "combine_primary.py",
    "eval_primary.py",
    "b1_close.py",
    "feature_discovery.py",
    "finalize_ledger.py",
    "build_report.py",
]


def run(script: str) -> None:
    path = WORK / script
    if not path.exists():
        raise SystemExit(f"missing work script: {path}")
    print(f"[fbq988] running {script}", flush=True)
    subprocess.run([sys.executable, str(path)], cwd=ROOT, check=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--full",
        action="store_true",
        help="rerun all staged derived-table/analysis scripts before building the report",
    )
    args = parser.parse_args()
    if args.full:
        for stage in STAGES:
            run(stage)
    else:
        run("build_report.py")
    print(f"[fbq988] wrote {REPORT}.md and {REPORT}.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
