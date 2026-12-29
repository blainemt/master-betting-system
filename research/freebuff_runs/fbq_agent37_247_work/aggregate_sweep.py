#!/usr/bin/env python3
"""Lightweight local aggregator for Agent37 million-scale sweep outputs.

Reads compact shard output npz/npy/json, applies global BH FDR + Bonferroni +
deflated Sharpe ratio over every tested combination (3,115,968), and writes
survivor/audit JSON. No heavy local compute; no raw dumps retained.
"""
import json
import math
from pathlib import Path
from statistics import NormalDist

import numpy as np

ROOT = Path("/workspace/master-betting")
WORK = ROOT / "research/freebuff_runs/fbq_agent37_247_work"
OUT = WORK / "agent37_outputs/million_scale_v1"
SPORTS = ["NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"]
MARKETS = [
    "player_points", "player_rebounds", "player_assists", "player_threes",
    "player_sog", "player_rec_yds", "player_rush_yds", "player_receptions",
    "player_pass_yds", "game_spread_main", "game_spread_alt_key_hook",
    "game_spread_alt_other", "game_total_main", "game_total_extreme_tail",
    "game_total_alt_other", "game_moneyline", "team_total", "prot_star_floor",
]
PERIODS = ["full", "1Q", "1H", "1P"]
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
SINGLE_SLICE = 18 * 4 * 2 * 6 * 4 * 4 * 4 * 3 * 3
CLUSTER_SLICE = 18 * 4 * 2 * 6 * 4 * 4
SETS_SLICE = len(SETS_FAMILIES) * len(SETS_SPORTS) * 2 * 2 * 8 * len(SETS_CORRS) * 3
M_TOTAL = 6 * SINGLE_SLICE + 6 * CLUSTER_SLICE + SETS_SLICE


def erfc_vec(x):
    x = np.asarray(x, dtype=np.float64)
    z = np.abs(x)
    t = 1.0 / (1.0 + 0.3275911 * z)
    poly = t * (0.254829592 + t * (-0.284496736 + t * (1.421413741 + t * (-1.453152027 + t * 1.061405429))))
    res = poly * np.exp(-z * z)
    return np.where(x >= 0, res, 2.0 - res)


def norm_sf(x):
    return 0.5 * erfc_vec(np.asarray(x, dtype=np.float64) / math.sqrt(2.0))


def decode_single(idx, sport):
    vel = idx % 3; q = idx // 3
    fd = q % 3; q //= 3
    rest = q % 4; q //= 4
    pace = q % 4; q //= 4
    bl = q % 4; q //= 4
    pb = q % 6; q //= 6
    side = q % 2; q //= 2
    period = q % 4; q //= 4
    market = q % 18
    return {"sport": sport, "market": MARKETS[market], "period": PERIODS[period],
            "side": "yes" if side == 0 else "no", "price_band": int(pb),
            "blowout": int(bl), "pace": int(pace), "rest": int(rest),
            "favdog": int(fd), "velocity": int(vel)}


def decode_cluster(idx, sport):
    pace = idx % 4; q = idx // 4
    bl = q % 4; q //= 4
    pb = q % 6; q //= 6
    side = q % 2; q //= 2
    period = q % 4; q //= 4
    market = q % 18
    return {"sport": sport, "market": MARKETS[market], "period": PERIODS[period],
            "side": "yes" if side == 0 else "no", "price_band": int(pb),
            "blowout": int(bl), "pace": int(pace)}


def decode_sets(idx):
    price = idx % 3; q = idx // 3
    corr = q % len(SETS_CORRS); q //= len(SETS_CORRS)
    pat = q % 8; q //= 8
    arch = q % 2; q //= 2
    lc = q % 2; q //= 2
    sport = q % len(SETS_SPORTS); q //= len(SETS_SPORTS)
    family = q % len(SETS_FAMILIES)
    return {"family": SETS_FAMILIES[family], "sport": SETS_SPORTS[sport],
            "leg_count": 2 if lc == 0 else 3,
            "architecture": "parlay" if arch == 0 else "basket",
            "side_pattern": SETS_PATTERNS[pat], "corr_regime": SETS_CORRS[corr],
            "price_band": SETS_PRICE[price]}


def bh_q(p):
    """Benjamini-Hochberg adjusted q-values over all hypotheses in p."""
    p = np.asarray(p, dtype=np.float64)
    m = len(p)
    order = np.argsort(p, kind="mergesort")
    ps = p[order]
    ranks = np.arange(1, m + 1, dtype=np.float64)
    q = ps * (m / ranks)
    q = np.minimum.accumulate(q[::-1])[::-1]
    q = np.clip(q, 0.0, 1.0)
    out = np.empty(m, dtype=np.float64)
    out[order] = q
    return out


def dsr_components(r1, r2, r3, r4, n, sr0):
    n = np.asarray(n, dtype=np.float64)
    mean = r1 / np.maximum(n, 1)
    var = np.where(n > 1, (r2 - n * mean * mean) / np.maximum(n - 1, 1), np.nan)
    sd = np.sqrt(np.maximum(var, 0))
    good = (n >= 30) & (sd > 1e-12)
    sr = np.where(good, mean / np.where(sd > 0, sd, 1), np.nan)
    skew = np.full(len(n), np.nan)
    kurt = np.full(len(n), np.nan)
    if good.any():
        nn = n[good]; me = mean[good]; sdg = sd[good]
        m3 = (r3[good] - 3 * me * r2[good] + 3 * me * me * r1[good] - nn * me ** 3) / nn
        m4 = (r4[good] - 4 * me * r3[good] + 6 * me * me * r2[good]
              - 4 * me ** 3 * r1[good] + nn * me ** 4) / nn
        skew[good] = m3 / sdg ** 3
        kurt[good] = m4 / sdg ** 4
    with np.errstate(invalid="ignore", divide="ignore"):
        denom = np.sqrt(np.maximum(1e-9, 1.0 - skew * sr + ((kurt - 1.0) / 4.0) * sr ** 2))
        z = (sr - sr0) * np.sqrt(np.maximum(n - 1.0, 1.0)) / denom
    p_dsr = np.ones(len(n), dtype=np.float64)
    ok = good & np.isfinite(z)
    p_dsr[ok] = norm_sf(z[ok])
    return sr, p_dsr


def sr0_from_moments(mom, m_total):
    cnt = sum(x.get("count", 0) for x in mom)
    s1 = sum(x.get("sum_sr", 0.0) for x in mom)
    s2 = sum(x.get("sum_sr2", 0.0) for x in mom)
    if cnt <= 1:
        return 0.0, 0.0, 0
    var = max(0.0, s2 / cnt - (s1 / cnt) ** 2)
    gamma = 0.5772156649015329
    nd = NormalDist()
    try:
        z1 = nd.inv_cdf(1.0 - 1.0 / m_total)
        z2 = nd.inv_cdf(1.0 - 1.0 / (m_total * math.e))
    except Exception:
        z1, z2 = 4.5, 4.0
    sr0 = math.sqrt(var) * ((1.0 - gamma) * z1 + gamma * z2)
    return sr0, var, cnt


def main():
    summaries = {}
    for s in SPORTS:
        f = None
        for i in range(7):
            p = OUT / f"{i:03d}/output/summary_{s}.json"
            if p.exists():
                f = p
        if f:
            summaries[s] = json.loads(f.read_text())
    sets_summary = None
    for i in range(7):
        p = OUT / f"{i:03d}/output/summary_sets.json"
        if p.exists():
            sets_summary = json.loads(p.read_text())
    # load pvalue arrays
    p_single_parts, p_cluster_parts = [], []
    for s in SPORTS:
        for i in range(7):
            ps = OUT / f"{i:03d}/output/pvalues_oos_{s}.npy"
            pc = OUT / f"{i:03d}/output/pvalues_cluster_oos_{s}.npy"
            if ps.exists():
                p_single_parts.append(np.load(ps).astype(np.float64))
                p_cluster_parts.append(np.load(pc).astype(np.float64))
                break
    p_sets = None
    for i in range(7):
        p = OUT / f"{i:03d}/output/pvalues_oos_sets.npy"
        if p.exists():
            p_sets = np.load(p).astype(np.float64)
            break
    p_single = np.concatenate(p_single_parts)
    p_cluster = np.concatenate(p_cluster_parts)
    assert len(p_single) == 6 * SINGLE_SLICE, len(p_single)
    assert len(p_cluster) == 6 * CLUSTER_SLICE, len(p_cluster)
    assert p_sets is not None and len(p_sets) == SETS_SLICE
    p_all = np.concatenate([p_single, p_cluster, p_sets])
    assert len(p_all) == M_TOTAL, (len(p_all), M_TOTAL)
    q_all = bh_q(p_all)
    bonf_all = np.minimum(1.0, p_all * M_TOTAL)
    print("BH done; min p", float(p_all.min()), "q<=.05", int((q_all <= 0.05).sum()),
          "bonf<=.05", int((bonf_all <= 0.05).sum()))

    trial_cell = [summaries[s]["trial_sr_cell_oos"] for s in SPORTS if s in summaries]
    trial_cluster = [summaries[s]["trial_sr_cluster_oos"] for s in SPORTS if s in summaries]
    trial_sets = [sets_summary["trial_sr_cell_oos"]] if sets_summary else []
    sr0_cell, var_cell, cnt_cell = sr0_from_moments(trial_cell, M_TOTAL)
    sr0_cluster, var_cluster, cnt_cluster = sr0_from_moments(trial_cluster, M_TOTAL)
    sr0_sets, var_sets, cnt_sets = sr0_from_moments(trial_sets, M_TOTAL)

    # -------- single cells (diagnostic only; not survivors) --------
    cell_gate_rows = []
    for si, s in enumerate(SPORTS):
        path = None
        for i in range(7):
            p = OUT / f"{i:03d}/output/cell_candidates_{s}.npz"
            if p.exists():
                path = p
                break
        if path is None:
            continue
        z = np.load(path)
        li = z["local_idx"].astype(np.int64)
        if len(li) == 0:
            continue
        n0, n1, n2 = z["n_0"], z["n_1"], z["n_2"]
        net0, net1, net2 = z["net_0"], z["net_1"], z["net_2"]
        cost0, cost1, cost2 = z["cost_0"], z["cost_1"], z["cost_2"]
        nd0, nd1, nd2 = z["ndates_0"], z["ndates_1"], z["ndates_2"]
        p_oos = z["p_2"]
        gidx = si * SINGLE_SLICE + li
        q_oos = q_all[gidx]
        bonf_oos = bonf_all[gidx]
        sr, p_dsr = dsr_components(z["r1_2"], z["r2_2"], z["r3_2"], z["r4_2"], n2, sr0_cell)
        cand = ((n0 >= 50) & (n1 >= 50) & (n2 >= 200) & (nd0 >= 10) & (nd1 >= 10) & (nd2 >= 15)
                & (net0 > 0) & (net1 > 0) & (net2 > 0)
                & (q_oos <= 0.05) & (bonf_oos <= 0.05) & (p_dsr <= 0.05))
        for j in np.where(cand)[0]:
            cell_gate_rows.append({
                **decode_single(int(li[j]), s), "n_train": int(n0[j]), "n_val": int(n1[j]),
                "n_oos": int(n2[j]), "ndates_oos": int(nd2[j]),
                "roi_train": float(net0[j] / cost0[j]), "roi_val": float(net1[j] / cost1[j]),
                "roi_oos": float(net2[j] / cost2[j]), "p_oos": float(p_oos[j]),
                "q_oos": float(q_oos[j]), "bonf_oos": float(bonf_oos[j]),
                "dsr_p": float(p_dsr[j]), "sr_oos": float(sr[j]),
            })
    print("single cells passing strict gate:", len(cell_gate_rows))

    # -------- single clusters (structural survivors) --------
    cluster_rows = []
    cluster_stage_counts = {"total_rows": 0, "walk_forward_sample": 0,
                            "after_bh_bonf": 0, "after_dsr": 0, "f3_confirmed": 0}
    for si, s in enumerate(SPORTS):
        path = None
        for i in range(7):
            p = OUT / f"{i:03d}/output/cluster_stats_{s}.npz"
            if p.exists():
                path = p
                break
        if path is None:
            continue
        z = np.load(path)
        li = z["local_idx"].astype(np.int64)
        cluster_stage_counts["total_rows"] += int(len(li))
        if len(li) == 0:
            continue
        n0, n1, n2, n3 = z["n_0"], z["n_1"], z["n_2"], z["n_3"]
        net0, net1, net2, net3 = z["net_0"], z["net_1"], z["net_2"], z["net_3"]
        cost0, cost1, cost2, cost3 = z["cost_0"], z["cost_1"], z["cost_2"], z["cost_3"]
        nd0, nd1, nd2, nd3 = z["ndates_0"], z["ndates_1"], z["ndates_2"], z["ndates_3"]
        wf = ((n0 >= 100) & (n1 >= 100) & (n2 >= 300) & (nd0 >= 10) & (nd1 >= 10) & (nd2 >= 15)
              & (net0 > 0) & (net1 > 0) & (net2 > 0))
        cluster_stage_counts["walk_forward_sample"] += int(wf.sum())
        idx = np.where(wf)[0]
        if len(idx) == 0:
            continue
        gidx = si * CLUSTER_SLICE + li[idx]
        gidx_global = 6 * SINGLE_SLICE + gidx
        q_oos = q_all[gidx_global]
        bonf_oos = bonf_all[gidx_global]
        p_oos = p_cluster[gidx]
        sr, p_dsr = dsr_components(z["r1_2"][idx], z["r2_2"][idx], z["r3_2"][idx], z["r4_2"][idx], n2[idx], sr0_cluster)
        ok_bh = (q_oos <= 0.05) & (bonf_oos <= 0.05)
        cluster_stage_counts["after_bh_bonf"] += int(ok_bh.sum())
        ok_dsr = ok_bh & (p_dsr <= 0.05)
        cluster_stage_counts["after_dsr"] += int(ok_dsr.sum())
        f3_ok = (n3[idx] >= 30) & (net3[idx] > 0) & (nd3[idx] >= 5)
        survive = ok_dsr & f3_ok
        cluster_stage_counts["f3_confirmed"] += int(survive.sum())
        for jj in np.where(ok_dsr | survive)[0]:
            j = idx[jj]
            row = {**decode_cluster(int(li[j]), s),
                   "global_cluster_code": int(gidx_global),
                   "n_train": int(n0[j]), "n_val": int(n1[j]), "n_oos": int(n2[j]), "n_f3_dec": int(n3[j]),
                   "ndates_train": int(nd0[j]), "ndates_val": int(nd1[j]), "ndates_oos": int(nd2[j]),
                   "ndates_f3_dec": int(nd3[j]),
                   "roi_train": float(net0[j] / cost0[j]), "roi_val": float(net1[j] / cost1[j]),
                   "roi_oos": float(net2[j] / cost2[j]),
                   "roi_f3_dec": float(net3[j] / cost3[j]) if cost3[j] > 0 else None,
                   "p_oos": float(p_oos[jj]), "q_oos": float(q_oos[jj]),
                   "bonf_oos": float(bonf_oos[jj]), "dsr_p": float(p_dsr[jj]),
                   "sr_oos": float(sr[jj]), "f3_confirm": bool(f3_ok[jj]),
                   "survives_all_gates": bool(survive[jj])}
            cluster_rows.append(row)
    print("cluster stage counts", cluster_stage_counts, "survivors", sum(r["survives_all_gates"] for r in cluster_rows))

    # -------- sets structural cells --------
    sets_rows = []
    sets_stage = {"total_rows": 0, "walk_forward_sample": 0, "after_bh_bonf": 0,
                  "after_dsr": 0, "f3_confirmed": 0}
    path = None
    for i in range(7):
        p = OUT / f"{i:03d}/output/cell_stats_sets.npz"
        if p.exists():
            path = p
            break
    if path:
        z = np.load(path)
        li = z["local_idx"].astype(np.int64)
        sets_stage["total_rows"] = int(len(li))
        n0, n1, n2, n3 = z["n_0"], z["n_1"], z["n_2"], z["n_3"]
        net0, net1, net2, net3 = z["net_0"], z["net_1"], z["net_2"], z["net_3"]
        cost0, cost1, cost2, cost3 = z["cost_0"], z["cost_1"], z["cost_2"], z["cost_3"]
        nd0, nd1, nd2, nd3 = z["ndates_0"], z["ndates_1"], z["ndates_2"], z["ndates_3"]
        wf = ((n0 >= 30) & (n1 >= 30) & (n2 >= 100) & (nd0 >= 10) & (nd1 >= 10) & (nd2 >= 15)
              & (net0 > 0) & (net1 > 0) & (net2 > 0))
        sets_stage["walk_forward_sample"] = int(wf.sum())
        idx = np.where(wf)[0]
        if len(idx):
            gidx = 6 * SINGLE_SLICE + 6 * CLUSTER_SLICE + li[idx]
            q_oos = q_all[gidx]
            bonf_oos = bonf_all[gidx]
            p_oos = p_sets[li[idx]]
            sr, p_dsr = dsr_components(z["r1_2"][idx], z["r2_2"][idx], z["r3_2"][idx],
                                        z["r4_2"][idx], n2[idx], sr0_sets)
            ok_bh = (q_oos <= 0.05) & (bonf_oos <= 0.05)
            sets_stage["after_bh_bonf"] = int(ok_bh.sum())
            ok_dsr = ok_bh & (p_dsr <= 0.05)
            sets_stage["after_dsr"] = int(ok_dsr.sum())
            f3_ok = (n3[idx] >= 30) & (net3[idx] > 0) & (nd3[idx] >= 5)
            survive = ok_dsr & f3_ok
            sets_stage["f3_confirmed"] = int(survive.sum())
            for jj in np.where(ok_dsr | survive)[0]:
                j = idx[jj]
                row = {**decode_sets(int(li[j])),
                       "global_cell_code": int(gidx[jj]),
                       "n_train": int(n0[j]), "n_val": int(n1[j]), "n_oos": int(n2[j]), "n_f3_dec": int(n3[j]),
                       "ndates_train": int(nd0[j]), "ndates_val": int(nd1[j]), "ndates_oos": int(nd2[j]),
                       "ndates_f3_dec": int(nd3[j]),
                       "roi_train": float(net0[j] / cost0[j]) if cost0[j] > 0 else None,
                       "roi_val": float(net1[j] / cost1[j]) if cost1[j] > 0 else None,
                       "roi_oos": float(net2[j] / cost2[j]) if cost2[j] > 0 else None,
                       "roi_f3_dec": float(net3[j] / cost3[j]) if cost3[j] > 0 else None,
                       "p_oos": float(p_oos[jj]), "q_oos": float(q_oos[jj]),
                       "bonf_oos": float(bonf_oos[jj]), "dsr_p": float(p_dsr[jj]),
                       "sr_oos": float(sr[jj]), "f3_confirm": bool(f3_ok[jj]),
                       "survives_all_gates": bool(survive[jj])}
                sets_rows.append(row)
    print("sets stage counts", sets_stage, "survivors", sum(r["survives_all_gates"] for r in sets_rows))

    family_counts = {
        "million_scale_single_leg_grid": 6 * SINGLE_SLICE,
        "million_scale_single_cluster_aggregation": 6 * CLUSTER_SLICE,
        "million_scale_leg2_leg3_set_portfolios": SETS_SLICE,
    }
    agg = {
        "m_total": M_TOTAL,
        "family_counts": family_counts,
        "global_min_p": float(p_all.min()),
        "global_q_le_005_count": int((q_all <= 0.05).sum()),
        "global_bonf_le_005_count": int((bonf_all <= 0.05).sum()),
        "dsr": {
            "sr0_cell": sr0_cell, "var_sr_cell": var_cell, "n_trial_sr_cell": cnt_cell,
            "sr0_cluster": sr0_cluster, "var_sr_cluster": var_cluster, "n_trial_sr_cluster": cnt_cluster,
            "sr0_sets": sr0_sets, "var_sr_sets": var_sets, "n_trial_sr_sets": cnt_sets,
        },
        "single_cell_strict_gate_rows": cell_gate_rows,
        "single_cluster_stage_counts": cluster_stage_counts,
        "single_cluster_gate_rows": cluster_rows,
        "sets_stage_counts": sets_stage,
        "sets_gate_rows": sets_rows,
        "summaries": summaries,
        "sets_summary": sets_summary,
    }
    (WORK / "aggregate_summary.json").write_text(json.dumps(agg, indent=2, default=str))
    print(json.dumps({
        "m_total": M_TOTAL,
        "global_min_p": agg["global_min_p"],
        "global_q_le_005_count": agg["global_q_le_005_count"],
        "global_bonf_le_005_count": agg["global_bonf_le_005_count"],
        "single_cell_strict": len(cell_gate_rows),
        "single_cluster_stage": cluster_stage_counts,
        "sets_stage": sets_stage,
        "dsr_sr0": agg["dsr"],
    }, indent=2))


if __name__ == "__main__":
    main()
