"""Deterministic tests for daexretry1_00-cla-823."""

from __future__ import annotations

import collections
import csv
import math
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import analyze  # noqa: E402

EXPECTED_FIRST_LINE = (
    "historical results can only KILL an idea or NOMINATE it for a forward "
    "paper test. Nothing goes live without Blaine's approval."
)


def _raw_row(**overrides):
    row = {
        "date": "2026-10-25", "sport": "NHL",
        "game": "NHL:26OCT25EDMTOR", "player": "", "team": "EDM",
        "stat_family": "Spread", "leg_type": "game_team",
        "kalshi_ticker": "KXNHLSPREAD-26OCT25EDMTOR-EDM1",
        "side": "no", "bid": "0.88", "ask": "0.90",
        "quote_minutes_before_start": "90", "outcome_hit": "1",
    }
    row.update(overrides)
    return row


def _eval_row(**overrides):
    row = {
        "date": "2026-10-25", "sport": "NHL", "game": "G1",
        "player": "", "team": "EDM", "stat_family": "Spread",
        "leg_type": "game_team", "kalshi_ticker": "T1",
        "ticker_token": "SPREAD", "side": "yes",
        "is_player": 0, "is_yes_prop": 0, "is_no_prop": 0, "is_game": 1,
        "ask": 0.90, "bid": 0.88, "mid": 0.89,
        "fee": 0.07 * 0.90 * 0.10, "spread": 0.02,
        "quote_minutes": 60.0, "outcome_hit": 1,
        "profit": 1 - 0.90 - 0.07 * 0.90 * 0.10, "split": "test",
        "_order": 0,
    }
    row.update(overrides)
    return row


class AnalyzeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.summary = analyze.analyze()
        cls.ledger_path = os.path.join(HERE, "variant_ledger.csv")
        cls.report_path = os.path.join(HERE, "report.md")
        with open(cls.ledger_path, "r", encoding="utf-8", newline="") as fh:
            cls.ledger = list(csv.DictReader(fh))
        with open(cls.report_path, "r", encoding="utf-8", newline="") as fh:
            cls.report = fh.read()
        cls.by_id = {r["variant_id"]: r for r in cls.ledger}

    def test_helpers_filter_cluster_duplicate_verdict_and_dabble(self):
        for tok in ("GAME", "SPREAD", "TOTAL", "PASSYDS", "REC", "RSHYDS",
                    "PTS", "3PT", "AST", "REB"):
            self.assertTrue(analyze.TICKER_RE["NHL"].match(
                f"KXNHL{tok}-26OCT25EDMTOR-X"))
            self.assertTrue(analyze.TICKER_RE["NBA"].match(
                f"KXNBA{tok}-26OCT25EDMTOR-X"))
        self.assertFalse(analyze.TICKER_RE["NFL"].match(
            "KXNFLRECYDS-26OCT25EDMTOR-X"))
        self.assertFalse(analyze.TICKER_RE["NHL"].match(
            "KXNBATOTAL-26OCT25EDMTOR-X"))
        self.assertEqual(analyze.assign_split("2026-09-30"), "train")
        self.assertEqual(analyze.assign_split("2026-10-01"), "test")
        self.assertEqual(analyze.assign_split("2026-11-30"), "test")
        self.assertEqual(analyze.assign_split("2026-12-01"), "holdout")
        self.assertEqual(analyze.assign_split("2026-12-26"), "holdout")
        self.assertIsNone(analyze.assign_split("2026-12-27"))

        raw = [
            _raw_row(),
            _raw_row(
                kalshi_ticker="KXNHLTOTAL-26DEC01EDMTOR-6",
                date="2026-12-01", game="NHL:26DEC01EDMTOR",
                stat_family="Total", leg_type="game_total", side="no",
                bid="0.90", ask="0.92", outcome_hit="0",
            ),
            _raw_row(kalshi_ticker="KXNHLBAD-26OCT25EDMTOR-X"),
            _raw_row(kalshi_ticker="KXNHLRECYDS-26OCT25EDMTOR-40"),
            _raw_row(kalshi_ticker="KXNHLTOTAL-26OCT25EDMTOR-7",
                     date="2026-12-27"),
            _raw_row(kalshi_ticker="KXNHLTOTAL-26OCT25EDMTOR-8",
                     ask="0.849"),
            _raw_row(kalshi_ticker="KXNHLTOTAL-26OCT25EDMTOR-9",
                     side="maybe"),
            _raw_row(kalshi_ticker="KXNHLTOTAL-26OCT25EDMTOR-10",
                     quote_minutes_before_start="abc"),
            _raw_row(kalshi_ticker="KXNHLTOTAL-26OCT25EDMTOR-11",
                     outcome_hit="2"),
            _raw_row(kalshi_ticker="KXNHLTOTAL-26OCT25EDMTOR-12",
                     sport="NBA"),
        ]
        rows, meta = analyze.parse_sport_rows(raw, "NHL")
        self.assertEqual(meta["raw_sport_rows"], 10)
        self.assertEqual(meta["ticker_valid_rows"], 8)
        self.assertEqual(meta["ticker_mismatch_count"], 2)
        self.assertEqual(meta["parsed_used_rows"], 2)
        self.assertEqual(meta["discarded_counts"], {
            "ticker_mismatch": 2, "date_after_2026_12_26": 1,
            "ask_outside_0.85_0.95": 1, "invalid_side": 1,
            "invalid_numeric": 1, "invalid_value": 1, "wrong_sport": 1,
        })
        first = [r for r in rows if r["stat_family"] == "Spread"][0]
        self.assertAlmostEqual(first["fee"], 0.07 * 0.90 * 0.10)
        self.assertEqual((first["split"], first["is_game"]), ("test", 1))
        second = [r for r in rows if r["stat_family"] == "Total"][0]
        self.assertEqual(second["split"], "holdout")

        self.assertIsNone(analyze.cluster_robust_se([], []))
        self.assertIsNone(analyze.cluster_robust_se([1.0], ["g"]))
        self.assertAlmostEqual(
            analyze.cluster_robust_se([1.0, 1.0, 3.0, 3.0],
                                      ["a", "a", "b", "b"]), 1.0)
        self.assertAlmostEqual(analyze.naive_se([1.0, 3.0]), 1.0)
        dup = analyze.duplicate_exposure([
            _eval_row(kalshi_ticker="T1", side="yes"),
            _eval_row(kalshi_ticker="T2", side="no"),
            _eval_row(kalshi_ticker="T2", side="yes", date="2026-10-26",
                      game="G2"),
        ])
        self.assertEqual((dup["n"], dup["n_games"],
                          dup["games_with_multi_legs"],
                          dup["max_legs_per_game"], dup["duplicate_tickers"]),
                         (3, 2, 1, 2, 1))
        m = analyze.evaluate_selection([
            _eval_row(),
            _eval_row(kalshi_ticker="T2", outcome_hit=0,
                      profit=-0.90 - 0.07 * 0.90 * 0.10),
        ])
        self.assertEqual((m["n"], m["n_games"], m["n_dates"]), (2, 1, 1))
        self.assertIsNone(m["reported_se"])
        self.assertEqual(analyze.evaluate_selection([])["n"], 0)

        def mm(n, mean, se=0.01, low=0.01, high=0.09):
            return {
                "n": n, "n_games": n, "n_dates": n, "mean_profit": mean,
                "reported_se": se, "ci_low": low, "ci_high": high,
            }
        self.assertEqual(analyze.variant_verdict({
            "train": mm(10, 0.02), "test": mm(10, -0.01),
            "holdout": mm(10, 0.02)}), "KILLED_TEST_NONPOSITIVE")
        self.assertEqual(analyze.variant_verdict({
            "train": mm(10, 0.02), "test": mm(10, 0.02),
            "holdout": mm(10, 0.02)}),
            "NOMINATED_FOR_FORWARD_PAPER")
        self.assertEqual(analyze.variant_verdict({
            "train": mm(0, None, se=None), "test": mm(10, 0.02),
            "holdout": mm(10, 0.02)}),
            "NO_NOMINATION_INSUFFICIENT_SAMPLE_OR_SPLIT")

        dabble_rows = []
        for gi in range(6):
            for j in range(3):
                ask = 0.95 - 0.01 * gi - 0.001 * j
                unit_tok = ("TOTAL", "SPREAD", "PTS")[j]
                dabble_rows.append(_eval_row(
                    game=f"G{gi}", ticker_token=unit_tok,
                    kalshi_ticker=f"KXNHL{unit_tok}-G{gi}-{j}",
                    ask=ask, bid=ask - 0.02, mid=ask - 0.01,
                    fee=0.07 * ask * (1 - ask), spread=0.02,
                    outcome_hit=1,
                    profit=1 - ask - 0.07 * ask * (1 - ask),
                    _order=gi * 10 + j))
        dabble_rows.append(_eval_row(
            date="2026-10-26", game="GX", kalshi_ticker="TX",
            ask=0.95, _order=99))
        picked, tickets, skipped = analyze.synthetic_dabble16(dabble_rows)
        self.assertEqual(len(picked), 16)
        self.assertEqual(len(tickets), 1)
        self.assertEqual(tickets[0]["n_legs"], 16)
        self.assertEqual(tickets[0]["all16_hit"], 1)
        self.assertEqual(len(skipped), 1)
        self.assertEqual(skipped[0]["n_picked"], 1)
        self.assertTrue(all(v <= 3 for v in collections.Counter(
            r["game"] for r in picked).values()))
        self.assertEqual(len({analyze._unit_key(r) for r in picked}), 16)

    def test_isolation_coverage_baseline_ladder_and_dabble(self):
        s = self.summary
        ds = s["data_source"]
        self.assertTrue(ds["full_dataset_sha256_verified"])
        self.assertEqual(ds["full_dataset_sha256"],
                         analyze.FULL_DATASET_SHA256)
        self.assertFalse(ds["fallback_used"])
        self.assertEqual(ds["source_rows"], 50022)
        self.assertEqual(ds["source_sport_counts"], {
            "NBA": 13615, "NCAAB": 17478, "NCAAF": 10816, "NFL": 5910,
            "NHL": 2203,
        })
        self.assertEqual(s["present_sports"],
                         ["NBA", "NFL", "NHL", "NCAAB", "NCAAF"])
        self.assertEqual(s["absent_sports"], ["MLB"])
        self.assertTrue(s["strict_isolation"])
        self.assertTrue(s["no_live_action"])
        self.assertEqual(s["ledger_row_count"], 35)
        self.assertEqual(s["ledger_fields_count"], 82)
        for rel, info in s["derived_input_audit"].items():
            self.assertFalse(info["exists"], rel)
            self.assertFalse(info["used"], rel)
        self.assertEqual(s["prior_report_embedded"]["id"],
                         "CLA-771 / CLA-767 pass 3 live/sharp layer")
        self.assertTrue(s["prior_report_embedded"]["cannot_verify_here"])
        nba = s["per_sport"]["NBA"]
        nfl = s["per_sport"]["NFL"]
        nhl = s["per_sport"]["NHL"]
        ncaab = s["per_sport"]["NCAAB"]
        ncaaf = s["per_sport"]["NCAAF"]
        mlb = s["per_sport"]["MLB"]
        self.assertFalse(mlb["present"])
        self.assertEqual(mlb["variants_count"], 0)
        for sp_data in (nba, nfl, nhl, ncaab, ncaaf):
            self.assertTrue(sp_data["present"])
            self.assertTrue(sp_data["coverage"]["strict_sport_only"])
            self.assertTrue(sp_data["leakage_controls"]["strict_sport_only"])
            self.assertTrue(sp_data["leakage_controls"]["all_dates_lte_max"])
            self.assertTrue(sp_data["leakage_controls"][
                "variants_quote_only_no_outcomes"])
            self.assertFalse(sp_data["leakage_controls"][
                "observed_ticket_or_rfq_data_available"])
        self.assertEqual(nba["parsed_used_rows"], 13615)
        self.assertEqual(nba["ticker_mismatch_count"], 0)
        self.assertEqual(nba["coverage"]["rows_by_split"],
                         {"train": 0, "test": 4657, "holdout": 8958})
        self.assertEqual(nba["coverage"]["player_rows_by_split"],
                         {"train": 0, "test": 0, "holdout": 6105})
        self.assertEqual(nba["coverage"]["yes_prop_rows_by_split"],
                         {"train": 0, "test": 0, "holdout": 2048})
        self.assertEqual(nfl["raw_sport_rows"], 5910)
        self.assertEqual(nfl["parsed_used_rows"], 3650)
        self.assertEqual(nfl["ticker_mismatch_count"], 2260)
        self.assertEqual(nfl["ticker_mismatch_prefixes"],
                         {"KXNFLRECYDS": 2260})
        self.assertEqual(nfl["coverage"]["rows_by_split"],
                         {"train": 234, "test": 2913, "holdout": 503})
        self.assertEqual(nhl["coverage"]["rows_by_split"],
                         {"train": 0, "test": 702, "holdout": 1501})
        self.assertEqual(ncaab["coverage"]["rows_by_split"],
                         {"train": 2004, "test": 9644, "holdout": 5830})
        self.assertEqual(ncaab["coverage"]["player_rows_overall"], 0)
        self.assertEqual(ncaaf["coverage"]["rows_by_split"],
                         {"train": 523, "test": 10293, "holdout": 0})
        self.assertEqual(ncaaf["coverage"]["player_rows_overall"], 0)
        self.assertAlmostEqual(nba["baseline_by_split"]["test"]["mean_profit"],
                               -0.02516016, places=8)
        self.assertAlmostEqual(nba["baseline_by_split"]["holdout"]
                               ["mean_profit"], -0.01388317, places=8)
        self.assertAlmostEqual(nfl["baseline_by_split"]["test"]["mean_profit"],
                               -0.00428521, places=8)
        self.assertAlmostEqual(nhl["baseline_by_split"]["test"]["mean_profit"],
                               0.00172646, places=8)
        self.assertAlmostEqual(ncaab["baseline_by_split"]["test"]
                               ["mean_profit"], -0.02860294, places=8)
        self.assertAlmostEqual(ncaaf["baseline_by_split"]["test"]
                               ["mean_profit"], -0.03385458, places=8)

        dup_nba = nba["coverage"]["duplicate_exposure"]
        self.assertEqual((dup_nba["n"], dup_nba["n_games"],
                          dup_nba["max_legs_per_game"],
                          dup_nba["duplicate_tickers"]),
                         (13615, 393, 95, 0))
        dup_nhl = nhl["coverage"]["duplicate_exposure"]
        self.assertEqual((dup_nhl["n"], dup_nhl["n_games"],
                          dup_nhl["max_legs_per_game"],
                          dup_nhl["same_game_both_sides"]),
                         (2203, 373, 19, 365))
        dup_ncaab = ncaab["coverage"]["duplicate_exposure"]
        self.assertEqual((dup_ncaab["n_games"], dup_ncaab["duplicate_tickers"],
                          dup_ncaab["max_legs_per_game"]), (3012, 7, 17))

        dab_nba = nba["coverage"]["dabble16"]["tickets_by_split"]
        self.assertEqual((dab_nba["test"]["n_tickets"],
                          dab_nba["test"]["all16_hits"]), (16, 4))
        self.assertAlmostEqual(dab_nba["test"]["all16_hit_rate"], 0.25)
        self.assertAlmostEqual(dab_nba["test"]["mean_product_ask"],
                               0.43353959, places=8)
        self.assertEqual((dab_nba["holdout"]["n_tickets"],
                          dab_nba["holdout"]["all16_hits"]), (11, 3))
        self.assertEqual(len(nba["coverage"]["dabble16"]["skipped_dates"]), 28)
        dab_ncaab = ncaab["coverage"]["dabble16"]["tickets_by_split"]
        self.assertEqual((dab_ncaab["train"]["all16_hits"],
                          dab_ncaab["train"]["n_tickets"]), (6, 22))
        self.assertEqual((dab_ncaab["test"]["all16_hits"],
                          dab_ncaab["test"]["n_tickets"]), (8, 27))
        self.assertEqual((dab_ncaab["holdout"]["all16_hits"],
                          dab_ncaab["holdout"]["n_tickets"]), (2, 19))
        self.assertAlmostEqual(dab_ncaab["holdout"]["calib_residual_pp"],
                               -32.38412934, places=7)
        self.assertEqual(len(ncaab["coverage"]["dabble16"]["skipped_dates"]),
                         111)

        ladder_nba = nba["coverage"]["ladder_feasibility"]["floor_90"]
        self.assertEqual(ladder_nba["test"]["n_dates"], 33)
        self.assertAlmostEqual(ladder_nba["test"]["max_posted_gross"],
                               19.77185817, places=8)
        self.assertEqual(ladder_nba["test"]["dates_ge_rung"]["100"], 0)
        self.assertEqual(ladder_nba["holdout"]["dates_ge_rung"]["100"], 15)
        self.assertEqual(ladder_nba["holdout"]["dates_ge_rung"]["1000"], 12)
        ladder_ncaab = ncaab["coverage"]["ladder_feasibility"]["floor_90"]
        self.assertEqual(ladder_ncaab["test"]["dates_ge_rung"]["1000"], 15)
        self.assertEqual(ladder_ncaab["train"]["dates_ge_rung"]["25"], 0)
        self.assertAlmostEqual(ladder_ncaab["train"]["max_posted_gross"],
                               11.91749362, places=8)
        self.assertIn("not an executable", nba["coverage"]["ladder_note"])

    def test_variants_verdicts_and_key_metrics(self):
        s = self.summary
        self.assertEqual(s["verdict_summary_by_sport"], {
            "NBA": {
                "KILLED_TEST_NONPOSITIVE": 5,
                "NO_NOMINATION_INSUFFICIENT_SAMPLE_OR_SPLIT": 2,
            },
            "NFL": {
                "KILLED_TEST_NONPOSITIVE": 4,
                "NO_NOMINATION_INSUFFICIENT_SAMPLE_OR_SPLIT": 3,
            },
            "NHL": {
                "KILLED_TEST_NONPOSITIVE": 2,
                "NO_NOMINATION_INSUFFICIENT_SAMPLE_OR_SPLIT": 5,
            },
            "NCAAB": {
                "KILLED_TEST_NONPOSITIVE": 5,
                "NO_NOMINATION_INSUFFICIENT_SAMPLE_OR_SPLIT": 2,
            },
            "NCAAF": {
                "KILLED_TEST_NONPOSITIVE": 5,
                "NO_NOMINATION_INSUFFICIENT_SAMPLE_OR_SPLIT": 2,
            },
        })
        self.assertEqual(s["verdict_summary_overall_administrative_only"], {
            "KILLED_TEST_NONPOSITIVE": 21,
            "NO_NOMINATION_INSUFFICIENT_SAMPLE_OR_SPLIT": 14,
        })
        self.assertEqual(s["variant_count_by_sport"], {
            "NBA": 7, "NFL": 7, "NHL": 7, "NCAAB": 7, "NCAAF": 7,
        })
        self.assertEqual(len(s["per_sport"]["NBA"]["variants_definitions"]), 7)
        nba = s["per_sport"]["NBA"]["variant_metrics"]
        self.assertEqual(nba["cla823_nba_protected_floor_proxy_yes_ge93"]
                         ["holdout"]["n"], 383)
        self.assertAlmostEqual(
            nba["cla823_nba_protected_floor_proxy_yes_ge93"]["holdout"]
            ["mean_profit"], -0.02929660, places=8)
        self.assertAlmostEqual(
            nba["cla823_nba_independent_tail_game_booster_ge93"]["test"]
            ["mean_profit"], -0.03027332, places=8)
        self.assertAlmostEqual(
            nba["cla823_nba_dabble16_exact16_unit_capped"]["test"]
            ["mean_profit"], -0.0423, places=4)
        nfl = s["per_sport"]["NFL"]["variant_metrics"]
        self.assertEqual(
            nfl["cla823_nfl_right_tail_breakout_proxy_yes_89_93"]["test"]["n"],
            161)
        self.assertAlmostEqual(
            nfl["cla823_nfl_right_tail_breakout_proxy_yes_89_93"]["test"]
            ["mean_profit"], 0.0279, places=4)
        self.assertEqual(
            nfl["cla823_nfl_independent_tail_game_booster_ge93"]["test"]["n"], 0)
        nhl = s["per_sport"]["NHL"]["variant_metrics"]
        self.assertEqual(nhl["cla823_nhl_protected_floor_proxy_yes_ge93"]
                         ["holdout"]["n"], 0)
        self.assertAlmostEqual(
            nhl["cla823_nhl_dabble16_exact16_unit_capped"]["test"]
            ["mean_profit"], -0.0363, places=4)
        ncaab = s["per_sport"]["NCAAB"]["variant_metrics"]
        self.assertAlmostEqual(
            ncaab["cla823_ncaab_independent_tail_game_booster_ge93"]["test"]
            ["mean_profit"], -0.0291, places=4)
        self.assertAlmostEqual(
            ncaab["cla823_ncaab_dabble16_exact16_unit_capped"]["holdout"]
            ["mean_profit"], -0.0374, places=4)
        ncaaf = s["per_sport"]["NCAAF"]["variant_metrics"]
        self.assertEqual(
            ncaaf["cla823_ncaaf_protected_floor_proxy_yes_ge93"]["test"]["n"], 0)
        self.assertAlmostEqual(
            ncaaf["cla823_ncaaf_tight_quote_le5c"]["test"]["mean_profit"],
            -0.0202, places=4)
        for sport in s["present_sports"]:
            sd = s["per_sport"][sport]
            self.assertFalse(sd["training_selection_possible"])
            self.assertIsNone(sd["training_leading_variant"])
            for row in sd["ledger_rows"]:
                self.assertIn(row["verdict"], (
                    "KILLED_TEST_NONPOSITIVE",
                    "NO_NOMINATION_INSUFFICIENT_SAMPLE_OR_SPLIT",
                ))
                self.assertNotEqual(row["verdict"],
                                    "NOMINATED_FOR_FORWARD_PAPER")

    def test_ledger_report_deliverables_and_lf(self):
        with open(self.ledger_path, "rb") as fh:
            raw = fh.read()
        self.assertNotIn(b"\r\n", raw)
        self.assertTrue(raw.endswith(b"\n"))
        self.assertEqual(len(self.ledger), 35)
        with open(self.ledger_path, "r", encoding="utf-8", newline="") as fh:
            header = fh.readline().strip().split(",")
        self.assertEqual(header, analyze.LEDGER_FIELDS)
        self.assertEqual(len(header), 82)
        self.assertEqual(self.ledger[0]["variant_id"],
                         "cla823_nba_protected_floor_proxy_yes_ge93")
        self.assertEqual(self.ledger[-1]["variant_id"],
                         "cla823_ncaaf_dabble16_exact16_unit_capped")
        by_sport = collections.Counter(r["sport"] for r in self.ledger)
        self.assertEqual(dict(by_sport), {
            "NBA": 7, "NFL": 7, "NHL": 7, "NCAAB": 7, "NCAAF": 7,
        })
        self.assertEqual(self.report.splitlines()[0], EXPECTED_FIRST_LINE)
        self.assertNotIn("\r", self.report)
        for needle in (
            "NO NOMINATION", "50,022", "2,260", "KXNFLRECYDS",
            "MLB", "Strict sport isolation", "17,478", "13,615",
            "0.07*P*(1-P)", "NOT ×100",
            "1c2ae1c77fc68815651d1cb57133ef42b8ee41e9ae0ece7c909fb7845d5dca28",
            "Protected Picks", "*PROT", "exactly 16", "NO_SLIP",
            "100x", "250x", "500x", "1000x", "NOT_BUILDABLE",
            "AT_PLACE_IS_BUILD_COPY", "cla823.leg_rules.v1",
            "cla823.ticket_rules.v1", "cla823.dabble16.v1",
            "t-stat >=3", "switch player", "worked examples",
            "No live action", "Blaine's approval",
        ):
            self.assertIn(needle, self.report)
        expected_files = {
            "analyze.py", "test_analyze.py", "report.md", "variant_ledger.csv"
        }
        self.assertEqual(set(os.listdir(HERE)), expected_files)
        for name in expected_files:
            with open(os.path.join(HERE, name), "rb") as fh:
                data = fh.read()
            self.assertNotIn(b"\r\n", data)
            self.assertTrue(data.endswith(b"\n"))


if __name__ == "__main__":
    unittest.main()
