"""Deterministic tests for the synthetic CLA-589 official-tendency prototype."""

import json
import os
import unittest

import official_tendency as ot


AS_OF = "2026-12-26T18:00:00"
ROOT = os.path.dirname(os.path.abspath(__file__))


def pitch(ts="2026-12-26T12:00:00", call="strike", zone="shadow", swing=False, official="ump-1", sport="MLB"):
    return {
        "sport": sport,
        "official_id": official,
        "ts": ts,
        "zone": zone,
        "swing": swing,
        "call": call,
    }


def analog(sport, event, strict_call, ts="2026-12-20T12:00:00", official="crew-1"):
    return {
        "sport": sport,
        "official_id": official,
        "ts": ts,
        "event": event,
        "strict_call": strict_call,
    }


def game_leg(sport="NBA", ts="2026-12-10", stake=1.0):
    return {
        "sport": sport,
        "ts": ts,
        "side": "NO",
        "kind": "game_total",
        "stake_usd": stake,
    }


class OfficialTendencyTests(unittest.TestCase):
    def test_shrink_rate_moves_toward_prior(self):
        shrunk = ot.shrink_rate(8, 10, 0.47, 250)
        self.assertEqual(shrunk, 0.482692)
        self.assertLess(abs(shrunk - 0.47), abs(0.8 - 0.47))
        self.assertEqual(ot.shrink_rate(0, 0, 0.47, 250), 0.47)

    def test_extreme_sample_clips_hit_probability(self):
        example = ot.extreme_called_strike_example()
        self.assertEqual(example["delta_hit"], 0.005)
        self.assertEqual(example["run_shift"], -0.3)
        self.assertEqual(example["k_shift"], 0.15)
        self.assertEqual(example["delta_hit_pitcher_k"], 0.005)
        self.assertFalse(example["filter_candidate"])
        self.assertEqual(example["role"], "shadow_diagnostic")
        self.assertTrue(example["hard_never_veto"])
        self.assertFalse(example["veto"])
        mapped = ot.map_mlb_effect(0.04)
        self.assertEqual(mapped["run_shift"], -0.3)
        self.assertEqual(mapped["delta_hit_under_total"], 0.005)
        self.assertGreater(mapped["k_shift"], 0)

    def test_zone_shares_sum_to_one_and_unknown_zone_rejected(self):
        rows = []
        for _ in range(10):
            rows.append(pitch(zone="heart", call="ball"))
            rows.append(pitch(zone="shadow", call="strike"))
            rows.append(pitch(zone="chase", call="ball"))
        rows.append(pitch(zone="middle", call="strike"))
        feature = ot.mlb_called_strike_tendency(rows, "ump-1", AS_OF)
        shares = feature["zone_composition"]["shares"]
        self.assertEqual(list(shares), ["heart", "shadow", "chase", "waste"])
        self.assertEqual(round(sum(shares.values()), 6), 1.0)
        self.assertEqual(feature["zone_composition"]["counts"]["waste"], 0)
        self.assertEqual(feature["audit"]["rejected"]["unknown_zone"], 1)
        self.assertEqual(feature["zone_composition"]["pitches"], 30)
        self.assertNotIn("middle", feature["zone_composition"]["counts"])

    def test_swings_stay_out_of_called_strike_denominator(self):
        rows = [
            pitch(call="strike"),
            pitch(call="strike"),
            pitch(call="strike"),
            pitch(call="strike"),
            pitch(call="ball"),
            pitch(call="ball"),
            pitch(swing=True, call="strike"),
            pitch(swing=True, call="strike"),
            pitch(swing=True, call="ball"),
            pitch(zone="heart", swing=True, call="strike"),
        ]
        feature = ot.mlb_called_strike_tendency(rows, "ump-1", AS_OF)
        self.assertEqual(feature["trials"], 6)
        self.assertEqual(feature["strict_calls"], 4)
        self.assertEqual(feature["zone_composition"]["pitches"], 10)
        self.assertEqual(feature["zone_composition"]["counts"]["shadow"], 9)
        self.assertEqual(feature["zone_composition"]["counts"]["heart"], 1)
        taken = dict(pitch())
        del taken["call"]
        missing = ot.mlb_called_strike_tendency([taken], "ump-1", AS_OF)
        self.assertEqual(missing["trials"], 0)
        self.assertEqual(missing["audit"]["rejected"]["missing_call"], 1)
        self.assertEqual(missing["zone_composition"]["pitches"], 0)

    def test_future_holdout_cutoff_and_post_holdout_rejected(self):
        rows = [
            pitch(ts="2026-12-26T12:00:00", call="strike"),
            pitch(ts="2026-12-26T19:00:00", call="strike"),
            pitch(ts="2026-12-27T12:00:00", call="strike"),
            pitch(ts="2026-12-28T12:00:00", call="strike"),
            pitch(ts="2027-02-25T12:00:00", call="strike"),
            pitch(ts="2027-02-26T12:00:00", call="strike"),
        ]
        feature = ot.mlb_called_strike_tendency(rows, "ump-1", AS_OF)
        self.assertEqual(feature["trials"], 1)
        self.assertEqual(feature["strict_calls"], 1)
        rejected = feature["audit"]["rejected"]
        self.assertEqual(rejected["not_strictly_before_as_of"], 1)
        self.assertEqual(rejected["after_synthetic_cutoff"], 1)
        self.assertEqual(rejected["holdout_window"], 2)
        self.assertEqual(rejected["not_pre_holdout"], 1)
        self.assertEqual(ot.window_status("2026-12-27"), "after_synthetic_cutoff")
        self.assertEqual(ot.window_status("2026-12-28"), "holdout_window")
        self.assertEqual(ot.window_status("2027-02-25"), "holdout_window")
        self.assertEqual(ot.window_status("2027-02-26"), "not_pre_holdout")
        self.assertNotEqual(ot.window_status("2026-12-27"), "holdout_window")

    def test_eastern_cutoff_accepts_late_utc_on_dec_26(self):
        self.assertEqual(ot.window_status("2026-12-26"), "ok")
        self.assertEqual(ot.window_status("2026-12-27T04:30:00Z"), "ok")
        self.assertEqual(ot.window_status("2026-12-27T05:00:00Z"), "after_synthetic_cutoff")
        rows = [
            pitch(ts="2026-12-27T04:30:00Z", call="strike"),
            pitch(ts="2026-12-27T05:00:00Z", call="ball"),
        ]
        feature = ot.mlb_called_strike_tendency(rows, "ump-1", "2026-12-26T23:50:00")
        self.assertTrue(feature["accepted"])
        self.assertEqual(feature["trials"], 1)
        self.assertEqual(feature["strict_calls"], 1)
        self.assertEqual(feature["audit"]["rejected"]["after_synthetic_cutoff"], 1)
        self.assertEqual(ot.window_status("2026-12-27T04:59:00Z"), "ok")

    def test_non_core_rows_rejected(self):
        for name in ("soccer", "tennis", "UFC", "EPL"):
            with self.assertRaises(ValueError):
                ot.normalize_sport(name)
        rows = [
            pitch(call="strike"),
            pitch(sport="soccer", call="strike"),
            pitch(sport="tennis", call="strike"),
            pitch(sport="UFC", call="strike"),
        ]
        feature = ot.mlb_called_strike_tendency(rows, "ump-1", AS_OF)
        self.assertEqual(feature["trials"], 1)
        self.assertEqual(feature["audit"]["rejected"]["non_core_sport"], 3)
        for sport in ot.CORE_SPORTS:
            self.assertEqual(ot.normalize_sport(sport.lower()), sport)

    def test_ceiling_keeps_feature_shadow(self):
        example = ot.extreme_called_strike_example()
        self.assertLess(example["ceiling"], ot.FILTER_FLOOR)
        self.assertLess(abs(example["delta_hit"]), ot.FILTER_FLOOR)
        self.assertFalse(example["filter_candidate"])
        for spec in ot.SPORT_SPECS:
            self.assertLess(spec["ceiling"], ot.FILTER_FLOOR)
            record = ot._sport_record(spec)
            self.assertEqual(record["role"], "shadow_diagnostic")
            self.assertFalse(record["filter_candidate"])
            self.assertLess(abs(record["worked_example"]["delta_hit"]), ot.FILTER_FLOOR)

    def test_classify_feature_predicate(self):
        self.assertEqual(
            ot.classify_feature(0.02, filter_unlocked=True, hard_never_veto=False),
            "candidate_filter",
        )
        self.assertEqual(
            ot.classify_feature(-0.01, filter_unlocked=True, hard_never_veto=False),
            "candidate_filter",
        )
        self.assertEqual(
            ot.classify_feature(0.02, filter_unlocked=False, hard_never_veto=False),
            "shadow_diagnostic",
        )
        self.assertEqual(
            ot.classify_feature(0.02, filter_unlocked=True, hard_never_veto=True),
            "shadow_diagnostic",
        )
        self.assertEqual(
            ot.classify_feature(0.009, filter_unlocked=True, hard_never_veto=False),
            "shadow_diagnostic",
        )
        self.assertEqual(
            ot.classify_feature(1, filter_unlocked=1, hard_never_veto=False),
            "shadow_diagnostic",
        )

    def test_transfer_matrix_has_six_sports(self):
        matrix = ot.build_transfer_matrix()
        sports = [row["sport"] for row in matrix["sports"]]
        self.assertEqual(sports, ["NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"])
        self.assertEqual(len(set(sports)), 6)
        self.assertTrue(matrix["synthetic"])
        self.assertTrue(matrix["research_only"])
        self.assertFalse(matrix["place_bets"])
        self.assertEqual(matrix["task"], "CLA-589")
        self.assertEqual(matrix["claim"], "no_real_out_of_sample_edge")
        self.assertTrue(matrix["quantitative_snapshot"]["all_ceilings_below_filter_floor"])
        self.assertEqual(matrix["preregistered_plan"]["status"], "not_executed")

    def test_each_analog_names_marginal_event(self):
        matrix = {row["sport"]: row for row in ot.build_transfer_matrix()["sports"]}
        self.assertEqual(matrix["MLB"]["marginal_event"], "shadow_zone_taken_pitch")
        self.assertEqual(matrix["MLB"]["strict_outcome"], "called_strike")
        self.assertEqual(matrix["MLB"]["official_unit"], "plate_umpire")
        self.assertTrue(matrix["MLB"]["hard_never_veto"])
        self.assertEqual(matrix["NBA"]["marginal_event"], "rim_attack")
        self.assertEqual(matrix["NBA"]["strict_outcome"], "shooting_foul")
        self.assertEqual(matrix["NFL"]["marginal_event"], "borderline_contact")
        self.assertEqual(matrix["NFL"]["not_primary_event"], "roughing")
        self.assertEqual(matrix["NHL"]["official_unit"], "referee_pair")
        self.assertEqual(matrix["NHL"]["strict_outcome"], "minor_penalty")
        self.assertEqual(matrix["NCAAB"]["marginal_event"], "block_charge")
        self.assertEqual(matrix["NCAAB"]["strict_outcome"], "offensive_charge")
        self.assertNotEqual(matrix["NCAAB"]["prior"], matrix["NBA"]["prior"])
        self.assertNotEqual(matrix["NCAAB"]["marginal_event"], matrix["NBA"]["marginal_event"])
        self.assertIn("targeting", matrix["NCAAF"]["excluded_events"])
        self.assertEqual(matrix["NCAAF"]["strict_outcome"], "dpi_or_holding")
        for row in matrix.values():
            self.assertEqual(row["role"], "shadow_diagnostic")
            self.assertTrue(row["marginal_event"])
            self.assertTrue(row["synthetic"])
            self.assertLess(row["ceiling"], 0.01)
        nba_rate = ot.shrink_rate(20, 40, 0.185, 800)
        self.assertEqual(nba_rate, 0.2)
        self.assertEqual(ot.map_analog_effect(0.015, 0.008), 0.0024)
        self.assertEqual(ot.map_analog_effect(0.05, 0.008), 0.008)
        self.assertEqual(ot.map_analog_effect(0.2, 0.008), 0.008)
        self.assertEqual(ot.map_analog_effect(-0.05, 0.008), -0.008)

    def test_walk_forward_is_pre_holdout_shadow(self):
        walk = ot.synthetic_walk_forward()
        self.assertEqual(walk["n_days"], 26)
        self.assertEqual(walk["start"], "2026-12-01")
        self.assertEqual(walk["end"], "2026-12-26")
        self.assertTrue(walk["all_pre_holdout"])
        self.assertEqual(walk["filter_candidate_count"], 0)
        self.assertLessEqual(walk["max_abs_delta_hit"], 0.005)
        self.assertIn("lattice_separates_hits", walk)
        self.assertIs(walk["lattice_separates_hits"], False)
        self.assertEqual(walk["days_hit_changed_vs_quote"], 0)
        self.assertEqual(walk["leaked_rows_included"], 0)
        self.assertTrue(walk["synthetic"])
        self.assertEqual(len(walk["days"]), 26)
        for day in walk["days"]:
            self.assertEqual(day["window"], "ok")
            self.assertLessEqual(day["date"], "2026-12-26")
            self.assertEqual(day["role"], "shadow_diagnostic")
            self.assertFalse(day["filter_candidate"])

    def test_kalshi_prot_on_yes_player_prop(self):
        good = {
            "product": "Kalshi",
            "protected_picks": True,
            "legs": [
                {
                    "sport": "MLB",
                    "ts": "2026-12-20",
                    "side": "YES",
                    "kind": "player_prop",
                    "ticker": "MLB-K-AAA*PROT",
                    "stake_usd": 5,
                },
                {
                    "sport": "NBA",
                    "ts": "2026-12-20",
                    "side": "NO",
                    "kind": "player_prop",
                    "ticker": "NBA-PTS-BBB",
                    "stake_usd": 5,
                },
                {
                    "sport": "NFL",
                    "ts": "2026-12-20",
                    "side": "YES",
                    "kind": "game_total",
                    "ticker": "NFL-TOTAL",
                    "stake_usd": 2.5,
                },
            ],
        }
        self.assertTrue(ot.slip_audit(good)["ok"])
        lower = {
            "product": "kalshi",
            "protected_picks": True,
            "legs": [
                {
                    "sport": "MLB",
                    "ts": "2026-12-20",
                    "side": "YES",
                    "kind": "player_prop",
                    "ticker": "MLB-K-AAA*prot",
                    "stake_usd": 5,
                }
            ],
        }
        lower_audit = ot.slip_audit(lower)
        self.assertFalse(lower_audit["ok"])
        self.assertIn("prot_marker_case", lower_audit["reasons"])
        missing = {
            "product": "kalshi",
            "protected_picks": True,
            "legs": [
                {
                    "sport": "MLB",
                    "ts": "2026-12-20",
                    "side": "YES",
                    "kind": "player_prop",
                    "ticker": "MLB-K-AAA",
                    "stake_usd": 5,
                }
            ],
        }
        self.assertIn("prot_marker_missing", ot.slip_audit(missing)["reasons"])
        unlocked = dict(good)
        unlocked["protected_picks"] = False
        self.assertIn("protected_picks_required", ot.slip_audit(unlocked)["reasons"])
        self.assertFalse(ot.slip_audit(good)["place_bets"])

    def test_dabble_requires_exactly_sixteen(self):
        sixteen = {"product": "dabble", "legs": [game_leg() for _ in range(16)]}
        fifteen = {"product": "dabble", "legs": [game_leg() for _ in range(15)]}
        seventeen = {"product": "dabble", "legs": [game_leg() for _ in range(17)]}
        self.assertTrue(ot.slip_audit(sixteen)["ok"])
        self.assertEqual(ot.slip_audit(sixteen)["leg_count"], 16)
        self.assertIn("dabble_leg_count", ot.slip_audit(fifteen)["reasons"])
        self.assertIn("dabble_leg_count", ot.slip_audit(seventeen)["reasons"])
        mixed = {"product": "dabble", "legs": [game_leg() for _ in range(15)] + [game_leg(sport="soccer")]}
        mixed_audit = ot.slip_audit(mixed)
        self.assertIn("non_core_sport", mixed_audit["reasons"])
        held = {"product": "dabble", "legs": [game_leg() for _ in range(15)] + [game_leg(ts="2026-12-28")]}
        self.assertIn("holdout_window", ot.slip_audit(held)["reasons"])

    def test_stakes_are_positive_dollars(self):
        def kalshi(leg):
            return {"product": "kalshi", "protected_picks": True, "legs": [leg]}

        base = {
            "sport": "NHL",
            "ts": "2026-12-11",
            "side": "NO",
            "kind": "player_prop",
            "ticker": "NHL-SOG",
            "stake_usd": 10.25,
        }
        self.assertTrue(ot.slip_audit(kalshi(base))["ok"])
        for bad, reason in (
            (dict(base, stake_usd=10.001), "stake_precision"),
            (dict(base, stake_usd=0), "stake_not_positive"),
            (dict(base, stake_usd=-5), "stake_not_positive"),
            (dict(base, stake_contracts=10), "stake_unit_not_dollars"),
            (dict(base, currency="EUR"), "stake_not_usd"),
            (dict(base, stake_shares=3), "stake_unit_not_dollars"),
        ):
            audit = ot.slip_audit(kalshi(bad))
            self.assertIn(reason, audit["reasons"], msg=reason)
            self.assertFalse(audit["ok"])

    def test_exposure_switches_player_on_same_rung(self):
        candidates = [
            {"player_id": "p1", "eligible": True, "rung": "safer"},
            {"player_id": "p2", "eligible": True, "rung": "tighter"},
            {"player_id": "p3", "eligible": True, "rung": "safer"},
        ]
        exposures = {"p1": 40.0, "p2": 0.0, "p3": 10.0}
        switched = ot.ceiling_rung_action("p1", 15, exposures, candidates)
        self.assertEqual(switched["action"], "switch_player")
        self.assertEqual(switched["player_id"], "p3")
        self.assertEqual(switched["rung"], "safer")
        self.assertTrue(switched["do_not_drop_rung"])
        self.assertFalse(switched["official_tendency_changes_rung"])
        blocked = ot.ceiling_rung_action(
            "p1",
            15,
            {"p1": 40.0, "p2": 0.0},
            [
                {"player_id": "p1", "eligible": True, "rung": "safer"},
                {"player_id": "p2", "eligible": True, "rung": "tighter"},
            ],
        )
        self.assertEqual(blocked["action"], "stop")
        self.assertEqual(blocked["reason"], "exposure_cap_no_substitute")
        self.assertIsNone(blocked["player_id"])
        self.assertNotEqual(blocked["rung"], "tighter")
        self.assertTrue(blocked["do_not_drop_rung"])
        kept = ot.ceiling_rung_action("p1", 15, {"p1": 10.0, "p3": 0.0}, candidates)
        self.assertEqual(kept["action"], "keep")
        self.assertEqual(kept["player_id"], "p1")
        self.assertEqual(kept["rung"], "safer")
        refused = ot.ceiling_rung_action("p2", 5, {"p2": 0.0}, candidates, rung="tighter")
        self.assertEqual(refused["reason"], "tighter_rung_refused")
        self.assertNotEqual(refused["rung"], "tighter")
        self.assertNotIn("tighter_rung", ot.ceiling_rung_action.__code__.co_varnames)

    def test_transfer_matrix_file_matches_builder(self):
        path = os.path.join(ROOT, "transfer_matrix.json")
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
        self.assertNotIn("\r", text)
        self.assertTrue(text.endswith("\n"))
        built = ot.build_transfer_matrix()
        self.assertEqual(json.loads(text), built)
        self.assertEqual(text, ot.dump_json(built))

    def test_non_mlb_rows_do_not_move_mlb_rate(self):
        base_rows = [pitch(call="strike"), pitch(call="strike"), pitch(call="ball")]
        base = ot.mlb_called_strike_tendency(base_rows, "ump-1", AS_OF)
        mixed_rows = base_rows + [
            pitch(sport="NBA", call="strike"),
            pitch(sport="soccer", call="strike"),
            analog("NBA", "rim_attack", True),
            pitch(ts="2026-12-28T12:00:00", call="strike"),
        ]
        mixed = ot.mlb_called_strike_tendency(mixed_rows, "ump-1", AS_OF)
        self.assertEqual(mixed["shrunk_rate"], base["shrunk_rate"])
        self.assertEqual(mixed["trials"], base["trials"])
        self.assertEqual(mixed["strict_calls"], base["strict_calls"])
        self.assertEqual(mixed["rate_delta"], base["rate_delta"])
        self.assertEqual(mixed["audit"]["rejected"]["sport_mismatch"], 2)
        self.assertEqual(mixed["audit"]["rejected"]["non_core_sport"], 1)
        self.assertEqual(mixed["audit"]["rejected"]["holdout_window"], 1)

    def test_unassigned_official_does_not_veto(self):
        rows = [pitch(call="strike")]
        for official in (None, "", "  "):
            feature = ot.mlb_called_strike_tendency(rows, official, AS_OF)
            self.assertFalse(feature["accepted"])
            self.assertEqual(feature["reason"], "official_unassigned")
            self.assertFalse(feature["veto"])
            self.assertFalse(feature["filter_candidate"])
            self.assertIsNone(feature["delta_hit"])
            self.assertEqual(feature["role"], "shadow_diagnostic")
            self.assertFalse(feature["place_bets"])
        nba = ot.official_tendency([analog("NBA", "rim_attack", True)], "NBA", None, AS_OF)
        self.assertEqual(nba["reason"], "official_unassigned")
        self.assertFalse(nba["veto"])

    def test_zero_trials_return_prior(self):
        feature = ot.mlb_called_strike_tendency([], "ump-1", AS_OF)
        self.assertTrue(feature["accepted"])
        self.assertEqual(feature["trials"], 0)
        self.assertEqual(feature["shrunk_rate"], 0.47)
        self.assertEqual(feature["rate_delta"], 0.0)
        self.assertEqual(feature["delta_hit"], 0.0)
        self.assertTrue(feature["low_history"])
        self.assertFalse(feature["veto"])
        self.assertEqual(feature["role"], "shadow_diagnostic")
        self.assertEqual(round(sum(feature["zone_composition"]["shares"].values()), 6), 1.0)

    def test_bool_guards_other_official_and_wrong_event(self):
        rows = [
            pitch(call="strike"),
            pitch(call="ball", official="ump-2"),
            pitch(call="ball", official="ump-2"),
            dict(pitch(), swing=0),
            dict(pitch(), swing=1),
        ]
        feature = ot.mlb_called_strike_tendency(rows, "ump-1", AS_OF)
        self.assertEqual(feature["trials"], 1)
        self.assertEqual(feature["audit"]["other_official"], 2)
        self.assertEqual(feature["audit"]["rejected"]["swing_not_bool"], 2)

        nba_rows = [
            analog("NBA", "rim_attack", True),
            analog("NBA", "rim_attack", False),
            analog("NBA", "travel", True),
            analog("NBA", "rim_attack", 1),
            analog("NBA", "rim_attack", 0),
            analog("NBA", "rim_attack", True, official="crew-2"),
        ]
        nba = ot.official_tendency(nba_rows, "NBA", "crew-1", AS_OF)
        self.assertEqual(nba["trials"], 2)
        self.assertEqual(nba["strict_calls"], 1)
        self.assertEqual(nba["audit"]["rejected"]["wrong_event"], 1)
        self.assertEqual(nba["audit"]["rejected"]["strict_call_not_bool"], 2)
        self.assertEqual(nba["audit"]["other_official"], 1)
        self.assertTrue(nba["low_history"])
        self.assertEqual(nba["role"], "shadow_diagnostic")

        roughing = ot.official_tendency(
            [analog("NFL", "roughing", True, official="crew-n")],
            "NFL",
            "crew-n",
            AS_OF,
        )
        self.assertEqual(roughing["trials"], 0)
        self.assertEqual(roughing["audit"]["rejected"]["wrong_event"], 1)

        targeting = ot.official_tendency(
            [analog("NCAAF", "targeting", True, official="crew-c")],
            "NCAAF",
            "crew-c",
            AS_OF,
        )
        self.assertEqual(targeting["audit"]["rejected"]["excluded_event"], 1)
        self.assertEqual(targeting["trials"], 0)
        self.assertFalse(targeting["veto"])

    def test_as_of_outside_window_rejects_feature(self):
        rows = [pitch(call="strike")]
        holdout = ot.mlb_called_strike_tendency(rows, "ump-1", "2026-12-28T12:00:00")
        self.assertFalse(holdout["accepted"])
        self.assertEqual(holdout["reason"], "as_of_holdout_window")
        self.assertFalse(holdout["veto"])
        self.assertIsNone(holdout["shrunk_rate"])
        cutoff = ot.mlb_called_strike_tendency(rows, "ump-1", "2026-12-27T12:00:00")
        self.assertEqual(cutoff["reason"], "as_of_after_synthetic_cutoff")
        late = ot.official_tendency([], "NHL", "pair-1", "2027-02-26T12:00:00")
        self.assertEqual(late["reason"], "as_of_not_pre_holdout")
        self.assertFalse(late["veto"])
        with self.assertRaises(ValueError):
            ot.mlb_called_strike_tendency(rows, "ump-1", "not-a-date")
        wide = ot.mlb_called_strike_tendency([pitch() for _ in range(80)], "ump-1", AS_OF)
        self.assertFalse(wide["low_history"])
        self.assertEqual(wide["n_eff"], 80)

    def test_report_documents_analogs_and_plan(self):
        path = os.path.join(ROOT, "REPORT.md")
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
        self.assertNotIn("\r", text)
        self.assertIn("CLA-589", text)
        for sport in ot.CORE_SPORTS:
            self.assertIn(sport, text)
        self.assertIn("shadow_diagnostic", text)
        self.assertIn("Verified", text)
        self.assertIn("Hypothesized", text)
        self.assertIn("preregistered", text.lower())
        self.assertIn("2026-12-26", text)
        self.assertIn("2026-12-28", text)
        self.assertIn("2027-02-25", text)
        self.assertIn("*PROT", text)
        module_path = os.path.join(ROOT, "official_tendency.py")
        test_path = os.path.join(ROOT, "test_official_tendency.py")
        for source in (module_path, test_path, path):
            with open(source, "rb") as handle:
                raw = handle.read()
            self.assertNotIn(b"\r", raw)
        self.assertNotIn("__pycache__", os.listdir(ROOT))


if __name__ == "__main__":
    unittest.main()
