#!/usr/bin/env python3
"""FBQ-148: Efron-approved 2-stage rollover vs single-shot K=4/K=5 under SLQ-012 RFQ tax.

All outputs are written under research/freebuff_runs/. Read-only inputs only.
Pre-registration: fbq148_preregistration.md (written before test-season simulation).
"""
import itertools
import json
import math
import os
import shutil
import subprocess
import sys
import time
import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import frozen_evaluator as fe                                    # noqa: E402
import fbq134_efron_filter_in_ticket_architecture as fbq134      # noqa: E402

STEM = "fbq148_efron_two_stage_rollover_vs_rfq_tax"
WORK = os.path.join(HERE, "fbq148_work")
EVAL_DIR = os.path.join(WORK, "eval")
PRED_DIR = os.path.join(WORK, "preds")
for d in (WORK, EVAL_DIR, PRED_DIR):
    os.makedirs(d, exist_ok=True)
OUT_JSON = os.path.join(HERE, STEM + ".json")
OUT_MD = os.path.join(HERE, STEM + ".md")
OUT_PREDS = os.path.join(HERE, STEM + "_preds.csv")
CLAIMS = os.path.join(WORK, "headline_claims.json")
BLIND_OUT = os.path.join(WORK, "blind_recompute.json")

SEED = 20261217
B_BOOT = 1000
N_PER_DATE = 200
BAD_DATES = {"2026-11-28", "2026-11-29"}
REGIMES = ["ZERO", "RFQ_REL", "RFQ_ABS"]
ARCHES = ["single_K4", "single_K5", "roll_2x2", "roll_3x2"]
STAKES = ["flat_$1", "kelly25"]
T0 = time.time()
LOGH = open(os.path.join(WORK, "run.log"), "w")


def log(*a):
    s = "[FBQ-148 %s]" % time.strftime("%H:%M:%S")
    print(s, *a, flush=True)
    LOGH.write(s + " " + " ".join(str(x) for x in a) + "\n")
    LOGH.flush()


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
        return None if not math.isfinite(v) else v
    if isinstance(o, np.ndarray):
        return clean(o.tolist())
    return o


def fee_vec(a):
    a = np.asarray(a, float)
    return np.asarray(fe.kalshi_fee(np.ones_like(a), a, "taker", "standard"), dtype=float).reshape(-1)


def boot_cluster(num, den, clusters, B, seed, pair_num=None, pair_den=None, kind="ratio"):
    """Cluster bootstrap of sum-ratio (or difference of two sum-ratios) and mean-ratio."""
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str), sort=True)
    C = len(uniq)
    if C < 2 or len(num) < 2:
        return {"ci95": [None, None], "p_le0": None, "n_clusters": C}
    num = np.asarray(num, float)
    den = np.asarray(den, float)
    cnum = np.bincount(codes, weights=num, minlength=C)
    cden = np.bincount(codes, weights=den, minlength=C)
    if kind == "mean":
        cnum = np.bincount(codes, weights=num / np.where(den > 0, den, np.nan), minlength=C)
        cden = np.bincount(codes, minlength=C).astype(float)
        cnum = np.nan_to_num(cnum, nan=0.0)
    rng = np.random.default_rng(int(seed))
    vals = np.empty(B, dtype=float)
    for start in range(0, B, 200):
        m = min(200, B - start)
        W = np.vstack([np.bincount(rng.integers(0, C, size=C), minlength=C) for _ in range(m)]).astype(float)
        d = W @ cden
        ok = d > 1e-12
        v = np.full(m, np.nan)
        v[ok] = (W[ok] @ cnum) / d[ok]
        if pair_num is not None:
            pnum = np.bincount(codes, weights=np.asarray(pair_num, float), minlength=C)
            pden = np.bincount(codes, weights=np.asarray(pair_den, float), minlength=C)
            if kind == "mean":
                pnum = np.nan_to_num(np.bincount(codes, weights=np.asarray(pair_num, float) /
                                                np.where(np.asarray(pair_den, float) > 0, np.asarray(pair_den, float), np.nan),
                                                minlength=C), nan=0.0)
                pden = np.bincount(codes, minlength=C).astype(float)
            pd_ = W @ pden
            pv = np.full(m, np.nan)
            pv[pd_ > 1e-12] = (W[pd_ > 1e-12] @ pnum) / pd_[pd_ > 1e-12]
            v = v - pv
        vals[start:start + m] = v
    vals = vals[np.isfinite(vals)]
    if not len(vals):
        return {"ci95": [None, None], "p_le0": None, "n_clusters": C}
    lo, hi = np.percentile(vals, [2.5, 97.5])
    return {"ci95": [float(lo), float(hi)],
            "p_le0": float((np.sum(vals <= 0) + 1) / (len(vals) + 1)),
            "p_ge0": float((np.sum(vals >= 0) + 1) / (len(vals) + 1)),
            "n_clusters": int(C), "draws": int(len(vals))}


def wealth_paths(profit_frac_by_date, B, seed, mode):
    """Date-block bootstrap paths from $10; profit_frac = (y/c - 1) per ticket."""
    dates = sorted(profit_frac_by_date)
    if not dates:
        return {"mean_log_growth": None, "median_log_growth": None, "ruin_rate": None}
    rng = np.random.default_rng(int(seed))
    lg = np.empty(B, dtype=float)
    ruin = np.zeros(B, dtype=bool)
    for b in range(B):
        chosen = rng.choice(np.asarray(dates, dtype=object), size=len(dates), replace=True)
        W = 10.0
        for dt in chosen:
            if W < 1.0:
                ruin[b] = True
                break
            gains = profit_frac_by_date[dt]
            g = float(gains[rng.integers(0, len(gains))])
            stake = 1.0 if mode == "flat_$1" else 0.25 * W
            W += stake * g
        lg[b] = math.log(max(W, 1e-9) / 10.0)
    return {"mean_log_growth": float(np.mean(lg)), "median_log_growth": float(np.median(lg)),
            "ruin_rate": float(np.mean(ruin)), "boot_paths": B}


# ---------------------------------------------------------------------------------------------
# Step 1: RFQ markup curve (raw JSONL verified read-only against derived panel)
# ---------------------------------------------------------------------------------------------
def rfq_curve():
    log("estimating RFQ mark-to-fair curve")
    raw = {}
    raw_path = "/workspace/master-betting/data/real_kalshi_combos.jsonl"
    with open(raw_path) as fh:
        for line in fh:
            o = json.loads(line)
            oid = str(o.get("order_id") or o.get("id"))
            pm, am = o.get("posted_mult"), (o.get("filled_allin_mult") or o.get("allin_mult"))
            if pm is None and o.get("prod_ask"):
                pm = 1.0 / float(o["prod_ask"])
            if pm is not None and am is not None:
                try:
                    v = float(am) / float(pm)
                    if np.isfinite(v) and v > 0:
                        raw[oid] = v
                except (ValueError, TypeError):
                    pass
            # primary game from inline legs (most common `game`), else first listed game
            game = None
            legs = o.get("legs")
            if isinstance(legs, list) and legs:
                cnt = {}
                for lg in legs:
                    g = lg.get("game") if isinstance(lg, dict) else None
                    if g:
                        cnt[g] = cnt.get(g, 0) + 1
                if cnt:
                    game = sorted(cnt, key=lambda g: (-cnt[g], g))[0]
            if game is None and isinstance(o.get("games"), list) and o["games"]:
                game = str(o["games"][0])
            if game is not None:
                raw.setdefault(oid + "__game", game)
    panel = pd.read_csv(os.path.join(HERE, "slq012_fill_level.csv"))
    panel["date"] = panel.date.astype(str).str.slice(0, 10)
    panel["fill_fair_raw"] = panel.order_id.astype(str).map(raw)
    matched = panel[panel.fill_fair_raw.notna()]
    max_diff = float((matched.fill_fair_raw - matched.fill_fair).abs().max()) if len(matched) else None
    panel["primary_game"] = panel.order_id.astype(str).map(lambda k: raw.get(k + "__game"))
    n_flag = int(panel.date.isin(BAD_DATES).sum())
    d = panel[~panel.date.isin(BAD_DATES)].copy()
    y = np.log(np.clip(d.fill_fair.to_numpy(float), 1e-9, None))
    X = np.column_stack([np.ones(len(d)), np.log(np.maximum(d.n_legs.to_numpy(float), 1.0)),
                         d.conc_max_game.to_numpy(float)])
    beta = np.linalg.lstsq(X, y, rcond=None)[0]
    fit = X @ beta
    r2 = 1.0 - float(np.sum((y - fit) ** 2) / np.sum((y - y.mean()) ** 2))
    cluster = {}
    for cname, col in (("date", d.date), ("game", d.primary_game.fillna(d.order_id.astype(str)))):
        codes, uniq = pd.factorize(col.astype(str), sort=True)
        C = len(uniq)
        rng = np.random.default_rng(SEED + 7)
        XtX_c = np.zeros((C, X.shape[1], X.shape[1]))
        Xty_c = np.zeros((C, X.shape[1]))
        for j in range(C):
            xj = X[codes == j]
            XtX_c[j] = xj.T @ xj
            Xty_c[j] = xj.T @ y[codes == j]
        bs = []
        for start in range(0, B_BOOT, 200):
            m = min(200, B_BOOT - start)
            W = np.vstack([np.bincount(rng.integers(0, C, size=C), minlength=C) for _ in range(m)]).astype(float)
            # cluster-resample design: weighted normal equations with draw counts as weights
            XtX_b = np.einsum("bc,cij->bij", W, XtX_c)
            Xty_b = np.einsum("bc,cj->bj", W, Xty_c)
            bb = np.linalg.solve(XtX_b + np.eye(X.shape[1]) * 1e-10, Xty_b[..., None])[..., 0]
            bs.extend(bb.tolist())
        bs = np.asarray(bs)
        lo, hi = np.percentile(bs, [2.5, 97.5], axis=0)
        cluster[cname] = {"n_clusters": int(C),
                          "ci95": {k: [float(lo[i]), float(hi[i])] for i, k in enumerate(["b0", "b_log_n_legs", "b_conc_max"])}}
    bins_leg = pd.cut(d.n_legs, bins=[0, 2, 4, 7, 10, np.inf], labels=["1-2", "3-4", "5-7", "8-10", "11+"])
    bins_conc = pd.cut(d.conc_max_game, bins=[0, 1, 2, 3, np.inf], labels=["1", "2", "3", "4+"])
    desc = {"n_legs_bins": {str(k): int(v) for k, v in d.groupby(bins_leg, observed=True).size().items()},
            "n_legs_median_fill_fair": {str(k): float(v) for k, v in d.groupby(bins_leg, observed=True).fill_fair.median().items()},
            "conc_bins": {str(k): int(v) for k, v in d.groupby(bins_conc, observed=True).size().items()},
            "conc_median_fill_fair": {str(k): float(v) for k, v in d.groupby(bins_conc, observed=True).fill_fair.median().items()}}
    out = {"source": "data/real_kalshi_combos.jsonl (read-only) + derived slq012_fill_level.csv",
           "raw_jsonl_fill_fair_rows": len(raw), "raw_csv_matched_rows": int(len(matched)),
           "raw_vs_derived_max_abs_diff": max_diff,
           "rows_all": int(len(panel)), "flagged_rows_excluded": n_flag, "rows_fit": int(len(d)),
           "n_dates_fit": int(d.date.nunique()),
           "spec": "log(fill_fair) = b0 + b1*log(max(n_legs,1)) + b2*conc_max_game (unweighted OLS)",
           "b0": float(beta[0]), "b_log_n_legs": float(beta[1]), "b_conc_max": float(beta[2]),
           "r2": r2, "cluster_ci95": cluster, "descriptive_bins": desc}
    log("RFQ beta log_n_legs=%.4f conc_max=%.4f (n=%d)" % (beta[1], beta[2], len(d)))
    return out, beta


def mark(regime, K, beta):
    if regime == "ZERO" or regime == "RFQ_ABS":
        if regime == "ZERO":
            return 1.0
        m = math.exp(beta[0] + beta[1] * math.log(max(K, 1)) + beta[2] * 1.0)
        return float(np.clip(m, 0.0, 1.0)) or 1.0
    return float(math.exp(beta[1] * (math.log(max(K, 1)) - math.log(2.0))))


# ---------------------------------------------------------------------------------------------
# Step 2: leg-matched tickets
# ---------------------------------------------------------------------------------------------
def draw_legs(pool, K, n, seed):
    """Return leg-level arrays (n,K) with cross-game constraint; anchor game on a date."""
    d = pool.reset_index(drop=True).copy()
    d["gid_s"] = d.gid.astype(str)
    gids, codes = np.unique(d.gid_s.to_numpy(), return_inverse=True)
    G = len(gids)
    if G < K:
        return None
    order = np.argsort(codes, kind="stable")
    cnt = np.bincount(codes, minlength=G)
    starts = np.concatenate([[0], np.cumsum(cnt)[:-1]])
    dates = sorted(d.date.astype(str).unique())
    dr = {str(k): np.asarray(v, dtype=np.int64) for k, v in d.groupby("date").indices.items()}
    rng = np.random.default_rng(int(seed))
    asks, hits, pms, gs, used_dates = [], [], [], [], []
    for dt in dates:
        dcodes = np.unique(codes[dr[dt]])
        if len(dcodes) < K:
            continue
        N = int(n)
        ac = rng.choice(dcodes, size=N, replace=True)
        chosen = np.empty((N, K), dtype=np.int32)
        chosen[:, 0] = ac
        for j in range(1, K):
            gc = rng.integers(0, G, size=N)
            for _ in range(60):
                bad = np.any(chosen[:, :j] == gc[:, None], axis=1)
                if not bad.any():
                    break
                gc[bad] = rng.integers(0, G, size=int(bad.sum()))
            if np.any(np.any(chosen[:, :j] == gc[:, None], axis=1)):
                keep = ~np.any(np.any(chosen[:, :j] == gc[:, None], axis=1), axis=1)
                if not keep.any():
                    continue
                chosen, gc = chosen[keep], gc[keep]
                ac = ac[keep]
            chosen[:, j] = gc
        rows = np.empty((len(ac), K), dtype=np.int64)
        for j in range(K):
            c = chosen[:, j]
            off = np.floor(rng.random(len(ac)) * cnt[c]).astype(np.int64)
            rows[:, j] = order[starts[c] + off]
        asks.append(d.ask.to_numpy(float)[rows])
        hits.append(d.hit.to_numpy(int)[rows])
        pms.append(d.p_lgb.to_numpy(float)[rows])
        gs.append(gids[chosen])
        used_dates.append(np.full(len(ac), dt, dtype=object))
    if not asks:
        return None
    return {"asks": np.vstack(asks), "hits": np.vstack(hits), "pm": np.vstack(pms),
            "games": np.vstack(gs), "dates": np.concatenate(used_dates)}


def build_paths(fold_name, pool, beta, seed0):
    """Build leg-matched rollover and paired single-shot tickets per regime."""
    dates = sorted(pool.date.astype(str).unique())
    start1 = draw_legs(pool, 2, N_PER_DATE, seed0 + 11)
    start3 = draw_legs(pool, 3, N_PER_DATE, seed0 + 12)
    stage2 = draw_legs(pool, 2, N_PER_DATE, seed0 + 13)
    if start1 is None or stage2 is None or start3 is None:
        return None
    s2_by_date = {}
    for i, dt in enumerate(stage2["dates"]):
        s2_by_date.setdefault(dt, []).append(i)
    for k in s2_by_date:
        s2_by_date[k] = np.asarray(s2_by_date[k], dtype=np.int64)
    nxt = {dt: (dates[i + 1] if i + 1 < len(dates) else None) for i, dt in enumerate(dates)}

    def assemble(stage1, K1, total_K):
        A0, Y, PM, DT, GG, A1, A2 = [], [], [], [], [], [], []
        for i, dt in enumerate(stage1["dates"]):
            d2 = nxt.get(dt)
            if d2 is None or d2 not in s2_by_date:
                continue
            idx2 = s2_by_date[d2]
            g1 = stage1["games"][i]
            idx2_use = None
            for off in range(len(idx2)):
                cand = idx2[(i + off) % len(idx2)]
                if not (set(g1) & set(stage2["games"][cand])):
                    idx2_use = cand
                    break
            if idx2_use is None:
                continue
            k2 = idx2_use
            all_a = np.concatenate([stage1["asks"][i], stage2["asks"][k2]])
            all_y = np.concatenate([stage1["hits"][i], stage2["hits"][k2]])
            all_pm = np.concatenate([stage1["pm"][i], stage2["pm"][k2]])
            all_g = np.concatenate([g1, stage2["games"][k2]])
            if len(set(all_g)) != total_K:
                continue
            A0.append(all_a)
            Y.append(all_y)
            PM.append(all_pm)
            DT.append(dt)
            GG.append(g1[0])
            A1.append(stage1["asks"][i])
            A2.append(stage2["asks"][k2])
        return {"a0_all": np.vstack(A0), "a0_1": np.vstack(A1), "a0_2": np.vstack(A2),
                "y_all": np.vstack(Y).astype(int), "pm_all": np.vstack(PM),
                "date": np.asarray(DT, dtype=object), "gid": np.asarray(GG, dtype=object),
                "K1": K1, "Ktot": total_K}

    paths = {"2x2": assemble(start1, 2, 4), "3x2": assemble(start3, 3, 5)}
    out = {}
    for regime in REGIMES:
        for pname, p in paths.items():
            if p is None or len(p["date"]) == 0:
                continue
            m1 = mark(regime, p["K1"], beta)
            m2 = mark(regime, 2, beta)
            mall = mark(regime, p["Ktot"], beta)
            a1 = np.clip(np.prod(p["a0_1"], axis=1) / m1, 1e-6, 0.999999)
            a2 = np.clip(np.prod(p["a0_2"], axis=1) / m2, 1e-6, 0.999999)
            aall = np.clip(np.prod(p["a0_all"], axis=1) / mall, 1e-6, 0.999999)
            f1, f2, fall = fee_vec(a1), fee_vec(a2), fee_vec(aall)
            c_roll = np.clip((a1 + f1) * (a2 + f2), 1e-6, 0.999999)
            c_single = np.clip(aall + fall, 1e-6, 0.999999)
            y1 = np.all(p["y_all"][:, :p["K1"]] == 1, axis=1).astype(int)
            y2 = np.all(p["y_all"][:, p["K1"]:] == 1, axis=1).astype(int)
            yall = np.all(p["y_all"] == 1, axis=1).astype(int)
            yroll = (y1 * y2).astype(int)
            pm_all = np.clip(np.prod(p["pm_all"], axis=1), 1e-6, 0.999999)
            base = {"date": p["date"], "gid": fold_name + ":" + pd.Series(p["gid"]).astype(str).to_numpy(),
                    "p_model": pm_all, "a0_all": np.prod(p["a0_all"], axis=1)}
            roll = {**base, "outcome": yroll, "c": c_roll}
            single = {**base, "outcome": yall, "c": c_single}
            out[(regime, "roll_2x2" if pname == "2x2" else "roll_3x2")] = roll
            out[(regime, "single_K4" if pname == "2x2" else "single_K5")] = single
    return out


def summarize(d, label):
    y = d["outcome"].astype(float)
    c = d["c"].astype(float)
    profit = y - c
    roi_contract = float(profit.sum() / c.sum())
    roi_equal = float(np.mean(profit / c))
    return {"label": label, "n": int(len(y)), "hit_rate": float(y.mean()),
            "roi_contract": roi_contract, "roi_equal_capital": roi_equal,
            "mean_cost": float(c.mean()), "mean_profit": float(profit.mean())}


# ---------------------------------------------------------------------------------------------
# Driver
# ---------------------------------------------------------------------------------------------
def main():
    rfq, beta = rfq_curve()
    log("rebuilding FBQ-134 approvals (walk-forward)")
    folds, meta_info, fdata = fbq134.rebuild_approvals()
    log("approvals rebuilt; thresholds", meta_info["F1_threshold"], meta_info["F2_threshold"])

    config = {"pre_registration": "fbq148_preregistration.md", "seed": SEED, "boot": B_BOOT,
              "n_per_date": N_PER_DATE, "regimes": REGIMES, "arches": ARCHES, "stakes": STAKES,
              "approval_threshold_F1": meta_info["F1_threshold"], "approval_threshold_F2": meta_info["F2_threshold"],
              "folds": {k: {kk: vv for kk, vv in v.items() if kk != "tickets"} for k, v in folds.items()}}

    all_tickets = {}
    for fi, fn in enumerate(["F1", "F2"]):
        pool = folds[fn]["tickets"]
        pool = pool[pool.approved.astype(bool)].reset_index(drop=True)
        log(fn, "approved legs", len(pool))
        built = build_paths(fn, pool, beta, SEED + 10000 * (fi + 1))
        if built is None:
            log(fn, "BUILD FAILED")
            continue
        for key, d in built.items():
            all_tickets[(fi, key)] = d
        log(fn, "tickets per key", {str(k[1]): len(v["outcome"]) for k, v in all_tickets.items() if k[0] == fi})

    windows = {"F1": [0], "F2": [1], "pooled": [0, 1]}
    results = {"per_window": {}, "deltas": [], "breakeven": None, "config": clean(config)}
    eval_variants = []
    headline_rows = None

    for wname, fis in windows.items():
        results["per_window"][wname] = {}
        for regime in REGIMES:
            for arch in ARCHES:
                pieces = [all_tickets[(fi, (regime, arch))] for fi in fis if (fi, (regime, arch)) in all_tickets]
                if not pieces:
                    continue
                d = {k: np.concatenate([p[k] for p in pieces]) for k in ("outcome", "c", "date", "gid", "p_model")}
                sm = summarize(d, "%s/%s/%s" % (wname, regime, arch))
                kind = "roll" if arch.startswith("roll") else "single"
                sm["roi_contract_ci_game"] = boot_cluster(d["outcome"] - d["c"], d["c"], d["gid"], B_BOOT, SEED + 1)["ci95"]
                sm["roi_contract_ci_date"] = boot_cluster(d["outcome"] - d["c"], d["c"], d["date"], B_BOOT, SEED + 2)["ci95"]
                pg = boot_cluster(d["outcome"] - d["c"], d["c"], d["gid"], B_BOOT, SEED + 1)
                pd_ = boot_cluster(d["outcome"] - d["c"], d["c"], d["date"], B_BOOT, SEED + 2)
                sm["p_le0_game"], sm["p_le0_date"] = pg["p_le0"], pd_["p_le0"]
                sm["roi_equal_ci_game"] = boot_cluster(d["outcome"] - d["c"], d["c"], d["gid"], B_BOOT, SEED + 3, kind="mean")["ci95"]
                sm["roi_equal_ci_date"] = boot_cluster(d["outcome"] - d["c"], d["c"], d["date"], B_BOOT, SEED + 4, kind="mean")["ci95"]
                pf = {dt: (d["outcome"][d["date"] == dt] / d["c"][d["date"] == dt] - 1.0) for dt in np.unique(d["date"])}
                sm["wealth_flat"] = wealth_paths(pf, B_BOOT, SEED + 5, "flat_$1")
                sm["wealth_kelly25"] = wealth_paths(pf, B_BOOT, SEED + 6, "kelly25")
                results["per_window"][wname]["%s|%s" % (regime, arch)] = sm

                vname = "%s_%s_%s" % (wname.lower(), arch, regime.lower())
                pred_path = os.path.join(PRED_DIR, vname + ".csv")
                out = pd.DataFrame({"outcome": d["outcome"], "date": d["date"], "gid": d["gid"],
                                    "p_market": np.clip(d["c"], 1e-6, 0.999999),
                                    "p_model": np.clip(d["p_model"], 1e-6, 0.999999),
                                    "fee_type": "maker", "split": "test"})
                out.to_csv(pred_path, index=False)
                if wname == "pooled" and regime == "RFQ_REL" and arch == "roll_2x2":
                    headline_rows = out.copy()
                    headline_sm = sm
                eval_variants.append((vname, pred_path, sm, regime == "RFQ_ABS"))

        # paired deltas (ZERO, RFQ_REL only)
        for regime in ["ZERO", "RFQ_REL"]:
            for rollarch, singlearch in (("roll_2x2", "single_K4"), ("roll_3x2", "single_K5")):
                rs = [all_tickets[(fi, (regime, rollarch))] for fi in fis if (fi, (regime, rollarch)) in all_tickets]
                ss = [all_tickets[(fi, (regime, singlearch))] for fi in fis if (fi, (regime, singlearch)) in all_tickets]
                if not rs or not ss:
                    continue
                r = {k: np.concatenate([x[k] for x in rs]) for k in ("outcome", "c", "date", "gid")}
                s = {k: np.concatenate([x[k] for x in ss]) for k in ("outcome", "c", "date", "gid")}
                rp, sp = r["outcome"] - r["c"], s["outcome"] - s["c"]
                delta = float(rp.sum() / r["c"].sum() - sp.sum() / s["c"].sum())
                g = boot_cluster(rp, r["c"], r["gid"], B_BOOT, SEED + 11, sp, s["c"])
                dt = boot_cluster(rp, r["c"], r["date"], B_BOOT, SEED + 12, sp, s["c"])
                results["deltas"].append({"window": wname, "regime": regime, "pair": rollarch + "-" + singlearch,
                                          "delta_roi_contract": delta, "game": g, "date": dt,
                                          "p_used": max(g["p_le0"], dt["p_le0"]), "sensitivity": False})

    # multiplicity over 48 registered tests: 36 ROI (incl RFQ_ABS as sensitivity excluded) + 12 delta
    tests = []
    for wname in windows:
        for regime in REGIMES:
            for arch in ARCHES:
                sm = results["per_window"][wname].get("%s|%s" % (regime, arch))
                if sm is None:
                    continue
                tests.append({"test": "roi", "window": wname, "regime": regime, "arch": arch,
                              "p": max(sm["p_le0_game"], sm["p_le0_date"]), "sensitivity": regime == "RFQ_ABS"})
    tests += [{"test": "delta", "window": x["window"], "regime": x["regime"], "arch": x["pair"],
               "p": x["p_used"], "sensitivity": False} for x in results["deltas"]]
    mult = fbq134.bh_holm([t for t in tests if not t["sensitivity"]])
    sens_mult = fbq134.bh_holm([t for t in tests if t["sensitivity"]])
    for t, q in zip([t for t in tests if not t["sensitivity"]], mult):
        t.update({k: q[k] for k in ("q_bh", "p_holm", "sig_bh_0_05", "sig_holm_0_05")})
    for t, q in zip([t for t in tests if t["sensitivity"]], sens_mult):
        t.update({k: q[k] for k in ("q_bh", "p_holm")})
    results["multiplicity"] = {"n_tests_primary": len(mult), "n_tests_sensitivity": len(sens_mult),
                               "min_q_bh": min(t["q_bh"] for t in mult), "min_p_holm": min(t["p_holm"] for t in mult),
                               "n_bh_sig": sum(1 for t in mult if t["sig_bh_0_05"]), "tests": tests}
    results["rfq_curve"] = rfq

    # breakeven per-extra-leg markup on pooled RFQ_REL roll_2x2 vs single_K4
    be = []
    base_roll = results["per_window"]["pooled"]["RFQ_REL|roll_2x2"]["roi_contract"]
    for b1 in np.arange(-0.50, 0.01, 0.05):
        vals = []
        for fi in (0, 1):
            d = all_tickets[(fi, ("RFQ_REL", "roll_2x2"))]
            a0 = d["a0_all"]
            m = math.exp(b1 * math.log(4.0 / 2.0))
            a = np.clip(a0 / m, 1e-6, 0.999999)
            c = np.clip(a + fee_vec(a), 1e-6, 0.999999)
            vals.append((d["outcome"], c))
        y = np.concatenate([v[0] for v in vals]).astype(float)
        c = np.concatenate([v[1] for v in vals])
        roi = float((y - c).sum() / c.sum())
        be.append({"b1": float(round(b1, 4)), "single_K4_roi": roi, "roll_roi": base_roll, "delta": roi - base_roll})
    breakeven_b1 = None
    for i in range(1, len(be)):
        d0, d1 = be[i - 1]["delta"], be[i]["delta"]
        if d0 <= 0 and d1 > 0 and d0 != d1:
            breakeven_b1 = be[i - 1]["b1"] + (be[i]["b1"] - be[i - 1]["b1"]) * (-d0) / (d1 - d0)
            break
    results["breakeven"] = {"grid": be, "observed_b1": rfq["b_log_n_legs"],
                            "breakeven_b1": breakeven_b1,
                            "note": "delta = single_K4_roi - roll_2x2_roi; rollover wins when delta < 0"}

    # blinded forward sanity check (secondary, zero refit, executable asks)
    fwd = pd.read_parquet(os.path.join(HERE, "fs_parlay_forward_legs.parquet"))
    fwd = fwd[fwd.price_source.astype(str) == "kalshi_ask"].copy()
    fwd["date"] = fwd.date.astype(str).str.slice(0, 10)
    fwd = fwd[(fwd["date"] >= "2026-12-01") & (fwd["date"] <= "2026-12-16") &
              (fwd.sport.astype(str) == "NBA") & (~fwd["date"].isin(BAD_DATES))]
    fwd = fwd[np.isfinite(fwd.ask.to_numpy(float)) & (fwd.ask > 0) & (fwd.ask < 1) &
              np.isfinite(fwd.f_p_model.to_numpy(float)) & fwd.hit.notna()].copy()
    fwd_res = {}
    if len(fwd) >= 50:
        for K, name in ((2, "kalshi_ask_K2"), (4, "kalshi_ask_K4")):
            gen = draw_legs(fwd.rename(columns={"ask": "ask", "hit": "hit", "f_p_model": "p_lgb", "gid": "gid"}),
                            K, max(20, N_PER_DATE // 10), SEED + 990 + K)
            if gen is None:
                continue
            a = np.clip(np.prod(gen["asks"], axis=1), 1e-6, 0.999999)
            y = np.all(gen["hits"] == 1, axis=1).astype(int)
            c = np.clip(a + fee_vec(a), 1e-6, 0.999999)
            sm = {"n": int(len(y)), "hit_rate": float(y.mean()), "roi_contract": float((y - c).sum() / c.sum()),
                  "roi_equal_capital": float(np.mean((y - c) / c)), "mean_ask": float(a.mean()),
                  "price_source": "kalshi_ask (executable)", "dates": int(len(np.unique(gen["dates"])))}
            fwd_res[name] = sm
            pp = os.path.join(PRED_DIR, "fwd_" + name + ".csv")
            pd.DataFrame({"outcome": y, "date": gen["dates"], "gid": gen["dates"],
                          "p_market": c, "p_model": np.prod(gen["pm"], axis=1), "split": "test"}).to_csv(pp, index=False)
    results["dec2026_forward"] = {"n_legs": int(len(fwd)), "n_dates": int(fwd.date.nunique()),
                                  "results": fwd_res, "gate": "secondary sanity check only; never a pass/fail gate"}

    # frozen evaluator for every registered variant
    log("running frozen evaluator for %d variants" % len(eval_variants))
    eval_summaries = {}
    for vname, pred_path, sm, is_sens in eval_variants:
        out_path = os.path.join(EVAL_DIR, vname + ".json")
        cmd = [sys.executable, os.path.join(HERE, "frozen_evaluator.py"), "eval", "--preds", pred_path,
               "--study-id", "FBQ-148", "--variant-id", vname,
               "--status", "discard" if is_sens else "keep", "--bootstrap", str(B_BOOT), "--out", out_path]
        p = subprocess.run(cmd, capture_output=True, text=True)
        try:
            ev = json.loads(p.stdout)
        except Exception:
            ev = {"error": p.stdout[:300] + p.stderr[:300]}
        eval_summaries[vname] = {"returncode": p.returncode,
                                 "roi_post_fee": ev.get("metrics", {}).get("roi_post_fee"),
                                 "n": ev.get("metrics", {}).get("n"),
                                 "p_value": ev.get("metrics", {}).get("p_value_roi_post_fee_le0")}
    results["frozen_evaluator"] = eval_summaries

    # headline preds + claims + blind recompute
    headline_rows.to_csv(OUT_PREDS, index=False)
    hm = eval_summaries.get("pooled_roll_2x2_rfq_rel", {})
    claims = {"headline": {"n": int(len(headline_rows)), "n_test": int(len(headline_rows)),
                           "hit_rate": float(headline_rows.outcome.mean()),
                           "roi_post_fee": hm.get("roi_post_fee"), "roi": hm.get("roi_post_fee"),
                           "roi_contract": headline_sm["roi_contract"],
                           "train_seasons": ["2023-24", "2024-25"], "test_season": "2025-26",
                           "n_train": 49968}}
    with open(CLAIMS, "w") as fh:
        json.dump(clean(claims), fh, indent=2)
    cmd = [sys.executable, os.path.join(HERE, "blind_recompute.py"), "--preds", OUT_PREDS,
           "--claimed", CLAIMS, "--claims-path", "headline", "--bootstrap", str(B_BOOT), "--json"]
    p = subprocess.run(cmd, capture_output=True, text=True)
    try:
        blind = json.loads(p.stdout)
    except Exception:
        blind = {"result": "PROMOTE_BLOCKED", "raw": p.stdout[:500] + p.stderr[:500]}
    with open(BLIND_OUT, "w") as fh:
        json.dump(clean(blind), fh, indent=2)
    log("blind recompute", blind.get("result"))

    results["blind_recompute"] = {"result": blind.get("result"), "n_recomputed": blind.get("n_recomputed"),
                                  "blocks": blind.get("blocks")}
    verdict = "NO EDGE"
    if (headline_sm["roi_contract"] > 0 and
            all(x > 0 for x in headline_sm["roi_contract_ci_game"] + headline_sm["roi_contract_ci_date"]) and
            len(headline_rows) >= 50 and blind.get("result") == "PROMOTE_OK"):
        verdict = "EDGE"
    results["verdict"] = verdict
    results["data"] = fdata
    results["meta_info"] = clean(meta_info)
    results["artifacts"] = {"report": "research/freebuff_runs/" + STEM + ".md",
                            "json": "research/freebuff_runs/" + STEM + ".json",
                            "preds": "research/freebuff_runs/" + STEM + "_preds.csv",
                            "code": "research/freebuff_runs/" + STEM + ".py",
                            "work": "research/freebuff_runs/fbq148_work"}
    with open(OUT_JSON, "w") as fh:
        json.dump(clean(results), fh, indent=2, allow_nan=False)
    log("wrote", OUT_JSON)
    LOGH.close()


if __name__ == "__main__":
    main()
