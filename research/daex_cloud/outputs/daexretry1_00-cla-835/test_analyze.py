#!/usr/bin/env python3
"""Tests for CLA-835 CLA-799 failure-mode/postmortem prototype."""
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
                      base=[r for r in rows if r["base_eligible"]],
                      research=[r for r in rows if r["research_eligible"]])
    return _CACHE["rows"], _CACHE["base"], _CACHE["research"], _CACHE["audit"]


def make_leg(i=0, *, sport="NBA", date="2026-12-10", ask=0.94, bid=None,
             leg_type="player_no", side="no", player=None, game=None,
             ticker=None, series=None, stat_family="PTS", outcome=1.0,
             age=20.0, team="T1", is_floor_r1=False, base_eligible=True,
             research_eligible=True):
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
    fee = analyze.fee_dollars(ask)
    return {
        "sport": sport, "date": date, "game": game, "player": player or "",
        "team": team, "stat_family": stat_family, "leg_type": leg_type,
        "kalshi_ticker": ticker, "side": side, "bid": bid, "ask": ask,
        "outcome_hit": outcome, "quote_minutes_before_start": age, "age": age,
        "mid": mid, "width_c": round(100 * (ask - bid), 6), "fee": fee,
        "profit": outcome - ask - fee, "split": analyze.split_for_date(date),
        "rid": i, "series": series, "ticker_ok": True,
        "two_sided": 0 < bid < ask < 1,
        "prot_ok": not (leg_type == "player_yes" and not ticker.endswith("*PROT")),
        "base_eligible": base_eligible, "research_eligible": research_eligible,
        "is_prot_yes": leg_type == "player_yes" and ticker.endswith("*PROT"),
        "is_floor_r1": is_floor_r1 or (leg_type == "player_yes" and ticker.endswith("*PROT") and ask >= 0.96),
        "v1_proxy_drop": mid <= ask - 0.03 + 1e-12,
        "v1_proxy_keep": not (mid <= ask - 0.03 + 1e-12),
        "band": 0.90 <= ask < 0.96,
        "base_band": bool(base_eligible and 0.90 <= ask < 0.96),
    }


class TestDataAndScope(unittest.TestCase):
    def test_dataset_hash_scope_counts(self):
        rows, base, research, audit = get_data()
        self.assertEqual(audit["sha256"], analyze.EXPECTED_SHA)
        self.assertEqual(audit["raw_rows"], 50022)
        self.assertEqual(audit["base"], 47391)
        self.assertEqual(audit["base_band"], 28388)
        self.assertEqual(audit["v1_proxy_drop"], 3316)
        self.assertEqual(audit["min_date"], "2025-11-03")
        self.assertEqual(audit["max_date"], "2026-12-26")
        self.assertEqual(audit["out_of_core"], 0)
        self.assertEqual(audit["after_cutoff"], 0)
        self.assertEqual(audit["ticker_mismatch"], 0)
        self.assertEqual(audit["yes_missing_prot"], 2620)
        self.assertEqual(audit["prot_tickers"], 0)
        self.assertEqual(audit["one_sided"], 11)
        self.assertEqual(audit["conflicts"], 16)
        self.assertEqual(audit["conflict_rows"], 32)
        self.assertEqual(audit["yes_by_sport"], {"NBA": 2048, "NFL": 571, "NHL": 1})
        self.assertEqual(audit["yes_by_split"], {"train": 33, "test": 538, "holdout": 2049})
        self.assertEqual(set(audit["sports"]), {"NBA", "NFL", "NHL", "NCAAB", "NCAAF"})
        self.assertEqual(sum(1 for r in base if r["sport"] == "MLB"), 0)
        self.assertEqual(sum(1 for r in base if r["leg_type"] == "player_yes"), 0)
        self.assertEqual(len(rows), 50022)

    def test_split_fee_profit_cutoff(self):
        self.assertEqual(analyze.split_for_date("2026-09-30"), "train")
        self.assertEqual(analyze.split_for_date("2026-10-01"), "test")
        self.assertEqual(analyze.split_for_date("2026-11-30"), "test")
        self.assertEqual(analyze.split_for_date("2026-12-01"), "holdout")
        self.assertEqual(analyze.split_for_date("2026-12-26"), "holdout")
        self.assertAlmostEqual(analyze.fee_dollars(0.90), 0.0063)
        self.assertAlmostEqual(analyze.leg_profit(1.0, 0.90), 0.0737 if False else 0.0937)
        self.assertAlmostEqual(analyze.leg_profit(0.0, 0.90), -0.9063)
        for bad in (0.0, 1.0, -0.1, 1.2):
            with self.assertRaises(ValueError):
                analyze.fee_dollars(bad)
        row = make_leg(date="2026-12-27", base_eligible=False)
        # Date cutoff is enforced by loader/base eligibility; direct gate checks handle sport/status/etc.
        self.assertFalse(row["base_eligible"])
        self.assertEqual(analyze.gate_live(row, 0.0), "BLOCK_PLAYER_NO_CEILING")


class TestPublicPostmortem(unittest.TestCase):
    def test_v1_proxy_effect_and_selection(self):
        rows, base, research, audit = get_data()
        # V1-like wide proxy should be worse than kept in NCAAB test / NCAAF test.
        for sport in ("NCAAB", "NCAAF"):
            sub = [r for r in base if r["sport"] == sport and r["split"] == "test" and r["base_band"]]
            drop = [r for r in sub if r["v1_proxy_drop"]]
            keep = [r for r in sub if r["v1_proxy_keep"]]
            self.assertGreater(len(drop), 100)
            self.assertLess(mean_hit_ask(drop), mean_hit_ask(keep))
        sels = {s: analyze.select_on_train(base, s) for s in analyze.CORE_SPORTS}
        self.assertEqual(sels["NCAAB"]["variant_id"], "BAND_FRESH")
        for s in ("NBA", "NFL", "NHL", "NCAAF", "MLB"):
            self.assertIsNone(sels[s])
        changed = copy.deepcopy(base)
        for r in changed:
            if r["split"] != "train":
                r["outcome_hit"] = 1.0 - r["outcome_hit"]
        self.assertEqual(analyze.select_on_train(changed, "NCAAB")["variant_id"], "BAND_FRESH")

    def test_metrics_and_cluster_se(self):
        r1 = make_leg(0, ask=0.94, bid=0.90, outcome=1.0, date="2026-11-01")
        r2 = make_leg(1, ask=0.94, bid=0.90, outcome=0.0, date="2026-11-02")
        m = analyze.compute_metrics([r1, r2])
        self.assertAlmostEqual(m["calib_gap"], 0.5 - 0.92)
        self.assertAlmostEqual(m["brier"], ((1 - 0.92) ** 2 + (0 - 0.92) ** 2) / 2)
        self.assertAlmostEqual(analyze.cluster_se([1.0, 0.0], ["a", "b"]), 0.5)
        self.assertTrue(math.isnan(analyze.cluster_se([1.0], ["a"])))

    def test_ledger_shape(self):
        p = HERE / "variant_ledger.csv"
        self.assertTrue(p.is_file(), "run analyze.py first")
        with p.open(encoding="utf-8", newline="") as h:
            ledger = list(csv.DictReader(h))
        self.assertEqual(set(ledger[0].keys()), set(analyze.LEDGER_FIELDS))
        self.assertEqual(len(ledger), 594)
        ids = {r["variant_id"] for r in ledger}
        for vid in ("REF_BAND", "V1_PROXY_VETO", "V1_PROXY_DROP", "ASK95_STD_HIGH",
                    "LOOSE_ALL_BASE", "T_REF_BAND_5", "D16_REF", "SIZE_16"):
            self.assertIn(vid, ids)
        selected = [r for r in ledger if r["selected_on_train"] == "True"]
        self.assertEqual(len(selected), 3)
        self.assertTrue(all(r["sport"] == "NCAAB" and r["variant_id"] == "BAND_FRESH" for r in selected))
        self.assertTrue(all("RESEARCH_ONLY" in r["verdict"] for r in selected))
        self.assertEqual([r for r in ledger if r["sport"] == "MLB" and r["n"] not in ("", "0")], [])
        self.assertFalse(any("LIVE_APPROVED" in r["verdict"] for r in ledger))


class TestGatesAndAuditContract(unittest.TestCase):
    def test_v1_gate_l2_and_l1_freeze(self):
        self.assertEqual(analyze.v1_gate(0.91, 0.94, 1), "NOT_EVALUATED_L2")
        self.assertEqual(analyze.v1_gate(0.91, 0.94, 2), "VET")
        self.assertEqual(analyze.v1_gate(0.91, 0.94, 2), "VET")  # 0.91 <= 0.94-0.03
        self.assertEqual(analyze.v1_gate(0.92, 0.94, 2), "PASS")
        caps = [
            {"ts": 10, "two_sided": True, "ticker": "A"},
            {"ts": 5, "two_sided": False, "ticker": "B"},
            {"ts": 20, "two_sided": True, "ticker": "C"},
        ]
        self.assertEqual(analyze.first_open_capture(caps, now=15)["ticker"], "A")
        self.assertIsNone(analyze.first_open_capture([{"ts": 20, "two_sided": True}], now=15))

    def test_gate_live_shadow_and_dabble_flags(self):
        base_row = make_leg(0, ask=0.94, bid=0.93, leg_type="player_yes", side="yes",
                            ticker="KXNBAPTS-26DEC10G0-P0*PROT")
        self.assertEqual(analyze.gate_live(base_row, 0.0), "BLOCK_R1_floor_96c")
        r1 = make_leg(0, ask=0.97, bid=0.95, leg_type="player_yes", side="yes",
                      ticker="KXNBAPTS-26DEC10G0-P0*PROT", is_floor_r1=True)
        self.assertEqual(analyze.gate_live(r1, 0.0), "R1_PASS")
        self.assertEqual(analyze.gate_shadow(r1, 0.99, 3), "R1")
        missing = make_leg(0, ask=0.94, bid=0.93, leg_type="player_yes", side="yes",
                           ticker="KXNBAPTS-26DEC10G0-P0")
        self.assertEqual(analyze.gate_live(missing, 0.0), "BLOCK_YES_PROP_NOT_PROT")
        no_ceiling = make_leg(0, ask=0.94, bid=0.93, leg_type="player_no", side="no")
        self.assertEqual(analyze.gate_live(no_ceiling, 0.0), "BLOCK_PLAYER_NO_CEILING")
        ncaab = make_leg(0, sport="NCAAB", ask=0.94, bid=0.93, leg_type="player_no",
                         ticker="KXNCAAMBPTS-26DEC10G0-P0")
        self.assertEqual(analyze.gate_live(ncaab, 0.0), "BLOCK_NCAAB_LIVE")
        out = make_leg(0, ask=0.97, bid=0.95, leg_type="player_yes", side="yes",
                       ticker="KXNBAPTS-26DEC10G0-P0*PROT", is_floor_r1=True)
        out["self_status"] = "Out"
        self.assertEqual(analyze.gate_live(out, 0.0), "BLOCK_SELF_STATUS")
        game = make_leg(0, leg_type="game_total", side="no", player="", ticker="KXNBATOTAL-1")
        self.assertEqual(analyze.gate_live(game, 0.0), "BLOCK_NON_PLAYER_LEG")
        self.assertEqual(analyze.gate_shadow(base_row, 0.90, 1), "NOT_EVALUATED_L2")
        self.assertEqual(analyze.gate_shadow(base_row, 0.90, 3), "V1_BLOCK")
        self.assertEqual(analyze.gate_shadow(make_leg(ask=0.88, bid=0.87), 0.89, 3), "LT90_BLOCK")
        self.assertEqual(analyze.dabble_flag(base_row, 0.99, 3), "OK")
        self.assertEqual(analyze.dabble_flag(base_row, 0.90, 3), "SWAP_V1")
        self.assertEqual(analyze.dabble_flag(base_row, 0.99, 1), "SWAP_L2_UNEVALUATED")
        base_row["self_status"] = "DTD"
        self.assertEqual(analyze.dabble_flag(base_row, 0.99, 3), "SWAP_SELF_STATUS")

    def test_dabble_slip_and_staleness_and_caps(self):
        legs = [make_leg(i, game=f"NBA:26DEC10G{i}", ticker=f"KXNBAPTS-26DEC10G{i}-P{i}-1",
                         player=f"P{i}", ask=0.94, bid=0.93) for i in range(16)]
        self.assertTrue(analyze.dabble_slip_check(legs)["ok"])
        with self.assertRaises(ValueError):
            analyze.dabble_slip_check(legs[:15])
        with self.assertRaises(ValueError):
            analyze.dabble_slip_check(legs + [make_leg(50, ticker="KXNBAPTS-X-P50", player="P50")])
        dup = copy.deepcopy(legs)
        dup[1]["player"] = dup[0]["player"]
        dup[1]["stat_family"] = dup[0]["stat_family"]
        with self.assertRaises(ValueError):
            analyze.dabble_slip_check(dup)
        mixed = copy.deepcopy(legs)
        mixed[0]["sport"] = "NFL"
        with self.assertRaises(ValueError):
            analyze.dabble_slip_check(mixed)
        ok, reasons = analyze.placement_staleness_ok(ask_age_s=60, twin_age_s=900,
                                                     injury_age_s=900, minutes_to_tip=120)
        self.assertTrue(ok)
        ok2, reasons2 = analyze.placement_staleness_ok(ask_age_s=61, twin_age_s=901,
                                                       injury_age_s=901, minutes_to_tip=60)
        self.assertFalse(ok2)
        self.assertIn("ask_age_gt_60s", reasons2)
        self.assertIn("twin_age_gt_15m", reasons2)
        self.assertIn("injury_age_gt_15m", reasons2)
        ok3, _ = analyze.placement_staleness_ok(ask_age_s=0, twin_age_s=0,
                                                injury_age_s=9999, minutes_to_tip=180)
        self.assertTrue(ok3)
        cands = [
            {"sport": "NBA", "date": "2026-12-10", "tier": 1, "player": "Capped", "mid": 0.97,
             "width_c": 1, "kalshi_ticker": "A", "status": "Active"},
            {"sport": "NBA", "date": "2026-12-10", "tier": 1, "player": "Alt", "mid": 0.96,
             "width_c": 1, "kalshi_ticker": "B", "status": "Active"},
            {"sport": "NBA", "date": "2026-12-10", "tier": 2, "player": "Tighter", "mid": 0.94,
             "width_c": 1, "kalshi_ticker": "C", "status": "Active"},
        ]
        chosen = analyze.choose_same_tier_replacement(
            cands, sport="NBA", date="2026-12-10", target_tier=1, capped_players={"Capped"}
        )
        self.assertEqual(chosen["player"], "Alt")
        with self.assertRaises(ValueError):
            analyze.choose_same_tier_replacement(
                [cands[0], cands[2]], sport="NBA", date="2026-12-10",
                target_tier=1, capped_players={"Capped"},
            )

    def test_prebet_audit_contract(self):
        r1 = {"gate_live": "R1_PASS", "player": "A", "fam": "PTS"}
        self.assertEqual(analyze.prebet_audit([r1], protected_picks=True, relint_games=set(), stale=False), "PASS")
        self.assertEqual(analyze.prebet_audit([r1], protected_picks=False, relint_games=set(), stale=False), "BLOCK")
        self.assertEqual(analyze.prebet_audit([{"gate_live": "BLOCK_R1_floor_96c"}],
                                              protected_picks=True, relint_games=set(), stale=False), "BLOCK")
        dup = [r1, {"gate_live": "R1_PASS", "player": "A", "fam": "PTS"}]
        self.assertEqual(analyze.prebet_audit(dup, protected_picks=True, relint_games=set(), stale=False), "BLOCK")
        self.assertEqual(analyze.prebet_audit([r1], protected_picks=True, relint_games={"G1"}, stale=False), "REBUILD")
        self.assertEqual(analyze.prebet_audit([r1], protected_picks=True, relint_games=set(), stale=True), "RETRY_QUOTE")

    def test_injury_partial_pull_returns_and_relint(self):
        snaps = []
        # 5-team snapshots; one partial pull with 1 team should be dropped.
        for idx in range(4):
            teams = {f"T{j}": {f"P{j}": "Active"} for j in range(5)}
            if idx == 0:
                teams["T1"] = {"P1": "Out", "P2": "Active"}
            snaps.append({"ts": idx, "teams": teams})
        snaps.insert(1, {"ts": 1, "teams": {"T0": {"P0": "Active"}}})  # partial pull
        filtered = analyze.filter_partial_snapshots(snaps)
        self.assertTrue(all(len(s["teams"]) >= 5 for s in filtered))
        # Persistent removal after snapshot 0: use consecutive real snapshots; P1 absent in both later snapshots.
        s0 = {"ts": 0, "teams": {f"T{j}": {f"P{j}": "Active"} for j in range(5)}}
        s0["teams"]["T1"] = {"P1": "Out", "P2": "Active"}
        s1 = {"ts": 1, "teams": {f"T{j}": {f"P{j}": "Active"} for j in range(5)}}
        s1["teams"]["T1"] = {"P2": "Active"}
        s2 = {"ts": 2, "teams": {f"T{j}": {f"P{j}": "Active"} for j in range(5)}}
        s2["teams"]["T1"] = {"P2": "Active"}
        events = analyze.detect_returns([s0, s1, s2])
        self.assertTrue(any(e["player"] == "P1" for e in events))
        # One-snapshot disappearance does not count as a return.
        s1_back = {"ts": 1, "teams": {f"T{j}": {f"P{j}": "Active"} for j in range(5)}}
        s1_back["teams"]["T1"] = {"P1": "Active", "P2": "Active"}
        self.assertFalse(any(e["player"] == "P1" for e in analyze.detect_returns([s0, s1_back, s2])))
        evs = [{"team": "T1", "ts": 5}]
        self.assertTrue(analyze.relint_required(evs, teams={"T1"}, last_lint_ts=0, now=10))
        self.assertFalse(analyze.relint_required(evs, teams={"T2"}, last_lint_ts=0, now=10))
        self.assertFalse(analyze.relint_required(evs, teams={"T1"}, last_lint_ts=6, now=10))

    def test_shadow_schema_and_killed_steam(self):
        row = make_leg(0, ask=0.94, bid=0.93, ticker="KXNBAPTS-X-P0", outcome=1.0)
        rec = analyze.shadow_leg_v2(
            row, pwf_open=0.95, book_open_nb=3,
            gate_live_state="R1_PASS", gate_shadow_state="R2_KEPT",
            dabble_flag_state="OK", now=0.0,
        )
        for key in ("schema", "ticker", "sport", "ask_used", "pwf_open", "v1_state",
                    "steam_rescue_status", "gate_live", "gate_shadow", "dabble_flag",
                    "selection_effect", "would_order", "y"):
            self.assertIn(key, rec)
        self.assertEqual(rec["schema"], "cla799.live_sharp_leg.v2")
        self.assertEqual(rec["steam_rescue_status"], "KILLED_OOS_CLA799")
        self.assertEqual(rec["selection_effect"], "none_shadow_only")
        self.assertFalse(rec["would_order"])
        self.assertEqual(rec["y"], 1.0)

    def test_report_first_line_and_lf(self):
        first = ("historical results can only KILL an idea or NOMINATE it for a forward paper test. "
                 "Nothing goes live without Blaine's approval.")
        for name in ("report.md", "analyze.py", "test_analyze.py", "variant_ledger.csv"):
            data = (HERE / name).read_bytes()
            self.assertNotIn(b"\r\n", data, f"{name} must use LF")
        report = (HERE / "report.md").read_text(encoding="utf-8")
        self.assertEqual(report.splitlines()[0], first)


def mean_hit_ask(rows):
    return sum(r["outcome_hit"] - r["ask"] for r in rows) / len(rows)


if __name__ == "__main__":
    unittest.main(verbosity=2)
