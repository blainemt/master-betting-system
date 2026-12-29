"""BUG-053 (Dec 16 2026).

1) place_combo.enrich_cal_p passed the Kalshi series ('KXNBAPTS', ...) to engine.alt_ladder.cal_prob, whose family()
   only treats labels starting with 'PROP' as props. Props were scored as game lines (w=0 -> cal_p = ask), so the
   EV gate (>= 1.05) could not pass. Unknown labels must now get no cal_p instead of the ask.
2) leg_provenance_check read slate_planner legs (cal_status='family_table_shrink', no cal_source column) as raw.
"""
import csv
import json
from pathlib import Path

import pytest

from engine.alt_ladder import cal_prob, load_params
from scripts.place_combo import alt_ladder_market, enrich_cal_p
import scripts.leg_provenance_check as lpc

ROOT = Path(__file__).resolve().parents[1]
P = load_params()


def _prop(**kw):
    leg = dict(t="KXNBAPTS-26DEC16CLEORL-ORLABLACK0-25", market="KXNBAPTS", ser="KXNBAPTS", sport="nba",
               stat_type="points", side="no", model_p=0.90, ask=0.86)
    leg.update(kw)
    return leg


def test_series_labelled_prop_gets_prop_blend_not_ask():
    legs, joint, notes = enrich_cal_p([_prop()])
    want = cal_prob(0.90, 0.86, "nba", "PROP:player_points", P)
    assert joint == pytest.approx(want)
    assert joint != pytest.approx(0.86)
    assert legs[0]["cal_p_source"] == "alt_ladder.cal_prob"


def test_series_label_matches_prop_label_for_every_pool_series():
    for ser, sport in (("KXNBAPTS", "nba"), ("KXNBAREB", "nba"), ("KXNBAAST", "nba"), ("KXNBA3PT", "nba"),
                       ("KXNHLPTS", "nhl"), ("KXNHLGOAL", "nhl"), ("KXNHLAST", "nhl")):
        leg = dict(market=ser, sport=sport, model_p=0.80, ask=0.86)
        _, joint, _ = enrich_cal_p([leg])
        assert joint == pytest.approx(cal_prob(0.80, 0.86, sport, "PROP", P)), ser


def test_prop_recognised_from_ticker_when_market_missing():
    leg = _prop()
    for k in ("market", "ser", "stat_type"):
        leg.pop(k)
    leg["ticker"] = leg.pop("t")
    assert alt_ladder_market(leg) == "PROP:KXNBAPTS"


def test_existing_prop_label_unchanged():
    assert alt_ladder_market({"market": "PROP:player_points"}) == "PROP:player_points"
    _, joint, _ = enrich_cal_p([dict(sport="nba", market="PROP:player_points", model_p=0.90, ask=0.86)])
    assert joint == pytest.approx(cal_prob(0.90, 0.86, "nba", "PROP:player_points", P))


def test_game_lines_keep_game_family():
    for m in ("TOTAL", "SPREAD", "ML", "KXNBATOTAL", "KXNCAAMBGAME", "KXNBATEAMTOTAL", "KXNHLSPREAD"):
        assert alt_ladder_market({"market": m}) == m
    _, joint, _ = enrich_cal_p([dict(sport="nba", market="KXNBATOTAL", model_p=0.90, ask=0.86)])
    assert joint == pytest.approx(0.86)  # game-line cells are ask-only (w=0) by design


def test_unknown_market_is_refused_not_scored_as_ask():
    legs, joint, notes = enrich_cal_p([dict(sport="nba", market="KXMYSTERY", model_p=0.90, ask=0.86)])
    assert joint is None
    assert any("not recognized" in n for n in notes)


def test_today_pool_no_longer_cal_equals_ask():
    pool = ROOT / "research/live_snipe/dec16_bp/pool_live.json"
    if not pool.exists():
        pytest.skip("Dec 16 pool not present")
    L = json.loads(pool.read_text())["legs"]
    same = 0
    for l in L:
        _, j, _ = enrich_cal_p([l])
        assert j is not None
        same += abs(j - l["ask"]) < 1e-12
    assert same == 0


def _classify(leg):
    lpc.probe_calibrator()
    L = lpc.normalize(leg, {"file": "t", "ts": None, "mtime": None}, "kalshi")
    return lpc.classify_p_cal(L)[0]


def test_planner_family_table_shrink_counts_as_calibrated():
    leg = dict(leg_id="KXNBAPTS-26DEC16CLEORL-ORLABLACK0-25|no", sport="NBA", model_p="0.9426",
               model_p_cal="0.9253", kalshi_ask="0.94", cal_status="family_table_shrink")
    assert _classify(leg) == "calibrated"


def test_planner_uncalibrated_status_still_raw():
    leg = dict(ticker="KXNCAAMB-x", sport="NCAAB", model_p=0.9, model_p_cal=0.9, ask=0.88,
               cal_status="UNCALIBRATED_paper_model")
    assert _classify(leg) == "raw"


def test_missing_cal_source_without_planner_status_still_raw_when_calibrator_off():
    lpc.probe_calibrator()
    if lpc.CAL_STATE["live"] is True:
        pytest.skip("calibrator live")
    assert _classify(dict(ticker="KXNBAPTS-x", sport="nba", model_p=0.9, p_cal=0.88, ask=0.86)) == "raw"


def test_explicit_raw_cal_source_wins_over_planner_status():
    leg = dict(ticker="KXNBAPTS-x", sport="nba", model_p=0.9, p_cal=0.88, ask=0.86,
               cal_source="raw", cal_status="family_table_shrink")
    assert _classify(leg) == "raw"


def test_planner_csv_today_is_calibrated():
    f = ROOT / "research/slate_planner/2026-12-16_leg_pool_1500.csv"
    if not f.exists():
        pytest.skip("planner pool not present")
    rows = list(csv.DictReader(open(f)))
    assert rows and all(_classify(r) == "calibrated" for r in rows if r["cal_status"] == "family_table_shrink")
