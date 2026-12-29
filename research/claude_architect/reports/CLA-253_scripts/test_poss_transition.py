"""Unit tests for poss_transition.py (CLA-253). NEVER EXECUTED: Python is refused in the runner.

Run from this folder:  python3 -m unittest test_poss_transition -v
The expected values below were derived by hand and match the jq outputs in tests/ (32 of 32 jq assertions).
"""
import json
import os
import unittest

import poss_transition as pt

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tests")


def load(name):
    with open(os.path.join(HERE, name)) as fh:
        return json.load(fh)


def tg(rows, team):
    return next(r for r in rows if r["r"] == "tg" and r["t"] == team)


class StageA(unittest.TestCase):
    def setUp(self):
        self.nba = pt.stage_a(load("fixture_summary_nba.json"))
        self.cbb = pt.stage_a(load("fixture_summary_ncaab.json"))

    def test_nba_home(self):
        r = tg(self.nba, "AAA")
        got = [r[k] for k in ("n", "ls", "ln", "tr", "tr6", "tr8", "tr10", "trp", "liv", "sL", "em7", "pts", "slate")]
        self.assertEqual(got, [8, 90, 8, 3, 2, 3, 3, 6, 3, 1, 1, 13, "2026-11-30"])

    def test_nba_away_nine_second_break_is_not_transition_at_eight(self):
        r = tg(self.nba, "BBB")
        self.assertEqual([r["n"], r["ls"], r["tr"], r["tr8"], r["tr10"], r["liv"], r["pts"]], [9, 127, 0, 0, 1, 2, 10])

    def test_nba_players(self):
        pg = {r["id"]: [r["fga"], r["pts"], r["tfga"], r["tpts"]] for r in self.nba if r["r"] == "pg"}
        self.assertEqual(pg, {"a1": [4, 6, 2, 4], "a2": [2, 4, 1, 2], "a3": [2, 3, 0, 0],
                              "b1": [4, 4, 0, 0], "b2": [3, 6, 0, 0]})

    def test_ncaab_steal_swap_and_missed_free_throw(self):
        h, a = tg(self.cbb, "CCC"), tg(self.cbb, "DDD")
        self.assertEqual([h["n"], h["ls"], h["tr"], h["tr8"], h["tr10"], h["trp"], h["liv"], h["sL"], h["pts"]],
                         [6, 80, 2, 1, 2, 4, 3, 2, 11])
        self.assertEqual([a["n"], a["ls"], a["tr"], a["trp"], a["pts"]], [5, 75, 1, 1, 3])
        self.assertEqual(h["slate"], "2026-12-01")

    def test_points_equal_score_and_no_ncaab_player_rows(self):
        for r in self.nba + self.cbb:
            if r["r"] == "tg":
                self.assertEqual(r["pts"], r["sc"])
        self.assertFalse([r for r in self.cbb if r["r"] == "pg"])

    def test_unfinished_or_short_game_is_skipped(self):
        doc = load("fixture_summary_nba.json")
        doc["plays"] = doc["plays"][:50]
        self.assertEqual(pt.stage_a(doc), [])


class StageBC(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = pt.read_jsonl(os.path.join(HERE, "fixture_rows.jsonl"))
        cls.b = pt.stage_b(cls.rows)
        cls.c = pt.stage_c(cls.b)

    def test_asof_uses_strictly_earlier_slates(self):
        for r in self.b:
            if r["r"] == "tg":
                earlier = [x for x in self.rows if x["r"] == "tg" and x["sport"] == r["sport"]
                           and x["tid"] == r["tid"] and x["slate"] < r["slate"]]
                self.assertEqual(r["a"]["g"], len(earlier))

    def test_shrunk_rate_recomputed_from_raw_rows(self):
        hist = [x for x in self.rows if x["r"] == "tg" and x["sport"] == "NBA" and x["slate"] < "2026-11-22"]
        league = sum(x["tr"] for x in hist) / sum(x["n"] for x in hist)
        mine = [x for x in hist if x["tid"] == "1"]
        want = (sum(x["tr"] for x in mine) + 300 * league) / (sum(x["n"] for x in mine) + 300)
        t = next(r for r in self.b if r["r"] == "target" and r["g"] == "NT-A" and r["t"] == "T01")
        self.assertAlmostEqual(t["a"]["tr_o"], want, places=12)
        self.assertAlmostEqual(t["L"]["tr"], league, places=12)

    def test_matches_jq_goldens(self):
        self.assertTrue(pt.close_enough(self.b, pt.read_jsonl(os.path.join(HERE, "out_stage_b.jsonl"))))
        got = [{k: v for k, v in r.items() if k != "built_at_utc"} for r in self.c]
        self.assertTrue(pt.close_enough(got, pt.read_jsonl(os.path.join(HERE, "out_stage_c.jsonl"))))

    def test_statuses_and_flags(self):
        sides = [r for r in self.c if r["row"] == "game_side"]
        self.assertEqual([r["status"] for r in sides],
                         ["OK", "OK", "NO_HISTORY", "NO_HISTORY", "OK_STALE", "OK_STALE", "OK", "OK"])
        self.assertEqual(sides[0]["flags"], ["NBA_PTS_OPP_TRANSITION_HI", "PACE_FAST"])
        traded = next(r for r in self.c if r.get("player_id") == "P5a")
        self.assertIn("TEAM_CHANGED", traded["flags"])

    def test_no_row_changes_a_probability(self):
        for r in self.c:
            self.assertEqual(r["prob_adjustment"], 0)
            self.assertTrue(r["shadow_only"] and r["leak_ok"])

    def test_helpers(self):
        self.assertEqual(pt.name_key("Beta O-Neal Jr."), "betaonealjr")
        self.assertEqual(pt.r4(0.00005), 0.0001)   # half away from zero, unlike round()
        self.assertIsNone(pt.r4(None))


class StageE(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        shadow = pt.read_jsonl(os.path.join(HERE, "out_stage_c.jsonl"))
        cls.out = pt.annotate_legs(shadow, pt.read_jsonl(os.path.join(HERE, "fixture_legs_prebet.jsonl")))
        cls.by = {r["leg_key"]: r for r in cls.out}

    def test_yes_player_prop_without_prot_fails(self):
        self.assertEqual(self.by["KXNBAREB-NTA-P1A-6|yes"]["audit_result"], "FAIL_STANDING_RULE")
        self.assertEqual(self.by["KXNBAPTSPROT-NTA-P1A-20|yes"]["audit_result"], "LOG_ONLY")
        self.assertEqual(self.by["KXNBAPTS-NTA-P16B-25|no"]["audit"], [])

    def test_dabble_slip_must_be_sixteen(self):
        self.assertEqual(self.by["DAB-D1-0"]["audit"], ["DABBLE_SLIP_NOT_16"])
        d2 = [r for r in self.out if r["leg_key"].startswith("DAB-D2-")]
        self.assertEqual(len(d2), 16)
        self.assertTrue(all(r["audit_result"] == "LOG_ONLY" for r in d2))

    def test_scope_and_other_sports(self):
        self.assertNotIn("NBA_PTS_OPP_TRANSITION_HI", self.by["KXNBAREB-NTA-P1A-6|yes"]["flags"])
        self.assertEqual(self.by["KXNHLSOG-X-3|yes"]["feed_status"], "NOT_APPLICABLE")
        self.assertEqual(self.by["KXNBAPTS-NTZ-Q-30|no"]["feed_status"], "NO_FEED_ROW")
        self.assertEqual(self.by["KXNBAPTSPROT-NTA-P1B-10|yes"]["audit_result"], "WARN")

    def test_matches_jq_golden(self):
        self.assertTrue(pt.close_enough(self.out, pt.read_jsonl(os.path.join(HERE, "out_stage_e.jsonl"))))


class StageD(unittest.TestCase):
    LEG = dict(mk="player_points", side="yes", hit=0, p=dict(apl_g=14.0, tr_exp=0.16, gp=12, ptr=0.25))

    def box(self, apl, tr):
        return dict(n=100, tr=tr, ls=apl * 100, ln=100, ols=apl * 100, oln=100)

    def test_slow_game_counts_against_an_over(self):
        out = pt.postmortem(self.LEG, self.box(14.7, 16), dict(tpts=4))
        self.assertEqual(out["against_leg"], ["PACE_SHORTFALL"])
        self.assertEqual(out["verdict"], "MISS_POSSESSION_CONTEXT")

    def test_dry_transition_night_and_no_box(self):
        out = pt.postmortem(self.LEG, self.box(14.0, 11), dict(tpts=0))
        self.assertEqual(out["tags"], ["TRANSITION_SHORTFALL", "PLAYER_TRANSITION_DRY"])
        self.assertEqual(pt.postmortem(self.LEG, None, None)["verdict"], "NO_BOX")

    def test_fast_game_does_not_count_against_an_over(self):
        out = pt.postmortem(self.LEG, self.box(13.2, 16), dict(tpts=4))
        self.assertEqual(out["tags"], ["PACE_SURPLUS"])
        self.assertEqual(out["verdict"], "MISS_NOT_POSSESSION")


if __name__ == "__main__":
    unittest.main()
