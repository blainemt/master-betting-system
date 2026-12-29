"""Tests for cla484_practical_rule_audit_v2 (synthetic fixtures plus a replay of the 277 placed
tickets from CLA-457/CLA-453 extracts). Run: python3 -m unittest test_cla484_v2 (from this folder)."""
import json, os, sys, unittest, collections
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cla484_practical_rule_audit_v2 as V


def leg(tk, ask, bid=None, side="yes", unit=None, game="G1", sport="nba"):
    return {"ticker": tk, "ask": ask, "bid": bid, "side": side, "unit": unit or ("G1|" + tk), "game": game, "sport": sport}


class Synthetic(unittest.TestCase):
    def test_std_yes_blocked_prot_ok(self):
        t = {"protected_picks": True, "legs": [leg("KXNBAPTS-26DEC21X-P1-10", 0.95, 0.93, unit="G1|P1"),
                                               leg("KXNBAREBPROT-26DEC21X-P2-4", 0.97, 0.95, unit="G1|P2")]}
        r = V.audit_ticket(t, slate_prot_series={"KXNBAPTSPROT"})
        self.assertEqual(r["n_std_yes_not_prot"], 1)
        self.assertIn("BLOCK_STD_YES_NOT_PROT:TWIN:KXNBAPTS-26DEC21X-P1-10", r["reasons"])
        self.assertEqual(r["verdict"], "BLOCK")

    def test_team_yes_allowed(self):
        t = {"protected_picks": True, "legs": [leg("KXNBAGAME-26DEC21X-LAL", 0.9, 0.88, unit="G1|moneyline"),
                                               leg("KXNBATOTAL-26DEC21X-250", 0.97, 0.95, side="no", unit="G1|game_total")]}
        r = V.audit_ticket(t)
        self.assertEqual(r["n_std_yes_not_prot"], 0)
        self.assertEqual(r["verdict"], "PASS")

    def test_pp_missing_is_log_not_block(self):
        t = {"legs": [leg("KXNBAREBPROT-X-P2-4", 0.97, 0.95, unit="G1|P2")]}
        r = V.audit_ticket(t)
        self.assertIn("LOG_PP_UNKNOWN", r["reasons"])
        self.assertEqual(r["verdict"], "PASS")
        t["protected_picks"] = False
        self.assertEqual(V.audit_ticket(t)["verdict"], "BLOCK")

    def test_prot_lt96_and_dup_swap(self):
        legs = [leg("KXNBAREBPROT-X-P1-6", 0.95, 0.93, unit="G1|P1"),
                leg("KXNBAPTSPROT-X-P1-10", 0.97, 0.96, unit="G1|P1"),
                leg("KXNBAASTPROT-X-P2-2", 0.98, 0.97, unit="G1|P2")]
        pool = [leg("KXNBAREBPROT-X-P3-4", 0.96, 0.95, unit="G2|P3", game="G2"),
                leg("KXNBAREBPROT-X-P2-4", 0.96, 0.95, unit="G1|P2"),
                leg("KXNBAREBPROT-X-P4-4", 0.94, 0.93, unit="G2|P4", game="G2")]
        r = V.audit_ticket({"protected_picks": True, "legs": legs}, pool=pool)
        self.assertEqual(r["n_player_dup_legs"], 1)
        self.assertEqual(r["n_prot_lt96"], 1)
        self.assertEqual(r["verdict"], "SWAP")
        # the 0.95 REB leg is both the dup (lower ask on P1) and sub-96; P2 unit is on the ticket,
        # P4 is sub-96 itself, so the only legal substitute is P3 at 0.96
        self.assertEqual(r["swaps"], [{"old": "KXNBAREBPROT-X-P1-6", "old_ask": 0.95, "new": "KXNBAREBPROT-X-P3-4", "new_ask": 0.96}])

    def test_value_ratio_and_le1(self):
        legs = [leg("KXNBAREBPROT-X-P%d-4" % i, 0.97, 0.95, unit="G1|P%d" % i) for i in range(5)]
        r = V.audit_ticket({"protected_picks": True, "legs": legs})
        self.assertAlmostEqual(r["p_clean_mid"], 0.96 ** 5, places=9)
        self.assertAlmostEqual(r["p_le1_miss_mid"], 0.96 ** 5 + 5 * 0.04 * 0.96 ** 4, places=9)
        self.assertAlmostEqual(r["value_ratio"], (0.96 / 0.97) ** 5, places=9)
        self.assertEqual(r["verdict"], "PASS")

    def test_team_units_not_player(self):
        for u in ("G|spread", "G|game_total", "G|team_total", "G|moneyline", "G|total"):
            self.assertFalse(V.is_player_unit(u), u)
        self.assertTrue(V.is_player_unit("G|LALAREAVES15"))
        self.assertTrue(V.is_player_unit("G|TOTALSMITH3"))  # a player token that merely starts with 'total'

    def test_ncaab_block(self):
        r = V.audit_ticket({"protected_picks": True, "legs": [leg("KXNCAAMBSPREAD-X-A", 0.9, 0.88, side="no", unit="G|spread", sport="ncaab")]})
        self.assertEqual(r["n_ncaab"], 1)


class Replay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.legs = [json.loads(l) for l in open(os.path.join(HERE, "legs484.jsonl"))]
        tks = collections.defaultdict(list)
        for l in cls.legs:
            tks[l["ticket"]].append(l)
        meta = {json.loads(l)["ticket"]: json.loads(l) for l in open(os.path.join(HERE, "..", "CLA-457_scripts", "tk457.jsonl"))}
        cls.rows = []
        for tid, ls in tks.items():
            t = {"ticket": tid, "protected_picks": True if meta[tid]["pp"] is True else None,
                 "legs": [{"ticker": l["tk"], "ask": l["a"], "bid": l["b"], "side": l["sd"], "unit": l["pk"],
                           "game": l["game"], "sport": l["sport"]} for l in ls]}
            cls.rows.append(V.audit_ticket(t))

    def test_counts_match_extract(self):
        self.assertEqual(sum(r["n_prot_lt96"] for r in self.rows), 1877)
        self.assertEqual(sum(r["n_player_dup_legs"] for r in self.rows), 1127)
        self.assertEqual(sum(r["n_std_yes_not_prot"] for r in self.rows), 1318)
        self.assertEqual(sum(r["n_ncaab"] for r in self.rows), 1162)
        self.assertEqual(sum(r["n_pad985"] for r in self.rows), 146)

    def test_no_ticket_blocked_by_pp_absence_alone(self):
        for r in self.rows:
            heads = {x.split(":")[0] for x in r["reasons"]}
            if heads <= {"LOG_PP_UNKNOWN", "WARN_LOW_VALUE_RATIO", "WARN_FILL_HAIRCUT", "WARN_UNPRICED_LEG"}:
                self.assertIn(r["verdict"], ("PASS", "WARN"))


if __name__ == "__main__":
    unittest.main()
