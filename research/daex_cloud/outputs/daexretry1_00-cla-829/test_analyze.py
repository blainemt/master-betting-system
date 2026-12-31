#!/usr/bin/env python3
"""Tests for CLA-829 failure-mode postmortem / CLA-803 follow-through."""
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
             age=20.0, team="T1", is_floor=False, gate_ref=True):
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
        "rid": i, "series": series, "ticker_ok": True, "two_sided": 0 < bid < ask < 1,
        "prot_ok": not (leg_type == "player_yes" and not ticker.endswith("*PROT")),
        "base_eligible": True, "research_eligible": True, "is_floor": is_floor,
        "gate_ref": gate_ref,
    }


class TestDataAndScope(unittest.TestCase):
    def test_dataset_hash_scope_and_exclusions(self):
        rows, base, research, audit = get_data()
        self.assertEqual(audit["sha256"], analyze.EXPECTED_SHA)
        self.assertEqual(audit["raw_rows"], 50022)
        self.assertEqual(audit["base"], 47391)
        self.assertEqual(audit["gate_ref"], 20245)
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

    def test_split_cutoff_fee_profit(self):
        self.assertEqual(analyze.split_for_date("2026-09-30"), "train")
        self.assertEqual(analyze.split_for_date("2026-10-01"), "test")
        self.assertEqual(analyze.split_for_date("2026-11-30"), "test")
        self.assertEqual(analyze.split_for_date("2026-12-01"), "holdout")
        self.assertEqual(analyze.split_for_date("2026-12-26"), "holdout")
        self.assertAlmostEqual(analyze.fee_dollars(0.90), 0.0063)
        self.assertAlmostEqual(analyze.leg_profit(1.0, 0.90), 0.0937)
        self.assertAlmostEqual(analyze.leg_profit(0.0, 0.90), -0.9063)
        for bad in (0.0, 1.0, -0.1, 1.2):
            with self.assertRaises(ValueError):
                analyze.fee_dollars(bad)
        row = make_leg(date="2026-12-27")
        audit = analyze.prebet_audit(row)
        self.assertEqual(audit["action"], "DROP")
        self.assertIn("DATE_AFTER_CUTOFF", audit["flags"])


class TestCouplingAndFactor(unittest.TestCase):
    def test_public_pair_coupling_proxy(self):
        rows, _base, _research, _audit = get_data()
        panel = analyze.build_coupling_panel(rows)
        stats = analyze.pair_ratio_stats(panel)
        self.assertIn(("NBA", "holdout"), stats)
        self.assertIn(("NFL", "test"), stats)
        self.assertIn(("NHL", "holdout"), stats)
        nba = stats[("NBA", "holdout")]
        nfl = stats[("NFL", "test")]
        nhl = stats[("NHL", "holdout")]
        self.assertGreater(nba["SS"]["ratio"], 0.8)
        self.assertLess(nba["SS"]["ratio"], 1.2)
        self.assertGreater(nfl["SS"]["ratio"], 0.8)
        self.assertLess(nfl["SS"]["ratio"], 1.2)
        self.assertGreater(nhl["SS"]["ratio"], 1.2)
        self.assertLess(nhl["OT"]["ratio"], 0.8)
        self.assertGreater(nhl["SS"]["observed"], 50)
        self.assertGreater(nhl["SS"]["se_max"], 0)

    def test_factor_model_marginals_and_signs(self):
        legs = [
            make_leg(0, sport="NBA", team="A", ticker="KXNBAPTS-1", ask=0.94, bid=0.93),
            make_leg(1, sport="NBA", game="NBA:26DEC10G0", team="A", ticker="KXNBAPTS-2", ask=0.90, bid=0.89),
        ]
        prod = legs[0]["mid"] * legs[1]["mid"]
        self.assertAlmostEqual(analyze.ticket_p_factor(legs, "NBA"), prod, places=12)
        p_fac, var_fac = analyze._ticket_factor_stats(legs, "NBA")
        self.assertAlmostEqual(p_fac, prod, places=12)
        self.assertAlmostEqual(var_fac, sum(x["mid"] * (1 - x["mid"]) for x in legs), places=12)
        # NHL same-team same-direction positive covariance; same-team opposite negative.
        nhl_a = make_leg(0, sport="NHL", team="T", side="no", leg_type="player_no", ask=0.86, bid=0.85)
        nhl_b = make_leg(1, sport="NHL", team="T", side="no", leg_type="player_no", ask=0.86, bid=0.85)
        nhl_c = make_leg(2, sport="NHL", team="T", side="yes", leg_type="player_yes",
                         ticker="KXNHLPTS-26DEC10G0-C*PROT", ask=0.86, bid=0.85, is_floor=True)
        self.assertGreater(analyze.leg_var_cov(nhl_a, nhl_b, "NHL"), 0)
        self.assertLess(analyze.leg_var_cov(nhl_a, nhl_c, "NHL"), 0)
        self.assertGreater(analyze.leg_var_cov(nhl_a, nhl_b, "NHL"),
                           analyze.leg_var_cov(nhl_a, nhl_c, "NHL"))
        # Independent game-level leg multiplies p_factor by its mid.
        g = make_leg(3, sport="NHL", player="", leg_type="game_total", ticker="KXNHLTOTAL-26DEC10G0-5",
                     ask=0.92, bid=0.91, side="yes")
        joined = analyze.ticket_p_factor([nhl_a, nhl_b, g], "NHL")
        self.assertAlmostEqual(joined, analyze.ticket_p_factor([nhl_a, nhl_b], "NHL") * g["mid"], places=10)

    def test_exposure_cap_and_wave_eval(self):
        legs = [make_leg(i, ticker=f"KXNBAPTS-X-{i}") for i in range(6)]
        tickets = []
        for t in range(4):
            unit = ("2026-12-10", "G", "T", -1)
            tickets.append({"legs": [legs[t], legs[t + 1]], "units": [unit, None],
                            "p": legs[t]["mid"] * legs[t + 1]["mid"]})
        orig = copy.deepcopy(tickets)
        swaps = analyze.exposure_cap(tickets, share=0.5, min_tickets=3)
        self.assertEqual(tickets, orig)  # not mutated
        # cap = max(3, ceil(.5*4)) = 3; only 4th ticket swaps the repeated unit
        self.assertTrue(any(s["ticket"] == 3 for s in swaps))
        swaps_low = analyze.exposure_cap(tickets, share=0.25, min_tickets=2)
        self.assertTrue(any(s["ticket"] == 2 for s in swaps_low))
        self.assertTrue(any(s["ticket"] == 3 for s in swaps_low))
        ev = analyze.evaluate_cap_wave(tickets, share=0.25, min_tickets=2, swap_cost=0.01)
        self.assertLess(ev["delta_pct"], 0)
        self.assertLess(ev["wipe_after"], ev["wipe_before"])
        wa = analyze.wave_exposure_audit(tickets, share=0.25, min_tickets=2, swap_cost=0.01)
        self.assertEqual(wa["schema"], "cla829.wave_exposure_audit.v1")
        self.assertEqual(wa["action"], "FLAG_ONLY")
        self.assertFalse(wa["would_order"])

    def test_dabble16_factor_and_validation(self):
        # Synthetic 16-leg rows with gate_ref; n=16.
        legs = [make_leg(i, sport="NBA", date="2026-12-10", game=f"NBA:26DEC10G{i}",
                         player=f"P{i}", ticker=f"KXNBAPTS-26DEC10G{i}-P{i}-1",
                         ask=0.94, bid=0.93) for i in range(16)]
        rec = analyze.dabble16_factor(legs, "NBA", "2026-12-10")
        self.assertEqual(rec["status"], "BUILT")
        self.assertEqual(rec["n_legs"], 16)
        self.assertAlmostEqual(rec["p_all16_factor"], rec["p_all16_indep"], places=12)
        self.assertEqual(rec["rejection_same_team_opp_dir"] if "rejection_same_team_opp_dir" in rec else rec["rejected_same_team_opp_dir"], 0)
        short = legs[:15]
        self.assertEqual(analyze.dabble16_factor(short, "NBA", "2026-12-10")["status"], "NOT_BUILDABLE")
        # SO pair rejected on Dabble.
        so = copy.deepcopy(legs)
        so[0]["team"] = "A"; so[1]["team"] = "A"
        so[0]["side"] = "no"; so[1]["side"] = "yes"; so[1]["leg_type"] = "player_no"
        audit_d = analyze.validate_ticket(legs[:16], platform="dabble", stake_dollars=1.0)
        self.assertIsNone(audit_d)
        with self.assertRaises(ValueError):
            analyze.validate_ticket(so, platform="dabble", stake_dollars=1.0)
        with self.assertRaises(ValueError):
            analyze.validate_ticket(legs[:15], platform="dabble", stake_dollars=1.0)
        with self.assertRaises(ValueError):
            analyze.validate_ticket(legs + [legs[0]], platform="dabble", stake_dollars=1.0)
        with self.assertRaises(ValueError):
            analyze.validate_ticket(legs, platform="dabble", auto_cash_out=True)
        with self.assertRaises(ValueError):
            analyze.validate_ticket(legs, platform="dabble", stake_dollars=0)
        with self.assertRaises(ValueError):
            analyze.validate_ticket(legs, platform="dabble", stake_dollars=float("nan"))
        # Kalshi: Protected Picks mandatory; *PROT YES mid>=.955; ordinary width/mid.
        kl = legs[:3]
        analyze.validate_ticket(kl, platform="kalshi", protected_picks=True, stake_dollars=1.0)
        with self.assertRaises(ValueError):
            analyze.validate_ticket(kl, platform="kalshi", protected_picks=False)
        with self.assertRaises(ValueError):
            analyze.validate_ticket(kl, platform="kalshi", protected_picks=None)
        yes_ok = make_leg(0, sport="NFL", ask=0.97, bid=0.95, leg_type="player_yes", side="yes",
                          ticker="KXNFLPASSYDS-26DEC10G0-P-1*PROT", is_floor=True)
        analyze.validate_ticket([yes_ok], platform="kalshi", protected_picks=True)
        yes_missing = copy.deepcopy(yes_ok)
        yes_missing["kalshi_ticker"] = "KXNFLPASSYDS-26DEC10G0-P-1"
        with self.assertRaises(ValueError):
            analyze.validate_ticket([yes_missing], platform="kalshi", protected_picks=True)
        yes_low = make_leg(0, sport="NFL", ask=0.95, bid=0.94, leg_type="player_yes", side="yes",
                           ticker="KXNFLPASSYDS-26DEC10G0-P-1*PROT", is_floor=True)
        with self.assertRaises(ValueError):
            analyze.validate_ticket([yes_low], platform="kalshi", protected_picks=True)
        wide = make_leg(0, ask=0.95, bid=0.89)
        with self.assertRaises(ValueError):
            analyze.validate_ticket([wide], platform="kalshi", protected_picks=True)

    def test_audit_flags_and_shadow_schemas(self):
        self.assertEqual(analyze.parse_ticker("KXNBAPTS-X*PROT", "NBA", "player_yes", "yes")["class_canon"], "PROT_FLOOR_YES")
        p = analyze.parse_ticker("KXNBAPTS-X", "NBA", "player_yes", "yes")
        self.assertIn("YES_PLAYER_PROP_WITHOUT_PROT", p["flags"])
        self.assertEqual(analyze.parse_ticker("KXNHLPTS-X", "NHL", "player_no", "no")["class_canon"], "PROP_CEILING_NO")
        self.assertEqual(analyze.parse_ticker("KXNBATOTAL-X", "NBA", "game_total", "no")["class_canon"], "GAME_LEVEL")
        clean = make_leg(0, ask=0.94, bid=0.93, outcome=1.0)
        self.assertEqual(analyze.prebet_audit(clean)["action"], "KEEP")
        ncaab = make_leg(0, sport="NCAAB", leg_type="game_team", player="", side="no",
                         ticker="KXNCAAMBSPREAD-26DEC10G0-T1")
        self.assertEqual(analyze.prebet_audit(ncaab, live_ticket=True)["action"], "DROP")
        self.assertIn("NCAAB_LIVE_BLOCKED", analyze.prebet_audit(ncaab, live_ticket=True)["flags"])
        self.assertEqual(analyze.prebet_audit(ncaab, live_ticket=False)["action"], "KEEP")
        prot_low = make_leg(0, leg_type="player_yes", side="yes", ask=0.95, bid=0.94,
                            ticker="KXNBAPTS-26DEC10G0-P0*PROT", is_floor=False)
        self.assertIn("PROT_BELOW_955_SWAP_PLAYER", analyze.prebet_audit(prot_low)["flags"])
        prot_ok = make_leg(0, leg_type="player_yes", side="yes", ask=0.97, bid=0.95,
                           ticker="KXNBAPTS-26DEC10G0-P0*PROT", is_floor=True)
        self.assertEqual(analyze.prebet_audit(prot_ok)["action"], "KEEP")
        stale = make_leg(0, age=121.0)
        self.assertEqual(analyze.prebet_audit(stale)["action"], "REQUOTE")
        one = make_leg(0, ask=0.85, bid=0.0)
        self.assertEqual(analyze.prebet_audit(one)["action"], "REQUOTE")
        rec = analyze.shadow_leg_record(clean)
        for key in ("schema", "sport", "date", "ticker", "class_canon", "flags", "action",
                    "selection_effect", "would_order", "y", "d"):
            self.assertIn(key, rec)
        self.assertEqual(rec["schema"], "cla829.prebet_audit.v1")
        self.assertEqual(rec["selection_effect"], "none_shadow_only")
        self.assertFalse(rec["would_order"])
        self.assertAlmostEqual(rec["d"], 1.0 - 0.94 - 0.07 * 0.94 * 0.06)
        trows = [make_leg(i, ask=0.90, bid=0.89) for i in range(2)]
        trec = analyze.ticket_factor_audit(trows, "NBA")
        self.assertEqual(trec["schema"], "cla829.ticket_factor_audit.v1")
        self.assertFalse(trec["would_order"])
        self.assertAlmostEqual(trec["p_indep"], 0.895 * 0.895)

    def test_metrics_and_train_selection(self):
        r1 = make_leg(0, ask=0.94, bid=0.90, outcome=1.0, date="2026-11-01")
        r2 = make_leg(1, ask=0.94, bid=0.90, outcome=0.0, date="2026-11-02")
        m = analyze.compute_metrics([r1, r2])
        self.assertAlmostEqual(m["calib_gap"], 0.5 - 0.92)
        self.assertAlmostEqual(m["brier"], ((1 - 0.92) ** 2 + (0 - 0.92) ** 2) / 2)
        self.assertAlmostEqual(analyze.cluster_se([1.0, 0.0], ["a", "b"]), 0.5)
        self.assertTrue(math.isnan(analyze.cluster_se([1.0], ["a"])))
        rows, base, _research, _audit = get_data()
        sels = {s: analyze.select_on_train(base, s) for s in analyze.CORE_SPORTS}
        self.assertEqual(sels["NCAAB"]["variant_id"], "LOOSEN_NO_WIDTH")
        for s in ("NBA", "NFL", "NHL", "NCAAF", "MLB"):
            self.assertIsNone(sels[s])
        changed = copy.deepcopy(base)
        for r in changed:
            if r["split"] != "train":
                r["outcome_hit"] = 1.0 - r["outcome_hit"]
        self.assertEqual(analyze.select_on_train(changed, "NCAAB")["variant_id"], "LOOSEN_NO_WIDTH")

    def test_ledger_and_report_shape(self):
        ledger_path = HERE / "variant_ledger.csv"
        self.assertTrue(ledger_path.is_file(), "run analyze.py first")
        with ledger_path.open(encoding="utf-8", newline="") as handle:
            ledger = list(csv.DictReader(handle))
        self.assertEqual(set(ledger[0].keys()), set(analyze.LEDGER_FIELDS))
        self.assertEqual(len(ledger), 570)
        ids = {r["variant_id"] for r in ledger}
        for vid in ("REF_GATE", "FIX_FRESH", "FIX_WIDTH3", "LOOSEN_NO_WIDTH", "LOOSEN_MID85",
                    "RESEARCH_YES_MISSING_PROT", "T_REF_5LEG", "D16_REF_CAP2_SO",
                    "S803_CAP_0.5_3_COST_1C", "T_REF_POSTMORTEM_MODEL"):
            self.assertIn(vid, ids)
        selected = [r for r in ledger if r["selected_on_train"] == "True"]
        self.assertEqual(len(selected), 3)
        self.assertTrue(all(r["sport"] == "NCAAB" and r["variant_id"] == "LOOSEN_NO_WIDTH" for r in selected))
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
