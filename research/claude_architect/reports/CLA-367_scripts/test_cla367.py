"""Tests for CLA-367. Run: python3 test_cla367.py   (plain asserts; also collectable by pytest)."""
import math

import numpy as np

import cla367_lib as L


def leg(date, player, fam, typ="player_yes", sport="NBA", team="AAA", game=None, ask=0.9, hit=1.0):
    tok = "26DEC%s" % date[-2:]
    game = game or "%s:%s%sBBB" % (sport, tok, team)
    return {"date": date, "sport": sport, "game": game, "player": player, "team": team, "stat_family": fam,
            "leg_type": typ, "kalshi_ticker": "T-%s-%s-%s-%s" % (date, player, fam, typ),
            "side": "yes" if typ == "player_yes" else "no", "bid": ask - 0.01, "ask": ask,
            "quote_minutes_before_start": 30.0, "outcome_hit": hit}


def test_fee_and_profit():
    assert abs(L.fee(0.90) - 0.0063) < 1e-12
    assert abs(L.fee(0.85) - 0.07 * 0.85 * 0.15) < 1e-12
    assert abs(L.profit(1.0, 0.90) - 0.0937) < 1e-12
    assert abs(L.profit(0.0, 0.90) + 0.9063) < 1e-12
    # the fee is 0.63 cents at 90c, not 63 cents (guards the 100x fee bug)
    assert L.fee(0.90) < 0.01


def test_splits_and_bands():
    assert L.split_of("2026-09-30") == "train"
    assert L.split_of("2026-10-01") == "test"
    assert L.split_of("2026-11-30") == "test"
    assert L.split_of("2026-12-01") == "holdout"
    assert L.split_of("2025-11-03") == "train"
    assert L.band2(0.89) == "0.85-0.89" and L.band2(0.90) == "0.90-0.95"
    assert [L.band3(x) for x in (0.85, 0.87, 0.88, 0.91, 0.92, 0.95)] == [
        "0.85-0.87", "0.85-0.87", "0.88-0.91", "0.88-0.91", "0.92-0.95", "0.92-0.95"]


def test_game_teams():
    known = {"LA", "LAC", "LV", "KC", "DEN", "ARI"}
    assert L.game_teams("NFL:26OCT25DENARI", known) == ("DEN", "ARI")
    assert set(L.game_teams("NFL:26OCT25LALAC", known)) == {"LA", "LAC"}
    assert set(L.game_teams("NFL:26OCT25LACLV", known)) == {"LAC", "LV"}
    assert L.game_teams("NFL:26OCT25TENKC", known) == ()


def test_prev_k_is_strictly_earlier():
    ds = ["2026-12-01", "2026-12-03", "2026-12-05"]
    assert L.prev_k(ds, "2026-12-05", 5) == ["2026-12-01", "2026-12-03"]
    assert L.prev_k(ds, "2026-12-03", 1) == ["2026-12-01"]
    assert L.prev_k(ds, "2026-12-01", 5) == []


def test_role_lock_toy():
    rows = []
    # team AAA plays on Dec 01..06; a filler player gives the team a slate date every day
    for d in range(1, 7):
        rows.append(leg("2026-12-%02d" % d, "FILL", "PTS"))
    # player P has REB legs on Dec 01, 02, 04 (3 dates) and an AST leg on Dec 03
    for d in (1, 2, 4):
        rows.append(leg("2026-12-%02d" % d, "P", "REB"))
    rows.append(leg("2026-12-03", "P", "AST"))
    rows.append(leg("2026-12-05", "P", "REB"))                       # 3 of previous 4 -> locked
    rows.append(leg("2026-12-05", "P", "AST"))                       # 1 of previous 4 -> not locked
    rows.append(leg("2026-12-06", "P", "REB", typ="player_no"))      # any-type history 4 of 5; same-type 0
    pl, _ = L.add_flags(rows)
    by = dict(((r["date"], r["player"], r["stat_family"], r["leg_type"]), r) for r in pl)
    a = by[("2026-12-05", "P", "REB", "player_yes")]
    assert a["cnt_team_any"] == 3 and a["win_team"] == 4 and a["D1"] == 1 and a["D4"] == 0
    assert a["D3"] == 1 and a["D5"] == 0 and a["D2"] == 1
    assert a["cnt_team3_any"] == 2 and a["D6"] == 0            # previous 3 team dates are Dec 02, 03, 04
    b = by[("2026-12-05", "P", "AST", "player_yes")]
    assert b["cnt_team_any"] == 1 and b["D1"] == 0
    c = by[("2026-12-06", "P", "REB", "player_no")]
    assert c["cnt_team_any"] == 4 and c["D1"] == 1 and c["D4"] == 1 and c["D5"] == 0
    assert c["cnt_team_typ"] == 0 and c["D2"] == 0
    # same-date legs never count: the first REB leg has no history
    first = by[("2026-12-01", "P", "REB", "player_yes")]
    assert first["cnt_team_any"] == 0 and first["n_team_prev"] == 0
    # own-date reading (D7): P's own previous dates before Dec 05 are Dec 01, 02, 03, 04 -> REB on 3
    assert a["cnt_own_any"] == 3 and a["D7"] == 1


def test_outcome_does_not_enter_flags():
    rows = [leg("2026-12-%02d" % d, "P", "REB", hit=1.0) for d in range(1, 8)]
    f1 = [(r["D1"], r["cnt_team_any"]) for r in L.add_flags(rows)[0]]
    for r in rows:
        r["outcome_hit"] = 0.0
    f0 = [(r["D1"], r["cnt_team_any"]) for r in L.add_flags(rows)[0]]
    assert f1 == f0


def test_cluster_se_matches_classic_when_one_obs_per_cluster():
    rng = np.random.default_rng(7)
    x = rng.normal(size=200)
    m = L.mean_t(list(x), list(range(200)), list(range(200)))
    assert abs(m["mean"] - x.mean()) < 1e-12
    assert abs(m["se"] - x.std(ddof=1) / math.sqrt(200)) < 1e-12


def test_cluster_se_hand_value_and_larger_rule():
    x = [1.0, 1.0, 0.0, 0.0, 1.0, 0.0]
    games = ["a", "a", "b", "b", "c", "c"]
    dates = ["d1", "d1", "d1", "d1", "d2", "d2"]
    m = L.mean_t(x, games, dates)
    # game clusters: sums of (x - 0.5) are +1, -1, 0 -> V = (3/2) * 2 / 36
    assert abs(m["se_game"] - math.sqrt(1.5 * 2.0 / 36.0)) < 1e-12
    # date clusters: sums are 0 and 0 -> SE 0; the reported SE must be the larger one
    assert abs(m["se_date"]) < 1e-12
    assert m["se"] == m["se_game"]


def test_diff_is_difference_in_means():
    y = [1.0, 0.0, 1.0, 1.0, 0.0, 1.0, 1.0, 0.0]
    f = [1, 1, 1, 0, 0, 0, 0, 0]
    g = ["a", "b", "c", "d", "e", "f", "g", "h"]
    d = L.diff_t(y, f, g, g)
    assert abs(d["mean"] - (2.0 / 3.0 - 3.0 / 5.0)) < 1e-12
    assert d["se"] > 0


def test_real_file_hash_and_no_lookahead():
    rows = L.load()                                   # raises SystemExit on a hash or row-count mismatch
    codes = L.team_codes(rows)
    full, _ = L.add_flags(rows, codes)
    keys = ["D1", "D2", "D3", "D4", "D5", "D6", "D7", "D8", "cnt_team_any", "cnt_team_typ", "cnt_own_any",
            "cnt_sport_any", "n_team_prev"]
    fmap = dict((r["kalshi_ticker"], tuple(r[k] for k in keys)) for r in full)
    for cut in ("2026-10-18", "2026-11-15", "2026-12-10", "2026-12-18"):
        part, _ = L.add_flags([r for r in rows if r["date"] <= cut], codes)
        assert part, cut
        for r in part:
            assert fmap[r["kalshi_ticker"]] == tuple(r[k] for k in keys), (cut, r["kalshi_ticker"])
    # the default (no static code table) run gives the same flags on the full file
    dflt, _ = L.add_flags(rows)
    assert [r["D1"] for r in dflt] == [r["D1"] for r in full]
    # no role-locked leg can exist in train
    assert sum(r["D1"] for r in full if r["split"] == "train") == 0
    # counts that the report quotes
    yes = [r for r in full if r["leg_type"] == "player_yes"]
    assert len(full) == 12571 and len(yes) == 2620 and sum(r["D1"] for r in yes) == 1159
    # every ask is inside the band and every quote is before the start
    assert all(0.85 - 1e-9 <= r["ask"] <= 0.95 + 1e-9 for r in full)
    assert all(r["quote_minutes_before_start"] > 0 for r in full)


if __name__ == "__main__":
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
            print("ok", name)
    print("ALL %d TESTS PASSED" % n)
