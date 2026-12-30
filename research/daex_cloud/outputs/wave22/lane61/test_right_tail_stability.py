import importlib.util
import sys
import unittest
from dataclasses import replace
from datetime import date
from pathlib import Path

sys.dont_write_bytecode = True

SCRIPT = Path(__file__).with_name("right_tail_stability.py")
SPEC = importlib.util.spec_from_file_location("lane61_stability", SCRIPT)
audit = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = audit
SPEC.loader.exec_module(audit)


def make_row(
    *,
    sport="NBA",
    day="2026-10-31",
    p=0.94,
    spread=0.02,
    hit=1,
    row_id="F0001",
):
    return audit.LegRow(
        sport=sport,
        date=day,
        row_id=row_id,
        ticker=f"KX{sport}-{row_id}*PROT",
        side="YES",
        leg_type="player_prop",
        p=p,
        bid=round(p - spread, 4),
        ask=p,
        spread_width=spread,
        outcome_hit=hit,
    )


class Lane61StabilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = audit.generate_rows()
        cls.ledger, cls.assessment = audit.build_ledger(cls.rows)
        cls.by_sport = {
            sport: [r for r in cls.ledger if r["sport"] == sport]
            for sport in audit.SPORTS
        }

    def test_fee_exact_dollars_without_100x(self):
        fee = audit.taker_fee(0.90)
        self.assertAlmostEqual(fee, 0.0063, places=12)
        self.assertAlmostEqual(fee, 0.07 * 0.90 * 0.10, places=12)
        self.assertNotAlmostEqual(fee, 0.63, places=3)
        self.assertAlmostEqual(audit.yes_profit(1, 0.90), 0.0937, places=12)
        self.assertAlmostEqual(audit.yes_profit(0, 0.90), -0.9063, places=12)

    def test_invalid_prices_rejected(self):
        for bad in (0, 1, -0.1, 1.4, float("nan"), float("inf"), True, "0.9"):
            with self.subTest(price=bad), self.assertRaises(ValueError):
                audit.taker_fee(bad)

    def test_row_validation_rejects_bad_fields(self):
        self.assertEqual(audit.validate_row(make_row()).sport, "NBA")
        bad_rows = [
            make_row(sport="SOCCER"),
            make_row(day="2026-12-27"),
            make_row(p=0.0),
            make_row(p=1.0),
            make_row(hit=2),
            replace(make_row(), ticker="KXNBA-NOPROT"),
            replace(make_row(), bid=0.96),
            replace(make_row(), spread_width=0.09),
            replace(make_row(), side="NO"),
            replace(make_row(), leg_type="game_line"),
        ]
        for bad in bad_rows:
            with self.subTest(row=bad), self.assertRaises(ValueError):
                audit.validate_row(bad)

    def test_sport_gate(self):
        for sport in audit.SPORTS:
            self.assertEqual(audit.validate_sport(sport), sport)
            self.assertEqual(audit.validate_sport(f" {sport.lower()} "), sport)
        for banned in ("SOCCER", "TENNIS", "UFC", "soccer", "Tennis", "ufc"):
            with self.subTest(sport=banned), self.assertRaises(ValueError):
                audit.validate_sport(banned)
        with self.assertRaises(ValueError):
            audit.validate_sport("BOXING")

    def test_date_windows_and_holdout_gate(self):
        self.assertEqual(audit.window_of("2026-10-31"), "first_half")
        self.assertEqual(audit.window_of("2026-11-01"), "second_half")
        self.assertEqual(audit.window_of("2026-11-30"), "second_half")
        self.assertEqual(audit.window_of("2026-12-01"), "historical")
        self.assertEqual(audit.window_of("2026-12-26"), "historical")
        for bad in (
            "2026-12-27",
            "2027-01-15",
            "2027-02-25",
            "2027-02-26",
            "2026-1-02",
            "not-a-date",
        ):
            with self.subTest(day=bad), self.assertRaises(ValueError):
                audit.window_of(bad)
        for bad in (None, 20261031):
            with self.subTest(day=bad), self.assertRaises(ValueError):
                audit.window_of(bad)

    def test_calibration_ece_and_brier_known_example(self):
        rows = [make_row(p=0.80, hit=1), make_row(p=0.20, hit=0)]
        cal = audit.calibration(rows)
        self.assertAlmostEqual(cal["brier"], 0.04, places=12)
        self.assertAlmostEqual(cal["ece"], 0.20, places=12)
        empty = audit.calibration([])
        self.assertIsNone(empty["ece"])
        self.assertIsNone(empty["brier"])

    def test_variant_grid_six_per_sport(self):
        defs = audit.variant_defs()
        self.assertEqual(len(defs), 6)
        self.assertEqual(len({d["variant_id"] for d in defs}), 6)
        expected = set()
        for threshold in (0.90, 0.93, 0.95):
            for cap in (None, 0.02):
                expected.add((threshold, cap))
        self.assertEqual({(d["min_p"], d["spread_max"]) for d in defs}, expected)
        self.assertEqual(len(defs) * len(audit.SPORTS), 36)

    def test_selection_thresholds_spread_and_window(self):
        rows = [
            make_row(day="2026-10-15", p=0.89, spread=0.01),
            make_row(day="2026-10-15", p=0.90, spread=0.03),
            make_row(day="2026-10-15", p=0.93, spread=0.02),
            make_row(day="2026-11-15", p=0.95, spread=0.01),
            make_row(day="2026-12-10", p=0.96, spread=0.01),
        ]
        full = audit.select_variant(rows, min_p=0.90, spread_max=None, window="train")
        self.assertEqual(len(full), 3)
        first = audit.select_variant(rows, min_p=0.90, spread_max=None, window="first_half")
        self.assertEqual(len(first), 2)
        second = audit.select_variant(rows, min_p=0.95, spread_max=0.02, window="second_half")
        self.assertEqual(len(second), 1)
        hist = audit.select_variant(rows, min_p=0.95, spread_max=None, window="historical")
        self.assertEqual(len(hist), 1)
        tight = audit.select_variant(rows, min_p=0.93, spread_max=0.02, window="train")
        self.assertEqual(len(tight), 2)
        self.assertTrue(all(r.spread_width <= 0.02 + 1e-12 for r in tight))

    def test_stability_rule_boundaries(self):
        base_full = {"n": 200, "net": 0.01}
        base_first = {"n": 80, "net": 0.01}
        base_second = {"n": 80, "net": 0.01}
        verdict, f_ok, hn_ok, hnet_ok = audit.stability_verdict(
            base_full, base_first, base_second
        )
        self.assertEqual(verdict, "NOMINATE_FOR_FORWARD_PAPER_TEST")
        self.assertTrue(f_ok and hn_ok and hnet_ok)
        cases = [
            ({"n": 199, "net": 0.01}, base_first, base_second, False, True, True),
            ({"n": 200, "net": 0.0}, base_first, base_second, False, True, True),
            (base_full, {"n": 79, "net": 0.01}, base_second, True, False, True),
            (base_full, base_first, {"n": 79, "net": 0.01}, True, False, True),
            (base_full, {"n": 80, "net": 0.0}, base_second, True, True, False),
            (base_full, base_first, {"n": 80, "net": -0.01}, True, True, False),
        ]
        for full, first, second, ef, ehn, ehm in cases:
            with self.subTest(full=full, first=first, second=second):
                v, f_ok, hn_ok, hm_ok = audit.stability_verdict(full, first, second)
                self.assertEqual(v, "KILL")
                self.assertEqual((f_ok, hn_ok, hm_ok), (ef, ehn, ehm))

    def test_full_positive_but_second_half_negative_is_killed(self):
        full = {"n": 300, "net": 0.50}
        first = {"n": 150, "net": 1.00}
        second = {"n": 150, "net": -0.50}
        verdict, f_ok, hn_ok, hnet_ok = audit.stability_verdict(full, first, second)
        self.assertEqual(verdict, "KILL")
        self.assertTrue(f_ok)
        self.assertTrue(hn_ok)
        self.assertFalse(hnet_ok)

    def test_generated_rows_constraints(self):
        self.assertGreater(len(self.rows), 0)
        self.assertEqual({r.sport for r in self.rows}, set(audit.SPORTS))
        for sport in audit.SPORTS:
            sport_rows = [r for r in self.rows if r.sport == sport]
            for window in ("first_half", "second_half", "historical"):
                self.assertTrue(
                    any(audit.window_of(r.date) == window for r in sport_rows),
                    msg=(sport, window),
                )
        for row in self.rows:
            audit.validate_row(row)
            day = date.fromisoformat(row.date)
            self.assertLessEqual(day, audit.LAST_SYNTH_DATE)
            self.assertNotEqual(audit.HOLD_START <= day <= audit.HOLD_END, True)
            self.assertTrue(row.ticker.endswith("*PROT"))
            self.assertEqual(row.side, "YES")

    def test_train_only_ignores_historical_outcomes(self):
        changed = [
            replace(r, outcome_hit=0)
            if audit.window_of(r.date) == "historical"
            else r
            for r in self.rows
        ]
        ledger2, assessment2 = audit.build_ledger(changed)
        self.assertEqual(assessment2, self.assessment)
        for left, right in zip(self.ledger, ledger2):
            self.assertEqual(left["variant_id"], right["variant_id"])
            self.assertEqual(left["train_n"], right["train_n"])
            self.assertEqual(left["train_net_profit"], right["train_net_profit"])
            self.assertEqual(left["variant_verdict"], right["variant_verdict"])
            self.assertEqual(left["sport_stability_verdict"], right["sport_stability_verdict"])

    def test_ledger_shape_and_variant_coverage(self):
        self.assertEqual(len(self.ledger), 36)
        ids = {d["variant_id"] for d in audit.variant_defs()}
        for sport in audit.SPORTS:
            rows = self.by_sport[sport]
            self.assertEqual(len(rows), 6)
            self.assertEqual({r["variant_id"] for r in rows}, ids)
            for r in rows:
                self.assertEqual(r["synthetic_label"], "SYNTHETIC")
                self.assertIn(r["variant_verdict"], (audit.NOMINATE, audit.KILL))
                self.assertIn(r["sport_stability_verdict"], (audit.NOMINATE, audit.KILL))

    def test_sport_verdicts_and_changed_sport(self):
        self.assertEqual(
            self.assessment["current"],
            {
                "NBA": audit.NOMINATE,
                "NFL": audit.NOMINATE,
                "NHL": audit.KILL,
                "NCAAB": audit.NOMINATE,
                "NCAAF": audit.KILL,
                "MLB": audit.NOMINATE,
            },
        )
        self.assertEqual(self.assessment["changed_sports"], ["NCAAF"])
        self.assertEqual(self.assessment["verdict"], "PARTIAL")

    def test_ncaaf_full_positive_but_unstable(self):
        records = [r for r in self.by_sport["NCAAF"] if r["variant_id"] == "P_GE_90_SPREAD_ANY"]
        self.assertEqual(len(records), 1)
        r = records[0]
        self.assertGreaterEqual(r["train_n"], 200)
        self.assertGreater(r["train_net_profit"], 0.0)
        self.assertGreater(r["first_half_n"], 80)
        self.assertGreater(r["first_half_net_profit"], 0.0)
        self.assertGreater(r["second_half_n"], 80)
        self.assertLessEqual(r["second_half_net_profit"], 0.0)
        self.assertTrue(r["full_n_ok"])
        self.assertTrue(r["halves_n_ok"])
        self.assertFalse(r["halves_net_ok"])
        self.assertEqual(r["variant_verdict"], audit.KILL)
        self.assertEqual(r["sport_stability_verdict"], audit.KILL)
        self.assertTrue(r["sport_verdict_changed"])

    def test_nhl_killed_under_stability(self):
        self.assertEqual(
            next(r for r in self.by_sport["NHL"])["sport_stability_verdict"], audit.KILL
        )
        records = [r for r in self.by_sport["NHL"] if r["train_n"] >= audit.MIN_FULL_N]
        self.assertTrue(records)
        for r in records:
            self.assertFalse(
                r["variant_verdict"] == audit.NOMINATE
                and r["halves_net_ok"]
                and r["full_n_ok"]
            )

    def test_nominated_sports_have_stable_variant(self):
        for sport in ("NBA", "NFL", "NCAAB", "MLB"):
            qualifying = [
                r
                for r in self.by_sport[sport]
                if r["variant_verdict"] == audit.NOMINATE
                and r["train_n"] >= 200
                and r["train_net_profit"] > 0.0
                and r["first_half_n"] >= 80
                and r["second_half_n"] >= 80
                and r["first_half_net_profit"] > 0.0
                and r["second_half_net_profit"] > 0.0
            ]
            self.assertTrue(qualifying, msg=sport)

    def test_calibration_reported_by_sport(self):
        for sport in audit.SPORTS:
            rec = self.by_sport[sport][0]
            ece = rec["sport_train_ece"]
            brier = rec["sport_train_brier"]
            self.assertIsNotNone(ece)
            self.assertIsNotNone(brier)
            self.assertGreaterEqual(ece, 0.0)
            self.assertLessEqual(ece, 1.0)
            self.assertGreaterEqual(brier, 0.0)
            self.assertLessEqual(brier, 1.0)
            expected_n = (
                audit.SYNTH_PLANS[sport]["first"][0]
                + audit.SYNTH_PLANS[sport]["second"][0]
            )
            self.assertEqual(rec["sport_train_n"], expected_n)

    def test_row_net_profit_formula_without_100x(self):
        for row in self.rows[:200]:
            fee = 0.07 * row.p * (1.0 - row.p)
            expected = row.outcome_hit - row.p - fee
            self.assertAlmostEqual(
                audit.yes_profit(row.outcome_hit, row.p), expected, places=12
            )
            self.assertNotAlmostEqual(
                audit.yes_profit(row.outcome_hit, row.p),
                row.outcome_hit - row.p - 100.0 * fee,
                places=3,
            )

    def test_summary_gross_net_and_fee_aggregation(self):
        rows = [
            make_row(day="2026-10-20", p=0.90, spread=0.01, hit=1),
            make_row(day="2026-11-10", p=0.90, spread=0.03, hit=1),
        ]
        s = audit.summarize(rows)
        self.assertEqual(s["n"], 2)
        self.assertEqual(s["hits"], 2)
        self.assertAlmostEqual(s["gross"], 0.20, places=12)
        self.assertAlmostEqual(
            s["net"], 2.0 * (1.0 - 0.90 - audit.taker_fee(0.90)), places=12
        )
        self.assertAlmostEqual(
            s["fee_total"], 2.0 * audit.taker_fee(0.90), places=12
        )

    def test_empty_summary_is_killed(self):
        s = audit.summarize([])
        self.assertEqual(s["n"], 0)
        self.assertIsNone(s["hit_rate"])
        verdict, full_ok, halves_n_ok, halves_net_ok = audit.stability_verdict(
            s, s, s
        )
        self.assertEqual(verdict, audit.KILL)
        self.assertFalse(full_ok or halves_n_ok or halves_net_ok)

    def test_rebuild_deterministic(self):
        rows2 = audit.generate_rows()
        ledger2, assessment2 = audit.build_ledger(rows2)
        self.assertEqual(ledger2, self.ledger)
        self.assertEqual(assessment2, self.assessment)


if __name__ == "__main__":
    unittest.main()
