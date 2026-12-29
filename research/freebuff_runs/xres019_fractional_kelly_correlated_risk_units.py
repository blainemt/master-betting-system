#!/usr/bin/env python3
"""XRES-019: fractional Kelly sizing with same-game correlated legs treated as one risk unit.

Research only. Reads derived parquet/csv files; no SQLite is opened; writes only under
research/freebuff_runs/. No bets, no trading APIs.

Streams
  PRIMARY  NBA player-prop legs (fs_parlay_legs, price_source=consensus_main = PROXY asks).
           Walk-forward LightGBM (fixed hyperparameters, no tuning on test seasons):
             F1 train 2023-24 -> test 2024-25
             F2 train 2023-24..2024-25 -> test 2025-26
  SECONDARY NCAAB game legs (fs_parlay_legs, book_game_contract = PROXY asks) using the
           producer-supplied f_p_model (zero refit; provenance NOT verified by this study).
  FORWARD  fs_parlay_forward_legs (price_source=kalshi_ask, real asks) with f_p_model, zero refit,
           sanity check only (2026-27 YTD file; rows dated 2026-11-28/29 excluded).

Sizing rules on the fee-adjusted cost c = a + ceil(7*a*(1-a))/100 (per $1 contract):
  flat $1 per qualifying leg | Kelly f = (p-c)/(1-c) times {1, 1/2, 1/4}
  grouped: all legs of one (date, gid) share one risk unit -> total fraction capped at the largest
  single-leg fraction (flat grouped: $1 per game split across its legs).
Bankroll: B0 = 1000 USD per season; pooled path chains the two NBA test seasons.
Ruin: bankroll <= 50% of B0 at any point.
Uncertainty: 1000 game-cluster and 1000 date-cluster bootstrap path resamples, common random
numbers across policies (paired differences).
"""
import json
import math
import os
import subprocess
import sys
import time

import lightgbm as lgb
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
PREFIX = "xres019_fractional_kelly_correlated_risk_units"
WORK = os.path.join(HERE, "xres019_work")
EVAL_DIR = os.path.join(HERE, "xres019_eval")
B0 = 1000.0
RUIN_FRAC = 0.5
N_BOOT = 1000
SEED = 19
EXCL_DATES = {"2026-11-28", "2026-11-29"}
KFRACS = [("full", 1.0), ("half", 0.5), ("quarter", 0.25)]
rng_master = np.random.default_rng(SEED)


def fee(a):
    return np.ceil(np.round(7.0 * a * (1.0 - a), 9)) / 100.0


def cost(a):
    return a + fee(a)


# ----------------------------------------------------------------------------- data
def load_nba_model_stream():
    path = os.path.join(HERE, "fs_parlay_legs.parquet")
    df = pd.read_parquet(path, filters=[("sport", "==", "NBA"), ("price_source", "==", "consensus_main")])
    df = df[~df.date.isin(EXCL_DATES)].copy()
    df["side_yes"] = (df.side == "YES").astype(np.int8)
    markets = sorted(df.market.unique())
    df["mkt_code"] = df.market.map({m: i for i, m in enumerate(markets)}).astype(np.int16)
    drop = {"f_p_model", "f_p_market"}
    feats = [c for c in df.columns if c.startswith("f_") and c not in drop]
    feats += ["side_yes", "mkt_code", "line", "alt_dist", "ask"]
    df["hit"] = df.hit.astype(np.int8)
    return df, feats


def load_zero_refit_streams():
    path = os.path.join(HERE, "fs_parlay_legs.parquet")
    d = pd.read_parquet(path, columns=["sport", "season", "date", "gid", "market", "side", "ask", "hit",
                                       "price_source", "f_p_model"])
    d = d[d.sport.eq("NCAAB") & d.f_p_model.notna() & ~d.date.isin(EXCL_DATES)].copy()
    d["p"] = d.f_p_model.astype(float)
    d["ask"] = d.ask.astype(float)
    d["stream"] = "NCAAB_producer_f_p_model"
    d["price_label"] = "proxy:book_game_contract"
    fw = pd.read_parquet(os.path.join(HERE, "fs_parlay_forward_legs.parquet"))
    fw = fw[fw.f_p_model.notna() & ~fw.date.isin(EXCL_DATES)].copy()
    fw["p"] = fw.f_p_model.astype(float)
    fw["ask"] = fw.ask.astype(float)
    fw["stream"] = "FORWARD_kalshi"
    fw["price_label"] = "real:kalshi_ask"
    fw["season"] = "2026-27"
    fw["market"] = fw.market.astype(str)
    return d, fw


# ----------------------------------------------------------------------------- model
def fit_predict(train, test, feats):
    m = lgb.LGBMClassifier(n_estimators=300, learning_rate=0.03, num_leaves=31, min_child_samples=200,
                           subsample=0.8, subsample_freq=1, colsample_bytree=0.8, reg_lambda=1.0,
                           random_state=SEED, verbose=-1, n_jobs=4)
    m.fit(train[feats], train.hit)
    imp = pd.Series(m.booster_.feature_importance("gain"), index=feats).sort_values(ascending=False)
    return m.predict_proba(test[feats])[:, 1], imp


# ----------------------------------------------------------------------------- sizing
def prep_slice(sl):
    sl = sl.sort_values(["date", "gid"]).reset_index(drop=True)
    sl["c"] = cost(sl.ask.values)
    sl["qual"] = ((sl.p.values - sl.c.values) > 0) & (sl.c.values < 1.0)
    sl["gkey"] = sl.date + "|" + sl.gid.astype(str)
    codes, uniq = pd.factorize(sl.gkey, sort=False)
    sl["gcode"] = codes
    return sl, len(uniq)


def policy_arrays(sl, G, frac, grouped):
    """Return group-level array: fraction-return U (frac policies) or dollar profit P (flat)."""
    c = sl.c.values
    p = sl.p.values
    hit = sl.hit.values
    qual = sl.qual.values
    codes = sl.gcode.values
    pnl = np.where(hit == 1, (1 - c) / c, -1.0)
    if frac is None:  # flat $1
        if grouped:
            n = np.bincount(codes, weights=qual.astype(float), minlength=G)
            s = np.where(qual, 1.0 / np.maximum(n[codes], 1), 0.0)
        else:
            s = qual.astype(float)
        return np.bincount(codes, weights=s * pnl, minlength=G), "dollar"
    f = np.where(qual, (p - c) / (1 - c), 0.0) * frac
    if grouped:
        F = np.bincount(codes, weights=f, minlength=G)
        M = np.zeros(G)
        np.maximum.at(M, codes, f)
        scale = np.where(F > M, M / np.where(F > 0, F, 1.0), 1.0)
        f = f * scale[codes]
    return np.bincount(codes, weights=f * pnl, minlength=G), "frac"


def path_metrics(seq, kind):
    if kind == "frac":
        cum = np.cumsum(np.log(np.maximum(1.0 + seq, 1e-12)))
        Bt = B0 * np.exp(cum)
    else:
        Bt = B0 + np.cumsum(seq)
        Bt = np.maximum(Bt, 0.0)
    peak = np.maximum.accumulate(np.concatenate([[B0], Bt]))[1:]
    dd = float(np.max(peak - Bt))
    term = float(Bt[-1])
    logg = math.log(max(term, 1e-9) / B0)
    ruin = bool(np.any(Bt <= RUIN_FRAC * B0))
    return term, dd, logg, ruin


def cluster_index_sets(sl, G, rng, n):
    """Game-cluster draws (resample groups) and date-cluster draws (resample dates), both chronological."""
    game = [np.sort(rng.integers(0, G, G)) for _ in range(n)]
    gdate = sl.groupby("gcode").date.first().reindex(range(G)).values
    udates = pd.unique(gdate)
    date_groups = {d: np.where(gdate == d)[0] for d in udates}
    date = []
    for _ in range(n):
        picks = np.sort(rng.integers(0, len(udates), len(udates)))
        date.append(np.concatenate([date_groups[udates[k]] for k in picks]))
    return game, date


def roi_block(sl):
    """Fee-adjusted ROI on qualifying legs: sum(y-c)/sum(c) with c = ask+fee."""
    q = sl[sl.qual]
    return q


# ----------------------------------------------------------------------------- run one stream set
POLICIES = [("flat", None, False), ("flat", None, True)]
for _nm, _f in KFRACS:
    POLICIES += [(_nm, _f, False), (_nm, _f, True)]


def pol_name(nm, grouped):
    return f"{nm}_{'grouped' if grouped else 'ungrouped'}"


def analyse_slice(label, sl, rng):
    sl, G = prep_slice(sl)
    out = {"slice": label, "n_legs": int(len(sl)), "n_qual": int(sl.qual.sum()), "n_groups": int(G),
           "n_qual_groups": int(sl[sl.qual].gcode.nunique())}
    q = sl[sl.qual]
    y = q.hit.values.astype(float)
    c = q.c.values
    a = q.ask.values
    if len(q):
        out["roi_post_fee"] = float(np.sum(y - c) / np.sum(c))
        out["hit_rate"] = float(y.mean())
        out["mean_p_model"] = float(q.p.mean())
        out["mean_cost"] = float(c.mean())
        out["mean_ask"] = float(a.mean())
        out["fee_mean_per_contract"] = float(fee(a).mean())
    arrays = {}
    for nm, f, g in POLICIES:
        arr, kind = policy_arrays(sl, G, f, g)
        arrays[pol_name(nm, g)] = (arr, kind)
    real = {}
    for k, (arr, kind) in arrays.items():
        term, dd, logg, ruin = path_metrics(arr, kind)
        real[k] = {"terminal": term, "log_growth": logg, "max_dd": dd, "ruin": ruin,
                   "pnl": float(term - B0)}
    out["realized"] = real
    game_sets, date_sets = cluster_index_sets(sl, G, rng, N_BOOT)
    boot = {"game": {}, "date": {}}
    for kind_name, sets in (("game", game_sets), ("date", date_sets)):
        for k, (arr, kind) in arrays.items():
            rows = np.array([path_metrics(arr[idx], kind) for idx in sets])
            boot[kind_name][k] = rows  # columns: term, dd, logg, ruin
    # bootstrap CIs for headline metrics + ROI cluster bootstrap
    ci = {}
    for kind_name in ("game", "date"):
        for k in arrays:
            r = boot[kind_name][k]
            for j, nm in enumerate(["terminal", "max_dd", "log_growth", "ruin_prob"]):
                col = r[:, j].astype(float)
                ci.setdefault(k, {}).setdefault(nm, {})[kind_name] = [
                    float(np.percentile(col, 2.5)), float(np.percentile(col, 97.5))]
    out["ci"] = ci
    out["ruin_prob_boot"] = {}
    out["terminal_boot_mean"] = {}
    for k in arrays:
        out["ruin_prob_boot"][k] = {kn: float(np.mean(boot[kn][k][:, 3].astype(float))) for kn in ("game", "date")}
        out["terminal_boot_mean"][k] = {kn: float(np.mean(boot[kn][k][:, 0].astype(float))) for kn in ("game", "date")}
    # paired differences vs flat baseline (same grouping) and grouping effects
    tests = []
    pairs = []
    for nm, f in KFRACS:
        for g in (False, True):
            pairs.append((pol_name(nm, g), pol_name("flat", g), f"{nm} vs flat ({'grp' if g else 'ungrp'})"))
        pairs.append((pol_name(nm, True), pol_name(nm, False), f"{nm} grouped vs ungrouped"))
    pairs.append((pol_name("flat", True), pol_name("flat", False), "flat grouped vs ungrouped"))
    for pol, base, desc in pairs:
        for kind_name in ("game", "date"):
            A = boot[kind_name][pol].astype(float)
            Bm = boot[kind_name][base].astype(float)
            d_log = A[:, 2] - Bm[:, 2]
            d_dd = A[:, 1] - Bm[:, 1]
            tests.append({"slice": label, "contrast": desc, "cluster": kind_name, "metric": "log_growth",
                          "policy": pol, "baseline": base, "diff_mean": float(d_log.mean()),
                          "diff_ci": [float(np.percentile(d_log, 2.5)), float(np.percentile(d_log, 97.5))],
                          "p_one_sided": float(np.mean(d_log <= 0)), "better_if": "higher"})
            tests.append({"slice": label, "contrast": desc, "cluster": kind_name, "metric": "max_dd",
                          "policy": pol, "baseline": base, "diff_mean": float(d_dd.mean()),
                          "diff_ci": [float(np.percentile(d_dd, 2.5)), float(np.percentile(d_dd, 97.5))],
                          "p_one_sided": float(np.mean(d_dd >= 0)), "better_if": "lower"})
    out["tests"] = tests
    # ROI cluster bootstrap (fee-adjusted, qualifying legs)
    roi = {}
    hit_ci = {}
    if len(q):
        qg = q.gcode.values
        qdc, qd_uniq = pd.factorize(q.date.values, sort=False)
        nd = len(qd_uniq)
        for kind_name in ("game", "date"):
            vals = np.empty(N_BOOT)
            hvals = np.empty(N_BOOT)
            for b in range(N_BOOT):
                if kind_name == "game":
                    ch = rng.integers(0, G, G)
                    w = np.bincount(ch, minlength=G)[qg].astype(float)
                else:
                    pick = rng.integers(0, nd, nd)
                    w = np.bincount(pick, minlength=nd)[qdc].astype(float)
                num = np.sum(w * (y - c))
                den = np.sum(w * c)
                vals[b] = num / den if den > 0 else np.nan
                hvals[b] = np.sum(w * y) / np.sum(w) if np.sum(w) > 0 else np.nan
            roi[kind_name] = [float(np.nanpercentile(vals, 2.5)), float(np.nanpercentile(vals, 97.5))]
            hit_ci[kind_name] = [float(np.nanpercentile(hvals, 2.5)), float(np.nanpercentile(hvals, 97.5))]
    out["roi_ci"] = roi
    out["hit_ci"] = hit_ci
    # stake totals per policy (realized sizing): stakes proportional to Kelly, and count of groups
    return out, sl, arrays


def write_preds(sl, label, path_all):
    q = sl[sl.qual].copy()
    rows = pd.DataFrame({"outcome": q.hit.astype(int), "date": q.date, "gid": q.gid.astype(str),
                         "p_market": q.ask.round(6), "p_model": q.p.round(6),
                         "slice": label, "stream": q.stream, "price_label": q.price_label,
                         "split": "test"})
    return rows


def main():
    t0 = time.time()
    os.makedirs(WORK, exist_ok=True)
    os.makedirs(EVAL_DIR, exist_ok=True)
    nba, feats = load_nba_model_stream()
    nba["season"] = nba.season.astype(str)
    print("NBA rows", len(nba), "feats", len(feats), flush=True)
    folds = [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")]
    slices = {}
    fold_info = []
    imp_store = {}
    all_legs = []
    for fname, train_seasons, test_season in folds:
        tr = nba[nba.season.isin(train_seasons)]
        te = nba[nba.season.eq(test_season)].copy()
        overlap = set(tr.gid.astype(str)) & set(te.gid.astype(str))
        assert not overlap, f"gid overlap {len(overlap)}"
        assert tr.date.max() < te.date.min(), "lookahead"
        p, imp = fit_predict(tr, te, feats)
        imp_store[fname] = {k: float(v) for k, v in imp.head(10).items()}
        te["p"] = p
        te["stream"] = "NBA_walkforward_lgbm"
        te["price_label"] = "proxy:consensus_main"
        te["split"] = "test"
        brier_model = float(np.mean((p - te.hit) ** 2))
        brier_ask = float(np.mean((te.ask.values - te.hit) ** 2))
        fold_info.append({"fold": fname, "train_seasons": train_seasons, "test_season": test_season,
                          "n_train": int(len(tr)), "n_test": int(len(te)),
                          "n_train_gids": int(tr.gid.nunique()), "n_test_gids": int(te.gid.nunique()),
                          "gid_overlap": 0, "brier_model": brier_model, "brier_ask_proxy": brier_ask,
                          "top_gain_features": imp_store[fname]})
        slices[f"NBA_{test_season}"] = te
    nb_pool = pd.concat([slices["NBA_2024-25"], slices["NBA_2025-26"]])
    slices["NBA_pooled"] = nb_pool
    ncaab, fwd = load_zero_refit_streams()
    slices["NCAAB_2024-25"] = ncaab[ncaab.season.eq("2024-25")]
    slices["NCAAB_2025-26"] = ncaab[ncaab.season.eq("2025-26")]
    slices["NCAAB_pooled"] = pd.concat([slices["NCAAB_2024-25"], slices["NCAAB_2025-26"]])
    slices["FWD_2026-27_kalshi"] = fwd
    print("slices built", {k: len(v) for k, v in slices.items()}, round(time.time() - t0, 1), flush=True)

    rng = np.random.default_rng(SEED)
    results = {}
    for label in ["NBA_2024-25", "NBA_2025-26", "NBA_pooled", "NCAAB_2024-25", "NCAAB_2025-26",
                  "NCAAB_pooled", "FWD_2026-27_kalshi"]:
        sl_raw = slices[label]
        cols = ["date", "gid", "ask", "p", "hit", "stream", "price_label", "market", "season"]
        sl_raw = sl_raw[cols].copy()
        sl_raw["gid"] = sl_raw.gid.astype(str)
        out, sl, _ = analyse_slice(label, sl_raw, rng)
        results[label] = out
        print(label, "qual", out["n_qual"], "groups", out["n_groups"], round(time.time() - t0, 1), flush=True)
        rows = write_preds(sl, label, None)
        rows.to_csv(os.path.join(WORK, f"{label}.csv"), index=False)
    return results, fold_info, imp_store, slices, fwd, t0


def bh_adjust(p):
    p = np.asarray(p, float)
    m = len(p)
    order = np.argsort(p)
    ranked = p[order] * m / (np.arange(m) + 1)
    q = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty(m)
    out[order] = np.minimum(q, 1.0)
    return out


def holm_adjust(p):
    p = np.asarray(p, float)
    m = len(p)
    order = np.argsort(p)
    adj = np.maximum.accumulate((m - np.arange(m)) * p[order])
    out = np.empty(m)
    out[order] = np.minimum(adj, 1.0)
    return out


def edge_bins(sl):
    q = sl[sl.qual].copy()
    q["edge"] = q.p - q.c
    bins = [0.0, 0.02, 0.05, 0.10, 1.0]
    labels = ["0-2c", "2-5c", "5-10c", "10c+"]
    q["bin"] = pd.cut(q.edge, bins=bins, labels=labels, right=False)
    res = {}
    for b, g in q.groupby("bin", observed=True):
        y = g.hit.values.astype(float)
        c = g.c.values
        res[str(b)] = {"n": int(len(g)), "roi_post_fee": float(np.sum(y - c) / np.sum(c)),
                       "mean_model_p": float(g.p.mean()), "hit_rate": float(y.mean()),
                       "mean_cost": float(c.mean())}
    return res


def finalize(results, fold_info, slices_raw):
    import shutil
    all_rows = []
    csv_for_eval = {}
    for label in results:
        src_csv = os.path.join(WORK, f"{label}.csv")
        csv_for_eval[label] = src_csv
        all_rows.append(pd.read_csv(src_csv, dtype={"gid": str}))
    combined = pd.concat(all_rows, ignore_index=True)
    combined_path = os.path.join(HERE, PREFIX + "_preds.csv")
    combined.to_csv(combined_path, index=False)
    os.makedirs(EVAL_DIR, exist_ok=True)
    evals = {}
    for label, path in csv_for_eval.items():
        out_json = os.path.join(EVAL_DIR, f"eval_{label}.json")
        cmd = [sys.executable, os.path.join(HERE, "frozen_evaluator.py"), "eval", "--preds", path,
               "--study-id", "XRES-019", "--variant-id", f"qual_{label}", "--family", "XRES-019_kelly_sizing",
               "--status", "keep", "--out", out_json]
        if os.path.exists(out_json):  # append-only log already has this row; do not re-log
            evals[label] = {"ok": True, "returncode": 0, "out": os.path.relpath(out_json, HERE),
                            "note": "reused existing evaluator output (no duplicate log row)"}
            continue
        r = subprocess.run(cmd, capture_output=True, text=True, cwd=HERE)
        ok = r.returncode == 0 and os.path.exists(out_json)
        evals[label] = {"ok": ok, "returncode": r.returncode, "out": os.path.relpath(out_json, HERE)}
        if not ok:
            evals[label]["stderr_tail"] = (r.stderr or "")[-400:]
    # blind recompute on headline slice
    head = "NBA_pooled"
    ev = {}
    if os.path.exists(os.path.join(EVAL_DIR, f"eval_{head}.json")):
        with open(os.path.join(EVAL_DIR, f"eval_{head}.json")) as f:
            ev = json.load(f)
    flat_ev = {}
    def walk(o, pref=""):
        if isinstance(o, dict):
            for k, v in o.items():
                walk(v, f"{pref}.{k}" if pref else k)
        elif isinstance(o, (int, float)) and not isinstance(o, bool):
            flat_ev[pref] = o
    walk(ev)
    claim_keys = ["n", "hit_rate", "roi_post_fee", "brier_model", "brier_market", "brier_skill_vs_market",
                  "log_loss", "ece_10bin"]
    claimed = {}
    for ck in claim_keys:
        for fk, fv in flat_ev.items():
            if fk == ck or fk.endswith("." + ck):
                claimed[ck] = fv
                break
    claimed_path = os.path.join(EVAL_DIR, f"claimed_{head}.json")
    with open(claimed_path, "w") as f:
        json.dump(claimed, f, indent=1)
    br = subprocess.run([sys.executable, os.path.join(HERE, "blind_recompute.py"), "--preds",
                         csv_for_eval[head], "--claimed", claimed_path, "--json"],
                        capture_output=True, text=True, cwd=HERE)
    blind = {"returncode": br.returncode, "stdout_tail": (br.stdout or "")[-1500:],
             "stderr_tail": (br.stderr or "")[-400:], "claimed": claimed}
    # multiplicity
    all_tests = []
    for label, v in results.items():
        all_tests += v["tests"]
    pvals = [t["p_one_sided"] for t in all_tests]
    pvals_c = [max(p, 1.0 / (N_BOOT + 1)) for p in pvals]
    bh = bh_adjust(pvals_c)
    holm = holm_adjust(pvals_c)
    for t, q_, h_ in zip(all_tests, bh, holm):
        t["p_one_sided"] = float(min(max(t["p_one_sided"], 1.0 / (N_BOOT + 1)), 1.0))
        t["q_bh"] = float(q_)
        t["p_holm"] = float(h_)
    n_tests = len(all_tests)
    n_bh05 = int(np.sum(bh <= 0.05))
    n_holm05 = int(np.sum(holm <= 0.05))
    headline = {}
    for label, v in results.items():
        headline[label] = {
            "n_qual_bets": v["n_qual"], "n_groups": v["n_groups"],
            "roi_post_fee": v.get("roi_post_fee"), "roi_ci_game": v["roi_ci"].get("game"),
            "roi_ci_date": v["roi_ci"].get("date"), "hit_rate": v.get("hit_rate"),
            "hit_ci_game": v["hit_ci"].get("game"), "hit_ci_date": v["hit_ci"].get("date"),
            "mean_model_p": v.get("mean_model_p"), "mean_cost": v.get("mean_cost"),
            "realized": v["realized"], "ci": v["ci"], "ruin_prob_boot": v["ruin_prob_boot"],
            "terminal_boot_mean": v["terminal_boot_mean"], "edge_bins": edge_bins(slices_raw[label]),
        }
    return {"combined_preds": os.path.relpath(combined_path, HERE), "evals": evals, "blind_recompute": blind,
            "n_tests": n_tests, "n_bh_q05": n_bh05, "n_holm_p05": n_holm05, "headline": headline,
            "folds": fold_info, "tests": all_tests}


def prepare_slices_raw():
    """Re-create the same qualifying-slice frames for edge diagnostics (read-only inputs)."""
    nba, feats = load_nba_model_stream()
    nba["season"] = nba.season.astype(str)
    raw = {}
    return raw


if __name__ == "__main__":
    t0 = time.time()
    results, fold_info, imp_store, slices, fwd, _ = main()
    slices_raw = {}
    for label in results:
        sl = slices[label][["date", "gid", "ask", "p", "hit"]].copy()
        sl["gid"] = sl.gid.astype(str)
        sl["stream"] = "x"
        sl["price_label"] = "x"
        sl["market"] = "x"
        sl["season"] = "x"
        slices_raw[label] = sl
    fin = finalize(results, fold_info, {k: prep_slice(v)[0] for k, v in slices_raw.items()})
    fin["results_by_slice_raw"] = {k: {kk: vv for kk, vv in v.items() if kk not in ("tests",)}
                                  for k, v in results.items()}
    with open(os.path.join(HERE, PREFIX + "_intermediate.json"), "w") as f:
        json.dump(fin, f, default=float, indent=1)
    print("done", round(time.time() - t0, 1), "tests", fin["n_tests"], "BH<=.05", fin["n_bh_q05"],
          "Holm<=.05", fin["n_holm_p05"])
