#!/usr/bin/env python3
"""Deterministic tests for CLA-817 leg-selection prototype."""
from __future__ import annotations

import ast
import math
import unittest
from pathlib import Path

import analyze as a


def leg(**over):
    v = {
        "sport": "NBA", "game": "G1", "player": "", "team": "", "date": "2026-11-10",
        "split": "holdout", "kalshi_ticker": "KXNBATOTAL-TEST", "leg_type": "game_total",
        "side": "no", "ask": 0.92, "bid": 0.90, "qb": 30.0, "outcome_hit": 1,
        "prot_tag": "", "protected_picks_enabled": True,
    }
    v.update(over)
    ask, bid, hit, lt = v["ask"], v["bid"], v["outcome_hit"], v["leg_type"]
    fee = 0.07 * ask * (1.0 - ask)
    mid = (ask + bid) / 2.0
    spread = round(ask - bid, 6)
    v.update({
        "fee": fee, "mid": mid, "spread": spread, "profit": hit - ask - fee,
        "gap_ask": hit - ask, "brier_mid": (hit - mid) ** 2,
        "is_game_line": lt in ("game_total", "game_team"), "is_player_yes": lt == "player_yes",
        "prot_tag_status": "TAG_UNVERIFIED",
        "is_booster": lt in ("game_total", "game_team") and v["side"] == "no"
        and 0.85 <= ask < 0.90 and spread <= 0.03 and v["qb"] >= 15,
    })
    return v


def dabble_legs():
    return [leg(game=f"G{i}", kalshi_ticker=f"KXNBATOTAL-G{i}", team=f"T{i}") for i in range(16)]


class Cla817Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.meta = a.load_dataset()
        cls.sel = a.select_variants(cls.rows)
        cls.ledger = a.ledger_rows(cls.rows, cls.sel)

    def test_dataset_and_filters(self):
        self.assertEqual(self.meta["sha256"], a.EXPECTED_SHA256)
        self.assertEqual((self.meta["raw_rows"], self.meta["kept_rows"], self.meta["total_excluded"]), (50022, 50022, 0))
        self.assertEqual(set(r["sport"] for r in self.rows), {"NBA", "NFL", "NHL", "NCAAB", "NCAAF"})
        self.assertEqual(sum(r["sport"] == "MLB" for r in self.rows), 0)
        for r in self.rows:
            self.assertIn(r["sport"], a.CORE_SPORTS)
            self.assertLessEqual(r["date"], "2026-12-26")
            self.assertTrue(r["kalshi_ticker"].startswith(a.TICKER_PREFIX[r["sport"]]))
            self.assertTrue(0.85 <= r["ask"] <= 0.95)
            self.assertEqual(r["prot_tag_status"], "TAG_UNVERIFIED")

    def test_splits(self):
        self.assertEqual(a.split_of("2026-09-30"), "train")
        self.assertEqual(a.split_of("2026-10-01"), "test")
        self.assertEqual(a.split_of("2026-11-30"), "test")
        self.assertEqual(a.split_of("2026-12-01"), "holdout")
        self.assertEqual(a.split_of("2026-12-26"), "holdout")
        self.assertEqual(a.split_of("2026-12-27"), "holdout")

    def test_variants_and_monotonicity(self):
        r = leg(ask=0.90, bid=0.88, spread=0.02, qb=20.0)
        for vid in ("ALL_LEGAL", "FLOOR90", "F90_TIGHT02", "F90_FRESH15", "GAME90", "NO_SIDE90"):
            self.assertTrue(a.passes_variant(r, vid), vid)
        for vid in ("FLOOR92", "PLAYERNO90", "BOOSTER"):
            self.assertFalse(a.passes_variant(r, vid), vid)
        pn = leg(leg_type="player_no", player="P1", ask=0.93, bid=0.91)
        self.assertTrue(a.passes_variant(pn, "PLAYERNO90"))
        self.assertFalse(a.passes_variant(pn, "GAME90"))
        py = leg(leg_type="player_yes", side="yes", player="P2", ask=0.95, bid=0.93)
        self.assertFalse(a.passes_variant(py, "ALL_LEGAL"))
        self.assertTrue(a.passes_variant(py, "PROT_PROXY_95"))
        self.assertTrue(a.passes_variant(leg(ask=0.87, bid=0.85, qb=20.0), "BOOSTER"))
        self.assertFalse(a.passes_variant(leg(ask=0.87, bid=0.80, spread=0.07, qb=20.0), "BOOSTER"))
        self.assertFalse(a.passes_variant(leg(ask=0.87, bid=0.85, qb=10.0), "BOOSTER"))
        self.assertFalse(a.passes_variant(leg(sport="SOC"), "ALL_LEGAL"))
        self.assertFalse(a.passes_variant(leg(date="2026-12-27"), "ALL_LEGAL"))
        for row in self.rows:
            if a.passes_variant(row, "FLOOR95"):
                self.assertTrue(a.passes_variant(row, "FLOOR93"))
            if a.passes_variant(row, "FLOOR93"):
                self.assertTrue(a.passes_variant(row, "FLOOR90"))
            if a.passes_variant(row, "ALL_LEGAL"):
                self.assertFalse(row["is_player_yes"])

    def test_training_only_selection(self):
        exp = {"NBA": ("FLOOR90", True), "NFL": ("FLOOR95", False), "NHL": ("FLOOR90", True),
               "NCAAB": ("FLOOR95", False), "NCAAF": ("FLOOR93", False), "MLB": ("FLOOR90", True)}
        for s, (vid, fb) in exp.items():
            self.assertEqual((self.sel[s]["variant"], self.sel[s]["fallback"]), (vid, fb), s)
        self.assertEqual(self.sel["NCAAB"]["min_train_n"], 101)
        self.assertEqual(self.sel["NFL"]["min_train_n"], 30)

    def test_counts_and_sport_isolation(self):
        exp = {("NBA", "test"): 2944, ("NBA", "holdout"): 3899,
               ("NFL", "train"): 69, ("NFL", "test"): 609, ("NFL", "holdout"): 56,
               ("NHL", "test"): 319, ("NHL", "holdout"): 784,
               ("NCAAB", "train"): 162, ("NCAAB", "test"): 743, ("NCAAB", "holdout"): 537,
               ("NCAAF", "train"): 116, ("NCAAF", "test"): 1758, ("NCAAF", "holdout"): 0,
               ("MLB", "train"): 0, ("MLB", "test"): 0, ("MLB", "holdout"): 0}
        for (s, sp), n in exp.items():
            sub = [r for r in self.rows if r["sport"] == s and r["split"] == sp and a.passes_variant(r, self.sel[s]["variant"])]
            self.assertEqual(len(sub), n, (s, sp))
            self.assertTrue(all(r["sport"] == s for r in sub))
        nba = a.summarize([r for r in self.rows if r["sport"] == "NBA" and r["split"] == "holdout" and a.passes_variant(r, "FLOOR90")])
        nfl = a.summarize([r for r in self.rows if r["sport"] == "NFL" and r["split"] == "holdout" and a.passes_variant(r, "FLOOR95")])
        self.assertEqual((nba["n"], nfl["n"]), (3899, 56))
        self.assertNotEqual(nba["hit"], nfl["hit"])

    def test_fee_profit_math(self):
        win, lose = leg(ask=0.90, bid=0.88, outcome_hit=1), leg(ask=0.90, bid=0.88, outcome_hit=0)
        self.assertAlmostEqual(win["fee"], 0.0063)
        self.assertAlmostEqual(win["profit"], 1 - 0.90 - 0.0063)
        self.assertAlmostEqual(lose["profit"], -0.90 - 0.0063)
        s = a.summarize([win, lose])
        self.assertEqual((s["n"], s["games"], s["dates"]), (2, 1, 1))
        self.assertAlmostEqual(s["hit"], 0.5)
        self.assertAlmostEqual(s["gap"], -0.40)
        self.assertAlmostEqual(s["profit"], 0.5 - 0.90 - 0.07 * 0.90 * 0.10)

    def test_cluster_se_max(self):
        rows = [leg(game="g1", date="2026-12-01", outcome_hit=1), leg(game="g1", date="2026-12-01", outcome_hit=1),
                leg(game="g2", date="2026-12-02", outcome_hit=0), leg(game="g2", date="2026-12-02", outcome_hit=0)]
        self.assertAlmostEqual(a.cluster_se(rows, lambda r: r["outcome_hit"], lambda r: r["game"]), 0.5, places=12)
        s = a.summarize(rows)
        self.assertAlmostEqual(s["se_hit_game"], 0.5, places=12)
        self.assertAlmostEqual(s["se_hit_max"], max(s["se_hit_game"], s["se_hit_date"]))
        self.assertEqual(a.cluster_se(rows[:1], lambda r: r["outcome_hit"], lambda r: r["game"]), 0.0)

    def test_ceiling_switch(self):
        cands = [{"player": "P1", "tier": "TIER_1", "exposure_capped": False},
                 {"player": "P2", "tier": "TIER_1", "exposure_capped": False},
                 {"player": "P3", "tier": "TIER_2", "exposure_capped": False}]
        kw = dict(safer_rung_tier="TIER_1", safer_rung_player="P1", candidates=cands)
        ok = a.check_ceiling_switch(selected_player="P2", selected_rung_tier="TIER_1", **kw)
        self.assertEqual((ok["ok"], ok["action"]), (True, "SWITCH_PLAYER_SAME_TIER"))
        self.assertEqual(a.check_ceiling_switch(selected_player="P1", selected_rung_tier="TIER_1", **kw)["action"], "VETO_SAME_PLAYER")
        self.assertEqual(a.check_ceiling_switch(selected_player="P3", selected_rung_tier="TIER_2", **kw)["action"], "VETO_TIGHTER_RUNG")
        none = a.check_ceiling_switch(selected_player="P2", selected_rung_tier="TIER_1",
                                      safer_rung_tier="TIER_1", safer_rung_player="P1",
                                      candidates=[{"player": "P1", "tier": "TIER_1", "exposure_capped": False}])
        self.assertEqual(none["action"], "NO_PROTECTED_ALT_SAME_TIER")

    def test_kalshi_ticket_and_caps(self):
        legs = [leg(game=f"G{i}", kalshi_ticker=f"T{i}") for i in range(3)]
        good = a.check_kalshi_ticket(legs, selected_variant="FLOOR90", protected_picks_enabled=True, stake_dollars=5.0)
        self.assertTrue(good["ok"], good)
        self.assertIn("protected_picks_disabled", a.check_kalshi_ticket(
            legs, selected_variant="FLOOR90", protected_picks_enabled=False, stake_dollars=5.0)["reasons"])
        self.assertFalse(a.check_kalshi_ticket(legs, selected_variant="FLOOR90", protected_picks_enabled=True, stake_dollars=True)["ok"])
        many = a.check_kalshi_ticket([leg(game="G1", kalshi_ticker=f"T{i}") for i in range(4)],
                                     selected_variant="FLOOR90", protected_picks_enabled=True, stake_dollars=5.0)
        self.assertIn("game_leg_cap", many["reasons"])
        two_lines = a.check_kalshi_ticket([leg(kalshi_ticker="A"), leg(kalshi_ticker="B")],
                                          selected_variant="FLOOR90", protected_picks_enabled=True, stake_dollars=5.0)
        self.assertIn("game_line_cap", two_lines["reasons"])
        same_p = [leg(leg_type="player_no", player="P1", kalshi_ticker="A"), leg(leg_type="player_no", player="P1", kalshi_ticker="B")]
        self.assertIn("same_player_twice", a.check_kalshi_ticket(same_p, selected_variant="FLOOR90",
                                                                protected_picks_enabled=True, stake_dollars=5.0)["reasons"])
        cross = [leg(sport="NBA", kalshi_ticker="A"), leg(sport="NFL", kalshi_ticker="B")]
        self.assertIn("cross_sport_ticket", a.check_kalshi_ticket(cross, selected_variant="FLOOR90",
                                                                 protected_picks_enabled=True, stake_dollars=5.0)["reasons"])
        exposure = a.check_kalshi_ticket(legs, selected_variant="FLOOR90", protected_picks_enabled=True,
                                         stake_dollars=5.0, exposures={"game": 6.0})
        self.assertIn("game_exposure_cap", exposure["reasons"])

    def test_prot_gate_and_anchor_floor(self):
        untagged = leg(leg_type="player_yes", side="yes", player="P1", ask=0.96, bid=0.94)
        res = a.check_kalshi_ticket([untagged], selected_variant="FLOOR90", protected_picks_enabled=True, stake_dollars=5.0)
        self.assertFalse(res["ok"])
        self.assertIn("player_yes_missing_PROT", res["reasons"])
        anchor = leg(leg_type="player_yes", side="yes", player="P1", ask=0.96, bid=0.94, prot_tag="*PROT", qb=20.0)
        self.assertTrue(a.check_kalshi_ticket([anchor], selected_variant="FLOOR90",
                                              protected_picks_enabled=True, stake_dollars=5.0)["ok"])
        low = leg(leg_type="player_yes", side="yes", player="P2", ask=0.95, bid=0.93, prot_tag="*PROT", qb=20.0)
        res2 = a.check_kalshi_ticket([low], selected_variant="FLOOR90", protected_picks_enabled=True, stake_dollars=5.0)
        self.assertFalse(res2["ok"])
        self.assertIn("leg_fails_selected_variant", res2["reasons"])
        wrong = leg(leg_type="player_yes", side="yes", player="P3", ask=0.96, bid=0.94, prot_tag="*prot", qb=20.0)
        self.assertIn("player_yes_missing_PROT", a.check_kalshi_ticket(
            [wrong], selected_variant="FLOOR90", protected_picks_enabled=True, stake_dollars=5.0)["reasons"])

    def test_booster_and_ladder_status(self):
        b = [leg(game=f"G{i}", kalshi_ticker=f"B{i}", ask=0.87, bid=0.85, spread=0.02, qb=20.0) for i in range(1, 4)]
        self.assertTrue(a.passes_variant(b[0], "BOOSTER"))
        self.assertTrue(a.check_kalshi_ticket(b[:2], selected_variant="FLOOR90", protected_picks_enabled=True, stake_dollars=5.0)["ok"])
        self.assertIn("booster_cap", a.check_kalshi_ticket(b, selected_variant="FLOOR90",
                                                          protected_picks_enabled=True, stake_dollars=5.0)["reasons"])
        dup = a.check_kalshi_ticket([b[0], leg(game="G1", kalshi_ticker="B1x", ask=0.87, bid=0.85, qb=20.0)],
                                    selected_variant="FLOOR90", protected_picks_enabled=True, stake_dollars=5.0)
        self.assertIn("booster_not_independent", dup["reasons"])
        short = a.check_kalshi_ticket([leg(ask=0.95, bid=0.93)], selected_variant="FLOOR90",
                                      protected_picks_enabled=True, stake_dollars=5.0, target_multiplier=100)
        self.assertEqual(short["rung_status"], "RUNG_SHORT")
        self.assertAlmostEqual(short["log_gap"], math.log(100.0 / (1 / 0.95)))
        ok = a.check_kalshi_ticket([leg(ask=0.95, bid=0.93)], selected_variant="FLOOR90",
                                   protected_picks_enabled=True, stake_dollars=5.0, target_multiplier=1)
        self.assertEqual(ok["rung_status"], "RUNG_OK")
        self.assertLess((1 / 0.85) ** 24, 100.0)

    def test_dabble_exact_16_and_caps(self):
        legs = dabble_legs()
        good = a.check_dabble_slip(legs, selected_variant="FLOOR90", stake_dollars=5.0)
        self.assertTrue(good["ok"], good)
        self.assertIn("dabble_legs_not_16", a.check_dabble_slip(legs[:15], selected_variant="FLOOR90", stake_dollars=5.0)["reasons"])
        self.assertIn("dabble_legs_not_16", a.check_dabble_slip(legs + [leg(game="G99")], selected_variant="FLOOR90", stake_dollars=5.0)["reasons"])
        self.assertIn("dabble_start_within_15m", a.check_dabble_slip([{**l, "qb": 10.0} for l in legs],
                                                                    selected_variant="FLOOR90", stake_dollars=5.0)["reasons"])
        crowed = a.check_dabble_slip([leg(game=f"G{i//4}", kalshi_ticker=f"K{i}", team=f"T{i//4}") for i in range(16)],
                                     selected_variant="FLOOR90", stake_dollars=5.0)
        self.assertIn("dabble_game_cap", crowed["reasons"])
        few = a.check_dabble_slip([leg(game=f"G{i%7}", team=f"T{i}") for i in range(16)],
                                  selected_variant="FLOOR90", stake_dollars=5.0)
        self.assertIn("dabble_fewer_than_8_games", few["reasons"])
        cross = [leg(game=f"G{i}", team=f"T{i}") for i in range(16)]
        cross[0]["sport"] = "NFL"
        self.assertIn("cross_sport_slip", a.check_dabble_slip(cross, selected_variant="FLOOR90", stake_dollars=5.0)["reasons"])
        badleg = [leg(game=f"G{i}", team=f"T{i}", leg_type="player_no", player=f"P{i}", ask=0.86, bid=0.84) for i in range(16)]
        self.assertIn("leg_fails_selected_variant", a.check_dabble_slip(badleg, selected_variant="FLOOR90", stake_dollars=5.0)["reasons"])
        self.assertIn("stake_above_ticket_cap", a.check_dabble_slip(legs, selected_variant="FLOOR90", stake_dollars=6.0)["reasons"])
        twolines = [leg(kalshi_ticker="A"), leg(kalshi_ticker="B")] + [leg(game=f"G{i}", kalshi_ticker=f"K{i}") for i in range(2, 16)]
        self.assertIn("dabble_game_line_cap", a.check_dabble_slip(twolines, selected_variant="FLOOR90", stake_dollars=5.0)["reasons"])

    def test_dabble_estimate_and_examples(self):
        rows = [leg(ask=0.95, bid=0.93) for _ in range(16)]
        est = a.estimate_slip(rows)
        self.assertAlmostEqual(est["expected_hits"], 15.04)
        self.assertAlmostEqual(est["p16"], 0.94 ** 16)
        self.assertTrue(est["p16"] <= est["p15plus"] <= 1.0)
        self.assertEqual(a.estimate_slip([])["p16"], 0.0)
        for sport, date, p16 in (("NBA", "2026-12-23", 0.4045), ("NHL", "2026-12-03", 0.3599), ("NCAAB", "2026-12-12", 0.4024)):
            ex = a.build_dabble_slip(self.rows, sport, self.sel[sport]["variant"])
            self.assertIsNotNone(ex)
            self.assertEqual((ex["date"], len(ex["legs"])), (date, 16))
            self.assertTrue(a.check_dabble_slip(ex["legs"], selected_variant=self.sel[sport]["variant"], stake_dollars=5.0)["ok"])
            self.assertAlmostEqual(ex["p16"], p16, places=3)
        for sport in ("NFL", "NCAAF", "MLB"):
            self.assertIsNone(a.build_dabble_slip(self.rows, sport, self.sel[sport]["variant"]))

    def test_ledger_all_variants_no_pooling(self):
        self.assertEqual(len(self.ledger), 96)
        self.assertEqual(len({r["variant"] for r in self.ledger}), 16)
        for s in a.CORE_SPORTS:
            sub = [r for r in self.ledger if r["sport"] == s]
            self.assertEqual(len(sub), 16)
            self.assertEqual(sum(int(r["selected"]) for r in sub), 1)
            self.assertEqual(sum(int(r["selectable"]) for r in sub), 14)
        self.assertNotIn("ALL", {r["sport"] for r in self.ledger})
        self.assertEqual([r for r in self.ledger if r["sport"] == "NFL" and r["variant"] == "PROT_PROXY_95"][0]["test_t_profit"], "n/a")
        self.assertEqual([r for r in self.ledger if r["sport"] == "MLB"][0]["train_n"], 0)

    def test_report_content(self):
        report = a.build_report(self.rows, self.meta, self.sel, self.ledger)
        self.assertTrue(report.startswith("Historical results can only KILL an idea or NOMINATE it for a forward paper test. Nothing goes live without Blaine's approval.\n"))
        for p in ("CLA-817", "50,022", "0 excluded", "MLB has 0 rows", "No promotion", "-0.53",
                  "*PROT", "0.96", "Protected Picks enabled", "TAG_UNVERIFIED", "100x", "250x", "500x", "1000x",
                  "RUNG_SHORT", "RUNG_OK", "exactly 16", "P(16/16)", "SHORT", "SE_max", "0.07",
                  "NO_PROTECTED_ALT_SAME_TIER", "cla817.leg.v1", "cla817.kalshi_ticket.v1", "cla817.dabble_slip.v1",
                  "75%+", "near-perfect", "not demonstrated", "No real out-of-sample edge"):
            self.assertIn(p.lower(), report.lower(), p)
        self.assertNotIn("Equilibrium", report)
        self.assertNotIn("anchors flips", report)

    def test_no_forbidden_imports_or_actions(self):
        src = Path(a.__file__).read_text(encoding="utf-8")
        tree = ast.parse(src)
        imports = set()
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                imports.update(x.name.split(".")[0] for x in n.names)
            elif isinstance(n, ast.ImportFrom) and n.module:
                imports.add(n.module.split(".")[0])
        self.assertTrue(imports.issubset({"__future__", "csv", "gzip", "hashlib", "math", "collections", "pathlib", "typing"}), imports)
        for bad in ("sqlite3", "socket", "urllib", "requests", "subprocess", "master.db", "pm.db",
                    "snapshots.db", "8787", "place_order", "submit_order", "execute_order", "create_order"):
            self.assertNotIn(bad, src)
        self.assertEqual((a.DEFAULT_STAKE_DOLLARS, a.MAX_TICKET_STAKE_DOLLARS), (5.0, 5.0))


if __name__ == "__main__":
    unittest.main()
