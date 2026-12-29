"""Run the three new audit methods and write results/*.json (plus a short stdout summary).

Does not modify the model, frozen files, or data/real_bets. Commit of this folder is local only.
"""
from __future__ import annotations

import traceback
from pathlib import Path

from common import RESULTS, write_json
import leakage_detective
import ev_inspector
import stress_tester


def main() -> dict:
    RESULTS.mkdir(parents=True, exist_ok=True)
    errors = {}
    leakage = ev = stress = None
    try:
        leakage = leakage_detective.run()
    except Exception as e:
        errors["leakage"] = traceback.format_exc()
        print("LEAKAGE FAILED:", e)
    try:
        ev = ev_inspector.run()
    except Exception as e:
        errors["ev"] = traceback.format_exc()
        print("EV FAILED:", e)
    try:
        stress = stress_tester.run()
    except Exception as e:
        errors["stress"] = traceback.format_exc()
        print("STRESS FAILED:", e)
    summary = {
        "schema": "audit_suite_summary_v1",
        "source_thread": "https://x.com/Rusty_Bill/status/2120266980137767335",
        "methods_implemented": [
            "1. Data Leakage Detective",
            "4. Expected Value Inspector",
            "8. Performance Stress Tester",
        ],
        "model_modified": False,
        "leakage_summary": None if leakage is None else leakage.get("summary"),
        "ev_summary_by_family": None if ev is None else ev.get("summary_by_family"),
        "locked_nov10_panel": None if ev is None else ev.get("locked_nov10_panel"),
        "stress_durable_edge_statement": None if stress is None else stress.get("durable_edge_statement"),
        "errors": errors,
    }
    write_json(RESULTS / "summary.json", summary)
    return summary


if __name__ == "__main__":
    main()
    print("Wrote", RESULTS / "summary.json")
