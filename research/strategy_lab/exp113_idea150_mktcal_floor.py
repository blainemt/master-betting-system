#!/usr/bin/env python3
"""Exp 113 — IDEA-150: score the frozen IDEA-144 0.90 HP floor on Nov 21-30
using Exp 83 MKTCAL as a labeled cal_EV_filled proxy.

PREREGISTERED (declared before scoring). PAPER ONLY. No builder/placer change.
Exploratory / unregistered. Threshold is frozen at 0.90 from Exp 107 / IDEA-144;
no re-pick. Nov 28-29 are shown separately and are not used to pick the rule
(the rule is already frozen).

Window: placed tickets with America/Los_Angeles night in 2026-11-21 .. 2026-11-30.
(Nov 20 is in the MKTCAL train and is excluded.) Eligible = every leg has an ask
(Exp 110 backfill: 60/97 Nov 20-30 have ask_joint; this window is the subset
from Nov 21).

Proxy (frozen Exp 83 MKTCAL, no refit):
  alpha=1.074585270543078, beta=1.0621377661062896, trained Nov 6-20,
  so Nov 21-30 is OOS.
  m = clip(ask, 1e-6, 1-1e-6)
  q_leg = clip(BetaCDF(m; alpha, beta), 1e-6, 1-1e-6)
  cal_joint_proxy = prod(q_leg)
  cal_EV_filled_proxy = cal_joint_proxy * allin_mult
  ask_EV = prod(ask) * allin_mult   # comparator; not a cal field

LABEL: this is a proxy, not true cal_p. Exp 85 found MKTCAL ties the ask at
ticket level, so this floor may collapse toward an ask_EV >= 0.90 rule.
If floor decisions (block vs keep) are identical to the ask_EV floor, say so.

Floor (same as Exp 107, floor only, no $0.15 cap, no re-pick):
  A ticket is HP if label/tag/source/id matches high-payout / hp_ / 50x / 100x
  / 250x / 400x / 500x / 750x / 800x / 1000x, or allin_mult >= 50.
  Forced-attempt tickets with allin_mult < 10 are not HP.
  HP tickets with proxy cal_EV_filled < 0.90 are blocked; all other tickets
  are kept. The floor does not apply to non-HP tickets.

Windows for reporting:
  CONFIRM (verdict): 2026-11-21 .. 2026-11-27 and 2026-11-30.
  BARRED (shown apart, not used to pick): 2026-11-28, 2026-11-29.

Outcomes: join event==settlement on data/real_kalshi_combos.jsonl (read-only)
by ref_id in {id, tag, order_id}. A ticket WINS iff settlement.won is True.
Realized pnl from settlement.pnl when present, else payout-stake if won else
-stake. Report blocked/kept realized dollars and wins.

IDEA-56: date_min, date_max, n_days, n_games on the confirm eligible set.
n_days < 14 = TOO SHORT. n_games = distinct game keys on eligible tickets.
"""
from __future__ import annotations

import json
import math
import re
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
from scipy.stats import beta as Beta

ROOT = Path("/workspace/master-betting")
BACKFILL = ROOT / "research/strategy_lab/exp110_idea148_nov20_30_backfill.json"
JSONL = ROOT / "data/real_kalshi_combos.jsonl"
OUT = ROOT / "research/strategy_lab/exp113_idea150_results.json"

PT = ZoneInfo("America/Los_Angeles")
# Frozen Exp 83 MKTCAL (also used in Exp 85). No refit.
ALPHA, BETA = 1.074585270543078, 1.0621377661062896
EPS = 1e-6
FLOOR = 0.90  # frozen IDEA-144 / Exp 107
LO, HI = date(2026, 11, 21), date(2026, 11, 30)
BARRED = {date(2026, 11, 28), date(2026, 11, 29)}


def clipm(x):
    return float(np.clip(float(x), EPS, 1 - EPS))


def mktcal(m):
    return float(np.clip(Beta.cdf(clipm(m), ALPHA, BETA), EPS, 1 - EPS))


def _f(x):
    try:
        if x is None:
            return None
        v = float(x)
        if math.isnan(v) or math.isinf(v):
            return None
        return v
    except (TypeError, ValueError):
        return None


def is_hp(label, key, source, mult):
    blob = " ".join(str(x or "") for x in (label, key, source)).lower()
    if re.search(r"forced attempt(?!/high-payout)", blob) and (mult is None or mult < 10):
        return False
    if re.search(r"high[-_ ]?payout|\bhp[_-]|\bhp\d|50x|100x|250x|400x|500x|750x|800x|1000x", blob):
        return True
    if "forced attempt/high-payout" in blob:
        return True
    if mult is not None and mult >= 50:
        return True
    return False


def window_of(d):
    if d in BARRED:
        return "barred_nov28_29"
    if LO <= d <= date(2026, 11, 27) or d == date(2026, 11, 30):
        return "confirm"
    return "other"


def game_key(lg):
    if lg.get("game"):
        return str(lg["game"])
    t = lg.get("ticker") or ""
    parts = t.split("-")
    if len(parts) >= 2:
        ev = parts[1]
        return ev[7:] if len(ev) > 7 else ev
    return None


def load_settlements():
    by_ref, by_ticker = {}, {}
    orders = {}
    n = 0
    with JSONL.open() as f:
        for line in f:
            if not line.strip():
                continue
            n += 1
            r = json.loads(line)
            if r.get("event") == "settlement":
                if r.get("ref_id"):
                    by_ref[r["ref_id"]] = r
                if r.get("ticker"):
                    by_ticker[r["ticker"]] = r
            else:
                for k in (r.get("id"), r.get("tag"), r.get("order_id")):
                    if k:
                        orders[k] = r
    return n, by_ref, by_ticker, orders


def join_settle(key, orders, by_ref, by_ticker):
    o = orders.get(key) or {}
    for k in (key, o.get("id"), o.get("tag"), o.get("order_id")):
        if k and k in by_ref:
            return o, by_ref[k]
    mkt = o.get("market_ticker")
    if mkt and mkt in by_ticker:
        return o, by_ticker[mkt]
    return o, None


def realized(settle, stake):
    if not settle:
        return None, None, False
    won = settle.get("won") is True
    if settle.get("pnl") is not None:
        return _f(settle["pnl"]), won, True
    payout = _f(settle.get("payout") if settle.get("payout") is not None else settle.get("revenue"))
    if won:
        return (payout - stake if payout is not None and stake is not None else None), True, True
    if settle.get("result") is not None or settle.get("won") is False:
        return (-stake if stake is not None else None), False, True
    return None, None, False


def summarize(tickets, ev_key):
    blocked, kept = [], []
    for t in tickets:
        ev = t[ev_key]
        if t["is_hp"] and ev is not None and ev < FLOOR:
            blocked.append(dict(t, block_reason="hp_floor"))
        else:
            kept.append(t)
    def ssum(xs, k):
        return float(sum((t.get(k) or 0) for t in xs))
    settled_b = [t for t in blocked if t["settled"]]
    settled_k = [t for t in kept if t["settled"]]
    wins_b = [t for t in blocked if t.get("won") is True]
    wins_k = [t for t in kept if t.get("won") is True]
    return {
        "n": len(tickets),
        "n_hp": sum(1 for t in tickets if t["is_hp"]),
        "n_non_hp": sum(1 for t in tickets if not t["is_hp"]),
        "n_blocked": len(blocked),
        "n_kept": len(kept),
        "n_hp_blocked": sum(1 for t in blocked if t["is_hp"]),
        "n_hp_kept": sum(1 for t in kept if t["is_hp"]),
        "n_settled": sum(1 for t in tickets if t["settled"]),
        "n_unsettled": sum(1 for t in tickets if not t["settled"]),
        "stake_blocked": round(ssum(blocked, "stake"), 6),
        "stake_kept": round(ssum(kept, "stake"), 6),
        "realized_pnl_blocked_settled": round(sum((t["pnl"] or 0) for t in settled_b), 6),
        "realized_pnl_kept_settled": round(sum((t["pnl"] or 0) for t in settled_k), 6),
        "n_wins": sum(1 for t in tickets if t.get("won") is True),
        "n_wins_removed": len(wins_b),
        "n_wins_kept": len(wins_k),
        "wins_removed": [
            {"key": t["key"], "night": t["night"], "pnl": t.get("pnl"), "ev": t[ev_key], "stake": t["stake"]}
            for t in wins_b
        ],
        "blocked_keys": [
            {"key": t["key"], "night": t["night"], "is_hp": t["is_hp"], "ev": t[ev_key],
             "ask_EV": t["ask_EV"], "stake": t["stake"], "won": t.get("won"), "pnl": t.get("pnl"),
             "allin_mult": t["allin_mult"]}
            for t in blocked
        ],
    }, blocked, kept


def idea56(tickets):
    nights = sorted({date.fromisoformat(t["night"]) for t in tickets})
    games = set()
    for t in tickets:
        games.update(t["games"])
    return {
        "date_min": str(nights[0]) if nights else None,
        "date_max": str(nights[-1]) if nights else None,
        "n_days": len(nights),
        "n_games": len(games),
        "too_short": len(nights) < 14,
        "nights": [str(d) for d in nights],
    }


def main():
    bf = json.load(BACKFILL.open())
    n_jsonl, by_ref, by_ticker, orders = load_settlements()
    eligible = []
    skipped = []
    for t in bf["tickets"]:
        night = date.fromisoformat(t["night"])
        if night < LO or night > HI:
            skipped.append({"key": t["key"], "night": t["night"], "reason": "outside_nov21_30"})
            continue
        if not t["n_legs"] or t["n_legs_missing_ask"] > 0:
            skipped.append({"key": t["key"], "night": t["night"], "reason": "missing_per_leg_ask",
                            "n_legs": t["n_legs"], "n_legs_missing_ask": t["n_legs_missing_ask"]})
            continue
        asks = [_f(lg["ask"]) for lg in t["legs"]]
        if any(a is None or a <= 0 or a >= 1 for a in asks):
            skipped.append({"key": t["key"], "night": t["night"], "reason": "ask_out_of_range"})
            continue
        mult = _f(t.get("allin_mult"))
        if not mult or mult <= 0:
            skipped.append({"key": t["key"], "night": t["night"], "reason": "missing_allin_mult"})
            continue
        q_legs = [mktcal(a) for a in asks]
        cal_joint = float(np.prod(q_legs))
        ask_joint = float(np.prod(asks))
        proxy = cal_joint * mult
        ask_ev = ask_joint * mult
        o, settle = join_settle(t["key"], orders, by_ref, by_ticker)
        pnl, won, settled = realized(settle, t.get("stake"))
        games = sorted({g for g in (game_key(lg) for lg in t["legs"]) if g})
        rec = {
            "key": t["key"],
            "night": t["night"],
            "window": window_of(night),
            "label": t.get("label"),
            "source": t.get("source"),
            "stake": t.get("stake"),
            "n_legs": t["n_legs"],
            "allin_mult": mult,
            "is_hp": is_hp(t.get("label"), t.get("key"), t.get("source"), mult),
            "ask_joint": ask_joint,
            "cal_joint_proxy": cal_joint,
            "proxy_cal_EV_filled": proxy,
            "ask_EV": ask_ev,
            "abs_proxy_minus_ask_EV": abs(proxy - ask_ev),
            "settled": settled,
            "won": won,
            "pnl": pnl,
            "games": games,
        }
        eligible.append(rec)

    # collapse diagnostics
    if eligible:
        diffs = [t["abs_proxy_minus_ask_EV"] for t in eligible]
        # floor decision identity
        def dec(t, evk):
            return t["is_hp"] and t[evk] < FLOOR
        same = all(dec(t, "proxy_cal_EV_filled") == dec(t, "ask_EV") for t in eligible)
        n_diff = sum(dec(t, "proxy_cal_EV_filled") != dec(t, "ask_EV") for t in eligible)
    else:
        diffs, same, n_diff = [], True, 0

    results = {}
    details = {}
    for ev_name, ev_key in (("mktcal_proxy", "proxy_cal_EV_filled"), ("ask_EV_comparator", "ask_EV")):
        results[ev_name] = {}
        details[ev_name] = {}
        for w in ("confirm", "barred_nov28_29"):
            ts = [t for t in eligible if t["window"] == w]
            summ, blocked, kept = summarize(ts, ev_key)
            results[ev_name][w] = summ
            details[ev_name][w] = {"blocked": [b["key"] for b in blocked], "kept": [k["key"] for k in kept]}

    confirm = [t for t in eligible if t["window"] == "confirm"]
    barred = [t for t in eligible if t["window"] == "barred_nov28_29"]
    i56 = idea56(confirm)
    i56_barred = idea56(barred)

    collapsed = bool(same)
    proxy_note = (
        "MKTCAL proxy EV is close to ask_EV (Exp 85-style ticket-level tie). "
        f"mean |proxy-ask_EV|={float(np.mean(diffs)) if diffs else None:.6f}, "
        f"max={float(np.max(diffs)) if diffs else None:.6f}, "
        f"floor decisions identical to an ask_EV>=0.90 floor: {collapsed} "
        f"(n_disagreement={n_diff})."
        if diffs else "no eligible tickets"
    )

    confirm_summ = results["mktcal_proxy"]["confirm"]
    if not confirm:
        verdict, conf, why = "INCONCLUSIVE", "high", "No Nov 21-27/30 tickets have per-leg asks."
    elif i56["too_short"]:
        verdict, conf = "INCONCLUSIVE", "high"
        why = (
            f"IDEA-56 TOO SHORT: n_days={i56['n_days']} < 14 on the confirm eligible set. "
            "Numbers are reported but cannot adopt the 0.90 floor from this proxy look. "
            + proxy_note
        )
    else:
        # The threshold is frozen; this is a scoring look, not a new adoption test
        # beyond "is the already-frozen floor useful here." We do not adopt from
        # a proxy if it collapsed to ask_EV, and we require n_days>=14.
        if collapsed:
            verdict, conf = "INCONCLUSIVE", "high"
            why = (
                "Proxy floor collapses to an ask-joint EV floor (identical keep/block decisions). "
                "Exp 85 already found MKTCAL ties the ask at ticket level. Not a new cal-EV result. "
                + proxy_note
            )
        else:
            verdict, conf = "INCONCLUSIVE", "medium"
            why = (
                "n_days>=14 and proxy decisions differ from ask_EV, but this remains a labeled "
                "MKTCAL proxy, not true cal_EV_filled; do not treat it as a formal cal-floor confirmation. "
                + proxy_note
            )

    payload = {
        "exp": 113,
        "idea": "IDEA-150",
        "title": "IDEA-144 0.90 HP floor scored with frozen Exp 83 MKTCAL proxy on Nov 21-30",
        "prereg": "exploratory/unregistered; threshold frozen at 0.90 from Exp 107; no re-pick",
        "generated_at_pt": datetime.now(PT).isoformat(),
        "mktcal": {
            "source": "Exp 83 frozen, also used in Exp 85; no refit",
            "alpha": ALPHA,
            "beta": BETA,
            "train": "2026-11-06..2026-11-20",
            "this_window_is_oos": True,
            "formula": "cal_EV_filled_proxy = prod(BetaCDF(ask_i; a,b)) * allin_mult",
            "label": "PROXY, not true cal_p / cal_EV_filled",
        },
        "floor": FLOOR,
        "n_jsonl_rows_seen": n_jsonl,
        "n_eligible": len(eligible),
        "n_skipped": len(skipped),
        "skip_reasons": dict(Counter(s["reason"] for s in skipped)),
        "idea56_confirm": i56,
        "idea56_barred": i56_barred,
        "proxy_vs_ask_EV": {
            "n": len(eligible),
            "mean_abs_diff": (round(float(np.mean(diffs)), 8) if diffs else None),
            "max_abs_diff": (round(float(np.max(diffs)), 8) if diffs else None),
            "median_abs_diff": (round(float(np.median(diffs)), 8) if diffs else None),
            "floor_decisions_identical": collapsed,
            "n_disagreement": n_diff,
            "note": "Exp 85 found MKTCAL ties the ask at ticket level; a collapse toward an ask-joint floor is expected.",
        },
        "results": results,
        "verdict": verdict,
        "confidence": conf,
        "verdict_reason": why,
        "tickets": [
            {k: t[k] for k in t if k != "games"} | {"n_games": len(t["games"])}
            for t in eligible
        ],
        "skipped": skipped,
    }
    OUT.write_text(json.dumps(payload, indent=2, default=str) + "\n")
    print("=" * 72)
    print("EXP 113  IDEA-150  MKTCAL-proxy 0.90 HP floor")
    print("=" * 72)
    print("IDEA-56 confirm:", json.dumps(i56))
    print("IDEA-56 barred:", json.dumps({k: i56_barred[k] for k in ("date_min", "date_max", "n_days", "n_games", "too_short")}))
    print("eligible", len(eligible), "skipped", dict(Counter(s["reason"] for s in skipped)))
    print("proxy vs ask_EV", payload["proxy_vs_ask_EV"])
    for ev_name in results:
        print(f"\n--- {ev_name} ---")
        for w, s in results[ev_name].items():
            print(
                f"  {w}: n={s['n']} hp={s['n_hp']} blocked={s['n_blocked']} kept={s['n_kept']} "
                f"realized_blocked={s['realized_pnl_blocked_settled']} realized_kept={s['realized_pnl_kept_settled']} "
                f"wins_removed={s['n_wins_removed']} wins_kept={s['n_wins_kept']} unsettled={s['n_unsettled']}"
            )
    print(f"VERDICT {verdict}  confidence={conf}")
    print(why)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
