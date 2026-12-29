#!/usr/bin/env python3
"""
Exp 335 — IDEA-2026-12-26-405 + V-405a + V-405b:
Tiered 'Anchor-vs-Satellite' Leg Allocation Across the Daily 10/15/20/25 Clean-Pick Ladder
(CoS-089 at $5/slip = $20/day) & Empirical Kalshi RFQ Haircut Cliff.
Paper-only, read-only, deterministic (seed=20261226).
"""
import hashlib
import json
import math
import os
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import numpy as np

ROOT = "/workspace/master-betting"
SPEC_PATH = f"{ROOT}/research/strategy_lab/exp335_idea405_spec.json"
OUT_JSON = f"{ROOT}/research/strategy_lab/exp335_idea405_results.json"
ET = ZoneInfo("America/New_York")
SEED = 20261226
B_BOOT = 3000
LADDER_LEGS = [10, 15, 20, 25]
FLAT_STAKES = [5.0, 5.0, 5.0, 5.0]
INV_STAKES = [8.0, 5.0, 4.0, 3.0]
BANKROLL_W0 = 558.0


def fee_ceil(p: float) -> float:
    return math.ceil(0.07 * p * (1.0 - p) * 100.0) / 100.0


def parse_dt(ts_str):
    if not ts_str:
        return None
    try:
        dt = datetime.fromisoformat(str(ts_str).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except Exception:
        return None


def is_prot(ticker: str) -> bool:
    return "PROT" in str(ticker).upper()


def is_nba_prop(r: dict) -> bool:
    return r["sport"] == "nba" and str(r["market"]).startswith("player_")


def bh_adjust(pvals):
    m = len(pvals)
    idx = np.argsort(pvals)
    q = np.empty(m, dtype=float)
    prev = 1.0
    for rank in range(m - 1, -1, -1):
        i = idx[rank]
        val = min(prev, pvals[i] * m / (rank + 1))
        q[i] = val
        prev = val
    return q.tolist()


def holm_adjust(pvals):
    m = len(pvals)
    idx = np.argsort(pvals)
    h = np.empty(m, dtype=float)
    prev = 0.0
    for rank in range(m):
        i = idx[rank]
        val = min(1.0, max(prev, pvals[i] * (m - rank)))
        h[i] = val
        prev = val
    return h.tolist()


def boot_mean_ci_p(vals, rng, b=B_BOOT):
    arr = np.asarray(vals, dtype=float)
    n = len(arr)
    if n == 0:
        return {"n": 0, "mean": None, "ci95": [None, None], "p_two_sided": 1.0}
    obs = float(np.mean(arr))
    if n == 1:
        return {"n": 1, "mean": obs, "ci95": [obs, obs], "p_two_sided": 1.0}
    idx = rng.integers(0, n, size=(b, n))
    means = arr[idx].mean(axis=1)
    lo, hi = float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))
    # Two-sided bootstrap p-value against H0: mean == 0 (shifted bootstrap)
    p_ge = float(np.mean(means >= 0.0))
    p_le = float(np.mean(means <= 0.0))
    p_two = min(1.0, 2.0 * min(p_ge, p_le))
    return {"n": n, "mean": obs, "ci95": [lo, hi], "p_two_sided": p_two}


def load_empirical_rfq_haircuts():
    """Measure real Kalshi RFQ payout haircut vs independent product of leg asks."""
    n_leg_grades_excl = 0
    n_combo_rows = 0
    records = []
    with open(f"{ROOT}/data/real_kalshi_combos.jsonl") as f:
        for line in f:
            if not line.strip():
                continue
            r = json.loads(line)
            if r.get("row_type") == "leg_grades":
                n_leg_grades_excl += 1
                continue
            n_combo_rows += 1
            cost = r.get("cost")
            max_pay = r.get("max_payout")
            fees = r.get("fees") or 0.0
            lf = r.get("legs_file")
            if not cost or not max_pay or float(cost) <= 0 or float(max_pay) <= 0 or not lf:
                continue
            p = lf if os.path.isabs(lf) else os.path.join(ROOT, lf)
            if not os.path.exists(p):
                continue
            try:
                d = json.load(open(p))
                legs = d if isinstance(d, list) else d.get("legs", [])
            except Exception:
                continue
            if not legs:
                continue
            asks = []
            ok = True
            for leg in legs:
                side = (leg.get("side") or "yes").lower()
                a = None
                if side == "yes":
                    a = leg.get("yes_ask") if leg.get("yes_ask") is not None else leg.get("ask")
                elif side == "no":
                    a = leg.get("no_ask") if leg.get("no_ask") is not None else leg.get("ask")
                    if a is None and leg.get("yes_bid") is not None:
                        a = 1.0 - float(leg["yes_bid"])
                if a is None:
                    ok = False
                    break
                a = float(a)
                if a > 1.0:
                    a /= 100.0
                if not (0.01 <= a <= 0.999):
                    ok = False
                    break
                asks.append(a)
            if not ok:
                continue
            p_indep = 1.0
            for a in asks:
                p_indep *= a
            p_rfq = float(cost) / float(max_pay)
            p_allin = (float(cost) + float(fees)) / float(max_pay)
            # Haircut = 1 - (actual_mult / indep_mult) = 1 - (p_indep / p_rfq)
            mult_indep = 1.0 / max(p_indep, 1e-12)
            mult_rfq = float(max_pay) / float(cost)
            mult_allin = float(max_pay) / (float(cost) + float(fees))
            h_rfq = 1.0 - (mult_rfq / mult_indep)
            h_allin = 1.0 - (mult_allin / mult_indep)
            records.append({
                "n_legs": len(legs),
                "mult_indep": mult_indep,
                "mult_rfq": mult_rfq,
                "mult_allin": mult_allin,
                "h_rfq": h_rfq,
                "h_allin": h_allin,
                "tag": r.get("tag"),
            })

    buckets_def = [
        ("2-8", 2, 8),
        ("9-12", 9, 12),
        ("13-17", 13, 17),
        ("18-22", 18, 22),
        ("23-28", 23, 28),
        ("29+", 29, 999),
    ]
    buckets = {}
    for name, lo, hi in buckets_def:
        sub = [x for x in records if lo <= x["n_legs"] <= hi]
        if sub:
            h_vals = [x["h_allin"] for x in sub]
            m_vals = [x["mult_allin"] for x in sub]
            buckets[name] = {
                "n": len(sub),
                "median_h_allin": float(np.median(h_vals)),
                "mean_h_allin": float(np.mean(h_vals)),
                "p25_h_allin": float(np.percentile(h_vals, 25)),
                "p75_h_allin": float(np.percentile(h_vals, 75)),
                "median_mult_allin": float(np.median(m_vals)),
                "median_mult_indep": float(np.median([x["mult_indep"] for x in sub])),
            }
        else:
            buckets[name] = {"n": 0, "median_h_allin": None}

    # Map leg count L in {10, 15, 20, 25} to bucket median_h_allin (clipped to [0, 0.90])
    def get_h(L):
        if L <= 12 and buckets["9-12"]["n"] >= 3:
            return max(0.0, min(0.90, buckets["9-12"]["median_h_allin"]))
        if L <= 17 and buckets["13-17"]["n"] >= 3:
            return max(0.0, min(0.90, buckets["13-17"]["median_h_allin"]))
        if L <= 22 and buckets["18-22"]["n"] >= 3:
            return max(0.0, min(0.90, buckets["18-22"]["median_h_allin"]))
        if buckets["23-28"]["n"] >= 3:
            return max(0.0, min(0.90, buckets["23-28"]["median_h_allin"]))
        return 0.25

    h_map = {L: get_h(L) for L in LADDER_LEGS}
    return {
        "n_leg_grades_excluded": n_leg_grades_excl,
        "n_combo_rows": n_combo_rows,
        "n_valid_rfq_tickets": len(records),
        "buckets": buckets,
        "haircut_map_allin": h_map,
    }


def load_forward_tracker():
    """Load forward_tracker/log.jsonl joined with finalized yes/no results.jsonl."""
    res_map = {}
    res_counts = Counter()
    with open(f"{ROOT}/research/forward_tracker/results.jsonl") as f:
        for line in f:
            if not line.strip():
                continue
            r = json.loads(line)
            st = (r.get("status") or "").lower()
            rv = (r.get("result") or "").lower()
            res_counts[(st, rv)] += 1
            if st == "finalized" and rv in ("yes", "no"):
                res_map[r["ticker"]] = rv

    best = {}
    n_raw = 0
    n_post_tip_dropped = 0
    n_no_result = 0
    n_cal_eq_model = 0
    with open(f"{ROOT}/research/forward_tracker/log.jsonl") as f:
        for line in f:
            if not line.strip():
                continue
            n_raw += 1
            r = json.loads(line)
            tk = r.get("ticker")
            if tk not in res_map:
                n_no_result += 1
                continue
            side = (r.get("side") or "").lower()
            if side not in ("yes", "no"):
                continue
            tip_dt = parse_dt(r.get("tip"))
            log_dt = parse_dt(r.get("logged_at"))
            if not tip_dt or not log_dt:
                continue
            if log_dt >= tip_dt:
                n_post_tip_dropped += 1
                continue
            ask = r.get("ask")
            bid = r.get("bid")
            if ask is None:
                continue
            ask = float(ask)
            if not (0.01 <= ask <= 0.99):
                continue
            spread = float(r["spread"]) if r.get("spread") is not None else (
                max(0.0, ask - float(bid)) if bid is not None else 0.05
            )
            cal_p = r.get("cal_p")
            model_p = r.get("model_p")
            cal_use = float(cal_p) if cal_p is not None else (float(model_p) if model_p is not None else None)
            if cal_use is None:
                continue
            key = (tk, side)
            prev = best.get(key)
            if prev is None or log_dt > prev["log_dt"]:
                best[key] = {
                    "ticker": tk,
                    "side": side,
                    "sport": (r.get("sport") or "unknown").lower(),
                    "market": (r.get("market") or "unknown").lower(),
                    "game_id": str(r.get("game_id") or r.get("event") or tk),
                    "event": str(r.get("event") or ""),
                    "tip_dt": tip_dt,
                    "tip_et_date": tip_dt.astimezone(ET).date().isoformat(),
                    "log_dt": log_dt,
                    "ask": ask,
                    "bid": float(bid) if bid is not None else max(0.0, ask - spread),
                    "spread": spread,
                    "fee": fee_ceil(ask),
                    "cal_use": cal_use,
                    "model_p": float(model_p) if model_p is not None else cal_use,
                    "cal_eq_model": (cal_p is not None and model_p is not None and abs(float(cal_p) - float(model_p)) < 1e-6),
                    "proj_min": float(r["proj_min"]) if r.get("proj_min") is not None else None,
                    "y": 1 if res_map[tk] == side else 0,
                }

    rows = list(best.values())
    n_cal_eq_model = sum(1 for x in rows if x["cal_eq_model"])
    sports = Counter(x["sport"] for x in rows)
    dates = sorted({x["tip_et_date"] for x in rows})
    hygiene = {
        "results_counts": {f"{k[0]}|{k[1]}": v for k, v in res_counts.items()},
        "n_finalized_yes_no_tickers": len(res_map),
        "n_raw_log_rows": n_raw,
        "n_no_finalized_result_skipped": n_no_result,
        "n_post_tip_dropped": n_post_tip_dropped,
        "n_unique_pretip_legs": len(rows),
        "n_cal_eq_model": n_cal_eq_model,
        "sports": dict(sports),
        "date_min": dates[0] if dates else None,
        "date_max": dates[-1] if dates else None,
        "n_dates_total": len(dates),
    }
    return rows, hygiene


def filter_baseline_clean(rows):
    out = []
    for r in rows:
        if not (0.80 <= r["ask"] <= 0.96):
            continue
        if r["spread"] > 0.05 + 1e-9:
            continue
        if is_prot(r["ticker"]) and r["side"] == "yes":
            continue
        if is_nba_prop(r) and r["side"] == "yes" and r["proj_min"] is not None and r["proj_min"] <= 18.0:
            continue
        out.append(r)
    return out


def is_tier1(r, ask_lo=0.85, ask_hi=0.94, max_spread=0.02, excl_nba_prop_yes=True):
    if not (ask_lo - 1e-9 <= r["ask"] <= ask_hi + 1e-9):
        return False
    if r["spread"] > max_spread + 1e-9:
        return False
    if r["cal_use"] < r["ask"] - 1e-9:
        return False
    if is_prot(r["ticker"]) and r["side"] == "yes":
        return False
    if is_nba_prop(r) and r["side"] == "yes":
        if excl_nba_prop_yes:
            return False
        if r["proj_min"] is not None and r["proj_min"] <= 18.0:
            return False
    return True


def leg_score(r):
    return r["cal_use"] - r["ask"] - r["fee"]


def dedupe_one_per_game(legs):
    """Keep strictly at most 1 leg per (tip_et_date, game_id), highest leg_score."""
    best = {}
    for r in legs:
        gk = (r["tip_et_date"], r["game_id"])
        prev = best.get(gk)
        if prev is None or (leg_score(r), -r["spread"], r["ask"]) > (leg_score(prev), -prev["spread"], prev["ask"]):
            best[gk] = r
    return list(best.values())


def score_ticket(legs, stake, haircut):
    """Return hit (0/1), indep_mult, rfq_mult, payout_indep, payout_rfq."""
    hit = 1 if all(r["y"] == 1 for r in legs) else 0
    p_indep = 1.0
    for r in legs:
        p_indep *= r["ask"]
    indep_mult = 1.0 / max(p_indep, 1e-12)
    rfq_mult = max(1.0, indep_mult * (1.0 - haircut))
    pay_indep = stake * indep_mult if hit else 0.0
    pay_rfq = stake * rfq_mult if hit else 0.0
    return hit, indep_mult, rfq_mult, pay_indep, pay_rfq


def evaluate_slate_strategy(clean_games, tier1_games_by_gid, h_map, rng,
                            ask_lo=0.85, ask_hi=0.94, max_spread=0.02, excl_nba_prop_yes=True):
    """
    Evaluate all strategies on a single qualifying date (len(clean_games) >= 25).
    """
    # Build game-level clean pool (sorted by leg_score descending)
    clean_sorted = sorted(clean_games, key=lambda r: (leg_score(r), -r["spread"], r["ask"]), reverse=True)
    t1_list = sorted(tier1_games_by_gid.values(), key=lambda r: (leg_score(r), -r["spread"], r["ask"]), reverse=True)

    # 1) A1_TIERED_DISJOINT: 10-leg Anchor = top 10 Tier-1 (topped up from clean_sorted if <10)
    anchor10 = list(t1_list[:10])
    n_t1_in_anchor = len(anchor10)
    used_gids = {r["game_id"] for r in anchor10}
    if len(anchor10) < 10:
        for r in clean_sorted:
            if r["game_id"] not in used_gids:
                anchor10.append(r)
                used_gids.add(r["game_id"])
                if len(anchor10) == 10:
                    break

    # Remaining non-anchor games for 15/20/25 satellites
    rem_non_anchor = [r for r in clean_sorted if r["game_id"] not in used_gids]
    # Try strict disjoint across 15, 20, 25 if len(rem_non_anchor) >= 60; else disjoint from anchor first
    if len(rem_non_anchor) >= 60:
        sat15 = rem_non_anchor[0:15]
        sat20 = rem_non_anchor[15:35]
        sat25 = rem_non_anchor[35:60]
        disjoint_mode = "full_disjoint_70plus"
    else:
        # Take from rem_non_anchor first; top up from clean_sorted if needed for 25-leg
        def pick_n(pool, fallback, n):
            chosen = list(pool[:n])
            cg = {r["game_id"] for r in chosen}
            if len(chosen) < n:
                for r in fallback:
                    if r["game_id"] not in cg:
                        chosen.append(r)
                        cg.add(r["game_id"])
                        if len(chosen) == n:
                            break
            return chosen
        sat15 = pick_n(rem_non_anchor, clean_sorted, 15)
        rem_after_15 = [r for r in rem_non_anchor if r["game_id"] not in {x["game_id"] for x in sat15}]
        sat20 = pick_n(rem_after_15 + rem_non_anchor, clean_sorted, 20)
        rem_after_20 = [r for r in rem_non_anchor if r["game_id"] not in {x["game_id"] for x in sat20}]
        sat25 = pick_n(rem_after_20 + rem_non_anchor, clean_sorted, 25)
        disjoint_mode = "anchor_disjoint_pool_lt70"

    a1_slips = [anchor10, sat15, sat20, sat25]

    # 2) A2_TIERED_SHARED_TOP: anchor10 reused in 15/20/25 (top N ranked, prioritizing Tier-1 first)
    ranked_t1_first = list(t1_list) + [r for r in clean_sorted if r["game_id"] not in {x["game_id"] for x in t1_list}]
    a2_slips = [ranked_t1_first[:10], ranked_t1_first[:15], ranked_t1_first[:20], ranked_t1_first[:25]]

    # 3) A0_UNIFORM: Exact Monte Carlo expectation over 50 random draws from clean_sorted
    n_mc = 50
    a0_anchor_hits = []
    a0_anchor_roi_rfq = []
    a0_ladder_roi_indep = []
    a0_ladder_roi_rfq = []
    a0_p_net_ge0_rfq = []
    for _ in range(n_mc):
        perm = list(clean_sorted)
        rng.shuffle(perm)
        s10 = perm[:10]
        rem = perm[10:]
        if len(rem) >= 60:
            s15, s20, s25 = rem[0:15], rem[15:35], rem[35:60]
        else:
            s15 = (rem + perm)[:15]
            s20 = (rem[15:] + rem + perm)[:20] if len(rem) > 15 else (rem + perm)[:20]
            s25 = (rem[35:] + rem + perm)[:25] if len(rem) > 35 else (rem + perm)[:25]
        slips = [s10, s15, s20, s25]
        tot_indep = 0.0
        tot_rfq = 0.0
        for idx_s, (sl, L, st) in enumerate(zip(slips, LADDER_LEGS, FLAT_STAKES)):
            hit, _, _, pi, pr = score_ticket(sl, st, h_map[L])
            tot_indep += pi
            tot_rfq += pr
            if idx_s == 0:
                a0_anchor_hits.append(hit)
                a0_anchor_roi_rfq.append((pr - st) / st)
        a0_ladder_roi_indep.append((tot_indep - 20.0) / 20.0)
        a0_ladder_roi_rfq.append((tot_rfq - 20.0) / 20.0)
        a0_p_net_ge0_rfq.append(1.0 if tot_rfq >= 20.0 else 0.0)

    # Score A1 (flat $5/$5/$5/$5) and V-405a (inverse $8/$5/$4/$3) and A2 (flat)
    def score_ladder(slips, stakes):
        tot_indep = 0.0
        tot_rfq = 0.0
        hits = []
        anchor_roi_rfq = 0.0
        for idx_s, (sl, L, st) in enumerate(zip(slips, LADDER_LEGS, stakes)):
            hit, _, _, pi, pr = score_ticket(sl, st, h_map[L])
            hits.append(hit)
            tot_indep += pi
            tot_rfq += pr
            if idx_s == 0:
                anchor_roi_rfq = (pr - st) / st
        budget = sum(stakes)
        net_rfq = tot_rfq - budget
        elogw = math.log(max(1.0, BANKROLL_W0 + net_rfq) / BANKROLL_W0)
        return {
            "hits": hits,
            "anchor_hit": hits[0],
            "anchor_roi_rfq": anchor_roi_rfq,
            "roi_indep": (tot_indep - budget) / budget,
            "roi_rfq": net_rfq / budget,
            "net_ge0_rfq": 1.0 if tot_rfq >= budget else 0.0,
            "elogw": elogw,
        }

    a1_flat = score_ladder(a1_slips, FLAT_STAKES)
    a1_inv = score_ladder(a1_slips, INV_STAKES)
    a2_flat = score_ladder(a2_slips, FLAT_STAKES)

    # 4) V-405b: Time-Staggered Early-Wave Anchor
    # Sort games by tip_dt ascending; take earliest 50% of games (at least 10) as early wave
    by_tip = sorted(clean_sorted, key=lambda r: r["tip_dt"])
    early_cut = max(10, len(by_tip) // 2)
    early_gids = {r["game_id"] for r in by_tip[:early_cut]}
    early_t1 = [r for r in t1_list if r["game_id"] in early_gids]
    early_clean = [r for r in clean_sorted if r["game_id"] in early_gids]
    v405b_anchor = list(early_t1[:10])
    eg = {r["game_id"] for r in v405b_anchor}
    if len(v405b_anchor) < 10:
        for r in early_clean:
            if r["game_id"] not in eg:
                v405b_anchor.append(r)
                eg.add(r["game_id"])
                if len(v405b_anchor) == 10:
                    break
    v_hit, _, _, _, v_pr = score_ticket(v405b_anchor, 5.0, h_map[10])
    v_anchor_roi_rfq = (v_pr - 5.0) / 5.0
    # Check if max(tip_anchor) + 2.5h <= median(tip_satellites) for non-anchor games
    sat_games = [r for r in clean_sorted if r["game_id"] not in eg]
    if sat_games:
        max_anchor_finish = max(r["tip_dt"] for r in v405b_anchor) + timedelta(hours=2.5)
        sat_tips_sorted = sorted(r["tip_dt"] for r in sat_games)
        med_sat_tip = sat_tips_sorted[len(sat_tips_sorted) // 2]
        early_lock_before_50pct = 1.0 if max_anchor_finish <= med_sat_tip else 0.0
    else:
        early_lock_before_50pct = 0.0

    return {
        "n_clean_games": len(clean_sorted),
        "n_tier1_games": len(t1_list),
        "n_t1_in_anchor": n_t1_in_anchor,
        "disjoint_mode": disjoint_mode,
        "a0": {
            "anchor_hit": float(np.mean(a0_anchor_hits)),
            "anchor_roi_rfq": float(np.mean(a0_anchor_roi_rfq)),
            "roi_indep": float(np.mean(a0_ladder_roi_indep)),
            "roi_rfq": float(np.mean(a0_ladder_roi_rfq)),
            "net_ge0_rfq": float(np.mean(a0_p_net_ge0_rfq)),
        },
        "a1_flat": a1_flat,
        "a1_inv": a1_inv,
        "a2_flat": a2_flat,
        "v405b": {
            "anchor_hit": float(v_hit),
            "anchor_roi_rfq": float(v_anchor_roi_rfq),
            "early_lock_before_50pct": float(early_lock_before_50pct),
        },
    }


def main():
    rng = np.random.default_rng(SEED)
    spec_sha = hashlib.sha256(open(SPEC_PATH, "rb").read()).hexdigest()

    rfq_info = load_empirical_rfq_haircuts()
    h_map = rfq_info["haircut_map_allin"]
    rows, hygiene = load_forward_tracker()
    clean_rows = filter_baseline_clean(rows)

    # Group clean rows and primary Tier-1 rows by date
    by_date_clean = defaultdict(list)
    by_date_t1 = defaultdict(list)
    for r in clean_rows:
        by_date_clean[r["tip_et_date"]].append(r)
        if is_tier1(r, 0.85, 0.94, 0.02, True):
            by_date_t1[r["tip_et_date"]].append(r)

    # C01: Leg-level post-ceil ROI (date-clustered) Tier-1 vs Baseline Clean Pool
    all_dates = sorted(by_date_clean.keys())
    c01_diffs = []
    t1_leg_rois = []
    base_leg_rois = []
    t1_leg_n = 0
    base_leg_n = 0
    for d in all_dates:
        b_legs = dedupe_one_per_game(by_date_clean[d])
        t_legs = dedupe_one_per_game(by_date_t1[d])
        if not b_legs or not t_legs:
            continue
        b_roi = float(np.mean([(r["y"] - r["ask"] - r["fee"]) / (r["ask"] + r["fee"]) for r in b_legs]))
        t_roi = float(np.mean([(r["y"] - r["ask"] - r["fee"]) / (r["ask"] + r["fee"]) for r in t_legs]))
        base_leg_rois.append(b_roi)
        t1_leg_rois.append(t_roi)
        c01_diffs.append(t_roi - b_roi)
        base_leg_n += len(b_legs)
        t1_leg_n += len(t_legs)

    # Qualifying dates for 10/15/20/25 ladder (>= 25 distinct clean games)
    qual_dates = []
    slate_results = {}
    for d in all_dates:
        cg = dedupe_one_per_game(by_date_clean[d])
        if len(cg) >= 25:
            t1g = {r["game_id"]: r for r in dedupe_one_per_game(by_date_t1[d])}
            qual_dates.append(d)
            slate_results[d] = evaluate_slate_strategy(cg, t1g, h_map, rng)

    # Chronological Walk-Forward H1 vs H2 split
    mid = len(qual_dates) // 2
    h1_dates = qual_dates[:mid]
    h2_dates = qual_dates[mid:]

    # Extract date-level vectors for all 16 pre-registered cells
    def vec(dates_subset, fn):
        return [fn(slate_results[d]) for d in dates_subset]

    cell_vectors = {
        "C01_tier1_vs_baseline_leg_roi_diff": c01_diffs,
        "C02_anchor10_hit_rate_tiered_vs_uniform": vec(qual_dates, lambda s: s["a1_flat"]["anchor_hit"] - s["a0"]["anchor_hit"]),
        "C03_anchor10_tiered_roi_empirical_rfq": vec(qual_dates, lambda s: s["a1_flat"]["anchor_roi_rfq"]),
        "C04_anchor10_roi_tiered_vs_uniform": vec(qual_dates, lambda s: s["a1_flat"]["anchor_roi_rfq"] - s["a0"]["anchor_roi_rfq"]),
        "C05_ladder_p_net_ge0_tiered_vs_uniform": vec(qual_dates, lambda s: s["a1_flat"]["net_ge0_rfq"] - s["a0"]["net_ge0_rfq"]),
        "C06_ladder_roi_indep_tiered_vs_uniform": vec(qual_dates, lambda s: s["a1_flat"]["roi_indep"] - s["a0"]["roi_indep"]),
        "C07_ladder_roi_tiered_empirical_rfq": vec(qual_dates, lambda s: s["a1_flat"]["roi_rfq"]),
        "C08_ladder_roi_shared_vs_disjoint": vec(qual_dates, lambda s: s["a2_flat"]["roi_rfq"] - s["a1_flat"]["roi_rfq"]),
        "C09_oos_h2_p_net_ge0_tiered_vs_uniform": vec(h2_dates, lambda s: s["a1_flat"]["net_ge0_rfq"] - s["a0"]["net_ge0_rfq"]),
        "C10_oos_h2_ladder_roi_tiered_empirical_rfq": vec(h2_dates, lambda s: s["a1_flat"]["roi_rfq"]),
        "C11_v405a_inverse_vs_flat_p_net_ge0": vec(qual_dates, lambda s: s["a1_inv"]["net_ge0_rfq"] - s["a1_flat"]["net_ge0_rfq"]),
        "C12_v405a_inverse_vs_flat_roi_rfq": vec(qual_dates, lambda s: s["a1_inv"]["roi_rfq"] - s["a1_flat"]["roi_rfq"]),
        "C13_v405a_inverse_vs_flat_elogw": vec(qual_dates, lambda s: s["a1_inv"]["elogw"] - s["a1_flat"]["elogw"]),
        "C14_v405b_early_vs_unstaggered_anchor10_hit": vec(qual_dates, lambda s: s["v405b"]["anchor_hit"] - s["a1_flat"]["anchor_hit"]),
        "C15_v405b_early_vs_unstaggered_anchor10_roi_rfq": vec(qual_dates, lambda s: s["v405b"]["anchor_roi_rfq"] - s["a1_flat"]["anchor_roi_rfq"]),
        "C16_v405b_early_lock_rate_before_50pct_satellites": vec(qual_dates, lambda s: s["v405b"]["early_lock_before_50pct"]),
    }

    cell_names = list(cell_vectors.keys())
    cells_out = {}
    raw_p = []
    for cname in cell_names:
        st = boot_mean_ci_p(cell_vectors[cname], rng)
        cells_out[cname] = st
        raw_p.append(st["p_two_sided"])

    bh_q = bh_adjust(raw_p)
    holm_p = holm_adjust(raw_p)
    for cname, qv, hv in zip(cell_names, bh_q, holm_p):
        cells_out[cname]["bh_q"] = qv
        cells_out[cname]["holm_p"] = hv

    # Spec Curve (V-308a, 6 variants)
    spec_defs = [
        ("S1_primary_085_094_sp2_noNBApropY", 0.85, 0.94, 0.02, True),
        ("S2_085_094_sp2_allowNBApropY_gt18m", 0.85, 0.94, 0.02, False),
        ("S3_083_095_sp2_noNBApropY", 0.83, 0.95, 0.02, True),
        ("S4_083_095_sp3_noNBApropY", 0.83, 0.95, 0.03, True),
        ("S5_086_093_sp2_noNBApropY", 0.86, 0.93, 0.02, True),
        ("S6_085_094_sp3_allowNBApropY_gt18m", 0.85, 0.94, 0.03, False),
    ]
    spec_curve = {}
    for sname, alo, ahi, msp, no_nba_py in spec_defs:
        rois = []
        p_ge0 = []
        a10_hits = []
        for d in qual_dates:
            cg = dedupe_one_per_game(by_date_clean[d])
            t1_sub = [r for r in by_date_clean[d] if is_tier1(r, alo, ahi, msp, no_nba_py)]
            t1g = {r["game_id"]: r for r in dedupe_one_per_game(t1_sub)}
            sr = evaluate_slate_strategy(cg, t1g, h_map, rng, alo, ahi, msp, no_nba_py)
            rois.append(sr["a1_flat"]["roi_rfq"])
            p_ge0.append(sr["a1_flat"]["net_ge0_rfq"])
            a10_hits.append(sr["a1_flat"]["anchor_hit"])
        st_roi = boot_mean_ci_p(rois, rng)
        spec_curve[sname] = {
            "ladder_roi_rfq": st_roi["mean"],
            "ci95": st_roi["ci95"],
            "p_net_ge0": float(np.mean(p_ge0)),
            "anchor10_hit": float(np.mean(a10_hits)),
        }

    # Summary means for transparent reporting
    summary = {
        "n_qualifying_slates": len(qual_dates),
        "qualifying_dates": qual_dates,
        "h1_dates": h1_dates,
        "h2_dates": h2_dates,
        "mean_clean_games_per_slate": float(np.mean([slate_results[d]["n_clean_games"] for d in qual_dates])),
        "mean_tier1_games_per_slate": float(np.mean([slate_results[d]["n_tier1_games"] for d in qual_dates])),
        "mean_t1_in_anchor10": float(np.mean([slate_results[d]["n_t1_in_anchor"] for d in qual_dates])),
        "disjoint_mode_counts": dict(Counter(slate_results[d]["disjoint_mode"] for d in qual_dates)),
        "leg_level": {
            "n_dates": len(c01_diffs),
            "tier1_n_legs": t1_leg_n,
            "baseline_n_legs": base_leg_n,
            "tier1_mean_daily_roi": float(np.mean(t1_leg_rois)) if t1_leg_rois else None,
            "baseline_mean_daily_roi": float(np.mean(base_leg_rois)) if base_leg_rois else None,
        },
        "arm_means_all_slates": {
            "A0_UNIFORM": {
                "anchor10_hit": float(np.mean(vec(qual_dates, lambda s: s["a0"]["anchor_hit"]))),
                "anchor10_roi_rfq": float(np.mean(vec(qual_dates, lambda s: s["a0"]["anchor_roi_rfq"]))),
                "ladder_roi_indep": float(np.mean(vec(qual_dates, lambda s: s["a0"]["roi_indep"]))),
                "ladder_roi_rfq": float(np.mean(vec(qual_dates, lambda s: s["a0"]["roi_rfq"]))),
                "p_net_ge0_rfq": float(np.mean(vec(qual_dates, lambda s: s["a0"]["net_ge0_rfq"]))),
            },
            "A1_TIERED_DISJOINT_FLAT": {
                "anchor10_hit": float(np.mean(vec(qual_dates, lambda s: s["a1_flat"]["anchor_hit"]))),
                "anchor10_roi_rfq": float(np.mean(vec(qual_dates, lambda s: s["a1_flat"]["anchor_roi_rfq"]))),
                "ladder_roi_indep": float(np.mean(vec(qual_dates, lambda s: s["a1_flat"]["roi_indep"]))),
                "ladder_roi_rfq": float(np.mean(vec(qual_dates, lambda s: s["a1_flat"]["roi_rfq"]))),
                "p_net_ge0_rfq": float(np.mean(vec(qual_dates, lambda s: s["a1_flat"]["net_ge0_rfq"]))),
                "elogw": float(np.mean(vec(qual_dates, lambda s: s["a1_flat"]["elogw"]))),
            },
            "A1_TIERED_V405a_INVERSE": {
                "ladder_roi_rfq": float(np.mean(vec(qual_dates, lambda s: s["a1_inv"]["roi_rfq"]))),
                "p_net_ge0_rfq": float(np.mean(vec(qual_dates, lambda s: s["a1_inv"]["net_ge0_rfq"]))),
                "elogw": float(np.mean(vec(qual_dates, lambda s: s["a1_inv"]["elogw"]))),
            },
            "A2_TIERED_SHARED_TOP": {
                "ladder_roi_indep": float(np.mean(vec(qual_dates, lambda s: s["a2_flat"]["roi_indep"]))),
                "ladder_roi_rfq": float(np.mean(vec(qual_dates, lambda s: s["a2_flat"]["roi_rfq"]))),
                "p_net_ge0_rfq": float(np.mean(vec(qual_dates, lambda s: s["a2_flat"]["net_ge0_rfq"]))),
            },
            "V405b_EARLY_ANCHOR": {
                "anchor10_hit": float(np.mean(vec(qual_dates, lambda s: s["v405b"]["anchor_hit"]))),
                "anchor10_roi_rfq": float(np.mean(vec(qual_dates, lambda s: s["v405b"]["anchor_roi_rfq"]))),
                "early_lock_rate": float(np.mean(vec(qual_dates, lambda s: s["v405b"]["early_lock_before_50pct"]))),
            },
        },
        "oos_h2_means": {
            "A0_UNIFORM_roi_rfq": float(np.mean(vec(h2_dates, lambda s: s["a0"]["roi_rfq"]))),
            "A0_UNIFORM_p_net_ge0": float(np.mean(vec(h2_dates, lambda s: s["a0"]["net_ge0_rfq"]))),
            "A1_TIERED_roi_rfq": float(np.mean(vec(h2_dates, lambda s: s["a1_flat"]["roi_rfq"]))),
            "A1_TIERED_p_net_ge0": float(np.mean(vec(h2_dates, lambda s: s["a1_flat"]["net_ge0_rfq"]))),
        },
    }

    out = {
        "exp": 335,
        "idea_id": "IDEA-2026-12-26-405",
        "spec_sha256": spec_sha,
        "hygiene": hygiene,
        "empirical_rfq_haircuts": rfq_info,
        "summary": summary,
        "cells": cells_out,
        "spec_curve_v308a": spec_curve,
    }
    with open(OUT_JSON, "w") as f:
        json.dump(out, f, indent=2)

    print(f"WROTE {OUT_JSON}")
    print(json.dumps({
        "hygiene": hygiene,
        "rfq_buckets": rfq_info["buckets"],
        "haircut_map": rfq_info["haircut_map_allin"],
        "summary": summary,
        "cells": cells_out,
        "spec_curve": spec_curve,
    }, indent=2))


if __name__ == "__main__":
    main()
