"""Tests for CLA-836 failure-mode and post-mortem follow-through."""

import csv
import math
import unittest
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import analyze  # noqa: E402


def make_row(**overrides):
    row = {
        "date": "2026-10-10", "sport": "NBA",
        "game": "NBA:26OCT10AAABBB", "player": "", "team": "AAA",
        "stat_family": "Total", "leg_type": "game_total",
        "kalshi_ticker": "KXNBATOTAL-26OCT10AAABBB-210",
        "side": "yes", "bid": 0.88, "ask": 0.90,
        "quote_minutes_before_start": 30.0, "mins": 30.0,
        "outcome_hit": "1", "hit": 1,
    }
    row.update(overrides)
    row.setdefault("mid", (row["bid"] + row["ask"]) / 2.0)
    row.setdefault("width", row["ask"] - row["bid"])
    return row


class Cla836Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.data = analyze.load_data()
        cls.prior = analyze.prior_variant_counts()
        cls.built = analyze.build_variants(cls.rows)
        cls.summary = analyze.audit(cls.rows, cls.data, cls.built)
        cls.ledger = analyze.ledger_rows(cls.rows, cls.built)
        cls.by_name = dict(cls.summary["variant_stats"])

    def test_checksum_strict_sport_isolation_and_reference_inputs(self):
        a = self.data
        self.assertTrue(a["sha256_verified"])
        self.assertEqual(a["source_sha256_expected"], analyze.SHA)
        self.assertEqual(a["source_sha256_observed"], analyze.SHA)
        self.assertEqual(
            analyze.SHA,
            "1c2ae1c77fc68815651d1cb57133ef42b8ee41e9ae0ece7c909fb7845d5dca28")
        self.assertEqual(a["total_raw_rows"], 50022)
        self.assertEqual(a["retained_rows_total"], 50022)
        for key in ("excluded_non_core_rows", "excluded_date_after_cap_rows",
                    "excluded_invalid_outcome_rows",
                    "excluded_non_pregame_rows",
                    "excluded_ask_out_of_band_rows",
                    "excluded_duplicate_ticker_side_rows"):
            self.assertEqual(a[key], 0)
        expected = {
            "NBA": (13615, {"train": 0, "test": 4657, "holdout": 8958}, 6105),
            "NFL": (5910, {"train": 402, "test": 5005, "holdout": 503}, 5407),
            "NHL": (2203, {"train": 0, "test": 702, "holdout": 1501}, 1059),
            "NCAAB": (17478, {"train": 2004, "test": 9644, "holdout": 5830}, 0),
            "NCAAF": (10816, {"train": 523, "test": 10293, "holdout": 0}, 0),
            "MLB": (0, {"train": 0, "test": 0, "holdout": 0}, 0),
        }
        for sport, (n, splits, players) in expected.items():
            sa = a["per_sport"][sport]
            self.assertEqual(sa["raw_rows"], n)
            self.assertEqual(sa["retained_rows"], n)
            self.assertEqual(sa["retained_by_split"], splits)
            self.assertEqual(sa["player_rows"], players)
            self.assertEqual(sa["mismatched_ticker_rows"], 0)
            self.assertEqual(sa["prot_suffix_rows"], 0)
            self.assertEqual(sa["live_phase_rows"], 0)
            self.assertEqual(sa["steam_rows"], 0)
            self.assertEqual(sa["sharp_quote_rows"], 0)
        self.assertEqual(a["per_sport"]["NBA"]["ticker_token_counts"], {
            "3PT": 1593, "AST": 1213, "GAME": 6, "PTS": 1530,
            "REB": 1769, "SPREAD": 3340, "TOTAL": 4164})
        self.assertEqual(a["per_sport"]["NFL"]["ticker_token_counts"], {
            "GAME": 5, "PASSYDS": 391, "REC": 1642, "RECYDS": 2260,
            "RSHYDS": 1114, "SPREAD": 295, "TOTAL": 203})
        self.assertEqual(a["per_sport"]["NHL"]["ticker_token_counts"],
                         {"PTS": 1059, "SPREAD": 320, "TOTAL": 824})
        self.assertEqual(a["per_sport"]["NCAAB"]["ticker_token_counts"],
                         {"GAME": 2194, "SPREAD": 5466, "TOTAL": 9818})
        self.assertEqual(a["per_sport"]["NCAAF"]["ticker_token_counts"],
                         {"GAME": 433, "SPREAD": 6030, "TOTAL": 4353})
        self.assertTrue(all(r["sport"] in analyze.CORE_SPORTS
                            for r in self.rows))
        self.assertTrue(all(r["date"] <= "2026-12-26" for r in self.rows))
        self.assertTrue(all(r["mins"] > 0 for r in self.rows))
        self.assertTrue(all(0.85 - 1e-9 <= r["ask"] <= 0.95 + 1e-9
                            for r in self.rows))
        for sport in analyze.CORE_SPORTS:
            prefix = analyze.SPORT_TICKERS[sport][0]
            self.assertTrue(all(r["kalshi_ticker"].startswith(prefix)
                                for r in self.rows if r["sport"] == sport))
        self.assertEqual(self.summary["reference_inputs_present"], {
            "research/claude_architect/reports/"
            "cla-796_implementation_prototype_findings.md": False,
            "research/claude_handoff/real_tickets_export.csv": False,
            "research/claude_handoff/real_ticket_legs_export.csv": False,
        })

    def test_ticker_tokens_and_splits(self):
        for sport, (prefix, tokens) in analyze.SPORT_TICKERS.items():
            for token in tokens:
                self.assertEqual(
                    analyze.ticker_token(sport, prefix + token + "-x"), token)
            self.assertIsNone(analyze.ticker_token(sport, prefix + "BAD-x"))
            self.assertIsNone(analyze.ticker_token(sport, "KXNOPE" + tokens[0]))
            self.assertIsNone(analyze.ticker_token(sport, None))
        self.assertEqual(analyze.split_for_date("2026-09-30"), "train")
        self.assertEqual(analyze.split_for_date("2026-10-01"), "test")
        self.assertEqual(analyze.split_for_date("2026-11-30"), "test")
        self.assertEqual(analyze.split_for_date("2026-12-01"), "holdout")
        self.assertEqual(analyze.split_for_date("2026-12-26"), "holdout")
        self.assertIsNone(analyze.split_for_date("2026-12-27"))

    def test_fee_statistics_and_cluster_se(self):
        self.assertAlmostEqual(analyze.fee(0.90), 0.0063, places=12)
        self.assertAlmostEqual(analyze.fee(0.85), 0.008925, places=12)
        row = make_row(ask=0.90, bid=0.88, hit=1)
        s = analyze.leg_stats([row])
        self.assertEqual((s["posted"], s["games"], s["dates"]), (1, 1, 1))
        self.assertAlmostEqual(s["hit_rate"], 1.0, places=12)
        self.assertAlmostEqual(s["mean_mid"], 0.89, places=12)
        self.assertAlmostEqual(s["calibration"], 0.11, places=12)
        self.assertAlmostEqual(s["brier_mid"], 0.0121, places=12)
        self.assertAlmostEqual(
            s["roi_ask_fee"],
            (1.0 - 0.90 - analyze.fee(0.90))
            / (0.90 + analyze.fee(0.90)), places=12)
        self.assertAlmostEqual(s["profit_per_posted"],
                               1.0 - 0.90 - analyze.fee(0.90), places=12)
        self.assertIsNone(s["se_used"])
        self.assertEqual(analyze.leg_stats([])["posted"], 0)
        se, groups = analyze.cluster_mean_se([1.0, 0.0, 1.0, 0.0],
                                             ["a", "a", "b", "b"])
        self.assertEqual(groups, 2)
        self.assertIsNotNone(se)
        self.assertIsNone(analyze.cluster_mean_se([0.1], ["a"])[0])

    def test_ticket_dabble_and_paired_counterfactual(self):
        rows = [
            make_row(game="g1", kalshi_ticker="KXNBATOTAL-g1",
                     bid=0.92, ask=0.94, hit=1),
            make_row(game="g2", kalshi_ticker="KXNBATOTAL-g2",
                     bid=0.91, ask=0.93, hit=0),
            make_row(game="g3", kalshi_ticker="KXNBATOTAL-g3",
                     bid=0.90, ask=0.92, hit=1),
            make_row(game="g4", kalshi_ticker="KXNBATOTAL-g4",
                     bid=0.89, ask=0.91, hit=1),
            make_row(game="g4", kalshi_ticker="KXNBATOTAL-g4b",
                     bid=0.88, ask=0.90, hit=1),
        ]
        ticket = analyze.build_ticket(rows, size=4, max_per_game=1)
        self.assertIsNotNone(ticket)
        self.assertEqual(len(ticket["legs"]), 4)
        self.assertEqual(ticket["games"], 4)
        self.assertEqual(ticket["won"], 0)
        self.assertAlmostEqual(ticket["predicted"],
                               0.93 * 0.92 * 0.91 * 0.90, places=12)
        gated = [r for r in rows if r["ask"] >= 0.90 - 1e-9]
        cf = analyze.paired_ticket_counterfactual(rows, gated, "test")
        self.assertEqual(cf["paired_ticket_dates"], 1)
        self.assertEqual(cf["ticket_hit_delta_pp"], 0.0)
        # Build a clean exact-16 slip from two legs per game over 8 games.
        slip_rows = []
        for g in range(8):
            for k in range(2):
                slip_rows.append(make_row(
                    game="g%d" % g, player="p%d_%d" % (g, k),
                    stat_family="PTS", leg_type="player_yes",
                    side="yes", kalshi_ticker="KXNBAPTS-g%d-p%d" % (g, k),
                    ask=0.94, bid=0.92, mins=30.0, hit=1))
        slip = analyze.build_dabble16(slip_rows)
        self.assertIsNotNone(slip)
        self.assertEqual(len(slip["legs"]), 16)
        self.assertEqual(slip["won"], 1)
        bad_rows = [dict(r, ask=0.89) for r in slip_rows]
        self.assertIsNone(analyze.build_dabble16(bad_rows))
        self.assertEqual(analyze.ticket_stats([slip])["posted"], 1)

    def test_prebet_guard_and_postmortem_prototype(self):
        def leg(**overrides):
            item = {
                "sport": "NBA", "ticker": "KXNBAPTS-g1-P1-25-*PROT",
                "side": "yes", "leg_type": "player_yes", "is_player_prop": True,
                "player": "P1", "team": "AAA", "game": "g1",
                "stat_family": "PTS", "ask": 0.97, "bid": 0.95, "width": 0.02,
            }
            item.update(overrides)
            return item

        payload = {
            "sport": "NBA", "platform": "kalshi", "stake_usd": 5.0,
            "protected_picks_enabled": True, "auto_cashout_off": True,
            "legs": [leg()],
        }
        self.assertEqual(analyze.guard_pre_bet(payload), [])
        bad = dict(payload, protected_picks_enabled=False,
                   auto_cashout_off=False, stake_usd=float("nan"),
                   legs=[leg(ticker="KXNBAPTS-g1-P1-25", ask=0.95, width=0.10),
                         leg(ticker="KXNBAPTS-g1-P1-25-*PROT",
                             side="no", game="g1"),
                         leg(ticker="KXNBAPTS-g2-P1-25-*PROT",
                             game="g2")])
        vetoes = analyze.guard_pre_bet(bad)
        for code in ("VETO_PROTECTED_PICKS_DISABLED",
                     "VETO_AUTO_CASHOUT_MUST_BE_OFF",
                     "VETO_INVALID_USD_STAKE", "VETO_MISSING_PROT_SUFFIX",
                     "VETO_PROT_YES_UNDER_96", "VETO_PLAYER_NO_CEILING_LIVE",
                     "VETO_DUPLICATE_PLAYER", "VETO_MAX_WIDTH"):
            self.assertIn(code, vetoes)
        dabble = dict(payload, platform="dabble", legs=[leg()] * 15)
        self.assertIn("VETO_DABBLE_NOT_16", analyze.guard_pre_bet(dabble))
        graded = analyze.grade_postmortem(
            {"outcome_hit": 1, "mid": 0.90, "cash_out": 999})
        self.assertTrue(graded["graded"])
        self.assertAlmostEqual(graded["brier_mid"], 0.01, places=12)
        self.assertAlmostEqual(graded["calibration_hit_minus_mid"], 0.10,
                               places=12)
        self.assertNotIn("cash_out", graded)
        self.assertFalse(analyze.grade_postmortem(
            {"outcome_hit": None, "mid": 0.90})["graded"])

    def test_prior_counts_and_variant_metadata(self):
        p = self.prior
        self.assertEqual(p["prior_global_cumulative"], 4593)
        self.assertEqual(p["prior_sport_counts"], {
            "NBA": 825, "NFL": 1007, "NHL": 907, "NCAAB": 958,
            "NCAAF": 793, "MLB": 35})
        self.assertEqual(len(p["prior_sport_ids"]["NCAAB"]), 958)
        self.assertEqual(len(self.built[1]), 42)
        self.assertEqual([x["variant_id"] for x in self.built[1]],
                         ["V%d" % i for i in range(4594, 4636)])
        names = [x["rule_name"] for x in self.built[1]]
        self.assertEqual(len(names), len(set(names)))
        self.assertFalse(set(names) & set(p["prior_names"]))
        for x in self.built[1]:
            self.assertEqual(x["rule_name"].split("_")[1], x["sport"].lower())
        vc = self.summary["variant_counts"]
        self.assertEqual(vc["new_variants"], 42)
        self.assertEqual(vc["new_by_sport"],
                         {s: 7 for s in analyze.CORE_SPORTS})
        self.assertEqual(vc["new_global_index"], 4635)
        self.assertEqual(vc["cumulative_sport_counts"], {
            "NBA": 832, "NFL": 1014, "NHL": 914, "NCAAB": 965,
            "NCAAF": 800, "MLB": 42})
        self.assertEqual(vc["ledger_rows"], 126)

    def test_variant_results_verdicts_and_ledger(self):
        self.assertEqual(self.summary["verdict_counts"], {
            "UNTESTABLE (train sample below floor)": 17,
            "UNTESTABLE (train ticket sample below floor)": 12,
            "diagnostic only": 6,
            "KILL (fails train ticket counterfactual)": 3,
            "KILL (fails holdout calibration)": 2,
            "KILL (fails train calibration)": 2,
        })

        def cell(name, split):
            return self.by_name[name]["by_split"][split]

        nc = self.by_name["cla836_ncaab_clean_core_ge90"]
        self.assertEqual(nc["verdict"], "KILL (fails train ticket counterfactual)")
        tr = cell("cla836_ncaab_clean_core_ge90", "train")
        st = tr["stats"]
        self.assertEqual((st["posted"], st["games"], st["dates"]),
                         (1035, 599, 120))
        self.assertAlmostEqual(st["hit_rate"], 0.922705, places=6)
        self.assertAlmostEqual(st["mean_mid"], 0.904783, places=6)
        self.assertAlmostEqual(st["mean_ask"], 0.925594, places=6)
        self.assertAlmostEqual(st["calibration"], 0.017923, places=6)
        self.assertAlmostEqual(st["brier_mid"], 0.067530, places=6)
        self.assertAlmostEqual(st["roi_ask_fee"], -0.008264, places=6)
        self.assertAlmostEqual(st["t_cal"], 1.729971, places=6)
        cfl = tr["counterfactual_legs"]
        self.assertEqual((cfl["kept_winners"], cfl["kept_losers"],
                          cfl["removed_winners"], cfl["removed_losers"]),
                         (955, 80, 808, 161))
        self.assertAlmostEqual(cfl["hit_rate_delta_pp"], 4.296480, places=6)
        self.assertAlmostEqual(cfl["roi_delta_pp"], 1.929436, places=6)
        self.assertEqual(tr["counterfactual_tickets"]["ticket_hit_delta_pp"],
                         0.0)
        self.assertAlmostEqual(cell("cla836_ncaab_clean_core_ge90", "test")
                               ["stats"]["calibration"], 0.005065, places=6)
        self.assertAlmostEqual(cell("cla836_ncaab_clean_core_ge90", "holdout")
                               ["stats"]["calibration"], -0.002546, places=6)

        fr = self.by_name["cla836_ncaab_fresh60_narrow3_ge90"]
        self.assertEqual(fr["verdict"],
                         "KILL (fails train ticket counterfactual)")
        tr = cell("cla836_ncaab_fresh60_narrow3_ge90", "train")
        st = tr["stats"]
        self.assertEqual((st["posted"], st["games"], st["dates"]),
                         (925, 509, 117))
        self.assertAlmostEqual(st["hit_rate"], 0.938378, places=6)
        self.assertAlmostEqual(st["mean_mid"], 0.920238, places=6)
        self.assertAlmostEqual(st["calibration"], 0.018141, places=6)
        self.assertAlmostEqual(st["brier_mid"], 0.057981, places=6)
        self.assertAlmostEqual(st["roi_ask_fee"], 0.008035, places=6)
        self.assertAlmostEqual(st["t_cal"], 1.671615, places=6)
        self.assertAlmostEqual(st["t_roi"], 0.689872, places=6)
        cfl = tr["counterfactual_legs"]
        self.assertEqual((cfl["removed_winners"], cfl["removed_losers"]),
                         (895, 184))
        self.assertAlmostEqual(cfl["hit_rate_delta_pp"], 5.863786, places=6)
        self.assertAlmostEqual(cfl["roi_delta_pp"], 3.559336, places=6)
        self.assertEqual(tr["counterfactual_tickets"]["ticket_hit_delta_pp"],
                         0.0)
        self.assertAlmostEqual(cell("cla836_ncaab_fresh60_narrow3_ge90",
                                    "test")["stats"]["calibration"],
                               0.004915, places=6)
        self.assertAlmostEqual(cell("cla836_ncaab_fresh60_narrow3_ge90",
                                    "holdout")["stats"]["calibration"],
                               -0.009218, places=6)

        bo = cell("cla836_ncaab_booster92_one_per_family", "train")
        self.assertEqual(self.by_name[
            "cla836_ncaab_booster92_one_per_family"]["verdict"],
            "UNTESTABLE (train sample below floor)")
        self.assertEqual((bo["stats"]["posted"], bo["stats"]["games"],
                          bo["stats"]["dates"]), (48, 48, 26))
        self.assertAlmostEqual(bo["stats"]["calibration"], 0.034687, places=6)
        self.assertAlmostEqual(bo["stats"]["t_cal"], 0.603647, places=6)
        self.assertAlmostEqual(
            cell("cla836_ncaab_booster92_one_per_family", "test")
            ["counterfactual_tickets"]["ticket_hit_delta_pp"],
            -11.111111, places=6)
        self.assertAlmostEqual(
            cell("cla836_ncaab_booster92_one_per_family", "holdout")
            ["counterfactual_tickets"]["ticket_hit_delta_pp"],
            -15.789474, places=6)

        t4 = self.by_name["cla836_ncaab_ticket4_clean_core_ge90"]
        self.assertEqual(t4["verdict"],
                         "UNTESTABLE (train ticket sample below floor)")
        tr = cell("cla836_ncaab_ticket4_clean_core_ge90", "train")
        self.assertEqual((tr["stats"]["posted"], tr["stats"]["games"],
                          tr["stats"]["dates"]), (62, 248, 62))
        self.assertAlmostEqual(tr["stats"]["hit_rate"], 0.790323, places=6)
        self.assertAlmostEqual(tr["stats"]["mean_mid"], 0.734969, places=6)
        self.assertAlmostEqual(tr["stats"]["calibration"], 0.055354, places=6)
        self.assertAlmostEqual(tr["stats"]["brier_mid"], 0.171302, places=6)
        self.assertAlmostEqual(tr["stats"]["t_cal"], 1.054022, places=6)
        self.assertAlmostEqual(
            cell("cla836_ncaab_ticket4_clean_core_ge90", "test")
            ["stats"]["hit_rate"], 0.814815, places=6)
        self.assertAlmostEqual(
            cell("cla836_ncaab_ticket4_clean_core_ge90", "holdout")
            ["stats"]["calibration"], -0.000014, places=6)

        d16 = self.by_name["cla836_ncaab_dabble16_clean_fresh"]
        self.assertEqual(d16["verdict"],
                         "UNTESTABLE (train ticket sample below floor)")
        tr = cell("cla836_ncaab_dabble16_clean_fresh", "train")
        self.assertEqual(tr["stats"]["posted"], 1)
        self.assertAlmostEqual(tr["stats"]["hit_rate"], 0.0, places=6)
        self.assertAlmostEqual(tr["stats"]["mean_mid"], 0.251666, places=6)
        self.assertAlmostEqual(
            cell("cla836_ncaab_dabble16_clean_fresh", "test")
            ["stats"]["hit_rate"], 0.416667, places=6)
        self.assertAlmostEqual(
            cell("cla836_ncaab_dabble16_clean_fresh", "test")
            ["stats"]["calibration"], 0.063059, places=6)
        self.assertAlmostEqual(
            cell("cla836_ncaab_dabble16_clean_fresh", "holdout")
            ["stats"]["calibration"], -0.140405, places=6)

        self.assertEqual(self.by_name[
            "cla836_ncaaf_clean_core_ge90"]["verdict"],
            "KILL (fails holdout calibration)")
        self.assertEqual(self.by_name[
            "cla836_ncaaf_fresh60_narrow3_ge90"]["verdict"],
            "KILL (fails train calibration)")
        self.assertEqual(self.by_name[
            "cla836_ncaaf_booster92_one_per_family"]["verdict"],
            "KILL (fails train calibration)")
        self.assertAlmostEqual(
            cell("cla836_ncaaf_clean_core_ge90", "train")
            ["stats"]["t_cal"], 2.783094, places=6)
        self.assertAlmostEqual(
            cell("cla836_ncaaf_fresh60_narrow3_ge90", "train")
            ["stats"]["t_cal"], 1.211723, places=6)
        self.assertAlmostEqual(
            cell("cla836_ncaaf_booster92_one_per_family", "train")
            ["stats"]["t_cal"], 1.462270, places=6)

        self.assertEqual(self.by_name["cla836_mlb_clean_core_ge90"]["verdict"],
                         "UNTESTABLE (train sample below floor)")
        self.assertEqual(self.by_name["cla836_nba_star_floor93_core90"]
                         ["by_split"]["train"]["stats"]["posted"], 0)

        # Pair diagnostics at the stricter >=92c threshold.
        p = cell("cla836_nba_pair_booster92_cross_game", "test")
        self.assertEqual((p["stats"]["posted"], p["stats"]["games"],
                          p["stats"]["dates"]), (727, 247, 32))
        self.assertAlmostEqual(p["stats"]["pair_r"], 1.156342, places=6)
        self.assertAlmostEqual(p["stats"]["pair_rho"], -0.006972, places=6)
        self.assertEqual(p["pair_label"], "CROSS-GAME BOOSTER NEAR INDEPENDENT")
        h = cell("cla836_nba_pair_booster92_cross_game", "holdout")
        self.assertAlmostEqual(h["stats"]["pair_rho"], 0.093618, places=6)
        self.assertEqual(h["pair_label"], "POSITIVE BOOSTER DEPENDENCE REVIEW")
        nhl = cell("cla836_nhl_pair_booster92_cross_game", "test")
        self.assertEqual(nhl["pair_label"], "NEGATIVE CORRELATION (CONSERVATIVE)")
        self.assertAlmostEqual(nhl["stats"]["pair_rho"], -0.069462, places=6)
        ncaab = cell("cla836_ncaab_pair_booster92_cross_game", "test")
        self.assertEqual((ncaab["stats"]["posted"], ncaab["stats"]["games"],
                          ncaab["stats"]["dates"]), (3008, 1157, 27))
        self.assertAlmostEqual(ncaab["stats"]["pair_r"], 0.939385, places=6)
        self.assertAlmostEqual(ncaab["stats"]["pair_rho"], -0.010101, places=6)
        self.assertEqual(ncaab["pair_label"],
                         "CROSS-GAME BOOSTER NEAR INDEPENDENT")
        self.assertEqual(cell("cla836_ncaab_pair_booster92_cross_game",
                              "holdout")["pair_label"],
                         "CROSS-GAME BOOSTER NEAR INDEPENDENT")
        ncaf = cell("cla836_ncaaf_pair_booster92_cross_game", "test")
        self.assertEqual(ncaf["pair_label"],
                         "CROSS-GAME BOOSTER NEAR INDEPENDENT")
        self.assertAlmostEqual(ncaf["stats"]["pair_rho"], -0.007829, places=6)

        on_disk_path = HERE / "variant_ledger.csv"
        self.assertTrue(on_disk_path.is_file())
        with open(on_disk_path, newline="") as handle:
            on_disk = list(csv.DictReader(handle))
        expected = [{k: str(v) for k, v in row.items()}
                    for row in self.ledger]
        self.assertEqual(on_disk, expected)
        self.assertEqual(list(on_disk[0].keys()), analyze.VARIANT_FIELDS)
        self.assertEqual(len(on_disk), 126)
        self.assertEqual(len({r["variant_id"] for r in on_disk}), 42)
        self.assertEqual({r["sports"] for r in on_disk},
                         set(analyze.CORE_SPORTS))

    def test_protected_right_tail_ladder_and_schema(self):
        ps = self.summary["protected_star_audit"]
        self.assertEqual(ps["NBA"]["train"]["player_yes_rows"], 0)
        self.assertEqual(ps["NBA"]["holdout"]["player_yes_rows"], 2048)
        self.assertEqual(ps["NBA"]["holdout"]["below_93_n"], 1665)
        self.assertEqual(ps["NBA"]["holdout"]["below_93_winners"], 1481)
        self.assertEqual(ps["NBA"]["holdout"]["below_93_losers"], 184)
        self.assertEqual(ps["NBA"]["holdout"]["ge93_n"], 383)
        self.assertAlmostEqual(ps["NBA"]["holdout"]["ge93_hit_rate"],
                               0.913838, places=6)
        self.assertEqual(ps["NFL"]["train"]["player_yes_rows"], 33)
        self.assertEqual(ps["NFL"]["test"]["ge93_n"], 24)
        self.assertEqual(ps["NFL"]["test"]["below_93_winners"], 465)
        self.assertEqual(ps["NFL"]["test"]["below_93_losers"], 49)
        self.assertEqual(ps["NCAAB"]["train"]["player_yes_rows"], 0)
        self.assertEqual(ps["NCAAF"]["train"]["player_yes_rows"], 0)
        for sport in analyze.CORE_SPORTS:
            for split in ("train", "test", "holdout"):
                self.assertEqual(ps[sport][split]["prot_suffix_rows"], 0)
        rt = self.summary["right_tail_audit"]
        self.assertEqual(rt["NCAAB"]["train"]["rows_lt90"], 969)
        self.assertEqual(rt["NCAAB"]["train"]["winners_lt90"], 808)
        self.assertEqual(rt["NCAAB"]["train"]["losers_lt90"], 161)
        self.assertAlmostEqual(rt["NCAAB"]["train"]["hit_rate_lt90"],
                               0.833849, places=6)
        self.assertEqual(rt["NCAAB"]["test"]["rows_lt90"], 3607)
        self.assertEqual(rt["NCAAB"]["holdout"]["rows_lt90"], 2168)
        self.assertEqual(rt["NBA"]["test"]["rows_lt90"], 1684)
        self.assertEqual(rt["NCAAF"]["train"]["rows_lt90"], 189)
        ladder = self.summary["ladder_clean_core"]
        self.assertEqual(ladder["NCAAB"]["test"]["median_legs"], 35)
        self.assertAlmostEqual(ladder["NCAAB"]["test"]["max_max_mult"],
                               39.95, places=3)
        self.assertEqual(ladder["NCAAB"]["test"]["dates_reaching_100x"], 0)
        self.assertAlmostEqual(ladder["NBA"]["holdout"]["max_max_mult"],
                               39.95, places=3)
        self.assertAlmostEqual(ladder["NFL"]["all"]["max_max_mult"],
                               12.014, places=3)
        self.assertAlmostEqual(ladder["NHL"]["all"]["max_max_mult"],
                               5.102, places=3)
        self.assertAlmostEqual(ladder["NCAAF"]["all"]["max_max_mult"],
                               39.95, places=3)
        self.assertEqual(ladder["MLB"]["all"]["dates_with_candidates"], 0)
        for sport in analyze.CORE_SPORTS:
            for split in ("train", "test", "holdout", "all"):
                self.assertEqual(
                    ladder[sport][split]["dates_reaching_100x"], 0)
        schema = self.summary["shadow_schema_fields"]
        self.assertEqual(schema, list(analyze.SHADOW_SCHEMA_FIELDS))
        for field in ("protected_picks_enabled", "auto_cashout_off",
                      "ticket_counterfactual", "postmortem", "action"):
            self.assertIn(field, schema)

    def test_report_contract(self):
        text = (HERE / "report.md").read_text(encoding="utf-8")
        first = ("historical results can only KILL an idea or NOMINATE it "
                 "for a forward paper test. Nothing goes live without "
                 "Blaine's approval.")
        self.assertEqual(text.splitlines()[0], first)
        self.assertNotIn("\r", text)
        self.assertTrue(text.endswith("\n"))
        for needle in ("NO NOMINATION", "V4594-V4635", "two-sided",
                       "missed legs", "Dabble", "Protected Picks",
                       "t-stat >= 3", "reference inputs", "real_tickets_export"):
            self.assertIn(needle, text)
        files = {p.name for p in HERE.iterdir() if p.is_file()}
        self.assertEqual(files, {"analyze.py", "test_analyze.py", "report.md",
                                 "variant_ledger.csv"})
        self.assertFalse(math.isnan(
            self.summary["variant_counts"]["new_variants"]))


if __name__ == "__main__":
    unittest.main()
