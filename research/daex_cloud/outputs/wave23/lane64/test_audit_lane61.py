import importlib.util
import sys
import unittest
from dataclasses import replace
from datetime import date
from pathlib import Path

sys.dont_write_bytecode = True

SCRIPT = Path(__file__).with_name("audit_lane61.py")
SPEC = importlib.util.spec_from_file_location("lane64_audit", SCRIPT)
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
    row_id="A0001",
):
    return audit.Row(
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


class Lane64AuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = audit.generate_rows()
        cls.ledger, cls.assessment = audit.build_ledger(cls.rows)
        cls.by_sport = {
            sport: [r for r in cls.ledger if r["sport"] == sport]
            for sport in audit.CORE
        }

    def test_fee_exact_dollars_without_100x(self):
        fee = audit.taker_fee(0.90)
        self.assertAlmostEqual(fee, 0.0063, places=12)
        self.assertAlmostEqual(fee, 0.07 * 0.90 * 0.10, places=12)
        self.assertNotAlmostEqual(fee, 0.63, places=3)
        self.assertAlmostEqual(audit.yes_net_profit(1, 0.90), 0.0937, places=12)
        self.assertAlmostEqual(audit.yes_net_profit(0, 0.90), -0.9063, places=12)

    def test_invalid_prices_rejected(self):
        for bad in (0, 1, -0.05, 1.2, float("nan"), float("inf"), True, "0.9"):
            with self.subTest(price=bad), self.assertRaises(ValueError):
                audit.taker_fee(bad)

    def test_row_validation_rejects_bad_fields(self):
        self.assertEqual(audit.check_row(make_row()).sport, "NBA")
        bad_rows = [
            make_row(sport="SOCCER"),
            make_row(day="2026-12-27"),
            make_row(p=0.0),
            make_row(p=1.0),
            make_row(hit=2),
            replace(make_row(), ticker="KXNBA-NOPROT"),
            replace(make_row(), bid=0.98),
            replace(make_row(), spread_width=0.09),
            replace(make_row(), side="NO"),
            replace(make_row(), leg_type="game_line"),
        ]
        for bad in bad_rows:
            with self.subTest(row=bad), self.assertRaises(ValueError):
                audit.check_row(bad)

    def test_sport_gate(self):
        for sport in audit.CORE:
            self.assertEqual(audit.check_sport(sport), sport)
            self.assertEqual(audit.check_sport(f" {sport.lower()} "), sport)
        for banned in ("SOCCER", "TENNIS", "UFC", "soccer", "Tennis", "ufc"):
            with self.subTest(sport=banned), self.assertRaises(ValueError):
                audit.check_sport(banned)
        with self.assertRaises(ValueError):
            audit.check_sport("BOXING")

    def test_date_phases_and_holdout_gate(self):
        self.assertEqual(audit.phase_of("2026-10-31"), "first_half")
        self.assertEqual(audit.phase_of("2026-11-01"), "second_half")
        self.assertEqual(audit.phase_of("2026-11-30"), "second_half")
        self.assertEqual(audit.phase_of("2026-12-01"), "historical")
        self.assertEqual(audit.phase_of("2026-12-26"), "historical")
        for bad in (
            "2026-12-27",
            "2027-01-15",
            "2027-02-25",
            "2027-02-26",
            "2026-1-02",
            "not-a-date",
        ):
            with self.subTest(day=bad), self.assertRaises(ValueError):
                audit.phase_of(bad)
        for bad in (None, 20261031):
            with self.subTest(day=bad), self.assertRaises(ValueError):
                audit.phase_of(bad)

    def test_calibration_known_values(self):
        rows = [make_row(p=0.80, hit=1), make_row(p=0.20, hit=0)]
        cal = audit.ece_brier(rows)
        self.assertAlmostEqual(cal["brier"], 0.04, places=12)
        self.assertAlmostEqual(cal["ece"], 0.20, places=12)
        empty = audit.ece_brier([])
        self.assertIsNone(empty["ece"])
        self.assertIsNone(empty["brier"])

    def test_variant_grid_six_per_sport(self):
        specs = audit.variant_specs()
        self.assertEqual(len(specs), 6)
        self.assertEqual(len({s["variant_id"] for s in specs}), 6)
        expected = set()
        for threshold in (0.90, 0.93, 0.95):
            for cap in (None, 0.02):
                expected.add((threshold, cap))
        self.assertEqual({(s["min_p"], s["spread_max"]) for s in specs}, expected)
        self.assertEqual(len(specs) * len(audit.CORE), 36)

    def test_selection_thresholds_spread_and_phase(self):
        rows = [
            make_row(day="2026-10-15", p=0.89, spread=0.01),
            make_row(day="2026-10-15", p=0.90, spread=0.03),
            make_row(day="2026-10-15", p=0.93, spread=0.02),
            make_row(day="2026-11-15", p=0.95, spread=0.01),
            make_row(day="2026-12-10", p=0.96, spread=0.01),
        ]
        full = audit.pick_rows(rows, min_p=0.90, spread_max=None, phase="train")
        self.assertEqual(len(full), 3)
        first = audit.pick_rows(rows, min_p=0.90, spread_max=None, phase="first_half")
        self.assertEqual(len(first), 2)
        second = audit.pick_rows(rows, min_p=0.95, spread_max=0.02, phase="second_half")
        self.assertEqual(len(second), 1)
        hist = audit.pick_rows(rows, min_p=0.95, spread_max=None, phase="historical")
        self.assertEqual(len(hist), 1)
        tight = audit.pick_rows(rows, min_p=0.93, spread_max=0.02, phase="train")
        self.assertEqual(len(tight), 2)
        self.assertTrue(all(r.spread_width <= 0.02 + 1e-12 for r in tight))

    def test_stability_rule_boundaries(self):
        full_ok = {"n": 200, "net": 0.01}
        first_ok = {"n": 80, "net": 0.01}
        second_ok = {"n": 80, "net": 0.01}
        verdict, f, h_n, h_net = audit.judge_stability(full_ok, first_ok, second_ok)
        self.assertEqual(verdict, "NOMINATE_FOR_FORWARD_PAPER_TEST")
        self.assertTrue(f and h_n and h_net)
        cases = [
            ({"n": 199, "net": 0.01}, first_ok, second_ok, False, True, True),
            ({"n": 200, "net": 0.0}, first_ok, second_ok, False, True, True),
            (full_ok, {"n": 79, "net": 0.01}, second_ok, True, False, True),
            (full_ok, first_ok, {"n": 79, "net": 0.01}, True, False, True),
            (full_ok, {"n": 80, "net": 0.0}, second_ok, True, True, False),
            (full_ok, first_ok, {"n": 80, "net": -0.01}, True, True, False),
        ]
        for full, first, second, ef, ehn, ehm in cases:
            with self.subTest(full=full, first=first, second=second):
                v, f, hn, hm = audit.judge_stability(full, first, second)
                self.assertEqual(v, "KILL")
                self.assertEqual((f, hn, hm), (ef, ehn, ehm))

    def test_generated_rows_constraints(self):
        self.assertGreater(len(self.rows), 0)
        self.assertEqual({r.sport for r in self.rows}, set(audit.CORE))
        for sport in audit.CORE:
            sport_rows = [r for r in self.rows if r.sport == sport]
            for phase in ("first_half", "second_half", "historical"):
                self.assertTrue(
                    any(audit.phase_of(r.date) == phase for r in sport_rows),
                    msg=(sport, phase),
                )
        for row in self.rows:
            audit.check_row(row)
            day = date.fromisoformat(row.date)
            self.assertLessEqual(day, audit.CUTOFF)
            self.assertNotEqual(audit.HOLD_START <= day <= audit.HOLD_END, True)
            self.assertTrue(row.ticker.endswith("*PROT"))
            self.assertEqual(row.side, "YES")

    def test_train_only_ignores_historical_outcomes(self):
        changed = [
            replace(r, outcome_hit=0)
            if audit.phase_of(r.date) == "historical"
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
            self.assertEqual(
                left["sport_stability_verdict"], right["sport_stability_verdict"]
            )

    def test_ledger_shape_and_variant_coverage(self):
        self.assertEqual(len(self.ledger), 36)
        ids = {s["variant_id"] for s in audit.variant_specs()}
        for sport in audit.CORE:
            rows = self.by_sport[sport]
            self.assertEqual(len(rows), 6)
            self.assertEqual({r["variant_id"] for r in rows}, ids)
            for r in rows:
                self.assertEqual(r["synthetic_label"], "SYNTHETIC")
                self.assertIn(r["variant_verdict"], (audit.NOMINATE, audit.KILL))
                self.assertIn(r["sport_stability_verdict"], (audit.NOMINATE, audit.KILL))

    def test_sport_verdicts_match_lane61_pattern(self):
        self.assertEqual(
            self.assessment["sport_results"],
            {
                "NBA": audit.NOMINATE,
                "NFL": audit.NOMINATE,
                "NHL": audit.KILL,
                "NCAAB": audit.NOMINATE,
                "NCAAF": audit.KILL,
                "MLB": audit.NOMINATE,
            },
        )
        self.assertEqual(self.assessment["verdict"], "REPRODUCED")
        self.assertEqual(self.assessment["disputed"], [])
        for r in self.ledger:
            self.assertTrue(r["verdict_matches_lane61"])

    def test_ncaaf_full_positive_but_second_half_negative(self):
        rec = next(
            r
            for r in self.by_sport["NCAAF"]
            if r["variant_id"] == "P_GE_90_SPREAD_ANY"
        )
        self.assertGreaterEqual(rec["train_n"], 200)
        self.assertGreater(rec["train_net_profit"], 0.0)
        self.assertGreaterEqual(rec["first_half_n"], 80)
        self.assertGreater(rec["first_half_net_profit"], 0.0)
        self.assertGreaterEqual(rec["second_half_n"], 80)
        self.assertLessEqual(rec["second_half_net_profit"], 0.0)
        self.assertTrue(rec["full_n_ok"])
        self.assertTrue(rec["halves_n_ok"])
        self.assertFalse(rec["halves_net_ok"])
        self.assertEqual(rec["variant_verdict"], audit.KILL)
        self.assertEqual(rec["sport_stability_verdict"], audit.KILL)
        self.assertEqual(rec["lane61_verdict"], audit.KILL)
        self.assertTrue(rec["verdict_matches_lane61"])

    def test_nhl_killed_under_stability(self):
        self.assertEqual(
            self.by_sport["NHL"][0]["sport_stability_verdict"], audit.KILL
        )
        for r in self.by_sport["NHL"]:
            if r["train_n"] >= audit.FULL_MIN_N:
                self.assertEqual(r["variant_verdict"], audit.KILL)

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
        for sport in audit.CORE:
            rec = self.by_sport[sport][0]
            self.assertIsNotNone(rec["sport_train_ece"])
            self.assertIsNotNone(rec["sport_train_brier"])
            self.assertGreaterEqual(rec["sport_train_ece"], 0.0)
            self.assertLessEqual(rec["sport_train_ece"], 1.0)
            self.assertGreaterEqual(rec["sport_train_brier"], 0.0)
            self.assertLessEqual(rec["sport_train_brier"], 1.0)
            expected_n = (
                audit.PLANS[sport]["first"][0] + audit.PLANS[sport]["second"][0]
            )
            self.assertEqual(rec["sport_train_n"], expected_n)

    def test_row_net_profit_formula_without_100x(self):
        for row in self.rows[:200]:
            fee = 0.07 * row.p * (1.0 - row.p)
            expected = row.outcome_hit - row.p - fee
            self.assertAlmostEqual(
                audit.yes_net_profit(row.outcome_hit, row.p), expected, places=12
            )
            self.assertNotAlmostEqual(
                audit.yes_net_profit(row.outcome_hit, row.p),
                row.outcome_hit - row.p - 100.0 * fee,
                places=3,
            )

    def test_summary_gross_net_fee_aggregation(self):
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

    def test_empty_summary_killed(self):
        s = audit.summarize([])
        self.assertEqual(s["n"], 0)
        self.assertIsNone(s["hit_rate"])
        verdict, full_ok, halves_n_ok, halves_net_ok = audit.judge_stability(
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
