#!/usr/bin/env python3
"""Deterministic synthetic tests for outputs/lane76/audit_lane73.py."""

import csv
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

import audit_lane73 as audit  # noqa: E402


def make_kalshi(
    sport="NBA",
    legs_list=None,
    protected=True,
    stake=18.5,
    date_text="2026-10-01",
):
    if legs_list is None:
        legs_list = [audit.make_leg(sport, 0, side="YES", tag="*PROT")]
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
        for value in (1, 0.01, 18.5, 500):
            row = audit.evaluate_case("ok", make_kalshi(stake=value), "stake")
            self.assertEqual(row["outcome"], "PAPER_PASS", value)

    def test_invalid_stakes_rejected_before_eligibility(self):
        for value, code in (
            (float("nan"), "REJECT_NONFINITE_STAKE"),
            (float("inf"), "REJECT_NONFINITE_STAKE"),
            (float("-inf"), "REJECT_NONFINITE_STAKE"),
            (0, "REJECT_NONPOSITIVE_STAKE"),
            (-3.0, "REJECT_NONPOSITIVE_STAKE"),
            (True, "REJECT_BOOL_STAKE"),
            (False, "REJECT_BOOL_STAKE"),
            ("18.5", "REJECT_NON_NUMERIC_STAKE"),
            ("$18.50", "REJECT_NON_NUMERIC_STAKE"),
            (None, "REJECT_NON_NUMERIC_STAKE"),
        ):
            ticket = make_kalshi(
                stake=value,
                protected=False,
                legs_list=[audit.make_leg("NBA", 0, side="YES", tag=None)],
            )
            row = audit.evaluate_case("bad_stake", ticket, "stake")
            self.assertEqual(row["outcome"], "PAPER_REJECT", value)
            self.assertEqual(row["reason_code"], code, value)

    def test_non_core_sports_rejected(self):
        for sport in ("soccer", "tennis", "UFC", "nba"):
            row = audit.evaluate_case("noncore", make_kalshi(sport=sport), "noncore")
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
            row = audit.evaluate_case("date", make_kalshi(date_text=text), "date")
            if expected is None:
                self.assertEqual(row["outcome"], "PAPER_PASS", text)
            else:
                self.assertEqual(row["outcome"], "PAPER_REJECT", text)
                self.assertEqual(row["reason_code"], expected, text)


class ProxyAndTagTests(unittest.TestCase):
    def test_kalshi_protected_picks_required(self):
        for value in (False, None, 1, "True"):
            row = audit.evaluate_case(
                "protected", make_kalshi(protected=value), "protected"
            )
            self.assertEqual(row["outcome"], "PAPER_REJECT", value)
            self.assertEqual(row["reason_code"], "REJECT_PROTECTED_PICKS_DISABLED")
        row = audit.evaluate_case("protected", make_kalshi(protected=True), "protected")
        self.assertEqual(row["outcome"], "PAPER_PASS")

    def test_exact_tag_passes(self):
        row = audit.evaluate_case(
            "exact",
            make_kalshi(
                legs_list=[audit.make_leg("NBA", 0, side="YES", tag="*PROT")]
            ),
            "exact tag",
        )
        self.assertEqual(row["outcome"], "PAPER_PASS")
        self.assertEqual(row["reason_code"], "OK")

    def test_missing_tag_rejects(self):
        row = audit.evaluate_case(
            "missing",
            make_kalshi(
                legs_list=[audit.make_leg("NBA", 0, side="YES", tag=None)]
            ),
            "missing tag",
        )
        self.assertEqual(row["outcome"], "PAPER_REJECT")
        self.assertEqual(row["reason_code"], "REJECT_MISSING_PROT_TAG")

    def test_lowercase_tag_rejects(self):
        for tag in ("*prot", "*Prot", "*pRo"):
            row = audit.evaluate_case(
                "lower",
                make_kalshi(
                    legs_list=[audit.make_leg("NBA", 0, side="YES", tag=tag)]
                ),
                "lowercase",
            )
            self.assertEqual(row["outcome"], "PAPER_REJECT", tag)
            self.assertEqual(row["reason_code"], "REJECT_INVALID_PROT_TAG")

    def test_partial_tag_rejects(self):
        for tag in ("*PRO", "*P", "PROT", "prot", ""):
            row = audit.evaluate_case(
                "partial",
                make_kalshi(
                    legs_list=[audit.make_leg("NBA", 0, side="YES", tag=tag)]
                ),
                "partial",
            )
            self.assertEqual(row["outcome"], "PAPER_REJECT", repr(tag))
            self.assertEqual(row["reason_code"], "REJECT_INVALID_PROT_TAG")

    def test_spaced_tag_rejects(self):
        for tag in ("*PROT ", " *PROT", " *PROT ", "* PRO T", "\t*PROT"):
            row = audit.evaluate_case(
                "spaced",
                make_kalshi(
                    legs_list=[audit.make_leg("NBA", 0, side="YES", tag=tag)]
                ),
                "spaced",
            )
            self.assertEqual(row["outcome"], "PAPER_REJECT", repr(tag))
            self.assertEqual(row["reason_code"], "REJECT_INVALID_PROT_TAG")

    def test_extra_character_tag_rejects(self):
        for tag in ("*PROTX", "*PROT!", "*PROT*", "*PROT2", "*PROTS"):
            row = audit.evaluate_case(
                "extra",
                make_kalshi(
                    legs_list=[audit.make_leg("NBA", 0, side="YES", tag=tag)]
                ),
                "extra",
            )
            self.assertEqual(row["outcome"], "PAPER_REJECT", repr(tag))
            self.assertEqual(row["reason_code"], "REJECT_INVALID_PROT_TAG")

    def test_no_side_tag_exempt(self):
        for tag in (None, "", "N/A", "*prot", "*PROT"):
            row = audit.evaluate_case(
                "no_side",
                make_kalshi(
                    legs_list=[audit.make_leg("NBA", 0, side="NO", tag=tag)]
                ),
                "NO exempt",
            )
            self.assertEqual(row["outcome"], "PAPER_PASS", repr(tag))

    def test_non_player_market_tag_exempt(self):
        for side in ("YES", "NO"):
            for tag in (None, "", "N/A", "*prot", "*PROT"):
                row = audit.evaluate_case(
                    "nonplayer",
                    make_kalshi(
                        legs_list=[
                            audit.make_leg(
                                "NBA",
                                0,
                                side=side,
                                market_type="team_market",
                                tag=tag,
                            )
                        ]
                    ),
                    "non-player exempt",
                )
                self.assertEqual(row["outcome"], "PAPER_PASS", (side, repr(tag)))

    def test_invalid_side_and_market_reject(self):
        for leg, code in (
            (audit.make_leg("NBA", 0, side="yes", tag="*PROT"), "REJECT_INVALID_SIDE"),
            (audit.make_leg("NBA", 0, side=None, tag="*PROT"), "REJECT_INVALID_SIDE"),
            (
                audit.make_leg("NBA", 0, side="YES", market_type="bad", tag="*PROT"),
                "REJECT_INVALID_MARKET",
            ),
        ):
            row = audit.evaluate_case(
                "badleg", make_kalshi(legs_list=[leg]), "bad leg"
            )
            self.assertEqual(row["outcome"], "PAPER_REJECT")
            self.assertEqual(row["reason_code"], code)


class DabbleAndCappedTests(unittest.TestCase):
    def test_dabble_exact16_passes(self):
        row = audit.evaluate_case("d16", audit.dabble_ticket("NBA", 16), "dabble")
        self.assertEqual(row["outcome"], "PAPER_PASS")

    def test_dabble_wrong_leg_counts_reject(self):
        for count in (1, 15, 17, 20):
            row = audit.evaluate_case(
                "dbad", audit.dabble_ticket("NBA", count), "bad dabble"
            )
            self.assertEqual(row["outcome"], "PAPER_REJECT", count)
            self.assertEqual(row["reason_code"], "REJECT_DABBLE_LEG_COUNT", count)

    def test_dabble_no_kalshi_protected_flag_required(self):
        ticket = audit.dabble_ticket("NFL", 16)
        self.assertFalse(ticket["protected_picks_enabled"])
        self.assertEqual(
            audit.evaluate_case("dabble", ticket, "dabble")["outcome"],
            "PAPER_PASS",
        )

    def test_capped_player_swaps_same_tier_never_tighter(self):
        ladder, asked, alt = audit.ladder_with_alt("NBA")
        ticket = make_kalshi(
            "NBA",
            [
                audit.make_leg(
                    "NBA",
                    0,
                    side="YES",
                    tag="*PROT",
                    player=asked,
                    tier="T6",
                )
            ],
        )
        ticket["ladder"] = ladder
        row = audit.evaluate_case("swap", ticket, "swap")
        self.assertEqual(row["outcome"], "PAPER_PASS")
        self.assertEqual(row["reason_code"], "OK_SAME_TIER_SWAP")
        self.assertEqual(row["requested_player"], asked)
        self.assertEqual(row["placed_player"], alt)
        self.assertNotEqual(row["placed_player"], row["requested_player"])

    def test_capped_no_alt_rejects_and_uncapped_kept(self):
        ladder, asked = audit.ladder_no_alt("NFL")
        ticket = make_kalshi(
            "NFL",
            [
                audit.make_leg(
                    "NFL",
                    0,
                    side="YES",
                    tag="*PROT",
                    player=asked,
                    tier="T6",
                )
            ],
        )
        ticket["ladder"] = ladder
        row = audit.evaluate_case("noalt", ticket, "no alt")
        self.assertEqual(row["outcome"], "PAPER_REJECT")
        self.assertEqual(row["reason_code"], "REJECT_NO_SAME_TIER_ALTERNATIVE")
        self.assertEqual(row["placed_player"], "")

        ladder2, asked2, _ = audit.ladder_with_alt("NHL")
        ladder2[0]["used"] = 5
        t2 = make_kalshi(
            "NHL",
            [
                audit.make_leg(
                    "NHL",
                    0,
                    side="YES",
                    tag="*PROT",
                    player=asked2,
                    tier="T6",
                )
            ],
        )
        t2["ladder"] = ladder2
        row2 = audit.evaluate_case("keep", t2, "uncapped keep")
        self.assertEqual(row2["outcome"], "PAPER_PASS")
        self.assertEqual(row2["placed_player"], asked2)


class StudyAndCsvTests(unittest.TestCase):
    def test_counts_overall_by_sport_and_global_guards(self):
        rows = audit.run_cases()
        summary = audit.summarize(rows)
        self.assertEqual(len(rows), 60)
        self.assertEqual(len({r["case_id"] for r in rows}), 60)
        self.assertEqual(summary["overall"], {"pass": 30, "reject": 30, "total": 60})
        self.assertEqual(summary["global_guards"], {"reject": 6, "total": 6})
        for sport in audit.CORE:
            self.assertEqual(
                summary["by_sport"][sport],
                {"pass": 5, "reject": 4, "total": 9},
                sport,
            )

    def test_paper_only_no_live_path_and_csv_deterministic(self):
        self.assertTrue(audit.PAPER_ONLY)
        self.assertFalse(audit.LIVE_PLACEMENT_PATH_EXISTS)
        first = audit.run_cases()
        second = audit.run_cases()
        self.assertEqual(first, second)
        summary = audit.summarize(first)
        self.assertTrue(summary["all_paper_only"])
        self.assertFalse(summary["live_placement_path_exists"])
        for row in first:
            self.assertIn(row["outcome"], ("PAPER_PASS", "PAPER_REJECT"))
            self.assertIs(row["live_placement"], False)
            self.assertIs(row["synthetic"], True)

        path = Path(__file__).resolve().with_name("eligibility_cases.csv")
        self.assertTrue(
            path.exists(),
            "eligibility_cases.csv should be generated by audit_lane73.py",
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
