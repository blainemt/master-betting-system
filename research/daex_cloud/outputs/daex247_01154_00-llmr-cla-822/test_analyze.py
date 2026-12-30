"""Tests for CLA-822 wave 1154 source-status/live-layer research."""

import collections
import csv
import math
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import analyze  # noqa: E402


class Cla822SourceStatusTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.data_audit = analyze.load_data()
        cls.prior = analyze.prior_variant_counts()
        cls.ledger, cls.meta = analyze.ledger_rows(cls.rows, cls.prior)
        cls.by_name = {m["rule_name"]: m for m in cls.meta}
        cls.by_id = {m["variant_id"]: m for m in cls.meta}
        cls.summary = analyze.audit(cls.rows, cls.data_audit, cls.prior)

    def test_data_sha_and_strict_sport_isolation(self):
        a = self.data_audit
        self.assertEqual(a["source_sha256_expected"], analyze.SHA)
        self.assertEqual(a["source_sha256_observed"], analyze.SHA)
        self.assertTrue(a["sha256_verified"])
        self.assertEqual(a["core_sports"],
                         ["NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"])
        self.assertEqual(a["total_raw_rows"], 50022)
        self.assertEqual(a["retained_rows_total"], 50022)
        self.assertTrue(a["all_rows_pregame"])
        self.assertIn("live_phase", a["missing_live_fields"])
        self.assertIn("steam_60m_delta", a["missing_live_fields"])
        for key in ("excluded_non_core_rows",
                    "excluded_date_after_cap_rows",
                    "excluded_invalid_outcome_rows",
                    "excluded_non_pregame_rows",
                    "excluded_ask_out_of_band_rows",
                    "excluded_duplicate_ticker_side_rows"):
            self.assertEqual(a[key], 0, msg=key)
        expected_rows = {"NBA": 13615, "NFL": 5910, "NHL": 2203,
                         "NCAAB": 17478, "NCAAF": 10816, "MLB": 0}
        expected_splits = {
            "NBA": {"train": 0, "test": 4657, "holdout": 8958},
            "NFL": {"train": 402, "test": 5005, "holdout": 503},
            "NHL": {"train": 0, "test": 702, "holdout": 1501},
            "NCAAB": {"train": 2004, "test": 9644, "holdout": 5830},
            "NCAAF": {"train": 523, "test": 10293, "holdout": 0},
            "MLB": {"train": 0, "test": 0, "holdout": 0},
        }
        expected_timing = {
            "NBA": {"le5m": 57, "5_30m": 8114, "30_120m": 4364,
                    "120_360m": 549, "gt360m": 531},
            "NFL": {"le5m": 992, "5_30m": 4742, "30_120m": 127,
                    "120_360m": 11, "gt360m": 38},
            "NHL": {"le5m": 3, "5_30m": 1446, "30_120m": 604,
                    "120_360m": 107, "gt360m": 43},
            "NCAAB": {"le5m": 36, "5_30m": 7378, "30_120m": 9220,
                      "120_360m": 206, "gt360m": 638},
            "NCAAF": {"le5m": 21, "5_30m": 3436, "30_120m": 7217,
                      "120_360m": 76, "gt360m": 66},
            "MLB": {},
        }
        expected_width = {
            "NBA": {"le1p5c": 5417, "1p5_3c": 6926, "gt3c": 1272},
            "NFL": {"le1p5c": 3792, "1p5_3c": 2028, "gt3c": 90},
            "NHL": {"le1p5c": 1243, "1p5_3c": 878, "gt3c": 82},
            "NCAAB": {"le1p5c": 4644, "1p5_3c": 7271, "gt3c": 5563},
            "NCAAF": {"le1p5c": 5574, "1p5_3c": 2122, "gt3c": 3120},
            "MLB": {},
        }
        for sport in analyze.CORE_SPORTS:
            sa = a["per_sport"][sport]
            self.assertEqual(sa["raw_rows"], expected_rows[sport])
            self.assertEqual(sa["retained_rows"], expected_rows[sport])
            self.assertEqual(sa["retained_by_split"], expected_splits[sport])
            self.assertEqual(sa["timing_bucket_counts"], expected_timing[sport])
            self.assertEqual(sa["width_bucket_counts"], expected_width[sport])
            self.assertEqual(sa["mismatched_ticker_rows"], 0)
            self.assertEqual(sa["mismatched_ticker_samples"], [])
            self.assertEqual(sa["prot_suffix_rows"], 0)
            self.assertEqual(sa["live_phase_rows"], 0)
            self.assertEqual(sa["steam_rows"], 0)
            self.assertEqual(sa["sharp_quote_rows"], 0)
            if sport != "MLB":
                self.assertEqual(sa["max_ask_retained"], 0.95)
                self.assertEqual(sa["min_ask_retained"], 0.85)
        self.assertEqual(a["per_sport"]["NBA"]["player_rows"], 6105)
        self.assertEqual(a["per_sport"]["NBA"]["player_rows_with_team"], 6105)
        self.assertEqual(a["per_sport"]["NFL"]["player_rows"], 5407)
        self.assertEqual(a["per_sport"]["NFL"]["player_rows_with_team"], 5407)
        self.assertEqual(a["per_sport"]["NHL"]["player_rows"], 1059)
        self.assertEqual(a["per_sport"]["NHL"]["player_rows_with_team"], 1059)
        self.assertEqual(len(self.rows), 50022)
        for r in self.rows:
            self.assertIn(r["sport"], analyze.CORE_SPORTS)
            self.assertIsNotNone(
                analyze.ticker_token(r["sport"], r["kalshi_ticker"]))
            self.assertLessEqual(r["date"], "2026-12-26")
            self.assertIn(r["hit"], (0, 1))
            self.assertGreater(r["mins"], 0)
            self.assertEqual(r["live_share"], 0.0)
            self.assertGreaterEqual(r["width"], 0.01 - 1e-9)

    def test_buckets_fee_markup_and_joint_math(self):
        self.assertEqual(analyze.timing_bucket(5.0), "le5m")
        self.assertEqual(analyze.timing_bucket(5.01), "5_30m")
        self.assertEqual(analyze.timing_bucket(30.0), "5_30m")
        self.assertEqual(analyze.timing_bucket(30.01), "30_120m")
        self.assertEqual(analyze.timing_bucket(120.0), "30_120m")
        self.assertEqual(analyze.timing_bucket(120.01), "120_360m")
        self.assertEqual(analyze.timing_bucket(360.0), "120_360m")
        self.assertEqual(analyze.timing_bucket(360.01), "gt360m")
        self.assertEqual(analyze.width_bucket(0.015), "le1p5c")
        self.assertEqual(analyze.width_bucket(0.0151), "1p5_3c")
        self.assertEqual(analyze.width_bucket(0.030), "1p5_3c")
        self.assertEqual(analyze.width_bucket(0.0301), "gt3c")
        self.assertEqual(analyze.split_for_date("2026-09-30"), "train")
        self.assertEqual(analyze.split_for_date("2026-10-01"), "test")
        self.assertEqual(analyze.split_for_date("2026-12-26"), "holdout")
        self.assertIsNone(analyze.split_for_date("2026-12-27"))
        self.assertAlmostEqual(analyze.fee(0.90), 0.0063, places=12)
        self.assertEqual(analyze.required_legs(100, 0.90), 44)
        self.assertEqual(analyze.required_legs(1000, 0.95), 135)
        self.assertAlmostEqual(analyze.required_avg_ask(250, 35),
                               0.854058, places=6)
        self.assertAlmostEqual(analyze.net_payout_multiple(131.0486),
                               121.945198, places=6)
        self.assertAlmostEqual(
            analyze.cla728_excess_markup(131.0486, 30, 0.0),
            0.377281, places=5)
        self.assertAlmostEqual(
            analyze.cla777_realized_multiple(131.0486, 30, 0.0),
            89.8631, places=3)
        self.assertAlmostEqual(
            analyze.cla777_realized_multiple(131.0486, 30, 0.5),
            59.6973, places=3)
        self.assertAlmostEqual(
            analyze.cla777_realized_multiple(131.0486, 30, 1.0),
            39.6578, places=3)
        self.assertAlmostEqual(
            analyze.joint_hit_probability([0.90] * 16),
            0.1853020188851841, places=12)
        self.assertAlmostEqual(
            analyze.joint_hit_probability(
                [0.90] * 16, [(0, 1, 0.30), (2, 3, 0.30), (4, 5, 0.30)]),
            0.18145125106538051, places=12)

    def test_live_guard_and_exposure_router(self):
        kalshi_leg = {
            "game_id": "g1", "player_id": "p1", "side": "yes",
            "is_player_prop": True, "bid": 0.96, "ask": 0.97,
            "product_code": "KXNBAPTS-26DEC03CLECHI-P1-20*PROT"}
        self.assertEqual(analyze.guard_ticket(
            "kalshi", "NBA", [kalshi_leg], 5.0, True, True), [])
        self.assertIn("VETO_MISSING_PROT_SUFFIX", analyze.guard_ticket(
            "kalshi", "NBA",
            [dict(kalshi_leg, product_code="KXNBAPTS-X*prot")],
            5.0, True, True))
        self.assertIn("VETO_PROT_FLOOR_BELOW_96C", analyze.guard_ticket(
            "kalshi", "NBA",
            [dict(kalshi_leg, ask=0.95, bid=0.94)],
            5.0, True, True))
        self.assertIn("VETO_PLAYER_NO_CEILING_LIVE", analyze.guard_ticket(
            "kalshi", "NBA",
            [dict(kalshi_leg, side="no", product_code="KXNBAPTS-X")],
            5.0, True, True))
        self.assertIn("VETO_PROTECTED_PICKS_DISABLED", analyze.guard_ticket(
            "kalshi", "NBA", [kalshi_leg], 5.0, False, True))
        self.assertIn("VETO_AUTO_CASHOUT_MUST_BE_OFF", analyze.guard_ticket(
            "kalshi", "NBA", [kalshi_leg], 5.0, True, False))
        self.assertIn("VETO_NCAAB_LIVE", analyze.guard_ticket(
            "kalshi", "NCAAB", [dict(kalshi_leg, is_player_prop=False,
                                     side="yes")], 5.0, True, True))
        self.assertIn("VETO_NON_CORE_SPORT", analyze.guard_ticket(
            "kalshi", "SOC", [kalshi_leg], 5.0, True, True))
        self.assertIn("VETO_LIVE_PHASE_L1", analyze.guard_ticket(
            "kalshi", "NBA", [kalshi_leg], 5.0, True, True,
            live_phase=True))
        self.assertIn("VETO_INVALID_USD_STAKE", analyze.guard_ticket(
            "kalshi", "NBA", [kalshi_leg], float("nan"), True, True))
        self.assertIn("VETO_WIDTH_ABOVE_8C", analyze.guard_ticket(
            "kalshi", "NBA", [dict(kalshi_leg, bid=0.88, ask=0.97)],
            5.0, True, True))
        dabble_legs = [{
            "game_id": "g%d" % (i // 3), "player_id": "p%d" % i,
            "side": "no", "is_player_prop": False, "bid": 0.90,
            "ask": 0.92, "product_code": "D%d" % i} for i in range(16)]
        self.assertEqual(analyze.guard_ticket(
            "dabble", "NBA", dabble_legs, 5.0, False, True), [])
        self.assertIn("VETO_DABBLE_NOT_16", analyze.guard_ticket(
            "dabble", "NBA", dabble_legs[:15], 5.0, False, True))
        over_game = [dict(leg) for leg in dabble_legs]
        for leg in over_game[:4]:
            leg["game_id"] = "g0"
        self.assertIn("VETO_MAX_LEGS_PER_GAME", analyze.guard_ticket(
            "dabble", "NBA", over_game, 5.0, False, True))

        primary = {"player_id": "A", "ladder_rung": 500, "stake_usd": 15.0,
                   "p_cal": 0.93}
        exposures = {"A": 40.0, "B": 10.0, "C": 0.0}
        subs = [
            {"player_id": "B", "ladder_rung": 500, "stake_usd": 15.0,
             "side": "yes", "valid": True, "p_cal": 0.94},
            {"player_id": "C", "ladder_rung": 500, "stake_usd": 15.0,
             "side": "yes", "valid": True, "p_cal": 0.95},
            {"player_id": "D", "ladder_rung": 1000, "stake_usd": 15.0,
             "side": "yes", "valid": True, "p_cal": 0.99},
        ]
        route = analyze.route_exposure(primary, subs, exposures, "kalshi")
        self.assertEqual(route["action"], "SUBSTITUTE_SAME_RUNG")
        self.assertEqual(route["selected_player_id"], "C")
        self.assertEqual(route["ladder_rung"], 500)
        self.assertFalse(route["rung_changed"])
        self.assertEqual(route["exposure_after_usd"], 15.0)
        route2 = analyze.route_exposure(primary, [subs[2]], exposures,
                                        "kalshi")
        self.assertEqual(route2["action"],
                         "VETO_EXPOSURE_CAP_NO_SUBSTITUTE")
        self.assertTrue(route2["do_not_drop_rung"])
        self.assertFalse(route2["rung_changed"])
        accept = analyze.route_exposure(
            {"player_id": "B", "ladder_rung": 250, "stake_usd": 10.0,
             "p_cal": 0.91}, [], exposures, "kalshi")
        self.assertEqual(accept["action"], "ACCEPT")
        self.assertEqual(accept["exposure_after_usd"], 20.0)

    def test_slip_proxy_caps_and_width_filter(self):
        for sport in analyze.CORE_SPORTS:
            sr = [r for r in self.rows if r["sport"] == sport]
            for max_width in (None, 0.03):
                slips = analyze.dabble_slips_for_sport(
                    sr, max_width=max_width)
                for slip in slips:
                    self.assertEqual(len(slip["legs"]), 16)
                    counts = collections.Counter(
                        r["game"] for r in slip["legs"])
                    self.assertLessEqual(max(counts.values()), 3)
                    players = [r["player"] for r in slip["legs"]
                               if r["player"]]
                    self.assertEqual(len(players), len(set(players)))
                    if max_width is not None:
                        self.assertTrue(all(
                            r["width"] <= max_width + 1e-9
                            for r in slip["legs"]))
        ncaab = [r for r in self.rows if r["sport"] == "NCAAB"]
        full = analyze.dabble_slips_for_sport(ncaab, max_width=None)
        tight = analyze.dabble_slips_for_sport(ncaab, max_width=0.03)
        self.assertEqual(len(full), 68)
        self.assertEqual(len(tight), 56)
        st = analyze.slip_stats(analyze.rows_for_split(tight, "train"))
        self.assertEqual(st["posted"], 12)
        self.assertAlmostEqual(st["hit_rate"], 0.416667, places=6)
        self.assertAlmostEqual(st["mean_mid"], 0.212347, places=6)
        self.assertAlmostEqual(st["brier_mid"], 0.277701, places=6)

    def test_prior_counts_and_ledger_contract(self):
        p = self.prior
        self.assertEqual(p["prior_global_cumulative"], 4299)
        self.assertEqual(p["prior_sport_counts"], {
            "NBA": 793, "NFL": 916, "NHL": 786, "NCAAB": 868,
            "NCAAF": 766, "MLB": 8})
        vc = self.summary["variant_counts"]
        self.assertEqual(vc["new_variants"], 79)
        self.assertEqual(vc["new_by_sport"], {
            "NBA": 16, "NFL": 16, "NHL": 14, "NCAAB": 11,
            "NCAAF": 11, "MLB": 11})
        self.assertEqual(vc["cumulative_global_index"], 4378)
        self.assertEqual(vc["cumulative_sport_counts"], {
            "NBA": 809, "NFL": 932, "NHL": 800, "NCAAB": 879,
            "NCAAF": 777, "MLB": 19})
        self.assertEqual(vc["ledger_row_count"], 237)
        self.assertEqual(vc["bonferroni_z_global"], 4.235)
        self.assertEqual(self.summary["verdict_counts"], {
            "UNTESTABLE (train sample below floor)": 41,
            "diagnostic only": 31,
            "KILL (fails train calibration)": 6,
            "NO NOMINATION (holdout empty)": 1,
        })
        self.assertEqual(self.summary["pair_labels"], {
            "V4366": "K-F4 CONSISTENT (rho within +/-0.03)",
            "V4367": "OPPONENT NEAR INDEPENDENT",
            "V4368": "SAME-PLAYER DEPENDENCE (supports K-F1)",
            "V4369": "NESTED-LINE DEPENDENCE (supports K-F1)",
            "V4370": "PLACEBO NEAR ZERO",
            "V4371": "K-F4 CONSISTENT (rho within +/-0.03)",
            "V4372": "OPPONENT NEAR INDEPENDENT",
            "V4373": "WEAK / INCONCLUSIVE",
            "V4374": "NESTED-LINE DEPENDENCE (supports K-F1)",
            "V4375": "PLACEBO NEAR ZERO",
            "V4376": "K-F1/F4 DEPENDENCE REVIEW",
            "V4377": "OPPONENT NEAR INDEPENDENT",
            "V4378": "PLACEBO DEPENDENCE REVIEW",
        })
        ledger_path = HERE / "variant_ledger.csv"
        self.assertTrue(ledger_path.is_file())
        with open(ledger_path, newline="") as handle:
            reader = csv.DictReader(handle)
            self.assertEqual(reader.fieldnames, analyze.VARIANT_FIELDS)
            rows = list(reader)
        self.assertEqual(len(rows), 237)
        self.assertEqual(len({r["variant_id"] for r in rows}), 79)
        ids = sorted({r["variant_id"] for r in rows},
                     key=lambda x: int(x[1:]))
        self.assertEqual(ids[0], "V4300")
        self.assertEqual(ids[-1], "V4378")
        self.assertEqual(collections.Counter(r["kind"] for r in rows), {
            "timing_rule": 90, "width_rule": 54, "comparator": 18,
            "slip_proxy": 36, "pair_diagnostic": 39})
        seen_splits = collections.defaultdict(set)
        for r in rows:
            seen_splits[r["variant_id"]].add(r["split"])
            self.assertEqual(r["wave"], "1154")
            self.assertIn(r["sports"], analyze.CORE_SPORTS)
            meta = self.by_id[r["variant_id"]]
            self.assertEqual(r["sports"], meta["sports"])
            self.assertEqual(int(r["global_cumulative_index"]),
                             meta["global_cumulative_index"])
            self.assertEqual(int(r["sport_cumulative_index"]),
                             meta["sport_cumulative_index"])
            self.assertEqual(r["verdict"], meta["verdict"])
            for fld in ("hit_rate", "mean_mid", "mean_ask", "mean_width",
                        "calibration_hit_minus_mid", "brier_mid",
                        "roi_ask_fee", "se_game", "se_date", "se_used",
                        "t_cal", "t_roi", "pair_expected_misses", "pair_r",
                        "pair_r_se", "pair_rho", "pair_rho_se"):
                if r[fld] != "":
                    self.assertTrue(math.isfinite(float(r[fld])),
                                    msg=(r["rule_name"], fld))
        for vid in seen_splits:
            self.assertEqual(seen_splits[vid],
                             {"train", "test", "holdout"})

    def test_key_timing_and_width_variants(self):
        nba = self.by_name["cla822_nba_lead_le5m"]
        self.assertEqual(nba["verdict"],
                         "UNTESTABLE (train sample below floor)")
        ho = nba["by_split"]["holdout"]
        self.assertEqual((ho["posted"], ho["games"], ho["dates"]), (57, 1, 1))
        self.assertAlmostEqual(ho["hit_rate"], 0.964912, places=6)
        self.assertAlmostEqual(ho["calibration"], 0.072368, places=6)
        self.assertAlmostEqual(ho["brier_mid"], 0.040254, places=6)
        self.assertAlmostEqual(ho["roi_ask_fee"], 0.064530, places=6)
        self.assertIsNone(ho["t_cal"])

        nfl = self.by_name["cla822_nfl_lead_le5m"]
        te = nfl["by_split"]["test"]
        self.assertEqual((te["posted"], te["games"], te["dates"]), (841, 11, 9))
        self.assertAlmostEqual(te["hit_rate"], 0.926278, places=6)
        self.assertAlmostEqual(te["calibration"], 0.029697, places=6)
        self.assertAlmostEqual(te["brier_mid"], 0.069041, places=6)
        self.assertAlmostEqual(te["t_cal"], 2.169049, places=5)
        self.assertEqual(nfl["verdict"],
                         "UNTESTABLE (train sample below floor)")

        ncaab = self.by_name["cla822_ncaab_lead_5_30m"]
        self.assertEqual(ncaab["verdict"],
                         "KILL (fails train calibration)")
        tr = ncaab["by_split"]["train"]
        self.assertEqual((tr["posted"], tr["games"], tr["dates"]),
                         (344, 193, 82))
        self.assertAlmostEqual(tr["hit_rate"], 0.875, places=6)
        self.assertAlmostEqual(tr["calibration"], 0.006599, places=6)
        self.assertAlmostEqual(tr["brier_mid"], 0.102553, places=6)
        self.assertAlmostEqual(tr["t_cal"], 0.296252, places=5)

        wide = self.by_name["cla822_ncaab_width_gt3c"]
        self.assertEqual(wide["verdict"],
                         "KILL (fails train calibration)")
        wtr = wide["by_split"]["train"]
        self.assertEqual((wtr["posted"], wtr["games"], wtr["dates"]),
                         (310, 286, 44))
        self.assertAlmostEqual(wtr["hit_rate"], 0.790323, places=6)
        self.assertAlmostEqual(wtr["mean_mid"], 0.766790, places=6)
        self.assertAlmostEqual(wtr["mean_ask"], 0.885774, places=6)
        self.assertAlmostEqual(wtr["mean_width"], 0.237968, places=6)
        self.assertAlmostEqual(wtr["calibration"], 0.023532, places=6)
        self.assertAlmostEqual(wtr["brier_mid"], 0.162433, places=6)
        self.assertAlmostEqual(wtr["roi_ask_fee"], -0.114772, places=6)
        self.assertAlmostEqual(wtr["t_cal"], 0.934964, places=5)

        ncaaf_time = self.by_name["cla822_ncaaf_lead_30_120m"]
        self.assertEqual(ncaaf_time["verdict"],
                         "NO NOMINATION (holdout empty)")
        ftr = ncaaf_time["by_split"]["train"]
        self.assertEqual((ftr["posted"], ftr["games"], ftr["dates"]),
                         (390, 274, 15))
        self.assertAlmostEqual(ftr["calibration"], 0.035538, places=6)
        self.assertAlmostEqual(ftr["brier_mid"], 0.075081, places=6)
        self.assertAlmostEqual(ftr["t_cal"], 2.223432, places=5)
        self.assertAlmostEqual(ncaaf_time["by_split"]["test"]["t_cal"],
                               0.734817, places=5)

        ncaaf_wide = self.by_name["cla822_ncaaf_width_gt3c"]
        self.assertEqual(ncaaf_wide["verdict"],
                         "UNTESTABLE (train sample below floor)")
        fw = ncaaf_wide["by_split"]["train"]
        self.assertEqual((fw["posted"], fw["games"], fw["dates"]),
                         (101, 71, 8))
        self.assertAlmostEqual(fw["mean_mid"], 0.770446, places=6)
        self.assertAlmostEqual(fw["mean_ask"], 0.903465, places=6)
        self.assertAlmostEqual(fw["mean_width"], 0.266040, places=6)
        self.assertAlmostEqual(fw["calibration"], 0.081040, places=6)
        self.assertAlmostEqual(fw["roi_ask_fee"], -0.063806, places=6)
        self.assertAlmostEqual(fw["brier_mid"], 0.109327, places=6)
        self.assertAlmostEqual(fw["t_cal"], 3.285594, places=5)

        # Recompute a timing rule directly from retained rows and match ledger.
        sr = [r for r in self.rows if r["sport"] == "NCAAB"
              and analyze.rows_for_split([r], "train")
              and analyze.timing_bucket(r["mins"]) == "5_30m"]
        re = analyze.leg_stats(sr)
        row = next(r for r in self.ledger
                   if r["rule_name"] == "cla822_ncaab_lead_5_30m"
                   and r["split"] == "train")
        self.assertEqual(re["posted"], int(row["posted"]))
        self.assertAlmostEqual(re["calibration"],
                               float(row["calibration_hit_minus_mid"]),
                               places=6)
        self.assertAlmostEqual(re["brier_mid"], float(row["brier_mid"]),
                               places=6)

    def test_pair_dependence_and_slip_results(self):
        nba_team = self.by_name[
            "cla822_nba_pair_same_team_diff_player_same_side"]
        ho = nba_team["by_split"]["holdout"]
        self.assertEqual((ho["posted"], ho["games"], ho["dates"]),
                         (39206, 109, 17))
        self.assertAlmostEqual(ho["joint_misses"], 437.0, places=6)
        self.assertAlmostEqual(ho["expected_misses"], 488.681550, places=5)
        self.assertAlmostEqual(ho["pair_r"], 0.894243, places=6)
        self.assertAlmostEqual(ho["pair_r_se"], 0.077800, places=6)
        self.assertAlmostEqual(ho["pair_rho"], -0.001273, places=6)
        self.assertAlmostEqual(ho["pair_rho_se"], 0.004423, places=6)
        self.assertEqual(nba_team["pair_label"],
                         "K-F4 CONSISTENT (rho within +/-0.03)")

        nba_same = self.by_name[
            "cla822_nba_pair_same_player_diff_stat_same_side"]["by_split"][
            "holdout"]
        self.assertEqual((nba_same["posted"], nba_same["games"],
                          nba_same["dates"]), (5513, 109, 17))
        self.assertAlmostEqual(nba_same["pair_r"], 1.916255, places=6)
        self.assertAlmostEqual(nba_same["pair_rho"], 0.136710, places=6)
        self.assertAlmostEqual(nba_same["pair_rho_se"], 0.020252, places=6)
        nba_nested = self.by_name[
            "cla822_nba_pair_same_player_nested_same_stat_same_side"][
            "by_split"]["holdout"]
        self.assertEqual((nba_nested["posted"], nba_nested["games"]),
                         (108, 68))
        self.assertAlmostEqual(nba_nested["pair_rho"], 0.455157, places=6)
        self.assertAlmostEqual(nba_nested["pair_rho_se"], 0.167077, places=6)

        nfl_team = self.by_name[
            "cla822_nfl_pair_same_team_diff_player_same_side"]
        self.assertEqual(nfl_team["pair_label"],
                         "K-F4 CONSISTENT (rho within +/-0.03)")
        nfl_test = nfl_team["by_split"]["test"]
        self.assertEqual((nfl_test["posted"], nfl_test["games"],
                          nfl_test["dates"]), (6853, 63, 27))
        self.assertAlmostEqual(nfl_test["pair_rho"], 0.013853, places=6)
        self.assertAlmostEqual(nfl_test["pair_rho_se"], 0.012222, places=6)
        nfl_nested = self.by_name[
            "cla822_nfl_pair_same_player_nested_same_stat_same_side"][
            "by_split"]["test"]
        self.assertEqual((nfl_nested["posted"], nfl_nested["games"],
                          nfl_nested["dates"]), (6364, 63, 27))
        self.assertAlmostEqual(nfl_nested["pair_r"], 5.858740, places=6)
        self.assertAlmostEqual(nfl_nested["pair_rho"], 0.548449, places=6)
        self.assertAlmostEqual(nfl_nested["pair_rho_se"], 0.063013, places=6)
        nfl_diff = self.by_name[
            "cla822_nfl_pair_same_player_diff_stat_same_side"]
        self.assertEqual(nfl_diff["pair_label"], "WEAK / INCONCLUSIVE")
        self.assertAlmostEqual(
            nfl_diff["by_split"]["test"]["pair_rho"], -0.095900, places=6)

        nhl_team = self.by_name[
            "cla822_nhl_pair_same_team_diff_player_same_side"]
        self.assertEqual(nhl_team["pair_label"],
                         "K-F1/F4 DEPENDENCE REVIEW")
        nhl_ho = nhl_team["by_split"]["holdout"]
        self.assertEqual((nhl_ho["posted"], nhl_ho["games"], nhl_ho["dates"]),
                         (2682, 99, 14))
        self.assertAlmostEqual(nhl_ho["pair_r"], 2.249263, places=6)
        self.assertAlmostEqual(nhl_ho["pair_rho"], 0.155653, places=6)
        self.assertAlmostEqual(nhl_ho["pair_rho_se"], 0.041757, places=6)
        nhl_cross = self.by_name[
            "cla822_nhl_pair_cross_game_player_same_side"]
        self.assertEqual(nhl_cross["pair_label"],
                         "PLACEBO DEPENDENCE REVIEW")
        self.assertAlmostEqual(
            nhl_cross["by_split"]["holdout"]["pair_rho"], -0.095096,
            places=6)

        nba_slip = self.by_name["cla822_nba_dabble16_full"]["by_split"]
        self.assertEqual(nba_slip["test"]["posted"], 16)
        self.assertAlmostEqual(nba_slip["test"]["hit_rate"], 0.25, places=6)
        self.assertAlmostEqual(nba_slip["test"]["mean_mid"], 0.373135,
                               places=6)
        self.assertAlmostEqual(nba_slip["test"]["brier_mid"], 0.202483,
                               places=6)
        ncaab_tight = self.by_name[
            "cla822_ncaab_dabble16_width_le3c"]["by_split"]
        self.assertEqual(ncaab_tight["train"]["posted"], 12)
        self.assertAlmostEqual(ncaab_tight["train"]["hit_rate"], 0.416667,
                               places=6)
        self.assertAlmostEqual(ncaab_tight["train"]["calibration"],
                               0.204320, places=6)
        self.assertAlmostEqual(ncaab_tight["train"]["brier_mid"], 0.277701,
                               places=6)
        self.assertAlmostEqual(ncaab_tight["test"]["calibration"],
                               0.002910, places=6)
        self.assertAlmostEqual(ncaab_tight["holdout"]["calibration"],
                               -0.140927, places=6)

    def test_multiplier_worked_examples(self):
        mult = self.summary["multiplier_diagnostics"]
        self.assertEqual(mult["required_legs_by_avg_ask"]["0.90"],
                         {"100": 44, "250": 53, "500": 59, "1000": 66})
        self.assertAlmostEqual(
            mult["max_gross_multiple_at_35_legs"]["0.92"], 18.5108,
            places=4)
        ex = mult["worked_examples"]["live_ticket_30leg_85c"]
        self.assertEqual(ex["legs"], 30)
        self.assertAlmostEqual(ex["gross_multiple"], 131.0486, places=4)
        self.assertAlmostEqual(ex["stake_usd"], 2.5, places=2)
        self.assertAlmostEqual(
            ex["realized_by_live_share"]["0.0"]["realized_multiple"],
            89.8631, places=3)
        self.assertAlmostEqual(
            ex["realized_by_live_share"]["0.5"]["realized_multiple"],
            59.6973, places=3)
        self.assertAlmostEqual(
            ex["realized_by_live_share"]["1.0"]["realized_multiple"],
            39.6578, places=3)
        self.assertAlmostEqual(
            ex["realized_by_live_share"]["0.0"]["expected_return_usd"],
            1.7143, places=3)
        mix = mult["worked_examples"]["kalshi_100x_mix"]
        self.assertAlmostEqual(mix["gross_multiple"], 116.2713, places=4)
        self.assertAlmostEqual(
            mix["realized_by_live_share"]["0.0"]["realized_multiple"],
            78.9017, places=3)
        self.assertAlmostEqual(
            mix["realized_by_live_share"]["0.0"]["expected_return_usd"],
            2.0723, places=3)
        mix2 = mult["worked_examples"]["kalshi_250x_mix"]
        self.assertAlmostEqual(mix2["gross_multiple"], 258.224, places=3)
        self.assertAlmostEqual(
            mix2["realized_by_live_share"]["0.0"]["realized_multiple"],
            164.96, places=2)

    def test_report_first_line_and_required_content(self):
        expected_files = {"analyze.py", "test_analyze.py", "report.md",
                          "variant_ledger.csv"}
        self.assertEqual({p.name for p in HERE.iterdir()}, expected_files)
        for name in expected_files:
            raw = (HERE / name).read_bytes()
            self.assertNotIn(b"\r", raw, msg=name)
        text = (HERE / "report.md").read_text(encoding="utf-8")
        self.assertEqual(
            text.splitlines()[0],
            "historical results can only KILL an idea or NOMINATE it for a "
            "forward paper test. Nothing goes live without Blaine's approval.")
        needles = (
            "NO NOMINATION", "CLA-822", "CLA-777", "CLA-728",
            analyze.SHA, "50,022", "13,615", "5,910", "2,203", "17,478",
            "10,816", "4,299", "4,378", "V4300-V4378", "Protected Picks",
            "*PROT", "96c", "Dabble", "exactly 16", "auto cash-out", "$50",
            "$25", "100x", "250x", "500x", "1000x", "t ≥ 3", "worked example",
            "schema", "promotion", "calibration", "Brier", "independence",
            "steam", "width", "in-play", "live_share",
        )
        for needle in needles:
            self.assertIn(needle, text, msg=needle)


if __name__ == "__main__":
    unittest.main()
