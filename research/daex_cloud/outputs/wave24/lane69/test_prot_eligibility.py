#!/usr/bin/env python3
"""Deterministic synthetic tests for outputs/lane69/prot_eligibility.py."""

import csv
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

import prot_eligibility as pe  # noqa: E402


def kalshi(
    sport="NBA",
    legs_list=None,
    protected=True,
    stake=25.0,
    date_text="2026-10-05",
):
    if legs_list is None:
        legs_list = [pe.make_leg(sport, 0, side="YES", tag="*PROT")]
    return {
        "sport": sport,
        "product": "KALSHI_COMBO",
        "synthetic_date": date_text,
        "stake": stake,
        "protected_picks_enabled": protected,
        "legs": legs_list,
    }


class StakeAndMetadataTests(unittest.TestCase):
    def test_positive_finite_numeric_stakes_pass(self):
        for value in (1, 0.01, 25.5, 1000):
            row = pe.evaluate_case("ok", kalshi(stake=value))
            self.assertEqual(row["outcome"], "PAPER_PASS", value)

    def test_invalid_stakes_rejected_before_eligibility(self):
        cases = (
            (float("nan"), "REJECT_NONFINITE_STAKE"),
            (float("inf"), "REJECT_NONFINITE_STAKE"),
            (float("-inf"), "REJECT_NONFINITE_STAKE"),
            (0, "REJECT_NONPOSITIVE_STAKE"),
            (-5.0, "REJECT_NONPOSITIVE_STAKE"),
            (True, "REJECT_BOOL_STAKE"),
            (False, "REJECT_BOOL_STAKE"),
            ("25", "REJECT_NON_NUMERIC_STAKE"),
            ("$25", "REJECT_NON_NUMERIC_STAKE"),
            (None, "REJECT_NON_NUMERIC_STAKE"),
        )
        for value, code in cases:
            # Also break side/protected to verify stake wins.
            ticket = kalshi(
                stake=value,
                protected=False,
                legs_list=[pe.make_leg("NBA", 0, side="YES", tag=None)],
            )
            row = pe.evaluate_case("bad_stake", ticket)
            self.assertEqual(row["outcome"], "PAPER_REJECT", value)
            self.assertEqual(row["reason_code"], code, value)

    def test_non_core_sports_rejected(self):
        for sport in ("soccer", "tennis", "UFC", "nba"):
            row = pe.evaluate_case("noncore", kalshi(sport=sport))
            self.assertEqual(row["outcome"], "PAPER_REJECT", sport)
            self.assertEqual(row["reason_code"], "REJECT_UNSUPPORTED_SPORT")

    def test_dates_on_or_after_2026_12_27_rejected(self):
        for date_text, expected in (
            ("2026-12-26", None),
            ("2026-12-27", "REJECT_DATE_ON_OR_AFTER_2026_12_27"),
            ("2026-12-28", "REJECT_DATE_ON_OR_AFTER_2026_12_27"),
            ("2027-02-25", "REJECT_DATE_ON_OR_AFTER_2026_12_27"),
            ("bad-date", "REJECT_INVALID_DATE"),
        ):
            row = pe.evaluate_case("date", kalshi(date_text=date_text))
            if expected is None:
                self.assertEqual(row["outcome"], "PAPER_PASS", date_text)
            else:
                self.assertEqual(row["outcome"], "PAPER_REJECT", date_text)
                self.assertEqual(row["reason_code"], expected, date_text)


class ProtectedPicksTests(unittest.TestCase):
    def test_kalshi_requires_protected_picks_enabled(self):
        for value in (False, None, 1, "True"):
            row = pe.evaluate_case("protected", kalshi(protected=value))
            self.assertEqual(row["outcome"], "PAPER_REJECT", value)
            self.assertEqual(row["reason_code"], "REJECT_PROTECTED_PICKS_DISABLED")
        row = pe.evaluate_case("protected", kalshi(protected=True))
        self.assertEqual(row["outcome"], "PAPER_PASS")

    def test_exact_prot_tag_accepts_only_exact(self):
        ticket = kalshi(
            legs_list=[pe.make_leg("NBA", 0, side="YES", tag="*PROT")]
        )
        row = pe.evaluate_case("tag_ok", ticket)
        self.assertEqual(row["outcome"], "PAPER_PASS")
        self.assertEqual(row["reason_code"], "OK")

    def test_missing_lowercase_partial_extra_tags_reject(self):
        for tag, code in (
            (None, "REJECT_MISSING_PROT_TAG"),
            ("*prot", "REJECT_INVALID_PROT_TAG"),
            ("*PRO", "REJECT_INVALID_PROT_TAG"),
            ("*PROTX", "REJECT_INVALID_PROT_TAG"),
            ("*PROT ", "REJECT_INVALID_PROT_TAG"),
            (" *PROT", "REJECT_INVALID_PROT_TAG"),
            ("*PROT!", "REJECT_INVALID_PROT_TAG"),
            ("PROT", "REJECT_INVALID_PROT_TAG"),
            ("", "REJECT_INVALID_PROT_TAG"),
        ):
            ticket = kalshi(
                legs_list=[pe.make_leg("NBA", 0, side="YES", tag=tag)]
            )
            row = pe.evaluate_case("tag_bad", ticket)
            self.assertEqual(row["outcome"], "PAPER_REJECT", repr(tag))
            self.assertEqual(row["reason_code"], code, repr(tag))

    def test_no_side_does_not_require_prot_tag(self):
        for tag in (None, "", "*PROT", "*prot"):
            ticket = kalshi(
                legs_list=[pe.make_leg("NBA", 0, side="NO", tag=tag)]
            )
            row = pe.evaluate_case("no_side", ticket)
            self.assertEqual(row["outcome"], "PAPER_PASS", repr(tag))

    def test_non_player_market_does_not_require_prot_tag(self):
        for side in ("YES", "NO"):
            for tag in (None, "", "*PROT", "*prot"):
                ticket = kalshi(
                    legs_list=[
                        pe.make_leg(
                            "NBA",
                            0,
                            side=side,
                            market_type="team_market",
                            tag=tag,
                        )
                    ]
                )
                row = pe.evaluate_case("non_player", ticket)
                self.assertEqual(row["outcome"], "PAPER_PASS", (side, repr(tag)))

    def test_invalid_side_and_market_rejected(self):
        for leg, code in (
            (pe.make_leg("NBA", 0, side="yes", tag="*PROT"), "REJECT_INVALID_SIDE"),
            (pe.make_leg("NBA", 0, side=None, tag="*PROT"), "REJECT_INVALID_SIDE"),
            (
                pe.make_leg("NBA", 0, side="YES", market_type="unknown", tag="*PROT"),
                "REJECT_INVALID_MARKET",
            ),
        ):
            row = pe.evaluate_case("bad_leg", kalshi(legs_list=[leg]))
            self.assertEqual(row["outcome"], "PAPER_REJECT")
            self.assertEqual(row["reason_code"], code)


class DabbleAndCappedTests(unittest.TestCase):
    def test_dabble_exactly_16_legs(self):
        good = pe.dabble_ticket("NBA", 16)
        self.assertEqual(pe.evaluate_case("d16", good)["outcome"], "PAPER_PASS")
        for count in (15, 17, 1, 20):
            ticket = pe.dabble_ticket("NBA", count)
            row = pe.evaluate_case("dbad", ticket)
            self.assertEqual(row["outcome"], "PAPER_REJECT", count)
            self.assertEqual(row["reason_code"], "REJECT_DABBLE_LEG_COUNT", count)

    def test_dabble_does_not_require_kalshi_protected_flag(self):
        ticket = pe.dabble_ticket("NFL", 16)
        self.assertFalse(ticket["protected_picks_enabled"])
        self.assertEqual(pe.evaluate_case("dabble", ticket)["outcome"], "PAPER_PASS")

    def test_capped_player_swaps_same_tier_never_tighter(self):
        sport = "NBA"
        ladder, asked, alt = pe.ladder_alt(sport)
        ticket = kalshi(
            sport,
            legs_list=[
                pe.make_leg(
                    sport,
                    0,
                    side="YES",
                    tag="*PROT",
                    player=asked,
                    tier="L2",
                )
            ],
        )
        ticket["ladder"] = ladder
        row = pe.evaluate_case("swap", ticket)
        self.assertEqual(row["outcome"], "PAPER_PASS")
        self.assertEqual(row["reason_code"], "OK_SAME_TIER_SWAP")
        self.assertEqual(row["requested_player"], asked)
        self.assertEqual(row["placed_player"], alt)
        self.assertNotEqual(row["placed_player"], row["requested_player"])

    def test_capped_no_alternative_rejects_not_tighter(self):
        ladder, asked = pe.ladder_no_alt("NFL")
        ticket = kalshi(
            "NFL",
            legs_list=[
                pe.make_leg(
                    "NFL",
                    0,
                    side="YES",
                    tag="*PROT",
                    player=asked,
                    tier="L2",
                )
            ],
        )
        ticket["ladder"] = ladder
        row = pe.evaluate_case("noalt", ticket)
        self.assertEqual(row["outcome"], "PAPER_REJECT")
        self.assertEqual(row["reason_code"], "REJECT_NO_SAME_TIER_ALTERNATIVE")
        self.assertEqual(row["placed_player"], "")

    def test_uncapped_player_kept(self):
        ladder, asked, _ = pe.ladder_alt("NHL")
        ladder[0]["exposure"] = 5
        ticket = kalshi(
            "NHL",
            legs_list=[
                pe.make_leg(
                    "NHL",
                    0,
                    side="YES",
                    tag="*PROT",
                    player=asked,
                    tier="L2",
                )
            ],
        )
        ticket["ladder"] = ladder
        row = pe.evaluate_case("keep", ticket)
        self.assertEqual(row["outcome"], "PAPER_PASS")
        self.assertEqual(row["reason_code"], "OK")
        self.assertEqual(row["placed_player"], asked)


class StudyAndCsvTests(unittest.TestCase):
    def test_case_counts_overall_and_by_sport(self):
        rows = pe.run_cases()
        summary = pe.summarize(rows)
        self.assertEqual(len(rows), 60)
        self.assertEqual(len({r["case_id"] for r in rows}), 60)
        self.assertEqual(summary["overall"], {"pass": 30, "reject": 30, "total": 60})
        self.assertEqual(summary["global_guards"], {"reject": 6, "total": 6})
        for sport in pe.CORE:
            self.assertEqual(
                summary["by_sport"][sport],
                {"pass": 5, "reject": 4, "total": 9},
                sport,
            )

    def test_every_core_sport_has_valid_and_rejected_paper_cases(self):
        rows = pe.run_cases()
        for sport in pe.CORE:
            sport_rows = [
                r for r in rows if r["scope"] == "sport" and r["sport"] == sport
            ]
            self.assertTrue(any(r["outcome"] == "PAPER_PASS" for r in sport_rows))
            self.assertTrue(any(r["outcome"] == "PAPER_REJECT" for r in sport_rows))
            self.assertTrue(all(r["synthetic_date"] <= "2026-12-26" for r in sport_rows))

    def test_all_outcomes_paper_only_and_no_live_path(self):
        self.assertTrue(pe.PAPER_ONLY)
        self.assertFalse(pe.LIVE_PLACEMENT_PATH_EXISTS)
        for row in pe.run_cases():
            self.assertIn(row["outcome"], ("PAPER_PASS", "PAPER_REJECT"))
            self.assertIs(row["live_placement"], False)
            self.assertIs(row["synthetic"], True)

    def test_global_guard_cases_rejected(self):
        by_id = {r["case_id"]: r for r in pe.run_cases()}
        expected = {
            "date_reject_2026_12_27": "REJECT_DATE_ON_OR_AFTER_2026_12_27",
            "date_reject_holdout_2026_12_28": "REJECT_DATE_ON_OR_AFTER_2026_12_27",
            "non_core_soccer": "REJECT_UNSUPPORTED_SPORT",
            "non_core_tennis": "REJECT_UNSUPPORTED_SPORT",
            "non_core_UFC": "REJECT_UNSUPPORTED_SPORT",
            "capped_no_alt_NBA": "REJECT_NO_SAME_TIER_ALTERNATIVE",
        }
        for case_id, code in expected.items():
            row = by_id[case_id]
            self.assertEqual(row["scope"], "global", case_id)
            self.assertEqual(row["outcome"], "PAPER_REJECT", case_id)
            self.assertEqual(row["reason_code"], code, case_id)

    def test_deterministic(self):
        self.assertEqual(pe.run_cases(), pe.run_cases())

    def test_csv_matches_generated_rows(self):
        path = Path(__file__).resolve().with_name("eligibility_cases.csv")
        self.assertTrue(path.exists(), "eligibility_cases.csv should be generated by prot_eligibility.py")
        with path.open("r", encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            self.assertEqual(reader.fieldnames, pe.CSV_FIELDS)
            rows = list(reader)
        expected = pe.run_cases()
        self.assertEqual(len(rows), len(expected))
        self.assertEqual([r["case_id"] for r in rows], [r["case_id"] for r in expected])
        for csv_row, generated in zip(rows, expected):
            self.assertEqual(csv_row["sport"], generated["sport"])
            self.assertEqual(csv_row["scope"], generated["scope"])
            self.assertEqual(csv_row["outcome"], generated["outcome"])
            self.assertEqual(csv_row["reason_code"], generated["reason_code"])
            self.assertEqual(csv_row["live_placement"], str(generated["live_placement"]))
            self.assertEqual(csv_row["synthetic"], str(generated["synthetic"]))


if __name__ == "__main__":
    unittest.main()
