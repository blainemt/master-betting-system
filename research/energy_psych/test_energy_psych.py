"""Unit tests for research/energy_psych shadow model & anti-leakage guarantees."""
import json
from pathlib import Path

from research.energy_psych import get_player_energy_psych_adjustment, travel_metrics

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "research" / "energy_psych"


def test_travel_metrics():
    miles, tz, east, alt = travel_metrics("NBA", "LAL", "DEN")
    assert 800 < miles < 950
    assert tz == 1 and east == 1 and alt == 5280


def test_shadow_api_contract():
    adj = get_player_energy_psych_adjustment(
        sport="NBA",
        player="Jayson Tatum",
        team="BOS",
        opponent="DEN",
        game_date="2026-12-31",
        stat="player_points",
        side="yes",
        base_prob=0.55,
        context={"is_b2b": 1, "rotation_trust_delta": 3.0, "acwr_7_28": 1.25},
    )
    assert adj["shadow_only"] is True
    assert 0.0 < adj["adj_prob"] < 1.0
    assert adj["features_used"] >= 2


def test_artifacts_and_preholdout_guard():
    rep = json.loads((OUT / "validation_report.json").read_text())
    assert rep["pre_holdout_cutoff"] == "2026-12-28"
    for sp, info in rep["data_sources"].items():
        assert info["dates"][1] < "2026-12-28", f"Holdout leak in {sp}: {info['dates']}"
    ledger = [json.loads(l) for l in (OUT / "multiple_testing_ledger.jsonl").read_text().splitlines() if l.strip()]
    assert len(ledger) >= 50
    assert all("bh_q" in r and "bh_pass" in r for r in ledger)
    assert (OUT / "tracker.jsonl").exists()
    assert (OUT / "SUMMARY.md").exists()
    assert (OUT / "summary.json").exists()
