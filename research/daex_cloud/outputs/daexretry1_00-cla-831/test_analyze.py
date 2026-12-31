#!/usr/bin/env python3
"""Tests for CLA-831 failure-mode/postmortem prototype."""
from __future__ import annotations

import copy
import csv
import math
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import analyze  # noqa: E402

_CACHE = {}


def get_data():
    if not _CACHE:
        path = analyze.locate_dataset()
        rows, audit = analyze.load_rows(path)
        _CACHE.update(rows=rows, audit=audit,
                      base=[r for r in rows if r["base_eligible"]])
    return _CACHE["rows"], _CACHE["base"], _CACHE["audit"]


def make_raw(**kw):
    raw = {
        "date": "2026-11-01",
        "sport": "NCAAB",
        "game": "NCAAB:26NOV01TEST",
        "player": "",
        "team": "",
        "stat_family": "Spread",
        "leg_type": "game_team",
        "kalshi_ticker": "KXNCAAMBSPREAD-26NOV01TEST-TEAM1",
        "side": "no",
        "bid": "0.90",
        "ask": "0.94",
        "quote_minutes_before_start": "60",
        "outcome_hit": "1",
    }
    raw.update(kw)
    return raw


def make_row(rid=0, **kw):
    return analyze.prepare_row(make_raw(**kw), rid)


def make_prop_legs(n, *, sport="NBA", date="2026-12-10", start=0, ask="0.94"):
    legs = []
    for i in range(start, start + n):
        legs.append(make_row(
            i,
            date=date,
            sport=sport,
            game=f"{sport}:26DEC10G{i // 2}",
            player=f"{sport}P{i}",
            team="TST",
            stat_family="3PM",
            leg_type="player_no",
            kalshi_ticker=f"KX{sport}3PT-26DEC10G{i // 2}-P{i}-1",
            side="no",
            bid=f"{float(ask) - 0.01:.2f}",
            ask=ask,
            quote_minutes_before_start="20",
            outcome_hit="1",
        ))
    return legs


def fixture(**kw):
    now = 1_000_000.0
    rec = {
        "sport": "NBA",
        "cls": "PROT_FLOOR_YES",
        "v21_action": "PASS",
        "live_ticket": True,
        "now": now,
        "tip_sched": now + 3600,
        "tip_espn": now + 3600,
        "tip_oddsapi": now + 3600,
        "tip_occ": None,
        "start_source": "odds_api_commence",
        "ask_build": 0.97,
        "ask_submit": 0.97,
        "bid_submit": 0.90,
        "quote_age_s": 0,
        "reprice_n": 0,
        "hold_started": None,
        "own_status": "Active",
        "inj_snap_ts": now - 60,
        "sharp_change_ts": now - 60,
        "first_wave_price": None,
    }
    rec.update(kw)
    return rec


class TestDataAndScope(unittest.TestCase):
    def test_dataset_hash_scope_exclusions(self):
        rows, base, audit = get_data()
        self.assertEqual(audit["sha256"], analyze.EXPECTED_SHA256)
        self.assertEqual(audit["raw_rows"], 50022)
        self.assertEqual(audit["base_eligible_rows"], 47391)
        self.assertEqual(audit["min_date"], "2025-11-03")
        self.assertEqual(audit["max_date"], "2026-12-26")
        self.assertEqual(audit["out_of_core_sport"], 0)
        self.assertEqual(audit["after_cutoff"], 0)
        self.assertEqual(audit["ticker_sport_mismatch"], 0)
        self.assertEqual(audit["yes_props_missing_prot"], 2620)
        self.assertEqual(audit["all_prot_tickers"], 0)
        self.assertEqual(audit["one_sided_quotes"], 11)
        self.assertEqual(audit["conflicting_ticker_pairs"], 16)
        self.assertEqual(audit["conflicting_ticker_rows"], 32)
        self.assertEqual(audit["ask_outside_85_95"], 0)
        self.assertEqual(audit["duplicate_full_ids"], 0)
        self.assertEqual(set(audit["sports"]), {"NBA", "NFL", "NHL", "NCAAB", "NCAAF"})
        self.assertEqual(sum(1 for r in base if r["sport"] == "MLB"), 0)
        self.assertEqual(sum(1 for r in base if r["leg_type"] == "player_yes"), 0)
        self.assertEqual(audit["yes_props_by_sport"], {"NBA": 2048, "NFL": 571, "NHL": 1})
        self.assertEqual(audit["yes_props_by_split"], {"train": 33, "test": 538, "holdout": 2049})

    def test_split_boundaries_and_cutoff(self):
        self.assertEqual(analyze.split_for_date("2026-09-30"), "train")
        self.assertEqual(analyze.split_for_date("2026-10-01"), "test")
        self.assertEqual(analyze.split_for_date("2026-11-30"), "test")
        self.assertEqual(analyze.split_for_date("2026-12-01"), "holdout")
        self.assertEqual(analyze.split_for_date("2026-12-26"), "holdout")
        r = make_row(date="2026-12-27")
        self.assertFalse(r["base_eligible"])
        audit = analyze.prebet_audit(r)
        self.assertEqual(audit["action"], "DROP")
        self.assertIn("date_after_cutoff", audit["reasons"])

    def test_core_sport_ticker_match_and_fee(self):
        self.assertIn("MLB", analyze.CORE_SPORTS)
        self.assertTrue(analyze.ticker_matches_sport("NBA", "KXNBATOTAL-X-1"))
        self.assertFalse(analyze.ticker_matches_sport("NBA", "KXNFLTOTAL-X-1"))
        bad = make_row(sport="NBA", kalshi_ticker="KXNFLTOTAL-X-1")
        self.assertFalse(bad["base_eligible"])
        self.assertIn("ticker_sport_mismatch", analyze.prebet_audit(bad)["reasons"])
        self.assertAlmostEqual(analyze.fee_dollars(0.90), 0.0063)
        self.assertAlmostEqual(analyze.leg_profit(1.0, 0.90), 0.0937)
        self.assertAlmostEqual(analyze.leg_profit(0.0, 0.90), -0.9063)
        for bad_price in (0.0, 1.0, -0.1, 1.2):
            with self.assertRaises(ValueError):
                analyze.fee_dollars(bad_price)


class TestCLA804DefectFixtures(unittest.TestCase):
    def test_d1_class_name_canonicalization(self):
        self.assertEqual(analyze.canon_class("PROT_YES_96"), "PROT_YES")
        self.assertEqual(analyze.canon_class("PROT_FLOOR_YES"), "PROT_YES")
        self.assertEqual(analyze.canon_class("prot_yes_floor"), "PROT_YES")
        self.assertEqual(analyze.canon_class("PROP_CEILING_NO"), "PROP_CEILING_NO")
        self.assertEqual(analyze.canon_class("tail_total_no"), "TAIL_TOTAL_NO")
        self.assertEqual(analyze.canon_class("mystery"), "OTHER")

    def test_d2_d3_occurrence_clock_shift_and_null_source(self):
        true_start = 10_000.0
        occurrence = true_start + 170 * 60  # 170 minute late occurrence stamp
        rec = fixture(now=true_start - 500, tip_sched=None, tip_espn=None,
                      tip_oddsapi=None, tip_occ=occurrence,
                      start_source="kalshi_occurrence_datetime(unreliable)")
        tip, src = analyze.effective_tip(rec)
        self.assertEqual(src, "occ_minus_3h")
        self.assertEqual(tip, occurrence - 3 * 3600)
        # Now is before true start but after conservative effective tip -> block.
        rec["now"] = true_start - 100
        out = analyze.live_layer_decision(rec)
        self.assertEqual(out["action"], "BLOCK_INPLAY")
        self.assertEqual(out["reason"], "STARTED")
        # Null start_source is occurrence-derived too (D3).
        rec2 = fixture(now=true_start - 500, tip_sched=None, tip_espn=None,
                       tip_oddsapi=None, tip_occ=occurrence, start_source=None)
        self.assertEqual(analyze.effective_tip(rec2)[1], "occ_minus_3h")
        rec3 = fixture(now=true_start - 500, tip_sched=None, tip_espn=None,
                       tip_oddsapi=None, tip_occ=occurrence,
                       start_source="odds_api_commence")
        self.assertEqual(analyze.effective_tip(rec3), (occurrence, "oddsapi_occ"))

    def test_d4_reprice_loop_and_d13_float_tolerance(self):
        rec = fixture(cls="ALT_SPREAD_NO", ask_build=0.90,
                      ask_submit=0.910000000000000008, bid_submit=0.89)
        self.assertEqual(analyze.live_layer_decision(rec)["action"], "KEEP")
        rec2 = fixture(cls="ALT_SPREAD_NO", ask_build=0.90,
                       ask_submit=0.911, bid_submit=0.89, reprice_n=0)
        self.assertEqual(analyze.live_layer_decision(rec2)["action"], "REPRICE")
        rec3 = fixture(cls="ALT_SPREAD_NO", ask_build=0.90,
                       ask_submit=0.95, bid_submit=0.89, reprice_n=2)
        self.assertEqual(analyze.live_layer_decision(rec3)["action"], "DROP_REPRICE_LOOP")

    def test_d5_hold_bounds_and_d6_ncaab_live_block(self):
        rec = fixture(quote_age_s=61, hold_started=1_000_000.0 - 10)
        self.assertEqual(analyze.live_layer_decision(rec)["action"], "HOLD")
        rec2 = fixture(quote_age_s=61, hold_started=1_000_000.0 - 301)
        self.assertEqual(analyze.live_layer_decision(rec2)["action"], "DROP_STALE")
        rec3 = fixture(quote_age_s=61, tip_sched=1_000_000.0 + 300,
                       tip_espn=1_000_000.0 + 300, tip_oddsapi=1_000_000.0 + 300)
        self.assertEqual(analyze.live_layer_decision(rec3)["action"], "DROP_STALE")
        ncaab = fixture(sport="NCAAB", live_ticket=True)
        self.assertEqual(analyze.live_layer_decision(ncaab)["action"], "BLOCK_RULE_NCAAB")
        ncaab_paper = fixture(sport="NCAAB", live_ticket=False)
        self.assertEqual(analyze.live_layer_decision(ncaab_paper)["action"], "KEEP")

    def test_d7_own_status_d8_mlb_injury_and_d14_sport(self):
        out = fixture(own_status="Out")
        self.assertEqual(analyze.live_layer_decision(out)["action"], "BLOCK_OWN_STATUS")
        doubtful = fixture(own_status="Doubtful")
        self.assertEqual(analyze.live_layer_decision(doubtful)["action"], "BLOCK_OWN_STATUS")
        q = fixture(own_status="Questionable")
        res = analyze.live_layer_decision(q)
        self.assertEqual(res["action"], "KEEP")
        self.assertIn("OWN_STATUS_QUESTIONABLE", res["flags"])
        mlb = fixture(sport="MLB", cls="PROP_CEILING_NO",
                      inj_snap_ts=1_000_000.0 - 16 * 60)
        self.assertEqual(analyze.live_layer_decision(mlb)["action"], "HOLD_REFRESH")
        soccer = fixture(sport="SOCCER")
        self.assertEqual(analyze.live_layer_decision(soccer)["action"], "BLOCK_RULE_SPORT")

    def test_d9_d10_d11_d12_flags_and_price_memory(self):
        rec = fixture(cls="ALT_SPREAD_NO", sharp_change_ts=None,
                      steam_side="against", first_wave_price=0.93,
                      ask_submit=0.95, bid_submit=0.92, ask_build=0.95)
        res = analyze.live_layer_decision(rec)
        self.assertEqual(res["action"], "KEEP")
        self.assertIn("SHARP_CHANGE_UNKNOWN", res["flags"])
        self.assertIn("STEAM_AGAINST", res["flags"])
        self.assertAlmostEqual(res["p_leg"], 0.93)  # min(ask, first wave)
        old_sharp = fixture(sharp_change_ts=1_000_000.0 - 700)
        self.assertIn("SHARP_STALE", analyze.live_layer_decision(old_sharp)["flags"])
        zero_tip = fixture(tip_sched=0, tip_espn=0, tip_oddsapi=0, tip_occ=0)
        out = analyze.live_layer_decision(zero_tip)
        self.assertEqual(out["action"], "BLOCK_INPLAY")
        self.assertEqual(out["reason"], "TIP_SOURCE_MISSING")
        bad_v21 = fixture(v21_action="BLOCK_BAND")
        self.assertEqual(analyze.live_layer_decision(bad_v21)["action"], "BLOCK_BAND")


class TestAuditAndSchema(unittest.TestCase):
    def test_prebet_actions_requote_not_drop(self):
        fresh = make_row(quote_minutes_before_start="120")
        self.assertEqual(analyze.prebet_audit(fresh)["action"], "KEEP")
        stale = make_row(quote_minutes_before_start="120.1")
        out = analyze.prebet_audit(stale)
        self.assertEqual(out["action"], "REQUOTE")
        self.assertIn("stale_quote_requote", out["reasons"])
        news = make_row()
        self.assertEqual(
            analyze.prebet_audit(news, news_flag=True)["action"], "REQUOTE"
        )
        one_sided = make_row(bid="0.00", ask="0.85")
        self.assertEqual(analyze.prebet_audit(one_sided)["action"], "REQUOTE")
        wide = make_row(bid="0.89", ask="0.95")
        out_w = analyze.prebet_audit(wide)
        self.assertEqual(out_w["action"], "DROP")
        self.assertIn("width_gt_5", out_w["reasons"])

    def test_yes_prop_prot_and_96c_gate(self):
        missing = make_row(
            sport="NFL", game="NFL:26NOV01G", player="P", stat_family="Passing",
            leg_type="player_yes", kalshi_ticker="KXNFLPASSYDS-26NOV01G-P-1",
            side="yes", bid="0.86", ask="0.87", quote_minutes_before_start="5",
        )
        self.assertFalse(missing["base_eligible"])
        out = analyze.prebet_audit(missing)
        self.assertEqual(out["action"], "DROP")
        self.assertIn("yes_prop_missing_prot", out["reasons"])
        low = make_row(
            sport="NFL", game="NFL:26NOV01G", player="P", stat_family="Passing",
            leg_type="player_yes", kalshi_ticker="KXNFLPASSYDS-26NOV01G-P-1*PROT",
            side="yes", bid="0.94", ask="0.95", quote_minutes_before_start="5",
        )
        self.assertTrue(low["prot_ok"])
        out_low = analyze.prebet_audit(low)
        self.assertEqual(out_low["action"], "DROP")
        self.assertIn("yes_prop_below_96c_floor", out_low["reasons"])
        ok = make_row(
            sport="NFL", game="NFL:26NOV01G", player="P", stat_family="Passing",
            leg_type="player_yes", kalshi_ticker="KXNFLPASSYDS-26NOV01G-P-1*PROT",
            side="yes", bid="0.96", ask="0.97", quote_minutes_before_start="5",
        )
        self.assertTrue(ok["prot_ok"])
        self.assertTrue(ok["yes_prop_floor_ok"])
        self.assertEqual(analyze.prebet_audit(ok)["action"], "KEEP")

    def test_postmortem_schema_and_labels(self):
        row = make_row(ask="0.94", bid="0.90", outcome_hit="1")
        rec = analyze.postmortem_record(row, selected=True)
        for key in (
            "schema", "sport", "date", "game", "ticker", "side", "leg_type",
            "class_canon", "ask", "bid", "mid", "p_leg", "width_c",
            "quote_age_min", "fresh_ok", "width_ok", "two_sided", "prot_ok",
            "yes_prop_floor_ok", "prebet_action", "prebet_reasons", "selected",
            "selection_effect", "would_order", "fee", "y", "d", "failure_labels",
        ):
            self.assertIn(key, rec)
        self.assertEqual(rec["schema"], "cla831.postmortem.v1")
        self.assertEqual(rec["selection_effect"], "none_shadow_only")
        self.assertFalse(rec["would_order"])
        self.assertEqual(rec["y"], 1.0)
        self.assertAlmostEqual(rec["d"], 1.0 - 0.94 - 0.07 * 0.94 * 0.06)
        miss = make_row(bid="0.85", ask="0.95", outcome_hit="0")
        rec_miss = analyze.postmortem_record(miss, selected=True)
        self.assertIn("WIDE_MISS", rec_miss["failure_labels"])
        passed = make_row(outcome_hit="1")
        rec_passed = analyze.postmortem_record(passed, selected=False)
        self.assertIn("PASSED_WINNER", rec_passed["failure_labels"])

    def test_ticket_postmortem_schema(self):
        legs16 = make_prop_legs(16, sport="NBA", date="2026-12-10")
        rec = analyze.ticket_postmortem_record(
            legs16, platform="dabble", auto_cash_out=False, stake_dollars=1.0
        )
        self.assertEqual(rec["schema"], "cla831.ticket_postmortem.v1")
        self.assertEqual(rec["leg_count"], 16)
        self.assertEqual(rec["selection_effect"], "none_shadow_only")
        self.assertFalse(rec["would_order"])
        self.assertEqual(rec["y"], 1.0)
        self.assertTrue(math.isfinite(rec["d"]))
        with self.assertRaises(ValueError):
            analyze.ticket_postmortem_record(
                legs16[:15], platform="dabble", auto_cash_out=False, stake_dollars=1.0
            )

    def test_metrics_brier_ece_and_cluster_se(self):
        r1 = make_row(1, bid="0.89", ask="0.91", outcome_hit="1", date="2026-11-01")
        r2 = make_row(2, bid="0.89", ask="0.91", outcome_hit="0", date="2026-11-02")
        self.assertAlmostEqual(analyze.ece_score([r1, r2]), 0.4)
        m = analyze.compute_metrics([r1, r2])
        self.assertAlmostEqual(m["brier"], 0.41)
        self.assertAlmostEqual(analyze.cluster_se([1.0, 0.0], ["a", "b"]), 0.5)
        self.assertAlmostEqual(analyze.cluster_se([2.0, 2.0], ["a", "b"]), 0.0)
        self.assertTrue(math.isnan(analyze.cluster_se([1.0], ["a"])))


class TestTicketsRulesSelection(unittest.TestCase):
    def test_dabble_exact_16_and_kalshi_protected_rules(self):
        legs16 = make_prop_legs(16, sport="NBA", date="2026-12-10")
        analyze.validate_combo_rules(
            legs16, platform="dabble", auto_cash_out=False, stake_dollars=1.0
        )
        for bad in (legs16[:15], legs16 + [make_prop_legs(1, start=16)[0]]):
            with self.assertRaises(ValueError):
                analyze.validate_combo_rules(bad, platform="dabble", stake_dollars=1.0)
        mixed = copy.deepcopy(legs16)
        mixed[-1] = make_row(
            99, sport="NFL", game="NFL:26DEC10G0", player="NFLP",
            stat_family="Rushing", leg_type="player_no",
            kalshi_ticker="KXNFLRSHYDS-26DEC10G0-P-1", side="no",
            bid="0.91", ask="0.94", quote_minutes_before_start="20",
        )
        with self.assertRaises(ValueError):
            analyze.validate_combo_rules(mixed, platform="dabble", stake_dollars=1.0)
        with self.assertRaises(ValueError):
            analyze.validate_combo_rules(
                legs16, platform="dabble", auto_cash_out=True, stake_dollars=1.0
            )
        for bad_stake in (0, -1, float("nan"), float("inf"), True, "1"):
            with self.assertRaises(ValueError):
                analyze.validate_combo_rules(
                    legs16, platform="dabble", stake_dollars=bad_stake
                )
        kalshi = [
            make_row(
                i, game=f"NCAAB:26NOV01G{i}", team=f"T{i}", side="no",
                kalshi_ticker=f"KXNCAAMBSPREAD-26NOV01G{i}-T{i}1",
                bid="0.90", ask="0.94",
            )
            for i in range(3)
        ]
        analyze.validate_combo_rules(kalshi, platform="kalshi", protected_picks=True,
                                     auto_cash_out=False, stake_dollars=1.0)
        with self.assertRaises(ValueError):
            analyze.validate_combo_rules(kalshi, platform="kalshi", protected_picks=False,
                                         stake_dollars=1.0)
        with self.assertRaises(ValueError):
            analyze.validate_combo_rules(kalshi, platform="kalshi", protected_picks=None,
                                         stake_dollars=1.0)
        yes_missing = make_row(
            sport="NFL", game="NFL:26NOV01G", player="P", stat_family="Passing",
            leg_type="player_yes", kalshi_ticker="KXNFLPASSYDS-26NOV01G-P-1",
            side="yes", bid="0.96", ask="0.97", quote_minutes_before_start="5",
        )
        with self.assertRaises(ValueError):
            analyze.validate_combo_rules([yes_missing], platform="kalshi",
                                         protected_picks=True, stake_dollars=1.0)
        yes_ok = make_row(
            sport="NFL", game="NFL:26NOV01G", player="P", stat_family="Passing",
            leg_type="player_yes", kalshi_ticker="KXNFLPASSYDS-26NOV01G-P-1*PROT",
            side="yes", bid="0.96", ask="0.97", quote_minutes_before_start="5",
        )
        analyze.validate_combo_rules([yes_ok], platform="kalshi",
                                     protected_picks=True, stake_dollars=1.0)
        too_many = [
            make_row(i, game=f"NCAAB:26NOV01M{i}", team=f"T{i}", side="no",
                     kalshi_ticker=f"KXNCAAMBSPREAD-26NOV01M{i}-T{i}1")
            for i in range(17)
        ]
        with self.assertRaises(ValueError):
            analyze.validate_combo_rules(too_many, platform="kalshi",
                                         protected_picks=True, stake_dollars=1.0)

    def test_same_tier_replacement_never_drops_rung(self):
        date = "2026-12-10"
        capped = make_row(
            1, date=date, sport="NBA", game="NBA:26DEC10G1", player="Capped",
            stat_family="3PM", leg_type="player_no",
            kalshi_ticker="KXNBA3PT-26DEC10G1-CAPPED-1", side="no",
            bid="0.94", ask="0.95", quote_minutes_before_start="20",
        )
        alt = make_row(
            2, date=date, sport="NBA", game="NBA:26DEC10G2", player="Alt",
            stat_family="3PM", leg_type="player_no",
            kalshi_ticker="KXNBA3PT-26DEC10G2-ALT-1", side="no",
            bid="0.90", ask="0.91", quote_minutes_before_start="20",
        )
        tighter = make_row(
            3, date=date, sport="NBA", game="NBA:26DEC10G3", player="Tighter",
            stat_family="3PM", leg_type="player_no",
            kalshi_ticker="KXNBA3PT-26DEC10G3-TIGHT-1", side="no",
            bid="0.87", ask="0.88", quote_minutes_before_start="20",
        )
        chosen = analyze.choose_same_tier_replacement(
            [capped, alt, tighter], sport="NBA", date=date,
            target_tier=1, capped_players={"Capped"},
        )
        self.assertEqual(chosen["player"], "Alt")
        self.assertEqual(analyze.tier_for_price(chosen["ask"]), 1)
        with self.assertRaises(ValueError):
            analyze.choose_same_tier_replacement(
                [capped, tighter], sport="NBA", date=date,
                target_tier=1, capped_players={"Capped"},
            )

    def test_ticket_metrics_and_multiplier_formula(self):
        legs = [
            make_row(1, game="NCAAB:26NOV01A", bid="0.89", ask="0.90", outcome_hit="1"),
            make_row(2, game="NCAAB:26NOV01B", bid="0.89", ask="0.90", outcome_hit="1",
                     kalshi_ticker="KXNCAAMBSPREAD-26NOV01B-TEAM1"),
        ]
        tm = analyze.ticket_metrics_from_legs(legs, 1.0)
        fee = 0.07 * 0.81 * 0.19
        self.assertAlmostEqual(tm["product_ask"], 0.81)
        self.assertAlmostEqual(tm["ticket_fee"], fee)
        self.assertAlmostEqual(tm["pnl"], (1.0 - 0.81 - fee) / (0.81 + fee))
        self.assertAlmostEqual(tm["mult_fair"], 1.0 / 0.81)
        loss_legs = copy.deepcopy(legs)
        loss_legs[0]["outcome_hit"] = 0.0
        self.assertAlmostEqual(analyze.ticket_metrics_from_legs(loss_legs, 1.0)["pnl"], -1.0)
        for bad in (0, -1, float("nan"), float("inf"), True, "1"):
            with self.assertRaises(ValueError):
                analyze.ticket_metrics_from_legs(legs, bad)
        self.assertEqual(analyze.ladder_min_legs(100, 0.85), 29)
        self.assertEqual(analyze.ladder_min_legs(250, 0.85), 34)
        self.assertEqual(analyze.ladder_min_legs(500, 0.85), 39)
        self.assertEqual(analyze.ladder_min_legs(1000, 0.85), 43)
        self.assertGreater(analyze.ladder_min_legs(100), analyze.MAX_COMBO_LEGS)

    def test_independent_pick_and_train_selection(self):
        legs = [
            make_row(1, date="2026-12-10", sport="NBA", game="NBA:G1", team="A",
                     kalshi_ticker="KXNBATOTAL-26DEC10G1-1", bid="0.90", ask="0.94"),
            make_row(2, date="2026-12-10", sport="NBA", game="NBA:G1", team="B",
                     kalshi_ticker="KXNBASPREAD-26DEC10G1-B1", bid="0.90", ask="0.94"),
            make_row(3, date="2026-12-10", sport="NBA", game="NBA:G1", player="P1",
                     stat_family="PTS", leg_type="player_no", side="no",
                     kalshi_ticker="KXNBAPTS-26DEC10G1-P1-1", bid="0.90", ask="0.93",
                     quote_minutes_before_start="20"),
            make_row(4, date="2026-12-10", sport="NBA", game="NBA:G1", player="P1",
                     stat_family="PTS", leg_type="player_no", side="no",
                     kalshi_ticker="KXNBAPTS-26DEC10G1-P1-2", bid="0.90", ask="0.92",
                     quote_minutes_before_start="20"),
        ]
        picked = analyze.independent_pick(legs, lambda r: -r["mid"])
        self.assertEqual(len(picked), 2)
        self.assertEqual(sum(r["leg_type"] in ("game_team", "game_total") for r in picked), 1)
        self.assertEqual(sum(r["player"] == "P1" for r in picked), 1)
        _rows, base, _ = get_data()
        sels = {s: analyze.select_on_train(base, s) for s in analyze.CORE_SPORTS}
        self.assertEqual(sels["NCAAB"]["variant_id"], "F04_fresh_tight")
        for sport in ("NBA", "NFL", "NHL", "NCAAF", "MLB"):
            self.assertIsNone(sels[sport])
        changed = copy.deepcopy(base)
        for r in changed:
            if r["split"] != "train":
                r["outcome_hit"] = 1.0 - r["outcome_hit"]
        self.assertEqual(analyze.select_on_train(changed, "NCAAB")["variant_id"],
                         sels["NCAAB"]["variant_id"])
        test_only = [r for r in base if r["split"] == "test"]
        self.assertIsNone(analyze.select_on_train(test_only, "NCAAB"))

    def test_variant_ledger_and_report_shape(self):
        ledger_path = HERE / "variant_ledger.csv"
        self.assertTrue(ledger_path.is_file(), "run analyze.py first")
        with ledger_path.open(encoding="utf-8", newline="") as handle:
            ledger = list(csv.DictReader(handle))
        self.assertEqual(set(ledger[0].keys()), set(analyze.LEDGER_FIELDS))
        self.assertEqual(len(ledger), 738)
        ids = {r["variant_id"] for r in ledger}
        for vid, *_ in analyze.VARIANTS:
            self.assertIn(vid, ids)
        for vid in analyze.TICKET_VARIANT_FILTERS:
            self.assertIn(vid, ids)
        for vid in analyze.DABBLE_VARIANT_FILTERS:
            self.assertIn(vid, ids)
        for size in (2, 3, 4, 5, 6, 8, 10, 12, 16):
            self.assertIn(f"MULT_REF_SIZE_{size}", ids)
        selected = [r for r in ledger if r["selected_on_train"] == "True"]
        self.assertEqual(len(selected), 3)
        self.assertTrue(all(r["sport"] == "NCAAB" and r["variant_id"] == "F04_fresh_tight"
                            for r in selected))
        self.assertTrue(all("RESEARCH_ONLY" in r["verdict"] for r in selected))
        self.assertEqual([r for r in ledger if r["sport"] == "MLB" and r["n"] not in ("", "0")], [])
        self.assertFalse(any("LIVE_APPROVED" in r["verdict"] for r in ledger))

    def test_report_first_line_and_lf(self):
        first = ("historical results can only KILL an idea or NOMINATE it for a forward paper test. "
                 "Nothing goes live without Blaine's approval.")
        for name in ("report.md", "analyze.py", "test_analyze.py", "variant_ledger.csv"):
            data = (HERE / name).read_bytes()
            self.assertNotIn(b"\r\n", data, f"{name} must use LF")
        report = (HERE / "report.md").read_text(encoding="utf-8")
        self.assertEqual(report.splitlines()[0], first)


if __name__ == "__main__":
    unittest.main(verbosity=2)
