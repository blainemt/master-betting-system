#!/usr/bin/env python3
"""Unit tests for ptype_shadow.py. NOT EXECUTED in the research session.

Run from this folder:  python3 -m unittest test_ptype_shadow -v
Goldens under tests/ are the outputs of the jq stages on the same fixtures.
"""
import json
import os
import unittest

import ptype_shadow as ps

T = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tests")


def rows(name):
    return ps.read_jsonl(os.path.join(T, name))


class StageA(unittest.TestCase):
    def game(self, sport):
        return ps.classify_game(json.load(open(os.path.join(T, "fixture_summary_%s.json" % sport))), sport)

    def test_nba_matches_jq(self):
        self.assertTrue(ps.approx_equal(self.game("nba"), rows("out_stage_a_nba.jsonl")))

    def test_ncaab_matches_jq(self):
        self.assertTrue(ps.approx_equal(self.game("ncaab"), rows("out_stage_a_ncaab.jsonl")))

    def test_nba_hand_counts(self):
        home, away = self.game("nba")
        self.assertEqual(home["c"], {"HM": [44, 68], "HL": [36, 32], "HE": [20, 0]})
        self.assertEqual(away["c"], {"EM": [40, 40], "TD": [20, 60], "TS": [20, 40], "U": [20, 0]})
        self.assertEqual(sum(v[1] for v in home["c"].values()), home["sc"])
        self.assertEqual(sum(v[1] for v in away["c"].values()), away["sc"])

    def test_ncaab_steal_swap(self):
        home, away = self.game("ncaab")
        self.assertEqual(away["c"]["TS"], [10, 20])
        self.assertEqual(home["c"], {"HM": [22, 34], "HL": [18, 16], "HE": [10, 0]})

    def test_player_buckets(self):
        away = self.game("nba")[1]
        b1 = [p for p in away["pl"] if p["id"] == "b1"][0]
        self.assertEqual((b1["pts"], b1["tp"], b1["tf"], b1["ep"], b1["ef"]), (80, 40, 20, 40, 20))

    def test_slate_rule(self):
        self.assertEqual(ps.slate_of("2026-12-01T00:30Z"), "2026-11-30")
        self.assertEqual(ps.slate_of("2026-12-01T19:00Z"), "2026-12-01")

    def test_unfinished_game_dropped(self):
        g = json.load(open(os.path.join(T, "fixture_summary_nba.json")))
        g["header"]["competitions"][0]["status"]["type"]["name"] = "STATUS_IN_PROGRESS"
        self.assertEqual(ps.classify_game(g, "nba"), [])


class StageB(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out = ps.stage_b(rows("fixture_stage_b_in.jsonl"))

    def tg(self, g, k):
        return [r for r in self.out if r["g"] == g and r["k"] == k and r["tg"] == 1][0]

    def test_matches_jq(self):
        key = lambda r: (r["sport"], r["slate"], r["g"], r["k"], r["tg"])
        self.assertTrue(ps.approx_equal(sorted(self.out, key=key), sorted(rows("out_stage_b.jsonl"), key=key)))

    def test_closed_form_matchup(self):
        self.assertAlmostEqual(self.tg("T8", "F1")["m"]["tr"], 172.5 / 750 + 152.5 / 750 - 0.19, places=12)
        self.assertAlmostEqual(self.tg("T8", "S1")["m"]["tr"], 112.5 / 750 + 132.5 / 750 - 0.19, places=12)
        self.assertAlmostEqual(self.tg("T8", "F1")["m"]["hl"], 216 / 750 + 232 / 750 - 0.32, places=12)
        self.assertAlmostEqual(self.tg("TC", "11")["m"]["tr"], 2 * 148.5 / 650 - 0.19, places=12)

    def test_minimum_games(self):
        self.assertIsNone(self.tg("T4", "F1")["f"])
        self.assertEqual(self.tg("T5", "F1")["f"]["g"], 4)
        self.assertIsNone(self.tg("T5", "F1")["pl"][0]["a"])

    def test_eligibility_drops(self):
        self.assertEqual(len(self.out), 42)
        self.assertFalse([r for r in self.out if r["g"] in ("NX", "C6")])

    def test_same_slate_game_not_used(self):
        f = self.tg("T8", "F1")["f"]
        self.assertEqual((f["ldt"], f["g"], f["n"]), ("2026-11-06", 6, 600))

    def test_no_row_leaks(self):
        for r in self.out:
            if r["f"] is not None:
                self.assertLess(r["f"]["ldt"], r["slate"])
            for p in r["pl"]:
                if p["a"] is not None:
                    self.assertLess(p["a"]["ldt"], r["slate"])

    def test_player_shares(self):
        pl = {p["id"]: p["a"] for p in self.tg("T8", "F1")["pl"]}
        self.assertAlmostEqual(pl["p1"]["trp"], 86 / 240, places=12)
        self.assertAlmostEqual(pl["p2"]["lcp"], 57 / 120, places=12)
        self.assertIsNone(pl["p9"])

    def test_unknown_opponent(self):
        r = self.tg("T8b", "F2")
        self.assertIsNone(r["m"])
        self.assertIsNotNone(r["f"])

    def test_mix_identity(self):
        m = self.tg("T8", "F1")["m"]
        self.assertAlmostEqual(m["mixd"], m["tr"] * m["pt"] + (1 - m["tr"]) * m["ph"] - m["pp"], places=12)


class StageC(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out = ps.stage_c(rows("out_stage_b.jsonl"))

    def test_matches_jq(self):
        self.assertTrue(ps.approx_equal(self.out, rows("out_stage_c.jsonl")))

    def test_zero_action_everywhere(self):
        for r in self.out:
            self.assertEqual((r["action"], r["p_adj"], r["stake_usd"]), ("none", 0, 0))

    def test_flags_and_hints(self):
        p = {r["athlete_id"]: r for r in self.out if r["kind"] == "player" and r["game_id"] == "T8"}
        self.assertEqual(p["p1"]["flags"], ["TR_DEP_HI", "TR_ENV_HI"])
        self.assertEqual(p["p1"]["hints"]["no_ceiling"], "shadow_tailwind")
        self.assertEqual(p["p2"]["flags"], ["LATE_SCORER", "LISTED_OUT", "TR_ENV_HI"])
        self.assertEqual(p["p9"]["status"], "NO_HISTORY")

    def test_threshold_boundary(self):
        t = [r for r in self.out if r["kind"] == "team" and r["game_id"] == "T8" and r["team_key"] == "F1"][0]
        self.assertEqual(t["centred"]["opp_tr_allow_c"], 0.0133)
        self.assertNotIn("OPP_TR_ALLOW_HI", t["flags"])

    def test_keys(self):
        self.assertEqual(ps.kalshi_key("Quin Two Jr."), "QTWO")
        self.assertEqual(ps.name_key("Quin Two Jr."), "quintwojr")

    def test_r4_rounds_half_away_from_zero(self):
        self.assertEqual(ps.r4(0.00005), 0.0001)
        self.assertEqual(ps.r4(-0.00005), -0.0001)

    def test_validator(self):
        ok = [r for r in self.out if r["status"] in ("OK", "OK_STALE")]
        thin = [r for r in self.out if r["status"] == "THIN"][0]
        self.assertEqual(ps.validate_row(thin), ["status_THIN"])
        bad = dict(thin, action="veto", status="OK")
        self.assertEqual(ps.validate_row(bad), ["non_shadow_action"])
        for r in ok:
            self.assertEqual(ps.validate_row(r), [])


class StageD(unittest.TestCase):
    def test_matches_jq(self):
        got = ps.stage_d(rows("out_stage_c.jsonl"), rows("fixture_pm_legs.jsonl"))
        self.assertTrue(ps.approx_equal(got, rows("out_stage_d.jsonl")))
        self.assertEqual([r["pm_tag"] for r in got],
                         ["HIT_IN_LEAD_CELL", "MISS_IN_LEAD_CELL", "MISS_LOW_TRANSITION_ENV", "MISS_NO_PTYPE_SIGNAL",
                          "NO_ROW", "MISS_NO_PTYPE_SIGNAL", "HIT_IN_LEAD_CELL"])
        self.assertEqual(got[5]["cells"], [])


if __name__ == "__main__":
    unittest.main()
