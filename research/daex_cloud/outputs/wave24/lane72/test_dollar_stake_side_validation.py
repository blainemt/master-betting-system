import importlib.util
import math
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

SCRIPT = Path(__file__).with_name("dollar_stake_side_validation.py")
SPEC = importlib.util.spec_from_file_location("lane72_validation", SCRIPT)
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


class Lane72ValidationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = audit.build_rows()
        cls.summary = audit.summarize(cls.rows)
        cls.by_sport = {
            sport: [r for r in cls.rows if r["sport"] == sport]
            for sport in list(audit.CORE) + list(audit.BANNED)
        }

    def test_stake_accepts_positive_numbers(self):
        self.assertIsNone(audit.check_stake(10))
        self.assertIsNone(audit.check_stake(2.5))
        self.assertIsNone(audit.check_stake(1e-3))

    def test_stake_rejects_invalid_values(self):
        expected = [
            (float("nan"), "invalid_stake_nonfinite"),
            (float("inf"), "invalid_stake_nonfinite"),
            (float("-inf"), "invalid_stake_nonfinite"),
            (0, "invalid_stake_zero"),
            (0.0, "invalid_stake_zero"),
            (-1, "invalid_stake_negative"),
            (-2.5, "invalid_stake_negative"),
            (True, "invalid_stake_bool"),
            (False, "invalid_stake_bool"),
            (None, "missing_stake"),
            ("10", "invalid_stake_non_numeric"),
            ("", "invalid_stake_non_numeric"),
            ([10], "invalid_stake_non_numeric"),
            (1 + 2j, "invalid_stake_non_numeric"),
        ]
        for value, code in expected:
            with self.subTest(value=value):
                self.assertEqual(audit.check_stake(value), code)

    def test_side_exact_uppercase_only(self):
        self.assertEqual(audit.check_side("YES"), ("YES", None))
        self.assertEqual(audit.check_side("NO"), ("NO", None))
        for bad in ("yes", "no", "Yes", " YES", "NO ", "", "MAYBE", None, 1):
            with self.subTest(side=bad):
                _, code = audit.check_side(bad)
                self.assertEqual(code, "invalid_side")

    def test_yes_player_prop_requires_exact_prot_tag(self):
        self.assertIsNone(audit.check_protection("YES", "player_prop", "KXNBA-01*PROT"))
        for ticker in ("KXNBA-01", "KXNBA-01*prot", "KXNBA-01*PROTX", "", None):
            with self.subTest(ticker=ticker):
                self.assertEqual(
                    audit.check_protection("YES", "player_prop", ticker),
                    "missing_or_invalid_prot_tag",
                )
        self.assertIsNone(audit.check_protection("NO", "player_prop", "KXNBA-01"))
        self.assertIsNone(audit.check_protection("YES", "game_line", "KXNBA-GAME"))

    def test_sport_gate(self):
        for sport in audit.CORE:
            self.assertEqual(audit.check_sport(sport), (sport, None))
            self.assertEqual(audit.check_sport(f" {sport.lower()} "), (sport, None))
        for bad in ("SOCCER", "TENNIS", "UFC", "soccer", "Tennis", "ufc"):
            with self.subTest(sport=bad):
                sport_value, code = audit.check_sport(bad)
                self.assertEqual(sport_value, bad.upper())
                self.assertEqual(code, "non_core_sport")
        self.assertEqual(audit.check_sport("BOXING")[1], "non_core_sport")

    def test_date_gate(self):
        self.assertEqual(audit.check_date_field("2026-12-26"), ("2026-12-26", None))
        self.assertEqual(audit.check_date_field("2025-11-03"), ("2025-11-03", None))
        self.assertEqual(audit.check_date_field("2026-12-27")[1], "date_on_or_after_cutoff")
        self.assertEqual(audit.check_date_field("2026-12-28")[1], "holdout_date")
        self.assertEqual(audit.check_date_field("2027-01-15")[1], "holdout_date")
        self.assertEqual(audit.check_date_field("2027-02-25")[1], "holdout_date")
        self.assertEqual(audit.check_date_field("2027-02-26")[1], "date_on_or_after_cutoff")
        for bad in ("not-a-date", "2026-1-02", "2026-02-30"):
            with self.subTest(day=bad):
                self.assertEqual(audit.check_date_field(bad)[1], "invalid_date")

    def test_synthetic_label_must_be_exact(self):
        good = audit.evaluate_case(make_case(label="SYNTHETIC"))
        self.assertEqual(good["outcome"], "PAPER_PASS")
        for label in ("LIVE", "synthetic", "", None, "REAL"):
            with self.subTest(label=label):
                row = audit.evaluate_case(make_case(label=label))
                self.assertEqual(row["outcome"], "PAPER_REJECT")
                self.assertIn("non_synthetic_label", row["reason_codes"])

    def test_valid_case_passes_and_invalid_case_rejects(self):
        good = audit.evaluate_case(make_case())
        self.assertEqual(good["outcome"], "PAPER_PASS")
        self.assertEqual(good["reason_codes"], "")
        bad = audit.evaluate_case(make_case(stake=-1))
        self.assertEqual(bad["outcome"], "PAPER_REJECT")
        self.assertIn("invalid_stake_negative", bad["reason_codes"])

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
            "invalid_stake_nonfinite",
            "missing_or_invalid_prot_tag",
            "holdout_date",
        ):
            self.assertIn(code, row["reason_codes"])

    def test_generated_counts_overall_and_by_sport(self):
        self.assertEqual(
            self.summary["overall"],
            {"total": 135, "pass": 18, "reject": 117},
        )
        for sport in audit.CORE:
            self.assertEqual(
                self.summary["by_sport"][sport],
                {"total": 22, "pass": 3, "reject": 19},
            )
        for sport in audit.BANNED:
            self.assertEqual(
                self.summary["by_sport"][sport],
                {"total": 1, "pass": 0, "reject": 1},
            )

    def test_generated_pass_rows_are_valid(self):
        pass_rows = [r for r in self.rows if r["outcome"] == "PAPER_PASS"]
        self.assertEqual(len(pass_rows), 18)
        for row in pass_rows:
            self.assertEqual(row["reason_codes"], "")
            self.assertIn(row["sport"], audit.CORE)
            self.assertIn(row["side"], ("YES", "NO"))
            self.assertEqual(row["synthetic"], True)
            self.assertEqual(row["placement_mode"], "PAPER_ONLY")

    def test_dec26_boundary_passes_each_core_sport(self):
        for sport in audit.CORE:
            row = next(
                r
                for r in self.by_sport[sport]
                if r["case_name"] == "pass_yes_player_prop_dec26_boundary_2_5_dollars"
            )
            self.assertEqual(row["outcome"], "PAPER_PASS")
            self.assertEqual(row["date"], "2026-12-26")
            self.assertEqual(row["side"], "YES")
            self.assertTrue(row["ticker"].endswith("*PROT"))

    def test_no_side_without_prot_passes_each_sport(self):
        for sport in audit.CORE:
            row = next(
                r
                for r in self.by_sport[sport]
                if r["case_name"] == "pass_no_player_prop_5_dollars_no_prot"
            )
            self.assertEqual(row["outcome"], "PAPER_PASS")
            self.assertEqual(row["side"], "NO")
            self.assertFalse(row["ticker"].endswith("*PROT"))

    def test_all_rejection_categories_present_per_sport(self):
        required = {
            "reject_nan_stake",
            "reject_inf_stake",
            "reject_zero_stake",
            "reject_negative_stake",
            "reject_bool_stake_true",
            "reject_bool_stake_false",
            "reject_missing_stake",
            "reject_non_numeric_stake",
            "reject_side_lowercase_yes",
            "reject_side_lowercase_no",
            "reject_yes_prop_missing_prot",
            "reject_yes_prop_lowercase_prot",
            "reject_yes_prop_extra_tag",
            "reject_date_2026_12_27",
            "reject_holdout_2026_12_28",
            "reject_holdout_2027_02_25",
            "reject_date_2027_02_26",
            "reject_non_synthetic_label",
        }
        for sport in audit.CORE:
            names = {
                r["case_name"]
                for r in self.by_sport[sport]
                if r["outcome"] == "PAPER_REJECT"
            }
            self.assertTrue(required.issubset(names), msg=sport)
            for row in self.by_sport[sport]:
                if row["outcome"] == "PAPER_REJECT":
                    self.assertNotEqual(row["reason_codes"], "")

    def test_live_placement_path_does_not_exist(self):
        info = audit.placement_capability()
        self.assertEqual(info["placement_mode"], "PAPER_ONLY")
        self.assertFalse(info["live_placement_path"])
        self.assertTrue(info["paper_only_validation"])
        self.assertFalse(audit.LIVE_PLACEMENT_PATH)
        self.assertEqual(audit.PLACEMENT_MODE, "PAPER_ONLY")
        forbidden_names = {
            name for name in dir(audit)
            if any(token in name.lower() for token in ("place_order", "submit_order", "execute_trade"))
        }
        self.assertEqual(forbidden_names, set())

    def test_all_rows_paper_only_and_outcomes_allowed(self):
        for row in self.rows:
            self.assertEqual(row["placement_mode"], "PAPER_ONLY")
            self.assertIn(row["outcome"], ("PAPER_PASS", "PAPER_REJECT"))
            self.assertEqual(row["synthetic"], True)

    def test_summary_consistency(self):
        total = sum(v["total"] for v in self.summary["by_sport"].values())
        passed = sum(v["pass"] for v in self.summary["by_sport"].values())
        rejected = sum(v["reject"] for v in self.summary["by_sport"].values())
        self.assertEqual(total, self.summary["overall"]["total"])
        self.assertEqual(passed, self.summary["overall"]["pass"])
        self.assertEqual(rejected, self.summary["overall"]["reject"])
        self.assertEqual(passed + rejected, total)
        self.assertFalse(self.summary["live_placement_path"])

    def test_bool_stake_not_accepted_as_number(self):
        for value in (True, False):
            with self.subTest(value=value):
                row = audit.evaluate_case(make_case(stake=value))
                self.assertEqual(row["outcome"], "PAPER_REJECT")
                self.assertIn("invalid_stake_bool", row["reason_codes"])

    def test_missing_and_nonnumeric_stakes_rejected(self):
        missing = audit.evaluate_case(make_case(stake=None))
        self.assertEqual(missing["outcome"], "PAPER_REJECT")
        self.assertIn("missing_stake", missing["reason_codes"])
        text = audit.evaluate_case(make_case(stake="25"))
        self.assertEqual(text["outcome"], "PAPER_REJECT")
        self.assertIn("invalid_stake_non_numeric", text["reason_codes"])

    def test_csv_fields_match_rows(self):
        for row in self.rows:
            self.assertEqual(tuple(row.keys()), audit.FIELDS)

    def test_rebuild_deterministic(self):
        rows2 = audit.build_rows()
        self.assertEqual(rows2, self.rows)
        self.assertEqual(audit.summarize(rows2), self.summary)


if __name__ == "__main__":
    unittest.main()
