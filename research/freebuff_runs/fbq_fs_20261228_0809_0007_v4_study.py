#!/usr/bin/env python3
"""FBQ-FS-20261228-0809-0007 v4 — NHL goalie-pull timing: real Kalshi player-points
panel, coach-vs-ask calibration on real Kalshi totals, and empty-net channel audit.

Research only. Derived files only. No DBs, no network, no live code, no bets.
All data <= 2026-12-26. Outputs written to AGENT37_OUTPUT_DIR (or local WORK).
"""
from __future__ import annotations

import glob
import importlib.util
import json
import os
import pickle
import re
import warnings
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy import stats

warnings.filterwarnings("ignore")

ROOT = "/workspace/master-betting"
RUNS = ROOT + "/research/freebuff_runs"
IN_DIR = os.environ.get("AGENT37_INPUT_DIR", RUNS + "/fbq_fs_20261228_0809_0007_v4_work/bundle")
if not os.path.exists(IN_DIR + "/maker_fill_simulator.py") and os.path.exists(IN_DIR + "/bundle/maker_fill_simulator.py"):
    IN_DIR = IN_DIR + "/bundle"
OUT_DIR = os.environ.get("AGENT37_OUTPUT_DIR", RUNS + "/fbq_fs_20261228_0809_0007_v4_work")
os.makedirs(OUT_DIR, exist_ok=True)

MAX_DATE = "2026-12-26"
FIT_END = "2025-06-30"
OOS_START = "2025-10-01"
KALSHI_SPLIT = "2026-12-14"
ET = ZoneInfo("America/New_York")

_spec = importlib.util.spec_from_file_location("maker_fill_simulator", IN_DIR + "/maker_fill_simulator.py")
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

LEDGER = []
BH = []


def led(family, split, metric, n, estimate=None, p=None, note=""):
    row = {
        "family": family, "split": split, "metric": metric,
        "n": int(n) if n is not None and np.isfinite(n) else None,
        "estimate": float(estimate) if estimate is not None and np.isfinite(estimate) else None,
        "p": float(p) if p is not None and np.isfinite(p) else None,
        "note": note,
    }
    LEDGER.append(row)
    if p is not None and np.isfinite(p):
        BH.append(row)


def jval(x):
    if x is None:
        return None
    if isinstance(x, (np.bool_, bool)):
        return bool(x)
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating, float)):
        return None if not np.isfinite(x) else float(x)
    if isinstance(x, dict):
        return {str(k): jval(v) for k, v in x.items()}
    if isinstance(x, (list, tuple, np.ndarray)):
        return [jval(v) for v in x]
    if isinstance(x, pd.Timestamp):
        return str(x)
    return x


def corr_test(x, y):
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    m = np.isfinite(x) & np.isfinite(y)
    if m.sum() < 30:
        return {"n": int(m.sum()), "r": None, "p": None}
    r, p = stats.pearsonr(x[m], y[m])
    return {"n": int(m.sum()), "r": float(r), "p": float(p)}


def two_sided_p(draws):
    d = np.asarray(draws, float)
    d = d[np.isfinite(d)]
    if len(d) == 0:
        return None
    lo = (np.sum(d <= 0.0) + 1.0) / (len(d) + 1.0)
    hi = (np.sum(d >= 0.0) + 1.0) / (len(d) + 1.0)
    return float(min(1.0, 2.0 * min(lo, hi)))


def boot_sums(num, den, cluster_col, df, B=1000, seed=0):
    num = np.asarray(num, float)
    den = np.asarray(den, float)
    codes, uniq = pd.factorize(df[cluster_col].astype(str), sort=False)
    C = len(uniq)
    if C < 2:
        return {"point": None, "ci": [None, None], "p": None, "n_clusters": int(C)}
    N = np.bincount(codes, weights=den, minlength=C)
    Y = np.bincount(codes, weights=num, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    nb = N[idx].sum(1)
    yb = Y[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        r = np.where(nb > 0, yb / nb, np.nan)
    point = float(num.sum() / den.sum()) if den.sum() > 0 else None
    ci = [float(np.nanpercentile(r, 2.5)), float(np.nanpercentile(r, 97.5))] if np.isfinite(r).sum() > 1 else [None, None]
    return {"point": point, "ci": ci, "p": two_sided_p(r), "n_clusters": int(C)}


def boot_ratio_diff(numA, denA, numB, denB, cluster_col, df, B=1000, seed=0):
    numA, denA = np.asarray(numA, float), np.asarray(denA, float)
    numB, denB = np.asarray(numB, float), np.asarray(denB, float)
    codes, uniq = pd.factorize(df[cluster_col].astype(str), sort=False)
    C = len(uniq)
    if C < 2:
        return {"point": None, "ci": [None, None], "p": None, "n_clusters": int(C)}

    def sums(num, den):
        return np.bincount(codes, weights=den, minlength=C), np.bincount(codes, weights=num, minlength=C)

    NA, YA = sums(numA, denA)
    NB, YB = sums(numB, denB)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    na_b, ya_b = NA[idx].sum(1), YA[idx].sum(1)
    nb_b, yb_b = NB[idx].sum(1), YB[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        diff = np.where(na_b > 0, ya_b / na_b, np.nan) - np.where(nb_b > 0, yb_b / nb_b, np.nan)
    point = float(numA.sum() / denA.sum() - numB.sum() / denB.sum()) if denA.sum() > 0 and denB.sum() > 0 else None
    ci = [float(np.nanpercentile(diff, 2.5)), float(np.nanpercentile(diff, 97.5))] if np.isfinite(diff).sum() > 1 else [None, None]
    return {"point": point, "ci": ci, "p": two_sided_p(diff), "n_clusters": int(C)}


def boot_mean_diff(a, b, cluster_col, df, B=1000, seed=0):
    d = np.asarray(a, float) - np.asarray(b, float)
    m = np.isfinite(d)
    codes, uniq = pd.factorize(df.loc[m, cluster_col].astype(str), sort=False)
    C = len(uniq)
    if C < 2:
        return {"point": None, "ci": [None, None], "p": None}
    S = np.bincount(codes, weights=d[m], minlength=C)
    N = np.bincount(codes, weights=np.ones(m.sum()), minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    nb = N[idx].sum(1)
    sb = S[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        r = sb / nb
    return {"point": float(d[m].mean()),
            "ci": [float(np.nanpercentile(r, 2.5)), float(np.nanpercentile(r, 97.5))],
            "p": two_sided_p(r)}


def ols_cluster(y, X, cluster):
    y = np.asarray(y, float)
    X = np.asarray(X, float)
    m = np.isfinite(y) & np.all(np.isfinite(X), axis=1)
    y, X, cluster = y[m], X[m], np.asarray(cluster)[m]
    n, k = X.shape
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    XtX_inv = np.linalg.pinv(X.T @ X)
    codes, uniq = pd.factorize(pd.Series(cluster).astype(str), sort=False)
    C = len(uniq)
    meat = np.zeros((k, k))
    for g in range(C):
        mm = codes == g
        s = X[mm].T @ resid[mm]
        meat += np.outer(s, s)
    scale = (C / (C - 1)) * ((n - 1) / max(n - k, 1)) if C > 1 else 1.0
    V = XtX_inv @ meat @ XtX_inv * scale
    se = np.sqrt(np.clip(np.diag(V), 0, None))
    with np.errstate(divide="ignore", invalid="ignore"):
        t = beta / np.where(se > 0, se, np.nan)
    p = 2 * stats.t.sf(np.abs(t), df=max(C - 1, 1))
    pred = X @ beta
    r2 = 1 - ((y - pred) ** 2).sum() / ((y - y.mean()) ** 2).sum() if len(y) else np.nan
    return {"beta": beta.tolist(), "se": se.tolist(), "t": t.tolist(),
            "p": p.tolist(), "r2": float(r2), "n": int(n), "n_clusters": int(C)}


def fit_logit(X, y, l2=1e-6, maxit=80):
    beta = np.zeros(X.shape[1])
    for _ in range(maxit):
        eta = np.clip(X @ beta, -30, 30)
        p = 1.0 / (1.0 + np.exp(-eta))
        g = X.T @ (y - p) - l2 * beta
        W = p * (1.0 - p)
        H = X.T @ (X * W[:, None]) + l2 * np.eye(X.shape[1])
        try:
            step = np.linalg.solve(H, g)
        except np.linalg.LinAlgError:
            break
        beta += step
        if np.max(np.abs(step)) < 1e-9:
            break
    return beta


def pred_logit(X, beta):
    return 1.0 / (1.0 + np.exp(-np.clip(X @ beta, -30, 30)))


def brier(y, p):
    return float(np.mean((y - np.asarray(p, float)) ** 2))


def logloss(y, p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def ece10(y, p):
    y, p = np.asarray(y, float), np.asarray(p, float)
    bins = np.clip((p * 10).astype(int), 0, 9)
    return float(sum((bins == b).mean() * abs(y[bins == b].mean() - p[bins == b].mean())
                    for b in range(10) if (bins == b).any()))


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def taker_fee(ask):
    return np.ceil(0.07 * np.asarray(ask, float) * (1 - np.asarray(ask, float)) * 100 - 1e-12) / 100.0


def taker_feval(df, lo=None, hi=None, cluster="slate_date", seed=900):
    if lo is not None:
        df = df[(df["ask"] >= lo) & (df["ask"] < hi)]
    if len(df) == 0:
        return {"n": 0}
    ask = df["ask"].to_numpy(float)
    fee = taker_fee(ask)
    cost = ask + fee
    hit = df["hit"].to_numpy(float)
    profit = hit - cost
    bg = boot_sums(profit, cost, cluster, df, seed=seed)
    bd = boot_sums(profit, cost, "gid", df, seed=seed + 1)
    return {
        "n": int(len(df)),
        "mean_ask": float(ask.mean()),
        "hit": float(hit.mean()),
        "realized_minus_ask": float((hit - ask).mean()),
        "roi_taker_fee": float(profit.sum() / cost.sum()),
        "roi_ci_date": bg["ci"],
        "roi_p_date": bg["p"],
        "roi_ci_game": bd["ci"],
        "roi_p_game": bd["p"],
    }


def walkforward_logit(y, p_mkt, zcols, split, cluster, seed=0):
    """Fit [1,logit(mkt)] and [+zcols] on fit, evaluate on oos; raw mkt also evaluated."""
    y = np.asarray(y, float)
    p_mkt = np.asarray(p_mkt, float)
    zcols = np.asarray(zcols, float)
    split = np.asarray(split)
    ok = np.isfinite(y) & np.isfinite(p_mkt) & np.all(np.isfinite(zcols), axis=1)
    y, p_mkt, zcols, split, cluster = y[ok], p_mkt[ok], zcols[ok], split[ok], np.asarray(cluster)[ok]
    fit, oos = split == "fit", split == "oos"
    if fit.sum() < 50 or oos.sum() < 50:
        return {"n_fit": int(fit.sum()), "n_oos": int(oos.sum()), "error": "insufficient"}
    X0 = np.column_stack([np.ones(len(y)), logit(p_mkt)])
    X1 = np.column_stack([X0, zcols])
    b0 = fit_logit(X0[fit], y[fit])
    b1 = fit_logit(X1[fit], y[fit])
    p0, p1 = pred_logit(X0, b0), pred_logit(X1, b1)
    sub = pd.DataFrame({"cluster": cluster[oos], "date": cluster[oos]}).reset_index(drop=True)
    delta = boot_mean_diff((p1[oos] - y[oos]) ** 2, (p0[oos] - y[oos]) ** 2, "cluster", sub, seed=seed)
    delta_mkt = boot_mean_diff((p1[oos] - y[oos]) ** 2, (p_mkt[oos] - y[oos]) ** 2, "cluster", sub, seed=seed + 1)
    return {
        "n_fit": int(fit.sum()), "n_oos": int(oos.sum()),
        "fit_market": {"brier": brier(y[fit], p_mkt[fit]), "logloss": logloss(y[fit], p_mkt[fit]), "ece10": ece10(y[fit], p_mkt[fit])},
        "oos_market": {"brier": brier(y[oos], p_mkt[oos]), "logloss": logloss(y[oos], p_mkt[oos]), "ece10": ece10(y[oos], p_mkt[oos])},
        "oos_base_logit": {"brier": brier(y[oos], p0[oos]), "logloss": logloss(y[oos], p0[oos]), "ece10": ece10(y[oos], p0[oos])},
        "oos_aug_logit": {"brier": brier(y[oos], p1[oos]), "logloss": logloss(y[oos], p1[oos]), "ece10": ece10(y[oos], p1[oos])},
        "oos_delta_brier_aug_minus_base": delta,
        "oos_delta_brier_aug_minus_market": delta_mkt,
        "aug_betas": b1.tolist(),
    }


# ---------------------------------------------------------------------------
# Load inputs + strict audit
# ---------------------------------------------------------------------------
print("loading inputs from", IN_DIR, flush=True)
pbp = pd.read_parquet(IN_DIR + "/pbp_team_games.parquet")
priors_raw = pd.read_parquet(IN_DIR + "/coach_priors.parquet")
box = pd.read_csv(IN_DIR + "/nhl_box_finals.csv")
ct = json.load(open(IN_DIR + "/coach_timeline.json"))["entries"]
res_rows = [json.loads(l) for l in open(IN_DIR + "/results.jsonl")]
kres = {r["ticker"]: str(r.get("result")) for r in res_rows if str(r.get("ticker", "")).startswith("KXNHL")}
snap_tot = pd.read_parquet(IN_DIR + "/f3_nhl_snapshots.parquet")
pts_q = pd.read_parquet(IN_DIR + "/f3_nhl_pts.parquet")

assert pd.to_datetime(pbp["date"]).max() <= pd.Timestamp(MAX_DATE)
assert pd.to_datetime(priors_raw["date"]).max() <= pd.Timestamp(MAX_DATE)
assert pd.to_datetime(box["slate_date"]).max() <= pd.Timestamp(MAX_DATE)
assert pd.to_datetime(snap_tot["slate_date"]).max() <= pd.Timestamp(MAX_DATE)
assert pd.to_datetime(pts_q.loc[pts_q["slate_date_et"] <= MAX_DATE, "slate_date_et"]).max() <= pd.Timestamp(MAX_DATE)
assert (snap_tot["slate_date"].astype(str) == pd.to_datetime(snap_tot["game_start_utc"], utc=True).dt.tz_convert(ET).dt.strftime("%Y-%m-%d")).all()

et_match = 0
et_total = 0
bx_pts = {}
for p in sorted(glob.glob(IN_DIR + "/nhl_box/*.json")):
    j = json.load(open(p))
    et_date = pd.to_datetime(j["startTimeUTC"], utc=True).tz_convert(ET).strftime("%Y-%m-%d")
    assert et_date <= MAX_DATE, (p, et_date)
    et_total += 1
    et_match += int(j["gameDate"] == et_date)
    pbg = j["playerByGameStats"]
    for tm in ["awayTeam", "homeTeam"]:
        for grp in ["forwards", "defense", "goalies"]:
            for pl in pbg.get(tm, {}).get(grp, []) or []:
                ln = re.findall(r"[a-z]+", str(pl["name"]["default"]).lower())[-1]
                bx_pts[(et_date, int(j["id"]), ln)] = int(pl.get("points", 0))

TEAM_MAP = {"WAS": "WSH", "WIN": "WPG", "LA": "LAK", "NJ": "NJD", "SJ": "SJS", "TB": "TBL"}
box["away_k"] = box["away"].replace({"LAK": "LA", "NJD": "NJ", "SJS": "SJ", "TBL": "TB"})
box["home_k"] = box["home"].replace({"LAK": "LA", "NJD": "NJ", "SJS": "SJ", "TBL": "TB"})
box["game_code"] = box["away_k"] + box["home_k"]
gk = box.set_index(["slate_date", "game_code"])
assert gk.index.is_unique

priors = priors_raw.drop_duplicates(["gid", "team"]).copy()
for c in ["coach_rate", "coach_pull_time", "coach_en_against", "coach_league_rate", "coach_league_time", "coach_league_en"]:
    priors[c] = pd.to_numeric(priors[c], errors="coerce")
priors["d_rate"] = priors["coach_rate"] - priors["coach_league_rate"]
priors["d_time"] = priors["coach_pull_time"] - priors["coach_league_time"]
priors["d_en"] = priors["coach_en_against"] - priors["coach_league_en"]
priors["coach_agg_index"] = priors["d_rate"] - priors["d_time"] / 300.0
priors["date_s"] = priors["date"].astype(str)

fit_prior = priors[priors["date_s"] <= FIT_END]
qedges_own = np.quantile(fit_prior["coach_agg_index"].dropna(), [0.25, 0.5, 0.75]).tolist()
qedges_rate = np.quantile(fit_prior["d_rate"].dropna(), [0.25, 0.5, 0.75]).tolist()
qedges_time = np.quantile(fit_prior["d_time"].dropna(), [0.25, 0.5, 0.75]).tolist()

p_sorted = priors.sort_values("date_s")
coach_latest = p_sorted.groupby("coach_group").tail(1).set_index("coach_group")
team_latest = p_sorted.groupby("team").tail(1).set_index("team")
exact_prior = priors.set_index(["gid", "team"])


def coach_for(team, date):
    for e in ct:
        if e["team"] == team and e["start"] <= date <= e["end"]:
            return e["coach"]
    return None


COLS = ["coach_agg_index", "d_rate", "d_time", "d_en"]


def game_coach(gid, team, date):
    v = exact_prior.loc[(gid, team), COLS] if (gid, team) in exact_prior.index else None
    coach = coach_for(team, date)
    if v is not None and pd.notna(v["coach_agg_index"]):
        return pd.Series({c: v[c] for c in COLS} | {"coach": coach, "source": "exact_prior"})
    if coach in coach_latest.index:
        v = coach_latest.loc[coach, COLS]
        if pd.notna(v["coach_agg_index"]):
            return pd.Series({c: v[c] for c in COLS} | {"coach": coach, "source": "coach_latest"})
    if team in team_latest.index:
        v = team_latest.loc[team, COLS]
        if pd.notna(v["coach_agg_index"]):
            return pd.Series({c: v[c] for c in COLS} | {"coach": coach, "source": "team_latest"})
    return pd.Series({c: np.nan for c in COLS} | {"coach": coach, "source": "none"})


gcache = {}
for _, r in box.iterrows():
    gdate, gid = str(r["slate_date"]), int(r["gid"])
    for tm in [r["away"], r["home"]]:
        gcache[(gid, tm)] = game_coach(gid, tm, gdate)

audit = {
    "max_date": MAX_DATE,
    "et_box_agreement": float(et_match / et_total),
    "n_box_files": int(et_total),
    "pbp_rows": int(len(pbp)),
    "priors_unique_rows": int(len(priors)),
    "priors_dedup_factor": float(len(priors_raw) / len(priors)),
    "snap_tot_rows": int(len(snap_tot)),
    "snap_tot_dates": int(snap_tot["slate_date"].nunique()),
    "snap_tot_slate_date_et_100pct": True,
    "pts_quote_rows": int(len(pts_q)),
    "pts_quote_dates": int(pts_q["slate_date_et"].nunique()),
    "pts_quote_date_range": [str(pts_q["slate_date_et"].min()), str(pts_q["slate_date_et"].max())],
    "coach_fit_quartile_edges": {"agg": qedges_own, "rate": qedges_rate, "time": qedges_time},
}

# ---------------------------------------------------------------------------
# A. Real Kalshi KXNHLPTS player-points panel
# ---------------------------------------------------------------------------
print("building KXNHLPTS panel", flush=True)
pq = pts_q[(pts_q["slate_date_et"] <= MAX_DATE) &
           (pts_q["minutes_to_tip"] > 0) & (pts_q["ask"] > pts_q["bid"]) &
           (pts_q["bid"] > 0) & (pts_q["ask"] < 1) &
           ((pts_q["ask"] - pts_q["bid"]) <= 0.0501)].copy()
pq["ts"] = pd.to_datetime(pq["snapshot_ts_utc"], utc=True)
pq["spread"] = pq["ask"] - pq["bid"]
pq["slate_date"] = pq["slate_date_et"].astype(str)


def last_name(s):
    return re.findall(r"[a-z]+", str(s).lower())[-1]


def event_key(ticker):
    ev = ticker.split("-")[1]
    dt = pd.to_datetime(ev[:7], format="%y%b%d", errors="coerce")
    if pd.isna(dt):
        return None, None
    return dt.strftime("%Y-%m-%d"), ev[7:]


ev_list = [event_key(t) for t in pq["ticker"].unique()]
ev_map = dict(zip(pq["ticker"].unique(), ev_list))
pq["ed"] = pq["ticker"].map(lambda t: ev_map[t][0])
pq["gcode"] = pq["ticker"].map(lambda t: ev_map[t][1])
ek = pd.Series(list(zip(pq["ed"], pq["gcode"])))
pq["gid"] = ek.map(gk["gid"]).values
pq["home"] = ek.map(gk["home"]).values
pq["away"] = ek.map(gk["away"]).values
pq["ln"] = pq["player"].map(last_name)
pts_keys = pd.Series(list(zip(pq["ed"], pq["gid"].fillna(-1).astype(int), pq["ln"])))
pq["pts"] = pts_keys.map(bx_pts).values

# latest quote per ticker-side
clp = (pq.sort_values(["ticker", "side", "minutes_to_tip", "ts"])
       .drop_duplicates(["ticker", "side"], keep="first").copy())
clp = clp[clp["pts"].notna()].copy()
clp["pts"] = clp["pts"].astype(int)
clp["hit"] = np.where(clp["side"] == "yes", (clp["pts"] > clp["line"]).astype(int),
                      (clp["pts"] <= clp["line"]).astype(int))
clp["res_j"] = clp["ticker"].map(kres).fillna("")
known = clp[clp["res_j"].isin(["yes", "no"])].copy()
label_ok = known["hit"] == (known["res_j"] == known["side"]).astype(int)
agree = float(label_ok.mean())

audit["kalshi_pts"] = {
    "valid_quote_rows": int(len(pq)),
    "matched_ticker_sides": int(len(clp)),
    "tickers": int(clp["ticker"].nunique()),
    "games": int(clp["gid"].nunique()),
    "dates": int(clp["slate_date"].nunique()),
    "date_range": [str(clp["slate_date"].min()), str(clp["slate_date"].max())],
    "box_match_rate": float(clp["pts"].notna().mean()),
    "results_label_agreement": agree,
    "results_label_agreement_n": int(len(known)),
    "results_label_disagreements": int((~label_ok).sum()),
    "lines": clp.drop_duplicates("ticker")["line"].value_counts().to_dict(),
    "minutes_to_tip_median": float(clp["minutes_to_tip"].median()),
}

# attach coach own/opp
clp["team_n"] = clp["team"].replace(TEAM_MAP)
coach_cols = []
for _, r in clp.iterrows():
    gid, tm, opp = int(r["gid"]), r["team_n"], (r["away"] if r["team_n"] == r["home"] else r["home"])
    co = gcache.get((gid, tm))
    cop = gcache.get((gid, opp))
    row = {}
    for c in COLS:
        row["own_" + c] = co[c] if co is not None else np.nan
        row["opp_" + c] = cop[c] if cop is not None else np.nan
    row["own_coach"] = co["coach"] if co is not None else None
    row["opp_coach"] = cop["coach"] if cop is not None else None
    coach_cols.append(row)
cc = pd.DataFrame(coach_cols, index=clp.index)
clp = pd.concat([clp, cc], axis=1)
for c in COLS:
    clp["own_q_" + c] = np.searchsorted(qedges_own if c == "coach_agg_index" else
                                         (qedges_rate if c == "d_rate" else qedges_time),
                                         clp["own_" + c].values, side="right") + 1
    clp.loc[clp["own_" + c].isna(), "own_q_" + c] = -1

clp["split"] = np.where(clp["slate_date"] <= KALSHI_SPLIT, "fit", "oos")

A = {"coverage": audit["kalshi_pts"]}
A["baseline"] = {}
for nm, sub in [("all", clp), ("yes", clp[clp["side"] == "yes"]), ("no", clp[clp["side"] == "no"])]:
    A["baseline"][nm] = taker_feval(sub, seed=1001)
    led("kalshi_pts_baseline", nm, "roi_taker", len(sub), A["baseline"][nm]["roi_taker_fee"], A["baseline"][nm]["roi_p_date"])
for ln in sorted(clp["line"].unique()):
    s = clp[clp["line"] == ln]
    A["baseline"][f"line_{ln}"] = taker_feval(s, seed=1002)
    led("kalshi_pts_baseline", f"line_{ln}", "roi_taker", len(s), A["baseline"][f"line_{ln}"]["roi_taker_fee"], A["baseline"][f"line_{ln}"]["roi_p_date"])
for sd in ["yes", "no"]:
    for lo, hi, tag in [(0.85, 0.95, "85_95"), (0.90, 0.96, "90_95"), (0.80, 0.95, "80_95")]:
        s = clp[(clp["side"] == sd) & (clp["ask"] >= lo) & (clp["ask"] < hi)]
        if len(s) < 20:
            continue
        r = taker_feval(s, seed=1003)
        A["baseline"][f"{sd}_{tag}"] = r
        led("kalshi_pts_band", f"{sd}_{tag}", "roi_taker", len(s), r["roi_taker_fee"], r["roi_p_date"])

# pregame-defined near-line + adjacent lines per (gid, player)
tix = clp[clp["side"] == "yes"].copy()
tix["dist50"] = (tix["ask"] - 0.50).abs()
near = (tix.sort_values(["gid", "player", "dist50", "ts"])
        .drop_duplicates(["gid", "player"], keep="first")[["gid", "player", "line"]].rename(columns={"line": "thr"}))
near["offset"] = 0
parts = [near]
for off in [-1, 1]:
    x = near.copy()
    x["thr"] = x["thr"] + off
    x["offset"] = off
    parts.append(x)
near_all = pd.concat(parts, ignore_index=True)
nl = clp.merge(near_all, left_on=["gid", "player", "line"], right_on=["gid", "player", "thr"], how="inner")
A["near_line"] = {}
for off in [-1, 0, 1]:
    for sd in ["yes", "no"]:
        s = nl[(nl["offset"] == off) & (nl["side"] == sd)]
        r = taker_feval(s, seed=1010 + off)
        A["near_line"][f"offset_{off}_{sd}"] = r
        led("kalshi_pts_nearline", f"offset_{off}_{sd}", "roi_taker", len(s), r["roi_taker_fee"], r["roi_p_date"])

# outcome-defined near-miss descriptive (selection on realized pts -> NOT tradable)
yonly = clp[clp["side"] == "yes"].copy()
yonly["k"] = np.floor(yonly["line"]).astype(int)
A["near_miss_outcome_descriptive"] = {
    "yes_just_miss_n": int((yonly["pts"] == yonly["k"]).sum()),
    "yes_just_miss_mean_ask": float(yonly.loc[yonly["pts"] == yonly["k"], "ask"].mean()),
    "yes_just_hit_n": int((yonly["pts"] == yonly["k"] + 1).sum()),
    "yes_just_hit_mean_ask": float(yonly.loc[yonly["pts"] == yonly["k"] + 1, "ask"].mean()),
    "note": "Selected on realized points; descriptive only, not tradable.",
}

# coach effect on player points (real Kalshi ask) — YES side only to avoid
# yes/no symmetry artifacts in hit-rate and calibration tests.
yp = clp[clp["side"] == "yes"].copy()
yp["hit_yes"] = (yp["pts"] > yp["line"]).astype(int)
yp["mid_yes"] = (yp["bid"] + yp["ask"]) / 2.0
A["coach"] = {"yes_side_n": int(len(yp))}
for c in COLS:
    for side in ["own", "opp"]:
        ct1 = corr_test(yp[side + "_" + c], yp["pts"])
        ct2 = corr_test(yp[side + "_" + c], yp["hit_yes"])
        A["coach"][f"corr_{side}_{c}_pts"] = ct1
        A["coach"][f"corr_{side}_{c}_hit_yes"] = ct2
        led("kalshi_pts_coach", f"corr_{side}_{c}_pts", "pearson_r", ct1["n"], ct1["r"], ct1["p"])
        led("kalshi_pts_coach", f"corr_{side}_{c}_hit_yes", "pearson_r", ct2["n"], ct2["r"], ct2["p"])
for c in COLS:
    qcol = "own_q_" + c
    hi = yp[yp[qcol] == 4]
    lo = yp[yp[qcol] == 1]
    if len(hi) and len(lo):
        comb = pd.concat([hi, lo])
        ih = (comb[qcol] == 4).astype(float).values
        il = (comb[qcol] == 1).astype(float).values
        bmd = boot_ratio_diff(comb["hit_yes"].values * ih, ih,
                              comb["hit_yes"].values * il, il, "slate_date", comb, seed=1030)
        A["coach"][f"q4_minus_q1_hit_{c}"] = {"q4_n": len(hi), "q1_n": len(lo), "q4_hit": float(hi["hit_yes"].mean()),
                                               "q1_hit": float(lo["hit_yes"].mean()), "diff": bmd}
        led("kalshi_pts_coach", c, "q4_minus_q1_hit", len(hi) + len(lo), bmd["point"], bmd["p"])
        ask = comb["ask"].values
        cost = ask + taker_fee(ask)
        profit = comb["hit_yes"].values - cost
        brd = boot_ratio_diff(profit * ih, cost * ih, profit * il, cost * il, "slate_date", comb, seed=1031)
        A["coach"][f"q4_minus_q1_roi_{c}"] = brd
        led("kalshi_pts_coach", c, "q4_minus_q1_roi_taker", len(comb), brd["point"], brd["p"])

cvalid = yp.dropna(subset=["own_coach_agg_index", "opp_coach_agg_index"]).copy()
mu = cvalid["own_coach_agg_index"].mean()
sd = cvalid["own_coach_agg_index"].std()
cvalid["z_own"] = (cvalid["own_coach_agg_index"] - mu) / (sd if sd > 0 else 1.0)
vo = cvalid["opp_coach_agg_index"]
cvalid["z_opp"] = (vo - vo.mean()) / (vo.std() if vo.std() > 0 else 1.0)
for c in ["d_rate", "d_time", "d_en"]:
    vv = cvalid["own_" + c]
    cvalid["z_own_" + c] = (vv - vv.mean()) / (vv.std() if vv.std() > 0 else 1.0)
wf = walkforward_logit(cvalid["hit_yes"].values, cvalid["mid_yes"].values,
                       cvalid[["z_own", "z_opp"]].values,
                       cvalid["split"].values, cvalid["slate_date"].values, seed=1040)
A["coach"]["logistic_vs_kalshi_ask"] = wf
wf2 = walkforward_logit(cvalid["hit_yes"].values, cvalid["mid_yes"].values,
                        cvalid[["z_own_d_rate", "z_own_d_time", "z_own_d_en"]].values,
                        cvalid["split"].values, cvalid["slate_date"].values, seed=1041)
A["coach"]["logistic_vs_kalshi_ask_decomposed"] = wf2
if "error" not in wf:
    led("kalshi_pts_calibration", "oos", "ask_mid_brier", wf["n_oos"], wf["oos_market"]["brier"], None)
    led("kalshi_pts_calibration", "oos", "delta_brier_aug_minus_base", wf["n_oos"],
        wf["oos_delta_brier_aug_minus_base"]["point"], wf["oos_delta_brier_aug_minus_base"]["p"])
    led("kalshi_pts_calibration", "oos", "delta_brier_aug_minus_market", wf["n_oos"],
        wf["oos_delta_brier_aug_minus_market"]["point"], wf["oos_delta_brier_aug_minus_market"]["p"])
if "error" not in wf2:
    led("kalshi_pts_calibration", "oos", "delta_brier_decomp_minus_base", wf2["n_oos"],
        wf2["oos_delta_brier_aug_minus_base"]["point"], wf2["oos_delta_brier_aug_minus_base"]["p"])
    led("kalshi_pts_calibration", "oos", "delta_brier_decomp_minus_market", wf2["n_oos"],
        wf2["oos_delta_brier_aug_minus_market"]["point"], wf2["oos_delta_brier_aug_minus_market"]["p"])

# ---------------------------------------------------------------------------
# B. KXNHLTOTAL real Kalshi panel: walk-forward coach-vs-ask calibration
# ---------------------------------------------------------------------------
print("building KXNHLTOTAL calibration", flush=True)
t = snap_tot[snap_tot["series"] == "KXNHLTOTAL"].copy()
ext = t["ticker"].str.extract(r"KXNHLTOTAL-(\d{2}[A-Z]{3}\d{2})([A-Z]+)-(\d+)$")
t["gdate"], t["teams"], t["thr"] = ext[0], ext[1], ext[2].astype(int)
t["slate_date"] = t["slate_date"].astype(str)
keys = pd.Series(list(zip(t["slate_date"], t["teams"])))
t["total"] = keys.map(gk["total"]).values
t["gid"] = keys.map(gk["gid"]).values
t["away"] = keys.map(gk["away"]).values
t["home"] = keys.map(gk["home"]).values
assert t["total"].notna().all()
t["hit_yes"] = (t["total"] >= t["thr"]).astype(int)
t["hit"] = np.where(t["side"] == "yes", t["hit_yes"], 1 - t["hit_yes"]).astype(int)
t["spread"] = t["ask"] - t["bid"]
t["ts"] = pd.to_datetime(t["snapshot_id"].str.replace("Z", "+00:00", regex=False), utc=True)
valid_t = t[(t["bid"] > 0) & (t["ask"] < 1) & (t["ask"] > t["bid"]) & (t["spread"] <= 0.0501)].copy()
clt = (valid_t.sort_values(["ticker", "side", "minutes_to_tip", "ts"])
       .drop_duplicates(["ticker", "side"], keep="first").copy())
clt["mid"] = (clt["bid"] + clt["ask"]) / 2.0
clt["split"] = np.where(clt["slate_date"] <= KALSHI_SPLIT, "fit", "oos")

bg_rows = []
for _, r in box[box["gid"].isin(clt["gid"].unique())].iterrows():
    gid, gd = int(r["gid"]), str(r["slate_date"])
    ch, ca = gcache.get((gid, r["home"])), gcache.get((gid, r["away"]))
    bg_rows.append({"gid": gid, "home_agg": ch["coach_agg_index"] if ch is not None else np.nan,
                    "away_agg": ca["coach_agg_index"] if ca is not None else np.nan,
                    "home_rate": ch["d_rate"] if ch is not None else np.nan,
                    "away_rate": ca["d_rate"] if ca is not None else np.nan,
                    "home_time": ch["d_time"] if ch is not None else np.nan,
                    "away_time": ca["d_time"] if ca is not None else np.nan,
                    "home_en": ch["d_en"] if ch is not None else np.nan,
                    "away_en": ca["d_en"] if ca is not None else np.nan})
bg = pd.DataFrame(bg_rows)
bg["sum_agg"] = bg["home_agg"] + bg["away_agg"]
bg["diff_agg"] = bg["home_agg"] - bg["away_agg"]
bg["sum_rate"] = bg["home_rate"] + bg["away_rate"]
bg["sum_time"] = bg["home_time"] + bg["away_time"]
bg["sum_en"] = bg["home_en"] + bg["away_en"]
bg["diff_en"] = bg["home_en"] - bg["away_en"]
clt = clt.merge(bg.drop(columns=["sum_en", "diff_en"]), on="gid", how="left")
clt["sum_en"] = clt["home_en"] + clt["away_en"]
clt["diff_en"] = clt["home_en"] - clt["away_en"]
side_sign = np.where(clt["side"] == "yes", 1.0, -1.0)
for col, tag in [("sum_agg", "sum_agg"), ("diff_agg", "diff_agg"),
                 ("sum_rate", "sum_rate"), ("sum_time", "sum_time"),
                 ("sum_en", "sum_en"), ("diff_en", "diff_en")]:
    v = clt[col]
    clt["z_" + tag] = side_sign * ((v - v.mean()) / (v.std() if v.std() > 0 else 1.0)).values

B = {"coverage": {"rows": int(len(valid_t)), "closing_legs": int(len(clt)),
                  "games": int(clt["gid"].nunique()), "dates": int(clt["slate_date"].nunique()),
                  "fit_dates": int(clt.loc[clt["split"] == "fit", "slate_date"].nunique()),
                  "oos_dates": int(clt.loc[clt["split"] == "oos", "slate_date"].nunique()),
                  "coach_coverage": float(clt["sum_agg"].notna().mean())}}
B["calibration"] = {}
for nm, zc in [("agg", ["z_sum_agg", "z_diff_agg"]), ("rate", ["z_sum_rate"]),
               ("time", ["z_sum_time"]), ("en", ["z_sum_en", "z_diff_en"])]:
    w = walkforward_logit(clt["hit"].values, clt["mid"].values,
                          clt[zc].values, clt["split"].values, clt["slate_date"].values, seed=1100)
    B["calibration"][nm] = w
    if "error" not in w:
        led("kalshi_totals_calibration", "oos", f"ask_mid_brier_{nm}", w["n_oos"], w["oos_market"]["brier"], None)
        led("kalshi_totals_calibration", "oos", f"delta_brier_aug_minus_base_{nm}", w["n_oos"],
            w["oos_delta_brier_aug_minus_base"]["point"], w["oos_delta_brier_aug_minus_base"]["p"])
        led("kalshi_totals_calibration", "oos", f"delta_brier_aug_minus_market_{nm}", w["n_oos"],
            w["oos_delta_brier_aug_minus_market"]["point"], w["oos_delta_brier_aug_minus_market"]["p"])

# near-line x coach quartile (fit-derived edges)
cq = np.searchsorted(qedges_own, bg["sum_agg"].dropna(), side="right") + 1
bg["sum_q"] = -1
bg.loc[bg["sum_agg"].dropna().index, "sum_q"] = np.asarray(cq)
clt = clt.merge(bg[["gid", "sum_q"]], on="gid", how="left")
yest = clt[clt["side"] == "yes"].copy()
yest["dist50"] = (yest["ask"] - 0.50).abs()
nt = (yest.sort_values(["gid", "dist50", "ts"]).drop_duplicates(["gid"], keep="first")[["gid", "thr"]].rename(columns={"thr": "thr0"}))
nt["offset"] = 0
parts = [nt]
for off in [-1, 1]:
    x = nt.copy()
    x["thr0"] = x["thr0"] + off
    x["offset"] = off
    parts.append(x)
nt_all = pd.concat(parts, ignore_index=True)
nlt = clt.merge(nt_all, left_on=["gid", "thr"], right_on=["gid", "thr0"], how="inner")
B["nearline_x_coach"] = {}
for off in [-1, 0, 1]:
    for q in [1, 2, 3, 4]:
        s = nlt[(nlt["offset"] == off) & (nlt["sum_q"] == q)]
        if len(s) < 15:
            continue
        r = taker_feval(s, seed=1200 + off * 10 + q)
        key = f"offset_{off}_q{q}"
        B["nearline_x_coach"][key] = r
        led("kalshi_totals_nearline_coach", key, "roi_taker", len(s), r["roi_taker_fee"], r["roi_p_date"])

# ---------------------------------------------------------------------------
# C. Empty-net channel decomposition (causal coach prior -> own/opp EN channels)
# ---------------------------------------------------------------------------
print("EN channel decomposition", flush=True)
pr = pbp.merge(priors.drop(columns=["date", "date_s"]), on=["gid", "team"], how="left")
pr["split"] = np.where(pr["date"] <= FIT_END, "fit", np.where(pr["date"] >= OOS_START, "oos", "gap"))
opp_pulled = pbp[["gid", "team", "pulled_p3"]].rename(columns={"team": "opp", "pulled_p3": "opp_pulled_p3"})
pr = pr.merge(opp_pulled, on=["gid", "opp"], how="left")

C = {}
for sp in ["fit", "oos"]:
    s = pr[pr["split"] == sp]
    C[sp] = {"n_team_games": int(len(s))}
    for label, mask, ycol in [
        ("own_pull_en_against", (s["pulled_p3"] == 1), "en_against"),
        ("opp_pull_en_for", (s["opp_pulled_p3"] == 1), "en_for"),
        ("trail_p3_gf", (s["trail_p3"] == 1), "gf"),
        ("trail_p3_en_for", (s["trail_p3"] == 1), "en_for"),
        ("trail_p3_en_against", (s["trail_p3"] == 1), "en_against"),
    ]:
        ss = s[mask]
        for feat in ["coach_agg_index", "d_rate", "d_time", "d_en"]:
            cr = corr_test(ss[feat], ss[ycol])
            C[sp][f"{label}_corr_{feat}"] = cr
            led("en_channel", f"{sp}_{label}_{feat}", "pearson_r", cr["n"], cr["r"], cr["p"])
    # OLS on trail_p3 team-games with score-state controls
    ss = s[(s["trail_p3"] == 1) & s["coach_agg_index"].notna()].copy()
    X = np.column_stack([np.ones(len(ss)), ss["d_rate"], ss["d_time"], ss["d_en"],
                         ss["first_pull_margin"].fillna(0), ss["first_pull_rem_s"].fillna(1200) / 60.0,
                         ss["home"]])
    for ycol in ["gf", "en_for", "en_against"]:
        o = ols_cluster(ss[ycol].values, X, ss["gid"].values)
        C[sp][f"ols_{ycol}"] = o
        for j, nm in enumerate(["d_rate", "d_time", "d_en"]):
            led("en_channel_ols", sp, f"{ycol}_coach_{nm}_t", o["n"], o["t"][j + 1], o["p"][j + 1])

# ---------------------------------------------------------------------------
# C2. Decomposed d_en coach prior vs real-vig sportsbook close totals
# ---------------------------------------------------------------------------
print("decomposed d_en vs real-vig sportsbook totals", flush=True)
ga = pickle.load(open(IN_DIR + "/games_analysis.pkl", "rb"))
ga = ga[pd.to_datetime(ga["date"]).astype(str) <= MAX_DATE].copy()
ga["gid"] = ga["gid"].astype(str)
for _, r in ga.iterrows():
    gid = int(r["gid"])
    for tm in [str(r["team_h"]), str(r["team_a"])]:
        if (gid, tm) not in gcache:
            gcache[(gid, tm)] = game_coach(gid, tm, str(r["date"]))
grows = []
for _, r in ga.iterrows():
    gid = int(r["gid"])
    ch, ca = gcache.get((gid, str(r["team_h"]))), gcache.get((gid, str(r["team_a"])))
    grows.append({"gid": gid, "h_en": ch["d_en"] if ch is not None else np.nan,
                  "a_en": ca["d_en"] if ca is not None else np.nan,
                  "h_agg": ch["coach_agg_index"] if ch is not None else np.nan,
                  "a_agg": ca["coach_agg_index"] if ca is not None else np.nan})
gp = pd.DataFrame(grows)
gp["gid"] = gp["gid"].astype(str)
ga = ga.merge(gp, on="gid", how="left")
ga["sum_en"] = ga["h_en"] + ga["a_en"]
ga["diff_en"] = ga["h_en"] - ga["a_en"]
ga["sum_agg"] = ga["h_agg"] + ga["a_agg"]
ga["diff_agg"] = ga["h_agg"] - ga["a_agg"]
ga["split"] = np.where(ga["date"] <= FIT_END, "fit", np.where(ga["date"] >= OOS_START, "oos", "gap"))
gmv = ga[(ga["split"] != "gap") & ga["close_tot"].notna() & ga["close_d_over"].notna() &
         ga["close_d_under"].notna() & ga["total"].notna() & ga["sum_en"].notna()].copy()
io, iu = 1.0 / gmv["close_d_over"], 1.0 / gmv["close_d_under"]
gmv["p_nv"] = io / (io + iu)
gmv["y_over"] = (gmv["total"] > gmv["close_tot"]).astype(int)
gmv["push"] = (gmv["total"] == gmv["close_tot"]).astype(int)
mfit = gmv["split"] == "fit"
for c in ["sum_en", "diff_en", "sum_agg", "diff_agg"]:
    mu, sd = gmv.loc[mfit, c].mean(), gmv.loc[mfit, c].std()
    gmv["z_" + c] = (gmv[c] - mu) / (sd if sd > 0 else 1.0)

E = {"coverage": {"n_games": int(len(gmv)), "n_fit": int(mfit.sum()),
                  "n_oos": int((gmv["split"] == "oos").sum()),
                  "max_date": str(gmv["date"].max()),
                  "mean_close_tot": float(gmv["close_tot"].mean())}}
for sp in ["fit", "oos"]:
    s = gmv[gmv["split"] == sp]
    E[sp] = {
        "corr_sum_en_total": corr_test(s["sum_en"], s["total"]),
        "corr_sum_en_y_over": corr_test(s["sum_en"], s["y_over"]),
        "corr_diff_en_margin": corr_test(s["diff_en"], s["margin"]),
        "market_pnv_brier": brier(s["y_over"], s["p_nv"]),
        "market_pnv_logloss": logloss(s["y_over"], s["p_nv"]),
        "market_pnv_ece10": ece10(s["y_over"], s["p_nv"]),
    }
    for k in ["corr_sum_en_total", "corr_sum_en_y_over", "corr_diff_en_margin"]:
        v = E[sp][k]
        led("sportsbook_d_en", sp, k, v["n"], v["r"], v["p"])
E["logistic_en_vs_closeline"] = walkforward_logit(
    gmv["y_over"].values, gmv["p_nv"].values,
    gmv[["z_sum_en", "z_diff_en"]].values, gmv["split"].values, gmv["date"].values, seed=1400)
E["logistic_agg_vs_closeline"] = walkforward_logit(
    gmv["y_over"].values, gmv["p_nv"].values,
    gmv[["z_sum_agg", "z_diff_agg"]].values, gmv["split"].values, gmv["date"].values, seed=1401)
for nm in ["logistic_en_vs_closeline", "logistic_agg_vs_closeline"]:
    w = E[nm]
    if "error" not in w:
        led("sportsbook_d_en", "oos", f"{nm}_delta_brier_aug_minus_base", w["n_oos"],
            w["oos_delta_brier_aug_minus_base"]["point"], w["oos_delta_brier_aug_minus_base"]["p"])
        led("sportsbook_d_en", "oos", f"{nm}_delta_brier_aug_minus_market", w["n_oos"],
            w["oos_delta_brier_aug_minus_market"]["point"], w["oos_delta_brier_aug_minus_market"]["p"])
qedges_en = np.quantile(gmv.loc[mfit, "sum_en"], [0.25, 0.5, 0.75])
gmv["en_q"] = np.searchsorted(qedges_en, gmv["sum_en"].values, side="right") + 1
E["quartile_roi"] = {}
for sp in ["fit", "oos"]:
    E["quartile_roi"][sp] = {}
    for q in [1, 4]:
        s = gmv[(gmv["split"] == sp) & (gmv["en_q"] == q)].copy()
        do, du = s["close_d_over"].values, s["close_d_under"].values
        yo = s["y_over"].values
        pu = (1.0 - yo) * (1.0 - s["push"].values)
        po = yo
        roi_o = (po * do - 1.0).mean()
        roi_u = (pu * du - 1.0).mean()
        bs_o = boot_sums(po * do - 1.0, np.ones(len(s)), "date", s, seed=1410 + q)
        bs_u = boot_sums(pu * du - 1.0, np.ones(len(s)), "date", s, seed=1420 + q)
        E["quartile_roi"][sp][f"q{q}"] = {"n": int(len(s)), "over_roi": float(roi_o),
                                          "over_ci": bs_o["ci"], "over_p": bs_o["p"],
                                          "under_roi": float(roi_u), "under_ci": bs_u["ci"], "under_p": bs_u["p"]}
        led("sportsbook_d_en_quartile", sp, f"q{q}_over_roi", len(s), roi_o, bs_o["p"])
        led("sportsbook_d_en_quartile", sp, f"q{q}_under_roi", len(s), roi_u, bs_u["p"])

# ---------------------------------------------------------------------------
# D. Mandatory maker adverse-selection sim (CoS-064)
# ---------------------------------------------------------------------------
print("maker fill simulation", flush=True)
D = {"note": "Diagnostic only; no maker EDGE claim unless fill-conditional adverse selection priced in."}
sh = mod.standardize_shadow_cache(IN_DIR + "/shadow_sim.parquet")
nhl_sh = sh[sh["sport"].astype(str).str.upper() == "NHL"].copy()
D["mandatory_shadow_sim_nhl"] = {
    "n_rows": int(len(nhl_sh)), "n_games": int(nhl_sh["gid"].nunique()),
    "n_dates": int(nhl_sh["slate_date"].nunique()),
    "series": sorted(nhl_sh["series"].astype(str).unique().tolist()),
    "bid": mod.cell_stats(nhl_sh, "L_bid", "fill_bid", B=1000, seed=13001),
    "bid1c": mod.cell_stats(nhl_sh, "L_1c", "fill_1c", B=1000, seed=13001),
}
# diagnostic on full real-Kalshi KXNHLPTS panel
qmk = pq[["ticker", "side", "ts", "minutes_to_tip", "bid", "ask", "spread",
          "gid", "slate_date", "pts", "line"]].copy()
qmk["hit"] = np.where(qmk["side"] == "yes", (qmk["pts"] > qmk["line"]).astype(int),
                      (qmk["pts"] <= qmk["line"]).astype(int))
qmk["series"] = "KXNHLPTS"
qmk["sport"] = "NHL"
qmk["model_p"] = np.nan
qmk["gid"] = qmk["gid"].fillna(-1).astype(int).astype(str)
qmk["slate_date"] = qmk["slate_date"].astype(str)
qq = mod.add_future_min_ask(qmk)
orders = mod.add_resting_orders(qq)
D["kalshi_pts_panel"] = {"n_quotes": int(len(qmk)), "n_entry_orders": int(len(orders)),
                         "n_games": int(orders["gid"].nunique()), "n_dates": int(orders["slate_date"].nunique()),
                         "cells": {}}
D["kalshi_pts_panel"]["note"] = (
    "f3_nhl_pts.parquet has one pregame snapshot per ticker-side, so future_min_ask is undefined "
    "and FBQ-400 add_resting_orders returns 0 entry orders; maker adverse-selection inference uses "
    "the mandatory multi-snapshot fbq404_work/shadow_sim.parquet NHL (KXNHLPTS) panel above."
)
for nm, lim, fil in [("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")]:
    D["kalshi_pts_panel"]["cells"][nm] = mod.cell_stats(orders, lim, fil, B=1000, seed=13002)
    if len(orders) == 0:
        continue
    blk = D["kalshi_pts_panel"]["cells"][nm] or {}
    pt = blk.get("point", {})
    fl = orders[orders[fil] == 1]
    cost_f = (fl[lim] + mod.kalshi_fee_ceil(fl[lim])).values
    pnl_f = fl["hit"].values - cost_f
    bs = boot_sums(pnl_f, cost_f, "slate_date", fl, seed=13010 + (0 if nm == "bid" else 1))
    led("maker_diagnostic_pts", nm, "fill_roi_maker", pt.get("n_fill"), pt.get("roi_fill_ceil"), bs["p"])
    led("maker_diagnostic_pts", nm, "adverse_pp", pt.get("n_fill"), pt.get("adverse_vs_all"), None)

# ---------------------------------------------------------------------------
# Multiple-testing ledger + BH/FDR
# ---------------------------------------------------------------------------
bh_df = pd.DataFrame(BH)
if len(bh_df):
    pv = bh_df["p"].to_numpy(float)
    order = np.argsort(pv)
    m = len(pv)
    adj = np.empty(m)
    adj[order] = np.minimum.accumulate((pv[order] * m / np.arange(1, m + 1))[::-1])[::-1]
    bh_df["q_bh"] = np.clip(adj, 0, 1)
    bh_df["bh_reject_005"] = bh_df["q_bh"] < 0.05
else:
    bh_df["q_bh"] = []
    bh_df["bh_reject_005"] = []

pd.DataFrame(LEDGER).to_csv(OUT_DIR + "/multiple_testing_ledger_v4.csv", index=False)
bh_df.to_csv(OUT_DIR + "/corr_bh_tests_v4.csv", index=False)
res = {
    "job": "FBQ-FS-20261228-0809-0007_v4",
    "cutoff": MAX_DATE,
    "audit": audit,
    "A_kalshi_pts": A,
    "B_kalshi_totals": B,
    "C_en_channels": C,
    "C2_sportsbook_d_en": E,
    "D_maker": D,
    "ledger": {"n_variants": len(LEDGER), "n_pvalue_tests": len(bh_df),
               "n_bh_rejects_005": int(bh_df["bh_reject_005"].sum()) if len(bh_df) else 0,
               "rejects": bh_df[bh_df["bh_reject_005"]][["family", "split", "metric", "n", "estimate", "p", "q_bh"]].to_dict("records") if len(bh_df) else []},
}
with open(OUT_DIR + "/results_v4.json", "w") as fh:
    json.dump(jval(res), fh, indent=1)
print("DONE", len(LEDGER), "variants,", res["ledger"]["n_bh_rejects_005"], "BH rejects", flush=True)
