#!/usr/bin/env python3
"""Deterministic synthetic tests for outputs/lane73/audit_lane69.py."""

import csv
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

import audit_lane69 as audit  # noqa: E402


def kalshi(
    sport="NBA",
    legs_list=None,
    protected=True,
    stake=30.0,
    date_text="2026-09-22",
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
        for value in (1, 0.01, 30.5, 999):
            row = audit.evaluate("ok", kalshi(stake=value), "stake")
            self.assertEqual(row["outcome"], "PAPER_PASS", value)

    def test_invalid_stakes_rejected_before_eligibility(self):
        for value, code in (
            (float("nan"), "REJECT_NONFINITE_STAKE"),
            (float("inf"), "REJECT_NONFINITE_STAKE"),
            (float("-inf"), "REJECT_NONFINITE_STAKE"),
            (0, "REJECT_NONPOSITIVE_STAKE"),
            (-4.0, "REJECT_NONPOSITIVE_STAKE"),
            (True, "REJECT_BOOL_STAKE"),
            (False, "REJECT_BOOL_STAKE"),
            ("30", "REJECT_NON_NUMERIC_STAKE"),
            ("$30", "REJECT_NON_NUMERIC_STAKE"),
            (None, "REJECT_NON_NUMERIC_STAKE"),
        ):
            ticket = kalshi(
                stake=value,
                protected=False,
                legs_list=[audit.make_leg("NBA", 0, side="YES", tag=None)],
            )
            row = audit.evaluate("bad_stake", ticket, "stake")
            self.assertEqual(row["outcome"], "PAPER_REJECT", value)
            self.assertEqual(row["reason_code"], code, value)

    def test_non_core_sports_rejected(self):
        for sport in ("soccer", "tennis", "UFC", "nba"):
            row = audit.evaluate("noncore", kalshi(sport=sport), "noncore")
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
            row = audit.evaluate("date", kalshi(date_text=text), "date")
            if expected is None:
                self.assertEqual(row["outcome"], "PAPER_PASS", text)
            else:
                self.assertEqual(row["outcome"], "PAPER_REJECT", text)
                self.assertEqual(row["reason_code"], expected, text)


class ProtectedAndTagTests(unittest.TestCase):
    def test_kalshi_requires_protected_picks_enabled(self):
        for value in (False, None, 1, "True"):
            row = audit.evaluate("protected", kalshi(protected=value), "protected")
            self.assertEqual(row["outcome"], "PAPER_REJECT", value)
            self.assertEqual(row["reason_code"], "REJECT_PROTECTED_PICKS_DISABLED")
        row = audit.evaluate("protected", kalshi(protected=True), "protected")
        self.assertEqual(row["outcome"], "PAPER_PASS")

    def test_exact_prot_tag_accepts_only_exact(self):
        ticket = kalshi(
            legs_list=[audit.make_leg("NBA", 0, side="YES", tag="*PROT")]
        )
        row = audit.evaluate("tag_ok", ticket, "tag")
        self.assertEqual(row["outcome"], "PAPER_PASS")
        self.assertEqual(row["reason_code"], "OK")

    def test_missing_tag_rejected(self):
        ticket = kalshi(legs_list=[audit.make_leg("NBA", 0, side="YES", tag=None)])
        row = audit.evaluate("missing", ticket, "tag")
        self.assertEqual(row["outcome"], "PAPER_REJECT")
        self.assertEqual(row["reason_code"], "REJECT_MISSING_PROT_TAG")

    def test_lowercase_tag_rejected(self):
        for tag in ("*prot", "*Prot", "*pRo"):
            ticket = kalshi(
                legs_list=[audit.make_leg("NBA", 0, side="YES", tag=tag)]
            )
            row = audit.evaluate("lower", ticket, "tag")
            self.assertEqual(row["outcome"], "PAPER_REJECT", tag)
            self.assertEqual(row["reason_code"], "REJECT_INVALID_PROT_TAG")

    def test_partial_tag_rejected(self):
        for tag in ("*PRO", "*P", "PROT", "prot", ""):
            ticket = kalshi(
                legs_list=[audit.make_leg("NBA", 0, side="YES", tag=tag)]
            )
            row = audit.evaluate("partial", ticket, "tag")
            self.assertEqual(row["outcome"], "PAPER_REJECT", repr(tag))
            self.assertEqual(row["reason_code"], "REJECT_INVALID_PROT_TAG")

    def test_extra_character_and_whitespace_tags_rejected(self):
        for tag in ("*PROTX", "*PROT!", "*PROT*", "*PROT ", " *PROT", " *PROT "):
            ticket = kalshi(
                legs_list=[audit.make_leg("NBA", 0, side="YES", tag=tag)]
            )
            row = audit.evaluate("extra", ticket, "tag")
            self.assertEqual(row["outcome"], "PAPER_REJECT", repr(tag))
            self.assertEqual(row["reason_code"], "REJECT_INVALID_PROT_TAG")

    def test_no_side_does_not_require_prot_tag(self):
        for tag in (None, "", "N/A", "*prot", "*PROT"):
            ticket = kalshi(
                legs_list=[audit.make_leg("NBA", 0, side="NO", tag=tag)]
            )
            row = audit.evaluate("no", ticket, "no side")
            self.assertEqual(row["outcome"], "PAPER_PASS", repr(tag))

    def test_non_player_market_does_not_require_prot_tag(self):
        for side in ("YES", "NO"):
            for tag in (None, "", "N/A", "*prot", "*PROT"):
                ticket = kalshi(
                    legs_list=[
                        audit.make_leg(
                            "NBA",
                            0,
                            side=side,
                            market="team_market",
                            tag=tag,
                        )
                    ]
                )
                row = audit.evaluate("team", ticket, "non-player")
                self.assertEqual(row["outcome"], "PAPER_PASS", (side, repr(tag)))

    def test_invalid_side_and_market_rejected(self):
        for leg, code in (
            (audit.make_leg("NBA", 0, side="yes", tag="*PROT"), "REJECT_INVALID_SIDE"),
            (audit.make_leg("NBA", 0, side=None, tag="*PROT"), "REJECT_INVALID_SIDE"),
            (
                audit.make_leg("NBA", 0, side="YES", market="bad", tag="*PROT"),
                "REJECT_INVALID_MARKET",
            ),
        ):
            row = audit.evaluate("badleg", kalshi(legs_list=[leg]), "bad leg")
            self.assertEqual(row["outcome"], "PAPER_REJECT")
            self.assertEqual(row["reason_code"], code)


class DabbleAndCappedTests(unittest.TestCase):
    def test_dabble_exactly_16_legs(self):
        row = audit.evaluate("d16", audit.dabble("NBA", 16), "dabble 16")
        self.assertEqual(row["outcome"], "PAPER_PASS")

    def test_dabble_wrong_leg_counts_rejected(self):
        for count in (1, 15, 17, 20):
            row = audit.evaluate("dbad", audit.dabble("NBA", count), "dabble bad")
            self.assertEqual(row["outcome"], "PAPER_REJECT", count)
            self.assertEqual(row["reason_code"], "REJECT_DABBLE_LEG_COUNT", count)

    def test_dabble_does_not_require_kalshi_protected_flag(self):
        ticket = audit.dabble("NFL", 16)
        self.assertFalse(ticket["protected_picks_enabled"])
        self.assertEqual(
            audit.evaluate("dabble", ticket, "dabble")["outcome"], "PAPER_PASS"
        )

    def test_capped_player_swaps_same_tier_never_tighter(self):
        ladder, asked, alt = audit.ladder_with_alt("NBA")
        ticket = kalshi(
            "NBA",
            [
                audit.make_leg(
                    "NBA",
                    0,
                    side="YES",
                    tag="*PROT",
                    player=asked,
                    tier="T4",
                )
            ],
        )
        ticket["ladder"] = ladder
        row = audit.evaluate("swap", ticket, "swap")
        self.assertEqual(row["outcome"], "PAPER_PASS")
        self.assertEqual(row["reason_code"], "OK_SAME_TIER_SWAP")
        self.assertEqual(row["requested_player"], asked)
        self.assertEqual(row["placed_player"], alt)
        self.assertNotEqual(row["placed_player"], row["requested_player"])

    def test_capped_no_alternative_rejects_and_uncapped_kept(self):
        ladder, asked = audit.ladder_without_alt("NFL")
        ticket = kalshi(
            "NFL",
            [
                audit.make_leg(
                    "NFL",
                    0,
                    side="YES",
                    tag="*PROT",
                    player=asked,
                    tier="T4",
                )
            ],
        )
        ticket["ladder"] = ladder
        row = audit.evaluate("noalt", ticket, "no alt")
        self.assertEqual(row["outcome"], "PAPER_REJECT")
        self.assertEqual(row["reason_code"], "REJECT_NO_SAME_TIER_ALTERNATIVE")
        self.assertEqual(row["placed_player"], "")

        ladder2, asked2, _ = audit.ladder_with_alt("NHL")
        ladder2[0]["exposure_used"] = 5
        t2 = kalshi(
            "NHL",
            [
                audit.make_leg(
                    "NHL",
                    0,
                    side="YES",
                    tag="*PROT",
                    player=asked2,
                    tier="T4",
                )
            ],
        )
        t2["ladder"] = ladder2
        row2 = audit.evaluate("keep", t2, "uncapped keep")
        self.assertEqual(row2["outcome"], "PAPER_PASS")
        self.assertEqual(row2["placed_player"], asked2)


class StudyAndCsvTests(unittest.TestCase):
    def test_case_counts_overall_and_by_sport(self):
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

    def test_all_paper_only_and_no_live_placement_path(self):
        self.assertTrue(audit.PAPER_ONLY)
        self.assertFalse(audit.LIVE_PLACEMENT_PATH_EXISTS)
        rows = audit.run_cases()
        self.assertTrue(
            all(
                r["outcome"] in ("PAPER_PASS", "PAPER_REJECT")
                and r["live_placement"] is False
                for r in rows
            )
        )
        summary = audit.summarize(rows)
        self.assertTrue(summary["all_paper_only"])
        self.assertFalse(summary["live_placement_path_exists"])

    def test_deterministic_and_csv_matches_generated(self):
        first = audit.run_cases()
        second = audit.run_cases()
        self.assertEqual(first, second)
        path = Path(__file__).resolve().with_name("eligibility_cases.csv")
        self.assertTrue(path.exists(), "eligibility_cases.csv should be generated by audit_lane69.py")
        with path.open("r", encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            self.assertEqual(reader.fieldnames, audit.CSV_COLUMNS)
            rows = list(reader)
        self.assertEqual(len(rows), len(first))
        self.assertEqual([r["case_id"] for r in rows], [r["case_id"] for r in first])
        for csv_row, generated in zip(rows, first):
            self.assertEqual(csv_row["sport"], generated["sport"])
            self.assertEqual(csv_row["case_scope"], generated["case_scope"])
            self.assertEqual(csv_row["outcome"], generated["outcome"])
            self.assertEqual(csv_row["reason_code"], generated["reason_code"])
            self.assertEqual(csv_row["live_placement"], str(generated["live_placement"]))
            self.assertEqual(csv_row["synthetic"], str(generated["synthetic"]))


if __name__ == "__main__":
    unittest.main()
