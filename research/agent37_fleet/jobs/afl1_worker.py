#!/usr/bin/env python3
"""AFL-1 Agent37 worker: full-season walk-forward calibration / edge / right-tail sweeps,
Kalshi combo-multiplier + RFQ fill haircut, Dabble graded legs and slip sims.

Contract: reads inputs from AGENT37_INPUT_DIR (afl1_inputs/), writes to AGENT37_OUTPUT_DIR.
Args: --family fs|scored|mlb|ncaaf|kalshi|dabble [--sport NBA|NFL|NHL|NCAAB] [--model M]
Core 6 sports only. Research only; no bets.
"""
import argparse, json, os, sys, time, math
from pathlib import Path
import numpy as np
import pandas as pd

T0 = time.time()
IN = Path(os.environ.get("AGENT37_INPUT_DIR", "."))
OUT = Path(os.environ.get("AGENT37_OUTPUT_DIR", "./afl1_out"))
OUT.mkdir(parents=True, exist_ok=True)
DATA = IN / "afl1_inputs" if (IN / "afl1_inputs").exists() else IN
CORE = {"NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"}
FEE = 0.07
EPS = 1e-6
B_BOOT = 1000
SEED = 20261226

FEATS = {
    "NBA": ["line", "f_mean", "f_sd", "f_min_mean", "f_min_sd", "f_pct_min24", "f_pct_min20", "f_prior_over",
            "f_rest_days", "f_b2b", "f_three_in_four", "f_travel", "f_tz", "f_opp_b2b", "f_pace", "f_dvp",
            "f_p_pf36", "f_blowout", "f_blowout_rate", "f_n_prior", "f_prior_miss", "alt_dist"],
    "NFL": ["line", "f_line_vs_modal", "f_ewm5_stat", "f_ewm5_usage", "f_target_share", "f_wopr", "f_route",
            "f_snap", "f_spread", "f_total", "f_implied", "f_abs_spread", "f_rest", "f_wind", "f_temp",
            "f_is_qb", "f_is_rb", "f_is_wr", "f_is_te", "alt_dist"],
    "NHL": ["line", "f_toi", "f_pp_toi", "f_pp_share", "f_shifts", "f_rate_prior", "f_rate_prior3", "f_toi_trend",
            "f_rest", "f_b2b", "f_backup", "f_opp_b2b", "f_close_ml", "f_close_tot", "f_team_gf10", "f_team_ga10",
            "f_opp_team_gf10", "f_opp_team_ga10", "alt_dist"],
    "NCAAB": ["line", "f_early", "f_min_games", "f_tempo", "f_pred_tempo", "f_neutral", "f_is_conf", "f_home_games",
              "f_away_games", "f_home_cont", "f_away_cont"],
}
SCHEDULE = {
    "NBA": [("2024-25", ["2023-24"]), ("2025-26", ["2023-24", "2024-25"])],
    "NFL": [("2024-25", ["2023-24"]), ("2025-26", ["2023-24", "2024-25"])],
    "NHL": [("2024-25", ["2023-24"]), ("2025-26", ["2023-24", "2024-25"])],
    "NCAAB": [("2025-26", ["2024-25"])],
}
FLOORS = [0.70, 0.75, 0.80, 0.85, 0.90]
EDGE_TAUS = [0.02, 0.04, 0.06]


def clip(p):
    return np.clip(np.asarray(p, float), EPS, 1 - EPS)


def logit(p):
    p = clip(p)
    return np.log(p / (1 - p))


def brier(y, p):
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2))


def logloss(y, p):
    p = clip(p); y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def ece(y, p, bins=10):
    y = np.asarray(y, float); p = np.asarray(p, float)
    if len(y) == 0:
        return float("nan")
    idx = np.clip((p * bins).astype(int), 0, bins - 1)
    e = 0.0
    for b in range(bins):
        m = idx == b
        if m.any():
            e += m.mean() * abs(y[m].mean() - p[m].mean())
    return float(e)


def fee(a):
    a = np.asarray(a, float)
    return FEE * a * (1 - a)


def cluster_boot(values_num, clusters, values_den=None, B=B_BOOT, seed=SEED):
    """Cluster bootstrap CI of sum(num)/sum(den) (den=None -> count)."""
    df = pd.DataFrame({"n": np.asarray(values_num, float), "c": np.asarray(clusters).astype(str)})
    df["d"] = 1.0 if values_den is None else np.asarray(values_den, float)
    g = df.groupby("c", sort=False)[["n", "d"]].sum()
    G = len(g)
    if G < 4:
        return (float("nan"), float("nan"))
    ns = g["n"].to_numpy(); ds = g["d"].to_numpy()
    rng = np.random.default_rng(seed)
    out = np.empty(B)
    for b in range(B):
        ix = rng.integers(0, G, G)
        dd = ds[ix].sum()
        out[b] = ns[ix].sum() / dd if dd != 0 else np.nan
    return (float(np.nanpercentile(out, 2.5)), float(np.nanpercentile(out, 97.5)))


def calib_slope(y, p):
    """Logistic recalibration slope/intercept of outcome on logit(p)."""
    try:
        from sklearn.linear_model import LogisticRegression
        X = logit(p).reshape(-1, 1)
        lr = LogisticRegression(C=1e6, max_iter=1000).fit(X, np.asarray(y, int))
        return float(lr.coef_[0][0]), float(lr.intercept_[0])
    except Exception:
        return (float("nan"), float("nan"))


def score_block(y, p, clusters, ref=None):
    y = np.asarray(y, float); p = np.asarray(p, float)
    ok = np.isfinite(p) & np.isfinite(y)
    y, p, c = y[ok], p[ok], np.asarray(clusters)[ok]
    r = {"n": int(len(y)), "n_clusters": int(pd.Series(c.astype(str)).nunique()),
         "hit": float(y.mean()) if len(y) else None, "mean_p": float(p.mean()) if len(y) else None,
         "brier": brier(y, p) if len(y) else None, "logloss": logloss(y, p) if len(y) else None,
         "ece10": ece(y, p) if len(y) else None}
    if len(y) >= 50:
        s, i = calib_slope(y, p)
        r["calib_slope"], r["calib_intercept"] = s, i
    if ref is not None and len(y):
        ref = np.asarray(ref, float)[ok]
        d = (p - y) ** 2 - (ref - y) ** 2
        lo, hi = cluster_boot(d, c)
        r["brier_diff_vs_ref"] = float(d.mean()); r["brier_diff_lo"] = lo; r["brier_diff_hi"] = hi
        dl = -(y * np.log(clip(p)) + (1 - y) * np.log(1 - clip(p))) + (y * np.log(clip(ref)) + (1 - y) * np.log(1 - clip(ref)))
        lo, hi = cluster_boot(dl, c)
        r["logloss_diff_vs_ref"] = float(dl.mean()); r["logloss_diff_lo"] = lo; r["logloss_diff_hi"] = hi
    return r


def strategy_rows(df, pcol, base, boot=True):
    """Right-tail floors and model-edge rules, $1-per-contract economics at ask incl. Kalshi-style fee."""
    rows = []
    p = df[pcol].to_numpy(float); a = df["ask"].to_numpy(float); y = df["hit"].to_numpy(float)
    g = df["gid"].astype(str).to_numpy()
    valid = np.isfinite(p) & np.isfinite(a) & np.isfinite(y)
    rules = [("floor_%.2f" % f, valid & (p >= f)) for f in FLOORS]
    rules += [("floor_%.2f_%s" % (f, s), valid & (p >= f) & (df["side"].to_numpy() == s)) for f in (0.75, 0.85) for s in ("YES", "NO")]
    ev = p - a - fee(a)
    rules += [("edge_ev_gt_%.2f" % t, valid & (ev > t)) for t in EDGE_TAUS]
    rules += [("all_legs", valid)]
    for name, m in rules:
        n = int(m.sum())
        row = dict(base); row.update({"rule": name, "pcol": pcol, "n": n, "n_games": int(pd.Series(g[m]).nunique()) if n else 0})
        if n:
            cost = a[m] + fee(a[m])
            pnl = y[m] - cost
            row.update({"hit": float(y[m].mean()), "mean_p": float(p[m].mean()), "mean_ask": float(a[m].mean()),
                        "calib_gap_hit_minus_p": float(y[m].mean() - p[m].mean()),
                        "pnl_per_contract_gross": float((y[m] - a[m]).mean()),
                        "pnl_per_contract_net": float(pnl.mean()),
                        "roi_net_pct": float(pnl.sum() / cost.sum() * 100.0)})
            if boot and n >= 20:
                lo, hi = cluster_boot(pnl, g[m], cost)
                row["roi_net_lo_pct"], row["roi_net_hi_pct"] = lo * 100.0, hi * 100.0
        rows.append(row)
    return rows


def reliability_rows(df, pcol, base):
    rows = []
    p = df[pcol].to_numpy(float); y = df["hit"].to_numpy(float); a = df["ask"].to_numpy(float)
    edges = np.arange(0, 1.0001, 0.1)
    for i in range(len(edges) - 1):
        m = np.isfinite(p) & (p >= edges[i]) & ((p < edges[i + 1]) if i < len(edges) - 2 else (p <= edges[i + 1]))
        if m.sum():
            r = dict(base); r.update({"pcol": pcol, "bin_lo": round(edges[i], 2), "bin_hi": round(edges[i + 1], 2), "n": int(m.sum()),
                                      "mean_p": float(p[m].mean()), "hit": float(y[m].mean()), "mean_ask": float(np.nanmean(a[m]))})
            rows.append(r)
    return rows


def design(df, sport, use_market):
    cols = [c for c in FEATS[sport] if c in df.columns]
    X = df[cols].astype(float).copy()
    X["side_yes"] = (df["side"].to_numpy() == "YES").astype(float)
    for mk in sorted(df["market"].astype(str).unique()):
        X["mk_" + mk] = (df["market"].astype(str).to_numpy() == mk).astype(float)
    if use_market:
        X["logit_fair"] = logit(df["fair"].to_numpy(float))
        X["logit_ask"] = logit(df["ask"].to_numpy(float))
    return X


def fit_predict(model, tr, te, sport):
    y = tr["hit"].to_numpy(int)
    if model in ("platt_fair", "platt_ask"):
        from sklearn.linear_model import LogisticRegression
        src = "fair" if model == "platt_fair" else "ask"
        lr = LogisticRegression(C=1e6, max_iter=1000).fit(logit(tr[src]).reshape(-1, 1), y)
        return lr.predict_proba(logit(te[src]).reshape(-1, 1))[:, 1]
    if model in ("iso_fair",):
        from sklearn.isotonic import IsotonicRegression
        ir = IsotonicRegression(out_of_bounds="clip", y_min=EPS, y_max=1 - EPS).fit(tr["fair"].to_numpy(float), y)
        return ir.predict(te["fair"].to_numpy(float))
    use_market = not model.endswith("_nomkt")
    Xtr = design(tr, sport, use_market); Xte = design(te, sport, use_market)
    Xte = Xte.reindex(columns=Xtr.columns, fill_value=0.0)
    if model.startswith("logit"):
        from sklearn.linear_model import LogisticRegression
        from sklearn.preprocessing import StandardScaler
        med = Xtr.median()
        A = Xtr.fillna(med).fillna(0.0); Bt = Xte.fillna(med).fillna(0.0)
        sc = StandardScaler().fit(A)
        lr = LogisticRegression(C=1.0, max_iter=2000).fit(sc.transform(A), y)
        return lr.predict_proba(sc.transform(Bt))[:, 1]
    if model.startswith("hgb"):
        from sklearn.ensemble import HistGradientBoostingClassifier
        cfg = {"hgb_s": dict(max_leaf_nodes=15, learning_rate=0.05, max_iter=300, min_samples_leaf=100, l2_regularization=1.0),
               "hgb_m": dict(max_leaf_nodes=31, learning_rate=0.05, max_iter=500, min_samples_leaf=50, l2_regularization=1.0),
               "hgb_l": dict(max_leaf_nodes=63, learning_rate=0.03, max_iter=800, min_samples_leaf=30, l2_regularization=0.5),
               "hgb_reg": dict(max_leaf_nodes=31, learning_rate=0.03, max_iter=600, min_samples_leaf=200, l2_regularization=10.0)}
        key = model.replace("_nomkt", "")
        clf = HistGradientBoostingClassifier(random_state=SEED, early_stopping=False, **cfg[key])
        clf.fit(Xtr.to_numpy(float), y)
        return clf.predict_proba(Xte.to_numpy(float))[:, 1]
    raise ValueError(model)


def run_fs(sport, model):
    d = pd.read_parquet(DATA / "fs_legs.parquet")
    d = d[d.sport == sport].copy()
    fwd = pd.read_parquet(DATA / "fs_forward.parquet")
    fwd = fwd[fwd.sport == sport].copy()
    res, strat, reli, fwd_rows, overlap = [], [], [], [], []
    preds_out = []
    fitted_models = ["fair", "ask", "platt_fair", "platt_ask", "iso_fair"] if model == "market_calib" else [model]
    for season, train_seasons in SCHEDULE[sport]:
        tr = d[d.season.isin(train_seasons)]; te = d[d.season == season].copy()
        ov = len(set(tr.gid.astype(str)) & set(te.gid.astype(str)))
        overlap.append({"sport": sport, "test_season": season, "train_seasons": train_seasons, "gid_overlap": ov,
                        "n_train": int(len(tr)), "n_test": int(len(te)), "n_train_games": int(tr.gid.nunique()), "n_test_games": int(te.gid.nunique())})
        assert ov == 0, "gid overlap between train and test"
        base = {"sport": sport, "model_family": model, "test_season": season, "train_seasons": "+".join(train_seasons)}
        for mname in fitted_models:
            t1 = time.time()
            if mname == "fair":
                te["p_" + mname] = te["fair"].to_numpy(float)
            elif mname == "ask":
                te["p_" + mname] = te["ask"].to_numpy(float)
            else:
                te["p_" + mname] = fit_predict(mname, tr, te, sport)
            r = dict(base); r["predictor"] = mname
            r.update(score_block(te["hit"], te["p_" + mname], te["gid"], ref=te["fair"]))
            r["fit_seconds"] = round(time.time() - t1, 2)
            for s in ("YES", "NO"):
                ms = (te.side == s).to_numpy()
                r["brier_" + s] = brier(te["hit"][ms], te["p_" + mname][ms]) if ms.any() else None
            res.append(r)
            strat += strategy_rows(te, "p_" + mname, dict(base, predictor=mname))
            reli += reliability_rows(te, "p_" + mname, dict(base, predictor=mname))
        keep = ["leg_id", "sport", "season", "gid", "market", "side", "ask", "fair", "hit"] + ["p_" + m for m in fitted_models]
        preds_out.append(te[keep])
        # secondary: 2026-27 forward sanity, trained on all historical seasons up to and including this test season
    if len(fwd):
        seasons_all = sorted(d.season.unique())
        tr = d[d.season.isin(seasons_all)]
        fw = fwd[fwd.ask.notna() & fwd.fair.notna() & fwd.hit.notna()].copy()
        base = {"sport": sport, "model_family": model, "test_season": "2026-27_fwd_secondary", "train_seasons": "+".join(seasons_all),
                "n_forward_rows_total": int(len(fwd)), "n_forward_rows_priced": int(len(fw))}
        fwd_models = [m for m in fitted_models if m in ("fair", "ask", "platt_fair", "platt_ask", "iso_fair")]
        if "f_p_model" in fw.columns and fw.f_p_model.notna().any() and model == "market_calib":
            fwd_models = fwd_models + ["f_p_model"]
        for mname in fwd_models:
            if mname == "fair":
                fw["p_" + mname] = fw["fair"].to_numpy(float)
            elif mname == "ask":
                fw["p_" + mname] = fw["ask"].to_numpy(float)
            elif mname == "f_p_model":
                fw["p_" + mname] = fw["f_p_model"].to_numpy(float)
            else:
                fw["p_" + mname] = fit_predict(mname, tr, fw, sport)
            r = dict(base); r["predictor"] = mname
            r.update(score_block(fw["hit"], fw["p_" + mname], fw["gid"], ref=fw["fair"]))
            fwd_rows.append(r)
            fwd_rows += [dict(x, kind="strategy") for x in strategy_rows(fw, "p_" + mname, dict(base, predictor=mname), boot=False)]
    pd.DataFrame(res).to_csv(OUT / "metrics.csv", index=False)
    pd.DataFrame(strat).to_csv(OUT / "strategies.csv", index=False)
    pd.DataFrame(reli).to_csv(OUT / "reliability.csv", index=False)
    pd.DataFrame(fwd_rows).to_csv(OUT / "forward_secondary.csv", index=False)
    pd.DataFrame(overlap).to_csv(OUT / "folds.csv", index=False)
    pd.concat(preds_out).to_parquet(OUT / "preds.parquet", index=False, compression="zstd")
    return {"folds": overlap, "n_metric_rows": len(res)}


def run_scored(sport):
    d = pd.read_parquet(DATA / "fs_legs.parquet", columns=["leg_id", "sport", "season", "gid", "market", "side", "ask", "fair", "hit"])
    s = pd.read_parquet(DATA / "fs_scored.parquet")
    d = d[d.sport == sport]
    s = s[s.sport == sport].drop(columns=["sport", "season"])
    m = d.merge(s, on="leg_id", how="left", validate="1:1")
    pcols = [c for c in s.columns if c.startswith("p_")]
    res, strat = [], []
    for season, train_seasons in SCHEDULE[sport]:
        te = m[m.season == season].copy()
        base = {"sport": sport, "model_family": "existing_scored", "test_season": season, "train_seasons": "+".join(train_seasons)}
        for pc in ["fair", "ask"] + pcols:
            if te[pc].notna().mean() < 0.99:
                continue
            r = dict(base); r["predictor"] = pc
            r.update(score_block(te["hit"], te[pc], te["gid"], ref=te["fair"]))
            res.append(r)
            strat += strategy_rows(te, pc, dict(base, predictor=pc))
    pd.DataFrame(res).to_csv(OUT / "metrics.csv", index=False)
    pd.DataFrame(strat).to_csv(OUT / "strategies.csv", index=False)
    return {"n_metric_rows": len(res), "joined_rows": int(len(m)), "scored_match_rate": float(m[pcols].notna().any(axis=1).mean())}


def run_mlb():
    m = pd.read_parquet(DATA / "mlb_wf_legs.parquet")
    m["s"] = m["s"].astype(str)
    m = m.rename(columns={"g": "gid", "y": "hit"})
    res, reli, strat = [], [], []
    seasons = sorted(m.s.unique())
    for i, ts in enumerate(seasons):
        if i == 0:
            continue
        tr = m[m.s.isin(seasons[:i])]; te = m[m.s == ts].copy()
        ov = len(set(tr.gid) & set(te.gid))
        assert ov == 0
        from sklearn.linear_model import LogisticRegression
        for src in ("p0", "p1"):
            lr = LogisticRegression(C=1e6, max_iter=1000).fit(logit(tr[src]).reshape(-1, 1), tr.hit.astype(int))
            te["platt_" + src] = lr.predict_proba(logit(te[src]).reshape(-1, 1))[:, 1]
        base = {"sport": "MLB", "test_season": ts, "train_seasons": "+".join(seasons[:i]), "gid_overlap": ov,
                "n_test_games": int(te.gid.nunique())}
        for pc in ("p0", "p1", "platt_p0", "platt_p1"):
            r = dict(base); r["predictor"] = pc
            r.update(score_block(te.hit, te[pc], te.gid, ref=te.p0))
            res.append(r)
            for f in FLOORS + [0.95]:
                mm = te[pc].to_numpy(float) >= f
                if mm.sum():
                    lo, hi = cluster_boot(te.hit.to_numpy(float)[mm], te.gid[mm])
                    strat.append(dict(base, predictor=pc, rule="floor_%.2f" % f, n=int(mm.sum()), n_games=int(te.gid[mm].nunique()),
                                      hit=float(te.hit.to_numpy(float)[mm].mean()), hit_lo=lo, hit_hi=hi,
                                      mean_p=float(te[pc].to_numpy(float)[mm].mean())))
            for bk, gb in te.groupby("bk"):
                reli.append(dict(base, predictor=pc, band=str(bk), n=int(len(gb)), hit=float(gb.hit.mean()), mean_p=float(gb[pc].mean())))
    # pooled OOS across test seasons
    pd.DataFrame(res).to_csv(OUT / "metrics.csv", index=False)
    pd.DataFrame(strat).to_csv(OUT / "strategies.csv", index=False)
    pd.DataFrame(reli).to_csv(OUT / "bands.csv", index=False)
    return {"n_metric_rows": len(res), "seasons": seasons}


def run_ncaaf():
    n = pd.read_parquet(DATA / "ncaaf_oof.parquet")
    res, grp = [], []
    base = {"sport": "NCAAF", "window": f"{n.sd.min()}..{n.sd.max()} (single-season, secondary)", "note": "no posted NCAAF prop prices; calibration only"}
    for pc in ("p0", "p1"):
        r = dict(base); r["predictor"] = pc; r["slice"] = "all"
        r.update(score_block(n.y, n[pc], n.e, ref=n.p0))
        res.append(r)
        for col in ("mk", "grp"):
            for k, g in n.groupby(col):
                rr = dict(base); rr["predictor"] = pc; rr["slice"] = f"{col}={k}"
                rr.update(score_block(g.y, g[pc], g.e, ref=g.p0))
                res.append(rr)
    for pc in ("p0", "p1"):
        for f in (0.5, 0.6, 0.7, 0.8, 0.9):
            mm = n[pc].to_numpy(float) >= f
            if mm.sum():
                lo, hi = cluster_boot(n.y.to_numpy(float)[mm], n.e[mm])
                grp.append(dict(base, predictor=pc, rule="p_ge_%.2f" % f, n=int(mm.sum()), hit=float(n.y.to_numpy(float)[mm].mean()),
                                hit_lo=lo, hit_hi=hi, mean_p=float(n[pc].to_numpy(float)[mm].mean())))
    pd.DataFrame(res).to_csv(OUT / "metrics.csv", index=False)
    pd.DataFrame(grp).to_csv(OUT / "strategies.csv", index=False)
    return {"n_metric_rows": len(res)}


def run_kalshi():
    T = pd.read_parquet(DATA / "kalshi_combo_tickets.parquet")
    L = pd.read_parquet(DATA / "kalshi_combo_legs.parquet")
    M = pd.read_parquet(DATA / "kalshi_mult_rows.parquet")
    out = {"tickets_total": int(len(T)), "legs_total": int(len(L))}
    L = L[L.sport.isin(CORE)].copy()
    Lf = L[L.outcome.isin(["hit", "miss"])].copy()
    Lf["y"] = (Lf.outcome == "hit").astype(int)
    # slate date from market ticker token like 26OCT21
    tok = Lf.market_ticker.astype(str).str.split("-").str[1].str[:7]
    Lf["slate"] = pd.to_datetime(tok, format="%y%b%d", errors="coerce")
    legs_res = []
    for pc in ("side_ask", "model_p", "cal_p", "placement_p_alt"):
        sub = Lf[Lf[pc].notna()]
        if len(sub) < 20:
            continue
        r = {"predictor": pc, "slice": "all"}
        r.update(score_block(sub.y, sub[pc], sub.ticker))
        legs_res.append(r)
        for s, g in sub.groupby("sport"):
            rr = {"predictor": pc, "slice": "sport=" + s}
            rr.update(score_block(g.y, g[pc], g.ticker))
            legs_res.append(rr)
        for sd, g in sub.groupby("side"):
            rr = {"predictor": pc, "slice": "side=" + str(sd)}
            rr.update(score_block(g.y, g[pc], g.ticker))
            legs_res.append(rr)
    # reliability by probability band for side_ask and model_p
    band_rows = []
    for pc in ("side_ask", "model_p"):
        sub = Lf[Lf[pc].notna()]
        edges = [0, .5, .6, .7, .75, .8, .85, .9, .95, 1.0001]
        for i in range(len(edges) - 1):
            mm = (sub[pc] >= edges[i]) & (sub[pc] < edges[i + 1])
            if mm.sum():
                lo, hi = cluster_boot(sub.y[mm], sub.ticker[mm])
                band_rows.append({"predictor": pc, "bin_lo": edges[i], "bin_hi": min(edges[i + 1], 1.0), "n": int(mm.sum()),
                                  "mean_p": float(sub[pc][mm].mean()), "hit": float(sub.y[mm].mean()), "hit_lo": lo, "hit_hi": hi})
    pd.DataFrame(legs_res).to_csv(OUT / "kalshi_leg_calibration.csv", index=False)
    pd.DataFrame(band_rows).to_csv(OUT / "kalshi_leg_bands.csv", index=False)

    # ticket-level: independence product vs realized, correlation multiplier
    tick_rows = []
    for t, g in L.groupby("ticker"):
        live = g[g.outcome.isin(["hit", "miss"])]
        if len(live) == 0 or g.outcome.isin(["unfinalized"]).any():
            continue
        won = bool((live.outcome == "hit").all())
        row = {"ticker": t, "n_legs_settled": int(len(live)), "n_void": int((g.outcome == "void").sum()), "won": won,
               "sports": "+".join(sorted(set(g.sport))), "n_miss": int((live.outcome == "miss").sum())}
        for pc in ("side_ask", "model_p"):
            v = live[pc].astype(float)
            row["prod_" + pc] = float(np.prod(clip(v))) if v.notna().all() else np.nan
            row["min_" + pc] = float(v.min()) if v.notna().all() else np.nan
        tick_rows.append(row)
    TK = pd.DataFrame(tick_rows)
    tt = T.set_index("ticker")
    TK["builder_model_floor"] = TK.ticker.map(tt.builder_model_floor)
    TK.to_csv(OUT / "kalshi_tickets_eval.csv", index=False)
    summ = []
    def tsum(label, g):
        r = {"slice": label, "n_tickets": int(len(g)), "wins": int(g.won.sum()), "win_rate": float(g.won.mean()) if len(g) else None}
        for pc in ("side_ask", "model_p"):
            gg = g[g["prod_" + pc].notna()]
            if len(gg):
                r["n_with_" + pc] = int(len(gg))
                r["mean_indep_prod_" + pc] = float(gg["prod_" + pc].mean())
                r["wins_with_" + pc] = int(gg.won.sum())
                r["realized_over_indep_" + pc] = float(gg.won.mean() / gg["prod_" + pc].mean()) if gg["prod_" + pc].mean() > 0 else None
                r["ticket_brier_" + pc] = brier(gg.won.astype(int), gg["prod_" + pc])
        r["mean_legs"] = float(g.n_legs_settled.mean()) if len(g) else None
        return r
    summ.append(tsum("all", TK))
    TK["legs_bucket"] = pd.cut(TK.n_legs_settled, [0, 5, 10, 15, 20, 30, 50, 200]).astype(str)
    for k, g in TK.groupby("legs_bucket"):
        summ.append(tsum("legs=" + k, g))
    for k, g in TK.groupby("sports"):
        if len(g) >= 10:
            summ.append(tsum("sports=" + k, g))
    TK["floor_bucket"] = TK.builder_model_floor.map(lambda v: "none" if pd.isna(v) else ("%.2f" % float(v)))
    for k, g in TK.groupby("floor_bucket"):
        summ.append(tsum("builder_floor=" + k, g))
    for f in FLOORS:
        g = TK[TK.min_model_p >= f]
        if len(g):
            summ.append(tsum("all_legs_model_p_ge_%.2f" % f, g))
        g = TK[TK.min_side_ask >= f]
        if len(g):
            summ.append(tsum("all_legs_side_ask_ge_%.2f" % f, g))
    pd.DataFrame(summ).to_csv(OUT / "kalshi_ticket_summary.csv", index=False)

    # RFQ fill haircut: filled multiplier vs posted multiplier
    M = M[~M.has_noncore].copy()
    M = M.sort_values("placed_at").drop_duplicates("key", keep="last")
    M["filled"] = M.filled_allin_mult.fillna(M.fill_multiple)
    M["posted"] = M.posted_mult
    H = M[M.filled.notna() & M.posted.notna() & (M.posted > 0)].copy()
    H["fill_ratio"] = H.filled / H.posted
    H["log_posted"] = np.log(H.posted)
    hair = []
    def hsum(label, g):
        if len(g) == 0:
            return
        r = {"slice": label, "n": int(len(g)), "median_fill_ratio": float(g.fill_ratio.median()), "mean_fill_ratio": float(g.fill_ratio.mean()),
             "p25_fill_ratio": float(g.fill_ratio.quantile(.25)), "p75_fill_ratio": float(g.fill_ratio.quantile(.75)),
             "share_below_0.60": float((g.fill_ratio < 0.60).mean()), "median_posted": float(g.posted.median()),
             "median_filled": float(g.filled.median()), "median_legs": float(g.n_legs.median()) if g.n_legs.notna().any() else None}
        hair.append(r)
    hsum("all", H)
    H["posted_bucket"] = pd.cut(H.posted, [0, 50, 100, 250, 500, 1000, 1e9], right=False).astype(str)
    for k, g in H.groupby("posted_bucket"):
        hsum("posted=" + k, g)
    H["legs_bucket"] = pd.cut(H.n_legs.astype(float), [0, 10, 20, 30, 50, 200]).astype(str)
    for k, g in H.groupby("legs_bucket"):
        hsum("legs=" + k, g)
    for k, g in H.groupby(H.model_floor.map(lambda v: "none" if pd.isna(v) else "%.2f" % v)):
        hsum("model_floor=" + k, g)
    for k, g in H.groupby(H.target_multiple.map(lambda v: "none" if pd.isna(v) else "%g" % v)):
        hsum("target=" + k, g)
    for k, g in H.groupby(H.sports.fillna("unknown")):
        if len(g) >= 5:
            hsum("sports=" + k, g)
    if len(H) >= 10:
        x = H.log_posted.to_numpy(); yv = np.log(H.fill_ratio.to_numpy())
        b, a0 = np.polyfit(x, yv, 1)
        hair.append({"slice": "ols_log_fill_ratio_on_log_posted", "n": int(len(H)), "slope": float(b), "intercept": float(a0),
                     "corr": float(np.corrcoef(x, yv)[0, 1])})
    pd.DataFrame(hair).to_csv(OUT / "kalshi_fill_haircut.csv", index=False)
    H.to_csv(OUT / "kalshi_fill_rows.csv", index=False)
    out.update({"tickets_settled_eval": int(len(TK)), "fill_rows_with_posted_and_filled": int(len(H)), "mult_rows_dedup": int(len(M))})
    return out


def run_dabble():
    D = pd.read_parquet(DATA / "dabble_graded_legs.parquet")
    E = pd.read_parquet(DATA / "dabble_ess003_slips.parquet")
    D = D[D.sport.isin(CORE) & D.hit.notna()].copy()
    D["gid"] = D.ev.astype(str)
    res = []
    for pc in ("pm",):
        sub = D[D[pc].notna()]
        r = {"dataset": "dabble_graded_legs_CLA089", "predictor": pc, "slice": "all"}
        r.update(score_block(sub.hit, sub[pc], sub.gid)); res.append(r)
        for col in ("sport", "side", "state", "stat"):
            for k, g in sub.groupby(col):
                if len(g) >= 20:
                    rr = {"dataset": "dabble_graded_legs_CLA089", "predictor": pc, "slice": f"{col}={k}"}
                    rr.update(score_block(g.hit, g[pc], g.gid)); res.append(rr)
        for f in FLOORS:
            mm = sub[pc] >= f
            if mm.sum():
                lo, hi = cluster_boot(sub.hit[mm].astype(float), sub.gid[mm])
                res.append({"dataset": "dabble_graded_legs_CLA089", "predictor": pc, "slice": "floor_%.2f" % f, "n": int(mm.sum()),
                            "hit": float(sub.hit[mm].mean()), "hit_lo": lo, "hit_hi": hi, "mean_p": float(sub[pc][mm].mean())})
    # 16-leg slip hit distribution under independence using market pm (analytic Poisson-binomial), per-leg
    pd.DataFrame(res).to_csv(OUT / "dabble_graded_calibration.csv", index=False)
    rows = []
    E = E[E.sport.isin(CORE)].copy()
    E["stake"] = 1.0
    for keys, g in E.groupby(["sport", "variant", "fold"]):
        cost = g.stake.sum()
        pnl = g.net_pnl.sum()
        lo, hi = cluster_boot(g.net_pnl, g.gid.astype(str), g.stake)
        rows.append({"dataset": "ess003_dabble_slips", "sport": keys[0], "variant": keys[1], "fold": keys[2], "n_slips": int(len(g)),
                     "n_games": int(g.gid.nunique()), "date_min": str(g.date.min()), "date_max": str(g.date.max()),
                     "slip_hit": float(g.outcome.mean()), "mean_p_model": float(g.p_model.mean()), "mean_p_model_hit": float(g.p_model_hit.mean()),
                     "mean_p_market_prod": float(g.p_market_prod.mean()), "roi_pct": float(pnl / cost * 100), "roi_lo_pct": lo * 100, "roi_hi_pct": hi * 100})
    for keys, g in E.groupby(["sport", "variant"]):
        lo, hi = cluster_boot(g.net_pnl, g.gid.astype(str), g.stake)
        rows.append({"dataset": "ess003_dabble_slips", "sport": keys[0], "variant": keys[1], "fold": "ALL_FOLDS", "n_slips": int(len(g)),
                     "n_games": int(g.gid.nunique()), "date_min": str(g.date.min()), "date_max": str(g.date.max()),
                     "slip_hit": float(g.outcome.mean()), "mean_p_model": float(g.p_model.mean()), "mean_p_model_hit": float(g.p_model_hit.mean()),
                     "mean_p_market_prod": float(g.p_market_prod.mean()), "roi_pct": float(g.net_pnl.sum() / len(g) * 100), "roi_lo_pct": lo * 100, "roi_hi_pct": hi * 100})
    pd.DataFrame(rows).to_csv(OUT / "dabble_ess003_summary.csv", index=False)
    return {"dabble_graded_rows": int(len(D)), "ess003_rows": int(len(E))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--family", required=True)
    ap.add_argument("--sport", default=None)
    ap.add_argument("--model", default=None)
    a = ap.parse_args()
    if a.sport is not None and a.sport not in CORE:
        raise SystemExit("non-core sport refused")
    if a.family == "fs":
        info = run_fs(a.sport, a.model)
    elif a.family == "scored":
        info = run_scored(a.sport)
    elif a.family == "mlb":
        info = run_mlb()
    elif a.family == "ncaaf":
        info = run_ncaaf()
    elif a.family == "kalshi":
        info = run_kalshi()
    elif a.family == "dabble":
        info = run_dabble()
    else:
        raise SystemExit("unknown family")
    info.update({"family": a.family, "sport": a.sport, "model": a.model, "seconds": round(time.time() - T0, 2),
                 "shard_index": os.environ.get("AGENT37_SHARD_INDEX"), "shard_count": os.environ.get("AGENT37_SHARD_COUNT"),
                 "input_dir": str(DATA), "numpy": np.__version__, "pandas": pd.__version__})
    (OUT / "result.json").write_text(json.dumps(info, indent=1, default=str))
    print(json.dumps(info, default=str))


if __name__ == "__main__":
    main()
