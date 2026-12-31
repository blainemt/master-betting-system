#!/usr/bin/env python3
"""Tests for CLA-819 leg-selection rules prototype."""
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
        base = [r for r in rows if r["base_eligible"]]
        analyze.annotate_flags(base)
        research = [dict(r) for r in rows if r["research_ok"]]
        analyze.annotate_flags(research)
        _CACHE.update(rows=rows, audit=audit, base=base, research=research)
    return _CACHE["rows"], _CACHE["base"], _CACHE["research"], _CACHE["audit"]


def make_leg(i=0, *, sport="NBA", date="2026-12-10", ask=0.94, bid=None,
             leg_type="player_no", side="no", player=None, game=None,
             ticker=None, series=None, stat_family="PTS", outcome=1.0,
             age=20.0, is_floor=False, clean_v3=True, k7_keep=True,
             k7_dropped=False, k14_keep=True, k14_dropped=False,
             k3_pass=True, middle=False, is_booster=False,
             right_tail_breakout=False):
    if bid is None:
        bid = round(ask - 0.01, 2)
    if player is None and leg_type.startswith("player"):
        player = f"{sport}P{i}"
    if game is None:
        game = f"{sport}:26DEC10G{i // 2}"
    prefix = {"NBA": "KXNBA", "NFL": "KXNFL", "NHL": "KXNHL",
              "NCAAB": "KXNCAAMB", "NCAAF": "KXNCAAF", "MLB": "KXMLB"}.get(sport, "KXNBA")
    if series is None:
        series = prefix + ("PTS" if leg_type.startswith("player") else "SPREAD")
    if ticker is None:
        ticker = f"{series}-26DEC10G{i}-X{i}"
    mid = (bid + ask) / 2.0
    split = analyze.split_for_date(date)
    fee = analyze.fee_dollars(ask)
    if leg_type == "player_yes" and not ticker.endswith("*PROT"):
        prot_ok = False
    else:
        prot_ok = True
    return {
        "sport": sport, "date": date, "game": game, "player": player or "",
        "team": "TST", "stat_family": stat_family, "leg_type": leg_type,
        "kalshi_ticker": ticker, "side": side, "bid": bid, "ask": ask,
        "outcome_hit": outcome, "quote_minutes_before_start": age, "age": age,
        "mid": mid, "width_c": round(100 * (ask - bid), 6), "fee": fee,
        "profit": outcome - ask - fee, "split": split, "rid": i,
        "series": series, "ticker_ok": analyze.ticker_matches_sport(sport, ticker),
        "two_sided": 0 < bid < ask < 1, "prot_ok": prot_ok,
        "base_eligible": True, "research_ok": True, "is_floor": is_floor,
        "k3_pass": k3_pass, "k7_keep": k7_keep, "k7_dropped": k7_dropped,
        "k14_keep": k14_keep, "k14_dropped": k14_dropped,
        "k9_keep": True, "k9_dropped": False, "middle": middle,
        "is_booster": is_booster, "right_tail_breakout": right_tail_breakout,
        "clean_v3": clean_v3, "stacked": k7_dropped, "nested": False,
        "mixed": False,
    }


class TestDataAndScope(unittest.TestCase):
    def test_dataset_hash_scope_and_exclusions(self):
        rows, base, research, audit = get_data()
        self.assertEqual(audit["sha256"], analyze.EXPECTED_SHA)
        self.assertEqual(audit["raw_rows"], 50022)
        self.assertEqual(audit["base"], 47391)
        self.assertEqual(audit["min_date"], "2025-11-03")
        self.assertEqual(audit["max_date"], "2026-12-26")
        self.assertEqual(audit["out_of_core"], 0)
        self.assertEqual(audit["after_cutoff"], 0)
        self.assertEqual(audit["ticker_mismatch"], 0)
        self.assertEqual(audit["yes_props_missing_prot"], 2620)
        self.assertEqual(audit["all_prot_tickers"], 0)
        self.assertEqual(audit["one_sided"], 11)
        self.assertEqual(audit["conflicts"], 16)
        self.assertEqual(audit["conflict_rows"], 32)
        self.assertEqual(audit["yes_by_sport"], {"NBA": 2048, "NFL": 571, "NHL": 1})
        self.assertEqual(audit["yes_by_split"], {"train": 33, "test": 538, "holdout": 2049})
        self.assertEqual(set(audit["sports"]), {"NBA", "NFL", "NHL", "NCAAB", "NCAAF"})
        self.assertEqual(len(rows), 50022)
        self.assertEqual(len(base), 47391)
        self.assertEqual(sum(1 for r in base if r["sport"] == "MLB"), 0)
        self.assertEqual(sum(1 for r in base if r["leg_type"] == "player_yes"), 0)

    def test_split_cutoff_fee_profit(self):
        self.assertEqual(analyze.split_for_date("2026-09-30"), "train")
        self.assertEqual(analyze.split_for_date("2026-10-01"), "test")
        self.assertEqual(analyze.split_for_date("2026-11-30"), "test")
        self.assertEqual(analyze.split_for_date("2026-12-01"), "holdout")
        self.assertEqual(analyze.split_for_date("2026-12-26"), "holdout")
        self.assertAlmostEqual(analyze.fee_dollars(0.90), 0.0063)
        self.assertAlmostEqual(analyze.leg_profit(1.0, 0.90), 0.0937)
        self.assertAlmostEqual(analyze.leg_profit(0.0, 0.90), -0.9063)
        for bad in (0, -1, 1.0, 1.2):
            with self.assertRaises(ValueError):
                analyze.fee_dollars(bad)
        row = make_leg(date="2026-12-27")
        self.assertEqual(analyze.audit_leg(row)["action"], "DROP")
        self.assertIn("date_after_cutoff", analyze.audit_leg(row)["reasons"])


class TestFlagsAndRules(unittest.TestCase):
    def test_annotate_k7_k14_k9_middle_flags(self):
        rows = [
            make_leg(0, sport="NBA", player="A", ticker="KXNBAPTS-26DEC10G0-A-1", ask=0.94, bid=0.93, leg_type="player_no", side="no", stat_family="PTS"),
            make_leg(1, sport="NBA", player="A", ticker="KXNBAPTS-26DEC10G0-A-2", ask=0.90, bid=0.89, leg_type="player_no", side="no", stat_family="PTS"),
            make_leg(2, sport="NBA", game="NBA:26DEC10G0", ticker="KXNBASPREAD-26DEC10G0-T1", ask=0.95, bid=0.94, leg_type="game_team", side="no", player="", stat_family="Spread"),
            make_leg(3, sport="NBA", game="NBA:26DEC10G0", ticker="KXNBASPRED-26DEC10G0-T2", ask=0.91, bid=0.90, leg_type="game_team", side="yes", player="", stat_family="Spread"),
            make_leg(4, sport="NBA", game="NBA:26DEC10G0", ticker="KXNBATOTAL-26DEC10G0-200", ask=0.93, bid=0.92, leg_type="game_total", side="yes", player="", stat_family="Total"),
            make_leg(5, sport="NHL", player="N1", game="NHL:26DEC10G0", ticker="KXNHLPTS-26DEC10G0-N1-1", ask=0.95, bid=0.94, leg_type="player_no", side="no", stat_family="NHL Points"),
            make_leg(6, sport="NHL", player="N2", game="NHL:26DEC10G0", ticker="KXNHLPTS-26DEC10G0-N2-1", ask=0.94, bid=0.93, leg_type="player_no", side="no", stat_family="NHL Points"),
            make_leg(7, sport="NHL", player="N3", game="NHL:26DEC10G0", ticker="KXNHLPTS-26DEC10G1-N3-1", ask=0.93, bid=0.92, leg_type="player_no", side="no", stat_family="NHL Points"),
            make_leg(8, sport="NHL", player="N4", game="NHL:26DEC10G1", ticker="KXNHLPTS-26DEC10G1-N4-1", ask=0.92, bid=0.91, leg_type="player_no", side="no", stat_family="NHL Points"),
        ]
        analyze.annotate_flags(rows)
        by_id = {r["rid"]: r for r in rows}
        self.assertTrue(by_id[0]["k7_keep"])
        self.assertTrue(by_id[1]["k7_dropped"])
        self.assertTrue(by_id[1]["stacked"])
        self.assertTrue(by_id[1]["nested"])
        self.assertTrue(by_id[2]["k14_keep"])
        self.assertTrue(by_id[3]["k14_dropped"])
        self.assertTrue(by_id[2]["middle"])
        self.assertTrue(by_id[4]["middle"])
        self.assertFalse(by_id[0]["middle"])
        self.assertTrue(all(r["k3_pass"] for r in rows))
        # K9 keeps top 3 by ask in one NHL team group (test data has 3 in G0)
        self.assertTrue(by_id[5]["k9_keep"])

    def test_k7b_mixed_research_flag(self):
        rows = [
            make_leg(0, sport="NFL", player="P", ticker="KXNFLPASSYDS-26DEC10G0-P-1", ask=0.96, bid=0.95, leg_type="player_yes", side="yes", stat_family="Passing"),
            make_leg(1, sport="NFL", player="P", ticker="KXNFLPASSYDS-26DEC10G0-P-2", ask=0.90, bid=0.89, leg_type="player_no", side="no", stat_family="Passing"),
        ]
        analyze.annotate_flags(rows)
        self.assertTrue(all(r["mixed"] for r in rows))

    def test_k3_protected_floor_and_vetoes(self):
        base = make_leg(0, sport="NFL", ask=0.97, bid=0.95, leg_type="player_yes", side="yes",
                        ticker="KXNFLPASSYDS-26DEC10G0-P-1*PROT", is_floor=True, clean_v3=True)
        self.assertEqual(analyze.audit_leg(base)["action"], "KEEP")
        missing = copy.deepcopy(base)
        missing["kalshi_ticker"] = "KXNFLPASSYDS-26DEC10G0-P-1"
        missing["is_floor"] = False
        audit = analyze.audit_leg(missing)
        self.assertEqual(audit["action"], "DROP")
        self.assertIn("yes_prop_missing_prot", audit["reasons"])
        low = copy.deepcopy(base)
        low["ask"] = 0.95
        low["bid"] = 0.94
        low["mid"] = 0.945
        low["kalshi_ticker"] = "KXNFLPASSYDS-26DEC10G0-P-1*PROT"
        audit_low = analyze.audit_leg(low)
        self.assertEqual(audit_low["action"], "DROP")
        self.assertIn("yes_prop_below_96c_floor", audit_low["reasons"])
        # K7 and K14 excluded rows carry EXCLUDE reasons, not hard DROP.
        k7 = make_leg(0, k7_keep=False, k7_dropped=True)
        self.assertEqual(analyze.audit_leg(k7)["action"], "EXCLUDE")
        self.assertIn("k7_nba_drop", analyze.audit_leg(k7)["reasons"])
        k7_nfl = make_leg(0, sport="NFL", ticker="KXNFLPASSYDS-26DEC10G0-P-1",
                          k7_keep=False, k7_dropped=True)
        self.assertIn("k7_exposure_drop", analyze.audit_leg(k7_nfl)["reasons"])
        k14 = make_leg(0, k14_keep=False, k14_dropped=True)
        self.assertEqual(analyze.audit_leg(k14)["action"], "EXCLUDE")
        self.assertIn("k14_series_drop", analyze.audit_leg(k14)["reasons"])
        # K9 is not an exclusion reason.
        k9 = make_leg(0, sport="NHL", leg_type="player_no")
        self.assertEqual(analyze.audit_leg(k9)["action"], "KEEP")

    def test_audit_requote_and_ordinary_exclusions(self):
        stale = make_leg(0, age=121.0)
        self.assertEqual(analyze.audit_leg(stale)["action"], "REQUOTE")
        one = make_leg(0, bid=0.0, ask=0.85)
        out = analyze.audit_leg(one)
        self.assertIn("one_sided_quote_requote", out["reasons"])
        self.assertEqual(out["action"], "REQUOTE")
        low = make_leg(0, ask=0.88, bid=0.87, clean_v3=False)
        out_low = analyze.audit_leg(low)
        self.assertEqual(out_low["action"], "EXCLUDE")
        self.assertIn("mid_below_90", out_low["reasons"])
        wide = make_leg(0, ask=0.95, bid=0.89, clean_v3=False)
        out_w = analyze.audit_leg(wide)
        self.assertEqual(out_w["action"], "EXCLUDE")
        self.assertIn("width_gt_5", out_w["reasons"])
        middle = make_leg(0, middle=True)
        out_m = analyze.audit_leg(middle)
        self.assertEqual(out_m["action"], "KEEP")
        self.assertIn("middle_shadow_only", out_m["reasons"])


class TestTicketsLaddersExposure(unittest.TestCase):
    def test_ladder_thresholds_and_gate(self):
        self.assertEqual([analyze.ladder_n_min(m) for m in analyze.LADDER_TARGETS], [44, 53, 59, 66])
        self.assertEqual([analyze.ladder_n_cap(m) for m in analyze.LADDER_TARGETS], [51, 61, 68, 76])
        legs = [make_leg(i, ask=0.90, bid=0.89, game=f"NBA:26DEC10G{i}", date="2026-12-10") for i in range(44)]
        gate = analyze.ladder_gate(legs, 100)
        self.assertTrue(gate["allowed"])
        self.assertGreaterEqual(gate["fair_mult"], 100)
        self.assertFalse(analyze.ladder_gate(legs[:-1], 100)["allowed"])
        self.assertEqual(analyze.ladder_gate(legs[:-1], 100)["reason"], "BELOW_N_MIN")
        legs_high = [make_leg(i, ask=0.95, bid=0.94, game=f"NBA:26DEC10G{i}", date="2026-12-10") for i in range(44)]
        self.assertEqual(analyze.ladder_gate(legs_high, 100)["reason"], "MULTIPLIER_BELOW_TARGET")
        too_many = legs + [make_leg(50 + i, ask=0.90, bid=0.89, game=f"NBA:26DEC10M{i}", date="2026-12-10") for i in range(8)]
        self.assertEqual(analyze.ladder_gate(too_many, 100)["reason"], "ABOVE_N_CAP")
        dirty = copy.deepcopy(legs)
        dirty[0]["clean_v3"] = False
        self.assertEqual(analyze.ladder_gate(dirty, 100)["reason"], "LEG_NOT_V3_CLEAN")

    def test_ticket_validation_dabble_and_kalshi(self):
        legs16 = [make_leg(i, sport="NBA", date="2026-12-10", ask=0.94, bid=0.93,
                           game=f"NBA:26DEC10G{i}", ticker=f"KXNBAPTS-26DEC10G{i}-P{i}-1",
                           player=f"P{i}") for i in range(16)]
        analyze.validate_ticket(legs16, platform="dabble", auto_cash_out=False, stake_dollars=5.0,
                                cap_per_game=3, max_boosters=2)
        for bad in (legs16[:15], legs16 + [make_leg(20, ticker="KXNBAPTS-X-20", game="NBA:G20", player="P20")]):
            with self.assertRaises(ValueError):
                analyze.validate_ticket(bad, platform="dabble", stake_dollars=5.0)
        with self.assertRaises(ValueError):
            analyze.validate_ticket(legs16, platform="dabble", auto_cash_out=True)
        with self.assertRaises(ValueError):
            analyze.validate_ticket(legs16, platform="dabble", stake_dollars=0)
        dup_player = copy.deepcopy(legs16)
        dup_player[1]["player"] = dup_player[0]["player"]
        with self.assertRaises(ValueError):
            analyze.validate_ticket(dup_player, platform="dabble")
        over_cap = copy.deepcopy(legs16)
        for r in over_cap[:4]:
            r["game"] = "NBA:SAMEGAME"
        with self.assertRaises(ValueError):
            analyze.validate_ticket(over_cap, platform="dabble", cap_per_game=3)
        kalshi = legs16[:3]
        analyze.validate_ticket(kalshi, platform="kalshi", protected_picks=True,
                                auto_cash_out=False, stake_dollars=1.0)
        with self.assertRaises(ValueError):
            analyze.validate_ticket(kalshi, platform="kalshi", protected_picks=False)
        with self.assertRaises(ValueError):
            analyze.validate_ticket(kalshi, platform="kalshi", protected_picks=None)
        yes_missing = make_leg(0, sport="NFL", ask=0.97, bid=0.95, leg_type="player_yes",
                               side="yes", ticker="KXNFLPASSYDS-26DEC10G0-P-1*PROT",
                               is_floor=True, clean_v3=True)
        # Valid protected floor passes; missing suffix fails.
        analyze.validate_ticket([yes_missing], platform="kalshi", protected_picks=True)
        bad_yes = copy.deepcopy(yes_missing)
        bad_yes["kalshi_ticker"] = "KXNFLPASSYDS-26DEC10G0-P-1"
        with self.assertRaises(ValueError):
            analyze.validate_ticket([bad_yes], platform="kalshi", protected_picks=True)
        bad_low = copy.deepcopy(yes_missing)
        bad_low["ask"] = 0.95
        bad_low["bid"] = 0.94
        bad_low["mid"] = 0.945
        with self.assertRaises(ValueError):
            analyze.validate_ticket([bad_low], platform="kalshi", protected_picks=True)
        too_many = [make_leg(i, game=f"NBA:26DEC10X{i}", ticker=f"KXNBAPTS-26DEC10X{i}-P{i}-1",
                             player=f"Q{i}") for i in range(121)]
        with self.assertRaises(ValueError):
            analyze.validate_ticket(too_many, platform="kalshi", protected_picks=True)

    def test_same_tier_replacement_never_drops_rung(self):
        capped = make_leg(0, player="Capped", ask=0.97, bid=0.95, leg_type="player_yes",
                          side="yes", ticker="KXNBAPTS-26DEC10A-CAPPED-1*PROT",
                          is_floor=True, clean_v3=True)
        alt = make_leg(1, player="Alt", ask=0.97, bid=0.95, leg_type="player_yes",
                       side="yes", ticker="KXNBAPTS-26DEC10B-ALT-1*PROT",
                       is_floor=True, clean_v3=True)
        tighter = make_leg(2, player="Tighter", ask=0.94, bid=0.93, leg_type="player_no",
                           side="no", ticker="KXNBAPTS-26DEC10C-TIGHT-1", clean_v3=True)
        chosen = analyze.choose_same_tier_replacement(
            [capped, alt, tighter], sport="NBA", date="2026-12-10",
            target_tier=1, capped_players={"Capped"},
        )
        self.assertEqual(chosen["player"], "Alt")
        self.assertEqual(analyze.tier_for_leg(chosen), 1)
        with self.assertRaises(ValueError):
            analyze.choose_same_tier_replacement(
                [capped, tighter], sport="NBA", date="2026-12-10",
                target_tier=1, capped_players={"Capped"},
            )

    def test_ticket_metrics_stake_and_fee(self):
        legs = [
            make_leg(0, game="NBA:G1", ticker="KXNBAPTS-26DEC10G1-P0-1", ask=0.90, bid=0.89),
            make_leg(1, game="NBA:G2", ticker="KXNBAPTS-26DEC10G2-P1-1", ask=0.90, bid=0.89),
        ]
        tm = analyze.ticket_metrics(legs, 1.0)
        fee = 0.07 * 0.81 * 0.19
        self.assertAlmostEqual(tm["product_ask"], 0.81)
        self.assertAlmostEqual(tm["ticket_fee"], fee)
        self.assertAlmostEqual(tm["pnl"], (1.0 - 0.81 - fee) / (0.81 + fee))
        self.assertAlmostEqual(tm["mult_fair"], 1.0 / 0.81)
        loss = copy.deepcopy(legs)
        loss[0]["outcome_hit"] = 0.0
        self.assertAlmostEqual(analyze.ticket_metrics(loss, 1.0)["pnl"], -1.0)
        for bad in (0, -1, float("nan"), float("inf"), True, "1"):
            with self.assertRaises(ValueError):
                analyze.ticket_metrics(legs, bad)
        with self.assertRaises(ValueError):
            analyze.ticket_metrics(legs + [make_leg(2, sport="NFL", ticker="KXNFLPASSYDS-26DEC10G0-P2-1")], 1.0)

    def test_shadow_schemas_and_no_order(self):
        row = make_leg(0, ask=0.94, bid=0.90, outcome=1.0)
        rec = analyze.shadow_leg_record(row)
        for key in ("schema", "sport", "ticker", "series", "mid", "p_leg", "width_c",
                    "flags", "prebet_action", "prebet_reasons", "eligible_v3",
                    "selection_effect", "would_order", "y", "d"):
            self.assertIn(key, rec)
        self.assertEqual(rec["schema"], "cla819.leg_rules.shadow.v1")
        self.assertEqual(rec["selection_effect"], "none_shadow_only")
        self.assertFalse(rec["would_order"])
        self.assertEqual(rec["y"], 1.0)
        self.assertAlmostEqual(rec["d"], 1.0 - 0.94 - 0.07 * 0.94 * 0.06)
        legs16 = [make_leg(i, game=f"NBA:26DEC10G{i}", ticker=f"KXNBAPTS-26DEC10G{i}-P{i}-1",
                           player=f"P{i}", ask=0.94, bid=0.93) for i in range(16)]
        trec = analyze.shadow_ticket_record(legs16, platform="dabble", stake_dollars=5.0)
        self.assertEqual(trec["schema"], "cla819.ticket.shadow.v1")
        self.assertEqual(trec["n_legs"], 16)
        self.assertFalse(trec["would_order"])
        self.assertEqual(trec["selection_effect"], "none_shadow_only")
        self.assertTrue(math.isfinite(trec["d"]))

    def test_independent_pick_and_train_selection(self):
        legs = [
            make_leg(0, game="NBA:G1", ticker="KXNBAPTS-26DEC10G1-A-1", ask=0.94, bid=0.93),
            make_leg(1, game="NBA:G1", ticker="KXNBAPTS-26DEC10G1-B-1", ask=0.93, bid=0.92),
            make_leg(2, game="NBA:G1", ticker="KXNBATOTAL-26DEC10G1-200", ask=0.95, bid=0.94, leg_type="game_total", side="yes", player=""),
            make_leg(3, game="NBA:G1", ticker="KXNBASPREAD-26DEC10G1-T1", ask=0.94, bid=0.93, leg_type="game_team", side="no", player="", stat_family="Spread"),
        ]
        picked = analyze.independent_pick(legs, lambda r: -r["mid"], per_game_cap=2)
        self.assertEqual(len(picked), 2)
        self.assertEqual(sum(r["leg_type"] in ("game_team", "game_total") for r in picked), 1)
        _rows, base, _research, _audit = get_data()
        sels = {s: analyze.select_on_train(base, s) for s in analyze.CORE_SPORTS}
        self.assertEqual(sels["NCAAB"]["variant_id"], "M90_ALL")
        for sport in ("NBA", "NFL", "NHL", "NCAAF", "MLB"):
            self.assertIsNone(sels[sport])
        changed = copy.deepcopy(base)
        for r in changed:
            if r["split"] != "train":
                r["outcome_hit"] = 1.0 - r["outcome_hit"]
        self.assertEqual(analyze.select_on_train(changed, "NCAAB")["variant_id"], "M90_ALL")

    def test_ledger_and_report_shape(self):
        ledger_path = HERE / "variant_ledger.csv"
        self.assertTrue(ledger_path.is_file(), "run analyze.py first")
        with ledger_path.open(encoding="utf-8", newline="") as handle:
            ledger = list(csv.DictReader(handle))
        self.assertEqual(set(ledger[0].keys()), set(analyze.LEDGER_FIELDS))
        self.assertEqual(len(ledger), 648)
        ids = {r["variant_id"] for r in ledger}
        for vid, *_ in analyze.VARIANTS:
            self.assertIn(vid, ids)
        for vid in ("LADDER_100x", "LADDER_250x", "LADDER_500x", "LADDER_1000x",
                    "D16_CAP3", "D16_UNCAPPED", "B3_LE_3_GAME", "B3_GE_4_GAME"):
            self.assertIn(vid, ids)
        selected = [r for r in ledger if r["selected_on_train"] == "True"]
        self.assertEqual(len(selected), 3)
        self.assertTrue(all(r["sport"] == "NCAAB" and r["variant_id"] == "M90_ALL" for r in selected))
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
