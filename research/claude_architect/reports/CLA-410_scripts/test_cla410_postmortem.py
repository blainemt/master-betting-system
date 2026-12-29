"""Unit and parity tests for cla410_postmortem.py.

NOT EXECUTED: python3 was refused in the research runner on 2026-12-27. Expected values in the
parity classes are the outputs the jq programs in README.md printed on the real files in this
folder; a first run of  python3 -m unittest test_cla410_postmortem -v  is the cross-check.
"""
import os
import unittest

import cla410_postmortem as m

HERE = os.path.dirname(os.path.abspath(__file__))


def p(name):
    return os.path.join(HERE, name)


HAVE_DATA = all(os.path.exists(p(f)) for f in ("legs410.jsonl", "tk410.jsonl", "qbx.jsonl"))


def leg(**kw):
    base = {"t": "KXNFLRECYDSPROT-26DEC26WASMIN-WASX1-40", "sd": "yes", "sp": "nfl", "cls": "prot_floor_yes",
            "fam": "recv", "g": "2026_16_WAS_MIN", "team": "WAS", "timing": "pre_game", "a": 0.9,
            "bb": None, "pb": None, "pffb": None, "resp": None, "br": None, "y": 1, "o": "hit",
            "d": "2026-12-26", "tk": "T1"}
    base.update(kw)
    return base


class TestHelpers(unittest.TestCase):
    def test_jround_half_away(self):
        self.assertEqual(m.jround(0.5), 1)
        self.assertEqual(m.jround(-0.5), -1)
        self.assertEqual(m.jround(2.5), 3)
        self.assertEqual(m.r1(0.6269), 62.7)

    def test_bucket_edges(self):
        self.assertEqual(m.bucket(0.3333), "lo")
        self.assertEqual(m.bucket(0.3334), "mid")
        self.assertEqual(m.bucket(0.6666), "mid")
        self.assertEqual(m.bucket(0.6667), "hi")
        self.assertIsNone(m.bucket(None))


class TestFlags(unittest.TestCase):
    def test_hib_and_bad(self):
        self.assertEqual(m.leg_flags(leg(bb="hi", resp=-0.5)), ["HIB", "HIBBAD", "HIBPROT"])
        self.assertEqual(m.leg_flags(leg(bb="hi", resp=-0.342)), ["HIB", "HIBBAD", "HIBPROT"])
        self.assertEqual(m.leg_flags(leg(bb="hi", resp=-0.3)), ["HIB", "HIBPROT"])

    def test_no_side_never_gets_yes_flags(self):
        self.assertEqual(m.leg_flags(leg(sd="no", cls="prop_no_ceiling", bb="hi", pb="hi")), [])
        self.assertEqual(m.leg_flags(leg(sd="no", cls="prop_no_ceiling", bb="lo")), ["LOBNOC"])

    def test_s1_threshold(self):
        self.assertIn("S1", m.leg_flags(leg(fam="rush", br=0.90, bb="hi")))
        self.assertNotIn("S1", m.leg_flags(leg(fam="rush", br=0.899, bb="hi")))
        self.assertIn("S1T", m.leg_flags(leg(fam="rush", br=0.70, bb="hi")))

    def test_ingame(self):
        self.assertEqual(m.leg_flags(leg(timing="in_game")), ["INGAME"])

    def test_qbcap_cuts_fourth_and_unpriced_first(self):
        legs = [leg(t=f"L{i}", a=a) for i, a in enumerate([0.95, 0.9, 0.85, 0.8])] + [leg(t="LN", a=None)]
        self.assertEqual(m.qbcap_cut(legs), {"L3|yes", "LN|yes"})
        self.assertEqual(m.qbcap_cut(legs, null_ask_as_zero=False), {"L3|yes"})


class TestCategory(unittest.TestCase):
    def test_order(self):
        self.assertEqual(m.miss_category(leg(timing="in_game"), 0.3), "1_in_game")
        self.assertEqual(m.miss_category(leg(timing="unknown"), 0.3), "2_unknown_time")
        self.assertEqual(m.miss_category(leg(bb="hi"), 0.59), "3_pass_yes_qb_bust")
        self.assertEqual(m.miss_category(leg(bb="hi"), 0.60), "4_pass_yes_hiblitz")
        self.assertEqual(m.miss_category(leg(bb="lo"), None), "5_pass_yes_other")
        self.assertEqual(m.miss_category(leg(fam="rush"), None), "6_rush_yes")
        self.assertEqual(m.miss_category(leg(fam="td", cls="std_prop_yes"), None), "7_td_yes")
        self.assertEqual(m.miss_category(leg(sd="no", cls="prop_no_ceiling"), None), "8_no_ceiling")
        self.assertEqual(m.miss_category(leg(fam="game", cls="game_line"), None), "9_game_line")


class TestRescue(unittest.TestCase):
    def test_rescue_needs_every_miss_flagged_and_no_ungraded(self):
        t_ok = {"res": "no", "legs": [{"o": "miss", "f": ["HIB"]}, {"o": "hit", "f": []}]}
        t_other_miss = {"res": "no", "legs": [{"o": "miss", "f": ["HIB"]}, {"o": "miss", "f": []}]}
        t_ungraded = {"res": "no", "legs": [{"o": "miss", "f": ["HIB"]}, {"o": None, "f": []}]}
        r = m.rescue([t_ok, t_other_miss, t_ungraded], "HIB")
        self.assertEqual(r["tickets_with_flag"], 3)
        self.assertEqual(r["rescued"], 1)
        self.assertEqual(r["lost_tickets_where_flag_missed"], 3)


class TestRules(unittest.TestCase):
    def test_r1_weight_zero(self):
        self.assertEqual(m.r1_blitz_weight(["HI_BLITZ", "HI_BLITZ_BAD_RESPONSE"]), 0.0)
        self.assertFalse(m.PROMOTED)

    def test_r2_kickoff(self):
        self.assertTrue(m.r2_pregame_ok(999.0, 1000.0))
        self.assertFalse(m.r2_pregame_ok(1000.0, 1000.0))

    def test_r3_ceil_of_whole_wave(self):
        self.assertEqual(m.r3_reuse_limit(1), 1)
        self.assertEqual(m.r3_reuse_limit(5), 2)
        self.assertEqual(m.r3_reuse_limit(16), 7)   # ceil(6.4)
        self.assertEqual(m.r3_reuse_limit(28), 12)  # ceil(11.2)

    def test_r4_floor_half_of_whole_wave_min_one(self):
        self.assertEqual(m.r4_teamgame_limit(1), 1)   # max(1, 0)
        self.assertEqual(m.r4_teamgame_limit(3), 1)
        self.assertEqual(m.r4_teamgame_limit(5), 2)
        self.assertEqual(m.r4_teamgame_limit(16), 8)

    def test_r5(self):
        three = [leg(t=f"L{i}") for i in range(3)]
        self.assertTrue(m.r5_ticket_ok(three))
        self.assertFalse(m.r5_ticket_ok(three + [leg(t="L9", a=0.5)]))

    def test_r6_tiebreak(self):
        a = {"p": 0.931, "flags": ["S1_RB_TOP_BLITZ"]}
        b = {"p": 0.928, "flags": []}
        self.assertIs(m.r6_tiebreak(a, b), b)          # both round to 93
        c = {"p": 0.95, "flags": ["S1"]}
        self.assertIs(m.r6_tiebreak(c, b), c)          # a point or more always wins

    def test_wave_check_denominator_is_whole_wave(self):
        diggs = leg(t="DIGGS", g="2026_16_WAS_MIN", team="WAS")
        other = leg(t="OTHER", g="2026_16_LA_SEA", team="LA", sd="no", cls="prop_no_ceiling")
        wave = [[diggs], [diggs], [diggs], [other], [other]]      # 5 tickets
        out = m.wave_check(wave)
        self.assertEqual(out["leg_limit"], 2)                  # ceil(0.4 * 5)
        self.assertEqual(out["teamgame_limit"], 2)             # floor(0.5 * 5)
        self.assertEqual(out["legs_over"], ["DIGGS|yes"])
        self.assertEqual(out["teamgames_over"], ["2026_16_WAS_MIN|WAS"])
        # Dropping the two tickets that carry neither would wrongly shrink both limits to 2 and 1.
        out3 = m.wave_check(wave[:3])
        self.assertEqual((out3["leg_limit"], out3["teamgame_limit"]), (2, 1))


class TestPermutationGenerator(unittest.TestCase):
    def test_park_miller_first_values(self):
        s = 12345
        s = (s * 16807) % 2147483647
        self.assertEqual(s, 207482415)
        s = (s * 16807) % 2147483647
        self.assertEqual(s, 1790989824)


@unittest.skipUnless(HAVE_DATA, "real extracts not present")
class TestParityWithJq(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.legs = m.read_jsonl(p("legs410.jsonl"))
        cls.tickets = m.read_jsonl(p("tk410.jsonl"))
        cls.qbr = m.qb_ratio_lookup(m.read_jsonl(p("qbx.jsonl")))

    def test_flags_recompute_tk410(self):
        counts = {}
        for t in self.tickets:
            for l in t["legs"]:
                for f in l.get("f") or []:
                    counts[f] = counts.get(f, 0) + 1
        self.assertEqual(counts, {"HIB": 297, "HIBBAD": 59, "HIBPROT": 108, "HIP": 277, "INGAME": 246,
                                  "LOBNOC": 268, "PFFHI": 356, "QBCAP3": 70, "S1": 30, "S1T": 65})
        recomputed = sum(1 for l in self.legs if "HIB" in m.leg_flags(l))
        self.assertEqual(recomputed, 297)

    def test_l2_hib(self):
        u = [x for x in m.unique_pregame_priced(self.legs) if m.is_yes_prop(x) and m.is_passing(x)]
        f = m.clustered_stats([x for x in u if x.get("bb") == "hi"])
        o = m.clustered_stats([x for x in u if x.get("bb") != "hi"])
        self.assertEqual((f["n"], f["g"], f["hit"], f["ask"], f["gap"], f["se"]), (67, 17, 62.7, 81.9, -19.2, 9.1))
        self.assertEqual((o["n"], o["g"], o["hit"], o["ask"], o["gap"], o["se"]), (94, 32, 79.8, 81.8, -2.0, 5.1))

    def test_l1_overall(self):
        s = m.clustered_stats(m.unique_pregame_priced(self.legs))
        self.assertEqual((s["n"], s["g"], s["hit"], s["ask"], s["gap"], s["se"]), (776, 77, 79.3, 81.6, -2.3, 1.6))

    def test_a1_attribution(self):
        got = {r["cat"]: (r["tlegs"], r["miss"], r["priced"], r["miss_priced"], r["exp_miss_priced"], r["excess"])
               for r in m.attribution(self.legs, self.qbr)}
        self.assertEqual(got, {
            "1_in_game": (246, 76, 165, 38, 29.6, 8.4),
            "2_unknown_time": (46, 15, 19, 8, 2.2, 5.8),
            "3_pass_yes_qb_bust": (60, 41, 44, 31, 6.7, 24.3),
            "4_pass_yes_hiblitz": (201, 57, 134, 33, 23.0, 10.0),
            "5_pass_yes_other": (426, 73, 267, 43, 45.2, -2.2),
            "6_rush_yes": (148, 47, 74, 22, 15.7, 6.3),
            "7_td_yes": (157, 80, 52, 25, 22.1, 2.9),
            "8_no_ceiling": (732, 118, 649, 108, 95.9, 12.1),
            "9_game_line": (395, 133, 97, 17, 24.4, -7.4),
        })

    def test_t2_rescue(self):
        exp = {"HIB": (90, 297, 107, 185, 59, 0), "HIBBAD": (33, 59, 27, 32, 16, 0),
               "S1": (26, 30, 7, 23, 7, 0), "INGAME": (35, 246, 76, 170, 25, 2),
               "QBCAP3": (21, 70, 14, 54, 11, 0), "LOBNOC": (55, 268, 54, 214, 24, 3)}
        for f, e in exp.items():
            r = m.rescue(self.tickets, f)
            self.assertEqual((r["tickets_with_flag"], r["flagged_ticketlegs"], r["flagged_miss"], r["flagged_hit"],
                              r["lost_tickets_where_flag_missed"], r["rescued"]), e, f)

    def test_p1_permutation(self):
        res = {r["flag"]: r for r in m.permutation_test(m.pass_clusters(self.legs))}
        self.assertEqual((res["hib"]["clusters"], res["hib"]["of"]), (21, 61))
        self.assertEqual((res["hib"]["obs_excess"], res["hib"]["perm_mean"]), (12.9, 5.2))
        self.assertAlmostEqual(res["hib"]["p_one_sided"], 0.0445)
        self.assertAlmostEqual(res["hip"]["p_one_sided"], 0.6715)
        self.assertAlmostEqual(res["pff"]["p_one_sided"], 0.08575)
        self.assertAlmostEqual(res["bad"]["p_one_sided"], 0.1625)

    def test_s1_shadow_contract(self):
        rows = m.build_shadow(self.legs, self.tickets, self.qbr)
        c = m.contract_check(rows)
        self.assertEqual(c["rows"], 2422)
        self.assertEqual(c["promoted_false"], 2422)
        self.assertEqual(c["flags"], {"HI_BLITZ": 297, "HI_BLITZ_BAD_RESPONSE": 59, "HI_PRESSURE": 277,
                                      "IN_GAME": 246, "PFF_HI_BLITZ": 356, "QB_CLUSTER_OVER_CAP3": 70,
                                      "S1_RB_TOP_BLITZ": 30})
        self.assertEqual(sum(1 for r in rows if r["features"]["pff_asof_ok"]), 182)
        self.assertEqual(sum(1 for r in rows if r["postmortem"]["qb_bust"] is True), 235)
        self.assertEqual(max(r["reuse"]["tickets_carrying_this_leg"] for r in rows), 12)

    @unittest.skipUnless(os.path.exists(p("shadow_cla410_postmortem.jsonl")), "jq shadow file not present")
    def test_s1_matches_jq_file(self):
        rows = m.build_shadow(self.legs, self.tickets, self.qbr)
        jq_rows = m.read_jsonl(p("shadow_cla410_postmortem.jsonl"))
        self.assertEqual(len(rows), len(jq_rows))
        for a, b in zip(rows, jq_rows):
            self.assertEqual(a, b)


if __name__ == "__main__":
    unittest.main()
