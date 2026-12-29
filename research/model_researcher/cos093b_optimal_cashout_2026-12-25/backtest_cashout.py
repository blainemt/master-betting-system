#!/usr/bin/env python3
"""CoS-093B Two-Track OOS Backtest for Optimal Live Cash-Out Trigger.

Read-only inputs:
  - research/live_tracker/history/*.json (live minute-by-minute Kalshi parlay trajectories)
  - data/real_kalshi_combos.jsonl (real fills, stakes, payouts, settlements, regrades)

Zero translated_main_fair rows, zero DB writes, zero network/API calls.
"""
from __future__ import annotations

import gc
import glob
import json
import math
import os
import random
import statistics
import sys
from collections import defaultdict
from typing import Any, Dict, List, Optional, Tuple

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)

from cashout_trigger_rule import (  # noqa: E402
    evaluate_cashout,
    expected_delta_log_wealth,
    load_config,
)

BANKROLLS = [15.0, 50.0, 250.0, 558.0, 1000.0]
HAIRCUTS = [0.00, 0.05, 0.10, 0.15, 0.20]
RULES = [
    "R0_HOLD",
    "R1_EXACT_KELLY_LOG",
    "R2_FRAC_KELLY_GAMMA05",
    "R3_CONSERVATIVE_KELLY_VOL_PENALTY",
    "R4_STATIC_MULTIPLE_LOCK",
]
BOOTSTRAP_B = 2000
MC_WORLDS = 2000
SEED = 20261225


def load_ledger() -> Tuple[Dict[str, Dict[str, Any]], Dict[str, Dict[str, Any]], Dict[str, Dict[str, Any]], Dict[str, Dict[str, Any]]]:
    tickets: Dict[str, Dict[str, Any]] = {}
    by_tag: Dict[str, Dict[str, Any]] = {}
    by_order8: Dict[str, Dict[str, Any]] = {}
    by_suffix6: Dict[str, Dict[str, Any]] = {}

    path = os.path.join(ROOT, "data", "real_kalshi_combos.jsonl")
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            o = json.loads(line)
            tkr = o.get("ticker") or o.get("market_ticker") or ""
            tag = o.get("tag") or o.get("name") or ""
            oid = o.get("order_id") or o.get("rfq_id") or ""
            key = tkr or tag or oid
            if not key:
                continue
            rec = tickets.setdefault(key, {"ticker": tkr, "tag": tag})
            for k in (
                "slate_date", "stake", "max_payout", "contracts", "cost",
                "won", "result", "revenue", "payout", "pnl", "yes_price",
                "fees", "n_legs", "n_hit", "n_missed_final", "order_id",
                "closed_pt", "legs",
            ):
                if k in o and o[k] is not None:
                    if k == "won" and o.get("result") == "sold":
                        rec["sold"] = True
                        rec["sold_rev"] = o.get("revenue", o.get("payout"))
                        rec["sold_yes_price"] = o.get("yes_price")
                        rec["sold_fees"] = o.get("fees")
                    elif k == "n_missed_final":
                        rec["n_missed_final"] = o[k]
                    elif k == "won" and rec.get("sold"):
                        pass
                    else:
                        rec[k] = o[k]
            if o.get("result") == "sold":
                rec["sold"] = True
                rec["sold_rev"] = o.get("revenue", o.get("payout"))
                rec["sold_yes_price"] = o.get("yes_price")
                rec["sold_fees"] = o.get("fees")
            if tag:
                by_tag[tag] = rec
            if oid and len(oid) >= 8:
                by_order8[oid[:8]] = rec
            if tkr and len(tkr) >= 6:
                by_suffix6[tkr[-6:]] = rec
    return tickets, by_tag, by_order8, by_suffix6


def build_deduplicated_panel() -> List[Dict[str, Any]]:
    _, by_tag, by_order8, by_suffix6 = load_ledger()

    def lookup(nm: str) -> Optional[Dict[str, Any]]:
        parts = [p.strip() for p in nm.split("\u00b7")]
        tag = parts[0]
        oid8 = parts[1] if len(parts) > 1 else ""
        if tag in by_tag:
            return by_tag[tag]
        if oid8 and oid8 in by_order8:
            return by_order8[oid8]
        if tag in by_suffix6:
            return by_suffix6[tag]
        return None

    hist_files = sorted(glob.glob(os.path.join(ROOT, "research", "live_tracker", "history", "*.json")))
    by_ticker_pts: Dict[str, List[Tuple[str, Optional[float], int, int, int, str]]] = defaultdict(list)
    by_ticker_meta: Dict[str, Dict[str, Any]] = {}

    for hf in hist_files:
        bn = os.path.basename(hf)
        dstr = bn[:8]
        tstr = bn[9:13]
        try:
            with open(hf, "r", encoding="utf-8") as f:
                d = json.load(f)
        except Exception:
            continue
        for r in d.get("rows", []):
            if str(r.get("platform", "")).lower() != "kalshi":
                continue
            nm = str(r.get("name", ""))
            rec = lookup(nm)
            if not rec:
                continue
            tkr = rec.get("ticker") or nm
            by_ticker_pts[tkr].append((
                f"{dstr}_{tstr}",
                r.get("hit_pct"),
                int(r.get("won") or 0),
                int(r.get("lost") or 0),
                int(r.get("open") or 0),
                str(r.get("status") or ""),
            ))
            if tkr not in by_ticker_meta:
                by_ticker_meta[tkr] = {
                    "ticker": tkr,
                    "tag": rec.get("tag") or nm,
                    "slate_date": rec.get("slate_date") or f"{dstr[:4]}-{dstr[4:6]}-{dstr[6:8]}",
                    "stake": float(rec.get("stake") or rec.get("cost") or 0.0),
                    "max_payout": float(rec.get("max_payout") or rec.get("contracts") or 0.0),
                    "sold": bool(rec.get("sold", False)),
                    "sold_yes_price": rec.get("sold_yes_price"),
                    "sold_rev": rec.get("sold_rev"),
                    "sold_fees": rec.get("sold_fees"),
                    "n_missed_final": rec.get("n_missed_final"),
                    "won_field": rec.get("won"),
                    "legs": rec.get("legs") or [],
                }

    panel: List[Dict[str, Any]] = []
    for tkr, meta in sorted(by_ticker_meta.items()):
        if meta["stake"] <= 0.0 or meta["max_payout"] <= 0.0:
            continue
        pts = sorted(by_ticker_pts[tkr], key=lambda x: x[0])
        dedup_pts: Dict[str, Tuple[str, Optional[float], int, int, int, str]] = {}
        for p in pts:
            ts = p[0]
            if ts not in dedup_pts or p[2] > dedup_pts[ts][2]:
                dedup_pts[ts] = p
        ordered = [dedup_pts[k] for k in sorted(dedup_pts)]

        if meta["n_missed_final"] is not None:
            hold_win: Optional[bool] = (int(meta["n_missed_final"]) == 0)
        elif not meta["sold"] and meta["won_field"] is not None:
            hold_win = bool(meta["won_field"])
        elif any(p[3] > 0 for p in ordered):
            hold_win = False
        elif any(p[4] == 0 and p[3] == 0 and p[2] > 0 for p in ordered):
            hold_win = True
        else:
            hold_win = None

        alive_pts = [
            {"ts": p[0], "hit_pct": float(p[1]), "won": p[2], "lost": p[3], "open": p[4]}
            for p in ordered
            if p[3] == 0 and p[4] > 0 and p[1] is not None and 0.0 < float(p[1]) < 100.0
        ]
        meta["hold_win"] = hold_win
        meta["alive_pts"] = alive_pts
        meta["max_live_p"] = max((x["hit_pct"] / 100.0 for x in alive_pts), default=0.0)
        panel.append(meta)

    return panel


def date_clustered_bootstrap_ci(
    date_values: Dict[str, float],
    n_boot: int = BOOTSTRAP_B,
    seed: int = SEED,
) -> Tuple[float, float, float]:
    dates = sorted(date_values.keys())
    if not dates:
        return 0.0, 0.0, 0.0
    vals = [date_values[d] for d in dates]
    total = sum(vals)
    rng = random.Random(seed)
    n = len(vals)
    boots = []
    for _ in range(n_boot):
        s = 0.0
        for _ in range(n):
            s += vals[rng.randrange(n)]
        boots.append(s)
    boots.sort()
    lo = boots[int(0.025 * n_boot)]
    hi = boots[int(0.975 * n_boot)]
    return total, lo, hi


def simulate_ticket_rule(
    ticket: Dict[str, Any],
    w0: float,
    haircut: float,
    cfg: Dict[str, Any],
) -> Dict[str, Any]:
    stake = ticket["stake"]
    max_p = ticket["max_payout"]
    for pt in ticket["alive_pts"]:
        p_live = pt["hit_pct"] / 100.0
        bid_p = p_live * (1.0 - haircut)
        live_bid_usd = max_p * bid_p
        n_open = max(1, int(pt["open"]))
        dummy_legs = [{"live_p": p_live ** (1.0 / n_open)}] * n_open
        dec = evaluate_cashout(
            bankroll_usd=w0,
            stake_usd=stake,
            max_payout_usd=max_p,
            live_bid_usd=live_bid_usd,
            remaining_legs=dummy_legs,
            config=cfg,
            p_rem_override=p_live,
        )
        if dec.action == "CASH_OUT":
            return {
                "triggered": True,
                "ts": pt["ts"],
                "p_live": p_live,
                "net_cashout": dec.net_cashout_usd,
                "fee": dec.fee_usd,
                "ce_hold": dec.ce_hold_usd,
                "dlog_eff": dec.delta_log_wealth,
                "dlog_raw": dec.delta_log_wealth_raw,
                "ev_gap": dec.ev_gap_usd,
            }
    return {"triggered": False}


def run_track_b_mc(
    panel: List[Dict[str, Any]],
    w0: float,
    haircut: float,
    p_scale: float,
    rule_cfgs: Dict[str, Dict[str, Any]],
) -> Dict[str, Any]:
    triggers: Dict[str, List[Dict[str, Any]]] = {r: [] for r in RULES}
    for r in RULES:
        for t in panel:
            triggers[r].append(simulate_ticket_rule(t, w0, haircut, rule_cfgs[r]))

    out: Dict[str, Any] = {}

    for r in RULES:
        date_dlog: Dict[str, float] = defaultdict(float)
        date_dev: Dict[str, float] = defaultdict(float)
        n_trig = 0
        total_fair_ev_on_trig = 0.0
        for t, tr in zip(panel, triggers[r]):
            d = t["slate_date"]
            if d not in date_dlog:
                date_dlog[d] = 0.0
                date_dev[d] = 0.0
            if tr["triggered"]:
                n_trig += 1
                p_true = min(max(tr["p_live"] * p_scale, 1e-6), 0.9999)
                dlog_true = expected_delta_log_wealth(w0, t["max_payout"], tr["net_cashout"], p_true)
                dev_true = tr["net_cashout"] - p_true * t["max_payout"]
                date_dlog[d] += dlog_true
                date_dev[d] += dev_true
                total_fair_ev_on_trig += p_true * t["max_payout"]

        tot_dlog, lo_dlog, hi_dlog = date_clustered_bootstrap_ci(date_dlog, BOOTSTRAP_B, SEED)
        tot_dev, lo_dev, hi_dev = date_clustered_bootstrap_ci(date_dev, BOOTSTRAP_B, SEED + 1)
        out[r] = {
            "n_triggered": n_trig,
            "delta_log_w_total": round(tot_dlog, 5),
            "delta_log_w_ci95": [round(lo_dlog, 5), round(hi_dlog, 5)],
            "delta_ev_usd": round(tot_dev, 2),
            "delta_ev_ci95": [round(lo_dev, 2), round(hi_dev, 2)],
            "delta_ev_pct_of_triggered_fair": round(100.0 * tot_dev / total_fair_ev_on_trig, 2) if total_fair_ev_on_trig > 0 else 0.0,
        }

    # Martingale-consistent paired MC (M=2000 worlds) comparing each rule directly against paired HOLD
    # Conditional on reaching trigger snapshot t*, E[HOLD | F_t*] = p_t* * p_scale * max_payout (zero survival/lookahead bias)
    rng = random.Random(SEED + 99)
    alive_idx = [i for i, t in enumerate(panel) if t["alive_pts"]]

    # Pre-draw common random numbers (M x n_alive)
    u_worlds = [[rng.random() for _ in alive_idx] for _ in range(MC_WORLDS)]

    for r in RULES:
        ws_rule: List[float] = []
        ws_hold: List[float] = []
        dds_rule: List[float] = []
        dds_hold: List[float] = []
        bust_rule = 0
        bust_hold = 0
        for u_row in u_worlds:
            wr = w0
            wh = w0
            pr = w0
            ph = w0
            ddr = 0.0
            ddh = 0.0
            for j, idx in enumerate(alive_idx):
                t = panel[idx]
                tr = triggers[r][idx]
                u = u_row[j]
                # Position size: actual ticket stake capped at 10% of current W (preserves payout multiple)
                sr = min(t["stake"], 0.10 * wr)
                sh = min(t["stake"], 0.10 * wh)
                scr = sr / t["stake"] if t["stake"] > 0 else 0.0
                sch = sh / t["stake"] if t["stake"] > 0 else 0.0
                wr -= sr
                wh -= sh
                if tr["triggered"]:
                    wr += tr["net_cashout"] * scr
                    p_cf = min(max(tr["p_live"] * p_scale, 1e-6), 0.9999)
                    if u < p_cf:
                        wh += t["max_payout"] * sch
                else:
                    p_base = min(max((t["alive_pts"][0]["hit_pct"] / 100.0) * p_scale, 1e-6), 0.9999)
                    if u < p_base:
                        wr += t["max_payout"] * scr
                        wh += t["max_payout"] * sch
                if wr > pr:
                    pr = wr
                if wh > ph:
                    ph = wh
                if pr > 0:
                    ddr = max(ddr, (pr - wr) / pr)
                if ph > 0:
                    ddh = max(ddh, (ph - wh) / ph)
            ws_rule.append(max(wr, 1e-4))
            ws_hold.append(max(wh, 1e-4))
            dds_rule.append(ddr)
            dds_hold.append(ddh)
            if wr < 0.10 * w0:
                bust_rule += 1
            if wh < 0.10 * w0:
                bust_hold += 1

        geo_r = math.exp(sum(math.log(x) for x in ws_rule) / len(ws_rule))
        geo_h = math.exp(sum(math.log(x) for x in ws_hold) / len(ws_hold))
        out[r]["mc_median_terminal_w"] = round(statistics.median(ws_rule), 2)
        out[r]["mc_geomean_terminal_w"] = round(geo_r, 2)
        out[r]["mc_paired_hold_geomean_w"] = round(geo_h, 2)
        out[r]["mc_geomean_ratio_vs_hold"] = round(geo_r / geo_h, 4) if geo_h > 0 else 0.0
        out[r]["mc_mean_max_dd_pct"] = round(100.0 * sum(dds_rule) / len(dds_rule), 2)
        out[r]["mc_paired_hold_max_dd_pct"] = round(100.0 * sum(dds_hold) / len(dds_hold), 2)
        out[r]["mc_p_bust_lt10pct"] = round(bust_rule / MC_WORLDS, 4)
        out[r]["mc_paired_hold_p_bust"] = round(bust_hold / MC_WORLDS, 4)

    return out


def run_track_a_real_replay(
    panel: List[Dict[str, Any]],
    w0: float,
    haircut: float,
    rule_cfgs: Dict[str, Dict[str, Any]],
) -> Dict[str, Any]:
    known = [t for t in panel if t["hold_win"] is not None]
    out: Dict[str, Any] = {"n_tickets": len(known), "n_dates": len(set(t["slate_date"] for t in known))}
    for r in RULES:
        date_dlog: Dict[str, float] = defaultdict(float)
        date_dpnl: Dict[str, float] = defaultdict(float)
        n_trig = 0
        for t in known:
            d = t["slate_date"]
            if d not in date_dlog:
                date_dlog[d] = 0.0
                date_dpnl[d] = 0.0
            tr = simulate_ticket_rule(t, w0, haircut, rule_cfgs[r])
            hold_pay = t["max_payout"] if t["hold_win"] else 0.0
            if tr["triggered"]:
                n_trig += 1
                real_pay = tr["net_cashout"]
            else:
                real_pay = hold_pay
            date_dlog[d] += math.log(w0 + real_pay) - math.log(w0 + hold_pay)
            date_dpnl[d] += (real_pay - hold_pay)
        tot_dlog, lo_dlog, hi_dlog = date_clustered_bootstrap_ci(date_dlog, BOOTSTRAP_B, SEED)
        tot_dpnl, lo_dpnl, hi_dpnl = date_clustered_bootstrap_ci(date_dpnl, BOOTSTRAP_B, SEED + 2)
        out[r] = {
            "n_triggered": n_trig,
            "realized_delta_log_w": round(tot_dlog, 5),
            "realized_delta_log_w_ci95": [round(lo_dlog, 5), round(hi_dlog, 5)],
            "realized_delta_pnl_usd": round(tot_dpnl, 2),
            "realized_delta_pnl_ci95": [round(lo_dpnl, 2), round(hi_dpnl, 2)],
        }
    return out


def replay_dec25_three_cashouts(rule_cfgs: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    dec25_cases = [
        {
            "tag": "D25W4_45_PROT",
            "ticker_suffix": "MZNGRATHN",
            "stake": 11.4466,
            "max_payout": 1044.88,
            "yes_bid": 0.3760,
            "live_hit_pct": 37.7113,
            "actual_net": 375.7141,
            "actual_fee": 17.160780,
            "remaining_legs": [
                {"ticker": "KXNBATOTAL-26DEC25DENGSW-218", "game": "DENGSW", "live_p": 0.90},
                {"ticker": "KXNBASPREAD-26DEC25DENGSW-GSW12", "game": "DENGSW", "live_p": 0.89},
                {"ticker": "KXNBATEAMTOTAL-26DEC25DENGSW-GSW104", "game": "DENGSW", "live_p": 0.88},
                {"ticker": "KXNBA3PT-26DEC25DENGSW-DENCJOHNSON23-5", "game": "DENGSW", "live_p": 0.94},
                {"ticker": "KXNBAAST-26DEC25DENGSW-DENJMURRAY27-10", "game": "DENGSW", "live_p": 0.88},
                {"ticker": "KXNBAAST-26DEC25DENGSW-DENKDUNN8-8", "game": "DENGSW", "live_p": 0.96},
                {"ticker": "KXNBAREB-26DEC25DENGSW-DENNJOKIC15-16", "game": "DENGSW", "live_p": 0.89},
                {"ticker": "KXNBASTL-26DEC25DENGSW-DENDJONES5-3", "game": "DENGSW", "live_p": 0.90},
            ],
        },
        {
            "tag": "D25W4_45",
            "ticker_suffix": "E2I2NMAUR",
            "stake": 2.4881,
            "max_payout": 247.52,
            "yes_bid": 0.4200,
            "live_hit_pct": 37.7113,
            "actual_net": 99.7376,
            "actual_fee": 4.220800,
            "remaining_legs": [
                {"ticker": "KXNBATOTAL-26DEC25DENGSW-218", "game": "DENGSW", "live_p": 0.90},
                {"ticker": "KXNBASPREAD-26DEC25DENGSW-GSW12", "game": "DENGSW", "live_p": 0.89},
                {"ticker": "KXNBATEAMTOTAL-26DEC25DENGSW-GSW104", "game": "DENGSW", "live_p": 0.88},
                {"ticker": "KXNBA3PT-26DEC25DENGSW-DENCJOHNSON23-5", "game": "DENGSW", "live_p": 0.94},
                {"ticker": "KXNBAAST-26DEC25DENGSW-DENJMURRAY27-10", "game": "DENGSW", "live_p": 0.88},
                {"ticker": "KXNBAAST-26DEC25DENGSW-DENKDUNN8-8", "game": "DENGSW", "live_p": 0.96},
                {"ticker": "KXNBAREB-26DEC25DENGSW-DENNJOKIC15-16", "game": "DENGSW", "live_p": 0.89},
                {"ticker": "KXNBASTL-26DEC25DENGSW-DENDJONES5-3", "game": "DENGSW", "live_p": 0.90},
            ],
        },
        {
            "tag": "D25W5_90PLUS",
            "ticker_suffix": "PSPHSHSCH",
            "stake": 4.9840,
            "max_payout": 166.66,
            "yes_bid": 0.4630,
            "live_hit_pct": 43.9467,
            "actual_net": 74.2630,
            "actual_fee": 2.900580,
            "remaining_legs": [
                {"ticker": "KXNBASTL-26DEC25DENGSW-DENDJONES5-3", "game": "DENGSW", "live_p": 0.90},
                {"ticker": "KXNBA3PT-26DEC25DENGSW-DENCJOHNSON23-5", "game": "DENGSW", "live_p": 0.94},
            ] + [{"ticker": f"KXNBAPROP-DENGSW-{i}", "game": "DENGSW", "live_p": 0.93} for i in range(10)],
        },
    ]

    replay: Dict[str, Any] = {}
    for c in dec25_cases:
        per_w = {}
        for w in [8.28, 15.0, 50.0, 250.0, 558.0, 1000.0]:
            per_rule = {}
            for r in ("R1_EXACT_KELLY_LOG", "R2_FRAC_KELLY_GAMMA05", "R3_CONSERVATIVE_KELLY_VOL_PENALTY", "R4_STATIC_MULTIPLE_LOCK"):
                dec = evaluate_cashout(
                    bankroll_usd=w,
                    stake_usd=c["stake"],
                    max_payout_usd=c["max_payout"],
                    live_bid_usd=c["max_payout"] * c["yes_bid"],
                    remaining_legs=c["remaining_legs"],
                    config=rule_cfgs[r],
                    p_rem_override=c["live_hit_pct"] / 100.0,
                )
                per_rule[r] = dec.to_dict()
            per_w[str(w)] = per_rule
        replay[c["tag"]] = {
            "ticker_suffix": c["ticker_suffix"],
            "stake": c["stake"],
            "max_payout": c["max_payout"],
            "yes_bid": c["yes_bid"],
            "live_hit_pct": c["live_hit_pct"],
            "actual_net": c["actual_net"],
            "actual_fee": c["actual_fee"],
            "by_bankroll": per_w,
        }
    return replay


def main() -> None:
    panel = build_deduplicated_panel()
    dates = sorted(set(t["slate_date"] for t in panel))
    n_alive = sum(1 for t in panel if t["alive_pts"])
    n_known = sum(1 for t in panel if t["hold_win"] is not None)
    n_wins = sum(1 for t in panel if t["hold_win"] is True)
    print(f"Panel: {len(panel)} deduplicated Kalshi parlays across {len(dates)} dates ({dates[0]}..{dates[-1]})")
    print(f"  alive_midgame={n_alive}, known_hold_outcome={n_known}, hold_wins={n_wins}")

    rule_cfgs = {r: load_config(preset=r) for r in RULES}

    results: Dict[str, Any] = {
        "panel_summary": {
            "n_tickets": len(panel),
            "n_dates": len(dates),
            "date_min": dates[0],
            "date_max": dates[-1],
            "n_alive_midgame": n_alive,
            "n_known_hold_outcome": n_known,
            "n_hold_wins": n_wins,
            "bootstrap_B": BOOTSTRAP_B,
            "mc_worlds": MC_WORLDS,
            "fee_mode": "combo_centicent_floor (exact CoS-093A abac22f92 formula)",
        },
        "track_a_real_replay_h05": {},
        "track_b1_zero_miscal_by_w_h": {},
        "track_b2_overconf092_by_w_h": {},
        "per_contract_ceil_stress_w50_h05": {},
        "dec25_replay": replay_dec25_three_cashouts(rule_cfgs),
    }

    for w0 in BANKROLLS:
        results["track_a_real_replay_h05"][str(int(w0))] = run_track_a_real_replay(panel, w0, 0.05, rule_cfgs)

    for w0 in BANKROLLS:
        results["track_b1_zero_miscal_by_w_h"][str(int(w0))] = {}
        for h in HAIRCUTS:
            results["track_b1_zero_miscal_by_w_h"][str(int(w0))][f"{int(h*100)}pct"] = run_track_b_mc(
                panel, w0, h, 1.0, rule_cfgs
            )

    for w0 in BANKROLLS:
        results["track_b2_overconf092_by_w_h"][str(int(w0))] = {}
        for h in (0.05, 0.10):
            results["track_b2_overconf092_by_w_h"][str(int(w0))][f"{int(h*100)}pct"] = run_track_b_mc(
                panel, w0, h, 0.92, rule_cfgs
            )

    stress_cfgs = {r: {**rule_cfgs[r], "fee_mode": "per_contract_ceil"} for r in RULES}
    results["per_contract_ceil_stress_w50_h05"] = run_track_b_mc(panel, 50.0, 0.05, 1.0, stress_cfgs)

    out_path = os.path.join(HERE, "results.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
    print(f"Wrote {out_path}")

    print("\n=== TRACK B1 (ZERO MISCALIBRATION, h=5%) DELTA E[log W], PAIRED MC GEO RATIO & LINEAR DELTA EV ===")
    for w0 in BANKROLLS:
        wk = str(int(w0))
        row = results["track_b1_zero_miscal_by_w_h"][wk]["5pct"]
        print(f"W=USD {wk}:")
        for r in RULES[1:]:
            m = row[r]
            print(
                f"  {r:34s} n={m['n_triggered']:3d} dLogW={m['delta_log_w_total']:+7.4f} "
                f"CI={m['delta_log_w_ci95']} dEV=USD {m['delta_ev_usd']:+7.2f} "
                f"geoRatio={m['mc_geomean_ratio_vs_hold']:.3f}x "
                f"dd={m['mc_mean_max_dd_pct']:4.1f}% vs {m['mc_paired_hold_max_dd_pct']:4.1f}% "
                f"bust={m['mc_p_bust_lt10pct']*100:4.1f}% vs {m['mc_paired_hold_p_bust']*100:4.1f}%"
            )

    print("\n=== TRACK A (REAL HISTORICAL REPLAY, h=5%, n=198 known outcomes) ===")
    for w0 in BANKROLLS:
        wk = str(int(w0))
        row = results["track_a_real_replay_h05"][wk]
        print(f"W=USD {wk}:")
        for r in RULES[1:]:
            m = row[r]
            print(f"  {r:34s} n={m['n_triggered']:3d} real_dLogW={m['realized_delta_log_w']:+7.4f} CI={m['realized_delta_log_w_ci95']} real_dPnL=USD {m['realized_delta_pnl_usd']:+8.2f}")

    print("\n=== TRACK B2 (EMPIRICAL OVERCONFIDENCE p_true=0.92*p_live, h=5%, R3) ===")
    for w0 in BANKROLLS:
        wk = str(int(w0))
        m = results["track_b2_overconf092_by_w_h"][wk]["5pct"]["R3_CONSERVATIVE_KELLY_VOL_PENALTY"]
        print(f"  W=USD {wk:4s} n={m['n_triggered']:3d} dLogW={m['delta_log_w_total']:+7.4f} CI={m['delta_log_w_ci95']} dEV=USD {m['delta_ev_usd']:+7.2f} geoRatio={m['mc_geomean_ratio_vs_hold']:.4f}x")

    print("\n=== PER-CONTRACT CEIL FEE STRESS (W=50, h=5%, B1 zero miscal) ===")
    for r in RULES[1:]:
        m = results["per_contract_ceil_stress_w50_h05"][r]
        print(f"  {r:34s} n={m['n_triggered']:3d} dLogW={m['delta_log_w_total']:+7.4f} CI={m['delta_log_w_ci95']} dEV=USD {m['delta_ev_usd']:+7.2f} geoRatio={m['mc_geomean_ratio_vs_hold']:.4f}x")

    gc.collect()


if __name__ == "__main__":
    main()
