#!/usr/bin/env python3
"""FBQ-318: Daily $1 high-certainty single-leg rollover chains vs multi-leg chalk combos.

Research only. Read-only inputs:
  - research/freebuff_runs/fs_parlay_legs.parquet
  - research/freebuff_runs/fs_parlay_forward_legs.parquet
  - /workspace/master-betting/data/real_kalshi_combos.jsonl (read-only)
  - research/freebuff_runs/rfq_fills.csv (derived haircut table, read-only)
No SQLite database is opened. No bets, no trading APIs, no secrets, no git push.
All outputs stay under research/freebuff_runs/.
"""
from __future__ import annotations

import datetime as dt
import json
import math
import os
import subprocess
import sys
from collections import defaultdict

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

STUDY = "FBQ-318"
PREFIX = "fbq318_daily_1dollar_high_certainty_rollover_vs_chalk_combos"
LEGS = os.path.join(HERE, "fs_parlay_legs.parquet")
FWD = os.path.join(HERE, "fs_parlay_forward_legs.parquet")
COMBOS = "/workspace/master-betting/data/real_kalshi_combos.jsonl"
RFQ_FILLS = os.path.join(HERE, "rfq_fills.csv")
OUT_JSON = os.path.join(HERE, PREFIX + ".json")
OUT_MD = os.path.join(HERE, PREFIX + ".md")
MASTER = os.path.join(HERE, "MASTER_FINDINGS.md")
WORK = os.path.join(HERE, "fbq318_work")
FROZEN = os.path.join(HERE, "frozen_evaluator.py")
BLIND = os.path.join(HERE, "blind_recompute.py")

SEED = 3182026
B_BOOT = 1000
BAD_MD = {"11-28", "11-29"}
BANDS = [("0.70-0.75", 0.70, 0.75), ("0.75-0.80", 0.75, 0.80),
         ("0.80-0.85", 0.80, 0.85), ("0.85-0.90", 0.85, 0.90),
         ("0.90-0.95", 0.90, 0.95)]
BAND_LABELS = [b[0] for b in BANDS]
UNIVERSES = ["all", "NHL_points_NO", "NBA_props", "NFL_props"]
NS = [2, 3, 4, 5, 7, 10]
FEE_MODES = {"taker": 0.07, "maker_stress": 0.0175}
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25", "panel": "hist"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26", "panel": "hist"},
    {"name": "F3", "train": ["2023-24", "2024-25", "2025-26"], "test": "2026-27-Dec", "panel": "fwd"},
]
CAL_PRIOR_K = 25.0
MIN_GATE_DAYS = 50
MIN_GATE_COMBOS = 30


def log(*msg):
    print("[%s %s]" % (STUDY, dt.datetime.now().strftime("%H:%M:%S")), *msg, flush=True)


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer, int)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if math.isfinite(v) else None
    if o is None or isinstance(o, str):
        return o
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return str(o)


def write_json(obj, path):
    with open(path, "w") as fh:
        json.dump(clean(obj), fh, indent=1, allow_nan=False)


def exact_fee(contracts, price, rate):
    """Exact Kalshi order fee ceil(rate*C*P*(1-P)*100)/100, matching frozen_evaluator."""
    c = np.asarray(contracts, float)
    p = np.clip(np.asarray(price, float), 0.0, 1.0)
    cents = rate * c * p * (1.0 - p) * 100.0
    return np.ceil(np.round(cents, 6) - 1e-9) / 100.0


def solve_contracts(stake, price, rate):
    """Contracts C and fee so that C*price + fee == stake (integer dollars deployed)."""
    stake = np.asarray(stake, float)
    p = np.asarray(price, float)
    fee = exact_fee(stake / np.maximum(p, 1e-9), p, rate)
    for _ in range(6):
        c_pre = np.maximum(stake - fee, 0.0)
        c = c_pre / np.maximum(p, 1e-9)
        new_fee = exact_fee(c, p, rate)
        if np.allclose(new_fee, fee, atol=1e-12):
            fee = new_fee
            break
        fee = new_fee
    c = np.maximum(stake - fee, 0.0) / np.maximum(p, 1e-9)
    fee = exact_fee(c, p, rate)
    return c, fee


def norm_market(sport, market):
    s = str(sport).upper()
    m = str(market).lower()
    if s == "NHL":
        return {"points": "player_points", "player_points": "player_points",
                "goals": "player_goals", "player_goals": "player_goals",
                "assists": "player_assists", "player_assists": "player_assists",
                "shots_on_goal": "player_shots_on_goal",
                "player_shots_on_goal": "player_shots_on_goal"}.get(m, m)
    if s == "NBA":
        return {"points": "pts", "player_points": "pts", "pts": "pts",
                "rebounds": "reb", "player_rebounds": "reb", "reb": "reb",
                "assists": "ast", "player_assists": "ast", "ast": "ast",
                "threes": "tpm", "player_threes": "tpm", "3pm": "tpm", "tpm": "tpm"}.get(m, m)
    return m


def load_panel(path, mode):
    use = ["sport", "season", "date", "gid", "market", "side", "ask", "fair", "hit"]
    d = pd.read_parquet(path, columns=use)
    d["date"] = d["date"].astype(str).str[:10]
    d["sport"] = d["sport"].astype(str).str.upper()
    d["market"] = [norm_market(s, m) for s, m in zip(d["sport"], d["market"])]
    d["side"] = d["side"].astype(str).str.upper()
    d["gid"] = d["gid"].astype(str)
    d = d[d["sport"].isin(["NBA", "NFL", "NHL", "NCAAB"])]
    d = d[d["hit"].isin([0, 1])]
    d = d[np.isfinite(d["ask"]) & np.isfinite(d["fair"])]
    d = d[(d["ask"] > 0.0) & (d["ask"] < 1.0) & (d["fair"] > 0.0) & (d["fair"] < 1.0)]
    d = d[~d["date"].str[-5:].isin(BAD_MD)]
    if mode == "hist":
        d = d[d["season"].isin(["2023-24", "2024-25", "2025-26"])]
    else:
        d = d[(d["date"] >= "2026-12-01") & (d["date"] <= "2026-12-31")]
    d["hit"] = d["hit"].astype(int)
    d["fair"] = d["fair"].astype(float)
    d["ask"] = d["ask"].astype(float)
    d = d[(d["fair"] >= 0.70) & (d["fair"] < 0.95)].copy()
    d["band_idx"] = np.clip(np.floor((d["fair"].to_numpy() - 0.70) / 0.05).astype(int), 0, 4)
    d["band"] = [BAND_LABELS[i] for i in d["band_idx"]]
    d["cell"] = (d["sport"] + "|" + d["market"] + "|" + d["side"] + "|" +
                 d["band_idx"].astype(str))
    d = d.sort_values(["date", "gid", "ask"]).reset_index(drop=True)
    return d


def universe_mask(df, u):
    if u == "all":
        return np.ones(len(df), dtype=bool)
    if u == "NHL_points_NO":
        return ((df["sport"] == "NHL") & (df["market"] == "player_points") &
                (df["side"] == "NO")).to_numpy()
    if u == "NBA_props":
        return ((df["sport"] == "NBA") &
                df["market"].isin(["pts", "reb", "ast", "tpm"])).to_numpy()
    if u == "NFL_props":
        return ((df["sport"] == "NFL") &
                df["market"].str.startswith("player_")).to_numpy()
    raise ValueError(u)


def attach_pcal(hist, fwd):
    """Expanding prior-date calibrated hit probability; F3 uses frozen historical snapshot."""
    cells = sorted(hist["cell"].unique())
    cell_to_code = {c: i for i, c in enumerate(cells)}
    C = len(cells)
    hits = np.zeros(C, dtype=float)
    n = np.zeros(C, dtype=float)
    h_codes = hist["cell"].map(cell_to_code).to_numpy()
    pcal = np.full(len(hist), np.nan, dtype=float)
    dates = hist["date"].to_numpy()
    fair = hist["fair"].to_numpy(float)
    hit = hist["hit"].to_numpy(float)
    # group indices by date (sorted already)
    uniq, starts = np.unique(dates, return_index=True)
    starts = list(starts) + [len(dates)]
    log("calibration hist dates=%d cells=%d rows=%d" % (len(uniq), C, len(hist)))
    for i in range(len(uniq)):
        a, b = starts[i], starts[i + 1]
        cc = h_codes[a:b]
        pcal[a:b] = (hits[cc] + CAL_PRIOR_K * fair[a:b]) / (n[cc] + CAL_PRIOR_K)
        hits += np.bincount(cc, weights=hit[a:b], minlength=C)
        n += np.bincount(cc, minlength=C)
    hist["p_cal"] = pcal
    # frozen snapshot for F3 (zero-refit, no F3 updates)
    f_codes = fwd["cell"].map(cell_to_code).to_numpy()
    ffair = fwd["fair"].to_numpy(float)
    fp = np.full(len(fwd), np.nan, dtype=float)
    known = ~pd.isna(f_codes)
    if known.any():
        ci = f_codes[known].astype(int)
        fp[known] = (hits[ci] + CAL_PRIOR_K * ffair[known]) / (n[ci] + CAL_PRIOR_K)
    fp[~known] = ffair[~known]
    fwd["p_cal"] = fp
    return hist, fwd, {"n_cells_hist": int(C), "prior_k": CAL_PRIOR_K,
                       "hist_snapshot_hits_total": float(hits.sum()),
                       "hist_snapshot_n_total": float(n.sum())}


def build_selection(df):
    """Per date x universe x band: top-1 by p_cal, and top-10 distinct-gid list."""
    sel = {}
    date_groups = df.groupby("date", sort=True).indices
    pcal = df["p_cal"].to_numpy(float)
    ask = df["ask"].to_numpy(float)
    for d, idx in date_groups.items():
        sub = df.iloc[idx]
        p_sub = pcal[idx]
        ask_sub = ask[idx]
        for u in UNIVERSES:
            um = universe_mask(sub, u)
            if not um.any():
                continue
            for bi, label in enumerate(BAND_LABELS):
                bm = um & (sub["band_idx"].to_numpy() == bi)
                if not bm.any():
                    continue
                ix = np.where(bm)[0]
                order = ix[np.lexsort((ask_sub[ix], -p_sub[ix]))]
                top1 = None
                recs = []
                seen = set()
                for j in order:
                    row = sub.iloc[j]
                    rec = {"date": d, "gid": str(row["gid"]), "sport": str(row["sport"]),
                           "market": str(row["market"]), "side": str(row["side"]),
                           "ask": float(row["ask"]), "fair": float(row["fair"]),
                           "hit": int(row["hit"]), "p_cal": float(row["p_cal"]),
                           "band": label, "band_idx": int(bi)}
                    if top1 is None:
                        top1 = rec
                    if rec["gid"] not in seen:
                        recs.append(rec)
                        seen.add(rec["gid"])
                    if len(recs) >= 10:
                        break
                sel[(d, u, label)] = {"top1": top1, "top10": recs,
                                      "n_candidates": int(len(ix)), "n_distinct_gid": int(
                                          len(seen))}
    return sel


def haircut_table():
    """Observed RFQ haircut H = product(leg asks)/combo fill price, by leg count."""
    out = {}
    # direct read-only from real_kalshi_combos.jsonl where ask_joint and fill_yes_price exist
    combo_h = defaultdict(list)
    with open(COMBOS, "r") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except Exception:
                continue
            nl = r.get("n_legs")
            fy = r.get("fill_yes_price")
            aj = r.get("ask_joint")
            if nl is None or fy is None or aj is None:
                continue
            try:
                nl = int(nl)
                fy = float(fy)
                aj = float(aj)
            except Exception:
                continue
            if nl >= 2 and fy > 0 and aj > 0:
                combo_h[nl].append(aj / fy)
    rfq_h = defaultdict(list)
    if os.path.exists(RFQ_FILLS):
        x = pd.read_csv(RFQ_FILLS)
        if "n_legs" in x.columns and "fill_fair_a_prefee" in x.columns:
            xx = x[np.isfinite(x["fill_fair_a_prefee"]) & (x["fill_fair_a_prefee"] > 0)]
            for nl, g in xx.groupby("n_legs"):
                rfq_h[int(nl)].extend(g["fill_fair_a_prefee"].astype(float).tolist())
    avail = {}
    for k, v in combo_h.items():
        avail[k] = {"values": v, "source": "real_kalshi_combos"}
    for k, v in rfq_h.items():
        if k not in avail:
            avail[k] = {"values": v, "source": "rfq_fills_derived"}
    # Prefer direct real_kalshi_combos exact K; fallback nearest available (rfq derived)
    for N in NS:
        if N in combo_h and len(combo_h[N]) > 0:
            vals = combo_h[N]
            out[N] = {"H": float(np.median(vals)), "n_obs": int(len(vals)),
                      "source": "real_kalshi_combos_exact_K",
                      "values": [round(float(v), 4) for v in vals[:10]]}
        elif N in avail:
            vals = avail[N]["values"]
            out[N] = {"H": float(np.median(vals)), "n_obs": int(len(vals)),
                      "source": avail[N]["source"] + "_exact_K",
                      "values": [round(float(v), 4) for v in vals[:10]]}
        else:
            cand_k = sorted(avail.keys(), key=lambda k: abs(k - N))[:2]
            vals = []
            for k in cand_k:
                vals.extend(avail[k]["values"])
            if not vals:
                vals = [x for k in avail for x in avail[k]["values"] if k <= 6]
            out[N] = {"H": float(np.median(vals)) if vals else 1.0,
                      "n_obs": int(len(vals)),
                      "source": "nearest_K_" + ",".join(map(str, cand_k)),
                      "values": [round(float(v), 4) for v in vals[:10]]}
    return out


def chain_point(seq, N, rate):
    """Scalar chronological chain simulation; exact integer-dollar floor(B) reinvesting."""
    B = 1.0
    streak = 0
    total_pnl = 0.0
    total_staked = 0.0
    cycles = []
    cyc_staked = 0.0
    cyc_steps = 0
    cyc_start = seq[0]["date"] if seq else None
    cyc_gids = []
    started = 1 if seq else 0
    for leg in seq:
        stake = math.floor(B)
        if stake < 1:
            # cannot place minimum $1; close chain and restart
            profit = B - 1.0
            cycles.append({"profit": profit, "staked": cyc_staked, "completed": False,
                           "steps": cyc_steps, "start_date": cyc_start,
                           "end_date": leg["date"], "gids": list(cyc_gids), "open": False})
            B = 1.0
            streak = 0
            cyc_staked = 0.0
            cyc_steps = 0
            cyc_start = leg["date"]
            cyc_gids = []
            started += 1
            stake = 1
        c, fee = solve_contracts(float(stake), leg["ask"], rate)
        c = float(c)
        if leg["hit"] == 1:
            pnl = c - stake
            B = B - stake + c
            streak += 1
        else:
            pnl = -stake
            B = B - stake
            streak = 0
        total_pnl += pnl
        total_staked += stake
        cyc_staked += stake
        cyc_steps += 1
        cyc_gids.append(leg["gid"])
        done = (leg["hit"] == 0) or (streak >= N)
        if done:
            completed = bool(leg["hit"] == 1 and streak >= N)
            profit = B - 1.0
            cycles.append({"profit": profit, "staked": cyc_staked,
                           "completed": completed, "steps": cyc_steps,
                           "start_date": cyc_start, "end_date": leg["date"],
                           "gids": list(cyc_gids), "open": False})
            B = 1.0
            streak = 0
            cyc_staked = 0.0
            cyc_steps = 0
            cyc_start = None
            cyc_gids = []
    if cyc_steps > 0:
        cycles.append({"profit": B - 1.0, "staked": cyc_staked, "completed": False,
                       "steps": cyc_steps, "start_date": cyc_start,
                       "end_date": seq[-1]["date"], "gids": list(cyc_gids), "open": True})
    completed_n = sum(1 for c in cycles if c["completed"])
    started = len(cycles)
    closed_cycles = [c for c in cycles if not c["open"]]
    per100 = [100.0 * c["profit"] / c["staked"] for c in cycles if c["staked"] > 0]
    closed_per100 = [100.0 * c["profit"] / c["staked"] for c in closed_cycles if c["staked"] > 0]
    roi = total_pnl / total_staked if total_staked > 0 else None
    return {
        "n_days": int(len(seq)), "total_pnl": float(total_pnl),
        "total_staked": float(total_staked),
        "roi": None if roi is None else float(roi),
        "cycles_started": int(started),
        "cycles_closed": int(len(closed_cycles)),
        "cycles_completed": int(completed_n),
        "completion_rate": (float(completed_n / started) if started else None),
        "completion_rate_closed": (float(completed_n / len(closed_cycles))
                                   if closed_cycles else None),
        "cycle_profit_per100_median": (float(np.median(per100)) if per100 else None),
        "cycle_profit_per100_p90": (float(np.percentile(per100, 90)) if per100 else None),
        "cycle_profit_per100_p99": (float(np.percentile(per100, 99)) if per100 else None),
        "cycle_profit_per100_median_closed": (float(np.median(closed_per100))
                                              if closed_per100 else None),
        "cycle_profit_per100_p90_closed": (float(np.percentile(closed_per100, 90))
                                           if closed_per100 else None),
        "cycle_profit_per100_p99_closed": (float(np.percentile(closed_per100, 99))
                                           if closed_per100 else None),
        "cycles": cycles,
    }


def chain_matrix(p_mat, hit_mat, N, rate):
    """Vectorized chain ROI over B bootstrap sequences (rows) of legs."""
    Bn, L = p_mat.shape
    cyc_B = np.ones(Bn, dtype=float)
    streak = np.zeros(Bn, dtype=int)
    total_pnl = np.zeros(Bn, dtype=float)
    total_staked = np.zeros(Bn, dtype=float)
    for t in range(L):
        p = p_mat[:, t]
        h = hit_mat[:, t]
        stake = np.floor(cyc_B)
        active = stake >= 1.0
        stake = np.where(active, stake, 1.0)  # rare; ensures contract solve valid
        c, fee = solve_contracts(stake, p, rate)
        c = np.asarray(c, float)
        pnl = np.where(h == 1, c - stake, -stake)
        cyc_B = cyc_B - stake + np.where(h == 1, c, 0.0)
        total_pnl += np.where(active, pnl, 0.0)
        total_staked += np.where(active, stake, 0.0)
        streak = np.where(h == 1, streak + 1, 0)
        done = (h == 0) | (streak >= N)
        cyc_B = np.where(done, 1.0, cyc_B)
        streak = np.where(done, 0, streak)
    with np.errstate(divide="ignore", invalid="ignore"):
        roi = np.where(total_staked > 0, total_pnl / total_staked, np.nan)
    return total_pnl, total_staked, roi


def combo_point(combos, rate):
    if not combos:
        return {"n_combos": 0, "total_pnl": None, "roi": None}
    p = np.array([c["p_eff"] for c in combos], float)
    h = np.array([c["hit"] for c in combos], int)
    c, fee = solve_contracts(np.ones(len(p)), p, rate)
    c = np.asarray(c, float)
    pnl = np.where(h == 1, c - 1.0, -1.0)
    return {"n_combos": int(len(combos)), "total_pnl": float(pnl.sum()),
            "roi": float(pnl.sum() / len(combos)),
            "mean_p_eff": float(p.mean()), "mean_ask_prod": float(
                np.mean([c["ask_prod"] for c in combos]))}


def boot_quantiles(x):
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    if len(x) == 0:
        return None
    return {"median": float(np.median(x)), "p90": float(np.percentile(x, 90)),
            "p99": float(np.percentile(x, 99)),
            "ci95": [float(np.percentile(x, 2.5)), float(np.percentile(x, 97.5))]}


def evaluate_fold(fold, panel, sel, H_map):
    """Evaluate all universe/band/N/fee cells for one fold."""
    records = []
    fname = fold["name"]
    test = panel[panel["season"] == fold["test"]].copy()
    test_dates = sorted(test["date"].unique())
    log("%s test rows=%d dates=%d" % (fname, len(test), len(test_dates)))
    # verify gid overlap / chronology already asserted in main
    # prebuild combos per (u, band, N) by date
    combo_by = {}
    for u in UNIVERSES:
        for label in BAND_LABELS:
            for N in NS:
                byd = {}
                for d in test_dates:
                    s = sel.get((d, u, label))
                    if not s:
                        continue
                    top = s["top10"]
                    if len(top) < N:
                        continue
                    chosen = top[:N]
                    if len({r["gid"] for r in chosen}) < N:
                        continue
                    ask_prod = float(np.prod([r["ask"] for r in chosen]))
                    H = H_map[N]["H"]
                    p_eff = min(ask_prod / H, 0.999)
                    byd[d] = {"p_eff": p_eff, "ask_prod": ask_prod,
                              "hit": int(all(r["hit"] == 1 for r in chosen)),
                              "gids": [r["gid"] for r in chosen],
                              "sports": [r["sport"] for r in chosen]}
                combo_by[(u, label, N)] = byd
    for u in UNIVERSES:
        for label in BAND_LABELS:
            seq = []
            for d in test_dates:
                s = sel.get((d, u, label))
                if s and s["top1"] is not None:
                    seq.append(s["top1"])
            if not seq:
                # still emit NA cells for all N/fee
                for N in NS:
                    for fm in FEE_MODES:
                        records.append({
                            "fold": fname, "universe": u, "band": label, "N": N,
                            "fee_mode": fm, "n_days": 0, "roi_chain": None,
                            "n_combos": 0, "roi_combo": None, "diff_roi": None,
                            "note": "no selected legs in fold/test universe",
                        })
                continue
            D = len(seq)
            dates_arr = [r["date"] for r in seq]
            gids_arr = [r["gid"] for r in seq]
            p_arr = np.array([r["ask"] for r in seq], float)
            h_arr = np.array([r["hit"] for r in seq], int)
            # bootstrap index matrices
            rng = np.random.default_rng(SEED + abs(hash((fname, u, label))) % 100000)
            # date clusters
            date_idx = rng.integers(0, D, size=(B_BOOT, D))
            date_idx.sort(axis=1)
            # gid clusters
            uniq_g = sorted(set(gids_arr))
            gid_to_seq = {}
            for i, g in enumerate(gids_arr):
                gid_to_seq.setdefault(g, i)
            gseq = np.array([gid_to_seq[g] for g in uniq_g], dtype=int)
            gidx_raw = rng.integers(0, len(uniq_g), size=(B_BOOT, len(uniq_g)))
            gid_seq_idx = gseq[gidx_raw]
            gid_seq_idx.sort(axis=1)
            # date->seq index map
            date_to_idx = {d: i for i, d in enumerate(dates_arr)}
            for N in NS:
                combos_by_date = combo_by[(u, label, N)]
                # map each seq date -> combo p_eff or missing
                c_p = np.full(D, np.nan, float)
                c_h = np.zeros(D, int)
                for i, d in enumerate(dates_arr):
                    cc = combos_by_date.get(d)
                    if cc is not None:
                        c_p[i] = cc["p_eff"]
                        c_h[i] = cc["hit"]
                has_combo = np.isfinite(c_p)
                combos_list = [combos_by_date[d] for d in test_dates
                               if d in combos_by_date]
                for fm, rate in FEE_MODES.items():
                    pt_chain = chain_point(seq, N, rate)
                    pt_combo = combo_point(combos_list, rate)
                    # bootstrap pair
                    out_boot = {}
                    for cname, idxmat in [("date", date_idx), ("gid", gid_seq_idx)]:
                        p_mat = p_arr[idxmat]
                        h_mat = h_arr[idxmat]
                        tp, ts, roi_chain = chain_matrix(p_mat, h_mat, N, rate)
                        # combos on same sampled dates
                        cm_p = c_p[idxmat]
                        cm_h = c_h[idxmat]
                        valid = np.isfinite(cm_p)
                        p_safe = np.where(valid, cm_p, 0.5)
                        ccon, _ = solve_contracts(np.ones_like(p_safe), p_safe, rate)
                        ccon = np.asarray(ccon, float)
                        cpnl = np.where(cm_h == 1, ccon - 1.0, -1.0)
                        cpnl = np.where(valid, cpnl, 0.0)
                        cnt = valid.sum(axis=1)
                        with np.errstate(divide="ignore", invalid="ignore"):
                            roi_combo_b = np.where(cnt > 0, cpnl.sum(axis=1) / cnt, np.nan)
                            diff_b = roi_chain - roi_combo_b
                        ok_c = np.isfinite(roi_chain)
                        rv = roi_chain[ok_c]
                        ok_cb = np.isfinite(roi_combo_b)
                        cbv = roi_combo_b[ok_cb]
                        ok_d = np.isfinite(diff_b)
                        dv = diff_b[ok_d]
                        out_boot[cname] = {
                            "chain_ci": ([float(np.percentile(rv, 2.5)),
                                          float(np.percentile(rv, 97.5))] if len(rv) else None),
                            "chain_p_le0": (float((np.sum(rv <= 0) + 1) / (len(rv) + 1))
                                            if len(rv) else None),
                            "chain_quant": boot_quantiles(100.0 * rv),
                            "combo_ci": ([float(np.percentile(cbv, 2.5)),
                                          float(np.percentile(cbv, 97.5))] if len(cbv) else None),
                            "combo_p_le0": (float((np.sum(cbv <= 0) + 1) / (len(cbv) + 1))
                                            if len(cbv) else None),
                            "diff_ci": ([float(np.percentile(dv, 2.5)),
                                         float(np.percentile(dv, 97.5))] if len(dv) else None),
                            "diff_p_le0": (float((np.sum(dv <= 0) + 1) / (len(dv) + 1))
                                           if len(dv) else None),
                        }
                    rec = {
                        "fold": fname, "universe": u, "band": label, "N": int(N),
                        "fee_mode": fm, "H": H_map[N]["H"],
                        "H_n_obs": H_map[N]["n_obs"], "H_source": H_map[N]["source"],
                        "n_days": pt_chain["n_days"],
                        "n_candidates_mean": float(np.mean([
                            sel[(d, u, label)]["n_candidates"] for d in test_dates
                            if (d, u, label) in sel])),
                        "total_pnl_chain": pt_chain["total_pnl"],
                        "total_staked_chain": pt_chain["total_staked"],
                        "roi_chain": pt_chain["roi"],
                        "cycles_started": pt_chain["cycles_started"],
                        "cycles_closed": pt_chain["cycles_closed"],
                        "cycles_completed": pt_chain["cycles_completed"],
                        "completion_rate": pt_chain["completion_rate"],
                        "completion_rate_closed": pt_chain["completion_rate_closed"],
                        "cycle_profit_per100_median": pt_chain["cycle_profit_per100_median"],
                        "cycle_profit_per100_p90": pt_chain["cycle_profit_per100_p90"],
                        "cycle_profit_per100_p99": pt_chain["cycle_profit_per100_p99"],
                        "cycle_profit_per100_median_closed": pt_chain["cycle_profit_per100_median_closed"],
                        "cycle_profit_per100_p90_closed": pt_chain["cycle_profit_per100_p90_closed"],
                        "cycle_profit_per100_p99_closed": pt_chain["cycle_profit_per100_p99_closed"],
                        "n_combos": pt_combo["n_combos"],
                        "roi_combo": pt_combo.get("roi"),
                        "mean_combo_p_eff": pt_combo.get("mean_p_eff"),
                        "diff_roi_chain_minus_combo": (
                            None if pt_chain["roi"] is None or pt_combo.get("roi") is None
                            else float(pt_chain["roi"] - pt_combo["roi"])),
                        "chain_roi_ci95_date": out_boot["date"]["chain_ci"],
                        "chain_p_le0_date": out_boot["date"]["chain_p_le0"],
                        "chain_roi_ci95_gid": out_boot["gid"]["chain_ci"],
                        "chain_p_le0_gid": out_boot["gid"]["chain_p_le0"],
                        "chain_cum_profit_per100_boot_date": out_boot["date"]["chain_quant"],
                        "chain_cum_profit_per100_boot_gid": out_boot["gid"]["chain_quant"],
                        "combo_roi_ci95_date": out_boot["date"]["combo_ci"],
                        "combo_p_le0_date": out_boot["date"]["combo_p_le0"],
                        "combo_roi_ci95_gid": out_boot["gid"]["combo_ci"],
                        "combo_p_le0_gid": out_boot["gid"]["combo_p_le0"],
                        "diff_ci95_date": out_boot["date"]["diff_ci"],
                        "diff_p_le0_date": out_boot["date"]["diff_p_le0"],
                        "diff_ci95_gid": out_boot["gid"]["diff_ci"],
                        "diff_p_le0_gid": out_boot["gid"]["diff_p_le0"],
                        "selected_sports": sorted(set(r["sport"] for r in seq)),
                    }
                    records.append(rec)
            log("%s %s %s done cells=%d" % (fname, u, label, len(records)))
    return records


def bh_holm(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    q = np.full(n, np.nan)
    h = np.full(n, np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return q, h
    pv = p[ok]
    o = np.argsort(pv)
    r = np.minimum.accumulate((pv[o] * m / np.arange(1, m + 1))[::-1])[::-1]
    qo = np.empty(m)
    qo[o] = np.clip(r, 0, 1)
    ho = np.empty(m)
    ho[o] = np.clip(np.maximum.accumulate((m - np.arange(m)) * pv[o]), 0, 1)
    q[ok] = qo
    h[ok] = ho
    return q, h


def build_tests(records):
    tests = []
    for r in records:
        base = {k: r.get(k) for k in ["fold", "universe", "band", "N", "fee_mode"]}
        nd = r.get("n_days", 0)
        if nd:
            for cluster, pkey, cikey in [
                ("date", "chain_p_le0_date", "chain_roi_ci95_date"),
                ("gid", "chain_p_le0_gid", "chain_roi_ci95_gid"),
            ]:
                if r.get(pkey) is not None:
                    tests.append({"test_type": "chain_roi_gt0", "cluster": cluster,
                                  **base, "estimate": r.get("roi_chain"),
                                  "ci95": r.get(cikey), "p": r.get(pkey),
                                  "n": nd})
            if r.get("n_combos", 0) > 0:
                for cluster, pkey, cikey in [
                    ("date", "combo_p_le0_date", "combo_roi_ci95_date"),
                    ("gid", "combo_p_le0_gid", "combo_roi_ci95_gid"),
                ]:
                    if r.get(pkey) is not None:
                        tests.append({"test_type": "combo_roi_gt0", "cluster": cluster,
                                      **base, "estimate": r.get("roi_combo"),
                                      "ci95": r.get(cikey), "p": r.get(pkey),
                                      "n": r.get("n_combos")})
                for cluster, pkey, cikey in [
                    ("date", "diff_p_le0_date", "diff_ci95_date"),
                    ("gid", "diff_p_le0_gid", "diff_ci95_gid"),
                ]:
                    if r.get(pkey) is not None:
                        tests.append({"test_type": "chain_minus_combo_gt0",
                                      "cluster": cluster, **base,
                                      "estimate": r.get("diff_roi_chain_minus_combo"),
                                      "ci95": r.get(cikey), "p": r.get(pkey),
                                      "n": r.get("n_combos")})
    pv = [t["p"] for t in tests]
    q, h = bh_holm(pv)
    for t, qq, hh in zip(tests, q, h):
        t["q_bh"] = None if not np.isfinite(qq) else float(qq)
        t["q_holm"] = None if not np.isfinite(hh) else float(hh)
    return tests


def attach_q(records, tests):
    tmap = {}
    for t in tests:
        key = (t["fold"], t["universe"], t["band"], t["N"], t["fee_mode"],
               t["test_type"], t["cluster"])
        tmap[key] = t
    for r in records:
        key0 = (r["fold"], r["universe"], r["band"], r["N"], r["fee_mode"])
        for field, tt, cl in [
            ("q_chain_date", "chain_roi_gt0", "date"),
            ("q_chain_gid", "chain_roi_gt0", "gid"),
            ("q_combo_date", "combo_roi_gt0", "date"),
            ("q_combo_gid", "combo_roi_gt0", "gid"),
            ("q_diff_date", "chain_minus_combo_gt0", "date"),
            ("q_diff_gid", "chain_minus_combo_gt0", "gid"),
        ]:
            t = tmap.get(key0 + (tt, cl))
            r[field] = t.get("q_bh") if t else None
        r["q_diff_holm_date"] = (tmap.get(key0 + ("chain_minus_combo_gt0", "date")) or {}).get("q_holm")
        r["q_diff_holm_gid"] = (tmap.get(key0 + ("chain_minus_combo_gt0", "gid")) or {}).get("q_holm")


def gates(records):
    bykey = {}
    for r in records:
        k = (r["universe"], r["band"], r["N"], r["fee_mode"])
        bykey.setdefault(k, {})[r["fold"]] = r
    edge_cells = []
    deploy_cells = []
    for k, folds in bykey.items():
        if "F1" not in folds or "F2" not in folds:
            continue
        r1, r2 = folds["F1"], folds["F2"]
        ok_edge = True
        for r in (r1, r2):
            cond = (r.get("n_days", 0) >= MIN_GATE_DAYS
                    and r.get("roi_chain") is not None and r["roi_chain"] > 0
                    and (r.get("chain_roi_ci95_date") or [None])[0] is not None
                    and r["chain_roi_ci95_date"][0] > 0
                    and (r.get("chain_roi_ci95_gid") or [None])[0] is not None
                    and r["chain_roi_ci95_gid"][0] > 0
                    and r.get("q_chain_date") is not None and r["q_chain_date"] <= 0.05
                    and r.get("q_chain_gid") is not None and r["q_chain_gid"] <= 0.05)
            if not cond:
                ok_edge = False
        if ok_edge:
            edge_cells.append({"universe": k[0], "band": k[1], "N": k[2],
                               "fee_mode": k[3],
                               "F1_roi": r1["roi_chain"], "F2_roi": r2["roi_chain"],
                               "F1_ci_date": r1["chain_roi_ci95_date"],
                               "F2_ci_date": r2["chain_roi_ci95_date"],
                               "F1_ci_gid": r1["chain_roi_ci95_gid"],
                               "F2_ci_gid": r2["chain_roi_ci95_gid"],
                               "F1_q": [r1["q_chain_date"], r1["q_chain_gid"]],
                               "F2_q": [r2["q_chain_date"], r2["q_chain_gid"]]})
        ok_dep = True
        n_combo_ok = True
        for r in (r1, r2):
            if (r.get("n_days", 0) < MIN_GATE_DAYS or
                    r.get("n_combos", 0) < MIN_GATE_COMBOS):
                n_combo_ok = False
            cond = (r.get("diff_roi_chain_minus_combo") is not None
                    and r["diff_roi_chain_minus_combo"] > 0
                    and (r.get("diff_ci95_date") or [None])[0] is not None
                    and r["diff_ci95_date"][0] > 0
                    and (r.get("diff_ci95_gid") or [None])[0] is not None
                    and r["diff_ci95_gid"][0] > 0
                    and r.get("q_diff_date") is not None and r["q_diff_date"] <= 0.05
                    and r.get("q_diff_gid") is not None and r["q_diff_gid"] <= 0.05)
            if not cond:
                ok_dep = False
        if not n_combo_ok:
            ok_dep = False
        if ok_dep:
            deploy_cells.append({"universe": k[0], "band": k[1], "N": k[2],
                                 "fee_mode": k[3],
                                 "F1_diff": r1["diff_roi_chain_minus_combo"],
                                 "F2_diff": r2["diff_roi_chain_minus_combo"],
                                 "F1_diff_ci_date": r1["diff_ci95_date"],
                                 "F2_diff_ci_date": r2["diff_ci95_date"],
                                 "F1_diff_ci_gid": r1["diff_ci95_gid"],
                                 "F2_diff_ci_gid": r2["diff_ci95_gid"],
                                 "F1_q": [r1["q_diff_date"], r1["q_diff_gid"]],
                                 "F2_q": [r2["q_diff_date"], r2["q_diff_gid"]]})
    return edge_cells, deploy_cells


def run_harness_check(best_rec, hist, fwd, fold_meta):
    """Run frozen_evaluator and blind_recompute on a temporary headline preds CSV, then delete it."""
    os.makedirs(WORK, exist_ok=True)
    preds = os.path.join(WORK, "fbq318_headline_preds.csv")
    eval_out = os.path.join(WORK, "fbq318_frozen_eval_headline.json")
    blind_out = os.path.join(WORK, "fbq318_blind_recompute_headline.json")
    claims = os.path.join(WORK, "fbq318_headline_claims.json")
    res = {"status": "skipped"}
    if best_rec is None:
        return res
    headline_cell_meta = {"fold": best_rec["fold"], "universe": best_rec["universe"],
                          "band": best_rec["band"], "N": best_rec["N"],
                          "roi_chain": best_rec.get("roi_chain"),
                          "roi_chain_ci95_date": best_rec.get("chain_roi_ci95_date"),
                          "roi_chain_ci95_gid": best_rec.get("chain_roi_ci95_gid"),
                          "n_days": best_rec.get("n_days")}
    fname = best_rec["fold"]
    u = best_rec["universe"]
    label = best_rec["band"]
    # build selected rows for that fold from its panel with p_cal attached
    panel = fwd if fname == "F3" else hist
    test = panel[panel["season"] == dict((f["name"], f["test"]) for f in FOLDS)[fname]]
    rows = []
    for d in sorted(test["date"].unique()):
        sub = test[test["date"] == d]
        m = universe_mask(sub, u) & (sub["band"] == label).to_numpy()
        if m.any():
            z = sub[m].sort_values(["p_cal", "ask"], ascending=[False, True]).iloc[0]
            rows.append({"date": z["date"], "gid": str(z["gid"]),
                         "sport": z["sport"], "market": z["market"],
                         "side": z["side"], "ask": float(z["ask"]),
                         "fair": float(z["fair"]), "p_model": float(z["p_cal"]),
                         "hit": int(z["hit"]),
                         "split": "test", "fold": fname})
    if len(rows) < 2:
        return {"status": "too_few_rows"}
    dfp = pd.DataFrame(rows)
    dfp.to_csv(preds, index=False)
    try:
        cp = subprocess.run([sys.executable, FROZEN, "eval", "--preds", preds,
                             "--study-id", STUDY, "--variant-id",
                             "headline_selected_legs_%s_%s_%s" % (fname, u, label),
                             "--status", "discard", "--liquidity", "taker",
                             "--out", eval_out, "--no-log"],
                            capture_output=True, text=True)
        frozen_ok = cp.returncode == 0 and os.path.exists(eval_out)
        metrics = {}
        if frozen_ok:
            with open(eval_out) as fh:
                obj = json.load(fh)
            metrics = obj.get("metrics", {})
            with open(claims, "w") as fh:
                json.dump({"n": metrics.get("n"),
                           "hit_rate": metrics.get("hit_rate"),
                           "roi_post_fee": metrics.get("roi_post_fee")}, fh, indent=2)
            cb = subprocess.run([sys.executable, BLIND, "--preds", preds,
                                 "--claimed", claims, "--json"],
                                capture_output=True, text=True)
            blind_ok = False
            blind_obj = None
            try:
                blind_obj = json.loads(cb.stdout)
                blind_ok = cb.returncode == 0 and blind_obj.get("result") == "PROMOTE_OK"
            except Exception:
                blind_obj = {"raw": cb.stdout[:1000], "stderr": cb.stderr[:1000]}
            with open(blind_out, "w") as fh:
                json.dump(clean({"returncode": cb.returncode, "result": blind_obj}), fh,
                          indent=1, allow_nan=False)
            res = {"status": "ok", "preds_deleted": True,
                   "frozen_eval": {"returncode": cp.returncode,
                                   "n": metrics.get("n"),
                                   "hit_rate": metrics.get("hit_rate"),
                                   "roi_post_fee": metrics.get("roi_post_fee"),
                                   "brier": metrics.get("brier"),
                                   "brier_market": metrics.get("brier_market")},
                   "blind_recompute": {"returncode": cb.returncode,
                                       "result": (blind_obj or {}).get("result")
                                       if isinstance(blind_obj, dict) else None},
                   "headline_cell": headline_cell_meta}
        else:
            res = {"status": "frozen_failed", "returncode": cp.returncode,
                   "stderr": cp.stderr[:1000]}
    finally:
        for p in [preds]:
            if os.path.exists(p):
                os.remove(p)
    return res


def write_markdown(payload):
    L = []
    L.append("# FBQ-318 — Daily $1 High-Certainty Single-Leg Rollover Chains vs Multi-Leg Chalk Combos")
    L.append("")
    L.append("Generated: %s. **Verdict: %s**." % (payload["generated_at"], payload["verdict"]))
    L.append("")
    L.append("## 1. Mechanism and design")
    L.append("")
    L.append("Compares daily $1 single-leg rollover chains (0% RFQ haircut, exact Kalshi taker/maker "
             "fees) with same-day equivalent-multiple K=N multi-leg Kalshi combos at observed RFQ "
             "haircut H. Top-1 highest-calibrated leg per day is selected within each probability "
             "band on fair probability; calibration uses an expanding prior-date Beta-smoothed "
             "cell hit rate (strictly t < d, prior K=25; F3 uses a frozen historical snapshot, "
             "zero refit). Universes: all sports, NHL points NO, NBA props, NFL props. "
             "Bands: 0.70-0.75, 0.75-0.80, 0.80-0.85, 0.85-0.90, 0.90-0.95. "
             "Reset horizons N in {2,3,4,5,7,10}. Chain redeploys exact integer dollars "
             "floor(B_chain) per step; cash-out after N consecutive wins and restart after a loss "
             "or completion with $1. Combos deploy $1 on each same-day date with at least N "
             "distinct-gid band legs.")
    L.append("")
    L.append("## 2. Inputs, folds and hygiene")
    L.append("")
    meta = payload["fold_meta"]
    L.append("| Fold | Train seasons | Test season | n_train | n_test | Test dates | "
             "gid overlap | train max date | test min date |")
    L.append("|---|---|---|---:|---:|---:|---:|---|---|")
    for fn in ["F1", "F2", "F3"]:
        m = meta[fn]
        L.append("| %s | %s | %s | %d | %d | %d | %d | %s | %s |" % (
            fn, ",".join(m["train_seasons"]), m["test_season"], m["n_train"],
            m["n_test"], m["n_test_dates"], m["gid_overlap"], m["train_max_date"],
            m["test_min_date"]))
    L.append("")
    L.append("- Nov 28-29 excluded everywhere; F1/F2 zero gid overlap asserted; strict chronological "
             "order asserted. Historical asks are proxy/book asks; F3 uses real Kalshi asks "
             "(Dec 2026, forward panel has NBA/NHL/NCAAB; NFL absent).")
    L.append("- Observed RFQ haircut H = product(leg asks) / combo fill price (H < 1 is a haircut). "
             "Read from `data/real_kalshi_combos.jsonl` (read-only) and the derived `rfq_fills.csv`:")
    L.append("")
    L.append("| N | H median | n obs | source |")
    L.append("|---:|---:|---:|---|")
    for N in NS:
        h = payload["haircut_map"][str(N)]
        L.append("| %d | %.4f | %d | %s |" % (N, h["H"], h["n_obs"], h["source"]))
    L.append("")
    L.append("## 3. Headline F1/F2 chain cells (taker primary, sorted by min-fold ROI)")
    L.append("")
    recs = payload["records"]
    f12 = [r for r in recs if r["fold"] in ("F1", "F2") and r["fee_mode"] == "taker"
           and r.get("n_days", 0) > 0]
    keys = {}
    for r in f12:
        k = (r["universe"], r["band"], r["N"])
        keys.setdefault(k, {})[r["fold"]] = r
    rows = []
    for k, ff in keys.items():
        if "F1" in ff and "F2" in ff:
            if (ff["F1"].get("n_days", 0) < MIN_GATE_DAYS or
                    ff["F2"].get("n_days", 0) < MIN_GATE_DAYS):
                continue
            rows.append((min(ff["F1"]["roi_chain"] or -9, ff["F2"]["roi_chain"] or -9), k, ff))
    rows.sort(key=lambda x: -x[0])
    L.append("Adequate-sample cells only (n_days >= %d in both folds); all cells are in JSON." % MIN_GATE_DAYS)
    L.append("| Universe | Band | N | F1 n | F2 n | F1 ROI | F1 date CI | F1 gid CI | F2 ROI | "
             "F2 date CI | F2 gid CI | F1 compl | F2 compl | F1 q_date | F2 q_date |")
    L.append("|---|---|---:|---:|---:|---:|---|---|---:|---|---|---:|---:|---:|---:|")
    for _, k, ff in rows[:30]:
        r1, r2 = ff["F1"], ff["F2"]
        L.append("| %s | %s | %d | %d | %d | %.2f%% | %s | %s | %.2f%% | %s | %s | %.3f | %.3f | %s | %s |" % (
            k[0], k[1], k[2], r1.get("n_days", 0), r2.get("n_days", 0),
            100 * (r1["roi_chain"] or 0),
            _ci(r1.get("chain_roi_ci95_date")), _ci(r1.get("chain_roi_ci95_gid")),
            100 * (r2["roi_chain"] or 0),
            _ci(r2.get("chain_roi_ci95_date")), _ci(r2.get("chain_roi_ci95_gid")),
            r1.get("completion_rate") or 0, r2.get("completion_rate") or 0,
            _p(r1.get("q_chain_date")), _p(r2.get("q_chain_date"))))
    L.append("")
    L.append("### Chain vs equivalent-multiple combo benchmark (same cells)")
    L.append("")
    L.append("Cells with n_days >= %d and n_combos >= %d; all cells in JSON." % (
        MIN_GATE_DAYS, MIN_GATE_COMBOS))
    L.append("| Universe | Band | N | Fold | Chain ROI | Combo ROI | Chain-Combo | diff date CI | "
             "diff gid CI | q_diff_date | n_combos |")
    L.append("|---|---|---:|---|---:|---:|---:|---|---|---:|---:|")
    combo_rows = [r for r in recs if r["fee_mode"] == "taker" and r["fold"] != "F3"
                  and r.get("n_days", 0) >= MIN_GATE_DAYS
                  and r.get("n_combos", 0) >= MIN_GATE_COMBOS]
    combo_rows.sort(key=lambda x: -(x.get("diff_roi_chain_minus_combo") or -9))
    for r in combo_rows[:25]:
        L.append("| %s | %s | %d | %s | %.2f%% | %.2f%% | %.2f%% | %s | %s | %s | %d |" % (
            r["universe"], r["band"], r["N"], r["fold"],
            100 * (r.get("roi_chain") or 0), 100 * (r.get("roi_combo") or 0),
            100 * (r.get("diff_roi_chain_minus_combo") or 0),
            _ci(r.get("diff_ci95_date")), _ci(r.get("diff_ci95_gid")),
            _p(r.get("q_diff_date")), r.get("n_combos", 0)))
    L.append("")
    L.append("### Cycle profit per $100 deployed (selected cells, taker)")
    L.append("")
    L.append("| Universe | Band | N | Fold | n_days | ROI% | median $/100 | p90 $/100 | p99 $/100 | "
             "bootstrap cum $/100 median/p90/p99 | completion |")
    L.append("|---|---|---:|---|---:|---:|---:|---:|---:|---|---:|")
    for _, k, ff in rows[:15]:
        for fn in ["F1", "F2"]:
            r = ff[fn]
            q = r.get("chain_cum_profit_per100_boot_date") or {}
            L.append("| %s | %s | %d | %s | %d | %.2f%% | %s | %s | %s | %s / %s / %s | %.3f |" % (
                k[0], k[1], k[2], fn, r["n_days"], 100 * (r.get("roi_chain") or 0),
                _n(r.get("cycle_profit_per100_median")), _n(r.get("cycle_profit_per100_p90")),
                _n(r.get("cycle_profit_per100_p99")),
                _n(q.get("median")), _n(q.get("p90")), _n(q.get("p99")),
                r.get("completion_rate") or 0))
    L.append("")
    L.append("## 4. F3 Dec-2026 zero-refit real-ask sanity check")
    L.append("")
    f3recs = [r for r in recs if r["fold"] == "F3" and r["fee_mode"] == "taker"]
    f3ok = [r for r in f3recs if r.get("n_days", 0) > 0]
    f3ok.sort(key=lambda r: -(r.get("roi_chain") or -9))
    L.append("F3 has %d taker cells with selected legs. Top 15 by f3 ROI:" % len(f3ok))
    L.append("")
    L.append("| Universe | Band | N | n_days | Chain ROI | date CI | gid CI | Combo ROI | n_combos |")
    L.append("|---|---|---:|---:|---:|---|---|---:|---:|")
    for r in f3ok[:15]:
        L.append("| %s | %s | %d | %d | %.2f%% | %s | %s | %s | %d |" % (
            r["universe"], r["band"], r["N"], r["n_days"],
            100 * (r.get("roi_chain") or 0), _ci(r.get("chain_roi_ci95_date")),
            _ci(r.get("chain_roi_ci95_gid")),
            "NA" if r.get("roi_combo") is None else "%.2f%%" % (100 * r["roi_combo"]),
            r.get("n_combos", 0)))
    L.append("")
    L.append("## 5. Multiplicity and gates")
    L.append("")
    mu = payload["multiplicity"]
    L.append("- Full-family tests: %d; BH q<=0.05: %d; Holm q<=0.05: %d; min p=%s; min BH q=%s." % (
        mu["n_tests"], mu["n_bh_le_005"], mu["n_holm_le_005"],
        _p(mu["min_p"]), _p(mu["min_bh_q"])))
    g = payload["gates"]
    L.append("- **EDGE**: %s (%d cells); **DEPLOYABLE FIX**: %s (%d cells); verdict **%s**." % (
        g["EDGE"], len(g["edge_cells"]), g["DEPLOYABLE_FIX"],
        len(g["deployable_fix_cells"]), payload["verdict"]))
    L.append("- Minimum sample gates: n_days >= 50 for chain cells and n_combos >= 30 for combo "
             "benchmark cells in both folds. EDGE requires positive post-fee ROI in both F1 and F2 "
             "with both date- and gid-clustered 95% CI > 0 and full-family BH q <= 0.05. "
             "DEPLOYABLE FIX requires chain-minus-combo improvement > 0 in both folds with both "
             "cluster CIs > 0 and full-family BH q <= 0.05.")
    if g["edge_cells"]:
        L.append("- EDGE cell keys: " + ", ".join(
            "%s|%s|N%d|%s" % (c["universe"], c["band"], c["N"], c["fee_mode"])
            for c in g["edge_cells"][:20]))
    if g["deployable_fix_cells"]:
        L.append("- DEPLOYABLE FIX cell keys: " + ", ".join(
            "%s|%s|N%d|%s" % (c["universe"], c["band"], c["N"], c["fee_mode"])
            for c in g["deployable_fix_cells"][:20]))
    L.append("")
    L.append("## 6. Verification harness")
    L.append("")
    hv = payload.get("harness_check", {})
    L.append("- Frozen evaluator / blind recompute headline check: `%s`." % json.dumps(clean(hv)))
    L.append("")
    L.append("## 7. Limitations and hygiene")
    L.append("")
    L.append("- Historical asks are book/translated proxy asks, not executable Kalshi singles asks; "
             "F3 is real-ask but short (Dec 1-16 2026) and has no NFL rows.")
    L.append("- Observed RFQ haircut H is sparse for small K (K<=10 n is 1-3 per matched bin); "
             "H values and sources are reported explicitly.")
    L.append("- Chain selection is deterministic per date/band; calibration uses prior dates only, "
             "so test-period online updates are allowed within the rolling rule.")
    L.append("- No SQLite database opened; no bets, trading APIs, secrets, live processes, raw "
             "prediction dumps retained, or git commit/push.")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(L) + "\n")


def _ci(v):
    if not v or v[0] is None:
        return "NA"
    return "[%+.2f%%, %+.2f%%]" % (100 * v[0], 100 * v[1])


def _p(v):
    return "NA" if v is None else "%.4g" % v


def _n(v):
    return "NA" if v is None else "%+.2f" % v


def append_master(payload):
    g = payload["gates"]
    mu = payload["multiplicity"]
    recs = payload["records"]
    f12 = [r for r in recs if r["fold"] in ("F1", "F2") and r["fee_mode"] == "taker"
           and r.get("n_days", 0) > 0]
    adeq = [r for r in f12 if r.get("n_days", 0) >= MIN_GATE_DAYS]
    best = max(adeq, key=lambda r: (r.get("roi_chain") or -9), default=None)
    lines = []
    lines.append("## FBQ-318 verified summary (%s)" % payload["generated_at"][:10])
    lines.append("1. **Verdict:** **%s** (EDGE=%s, DEPLOYABLE_FIX=%s); daily $1 top-1 calibrated single-leg rollovers "
                 "over bands 0.70-0.95, N={2,3,4,5,7,10}, vs same-day equivalent K=N Kalshi combos at observed RFQ haircut H; "
                 "exact taker/maker fees, prior-date rolling calibration, Nov 28-29 excluded, zero gid overlap." % (
                     payload["verdict"], g["EDGE"], g["DEPLOYABLE_FIX"]))
    hc = (payload.get("harness_check") or {}).get("headline_cell") or {}
    if hc:
        lines.append("2. **Headline F1/F2 taker chain cell (adequate n):** %s|%s|N%d %s ROI=%s (date CI %s, gid CI %s, n_days=%s); paired fold and all cells in JSON/MD, no cell claimed as EDGE unless gates pass." % (
            hc.get("universe"), hc.get("band"), hc.get("N", 0), hc.get("fold"),
            _pct(hc.get("roi_chain")), _ci(hc.get("roi_chain_ci95_date")),
            _ci(hc.get("roi_chain_ci95_gid")), hc.get("n_days")))
    else:
        lines.append("2. **Headline F1/F2 taker chain cell:** none with selected legs.")
    lines.append("3. **RFQ haircut H:** K=2..10 observed medians used per N (sources/n in JSON); sparse small-K fills. "
                 "Historical asks are proxies; F3 Dec-2026 real-ask zero-refit sanity has %d taker cells with selected legs." % (
                     sum(1 for r in recs if r["fold"] == "F3" and r["fee_mode"] == "taker"
                         and r.get("n_days", 0) > 0)))
    lines.append("4. **Multiplicity / gates:** B=1000 date- and gid-clustered bootstrap; full-family BH+Holm over %d tests, "
                 "BH q<=0.05=%d, Holm q<=0.05=%d, min p=%s, min BH q=%s; EDGE cells=%d, DEPLOYABLE FIX cells=%d." % (
                     mu["n_tests"], mu["n_bh_le_005"], mu["n_holm_le_005"],
                     _p(mu["min_p"]), _p(mu["min_bh_q"]),
                     len(g["edge_cells"]), len(g["deployable_fix_cells"])))
    lines.append("5. **Artifacts:** `%s.py`, `.json`, `.md`, `fbq318_work/` compact harness eval JSONs; "
                 "read-only parquet/jsonl, no SQLite opened, no bets/APIs/secrets, no raw prediction dumps retained, no git push." % PREFIX)
    with open(MASTER, "a") as fh:
        fh.write("\n" + "\n".join(lines) + "\n")


def _pct(x):
    return "NA" if x is None else "%.2f%%" % (100 * x)


def main():
    log("loading historical panel")
    hist = load_panel(LEGS, "hist")
    log("hist band rows=%d dates=%d" % (len(hist), hist["date"].nunique()))
    log("loading forward Dec-2026")
    fwd = load_panel(FWD, "fwd")
    log("fwd Dec rows=%d dates=%d" % (len(fwd), fwd["date"].nunique()))
    # gid overlap and chronology checks on full season slices (pre-band filter)
    all_hist = pd.read_parquet(LEGS, columns=["season", "date", "gid"])
    all_hist["date"] = all_hist["date"].astype(str).str[:10]
    all_hist["gid"] = all_hist["gid"].astype(str)
    fold_meta = {}
    for fold in FOLDS:
        if fold["panel"] == "hist":
            tr = all_hist[all_hist["season"].isin(fold["train"])]
            te = all_hist[all_hist["season"] == fold["test"]]
            overlap = len(set(tr["gid"]) & set(te["gid"]))
            assert overlap == 0, "%s gid overlap=%d" % (fold["name"], overlap)
            assert tr["date"].max() < te["date"].min(), "%s chronology failed" % fold["name"]
            n_train, n_test = len(tr), len(te)
            tmin, tmax = te["date"].min(), te["date"].max()
            dmin = te["date"].min()
            dmax = te["date"].max()
            test_dates = int(te["date"].nunique())
        else:
            tr = all_hist[all_hist["season"].isin(fold["train"])]
            te = fwd
            overlap = 0
            assert tr["date"].max() < fwd["date"].min(), "F3 chronology failed"
            n_train, n_test = len(tr), len(fwd)
            tmin, tmax = fwd["date"].min(), fwd["date"].max()
            dmin, dmax = tmin, tmax
            test_dates = int(fwd["date"].nunique())
        fold_meta[fold["name"]] = {
            "train_seasons": fold["train"], "test_season": fold["test"],
            "n_train": int(n_train), "n_test": int(n_test),
            "gid_overlap": int(overlap),
            "train_max_date": str(tr["date"].max()),
            "test_min_date": str(fwd["date"].min() if fold["panel"] == "fwd" else
                                 all_hist[all_hist["season"] == fold["test"]]["date"].min()),
            "test_max_date": str(tmax), "n_test_dates": test_dates,
            "zero_gid_overlap": bool(overlap == 0),
        }
    # attach rolling prior-date calibration
    hist, fwd, cal_meta = attach_pcal(hist, fwd)
    log("calibration done", cal_meta)
    # selection maps
    log("building selections on historical test dates")
    # Build only for dates used by F1/F2 plus all hist dates? Build for all hist dates is simple
    sel_hist = build_selection(hist[hist["season"].isin(["2024-25", "2025-26"])].copy())
    log("building selections on forward Dec dates")
    sel_fwd = build_selection(fwd)
    H_map = haircut_table()
    log("haircut map", {k: (round(v["H"], 4), v["n_obs"], v["source"]) for k, v in H_map.items()})
    # per fold evaluate
    records = []
    for fold in FOLDS:
        if fold["panel"] == "hist":
            panel = hist
            sel = sel_hist
        else:
            panel = fwd
            sel = sel_fwd
        recs = evaluate_fold(fold, panel, sel, H_map)
        records.extend(recs)
    tests = build_tests(records)
    attach_q(records, tests)
    log("tests=%d records=%d" % (len(tests), len(records)))
    edge_cells, deploy_cells = gates(records)
    verdict = "EDGE" if edge_cells else ("DEPLOYABLE FIX" if deploy_cells else "NO EDGE")
    mu = {
        "n_tests": int(len(tests)),
        "n_bh_le_005": int(sum(1 for t in tests if t.get("q_bh") is not None and t["q_bh"] <= 0.05)),
        "n_holm_le_005": int(sum(1 for t in tests if t.get("q_holm") is not None and t["q_holm"] <= 0.05)),
        "min_p": float(min(t["p"] for t in tests if t.get("p") is not None)) if tests else None,
        "min_bh_q": float(min(t["q_bh"] for t in tests if t.get("q_bh") is not None)) if tests else None,
        "min_holm_q": float(min(t["q_holm"] for t in tests if t.get("q_holm") is not None)) if tests else None,
        "by_test_type": {},
    }
    for t in tests:
        k = t["test_type"]
        d = mu["by_test_type"].setdefault(k, {"n": 0, "bh_le_005": 0})
        d["n"] += 1
        if t.get("q_bh") is not None and t["q_bh"] <= 0.05:
            d["bh_le_005"] += 1
    # choose headline cell for harness: best worst-fold taker F1/F2 cell
    f12 = [r for r in records if r["fold"] in ("F1", "F2") and r["fee_mode"] == "taker"
           and r.get("n_days", 0) > 0]
    byk = {}
    for r in f12:
        byk.setdefault((r["universe"], r["band"], r["N"]), {})[r["fold"]] = r
    best_rec = None
    best_score = -1e9
    for k, ff in byk.items():
        if "F1" in ff and "F2" in ff:
            if (ff["F1"].get("n_days", 0) < MIN_GATE_DAYS or
                    ff["F2"].get("n_days", 0) < MIN_GATE_DAYS):
                continue
            sc = min(ff["F1"].get("roi_chain") or -9, ff["F2"].get("roi_chain") or -9)
            if sc > best_score:
                best_score = sc
                best_rec = ff["F2"]
    if best_rec is None:
        good = [r for r in f12 if r.get("n_days", 0) >= MIN_GATE_DAYS]
        if good:
            best_rec = max(good, key=lambda r: r.get("roi_chain") or -9)
    harness = run_harness_check(best_rec, hist, fwd, fold_meta)
    log("harness check", harness)
    # slim records: remove huge cycles field not needed in records (cycles used only for stats)
    payload = {
        "study": STUDY,
        "generated_at": dt.datetime.now().isoformat(timespec="seconds"),
        "verdict": verdict,
        "gates": {
            "EDGE": bool(edge_cells), "DEPLOYABLE_FIX": bool(deploy_cells),
            "edge_cells": edge_cells, "deployable_fix_cells": deploy_cells,
            "min_gate_days": MIN_GATE_DAYS, "min_gate_combos": MIN_GATE_COMBOS,
            "EDGE_rule": "n_days>=50 in both folds, positive post-fee ROI in F1 & F2 with date- and gid-clustered 95% CI > 0 and full-family BH q <= 0.05",
            "DEPLOYABLE_FIX_rule": "n_days>=50 and n_combos>=30 in both folds, chain-minus-combo > 0 in F1 & F2 with date- and gid-clustered 95% CI > 0 and full-family BH q <= 0.05",
        },
        "protocol": {
            "seed": SEED, "bootstrap_B": B_BOOT,
            "bands": BAND_LABELS, "universes": UNIVERSES, "N_list": NS,
            "fee_rates": FEE_MODES,
            "fee_formula": "ceil(rate*C*P*(1-P)*100)/100, C contracts solved for exact integer-dollar floor(B_chain) deployment",
            "calibration": "prior-date expanding Beta-smoothed cell hit rate toward fair (K=25), strictly t<t; F3 frozen historical snapshot",
            "band_variable": "fair market probability",
            "excluded_mmdd": sorted(BAD_MD),
            "nov_28_29_excluded": True,
            "historical_price_note": "historical fs_parlay asks are proxy/book asks; F3 uses real Kalshi asks",
            "rfq_haircut_definition": "H = product(leg asks)/combo fill price; combo effective price = product(asks)/H",
            "chain_mechanics": "start $1; each step deploy floor(B_chain) integer dollars including exact fee, fractional contracts; cash-out/reset at N consecutive wins; loss resets to $1; exact remainder retained in cycle profit",
            "combo_mechanics": "same-day top-N distinct-gid band legs, $1 deployed per eligible date, effective price prod(ask)/H, exact fee",
        },
        "fold_meta": fold_meta,
        "calibration_meta": cal_meta,
        "haircut_map": {str(k): v for k, v in H_map.items()},
        "multiplicity": mu,
        "harness_check": harness,
        "records": records,
        "tests": tests,
    }
    write_json(payload, OUT_JSON)
    log("wrote JSON", OUT_JSON)
    write_markdown(payload)
    log("wrote MD", OUT_MD)
    if "## FBQ-318" not in open(MASTER).read()[-200000:]:
        append_master(payload)
    log("DONE verdict=%s" % verdict)


if __name__ == "__main__":
    main()
