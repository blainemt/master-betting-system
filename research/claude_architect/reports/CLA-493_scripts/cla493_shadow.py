#!/usr/bin/env python3
"""CLA-493 shadow writer prototype (research only; NOT executed in the runner, which refuses python3).

Standalone: imports nothing from production, places nothing, sends no RFQs, reads no SQLite.
Input: a candidate-ticket JSON {"slate_date":..., "tickets":[{"ticket":..., "stake_usd":..., "legs":[...]}]}
where each leg has ticker, side, sport, ask, bid (optional), and optional injury_at_entry.
History input: unique graded placed legs (wf_plc-style rows: t, sd, sp, cls, gk, a, y, d), games strictly
before slate_date only.
Output: one JSON line per leg (cla493.leg_shadow.v1) and per ticket (cla493.ticket_shadow.v1) on stdout.
"""
import json
import math
import sys
from collections import defaultdict
from datetime import date, timedelta

CORE = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
LIVE_EXCLUDED = {"ncaab"}
GAME_TOKENS = ("GAME", "SPREAD", "TOTAL", "WINMARGIN", "1H", "1Q")


def series(ticker):
    return ticker.split("-")[0]


def game_key(ticker):
    parts = ticker.split("-")
    return parts[1] if len(parts) > 1 else ticker


def leg_class(ticker, side):
    s = series(ticker)
    if "PROT" in s:
        return "prot_floor_yes" if side == "yes" else "prot_no"
    if any(tok in s for tok in GAME_TOKENS):
        return "game_line"
    return "prop_no_ceiling" if side == "no" else "std_prop_yes"


def p_leg(ask, bid):
    # CLA-470 empty-book trap: use the mid only when the bid is real (>= 0.30), else the ask.
    if bid is not None and bid >= 0.30:
        return (bid + ask) / 2.0
    return ask


def trailing_cell_stats(history, slate, window_days=7):
    """Trailing placed-cell residual (hit - ask), games in [slate-7, slate-1], by sport|cls|side."""
    lo = slate - timedelta(days=window_days)
    agg = defaultdict(lambda: [0, 0.0])
    for r in history:
        d = date.fromisoformat(r["d"])
        if lo <= d < slate:
            k = f'{r["sp"]}|{r["cls"]}|{r["sd"]}'
            agg[k][0] += 1
            agg[k][1] += r["y"] - r["a"]
    return {k: {"n": n, "d_pp": 100.0 * s / n} for k, (n, s) in agg.items() if n}


def main(cand_path, hist_path):
    cand = json.load(open(cand_path))
    slate = date.fromisoformat(cand["slate_date"])
    history = [json.loads(x) for x in open(hist_path) if x.strip()]
    history = [r for r in history if r.get("kind", "leg") == "leg" and date.fromisoformat(r["d"]) < slate]
    cell = trailing_cell_stats(history, slate)
    uses = defaultdict(int)
    for t in cand["tickets"]:
        legs_out, games_tail = [], defaultdict(int)
        for L in t["legs"]:
            tk, sd = L["ticker"], L.get("side", "yes")
            sp = L["sport"].lower().replace("cbb", "ncaab").replace("cfb", "ncaaf")
            cls = leg_class(tk, sd)
            ask, bid = float(L["ask"]), L.get("bid")
            p = p_leg(ask, bid)
            key = tk.replace("PROT", "") + ":" + sd
            uses[key] += 1
            s = series(tk)
            tail_no85 = cls == "game_line" and sd == "no" and "TOTAL" in s and ask >= 0.85 and sp != "ncaab"
            if tail_no85:
                games_tail[game_key(tk)] += 1
            ck = f"{sp}|{cls}|{sd}"
            c = cell.get(ck, {"n": 0, "d_pp": 0.0})
            flags = {
                "non_core_sport": sp not in CORE,
                "live_excluded_sport": sp in LIVE_EXCLUDED,
                "yes_prop_not_prot": cls == "std_prop_yes",
                "prot_yes_sub96": cls == "prot_floor_yes" and ask < 0.96,
                "yes_prop_no_injury_log": cls in ("prot_floor_yes", "std_prop_yes") and not L.get("injury_at_entry"),
                "reuse_over_cap": uses[key] > (2 if sd == "yes" else 1),
                "tail_total_no85": tail_no85,
                "tail_total_same_game_dup": tail_no85 and games_tail[game_key(tk)] > 1,
                "cell_trailing_short": c["n"] >= 100 and c["d_pp"] <= -3.0,
            }
            if flags["non_core_sport"] or flags["live_excluded_sport"]:
                action = "drop"
            elif flags["yes_prop_not_prot"] or flags["prot_yes_sub96"] or flags["reuse_over_cap"] \
                    or flags["tail_total_same_game_dup"]:
                action = "drop_or_switch_player"  # never a tighter rung on the same player
            elif flags["yes_prop_no_injury_log"]:
                action = "audit_block"
            else:
                action = "keep"
            row = {"schema": "cla493.leg_shadow.v1", "slate_date": cand["slate_date"], "ticket": t["ticket"],
                   "ticker": tk, "side": sd, "sport": sp, "cls": cls, "ask": ask, "bid": bid,
                   "p_leg": round(p, 4), "uses_on_slate_incl_this": uses[key],
                   "cell_trailing": {"ck": ck, **c}, "flags": flags, "shadow_action": action, "graded": None}
            legs_out.append(row)
            print(json.dumps(row))
        kept = [r for r in legs_out if r["shadow_action"] == "keep"]
        p_all = math.prod(r["p_leg"] for r in legs_out) if legs_out else None
        p_kept = math.prod(r["p_leg"] for r in kept) if kept else None
        print(json.dumps({
            "schema": "cla493.ticket_shadow.v1", "slate_date": cand["slate_date"], "ticket": t["ticket"],
            "stake_usd": t.get("stake_usd"), "n_legs": len(legs_out), "n_keep": len(kept),
            "n_flag": {k: sum(r["flags"][k] for r in legs_out) for k in legs_out[0]["flags"]} if legs_out else {},
            "exp_miss_mid": round(sum(1 - r["p_leg"] for r in legs_out), 3),
            "p_clean_mid": p_all, "p_clean_mid_after_drop": p_kept,
            "fair_multiple_after_drop": (1 / p_kept) if p_kept else None,
            "verdict_shadow": "WARN" if len(kept) < len(legs_out) else "OK"}))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
