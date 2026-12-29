#!/usr/bin/env python3
"""
Exp 333 — IDEA-403 + V-403a + V-403b:
Part 1: Multi-Wave Disjoint-Game & Cross-Sport Orthogonalization vs CoS-085B Caps + V-403a Sizing Sweep
Part 2: Dataset B Replication Audit of CoS-085C Passing Cells (nba|STD|no|0.85-0.90 & nhl|STD|no|0.90-0.95)
Paper-only, read-only, reproducible (seed=20261226).
"""
import hashlib
import json
import math
import os
from collections import Counter, defaultdict
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import numpy as np

ROOT = "/workspace/master-betting"
OUT_JSON = f"{ROOT}/research/strategy_lab/exp333_idea403_results.json"
SPEC_PATH = f"{ROOT}/research/strategy_lab/exp333_idea403_spec.json"
ET = ZoneInfo("America/New_York")
SEED = 20261226
B_BOOT = 3000


def fee_ceil(p: float) -> float:
    return math.ceil(0.07 * p * (1.0 - p) * 100.0) / 100.0


def parse_et_date(ts_str: str):
    if not ts_str:
        return None
    try:
        dt = datetime.fromisoformat(str(ts_str).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(ET).date().isoformat()
    except Exception:
        return None


def parse_game_key(ticker: str, game_id=None, event=None) -> str:
    if event:
        return str(event)
    parts = ticker.split("-")
    return "-".join(parts[:2]) if len(parts) >= 2 else ticker


def band_of(v: float):
    if 0.85 <= v < 0.90:
        return "0.85-0.90"
    if 0.90 <= v < 0.95:
        return "0.90-0.95"
    if 0.80 <= v < 0.85:
        return "0.80-0.85"
    if 0.95 <= v <= 0.9901:
        return "0.95-0.99"
    return None


def load_dataset_a_keys():
    """Strictly exclude row_type == 'leg_grades'. Extract (ticker, side) from placed combo legs_files."""
    keys = set()
    n_combo_rows = 0
    n_leg_grades_excluded = 0
    n_files_read = 0
    with open(f"{ROOT}/data/real_kalshi_combos.jsonl") as f:
        for line in f:
            if not line.strip():
                continue
            r = json.loads(line)
            if r.get("row_type") == "leg_grades":
                n_leg_grades_excluded += 1
                continue
            n_combo_rows += 1
            lf = r.get("legs_file")
            if not lf:
                continue
            p = lf if os.path.isabs(lf) else os.path.join(ROOT, lf)
            if not os.path.exists(p):
                continue
            try:
                d = json.load(open(p))
                n_files_read += 1
                legs = d if isinstance(d, list) else d.get("legs", [])
                for leg in legs:
                    tk = leg.get("kalshi_ticker") or leg.get("ticker") or leg.get("market_ticker")
                    sd = (leg.get("side") or "yes").lower()
                    if tk and sd in ("yes", "no"):
                        keys.add((str(tk), sd))
            except Exception:
                continue
    return keys, {
        "n_combo_rows_non_leg_grades": n_combo_rows,
        "n_leg_grades_excluded": n_leg_grades_excluded,
        "n_legs_files_read": n_files_read,
        "n_unique_dataset_a_keys": len(keys),
    }


def load_dataset_b(dataset_a_keys):
    """Load forward_tracker/log.jsonl joined with finalized yes/no results.jsonl, pre-tip latest snapshot."""
    res_map = {}
    res_counts = Counter()
    with open(f"{ROOT}/research/forward_tracker/results.jsonl") as f:
        for line in f:
            if not line.strip():
                continue
            r = json.loads(line)
            st = r.get("status")
            rv = (r.get("result") or "").lower()
            res_counts[(st, rv)] += 1
            if st == "finalized" and rv in ("yes", "no"):
                res_map[r["ticker"]] = rv

    best = {}
    n_raw = 0
    n_post_tip_dropped = 0
    with open(f"{ROOT}/research/forward_tracker/log.jsonl") as f:
        for line in f:
            if not line.strip():
                continue
            r = json.loads(line)
            tk = r.get("ticker")
            if not tk or tk not in res_map:
                continue
            side = (r.get("side") or "").lower()
            if side not in ("yes", "no"):
                continue
            ask = r.get("ask")
            bid = r.get("bid")
            cal_p = r.get("cal_p")
            mp = r.get("model_p")
            if ask is None or bid is None:
                continue
            try:
                ask = float(ask)
                bid = float(bid)
                cal_p = float(cal_p) if cal_p is not None else None
                mp = float(mp) if mp is not None else None
            except Exception:
                continue
            if not (0.0 < bid <= ask < 1.0):
                continue

            tip = r.get("tip") or ""
            logged = r.get("logged_at") or ""
            mgen = r.get("model_generated") or ""
            ts_check = logged or mgen
            if tip and ts_check:
                try:
                    t_dt = datetime.fromisoformat(tip.replace("Z", "+00:00"))
                    c_dt = datetime.fromisoformat(ts_check.replace("Z", "+00:00"))
                    if t_dt.tzinfo is None:
                        t_dt = t_dt.replace(tzinfo=timezone.utc)
                    if c_dt.tzinfo is None:
                        c_dt = c_dt.replace(tzinfo=timezone.utc)
                    if c_dt > t_dt:
                        n_post_tip_dropped += 1
                        continue
                except Exception:
                    pass

            n_raw += 1
            key = (tk, side)
            prev = best.get(key)
            if prev is None or ts_check >= prev[0]:
                dt_et = parse_et_date(tip)
                if not dt_et:
                    continue
                sp = (r.get("sport") or "unknown").lower()
                if sp == "cbb":
                    sp = "ncaab"
                ser = tk.split("-")[0] if "-" in tk else "unknown"
                is_prot = ser.endswith("PROT")
                gk = parse_game_key(tk, r.get("game_id"), r.get("event"))
                mid = 0.5 * (bid + ask)
                spread = ask - bid
                y = 1 if res_map[tk] == side else 0
                best[key] = (
                    ts_check,
                    {
                        "ticker": tk,
                        "side": side,
                        "sport": sp,
                        "series": ser,
                        "is_prot": is_prot,
                        "slate_date_et": dt_et,
                        "game_key": gk,
                        "ask": ask,
                        "bid": bid,
                        "mid": mid,
                        "spread": spread,
                        "cal_p": cal_p,
                        "model_p": mp,
                        "y": y,
                        "in_dataset_a": key in dataset_a_keys,
                    },
                )

    rows = [v[1] for v in best.values()]
    disjoint_rows = [x for x in rows if not x["in_dataset_a"]]
    meta = {
        "results_finalized_yes_no": len(res_map),
        "results_status_result_counts": {f"{k[0]}|{k[1]}": v for k, v in res_counts.items()},
        "n_raw_pretip_rows": n_raw,
        "n_post_tip_dropped": n_post_tip_dropped,
        "n_unique_dataset_b": len(rows),
        "n_overlap_with_dataset_a": len(rows) - len(disjoint_rows),
        "n_unique_dataset_b_disjoint": len(disjoint_rows),
    }
    return rows, disjoint_rows, meta


def bh_holm(pvals):
    """Given dict cell_name -> pval, return dicts for BH q-values and Holm adjusted p-values."""
    names = list(pvals.keys())
    m = len(names)
    order = sorted(range(m), key=lambda i: pvals[names[i]])
    # Holm
    holm = {}
    running_max = 0.0
    for rank, idx in enumerate(order):
        adj = min(1.0, pvals[names[idx]] * (m - rank))
        running_max = max(running_max, adj)
        holm[names[idx]] = running_max
    # BH
    bh = {}
    running_min = 1.0
    for rank in range(m - 1, -1, -1):
        idx = order[rank]
        adj = min(1.0, pvals[names[idx]] * m / (rank + 1))
        running_min = min(running_min, adj)
        bh[names[idx]] = running_min
    return bh, holm


def cluster_boot_delta(date_vals_a, date_vals_b, dates, B=B_BOOT, seed=SEED):
    """Paired date-clustered bootstrap for mean(A - B) across dates."""
    arr_a = np.array([date_vals_a[d] for d in dates], dtype=np.float64)
    arr_b = np.array([date_vals_b[d] for d in dates], dtype=np.float64)
    diff = arr_a - arr_b
    D = len(dates)
    pt = float(diff.mean())
    if D <= 1:
        return {"pt": pt, "ci95": [pt, pt], "p_two_sided": 1.0}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, D, size=(B, D))
    boots = diff[idx].mean(axis=1)
    lo, hi = np.percentile(boots, [2.5, 97.5])
    # Two-sided bootstrap p-value via sign-flip / centered bootstrap
    centered = boots - pt
    p_two = float((np.abs(centered) >= abs(pt)).mean())
    p_two = max(p_two, 1.0 / (B + 1))
    return {"pt": round(pt, 6), "ci95": [round(float(lo), 6), round(float(hi), 6)], "p_two_sided": round(p_two, 6)}


def cluster_boot_single(date_vals, dates, B=B_BOOT, seed=SEED):
    arr = np.array([date_vals[d] for d in dates], dtype=np.float64)
    D = len(dates)
    pt = float(arr.mean())
    if D <= 1:
        return {"pt": pt, "ci95": [pt, pt]}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, D, size=(B, D))
    boots = arr[idx].mean(axis=1)
    lo, hi = np.percentile(boots, [2.5, 97.5])
    return {"pt": round(pt, 6), "ci95": [round(float(lo), 6), round(float(hi), 6)]}


def combo_metrics(legs, haircut=0.0):
    p_ask = 1.0
    p_mid = 1.0
    for lg in legs:
        p_ask *= lg["ask"]
        p_mid *= lg["mid"]
    f = fee_ceil(p_ask)
    cost_per_payout = min(0.9999, p_ask + f)
    m_net = (1.0 / cost_per_payout) * (1.0 - haircut)
    m_fair = 1.0 / p_mid
    hit = 1 if all(lg["y"] == 1 for lg in legs) else 0
    return {
        "p_ask": p_ask,
        "p_mid": p_mid,
        "m_net": m_net,
        "m_fair": m_fair,
        "bp64_ratio": m_net / m_fair if m_fair > 0 else 0.0,
        "bp64_pass": bool(m_net >= 0.50 * m_fair),
        "hit": hit,
        "mean_ask": float(np.mean([lg["ask"] for lg in legs])),
        "mean_spread": float(np.mean([lg["spread"] for lg in legs])),
    }


def build_wave(pool, K, L, policy):
    """
    Build K tickets of L legs from a slate's sorted pool.
    Policies:
      - W0_UNCONSTRAINED: greedy top legs, no cross-ticket leg/game caps (unique leg combo per ticket)
      - W1_COS085B: <=2 tickets per leg, <=2 tickets per game across wave
      - W2_DISJOINT_GAME: <=1 leg/game within ticket, minimize game reuse across wave (<=1/game first)
      - W3_CROSS_SPORT_ORTHO: W2 + round-robin across sports within each ticket
    """
    leg_uses = Counter()
    game_uses = Counter()
    seen_tickets = set()
    tickets = []

    sports_avail = sorted({lg["sport"] for lg in pool})
    by_sport = {sp: [lg for lg in pool if lg["sport"] == sp] for sp in sports_avail}

    for k in range(K):
        chosen = []
        chosen_tks = set()
        chosen_games = set()

        if policy == "W0_UNCONSTRAINED":
            # Pick top-ranked L distinct legs; to avoid exact duplicate tickets, allow slight offset if seen
            for offset in range(min(len(pool), 25)):
                cand = []
                cand_tks = set()
                for lg in pool[offset:]:
                    if lg["ticker"] in cand_tks:
                        continue
                    cand.append(lg)
                    cand_tks.add(lg["ticker"])
                    if len(cand) == L:
                        break
                sig = tuple(sorted((lg["ticker"], lg["side"]) for lg in cand))
                if len(cand) == L and sig not in seen_tickets:
                    chosen = cand
                    seen_tickets.add(sig)
                    break
                # If pool small, swap last leg
            if len(chosen) < L:
                # Fallback: pick top L-1 + next unused leg
                base = pool[:L-1]
                base_tks = {lg["ticker"] for lg in base}
                for lg in pool[L-1:]:
                    if lg["ticker"] in base_tks:
                        continue
                    cand = base + [lg]
                    sig = tuple(sorted((x["ticker"], x["side"]) for x in cand))
                    if sig not in seen_tickets:
                        chosen = cand
                        seen_tickets.add(sig)
                        break

        elif policy == "W1_COS085B":
            # <=2 per leg across wave, <=2 per game across wave, distinct tickers within ticket
            for max_g in (2, 3, 4, 99):
                if len(chosen) == L:
                    break
                for lg in pool:
                    if len(chosen) == L:
                        break
                    key = (lg["ticker"], lg["side"])
                    if key in chosen_tks:
                        continue
                    if leg_uses[key] >= 2 and max_g == 2:
                        continue
                    if game_uses[lg["game_key"]] >= max_g:
                        continue
                    chosen.append(lg)
                    chosen_tks.add(key)

        elif policy == "W2_DISJOINT_GAME":
            # Strict disjoint-game within ticket (1 leg/game) and minimum game reuse across wave
            for cap in (0, 1, 2, 3, 5, 99):
                if len(chosen) == L:
                    break
                for lg in pool:
                    if len(chosen) == L:
                        break
                    key = (lg["ticker"], lg["side"])
                    if key in chosen_tks or lg["game_key"] in chosen_games:
                        continue
                    if game_uses[lg["game_key"]] > cap:
                        continue
                    if leg_uses[key] > cap:
                        continue
                    chosen.append(lg)
                    chosen_tks.add(key)
                    chosen_games.add(lg["game_key"])

        elif policy == "W3_CROSS_SPORT_ORTHO":
            # Round-robin sports within each ticket + disjoint games + min reuse across wave
            for slot in range(L):
                target_sp = sports_avail[(k + slot) % len(sports_avail)]
                picked = None
                for sp_try in [target_sp] + [s for s in sports_avail if s != target_sp]:
                    if picked is not None:
                        break
                    for cap in (0, 1, 2, 3, 5, 99):
                        for lg in by_sport[sp_try]:
                            key = (lg["ticker"], lg["side"])
                            if key in chosen_tks or lg["game_key"] in chosen_games:
                                continue
                            if game_uses[lg["game_key"]] > cap or leg_uses[key] > cap:
                                continue
                            picked = lg
                            break
                        if picked is not None:
                            break
                if picked is not None:
                    chosen.append(picked)
                    chosen_tks.add((picked["ticker"], picked["side"]))
                    chosen_games.add(picked["game_key"])

        if len(chosen) == L:
            for lg in chosen:
                leg_uses[(lg["ticker"], lg["side"])] += 1
                game_uses[lg["game_key"]] += 1
            tickets.append(chosen)

    return tickets


def eval_wave_on_slate(tickets, stake_per_ticket, bankroll=100.0, haircut=0.0):
    if not tickets:
        return None
    total_stake = stake_per_ticket * len(tickets)
    payout = 0.0
    n_hits = 0
    bp64_passes = 0
    ratios = []
    asks = []
    spreads = []
    for t in tickets:
        cm = combo_metrics(t, haircut=haircut)
        if cm["hit"] == 1:
            n_hits += 1
            payout += stake_per_ticket * cm["m_net"]
        if cm["bp64_pass"]:
            bp64_passes += 1
        ratios.append(cm["bp64_ratio"])
        asks.append(cm["mean_ask"])
        spreads.append(cm["mean_spread"])
    roi = (payout - total_stake) / total_stake
    elogw = math.log(max(1e-6, (bankroll - total_stake + payout) / bankroll))
    return {
        "n_tickets": len(tickets),
        "total_stake": total_stake,
        "payout": payout,
        "roi": roi,
        "any_hit": 1.0 if n_hits >= 1 else 0.0,
        "zero_win": 1.0 if n_hits == 0 else 0.0,
        "n_hits": n_hits,
        "elogw": elogw,
        "bp64_pass_rate": bp64_passes / len(tickets),
        "mean_bp64_ratio": float(np.mean(ratios)),
        "mean_ask": float(np.mean(asks)),
        "mean_spread": float(np.mean(spreads)),
    }


def eval_rollover_on_slate(pool, policy="W3_CROSS_SPORT_ORTHO", bankroll=100.0, haircut=0.0):
    """V-403a 2-stage rollover: 6 x $2 Stage-1 2-leg combos; each Stage-1 hit rolls full payout into a disjoint Stage-2 2-leg combo."""
    all_tix = build_wave(pool, 12, 2, policy)
    if len(all_tix) < 12:
        return None
    stage1 = all_tix[:6]
    stage2 = all_tix[6:12]
    total_stake = 12.0
    payout = 0.0
    n_hits = 0
    bp64_passes = 0
    ratios = []
    asks = []
    spreads = []
    for i in range(6):
        c1 = combo_metrics(stage1[i], haircut=haircut)
        c2 = combo_metrics(stage2[i], haircut=haircut)
        ratios.extend([c1["bp64_ratio"], c2["bp64_ratio"]])
        asks.extend([c1["mean_ask"], c2["mean_ask"]])
        spreads.extend([c1["mean_spread"], c2["mean_spread"]])
        if c1["bp64_pass"] and c2["bp64_pass"]:
            bp64_passes += 1
        if c1["hit"] == 1:
            s1_pay = 2.0 * c1["m_net"]
            if c2["hit"] == 1:
                n_hits += 1
                payout += s1_pay * c2["m_net"]
    roi = (payout - total_stake) / total_stake
    elogw = math.log(max(1e-6, (bankroll - total_stake + payout) / bankroll))
    return {
        "n_tickets": 6,
        "total_stake": total_stake,
        "payout": payout,
        "roi": roi,
        "any_hit": 1.0 if n_hits >= 1 else 0.0,
        "zero_win": 1.0 if n_hits == 0 else 0.0,
        "n_hits": n_hits,
        "elogw": elogw,
        "bp64_pass_rate": bp64_passes / 6.0,
        "mean_bp64_ratio": float(np.mean(ratios)),
        "mean_ask": float(np.mean(asks)),
        "mean_spread": float(np.mean(spreads)),
    }


def eval_part2_cell(rows, B=B_BOOT, seed=SEED):
    n = len(rows)
    if n == 0:
        return None
    hit = sum(r["y"] for r in rows) / n
    mean_mid = float(np.mean([r["mid"] for r in rows]))
    mean_ask = float(np.mean([r["ask"] for r in rows]))
    mean_spread = float(np.mean([r["spread"] for r in rows]))

    # Date-clustered & game-clustered ROI
    by_date = defaultdict(lambda: [0.0, 0.0])
    by_game = defaultdict(lambda: [0.0, 0.0])
    for r in rows:
        c = r["ask"] + fee_ceil(r["ask"])
        pnl = (1.0 if r["y"] == 1 else 0.0) - c
        by_date[r["slate_date_et"]][0] += pnl
        by_date[r["slate_date_et"]][1] += c
        by_game[r["game_key"]][0] += pnl
        by_game[r["game_key"]][1] += c

    dates = sorted(by_date.keys())
    games = sorted(by_game.keys())
    total_pnl = sum(v[0] for v in by_date.values())
    total_cost = sum(v[1] for v in by_date.values())
    roi = total_pnl / total_cost if total_cost > 0 else 0.0

    def boot_cluster(group_dict, keys, s):
        D = len(keys)
        pnls = np.array([group_dict[k][0] for k in keys], dtype=np.float64)
        costs = np.array([group_dict[k][1] for k in keys], dtype=np.float64)
        if D <= 1:
            return [roi, roi], 1.0, 1.0
        rng = np.random.default_rng(s)
        idx = rng.integers(0, D, size=(B, D))
        bp = pnls[idx].sum(axis=1)
        bc = costs[idx].sum(axis=1)
        boots = np.where(bc > 0, bp / bc, 0.0)
        lo, hi = np.percentile(boots, [2.5, 97.5])
        # Two-sided p-value (centered) & one-sided p-value for ROI > 0
        centered = boots - roi
        p_two = max(float((np.abs(centered) >= abs(roi)).mean()), 1.0 / (B + 1))
        p_gt0 = max(float((boots <= 0.0).mean()), 1.0 / (B + 1))
        return [round(float(lo), 6), round(float(hi), 6)], round(p_two, 6), round(p_gt0, 6)

    date_ci, p_two_date, p_gt0_date = boot_cluster(by_date, dates, seed)
    game_ci, p_two_game, p_gt0_game = boot_cluster(by_game, games, seed + 1)

    date_rois = [by_date[d][0] / by_date[d][1] for d in dates if by_date[d][1] > 0]
    game_rois = [by_game[g][0] / by_game[g][1] for g in games if by_game[g][1] > 0]
    lodo_pos = sum(1 for x in date_rois if x > 0) / len(date_rois) if date_rois else 0.0
    logo_pos = sum(1 for x in game_rois if x > 0) / len(game_rois) if game_rois else 0.0

    # LODO leave-one-date-out ROI stability
    lodo_loo_pos = 0
    if len(dates) > 1:
        for d in dates:
            p_loo = total_pnl - by_date[d][0]
            c_loo = total_cost - by_date[d][1]
            if c_loo > 0 and (p_loo / c_loo) > 0:
                lodo_loo_pos += 1
        lodo_loo_pct = lodo_loo_pos / len(dates)
    else:
        lodo_loo_pct = 0.0

    return {
        "n_legs": n,
        "n_games": len(games),
        "n_dates": len(dates),
        "hit_rate": round(hit, 5),
        "mean_mid": round(mean_mid, 5),
        "mean_ask": round(mean_ask, 5),
        "mean_spread": round(mean_spread, 5),
        "hit_minus_mid": round(hit - mean_mid, 5),
        "hit_minus_ask": round(hit - mean_ask, 5),
        "post_ceil_fee_roi": round(roi, 6),
        "date_ci95": date_ci,
        "game_ci95": game_ci,
        "p_two_sided_date": p_two_date,
        "p_gt0_date": p_gt0_date,
        "p_two_sided_game": p_two_game,
        "lodo_pct_dates_pos": round(lodo_pos, 4),
        "lodo_loo_pct_pos": round(lodo_loo_pct, 4),
        "logo_pct_games_pos": round(logo_pos, 4),
        "min_date_roi": round(min(date_rois), 5) if date_rois else None,
        "max_date_roi": round(max(date_rois), 5) if date_rois else None,
    }


def main():
    spec_sha = hashlib.sha256(open(SPEC_PATH, "rb").read()).hexdigest()
    a_keys, a_meta = load_dataset_a_keys()
    b_full, b_disjoint, b_meta = load_dataset_b(a_keys)

    # ---- PART 1: MULTI-WAVE PORTFOLIO ORTHOGONALIZATION ----
    # Group STD legs in [0.80, 0.96], spread <= 0.10 by slate_date_et
    by_slate = defaultdict(list)
    for r in b_disjoint:
        if r["is_prot"]:
            continue
        if 0.80 <= r["ask"] <= 0.96 and r["spread"] <= 0.10:
            by_slate[r["slate_date_et"]].append(r)

    valid_slates = sorted([
        d for d, rows in by_slate.items()
        if len({x["sport"] for x in rows}) >= 2 and len(rows) >= 24
    ])

    # Sort each slate's pool by (cal_p - ask - fee_ceil(ask)) descending, fallback (mid - ask)
    pools = {}
    for d in valid_slates:
        rows = by_slate[d]
        def score_leg(x):
            p = x["cal_p"] if x["cal_p"] is not None else x["mid"]
            return (p - x["ask"] - fee_ceil(x["ask"]), -x["spread"], x["ask"])
        pools[d] = sorted(rows, key=score_leg, reverse=True)

    policies = ["W0_UNCONSTRAINED", "W1_COS085B", "W2_DISJOINT_GAME", "W3_CROSS_SPORT_ORTHO"]
    part1 = {"n_slates": len(valid_slates), "slates": valid_slates, "by_L": {}, "v403a_sizing": {}, "rfq_haircut_sensitivity": {}}

    cell_pvals = {}

    for L in (4, 8):
        res_L = {}
        per_date_metrics = {pol: {} for pol in policies}
        for pol in policies:
            for d in valid_slates:
                tix = build_wave(pools[d], 12, L, pol)
                m = eval_wave_on_slate(tix, 1.0, bankroll=100.0, haircut=0.0)
                per_date_metrics[pol][d] = m
            # Summarize across dates
            res_L[pol] = {
                "p_ge1_hit": cluster_boot_single({d: per_date_metrics[pol][d]["any_hit"] for d in valid_slates}, valid_slates),
                "zero_win_rate": round(float(np.mean([per_date_metrics[pol][d]["zero_win"] for d in valid_slates])), 4),
                "n_zero_win_nights": int(sum(per_date_metrics[pol][d]["zero_win"] for d in valid_slates)),
                "wave_roi": cluster_boot_single({d: per_date_metrics[pol][d]["roi"] for d in valid_slates}, valid_slates),
                "elogw": cluster_boot_single({d: per_date_metrics[pol][d]["elogw"] for d in valid_slates}, valid_slates),
                "mean_bp64_pass_rate": round(float(np.mean([per_date_metrics[pol][d]["bp64_pass_rate"] for d in valid_slates])), 4),
                "mean_bp64_ratio": round(float(np.mean([per_date_metrics[pol][d]["mean_bp64_ratio"] for d in valid_slates])), 4),
                "mean_ask": round(float(np.mean([per_date_metrics[pol][d]["mean_ask"] for d in valid_slates])), 5),
                "mean_spread": round(float(np.mean([per_date_metrics[pol][d]["mean_spread"] for d in valid_slates])), 5),
            }

        # Pairwise deltas vs W1_COS085B
        deltas = {}
        for pol in ("W0_UNCONSTRAINED", "W2_DISJOINT_GAME", "W3_CROSS_SPORT_ORTHO"):
            deltas[f"{pol}_vs_W1"] = {
                "p_ge1_hit": cluster_boot_delta(
                    {d: per_date_metrics[pol][d]["any_hit"] for d in valid_slates},
                    {d: per_date_metrics["W1_COS085B"][d]["any_hit"] for d in valid_slates},
                    valid_slates,
                ),
                "wave_roi": cluster_boot_delta(
                    {d: per_date_metrics[pol][d]["roi"] for d in valid_slates},
                    {d: per_date_metrics["W1_COS085B"][d]["roi"] for d in valid_slates},
                    valid_slates,
                ),
                "elogw": cluster_boot_delta(
                    {d: per_date_metrics[pol][d]["elogw"] for d in valid_slates},
                    {d: per_date_metrics["W1_COS085B"][d]["elogw"] for d in valid_slates},
                    valid_slates,
                ),
                "spread_delta": round(res_L[pol]["mean_spread"] - res_L["W1_COS085B"]["mean_spread"], 5),
                "ask_delta": round(res_L[pol]["mean_ask"] - res_L["W1_COS085B"]["mean_ask"], 5),
            }
        part1["by_L"][f"L{L}"] = {"policies": res_L, "deltas_vs_W1": deltas}

        if L == 4:
            cell_pvals["P1_L4_W2_vs_W1_Pge1"] = deltas["W2_DISJOINT_GAME_vs_W1"]["p_ge1_hit"]["p_two_sided"]
            cell_pvals["P1_L4_W3_vs_W1_Pge1"] = deltas["W3_CROSS_SPORT_ORTHO_vs_W1"]["p_ge1_hit"]["p_two_sided"]
            cell_pvals["P1_L4_W2_vs_W1_ROI"] = deltas["W2_DISJOINT_GAME_vs_W1"]["wave_roi"]["p_two_sided"]
            cell_pvals["P1_L4_W3_vs_W1_ROI"] = deltas["W3_CROSS_SPORT_ORTHO_vs_W1"]["wave_roi"]["p_two_sided"]
            cell_pvals["P1_L4_W3_vs_W1_ElogW"] = deltas["W3_CROSS_SPORT_ORTHO_vs_W1"]["elogw"]["p_two_sided"]
        elif L == 8:
            cell_pvals["P1_L8_W2_vs_W1_Pge1"] = deltas["W2_DISJOINT_GAME_vs_W1"]["p_ge1_hit"]["p_two_sided"]
            cell_pvals["P1_L8_W3_vs_W1_Pge1"] = deltas["W3_CROSS_SPORT_ORTHO_vs_W1"]["p_ge1_hit"]["p_two_sided"]
            cell_pvals["P1_L8_W3_vs_W1_ROI"] = deltas["W3_CROSS_SPORT_ORTHO_vs_W1"]["wave_roi"]["p_two_sided"]

    # V-403a Sizing Sweep on W3_CROSS_SPORT_ORTHO (L=4)
    s1_d, s2_d, s3_d = {}, {}, {}
    for d in valid_slates:
        s1_d[d] = eval_wave_on_slate(build_wave(pools[d], 12, 4, "W3_CROSS_SPORT_ORTHO"), 1.0, 100.0, 0.0)
        s2_d[d] = eval_wave_on_slate(build_wave(pools[d], 4, 4, "W3_CROSS_SPORT_ORTHO"), 3.0, 100.0, 0.0)
        s3_d[d] = eval_rollover_on_slate(pools[d], "W3_CROSS_SPORT_ORTHO", 100.0, 0.0)

    def summarize_arm(arm_d):
        return {
            "p_ge1_hit": cluster_boot_single({d: arm_d[d]["any_hit"] for d in valid_slates}, valid_slates),
            "zero_win_rate": round(float(np.mean([arm_d[d]["zero_win"] for d in valid_slates])), 4),
            "n_zero_win_nights": int(sum(arm_d[d]["zero_win"] for d in valid_slates)),
            "wave_roi": cluster_boot_single({d: arm_d[d]["roi"] for d in valid_slates}, valid_slates),
            "elogw": cluster_boot_single({d: arm_d[d]["elogw"] for d in valid_slates}, valid_slates),
            "mean_bp64_pass_rate": round(float(np.mean([arm_d[d]["bp64_pass_rate"] for d in valid_slates])), 4),
            "mean_bp64_ratio": round(float(np.mean([arm_d[d]["mean_bp64_ratio"] for d in valid_slates])), 4),
        }

    v403a_d4x3_roi = cluster_boot_delta({d: s2_d[d]["roi"] for d in valid_slates}, {d: s1_d[d]["roi"] for d in valid_slates}, valid_slates)
    v403a_d4x3_pge1 = cluster_boot_delta({d: s2_d[d]["any_hit"] for d in valid_slates}, {d: s1_d[d]["any_hit"] for d in valid_slates}, valid_slates)
    v403a_droll_roi = cluster_boot_delta({d: s3_d[d]["roi"] for d in valid_slates}, {d: s1_d[d]["roi"] for d in valid_slates}, valid_slates)
    v403a_droll_elogw = cluster_boot_delta({d: s3_d[d]["elogw"] for d in valid_slates}, {d: s1_d[d]["elogw"] for d in valid_slates}, valid_slates)

    part1["v403a_sizing"] = {
        "S1_12x1": summarize_arm(s1_d),
        "S2_4x3": summarize_arm(s2_d),
        "S3_ROLLOVER_2STAGE": summarize_arm(s3_d),
        "deltas_vs_12x1": {
            "4x3_roi": v403a_d4x3_roi,
            "4x3_pge1": v403a_d4x3_pge1,
            "rollover_roi": v403a_droll_roi,
            "rollover_elogw": v403a_droll_elogw,
        },
    }
    cell_pvals["P1_V403a_4x3_vs_12x1_ROI"] = v403a_d4x3_roi["p_two_sided"]
    cell_pvals["P1_V403a_4x3_vs_12x1_Pge1"] = v403a_d4x3_pge1["p_two_sided"]
    cell_pvals["P1_V403a_Rollover_vs_12x1_ROI"] = v403a_droll_roi["p_two_sided"]
    cell_pvals["P1_V403a_Rollover_vs_12x1_ElogW"] = v403a_droll_elogw["p_two_sided"]

    # RFQ haircut sensitivity on W3_CROSS_SPORT_ORTHO L=4 12x$1
    for hc in (0.0, 0.10, 0.20):
        hc_d = {d: eval_wave_on_slate(build_wave(pools[d], 12, 4, "W3_CROSS_SPORT_ORTHO"), 1.0, 100.0, hc) for d in valid_slates}
        part1["rfq_haircut_sensitivity"][f"haircut_{int(hc*100)}pct"] = summarize_arm(hc_d)

    # ---- PART 2: V-403b DATASET B REPLICATION AUDIT ----
    target_specs = [
        ("P2_nba_STD_no_0.85-0.90", "nba", False, "no", "0.85-0.90"),
        ("P2_nhl_STD_no_0.90-0.95", "nhl", False, "no", "0.90-0.95"),
        ("P2_nba_STD_no_0.90-0.95", "nba", False, "no", "0.90-0.95"),
        ("P2_nhl_STD_no_0.85-0.90", "nhl", False, "no", "0.85-0.90"),
        ("P2_nba_STD_yes_0.85-0.90", "nba", False, "yes", "0.85-0.90"),
        ("P2_nba_STD_yes_0.90-0.95", "nba", False, "yes", "0.90-0.95"),
        ("P2_ncaab_STD_no_0.85-0.90", "ncaab", False, "no", "0.85-0.90"),
        ("P2_ncaab_STD_no_0.90-0.95", "ncaab", False, "no", "0.90-0.95"),
    ]

    part2 = {"cells_disjoint_B_minus_A": {}, "cells_full_B": {}, "spec_curve": {}}
    for cname, sp, is_prot, sd, band in target_specs:
        sub_disj = [r for r in b_disjoint if r["sport"] == sp and r["is_prot"] == is_prot and r["side"] == sd and band_of(r["ask"]) == band]
        sub_full = [r for r in b_full if r["sport"] == sp and r["is_prot"] == is_prot and r["side"] == sd and band_of(r["ask"]) == band]
        ev_disj = eval_part2_cell(sub_disj)
        ev_full = eval_part2_cell(sub_full)
        part2["cells_disjoint_B_minus_A"][cname] = ev_disj
        part2["cells_full_B"][cname] = ev_full
        cell_pvals[cname] = ev_disj["p_two_sided_date"] if ev_disj else 1.0

        # Spec curve: 4 sub-specs (disjoint, full, tight spread <= 0.03, cal_p > ask)
        sub_tight = [r for r in sub_disj if r["spread"] <= 0.03]
        sub_calgt = [r for r in sub_disj if r["cal_p"] is not None and r["cal_p"] > r["ask"]]
        sc_list = []
        for label, srows in [("disjoint", sub_disj), ("full", sub_full), ("tight_sp<=0.03", sub_tight), ("cal_p>ask", sub_calgt)]:
            e = eval_part2_cell(srows)
            if e:
                sc_list.append({"spec": label, "n": e["n_legs"], "roi": e["post_ceil_fee_roi"], "date_ci95": e["date_ci95"], "clears_0_pos": e["date_ci95"][0] > 0})
        part2["spec_curve"][cname] = sc_list

    # Multiplicity across all 20 cells
    bh_q, holm_p = bh_holm(cell_pvals)
    multiplicity = {
        "n_cells": len(cell_pvals),
        "cells": {
            k: {
                "p_raw": round(cell_pvals[k], 6),
                "bh_q": round(bh_q[k], 6),
                "holm_p": round(holm_p[k], 6),
            }
            for k in cell_pvals
        },
    }

    out = {
        "exp_id": "exp333",
        "idea_id": "IDEA-2026-12-25-403",
        "spec_sha256": spec_sha,
        "dataset_a_meta": a_meta,
        "dataset_b_meta": b_meta,
        "part1_wave_orthogonalization": part1,
        "part2_dataset_b_replication": part2,
        "multiplicity_20_cells": multiplicity,
    }
    with open(OUT_JSON, "w") as f:
        json.dump(out, f, indent=2)
    print("WROTE", OUT_JSON)
    print("DATASET A META:", json.dumps(a_meta))
    print("DATASET B META:", json.dumps(b_meta))
    print("\n=== PART 1 (L=4, 12x$1) ===")
    for pol in policies:
        v = part1["by_L"]["L4"]["policies"][pol]
        print(f"  {pol}: P>=1={v['p_ge1_hit']['pt']:.4f} {v['p_ge1_hit']['ci95']} | 0-win={v['n_zero_win_nights']}/{part1['n_slates']} | ROI={v['wave_roi']['pt']*100:.2f}% {v['wave_roi']['ci95']} | ElogW={v['elogw']['pt']:.5f} | BP64={v['mean_bp64_pass_rate']*100:.1f}% (ratio={v['mean_bp64_ratio']:.3f}) | sp={v['mean_spread']:.4f}")
    print("--- L=4 Deltas vs W1 ---")
    for k, v in part1["by_L"]["L4"]["deltas_vs_W1"].items():
        print(f"  {k}: dP>=1={v['p_ge1_hit']['pt']:+.4f} {v['p_ge1_hit']['ci95']} p={v['p_ge1_hit']['p_two_sided']} | dROI={v['wave_roi']['pt']*100:+.2f}% p={v['wave_roi']['p_two_sided']} | dElogW={v['elogw']['pt']:+.5f} p={v['elogw']['p_two_sided']} | dSp={v['spread_delta']:+.4f}")

    print("\n=== PART 1 (L=8, 12x$1) ===")
    for pol in policies:
        v = part1["by_L"]["L8"]["policies"][pol]
        print(f"  {pol}: P>=1={v['p_ge1_hit']['pt']:.4f} | 0-win={v['n_zero_win_nights']}/{part1['n_slates']} | ROI={v['wave_roi']['pt']*100:.2f}% | ElogW={v['elogw']['pt']:.5f} | BP64={v['mean_bp64_pass_rate']*100:.1f}% (ratio={v['mean_bp64_ratio']:.3f})")
    print("--- L=8 Deltas vs W1 ---")
    for k, v in part1["by_L"]["L8"]["deltas_vs_W1"].items():
        print(f"  {k}: dP>=1={v['p_ge1_hit']['pt']:+.4f} {v['p_ge1_hit']['ci95']} p={v['p_ge1_hit']['p_two_sided']} | dROI={v['wave_roi']['pt']*100:+.2f}% p={v['wave_roi']['p_two_sided']}")

    print("\n=== V-403a SIZING SWEEP (W3, $12) ===")
    for arm in ("S1_12x1", "S2_4x3", "S3_ROLLOVER_2STAGE"):
        v = part1["v403a_sizing"][arm]
        print(f"  {arm}: P>=1={v['p_ge1_hit']['pt']:.4f} | 0-win={v['n_zero_win_nights']}/{part1['n_slates']} | ROI={v['wave_roi']['pt']*100:.2f}% {v['wave_roi']['ci95']} | ElogW={v['elogw']['pt']:.5f} | BP64={v['mean_bp64_pass_rate']*100:.1f}%")
    print("--- V-403a Haircuts (W3 L=4 12x$1) ---")
    for hc, v in part1["rfq_haircut_sensitivity"].items():
        print(f"  {hc}: ROI={v['wave_roi']['pt']*100:.2f}% | BP64={v['mean_bp64_pass_rate']*100:.1f}% (ratio={v['mean_bp64_ratio']:.3f})")

    print("\n=== PART 2: V-403b DATASET B REPLICATION (DISJOINT B \\ A) ===")
    for cname, v in part2["cells_disjoint_B_minus_A"].items():
        m = multiplicity["cells"][cname]
        print(f"  {cname}: n={v['n_legs']} g={v['n_games']} d={v['n_dates']} | hit={v['hit_rate']*100:.2f}% mid={v['mean_mid']*100:.2f}% ask={v['mean_ask']*100:.2f}% | ROI={v['post_ceil_fee_roi']*100:+.2f}% dCI={v['date_ci95']} gCI={v['game_ci95']} | LODO={v['lodo_pct_dates_pos']*100:.1f}% LOGO={v['logo_pct_games_pos']*100:.1f}% | p={m['p_raw']:.4f} BH_q={m['bh_q']:.4f} Holm={m['holm_p']:.4f}")


if __name__ == "__main__":
    main()
