#!/usr/bin/env python3
"""Unit tests for bench_minutes_stability.py (CLA-251).

Run from this folder:  python3 -m unittest test_bench_minutes_stability -v
Hand-worked examples first, then parity against the CLA-161 jq tables and the raw
ESPN summaries. Parity tests skip themselves when a reference file is absent.
"""
import glob
import json
import os
import statistics
import unittest

import bench_minutes_stability as B

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.dirname(HERE)
REPO = os.path.abspath(os.path.join(R, "..", "..", ".."))
G147 = os.path.join(R, "CLA-147_scripts", "g147.jsonl")
STATE161 = os.path.join(R, "CLA-161_scripts", "nba_bench_state.jsonl")
LEGS161 = os.path.join(R, "CLA-161_scripts", "nba_legs161.jsonl")
NCAAB161 = os.path.join(R, "CLA-161_scripts", "ncaab_bench_state.jsonl")
PBP069 = os.path.join(R, "CLA-069_scripts", "pbp_game_2027.jsonl")
AN044 = os.path.join(R, "CLA-044_scripts", "analysis_2027.jsonl")
SUMMARY_DIR = os.path.join(REPO, "data", "raw", "nba_v2", "summary")

STARTERS = ["S1", "S2", "S3", "S4", "S5"]


def mk_game(gid, dt, a_players, sa, sb):
    """a_players: list of (id, started, minutes) for AAA. BBB is a fixed nine-man team."""
    players = [{"t": "AAA", "id": i, "n": "Player " + i, "s": bool(s), "min": m} for i, s, m in a_players]
    for k in range(9):
        players.append({"t": "BBB", "id": "O%d" % k, "n": "Opp %d" % k, "s": k < 5, "min": 32 if k < 5 else 20})
    return {"id": gid, "dt": dt, "teams": [{"a": "AAA", "s": sa, "ha": "home"}, {"a": "BBB", "s": sb, "ha": "away"}],
            "players": players}


def base(mins_bench, starters=(36, 34, 32, 30, 28)):
    pl = [(STARTERS[k], 1, starters[k]) for k in range(5)]
    pl += [("B%d" % (k + 1), 0, mins_bench[k]) for k in range(4)]
    return pl


def synthetic_games():
    g3 = [("S1", 1, 38), ("S2", 1, 36), ("S3", 1, 34), ("S4", 1, 32), ("B4", 1, 36),
          ("B1", 0, 24), ("B2", 0, 20), ("B3", 0, 20), ("S5", 1, 0)]
    return [
        mk_game("g1", "2026-11-02T00:00Z", base((20, 18, 12, 30)), 105, 100),   # slate 11-01, +5
        mk_game("g2", "2026-11-04T00:00Z", base((22, 16, 8, 34)), 120, 100),    # +20 blowout
        mk_game("g3", "2026-11-06T00:00Z", g3, 97, 100),                          # -3, S5 out
        mk_game("g4", "2026-11-08T00:00Z", base((20, 18, 12, 30)), 108, 100),   # +8
        mk_game("g5", "2026-11-10T00:00Z", base((20, 18, 12, 30)), 90, 100),    # -10
    ]


class Numerics(unittest.TestCase):
    def test_sd_mean_median_jaccard(self):
        self.assertAlmostEqual(B.sd([2, 4, 4, 4, 5, 5, 7, 9]), 2.1380899353, places=9)
        self.assertIsNone(B.sd([5]))
        self.assertEqual(B.median([3, 1, 2]), 2)
        self.assertEqual(B.median([4, 1, 2, 3]), 2.5)
        self.assertEqual(B.jaccard([1, 2, 3], [2, 3, 4]), 0.5)
        self.assertIsNone(B.jaccard([], []))

    def test_slate_date_is_tip_minus_ten_hours(self):
        self.assertEqual(B.slate_date("2026-12-26T03:30Z"), "2026-12-25")
        self.assertEqual(B.slate_date("2026-12-26T17:00Z"), "2026-12-26")

    def test_name_keys(self):
        self.assertEqual(B.name_key("Shai Gilgeous-Alexander"), "shaigilgeousalexander")
        self.assertEqual(B.kalshi_token("Duncan Robinson"), "DROBINSON")
        self.assertEqual(B.kalshi_token("Jaren Jackson Jr."), "JJACKSON")


class HandWorkedTeamState(unittest.TestCase):
    def setUp(self):
        self.idx = B.BoxIndex.from_games(synthetic_games())

    def test_team_state_after_five_games(self):
        st, last = self.idx.team_state("AAA", "2026-11-10")   # g5 has slate 11-09
        self.assertEqual(last, "2026-11-09")
        self.assertEqual(st["n"], 5)
        self.assertAlmostEqual(st["bmm"], 76.8)                 # bench minutes 80,80,64,80,80
        self.assertAlmostEqual(st["bsd"], 7.155417528, places=8)
        self.assertAlmostEqual(st["bsdnb"], 8.0)               # g2 (+20) removed
        self.assertAlmostEqual(st["n10m"], 8.6)                # 9,8,8,9,9
        self.assertAlmostEqual(st["n10sd"], 0.5477225575, places=9)
        self.assertAlmostEqual(st["jac"], 8 / 9)               # 8/9, 7/9, 8/9, 1
        self.assertAlmostEqual(st["stchg"], 0.5)               # 0, 1, 1, 0
        self.assertEqual(st["nbp"], 4)
        self.assertAlmostEqual(st["bpl"], 2.603318882, places=8)

    def test_window_needs_five_games(self):
        st, last = self.idx.team_state("AAA", "2026-11-09")   # g5 is on that slate: excluded
        self.assertIsNone(st)
        self.assertEqual(last, "2026-11-07")

    def test_player_state(self):
        ps = self.idx.player_state("B4", "2026-11-10")
        self.assertEqual(ps["pn"], 5)
        self.assertAlmostEqual(ps["psr"], 0.2)
        self.assertAlmostEqual(ps["pmm"], 32.0)
        self.assertAlmostEqual(ps["pmsd"], 2.8284271247, places=9)
        self.assertEqual((ps["pmin_lo"], ps["pmin_hi"], ps["pmed"]), (30, 36, 30))
        self.assertAlmostEqual(ps["pmm_nb"], 31.5)             # 30, 36, 30, 30 without the blowout
        self.assertEqual(ps["n_short"], 0)
        s5 = self.idx.player_state("S5", "2026-11-10")
        self.assertEqual(s5["pn"], 4)                          # zero-minute game is not an appearance
        self.assertIsNone(self.idx.player_state("nobody", "2026-11-10"))

    def test_same_slate_game_is_not_used(self):
        ps = self.idx.player_state("B1", "2026-11-09")
        self.assertEqual(ps["pn"], 4)
        self.assertEqual(ps["last_game_sd"], "2026-11-07")

    def test_future_games_do_not_change_the_state(self):
        games = synthetic_games()
        later = mk_game("g6", "2026-11-12T00:00Z", base((40, 40, 40, 40), (10, 10, 10, 10, 10)), 150, 60)
        a = B.BoxIndex.from_games(games).state_as_of("B1", "2026-11-10")
        b = B.BoxIndex.from_games(games + [later]).state_as_of("B1", "2026-11-10")
        self.assertEqual(a, b)


class Flags(unittest.TestCase):
    def test_volatile_starter_flag(self):
        mins = [36, 35, 12, 34, 36, 20, 35, 37, 33, 36]
        ps = {"pn": 10, "psr": 1.0, "pmsd": B.sd(mins)}
        self.assertAlmostEqual(ps["pmsd"], statistics.stdev(mins))
        self.assertGreater(ps["pmsd"], 6.0)
        self.assertTrue(B.flags(ps, None)["flag_vol_starter"])
        self.assertFalse(B.flags(dict(ps, psr=0.4), None)["flag_vol_starter"])      # bench player
        self.assertFalse(B.flags(dict(ps, pmsd=5.99), None)["flag_vol_starter"])    # steady
        self.assertFalse(B.flags(dict(ps, pn=4), None)["flag_vol_starter"])         # thin history
        self.assertTrue(B.flags(dict(ps, pmsd=6.0, psr=0.5), None)["flag_vol_starter"])  # boundaries

    def test_deep_rotation_flag(self):
        self.assertTrue(B.flags(None, {"n10m": 9.6})["flag_deep_rot"])
        self.assertFalse(B.flags(None, {"n10m": 9.5})["flag_deep_rot"])
        self.assertFalse(B.flags(None, None)["flag_deep_rot"])

    def test_instability_index(self):
        st = {"bsd": 13.86 + 4.43, "bpl": 7.22, "jac": 0.79 - 0.07, "stchg": 0.68}
        self.assertAlmostEqual(B.instability_index(st), 0.5)
        self.assertIsNone(B.instability_index(dict(st, bpl=None)))


class ShadowRows(unittest.TestCase):
    def setUp(self):
        self.idx = B.BoxIndex.from_games(synthetic_games())
        self.t = {"id": "B4", "nm": "Player B4", "t": "AAA", "opp": "BBB", "g": "g9", "dt": "2026-11-11T00:00Z"}

    def test_row_is_valid_and_log_only(self):
        row = B.player_row(self.idx, self.t, "2026-11-10", "2026-11-10T15:00:00Z")
        self.assertEqual(B.validate_row(row), [])
        self.assertEqual((row["action"], row["p_shift"], row["stake_shift_usd"]), ("LOG_ONLY", 0.0, 0.0))
        self.assertEqual(row["status"], "OK")
        self.assertEqual(row["state_cutoff"], "2026-11-09")
        self.assertEqual(row["cutoff_lag_days"], 0)             # yesterday's game is in the index
        self.assertEqual(B.player_row(self.idx, self.t, "2026-11-12", "x")["cutoff_lag_days"], 2)
        self.assertEqual(json.loads(json.dumps(row)), row)

    def test_fresh_flag_needs_ok_status(self):
        games = synthetic_games()
        swing = [36, 12, 36, 12, 36]
        for k, g in enumerate(games):
            g["players"].append({"t": "AAA", "id": "V1", "n": "Vol Starter", "s": True, "min": swing[k]})
        idx = B.BoxIndex.from_games(games)
        t = dict(self.t, id="V1", nm="Vol Starter")
        ok = B.player_row(idx, t, "2026-11-10", "x")
        self.assertTrue(ok["flag_vol_starter"] and ok["vol_starter_fresh"])
        self.assertAlmostEqual(ok["pmsd"], 13.1453, places=4)
        self.assertEqual(ok["n_short"], 2)                      # mean 26.4; the two 12s are 8+ under it
        stale = B.player_row(idx, t, "2026-11-30", "x")
        self.assertTrue(stale["flag_vol_starter"])              # frozen CLA-161 definition unchanged
        self.assertFalse(stale["vol_starter_fresh"])
        self.assertEqual(B.validate_row(stale), [])

    def test_statuses(self):
        self.assertEqual(B.player_row(self.idx, dict(self.t, id="zz"), "2026-11-10", "x")["status"], "NO_HISTORY")
        self.assertEqual(B.player_row(self.idx, dict(self.t, id="S5"), "2026-11-10", "x")["status"], "THIN_HISTORY")
        self.assertEqual(B.player_row(self.idx, self.t, "2026-11-30", "x")["status"], "STALE")
        self.assertEqual(B.player_row(self.idx, dict(self.t, t="CCC"), "2026-11-10", "x")["status"], "TEAM_CHANGED")

    def test_tampered_row_fails_validation(self):
        row = B.player_row(self.idx, self.t, "2026-11-10", "x")
        self.assertTrue(B.validate_row(dict(row, action="VETO")))
        self.assertTrue(B.validate_row(dict(row, p_shift=-0.05)))
        bad = dict(row)
        del bad["pmsd"]
        self.assertTrue(B.validate_row(bad))

    def test_game_row(self):
        g = B.game_row(self.idx, "g9", "2026-11-11T00:00Z", "AAA", "BBB", "2026-11-10", "x")
        self.assertEqual(B.validate_row(g), [])
        self.assertAlmostEqual(g["stchg_game"], 0.25)          # AAA 0.5, BBB 0
        self.assertEqual(B.game_row(self.idx, "g9", None, "AAA", "CCC", "2026-11-10", "x")["status"], "NO_TEAM_STATE")


class Consumers(unittest.TestCase):
    ROW = {"status": "OK", "flag_vol_starter": True, "flag_deep_rot": True, "n10m": 9.8, "pmm": 30.0,
           "audit_note": "starter, minutes SD 7.0"}

    def test_prot_rule(self):
        self.assertTrue(B.is_prot_ticker("KXNBAPTSPROT-26DEC27HOUOKC-X-20"))
        self.assertFalse(B.is_prot_ticker("KXNBAPTS-26DEC27HOUOKC-X-20"))
        a = B.annotate_leg({"ticker": "KXNBAPTS-26DEC27-X-20", "side": "yes", "ask": 0.95}, self.ROW)
        self.assertFalse(a["prot_ok"])
        self.assertTrue(a["flag_deep_rot"])
        self.assertFalse(a["flag_vol_starter"])                # the NO flag does not fire on YES
        n = B.annotate_leg({"ticker": "KXNBAAST-26DEC27-X-8", "side": "no", "ask": 0.9}, self.ROW)
        self.assertIsNone(n["prot_ok"])                        # the PROT rule covers YES props only
        self.assertTrue(n["flag_vol_starter"])
        self.assertEqual((n["action"], n["p_shift"]), ("LOG_ONLY", 0.0))

    def test_ticket_audit(self):
        rows = {"1": self.ROW}
        legs = [{"ticker": "KXNBAAST-A-8", "side": "no", "ask": 0.9, "player_id": "1"},
                {"ticker": "KXNBAREB-B-4", "side": "yes", "ask": 0.93, "player_id": "2"}]
        res = B.audit_ticket(legs, rows, "kalshi")
        self.assertEqual(len(res["violations"]), 1)            # the YES leg lacks *PROT
        self.assertEqual(res["n_flag_vol_starter"], 1)
        self.assertFalse(res["block_from_bench_flags"])
        d15 = [{"player_id": str(k), "side": "less"} for k in range(15)]
        self.assertEqual(len(B.audit_ticket(d15, rows, "dabble")["violations"]), 1)
        d16 = d15 + [{"player_id": "99", "side": "more"}]
        self.assertEqual(B.audit_ticket(d16, rows, "dabble")["violations"], [])
        self.assertEqual(B.audit_ticket(d16, rows, "dabble")["n_flag_vol_starter"], 1)

    def test_row_lookup_by_id_name_and_token(self):
        rows = [dict(self.ROW, row_type="player", player_id="7", player_key="jabarismithjr", team="HOU",
                     kalshi_player_token="JSMITH"),
                dict(self.ROW, row_type="player", player_id="8", player_key="jalensmith", team="HOU",
                     kalshi_player_token="JSMITH"),
                {"row_type": "game", "event_id": "g"}]
        look = B.index_rows(rows)
        self.assertEqual(B.find_row({"player_id": 8}, look)["player_id"], "8")
        self.assertEqual(B.find_row({"player": "Jabari Smith Jr."}, look)["player_id"], "7")   # Dabble leg
        self.assertIsNone(B.find_row({"player": "Nobody Here"}, look))
        self.assertIsNone(look["tok:HOU|JSMITH"])              # two players share the token: no match
        prot = B.annotate_leg({"ticker": "KXNBAREB-X-4", "side": "yes", "side_ask": 0.95, "protected_picks": True}, rows[0])
        self.assertTrue(prot["prot_ok"] and prot["flag_deep_rot"])

    def test_switch_player_never_tightens_the_rung(self):
        leg = {"player_id": "1", "market": "ast", "side": "no", "rung": 8, "ask": 0.90}
        cands = [
            {"player_id": "1", "market": "ast", "side": "no", "rung": 7, "ask": 0.90},   # same player
            {"player_id": "2", "market": "ast", "side": "no", "rung": 9, "ask": 0.91, "flag_vol_starter": True},
            {"player_id": "3", "market": "reb", "side": "no", "rung": 12, "ask": 0.90},  # other market
            {"player_id": "4", "market": "ast", "side": "no", "rung": 6, "ask": 0.95},   # ask too far
            {"player_id": "5", "market": "ast", "side": "no", "rung": 7, "ask": 0.89},
            {"player_id": "6", "market": "ast", "side": "no", "rung": 9, "ask": 0.91},
        ]
        self.assertEqual(B.pick_replacement(leg, cands, set())["player_id"], "6")
        self.assertEqual(B.pick_replacement(leg, cands, {"6"})["player_id"], "5")
        self.assertEqual(B.pick_replacement(leg, cands, set(), capped_keys={("6", 9)})["player_id"], "5")
        self.assertIsNone(B.pick_replacement(leg, cands[:4], set()))

    def test_postmortem_tags(self):
        miss_no = B.postmortem_tags({"side": "no", "hit": 0}, self.ROW, 36, 3)
        self.assertIn("MIN_HIGH", miss_no)
        self.assertIn("MISS_CEILING_ON_EXTRA_MINUTES", miss_no)
        self.assertIn("VOL_STARTER", miss_no)
        miss_yes = B.postmortem_tags({"side": "yes", "hit": 0}, self.ROW, 22, -21)
        self.assertEqual(set(miss_yes) >= {"MIN_LOW", "BLOWOUT", "MISS_FLOOR_ON_SHORT_MINUTES"}, True)
        self.assertEqual(B.postmortem_tags({"side": "no", "hit": 1}, self.ROW, 31, 2)[0], "MIN_NORMAL")
        self.assertEqual(B.postmortem_tags({"side": "no", "hit": 0}, None, 30, 0), ["NO_STATE"])


def close(a, b, tol=1e-9):
    if a is None or b is None:
        return a is None and b is None
    return abs(a - b) <= tol


@unittest.skipUnless(os.path.exists(G147) and os.path.exists(STATE161), "CLA-147/161 extracts absent")
class ParityWithJqTables(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.idx = B.BoxIndex.from_games(B.load_jsonl(G147))

    def test_all_team_state_blocks(self):
        self.assertTrue(B.selftest(self.idx, STATE161))

    def test_leg_join(self):
        n = bad = 0
        for leg in B.load_jsonl(LEGS161):
            ps, b, team, _ = self.idx.state_as_of(leg.get("id") or "x", leg["sd"])
            n += 1
            if ps is None:
                bad += int(leg["pn"] != 0 or leg["b"] is not None)
                continue
            ok = (ps["pn"] == leg["pn"] and team == leg["tm"] and close(ps["psr"], leg["psr"])
                  and close(ps["pmm"], leg["pmm"]) and close(ps["pmsd"], leg["pmsd"])
                  and (b is None) == (leg["b"] is None)
                  and (b is None or all(close(b[k], leg["b"][k]) for k in ("bsd", "n10m", "jac", "stchg", "bpl"))))
            bad += int(not ok)
        self.assertGreater(n, 13000)
        self.assertEqual(bad, 0)


@unittest.skipUnless(os.path.isdir(SUMMARY_DIR) and os.path.exists(G147), "raw ESPN summaries absent")
class RawSummaryLoader(unittest.TestCase):
    def test_loader_matches_slim_table(self):
        slim = {g["id"]: g for g in B.load_jsonl(G147)}
        files = sorted(glob.glob(os.path.join(SUMMARY_DIR, "*.json")))
        files = [f for f in files if not f.endswith(".receipt.json")][::12]
        n = 0
        for f in files:
            g = B.load_espn_summary(f)
            if g is None or g["id"] not in slim:
                continue
            n += 1
            ref = slim[g["id"]]
            self.assertEqual(sorted((t["a"], t["s"]) for t in g["teams"]), sorted((t["a"], t["s"]) for t in ref["teams"]))
            got = sorted((p["t"], p["id"], p["s"], p["min"]) for p in g["players"] if p["min"] > 0)
            want = sorted((p["t"], p["id"], bool(p["s"]), p["min"]) for p in ref["players"] if (p.get("min") or 0) > 0)
            self.assertEqual(got, want, f)
        self.assertGreaterEqual(n, 20)


@unittest.skipUnless(os.path.exists(NCAAB161) and os.path.exists(PBP069) and os.path.exists(AN044), "NCAAB extracts absent")
class NcaabParity(unittest.TestCase):
    def test_pre_state(self):
        rows = B.ncaab_team_rows(B.load_jsonl(PBP069), B.load_jsonl(AN044))
        idx = B.BoxIndex(rows, "NCAAB")
        pos = {(r["g"], r["t"]): (t, k) for t, rs in idx.by_team.items() for k, r in enumerate(rs)}
        n = bad = 0
        for ref in B.load_jsonl(NCAAB161):
            t, k = pos[(ref["g"], ref["t"])]
            got = B.bench_state(idx.by_team[t][max(0, k - 8):k], "NCAAB") if k else None
            n += 1
            if (got is None) != (ref["pre"] is None):
                bad += 1
            elif got is not None and not all(close(got[f], ref["pre"][f]) for f in ("n", "bsd", "bsdnb", "n10m", "jac", "stchg", "bpl")):
                bad += 1
        self.assertEqual(n, 5514)
        self.assertEqual(bad, 0)


if __name__ == "__main__":
    unittest.main()
