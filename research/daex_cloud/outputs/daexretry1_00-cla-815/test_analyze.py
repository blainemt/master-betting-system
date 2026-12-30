#!/usr/bin/env python3
"""Deterministic tests for outputs/daexretry1_00-cla-815/analyze.py."""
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
        _CACHE["rows"] = rows
        _CACHE["audit"] = audit
        _CACHE["base"] = [r for r in rows if r["base_eligible"]]
    return _CACHE["rows"], _CACHE["base"], _CACHE["audit"]


def make_raw(**overrides):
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
    raw.update(overrides)
    return raw


def make_row(**overrides):
    return analyze.prepare_row(make_raw(**overrides))


def make_prop_legs(n, *, sport="NBA", date="2026-12-10", start=0, ask="0.94"):
    legs = []
    for i in range(start, start + n):
        legs.append(make_row(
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


class TestDataAudit(unittest.TestCase):
    def test_dataset_hash_scope_and_exclusions(self):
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
        self.assertEqual(audit["duplicate_full_ids"], 0)
        self.assertEqual(audit["yes_props_missing_prot_by_sport"], {"NBA": 2048, "NFL": 571, "NHL": 1})
        self.assertEqual(audit["yes_props_missing_prot_by_split"], {"train": 33, "test": 538, "holdout": 2049})
        self.assertEqual(set(audit["sports"]), {"NBA", "NFL", "NHL", "NCAAB", "NCAAF"})
        self.assertEqual(len(rows), 50022)
        self.assertEqual(len(base), 47391)
        self.assertEqual(sum(1 for r in base if r["sport"] == "MLB"), 0)
        self.assertEqual(sum(1 for r in base if r["leg_type"] == "player_yes"), 0)

    def test_split_boundaries_and_cutoff(self):
        self.assertEqual(analyze.split_for_date("2026-09-30"), "train")
        self.assertEqual(analyze.split_for_date("2026-10-01"), "test")
        self.assertEqual(analyze.split_for_date("2026-11-30"), "test")
        self.assertEqual(analyze.split_for_date("2026-12-01"), "holdout")
        self.assertEqual(analyze.split_for_date("2026-12-26"), "holdout")
        r = make_row(date="2026-12-27")
        self.assertFalse(r["base_eligible"])
        action, reasons = analyze.classify_cla781_action(r)
        self.assertEqual(action, "DROP")
        self.assertIn("date_after_cutoff", reasons)

    def test_core_sport_and_ticker_match(self):
        self.assertIn("MLB", analyze.CORE_SPORTS)
        self.assertTrue(analyze.ticker_matches_sport("NBA", "KXNBATOTAL-X-1"))
        self.assertFalse(analyze.ticker_matches_sport("NBA", "KXNFLTOTAL-X-1"))
        r = make_row(sport="NBA", kalshi_ticker="KXNFLTOTAL-26NOV01TEST-1")
        self.assertFalse(r["base_eligible"])
        action, reasons = analyze.classify_cla781_action(r)
        self.assertEqual(action, "DROP")
        self.assertIn("ticker_sport_mismatch", reasons)
        soccer = make_row(sport="SOCCER", kalshi_ticker="KXSOCCER-X")
        self.assertFalse(soccer["base_eligible"])
        self.assertEqual(analyze.classify_cla781_action(soccer)[0], "DROP")


class TestDeliverables(unittest.TestCase):
    def test_report_first_line_and_lf_endings(self):
        first = "historical results can only KILL an idea or NOMINATE it for a forward paper test. Nothing goes live without Blaine's approval."
        for name in ("report.md", "analyze.py", "test_analyze.py", "variant_ledger.csv"):
            data = (HERE / name).read_bytes()
            self.assertNotIn(b"\r\n", data, f"{name} must use LF endings")
        report = (HERE / "report.md").read_text(encoding="utf-8")
        self.assertEqual(report.splitlines()[0], first)


class TestFeesAndLegRules(unittest.TestCase):
    def test_fee_and_profit_formula_no_100x(self):
        self.assertAlmostEqual(analyze.fee_dollars(0.90), 0.0063)
        self.assertAlmostEqual(analyze.leg_profit(1.0, 0.90), 0.0937)
        self.assertAlmostEqual(analyze.leg_profit(0.0, 0.90), -0.9063)
        for bad in (0.0, 1.0, -0.1, 1.2):
            with self.assertRaises(ValueError):
                analyze.fee_dollars(bad)

    def test_yes_prop_prot_and_96c_gate(self):
        missing = make_row(
            sport="NFL", game="NFL:26NOV01TEST", player="P", stat_family="Passing",
            leg_type="player_yes", kalshi_ticker="KXNFLPASSYDS-26NOV01TEST-P-1",
            side="yes", bid="0.86", ask="0.87", quote_minutes_before_start="5",
        )
        self.assertFalse(missing["base_eligible"])
        action, reasons = analyze.classify_cla781_action(missing)
        self.assertEqual(action, "DROP")
        self.assertIn("yes_prop_missing_prot", reasons)
        low_prot = make_row(
            sport="NFL", game="NFL:26NOV01TEST", player="P", stat_family="Passing",
            leg_type="player_yes", kalshi_ticker="KXNFLPASSYDS-26NOV01TEST-P-1*PROT",
            side="yes", bid="0.94", ask="0.95", quote_minutes_before_start="5",
        )
        self.assertTrue(low_prot["base_eligible"])
        action, reasons = analyze.classify_cla781_action(low_prot)
        self.assertEqual(action, "DROP")
        self.assertIn("yes_prop_below_96c_floor", reasons)
        valid_prot = make_row(
            sport="NFL", game="NFL:26NOV01TEST", player="P", stat_family="Passing",
            leg_type="player_yes", kalshi_ticker="KXNFLPASSYDS-26NOV01TEST-P-1*PROT",
            side="yes", bid="0.96", ask="0.97", quote_minutes_before_start="5",
        )
        self.assertTrue(valid_prot["base_eligible"])
        self.assertEqual(analyze.classify_cla781_action(valid_prot)[0], "KEEP")
        no_leg = make_row(
            sport="NFL", game="NFL:26NOV01TEST", player="P", stat_family="Passing",
            leg_type="player_no", kalshi_ticker="KXNFLPASSYDS-26NOV01TEST-P-1",
            side="no", bid="0.89", ask="0.91", quote_minutes_before_start="5",
        )
        self.assertTrue(no_leg["base_eligible"])
        self.assertEqual(analyze.classify_cla781_action(no_leg)[0], "KEEP")

    def test_stale_and_news_requote_never_drop(self):
        fresh = make_row(quote_minutes_before_start="120")
        self.assertEqual(analyze.classify_cla781_action(fresh)[0], "KEEP")
        stale = make_row(quote_minutes_before_start="120.1")
        action, reasons = analyze.classify_cla781_action(stale)
        self.assertEqual(action, "REQUOTE")
        self.assertIn("stale_quote_requote", reasons)
        news = make_row()
        action, reasons = analyze.classify_cla781_action(news, news_flag=True)
        self.assertEqual(action, "REQUOTE")
        self.assertIn("news_flag_requote", reasons)
        prop_fresh = make_row(
            sport="NFL", game="NFL:26NOV01TEST", player="P", stat_family="Rushing",
            leg_type="player_no", kalshi_ticker="KXNFLRSHYDS-26NOV01TEST-P-1",
            side="no", bid="0.91", ask="0.93", quote_minutes_before_start="30",
        )
        self.assertEqual(analyze.classify_cla781_action(prop_fresh)[0], "KEEP")
        prop_stale = make_row(
            sport="NFL", game="NFL:26NOV01TEST", player="P", stat_family="Rushing",
            leg_type="player_no", kalshi_ticker="KXNFLRSHYDS-26NOV01TEST-P-1",
            side="no", bid="0.91", ask="0.93", quote_minutes_before_start="31",
        )
        self.assertEqual(analyze.classify_cla781_action(prop_stale)[0], "REQUOTE")

    def test_width_guard_and_mid_anchor(self):
        ok = make_row(bid="0.90", ask="0.95")
        self.assertEqual(ok["width_c"], 5.0)
        self.assertEqual(analyze.classify_cla781_action(ok)[0], "KEEP")
        wide = make_row(bid="0.89", ask="0.95")
        self.assertGreater(wide["width_c"], 5.0)
        action, reasons = analyze.classify_cla781_action(wide)
        self.assertEqual(action, "DROP")
        self.assertIn("width_gt_5", reasons)
        rec = analyze.shadow_record(ok)
        self.assertAlmostEqual(rec["p_leg"], 0.925)
        self.assertAlmostEqual(rec["mid"], 0.925)
        self.assertEqual(rec["g715_like"], False)
        prop = make_row(
            sport="NFL", game="NFL:26NOV01TEST", player="P", stat_family="Rushing",
            leg_type="player_no", kalshi_ticker="KXNFLRSHYDS-26NOV01TEST-P-1",
            side="no", bid="0.91", ask="0.95", quote_minutes_before_start="20",
        )
        self.assertTrue(prop["g715_like"])

    def test_one_sided_quote_requote(self):
        one_sided = make_row(bid="0.00", ask="0.85", quote_minutes_before_start="60")
        self.assertFalse(one_sided["two_sided"])
        action, reasons = analyze.classify_cla781_action(one_sided)
        self.assertEqual(action, "REQUOTE")
        self.assertIn("one_sided_quote_requote", reasons)

    def test_shadow_schema_no_order_and_labels(self):
        row = make_row(ask="0.94", bid="0.90", outcome_hit="1")
        rec = analyze.shadow_record(row)
        required = {
            "sport", "leg", "leg_class", "ask", "bid", "mid", "width_c", "p_leg",
            "mid_band", "g715_like", "cla781_action", "reasons", "selection_effect",
            "y", "d",
        }
        self.assertTrue(required.issubset(rec.keys()))
        self.assertEqual(rec["selection_effect"], "none_shadow_only")
        self.assertFalse(rec["would_order"])
        self.assertEqual(rec["cla781_action"], "KEEP")
        self.assertEqual(rec["y"], 1.0)
        expected_d = 1.0 - 0.94 - 0.07 * 0.94 * 0.06
        self.assertAlmostEqual(rec["d"], expected_d, places=12)
        self.assertEqual(rec["mid_band"], "92-93")
        self.assertEqual(rec["leg"]["ticker"], row["kalshi_ticker"])
        unsettled = dict(row)
        unsettled["outcome_hit"] = None
        rec2 = analyze.shadow_record(unsettled)
        self.assertIsNone(rec2["y"])
        self.assertIsNone(rec2["d"])

    def test_ece_and_brier_and_cluster_se(self):
        r1 = make_row(bid="0.89", ask="0.91", outcome_hit="1", date="2026-11-01")
        r2 = make_row(bid="0.89", ask="0.91", outcome_hit="0", date="2026-11-02")
        self.assertAlmostEqual(analyze.ece_score([r1, r2]), 0.4)
        m = analyze.compute_metrics([r1, r2])
        self.assertAlmostEqual(m["brier"], 0.41)
        self.assertAlmostEqual(analyze.cluster_se([1.0, 0.0], ["a", "b"]), 0.5)
        self.assertAlmostEqual(analyze.cluster_se([2.0, 2.0], ["a", "b"]), 0.0)
        self.assertTrue(math.isnan(analyze.cluster_se([1.0], ["a"])))


class TestTicketsAndExposure(unittest.TestCase):
    def test_dabble_exact_16_validation(self):
        legs16 = make_prop_legs(16, sport="NBA", date="2026-12-10")
        analyze.validate_combo_rules(
            legs16, platform="dabble", auto_cash_out=False
        )
        for bad in (legs16[:15], legs16 + [make_prop_legs(1, start=16)[0]]):
            with self.assertRaises(ValueError):
                analyze.validate_combo_rules(bad, platform="dabble")
        mixed = copy.deepcopy(legs16)
        mixed[-1] = make_row(
            sport="NFL", game="NFL:26DEC10G0", player="NFLP", stat_family="Rushing",
            leg_type="player_no", kalshi_ticker="KXNFLRSHYDS-26DEC10G0-P-1",
            side="no", bid="0.91", ask="0.94", quote_minutes_before_start="20",
        )
        with self.assertRaises(ValueError):
            analyze.validate_combo_rules(mixed, platform="dabble")
        dup_player = copy.deepcopy(legs16)
        dup_player[1]["player"] = dup_player[0]["player"]
        with self.assertRaises(ValueError):
            analyze.validate_combo_rules(dup_player, platform="dabble")
        with self.assertRaises(ValueError):
            analyze.validate_combo_rules(legs16, platform="dabble", auto_cash_out=True)

    def test_kalshi_combo_protected_and_prot_and_cap(self):
        legs = [
            make_row(
                game=f"NCAAB:26NOV01G{i}", team=f"T{i}", side="no",
                kalshi_ticker=f"KXNCAAMBSPREAD-26NOV01G{i}-T{i}1", ask="0.94", bid="0.90",
            )
            for i in range(3)
        ]
        analyze.validate_combo_rules(legs, platform="kalshi", protected_picks=True)
        with self.assertRaises(ValueError):
            analyze.validate_combo_rules(legs, platform="kalshi", protected_picks=False)
        with self.assertRaises(ValueError):
            analyze.validate_combo_rules(legs, platform="kalshi", protected_picks=None)
        with self.assertRaises(ValueError):
            analyze.validate_combo_rules(
                legs, platform="kalshi", protected_picks=True, auto_cash_out=True
            )
        yes_missing = make_row(
            sport="NFL", game="NFL:26NOV01G", player="P", stat_family="Passing",
            leg_type="player_yes", kalshi_ticker="KXNFLPASSYDS-26NOV01G-P-1",
            side="yes", bid="0.96", ask="0.97", quote_minutes_before_start="5",
        )
        with self.assertRaises(ValueError):
            analyze.validate_combo_rules([yes_missing], platform="kalshi", protected_picks=True)
        yes_ok = make_row(
            sport="NFL", game="NFL:26NOV01G", player="P", stat_family="Passing",
            leg_type="player_yes", kalshi_ticker="KXNFLPASSYDS-26NOV01G-P-1*PROT",
            side="yes", bid="0.96", ask="0.97", quote_minutes_before_start="5",
        )
        analyze.validate_combo_rules([yes_ok], platform="kalshi", protected_picks=True)
        too_many = [
            make_row(
                game=f"NCAAB:26NOV01M{i}", team=f"T{i}", side="no",
                kalshi_ticker=f"KXNCAAMBSPREAD-26NOV01M{i}-T{i}1",
            )
            for i in range(17)
        ]
        with self.assertRaises(ValueError):
            analyze.validate_combo_rules(too_many, platform="kalshi", protected_picks=True)

    def test_plain_dollar_stakes_and_ticket_metrics(self):
        self.assertEqual(analyze.EXPOSURE_CAPS_DOLLARS["per_ticket"], 1.00)
        self.assertFalse(analyze.AUTO_CASH_OUT)
        self.assertTrue(all(v > 0 and math.isfinite(v) for v in analyze.EXPOSURE_CAPS_DOLLARS.values()))
        legs = [
            make_row(game="NCAAB:26NOV01A", bid="0.89", ask="0.90", outcome_hit="1"),
            make_row(
                game="NCAAB:26NOV01B", bid="0.89", ask="0.90", outcome_hit="1",
                kalshi_ticker="KXNCAAMBSPREAD-26NOV01B-TEAM1",
            ),
        ]
        tm = analyze.ticket_metrics(legs, stake_dollars=1.0)
        expected_fee = 0.07 * 0.81 * 0.19
        self.assertAlmostEqual(tm["product_ask"], 0.81)
        self.assertAlmostEqual(tm["ticket_fee"], expected_fee)
        expected_contracts = 1.0 / (0.81 + expected_fee)
        self.assertAlmostEqual(tm["sized_pnl_dollars"], expected_contracts * (1.0 - 0.81 - expected_fee))
        self.assertNotIn("units", tm)
        loss_legs = copy.deepcopy(legs)
        loss_legs[0]["outcome_hit"] = 0.0
        tm_loss = analyze.ticket_metrics(loss_legs, stake_dollars=1.0)
        self.assertAlmostEqual(tm_loss["sized_pnl_dollars"], -1.0)
        for bad in (0, -1, float("nan"), float("inf"), True, "1"):
            with self.assertRaises(ValueError):
                analyze.ticket_metrics(legs, stake_dollars=bad)

    def test_same_tier_replacement_not_tighter(self):
        date = "2026-12-10"
        capped = make_row(
            date=date, sport="NBA", game="NBA:26DEC10G1", player="Capped",
            stat_family="3PM", leg_type="player_no",
            kalshi_ticker="KXNBA3PT-26DEC10G1-CAPPED-1", side="no",
            bid="0.94", ask="0.95", quote_minutes_before_start="20",
        )
        alt = make_row(
            date=date, sport="NBA", game="NBA:26DEC10G2", player="Alt",
            stat_family="3PM", leg_type="player_no",
            kalshi_ticker="KXNBA3PT-26DEC10G2-ALT-1", side="no",
            bid="0.90", ask="0.91", quote_minutes_before_start="20",
        )
        tighter = make_row(
            date=date, sport="NBA", game="NBA:26DEC10G3", player="Tighter",
            stat_family="3PM", leg_type="player_no",
            kalshi_ticker="KXNBA3PT-26DEC10G3-TIGHT-1", side="no",
            bid="0.86", ask="0.88", quote_minutes_before_start="20",
        )
        game_alt = make_row(
            date=date, sport="NBA", game="NBA:26DEC10G4", team="T", side="no",
            kalshi_ticker="KXNBASPREAD-26DEC10G4-T1", bid="0.90", ask="0.91",
            quote_minutes_before_start="20",
        )
        chosen = analyze.choose_same_tier_replacement(
            [capped, alt, tighter, game_alt], sport="NBA", date=date,
            target_tier=1, capped_players={"Capped"},
        )
        self.assertEqual(chosen["player"], "Alt")
        self.assertEqual(analyze.ladder_tier_for_price(chosen["ask"]), 1)
        with self.assertRaises(ValueError):
            analyze.choose_same_tier_replacement(
                [capped, tighter], sport="NBA", date=date,
                target_tier=1, capped_players={"Capped"},
            )

    def test_independent_pick_constraints(self):
        legs = [
            make_row(date="2026-12-10", sport="NBA", game="NBA:G1", team="A",
                     kalshi_ticker="KXNBATOTAL-26DEC10G1-1", ask="0.94", bid="0.90"),
            make_row(date="2026-12-10", sport="NBA", game="NBA:G1", team="B",
                     kalshi_ticker="KXNBASPREAD-26DEC10G1-B1", ask="0.94", bid="0.90"),
            make_row(date="2026-12-10", sport="NBA", game="NBA:G1", player="P1",
                     stat_family="PTS", leg_type="player_no",
                     kalshi_ticker="KXNBAPTS-26DEC10G1-P1-1", side="no",
                     ask="0.93", bid="0.90", quote_minutes_before_start="20"),
            make_row(date="2026-12-10", sport="NBA", game="NBA:G1", player="P1",
                     stat_family="PTS", leg_type="player_no",
                     kalshi_ticker="KXNBAPTS-26DEC10G1-P1-2", side="no",
                     ask="0.92", bid="0.90", quote_minutes_before_start="20"),
        ]
        picked = analyze.independent_pick(legs, lambda r: r["mid"] * -1)
        self.assertEqual(len(picked), 2)
        self.assertEqual(sum(r["leg_type"] in ("game_team", "game_total") for r in picked), 1)
        self.assertEqual(sum(r["player"] == "P1" for r in picked), 1)


class TestLaddersAndSelection(unittest.TestCase):
    def test_ladder_gates_blocked_at_16(self):
        expected = {
            100: (29, 44, 90),
            250: (34, 53, 108),
            500: (39, 59, 122),
            1000: (43, 66, 135),
        }
        self.assertEqual(analyze.MAX_COMBO_LEGS, 16)
        for target, (m85, m90, m95) in expected.items():
            gate = analyze.ladder_gate(target)
            self.assertEqual(gate["min_legs_at_85c"], m85)
            self.assertEqual(gate["min_legs_at_90c"], m90)
            self.assertEqual(gate["min_legs_at_95c"], m95)
            self.assertFalse(gate["allowed"])
            self.assertIn("BLOCKED", gate["reason"])
        self.assertTrue(analyze.ladder_gate(100, max_legs=30)["allowed"])

    def test_sport_local_train_selection_and_no_future_leak(self):
        rows, base, _ = get_data()
        selections = {s: analyze.select_on_train(base, s) for s in analyze.CORE_SPORTS}
        self.assertEqual(selections["NCAAB"]["variant_id"], "L15_w5_fresh_mid90_ceiling")
        for sport in ("NBA", "NFL", "NHL", "NCAAF", "MLB"):
            self.assertIsNone(selections[sport])
        # Flipping test/holdout outcomes must not change train-only selection.
        changed = copy.deepcopy(base)
        for r in changed:
            if r["split"] != "train":
                r["outcome_hit"] = 1.0 - r["outcome_hit"]
        again = analyze.select_on_train(changed, "NCAAB")
        self.assertEqual(again["variant_id"], selections["NCAAB"]["variant_id"])
        # A post-train-only fake slice cannot select from test rows.
        test_only = [r for r in base if r["split"] == "test"]
        self.assertIsNone(analyze.select_on_train(test_only, "NCAAB"))

    def test_walk_forward_is_chronological(self):
        _rows, base, _ = get_data()
        monthly, agg = analyze.run_walk_forward(base)
        self.assertTrue(monthly)
        self.assertTrue(all(entry["month"] in ("2026-10", "2026-11", "2026-12") for entry in monthly))
        self.assertIn("NCAAB", agg)
        # Recompute NCAAB 2026-11 using only dates before 2026-11-01.
        prior = [r for r in base if r["date"] < "2026-11-01"]
        sel = analyze.select_on_train(prior, "NCAAB")
        entry = next(e for e in monthly if e["month"] == "2026-11" and e["sport"] == "NCAAB")
        self.assertEqual(entry["variant_id"], sel["variant_id"])
        self.assertFalse(entry["fallback"])

    def test_variant_ledger_completeness(self):
        ledger_path = HERE / "variant_ledger.csv"
        self.assertTrue(ledger_path.is_file(), "run analyze.py before tests")
        with ledger_path.open(encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual(set(rows[0].keys()), set(analyze.LEDGER_FIELDS))
        self.assertEqual(len(rows), 468)
        ids = {r["variant_id"] for r in rows}
        for vid, *_ in analyze.VARIANTS:
            self.assertIn(vid, ids)
        for vid, *_ in analyze.RESEARCH_VARIANTS:
            self.assertIn(vid, ids)
        for vid in (
            "D16_PROXY_RANK_MID_ANCHOR", "D16_PROXY_RANK_ASK_ONLY",
            "LADDER_100x_STRESS", "LADDER_250x_STRESS", "LADDER_500x_STRESS", "LADDER_1000x_STRESS",
        ):
            self.assertIn(vid, ids)
        selected = [r for r in rows if r["selected_on_train"] == "True"]
        self.assertEqual(len(selected), 3)
        self.assertTrue(all(r["sport"] == "NCAAB" and r["variant_id"] == "L15_w5_fresh_mid90_ceiling" for r in selected))
        self.assertTrue(all("RESEARCH_ONLY" in r["verdict"] for r in selected))
        mlb = [r for r in rows if r["sport"] == "MLB" and r["n"] not in ("", "0")]
        self.assertEqual(mlb, [])
        ladder_rows = [r for r in rows if r["variant_id"].startswith("LADDER_")]
        self.assertTrue(ladder_rows)
        self.assertTrue(all(r["verdict"] == "KILL_BLOCKED_LADDER" for r in ladder_rows))
        # No variant ledger row ever encodes an order/live approval.
        self.assertFalse(any("LIVE_APPROVED" in r["verdict"] for r in rows))


if __name__ == "__main__":
    unittest.main(verbosity=2)
