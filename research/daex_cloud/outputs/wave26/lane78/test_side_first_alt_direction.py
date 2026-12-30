import importlib.util
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

SCRIPT = Path(__file__).with_name("side_first_alt_direction.py")
SPEC = importlib.util.spec_from_file_location("lane78_side_first", SCRIPT)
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
        leg_type="player_prop",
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
    return audit.SideFirstCase(**data)


class Lane78SideFirstTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = audit.build_rows()
        cls.summary = audit.summarize(cls.rows)
        cls.by_sport = {
            sport: [r for r in cls.rows if r["sport"] == sport]
            for sport in list(audit.CORE_SPORTS) + list(audit.REJECTED_SPORTS)
        }

    def test_valid_over_yes_lower_line_passes(self):
        row = audit.evaluate_case(make_case())
        self.assertEqual(row["outcome"], "PAPER_PASS")
        self.assertEqual(row["reason_codes"], "")
        self.assertEqual(row["placement_mode"], "PAPER_ONLY")

    def test_valid_under_no_higher_line_passes(self):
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

    def test_boundary_model_p_and_dec26_pass(self):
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

    def test_starter_equivalent_allows_low_minutes(self):
        row = audit.evaluate_case(
            make_case(projected_minutes=20.0, starter_equivalent=True)
        )
        self.assertEqual(row["outcome"], "PAPER_PASS")
        low_no_starter = audit.evaluate_case(
            make_case(projected_minutes=20.0, starter_equivalent=False)
        )
        self.assertEqual(low_no_starter["outcome"], "PAPER_REJECT")
        self.assertIn(
            "insufficient_projected_minutes_or_role", low_no_starter["reason_codes"]
        )

    def test_against_lean_direction_rejected(self):
        over_against = audit.evaluate_case(
            make_case(model_lean="OVER", side="YES", alt_line=230.5, model_p=0.97, ask=0.75)
        )
        self.assertEqual(over_against["outcome"], "PAPER_REJECT")
        self.assertIn("against_lean_direction", over_against["reason_codes"])
        under_against = audit.evaluate_case(
            make_case(
                model_lean="UNDER",
                side="NO",
                alt_line=210.5,
                ticker="KXNBA-T2",
                model_p=0.97,
                ask=0.75,
            )
        )
        self.assertEqual(under_against["outcome"], "PAPER_REJECT")
        self.assertIn("against_lean_direction", under_against["reason_codes"])

    def test_equal_line_and_wrong_side_against_lean(self):
        for overrides in (
            {"model_lean": "OVER", "side": "YES", "alt_line": 220.5},
            {"model_lean": "OVER", "side": "NO", "alt_line": 230.5},
            {"model_lean": "UNDER", "side": "NO", "alt_line": 220.5},
            {"model_lean": "UNDER", "side": "YES", "alt_line": 210.5},
        ):
            with self.subTest(overrides=overrides):
                row = audit.evaluate_case(make_case(**overrides))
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

    def test_invalid_model_p_rejected(self):
        for bad in (float("nan"), float("inf"), True, "0.9", -0.1, 1.1):
            with self.subTest(model_p=bad):
                row = audit.evaluate_case(make_case(model_p=bad))
                self.assertEqual(row["outcome"], "PAPER_REJECT")
                self.assertIn("invalid_model_p", row["reason_codes"])

    def test_role_and_minutes_rejects(self):
        row_min = audit.evaluate_case(
            make_case(projected_minutes=20.0, starter_equivalent=False)
        )
        self.assertIn("insufficient_projected_minutes_or_role", row_min["reason_codes"])
        row_restrict = audit.evaluate_case(make_case(minutes_restriction=True))
        self.assertIn("minutes_restriction", row_restrict["reason_codes"])
        row_blowout = audit.evaluate_case(make_case(blowout_bench_risk="high"))
        self.assertIn("blowout_bench_risk", row_blowout["reason_codes"])
        for row in (row_restrict, row_blowout):
            self.assertEqual(row["outcome"], "PAPER_REJECT")

    def test_injury_statuses_and_just_traded_rejected(self):
        for status in ("OUT", "Out", "DOUBTFUL", "Questionable", "GTD", "DTD"):
            with self.subTest(status=status):
                row = audit.evaluate_case(make_case(injury_status=status))
                self.assertEqual(row["outcome"], "PAPER_REJECT")
                self.assertIn(f"injury_{status.upper().lower()}", row["reason_codes"])
        traded = audit.evaluate_case(make_case(just_traded=True))
        self.assertEqual(traded["outcome"], "PAPER_REJECT")
        self.assertIn("just_traded", traded["reason_codes"])

    def test_yes_player_prop_requires_exact_prot_tag(self):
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
        self.assertIsNone(
            audit.protection_problem("YES", "game_line", "KXNBA-GAME")
        )

    def test_invalid_stakes_rejected(self):
        bad_stakes = (
            float("nan"),
            float("inf"),
            float("-inf"),
            0,
            0.0,
            -1,
            -2.5,
            True,
            False,
            None,
            "10",
            [10],
        )
        for value in bad_stakes:
            with self.subTest(stake=value):
                row = audit.evaluate_case(make_case(stake_dollars=value))
                self.assertEqual(row["outcome"], "PAPER_REJECT")
                self.assertTrue(row["reason_codes"])

    def test_sport_gate(self):
        for sport in audit.CORE_SPORTS:
            self.assertEqual(audit.evaluate_case(make_case(sport=sport))["outcome"], "PAPER_PASS")
        for sport in ("SOCCER", "TENNIS", "UFC", "soccer", "Tennis", "ufc"):
            with self.subTest(sport=sport):
                row = audit.evaluate_case(make_case(sport=sport, ticker=f"KX{sport}-T1*PROT"))
                self.assertEqual(row["outcome"], "PAPER_REJECT")
                self.assertIn("non_core_sport", row["reason_codes"])

    def test_date_and_holdout_gate(self):
        self.assertEqual(audit.evaluate_case(make_case(date="2026-12-26"))["outcome"], "PAPER_PASS")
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
            {"total": 183, "pass": 18, "reject": 165},
        )
        for sport in audit.CORE_SPORTS:
            self.assertEqual(
                self.summary["by_sport"][sport],
                {"total": 30, "pass": 3, "reject": 27},
            )
        for sport in audit.REJECTED_SPORTS:
            self.assertEqual(
                self.summary["by_sport"][sport],
                {"total": 1, "pass": 0, "reject": 1},
            )

    def test_generated_against_lean_all_rejected(self):
        self.assertTrue(self.summary["against_lean_all_rejected"])
        self.assertEqual(self.summary["against_lean_count"], 12)
        against = [
            r for r in self.rows
            if "against_lean_direction" in r["reason_codes"].split(";")
        ]
        self.assertEqual(len(against), 12)
        for row in against:
            self.assertEqual(row["outcome"], "PAPER_REJECT")
            self.assertEqual(row["reason_codes"], "against_lean_direction")

    def test_generated_core_sport_cases_include_required_categories(self):
        required_names = {
            "pass_over_yes_lower_line_boundary_dec26",
            "pass_under_no_higher_line_starter_equiv",
            "pass_over_yes_lower_line_standard",
            "reject_against_lean_over_higher_alt",
            "reject_against_lean_under_lower_alt",
            "reject_missing_model_p",
            "reject_model_p_below_0.85",
            "reject_model_p_below_side_ask",
            "reject_low_projected_minutes",
            "reject_minutes_restriction",
            "reject_blowout_bench_risk",
            "reject_injury_out",
            "reject_injury_doubtful",
            "reject_injury_questionable",
            "reject_injury_gtd",
            "reject_injury_dtd",
            "reject_just_traded",
            "reject_yes_prop_missing_prot",
            "reject_yes_prop_lowercase_prot",
            "reject_yes_prop_extra_prot_tag",
            "reject_stake_nan",
            "reject_stake_inf",
            "reject_stake_zero",
            "reject_stake_negative",
            "reject_stake_bool",
            "reject_stake_missing",
            "reject_stake_nonnumeric",
            "reject_date_dec27",
            "reject_holdout_dec28",
            "reject_holdout_feb25",
        }
        for sport in audit.CORE_SPORTS:
            names = {r["case_name"] for r in self.by_sport[sport]}
            self.assertEqual(names, required_names, msg=sport)

    def test_generated_pass_cases_are_valid_side_first(self):
        pass_rows = [r for r in self.rows if r["outcome"] == "PAPER_PASS"]
        self.assertEqual(len(pass_rows), 18)
        for row in pass_rows:
            self.assertIn(row["sport"], audit.CORE_SPORTS)
            self.assertEqual(row["reason_codes"], "")
            if row["model_lean"] == "OVER":
                self.assertEqual(row["side"], "YES")
                self.assertLess(row["alt_line"], row["main_line"])
            else:
                self.assertEqual(row["model_lean"], "UNDER")
                self.assertEqual(row["side"], "NO")
                self.assertGreater(row["alt_line"], row["main_line"])
            self.assertGreaterEqual(float(row["model_p"]), 0.85)
            self.assertGreaterEqual(float(row["model_p"]), float(row["ask"]))
            self.assertEqual(row["placement_mode"], "PAPER_ONLY")

    def test_no_live_placement_path(self):
        info = audit.placement_capability()
        self.assertEqual(info["placement_mode"], "PAPER_ONLY")
        self.assertFalse(info["live_placement_path_exists"])
        self.assertTrue(info["paper_only_validation"])
        self.assertFalse(audit.LIVE_PLACEMENT_PATH)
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
                sport="SOCCER",
                date="2026-12-28",
                stake_dollars=float("nan"),
                model_p=None,
                projected_minutes=10.0,
                injury_status="OUT",
                ticker="KXSOCCER-BAD",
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
            "insufficient_projected_minutes_or_role",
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
