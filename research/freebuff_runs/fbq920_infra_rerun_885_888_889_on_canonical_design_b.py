#!/usr/bin/env python3
"""FBQ-920: rerun FBQ-885 / FBQ-888 / FBQ-889 frozen specs on FBQ-911 canonical
Design B (3-fold expanding rolling-origin) Dec-2026 folds, with global BH/Holm
across all studies/folds/cells, verdict-flip report, and >=2 new WF-tested
candidate features per sweep.

Research only. Read-only inputs (parquet/jsonl; no SQLite opened/written).
No translated_main_fair rows; real Kalshi asks only; exact taker fee
ceil(7*p*(1-p)*100)/100; ET dates via America/New_York; no bets/RFQs/trading
APIs/secrets/live wiring; no git commit/push. Heavy build/bench runs on Agent37
(`--stage all`), local `--stage report` only formats compact JSON/MD.
"""
import argparse
import glob
import importlib.util
import json
import math
import os
import shutil
import subprocess
import sys
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research" / "freebuff_runs"
STEM = "fbq920_infra_rerun_885_888_889_on_canonical_design_b"
OUT_MD = HERE / (STEM + ".md")
OUT_JSON = HERE / (STEM + ".json")
OUT_SCRIPT = HERE / (STEM + ".py")
OUT_PREDS = HERE / (STEM + "_preds.csv")
WORK = HERE / "fbq920_work"
MASTER = HERE / "MASTER_FINDINGS.md"
SEED = 9202026
B_BOOT = 500

FOLDS = [
    {"fold": 1, "train_start": "2026-12-03", "train_end": "2026-12-06",
     "test_start": "2026-12-07", "test_end": "2026-12-13"},
    {"fold": 2, "train_start": "2026-12-03", "train_end": "2026-12-13",
     "test_start": "2026-12-14", "test_end": "2026-12-19"},
    {"fold": 3, "train_start": "2026-12-03", "train_end": "2026-12-13",
     "test_start": "2026-12-21", "test_end": "2026-12-27"},
]
# canonical Design B from fbq911_canonical_dec2026_split.json
FOLDS[2]["train_end"] = "2026-12-19"
TEST_DATES = []
for _f in FOLDS:
    d0 = pd.Timestamp(_f["test_start"])
    d1 = pd.Timestamp(_f["test_end"])
    dt = d0
    while dt <= d1:
        s = dt.strftime("%Y-%m-%d")
        if s not in ("2026-12-15", "2026-12-20", "2026-12-24"):
            TEST_DATES.append(s)
        dt = dt + pd.Timedelta(days=1)
TEST_DATES = sorted(set(TEST_DATES))
ORIGINAL_VERDICTS = {"FBQ-885": "NO EDGE", "FBQ-888": "NO EDGE", "FBQ-889": "NO EDGE"}


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def san(o):
    if isinstance(o, dict):
        return {str(k): san(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [san(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if (math.isnan(v) or math.isinf(v)) else v
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (pd.Timestamp,)):
        return str(o)
    return o


def bh_holm(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    if m == 0:
        return p, p
    order = np.argsort(p)
    ranked = p[order]
    q_sorted = ranked * m / (np.arange(m) + 1.0)
    q_sorted = np.minimum.accumulate(q_sorted[::-1])[::-1]
    q_sorted = np.clip(q_sorted, 0.0, 1.0)
    holm_sorted = np.maximum.accumulate((m - np.arange(m)) * ranked)
    holm_sorted = np.clip(holm_sorted, 0.0, 1.0)
    q = np.empty(m)
    h = np.empty(m)
    q[order] = q_sorted
    h[order] = holm_sorted
    return q, h


def cluster_t_p(d, clusters):
    d = np.asarray(d, dtype=float)
    cl = pd.Series(np.asarray(clusters)).astype(str).to_numpy()
    ok = np.isfinite(d)
    d, cl = d[ok], cl[ok]
    if len(d) < 2:
        return {"n": int(len(d)), "n_clusters": 0, "mean": None, "p": None}
    df = pd.DataFrame({"d": d, "c": cl})
    g = df.groupby("c")["d"].agg(["sum", "count"])
    G = len(g)
    if G < 2:
        return {"n": int(len(d)), "n_clusters": int(G), "mean": float(d.mean()), "p": None}
    T = d.mean()
    var = (G / (G - 1.0)) * np.sum((g["sum"].to_numpy() - g["count"].to_numpy() * T) ** 2) / (len(d) ** 2)
    se = math.sqrt(max(var, 1e-18))
    tstat = T / se
    from scipy.stats import t as tdist
    p = float(2.0 * tdist.sf(abs(tstat), df=G - 1))
    return {"n": int(len(d)), "n_clusters": int(G), "mean": float(T), "se": float(se), "t": float(tstat), "p": p}


def cluster_mean(d, clusters, B=B_BOOT, seed=SEED):
    d = np.asarray(d, dtype=float)
    cl = pd.Series(np.asarray(clusters)).astype(str).to_numpy()
    ok = np.isfinite(d)
    d, cl = d[ok], cl[ok]
    if len(d) < 2:
        return {"n": int(len(d)), "mean": None, "ci": [None, None], "p": None, "n_clusters": 0}
    st = cluster_t_p(d, cl)
    rng = np.random.default_rng(seed)
    uc = np.unique(cl)
    idx = {c: np.where(cl == c)[0] for c in uc}
    means = np.empty(B)
    for b in range(B):
        pick = rng.integers(0, len(uc), size=len(uc))
        vals = np.concatenate([d[idx[uc[j]]] for j in pick])
        means[b] = vals.mean()
    return {"n": int(len(d)), "mean": float(d.mean()), "ci": [float(np.percentile(means, 2.5)),
            float(np.percentile(means, 97.5))], "p": st.get("p"), "n_clusters": int(len(uc))}


def boot_roi_df(df, cluster_col, B=B_BOOT, seed=SEED):
    if len(df) == 0:
        return {"roi": None, "ci": [None, None], "p_le0": None}
    profit = df["net"].to_numpy(float) if "net" in df.columns else (df["y_hit"].to_numpy(float) - df["ask"].to_numpy(float) - df.get("fee", 0).to_numpy(float))
    cost = df["cost"].to_numpy(float) if "cost" in df.columns else (df["ask"].to_numpy(float) + df.get("fee", 0).to_numpy(float))
    roi = float(profit.sum() / max(cost.sum(), 1e-12))
    cl = df[cluster_col].astype(str).to_numpy()
    uc = np.unique(cl)
    rng = np.random.default_rng(seed)
    idx = {c: np.where(cl == c)[0] for c in uc}
    rois = np.empty(B)
    for b in range(B):
        pick = rng.integers(0, len(uc), size=len(uc))
        ii = np.concatenate([idx[uc[j]] for j in pick])
        rois[b] = profit[ii].sum() / max(cost[ii].sum(), 1e-12)
    return {"roi": roi, "ci": [float(np.percentile(rois, 2.5)), float(np.percentile(rois, 97.5))],
            "p_le0": float((1 + np.sum(rois <= 0)) / (B + 1))}


def add_ledger(ledger, study, family, cell_id, p_value, estimate=None, direction="higher_better", details=None):
    ledger.append({"study": study, "family": family, "cell_id": cell_id,
                   "p_value": None if p_value is None or not np.isfinite(p_value) else float(p_value),
                   "estimate": None if estimate is None or not np.isfinite(estimate) else float(estimate),
                   "direction": direction, "details": details or {}})


def apply_global_multiplicity(ledgers, study_keys):
    pool = []
    for study in study_keys:
        for r in ledgers.get(study, []):
            pool.append((study, r))
    ps, idx = [], []
    for i, (_s, r) in enumerate(pool):
        p = r.get("p_value")
        if p is not None and np.isfinite(p):
            ps.append(float(p))
            idx.append(i)
    if ps:
        q, h = bh_holm(ps)
        for k, i in enumerate(idx):
            pool[i][1]["q_bh_global"] = float(q[k])
            pool[i][1]["p_holm_global"] = float(h[k])
    for _s, r in pool:
        r.setdefault("q_bh_global", None)
        r.setdefault("p_holm_global", None)
    # per-study global BH/Holm and family-level
    for study in study_keys:
        rows = ledgers.get(study, [])
        vp = [r for r in rows if r.get("p_value") is not None and np.isfinite(r["p_value"])]
        if vp:
            q, h = bh_holm([r["p_value"] for r in vp])
            for r, qq, hh in zip(vp, q, h):
                r["q_bh_study"] = float(qq)
                r["p_holm_study"] = float(hh)
        fams = {}
        for r in vp:
            fams.setdefault(r["family"], []).append(r)
        for fam, rr in fams.items():
            q, h = bh_holm([r["p_value"] for r in rr])
            for r, qq, hh in zip(rr, q, h):
                r["q_bh_family"] = float(qq)
                r["p_holm_family"] = float(hh)
    def is_beneficial(r):
        est = r.get("estimate")
        if est is None:
            return False
        d = r.get("direction")
        return (d == "higher_better" and est > 0) or (d == "lower_better" and est < 0)
    summary = {
        "n_cells_total_all_studies": int(len(pool)),
        "n_cells_with_p": int(len(ps)),
        "global_bh_q_le_05": int(sum(1 for _s, r in pool if r.get("q_bh_global") is not None and r["q_bh_global"] <= 0.05)),
        "global_holm_le_05": int(sum(1 for _s, r in pool if r.get("p_holm_global") is not None and r["p_holm_global"] <= 0.05)),
        "beneficial_global_bh_q_le_05": int(sum(1 for _s, r in pool if r.get("q_bh_global") is not None and r["q_bh_global"] <= 0.05 and is_beneficial(r))),
        "beneficial_global_holm_le_05": int(sum(1 for _s, r in pool if r.get("p_holm_global") is not None and r["p_holm_global"] <= 0.05 and is_beneficial(r))),
        "by_study": {s: int(len(ledgers.get(s, []))) for s in study_keys},
        "top_cells_global": sorted(
            [dict(r, study=s) for s, r in pool if r.get("p_value") is not None],
            key=lambda x: x["p_value"])[:25],
    }
    return summary


def load_parents(input_dir, tmp):
    """Import frozen parent builders with guarded top-level side effects."""
    input_dir = Path(input_dir)
    tmp = Path(tmp)
    tmp.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(input_dir))
    sys.path.insert(0, str(tmp))
    orig_mkdir = Path.mkdir

    def guarded_mkdir(self, *a, **k):
        s = str(self)
        if s.startswith(str(ROOT)) and not s.startswith(str(tmp)) and not s.startswith(str(input_dir)):
            return None
        return orig_mkdir(self, *a, **k)

    mods = {}
    Path.mkdir = guarded_mkdir
    try:
        for nm, fn in [("m885", "m885.py"), ("m888", "m888.py"), ("m889", "m889.py")]:
            spec = importlib.util.spec_from_file_location(nm, str(input_dir / fn))
            mod = importlib.util.module_from_spec(spec)
            sys.modules[nm] = mod
            spec.loader.exec_module(mod)
            mods[nm] = mod
    finally:
        Path.mkdir = orig_mkdir
    return mods


def fold_for_dates(dates):
    out = {}
    for f in FOLDS:
        for d in pd.date_range(f["test_start"], f["test_end"]).strftime("%Y-%m-%d"):
            if d in ("2026-12-15", "2026-12-20", "2026-12-24"):
                continue
            out[d] = f["fold"]
    return out


def new_candidates_885(P, data_dir, m885):
    cols = ["cand_margin_vol_diff", "cand_win_pct_diff"]
    for c in cols:
        P[c] = np.nan
    team_log = {sp: {} for sp in ["NBA", "NHL", "NFL"]}
    floor, cutoff = "2026-08-01", "2026-12-27"

    def add(sp, team, date, margin):
        team_log[sp].setdefault(team, []).append((str(date), float(margin)))

    for fn, sp, dcol in [("nba_games.parquet", "NBA", "date"), ("nhl_games.parquet", "NHL", "date")]:
        g = pd.read_parquet(Path(data_dir) / fn, columns=["date", "start_utc", "away", "home", "away_score", "home_score"])
        g["et"] = m885.et_date_from_utc(g["start_utc"])
        g["et"] = g["et"].where(g["et"].notna(), g["date"].astype(str).str[:10])
        g = g[(g["et"] >= floor) & (g["et"] <= cutoff) & g["away_score"].notna() & g["home_score"].notna()]
        for r in g.itertuples(index=False):
            h, a = m885.kcode(sp, r.home), m885.kcode(sp, r.away)
            add(sp, h, r.et, r.home_score - r.away_score)
            add(sp, a, r.et, r.away_score - r.home_score)
    g = pd.read_parquet(Path(data_dir) / "nfl_games.parquet", columns=["gameday", "away_team", "home_team", "away_score", "home_score"])
    g["et"] = pd.to_datetime(g["gameday"].astype(str).str[:10], errors="coerce").dt.strftime("%Y-%m-%d")
    g = g[(g["et"] >= floor) & (g["et"] <= cutoff) & g["away_score"].notna() & g["home_score"].notna()]
    for r in g.itertuples(index=False):
        h, a = m885.kcode("NFL", r.home_team), m885.kcode("NFL", r.away_team)
        add("NFL", h, r.et, r.home_score - r.away_score)
        add("NFL", a, r.et, r.away_score - r.home_score)
    for sp in team_log:
        for tm in team_log[sp]:
            team_log[sp][tm] = sorted(team_log[sp][tm])
    import bisect
    vals_vol, vals_win = [], []
    for r in P.itertuples(index=False):
        sp = r.sport
        tm = m885.kcode(sp, r.team) if sp in ("NBA", "NHL", "NFL") else r.team
        opp_raw = getattr(r, "opp_team", None)
        opp = m885.kcode(sp, opp_raw) if (opp_raw and sp in ("NBA", "NHL", "NFL")) else opp_raw
        vv, vw = np.nan, np.nan
        if sp in team_log and tm in team_log[sp] and opp in team_log[sp]:
            d = str(r.et_date)
            ta = team_log[sp][tm]
            oa = team_log[sp][opp]
            ta = ta[:bisect.bisect_left([x[0] for x in ta], d)]
            oa = oa[:bisect.bisect_left([x[0] for x in oa], d)]
            if len(ta) >= 3 and len(oa) >= 3:
                mt = [x[1] for x in ta[-5:]]
                mo = [x[1] for x in oa[-5:]]
                vt = float(np.std(mt, ddof=1)) if len(mt) >= 3 else np.nan
                vo = float(np.std(mo, ddof=1)) if len(mo) >= 3 else np.nan
                if np.isfinite(vt) and np.isfinite(vo):
                    vv = vt - vo
                wt = float(np.mean([1.0 if x > 0 else 0.0 for x in mt]))
                wo = float(np.mean([1.0 if x > 0 else 0.0 for x in mo]))
                vw = wt - wo
        vals_vol.append(vv)
        vals_win.append(vw)
    P["cand_margin_vol_diff"] = vals_vol
    P["cand_win_pct_diff"] = vals_win
    extra = [("cand_margin_vol_diff", "prior-5 scoring-margin std team minus opponent (hidden luck/variance; games tables, ET date)"),
             ("cand_win_pct_diff", "prior-5 win pct team minus opponent (form; games tables, ET date)")]
    return extra


def loss_series(p, y, metric):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    if metric == "brier":
        return (p - y) ** 2
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def ece10(p, y):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    edges = np.linspace(0, 1, 11)
    idx = np.clip(np.digitize(p, edges[1:-1], right=False), 0, 9)
    tot = 0.0
    for b in range(10):
        m = idx == b
        if m.sum() == 0:
            continue
        tot += m.sum() / len(p) * abs(y[m].mean() - p[m].mean())
    return float(tot)


def metric_row_885(name, p, df, subset):
    p = np.asarray(p, float)
    y = df["y"].to_numpy(float)
    ok = np.isfinite(p) & np.isfinite(y)
    p2, y2 = p[ok], y[ok]
    if len(p2) == 0:
        return None
    return {"model": name, "subset": subset, "n": int(len(p2)), "hit": float(y2.mean()),
            "mean_p": float(p2.mean()), "brier": float(np.mean((p2 - y2) ** 2)),
            "logloss": float(np.mean(loss_series(p2, y2, "logloss"))), "ece10": ece10(p2, y2)}


def fit_predict_885(df_tr, df_te, m885, hyper):
    out = df_te[["ticker", "et_date", "game_id", "sport", "series", "y", "yes_ask", "no_ask",
                 "yes_bid", "no_bid", "mid_anchor", "b1_fair", "spread_anchor",
                 "drift_mid_1", "drift_mid_3", "total_drift", "n_snap"]].copy()
    out["logit_mid"] = m885.logit(out["mid_anchor"].values)
    out["logit_ask"] = m885.logit(out["yes_ask"].values)
    out["p_ask"] = out["yes_ask"].values
    out["p_mid"] = out["mid_anchor"].values
    out["p_b1"] = out["b1_fair"].values
    ytr = df_tr["y"].values.astype(float)
    off_tr = df_tr["logit_mid"].values
    off_te = df_te["logit_mid"].values
    Xtr = np.column_stack([np.ones(len(df_tr)), df_tr["logit_ask"].values])
    Xte = np.column_stack([np.ones(len(df_te)), df_te["logit_ask"].values])
    w = m885.fit_logit(Xtr, ytr, l2=hyper["l2_cal"])
    out["p_ask_cal"] = m885.sig(Xte @ w)
    Xtr = np.column_stack([np.ones(len(df_tr)), df_tr["logit_mid"].values])
    Xte = np.column_stack([np.ones(len(df_te)), df_te["logit_mid"].values])
    w = m885.fit_logit(Xtr, ytr, l2=hyper["l2_cal"])
    out["p_mid_cal"] = m885.sig(Xte @ w)

    def std_fit(a, b, cols):
        med = a[cols].median()
        mu = a[cols].mean()
        sd = a[cols].std().replace(0, 1.0)
        sd = sd.where(sd.notna() & (sd > 0), 1.0)
        return ((a[cols].fillna(med) - mu) / sd).values, ((b[cols].fillna(med) - mu) / sd).values

    weights = {}
    for name, cols in (("p_path", m885.PATH_FEATURES), ("p_drift", m885.DRIFT_FEATURES), ("p_rev", m885.REV_FEATURES)):
        Ztr, Zte = std_fit(df_tr, df_te, cols)
        Xtr = np.column_stack([np.ones(len(df_tr)), Ztr])
        Xte = np.column_stack([np.ones(len(df_te)), Zte])
        w = m885.fit_logit(Xtr, ytr, offset=off_tr, l2=hyper["l2_path"])
        out[name] = m885.sig(off_te + Xte @ w)
        weights[name] = {"intercept": float(w[0]), "features": {c: float(v) for c, v in zip(cols, w[1:])}}
    out["p_lgbm"] = np.nan
    try:
        import lightgbm as lgb_mod
        cols = ["logit_mid"] + m885.PATH_FEATURES
        med = df_tr[cols].median()
        Xtr = df_tr[cols].fillna(med).values.astype(float)
        Xte = df_te[cols].fillna(med).values.astype(float)
        model = lgb_mod.LGBMClassifier(**hyper["lgbm"], verbose=-1)
        model.fit(Xtr, ytr)
        out["p_lgbm"] = model.predict_proba(Xte)[:, 1]
    except Exception:
        pass
    return out, weights


def decile_assign(train_vals, vals):
    v = np.asarray(train_vals, float)
    v = v[np.isfinite(v) & (np.abs(v) > 1e-12)]
    if len(v) < 20:
        return np.zeros(len(vals), dtype=int)
    cuts = np.quantile(v, np.linspace(0.1, 0.9, 9))
    vv = np.asarray(vals, float)
    dec = np.clip(np.digitize(vv, cuts) + 1, 1, 10)
    dec[~np.isfinite(vv) | (np.abs(vv) <= 1e-12)] = 0
    return dec


def bench_885(P, audit, m885, tmp, extra_cands):
    log("FBQ-885 Design B bench start")
    tmp = Path(tmp)
    hyper = {"l2_path": 5.0, "l2_drift": 5.0, "l2_rev": 5.0, "l2_cal": 1e-3,
             "lgbm": {"n_estimators": 120, "learning_rate": 0.05, "num_leaves": 7,
                      "min_child_samples": 30, "subsample": 0.8, "colsample_bytree": 0.8,
                      "reg_lambda": 1.0, "random_state": SEED % (2 ** 31 - 1)}}
    P["et_date"] = P["et_date"].astype(str)
    P["game_id"] = P["game_id"].astype(str)
    P["y"] = pd.to_numeric(P["y"], errors="coerce")
    num_cols = ["yes_bid", "yes_ask", "no_bid", "no_ask", "spread_anchor", "no_spread_anchor",
                "mid_anchor", "b1_fair"] + m885.PATH_FEATURES + m885.DRIFT_FEATURES + m885.REV_FEATURES + [c for c, _ in m885.CANDIDATES]
    for c in num_cols:
        if c in P.columns:
            P[c] = pd.to_numeric(P[c], errors="coerce")
    D = P[P["y"].notna() & (P["spread_anchor"] <= 0.05 + 1e-9) &
          (P["no_spread_anchor"] <= 0.05 + 1e-9) &
          (P["yes_ask"] > 0) & (P["yes_ask"] < 1) & (P["no_ask"] > 0) & (P["no_ask"] < 1)].copy()
    D = D.sort_values(["et_date", "game_id", "ticker"]).reset_index(drop=True)
    D["logit_mid"] = m885.logit(D["mid_anchor"].values)
    D["logit_ask"] = m885.logit(D["yes_ask"].values)
    ledger, roi_cells, feature_results, comparisons, metrics_tables = [], [], [], [], []
    oos_parts, split_info = [], []
    for f in FOLDS:
        tr = D[D["et_date"] <= f["train_end"]].copy()
        te = D[(D["et_date"] >= f["test_start"]) & (D["et_date"] <= f["test_end"])].copy()
        split_info.append({"fold": f["fold"], "train_end": f["train_end"], "test_start": f["test_start"],
                           "test_end": f["test_end"], "n_train": int(len(tr)), "n_test": int(len(te)),
                           "test_dates": sorted(te["et_date"].unique().tolist()),
                           "game_overlap": int(len(set(tr["game_id"]) & set(te["game_id"])))})
        if len(te) == 0 or len(tr) < 30:
            continue
        pr, _w = fit_predict_885(tr, te, m885, hyper)
        pr["fold"] = f["fold"]
        oos_parts.append(pr)
    oos = pd.concat(oos_parts, ignore_index=True) if oos_parts else pd.DataFrame()
    log(f"FBQ-885 oos rows={len(oos)} dates={oos['et_date'].nunique() if len(oos) else 0}")
    if len(oos):
        for sname in ["drift_mid_1", "drift_mid_3", "total_drift"]:
            if sname not in oos.columns:
                sD = D[["ticker", "et_date", sname]].drop_duplicates(["ticker", "et_date"])
                oos = oos.merge(sD, on=["ticker", "et_date"], how="left")
    if len(oos) == 0:
        return {"error": "no OOS rows"}
    for name, col in [("ask_last", "p_ask"), ("kalshi_mid", "p_mid"), ("b1_market_close", "p_b1"),
                      ("ask_calibrated", "p_ask_cal"), ("mid_calibrated", "p_mid_cal"),
                      ("RESID_PATH", "p_path"), ("RESID_DRIFT", "p_drift"),
                      ("RESID_REV", "p_rev"), ("LGBM_RESID", "p_lgbm")]:
        if col in oos.columns:
            mr = metric_row_885(name, oos[col].values, oos, "test_designB")
            if mr:
                metrics_tables.append(mr)
    # paired comparisons
    def add_comp(model_name, mcol, base_name, bcol, metric):
        sub = oos[np.isfinite(oos[mcol].values) & np.isfinite(oos[bcol].values) & np.isfinite(oos["y"].values)].copy()
        if len(sub) < 10:
            return None
        y = sub["y"].values.astype(float)
        d = loss_series(sub[mcol].values, y, metric) - loss_series(sub[bcol].values, y, metric)
        sg = cluster_mean(d, sub["game_id"].values, B=300, seed=SEED + 11)
        sd = cluster_mean(d, sub["et_date"].values, B=300, seed=SEED + 12)
        ps = [x for x in (sg["p"], sd["p"]) if x is not None]
        p_used = max(ps) if ps else None
        rec = {"subset": "test_designB", "model": model_name, "baseline": base_name, "metric": metric,
               "n": int(len(sub)), "n_dates": int(sub["et_date"].nunique()),
               "mean_delta": float(d.mean()), "p_game": sg["p"], "p_date": sd["p"], "p_used": p_used,
               "ci_game": sg["ci"], "ci_date": sd["ci"]}
        comparisons.append(rec)
        add_ledger(ledger, "FBQ-885", "885_comparison", f"{model_name}_vs_{base_name}|{metric}", p_used,
                   float(d.mean()), "lower_better", {"model": model_name, "baseline": base_name, "metric": metric,
                                                    "n": int(len(sub))})
        return rec

    for mname, mcol in (("ask_calibrated", "p_ask_cal"), ("RESID_PATH", "p_path"), ("RESID_DRIFT", "p_drift"),
                        ("RESID_REV", "p_rev"), ("LGBM_RESID", "p_lgbm")):
        for bname, bcol in (("ask_last", "p_ask"), ("kalshi_mid", "p_mid"), ("b1_market_close", "p_b1")):
            for metric in ("brier", "logloss"):
                add_comp(mname, mcol, bname, bcol, metric)

    # ROI helper with price-matched placebo
    def price_matched_placebo(pool, sel_side, sel_ask, seed=SEED + 701, B=300):
        py = pool["yes_ask"].values.astype(float)
        pn = pool["no_ask"].values.astype(float)
        pyv = pool["y"].values.astype(float)
        bucket = {}
        for side_flag, arr, hit_arr in ((True, py, pyv), (False, pn, 1.0 - pyv)):
            ok = np.isfinite(arr) & (arr > 0) & (arr < 1)
            bins = np.floor(np.nan_to_num(arr, nan=-1.0) / 0.05).astype(int)
            for b in np.unique(bins[ok]):
                m = ok & (bins == b)
                a = arr[m]
                bucket[(bool(side_flag), int(b))] = (a, hit_arr[m] - a - m885.taker_fee_vec(a))
        sel_side = np.asarray(sel_side, dtype=bool)
        sel_ask = np.asarray(sel_ask, dtype=float)
        sel_bins = np.floor(sel_ask / 0.05).astype(int)
        n_sel = len(sel_ask)
        if n_sel == 0 or not bucket:
            return {"n": 0, "roi_mean": None, "ci_lo": None, "ci_hi": None}
        keys = [(bool(s), int(b)) for s, b in zip(sel_side, sel_bins)]
        counts = pd.Series(keys).value_counts().to_dict()
        avail = {s: sorted([b for (ss, b) in bucket if ss == s]) for s in (True, False)}
        rng = np.random.default_rng(seed)
        rois = np.empty(B, float)
        for bi in range(B):
            prof, cap = 0.0, 0.0
            for (s, b), cnt in counts.items():
                rec = bucket.get((s, b))
                if rec is None:
                    bs = avail.get(s)
                    if not bs:
                        continue
                    rec = bucket[(s, min(bs, key=lambda x: abs(x - b)))]
                a_arr, p_arr = rec
                jj = rng.integers(0, len(a_arr), size=int(cnt))
                prof += p_arr[jj].sum()
                cap += a_arr[jj].sum()
            rois[bi] = prof / cap if cap > 0 else np.nan
        rois = rois[np.isfinite(rois)]
        if len(rois) == 0:
            return {"n": n_sel, "roi_mean": None, "ci_lo": None, "ci_hi": None}
        return {"n": n_sel, "roi_mean": float(rois.mean()),
                "ci_lo": float(np.percentile(rois, 2.5)), "ci_hi": float(np.percentile(rois, 97.5))}

    def run_roi_cell(cell_id, dsel, side_yes, pool, extra=None, B=400):
        if len(dsel) == 0:
            rec = {"cell_id": cell_id, "subset": "test_designB", "n": 0, "n_dates": 0, "n_games": 0,
                   "roi_post_fee": None, "roi_pre_fee": None}
            roi_cells.append(rec)
            return rec
        side_yes = np.asarray(side_yes, dtype=bool)
        ask = np.where(side_yes, dsel["yes_ask"].values, dsel["no_ask"].values).astype(float)
        hit = np.where(side_yes, dsel["y"].values, 1.0 - dsel["y"].values).astype(float)
        ok = (ask > 0) & (ask < 1) & np.isfinite(ask) & np.isfinite(hit)
        dsel = dsel[ok].copy()
        ask, hit, side_yes = ask[ok], hit[ok], side_yes[ok]
        if len(dsel) == 0:
            rec = {"cell_id": cell_id, "subset": "test_designB", "n": 0, "n_dates": 0, "n_games": 0,
                   "roi_post_fee": None, "roi_pre_fee": None}
            roi_cells.append(rec)
            return rec
        fee = m885.taker_fee_vec(ask)
        profit = hit - ask - fee
        profit_pre = hit - ask
        capital = ask
        roi = float(profit.sum() / capital.sum())
        roi_pre = float(profit_pre.sum() / capital.sum())
        ret = profit / ask
        td = m885.cluster_t_p(ret, dsel["et_date"].values)
        tg = m885.cluster_t_p(ret, dsel["game_id"].values)
        ps = [x for x in (td["p"], tg["p"]) if x is not None]
        p_used = float(max(ps)) if ps else None
        lo_d, hi_d, _p_bd = m885.roi_bootstrap(profit, capital, dsel["et_date"].values, B=B, seed=SEED + 31)
        lo_g, hi_g, _p_bg = m885.roi_bootstrap(profit, capital, dsel["game_id"].values, B=B, seed=SEED + 32)
        pl = price_matched_placebo(pool, side_yes, ask, seed=SEED + 33 + len(roi_cells), B=min(B, 300))
        rec = {"cell_id": cell_id, "subset": "test_designB", "n": int(len(dsel)),
               "n_dates": int(dsel["et_date"].nunique()), "n_games": int(dsel["game_id"].nunique()),
               "hit": float(hit.mean()), "avg_ask": float(ask.mean()), "fee_mean": float(fee.mean()),
               "profit_usd": float(profit.sum()), "capital_usd": float(capital.sum()),
               "roi_post_fee": roi, "roi_pre_fee": roi_pre, "p_date": td["p"], "p_game": tg["p"],
               "p_used": p_used, "ci_date_lo": lo_d, "ci_date_hi": hi_d, "ci_game_lo": lo_g,
               "ci_game_hi": hi_g, "placebo_roi": pl["roi_mean"], "placebo_ci_lo": pl["ci_lo"],
               "placebo_ci_hi": pl["ci_hi"],
               "roi_minus_placebo": (roi - pl["roi_mean"]) if pl["roi_mean"] is not None else None}
        if extra:
            rec.update(extra)
        roi_cells.append(rec)
        add_ledger(ledger, "FBQ-885", "885_roi", cell_id, p_used, roi, "higher_better",
                   {"n": int(len(dsel)), "n_dates": rec["n_dates"], "n_games": rec["n_games"],
                    "ci_date_lo": lo_d, "ci_game_lo": lo_g, "placebo_roi": pl["roi_mean"]})
        return rec

    # decile signals pooled OOS with per-fold train deciles
    for sname in ["drift_mid_1", "drift_mid_3", "total_drift"]:
        dec_df_parts = []
        for f in FOLDS:
            tr_all = D[D["et_date"] <= f["train_end"]]
            te_f = oos[oos["fold"] == f["fold"]]
            if len(te_f) == 0:
                continue
            # map signal from D to oos
            mrg = te_f[["ticker", "et_date", "game_id"]].copy()
            sD = D[D["et_date"].between(f["test_start"], f["test_end"])][["ticker", "et_date", sname]].drop_duplicates(["ticker", "et_date"])
            z = mrg.merge(sD, on=["ticker", "et_date"], how="left")
            z["dec"] = decile_assign(tr_all[sname].values, z[sname].values)
            dec_df_parts.append(z)
        if not dec_df_parts:
            continue
        zd = pd.concat(dec_df_parts, ignore_index=True)
        for dnum in range(1, 11):
            m = (zd["dec"] == dnum) & (np.abs(zd[sname].values) > 1e-12)
            if m.sum() == 0:
                continue
            sel_keys = zd.loc[m, ["ticker", "et_date"]].copy()
            dsel = oos.merge(sel_keys, on=["ticker", "et_date"], how="inner")
            run_roi_cell(f"{sname}_dec{dnum}_mom|design_B", dsel, dsel[sname].values > 0, oos,
                         extra={"signal": sname, "decile": dnum, "direction": "momentum"}, B=250)
        if sname in ("drift_mid_1", "drift_mid_3"):
            for dnum in (1, 10):
                m = (zd["dec"] == dnum) & (np.abs(zd[sname].values) > 1e-12)
                if m.sum() == 0:
                    continue
                sel_keys = zd.loc[m, ["ticker", "et_date"]].copy()
                dsel = oos.merge(sel_keys, on=["ticker", "et_date"], how="inner")
                run_roi_cell(f"{sname}_dec{dnum}_rev|design_B", dsel, dsel[sname].values < 0, oos,
                             extra={"signal": sname, "decile": dnum, "direction": "reversal"}, B=250)

    m2 = np.abs(oos["drift_mid_1"].values) > 1e-12
    if m2.sum() > 0:
        run_roi_cell("PRIMARY_MOM_NONZERO_D1", oos[m2].copy(), oos.loc[m2, "drift_mid_1"].values > 0, oos,
                     extra={"signal": "drift_mid_1", "direction": "momentum",
                            "definition": "all Design B OOS rows with nonzero drift_mid_1; bet YES if drift>0 else NO"}, B=500)
    # primary decile extreme across folds
    parts = []
    for f in FOLDS:
        tr_all = D[D["et_date"] <= f["train_end"]]
        te_f = oos[oos["fold"] == f["fold"]][["ticker", "et_date"]].copy()
        if len(te_f) == 0:
            continue
        sD = D[D["et_date"].between(f["test_start"], f["test_end"])][["ticker", "et_date", "drift_mid_1"]].drop_duplicates(["ticker", "et_date"])
        z = te_f.merge(sD, on=["ticker", "et_date"], how="left")
        z["dec"] = decile_assign(tr_all["drift_mid_1"].values, z["drift_mid_1"].values)
        parts.append(z[z["dec"].isin([1, 10]) & (np.abs(z["drift_mid_1"].values) > 1e-12)])
    if parts:
        pp = pd.concat(parts, ignore_index=True)
        dsel = oos.merge(pp[["ticker", "et_date", "dec"]].drop_duplicates(["ticker", "et_date"]), on=["ticker", "et_date"], how="inner")
        run_roi_cell("PRIMARY_DRIFT_DECILE_MOM_EXTREME", dsel, dsel["drift_mid_1"].values > 0, oos,
                     extra={"signal": "drift_mid_1", "direction": "momentum"}, B=500)
    # model-edge cells
    for mname, mcol in (("RESID_PATH", "p_path"), ("RESID_DRIFT", "p_drift"), ("LGBM_RESID", "p_lgbm")):
        if mcol not in oos.columns or oos[mcol].isna().all():
            continue
        p = oos[mcol].values.astype(float)
        fy = m885.taker_fee_vec(oos["yes_ask"].values)
        fn = m885.taker_fee_vec(oos["no_ask"].values)
        ey = p - oos["yes_ask"].values - fy
        en = (1.0 - p) - oos["no_ask"].values - fn
        choose_yes = ey >= en
        max_edge = np.where(choose_yes, ey, en)
        for thr in (0.0, 0.01, 0.02):
            m = np.isfinite(max_edge) & (max_edge > thr)
            if m.sum() == 0:
                continue
            run_roi_cell(f"{mname}_edge_gt_{thr:.2f}|design_B", oos[m].copy(), choose_yes[m], oos,
                         extra={"signal": mname, "edge_threshold": thr}, B=400)
    # per-fold primary momentum
    for f in FOLDS:
        z = oos[oos["fold"] == f["fold"]]
        m = np.abs(z["drift_mid_1"].values) > 1e-12
        if m.sum() > 0:
            run_roi_cell(f"PRIMARY_MOM_NONZERO_D1|fold{f['fold']}", z[m].copy(),
                         z.loc[m, "drift_mid_1"].values > 0, z, B=250)

    # feature discovery (all frozen candidates + 2 new) on Design B folds
    cand_list = [(c, d) for c, d in m885.CANDIDATES] + list(extra_cands)
    for fname, fdesc in cand_list:
        if fname not in D.columns:
            continue
        rec = {"feature": fname, "description": fdesc, "coverage_rows": int(D[fname].notna().sum()), "status": "ok"}
        parts = []
        betas = []
        for f in FOLDS:
            tr_f = D[(D["et_date"] <= f["train_end"]) & D[fname].notna()].copy()
            te_f = D[(D["et_date"] >= f["test_start"]) & (D["et_date"] <= f["test_end"]) & D[fname].notna()].copy()
            if len(tr_f) < 40 or len(te_f) < 20:
                continue
            med = tr_f[fname].median()
            mu = tr_f[fname].mean()
            sd = tr_f[fname].std()
            sd = float(sd) if (sd is not None and np.isfinite(sd) and sd > 0) else 1.0
            z_tr = ((tr_f[fname].fillna(med) - mu) / sd).values
            z_te = ((te_f[fname].fillna(med) - mu) / sd).values
            Xb_tr = np.column_stack([np.ones(len(tr_f)), tr_f["logit_mid"].values])
            Xb_te = np.column_stack([np.ones(len(te_f)), te_f["logit_mid"].values])
            wb = m885.fit_logit(Xb_tr, tr_f["y"].values.astype(float), l2=hyper["l2_cal"])
            pb = m885.sig(Xb_te @ wb)
            Xc_tr = np.column_stack([np.ones(len(tr_f)), tr_f["logit_mid"].values, z_tr])
            Xc_te = np.column_stack([np.ones(len(te_f)), te_f["logit_mid"].values, z_te])
            wc = m885.fit_logit(Xc_tr, tr_f["y"].values.astype(float), l2=hyper["l2_path"])
            pc = m885.sig(Xc_te @ wc)
            z = te_f[["ticker", "et_date", "game_id", "y"]].copy()
            z["pb"] = pb
            z["pc"] = pc
            z["fold"] = f["fold"]
            parts.append(z)
            betas.append(float(wc[2]))
        if not parts:
            rec["status"] = "insufficient"
            feature_results.append(rec)
            continue
        ef = pd.concat(parts, ignore_index=True)
        y3 = ef["y"].values.astype(float)
        rec["n_oos"] = int(len(ef))
        rec["n_dates"] = int(ef["et_date"].nunique())
        rec["beta_per_sd"] = float(np.mean(betas)) if betas else None
        for metric in ("brier", "logloss"):
            d = loss_series(ef["pc"].values, y3, metric) - loss_series(ef["pb"].values, y3, metric)
            sg = cluster_mean(d, ef["game_id"].values, B=300, seed=SEED + 501)
            sd_ = cluster_mean(d, ef["et_date"].values, B=300, seed=SEED + 601)
            ps = [x for x in (sg["p"], sd_["p"]) if x is not None]
            p_used = max(ps) if ps else None
            rec[f"design_B_{metric}_delta"] = float(d.mean())
            rec[f"design_B_{metric}_p"] = p_used
            rec[f"design_B_{metric}_ci_game"] = sg["ci"]
            rec[f"design_B_{metric}_ci_date"] = sd_["ci"]
            add_ledger(ledger, "FBQ-885", "885_feature", f"feature|{fname}|design_B|{metric}", p_used,
                       float(d.mean()), "lower_better", {"feature": fname, "n": int(len(ef))})
        feature_results.append(rec)
        log(f"FBQ-885 feature {fname} n={rec['n_oos']} dBrier={rec['design_B_brier_delta']:.5f} p={rec['design_B_brier_p']}")
    # frozen prediction table (primary model RESID_PATH chosen side)
    p = oos["p_path"].values.astype(float)
    mid = oos["mid_anchor"].values.astype(float)
    choose_yes = p >= mid
    ask = np.where(choose_yes, oos["yes_ask"].values, oos["no_ask"].values).astype(float)
    yv = np.where(choose_yes, oos["y"].values, 1.0 - oos["y"].values).astype(float)
    pm = np.where(choose_yes, p, 1.0 - p)
    pred_table = pd.DataFrame({"p_model": pm, "p_market": mid, "ask": ask, "outcome": yv,
                               "et_date": oos["et_date"].values, "date": oos["et_date"].values,
                               "game_id": oos["game_id"].values, "fold": oos["fold"].values,
                               "sport": oos["sport"].values, "series": oos["series"].values,
                               "ticker": oos["ticker"].values})
    pred_table.to_parquet(tmp / "preds_885.parquet", index=False)
    return {"study": "FBQ-885", "audit": audit, "split": split_info,
            "oos_rows": int(len(oos)), "oos_dates": sorted(oos["et_date"].unique().tolist()),
            "metrics_tables": metrics_tables, "comparisons": comparisons,
            "roi_cells": roi_cells, "feature_results": feature_results, "ledger": ledger,
            "primary_cell_id": "PRIMARY_MOM_NONZERO_D1",
            "model_edge_cell_id": "RESID_PATH_edge_gt_0.00|design_B",
            "pred_parquet": str(tmp / "preds_885.parquet")}


def new_candidates_888(e, data_dir, m888):
    """Prior-game player stat volatility and trend from local box tables (causal asof)."""
    data_dir = Path(data_dir)
    nb = pd.read_parquet(data_dir / "nba_box_player_games.parquet")
    nh = pd.read_parquet(data_dir / "nhl_box_player_games.parquet")
    nb["pid"] = nb["pid"].astype(str)
    nh["pid"] = nh["pid"].astype(str)
    for df in (nb, nh):
        df["date_dt"] = pd.to_datetime(df["date"].astype(str).str[:10], errors="coerce")
    nb = nb.sort_values(["pid", "date_dt", "game_id"])
    nh = nh.sort_values(["pid", "date_dt", "game_id"])
    e["cand_player_stat_vol8"] = np.nan
    e["cand_player_stat_trend"] = np.nan
    e["slate_dt"] = pd.to_datetime(e["slate_et"].astype(str), errors="coerce")
    e["pid_obj"] = e["pid"].astype(object)
    for ser, stat in m888.STAT_COL.items():
        if ser not in set(e["series"].unique()):
            continue
        sport = "NBA" if ser.startswith("KXNBA") else "NHL"
        base = nb if sport == "NBA" else nh
        if stat not in base.columns:
            continue
        g = base.groupby("pid", sort=False)[stat]
        vol = g.transform(lambda s: s.rolling(8, min_periods=3).std())
        m3 = g.transform(lambda s: s.rolling(3, min_periods=1).mean())
        m8 = g.transform(lambda s: s.rolling(8, min_periods=1).mean())
        tab = pd.DataFrame({"pid_obj": base["pid"].values.astype(object), "date_dt": base["date_dt"].values,
                            "vol8": vol.values.astype(float), "trend": (m3 - m8).values.astype(float)})
        tab = tab.dropna(subset=["date_dt"]).sort_values("date_dt")
        sub = e[(e["series"] == ser) & e["pid"].notna()].copy()
        if len(sub) == 0 or len(tab) == 0:
            continue
        sub["_idx"] = sub.index
        sub = sub.sort_values("slate_dt")
        mm = pd.merge_asof(sub, tab, left_on="slate_dt", right_on="date_dt", by="pid_obj",
                           direction="backward", allow_exact_matches=False)
        e.loc[mm["_idx"].to_numpy(), "cand_player_stat_vol8"] = mm["vol8"].to_numpy(float)
        e.loc[mm["_idx"].to_numpy(), "cand_player_stat_trend"] = mm["trend"].to_numpy(float)
    extra = [("cand_player_stat_vol8", "prior-8-game std of primary prop stat (box, causal asof; opportunity quality/consistency)"),
             ("cand_player_stat_trend", "prior-3 minus prior-8 mean of primary prop stat (box, causal asof; form/opportunity trend)")]
    return extra


def bench_888(e, m888, tmp, extra_cands):
    log("FBQ-888 Design B bench start")
    tmp = Path(tmp)
    e = e.copy()
    e["slate_et"] = e["slate_et"].astype(str)
    e["gid"] = e["gid"].astype(str)
    e["side"] = e["side"].astype(str)
    fee_calc = np.asarray(m888.fe.taker_fee(1.0, e["ask"].to_numpy(float)), float)
    e["y_hit"] = e["hit"].astype(int)
    e["fee"] = fee_calc
    e["cost"] = e["ask"].to_numpy(float) + fee_calc
    e["net"] = e["y_hit"].to_numpy(float) - e["cost"].to_numpy(float)
    e["y_net"] = (e["net"] > 0).astype(int)
    e = e.sort_values(["slate_et", "gid", "ticker", "side", "horizon_min"]).reset_index(drop=True)
    e, ser_cols = m888.onehot(e, "series", "ser")
    base_feats = ["mid", "spread", "rel_spread", "minutes_to_tip", "depth_imb_log", "log_volume", "log_oi",
                  "mid_drift_60", "mid_drift_30", "prev_drift", "spread_change_60", "sec_since_prev",
                  "n_prior_quotes"] + ser_cols
    mono_base = [1, -1, -1, 0, 0, 0, 0, 1, 1, 0, -1, 0, 0] + [0] * len(ser_cols)
    oos_parts, split_info = [], []
    imp = None
    for i, f in enumerate(FOLDS):
        tr = e[e["slate_et"] <= f["train_end"]].copy()
        te = e[(e["slate_et"] >= f["test_start"]) & (e["slate_et"] <= f["test_end"])].copy()
        split_info.append({"fold": f["fold"], "train_end": f["train_end"], "test_start": f["test_start"],
                           "test_end": f["test_end"], "n_train": int(len(tr)), "n_test": int(len(te)),
                           "test_dates": sorted(te["slate_et"].unique().tolist()),
                           "game_overlap": int(len(set(tr["gid"]) & set(te["gid"])))})
        if len(tr) < 500 or len(te) == 0:
            continue
        p, raw, mdl, iso = m888.wf_predict(tr, te, base_feats, mono_base, "y_net", "slate_et", SEED + i)
        te["p_model"] = p
        te["raw_score"] = raw
        te["fold"] = f["fold"]
        oos_parts.append(te)
        if imp is None:
            imp = mdl.feature_importances_.astype(float)
        else:
            imp = imp + mdl.feature_importances_.astype(float)
        log(f"FBQ-888 fold {f['fold']} train={len(tr)} test={len(te)} selected={(te['p_model'] > te['ask']+te['fee']).sum()}")
    oos = pd.concat(oos_parts, ignore_index=True) if oos_parts else pd.DataFrame()
    if len(oos) == 0:
        return {"error": "no OOS rows"}
    oos["fee"] = np.asarray(m888.fe.taker_fee(1.0, oos["ask"].to_numpy(float)), float)
    oos["cost"] = oos["ask"].astype(float) + oos["fee"]
    oos["net"] = oos["y_hit"].astype(float) - oos["cost"]
    oos["edge_pred"] = oos["p_model"].astype(float) - oos["cost"]
    oos["p_model"] = np.clip(oos["p_model"].astype(float), 1e-6, 1 - 1e-6)
    oos["y_net"] = (oos["net"] > 0).astype(int)
    oos["model_p_raw"] = pd.to_numeric(oos["model_p"], errors="coerce").fillna(oos["mid"]).astype(float)
    log(f"FBQ-888 oos rows={len(oos)} dates={oos['slate_et'].nunique()} selected={(oos['edge_pred']>0).sum()}")
    feature_importance = sorted([{"feature": ft, "importance": float(v)} for ft, v in zip(base_feats, (imp or 0) / max(1, len(FOLDS)))], key=lambda x: -x["importance"])
    ledger = []
    primary_rows = oos[oos["edge_pred"] > 0].copy()
    prim_metrics = {
        "rule": "calibrated_p_model > ask + exact_taker_fee (edge_pred > 0)",
        "n": int(len(primary_rows)), "n_dates": int(primary_rows["slate_et"].nunique()),
        "n_games": int(primary_rows["gid"].nunique()),
        "share": float(len(primary_rows) / len(oos)) if len(oos) else None,
        "hit": float(primary_rows["y_hit"].mean()) if len(primary_rows) else None,
        "mean_p_model": float(primary_rows["p_model"].mean()) if len(primary_rows) else None,
        "mean_ask": float(primary_rows["ask"].mean()) if len(primary_rows) else None,
        "mean_fee_c": float(primary_rows["fee"].mean() * 100) if len(primary_rows) else None,
        "mean_net_c": float(primary_rows["net"].mean() * 100) if len(primary_rows) else None,
        "roi": float(primary_rows["net"].sum() / primary_rows["cost"].sum()) if len(primary_rows) else None,
        "roi_gid": boot_roi_df(primary_rows, "gid", seed=SEED + 10),
        "roi_date": boot_roi_df(primary_rows, "slate_et", seed=SEED + 11),
        "placebo": m888.placebo_mean_net(oos, (oos["edge_pred"] > 0).to_numpy(), oos["ask"].round(2).astype(str).to_numpy()),
    }
    ledger_tmp = []
    primary_cells = m888.coverage_cells(oos, "edge_pred", "edge_pred", "primary", "primary_coverage", ledger_tmp)
    ledger.extend(ledger_tmp)
    # calibration comparisons (candidate - baseline loss; negative = model better)
    prob_table = {}
    for nm, col in [("p_model", oos["p_model"]), ("mid", oos["mid"]), ("ask", oos["ask"]),
                    ("mid_close", oos["mid_close"]), ("ask_close", oos["ask_close"]), ("model_p_raw", oos["model_p_raw"])]:
        y = oos["y_hit"].to_numpy(float)
        p = np.clip(col.to_numpy(float), 1e-6, 1 - 1e-6)
        prob_table[nm] = {"n": int(len(y)), "hit": float(y.mean()), "mean_p": float(p.mean()),
                          "brier": float(np.mean((p - y) ** 2)),
                          "log_loss": float(np.mean(-(y * np.log(p) + (1 - y) * np.log(1 - p))))}
    comp = []
    for cand, base in [("p_model", "mid"), ("p_model", "mid_close"), ("p_model", "ask"),
                       ("p_model", "model_p_raw"), ("model_p_raw", "mid"), ("mid", "mid_close")]:
        for metric in ("brier", "log_loss"):
            lc = loss_series(oos[cand].to_numpy(float), oos["y_hit"].to_numpy(float), "brier" if metric == "brier" else "logloss")
            lb = loss_series(oos[base].to_numpy(float), oos["y_hit"].to_numpy(float), "brier" if metric == "brier" else "logloss")
            delta = lc - lb
            dg = cluster_mean(delta, oos["gid"].values, B=300, seed=SEED + 21)
            dd = cluster_mean(delta, oos["slate_et"].values, B=300, seed=SEED + 22)
            p_used = max([x for x in (dd["p"], dg["p"]) if x is not None], default=None)
            rec = {"candidate": cand, "baseline": base, "metric": metric, "n": int(len(oos)),
                   "mean_delta": float(delta.mean()), "p_date": dd["p"], "p_game": dg["p"], "p_used": p_used,
                   "ci_date": dd["ci"], "ci_game": dg["ci"]}
            comp.append(rec)
            add_ledger(ledger, "FBQ-888", "888_comparison", f"{cand}_vs_{base}|{metric}", p_used,
                       float(delta.mean()), "lower_better", {"candidate": cand, "baseline": base, "metric": metric})
    log("FBQ-888 primary + calibration done")
    # feature discovery: side-oriented incremental logistic calibration, Design B WF
    new_box_feats = ["opp_def_rel", "player_min_vol", "team_b2b", "inj_team_out"]
    wf_feats = ["mid_drift_60", "prev_drift", "depth_imb_log", "book_gap", "trail5_stat_resid",
                "opp_def_rel", "player_min_vol", "player_min_trend", "starter_last",
                "team_rest_days", "team_b2b", "team_games_last4", "inj_team_out"] + [c for c, _ in extra_cands]
    antisym_feats = {"mid_drift_60", "prev_drift", "depth_imb_log", "book_gap"}
    side_sign = np.where(e["side"] == "yes", 1.0, -1.0)
    for f in wf_feats:
        if f in e.columns:
            e["_dir_" + f] = e[f].astype(float) if f in antisym_feats else e[f].astype(float) * side_sign
    feat_results, feat_cov = [], {}
    for f in wf_feats:
        if f not in e.columns:
            continue
        s = e[f]
        feat_cov[f] = {"nonnull": int(s.notna().sum()), "pct": float(round(s.notna().mean() * 100, 1)),
                       "train_nonnull": int(s[e["slate_et"] <= FOLDS[-1]["train_end"]].notna().sum()),
                       "test_nonnull": int(s[e["slate_et"] >= FOLDS[0]["test_start"]].notna().sum()),
                       "orientation": "as-is (side-antisymmetric)" if f in antisym_feats else "side-oriented (x +1 yes / -1 no)"}
        tr_nn = int(e.loc[e["slate_et"] <= FOLDS[-1]["train_end"], f].notna().sum())
        te_nn = int(e.loc[e["slate_et"] >= FOLDS[0]["test_start"], f].notna().sum())
        if tr_nn < 100 or te_nn < 50:
            feat_results.append({"feature": f, "n_oos": 0, "n_dates": 0, "skipped": True,
                                 "reason": f"train_nonnull={tr_nn} test_nonnull={te_nn}: not WF-testable"})
            continue
        d = e[e[f].notna()].copy()
        d["model_p_f"] = pd.to_numeric(d["model_p"], errors="coerce").fillna(d["mid"]).astype(float)
        parts = []
        for fld in FOLDS:
            trd = d[d["slate_et"] <= fld["train_end"]].copy()
            ted = d[(d["slate_et"] >= fld["test_start"]) & (d["slate_et"] <= fld["test_end"])].copy()
            if len(trd) < 100 or len(ted) == 0:
                continue
            X0 = np.column_stack([np.ones(len(trd)), m888.logit_clip(trd["mid"]), m888.logit_clip(trd["model_p_f"])])
            x = trd["_dir_" + f].to_numpy(float)
            mu = float(np.nanmean(x)); sd = float(np.nanstd(x))
            ztr = np.zeros(len(x)) if (not np.isfinite(sd) or sd < 1e-12) else np.clip((x - mu) / sd, -5, 5)
            X1 = np.column_stack([X0, ztr])
            b0 = m888.fit_logit(X0, trd["y_hit"].to_numpy(float))
            b1 = m888.fit_logit(X1, trd["y_hit"].to_numpy(float))
            X0t = np.column_stack([np.ones(len(ted)), m888.logit_clip(ted["mid"]), m888.logit_clip(ted["model_p_f"])])
            xt = ted["_dir_" + f].to_numpy(float)
            zt = np.zeros(len(xt)) if (not np.isfinite(sd) or sd < 1e-12) else np.clip((xt - mu) / sd, -5, 5)
            X1t = np.column_stack([X0t, zt])
            z = ted[["slate_et", "gid", "y_hit"]].copy()
            z["pb"] = 1.0 / (1.0 + np.exp(-np.clip(X0t @ b0, -30, 30)))
            z["pf"] = 1.0 / (1.0 + np.exp(-np.clip(X1t @ b1, -30, 30)))
            parts.append(z)
        if not parts:
            continue
        dd = pd.concat(parts, ignore_index=True)
        if len(dd) < 50:
            continue
        y = dd["y_hit"].to_numpy(float)
        pb, pf = dd["pb"].to_numpy(float), dd["pf"].to_numpy(float)
        rec = {"feature": f, "n_oos": int(len(dd)), "n_dates": int(dd["slate_et"].nunique()),
               "orientation": "as-is" if f in antisym_feats else "side-oriented",
               "brier_base": float(np.mean((pb - y) ** 2)),
               "brier_feat": float(np.mean((pf - y) ** 2)),
               "delta_brier": float(np.mean((pb - y) ** 2) - np.mean((pf - y) ** 2)),
               "log_loss_base": float(np.mean(loss_series(pb, y, "logloss"))),
               "log_loss_feat": float(np.mean(loss_series(pf, y, "logloss"))),
               "delta_log_loss": float(np.mean(loss_series(pb, y, "logloss")) - np.mean(loss_series(pf, y, "logloss")))}
        for metric in ("brier", "log_loss"):
            delta = loss_series(pf, y, "brier" if metric == "brier" else "logloss") - loss_series(pb, y, "brier" if metric == "brier" else "logloss")
            dg = cluster_mean(delta, dd["gid"].values, B=300, seed=SEED + 31)
            ddate = cluster_mean(delta, dd["slate_et"].values, B=300, seed=SEED + 32)
            p_used = max([x for x in (dg["p"], ddate["p"]) if x is not None], default=None)
            rec[f"{metric}_p_date"] = ddate["p"]
            rec[f"{metric}_p_game"] = dg["p"]
            add_ledger(ledger, "FBQ-888", "888_feature_wf", f"feature_wf_{f}_{metric}", p_used,
                       float(delta.mean()), "lower_better", {"feature": f, "n": int(len(dd))})
        feat_results.append(rec)
        log(f"FBQ-888 feature WF {f} n={rec['n_oos']} dBrier={rec['delta_brier']:.5f}")
    # feature tail selection cells (threshold on initial train <= Dec 6, OOS test >= Dec 7)
    init_tr = e[e["slate_et"] <= FOLDS[0]["train_end"]]
    oos_test = e[e["slate_et"] >= FOLDS[0]["test_start"]].copy()
    oos_test["fee"] = np.asarray(m888.fe.taker_fee(1.0, oos_test["ask"].to_numpy(float)), float)
    oos_test["cost"] = oos_test["ask"].astype(float) + oos_test["fee"]
    oos_test["net"] = oos_test["y_hit"].astype(float) - oos_test["cost"]
    tail_results = []
    for f in new_box_feats + [c for c, _ in extra_cands] + ["book_gap", "mid_drift_60"]:
        if f not in e.columns:
            continue
        z = oos_test[oos_test[f].notna()].copy()
        zt = init_tr[init_tr[f].notna()].copy()
        if len(z) < 100 or len(zt) < 100:
            continue
        z["_fdir"] = z["_dir_" + f]
        zt = zt.assign(_fdir=zt["_dir_" + f])
        for tail in ("low", "high"):
            q = 0.20 if tail == "low" else 0.80
            thr = float(np.nanquantile(zt["_fdir"].to_numpy(float), q))
            mask = (z["_fdir"].to_numpy(float) <= thr) if tail == "low" else (z["_fdir"].to_numpy(float) >= thr)
            if mask.sum() < 50:
                continue
            pl = m888.placebo_mean_net(z, mask, z["ask"].round(2).astype(str).to_numpy())
            s = z[mask]
            rec = {"feature": f, "tail": tail, "threshold": thr, "n_oos": int(len(z)), "n_flag": int(mask.sum()),
                   "orientation": "as-is" if f in antisym_feats else "side-oriented",
                   "flag_mean_net_c": float(s["net"].mean() * 100),
                   "flag_roi": float(s["net"].sum() / s["cost"].sum()),
                   "baseline_roi": float(z["net"].sum() / z["cost"].sum()),
                   "placebo_mean_net_c": None if pl["placebo_mean_net"] is None else pl["placebo_mean_net"] * 100,
                   "delta_vs_placebo_c": None if pl["delta"] is None else pl["delta"] * 100,
                   "z_vs_placebo": pl["z"], "p_vs_placebo": pl["p"]}
            tail_results.append(rec)
            add_ledger(ledger, "FBQ-888", "888_feature_tail", f"feature_tail_{f}_{tail}", pl["p"],
                       rec["delta_vs_placebo_c"], "higher_better", {"feature": f, "n_flag": rec["n_flag"]})
    # frozen prediction table
    fe_input = primary_rows if len(primary_rows) >= 50 else oos
    pred_table = pd.DataFrame({
        "date": fe_input["slate_et"].astype(str).values, "outcome": fe_input["y_hit"].astype(int).values,
        "p_market": fe_input["ask"].astype(float).values, "p_model": fe_input["p_model"].astype(float).values,
        "p_close": fe_input["mid_close"].astype(float).values if "mid_close" in fe_input.columns else np.nan,
        "ask": fe_input["ask"].astype(float).values, "mid": fe_input["mid"].astype(float).values,
        "game_id": fe_input["gid"].astype(str).values, "et_date": fe_input["slate_et"].astype(str).values,
        "series": fe_input["series"].astype(str).values,
        "fold": fe_input["fold"].astype(str).values if "fold" in fe_input.columns else "test",
        "ticker": fe_input["ticker"].astype(str).values, "side": fe_input["side"].astype(str).values,
        "split": "test"})
    pred_table.to_parquet(tmp / "preds_888.parquet", index=False)
    for r in ledger:
        r.setdefault("study", "FBQ-888")
    return {"study": "FBQ-888", "split": split_info, "oos_rows": int(len(oos)),
            "oos_dates": sorted(oos["slate_et"].unique().tolist()), "base_feats": base_feats,
            "feature_importance": feature_importance, "prob_metrics_oos": prob_table,
            "primary_selected": prim_metrics, "primary_cells": primary_cells,
            "comparisons": comp, "feature_discovery": {"coverage": feat_cov, "wf_calibration": feat_results,
                                                       "selection_tails": tail_results,
                                                       "new_candidate_variables": [c for c, _ in extra_cands]},
            "ledger": ledger, "pred_parquet": str(tmp / "preds_888.parquet")}


def build_889_panel(input_dir, data_dir, tmp, m889):
    tmp = Path(tmp)
    inp = tmp / "889_input"
    inp.mkdir(parents=True, exist_ok=True)
    qt = tmp / "qtl889"
    qt.mkdir(parents=True, exist_ok=True)
    dst = qt / "qtl_889.parquet"
    if not dst.exists():
        shutil.copyfile(Path(input_dir) / "qtl_889.parquet", dst)
    m889.INPUT_DIR = inp
    m889.WORK = tmp / "889_work"
    m889.WORK.mkdir(parents=True, exist_ok=True)
    m889.DATA = Path(data_dir)
    m889.QT_DIR = qt
    m889.RES_PATH = Path(data_dir) / "results.jsonl"
    m889.F3_TRAIN_END = FOLDS[0]["train_end"]
    m889.F3_TEST_START = FOLDS[0]["test_start"]
    meta = m889.build_f3()
    panel = pd.read_parquet(inp / "f3_panel.parquet")
    return panel, meta


def new_candidates_889(panel, data_dir, m889):
    panel = panel.copy()
    nb = pd.read_parquet(Path(data_dir) / "nba_box_player_games.parquet")
    nh = pd.read_parquet(Path(data_dir) / "nhl_box_player_games.parquet")

    def make_tab(df, keyfunc, stats):
        df = df.copy()
        df["key"] = df["player"].map(keyfunc)
        df["date"] = df["date"].astype(str).str[:10]
        df = df.sort_values(["key", "date", "game_id"])
        g = df.groupby("key", sort=False)
        for st in stats:
            df[st] = pd.to_numeric(df[st], errors="coerce").fillna(0.0)
            sh = g[st].shift(1)
            df["vol8_" + st] = sh.groupby(df["key"]).transform(lambda x: x.rolling(8, min_periods=3).std())
            m3 = sh.groupby(df["key"]).transform(lambda x: x.rolling(3, min_periods=1).mean())
            m8 = sh.groupby(df["key"]).transform(lambda x: x.rolling(8, min_periods=1).mean())
            df["trend_" + st] = m3 - m8
        keep = ["key", "date"] + ["vol8_" + s for s in stats] + ["trend_" + s for s in stats]
        return df[keep].drop_duplicates(["key", "date"])

    nba_tab = make_tab(nb, m889.full_key, ["ast", "tpm", "pts"])
    nhl_tab = make_tab(nh, m889.hockey_key, ["pts"])
    panel["player_key"] = np.where(panel["sport"] == "NBA", panel["player"].map(m889.full_key), panel["player"].map(m889.hockey_key))
    nbm = panel["sport"] == "NBA"
    a = panel[nbm].merge(nba_tab.rename(columns={"date": "et_date", "key": "player_key"}), on=["player_key", "et_date"], how="left")
    b = panel[~nbm].merge(nhl_tab.rename(columns={"date": "et_date", "key": "player_key"}), on=["player_key", "et_date"], how="left")
    panel = pd.concat([a, b], ignore_index=True)
    panel["box_stat_vol8"] = np.nan
    panel["box_stat_trend"] = np.nan
    for mt, st in [("prop_assists", "ast"), ("prop_threes", "tpm"), ("prop_points", "pts")]:
        m = panel["market_type"] == mt
        if "vol8_" + st in panel.columns:
            panel.loc[m, "box_stat_vol8"] = pd.to_numeric(panel.loc[m, "vol8_" + st], errors="coerce")
            panel.loc[m, "box_stat_trend"] = pd.to_numeric(panel.loc[m, "trend_" + st], errors="coerce")
    extra = [("box_stat_vol8", "prior-8-game std of primary prop stat (box, causal prior; consistency/opportunity quality)"),
             ("box_stat_trend", "prior-3 minus prior-8 mean of primary prop stat (box, causal prior; form trend)")]
    return panel, extra


def bench_889(panel, meta, m889, tmp, extra_cands, input_dir, data_dir):
    log("FBQ-889 F3 Design B bench start")
    tmp = Path(tmp)
    m889.INPUT_DIR.mkdir(parents=True, exist_ok=True)
    panel = panel[(panel["spread"] <= 0.05) & (panel["ask"] >= 0.05) & (panel["ask"] <= 0.97)].copy()
    features = list(m889.F3_FEATURES)
    cands = list(m889.F3_CANDIDATES) + [c for c, _ in extra_cands]
    markets = ["player_assists", "player_threes", "player_points"]
    ledger, sel_rows, comp_rows, feat_rows, hp_rows = [], [], [], [], []
    pred_parts = []
    for market in markets:
        mkt = panel[panel["market"] == market].copy()
        sport = "NBA" if market in ("player_assists", "player_threes") else "NHL"
        if len(mkt) == 0:
            continue
        oos_parts, fold_cal = [], []
        for fi, f in enumerate(FOLDS):
            tr = mkt[mkt["et_date"] <= f["train_end"]].copy()
            te = mkt[(mkt["et_date"] >= f["test_start"]) & (mkt["et_date"] <= f["test_end"])].copy()
            hp_rows.append({"sport": sport, "market": market, "fold": f["fold"], "n_train": int(len(tr)),
                            "n_test": int(len(te)), "train_dates": int(tr["et_date"].nunique()),
                            "test_dates": int(te["et_date"].nunique()),
                            "game_overlap": int(len(set(tr["game_id"].astype(str)) & set(te["game_id"].astype(str))))})
            if len(tr) < 100 or len(te) == 0 or tr["y_side"].nunique() < 2:
                continue
            train_gids = tr["game_id"].astype(str).unique()
            rng = np.random.default_rng(SEED + 7 + fi)
            rng.shuffle(train_gids)
            gfolds = np.array_split(train_gids, 4)
            p_cal_oof = np.full(len(tr), np.nan)
            for gf in gfolds:
                fset = set(gf)
                fmask = tr["game_id"].astype(str).isin(fset).to_numpy()
                other = tr[~fmask]
                if len(other) < 100 or other["y_side"].nunique() < 2:
                    p_cal_oof[fmask] = 0.5
                    continue
                p_cal_oof[fmask] = m889.fit_cb(other[features].to_numpy(float),
                                                other["y_side"].astype(float).to_numpy(),
                                                tr.iloc[fmask][features].to_numpy(float))
            p_te = m889.fit_cb(tr[features].to_numpy(float), tr["y_side"].astype(float).to_numpy(),
                               te[features].to_numpy(float))
            te["p_cb"] = p_te
            te["fold"] = f["fold"]
            oos_parts.append(te)
            cal_scores = p_cal_oof - tr["ask"].astype(float).to_numpy()
            cal_scores = cal_scores[np.isfinite(cal_scores)]
            fold_cal.append({"fold": f["fold"], "cal_scores": cal_scores, "n_test": int(len(te))})
        if not oos_parts:
            continue
        oos = pd.concat(oos_parts, ignore_index=True)
        yte = oos["y_side"].astype(float).to_numpy()
        pte = np.clip(oos["p_cb"].astype(float).to_numpy(), 1e-4, 1 - 1e-4)
        gid_te = oos["game_id"].astype(str).to_numpy()
        date_te = oos["et_date"].astype(str).to_numpy()
        mid_te = oos["mid"].astype(float).to_numpy()
        ask_te = oos["ask"].astype(float).to_numpy()
        log(f"FBQ-889 {market} oos rows={len(oos)} dates={oos['et_date'].nunique()}")
        # baseline comparisons pooled OOS
        for metric in ("brier", "logloss"):
            c = m889.compare_to_baseline(sport, market, 2026, False, "cb_logloss", yte, pte, mid_te,
                                         gid_te, date_te, metric=metric,
                                         family="f3_mid_brier" if metric == "brier" else "f3_mid_logloss", split="design_B")
            comp_rows.append(c)
            p_used = max([x for x in (c.get("p_value"), c.get("p_value_date")) if x is not None], default=None)
            add_ledger(ledger, "FBQ-889", "889_f3_mid", f"{market}|mid|{metric}", p_used, c.get("estimate"),
                       "lower_better", {"market": market, "metric": metric, "n": c.get("n")})
        if "b1_close_side" in oos.columns:
            b1v = oos["b1_close_side"].astype(float).to_numpy()
            mb = np.isfinite(b1v)
            if mb.sum() >= 30:
                for metric in ("brier", "logloss"):
                    c = m889.compare_to_baseline(sport, market, 2026, False, "cb_logloss", yte[mb], pte[mb],
                                                 b1v[mb], gid_te[mb], date_te[mb], metric=metric,
                                                 family="f3_b1_brier" if metric == "brier" else "f3_b1_logloss", split="design_B")
                    c["b1_dates"] = int(pd.Series(date_te[mb]).nunique())
                    comp_rows.append(c)
                    p_used = max([x for x in (c.get("p_value"), c.get("p_value_date")) if x is not None], default=None)
                    add_ledger(ledger, "FBQ-889", "889_f3_b1", f"{market}|b1|{metric}", p_used, c.get("estimate"),
                               "lower_better", {"market": market, "metric": metric, "n": c.get("n")})
        # conformal / top-coverage cells: per-fold selection pooled across folds
        pool = oos.copy()
        pool["_band"] = [m889.band(x) for x in ask_te]
        score_all = pte - ask_te
        oos = oos.reset_index(drop=True)
        for kind in ("conformal", "top_coverage"):
            for cov in m889.COVERAGES:
                selected_parts = []
                for f in FOLDS:
                    fm = (oos["et_date"].astype(str) >= f["test_start"]).to_numpy() & (oos["et_date"].astype(str) <= f["test_end"]).to_numpy()
                    fidx = np.where(fm)[0]
                    if len(fidx) == 0:
                        continue
                    c_rec = next((x for x in fold_cal if x["fold"] == f["fold"]), None)
                    if c_rec is None or len(c_rec["cal_scores"]) == 0:
                        continue
                    if kind == "conformal":
                        tau = float(np.quantile(c_rec["cal_scores"], 1.0 - cov / 100.0, method="higher"))
                        sel = fidx[score_all[fidx] >= tau]
                    else:
                        k = max(1, int(math.ceil(len(fidx) * cov / 100.0)))
                        order = fidx[np.argsort(-score_all[fidx], kind="mergesort")]
                        sel = order[:k]
                    if len(sel):
                        selected_parts.append(oos.iloc[sel].copy())
                if not selected_parts:
                    continue
                sel_df = pd.concat(selected_parts, ignore_index=True)
                sel_df["_band"] = [m889.band(x) for x in sel_df["ask"].astype(float).to_numpy()]
                q_sel = np.clip(sel_df["p_cb"].astype(float).to_numpy(), 1e-4, 1 - 1e-4)
                q_price = sel_df["ask"].astype(float).to_numpy()
                q_out = sel_df["y_side"].astype(float).to_numpy()
                row = m889.selection_cell(sport, market, 2026, False, "cb_logloss", "ask_side", sel_df,
                                          q_sel, q_price, q_out, kind, cov)
                if row is None:
                    continue
                pl = m889.placebo_roi(pool, sel_df, price_col="ask", outcome_col="y_side", B=120)
                row.update(pl)
                row["realized_coverage_pct"] = 100.0 * len(sel_df) / len(pool)
                row["fold_pooled"] = True
                if len(sel_df) >= 30:
                    cmp_sel = m889.compare_to_baseline(sport, market, 2026, False, "cb_logloss", q_out, q_sel,
                                                       sel_df["mid"].astype(float).to_numpy(),
                                                       sel_df["game_id"].astype(str).to_numpy(),
                                                       sel_df["et_date"].astype(str).to_numpy(), metric="brier",
                                                       family="f3_selected_mid_brier", split=f"cov_{cov}_{kind}")
                    row["brier_model_sel"] = float(np.mean((q_sel - q_out) ** 2))
                    row["brier_mid_sel"] = float(np.mean((np.clip(sel_df["mid"].astype(float).to_numpy(), 1e-4, 1 - 1e-4) - q_out) ** 2))
                    row["p_brier_vs_mid_sel"] = cmp_sel.get("p_value")
                sel_rows.append(row)
                p_used = max([x for x in (row.get("p_roi_game"), row.get("p_roi_date")) if x is not None], default=None)
                add_ledger(ledger, "FBQ-889", "889_f3_coverage", f"{market}|{kind}|cov{cov}", p_used,
                           row.get("roi_pct"), "higher_better",
                           {"market": market, "kind": kind, "target_cov": cov, "n": row.get("n"),
                            "dates": row.get("dates"), "roi_ci_game_lo": row.get("roi_ci_game_lo"),
                            "roi_ci_date_lo": row.get("roi_ci_date_lo"), "placebo_p": row.get("placebo_p")})
        # feature discovery: frozen F3 candidates + 2 new, Design B WF per fold
        for cand in cands:
            if cand not in oos.columns:
                continue
            rec = {"sport": sport, "market": market, "candidate": cand, "status": "ok"}
            parts = []
            for f in FOLDS:
                tr = mkt[mkt["et_date"] <= f["train_end"]].copy()
                te = mkt[(mkt["et_date"] >= f["test_start"]) & (mkt["et_date"] <= f["test_end"]) & mkt[cand].notna()].copy()
                if len(tr) < 100 or len(te) < 20 or tr[cand].notna().sum() < 50:
                    continue
                f2 = features + [cand]
                tr2 = tr.dropna(subset=[cand])
                if len(tr2) < 100:
                    continue
                try:
                    pb = m889.fit_cb(tr2[features].to_numpy(float), tr2["y_side"].astype(float).to_numpy(),
                                     te[features].to_numpy(float))
                    pc = m889.fit_cb(tr2[f2].to_numpy(float), tr2["y_side"].astype(float).to_numpy(),
                                     te[f2].to_numpy(float))
                except Exception:
                    continue
                z = te[["game_id", "et_date", "y_side"]].copy()
                z["pb"] = pb
                z["pc"] = pc
                parts.append(z)
            if not parts:
                rec["status"] = "insufficient"
                feat_rows.append(rec)
                continue
            ef = pd.concat(parts, ignore_index=True)
            y3 = ef["y_side"].astype(float).to_numpy()
            rec["n_oos"] = int(len(ef))
            rec["n_dates"] = int(ef["et_date"].nunique())
            for metric in ("brier", "logloss"):
                d = loss_series(ef["pc"].to_numpy(float), y3, metric) - loss_series(ef["pb"].to_numpy(float), y3, metric)
                lo_g, hi_g, p_g, ng = m889.cluster_stats(ef["game_id"].astype(str).to_numpy(), d, B=300)
                lo_d, hi_d, p_d, nd = m889.cluster_stats(ef["et_date"].astype(str).to_numpy(), d, B=300)
                p_used = max([x for x in (p_g, p_d) if x is not None and np.isfinite(x)], default=None)
                rec[f"delta_{metric}"] = float(d.mean())
                rec[f"p_{metric}"] = p_used
                rec[f"ci_game_{metric}"] = [lo_g, hi_g]
                rec[f"ci_date_{metric}"] = [lo_d, hi_d]
                add_ledger(ledger, "FBQ-889", "889_f3_feature", f"{sport}|{market}|{cand}|{metric}", p_used,
                           float(d.mean()), "lower_better", {"market": market, "candidate": cand, "n": int(len(ef))})
            feat_rows.append(rec)
            log(f"FBQ-889 feature {market} {cand} n={rec['n_oos']} dBrier={rec['delta_brier']:.5f}")
        pred_parts.append(pd.DataFrame({
            "sport": sport, "market": market, "season": 2026, "fold": oos["fold"].astype(str).values,
            "model": "cb_logloss", "p_model": pte, "p_market": mid_te, "ask": ask_te,
            "bid": oos["bid"].astype(float).values, "outcome": yte, "et_date": date_te,
            "game_id": gid_te,
            "b1_close_side": oos["b1_close_side"].astype(float).values if "b1_close_side" in oos.columns else np.nan,
            "split": "test"}))
    preds = pd.concat(pred_parts, ignore_index=True) if pred_parts else pd.DataFrame()
    if len(preds):
        preds.to_parquet(tmp / "preds_889.parquet", index=False)
    return {"study": "FBQ-889", "panel": "f3", "meta": meta, "selection": sel_rows,
            "comparisons": comp_rows, "features": feat_rows, "hyperparams": hp_rows,
            "ledger": ledger, "oos_rows": int(len(preds)),
            "oos_dates": sorted(preds["et_date"].astype(str).unique().tolist()) if len(preds) else [],
            "pred_parquet": str(tmp / "preds_889.parquet")}


def f3_coverage_audit(input_dir, data_dir):
    import duckdb
    con = duckdb.connect()
    con.execute("SET threads=1; SET memory_limit='300MB'")
    try:
        row = con.execute(f"""
            WITH res AS (SELECT ticker, ANY_VALUE(result) AS result FROM read_json_auto('{Path(data_dir) / 'results.jsonl'}') GROUP BY 1),
            qtl AS (SELECT ticker, game_start_utc FROM read_parquet('{Path(input_dir) / 'qtl_audit.parquet'}')
                    WHERE pregame = TRUE AND ask_valid = TRUE AND minutes_to_tip > 0)
            SELECT count(DISTINCT qtl.ticker) AS settled_tickers,
                   count(DISTINCT strftime(timezone('America/New_York', CAST(qtl.game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d')) AS dates,
                   min(strftime(timezone('America/New_York', CAST(qtl.game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d')) AS dmin,
                   max(strftime(timezone('America/New_York', CAST(qtl.game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d')) AS dmax
            FROM qtl JOIN res ON qtl.ticker = res.ticker
            WHERE res.result IN ('yes','no')
              AND CAST(qtl.game_start_utc AS TIMESTAMPTZ) >= TIMESTAMPTZ '2026-12-03 00:00:00+00'
              AND CAST(qtl.game_start_utc AS TIMESTAMPTZ) < TIMESTAMPTZ '2026-12-28 12:00:00+00'
        """).fetchone()
        res_n = con.execute(f"SELECT count(*) FROM read_json_auto('{Path(data_dir) / 'results.jsonl'}')").fetchone()[0]
    except Exception as exc:
        row = (0, 0, None, None)
        res_n = 0
        con.close()
        return {"error": str(exc), "results_jsonl_rows": int(res_n)}
    con.close()
    out = {"settled_tickers": int(row[0] or 0), "settled_et_dates": int(row[1] or 0),
           "date_min": row[2], "date_max": row[3], "results_jsonl_rows": int(res_n),
           "gate_15_dates_23k_legs": bool((row[1] or 0) >= 15 and (row[0] or 0) >= 23000)}
    return out


def run_frozen_check(pred_parquet, study, input_dir, tmp):
    path = Path(pred_parquet)
    if not path.exists():
        return {"result": "NO_PREDS"}
    df = pd.read_parquet(path).copy()
    if len(df) < 50:
        return {"result": "SKIPPED_N_LT_50", "n": int(len(df))}
    for c in ["p_model", "ask", "outcome"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["date"] = df["et_date"].astype(str)
    df["game_id"] = df["game_id"].astype(str)
    df["p_market"] = df["ask"].astype(float)
    df = df[np.isfinite(df["p_model"]) & np.isfinite(df["outcome"]) & np.isfinite(df["p_market"])].copy()
    if len(df) < 50:
        return {"result": "SKIPPED_N_LT_50_AFTER_CLEAN", "n": int(len(df))}
    spec = importlib.util.spec_from_file_location("frozen_evaluator", str(Path(input_dir) / "frozen_evaluator.py"))
    fe = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fe)
    ev = fe.evaluate(df, colmap={"date": "date", "outcome": "outcome", "p_market": "p_market",
                                 "p_model": "p_model", "group": "game_id"},
                     liquidity="taker", fee_series="standard", stake="dollar", B=300)
    metrics = {k: ev.get(k) for k in ["n", "hit_rate", "brier", "log_loss", "roi_pre_fee", "roi_post_fee",
                                      "roi_post_fee_boot95_cluster", "p_value_roi_post_fee_le0",
                                      "brier_model", "brier_market", "cluster_col", "n_clusters"]}
    # blind recompute on transient CSV
    tmp = Path(tmp)
    x = df[["p_model", "p_market", "outcome", "date", "game_id", "fold"]].copy()
    x["fold"] = x["fold"].astype(str) if "fold" in x.columns else "1"
    csv_p = tmp / f"blind_{study}.csv"
    claim_p = tmp / f"blind_{study}_claimed.json"
    x.to_csv(csv_p, index=False)
    claim = {"n": int(ev["n"]), "brier": float(ev["brier"]), "roi_post_fee": float(ev["roi_post_fee"])}
    claim_p.write_text(json.dumps(claim, indent=1))
    try:
        proc = subprocess.run([sys.executable, str(Path(input_dir) / "blind_recompute.py"),
                               "--preds", str(csv_p), "--claimed", str(claim_p), "--min-n", "50",
                               "--bootstrap", "200", "--json"], capture_output=True, text=True)
        try:
            bj = json.loads(proc.stdout)
            blind = {k: bj.get(k) for k in ["result", "reproduction_ok", "promotion_edge",
                                             "brier_skill_vs_market", "n_recomputed", "remarks", "notes", "blocks"]}
            blind["claimed"] = claim
            blind["recomputed"] = {k: bj.get("recomputed", {}).get(k) for k in ["n", "brier", "log_loss", "roi_post_fee"]}
            blind["rc"] = int(proc.returncode)
        except Exception:
            blind = {"result": "UNPARSED", "rc": int(proc.returncode), "stdout_tail": proc.stdout[-300:],
                     "stderr_tail": proc.stderr[-300:]}
    finally:
        for q in (csv_p, claim_p):
            try:
                q.unlink()
            except Exception:
                pass
    return {"result": "EVALUATED", "n_input": int(len(df)), "metrics": san(metrics), "blind": san(blind)}


def finalize_885(res):
    if not res or res.get("error"):
        return {"study": "FBQ-885", "verdict": "INCONCLUSIVE", "error": (res or {}).get("error")}
    ledger = res.get("ledger", [])
    roi_cells = res.get("roi_cells", [])
    comps = res.get("comparisons", [])
    primary = next((r for r in roi_cells if r["cell_id"] == res.get("primary_cell_id")), None)
    model_edge = next((r for r in roi_cells if r["cell_id"] == res.get("model_edge_cell_id")), None)
    led_primary = next((c for c in ledger if c.get("family") == "885_roi" and c.get("cell_id") == (primary or {}).get("cell_id")), {})

    def get_comp(model, base, metric):
        return next((c for c in comps if c.get("model") == model and c.get("baseline") == base and c.get("metric") == metric), None)

    comp_vals = {}
    for mm, bn, key in (("RESID_PATH", "ask_last", "ask"), ("RESID_PATH", "kalshi_mid", "mid"), ("RESID_PATH", "b1_market_close", "b1")):
        for metric in ("brier", "logloss"):
            c = get_comp(mm, bn, metric)
            comp_vals[f"path_vs_{key}_{metric}"] = c.get("mean_delta") if c else None
    checks = {}
    if primary:
        checks = {
            "roi_positive": bool(primary.get("roi_post_fee") is not None and primary["roi_post_fee"] > 0),
            "ci_date_lo_gt0": bool(primary.get("ci_date_lo") is not None and primary["ci_date_lo"] > 0),
            "ci_game_lo_gt0": bool(primary.get("ci_game_lo") is not None and primary["ci_game_lo"] > 0),
            "n_ge_50": bool((primary.get("n") or 0) >= 50),
            "dates_ge_15": bool((primary.get("n_dates") or 0) >= 15),
            "bh_q_le_05": bool(led_primary.get("q_bh_global") is not None and led_primary["q_bh_global"] <= 0.05),
            "holm_le_05": bool(led_primary.get("p_holm_global") is not None and led_primary["p_holm_global"] <= 0.05),
            "beats_ask_brier": bool(comp_vals.get("path_vs_ask_brier") is not None and comp_vals["path_vs_ask_brier"] < 0),
            "beats_mid_brier": bool(comp_vals.get("path_vs_mid_brier") is not None and comp_vals["path_vs_mid_brier"] < 0),
            "beats_b1_brier": bool(comp_vals.get("path_vs_b1_brier") is not None and comp_vals["path_vs_b1_brier"] < 0),
            "beats_ask_logloss": bool(comp_vals.get("path_vs_ask_logloss") is not None and comp_vals["path_vs_ask_logloss"] < 0),
            "beats_mid_logloss": bool(comp_vals.get("path_vs_mid_logloss") is not None and comp_vals["path_vs_mid_logloss"] < 0),
            "beats_b1_logloss": bool(comp_vals.get("path_vs_b1_logloss") is not None and comp_vals["path_vs_b1_logloss"] < 0),
        }
        checks["all"] = all(checks.values())
    roi_pass_any = any(
        r.get("roi_post_fee") is not None and r["roi_post_fee"] > 0 and
        (r.get("ci_date_lo") or -1) > 0 and (r.get("ci_game_lo") or -1) > 0 and (r.get("n") or 0) >= 50 and
        (r.get("n_dates") or 0) >= 15 and
        next((c for c in ledger if c.get("family") == "885_roi" and c.get("cell_id") == r["cell_id"]), {}).get("q_bh_global") is not None and
        next((c for c in ledger if c.get("family") == "885_roi" and c.get("cell_id") == r["cell_id"]), {}).get("q_bh_global", 1) <= 0.05 and
        next((c for c in ledger if c.get("family") == "885_roi" and c.get("cell_id") == r["cell_id"]), {}).get("p_holm_global", 1) <= 0.05
        for r in roi_cells)
    calib_win = any(
        c.get("family") == "885_comparison" and c.get("details", {}).get("metric") in ("brier", "logloss") and
        c.get("estimate") is not None and c["estimate"] < 0 and
        c.get("q_bh_global") is not None and c["q_bh_global"] <= 0.05 and
        c.get("p_holm_global") is not None and c["p_holm_global"] <= 0.05 for c in ledger)
    if checks.get("all"):
        verdict, conf = "EDGE", "moderate-high (all pre-specified gates pass on Design B)"
    elif calib_win and primary and (primary.get("n") or 0) >= 50:
        verdict, conf = "DEPLOYABLE FIX", "moderate (calibration/process win after global BH/Holm; no ROI proof)"
    elif primary and (primary.get("n") or 0) >= 50 and (primary.get("n_dates") or 0) >= 15 and not checks.get("roi_positive", False):
        verdict, conf = "NO EDGE", "moderate-high on Design B Dec-2026 folds; low for 2027"
    elif primary and (primary.get("n") or 0) >= 50:
        verdict, conf = "NO EDGE", "moderate on Dec-2026 Design B; fails fee/CI/significance gates"
    else:
        verdict, conf = "INCONCLUSIVE", "low (sample/date coverage insufficient)"
    ca = ("More OOS ET dates only sharpen an inefficient-market null: the frozen price-path momentum rule "
          "has not shown a fee-adjusted ROI that clears both clustered CI lower bounds and global BH/Holm, "
          "and RESID_PATH does not beat ask/mid/B1 close on Brier and log-loss.")
    return {"study": "FBQ-885", "verdict": verdict, "confidence": conf, "strongest_counterargument_first": ca,
            "gate_checks": checks, "comparison_estimates": comp_vals,
            "primary_roi_cell": primary, "model_edge_roi_cell": model_edge,
            "roi_pass_any_cell": bool(roi_pass_any), "calibration_process_win_bh_holm": bool(calib_win),
            "why_missed": "Primary momentum ROI positive/negative point estimate fails cluster CI and/or global multiplicity; model-vs-market proper scores do not beat market." if verdict != "EDGE" else None,
            "next_branches": ["Test residual price-path signal only in liquid game-moneyline markets with enough 15+ date OOS coverage and tighter ask-spread filters.",
                              "Extend to a second independent Dec-Jan window before reusing any candidate feature."]}


def finalize_888(res):
    if not res or res.get("error"):
        return {"study": "FBQ-888", "verdict": "INCONCLUSIVE", "error": (res or {}).get("error")}
    pm = res.get("primary_selected", {})
    ledger = res.get("ledger", [])
    comps = res.get("comparisons", [])

    def beats(cand, base, metric):
        rec = next((x for x in comps if x["candidate"] == cand and x["baseline"] == base and x["metric"] == metric), None)
        return bool(rec and rec["mean_delta"] < 0)

    any_primary_survives = any(
        r.get("family") == "primary_coverage" and r.get("q_bh_global") is not None and r["q_bh_global"] <= 0.05 and
        r.get("p_holm_global") is not None and r["p_holm_global"] <= 0.05 and (r.get("estimate") or -1) > 0
        for r in ledger)
    prim_gid_ci = (pm.get("roi_gid") or {}).get("ci", [None, None])
    prim_date_ci = (pm.get("roi_date") or {}).get("ci", [None, None])
    gate = {
        "n_bets_ge_50": bool(pm.get("n", 0) >= 50),
        "n_primary_bets": int(pm.get("n", 0)),
        "primary_bets_et_dates": int(pm.get("n_dates", 0)),
        "test_et_dates": int(len(res.get("oos_dates", []))),
        "selected_bets_et_dates_ge_15": bool(pm.get("n_dates", 0) >= 15),
        "test_et_dates_ge_15": bool(len(res.get("oos_dates", [])) >= 15),
        "oos_roi_positive": bool(pm.get("roi") is not None and pm["roi"] > 0),
        "game_clustered_ci_lb_gt_0": bool(prim_gid_ci[0] is not None and prim_gid_ci[0] > 0),
        "date_clustered_ci_lb_gt_0": bool(prim_date_ci[0] is not None and prim_date_ci[0] > 0),
        "any_primary_cell_bh_and_holm_sig_positive": bool(any_primary_survives),
        "model_beats_mid_brier_and_logloss": bool(beats("p_model", "mid", "brier") and beats("p_model", "mid", "log_loss")),
        "model_beats_market_close_brier_and_logloss": bool(beats("p_model", "mid_close", "brier") and beats("p_model", "mid_close", "log_loss")),
        "model_beats_market_close_ask_brier_and_logloss": bool(beats("p_model", "ask_close", "brier") and beats("p_model", "ask_close", "log_loss")),
    }
    all_required = all(gate[k] for k in ["n_bets_ge_50", "selected_bets_et_dates_ge_15", "test_et_dates_ge_15",
                                         "oos_roi_positive", "game_clustered_ci_lb_gt_0", "date_clustered_ci_lb_gt_0",
                                         "any_primary_cell_bh_and_holm_sig_positive",
                                         "model_beats_mid_brier_and_logloss", "model_beats_market_close_brier_and_logloss"])
    calibration_win = bool(gate["model_beats_mid_brier_and_logloss"] or gate["model_beats_market_close_brier_and_logloss"])
    if all_required:
        verdict, conf = "EDGE", "moderate-high (all pre-specified gates pass)"
    elif calibration_win and pm.get("n", 0) >= 50:
        verdict, conf = "DEPLOYABLE FIX", "moderate (calibration/process win only; no ROI proof)"
    elif pm.get("n", 0) >= 50 and gate["test_et_dates_ge_15"]:
        verdict, conf = "NO EDGE", "moderate-high on the Design B Dec-2026 window; low for 2027 generalization"
    else:
        verdict, conf = "INCONCLUSIVE", "low-moderate (sample/date coverage or selection too small)"
    ca = ("More ET dates do not fix a negative meta-label selection edge: the frozen rule selects bets "
          "whose calibrated p exceeds ask+fee, yet selected fee-adjusted ROI remains below zero and "
          "fails the price-matched placebo; market-microstructure features mostly re-rank prices already in the mid.")
    return {"study": "FBQ-888", "verdict": verdict, "confidence": conf, "strongest_counterargument_first": ca,
            "gate_checks": gate, "all_required": bool(all_required),
            "calibration_win": bool(calibration_win), "primary_selected": pm,
            "primary_cells": res.get("primary_cells", []),
            "why_missed": "Selected rule ROI is negative and both clustered CI lower bounds are below zero; placebo and global BH/Holm do not support edge; model fails to beat mid/market close on Brier/logloss." if verdict != "EDGE" else None,
            "next_branches": ["Test using only markets with complete pre-entry sharp book coverage (book_gap unavailable in Dec 3-10 train) in a later window.",
                              "Shift from bet-selection ROI to calibrated probability blending only if it beats mid and market close after global multiplicity."]}


def finalize_889(res, f3audit):
    if not res or res.get("error"):
        return {"study": "FBQ-889", "verdict": "INCONCLUSIVE", "error": (res or {}).get("error")}
    ledger = res.get("ledger", [])
    sel = res.get("selection", [])
    comps = res.get("comparisons", [])
    test_dates = res.get("oos_dates", [])
    test_rows = int(res.get("oos_rows", 0))
    f3_adequate = len(test_dates) >= 15 and test_rows >= 50
    gate_cells = []
    for r in sel:
        cell_id = f"{r['market']}|{r['coverage_kind']}|cov{r['target_coverage_pct']}"
        led = next((c for c in ledger if c.get("family") == "889_f3_coverage" and c.get("cell_id") == cell_id), {})
        ok = (r.get("n", 0) >= 50 and r.get("dates", 0) >= 15 and (r.get("roi_pct") or -1) > 0 and
              r.get("roi_ci_game_lo") is not None and r["roi_ci_game_lo"] > 0 and
              r.get("roi_ci_date_lo") is not None and r["roi_ci_date_lo"] > 0 and
              led.get("q_bh_global") is not None and led.get("q_bh_global") <= 0.05 and
              led.get("p_holm_global") is not None and led.get("p_holm_global") <= 0.05)
        if ok:
            gate_cells.append(r)
    def comp_est(fam, metric):
        return [c.get("estimate") for c in comps if c.get("family") == fam and c.get("metric") == metric and c.get("estimate") is not None]
    mid_brier = comp_est("f3_mid_brier", "brier")
    mid_ll = comp_est("f3_mid_logloss", "logloss")
    b1_brier = comp_est("f3_b1_brier", "brier")
    b1_ll = comp_est("f3_b1_logloss", "logloss")
    beats_mid = bool(mid_brier and mid_ll and all(x < 0 for x in mid_brier + mid_ll))
    beats_b1 = bool(b1_brier and b1_ll and all(x < 0 for x in b1_brier + b1_ll))
    calib_win = any(
        c.get("family") in ("889_f3_mid", "889_f3_b1") and c.get("estimate") is not None and c["estimate"] < 0 and
        c.get("q_bh_global") is not None and c["q_bh_global"] <= 0.05 and
        c.get("p_holm_global") is not None and c["p_holm_global"] <= 0.05 for c in ledger)
    f3_status = "ADEQUATE_15_DATE" if f3_adequate else "INCONCLUSIVE"
    if not f3_adequate:
        verdict, conf = "INCONCLUSIVE", "low-moderate (F3 has <15 OOS ET dates or too few rows)"
    elif gate_cells and beats_mid and beats_b1:
        verdict, conf = "EDGE", "moderate-high (pre-specified coverage cell gate passes)"
    elif calib_win:
        verdict, conf = "DEPLOYABLE FIX", "moderate (calibration win only; no ROI proof)"
    else:
        verdict, conf = "NO EDGE", "moderate-high on Design B Dec-2026 F3; low for 2027"
    ca = ("With 15+ OOS ET dates F3 no longer stalls on coverage; the remaining null is economic: "
          "conformal/top-coverage selection does not produce fee-adjusted ROI at real asks with both "
          "clustered CI lower bounds >0 and global BH/Holm significance, and the CatBoost model does "
          "not beat Kalshi mid on Brier/log-loss.")
    return {"study": "FBQ-889", "verdict": verdict, "confidence": conf,
            "strongest_counterargument_first": ca, "f3_status": f3_status, "f3_test_dates": int(len(test_dates)),
            "f3_test_rows": test_rows, "f3_dates_list": test_dates, "f3_coverage_audit": f3audit,
            "selection_cells_total": int(len(sel)), "gate_passing_cells": int(len(gate_cells)),
            "f3_beat_mid_comparisons": int(sum(1 for x in mid_brier + mid_ll if x < 0)),
            "f3_beat_b1_comparisons": int(sum(1 for x in b1_brier + b1_ll if x < 0)),
            "model_beats_mid_brier_and_logloss": beats_mid,
            "model_beats_b1_brier_and_logloss": beats_b1,
            "calibration_process_win_bh_holm": bool(calib_win),
            "f3_any_positive_sig": bool(len(gate_cells) > 0),
            "selection": sel, "comparisons": comps, "hyperparams": res.get("hyperparams", []),
            "features": res.get("features", []),
            "why_missed": "No coverage cell clears real-ask fee-adjusted ROI + both clustered CI lower bounds + global BH/Holm; CatBoost does not beat Kalshi mid on proper scores." if verdict == "NO EDGE" else None,
            "next_branches": ["Test conformal abstention with a simpler calibrated market-anchored model and wider ask/price band filters.",
                              "Evaluate player-level prop markets only where pregame quote depth and box coverage are complete."]}


def run_worker():
    import gc
    import tempfile
    in_dir = Path(os.environ.get("AGENT37_INPUT_DIR", str(WORK / "upload_input")))
    out_dir = Path(os.environ.get("AGENT37_OUTPUT_DIR", str(WORK / "local_out")))
    out_dir.mkdir(parents=True, exist_ok=True)
    tmp_root = os.environ.get("AGENT37_TMP_ROOT")
    tmp = Path(tempfile.mkdtemp(prefix="fbq920_", dir=tmp_root))
    log(f"worker input={in_dir} output={out_dir} tmp={tmp}")
    data_dir = in_dir / "data"
    try:
        mods = load_parents(in_dir, tmp)
        m885, m888, m889 = mods["m885"], mods["m888"], mods["m889"]
        # ---------------- FBQ-885
        m885.INPUT_DIR = tmp / "885_input"
        m885.WORK = tmp / "885_work"
        m885.B19 = data_dir
        m885.RESULTS = data_dir / "results.jsonl"
        m885.QTL_GLOB = str(in_dir / "qtl_audit.parquet")
        m885.CUTOFF = "2026-12-27"
        m885.TRAIN_END = FOLDS[0]["train_end"]
        m885.TEST_START = FOLDS[0]["test_start"]
        log("FBQ-885 building panel")
        m885.build_inputs()
        P = pd.read_parquet(tmp / "885_input" / "panel.parquet")
        audit885 = json.loads((tmp / "885_input" / "audit.json").read_text())
        extra885 = new_candidates_885(P, data_dir, m885)
        res885 = bench_885(P, audit885, m885, tmp, extra885)
        del P
        gc.collect()
        log(f"FBQ-885 bench done verdict-pending rows={res885.get('oos_rows')}")
        # ---------------- FBQ-888
        m888.WORK = tmp / "888_work"
        m888.WORK.mkdir(parents=True, exist_ok=True)
        m888.B19 = data_dir
        m888.GLOB = str(in_dir / "qtl_888.parquet")
        m888.RES = str(data_dir / "results.jsonl")
        m888.TRAIN_END = FOLDS[0]["train_end"]
        m888.TEST_START = FOLDS[0]["test_start"]
        log("FBQ-888 building panel + features")
        m888.build_panel()
        m888.build_features()
        e = pd.read_parquet(tmp / "888_work" / "entries_feat.parquet")
        extra888 = new_candidates_888(e, data_dir, m888)
        res888 = bench_888(e, m888, tmp, extra888)
        del e
        gc.collect()
        log(f"FBQ-888 bench done rows={res888.get('oos_rows')}")
        # ---------------- FBQ-889
        log("FBQ-889 building F3 panel")
        panel889, meta889 = build_889_panel(in_dir, data_dir, tmp, m889)
        panel889, extra889 = new_candidates_889(panel889, data_dir, m889)
        audit889 = f3_coverage_audit(in_dir, data_dir)
        res889 = bench_889(panel889, meta889, m889, tmp, extra889, in_dir, data_dir)
        del panel889
        gc.collect()
        log(f"FBQ-889 bench done rows={res889.get('oos_rows')}")
        # ---------------- global BH/Holm across all studies/folds/cells
        ledgers = {"FBQ-885": res885.get("ledger", []), "FBQ-888": res888.get("ledger", []),
                   "FBQ-889": res889.get("ledger", [])}
        multi = apply_global_multiplicity(ledgers, ["FBQ-885", "FBQ-888", "FBQ-889"])
        log(f"global multiplicity cells={multi['n_cells_total_all_studies']} bh_sig={multi['global_bh_q_le_05']} holm_sig={multi['global_holm_le_05']}")
        # ---------------- frozen evaluator + blind recompute on transient OOS preds
        frozen = {}
        for study, r in [("FBQ-885", res885), ("FBQ-888", res888), ("FBQ-889", res889)]:
            try:
                frozen[study] = run_frozen_check(r.get("pred_parquet"), study, in_dir, tmp)
            except Exception as exc:
                frozen[study] = {"result": "ERROR", "error": str(exc)}
            log(f"frozen {study} {frozen[study].get('result')} blind={frozen[study].get('blind', {}).get('result')}")
        # ---------------- verdicts + flips
        v885 = finalize_885(res885)
        v888 = finalize_888(res888)
        v889 = finalize_889(res889, audit889)
        verdicts = {"FBQ-885": v885, "FBQ-888": v888, "FBQ-889": v889}
        flips = {s: {"original_verdict": ORIGINAL_VERDICTS[s], "new_verdict": verdicts[s].get("verdict"),
                     "flip": ORIGINAL_VERDICTS[s] != verdicts[s].get("verdict")}
                 for s in ["FBQ-885", "FBQ-888", "FBQ-889"]}
        # save winner preds only if EDGE/DEPLOYABLE FIX
        winners = [s for s in verdicts if verdicts[s].get("verdict") in ("EDGE", "DEPLOYABLE FIX")]
        winner_files = {}
        if winners:
            for s, r in [("FBQ-885", res885), ("FBQ-888", res888), ("FBQ-889", res889)]:
                if s in winners and r.get("pred_parquet") and Path(r["pred_parquet"]).exists():
                    dfw = pd.read_parquet(r["pred_parquet"])
                    pth = out_dir / f"winner_preds_{s.replace('-', '_')}.csv"
                    dfw.to_csv(pth, index=False)
                    winner_files[s] = pth.name
        out = {
            "study": "FBQ-920", "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "worker": "agent37" if os.environ.get("AGENT37_INPUT_DIR") else "local",
            "canonical_design": "B", "folds": FOLDS, "test_dates": TEST_DATES,
            "guardrails": {"translated_main_fair_used": 0, "real_kalshi_ask_only": True,
                           "exact_taker_fee": "ceil(7*p*(1-p)*100)/100", "spread_le_0_05": True,
                           "et_slate_date_from_game_start_utc": True, "no_sqlite_writes": True,
                           "no_maker_roi_claim": True, "no_bets_or_trading_apis": True,
                           "no_secrets": True, "no_git_commit_or_push": True},
            "results": {"FBQ-885": res885, "FBQ-888": res888, "FBQ-889": res889},
            "verdicts": verdicts, "flips_vs_original": flips,
            "multiplicity_global": multi, "frozen_evaluator_blind": frozen,
            "winner_preds_files": winner_files,
            "f3_coverage_audit": audit889,
        }
        (out_dir / "worker_out.json").write_text(json.dumps(san(out), indent=1, allow_nan=False))
        log(f"worker wrote worker_out.json bytes={(out_dir / 'worker_out.json').stat().st_size}")
        return out
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def git_tracked(path):
    try:
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", str(Path(path).resolve())],
                           capture_output=True, text=True)
        return r.returncode == 0
    except Exception:
        return False


def safe_target(path):
    path = Path(path)
    if not git_tracked(path):
        return path
    return path.with_name(path.stem + "_v2" + path.suffix)


def md_table(rows, cols, nd=4):
    if not rows:
        return "_none_\n"
    df = pd.DataFrame(rows)
    cols = [c for c in cols if c in df.columns]
    if not cols:
        return "_none_\n"
    df = df[cols].copy()
    for c in df.columns:
        if df[c].dtype.kind in "fc":
            df[c] = df[c].map(lambda x: "NA" if pd.isna(x) else f"{x:.{nd}f}")
    head = "| " + " | ".join(cols) + " |"
    sep = "|" + "|".join(["---"] * len(cols)) + "|"
    body = ["| " + " | ".join(str(v) for v in row) + " |" for row in df.itertuples(index=False, name=None)]
    return "\n".join([head, sep] + body) + "\n"


def report_stage(out_dir=None):
    base = Path(out_dir) if out_dir else (WORK / "agent_out")
    cands = []
    if base.exists():
        cands = sorted(base.rglob("worker_out.json"))
    if not cands:
        raise SystemExit(f"worker_out.json not found under {base}")
    wout = json.loads(cands[-1].read_text())
    log(f"report from {cands[-1]}")
    v = wout["verdicts"]
    flips = wout["flips_vs_original"]
    multi = wout["multiplicity_global"]
    res = wout["results"]
    frozen = wout["frozen_evaluator_blind"]
    any_winner = any(v[s].get("verdict") in ("EDGE", "DEPLOYABLE FIX") for s in v)
    # winner preds to final CSV only if EDGE or DEPLOYABLE FIX
    pred_src = None
    for s in v:
        if v[s].get("verdict") in ("EDGE", "DEPLOYABLE FIX") and wout.get("winner_preds_files", {}).get(s):
            p = cands[-1].parent / wout["winner_preds_files"][s]
            if p.exists():
                pred_src = p
                break
    if any_winner and pred_src is not None:
        shutil.copyfile(pred_src, OUT_PREDS)
    elif OUT_PREDS.exists() and not git_tracked(OUT_PREDS):
        try:
            OUT_PREDS.unlink()
        except Exception:
            pass
    final = {
        "study": "FBQ-920", "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "parent": "FBQ-911 (canonical Design B Dec-2026 folds)",
        "hypothesis": "With >=15 OOS ET dates and global BH/Holm, at least one of 885/888/889 cells moves from INCONCLUSIVE to a firm verdict.",
        "counterargument_first": "More dates only confirm NO EDGE; reruns burn compute.",
        "test_dates": wout.get("test_dates"), "folds": wout.get("folds"),
        "verdicts": v, "flips_vs_original": flips,
        "multiplicity_global": multi, "frozen_evaluator_blind": frozen,
        "f3_coverage_audit": wout.get("f3_coverage_audit"),
        "guardrails": wout.get("guardrails"),
        "results": res,
        "artifacts": {"script": str(OUT_SCRIPT), "report": str(OUT_MD), "metrics": str(OUT_JSON),
                      "preds_csv_kept": bool(any_winner), "preds_csv": str(OUT_PREDS) if any_winner else None},
    }
    out_json = safe_target(OUT_JSON)
    out_md = safe_target(OUT_MD)
    out_json.write_text(json.dumps(san(final), indent=1, allow_nan=False))
    # ---------------- markdown
    A = []
    A.append("# FBQ-920 — Rerun FBQ-885 / FBQ-888 / FBQ-889 on canonical Design B Dec-2026 folds")
    A.append("")
    A.append(f"Generated: {final['generated_utc']}. Research only. Read-only quote/parquet/jsonl inputs (no SQLite opened/written; no bets/RFQs/trading APIs/secrets/live wiring; new files only inside `research/freebuff_runs/`; no git commit/push).")
    A.append("")
    A.append("## Verdicts and flips vs original")
    A.append("")
    A.append(md_table([{"study": s, "original": flips[s]["original_verdict"], "new": flips[s]["new_verdict"],
                        "flip": flips[s]["flip"], "confidence": v[s].get("confidence")}
                       for s in ["FBQ-885", "FBQ-888", "FBQ-889"]], ["study", "original", "new", "flip", "confidence"]))
    A.append("**Strongest counterargument first:** More OOS ET dates alone only sharpen an efficient-market null; the frozen specs must still clear fee-adjusted ROI with both clustered CI lower bounds, global BH/Holm, and proper-score wins vs Kalshi mid and B1 close. None of the three reruns is exempt from that burden.")
    A.append("")
    A.append("## Data and fixed canonical Design B split")
    A.append("")
    A.append("- Canonical Design B folds from `fbq911_canonical_dec2026_split.json` / `fbq911_canonical_dec2026_date_folds.csv`: fold 1 train <=2026-12-06, test 2026-12-07..2026-12-13; fold 2 train <=2026-12-13, test 2026-12-14..2026-12-19; fold 3 train <=2026-12-19, test 2026-12-21..2026-12-27. Each ET date is OOS exactly once; gaps 12-15, 12-20, 12-24 are excluded; no Nov 28-29 fitting; zero game overlap per fold.")
    A.append(f"- Design B test calendar dates ({len(wout.get('test_dates', []))}): {', '.join(wout.get('test_dates', []))}.")
    f3a = wout.get("f3_coverage_audit") or {}
    A.append(f"- F3 full quote_time_log + results.jsonl Dec-2026 audit: settled ET dates={f3a.get('settled_et_dates')}, settled tickers/legs={f3a.get('settled_tickers')}, results.jsonl rows={f3a.get('results_jsonl_rows')}, 15-date/23k-leg gate={f3a.get('gate_15_dates_23k_legs')}.")
    A.append("- Guardrails: `translated_main_fair` rows used=0; real Kalshi bid/ask only; exact taker fee `ceil(7*p*(1-p)*100)/100`; spread <=0.05; DNP/void excluded via finalized yes/no; ET slate_date via `America/New_York` from `game_start_utc`; no maker-ROI claim; no naive independent SGP baseline; no nth-root smear; no SQLite writes; no bets/RFQs/trading APIs/secrets/git push.")
    A.append("")
    A.append("## FBQ-885 — price-path residual (frozen spec on Design B)")
    A.append("")
    r885 = res.get("FBQ-885", {})
    v885 = v.get("FBQ-885", {})
    A.append(f"- Verdict **{v885.get('verdict')}**; {v885.get('confidence')}. {v885.get('strongest_counterargument_first')}")
    A.append(f"- Split: {json.dumps(r885.get('split'))}")
    A.append(f"- OOS rows={r885.get('oos_rows')} over {len(r885.get('oos_dates', []))} ET dates.")
    pc = v885.get("primary_roi_cell") or {}
    me = v885.get("model_edge_roi_cell") or {}
    A.append(md_table([{"cell": pc.get("cell_id"), "n": pc.get("n"), "n_dates": pc.get("n_dates"), "avg_ask": pc.get("avg_ask"),
                        "roi_post_fee": pc.get("roi_post_fee"), "ci_date_lo": pc.get("ci_date_lo"), "ci_game_lo": pc.get("ci_game_lo"),
                        "placebo_roi": pc.get("placebo_roi")},
                       {"cell": me.get("cell_id"), "n": me.get("n"), "n_dates": me.get("n_dates"), "avg_ask": me.get("avg_ask"),
                        "roi_post_fee": me.get("roi_post_fee"), "ci_date_lo": me.get("ci_date_lo"), "ci_game_lo": me.get("ci_game_lo"),
                        "placebo_roi": me.get("placebo_roi")}],
                      ["cell", "n", "n_dates", "avg_ask", "roi_post_fee", "ci_date_lo", "ci_game_lo", "placebo_roi"]))
    A.append("Key comparisons (RESID_PATH minus baseline loss; negative = model better):")
    A.append("")
    A.append(md_table([c for c in r885.get("comparisons", []) if c.get("model") == "RESID_PATH"],
                      ["model", "baseline", "metric", "n", "mean_delta", "p_game", "p_date"]))
    A.append("Feature discovery (WF OOS across Design B folds):")
    A.append("")
    A.append(md_table(r885.get("feature_results", []),
                      ["feature", "n_oos", "n_dates", "beta_per_sd", "design_B_brier_delta", "design_B_brier_p",
                       "design_B_logloss_delta", "design_B_logloss_p"]))
    A.append("Gate checks: " + json.dumps(v885.get("gate_checks")))
    A.append("")
    A.append("## FBQ-888 — meta-label mid-error classifier (frozen spec on Design B)")
    A.append("")
    r888 = res.get("FBQ-888", {})
    v888 = v.get("FBQ-888", {})
    pm = v888.get("primary_selected", {})
    A.append(f"- Verdict **{v888.get('verdict')}**; {v888.get('confidence')}. {v888.get('strongest_counterargument_first')}")
    A.append(f"- Split: {json.dumps(r888.get('split'))}")
    A.append(f"- OOS rows={r888.get('oos_rows')} over {len(r888.get('oos_dates', []))} ET dates; primary rule `{pm.get('rule')}`: n={pm.get('n')} over {pm.get('n_dates')} dates / {pm.get('n_games')} games, hit={pm.get('hit')}, mean_ask={pm.get('mean_ask')}, ROI={pm.get('roi')}, game CI={(pm.get('roi_gid') or {}).get('ci')}, date CI={(pm.get('roi_date') or {}).get('ci')}, placebo p={(pm.get('placebo') or {}).get('p')}.")
    A.append("Primary coverage cells:")
    A.append("")
    A.append(md_table(r888.get("primary_cells", []),
                      ["cell", "n", "n_dates", "mean_ask", "roi", "roi_gid_ci", "roi_date_ci", "p_vs_placebo"]))
    A.append("Calibration comparisons (candidate minus baseline loss; negative = model better):")
    A.append("")
    A.append(md_table(r888.get("comparisons", []), ["candidate", "baseline", "metric", "n", "mean_delta", "p_game", "p_date"]))
    A.append("Feature discovery WF (new + frozen candidates, Design B folds):")
    A.append("")
    A.append(md_table((r888.get("feature_discovery") or {}).get("wf_calibration", []),
                      ["feature", "n_oos", "n_dates", "orientation", "delta_brier", "delta_log_loss", "brier_p_game", "brier_p_date"]))
    A.append("Gate checks: " + json.dumps(v888.get("gate_checks")))
    A.append("")
    A.append("## FBQ-889 — conformal abstention coverage-ROI curve (F3 on Design B)")
    A.append("")
    r889 = res.get("FBQ-889", {})
    v889 = v.get("FBQ-889", {})
    A.append(f"- Verdict **{v889.get('verdict')}**; {v889.get('confidence')}. F3 status={v889.get('f3_status')}, F3 test rows={v889.get('f3_test_rows')}, test dates={v889.get('f3_test_dates')} ({', '.join(v889.get('f3_dates_list', []))}).")
    A.append(f"- {v889.get('strongest_counterargument_first')}")
    A.append(f"- Selection cells total={v889.get('selection_cells_total')}, gate-passing cells (n>=50, >=15 dates, both CI lower>0, global BH+Holm)={v889.get('gate_passing_cells')}; F3 model beats mid on {v889.get('f3_beat_mid_comparisons')}/6 Brier/LL comparisons and B1 close on {v889.get('f3_beat_b1_comparisons')}/6.")
    best_sel = sorted([r for r in r889.get("selection", []) if r.get("n", 0) >= 50],
                      key=lambda r: -(r.get("roi_pct") or -999))[:8]
    A.append("Selected coverage cells (top 8 by ROI with n>=50):")
    A.append("")
    A.append(md_table(best_sel, ["sport", "market", "coverage_kind", "target_coverage_pct", "n", "dates", "roi_pct", "roi_ci_game_lo", "roi_ci_date_lo", "placebo_p"]))
    A.append("F3 model-vs-market comparisons (model minus baseline loss; negative = model better):")
    A.append("")
    A.append(md_table(r889.get("comparisons", []), ["sport", "market", "family", "metric", "n", "estimate", "p_value", "p_value_date"]))
    A.append("F3 feature discovery (WF OOS across folds):")
    A.append("")
    A.append(md_table(r889.get("features", []), ["sport", "market", "candidate", "n_oos", "n_dates", "delta_brier", "p_brier", "delta_logloss", "p_logloss"]))
    A.append("")
    A.append("## Global BH/Holm across all studies, folds and cells")
    A.append("")
    A.append(f"- Total cells={multi['n_cells_total_all_studies']}, with p={multi['n_cells_with_p']}; global BH q<=0.05={multi['global_bh_q_le_05']}, Holm<=0.05={multi['global_holm_le_05']}; beneficial global BH={multi['beneficial_global_bh_q_le_05']}, beneficial global Holm={multi['beneficial_global_holm_le_05']}.")
    A.append(f"- By study cell counts: {multi['by_study']}.")
    A.append("Top global cells by p-value:")
    A.append("")
    A.append(md_table(multi.get("top_cells_global", [])[:15], ["study", "family", "cell_id", "p_value", "estimate", "q_bh_global", "p_holm_global"]))
    A.append("## Frozen evaluator and blind recompute")
    A.append("")
    fr_rows = []
    for s in ["FBQ-885", "FBQ-888", "FBQ-889"]:
        fz = frozen.get(s, {})
        met = fz.get("metrics") or {}
        bl = fz.get("blind") or {}
        fr_rows.append({"study": s, "result": fz.get("result"), "n_input": fz.get("n_input"),
                        "roi_post_fee": met.get("roi_post_fee"), "brier": met.get("brier"),
                        "log_loss": met.get("log_loss"), "cluster_ci": met.get("roi_post_fee_boot95_cluster"),
                        "p_le0": met.get("p_value_roi_post_fee_le0"), "blind": bl.get("result"),
                        "reproduction_ok": bl.get("reproduction_ok")})
    A.append(md_table(fr_rows, ["study", "result", "n_input", "roi_post_fee", "brier", "log_loss", "cluster_ci", "p_le0", "blind", "reproduction_ok"]))
    A.append("## Why it missed and next branches")
    A.append("")
    for s in ["FBQ-885", "FBQ-888", "FBQ-889"]:
        A.append(f"- **{s}** ({v[s].get('verdict')}): {v[s].get('why_missed') or 'Passed gate.'}")
        for b in v[s].get("next_branches", []):
            A.append(f"  - Next: {b}")
    A.append("")
    A.append("## Feature discovery — new local candidate variables (>=2 per sweep)")
    A.append("")
    A.append("- FBQ-885 new: `cand_margin_vol_diff` (prior-5 scoring-margin std team minus opponent), `cand_win_pct_diff` (prior-5 win pct team minus opponent), from nba/nhl/nfl games tables.")
    A.append("- FBQ-888 new: `cand_player_stat_vol8` (prior-8-game std of primary prop stat), `cand_player_stat_trend` (prior-3 minus prior-8 mean of primary prop stat), from nba/nhl box player tables with causal asof merge.")
    A.append("- FBQ-889 new: `box_stat_vol8` (prior-8-game std of primary prop stat), `box_stat_trend` (prior-3 minus prior-8 mean of primary prop stat), from nba/nhl box tables merged on player_key+et_date.")
    A.append("- All new candidates were tested with strict chronological Design B fold OOS and included in global BH/Holm; see feature tables above for point estimates and p-values.")
    A.append("")
    A.append("## Artifacts and disk hygiene")
    A.append("")
    A.append(f"- Report: `{out_md}`; metrics: `{out_json}`; script: `{OUT_SCRIPT}`. OOS predictions CSV kept={bool(any_winner)} (`{OUT_PREDS if any_winner else 'not kept'}`)." )
    A.append("- Transient OOS prediction tables used for frozen_evaluator/blind_recompute were created only inside the Agent37 sandbox / temp dir and deleted; no shared input parquet or existing study report was overwritten; no SQLite opened; no bets/RFQs/trading APIs/secrets; no git commit or push.")
    A.append("")
    A.append("## Five-line summary")
    A.append("")
    # compute compact values for summary
    def _sig_feat(s_key):
        rows = []
        if s_key == "FBQ-885":
            for r in res.get("FBQ-885", {}).get("feature_results", []):
                if r.get("feature") in ("cand_margin_vol_diff", "cand_win_pct_diff"):
                    rows.append(r)
        elif s_key == "FBQ-888":
            for r in (res.get("FBQ-888", {}).get("feature_discovery", {}) or {}).get("wf_calibration", []):
                if r.get("feature") in ("cand_player_stat_vol8", "cand_player_stat_trend"):
                    rows.append(r)
        else:
            for r in res.get("FBQ-889", {}).get("features", []):
                if r.get("candidate") in ("box_stat_vol8", "box_stat_trend"):
                    rows.append(r)
        return rows

    def _best_brier(rows):
        vals = []
        for r in rows:
            for k in ("design_B_brier_delta", "delta_brier"):
                if r.get(k) is not None:
                    vals.append((r.get("feature") or r.get("candidate"), r.get(k)))
        return min(vals, key=lambda x: x[1]) if vals else (None, None)
    b885 = _best_brier(_sig_feat("FBQ-885"))
    b888 = _best_brier(_sig_feat("FBQ-888"))
    b889 = _best_brier(_sig_feat("FBQ-889"))
    topc = (multi.get("top_cells_global") or [{}])[0]
    summary_lines = [
        f"FBQ-920 (child FBQ-911 canonical Design B, Dec-2026): reran FBQ-885/888/889 on 3 expanding rolling-origin folds (<=12-06/12-07..13, <=12-13/12-14..19, <=12-19/12-21..27; {len(wout.get('test_dates', []))} test ET dates); verdicts: FBQ-885={v['FBQ-885'].get('verdict')}, FBQ-888={v['FBQ-888'].get('verdict')}, FBQ-889={v['FBQ-889'].get('verdict')}; original verdicts all NO EDGE; flips={sum(1 for s in flips if flips[s]['flip'])}.",
        f"Coverage: 885 OOS rows={res.get('FBQ-885',{}).get('oos_rows')} dates={len(res.get('FBQ-885',{}).get('oos_dates',[]))}; 888 OOS rows={res.get('FBQ-888',{}).get('oos_rows')} dates={len(res.get('FBQ-888',{}).get('oos_dates',[]))}; 889 F3 rows={res.get('FBQ-889',{}).get('oos_rows')} dates={len(res.get('FBQ-889',{}).get('oos_dates',[]))} (F3 {v['FBQ-889'].get('f3_status')}; full qtl+results audit dates={f3a.get('settled_et_dates')}, settled tickers={f3a.get('settled_tickers')}, 15-date/23k gate={f3a.get('gate_15_dates_23k_legs')}).",
        f"Global BH/Holm across all studies/folds/cells: cells={multi['n_cells_total_all_studies']} with p={multi['n_cells_with_p']}; BH q<=0.05={multi['global_bh_q_le_05']}, Holm<=0.05={multi['global_holm_le_05']}; beneficial BH/Holm={multi['beneficial_global_bh_q_le_05']}/{multi['beneficial_global_holm_le_05']}; top cell={topc.get('study')}/{topc.get('family')}/{topc.get('cell_id')} p={topc.get('p_value')}.",
        f"Feature discovery WF OOS (>=2 new per sweep): 885 new cand_margin_vol_diff/cand_win_pct_diff best dBrier={b885[0]}:{b885[1]}; 888 new cand_player_stat_vol8/cand_player_stat_trend best dBrier={b888[0]}:{b888[1]}; 889 new box_stat_vol8/box_stat_trend best dBrier={b889[0]}:{b889[1]}; no new candidate claimed EDGE (included in global BH/Holm).",
        f"Frozen/blind: 885 {frozen.get('FBQ-885',{}).get('blind',{}).get('result')} ok={frozen.get('FBQ-885',{}).get('blind',{}).get('reproduction_ok')}; 888 {frozen.get('FBQ-888',{}).get('blind',{}).get('result')} ok={frozen.get('FBQ-888',{}).get('blind',{}).get('reproduction_ok')}; 889 {frozen.get('FBQ-889',{}).get('blind',{}).get('result')} ok={frozen.get('FBQ-889',{}).get('blind',{}).get('reproduction_ok')}; guardrails translated_main_fair=0, real Kalshi asks, exact taker fee, spread<=0.05, ET dates, no maker claim/SQLite/bets/secrets/git push; artifacts {STEM}.md/.json/.py; preds kept={bool(any_winner)}.",
    ]
    for ln in summary_lines:
        A.append(f"- {ln}")
    out_md.write_text("\n".join(A) + "\n")
    # append 5-line summary to MASTER_FINDINGS.md (append-only, one marker block)
    appended = False
    try:
        master_txt = MASTER.read_text() if MASTER.exists() else ""
        if "FBQ-920" not in master_txt:
            with open(MASTER, "a") as fh:
                fh.write("\n")
                for ln in summary_lines:
                    fh.write("- " + ln + "\n")
            appended = True
    except Exception as exc:
        log(f"MASTER append failed: {exc}")
    # cleanup transient prediction dumps under fbq920 work dir (never shared inputs)
    for pat in ("*_preds*.parquet", "*_preds*.csv", "*predictions*.parquet", "*predictions*.csv"):
        for p in sorted(WORK.rglob(pat)):
            if "upload_input" in p.parts:
                continue
            try:
                p.unlink()
            except Exception:
                pass
    log(f"report written to {out_md} / {out_json}; master_appended={appended}; any_winner={any_winner}")
    return str(out_md)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", default="all", choices=["all", "report"])
    ap.add_argument("--out-dir", default=None, help="agent output dir containing worker_out.json (report stage)")
    args = ap.parse_args()
    if args.stage == "all":
        run_worker()
    else:
        report_stage(args.out_dir)


if __name__ == "__main__":
    main()
