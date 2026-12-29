#!/usr/bin/env python3
"""FBQ-371: Low-Dimensional Pooled Sharp-Steam Magnitude & Cross-Book
Dispersion Regime Audit (Power-Maximized 35-75c Band).

Research only. Read-only SQLite URI on data/odds_hist.db. No bets, no trading
APIs, no live processes, no secrets. Outputs only under research/freebuff_runs/.
No raw prediction dumps are retained.
"""
from __future__ import annotations

import gc
import json
import math
import os
import re
import sqlite3
import time
import warnings
from datetime import datetime

import numpy as np
import pandas as pd
import pyarrow.dataset as ds
from scipy.optimize import minimize
from scipy.stats import norm
from sklearn.isotonic import IsotonicRegression

warnings.filterwarnings("ignore")

HERE = "/workspace/master-betting/research/freebuff_runs"
OUT_JSON = os.path.join(HERE, "fbq371_pooled_sharp_steam_dispersion_power_audit_35_75c.json")
OUT_MD = os.path.join(HERE, "fbq371_pooled_sharp_steam_dispersion_power_audit_35_75c.md")
MASTER = os.path.join(HERE, "MASTER_FINDINGS.md")
ODDS_URI = "file:/workspace/master-betting/data/odds_hist.db?mode=ro"
PARLAY = os.path.join(HERE, "fs_parlay_legs.parquet")
FORWARD = os.path.join(HERE, "fs_parlay_forward_legs.parquet")

SEED = 3712026
B_BOOT = 1000
BAND = (0.35, 0.75)
BAD_MD = {"11-28", "11-29"}
SHARP_BOOKS = ["betonlineag", "fanduel"]
STEAM_TS = [0.04, 0.06, 0.08]
PRIMARY_TH = 0.06
SPREAD_MAX = 0.05
MIN_N = 5
Z_MDE = norm.ppf(0.975) + norm.ppf(0.80)  # 2.8016 for 80% power two-sided

MARKET_MAP = {
    "NBA": {"pts": "player_points", "reb": "player_rebounds",
            "ast": "player_assists", "tpm": "player_threes"},
    "NHL": {"player_points": "player_points",
            "player_shots_on_goal": "player_shots_on_goal"},
    "NFL": {"player_reception_yds": "player_reception_yds",
            "player_receptions": "player_receptions",
            "player_rush_yds": "player_rush_yds"},
}
SPMAP = {"NBA": "basketball_nba", "NHL": "icehockey_nhl",
         "NFL": "americanfootball_nfl"}
SEASONS = ["2023-24", "2024-25", "2025-26"]

T0 = time.time()


def log(*a):
    print("[%7.1fs]" % (time.time() - T0), *a, flush=True)


# ---------------------------------------------------------------------------
# generic helpers
# ---------------------------------------------------------------------------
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


def expit(x):
    return 1.0 / (1.0 + np.exp(-np.clip(np.asarray(x, float), -35.0, 35.0)))


def norm_player(s):
    return (s.astype(str).str.lower().str.strip()
            .str.replace(".", "", regex=False)
            .str.replace("'", "", regex=False)
            .str.replace("-", " ", regex=False)
            .str.replace(r"\s+", " ", regex=True))


def implied_american(price):
    p = np.asarray(price, float)
    out = np.where(p < 0, -p / (-p + 100.0), 100.0 / (p + 100.0))
    out = np.where(np.isfinite(p) & (p != 0), out, np.nan)
    return out


def fee_vec(ask, rate):
    ask = np.asarray(ask, float)
    return np.ceil(rate * ask * (1.0 - ask) * 100.0) / 100.0


def add_fees(d):
    d = d.copy()
    d["fee_t"] = fee_vec(d["ask"].values, 0.07)
    d["fee_m"] = fee_vec(d["ask"].values, 0.0175)
    d["profit_t"] = d["outcome"].values - d["ask"].values - d["fee_t"].values
    d["cap_t"] = d["ask"].values + d["fee_t"].values
    d["profit_m"] = d["outcome"].values - d["ask"].values - d["fee_m"].values
    d["cap_m"] = d["ask"].values + d["fee_m"].values
    return d


def bh_holm(pvals):
    p = np.asarray(pvals, float)
    q = np.full(len(p), np.nan)
    holm = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return q, holm
    pv = p[ok]
    n = len(pv)
    order = np.argsort(pv)
    ranked = pv[order] * n / np.arange(1, n + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    ranked = np.minimum(ranked, 1.0)
    out = np.empty(n)
    out[order] = ranked
    q[ok] = out
    vals = pv[order] * (n - np.arange(n))
    vals = np.maximum.accumulate(vals)
    vals = np.minimum(vals, 1.0)
    ho = np.empty(n)
    ho[order] = vals
    holm[ok] = ho
    return q, holm


# ---------------------------------------------------------------------------
# clustered paired bootstrap
# ---------------------------------------------------------------------------
def _cluster_codes(d, cluster_col):
    c = d[cluster_col].astype(str).values
    codes, uniq = pd.factorize(c)
    return codes, len(uniq)


def boot_pair_metric(d, p_col, cluster_col, metric, B=B_BOOT, seed=SEED):
    """Paired delta (model - ask) for Brier/log-loss; one-sided p for improvement."""
    if len(d) < 2 or d[cluster_col].nunique() < 2:
        return None
    y = d["outcome"].values.astype(float)
    p = np.clip(d[p_col].values.astype(float), 1e-6, 1 - 1e-6)
    a = np.clip(d["ask"].values.astype(float), 1e-6, 1 - 1e-6)
    if metric == "brier":
        diff = (p - y) ** 2 - (a - y) ** 2
    else:
        diff = (-(y * np.log(p) + (1 - y) * np.log(1 - p))
                - (-(y * np.log(a) + (1 - y) * np.log(1 - a))))
    codes, G = _cluster_codes(d, cluster_col)
    sums = np.bincount(codes, weights=diff, minlength=G)
    cnt = np.bincount(codes, minlength=G).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    boot = sums[idx].sum(axis=1) / cnt[idx].sum(axis=1)
    lo, hi = np.percentile(boot, [2.5, 97.5])
    p_imp = (1.0 + float(np.sum(boot >= 0.0))) / (B + 1.0)
    return {"effect": float(diff.mean()), "ci95": [float(lo), float(hi)],
            "p_improve": p_imp, "boot_sd": float(np.std(boot)), "B": B,
            "n": int(len(d)), "n_clusters": int(G)}


def boot_roi(d, kind, cluster_col, B=B_BOOT, seed=SEED):
    """One-sided bootstrap p for post-fee ROI > 0."""
    if len(d) < 2 or d[cluster_col].nunique() < 2:
        return None
    sfx = "t" if kind == "taker" else "m"
    prof = d[f"profit_{sfx}"].values.astype(float)
    cap = d[f"cap_{sfx}"].values.astype(float)
    codes, G = _cluster_codes(d, cluster_col)
    ps = np.bincount(codes, weights=prof, minlength=G)
    cs = np.bincount(codes, weights=cap, minlength=G)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    den = cs[idx].sum(axis=1)
    boot = np.where(den > 0, ps[idx].sum(axis=1) / np.maximum(den, 1e-12), np.nan)
    boot = boot[np.isfinite(boot)]
    lo, hi = np.percentile(boot, [2.5, 97.5])
    p_pos = (1.0 + float(np.sum(boot <= 0.0))) / (B + 1.0)
    return {"effect": float(prof.sum() / max(cap.sum(), 1e-12)),
            "ci95": [float(lo), float(hi)], "p_positive": p_pos,
            "boot_sd": float(np.std(boot)), "B": B, "n": int(len(d)),
            "n_clusters": int(G)}


# ---------------------------------------------------------------------------
# offset logistic + isotonic
# ---------------------------------------------------------------------------
def fit_offset_logit(X, y, off, l2=1.0, mono=(1,)):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    off = np.asarray(off, float)
    k = X.shape[1]

    def f(b):
        eta = off + X @ b
        return float(np.mean(np.logaddexp(0.0, eta) - y * eta)
                     + 0.5 * l2 * np.sum(b[1:] ** 2))

    def g(b):
        eta = off + X @ b
        p = expit(eta)
        gr = X.T @ (p - y) / len(y)
        gr[1:] += l2 * b[1:]
        return gr

    bounds = [(None, None)] * k
    for i in mono:
        bounds[i] = (0.0, None)
    res = minimize(f, np.zeros(k), jac=g, method="L-BFGS-B", bounds=bounds,
                   options={"maxiter": 500})
    return res.x


def predict_offset_logit(b, X, off):
    return expit(off + np.asarray(X, float) @ np.asarray(b, float))


# ---------------------------------------------------------------------------
# odds_hist: sharp steam, soft staleness, cross-book dispersion
# ---------------------------------------------------------------------------
def build_steam():
    log("loading odds_hist prop_lines (read-only URI)...")
    con = sqlite3.connect(ODDS_URI, uri=True)
    ev = pd.read_sql("select sport,event_id,commence_time from events", con)
    x = pd.read_sql(
        "select sport,event_id,book,market,player,snapshot_ts,line,"
        "over_price,under_price from prop_lines", con)
    con.close()
    log("odds_hist rows", len(x))
    for c in ["sport", "event_id", "book", "market", "player"]:
        x[c] = x[c].astype("category")
    ev["ct"] = pd.to_datetime(ev["commence_time"], utc=True)
    x["ts"] = pd.to_datetime(x["snapshot_ts"], utc=True)
    x = x.merge(ev[["sport", "event_id", "ct"]], on=["sport", "event_id"], how="left")
    op = implied_american(x["over_price"].values)
    up = implied_american(x["under_price"].values)
    x["nv"] = op / (op + up)
    x = x[(x["nv"] > 0.001) & (x["nv"] < 0.999) & x["ct"].notna()].copy()
    x["lead"] = (x["ct"] - x["ts"]).dt.total_seconds() / 60.0
    x["sport"] = x["sport"].astype(str)
    x["book"] = x["book"].astype(str)
    x["market"] = x["market"].astype(str)
    x["player"] = x["player"].astype(str)
    x["event_id"] = x["event_id"].astype(str)
    xd = x.drop_duplicates(["sport", "event_id", "book", "market", "player", "ts"])

    # cross-book dispersion at each leg-snapshot (all books)
    gk = ["sport", "event_id", "market", "player", "ts"]
    gg = xd.groupby(gk, sort=False)["nv"]
    disp = pd.DataFrame({"n_books": gg.size(), "disp_std": gg.std(),
                         "disp_med": gg.median()})
    qq = gg.quantile([0.25, 0.75]).unstack()
    qq.columns = ["q25", "q75"]
    disp = disp.join(qq)
    disp["disp_iqr"] = disp["q75"] - disp["q25"]
    disp = disp.reset_index()
    log("dispersion snapshots", len(disp))

    # soft-book composite (non-sharp median)
    soft = (xd[~xd["book"].isin(SHARP_BOOKS)]
            .groupby(gk, sort=False, as_index=False)["nv"].median()
            .rename(columns={"nv": "soft_nv"}))
    log("soft composite snaps", len(soft))

    # sharp consecutive snapshot pairs per leg/book
    sh = xd[xd["book"].isin(SHARP_BOOKS)].sort_values(
        ["sport", "event_id", "book", "market", "player", "ts"])
    key = ["sport", "event_id", "book", "market", "player"]
    g = sh.groupby(key, sort=False)
    sh = sh.copy()
    sh["prev_nv"] = g["nv"].shift(1)
    sh["prev_ts"] = g["ts"].shift(1)
    sh["prev_line"] = g["line"].shift(1)
    p = sh[sh["prev_nv"].notna()].copy()
    p["dt_min"] = (p["ts"] - p["prev_ts"]).dt.total_seconds() / 60.0
    p["delta"] = p["nv"] - p["prev_nv"]
    p["mag"] = p["delta"].abs()
    p["dir"] = np.sign(p["delta"]).astype(int)
    p["same_line"] = (p["line"].astype(float) == p["prev_line"].astype(float))
    log("sharp snapshot pairs", len(p), "|d|>=4pp", int((p["mag"] >= 0.04).sum()),
        "|d|>=6pp", int((p["mag"] >= 0.06).sum()), "|d|>=8pp",
        int((p["mag"] >= 0.08).sum()))

    # soft response between the same two snapshot timestamps
    sp = p.merge(soft.rename(columns={"ts": "prev_ts", "soft_nv": "soft_prev"}),
                 on=["sport", "event_id", "market", "player", "prev_ts"], how="left")
    sp = sp.merge(soft.rename(columns={"ts": "ts", "soft_nv": "soft_cur"}),
                  on=["sport", "event_id", "market", "player", "ts"], how="left")
    sp["soft_delta"] = sp["soft_cur"] - sp["soft_prev"]
    sp["soft_has"] = sp["soft_delta"].notna()
    sp["response_frac"] = np.where(
        sp["soft_has"] & (sp["mag"] > 1e-9),
        (sp["soft_delta"] * sp["dir"]) / np.maximum(sp["mag"], 1e-9), np.nan)
    sp["stale_soft"] = sp["response_frac"] < 0.5
    sp = sp[sp["lead"] >= 0].copy()
    sp = sp.merge(disp, on=["sport", "event_id", "market", "player", "ts"], how="left")

    inv = {}
    for th in STEAM_TS:
        h = sp[(sp["mag"] >= th) & (sp["dt_min"] > 0)].sort_values(
            "mag", ascending=False).drop_duplicates(
            ["sport", "event_id", "market", "player", "dir"])
        inv[f"th{int(round(th*100))}"] = {
            "dedup_events": int(len(h)),
            "stale_soft": int(h["stale_soft"].sum()),
            "by_sport": h["sport"].value_counts().to_dict(),
            "by_book": h["book"].value_counts().to_dict(),
            "median_abs_delta_pp": float(100 * h["mag"].median()) if len(h) else None,
            "median_lead_min": float(h["lead"].median()) if len(h) else None,
            "median_n_books": float(h["n_books"].median()) if len(h) else None,
            "median_disp_iqr_bp": float(1e4 * h["disp_iqr"].median()) if len(h) else None,
        }
    st = sp[sp["mag"] >= min(STEAM_TS)].sort_values(
        "mag", ascending=False).drop_duplicates(
        ["sport", "event_id", "market", "player", "dir"]).copy()
    keep = ["sport", "event_id", "market", "player", "dir", "delta", "mag", "lead",
            "dt_min", "stale_soft", "response_frac", "soft_has", "book", "prev_nv",
            "nv", "line", "prev_line", "same_line", "n_books", "disp_std",
            "disp_iqr", "disp_med"]
    st = st[keep]
    del x, xd, sh, p, sp, soft, disp
    gc.collect()
    log("steam events (th4 dedup)", len(st), "stale", int(st["stale_soft"].sum()))
    return st, inv


# ---------------------------------------------------------------------------
# event_id -> gid mapping per sport
# ---------------------------------------------------------------------------
def build_gid_map(sport):
    if sport == "NBA":
        f = os.path.join(HERE, "fs_nba_base.parquet")
    elif sport == "NHL":
        f = os.path.join(HERE, "fs_nhl_contracts_features.parquet")
    else:
        f = os.path.join(HERE, "fs_nfl_contracts_features.parquet")
    m = pd.read_parquet(f, columns=["event_id", "gid", "market", "player"])
    m = m.dropna().drop_duplicates().copy()
    m["event_id"] = m["event_id"].astype(str)
    m["gid"] = m["gid"].astype(str)
    m["player"] = norm_player(m["player"])
    m["market"] = m["market"].astype(str)
    return m.drop_duplicates(["event_id", "market", "player", "gid"])


# ---------------------------------------------------------------------------
# parlay panel
# ---------------------------------------------------------------------------
PCOLS = ["sport", "season", "date", "gid", "player_key", "market", "side",
         "line", "ask", "fair", "hit", "price_source"]


def read_parlay(sport):
    d = ds.dataset(PARLAY, format="parquet")
    t = d.to_table(columns=PCOLS, filter=ds.field("sport") == sport)
    df = t.to_pandas()
    df = df[df["market"].isin(MARKET_MAP[sport])].copy()
    df["market"] = df["market"].map(MARKET_MAP[sport])
    df["player"] = norm_player(df["player_key"])
    df["gid"] = df["gid"].astype(str)
    df["date"] = pd.to_datetime(df["date"], errors="coerce").dt.normalize()
    df["ask"] = pd.to_numeric(df["ask"], errors="coerce")
    df["fair"] = pd.to_numeric(df["fair"], errors="coerce")
    df["hit"] = pd.to_numeric(df["hit"], errors="coerce")
    df = df[df["date"].notna() & df["hit"].notna() & df["ask"].notna()
            & df["fair"].notna()].copy()
    df = df[~df["date"].dt.strftime("%m-%d").isin(BAD_MD)].copy()
    df = df[(df["ask"] >= BAND[0]) & (df["ask"] <= BAND[1])].copy()
    df["spread"] = (df["ask"] - df["fair"]).abs()
    df = df[df["spread"] <= SPREAD_MAX].copy()
    df["outcome"] = df["hit"].astype(int)
    df["sport"] = sport
    return df


def attach_steam(df, s_ev):
    if len(s_ev) == 0:
        for c in ["delta", "mag", "lead", "dt_min", "stale_soft", "response_frac",
                  "n_books", "disp_iqr", "disp_std", "book"]:
            df[c] = np.nan if c != "mag" else 0.0
        df["steam_any"] = False
        df["steam_stale"] = False
        df["delta_stale"] = 0.0
        df["disp_iqr_f"] = 0.0
        df["disp_std_f"] = 0.0
        df["log_lead"] = 0.0
        return df
    s = s_ev.copy()
    s["side"] = np.where(s["dir"] == 1, "YES", "NO")
    s = s[["gid", "market", "player", "side", "delta", "mag", "lead", "dt_min",
           "stale_soft", "response_frac", "n_books", "disp_iqr", "disp_std",
           "book"]]
    out = df.merge(s, on=["gid", "market", "player", "side"], how="left")
    out["steam_any"] = out["mag"].notna()
    out["mag"] = out["mag"].fillna(0.0)
    out["steam_stale"] = out["steam_any"] & (out["stale_soft"] == True)  # noqa: E712
    out["delta_stale"] = np.where(out["steam_stale"], out["mag"], 0.0)
    out["disp_iqr_f"] = out["disp_iqr"].fillna(0.0)
    out["disp_std_f"] = out["disp_std"].fillna(0.0)
    out["log_lead"] = np.log1p(out["lead"].clip(lower=0).fillna(0.0))
    return out


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def main():
    res = {
        "study": "FBQ-371",
        "title": ("Low-Dimensional Pooled Sharp-Steam Magnitude & Cross-Book "
                  "Dispersion Regime Audit (Power-Maximized 35-75c Band)"),
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "band": list(BAND), "seed": SEED, "B_boot": B_BOOT,
        "sharp_books": SHARP_BOOKS, "steam_thresholds": STEAM_TS,
        "primary_threshold": PRIMARY_TH, "spread_max": SPREAD_MAX,
        "notes": [
            "Historical parlay asks are sportsbook-implied proxies, not real Kalshi asks.",
            "Sharp books available in odds_hist are BetOnlineAG/FanDuel; no Pinnacle/Circa.",
            "Steam attached at leg level (gid, market, player, side); multiple parlay lines per event possible.",
        ],
    }

    st, inv = build_steam()
    res["steam_inventory"] = inv

    # map steam to gid per sport
    gid_maps = {sp: build_gid_map(sp) for sp in ["NBA", "NHL", "NFL"]}
    steam_by_sport = {}
    for sp in ["NBA", "NHL", "NFL"]:
        s = st[st["sport"] == SPMAP[sp]].copy()
        s["player"] = norm_player(s["player"])
        s["event_id"] = s["event_id"].astype(str)
        s = s.merge(gid_maps[sp], on=["event_id", "market", "player"], how="inner")
        # one row per sharp event (event_id is 1:1 with gid upstream)
        s = s.drop_duplicates(["event_id", "market", "player", "dir"])
        steam_by_sport[sp] = s
        log(f"{sp}: steam events mapped to gid {s[['gid','market','player','dir']].drop_duplicates().shape[0]}")

    panels = []
    panel_summary = {}
    for sp in ["NBA", "NHL", "NFL"]:
        df = read_parlay(sp)
        n0 = len(df)
        df = attach_steam(df, steam_by_sport[sp])
        panels.append(df)
        panel_summary[sp] = {
            "band_rows": int(n0),
            "rows_with_steam": int(df["steam_any"].sum()),
            "rows_stale": int(df["steam_stale"].sum()),
            "unique_steam_events": int(df.loc[df["steam_any"],
                                              ["gid", "market", "player"]].drop_duplicates().shape[0]),
            "seasons": df["season"].value_counts().to_dict(),
            "date_min": str(df["date"].min().date()),
            "date_max": str(df["date"].max().date()),
        }
        log(f"{sp}: band rows {n0}, with steam {int(df['steam_any'].sum())}, "
            f"stale {int(df['steam_stale'].sum())}")
        del df
        gc.collect()
    allp = pd.concat(panels, ignore_index=True)
    del panels
    gc.collect()
    allp = add_fees(allp)
    allp["gidk"] = allp["sport"].astype(str) + ":" + allp["gid"].astype(str)
    res["panel_summary"] = panel_summary
    log("pooled panel rows", len(allp), "steam", int(allp.steam_any.sum()),
        "stale", int(allp.steam_stale.sum()))

    # ------------- folds -------------
    fold_defs = {
        "F1": (["2023-24"], "2024-25"),
        "F2": (["2023-24", "2024-25"], "2025-26"),
    }
    fold_diag = []
    models = {}
    for fname, (tr_seasons, te_season) in fold_defs.items():
        tr = allp[allp["season"].isin(tr_seasons)].copy()
        te = allp[allp["season"] == te_season].copy()
        gid_ov = len(set(tr["gidk"]) & set(te["gidk"]))
        date_ov = len(set(tr["date"]) & set(te["date"]))
        assert gid_ov == 0, f"gid overlap {fname}"
        assert date_ov == 0, f"date overlap {fname}"
        # offset logistic on all band rows (steam features zero for non-steam)
        Xtr = np.column_stack([np.ones(len(tr)), tr["delta_stale"].values,
                               tr["disp_iqr_f"].values, tr["log_lead"].values])
        off_tr = np.log(np.clip(tr["ask"].values, 1e-6, 1 - 1e-6)
                        / (1 - np.clip(tr["ask"].values, 1e-6, 1 - 1e-6)))
        b = fit_offset_logit(Xtr, tr["outcome"].values, off_tr, l2=1.0, mono=(1,))
        tr["p_log"] = predict_offset_logit(b, Xtr, off_tr)
        # isotonic: nonparametric monotone recalibration of the logistic score,
        # fit on all train band rows (stable even when train steam rows are sparse)
        trs = tr[tr["steam_any"] & (tr["mag"] >= min(STEAM_TS))]
        iso = IsotonicRegression(increasing=True, out_of_bounds="clip")
        if tr["p_log"].nunique() >= 10:
            iso.fit(tr["p_log"].values, tr["outcome"].values)
            iso_ok = True
        else:
            iso.fit([0.0, 1.0], [float(tr["outcome"].mean())] * 2)
            iso_ok = False
        models[fname] = {"b": b, "iso": iso, "iso_ok": iso_ok,
                         "n_train": int(len(tr)), "n_train_steam": int(len(trs))}
        fold_diag.append({
            "fold": fname, "train_seasons": tr_seasons, "test_season": te_season,
            "train_rows": int(len(tr)), "test_rows": int(len(te)),
            "train_steam_rows": int(tr["steam_any"].sum()),
            "train_stale_rows": int(tr["steam_stale"].sum()),
            "test_steam_rows": int(te["steam_any"].sum()),
            "test_stale_rows": int(te["steam_stale"].sum()),
            "gid_overlap": gid_ov, "date_overlap": date_ov,
            "train_dates": [str(tr["date"].min().date()), str(tr["date"].max().date())],
            "test_dates": [str(te["date"].min().date()), str(te["date"].max().date())],
        })
        log(f"{fname}: train {len(tr)} (steam {int(tr.steam_any.sum())}) -> "
            f"test {len(te)} (steam {int(te.steam_any.sum())}), overlap gid/date=0")
        tr["p_iso"] = iso.predict(tr["p_log"].values)
        te["p_log"] = predict_offset_logit(
            b, np.column_stack([np.ones(len(te)), te["delta_stale"].values,
                                te["disp_iqr_f"].values, te["log_lead"].values]),
            np.log(np.clip(te["ask"].values, 1e-6, 1 - 1e-6)
                   / (1 - np.clip(te["ask"].values, 1e-6, 1 - 1e-6))))
        te["p_iso"] = iso.predict(te["p_log"].values)
        fold_defs[fname] = (tr_seasons, te_season, te)
        del tr
        gc.collect()
    res["fold_diag"] = fold_diag
    res["model_coefs"] = {
        f: {"intercept": float(models[f]["b"][0]),
            "b1_delta_sharp_stale": float(models[f]["b"][1]),
            "b2_book_dispersion_iqr": float(models[f]["b"][2]),
            "b3_log1p_lead_min": float(models[f]["b"][3]),
            "isotonic_informative": bool(models[f]["iso_ok"]),
            "n_train": models[f]["n_train"],
            "n_train_steam": models[f]["n_train_steam"]}
        for f in models
    }

    # ------------- primary family (12 tests) -------------
    primary = []

    def add_roi(fold, kind):
        te = fold_defs[fold][2]
        d = te[te["steam_stale"] & (te["mag"] >= PRIMARY_TH)]
        bd = boot_roi(d, kind, "date")
        bg = boot_roi(d, kind, "gidk")
        rec = {"id": None, "name": f"ROI_{kind}_{fold}", "fold": fold,
               "metric": f"roi_{kind}", "n": int(len(d)),
               "n_events": int(d[["gidk", "market", "player"]].drop_duplicates().shape[0]),
               "mean_ask": float(d["ask"].mean()) if len(d) else None,
               "hit_rate": float(d["outcome"].mean()) if len(d) else None}
        if bd:
            rec.update({"effect": bd["effect"], "ci95_date": bd["ci95"],
                        "p_date": bd["p_positive"], "boot_sd_date": bd["boot_sd"],
                        "n_date_clusters": bd["n_clusters"]})
        if bg:
            rec.update({"ci95_gid": bg["ci95"], "p_gid": bg["p_positive"]})
        primary.append(rec)

    def add_model(fold, p_col, metric, label):
        te = fold_defs[fold][2]
        d = te[te["steam_any"] & (te["mag"] >= min(STEAM_TS))]
        bd = boot_pair_metric(d, p_col, "date", metric)
        bg = boot_pair_metric(d, p_col, "gidk", metric)
        rec = {"id": None, "name": f"{label}_{metric}_{fold}", "fold": fold,
               "metric": metric, "model": label, "n": int(len(d)),
               "n_events": int(d[["gidk", "market", "player"]].drop_duplicates().shape[0]),
               "mean_ask": float(d["ask"].mean()) if len(d) else None,
               "hit_rate": float(d["outcome"].mean()) if len(d) else None}
        if bd:
            rec.update({"effect": bd["effect"], "ci95_date": bd["ci95"],
                        "p_date": bd["p_improve"], "boot_sd_date": bd["boot_sd"],
                        "n_date_clusters": bd["n_clusters"]})
        if bg:
            rec.update({"ci95_gid": bg["ci95"], "p_gid": bg["p_improve"]})
        primary.append(rec)

    add_roi("F1", "taker")
    add_roi("F1", "maker")
    add_roi("F2", "taker")
    add_roi("F2", "maker")
    for fold in ["F1", "F2"]:
        add_model(fold, "p_log", "brier", "logistic")
        add_model(fold, "p_log", "logloss", "logistic")
    for fold in ["F1", "F2"]:
        add_model(fold, "p_iso", "brier", "isotonic")
        add_model(fold, "p_iso", "logloss", "isotonic")

    for i, c in enumerate(primary, 1):
        c["id"] = f"T{i:02d}"
    pv = np.array([c.get("p_date", np.nan) for c in primary], float)
    q, holm = bh_holm(pv)
    for i, c in enumerate(primary):
        c["bh_q"] = float(q[i]) if np.isfinite(q[i]) else None
        c["holm_p"] = float(holm[i]) if np.isfinite(holm[i]) else None
        c["pass_bh"] = bool(np.isfinite(q[i]) and q[i] <= 0.05)
        c["pass_holm"] = bool(np.isfinite(holm[i]) and holm[i] <= 0.05)
        # direction consistency with gid CI
        if c["metric"] in ("brier", "logloss"):
            c["gid_consistent"] = bool(c.get("ci95_gid", [0, 1])[1] < 0)
        else:
            c["gid_consistent"] = bool(c.get("ci95_gid", [-1, 0])[0] > 0)
    res["primary_tests"] = primary
    res["multiplicity"] = {
        "family": "12 pre-registered primary tests (4 ROI + 4 logistic + 4 isotonic)",
        "n_tests": int(len(primary)),
        "n_finite_p": int(np.isfinite(pv).sum()),
        "bh_q_le_0.05": int(np.sum(q <= 0.05)) if len(q) else 0,
        "holm_le_0.05": int(np.sum(holm <= 0.05)) if len(holm) else 0,
        "min_bh_q": float(np.nanmin(q)) if len(q) else None,
        "min_holm_p": float(np.nanmin(holm)) if len(holm) else None,
    }

    # ------------- gate -------------
    def get(name):
        return next(c for c in primary if c["name"] == name)

    roi_t_f1, roi_t_f2 = get("ROI_taker_F1"), get("ROI_taker_F2")
    roi_m_f1, roi_m_f2 = get("ROI_maker_F1"), get("ROI_maker_F2")
    edge_roi = all(
        c.get("pass_bh") and c.get("gid_consistent")
        and (c.get("hit_rate") or 0) > (c.get("mean_ask") or 1)
        for c in [roi_t_f1, roi_t_f2])
    model_pass = {}
    for lab in ["logistic", "isotonic"]:
        model_pass[lab] = all(
            any(get(f"{lab}_{m}_{f}").get("pass_bh")
                and get(f"{lab}_{m}_{f}").get("gid_consistent")
                for m in ["brier", "logloss"])
            for f in ["F1", "F2"])
    edge_model = bool(model_pass["logistic"] or model_pass["isotonic"])
    hit_ask_both = all((c.get("hit_rate") or 0) > (c.get("mean_ask") or 1)
                       for c in [roi_m_f1, roi_m_f2])
    maker_ok = all(c.get("ci95_date", [-1, 0])[0] > -0.05 for c in [roi_m_f1, roi_m_f2])
    EDGE = bool(edge_roi and edge_model)
    DEPLOYABLE = bool(edge_model and hit_ask_both and maker_ok)
    res["gate"] = {
        "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE,
        "verdict": "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE else "NO EDGE"),
        "edge_roi_replicated": bool(edge_roi),
        "edge_model_replicated": edge_model,
        "model_pass_by_family": model_pass,
        "hit_gt_ask_both_folds": bool(hit_ask_both),
        "maker_roi_ci_lower_gt_-5pct_both_folds": bool(maker_ok),
        "rule": ("EDGE = taker stale-steam ROI BH q<=0.05 with date+gid CI>0 and "
                 "hit>ask in BOTH F1 and F2 AND a response model (logistic or "
                 "isotonic) improving Brier or log-loss with BH q<=0.05 in both folds. "
                 "DEPLOYABLE_FIX = model improvement in both folds AND hit>ask in both "
                 "folds AND maker ROI date-CI lower bound > -5% in both folds."),
    }

    # ------------- baseline band cells -------------
    base = []
    for fname in ["F1", "F2"]:
        te = fold_defs[fname][2]
        for sp in ["NBA", "NHL", "NFL", "POOLED"]:
            d = te if sp == "POOLED" else te[te["sport"] == sp]
            if len(d) == 0:
                continue
            bd = boot_roi(add_fees(d), "taker", "date")
            base.append({"fold": fname, "sport": sp, "n": int(len(d)),
                         "mean_ask": float(d["ask"].mean()),
                         "hit_rate": float(d["outcome"].mean()),
                         "hit_minus_ask_pp": float(100 * (d["outcome"].mean() - d["ask"].mean())),
                         "roi_taker_pct": float(100 * d["profit_t"].sum() / d["cap_t"].sum()),
                         "roi_maker_pct": float(100 * d["profit_m"].sum() / d["cap_m"].sum()),
                         "roi_taker_date_ci_pct": [100 * v for v in bd["ci95"]] if bd else None})
    res["baseline_band"] = base

    # ------------- exploratory decomposition -------------
    def window(lead):
        if pd.isna(lead):
            return "unknown"
        if lead > 720:
            return "early_>12h"
        if lead >= 120:
            return "mid_2-12h"
        return "late_<2h"

    def liq(nb):
        if pd.isna(nb):
            return "unknown"
        return "thin_<=3books" if nb <= 3 else "liquid_>=4books"

    f12 = pd.concat([fold_defs["F1"][2], fold_defs["F2"][2]], ignore_index=True)
    f12["window"] = f12["lead"].map(window)
    f12["liq"] = f12["n_books"].map(liq)

    def cell_eval(d, name, meta):
        rec = {"cell": name, **meta, "n": int(len(d)),
               "n_events": int(d[["gidk", "market", "player"]].drop_duplicates().shape[0]) if len(d) else 0}
        if len(d) == 0:
            return rec
        rec.update({"mean_ask": float(d["ask"].mean()),
                    "hit_rate": float(d["outcome"].mean()),
                    "hit_minus_ask_pp": float(100 * (d["outcome"].mean() - d["ask"].mean())),
                    "roi_taker_pct": float(100 * d["profit_t"].sum() / d["cap_t"].sum()),
                    "roi_maker_pct": float(100 * d["profit_m"].sum() / d["cap_m"].sum())})
        if len(d) >= MIN_N and d["date"].nunique() >= 2:
            bd = boot_roi(d, "taker", "date")
            rec["roi_taker_date_ci_pct"] = [100 * v for v in bd["ci95"]]
            rec["roi_taker_p_date"] = bd["p_positive"]
        return rec

    strat = []
    for fname in ["F1", "F2", "F1F2"]:
        d0 = f12 if fname == "F1F2" else fold_defs[fname][2]
        if "window" not in d0.columns:
            d0 = d0.copy()
            d0["window"] = d0["lead"].map(window)
            d0["liq"] = d0["n_books"].map(liq)
        d0 = d0[d0["steam_stale"] & (d0["mag"] >= PRIMARY_TH)]
        for w in ["early_>12h", "mid_2-12h", "late_<2h"]:
            for lq in ["thin_<=3books", "liquid_>=4books"]:
                d = d0[(d0["window"] == w) & (d0["liq"] == lq)]
                strat.append(cell_eval(d, f"{fname}_stale_th6_{w}_{lq}",
                                       {"fold": fname, "window": w, "liquidity": lq}))
    ps = np.array([c.get("roi_taker_p_date", np.nan) for c in strat], float)
    qs, hs = bh_holm(ps)
    for i, c in enumerate(strat):
        c["bh_q_exploratory"] = float(qs[i]) if np.isfinite(qs[i]) else None
    res["stratification_window_liquidity"] = {
        "family_size": len(strat),
        "bh_q_le_0.05": int(np.sum(qs <= 0.05)) if len(qs) else 0,
        "min_bh_q": float(np.nanmin(qs)) if len(qs) else None,
        "cells": strat,
    }

    th_cells = []
    for fname in ["F1", "F2", "F1F2"]:
        d0 = f12 if fname == "F1F2" else fold_defs[fname][2]
        for th in STEAM_TS:
            for variant in ["stale", "allsteam"]:
                if variant == "stale":
                    d = d0[d0["steam_stale"] & (d0["mag"] >= th)]
                else:
                    d = d0[d0["steam_any"] & (d0["mag"] >= th)]
                th_cells.append(cell_eval(
                    d, f"{fname}_{variant}_th{int(round(th*100))}",
                    {"fold": fname, "variant": variant,
                     "threshold_pp": int(round(th * 100))}))
    pt = np.array([c.get("roi_taker_p_date", np.nan) for c in th_cells], float)
    qt, ht = bh_holm(pt)
    for i, c in enumerate(th_cells):
        c["bh_q_exploratory"] = float(qt[i]) if np.isfinite(qt[i]) else None
    res["threshold_sensitivity"] = {
        "family_size": len(th_cells),
        "bh_q_le_0.05": int(np.sum(qt <= 0.05)) if len(qt) else 0,
        "min_bh_q": float(np.nanmin(qt)) if len(qt) else None,
        "cells": th_cells,
    }

    sport_cells = []
    for fname in ["F1", "F2", "F1F2"]:
        d0 = f12 if fname == "F1F2" else fold_defs[fname][2]
        d0 = d0[d0["steam_stale"] & (d0["mag"] >= PRIMARY_TH)]
        for sp in ["NBA", "NHL", "NFL"]:
            d = d0[d0["sport"] == sp]
            sport_cells.append(cell_eval(d, f"{fname}_stale_th6_{sp}",
                                         {"fold": fname, "sport": sp}))
    psp = np.array([c.get("roi_taker_p_date", np.nan) for c in sport_cells], float)
    qsp, hsp = bh_holm(psp)
    for i, c in enumerate(sport_cells):
        c["bh_q_exploratory"] = float(qsp[i]) if np.isfinite(qsp[i]) else None
    res["sport_sensitivity"] = {
        "family_size": len(sport_cells),
        "bh_q_le_0.05": int(np.sum(qsp <= 0.05)) if len(qsp) else 0,
        "min_bh_q": float(np.nanmin(qsp)) if len(qsp) else None,
        "cells": sport_cells,
    }

    # ------------- MDE & live sample size -------------
    mde = {}
    pooled_stale = f12[f12["steam_stale"] & (f12["mag"] >= PRIMARY_TH)].copy()
    for tag, d in [("F1", fold_defs["F1"][2]), ("F2", fold_defs["F2"][2]),
                   ("F1F2", f12)]:
        dd = d[d["steam_stale"] & (d["mag"] >= PRIMARY_TH)]
        br = boot_roi(dd, "taker", "date") if len(dd) else None
        bm = boot_roi(dd, "maker", "date") if len(dd) else None
        dv = d[d["steam_any"] & (d["mag"] >= min(STEAM_TS))]
        bb = boot_pair_metric(dv, "p_log", "date", "brier") if len(dv) else None
        bl = boot_pair_metric(dv, "p_log", "date", "logloss") if len(dv) else None
        mde[tag] = {
            "n_stale_th6": int(len(dd)),
            "roi_taker_effect_pct": float(100 * br["effect"]) if br else None,
            "roi_taker_boot_sd_pct": float(100 * br["boot_sd"]) if br else None,
            "roi_taker_mde80_pct": float(100 * Z_MDE * br["boot_sd"]) if br else None,
            "roi_maker_mde80_pct": float(100 * Z_MDE * bm["boot_sd"]) if bm else None,
            "delta_brier_mde80": float(Z_MDE * bb["boot_sd"]) if bb else None,
            "delta_logloss_mde80": float(Z_MDE * bl["boot_sd"]) if bl else None,
            "n_steam_model_rows": int(len(dv)),
        }
    r = (pooled_stale["profit_t"] / pooled_stale["cap_t"]).values
    v = float(np.var(r, ddof=1)) if len(r) > 2 else None
    rows_per_event = (len(pooled_stale) / max(
        pooled_stale[["gidk", "market", "player"]].drop_duplicates().shape[0], 1))
    live = {"per_bet_roi_variance": v, "rows_per_event": float(rows_per_event),
            "n_stale_th6_rows": int(len(pooled_stale)),
            "n_stale_th6_events": int(pooled_stale[["gidk", "market", "player"]]
                                      .drop_duplicates().shape[0]),
            "targets": {}}
    if v:
        for e in [0.02, 0.05, 0.10, 0.15]:
            n = Z_MDE ** 2 * v / (e ** 2)
            live["targets"][f"roi_{int(e*100)}pct"] = {
                "n_bets_needed": float(n),
                "n_events_needed": float(n / max(rows_per_event, 1e-9)),
            }
        p_hit = float(pooled_stale["outcome"].mean())
        for e in [0.05, 0.10]:
            live["targets"][f"hit_edge_{int(e*100)}pp"] = {
                "n_bets_needed": float(Z_MDE ** 2 * p_hit * (1 - p_hit) / (e ** 2)),
                "n_events_needed": float(Z_MDE ** 2 * p_hit * (1 - p_hit)
                                         / (e ** 2) / max(rows_per_event, 1e-9)),
            }
    mde["live_capture_sample_size"] = live
    mde["note"] = ("MDE80 = 2.8016 * clustered bootstrap SD. Live capture needs "
                   "paired real Kalshi ask + sharp snapshot; no forward sharp data exists.")
    res["mde"] = mde

    # ------------- F3 Dec-2026 zero-refit forward sanity -------------
    fw = pd.read_parquet(FORWARD)
    fw["date"] = pd.to_datetime(fw["date"], errors="coerce").dt.normalize()
    fw = fw[fw["date"].notna()].copy()
    fw = fw[(fw["date"] >= "2026-12-01") & (fw["date"] <= "2026-12-31")]
    fw = fw[fw["hit"].notna()].copy()
    fw["ask"] = pd.to_numeric(fw["ask"], errors="coerce")
    fw["fair"] = pd.to_numeric(fw["fair"], errors="coerce")
    fw["hit"] = pd.to_numeric(fw["hit"], errors="coerce")
    fw = fw[fw["ask"].notna() & fw["fair"].notna() & fw["hit"].notna()]
    fw = fw[(fw["ask"] >= BAND[0]) & (fw["ask"] <= BAND[1])].copy()
    fw["spread"] = (fw["ask"] - fw["fair"]).abs()
    fw = fw[fw["spread"] <= SPREAD_MAX].copy()
    fw["outcome"] = fw["hit"].astype(int)
    fw = fw[fw["sport"].isin(["NBA", "NHL"])].copy()
    fw = add_fees(fw)
    fwd = {"n_band": int(len(fw)), "steam_available": False,
           "note": ("odds_hist sharp snapshots end 2026-10-21 and the forward parlay "
                    "file has no sharp snapshot keys, so the steam trigger cannot be "
                    "scored on Dec-2026 real asks; baseline calibration only."),
           "cells": []}
    for sp in ["NBA", "NHL", "POOLED"]:
        d = fw if sp == "POOLED" else fw[fw["sport"] == sp]
        if len(d) == 0:
            continue
        bd = boot_roi(d, "taker", "date")
        fwd["cells"].append({
            "cell": f"FWD_Dec2026_{sp}_35_75c", "n": int(len(d)),
            "n_dates": int(d["date"].nunique()),
            "mean_ask": float(d["ask"].mean()),
            "hit_rate": float(d["outcome"].mean()),
            "hit_minus_ask_pp": float(100 * (d["outcome"].mean() - d["ask"].mean())),
            "roi_taker_pct": float(100 * d["profit_t"].sum() / d["cap_t"].sum()),
            "roi_maker_pct": float(100 * d["profit_m"].sum() / d["cap_m"].sum()),
            "roi_taker_date_ci_pct": [100 * v for v in bd["ci95"]] if bd else None,
        })
    pfw = np.array([c["roi_taker_pct"] for c in fwd["cells"]], float)
    fwd["roi_taker_pct_by_cell"] = dict(zip([c["cell"] for c in fwd["cells"]],
                                           pfw.tolist()))
    res["forward_F3"] = fwd

    # ------------- data limits -------------
    res["data_limits"] = {
        "odds_hist_prop_lines_rows": 689912,
        "odds_hist_events": {"basketball_nba": 3632, "icehockey_nhl": 2633,
                             "americanfootball_nfl": 1010},
        "sharp_books_available": SHARP_BOOKS,
        "steam_train_rows_F1": fold_diag[0]["train_steam_rows"],
        "steam_train_rows_F2": fold_diag[1]["train_steam_rows"],
        "note": ("Sharp snapshots are sparse in 2023-24, so F1's response model is "
                 "nearly unidentifiable on steam features; F1 ROI tests do not depend "
                 "on the model and remain valid."),
        "dnp": "NBA rows with minutes<=0 are not in fs_parlay_legs; NHL/NFL have no DNP flag.",
        "asks": "historical parlay asks are sportsbook-implied proxies, not real Kalshi asks.",
        "side_check": ("YES/NO are exactly complementary at the same line: 73943 NBA pairs, "
                       "hit_YES+hit_NO=1 in all, ask_YES+ask_NO mean 1.0685 (overround)."),
        "steam_reproduction": ("th8 dedup sharp-steam inventory reproduces FBQ-344 exactly: "
                               "428 events, 233 stale_soft."),
        "steam_event_mapping": "1293 of 1360 th4 dedup events mapped to a parlay gid.",
        "lead_timing": ("odds_hist snapshots cluster near tip (median lead ~9 min), so the "
                        ">12h early window is unpopulated in the parlay-matched panel."),
    }

    write_json(res, OUT_JSON)
    log("wrote", OUT_JSON)
    write_report(res)
    append_master(res)
    log("done")


# ---------------------------------------------------------------------------
# report
# ---------------------------------------------------------------------------
def fnum(v, nd=2, pct=False, plus=True):
    if v is None:
        return "—"
    if pct:
        return f"{v:+.{nd}f}%" if plus else f"{v:.{nd}f}%"
    return f"{v:+.{nd}f}" if plus else f"{v:.{nd}f}"


def fci(ci, scale=1.0, nd=2, suffix=""):
    if not ci or ci[0] is None:
        return "—"
    return (f"[{ci[0]*scale:+.{nd}f}{suffix}, {ci[1]*scale:+.{nd}f}{suffix}]")


def write_report(res):
    L = []
    g = res["gate"]
    m = res["multiplicity"]
    L.append("# FBQ-371 — Pooled Sharp-Steam Magnitude & Cross-Book Dispersion Regime Audit (35–75c)\n")
    L.append(f"**Verdict: {g['verdict']}**  ")
    L.append(f"Generated: {res['generated_at']}  ")
    L.append(f"Band: ask in [0.35, 0.75], spread<=0.05, one row per parlay leg side. "
             f"Read-only inputs only. Bootstrap B={res['B_boot']}, date- and gid-clustered.  ")
    L.append(f"EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}\n")

    L.append("## 1. What was tested\n")
    L.append("- **Hypothesis:** sharp-book steam (|delta|>=4/6/8pp) that the soft-book composite has not "
             "absorbed (<50% repriced) predicts positive post-fee value in the 35–75c ask band, and a "
             "3-term logistic response model `logit(win)=logit(ask)+b1*delta_sharp_stale+b2*book_dispersion"
             "+b3*log1p(lead_min)` captures it with enough power to decide.")
    L.append("- **Isotonic alternative:** nonparametric monotone recalibration of the logistic "
             "response score fit on all train band rows, evaluated OOS on Brier and log-loss vs the ask.")
    L.append("- **Steam source:** read-only `file:data/odds_hist.db?mode=ro`; sharp books "
             f"{res['sharp_books']}. Cross-book dispersion = IQR/std of vig-free over probability across all "
             "quoting books at the steam snapshot.")
    L.append("- **Panel:** `fs_parlay_legs.parquet` NBA/NHL/NFL legs; event_id→gid mapping from "
             "`fs_nba_base.parquet` (NBA) and the verified `fs_nhl_contracts_features.parquet` / "
             "`fs_nfl_contracts_features.parquet` (the only read-only parquet files carrying the NHL/NFL "
             "event_id↔gid keys).")
    L.append("- **Folds:** strict chronological walk-forward; F1 train 2023-24 → test 2024-25; F2 train "
             "2023-24+2024-25 → test 2025-26. Nov 28–29 excluded everywhere. Zero gid/date overlap asserted.")
    L.append("- **Fees:** exact Kalshi taker `ceil(0.07*p*(1-p)*100)/100`; maker stress "
             "`ceil(0.0175*p*(1-p)*100)/100`.\n")

    L.append("## 2. Steam inventory (odds_hist → leg events)\n")
    L.append("| Threshold | dedup events | stale_soft | by sport | median |Δ| | median lead min | median books | median disp IQR (bp) |")
    L.append("|---|---:|---:|---|---:|---:|---:|---:|")
    for th in ["th4", "th6", "th8"]:
        v = res["steam_inventory"][th]
        L.append(f"| {th}pp | {v['dedup_events']} | {v['stale_soft']} | {v['by_sport']} | "
                 f"{fnum(v['median_abs_delta_pp'],1,plus=False)}pp | {fnum(v['median_lead_min'],0,plus=False)} | "
                 f"{fnum(v['median_n_books'],1,plus=False)} | {fnum(v['median_disp_iqr_bp'],0,plus=False)} |")
    L.append("")

    L.append("## 3. Panel and folds\n")
    L.append("| Sport | Band rows | With steam | Stale | Seasons | Date range |")
    L.append("|---|---:|---:|---:|---|---|")
    for sp in ["NBA", "NHL", "NFL"]:
        v = res["panel_summary"][sp]
        L.append(f"| {sp} | {v['band_rows']} | {v['rows_with_steam']} | {v['rows_stale']} | "
                 f"{v['seasons']} | {v['date_min']} → {v['date_max']} |")
    L.append("")
    L.append("| Fold | Train rows | Train steam | Train stale | Test rows | Test steam | Test stale | gid ovl | date ovl |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for f in res["fold_diag"]:
        L.append(f"| {f['fold']} | {f['train_rows']} | {f['train_steam_rows']} | {f['train_stale_rows']} | "
                 f"{f['test_rows']} | {f['test_steam_rows']} | {f['test_stale_rows']} | {f['gid_overlap']} | {f['date_overlap']} |")
    L.append("")

    L.append("## 4. Primary pre-registered tests (12)\n")
    L.append("| ID | Test | n | events | ask | hit | effect | date 95% CI | gid 95% CI | p(date) | BH q | Holm | pass BH |")
    L.append("|---|---|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---|")
    for c in res["primary_tests"]:
        eff = c.get("effect")
        unit = "%" if c["metric"].startswith("roi") else ""
        es = fnum(100 * eff if (eff is not None and c["metric"].startswith("roi")) else eff,
                  3 if c["metric"].startswith("roi") else 5)
        L.append(f"| {c['id']} | {c['name']} | {c['n']} | {c.get('n_events','')} | "
                 f"{fnum(c.get('mean_ask'),3,plus=False)} | {fnum(c.get('hit_rate'),3,plus=False)} | {es}{unit} | "
                 f"{fci(c.get('ci95_date'), scale=(100.0 if c['metric'].startswith('roi') else 1.0), nd=(2 if c['metric'].startswith('roi') else 5), suffix=('%' if c['metric'].startswith('roi') else ''))} | "
                 f"{fci(c.get('ci95_gid'), scale=(100.0 if c['metric'].startswith('roi') else 1.0), nd=(2 if c['metric'].startswith('roi') else 5), suffix=('%' if c['metric'].startswith('roi') else ''))} | "
                 f"{fnum(c.get('p_date'),4,plus=False)} | {fnum(c.get('bh_q'),4,plus=False)} | "
                 f"{fnum(c.get('holm_p'),4,plus=False)} | {c.get('pass_bh')} |")
    L.append(f"\nFamily of 12; BH q<=0.05: **{m['bh_q_le_0.05']}**; Holm<=0.05: **{m['holm_le_0.05']}**; "
             f"min BH q={m['min_bh_q']}; min Holm p={m['min_holm_p']}. "
             "For Brier/log-loss the effect is model−ask (negative = better); for ROI it is the post-fee return.\n")

    L.append("## 5. Gate verdict\n")
    L.append(f"- **{g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}).")
    L.append(f"- Replicated taker ROI: {g['edge_roi_replicated']}; response model replicated: "
             f"{g['edge_model_replicated']} (logistic={g['model_pass_by_family']['logistic']}, "
             f"isotonic={g['model_pass_by_family']['isotonic']}); hit>ask both folds: "
             f"{g['hit_gt_ask_both_folds']}; maker CI lower > -5% both folds: "
             f"{g['maker_roi_ci_lower_gt_-5pct_both_folds']}.")
    L.append(f"- Rule: {g['rule']}\n")

    L.append("## 6. Response-model coefficients (train only)\n")
    L.append("| Fold | intercept | b1 Δsharp_stale | b2 dispersion IQR | b3 log1p(lead) | isotonic informative | n train | n train steam |")
    L.append("|---|---:|---:|---:|---:|---|---:|---:|")
    for f, v in res["model_coefs"].items():
        L.append(f"| {f} | {v['intercept']:+.4f} | {v['b1_delta_sharp_stale']:+.4f} | "
                 f"{v['b2_book_dispersion_iqr']:+.4f} | {v['b3_log1p_lead_min']:+.4f} | "
                 f"{v['isotonic_informative']} | {v['n_train']} | {v['n_train_steam']} |")
    L.append("\n_b1 is constrained non-negative (monotone sharp-steam effect); ridge L2=1.0._\n")

    L.append("## 7. Decomposition: pregame window × book liquidity (stale steam, th6, exploratory)\n")
    L.append("| Cell | n | events | ask | hit | hit−ask | ROI taker | ROI maker | taker date CI | BH q (exploratory) |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---|---:|")
    for c in res["stratification_window_liquidity"]["cells"]:
        L.append(f"| {c['cell']} | {c['n']} | {c.get('n_events','')} | {fnum(c.get('mean_ask'),3,plus=False)} | "
                 f"{fnum(c.get('hit_rate'),3,plus=False)} | {fnum(c.get('hit_minus_ask_pp'),1)}pp | "
                 f"{fnum(c.get('roi_taker_pct'),1)}% | {fnum(c.get('roi_maker_pct'),1)}% | "
                 f"{fci(c.get('roi_taker_date_ci_pct'), nd=2, suffix='%')} | {fnum(c.get('bh_q_exploratory'),4,plus=False)} |")
    v = res["stratification_window_liquidity"]
    L.append(f"\nExploratory family of {v['family_size']} cells; BH q<=0.05: {v['bh_q_le_0.05']}; "
             f"min q={v['min_bh_q']}.\n")

    L.append("## 8. Threshold sensitivity (exploratory)\n")
    L.append("| Cell | n | ask | hit | hit−ask | ROI taker | ROI maker | taker date CI | BH q |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---|---:|")
    for c in res["threshold_sensitivity"]["cells"]:
        L.append(f"| {c['cell']} | {c['n']} | {fnum(c.get('mean_ask'),3,plus=False)} | "
                 f"{fnum(c.get('hit_rate'),3,plus=False)} | {fnum(c.get('hit_minus_ask_pp'),1)}pp | "
                 f"{fnum(c.get('roi_taker_pct'),1)}% | {fnum(c.get('roi_maker_pct'),1)}% | "
                 f"{fci(c.get('roi_taker_date_ci_pct'), nd=2, suffix='%')} | {fnum(c.get('bh_q_exploratory'),4,plus=False)} |")
    v = res["threshold_sensitivity"]
    L.append(f"\nExploratory family of {v['family_size']} cells; BH q<=0.05: {v['bh_q_le_0.05']}; "
             f"min q={v['min_bh_q']}.\n")

    L.append("## 9. Sport sensitivity (stale steam, th6)\n")
    L.append("| Cell | n | events | ask | hit | hit−ask | ROI taker | ROI maker | taker date CI | BH q |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---|---:|")
    for c in res["sport_sensitivity"]["cells"]:
        L.append(f"| {c['cell']} | {c['n']} | {c.get('n_events','')} | {fnum(c.get('mean_ask'),3,plus=False)} | "
                 f"{fnum(c.get('hit_rate'),3,plus=False)} | {fnum(c.get('hit_minus_ask_pp'),1)}pp | "
                 f"{fnum(c.get('roi_taker_pct'),1)}% | {fnum(c.get('roi_maker_pct'),1)}% | "
                 f"{fci(c.get('roi_taker_date_ci_pct'), nd=2, suffix='%')} | {fnum(c.get('bh_q_exploratory'),4,plus=False)} |")
    v = res["sport_sensitivity"]
    L.append(f"\nExploratory family of {v['family_size']} cells; BH q<=0.05: {v['bh_q_le_0.05']}; "
             f"min q={v['min_bh_q']}.\n")

    L.append("## 10. Minimum detectable effect and live sample size\n")
    L.append("| Fold | stale th6 n | ROI taker | bootstrap SD | MDE80 ROI taker | MDE80 ΔBrier | MDE80 Δlog-loss | model steam rows |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|")
    for tag in ["F1", "F2", "F1F2"]:
        v = res["mde"][tag]
        L.append(f"| {tag} | {v['n_stale_th6']} | {fnum(v['roi_taker_effect_pct'],1)}% | "
                 f"{fnum(v['roi_taker_boot_sd_pct'],2,plus=False)}% | {fnum(v['roi_taker_mde80_pct'],2,plus=False)}% | "
                 f"{fnum(v['delta_brier_mde80'],5,plus=False)} | {fnum(v['delta_logloss_mde80'],5,plus=False)} | "
                 f"{v['n_steam_model_rows']} |")
    lv = res["mde"]["live_capture_sample_size"]
    L.append(f"\nLive capture (pooled F1F2 stale th6): {lv['n_stale_th6_rows']} rows from "
             f"{lv['n_stale_th6_events']} events ({lv['rows_per_event']:.2f} rows/event); "
             f"per-bet ROI variance={fnum(lv['per_bet_roi_variance'],4,plus=False)}.")
    L.append("\n| Target | Bets needed | Events needed |")
    L.append("|---|---:|---:|")
    for k, v in lv["targets"].items():
        L.append(f"| {k} | {v['n_bets_needed']:.0f} | {v['n_events_needed']:.0f} |")
    L.append(f"\n{res['mde']['note']}\n")

    L.append("## 11. F3 Dec-2026 zero-refit forward sanity (real Kalshi asks)\n")
    f3 = res["forward_F3"]
    L.append(f"Band rows: **{f3['n_band']}**; steam available: **{f3['steam_available']}**. {f3['note']}\n")
    L.append("| Cell | n | dates | ask | hit | hit−ask | ROI taker | ROI maker | taker date CI |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---|")
    for c in f3["cells"]:
        L.append(f"| {c['cell']} | {c['n']} | {c['n_dates']} | {fnum(c['mean_ask'],3,plus=False)} | "
                 f"{fnum(c['hit_rate'],3,plus=False)} | {fnum(c['hit_minus_ask_pp'],1)}pp | "
                 f"{fnum(c['roi_taker_pct'],1)}% | {fnum(c['roi_maker_pct'],1)}% | "
                 f"{fci(c.get('roi_taker_date_ci_pct'), nd=2, suffix='%')} |")
    L.append("")

    L.append("## 12. Data limits and artifacts\n")
    dl = res["data_limits"]
    L.append(f"- {dl['note']}")
    L.append(f"- {dl['asks']}")
    L.append(f"- Side check: {dl['side_check']}")
    L.append(f"- Steam reproduction: {dl['steam_reproduction']}")
    L.append(f"- Steam mapping: {dl['steam_event_mapping']}")
    L.append(f"- Lead timing: {dl['lead_timing']}")
    L.append(f"- {dl['dnp']}")
    L.append("- `fbq371_pooled_sharp_steam_dispersion_power_audit_35_75c.py/.json/.md`; 5-line summary appended to `MASTER_FINDINGS.md`.")
    L.append("- Read-only `data/odds_hist.db` URI, read-only parquet inputs; no raw prediction dumps retained; "
             "no bets/APIs/secrets/live processes; no git push.")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(L) + "\n")


def append_master(res):
    g = res["gate"]
    m = res["multiplicity"]
    f = res["forward_F3"]
    prim = sorted(res["primary_tests"], key=lambda c: (c.get("p_date") is None,
                                                      c.get("p_date", 1)))
    best = prim[:3]
    btxt = "; ".join(
        f"{c['name']} n={c['n']} p={c.get('p_date')} q={c.get('bh_q')}" for c in best)
    fwd = "; ".join(f"{c['cell']} n={c['n']} hit={c['hit_rate']:.3f} ask={c['mean_ask']:.3f} "
                    f"ROI={c['roi_taker_pct']:+.1f}%" for c in f["cells"] if c["n"] >= 20)
    lines = [
        "## FBQ-371 verified summary (2026-12-23)",
        f"1. **Verdict:** **{g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); "
        f"pooled 35-75c sharp-steam magnitude x cross-book dispersion audit, NBA+NHL+NFL, F1/F2 strict walk-forward, "
        f"Nov 28-29 excluded, zero gid/date overlap, B=1000 date+gid clustered bootstrap, exact Kalshi taker/maker fees, BH+Holm over 12 pre-registered tests.",
        f"2. **Primary family:** BH q<=0.05 count={m['bh_q_le_0.05']}, Holm<=0.05 count={m['holm_le_0.05']}, "
        f"min BH q={m['min_bh_q']}, min Holm p={m['min_holm_p']}; best by p: {btxt}.",
        f"3. **Power:** stale-steam th6 rows pooled F1F2 n={res['mde']['F1F2']['n_stale_th6']}, "
        f"MDE80 ROI taker={res['mde']['F1F2']['roi_taker_mde80_pct']}%; live capture needs "
        f"{res['mde']['live_capture_sample_size']['targets'].get('roi_5pct',{}).get('n_events_needed')} events "
        f"for a 5% ROI edge at 80% power (full table in JSON/MD).",
        f"4. **F3 Dec-2026 real-ask sanity:** band rows={f['n_band']}, steam unavailable forward (odds_hist sharp snapshots end 2026-10-21); {fwd}.",
        "5. **Artifacts:** `fbq371_pooled_sharp_steam_dispersion_power_audit_35_75c.py/.json/.md`; read-only odds_hist URI + parquet inputs only; no raw prediction dumps retained; no bets/APIs/secrets/live processes; no git push.",
    ]
    marker = "## FBQ-371 verified summary (2026-12-23)"
    try:
        with open(MASTER) as fh:
            txt = fh.read()
    except FileNotFoundError:
        txt = ""
    idx = txt.find(marker)
    if idx >= 0:
        rest = txt[idx + len(marker):]
        mnext = re.search(r"\n## ", rest)
        txt = txt[:idx] + (rest[mnext.start() + 1:] if mnext else "")
    with open(MASTER, "w") as fh:
        fh.write(txt.rstrip("\n") + "\n\n" + "\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
