"""Unit tests for rec_postmortem_lint.py (CLA-408).

NEVER EXECUTED (python3 refused in the runner). Expected values are copied from
the jq outputs: shadow_prebet_lint_dec27_fixed.jsonl (S1, fixed team split),
shadow_prebet_lint_dec27.jsonl (S1 as originally run) and postmortem_attrib.jsonl
(S2, rows dated 2026-12-26 or earlier only). Run with:
    python3 -m unittest test_rec_postmortem_lint -v
from inside CLA-408_scripts/.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rec_postmortem_lint as m  # noqa: E402

# nx rows copied from nx_asof_dec26.jsonl (cr8 rounded here; S1 only reads cr8 via r3 and elig/tm)
NX_ROWS = [
    {"kind": "nx", "nm": "Keenan Allen", "pid": "00-0030279", "pos": "WR", "tm": "SF", "np": 31, "vol4": 4, "elig": True, "cr8": 0.7100463979731806, "third": "hot", "prof": False, "last_g": "2026_15_SF_LAC", "last4_tgt": [3, 7, 3, 3]},
    {"kind": "nx", "nm": "Tommy Tremble", "pid": "00-0037005", "pos": "TE", "tm": "CAR", "np": 29, "vol4": 5.25, "elig": True, "cr8": 0.6864675324675324, "third": "cold", "prof": False, "last_g": "2026_15_CIN_CAR", "last4_tgt": [2, 5, 7, 7]},
    {"kind": "nx", "nm": "Chris Olave", "pid": "00-0037239", "pos": "WR", "tm": "NO", "np": 30, "vol4": 8.75, "elig": True, "cr8": 0.5950742229236835, "third": "cold", "prof": True, "last_g": "2026_15_NO_TB", "last4_tgt": [11, 7, 11, 6]},
    {"kind": "nx", "nm": "Trey McBride", "pid": "00-0037744", "pos": "TE", "tm": "ARI", "np": 31, "vol4": 9.5, "elig": True, "cr8": 0.6950337078651685, "third": "cold", "prof": False, "last_g": "2026_15_NYJ_ARI", "last4_tgt": [14, 9, 4, 11]},
    {"kind": "nx", "nm": "Brenton Strange", "pid": "00-0038935", "pos": "TE", "tm": "JAX", "np": 25, "vol4": 2.75, "elig": False, "cr8": 0.6980636363636363, "third": "cold", "prof": False, "last_g": "2026_15_JAX_HOU", "last4_tgt": [3, 5, 1, 2]},
    {"kind": "nx", "nm": "Denzel Boston", "pid": "00-0041037", "pos": "WR", "tm": "CLE", "np": 13, "vol4": 2.5, "elig": False, "cr8": 0.5817514706774213, "third": "mid", "prof": True, "last_g": "2026_15_CLE_NYG", "last4_tgt": [2, 1, 2, 5]},
]
NX = m.build_nx_index(NX_ROWS)
GEN = "2026-12-27T08:05:23-08:00"


def leg(ticker, player, ask, bid, game_key, side="yes", protected=True, phase="pregame"):
    return {"ticker": ticker, "player": player, "side_ask": ask, "side_bid": bid, "game_key": game_key,
            "side": side, "protected": protected, "phase": phase, "start_utc": None, "best_p": None}


# (pool leg, expected decision, veto, review, team) from the jq S1 output (fixed variant)
S1_CASES = [
    (leg("KXNFLRECPROT-26DEC27ARINO-NOCOLAVE12-3", "Chris Olave", 0.9, 0.87, "26DEC27ARINO"), "PASS", [], [], "NO"),
    (leg("KXNFLRECPROT-26DEC27SFKC-SFKALLEN10-2", "Keenan Allen", 0.95, 0.92, "26DEC27SFKC"), "PASS", [], [], "SF"),
    (leg("KXNFLRECYDSPROT-26DEC27ARINO-NOCOLAVE12-30", "Chris Olave", 0.89, 0.85, "26DEC27ARINO"), "VETO", ["VETO_PROT_BELOW_90"], [], "NO"),
    (leg("KXNFLRECPROT-26DEC27ARINO-ARITMCBRIDE85-4", "Trey McBride", 0.88, 0.84, "26DEC27ARINO"), "VETO", ["VETO_PROT_BELOW_90"], [], "ARI"),
    (leg("KXNFLRECPROT-26DEC27CARPIT-CARTTREMBLE82-2", "Tommy Tremble", 0.91, 0.85, "26DEC27CARPIT"), "REVIEW", [], ["REVIEW_WIDE_QUOTE"], "CAR"),
    (leg("KXNFLRECYDSPROT-26DEC27CLEBAL-CLEDBOSTON12-10", "Denzel Boston", 0.9, 0.83, "26DEC27CLEBAL"), "REVIEW", [], ["REVIEW_WIDE_QUOTE", "REVIEW_NO_VOLUME_HISTORY"], "CLE"),
    (leg("KXNFLRECYDSPROT-26DEC27JACDAL-JACBSTRANGE85-10", "Brenton Strange", 0.85, 0.79, "26DEC27JACDAL"), "VETO", ["VETO_PROT_BELOW_90"], ["REVIEW_WIDE_QUOTE", "REVIEW_NO_VOLUME_HISTORY"], "JAC"),
    (leg("KXNFLRECPROT-26DEC28NYGDET-DETJGIBBS0-2", "Jahmyr Gibbs", 0.95, 0.89, "26DEC28NYGDET"), "REVIEW", [], ["REVIEW_WIDE_QUOTE", "REVIEW_NO_VOLUME_HISTORY"], "DET"),
]


class TestS1(unittest.TestCase):
    def test_cases_match_jq(self):
        for lg, dec, veto, review, team in S1_CASES:
            with self.subTest(ticker=lg["ticker"]):
                r = m.lint_pool_leg(lg, NX, GEN)
                self.assertEqual(r["decision"], dec)
                self.assertEqual(r["veto"], veto)
                self.assertEqual(r["review"], review)
                self.assertEqual(r["team"], team)
                self.assertEqual(r["schema"], "cla408.rec_prebet_lint.v1")
                self.assertIsNone(r["result"])

    def test_olave_fields(self):
        r = m.lint_pool_leg(S1_CASES[0][0], NX, GEN)
        self.assertEqual(r["mid"], 0.885)
        self.assertEqual(r["width"], 0.03)
        self.assertEqual(r["rung_index"], 1)
        self.assertEqual(r["team_game"], "26DEC27ARINO:NO")
        self.assertEqual(r["shadow_features"]["vol4"], 8.75)
        self.assertEqual(r["shadow_features"]["exp_catchable_tgts"], 5.207)

    def test_original_split_defect(self):
        # The originally run S1 parsed SFKALLEN in game SFKC as team SFK -> REVIEW_TEAM_MISMATCH.
        self.assertEqual(m.split_team("SFKC", "SFKALLEN10"), ("SF", "KALLEN"))
        self.assertEqual(m.split_team("JACDAL", "JACJMEYERS3"), ("JAC", "JMEYERS"))
        self.assertEqual(m.split_team("NEKC", "KCJDOWNS2"), ("KC", "JDOWNS"))

    def test_branches_not_seen_on_pool(self):
        no = m.lint_pool_leg(leg("KXNFLRECYDS-26DEC27ARINO-NOCOLAVE12-80", "Chris Olave", 0.9, 0.88, "26DEC27ARINO", side="no", protected=False), NX, GEN)
        self.assertIn("VETO_PLAYER_NO_CEILING", no["veto"])
        std = m.lint_pool_leg(leg("KXNFLREC-26DEC27ARINO-NOCOLAVE12-3", "Chris Olave", 0.95, 0.93, "26DEC27ARINO", protected=False), NX, GEN)
        self.assertIn("VETO_YES_NOT_PROT", std["veto"])
        nf = m.lint_pool_leg(leg("KXNFLRECYDSPROT-26DEC27ARINO-NOCOLAVE12-60", "Chris Olave", 0.95, 0.93, "26DEC27ARINO"), NX, GEN)
        self.assertEqual(nf["veto"], ["VETO_NONFLOOR_RUNG"])
        np_ = m.lint_pool_leg(leg("KXNFLRECPROT-26DEC27ARINO-NOCOLAVE12-3", "Chris Olave", None, None, "26DEC27ARINO", phase="live"), NX, GEN)
        self.assertEqual(np_["veto"], ["VETO_NO_PRICE", "VETO_NOT_PREGAME"])

    def test_wide_quote_boundary(self):
        r = m.lint_pool_leg(leg("KXNFLRECPROT-26DEC27ARINO-NOCOLAVE12-3", "Chris Olave", 0.92, 0.87, "26DEC27ARINO"), NX, GEN)
        self.assertNotIn("REVIEW_WIDE_QUOTE", r["review"])  # exactly 5c is not wide


# S2 fixtures copied from postmortem_attrib.jsonl (d <= 2026-12-26)
S2_CASES = [
    # (leg, team_ratio, act, team_cluster, has_box, expected tags, expected primary)
    ({"side": "yes", "prot": False, "ask": 0.88, "rung_index": 0, "vol4": 4.25, "cr8": 0.657, "third": "hot"}, 1.315, {"tgt": 6, "rec": 2}, False, True, ["CATCH_SHORTFALL"], "game:CATCH_SHORTFALL"),
    ({"side": "yes", "prot": True, "ask": 0.913, "rung_index": 0, "vol4": 6, "cr8": 0.639, "third": "hot"}, 0.706, {"tgt": 2, "rec": 1}, True, True, ["TEAM_CLUSTER", "TEAM_VOLUME_LOW", "PLAYER_VOLUME_LOW"], "game:TEAM_VOLUME_LOW"),
    ({"side": "yes", "prot": False, "ask": 0.8, "rung_index": 0, "vol4": 5.5, "cr8": 0.579, "third": "cold"}, 0.686, {"tgt": 3, "rec": 2}, True, True, ["STD_BELOW_85", "TEAM_CLUSTER", "TEAM_VOLUME_LOW", "PLAYER_VOLUME_LOW"], "pre_bet:PRICE_FLOOR"),
    ({"side": "yes", "prot": False, "ask": None, "rung_index": 0, "vol4": 3.5, "cr8": 0.684, "third": "mid"}, 1.591, {"tgt": 6, "rec": 4}, False, True, ["NO_PRICE"], "pre_bet:NO_PRICE"),
    ({"side": "yes", "prot": False, "ask": 0.86, "rung_index": None, "vol4": 7, "cr8": 0.688, "third": "cold"}, 1.134, {"tgt": 11, "rec": 9}, False, True, ["NONFLOOR_RUNG"], "pre_bet:NONFLOOR_RUNG"),
    ({"side": "yes", "prot": True, "ask": 0.96, "rung_index": 0, "vol4": 6.75, "cr8": 0.669, "third": "mid"}, 1.113, {"tgt": 4, "rec": 3}, False, True, ["PLAYER_VOLUME_LOW"], "game:PLAYER_VOLUME_LOW"),
    ({"side": "yes", "prot": False, "ask": 0.88, "rung_index": 1, "vol4": 6.75, "cr8": 0.71, "third": "hot"}, 1.113, {"tgt": 10, "rec": 7}, False, True, [], "game:EFFICIENCY"),
    ({"side": "no", "prot": False, "ask": 0.7, "rung_index": None, "vol4": 3.5, "cr8": 0.684, "third": "mid"}, 1.591, {"tgt": 6, "rec": 4}, False, True, ["PLAYER_VOLUME_SPIKE", "TEAM_VOLUME_HIGH"], "game:PLAYER_VOLUME_SPIKE"),
    ({"side": "no", "prot": False, "ask": 0.8, "rung_index": 1, "vol4": 3, "cr8": 0.597, "third": "mid"}, 0.706, {"tgt": 2, "rec": 1}, False, True, [], "game:EFFICIENCY"),
]


class TestS2(unittest.TestCase):
    def test_cases_match_jq(self):
        for lg, tr, act, cl, hb, tags, primary in S2_CASES:
            with self.subTest(leg=lg, primary=primary):
                r = m.attribute_leg(lg, tr, act, cl, hb)
                self.assertEqual(r["tags"], tags)
                self.assertEqual(r["primary"], primary)

    def test_no_box(self):
        r = m.attribute_leg({"side": "yes", "prot": True, "ask": 0.93, "rung_index": 0, "vol4": None, "cr8": None}, None, None, False, False)
        self.assertEqual(r["tags"], ["NO_BOX_JOIN"])
        self.assertEqual(r["primary"], "unknown:NO_BOX_JOIN")

    def test_cold_no_flag_does_not_set_primary(self):
        r = m.attribute_leg({"side": "no", "prot": False, "ask": 0.92, "rung_index": 1, "vol4": 8, "cr8": 0.6, "third": "cold"}, 1.0, {"tgt": 8, "rec": 5}, False, True)
        self.assertEqual(r["tags"], ["COLD_STREAK_FLAG"])
        self.assertEqual(r["primary"], "game:EFFICIENCY")


class TestTicketLint(unittest.TestCase):
    def test_team_game_cap(self):
        legs = [
            {"ticker": "KXNFLRECYDSPROT-26DEC27JACDAL-JACPWASHINGTON11-25", "side": "yes"},
            {"ticker": "KXNFLRECPROT-26DEC27JACDAL-JACJMEYERS3-2", "side": "yes"},
            {"ticker": "KXNFLRECYDSPROT-26DEC27JACDAL-DALCLAMB88-40", "side": "yes"},
        ]
        r = m.lint_ticket(legs)
        self.assertEqual(r["flags"], ["TEAM_GAME_CAP"])
        self.assertEqual(r["team_games_over_cap"], ["26DEC27JACDAL:JAC"])
        self.assertEqual(r["max_yes_per_team_game"], 2)

    def test_player_cap(self):
        legs = [
            {"ticker": "KXNFLRECPROT-26DEC27SFKC-SFKALLEN10-2", "side": "yes"},
            {"ticker": "KXNFLRECYDSPROT-26DEC27SFKC-SFKALLEN10-15", "side": "yes"},
        ]
        r = m.lint_ticket(legs)
        self.assertEqual(r["flags"], ["TEAM_GAME_CAP", "PLAYER_CAP"])
        self.assertEqual(r["team_games_over_cap"], ["26DEC27SFKC:SF"])

    def test_clean_ticket_and_non_receiving_ignored(self):
        legs = [
            {"ticker": "KXNFLRECPROT-26DEC27ARINO-NOCOLAVE12-3", "side": "yes"},
            {"ticker": "KXNFLRECPROT-26DEC27ARINO-ARITMCBRIDE85-4", "side": "yes"},
            {"ticker": "KXNBA3PTPROT-26DEC27DETCHI-CHINPOWELL24-1", "side": "yes"},
        ]
        r = m.lint_ticket(legs)
        self.assertEqual(r["flags"], [])
        self.assertEqual(r["max_yes_per_team_game"], 1)


if __name__ == "__main__":
    unittest.main()
