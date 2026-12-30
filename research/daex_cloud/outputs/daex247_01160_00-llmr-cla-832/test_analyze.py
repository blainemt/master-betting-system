"""Deterministic tests for daex247_01160_00-llmr-cla-832."""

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


def _nba_raw(**overrides):
    row = {
        "date": "2026-10-25",
        "sport": "NBA",
        "game": "NBA:26OCT25EDMTOR",
        "player": "Test Player",
        "team": "EDM",
        "stat_family": "PTS",
        "leg_type": "player_yes",
        "kalshi_ticker": "KXNBAPTS-26OCT25EDMTOR-EDM1",
        "side": "yes",
        "bid": "0.90",
        "ask": "0.92",
        "quote_minutes_before_start": "120",
        "outcome_hit": "1",
    }
    row.update(overrides)
    return row


def _eval_row(**overrides):
    row = {
        "date": "2026-10-25", "sport": "NBA", "game": "G1",
        "player": "", "team": "",
        "kalshi_ticker": "T1", "side": "yes",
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

    def test_ticker_filter_fee_splits_cluster_verdict_and_dabble_helpers(self):
        for sport, regex in analyze.TICKER_PATTERNS.items():
            self.assertTrue(regex.startswith(f"^KX"))
        for token in ("GAME", "SPREAD", "TOTAL", "PASSYDS", "REC", "RSHYDS",
                      "PTS", "3PT", "AST", "REB"):
            self.assertTrue(
                analyze.TICKER_RE["NBA"].match(f"KXNBA{token}-X-1")
            )
            self.assertTrue(
                analyze.TICKER_RE["NFL"].match(f"KXNFL{token}-X-1")
            )
            self.assertTrue(
                analyze.TICKER_RE["NHL"].match(f"KXNHL{token}-X-1")
            )
            self.assertTrue(
                analyze.TICKER_RE["NCAAB"].match(f"KXNCAAMB{token}-X-1")
            )
            self.assertTrue(
                analyze.TICKER_RE["NCAAF"].match(f"KXNCAAF{token}-X-1")
            )
        self.assertFalse(
            analyze.TICKER_RE["NFL"].match("KXNFLRECYDS-X-1")
        )
        self.assertFalse(
            analyze.TICKER_RE["NBA"].match("KXNHLSPREAD-X-1")
        )
        self.assertEqual(analyze.assign_split("2026-09-30"), "train")
        self.assertEqual(analyze.assign_split("2026-10-01"), "test")
        self.assertEqual(analyze.assign_split("2026-11-30"), "test")
        self.assertEqual(analyze.assign_split("2026-12-01"), "holdout")
        self.assertEqual(analyze.assign_split("2026-12-26"), "holdout")
        self.assertIsNone(analyze.assign_split("2026-12-27"))

        raw = [
            _nba_raw(),
            _nba_raw(
                kalshi_ticker="KXNBATOTAL-26DEC01EDMTOR-220",
                date="2026-12-01", game="NBA:26DEC01EDMTOR",
                player="", stat_family="Total", leg_type="game_total",
                side="no", bid="0.87", ask="0.89", outcome_hit="0",
                quote_minutes_before_start="30",
            ),
            _nba_raw(kalshi_ticker="KXNHLSPREAD-X-1"),
            _nba_raw(date="2026-12-27"),
            _nba_raw(ask="0.849"),
            _nba_raw(ask="0.951"),
            _nba_raw(side="maybe"),
            _nba_raw(quote_minutes_before_start="abc"),
            _nba_raw(outcome_hit="2"),
            _nba_raw(date="bad-date"),
            _nba_raw(sport="NHL"),
            _nba_raw(kalshi_ticker=""),
        ]
        rows, meta = analyze.parse_sport_rows(raw, "NBA")
        self.assertEqual(meta["raw_sport_rows"], 12)
        self.assertEqual(meta["ticker_valid_rows"], 10)
        self.assertEqual(meta["ticker_mismatch_count"], 2)
        self.assertEqual(meta["parsed_used_rows"], 2)
        self.assertEqual(meta["discarded_total"], 10)
        self.assertEqual(meta["discarded_counts"], {
            "ticker_mismatch": 2, "bad_date": 1,
            "date_after_2026_12_26": 1, "wrong_sport": 1,
            "ask_outside_0.85_0.95": 2, "invalid_side": 1,
            "invalid_numeric": 1, "invalid_value": 1,
        })
        self.assertEqual(meta["ticker_tokens"], {"PTS": 9, "TOTAL": 1})
        self.assertEqual(meta["rows_by_split"],
                         {"train": 0, "test": 1, "holdout": 1})
        first = [r for r in rows if r["is_player"] == 1][0]
        self.assertAlmostEqual(first["fee"], 0.07 * 0.92 * 0.08)
        self.assertAlmostEqual(
            first["profit"], 1.0 - 0.92 - 0.07 * 0.92 * 0.08
        )
        self.assertEqual((first["is_yes_prop"], first["is_game"]), (1, 0))
        second = [r for r in rows if r["is_game"] == 1][0]
        self.assertEqual((second["split"], second["is_yes_prop"],
                          second["is_no_prop"]), ("holdout", 0, 0))

        self.assertIsNone(analyze.cluster_robust_se([], []))
        self.assertIsNone(analyze.cluster_robust_se([1.0], ["g1"]))
        self.assertAlmostEqual(
            analyze.cluster_robust_se([1.0, 1.0, 3.0, 3.0],
                                      ["g1", "g1", "g2", "g2"]), 1.0
        )
        self.assertAlmostEqual(analyze.naive_se([1.0, 3.0]), 1.0)
        dup = analyze.duplicate_exposure([
            _eval_row(kalshi_ticker="T1", side="yes"),
            _eval_row(kalshi_ticker="T2", side="no"),
            _eval_row(kalshi_ticker="T2", side="yes", date="2026-10-26",
                      game="G2"),
        ])
        self.assertEqual((dup["n"], dup["n_games"], dup["duplicate_tickers"],
                          dup["games_with_multi_legs"],
                          dup["max_legs_per_game"],
                          dup["same_game_both_sides"]),
                         (3, 2, 1, 1, 2, 1))
        empty = analyze.evaluate_selection([])
        self.assertEqual((empty["n"], empty["total_profit"]), (0, 0.0))
        self.assertIsNone(empty["reported_se"])
        rows_eval = [
            _eval_row(),
            _eval_row(kalshi_ticker="T2", outcome_hit=0,
                      profit=0 - 0.90 - 0.07 * 0.90 * 0.10),
        ]
        m = analyze.evaluate_selection(rows_eval)
        self.assertEqual((m["n"], m["n_games"], m["n_dates"]), (2, 1, 1))
        self.assertIsNone(m["reported_se"])

        def mm(n, mean, se=0.01, low=0.01, high=0.09):
            return {
                "n": n, "n_games": n, "n_dates": n, "mean_profit": mean,
                "reported_se": se, "ci_low": low, "ci_high": high,
            }

        self.assertTrue(analyze._adequate(mm(5, 0.02)))
        self.assertFalse(analyze._adequate(mm(4, 0.02, se=None)))
        self.assertEqual(analyze.variant_verdict({
            "train": mm(10, -0.01), "test": mm(10, 0.02),
            "holdout": mm(10, 0.02),
        }), "KILLED_TRAIN_NONPOSITIVE")
        self.assertEqual(analyze.variant_verdict({
            "train": mm(10, 0.02), "test": mm(10, -0.01),
            "holdout": mm(10, 0.02),
        }), "KILLED_TEST_NONPOSITIVE")
        self.assertEqual(analyze.variant_verdict({
            "train": mm(10, 0.02), "test": mm(10, 0.02),
            "holdout": mm(10, -0.01),
        }), "KILLED_HOLDOUT_NONPOSITIVE")
        self.assertEqual(analyze.variant_verdict({
            "train": mm(10, 0.02), "test": mm(10, 0.02),
            "holdout": mm(10, 0.02),
        }), "NO_NOMINATION_NOT_TRAINING_SELECTED")
        self.assertEqual(analyze.variant_verdict({
            "train": mm(10, 0.02), "test": mm(10, 0.02),
            "holdout": mm(10, 0.02),
        }, training_selected=True), "NOMINATED_FOR_FORWARD_PAPER")
        self.assertEqual(analyze.variant_verdict({
            "train": mm(10, 0.02), "test": mm(10, 0.02, low=-0.01),
            "holdout": mm(10, 0.02),
        }), "NO_NOMINATION_CI_NOT_POSITIVE")
        self.assertEqual(analyze.variant_verdict({
            "train": mm(0, None, se=None), "test": mm(10, 0.02),
            "holdout": mm(10, 0.02),
        }), "NO_NOMINATION_INSUFFICIENT_SAMPLE_OR_SPLIT")

        dabble_rows = []
        for gi in range(6):
            for j in range(3):
                ask = 0.95 - 0.01 * gi - 0.001 * j
                dabble_rows.append(_eval_row(
                    game=f"G{gi}", kalshi_ticker=f"KXNBATOTAL-G{gi}-{j}",
                    ask=ask, bid=ask - 0.02, mid=ask - 0.01,
                    fee=0.07 * ask * (1 - ask),
                    spread=0.02, outcome_hit=1,
                    profit=1 - ask - 0.07 * ask * (1 - ask),
                    _order=gi * 10 + j,
                ))
        dabble_rows.append(_eval_row(
            date="2026-10-26", game="GX", kalshi_ticker="TX",
            ask=0.95, _order=99,
        ))
        picked, tickets, skipped = analyze.synthetic_dabble16(dabble_rows)
        self.assertEqual(len(picked), 16)
        self.assertEqual(len(tickets), 1)
        self.assertEqual(tickets[0]["n_legs"], 16)
        self.assertEqual(tickets[0]["all16_hit"], 1)
        self.assertEqual(len(skipped), 1)
        self.assertEqual(skipped[0]["n_picked"], 1)
        per_game = collections.Counter(r["game"] for r in picked)
        self.assertTrue(all(v <= 3 for v in per_game.values()))

    def test_isolation_coverage_baseline_counterfactual_and_dabble(self):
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
        self.assertEqual(s["ledger_row_count"], 40)
        self.assertEqual(s["ledger_fields_count"], 83)
        for path, info in s["derived_input_audit"].items():
            self.assertFalse(info["exists"], path)
            self.assertFalse(info["used"], path)
        self.assertEqual(s["prior_report_embedded"]["id"],
                         "CLA-797 / CLA-767 pass 3")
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
                "observed_ticket_or_fill_data_available"])

        self.assertEqual(nba["parsed_used_rows"], 13615)
        self.assertEqual(nba["ticker_mismatch_count"], 0)
        self.assertEqual(nba["discarded_total"], 0)
        self.assertEqual(nba["ticker_tokens"], {
            "3PT": 1593, "AST": 1213, "GAME": 6, "PTS": 1530, "REB": 1769,
            "SPREAD": 3340, "TOTAL": 4164,
        })
        self.assertEqual(nba["coverage"]["rows_by_split"],
                         {"train": 0, "test": 4657, "holdout": 8958})
        self.assertEqual(nba["coverage"]["games_by_split"],
                         {"train": 0, "test": 248, "holdout": 145})
        self.assertEqual(nba["coverage"]["dates_by_split"],
                         {"train": 0, "test": 33, "holdout": 22})
        self.assertEqual(nba["coverage"]["player_rows_by_split"],
                         {"train": 0, "test": 0, "holdout": 6105})
        self.assertEqual(nba["coverage"]["yes_prop_rows_by_split"],
                         {"train": 0, "test": 0, "holdout": 2048})
        self.assertEqual(nba["coverage"]["no_prop_rows_by_split"],
                         {"train": 0, "test": 0, "holdout": 4057})

        self.assertEqual(nfl["raw_sport_rows"], 5910)
        self.assertEqual(nfl["parsed_used_rows"], 3650)
        self.assertEqual(nfl["ticker_mismatch_count"], 2260)
        self.assertEqual(nfl["ticker_mismatch_prefixes"],
                         {"KXNFLRECYDS": 2260})
        self.assertEqual(nfl["discarded_counts"], {"ticker_mismatch": 2260})
        self.assertEqual(nfl["ticker_tokens"], {
            "GAME": 5, "PASSYDS": 391, "REC": 1642, "RSHYDS": 1114,
            "SPREAD": 295, "TOTAL": 203,
        })
        self.assertEqual(nfl["coverage"]["rows_by_split"],
                         {"train": 234, "test": 2913, "holdout": 503})
        self.assertEqual(nfl["coverage"]["player_rows_by_split"],
                         {"train": 234, "test": 2913, "holdout": 0})
        self.assertEqual(nfl["coverage"]["yes_prop_rows_by_split"],
                         {"train": 26, "test": 412, "holdout": 0})

        self.assertEqual(nhl["coverage"]["rows_by_split"],
                         {"train": 0, "test": 702, "holdout": 1501})
        self.assertEqual(nhl["coverage"]["player_rows_by_split"],
                         {"train": 0, "test": 0, "holdout": 1059})
        self.assertEqual(nhl["coverage"]["yes_prop_rows_by_split"],
                         {"train": 0, "test": 0, "holdout": 1})
        self.assertEqual(nhl["ticker_tokens"],
                         {"PTS": 1059, "SPREAD": 320, "TOTAL": 824})

        self.assertEqual(ncaab["coverage"]["rows_by_split"],
                         {"train": 2004, "test": 9644, "holdout": 5830})
        self.assertEqual(ncaab["coverage"]["games_by_split"],
                         {"train": 1115, "test": 1168, "holdout": 729})
        self.assertEqual(ncaab["coverage"]["dates_by_split"],
                         {"train": 132, "test": 28, "holdout": 19})
        self.assertEqual(ncaab["coverage"]["player_rows_overall"], 0)
        self.assertEqual(ncaaf["coverage"]["rows_by_split"],
                         {"train": 523, "test": 10293, "holdout": 0})
        self.assertEqual(ncaaf["coverage"]["player_rows_overall"], 0)

        dup = nba["coverage"]["duplicate_exposure"]
        self.assertEqual(
            (dup["n"], dup["n_games"], dup["n_dates"],
             dup["duplicate_tickers"], dup["games_with_multi_legs"],
             dup["max_legs_per_game"], dup["same_game_both_sides"]),
            (13615, 393, 55, 0, 393, 95, 393),
        )
        self.assertAlmostEqual(dup["multi_leg_row_share"], 1.0)
        dup_nfl = nfl["coverage"]["duplicate_exposure"]
        self.assertEqual((dup_nfl["n"], dup_nfl["n_games"],
                          dup_nfl["max_legs_per_game"],
                          dup_nfl["duplicate_tickers"]),
                         (3650, 110, 61, 0))
        dup_ncaab = ncaab["coverage"]["duplicate_exposure"]
        self.assertEqual((dup_ncaab["n_games"], dup_ncaab["duplicate_tickers"],
                          dup_ncaab["games_with_multi_legs"],
                          dup_ncaab["max_legs_per_game"]),
                         (3012, 7, 2720, 17))
        dup_ncaaf = ncaaf["coverage"]["duplicate_exposure"]
        self.assertEqual((dup_ncaaf["n_games"], dup_ncaaf["duplicate_tickers"],
                          dup_ncaaf["games_with_multi_legs"],
                          dup_ncaaf["max_legs_per_game"]),
                         (1306, 9, 1081, 18))

        b = nba["baseline_by_split"]
        self.assertEqual(b["train"]["n"], 0)
        self.assertAlmostEqual(b["test"]["hit_rate"], 0.88726648, places=8)
        self.assertAlmostEqual(b["test"]["mean_ask"], 0.90656646, places=8)
        self.assertAlmostEqual(b["test"]["mean_profit"], -0.02516016, places=8)
        self.assertAlmostEqual(b["test"]["reported_se"], 0.00835973, places=8)
        self.assertAlmostEqual(b["test"]["brier_ask"], 0.09965437, places=8)
        self.assertAlmostEqual(b["holdout"]["mean_profit"], -0.01388317,
                               places=8)
        self.assertAlmostEqual(b["holdout"]["reported_se"], 0.00622506,
                               places=8)
        b_nfl = nfl["baseline_by_split"]
        self.assertAlmostEqual(b_nfl["train"]["mean_profit"], -0.01733850,
                               places=8)
        self.assertAlmostEqual(b_nfl["test"]["mean_profit"], -0.00428521,
                               places=8)
        self.assertAlmostEqual(b_nfl["holdout"]["mean_profit"], -0.00332846,
                               places=8)
        b_nhl = nhl["baseline_by_split"]
        self.assertAlmostEqual(b_nhl["test"]["mean_profit"], 0.00172646,
                               places=8)
        self.assertAlmostEqual(b_nhl["holdout"]["mean_profit"], -0.01582624,
                               places=8)
        b_ncaab = ncaab["baseline_by_split"]
        self.assertAlmostEqual(b_ncaab["train"]["mean_profit"], -0.02493160,
                               places=8)
        self.assertAlmostEqual(b_ncaab["test"]["mean_profit"], -0.02860294,
                               places=8)
        self.assertAlmostEqual(b_ncaab["holdout"]["mean_profit"], -0.01930184,
                               places=8)
        b_ncaaf = ncaaf["baseline_by_split"]
        self.assertAlmostEqual(b_ncaaf["train"]["mean_profit"], -0.01091934,
                               places=8)
        self.assertAlmostEqual(b_ncaaf["test"]["mean_profit"], -0.03385458,
                               places=8)
        self.assertEqual(b_ncaaf["holdout"]["n"], 0)

        cf_nba = nba["counterfactual_g0_proxy_by_split"]["holdout"]
        self.assertEqual((cf_nba["blocked_n"],
                          cf_nba["blocked_hits_passed_winners_lost"],
                          cf_nba["blocked_misses_avoided"],
                          cf_nba["blocked_net_misses_removed"]),
                         (2048, 1831, 217, -1614))
        self.assertAlmostEqual(cf_nba["blocked_total_profit_if_kept"],
                               -16.821892, places=6)
        self.assertAlmostEqual(cf_nba["passed_total_profit"],
                               -107.543556, places=6)
        cf_nfl = nfl["counterfactual_g0_proxy_by_split"]["test"]
        self.assertEqual((cf_nfl["blocked_n"],
                          cf_nfl["blocked_hits_passed_winners_lost"],
                          cf_nfl["blocked_misses_avoided"]),
                         (412, 369, 43))
        self.assertAlmostEqual(cf_nfl["blocked_total_profit_if_kept"],
                               1.548669, places=6)
        cf_nhl = nhl["counterfactual_g0_proxy_by_split"]["holdout"]
        self.assertEqual((cf_nhl["blocked_n"],
                          cf_nhl["blocked_hits_passed_winners_lost"],
                          cf_nhl["blocked_misses_avoided"]),
                         (1, 1, 0))

        dab_nba = nba["coverage"]["dabble16"]["tickets_by_split"]
        self.assertEqual((dab_nba["test"]["n_tickets"],
                          dab_nba["test"]["all16_hits"]), (23, 5))
        self.assertAlmostEqual(dab_nba["test"]["all16_hit_rate"],
                               0.21739130, places=8)
        self.assertAlmostEqual(dab_nba["test"]["mean_product_ask"],
                               0.43654510, places=8)
        self.assertEqual((dab_nba["holdout"]["n_tickets"],
                          dab_nba["holdout"]["all16_hits"]), (12, 5))
        dab_ncaab = ncaab["coverage"]["dabble16"]["tickets_by_split"]
        self.assertEqual((dab_ncaab["train"]["all16_hits"],
                          dab_ncaab["train"]["n_tickets"]), (17, 49))
        self.assertEqual((dab_ncaab["test"]["all16_hits"],
                          dab_ncaab["test"]["n_tickets"]), (8, 27))
        self.assertEqual((dab_ncaab["holdout"]["all16_hits"],
                          dab_ncaab["holdout"]["n_tickets"]), (2, 19))
        self.assertEqual(len(ncaab["coverage"]["dabble16"][
            "skipped_dates"]), 84)
        self.assertEqual(len(nfl["coverage"]["dabble16"]["skipped_dates"]), 35)

    def test_variants_metrics_verdicts_and_leaders(self):
        s = self.summary
        self.assertEqual(s["variant_count_by_sport"], {
            "NBA": 8, "NFL": 8, "NHL": 8, "NCAAB": 8, "NCAAF": 8,
        })
        self.assertEqual(s["verdict_summary_by_sport"], {
            "NBA": {
                "KILLED_HOLDOUT_NONPOSITIVE": 3,
                "KILLED_TEST_NONPOSITIVE": 5,
            },
            "NFL": {
                "KILLED_TEST_NONPOSITIVE": 2,
                "KILLED_TRAIN_NONPOSITIVE": 5,
                "NO_NOMINATION_INSUFFICIENT_SAMPLE_OR_SPLIT": 1,
            },
            "NHL": {
                "KILLED_HOLDOUT_NONPOSITIVE": 5,
                "KILLED_TEST_NONPOSITIVE": 1,
                "NO_NOMINATION_INSUFFICIENT_SAMPLE_OR_SPLIT": 2,
            },
            "NCAAB": {
                "KILLED_TRAIN_NONPOSITIVE": 5,
                "NO_NOMINATION_INSUFFICIENT_SAMPLE_OR_SPLIT": 3,
            },
            "NCAAF": {
                "KILLED_TEST_NONPOSITIVE": 1,
                "KILLED_TRAIN_NONPOSITIVE": 4,
                "NO_NOMINATION_INSUFFICIENT_SAMPLE_OR_SPLIT": 3,
            },
        })
        self.assertEqual(s["verdict_summary_overall_administrative_only"], {
            "KILLED_HOLDOUT_NONPOSITIVE": 8,
            "KILLED_TEST_NONPOSITIVE": 9,
            "KILLED_TRAIN_NONPOSITIVE": 14,
            "NO_NOMINATION_INSUFFICIENT_SAMPLE_OR_SPLIT": 9,
        })
        self.assertEqual(s["per_sport"]["NBA"]["training_leading_variant"],
                         None)
        self.assertEqual(
            s["per_sport"]["NFL"]["training_leading_variant"],
            "w1160_nfl_dabble16_top_ask",
        )
        self.assertEqual(s["per_sport"]["NHL"]["training_leading_variant"],
                         None)
        self.assertEqual(
            s["per_sport"]["NCAAB"]["training_leading_variant"],
            "w1160_ncaab_g2_tight_quote_le8c",
        )
        self.assertEqual(
            s["per_sport"]["NCAAF"]["training_leading_variant"],
            "w1160_ncaaf_extreme_tail_game_ask_ge93",
        )
        self.assertEqual(
            s["per_sport"]["NBA"]["posthoc_best_test_variant"],
            "w1160_nba_g3_early_quote_le150m",
        )
        self.assertEqual(
            s["per_sport"]["NBA"]["posthoc_best_holdout_variant"],
            "w1160_nba_dabble16_top_ask",
        )
        self.assertIsNone(
            s["per_sport"]["NCAAF"]["posthoc_best_holdout_variant"]
        )
        ledger_rows = [
            row for sport in s["present_sports"]
            for row in s["per_sport"][sport]["ledger_rows"]
        ]
        self.assertEqual(len(ledger_rows), 40)
        self.assertFalse(any(
            row["verdict"] == "NOMINATED_FOR_FORWARD_PAPER"
            for row in ledger_rows
        ))

        m_nba_g0 = s["per_sport"]["NBA"]["variant_metrics"][
            "w1160_nba_g0_yes_prop_under96_proxy"
        ]["holdout"]
        self.assertEqual(m_nba_g0["n"], 2048)
        self.assertAlmostEqual(m_nba_g0["hit_rate"], 0.89404297, places=8)
        self.assertAlmostEqual(m_nba_g0["mean_ask"], 0.89578125, places=8)
        self.assertAlmostEqual(m_nba_g0["mean_profit"], -0.00821381, places=8)
        self.assertAlmostEqual(m_nba_g0["brier_ask"], 0.09424043, places=8)
        self.assertAlmostEqual(m_nba_g0["reported_se"], 0.00796556, places=8)
        m_nba_dab = s["per_sport"]["NBA"]["variant_metrics"][
            "w1160_nba_dabble16_top_ask"
        ]["holdout"]
        self.assertEqual(m_nba_dab["n"], 192)
        self.assertAlmostEqual(m_nba_dab["hit_rate"], 0.953125, places=8)
        self.assertAlmostEqual(m_nba_dab["mean_profit"], 0.00038606, places=8)
        m_nfl_g0 = s["per_sport"]["NFL"]["variant_metrics"][
            "w1160_nfl_g0_yes_prop_under96_proxy"
        ]
        self.assertEqual((m_nfl_g0["train"]["n"], m_nfl_g0["test"]["n"]),
                         (26, 412))
        self.assertAlmostEqual(m_nfl_g0["train"]["mean_profit"],
                               -0.00493300, places=8)
        self.assertAlmostEqual(m_nfl_g0["test"]["mean_profit"],
                               0.00375891, places=8)
        m_ncaab_tight = s["per_sport"]["NCAAB"]["variant_metrics"][
            "w1160_ncaab_g2_tight_quote_le8c"
        ]
        self.assertEqual((m_ncaab_tight["train"]["n"],
                          m_ncaab_tight["test"]["n"],
                          m_ncaab_tight["holdout"]["n"]),
                         (1779, 8898, 5655))
        self.assertAlmostEqual(m_ncaab_tight["train"]["mean_profit"],
                               -0.0135, places=4)
        self.assertAlmostEqual(m_ncaab_tight["test"]["mean_profit"],
                               -0.0257, places=4)
        m_ncaaf_ext = s["per_sport"]["NCAAF"]["variant_metrics"][
            "w1160_ncaaf_extreme_tail_game_ask_ge93"
        ]
        self.assertEqual((m_ncaaf_ext["train"]["n"],
                          m_ncaaf_ext["test"]["n"],
                          m_ncaaf_ext["holdout"]["n"]),
                         (81, 2726, 0))
        self.assertAlmostEqual(m_ncaaf_ext["train"]["mean_profit"],
                               0.0095, places=4)
        self.assertAlmostEqual(m_ncaaf_ext["test"]["mean_profit"],
                               -0.0277, places=4)
        m_nhl_ext = s["per_sport"]["NHL"]["variant_metrics"][
            "w1160_nhl_extreme_tail_game_ask_ge93"
        ]
        self.assertEqual((m_nhl_ext["test"]["n"], m_nhl_ext["holdout"]["n"]),
                         (134, 81))
        self.assertAlmostEqual(m_nhl_ext["test"]["mean_profit"],
                               0.0002, places=4)
        self.assertAlmostEqual(m_nhl_ext["holdout"]["mean_profit"],
                               -0.0643, places=4)

    def test_ledger_report_deliverables_and_lf(self):
        with open(self.ledger_path, "rb") as fh:
            raw = fh.read()
        self.assertNotIn(b"\r\n", raw)
        self.assertTrue(raw.endswith(b"\n"))
        self.assertEqual(len(self.ledger), 40)
        with open(self.ledger_path, "r", encoding="utf-8", newline="") as fh:
            header = fh.readline().strip().split(",")
        self.assertEqual(header, analyze.LEDGER_FIELDS)
        self.assertEqual(len(header), 83)
        by_sport = collections.Counter(r["sport"] for r in self.ledger)
        self.assertEqual(dict(by_sport), {
            "NBA": 8, "NFL": 8, "NHL": 8, "NCAAB": 8, "NCAAF": 8,
        })
        self.assertEqual(self.ledger[0]["variant_id"],
                         "w1160_nba_g0_yes_prop_under96_proxy")
        self.assertEqual(self.ledger[-1]["variant_id"],
                         "w1160_ncaaf_dabble16_top_ask")
        for row in self.ledger:
            self.assertRegex(row["variant_id"],
                             r"^w1160_(nba|nfl|nhl|ncaab|ncaaf)_")
            self.assertFalse(row["training_selected"] == "true" and
                             row["verdict"] == "NOMINATED_FOR_FORWARD_PAPER")
        self.assertEqual(self.report.splitlines()[0], EXPECTED_FIRST_LINE)
        self.assertNotIn("\r", self.report)
        for key in analyze.VARIANT_SPECS:
            self.assertIn(key["key"], self.report)
        for needle in (
            "NO NOMINATION", "40 predeclared per-sport variants",
            "50,022", "2,260 NFL `KXNFLRECYDS-*` rows discarded",
            "MLB absent", "Strict sport isolation",
            "1c2ae1c77fc68815651d1cb57133ef42b8ee41e9ae0ece7c909fb7845d5dca28",
            "all six named sources are absent locally",
            "2,048", "1,831", "217", "-$16.82",
            "Dabble 16-leg accuracy", "Protected star floors",
            "extreme-tail game boosters", "Combo multiplier efficiency",
            "Pre-bet / post-mortem auditing", "Shadow-output schema",
            "cla832.leg_audit.v1", "cla832.ticket_audit.v1",
            "cla832.dabble16.v1", "t-stat **≥ 3**",
            "No live action", "Blaine's approval",
            "0.07*P*(1-P)", "NOT ×100",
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
