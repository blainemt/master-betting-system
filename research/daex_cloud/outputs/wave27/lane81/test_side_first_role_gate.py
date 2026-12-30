import importlib.util
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

SCRIPT = Path(__file__).with_name("side_first_role_gate.py")
SPEC = importlib.util.spec_from_file_location("lane81_role_gate", SCRIPT)
audit = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = audit
SPEC.loader.exec_module(audit)


def make_case(**overrides):
    data = dict(
        sport="NBA",
        case_id="T1",
        case_name="test",
        synthetic_label="SYNTHETIC",
        date="2026-12-20",
        main_line=220.5,
        alt_line=210.5,
        model_lean="OVER",
        side="YES",
        ask=0.85,
        model_p=0.92,
        ticker="KXNBA-T1*PROT",
        projected_minutes=30.0,
        starter_equivalent=False,
        minutes_restriction=False,
        blowout_bench_risk="low",
        injury_status="HEALTHY",
        just_traded=False,
        stake_dollars=10.0,
    )
    data.update(overrides)
    return audit.PropCase(**data)


class Lane81RoleGateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = audit.build_rows()
        cls.summary = audit.summarize(cls.rows)
        cls.by_sport = {
            sport: [r for r in cls.rows if r["sport"] == sport]
            for sport in list(audit.CORE_SPORTS) + list(audit.REJECTED_SPORTS)
        }

    def test_secure_minutes_over_yes_passes(self):
        row = audit.evaluate_case(make_case())
        self.assertEqual(row["outcome"], "PAPER_PASS")
        self.assertEqual(row["reason_codes"], "")
        self.assertEqual(row["placement_mode"], "PAPER_ONLY")

    def test_secure_minutes_under_no_higher_line_passes(self):
        row = audit.evaluate_case(
            make_case(
                model_lean="UNDER",
                side="NO",
                alt_line=230.5,
                ticker="KXNBA-T2",
                model_p=0.90,
                ask=0.80,
            )
        )
        self.assertEqual(row["outcome"], "PAPER_PASS")
        self.assertEqual(row["reason_codes"], "")

    def test_boundary_dec26_model_p_ask_and_minutes(self):
        row = audit.evaluate_case(
            make_case(
                date="2026-12-26",
                ask=0.85,
                model_p=0.85,
                projected_minutes=25.0,
                stake_dollars=1.0,
            )
        )
        self.assertEqual(row["outcome"], "PAPER_PASS")
        self.assertEqual(row["reason_codes"], "")

    def test_starter_equivalent_without_restriction_passes(self):
        row = audit.evaluate_case(
            make_case(projected_minutes=20.0, starter_equivalent=True)
        )
        self.assertEqual(row["outcome"], "PAPER_PASS")
        self.assertEqual(row["reason_codes"], "")

    def test_short_minutes_without_starter_rejected(self):
        row = audit.evaluate_case(
            make_case(projected_minutes=24.9, starter_equivalent=False)
        )
        self.assertEqual(row["outcome"], "PAPER_REJECT")
        self.assertIn("insufficient_minutes_or_role", row["reason_codes"])

    def test_minutes_restriction_rejected_even_with_starter_equiv(self):
        for overrides in (
            {"minutes_restriction": True},
            {"projected_minutes": 20.0, "starter_equivalent": True, "minutes_restriction": True},
        ):
            with self.subTest(overrides=overrides):
                row = audit.evaluate_case(make_case(**overrides))
                self.assertEqual(row["outcome"], "PAPER_REJECT")
                self.assertIn("minutes_restriction", row["reason_codes"])

    def test_missing_or_invalid_minutes_rejected_without_starter(self):
        for bad in (None, float("nan"), True, "30"):
            with self.subTest(minutes=bad):
                row = audit.evaluate_case(
                    make_case(projected_minutes=bad, starter_equivalent=False)
                )
                self.assertEqual(row["outcome"], "PAPER_REJECT")
                self.assertIn("insufficient_minutes_or_role", row["reason_codes"])

    def test_blowout_bench_risk_rejected(self):
        for risk in ("high", "medium", "", None, "HIGH"):
            with self.subTest(risk=risk):
                row = audit.evaluate_case(make_case(blowout_bench_risk=risk))
                self.assertEqual(row["outcome"], "PAPER_REJECT")
                self.assertIn("blowout_bench_risk", row["reason_codes"])

    def test_all_injury_statuses_rejected(self):
        for status in ("OUT", "Out", "DOUBTFUL", "Doubtful", "QUESTIONABLE", "Questionable", "GTD", "DTD"):
            with self.subTest(status=status):
                row = audit.evaluate_case(make_case(injury_status=status))
                self.assertEqual(row["outcome"], "PAPER_REJECT")
                self.assertIn(f"injury_{status.upper().lower()}", row["reason_codes"])

    def test_just_traded_rejected(self):
        row = audit.evaluate_case(make_case(just_traded=True))
        self.assertEqual(row["outcome"], "PAPER_REJECT")
        self.assertIn("just_traded", row["reason_codes"])

    def test_against_lean_alt_rejected(self):
        for overrides in (
            {"model_lean": "OVER", "side": "YES", "alt_line": 230.5},
            {"model_lean": "UNDER", "side": "NO", "alt_line": 210.5, "ticker": "KXNBA-T2"},
            {"model_lean": "OVER", "side": "NO", "alt_line": 230.5},
            {"model_lean": "UNDER", "side": "YES", "alt_line": 210.5},
            {"model_lean": "OVER", "side": "YES", "alt_line": 220.5},
        ):
            with self.subTest(overrides=overrides):
                row = audit.evaluate_case(make_case(model_p=0.97, ask=0.75, **overrides))
                self.assertEqual(row["outcome"], "PAPER_REJECT")
                self.assertIn("against_lean_direction", row["reason_codes"])

    def test_missing_and_low_model_p_rejected(self):
        missing = audit.evaluate_case(make_case(model_p=None))
        self.assertEqual(missing["outcome"], "PAPER_REJECT")
        self.assertIn("missing_model_p", missing["reason_codes"])
        low = audit.evaluate_case(make_case(model_p=0.84, ask=0.75))
        self.assertEqual(low["outcome"], "PAPER_REJECT")
        self.assertIn("model_p_below_0.85", low["reason_codes"])
        below_ask = audit.evaluate_case(make_case(model_p=0.88, ask=0.92))
        self.assertEqual(below_ask["outcome"], "PAPER_REJECT")
        self.assertIn("model_p_below_ask", below_ask["reason_codes"])
        for bad in (float("nan"), float("inf"), True, "0.9", -0.1, 1.1):
            with self.subTest(model_p=bad):
                row = audit.evaluate_case(make_case(model_p=bad))
                self.assertEqual(row["outcome"], "PAPER_REJECT")
                self.assertIn("invalid_model_p", row["reason_codes"])

    def test_yes_prop_requires_exact_prot_tag(self):
        for ticker in ("KXNBA-T1", "KXNBA-T1*prot", "KXNBA-T1*PROTX", "", None):
            with self.subTest(ticker=ticker):
                row = audit.evaluate_case(make_case(ticker=ticker))
                self.assertEqual(row["outcome"], "PAPER_REJECT")
                self.assertIn("missing_or_invalid_prot_tag", row["reason_codes"])
        no_side = audit.evaluate_case(
            make_case(
                model_lean="UNDER",
                side="NO",
                alt_line=230.5,
                ticker="KXNBA-T2",
            )
        )
        self.assertEqual(no_side["outcome"], "PAPER_PASS")
        self.assertIsNone(audit.protection_problem("NO", "KXNBA-T2"))

    def test_invalid_stakes_rejected(self):
        for bad in (
            float("nan"), float("inf"), float("-inf"), 0, 0.0, -1, -2.5,
            True, False, None, "10", [10], 1 + 2j,
        ):
            with self.subTest(stake=bad):
                row = audit.evaluate_case(make_case(stake_dollars=bad))
                self.assertEqual(row["outcome"], "PAPER_REJECT")
                self.assertTrue(row["reason_codes"])

    def test_sport_gate(self):
        for sport in audit.CORE_SPORTS:
            self.assertEqual(
                audit.evaluate_case(make_case(sport=sport))["outcome"], "PAPER_PASS"
            )
        for sport in ("SOCCER", "TENNIS", "UFC", "soccer", "Tennis", "ufc"):
            with self.subTest(sport=sport):
                row = audit.evaluate_case(
                    make_case(sport=sport, ticker=f"KX{sport}-T1*PROT")
                )
                self.assertEqual(row["outcome"], "PAPER_REJECT")
                self.assertIn("non_core_sport", row["reason_codes"])

    def test_date_and_holdout_gate(self):
        self.assertEqual(
            audit.evaluate_case(make_case(date="2026-12-26"))["outcome"], "PAPER_PASS"
        )
        for bad, reason in (
            ("2026-12-27", "date_on_or_after_cutoff"),
            ("2026-12-28", "holdout_date"),
            ("2027-01-15", "holdout_date"),
            ("2027-02-25", "holdout_date"),
            ("2027-02-26", "date_on_or_after_cutoff"),
            ("not-a-date", "invalid_date"),
        ):
            with self.subTest(day=bad):
                row = audit.evaluate_case(make_case(date=bad))
                self.assertEqual(row["outcome"], "PAPER_REJECT")
                self.assertIn(reason, row["reason_codes"])

    def test_non_synthetic_label_rejected(self):
        for label in ("LIVE", "", None, "synthetic"):
            with self.subTest(label=label):
                row = audit.evaluate_case(make_case(synthetic_label=label))
                self.assertEqual(row["outcome"], "PAPER_REJECT")
                self.assertIn("non_synthetic_label", row["reason_codes"])

    def test_generated_counts_overall_and_by_sport(self):
        self.assertEqual(
            self.summary["overall"],
            {"total": 177, "pass": 12, "reject": 165},
        )
        for sport in audit.CORE_SPORTS:
            self.assertEqual(
                self.summary["by_sport"][sport],
                {"total": 29, "pass": 2, "reject": 27},
            )
        for sport in audit.REJECTED_SPORTS:
            self.assertEqual(
                self.summary["by_sport"][sport],
                {"total": 1, "pass": 0, "reject": 1},
            )

    def test_generated_required_categories_present_each_sport(self):
        required = {
            "pass_secure_minutes_over_yes_dec26_boundary",
            "pass_starter_equiv_under_no_higher_line",
            "reject_short_minutes_no_starter",
            "reject_minutes_restriction",
            "reject_blowout_bench_risk",
            "reject_injury_out",
            "reject_injury_doubtful",
            "reject_injury_questionable",
            "reject_injury_gtd",
            "reject_injury_dtd",
            "reject_just_traded",
            "reject_against_lean_over_higher_alt",
            "reject_against_lean_under_lower_alt",
            "reject_missing_model_p",
            "reject_yes_prop_missing_prot",
            "reject_yes_prop_lowercase_prot",
            "reject_yes_prop_extra_prot_tag",
            "reject_stake_nan",
            "reject_stake_zero",
            "reject_stake_negative",
            "reject_stake_bool",
            "reject_stake_missing",
            "reject_stake_nonnumeric",
            "reject_date_dec27",
            "reject_holdout_dec28",
            "reject_holdout_feb25",
            "reject_non_synthetic_label",
        }
        for sport in audit.CORE_SPORTS:
            names = {r["case_name"] for r in self.by_sport[sport]}
            self.assertTrue(required.issubset(names), msg=sport)

    def test_generated_insecure_role_and_against_lean_all_rejected(self):
        self.assertTrue(self.summary["insecure_role_all_rejected"])
        self.assertEqual(self.summary["insecure_role_cases"], 54)
        self.assertTrue(self.summary["against_lean_all_rejected"])
        self.assertEqual(self.summary["against_lean_cases"], 12)
        insecure_codes = {
            "insufficient_minutes_or_role", "minutes_restriction",
            "blowout_bench_risk", "injury_out", "injury_doubtful",
            "injury_questionable", "injury_gtd", "injury_dtd", "just_traded",
        }
        for row in self.rows:
            codes = set(row["reason_codes"].split(";"))
            if codes & insecure_codes:
                self.assertEqual(row["outcome"], "PAPER_REJECT")
            if "against_lean_direction" in codes:
                self.assertEqual(row["outcome"], "PAPER_REJECT")

    def test_generated_pass_rows_are_secure_and_side_first(self):
        pass_rows = [r for r in self.rows if r["outcome"] == "PAPER_PASS"]
        self.assertEqual(len(pass_rows), 12)
        for row in pass_rows:
            self.assertIn(row["sport"], audit.CORE_SPORTS)
            self.assertEqual(row["reason_codes"], "")
            self.assertEqual(row["placement_mode"], "PAPER_ONLY")
            if row["model_lean"] == "OVER":
                self.assertEqual(row["side"], "YES")
                self.assertLess(row["alt_line"], row["main_line"])
                self.assertTrue(row["ticker"].endswith("*PROT"))
            else:
                self.assertEqual(row["model_lean"], "UNDER")
                self.assertEqual(row["side"], "NO")
                self.assertGreater(row["alt_line"], row["main_line"])
            self.assertGreaterEqual(float(row["model_p"]), 0.85)
            self.assertGreaterEqual(float(row["model_p"]), float(row["ask"]))
            self.assertEqual(row["injury_status"], "HEALTHY")
            self.assertFalse(row["just_traded"])
            self.assertEqual(row["blowout_bench_risk"], "low")
            self.assertFalse(row["minutes_restriction"])

    def test_no_live_placement_path(self):
        info = audit.placement_capability()
        self.assertEqual(info["placement_mode"], "PAPER_ONLY")
        self.assertFalse(info["live_placement_path_exists"])
        self.assertTrue(info["paper_only_validation"])
        self.assertFalse(audit.LIVE_PATH)
        forbidden = {
            name for name in dir(audit)
            if any(tok in name.lower() for tok in ("place_order", "submit_order", "execute_trade", "send_order"))
        }
        self.assertEqual(forbidden, set())
        for row in self.rows:
            self.assertEqual(row["placement_mode"], "PAPER_ONLY")

    def test_summary_consistency(self):
        total = sum(v["total"] for v in self.summary["by_sport"].values())
        passed = sum(v["pass"] for v in self.summary["by_sport"].values())
        rejected = sum(v["reject"] for v in self.summary["by_sport"].values())
        self.assertEqual(total, self.summary["overall"]["total"])
        self.assertEqual(passed, self.summary["overall"]["pass"])
        self.assertEqual(rejected, self.summary["overall"]["reject"])
        self.assertEqual(passed + rejected, total)
        self.assertFalse(self.summary["live_placement_path_exists"])

    def test_multiple_reasons_collected(self):
        row = audit.evaluate_case(
            make_case(
                sport="UFC",
                date="2026-12-28",
                stake_dollars=float("nan"),
                model_p=None,
                projected_minutes=10.0,
                injury_status="OUT",
                ticker="KXUFC-BAD",
                synthetic_label="LIVE",
            )
        )
        self.assertEqual(row["outcome"], "PAPER_REJECT")
        for code in (
            "non_core_sport",
            "non_synthetic_label",
            "nonfinite_stake",
            "missing_model_p",
            "holdout_date",
            "insufficient_minutes_or_role",
            "injury_out",
            "missing_or_invalid_prot_tag",
        ):
            self.assertIn(code, row["reason_codes"])

    def test_csv_fields_match_rows(self):
        for row in self.rows:
            self.assertEqual(tuple(row.keys()), audit.FIELDS)

    def test_rebuild_deterministic(self):
        rows2 = audit.build_rows()
        self.assertEqual(rows2, self.rows)
        self.assertEqual(audit.summarize(rows2), self.summary)


if __name__ == "__main__":
    unittest.main()
