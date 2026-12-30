import importlib.util
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

SCRIPT = Path(__file__).with_name("audit_lane72.py")
SPEC = importlib.util.spec_from_file_location("lane75_audit", SCRIPT)
audit = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = audit
SPEC.loader.exec_module(audit)


def make_case(
    *,
    sport="NBA",
    stake=10.0,
    side="YES",
    leg_type="player_prop",
    ticker="KXNBA-T01*PROT",
    day="2026-12-26",
    label="SYNTHETIC",
    row_id="T1",
    name="test",
):
    return audit.PaperCase(
        sport=sport,
        row_id=row_id,
        case_name=name,
        synthetic_label=label,
        stake_dollars=stake,
        side=side,
        leg_type=leg_type,
        ticker=ticker,
        date=day,
    )


class Lane75AuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = audit.make_cases()
        cls.rows = audit.build_rows()
        cls.summary = audit.summarize(cls.rows)
        cls.by_sport = {
            sport: [r for r in cls.rows if r["sport"] == sport]
            for sport in list(audit.CORE_SPORTS) + list(audit.REJECTED_SPORTS)
        }

    def test_stake_accepts_positive_numbers(self):
        self.assertIsNone(audit.stake_problem(10))
        self.assertIsNone(audit.stake_problem(2.5))
        self.assertIsNone(audit.stake_problem(0.01))

    def test_stake_rejects_invalid_values(self):
        cases = [
            (float("nan"), "nonfinite_stake"),
            (float("inf"), "nonfinite_stake"),
            (float("-inf"), "nonfinite_stake"),
            (0, "zero_stake"),
            (0.0, "zero_stake"),
            (-1, "negative_stake"),
            (-2.5, "negative_stake"),
            (True, "bool_stake"),
            (False, "bool_stake"),
            (None, "missing_stake"),
            ("10", "non_numeric_stake"),
            ("", "non_numeric_stake"),
            ([10], "non_numeric_stake"),
            (1 + 2j, "non_numeric_stake"),
        ]
        for value, code in cases:
            with self.subTest(value=value):
                self.assertEqual(audit.stake_problem(value), code)

    def test_side_exact_uppercase_only(self):
        self.assertIsNone(audit.side_problem("YES"))
        self.assertIsNone(audit.side_problem("NO"))
        for bad in ("yes", "no", "Yes", " YES", "NO ", "", "MAYBE", None, 1):
            with self.subTest(side=bad):
                self.assertEqual(audit.side_problem(bad), "invalid_side")

    def test_yes_player_prop_requires_exact_prot_tag(self):
        self.assertIsNone(
            audit.protection_problem("YES", "player_prop", "KXNBA-01*PROT")
        )
        for ticker in ("KXNBA-01", "KXNBA-01*prot", "KXNBA-01*PROTX", "", None):
            with self.subTest(ticker=ticker):
                self.assertEqual(
                    audit.protection_problem("YES", "player_prop", ticker),
                    "missing_or_invalid_prot_tag",
                )
        self.assertIsNone(audit.protection_problem("NO", "player_prop", "KXNBA-01"))
        self.assertIsNone(audit.protection_problem("YES", "game_line", "KXNBA-GAME"))

    def test_sport_gate(self):
        for sport in audit.CORE_SPORTS:
            self.assertIsNone(audit.sport_problem(sport))
            self.assertIsNone(audit.sport_problem(f" {sport.lower()} "))
        for bad in ("SOCCER", "TENNIS", "UFC", "soccer", "Tennis", "ufc"):
            with self.subTest(sport=bad):
                self.assertEqual(audit.sport_problem(bad), "non_core_sport")
        self.assertEqual(audit.sport_problem("BOXING"), "non_core_sport")

    def test_date_gate(self):
        self.assertIsNone(audit.date_problem("2026-12-26"))
        self.assertIsNone(audit.date_problem("2025-11-03"))
        self.assertEqual(audit.date_problem("2026-12-27"), "date_on_or_after_cutoff")
        self.assertEqual(audit.date_problem("2026-12-28"), "holdout_date")
        self.assertEqual(audit.date_problem("2027-01-15"), "holdout_date")
        self.assertEqual(audit.date_problem("2027-02-25"), "holdout_date")
        self.assertEqual(audit.date_problem("2027-02-26"), "date_on_or_after_cutoff")
        for bad in ("not-a-date", "2026-1-02", "2026-02-30"):
            with self.subTest(day=bad):
                self.assertEqual(audit.date_problem(bad), "invalid_date")

    def test_synthetic_label_exact(self):
        good = audit.evaluate_case(make_case(label="SYNTHETIC"))
        self.assertEqual(good["outcome"], "PAPER_PASS")
        for label in ("LIVE", "synthetic", "", None, "REAL"):
            with self.subTest(label=label):
                row = audit.evaluate_case(make_case(label=label))
                self.assertEqual(row["outcome"], "PAPER_REJECT")
                self.assertIn("non_synthetic_label", row["reason_codes"])

    def test_valid_case_pass_and_invalid_reject(self):
        good = audit.evaluate_case(make_case())
        self.assertEqual(good["outcome"], "PAPER_PASS")
        self.assertEqual(good["reason_codes"], "")
        bad = audit.evaluate_case(make_case(stake=-1))
        self.assertEqual(bad["outcome"], "PAPER_REJECT")
        self.assertIn("negative_stake", bad["reason_codes"])

    def test_multiple_rejection_reasons(self):
        row = audit.evaluate_case(
            make_case(
                sport="SOCCER",
                stake=float("nan"),
                side="YES",
                ticker="KXSOCCER-01",
                day="2027-02-25",
                label="LIVE",
            )
        )
        self.assertEqual(row["outcome"], "PAPER_REJECT")
        for code in (
            "non_core_sport",
            "non_synthetic_label",
            "nonfinite_stake",
            "missing_or_invalid_prot_tag",
            "holdout_date",
        ):
            self.assertIn(code, row["reason_codes"])

    def test_generated_counts_overall_and_by_sport(self):
        self.assertEqual(
            self.summary["overall"],
            {"total": 135, "pass": 18, "reject": 117},
        )
        for sport in audit.CORE_SPORTS:
            self.assertEqual(
                self.summary["by_sport"][sport],
                {"total": 22, "pass": 3, "reject": 19},
            )
        for sport in audit.REJECTED_SPORTS:
            self.assertEqual(
                self.summary["by_sport"][sport],
                {"total": 1, "pass": 0, "reject": 1},
            )

    def test_generated_pass_rows_valid(self):
        pass_rows = [r for r in self.rows if r["outcome"] == "PAPER_PASS"]
        self.assertEqual(len(pass_rows), 18)
        for row in pass_rows:
            self.assertEqual(row["reason_codes"], "")
            self.assertIn(row["sport"], audit.CORE_SPORTS)
            self.assertIn(row["side"], ("YES", "NO"))
            self.assertEqual(row["placement_mode"], "PAPER_ONLY")
            self.assertTrue(row["synthetic"])

    def test_dec26_boundary_passes_each_core_sport(self):
        for sport in audit.CORE_SPORTS:
            row = next(
                r
                for r in self.by_sport[sport]
                if r["case_name"] == "pass_yes_player_prop_2_5usd_dec26_boundary"
            )
            self.assertEqual(row["outcome"], "PAPER_PASS")
            self.assertEqual(row["date"], "2026-12-26")
            self.assertEqual(row["side"], "YES")
            self.assertTrue(row["ticker"].endswith("*PROT"))

    def test_no_side_without_prot_passes(self):
        for sport in audit.CORE_SPORTS:
            row = next(
                r
                for r in self.by_sport[sport]
                if r["case_name"] == "pass_no_player_prop_5usd_without_prot"
            )
            self.assertEqual(row["outcome"], "PAPER_PASS")
            self.assertEqual(row["side"], "NO")
            self.assertFalse(row["ticker"].endswith("*PROT"))

    def test_reject_categories_present_per_sport(self):
        required = {
            "reject_nan_stake",
            "reject_inf_stake",
            "reject_zero_stake",
            "reject_negative_stake",
            "reject_bool_true_stake",
            "reject_bool_false_stake",
            "reject_missing_stake",
            "reject_non_numeric_stake",
            "reject_lowercase_yes",
            "reject_lowercase_no",
            "reject_invalid_side",
            "reject_missing_prot",
            "reject_lowercase_prot",
            "reject_extra_prot_tag",
            "reject_date_2026_12_27",
            "reject_holdout_2026_12_28",
            "reject_holdout_2027_02_25",
            "reject_date_2027_02_26",
            "reject_non_synthetic_label",
        }
        for sport in audit.CORE_SPORTS:
            names = {
                r["case_name"]
                for r in self.by_sport[sport]
                if r["outcome"] == "PAPER_REJECT"
            }
            self.assertTrue(required.issubset(names), msg=sport)
            for row in self.by_sport[sport]:
                if row["outcome"] == "PAPER_REJECT":
                    self.assertNotEqual(row["reason_codes"], "")

    def test_no_live_placement_path(self):
        info = audit.placement_capability()
        self.assertEqual(info["placement_mode"], "PAPER_ONLY")
        self.assertFalse(info["live_trading_available"])
        self.assertFalse(info["live_placement_path_exists"])
        self.assertTrue(info["paper_only_validation"])
        self.assertFalse(audit.LIVE_TRADING_AVAILABLE)
        forbidden = {
            name for name in dir(audit)
            if any(tok in name.lower() for tok in ("place_order", "submit_order", "execute_trade", "send_order"))
        }
        self.assertEqual(forbidden, set())

    def test_all_rows_paper_only_and_outcomes_allowed(self):
        for row in self.rows:
            self.assertEqual(row["placement_mode"], "PAPER_ONLY")
            self.assertIn(row["outcome"], ("PAPER_PASS", "PAPER_REJECT"))
            self.assertTrue(row["synthetic"])

    def test_summary_consistency(self):
        total = sum(v["total"] for v in self.summary["by_sport"].values())
        passed = sum(v["pass"] for v in self.summary["by_sport"].values())
        rejected = sum(v["reject"] for v in self.summary["by_sport"].values())
        self.assertEqual(total, self.summary["overall"]["total"])
        self.assertEqual(passed, self.summary["overall"]["pass"])
        self.assertEqual(rejected, self.summary["overall"]["reject"])
        self.assertEqual(passed + rejected, total)
        self.assertEqual(total, len(self.rows))
        self.assertFalse(self.summary["live_placement_path_exists"])

    def test_bool_stakes_rejected(self):
        for value in (True, False):
            with self.subTest(value=value):
                row = audit.evaluate_case(make_case(stake=value))
                self.assertEqual(row["outcome"], "PAPER_REJECT")
                self.assertIn("bool_stake", row["reason_codes"])

    def test_missing_and_nonnumeric_stakes_rejected(self):
        missing = audit.evaluate_case(make_case(stake=None))
        self.assertEqual(missing["outcome"], "PAPER_REJECT")
        self.assertIn("missing_stake", missing["reason_codes"])
        text = audit.evaluate_case(make_case(stake="25"))
        self.assertEqual(text["outcome"], "PAPER_REJECT")
        self.assertIn("non_numeric_stake", text["reason_codes"])

    def test_verdict_matches_lane72_claim(self):
        self.assertTrue(self.summary["expected_outcome_ok"])
        self.assertTrue(self.summary["counts_match_lane72"])
        self.assertFalse(self.summary["live_placement_path_exists"])
        self.assertEqual(self.summary["verdict"], "REPRODUCED")

    def test_csv_fields_match_rows(self):
        for row in self.rows:
            self.assertEqual(tuple(row.keys()), audit.FIELDS)

    def test_rebuild_deterministic(self):
        rows2 = audit.build_rows()
        self.assertEqual(rows2, self.rows)
        self.assertEqual(audit.summarize(rows2), self.summary)


if __name__ == "__main__":
    unittest.main()
