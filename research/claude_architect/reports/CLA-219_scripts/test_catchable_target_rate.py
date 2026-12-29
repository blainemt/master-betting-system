#!/usr/bin/env python3
"""Unit tests for catchable_target_rate.py (CLA-219).

NOT EXECUTED in the session that wrote them: Python was refused by the runner.
Golden numbers come from the jq reference run on 2026-12-27 (README.md):
  - text fixtures: 13 of 13 passed in jq (tests_text_fixtures.jsonl)
  - Godwin / Ertz box rows: values printed by the jq build
Run:  python3 -m pytest -q test_catchable_target_rate.py
 or:  python3 test_catchable_target_rate.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import catchable_target_rate as ctr  # noqa: E402


def _rows(season_weeks, tgt, rec, air):
    return [{"season": s, "week": w, "targets": t, "receptions": r, "air_yards": a}
            for (s, w), t, r, a in zip(season_weeks, tgt, rec, air)]


def _godwin_hist():
    """16 synthetic games whose last-8 and last-16 sums equal the real week-16 row
    (tgt8 34, rec8 22, air8 185; tgt16 70, rec16 54, air16 337)."""
    sw = [(2025, w) for w in range(11, 19)] + [(2026, w) for w in range(1, 9)]
    tgt = [5, 5, 5, 5, 4, 4, 4, 4] + [5, 5, 4, 4, 4, 4, 4, 4]
    rec = [4] * 8 + [3, 3, 3, 3, 3, 3, 2, 2]
    air = [19] * 8 + [25, 25, 25, 25, 25, 20, 20, 20]
    return _rows(sw, tgt, rec, air)


def _ertz_hist():
    """Tight end case: tgt8 51, rec8 36, air8 491; tgt16 72, rec16 50, air16 656."""
    sw = [(2025, w) for w in range(11, 19)] + [(2026, w) for w in range(1, 9)]
    tgt = [3, 3, 3, 3, 3, 2, 2, 2] + [7, 7, 7, 6, 6, 6, 6, 6]
    rec = [2, 2, 2, 2, 2, 2, 1, 1] + [5, 5, 5, 5, 4, 4, 4, 4]
    air = [21, 21, 21, 21, 21, 20, 20, 20] + [62, 62, 62, 61, 61, 61, 61, 61]
    return _rows(sw, tgt, rec, air)


GAME = {"game_id": "2026_09_AAA_BBB", "season": 2026, "week": 9,
        "gameday": "2026-11-08", "gametime": "13:00"}
GEN = "2026-11-08T12:00:00Z"


# ------------------------------------------------------------------ text ----
def test_text_fixtures_match_jq_run():
    n = 0
    with open(os.path.join(HERE, "tests_text_fixtures.jsonl")) as fh:
        for line in fh:
            if not line.strip():
                continue
            fx = json.loads(line)
            got = ctr.classify_pass_text(fx["text"])
            got = None if got is None else {"cls": got["cls"], "r": got["r"]}
            assert got == fx["want"], fx["case"]
            n += 1
    assert n == 13


def test_text_classes_inline():
    c = ctr.classify_pass_text
    assert c("J.Love pass incomplete short middle.")["cls"] == "NOTGT"
    assert c("(Shotgun) C.Williams pass incomplete short right to K.Raymond.") == {
        "cls": "CLEAN", "r": "K.Raymond", "q": "C.Williams", "dep": "short"}
    assert c("(Shotgun) J.Love pass incomplete short right to J.Smith (T.Edwards) [J.Simmons].")["cls"] == "PD"
    assert c("(Shotgun) J.Love pass incomplete deep middle to C.Watson [M.Sweat].")["cls"] == "HIT"
    assert c("J.Love spiked the ball to stop the clock.") is None
    assert c("J.Jacobs up the middle to GB 30 for 3 yards (T.Edwards).") is None
    assert c("J.Love sacked at GB 20 for -7 yards (M.Sweat).") is None
    assert c(None) is None
    two = c("(Shotgun) J.Love pass short left to S.Williams for 14 yards, TOUCHDOWN. "
            "TWO-POINT CONVERSION ATTEMPT. J.Love pass to M.Golden is incomplete. ATTEMPT FAILS.")
    assert two["cls"] == "CMP" and two["r"] == "S.Williams"


def test_short_names():
    assert ctr.short_key("Ja.Williams") == "J.Williams"
    assert ctr.short_key("A.St.Brown") == "A.St.Brown"
    assert ctr.short_name("Amon-Ra St. Brown") == "A.St.Brown"
    assert ctr.short_name("Chris Godwin Jr.") == "C.Godwin"
    assert ctr.short_name("Jaxon Smith-Njigba") == "J.Smith-Njigba"


def test_text_counts_never_count_untargeted():
    plays = [{"r": "K.Raymond", "cls": "CLEAN"}, {"r": None, "cls": "NOTGT"},
             {"r": "K.Raymond", "cls": "CMP"}, {"r": "K.Raymond", "cls": "PD"},
             {"r": "K.Raymond", "cls": "HIT"}, {"r": "K.Raymond", "cls": "INT"},
             {"r": None, "cls": "INT"}]
    assert ctr.text_counts(plays) == {"n": 5, "cmp": 1, "pd": 1, "clean": 1, "hit": 1, "itc": 1}


def test_shrunk_dev_golden_and_minimum():
    # Godwin, week 16: 17 text targets, 2 clean + 1 hit, league 0.19311 -> -0.00496 (jq)
    d = ctr.shrunk_dev(3, 17, 0.19311, ctr.TEXT_K_RECV, ctr.TEXT_MIN_RECV)
    assert abs(d - (-0.00496)) < 1e-5
    assert ctr.shrunk_dev(3, 14, 0.19311, ctr.TEXT_K_RECV, ctr.TEXT_MIN_RECV) is None
    assert ctr.shrunk_dev(0, 0, None, 40.0, 0) is None


def test_text_state_twin():
    recv = {"n": 17, "cmp": 12, "pd": 0, "clean": 2, "hit": 1, "itc": 2}
    team = {"n": 104, "cmp": 70, "pd": 10, "clean": 16, "hit": 4, "itc": 4}
    s = ctr.text_state(recv, team, 0.19311)
    assert abs(s["catchable_twin"] - 0.81185) < 1e-5          # jq: 0.81185
    assert s["team_uncatch_dev"] is not None and s["n_tgt"] == 17
    thin = ctr.text_state({"n": 3, "cmp": 3, "pd": 0, "clean": 0, "hit": 0, "itc": 0}, None, 0.2)
    assert thin["uncatch_dev"] is None and thin["team_uncatch_dev"] is None
    assert abs(thin["catchable_twin"] - 0.8) < 1e-12            # falls back to the league rate


# --------------------------------------------------------------- charted ----
def test_charted_counts_skip_untargeted_throwaways_and_spikes():
    rows = [
        {"receiver_player_id": "A", "is_catchable_ball": "True", "is_drop": "False"},
        {"receiver_player_id": "A", "is_catchable_ball": "TRUE", "is_drop": "True"},
        {"receiver_player_id": "A", "is_catchable_ball": "False", "is_contested_ball": 1},
        {"receiver_player_id": "", "is_catchable_ball": "False"},                      # no target
        {"receiver_player_id": "A", "is_catchable_ball": "False", "is_throw_away": "True"},
        {"receiver_player_id": "A", "is_catchable_ball": "False", "qb_spike": 1},
    ]
    c = ctr.charted_counts(rows)
    assert c["charted_targets"] == 3 and c["catchable"] == 2
    assert c["drops"] == 1 and c["contested"] == 1
    assert abs(c["catchable_rate"] - 2.0 / 3.0) < 1e-12
    assert ctr.charted_counts([])["catchable_rate"] is None


# ------------------------------------------------------------------- box ----
def test_box_golden_wide_receiver():
    f = ctr.box_features(_godwin_hist(), "WR", 2026, 9)
    b = f["box"]
    assert (b["tgt8"], b["rec8"], b["air8"], b["tgt16"], b["rec16"], b["air16"]) == (34, 22, 185, 70, 54, 337)
    assert abs(b["croe8"] - (-0.01173)) < 6e-6
    assert abs(b["croe16"] - 0.00474) < 6e-6
    assert abs(b["catch_heat"] - (-0.01648)) < 6e-6
    assert abs(b["cr8"] - 0.64437) < 6e-6
    assert f["status"] == "OK" and b["catch_heat_third"] == "cold" and b["profile_cold_catch"] is False
    assert f["feature_max_week"] == 202608


def test_box_golden_tight_end():
    b = ctr.box_features(_ertz_hist(), "TE", 2026, 9)["box"]
    assert abs(b["croe8"] - 0.019302766750905694) < 1e-9
    assert abs(b["croe16"] - 0.016135626545841046) < 1e-9
    assert abs(b["catch_heat"] - 0.003167140205064648) < 1e-9
    assert abs(b["cr8"] - 0.6852601626016259) < 1e-9
    assert b["catch_heat_third"] == "hot" and b["profile_cold_catch"] is False


def test_no_lookahead():
    h = _godwin_hist()
    base = ctr.box_features(h, "WR", 2026, 9)
    same_week = {"season": 2026, "week": 9, "targets": 15, "receptions": 15, "air_yards": 300}
    future = {"season": 2026, "week": 12, "targets": 15, "receptions": 0, "air_yards": 300}
    assert ctr.box_features(h + [same_week, future], "WR", 2026, 9) == base
    old = {"season": 2024, "week": 18, "targets": 15, "receptions": 15, "air_yards": 10}
    assert ctr.box_features(h + [old], "WR", 2026, 9) == base      # two seasons back is out of window


def test_status_rules():
    h = _godwin_hist()
    assert ctr.box_features(h[-3:], "WR", 2026, 9)["status"] == "NO_HISTORY"
    low = [dict(r, targets=2, receptions=1) for r in h]
    f = ctr.box_features(low, "WR", 2026, 9)
    assert f["status"] == "LOW_VOLUME"
    assert f["box"]["catch_heat_third"] is None and f["box"]["profile_cold_catch"] is None
    empty = ctr.box_features([], "TE", 2026, 1)
    assert empty["status"] == "NO_HISTORY" and empty["feature_max_week"] is None
    try:
        ctr.box_features(h, "RB", 2026, 9)
        raise AssertionError("RB must be rejected")
    except ValueError:
        pass


def test_third_boundaries_are_inclusive():
    h = _godwin_hist()
    heat = ctr.box_features(h, "WR", 2026, 9)["box"]["catch_heat"]
    saved = ctr.HEAT_CUTS["WR"]
    try:
        ctr.HEAT_CUTS["WR"] = (heat, heat + 1.0)
        assert ctr.box_features(h, "WR", 2026, 9)["box"]["catch_heat_third"] == "cold"
        ctr.HEAT_CUTS["WR"] = (heat - 1.0, heat)
        assert ctr.box_features(h, "WR", 2026, 9)["box"]["catch_heat_third"] == "hot"
        ctr.HEAT_CUTS["WR"] = (heat - 1.0, heat + 1.0)
        assert ctr.box_features(h, "WR", 2026, 9)["box"]["catch_heat_third"] == "mid"
    finally:
        ctr.HEAT_CUTS["WR"] = saved


def test_qb_change():
    assert ctr.qb_change("A", "A") == 0
    assert ctr.qb_change("A", "B") == 1
    assert ctr.qb_change(None, "B") is None and ctr.qb_change("A", "") is None


# ------------------------------------------------------------ shadow row ----
def _state(hist=None, pos="WR", announced=None, prev=None):
    return ctr.make_state_row(GAME, "AAA", "BBB", "00-0000001", "Test Player", pos,
                              hist if hist is not None else _godwin_hist(), GEN,
                              announced_qb_id=announced, prev_passer=prev)


def test_state_row_invariants():
    row = _state()
    assert row["schema"] == "cla219.nfl03.v1" and row["promoted"] is False
    assert row["advice"] == {"p_adjust": 0, "stake_adjust_usd": 0, "veto": False}
    assert row["kickoff_utc"] == "2026-11-08T18:00:00Z"
    assert row["feature_max_week"] == 202608 and row["tier"] == "box_twin"
    assert row["notes_by_leg"]["NO|rec_yards|0.90-0.95"] == ["CEIL_COLD_STREAK"]
    assert row["notes_by_leg"]["YES|floor|ge0.90"] == ["FLOOR_QB_UNCONFIRMED"]
    assert ctr.validate_state_row(row) is True
    json.dumps(row)   # serialisable


def test_state_row_refuses_kicked_off_game_and_lookahead():
    try:
        ctr.make_state_row(GAME, "AAA", "BBB", "x", "X", "WR", _godwin_hist(), "2026-11-08T18:00:00Z")
        raise AssertionError("must refuse a game at or after kickoff")
    except ValueError:
        pass
    row = _state()
    row["feature_max_week"] = 202609
    try:
        ctr.validate_state_row(row)
        raise AssertionError("must refuse look-ahead")
    except ValueError:
        pass
    row = _state()
    row["advice"]["p_adjust"] = -0.02
    try:
        ctr.validate_state_row(row)
        raise AssertionError("shadow rows may not carry an adjustment")
    except ValueError:
        pass


def test_kickoff_conversion_handles_daylight_time():
    assert ctr._iso(ctr.kickoff_utc("2026-12-27", "13:00")) == "2026-12-27T18:00:00Z"   # EST
    assert ctr._iso(ctr.kickoff_utc("2026-09-13", "13:00")) == "2026-09-13T17:00:00Z"   # EDT


def test_leg_notes_rules():
    cold = _state()                                   # cold third, no profile flag
    assert ctr.leg_notes(cold, "rec_yards", "NO", 0.93) == ["CEIL_COLD_STREAK"]
    assert ctr.leg_notes(cold, "receptions", "no", 0.90) == ["CEIL_COLD_STREAK"]
    assert ctr.leg_notes(cold, "rec_yards", "NO", 0.95) == []        # outside the tested band
    assert ctr.leg_notes(cold, "rec_yards", "NO", 0.89) == []
    assert ctr.leg_notes(cold, "rec_yards", "YES", 0.30, rung=100) == []   # not hot
    assert ctr.leg_notes(cold, "rec_yards", "YES", 0.95) == ["FLOOR_QB_UNCONFIRMED"]
    hot = _state(_ertz_hist(), "TE", announced="QB2", prev={"id": "QB1", "name": "Q One"})
    assert ctr.leg_notes(hot, "receptions", "YES", 0.20, rung=8) == ["BREAKOUT_HOT_STREAK_OVERRATED"]
    assert ctr.leg_notes(hot, "receptions", "YES", 0.20, rung=6) == []     # only the top rung
    assert ctr.leg_notes(hot, "rec_yards", "YES", 0.20) == []              # rung unknown -> no note
    assert ctr.leg_notes(hot, "receptions", "YES", 0.92) == ["FLOOR_QB_CHANGE"]
    same = _state(_ertz_hist(), "TE", announced="QB1", prev={"id": "QB1", "name": "Q One"})
    assert ctr.leg_notes(same, "receptions", "YES", 0.92) == []
    thin = _state(_godwin_hist()[-3:])
    assert thin["notes_by_leg"] is None
    assert ctr.leg_notes(thin, "rec_yards", "NO", 0.93) == []
    assert ctr.leg_notes(cold, "rush_yards", "NO", 0.93) == []             # other markets untouched


def test_profile_flag_only_on_yards_ceiling():
    h = [dict(r, receptions=1) for r in _godwin_hist()]       # very low catch rate -> profile flag
    row = _state(h)
    assert row["box"]["profile_cold_catch"] is True
    assert "CEIL_DEEP_PROFILE" in ctr.leg_notes(row, "rec_yards", "NO", 0.92)
    assert "CEIL_DEEP_PROFILE" not in ctr.leg_notes(row, "receptions", "NO", 0.92)


# ------------------------------------------------------------ evaluation ----
def test_cell_stats_hand_values():
    legs = [{"p": 0.9, "y": 1, "wk": 1}, {"p": 0.9, "y": 1, "wk": 1},
            {"p": 0.9, "y": 0, "wk": 2}, {"p": 0.9, "y": 1, "wk": 2}]
    c = ctr.cell_stats(legs)
    assert c["n"] == 4 and c["clusters"] == 2
    assert abs(c["hit"] - 0.75) < 1e-12 and abs(c["gap"] + 0.15) < 1e-12
    assert abs(c["brier"] - 0.21) < 1e-12
    assert abs(c["se"] - 0.25) < 1e-12
    assert ctr.cell_stats([]) is None


def test_contrast_sign():
    legs = []
    for i in range(6):
        legs.append({"p": 0.9, "y": 1 if i < 4 else 0, "wk": i, "f": 1})
        legs.append({"p": 0.9, "y": 1, "wk": i, "f": 0})
    x = ctr.contrast(legs, lambda l: l["f"] == 1)
    assert abs(x["diff"] - (-1.0 / 3.0)) < 1e-12
    assert x["se"] > 0 and x["t"] < 0
    assert ctr.contrast(legs[:6], lambda l: l["f"] == 1) is None    # under five legs a side


if __name__ == "__main__":
    tests = sorted(k for k in globals() if k.startswith("test_"))
    for name in tests:
        globals()[name]()
        print("ok", name)
    print("%d passed" % len(tests))
