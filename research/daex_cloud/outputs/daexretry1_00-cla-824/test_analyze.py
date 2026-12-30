"""Deterministic tests for daexretry1_00-cla-824."""

from __future__ import annotations

import csv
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


class Cla824Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.summary = analyze.analyze()
        cls.ledger_path = os.path.join(HERE, "variant_ledger.csv")
        cls.report_path = os.path.join(HERE, "report.md")
        with open(cls.ledger_path, "r", encoding="utf-8", newline="") as fh:
            cls.ledger = list(csv.DictReader(fh))
        with open(cls.report_path, "r", encoding="utf-8", newline="") as fh:
            cls.report = fh.read()
        cls.by_sport = cls.summary["per_sport"]

    def test_isolation_checksum_ticker_and_split_counts(self):
        s = self.summary
        ds = s["data_source"]
        self.assertEqual(s["lane_task"], "daexretry1_00-cla-824")
        self.assertTrue(ds["full_dataset_sha256_verified"])
        self.assertEqual(
            ds["full_dataset_sha256"],
            "1c2ae1c77fc68815651d1cb57133ef42b8ee41e9ae0ece7c909fb7845d5dca28",
        )
        self.assertFalse(ds["fallback_used"])
        self.assertFalse(ds["network_retrieval_used"])
        self.assertEqual(ds["source_rows"], 50022)
        self.assertEqual(ds["source_sport_counts"], {
            "NBA": 13615, "NCAAB": 17478, "NCAAF": 10816, "NFL": 5910,
            "NHL": 2203,
        })
        self.assertEqual(s["present_sports"],
                         ["NBA", "NFL", "NHL", "NCAAB", "NCAAF"])
        self.assertEqual(s["absent_sports"], ["MLB"])
        self.assertTrue(s["strict_isolation"])
        for rel, info in s["derived_input_audit"].items():
            self.assertFalse(info["exists"], rel)
            self.assertFalse(info["used"], rel)
        self.assertEqual(s["ledger_row_count"], 35)
        self.assertEqual(s["ledger_fields_count"], 106)
        self.assertEqual(s["new_variant_count"], 35)
        self.assertEqual(s["cumulative_retry_variant_count"], 70)
        # Isolation and per-sport metrics.
        nba = self.by_sport["NBA"]["coverage"]
        nfl = self.by_sport["NFL"]
        nhl = self.by_sport["NHL"]["coverage"]
        ncaab = self.by_sport["NCAAB"]["coverage"]
        ncaaf = self.by_sport["NCAAF"]["coverage"]
        self.assertEqual(nba["rows_by_split"],
                         {"train": 0, "test": 4657, "holdout": 8958})
        self.assertEqual(nba["player_rows_by_split"],
                         {"train": 0, "test": 0, "holdout": 6105})
        self.assertEqual(nfl["raw_sport_rows"], 5910)
        self.assertEqual(nfl["ticker_mismatch_count"], 2260)
        self.assertEqual(nfl["ticker_mismatch_prefixes"],
                         {"KXNFLRECYDS": 2260})
        self.assertEqual(nfl["parsed_used_rows"], 3650)
        self.assertEqual(nfl["coverage"]["rows_by_split"],
                         {"train": 234, "test": 2913, "holdout": 503})
        self.assertEqual(nhl["rows_by_split"],
                         {"train": 0, "test": 702, "holdout": 1501})
        self.assertEqual(ncaab["rows_by_split"],
                         {"train": 2004, "test": 9644, "holdout": 5830})
        self.assertEqual(ncaab["player_rows_by_split"],
                         {"train": 0, "test": 0, "holdout": 0})
        self.assertEqual(ncaaf["rows_by_split"],
                         {"train": 523, "test": 10293, "holdout": 0})
        self.assertEqual(ncaaf["player_rows_by_split"],
                         {"train": 0, "test": 0, "holdout": 0})
        self.assertEqual(
            ncaab["duplicate_exposure"]["duplicate_tickers"], 7)
        self.assertEqual(
            ncaaf["duplicate_exposure"]["duplicate_tickers"], 9)
        self.assertEqual(
            nfl["coverage"]["duplicate_exposure"]["max_legs_per_game"], 61)
        self.assertFalse(self.by_sport["NBA"]["training_selection_possible"])
        self.assertFalse(self.by_sport["NCAAF"]["training_selection_possible"])

    def test_walk_forward_calibration_chronology_and_summary(self):
        # First date prediction equals ask; later date uses only earlier outcome.
        rows = [
            {"date": "2026-10-01", "sport": "NBA", "side": "yes",
             "stat_family": "Total", "is_player": 0, "ask": 0.90,
             "fee": 0.0063, "outcome_hit": 1},
            {"date": "2026-10-01", "sport": "NBA", "side": "yes",
             "stat_family": "Total", "is_player": 0, "ask": 0.90,
             "fee": 0.0063, "outcome_hit": 0},
            {"date": "2026-10-02", "sport": "NBA", "side": "yes",
             "stat_family": "Total", "is_player": 0, "ask": 0.90,
             "fee": 0.0063, "outcome_hit": 1},
        ]
        meta = analyze.annotate_walk_forward(rows)
        self.assertEqual(meta["prior_k"], 10.0)
        self.assertEqual(meta["n_dates"], 2)
        self.assertAlmostEqual(rows[0]["p_walk"], 0.90)
        self.assertAlmostEqual(rows[1]["p_walk"], 0.90)
        # Same-date rows did not leak into one another; day2 sees day1 hit only.
        self.assertAlmostEqual(rows[2]["walk_prior_n"], 2.0)
        self.assertAlmostEqual(rows[2]["p_walk"],
                               (1.0 + 10.0 * 0.90) / 12.0)
        # Walk-forward calibration summary check values.
        nba = self.by_sport["NBA"]["coverage"]["calibration_by_split"]
        self.assertEqual(nba["test"]["n"], 4657)
        self.assertAlmostEqual(nba["test"]["brier_p_walk"],
                               0.1005476066, places=8)
        self.assertAlmostEqual(nba["test"]["brier_ask"],
                               0.0996543698, places=8)
        self.assertAlmostEqual(nba["test"]["calib_residual_p_hit_pp"],
                               -0.5813252973, places=6)
        nfl = self.by_sport["NFL"]["coverage"]["calibration_by_split"]
        self.assertEqual(nfl["train"]["n"], 234)
        self.assertAlmostEqual(nfl["train"]["brier_improvement_p_vs_ask"],
                               8.0655225311e-06, places=10)
        self.assertAlmostEqual(nfl["holdout"]["brier_improvement_p_vs_ask"],
                               -0.0024117261, places=8)
        ncaaf = self.by_sport["NCAAF"]["coverage"]["calibration_by_split"]
        self.assertEqual(ncaaf["test"]["n"], 10293)
        self.assertAlmostEqual(ncaaf["test"]["brier_p_walk"],
                               0.1105516078, places=8)
        self.assertAlmostEqual(ncaaf["test"]["brier_improvement_p_vs_ask"],
                               0.0002855340, places=8)
        ncaab = self.by_sport["NCAAB"]["coverage"]["calibration_by_split"]
        self.assertAlmostEqual(ncaab["holdout"]["brier_p_walk"],
                               0.0953828960, places=8)
        self.assertAlmostEqual(ncaab["holdout"]["calib_residual_p_hit_pp"],
                               -0.8889147937, places=6)

    def test_variants_verdicts_and_dabble16_pwalk(self):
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
                "KILLED_TEST_NONPOSITIVE": 4,
                "NO_NOMINATION_INSUFFICIENT_SAMPLE_OR_SPLIT": 3,
            },
        })
        self.assertEqual(s["verdict_summary_overall_administrative_only"], {
            "KILLED_TEST_NONPOSITIVE": 20,
            "NO_NOMINATION_INSUFFICIENT_SAMPLE_OR_SPLIT": 15,
        })
        self.assertEqual(s["variant_count_by_sport"], {
            "NBA": 7, "NFL": 7, "NHL": 7, "NCAAB": 7, "NCAAF": 7,
        })
        # All seven protected-floor/right-tail player-prop variants are empty
        # for NCAAB/NCAAF and empty in test for NBA/NHL.
        for sport in ("NCAAB", "NCAAF"):
            for row in self.by_sport[sport]["ledger_rows"]:
                if ("protected_floor" in row["variant_key"]
                        or "right_tail" in row["variant_key"]):
                    self.assertEqual(int(row["train_n"]), 0)
                    self.assertEqual(int(row["test_n"]), 0)
                    self.assertEqual(int(row["holdout_n"]), 0)
        nfl = self.by_sport["NFL"]
        rt = nfl["variant_metrics"][
            "cla824_nfl_walk_pcal_right_tail_yes_89_93"
        ]
        self.assertEqual((rt["train"]["n"], rt["test"]["n"],
                          rt["holdout"]["n"]), (10, 139, 0))
        self.assertAlmostEqual(rt["test"]["mean_profit"], 0.02685519, places=8)
        self.assertAlmostEqual(rt["train"]["mean_profit"], -0.105350, places=6)
        ncaaf = self.by_sport["NCAAF"]
        dab = ncaaf["variant_metrics"][
            "cla824_ncaaf_dabble16_walk_pcal_ranked"
        ]
        self.assertEqual((dab["train"]["n"], dab["test"]["n"],
                          dab["holdout"]["n"]), (96, 160, 0))
        self.assertAlmostEqual(dab["test"]["mean_profit"], 0.01568764, places=8)
        self.assertAlmostEqual(dab["train"]["mean_profit"], -0.05924355, places=8)
        # Exact-16 ticket summaries.
        nba_d = self.by_sport["NBA"]["coverage"]["dabble16"]
        self.assertEqual(
            (nba_d["tickets_by_split"]["test"]["n_tickets"],
             nba_d["tickets_by_split"]["test"]["all16_hits"]), (16, 3))
        self.assertAlmostEqual(
            nba_d["tickets_by_split"]["test"]["all16_hit_rate"], 0.1875)
        self.assertAlmostEqual(
            nba_d["tickets_by_split"]["test"]["mean_product_p_walk"],
            0.3026022188, places=8)
        self.assertEqual(
            (nba_d["tickets_by_split"]["holdout"]["n_tickets"],
             nba_d["tickets_by_split"]["holdout"]["all16_hits"]), (11, 5))
        nfl_d = self.by_sport["NFL"]["coverage"]["dabble16"]
        self.assertEqual(
            (nfl_d["tickets_by_split"]["test"]["n_tickets"],
             nfl_d["tickets_by_split"]["test"]["all16_hits"]), (3, 0))
        ncaab_d = self.by_sport["NCAAB"]["coverage"]["dabble16"]
        self.assertEqual(
            (ncaab_d["tickets_by_split"]["test"]["n_tickets"],
             ncaab_d["tickets_by_split"]["test"]["all16_hits"]), (27, 11))
        self.assertEqual(
            (ncaab_d["tickets_by_split"]["holdout"]["n_tickets"],
             ncaab_d["tickets_by_split"]["holdout"]["all16_hits"]), (19, 8))
        self.assertEqual(
            len(nfl_d["skipped_dates"]),
            len(self.by_sport["NFL"]["coverage"]["dabble16"]["skipped_dates"]),
        )
        self.assertEqual(
            [len(self.by_sport[s]["coverage"]["dabble16"]["skipped_dates"])
             for s in ("NBA", "NFL", "NHL", "NCAAB", "NCAAF")],
            [28, 35, 27, 111, 42],
        )

    def test_compliance_ladder_supply_and_prior_red_team(self):
        nba_l = self.by_sport["NBA"]["coverage"]["compliance_ladder_supply"]
        self.assertAlmostEqual(
            nba_l["strict_one_per_game"]["test"]["max_posted_gross"],
            4.6469374519, places=6)
        self.assertEqual(
            nba_l["strict_one_per_game"]["test"]["dates_ge_rung"]["100"], 0)
        self.assertEqual(
            nba_l["two_per_game_independent"]["test"]
            ["n_dates_independence_ok"], 0)
        self.assertEqual(
            nba_l["two_per_game_independent"]["test"]
            ["n_dates_independence_veto"], 33)
        ncaab_l = self.by_sport["NCAAB"]["coverage"]["compliance_ladder_supply"]
        self.assertEqual(
            ncaab_l["strict_one_per_game"]["test"]["dates_ge_rung"]["100"],
            11,
        )
        self.assertAlmostEqual(
            ncaab_l["strict_one_per_game"]["test"]["max_posted_gross"],
            68270.9409137, places=3)
        ncaaf_l = self.by_sport["NCAAF"]["coverage"]["compliance_ladder_supply"]
        self.assertEqual(
            ncaaf_l["strict_one_per_game"]["test"]["dates_ge_rung"]["1000"],
            8,
        )
        self.assertEqual(
            (ncaaf_l["strict_one_per_game"]["test"]
             ["n_dates_independence_ok"],
             ncaaf_l["strict_one_per_game"]["test"]
             ["n_dates_independence_veto"]), (18, 25))
        self.assertEqual(
            ncaaf_l["two_per_game_independent"]["test"]
            ["n_dates_independence_ok"], 0)

        pr = self.summary["prior_red_team"]
        self.assertEqual(pr["candidate_id"],
                         "cla823_nfl_right_tail_breakout_proxy_yes_89_93")
        self.assertEqual(pr["comparison_field_count"], 82)
        self.assertEqual(pr["comparison_diffs"], {})
        self.assertTrue(pr["all_compared_fields_exact"])
        self.assertEqual(pr["recomputed_by_split"]["train"]["n"], 10)
        self.assertEqual(pr["recomputed_by_split"]["test"]["n"], 161)
        self.assertEqual(pr["recomputed_by_split"]["holdout"]["n"], 0)
        self.assertAlmostEqual(
            pr["recomputed_by_split"]["train"]["mean_profit"],
            -0.10534970, places=8)
        self.assertAlmostEqual(
            pr["recomputed_by_split"]["test"]["mean_profit"],
            0.02790407, places=8)
        self.assertAlmostEqual(
            pr["recomputed_by_split"]["test"]["reported_se"],
            0.01920580, places=8)
        self.assertAlmostEqual(pr["recomputed_pooled"]["mean_profit"],
                               0.02011145, places=8)
        self.assertEqual(pr["duplicate_exposure"]["selected"]["n"], 171)
        self.assertEqual(
            pr["duplicate_exposure"]["selected"]["games_with_multi_legs"], 50)
        self.assertEqual(
            pr["duplicate_exposure"]["selected"]["max_legs_per_game"], 7)
        self.assertAlmostEqual(pr["correlation"]["test"]["ratio"],
                               1.00853235, places=6)
        self.assertAlmostEqual(pr["correlation"]["train"]["ratio"],
                               0.81422441, places=6)
        self.assertAlmostEqual(
            pr["calibration"]["test"]["calib_residual_pp"], 3.39751553,
            places=6)
        self.assertFalse(pr["leakage"]["fitted_model"])
        self.assertTrue(pr["leakage"]["strict_sport_only"])
        self.assertFalse(pr["leakage"]["sharp_odds_available"])
        self.assertFalse(pr["leakage"]["devig_performed"])

    def test_ledger_report_deliverables_and_lf(self):
        with open(self.ledger_path, "rb") as fh:
            raw = fh.read()
        self.assertNotIn(b"\r\n", raw)
        self.assertTrue(raw.endswith(b"\n"))
        self.assertEqual(len(self.ledger), 35)
        self.assertEqual(len(analyze.LEDGER_FIELDS), 106)
        self.assertEqual(list(self.ledger[0].keys()), analyze.LEDGER_FIELDS)
        self.assertEqual(self.ledger[0]["variant_id"],
                         "cla824_nba_walk_pcal_protected_floor_yes_ge93")
        self.assertEqual(
            self.ledger[-1]["variant_id"],
            "cla824_ncaaf_dabble16_walk_pcal_ranked",
        )
        self.assertEqual(self.report.splitlines()[0], EXPECTED_FIRST_LINE)
        self.assertNotIn("\r", self.report)
        for row in self.ledger:
            self.assertIn(row["variant_key"], self.report)
            self.assertIn(row["sport"], self.report)
        for needle in (
            "NO NOMINATION — 20 `KILLED_TEST_NONPOSITIVE`, 15 "
            "`NO_NOMINATION_INSUFFICIENT_SAMPLE_OR_SPLIT`, 0 nominated",
            "50,022", "39,206", "2,260", "KXNFLRECYDS",
            "chronological walk-forward", "p_walk",
            "exactly 16", "NO_SLIP", "*PROT", "Protected Picks",
            "100x", "250x", "500x", "1000x", "NOT_BUILDABLE",
            "t-stat >= 3", "worked examples", "Worked examples",
            "cla824.walk_cal.v1", "cla824.leg_rules.v1",
            "cla824.compliance_ladder.v1", "cla824.dabble16.v1",
            "cla824.postmortem.v1", "git commits were made", "no live action",
            "Blaine's approval",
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
