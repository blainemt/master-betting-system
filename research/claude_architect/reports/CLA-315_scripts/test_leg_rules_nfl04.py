#!/usr/bin/env python3
"""Tests for leg_rules_nfl04.py (CLA-315).

STATE: NEVER EXECUTED (python3 was refused in the runner). The parity cases
compare the port with outputs the jq stages actually produced:
  shadow_legs_2026-12-27_pool0805.jsonl   r1, 151 rows
  worked_examples_2026-12-27.json         r2
  tests/validator_expected.json           r3 plus the K5 check

Run from anywhere:
    python3 -m unittest research/claude_architect/reports/CLA-315_scripts/test_leg_rules_nfl04.py
"""
import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import leg_rules_nfl04 as R  # noqa: E402

SLATE = HERE.parent / "CLA-220_scripts" / "shadow_slate_2026w16.jsonl"
POOL = HERE / "pool0805_nfl_player.jsonl"
GOLD = HERE / "shadow_legs_2026-12-27_pool0805.jsonl"
WORKED = HERE / "worked_examples_2026-12-27.json"
VALID = HERE / "tests" / "validator_expected.json"


def load_json(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


class Base(unittest.TestCase):
    def assertSame(self, got, exp, where=""):
        """Deep equality with a float tolerance."""
        if isinstance(exp, bool) or isinstance(got, bool):
            self.assertIs(got, exp, where)
        elif isinstance(exp, (int, float)) and isinstance(got, (int, float)):
            self.assertAlmostEqual(got, exp, places=12, msg=where)
        elif isinstance(exp, dict):
            self.assertIsInstance(got, dict, where)
            self.assertEqual(sorted(got), sorted(exp), where)
            for k in exp:
                self.assertSame(got[k], exp[k], where + "." + str(k))
        elif isinstance(exp, list):
            self.assertIsInstance(got, list, where)
            self.assertEqual(len(got), len(exp), where)
            for i, (g, e) in enumerate(zip(got, exp)):
                self.assertSame(g, e, "%s[%d]" % (where, i))
        else:
            self.assertEqual(got, exp, where)


class TestLegRulesParity(Base):
    @classmethod
    def setUpClass(cls):
        cls.slate = R.load_slate_rows(R.read_jsonl(str(SLATE)))
        cls.pool = R.read_jsonl(str(POOL))
        cls.gold = R.read_jsonl(str(GOLD))

    def test_row_count(self):
        self.assertEqual(len(self.pool), 151)
        self.assertEqual(len(self.gold), 151)

    def test_r1_parity_all_rows(self):
        for i, (leg, exp) in enumerate(zip(self.pool, self.gold)):
            self.assertSame(R.leg_rules(leg, self.slate), exp, "row %d %s" % (i, leg["tk"]))

    def test_golden_counts(self):
        rows = [R.leg_rules(l, self.slate) for l in self.pool]
        fam = {}
        for r in rows:
            fam[r["family"]] = fam.get(r["family"], 0) + 1
        self.assertEqual(fam, {"qb_floor": 30, "rc_floor": 99, "rush_floor": 22})
        self.assertEqual(sum(1 for r in rows if r["nfl04_status"] == "OK"), 115)
        self.assertEqual(sum(1 for r in rows if r["nfl04_status"] == "NO_QB_HISTORY"), 36)
        self.assertEqual(sum(1 for r in rows if r["checks"]["K2_price_band"] == "SECURE_96"), 3)
        self.assertEqual(sum(1 for r in rows if r["checks"]["K2_price_band"] == "BAND_90_95"), 44)
        self.assertEqual(sum(1 for r in rows if r["checks"]["K3_tag_action"] == "TIEBREAK_LAST"), 18)
        self.assertEqual(sum(1 for r in rows if r["checks"]["K3_tag_action"] == "LOG_ONLY"), 7)
        self.assertEqual(sum(1 for r in rows if r["rank_penalty"] == 1), 18)
        # a missing quarterback window never tightens the receiver cap
        self.assertEqual(sum(1 for r in rows if r["family"] == "rc_floor" and r["nfl04_status"] != "OK"
                             and r["checks"]["K4_group_cap_per_ticket"] == 2), 24)
        self.assertTrue(all(r["promoted"] is False and r["decision_used"] is False for r in rows))

    def test_pregame_guard_changes_nothing_on_this_slate(self):
        # slate built 13:45Z, first kickoff 18:00Z, every pool leg pre-game
        for leg, exp in zip(self.pool, self.gold):
            self.assertSame(R.leg_rules(leg, self.slate, require_pregame=True), exp, leg["tk"])

    def test_pregame_guard_blocks_late_row(self):
        slate = {"AAABBB": [{"kcode": "AAA", "off": "AAA", "gid": "2026_16_AAA_BBB", "st": "OK",
                             "tags": [R.SVH], "f": {"hold_z": 1.0}, "kicked_off": False,
                             "gen": "2026-12-27T19:00:00Z"}]}
        leg = {"tk": "KXNFLRECPROT-26DEC27AAABBB-AAAXRECEIVER1-2", "gk": "26DEC27AAABBB", "ser": "KXNFLRECPROT",
               "side": "yes", "prot": True, "ask": 0.93, "bid": 0.90, "start": "2026-12-27T18:00:00+00:00"}
        plain = R.leg_rules(leg, slate)
        self.assertEqual(plain["checks"]["K3_tag_action"], "TIEBREAK_LAST")
        self.assertEqual(plain["rank_penalty"], 1)
        guarded = R.leg_rules(leg, slate, require_pregame=True)
        self.assertEqual(guarded["checks"]["K3_tag_action"], "NO_TAG_LOG_STATUS")
        self.assertEqual(guarded["rank_penalty"], 0)
        self.assertEqual(guarded["checks"]["K4_group_cap_per_ticket"], 2)

    def test_helpers(self):
        self.assertEqual(R.kalshi_code("JAX"), "JAC")
        self.assertEqual(R.kalshi_code("LA"), "LAR")
        self.assertEqual(R.kalshi_code("LAC"), "LAC")
        self.assertEqual(R.jq_round(919.9999999999999), 920)
        self.assertEqual(R.jq_round(2.5), 3)
        self.assertEqual(R.num_str(0.9), "0.9")
        self.assertEqual(R.num_str(0.97), "0.97")
        self.assertEqual(R.price_band(0.96), "SECURE_96")
        self.assertEqual(R.price_band(0.95), "BAND_90_95")
        self.assertEqual(R.price_band(0.85), "BAND_85_89")
        self.assertEqual(R.price_band(None), "BELOW_85")
        self.assertEqual(R.family_of("KXNFLPASSTDSPROT"), "qb_floor")
        self.assertEqual(R.family_of("KXNFLRECYDSPROT"), "rc_floor")
        self.assertEqual(R.family_of("KXNFLRSHYDSPROT"), "rush_floor")
        self.assertEqual(R.family_of("KXNFLTDPROT"), "td")

    def test_longest_code_wins(self):
        slate = {"LALAC": [{"kcode": "LA", "off": "X"}, {"kcode": "LAC", "off": "LAC"}]}
        self.assertEqual(R.match_row(slate, "LALAC", "LACQJOHNSTON1")["off"], "LAC")
        self.assertIsNone(R.match_row(slate, "LALAC", "SFBPURDY13"))


class TestPickerParity(Base):
    @classmethod
    def setUpClass(cls):
        cls.rows = R.read_jsonl(str(GOLD))
        cls.W = load_json(WORKED)

    def test_candidate_count(self):
        self.assertEqual(len(R.candidates(self.rows)), self.W["ncand"])
        self.assertEqual(self.W["ncand"], 47)

    def test_naive8(self):
        got = R.naive_ticket(self.rows, 8)
        self.assertEqual(got["picked"], self.W["naive8"]["picked"])
        self.assertSame(got["stacked_groups"], self.W["naive8"]["stacked_groups"])
        self.assertAlmostEqual(got["prod_ask"], self.W["naive8"]["prod_ask"], places=12)

    def _pick(self, key, n):
        got = R.pick_ticket(self.rows, n)
        exp = self.W[key]
        self.assertEqual(got["picked"], exp["picked"])
        self.assertEqual(got["skipped"], exp["skipped"])
        self.assertAlmostEqual(got["prod_ask"], exp["prod_ask"], places=12)
        self.assertAlmostEqual(got["prod_mid"], exp["prod_mid"], places=12)

    def test_rule8(self):
        self._pick("rule8", 8)

    def test_rule12(self):
        self._pick("rule12", 12)

    def test_svh_handicap_orders_after_equal_net_ask(self):
        # Nabers 25+ yards at 0.94 with the tag sorts behind the untagged 0.93 legs
        picked = R.pick_ticket(self.rows, 12)["picked"]
        nabers = [i for i, s in enumerate(picked) if "NYGMNABERS1-25" in s][0]
        meyers = [i for i, s in enumerate(picked) if "JACJMEYERS3-2" in s][0]
        self.assertGreater(nabers, meyers)

    def test_ladder(self):
        got = R.deal_ladder(self.rows, {"100": 4, "250": 6, "500": 8, "1000": 10})
        exp = self.W["ladder"]
        self.assertEqual(len(got["tickets"]), 4)
        for g, e in zip(got["tickets"], exp["tickets"]):
            self.assertEqual(g["rung"], e["rung"])
            self.assertEqual(g["n"], e["n"])
            self.assertEqual(g["legs"], e["legs"])
            self.assertAlmostEqual(g["prod_ask"], e["prod_ask"], places=12)
        self.assertEqual(got["group_tickets"], exp["group_tickets"])
        self.assertEqual(got["skipped"], exp["skipped"])
        self.assertEqual(len(got["skipped"]), 18)


class TestValidatorParity(Base):
    @classmethod
    def setUpClass(cls):
        cls.by_ticker = {r["ticker"]: r for r in R.read_jsonl(str(GOLD))}
        cls.W = load_json(WORKED)
        cls.V = load_json(VALID)

    def legs(self, names):
        return [self.by_ticker["KXNFL" + s.split(" ")[0]] for s in names]

    def test_naive8_has_two_violations(self):
        got = R.check_ticket(self.legs(self.W["naive8"]["picked"]))
        self.assertSame(got, self.V["naive8"])
        self.assertEqual([v["rule"] for v in got["violations"]], ["K4c_RECEIVER_CAP", "K4b_QB_WITH_RECEIVER"])
        self.assertEqual(got["violations"][0]["group"], "2026_16_SF_KC:SF")
        self.assertEqual(got["violations"][1]["group"], "2026_16_TEN_LV:LV")

    def test_rule_tickets_clean(self):
        self.assertSame(R.check_ticket(self.legs(self.W["rule8"]["picked"])), self.V["rule8"])
        self.assertSame(R.check_ticket(self.legs(self.W["rule12"]["picked"])), self.V["rule12"])
        self.assertTrue(self.V["rule8"]["ok"] and self.V["rule12"]["ok"])

    def test_ladder_tickets_clean_and_k5(self):
        tickets = {t["rung"]: self.legs(t["legs"]) for t in self.W["ladder"]["tickets"]}
        for rung, legs in tickets.items():
            self.assertSame(R.check_ticket(legs), self.V["ladder"][rung], rung)
        got = R.check_ladder(tickets, {"100": 2.5, "250": 2.5, "500": 2.5, "1000": 2.5})
        self.assertEqual(got["violations"], [])
        self.assertEqual(self.V["ladder_k5"]["K5a_dup_tickers"], [])
        self.assertEqual(self.V["ladder_k5"]["K5b_group_over_cap"], [])
        # the gap K5a leaves open: one player, two tickets, different markets
        self.assertEqual([w["player_seg"] for w in got["warnings"]],
                         [x["player_seg"] for x in self.V["ladder_k5"]["same_player_multi_ticket"]])
        self.assertEqual([w["player_seg"] for w in got["warnings"]], ["ATLKPITTS8", "SFKALLEN10"])


def mk(ticker, family, group, player, tags=(), status="OK", cap=None, ask=0.93):
    if cap is None:
        cap = 1 if family == "qb_floor" else ((1 if (status == "OK" and R.SVH in tags) else 2)
                                              if family == "rc_floor" else None)
    return {"ticker": ticker, "family": family, "qb_group": group, "player_seg": player, "ask": ask,
            "nfl04_status": status, "nfl04_tags": list(tags), "checks": {"K4_group_cap_per_ticket": cap}}


class TestHandCases(Base):
    def test_k4_cases(self):
        g = "2026_16_AAA_BBB:AAA"
        two_qb = [mk("T1", "qb_floor", g, "AAAQB1"), mk("T2", "qb_floor", g, "AAAQB2")]
        self.assertEqual([v["rule"] for v in R.check_ticket(two_qb)["violations"]], ["K4a_ONE_QB_LEG"])
        two_rc = [mk("T3", "rc_floor", g, "AAAWR1"), mk("T4", "rc_floor", g, "AAAWR2")]
        self.assertTrue(R.check_ticket(two_rc)["ok"])
        tagged = [mk("T3", "rc_floor", g, "AAAWR1", tags=[R.SVH]), mk("T4", "rc_floor", g, "AAAWR2", tags=[R.SVH])]
        self.assertEqual([v["rule"] for v in R.check_ticket(tagged)["violations"]], ["K4c_RECEIVER_CAP"])
        same_player = [mk("T5", "rc_floor", g, "AAAWR1"), mk("T6", "rc_floor", g, "AAAWR1")]
        self.assertEqual(R.check_ticket(same_player)["violations"][0]["rule"], "ONE_LEG_PER_PLAYER")
        rush = [mk("T7", "qb_floor", g, "AAAQB1"), mk("T8", "rush_floor", g, "AAARB1")]
        self.assertTrue(R.check_ticket(rush)["ok"])  # rushing legs sit outside the group caps

    def test_k5a_and_k5b(self):
        g = "2026_16_AAA_BBB:AAA"
        a, b, c = (mk("T1", "rc_floor", g, "AAAWR1"), mk("T2", "rc_floor", g, "AAAWR2"),
                   mk("T3", "rc_floor", g, "AAAWR3"))
        ok = R.check_ladder({"100": [a], "250": [b], "500": [], "1000": []})
        self.assertTrue(ok["ok"])
        three = R.check_ladder({"100": [a], "250": [b], "500": [c], "1000": []})
        self.assertEqual([v["rule"] for v in three["violations"]], ["K5b_GROUP_TICKETS"])
        copy = R.check_ladder({"100": [a], "250": [a], "500": [], "1000": []})
        self.assertEqual(copy["violations"][0]["rule"], "K5a_TICKER_COPY")
        ta, tb = mk("T4", "rc_floor", g, "AAAWR1", tags=[R.SVH]), mk("T5", "rc_floor", g, "AAAWR2", tags=[R.SVH])
        tight = R.check_ladder({"100": [ta], "250": [tb], "500": [], "1000": []})
        self.assertEqual([v["rule"] for v in tight["violations"]], ["K5b_GROUP_TICKETS"])
        self.assertEqual(tight["violations"][0]["cap"], 1)

    def test_k5c_dollars(self):
        g = "2026_16_AAA_BBB:AAA"
        a, b = mk("T1", "rc_floor", g, "AAAWR1"), mk("T2", "rc_floor", g, "AAAWR2")
        tickets = {"100": [a], "250": [b], "500": [], "1000": []}
        even = {"100": 2.50, "250": 2.50, "500": 2.50, "1000": 2.50}  # $5.00 of $10.00 = 50%: allowed
        self.assertTrue(R.check_ladder(tickets, even)["ok"])
        skew = {"100": 10.00, "250": 2.50, "500": 2.50, "1000": 2.50}  # $12.50 of $17.50 = 71%
        got = R.check_ladder(tickets, skew)
        self.assertEqual([v["rule"] for v in got["violations"]], ["K5c_GROUP_DOLLARS"])
        self.assertAlmostEqual(got["violations"][0]["share"], 12.5 / 17.5, places=12)
        self.assertEqual(got["violations"][0]["dollars"], 12.5)
        t = mk("T3", "rc_floor", g, "AAAWR1", tags=[R.SVH])
        one = {"100": [t], "250": [], "500": [], "1000": []}
        self.assertTrue(R.check_ladder(one, even)["ok"])  # $2.50 of $10.00 = 25%: allowed when tight
        got = R.check_ladder(one, skew)  # $10.00 of $17.50 = 57% against a 25% cap
        self.assertEqual([v["rule"] for v in got["violations"]], ["K5c_GROUP_DOLLARS"])
        self.assertEqual(got["violations"][0]["cap"], 0.25)

    def test_sack_under_tag(self):
        self.assertEqual(R.sack_under_tag(2.15, 0.60), "RISK")   # TB (Mayfield) row, 2026 week 16
        self.assertEqual(R.sack_under_tag(0.10, 1.00), "RISK")
        self.assertEqual(R.sack_under_tag(-0.99, -1.05), "CLEAN")  # KC (Mahomes) row
        self.assertEqual(R.sack_under_tag(-1.36, -0.35), "NEUTRAL")  # JAX (Lawrence) row
        self.assertEqual(R.sack_under_tag(None, None), "UNKNOWN")

    def test_d1_d2_verdicts(self):
        db = {"player": "A", "pos_group": "DB", "p": 0.97, "defence": "ATL", "game_id": "g1"}
        v = R.dabble_sack_under_verdict(db, {"qsk_z": -0.99, "hold_z": -1.05})
        self.assertEqual((v["action"], v["sack_under_tag"], v["pref_rank"]), ("INCLUDE", "CLEAN", 0))
        v = R.dabble_sack_under_verdict(db, {"qsk_z": 2.15, "hold_z": 0.60})
        self.assertEqual((v["action"], v["pref_rank"]), ("LOG_ONLY_RISK", 2))
        self.assertIs(v["promoted"], False)
        v = R.dabble_sack_under_verdict(db, {"qsk_z": 2.15, "hold_z": 0.60}, promoted=True)
        self.assertEqual(v["action"], "SWAP_PLAYER")
        self.assertIs(v["decision_used"], False)
        lb = dict(db, pos_group="LB")
        self.assertEqual(R.dabble_sack_under_verdict(lb, {"qsk_z": 0, "hold_z": 0})["action"], "EXCLUDE_D1")
        low = dict(db, p=0.949)
        self.assertEqual(R.dabble_sack_under_verdict(low, {"qsk_z": 0, "hold_z": 0})["action"], "EXCLUDE_D1")
        edge = dict(db, p=0.95)
        self.assertEqual(R.dabble_sack_under_verdict(edge, {"qsk_z": 0, "hold_z": 0})["action"], "INCLUDE")

    def _filler(self, n):
        return [{"kind": "other", "player": "F%d" % i} for i in range(n)]

    def _su(self, player, defence, tag="NEUTRAL", pg="DB", p=0.97, game="g1"):
        return {"kind": "sack_under", "player": player, "pos_group": pg, "p": p, "defence": defence,
                "game_id": game, "sack_under_tag": tag}

    def test_d3_d4_d5_slip(self):
        good = [self._su("A", "ATL"), self._su("B", "ATL"), self._su("C", "KC", game="g2"),
                self._su("D", "SF", "CLEAN", game="g2")] + self._filler(12)
        self.assertTrue(R.check_dabble_slip(good)["ok"])
        self.assertEqual(R.check_dabble_slip(good[:15])["violations"][0]["rule"], "D5_SIXTEEN_LEGS")
        self.assertEqual(R.check_dabble_slip(good + self._filler(1))["violations"][0]["rule"], "D5_SIXTEEN_LEGS")
        three = [self._su("A", "ATL"), self._su("B", "ATL"), self._su("C", "ATL")] + self._filler(13)
        self.assertEqual([v["rule"] for v in R.check_dabble_slip(three)["violations"]], ["D3_DEFENCE_CAP"])
        risk = [self._su("A", "ATL", "RISK"), self._su("B", "ATL", "RISK")] + self._filler(14)
        got = R.check_dabble_slip(risk)
        self.assertEqual([v["rule"] for v in got["violations"]], ["D3_DEFENCE_CAP"])
        self.assertEqual(got["violations"][0]["cap"], 1)
        one_risk = [self._su("A", "ATL", "RISK")] + self._filler(15)
        self.assertTrue(R.check_dabble_slip(one_risk)["ok"])  # allowed while in shadow, logged only
        five = [self._su(str(i), "D%d" % i, game="g%d" % i) for i in range(5)] + self._filler(11)
        self.assertEqual([v["rule"] for v in R.check_dabble_slip(five)["violations"]], ["D3_SLIP_CAP"])
        lb = [self._su("A", "ATL", pg="LB", p=0.92)] + self._filler(15)
        self.assertEqual([v["rule"] for v in R.check_dabble_slip(lb)["violations"]], ["D1_DB_AND_95"])
        pair = [{"kind": "qb_floor", "player": "Q", "qb_group": "g1:TB"},
                {"kind": "rc_floor", "player": "R", "qb_group": "g1:TB"}] + self._filler(14)
        self.assertEqual([v["rule"] for v in R.check_dabble_slip(pair)["violations"]], ["D4_QB_WITH_RECEIVER"])
        split = [{"kind": "qb_floor", "player": "Q", "qb_group": "g1:TB"},
                 {"kind": "rc_floor", "player": "R", "qb_group": "g1:ATL"}] + self._filler(14)
        self.assertTrue(R.check_dabble_slip(split)["ok"])  # opposing offences are independent


if __name__ == "__main__":
    unittest.main()
