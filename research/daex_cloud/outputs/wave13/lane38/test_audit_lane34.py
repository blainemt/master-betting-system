#!/usr/bin/env python3
"""Deterministic unit tests for the Lane 38 independent audit of Lane 34."""

from __future__ import annotations

import copy
import json
import sys
import unittest
from datetime import timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import audit_lane34 as eng  # noqa: E402


def _load_results() -> dict:
    return json.loads((HERE / "audit_results.json").read_text(encoding="utf-8"))


def _probe_by_id(results: dict) -> dict[str, dict]:
    return {row["probe_id"]: row for row in results["probe_audit"]["probes"]}


class TestProfilesAndIndependentGates(unittest.TestCase):
    def test_audit_results_in_sync_and_all_reproduced(self):
        text = (HERE / "audit_results.json").read_text(encoding="utf-8")
        loaded = json.loads(text)
        self.assertEqual(loaded, eng.build_audit_results())
        self.assertNotIn("NaN", text)
        self.assertNotIn("Infinity", text)
        self.assertEqual(loaded["schema_version"], eng.AUDIT_SCHEMA_VERSION)
        self.assertEqual(loaded["overall_status"], "ALL_REPRODUCED")
        self.assertTrue(loaded["synthetic_only"])
        self.assertFalse(loaded["real_oos_edge_claimed"])
        self.assertEqual(loaded["audited_lane34_dir"], "outputs/lane34")
        self.assertEqual(loaded["audited_ruleset_version"], eng.AUDITED_RULESET_VERSION)

    def test_profiles_and_constants_match_lane34(self):
        results = _load_results()
        profile_audit = results["profile_audit"]
        self.assertTrue(profile_audit["all_match"])
        self.assertTrue(all(profile_audit["checks"].values()))
        self.assertEqual(results["expected_profiles"], eng.EXPECTED_PROFILES)
        self.assertEqual(profile_audit["reported_sport_profiles"], eng.EXPECTED_PROFILES)
        self.assertEqual(profile_audit["lane34_code_sport_profiles"], eng.EXPECTED_PROFILES)
        self.assertTrue(results["summary"]["profiles_and_constants_match"])

        constants = profile_audit["lane34_constants"]
        self.assertEqual(constants["CORE_6_SPORTS"], list(eng.CORE_6_SPORTS))
        self.assertEqual(constants["HOLDOUT_START_UTC"], "2026-12-28T00:00:00Z")
        self.assertEqual(constants["MAX_STAKE_TO_DEPTH_FRACTION"], 0.25)
        self.assertEqual(constants["PROT_SUFFIX"], "*PROT")
        self.assertEqual(constants["MARKET_TYPES"], ["player_prop", "team_market", "game_market"])
        self.assertEqual(constants["SIDES"], ["YES", "NO"])

        expected_rows = {
            "NBA": (2.0, 500.0, 5000.0, 2000.0, 90.0, 2),
            "NFL": (3.0, 400.0, 4000.0, 1500.0, 120.0, 2),
            "NHL": (4.0, 300.0, 2500.0, 1000.0, 150.0, 2),
            "NCAAB": (4.0, 250.0, 2000.0, 800.0, 180.0, 1),
            "NCAAF": (5.0, 200.0, 1500.0, 600.0, 180.0, 1),
            "MLB": (3.0, 350.0, 3000.0, 1200.0, 120.0, 2),
        }
        for sport, values in expected_rows.items():
            p = eng.EXPECTED_PROFILES[sport]
            self.assertEqual(
                (
                    p["max_spread_cents"],
                    p["min_top_depth_usd"],
                    p["min_volume_24h_usd"],
                    p["min_open_interest_usd"],
                    p["max_quote_age_seconds"],
                    p["max_legs_per_event"],
                ),
                values,
                sport,
            )

    def test_audit_is_read_only_for_lane34_and_creates_no_pycache(self):
        lane34 = HERE.parent / "lane34"
        files = (
            "combo_eligibility.py",
            "test_combo_eligibility.py",
            "eligibility_examples.json",
            "REPORT.md",
        )
        before = {name: eng._sha256_file(lane34 / name) for name in files}
        results = _load_results()
        after_build = eng.build_audit_results()
        after = {name: eng._sha256_file(lane34 / name) for name in files}
        self.assertEqual(before, after)
        self.assertEqual(before, after_build["audited_files_sha256"].keys() and {
            name: after_build["audited_files_sha256"][name]["sha256"] for name in files
        })
        self.assertEqual(
            {name: results["audited_files_sha256"][name]["sha256"] for name in files},
            after,
        )
        self.assertFalse((lane34 / "__pycache__").exists())
        self.assertEqual(list(lane34.glob("*.pyc")), [])

    def test_independent_core6_and_non_core_scope(self):
        for sport in eng.CORE_6_SPORTS:
            leg = eng.make_probe_leg(f"base-{sport}", sport)
            res = eng.independent_evaluate_leg(leg)
            self.assertTrue(res["eligible"], sport)
            self.assertEqual(res["decision"], eng.DECISION_ELIGIBLE, sport)
            self.assertEqual(res["reason_codes"], [], sport)
        for sport in ("Soccer", "Tennis", "UFC", "Boxing"):
            leg = eng.make_probe_leg(
                f"bad-{sport}", sport, {"product_code": "KX-NONCORE-YES*PROT"}
            )
            res = eng.independent_evaluate_leg(leg)
            self.assertFalse(res["eligible"])
            self.assertEqual(res["reason_codes"], [eng.REJECT_NON_CORE_SPORT])

    def test_independent_timestamp_gates(self):
        base = eng.make_probe_leg("ts-base", "NBA")
        self.assertTrue(eng.independent_evaluate_leg(base)["eligible"])

        cutoff = copy.deepcopy(base)
        cutoff["as_of_ts"] = "2026-12-28T00:00:00Z"
        cutoff["quote_ts"] = "2026-12-28T00:00:00Z"
        cutoff["event_start_ts"] = "2026-12-28T01:00:00Z"
        self.assertEqual(
            eng.independent_evaluate_leg(cutoff)["reason_codes"],
            [eng.REJECT_HOLDOUT_TIMESTAMP],
        )

        late_ok = copy.deepcopy(base)
        late_ok["as_of_ts"] = "2026-12-26T23:59:59Z"
        late_ok["quote_ts"] = "2026-12-26T23:59:29Z"
        late_ok["event_start_ts"] = "2026-12-26T23:59:59.500000Z"
        self.assertTrue(eng.independent_evaluate_leg(late_ok)["eligible"])

        event_holdout = copy.deepcopy(base)
        event_holdout["event_start_ts"] = "2026-12-28T01:00:00Z"
        self.assertEqual(
            eng.independent_evaluate_leg(event_holdout)["reason_codes"],
            [eng.REJECT_EVENT_HOLDOUT],
        )

        started = copy.deepcopy(base)
        started["event_start_ts"] = eng._iso(eng.SYNTHETIC_BASE_AS_OF)
        self.assertEqual(
            eng.independent_evaluate_leg(started)["reason_codes"],
            [eng.REJECT_EVENT_ALREADY_STARTED],
        )

        future_quote = copy.deepcopy(base)
        future_quote["quote_ts"] = eng._iso(
            eng.SYNTHETIC_BASE_AS_OF + timedelta(seconds=1)
        )
        self.assertEqual(
            eng.independent_evaluate_leg(future_quote)["reason_codes"],
            [eng.REJECT_QUOTE_AFTER_AS_OF],
        )

        for value in ("not-a-timestamp", "2026-12-26T17:00:00", "", None):
            bad = copy.deepcopy(base)
            bad["as_of_ts"] = value
            self.assertEqual(
                eng.independent_evaluate_leg(bad)["reason_codes"],
                [eng.REJECT_INVALID_TIMESTAMP],
                value,
            )

    def test_independent_prot_and_protected_picks_gates(self):
        base = eng.make_probe_leg("prot-base", "NBA")
        missing = copy.deepcopy(base)
        missing["product_code"] = "KXNBA-PROBE-YES"
        self.assertEqual(
            eng.independent_evaluate_leg(missing)["reason_codes"],
            [eng.REJECT_MISSING_PROT_SUFFIX],
        )

        valid = copy.deepcopy(base)
        valid["product_code"] = "KXNBA-PROBE-YES*PROT"
        self.assertTrue(eng.independent_evaluate_leg(valid)["eligible"])

        no_side = copy.deepcopy(base)
        no_side["side"] = "NO"
        no_side["product_code"] = "KXNBA-PROBE-NO"
        self.assertTrue(eng.independent_evaluate_leg(no_side)["eligible"])

        no_side_blank = copy.deepcopy(base)
        no_side_blank["side"] = "NO"
        no_side_blank["product_code"] = None
        self.assertTrue(eng.independent_evaluate_leg(no_side_blank)["eligible"])

        game = copy.deepcopy(base)
        game.update(
            {
                "market_type": "game_market",
                "market_family": "moneyline",
                "subject_id": "GAME",
                "line": None,
                "product_code": "KXNBA-GAME-YES",
            }
        )
        self.assertTrue(eng.independent_evaluate_leg(game)["eligible"])

        disabled = copy.deepcopy(base)
        disabled["protected_picks_enabled"] = False
        self.assertEqual(
            eng.independent_evaluate_leg(disabled)["reason_codes"],
            [eng.REJECT_PROTECTED_PICKS_DISABLED],
        )

    def test_independent_dollar_stake_and_25pct_depth_cap(self):
        base = eng.make_probe_leg("stake-base", "NBA")
        for currency in ("units", "shares", "USDT", "usd"):
            bad = copy.deepcopy(base)
            bad["stake"] = {"amount": 25.0, "currency": currency}
            self.assertEqual(
                eng.independent_evaluate_leg(bad)["reason_codes"],
                [eng.REJECT_NOT_DOLLAR_STAKE],
                currency,
            )
        for amount in (0, -5.0, "25", None, float("nan")):
            bad = copy.deepcopy(base)
            bad["stake"] = {"amount": amount, "currency": "USD"}
            self.assertEqual(
                eng.independent_evaluate_leg(bad)["reason_codes"],
                [eng.REJECT_INVALID_STAKE_AMOUNT],
                amount,
            )
        for sport in eng.CORE_6_SPORTS:
            profile = eng.EXPECTED_PROFILES[sport]
            depth = float(profile["min_top_depth_usd"])
            cap = 0.25 * depth
            at_cap = eng.make_probe_leg(
                f"cap-ok-{sport}",
                sport,
                {"top_depth_usd": depth, "stake": {"amount": cap, "currency": "USD"}},
            )
            self.assertTrue(eng.independent_evaluate_leg(at_cap)["eligible"], sport)
            over_cap = eng.make_probe_leg(
                f"cap-over-{sport}",
                sport,
                {
                    "top_depth_usd": depth,
                    "stake": {"amount": round(cap + 0.01, 2), "currency": "USD"},
                },
            )
            self.assertEqual(
                eng.independent_evaluate_leg(over_cap)["reason_codes"],
                [eng.REJECT_STAKE_EXCEEDS_DEPTH],
                sport,
            )

    def test_independent_per_sport_boundary_thresholds(self):
        for sport in eng.CORE_6_SPORTS:
            profile = eng.EXPECTED_PROFILES[sport]
            max_spread = int(profile["max_spread_cents"])
            max_age = int(profile["max_quote_age_seconds"])
            min_depth = float(profile["min_top_depth_usd"])
            min_volume = float(profile["min_volume_24h_usd"])
            min_oi = float(profile["min_open_interest_usd"])

            cases = [
                ({"bid_cents": 49, "ask_cents": 49 + max_spread}, True, []),
                (
                    {"bid_cents": 49, "ask_cents": 50 + max_spread},
                    False,
                    [eng.REJECT_SPREAD_TOO_WIDE],
                ),
                ({"top_depth_usd": min_depth}, True, []),
                (
                    {"top_depth_usd": round(min_depth - 0.01, 2)},
                    False,
                    [eng.REJECT_THIN_TOP_OF_BOOK],
                ),
                ({"volume_24h_usd": min_volume}, True, []),
                (
                    {"volume_24h_usd": round(min_volume - 0.01, 2)},
                    False,
                    [eng.REJECT_LOW_VOLUME],
                ),
                ({"open_interest_usd": min_oi}, True, []),
                (
                    {"open_interest_usd": round(min_oi - 0.01, 2)},
                    False,
                    [eng.REJECT_LOW_OPEN_INTEREST],
                ),
                (
                    {
                        "quote_ts": eng._iso(
                            eng.SYNTHETIC_BASE_AS_OF - timedelta(seconds=max_age)
                        )
                    },
                    True,
                    [],
                ),
                (
                    {
                        "quote_ts": eng._iso(
                            eng.SYNTHETIC_BASE_AS_OF - timedelta(seconds=max_age + 1)
                        )
                    },
                    False,
                    [eng.REJECT_STALE_QUOTE],
                ),
            ]
            for index, (overrides, expected_eligible, expected_reasons) in enumerate(cases):
                leg = eng.make_probe_leg(
                    f"bnd-{sport}-{index}", sport, overrides
                )
                res = eng.independent_evaluate_leg(leg)
                self.assertEqual(res["eligible"], expected_eligible, (sport, index))
                self.assertEqual(res["reason_codes"], expected_reasons, (sport, index))

    def test_independent_combo_duplicate_conflict_overlap_and_caps(self):
        leg = eng.make_probe_leg("combo-base", "NBA")
        dup = copy.deepcopy(leg)
        dup["leg_id"] = "combo-base-copy"
        self.assertEqual(
            eng.independent_check_combo([leg, dup])["reason_codes"],
            [eng.REJECT_DUPLICATE_LEG],
        )

        conflict_yes = copy.deepcopy(leg)
        conflict_yes["leg_id"] = "conf-y"
        conflict_no = copy.deepcopy(leg)
        conflict_no["leg_id"] = "conf-n"
        conflict_no["side"] = "NO"
        conflict_no["product_code"] = "KXNBA-CONF-NO"
        self.assertEqual(
            eng.independent_check_combo([conflict_yes, conflict_no])["reason_codes"],
            [eng.REJECT_CONFLICTING_LEG],
        )

        ovl_1 = copy.deepcopy(leg)
        ovl_1["leg_id"] = "ovl-1"
        ovl_1["subject_id"] = "NBA-OVL"
        ovl_1["line"] = 25.5
        ovl_2 = copy.deepcopy(leg)
        ovl_2["leg_id"] = "ovl-2"
        ovl_2["subject_id"] = "NBA-OVL"
        ovl_2["line"] = 30.5
        ovl_2["market_key"] = "KXNBA-OVL-30"
        self.assertEqual(
            eng.independent_check_combo([ovl_1, ovl_2])["reason_codes"],
            [eng.REJECT_OVERLAPPING_MARKET],
        )

        nba_three = [
            eng.make_probe_leg(
                f"cap-{i}",
                "NBA",
                {"subject_id": f"NBA-S-{i}", "market_key": f"KXNBA-CAP-{i}"},
            )
            for i in range(1, 4)
        ]
        self.assertEqual(
            eng.independent_check_combo(nba_three)["reason_codes"],
            [eng.REJECT_MAX_LEGS_PER_EVENT],
        )
        ncaab_two = [
            eng.make_probe_leg(
                f"col-{i}",
                "NCAAB",
                {"subject_id": f"NCAAB-S-{i}", "market_key": f"KXNCAAB-CAP-{i}"},
            )
            for i in range(1, 3)
        ]
        self.assertEqual(
            eng.independent_check_combo(ncaab_two)["reason_codes"],
            [eng.REJECT_MAX_LEGS_PER_EVENT],
        )
        self.assertEqual(
            eng.independent_check_combo([])["reason_codes"], [eng.REJECT_EMPTY_COMBO]
        )


class TestExampleRecomputation(unittest.TestCase):
    def test_all_leg_examples_recomputed(self):
        results = _load_results()
        audit = results["leg_examples_audit"]
        self.assertEqual(audit["total_leg_examples"], 51)
        self.assertEqual(audit["reproduced_leg_examples"], 51)
        self.assertEqual(audit["disputed_leg_examples"], 0)
        self.assertEqual(audit["disputed_leg_example_ids"], [])
        self.assertEqual(
            audit["group_stats"],
            {
                "global_gate": {"total": 21, "reproduced": 21, "disputed": 0},
                "per_sport_boundary": {"total": 24, "reproduced": 24, "disputed": 0},
                "per_sport_eligible": {"total": 6, "reproduced": 6, "disputed": 0},
            },
        )
        self.assertTrue(all(row["reproduced"] for row in audit["leg_example_details"]))
        self.assertTrue(
            all(row["comparison"]["code_matches_recorded"] for row in audit["leg_example_details"])
        )

    def test_boundary_examples_recomputation_per_sport(self):
        results = _load_results()
        boundary = results["leg_examples_audit"]["boundary_recomputation"]
        self.assertEqual(set(boundary), set(eng.CORE_6_SPORTS))
        for sport in eng.CORE_6_SPORTS:
            profile = eng.EXPECTED_PROFILES[sport]
            bucket = boundary[sport]
            self.assertTrue(bucket["all_reproduced"], sport)
            self.assertEqual(len(bucket["examples"]), 4, sport)
            by_id = {row["example_id"]: row for row in bucket["examples"]}
            prefix = sport.lower()
            spread_pass = by_id[f"{prefix}_spread_at_limit_pass"]
            spread_fail = by_id[f"{prefix}_spread_over_limit_fail"]
            age_pass = by_id[f"{prefix}_quote_age_at_limit_pass"]
            age_fail = by_id[f"{prefix}_quote_age_over_limit_fail"]

            self.assertEqual(spread_pass["expected_decision"], eng.DECISION_ELIGIBLE)
            self.assertEqual(spread_pass["expected_reasons"], [])
            self.assertAlmostEqual(
                spread_pass["spread_cents"], float(profile["max_spread_cents"]), places=6
            )
            self.assertEqual(spread_fail["expected_decision"], eng.DECISION_INELIGIBLE)
            self.assertEqual(spread_fail["expected_reasons"], [eng.REJECT_SPREAD_TOO_WIDE])
            self.assertAlmostEqual(
                spread_fail["spread_cents"], float(profile["max_spread_cents"]) + 1.0, places=6
            )

            self.assertEqual(age_pass["expected_decision"], eng.DECISION_ELIGIBLE)
            self.assertEqual(age_pass["expected_reasons"], [])
            self.assertAlmostEqual(
                age_pass["quote_age_seconds"], float(profile["max_quote_age_seconds"]), places=3
            )
            self.assertEqual(age_fail["expected_decision"], eng.DECISION_INELIGIBLE)
            self.assertEqual(age_fail["expected_reasons"], [eng.REJECT_STALE_QUOTE])
            self.assertAlmostEqual(
                age_fail["quote_age_seconds"],
                float(profile["max_quote_age_seconds"]) + 1.0,
                places=3,
            )

    def test_global_gate_examples_recomputed(self):
        results = _load_results()
        global_audit = results["leg_examples_audit"]["global_gate_audit"]
        self.assertEqual(global_audit["total"], 21)
        self.assertEqual(global_audit["allowed"], 2)
        self.assertEqual(global_audit["rejected"], 19)
        self.assertTrue(global_audit["all_reproduced"])
        by_id = {row["example_id"]: row for row in global_audit["examples"]}
        self.assertEqual(
            set(by_id),
            {
                "non_core_sport_soccer",
                "holdout_as_of_cutoff",
                "event_start_in_holdout",
                "missing_prot_suffix",
                "protected_picks_disabled",
                "quote_stale_nba_91s",
                "quote_after_as_of",
                "event_already_started",
                "units_stake",
                "zero_stake",
                "wide_spread_nba_3c",
                "thin_top_of_book_nba",
                "low_volume_nba",
                "low_open_interest_nba",
                "stake_exceeds_depth_nba",
                "invalid_quote_crossed",
                "invalid_timestamp",
                "no_side_player_prop_without_prot_allowed",
                "game_market_yes_without_prot_allowed",
                "invalid_market_type",
                "invalid_side",
            },
        )
        for example_id in (
            "no_side_player_prop_without_prot_allowed",
            "game_market_yes_without_prot_allowed",
        ):
            self.assertEqual(by_id[example_id]["recorded_decision"], eng.DECISION_ELIGIBLE)
            self.assertEqual(by_id[example_id]["expected_reasons"], [])
        self.assertEqual(
            by_id["holdout_as_of_cutoff"]["recorded_reasons"], [eng.REJECT_HOLDOUT_TIMESTAMP]
        )
        self.assertEqual(
            by_id["event_start_in_holdout"]["recorded_reasons"], [eng.REJECT_EVENT_HOLDOUT]
        )
        self.assertEqual(
            by_id["missing_prot_suffix"]["recorded_reasons"],
            [eng.REJECT_MISSING_PROT_SUFFIX],
        )
        self.assertEqual(
            by_id["protected_picks_disabled"]["recorded_reasons"],
            [eng.REJECT_PROTECTED_PICKS_DISABLED],
        )
        self.assertEqual(
            by_id["units_stake"]["recorded_reasons"], [eng.REJECT_NOT_DOLLAR_STAKE]
        )
        self.assertEqual(
            by_id["stake_exceeds_depth_nba"]["recorded_reasons"],
            [eng.REJECT_STAKE_EXCEEDS_DEPTH],
        )
        self.assertTrue(all(row["reproduced"] for row in global_audit["examples"]))

    def test_combo_examples_recomputed(self):
        results = _load_results()
        combo = results["leg_examples_audit"]["combo_examples_audit"]
        self.assertEqual(combo["total"], 9)
        self.assertEqual(combo["reproduced"], 9)
        self.assertEqual(combo["disputed"], 0)
        self.assertEqual(combo["disputed_ids"], [])
        self.assertEqual(combo["eligible_combos"], 2)
        self.assertEqual(combo["ineligible_combos"], 7)
        self.assertEqual(
            combo["reason_counts"],
            {
                "REJECT_CONFLICTING_LEG": 2,
                "REJECT_DUPLICATE_LEG": 1,
                "REJECT_LEG_INELIGIBLE": 1,
                "REJECT_MAX_LEGS_PER_EVENT": 2,
                "REJECT_OVERLAPPING_MARKET": 1,
            },
        )
        by_id = {row["example_id"]: row for row in combo["examples"]}
        self.assertEqual(
            by_id["valid_nba_two_leg_same_event"]["recorded_decision"],
            eng.DECISION_ELIGIBLE,
        )
        self.assertEqual(by_id["valid_nba_two_leg_same_event"]["total_stake_usd"], 50.0)
        self.assertEqual(
            by_id["valid_mixed_core6_six_leg"]["recorded_decision"],
            eng.DECISION_ELIGIBLE,
        )
        self.assertEqual(by_id["valid_mixed_core6_six_leg"]["total_stake_usd"], 150.0)
        self.assertEqual(
            by_id["invalid_duplicate_same_market_side_line"]["recorded_reasons"],
            [eng.REJECT_DUPLICATE_LEG],
        )
        self.assertEqual(
            by_id["invalid_conflicting_opposite_sides"]["recorded_reasons"],
            [eng.REJECT_CONFLICTING_LEG],
        )
        self.assertEqual(
            by_id["invalid_overlapping_same_side_lines"]["recorded_reasons"],
            [eng.REJECT_OVERLAPPING_MARKET],
        )
        self.assertEqual(
            by_id["invalid_moneyline_conflict"]["recorded_reasons"],
            [eng.REJECT_CONFLICTING_LEG],
        )
        self.assertEqual(
            by_id["invalid_nba_three_legs_same_event"]["recorded_reasons"],
            [eng.REJECT_MAX_LEGS_PER_EVENT],
        )
        self.assertEqual(
            by_id["invalid_ncaab_two_legs_same_event"]["recorded_reasons"],
            [eng.REJECT_MAX_LEGS_PER_EVENT],
        )
        self.assertEqual(
            by_id["invalid_combo_with_ineligible_leg"]["recorded_reasons"],
            [eng.REJECT_LEG_INELIGIBLE],
        )
        self.assertTrue(all(row["reproduced"] for row in combo["examples"]))

    def test_date_compliance_synthetic_dates(self):
        results = _load_results()
        dates = results["leg_examples_audit"]["date_compliance"]
        self.assertEqual(dates["synthetic_date_limit"], "2026-12-26")
        self.assertEqual(dates["observed_example_dates"], ["2026-12-26", "2026-12-28"])
        self.assertEqual(dates["positive_eligible_example_dates"], ["2026-12-26"])
        self.assertTrue(dates["positive_examples_only_on_synthetic_date_limit"])
        self.assertTrue(dates["cutoff_2026_12_28_only_in_negative_examples"])
        self.assertEqual(
            dates["cutoff_date_example_ids"],
            ["event_start_in_holdout", "holdout_as_of_cutoff"],
        )
        self.assertEqual(dates["invalid_timestamp_example_ids"], ["invalid_timestamp"])
        self.assertEqual(dates["disallowed_gap_dates"], [])


class TestProbeBattery(unittest.TestCase):
    def test_probe_battery_all_reproduced_and_coverage(self):
        results = _load_results()
        probe = results["probe_audit"]
        self.assertEqual(probe["disputed"], 0)
        self.assertEqual(probe["disputed_ids"], [])
        self.assertEqual(probe["total"], probe["reproduced"])
        categories = probe["category_summary"]
        expected_counts = {
            "baseline": 6,
            "spread": 12,
            "depth": 12,
            "volume": 12,
            "open_interest": 12,
            "quote_age": 12,
            "stake_depth": 12,
            "legs_per_event": 12,
            "cross_profile": 6,
            "sport_scope": 3,
            "timestamp": 7,
            "prot": 4,
            "protected_picks": 1,
            "dollar_stake": 5,
            "quote_validity": 3,
            "combo_integrity": 7,
        }
        self.assertEqual(set(categories), set(expected_counts))
        self.assertEqual(sum(expected_counts.values()), probe["total"])
        for category, count in expected_counts.items():
            bucket = categories[category]
            self.assertEqual(bucket["total"], count, category)
            self.assertEqual(bucket["reproduced"], count, category)
            self.assertEqual(bucket["disputed_ids"], [], category)
            self.assertTrue(bucket["all_reproduced"], category)

    def test_cross_profile_same_metrics_reproduction(self):
        results = _load_results()
        rows = {row["sport"]: row for row in results["probe_audit"]["cross_profile_reproduction"]}
        self.assertEqual(set(rows), set(eng.CORE_6_SPORTS))
        self.assertTrue(all(row["reproduced"] for row in rows.values()))
        self.assertEqual(rows["NBA"]["expected_decision"], eng.DECISION_INELIGIBLE)
        self.assertEqual(
            set(rows["NBA"]["expected_reasons"]),
            {
                eng.REJECT_STALE_QUOTE,
                eng.REJECT_SPREAD_TOO_WIDE,
                eng.REJECT_THIN_TOP_OF_BOOK,
                eng.REJECT_LOW_VOLUME,
                eng.REJECT_LOW_OPEN_INTEREST,
            },
        )
        for sport in ("NFL", "MLB"):
            self.assertEqual(rows[sport]["expected_decision"], eng.DECISION_INELIGIBLE, sport)
            self.assertEqual(
                set(rows[sport]["expected_reasons"]),
                {
                    eng.REJECT_THIN_TOP_OF_BOOK,
                    eng.REJECT_LOW_VOLUME,
                    eng.REJECT_LOW_OPEN_INTEREST,
                },
                sport,
            )
        for sport in ("NHL", "NCAAB", "NCAAF"):
            self.assertEqual(rows[sport]["expected_decision"], eng.DECISION_ELIGIBLE, sport)
            self.assertEqual(rows[sport]["expected_reasons"], [], sport)

    def test_legs_per_event_probe_boundaries(self):
        results = _load_results()
        probes = [
            p
            for p in results["probe_audit"]["probes"]
            if p["category"] == "legs_per_event"
        ]
        self.assertEqual(len(probes), 12)
        self.assertTrue(all(p["reproduced"] for p in probes))
        by_id = {p["probe_id"]: p for p in probes}
        for sport in eng.CORE_6_SPORTS:
            cap = int(eng.EXPECTED_PROFILES[sport]["max_legs_per_event"])
            prefix = sport.lower()
            at_limit = by_id[f"{prefix}_legs_per_event_at_limit_{cap}"]
            over_limit = by_id[f"{prefix}_legs_per_event_over_limit_{cap + 1}"]
            self.assertEqual(at_limit["expected_decision"], eng.DECISION_ELIGIBLE, sport)
            self.assertEqual(at_limit["expected_reasons"], [], sport)
            self.assertEqual(at_limit["leg_count"], cap, sport)
            self.assertEqual(over_limit["expected_decision"], eng.DECISION_INELIGIBLE, sport)
            self.assertEqual(
                over_limit["expected_reasons"],
                [eng.REJECT_MAX_LEGS_PER_EVENT],
                sport,
            )
            self.assertEqual(over_limit["leg_count"], cap + 1, sport)

    def test_stake_depth_and_per_sport_threshold_probes(self):
        results = _load_results()
        by_id = _probe_by_id(results)
        for sport in eng.CORE_6_SPORTS:
            prefix = sport.lower()
            for category, pass_suffix in (
                ("spread", "spread_at_limit"),
                ("depth", "depth_at_min"),
                ("volume", "volume_at_min"),
                ("open_interest", "oi_at_min"),
                ("quote_age", "quote_age_at_limit"),
                ("stake_depth", "stake_at_25pct_depth"),
            ):
                pass_id = f"{prefix}_{pass_suffix}"
                self.assertIn(pass_id, by_id)
                self.assertEqual(by_id[pass_id]["expected_decision"], eng.DECISION_ELIGIBLE, pass_id)
                self.assertEqual(by_id[pass_id]["actual_decision"], eng.DECISION_ELIGIBLE, pass_id)
                self.assertTrue(by_id[pass_id]["reproduced"], pass_id)
            self.assertEqual(
                by_id[f"{prefix}_stake_over_25pct_depth"]["expected_reasons"],
                [eng.REJECT_STAKE_EXCEEDS_DEPTH],
            )
            self.assertEqual(
                by_id[f"{prefix}_depth_below_min"]["expected_reasons"],
                [eng.REJECT_THIN_TOP_OF_BOOK],
            )
            self.assertEqual(
                by_id[f"{prefix}_volume_below_min"]["expected_reasons"],
                [eng.REJECT_LOW_VOLUME],
            )
            self.assertEqual(
                by_id[f"{prefix}_oi_below_min"]["expected_reasons"],
                [eng.REJECT_LOW_OPEN_INTEREST],
            )

    def test_all_probe_reasons_match_sets(self):
        results = _load_results()
        for probe in results["probe_audit"]["probes"]:
            self.assertTrue(probe["reproduced"], probe["probe_id"])
            self.assertEqual(
                set(probe["expected_reasons"]),
                set(probe["actual_reasons"]),
                probe["probe_id"],
            )
            self.assertEqual(
                probe["expected_decision"], probe["actual_decision"], probe["probe_id"]
            )


class TestClassificationAndDeliverables(unittest.TestCase):
    def test_reproduced_vs_hypothesized_classification(self):
        results = _load_results()
        self.assertEqual(results["overall_status"], "ALL_REPRODUCED")
        self.assertEqual(results["summary"]["disputed_gates"], [])
        classification = results["reproduced_vs_hypothesized"]
        self.assertEqual(classification["disputed_gates"], [])
        expected_categories = [
            "baseline",
            "spread",
            "depth",
            "volume",
            "open_interest",
            "quote_age",
            "stake_depth",
            "legs_per_event",
            "cross_profile",
            "sport_scope",
            "timestamp",
            "prot",
            "protected_picks",
            "dollar_stake",
            "quote_validity",
            "combo_integrity",
        ]
        self.assertEqual(classification["reproduced_gate_categories"], expected_categories)
        hyp = classification["hypothesized_thresholds"]
        self.assertEqual(
            hyp["status"],
            "HYPOTHESIZED_SYNTHETIC_THRESHOLDS_NOT_EMPIRICALLY_VALIDATED",
        )
        self.assertEqual(hyp["per_sport"], eng.EXPECTED_PROFILES)
        self.assertEqual(hyp["global"]["max_stake_to_depth_fraction"], 0.25)
        self.assertEqual(hyp["global"]["holdout_start_utc"], "2026-12-28T00:00:00Z")
        self.assertEqual(hyp["global"]["prot_suffix"], "*PROT")
        self.assertEqual(hyp["global"]["dollar_currency"], "USD")
        self.assertIn("synthetic", hyp["note"].lower())
        self.assertIn("not validate", hyp["note"].lower())

    def test_lane34_hashes_pinned_in_results(self):
        results = _load_results()
        lane34 = HERE.parent / "lane34"
        pinned = results["audited_files_sha256"]
        self.assertEqual(
            set(pinned),
            {
                "combo_eligibility.py",
                "test_combo_eligibility.py",
                "eligibility_examples.json",
                "REPORT.md",
            },
        )
        for name, record in pinned.items():
            self.assertEqual(record["sha256"], eng._sha256_file(lane34 / name), name)
            self.assertEqual(record["bytes"], (lane34 / name).stat().st_size, name)
            self.assertGreater(record["bytes"], 0)

    def test_deliverables_are_lf_only(self):
        for name in (
            "audit_lane34.py",
            "test_audit_lane34.py",
            "audit_results.json",
            "REPORT.md",
        ):
            path = HERE / name
            self.assertTrue(path.exists(), name)
            data = path.read_bytes()
            self.assertNotIn(b"\r", data, name)
            self.assertGreater(len(data), 0, name)


if __name__ == "__main__":
    unittest.main(verbosity=2)
