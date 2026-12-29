#!/usr/bin/env python3
"""Unit tests for cla313_leg_rules.py.

NOT EXECUTED. python3 was refused in the runner that wrote this file
(2026-12-27). The expected values in the parity tests are the outputs of the
jq program b2_d27_shadow_tagger.jq, which did run (and was re-run on the slim
fixtures with a byte-identical result).

Run from anywhere:
  python3 -m unittest /workspace/master-betting/research/claude_architect/reports/CLA-313_scripts/test_cla313_leg_rules.py

The fixtures hold pre-bet fields only (ticket, stake, leg sport / series /
ticker / side / game_key / side_ask / model_p). No result field is read.
"""
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cla313_leg_rules as m  # noqa: E402

FIX = os.path.join(HERE, "fixtures")
SLATE = "2026-12-27"


def load_jsonl(path):
    with open(path, "r", encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


DIR_ROWS = [
    {"kalshi_teams": "JACDAL", "team": "JAX", "status": "OK_TWIN_ONLY",
     "flags": ["TWIN_SHORT_MISS_PROFILE_DEEP"], "expected_qb_name": "QB One",
     "starter_changed": True, "window_attempts": 321},
    {"kalshi_teams": "JACDAL", "team": "DAL", "status": "OK_TWIN_ONLY",
     "flags": ["TWIN_LONG_MISS_PROFILE_DEEP"], "expected_qb_name": "QB Two",
     "starter_changed": False, "window_attempts": 347},
    {"kalshi_teams": "TENLV", "team": "TEN", "status": "OK_TWIN_ONLY",
     "flags": [], "expected_qb_name": "QB Three",
     "starter_changed": False, "window_attempts": 335},
    {"kalshi_teams": "TENLV", "team": "LV", "status": "NO_HISTORY",
     "flags": [], "expected_qb_name": "QB Four",
     "starter_changed": False, "window_attempts": 138},
]
INDEX = m.build_direction_index(DIR_ROWS)

JAC_REC = "KXNFLRECPROT-26DEC27JACDAL-JACAAA1-2"
DAL_REC = "KXNFLRECPROT-26DEC27JACDAL-DALBBB2-2"
TEN_REC = "KXNFLRECPROT-26DEC27TENLV-TENCCC3-2"
LV_QB = "KXNFLPASSYDSPROT-26DEC27TENLV-LVDDD4-150"
LV_REC = "KXNFLRECPROT-26DEC27TENLV-LVEEE5-2"
JAC_QB = "KXNFLPASSYDSPROT-26DEC27JACDAL-JACQQQ9-175"
NO_OVER_JACDAL = "KXNFLTOTAL-26DEC27JACDAL-75"


def leg(ticker, side="yes", ask=0.97, model_p=0.95, **extra):
    parts = ticker.split("-")
    row = {"sport": "NFL", "series": parts[0], "ticker": ticker, "side": side,
           "game_key": parts[1], "side_ask": ask, "model_p": model_p}
    row.update(extra)
    return row


def tags_of(ticker, **kw):
    return m.tag_leg(leg(ticker, **kw), "T", INDEX, SLATE)["tags"]


def ticket(name, legs, stake=1.0):
    return {"ticket": name, "stake": stake, "legs": legs}


class TeamParse(unittest.TestCase):
    def test_two_letter_team_in_four_letter_game(self):
        self.assertEqual(m.parse_team("KXNFLRECYDSPROT-26DEC27SFKC-SFKALLEN10-15"), "SF")

    def test_three_letter_team_at_end(self):
        self.assertEqual(m.parse_team("KXNFLPASSCOMP-26DEC14PITJAC-JACTLAWRENCE16-15"), "JAC")

    def test_two_letter_team_at_end_of_five_letter_game(self):
        self.assertEqual(m.parse_team("KXNFLRECYDSPROT-26DEC27TENLV-LVTTUCKER1-10"), "LV")

    def test_three_letter_team_at_start_of_five_letter_game(self):
        self.assertEqual(m.parse_team("KXNFLPASSYDSPROT-26DEC27TENLV-TENCWARD1-150"), "TEN")

    def test_total_ticker_has_no_team(self):
        self.assertIsNone(m.parse_team("KXNFLTOTAL-26DEC27JACDAL-75"))
        self.assertIsNone(m.parse_team("KXNFLTOTAL-26DEC27JACDAL-7"))
        self.assertIsNone(m.parse_team("KXNFLTOTAL-26DEC27JACDAL"))

    def test_spread_ticker_gives_the_named_team(self):
        self.assertEqual(m.parse_team("KXNFLSPREAD-26DEC27JACDAL-DAL11"), "DAL")

    def test_known_weakness_two_letter_team_listed_first(self):
        # Documented defect of the jq parse, kept for parity: the game string
        # LVTEN starts with "LVT", so a Las Vegas player whose first initial
        # is T is read as team "LVT".
        t = "KXNFLRECYDSPROT-26DEC27LVTEN-LVTTUCKER1-10"
        self.assertEqual(m.parse_team(t), "LVT")
        idx = {"LVTEN|LV": {}, "LVTEN|TEN": {}}
        self.assertEqual(m.parse_team_from_rows(t, idx), "LV")
        self.assertIsNone(m.parse_team_from_rows(t, {}))

    def test_kalshi_team_map(self):
        self.assertEqual(m.kalshi_team("JAX"), "JAC")
        self.assertEqual(m.kalshi_team("LA"), "LAR")
        self.assertEqual(m.kalshi_team("KC"), "KC")


class Classes(unittest.TestCase):
    def test_class_map(self):
        self.assertEqual(m.classify("KXNFLPASSTDSPROT"), "pass_qb")
        self.assertEqual(m.classify("KXNFLPASSYDSPROT"), "pass_qb")
        self.assertEqual(m.classify("KXNFLRECYDSPROT"), "pass_rec")
        self.assertEqual(m.classify("KXNFLRECPROT"), "pass_rec")
        self.assertEqual(m.classify("KXNFLRSHYDSPROT"), "rush")
        self.assertEqual(m.classify("KXNFLTOTAL"), "game_total")
        self.assertEqual(m.classify("KXNFLSPREAD"), "game_spread")
        self.assertEqual(m.classify("KXNFLTEAMTOTAL"), "team_total")
        self.assertEqual(m.classify("KXNFLANYTD"), "other")

    def test_rush_plus_receiving_series_reads_as_receiving(self):
        # documented behaviour: the REC test comes before the RSH test
        self.assertEqual(m.classify("KXNFLRSHRECYDS"), "pass_rec")

    def test_series_fallback_follows_jq_alternative(self):
        row = m.tag_leg(leg(DAL_REC, series=None), "T", INDEX, SLATE)
        self.assertEqual(row["series"], "KXNFLRECPROT")
        row = m.tag_leg(leg(DAL_REC, series=""), "T", INDEX, SLATE)
        self.assertEqual(row["series"], "")       # jq // keeps an empty string
        self.assertEqual(row["cls"], "other")
        self.assertIsNone(row["tree"])


class LegTags(unittest.TestCase):
    def test_short_profile_and_listed_change(self):
        self.assertEqual(tags_of(JAC_REC), ["DIR_SHORT", "QB_LISTED_CHANGE"])

    def test_long_profile(self):
        self.assertEqual(tags_of(DAL_REC), ["DIR_LONG"])

    def test_no_flag(self):
        self.assertEqual(tags_of(TEN_REC), ["DIR_NONE"])

    def test_no_history_receiver_and_quarterback(self):
        self.assertEqual(tags_of(LV_REC), ["QB_NO_HISTORY"])
        self.assertEqual(tags_of(LV_QB), ["QB_NO_HISTORY", "QB_OWN_LEG_NO_HISTORY"])

    def test_no_direction_row(self):
        self.assertEqual(tags_of("KXNFLRECPROT-26DEC28NYGDET-DETFFF6-2"), ["DIR_NO_ROW"])

    def test_yes_prop_not_prot(self):
        self.assertEqual(tags_of("KXNFLRECYDS-26DEC27JACDAL-DALBBB2-40"),
                         ["DIR_LONG", "YES_PROP_NOT_PROT"])
        self.assertEqual(tags_of("KXNFLRSHYDS-26DEC27JACDAL-DALGGG7-40"),
                         ["YES_PROP_NOT_PROT"])
        self.assertEqual(tags_of("KXNFLRECYDS-26DEC27JACDAL-DALBBB2-90", side="no"),
                         ["DIR_LONG"])

    def test_prot_below_96c(self):
        self.assertEqual(tags_of(DAL_REC, ask=0.90), ["DIR_LONG", "PROT_BELOW_96C"])
        self.assertEqual(tags_of(DAL_REC, ask=0.96), ["DIR_LONG"])
        # jq compares null as less than any number, so a missing ask is tagged
        self.assertEqual(tags_of(DAL_REC, ask=None), ["DIR_LONG", "PROT_BELOW_96C"])
        self.assertEqual(tags_of("KXNFLRSHYDSPROT-26DEC27JACDAL-DALGGG7-40", ask=0.9),
                         ["PROT_BELOW_96C"])

    def test_model_p_tags(self):
        self.assertEqual(tags_of(DAL_REC, model_p=None), ["DIR_LONG", "MODEL_P_MISSING"])
        self.assertEqual(tags_of(DAL_REC, model_p=0.84), ["DIR_LONG", "MODEL_P_BELOW_85"])
        self.assertEqual(tags_of(DAL_REC, model_p=0.85), ["DIR_LONG"])
        self.assertEqual(tags_of(NO_OVER_JACDAL, side="no", ask=0.9, model_p=None), [])
        self.assertEqual(tags_of(NO_OVER_JACDAL, side="no", ask=0.9, model_p=0.5),
                         ["MODEL_P_BELOW_85"])

    def test_tag_order_when_several_apply(self):
        self.assertEqual(
            tags_of("KXNFLPASSYDS-26DEC27TENLV-LVDDD4-150", model_p=0.5),
            ["QB_NO_HISTORY", "QB_OWN_LEG_NO_HISTORY", "YES_PROP_NOT_PROT",
             "MODEL_P_BELOW_85"])

    def test_leg_row_fields(self):
        row = m.tag_leg(leg(JAC_REC, ask=0.91, model_p=0.9255), "TK", INDEX, SLATE)
        self.assertEqual(list(row.keys()), m.LEG_KEYS)
        self.assertEqual(row["team"], "JAC")
        self.assertEqual(row["tree"], "26DEC27JACDAL|JAC")
        self.assertEqual(row["unit"], "JACAAA1")
        self.assertEqual(row["qb"], "QB One")
        self.assertIs(row["starter_changed"], True)
        self.assertEqual(row["window_attempts"], 321)
        self.assertIs(row["is_prot"], True)
        self.assertEqual((row["action"], row["leg_adjust_pp"], row["stake_change_usd"]),
                         ("NONE", 0, 0))
        m.validate_row(row)

    def test_game_leg_has_no_tree(self):
        row = m.tag_leg(leg("KXNFLSPREAD-26DEC27JACDAL-DAL11", side="no", ask=0.9,
                            model_p=None), "TK", INDEX, SLATE)
        self.assertEqual(row["cls"], "game_spread")
        self.assertEqual(row["team"], "DAL")
        self.assertIsNone(row["tree"])
        self.assertIsNone(row["unit"])
        self.assertIsNone(row["dir_status"])
        self.assertEqual(row["tags"], [])

    def test_non_nfl_legs_are_skipped(self):
        t = ticket("X", [dict(leg(DAL_REC), sport="NBA"), leg(DAL_REC)])
        self.assertEqual(len(m.tag_legs([t], INDEX, SLATE)), 1)


class TicketTags(unittest.TestCase):
    def rows(self, tickets):
        return {r["ticket"]: r for r in m.run(DIR_ROWS, tickets, SLATE)["tickets"]}

    def test_units_over_three(self):
        legs = [leg("KXNFLRECPROT-26DEC27TENLV-TENP%d-2" % i) for i in (1, 2, 3, 4)]
        r = self.rows([ticket("A", legs)])["A"]
        self.assertEqual(r["tags"], ["TREE_UNITS_OVER_3"])
        self.assertEqual((r["max_units_tree"], r["max_legs_tree"]), (4, 4))
        self.assertEqual(r["trees"], [{"tree": "26DEC27TENLV|TEN", "legs": 4, "units": 4}])

    def test_legs_over_four_with_three_units(self):
        legs = [leg("KXNFLRECPROT-26DEC27TENLV-TENP1-2"),
                leg("KXNFLRECYDSPROT-26DEC27TENLV-TENP1-20"),
                leg("KXNFLRECPROT-26DEC27TENLV-TENP2-2"),
                leg("KXNFLRECYDSPROT-26DEC27TENLV-TENP2-20"),
                leg("KXNFLRECPROT-26DEC27TENLV-TENP3-2")]
        r = self.rows([ticket("B", legs)])["B"]
        self.assertEqual(r["tags"], ["TREE_LEGS_OVER_4"])
        self.assertEqual((r["max_units_tree"], r["max_legs_tree"]), (3, 5))

    def test_at_the_caps_is_not_tagged(self):
        legs = [leg("KXNFLRECPROT-26DEC27TENLV-TENP1-2"),
                leg("KXNFLRECYDSPROT-26DEC27TENLV-TENP1-20"),
                leg("KXNFLRECPROT-26DEC27TENLV-TENP2-2"),
                leg("KXNFLRECPROT-26DEC27TENLV-TENP3-2")]
        r = self.rows([ticket("B2", legs)])["B2"]
        self.assertEqual(r["tags"], [])
        self.assertEqual((r["max_units_tree"], r["max_legs_tree"]), (3, 4))

    def test_no_over_with_same_game_quarterback_floor(self):
        legs = [leg(NO_OVER_JACDAL, side="no", ask=0.9, model_p=None), leg(JAC_QB)]
        r = self.rows([ticket("C", legs)])["C"]
        self.assertEqual(r["tags"], ["NO_OVER_WITH_SAME_GAME_QB_FLOOR"])

    def test_no_over_with_same_game_receiver_floor_only(self):
        legs = [leg(NO_OVER_JACDAL, side="no", ask=0.9, model_p=None), leg(DAL_REC),
                leg("KXNFLTOTAL-26DEC27TENLV-30", side="yes", ask=0.9, model_p=None),
                leg(TEN_REC)]
        r = self.rows([ticket("D", legs)])["D"]
        self.assertEqual(r["tags"], ["NO_OVER_WITH_SAME_GAME_REC_FLOOR_DISTANCE_UNVERIFIED"])

    def test_no_over_in_another_game_is_not_tagged(self):
        legs = [leg(NO_OVER_JACDAL, side="no", ask=0.9, model_p=None), leg(TEN_REC)]
        self.assertEqual(self.rows([ticket("D2", legs)])["D2"]["tags"], [])

    def test_leg_level_tags_roll_up(self):
        legs = [leg("KXNFLRECYDS-26DEC27JACDAL-DALBBB2-40"), leg(LV_QB, ask=0.9),
                leg(LV_REC, model_p=None), leg(JAC_REC, model_p=0.5)]
        r = self.rows([ticket("E", legs, stake=2.5)])["E"]
        self.assertEqual(r["tags"], ["YES_PROP_NOT_PROT", "QB_OWN_LEG_NO_HISTORY"])
        self.assertEqual(r["stake_usd"], 2.5)
        self.assertEqual(r["nfl_legs"], 4)
        self.assertEqual(r["n_prot_below_96c"], 1)
        self.assertEqual(r["n_dir_short"], 1)
        self.assertEqual(r["n_dir_long"], 1)
        self.assertEqual(r["n_qb_no_history"], 2)
        self.assertEqual(r["n_model_p_below_85"], 1)
        self.assertEqual(r["n_model_p_missing"], 1)
        self.assertEqual((r["action"], r["stake_change_usd"]), ("NONE", 0))
        self.assertEqual(list(r.keys()), m.TICKET_KEYS)

    def test_ticket_without_nfl_legs_has_no_row(self):
        out = m.run(DIR_ROWS, [ticket("NBA_ONLY", []), ticket("F", [leg(TEN_REC)])], SLATE)
        self.assertEqual([r["ticket"] for r in out["tickets"]], ["F"])

    def test_ticket_rows_sorted_by_name(self):
        out = m.run(DIR_ROWS, [ticket("Z", [leg(TEN_REC)]), ticket("A", [leg(TEN_REC)])], SLATE)
        self.assertEqual([r["ticket"] for r in out["tickets"]], ["A", "Z"])


class SlateRows(unittest.TestCase):
    def test_share_over_one_third(self):
        tickets = [ticket("T1", [leg(TEN_REC)]), ticket("T2", [leg(TEN_REC)]),
                   ticket("T3", [leg(DAL_REC)]), ticket("T4", [])]
        rows = {r["tree"]: r for r in m.run(DIR_ROWS, tickets, SLATE)["slate"]}
        ten = rows["26DEC27TENLV|TEN"]
        dal = rows["26DEC27JACDAL|DAL"]
        self.assertEqual(ten["tags"], ["TREE_SHARE_OVER_ONE_THIRD"])
        self.assertEqual((ten["tickets"], ten["slate_tickets"]), (2, 4))
        self.assertEqual((ten["stake_usd"], ten["slate_stake_usd"]), (2.0, 4.0))
        self.assertEqual(ten["share_of_slate_stake"], 0.5)
        self.assertEqual(ten["max_leg_copies"], 2)
        self.assertEqual(ten["dir_tag"], "DIR_NONE")
        self.assertEqual(dal["tags"], [])
        self.assertEqual(dal["share_of_slate_stake"], 0.25)
        self.assertEqual(dal["dir_tag"], "DIR_LONG")
        self.assertEqual(dal["qb"], "QB Two")
        self.assertEqual(list(ten.keys()), m.SLATE_KEYS)

    def test_leg_copies_over_one_ladder(self):
        tickets = [ticket("L%d" % i, [leg(TEN_REC)], stake=2.5) for i in range(6)]
        tickets += [ticket("N%02d" % i, [], stake=2.5) for i in range(14)]
        rows = m.run(DIR_ROWS, tickets, SLATE)["slate"]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["tags"], ["LEG_COPIES_OVER_ONE_LADDER"])
        self.assertEqual(rows[0]["max_leg_copies"], 6)
        self.assertEqual(rows[0]["share_of_slate_stake"], 0.3)
        self.assertEqual((rows[0]["stake_usd"], rows[0]["slate_stake_usd"]), (15.0, 50.0))

    def test_five_copies_is_allowed(self):
        tickets = [ticket("L%d" % i, [leg(TEN_REC)]) for i in range(5)]
        tickets += [ticket("N%02d" % i, []) for i in range(15)]
        self.assertEqual(m.run(DIR_ROWS, tickets, SLATE)["slate"][0]["tags"], [])

    def test_units_and_unique_legs(self):
        legs = [leg("KXNFLRECPROT-26DEC27TENLV-TENP1-2"),
                leg("KXNFLRECYDSPROT-26DEC27TENLV-TENP1-20"),
                leg("KXNFLRECPROT-26DEC27TENLV-TENP2-2")]
        row = m.run(DIR_ROWS, [ticket("U", legs)], SLATE)["slate"][0]
        self.assertEqual((row["uniq_legs"], row["units"], row["max_leg_copies"]), (3, 2, 1))


class Rounding(unittest.TestCase):
    def test_halves_go_away_from_zero(self):
        self.assertEqual(m.jq_round(0.5), 1)
        self.assertEqual(m.jq_round(1.5), 2)
        self.assertEqual(m.jq_round(2.5), 3)      # Python round(2.5) is 2
        self.assertEqual(m.jq_round(-0.5), -1)
        self.assertEqual(m.jq_round(-2.5), -3)
        self.assertEqual(m.jq_round(2.4), 2)
        self.assertEqual(m.jq_round(-2.4), -2)
        self.assertEqual(m.jq_round(0), 0)

    def test_two_and_three_places(self):
        self.assertEqual(m.r2(0.125), 0.13)
        self.assertEqual(m.r2(34.4049), 34.4)
        self.assertEqual(m.r3(0.25), 0.25)


class Validation(unittest.TestCase):
    def good(self):
        return m.tag_leg(leg(JAC_REC), "T", INDEX, SLATE)

    def bad(self, **changes):
        row = self.good()
        row.update(changes)
        with self.assertRaises(ValueError):
            m.validate_row(row)

    def test_good_row_passes(self):
        m.validate_row(self.good())

    def test_any_action_is_rejected(self):
        self.bad(action="VETO")
        self.bad(action="none")
        self.bad(leg_adjust_pp=0.5)
        self.bad(leg_adjust_pp=False)
        self.bad(stake_change_usd=1)
        self.bad(stake_change_usd="0")

    def test_shape_is_checked(self):
        self.bad(schema="cla313.leg.v2")
        self.bad(extra_key=1)
        self.bad(tags=["DIR_SHORT", "MADE_UP"])
        self.bad(tags=["QB_LISTED_CHANGE"])       # tree leg must lead with a direction tag
        self.bad(cls="soccer")
        row = self.good()
        del row["unit"]
        with self.assertRaises(ValueError):
            m.validate_row(row)

    def test_ticket_and_slate_rows_are_checked(self):
        out = m.run(DIR_ROWS, [ticket("T1", [leg(TEN_REC)])], SLATE)
        t = dict(out["tickets"][0], stake_change_usd=2.5)
        with self.assertRaises(ValueError):
            m.validate_row(t)
        s = dict(out["slate"][0], action="CAP")
        with self.assertRaises(ValueError):
            m.validate_row(s)
        s = dict(out["slate"][0], dir_tag="PROT_BELOW_96C")
        with self.assertRaises(ValueError):
            m.validate_row(s)


class ParityWithJq(unittest.TestCase):
    """Row-for-row equality with the saved jq outputs for the December 27 tickets."""

    @classmethod
    def setUpClass(cls):
        cls.direction = load_jsonl(os.path.join(FIX, "direction_shadow_slim.jsonl"))
        cls.tickets = load_jsonl(os.path.join(FIX, "d27_receipts_slim.jsonl"))
        cls.out = m.run(cls.direction, cls.tickets, SLATE)

    def compare(self, part, filename, n):
        expected = load_jsonl(os.path.join(HERE, filename))
        got = self.out[part]
        self.assertEqual(len(expected), n)
        self.assertEqual(len(got), n)
        for i, (g, e) in enumerate(zip(got, expected)):
            self.assertEqual(g, e, "%s row %d differs" % (part, i))
            self.assertEqual(list(g.keys()), list(e.keys()), "%s row %d key order" % (part, i))

    def test_inputs(self):
        self.assertEqual(len(self.direction), 20)
        self.assertEqual(len(self.tickets), 28)

    def test_legs(self):
        self.compare("legs", "shadow_legs_2026-12-27.jsonl", 197)

    def test_tickets(self):
        self.compare("tickets", "shadow_tickets_2026-12-27.jsonl", 20)

    def test_slate(self):
        self.compare("slate", "shadow_slate_2026-12-27.jsonl", 6)

    def test_combined_file(self):
        with open(os.path.join(FIX, "expected_shadow_d27_all.json"), "r", encoding="utf-8") as fh:
            self.assertEqual(self.out, json.load(fh))

    def test_golden_counts(self):
        tags, classes = {}, {}
        for r in self.out["legs"]:
            classes[r["cls"]] = classes.get(r["cls"], 0) + 1
            for t in r["tags"]:
                tags[t] = tags.get(t, 0) + 1
        self.assertEqual(classes, {"game_spread": 37, "game_total": 7, "pass_qb": 38,
                                   "pass_rec": 92, "rush": 19, "team_total": 4})
        self.assertEqual(tags, {"DIR_LONG": 16, "DIR_NONE": 39, "DIR_SHORT": 54,
                                "MODEL_P_BELOW_85": 45, "MODEL_P_MISSING": 36,
                                "PROT_BELOW_96C": 149, "QB_LISTED_CHANGE": 38,
                                "QB_NO_HISTORY": 21, "QB_OWN_LEG_NO_HISTORY": 9})

    def test_golden_slate_row(self):
        rows = {r["tree"]: r for r in self.out["slate"]}
        jac = rows["26DEC27JACDAL|JAC"]
        self.assertEqual((jac["tickets"], jac["slate_tickets"]), (18, 28))
        self.assertEqual((jac["stake_usd"], jac["slate_stake_usd"]), (49.01, 80.88))
        self.assertEqual(jac["share_of_slate_stake"], 0.606)
        self.assertEqual((jac["uniq_legs"], jac["units"], jac["max_leg_copies"]), (5, 3, 14))
        self.assertEqual(jac["dir_tag"], "DIR_SHORT")
        self.assertIs(jac["starter_changed"], True)
        self.assertEqual(jac["tags"], ["TREE_SHARE_OVER_ONE_THIRD", "LEG_COPIES_OVER_ONE_LADDER"])
        self.assertEqual(rows["26DEC27TENLV|LV"]["dir_tag"], "QB_NO_HISTORY")
        self.assertEqual(rows["26DEC27SFKC|SF"]["tags"], [])

    def test_every_row_is_action_free(self):
        for part in ("legs", "tickets", "slate"):
            for r in self.out[part]:
                self.assertEqual(r["action"], "NONE")
                self.assertEqual(r.get("leg_adjust_pp", 0), 0)
                self.assertEqual(r.get("stake_change_usd", 0), 0)


if __name__ == "__main__":
    unittest.main()
