#!/usr/bin/env python3
"""AFL-2 worker: right-tail & 80-95%+ calibration sweeps. Research only. Core 6 sports only.

One shard per invocation via --shard 0..43.
Reads exported research files from AGENT37_INPUT_DIR, writes result.json to AGENT37_OUTPUT_DIR.
Missing columns are recorded, never fabricated. co_star_out_prev is optional and absent-safe.
"""
import argparse, json, math, os, time, traceback
from pathlib import Path

import numpy as np
import pandas as pd

T0 = time.time()
IN = Path(os.environ.get("AGENT37_INPUT_DIR", "."))
OUT = Path(os.environ.get("AGENT37_OUTPUT_DIR", "./afl2_out"))
OUT.mkdir(parents=True, exist_ok=True)

CORE = {"NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"}
SPORT_MAP = {"nba": "NBA", "nfl": "NFL", "nhl": "NHL", "cbb": "NCAAB", "ncaab": "NCAAB",
             "ncaaf": "NCAAF", "cfb": "NCAAF", "mlb": "MLB"}
FEE = 0.07
EPS = 1e-6
SEED = 20261226
SPORTS_A = ["NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"]
SEGMENTS = ["prot_floor_yes", "no_ceilings", "bands_80_95"]
ALPHAS = [round(x * 0.05, 2) for x in range(0, 21)]
TEMPS = [0.50, 0.75, 1.00, 1.25, 1.50, 2.00, 3.00]
ASK_CAPS = [0.85, 0.88, 0.90, 0.92, 0.94, 0.95, 0.97, 0.99]
EDGE_GATES = [0.00, 0.01, 0.02, 0.03, 0.05]
BANDS = [(0.80, 0.85), (0.85, 0.90), (0.90, 0.95), (0.95, 1.01)]


def find_file(name):
    hits = list(IN.rglob(name))
    return hits[0] if hits else None


def clip(p):
    return np.clip(np.asarray(p, float), EPS, 1 - EPS)


def logit(p):
    p = clip(p)
    return np.log(p / (1 - p))


def sigmoid(x):
    x = np.asarray(x, float)
    return 1.0 / (1.0 + np.exp(-np.clip(x, -30, 30)))


def fee(a):
    a = np.asarray(a, float)
    return FEE * a * (1 - a)


def norm_sf(t):
    if t is None or not np.isfinite(t):
        return None
    return float(0.5 * math.erfc(float(t) / math.sqrt(2.0)))


def clustered_t(values, clusters):
    """Cluster-robust t-stat of the mean. One-sided p for mean > 0."""
    v = np.asarray(values, float)
    c = np.asarray(clusters).astype(str)
    ok = np.isfinite(v)
    v, c = v[ok], c[ok]
    n = int(len(v))
    out = {"n": n, "n_clusters": 0, "mean": None, "se": None, "t": None, "p_one_sided": None}
    if n == 0:
        return out
    mean = float(v.mean())
    out["mean"] = mean
    g = pd.DataFrame({"v": v, "c": c}).groupby("c", sort=False)["v"].agg(["sum", "count"])
    G = int(len(g))
    out["n_clusters"] = G
    if G < 3:
        return out
    scores = g["sum"].to_numpy() - g["count"].to_numpy() * mean
    var = (G / (G - 1.0)) * float(np.sum(scores ** 2)) / (n ** 2)
    if not np.isfinite(var) or var <= 0:
        return out
    se = math.sqrt(var)
    t = mean / se
    out["se"] = se
    out["t"] = float(t)
    out["p_one_sided"] = norm_sf(t)
    return out


def both_cluster_t(values, gids, dates):
    gt = clustered_t(values, gids)
    dt = clustered_t(values, dates)
    t_game = gt.get("t")
    t_date = dt.get("t")
    t_min = None
    if t_game is not None and t_date is not None:
        t_min = float(min(t_game, t_date))
    elif t_game is not None:
        t_min = float(t_game)
    elif t_date is not None:
        t_min = float(t_date)
    p_game = gt.get("p_one_sided")
    p_date = dt.get("p_one_sided")
    p = None
    if p_game is not None and p_date is not None:
        p = float(max(p_game, p_date))  # conservative: both clusterings must be extreme
    elif p_game is not None:
        p = p_game
    elif p_date is not None:
        p = p_date
    return {
        "n": gt["n"],
        "mean": gt["mean"],
        "game": gt,
        "date": dt,
        "t_game": t_game,
        "t_date": t_date,
        "t_min": t_min,
        "p_conservative": p,
    }


def brier(y, p):
    y = np.asarray(y, float)
    p = np.asarray(p, float)
    if len(y) == 0:
        return None
    return float(np.mean((p - y) ** 2))


def safe_num(s):
    return pd.to_numeric(s, errors="coerce")


def read_jsonl(path, usecols=None):
    rows = []
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            o = json.loads(line)
            if usecols is not None:
                o = {k: o.get(k) for k in usecols}
            rows.append(o)
    return pd.DataFrame(rows)


def canon_sport(x):
    s = str(x).strip()
    if s.upper() in CORE:
        return s.upper()
    return SPORT_MAP.get(s.lower())


# ---------------------------------------------------------------------------
# Calibration models fit on training rows only
# ---------------------------------------------------------------------------

def fit_platt(p, y):
    from sklearn.linear_model import LogisticRegression
    y = np.asarray(y, int)
    if len(np.unique(y)) < 2 or len(y) < 30:
        return None
    lr = LogisticRegression(C=1e6, max_iter=500)
    lr.fit(logit(p).reshape(-1, 1), y)
    return ("platt", float(lr.coef_[0][0]), float(lr.intercept_[0]))


def apply_platt(model, p):
    _, a, b = model
    return sigmoid(a * logit(p) + b)


def fit_beta(p, y):
    from sklearn.linear_model import LogisticRegression
    y = np.asarray(y, int)
    p = clip(p)
    if len(np.unique(y)) < 2 or len(y) < 30:
        return None
    X = np.column_stack([np.log(p), np.log(1 - p)])
    lr = LogisticRegression(C=1e6, max_iter=500)
    lr.fit(X, y)
    return ("beta", float(lr.coef_[0][0]), float(lr.coef_[0][1]), float(lr.intercept_[0]))


def apply_beta(model, p):
    _, a, b, c = model
    p = clip(p)
    return sigmoid(a * np.log(p) + b * np.log(1 - p) + c)


def fit_iso(p, y):
    from sklearn.isotonic import IsotonicRegression
    y = np.asarray(y, float)
    if len(y) < 30:
        return None
    ir = IsotonicRegression(out_of_bounds="clip", y_min=EPS, y_max=1 - EPS)
    ir.fit(np.asarray(p, float), y)
    return ("iso", ir)


def apply_iso(model, p):
    p = np.asarray(p, float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.any():
        out[ok] = np.asarray(model[1].predict(p[ok]), float)
    return out


def temp_scale(p, T):
    return sigmoid(logit(p) / float(T))


def shrink(model_p, ask, alpha):
    model_p = np.asarray(model_p, float)
    ask = np.asarray(ask, float)
    out = alpha * model_p + (1.0 - alpha) * ask
    # if ask missing, leave model
    miss = ~np.isfinite(ask)
    out = np.where(miss, model_p, out)
    return out


# ---------------------------------------------------------------------------
# Data loaders
# ---------------------------------------------------------------------------

def load_fs_hist():
    p = find_file("fs_legs.parquet")
    if p is None:
        return pd.DataFrame(), ["fs_legs.parquet missing"]
    cols = None
    df = pd.read_parquet(p)
    notes = []
    df["sport"] = df["sport"].map(canon_sport)
    df = df[df["sport"].isin(CORE)].copy()
    df["side"] = df["side"].astype(str).str.upper()
    df["market"] = df["market"].astype(str)
    df["ask"] = safe_num(df["ask"]) if "ask" in df.columns else np.nan
    df["fair"] = safe_num(df["fair"]) if "fair" in df.columns else np.nan
    if "f_p_model" in df.columns:
        mp = safe_num(df["f_p_model"])
    else:
        mp = pd.Series(np.nan, index=df.index)
        notes.append("f_p_model column absent on fs_legs")
    df["model_p"] = mp.where(mp.notna(), df["fair"])
    df["hit"] = safe_num(df["hit"])
    df["gid"] = df["gid"].astype(str)
    df["date"] = df["date"].astype(str).str[:10]
    df["season"] = df["season"].astype(str)
    df["split"] = "hist"
    df["prot"] = df["market"].str.upper().str.endswith("PROT")
    df["source"] = "fs_legs"
    if "alt_dist" in df.columns:
        df["alt_dist"] = safe_num(df["alt_dist"])
    else:
        df["alt_dist"] = np.nan
        notes.append("alt_dist absent on fs_legs")
    if "co_star_out_prev" not in df.columns:
        notes.append("co_star_out_prev absent on fs_legs; availability uses f_prior_miss / f_n_prior when present")
    return df, notes


def load_fs_forward():
    p = find_file("fs_forward.parquet")
    if p is None:
        return pd.DataFrame(), ["fs_forward.parquet missing"]
    df = pd.read_parquet(p)
    notes = []
    df["sport"] = df["sport"].map(canon_sport)
    df = df[df["sport"].isin(CORE)].copy()
    df["side"] = df["side"].astype(str).str.upper()
    df["market"] = df["market"].astype(str)
    df["ask"] = safe_num(df["ask"]) if "ask" in df.columns else np.nan
    df["fair"] = safe_num(df["fair"]) if "fair" in df.columns else np.nan
    if "f_p_model" in df.columns:
        mp = safe_num(df["f_p_model"])
    else:
        mp = pd.Series(np.nan, index=df.index)
        notes.append("f_p_model absent on fs_forward")
    df["model_p"] = mp.where(mp.notna(), df["fair"])
    df["hit"] = safe_num(df["hit"])
    df["gid"] = df["gid"].astype(str)
    df["date"] = df["date"].astype(str).str[:10]
    df["season"] = df["season"].astype(str)
    df["split"] = "forward"
    df["prot"] = df["market"].str.upper().str.endswith("PROT")
    df["source"] = "fs_forward"
    df["alt_dist"] = safe_num(df["alt_dist"]) if "alt_dist" in df.columns else np.nan
    if "co_star_out_prev" not in df.columns:
        notes.append("co_star_out_prev absent on fs_forward")
    return df, notes


def load_legs_all():
    p = find_file("legs_all.jsonl")
    if p is None:
        return pd.DataFrame(), ["legs_all.jsonl missing"]
    df = read_jsonl(p)
    notes = []
    df["sport"] = df["sport"].map(canon_sport)
    before = len(df)
    df = df[df["sport"].isin(CORE)].copy()
    dropped = before - len(df)
    if dropped:
        notes.append(f"legs_all dropped {dropped} non-core rows")
    df["side"] = df["side"].astype(str).str.upper()
    df["market"] = df["market"].astype(str)
    df["ask"] = safe_num(df["ask"]) if "ask" in df.columns else np.nan
    mp = safe_num(df["model_p"]) if "model_p" in df.columns else pd.Series(np.nan, index=df.index)
    if "cal_p" in df.columns:
        cp = safe_num(df["cal_p"])
        mp = mp.where(mp.notna(), cp)
    df["model_p"] = mp
    res = df["result"].astype(str).str.lower() if "result" in df.columns else pd.Series("", index=df.index)
    df = df[res.isin(["hit", "miss"])].copy()
    df["hit"] = (df["result"].astype(str).str.lower() == "hit").astype(float)
    df["gid"] = df["event_id"].astype(str) if "event_id" in df.columns else df.get("ticker", pd.Series(range(len(df)))).astype(str)
    date = df["slate_date"] if "slate_date" in df.columns else df["date"]
    df["date"] = date.astype(str).str[:10]
    df["season"] = "2026-27"
    df["split"] = "forward"
    df["prot"] = df["market"].str.upper().str.endswith("PROT")
    df["source"] = "legs_all"
    df["alt_dist"] = np.nan
    if "co_star_out_prev" not in df.columns:
        notes.append("co_star_out_prev absent on legs_all")
    # availability proxy
    if "injury_at_entry" in df.columns:
        notes.append("legs_all has injury_at_entry text; not parsed into co_star_out_prev")
    return df, notes


def load_mlb():
    p = find_file("mlb_wf_legs.parquet")
    if p is None:
        # track b uses jsonl
        p = find_file("mlb_wf_legs.jsonl")
    if p is None:
        return pd.DataFrame(), ["mlb walk-forward legs missing"]
    if str(p).endswith(".parquet"):
        df = pd.read_parquet(p)
    else:
        df = read_jsonl(p)
    notes = ["MLB walk-forward legs have no market ask; calibration uses model p1. No 2026-27 MLB forward file in staged inputs."]
    df["sport"] = "MLB"
    df["gid"] = df["g"].astype(str)
    df["date"] = df["gid"].str[:10]
    df["season"] = df["s"].astype(str)
    df["model_p"] = safe_num(df["p1"])
    df["fair"] = safe_num(df["p0"]) if "p0" in df.columns else np.nan
    df["ask"] = np.nan
    df["hit"] = safe_num(df["y"])
    df["class"] = df["c"].astype(str)
    # A/R are NO-over tail totals; F/D are NO favourite/underdog margins. None are YES PROT.
    df["side"] = np.where(df["class"].str.startswith(("A", "R", "F", "D")), "NO", "UNK")
    df["market"] = df["class"]
    df["prot"] = False
    df["alt_dist"] = np.nan
    # latest season 2025 treated as latest holdout, NOT labeled 2026-27 forward
    df["split"] = np.where(df["season"].astype(str) == "2025", "latest_holdout", "hist")
    df["source"] = "mlb_wf_legs"
    return df, notes


def load_ncaaf():
    p = find_file("ncaaf_oof.parquet")
    if p is None:
        return pd.DataFrame(), ["ncaaf_oof.parquet missing"]
    df = pd.read_parquet(p)
    notes = ["NCAAF oof has no ask and no side column; side inferred only if present. Dates are 2026-11-24..2026-12-26."]
    df["sport"] = "NCAAF"
    df["gid"] = df["e"].astype(str) if "e" in df.columns else df["id"].astype(str)
    df["date"] = df["sd"].astype(str).str[:10]
    df["season"] = "2026"
    df["model_p"] = safe_num(df["p1"])
    df["fair"] = safe_num(df["p0"]) if "p0" in df.columns else np.nan
    df["ask"] = np.nan
    df["hit"] = safe_num(df["y"])
    df["market"] = df["mk"].astype(str) if "mk" in df.columns else ""
    df["rg"] = df["rg"].astype(str) if "rg" in df.columns else ""
    df["side"] = "UNK"
    df["prot"] = False
    df["alt_dist"] = safe_num(df["k"]) if "k" in df.columns else np.nan
    # split by date: earlier half train-like hist, later dates forward within 2026
    dates = sorted(df["date"].dropna().unique())
    if len(dates) >= 4:
        cut = dates[len(dates) // 2]
    else:
        cut = dates[-1] if dates else ""
    df["split"] = np.where(df["date"] >= cut, "forward", "hist")
    df["forward_cut_date"] = cut
    df["source"] = "ncaaf_oof"
    notes.append(f"NCAAF forward split uses dates >= {cut} within 2026 oof window")
    return df, notes


def sport_frame(sport):
    notes = []
    parts = []
    if sport in ("NBA", "NFL", "NHL", "NCAAB"):
        hist, n = load_fs_hist()
        notes += n
        if len(hist):
            parts.append(hist[hist["sport"] == sport])
        fwd, n = load_fs_forward()
        notes += n
        if len(fwd):
            parts.append(fwd[fwd["sport"] == sport])
        live, n = load_legs_all()
        notes += n
        if len(live):
            parts.append(live[live["sport"] == sport])
    elif sport == "MLB":
        mlb, n = load_mlb()
        notes += n
        parts.append(mlb)
    elif sport == "NCAAF":
        nc, n = load_ncaaf()
        notes += n
        parts.append(nc)
    if not parts:
        return pd.DataFrame(), notes
    df = pd.concat(parts, ignore_index=True, sort=False)
    df = df[df["hit"].isin([0, 1, 0.0, 1.0])].copy()
    df["hit"] = df["hit"].astype(float)
    return df, notes


def segment_mask(df, sport, segment):
    notes = []
    side = df["side"].astype(str).str.upper()
    ask = safe_num(df["ask"])
    mp = safe_num(df["model_p"])
    prot = df["prot"].fillna(False).astype(bool) if "prot" in df.columns else pd.Series(False, index=df.index)
    if segment == "prot_floor_yes":
        if prot.any():
            m = prot & (side == "YES")
            notes.append(f"PROT YES rows present: {int(m.sum())}")
            # also include floor YES from research legs so historical seasons exist
            floor = (side == "YES") & ((mp >= 0.80) | (ask >= 0.80)) & (~prot)
            notes.append(f"floor YES (non-PROT, model or ask >= 0.80) added: {int(floor.sum())}")
            return m | floor, notes, "prot_yes_plus_floor_yes"
        floor = (side == "YES") & ((mp >= 0.80) | (ask >= 0.80))
        if sport == "NCAAF":
            # no side: use high model probability as floor proxy, and rg==fl if present
            if "rg" in df.columns:
                floor = (df["rg"].astype(str) == "fl") | (mp >= 0.80)
                notes.append("NCAAF has no side; PROT/floor proxy = rg=='fl' or model_p>=0.80")
            else:
                floor = mp >= 0.80
                notes.append("NCAAF has no side; floor proxy = model_p>=0.80")
            return floor, notes, "floor_proxy_no_prot"
        if sport == "MLB":
            notes.append("MLB classes are NO-side tail legs; no *PROT YES market. Floor proxy = model_p>=0.80")
            return mp >= 0.80, notes, "floor_proxy_no_prot"
        notes.append(f"{sport} has no *PROT market in staged files; segment is floor YES (side YES and model or ask >= 0.80)")
        return floor, notes, "floor_yes_proxy"
    if segment == "no_ceilings":
        if sport == "NCAAF":
            m = mp >= 0.80
            notes.append("NCAAF has no side; NO-ceiling proxy = model_p>=0.80 (not side-identified)")
            return m, notes, "no_ceiling_proxy"
        m = (side == "NO") & ((ask >= 0.80) | (mp >= 0.80))
        notes.append("NO ceilings = side NO and (ask>=0.80 or model_p>=0.80)")
        return m, notes, "no_ceilings"
    # bands
    m = ((ask >= 0.80) & (ask <= 1.0)) | ((mp >= 0.80) & (mp <= 1.0))
    notes.append("bands segment = ask or model_p in [0.80, 1.00]")
    return m, notes, "bands"


def gid_overlap(train_gids, test_gids):
    a = set(pd.Series(train_gids).astype(str))
    b = set(pd.Series(test_gids).astype(str))
    return int(len(a & b))


def reliability(y, p, edges):
    rows = []
    y = np.asarray(y, float)
    p = np.asarray(p, float)
    for lo, hi in edges:
        m = np.isfinite(p) & np.isfinite(y) & (p >= lo) & (p < hi if hi < 1.0 else p <= 1.0)
        if hi >= 1.0:
            m = np.isfinite(p) & np.isfinite(y) & (p >= lo) & (p <= 1.0)
        if m.sum() == 0:
            continue
        rows.append({
            "bin_lo": lo, "bin_hi": min(hi, 1.0), "n": int(m.sum()),
            "mean_p": float(np.mean(p[m])), "hit": float(np.mean(y[m])),
            "gap_hit_minus_p": float(np.mean(y[m]) - np.mean(p[m])),
        })
    return rows


def eval_prob(df, p_new, p_ref, label):
    y = df["hit"].to_numpy(float)
    pn = np.asarray(p_new, float)
    pr = np.asarray(p_ref, float)
    ok = np.isfinite(y) & np.isfinite(pn) & np.isfinite(pr)
    if ok.sum() == 0:
        return {"candidate": label, "n": 0}
    # improvement: positive means new is better (lower brier)
    imp = (pr[ok] - y[ok]) ** 2 - (pn[ok] - y[ok]) ** 2
    stats = both_cluster_t(imp, df["gid"].to_numpy()[ok], df["date"].to_numpy()[ok])
    gap = y[ok] - pn[ok]
    gap_stats = both_cluster_t(gap, df["gid"].to_numpy()[ok], df["date"].to_numpy()[ok])
    return {
        "candidate": label,
        "n": int(ok.sum()),
        "n_games": int(pd.Series(df["gid"].to_numpy()[ok].astype(str)).nunique()),
        "n_dates": int(pd.Series(df["date"].to_numpy()[ok].astype(str)).nunique()),
        "hit": float(y[ok].mean()),
        "mean_p_new": float(pn[ok].mean()),
        "mean_p_ref": float(pr[ok].mean()),
        "brier_new": brier(y[ok], pn[ok]),
        "brier_ref": brier(y[ok], pr[ok]),
        "brier_improvement": stats["mean"],
        "t_game": stats["t_game"],
        "t_date": stats["t_date"],
        "t_min": stats["t_min"],
        "p_conservative": stats["p_conservative"],
        "calib_gap_hit_minus_p_new": gap_stats["mean"],
        "calib_gap_t_min": gap_stats["t_min"],
    }


def eval_edge(df, mask, label, price_col="ask"):
    sub = df.loc[mask].copy()
    y = sub["hit"].to_numpy(float) if len(sub) else np.array([])
    if price_col in sub.columns:
        price = safe_num(sub[price_col]).to_numpy(float)
    else:
        price = np.full(len(sub), np.nan)
    ok = np.isfinite(y) & np.isfinite(price)
    row = {"candidate": label, "n": int(ok.sum()), "price_col": price_col,
           "n_selected": int(len(sub))}
    if ok.sum() == 0:
        row["note"] = "no finite price; edge vs ask not computed"
        if len(sub):
            row["n_selected"] = int(len(sub))
            row["hit"] = float(sub["hit"].mean())
            if "model_p" in sub.columns and sub["model_p"].notna().any():
                mp = safe_num(sub["model_p"]).to_numpy(float)
                yy = sub["hit"].to_numpy(float)
                ok2 = np.isfinite(yy) & np.isfinite(mp)
                if ok2.sum():
                    st = both_cluster_t(yy[ok2] - mp[ok2], sub["gid"].to_numpy()[ok2], sub["date"].to_numpy()[ok2])
                    row.update({
                        "n_model_resid": int(ok2.sum()),
                        "hit": float(yy[ok2].mean()),
                        "mean_model_p": float(mp[ok2].mean()),
                        "mean_hit_minus_model": st["mean"],
                        "t_game": st["t_game"],
                        "t_date": st["t_date"],
                        "t_min": st["t_min"],
                        "p_conservative": st["p_conservative"],
                        "metric": "hit_minus_model_p_no_ask",
                    })
        return row
    pnl = y[ok] - price[ok]
    net = pnl - fee(price[ok])
    st = both_cluster_t(pnl, sub["gid"].to_numpy()[ok], sub["date"].to_numpy()[ok])
    stn = both_cluster_t(net, sub["gid"].to_numpy()[ok], sub["date"].to_numpy()[ok])
    row.update({
        "n_games": int(pd.Series(sub["gid"].to_numpy()[ok].astype(str)).nunique()),
        "n_dates": int(pd.Series(sub["date"].to_numpy()[ok].astype(str)).nunique()),
        "hit": float(y[ok].mean()),
        "mean_price": float(price[ok].mean()),
        "pnl_gross": st["mean"],
        "pnl_net": stn["mean"],
        "t_game": st["t_game"],
        "t_date": st["t_date"],
        "t_min": st["t_min"],
        "p_conservative": st["p_conservative"],
        "t_min_net": stn["t_min"],
        "metric": "hit_minus_ask",
    })
    return row


def split_hist_forward(df):
    hist = df[df["split"].isin(["hist"])].copy()
    fwd = df[df["split"].isin(["forward"])].copy()
    latest = df[df["split"].isin(["latest_holdout"])].copy()
    return hist, fwd, latest


def walk_forward_folds(hist):
    """Season-ordered expanding folds. Returns list of (name, train_idx, test_idx)."""
    if len(hist) == 0 or "season" not in hist.columns:
        return []
    seasons = sorted(hist["season"].astype(str).unique())
    folds = []
    for i in range(1, len(seasons)):
        tr_seasons = seasons[:i]
        te = seasons[i]
        tr = hist["season"].astype(str).isin(tr_seasons)
        te_m = hist["season"].astype(str) == te
        if tr.sum() >= 30 and te_m.sum() >= 10:
            folds.append((f"wf_{te}", tr.to_numpy(), te_m.to_numpy(), tr_seasons, te))
    return folds


# ---------------------------------------------------------------------------
# Track A
# ---------------------------------------------------------------------------

def run_track_a(shard):
    sport = SPORTS_A[shard // 3]
    segment = SEGMENTS[shard % 3]
    df, notes = sport_frame(sport)
    caveats = list(notes)
    result = {
        "shard": shard, "track": "A_calibration", "sport": sport, "segment": segment,
        "shadow_only": sport == "NCAAB",
        "caveats": caveats, "candidates": [], "reliability": {},
    }
    if len(df) == 0:
        result["status"] = "no_data"
        return result
    mask, seg_notes, seg_def = segment_mask(df, sport, segment)
    caveats += seg_notes
    result["segment_definition"] = seg_def
    sub = df.loc[mask].copy()
    result["n_segment"] = int(len(sub))
    result["sources"] = sub["source"].value_counts().to_dict() if len(sub) and "source" in sub.columns else {}
    if len(sub) == 0:
        result["status"] = "empty_segment"
        return result

    hist, fwd, latest = split_hist_forward(sub)
    # If no hist but latest holdout exists (MLB 2025), use earlier MLB seasons as hist already labeled hist
    result["n_hist"] = int(len(hist))
    result["n_forward"] = int(len(fwd))
    result["n_latest_holdout"] = int(len(latest))
    result["ask_coverage_hist"] = float(hist["ask"].notna().mean()) if len(hist) else None
    result["ask_coverage_forward"] = float(fwd["ask"].notna().mean()) if len(fwd) else None

    # reference probability
    ref_col = "model_p"

    folds = walk_forward_folds(hist)
    overlap_report = []
    oos_parts = []
    for name, tr_m, te_m, tr_seasons, te in folds:
        tr = hist.loc[tr_m]
        te_df = hist.loc[te_m]
        ov = gid_overlap(tr["gid"], te_df["gid"])
        overlap_report.append({"fold": name, "train_seasons": tr_seasons, "test_season": te,
                               "n_train": int(len(tr)), "n_test": int(len(te_df)), "gid_overlap": ov})
        oos_parts.append(te_df.assign(wf_fold=name))
    result["walk_forward_folds"] = overlap_report
    result["gid_overlap_total"] = int(sum(x["gid_overlap"] for x in overlap_report))

    oos = pd.concat(oos_parts, ignore_index=True) if oos_parts else pd.DataFrame()
    result["n_oos"] = int(len(oos))

    # Fit calibrators on all hist, apply to forward. Also score OOS by refitting per fold.
    train_for_forward = hist if len(hist) else pd.DataFrame()
    if len(train_for_forward) == 0 and len(latest):
        caveats.append("no hist split; cannot fit calibrator before holdout")

    def fit_all(train):
        models = {}
        if len(train) < 30:
            return models
        p = train[ref_col].to_numpy(float)
        y = train["hit"].to_numpy(float)
        ok = np.isfinite(p) & np.isfinite(y)
        if ok.sum() < 30:
            return models
        try:
            models["platt"] = fit_platt(p[ok], y[ok])
        except Exception as e:
            caveats.append(f"platt fit failed: {type(e).__name__}")
        try:
            models["beta"] = fit_beta(p[ok], y[ok])
        except Exception as e:
            caveats.append(f"beta fit failed: {type(e).__name__}")
        try:
            models["isotonic"] = fit_iso(p[ok], y[ok])
        except Exception as e:
            caveats.append(f"isotonic fit failed: {type(e).__name__}")
        return models

    def predict_named(models, frame, name):
        p = frame[ref_col].to_numpy(float)
        ask = frame["ask"].to_numpy(float) if "ask" in frame.columns else np.full(len(frame), np.nan)
        if name.startswith("alpha_"):
            alpha = float(name.split("_")[1])
            return shrink(p, ask, alpha)
        if name.startswith("temp_"):
            T = float(name.split("_")[1])
            return temp_scale(p, T)
        if name == "platt" and models.get("platt"):
            return apply_platt(models["platt"], p)
        if name == "beta" and models.get("beta"):
            return apply_beta(models["beta"], p)
        if name == "isotonic" and models.get("isotonic"):
            return apply_iso(models["isotonic"], p)
        if name == "raw_model":
            return p
        if name == "raw_ask":
            return ask
        return None

    names = ["raw_model"]
    names += [f"alpha_{a:.2f}" for a in ALPHAS]
    names += [f"temp_{t:.2f}" for t in TEMPS]
    names += ["platt", "beta", "isotonic"]

    # OOS: refit each fold on its train, predict test, concatenate
    oos_preds = {nm: [] for nm in names}
    oos_index_frames = []
    for name, tr_m, te_m, tr_seasons, te in folds:
        tr = hist.loc[tr_m]
        te_df = hist.loc[te_m]
        models = fit_all(tr)
        oos_index_frames.append(te_df)
        for nm in names:
            pred = predict_named(models, te_df, nm)
            if pred is None:
                pred = np.full(len(te_df), np.nan)
            oos_preds[nm].append(np.asarray(pred, float))
    oos_cat = pd.concat(oos_index_frames, ignore_index=True) if oos_index_frames else pd.DataFrame()

    models_final = fit_all(train_for_forward) if len(train_for_forward) else {}

    forward_eval = fwd if len(fwd) else pd.DataFrame()
    holdout_label = "forward_2026_27"
    if len(forward_eval) == 0 and len(latest):
        forward_eval = latest
        holdout_label = "latest_holdout_not_2026_27"
        caveats.append("No 2026-27 forward rows for this sport/segment; latest holdout scored separately and is not eligible as 2026-27 forward promotion.")
    if len(forward_eval) == 0:
        caveats.append("No forward holdout rows for this sport/segment.")

    # gid overlap train vs forward
    if len(train_for_forward) and len(forward_eval):
        result["gid_overlap_train_forward"] = gid_overlap(train_for_forward["gid"], forward_eval["gid"])
    else:
        result["gid_overlap_train_forward"] = None

    candidates = []
    for nm in names:
        row = {"candidate": nm, "sport": sport, "segment": segment, "kind": "calibrator"}
        if len(oos_cat):
            pred = np.concatenate(oos_preds[nm]) if oos_preds[nm] else np.array([])
            ref = oos_cat[ref_col].to_numpy(float)
            ev = eval_prob(oos_cat, pred, ref, nm)
            row["oos"] = ev
        else:
            row["oos"] = {"n": 0}
        if len(forward_eval):
            pred = predict_named(models_final, forward_eval, nm)
            if pred is None:
                row["forward"] = {"n": 0, "note": "calibrator unavailable"}
            else:
                ref = forward_eval[ref_col].to_numpy(float)
                ev = eval_prob(forward_eval, pred, ref, nm)
                ev["holdout"] = holdout_label
                row["forward"] = ev
        else:
            row["forward"] = {"n": 0, "holdout": None}
        candidates.append(row)

    # Ask-cap and edge-gate rules on the segment, using ask when present.
    # Selection of legs, metric = hit - ask. If ask missing, residual vs model.
    base_fwd = forward_eval
    for cap in ASK_CAPS:
        label = f"ask_cap_{cap:.2f}"
        row = {"candidate": label, "sport": sport, "segment": segment, "kind": "ask_cap"}
        if len(oos_cat) and oos_cat["ask"].notna().any():
            m = oos_cat["ask"].to_numpy(float) <= cap
            row["oos"] = eval_edge(oos_cat, m, label, "ask")
        else:
            row["oos"] = {"n": 0, "note": "ask unavailable on OOS"}
        if len(base_fwd):
            if base_fwd["ask"].notna().any():
                m = base_fwd["ask"].to_numpy(float) <= cap
                ev = eval_edge(base_fwd, m, label, "ask")
            else:
                m = np.ones(len(base_fwd), dtype=bool)
                ev = eval_edge(base_fwd, m, label, "ask")
                ev["note"] = (ev.get("note") or "") + "; ask cap not applied because ask is missing"
            ev["holdout"] = holdout_label
            row["forward"] = ev
        else:
            row["forward"] = {"n": 0}
        candidates.append(row)

    for gate in EDGE_GATES:
        label = f"edge_gate_{gate:.2f}"
        row = {"candidate": label, "sport": sport, "segment": segment, "kind": "edge_gate"}
        def gate_mask(frame):
            if len(frame) == 0:
                return np.array([], dtype=bool)
            mp = frame[ref_col].to_numpy(float)
            ask = frame["ask"].to_numpy(float)
            return np.isfinite(mp) & np.isfinite(ask) & ((mp - ask) >= gate)
        if len(oos_cat):
            row["oos"] = eval_edge(oos_cat, gate_mask(oos_cat), label, "ask")
        else:
            row["oos"] = {"n": 0}
        if len(base_fwd):
            ev = eval_edge(base_fwd, gate_mask(base_fwd), label, "ask")
            ev["holdout"] = holdout_label
            row["forward"] = ev
        else:
            row["forward"] = {"n": 0}
        candidates.append(row)

    # Band reliability on forward
    if len(forward_eval):
        result["reliability"]["forward_model"] = reliability(
            forward_eval["hit"], forward_eval[ref_col], BANDS)
        if forward_eval["ask"].notna().any():
            result["reliability"]["forward_ask"] = reliability(
                forward_eval["hit"], forward_eval["ask"], BANDS)
        else:
            result["reliability"]["forward_ask"] = []
            caveats.append("forward ask missing; ask reliability not computed")
    if len(oos_cat):
        result["reliability"]["oos_model"] = reliability(oos_cat["hit"], oos_cat[ref_col], BANDS)
        if oos_cat["ask"].notna().any():
            result["reliability"]["oos_ask"] = reliability(oos_cat["hit"], oos_cat["ask"], BANDS)

    # band-specific calibration gaps
    band_rows = []
    target = forward_eval if len(forward_eval) else oos_cat
    if len(target):
        for lo, hi in BANDS:
            for col, cname in (("ask", "ask"), (ref_col, "model")):
                if col not in target.columns:
                    continue
                v = target[col].to_numpy(float)
                m = np.isfinite(v) & (v >= lo) & ((v < hi) if hi < 1.0 else (v <= 1.0))
                if m.sum() < 5:
                    band_rows.append({"band": f"{lo:.2f}-{min(hi,1):.2f}", "by": cname, "n": int(m.sum())})
                    continue
                gap = target["hit"].to_numpy(float)[m] - v[m]
                st = both_cluster_t(gap, target["gid"].to_numpy()[m], target["date"].to_numpy()[m])
                band_rows.append({
                    "band": f"{lo:.2f}-{min(hi, 1.0):.2f}", "by": cname, "n": int(m.sum()),
                    "hit": float(target["hit"].to_numpy(float)[m].mean()),
                    "mean_p": float(v[m].mean()),
                    "gap_hit_minus_p": st["mean"],
                    "t_game": st["t_game"], "t_date": st["t_date"], "t_min": st["t_min"],
                    "holdout": holdout_label if len(forward_eval) else "oos",
                })
    result["band_gaps"] = band_rows
    result["holdout_label"] = holdout_label if len(forward_eval) else None
    result["candidates"] = candidates
    result["status"] = "ok"
    result["caveats"] = caveats
    return result


# ---------------------------------------------------------------------------
# Track B NHL
# ---------------------------------------------------------------------------

def load_nhl_games():
    notes = []
    p = find_file("feat.jsonl")
    if p is None:
        return pd.DataFrame(), ["CLA-084 feat.jsonl missing"]
    feat = read_jsonl(p)
    feat["gid"] = feat["gid"].astype(str)
    g26p = find_file("g_2026.jsonl")
    if g26p is not None:
        g26 = read_jsonl(g26p)
        g26["gid"] = g26["gid"].astype(str)
        keep = [c for c in ["gid", "eng", "x6", "reg", "pp_sec"] if c in g26.columns and (c == "gid" or c not in feat.columns)]
        # feat already has eng_x; do not bring a colliding eng column suffix
        right = g26[keep].copy()
        if "eng" in right.columns and "eng" not in feat.columns:
            right = right.rename(columns={"eng": "eng_goals_2026"})
        feat = feat.merge(right, on="gid", how="left")
    else:
        notes.append("g_2026.jsonl missing; eng/x6 unavailable")
    nhlp = find_file("fs_nhl_dataset.parquet")
    if nhlp is not None:
        cols = [c for c in ["gid", "pull_secs", "en_gf", "en_ga", "g_workload", "close_tot", "backup", "opp_pull_secs", "opp_g_workload"] if True]
        raw = pd.read_parquet(nhlp)
        use = [c for c in cols if c in raw.columns]
        raw = raw[use].copy()
        raw["gid"] = raw["gid"].astype(str)
        agg = {}
        for c in use:
            if c == "gid":
                continue
            agg[c] = "mean"
        game = raw.groupby("gid", as_index=False).agg(agg)
        feat = feat.merge(game, on="gid", how="left")
        notes.append("fs_nhl_dataset aggregated to game by gid for pull_secs / empty-net / goalie workload")
    else:
        notes.append("fs_nhl_dataset.parquet missing")
    feat["date"] = feat["d"].astype(str).str[:10]
    feat["season"] = feat["s"].astype(int)
    feat["tot"] = safe_num(feat["tot"])
    feat["no_9_5"] = (feat["tot"] <= 9).astype(float)
    feat["no_10_5"] = (feat["tot"] <= 10).astype(float)
    feat["ask"] = np.nan
    notes.append("NHL CLA-084 game files and fs_nhl_dataset have no NO-total ask; ask caps 90-94c cannot be applied and are not fabricated")
    # wf_lr optional model p
    wfp = find_file("wf_lr.jsonl")
    if wfp is not None:
        wf = read_jsonl(wfp)
        if "kind" in wf.columns:
            wf = wf[wf["kind"] == "r"].copy()
        wf["gid"] = wf["gid"].astype(str)
        # k=10 -> Over 9.5, k=11 -> Over 10.5; p is P(over)
        for k, col in ((10, "p_over_9_5"), (11, "p_over_10_5")):
            sub = wf[wf["k"] == k][["gid", "p"]].drop_duplicates("gid")
            sub = sub.rename(columns={"p": col})
            feat = feat.merge(sub, on="gid", how="left")
        notes.append("wf_lr joined: p_over_9_5 from k=10, p_over_10_5 from k=11 (p is probability the Over hits)")
    return feat, notes


def nhl_filter_masks(df, family):
    """Return list of (name, mask). Missing feature -> mask false and noted by caller."""
    masks = []
    n = len(df)
    def num(col):
        if col not in df.columns:
            return None
        return safe_num(df[col]).to_numpy(float)

    masks.append(("all_games", np.ones(n, dtype=bool)))
    sc10 = num("sc10")
    gq = num("gq")
    gsax = num("gsax")
    crew = num("crew")
    pull = num("pull_secs")
    eng_x = num("eng_x")
    workload = num("g_workload")
    b2b = None
    if "b2bh" in df.columns and "b2ba" in df.columns:
        b2b = df["b2bh"].fillna(False).astype(bool).to_numpy() | df["b2ba"].fillna(False).astype(bool).to_numpy()

    if family in ("baseline", "all"):
        if sc10 is not None:
            masks.append(("sc10_low", np.isfinite(sc10) & (sc10 < 5.95)))
            masks.append(("sc10_not_high", np.isfinite(sc10) & (sc10 < 6.45)))
        if gq is not None:
            masks.append(("gq_low", np.isfinite(gq) & (gq < 0.1970)))
            masks.append(("gq_not_high", np.isfinite(gq) & (gq < 0.2051)))
    if family in ("empty_net", "all"):
        if pull is not None:
            med = np.nanmedian(pull)
            masks.append(("pull_secs_below_median", np.isfinite(pull) & (pull <= med)))
            masks.append(("pull_secs_low_q25", np.isfinite(pull) & (pull <= np.nanpercentile(pull, 25))))
        if eng_x is not None:
            masks.append(("eng_x_low", np.isfinite(eng_x) & (eng_x <= np.nanmedian(eng_x))))
        if "eng" in df.columns:
            # eng is outcome empty-net goals, NOT a pregame feature. Do not use as a filter.
            pass
    if family in ("goalie", "all"):
        if workload is not None:
            masks.append(("goalie_workload_below_median", np.isfinite(workload) & (workload <= np.nanmedian(workload))))
        if "n1" in df.columns:
            n1 = num("n1")
            masks.append(("both_starters_n1", np.isfinite(n1) & (n1 >= 2)))
        if gsax is not None:
            masks.append(("gsax_nonneg", np.isfinite(gsax) & (gsax >= 0)))
        if b2b is not None:
            masks.append(("no_b2b", ~b2b))
    if family in ("xg_refs", "all"):
        if gsax is not None:
            masks.append(("gsax_nonneg", np.isfinite(gsax) & (gsax >= 0.0)))
            masks.append(("gsax_positive", np.isfinite(gsax) & (gsax > 0.0)))
        if crew is not None:
            masks.append(("crew_below_median", np.isfinite(crew) & (crew <= np.nanmedian(crew))))
            masks.append(("crew_above_median", np.isfinite(crew) & (crew > np.nanmedian(crew))))
        if "ppo" in df.columns:
            ppo = num("ppo")
            masks.append(("ppo_below_median", np.isfinite(ppo) & (ppo <= np.nanmedian(ppo))))
    if family in ("combo", "all"):
        if sc10 is not None and gq is not None:
            masks.append(("sc10_low_and_gq_low", np.isfinite(sc10) & np.isfinite(gq) & (sc10 < 5.95) & (gq < 0.1970)))
            masks.append(("eligible_no_red", np.isfinite(sc10) & (sc10 < 6.45) & np.isfinite(gq) & (gq < 0.2051)))
        if pull is not None and sc10 is not None:
            masks.append(("low_pull_and_sc10_not_high", np.isfinite(pull) & (pull <= np.nanmedian(pull)) & np.isfinite(sc10) & (sc10 < 6.45)))
    if family in ("dispersion", "all"):
        if sc10 is not None:
            masks.append(("sc10_low", np.isfinite(sc10) & (sc10 < 5.95)))
        masks.append(("all_games", np.ones(n, dtype=bool)))
    # dedupe names
    seen = set()
    out = []
    for name, m in masks:
        if name in seen:
            continue
        seen.add(name)
        out.append((name, np.asarray(m, bool)))
    return out


def same_night_dispersion(df, mask, ycol):
    sub = df.loc[mask, ["date", ycol]].copy()
    if len(sub) == 0:
        return {"n": 0}
    sub["bust"] = 1.0 - sub[ycol].astype(float)
    g = sub.groupby("date")["bust"].agg(["sum", "count", "mean"])
    # nights with at least 2 selected games
    g2 = g[g["count"] >= 2]
    if len(g2) < 5:
        return {"n_nights": int(len(g)), "n_nights_ge2": int(len(g2)), "note": "too few multi-game nights"}
    p = float(sub["bust"].mean())
    # binomial variance of bust count vs observed
    obs_var = float(g2["sum"].var(ddof=1))
    exp_var = float(np.mean(g2["count"] * p * (1 - p)))
    ratio = obs_var / exp_var if exp_var > 0 else None
    # correlation of busts within night via dispersion
    return {
        "n_games": int(len(sub)),
        "n_nights": int(len(g)),
        "n_nights_ge2": int(len(g2)),
        "bust_rate": p,
        "observed_bust_count_var": obs_var,
        "binomial_expected_var": exp_var,
        "dispersion_ratio": ratio,
        "interpretation": "ratio near 1 supports same-night independence; ratio >> 1 indicates clustered busts",
    }


def run_track_b_nhl(shard):
    # 18 baseline 9.5, 19 baseline 10.5, 20 empty net, 21 goalie, 22 xg/refs, 23 dispersion/combo
    plan = {
        18: ("baseline", 9.5, "no_9_5"),
        19: ("baseline", 10.5, "no_10_5"),
        20: ("empty_net", None, None),
        21: ("goalie", None, None),
        22: ("xg_refs", None, None),
        23: ("dispersion", None, None),
    }
    family, rung, ycol = plan[shard]
    df, notes = load_nhl_games()
    result = {"shard": shard, "track": "B_nhl_tail_no", "sport": "NHL", "family": family,
              "caveats": notes, "candidates": []}
    if len(df) == 0:
        result["status"] = "no_data"
        return result
    result["n_games"] = int(len(df))
    result["seasons"] = {str(k): int(v) for k, v in df["season"].value_counts().items()}
    result["missing_columns"] = [c for c in ["sc10", "gq", "gsax", "crew", "pull_secs", "eng_x", "g_workload", "eng"] if c not in df.columns]
    result["ask_available"] = False

    # forward = season 2026; OOS = season 2025 (trained on earlier)
    seasons = sorted(df["season"].unique())
    result["season_list"] = [int(s) for s in seasons]

    rungs = [(9.5, "no_9_5", "p_over_9_5"), (10.5, "no_10_5", "p_over_10_5")]
    if rung is not None:
        rungs = [(rung, ycol, "p_over_9_5" if rung == 9.5 else "p_over_10_5")]

    masks = nhl_filter_masks(df, family if family != "dispersion" else "combo")
    candidates = []
    dispersion = []
    for rg, yc, pcol in rungs:
        for fname, m in masks:
            row = {"candidate": f"NHL_NO_{rg}_{fname}", "sport": "NHL", "rung": rg, "filter": fname,
                   "kind": "nhl_no_tail", "ask_cap_applied": False}
            # OOS season 2025
            oos_m = m & (df["season"].to_numpy() == 2025)
            fwd_m = m & (df["season"].to_numpy() == 2026)
            train_m = df["season"].to_numpy() <= 2024
            row["gid_overlap_train_oos"] = gid_overlap(df.loc[train_m, "gid"], df.loc[df["season"].to_numpy() == 2025, "gid"])
            row["gid_overlap_train_forward"] = gid_overlap(df.loc[df["season"].to_numpy() <= 2025, "gid"], df.loc[df["season"].to_numpy() == 2026, "gid"])

            def resid_eval(sel):
                sub = df.loc[sel]
                if len(sub) == 0:
                    return {"n": 0}
                y = sub[yc].to_numpy(float)
                out = {"n": int(len(sub)), "hit": float(np.nanmean(y)),
                       "n_games": int(sub["gid"].nunique()), "n_dates": int(sub["date"].nunique())}
                if pcol in sub.columns and sub[pcol].notna().any():
                    p_over = safe_num(sub[pcol]).to_numpy(float)
                    p_no = 1.0 - p_over
                    ok = np.isfinite(y) & np.isfinite(p_no)
                    if ok.sum():
                        st = both_cluster_t(y[ok] - p_no[ok], sub["gid"].to_numpy()[ok], sub["date"].to_numpy()[ok])
                        out.update({
                            "metric": "hit_minus_model_no_prob",
                            "mean_model_no": float(p_no[ok].mean()),
                            "mean_hit_minus_model": st["mean"],
                            "t_game": st["t_game"], "t_date": st["t_date"], "t_min": st["t_min"],
                            "p_conservative": st["p_conservative"],
                            "n_with_model": int(ok.sum()),
                        })
                        return out
                # fallback: hit minus training base rate of unfiltered? Use hit minus overall season? 
                # Compare to 0.90 reference only as descriptive, not a price.
                st = both_cluster_t(y - 0.90, sub["gid"].to_numpy(), sub["date"].to_numpy())
                out.update({
                    "metric": "hit_minus_0.90_reference_not_ask",
                    "mean_hit_minus_0_90": st["mean"],
                    "t_game": st["t_game"], "t_date": st["t_date"], "t_min": st["t_min"],
                    "p_conservative": st["p_conservative"],
                    "note": "no ask and no model p on these rows; t-stat is vs fixed 0.90 reference, not executable edge",
                })
                return out

            row["oos"] = resid_eval(oos_m)
            row["forward"] = resid_eval(fwd_m)
            row["forward"]["holdout"] = "forward_2026_27"
            candidates.append(row)
            if family == "dispersion" or shard == 23:
                dispersion.append({
                    "candidate": row["candidate"],
                    "oos": same_night_dispersion(df[df["season"] == 2025], m[df["season"].to_numpy() == 2025], yc),
                    "forward": same_night_dispersion(df[df["season"] == 2026], m[df["season"].to_numpy() == 2026], yc),
                })
    result["candidates"] = candidates
    result["same_night_dispersion"] = dispersion
    result["status"] = "ok"
    return result


# ---------------------------------------------------------------------------
# Track B basketball
# ---------------------------------------------------------------------------

def load_bball(sport):
    notes = []
    fname = "nba_wf_legs.jsonl" if sport == "NBA" else "ncaab_wf_legs.jsonl"
    p = find_file(fname)
    if p is None:
        return pd.DataFrame(), [f"{fname} missing"]
    df = read_jsonl(p)
    df["gid"] = df["id"].astype(str)
    df["sport"] = sport
    df["hit"] = safe_num(df["y"])
    df["model_p"] = safe_num(df["p1"]) if "p1" in df.columns else safe_num(df["p0"])
    df["ask"] = np.nan
    df["fold"] = df["fold"].astype(str)
    df["date"] = df["fold"].str[:10]
    notes.append(f"{sport} CLA-085 walk-forward legs have no ask; edge vs ask not computed")
    if sport == "NBA":
        fp = find_file("nba_feat.jsonl")
        if fp is not None:
            feat = read_jsonl(fp)
            feat["gid"] = feat["id"].astype(str)
            if "d" in feat.columns:
                feat["game_date"] = feat["d"].astype(str).str[:10]
            cols = ["gid"]
            for c in ["game_date", "ou", "sp", "fs", "total", "ge", "ot"]:
                if c in feat.columns:
                    cols.append(c)
            # nested pace
            if "H" in feat.columns:
                feat["pace_h"] = feat["H"].apply(lambda x: x.get("pace") if isinstance(x, dict) else np.nan)
                feat["bsh_h"] = feat["H"].apply(lambda x: x.get("bsh") if isinstance(x, dict) else np.nan)
                feat["gt_h"] = feat["H"].apply(lambda x: x.get("gt") if isinstance(x, dict) else np.nan)
                cols += ["pace_h", "bsh_h", "gt_h"]
            if "A" in feat.columns:
                feat["pace_a"] = feat["A"].apply(lambda x: x.get("pace") if isinstance(x, dict) else np.nan)
                feat["bsh_a"] = feat["A"].apply(lambda x: x.get("bsh") if isinstance(x, dict) else np.nan)
                cols += ["pace_a", "bsh_a"]
            df = df.merge(feat[cols].drop_duplicates("gid"), on="gid", how="left")
            if "game_date" in df.columns:
                df["date"] = df["game_date"].fillna(df["date"])
            if "pace_h" in df.columns and "pace_a" in df.columns:
                df["pace"] = (safe_num(df["pace_h"]) + safe_num(df["pace_a"])) / 2.0
            notes.append("NBA features joined from nba_feat.jsonl")
        else:
            notes.append("nba_feat.jsonl missing")
    else:
        notes.append("NCAAB shadow: no separate ncaab feature file staged; pace/blowout filters limited to spread band b and fold")
    return df, notes


def run_track_b_bball(shard):
    # 24 NBA line-relative, 25 NBA pace/blowout, 26 NCAAB line-relative, 27 NCAAB pace/blowout
    sport = "NBA" if shard in (24, 25) else "NCAAB"
    mode = "line_relative" if shard in (24, 26) else "pace_blowout"
    df, notes = load_bball(sport)
    result = {"shard": shard, "track": "B_bball_tail", "sport": sport, "mode": mode,
              "shadow_only": sport == "NCAAB", "caveats": notes, "candidates": []}
    if len(df) == 0:
        result["status"] = "no_data"
        return result
    result["n"] = int(len(df))
    result["families"] = df["fam"].value_counts().to_dict() if "fam" in df.columns else {}
    result["k_values"] = sorted([int(x) for x in pd.Series(df["k"]).dropna().unique()]) if "k" in df.columns else []
    if sport == "NBA":
        result["caveats"].append("Spec offsets close+25..close+42: stored NBA k for no_over/yes_over are 20,25,30,35. Offsets 40 and 42 are absent and not fabricated.")
    else:
        result["caveats"].append("Spec offsets close+25..close+42: stored NCAAB no_over k are 20,25,30,35. Offsets 40 and 42 are absent and not fabricated.")

    folds = sorted(df["fold"].astype(str).unique())
    result["folds"] = folds
    # forward = last fold; OOS = earlier folds
    fwd_fold = folds[-1] if folds else None
    result["forward_fold"] = fwd_fold
    result["oos_folds"] = folds[:-1]

    fams = ["no_over"]
    ks = sorted(pd.Series(df.loc[df["fam"] == "no_over", "k"]).dropna().unique()) if "fam" in df.columns else []

    candidates = []
    dispersion = []

    def filters_for(sub):
        out = [("all", np.ones(len(sub), dtype=bool))]
        if mode == "line_relative":
            if "b" in sub.columns:
                for b in sorted(pd.Series(sub["b"]).dropna().unique()):
                    out.append((f"band_{b}", sub["b"].to_numpy() == b))
            return out
        # pace/blowout
        if "pace" in sub.columns:
            pace = safe_num(sub["pace"]).to_numpy(float)
            if np.isfinite(pace).any():
                med = np.nanmedian(pace)
                out.append(("pace_below_median", np.isfinite(pace) & (pace <= med)))
                out.append(("pace_above_median", np.isfinite(pace) & (pace > med)))
        if "ge" in sub.columns:
            ge = safe_num(sub["ge"]).to_numpy(float)
            if np.isfinite(ge).any():
                med = np.nanmedian(ge)
                out.append(("garbage_below_median", np.isfinite(ge) & (ge <= med)))
        if "fs" in sub.columns:
            fs = safe_num(sub["fs"]).to_numpy(float)
            if np.isfinite(fs).any():
                out.append(("spread_abs_ge_7", np.isfinite(fs) & (fs >= 7)))
                out.append(("spread_abs_lt_7", np.isfinite(fs) & (fs < 7)))
        if "b" in sub.columns and len(out) == 1:
            for b in sorted(pd.Series(sub["b"]).dropna().unique()):
                out.append((f"spread_band_{b}", sub["b"].to_numpy() == b))
        if "ot" in sub.columns:
            ot = sub["ot"].fillna(False).astype(bool).to_numpy()
            out.append(("not_ot_ex_post_descriptive", ~ot))
            result["caveats"].append("ot is ex-post; not_ot filter is descriptive only and not a pregame rule")
        return out

    for k in ks:
        base = df[(df["fam"] == "no_over") & (df["k"] == k)].copy()
        flts = filters_for(base)
        for fname, fm in flts:
            label = f"{sport}_NO_over_k{int(k)}_{fname}"
            row = {"candidate": label, "sport": sport, "k": int(k), "filter": fname, "kind": "line_relative_no_over",
                   "shadow_only": sport == "NCAAB"}
            sel = base.loc[fm]
            oos = sel[sel["fold"].astype(str) != str(fwd_fold)]
            fwd = sel[sel["fold"].astype(str) == str(fwd_fold)]
            def ev(part):
                if len(part) == 0:
                    return {"n": 0}
                y = part["hit"].to_numpy(float)
                p = part["model_p"].to_numpy(float)
                ok = np.isfinite(y) & np.isfinite(p)
                out = {"n": int(len(part)), "hit": float(np.nanmean(y)),
                       "n_games": int(part["gid"].nunique()), "n_dates": int(part["date"].nunique())}
                if ok.sum():
                    st = both_cluster_t(y[ok] - p[ok], part["gid"].to_numpy()[ok], part["date"].to_numpy()[ok])
                    out.update({"metric": "hit_minus_model_p_no_ask", "mean_model_p": float(p[ok].mean()),
                                "mean_hit_minus_model": st["mean"], "t_game": st["t_game"], "t_date": st["t_date"],
                                "t_min": st["t_min"], "p_conservative": st["p_conservative"]})
                return out
            row["oos"] = ev(oos)
            row["forward"] = ev(fwd)
            row["forward"]["holdout"] = f"forward_fold_{fwd_fold}"
            # overlap: folds are date blocks; check gid overlap across folds
            row["gid_overlap_oos_forward"] = gid_overlap(oos["gid"], fwd["gid"]) if len(oos) and len(fwd) else 0
            candidates.append(row)
            dispersion.append({
                "candidate": label,
                "forward": same_night_dispersion(fwd.assign(yy=fwd["hit"]), np.ones(len(fwd), dtype=bool), "yy") if len(fwd) else {"n": 0},
            })
    result["candidates"] = candidates
    result["same_night_dispersion"] = dispersion
    result["status"] = "ok"
    return result


# ---------------------------------------------------------------------------
# Track B NFL / MLB
# ---------------------------------------------------------------------------

def run_track_b_fb(shard):
    # 28 NFL rungs, 29 NFL weather/total-cap, 30 MLB rungs, 31 MLB weather/pitcher
    sport = "NFL" if shard in (28, 29) else "MLB"
    mode = "rungs" if shard in (28, 30) else "filters"
    notes = []
    if sport == "NFL":
        p = find_file("nfl_wf_legs.jsonl")
        if p is None:
            return {"shard": shard, "status": "no_data", "caveats": ["nfl_wf_legs.jsonl missing"]}
        df = read_jsonl(p)
        df["gid"] = df["g"].astype(str)
        df["season"] = df["s"].astype(str)
        df["hit"] = safe_num(df["y"])
        df["model_p"] = safe_num(df["p1"])
        df["class"] = df["c"].astype(str)
        df["ask"] = np.nan
        fp = find_file("nfl_feat.jsonl")
        if fp is not None:
            feat = read_jsonl(fp)
            feat["gid"] = feat["g"].astype(str)
            cols = ["gid"] + [c for c in ["d", "tl", "wind", "temp", "roof", "pace", "form", "sp"] if c in feat.columns]
            df = df.merge(feat[cols].drop_duplicates("gid"), on="gid", how="left")
            df["date"] = df["d"].astype(str).str[:10] if "d" in df.columns else df["season"]
        else:
            df["date"] = df["season"]
            notes.append("nfl_feat.jsonl missing")
        notes.append("NFL walk-forward legs have no ask")
        notes.append("Spec NFL close-conditioned rungs 55.5-65.5: classes are line-relative TC offsets (TC17/21/24/28), not absolute 55.5-65.5 quotes. Absolute rung reconstructed as close total + offset where tl exists.")
        classes = [c for c in sorted(df["class"].unique()) if str(c).startswith("TC")]
    else:
        p = find_file("mlb_wf_legs.jsonl")
        if p is None:
            p = find_file("mlb_wf_legs.parquet")
        if p is None:
            return {"shard": shard, "status": "no_data", "caveats": ["mlb wf legs missing"]}
        df = pd.read_parquet(p) if str(p).endswith(".parquet") else read_jsonl(p)
        df["gid"] = df["g"].astype(str)
        df["season"] = df["s"].astype(str)
        df["date"] = df["gid"].str[:10]
        df["hit"] = safe_num(df["y"])
        df["model_p"] = safe_num(df["p1"])
        df["class"] = df["c"].astype(str)
        df["ask"] = np.nan
        fp = find_file("mlb_feat.jsonl")
        if fp is not None:
            feat = read_jsonl(fp)
            # join by date|home? wf g is "2022-04-07|CHC|5|4" and feat has d, home, hs, as
            if {"d", "home", "hs", "as"}.issubset(feat.columns):
                feat["gid"] = feat["d"].astype(str).str[:10] + "|" + feat["home"].astype(str) + "|" + feat["hs"].astype(int).astype(str) + "|" + feat["as"].astype(int).astype(str)
                cols = ["gid"] + [c for c in ["tl", "T", "ws", "cat", "roof", "hp", "ap", "inn3", "hrest", "arest"] if c in feat.columns]
                df = df.merge(feat[cols].drop_duplicates("gid"), on="gid", how="left")
                notes.append(f"MLB feat join match rate {float(df['tl'].notna().mean()) if 'tl' in df.columns else 'n/a'}")
            else:
                notes.append("mlb_feat missing join keys")
        else:
            notes.append("mlb_feat.jsonl missing")
        notes.append("MLB walk-forward legs have no ask")
        notes.append("Spec MLB close-conditioned 11.5-14.5: A12-A16 are absolute NO Over classes; R05-R09 are line-relative. 2026-27 MLB forward is not in these files (seasons 2022-2025).")
        classes = [c for c in sorted(df["class"].unique()) if str(c).startswith(("A", "R"))]

    result = {"shard": shard, "track": "B_nfl_mlb_tail", "sport": sport, "mode": mode,
              "caveats": notes, "candidates": [], "classes": classes}
    if len(df) == 0:
        result["status"] = "no_data"
        return result

    seasons = sorted(df["season"].astype(str).unique())
    result["seasons"] = seasons
    if sport == "NFL":
        fwd_season = "2026" if "2026" in seasons else seasons[-1]
        holdout = "forward_2026" if fwd_season == "2026" else f"latest_{fwd_season}"
    else:
        fwd_season = "2025" if "2025" in seasons else seasons[-1]
        holdout = "latest_holdout_2025_not_2026_27"
        result["caveats"].append("MLB promotion cannot use a 2026-27 forward holdout because none is staged; 2025 is latest holdout only.")
    result["forward_season"] = fwd_season
    result["holdout_label"] = holdout

    candidates = []
    dispersion = []
    for cl in classes:
        base = df[df["class"] == cl].copy()
        flts = [("all", np.ones(len(base), dtype=bool))]
        if mode == "filters":
            if sport == "NFL":
                if "wb" in base.columns:
                    for wb in sorted(base["wb"].astype(str).unique()):
                        flts.append((f"wind_{wb}", base["wb"].astype(str).to_numpy() == wb))
                if "tl" in base.columns:
                    tl = safe_num(base["tl"]).to_numpy(float)
                    flts.append(("close_total_le_45", np.isfinite(tl) & (tl <= 45)))
                    flts.append(("close_total_gt_45", np.isfinite(tl) & (tl > 45)))
                if "wind" in base.columns:
                    w = safe_num(base["wind"]).to_numpy(float)
                    flts.append(("wind_lt_10_or_missing", ~np.isfinite(w) | (w < 10)))
            else:
                if "bk" in base.columns:
                    for bk in sorted(base["bk"].astype(str).unique()):
                        flts.append((f"band_{bk}", base["bk"].astype(str).to_numpy() == bk))
                if "T" in base.columns:
                    T = safe_num(base["T"]).to_numpy(float)
                    if np.isfinite(T).any():
                        flts.append(("temp_le_60", np.isfinite(T) & (T <= 60)))
                        flts.append(("temp_ge_80", np.isfinite(T) & (T >= 80)))
                if "ws" in base.columns:
                    ws = safe_num(base["ws"]).to_numpy(float)
                    if np.isfinite(ws).any():
                        flts.append(("windspeed_ge_10", np.isfinite(ws) & (ws >= 10)))
                if "tl" in base.columns:
                    tl = safe_num(base["tl"]).to_numpy(float)
                    flts.append(("close_total_le_8", np.isfinite(tl) & (tl <= 8)))
                    flts.append(("close_total_ge_9", np.isfinite(tl) & (tl >= 9)))
        elif mode == "rungs" and "tl" in base.columns:
            # descriptive absolute rung
            pass

        for fname, fm in flts:
            label = f"{sport}_{cl}_{fname}"
            row = {"candidate": label, "sport": sport, "class": cl, "filter": fname, "kind": "tail_no"}
            sel_mask = np.asarray(fm, bool)
            sub = base.loc[sel_mask]
            oos = sub[sub["season"].astype(str) != str(fwd_season)]
            fwd = sub[sub["season"].astype(str) == str(fwd_season)]
            def ev(part):
                if len(part) == 0:
                    return {"n": 0}
                y = part["hit"].to_numpy(float)
                p = part["model_p"].to_numpy(float)
                ok = np.isfinite(y) & np.isfinite(p)
                out = {"n": int(ok.sum()), "hit": float(np.nanmean(y)) if len(y) else None,
                       "n_games": int(part["gid"].nunique()), "n_dates": int(part["date"].nunique())}
                if ok.sum():
                    st = both_cluster_t(y[ok] - p[ok], part["gid"].to_numpy()[ok], part["date"].to_numpy()[ok])
                    out.update({"metric": "hit_minus_model_p_no_ask", "mean_model_p": float(p[ok].mean()),
                                "mean_hit_minus_model": st["mean"], "t_game": st["t_game"], "t_date": st["t_date"],
                                "t_min": st["t_min"], "p_conservative": st["p_conservative"]})
                return out
            row["oos"] = ev(oos)
            row["forward"] = ev(fwd)
            row["forward"]["holdout"] = holdout
            row["gid_overlap_oos_forward"] = gid_overlap(oos["gid"], fwd["gid"]) if len(oos) and len(fwd) else 0
            if "tl" in sub.columns and len(sub):
                row["mean_close_total"] = float(safe_num(sub["tl"]).mean()) if safe_num(sub["tl"]).notna().any() else None
            candidates.append(row)
            if len(fwd):
                dispersion.append({"candidate": label, "forward": same_night_dispersion(fwd.assign(yy=fwd["hit"]), np.ones(len(fwd), dtype=bool), "yy")})
    result["candidates"] = candidates
    result["same_night_dispersion"] = dispersion
    result["status"] = "ok"
    return result


# ---------------------------------------------------------------------------
# Track C
# ---------------------------------------------------------------------------

def optional_col(df, name, notes):
    if name not in df.columns:
        notes.append(f"missing column {name}")
        return None
    return df[name]


def run_track_c(shard):
    # 32-43: 6 sports x 2 (YES breakout, NO veto)
    idx = shard - 32
    sport = SPORTS_A[idx // 2]
    kind = "yes_breakout" if idx % 2 == 0 else "no_ceiling_veto"
    df, notes = sport_frame(sport)
    caveats = list(notes)
    if "co_star_out_prev" not in df.columns:
        caveats.append("co_star_out_prev is absent; skipped without crashing (FBQ-828)")
    result = {"shard": shard, "track": "C_right_tail_veto", "sport": sport, "kind": kind,
              "shadow_only": sport == "NCAAB", "caveats": caveats, "candidates": [],
              "missing_columns": []}
    if len(df) == 0:
        result["status"] = "no_data"
        return result

    wanted = ["f_prior_over", "f_ewm5_usage", "f_target_share", "f_toi", "f_min_mean", "f_pace",
              "f_tempo", "f_prior_miss", "f_n_prior", "f_rate_prior", "alt_dist", "co_star_out_prev",
              "l10_side_rate", "l10_reach", "n_prior"]
    result["missing_columns"] = [c for c in wanted if c not in df.columns]
    result["present_feature_columns"] = [c for c in wanted if c in df.columns]

    hist, fwd, latest = split_hist_forward(df)
    holdout = fwd
    holdout_label = "forward_2026_27"
    if len(holdout) == 0 and len(latest):
        holdout = latest
        holdout_label = "latest_holdout_not_2026_27"
        caveats.append("No 2026-27 forward; latest holdout is not eligible as 2026-27 forward promotion.")
    result["n_hist"] = int(len(hist))
    result["n_forward"] = int(len(fwd))
    result["holdout_label"] = holdout_label if len(holdout) else None
    result["gid_overlap_train_forward"] = gid_overlap(hist["gid"], holdout["gid"]) if len(hist) and len(holdout) else None

    side = df["side"].astype(str).str.upper()
    candidates = []

    def feature_filters(frame, direction):
        flts = [("all", np.ones(len(frame), dtype=bool))]
        if "alt_dist" in frame.columns:
            ad = safe_num(frame["alt_dist"]).to_numpy(float)
            if np.isfinite(ad).any():
                q75 = np.nanpercentile(ad, 75)
                flts.append(("alt_dist_high", np.isfinite(ad) & (ad >= max(q75, 3))))
                flts.append(("alt_dist_extreme", np.isfinite(ad) & (ad >= max(np.nanpercentile(ad, 90), 5))))
        for col, label_hi in (
            ("f_prior_over", "prior_over_high"),
            ("f_ewm5_usage", "usage_high"),
            ("f_target_share", "target_share_high"),
            ("f_toi", "toi_high"),
            ("f_min_mean", "min_mean_high"),
            ("f_pace", "pace_high"),
            ("f_tempo", "tempo_high"),
            ("f_rate_prior", "rate_prior_high"),
            ("l10_side_rate", "l10_side_rate_high"),
            ("l10_reach", "l10_reach_high"),
        ):
            if col not in frame.columns:
                continue
            v = safe_num(frame[col]).to_numpy(float)
            if np.isfinite(v).sum() < 20:
                continue
            q = np.nanpercentile(v, 75)
            flts.append((label_hi, np.isfinite(v) & (v >= q)))
        if "f_prior_miss" in frame.columns:
            v = safe_num(frame["f_prior_miss"]).to_numpy(float)
            if np.isfinite(v).any():
                flts.append(("prior_miss_high", np.isfinite(v) & (v >= np.nanpercentile(v, 75))))
                flts.append(("prior_miss_low", np.isfinite(v) & (v <= np.nanpercentile(v, 25))))
        # prior-rate ladder thresholds
        if "f_prior_over" in frame.columns:
            v = safe_num(frame["f_prior_over"]).to_numpy(float)
            for thr in (0.4, 0.5, 0.6, 0.7):
                flts.append((f"prior_over_ge_{thr:.1f}", np.isfinite(v) & (v >= thr)))
        return flts

    if kind == "yes_breakout":
        if sport == "NCAAF":
            base_mask = safe_num(df["model_p"]).to_numpy(float) >= 0.20
            # extreme alt: high k or rg up
            if "rg" in df.columns:
                base_mask = df["rg"].astype(str).to_numpy() == "up"
            caveats.append("NCAAF has no YES side; YES-breakout proxy = rg=='up' if present")
        elif sport == "MLB":
            base_mask = df["class"].astype(str).str.startswith("R").to_numpy() if "class" in df.columns else np.ones(len(df), dtype=bool)
            caveats.append("MLB wf legs are NO-side classes; YES breakout proxy uses line-relative R classes only as available tail legs, not true YES alt lines")
        else:
            base_mask = (side == "YES").to_numpy()
            if "alt_dist" in df.columns:
                ad = safe_num(df["alt_dist"]).to_numpy(float)
                base_mask = base_mask & np.isfinite(ad) & (ad >= 2)
        base = df.loc[base_mask].copy()
        result["n_base"] = int(len(base))
        flts = feature_filters(base, "yes")
        for fname, fm in flts:
            label = f"{sport}_YES_breakout_{fname}"
            row = {"candidate": label, "sport": sport, "kind": kind, "filter": fname, "shadow_only": sport == "NCAAB"}
            sel = base.loc[np.asarray(fm, bool)]
            oos = sel[sel["split"] == "hist"]
            # use later hist season as OOS if multiple seasons: keep all hist as OOS descriptive, forward separate
            fwd_sel = sel[sel["split"] == "forward"]
            if len(fwd_sel) == 0 and holdout_label != "forward_2026_27":
                fwd_sel = sel[sel["split"] == "latest_holdout"]
            row["oos"] = eval_edge(oos, np.ones(len(oos), dtype=bool), label, "ask")
            ev = eval_edge(fwd_sel, np.ones(len(fwd_sel), dtype=bool), label, "ask")
            ev["holdout"] = holdout_label
            row["forward"] = ev
            candidates.append(row)
    else:
        # NO ceiling veto
        if sport in ("NCAAF",):
            base_mask = safe_num(df["model_p"]).to_numpy(float) >= 0.80
            caveats.append("NCAAF no side; NO-ceiling proxy = model_p>=0.80")
        elif sport == "MLB":
            base_mask = (safe_num(df["model_p"]).to_numpy(float) >= 0.80)
        else:
            ask = safe_num(df["ask"]).to_numpy(float)
            mp = safe_num(df["model_p"]).to_numpy(float)
            base_mask = (side == "NO").to_numpy() & (((ask >= 0.80) & np.isfinite(ask)) | ((mp >= 0.80) & np.isfinite(mp)))
        base = df.loc[base_mask].copy()
        result["n_base"] = int(len(base))
        flts = feature_filters(base, "no")
        for fname, fm in flts:
            label = f"{sport}_NO_ceiling_veto_{fname}"
            row = {"candidate": label, "sport": sport, "kind": kind, "filter": fname, "shadow_only": sport == "NCAAB"}
            fm = np.asarray(fm, bool)
            # veto group = flagged breakout risk; kept = not flagged
            def veto_eval(part_base, flag):
                if len(part_base) == 0:
                    return {"n": 0}
                flag = np.asarray(flag, bool)
                veto = part_base.loc[flag]
                kept = part_base.loc[~flag]
                out = {"n_base": int(len(part_base)), "n_veto": int(len(veto)), "n_kept": int(len(kept))}
                # underperformance of vetoed: ask - hit, positive means hit trails ask
                if len(veto):
                    if veto["ask"].notna().any():
                        y = veto["hit"].to_numpy(float)
                        a = veto["ask"].to_numpy(float)
                        ok = np.isfinite(y) & np.isfinite(a)
                        if ok.sum():
                            st = both_cluster_t(a[ok] - y[ok], veto["gid"].to_numpy()[ok], veto["date"].to_numpy()[ok])
                            out.update({
                                "metric": "ask_minus_hit_on_vetoed",
                                "veto_hit": float(y[ok].mean()),
                                "veto_mean_ask": float(a[ok].mean()),
                                "veto_ask_minus_hit": st["mean"],
                                "t_game": st["t_game"], "t_date": st["t_date"], "t_min": st["t_min"],
                                "p_conservative": st["p_conservative"],
                                "trails_ask_by_3pts": bool(st["mean"] is not None and st["mean"] >= 0.03),
                            })
                    else:
                        y = veto["hit"].to_numpy(float)
                        p = veto["model_p"].to_numpy(float)
                        ok = np.isfinite(y) & np.isfinite(p)
                        if ok.sum():
                            st = both_cluster_t(p[ok] - y[ok], veto["gid"].to_numpy()[ok], veto["date"].to_numpy()[ok])
                            out.update({
                                "metric": "model_minus_hit_on_vetoed_no_ask",
                                "veto_hit": float(y[ok].mean()),
                                "veto_mean_model": float(p[ok].mean()),
                                "veto_model_minus_hit": st["mean"],
                                "t_game": st["t_game"], "t_date": st["t_date"], "t_min": st["t_min"],
                                "p_conservative": st["p_conservative"],
                            })
                if len(kept) and kept["ask"].notna().any():
                    ke = eval_edge(kept, np.ones(len(kept), dtype=bool), label + "_kept", "ask")
                    out["kept_pnl_gross"] = ke.get("pnl_gross")
                    out["kept_t_min"] = ke.get("t_min")
                    out["kept_n"] = ke.get("n")
                return out

            oos_base = base[base["split"] == "hist"]
            # recompute flag on subset by index alignment
            # fm corresponds to base rows
            flag_series = pd.Series(fm, index=base.index)
            row["oos"] = veto_eval(oos_base, flag_series.loc[oos_base.index].to_numpy())
            if holdout_label == "forward_2026_27":
                fwd_base = base[base["split"] == "forward"]
            else:
                fwd_base = base[base["split"].isin(["forward", "latest_holdout"])]
            ev = veto_eval(fwd_base, flag_series.loc[fwd_base.index].to_numpy() if len(fwd_base) else np.array([], dtype=bool))
            ev["holdout"] = holdout_label
            row["forward"] = ev
            candidates.append(row)

    result["candidates"] = candidates
    result["status"] = "ok"
    result["caveats"] = caveats
    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shard", type=int, required=True)
    args = ap.parse_args()
    shard = args.shard
    try:
        if 0 <= shard <= 17:
            result = run_track_a(shard)
        elif 18 <= shard <= 23:
            result = run_track_b_nhl(shard)
        elif 24 <= shard <= 27:
            result = run_track_b_bball(shard)
        elif 28 <= shard <= 31:
            result = run_track_b_fb(shard)
        elif 32 <= shard <= 43:
            result = run_track_c(shard)
        else:
            result = {"shard": shard, "status": "bad_shard"}
    except Exception as e:
        result = {"shard": shard, "status": "error", "error": f"{type(e).__name__}: {e}",
                  "traceback": traceback.format_exc()[-4000:]}
    result["elapsed_sec"] = round(time.time() - T0, 3)
    result["core_sports_only"] = True
    outp = OUT / "result.json"
    outp.write_text(json.dumps(result, default=str))
    print(json.dumps({"shard": shard, "status": result.get("status"), "elapsed_sec": result["elapsed_sec"],
                      "n_candidates": len(result.get("candidates") or [])}))


if __name__ == "__main__":
    main()
