import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("mve", [
    "COMBO-1",
    {"event_ticker": "COMBO", "market_ticker": "COMBO-1"},
    {"event_ticker": "COMBO"},
    None,
    [],
])
def test_load_tickets_accepts_old_and_new_mve(tmp_path, monkeypatch, mve):
    spec = importlib.util.spec_from_file_location(
        "nightly_test_build_legs", ROOT / "research/loss_autopsy/build_legs.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    (tmp_path / "data").mkdir()
    legs = [{"ticker": "KXNBATOTAL-26DEC25OKCMIN-242", "side": "yes"}]
    rows = [
        {"event": "combo_fill", "ticker": "COMBO-1", "mve": mve, "legs": legs,
         "ts_pt": "2026-12-25T09:30:00-08:00", "slate_date": "2026-12-25"},
        {"event": "missed_legs_final_regrade", "ticker": "COMBO-1", "tag": "T1",
         "n_legs": 1, "n_missed_final": 0, "won": True, "pnl": 10.0,
         "stake": 2.5, "settled_time": "2026-12-25T20:00:00-08:00"},
    ]
    (tmp_path / "data/real_kalshi_combos.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in rows))
    monkeypatch.setattr(mod, "ROOT", str(tmp_path) + "/")
    tickets = mod.load_tickets()
    assert len(tickets) == 1
    assert tickets[0]["legs"] == legs
    assert tickets[0]["slate_date"] == "2026-12-25"


def test_partial_correction_recovers_every_miss_and_void(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location(
        "nightly_test_build_legs", ROOT / "research/loss_autopsy/build_legs.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    (tmp_path / "data").mkdir()
    names = [f"KXNBATOTAL-26DEC25OKCMIN-{n}" for n in range(240, 244)]
    rows = [
        {"event": "combo_fill", "ticker": "C", "mve": {"market_ticker": "C"},
         "legs": [{"ticker": n, "side": "no"} for n in names]},
        {"event": "settlement", "ticker": "C", "pnl": -2.5, "stake": 2.5,
         "won": False, "settled_time": "2026-12-25T20:00:00-08:00"},
        {"event": "missed_legs_final_regrade", "ticker": "C", "tag": "T",
         "is_correction": True, "n_legs": 4, "pnl": None, "won": False,
         "newly_final_den_misses": [{"ticker": names[1], "side": "no"}]},
        {"row_type": "leg_grades", "ticker": "C", "graded_complete": True,
         "n_unfinalized": 0,
         "legs": [{"market_ticker": n, "side": "no", "outcome": o}
                  for n, o in zip(names, ["miss", "miss", "void", "hit"])]},
    ]
    (tmp_path / "data/real_kalshi_combos.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in rows))
    monkeypatch.setattr(mod, "ROOT", str(tmp_path) + "/")
    ticket = mod.load_tickets()[0]
    assert ticket["missed"] == {(names[0], "no"), (names[1], "no")}
    assert ticket["voided"] == {(names[2], "no")}
    assert ticket["n_missed"] == 2
    assert ticket["pnl"] == -2.5


def test_market_ticker_grading_fields(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location(
        "nightly_test_build_legs", ROOT / "research/loss_autopsy/build_legs.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    (tmp_path / "data").mkdir()
    rows = [
        {"event": "combo_fill", "ticker": "C", "legs": [
            {"ticker": "A", "side": "yes"}, {"ticker": "B", "side": "no"}]},
        {"event": "missed_legs_final_regrade", "ticker": "C", "tag": "T",
         "n_legs": 2, "n_missed_final": 1, "won": False, "pnl": -2.5,
         "stake": 2.5, "settled_time": None,
         "missed_legs_final": [{"market_ticker": "A", "side": "yes"}],
         "voided_legs": [{"market_ticker": "B", "side": "no"}]},
    ]
    (tmp_path / "data/real_kalshi_combos.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in rows))
    monkeypatch.setattr(mod, "ROOT", str(tmp_path) + "/")
    ticket = mod.load_tickets()[0]
    assert ticket["missed"] == {("A", "yes")}
    assert ticket["voided"] == {("B", "no")}
