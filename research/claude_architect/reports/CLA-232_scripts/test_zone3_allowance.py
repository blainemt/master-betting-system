#!/usr/bin/env python3
"""Unit tests for zone3_allowance.py (CLA-232).

STATUS: NOT EXECUTED. Python was refused in the worker session. The golden
files in tests/ were produced by the jq stage programs, which did run, and the
jq assertion program (tests/assertions.jq, 32 of 32 passing) checks the same
facts. Run:  python3 -m unittest test_zone3_allowance -v
"""
import json
import math
import os
import unittest

import zone3_allowance as z

HERE = os.path.dirname(os.path.abspath(__file__))
T = os.path.join(HERE, "tests")


def load(name):
    return z.read_jsonl(os.path.join(T, name))


class Fixtures(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(os.path.join(T, "fixture_summary.json"), encoding="utf-8") as fh:
            cls.game = z.stage_a(json.load(fh))
        inputs = load("fixture_stage_b_inputs.jsonl")
        cls.games = [r for r in inputs if "players" in r]
        cls.sched = [r for r in inputs if "sc" in r]
        cls.targets = [r for r in inputs if "tg" in r]
        cls.vendor = [r for r in inputs if "vd" in r]
        cls.state = z.stage_b(cls.games, cls.sched, cls.targets)
        cls.shadow = z.stage_c(cls.state, cls.vendor, "test")

    def state_row(self, slate, pid, tg=1):
        return [r for r in self.state if r["slate"] == slate and r["id"] == pid and r["tg"] == tg][0]

    def player(self, name, slate="2026-12-07"):
        return [r for r in self.shadow if r["row_type"] == "player"
                and r["player_name"] == name and r["slate_date"] == slate][0]


class StageA(Fixtures):
    def test_matches_jq_golden(self):
        self.assertTrue(z.approx_equal([self.game], load("expected_stage_a.jsonl")))

    def test_home_team_counts_by_hand(self):
        home = self.game["teams"][0]
        want = {"c3a": 3, "c3m": 2, "ab3a": 2, "ab3m": 1, "hv": 3, "hvm": 0, "pfga": 9, "pfgm": 4}
        self.assertEqual({k: home[k] for k in want}, want)

    def test_away_team_counts_by_hand(self):
        away = self.game["teams"][1]
        want = {"c3a": 1, "c3m": 0, "ab3a": 1, "ab3m": 1, "hv": 1, "hvm": 1, "pfga": 3, "pfgm": 2}
        self.assertEqual({k: away[k] for k in want}, want)

    def test_zone_boundaries(self):
        self.assertEqual(z.zone_of(9), "c")       # straight section ends 8.75 ft out
        self.assertEqual(z.zone_of(10), "a")
        self.assertEqual(z.zone_of(-5), "c")      # ESPN y goes negative behind the basket line
        self.assertEqual(z.zone_of(-9), "h")      # unusable coordinate
        self.assertEqual(z.zone_of(33), "a")
        self.assertEqual(z.zone_of(34), "h")      # heave
        self.assertEqual(z.zone_of(None), "h")    # missing coordinate

    def test_free_throw_and_dnp_excluded(self):
        self.assertEqual(len(self.game["players"]), 4)
        p101 = [p for p in self.game["players"] if p["id"] == "101"][0]
        self.assertEqual((p101["c3a"], p101["c3m"], p101["ab3a"], p101["hv"]), (3, 2, 0, 2))


class StageB(Fixtures):
    def test_matches_jq_golden(self):
        self.assertTrue(z.approx_equal(self.state, load("expected_stage_b.jsonl")))

    def test_window_and_last_ten(self):
        r = self.state_row("2026-12-07", "101")
        self.assertEqual((r["P"]["nw"], r["P"]["gp"], r["OD10"]["n"]), (20, 24, 10))

    def test_corner_share_and_zone_index_by_hand(self):
        r = self.state_row("2026-12-07", "101")
        cs = 12.76 / 92
        self.assertAlmostEqual(r["f"]["cs"], cs, places=12)
        idx = cs * ((60 / 516) / (144 / 1512)) + (1 - cs) * ((168 / 516) / (504 / 1512))
        self.assertAlmostEqual(r["f"]["lz"], math.log(idx), places=9)
        self.assertAlmostEqual(r["f"]["game_xtf"], 2 * (228 / 516 - 648 / 1512), places=12)

    def test_no_same_day_or_future_game(self):
        for r in self.state:
            for blk in (r["P"], r["OD"], r["TD"]):
                if blk and blk.get("last") is not None:
                    self.assertLess(blk["last"], r["slate"])

    def test_leak_canary(self):
        """Deleting every game from Nov 10 on must not change the Nov 9 row."""
        early_games = [g for g in self.games if g["dt"] < "2026-11-10"]
        cut = z.stage_b(early_games, self.sched, self.targets)
        for slate in ("2026-10-30", "2026-11-09"):
            a = [r for r in self.state if r["slate"] == slate]
            b = [r for r in cut if r["slate"] == slate]
            self.assertTrue(z.approx_equal(a, b))
        self.assertTrue(z.approx_equal(cut, load("expected_stage_b_truncated.jsonl")))

    def test_target_resolution(self):
        by_name = [r for r in self.state if r["nm"] == "ED ECHO"][0]
        self.assertEqual((by_name["id"], by_name["t"]), ("202", "BBB"))
        self.assertEqual([r["id"] for r in self.state if r["kp"]], ["301", "302"])

    def test_missing_games_counted(self):
        r = self.state_row("2026-12-07", "301")
        self.assertEqual((r["f"]["miss_opp"], r["f"]["sched_opp"], r["f"]["miss_team"]), (2, 26, 0))

    def test_prehistory_row_is_null(self):
        r = [x for x in self.state if x["slate"] == "2026-10-30"][0]
        self.assertIsNone(r["OD"])
        self.assertIsNone(r["f"]["lz"])
        self.assertEqual(r["P"]["nw"], 0)


class StageC(Fixtures):
    def test_matches_jq_golden(self):
        self.assertTrue(z.approx_equal(self.shadow, load("expected_stage_c.jsonl")))

    def test_never_actionable(self):
        for r in self.shadow:
            self.assertIs(r["promoted"], False)
            self.assertEqual(r["action"], "NONE")
            self.assertEqual(r["max_stake_change_usd"], 0.0)
            self.assertEqual(z.validate(r), [])

    def test_vendor_date_guard(self):
        early = self.player("Al Alpha", "2026-11-09")["features"]
        late = self.player("Al Alpha")["features"]
        self.assertIsNone(early["vendor_snapshot_date"])
        self.assertIsNone(early["vendor_log_idx_zone"])
        self.assertEqual(late["vendor_snapshot_date"], "2026-11-30")
        self.assertEqual(late["vendor_log_idx_zone"], 0.0826)

    def test_flags(self):
        self.assertEqual(self.player("Bo Bravo Jr.")["flags"], ["ZONE_HI", "H1_PLAYER", "H2_GAME", "LISTED_OUT"])
        self.assertEqual(self.player("Dee Delta")["flags"], ["ZONE_HI", "H1_PLAYER", "H2_GAME", "TEAM_CHANGED"])
        self.assertEqual(self.player("Al Alpha", "2026-11-09")["flags"], [])
        rookie = self.player("New Rookie")
        self.assertEqual((rookie["status"], rookie["tier"], rookie["flags"]), ("NO_HISTORY", "none", []))

    def test_join_keys(self):
        self.assertEqual(self.player("Bo Bravo Jr.")["player_key"], "bo bravo")
        self.assertEqual(self.player("Fay Foxtrot-Golf")["player_key"], "fay foxtrot golf")
        self.assertEqual(self.player("Fay Foxtrot-Golf")["kalshi_player_prefix"], "CCCFFOXTROTGOLF")
        self.assertEqual(self.player("Hal O’Hotel")["kalshi_player_prefix"], "CCCHOHOTEL")
        self.assertEqual(z.kalshi_prefix("Karl-Anthony Towns", "NY"), "NYKKTOWNS")

    def test_upper_bound_by_hand(self):
        f = self.player("Al Alpha")["features"]
        ub = 1 + 0.61 * ((228 / 516) / (648 / 1512) - 1)
        self.assertEqual(f["ub_attempt_mult"], z.r4(ub))
        self.assertEqual(f["ub_dp_yes_1plus"], z.r4(math.exp(-1.45) - math.exp(-1.45 * ub)))
        self.assertEqual(f["ceil_rung"], 4)
        self.assertLess(f["ub_dp_no_ceiling"], 0)

    def test_game_rows(self):
        games = {r["slate_date"]: r for r in self.shadow if r["row_type"] == "game"}
        self.assertEqual(games["2026-12-07"]["flags"], ["H2_GAME"])
        self.assertEqual(games["2026-12-07"]["features"]["vendor_game_xtf"], 0.05)
        self.assertEqual(games["2026-11-09"]["status"], "THIN_SAMPLE")
        self.assertEqual(games["2026-11-09"]["flags"], [])


class LegRules(unittest.TestCase):
    P = {"status": "OK", "flags": ["ZONE_HI", "H1_PLAYER"], "features": {"log_idx_zone": 0.05}}

    def test_h1_fires_only_inside_its_cell(self):
        self.assertTrue(z.h1_leg(self.P, "yes", 1, 0.91, 0.89))
        self.assertFalse(z.h1_leg(self.P, "yes", 1, 0.93, 0.91))      # ask band is 0.90 to under 0.93
        self.assertFalse(z.h1_leg(self.P, "yes", 1, 0.89, 0.87))
        self.assertFalse(z.h1_leg(self.P, "yes", 2, 0.91, 0.89))      # 1+ rung only
        self.assertFalse(z.h1_leg(self.P, "no", 1, 0.91, 0.89))
        self.assertFalse(z.h1_leg(self.P, "yes", 1, 0.92, 0.86))      # quote 5c or wider
        self.assertFalse(z.h1_leg(None, "yes", 1, 0.91, 0.89))

    def test_h1_respects_status_and_injury(self):
        out = dict(self.P, flags=["ZONE_HI", "H1_PLAYER", "LISTED_OUT"])
        thin = dict(self.P, status="THIN_SAMPLE")
        self.assertFalse(z.h1_leg(out, "yes", 1, 0.91, 0.89))
        self.assertFalse(z.h1_leg(thin, "yes", 1, 0.91, 0.89))

    def test_bp59_mirror(self):
        self.assertTrue(z.bp59_blocked("no", 0.80, 0.78))
        self.assertTrue(z.bp59_blocked("no", 0.79, 0.81))             # mid at 0.80
        self.assertFalse(z.bp59_blocked("no", 0.79, 0.77))
        self.assertFalse(z.bp59_blocked("yes", 0.95, 0.93))

    def test_zone_class(self):
        self.assertEqual(z.zone_class(self.P), "HI")
        self.assertEqual(z.zone_class(dict(self.P, features={"log_idx_zone": -0.03})), "LO")
        self.assertEqual(z.zone_class(dict(self.P, features={"log_idx_zone": 0.0299})), "MID")
        self.assertEqual(z.zone_class(dict(self.P, status="NO_HISTORY")), "NA")


class Helpers(unittest.TestCase):
    def test_jq_rounding(self):
        self.assertEqual(z.jround(2.5), 3)
        self.assertEqual(z.jround(-2.5), -3)
        self.assertEqual(z.r4(0.12344), 0.1234)
        self.assertEqual(z.r4(-0.05793), -0.0579)
        self.assertIsNone(z.r4(None))

    def test_slate_date(self):
        self.assertEqual(z.slate_date("2026-11-01T00:30Z"), "2026-10-31")
        self.assertEqual(z.slate_date("2026-12-27T20:30Z"), "2026-12-27")

    def test_poisson(self):
        self.assertAlmostEqual(z.poisson_ge(2.8, 1), 1 - math.exp(-2.8), places=12)
        self.assertAlmostEqual(z.poisson_ge(2.8, 1), 0.9392, places=4)          # CLA-142 section 5.2
        self.assertAlmostEqual(z.poisson_ge(2.8 * 1.041, 1), 0.9458, places=3)
        self.assertAlmostEqual(z.poisson_ge(2.0, 5), 0.0527, places=4)

    def test_validate_rejects_lookahead_and_accuracy(self):
        row = {"schema_version": z.SCHEMA, "promoted": False, "action": "NONE", "max_stake_change_usd": 0.0,
               "slate_date": "2026-12-27", "feature_max_game_date": "2026-12-27", "features": {}}
        self.assertIn("feature date not before slate date (look-ahead)", z.validate(row))
        row = dict(row, feature_max_game_date="2026-12-25",
                   features={"vendor_snapshot_date": "2026-12-27", "opp_c3_acc_allowed": 0.37})
        problems = z.validate(row)
        self.assertEqual(len(problems), 2)
        row = dict(row, features={}, promoted=True)
        self.assertEqual(z.validate(row), ["shadow rows must not be actionable"])


if __name__ == "__main__":
    unittest.main()
