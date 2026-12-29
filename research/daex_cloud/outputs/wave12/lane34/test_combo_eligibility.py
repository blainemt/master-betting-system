#!/usr/bin/env python3
"""Deterministic unit tests for Lane 34 Kalshi combo eligibility (CLA-588)."""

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

import combo_eligibility as eng  # noqa: E402


def make_leg(leg_id: str = "T-LEG-1", sport: str = "NBA", overrides=None):
    return eng._make_example_leg(leg_id, sport, overrides)


class TestGlobalAndSportGates(unittest.TestCase):
    def test_all_core6_sports_eligible_with_synthetic_defaults(self):
        self.assertEqual(
            tuple(eng.CORE_6_SPORTS), ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
        )
        for sport in eng.CORE_6_SPORTS:
            res = eng.evaluate_leg(make_leg(f"OK-{sport}", sport))
            self.assertEqual(res["decision"], eng.DECISION_ELIGIBLE, sport)
            self.assertTrue(res["eligible"], sport)
            self.assertEqual(res["reason_codes"], [], sport)
            self.assertEqual(res["sport"], sport)
            self.assertAlmostEqual(res["stake_usd"], 25.0, places=6)

    def test_non_core_sports_rejected(self):
        for sport in ("Soccer", "Tennis", "UFC", "Boxing", "MLS"):
            res = eng.evaluate_leg(make_leg(f"BAD-{sport}", sport))
            self.assertEqual(res["decision"], eng.DECISION_INELIGIBLE, sport)
            self.assertFalse(res["eligible"])
            self.assertEqual(res["reason_codes"], [eng.REJECT_NON_CORE_SPORT])

    def test_holdout_and_event_timestamp_boundaries(self):
        # Positive boundary stays on synthetic date 2026-12-26.
        ok = eng.evaluate_leg(make_leg("TS-OK", "NBA"))
        self.assertEqual(ok["decision"], eng.DECISION_ELIGIBLE)
        self.assertAlmostEqual(ok["raw_features"]["quote_age_seconds"], 30.0, places=3)

        at_cutoff = eng.evaluate_leg(
            make_leg(
                "TS-CUTOFF", "NBA",
                {
                    "as_of_ts": "2026-12-28T00:00:00Z",
                    "quote_ts": "2026-12-28T00:00:00Z",
                    "event_start_ts": "2026-12-28T01:00:00Z",
                },
            )
        )
        self.assertEqual(at_cutoff["reason_codes"], [eng.REJECT_HOLDOUT_TIMESTAMP])

        event_holdout = eng.evaluate_leg(
            make_leg("TS-EVHOLD", "NBA", {"event_start_ts": "2026-12-28T01:00:00Z"})
        )
        self.assertEqual(event_holdout["reason_codes"], [eng.REJECT_EVENT_HOLDOUT])

        started = eng.evaluate_leg(
            make_leg("TS-START", "NBA", {"event_start_ts": eng._iso(eng.SYNTHETIC_BASE_AS_OF)})
        )
        self.assertEqual(started["reason_codes"], [eng.REJECT_EVENT_ALREADY_STARTED])

        future_quote = eng.evaluate_leg(
            make_leg(
                "TS-FQ", "NBA",
                {"quote_ts": eng._iso(eng.SYNTHETIC_BASE_AS_OF + timedelta(seconds=1))},
            )
        )
        self.assertEqual(future_quote["reason_codes"], [eng.REJECT_QUOTE_AFTER_AS_OF])

        invalid = eng.evaluate_leg(
            make_leg("TS-INV", "NBA", {"as_of_ts": "not-a-timestamp"})
        )
        self.assertEqual(invalid["reason_codes"], [eng.REJECT_INVALID_TIMESTAMP])

        naive = eng.evaluate_leg(
            make_leg("TS-NAIVE", "NBA", {"as_of_ts": "2026-12-26T17:00:00"})
        )
        self.assertEqual(naive["reason_codes"], [eng.REJECT_INVALID_TIMESTAMP])

    def test_prot_suffix_and_protected_picks_rules(self):
        missing_prot = eng.evaluate_leg(
            make_leg("PROT-MISS", "NBA", {"product_code": "KXNBA-PROT-YES"})
        )
        self.assertEqual(missing_prot["reason_codes"], [eng.REJECT_MISSING_PROT_SUFFIX])

        suffixed = eng.evaluate_leg(
            make_leg("PROT-OK", "NBA", {"product_code": "KXNBA-PROT-YES*PROT"})
        )
        self.assertEqual(suffixed["decision"], eng.DECISION_ELIGIBLE)

        trailing_extra = eng.evaluate_leg(
            make_leg("PROT-EXTRA", "NBA", {"product_code": "KXNBA-PROT-YES*PROT-V2"})
        )
        self.assertEqual(trailing_extra["reason_codes"], [eng.REJECT_MISSING_PROT_SUFFIX])

        no_side_prop = eng.evaluate_leg(
            make_leg("PROT-NO", "NBA", {"side": "NO", "product_code": "KXNBA-PROT-NO"})
        )
        self.assertEqual(no_side_prop["decision"], eng.DECISION_ELIGIBLE)

        no_side_no_code = eng.evaluate_leg(
            make_leg("PROT-NO2", "NBA", {"side": "NO", "product_code": None})
        )
        self.assertEqual(no_side_no_code["decision"], eng.DECISION_ELIGIBLE)

        game_yes = eng.evaluate_leg(
            make_leg(
                "PROT-GAME", "NBA",
                {
                    "market_type": "game_market", "market_family": "moneyline",
                    "subject_id": "GAME", "line": None,
                    "product_code": "KXNBA-GAME-YES",
                },
            )
        )
        self.assertEqual(game_yes["decision"], eng.DECISION_ELIGIBLE)

        team_market = eng.evaluate_leg(
            make_leg(
                "PROT-TEAM", "NFL",
                {
                    "market_type": "team_market", "market_family": "team_total",
                    "subject_id": "NFL-TEAM-A", "product_code": "KXNFL-TEAM-YES",
                },
            )
        )
        self.assertEqual(team_market["decision"], eng.DECISION_ELIGIBLE)

        disabled = eng.evaluate_leg(
            make_leg("PROT-OFF", "NBA", {"protected_picks_enabled": False})
        )
        self.assertEqual(disabled["reason_codes"], [eng.REJECT_PROTECTED_PICKS_DISABLED])

        removed = make_leg("PROT-MISSING", "NBA")
        removed.pop("protected_picks_enabled")
        res_removed = eng.evaluate_leg(removed)
        self.assertEqual(res_removed["reason_codes"], [eng.REJECT_PROTECTED_PICKS_DISABLED])

    def test_dollar_only_stakes(self):
        for currency in ("units", "shares", "USDT", "usd", "USD "):
            res = eng.evaluate_leg(
                make_leg(f"STK-{currency.strip()}", "NBA", {"stake": {"amount": 25.0, "currency": currency}})
            )
            self.assertEqual(res["decision"], eng.DECISION_INELIGIBLE)
            self.assertEqual(res["reason_codes"], [eng.REJECT_NOT_DOLLAR_STAKE], currency)

        for amount in (0, -5.0, "25", None, float("nan"), float("inf")):
            res = eng.evaluate_leg(
                make_leg("STK-AMT", "NBA", {"stake": {"amount": amount, "currency": "USD"}})
            )
            self.assertEqual(res["decision"], eng.DECISION_INELIGIBLE, amount)
            self.assertEqual(res["reason_codes"], [eng.REJECT_INVALID_STAKE_AMOUNT], amount)

        non_mapping = eng.evaluate_leg(make_leg("STK-RAW", "NBA", {"stake": 25}))
        self.assertEqual(
            non_mapping["reason_codes"],
            [eng.REJECT_NOT_DOLLAR_STAKE, eng.REJECT_INVALID_STAKE_AMOUNT],
        )

        valid = eng.evaluate_leg(
            make_leg("STK-USD", "NBA", {"stake": {"amount": 12.5, "currency": "USD"}})
        )
        self.assertEqual(valid["decision"], eng.DECISION_ELIGIBLE)
        self.assertAlmostEqual(valid["stake_usd"], 12.5, places=6)

    def test_invalid_market_fields_and_input_types(self):
        res_type = eng.evaluate_leg(make_leg("MKT-TYPE", "NBA", {"market_type": "parlay"}))
        self.assertEqual(res_type["reason_codes"], [eng.REJECT_INVALID_MARKET_TYPE])

        res_side = eng.evaluate_leg(make_leg("MKT-SIDE", "NBA", {"side": "MAYBE"}))
        self.assertEqual(res_side["reason_codes"], [eng.REJECT_INVALID_SIDE])

        missing = make_leg("MKT-MISS", "NBA")
        missing.pop("leg_id")
        self.assertEqual(eng.evaluate_leg(missing)["reason_codes"], [eng.REJECT_MISSING_FIELD])

        bad_line = eng.evaluate_leg(make_leg("MKT-LINE", "NBA", {"line": "abc"}))
        self.assertEqual(bad_line["reason_codes"], [eng.REJECT_INVALID_FIELD])

        with self.assertRaises(TypeError):
            eng.evaluate_leg("not a leg")  # type: ignore[arg-type]


class TestPerSportProfiles(unittest.TestCase):
    def test_sport_profile_thresholds_are_distinct(self):
        self.assertEqual(set(eng.SPORT_PROFILES), set(eng.CORE_6_SPORTS))
        expected = {
            "NBA": (2.0, 500.0, 5000.0, 2000.0, 90.0, 2),
            "NFL": (3.0, 400.0, 4000.0, 1500.0, 120.0, 2),
            "NHL": (4.0, 300.0, 2500.0, 1000.0, 150.0, 2),
            "NCAAB": (4.0, 250.0, 2000.0, 800.0, 180.0, 1),
            "NCAAF": (5.0, 200.0, 1500.0, 600.0, 180.0, 1),
            "MLB": (3.0, 350.0, 3000.0, 1200.0, 120.0, 2),
        }
        for sport, values in expected.items():
            profile = eng.SPORT_PROFILES[sport]
            self.assertEqual(
                (
                    profile["max_spread_cents"],
                    profile["min_top_depth_usd"],
                    profile["min_volume_24h_usd"],
                    profile["min_open_interest_usd"],
                    profile["max_quote_age_seconds"],
                    profile["max_legs_per_event"],
                ),
                values,
                sport,
            )

    def test_same_metrics_differ_by_sport(self):
        metrics = {
            "bid_cents": 49,
            "ask_cents": 52,  # 3c spread
            "top_depth_usd": 300.0,
            "volume_24h_usd": 2500.0,
            "open_interest_usd": 1000.0,
            "quote_ts": eng._iso(eng.SYNTHETIC_BASE_AS_OF - timedelta(seconds=120)),
        }
        expected_reasons = {
            "NBA": {
                eng.REJECT_STALE_QUOTE,
                eng.REJECT_SPREAD_TOO_WIDE,
                eng.REJECT_THIN_TOP_OF_BOOK,
                eng.REJECT_LOW_VOLUME,
                eng.REJECT_LOW_OPEN_INTEREST,
            },
            "NFL": {
                eng.REJECT_THIN_TOP_OF_BOOK,
                eng.REJECT_LOW_VOLUME,
                eng.REJECT_LOW_OPEN_INTEREST,
            },
            "NHL": set(),
            "NCAAB": set(),
            "NCAAF": set(),
            "MLB": {
                eng.REJECT_THIN_TOP_OF_BOOK,
                eng.REJECT_LOW_VOLUME,
                eng.REJECT_LOW_OPEN_INTEREST,
            },
        }
        for sport, reasons in expected_reasons.items():
            res = eng.evaluate_leg(make_leg(f"DIFF-{sport}", sport, metrics))
            self.assertEqual(set(res["reason_codes"]), reasons, sport)
            self.assertEqual(res["eligible"], len(reasons) == 0, sport)

    def test_exact_per_sport_minimums_pass_and_below_minimums_fail(self):
        for sport in eng.CORE_6_SPORTS:
            profile = eng.SPORT_PROFILES[sport]
            max_spread = int(profile["max_spread_cents"])
            max_age = int(profile["max_quote_age_seconds"])
            exact = {
                "bid_cents": 49,
                "ask_cents": 49 + max_spread,
                "top_depth_usd": profile["min_top_depth_usd"],
                "volume_24h_usd": profile["min_volume_24h_usd"],
                "open_interest_usd": profile["min_open_interest_usd"],
                "quote_ts": eng._iso(
                    eng.SYNTHETIC_BASE_AS_OF - timedelta(seconds=max_age)
                ),
            }
            res_exact = eng.evaluate_leg(make_leg(f"MIN-{sport}", sport, exact))
            self.assertEqual(res_exact["decision"], eng.DECISION_ELIGIBLE, sport)

            below = dict(exact)
            below["top_depth_usd"] = profile["min_top_depth_usd"] - 1.0
            below["volume_24h_usd"] = profile["min_volume_24h_usd"] - 1.0
            below["open_interest_usd"] = profile["min_open_interest_usd"] - 1.0
            res_below = eng.evaluate_leg(make_leg(f"BELOW-{sport}", sport, below))
            self.assertEqual(
                set(res_below["reason_codes"]),
                {
                    eng.REJECT_THIN_TOP_OF_BOOK,
                    eng.REJECT_LOW_VOLUME,
                    eng.REJECT_LOW_OPEN_INTEREST,
                },
                sport,
            )

    def test_spread_and_staleness_boundaries_each_sport(self):
        for sport in eng.CORE_6_SPORTS:
            profile = eng.SPORT_PROFILES[sport]
            max_spread = int(profile["max_spread_cents"])
            max_age = int(profile["max_quote_age_seconds"])

            spread_pass = eng.evaluate_leg(
                make_leg(
                    f"SP-{sport}", sport,
                    {"bid_cents": 49, "ask_cents": 49 + max_spread},
                )
            )
            self.assertEqual(spread_pass["decision"], eng.DECISION_ELIGIBLE, sport)
            spread_fail = eng.evaluate_leg(
                make_leg(
                    f"SPF-{sport}", sport,
                    {"bid_cents": 49, "ask_cents": 50 + max_spread},
                )
            )
            self.assertEqual(
                spread_fail["reason_codes"], [eng.REJECT_SPREAD_TOO_WIDE], sport
            )
            self.assertAlmostEqual(
                spread_fail["raw_features"]["spread_cents"], max_spread + 1.0, places=6
            )

            age_pass = eng.evaluate_leg(
                make_leg(
                    f"AGE-{sport}", sport,
                    {"quote_ts": eng._iso(eng.SYNTHETIC_BASE_AS_OF - timedelta(seconds=max_age))},
                )
            )
            self.assertEqual(age_pass["decision"], eng.DECISION_ELIGIBLE, sport)
            self.assertAlmostEqual(
                age_pass["raw_features"]["quote_age_seconds"], float(max_age), places=3
            )
            age_fail = eng.evaluate_leg(
                make_leg(
                    f"AGEF-{sport}", sport,
                    {"quote_ts": eng._iso(eng.SYNTHETIC_BASE_AS_OF - timedelta(seconds=max_age + 1))},
                )
            )
            self.assertEqual(age_fail["reason_codes"], [eng.REJECT_STALE_QUOTE], sport)

    def test_quote_validation_and_liquidity_gates(self):
        for bid, ask in ((0, 50), (49, 100), (55, 50), (None, 50), (49, "50"), (True, 50)):
            res = eng.evaluate_leg(
                make_leg("Q-BAD", "NBA", {"bid_cents": bid, "ask_cents": ask})
            )
            self.assertEqual(res["reason_codes"], [eng.REJECT_INVALID_QUOTE], (bid, ask))

        # Zero spread is valid and passes.
        zero_spread = eng.evaluate_leg(
            make_leg("Q-ZERO", "NBA", {"bid_cents": 50, "ask_cents": 50})
        )
        self.assertEqual(zero_spread["decision"], eng.DECISION_ELIGIBLE)

        for field, value, code in (
            ("top_depth_usd", 499.99, eng.REJECT_THIN_TOP_OF_BOOK),
            ("volume_24h_usd", 4999.99, eng.REJECT_LOW_VOLUME),
            ("open_interest_usd", 1999.99, eng.REJECT_LOW_OPEN_INTEREST),
        ):
            res = eng.evaluate_leg(make_leg(f"LQ-{field}", "NBA", {field: value}))
            self.assertEqual(res["reason_codes"], [code], field)

        invalid_lq = eng.evaluate_leg(
            make_leg("LQ-INV", "NBA", {"top_depth_usd": None, "volume_24h_usd": -1})
        )
        self.assertEqual(invalid_lq["reason_codes"], [eng.REJECT_INVALID_LIQUIDITY])

        # Stake-to-depth boundary at 25% of $500 = $125.
        at_cap = eng.evaluate_leg(
            make_leg(
                "DEPTH-OK", "NBA",
                {"top_depth_usd": 500.0, "stake": {"amount": 125.0, "currency": "USD"}},
            )
        )
        self.assertEqual(at_cap["decision"], eng.DECISION_ELIGIBLE)
        self.assertAlmostEqual(at_cap["raw_features"]["stake_to_depth_ratio"], 0.25, places=6)
        over_cap = eng.evaluate_leg(
            make_leg(
                "DEPTH-FAIL", "NBA",
                {"top_depth_usd": 500.0, "stake": {"amount": 125.01, "currency": "USD"}},
            )
        )
        self.assertEqual(over_cap["reason_codes"], [eng.REJECT_STAKE_EXCEEDS_DEPTH])
        self.assertGreater(over_cap["raw_features"]["stake_to_depth_ratio"], 0.25)


class TestComboEligibility(unittest.TestCase):
    def test_valid_two_leg_and_mixed_six_leg_combos(self):
        nba_a = make_leg("C-A", "NBA")
        nba_b = make_leg("C-B", "NBA")
        two = eng.check_combo([nba_a, nba_b])
        self.assertTrue(two["eligible"], two["reason_codes"])
        self.assertEqual(two["reason_codes"], [])
        self.assertEqual(two["leg_count"], 2)
        self.assertEqual(two["sports"], ["NBA"])
        self.assertAlmostEqual(two["total_stake_usd"], 50.0, places=6)
        self.assertTrue(all(r["decision"] == eng.DECISION_ELIGIBLE for r in two["leg_results"]))

        mixed_legs = [make_leg(f"C-{sport}", sport) for sport in eng.CORE_6_SPORTS]
        mixed = eng.check_combo(mixed_legs)
        self.assertTrue(mixed["eligible"], mixed["reason_codes"])
        self.assertEqual(mixed["leg_count"], 6)
        self.assertEqual(mixed["total_stake_usd"], 150.0)
        self.assertEqual(mixed["sports"], sorted(eng.CORE_6_SPORTS))
        self.assertTrue(all(r["decision"] == eng.DECISION_ELIGIBLE for r in mixed["leg_results"]))

    def test_pro_sports_allow_two_legs_same_event_college_only_one(self):
        for sport in ("NBA", "NFL", "NHL", "MLB"):
            res = eng.check_combo([make_leg(f"PRO-{sport}-1", sport), make_leg(f"PRO-{sport}-2", sport)])
            self.assertTrue(res["eligible"], (sport, res["reason_codes"]))
            third = eng.check_combo(
                [make_leg(f"PRO-{sport}-{i}", sport) for i in (1, 2, 3)]
            )
            self.assertEqual(third["reason_codes"], [eng.REJECT_MAX_LEGS_PER_EVENT], sport)

        for sport in ("NCAAB", "NCAAF"):
            two = eng.check_combo([make_leg(f"COL-{sport}-1", sport), make_leg(f"COL-{sport}-2", sport)])
            self.assertEqual(two["reason_codes"], [eng.REJECT_MAX_LEGS_PER_EVENT], sport)

    def test_duplicate_legs(self):
        leg = make_leg("DUP-1", "NBA")
        exact_repeat = eng.check_combo([leg, copy.deepcopy(leg)])
        self.assertFalse(exact_repeat["eligible"])
        self.assertEqual(exact_repeat["reason_codes"], [eng.REJECT_DUPLICATE_LEG])

        same_market_copy = copy.deepcopy(leg)
        same_market_copy["leg_id"] = "DUP-2"
        dup_market = eng.check_combo([leg, same_market_copy])
        self.assertEqual(dup_market["reason_codes"], [eng.REJECT_DUPLICATE_LEG])

        same_canonical = copy.deepcopy(leg)
        same_canonical["leg_id"] = "DUP-3"
        same_canonical["market_key"] = "KXNBA-DIFFERENT-KEY"
        dup_canonical = eng.check_combo([leg, same_canonical])
        self.assertEqual(dup_canonical["reason_codes"], [eng.REJECT_DUPLICATE_LEG])

    def test_conflicting_legs(self):
        yes_leg = make_leg("CONF-Y", "NBA", {"subject_id": "NBA-P-CONF"})
        no_leg = copy.deepcopy(yes_leg)
        no_leg["leg_id"] = "CONF-N"
        no_leg["side"] = "NO"
        no_leg["product_code"] = "KXNBA-CONF-NO"
        opposite = eng.check_combo([yes_leg, no_leg])
        self.assertEqual(opposite["reason_codes"], [eng.REJECT_CONFLICTING_LEG])
        self.assertTrue(all(r["decision"] == eng.DECISION_ELIGIBLE for r in opposite["leg_results"]))

        # Opposite sides on same subject/family but different lines still conflict.
        yes_other_line = copy.deepcopy(yes_leg)
        yes_other_line["leg_id"] = "CONF-Y2"
        yes_other_line["line"] = 2.5
        yes_other_line["market_key"] = "KXNBA-CONF-LINE2"
        no_other_line = copy.deepcopy(no_leg)
        no_other_line["leg_id"] = "CONF-N2"
        no_other_line["line"] = 3.5
        no_other_line["market_key"] = "KXNBA-CONF-LINE3"
        cross_line = eng.check_combo([yes_other_line, no_other_line])
        self.assertEqual(cross_line["reason_codes"], [eng.REJECT_CONFLICTING_LEG])

        ml_a = make_leg(
            "ML-A", "NBA",
            {"market_type": "game_market", "market_family": "moneyline",
             "subject_id": "GAME", "line": None, "product_code": "KXNBA-ML-A-YES"},
        )
        ml_b = make_leg(
            "ML-B", "NBA",
            {"market_type": "game_market", "market_family": "moneyline",
             "subject_id": "GAME", "line": None, "market_key": "KXNBA-ML-B",
             "product_code": "KXNBA-ML-B-YES"},
        )
        ml_res = eng.check_combo([ml_a, ml_b])
        self.assertEqual(ml_res["reason_codes"], [eng.REJECT_CONFLICTING_LEG])

    def test_overlapping_same_side_lines(self):
        leg_25 = make_leg("OVL-1", "NBA", {"subject_id": "NBA-P-OVL", "line": 25.5})
        leg_30 = make_leg(
            "OVL-2", "NBA",
            {"subject_id": "NBA-P-OVL", "line": 30.5, "market_key": "KXNBA-OVL-30"},
        )
        res = eng.check_combo([leg_25, leg_30])
        self.assertEqual(res["reason_codes"], [eng.REJECT_OVERLAPPING_MARKET])
        self.assertTrue(all(r["decision"] == eng.DECISION_ELIGIBLE for r in res["leg_results"]))

    def test_combo_with_ineligible_leg_and_empty_combo(self):
        good = make_leg("INS-GOOD", "NBA")
        bad = make_leg(
            "INS-BAD", "NBA",
            {"event_id": "SYN-NBA-20261226-GAME2", "bid_cents": 49, "ask_cents": 53},
        )
        res = eng.check_combo([good, bad])
        self.assertFalse(res["eligible"])
        self.assertEqual(res["reason_codes"], [eng.REJECT_LEG_INELIGIBLE])
        self.assertEqual(res["leg_results"][0]["decision"], eng.DECISION_ELIGIBLE)
        self.assertEqual(res["leg_results"][1]["decision"], eng.DECISION_INELIGIBLE)
        self.assertIn(eng.REJECT_SPREAD_TOO_WIDE, res["leg_results"][1]["reason_codes"])

        empty = eng.check_combo([])
        self.assertFalse(empty["eligible"])
        self.assertEqual(empty["reason_codes"], [eng.REJECT_EMPTY_COMBO])
        self.assertEqual(empty["total_stake_usd"], 0.0)

        with self.assertRaises(TypeError):
            eng.check_combo("not-a-list")  # type: ignore[arg-type]
        with self.assertRaises(TypeError):
            eng.check_combo([good, "not-a-leg"])  # type: ignore[list-item]


class TestExamplesAndDeliverables(unittest.TestCase):
    def test_examples_file_in_sync_and_coverage(self):
        path = HERE / "eligibility_examples.json"
        text = path.read_text(encoding="utf-8")
        loaded = json.loads(text)
        self.assertEqual(loaded, eng.build_eligibility_examples())
        self.assertNotIn("NaN", text)
        self.assertNotIn("Infinity", text)
        self.assertTrue(loaded["synthetic_only"])
        self.assertEqual(loaded["schema_version"], eng.EXAMPLES_VERSION)
        self.assertEqual(loaded["holdout_start_utc"], "2026-12-28T00:00:00Z")
        self.assertEqual(loaded["synthetic_date_limit"], "2026-12-26")
        self.assertEqual(loaded["sport_profiles"], eng.SPORT_PROFILES)

        eligible = loaded["per_sport_eligible_legs"]
        self.assertEqual([e["sport"] for e in eligible], list(eng.CORE_6_SPORTS))
        for entry in eligible:
            self.assertEqual(entry["decision"]["decision"], eng.DECISION_ELIGIBLE, entry["sport"])

        self.assertEqual(set(loaded["per_sport_boundary_examples"]), set(eng.CORE_6_SPORTS))
        for sport, entries in loaded["per_sport_boundary_examples"].items():
            self.assertEqual(len(entries), 4, sport)
            by_suffix = {e["example_id"].split("_", 1)[1]: e["decision"] for e in entries}
            self.assertEqual(by_suffix["spread_at_limit_pass"]["decision"], eng.DECISION_ELIGIBLE)
            self.assertEqual(by_suffix["spread_over_limit_fail"]["reason_codes"], [eng.REJECT_SPREAD_TOO_WIDE])
            self.assertEqual(by_suffix["quote_age_at_limit_pass"]["decision"], eng.DECISION_ELIGIBLE)
            self.assertEqual(by_suffix["quote_age_over_limit_fail"]["reason_codes"], [eng.REJECT_STALE_QUOTE])

        global_by_id = {e["example_id"]: e["decision"] for e in loaded["global_gate_examples"]}
        expected_global = {
            "non_core_sport_soccer": [eng.REJECT_NON_CORE_SPORT],
            "holdout_as_of_cutoff": [eng.REJECT_HOLDOUT_TIMESTAMP],
            "event_start_in_holdout": [eng.REJECT_EVENT_HOLDOUT],
            "missing_prot_suffix": [eng.REJECT_MISSING_PROT_SUFFIX],
            "protected_picks_disabled": [eng.REJECT_PROTECTED_PICKS_DISABLED],
            "quote_stale_nba_91s": [eng.REJECT_STALE_QUOTE],
            "quote_after_as_of": [eng.REJECT_QUOTE_AFTER_AS_OF],
            "event_already_started": [eng.REJECT_EVENT_ALREADY_STARTED],
            "units_stake": [eng.REJECT_NOT_DOLLAR_STAKE],
            "zero_stake": [eng.REJECT_INVALID_STAKE_AMOUNT],
            "wide_spread_nba_3c": [eng.REJECT_SPREAD_TOO_WIDE],
            "thin_top_of_book_nba": [eng.REJECT_THIN_TOP_OF_BOOK],
            "low_volume_nba": [eng.REJECT_LOW_VOLUME],
            "low_open_interest_nba": [eng.REJECT_LOW_OPEN_INTEREST],
            "stake_exceeds_depth_nba": [eng.REJECT_STAKE_EXCEEDS_DEPTH],
            "invalid_quote_crossed": [eng.REJECT_INVALID_QUOTE],
            "invalid_timestamp": [eng.REJECT_INVALID_TIMESTAMP],
            "no_side_player_prop_without_prot_allowed": [],
            "game_market_yes_without_prot_allowed": [],
            "invalid_market_type": [eng.REJECT_INVALID_MARKET_TYPE],
            "invalid_side": [eng.REJECT_INVALID_SIDE],
        }
        for example_id, reasons in expected_global.items():
            self.assertIn(example_id, global_by_id)
            self.assertEqual(global_by_id[example_id]["reason_codes"], reasons, example_id)

        combo_by_id = {e["example_id"]: e["result"] for e in loaded["combo_examples"]}
        self.assertTrue(combo_by_id["valid_nba_two_leg_same_event"]["eligible"])
        self.assertTrue(combo_by_id["valid_mixed_core6_six_leg"]["eligible"])
        self.assertEqual(combo_by_id["valid_mixed_core6_six_leg"]["total_stake_usd"], 150.0)
        self.assertEqual(
            combo_by_id["invalid_duplicate_same_market_side_line"]["reason_codes"],
            [eng.REJECT_DUPLICATE_LEG],
        )
        self.assertEqual(
            combo_by_id["invalid_conflicting_opposite_sides"]["reason_codes"],
            [eng.REJECT_CONFLICTING_LEG],
        )
        self.assertEqual(
            combo_by_id["invalid_overlapping_same_side_lines"]["reason_codes"],
            [eng.REJECT_OVERLAPPING_MARKET],
        )
        self.assertEqual(
            combo_by_id["invalid_moneyline_conflict"]["reason_codes"],
            [eng.REJECT_CONFLICTING_LEG],
        )
        self.assertEqual(
            combo_by_id["invalid_nba_three_legs_same_event"]["reason_codes"],
            [eng.REJECT_MAX_LEGS_PER_EVENT],
        )
        self.assertEqual(
            combo_by_id["invalid_ncaab_two_legs_same_event"]["reason_codes"],
            [eng.REJECT_MAX_LEGS_PER_EVENT],
        )
        self.assertEqual(
            combo_by_id["invalid_combo_with_ineligible_leg"]["reason_codes"],
            [eng.REJECT_LEG_INELIGIBLE],
        )

    def test_positive_examples_stay_on_synthetic_date_2026_12_26(self):
        loaded = eng.build_eligibility_examples()
        positive_legs = [e["leg"] for e in loaded["per_sport_eligible_legs"]]
        for entries in loaded["per_sport_boundary_examples"].values():
            for entry in entries:
                if entry["decision"]["decision"] == eng.DECISION_ELIGIBLE:
                    positive_legs.append(entry["leg"])
        for entry in loaded["global_gate_examples"]:
            if entry["decision"]["decision"] == eng.DECISION_ELIGIBLE:
                positive_legs.append(entry["leg"])
        for entry in loaded["combo_examples"]:
            if entry["result"]["eligible"]:
                positive_legs.extend(entry["legs"])
        self.assertTrue(positive_legs)
        for leg in positive_legs:
            for key in ("as_of_ts", "quote_ts", "event_start_ts"):
                self.assertTrue(str(leg[key]).startswith("2026-12-26"), (leg["leg_id"], key, leg[key]))

    def test_deliverables_are_lf_only(self):
        for name in (
            "combo_eligibility.py",
            "test_combo_eligibility.py",
            "eligibility_examples.json",
            "REPORT.md",
        ):
            path = HERE / name
            self.assertTrue(path.exists(), name)
            data = path.read_bytes()
            self.assertNotIn(b"\r", data, name)


if __name__ == "__main__":
    unittest.main(verbosity=2)
