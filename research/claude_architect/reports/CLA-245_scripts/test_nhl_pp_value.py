#!/usr/bin/env python3
"""Unit tests for nhl_pp_value.py (CLA-245).

STATUS: NOT EXECUTED in the research session (python3 was refused). Every stage test compares
the Python port with the jq output saved in tests/expected_stage_*.jsonl, so a failure here
means the port and the tested jq implementation disagree.

    python3 -m unittest test_nhl_pp_value -v
"""
import json
import math
import os
import unittest

import nhl_pp_value as m

T = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tests")


def load(name):
    path = os.path.join(T, name)
    if name.endswith(".json"):
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    return m.read_jsonl(path)


class Helpers(unittest.TestCase):
    def test_jround_is_half_away_from_zero(self):
        self.assertEqual(m.jround(0.5), 1)
        self.assertEqual(m.jround(2.5), 3)       # Python round(2.5) is 2
        self.assertEqual(m.jround(-2.5), -3)
        self.assertEqual(m.rnd(0.060000000000000005, 4), 0.06)

    def test_name_keys_fold_accents(self):
        self.assertEqual(m.name_key("Juraj Slafkovský"), m.name_key("Juraj Slafkovsky"))
        self.assertEqual(m.name_key("Tést Producér"), "testproducer")
        self.assertEqual(m.short_key("J.T. Compher"), m.short_key("J. Compher"))
        self.assertEqual(m.short_key("M. Brandsegg-Nygård"), "mbrandseggnygard")

    def test_team_codes(self):
        self.assertEqual([m.team_code(x) for x in ("SJ", "TB", "LA", "NJ", "UTAH", "BOS")],
                         ["SJS", "TBL", "LAK", "NJD", "UTA", "BOS"])

    def test_situation_codes(self):
        self.assertEqual(m._situation("h", "1451"), "pp")    # away 4 skaters, home 5
        self.assertEqual(m._situation("a", "1451"), "sh")
        self.assertEqual(m._situation("h", "1541"), "sh")
        self.assertEqual(m._situation("h", "1551"), "ev")
        self.assertEqual(m._situation("h", "0651"), "en")    # away goalie pulled, home shoots at empty net
        self.assertEqual(m._situation("a", "0651"), "x6")    # away has the extra attacker: not a power play


class StageA(unittest.TestCase):
    def setUp(self):
        self.row = m.stage_a(load("fixture_pbp_game.json"))
        self.P = {p["p"]: p for p in self.row["P"]}

    def test_matches_jq_golden(self):
        self.assertTrue(m.same([self.row], load("expected_stage_a.jsonl")))

    def test_power_play_seconds(self):
        self.assertEqual((self.row["T"]["pp_h"], self.row["T"]["pp_a"]), (190, 240))

    def test_penalty_weights(self):
        # double minor 2; coincidental roughing 0; fighting 0; misconduct 0; minor 1; non-fighting major 1
        self.assertEqual((self.row["T"]["pen_h"], self.row["T"]["pen_a"]), (2, 2))
        self.assertEqual((self.row["T"]["pna_h"], self.row["T"]["pna_a"]), (3, 4))

    def test_goal_strengths(self):
        self.assertEqual((self.row["T"]["ppg_h"], self.row["T"]["shg_h"], self.row["T"]["ppg_a"]), (1, 1, 0))
        self.assertEqual((self.P[11]["g"], self.P[11]["ppg"], self.P[11]["ppas"]), (2, 0, 1))
        self.assertEqual((self.P[21]["g"], self.P[21]["ppg"]), (1, 0))     # extra-attacker goal
        self.assertEqual(self.P[23]["g"], 0)                              # shootout goal excluded


class StageA2(unittest.TestCase):
    def setUp(self):
        self.row = m.stage_a2(load("fixture_espn_summary.json"))
        self.P = {p["en"]: p for p in self.row["P"]}

    def test_matches_jq_golden(self):
        self.assertTrue(m.same([self.row], load("expected_stage_a2.jsonl")))

    def test_same_story_as_play_by_play_fixture(self):
        a = m.stage_a(load("fixture_pbp_game.json"))["T"]
        for k in ("pen_h", "pen_a", "pna_h", "pna_a", "ppg_h", "ppg_a", "shg_h", "shg_a"):
            self.assertEqual(self.row["T"][k], a[k], k)

    def test_bench_minor_counts_for_team_not_player(self):
        self.assertEqual(self.row["T"]["pen_a"], 2)
        self.assertEqual((self.P["203"]["pt"], self.P["203"]["pd"]), (0, 0))

    def test_local_date_codes_and_dropped_rows(self):
        self.assertEqual((self.row["d"], self.row["h"], self.row["a"]), ("2026-12-26", "SJS", "TBL"))
        self.assertEqual(len(self.row["P"]), 6)

    def test_not_final_returns_none(self):
        s = load("fixture_espn_summary.json")
        s["header"]["competitions"][0]["status"]["type"]["name"] = "STATUS_IN_PROGRESS"
        self.assertIsNone(m.stage_a2(s))


class StageA3(unittest.TestCase):
    def test_resolves_by_name_then_by_stat_line(self):
        e = dict(eid="E", utc="2026-12-27T00:00Z", h="AAA", a="BBB", T=dict(pp_h=100, pp_a=50),
                 P=[dict(nm="Juraj Slafkovsky", sn="J. Slafkovsky", t="h", pos="F", g=1, a=0, s=3, pim=0, ppg=1, ppas=0, pt=0, pd=0, pptoi=90),
                    dict(nm="Albert Johansson", sn="A. Johansson", t="a", pos="D", g=0, a=1, s=2, pim=2, ppg=0, ppas=0, pt=1, pd=0, pptoi=0),
                    dict(nm="Anton Johansson", sn="A. Johansson", t="a", pos="D", g=0, a=0, s=0, pim=0, ppg=0, ppas=0, pt=0, pd=0, pptoi=0),
                    dict(nm="No Match", sn="N. Match", t="a", pos="F", g=0, a=0, s=0, pim=0, ppg=0, ppas=0, pt=0, pd=0, pptoi=0)])
        b = dict(bx=1, gid=7, d="2026-12-26", start="2026-12-27T00:00:00Z", h="AAA", a="BBB", hg=1, ag=0,
                 P=[dict(p=1, sn="J. Slafkovský", t="h", pos="F", g=1, a=0, pts=1, ppg=1, pim=0, s=3),
                    dict(p=2, sn="A. Johansson", t="a", pos="D", g=0, a=1, pts=1, ppg=0, pim=2, s=2),
                    dict(p=3, sn="A. Johansson", t="a", pos="D", g=0, a=0, pts=0, ppg=0, pim=0, s=0)])
        r = m.stage_a3([e], [b])[0]
        self.assertEqual(sorted(p["p"] for p in r["P"]), [1, 2, 3])
        self.assertEqual(r["chk"]["via_statline"], ["Albert Johansson", "Anton Johansson"])
        self.assertEqual(r["chk"]["unres"], ["No Match"])
        self.assertEqual((r["T"]["pp_h"], r["T"]["pp_a"]), (108, 54))      # 1.0776 scale
        self.assertEqual((r["src"], r["id"], r["d"]), ("espn+box", 7, "2026-12-26"))


class StageB(unittest.TestCase):
    def setUp(self):
        self.inp = load("fixture_stage_b_inputs.jsonl")
        self.out = m.stage_b(self.inp)

    def row(self, kind, gid, p):
        return [r for r in self.out if r["kind"] == kind and r["gid"] == gid and r.get("p") == p][0]

    def test_matches_jq_golden(self):
        self.assertTrue(m.same(self.out, load("expected_stage_b.jsonl")))

    def test_future_games_change_nothing(self):
        self.assertTrue(m.same(m.stage_b(self.inp + load("fixture_future_games.jsonl")), self.out))

    def test_cold_start_and_updates(self):
        self.assertAlmostEqual(self.row("p", 1, 1)["f"]["pppr"], 0.11, places=12)
        self.assertAlmostEqual(self.row("p", 2, 1)["f"]["pppr"], 1.88 / 9, places=12)
        self.assertAlmostEqual(self.row("p", 2, 2)["f"]["pppr"], 1.56 / 9, places=12)
        self.assertAlmostEqual(self.row("p", 2, 3)["f"]["ptr"], 3.7 / 11, places=12)
        self.assertAlmostEqual(self.row("p", 2, 1)["f"]["M"], 7.3 / 3300 / 0.0021, places=12)
        self.assertAlmostEqual(self.row("p", 2, 1)["f"]["open"], 35 / 11, places=12)

    def test_same_game_outcome_is_not_in_its_own_features(self):
        r = self.row("p", 1, 1)
        self.assertEqual(r["y"]["ppp"], 1)
        self.assertEqual(r["f"]["n"], 0)

    def test_slate_rows(self):
        sp = self.row("sp", 4, 77)
        self.assertEqual((sp["known"], sp["f"]["n"], sp["pos"]), (False, 0, "F"))
        p1 = self.row("sp", 4, 1)["f"]
        self.assertAlmostEqual(p1["pppr"], 3.88 / 11, places=12)
        self.assertAlmostEqual(p1["p_ppp1"], 1 - math.exp(-p1["pppr"]), places=12)

    def test_end_state(self):
        fin = self.out[-1]
        self.assertEqual((fin["kind"], fin["state_through"], len(fin["LD"])), ("final", "2026-10-05", 3))
        self.assertEqual((fin["PL"]["1"]["n"], fin["PL"]["1"]["ne"], fin["TM"]["AAA"]["ne"]), (3, 1, 1))
        self.assertNotIn("9", fin["PL"])      # goalie


class StagesCDE(unittest.TestCase):
    def setUp(self):
        self.c = m.stage_c(load("fixture_stage_c_rows.jsonl"))
        self.d = m.stage_d(self.c, load("fixture_legs.jsonl"))
        self.P = {r["player_id"]: r for r in self.c if r["kind"] == "player"}

    def test_match_jq_goldens(self):
        self.assertTrue(m.same(self.c, load("expected_stage_c.jsonl")))
        self.assertTrue(m.same(self.d, load("expected_stage_d.jsonl")))
        self.assertTrue(m.same(m.stage_e(load("fixture_settled_legs.jsonl")), load("expected_stage_e.jsonl")))

    def test_flag_boundaries(self):
        self.assertEqual(self.P[501]["flags"], ["PP_EXPOSED", "S1_OPP_LOW_PEN", "S2_PP_PRODUCER"])
        self.assertEqual(self.P[502]["flags"], [])
        self.assertEqual(self.P[503]["flags"], ["PP_EXPOSED", "S2_PP_PRODUCER"])   # 2.92 is not below 2.92
        self.assertEqual((self.P[504]["status"], self.P[504]["flags"]), ("thin_history", []))

    def test_every_row_is_shadow_only_and_valid(self):
        for r in self.c + self.d:
            self.assertEqual(m.validate_row(r), [], r.get("leg_id") or r.get("player") or r.get("kind"))
            self.assertIs(r["acted_on"], False)
            self.assertEqual(r["stake_usd"], 0)

    def test_protected_rule_and_leg_flags(self):
        by = {(r["player"], r["side"]): r for r in self.d}
        self.assertEqual(len(self.d), 5)                       # the other slate is filtered out
        self.assertEqual(by[("Test Producer", "yes")]["flags"], ["PROT_REQUIRED", "S2_YES_FLOOR_PP_PRODUCER"])
        self.assertEqual(by[("Low Usage", "no")]["flags"], ["WIDE_QUOTE"])
        self.assertEqual(by[("No Body", "no")]["flags"], ["NO_FEATURE_JOIN"])
        # ask 0.85, bid 0.80: the float difference is 0.0499999..., the rounded width is 0.05 and counts as wide
        self.assertEqual(by[("Edge Case", "no")]["flags"], ["PP_EXPOSED_NO", "WIDE_QUOTE", "QUOTE_AFTER_START"])
        self.assertEqual(by[("Edge Case", "no")]["quote_width"], 0.05)
        for r in self.d:
            self.assertEqual(r["prot_required"], r["side"] == "yes")

    def test_validator_rejects_an_acted_on_row(self):
        bad = dict(self.d[0], acted_on=True, stake_usd=25)
        self.assertTrue(m.validate_row(bad))

    def test_post_mortem_tags(self):
        tag = m.post_mortem_tag
        self.assertEqual(tag(dict(sd="no", th=2, w=0, ypts=2, yppp=1)), "PP_DRIVEN")
        self.assertEqual(tag(dict(sd="no", th=2, w=0, ypts=3, yppp=1)), "EVEN_STRENGTH")
        self.assertIsNone(tag(dict(sd="no", th=2, w=1, ypts=1, yppp=1)))
        self.assertEqual(tag(dict(sd="yes", th=1, w=0, ypts=0, yppp=0)), "YES_MISS_NO_PP_POINT")

    def test_pp_unit_stacks(self):
        legs = [dict(side="no", flags=["PP_EXPOSED_NO"], pp_unit_key="1|EDM", player="A"),
                dict(side="no", flags=["PP_EXPOSED_NO"], pp_unit_key="1|EDM", player="B"),
                dict(side="no", flags=[], pp_unit_key="1|EDM", player="C"),
                dict(side="no", flags=["PP_EXPOSED_NO"], pp_unit_key="2|BOS", player="D")]
        self.assertEqual(m.pp_unit_stacks(legs), {"1|EDM": ["A", "B"]})


if __name__ == "__main__":
    unittest.main()
