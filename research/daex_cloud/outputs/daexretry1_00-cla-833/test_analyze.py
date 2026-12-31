#!/usr/bin/env python3
"""Deterministic tests for CLA-833 CLA-801 follow-through analysis."""
from __future__ import annotations

import csv
import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import analyze  # noqa: E402


def make_row(**kw):
    base = {
        "date": "2026-12-05", "sport": "NBA", "game": "G1", "player": "",
        "team": "HOME", "stat_family": "Total", "leg_type": "game_total",
        "kalshi_ticker": "KXNBATOTAL-26DEC05G1-220", "side": "no", "bid": 0.88,
        "ask": 0.92, "quote_minutes_before_start": 120.0, "outcome_hit": 1,
    }
    base.update(kw)
    base["split"] = analyze.split_of(base["date"])
    base["fee"] = analyze.taker_fee(base["ask"])
    base["profit"] = analyze.net_profit(base["outcome_hit"], base["ask"])
    base["calib"] = base["outcome_hit"] - base["ask"]
    base["mid"] = (base["bid"] + base["ask"]) / 2.0
    base["spread"] = base["ask"] - base["bid"]
    base.setdefault("leg_class", analyze.leg_class(base))
    base.setdefault("g0", analyze.is_g0(base))
    base.setdefault("exclusion_reason", analyze.exclusion_reason(base))
    return base


class TestCLA833(unittest.TestCase):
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

    def test_splits_fee_profit(self):
        self.assertEqual(analyze.split_of("2026-09-30"), "train")
        self.assertEqual(analyze.split_of("2026-10-01"), "test")
        self.assertEqual(analyze.split_of("2026-11-30"), "test")
        self.assertEqual(analyze.split_of("2026-12-01"), "holdout")
        self.assertEqual(analyze.split_of("2026-12-26"), "holdout")
        self.assertEqual(analyze.split_of("2026-12-27"), "excluded_after_cap")
        self.assertAlmostEqual(analyze.taker_fee(0.50), 0.0175, places=12)
        self.assertAlmostEqual(analyze.taker_fee(0.92), 0.005152, places=12)
        self.assertAlmostEqual(analyze.net_profit(1, 0.92), 1 - 0.92 - 0.005152, places=12)

    def test_ticker_and_g0(self):
        self.assertTrue(analyze.ticker_sport_ok("NCAAB", "KXNCAAMBSPREAD-25NOV03BCFAU-BC5"))
        self.assertFalse(analyze.ticker_sport_ok("NBA", "KXNFLTOTAL-26DEC03KCLAR-27"))
        self.assertFalse(analyze.ticker_sport_ok("SOCCER", "KXSOCCER-26DEC03A-B"))
        self.assertTrue(make_row()["g0"])
        self.assertTrue(make_row(ask=0.90, bid=0.86, spread=0.04)["g0"])
        self.assertTrue(make_row(ask=0.95, bid=0.87)["g0"])  # width 8c allowed by G0
        self.assertFalse(make_row(ask=0.89, bid=0.85)["g0"])
        self.assertFalse(make_row(ask=0.92, bid=0.83)["g0"])  # width 9c
        self.assertFalse(make_row(quote_minutes_before_start=19.0)["g0"])
        self.assertFalse(make_row(leg_type="player_yes", side="yes")["g0"])
        self.assertFalse(make_row(leg_type="player_no", side="no")["g0"])
        self.assertEqual(make_row(leg_type="player_yes", side="yes")["exclusion_reason"], "PROTECTED_STAR_FLOOR_YES_NO_PROT_TAG_OR_ASK_LT_96")
        self.assertEqual(make_row(leg_type="player_no", side="no")["exclusion_reason"], "PLAYER_NO_CEILING_BLOCKED_BY_CLA801")
        self.assertEqual(make_row(ask=0.89, bid=0.85)["exclusion_reason"], "GAME_LINE_ASK_BELOW_0.90")
        self.assertEqual(make_row(ask=0.92, bid=0.83)["exclusion_reason"], "GAME_LINE_WIDTH_ABOVE_0.08")
        self.assertEqual(make_row(quote_minutes_before_start=19.0)["exclusion_reason"], "GAME_LINE_IN_PLAY_OR_T20")

    def test_price_gate_rules_and_boundaries(self):
        r = analyze.price_gate(0.92, 0.88, floor=0.90, kind="game_total")
        self.assertEqual(r["verdict"], "ELIGIBLE")
        self.assertEqual(r["block"], [])
        # ask floor / width / ask cap
        self.assertIn("B_ASK_BELOW_FLOOR", analyze.price_gate(0.89, 0.85, floor=0.90)["block"])
        self.assertIn("B_WIDE_GT8C", analyze.price_gate(0.92, 0.83, floor=0.90)["block"])
        self.assertNotIn("B_WIDE_GT8C", analyze.price_gate(0.92, 0.84, floor=0.90)["block"])
        self.assertIn("B_ASK_GT99", analyze.price_gate(0.995, 0.985, floor=0.90)["block"])
        # mid below floor demotes
        r = analyze.price_gate(0.899, 0.880, floor=0.90)
        self.assertEqual(r["verdict"], "BLOCK")  # ask<floor blocks first
        r = analyze.price_gate(0.90, 0.88, floor=0.90)  # mid .89 < .90
        self.assertEqual(r["verdict"], "DEMOTE")
        # player_yes *PROT 96c/4c
        r = analyze.price_gate(0.96, 0.92, floor=0.90, kind="player_yes", has_prot=True)
        self.assertEqual(r["verdict"], "ELIGIBLE")
        r = analyze.price_gate(0.959, 0.92, floor=0.90, kind="player_yes", has_prot=True)
        self.assertIn("B_PROT_YES_LT96_OR_GT4C", r["block"])
        r = analyze.price_gate(0.97, 0.92, floor=0.90, kind="player_yes", has_prot=True)  # width 5c
        self.assertIn("B_PROT_YES_LT96_OR_GT4C", r["block"])
        r = analyze.price_gate(0.97, 0.93, floor=0.90, kind="player_yes", has_prot=True)  # width 4c
        self.assertNotIn("B_PROT_YES_LT96_OR_GT4C", r["block"])
        self.assertIn("B_YES_PROP_NOT_PROT", analyze.price_gate(0.97, 0.93, kind="player_yes", has_prot=False)["block"])
        self.assertIn("B_PLAYER_NO_CEILING", analyze.price_gate(0.92, 0.89, kind="player_no", side="no")["block"])

    def test_prot_width_requote(self):
        self.assertTrue(analyze.prot_width_requote(0.97, 0.05))
        self.assertTrue(analyze.prot_width_requote(0.96, 0.041))
        self.assertTrue(analyze.prot_width_requote(0.99, 0.08))
        self.assertFalse(analyze.prot_width_requote(0.95, 0.05))
        self.assertFalse(analyze.prot_width_requote(0.97, 0.04))
        self.assertFalse(analyze.prot_width_requote(0.97, 0.081))
        self.assertFalse(analyze.prot_width_requote(1.00, 0.05))

    def test_injury_normalization_and_hold(self):
        for clear in (None, "", "Not listed", "Active", " active "):
            self.assertEqual(analyze.normalize_injury_status(clear), "CLEAR")
            self.assertEqual(analyze.injury_hold(clear), [])
        self.assertIn("H_INJURY_LISTED", analyze.injury_hold("Out"))
        self.assertIn("H_INJURY_LISTED", analyze.injury_hold("Day-To-Day"))
        # label change only at placement; Active/null normalize CLEAR
        self.assertEqual(analyze.injury_hold("Active", None, stage="place"), [])
        self.assertIn("H_INJURY_CHANGED", analyze.injury_hold("Out", "Active", stage="place"))
        self.assertNotIn("H_INJURY_CHANGED", analyze.injury_hold("Out", "Active", stage="build"))

    def test_staleness_and_early_regate(self):
        self.assertFalse(analyze.quote_stale(None, "build"))
        self.assertTrue(analyze.quote_stale(None, "place"))
        self.assertFalse(analyze.quote_stale(20.0, "place"))
        self.assertTrue(analyze.quote_stale(20.1, "place"))
        self.assertFalse(analyze.sharp_stale(40.0))
        self.assertTrue(analyze.sharp_stale(40.1))
        self.assertTrue(analyze.sharp_stale(None))
        self.assertFalse(analyze.early_build_requires_regate(8.0))
        self.assertTrue(analyze.early_build_requires_regate(8.01))

    def test_rung_check(self):
        self.assertTrue(analyze.rung_check(220.0, 250.0, 220.0)["feasible"])
        self.assertFalse(analyze.rung_check(219.9, 250.0, 220.0)["feasible"])
        self.assertEqual(analyze.rung_check(10.0, 20.0, 220.0)["code"], "RUNG_INFEASIBLE")
        self.assertFalse(analyze.rung_check(1000.0, 1000.0, None)["feasible"])

    def test_poisson_binomial(self):
        probs = analyze.poisson_binomial_probs([0.9, 0.8])
        self.assertEqual(len(probs), 3)
        self.assertAlmostEqual(probs[0], 0.72, places=12)
        self.assertAlmostEqual(probs[1], 0.26, places=12)
        self.assertAlmostEqual(probs[2], 0.02, places=12)
        self.assertAlmostEqual(sum(probs), 1.0, places=12)
        one = analyze.poisson_binomial_probs([0.95] * 16)
        self.assertAlmostEqual(one[0], 0.95 ** 16, places=12)
        self.assertAlmostEqual(sum(one[:2]), 0.95 ** 16 + 16 * 0.95 ** 15 * 0.05, places=12)

    def test_train_gate_and_cluster_metrics(self):
        base = {"n_legs": 200, "n_games": 50, "n_dates": 5, "calibration_gap": 0.010,
                "net_profit": 0.001, "t_stat_profit": 1.0, "brier": 0.05}
        self.assertTrue(analyze.passes_train_gate(base))
        for k, v in (("n_legs", 199), ("n_games", 49), ("n_dates", 4),
                     ("calibration_gap", 0.009), ("net_profit", 0.0), ("t_stat_profit", 0.99),
                     ("calibration_gap", None)):
            b = dict(base)
            b[k] = v
            self.assertFalse(analyze.passes_train_gate(b), (k, v))
        self.assertAlmostEqual(analyze.cluster_se([1.0, 1.0, 0.0, 0.0], ["A", "A", "B", "B"]), 0.5, places=12)
        rows = [
            make_row(row_id=0, game="G1", date="2026-12-01", outcome_hit=1, ask=0.90, bid=0.86),
            make_row(row_id=1, game="G1", date="2026-12-01", outcome_hit=0, ask=0.90, bid=0.86),
            make_row(row_id=2, game="G2", date="2026-12-02", outcome_hit=1, ask=0.90, bid=0.86),
            make_row(row_id=3, game="G2", date="2026-12-03", outcome_hit=0, ask=0.90, bid=0.86),
        ]
        m = analyze.metrics(rows)
        self.assertEqual((m["n_legs"], m["n_games"], m["n_dates"]), (4, 2, 3))
        self.assertAlmostEqual(m["t_stat_profit"], m["net_profit"] / m["se_profit_max"], places=12)

    def test_slip_builder_r3_cap_and_determinism(self):
        cands = []
        rid = 0
        for g in range(8):
            for p in range(3):
                rid += 1
                cands.append(make_row(
                    row_id=rid, game=f"G{g}", player=f"P{p}", leg_type="player_no", side="no",
                    kalshi_ticker=f"KXNBAPTS-26DEC05G{g}-P{p}-25", ask=0.92, bid=0.89,
                    outcome_hit=1 if rid % 5 else 0,
                ))
        slip = analyze.slip_from_candidates(cands, "NBA", "2026-12-05", "holdout", "T", 2)
        self.assertIsNotNone(slip)
        self.assertEqual(slip["n_legs"], 16)
        self.assertLessEqual(slip["max_legs_in_one_game"], 2)
        ids = [int(x) for x in slip["leg_row_ids"].split(",")]
        # one prop per (game, player) under R3
        keys = [(next(r for r in cands if r["row_id"] == i)["game"],
                 next(r for r in cands if r["row_id"] == i)["player"]) for i in ids]
        self.assertEqual(len(keys), len(set(keys)))
        # determinism
        slip2 = analyze.slip_from_candidates(list(reversed(cands)), "NBA", "2026-12-05", "holdout", "T", 2)
        self.assertEqual(slip["leg_row_ids"], slip2["leg_row_ids"])
        # only 8 players/games; cap 1 gives 8 < 16 -> SHORT
        self.assertIsNone(analyze.slip_from_candidates(cands, "NBA", "2026-12-05", "holdout", "T", 1))
        self.assertAlmostEqual(slip["fee_efficiency"], (0.92 / (0.92 + analyze.taker_fee(0.92))) ** 16, places=12)

    def test_compare_sets(self):
        base = [make_row(row_id=1, outcome_hit=0), make_row(row_id=2, outcome_hit=1),
                make_row(row_id=3, outcome_hit=0)]
        var = [base[1], base[2], make_row(row_id=4, outcome_hit=1)]
        cmp = analyze.compare_sets(var, base)
        self.assertEqual((cmp["added_legs"], cmp["added_winners"], cmp["added_losers"]), (1, 1, 0))
        self.assertEqual((cmp["removed_legs"], cmp["removed_winners"], cmp["removed_losers"]), (1, 0, 1))

    def test_pair_independence(self):
        rows = [
            make_row(row_id=1, game="G1", side="no", outcome_hit=1, ask=0.90, bid=0.87, date="2026-12-05"),
            make_row(row_id=2, game="G1", side="no", outcome_hit=1, ask=0.90, bid=0.87, date="2026-12-05"),
            make_row(row_id=3, game="G1", side="yes", outcome_hit=0, ask=0.90, bid=0.87, date="2026-12-05"),
            make_row(row_id=4, game="G2", side="no", outcome_hit=0, ask=0.90, bid=0.87, date="2026-12-05"),
            make_row(row_id=5, game="G2", side="yes", outcome_hit=1, ask=0.90, bid=0.87, date="2026-12-05"),
        ]
        pairs = analyze.pair_independence(rows)
        self.assertEqual(len(pairs), 1)
        p = pairs[0]
        self.assertEqual(p["same_all_pairs"], 4)
        self.assertEqual(p["same_no_no_pairs"], 1)
        self.assertEqual(p["same_yes_yes_pairs"], 0)
        self.assertEqual(p["same_mixed_pairs"], 3)
        self.assertEqual(p["same_no_no_joint"], 1.0)
        self.assertEqual(p["same_player_pairs"], 0)

    def test_audit_findings(self):
        out = {r["metric"]: r["value"] for r in analyze.postmortem_audit(self.rows, self.qa)}
        self.assertEqual(out["protected_tag_present_rows"], 0)
        self.assertEqual(out["player_yes_rows"], 2620)
        self.assertEqual(out["player_yes_width_le4c_rows"], 2468)
        self.assertEqual(out["player_yes_width_gt4c_rows"], 152)
        self.assertEqual(out["player_yes_ask_ge96_rows"], 0)
        self.assertEqual(out["player_no_rows"], 9951)
        self.assertEqual(out["early_lead_gt480_rows"], 1198)
        self.assertEqual(out["late_lead_lt20_rows"], 9001)
        self.assertEqual(out["g0_rows"], 18002)
        self.assertEqual(out["g0_rows_missing_player"], 18002)
        self.assertEqual(out["g0_rows_missing_team"], 16026)
        self.assertEqual(out["float_2c_mid_ticks_total"], 80)
        self.assertEqual(out["float_2c_mid_ticks_missed"], 15)
        self.assertEqual(out["integer_half_cent_misses"], 0)
        self.assertEqual(out["injury_label_fields_present"], 0)
        self.assertEqual(out["quote_ts_fields_present"], 0)
        self.assertEqual(out["sharp_age_fields_present"], 0)
        self.assertEqual(out["ticket_level_exports_present"], 0)
        self.assertEqual(out["player_prop_unit_max_rows_same_player"], 12)
        self.assertEqual(out["player_prop_units_with_gt1_rows"], 2475)

    def test_artifacts_and_selection(self):
        for name in ("variant_ledger.csv", "failure_modes.csv", "dabble_slips.csv",
                     "pair_independence.csv", "ladder_worked_examples.csv", "postmortem_audit.csv",
                     "pass3_rule_table.csv", "shadow_schema.json", "summary.json", "report.md"):
            self.assertTrue((HERE / name).is_file(), name)
        with (HERE / "variant_ledger.csv").open(encoding="utf-8", newline="") as f:
            ledger = list(csv.DictReader(f))
        self.assertEqual(list(ledger[0].keys()), analyze.LEDGER_FIELDS)
        self.assertEqual({r["scope"] for r in ledger}, {"leg_rule", "dabble16_slip"})
        leg_rows = [r for r in ledger if r["scope"] == "leg_rule"]
        slip_rows = [r for r in ledger if r["scope"] == "dabble16_slip"]
        self.assertEqual(len(leg_rows), len(analyze.build_leg_variants()) * 6 * 3)
        self.assertEqual(len(slip_rows), len(analyze.build_slip_variants()) * 6 * 3)
        selected = sorted({(r["sport"], r["variant"]) for r in ledger if r["selected_train"] == "True"})
        self.assertEqual(selected, [("NCAAB", "G_NO_WIDTH1"), ("NCAAF", "G_ASK_LE_93")])
        lk = {(r["sport"], r["variant"], r["split"]): r for r in leg_rows}
        self.assertGreater(float(lk[("NCAAB", "G_NO_WIDTH1", "test")]["net_profit"]), 0.0)
        self.assertLess(float(lk[("NCAAB", "G_NO_WIDTH1", "holdout")]["net_profit"]), 0.0)
        self.assertLess(float(lk[("NCAAF", "G_ASK_LE_93", "test")]["net_profit"]), 0.0)
        self.assertEqual(lk[("NCAAF", "G_ASK_LE_93", "holdout")]["n_legs"], "0")
        with (HERE / "summary.json").open(encoding="utf-8") as f:
            s = json.load(f)
        for sport in ("NBA", "NHL", "MLB"):
            self.assertIsNone(s["leg_selection"][sport]["selected_train"])
            self.assertEqual(s["split_counts"][sport]["train"]["n"], 0)
        self.assertIsNone(s["leg_selection"]["NFL"]["selected_train"])
        self.assertLess(s["leg_selection"]["NFL"]["train_games"], analyze.MIN_TRAIN_GAMES)
        with (HERE / "ladder_worked_examples.csv").open(encoding="utf-8", newline="") as f:
            ladder = list(csv.DictReader(f))
        self.assertEqual(len(ladder), 6 * 5)
        self.assertEqual({r["sport"] for r in ladder}, set(analyze.CORE))
        self.assertEqual({r["tier"] for r in ladder}, {"50", "100", "250", "500", "1000"})
        with (HERE / "shadow_schema.json").open(encoding="utf-8") as f:
            schema = json.load(f)
        self.assertEqual(schema["properties"]["schema"]["const"], "cla801gate.postmortem.v1")
        self.assertEqual(schema["properties"]["protected_picks_enabled"]["const"], True)
        self.assertEqual(schema["properties"]["auto_cashout_enabled"]["const"], False)
        ss = s["slip_summaries"]
        def find(sp, v, spl):
            return next(x for x in ss if x["sport"] == sp and x["variant"] == v and x["split"] == spl)
        self.assertGreater(find("NBA", "D_CAP2_NO_WIDTH2", "test")["slip_hit_rate"],
                           find("NBA", "D_CAP2_G0", "test")["slip_hit_rate"])
        self.assertGreater(find("NBA", "D_CAP2_NO_WIDTH2", "test")["slip_profit_per_dollar"],
                           find("NBA", "D_CAP2_G0", "test")["slip_profit_per_dollar"])
        self.assertLess(find("NBA", "D_CAP2_NO_WIDTH2", "holdout")["slip_profit_per_dollar"], 0.0)
        self.assertGreater(find("NCAAB", "D_CAP2_WIDTH2", "test")["slip_hit_rate"],
                           find("NCAAB", "D_CAP2_G0", "test")["slip_hit_rate"])
        self.assertGreater(find("NCAAF", "D_CAP2_NO_ONLY", "test")["slip_hit_rate"],
                           find("NCAAF", "D_CAP2_G0", "test")["slip_hit_rate"])

    def test_report_first_line_and_topics(self):
        report = (HERE / "report.md").read_text(encoding="utf-8")
        self.assertEqual(
            report.splitlines()[0],
            "historical results can only KILL an idea or NOMINATE it for a forward paper test. Nothing goes live without Blaine's approval.",
        )
        low = report.lower()
        for term in ("protected star floor", "right-tail breakout", "tail-total", "dabble",
                     "16", "100x", "250x", "500x", "1000x", "50x", "rung_infeasible",
                     "s2", "s3", "quote age", "r3", "width", "shadow", "promotion",
                     "risks", "recommended next tests", "post-mortem", "audit"):
            self.assertIn(term, low)


if __name__ == "__main__":
    unittest.main()
