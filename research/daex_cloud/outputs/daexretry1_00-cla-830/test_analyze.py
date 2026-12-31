#!/usr/bin/env python3
"""Deterministic tests for CLA-830 failure-mode / post-mortem analysis."""
from __future__ import annotations

import csv
import json
import sys
import unittest
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import analyze  # noqa: E402


def make_row(**kw):
    base = {
        "date": "2026-12-05",
        "sport": "NBA",
        "game": "G1",
        "player": "",
        "team": "HOME",
        "stat_family": "Total",
        "leg_type": "game_total",
        "kalshi_ticker": "KXNBATOTAL-26DEC05G1-220",
        "side": "no",
        "bid": 0.91,
        "ask": 0.92,
        "quote_minutes_before_start": 30.0,
        "outcome_hit": 1,
    }
    base.update(kw)
    base["split"] = analyze.split_of(base["date"])
    base["fee"] = analyze.taker_fee(base["ask"])
    base["profit"] = analyze.net_profit(base["outcome_hit"], base["ask"])
    base["calib"] = base["outcome_hit"] - base["ask"]
    base["mid"] = (base["bid"] + base["ask"]) / 2.0
    base["spread"] = base["ask"] - base["bid"]
    base.setdefault("leg_class", analyze.leg_class(base))
    base.setdefault("b0", analyze.is_b0(base))
    base.setdefault("exclusion_reason", analyze.exclusion_reason(base))
    return base


class TestCLA830(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.path, cls.source = analyze.find_dataset()
        cls.rows, cls.qa = analyze.parse_rows(cls.path)

    def test_dataset_sha_and_qa(self):
        self.assertEqual(analyze.sha256_file(self.path), analyze.EXPECTED_SHA)
        self.assertEqual(self.source, "full_verified")
        self.assertEqual(self.qa["raw_rows"], 50022)
        self.assertEqual(self.qa["kept_rows"], 50022)
        self.assertEqual(self.qa["excluded_rows"], 0)
        self.assertEqual(self.qa["ticker_sport_mismatch_rows"], 0)
        self.assertEqual(self.qa["unsupported_sport_rows"], 0)
        self.assertEqual(self.qa["after_date_cap_rows"], 0)
        self.assertEqual(self.qa["ticker_prefix_conflicts"], {})
        self.assertEqual(self.qa["protected_tag_present_rows"], 0)
        self.assertEqual(self.qa["prot_substring_rows"], 10)
        self.assertNotIn("MLB", self.qa["sport_counts"])

    def test_split_fee_profit(self):
        self.assertEqual(analyze.split_of("2026-09-30"), "train")
        self.assertEqual(analyze.split_of("2026-10-01"), "test")
        self.assertEqual(analyze.split_of("2026-11-30"), "test")
        self.assertEqual(analyze.split_of("2026-12-01"), "holdout")
        self.assertEqual(analyze.split_of("2026-12-26"), "holdout")
        self.assertEqual(analyze.split_of("2026-12-27"), "excluded_after_cap")
        self.assertAlmostEqual(analyze.taker_fee(0.50), 0.0175, places=12)
        self.assertAlmostEqual(analyze.taker_fee(0.92), 0.005152, places=12)
        self.assertAlmostEqual(analyze.net_profit(1, 0.92), 1 - 0.92 - 0.005152, places=12)

    def test_ticker_sport_validation(self):
        self.assertTrue(analyze.ticker_sport_ok("NCAAB", "KXNCAAMBSPREAD-25NOV03BCFAU-BC5"))
        self.assertTrue(analyze.ticker_sport_ok("NCAAF", "KXNCAAFGAME-26AUG27LCNWST-LC"))
        self.assertTrue(analyze.ticker_sport_ok("NHL", "KXNHLPTS-26DEC03CHINSH-NSHROREILLY90-3"))
        self.assertFalse(analyze.ticker_sport_ok("NBA", "KXNFLTOTAL-26DEC03KCLAR-27"))
        self.assertFalse(analyze.ticker_sport_ok("SOCCER", "KXSOCCER-26DEC03A-B"))
        self.assertFalse(
            analyze.ticker_sport_ok("NBA", "KXNBATOTAL-26OCT21CHABKN-196", {"KXNBATOTAL": {"NBA", "NFL"}})
        )

    def test_leg_class(self):
        self.assertEqual(make_row(leg_type="player_yes", side="yes", kalshi_ticker="KXNBAPTS-26DEC05G1-P1-25")["leg_class"], "protected_star_floor_yes")
        self.assertEqual(make_row(leg_type="player_no", side="no", kalshi_ticker="KXNBAPTS-26DEC05G1-P1-25")["leg_class"], "player_no_ceiling")
        self.assertEqual(make_row(leg_type="game_total", side="no")["leg_class"], "tail_total_no_booster")
        self.assertEqual(make_row(leg_type="game_total", side="yes")["leg_class"], "total_floor_yes")
        self.assertEqual(make_row(leg_type="game_team", stat_family="Spread", side="no")["leg_class"], "alt_spread_no_booster")
        self.assertEqual(make_row(leg_type="game_team", stat_family="Spread", side="yes")["leg_class"], "spread_yes")
        self.assertEqual(make_row(leg_type="game_team", stat_family="ML", side="no")["leg_class"], "moneyline_no_booster")
        self.assertEqual(make_row(leg_type="game_team", stat_family="ML", side="yes")["leg_class"], "moneyline_yes")

    def test_b0_and_exclusion_reason(self):
        self.assertTrue(make_row()["b0"])
        self.assertTrue(make_row(ask=0.90, bid=0.89, spread=0.01)["b0"])
        self.assertTrue(make_row(ask=0.95, bid=0.93)["b0"])
        self.assertFalse(make_row(ask=0.89, bid=0.88)["b0"])
        self.assertFalse(make_row(ask=0.92, bid=0.89)["b0"])
        self.assertFalse(make_row(quote_minutes_before_start=9.0)["b0"])
        self.assertFalse(make_row(quote_minutes_before_start=361.0)["b0"])
        self.assertFalse(make_row(leg_type="player_yes", side="yes")["b0"])
        self.assertFalse(make_row(leg_type="player_no", side="no")["b0"])
        self.assertEqual(make_row(leg_type="player_yes", side="yes")["exclusion_reason"], "PROTECTED_STAR_FLOOR_YES_NO_PROT_TAG_OR_ASK_LT_96")
        self.assertEqual(make_row(leg_type="player_no", side="no")["exclusion_reason"], "PLAYER_NO_CEILING_NOT_IN_CLA802_FAMILIES")
        self.assertEqual(make_row(ask=0.85, bid=0.84)["exclusion_reason"], "GAME_LINE_ASK_BELOW_0.90")
        self.assertEqual(make_row(ask=0.92, bid=0.89)["exclusion_reason"], "GAME_LINE_SPREAD_ABOVE_0.02")
        self.assertEqual(make_row(quote_minutes_before_start=400.0)["exclusion_reason"], "GAME_LINE_QUOTE_WINDOW_OUTSIDE_10_360")
        self.assertEqual(make_row()["exclusion_reason"], "B0_INCLUDED")

    def test_cluster_se_and_metrics(self):
        self.assertAlmostEqual(analyze.cluster_se([1.0, 1.0, 0.0, 0.0], ["A", "A", "B", "B"]), 0.5, places=12)
        self.assertAlmostEqual(analyze.cluster_se([1.0, 0.0, 0.0, 0.0], ["A", "A", "B", "C"]), 0.1875, places=12)
        rows = [
            make_row(row_id=0, game="G1", date="2026-12-01", outcome_hit=1, ask=0.90, bid=0.89),
            make_row(row_id=1, game="G1", date="2026-12-01", outcome_hit=0, ask=0.90, bid=0.89),
            make_row(row_id=2, game="G2", date="2026-12-02", outcome_hit=1, ask=0.90, bid=0.89),
            make_row(row_id=3, game="G2", date="2026-12-03", outcome_hit=0, ask=0.90, bid=0.89),
        ]
        m = analyze.metrics(rows)
        self.assertEqual(m["n_legs"], 4)
        self.assertEqual(m["n_games"], 2)
        self.assertEqual(m["n_dates"], 3)
        self.assertAlmostEqual(m["hit_rate"], 0.5)
        self.assertAlmostEqual(m["t_stat_profit"], m["net_profit"] / m["se_profit_max"])
        self.assertEqual(m["misses"], 2)

    def test_train_gate_only(self):
        base = {
            "n_legs": 200, "n_games": 50, "n_dates": 5, "calibration_gap": 0.010,
            "net_profit": 0.001, "t_stat_profit": 1.0, "brier": 0.05,
        }
        self.assertTrue(analyze.passes_train_gate(base))
        for key, val in (("n_legs", 199), ("n_games", 49), ("n_dates", 4),
                         ("calibration_gap", 0.009), ("net_profit", 0.0),
                         ("t_stat_profit", 0.99), ("calibration_gap", None)):
            bad = dict(base)
            bad[key] = val
            self.assertFalse(analyze.passes_train_gate(bad), (key, val))

    def test_slip_builder_caps_and_short(self):
        cands = []
        rid = 0
        # 10 games, 3 legs each = 30 candidates, all same ask/mid
        for g in range(10):
            for k in range(3):
                rid += 1
                rows = [make_row(
                    row_id=rid, game=f"G{g}", kalshi_ticker=f"KXNBATOTAL-26DEC05G{g}-{k+220}",
                    ask=0.92, bid=0.91, outcome_hit=1 if (rid % 5) else 0,
                )]
                cands.extend(rows)
        slip = analyze.slip_from_candidates(cands, "NBA", "2026-12-05", "holdout", "TEST_CAP2", 2)
        self.assertIsNotNone(slip)
        self.assertEqual(slip["n_legs"], 16)
        self.assertLessEqual(slip["max_legs_in_one_game"], 2)
        # cap1 uses 16 distinct games, impossible here -> None (SHORT)
        self.assertIsNone(analyze.slip_from_candidates(cands, "NBA", "2026-12-05", "holdout", "TEST_CAP1", 1))
        # deterministic regardless of input order
        rev = list(reversed(cands))
        slip2 = analyze.slip_from_candidates(rev, "NBA", "2026-12-05", "holdout", "TEST_CAP2", 2)
        self.assertEqual(slip["leg_row_ids"], slip2["leg_row_ids"])
        self.assertAlmostEqual(slip["fee_efficiency"], (0.92 / (0.92 + analyze.taker_fee(0.92))) ** 16, places=12)

    def test_compare_sets_counterfactual_counts(self):
        base = [
            make_row(row_id=1, outcome_hit=0),
            make_row(row_id=2, outcome_hit=1),
            make_row(row_id=3, outcome_hit=0),
        ]
        var = [base[1], base[2], make_row(row_id=4, outcome_hit=1)]
        cmp = analyze.compare_sets(var, base)
        self.assertEqual(cmp["added_legs"], 1)
        self.assertEqual(cmp["added_winners"], 1)
        self.assertEqual(cmp["added_losers"], 0)
        self.assertEqual(cmp["removed_legs"], 1)
        self.assertEqual(cmp["removed_losers"], 1)
        self.assertEqual(cmp["removed_winners"], 0)

    def test_pair_independence_categories(self):
        rows = [
            make_row(row_id=1, game="G1", side="no", outcome_hit=1, ask=0.90, bid=0.89, date="2026-12-05"),
            make_row(row_id=2, game="G1", side="no", outcome_hit=1, ask=0.90, bid=0.89, date="2026-12-05"),
            make_row(row_id=3, game="G1", side="yes", outcome_hit=0, ask=0.90, bid=0.89, date="2026-12-05"),
            make_row(row_id=4, game="G2", side="no", outcome_hit=0, ask=0.90, bid=0.89, date="2026-12-05"),
            make_row(row_id=5, game="G2", side="yes", outcome_hit=1, ask=0.90, bid=0.89, date="2026-12-05"),
        ]
        for r in rows:
            r["leg_type"] = "game_total"
            r["stat_family"] = "Total"
            r["b0"] = True
            r["leg_class"] = analyze.leg_class(r)
            r["fee"] = analyze.taker_fee(r["ask"])
            r["profit"] = analyze.net_profit(r["outcome_hit"], r["ask"])
            r["calib"] = r["outcome_hit"] - r["ask"]
            r["mid"] = (r["bid"] + r["ask"]) / 2
            r["spread"] = r["ask"] - r["bid"]
        pairs = analyze.pair_independence(rows)
        self.assertEqual(len(pairs), 1)
        p = pairs[0]
        self.assertEqual(p["same_all_pairs"], 4)  # C(3,2) + C(2,2)
        self.assertEqual(p["same_no_no_pairs"], 1)
        self.assertEqual(p["same_yes_yes_pairs"], 0)
        self.assertEqual(p["same_mixed_pairs"], 3)
        self.assertEqual(p["same_no_no_joint_hit_rate"], 1.0)
        self.assertIn("cross_all_pairs", p)
        self.assertEqual(p["cross_all_pairs"], p["cross_no_no_pairs"] + p["cross_yes_yes_pairs"] + p["cross_mixed_pairs"])

    def test_postmortem_audit_findings(self):
        audit = {r["metric"]: r["value"] for r in analyze.postmortem_audit(self.rows, self.qa)}
        self.assertEqual(audit["protected_tag_present_rows"], 0)
        self.assertEqual(audit["game_line_rows_missing_player"], audit["game_line_rows"])
        self.assertEqual(audit["b0_rows_missing_player_share"], 1.0)
        self.assertEqual(audit["float_2c_mid_ticks_total"], 80)
        self.assertEqual(audit["float_2c_mid_ticks_missed_by_float_ge_0.02"], 15)
        self.assertEqual(audit["integer_half_cent_2c_misses"], 0)
        self.assertEqual(audit["b0_rows_missing_player"], 13194)
        self.assertEqual(audit["b0_rows_missing_team"], 11246)
        self.assertEqual(audit["ticket_level_exports_present"], 0)
        self.assertGreater(audit["b0_same_game_pairs"], 0)

    def test_generated_artifacts_and_selection(self):
        for name in ("variant_ledger.csv", "failure_modes.csv", "dabble_slips.csv",
                     "pair_independence.csv", "combo_efficiency.csv",
                     "postmortem_audit.csv", "summary.json", "report.md"):
            self.assertTrue((HERE / name).is_file(), name)
        with (HERE / "variant_ledger.csv").open(encoding="utf-8", newline="") as f:
            ledger = list(csv.DictReader(f))
        self.assertEqual(list(ledger[0].keys()), analyze.LEDGER_FIELDS)
        self.assertEqual({r["scope"] for r in ledger}, {"leg_rule", "dabble16_slip"})
        leg_rows = [r for r in ledger if r["scope"] == "leg_rule"]
        # every predeclared leg variant x 6 sports x 3 splits
        self.assertEqual(len(leg_rows), len(analyze.build_leg_variants()) * 6 * 3)
        by_variant = Counter((r["sport"], r["variant"]) for r in leg_rows)
        self.assertTrue(all(v == 3 for v in by_variant.values()))
        selected = sorted({(r["sport"], r["variant"]) for r in ledger if r["selected_train"] == "True"})
        self.assertEqual(selected, [("NCAAB", "F_TIGHT_SPREAD_1C"), ("NCAAF", "F_NO_TOTAL_YES")])
        lk = {(r["sport"], r["variant"], r["split"]): r for r in leg_rows}
        # NCAAB train-selected fix: improves test/calibration but fails holdout after fee
        self.assertGreater(float(lk[("NCAAB", "F_TIGHT_SPREAD_1C", "test")]["net_profit"]), 0.0)
        self.assertLess(float(lk[("NCAAB", "F_TIGHT_SPREAD_1C", "holdout")]["net_profit"]), 0.0)
        # NCAAF train-selected fix fails test; no holdout rows
        self.assertLess(float(lk[("NCAAF", "F_NO_TOTAL_YES", "test")]["net_profit"]), 0.0)
        self.assertEqual(lk[("NCAAF", "F_NO_TOTAL_YES", "holdout")]["n_legs"], "0")
        # NBA/NHL/MLB no train rows, NFL insufficient games/dates
        with (HERE / "summary.json").open(encoding="utf-8") as f:
            s = json.load(f)
        for sport in ("NBA", "NHL", "MLB"):
            self.assertIsNone(s["leg_selection"][sport]["selected_train"])
            self.assertEqual(s["split_counts"][sport]["train"]["n"], 0)
        self.assertIsNone(s["leg_selection"]["NFL"]["selected_train"])
        self.assertLess(s["leg_selection"]["NFL"]["train_games"], analyze.MIN_TRAIN_GAMES)
        # Slip cap3 NBA adds full slips vs cap2 but stays negative EV
        slips = s["slip_summaries"]
        def find(sp, v, spl):
            return next(x for x in slips if x["sport"] == sp and x["variant"] == v and x["split"] == spl)
        self.assertGreater(find("NBA", "D_CAP3", "test")["n_slips"], find("NBA", "D_CAP2", "test")["n_slips"])
        self.assertLess(find("NBA", "D_CAP3", "test")["slip_profit_per_dollar"], 0.0)
        # NCAAB tight-spread fix improves holdout slip hit rate and EV vs cap2
        self.assertGreater(find("NCAAB", "D_CAP2_TIGHT", "holdout")["slip_hit_rate"],
                           find("NCAAB", "D_CAP2", "holdout")["slip_hit_rate"])
        self.assertGreater(find("NCAAB", "D_CAP2_TIGHT", "holdout")["slip_profit_per_dollar"],
                           find("NCAAB", "D_CAP2", "holdout")["slip_profit_per_dollar"])
        self.assertLess(find("NCAAB", "D_CAP2_TIGHT", "holdout")["slip_profit_per_dollar"], 0.0)

    def test_report_first_line_and_content(self):
        report = (HERE / "report.md").read_text(encoding="utf-8")
        first = report.splitlines()[0]
        self.assertEqual(
            first,
            "historical results can only KILL an idea or NOMINATE it for a forward paper test. Nothing goes live without Blaine's approval.",
        )
        self.assertIn("two-sided", report.lower())
        self.assertIn("protected star floor", report.lower())
        self.assertIn("right-tail breakout", report.lower())
        self.assertIn("Dabble", report)
        self.assertIn("100x", report)
        self.assertIn("250x", report)
        self.assertIn("500x", report)
        self.assertIn("1000x", report)
        self.assertIn("post-mortem", report.lower())


if __name__ == "__main__":
    unittest.main()
