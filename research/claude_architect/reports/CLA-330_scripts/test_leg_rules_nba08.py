"""Tests for leg_rules_nba08.py (CLA-330).

NEVER EXECUTED: Python is refused in the runner that wrote this file. The
expected files under tests/ were produced by the jq stages
(stage_a_leg_rules.jq, stage_b_audit.jq) run inline on the fixtures.

Run from this folder:  python3 -m unittest test_leg_rules_nba08 -v
"""
import json
import os
import unittest

import leg_rules_nba08 as m

HERE = os.path.dirname(os.path.abspath(__file__))
T = os.path.join(HERE, "tests")
SLATE = "2026-12-27"

STAR_YES = "KXNBAPTSPROT-26DEC27AAABBB-AAAASTAR1-15|yes"
FIN_30 = "KXNBAPTSPROT-26DEC27AAABBB-AAAAFINISHER22-30|yes"
FIN_AST = "KXNBAASTPROT-26DEC27AAABBB-AAAAFINISHER22-2|yes"
OLD_YES = "KXNBAPTSPROT-26DEC27AAABBB-AAAAOLD7-10|yes"
BEN_NO = "KXNBAPTSPROT-26DEC27AAABBB-BBBBCREATOR3-35|no"
WING_3 = "KXNBA3PT-26DEC27AAABBB-BBBBWING12-1|yes"
SEC_AST = "KXNBAASTPROT-26DEC27CCCDDD-CCCCSECOND4-4|yes"
SEC_NO = "KXNBAPTSPROT-26DEC27CCCDDD-CCCCSECOND4-25|no"
BIG_NO = "KXNBAPTSPROT-26DEC27CCCDDD-CCCCBIG50-20|no"
BIG_REB = "KXNBAREBPROT-26DEC27CCCDDD-CCCCBIG50-6|yes"
JOE_3 = "KXNBA3PTPROT-26DEC27CCCDDD-CCCIJOESF-1|yes"
LEAD_YES = "KXNBAPTSPROT-26DEC27CCCDDD-DDDDLEAD0-10|yes"
ROOK_YES = "KXNBAPTSPROT-26DEC27CCCDDD-DDDDROOK15-5|yes"
SILVA_REB = "KXNBAREBPROT-26DEC27CCCDDD-DDDTDASILVA5-4|yes"
SOLO_YES = "KXNBAPTSPROT-26DEC27EEEFFF-EEEESOLO8-15|yes"
CHEAP_REB = "KXNBAREBPROT-26DEC27EEEFFF-FFFFCHEAP6-12|yes"
GHOST_YES = "KXNBAPTSPROT-26DEC27EEEFFF-FFFZGHOST9-10|yes"
QUEST_REB = "KXNBAREBPROT-26DEC27EEEFFF-FFFFQUEST2-4|yes"
TWIN_STL = "KXNBASTLPROT-26DEC27EEEFFF-FFFJTWIN0-2|no"


def load_json(name):
    with open(os.path.join(T, name), "r", encoding="utf-8") as fh:
        return json.load(fh)


def load_jsonl(name):
    return m.read_jsonl(os.path.join(T, name))


def same(a, b, tol=1e-9):
    """Structural equality with numeric tolerance (10.0 equals 10)."""
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) <= tol
    if isinstance(a, dict) and isinstance(b, dict):
        return list(a.keys()) == list(b.keys()) and all(same(a[k], b[k], tol) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(same(x, y, tol) for x, y in zip(a, b))
    return a == b


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scoreboard = load_json("fixture_scoreboard.json")
        cls.feed = load_jsonl("fixture_feed.jsonl")
        cls.legs = load_jsonl("fixture_legs.jsonl")
        cls.rows = m.run_stage_a(cls.scoreboard, cls.feed, cls.legs, SLATE)
        cls.by = {r["ticker"] + "|" + r["side"]: r for r in cls.rows}
        cls.audit = m.run_stage_b(cls.rows, cls.legs, SLATE)

    def flags(self, key):
        return self.by[key]["flags"]


class TestParityWithJq(Base):
    def test_stage_a_equals_jq_output(self):
        exp = load_jsonl("expected_stage_a.jsonl")
        self.assertEqual(len(self.rows), len(exp))
        for got, want in zip(self.rows, exp):
            self.assertTrue(same(got, want), "row differs: %s" % want["ticker"])

    def test_stage_b_equals_jq_output(self):
        self.assertTrue(same(self.audit, load_json("expected_stage_b.json")))

    def test_row_order_is_ticker_side(self):
        keys = [r["ticker"] + "|" + r["side"] for r in self.rows]
        self.assertEqual(keys, sorted(keys))
        self.assertEqual(len(keys), 19)


class TestFlags(Base):
    def test_i1_prot_required(self):
        self.assertIn("I1_PROT_REQUIRED", self.flags(WING_3))
        self.assertNotIn("I1_PROT_REQUIRED", self.flags(JOE_3))
        self.assertNotIn("I1_PROT_REQUIRED", self.flags(BEN_NO))

    def test_no_feed_row(self):
        self.assertEqual(self.flags(GHOST_YES), ["NO_FEED_ROW", "I4_MID_BELOW_REQUESTED_FLOOR"])
        self.assertIsNone(self.by[GHOST_YES]["team"])
        self.assertEqual(self.by[GHOST_YES]["injury_status"], "Not listed")

    def test_no_feature(self):
        self.assertIn("NO_FEATURE", self.flags(ROOK_YES))
        self.assertIsNone(self.by[ROOK_YES]["star_creator"])
        self.assertIsNone(self.by[ROOK_YES]["scpg"])

    def test_i2_listed_out(self):
        self.assertIn("I2_PLAYER_LISTED_OUT", self.flags(OLD_YES))

    def test_i2_listed_dtd_and_questionable(self):
        self.assertIn("I2_PLAYER_LISTED_DTD", self.flags(WING_3))
        self.assertEqual(self.flags(QUEST_REB), ["I2_PLAYER_LISTED_DTD"])

    def test_i3_wide_quote(self):
        self.assertEqual(self.flags(LEAD_YES), ["I3_WIDE_OR_ONE_SIDED_QUOTE"])

    def test_i3_null_bid(self):
        self.assertEqual(self.flags(SOLO_YES), ["I3_WIDE_OR_ONE_SIDED_QUOTE"])
        self.assertIsNone(self.by[SOLO_YES]["mid"])
        self.assertIsNone(self.by[SOLO_YES]["p_leg"])

    def test_i3_bid_under_30c(self):
        self.assertIn("I3_WIDE_OR_ONE_SIDED_QUOTE", self.flags(CHEAP_REB))

    def test_i4_on_a_90_ticket(self):
        self.assertIn("I4_MID_BELOW_REQUESTED_FLOOR", self.flags(SEC_AST))
        self.assertEqual(self.by[SEC_AST]["requested_floor"], 0.90)

    def test_i4_on_an_85_ticket(self):
        self.assertIn("I4_MID_BELOW_REQUESTED_FLOOR", self.flags(ROOK_YES))
        self.assertEqual(self.by[ROOK_YES]["requested_floor"], 0.85)

    def test_i4_not_fired_at_the_floor(self):
        self.assertEqual(self.by[JOE_3]["mid"], 0.85)
        self.assertNotIn("I4_MID_BELOW_REQUESTED_FLOOR", self.flags(JOE_3))
        self.assertEqual(self.by[BEN_NO]["mid"], 0.9)
        self.assertNotIn("I4_MID_BELOW_REQUESTED_FLOOR", self.flags(BEN_NO))

    def test_s1_yes_on_big_underdog(self):
        self.assertEqual(self.flags(STAR_YES), ["S1_STAR_CREATOR_AGAINST_SCRIPT"])
        self.assertEqual(self.by[STAR_YES]["sb"], "dog8")

    def test_s1_no_on_big_favourite(self):
        self.assertIn("S1_STAR_CREATOR_AGAINST_SCRIPT", self.flags(BEN_NO))
        self.assertEqual(self.by[BEN_NO]["sb"], "fav8")

    def test_s1_needs_a_big_spread(self):
        self.assertTrue(self.by[LEAD_YES]["star_creator"])
        self.assertNotIn("S1_STAR_CREATOR_AGAINST_SCRIPT", self.flags(LEAD_YES))
        self.assertNotIn("S1_STAR_CREATOR_AGAINST_SCRIPT", self.flags(SOLO_YES))

    def test_s2_creator_out_teammate_assists(self):
        self.assertIn("S2_CREATOR_OUT_TEAMMATE_AST_YES", self.flags(SEC_AST))
        self.assertNotIn("S2_CREATOR_OUT_TEAMMATE_AST_YES", self.flags(FIN_AST))

    def test_s3_creator_out_teammate_points_no(self):
        self.assertIn("S3_CREATOR_OUT_TEAMMATE_PTS_NO", self.flags(SEC_NO))
        self.assertNotIn("S3_CREATOR_OUT_TEAMMATE_PTS_NO", self.flags(BIG_NO))

    def test_s4_low_creation_30_plus_yes(self):
        self.assertIn("S4_LOW_CREATION_30PLUS_YES", self.flags(FIN_30))

    def test_s5_points_no_35_plus_high_creation(self):
        self.assertIn("S5_PTS_NO_35PLUS_HIGH_CREATION_WATCH", self.flags(BEN_NO))
        self.assertNotIn("S5_PTS_NO_35PLUS_HIGH_CREATION_WATCH", self.flags(SEC_NO))

    def test_v2_player_no_ceiling(self):
        for k in (BEN_NO, SEC_NO, BIG_NO):
            self.assertIn("V2_PLAYER_NO_CEILING", self.flags(k))
        self.assertNotIn("V2_PLAYER_NO_CEILING", self.flags(TWIN_STL))

    def test_a1_model_above_mid_creator_out(self):
        self.assertIn("A1_MODEL_ABOVE_MID_CREATOR_OUT", self.flags(SEC_NO))
        self.assertEqual(self.flags(BIG_REB), ["A1_MODEL_ABOVE_MID_CREATOR_OUT"])
        self.assertNotIn("A1_MODEL_ABOVE_MID_CREATOR_OUT", self.flags(JOE_3))

    def test_flag_order(self):
        self.assertEqual(self.flags(SEC_NO), [
            "I4_MID_BELOW_REQUESTED_FLOOR", "S3_CREATOR_OUT_TEAMMATE_PTS_NO",
            "V2_PLAYER_NO_CEILING", "A1_MODEL_ABOVE_MID_CREATOR_OUT"])
        self.assertEqual(self.flags(BEN_NO), [
            "S1_STAR_CREATOR_AGAINST_SCRIPT", "S5_PTS_NO_35PLUS_HIGH_CREATION_WATCH",
            "V2_PLAYER_NO_CEILING"])


class TestContext(Base):
    def test_position_suffix_retry(self):
        r = self.by[JOE_3]
        self.assertEqual(r["team"], "CCC")
        self.assertEqual(r["tier"], "mid")
        self.assertTrue(r["creator_out"])

    def test_second_spelling_token(self):
        self.assertEqual(self.by[SILVA_REB]["team"], "DDD")
        self.assertEqual(self.flags(SILVA_REB), [])

    def test_team_without_a_spread(self):
        r = self.by[SOLO_YES]
        self.assertIsNone(r["team_spread"])
        self.assertEqual(r["sb"], "na")

    def test_spread_signs(self):
        sp = m.parse_spreads(self.scoreboard)
        self.assertEqual(sp, {"BBB": -9.5, "AAA": 9.5, "CCC": -3.5, "DDD": 3.5})

    def test_non_numeric_spread_line_is_skipped(self):
        sb = {"events": [
            {"competitions": [{"odds": [{"details": "AAA -4.5"}], "competitors": [
                {"team": {"abbreviation": "AAA"}}, {"team": {"abbreviation": "BBB"}}]}]},
            {"competitions": [{"odds": [{"details": "Pick Em"}], "competitors": [
                {"team": {"abbreviation": "CCC"}}, {"team": {"abbreviation": "DDD"}}]}]},
            {"competitions": [{"odds": [{"details": "EVEN"}], "competitors": [
                {"team": {"abbreviation": "EEE"}}, {"team": {"abbreviation": "FFF"}}]}]}]}
        # The jq stage would lose the AAA/BBB line here; the port keeps it.
        self.assertEqual(m.parse_spreads(sb), {"AAA": -4.5, "BBB": 4.5})

    def test_primary_creator_recency_cut(self):
        self.assertEqual(m.recency_cut(SLATE), "2026-12-11")
        r = self.by[FIN_AST]
        self.assertEqual(r["pc_name"], "Abe Star")
        self.assertFalse(r["creator_out"])
        self.assertFalse(self.by[OLD_YES]["is_pc"])
        self.assertTrue(self.by[STAR_YES]["is_pc"])

    def test_creator_out_teams(self):
        out = sorted(set(r["team"] for r in self.rows if r["creator_out"]))
        self.assertEqual(out, ["CCC"])
        self.assertEqual(self.by[SEC_AST]["pc_name"], "Cy Maker")
        self.assertEqual(self.by[SEC_AST]["pc_injury"], "Out")

    def test_token_collision_last_feed_row_wins(self):
        # Known limit: two FFF players share the token FFFJTWIN, so the leg on
        # Jalen Twin resolves to Jaylin Twin (no features).
        r = self.by[TWIN_STL]
        self.assertEqual(r["feed_status"], "LOW_ATTEMPTS")
        self.assertIn("NO_FEATURE", r["flags"])
        self.assertFalse(r["is_pc"])
        self.assertEqual(r["pc_name"], "Jalen Twin")

    def test_leg_on_two_tickets(self):
        r = self.by[STAR_YES]
        self.assertEqual(r["n_tickets"], 2)
        self.assertEqual(r["stake_riding"], 6)
        self.assertEqual(r["requested_floor"], 0.90)

    def test_requested_floor_rule(self):
        self.assertEqual(m.requested_floor(["D27_PROT_A_100X"]), 0.85)
        self.assertEqual(m.requested_floor(["D27_PROT_A_100X", "D27_PROT_C90_50X"]), 0.90)
        self.assertEqual(m.requested_floor(["D27_NBA_NO90_1000X"]), 0.90)
        # Known limit: any "90" in a tag counts, including a multiplier.
        self.assertEqual(m.requested_floor(["D27_PROT_A_900X"]), 0.90)

    def test_rounding_and_buckets(self):
        self.assertEqual(m.jq_round(0.5), 1.0)
        self.assertEqual(m.jq_round(2.5), 3.0)
        self.assertEqual(m.jq_round(-2.5), -3.0)
        self.assertEqual(m.jq_round(7.5), 8.0)
        self.assertEqual(self.by[BIG_NO]["scpg"], 0.8)
        self.assertEqual([m.spread_bucket(x) for x in (None, -8, -7.5, 0, 7.5, 8)],
                         ["na", "fav8", "close", "close", "close", "dog8"])

    def test_shadow_invariants(self):
        for r in self.rows:
            self.assertEqual(r["schema"], "cla330.rules.v1")
            self.assertEqual(r["mode"], "shadow")
            self.assertEqual(r["p_shift"], 0)
            self.assertEqual(r["stake_delta_usd"], 0)
            self.assertEqual(r["action"], "NONE")
            self.assertEqual(r["p_leg"], r["mid"])


class TestAudit(Base):
    def test_totals(self):
        a = self.audit
        self.assertEqual(a["schema"], "cla330.audit.v1")
        self.assertEqual(a["tickets"], 3)
        self.assertEqual(a["slate_stake"], 9)
        self.assertEqual(a["nba_prop_slots"], 20)
        self.assertEqual(a["unique_legs"], 19)

    def test_tier_groups_put_null_first(self):
        self.assertEqual([g["tier"] for g in self.audit["slot_share_by_tier"]],
                         [None, "high", "low", "mid"])
        self.assertEqual([g["slots"] for g in self.audit["slot_share_by_tier"]], [3, 6, 5, 6])

    def test_player_exposure(self):
        top = self.audit["players"][0]
        self.assertEqual(top["player"], "Cal Second")
        self.assertEqual(top["stake"], 6.5)
        self.assertEqual(top["share"], 72.2)
        star = [p for p in self.audit["players"] if p["player"] == "Abe Star"][0]
        self.assertEqual((star["legs"], star["tickets"], star["stake"]), (1, 2, 6))

    def test_per_ticket_counts(self):
        pt = {t["tag"]: t for t in self.audit["per_ticket"]}
        a = pt["T27_PROT_A_100X"]
        self.assertEqual((a["props"], a["star_legs"], a["s1"], a["i4"]), (9, 3, 2, 3))
        self.assertEqual((a["max_legs_one_player"], a["same_team_max"]), (2, 4))
        n = pt["T27_NBA_NO90_500X"]
        self.assertEqual((n["s1"], n["s5"], n["creator_out_legs"]), (1, 1, 2))
        self.assertEqual(pt["T27_PROT_C90_250X"]["s2"], 1)


if __name__ == "__main__":
    unittest.main()
