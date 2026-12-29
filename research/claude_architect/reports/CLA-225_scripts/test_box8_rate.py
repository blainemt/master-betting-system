#!/usr/bin/env python3
"""Unit tests for box8_rate.py (CLA-225, NFL-09).

STATUS: NOT EXECUTED (python3 refused in the CLA-225 runner). Every expected
value below was produced by the jq reference program and, for T03-T08, also
checked by hand in the report (section 5). Run with:  pytest -q test_box8_rate.py

Fixture (tests/fixture_runs.jsonl, 319 rows): weeks 1-13 of one matchup.
  P1 (AAA): 11 runs a game, boxes [6,7,8,7,6,8,7,7,0,null,12] -> 8 charted, 2 of
            them 8+; 2 yards against 8+, 5 otherwise; even-numbered runs neutral.
  P2 (BBB): 12 runs a game, boxes [7,7,7,8,6,6,7,7,7,7,5,7] -> 12 charted, 1 of 8+.
  P3 (AAA): no runs at all.
  NGS: P1 25% on 10 attempts every week, plus a week-0 season-total row at 99%;
       P2 one row in week 11.
  Targets: week 10 (180 charted league runs -> default league share) and
           week 12 (220 charted -> measured league share 0.15).
"""
import copy
import json
import os

import box8_rate as b

HERE = os.path.dirname(os.path.abspath(__file__))
FIX = os.path.join(HERE, "tests", "fixture_runs.jsonl")
EXP = os.path.join(HERE, "tests", "expected_shadow_fixture.jsonl")


def load(path):
    with open(path) as fh:
        return [json.loads(x) for x in fh if x.strip()]


def run(rows):
    return b.shadow_rows(rows, generated_at_utc="X")


def pick(out, game, pid):
    return [r for r in out if r["game_id"] == game and r["player_id"] == pid][0]


def close(a, e, tol=1e-6):
    if a is None or e is None:
        return a is None and e is None
    return abs(a - e) <= tol


ROWS = load(FIX)
OUT = run(ROWS)
W10, W12 = "2026_10_AAA_BBB", "2026_12_AAA_BBB"


def test_t01_matches_jq_reference_rows():
    exp = load(EXP)
    assert len(OUT) == len(exp) == 6
    for got, want in zip(OUT, exp):
        for k, v in want.items():
            if k == "generated_at_utc":
                continue
            if k == "features":
                assert set(got[k]) == set(v)
                for fk, fv in v.items():
                    assert close(got[k][fk], fv), (want["player_id"], fk)
            else:
                assert got[k] == v, (want["player_id"], k)


def test_t02_uncharted_runs_leave_numerator_and_denominator():
    f = pick(OUT, W10, "P1")["features"]
    assert f["p_box8_carries_asof"] == 64          # 8 games x 8 charted, not 88 runs
    assert close(f["p_uncharted_share"], 0.272727)  # box 0, null and 12 are uncharted
    assert close(f["p_box8_raw_asof"], 0.25)


def test_t03_player_window_is_capped_at_eight_games():
    assert pick(OUT, W10, "P1")["features"]["p_window_games"] == 8   # 9 prior games exist


def test_t04_defence_window_is_six_games():
    f = pick(OUT, W10, "P1")["features"]
    assert f["d_window_games"] == 6 and f["d_box8_charted_asof"] == 48


def test_t05_shrinkage_arithmetic():
    f = pick(OUT, W10, "P1")["features"]
    assert close(f["p_box8_rate_asof"], (16 + 40 * 0.20) / (64 + 40))   # 0.230769
    assert close(f["d_box8_rate_asof"], (12 + 30 * 0.20) / (48 + 30))   # 0.230769


def test_t06_league_share_default_then_measured():
    assert close(pick(OUT, W10, "P1")["features"]["mu"], 0.20)   # 180 charted < 200
    assert close(pick(OUT, W12, "P1")["features"]["mu"], 0.15)   # 33 / 220


def test_t07_expected_rate_is_logit_additive():
    assert close(pick(OUT, W10, "P1")["features"]["box8_exp"], 0.36 / 1.36)   # 0.264706
    assert close(pick(OUT, W10, "P2")["features"]["box8_exp"], 0.06639)
    assert close(pick(OUT, W12, "P1")["features"]["box8_exp"], 0.289718)


def test_t08_yards_split_needs_ten_and_twenty_carries():
    assert close(pick(OUT, W10, "P1")["features"]["p_ypc_box8_delta_asof"], -3.0)
    assert pick(OUT, W10, "P2")["features"]["p_ypc_box8_delta_asof"] is None   # 8 carries vs 8+


def test_t09_neutral_situation_filter():
    assert close(pick(OUT, W10, "P1")["features"]["d_box8_neutral_asof"], (6 + 30 * 0.20) / (24 + 30))
    assert close(pick(OUT, W12, "P2")["features"]["d_box8_neutral_asof"], 0.068182)


def test_t10_player_without_history_falls_back_to_league_share():
    r = pick(OUT, W10, "P3")
    assert r["status"] == "NO_PLAYER_HISTORY" and "BOX8_THIN" in r["flags"]
    assert close(r["features"]["p_box8_rate_asof"], 0.20)
    assert close(r["features"]["box8_exp"], r["features"]["d_box8_rate_asof"])


def test_t11_no_future_information():
    """Corrupt every run and NGS row from week 12 on: nothing may change."""
    mut = copy.deepcopy(ROWS)
    for r in mut:
        if r.get("src") == "run" and r["t"] >= 202612:
            r["box"], r["yds"] = 11, 99
        if r.get("src") == "ngs" and r["t"] >= 202612:
            r["pct8"] = 99
    assert run(mut) == OUT


def test_t12_same_week_rows_are_excluded():
    mut = [r for r in copy.deepcopy(ROWS) if not (r.get("src") == "run" and r["t"] == 202610)]
    a = [r for r in run(mut) if r["game_id"] == W10]
    assert a == [r for r in OUT if r["game_id"] == W10]


def test_t13_no_source_gives_null_features_not_defaults():
    out = run([r for r in ROWS if r.get("src") in ("sched", "cand")])
    assert len(out) == 6
    for r in out:
        assert r["status"] == "NO_BOX_SOURCE" and r["box_tier"] == "none" and r["flags"] == []
        assert r["features"]["box8_exp"] is None and r["features"]["p_box8_rate_asof"] is None
        assert r["features"]["d_box8_rate_asof"] is None and r["features"]["mu"] is None


def test_t14_ngs_week_zero_rows_are_dropped():
    f = pick(OUT, W10, "P1")["features"]
    assert close(f["p_ngs8_rate_asof"], 0.25) and f["p_ngs8_weeks"] == 8   # not pulled to 0.99
    assert pick(OUT, W10, "P2")["features"]["p_ngs8_rate_asof"] is None
    assert close(pick(OUT, W12, "P2")["features"]["p_ngs8_rate_asof"], 0.0833)


def test_t15_flags_and_status():
    assert pick(OUT, W10, "P2")["status"] == "OK" and pick(OUT, W10, "P2")["flags"] == ["BOX8_LOW"]
    assert pick(OUT, W10, "P1")["status"] == "THIN"            # defence faced 48 charted < 60
    assert "BOX8_CHART_GAP" in pick(OUT, W10, "P1")["flags"]   # 27% of the window uncharted


def test_t16_shadow_contract():
    keys = set(OUT[0])
    for r in OUT:
        assert set(r) == keys and len(r) == 31 and len(r["features"]) == 18
        assert r["schema_version"] == "cla225.nfl09.v1" and r["mode"] == "shadow"
        assert r["promoted"] is False and r["action"] == "NONE"
        assert r["leg_adjust_pp"] == 0 and r["max_stake_change_usd"] == 0


def test_t18_week_z_needs_eight_defences():
    exp = load(os.path.join(HERE, "tests", "expected_final_fixture.jsonl"))
    got = b.add_week_z(OUT)
    assert len(got) == len(exp) == 6
    for g, e in zip(got, exp):
        assert len(g["features"]) == 20
        assert g["features"]["d_box8_z_week"] is None and e["features"]["d_box8_z_week"] is None
        assert g["features"]["d_week_defences"] == e["features"]["d_week_defences"] == 2
        assert g["flags"] == e["flags"]


def test_t19_week_z_arithmetic_and_defence_flags():
    exp = load(os.path.join(HERE, "tests", "expected_final_min2.jsonl"))
    got = b.add_week_z(OUT, min_defences=2)
    for g, e in zip(got, exp):
        assert close(g["features"]["d_box8_z_week"], e["features"]["d_box8_z_week"])
        assert g["flags"] == e["flags"]
    assert close(pick(got, W10, "P1")["features"]["d_box8_z_week"], 1.0)    # two defences -> +1 / -1
    assert close(pick(got, W10, "P2")["features"]["d_box8_z_week"], -1.0)
    assert "BOX8_DEF_LIGHT" in pick(got, W10, "P2")["flags"]               # 72 charted >= 60
    assert "BOX8_DEF_HEAVY" not in pick(got, W10, "P1")["flags"]           # 48 charted < 60
    assert pick(OUT, W10, "P2")["flags"] == ["BOX8_LOW"]                   # input rows not mutated


def test_t17_high_flag_fires_only_on_ok_rows():
    old = b.HIGH_CUT
    try:
        b.HIGH_CUT = 0.05
        out = run(ROWS)
        assert "BOX8_HIGH" in pick(out, W10, "P2")["flags"]        # status OK
        assert "BOX8_HIGH" not in pick(out, W10, "P1")["flags"]    # status THIN
    finally:
        b.HIGH_CUT = old
