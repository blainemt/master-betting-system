#!/usr/bin/env python3
"""Deterministic synthetic tests for outputs/lane79/audit_lane78.py."""

import csv
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

import audit_lane78 as audit  # noqa: E402


def base_leg(sport="NBA", **overrides):
    leg = audit.make_leg(sport, 0)
    leg.update(overrides)
    return leg


def kalshi(sport="NBA", legs_list=None, protected=True, stake=25.0, date_text="2026-09-25"):
    if legs_list is None:
        legs_list = [base_leg(sport)]
    return {
        "sport": sport,
        "product": "KALSHI_COMBO",
        "synthetic_date": date_text,
        "stake": stake,
        "protected_picks_enabled": protected,
        "legs": legs_list,
    }


class SideFirstRuleTests(unittest.TestCase):
    def test_valid_over_yes_lower_passes(self):
        row = audit.evaluate_case(
            "over",
            kalshi(
                "NBA",
                [
                    base_leg(
                        "NBA",
                        side="YES",
                        lean="OVER",
                        main_line=220.5,
                        alt_line=214.5,
                        tag="*PROT",
                        model_p=0.91,
                        side_ask=0.88,
                    )
                ],
            ),
            "over pass",
        )
        self.assertEqual(row["outcome"], "PAPER_PASS")
        self.assertEqual(row["reason_code"], "OK")

    def test_valid_under_no_higher_with_starter_equivalent_passes(self):
        row = audit.evaluate_case(
            "under",
            kalshi(
                "NBA",
                [
                    base_leg(
                        "NBA",
                        side="NO",
                        lean="UNDER",
                        main_line=220.5,
                        alt_line=226.5,
                        tag=None,
                        model_p=0.92,
                        side_ask=0.89,
                        projected_minutes=22,
                        starter_equivalent=True,
                    )
                ],
            ),
            "under pass",
        )
        self.assertEqual(row["outcome"], "PAPER_PASS")

    def test_all_twelve_against_lean_high_prob_alts_rejected(self):
        rows = audit.run_cases()
        against = [r for r in rows if "against_lean" in r["case_id"]]
        self.assertEqual(len(against), 12)
        for row in against:
            self.assertEqual(row["outcome"], "PAPER_REJECT", row["case_id"])
            self.assertEqual(row["reason_code"], "REJECT_AGAINST_LEAN")

    def test_wrong_line_direction_rejected(self):
        for lean, side, alt_line, sport in (
            ("OVER", "YES", 226.5, "NBA"),
            ("UNDER", "NO", 214.5, "NFL"),
        ):
            leg = base_leg(
                sport,
                lean=lean,
                side=side,
                main_line=220.5,
                alt_line=alt_line,
                tag="*PROT" if side == "YES" else None,
                model_p=0.95,
                side_ask=0.90,
            )
            row = audit.evaluate_case("line_dir", kalshi(sport, [leg]), "line dir")
            self.assertEqual(row["outcome"], "PAPER_REJECT")
            self.assertEqual(row["reason_code"], "REJECT_ALT_LINE_DIRECTION")


class ModelPTests(unittest.TestCase):
    def test_missing_model_p_rejected(self):
        row = audit.evaluate_case(
            "missing_p", kalshi(legs_list=[base_leg("NBA", model_p=None)]), "missing"
        )
        self.assertEqual(row["reason_code"], "REJECT_MISSING_MODEL_P")

    def test_model_p_below_085_rejected(self):
        row = audit.evaluate_case(
            "low_p",
            kalshi(legs_list=[base_leg("NBA", model_p=0.84, side_ask=0.80)]),
            "low",
        )
        self.assertEqual(row["reason_code"], "REJECT_MODEL_P_BELOW_0_85")

    def test_model_p_below_side_ask_rejected(self):
        row = audit.evaluate_case(
            "below_ask",
            kalshi(legs_list=[base_leg("NBA", model_p=0.88, side_ask=0.90)]),
            "below ask",
        )
        self.assertEqual(row["reason_code"], "REJECT_MODEL_P_BELOW_SIDE_ASK")

    def test_invalid_model_p_types_rejected(self):
        for value in (True, False, "0.95", None):
            row = audit.evaluate_case(
                "bad_p",
                kalshi(legs_list=[base_leg("NBA", model_p=value)]),
                "bad model_p",
            )
            self.assertEqual(row["outcome"], "PAPER_REJECT", value)
            expected = (
                "REJECT_MISSING_MODEL_P"
                if value is None
                else "REJECT_INVALID_MODEL_P"
            )
            self.assertEqual(row["reason_code"], expected, value)


class SecureRoleAndTagTests(unittest.TestCase):
    def test_projected_minutes_below_25_without_starter_equivalent_rejected(self):
        row = audit.evaluate_case(
            "min24",
            kalshi(
                legs_list=[
                    base_leg("NBA", projected_minutes=24, starter_equivalent=False)
                ]
            ),
            "min24",
        )
        self.assertEqual(row["reason_code"], "REJECT_MINUTES_BELOW_25")

    def test_minutes_restriction_rejected(self):
        row = audit.evaluate_case(
            "restricted",
            kalshi(legs_list=[base_leg("NBA", minutes_restricted=True)]),
            "restricted",
        )
        self.assertEqual(row["reason_code"], "REJECT_MINUTES_RESTRICTED")

    def test_blowout_bench_risk_rejected(self):
        row = audit.evaluate_case(
            "blowout",
            kalshi(legs_list=[base_leg("NBA", blowout_bench_risk=True)]),
            "blowout",
        )
        self.assertEqual(row["reason_code"], "REJECT_BLOWOUT_BENCH_RISK")

    def test_bad_statuses_rejected(self):
        for status in ("Out", "Doubtful", "Questionable", "GTD", "DTD"):
            row = audit.evaluate_case(
                "status",
                kalshi(legs_list=[base_leg("NBA", status=status)]),
                "status",
            )
            self.assertEqual(row["outcome"], "PAPER_REJECT", status)
            self.assertEqual(
                row["reason_code"],
                f"REJECT_PLAYER_STATUS_{status.upper()}",
                status,
            )

    def test_just_traded_rejected(self):
        row = audit.evaluate_case(
            "traded",
            kalshi(legs_list=[base_leg("NBA", just_traded=True)]),
            "traded",
        )
        self.assertEqual(row["reason_code"], "REJECT_JUST_TRADED")

    def test_yes_player_prop_requires_exact_prot_tag(self):
        for tag, code in (
            (None, "REJECT_MISSING_PROT_TAG"),
            ("*prot", "REJECT_INVALID_PROT_TAG"),
            ("*PRO", "REJECT_INVALID_PROT_TAG"),
            ("*PROT ", "REJECT_INVALID_PROT_TAG"),
            (" *PROT", "REJECT_INVALID_PROT_TAG"),
            ("*PROTX", "REJECT_INVALID_PROT_TAG"),
            ("*PROT!", "REJECT_INVALID_PROT_TAG"),
        ):
            row = audit.evaluate_case(
                "tag",
                kalshi(legs_list=[base_leg("NBA", tag=tag)]),
                "tag",
            )
            self.assertEqual(row["outcome"], "PAPER_REJECT", repr(tag))
            self.assertEqual(row["reason_code"], code, repr(tag))

    def test_no_prop_and_non_player_market_exempt_from_prot_and_role(self):
        no_prop = base_leg(
            "NBA", side="NO", lean="UNDER", alt_line=226.5, tag=None
        )
        row = audit.evaluate_case(
            "no_prop", kalshi(legs_list=[no_prop]), "no prop"
        )
        self.assertEqual(row["outcome"], "PAPER_PASS")

        non_player = base_leg(
            "NBA",
            side="YES",
            market_type="team_market",
            tag=None,
            projected_minutes=None,
            starter_equivalent=False,
            minutes_restricted=True,
            blowout_bench_risk=True,
            status="Out",
            just_traded=True,
        )
        row = audit.evaluate_case(
            "nonplayer", kalshi(legs_list=[non_player]), "non-player"
        )
        self.assertEqual(row["outcome"], "PAPER_PASS")


class StakeMetadataAndTicketTests(unittest.TestCase):
    def test_valid_positive_finite_numeric_stakes_pass(self):
        for stake in (1, 0.01, 25.5, 500):
            row = audit.evaluate_case(
                "stake", kalshi(stake=stake), "stake"
            )
            self.assertEqual(row["outcome"], "PAPER_PASS", stake)

    def test_invalid_stakes_rejected_before_side_first(self):
        for stake, code in (
            (float("nan"), "REJECT_NONFINITE_STAKE"),
            (float("inf"), "REJECT_NONFINITE_STAKE"),
            (float("-inf"), "REJECT_NONFINITE_STAKE"),
            (0, "REJECT_NONPOSITIVE_STAKE"),
            (-1.0, "REJECT_NONPOSITIVE_STAKE"),
            (True, "REJECT_BOOL_STAKE"),
            (False, "REJECT_BOOL_STAKE"),
            ("25", "REJECT_NON_NUMERIC_STAKE"),
            ("$25", "REJECT_NON_NUMERIC_STAKE"),
            (None, "REJECT_NON_NUMERIC_STAKE"),
        ):
            ticket = kalshi(
                stake=stake,
                protected=False,
                legs_list=[base_leg("NBA", side="NO", lean="OVER")],
            )
            row = audit.evaluate_case("bad_stake", ticket, "stake")
            self.assertEqual(row["outcome"], "PAPER_REJECT", stake)
            self.assertEqual(row["reason_code"], code, stake)

    def test_non_core_sports_rejected(self):
        for sport in ("soccer", "tennis", "UFC", "nba"):
            row = audit.evaluate_case(
                "noncore", kalshi(sport=sport), "noncore"
            )
            self.assertEqual(row["outcome"], "PAPER_REJECT", sport)
            self.assertEqual(row["reason_code"], "REJECT_UNSUPPORTED_SPORT")

    def test_dates_on_or_after_2026_12_27_rejected(self):
        for text, expected in (
            ("2026-12-26", None),
            ("2026-12-27", "REJECT_DATE_ON_OR_AFTER_2026_12_27"),
            ("2026-12-28", "REJECT_DATE_ON_OR_AFTER_2026_12_27"),
            ("2027-02-25", "REJECT_DATE_ON_OR_AFTER_2026_12_27"),
            ("bad-date", "REJECT_INVALID_DATE"),
        ):
            row = audit.evaluate_case(
                "date", kalshi(date_text=text), "date"
            )
            if expected is None:
                self.assertEqual(row["outcome"], "PAPER_PASS", text)
            else:
                self.assertEqual(row["outcome"], "PAPER_REJECT", text)
                self.assertEqual(row["reason_code"], expected, text)

    def test_kalshi_protected_picks_required(self):
        for value in (False, None, 1, "True"):
            row = audit.evaluate_case(
                "protected", kalshi(protected=value), "protected"
            )
            self.assertEqual(row["outcome"], "PAPER_REJECT", value)
            self.assertEqual(row["reason_code"], "REJECT_PROTECTED_PICKS_DISABLED")
        row = audit.evaluate_case("protected", kalshi(protected=True), "protected")
        self.assertEqual(row["outcome"], "PAPER_PASS")

    def test_dabble_exactly_16_legs(self):
        self.assertEqual(
            audit.evaluate_case("d16", audit.dabble("NBA", 16), "dabble")[
                "outcome"
            ],
            "PAPER_PASS",
        )
        for count in (1, 15, 17, 20):
            row = audit.evaluate_case(
                "dbad", audit.dabble("NBA", count), "dabble bad"
            )
            self.assertEqual(row["outcome"], "PAPER_REJECT", count)
            self.assertEqual(row["reason_code"], "REJECT_DABBLE_LEG_COUNT", count)

    def test_capped_same_tier_swap_never_tighter(self):
        ladder, asked, alt = audit.ladder_with_alt("NBA")
        leg = base_leg(
            "NBA", player=asked, tier="T2", lean="OVER", side="YES",
            main_line=220.5, alt_line=214.5, tag="*PROT",
        )
        ticket = kalshi("NBA", [leg])
        ticket["ladder"] = ladder
        row = audit.evaluate_case("swap", ticket, "swap")
        self.assertEqual(row["outcome"], "PAPER_PASS")
        self.assertEqual(row["reason_code"], "OK_SAME_TIER_SWAP")
        self.assertEqual(row["placed_player"], alt)
        self.assertNotEqual(row["placed_player"], row["requested_player"])

        ladder2, asked2 = audit.ladder_no_alt("NFL")
        leg2 = base_leg(
            "NFL", player=asked2, tier="T2", lean="OVER", side="YES",
            main_line=220.5, alt_line=214.5, tag="*PROT",
        )
        ticket2 = kalshi("NFL", [leg2])
        ticket2["ladder"] = ladder2
        row2 = audit.evaluate_case("noalt", ticket2, "no alt")
        self.assertEqual(row2["outcome"], "PAPER_REJECT")
        self.assertEqual(row2["reason_code"], "REJECT_NO_SAME_TIER_ALTERNATIVE")


class StudyAndCsvTests(unittest.TestCase):
    def test_counts_overall_by_sport_against_lean_and_global(self):
        rows = audit.run_cases()
        s = audit.summarize(rows)
        self.assertEqual(len(rows), 183)
        self.assertEqual(len({r["case_id"] for r in rows}), 183)
        self.assertEqual(s["overall"], {"pass": 18, "reject": 165, "total": 183})
        self.assertEqual(s["global_guards"], {"reject": 3, "total": 3})
        self.assertEqual(s["against_lean_cases"], 12)
        self.assertEqual(s["against_lean_rejected"], 12)
        for sport in audit.CORE:
            self.assertEqual(
                s["by_sport"][sport],
                {"pass": 3, "reject": 27, "total": 30},
                sport,
            )

    def test_paper_only_no_live_path_deterministic_and_csv_matches(self):
        self.assertTrue(audit.PAPER_ONLY)
        self.assertFalse(audit.LIVE_PLACEMENT_PATH_EXISTS)
        first = audit.run_cases()
        second = audit.run_cases()
        self.assertEqual(first, second)
        s = audit.summarize(first)
        self.assertTrue(s["all_paper_only"])
        self.assertFalse(s["live_placement_path_exists"])
        for row in first:
            self.assertIn(row["outcome"], ("PAPER_PASS", "PAPER_REJECT"))
            self.assertIs(row["live_placement"], False)
            self.assertIs(row["synthetic"], True)

        path = Path(__file__).resolve().with_name("side_first_cases.csv")
        self.assertTrue(
            path.exists(),
            "side_first_cases.csv should be generated by audit_lane78.py",
        )
        with path.open("r", encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            self.assertEqual(reader.fieldnames, audit.CSV_FIELDS)
            csv_rows = list(reader)
        self.assertEqual(len(csv_rows), len(first))
        self.assertEqual(
            [r["case_id"] for r in csv_rows], [r["case_id"] for r in first]
        )
        for csv_row, generated in zip(csv_rows, first):
            self.assertEqual(csv_row["sport"], generated["sport"])
            self.assertEqual(csv_row["scope"], generated["scope"])
            self.assertEqual(csv_row["outcome"], generated["outcome"])
            self.assertEqual(csv_row["reason_code"], generated["reason_code"])
            self.assertEqual(
                csv_row["live_placement"], str(generated["live_placement"])
            )
            self.assertEqual(csv_row["synthetic"], str(generated["synthetic"]))


if __name__ == "__main__":
    unittest.main()
