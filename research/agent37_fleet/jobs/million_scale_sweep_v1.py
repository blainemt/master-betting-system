#!/usr/bin/env python3
"""Million-scale vectorized combinatorial hypothesis sweep for Agent37 Tier 2.

Research only. No live APIs, no SQLite, no live-code edits.

Modes
-----
singles: per-sport leg grid (18 markets x 4 periods x 2 sides x 6 price bands x
         4 blowout x 4 pace x 4 rest x 3 favdog x 3 velocity = 497,664 cells
         per sport; 2,985,984 cells over 6 sports). On each Agent37 shard we
         evaluate one sport slice and write compact p-values, nonempty cluster
         stats (sport x market x period x side x price x blowout x pace), and
         candidate cell stats. Exact Kalshi taker fee:
             fee(p) = ceil(0.07 * p * (1-p) * 100 - 1e-12) / 100
         Walk-forward splits: train <= 2024-06-30, val 2024-07-01..2025-06-30,
         oos 2025-07-01..2026-12-26. f3_dec is the Dec-2026 real-Kalshi subset.

sets: 2-leg and 3-leg real-vig portfolios/parlays from gh030 sets_hist +
      sets_f3 (3 pairs + 3-leg, parlay + basket architectures) on a structural
      grid (10 families x 7 sports x 2 leg counts x 2 architectures x 8 side
      patterns x 7 correlation regimes x 3 price bands = 47,040 cells).

Outputs are written to AGENT37_OUTPUT_DIR (or --out-dir).
"""
import argparse
import json
import math
import os
import time
from pathlib import Path

import numpy as np
import pandas as pd

SPORTS = ["NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"]
MARKETS = [
    "player_points", "player_rebounds", "player_assists", "player_threes",
    "player_sog", "player_rec_yds", "player_rush_yds", "player_receptions",
    "player_pass_yds", "game_spread_main", "game_spread_alt_key_hook",
    "game_spread_alt_other", "game_total_main", "game_total_extreme_tail",
    "game_total_alt_other", "game_moneyline", "team_total", "prot_star_floor",
]
PERIODS = ["full", "1Q", "1H", "1P"]
SPLITS = ["train", "val", "oos", "f3_dec"]
SETS_FAMILIES = [
    "nba_same_player_multi", "ncaab_same_game_markets", "nba_same_game_diff_players",
    "nfl_same_game_diff_players", "ncaab_cross_game", "mixed_sport",
    "nhl_same_game_diff_players", "nba_cross_game", "nfl_cross_game", "nested_lines",
]
SETS_SPORTS = ["NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB", "MIXED"]
SETS_CORRS = ["mixed_direction", "all_yes", "all_no", "ml_sp_aligned", "ml_sp_opposed",
              "indep", "nested_same_direction"]
SETS_PRICE = ["P_low", "P_mid", "P_high"]
SETS_PATTERNS = ["YYY", "NYY", "YNY", "NNY", "YYN", "NYN", "YNN", "NNN"]

M_N, P_N, SIDE_N, PB_N, BL_N, PACE_N, REST_N, FD_N, VEL_N = 18, 4,2,6,4,4,4,3,3
SINGLE_SLICE = M_N * P_N * SIDE_N * PB_N * BL_N * PACE_N * REST_N * FD_N * VEL_N
CLUSTER_SLICE = M_N * P_N * SIDE_N * PB_N * BL_N * PACE_N
SETS_SLICE = len(SETS_FAMILIES) * len(SETS_SPORTS) * 2 * 2 * 8 * len(SETS_CORRS) * 3
DEFAULT_TOTAL_COMBOS = 3115968


def fee_ceil(ask):
    ask = np.asarray(ask, dtype=np.float64)
    return np.ceil(0.07 * ask * (1.0 - ask) * 100.0 - 1e-12) / 100.0


def erfc_vec(x):
    """Vectorized erfc, A&S 7.1.26 (max abs error ~1.5e-7)."""
    x = np.asarray(x, dtype=np.float64)
    z = np.abs(x)
    t = 1.0 / (1.0 + 0.3275911 * z)
    poly = t * (0.254829592 + t * (-0.284496736 + t * (1.421413741 + t * (-1.453152027 + t * 1.061405429))))
    res = poly * np.exp(-z * z)
    return np.where(x >= 0, res, 2.0 - res)


def norm_sf(x):
    """P(Z > x)."""
    return 0.5 * erfc_vec(np.asarray(x, dtype=np.float64) / math.sqrt(2.0))


def rosen_erfc(x):
    # kept for readability; erfc_vec above handles vector inputs
    return erfc_vec(x)


def aggregate(idx, mask, cost, net, ret, ret2, ret3, ret4, pair, nd_total, grid_size,
              y=None, var_null=None):
    m = mask
    n = np.bincount(idx[m], minlength=grid_size).astype(np.int64)
    c = np.bincount(idx[m], weights=cost[m], minlength=grid_size)
    nt = np.bincount(idx[m], weights=net[m], minlength=grid_size)
    r1 = np.bincount(idx[m], weights=ret[m], minlength=grid_size)
    r2 = np.bincount(idx[m], weights=ret2[m], minlength=grid_size)
    r3 = np.bincount(idx[m], weights=ret3[m], minlength=grid_size)
    r4 = np.bincount(idx[m], weights=ret4[m], minlength=grid_size)
    wins = np.bincount(idx[m], weights=y[m].astype(np.float64), minlength=grid_size) if y is not None else np.zeros(grid_size)
    u = np.unique(pair[m])
    if len(u):
        cellu = u // nd_total
        nd = np.bincount(cellu, minlength=grid_size).astype(np.int32)
    else:
        nd = np.zeros(grid_size, dtype=np.int32)
    p = np.ones(grid_size, dtype=np.float64)
    if var_null is None:
        # under break-even null E[y_i] = cost_i for binary contracts
        var_null = cost * (1.0 - cost)
    vn = np.bincount(idx[m], weights=var_null[m], minlength=grid_size)
    ok = (n > 0) & (vn > 1e-15)
    if ok.any():
        z = nt[ok] / np.sqrt(vn[ok])
        p[ok] = erfc_vec(np.abs(z) / math.sqrt(2.0))
    roi = np.zeros(grid_size, dtype=np.float64)
    good_c = c > 0
    roi[good_c] = nt[good_c] / c[good_c]
    return {"n": n, "wins": wins, "cost": c, "net": nt, "r1": r1, "r2": r2,
            "r3": r3, "r4": r4, "ndates": nd, "p": p, "roi": roi}


def decode_single_idx(idx, sport_idx):
    """Return axis codes for local single slice index."""
    vel = idx % VEL_N
    q = idx // VEL_N
    fd = q % FD_N; q //= FD_N
    rest = q % REST_N; q //= REST_N
    pace = q % PACE_N; q //= PACE_N
    bl = q % BL_N; q //= BL_N
    pb = q % PB_N; q //= PB_N
    side = q % SIDE_N; q //= SIDE_N
    period = q % P_N; q //= P_N
    market = q % M_N
    return {"sport": SPORTS[sport_idx], "market": MARKETS[market], "period": PERIODS[period],
            "side": side, "price_band": int(pb), "blowout": int(bl), "pace": int(pace),
            "rest": int(rest), "favdog": int(fd), "velocity": int(vel)}


def decode_cluster_idx(idx, sport_idx):
    pace = idx % PACE_N; q = idx // PACE_N
    bl = q % BL_N; q //= BL_N
    pb = q % PB_N; q //= PB_N
    side = q % SIDE_N; q //= SIDE_N
    period = q % P_N; q //= P_N
    market = q % M_N
    return {"sport": SPORTS[sport_idx], "market": MARKETS[market], "period": PERIODS[period],
            "side": side, "price_band": int(pb), "blowout": int(bl), "pace": int(pace)}


def decode_sets_idx(idx):
    price = idx % 3; q = idx // 3
    corr = q % len(SETS_CORRS); q //= len(SETS_CORRS)
    pat = q % 8; q //= 8
    arch = q % 2; q //= 2
    lc = q % 2; q //= 2
    sport = q % len(SETS_SPORTS); q //= len(SETS_SPORTS)
    family = q % len(SETS_FAMILIES)
    return {"family": SETS_FAMILIES[family], "sport": SETS_SPORTS[sport],
            "leg_count": 2 if lc == 0 else 3, "architecture": "parlay" if arch == 0 else "basket",
            "side_pattern": SETS_PATTERNS[pat], "corr_regime": SETS_CORRS[corr],
            "price_band": SETS_PRICE[price]}


def trial_sr_moments(st):
    n = st["n"]; r1 = st["r1"]; r2 = st["r2"]
    ok = n >= 10
    sr = np.zeros_like(r1, dtype=np.float64)
    if ok.any():
        nn = n[ok].astype(float)
        mean = r1[ok] / nn
        var = (r2[ok] - nn * mean * mean) / (nn - 1.0)
        good = var > 1e-18
        tmp = np.zeros(len(nn))
        tmp[good] = mean[good] / np.sqrt(var[good])
        sr[ok] = tmp
    good = ok & np.isfinite(sr)
    return {"count": int(good.sum()), "sum_sr": float(sr[good].sum()),
            "sum_sr2": float((sr[good] ** 2).sum())}


def find_input(input_file, input_dir):
    cand = Path(input_file)
    if not cand.is_absolute():
        if input_dir and (Path(input_dir) / cand).exists():
            cand = Path(input_dir) / cand
        elif Path.cwd() / cand:
            cand = Path.cwd() / cand
    if not cand.exists():
        # fallback: look for matching file in AGENT37_INPUT_DIR
        if input_dir:
            for p in Path(input_dir).glob("*.parquet"):
                if cand.name in p.name:
                    return p
        raise FileNotFoundError(f"input not found: {input_file} (input_dir={input_dir})")
    return cand


def run_singles(args, input_dir, out_dir):
    sport_idx = int(args.sport_index)
    if sport_idx < 0 or sport_idx >= len(SPORTS):
        raise ValueError("sport-index must be 0..5")
    sport = SPORTS[sport_idx]
    path = find_input(args.input_file or f"legs_{sport}.parquet", input_dir)
    d = pd.read_parquet(path)
    if args.max_rows and len(d) > args.max_rows:
        d = d.iloc[:args.max_rows].copy()
    n_rows = len(d)
    market = d["market"].to_numpy(np.int64)
    period = d["period"].to_numpy(np.int64)
    side = d["side"].to_numpy(np.int64)
    pb = d["price_band"].to_numpy(np.int64)
    bl = d["blowout"].to_numpy(np.int64)
    pace = d["pace"].to_numpy(np.int64)
    rest = d["rest"].to_numpy(np.int64)
    fd = d["favdog"].to_numpy(np.int64)
    vel = d["velocity"].to_numpy(np.int64)
    ask = d["ask"].to_numpy(np.float64)
    y = d["y"].to_numpy(np.float64)
    split = d["split"].to_numpy(np.int64)
    f3dec = d["f3_dec"].to_numpy(np.int64)
    date_codes, date_uniques = pd.factorize(d["date"].astype(str))
    date_codes = date_codes.astype(np.int64)
    nd_total = int(len(date_uniques))
    cost = ask + fee_ceil(ask)
    net = y - cost
    ret = net / np.maximum(cost, 1e-12)
    ret2 = ret * ret; ret3 = ret2 * ret; ret4 = ret3 * ret
    # local single cell index
    idx = ((((((((market * P_N + period) * SIDE_N + side) * PB_N + pb) * BL_N + bl) * PACE_N + pace)
            * REST_N + rest) * FD_N + fd) * VEL_N + vel).astype(np.int64)
    if idx.max() >= SINGLE_SLICE:
        raise RuntimeError("single grid index overflow")
    cidx = (((((market * P_N + period) * SIDE_N + side) * PB_N + pb) * BL_N + bl) * PACE_N + pace).astype(np.int64)
    pair_cell = idx * nd_total + date_codes
    pair_cluster = cidx * nd_total + date_codes

    masks = {0: split == 0, 1: split == 1, 2: split == 2, 3: (split == 2) & (f3dec == 1)}
    cell_stats, cluster_stats = {}, {}
    var_null = cost * (1.0 - cost)
    for sp, m in masks.items():
        cell_stats[sp] = aggregate(idx, m, cost, net, ret, ret2, ret3, ret4, pair_cell,
                                   nd_total, SINGLE_SLICE, y=y, var_null=var_null)
        cluster_stats[sp] = aggregate(cidx, m, cost, net, ret, ret2, ret3, ret4, pair_cluster,
                                      nd_total, CLUSTER_SLICE, y=y, var_null=var_null)

    p_oos = cell_stats[2]["p"].astype(np.float32)
    np.save(out_dir / f"pvalues_oos_{sport}.npy", p_oos)
    p_cluster_oos = cluster_stats[2]["p"].astype(np.float32)
    np.save(out_dir / f"pvalues_cluster_oos_{sport}.npy", p_cluster_oos)

    # cell candidate gate (pre-registered): min n per split + positive ROI on train,val,oos
    st0, st1, st2 = cell_stats[0], cell_stats[1], cell_stats[2]
    cand = ((st0["n"] >= 30) & (st1["n"] >= 30) & (st2["n"] >= 100)
            & (st0["cost"] > 0) & (st1["cost"] > 0) & (st2["cost"] > 0)
            & (st0["net"] > 0) & (st1["net"] > 0) & (st2["net"] > 0))
    ci = np.where(cand)[0]
    cand_payload = {"local_idx": ci.astype(np.int32)}
    for sp in [0, 1, 2, 3]:
        st = cell_stats[sp]
        for key in ["n", "cost", "net", "r1", "r2", "r3", "r4", "ndates", "p", "roi"]:
            cand_payload[f"{key}_{sp}"] = st[key][ci]
    np.savez_compressed(out_dir / f"cell_candidates_{sport}.npz", **cand_payload)

    # all nonempty cluster stats for global BH / DSR / gate
    any_nonempty = np.zeros(CLUSTER_SLICE, dtype=bool)
    for sp in [0, 1, 2, 3]:
        any_nonempty |= cluster_stats[sp]["n"] > 0
    cli = np.where(any_nonempty)[0]
    cl_payload = {"local_idx": cli.astype(np.int32)}
    for sp in [0, 1, 2, 3]:
        st = cluster_stats[sp]
        for key in ["n", "cost", "net", "r1", "r2", "r3", "r4", "ndates", "p", "roi"]:
            cl_payload[f"{key}_{sp}"] = st[key][cli]
    np.savez_compressed(out_dir / f"cluster_stats_{sport}.npz", **cl_payload)

    # top cell diagnostics (not survivors; just compact diagnostics)
    order = np.where(st2["n"] >= 100)[0]
    if len(order):
        order = order[np.argsort(-st2["roi"][order])][:25]
        top = []
        for j in order:
            top.append({"local_idx": int(j), **decode_single_idx(int(j), sport_idx),
                        "n_oos": int(st2["n"][j]), "roi_oos": float(st2["roi"][j]),
                        "p_oos": float(st2["p"][j]), "ndates_oos": int(st2["ndates"][j]),
                        "n_train": int(st0["n"][j]), "roi_train": float(st0["roi"][j]),
                        "n_val": int(st1["n"][j]), "roi_val": float(st1["roi"][j])})
    else:
        top = []
    summary = {
        "mode": "singles", "sport": sport, "sport_index": sport_idx,
        "input_file": str(path.name), "rows": int(n_rows),
        "date_min": str(d["date"].min()), "date_max": str(d["date"].max()),
        "date_count": nd_total,
        "split_counts": {SPLITS[i]: int((split == i).sum()) for i in [0, 1, 2]},
        "f3_dec_rows": int(f3dec.sum()),
        "source_counts": d["source"].map(dict(enumerate([
            "hist_realvig", "f3_game_kalshi", "f3_props_kalshi", "f3_periods_kalshi",
            "f3_ncaab_kalshi", "prot_kalshi", "college_pregame_kalshi",
            "mlb_consensus_realvig", "velocity_consensus_realvig"]))).value_counts().to_dict(),
        "grid_slice_size": SINGLE_SLICE,
        "nonempty_cells": {SPLITS[i]: int((cell_stats[i]["n"] > 0).sum()) for i in [0, 1, 2, 3]},
        "candidate_cells_triple_positive": int(len(ci)),
        "nonempty_clusters_slice": int(len(cli)),
        "p_oos_le_005_uncorrected": int((cell_stats[2]["p"] <= 0.05).sum()),
        "p_cluster_oos_le_005_uncorrected": int((cluster_stats[2]["p"] <= 0.05).sum()),
        "min_p_oos": float(np.nanmin(cell_stats[2]["p"])),
        "trial_sr_cell_oos": trial_sr_moments(cell_stats[2]),
        "trial_sr_cluster_oos": trial_sr_moments(cluster_stats[2]),
        "top_cells_by_oos_roi_n100": top,
    }
    (out_dir / f"summary_{sport}.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps({k: summary[k] for k in ["mode", "sport", "rows", "nonempty_cells",
                                              "candidate_cells_triple_positive",
                                              "p_oos_le_005_uncorrected", "min_p_oos"]}, indent=2))


def run_sets(args, input_dir, out_dir):
    path = find_input(args.input_file or "sets_v1.parquet", input_dir)
    d = pd.read_parquet(path)
    if args.max_rows and len(d) > args.max_rows:
        d = d.iloc[:args.max_rows].copy()
    n_base = len(d)
    p = [d[f"p{i}"].to_numpy(np.float64) for i in [1, 2, 3]]
    a = [d[f"a{i}"].to_numpy(np.float64) for i in [1, 2, 3]]
    y = [d[f"y{i}"].to_numpy(np.float64) for i in [1, 2, 3]]
    fam = d["family_code"].to_numpy(np.int64)
    sprt = d["sport_code"].to_numpy(np.int64)
    corr = d["corr_code"].to_numpy(np.int64)
    price = d["price_code"].to_numpy(np.int64)
    pat = d["pattern_code"].to_numpy(np.int64)
    split = d["split"].to_numpy(np.int64)
    f3dec = d["f3_dec"].to_numpy(np.int64)
    date_codes, date_uniques = pd.factorize(d["date"].astype(str))
    date_codes = date_codes.astype(np.int64)
    nd_total = int(len(date_uniques))

    evals = [(0, 1, 2)] + [(i, j, None) for i, j in [(0, 1), (0, 2), (1, 2)]]
    idx_parts, cost_parts, net_parts, ret_parts, r2p, r3p, r4p = [], [], [], [], [], [], []
    split_parts, f3_parts, date_parts, vn_parts = [], [], [], []
    for ci, (i, j, k) in enumerate(evals):
        asks = a[i] * a[j] if k is None else a[i] * a[j] * a[k]
        ys = y[i] * y[j] if k is None else y[i] * y[j] * y[k]
        # pair pattern bits (bit0 = leg i NO, bit1 = leg j NO); 3-leg keeps original
        if k is None:
            pcode = ((pat >> i) & 1) | (((pat >> j) & 1) << 1)
            lc_code = 0  # 2 legs
            leg_c = [a[i] + fee_ceil(a[i]), a[j] + fee_ceil(a[j])]
            basket_cost = leg_c[0] + leg_c[1]
            basket_pay = y[i] + y[j]
        else:
            pcode = pat
            lc_code = 1  # 3 legs
            leg_c = [a[m] + fee_ceil(a[m]) for m in [0, 1, 2]]
            basket_cost = leg_c[0] + leg_c[1] + leg_c[2]
            basket_pay = y[0] + y[1] + y[2]
        parlay_cost = asks + fee_ceil(asks)
        parlay_net = ys - parlay_cost
        basket_net = basket_pay - basket_cost
        parlay_vn = parlay_cost * (1.0 - parlay_cost)
        basket_vn = sum(c_ * (1.0 - c_) for c_ in leg_c)
        for arch, cst, nt, vn in [(0, parlay_cost, parlay_net, parlay_vn),
                                  (1, basket_cost, basket_net, basket_vn)]:
            rr = nt / np.maximum(cst, 1e-12)
            gg = ((((((fam * len(SETS_SPORTS) + sprt) * 2 + lc_code) * 2 + arch) * 8 + pcode)
                   * len(SETS_CORRS) + corr) * 3 + price).astype(np.int64)
            if gg.max() >= SETS_SLICE:
                raise RuntimeError("sets grid index overflow")
            idx_parts.append(gg)
            cost_parts.append(cst)
            net_parts.append(nt)
            ret_parts.append(rr)
            rr2 = rr * rr
            r2p.append(rr2); r3p.append(rr2 * rr); r4p.append(rr2 * rr2)
            split_parts.append(split); f3_parts.append(f3dec); date_parts.append(date_codes)
            vn_parts.append(vn)
    idx = np.concatenate(idx_parts)
    cost = np.concatenate(cost_parts)
    net = np.concatenate(net_parts)
    ret = np.concatenate(ret_parts)
    r2 = np.concatenate(r2p); r3 = np.concatenate(r3p); r4 = np.concatenate(r4p)
    split_all = np.concatenate(split_parts)
    f3_all = np.concatenate(f3_parts)
    date_all = np.concatenate(date_parts)
    var_null = np.concatenate(vn_parts)
    pair = idx * nd_total + date_all
    masks = {0: split_all == 0, 1: split_all == 1, 2: split_all == 2,
             3: (split_all == 2) & (f3_all == 1)}
    stats = {}
    for sp, m in masks.items():
        stats[sp] = aggregate(idx, m, cost, net, ret, r2, r3, r4, pair, nd_total,
                              SETS_SLICE, y=None, var_null=var_null)
    p_oos = stats[2]["p"].astype(np.float32)
    np.save(out_dir / "pvalues_oos_sets.npy", p_oos)
    any_nonempty = np.zeros(SETS_SLICE, dtype=bool)
    for sp in [0, 1, 2, 3]:
        any_nonempty |= stats[sp]["n"] > 0
    si = np.where(any_nonempty)[0]
    payload = {"local_idx": si.astype(np.int32)}
    for sp in [0, 1, 2, 3]:
        for key in ["n", "wins", "cost", "net", "r1", "r2", "r3", "r4", "ndates", "p", "roi"]:
            payload[f"{key}_{sp}"] = stats[sp][key][si]
    np.savez_compressed(out_dir / "cell_stats_sets.npz", **payload)
    # candidates
    st0, st1, st2 = stats[0], stats[1], stats[2]
    cand = ((st0["n"] >= 30) & (st1["n"] >= 30) & (st2["n"] >= 100)
            & (st0["cost"] > 0) & (st1["cost"] > 0) & (st2["cost"] > 0)
            & (st0["net"] > 0) & (st1["net"] > 0) & (st2["net"] > 0))
    ci = np.where(cand)[0]
    order = np.where(st2["n"] >= 100)[0]
    top = []
    if len(order):
        order = order[np.argsort(-st2["roi"][order])][:25]
        for j in order:
            top.append({"local_idx": int(j), **decode_sets_idx(int(j)),
                        "n_oos": int(st2["n"][j]), "roi_oos": float(st2["roi"][j]),
                        "p_oos": float(st2["p"][j]), "n_train": int(st0["n"][j]),
                        "roi_train": float(st0["roi"][j]), "n_val": int(st1["n"][j]),
                        "roi_val": float(st1["roi"][j])})
    summary = {
        "mode": "sets", "input_file": str(path.name), "base_rows": int(n_base),
        "evaluated_rows": int(len(idx)),
        "date_min": str(d["date"].min()), "date_max": str(d["date"].max()),
        "date_count": nd_total,
        "base_split_counts": {SPLITS[i]: int((split == i).sum()) for i in [0, 1, 2]},
        "base_f3_dec_rows": int(f3dec.sum()),
        "grid_size": SETS_SLICE,
        "nonempty_cells": {SPLITS[i]: int((stats[i]["n"] > 0).sum()) for i in [0, 1, 2, 3]},
        "candidate_cells_triple_positive": int(len(ci)),
        "p_oos_le_005_uncorrected": int((stats[2]["p"] <= 0.05).sum()),
        "min_p_oos": float(np.nanmin(stats[2]["p"])),
        "trial_sr_cell_oos": trial_sr_moments(stats[2]),
        "top_cells_by_oos_roi_n100": top,
    }
    (out_dir / "summary_sets.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps({k: summary[k] for k in ["mode", "base_rows", "evaluated_rows",
                                              "nonempty_cells", "candidate_cells_triple_positive",
                                              "p_oos_le_005_uncorrected", "min_p_oos"]}, indent=2))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["singles", "sets"], required=True)
    ap.add_argument("--sport-index", type=int, default=int(os.environ.get("AGENT37_SHARD_INDEX", "0")))
    ap.add_argument("--input-file", default=None)
    ap.add_argument("--out-dir", default=None)
    ap.add_argument("--max-rows", type=int, default=0, help="smoke-test row cap (0=all)")
    ap.add_argument("--total-combos", type=int, default=DEFAULT_TOTAL_COMBOS)
    args = ap.parse_args()
    input_dir = os.environ.get("AGENT37_INPUT_DIR", str(Path(__file__).resolve().parent))
    out_dir = Path(args.out_dir or os.environ.get("AGENT37_OUTPUT_DIR", "/tmp/agent37_out"))
    out_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    if args.mode == "singles":
        run_singles(args, input_dir, out_dir)
    else:
        run_sets(args, input_dir, out_dir)
    print(f"done mode={args.mode} seconds={time.time()-t0:.2f}")


if __name__ == "__main__":
    main()
