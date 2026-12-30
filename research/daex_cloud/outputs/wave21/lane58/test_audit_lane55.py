import importlib.util
import sys
import unittest
from dataclasses import replace
from datetime import date
from pathlib import Path

sys.dont_write_bytecode = True

SCRIPT = Path(__file__).with_name("audit_lane55.py")
SPEC = importlib.util.spec_from_file_location("lane58_audit", SCRIPT)
audit = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = audit
SPEC.loader.exec_module(audit)


def make_leg(
    *,
    sport="NBA",
    day="2026-11-30",
    p=0.94,
    spread=0.02,
    hit=1,
    row_id="T0001",
    partition=None,
):
    if partition is None:
        partition = audit.partition_of(day)
    return audit.SyntheticLeg(
        sport=sport,
        date=day,
        partition=partition,
        row_id=row_id,
        ticker=f"KX{sport}-{row_id}*PROT",
        side="YES",
        leg_type="player_prop",
        p=p,
        bid=round(p - spread, 4),
        ask=p,
        spread=spread,
        hit=hit,
    )


class Lane58AuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = audit.generate_rows()
        cls.ledger, cls.assessment = audit.build_ledger(cls.rows)
        cls.by_sport = {
            sport: [r for r in cls.ledger if r["sport"] == sport]
            for sport in audit.SPORTS
        }

    def test_fee_exact_dollars_without_100x(self):
        fee = audit.fee_dollars(0.90)
        self.assertAlmostEqual(fee, 0.0063, places=12)
        self.assertAlmostEqual(fee, 0.07 * 0.90 * 0.10, places=12)
        self.assertNotAlmostEqual(fee, 0.63, places=3)
        self.assertAlmostEqual(audit.net_yes_dollars(1, 0.90), 0.0937, places=12)
        self.assertAlmostEqual(audit.net_yes_dollars(0, 0.90), -0.9063, places=12)

    def test_invalid_prices_rejected(self):
        for bad in (0, 1, -0.05, 1.1, float("nan"), float("inf"), True, "0.90"):
            with self.subTest(price=bad), self.assertRaises(ValueError):
                audit.fee_dollars(bad)

    def test_row_validation_rejects_bad_fields(self):
        self.assertEqual(audit.check_row(make_leg()).sport, "NBA")
        bad = [
            make_leg(sport="SOCCER"),
            make_leg(day="2026-12-27", partition="train"),
            make_leg(p=0.0),
            make_leg(p=1.0),
            make_leg(hit=2),
            make_leg(partition="historical"),
            replace(make_leg(), ticker="KXNBA-NOPROT"),
            replace(make_leg(), bid=0.98),
            replace(make_leg(), spread=0.07),
            replace(make_leg(), side="NO"),
            replace(make_leg(), leg_type="game_line"),
        ]
        for bad_row in bad:
            with self.subTest(row=bad_row), self.assertRaises(ValueError):
                audit.check_row(bad_row)

    def test_sport_gate(self):
        for sport in audit.SPORTS:
            self.assertEqual(audit.check_sport(sport), sport)
            self.assertEqual(audit.check_sport(f" {sport.lower()} "), sport)
        for banned in ("SOCCER", "TENNIS", "UFC", "soccer", "Tennis", "ufc"):
            with self.subTest(sport=banned), self.assertRaises(ValueError):
                audit.check_sport(banned)
        with self.assertRaises(ValueError):
            audit.check_sport("BOXING")

    def test_date_partition_and_holdout_gate(self):
        self.assertEqual(audit.partition_of("2026-11-30"), "train")
        self.assertEqual(audit.partition_of("2026-12-01"), "historical")
        self.assertEqual(audit.partition_of("2026-12-26"), "historical")
        for bad in (
            "2026-12-27",
            "2027-01-15",
            "2027-02-25",
            "2027-02-26",
            "2026-1-02",
            "not-a-date",
        ):
            with self.subTest(day=bad), self.assertRaises(ValueError):
                audit.partition_of(bad)
        for bad in (None, 20261130):
            with self.subTest(day=bad), self.assertRaises(ValueError):
                audit.partition_of(bad)

    def test_calibration_known_values(self):
        rows = [make_leg(p=0.80, hit=1), make_leg(p=0.20, hit=0)]
        result = audit.calibration(rows)
        self.assertAlmostEqual(result["brier"], 0.04, places=12)
        self.assertAlmostEqual(result["ece"], 0.20, places=12)
        empty = audit.calibration([])
        self.assertIsNone(empty["ece"])
        self.assertIsNone(empty["brier"])

    def test_variant_grid_six_per_sport(self):
        defs = audit.variants()
        self.assertEqual(len(defs), 6)
        self.assertEqual(len({d["id"] for d in defs}), 6)
        expected = set()
        for threshold in (0.90, 0.93, 0.95):
            for cap in (None, 0.02):
                expected.add((threshold, cap))
        self.assertEqual({(d["min_p"], d["max_spread"]) for d in defs}, expected)
        self.assertEqual(len(defs) * len(audit.SPORTS), 36)

    def test_selection_thresholds_spread_and_partition(self):
        rows = [
            make_leg(day="2026-11-20", p=0.89, spread=0.01),
            make_leg(day="2026-11-20", p=0.90, spread=0.03),
            make_leg(day="2026-11-20", p=0.93, spread=0.02),
            make_leg(day="2026-11-20", p=0.95, spread=0.01),
            make_leg(day="2026-12-10", p=0.96, spread=0.01),
        ]
        a = audit.select(rows, min_p=0.90, max_spread=None, partition="train")
        self.assertEqual(len(a), 3)
        b = audit.select(rows, min_p=0.93, max_spread=0.02, partition="train")
        self.assertEqual(len(b), 2)
        self.assertTrue(all(r.spread <= 0.02 + 1e-12 for r in b))
        self.assertTrue(all(r.partition == "train" for r in b))
        h = audit.select(rows, min_p=0.95, max_spread=None, partition="historical")
        self.assertEqual(len(h), 1)

    def test_nomination_threshold_rules(self):
        pos = {"n": 200, "net": 0.01, "gross": 0.01}
        self.assertEqual(audit.verdict_of(pos), "NOMINATE_FOR_FORWARD_PAPER_TEST")
        small = {"n": 199, "net": 5.0, "gross": 5.0}
        self.assertEqual(audit.verdict_of(small), "KILL")
        zero = {"n": 200, "net": 0.0, "gross": 1.0}
        self.assertEqual(audit.verdict_of(zero), "KILL")
        neg = {"n": 200, "net": -0.01, "gross": 1.0}
        self.assertEqual(audit.verdict_of(neg), "KILL")
        self.assertEqual(
            audit.verdict_of(neg, fee_adjusted=False),
            "NOMINATE_FOR_FORWARD_PAPER_TEST",
        )

    def test_generated_rows_constraints(self):
        self.assertGreater(len(self.rows), 0)
        self.assertEqual({r.sport for r in self.rows}, set(audit.SPORTS))
        for sport in audit.SPORTS:
            sport_rows = [r for r in self.rows if r.sport == sport]
            self.assertTrue(any(r.partition == "train" for r in sport_rows))
            self.assertTrue(any(r.partition == "historical" for r in sport_rows))
        for row in self.rows:
            audit.check_row(row)
            day = date.fromisoformat(row.date)
            self.assertLessEqual(day, audit.SYNTH_LAST)
            if row.partition == "train":
                self.assertLessEqual(day, audit.TRAIN_LAST)
            else:
                self.assertGreaterEqual(day, audit.HIST_FIRST)
            self.assertTrue(row.ticker.endswith("*PROT"))

    def test_train_only_ignores_historical_outcomes(self):
        changed = [
            replace(r, hit=0) if r.partition == "historical" else r
            for r in self.rows
        ]
        ledger2, assessment2 = audit.build_ledger(changed)
        self.assertEqual(assessment2["net_by_sport"], self.assessment["net_by_sport"])
        self.assertEqual(assessment2["verdict"], self.assessment["verdict"])
        for left, right in zip(self.ledger, ledger2):
            self.assertEqual(left["variant_id"], right["variant_id"])
            self.assertEqual(left["train_n"], right["train_n"])
            self.assertEqual(left["train_net_profit"], right["train_net_profit"])
            self.assertEqual(left["train_verdict"], right["train_verdict"])

    def test_ledger_shape_and_variant_coverage(self):
        self.assertEqual(len(self.ledger), 36)
        ids = {d["id"] for d in audit.variants()}
        for sport in audit.SPORTS:
            rows = self.by_sport[sport]
            self.assertEqual(len(rows), 6)
            self.assertEqual({r["variant_id"] for r in rows}, ids)
            for r in rows:
                self.assertEqual(r["synthetic_label"], "SYNTHETIC")
                self.assertIn(r["train_verdict"], (audit.NOMINATE, audit.KILL))
                self.assertIn(r["sport_net_verdict"], (audit.NOMINATE, audit.KILL))

    def test_verdict_matches_lane55_pattern(self):
        self.assertEqual(
            self.assessment["net_by_sport"],
            {
                "NBA": audit.NOMINATE,
                "NFL": audit.NOMINATE,
                "NHL": audit.KILL,
                "NCAAB": audit.NOMINATE,
                "NCAAF": audit.NOMINATE,
                "MLB": audit.NOMINATE,
            },
        )
        self.assertEqual(self.assessment["verdict"], "REPRODUCED")
        self.assertEqual(self.assessment["disputed"], [])

    def test_fee_adjustment_changes_only_nhl_vs_gross(self):
        self.assertEqual(self.assessment["fee_changed_sports"], ["NHL"])
        for sport in audit.SPORTS:
            rows = self.by_sport[sport]
            self.assertTrue(
                all(r["sport_gross_verdict"] == audit.NOMINATE for r in rows)
            )
            expected = audit.KILL if sport == "NHL" else audit.NOMINATE
            self.assertTrue(all(r["sport_net_verdict"] == expected for r in rows))
            self.assertTrue(
                all(r["fee_changes_sport_verdict"] == (sport == "NHL") for r in rows)
            )

    def test_nhl_gross_positive_net_nonpositive(self):
        candidates = [
            r
            for r in self.by_sport["NHL"]
            if r["train_n"] >= audit.MIN_N and r["train_gross_profit"] > 0.0
        ]
        self.assertTrue(candidates)
        for r in candidates:
            self.assertLessEqual(r["train_net_profit"], 0.0)
            self.assertEqual(r["train_verdict"], audit.KILL)
            self.assertEqual(r["train_gross_verdict"], audit.NOMINATE)

    def test_nominated_sports_have_qualifying_variant(self):
        for sport in ("NBA", "NFL", "NCAAB", "NCAAF", "MLB"):
            qualifying = [
                r
                for r in self.by_sport[sport]
                if r["train_n"] >= audit.MIN_N
                and r["train_net_profit"] > 0.0
                and r["train_verdict"] == audit.NOMINATE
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
            self.assertEqual(rec["sport_train_n"], audit.GEN_CONFIG[sport]["n_train"])

    def test_row_net_profit_formula_without_100x(self):
        for row in self.rows[:200]:
            fee = 0.07 * row.p * (1.0 - row.p)
            expected = row.hit - row.p - fee
            self.assertAlmostEqual(
                audit.net_yes_dollars(row.hit, row.p), expected, places=12
            )
            self.assertNotAlmostEqual(
                audit.net_yes_dollars(row.hit, row.p),
                row.hit - row.p - 100.0 * fee,
                places=3,
            )

    def test_summary_gross_and_net(self):
        rows = [
            make_leg(day="2026-11-20", p=0.90, spread=0.01, hit=1),
            make_leg(day="2026-11-21", p=0.90, spread=0.03, hit=1),
        ]
        s = audit.summarize(rows)
        self.assertEqual(s["n"], 2)
        self.assertEqual(s["hits"], 2)
        self.assertAlmostEqual(s["gross"], 0.20, places=12)
        self.assertAlmostEqual(s["net"], 2.0 * (1.0 - 0.90 - audit.fee_dollars(0.90)), places=12)
        self.assertAlmostEqual(s["fee_total"], 2.0 * audit.fee_dollars(0.90), places=12)

    def test_empty_summary_is_kill(self):
        s = audit.summarize([])
        self.assertEqual(s["n"], 0)
        self.assertIsNone(s["hit_rate"])
        self.assertEqual(audit.verdict_of(s), audit.KILL)

    def test_rebuild_deterministic(self):
        rows2 = audit.generate_rows()
        ledger2, assessment2 = audit.build_ledger(rows2)
        self.assertEqual(ledger2, self.ledger)
        self.assertEqual(assessment2, self.assessment)


if __name__ == "__main__":
    unittest.main()
