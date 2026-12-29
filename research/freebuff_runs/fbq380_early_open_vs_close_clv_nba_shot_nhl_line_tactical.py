import importlib.util
import json
import math
import os
import sqlite3
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import expit, logit

HERE = Path("/workspace/master-betting/research/freebuff_runs")
REPO = HERE.parent.parent
ODDS_DB = REPO / "data/odds_hist.db"
MASTER = HERE / "MASTER_FINDINGS.md"
STEM = "fbq380_early_open_vs_close_clv_nba_shot_nhl_line_tactical"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
STUDY = "FBQ-380"
SEED = 3802026
B_BOOT = 1000
BAD_MMDD = ("11-28", "11-29")
BAD_DATE_PREFIXES = ("2026-11-28", "2026-11-29")
EARLY_H = 6.0
MID_LO = 2.0
MID_HI = 6.0
CLOSE_H = 1.0
TAKER_RATE = 0.07
SPREAD_MAX = 0.05
ROI_LENIENT_THRESHOLD = 0.02
NBA_VARIANTS = ("NBA_FM",)
NHL_VARIANTS = ("nhl_line_pp",)
NHL_EXT_VARIANTS = ("nhl_line_home", "nhl_line_pp", "nhl_full")


def load_parent_module(name):
    path = HERE / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if math.isfinite(v) else None
    if isinstance(o, np.ndarray):
        return sanitize(o.tolist())
    return o


def american_to_prob(x):
    x = np.asarray(x, float)
    return np.where(x > 0, 100.0 / (x + 100.0), np.where(x < 0, -x / (-x + 100.0), np.nan))


def sigmoid(z):
    return expit(np.clip(np.asarray(z, float), -30, 30))


def logit_clip(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    return logit(p)


def boot_two_sided_p(draws):
    draws = np.asarray(draws, float)
    draws = draws[np.isfinite(draws)]
    if len(draws) == 0:
        return None
    n = len(draws)
    k_ge = int(np.sum(draws >= 0.0))
    k_le = int(np.sum(draws <= 0.0))
    p_ge = (k_ge + 1.0) / (n + 1.0)
    p_le = (k_le + 1.0) / (n + 1.0)
    return float(min(1.0, 2.0 * min(p_ge, p_le)))


def boot_cluster_mean(x, clusters, B=B_BOOT, seed=0):
    x = np.asarray(x, float)
    ok = np.isfinite(x)
    cl = np.asarray(clusters, str)[ok]
    x = x[ok]
    if len(x) == 0:
        return {"n": 0, "estimate": None, "ci": [None, None], "p": None}
    codes, uniq = pd.factorize(cl, sort=False)
    C = len(uniq)
    if C < 2:
        return {"n": int(len(x)), "n_clusters": int(C), "estimate": float(x.mean()),
                "ci": [None, None], "p": None}
    sums = np.bincount(codes, weights=x, minlength=C)
    cnt = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    W = rng.multinomial(C, np.ones(C) / C, size=B).astype(float)
    den = W @ cnt
    draws = (W @ sums) / den
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return {"n": int(len(x)), "n_clusters": int(C), "estimate": float(x.mean()),
            "ci": [float(lo), float(hi)], "p": boot_two_sided_p(draws)}


def boot_cluster_corr(x, y, clusters, B=B_BOOT, seed=0):
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    ok = np.isfinite(x) & np.isfinite(y)
    cl = np.asarray(clusters, str)[ok]
    x = x[ok]
    y = y[ok]
    if len(x) < 3:
        return {"n": int(len(x)), "estimate": None, "ci": [None, None], "p": None}
    codes, uniq = pd.factorize(cl, sort=False)
    C = len(uniq)
    if C < 2 or x.std() <= 1e-12 or y.std() <= 1e-12:
        return {"n": int(len(x)), "n_clusters": int(C), "estimate": None,
                "ci": [None, None], "p": None}
    cnt = np.bincount(codes, minlength=C).astype(float)
    sx = np.bincount(codes, weights=x, minlength=C)
    sy = np.bincount(codes, weights=y, minlength=C)
    sxx = np.bincount(codes, weights=x * x, minlength=C)
    syy = np.bincount(codes, weights=y * y, minlength=C)
    sxy = np.bincount(codes, weights=x * y, minlength=C)
    rng = np.random.default_rng(seed)
    W = rng.multinomial(C, np.ones(C) / C, size=B).astype(float)
    den = W @ cnt
    mx = (W @ sx) / den
    my = (W @ sy) / den
    vx = (W @ sxx) / den - mx * mx
    vy = (W @ syy) / den - my * my
    cov = (W @ sxy) / den - mx * my
    with np.errstate(divide="ignore", invalid="ignore"):
        draws = np.where((vx > 1e-18) & (vy > 1e-18), cov / np.sqrt(vx * vy), np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) == 0:
        return {"n": int(len(x)), "n_clusters": int(C), "estimate": None,
                "ci": [None, None], "p": None}
    point = float(np.corrcoef(x, y)[0, 1])
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return {"n": int(len(x)), "n_clusters": int(C), "estimate": point,
            "ci": [float(lo), float(hi)], "p": boot_two_sided_p(draws)}


def boot_cluster_ratio(profit, capital, clusters, B=B_BOOT, seed=0):
    profit = np.asarray(profit, float)
    capital = np.asarray(capital, float)
    ok = np.isfinite(profit) & np.isfinite(capital) & (capital > 0)
    cl = np.asarray(clusters, str)[ok]
    profit = profit[ok]
    capital = capital[ok]
    if len(profit) == 0 or capital.sum() <= 0:
        return {"n": 0, "estimate": None, "ci": [None, None], "p": None}
    codes, uniq = pd.factorize(cl, sort=False)
    C = len(uniq)
    if C < 2:
        return {"n": int(len(profit)), "n_clusters": int(C),
                "estimate": float(profit.sum() / capital.sum()), "ci": [None, None], "p": None}
    P = np.bincount(codes, weights=profit, minlength=C)
    Cap = np.bincount(codes, weights=capital, minlength=C)
    rng = np.random.default_rng(seed)
    W = rng.multinomial(C, np.ones(C) / C, size=B).astype(float)
    den = W @ Cap
    with np.errstate(divide="ignore", invalid="ignore"):
        draws = np.where(den > 0, (W @ P) / np.where(den > 0, den, 1.0), np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) == 0:
        return {"n": int(len(profit)), "n_clusters": int(C),
                "estimate": float(profit.sum() / capital.sum()), "ci": [None, None], "p": None}
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return {"n": int(len(profit)), "n_clusters": int(C),
            "estimate": float(profit.sum() / capital.sum()),
            "ci": [float(lo), float(hi)], "p": boot_two_sided_p(draws)}


def cluster_pair_metric(values, gid, date, B=B_BOOT, seed=0):
    g = boot_cluster_mean(values, gid, B=B, seed=seed + 11)
    d = boot_cluster_mean(values, date, B=B, seed=seed + 23)
    return {"estimate": g["estimate"], "n": g["n"],
            "gid": {"ci": g["ci"], "p": g["p"], "n_clusters": g["n_clusters"]},
            "date": {"ci": d["ci"], "p": d["p"], "n_clusters": d["n_clusters"]},
            "p_cons": max([p for p in (g["p"], d["p"]) if p is not None]) if (g["p"] is not None or d["p"] is not None) else None}


def cluster_pair_corr(x, y, gid, date, B=B_BOOT, seed=0):
    g = boot_cluster_corr(x, y, gid, B=B, seed=seed + 31)
    d = boot_cluster_corr(x, y, date, B=B, seed=seed + 37)
    return {"estimate": g["estimate"], "n": g["n"],
            "gid": {"ci": g["ci"], "p": g["p"], "n_clusters": g["n_clusters"]},
            "date": {"ci": d["ci"], "p": d["p"], "n_clusters": d["n_clusters"]},
            "p_cons": max([p for p in (g["p"], d["p"]) if p is not None]) if (g["p"] is not None or d["p"] is not None) else None}


def cluster_pair_ratio(profit, capital, gid, date, B=B_BOOT, seed=0):
    g = boot_cluster_ratio(profit, capital, gid, B=B, seed=seed + 41)
    d = boot_cluster_ratio(profit, capital, date, B=B, seed=seed + 47)
    return {"estimate": g["estimate"], "n": g["n"],
            "gid": {"ci": g["ci"], "p": g["p"], "n_clusters": g["n_clusters"]},
            "date": {"ci": d["ci"], "p": d["p"], "n_clusters": d["n_clusters"]},
            "p_cons": max([p for p in (g["p"], d["p"]) if p is not None]) if (g["p"] is not None or d["p"] is not None) else None}


def brier(y, p):
    return (np.asarray(y, float) - np.asarray(p, float)) ** 2


def logloss(y, p):
    p = np.clip(np.asarray(p, float), 1e-9, 1.0 - 1e-9)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def fee_exact(price):
    price = np.asarray(price, float)
    return np.ceil(TAKER_RATE * price * (1.0 - price) * 100.0 - 1e-9) / 100.0


def load_odds():
    uri = f"file:{ODDS_DB}?mode=ro"
    con = sqlite3.connect(uri, uri=True)
    try:
        q = pd.read_sql_query(
            "select sport,event_id,commence_time,home,away,book,market,player,"
            "snapshot_ts,line,over_price,under_price from prop_lines "
            "where sport in ('basketball_nba','icehockey_nhl')", con)
    finally:
        con.close()
    q["commence_time"] = pd.to_datetime(q["commence_time"], utc=True)
    q["snapshot_ts"] = pd.to_datetime(q["snapshot_ts"], utc=True)
    q["lead_h"] = (q["commence_time"] - q["snapshot_ts"]).dt.total_seconds() / 3600.0
    q["p_over"] = american_to_prob(q["over_price"])
    q["p_under"] = american_to_prob(q["under_price"])
    q["line"] = pd.to_numeric(q["line"], errors="coerce")
    raw_n = len(q)
    q = q[np.isfinite(q["p_over"]) & np.isfinite(q["p_under"]) &
          (q["p_over"] > 0) & (q["p_over"] < 1) & (q["p_under"] > 0) & (q["p_under"] < 1) &
          q["line"].notna() & np.isfinite(q["lead_h"]) & (q["lead_h"] >= 0.0)].copy()
    q["p_novig"] = q["p_over"] / (q["p_over"] + q["p_under"])
    et = q["commence_time"].dt.tz_convert("America/New_York")
    q["date"] = et.dt.tz_localize(None).dt.strftime("%Y-%m-%d")
    q["season"] = np.where(
        et.dt.month >= 7,
        et.dt.year.astype(str) + "-" + ((et.dt.year + 1) % 100).astype(str).str.zfill(2),
        (et.dt.year - 1).astype(str) + "-" + (et.dt.year % 100).astype(str).str.zfill(2))
    bad = q["date"].str.slice(5, 10).isin(BAD_MMDD)
    excluded_bad = int(bad.sum())
    q = q[~bad].copy()
    return q, {"raw_selected_rows": int(raw_n), "valid_lead_price_line_rows": int(len(q) + excluded_bad),
               "excluded_bad_mmdd_rows": excluded_bad, "used_rows": int(len(q))}


def build_early_panel(q):
    early = q[q["lead_h"] > EARLY_H].copy()
    eb = (early.sort_values("lead_h", ascending=False)
          .drop_duplicates(["event_id", "book", "market", "player", "line"], keep="first"))
    lines = (eb.groupby(["event_id", "market", "player", "line"], as_index=False)
             .agg(nbooks=("book", "nunique"), mean_lead_open=("lead_h", "mean")))
    lines = lines.sort_values(["event_id", "market", "player", "nbooks", "mean_lead_open", "line"],
                              ascending=[True, True, True, False, False, True])
    main = lines.drop_duplicates(["event_id", "market", "player"], keep="first")
    meta = (eb[["event_id", "market", "player", "line", "sport", "season", "date", "lead_h"]]
            .drop_duplicates(["event_id", "market", "player", "line"]))
    main = main.merge(meta, on=["event_id", "market", "player", "line"], how="left")
    main = main[main["nbooks"] >= 2].copy()
    ebm = eb.merge(main[["event_id", "market", "player", "line"]],
                   on=["event_id", "market", "player", "line"], how="inner")
    opp = (ebm.groupby(["event_id", "market", "player", "line"], as_index=False)
           .agg(p_open=("p_novig", "mean"), nbooks_open=("book", "nunique"),
                ask_over_open=("p_over", "mean"), ask_under_open=("p_under", "mean"),
                lead_open=("lead_h", "mean")))
    main = main.merge(opp, on=["event_id", "market", "player", "line"], how="left")
    close = q[q["lead_h"] < CLOSE_H].copy()
    cb = (close.sort_values("lead_h", ascending=True)
          .drop_duplicates(["event_id", "book", "market", "player", "line"], keep="first"))
    cl = (cb.groupby(["event_id", "market", "player", "line"], as_index=False)
          .agg(p_close=("p_novig", "mean"), nbooks_close=("book", "nunique"),
               lead_close=("lead_h", "mean")))
    main = main.merge(cl, on=["event_id", "market", "player", "line"], how="left")
    mid = q[(q["lead_h"] >= MID_LO) & (q["lead_h"] <= MID_HI)].copy()
    mb = (mid.sort_values("lead_h", ascending=True)
          .drop_duplicates(["event_id", "book", "market", "player", "line"], keep="first"))
    mcl = (mb.groupby(["event_id", "market", "player", "line"], as_index=False)
           .agg(p_mid=("p_novig", "mean"), nbooks_mid=("book", "nunique"),
                lead_mid=("lead_h", "mean")))
    main = main.merge(mcl, on=["event_id", "market", "player", "line"], how="left")
    if len(main):
        main = main[~main["date"].astype(str).str.slice(5, 10).isin(BAD_MMDD)].copy()
    return main, {"early_snapshot_book_rows": int(len(eb)),
                  "mid_snapshot_book_rows": int(len(mb)),
                  "main_line_rows_nbooks_ge2": int(len(main)),
                  "main_line_rows_with_close": int(main["p_close"].notna().sum()),
                  "main_line_rows_with_mid": int(main["p_mid"].notna().sum())}


def coverage_summary(q, main, odds_audit):
    by_sport_market = (q.groupby(["sport", "market"]).size().sort_index()
                       .to_dict())
    by_sport_market = {f"{k[0]}|{k[1]}": int(v) for k, v in by_sport_market.items()}
    early = q[q["lead_h"] > EARLY_H]
    close = q[q["lead_h"] < CLOSE_H]
    mid = q[(q["lead_h"] >= MID_LO) & (q["lead_h"] <= MID_HI)]
    def counts(df):
        return {f"{k[0]}|{k[1]}": int(v) for k, v in df.groupby(["sport", "season"]).size().sort_index().items()}
    main_cov = {}
    for (sp, seas), g in main.groupby(["sport", "season"]):
        main_cov[f"{sp}|{seas}"] = {
            "rows": int(len(g)), "games": int(g["event_id"].nunique()),
            "dates": int(g["date"].nunique()),
            "with_close": int(g["p_close"].notna().sum()),
            "with_mid": int(g["p_mid"].notna().sum()),
            "nbooks_open_min": int(g["nbooks_open"].min()),
            "nbooks_open_max": int(g["nbooks_open"].max()),
            "nbooks_open_le3": int((g["nbooks_open"] <= 3).sum()),
            "nbooks_open_ge4": int((g["nbooks_open"] >= 4).sum()),
            "market_counts": {str(k): int(v) for k, v in g["market"].value_counts().sort_index().items()},
            "lead_open_min": float(g["lead_open"].min()), "lead_open_max": float(g["lead_open"].max()),
            "lead_close_min": float(g["lead_close"].min()) if g["lead_close"].notna().any() else None,
            "lead_close_max": float(g["lead_close"].max()) if g["lead_close"].notna().any() else None,
        }
    return {
        "odds_audit": odds_audit,
        "valid_odds_rows": int(len(q)),
        "valid_by_sport_market": by_sport_market,
        "early_gt6h_rows": int(len(early)),
        "mid_2to6h_rows": int(len(mid)),
        "close_lt1h_rows": int(len(close)),
        "early_by_sport_season": counts(early),
        "mid_by_sport_season": counts(mid),
        "close_by_sport_season": counts(close),
        "main_line_panel_by_sport_season": main_cov,
    }


def load_nba_open(main, m365):
    b = pd.read_parquet(HERE / "sharp_legs.parquet",
                        columns=["event_id", "market", "player", "gid", "pid", "date",
                                 "season", "actual", "stat", "team", "opp"])
    b = b.drop_duplicates(["event_id", "market", "player"])
    b = b.rename(columns={"date": "date_match", "season": "season_match"})
    nba = main[main["sport"] == "basketball_nba"].merge(
        b, on=["event_id", "market", "player"], how="inner")
    nba["date"] = nba["date_match"].astype(str).str[:10]
    nba["season"] = nba["season_match"].astype(str)
    nba["y_over"] = np.where(nba["actual"] > nba["line"], 1.0,
                             np.where(nba["actual"] < nba["line"], 0.0, np.nan))
    nba["p_market"] = nba["p_open"]
    nba["y"] = nba["y_over"]
    nba["pick_under"] = 0.0
    nba = nba[~nba["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    nba = m365.attach_asof(nba, PROF, "pid", "pid", "date", "date",
                           m365.P_FEATS + ["prof_n", "p_min"], "")
    nba = m365.attach_asof(nba, SCH, "opp", "team", "date", "date",
                           m365.D_FEATS + ["d_n"], "")
    for c in m365.P_FEATS + m365.D_FEATS:
        nba[c] = pd.to_numeric(nba[c], errors="coerce")
    nba["date"] = nba["date"].astype(str).str[:10]
    nba["gid"] = nba["gid"].astype(str)
    nba["pid"] = nba["pid"].astype(str)
    nba["team"] = nba["team"].astype(str)
    nba["opp"] = nba["opp"].astype(str)
    return nba.reset_index(drop=True)


def load_nhl_open(main, m366):
    cd = CONTRACTS.sort_values(["event_id", "market", "player", "line"]).drop_duplicates(
        ["event_id", "market", "player"], keep="first")
    cols = ["event_id", "market", "player", "gid", "pid", "date", "season", "actual", "stat",
            "team", "opp", "home", "line", "toi_prior", "pp_share_prior", "pp_unit_share_prior",
            "point_rate60_prior", "sog_rate60_prior", "opp_team_sog_a10", "opp_block_rate",
            "opp_ppg_against"]
    cols = [c for c in cols if c in cd.columns]
    cd = cd[cols].rename(columns={"date": "date_match", "season": "season_match",
                                  "line": "line_contract"})
    nhl = main[main["sport"] == "icehockey_nhl"].merge(
        cd, on=["event_id", "market", "player"], how="inner")
    nhl["date"] = nhl["date_match"].astype(str).str[:10]
    nhl["season"] = nhl["season_match"].astype(str)
    nhl["y_over"] = np.where(nhl["actual"] > nhl["line"], 1.0,
                             np.where(nhl["actual"] < nhl["line"], 0.0, np.nan))
    nhl["p_market"] = nhl["p_open"]
    nhl["market_p"] = nhl["p_open"]
    nhl["y"] = nhl["y_over"]
    nhl = nhl[~nhl["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    nhl["date"] = nhl["date"].astype(str).str[:10]
    nhl["gid"] = nhl["gid"].astype(str)
    nhl["pid"] = nhl["pid"].astype(str)
    nhl["team"] = nhl["team"].astype(str)
    nhl["opp"] = nhl["opp"].astype(str)
    return nhl.reset_index(drop=True)


def fs_clean(df):
    cols = ["market_p", "y", "p_market", "pick_under", "line"]
    for c in cols:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


def attach_nba_open_features(df, m365):
    out = df.copy()
    out["date"] = out["date"].astype(str).str[:10]
    out["pid"] = out["pid"].astype(str)
    out["team"] = out["team"].astype(str)
    out["opp"] = out["opp"].astype(str)
    out = m365.attach_asof(out, PROF, "pid", "pid", "date", "date",
                            m365.P_FEATS + ["prof_n", "p_min"], "")
    out = m365.attach_asof(out, SCH, "opp", "team", "date", "date",
                            m365.D_FEATS + ["d_n"], "")
    for c in m365.P_FEATS + m365.D_FEATS:
        out[c] = pd.to_numeric(out[c], errors="coerce")
    return out


def train_nba_fold(stat, fold_name, nba_open, pf, m365):
    test_season = "2024-25" if fold_name == "F1" else "2025-26"
    cl24 = pf[(pf["season"] == "2023-24") & (pf["market"] == stat)].copy()
    op_prev = nba_open[(nba_open["season"] == "2024-25") & (nba_open["stat"] == stat) &
                       nba_open["y"].notna()].copy()
    if fold_name == "F1":
        tr = cl24
        train_desc = "2023-24 closing fallback"
    else:
        tr = pd.concat([cl24, op_prev], ignore_index=True)
        train_desc = "2023-24 closing + 2024-25 opening"
    te = nba_open[(nba_open["season"] == test_season) &
                  (nba_open["stat"] == stat)].copy()
    te["date"] = te["date"].astype(str).str[:10]
    tr["date"] = tr["date"].astype(str).str[:10]
    overlap_gid = len(set(tr["gid"].astype(str)) & set(te["gid"].astype(str)))
    overlap_date = len(set(tr["date"].astype(str)) & set(te["date"].astype(str)))
    if overlap_gid > 0:
        raise RuntimeError(f"NBA gid overlap {fold_name} {stat}: {overlap_gid}")
    model = m365.fit_fm(tr, rank=2, lam=10.0, linear_only=False)
    p, shift = m365.predict_fm(model, te)
    te["p_model"] = np.clip(p, 1e-6, 1.0 - 1e-6)
    te["shift"] = shift
    meta = {"stat": stat, "fold": fold_name, "train_desc": train_desc,
            "n_train": int(len(tr)), "n_train_closing_2023_24": int(len(cl24)),
            "n_train_opening_2024_25": int(len(op_prev) if fold_name == "F2" else 0),
            "n_test": int(len(te)), "overlap_gid": overlap_gid, "overlap_date": overlap_date,
            "model_converged": bool(model["converged"]), "model_nir": int(model["nir"]),
            "model_rank": int(model["rank"]), "model_lam": 10.0,
            "feature_nonnull_test": {c: float(te[c].notna().mean()) for c in m365.P_FEATS + m365.D_FEATS}}
    return te, meta


def train_nba_f3_models(nba_open, pf, m365):
    models = {}
    meta = {}
    for stat in ("pts", "reb", "ast", "tpm"):
        cl = pf[pf["market"] == stat].copy()
        if stat in ("pts", "tpm"):
            op = nba_open[nba_open["stat"] == stat].copy()
            op = op[op["y"].notna()].copy()
            tr = pd.concat([cl, op], ignore_index=True)
            train_desc = "2023-24 closing + 2024-25/2025-26 opening"
            n_cl, n_op = int(len(cl)), int(len(op))
        else:
            tr = cl
            train_desc = "2023-24..2025-26 closing fallback (no early snapshots)"
            n_cl, n_op = int(len(cl)), 0
        tr["date"] = tr["date"].astype(str).str[:10]
        models[stat] = m365.fit_fm(tr, rank=2, lam=10.0, linear_only=False)
        meta[stat] = {"train_desc": train_desc, "n_train": int(len(tr)),
                      "n_closing": n_cl, "n_opening": n_op,
                      "converged": bool(models[stat]["converged"]),
                      "nir": int(models[stat]["nir"]), "rank": 2, "lam": 10.0}
    return models, meta


def train_nhl_fold(variant, fold_name, nhl_open, m366):
    test_season = "2024-25" if fold_name == "F1" else "2025-26"
    tr_close = CONTRACTS[(CONTRACTS["season"] == "2023-24") &
                         (CONTRACTS["stat"] == "sog")].copy()
    tr_open_prev = nhl_open[(nhl_open["season"] == "2024-25") &
                            (nhl_open["stat"] == "sog") &
                            nhl_open["y"].notna()].copy()
    if fold_name == "F1":
        tr = tr_close.copy()
        train_ds = DS[DS["season"] == "2023-24"].copy()
        train_desc = "2023-24 closing fallback"
    else:
        tr = pd.concat([tr_close, tr_open_prev], ignore_index=True)
        train_ds = DS[DS["season"].isin(["2023-24", "2024-25"])].copy()
        train_desc = "2023-24 closing + 2024-25 opening"
    te = nhl_open[(nhl_open["season"] == test_season) &
                  (nhl_open["stat"] == "sog")].copy()
    tr["date"] = tr["date"].astype(str).str[:10]
    te["date"] = te["date"].astype(str).str[:10]
    train_ds["date"] = train_ds["date"].astype(str).str[:10]
    overlap_gid = len(set(tr["gid"].astype(str)) & set(te["gid"].astype(str)))
    overlap_date = len(set(tr["date"].astype(str)) & set(te["date"].astype(str)))
    if overlap_gid > 0:
        raise RuntimeError(f"NHL gid overlap {fold_name} {variant}: {overlap_gid}")
    builder = m366.NHLFeatBuilder(tr, train_ds, "sog")
    ftr = builder.transform(tr)
    fte = builder.transform(te)
    Xtr, names = m366.nhl_design(ftr, variant)
    Xte, _ = m366.nhl_design(fte, variant)
    off_tr = logit_clip(tr["market_p"].to_numpy(float))
    y_tr = tr["y"].to_numpy(float)
    dates_tr = tr["date"].astype(str).to_numpy()
    off_te = logit_clip(te["market_p"].to_numpy(float))
    p, mdl = m366.fit_predict_variant(Xtr, y_tr, off_tr, dates_tr, Xte, off_te, lam=None)
    te["p_model"] = np.clip(p, 1e-6, 1.0 - 1e-6)
    meta = {"variant": variant, "fold": fold_name, "stat": "sog", "train_desc": train_desc,
            "n_train": int(len(tr)),
            "n_train_closing_2023_24": int(len(tr_close)),
            "n_train_opening_2024_25": int(len(tr_open_prev) if fold_name == "F2" else 0),
            "n_test": int(len(te)), "overlap_gid": overlap_gid, "overlap_date": overlap_date,
            "lam": mdl["lam"], "lambda_cv": mdl.get("lambda_cv"),
            "design_names": names, "builder_audit": builder.audit,
            "feature_nonnull_test": {c: float(te[c].notna().mean()) for c in
                                     ["toi_prior", "pp_share_prior", "pp_unit_share_prior",
                                      "point_rate60_prior", "sog_rate60_prior",
                                      "opp_team_sog_a10", "opp_block_rate", "opp_ppg_against", "home"]}}
    return te, meta


def eval_core(ev, seed, with_mid=False):
    df = ev.copy()
    if len(df) == 0:
        return {"n_rows": 0}
    clv = df[df["p_close"].notna()].copy()
    if len(clv):
        r_model = logit_clip(clv["p_model"].to_numpy(float)) - logit_clip(clv["p_open"].to_numpy(float))
        dl = clv["p_close"].to_numpy(float) - clv["p_open"].to_numpy(float)
        signed = np.sign(r_model) * dl * 100.0
        clv_out = {
            "n": int(len(clv)),
            "mean_signed_cents": cluster_pair_metric(signed, clv["gid"], clv["date"], seed=seed),
            "corr_model_move": cluster_pair_corr(r_model, dl, clv["gid"], clv["date"], seed=seed + 100),
            "mean_over_move_cents": float(dl.mean() * 100.0),
            "slope_model_move": float(np.polyfit(r_model, dl, 1)[0]) if np.std(r_model) > 1e-12 else None,
        }
    else:
        clv_out = {"n": 0, "mean_signed_cents": {"estimate": None, "n": 0,
                                                 "gid": {"ci": [None, None], "p": None},
                                                 "date": {"ci": [None, None], "p": None}, "p_cons": None},
                   "corr_model_move": {"estimate": None, "n": 0,
                                       "gid": {"ci": [None, None], "p": None},
                                       "date": {"ci": [None, None], "p": None}, "p_cons": None}}
    sc = df[df["y"].notna()].copy()
    if len(sc):
        y = sc["y"].to_numpy(float)
        p_model = sc["p_model"].to_numpy(float)
        p_open = sc["p_open"].to_numpy(float)
        dbrier = brier(y, p_model) - brier(y, p_open)
        dll = logloss(y, p_model) - logloss(y, p_open)
        score_out = {
            "n": int(len(sc)),
            "brier_model": float(np.mean(brier(y, p_model))),
            "brier_B1_open": float(np.mean(brier(y, p_open))),
            "logloss_model": float(np.mean(logloss(y, p_model))),
            "logloss_B1_open": float(np.mean(logloss(y, p_open))),
            "brier_delta": cluster_pair_metric(dbrier, sc["gid"], sc["date"], seed=seed + 200),
            "logloss_delta": cluster_pair_metric(dll, sc["gid"], sc["date"], seed=seed + 300),
            "mean_signed_clv_score_subset_cents": None,
        }
        if sc["p_close"].notna().any():
            ssc = sc[sc["p_close"].notna()].copy()
            rr = logit_clip(ssc["p_model"].to_numpy(float)) - logit_clip(ssc["p_open"].to_numpy(float))
            dd = ssc["p_close"].to_numpy(float) - ssc["p_open"].to_numpy(float)
            score_out["mean_signed_clv_score_subset_cents"] = float(np.mean(np.sign(rr) * dd * 100.0))
        roi = roi_strict(sc, seed=seed + 400)
        roi_len = roi_rule(sc, seed=seed + 450, mode="lenient", threshold=ROI_LENIENT_THRESHOLD)
    else:
        score_out = {"n": 0, "brier_delta": {"estimate": None, "n": 0,
                                             "gid": {"ci": [None, None], "p": None},
                                             "date": {"ci": [None, None], "p": None}, "p_cons": None},
                     "logloss_delta": {"estimate": None, "n": 0,
                                       "gid": {"ci": [None, None], "p": None},
                                       "date": {"ci": [None, None], "p": None}, "p_cons": None}}
        roi = {"n_sel": 0, "n_rows": 0, "roi": None,
               "gid": {"ci": [None, None], "p": None}, "date": {"ci": [None, None], "p": None},
               "p_cons": None, "hit_rate": None, "mean_ask": None,
               "n_over": 0, "n_under": 0}
        roi_len = {"n_sel": 0, "n_rows": 0, "roi": None,
                   "gid": {"ci": [None, None], "p": None}, "date": {"ci": [None, None], "p": None},
                   "p_cons": None, "hit_rate": None, "mean_ask": None,
                   "n_over": 0, "n_under": 0}
    out = {"n_rows": int(len(df)), "n_clv_paired": int(clv_out["n"]),
           "clv": clv_out, "score_vs_B1_open": score_out,
           "roi_open_strict": roi, "roi_open_lenient_threshold_0_02": roi_len}
    if with_mid:
        out["mid_diagnostic"] = eval_mid(df, seed + 500)
    return out


def roi_strict(df, seed=0):
    d = df[df["y"].notna()].copy()
    if len(d) == 0:
        return {"n_sel": 0, "n_rows": 0, "roi": None,
                "gid": {"ci": [None, None], "p": None}, "date": {"ci": [None, None], "p": None},
                "p_cons": None, "hit_rate": None, "mean_ask": None, "n_over": 0, "n_under": 0}
    p = d["p_model"].to_numpy(float)
    co = d["ask_over_open"].to_numpy(float)
    cu = d["ask_under_open"].to_numpy(float)
    fo = fee_exact(co)
    fu = fee_exact(cu)
    eo = p - (co + fo)
    eu = (1.0 - p) - (cu + fu)
    sel_o = eo > 0.0
    sel_u = eu > 0.0
    both = sel_o & sel_u
    if both.any():
        take_u = both & (eu > eo)
        sel_o = sel_o & ~take_u
        sel_u = sel_u & take_u
    sel = sel_o | sel_u
    if sel.sum() == 0:
        return {"n_sel": 0, "n_rows": int(len(d)), "roi": None,
                "gid": {"ci": [None, None], "p": None}, "date": {"ci": [None, None], "p": None},
                "p_cons": None, "hit_rate": None, "mean_ask": None, "n_over": 0, "n_under": 0}
    so = sel_o[sel]
    ask = np.where(so, co[sel], cu[sel])
    fee = np.where(so, fo[sel], fu[sel])
    cost = ask + fee
    y = d["y"].to_numpy(float)[sel]
    hit = np.where(so, y, 1.0 - y)
    profit = hit - cost
    br = cluster_pair_ratio(profit, cost, d["gid"].to_numpy()[sel],
                            d["date"].to_numpy()[sel], seed=seed)
    return {"n_sel": int(sel.sum()), "n_rows": int(len(d)), "roi": br["estimate"],
            "gid": br["gid"], "date": br["date"], "p_cons": br["p_cons"],
            "hit_rate": float(np.mean(hit)), "mean_ask": float(np.mean(ask)),
            "n_over": int(np.sum(so)), "n_under": int(np.sum(~so)),
            "mean_edge_over_under": float(np.mean(np.where(so, eo[sel], eu[sel])))}


def roi_rule(df, seed=0, mode="lenient", threshold=ROI_LENIENT_THRESHOLD):
    d = df[df["y"].notna()].copy()
    if len(d) == 0:
        return {"n_sel": 0, "n_rows": 0, "roi": None,
                "gid": {"ci": [None, None], "p": None}, "date": {"ci": [None, None], "p": None},
                "p_cons": None, "hit_rate": None, "mean_ask": None, "n_over": 0, "n_under": 0}
    p = d["p_model"].to_numpy(float)
    pm = d["p_open"].to_numpy(float)
    co = d["ask_over_open"].to_numpy(float)
    cu = d["ask_under_open"].to_numpy(float)
    fo = fee_exact(co)
    fu = fee_exact(cu)
    edge = p - pm
    sel_o = edge >= threshold
    sel_u = edge <= -threshold
    sel = sel_o | sel_u
    if sel.sum() == 0:
        return {"n_sel": 0, "n_rows": int(len(d)), "roi": None,
                "gid": {"ci": [None, None], "p": None}, "date": {"ci": [None, None], "p": None},
                "p_cons": None, "hit_rate": None, "mean_ask": None, "n_over": 0, "n_under": 0}
    so = sel_o[sel]
    ask = np.where(so, co[sel], cu[sel])
    fee = np.where(so, fo[sel], fu[sel])
    cost = ask + fee
    y = d["y"].to_numpy(float)[sel]
    hit = np.where(so, y, 1.0 - y)
    profit = hit - cost
    br = cluster_pair_ratio(profit, cost, d["gid"].to_numpy()[sel],
                            d["date"].to_numpy()[sel], seed=seed)
    return {"n_sel": int(sel.sum()), "n_rows": int(len(d)), "roi": br["estimate"],
            "gid": br["gid"], "date": br["date"], "p_cons": br["p_cons"],
            "hit_rate": float(np.mean(hit)), "mean_ask": float(np.mean(ask)),
            "n_over": int(np.sum(so)), "n_under": int(np.sum(~so)),
            "mode": mode, "threshold": float(threshold)}


def eval_mid(df, seed=0):
    d = df[df["p_mid"].notna() & df["p_close"].notna()].copy()
    if len(d) == 0:
        return {"n_open_mid_close": 0, "by_subset": {}}
    r_model = logit_clip(d["p_model"].to_numpy(float)) - logit_clip(d["p_open"].to_numpy(float))
    move_mid = d["p_mid"].to_numpy(float) - d["p_open"].to_numpy(float)
    move_mid_close = d["p_close"].to_numpy(float) - d["p_mid"].to_numpy(float)
    out = {"n_open_mid_close": int(len(d)),
           "mean_open_to_mid_cents": float(np.mean(move_mid) * 100.0),
           "mean_mid_to_close_cents": float(np.mean(move_mid_close) * 100.0),
           "corr_model_open_to_mid": float(np.corrcoef(r_model, move_mid)[0, 1]) if (len(d) > 2 and np.std(r_model) > 1e-12 and np.std(move_mid) > 1e-12) else None,
           "mean_signed_open_to_mid_cents": float(np.mean(np.sign(r_model) * move_mid) * 100.0)}
    for key, g in d.groupby(["sport", "season"]):
        rm = logit_clip(g["p_model"].to_numpy(float)) - logit_clip(g["p_open"].to_numpy(float))
        mm = g["p_mid"].to_numpy(float) - g["p_open"].to_numpy(float)
        out.setdefault("by_subset", {})[f"{key[0]}|{key[1]}"] = {
            "n": int(len(g)),
            "mean_open_to_mid_cents": float(np.mean(mm) * 100.0),
            "mean_signed_open_to_mid_cents": float(np.mean(np.sign(rm) * mm) * 100.0),
        }
    return out


def add_primary_family_metrics(fold_results, candidate, fold_name, evres, family, fold_key):
    metric_specs = [
        ("clv_mean_signed", ("clv", "mean_signed_cents")),
        ("clv_corr", ("clv", "corr_model_move")),
        ("brier_delta", ("score_vs_B1_open", "brier_delta")),
        ("logloss_delta", ("score_vs_B1_open", "logloss_delta")),
    ]
    recs = []
    for metric_name, path in metric_specs:
        rec = evres[path[0]][path[1]]
        recs.append((metric_name, rec))
    roi_rec = evres["roi_open_strict"]
    recs.append(("roi_open_strict", roi_rec))
    sources = {}
    for metric_name, rec in recs:
        sources[metric_name] = {}
        for cl in ("gid", "date"):
            p = rec.get(cl, {}).get("p")
            entry = {
                "candidate": candidate, "fold": fold_name, "metric": metric_name,
                "cluster": cl, "n": rec.get("n_sel", rec.get("n")), "p": p,
                "estimate": rec.get("estimate"),
                "ci": rec.get(cl, {}).get("ci"),
            }
            family.append(entry)
            sources[metric_name][cl] = entry
    fold_results[candidate][fold_name]["primary_family_refs"] = sources
    return sources


def multiplicity_apply(family, m365):
    pvals = [x["p"] for x in family]
    qbh, pholm = m365.bh_holm(pvals)
    for i, entry in enumerate(family):
        entry["bh_q"] = float(qbh[i]) if np.isfinite(qbh[i]) else None
        entry["holm_p"] = float(pholm[i]) if np.isfinite(pholm[i]) else None
    finite = [x for x in family if x["p"] is not None]
    return {"planned_family_size": int(len(family)),
            "finite_family_size": int(len(finite)),
            "bh_q_le_0_05": int(sum(1 for x in finite if x["bh_q"] is not None and x["bh_q"] <= 0.05)),
            "holm_p_le_0_05": int(sum(1 for x in finite if x["holm_p"] is not None and x["holm_p"] <= 0.05)),
            "min_bh_q": min([x["bh_q"] for x in finite if x["bh_q"] is not None], default=None),
            "min_holm_p": min([x["holm_p"] for x in finite if x["holm_p"] is not None], default=None),
            "family": family}


def directional_ok(rec_source, direction, q_lookup):
    if rec_source is None:
        return False
    ok = True
    for cl in ("gid", "date"):
        q = q_lookup.get((cl, rec_source.get("metric")))
        ci = rec_source.get(cl, {}).get("ci")
        est = rec_source.get("estimate")
        if est is None or ci is None or ci[0] is None or ci[1] is None or q is None:
            ok = False
            break
        if direction == "pos":
            ok = ok and (est > 0 and ci[0] > 0 and q <= 0.05)
        else:
            ok = ok and (est < 0 and ci[1] < 0 and q <= 0.05)
    return bool(ok)


def gate_from_refs(refs):
    def metric_rec_ok(metric, direction):
        src = refs.get(metric)
        if not src:
            return False
        for cl in ("gid", "date"):
            e = src.get(cl)
            if not e:
                return False
            if e.get("p") is None or e.get("bh_q") is None:
                return False
            est = e.get("estimate")
            ci = e.get("ci")
            if est is None or ci is None or ci[0] is None or ci[1] is None:
                return False
            if e["bh_q"] > 0.05:
                return False
            if direction == "pos" and not (est > 0 and ci[0] > 0):
                return False
            if direction == "neg" and not (est < 0 and ci[1] < 0):
                return False
        return True

    clv_mean_ok = metric_rec_ok("clv_mean_signed", "pos")
    clv_corr_ok = metric_rec_ok("clv_corr", "pos")
    brier_ok = metric_rec_ok("brier_delta", "neg")
    logloss_ok = metric_rec_ok("logloss_delta", "neg")
    roi_ok = metric_rec_ok("roi_open_strict", "pos")
    return {
        "clv_mean_signed_ok": clv_mean_ok,
        "clv_corr_ok": clv_corr_ok,
        "brier_delta_ok": brier_ok,
        "logloss_delta_ok": logloss_ok,
        "deployable_fold": bool(clv_mean_ok and clv_corr_ok and brier_ok and logloss_ok),
        "roi_open_strict_ok": roi_ok,
        "edge_fold": bool(clv_mean_ok and clv_corr_ok and brier_ok and logloss_ok and roi_ok),
    }


def regime_analysis(ev, seed):
    out = {}
    for name, mask in (("thin_nbooks_open_le3", ev["nbooks_open"] <= 3),
                       ("liquid_nbooks_open_ge4", ev["nbooks_open"] >= 4)):
        sub = ev[mask].copy()
        if len(sub) == 0:
            out[name] = {"n_rows": 0}
            continue
        out[name] = eval_core(sub, seed=seed, with_mid=False)
    return out


def build_f3_nba(m365, nba_open_models, nba_open, pf):
    log("Building F3 NBA real Kalshi panel")
    f3, n_raw = m365.build_f3_primary(BOX)
    if len(f3) == 0:
        return {"n_raw_unique_legs": int(n_raw), "n_settled_liquid_dedup": 0,
                "note": "no box-matched F3 NBA legs"}
    f3["date"] = f3["date"].astype(str).str[:10]
    f3 = attach_nba_open_features(f3, m365)
    f3["ask"] = pd.to_numeric(f3["ask"], errors="coerce")
    f3["bid"] = pd.to_numeric(f3["bid"], errors="coerce")
    f3["mid"] = pd.to_numeric(f3["mid"], errors="coerce")
    f3["side_yes"] = f3["side_yes"].astype(int)
    f3["y_side"] = pd.to_numeric(f3["y"], errors="coerce")
    f3 = f3[f3["ask"].notna() & f3["y_side"].notna()].copy()
    p_side = np.full(len(f3), np.nan)
    for stat in ("pts", "reb", "ast", "tpm"):
        m = (f3["stat"] == stat).to_numpy()
        if m.sum() == 0:
            continue
        sub = f3.loc[m].copy()
        side_mid = sub["mid"].to_numpy(float)
        side_mid = np.where(np.isfinite(side_mid) & (side_mid > 0) & (side_mid < 1),
                            side_mid, 0.5 * (sub["ask"].to_numpy(float) + sub["bid"].to_numpy(float)))
        side_mid = np.clip(side_mid, 1e-4, 1.0 - 1e-4)
        mid_yes = np.where(sub["side_yes"].to_numpy(int) == 1, side_mid, 1.0 - side_mid)
        p_yes, _ = m365.predict_f3(nba_open_models[stat], sub, mid_yes,
                                   np.ones(len(sub), dtype=int))
        p_yes = np.clip(p_yes, 1e-6, 1.0 - 1e-6)
        p_side[m] = np.where(sub["side_yes"].to_numpy(int) == 1, p_yes, 1.0 - p_yes)
    f3["p_side_model"] = np.clip(p_side, 1e-6, 1.0 - 1e-6)
    side_mid = f3["mid"].to_numpy(float)
    side_mid = np.where(np.isfinite(side_mid) & (side_mid > 0) & (side_mid < 1),
                        side_mid, 0.5 * (f3["ask"].to_numpy(float) + f3["bid"].to_numpy(float)))
    f3["p_side_mid"] = np.clip(side_mid, 1e-4, 1.0 - 1e-4)
    f3["ask_side"] = f3["ask"].to_numpy(float)
    f3["fee"] = fee_exact(f3["ask_side"].to_numpy(float))
    f3["cost"] = f3["ask_side"].to_numpy(float) + f3["fee"].to_numpy(float)
    y = f3["y_side"].to_numpy(float)
    p_model = f3["p_side_model"].to_numpy(float)
    p_mid = f3["p_side_mid"].to_numpy(float)
    ask = f3["ask_side"].to_numpy(float)
    cost = f3["cost"].to_numpy(float)
    trade_strict = p_model > cost
    trade_prefee = p_model > ask
    def score_block(mask):
        if mask.sum() == 0:
            return {"n": 0, "roi": None}
        yy = y[mask]
        pp = p_model[mask]
        pm = p_mid[mask]
        aa = ask[mask]
        cc = cost[mask]
        prof = yy - cc
        roi = cluster_pair_ratio(prof, cc, f3["gid"].astype(str).to_numpy()[mask],
                                 f3["date"].astype(str).to_numpy()[mask], seed=SEED + 700)
        return {"n": int(mask.sum()),
                "brier_model": float(np.mean(brier(yy, pp))),
                "brier_market_mid": float(np.mean(brier(yy, pm))),
                "brier_market_ask": float(np.mean(brier(yy, aa))),
                "brier_delta_mid": float(np.mean(brier(yy, pp) - brier(yy, pm))),
                "brier_delta_ask": float(np.mean(brier(yy, pp) - brier(yy, aa))),
                "logloss_model": float(np.mean(logloss(yy, pp))),
                "logloss_market_mid": float(np.mean(logloss(yy, pm))),
                "logloss_market_ask": float(np.mean(logloss(yy, aa))),
                "logloss_delta_mid": float(np.mean(logloss(yy, pp) - logloss(yy, pm))),
                "logloss_delta_ask": float(np.mean(logloss(yy, pp) - logloss(yy, aa))),
                "roi_strict": roi["estimate"], "roi_gid": roi["gid"], "roi_date": roi["date"],
                "roi_p_cons": roi["p_cons"], "n_traded": int(mask.sum()),
                "hit_rate": float(np.mean(yy)), "mean_ask": float(np.mean(aa))}
    res = {
        "n_raw_unique_legs": int(n_raw),
        "n_settled_liquid_dedup": int(len(f3)),
        "n_by_stat": {str(k): int(v) for k, v in f3["stat"].value_counts().sort_index().items()},
        "n_by_date": {str(k): int(v) for k, v in f3["date"].value_counts().sort_index().items()},
        "n_dates": int(f3["date"].nunique()), "n_gids": int(f3["gid"].nunique()),
        "mean_ask": float(ask.mean()), "hit_rate": float(y.mean()),
        "n_trade_strict": int(trade_strict.sum()), "n_trade_prefee": int(trade_prefee.sum()),
        "trade_strict": score_block(trade_strict),
        "trade_prefee": score_block(trade_prefee),
        "all_legs": score_block(np.ones(len(f3), dtype=bool)),
        "by_stat": {},
        "filter_note": "real_kalshi_combos Dec-2026 NBA, spread<=0.05, non-live, DNP excluded, exact fee, dedup",
    }
    for stat in sorted(f3["stat"].unique()):
        res["by_stat"][str(stat)] = score_block((f3["stat"] == stat).to_numpy())
    return res


def build_f3_nhl(m366):
    log("Building F3 NHL real Kalshi panel")
    box_by_date, box_tg = m366.load_nhl_box()
    strict, supp, audit = m366.build_nhl_legs_from_box(box_by_date, box_tg)
    if strict is None or len(strict) == 0:
        return {"leg_audit": audit, "n": 0, "note": "no strict real Kalshi NHL points legs"}
    train_seasons = ["2023-24", "2024-25", "2025-26"]
    tr = CONTRACTS[(CONTRACTS["season"].isin(train_seasons)) &
                   (CONTRACTS["stat"] == "points")].copy()
    train_ds = DS[DS["season"].isin(train_seasons)].copy()
    builder = m366.NHLFeatBuilder(tr, train_ds, "points")
    ftr = builder.transform(tr)
    y_tr = tr["y"].to_numpy(float)
    off_tr = logit_clip(tr["market_p"].to_numpy(float))
    dates_tr = tr["date"].astype(str).to_numpy()
    model_stats = {}
    for variant in NHL_EXT_VARIANTS:
        Xtr, names = m366.nhl_design(ftr, variant)
        lam, lam_diag = m366.select_lambda(Xtr, y_tr, off_tr, dates_tr)
        beta = m366.fit_offset_logit(Xtr, y_tr, off_tr, lam)
        model_stats[variant] = {"lam": lam, "lambda_cv": lam_diag,
                                "design_names": names, "beta": beta.tolist()}
    rawf = m366.build_forward_raw_features(strict, DS, box_tg, builder)
    feat = builder.transform(rawf)
    strict = strict.copy()
    ask = strict["ask"].to_numpy(float)
    bid = strict["bid"].to_numpy(float)
    side_yes = (strict["side"].astype(str).str.lower().to_numpy() == "yes")
    mid_yes = np.where(side_yes, 0.5 * (ask + bid), 1.0 - 0.5 * (ask + bid))
    mid_yes = np.clip(mid_yes, 1e-4, 1.0 - 1e-4)
    y = strict["hit_side"].to_numpy(float)
    fee = fee_exact(ask)
    cost = ask + fee
    out = {"leg_audit": audit, "n": int(len(strict)),
           "n_dates": int(strict["date"].nunique()),
           "dates": sorted(strict["date"].astype(str).unique().tolist()),
           "filter_note": "strict real Kalshi Dec-2026 NHL points (KXNHLPTS); spread<=0.05, non-live, DNP/missing box excluded, exact fee, dedup ticker+side",
           "zero_refit_train": {"seasons": train_seasons, "n_train_contracts": int(len(tr)),
                                "n_train_ds": int(len(train_ds)), "stat": "points",
                                "builder_audit": builder.audit},
           "variants": {}}
    for variant in NHL_EXT_VARIANTS:
        X, names = m366.nhl_design(feat, variant)
        beta = np.asarray(model_stats[variant]["beta"], float)
        p_yes = sigmoid(logit_clip(mid_yes) + beta[0] + X @ beta[1:])
        p_side = np.where(side_yes, p_yes, 1.0 - p_yes)
        p_side = np.clip(p_side, 1e-6, 1.0 - 1e-6)
        p_mid_side = np.clip(np.where(side_yes, mid_yes, 1.0 - mid_yes), 1e-4, 1.0 - 1e-4)
        trade_strict = p_side > cost
        trade_prefee = p_side > ask
        def score_block(mask):
            if mask.sum() == 0:
                return {"n": 0, "n_traded": 0, "roi": None}
            yy = y[mask]
            pp = p_side[mask]
            pm = p_mid_side[mask]
            aa = ask[mask]
            cc = cost[mask]
            prof = yy - cc
            roi = cluster_pair_ratio(prof, cc, strict["gid"].astype(str).to_numpy()[mask],
                                     strict["date"].astype(str).to_numpy()[mask],
                                     seed=SEED + (800 if variant == "nhl_line_pp" else 850))
            return {"n": int(mask.sum()), "n_traded": int(mask.sum()),
                    "brier_model": float(np.mean(brier(yy, pp))),
                    "brier_market_mid": float(np.mean(brier(yy, pm))),
                    "brier_market_ask": float(np.mean(brier(yy, aa))),
                    "brier_delta_mid": float(np.mean(brier(yy, pp) - brier(yy, pm))),
                    "brier_delta_ask": float(np.mean(brier(yy, pp) - brier(yy, aa))),
                    "logloss_model": float(np.mean(logloss(yy, pp))),
                    "logloss_market_mid": float(np.mean(logloss(yy, pm))),
                    "logloss_market_ask": float(np.mean(logloss(yy, aa))),
                    "logloss_delta_mid": float(np.mean(logloss(yy, pp) - logloss(yy, pm))),
                    "logloss_delta_ask": float(np.mean(logloss(yy, pp) - logloss(yy, aa))),
                    "roi_strict": roi["estimate"], "roi_gid": roi["gid"], "roi_date": roi["date"],
                    "roi_p_cons": roi["p_cons"], "hit_rate": float(np.mean(yy)),
                    "mean_ask": float(np.mean(aa))}
        out["variants"][variant] = {
            "lambda": model_stats[variant]["lam"],
            "lambda_cv": model_stats[variant]["lambda_cv"],
            "n_trade_strict": int(trade_strict.sum()),
            "n_trade_prefee": int(trade_prefee.sum()),
            "trade_strict": score_block(trade_strict),
            "trade_prefee": score_block(trade_prefee),
            "all_legs": score_block(np.ones(len(strict), dtype=bool)),
        }
    return out


def write_report(res):
    c = res["coverage"]
    folds = res["folds"]
    verdicts = res["verdicts"]
    f3 = res["f3_dec2026_kalshi"]
    lines = []
    lines.append("# FBQ-380 — Early-Open vs Close CLV with NBA Shot-Profile/Scheme and NHL Line-Matching/PP Tactical Residuals")
    lines.append("")
    lines.append(f"**Verdict: {res['verdict']['overall']}**")
    lines.append("")
    lines.append("## Scope and design")
    lines.append("- Read-only `data/odds_hist.db` (`file:...?mode=ro`) multi-snapshot prop lines for NBA and NHL; Early >6h, Mid 2–6h, Close <1h; main line = max distinct books at earliest early snapshot, require nbooks_open >= 2; same-line close consensus.")
    lines.append("- F1: train 2023-24 closing fallback -> test 2024-25 opening. F2: train 2023-24 closing + 2024-25 opening -> test 2025-26 opening. Zero gid/date overlap; Nov 28–29 excluded.")
    lines.append("- NBA: FBQ-365 causal 5D player shot-profile × 6D opponent scheme bilinear FM (rank=2, lam=10), separate models for pts/tpm; primary candidate pools pts+tpm.")
    lines.append("- NHL: FBQ-366 timestamped EB player/team features, primary variant `nhl_line_pp` (home/away line matching + PP-unit/PK interaction); early coverage only SOG.")
    lines.append("- B=1000 gid- and date-clustered bootstrap; BH+Holm multiplicity; exact Kalshi taker fee `ceil(0.07*p*(1-p)*100)/100`.")
    lines.append("- Gate: DEPLOYABLE FIX requires positive mean signed CLV and positive model-residual/close-move correlation with both gid/date CIs > 0 and BH q <= 0.05, plus dBrier < 0 and dLogLoss < 0 vs B1_open with both cluster CIs < 0 and BH q <= 0.05, in both F1/F2. EDGE additionally requires positive strict fee-adjusted opening ROI with both cluster CIs > 0 and BH q <= 0.05 in both folds. F3 zero-refit real Kalshi is reported as the forward check.")
    lines.append("")
    lines.append("## Snapshot coverage")
    lines.append(f"- Valid odds rows: {c['valid_odds_rows']:,}; early >6h: {c['early_gt6h_rows']:,} (first-per-book/line dedup: {c.get('early_snapshot_book_rows', 0):,}); mid 2–6h: {c['mid_2to6h_rows']:,}; close <1h: {c['close_lt1h_rows']:,}.")
    lines.append("- Valid rows by sport/market: " + ", ".join(f"{k}={v:,}" for k, v in sorted(c["valid_by_sport_market"].items())) + ".")
    lines.append("- Early rows by sport/season: " + ", ".join(f"{k}={v:,}" for k, v in sorted(c["early_by_sport_season"].items())) + ".")
    lines.append("- Mid rows by sport/season: " + ", ".join(f"{k}={v:,}" for k, v in sorted(c["mid_by_sport_season"].items())) + ".")
    lines.append("")
    lines.append("| Sport | Season | Main rows | Games | Dates | Same-line close | With mid | nbooks_open<=3 | nbooks_open>=4 | Markets |")
    lines.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---|")
    for k in sorted(c["main_line_panel_by_sport_season"]):
        m = c["main_line_panel_by_sport_season"][k]
        sp, seas = k.split("|")
        mk = ", ".join(f"{kk}:{vv}" for kk, vv in sorted(m["market_counts"].items()))
        lines.append(f"| {sp} | {seas} | {m['rows']:,} | {m['games']:,} | {m['dates']:,} | {m['with_close']:,} | {m['with_mid']:,} | {m['nbooks_open_le3']:,} | {m['nbooks_open_ge4']:,} | {mk} |")
    lines.append("")
    lines.append("## Primary walk-forward results")
    lines.append("| Candidate | Fold | n test | n CLV pairs | Mean signed CLV c | gid CI | date CI | CLV corr | dBrier vs B1_open | dLogLoss | Strict ROI (n) |")
    lines.append("|---|---|---:|---:|---:|---|---|---|---:|---:|---|")
    for cand in ("NBA_FM", "NHL_line_pp"):
        for fn in ("F1", "F2"):
            ev = folds[cand][fn]["eval"]
            clv = ev["clv"]
            mean = clv["mean_signed_cents"]
            corr = clv["corr_model_move"]
            sc = ev["score_vs_B1_open"]
            br = sc["brier_delta"]
            ll = sc["logloss_delta"]
            roi = ev["roi_open_strict"]
            def fmt_ci(rec):
                ci = rec.get("ci")
                if not ci or ci[0] is None:
                    return "n/a"
                return f"[{ci[0]:.3f}, {ci[1]:.3f}]"
            def num(v, fmt):
                return fmt.format(v) if v is not None else "n/a"
            lines.append(
                f"| {cand} | {fn} | {ev['n_rows']:,} | {ev['n_clv_paired']:,} | "
                f"{num(mean['estimate'], '{:.4f}')} | {fmt_ci(mean['gid'])} | {fmt_ci(mean['date'])} | "
                f"{num(corr['estimate'], '{:.4f}')} | {num(br['estimate'], '{:.6f}')} | "
                f"{num(ll['estimate'], '{:.6f}')} | "
                f"{num(roi['roi']*100 if roi['roi'] is not None else None, '{:.2f}%')} ({roi['n_sel']}) |")
    lines.append("")
    lines.append("## F3 zero-refit Dec-2026 real Kalshi")
    nba3 = f3.get("NBA", {})
    lines.append(f"- NBA: raw unique legs={nba3.get('n_raw_unique_legs')}, settled/liquid/dedup={nba3.get('n_settled_liquid_dedup')}, dates={nba3.get('n_dates')}, n_trade_strict={nba3.get('n_trade_strict')}, n_trade_prefee={nba3.get('n_trade_prefee')}; exact-fee strict ROI={nba3.get('trade_strict',{}).get('roi_strict')}, all-legs ROI={nba3.get('all_legs',{}).get('roi_strict')}.")
    nhl3 = f3.get("NHL", {})
    lines.append(f"- NHL: strict real Kalshi points n={nhl3.get('n')}, dates={nhl3.get('n_dates')}, n_trade_strict={nhl3.get('variants',{}).get('nhl_line_pp',{}).get('n_trade_strict')}; exact-fee strict ROI={nhl3.get('variants',{}).get('nhl_line_pp',{}).get('trade_strict',{}).get('roi_strict')}, all-legs ROI={nhl3.get('variants',{}).get('nhl_line_pp',{}).get('all_legs',{}).get('roi_strict')}.")
    lines.append(f"- Note: NHL real Kalshi Dec-2026 available stream is KXNHLPTS points only; the historical early-window NHL confirmatory model is SOG. NBA F3 reb/ast use closing-fallback models because no early snapshots exist.")
    lines.append("")
    lines.append("## Verification and caveats")
    lines.append(f"- Multiplicity: primary family planned={res['multiplicity']['planned_family_size']}, finite={res['multiplicity']['finite_family_size']}, BH q<=0.05={res['multiplicity']['bh_q_le_0_05']}, Holm p<=0.05={res['multiplicity']['holm_p_le_0_05']}.")
    lines.append("- F1 has no 2023-24 early opening lines; it is a closing-trained transfer test. Mid 2–6h coverage is sparse (few NBA rows, zero NHL), so mid diagnostics are descriptive only.")
    lines.append("- Opening ROI uses mean vig-inclusive opening ask across books plus exact Kalshi-style fee; strict selection requires model side probability > ask + fee. Lenient threshold 0.02 sensitivity is in JSON.")
    lines.append("- All artifacts are research-only; no bets, APIs, live processes, secrets, or git push.")
    lines.append("")
    lines.append("## Artifacts")
    lines.append(f"- `{STEM}.py`")
    lines.append(f"- `{STEM}.json`")
    lines.append(f"- `{STEM}.md`")
    OUT_MD.write_text("\n".join(lines) + "\n")


def main():
    global PROF, SCH, BOX, CONTRACTS, DS
    t0 = time.time()
    log("loading parent modules")
    m365 = load_parent_module("fbq365_trackB_pbp_shot_profile_def_scheme")
    m366 = load_parent_module("fbq366_trackB_nhl_line_nfl_coverage_tactical")
    log("loading odds_hist.db read-only")
    q, odds_audit = load_odds()
    log(f"odds rows valid={len(q)}")
    main_panel, panel_audit = build_early_panel(q)
    log(f"main early panel rows={len(main_panel)}")
    coverage = coverage_summary(q, main_panel, odds_audit)
    coverage.update(panel_audit)
    coverage["paired_same_line_open_close"] = {}
    for (sp, seas), g in main_panel.groupby(["sport", "season"]):
        coverage["paired_same_line_open_close"][f"{sp}|{seas}"] = {
            "rows": int(len(g)), "with_same_line_close": int(g["p_close"].notna().sum()),
            "pct": float(g["p_close"].notna().mean() * 100.0) if len(g) else None}
    log("building NBA causal features")
    BOX, BOX_TEAM = m365.parse_box()
    COMB = m365.build_combined_player_logs(BOX)
    PROF = m365.build_player_profiles(COMB)
    TG = m365.build_combined_team_games(COMB, BOX_TEAM)
    SCH = m365.build_team_schemes(COMB, TG, BOX_TEAM)
    panel_hist = m365.load_panel()
    pf = m365.build_hist_panel_features(panel_hist, PROF, SCH)
    for c in m365.P_FEATS + m365.D_FEATS:
        pf[c] = pd.to_numeric(pf[c], errors="coerce")
    pf["date"] = pf["date"].astype(str).str[:10]
    nba_open = load_nba_open(main_panel, m365)
    log(f"NBA opening matched rows={len(nba_open)}, seasons/stat={nba_open.groupby(['season','stat']).size().to_dict()}")
    log("loading NHL contracts/dataset")
    CONTRACTS = m366.load_nhl_contracts()
    DS = m366.load_nhl_dataset()
    CONTRACTS = CONTRACTS[~CONTRACTS["date"].astype(str).str.slice(5, 10).isin(BAD_MMDD)].copy()
    DS = DS[~DS["date"].astype(str).str.slice(5, 10).isin(BAD_MMDD)].copy()
    CONTRACTS, nhl_attach_audit = m366.attach_nhl_team_opp(CONTRACTS, DS)
    nhl_open = load_nhl_open(main_panel, m366)
    log(f"NHL opening matched rows={len(nhl_open)}, seasons/stat={nhl_open.groupby(['season','stat']).size().to_dict()}")
    coverage["outcome_matched_open_rows"] = {
        "NBA_by_season_stat": {f"{k[0]}|{k[1]}": int(v) for k, v in nba_open.groupby(["season", "stat"]).size().to_dict().items()},
        "NHL_by_season_stat": {f"{k[0]}|{k[1]}": int(v) for k, v in nhl_open.groupby(["season", "stat"]).size().to_dict().items()},
        "NBA_actual_nonnull_rows": int(nba_open["actual"].notna().sum()),
        "NHL_actual_nonnull_rows": int(nhl_open["actual"].notna().sum()),
        "NBA_push_rows": int((nba_open["y"].isna() & nba_open["actual"].notna()).sum()),
        "NHL_push_rows": int((nhl_open["y"].isna() & nhl_open["actual"].notna()).sum()),
        "nhl_attach_audit": nhl_attach_audit,
    }
    folds = {"NBA_FM": {}, "NHL_line_pp": {}}
    contracts_models = {"NBA_FM": {}, "NHL_line_pp": {}}
    family = []
    log("fitting NBA F1/F2")
    nba_ev = {}
    for fn in ("F1", "F2"):
        pts_te, pts_meta = train_nba_fold("pts", fn, nba_open, pf, m365)
        tpm_te, tpm_meta = train_nba_fold("tpm", fn, nba_open, pf, m365)
        ev = pd.concat([pts_te, tpm_te], ignore_index=True)
        nba_ev[fn] = ev
        contracts_models["NBA_FM"][fn] = {"pts": pts_meta, "tpm": tpm_meta}
        evres = eval_core(ev, seed=SEED + (10 if fn == "F1" else 20), with_mid=True)
        folds["NBA_FM"][fn] = {"eval": evres, "n_rows": int(len(ev)),
                               "train_test": f"test {pts_te['season'].iloc[0] if len(pts_te) else ''}"}
        add_primary_family_metrics(folds, "NBA_FM", fn, evres, family, fn)
        log(f"NBA {fn} eval done n={len(ev)}")
    log("fitting NHL F1/F2 primary and variants")
    nhl_ev = {}
    for fn in ("F1", "F2"):
        per_variant = {}
        for variant in NHL_EXT_VARIANTS:
            te, meta = train_nhl_fold(variant, fn, nhl_open, m366)
            per_variant[variant] = (te, meta)
        contracts_models["NHL_line_pp"][fn] = {v: per_variant[v][1] for v in NHL_EXT_VARIANTS}
        te_primary, meta_primary = per_variant["nhl_line_pp"]
        nhl_ev[fn] = te_primary
        evres = eval_core(te_primary, seed=SEED + (30 if fn == "F1" else 40), with_mid=True)
        folds["NHL_line_pp"][fn] = {"eval": evres, "n_rows": int(len(te_primary)),
                                    "train_test": f"test {te_primary['season'].iloc[0] if len(te_primary) else ''}"}
        add_primary_family_metrics(folds, "NHL_line_pp", fn, evres, family, fn)
        folds["NHL_line_pp"][fn]["extended_variants"] = {fn: {}}
        for variant in ("nhl_line_home", "nhl_full"):
            te_v, meta_v = per_variant[variant]
            folds["NHL_line_pp"][fn]["extended_variants"][fn][variant] = {
                "meta": meta_v, "eval": eval_core(te_v, seed=SEED + 60 + (0 if fn == "F1" else 5))}
        log(f"NHL {fn} eval done n={len(te_primary)}")
    log("applying primary multiplicity")
    mult = multiplicity_apply(family, m365)
    q_lookup = {}
    for entry in family:
        q_lookup[(entry["cluster"], entry["metric"], entry["candidate"], entry["fold"])] = entry["bh_q"]
    verdicts = {}
    for cand in ("NBA_FM", "NHL_line_pp"):
        verdicts[cand] = {"folds": {}}
        for fn in ("F1", "F2"):
            refs = folds[cand][fn]["primary_family_refs"]
            gate = gate_from_refs(refs)
            verdicts[cand]["folds"][fn] = gate
        deploy_cand = all(verdicts[cand]["folds"][fn]["deployable_fold"] for fn in ("F1", "F2"))
        edge_open_cand = all(verdicts[cand]["folds"][fn]["edge_fold"] for fn in ("F1", "F2"))
        verdicts[cand]["deployable_fix"] = bool(deploy_cand)
        verdicts[cand]["edge_opening"] = bool(edge_open_cand)
    extended = {"NBA_by_stat": {}, "NHL_variants": {}, "regimes": {}, "roi_sensitivity": {}}
    for fn, ev in nba_ev.items():
        extended["NBA_by_stat"][fn] = {}
        for stat in ("pts", "tpm"):
            sub = ev[ev["stat"] == stat].copy()
            extended["NBA_by_stat"][fn][stat] = eval_core(sub, seed=SEED + 1000 + (0 if fn == "F1" else 10))
        extended["regimes"].setdefault("NBA_FM", {})[fn] = regime_analysis(ev, seed=SEED + 1200 + (0 if fn == "F1" else 10))
    for fn, ev in nhl_ev.items():
        extended["NHL_variants"].setdefault("NHL_SOG", {})[fn] = {}
        for variant in ("nhl_line_home", "nhl_full"):
            extended["NHL_variants"]["NHL_SOG"][fn][variant] = folds["NHL_line_pp"][fn]["extended_variants"][fn][variant]["eval"]
        extended["regimes"].setdefault("NHL_line_pp", {})[fn] = regime_analysis(ev, seed=SEED + 1400 + (0 if fn == "F1" else 10))
    for cand in ("NBA_FM", "NHL_line_pp"):
        extended["roi_sensitivity"][cand] = {}
        for fn in ("F1", "F2"):
            ev = folds[cand][fn]["eval"]
            extended["roi_sensitivity"][cand][fn] = {
                "strict": ev["roi_open_strict"],
                "lenient_threshold_0_02": ev["roi_open_lenient_threshold_0_02"]}
    log("fitting zero-refit F3 NBA")
    nba_f3_models, nba_f3_meta = train_nba_f3_models(nba_open, pf, m365)
    f3_nba = build_f3_nba(m365, nba_f3_models, nba_open, pf)
    f3_nba["zero_refit_models"] = nba_f3_meta
    log("fitting zero-refit F3 NHL")
    f3_nhl = build_f3_nhl(m366)
    f3 = {"NBA": f3_nba, "NHL": f3_nhl}
    for cand, key in (("NBA_FM", "NBA"), ("NHL_line_pp", "NHL")):
        if key == "NBA":
            roi_strict = f3_nba.get("trade_strict", {}).get("roi_strict")
            all_roi = f3_nba.get("all_legs", {}).get("roi_strict")
            n_legs = f3_nba.get("n_settled_liquid_dedup", 0)
        else:
            v = f3_nhl.get("variants", {}).get("nhl_line_pp", {})
            roi_strict = v.get("trade_strict", {}).get("roi_strict")
            all_roi = v.get("all_legs", {}).get("roi_strict")
            n_legs = f3_nhl.get("n", 0)
        verdicts[cand]["f3_real_kalshi"] = {
            "n_legs": n_legs, "trade_strict_roi": roi_strict, "all_legs_roi": all_roi,
            "positive_strict_roi": bool(roi_strict is not None and roi_strict > 0),
            "positive_all_roi": bool(all_roi is not None and all_roi > 0)}
        verdicts[cand]["edge_with_f3"] = bool(verdicts[cand]["edge_opening"] and
                                              verdicts[cand]["f3_real_kalshi"]["positive_strict_roi"])
    any_deploy = any(verdicts[c]["deployable_fix"] for c in verdicts if c in ("NBA_FM", "NHL_line_pp"))
    any_edge = any(verdicts[c].get("edge_with_f3", False) for c in ("NBA_FM", "NHL_line_pp"))
    any_edge_open = any(verdicts[c].get("edge_opening", False) for c in ("NBA_FM", "NHL_line_pp"))
    overall = "EDGE" if any_edge else ("DEPLOYABLE FIX" if any_deploy else "NO EDGE")
    result = {
        "study": STUDY,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "config": {
            "odds_db": str(ODDS_DB), "odds_db_mode": "read_only_uri",
            "early_hours": EARLY_H, "mid_window_hours": [MID_LO, MID_HI], "close_hours": CLOSE_H,
            "bad_mmdd": list(BAD_MMDD), "min_nbooks_open": 2,
            "seed": SEED, "B_boot": B_BOOT, "taker_rate": TAKER_RATE,
            "kalshi_spread_max": SPREAD_MAX, "roi_lenient_threshold": ROI_LENIENT_THRESHOLD,
            "nba_primary_candidate": "NBA_FM(pts+tpm)",
            "nhl_primary_candidate": "nhl_line_pp(SOG)",
            "folds": {"F1": "test 2024-25 opening, train 2023-24 closing fallback",
                      "F2": "test 2025-26 opening, train 2023-24 closing + 2024-25 opening"},
            "gate_definition": {
                "deployable": "both folds: mean signed CLV>0 and residual-close corr>0 with gid/date cluster CIs>0 and BH q<=0.05; dBrier<0 and dLogLoss<0 vs B1_open with gid/date cluster CIs<0 and BH q<=0.05",
                "edge": "deployable + strict fee-adjusted opening ROI>0 with gid/date cluster CIs>0 and BH q<=0.05 in both folds",
                "edge_with_f3": "edge + positive strict fee-adjusted F3 Dec-2026 real Kalshi ROI"},
        },
        "coverage": coverage,
        "models": contracts_models,
        "folds": folds,
        "extended": extended,
        "f3_dec2026_kalshi": f3,
        "multiplicity": mult,
        "verdicts": {
            "candidates": verdicts,
            "overall": overall,
            "any_deployable_fix": bool(any_deploy),
            "any_edge_opening": bool(any_edge_open),
            "any_edge_with_f3": bool(any_edge),
        },
        "verdict": {"overall": overall, "deployable_fix": bool(any_deploy),
                    "edge_opening": bool(any_edge_open), "edge_with_f3": bool(any_edge)},
        "limitations": [
            "No 2023-24 early opening snapshots for NBA or NHL; F1 is closing-trained transfer.",
            "Early NBA snapshots only pts/tpm; early NHL snapshots only SOG; NBA reb/ast and NHL points F3 rely on closing fallback.",
            "Mid 2-6h coverage is extremely sparse for NBA and zero for NHL.",
            "F3 Dec-2026 real Kalshi NHL strict stream is KXNHLPTS points only, not SOG.",
            "Opening ROI is a research proxy using mean vig-inclusive opening ask plus exact fee.",
        ],
    }
    result = sanitize(result)
    OUT_JSON.write_text(json.dumps(result, indent=2, sort_keys=False))
    write_report(result)
    log(f"wrote {OUT_JSON.name}, {OUT_MD.name}; overall={overall}; elapsed={time.time()-t0:.1f}s")
    verdict = result["verdict"]
    summary = (
        f"## {STUDY} verified summary ({datetime.now(timezone.utc).strftime('%Y-%m-%d')})\n"
        f"1. **Verdict:** **{overall}** (EDGE_opening={verdict['edge_opening']}, EDGE_with_F3={verdict['edge_with_f3']}, DEPLOYABLE_FIX={verdict['deployable_fix']}); read-only odds_hist.db Early>6h/Mid2-6h/Close<1h main-line nbooks_open>=2 panel; F1 2023-24 closing->2024-25 opening, F2 2023-24 closing+2024-25 opening->2025-26 opening; Nov 28-29 excluded, B=1000 gid/date clustered bootstrap, exact Kalshi fee.\n"
        f"2. **Coverage:** valid odds rows={coverage['valid_odds_rows']:,} (early={coverage['early_gt6h_rows']:,}, mid={coverage['mid_2to6h_rows']:,}, close={coverage['close_lt1h_rows']:,}); NBA_FM main F1/F2 rows={coverage['main_line_panel_by_sport_season'].get('basketball_nba|2024-25',{}).get('rows')}/"
        f"{coverage['main_line_panel_by_sport_season'].get('basketball_nba|2025-26',{}).get('rows')}, NHL F1/F2 rows={coverage['main_line_panel_by_sport_season'].get('icehockey_nhl|2024-25',{}).get('rows')}/"
        f"{coverage['main_line_panel_by_sport_season'].get('icehockey_nhl|2025-26',{}).get('rows')}; early sessions only NBA pts/tpm and NHL SOG, no 2023-24 early snapshots; mid same-line NBA sparse, NHL zero.\n"
        f"3. **Primary OOS:** NBA_FM F1/F2 n={folds['NBA_FM']['F1']['eval']['n_rows']}/{folds['NBA_FM']['F2']['eval']['n_rows']} mean signed CLV={folds['NBA_FM']['F1']['eval']['clv']['mean_signed_cents']['estimate']}/{folds['NBA_FM']['F2']['eval']['clv']['mean_signed_cents']['estimate']}c, corr={folds['NBA_FM']['F1']['eval']['clv']['corr_model_move']['estimate']}/{folds['NBA_FM']['F2']['eval']['clv']['corr_model_move']['estimate']}, dBrier={folds['NBA_FM']['F1']['eval']['score_vs_B1_open']['brier_delta']['estimate']}/{folds['NBA_FM']['F2']['eval']['score_vs_B1_open']['brier_delta']['estimate']}; "
        f"NHL_line_pp F1/F2 n={folds['NHL_line_pp']['F1']['eval']['n_rows']}/{folds['NHL_line_pp']['F2']['eval']['n_rows']} mean signed CLV={folds['NHL_line_pp']['F1']['eval']['clv']['mean_signed_cents']['estimate']}/{folds['NHL_line_pp']['F2']['eval']['clv']['mean_signed_cents']['estimate']}c, corr={folds['NHL_line_pp']['F1']['eval']['clv']['corr_model_move']['estimate']}/{folds['NHL_line_pp']['F2']['eval']['clv']['corr_model_move']['estimate']}, dBrier={folds['NHL_line_pp']['F1']['eval']['score_vs_B1_open']['brier_delta']['estimate']}/{folds['NHL_line_pp']['F2']['eval']['score_vs_B1_open']['brier_delta']['estimate']}.\n"
        f"4. **F3 zero-refit real Kalshi Dec-2026:** NBA n={f3_nba.get('n_settled_liquid_dedup')} strict trades={f3_nba.get('n_trade_strict')} strict ROI={verdicts['NBA_FM']['f3_real_kalshi']['trade_strict_roi']} all ROI={verdicts['NBA_FM']['f3_real_kalshi']['all_legs_roi']}; NHL strict points n={f3_nhl.get('n')} strict trades={f3_nhl.get('variants',{}).get('nhl_line_pp',{}).get('n_trade_strict')} strict ROI={verdicts['NHL_line_pp']['f3_real_kalshi']['trade_strict_roi']} all ROI={verdicts['NHL_line_pp']['f3_real_kalshi']['all_legs_roi']}; primary BH family planned={mult['planned_family_size']} finite={mult['finite_family_size']} BH<=0.05={mult['bh_q_le_0_05']} Holm<=0.05={mult['holm_p_le_0_05']}.\n"
        f"5. **Artifacts/hygiene:** `{STEM}.py/.json/.md`; read-only SQLite URI `{ODDS_DB}` only, derived parquet/JSONL read-only, no raw prediction dumps retained, no bets/APIs/secrets/live processes, no git push.\n\n"
    )
    existing = MASTER.read_text() if MASTER.exists() else ""
    if f"## {STUDY} verified summary" not in existing:
        with open(MASTER, "a") as fh:
            fh.write(summary)


if __name__ == "__main__":
    main()
