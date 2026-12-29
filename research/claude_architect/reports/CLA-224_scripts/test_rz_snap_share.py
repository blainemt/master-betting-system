"""Unit tests for rz_snap_share.py (CLA-224).

NOT EXECUTED in the CLA-224 session (Python was refused by the runner). Every expected number below was
either worked by hand or produced by the jq reference programs on the same fixtures and saved in
tests/expected_*.json(l). Run from the repository root:

    python3 -m pytest -q -p no:cacheprovider research/claude_architect/reports/CLA-224_scripts/test_rz_snap_share.py
"""
import copy
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rz_snap_share as rz  # noqa: E402

T = HERE / "tests"


def jl(name):
    return [json.loads(x) for x in (T / name).read_text().splitlines() if x.strip()]


def split_asof(rows):
    tg = [r for r in rows if "gid" in r]
    snaps = [r for r in rows if r.get("src") == "sn"]
    names = {r["pid"]: r["nm"] for r in rows if "nm" in r}
    sched = [r for r in rows if "gameday" in r]
    return tg, snaps, names, sched


def by_key(rows):
    return {(r["g"], r["pid"]): r for r in rows}


# ---------------------------------------------------------------- names
def test_name_key_strips_suffix_and_punctuation():
    assert rz.name_key("John Smith Jr.") == "johnsmith"
    assert rz.name_key("D'Andre Swift") == "dandreswift"
    assert rz.name_key("Kenneth Walker III") == "kennethwalker"


def test_short_key_matches_kalshi_code_tail():
    assert rz.short_key("K.O'Neil") == "KONEIL"
    assert rz.short_key("J.Smith-Njigba") == "JSMITHNJIGBA"


# ---------------------------------------------------------------- play text
@pytest.fixture(scope="module")
def parsed():
    return {r["tm"]: r for r in rz.parse_espn_summary(json.loads((T / "fixture_espn_summary.json").read_text()))}


def test_team_code_is_mapped(parsed):
    assert set(parsed) == {"WAS", "BBB"}          # WSH -> WAS


def test_team_zone_counts(parsed):
    was = parsed["WAS"]
    assert (was["tp"], was["trz"], was["t10"], was["t5"], was["trzr"], was["noname"]) == (11, 9, 5, 3, 4, 1)
    bbb = parsed["BBB"]
    assert (bbb["tp"], bbb["trz"], bbb["t10"], bbb["t5"], bbb["trzr"], bbb["noname"]) == (3, 2, 2, 1, 1, 0)


def test_eligible_lineman_is_not_the_rusher(parsed):
    names = {p["n"]: p for p in parsed["WAS"]["pls"]}
    assert "O.Lineman" not in names
    js = names["J.Smith"]
    assert (js["car"], js["rzc"], js["xc"], js["vc"], js["td"], js["rztd"]) == (3, 2, 2, 2, 1, 1)


def test_direct_snap_apostrophe_and_st_names(parsed):
    names = {p["n"]: p for p in parsed["WAS"]["pls"]}
    assert names["K.O'Neil"]["xc"] == 1 and names["K.O'Neil"]["vc"] == 0      # 10 is inside the 10, not the 5
    assert names["Q.Back"]["rzc"] == 1 and names["Q.Back"]["xc"] == 0        # 20 is inside the 20
    assert {p["n"] for p in parsed["BBB"]["pls"]} == {"A.St. Clair", "H.Back", "R.Ceiver"}


def test_targets_and_interception_target(parsed):
    names = {p["n"]: p for p in parsed["WAS"]["pls"]}
    assert (names["T.End"]["tgt"], names["T.End"]["rzt"], names["T.End"]["xt"], names["T.End"]["td"]) == (2, 2, 0, 1)
    assert (names["W.Out"]["tgt"], names["W.Out"]["rzt"], names["W.Out"]["xt"]) == (2, 1, 1)
    rc = {p["n"]: p for p in parsed["BBB"]["pls"]}["R.Ceiver"]
    assert (rc["tgt"], rc["rzt"], rc["xt"], rc["vt"]) == (1, 1, 1, 0)


def test_parse_matches_jq_reference(parsed):
    for exp in jl("expected_espn.jsonl"):
        got = parsed[exp["tm"]]
        for k in ("gid", "w", "st", "tp", "trz", "t10", "t5", "trzr", "noname"):
            assert got[k] == exp[k], k
        assert got["pls"] == exp["pls"]


# ---------------------------------------------------------------- as-of proxy rows
@pytest.fixture(scope="module")
def asof_rows():
    return rz.asof_proxy_rows(*split_asof(jl("fixture_asof.jsonl")))


def test_asof_hand_values(asof_rows):
    r = by_key(asof_rows)[("2026_03_BBB_AAA", "p1")]["z"]
    assert (r["ng"], r["lastw"], r["Tall"], r["Trz"], r["T10"], r["T5"]) == (2, 2, 100, 10, 5, 3)
    assert (r["pall"], r["prz"], r["p10"], r["p5"]) == (20, 5, 3, 2)
    assert r["ash"] == pytest.approx(0.2)
    assert r["rzs"] == pytest.approx(8 / 25)
    assert r["s10"] == pytest.approx(4.6 / 13)
    assert r["s5"] == pytest.approx(3 / 8)
    assert r["conc"] == pytest.approx(1.6)
    assert (r["sn4"], r["sn_n"], r["sn1"]) == (pytest.approx(0.6), 2, 0.7)
    assert r["rz_snap_est"] == pytest.approx(0.6 * 1.6 ** 0.5)
    assert r["i5_snap_est"] == pytest.approx(0.6 * 1.875 ** 0.5)


def test_asof_matches_jq_reference(asof_rows):
    exp = by_key(jl("expected_asof.jsonl"))
    got = by_key(asof_rows)
    assert set(got) == set(exp) and len(got) == 4
    for k, e in exp.items():
        for f, v in e["z"].items():
            if isinstance(v, float):
                assert got[k]["z"][f] == pytest.approx(v, abs=1e-9), (k, f)
            else:
                assert got[k]["z"][f] == v, (k, f)
        assert (got[k]["tm"], got[k]["opp"], got[k]["nm"], got[k]["pos"]) == (e["tm"], e["opp"], e["nm"], e["pos"])


def test_no_look_ahead(asof_rows):
    past_only = [r for r in jl("fixture_asof.jsonl") if r.get("fut") != 1]
    early = by_key(rz.asof_proxy_rows(*split_asof(past_only)))
    full = by_key(asof_rows)
    assert set(early) == {("2026_03_BBB_AAA", "p1"), ("2026_03_BBB_AAA", "p2")}
    for k in early:
        assert early[k] == full[k]              # the week-3 game and week-3 snaps change nothing for week 3


def test_minimum_history_and_unmatched_names(asof_rows):
    assert not [r for r in asof_rows if r["g"] == "2026_02_AAA_CCC"]        # one prior game only
    assert not [r for r in asof_rows if r["pid"] is None]                   # U.Nknown has no row
    assert by_key(asof_rows)[("2026_03_BBB_AAA", "p1")]["z"]["Trz"] == 10   # but his carry stays in the team total


def test_twin_bounds():
    assert rz.twin(0.6, 0.32, 0.2, lam=0) == pytest.approx(0.6)
    assert rz.twin(0.6, 0.32, 0.2, lam=1) == pytest.approx(0.96)
    assert rz.twin(0.9, 0.5, 0.2) == 1.0
    assert rz.twin(None, 0.3, 0.2) is None and rz.twin(0.5, 0.3, 0) is None


# ---------------------------------------------------------------- exact tier
def test_exact_counts_and_shares():
    plays = jl("fixture_participation.jsonl")
    player, team = rz.zone_counts_from_participation(plays)
    assert dict(team[("G1", "AAA")]) == {"all": 3, "rz": 2, "i10": 1, "i5": 1}     # kneel, no_play, null dropped
    assert dict(team[("G2", "AAA")]) == {"all": 2, "rz": 1, "i10": 1}              # two-point try dropped
    rows = {r["player_id"]: r for r in rz.exact_asof(player, team, ["G1", "G2", "G3"], "AAA", 2)}
    assert rows["a"]["game_snap_share"] == pytest.approx(0.8)
    assert rows["a"]["rz_snap_share"] == pytest.approx(15 / 18)
    assert rows["a"]["i10_snap_share"] == pytest.approx(0.84)
    assert rows["b"]["rz_snap_share"] == pytest.approx(14 / 18)
    assert rows["b"]["i5_snap_share"] == pytest.approx(4 / 6)
    assert rows["c"]["rz_snap_share"] == pytest.approx(10 / 18)
    assert rows["c"]["all"] == 3                                                    # G3 (the target) is not read
    for e in json.loads((T / "expected_exact.json").read_text()):
        for k in ("game_snap_share", "rz_snap_share", "i10_snap_share", "i5_snap_share"):
            assert rows[e["player_id"]][k] == pytest.approx(e[k], abs=1e-9)


def test_exact_needs_history():
    player, team = rz.zone_counts_from_participation(jl("fixture_participation.jsonl"))
    assert rz.exact_asof(player, team, ["G1", "G2", "G3"], "AAA", 1) == []


# ---------------------------------------------------------------- shadow rows
GAME = {"g": "2026_04_AAA_DDD", "gameday": "2026-12-27", "gametime_et": "13:00", "away": "AAA", "home": "DDD"}
GEN = datetime(2026, 12, 27, 13, 0, tzinfo=timezone.utc)


def make(asof_rows, **kw):
    r = by_key(asof_rows)[("2026_04_AAA_DDD", "p1")]
    return rz.make_shadow_row(r, GAME, GEN, **kw)


def test_td_snap_adjust():
    assert rz.td_snap_adjust(0.10, 0.2) == pytest.approx(0.084407, abs=1e-5)
    assert rz.td_snap_adjust(0.10, 0.6) == pytest.approx(0.100027, abs=1e-5)
    assert rz.td_snap_adjust(None, 0.5) is None and rz.td_snap_adjust(0.2, None) is None


def test_shadow_row_is_inert_and_valid(asof_rows):
    row = make(asof_rows, p_td_base=0.3, prior_games=8, implied_team_total=22.5)
    assert row["kickoff_utc"] == "2026-12-27T18:00:00Z"
    assert (row["promoted"], row["action"], row["leg_adjust_pp"], row["max_stake_change_usd"]) == (False, "NONE", 0.0, 0.0)
    assert row["tier"] == "playtext_proxy" and row["features"]["rz_snap_share"] is None
    assert row["status"] == "THIN_WINDOW" and "THIN_WINDOW" in row["flags"]      # three covered games
    assert "GOAL_LINE_ROLE" in row["flags"] and "RZ_ROLE_CONCENTRATED" in row["flags"]
    json.dumps(row, allow_nan=False)
    rz.validate_shadow_row(row)


def test_kicked_off_game_gets_no_row(asof_rows):
    r = by_key(asof_rows)[("2026_04_AAA_DDD", "p1")]
    assert rz.make_shadow_row(r, GAME, datetime(2026, 12, 27, 18, 0, tzinfo=timezone.utc)) is None


@pytest.mark.parametrize("field,value", [("promoted", True), ("action", "VETO"), ("leg_adjust_pp", -1.5),
                                         ("max_stake_change_usd", 5.0), ("sport", "SOCCER"),
                                         ("status", "BLOCK"), ("tier", "tracking")])
def test_validator_rejects_live_looking_rows(asof_rows, field, value):
    row = copy.deepcopy(make(asof_rows))
    row[field] = value
    with pytest.raises(ValueError):
        rz.validate_shadow_row(row)


def test_validator_rejects_extra_key_unknown_flag_and_fake_exact(asof_rows):
    row = copy.deepcopy(make(asof_rows)); row["stake_usd"] = 25
    with pytest.raises(ValueError):
        rz.validate_shadow_row(row)
    row = copy.deepcopy(make(asof_rows)); row["flags"].append("BET_THIS")
    with pytest.raises(ValueError):
        rz.validate_shadow_row(row)
    row = copy.deepcopy(make(asof_rows)); row["features"]["rz_snap_share"] = 0.7
    with pytest.raises(ValueError):
        rz.validate_shadow_row(row)


def test_rank_alternatives_switches_player_not_rung():
    def r(pid, p, flags=()):
        return {"game_id": "G", "player_id": pid, "flags": list(flags), "td_shadow": {"no_td_p_snap": p}}
    rows = [r("a", 0.93), r("b", 0.95), r("c", 0.97, ["STALE_WINDOW"]), r("d", None), r("e", 0.91)]
    out = rz.rank_alternatives(rows, "G", exclude_player_ids=["b"])
    assert [x["player_id"] for x in out] == ["a", "e"]       # capped player, stale and unscored rows excluded


def test_real_shadow_file_validates():
    path = HERE / "shadow_nfl08_2026w16.jsonl"
    rows = [json.loads(x) for x in path.read_text().splitlines() if x.strip()]
    assert len(rows) == 289
    for row in rows:
        rz.validate_shadow_row(row)
