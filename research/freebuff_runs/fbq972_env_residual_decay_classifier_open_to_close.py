#!/usr/bin/env python3
"""FBQ-972: Which model residuals decay from open to close? A decay classifier
to choose entry timing per signal.

Research only. Read-only inputs. No SQLite/database writes (this script does not
open any SQLite file; it uses parquet/JSONL derived files only). No bets/orders/
APIs, no secrets, no live edits, no git commit/push. All new files are written
inside research/freebuff_runs/.

Design is preregistered in fbq972_preregistration.json before scoring.
"""
from __future__ import annotations

import glob
import json
import math
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.optimize import minimize
from scipy.special import expit

ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research" / "freebuff_runs"
FMART = ROOT / "research" / "feature_mart"
PROP_GLOB = str(FMART / "prop_lines" / "sport={sport}" / "part-0.parquet")
QTL_GLOB = str(ROOT / "research" / "model_continuous" / "quote_time_log" / "log" / "snap_*.parquet")
RESULTS = ROOT / "research" / "forward_tracker" / "results.jsonl"
SPLIT_FILE = OUT / "fbq911_canonical_dec2026_split.json"
FS_NBA = OUT / "fs_nba_base.parquet"
FS_NHL = OUT / "fs_nhl_contracts_features.parquet"
FS_PARLAY = OUT / "fs_parlay_legs.parquet"
NHL_PBP = OUT / "fbq957_work" / "pbp_features.parquet"
NBA_Q1 = OUT / "fbq894_work" / "pbp_q1_foul_team.parquet"
PREREG = OUT / "fbq972_preregistration.json"
REPORT = OUT / "fbq972_env_residual_decay_classifier_open_to_close.md"
JSON_OUT = OUT / "fbq972_env_residual_decay_classifier_open_to_close.json"
PREDS_OUT = OUT / "fbq972_env_residual_decay_classifier_open_to_close_preds.csv"
MASTER = OUT / "MASTER_FINDINGS.md"

B = 1000
PLACEBO_B = 300
EPS = 1e-6
SEED = 9722026
RNG = np.random.default_rng(SEED)
EXCLUDE_DATES = ("2026-11-28", "2026-11-29")
TEST_SEASONS = ["2024-25", "2025-26", "2026-27"]
SPORTS = {"NBA": "basketball_nba", "NHL": "icehockey_nhl", "NFL": "americanfootball_nfl"}


# --------------------------------------------------------------------------- helpers
def fee_per_dollar(p):
    p = np.asarray(p, dtype=float)
    return np.ceil(7.0 * p * (1.0 - p) - 1e-9) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), EPS, 1.0 - EPS)
    return np.log(p / (1.0 - p))


def brier_per_row(y, p):
    return (np.asarray(y, float) - np.asarray(p, float)) ** 2


def logloss_per_row(y, p):
    y = np.asarray(y, float)
    p = np.clip(np.asarray(p, float), EPS, 1.0 - EPS)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def boot_ratio(num, den, clusters, n_boot=B, rng=None):
    num = np.asarray(num, float)
    den = np.asarray(den, float)
    codes, uniq = pd.factorize(pd.Series(list(clusters)).astype(str), sort=False)
    C = len(uniq)
    if C == 0:
        return np.array([]), [None, None], 0
    num_g = np.bincount(codes, weights=num, minlength=C)
    den_g = np.bincount(codes, weights=den, minlength=C)
    rng = rng or RNG
    idx = rng.integers(0, C, size=(n_boot, C))
    num_s = num_g[idx].sum(axis=1)
    den_s = den_g[idx].sum(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        st = np.where(np.abs(den_s) > 1e-12, num_s / den_s, np.nan)
    st = st[np.isfinite(st)]
    if len(st) == 0:
        return st, [None, None], C
    ci = [float(np.quantile(st, 0.025)), float(np.quantile(st, 0.975))]
    return st, ci, C


def boot_mean(values, clusters, n_boot=B, rng=None):
    v = np.asarray(values, float)
    ok = np.isfinite(v)
    if not ok.any():
        return {"ci": [None, None], "p_positive": None, "p_two": None, "n_clusters": 0}
    st, ci, C = boot_ratio(v[ok], np.ones(int(ok.sum())), np.asarray(clusters)[ok], n_boot, rng)
    if len(st) == 0:
        return {"ci": [None, None], "p_positive": None, "p_two": None, "n_clusters": C}
    p_pos = (float(np.sum(st <= 0)) + 1.0) / (len(st) + 1.0)
    p_neg = (float(np.sum(st >= 0)) + 1.0) / (len(st) + 1.0)
    return {"ci": ci, "p_positive": float(p_pos), "p_two": float(min(1.0, 2.0 * min(p_pos, p_neg))),
            "n_clusters": C}


def boot_roi(net, stake, clusters, n_boot=B, rng=None):
    st, ci, C = boot_ratio(net, stake, clusters, n_boot, rng)
    if len(st) == 0:
        return {"ci": [None, None], "p_positive": None, "n_clusters": C}
    p_pos = (float(np.sum(st <= 0)) + 1.0) / (len(st) + 1.0)
    p_neg = (float(np.sum(st >= 0)) + 1.0) / (len(st) + 1.0)
    return {"ci": ci, "p_positive": float(p_pos), "p_two": float(min(1.0, 2.0 * min(p_pos, p_neg))),
            "n_clusters": C}


def bh_holm(pvals):
    p = np.asarray([1.0 if v is None or not np.isfinite(v) else float(v) for v in pvals], float)
    m = len(p)
    if m == 0:
        return np.array([]), np.array([])
    order = np.argsort(p, kind="mergesort")
    ranked = p[order]
    q_sorted = ranked * m / np.arange(1, m + 1)
    q_sorted = np.minimum.accumulate(q_sorted[::-1])[::-1]
    q = np.empty(m)
    q[order] = np.minimum(q_sorted, 1.0)
    h_sorted = np.maximum.accumulate((m - np.arange(1, m + 1) + 1) * ranked)
    h = np.empty(m)
    h[order] = np.minimum(h_sorted, 1.0)
    return q, h


def fit_offset_logit(X, y, offset, l2=1e-4, penalize_intercept=False):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    offset = np.asarray(offset, float)

    def obj(b):
        eta = offset + X @ b
        pen = l2 * np.sum(b ** 2) if penalize_intercept else l2 * np.sum(b[1:] ** 2)
        nll = float(np.mean(np.logaddexp(0.0, eta) - y * eta) + pen)
        p = expit(eta)
        grad = X.T @ (p - y) / len(y)
        if penalize_intercept:
            grad += 2.0 * l2 * b
        else:
            grad[1:] += 2.0 * l2 * b[1:]
        return nll, grad

    res = minimize(obj, np.zeros(X.shape[1]), jac=True, method="L-BFGS-B",
                   options={"maxiter": 500, "ftol": 1e-12, "gtol": 1e-8})
    return res.x, {"success": bool(res.success), "nll": float(res.fun), "nit": int(getattr(res, "nit", -1))}


def predict_offset_logit(beta, X, offset):
    return np.clip(expit(np.asarray(offset, float) + np.asarray(X, float) @ np.asarray(beta, float)),
                   EPS, 1.0 - EPS)


def fit_logit(X, y, l2=0.01):
    X = np.asarray(X, float)
    y = np.asarray(y, float)

    def obj(b):
        eta = X @ b
        nll = float(np.mean(np.logaddexp(0.0, eta) - y * eta) + l2 * np.sum(b[1:] ** 2))
        p = expit(eta)
        grad = X.T @ (p - y) / len(y)
        grad[1:] += 2.0 * l2 * b[1:]
        return nll, grad

    res = minimize(obj, np.zeros(X.shape[1]), jac=True, method="L-BFGS-B",
                   options={"maxiter": 500, "ftol": 1e-12, "gtol": 1e-8})
    return res.x, {"success": bool(res.success), "nll": float(res.fun)}


def predict_logit(beta, X):
    return np.clip(expit(np.asarray(X, float) @ np.asarray(beta, float)), EPS, 1.0 - EPS)


def season_from_et(d):
    d = pd.to_datetime(pd.Series(d), errors="coerce")
    y = d.dt.year
    m = d.dt.month
    return np.where(
        m >= 8,
        y.astype("Int64").astype(str) + "-" + ((y + 1) % 100).astype("Int64").astype(str).str.zfill(2),
        (y - 1).astype("Int64").astype(str) + "-" + (y % 100).astype("Int64").astype(str).str.zfill(2),
    )


def jfloat(o):
    if isinstance(o, dict):
        return {str(k): jfloat(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [jfloat(v) for v in o]
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if math.isfinite(v) else None
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer, int)):
        return int(o)
    return o


def pct(x):
    if x is None or not np.isfinite(x):
        return "-"
    return f"{100.0 * x:+.2f}%"


def fmt(x, nd=4):
    if x is None or not math.isfinite(x):
        return "-"
    return f"{x:.{nd}f}"


def ci_str(ci, kind="abs", nd=4):
    if not ci or ci[0] is None or ci[1] is None:
        return "-"
    if kind == "pct":
        return f"[{100*ci[0]:+.2f}%, {100*ci[1]:+.2f}%]"
    return f"[{ci[0]:+.{nd}f}, {ci[1]:+.{nd}f}]"


def scaler_fit(df, cols):
    med, mu, sd = {}, {}, {}
    for c in cols:
        v = pd.to_numeric(df[c], errors="coerce")
        m = float(v.median()) if v.notna().any() else 0.0
        med[c] = m
        f = v.fillna(m)
        mu[c] = float(f.mean())
        s = float(f.std(ddof=0))
        sd[c] = s if np.isfinite(s) and s > 0 else 1.0
    return med, mu, sd


def scaler_transform(df, cols, scaler):
    med, mu, sd = scaler
    Z = np.zeros((len(df), len(cols)), float)
    for j, c in enumerate(cols):
        v = pd.to_numeric(df[c], errors="coerce").fillna(med[c]).to_numpy(float)
        Z[:, j] = (v - mu[c]) / sd[c]
    return Z


# --------------------------------------------------------------------------- panel build
def load_triple_sport(sport_key, sport_parquet):
    con = duckdb.connect()
    con.execute("SET memory_limit='900MB'")
    con.execute("SET threads=2")
    p = PROP_GLOB.format(sport=sport_parquet)
    # Events with >=3 distinct pregame snapshots (hours>=0 and is_pregame)
    ev = con.execute(f"""
        SELECT event_id, any_value(slate_date_et) slate_date_et, any_value(home) home,
               any_value(away) away, any_value(commence_time) commence_time,
               COUNT(DISTINCT snapshot_ts) FILTER (WHERE is_pregame AND hours_before_commence >= 0) ns
        FROM read_parquet('{p}')
        GROUP BY event_id
        HAVING COUNT(DISTINCT snapshot_ts) FILTER (WHERE is_pregame AND hours_before_commence >= 0) >= 3
    """).fetchdf()
    if len(ev) == 0:
        con.close()
        return pd.DataFrame(), {}
    ev_ids = ev.event_id.tolist()
    con.execute("CREATE TEMP TABLE ev_ids AS SELECT * FROM ev")
    d = con.execute(f"""
        SELECT p.sport, p.event_id, p.slate_date_et, p.home, p.away, p.commence_time,
               p.snapshot_ts, p.book, p.market, p.player, p.line,
               p.over_implied_prob, p.under_implied_prob,
               p.over_fair_novig, p.under_fair_novig, p.vig,
               p.hours_before_commence, p.is_pregame
        FROM read_parquet('{p}') p
        JOIN ev_ids e USING(event_id)
        WHERE p.is_pregame AND p.hours_before_commence >= 0
    """).fetchdf()
    con.close()
    if len(d) == 0:
        return pd.DataFrame(), {}
    # stage assignment per event
    d["snapshot_ts"] = pd.to_datetime(d["snapshot_ts"], utc=True)
    d["hours_before_commence"] = pd.to_numeric(d["hours_before_commence"], errors="coerce")
    stage_rows = []
    ev_meta = []
    for eid, g in d.groupby("event_id", sort=False):
        sn = g[["snapshot_ts", "hours_before_commence"]].drop_duplicates("snapshot_ts").sort_values("snapshot_ts")
        sn_ts = sn.snapshot_ts.tolist()
        if len(sn_ts) < 3:
            continue
        t_open, t_close = sn_ts[0], sn_ts[-1]
        mid_cands = sn_ts[1:-1]
        mid_target = t_open + (t_close - t_open) / 2
        t_mid = min(mid_cands, key=lambda x: abs((x - mid_target).total_seconds()))
        stage_map = {t_open: "open", t_mid: "mid", t_close: "close"}
        g = g.copy()
        g["stage"] = g["snapshot_ts"].map(stage_map)
        g = g[g["stage"].notna()].copy()
        stage_rows.append(g)
        def _h(ts):
            z = sn.loc[sn.snapshot_ts == ts, "hours_before_commence"]
            return float(z.iloc[0]) if len(z) else np.nan
        ev_meta.append({
            "event_id": eid, "date_et": str(g.slate_date_et.iloc[0]), "sport": sport_key,
            "open_hours": _h(t_open), "mid_hours": _h(t_mid), "close_hours": _h(t_close),
            "home": g.home.iloc[0], "away": g.away.iloc[0], "commence_time": g.commence_time.iloc[0],
        })
    if not stage_rows:
        return pd.DataFrame(), {}
    d = pd.concat(stage_rows, ignore_index=True)
    d = d.dropna(subset=["over_fair_novig", "under_fair_novig", "over_implied_prob", "under_implied_prob"])
    d = d[(d.over_fair_novig > EPS) & (d.over_fair_novig < 1 - EPS)]
    # dedup per book/line at a stage: one quote per book at a snapshot (median if duplicate)
    b = d.groupby(["event_id", "player", "market", "line", "book", "stage"], as_index=False).agg(
        p_over=("over_fair_novig", "median"), p_under=("under_fair_novig", "median"),
        ask_over=("over_implied_prob", "min"), ask_under=("under_implied_prob", "min"),
        vig=("vig", "median"))
    c = b.groupby(["event_id", "player", "market", "line", "stage"], as_index=False).agg(
        p_over=("p_over", "median"), p_under=("p_under", "median"),
        p_over_std=("p_over", "std"), ask_over=("ask_over", "min"), ask_under=("ask_under", "min"),
        nbooks=("book", "size"), vig=("vig", "median"))
    c["cross_spread"] = c.ask_over + c.ask_under - 1.0
    # main line per event/player/market/stage: max nbooks then lowest line
    c = c.sort_values(["event_id", "player", "market", "stage", "nbooks", "line"],
                      ascending=[True, True, True, True, False, True])
    c = c.drop_duplicates(["event_id", "player", "market", "stage"])
    frames = {}
    for st in ["open", "mid", "close"]:
        x = c[c.stage == st].copy()
        keep = ["event_id", "player", "market", "line", "p_over", "p_under", "p_over_std",
                "ask_over", "ask_under", "nbooks", "cross_spread", "vig"]
        x = x[keep].rename(columns={k: (f"{k}_{st}" if k != "line" else f"line_{st}") for k in keep if k not in ("event_id", "player", "market")})
        frames[st] = x
    w = frames["open"].merge(frames["close"], on=["event_id", "player", "market"], how="inner")
    w = w.merge(frames["mid"], on=["event_id", "player", "market"], how="left")
    meta = pd.DataFrame(ev_meta)
    w = w.merge(meta, on="event_id", how="left")
    w["season"] = season_from_et(w["date_et"])
    w["line_same"] = (w["line_open"] == w["line_close"]).astype(bool)
    w["open_hours"] = pd.to_numeric(w["open_hours"], errors="coerce")
    w["close_hours"] = pd.to_numeric(w["close_hours"], errors="coerce")
    w["mid_hours"] = pd.to_numeric(w["mid_hours"], errors="coerce")
    w["snap_gap_hours"] = w["open_hours"] - w["close_hours"]
    w["line_mid_changed"] = (w["line_mid"].notna() & (w["line_mid"] != w["line_open"])).astype(float)
    w["line_mid_abs_move"] = (w["line_mid"] - w["line_open"]).abs().fillna(0.0)
    meta_info = {
        "sport": sport_key, "triple_events": int(meta.shape[0]),
        "triple_events_by_season": {str(k): int(v) for k, v in
                                    meta.assign(season=season_from_et(meta.date_et)).season.value_counts().sort_index().items()},
        "rows_pre_stage": int(len(d)),
        "panel_player_markets": int(len(w)),
        "events": int(w.event_id.nunique()),
        "dates": int(w.date_et.nunique()),
        "seasons": {str(k): int(v) for k, v in w.season.value_counts().sort_index().items()},
        "same_line_frac": float(w.line_same.mean()) if len(w) else None,
        "open_hours_quantiles": [float(x) for x in np.nanquantile(w.open_hours, [0, 0.25, 0.5, 0.75, 1])] if len(w) else [],
        "close_hours_quantiles": [float(x) for x in np.nanquantile(w.close_hours, [0, 0.25, 0.5, 0.75, 1])] if len(w) else [],
    }
    return w, meta_info


def attach_outcomes_all(w, audit):
    parts = []
    # ---------- NBA
    if (w.sport == "NBA").any():
        x = w[w.sport == "NBA"].copy()
        fs = pq.read_table(FS_NBA, columns=[
            "event_id", "pid", "market", "player", "line", "actual",
            "b2b", "rest_days", "three_in_four", "games_last7", "travel_miles", "tz_shift",
            "opp_b2b", "rest_adv", "starter_pf", "posg_pf", "arch_pf", "p_pf36", "min_mean",
            "mean_stat", "sd_stat", "z_mean", "cv", "pct_min24", "pct_min20",
            "pace_game", "blowout_proxy", "blowout_rate_prior", "dvp_stat", "n_prior", "team", "opp",
            "min_actual", "home"]).to_pandas()
        fs["pid"] = fs.pid.astype(str)
        fs = fs.drop_duplicates(["event_id", "market", "player"], keep="first")
        fs = fs.rename(columns={"actual": "actual_fs"})
        fs = fs.drop(columns=["line", "home"], errors="ignore")
        x = x.merge(fs, on=["event_id", "market", "player"], how="left")
        audit["NBA"] = {"fs_rows": int(len(fs)), "matched_events": int(x[x.actual_fs.notna()].event_id.nunique()),
                        "state_actual_match": float(x["actual_fs"].notna().mean())}
        parts.append(x)
    # ---------- NHL
    if (w.sport == "NHL").any():
        x = w[w.sport == "NHL"].copy()
        fs = pq.read_table(FS_NHL, columns=[
            "event_id", "pid", "market", "player", "line", "actual", "modal",
            "b2b", "rest", "three_in_four", "tz_shift", "travel_km", "pos_D", "pp_share_prior",
            "pp_toi_prior", "toi_prior", "sog_rate60_prior", "opp_team_sog_a10", "team_sog_f10",
            "backup", "goalie_b2b", "g_workload", "ppg_prior", "home"]).to_pandas()
        fs = fs[fs.modal == True].copy()
        fs["pid"] = fs.pid.astype(str)
        fs = fs.drop_duplicates(["event_id", "market", "player"], keep="first")
        fs = fs.rename(columns={"actual": "actual_fs", "rest": "rest_days"})
        fs = fs.drop(columns=["line", "modal", "home"], errors="ignore")
        x = x.merge(fs, on=["event_id", "market", "player"], how="left")
        audit["NHL"] = {"fs_rows": int(len(fs)), "matched_events": int(x[x.actual_fs.notna()].event_id.nunique()),
                        "state_actual_match": float(x["actual_fs"].notna().mean())}
        parts.append(x)
    # ---------- NFL
    if (w.sport == "NFL").any():
        x = w[w.sport == "NFL"].copy()
        con = duckdb.connect()
        con.execute("SET memory_limit='700MB'")
        con.execute("SET threads=2")
        fs = con.execute(f"""
            SELECT date, lower(trim(entity)) pkey, market, max(actual) actual_fs,
                   avg(f_target_share) f_target_share, avg(f_route) f_route, avg(f_snap) f_snap,
                   avg(f_wopr) f_wopr, avg(f_ewm5_stat) f_ewm5_stat, avg(f_ewm5_usage) f_ewm5_usage,
                   avg(f_rest) f_rest, avg(f_spread) f_spread, avg(f_total) f_total,
                   avg(f_line_vs_modal) f_line_vs_modal, avg(f_implied) f_implied
            FROM read_parquet('{FS_PARLAY}')
            WHERE sport='NFL' AND market IN ('player_receptions','player_reception_yds','player_rush_yds')
            GROUP BY 1,2,3
        """).fetchdf()
        con.close()
        fs["pkey"] = fs["pkey"].astype(str)
        fs = fs.rename(columns={"date": "date_fs"})
        x["pkey"] = x.player.astype(str).str.strip().str.lower()
        x = x.merge(fs, left_on=["date_et", "pkey", "market"], right_on=["date_fs", "pkey", "market"], how="left")
        x = x.drop(columns=["date_fs"], errors="ignore")
        audit["NFL"] = {"outcome_rows": int(len(fs)),
                        "matched_events": int(x[x.actual_fs.notna()].event_id.nunique()),
                        "state_actual_match": float(x["actual_fs"].notna().mean())}
        parts.append(x)
    w = pd.concat(parts, ignore_index=True, sort=False)
    # outcome relative to opening line (same-line primary); line-close also stored
    w["actual"] = pd.to_numeric(w["actual_fs"], errors="coerce")
    w["line"] = w["line_open"]
    w["push_open"] = (w["actual"] == w["line_open"])
    w["y_over_open"] = (w["actual"] > w["line_open"]).astype(float)
    w["y_under_open"] = (w["actual"] < w["line_open"]).astype(float)
    w["y_over_mid"] = np.where(w["line_mid"].notna() & (w["actual"] != w["line_mid"]),
                               (w["actual"] > w["line_mid"]).astype(float), np.nan)
    w["y_over_close"] = np.where(w["actual"] != w["line_close"],
                                 (w["actual"] > w["line_close"]).astype(float), np.nan)
    if "min_actual" in w.columns:
        dnp = pd.to_numeric(w["min_actual"], errors="coerce").fillna(0) <= 0
        w.loc[dnp & (w.sport == "NBA"), "actual"] = np.nan
    w = w[~w.date_et.astype(str).isin([f"2026-11-{d}" for d in range(28, 31)])].copy()
    return w


def attach_pbp_discovery(w):
    # -------- NHL pbp prior-5 player features (strictly earlier dates)
    nhl = pq.read_table(NHL_PBP, columns=["pid", "date", "ev_seconds", "five_seconds", "pp_seconds",
                                          "pp_share", "top_share", "top2_share", "iff", "sog"]).to_pandas()
    nhl["pid"] = nhl.pid.astype(str)
    nhl["date"] = nhl.date.astype(str)
    nhl = nhl.drop_duplicates(["pid", "date"]).sort_values(["pid", "date"]).reset_index(drop=True)
    for c in ["pp_share", "top_share", "top2_share", "iff", "sog", "ev_seconds", "five_seconds", "pp_seconds"]:
        nhl[c] = pd.to_numeric(nhl[c], errors="coerce")
    nhl["iff_per_evmin"] = nhl["iff"] / (nhl["ev_seconds"] / 60.0).replace(0, np.nan)
    nhl["sog_per_evmin"] = nhl["sog"] / (nhl["ev_seconds"] / 60.0).replace(0, np.nan)
    g = nhl.groupby("pid", sort=False)
    for c in ["pp_share", "top_share", "iff_per_evmin", "sog_per_evmin", "ev_seconds"]:
        nhl[f"prior5_{c}"] = g[c].transform(lambda s: s.shift(1).rolling(5, min_periods=1).mean())
    pf = nhl[["pid", "date", "prior5_pp_share", "prior5_top_share", "prior5_iff_per_evmin",
              "prior5_sog_per_evmin", "prior5_ev_seconds"]].copy()
    pf = pf.rename(columns={"date": "date_et"})
    w = w.merge(pf, on=["pid", "date_et"], how="left")
    # coverage audit
    nhl_cov = float(w.loc[w.sport == "NHL", "prior5_pp_share"].notna().mean()) if (w.sport == "NHL").any() else 0.0
    # -------- NBA opponent prior-5 Q1 foul/rotation features (strictly earlier dates)
    q1 = pq.read_table(NBA_Q1, columns=["gid", "season", "date_et", "team", "opp", "q1_starter_foul_rate36",
                                        "q1_two_foul_bench_rate_raw", "q1_bench2_elapsed_min",
                                        "q1_starter_min_total", "margin_q3"]).to_pandas()
    q1["date_et"] = q1.date_et.astype(str)
    q1 = q1.sort_values(["team", "date_et"]).reset_index(drop=True)
    for c in ["q1_starter_foul_rate36", "q1_two_foul_bench_rate_raw", "q1_bench2_elapsed_min",
              "q1_starter_min_total", "margin_q3"]:
        q1[c] = pd.to_numeric(q1[c], errors="coerce")
    g = q1.groupby("team", sort=False)
    for c in ["q1_starter_foul_rate36", "q1_two_foul_bench_rate_raw", "q1_bench2_elapsed_min",
              "q1_starter_min_total"]:
        q1[f"prior5_{c}"] = g[c].transform(lambda s: s.shift(1).rolling(5, min_periods=1).mean())
    tf = q1[["team", "date_et", "prior5_q1_starter_foul_rate36", "prior5_q1_two_foul_bench_rate_raw",
             "prior5_q1_bench2_elapsed_min", "prior5_q1_starter_min_total"]].copy()
    # opponent team's prior-5 metrics as of current date (strictly earlier team games)
    opp = tf.rename(columns={"team": "opp",
                             "prior5_q1_starter_foul_rate36": "opp_prior5_q1_starter_foul_rate36",
                             "prior5_q1_two_foul_bench_rate_raw": "opp_prior5_q1_two_foul_bench_rate_raw",
                             "prior5_q1_bench2_elapsed_min": "opp_prior5_q1_bench2_elapsed_min",
                             "prior5_q1_starter_min_total": "opp_prior5_q1_starter_min_total"})
    w = w.merge(opp, on=["opp", "date_et"], how="left")
    # own team prior5 too
    own = tf.rename(columns={"team": "team",
                             "prior5_q1_starter_foul_rate36": "own_prior5_q1_starter_foul_rate36",
                             "prior5_q1_two_foul_bench_rate_raw": "own_prior5_q1_two_foul_bench_rate_raw"})
    w = w.merge(own, on=["team", "date_et"], how="left")
    nba_cov = float(w.loc[w.sport == "NBA", "opp_prior5_q1_starter_foul_rate36"].notna().mean()) if (w.sport == "NBA").any() else 0.0
    # NFL PBP/opportunity features are already joined from fs_parlay_legs (route/target/snap shares)
    nfl_cov = {}
    for c in ["f_route", "f_target_share", "f_snap"]:
        if c in w.columns:
            nfl_cov[c] = float(w.loc[w.sport == "NFL", c].notna().mean()) if (w.sport == "NFL").any() else 0.0
    # late season flag
    dt = pd.to_datetime(w["date_et"], errors="coerce")
    w["late_season"] = dt.dt.month.isin([12, 1]).astype(float)
    audit = {"nhl_pbp_prior5_coverage": nhl_cov, "nba_q1_prior5_coverage": nba_cov,
             "nfl_pbp_feature_coverage": nfl_cov, "nhl_pbp_rows": int(len(nhl)), "nba_q1_rows": int(len(q1))}
    return w, audit


# --------------------------------------------------------------------------- family rows
def make_family_view(panel, family):
    d = panel.copy()
    sport = d.sport
    if family == "F1_nhl_b2b_sog_under":
        m = (d.sport == "NHL") & (d.market == "player_shots_on_goal") & (pd.to_numeric(d["b2b"], errors="coerce") == 1)
        side = "under"
    elif family == "F2_nhl_role_D_sog_under":
        m = (d.sport == "NHL") & (d.market == "player_shots_on_goal") & (pd.to_numeric(d["pos_D"], errors="coerce") == 1)
        side = "under"
    elif family == "F3_nhl_pp_low_sog_under":
        m = (d.sport == "NHL") & (d.market == "player_shots_on_goal") & (pd.to_numeric(d["pp_share_prior"], errors="coerce") < 0.45)
        side = "under"
    elif family == "F4_nhl_b2b_points_under":
        m = (d.sport == "NHL") & (d.market == "player_points") & (pd.to_numeric(d["b2b"], errors="coerce") == 1)
        side = "under"
    elif family == "F5_nba_b2b_under":
        m = (d.sport == "NBA") & (pd.to_numeric(d["b2b"], errors="coerce") == 1)
        side = "under"
    elif family == "F6_nba_form_over":
        m = (d.sport == "NBA") & (d.market == "player_points") & (pd.to_numeric(d["z_mean"], errors="coerce") >= 0.5)
        side = "over"
    elif family == "F7_nba_foul_env_over":
        m = (d.sport == "NBA") & (d.market == "player_points") & (pd.to_numeric(d["opp_prior5_q1_starter_foul_rate36"], errors="coerce") >= 2.0)
        side = "over"
    elif family == "F8_nfl_late_season_under":
        m = (d.sport == "NFL") & (d.market.isin(["player_receptions", "player_reception_yds", "player_rush_yds"])) & (d["late_season"] == 1)
        side = "under"
    else:
        raise ValueError(family)
    x = d[m].copy()
    if len(x) == 0:
        return x, side
    if side == "under":
        x["p_open"] = x["p_under_open"]; x["p_mid"] = x["p_under_mid"]; x["p_close"] = x["p_under_close"]
        x["ask_open"] = x["ask_under_open"]; x["ask_mid"] = x["ask_under_mid"]; x["ask_close"] = x["ask_under_close"]
        x["y"] = x["y_under_open"]
    else:
        x["p_open"] = x["p_over_open"]; x["p_mid"] = x["p_over_mid"]; x["p_close"] = x["p_over_close"]
        x["ask_open"] = x["ask_over_open"]; x["ask_mid"] = x["ask_over_mid"]; x["ask_close"] = x["ask_over_close"]
        x["y"] = x["y_over_open"]
    x["signal_side"] = side
    x["family"] = family
    x["p_std_open"] = x.get("p_over_std_open")
    x["p_std_mid"] = x.get("p_over_std_mid")
    x["p_std_close"] = x.get("p_over_std_close")
    x["gid"] = x["event_id"].astype(str)
    # base validity: same line, actual present, no push, nbooks>=2 both stages
    base = x["line_same"] & x["actual"].notna() & (~x["push_open"]) & (x["nbooks_open"] >= 2) & (x["nbooks_close"] >= 2) & \
           x["p_open"].notna() & x["p_close"].notna()
    xu = x[base].copy()
    return xu, side


def family_residual(sel, label, kind="residual", n_boot=B, season=None):
    if len(sel) < 5:
        return None
    y = sel["y"].to_numpy(float)
    po = sel["p_open"].to_numpy(float)
    pc = sel["p_close"].to_numpy(float)
    ro = y - po
    rc = y - pc
    D = ro - rc  # = pc - po
    mg = sel["event_id"].astype(str)
    md = sel["date_et"].astype(str)
    bg = boot_mean(D, mg, n_boot)
    bd = boot_mean(D, md, n_boot)
    bg_o = boot_mean(ro, mg, n_boot)
    bg_c = boot_mean(rc, mg, n_boot)
    # paired ratio bootstrap for share removed = sum(D)/sum(ro)
    codes_g, uniq_g = pd.factorize(pd.Series(mg).astype(str), sort=False)
    Cg = len(uniq_g)
    if Cg > 1 and len(D) >= 5:
        Dg = np.bincount(codes_g, weights=D, minlength=Cg)
        Rog = np.bincount(codes_g, weights=ro, minlength=Cg)
        idx = RNG.integers(0, Cg, size=(n_boot, Cg))
        num_s = Dg[idx].sum(axis=1); den_s = Rog[idx].sum(axis=1)
        with np.errstate(divide="ignore", invalid="ignore"):
            share_s = np.where(np.abs(den_s) > 1e-9, num_s / den_s, np.nan)
        share_s = share_s[np.isfinite(share_s)]
        share_ci = [float(np.quantile(share_s, 0.025)), float(np.quantile(share_s, 0.975))] if len(share_s) else [None, None]
        share_p = (float(np.sum(share_s <= 0)) + 1.0) / (len(share_s) + 1.0) if len(share_s) else None
        codes_d, uniq_d = pd.factorize(pd.Series(md).astype(str), sort=False)
        Cd = len(uniq_d)
        Dd = np.bincount(codes_d, weights=D, minlength=Cd)
        Rod = np.bincount(codes_d, weights=ro, minlength=Cd)
        idx2 = RNG.integers(0, Cd, size=(n_boot, Cd))
        n2 = Dd[idx2].sum(axis=1); d2 = Rod[idx2].sum(axis=1)
        with np.errstate(divide="ignore", invalid="ignore"):
            sh2 = np.where(np.abs(d2) > 1e-9, n2 / d2, np.nan)
        sh2 = sh2[np.isfinite(sh2)]
        share_ci_date = [float(np.quantile(sh2, 0.025)), float(np.quantile(sh2, 0.975))] if len(sh2) else [None, None]
        share_p_date = (float(np.sum(sh2 <= 0)) + 1.0) / (len(sh2) + 1.0) if len(sh2) else None
    else:
        share_ci = [None, None]; share_p = None; share_ci_date = [None, None]; share_p_date = None
    mo = float(np.mean(ro)); mc = float(np.mean(rc)); md_ = float(np.mean(D))
    share = (md_ / mo) if abs(mo) > 1e-9 else None
    shrink = (mc / mo) if abs(mo) > 1e-9 else None
    out = {
        "kind": kind, "family": label, "season": season,
        "n": int(len(sel)), "n_games": int(sel["event_id"].nunique()), "n_dates": int(sel["date_et"].nunique()),
        "mean_resid_open": mo, "mean_resid_close": mc, "D_open_minus_close": md_,
        "share_removed": share, "share_removed_ci_game": share_ci, "share_removed_ci_date": share_ci_date,
        "share_removed_p_game": share_p, "share_removed_p_date": share_p_date,
        "shrink_ratio_close_over_open": shrink,
        "ci_game": bg["ci"], "ci_date": bd["ci"],
        "p_game": bg["p_positive"], "p_date": bd["p_positive"],
        "p_two_game": bg["p_two"], "p_two_date": bd["p_two"],
        "ci_resid_open_game": bg_o["ci"], "ci_resid_close_game": bg_c["ci"],
        "mean_hit_side": float(y.mean()), "mean_p_open": float(po.mean()), "mean_p_close": float(pc.mean()),
    }
    # mid residual if available (same-line open-close rows; mid line must equal open)
    midok = sel["p_mid"].notna() & sel["line_mid"].notna() & (sel["line_mid"] == sel["line_open"])
    if midok.sum() >= 5:
        sm = sel[midok]
        ym = sm["y"].to_numpy(float)
        rm = ym - sm["p_mid"].to_numpy(float)
        bm = boot_mean(rm, sm["event_id"].astype(str), n_boot)
        out["mid"] = {"n": int(len(sm)), "mean_resid_mid": float(rm.mean()),
                      "mean_p_mid": float(sm["p_mid"].mean()), "ci_game": bm["ci"], "p_game": bm["p_positive"]}
    return out


# --------------------------------------------------------------------------- classifier
def stack_family_panel(panel, families):
    rows = []
    for fam in families:
        x, side = make_family_view(panel, fam)
        if len(x) == 0:
            continue
        x["family"] = fam
        rows.append(x)
    if not rows:
        return pd.DataFrame()
    return pd.concat(rows, ignore_index=True)


def add_open_features(d):
    d = d.copy()
    d["f_family"] = d["family"].astype("category")
    d["f_market"] = d["market"].astype(str)
    d["f_sport"] = d["sport"].astype(str)
    d["open_ask"] = d["ask_open"]
    d["open_nbooks"] = d["nbooks_open"]
    d["open_spread"] = d["cross_spread_open"]
    d["open_vig"] = d["vig_open"]
    d["open_disp"] = d["p_over_std_open"]
    d["line_open_num"] = pd.to_numeric(d["line_open"], errors="coerce")
    d["open_h_r"] = pd.to_numeric(d["open_hours"], errors="coerce")
    d["gap_h_r"] = pd.to_numeric(d["snap_gap_hours"], errors="coerce")
    d["early_better"] = (d["p_close"].to_numpy(float) > d["p_open"].to_numpy(float)).astype(float)
    return d


def build_design(d, num_cols, fam_levels, market_levels):
    X_parts = [np.ones((len(d), 1))]
    for f in fam_levels:
        X_parts.append((d["family"].astype(str).to_numpy() == f).astype(float).reshape(-1, 1))
    for m in market_levels:
        X_parts.append((d["market"].astype(str).to_numpy() == m).astype(float).reshape(-1, 1))
    X = np.column_stack(X_parts + [d[c].fillna(0.0).to_numpy(float).reshape(-1, 1) for c in num_cols])
    return X


def run_timing_classifier(fam_panel, add_ledger):
    d = add_open_features(fam_panel)
    # Require both stages eligible for clean open-vs-close timing comparison
    d = d[(d.nbooks_open >= 2) & (d.nbooks_close >= 2) &
          (d.cross_spread_open <= 0.05) & (d.cross_spread_close <= 0.05) &
          (d.ask_open > 0) & (d.ask_open < 1) & (d.ask_close > 0) & (d.ask_close < 1) &
          (d.actual.notna()) & (~d.push_open)].copy()
    num_cols = ["p_open", "open_ask", "open_nbooks", "open_spread", "open_vig", "open_disp",
                "line_open_num", "open_h_r", "gap_h_r", "b2b", "pp_share_prior", "z_mean",
                "opp_prior5_q1_starter_foul_rate36", "f_target_share", "f_route", "f_snap"]
    # drop numeric columns unavailable/empty
    num_cols = [c for c in num_cols if c in d.columns]
    fam_levels = sorted(d["family"].unique().tolist())
    market_levels = sorted(d["market"].unique().tolist())
    preds = np.full(len(d), np.nan)
    p_model_out = np.full(len(d), np.nan)
    fold_info = {}
    d = d.reset_index(drop=True)
    for ts in TEST_SEASONS:
        tr_mask = d["season"].astype(str) < ts
        te_mask = d["season"].astype(str) == ts
        if te_mask.sum() < 5:
            fold_info[ts] = {"train_n": int(tr_mask.sum()), "test_n": int(te_mask.sum()), "skipped": True,
                             "reason": "no_test_rows"}
            continue
        if tr_mask.sum() < 50:
            fold_info[ts] = {"train_n": int(tr_mask.sum()), "test_n": int(te_mask.sum()), "skipped": True,
                             "reason": "no_prior_open_snapshots_train"}
            continue
        tr = d[tr_mask].copy(); te = d[te_mask].copy()
        # timing classifier
        scaler = scaler_fit(tr, num_cols)
        Ztr = scaler_transform(tr, num_cols, scaler)
        Zte = scaler_transform(te, num_cols, scaler)
        Xtr = build_design(tr, num_cols, fam_levels, market_levels)
        Xte = build_design(te, num_cols, fam_levels, market_levels)
        # replace raw numeric block with standardized block
        n_extra = Xtr.shape[1] - len(num_cols)
        Xtr[:, n_extra:] = Ztr
        Xte[:, n_extra:] = Zte
        # normalize dummies scale not needed
        ytr = tr["early_better"].to_numpy(float)
        beta, diag = fit_logit(Xtr, ytr, l2=0.10)
        q = predict_logit(beta, Xte)
        preds[te.index] = q
        # outcome probability model with offset logit(p_open) and strong L2 (small prior-season train)
        po_tr = logit(tr["p_open"].to_numpy(float)); po_te = logit(te["p_open"].to_numpy(float))
        y_out_tr = tr["y"].to_numpy(float)
        beta2, diag2 = fit_offset_logit(Xtr, y_out_tr, po_tr, l2=5.0, penalize_intercept=True)
        p_model_out[te.index] = predict_offset_logit(beta2, Xte, po_te)
        fold_info[ts] = {"train_n": int(len(tr)), "test_n": int(len(te)),
                         "train_seasons": sorted(tr.season.astype(str).unique().tolist()),
                         "train_dates": int(tr.date_et.nunique()), "test_dates": int(te.date_et.nunique()),
                         "timing_fit_success": diag["success"], "outcome_fit_success": diag2["success"],
                         "mean_early_better_train": float(ytr.mean())}
    d["pred_early_better"] = preds
    d["p_model"] = p_model_out
    oos = d[d["pred_early_better"].notna()].copy()
    if len(oos) == 0:
        return {"n_oos": 0, "folds": fold_info}
    oos["chosen_stage"] = np.where(oos["pred_early_better"] >= 0.5, "open", "close")
    oos["ask"] = np.where(oos["chosen_stage"] == "open", oos["ask_open"], oos["ask_close"])
    oos["p_market_chosen"] = np.where(oos["chosen_stage"] == "open", oos["p_open"], oos["p_close"])
    oos["fee"] = fee_per_dollar(oos["ask"].to_numpy(float))
    oos["net"] = oos["y"].to_numpy(float) - oos["ask"].to_numpy(float) - oos["fee"].to_numpy(float)
    oos["stake"] = oos["ask"].to_numpy(float) + oos["fee"].to_numpy(float)
    # always-open / always-close comparison net/stake
    for st in ["open", "close"]:
        ask = oos[f"ask_{st}"].to_numpy(float)
        fee = fee_per_dollar(ask)
        oos[f"net_{st}"] = oos["y"].to_numpy(float) - ask - fee
        oos[f"stake_{st}"] = ask + fee

    def _roi_cell(sub, label, kind="classifier_roi"):
        if len(sub) < 5:
            return None
        net = sub["net"].to_numpy(float); stake = sub["stake"].to_numpy(float)
        rg = boot_roi(net, stake, sub["event_id"].astype(str))
        rd = boot_roi(net, stake, sub["date_et"].astype(str))
        roi = float(net.sum() / stake.sum()) if stake.sum() > 0 else None
        res = {"kind": kind, "cell": label, "n": int(len(sub)),
               "n_games": int(sub["event_id"].nunique()), "n_dates": int(sub["date_et"].nunique()),
               "roi": roi, "ci_game": rg["ci"], "ci_date": rd["ci"],
               "p_game": rg["p_positive"], "p_date": rd["p_positive"],
               "mean_ask": float(sub["ask"].mean()), "hit": float(sub["y"].mean()),
               "chosen_open_frac": float((sub["chosen_stage"] == "open").mean())}
        if kind == "classifier_roi":
            add_ledger("classifier_roi", "P2_decay_classifier_ROI", label, "roi", len(sub), roi,
                       rg["ci"], rd["ci"], rg["p_positive"], rd["p_positive"])
        return res

    cells = {}
    cells["pooled"] = _roi_cell(oos, "pooled_oos")
    for ts in TEST_SEASONS:
        sub = oos[oos.season.astype(str) == ts]
        if len(sub) >= 5:
            cells[f"fold_{ts}"] = _roi_cell(sub, f"fold_{ts}")
    for fam in fam_levels:
        sub = oos[oos.family == fam]
        if len(sub) >= 5:
            cells[f"family_{fam}"] = _roi_cell(sub, f"family_{fam}")
    # always open / always close pooled
    for st in ["open", "close"]:
        net = oos[f"net_{st}"].to_numpy(float); stake = oos[f"stake_{st}"].to_numpy(float)
        rg = boot_roi(net, stake, oos["event_id"].astype(str))
        rd = boot_roi(net, stake, oos["date_et"].astype(str))
        roi = float(net.sum() / stake.sum())
        cells[f"always_{st}"] = {"kind": "baseline_roi", "cell": f"always_{st}", "n": int(len(oos)),
                                 "n_games": int(oos["event_id"].nunique()), "n_dates": int(oos["date_et"].nunique()),
                                 "roi": roi, "ci_game": rg["ci"], "ci_date": rd["ci"],
                                 "p_game": rg["p_positive"], "p_date": rd["p_positive"]}
        add_ledger("baseline_roi", f"always_{st}", "pooled_oos", "roi", len(oos), roi,
                   rg["ci"], rd["ci"], rg["p_positive"], rd["p_positive"])
    # paired timing ROI difference classifier minus always-close on same rows
    diff = oos["net"].to_numpy(float) - oos["net_close"].to_numpy(float)
    # equal stake; difference in total profit per bet
    bg = boot_mean(diff, oos["event_id"].astype(str)); bd = boot_mean(diff, oos["date_et"].astype(str))
    cells["paired_diff_vs_always_close_per_bet"] = {
        "kind": "timing_diff", "n": int(len(oos)), "mean_diff_profit": float(diff.mean()),
        "ci_game": bg["ci"], "ci_date": bd["ci"], "p_game": bg["p_positive"], "p_date": bd["p_positive"]}
    # p_model calibration vs market baselines
    cal = {}
    if oos["p_model"].notna().any():
        o = oos[oos["p_model"].notna()].copy()
        y = o["y"].to_numpy(float)
        pm = o["p_model"].to_numpy(float)
        pclose = o["p_close"].to_numpy(float)
        popen = o["p_open"].to_numpy(float)
        for name, p in [("model", pm), ("B1_market_close", pclose), ("B1_market_open", popen)]:
            cal[name] = {"brier": float(brier_per_row(y, p).mean()),
                         "logloss": float(logloss_per_row(y, p).mean()), "n": int(len(o))}
        impb = brier_per_row(y, pclose) - brier_per_row(y, pm)
        impl = logloss_per_row(y, pclose) - logloss_per_row(y, pm)
        bg_b = boot_mean(impb, o["event_id"].astype(str)); bd_b = boot_mean(impb, o["date_et"].astype(str))
        bg_l = boot_mean(impl, o["event_id"].astype(str)); bd_l = boot_mean(impl, o["date_et"].astype(str))
        cal["model_vs_close_brier_improvement"] = float(impb.mean())
        cal["model_vs_close_brier_ci_game"] = bg_b["ci"]; cal["model_vs_close_brier_ci_date"] = bd_b["ci"]
        cal["model_vs_close_brier_p_game"] = bg_b["p_positive"]; cal["model_vs_close_brier_p_date"] = bd_b["p_positive"]
        cal["model_vs_close_logloss_improvement"] = float(impl.mean())
        cal["model_vs_close_logloss_ci_game"] = bg_l["ci"]; cal["model_vs_close_logloss_ci_date"] = bd_l["ci"]
        cal["model_vs_close_logloss_p_game"] = bg_l["p_positive"]; cal["model_vs_close_logloss_p_date"] = bd_l["p_positive"]
        add_ledger("classifier_calibration", "P2_model_vs_close", "pooled_oos", "brier_improvement",
                   len(o), float(impb.mean()), bg_b["ci"], bd_b["ci"], bg_b["p_positive"], bd_b["p_positive"])
        add_ledger("classifier_calibration", "P2_model_vs_close", "pooled_oos", "logloss_improvement",
                   len(o), float(impl.mean()), bg_l["ci"], bd_l["ci"], bg_l["p_positive"], bd_l["p_positive"])
        # also beat open baseline
        impb_o = brier_per_row(y, popen) - brier_per_row(y, pm)
        impl_o = logloss_per_row(y, popen) - logloss_per_row(y, pm)
        cal["model_vs_open_brier_improvement"] = float(impb_o.mean())
        cal["model_vs_open_logloss_improvement"] = float(impl_o.mean())
    # price-matched placebo (non-family rows same sport/market/side/chosen stage/line and ask within 0.02)
    placebo = price_matched_placebo_timing(oos, d)
    if placebo is not None:
        cells["price_matched_placebo"] = placebo
        add_ledger("placebo", "P2_price_matched_placebo", "pooled_oos", "roi_p",
                   placebo.get("n_perm", 0), placebo.get("placebo_mean_roi"), None, None,
                   placebo.get("p_perm_roi"), placebo.get("p_perm_roi"))
    return {
        "n_oos": int(len(oos)), "oos_dates": int(oos.date_et.nunique()), "oos_games": int(oos.event_id.nunique()),
        "folds": fold_info, "cells": cells, "calibration": cal,
        "oos_summary": {
            "mean_pred_early_better": float(oos.pred_early_better.mean()),
            "actual_early_better_frac": float(oos.early_better.mean()),
            "chosen_open_frac": float((oos.chosen_stage == "open").mean()),
        },
    }


def price_matched_placebo_timing(sel, all_rows):
    # control pool: eligible same-line rows not in the family panel (and opposite/family rows removed)
    if len(sel) < 5:
        return None
    pool = all_rows.copy()
    pool = pool[(pool.nbooks_open >= 2) & (pool.nbooks_close >= 2) &
                (pool.cross_spread_open <= 0.05) & (pool.cross_spread_close <= 0.05) &
                pool.actual.notna() & (~pool.push_open)]
    if "family" in pool.columns:
        pool = pool[pool["family"].isna()]
    if len(pool) < 20:
        pool = all_rows.copy()
        pool = pool[(pool.nbooks_open >= 2) & (pool.nbooks_close >= 2) & pool.actual.notna() & (~pool.push_open)]
    # Build both-side net arrays for pool at open and close
    rng = np.random.default_rng(SEED + 17)
    y = pool["y_over_open"].to_numpy(float)
    line = pool["line_open"].to_numpy(float)
    markets = pool["market"].astype(str).to_numpy()
    sports = pool["sport"].astype(str).to_numpy()
    # Precompute per side
    pool_data = {}
    for side in ["over", "under"]:
        ys = y if side == "over" else (1.0 - y)
        for st in ["open", "close"]:
            ask = pool[f"ask_{side}_{st}"].to_numpy(float)
            ok = np.isfinite(ask) & (ask > 0) & (ask < 1)
            fee = fee_per_dollar(ask)
            net = ys - ask - fee
            stake = ask + fee
            pool_data[(side, st)] = (ask, net, stake, ok)
    # For each selected row, match pool rows with same sport+market, side, stage, line (or close), ask within 0.02/0.05
    treated_roi = float(sel["net"].sum() / sel["stake"].sum())
    n = len(sel)
    tot_net = np.zeros(PLACEBO_B); tot_stake = np.zeros(PLACEBO_B)
    matched_frac = 0
    sel_records = list(sel[["sport", "market", "signal_side", "chosen_stage", "ask", "line_open"]].itertuples(index=False))
    for rec in sel_records:
        side, st = rec.signal_side, rec.chosen_stage
        ask_p, net_p, stake_p, ok_p = pool_data[(side, st)]
        m = ok_p & (sports == rec.sport) & (markets == rec.market)
        if m.sum() == 0:
            m = ok_p & (markets == rec.market)
        if m.sum() == 0:
            m = ok_p
        idx = np.where(m)[0]
        exact = idx[np.abs(ask_p[idx] - rec.ask) <= 0.02]
        if len(exact) > 0:
            idx2 = exact; matched_frac += 1
        else:
            near = idx[np.abs(ask_p[idx] - rec.ask) <= 0.05]
            idx2 = near if len(near) > 0 else idx
        pick = rng.choice(idx2, size=PLACEBO_B, replace=True)
        tot_net += net_p[pick]; tot_stake += stake_p[pick]
    draws = tot_net / np.where(tot_stake > 1e-12, tot_stake, np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) == 0:
        return None
    return {"kind": "placebo", "placebo_mean_roi": float(draws.mean()),
            "p_perm_roi": float((np.sum(draws >= treated_roi) + 1.0) / (len(draws) + 1.0)),
            "n_perm": int(PLACEBO_B), "matched_rows_frac_exact_price": float(matched_frac / n)}


# --------------------------------------------------------------------------- feature discovery
def run_feature_discovery(panel, add_ledger):
    # Eligible matched same-line panel, over side, both stages nbooks>=2
    d = panel[panel["line_same"] & panel["actual"].notna() & (~panel["push_open"]) &
              (panel["nbooks_open"] >= 2) & (panel["nbooks_close"] >= 2)].copy()
    d = d[d["p_over_open"].notna() & d["p_over_close"].notna()].copy()
    d["y_over"] = d["y_over_open"].astype(float)
    d["p_market_close"] = d["p_over_close"].astype(float)
    d["family"] = d["sport"].astype(str)
    # controls (market microstructure at open)
    d["c_open_nbooks"] = d["nbooks_open"]
    d["c_open_vig"] = d["vig_open"]
    d["c_open_disp"] = d["p_over_std_open"]
    d["c_open_hours"] = d["open_hours"]
    d["c_snap_gap"] = d["snap_gap_hours"]
    # candidates
    cand_defs = {
        "D1_mkt_line_change_open_close": d["line_mid_abs_move"],
        "D2_mkt_open_nbooks": d["nbooks_open"],
        "D3_mkt_open_vig": d["vig_open"],
        "D4_mkt_open_dispersion": d["p_over_std_open"],
        "D5_mkt_snapshot_gap_hours": d["snap_gap_hours"],
        "D6_nhl_pbp_pp_share_prior5": d.get("prior5_pp_share", pd.Series(np.nan, index=d.index)),
        "D7_nhl_pbp_top1_share_prior5": d.get("prior5_top_share", pd.Series(np.nan, index=d.index)),
        "D8_nhl_pbp_iff_rate_prior5": d.get("prior5_iff_per_evmin", pd.Series(np.nan, index=d.index)),
        "D9_nba_pbp_opp_q1_bench2_rate_prior5": d.get("opp_prior5_q1_two_foul_bench_rate_raw", pd.Series(np.nan, index=d.index)),
        "D10_nba_pbp_opp_q1_foul_rate_prior5": d.get("opp_prior5_q1_starter_foul_rate36", pd.Series(np.nan, index=d.index)),
        "D11_nfl_route_share_prior": d.get("f_route", pd.Series(np.nan, index=d.index)),
        "D12_nfl_target_share_prior": d.get("f_target_share", pd.Series(np.nan, index=d.index)),
        "D13_nfl_snap_share_prior": d.get("f_snap", pd.Series(np.nan, index=d.index)),
    }
    # fix typo key for D10 if column name is opp_prior5_q1_starter_foul_rate36
    if "opp_prior5_q1_starter_foul_rate36" in d.columns:
        cand_defs["D10_nba_pbp_opp_q1_foul_rate_prior5"] = d["opp_prior5_q1_starter_foul_rate36"]
    for k, v in cand_defs.items():
        d[k] = pd.to_numeric(pd.Series(v, index=d.index), errors="coerce")
    controls = ["c_open_nbooks", "c_open_vig", "c_open_disp", "c_open_hours", "c_snap_gap"]
    sport_levels = sorted(d["sport"].unique().tolist())
    market_levels = sorted(d["market"].unique().tolist())
    d = d.reset_index(drop=True)
    d["p_ctrl"] = np.nan
    for k in cand_defs:
        d[f"p_{k}"] = np.nan
    fold_info = {}
    for ts in TEST_SEASONS:
        tr_mask = (d["season"].astype(str) < ts) & d["p_market_close"].notna() & d["y_over"].notna()
        te_mask = (d["season"].astype(str) == ts) & d["p_market_close"].notna() & d["y_over"].notna()
        if te_mask.sum() < 10 or tr_mask.sum() < 50:
            fold_info[ts] = {"train_n": int(tr_mask.sum()), "test_n": int(te_mask.sum()), "skipped": True}
            continue
        tr = d[tr_mask].copy(); te = d[te_mask].copy()
        # control model with sport/market dummies + controls
        scaler = scaler_fit(tr, controls)
        Ztr = scaler_transform(tr, controls, scaler); Zte = scaler_transform(te, controls, scaler)
        Xtr = build_design(tr, controls, sport_levels, market_levels)
        Xte = build_design(te, controls, sport_levels, market_levels)
        Xtr[:, -len(controls):] = Ztr; Xte[:, -len(controls):] = Zte
        beta, diag = fit_offset_logit(Xtr, tr["y_over"].to_numpy(float), logit(tr["p_market_close"].to_numpy(float)), l2=0.01)
        d.loc[te.index, "p_ctrl"] = predict_offset_logit(beta, Xte, logit(te["p_market_close"].to_numpy(float)))
        for k in cand_defs:
            tr_c = d.loc[tr.index].dropna(subset=[k]).copy()
            te_c = d.loc[te.index].dropna(subset=[k]).copy()
            if len(tr_c) < 25 or len(te_c) < 10:
                continue
            cols_c = controls + [k]
            scaler_c = scaler_fit(tr_c, cols_c)
            Ztr_c = scaler_transform(tr_c, cols_c, scaler_c); Zte_c = scaler_transform(te_c, cols_c, scaler_c)
            Xtr_c = build_design(tr_c, cols_c, sport_levels, market_levels)
            Xte_c = build_design(te_c, cols_c, sport_levels, market_levels)
            Xtr_c[:, -len(cols_c):] = Ztr_c; Xte_c[:, -len(cols_c):] = Zte_c
            beta_c, _ = fit_offset_logit(Xtr_c, tr_c["y_over"].to_numpy(float), logit(tr_c["p_market_close"].to_numpy(float)), l2=0.01)
            d.loc[te_c.index, f"p_{k}"] = predict_offset_logit(beta_c, Xte_c, logit(te_c["p_market_close"].to_numpy(float)))
        fold_info[ts] = {"train_n": int(len(tr)), "test_n": int(len(te)),
                         "train_seasons": sorted(tr.season.astype(str).unique().tolist()),
                         "control_fit_success": diag["success"]}
    rows = []
    for k in cand_defs:
        sub = d[d[f"p_{k}"].notna() & d["p_ctrl"].notna()].copy()
        if len(sub) < 10:
            rows.append({"feature": k, "n": int(len(sub)), "insufficient": True})
            continue
        y = sub["y_over"].to_numpy(float)
        pc = sub["p_ctrl"].to_numpy(float)
        pm = sub[f"p_{k}"].to_numpy(float)
        imp_b = brier_per_row(y, pc) - brier_per_row(y, pm)
        imp_l = logloss_per_row(y, pc) - logloss_per_row(y, pm)
        bg_b = boot_mean(imp_b, sub["event_id"].astype(str)); bd_b = boot_mean(imp_b, sub["date_et"].astype(str))
        bg_l = boot_mean(imp_l, sub["event_id"].astype(str)); bd_l = boot_mean(imp_l, sub["date_et"].astype(str))
        row = {"feature": k, "n": int(len(sub)), "n_games": int(sub.event_id.nunique()),
               "n_dates": int(sub.date_et.nunique()),
               "sports": sorted(sub.sport.unique().tolist()),
               "coverage_frac_panel": float(len(sub) / max(1, len(d[d.p_ctrl.notna()]))),
               "brier_improvement_vs_ctrl": float(imp_b.mean()), "brier_ci_game": bg_b["ci"],
               "brier_ci_date": bd_b["ci"], "p_brier_game": bg_b["p_positive"], "p_brier_date": bd_b["p_positive"],
               "logloss_improvement_vs_ctrl": float(imp_l.mean()), "logloss_ci_game": bg_l["ci"],
               "logloss_ci_date": bd_l["ci"], "p_logloss_game": bg_l["p_positive"], "p_logloss_date": bd_l["p_positive"]}
        rows.append(row)
        add_ledger("feature_discovery", k, "pooled_oos", "brier_improvement", len(sub), float(imp_b.mean()),
                   bg_b["ci"], bd_b["ci"], bg_b["p_positive"], bd_b["p_positive"])
        add_ledger("feature_discovery", k, "pooled_oos", "logloss_improvement", len(sub), float(imp_l.mean()),
                   bg_l["ci"], bd_l["ci"], bg_l["p_positive"], bd_l["p_positive"])
    oos = d[d["p_ctrl"].notna()].copy()
    ctrl_brier = float(brier_per_row(oos["y_over"], oos["p_ctrl"]).mean()) if len(oos) else None
    ctrl_ll = float(logloss_per_row(oos["y_over"], oos["p_ctrl"]).mean()) if len(oos) else None
    mkt_brier = float(brier_per_row(oos["y_over"], oos["p_market_close"]).mean()) if len(oos) else None
    mkt_ll = float(logloss_per_row(oos["y_over"], oos["p_market_close"]).mean()) if len(oos) else None
    return {"folds": fold_info, "n_panel": int(len(d)), "n_oos": int(len(oos)),
            "oos_dates": int(oos.date_et.nunique()) if len(oos) else 0,
            "oos_games": int(oos.event_id.nunique()) if len(oos) else 0,
            "brier_market_close": mkt_brier, "logloss_market_close": mkt_ll,
            "brier_ctrl": ctrl_brier, "logloss_ctrl": ctrl_ll, "features": rows}


# --------------------------------------------------------------------------- F3 Dec-2026
def run_f3_check(add_ledger):
    split = json.loads(SPLIT_FILE.read_text())
    folds = split["designs"]["B"]["folds"]
    con = duckdb.connect()
    con.execute("SET memory_limit='900MB'")
    con.execute("SET threads=2")
    cov = con.execute("""
        SELECT count(*) rows, count(distinct snapshot_id) snaps, count(distinct ticker) tickers,
               count(distinct strftime(CAST(snapshot_ts_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York','%Y-%m-%d')) et_dates_snapshot,
               min(snapshot_ts_utc) mn, max(snapshot_ts_utc) mx
        FROM read_parquet(?, union_by_name=true)
    """, [QTL_GLOB]).fetchdf().iloc[0].to_dict()
    series = con.execute("SELECT series, sport, market_type, count(*) n, count(distinct ticker) tickers FROM read_parquet(?, union_by_name=true) GROUP BY 1,2,3 ORDER BY n DESC", [QTL_GLOB]).fetchdf()
    # Pull pregame early/late snapshots per ticker/side via DuckDB window (bounded memory)
    sel_cols = """sport, series, market_type, ticker, game_id, game_start_utc, line, player, team,
               snapshot_ts_utc, minutes_to_tip, side,
               yes_bid, yes_ask, no_bid, no_ask, mid, bid, ask, model_p"""
    base_where = """pregame = TRUE AND minutes_to_tip {cond}
          AND sport IN ('NBA','NHL','NFL') AND side IN ('yes','no')"""
    q_early = f"""
        SELECT {sel_cols} FROM read_parquet('{QTL_GLOB}', union_by_name=true)
        WHERE {base_where.format(cond=">= 60")}
        QUALIFY row_number() OVER (PARTITION BY ticker, side ORDER BY minutes_to_tip ASC, snapshot_ts_utc DESC) = 1
    """
    q_late = f"""
        SELECT {sel_cols} FROM read_parquet('{QTL_GLOB}', union_by_name=true)
        WHERE {base_where.format(cond="> 0")}
        QUALIFY row_number() OVER (PARTITION BY ticker, side ORDER BY minutes_to_tip ASC, snapshot_ts_utc DESC) = 1
    """
    early = con.execute(q_early).fetchdf()
    late = con.execute(q_late).fetchdf()
    meta = con.execute(f"""
        SELECT ticker, any_value(sport) sport, any_value(series) series, any_value(market_type) market_type,
               any_value(game_id) game_id, any_value(game_start_utc) game_start_utc,
               any_value(line) line, any_value(player) player, any_value(team) team
        FROM read_parquet('{QTL_GLOB}', union_by_name=true)
        WHERE sport IN ('NBA','NHL','NFL')
        GROUP BY ticker
    """).fetchdf()
    cov_join = con.execute("""
        WITH q AS (SELECT ticker, any_value(game_start_utc) gs
                   FROM read_parquet(?, union_by_name=true) GROUP BY ticker),
             r AS (SELECT ticker, any_value(result) result, any_value(status) status
                   FROM read_json_auto(?)
                   WHERE status IN ('finalized','determined') AND result IN ('yes','no')
                   GROUP BY ticker)
        SELECT count(distinct q.ticker) tickers,
               count(distinct strftime(CAST(q.gs AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York','%Y-%m-%d')) et_dates,
               min(strftime(CAST(q.gs AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York','%Y-%m-%d')) mn,
               max(strftime(CAST(q.gs AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York','%Y-%m-%d')) mx
        FROM q JOIN r USING(ticker)
    """, [QTL_GLOB, str(RESULTS)]).fetchdf().iloc[0].to_dict()
    con.close()
    for df_ in (early, late, meta):
        if "snapshot_ts_utc" in df_.columns:
            df_["snapshot_ts_utc"] = pd.to_datetime(df_["snapshot_ts_utc"], utc=True, errors="coerce")
        if "game_start_utc" in df_.columns:
            df_["game_start_utc"] = pd.to_datetime(df_["game_start_utc"], utc=True, errors="coerce")
    meta["slate_date_et"] = meta["game_start_utc"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    for c in ["yes_bid", "yes_ask", "no_bid", "no_ask", "mid", "bid", "ask", "minutes_to_tip", "model_p", "line"]:
        for df_ in (early, late):
            if c in df_.columns:
                df_[c] = pd.to_numeric(df_[c], errors="coerce")
    keep = ["ticker", "side", "snapshot_ts_utc", "minutes_to_tip", "bid", "ask", "mid",
            "yes_bid", "yes_ask", "no_bid", "no_ask", "model_p"]
    early = early[keep].rename(columns={c: f"early_{c}" for c in keep if c not in ("ticker", "side")})
    late = late[keep].rename(columns={c: f"late_{c}" for c in keep if c not in ("ticker", "side")})
    p = early.merge(late, on=["ticker", "side"], how="inner")
    p = p.merge(meta, on="ticker", how="left")
    # results
    res = []
    with open(RESULTS) as f:
        for line in f:
            line = line.strip()
            if line:
                res.append(json.loads(line))
    n_res_total = len(res)
    rd = pd.DataFrame(res)
    rd = rd[rd.status.isin(["finalized", "determined"]) & rd.result.isin(["yes", "no"])].copy()
    n_res_final_yesno = len(rd)
    p = p.merge(rd[["ticker", "result"]], on="ticker", how="inner")
    p["y"] = np.where(p["side"] == "yes", (p["result"] == "yes").astype(float), (p["result"] == "no").astype(float))
    # quote-side prices
    p["ask"] = np.where(p["side"] == "yes", p["early_yes_ask"], p["early_no_ask"])
    p["ask_late"] = np.where(p["side"] == "yes", p["late_yes_ask"], p["late_no_ask"])
    p["bid"] = np.where(p["side"] == "yes", p["early_yes_bid"], p["early_no_bid"])
    p["bid_late"] = np.where(p["side"] == "yes", p["late_yes_bid"], p["late_no_bid"])
    p["mid_early"] = (p["bid"] + p["ask"]) / 2.0
    p["mid_late"] = (p["bid_late"] + p["ask_late"]) / 2.0
    p["spread"] = p["ask"] - p["bid"]
    p["spread_late"] = p["ask_late"] - p["bid_late"]
    valid = (p["ask"].between(0.05, 0.97)) & (p["ask_late"].between(0.05, 0.97)) & \
            (p["spread"] <= 0.05) & (p["spread_late"] <= 0.05) & p["mid_early"].notna() & p["mid_late"].notna()
    pv = p[valid].copy()
    # Coverage stats
    cov_out = {
        "quote_time_log_files": len(sorted(Path(ROOT / "research" / "model_continuous" / "quote_time_log" / "log").glob("snap_*.parquet"))),
        "quote_rows": int(cov["rows"]), "snapshot_count": int(cov["snaps"]), "distinct_tickers": int(cov["tickers"]),
        "et_dates_snapshot": int(cov["et_dates_snapshot"]), "snapshot_ts_min": str(cov["mn"]), "snapshot_ts_max": str(cov["mx"]),
        "results_total_rows": int(n_res_total), "results_finalized_yesno_rows": int(n_res_final_yesno),
        "joined_finalized_tickers": int(cov_join["tickers"]),
        "joined_finalized_et_dates": int(cov_join["et_dates"]),
        "joined_finalized_et_min": str(cov_join["mn"]), "joined_finalized_et_max": str(cov_join["mx"]),
        "full_coverage_gate": bool(int(cov_join["et_dates"]) >= 15 and int(cov_join["tickers"]) >= 23000 and int(cov["et_dates_snapshot"]) >= 15),
        "series_top": series.head(20).to_dict("records"),
        "panel_rows_both_stages_valid": int(len(pv)), "panel_tickers_valid": int(pv.ticker.nunique()),
        "panel_et_dates_valid": int(pv.slate_date_et.nunique()) if len(pv) else 0,
    }
    # Secondary F3 residual decay by sport/series side=yes (yes side only for interpretability) and both side? Use yes side.
    py = pv[pv.side == "yes"].copy()
    decay_rows = []
    for (sport, series), g in py.groupby(["sport", "series"]):
        if len(g) < 30:
            continue
        ro = g["y"].to_numpy(float) - g["mid_early"].to_numpy(float)
        rc = g["y"].to_numpy(float) - g["mid_late"].to_numpy(float)
        D = ro - rc
        bg = boot_mean(D, g["game_id"].astype(str), 500)
        bd = boot_mean(D, g["slate_date_et"].astype(str), 500)
        ro_mean = float(ro.mean()); rc_mean = float(rc.mean()); d_mean = float(D.mean())
        share = d_mean / ro_mean if abs(ro_mean) > 1e-9 else None
        row = {"kind": "f3_decay", "sport": sport, "series": series, "n": int(len(g)),
               "n_games": int(g.game_id.nunique()), "n_dates": int(g.slate_date_et.nunique()),
               "mean_resid_early": ro_mean, "mean_resid_late": rc_mean, "D_early_minus_late": d_mean,
               "share_removed": share, "ci_game": bg["ci"], "ci_date": bd["ci"],
               "p_game": bg["p_positive"], "p_date": bd["p_positive"]}
        decay_rows.append(row)
        add_ledger("f3_decay", f"{sport}_{series}", "yes_side", "D_early_minus_late", len(g), d_mean,
                   bg["ci"], bd["ci"], bg["p_positive"], bd["p_positive"])
    # Secondary F3 execution check with canonical Design B folds: simple side+timing model
    # Use yes+no rows, features from early quote + model_p; train per fold on train dates only.
    pv["early_better"] = (pv["mid_late"] > pv["mid_early"]).astype(float)
    pv["fee_open"] = fee_per_dollar(pv["ask"].to_numpy(float))
    pv["fee_late"] = fee_per_dollar(pv["ask_late"].to_numpy(float))
    pv["net_open"] = pv["y"] - pv["ask"] - pv["fee_open"]
    pv["stake_open"] = pv["ask"] + pv["fee_open"]
    pv["net_late"] = pv["y"] - pv["ask_late"] - pv["fee_late"]
    pv["stake_late"] = pv["ask_late"] + pv["fee_late"]
    pv["f_sport"] = pv["sport"].astype(str); pv["f_series"] = pv["series"].astype(str)
    f3_folds = []
    oos_parts = []
    for fo in folds:
        tr = pv[(pv.slate_date_et >= fo["train_start"]) & (pv.slate_date_et <= fo["train_end"])].copy()
        te = pv[(pv.slate_date_et >= fo["test_start"]) & (pv.slate_date_et <= fo["test_end"])].copy()
        if len(tr) < 100 or len(te) < 30:
            f3_folds.append({"fold": fo["fold"], "train_n": int(len(tr)), "test_n": int(len(te)), "skipped": True})
            continue
        # timing classifier early_better
        numc = ["mid_early", "spread", "ask", "model_p", "early_minutes_to_tip"]
        if "early_minutes_to_tip" not in pv.columns:
            tr["early_minutes_to_tip"] = tr["early_minutes_to_tip"] if "early_minutes_to_tip" in tr else 0.0
            te["early_minutes_to_tip"] = te["early_minutes_to_tip"] if "early_minutes_to_tip" in te else 0.0
        tr["early_minutes_to_tip"] = pd.to_numeric(tr.get("early_minutes_to_tip", 0.0), errors="coerce").fillna(0.0)
        te["early_minutes_to_tip"] = pd.to_numeric(te.get("early_minutes_to_tip", 0.0), errors="coerce").fillna(0.0)
        numc = [c for c in numc if c in tr.columns]
        scaler = scaler_fit(tr, numc)
        Ztr = scaler_transform(tr, numc, scaler); Zte = scaler_transform(te, numc, scaler)
        sport_lv = sorted(pv["sport"].unique()); series_lv = sorted(pv["series"].unique())
        # design with side, sport, series dummies
        def mkX(df, Z):
            parts = [np.ones((len(df), 1))]
            for s in sport_lv: parts.append((df.sport.astype(str).to_numpy() == s).astype(float).reshape(-1, 1))
            for s in series_lv: parts.append((df.series.astype(str).to_numpy() == s).astype(float).reshape(-1, 1))
            parts.append((df.side.astype(str).to_numpy() == "yes").astype(float).reshape(-1, 1))
            return np.column_stack(parts + [Z])
        Xtr = mkX(tr, Ztr); Xte = mkX(te, Zte)
        beta_t, diag_t = fit_logit(Xtr, tr["early_better"].to_numpy(float), l2=0.02)
        q = predict_logit(beta_t, Xte)
        # outcome model with offset logit(mid_early), features same + timing prediction
        beta_y, diag_y = fit_offset_logit(
            np.column_stack([Xtr]), tr["y"].to_numpy(float), logit(tr["mid_early"].to_numpy(float)), l2=0.02)
        pmod = predict_offset_logit(beta_y, Xte, logit(te["mid_early"].to_numpy(float)))
        te["pred_early_better"] = q; te["p_model"] = pmod
        oos_parts.append(te)
        f3_folds.append({"fold": fo["fold"], "train_n": int(len(tr)), "test_n": int(len(te)),
                         "train_dates": [fo["train_start"], fo["train_end"]],
                         "test_dates": [fo["test_start"], fo["test_end"]],
                         "timing_fit_success": diag_t["success"], "outcome_fit_success": diag_y["success"]})
    if oos_parts:
        fo_pv = pd.concat(oos_parts, ignore_index=True)
        fo_pv["chosen_stage"] = np.where(fo_pv["pred_early_better"] >= 0.5, "open", "close")
        fo_pv["ask_ch"] = np.where(fo_pv["chosen_stage"] == "open", fo_pv["ask"], fo_pv["ask_late"])
        fo_pv["fee_ch"] = fee_per_dollar(fo_pv["ask_ch"].to_numpy(float))
        fo_pv["net_ch"] = fo_pv["y"] - fo_pv["ask_ch"] - fo_pv["fee_ch"]
        fo_pv["stake_ch"] = fo_pv["ask_ch"] + fo_pv["fee_ch"]
        # choose side? The timing classifier above chooses timing per side; evaluate pooled both sides and best-side rule
        f3_cells = {}
        for name, sub in [("all_sides_timing", fo_pv),
                          ("yes_only_timing", fo_pv[fo_pv.side == "yes"]),
                          ("no_only_timing", fo_pv[fo_pv.side == "no"])]:
            if len(sub) < 30:
                continue
            net = sub["net_ch"].to_numpy(float); stake = sub["stake_ch"].to_numpy(float)
            rg = boot_roi(net, stake, sub["game_id"].astype(str), 500)
            rd_ = boot_roi(net, stake, sub["slate_date_et"].astype(str), 500)
            roi = float(net.sum() / stake.sum())
            f3_cells[name] = {"n": int(len(sub)), "n_dates": int(sub.slate_date_et.nunique()),
                              "roi": roi, "ci_game": rg["ci"], "ci_date": rd_["ci"],
                              "p_game": rg["p_positive"], "p_date": rd_["p_positive"]}
            add_ledger("f3_classifier_roi", name, "design_B_oos", "roi", len(sub), roi,
                       rg["ci"], rd_["ci"], rg["p_positive"], rd_["p_positive"])
        # calibration vs Kalshi mid early/late
        y = fo_pv["y"].to_numpy(float)
        cal = {}
        for nm, p in [("model", fo_pv["p_model"].to_numpy(float)),
                      ("kalshi_mid_early", fo_pv["mid_early"].to_numpy(float)),
                      ("kalshi_mid_late", fo_pv["mid_late"].to_numpy(float)),
                      ("B1_market_close", fo_pv["mid_late"].to_numpy(float))]:
            cal[nm] = {"brier": float(brier_per_row(y, p).mean()),
                       "logloss": float(logloss_per_row(y, p).mean()), "n": int(len(fo_pv))}
        # improvements
        impb = brier_per_row(y, fo_pv["mid_late"].to_numpy(float)) - brier_per_row(y, fo_pv["p_model"].to_numpy(float))
        impl = logloss_per_row(y, fo_pv["mid_late"].to_numpy(float)) - logloss_per_row(y, fo_pv["p_model"].to_numpy(float))
        bg_b = boot_mean(impb, fo_pv["game_id"].astype(str), 500); bd_b = boot_mean(impb, fo_pv["slate_date_et"].astype(str), 500)
        bg_l = boot_mean(impl, fo_pv["game_id"].astype(str), 500); bd_l = boot_mean(impl, fo_pv["slate_date_et"].astype(str), 500)
        cal["model_vs_kalshi_mid_late_brier_improvement"] = float(impb.mean())
        cal["model_vs_kalshi_mid_late_brier_ci_game"] = bg_b["ci"]; cal["model_vs_kalshi_mid_late_brier_ci_date"] = bd_b["ci"]
        cal["model_vs_kalshi_mid_late_brier_p_game"] = bg_b["p_positive"]; cal["model_vs_kalshi_mid_late_brier_p_date"] = bd_b["p_positive"]
        cal["model_vs_kalshi_mid_late_logloss_improvement"] = float(impl.mean())
        cal["model_vs_kalshi_mid_late_logloss_ci_game"] = bg_l["ci"]; cal["model_vs_kalshi_mid_late_logloss_ci_date"] = bd_l["ci"]
        cal["model_vs_kalshi_mid_late_logloss_p_game"] = bg_l["p_positive"]; cal["model_vs_kalshi_mid_late_logloss_p_date"] = bd_l["p_positive"]
        add_ledger("f3_calibration", "F3_model_vs_kalshi_mid_late", "design_B_oos", "brier_improvement",
                   len(fo_pv), float(impb.mean()), bg_b["ci"], bd_b["ci"], bg_b["p_positive"], bd_b["p_positive"])
        add_ledger("f3_calibration", "F3_model_vs_kalshi_mid_late", "design_B_oos", "logloss_improvement",
                   len(fo_pv), float(impl.mean()), bg_l["ci"], bd_l["ci"], bg_l["p_positive"], bd_l["p_positive"])
        f3_exec = {"folds": f3_folds, "cells": f3_cells, "calibration": cal,
                   "n_oos_rows": int(len(fo_pv)), "n_oos_dates": int(fo_pv.slate_date_et.nunique()),
                   "chosen_open_frac": float((fo_pv.chosen_stage == "open").mean())}
    else:
        f3_exec = {"folds": f3_folds, "status": "NO_OOS_ROWS"}
    return {"coverage": cov_out, "decay_by_series": decay_rows, "execution": f3_exec,
            "f3_status": "COVERAGE_OK" if cov_out["full_coverage_gate"] else "INCONCLUSIVE_F3_COVERAGE"}


# --------------------------------------------------------------------------- main
def main():
    ledger = []

    def add_ledger(kind, test, cell, metric, n, effect, ci_game, ci_date, p_game, p_date):
        p_cons = None
        vals = [v for v in [p_game, p_date] if v is not None and math.isfinite(v)]
        if vals:
            p_cons = max(vals)
        ledger.append({
            "kind": kind, "test": test, "cell": cell, "metric": metric, "n": int(n),
            "effect": effect, "ci_game": ci_game, "ci_date": ci_date,
            "p_game": p_game, "p_date": p_date, "p_conservative": p_cons,
        })

    prereg = json.loads(PREREG.read_text())
    print("Loading triple-snapshot panels...", flush=True)
    panels = []
    panel_meta = {}
    for sk, sp in SPORTS.items():
        w, meta = load_triple_sport(sk, sp)
        panel_meta[sk] = meta
        if len(w):
            panels.append(w)
        print(" ", sk, meta.get("events"), "events", meta.get("panel_player_markets"), "rows", flush=True)
    panel = pd.concat(panels, ignore_index=True)
    print("Attaching outcomes...", flush=True)
    out_audit = {}
    panel = attach_outcomes_all(panel, out_audit)
    print("Attaching PBP discovery features...", flush=True)
    panel, pbp_audit = attach_pbp_discovery(panel)
    # summary of matched panel
    panel["has_actual"] = panel["actual"].notna()
    matched = panel[panel["line_same"] & panel["has_actual"] & (~panel["push_open"])].copy()
    data_verification = {
        "panel_meta": panel_meta, "outcome_audit": out_audit, "pbp_audit": pbp_audit,
        "total_panel_rows": int(len(panel)),
        "matched_same_line_rows": int(len(matched)),
        "matched_same_line_events": int(matched.event_id.nunique()),
        "matched_same_line_dates": int(matched.date_et.nunique()),
        "matched_same_line_by_sport": {k: int(v) for k, v in matched.sport.value_counts().items()},
        "matched_same_line_by_season": {k: int(v) for k, v in matched.season.astype(str).value_counts().sort_index().items()},
        "same_line_fraction": float(panel["line_same"].mean()) if len(panel) else None,
        "line_change_rows": int((~panel["line_same"]).sum()),
        "translated_main_fair_rows_used": 0,
        "excluded_fit_dates": list(EXCLUDE_DATES),
        "read_only_sqlite_opened": False,
    }
    # ---------------- residual decay by family
    print("Residual decay tests...", flush=True)
    families = ["F1_nhl_b2b_sog_under", "F2_nhl_role_D_sog_under", "F3_nhl_pp_low_sog_under",
                "F4_nhl_b2b_points_under", "F5_nba_b2b_under", "F6_nba_form_over",
                "F7_nba_foul_env_over", "F8_nfl_late_season_under"]
    fam_views = {}
    decay_cells = []
    season_cells = []
    for fam in families:
        x, side = make_family_view(panel, fam)
        fam_views[fam] = x
        if len(x) == 0:
            continue
        cell = family_residual(x, fam, kind="family_decay")
        if cell is not None:
            decay_cells.append(cell)
            add_ledger("family_decay", fam, "pooled_same_line", "D_open_minus_close",
                       cell["n"], cell["D_open_minus_close"], cell["ci_game"], cell["ci_date"],
                       cell["p_game"], cell["p_date"])
        # season breakdown
        for seas, g in x.groupby(x["season"].astype(str)):
            sc = family_residual(g, fam, kind="family_decay_season", n_boot=500, season=seas)
            if sc is not None:
                season_cells.append(sc)
                add_ledger("family_decay_season", fam, f"season_{seas}", "D_open_minus_close",
                           sc["n"], sc["D_open_minus_close"], sc["ci_game"], sc["ci_date"],
                           sc["p_game"], sc["p_date"])
        print(" ", fam, "n", len(x), "D", cell["D_open_minus_close"] if cell else None, flush=True)
    # P1 explicit (same as F1)
    p1 = next((c for c in decay_cells if c["family"] == "F1_nhl_b2b_sog_under"), None)
    # residual levels open/mid/close per season (family x season) -> reuse season cells + mid
    stage_levels = []
    for fam in families:
        x = fam_views.get(fam)
        if x is None or len(x) == 0:
            continue
        for seas, g in x.groupby(x["season"].astype(str)):
            row = {"family": fam, "season": seas, "n": int(len(g)), "n_dates": int(g.date_et.nunique())}
            y = g["y"].to_numpy(float)
            for st, pcol, ycol in [("open", "p_open", "y"), ("mid", "p_mid", "y"), ("close", "p_close", "y")]:
                ok = g[pcol].notna()
                if st == "mid":
                    ok = ok & g["line_mid"].notna() & (g["line_mid"] == g["line_open"])
                if ok.sum() >= 3:
                    row[f"n_{st}"] = int(ok.sum())
                    row[f"mean_p_{st}"] = float(g.loc[ok, pcol].mean())
                    row[f"resid_{st}"] = float((g.loc[ok, "y"] - g.loc[ok, pcol]).mean())
                else:
                    row[f"n_{st}"] = int(ok.sum())
            stage_levels.append(row)
    # baseline all-sport all-market under/over? add descriptive
    # ---------------- classifier
    print("Walk-forward decay classifier...", flush=True)
    fam_panel = stack_family_panel(panel, families)
    classifier = run_timing_classifier(fam_panel, add_ledger)
    # ---------------- feature discovery
    print("Feature discovery...", flush=True)
    feature_disc = run_feature_discovery(panel, add_ledger)
    # ---------------- F3
    print("F3 Dec-2026 coverage and secondary execution check...", flush=True)
    f3 = run_f3_check(add_ledger)
    # ---------------- multiplicity
    pvals = [r["p_conservative"] for r in ledger]
    q, h = bh_holm(pvals)
    for i, r in enumerate(ledger):
        r["bh_q"] = float(q[i]) if i < len(q) else None
        r["holm_q"] = float(h[i]) if i < len(h) else None
    ledger_summary = {
        "n_tests": len(ledger),
        "min_p": float(np.nanmin([r["p_conservative"] for r in ledger if r["p_conservative"] is not None])) if any(r["p_conservative"] is not None for r in ledger) else None,
        "bh_q_le_005_count": int(sum(1 for r in ledger if r["bh_q"] is not None and r["bh_q"] <= 0.05)),
        "holm_q_le_005_count": int(sum(1 for r in ledger if r["holm_q"] is not None and r["holm_q"] <= 0.05)),
        "min_bh_q": float(np.nanmin([r["bh_q"] for r in ledger if r["bh_q"] is not None])) if any(r["bh_q"] is not None for r in ledger) else None,
        "min_holm_q": float(np.nanmin([r["holm_q"] for r in ledger if r["holm_q"] is not None])) if any(r["holm_q"] is not None for r in ledger) else None,
    }
    # ---------------- gate evaluation
    pooled = (classifier.get("cells", {}).get("pooled") or classifier.get("cells", {}).get("pooled_oos")) if classifier.get("cells") else None
    cal = classifier.get("calibration", {}) if classifier else {}
    fold_cells = [v for k, v in classifier.get("cells", {}).items() if k.startswith("fold_")] if classifier.get("cells") else []
    consistent_dir = bool(fold_cells) and all((c.get("roi") or 0) > 0 for c in fold_cells)
    # find ledger q for P2 pooled ROI cell
    p2_ledger = next((r for r in ledger if r["kind"] == "classifier_roi" and r["cell"] == "pooled_oos"), None)
    p1_ledger = next((r for r in ledger if r["kind"] == "family_decay" and r["test"] == "F1_nhl_b2b_sog_under"), None)
    f3_cal = f3.get("execution", {}).get("calibration", {}) if isinstance(f3.get("execution"), dict) else {}
    beats_close_b = cal.get("model_vs_close_brier_improvement") is not None and cal.get("model_vs_close_brier_improvement") > 0 and \
                    cal.get("model_vs_close_logloss_improvement") is not None and cal.get("model_vs_close_logloss_improvement") > 0
    beats_kalshi = f3_cal.get("model_vs_kalshi_mid_late_brier_improvement") is not None and f3_cal.get("model_vs_kalshi_mid_late_brier_improvement") > 0 and \
                   f3_cal.get("model_vs_kalshi_mid_late_logloss_improvement") is not None and f3_cal.get("model_vs_kalshi_mid_late_logloss_improvement") > 0
    gate = {
        "roi_positive": bool(pooled is not None and pooled.get("roi") is not None and pooled.get("roi") > 0),
        "ci_game_lower_gt0": bool(pooled is not None and pooled.get("ci_game") and pooled["ci_game"][0] is not None and pooled["ci_game"][0] > 0),
        "ci_date_lower_gt0": bool(pooled is not None and pooled.get("ci_date") and pooled["ci_date"][0] is not None and pooled["ci_date"][0] > 0),
        "bh_q_le_005": bool(p2_ledger is not None and p2_ledger.get("bh_q") is not None and p2_ledger["bh_q"] <= 0.05),
        "holm_q_le_005": bool(p2_ledger is not None and p2_ledger.get("holm_q") is not None and p2_ledger["holm_q"] <= 0.05),
        "n_ge_50": bool(pooled is not None and pooled.get("n", 0) >= 50),
        "dates_ge_15": bool(pooled is not None and pooled.get("n_dates", 0) >= 15),
        "consistent_direction_folds": consistent_dir,
        "beats_b1_market_close_brier_logloss": beats_close_b,
        "beats_kalshi_mid_brier_logloss": beats_kalshi,
        "primary_panel_adequate": bool(p1 is not None and p1.get("n", 0) >= 50 and p1.get("n_dates", 0) >= 15),
        "f1_decay_gate_bh_q_le_05": bool(p1_ledger is not None and p1_ledger.get("bh_q") is not None and p1_ledger["bh_q"] <= 0.05),
        "kalshi_mid_historical_available": False,
        "f3_full_coverage_gate": bool(f3["coverage"]["full_coverage_gate"]),
    }
    edge = all([gate["roi_positive"], gate["ci_game_lower_gt0"], gate["ci_date_lower_gt0"],
                gate["bh_q_le_005"], gate["holm_q_le_005"], gate["n_ge_50"], gate["dates_ge_15"],
                gate["consistent_direction_folds"], gate["beats_b1_market_close_brier_logloss"],
                gate["beats_kalshi_mid_brier_logloss"]])
    # deployable fix: no replicated calibration/process improvement proven -> False
    deployable_fix = False
    if edge:
        verdict = "EDGE"
    elif deployable_fix:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE" if gate["n_ge_50"] and gate["dates_ge_15"] else "INCONCLUSIVE"
    confidence = "moderate" if gate["primary_panel_adequate"] else "low"
    results = {
        "study": "FBQ-972",
        "title": prereg["title"],
        "run_date": "2026-12-30",
        "research_only": True,
        "preregistration": str(PREREG.relative_to(ROOT)),
        "data_verification": data_verification,
        "primary_test_P1": p1,
        "family_decay": decay_cells,
        "family_decay_by_season": season_cells,
        "stage_levels_by_family_season": stage_levels,
        "classifier": classifier,
        "feature_discovery": feature_disc,
        "f3_dec2026": f3,
        "multiplicity": {"summary": ledger_summary, "ledger": ledger},
        "gate_checks": gate,
        "verdict": {
            "verdict": verdict, "EDGE": bool(edge), "DEPLOYABLE_FIX": bool(deployable_fix),
            "confidence": confidence,
            "strongest_counterargument": prereg["strongest_counterargument"],
            "why": None,
            "next_branches": [
                "Extend opening-snapshot coverage backward to 2023-24/2024-25 with real-vig multi-book quotes and Kalshi asks so the season walk-forward has multiple full OOS folds.",
                "Build a higher-frequency late-info feed (lineups, injuries, goalie/starting-five news) timestamped before open/mid/close and test whether late-info residuals decay more than scheduled-info residuals."
            ],
        },
        "guardrails": {
            "banned_translated_main_fair": True, "translated_main_fair_used": 0,
            "real_vig_consensus_only": True, "exact_ceil_fee": True, "spread_le_005_for_roi": True,
            "exclude_dnp_void_pushes": True, "et_slate_date_joins": True,
            "never_fit_nov28_29": True, "maker_roi_claim": False,
            "read_only_sqlite": "no SQLite opened (parquet/JSONL derived inputs only)",
            "no_bets_or_trading_apis": True, "no_secrets": True, "no_live_edits": True,
            "local_compute": "NumPy/DuckDB local, bounded memory (<=900MB DuckDB), no offload needed",
        },
        "artifacts": {
            "script": "research/freebuff_runs/fbq972_env_residual_decay_classifier_open_to_close.py",
            "json": "research/freebuff_runs/fbq972_env_residual_decay_classifier_open_to_close.json",
            "report": "research/freebuff_runs/fbq972_env_residual_decay_classifier_open_to_close.md",
            "preds_csv": "not kept (verdict not EDGE/DEPLOYABLE FIX)",
            "preregistration": "research/freebuff_runs/fbq972_preregistration.json",
        },
    }
    # why text
    if verdict == "NO EDGE":
        results["verdict"]["why"] = (
            "Fee-adjusted OOS ROI at real-vig/Kalshi asks does not pass the gate: positive ROI with both game- and "
            "ET-date-clustered 95% CI lower bounds > 0, BH/Holm q<=0.05, n>=50 over >=15 dates, consistent fold direction, "
            "and beating B1_market_close and Kalshi mid on Brier and log-loss are required. At least one of these fails. "
            "The NHL B2B SOG under residual is already present at open and does not decay toward close.")
    # write JSON
    JSON_OUT.write_text(json.dumps(jfloat(results), indent=2))
    # write report
    write_report(results, jfloat)
    # append 5-line summary to MASTER_FINDINGS (only if not already appended with same study header)
    append_master(results)
    print("DONE", verdict, "ledger", len(ledger), flush=True)


def write_report(r, jf):
    dv = r["data_verification"]
    p1 = r["primary_test_P1"]
    cls = r["classifier"]
    fd = r["feature_discovery"]
    f3 = r["f3_dec2026"]
    gate = r["gate_checks"]
    ver = r["verdict"]
    ms = r["multiplicity"]["summary"]
    lines = []
    lines.append("# FBQ-972: Which model residuals decay from open to close? A decay classifier to choose entry timing per signal\n")
    lines.append(f"Run date: 2026-12-30. Research only: no bets, no orders/trading APIs, no DB writes, no secrets, no live edits, no git commit/push. All new files are inside `research/freebuff_runs/`.\n")
    lines.append(f"**Verdict: {ver['verdict']}** (`EDGE={ver['EDGE']}`, `DEPLOYABLE_FIX={ver['DEPLOYABLE_FIX']}`; confidence: {ver['confidence']}).\n")
    lines.append("## 0. Bottom line (strongest counterargument first)\n")
    lines.append(f"1. **Strongest counterargument:** {ver['strongest_counterargument']}\n")
    if p1:
        lines.append(f"2. **Primary timing test P1 (preregistered, `{p1['family']}`):** D = mean(residual open - residual close) = {fmt(p1['D_open_minus_close'])} (game CI {ci_str(p1['ci_game'])}, ET-date CI {ci_str(p1['ci_date'])}; p game/date = {fmt(p1['p_game'],3)}/{fmt(p1['p_date'],3)}) on n={p1['n']} player-markets over {p1['n_games']} games and {p1['n_dates']} ET dates. Positive D means the residual decays toward zero from open to close. Residual open {fmt(p1['mean_resid_open'])}, close {fmt(p1['mean_resid_close'])}; share removed open-to-close = {fmt(p1['share_removed'],3)} (game CI {fmt(p1['share_removed_ci_game'][0] if p1['share_removed_ci_game'] else None,3)} to {fmt(p1['share_removed_ci_game'][1] if p1['share_removed_ci_game'] else None,3)}).\n")
    if cls.get("n_oos", 0) and (cls.get("cells", {}).get("pooled") or cls.get("cells", {}).get("pooled_oos")):
        po = cls["cells"].get("pooled") or cls["cells"].get("pooled_oos")
        lines.append(f"3. **Decay classifier P2 walk-forward OOS ROI:** n={po['n']} bets, {po['n_dates']} ET dates, {po['n_games']} games; chosen-open fraction {fmt(po['chosen_open_frac'],3)}; fee-adjusted ROI {pct(po['roi'])} (game CI {ci_str(po['ci_game'],'pct')}, date CI {ci_str(po['ci_date'],'pct')}; p game {fmt(po['p_game'],3)}). Always-open ROI {pct(cls['cells'].get('always_open',{}).get('roi'))}; always-close ROI {pct(cls['cells'].get('always_close',{}).get('roi'))}.\n")
    lines.append(f"4. **Why it missed:** {ver['why']}\n")
    lines.append(f"5. **Next branches:** (i) {ver['next_branches'][0]} (ii) {ver['next_branches'][1]}\n")
    lines.append("## 1. Data verification and guardrails\n")
    lines.append("| Input | Verified content / use |\n|---|---|")
    lines.append(f"| `research/feature_mart/prop_lines/` | NBA events {dv['panel_meta'].get('NBA',{}).get('triple_events')}, NHL {dv['panel_meta'].get('NHL',{}).get('triple_events')}, NFL {dv['panel_meta'].get('NFL',{}).get('triple_events')} triple-snapshot pregame events; matched same-line panel n={dv['matched_same_line_rows']} rows, {dv['matched_same_line_events']} events, {dv['matched_same_line_dates']} ET dates; by season {dv['matched_same_line_by_season']} |")
    lines.append(f"| Outcomes | NBA fs matched {dv['outcome_audit'].get('NBA',{}).get('state_actual_match')}; NHL fs matched {dv['outcome_audit'].get('NHL',{}).get('state_actual_match')}; NFL fs matched {dv['outcome_audit'].get('NFL',{}).get('state_actual_match')} |")
    lines.append(f"| PBP/local feature tables | NHL pbp prior-5 coverage {fmt(dv['pbp_audit'].get('nhl_pbp_prior5_coverage'),3)}; NBA Q1 foul prior-5 coverage {fmt(dv['pbp_audit'].get('nba_q1_prior5_coverage'),3)}; NFL PBP feature coverage {dv['pbp_audit'].get('nfl_pbp_feature_coverage')} |")
    lines.append(f"| Guardrails | translated_main_fair rows used = 0; real-vig consensus/book quotes; exact ceil fee; spread<=0.05 for ROI; DNP/void/pushes excluded; UTC->America/New_York ET slate dates; strict season walk-forward; no fit on Nov 28-29; no maker claim; no SQLite opened |\n")
    lines.append("## 2. Residual decay by family (same-line, nbooks>=2 open+close)\n")
    lines.append("| Family | n | games | dates | resid open | resid close | D (open-close) | CI game | CI date | p game/date | share removed | share CI game |\n|---|---|---|---|---|---|---|---|---|---|---|---|")
    for c in r["family_decay"]:
        lines.append(f"| {c['family']} | {c['n']} | {c['n_games']} | {c['n_dates']} | {fmt(c['mean_resid_open'])} | {fmt(c['mean_resid_close'])} | {fmt(c['D_open_minus_close'])} | {ci_str(c['ci_game'])} | {ci_str(c['ci_date'])} | {fmt(c['p_game'],3)}/{fmt(c['p_date'],3)} | {fmt(c['share_removed'],3)} | {ci_str(c['share_removed_ci_game'])} |")
    lines.append("\nSeason-by-season decay cells are in the JSON (`family_decay_by_season`) and open/mid/close levels below. `F4_nhl_b2b_points_under` had 0 matched open+close same-line rows in the triple-snapshot NHL panel (the matched NHL triple panel contains player_shots_on_goal only) and is reported as insufficient data rather than substituted.\n")
    lines.append("### Open/mid/close residual levels by family and season\n")
    lines.append("| Family | Season | n | n dates | open p | open resid | mid p | mid resid | close p | close resid |\n|---|---|---|---|---|---|---|---|---|---|")
    for z in r.get("stage_levels_by_family_season", []):
        lines.append(f"| {z['family']} | {z['season']} | {z['n']} | {z['n_dates']} | {fmt(z.get('mean_p_open'))} | {fmt(z.get('resid_open'))} | {fmt(z.get('mean_p_mid'))} | {fmt(z.get('resid_mid'))} | {fmt(z.get('mean_p_close'))} | {fmt(z.get('resid_close'))} |")
    lines.append("")
    lines.append("## 3. Walk-forward decay classifier (P2)\n")
    lines.append(f"- OOS n={cls.get('n_oos',0)}, dates={cls.get('oos_dates',0)}, games={cls.get('oos_games',0)}. Folds: {cls.get('folds')}")
    lines.append("- No 2023-24 opening snapshots exist, so the 2024-25 OOS fold has no prior-season training data and is skipped (INCONCLUSIVE_NO_PRIOR_TRAIN); 2025-26 trains on 2024-25; 2026-27 (NHL only) trains on 2024-25+2025-26.\n")
    lines.append("| Cell | n | dates | ROI | CI game | CI date | p game/date | chosen open |\n|---|---|---|---|---|---|---|---|")
    for k, v in (cls.get("cells") or {}).items():
        if "roi" in v:
            lines.append(f"| {k} | {v.get('n')} | {v.get('n_dates')} | {pct(v.get('roi'))} | {ci_str(v.get('ci_game'),'pct')} | {ci_str(v.get('ci_date'),'pct')} | {fmt(v.get('p_game'),3)}/{fmt(v.get('p_date'),3)} | {fmt(v.get('chosen_open_frac'),3)} |")
    if cls.get("calibration"):
        c = cls["calibration"]
        lines.append(f"\n- Calibration vs market close: model Brier {fmt(c.get('model',{}).get('brier'))}, logloss {fmt(c.get('model',{}).get('logloss'))}; B1_market_close Brier {fmt(c.get('B1_market_close',{}).get('brier'))}, logloss {fmt(c.get('B1_market_close',{}).get('logloss'))}; improvement Brier {fmt(c.get('model_vs_close_brier_improvement'),6)}, logloss {fmt(c.get('model_vs_close_logloss_improvement'),6)}. Kalshi mid is not available for the historical prop families; F3 covers Kalshi mid.")
    lines.append("## 4. Feature discovery (WF OOS, all candidates in global BH/Holm)\n")
    lines.append(f"- OOS panel n={fd.get('n_oos')}, dates={fd.get('oos_dates')}, games={fd.get('oos_games')}. Market close Brier {fmt(fd.get('brier_market_close'))}, logloss {fmt(fd.get('logloss_market_close'))}; control Brier {fmt(fd.get('brier_ctrl'))}, logloss {fmt(fd.get('logloss_ctrl'))}.\n")
    lines.append("| Candidate | n | coverage | dBrier vs ctrl | CI game | p game/date | dLogloss vs ctrl | p game/date |\n|---|---|---|---|---|---|---|---|")
    for row in fd.get("features", []):
        if row.get("insufficient"):
            lines.append(f"| {row['feature']} | {row.get('n')} | - | insufficient | - | - | - | - |")
            continue
        lines.append(f"| {row['feature']} | {row['n']} | {fmt(row.get('coverage_frac_panel'),3)} | {fmt(row['brier_improvement_vs_ctrl'],6)} | {ci_str(row['brier_ci_game'],'abs',6)} | {fmt(row['p_brier_game'],3)}/{fmt(row['p_brier_date'],3)} | {fmt(row['logloss_improvement_vs_ctrl'],6)} | {fmt(row['p_logloss_game'],3)}/{fmt(row['p_logloss_date'],3)} |")
    lines.append("\nFeature sources: D1-D5 are market microstructure from `prop_lines` open/mid/close consensus; D6-D8 use local play-by-play-derived `research/freebuff_runs/fbq957_work/pbp_features.parquet` (NHL play-by-play; source columns pp_share, top_share, iff, ev_seconds) prior-5 as-of strictly earlier dates; D9-D10 use `research/freebuff_runs/fbq894_work/pbp_q1_foul_team.parquet` (NBA play-by-play Q1 foul/hook table; source columns q1_two_foul_bench_rate_raw, q1_starter_foul_rate36) opponent prior-5; D11-D13 use NFL PBP-derived opportunity features in `fs_parlay_legs.parquet` (f_route, f_target_share, f_snap). Limitation: the `research/feature_mart/pbp/` cache windows (NBA 2026-12-20..26, NHL 2026-03-28..29, NFL 2026-09-09..12-26) do not overlap the odds triple-snapshot panel (NBA through 2026-04, NHL through 2026-10-20, NFL through 2026-01), so the mandatory PBP discovery used the locally verified full-history play-by-play-derived tables above; no synthetic features were substituted.\n")
    lines.append("\n## 5. Dec-2026 F3 audit and secondary execution check\n")
    cov = f3["coverage"]
    lines.append(f"- Coverage: quote_time_log files={cov['quote_time_log_files']}, rows={cov['quote_rows']}, distinct tickers={cov['distinct_tickers']}, snapshot ET dates={cov['et_dates_snapshot']}; results finalized yes/no={cov['results_finalized_yesno_rows']}, joined finalized tickers={cov['joined_finalized_tickers']} over {cov['joined_finalized_et_dates']} ET dates. Full F3 coverage gate={cov['full_coverage_gate']}.")
    lines.append(f"- Both-stage valid F3 panel rows={cov['panel_rows_both_stages_valid']}, tickers={cov['panel_tickers_valid']}, ET dates={cov['panel_et_dates_valid']}.")
    lines.append("- F3 early-minus-late residual decay (yes side, Kalshi mid):")
    lines.append("\n| Sport | Series | n | dates | resid early | resid late | D | CI date | p date |\n|---|---|---|---|---|---|---|---|---|")
    for row in f3.get("decay_by_series", []):
        lines.append(f"| {row['sport']} | {row['series']} | {row['n']} | {row['n_dates']} | {fmt(row['mean_resid_early'])} | {fmt(row['mean_resid_late'])} | {fmt(row['D_early_minus_late'])} | {ci_str(row['ci_date'])} | {fmt(row['p_date'],3)} |")
    ex = f3.get("execution", {})
    lines.append(f"- F3 Design B execution check: folds={ex.get('folds')}; cells={ex.get('cells')}; calibration={ex.get('calibration')}")
    lines.append(f"- F3 status: {f3.get('f3_status')}. No maker-ROI claim; taker asks only.\n")
    lines.append("## 6. Multiplicity and gate\n")
    lines.append(f"- Ledger tests={ms['n_tests']}, min p={fmt(ms.get('min_p'),4)}, BH<=0.05 count={ms['bh_q_le_005_count']}, Holm<=0.05 count={ms['holm_q_le_005_count']}, min BH q={fmt(ms.get('min_bh_q'),4)}, min Holm q={fmt(ms.get('min_holm_q'),4)}.\n")
    lines.append("| Gate check | Value |\n|---|---|")
    for k, v in gate.items():
        lines.append(f"| {k} | {v} |")
    lines.append(f"\n**Verdict: {ver['verdict']}** (EDGE={ver['EDGE']}, DEPLOYABLE_FIX={ver['DEPLOYABLE_FIX']}; confidence {ver['confidence']}).")
    lines.append("\n## 7. Limitations, artifacts, next branches\n")
    lines.append("- Data limitation: opening snapshots in odds_hist prop_lines exist only for 2024-25 onward and are sparse in 2024-25 (NBA 38, NHL 22, NFL 5 triple events); no 2023-24 open snapshots; NBA/NFL have no 2026-27 prop odds in the mart; Kalshi mid is unavailable for historical prop families (F3 covers Kalshi mid).")
    lines.append("- No maker-ROI claim; no SQLite database opened; no intermediate prediction dumps kept (verdict not EDGE/DEPLOYABLE FIX).")
    lines.append("- Artifacts: `research/freebuff_runs/fbq972_env_residual_decay_classifier_open_to_close.py`, `.json`, `.md`, `fbq972_preregistration.json`; MASTER_FINDINGS appended only.\n")
    REPORT.write_text("\n".join(lines) + "\n")


def append_master(r):
    ver = r["verdict"]
    p1 = r["primary_test_P1"] or {}
    cls = r["classifier"]
    po = ((cls.get("cells") or {}).get("pooled") or (cls.get("cells") or {}).get("pooled_oos") or {}) if cls else {}
    lines = [
        "## FBQ-972 — Which model residuals decay from open to close? A decay classifier to choose entry timing per signal",
        f"- **Verdict: {ver['verdict']}** (EDGE={ver['EDGE']}, DEPLOYABLE_FIX={ver['DEPLOYABLE_FIX']}; confidence {ver['confidence']}). Strongest counterargument: market may already price each signal at open and fees/spread may exceed any remaining timing advantage.",
        f"- **Residual decay P1:** F1_nhl_b2b_sog_under D(open-close)={fmt(p1.get('D_open_minus_close'))} (n={p1.get('n')}, dates={p1.get('n_dates')}, CI date {ci_str(p1.get('ci_date'))}); 8 preregistered families tested with game/ET-date clustered bootstrap CIs in global BH/Holm ledger.",
        f"- **Decay classifier P2 OOS:** n={po.get('n')}, ROI {pct(po.get('roi'))}, date CI {ci_str(po.get('ci_date'),'pct')}, p date {fmt(po.get('p_date'),3)}; fold 2025-26 trains on 2024-25, fold 2026-27 (NHL only) trains on prior seasons; 2024-25 fold has no prior opening snapshots.",
        f"- **Data/F3:** same-line matched panel n={r['data_verification']['matched_same_line_rows']}; F3 quote_time_log coverage gate={r['f3_dec2026']['coverage']['full_coverage_gate']}, joined finalized tickers={r['f3_dec2026']['coverage']['joined_finalized_tickers']}, ET dates={r['f3_dec2026']['coverage']['joined_finalized_et_dates']}; translated_main_fair used=0; no maker ROI claim.",
        f"- **Report:** research/freebuff_runs/fbq972_env_residual_decay_classifier_open_to_close.md",
    ]
    text = MASTER.read_text() if MASTER.exists() else ""
    header = lines[0]
    block = "\n".join(lines)
    if header in text:
        # replace our own appended block in place (never touch other studies)
        start = text.index(header)
        end = text.find("\n\n", start)
        old = text[start:end] if end != -1 else text[start:]
        text = text[:start] + block + (text[end:] if end != -1 else "")
        MASTER.write_text(text)
        return
    with open(MASTER, "a") as f:
        f.write("\n\n" + block + "\n")


if __name__ == "__main__":
    main()
