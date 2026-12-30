import importlib.util
import math
import sys
import unittest
from dataclasses import replace
from datetime import date
from pathlib import Path

sys.dont_write_bytecode = True

SCRIPT = Path(__file__).with_name("calibration_recheck.py")
SPEC = importlib.util.spec_from_file_location("lane55_recheck", SCRIPT)
audit = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = audit
SPEC.loader.exec_module(audit)


def make_row(
    *,
    sport="NBA",
    day="2026-11-30",
    p=0.94,
    spread=0.02,
    hit=1,
    row_id="T0000",
    split=None,
):
    if split is None:
        split = audit.split_for_date(day)
    return audit.Row(
        sport=sport,
        date=day,
        split=split,
        row_id=row_id,
        ticker=f"KX{sport}-{row_id}*PROT",
        side="YES",
        leg_type="player_prop",
        predicted_probability=p,
        bid=round(p - spread, 4),
        ask=p,
        spread_width=spread,
        outcome_hit=hit,
    )


class Lane55CalibrationRecheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = audit.generate_rows()
        cls.ledger, cls.assessment = audit.build_ledger(cls.rows)
        cls.by_sport = {
            sport: [row for row in cls.ledger if row["sport"] == sport]
            for sport in audit.CORE_SPORTS
        }

    def test_fee_exact_dollars_without_100x(self):
        fee = audit.taker_fee(0.90)
        self.assertAlmostEqual(fee, 0.0063, places=12)
        self.assertAlmostEqual(fee, 0.07 * 0.90 * 0.10, places=12)
        self.assertNotAlmostEqual(fee, 0.63, places=3)
        self.assertAlmostEqual(audit.yes_net_profit(1, 0.90), 0.0937, places=12)
        self.assertAlmostEqual(audit.yes_net_profit(0, 0.90), -0.9063, places=12)

    def test_invalid_prices_rejected(self):
        for bad in (0, 1, -0.1, 1.2, float("nan"), float("inf"), True, "0.9"):
            with self.subTest(price=bad), self.assertRaises(ValueError):
                audit.taker_fee(bad)

    def test_row_validation_rejects_bad_fields(self):
        self.assertEqual(audit.validate_row(make_row()).sport, "NBA")
        bad_rows = [
            make_row(sport="SOCCER"),
            make_row(day="2026-12-27", split="train"),
            make_row(p=0.0),
            make_row(p=1.0),
            make_row(hit=2),
            make_row(split="historical"),
            replace(make_row(), ticker="KXNBA-NOPROT"),
            replace(make_row(), bid=0.96),
            replace(make_row(), spread_width=0.05),
            replace(make_row(), side="NO"),
            replace(make_row(), leg_type="game_line"),
        ]
        for bad in bad_rows:
            with self.subTest(row=bad), self.assertRaises(ValueError):
                audit.validate_row(bad)

    def test_core_sports_accepted_and_forbidden_sports_rejected(self):
        for sport in audit.CORE_SPORTS:
            self.assertEqual(audit.validate_sport(sport), sport)
            self.assertEqual(audit.validate_sport(f" {sport.lower()} "), sport)
        for bad in ("SOCCER", "TENNIS", "UFC", "soccer", "Tennis", "ufc"):
            with self.subTest(sport=bad), self.assertRaises(ValueError):
                audit.validate_sport(bad)
        with self.assertRaises(ValueError):
            audit.validate_sport("BOXING")

    def test_date_splits_and_holdout_gate(self):
        self.assertEqual(audit.split_for_date("2026-11-30"), "train")
        self.assertEqual(audit.split_for_date("2026-12-01"), "historical")
        self.assertEqual(audit.split_for_date("2026-12-26"), "historical")
        for bad in (
            "2026-12-27",
            "2027-01-15",
            "2027-02-25",
            "2027-02-26",
            "2026-1-02",
            "not-a-date",
        ):
            with self.subTest(day=bad), self.assertRaises(ValueError):
                audit.split_for_date(bad)
        for bad in (None, 20261226):
            with self.subTest(day=bad), self.assertRaises(ValueError):
                audit.split_for_date(bad)

    def test_calibration_ece_and_brier_known_example(self):
        rows = [make_row(p=0.80, hit=1), make_row(p=0.20, hit=0)]
        metrics = audit.calibration_metrics(rows)
        self.assertAlmostEqual(metrics["brier"], 0.04, places=12)
        self.assertAlmostEqual(metrics["ece"], 0.20, places=12)
        empty = audit.calibration_metrics([])
        self.assertIsNone(empty["ece"])
        self.assertIsNone(empty["brier"])

    def test_variant_definitions_six_per_sport(self):
        variants = audit.variant_definitions()
        self.assertEqual(len(variants), 6)
        self.assertEqual(len({v["variant_id"] for v in variants}), 6)
        expected = set()
        for threshold in (0.90, 0.93, 0.95):
            for cap in (None, 0.02):
                expected.add((threshold, cap))
        self.assertEqual({(v["min_p"], v["spread_max"]) for v in variants}, expected)
        self.assertEqual(len(variants) * len(audit.CORE_SPORTS), 36)

    def test_selection_thresholds_and_spread_filter(self):
        rows = [
            make_row(day="2026-11-20", p=0.89, spread=0.01, split="train"),
            make_row(day="2026-11-20", p=0.90, spread=0.03, split="train"),
            make_row(day="2026-11-20", p=0.93, spread=0.02, split="train"),
            make_row(day="2026-11-20", p=0.95, spread=0.01, split="train"),
            make_row(day="2026-12-10", p=0.96, spread=0.01, split="historical"),
        ]
        any_spread = audit.select_rows(rows, min_p=0.90, spread_max=None, split="train")
        self.assertEqual(len(any_spread), 3)
        tight = audit.select_rows(rows, min_p=0.93, spread_max=0.02, split="train")
        self.assertEqual(len(tight), 2)
        self.assertTrue(all(row.spread_width <= 0.02 + 1e-12 for row in tight))
        self.assertTrue(all(row.split == "train" for row in tight))
        hist = audit.select_rows(rows, min_p=0.95, spread_max=None, split="historical")
        self.assertEqual(len(hist), 1)

    def test_nomination_rules(self):
        positive = {"n": 200, "net_profit": 0.1, "gross_profit": 0.1}
        self.assertEqual(
            audit.verdict_for_summary(positive), "NOMINATE_FOR_FORWARD_PAPER_TEST"
        )
        small = {"n": 199, "net_profit": 10.0, "gross_profit": 10.0}
        self.assertEqual(audit.verdict_for_summary(small), "KILL")
        zero = {"n": 200, "net_profit": 0.0, "gross_profit": 1.0}
        self.assertEqual(audit.verdict_for_summary(zero), "KILL")
        negative = {"n": 200, "net_profit": -0.01, "gross_profit": 1.0}
        self.assertEqual(audit.verdict_for_summary(negative), "KILL")
        self.assertEqual(
            audit.verdict_for_summary(negative, use_net=False),
            "NOMINATE_FOR_FORWARD_PAPER_TEST",
        )

    def test_generated_rows_constraints(self):
        self.assertGreater(len(self.rows), 0)
        sports_seen = {row.sport for row in self.rows}
        self.assertEqual(sports_seen, set(audit.CORE_SPORTS))
        for sport in audit.CORE_SPORTS:
            sport_rows = [row for row in self.rows if row.sport == sport]
            self.assertTrue(any(row.split == "train" for row in sport_rows))
            self.assertTrue(any(row.split == "historical" for row in sport_rows))
            self.assertEqual(len(sport_rows), len([r for r in self.rows if r.sport == sport]))
        for row in self.rows:
            audit.validate_row(row)
            parsed = date.fromisoformat(row.date)
            self.assertLessEqual(parsed, audit.MAX_DATE)
            if row.split == "train":
                self.assertLessEqual(parsed, audit.TRAIN_END)
            else:
                self.assertGreaterEqual(parsed, audit.HIST_START)
            self.assertTrue(row.ticker.endswith("*PROT"))
            self.assertEqual(row.side, "YES")

    def test_train_only_selection_ignores_historical_changes(self):
        altered = [
            replace(row, outcome_hit=0) if row.split == "historical" else row
            for row in self.rows
        ]
        ledger2, assessment2 = audit.build_ledger(altered)
        self.assertEqual(assessment2["sport_verdicts"], self.assessment["sport_verdicts"])
        self.assertEqual(assessment2["verdict"], self.assessment["verdict"])
        for left, right in zip(self.ledger, ledger2):
            self.assertEqual(left["sport"], right["sport"])
            self.assertEqual(left["variant_id"], right["variant_id"])
            self.assertEqual(left["train_n"], right["train_n"])
            self.assertEqual(
                left["train_fee_adjusted_net_profit"],
                right["train_fee_adjusted_net_profit"],
            )
            self.assertEqual(
                left["train_variant_verdict"], right["train_variant_verdict"]
            )

    def test_ledger_shape_and_variant_coverage(self):
        self.assertEqual(len(self.ledger), 36)
        variants = {v["variant_id"] for v in audit.variant_definitions()}
        for sport in audit.CORE_SPORTS:
            rows = self.by_sport[sport]
            self.assertEqual(len(rows), 6)
            self.assertEqual({row["variant_id"] for row in rows}, variants)
            for row in rows:
                self.assertEqual(row["synthetic_label"], "SYNTHETIC")
                self.assertIn(
                    row["train_variant_verdict"],
                    ("NOMINATE_FOR_FORWARD_PAPER_TEST", "KILL"),
                )
                self.assertIn(
                    row["sport_train_net_verdict"],
                    ("NOMINATE_FOR_FORWARD_PAPER_TEST", "KILL"),
                )
                self.assertAlmostEqual(row["min_p"], float(row["variant_id"].split("_")[2]) / 100.0)

    def test_sport_verdicts_match_lane49_pattern(self):
        self.assertEqual(
            self.assessment["sport_verdicts"],
            {
                "NBA": "NOMINATE_FOR_FORWARD_PAPER_TEST",
                "NFL": "NOMINATE_FOR_FORWARD_PAPER_TEST",
                "NHL": "KILL",
                "NCAAB": "NOMINATE_FOR_FORWARD_PAPER_TEST",
                "NCAAF": "NOMINATE_FOR_FORWARD_PAPER_TEST",
                "MLB": "NOMINATE_FOR_FORWARD_PAPER_TEST",
            },
        )
        self.assertEqual(self.assessment["verdict"], "REPRODUCED")
        self.assertEqual(self.assessment["disputed_sports"], [])

    def test_fee_adjustment_changes_only_nhl_verdict_vs_gross(self):
        self.assertEqual(self.assessment["fee_changed_sports"], ["NHL"])
        for sport in audit.CORE_SPORTS:
            rows = self.by_sport[sport]
            self.assertTrue(all(row["sport_train_gross_verdict"] == "NOMINATE_FOR_FORWARD_PAPER_TEST" for row in rows))
            expected_net = "KILL" if sport == "NHL" else "NOMINATE_FOR_FORWARD_PAPER_TEST"
            self.assertTrue(all(row["sport_train_net_verdict"] == expected_net for row in rows))
            self.assertTrue(all(row["fee_changes_sport_verdict"] == (sport == "NHL") for row in rows))

    def test_nhl_gross_positive_but_fee_adjusted_nonpositive(self):
        nhl_rows = self.by_sport["NHL"]
        candidates = [
            row
            for row in nhl_rows
            if row["train_n"] >= audit.MIN_TRAIN_N
            and row["train_gross_profit"] > 0.0
        ]
        self.assertTrue(candidates)
        for row in candidates:
            self.assertLessEqual(row["train_fee_adjusted_net_profit"], 0.0)
            self.assertEqual(row["train_variant_verdict"], "KILL")
            self.assertEqual(row["train_gross_variant_verdict"], "NOMINATE_FOR_FORWARD_PAPER_TEST")

    def test_nominated_sports_have_qualifying_variant(self):
        for sport in ("NBA", "NFL", "NCAAB", "NCAAF", "MLB"):
            rows = self.by_sport[sport]
            qualifying = [
                row
                for row in rows
                if row["train_n"] >= audit.MIN_TRAIN_N
                and row["train_fee_adjusted_net_profit"] > 0.0
                and row["train_variant_verdict"] == "NOMINATE_FOR_FORWARD_PAPER_TEST"
            ]
            self.assertTrue(qualifying, msg=sport)

    def test_calibration_metrics_reported_for_every_sport(self):
        for sport in audit.CORE_SPORTS:
            rows = self.by_sport[sport]
            ece = rows[0]["sport_train_ece"]
            brier = rows[0]["sport_train_brier"]
            self.assertIsNotNone(ece)
            self.assertIsNotNone(brier)
            self.assertGreaterEqual(ece, 0.0)
            self.assertLessEqual(ece, 1.0)
            self.assertGreaterEqual(brier, 0.0)
            self.assertLessEqual(brier, 1.0)
            self.assertEqual(rows[0]["sport_train_n"], audit.SPORT_SETTINGS[sport]["n_train"])
            self.assertEqual(
                rows[0]["sport_train_n"],
                sum(1 for row in self.rows if row.sport == sport and row.split == "train"),
            )

    def test_row_profit_formula_without_100x(self):
        for row in self.rows[:200]:
            fee = 0.07 * row.predicted_probability * (1.0 - row.predicted_probability)
            expected = row.outcome_hit - row.predicted_probability - fee
            self.assertAlmostEqual(
                audit.yes_net_profit(row.outcome_hit, row.predicted_probability),
                expected,
                places=12,
            )
            self.assertNotAlmostEqual(
                audit.yes_net_profit(row.outcome_hit, row.predicted_probability),
                row.outcome_hit - row.predicted_probability - 100.0 * fee,
                places=3,
            )

    def test_gross_and_net_profit_aggregation(self):
        rows = [
            make_row(day="2026-11-20", p=0.90, spread=0.01, hit=1),
            make_row(day="2026-11-21", p=0.90, spread=0.03, hit=1),
        ]
        summary = audit.summarize_selection(rows)
        self.assertEqual(summary["n"], 2)
        self.assertEqual(summary["hits"], 2)
        self.assertAlmostEqual(summary["gross_profit"], 0.20, places=12)
        self.assertAlmostEqual(
            summary["net_profit"],
            2.0 * (1.0 - 0.90 - audit.taker_fee(0.90)),
            places=12,
        )
        self.assertAlmostEqual(summary["fee_drag"], 2.0 * audit.taker_fee(0.90), places=12)

    def test_empty_variant_summary_and_kill(self):
        summary = audit.summarize_selection([])
        self.assertEqual(summary["n"], 0)
        self.assertIsNone(summary["hit_rate"])
        self.assertEqual(audit.verdict_for_summary(summary), "KILL")

    def test_ledger_rebuild_is_deterministic(self):
        rows2 = audit.generate_rows()
        ledger2, assessment2 = audit.build_ledger(rows2)
        self.assertEqual(ledger2, self.ledger)
        self.assertEqual(assessment2, self.assessment)


if __name__ == "__main__":
    unittest.main()
