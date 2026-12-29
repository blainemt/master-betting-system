"""Unit tests for first_read_target_share.py (CLA-223, catalog NFL-07).

NOT EXECUTED in the authoring session: the runner refused every python3 call. Every
golden number below was printed by the jq implementation (README.md, programs S1 and C1)
on the same synthetic fixtures, which are also saved as JSONL under tests/. A failure
here therefore means the Python port differs from the executed jq logic.

Run from the repository root:
    python3 -m pytest -q -p no:cacheprovider research/claude_architect/reports/CLA-223_scripts/test_first_read_target_share.py
"""
import copy
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import first_read_target_share as fr  # noqa: E402

NOW = datetime(2026, 12, 27, 13, 36, 6, tzinfo=timezone.utc)


# ------------------------------------------------------------------ fixtures
def make_pg():
    """Team AAA, weeks 1-9 of 2026. Week 9 is the game being predicted, so its rows are a
    planted leak: W1 drops to 1 target and W2 jumps to 15. Nothing may read them."""
    rows = []
    for w in range(1, 10):
        g = f"2026_0{w}_AAA_BBB"
        game = [
            {"pid": "W1", "nm": "Alpha One", "pos": "WR", "tgt": 1 if w == 9 else 10, "ray": 100},
            {"pid": "W2", "nm": "Beta Two", "pos": "WR", "tgt": 15 if w == 9 else 5, "ray": 50},
            {"pid": "T1", "nm": "Tee One", "pos": "TE", "tgt": 3, "ray": 10},
            {"pid": "R1", "nm": "Rusher One", "pos": "RB", "tgt": 2, "ray": 0},
            {"pid": "W3", "nm": "Gamma Three Jr.", "pos": "WR",
             "tgt": 2 if w <= 5 else 6, "ray": 20 if w <= 5 else 60},
        ]
        if w >= 6:
            game.append({"pid": "N1", "nm": "New Guy", "pos": "WR", "tgt": 1, "ray": 5})
        for r in game:
            r.update({"s": 2026, "w": w, "st": "REG", "g": g, "tm": "AAA", "opp": "BBB"})
        rows.extend(game)
    return rows


SCHED = [
    {"g": "2026_09_AAA_BBB", "s": 2026, "w": 9, "gameday": "2099-01-03", "gametime_et": "13:00",
     "away": "AAA", "home": "BBB", "final": False},
    {"g": "2026_09_CCC_DDD", "s": 2026, "w": 9, "gameday": "2099-01-03", "gametime_et": "13:00",
     "away": "CCC", "home": "DDD", "final": True},
    {"g": "2026_09_AAA_EEE", "s": 2026, "w": 9, "gameday": "2026-09-01", "gametime_et": "13:00",
     "away": "AAA", "home": "EEE", "final": False},
]
ROSTER = {
    "W1": {"pid": "W1", "tm": "AAA", "status": "ACT"},
    "W2": {"pid": "W2", "tm": "AAA", "status": "RES"},
    "W3": {"pid": "W3", "tm": "AAA", "status": "ACT"},
    "T1": {"pid": "T1", "tm": "ZZZ", "status": "ACT"},
}


def make_targets():
    """Four charted games. Per game: W1 six first reads and one second read; W2 two first,
    two second, one scramble drill; T1 one first, one checkdown; R1 one designed screen and
    two checkdowns. Game 1 adds an R1 screen labelled read 1 (must count as designed);
    game 4 adds one unlabelled W2 target."""
    rows = []
    for w in range(1, 5):
        plays = ([("W1", "WR", "1", 0)] * 6 + [("W1", "WR", "2", 0)]
                 + [("W2", "WR", "1", 0)] * 2 + [("W2", "WR", "2", 0)] * 2
                 + [("W2", "WR", "SD", 0), ("T1", "TE", "1", 0), ("T1", "TE", "CHK", 0),
                    ("R1", "RB", "DES", 1), ("R1", "RB", "CHK", 0), ("R1", "RB", "CHK", 0)])
        if w == 1:
            plays.append(("R1", "RB", "1", 1))
        if w == 4:
            plays.append(("W2", "WR", "", 0))
        for i, (rid, pos, read, scr) in enumerate(plays, start=1):
            rows.append({"g": f"2026_0{w}_AAA_BBB", "s": 2026, "w": w, "play_id": i, "tm": "AAA",
                         "receiver_id": rid, "pos": pos, "read_thrown": read, "is_screen_pass": scr})
    return rows


@pytest.fixture(scope="module")
def table():
    with open(HERE / "band_table.json", "r", encoding="utf-8") as fh:
        return json.load(fh)


@pytest.fixture()
def rows(table):
    out = fr.upcoming_shadow(make_pg(), SCHED, table, ROSTER, {}, NOW)
    return {r["player_id"]: r for r in out}


# ------------------------------------------------------------------ primitives
def test_band_edges():
    assert fr.band(0.0999) == 0
    assert fr.band(0.10) == 1
    assert fr.band(0.1599) == 2
    assert fr.band(0.2599) == 5
    assert fr.band(0.26) == 6
    assert fr.band(0.60) == 6


def test_read_class():
    assert fr.read_class("1") == "fr"
    assert fr.read_class(1) == "fr"
    assert fr.read_class("1.0") == "fr"
    assert fr.read_class("2") == "r2"
    assert fr.read_class("chk") == "chk"
    assert fr.read_class("SD") == "sd"
    assert fr.read_class("DES") == "des"
    assert fr.read_class("") == "unk"
    assert fr.read_class(None) == "unk"
    assert fr.read_class("1", is_screen_pass=1) == "des"  # a screen is never a first read


def test_r4_rounds_like_jq():
    assert fr.r4(None) is None
    assert fr.r4(0.41884816) == 0.4188
    assert fr.r4(-0.048478) == -0.0485
    assert fr.r4(1.0) == 1.0


def test_kickoff_utc():
    assert fr.kickoff_utc("2099-01-03", "13:00") == datetime(2099, 1, 3, 18, 0, tzinfo=timezone.utc)
    assert fr.kickoff_utc("2026-12-27", "20:20") == datetime(2026, 12, 28, 1, 20, tzinfo=timezone.utc)


# ------------------------------------------------------------------ twin tier, golden values
def test_schedule_guards_and_row_set(rows):
    # the final game and the game whose kickoff has passed are skipped; no running back row;
    # team BBB has no history so it produces nothing
    assert sorted(rows) == ["N1", "T1", "W1", "W2", "W3"]
    assert {r["game_id"] for r in rows.values()} == {"2026_09_AAA_BBB"}
    assert all(r["kickoff_utc"] == "2099-01-03T18:00:00Z" for r in rows.values())
    assert all(len(r) == 37 for r in rows.values())


def test_golden_w1_alpha(rows):
    r = rows["W1"]
    f = r["features"]
    assert r["status"] == "OK_TWIN_ONLY" and r["first_read_tier"] == "twin_only"
    assert (r["window_games"], r["window_targets"], r["window_team_targets"]) == (8, 80, 191)
    assert r["asof_through_week_code"] == 202608
    assert f["ts"] == 0.4188 and f["fra_twin"] == 0.4571 and f["ays"] == 0.5079
    assert f["lead"] == 1.0 and f["ts3"] == 0.3704 and f["ts_trend"] == -0.0485
    assert f["ts_cv"] == 0.0973 and f["team_rb_share"] == 0.0838 and f["ts_band"] == 6
    assert r["flags"] == ["FR_TWIN_ALPHA", "FR_TWIN_FADING", "FR_TWIN_DEEP_ROLE"]
    assert r["p_twin"]["rec2_yes"] == 0.939 and r["p_twin_cell_n"] == 1173
    assert f["fr_share"] is None  # no charted file, so charted fields stay null


def test_golden_w3_rising(rows):
    r = rows["W3"]
    f = r["features"]
    assert f["ts"] == 0.1466 and f["fra_twin"] == 0.16 and f["ays"] == 0.1778
    assert f["ts3"] == 0.2222 and f["ts_trend"] == 0.0756 and f["ts_cv"] == 0.4334
    assert f["ts_band"] == 2 and r["flags"] == ["FR_TWIN_RISING"]
    assert r["p_twin"]["rec2_yes"] == 0.7016 and r["p_twin_cell_n"] == 1074
    assert r["player_key"] == "gammathreejr"


def test_golden_w2_t1_and_roster(rows):
    w2, t1 = rows["W2"], rows["T1"]
    assert w2["features"]["ts"] == 0.2094 and w2["features"]["ts_band"] == 4
    assert w2["p_twin"]["rec2_yes"] == 0.8789 and w2["p_twin_cell_n"] == 931
    assert w2["roster_status"] == "RES" and w2["flags"] == ["ROSTER_NOT_ACTIVE"]
    assert t1["features"]["ts"] == 0.1257 and t1["features"]["fra_twin"] == 0.1371
    assert t1["features"]["ays"] == 0.0508 and t1["features"]["ts_band"] == 1
    assert t1["p_twin"]["rec2_yes"] == 0.7335 and t1["p_twin_cell_n"] == 470
    assert t1["flags"] == ["ROSTER_NOT_ACTIVE"]  # roster row is with another team


def test_thin_history(rows):
    r = rows["N1"]
    assert r["status"] == "NO_HISTORY" and r["first_read_tier"] == "none"
    assert r["window_games"] == 3 and r["p_twin"] is None and r["p_twin_cell_n"] is None
    assert r["features"]["ts"] is None and r["features"]["ts_band"] is None
    assert r["roster_status"] is None and r["flags"] == ["ROSTER_NOT_ACTIVE"]


def test_no_lookahead(table):
    base = fr.upcoming_shadow(make_pg(), SCHED, table, ROSTER, {}, NOW)
    leak = make_pg()
    for r in leak:
        if r["w"] == 9:
            r["tgt"] = 40  # rewrite the game being predicted
    assert fr.upcoming_shadow(leak, SCHED, table, ROSTER, {}, NOW) == base
    past = make_pg()
    for r in past:
        if r["w"] == 8 and r["pid"] == "W1":
            r["tgt"] = 0  # an earlier game must matter
    changed = {r["player_id"]: r for r in fr.upcoming_shadow(past, SCHED, table, ROSTER, {}, NOW)}
    assert changed["W1"]["features"]["ts"] != 0.4188


def test_out_of_panel(table):
    pg = make_pg()
    for r in pg:
        if r["pid"] == "T1":
            r["tgt"] = 2  # last-four average 2.0 is under the 3-target panel rule
    out = {r["player_id"]: r for r in fr.upcoming_shadow(pg, SCHED, table, ROSTER, {}, NOW)}
    assert out["T1"]["status"] == "OUT_OF_PANEL"
    assert out["T1"]["p_twin"] is None and out["T1"]["features"]["ts"] is not None


# ------------------------------------------------------------------ band table
def test_band_table_shrinkage():
    panel = []
    for i in range(90):  # other bands: 71 of 90 hit the first rung
        panel.append({"mk": "rec", "k": "WR", "s": 2025, "w": 1, "ts": 0.20,
                      "y": [1 if i < 71 else 0, 0, 0, 0, 0, 0, 0]})
    for i in range(10):  # band 6: 9 of 10 hit
        panel.append({"mk": "rec", "k": "WR", "s": 2025, "w": 2, "ts": 0.30,
                      "y": [1 if i < 9 else 0, 0, 0, 0, 0, 0, 0]})
    t = fr.build_band_table(panel)
    assert t["cells"]["rec|WR"]["n"] == 100 and t["cells"]["rec|WR"]["p"][0] == 0.8
    assert t["cells"]["rec|WR|6"]["n"] == 10
    assert t["cells"]["rec|WR|6"]["p"][0] == 0.825  # (9 + 30 * 0.80) / (10 + 30)
    assert t["trained_through"] == 202502
    early = fr.build_band_table(panel, max_week_code=202502)  # walk-forward cut
    assert early["n_rows"] == 90 and "rec|WR|6" not in early["cells"]


# ------------------------------------------------------------------ charted tier
def test_charted_golden():
    cf = fr.charted_features(make_targets(), 202605)
    w1, w2, t1, r1 = cf["W1"], cf["W2"], cf["T1"], cf["R1"]
    assert w1["team_fr_targets"] == 36  # the game-1 screen labelled read 1 is not a first read
    assert (w1["targets"], w1["fr_targets"], w1["fr_share"], w1["fr_rate"]) == (28, 24, 0.6667, 0.8571)
    assert w1["read2_share"] == 0.3333 and w1["charted_coverage"] == 1.0
    assert (w2["targets"], w2["fr_share"], w2["fr_rate"]) == (21, 0.2222, 0.381)
    assert w2["read2_share"] == 0.6667 and w2["scramble_share"] == 1.0
    assert w2["charted_coverage"] == 0.9524
    assert (t1["fr_share"], t1["fr_rate"], t1["checkdown_share"]) == (0.1111, 0.5, 0.3333)
    assert (r1["targets"], r1["fr_targets"], r1["fr_share"]) == (13, 0, 0.0)
    assert r1["checkdown_share"] == 0.6667 and r1["designed_share"] == 1.0


def test_charted_respects_week_and_window():
    rows = make_targets()
    assert fr.charted_features(rows, 202601) == {}  # nothing before week 1
    cf = fr.charted_features(rows, 202605, {"W1": ["2026_02_AAA_BBB", "2026_03_AAA_BBB"]})
    assert list(cf) == ["W1"] and cf["W1"]["team_fr_targets"] == 18 and cf["W1"]["fr_share"] == 0.6667


def test_charted_threshold():
    cf = fr.charted_features(make_targets(), 202605)
    assert not fr.charted_ok(cf["W1"])  # 36 team first reads is under the 60 minimum
    assert fr.charted_ok(cf["W1"], min_team_fr=30)
    assert not fr.charted_ok(None)


# ------------------------------------------------------------------ shadow-row contract
@pytest.mark.parametrize("patch", [
    {"promoted": True}, {"action": "VETO"}, {"leg_adjust_pp": 1.0},
    {"max_stake_change_usd": 5.0}, {"sport": "SOCCER"}, {"status": "BLOCK"},
    {"mode": "live"}, {"flags": ["MADE_UP"]}, {"extra_key": 1},
])
def test_validator_rejects(rows, patch):
    bad = copy.deepcopy(rows["W1"])
    bad.update(patch)
    with pytest.raises(ValueError):
        fr.validate_shadow_row(bad)


def test_validator_rejects_nan_and_misplaced_probability(rows):
    bad = copy.deepcopy(rows["W1"])
    bad["features"]["ts"] = float("nan")
    with pytest.raises(ValueError):
        fr.validate_shadow_row(bad)
    bad = copy.deepcopy(rows["N1"])
    bad["p_twin"] = copy.deepcopy(rows["W1"]["p_twin"])  # no probability without history
    with pytest.raises(ValueError):
        fr.validate_shadow_row(bad)


def test_rows_are_inert_and_json_safe(rows):
    for r in rows.values():
        assert r["promoted"] is False and r["action"] == "NONE"
        assert r["leg_adjust_pp"] == 0 and r["max_stake_change_usd"] == 0
        assert r["sport"] == "NFL" and r["schema_version"] == "cla223.nfl07.v1"
        json.dumps(r, allow_nan=False)


def test_matches_saved_jq_output(rows):
    """The jq run on the same fixture is saved in tests/expected_shadow_fixture.jsonl."""
    path = HERE / "tests" / "expected_shadow_fixture.jsonl"
    expected = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            e = json.loads(line)
            expected[e["player_id"]] = e
    assert sorted(expected) == sorted(rows)
    for pid, e in expected.items():
        got = rows[pid]
        for key in ("status", "first_read_tier", "asof_through_week_code", "window_games",
                    "window_targets", "window_team_targets", "features", "p_twin",
                    "p_twin_cell_n", "flags", "roster_status", "kickoff_utc", "player_key",
                    "kalshi_teams", "team", "opponent", "home_away", "position"):
            assert got[key] == e[key], (pid, key)
