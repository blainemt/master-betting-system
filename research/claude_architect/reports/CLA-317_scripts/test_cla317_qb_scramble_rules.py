"""Tests for cla317_qb_scramble_rules.py.

NOT EXECUTED in the research runner (python3 was refused there). The expected
files in tests/ were produced by the jq programs s20_w16_tagger.jq and
ticket_checks.jq; these cases assert the Python port reproduces them.

Run from anywhere:
  python3 -m unittest research/claude_architect/reports/CLA-317_scripts/test_cla317_qb_scramble_rules.py
"""
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import cla317_qb_scramble_rules as m  # noqa: E402

ALL_FLAGS = [
    "S1_NO_PROT_MARKET", "V4_RIGHT_TAIL_LADDER_ONLY", "S4_NO_CEILING_STANDING_ORDER",
    "V3A_CEILING_UNDER_50", "V3B_CEILING_VS_MAN_HEAVY", "V3C_CEILING_TOP10_UNDER_60",
    "Q_NO_TIGHT_QUOTE", "I2_BELOW_FLOOR", "I3_STARTER_UNVERIFIED", "Q_STALE",
]
REAL_TICKETS = ["MM4QD2JQL", "4TEI6JE5J", "STEJPPM3N", "N5BBAM5LS", "MZNGRATHN", "E2I2NMAUR"]


def _p(*parts):
    return os.path.join(HERE, *parts)


class TagRowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mctx = json.load(open(_p("mctx.json")))
        cls.cuts = json.load(open(_p("sctx.json")))["cuts"]["2026"]
        cls.rows = m.load_jsonl(_p("tests", "fixture_rows.jsonl"))
        cls.expected = m.load_jsonl(_p("tests", "expected_rows.jsonl"))
        cls.got = [m.tag_row(r, cls.mctx, cls.cuts) for r in cls.rows]

    def test_row_count(self):
        self.assertEqual(len(self.rows), 16)
        self.assertEqual(len(self.expected), 16)

    def test_rows_equal_jq_output(self):
        for g, e in zip(self.got, self.expected):
            self.assertEqual(g, e, "%s %s %s" % (e["player_name"], e["rung"], e["side"]))

    def test_every_flag_is_exercised(self):
        seen = {f for r in self.got for f in r["rule_flags"]}
        for f in ALL_FLAGS:
            self.assertIn(f, seen)

    def test_four_rows_pass(self):
        passing = [(r["player_name"], r["rung"], r["side"]) for r in self.got if r["would_pass_rules"]]
        self.assertEqual(sorted(passing), sorted([
            ("Baker Mayfield", 60, "no"), ("Malik Willis", 80, "no"),
            ("Patrick Mahomes", 50, "no"), ("Baker Mayfield", 10, "yes")]))

    def test_synthetic_protected_yes_has_no_flags(self):
        syn = [g for r, g in zip(self.rows, self.got) if r.get("synthetic")]
        self.assertEqual(len(syn), 1)
        self.assertEqual(syn[0]["rule_flags"], [])
        self.assertFalse(syn[0]["needs_blaine"])

    def test_rung_boundaries(self):
        by = {(r["player_name"], r["rung"], r["side"]): r for r in self.got}
        self.assertNotIn("V3A_CEILING_UNDER_50", by[("Patrick Mahomes", 50, "no")]["rule_flags"])
        self.assertIn("V3C_CEILING_TOP10_UNDER_60", by[("Shedeur Sanders", 50, "no")]["rule_flags"])
        self.assertNotIn("V3C_CEILING_TOP10_UNDER_60", by[("Malik Willis", 80, "no")]["rule_flags"])
        self.assertIn("V4_RIGHT_TAIL_LADDER_ONLY", by[("Baker Mayfield", 40, "yes")]["rule_flags"])

    def test_shadow_constants(self):
        for r in self.got:
            self.assertEqual(r["p_shift"], 0)
            self.assertEqual(r["stake_delta_usd"], 0)
            self.assertEqual(r["action"], "NONE")
            self.assertFalse(r["promoted"])
            self.assertEqual(r["needs_blaine"], r["side"] == "no")

    def test_unknown_man_label_does_not_flag_v3b(self):
        row = dict(self.rows[1], opponent="ZZZ")
        out = m.tag_row(row, self.mctx, self.cuts)
        self.assertEqual(out["opp_man_tercile"], "unknown")
        self.assertNotIn("V3B_CEILING_VS_MAN_HEAVY", out["rule_flags"])

    def test_man_tercile_cuts(self):
        self.assertEqual(m.man_tercile(0.43), "manH")
        self.assertEqual(m.man_tercile(-0.43), "manL")
        self.assertEqual(m.man_tercile(0.0), "manM")
        self.assertEqual(m.man_tercile(None), "unknown")


class TicketCheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.legs = m.load_jsonl(_p("tests", "fixture_tickets.jsonl"))
        cls.expected = m.load_jsonl(_p("tests", "expected_tickets.jsonl"))
        cls.got = m.ticket_checks(cls.legs)
        cls.by = {t["combo"]: t for t in cls.got}

    def _flags(self, combo):
        return [c["rule"] for c in self.by[combo]["checks"] if c["status"] == "FLAG"]

    def test_tickets_equal_jq_output(self):
        self.assertEqual(len(self.got), 8)
        for g, e in zip(self.got, self.expected):
            self.assertEqual(g, e, e["combo"])

    def test_six_real_tickets_hold_a_qb_rush_leg(self):
        for c in REAL_TICKETS:
            self.assertGreater(self.by[c]["n_qb_rush"], 0)
            self.assertTrue(self.by[c]["would_change"])

    def test_replay_counts(self):
        counts = {}
        for c in REAL_TICKETS:
            for f in self._flags(c):
                counts[f] = counts.get(f, 0) + 1
        self.assertEqual(counts, {"V3A_CEILING_UNDER_50": 5, "E3_ONE_NO_CEILING_PER_TICKET": 2,
                                  "S1_PROT_YES": 1, "V5_RUSH_FLOOR_WITH_OWN_RECEIVER": 1,
                                  "V7_IN_GAME": 1})

    def test_in_game_is_one_ticket_only(self):
        self.assertEqual(self._flags("4TEI6JE5J"),
                         ["V3A_CEILING_UNDER_50", "V7_IN_GAME", "E3_ONE_NO_CEILING_PER_TICKET"])
        self.assertEqual(self._flags("MM4QD2JQL"), ["V3A_CEILING_UNDER_50"])

    def test_winners_trip_only_the_ceiling_rule(self):
        for c in ("MZNGRATHN", "E2I2NMAUR"):
            self.assertTrue(self.by[c]["won"])
            self.assertEqual(self._flags(c), ["V3A_CEILING_UNDER_50"])

    def test_synthetic_band(self):
        self.assertEqual(self._flags("V2BAND"), ["V2_BAND", "E1_ONE_RUSH_LEG_PER_QB"])

    def test_synthetic_receiver_and_no_over(self):
        self.assertEqual(self._flags("V5V6"),
                         ["V5_RUSH_FLOOR_WITH_OWN_RECEIVER", "V6_RUSH_FLOOR_WITH_NO_OVER"])
        v5 = [c for c in self.by["V5V6"]["checks"] if c["rule"] == "V5_RUSH_FLOOR_WITH_OWN_RECEIVER"][0]
        self.assertEqual(len(v5["detail"]), 1)  # the opposing-team receiver is not paired
        self.assertIn("BALZFLOWERS4", v5["detail"][0][1])

    def test_team_side_helper(self):
        self.assertEqual(m._side("NEKC", "KCPMAHOMES"), "B")
        self.assertEqual(m._side("NEKC", "NETDEVITO"), "A")
        self.assertEqual(m._side("BUFDEN", "BUFJALLEN"), "A")
        self.assertEqual(m._side("LARSEA", "SEASDARNOLD"), "B")
        self.assertIsNone(m._side("", "KCPMAHOMES"))


class WaveJointReplacementTests(unittest.TestCase):
    def test_wave_cluster_on_three_rungs_is_flagged(self):
        tix = [{"ticket_id": "t%d" % r, "rung": r, "stake_usd": 2.50,
                "clusters": {"G|BAL": 2} if r != 1000 else {}, "n_qb_rush_no": 0}
               for r in (100, 250, 500, 1000)]
        out = m.wave_checks(tix)
        self.assertEqual(out["clusters"][0]["n_rungs"], 3)
        self.assertEqual(out["clusters"][0]["share_stake"], 0.75)
        self.assertEqual(out["status"], "FLAG")

    def test_wave_cluster_on_two_rungs_passes(self):
        tix = [{"ticket_id": "t%d" % r, "rung": r, "stake_usd": 2.50,
                "clusters": {"G|BAL": 2} if r in (100, 250) else {}, "n_qb_rush_no": 0}
               for r in (100, 250, 500, 1000)]
        out = m.wave_checks(tix)
        self.assertEqual(out["clusters"][0]["share_stake"], 0.5)
        self.assertEqual(out["status"], "PASS")

    def test_wave_two_no_ceiling_tickets_flagged(self):
        tix = [{"ticket_id": "a", "rung": 100, "stake_usd": 2.50, "clusters": {}, "n_qb_rush_no": 1},
               {"ticket_id": "b", "rung": 250, "stake_usd": 2.50, "clusters": {}, "n_qb_rush_no": 1}]
        out = m.wave_checks(tix)
        self.assertEqual(out["no_ceiling_status"], "FLAG")
        self.assertEqual(out["no_ceiling_tickets"], ["a", "b"])

    def _legs(self):
        qb_rush = {"game_id": "G", "team": "BAL", "player_key": "qb", "stat_group": "qb_rushing",
                   "side": "yes", "p_leg": 0.828, "leg_family": "floor", "is_prot": True}
        qb_pass = dict(qb_rush, stat_group="qb_passing", p_leg=0.92)
        recv = dict(qb_rush, player_key="wr1", stat_group="receiving", p_leg=0.887)
        no_over = {"game_id": "G", "team": None, "player_key": None, "stat_group": "game_total",
                   "side": "no", "p_leg": 0.90, "leg_family": "tail_total"}
        return qb_rush, qb_pass, recv, no_over

    def test_pair_r_constants(self):
        qb_rush, qb_pass, recv, no_over = self._legs()
        self.assertEqual(m.pair_r(qb_rush, recv), -0.111)
        self.assertEqual(m.pair_r(recv, qb_rush), -0.111)
        self.assertEqual(m.pair_r(qb_rush, qb_pass), 0.0)
        self.assertEqual(m.pair_r(qb_pass, recv), 0.102)
        self.assertEqual(m.pair_r(qb_rush, no_over), -0.078)
        self.assertEqual(m.pair_r(recv, dict(no_over, game_id="OTHER")), 0.0)
        self.assertEqual(m.pair_r(qb_rush, dict(recv, game_id="OTHER")), 0.0)

    def test_joint_first_order(self):
        qb_rush, _, recv, _ = self._legs()
        prod, adj = m.joint([qb_rush, recv])
        self.assertAlmostEqual(prod, 0.828 * 0.887, places=12)
        want = prod + m.R_QBRUSH_OWN_RECV * m._sd(0.828) * m._sd(0.887)
        self.assertAlmostEqual(adj, want, places=12)
        self.assertLess(adj, prod)
        self.assertAlmostEqual(prod - adj, 0.0133, places=3)

    def test_pick_replacement_rules(self):
        qb_rush, _, recv, _ = self._legs()
        ticket = [qb_rush]
        pool = [
            dict(recv, player_key="wr1", p_leg=0.99),                       # same cluster as ticket
            dict(recv, player_key="wr9", game_id="H", team="KC", p_leg=0.85),   # below dropped p
            dict(recv, player_key="wr8", game_id="H", team="KC", p_leg=0.93, is_prot=False),  # unprotected
            dict(recv, player_key="wr7", game_id="H", team="KC", p_leg=0.91),
            dict(recv, player_key="wr6", game_id="J", team="SF", p_leg=0.94),
            dict(recv, player_key="wr5", game_id="J", team="SF", p_leg=0.97, leg_family="ceiling"),
        ]
        pick = m.pick_replacement(recv, pool, ticket)
        self.assertEqual(pick["player_key"], "wr6")
        self.assertIsNone(m.pick_replacement(dict(recv, p_leg=0.99), pool, ticket))

    def test_pick_replacement_never_same_player(self):
        _, _, recv, _ = self._legs()
        pool = [dict(recv, game_id="H", team="KC", p_leg=0.95)]  # same player_key wr1
        self.assertIsNone(m.pick_replacement(recv, pool, []))


if __name__ == "__main__":
    unittest.main()
