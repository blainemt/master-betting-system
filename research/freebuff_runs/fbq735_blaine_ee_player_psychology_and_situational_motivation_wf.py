#!/usr/bin/env python3
"""FBQ-735 (Blaine EE Track #1): Player Psychology, Situational Motivation &
Slump-Response Fingerprints Cross-Sport Walk-Forward (NBA / NHL / NFL / NCAAB).

Research only. Zero live wiring, zero bets/API/secrets, zero SQLite writes
(no SQLite opened; derived parquet/pkl/json only; shadow_sim.parquet for maker).

CoS-064 guardrails:
  - real-vig consensus / real Kalshi asks / real-vig book_contract only;
    translated_main_fair rows used = 0
  - ET slate_date joins everywhere (UTC timestamps converted to America/New_York)
  - full F3 coverage gate (15+ ET dates, 23k+ Dec-2026 settled results)
  - maker claims require fill-conditional adverse-selection simulation
"""
import os, sys, json, glob, math, time, re, unicodedata, hashlib, subprocess
from datetime import datetime
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import duckdb
import pyarrow.parquet as pq
from scipy.special import expit
from scipy.optimize import minimize

T0 = time.time()
STUDY = "FBQ-735"
HERE = "/workspace/master-betting/research/freebuff_runs"
ROOT = "/workspace/master-betting"
STEM = "fbq735_blaine_ee_player_psychology_and_situational_motivation_wf"
WORK = os.path.join(HERE, "_fbq735_work")
OUT_JSON = os.path.join(HERE, STEM + ".json")
OUT_MD = os.path.join(HERE, STEM + ".md")
PREDS_CSV = os.path.join(HERE, STEM + "_preds.csv")
MASTER = os.path.join(HERE, "MASTER_FINDINGS.md")

NBA_BASE = os.path.join(HERE, "fs_nba_base.parquet")
NBA_TG = os.path.join(ROOT, "data/nba_factors/team_games.pkl")
NBA_PF = os.path.join(ROOT, "data/nba_factors/player_features.pkl")
NBA_BOX_ALL = os.path.join(HERE, "fbq491_work/box_all.pkl")
NBA_BOX_RAW = os.path.join(ROOT, "data/raw/nba_v2/box")
NHL_DATASET = os.path.join(HERE, "fs_nhl_dataset.parquet")
NHL_CONTRACTS = os.path.join(HERE, "fs_nhl_contracts_features.parquet")
NHL_BOX_RAW = os.path.join(ROOT, "data/raw/nhl_box")
NHL_ROSTERS = os.path.join(ROOT, "data/raw/nhl_v2/rosters")
NFL_DATASET = os.path.join(HERE, "fs_nfl_dataset.parquet")
NFL_GAMES = os.path.join(ROOT, "data/raw/nfl_games.csv")
PARLAY_LEGS = os.path.join(HERE, "fs_parlay_legs.parquet")
NCAAB_FEAT = os.path.join(HERE, "fs_ncaab_features.parquet")
NCAAB_GBDT = os.path.join(HERE, "fs_gbdt_ncaab_games_features.parquet")
NCAAB_CLOSING = os.path.join(ROOT, "data/cbb/closing_all_books.parquet")
CBB = os.path.join(ROOT, "data/cbb")
QUOTE_GLOB = os.path.join(ROOT, "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = os.path.join(ROOT, "research/forward_tracker/results.jsonl")
SHADOW = os.path.join(HERE, "fbq404_work/shadow_sim.parquet")
FROZEN_EVAL = os.path.join(HERE, "frozen_evaluator.py")
BLIND = os.path.join(HERE, "blind_recompute.py")

ET = ZoneInfo("America/New_York")
SEED = 7352026
B_BOOT = int(os.environ.get("FBQ735_B", "2000"))
TAKER = 0.07
EDGE_MIN = 0.01
NOV_EXCL = {"2026-11-28", "2026-11-29"}
os.makedirs(WORK, exist_ok=True)


def log(msg):
    print(f"[FBQ-735 {time.time()-T0:7.1f}s] {msg}", flush=True)


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if (math.isnan(v) or math.isinf(v)) else v
    if isinstance(o, (pd.Timestamp, datetime)):
        return o.isoformat()
    if isinstance(o, np.ndarray):
        return clean(o.tolist())
    return o


def am2p(o):
    o = pd.to_numeric(o, errors="coerce")
    return np.where(o >= 100, 100.0 / (o + 100.0),
                    np.where(o <= -100, (-o) / (-o + 100.0), np.nan))


def logit_p(p, eps=1e-5):
    p = np.clip(np.asarray(p, dtype=float), eps, 1.0 - eps)
    return np.log(p / (1.0 - p))


def fee_ceil(a, rate=TAKER):
    a = np.clip(np.asarray(a, dtype=float), 0.0, 1.0)
    return np.ceil(rate * a * (1.0 - a) * 100.0 - 1e-12) / 100.0


def logloss_vec(p, y):
    p = np.clip(p, 1e-7, 1 - 1e-7)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def fit_offset(Xtr, ytr, off, l2=25.0):
    X = np.asarray(Xtr, dtype=float)
    if X.ndim == 1:
        X = X[:, None]
    mu = np.nanmean(X, axis=0)
    mu = np.where(np.isfinite(mu), mu, 0.0)
    Xf = np.where(np.isnan(X), mu, X)
    sd = np.nanstd(Xf, axis=0)
    sd = np.where((sd > 0) & np.isfinite(sd), sd, 1.0)
    Z = (Xf - mu) / sd
    y = np.asarray(ytr, dtype=float)
    o = np.asarray(off, dtype=float)

    def f(w):
        z = Z @ w[:-1] + w[-1] + o
        return (np.logaddexp(0, z) - y * z).mean() + 0.5 * l2 * np.sum(w[:-1] ** 2) / len(y)

    def g(w):
        z = Z @ w[:-1] + w[-1] + o
        p = expit(z)
        e = (p - y) / len(y)
        gw = np.empty_like(w)
        gw[:-1] = Z.T @ e + l2 * w[:-1] / len(y)
        gw[-1] = e.sum()
        return gw

    r = minimize(f, np.zeros(Z.shape[1] + 1), jac=g, method="L-BFGS-B", options={"maxiter": 500})
    return r.x, mu, sd


def predict_offset(model, Xnew, off):
    w, mu, sd = model
    X = np.asarray(Xnew, dtype=float)
    if X.ndim == 1:
        X = X[:, None]
    Xf = np.where(np.isnan(X), mu, X)
    return expit(((Xf - mu) / sd) @ w[:-1] + w[-1] + np.asarray(off, dtype=float))


def _seed_label(label, seed0):
    h = int(hashlib.md5(str(label).encode()).hexdigest()[:8], 16)
    return (int(seed0) + h) % (2 ** 31 - 1)


def cluster_boot(delta, clusters, label="x", B=None):
    B = B_BOOT if B is None else B
    rng = np.random.default_rng(_seed_label(label, SEED))
    clusters = pd.Series(clusters).astype(str).values
    if len(delta) == 0:
        return [None, None], None
    uc, inv = np.unique(clusters, return_inverse=True)
    sums = np.bincount(inv, weights=np.asarray(delta, float))
    cnts = np.bincount(inv)
    n = len(uc)
    if n < 5:
        return [None, None], None
    idx = rng.integers(0, n, size=(B, n))
    bs = sums[idx].sum(axis=1) / cnts[idx].sum(axis=1)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    d0 = float(np.mean(delta))
    p = np.mean(bs <= 0) if d0 >= 0 else np.mean(bs >= 0)
    p = min(1.0, 2 * float(p))
    return [float(lo), float(hi)], p


def bh_q(pvals):
    p = np.asarray([1.0 if (v is None or not np.isfinite(v)) else max(0.0, min(1.0, float(v)))
                    for v in pvals], float)
    n = len(p)
    if n == 0:
        return np.array([])
    order = np.argsort(p)
    q = np.empty(n)
    prev = 1.0
    for rank in range(n, 0, -1):
        idx = order[rank - 1]
        val = min(prev, p[idx] * n / rank)
        q[idx] = val
        prev = val
    return q


def holm_adj(pvals):
    p = np.asarray([1.0 if (v is None or not np.isfinite(v)) else max(0.0, min(1.0, float(v)))
                    for v in pvals], float)
    n = len(p)
    order = np.argsort(p)
    adj_sorted = np.empty(n)
    running = 0.0
    for rank in range(1, n + 1):
        idx = order[rank - 1]
        running = max(running, min(1.0, p[idx] * (n - rank + 1)))
        adj_sorted[rank - 1] = running
    adj = np.empty(n)
    adj[order] = adj_sorted
    return adj


def norm_name(s):
    if not isinstance(s, str):
        return ""
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    s = s.lower().replace(".", "").replace("'", "").replace("-", " ")
    s = re.sub(r"\s+(jr|sr|ii|iii|iv|v)$", "", s.strip())
    return re.sub(r"\s+", " ", s)


def norm_team(s):
    if not isinstance(s, str):
        return ""
    s = s.upper().strip()
    alias = {"GS": "GSW", "NY": "NYK", "SA": "SAS", "NO": "NOP", "UTAH": "UTA", "WSH": "WAS",
             "LA": "LAL", "LV": "VGK", "TB": "TBL", "SJ": "SJS", "NJ": "NJD",
             "WSH": "WAS", "LAR": "LA", "LAC": "LAC", "JAX": "JAX", "ARZ": "ARI"}
    return alias.get(s, s)


def _et_date_from_utc(series):
    dt = pd.to_datetime(series, utc=True, errors="coerce")
    return dt.dt.tz_convert(ET).dt.strftime("%Y-%m-%d")


def parse_minutes(s):
    try:
        s = str(s)
        if ":" in s:
            a, b = s.split(":")[:2]
            return float(a) + float(b) / 60.0
        return float(s)
    except Exception:
        return 0.0


def parse_split(v):
    try:
        a, b = str(v).split("-")[:2]
        return float(a), float(b)
    except Exception:
        return 0.0, 0.0


def untracked_path(p):
    """NO-OVERWRITE GUARD: never overwrite a git-tracked report/json."""
    rel = os.path.relpath(p, ROOT)
    try:
        r = subprocess.run(["git", "-C", ROOT, "ls-files", "--error-unmatch", rel],
                           capture_output=True, text=True)
        if r.returncode == 0:
            b, e = os.path.splitext(p)
            for suf in ["_v2", "_v3", "_v4"]:
                q = b + suf + e
                r2 = subprocess.run(["git", "-C", ROOT, "ls-files", "--error-unmatch", os.path.relpath(q, ROOT)],
                                    capture_output=True, text=True)
                if r2.returncode != 0:
                    return q
            return b + "_vnew" + e
    except Exception:
        pass
    return p


def _team_game_index(df, season_col, team_col, date_col, gid_col):
    """Add causal team game index (0-based prior team games in same season)."""
    d = df.sort_values([season_col, team_col, date_col, gid_col]).copy()
    d["tgi"] = d.groupby([season_col, team_col]).cumcount()
    return d.sort_index()


def _prev_cum(df, val, keys):
    s = df[val].fillna(0.0)
    return s.groupby([df[k] for k in keys]).cumsum() - s


def add_schedule_features(team_df, season_col="season", team_col="team",
                          date_col="date", gid_col="gid", home_col="home",
                          opp_col="opp", periods_col="periods"):
    """Causal team-schedule features: rest, b2b, 3-in-4, games_last7, prev_ot,
    day_after_ot, trip length, revenge (h2h prior losses), winpct prior,
    late/elim/tank proxies, ot flag."""
    d = team_df.copy()
    for c in ["pts", "opp_pts"]:
        d[c] = pd.to_numeric(d.get(c), errors="coerce")
    d["win"] = (d["pts"] > d["opp_pts"]).astype(float)
    d["loss"] = (d["pts"] < d["opp_pts"]).astype(float)
    if periods_col in d.columns:
        d["ot_game"] = (pd.to_numeric(d[periods_col], errors="coerce").fillna(4) > 4).astype(float)
    else:
        d["ot_game"] = 0.0
    d = d.sort_values([season_col, team_col, date_col, gid_col]).reset_index(drop=True)
    g = d.groupby([season_col, team_col], sort=False)
    d["tgi"] = g.cumcount()
    d["prior_gp"] = d["tgi"].astype(float)
    d["prior_win"] = _prev_cum(d, "win", [season_col, team_col])
    d["prior_winpct"] = d["prior_win"] / d["prior_gp"].replace(0, np.nan)
    d["prev_date"] = g[date_col].shift(1)
    d["prev_ot"] = g["ot_game"].shift(1).fillna(0.0)
    dd = (pd.to_datetime(d[date_col]) - pd.to_datetime(d["prev_date"])).dt.days
    d["rest_days"] = (dd - 1).fillna(-1)
    d["b2b"] = (dd <= 1).astype(float)
    # games_last7 and three_in_four using prior dates
    g7, tif = [], []
    for _, sub in d.groupby([season_col, team_col], sort=False):
        dts = pd.to_datetime(sub[date_col]).to_list()
        for k in range(len(dts)):
            prior = [x for x in dts[max(0, k - 10):k] if (dts[k] - x).days <= 7]
            g7.append(len(prior))
            recent = [x for x in dts[max(0, k - 5):k] if (dts[k] - x).days <= 3]
            tif.append(1.0 if len(recent) >= 2 else 0.0)
    # align lists in original d order
    order_map = {}
    pos = 0
    g7_arr = pd.Series(0, index=d.index, dtype=float)
    tif_arr = pd.Series(0.0, index=d.index, dtype=float)
    for _, sub in d.groupby([season_col, team_col], sort=False):
        idx = sub.index.to_numpy()
        g7_arr.loc[idx] = g7[pos:pos + len(idx)]
        tif_arr.loc[idx] = tif[pos:pos + len(idx)]
        pos += len(idx)
    d["games_last7"] = g7_arr.values
    d["three_in_four"] = tif_arr.values
    d["day_after_ot"] = ((d["prev_ot"] == 1) & (d["b2b"] == 1)).astype(float)
    # road trip length (consecutive away games including current)
    trip = []
    for _, sub in d.groupby([season_col, team_col], sort=False):
        cnt = 0
        for is_h in sub[home_col].fillna(1).astype(int).to_list():
            if is_h == 0:
                cnt += 1
            else:
                cnt = 0
            trip.append(cnt)
    trip_arr = pd.Series(0, index=d.index, dtype=float)
    pos = 0
    for _, sub in d.groupby([season_col, team_col], sort=False):
        idx = sub.index.to_numpy()
        trip_arr.loc[idx] = trip[pos:pos + len(idx)]
        pos += len(idx)
    d["road_trip_len"] = trip_arr.values
    d["late_season"] = (d["tgi"] >= 67).astype(float)
    d["elim_proxy"] = ((d["late_season"] == 1) & (d["prior_winpct"].fillna(0.5) <= 0.40)).astype(float)
    d["tank_proxy"] = ((d["tgi"] >= 55) & (d["prior_winpct"].fillna(0.5) <= 0.38)).astype(float)
    # h2h prior losses this season
    d = d.sort_values([season_col, team_col, opp_col, date_col, gid_col])
    d["h2h_prior_losses"] = d.groupby([season_col, team_col, opp_col])["loss"].cumsum() - d["loss"]
    d = d.sort_values([season_col, team_col, date_col, gid_col]).reset_index(drop=True)
    d["revenge_team"] = (d["h2h_prior_losses"] > 0).astype(float)
    return d


# ---------------------------------------------------------------------------
# Player causal features + empirical-Bayes slump-response fingerprint
# ---------------------------------------------------------------------------
def build_player_causal(played, pid_col="pid", team_col="team", opp_col="opp",
                        season_col="season", date_col="date", gid_col="gid",
                        stat_cols=("pts", "reb", "ast", "tpm"), vol_col="min",
                        window=10, K=8.0, min_periods=3):
    """Strictly causal player rolling stats, hot/cold z, role/motor flags,
    prior-team revenge flag and EB-shrunk slump-response fingerprint.

    Returns:
      common: one row per (gid, pid) with player/role/team-history features
      slumps: long table one row per (gid, pid, stat) with stat-specific
              trailing z, prior_bad/hot, slump_fp_z, slump_fp_vol.
    """
    p = played.copy()
    p[pid_col] = p[pid_col].astype(str)
    p[gid_col] = p[gid_col].astype(str)
    p[team_col] = p[team_col].map(norm_team)
    p[opp_col] = p[opp_col].map(norm_team)
    p[date_col] = p[date_col].astype(str).str[:10]
    p = p.sort_values([pid_col, date_col, gid_col]).reset_index(drop=True)
    for c in list(stat_cols) + [vol_col]:
        p[c] = pd.to_numeric(p[c], errors="coerce").fillna(0.0)
    # starter flag optional
    if "starter" not in p.columns:
        p["starter"] = np.nan
    p["starter"] = pd.to_numeric(p["starter"], errors="coerce")
    g = p.groupby(pid_col, sort=False)
    # prior-team set (teams played for in prior seasons or earlier this season)
    seen_teams = {}
    team_first_date = {}
    revenge = np.zeros(len(p), dtype=float)
    revenge_first = np.zeros(len(p), dtype=float)
    # prior games vs each opp with current team
    for pid, sub in p.groupby(pid_col, sort=False):
        teams_seen = {}
        opp_seen_cur = {}
        cur_team = None
        for i, r in sub.iterrows():
            t = r[team_col]
            o = r[opp_col]
            if t != cur_team:
                cur_team = t
                opp_seen_cur = {}
            rv = 1.0 if (o in teams_seen and o != t) else 0.0
            revenge[i] = rv
            revenge_first[i] = 1.0 if (rv == 1.0 and opp_seen_cur.get(o, 0) == 0) else 0.0
            teams_seen[t] = teams_seen.get(t, 0) + 1
            opp_seen_cur[o] = opp_seen_cur.get(o, 0) + 1
    p["revenge"] = revenge
    p["revenge_first"] = revenge_first
    g = p.groupby(pid_col, sort=False)
    # rolling prior stats
    for c in list(stat_cols):
        prior = g[c].transform(lambda s: s.shift(1).rolling(window, min_periods=min_periods).mean())
        psd = g[c].transform(lambda s: s.shift(1).rolling(window, min_periods=min_periods).std())
        p[f"prior_{c}_mean"] = prior
        p[f"prior_{c}_sd"] = psd
        p[f"z_{c}"] = (p[c] - prior) / pd.to_numeric(psd, errors="coerce").clip(lower=0.25)
    prior_vol = g[vol_col].transform(lambda s: s.shift(1).rolling(window, min_periods=min_periods).mean())
    p["prior_vol_mean"] = prior_vol
    p["vol_ratio"] = p[vol_col] / prior_vol.clip(lower=0.5) - 1.0
    p["n_prior10"] = g[c].transform(lambda s: s.shift(1).rolling(window, min_periods=1).count())
    # prior starter rate5, prior min mean, star proxy
    p["starter_rate5"] = g["starter"].transform(lambda s: s.shift(1).rolling(5, min_periods=1).mean())
    p["star"] = ((prior_vol.fillna(0) >= (24.0 if vol_col == "min" else 15.0)) |
                 (p["starter_rate5"].fillna(0) >= 0.8)).astype(float)
    p["backup_to_starter"] = ((p["starter"] == 1) & (p["starter_rate5"].fillna(1) < 0.5)).astype(float)
    p["first_start_motor"] = ((p["starter"] == 1) & (p["starter_rate5"].fillna(1) < 0.3)).astype(float)
    p["prev_starter"] = g["starter"].shift(1).fillna(0)
    p["prev_min"] = g[vol_col].shift(1).fillna(np.nan)
    p["benched_prior"] = ((p["prev_starter"] == 1) & (p["prev_min"] < 0.8 * prior_vol)).astype(float)
    p.loc[p["prev_min"].isna() | prior_vol.isna(), "benched_prior"] = 0.0
    # streak: prior_good/bad over last 3 z? hot/cold last game
    p["prev_z_any"] = np.nan
    for c in list(stat_cols):
        p[f"prev_bad_{c}"] = (p[f"z_{c}"].shift(1) < -0.75).astype(float)
        p[f"prev_hot_{c}"] = (p[f"z_{c}"].shift(1) > 0.75).astype(float)
    # slump-response fingerprint per stat (pairs: prev bad -> current response)
    slump_parts = []
    for c in list(stat_cols):
        d = p[[gid_col, pid_col, date_col, team_col, c, f"z_{c}", "vol_ratio",
               f"prev_bad_{c}", f"prior_{c}_mean", f"prior_{c}_sd"]].copy()
        d["stat"] = c
        d = d.rename(columns={c: "actual", f"z_{c}": "z", f"prev_bad_{c}": "prev_bad",
                              f"prior_{c}_mean": "prior_mean", f"prior_{c}_sd": "prior_sd"})
        # pair rows where prev_bad==1: response is current z and current vol_ratio
        pidx = d["pid"].to_numpy()
        is_pair = d["prev_bad"].to_numpy() == 1
        pair = pd.DataFrame({
            "pid": d["pid"].to_numpy()[is_pair], "pdate": d["date"].to_numpy()[is_pair],
            "resp_z": d["z"].to_numpy()[is_pair], "resp_v": d["vol_ratio"].to_numpy()[is_pair],
        })
        pair["resp_z"] = np.clip(pd.to_numeric(pair["resp_z"], errors="coerce").fillna(0.0), -3, 3)
        pair["resp_v"] = np.clip(pd.to_numeric(pair["resp_v"], errors="coerce").fillna(0.0), -1, 1)
        if len(pair):
            pair = pair.sort_values(["pid", "pdate", "resp_z"]).reset_index(drop=True)
            gb = pair.groupby("pid", sort=False)
            pair["cum_z"] = gb["resp_z"].cumsum().shift(1)
            pair["cum_v"] = gb["resp_v"].cumsum().shift(1)
            pair["cnt"] = gb.cumcount().shift(1)
            pair["cfg_z"] = (pair["cum_z"].fillna(0) / (pair["cnt"].fillna(0) + K)).clip(-2, 2)
            pair["cfg_v"] = (pair["cum_v"].fillna(0) / (pair["cnt"].fillna(0) + K)).clip(-0.5, 0.5)
            hist = pair[["pid", "pdate", "cfg_z", "cfg_v"]].rename(columns={"pdate": "hdate"})
        else:
            hist = pd.DataFrame(columns=["pid", "hdate", "cfg_z", "cfg_v"])
        d = d.sort_values(["pid", "date"]).reset_index(drop=True)
        hist = hist.sort_values(["pid", "hdate"]).reset_index(drop=True)
        # as-of strictly prior date per pid
        out_fp = np.zeros(len(d), dtype=float)
        out_fv = np.zeros(len(d), dtype=float)
        if len(hist):
            h_by = {k: v.sort_values("hdate") for k, v in hist.groupby("pid", sort=False)}
            for pid, sub in d.groupby("pid", sort=False):
                hh = h_by.get(pid)
                if hh is None or len(hh) == 0:
                    continue
                hd = pd.to_datetime(hh["hdate"]).astype("int64").to_numpy()
                td = pd.to_datetime(sub["date"]).astype("int64").to_numpy()
                pos = np.searchsorted(hd, td, side="left") - 1
                ok = pos >= 0
                vals_z = np.where(ok, hh["cfg_z"].to_numpy()[np.clip(pos, 0, len(hh) - 1)], 0.0)
                vals_v = np.where(ok, hh["cfg_v"].to_numpy()[np.clip(pos, 0, len(hh) - 1)], 0.0)
                out_fp[sub.index.to_numpy()] = vals_z
                out_fv[sub.index.to_numpy()] = vals_v
        d["slump_fp_z"] = out_fp
        d["slump_fp_vol"] = out_fv
        d = d[[gid_col, pid_col, date_col, "stat", "z", "prev_bad", "prior_mean", "prior_sd",
               "slump_fp_z", "slump_fp_vol"]].rename(columns={
                   "z": "z_stat", "prev_bad": "prev_bad_stat", "prior_mean": "stat_prior_mean",
                   "prior_sd": "stat_prior_sd"})
        # hot flag keyed by stat
        d["prev_hot_stat"] = 0.0
        hotmap = p[[gid_col, pid_col, date_col, f"prev_hot_{c}"]].copy()
        hotmap["stat"] = c
        hotmap = hotmap.rename(columns={f"prev_hot_{c}": "prev_hot_stat"})
        d = d.drop(columns=["prev_hot_stat"], errors="ignore").merge(hotmap, on=[gid_col, pid_col, date_col, "stat"], how="left")
        slump_parts.append(d)
    slumps = pd.concat(slump_parts, ignore_index=True)
    keep_common = [pid_col, gid_col, date_col, team_col, opp_col, season_col]
    for extra in ["player", "nn", "starter", "star", "starter_rate5", "backup_to_starter",
                  "first_start_motor", "benched_prior", "revenge", "revenge_first",
                  "prior_vol_mean", "n_prior10", "vol_ratio"]:
        if extra in p.columns:
            keep_common.append(extra)
    common = p[keep_common].drop_duplicates([gid_col, pid_col]).reset_index(drop=True)
    return common, slumps


# ---------------------------------------------------------------------------
# Generic walk-forward evaluation
# ---------------------------------------------------------------------------
def eval_model(df, tr_mask, te_mask, feats, ycol, pcol, datecol, gidcol, label):
    tr = df[tr_mask]
    te = df[te_mask]
    if len(tr) < 100 or len(te) < 30:
        return None
    feats = [f for f in feats if f in df.columns]
    if len(feats) == 0:
        return None
    pb = te[pcol].to_numpy(float)
    yb = te[ycol].to_numpy(float)
    ok = np.isfinite(pb) & np.isfinite(yb)
    tr_ok = np.isfinite(tr[pcol].to_numpy(float)) & np.isfinite(tr[ycol].to_numpy(float))
    if tr_ok.sum() < 80 or ok.sum() < 20:
        return None
    off_tr = logit_p(tr.loc[tr_ok, pcol].to_numpy(float))
    model = fit_offset(tr.loc[tr_ok, feats].to_numpy(float),
                       tr.loc[tr_ok, ycol].to_numpy(float), off_tr, l2=25.0)
    te = te.loc[ok]
    pb = te[pcol].to_numpy(float)
    yb = te[ycol].to_numpy(float)
    off_te = logit_p(pb)
    p = np.clip(predict_offset(model, te[feats].to_numpy(float), off_te), 1e-5, 1 - 1e-5)
    brier_model = float(np.mean((p - yb) ** 2))
    brier_base = float(np.mean((pb - yb) ** 2))
    improvement = (pb - yb) ** 2 - (p - yb) ** 2
    dll = logloss_vec(pb, yb) - logloss_vec(p, yb)
    ci_d, p_d = cluster_boot(improvement, te[datecol].astype(str).values, label=label + "_d")
    ci_g, p_g = cluster_boot(improvement, te[gidcol].astype(str).values, label=label + "_g")
    ci_ld, p_ld = cluster_boot(dll, te[datecol].astype(str).values, label=label + "_ld")
    ci_lg, p_lg = cluster_boot(dll, te[gidcol].astype(str).values, label=label + "_lg")
    return {
        "n": int(len(te)), "n_train": int(tr_ok.sum()),
        "brier_model": brier_model, "brier_market": brier_base,
        "dBrier_improve": float(np.mean(improvement)),
        "dBrier_ci_date": ci_d, "dBrier_p_date": p_d,
        "dBrier_ci_gid": ci_g, "dBrier_p_gid": p_g,
        "dLogLoss_improve": float(np.mean(dll)),
        "dLogLoss_ci_date": ci_ld, "dLogLoss_p_date": p_ld,
        "dLogLoss_ci_gid": ci_lg, "dLogLoss_p_gid": p_lg,
        "p_value": p_d if p_d is not None else p_g,
        "_preds": p, "_idx": te.index.to_numpy(),
    }


def fit_predict_by_market(train, test, markets, feats, label):
    p_pred = np.full(len(test), np.nan)
    for mkt in markets:
        mtr = (train["market"] == mkt).to_numpy() & np.isfinite(train["p_market"].to_numpy(float))
        mte = (test["market"] == mkt).to_numpy()
        if mtr.sum() < 80 or mte.sum() == 0:
            continue
        f = [x for x in feats if x in train.columns]
        if not f:
            continue
        mdl = fit_offset(train.loc[mtr, f].to_numpy(float), train.loc[mtr, "y"].to_numpy(float),
                         logit_p(train.loc[mtr, "p_market"].to_numpy(float)), l2=25.0)
        p_pred[mte] = np.clip(predict_offset(mdl, test.loc[mte, f].to_numpy(float),
                                             logit_p(test.loc[mte, "p_market"].to_numpy(float))),
                              1e-5, 1 - 1e-5)
    return p_pred


def run_hist_sport(sport, df, folds, models, datecol="date", gidcol="gid",
                   univariate=None, seed0=0, market_pool=True):
    rows, formal, oos_store = [], [], {}
    for fi, (fold, tr_s, te_s) in enumerate(folds):
        tr_mask = df["season"].isin(tr_s)
        te_mask = df["season"].isin(te_s)
        if tr_mask.sum() < 100 or te_mask.sum() < 30:
            log(f"{sport} {fold}: insufficient rows train={int(tr_mask.sum())} test={int(te_mask.sum())}")
            continue
        overlap = len(set(df.loc[tr_mask, gidcol].astype(str)) & set(df.loc[te_mask, gidcol].astype(str)))
        markets = sorted(df.loc[te_mask, "market"].dropna().unique().tolist())
        pool_label = "ALL" if len(markets) > 1 else markets[0]
        tr = df.loc[tr_mask].copy()
        te = df.loc[te_mask].copy()
        tr["p_market"] = pd.to_numeric(tr["p_market"], errors="coerce")
        te["p_market"] = pd.to_numeric(te["p_market"], errors="coerce")
        tr["y"] = pd.to_numeric(tr["y"], errors="coerce")
        te["y"] = pd.to_numeric(te["y"], errors="coerce")
        for mi, (mname, feats) in enumerate(models.items()):
            p_pred = fit_predict_by_market(tr, te, markets, feats, f"{sport}_{fold}_{mname}")
            te_v = te.copy()
            te_v["p_model"] = p_pred
            # evaluate pooled using precomputed predictions
            ok = np.isfinite(p_pred) & te_v["y"].notna().to_numpy() & te_v["p_market"].notna().to_numpy()
            if ok.sum() >= 30:
                sub = te_v.loc[ok]
                p = p_pred[ok]; pb = sub["p_market"].to_numpy(float); y = sub["y"].to_numpy(float)
                db = (pb - y) ** 2 - (p - y) ** 2
                dl = logloss_vec(pb, y) - logloss_vec(p, y)
                ci_d, p_d = cluster_boot(db, sub[datecol].astype(str), label=f"{sport}_{fold}_{mname}_ALL_d")
                ci_g, p_g = cluster_boot(db, sub[gidcol].astype(str), label=f"{sport}_{fold}_{mname}_ALL_g")
                ci_ld, p_ld = cluster_boot(dl, sub[datecol].astype(str), label=f"{sport}_{fold}_{mname}_ALL_ld")
                rec = {"sport": sport, "fold": fold, "model": mname, "market": pool_label,
                       "baseline": "B1_market_close", "gid_overlap": overlap,
                       "n": int(len(sub)), "n_train": int(tr_mask.sum()),
                       "brier_model": float(np.mean((p - y) ** 2)),
                       "brier_market": float(np.mean((pb - y) ** 2)),
                       "dBrier_improve": float(db.mean()),
                       "dBrier_ci_date": ci_d, "dBrier_p_date": p_d,
                       "dBrier_ci_gid": ci_g, "dBrier_p_gid": p_g,
                       "dLogLoss_improve": float(dl.mean()),
                       "dLogLoss_ci_date": ci_ld, "dLogLoss_p_date": p_ld,
                       "p_value": p_d if p_d is not None else p_g}
                rows.append(rec)
                formal.append({"family": "hist_score", "sport": sport, "fold": fold,
                               "model": mname, "market": pool_label, "metric": "brier",
                               "n": rec["n"], "delta": rec["dBrier_improve"],
                               "ci_date": ci_d, "ci_gid": ci_g,
                               "p_value": rec["p_value"], "p_gid": p_g})
                if mname == "M_CREATIVE":
                    tmp = pd.DataFrame({"date": sub[datecol].values, "gid": sub[gidcol].values,
                                        "p_model": p, "p_market": pb, "outcome": y})
                    tmp["sport"] = sport; tmp["fold"] = fold; tmp["model"] = mname
                    oos_store.setdefault(fold, []).append(tmp)
            # per-market cells
            for mkt in (markets if len(markets) > 1 else []):
                m = ok & (te_v["market"] == mkt).to_numpy()
                if m.sum() < 30:
                    continue
                sub = te_v.loc[m]
                p = p_pred[m]; pb = sub["p_market"].to_numpy(float); y = sub["y"].to_numpy(float)
                db = (pb - y) ** 2 - (p - y) ** 2
                dl = logloss_vec(pb, y) - logloss_vec(p, y)
                ci_d, p_d = cluster_boot(db, sub[datecol].astype(str), label=f"{sport}_{fold}_{mname}_{mkt}_d")
                ci_g, p_g = cluster_boot(db, sub[gidcol].astype(str), label=f"{sport}_{fold}_{mname}_{mkt}_g")
                rec = {"sport": sport, "fold": fold, "model": mname, "market": mkt,
                       "baseline": "B1_market_close", "gid_overlap": overlap,
                       "n": int(len(sub)), "n_train": int(tr_mask.sum()),
                       "brier_model": float(np.mean((p - y) ** 2)),
                       "brier_market": float(np.mean((pb - y) ** 2)),
                       "dBrier_improve": float(db.mean()),
                       "dBrier_ci_date": ci_d, "dBrier_p_date": p_d,
                       "dBrier_ci_gid": ci_g, "dBrier_p_gid": p_g,
                       "dLogLoss_improve": float(dl.mean()),
                       "p_value": p_d if p_d is not None else p_g}
                rows.append(rec)
                formal.append({"family": "hist_score", "sport": sport, "fold": fold,
                               "model": mname, "market": mkt, "metric": "brier",
                               "n": rec["n"], "delta": rec["dBrier_improve"],
                               "ci_date": ci_d, "ci_gid": ci_g,
                               "p_value": rec["p_value"], "p_gid": p_g})
        # univariate creative + placebo
        if univariate:
            for ui, feat in enumerate(univariate):
                p_pred = fit_predict_by_market(tr, te, markets, [feat], f"{sport}_{fold}_UNI_{feat}")
                ok = np.isfinite(p_pred) & te["y"].notna().to_numpy() & te["p_market"].notna().to_numpy()
                if ok.sum() < 30:
                    continue
                sub = te.loc[ok]
                p = p_pred[ok]; pb = sub["p_market"].to_numpy(float); y = sub["y"].to_numpy(float)
                db = (pb - y) ** 2 - (p - y) ** 2
                ci_d, p_d = cluster_boot(db, sub[datecol].astype(str), label=f"{sport}_{fold}_UNI_{feat}_d")
                ci_g, p_g = cluster_boot(db, sub[gidcol].astype(str), label=f"{sport}_{fold}_UNI_{feat}_g")
                rec = {"sport": sport, "fold": fold, "model": "UNI_" + feat, "market": pool_label,
                       "baseline": "B1_market_close", "gid_overlap": overlap,
                       "n": int(len(sub)), "n_train": int(tr_mask.sum()),
                       "dBrier_improve": float(db.mean()),
                       "dBrier_ci_date": ci_d, "dBrier_p_date": p_d,
                       "dBrier_ci_gid": ci_g, "dBrier_p_gid": p_g,
                       "p_value": p_d if p_d is not None else p_g}
                rows.append(rec)
                formal.append({"family": "hist_creative", "sport": sport, "fold": fold,
                               "model": "UNI_" + feat, "market": pool_label, "metric": "brier",
                               "n": rec["n"], "delta": rec["dBrier_improve"],
                               "ci_date": ci_d, "ci_gid": ci_g,
                               "p_value": rec["p_value"], "p_gid": p_g})
    return rows, formal, oos_store


# ---------------------------------------------------------------------------
# NBA: player psychology historical panel
# ---------------------------------------------------------------------------
NBA_DIV = {}
for _t in ["BOS", "BKN", "NYK", "PHI", "TOR"]:
    NBA_DIV[_t] = "ATL"
for _t in ["CHI", "CLE", "DET", "IND", "MIL"]:
    NBA_DIV[_t] = "CEN"
for _t in ["ATL", "CHA", "MIA", "ORL", "WAS"]:
    NBA_DIV[_t] = "SE"
for _t in ["GSW", "LAC", "LAL", "PHX", "SAC"]:
    NBA_DIV[_t] = "PAC"
for _t in ["DAL", "HOU", "MEM", "NOP", "SAS"]:
    NBA_DIV[_t] = "SW"
for _t in ["DEN", "MIN", "OKC", "POR", "UTA"]:
    NBA_DIV[_t] = "NW"
NBA_PARTY_CITY = ("los angeles", "miami", "new orleans", "new york", "chicago",
                  "atlanta", "houston", "las vegas")
NBA_MKTS = {"player_points": "pts", "player_rebounds": "reb",
            "player_assists": "ast", "player_threes": "tpm"}
NBA_MODELS = {
    "M_REVENGE": ["revenge", "revenge_first", "revenge_star"],
    "M_CONTRACT": ["td_showcase", "milestone65", "post65"],
    "M_BOUNCE": ["national", "prior_bad", "natl_x_bad", "prior_hot", "natl_x_hot", "benched_prior"],
    "M_ROLE": ["starter", "backup_to_starter", "first_start_motor", "elim_vet", "elim_star", "late_season"],
    "M_HANGOVER": ["prev_ot", "day_after_ot", "div_game", "ot_div", "party_city", "party_layover"],
    "M_SLUMP": ["slump_fp_z", "slump_fp_vol", "prior_bad", "slump_fp_x_bad", "slump_vol_x_bad"],
}
NBA_BASE_ALL = [f for v in NBA_MODELS.values() for f in v]
NBA_BASE_ALL = list(dict.fromkeys(NBA_BASE_ALL))
NBA_CREATIVE = ["cr_revenge_tv", "cr_slump_natl", "cr_elim_vet"]
NBA_MODELS = dict(NBA_MODELS)
NBA_MODELS["M_ALL"] = NBA_BASE_ALL
NBA_MODELS["M_CREATIVE"] = NBA_BASE_ALL + NBA_CREATIVE


def parse_raw_nba_boxes():
    prows, trows = [], []
    seen = set()
    for f in sorted(glob.glob(os.path.join(NBA_BOX_RAW, "*.json"))):
        try:
            d = json.load(open(f))
        except Exception:
            continue
        gid = str(d.get("id", ""))
        if not gid or gid in seen:
            continue
        seen.add(gid)
        try:
            date_et = datetime.fromisoformat(str(d.get("date")).replace("Z", "+00:00")).astimezone(ET).date().isoformat()
        except Exception:
            continue
        comp = ((d.get("header") or {}).get("competitions") or [{}])[0]
        comps = comp.get("competitors") or []
        if len(comps) < 2:
            continue
        info = []
        for c in comps:
            ab = norm_team((c.get("team") or {}).get("abbreviation", ""))
            ha = str(c.get("homeAway", "")).lower()
            sc = float(pd.to_numeric(c.get("score"), errors="coerce") or 0.0)
            ls = c.get("linescores") or []
            city = (c.get("team") or {}).get("location", "")
            info.append({"ab": ab, "home": 1 if ha == "home" else 0, "score": sc,
                         "periods": len(ls) if ls else 4, "city": city})
        national = 0
        for b in comp.get("broadcasts") or []:
            if isinstance(b, dict) and b.get("isNational"):
                national = 1
        if len(info) != 2:
            continue
        home_city = next((x["city"] for x in info if x["home"] == 1), info[0]["city"])
        for i in range(2):
            other = info[1 - i]
            trows.append({"gid": gid, "date": date_et, "season": "2026-27", "team": info[i]["ab"],
                          "opp": other["ab"], "home": info[i]["home"], "pts": info[i]["score"],
                          "opp_pts": other["score"], "periods": info[i]["periods"],
                          "national": national, "city": home_city})
        for pb in d.get("players") or []:
            ab = norm_team((pb.get("team") or {}).get("abbreviation", ""))
            opp = next((x["ab"] for x in info if x["ab"] != ab), "")
            st = None
            for cand in pb.get("statistics") or []:
                if "points" in (cand.get("keys") or []):
                    st = cand
                    break
            if st is None:
                continue
            keys = st.get("keys") or []
            ix = {k: i for i, k in enumerate(keys)}
            for a in st.get("athletes") or []:
                if a.get("didNotPlay"):
                    continue
                vals = a.get("stats") or []
                if len(vals) < len(keys) or not vals:
                    continue
                ath = a.get("athlete") or {}
                name = ath.get("displayName")
                pid = str(ath.get("id", ""))
                if not name or not pid:
                    continue
                def num(key):
                    try:
                        return float(vals[ix[key]])
                    except Exception:
                        return 0.0
                minutes = parse_minutes(vals[ix["minutes"]]) if "minutes" in ix else 0.0
                tpm, tpa = parse_split(vals[ix["threePointFieldGoalsMade-threePointFieldGoalsAttempted"]]) if "threePointFieldGoalsMade-threePointFieldGoalsAttempted" in ix else (0.0, 0.0)
                fgm, fga = parse_split(vals[ix["fieldGoalsMade-fieldGoalsAttempted"]]) if "fieldGoalsMade-fieldGoalsAttempted" in ix else (0.0, 0.0)
                ftm, fta = parse_split(vals[ix["freeThrowsMade-freeThrowsAttempted"]]) if "freeThrowsMade-freeThrowsAttempted" in ix else (0.0, 0.0)
                prows.append({"gid": gid, "date": date_et, "season": "2026-27", "pid": pid,
                              "player": name, "team": ab, "opp": opp,
                              "starter": int(bool(a.get("starter"))), "min": minutes,
                              "pts": num("points") if "points" in ix else 0.0,
                              "reb": num("rebounds") if "rebounds" in ix else 0.0,
                              "ast": num("assists") if "assists" in ix else 0.0,
                              "tpm": tpm, "fga": fga, "fta": fta,
                              "tov": num("turnovers") if "turnovers" in ix else 0.0,
                              "oreb": num("offensiveRebounds") if "offensiveRebounds" in ix else 0.0})
    return pd.DataFrame(trows), pd.DataFrame(prows)


def build_nba_features():
    log("NBA: parse raw 2026-27 boxes + combine with box_all / team_games")
    raw_tg, raw_pg = parse_raw_nba_boxes()
    bx = pd.read_pickle(NBA_BOX_ALL)
    bx = bx[bx["season_label"].isin(["2023-24", "2024-25", "2025-26", "2026-27"])].copy()
    bx = bx.rename(columns={"season_label": "season", "date_et": "date", "name": "player"})
    bx["pid"] = bx["pid"].astype(str); bx["gid"] = bx["gid"].astype(str)
    bx["team"] = bx["team"].map(norm_team); bx["opp"] = bx["opp"].map(norm_team)
    bx["date"] = bx["date"].astype(str).str[:10]
    for c in ["min", "pts", "reb", "ast", "tpm", "fga", "fta", "tov", "oreb", "starter"]:
        bx[c] = pd.to_numeric(bx[c], errors="coerce").fillna(0.0)
    pg = bx[bx["min"] > 0].copy()
    if len(raw_pg):
        new_gids = set(pg["gid"]) | set(pg["date"] + "_" + pg["team"].astype(str))
        raw_pg = raw_pg[~raw_pg["gid"].isin(set(pg["gid"]))].copy()
        raw_pg["mini"] = raw_pg["min"]
        raw_pg = raw_pg[raw_pg["min"] > 0]
        cols = [c for c in pg.columns if c in raw_pg.columns]
        pg = pd.concat([pg[cols], raw_pg[cols]], ignore_index=True)
    pg = pg.drop_duplicates(["gid", "pid", "team"], keep="first").reset_index(drop=True)
    # team games
    tg = pd.read_pickle(NBA_TG)
    tg = tg[tg["season"].isin([2023, 2024, 2025])].copy()
    s_map = {2023: "2023-24", 2024: "2024-25", 2025: "2025-26"}
    tg["season"] = tg["season"].map(s_map)
    tg["date"] = tg["date"].astype(str).str[:10]
    tg["team"] = tg["team"].map(norm_team); tg["opp"] = tg["opp"].map(norm_team)
    tg["gid"] = tg["gid"].astype(str)
    tg = tg.drop_duplicates(["gid", "team"]).copy()
    tcols = ["gid", "date", "season", "team", "opp", "home", "pts", "opp_pts",
             "periods", "national", "city"]
    tg1 = tg[[c for c in tcols if c in tg.columns]].copy()
    if len(raw_tg):
        tg2 = raw_tg[[c for c in tcols if c in raw_tg.columns]].copy()
        tg = pd.concat([tg1, tg2], ignore_index=True)
    else:
        tg = tg1
    # fill missing 2026-27 team-schedule rows from box_all (dates absent from raw boxes)
    bx26 = bx[bx["season"] == "2026-27"]
    have_gids = set(tg["gid"].astype(str))
    miss_g = bx26[~bx26["gid"].astype(str).isin(have_gids)]
    if len(miss_g):
        agg = miss_g.groupby(["gid", "team"], as_index=False).agg(
            pts=("pts", "sum"), date=("date", "first"), opp=("opp", "first"))
        opp_map = agg[["gid", "team", "pts"]].rename(columns={"team": "opp", "pts": "opp_pts"})
        agg = agg.merge(opp_map, on=["gid", "opp"], how="left")
        agg["season"] = "2026-27"; agg["home"] = 1; agg["periods"] = 4
        agg["national"] = 0; agg["city"] = ""
        tg = pd.concat([tg, agg[[c for c in tcols if c in agg.columns]]], ignore_index=True)
    tg = tg.drop_duplicates(["gid", "team"], keep="first").reset_index(drop=True)
    tg["season"] = tg["season"].astype(str)
    tg = add_schedule_features(tg, "season", "team", "date", "gid", "home", "opp", "periods")
    tg["div_game"] = [1.0 if (NBA_DIV.get(t) is not None and NBA_DIV.get(t) == NBA_DIV.get(o)) else 0.0
                       for t, o in zip(tg["team"], tg["opp"])]
    city_l = tg.get("city", pd.Series([""] * len(tg))).astype(str).str.lower()
    tg["party_city"] = [1.0 if (int(h) == 0 and any(c in cc for c in NBA_PARTY_CITY)) else 0.0
                        for h, cc in zip(pd.to_numeric(tg["home"], errors="coerce").fillna(1), city_l)]
    tg["party_layover"] = (tg["party_city"] * (pd.to_numeric(tg["rest_days"], errors="coerce") >= 2).astype(float))
    tg["national"] = pd.to_numeric(tg.get("national"), errors="coerce").fillna(0.0)
    tg["ot_div"] = tg["prev_ot"] * tg["div_game"]
    log(f"NBA team schedule rows={len(tg)} seasons={tg['season'].value_counts().sort_index().to_dict()}")
    common, slumps = build_player_causal(
        pg, pid_col="pid", team_col="team", opp_col="opp", season_col="season",
        date_col="date", gid_col="gid", stat_cols=("pts", "reb", "ast", "tpm"),
        vol_col="min", window=10, K=8.0)
    # age from player_features dob
    age_map = {}
    try:
        pf = pd.read_pickle(NBA_PF)[["pid", "dob"]].dropna().drop_duplicates("pid")
        for r in pf.itertuples(index=False):
            age_map[str(r.pid)] = str(r.dob)[:10]
    except Exception:
        pass
    log(f"NBA player causal rows common={len(common)} slumps={len(slumps)} dob_map={len(age_map)}")
    return common, slumps, tg, age_map


def build_nba_hist(common, slumps, tg, age_map):
    log("NBA: build historical props panel with psychology features")
    b = pd.read_parquet(NBA_BASE, columns=["gid", "pid", "date_et", "season", "market", "player",
                                           "team", "opp", "line", "nv_over", "po", "over", "min"])
    b["gid"] = b["gid"].astype(str)
    b["pid"] = b["pid"].astype(str)
    b["date"] = b["date_et"].astype(str).str[:10]
    b["team"] = b["team"].map(norm_team)
    b["opp"] = b["opp"].map(norm_team)
    for c in ["nv_over", "po", "over", "min", "line"]:
        b[c] = pd.to_numeric(b[c], errors="coerce")
    b = b[b["over"].notna() & b["nv_over"].between(0.01, 0.99) & (b["min"].fillna(1) > 0)].copy()
    b = b[~b["date"].str.slice(5, 10).isin(["11-28", "11-29"])].copy()
    b["y"] = b["over"].astype(float)
    b["p_market"] = b["nv_over"].astype(float)
    b["ask"] = b["po"].astype(float)   # YES-side real-vig ask
    b["stat"] = b["market"].map(NBA_MKTS)
    b = b[b["stat"].notna()].copy()
    # merge player common + stat-specific slump
    fcols_c = [c for c in common.columns if c not in ("gid", "pid", "date", "team", "opp", "season")]
    b = b.merge(common[["gid", "pid"] + fcols_c], on=["gid", "pid"], how="left")
    b = b.merge(slumps[["gid", "pid", "stat", "z_stat", "prev_bad_stat", "prev_hot_stat",
                        "stat_prior_mean", "stat_prior_sd", "slump_fp_z", "slump_fp_vol"]],
                on=["gid", "pid", "stat"], how="left")
    # team features
    tkeep = ["gid", "team", "rest_days", "b2b", "three_in_four", "games_last7", "tgi",
             "prior_gp", "prior_winpct", "late_season", "elim_proxy", "tank_proxy", "ot_game",
             "prev_ot", "day_after_ot", "road_trip_len", "national", "city", "home",
             "h2h_prior_losses", "revenge_team", "div_game", "party_city", "party_layover", "ot_div"]
    tkeep = [c for c in tkeep if c in tg.columns]
    b = b.merge(tg[tkeep], on=["gid", "team"], how="left")
    for c in ["rest_days", "b2b", "three_in_four", "games_last7", "tgi", "prior_gp",
              "prior_winpct", "late_season", "elim_proxy", "tank_proxy", "ot_game", "prev_ot",
              "day_after_ot", "road_trip_len", "national", "home", "h2h_prior_losses",
              "revenge_team", "div_game", "party_city", "party_layover", "ot_div"]:
        if c in b.columns:
            b[c] = pd.to_numeric(b[c], errors="coerce")
    b["national"] = b.get("national", 0).fillna(0.0) if "national" in b.columns else 0.0
    # age
    b["dob"] = b["pid"].map(age_map)
    b["age"] = (pd.to_datetime(b["date"]) - pd.to_datetime(b["dob"])).dt.days / 365.25
    # feature engineering
    b["age"] = pd.to_numeric(b["age"], errors="coerce")
    b["star"] = pd.to_numeric(b.get("star"), errors="coerce").fillna(0.0)
    b["starter"] = pd.to_numeric(b.get("starter"), errors="coerce").fillna(1.0)
    b["revenge"] = pd.to_numeric(b.get("revenge"), errors="coerce").fillna(0.0)
    b["revenge_first"] = pd.to_numeric(b.get("revenge_first"), errors="coerce").fillna(0.0)
    b["revenge_star"] = b["revenge"] * b["star"]
    dt = pd.to_datetime(b["date"])
    b["td_showcase"] = ((dt.dt.month == 2) & (dt.dt.day <= 10)).astype(float)
    b["milestone65"] = pd.to_numeric(b.get("tgi"), errors="coerce").between(62, 67).astype(float)
    b["post65"] = (pd.to_numeric(b.get("tgi"), errors="coerce") >= 65).astype(float)
    b["late_season"] = pd.to_numeric(b.get("late_season"), errors="coerce").fillna(0.0)
    b["elim_proxy"] = pd.to_numeric(b.get("elim_proxy"), errors="coerce").fillna(0.0)
    b["elim_vet"] = b["elim_proxy"] * (b["age"] >= 30).astype(float)
    b["elim_star"] = b["elim_proxy"] * b["star"]
    b["prior_bad"] = pd.to_numeric(b.get("prev_bad_stat"), errors="coerce").fillna(0.0)
    b["prior_hot"] = pd.to_numeric(b.get("prev_hot_stat"), errors="coerce").fillna(0.0)
    b["natl_x_bad"] = b["national"] * b["prior_bad"]
    b["natl_x_hot"] = b["national"] * b["prior_hot"]
    b["slump_fp_z"] = pd.to_numeric(b.get("slump_fp_z"), errors="coerce").fillna(0.0)
    b["slump_fp_vol"] = pd.to_numeric(b.get("slump_fp_vol"), errors="coerce").fillna(0.0)
    b["slump_fp_x_bad"] = b["slump_fp_z"] * b["prior_bad"]
    b["slump_vol_x_bad"] = b["slump_fp_vol"] * b["prior_bad"]
    b["cr_revenge_tv"] = b["revenge"] * b["national"]
    b["cr_slump_natl"] = b["slump_fp_z"] * b["prior_bad"] * b["national"]
    b["cr_elim_vet"] = b["elim_proxy"] * (b["age"] >= 30).astype(float) * b["starter"]
    b["backup_to_starter"] = pd.to_numeric(b.get("backup_to_starter"), errors="coerce").fillna(0.0)
    b["first_start_motor"] = pd.to_numeric(b.get("first_start_motor"), errors="coerce").fillna(0.0)
    b["benched_prior"] = pd.to_numeric(b.get("benched_prior"), errors="coerce").fillna(0.0)
    for c in NBA_MODELS["M_CREATIVE"]:
        b[c] = pd.to_numeric(b.get(c), errors="coerce").replace([np.inf, -np.inf], np.nan).fillna(0.0)
    b = b.reset_index(drop=True)
    log(f"NBA hist rows={len(b)} seasons={b['season'].value_counts().sort_index().to_dict()} "
        f"team_match={b['national'].notna().mean():.3f} rev_rate={b['revenge'].mean():.3f} "
        f"slump_fp_nonzero={(b['slump_fp_z'] != 0).mean():.3f}")
    return b


# ---------------------------------------------------------------------------
# NHL: psychology historical panel
# ---------------------------------------------------------------------------
NHL_MKTS = {"player_points": "points", "player_shots_on_goal": "sog"}
NHL_MODELS = {
    "M_REVENGE": ["revenge", "revenge_first", "revenge_star", "homecoming"],
    "M_HANGOVER": ["rest", "b2b", "three_in_four", "travel_km", "tz_shift", "east_shift",
                   "trip_idx", "divisional", "backup"],
    "M_ROLE": ["backup", "pp_share_prior", "pp_share_trend", "toi_prior", "toi_trend",
               "pp_unit_share_prior"],
    "M_SLUMP": ["slump_fp_z", "slump_fp_vol", "prior_bad", "prior_hot", "slump_fp_x_bad",
                "slump_vol_x_bad"],
}
NHL_CREATIVE = ["cr_revenge_homecoming", "cr_slump_homecoming", "cr_backup_revenge"]
_nhl_base = list(dict.fromkeys([f for v in NHL_MODELS.values() for f in v]))
NHL_MODELS["M_ALL"] = _nhl_base
NHL_MODELS["M_CREATIVE"] = _nhl_base + NHL_CREATIVE


def parse_raw_nhl_boxes():
    files = sorted(glob.glob(os.path.join(NHL_BOX_RAW, "*.json")))
    rows, seen = [], set()
    for p in files:
        try:
            d = json.load(open(p))
        except Exception:
            continue
        gid = str(d.get("id", ""))
        if not gid or gid in seen:
            continue
        seen.add(gid)
        gd = str(d.get("gameDate", ""))[:10]
        try:
            st = datetime.fromisoformat(str(d.get("startTimeUTC", "")).replace("Z", "+00:00"))
            date_et = st.astimezone(ET).strftime("%Y-%m-%d") if st.tzinfo else gd
        except Exception:
            date_et = gd
        home_ab = norm_team((d.get("homeTeam") or {}).get("abbrev", ""))
        away_ab = norm_team((d.get("awayTeam") or {}).get("abbrev", ""))
        pbg = d.get("playerByGameStats") or {}
        for side_key, team, opp, home in (("awayTeam", away_ab, home_ab, 0),
                                         ("homeTeam", home_ab, away_ab, 1)):
            side = pbg.get(side_key) or {}
            if not team:
                continue
            for grp in ("forwards", "defense", "goalies"):
                for pl in side.get(grp) or []:
                    pid = str(pl.get("playerId", "") or "")
                    if not pid:
                        continue
                    toi_s = str(pl.get("toi", "0:00"))
                    try:
                        mm, ss = toi_s.split(":")[:2]
                        toi = float(mm) + float(ss) / 60.0
                    except Exception:
                        toi = 0.0
                    rows.append({
                        "season": "2026-27", "gid": gid, "date": date_et, "team": team,
                        "opp": opp, "home": home, "pid": pid, "toi": toi,
                        "y_points": float(pl.get("points") or 0.0),
                        "y_goals": float(pl.get("goals") or 0.0),
                        "y_assists": float(pl.get("assists") or 0.0),
                        "y_sog": float(pl.get("sog") or 0.0),
                        "played": int(toi > 0),
                    })
    return pd.DataFrame(rows)


def build_nhl_features():
    log("NHL: load dataset + append raw boxes for Dec-2026 coverage")
    cols = ["season", "gid", "date", "team", "opp", "home", "pid", "cur_toi", "y_points",
            "y_sog", "cur_pp_toi", "pp_share", "rest", "b2b", "three_in_four", "tz_shift",
            "east_shift", "travel_km", "trip_idx", "homecoming", "backup", "divisional",
            "pp_share_prior", "pp_share_trend", "toi_prior", "toi_trend", "pp_unit_share_prior"]
    have = pq.ParquetFile(NHL_DATASET).schema.names
    d = pd.read_parquet(NHL_DATASET, columns=[c for c in cols if c in have])
    d["season"] = d["season"].astype(str)
    d["gid"] = d["gid"].astype(str)
    d["date"] = d["date"].astype(str).str[:10]
    d["pid"] = d["pid"].astype(str)
    d["team"] = d["team"].map(norm_team); d["opp"] = d["opp"].map(norm_team)
    d["toi"] = pd.to_numeric(d["cur_toi"], errors="coerce").fillna(0.0)
    d["played"] = (d["toi"] > 0).astype(int)
    raw = parse_raw_nhl_boxes()
    if len(raw):
        raw = raw[~raw["gid"].isin(set(d["gid"]))].copy()
        for c in d.columns:
            if c not in raw.columns:
                raw[c] = np.nan
        raw["played"] = (pd.to_numeric(raw["toi"], errors="coerce").fillna(0) > 0).astype(int)
        comb = pd.concat([d, raw[list(d.columns)]], ignore_index=True)
    else:
        comb = d
    comb = comb.drop_duplicates(["gid", "pid"], keep="first").reset_index(drop=True)
    # derive schedule rest/b2b/three_in_four from combined team schedule for rows missing them
    sched = comb[["season", "team", "gid", "date"]].drop_duplicates().copy()
    sched = sched.sort_values(["season", "team", "date", "gid"]).reset_index(drop=True)
    g = sched.groupby(["season", "team"], sort=False)
    sched["prev_date"] = g["date"].shift(1)
    dd = (pd.to_datetime(sched["date"]) - pd.to_datetime(sched["prev_date"])).dt.days
    sched["rest_c"] = dd - 1
    sched["b2b_c"] = (dd <= 1).astype(float)
    comb = comb.merge(sched[["gid", "team", "rest_c", "b2b_c"]], on=["gid", "team"], how="left")
    comb["rest"] = pd.to_numeric(comb.get("rest"), errors="coerce").fillna(comb["rest_c"])
    comb["b2b"] = pd.to_numeric(comb.get("b2b"), errors="coerce").fillna(comb["b2b_c"])
    played = comb[comb["played"] == 1].copy()
    played["points"] = pd.to_numeric(played["y_points"], errors="coerce").fillna(0.0)
    played["sog"] = pd.to_numeric(played["y_sog"], errors="coerce").fillna(0.0)
    common, slumps = build_player_causal(
        played, pid_col="pid", team_col="team", opp_col="opp", season_col="season",
        date_col="date", gid_col="gid", stat_cols=("points", "sog"), vol_col="toi",
        window=10, K=8.0)
    # extras keyed (gid,pid)
    extra_cols = ["gid", "pid", "season", "date", "team", "opp", "home", "rest", "b2b",
                  "three_in_four", "tz_shift", "east_shift", "travel_km", "trip_idx",
                  "homecoming", "backup", "divisional", "pp_share_prior", "pp_share_trend",
                  "toi_prior", "toi_trend", "pp_unit_share_prior", "toi", "y_points", "y_sog"]
    extras = comb[[c for c in extra_cols if c in comb.columns]].drop_duplicates(["gid", "pid"]).copy()
    for c in ["rest", "b2b", "three_in_four", "tz_shift", "east_shift", "travel_km", "trip_idx",
              "homecoming", "backup", "divisional", "pp_share_prior", "pp_share_trend",
              "toi_prior", "toi_trend", "pp_unit_share_prior", "toi", "home"]:
        if c in extras.columns:
            extras[c] = pd.to_numeric(extras[c], errors="coerce")
    extras = extras.merge(common[["gid", "pid"] + [c for c in common.columns
                                                     if c in ("revenge", "revenge_first", "star", "starter")]],
                          on=["gid", "pid"], how="left")
    extras["revenge_star"] = extras["revenge"].fillna(0) * extras["star"].fillna(0)
    extras["backup"] = extras.get("backup", 0).fillna(0.0) if "backup" in extras.columns else 0.0
    extras["homecoming"] = extras.get("homecoming", 0).fillna(0.0) if "homecoming" in extras.columns else 0.0
    extras["cr_revenge_homecoming"] = extras["revenge"].fillna(0) * extras["homecoming"]
    extras["cr_backup_revenge"] = extras["backup"] * extras["revenge"].fillna(0)
    s2 = slumps.copy()
    s2["prev_bad_stat"] = pd.to_numeric(s2["prev_bad_stat"], errors="coerce").fillna(0.0)
    s2["prev_hot_stat"] = pd.to_numeric(s2["prev_hot_stat"], errors="coerce").fillna(0.0)
    s2["slump_fp_z"] = pd.to_numeric(s2["slump_fp_z"], errors="coerce").fillna(0.0)
    s2["slump_fp_vol"] = pd.to_numeric(s2["slump_fp_vol"], errors="coerce").fillna(0.0)
    s2["prior_bad"] = s2["prev_bad_stat"]
    s2["prior_hot"] = s2["prev_hot_stat"]
    s2["slump_fp_x_bad"] = s2["slump_fp_z"] * s2["prior_bad"]
    s2["slump_vol_x_bad"] = s2["slump_fp_vol"] * s2["prior_bad"]
    extras = extras.merge(s2[["gid", "pid", "stat", "slump_fp_z", "slump_fp_vol", "prior_bad",
                              "prior_hot", "slump_fp_x_bad", "slump_vol_x_bad"]],
                          on=["gid", "pid"], how="left")
    extras["cr_slump_homecoming"] = extras["slump_fp_z"].fillna(0) * extras["prior_bad"].fillna(0) * extras["homecoming"]
    log(f"NHL features rows={len(extras)} played={int(played['gid'].nunique())} gids "
        f"seasons={extras.groupby('season').size().to_dict()} raw_appended={int(raw['gid'].nunique()) if len(raw) else 0}")
    return extras, slumps, comb


def build_nhl_hist(extras, slumps):
    log("NHL: build historical main-line props panel from real-vig book_contract")
    l = pd.read_parquet(PARLAY_LEGS, columns=["sport", "season", "date", "gid", "entity", "market",
                                              "side", "line", "ask", "fair", "hit", "price_source"])
    l = l[(l["sport"] == "NHL") & (l["price_source"] == "book_contract") & (l["side"] == "YES")].copy()
    l = l[l["market"].isin(NHL_MKTS)].copy()
    l["season"] = l["season"].astype(str)
    l["gid"] = l["gid"].astype(str)
    l["date"] = l["date"].astype(str).str[:10]
    for c in ["line", "ask", "fair", "hit"]:
        l[c] = pd.to_numeric(l[c], errors="coerce")
    l["spread"] = l["ask"] - l["fair"]
    l = l[l["fair"].between(1e-4, 1 - 1e-4) & l["ask"].between(1e-4, 1 - 1e-4) &
          l["hit"].notna() & (l["spread"].abs() > 1e-9) & (l["spread"] <= 0.05) &
          (l["spread"] >= -0.10)].copy()
    l = l[~l["date"].str.slice(5, 10).isin(["11-28", "11-29"])].copy()
    l["dist50"] = (l["fair"] - 0.5).abs()
    ml = l.sort_values(["dist50", "line"]).groupby(["gid", "entity", "market"])["line"].first().rename("main_line").reset_index()
    l = l.merge(ml, on=["gid", "entity", "market"], how="left")
    l = l[(l["line"] - l["main_line"]).abs() < 0.01].copy()
    l["y"] = l["hit"].astype(float)
    l["p_market"] = l["fair"].astype(float)
    # pid map via contracts
    con = duckdb.connect()
    cmap = con.execute(f"SELECT DISTINCT gid, player, CAST(pid AS VARCHAR) AS pid FROM '{NHL_CONTRACTS}'").fetchdf()
    cmap["gid"] = cmap["gid"].astype(str)
    cmap["nn"] = cmap["player"].map(norm_name)
    cmap = cmap.drop_duplicates(["gid", "nn"])
    l["nn"] = l["entity"].map(norm_name)
    l = l.merge(cmap[["gid", "nn", "pid"]], on=["gid", "nn"], how="left")
    pid_match = float(l["pid"].notna().mean())
    l["pid"] = l["pid"].fillna("nan").astype(str)
    l["stat"] = l["market"].map(NHL_MKTS)
    l["market"] = l["stat"]
    ecols = [c for c in extras.columns if c not in ("gid", "pid", "season", "date", "team", "opp", "stat")]
    e2 = extras.drop_duplicates(["gid", "pid", "stat"])[["gid", "pid", "stat"] + ecols]
    l = l.merge(e2, on=["gid", "pid", "stat"], how="left")
    l = l[l["rest"].notna() | l["slump_fp_z"].notna()].copy()
    for c in ["rest", "b2b", "three_in_four", "tz_shift", "east_shift", "travel_km", "trip_idx",
              "homecoming", "backup", "divisional", "pp_share_prior", "pp_share_trend",
              "toi_prior", "toi_trend", "pp_unit_share_prior", "revenge", "revenge_first",
              "revenge_star", "homecoming", "slump_fp_z", "slump_fp_vol", "prior_bad", "prior_hot",
              "slump_fp_x_bad", "slump_vol_x_bad", "cr_revenge_homecoming", "cr_slump_homecoming",
              "cr_backup_revenge"] + NHL_CREATIVE:
        if c in l.columns:
            l[c] = pd.to_numeric(l[c], errors="coerce").replace([np.inf, -np.inf], np.nan).fillna(0.0)
    l["date"] = l["date"].astype(str)
    l["gid"] = l["gid"].astype(str)
    log(f"NHL hist legs={len(l)} seasons={l['season'].value_counts().sort_index().to_dict()} "
        f"pid_match={pid_match:.3f} feat_cover={float(l['slump_fp_z'].mean() if len(l) else 0):.3f} "
        f"rev_rate={float(l['revenge'].mean()) if len(l) else 0:.3f}")
    return l


# ---------------------------------------------------------------------------
# NFL: psychology historical panel
# ---------------------------------------------------------------------------
NFL_MKTS = {"player_receptions": "rec", "player_reception_yds": "rec_yds", "player_rush_yds": "rush_yds"}
NFL_MODELS = {
    "M_REVENGE": ["revenge", "revenge_first", "revenge_star"],
    "M_COACH": ["new_coach", "games_since_coach_change"],
    "M_HANGOVER": ["short_week", "long_rest", "team_rest", "div_game", "weekday_night",
                   "bad_weather", "wind_ge10", "cold_le32", "prev_ot", "party_city", "party_layover"],
    "M_ROLE": ["snap_jump", "snap_breakout", "target_share_jump", "usage_jump",
               "snap_pct_ewm5", "target_share_ewm5"],
    "M_ELIM": ["eliminated", "elim_vet", "veteran_milestone", "late_season"],
    "M_SLUMP": ["slump_fp_z", "slump_fp_vol", "prior_bad", "prior_hot", "slump_fp_x_bad",
                "slump_vol_x_bad"],
}
NFL_CREATIVE = ["cr_revenge_night", "cr_slump_primetime", "cr_coach_snap"]
_nfl_base = list(dict.fromkeys([f for v in NFL_MODELS.values() for f in v]))
NFL_MODELS["M_ALL"] = _nfl_base
NFL_MODELS["M_CREATIVE"] = _nfl_base + NFL_CREATIVE


def build_nfl_features():
    log("NFL: load dataset seasons 2023-2025 + nfl_games coach/OT/standings log")
    cols = ["season", "gid", "date", "week", "team", "opponent", "home_flag", "pid", "player_name",
            "position", "targets", "carries", "receptions", "receiving_yards", "rushing_yards",
            "snap_pct", "snap_pct_ewm5", "snap_pct_ewm10", "target_share_ewm5", "target_share_ewm10",
            "targets_ewm5", "targets_ewm10", "carries_ewm5", "carries_ewm10", "wopr",
            "team_rest", "short_week", "long_rest", "div_game", "weekday_night", "bad_weather",
            "wind_ge10", "cold_le32", "dome", "games_played_prior", "team_spread", "total_line"]
    have = pq.ParquetFile(NFL_DATASET).schema.names
    d = pd.read_parquet(NFL_DATASET, columns=[c for c in cols if c in have])
    d = d[d["season"].isin([2023, 2024, 2025])].copy()
    d["season"] = d["season"].astype(int).map(lambda s: f"{s}-{str(s+1)[-2:]}")
    d["season_i"] = d["season"].str[:4].astype(int)
    d["gid"] = d["gid"].astype(str)
    d["date"] = pd.to_datetime(d["date"]).dt.strftime("%Y-%m-%d")
    d["pid"] = d["pid"].astype(str)
    d["team"] = d["team"].map(norm_team); d["opp"] = d["opponent"].map(norm_team)
    d["nn"] = d["player_name"].map(norm_name)
    for c in ["targets", "carries", "receptions", "receiving_yards", "rushing_yards", "snap_pct",
              "snap_pct_ewm5", "snap_pct_ewm10", "target_share_ewm5", "target_share_ewm10",
              "targets_ewm5", "targets_ewm10", "carries_ewm5", "carries_ewm10", "wopr",
              "team_rest", "short_week", "long_rest", "div_game", "weekday_night", "bad_weather",
              "wind_ge10", "cold_le32", "dome", "games_played_prior", "team_spread", "total_line"]:
        if c in d.columns:
            d[c] = pd.to_numeric(d[c], errors="coerce")
    d = d.drop_duplicates(["gid", "pid"], keep="first").reset_index(drop=True)
    d["rec"] = d["receptions"].fillna(0.0)
    d["rec_yds"] = d["receiving_yards"].fillna(0.0)
    d["rush_yds"] = d["rushing_yards"].fillna(0.0)
    d["usage"] = d["targets"].fillna(0.0) + d["carries"].fillna(0.0)
    played = d.copy()
    common, slumps = build_player_causal(
        played, pid_col="pid", team_col="team", opp_col="opp", season_col="season",
        date_col="date", gid_col="gid", stat_cols=("rec", "rec_yds", "rush_yds"),
        vol_col="usage", window=8, K=8.0)
    # team game log from nfl_games for coach / OT / standings
    g = pd.read_csv(NFL_GAMES, usecols=["season", "week", "gameday", "home_team", "away_team",
                                        "home_score", "away_score", "overtime", "home_coach", "away_coach"])
    g = g[g["season"].between(2022, 2025)].copy()
    g["home_team"] = g["home_team"].map(norm_team); g["away_team"] = g["away_team"].map(norm_team)
    tr = []
    for r in g.itertuples(index=False):
        for team, opp, sc, osc, coach, home in (
                (r.home_team, r.away_team, r.home_score, r.away_score, r.home_coach, 1),
                (r.away_team, r.home_team, r.away_score, r.home_score, r.away_coach, 0)):
            tr.append({"season": int(r.season), "week": int(r.week), "team": team, "opp": opp,
                       "home": home, "pts": sc, "opp_pts": osc, "coach": coach,
                       "ot": int(bool(r.overtime)) if pd.notna(r.overtime) else 0})
    tlog = pd.DataFrame(tr)
    tlog["win"] = (pd.to_numeric(tlog["pts"], errors="coerce") > pd.to_numeric(tlog["opp_pts"], errors="coerce")).astype(float)
    tlog = tlog.sort_values(["season", "week", "team"]).reset_index(drop=True)
    tlog["prev_coach"] = tlog.groupby("team", sort=False)["coach"].shift(1)
    tlog["prev_ot"] = tlog.groupby("team", sort=False)["ot"].shift(1).fillna(0)
    changed = ((tlog["coach"] != tlog["prev_coach"]) | tlog["prev_coach"].isna()).astype(int)
    tlog["coach_change"] = changed
    streak_id = changed.cumsum()
    tlog["games_since_coach_change"] = tlog.groupby(streak_id).cumcount() + 1
    tlog["games_since_coach_change"] = tlog.groupby(["team", "coach"]).cumcount() + 1
    tlog["new_coach"] = (tlog["games_since_coach_change"] <= 5).astype(float)
    tlog["prior_gp"] = tlog.groupby(["season", "team"]).cumcount()
    tlog["prior_win"] = _prev_cum(tlog, "win", ["season", "team"])
    tlog["winpct_prior"] = tlog["prior_win"] / tlog["prior_gp"].replace(0, np.nan)
    tlog["eliminated"] = ((tlog["week"] >= 15) & (tlog["winpct_prior"].fillna(0.5) <= 0.35)).astype(float)
    tlog["season_label"] = tlog["season"].map(lambda s: f"{s}-{str(s+1)[-2:]}")
    tkeep = ["season_label", "week", "team", "opp", "home", "prev_ot", "new_coach",
             "games_since_coach_change", "eliminated", "winpct_prior"]
    tl = tlog[tkeep].rename(columns={"new_coach": "new_coach_t", "games_since_coach_change": "gscc_t",
                                     "prev_ot": "prev_ot_t", "eliminated": "eliminated_t",
                                     "winpct_prior": "winpct_prior_t", "opp": "opp_t", "home": "home_t"})
    extras = d[["gid", "pid", "season", "date", "team", "opp", "week", "home_flag", "nn"] + [c for c in
               ["position", "snap_pct", "snap_pct_ewm5", "snap_pct_ewm10", "target_share_ewm5",
                "target_share_ewm10", "targets_ewm5", "targets_ewm10", "carries_ewm5", "carries_ewm10",
                "wopr", "team_rest", "short_week", "long_rest", "div_game", "weekday_night",
                "bad_weather", "wind_ge10", "cold_le32", "dome", "games_played_prior",
                "team_spread", "total_line"] if c in d.columns]].copy()
    extras = extras.merge(tl, left_on=["season", "week", "team"], right_on=["season_label", "week", "team"], how="left")
    extras = extras.drop(columns=["season_label"], errors="ignore")
    extras["new_coach"] = extras.get("new_coach_t", 0)
    extras["games_since_coach_change"] = extras.get("gscc_t", 1)
    extras["new_coach"] = pd.to_numeric(extras["new_coach"], errors="coerce").fillna(0.0)
    extras["games_since_coach_change"] = pd.to_numeric(extras["games_since_coach_change"], errors="coerce").fillna(1.0)
    extras["prev_ot"] = pd.to_numeric(extras.get("prev_ot_t"), errors="coerce").fillna(0.0)
    extras["eliminated"] = pd.to_numeric(extras.get("eliminated_t"), errors="coerce").fillna(0.0)
    gpp = pd.to_numeric(extras.get("games_played_prior"), errors="coerce").fillna(0.0)
    extras["elim_vet"] = extras["eliminated"] * (gpp >= 64).astype(float)
    extras["veteran_milestone"] = gpp.between(60, 67).astype(float)
    extras["late_season"] = (pd.to_numeric(extras["week"], errors="coerce") >= 15).astype(float)
    extras["snap_jump"] = extras.get("snap_pct_ewm5", 0) - extras.get("snap_pct_ewm10", 0)
    extras["snap_breakout"] = ((extras.get("snap_pct_ewm5", 0) > 0.55) &
                               (extras.get("snap_pct_ewm10", 0) < 0.35)).astype(float)
    extras["target_share_jump"] = extras.get("target_share_ewm5", 0) - extras.get("target_share_ewm10", 0)
    extras["usage_jump"] = ((extras.get("targets_ewm5", 0) + extras.get("carries_ewm5", 0)) -
                            (extras.get("targets_ewm10", 0) + extras.get("carries_ewm10", 0)))
    nfl_party = {"LV", "MIA", "LA", "LAL", "LAC", "NO"}
    opp_n = extras["opp"].map(norm_team)
    extras["opp"] = opp_n
    extras["party_city"] = ((pd.to_numeric(extras["home_flag"], errors="coerce").fillna(1) == 0) &
                            opp_n.isin(nfl_party)).astype(float)
    extras["party_layover"] = extras["party_city"] * (pd.to_numeric(extras.get("long_rest"), errors="coerce").fillna(0) == 1).astype(float)
    extras = extras.merge(common[["gid", "pid", "revenge", "revenge_first", "star"]], on=["gid", "pid"], how="left")
    extras["revenge"] = pd.to_numeric(extras["revenge"], errors="coerce").fillna(0.0)
    extras["revenge_first"] = pd.to_numeric(extras["revenge_first"], errors="coerce").fillna(0.0)
    extras["star"] = ((pd.to_numeric(extras.get("snap_pct_ewm10"), errors="coerce").fillna(0) >= 0.65)).astype(float)
    extras["revenge_star"] = extras["revenge"] * extras["star"]
    s2 = slumps.copy()
    s2["prior_bad"] = pd.to_numeric(s2["prev_bad_stat"], errors="coerce").fillna(0.0)
    s2["prior_hot"] = pd.to_numeric(s2["prev_hot_stat"], errors="coerce").fillna(0.0)
    s2["slump_fp_z"] = pd.to_numeric(s2["slump_fp_z"], errors="coerce").fillna(0.0)
    s2["slump_fp_vol"] = pd.to_numeric(s2["slump_fp_vol"], errors="coerce").fillna(0.0)
    s2["slump_fp_x_bad"] = s2["slump_fp_z"] * s2["prior_bad"]
    s2["slump_vol_x_bad"] = s2["slump_fp_vol"] * s2["prior_bad"]
    extras = extras.merge(s2[["gid", "pid", "stat", "slump_fp_z", "slump_fp_vol", "prior_bad",
                              "prior_hot", "slump_fp_x_bad", "slump_vol_x_bad"]],
                          on=["gid", "pid"], how="left")
    extras["cr_revenge_night"] = extras["revenge"] * pd.to_numeric(extras.get("weekday_night"), errors="coerce").fillna(0)
    extras["cr_slump_primetime"] = extras["slump_fp_z"].fillna(0) * extras["prior_bad"].fillna(0) * pd.to_numeric(extras.get("weekday_night"), errors="coerce").fillna(0)
    extras["cr_coach_snap"] = extras["new_coach"] * extras["snap_jump"].fillna(0)
    log(f"NFL features rows={len(extras)} seasons={extras['season'].value_counts().sort_index().to_dict()} "
        f"coach_rate={float(extras['new_coach'].mean()):.4f} rev_rate={float(extras['revenge'].mean()):.4f}")
    return extras, slumps


def build_nfl_hist(extras):
    log("NFL: build historical main-line props panel from real-vig book_contract")
    l = pd.read_parquet(PARLAY_LEGS, columns=["sport", "season", "date", "gid", "entity", "market",
                                              "side", "line", "ask", "fair", "hit", "price_source"])
    l = l[(l["sport"] == "NFL") & (l["price_source"] == "book_contract") & (l["side"] == "YES")].copy()
    l = l[l["market"].isin(NFL_MKTS)].copy()
    l["season"] = l["season"].astype(str)
    l["gid"] = l["gid"].astype(str)
    l["date"] = l["date"].astype(str).str[:10]
    for c in ["line", "ask", "fair", "hit"]:
        l[c] = pd.to_numeric(l[c], errors="coerce")
    l["spread"] = l["ask"] - l["fair"]
    l = l[l["fair"].between(1e-4, 1 - 1e-4) & l["ask"].between(1e-4, 1 - 1e-4) &
          l["hit"].notna() & (l["spread"].abs() > 1e-9) & (l["spread"] <= 0.05) &
          (l["spread"] >= -0.10)].copy()
    l = l[~l["date"].str.slice(5, 10).isin(["11-28", "11-29"])].copy()
    l["dist50"] = (l["fair"] - 0.5).abs()
    ml = l.sort_values(["dist50", "line"]).groupby(["gid", "entity", "market"])["line"].first().rename("main_line").reset_index()
    l = l.merge(ml, on=["gid", "entity", "market"], how="left")
    l = l[(l["line"] - l["main_line"]).abs() < 0.01].copy()
    l["y"] = l["hit"].astype(float)
    l["p_market"] = l["fair"].astype(float)
    con = duckdb.connect()
    dmap = con.execute(f"SELECT DISTINCT gid, player_name, CAST(pid AS VARCHAR) AS pid FROM '{NFL_DATASET}'").fetchdf()
    dmap["gid"] = dmap["gid"].astype(str)
    dmap["nn"] = dmap["player_name"].map(norm_name)
    dmap = dmap.drop_duplicates(["gid", "nn"])
    l["nn"] = l["entity"].map(norm_name)
    l = l.merge(dmap[["gid", "nn", "pid"]], on=["gid", "nn"], how="left")
    pid_match = float(l["pid"].notna().mean())
    l["pid"] = l["pid"].fillna("nan").astype(str)
    l["stat"] = l["market"].map(NFL_MKTS)
    l["market"] = l["stat"]
    ecols = [c for c in extras.columns if c not in ("gid", "pid", "season", "date", "team", "opp", "stat", "nn")]
    e2 = extras.drop_duplicates(["gid", "pid", "stat"])[["gid", "pid", "stat"] + ecols]
    l = l.merge(e2, on=["gid", "pid", "stat"], how="left")
    l = l[l["new_coach"].notna() | l["slump_fp_z"].notna()].copy()
    for c in [c for v in NFL_MODELS.values() for c in v] + NFL_CREATIVE:
        if c in l.columns:
            l[c] = pd.to_numeric(l[c], errors="coerce").replace([np.inf, -np.inf], np.nan).fillna(0.0)
    l["date"] = l["date"].astype(str)
    l["gid"] = l["gid"].astype(str)
    log(f"NFL hist legs={len(l)} seasons={l['season'].value_counts().sort_index().to_dict()} "
        f"pid_match={pid_match:.3f} rev_rate={float(l['revenge'].mean()) if len(l) else 0:.3f} "
        f"coach_rate={float(l['new_coach'].mean()) if len(l) else 0:.3f}")
    return l


# ---------------------------------------------------------------------------
# NCAAB: team-level psychology historical panel + F3 frame
# ---------------------------------------------------------------------------
def load_ncaab_closing():
    cl = pd.read_parquet(NCAAB_CLOSING)
    cl["po"] = am2p(cl["over_odds"])
    cl["pu"] = am2p(cl["under_odds"])
    cl["ph"] = am2p(cl["home_spread_odds"])
    cl["pa"] = am2p(cl["away_spread_odds"])
    cl["p_over"] = np.where((cl["po"] + cl["pu"]) > 0, cl["po"] / (cl["po"] + cl["pu"]), np.nan)
    cl["p_home"] = np.where((cl["ph"] + cl["pa"]) > 0, cl["ph"] / (cl["ph"] + cl["pa"]), np.nan)
    cg = cl.groupby(["game_id", "season"]).agg(
        total=("total", "median"), home_spread=("home_spread", "median"),
        p_over=("p_over", "median"), p_home=("p_home", "median"),
        n_books=("p_over", "count")).reset_index()
    return cg


def ncaab_team_table(years):
    parts = []
    cols = ["game_id", "season", "game_date", "game_date_time", "team_id", "team_abbreviation",
            "team_home_away", "team_score", "opponent_team_id", "opponent_team_score",
            "field_goals_attempted", "free_throws_attempted", "offensive_rebounds", "turnovers",
            "fouls", "three_point_field_goals_made", "three_point_field_goals_attempted"]
    for y in years:
        p = os.path.join(CBB, f"team_box_{y}.parquet")
        if not os.path.exists(p):
            continue
        av = pq.ParquetFile(p).schema.names
        d = pd.read_parquet(p, columns=[c for c in cols if c in av])
        d["season"] = y
        parts.append(d)
    if not parts:
        return pd.DataFrame()
    tb = pd.concat(parts, ignore_index=True)
    tb["game_id"] = pd.to_numeric(tb["game_id"], errors="coerce")
    tb = tb[tb["game_id"].notna()].copy()
    tb["game_id"] = tb["game_id"].astype(int)
    tb["et_date"] = _et_date_from_utc(tb["game_date_time"])
    tb["et_date"] = tb["et_date"].fillna(tb["game_date"].astype(str).str[:10])
    for c in ["team_score", "opponent_team_score", "field_goals_attempted", "free_throws_attempted",
              "offensive_rebounds", "turnovers", "fouls", "three_point_field_goals_made",
              "three_point_field_goals_attempted", "team_id", "opponent_team_id"]:
        tb[c] = pd.to_numeric(tb[c], errors="coerce")
    tb["is_home"] = tb["team_home_away"].astype(str).str.lower().eq("home")
    tb["poss"] = (tb["field_goals_attempted"].fillna(0) + 0.44 * tb["free_throws_attempted"].fillna(0)
                  - tb["offensive_rebounds"].fillna(0) + tb["turnovers"].fillna(0))
    tb = tb[(tb["poss"] > 25) & (tb["poss"] < 160)].copy()
    tb["pts"] = tb["team_score"].fillna(0)
    tb["opp_pts"] = tb["opponent_team_score"].fillna(0)
    tb["win"] = (tb["pts"] > tb["opp_pts"]).astype(float)
    tb["loss"] = (tb["pts"] < tb["opp_pts"]).astype(float)
    tb["tpm"] = tb["three_point_field_goals_made"].fillna(0)
    tb["tpa"] = tb["three_point_field_goals_attempted"].fillna(0)
    tb["fta"] = tb["free_throws_attempted"].fillna(0)
    tb["fga"] = tb["field_goals_attempted"].fillna(0)
    tb["fouls"] = tb["fouls"].fillna(0)
    # periods (OT flag) from game features
    try:
        ft = pd.read_parquet(NCAAB_FEAT, columns=["game_id", "periods"])
        ft["game_id"] = pd.to_numeric(ft["game_id"], errors="coerce")
        ft = ft.dropna(subset=["game_id"]).drop_duplicates("game_id")
        ft["game_id"] = ft["game_id"].astype(int)
        tb = tb.merge(ft, on="game_id", how="left")
    except Exception:
        tb["periods"] = 4
    tb["ot_game"] = (pd.to_numeric(tb.get("periods"), errors="coerce").fillna(4) > 4).astype(float)
    tb = tb.sort_values(["season", "team_id", "et_date", "game_id"]).reset_index(drop=True)
    for c in ["tpm", "tpa", "fta", "fga", "fouls", "poss", "pts", "opp_pts", "win", "loss"]:
        tb["prior_" + c] = _prev_cum(tb, c, ["season", "team_id"])
    tb["prior_gp"] = tb.groupby(["season", "team_id"]).cumcount()
    r = lambda x: x.replace(0, np.nan)
    tb["prior_3p"] = tb["prior_tpm"] / r(tb["prior_tpa"])
    tb["prior_tpa_rate"] = tb["prior_tpa"] / r(tb["prior_poss"])
    tb["prior_fta_rate"] = tb["prior_fta"] / r(tb["prior_fga"])
    tb["prior_foul_rate"] = tb["prior_fouls"] / r(tb["prior_poss"])
    tb["prior_winpct"] = tb["prior_win"] / r(tb["prior_gp"])
    tb["prior_poss_pg"] = tb["prior_poss"] / r(tb["prior_gp"])
    # rest / b2b / prev_ot / OT hangover per team
    g = tb.groupby(["season", "team_id"], sort=False)
    tb["prev_date"] = g["et_date"].shift(1)
    dd = (pd.to_datetime(tb["et_date"]) - pd.to_datetime(tb["prev_date"])).dt.days
    tb["rest_days"] = dd - 1
    tb["b2b"] = (dd <= 1).astype(float)
    tb["prev_ot"] = g["ot_game"].shift(1).fillna(0.0)
    tb["ot_b2b"] = tb["prev_ot"] * tb["b2b"]
    # h2h prior losses this season
    tb = tb.sort_values(["season", "team_id", "opponent_team_id", "et_date", "game_id"])
    tb["h2h_prior_losses"] = tb.groupby(["season", "team_id", "opponent_team_id"])["loss"].cumsum() - tb["loss"]
    tb = tb.sort_values(["season", "team_id", "et_date", "game_id"]).reset_index(drop=True)
    # team-level slump-response fingerprint (EB K=8) on margin z + possession ratio
    tb = add_ncaab_team_slump(tb)
    return tb


def add_ncaab_team_slump(tb, window=10, K=8.0):
    d = tb.copy()
    d["margin"] = d["pts"] - d["opp_pts"]
    d = d.sort_values(["team_id", "et_date", "game_id"]).reset_index(drop=True)
    g = d.groupby("team_id", sort=False)
    m_mean = g["margin"].transform(lambda s: s.shift(1).rolling(window, min_periods=3).mean())
    m_sd = g["margin"].transform(lambda s: s.shift(1).rolling(window, min_periods=3).std())
    d["z_margin_t"] = (d["margin"] - m_mean) / pd.to_numeric(m_sd, errors="coerce").clip(lower=3.0)
    p_mean = g["poss"].transform(lambda s: s.shift(1).rolling(window, min_periods=3).mean())
    d["vol_ratio_t"] = d["poss"] / p_mean.clip(lower=30.0) - 1.0
    d["prev_bad_t"] = (d.groupby("team_id", sort=False)["z_margin_t"].shift(1) < -0.75).fillna(False).astype(float)
    d["prev_hot_t"] = (d.groupby("team_id", sort=False)["z_margin_t"].shift(1) > 0.75).fillna(False).astype(float)
    # pairs: prev_bad -> response z, response vol
    pair = d.loc[d["prev_bad_t"] == 1, ["team_id", "et_date", "z_margin_t", "vol_ratio_t"]].copy()
    pair.columns = ["team_id", "pdate", "resp_z", "resp_v"]
    pair["resp_z"] = pd.to_numeric(pair["resp_z"], errors="coerce").fillna(0.0).clip(-3, 3)
    pair["resp_v"] = pd.to_numeric(pair["resp_v"], errors="coerce").fillna(0.0).clip(-1, 1)
    out_fp = np.zeros(len(d)); out_fv = np.zeros(len(d))
    if len(pair):
        pair = pair.sort_values(["team_id", "pdate"]).reset_index(drop=True)
        gb = pair.groupby("team_id", sort=False)
        pair["cum_z"] = gb["resp_z"].cumsum().shift(1)
        pair["cum_v"] = gb["resp_v"].cumsum().shift(1)
        pair["cnt"] = gb.cumcount().shift(1)
        pair["cfg_z"] = (pair["cum_z"].fillna(0) / (pair["cnt"].fillna(0) + K)).clip(-2, 2)
        pair["cfg_v"] = (pair["cum_v"].fillna(0) / (pair["cnt"].fillna(0) + K)).clip(-0.5, 0.5)
        h_by = {k: v.sort_values("pdate") for k, v in pair.groupby("team_id", sort=False)}
        for tid, sub in d.groupby("team_id", sort=False):
            hh = h_by.get(tid)
            if hh is None or len(hh) == 0:
                continue
            hd = pd.to_datetime(hh["pdate"]).astype("int64").to_numpy()
            td = pd.to_datetime(sub["et_date"]).astype("int64").to_numpy()
            pos = np.searchsorted(hd, td, side="left") - 1
            ok = pos >= 0
            out_fp[sub.index.to_numpy()] = np.where(ok, hh["cfg_z"].to_numpy()[np.clip(pos, 0, len(hh) - 1)], 0.0)
            out_fv[sub.index.to_numpy()] = np.where(ok, hh["cfg_v"].to_numpy()[np.clip(pos, 0, len(hh) - 1)], 0.0)
    d["slump_fp_z_t"] = out_fp
    d["slump_fp_vol_t"] = out_fv
    d["slump_fp_x_bad_t"] = d["slump_fp_z_t"] * d["prev_bad_t"]
    return d.reset_index(drop=True)


NCAAB_REV = ["revenge_diff", "revenge_any", "revenge_avg", "rev_home_conf", "rev_away_conf"]
NCAAB_CTX = ["rest_diff", "home_b2b", "away_b2b", "neutral_f", "late_f", "tank_f", "locked_f",
             "bubble_f", "is_conf_f", "early_f", "prev_ot_h", "prev_ot_a", "ot_b2b_h", "ot_b2b_a"]
NCAAB_MECH_S = ["tpa_rate_diff", "fta_rate_diff", "foul_rate_diff", "poss_diff", "winpct_diff"]
NCAAB_MECH_T = ["tpa_rate_avg", "fta_rate_avg", "foul_rate_avg", "poss_avg", "winpct_absdiff"]
NCAAB_SLUMP_S = ["slump_fp_diff", "prev_bad_diff", "slump_bad_diff", "slump_bad_any"]
NCAAB_SLUMP_T = ["slump_fp_avg", "prev_bad_any", "slump_bad_avg", "slump_bad_any"]
NCAAB_CREATIVE_S = ["cr_rev_b2b_s", "cr_slump_conf_s", "cr_ot_rev_s"]
NCAAB_CREATIVE_T = ["cr_rev_b2b_t", "cr_slump_conf_t", "cr_ot_rev_t"]
NCAAB_ALL_S = list(dict.fromkeys(NCAAB_REV + NCAAB_CTX + NCAAB_SLUMP_S + NCAAB_MECH_S))
NCAAB_ALL_T = list(dict.fromkeys(NCAAB_REV + NCAAB_CTX + NCAAB_SLUMP_T + NCAAB_MECH_T))
NCAAB_MODELS_S = {
    "M_REVENGE": ["revenge_diff", "revenge_any", "rev_home_conf", "rev_away_conf"],
    "M_CONTEXT": NCAAB_CTX,
    "M_SLUMP": NCAAB_SLUMP_S,
    "M_MECH": NCAAB_MECH_S,
    "M_ALL": NCAAB_ALL_S,
    "M_CREATIVE": NCAAB_ALL_S + NCAAB_CREATIVE_S,
}
NCAAB_MODELS_T = {
    "M_REVENGE": ["revenge_any", "revenge_avg", "rev_home_conf", "rev_away_conf"],
    "M_CONTEXT": NCAAB_CTX,
    "M_SLUMP": NCAAB_SLUMP_T,
    "M_MECH": NCAAB_MECH_T,
    "M_ALL": NCAAB_ALL_T,
    "M_CREATIVE": NCAAB_ALL_T + NCAAB_CREATIVE_T,
}


def add_ncaab_psych(g):
    g = g.copy()
    num = lambda c: pd.to_numeric(g.get(c), errors="coerce")
    g["early_f"] = num("early").fillna(0).astype(float)
    g["is_conf_f"] = num("is_conf").fillna(0).astype(float)
    g["neutral_f"] = num("neutral").fillna(0).astype(float)
    dt = pd.to_datetime(g.get("et_date"), errors="coerce")
    hgp = num("home_gp_prior").fillna(0)
    agp = num("away_gp_prior").fillna(0)
    g["late_f"] = ((dt.dt.month >= 3) | (hgp >= 25) | (agp >= 25)).astype(float)
    hw = num("home_winpct_prior").fillna(0.5)
    aw = num("away_winpct_prior").fillna(0.5)
    g["tank_f"] = ((g["late_f"] == 1) & ((hw <= 0.40) | (aw <= 0.40))).astype(float)
    g["locked_f"] = ((g["late_f"] == 1) & ((hw >= 0.70) | (aw >= 0.70))).astype(float)
    g["bubble_f"] = ((g["late_f"] == 1) & (g["tank_f"] == 0) & (g["locked_f"] == 0)).astype(float)
    hr = num("home_rest_days"); ar = num("away_rest_days")
    g["rest_diff"] = hr - ar
    g["home_b2b"] = num("home_b2b").fillna(0.0)
    g["away_b2b"] = num("away_b2b").fillna(0.0)
    g["prev_ot_h"] = num("home_prev_ot").fillna(0.0)
    g["prev_ot_a"] = num("away_prev_ot").fillna(0.0)
    g["ot_b2b_h"] = num("home_ot_b2b").fillna(0.0)
    g["ot_b2b_a"] = num("away_ot_b2b").fillna(0.0)
    g["tpa_rate_diff"] = num("home_prior_tpa_rate") - num("away_prior_tpa_rate")
    g["tpa_rate_avg"] = 0.5 * (num("home_prior_tpa_rate") + num("away_prior_tpa_rate"))
    g["fta_rate_diff"] = num("home_prior_fta_rate") - num("away_prior_fta_rate")
    g["fta_rate_avg"] = 0.5 * (num("home_prior_fta_rate") + num("away_prior_fta_rate"))
    g["foul_rate_diff"] = num("home_prior_foul_rate") - num("away_prior_foul_rate")
    g["foul_rate_avg"] = 0.5 * (num("home_prior_foul_rate") + num("away_prior_foul_rate"))
    g["poss_diff"] = num("home_prior_poss_pg") - num("away_prior_poss_pg")
    g["poss_avg"] = 0.5 * (num("home_prior_poss_pg") + num("away_prior_poss_pg"))
    g["winpct_diff"] = hw - aw
    g["winpct_absdiff"] = (hw - aw).abs()
    rev_h = (num("home_h2h_prior_losses").fillna(0) > 0).astype(float)
    rev_a = (num("away_h2h_prior_losses").fillna(0) > 0).astype(float)
    g["revenge_diff"] = rev_h - rev_a
    g["revenge_any"] = ((rev_h + rev_a) > 0).astype(float)
    g["revenge_avg"] = 0.5 * (rev_h + rev_a)
    g["rev_home_conf"] = rev_h * g["is_conf_f"]
    g["rev_away_conf"] = rev_a * g["is_conf_f"]
    hs = num("home_slump_fp_z_t").fillna(0.0); as_ = num("away_slump_fp_z_t").fillna(0.0)
    hb = num("home_prev_bad_t").fillna(0.0); ab = num("away_prev_bad_t").fillna(0.0)
    g["home_slump_fp_z"] = hs; g["away_slump_fp_z"] = as_
    g["slump_fp_diff"] = hs - as_
    g["slump_fp_avg"] = 0.5 * (hs + as_)
    g["prev_bad_diff"] = hb - ab
    g["prev_bad_any"] = ((hb + ab) > 0).astype(float)
    sb_h = hs * hb; sb_a = as_ * ab
    g["slump_bad_diff"] = sb_h - sb_a
    g["slump_bad_avg"] = 0.5 * (sb_h + sb_a)
    g["slump_bad_any"] = ((sb_h.abs() + sb_a.abs()) > 0).astype(float)
    g["cr_rev_b2b_s"] = g["revenge_diff"] * (g["home_b2b"] - g["away_b2b"])
    g["cr_rev_b2b_t"] = g["revenge_any"] * ((g["home_b2b"] + g["away_b2b"]) > 0).astype(float)
    g["cr_slump_conf_s"] = g["slump_bad_diff"] * g["is_conf_f"]
    g["cr_slump_conf_t"] = g["slump_bad_avg"] * g["is_conf_f"]
    g["cr_ot_rev_s"] = g["prev_ot_h"] * rev_h - g["prev_ot_a"] * rev_a
    g["cr_ot_rev_t"] = g["prev_ot_h"] * rev_h + g["prev_ot_a"] * rev_a
    return g


def ncaab_game_frame(tb, feat):
    keep = ["game_id", "team_id", "team_abbreviation", "prior_gp", "prior_tpa_rate",
            "prior_fta_rate", "prior_foul_rate", "prior_poss_pg", "prior_winpct",
            "h2h_prior_losses", "rest_days", "b2b", "prev_ot", "ot_b2b",
            "slump_fp_z_t", "prev_bad_t", "prev_hot_t", "slump_fp_x_bad_t"]
    gh = tb[tb["is_home"]][keep].copy()
    ga = tb[(~tb["is_home"])][keep].copy()
    for df in (gh, ga):
        pref = "home_" if df is gh else "away_"
        df.rename(columns={c: pref + ("gp_prior" if c == "prior_gp" else
                                     ("winpct_prior" if c == "prior_winpct" else c))
                           for c in df.columns if c not in ("game_id", "team_id", "team_abbreviation")},
                  inplace=True)
    gh = gh.rename(columns={"team_abbreviation": "home_abbr"})
    ga = ga.rename(columns={"team_abbreviation": "away_abbr"})
    g = gh.merge(ga, on="game_id", how="inner")
    mcols = [c for c in ["game_id", "season", "et_date", "neutral", "is_conf", "early", "final",
                         "margin", "total_points", "home_score", "away_score"] if c in feat.columns]
    meta = feat[mcols].copy()
    meta["game_id"] = pd.to_numeric(meta["game_id"], errors="coerce")
    meta = meta.dropna(subset=["game_id"]).drop_duplicates("game_id")
    meta["game_id"] = meta["game_id"].astype(int)
    g = g.merge(meta, on="game_id", how="left")
    g = add_ncaab_psych(g)
    return g


def build_ncaab_hist(tb):
    log("NCAAB: build historical team-market panels with psychology features")
    feat = pd.read_parquet(NCAAB_FEAT, columns=[
        "game_id", "season", "start_utc", "home_id", "away_id", "home_abbr", "away_abbr",
        "home_score", "away_score", "margin", "total_points", "neutral", "is_conf", "is_nonconf",
        "early", "final", "game_day", "periods"])
    feat["et_date"] = _et_date_from_utc(feat["start_utc"])
    feat["et_date"] = feat["et_date"].fillna(feat["game_day"].astype(str).str[:10])
    feat["game_id"] = pd.to_numeric(feat["game_id"], errors="coerce")
    feat = feat[feat["game_id"].notna()].copy()
    feat["game_id"] = feat["game_id"].astype(int)
    feat["final"] = feat["final"].fillna(True).astype(bool)
    g = ncaab_game_frame(tb, feat)
    cg = load_ncaab_closing()
    g = g.merge(cg, on=["game_id", "season"], how="inner")
    g = g[g["season"].isin([2024, 2025, 2026])].copy()
    g = g[g["final"] & g["margin"].notna() & g["total_points"].notna()].copy()
    g = g[g["p_over"].between(0.01, 0.99) & g["p_home"].between(0.01, 0.99)].copy()
    g = g[g["total"].notna() & g["home_spread"].notna()].copy()
    g = g[((g["total"] * 2) % 2 != 0) & ((g["home_spread"] * 2) % 2 != 0) & (g["home_spread"] != 0)].copy()
    g["date"] = g["et_date"].astype(str)
    g["gid"] = g["game_id"].astype(str)
    out = {}
    sp = g.copy()
    sp["market"] = "spread"
    sp["y"] = (sp["margin"] + sp["home_spread"] > 0).astype(float)
    sp["p_market"] = sp["p_home"].astype(float)
    out["spread"] = sp
    tt = g.copy()
    tt["market"] = "total"
    tt["y"] = (tt["total_points"] > tt["total"]).astype(float)
    tt["p_market"] = tt["p_over"].astype(float)
    out["total"] = tt
    for k, v in out.items():
        for c in [c for mod in (NCAAB_MODELS_S if k == "spread" else NCAAB_MODELS_T).values() for c in mod]:
            v[c] = pd.to_numeric(v.get(c), errors="coerce").replace([np.inf, -np.inf], np.nan).fillna(0.0)
    log(f"NCAAB hist spread rows={len(out['spread'])} total rows={len(out['total'])} "
        f"seasons={out['spread']['season'].value_counts().sort_index().to_dict()} "
        f"rev_any={float(out['spread']['revenge_any'].mean()):.3f} "
        f"slump_bad_nonzero={float((out['spread']['slump_bad_diff'] != 0).mean()):.3f}")
    return out


# ---------------------------------------------------------------------------
# F3 Dec-2026 real Kalshi asks (zero-refit)
# ---------------------------------------------------------------------------
def load_results_map():
    res = {}
    with open(RESULTS_JL) as fh:
        for line in fh:
            try:
                d = json.loads(line)
            except Exception:
                continue
            t = str(d.get("ticker", ""))
            r = d.get("result")
            if r in ("yes", "no"):
                res[t] = r
    return res


def global_f3_audit():
    con = duckdb.connect()
    fs = sorted(glob.glob(QUOTE_GLOB))
    pf = f"read_parquet({fs}, union_by_name=True)"
    r = con.execute(f"""
      SELECT count(*) rows, count(distinct ticker) legs,
             count(distinct (game_start_utc::TIMESTAMPTZ AT TIME ZONE 'America/New_York')::DATE) et_dates,
             min((game_start_utc::TIMESTAMPTZ AT TIME ZONE 'America/New_York')::DATE) d0,
             max((game_start_utc::TIMESTAMPTZ AT TIME ZONE 'America/New_York')::DATE) d1
      FROM {pf} WHERE pregame
    """).fetchone()
    res_rows = 0; res_dec = 0; res_dates = set()
    with open(RESULTS_JL) as fh:
        for line in fh:
            try:
                x = json.loads(line)
            except Exception:
                continue
            res_rows += 1
            s = str(x.get("settled", ""))
            if s.startswith("2026-12"):
                if x.get("result") in ("yes", "no"):
                    res_dec += 1
                res_dates.add(s[:10])
    nfl_prop = con.execute(f"""
      SELECT count(distinct ticker) FROM {pf}
      WHERE pregame AND sport='NFL' AND player IS NOT NULL AND player<>'' AND game_date_pt>='2026-12-01'
    """).fetchone()[0]
    ncaab_prop = con.execute(f"""
      SELECT count(distinct ticker) FROM {pf}
      WHERE pregame AND sport='NCAAB' AND player IS NOT NULL AND player<>'' AND game_date_pt>='2026-12-01'
    """).fetchone()[0]
    return {
        "quote_files": len(fs), "rows_pregame": int(r[0]), "unique_legs": int(r[1]),
        "et_dates": int(r[2]), "min_et": str(r[3]), "max_et": str(r[4]),
        "results_rows": res_rows, "dec2026_settled_results": int(res_dec),
        "dec2026_settled_dates": len(res_dates),
        "f3_nfl_player_prop_legs": int(nfl_prop),
        "f3_ncaab_player_prop_legs": int(ncaab_prop),
        "full_f3_coverage_gate": bool(int(r[2]) >= 15 and int(r[1]) >= 15000 and int(res_dec) >= 23000),
    }


def f3_quotes(con, series_list):
    sl = ",".join([f"'{s}'" for s in series_list])
    fs = sorted(glob.glob(QUOTE_GLOB))
    pf = f"read_parquet({fs}, union_by_name=True)"
    q = f"""
    WITH q AS (
      SELECT ticker, side, series, sport, event_ticker, line, team, player, game_id,
             game_start_utc, game_date_pt, snapshot_ts_utc, yes_bid, yes_ask, no_bid, no_ask, mid,
             row_number() OVER (PARTITION BY ticker, side ORDER BY snapshot_ts_utc DESC) rn
      FROM {pf}
      WHERE pregame AND series IN ({sl}) AND game_date_pt >= '2026-12-01'
    )
    SELECT * EXCLUDE (rn) FROM q WHERE rn=1
    """
    df = con.execute(q).fetchdf()
    if len(df) == 0:
        return df
    for c in ["yes_bid", "yes_ask", "no_bid", "no_ask", "mid", "line"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["side_l"] = df["side"].astype(str).str.lower()
    df["side"] = df["side_l"].str.upper()
    df["ask"] = np.where(df["side_l"] == "yes", df["yes_ask"], df["no_ask"])
    df["bid"] = np.where(df["side_l"] == "yes", df["yes_bid"], df["no_bid"])
    df["side_mid"] = df["mid"]
    df["spread"] = (df["ask"] - df["bid"]).abs()
    df["et_date"] = _et_date_from_utc(df["game_start_utc"])
    df = df[(df["ask"] > 0) & (df["ask"] < 1) & (df["bid"] > 0) & (df["bid"] < 1) &
            (df["spread"] <= 0.05) & df["side_mid"].between(0.001, 0.999) &
            df["et_date"].notna() & (~df["et_date"].isin(NOV_EXCL))].copy()
    res = load_results_map()
    df["result"] = df["ticker"].map(res)
    df = df[df["result"].isin(["yes", "no"])].copy()
    df["hit"] = (df["result"] == "yes").astype(float)
    df["gid"] = df["game_id"].astype(str)
    df["date"] = df["et_date"].astype(str)
    return df


def _nba_f3_derive(df):
    df = df.copy()
    num = lambda c: pd.to_numeric(df.get(c), errors="coerce")
    df["national"] = num("national").fillna(0.0)
    df["starter"] = num("starter").fillna(1.0)
    df["star"] = num("star").fillna(0.0)
    df["revenge"] = num("revenge").fillna(0.0)
    df["revenge_first"] = num("revenge_first").fillna(0.0)
    df["revenge_star"] = df["revenge"] * df["star"]
    dt = pd.to_datetime(df["date"], errors="coerce")
    df["td_showcase"] = ((dt.dt.month == 2) & (dt.dt.day <= 10)).astype(float)
    tgi = num("tgi")
    df["milestone65"] = tgi.between(62, 67).astype(float)
    df["post65"] = (tgi >= 65).astype(float)
    df["late_season"] = num("late_season").fillna(0.0)
    df["elim_proxy"] = num("elim_proxy").fillna(0.0)
    age = pd.to_numeric(df.get("age"), errors="coerce")
    df["elim_vet"] = df["elim_proxy"] * (age >= 30).astype(float)
    df["elim_star"] = df["elim_proxy"] * df["star"]
    df["prior_bad"] = num("prev_bad_stat").fillna(0.0)
    df["prior_hot"] = num("prev_hot_stat").fillna(0.0)
    df["natl_x_bad"] = df["national"] * df["prior_bad"]
    df["natl_x_hot"] = df["national"] * df["prior_hot"]
    df["slump_fp_z"] = num("slump_fp_z").fillna(0.0)
    df["slump_fp_vol"] = num("slump_fp_vol").fillna(0.0)
    df["slump_fp_x_bad"] = df["slump_fp_z"] * df["prior_bad"]
    df["slump_vol_x_bad"] = df["slump_fp_vol"] * df["prior_bad"]
    df["cr_revenge_tv"] = df["revenge"] * df["national"]
    df["cr_slump_natl"] = df["slump_fp_z"] * df["prior_bad"] * df["national"]
    df["cr_elim_vet"] = df["elim_proxy"] * (age >= 30).astype(float) * df["starter"]
    df["backup_to_starter"] = num("backup_to_starter").fillna(0.0)
    df["first_start_motor"] = num("first_start_motor").fillna(0.0)
    df["benched_prior"] = num("benched_prior").fillna(0.0)
    df["prev_ot"] = num("prev_ot").fillna(0.0)
    df["day_after_ot"] = num("day_after_ot").fillna(0.0)
    df["div_game"] = num("div_game").fillna(0.0)
    df["ot_div"] = df["prev_ot"] * df["div_game"]
    df["party_city"] = num("party_city").fillna(0.0)
    df["party_layover"] = num("party_layover").fillna(0.0)
    for c in NBA_MODELS["M_CREATIVE"]:
        df[c] = pd.to_numeric(df.get(c), errors="coerce").replace([np.inf, -np.inf], np.nan).fillna(0.0)
    return df


def build_nba_f3_panel(con, common, slumps, tg, age_map):
    log("F3 NBA: real Kalshi ask panel (YES side) + 2026-27 psychology features")
    ser_map = {"KXNBAPTS": ("player_points", "pts"), "KXNBAAST": ("player_assists", "ast"),
               "KXNBAREB": ("player_rebounds", "reb"), "KXNBA3PT": ("player_threes", "tpm")}
    q = f3_quotes(con, list(ser_map.keys()))
    if len(q) == 0:
        return pd.DataFrame()
    q = q[q["side"] == "YES"].copy()
    q["market"] = q["series"].map({k: v[0] for k, v in ser_map.items()})
    q["stat"] = q["series"].map({k: v[1] for k, v in ser_map.items()})
    q["team"] = q["team"].map(norm_team)
    q["nn"] = q["player"].map(norm_name)
    nm_pid = common.dropna(subset=["player"]).assign(nn=lambda x: x["player"].map(norm_name))
    nm_pid = nm_pid[nm_pid["nn"] != ""].groupby("nn")["pid"].agg(lambda s: s.value_counts().index[0]).to_dict()
    q["pid"] = q["nn"].map(nm_pid)
    pid_match = float(q["pid"].notna().mean())
    ccols = [c for c in common.columns if c not in ("gid", "pid", "date", "team", "opp", "season", "player")]
    c2 = common[["date", "pid"] + ccols].drop_duplicates(["date", "pid"])
    s2 = slumps[["date", "pid", "stat", "z_stat", "prev_bad_stat", "prev_hot_stat",
                 "stat_prior_mean", "stat_prior_sd", "slump_fp_z", "slump_fp_vol"]].copy()
    tg26 = tg[tg["season"] == "2026-27"].copy()
    tcols = ["date", "team", "rest_days", "b2b", "three_in_four", "games_last7", "tgi",
             "prior_gp", "prior_winpct", "late_season", "elim_proxy", "tank_proxy", "ot_game",
             "prev_ot", "day_after_ot", "road_trip_len", "national", "home", "h2h_prior_losses",
             "revenge_team", "div_game", "party_city", "party_layover"]
    t2 = tg26[[c for c in tcols if c in tg26.columns]].drop_duplicates(["date", "team"])
    m = q.merge(c2, on=["date", "pid"], how="left")
    m = m.merge(s2, on=["date", "pid", "stat"], how="left")
    m = m.merge(t2, on=["date", "team"], how="left")
    m["dob"] = m["pid"].map(age_map)
    m["age"] = (pd.to_datetime(m["date"]) - pd.to_datetime(m["dob"])).dt.days / 365.25
    cover = m["star"].notna() & m["slump_fp_z"].notna() & m["rest_days"].notna()
    n_before = len(m)
    m = m[cover].copy()
    m = _nba_f3_derive(m)
    m["p_home_model"] = np.nan
    m["gid_cluster"] = "NBA::" + m["gid"].astype(str)
    log(f"F3 NBA rows={len(m)}/{n_before} dates={m['date'].nunique()} pid_match={pid_match:.3f} "
        f"markets={m['market'].value_counts().to_dict()}")
    return m


def build_nhl_f3_panel(con, extras):
    log("F3 NHL: real Kalshi ask panel (KXNHLPTS YES) + pid map from rosters/contracts")
    q = f3_quotes(con, ["KXNHLPTS"])
    if len(q) == 0:
        return pd.DataFrame()
    q = q[q["side"] == "YES"].copy()
    pid_name, pid_team = {}, {}
    for f in glob.glob(os.path.join(NHL_ROSTERS, "*.json")):
        try:
            rr = json.load(open(f))
        except Exception:
            continue
        tm = norm_team(os.path.basename(f).split("_")[0])
        for grp in ("forwards", "defensemen", "goalies"):
            for pl in rr.get(grp) or []:
                pid = str(pl.get("id", "") or "")
                fn = ((pl.get("firstName") or {}).get("default") or "")
                ln = ((pl.get("lastName") or {}).get("default") or "")
                if pid and fn and ln:
                    pid_name[pid] = norm_name(fn + " " + ln)
                    pid_team[pid] = tm
    try:
        con2 = duckdb.connect()
        for pid, player in con2.execute(f"SELECT DISTINCT CAST(pid AS VARCHAR), player FROM '{NHL_CONTRACTS}'").fetchall():
            if pid and player:
                pid_name.setdefault(str(pid), norm_name(player))
    except Exception:
        pass
    nm_to_pids = {}
    for pid, nm in pid_name.items():
        nm_to_pids.setdefault(nm, []).append(pid)
    q["nn"] = q["player"].map(norm_name)
    q["team"] = q["team"].map(norm_team)
    def pick_pid(r):
        pids = nm_to_pids.get(r["nn"], [])
        if not pids:
            return np.nan
        if len(pids) == 1:
            return pids[0]
        for p in pids:
            if pid_team.get(p) == r["team"]:
                return p
        return pids[0]
    q["pid"] = q.apply(pick_pid, axis=1)
    pid_match = float(q["pid"].notna().mean())
    q["stat"] = "points"
    q["market"] = "points"
    ecols = [c for c in extras.columns if c not in ("gid", "pid", "season", "date", "team", "opp", "stat")]
    e2 = extras.drop_duplicates(["date", "pid", "stat"])[["date", "pid", "stat"] + ecols]
    m = q.merge(e2, on=["date", "pid", "stat"], how="left")
    n_before = len(m)
    m = m[pd.to_numeric(m.get("toi"), errors="coerce").notna()].copy()
    for c in list(dict.fromkeys([f for v in NHL_MODELS.values() for f in v] + NHL_CREATIVE)):
        if c in m.columns:
            m[c] = pd.to_numeric(m[c], errors="coerce").replace([np.inf, -np.inf], np.nan).fillna(0.0)
    m["gid_cluster"] = "NHL::" + m["gid"].astype(str)
    log(f"F3 NHL rows={len(m)}/{n_before} dates={m['date'].nunique()} pid_match={pid_match:.3f}")
    return m


def build_ncaab_f3_panel(con, tb27):
    log("F3 NCAAB: real Kalshi ask panel (YES side) + 2027 psych features")
    q = f3_quotes(con, ["KXNCAAMBSPREAD", "KXNCAAMBTOTAL"])
    if len(q) == 0:
        return pd.DataFrame()
    q = q[q["side"] == "YES"].copy()
    q["market"] = q["series"].map({"KXNCAAMBSPREAD": "spread", "KXNCAAMBTOTAL": "total"})
    q["game_id_int"] = pd.to_numeric(q["game_id"], errors="coerce")
    q = q[q["game_id_int"].notna()].copy()
    q["game_id_int"] = q["game_id_int"].astype("int64")
    feat = pd.read_parquet(NCAAB_FEAT, columns=["game_id", "season", "start_utc", "neutral", "is_conf",
                                                 "early", "final", "margin", "total_points", "game_day"])
    feat = feat[pd.to_numeric(feat["season"], errors="coerce") >= 2027].copy()
    feat["game_id"] = pd.to_numeric(feat["game_id"], errors="coerce")
    feat = feat[feat["game_id"].notna()].copy()
    feat["game_id"] = feat["game_id"].astype(int)
    feat["et_date"] = _et_date_from_utc(feat["start_utc"]).fillna(feat["game_day"].astype(str).str[:10])
    g = ncaab_game_frame(tb27, feat)
    g["game_id_int"] = g["game_id"].astype(int)
    m = q.merge(g.drop(columns=["game_id"], errors="ignore"), on="game_id_int", how="inner")
    suffix = m["ticker"].astype(str).str.split("-").str[-1].str.upper().str.replace(r"[0-9]+$", "", regex=True)
    def is_side_home(row):
        sa = suffix.loc[row.name] if row.name in suffix.index else ""
        ha = str(row.get("home_abbr", "")).upper()
        aa = str(row.get("away_abbr", "")).upper()
        if sa and ha and (sa == ha or sa.startswith(ha) or ha.startswith(sa)):
            return True
        if sa and aa and (sa == aa or sa.startswith(aa) or aa.startswith(sa)):
            return False
        return True
    m["side_home"] = m.apply(is_side_home, axis=1)
    for c in list(dict.fromkeys([f for v in NCAAB_MODELS_S.values() for f in v] +
                                [f for v in NCAAB_MODELS_T.values() for f in v])):
        if c in m.columns:
            m[c] = pd.to_numeric(m[c], errors="coerce").replace([np.inf, -np.inf], np.nan).fillna(0.0)
    m["gid_cluster"] = "NCAAB::" + m["game_id"].astype(str)
    log(f"F3 NCAAB rows={len(m)} dates={m['date'].nunique()} markets={m['market'].value_counts().to_dict()}")
    return m


def fit_final_models(hist, models, markets):
    out = {}
    for mname, feats in models.items():
        for mkt in markets:
            tr = hist[(hist["market"] == mkt) & hist["y"].notna() & hist["p_market"].notna()]
            f = [x for x in feats if x in hist.columns]
            if len(tr) < 80 or not f:
                continue
            out[(mname, mkt)] = fit_offset(tr[f].to_numpy(float), tr["y"].to_numpy(float),
                                           logit_p(tr["p_market"].to_numpy(float)), l2=25.0)
    return out


def predict_f3_panel(panel, fits, models, markets, ncaab=False):
    preds = {}
    if len(panel) == 0:
        return {m: np.array([]) for m in models}
    for mname, feats in models.items():
        p = np.full(len(panel), np.nan)
        f = [x for x in feats if x in panel.columns]
        for mkt in markets:
            mask = (panel["market"] == mkt).to_numpy()
            if not mask.any() or (mname, mkt) not in fits or not f:
                continue
            mdl = fits[(mname, mkt)]
            X = panel.loc[mask, f].to_numpy(float)
            if ncaab and mkt == "spread":
                side_home = panel.loc[mask, "side_home"].astype(bool).to_numpy()
                mid = panel.loc[mask, "mid"].to_numpy(float)
                p_home_mid = np.where(side_home, mid, 1.0 - mid)
                p_home = predict_offset(mdl, X, logit_p(p_home_mid))
                p[mask] = np.where(side_home, p_home, 1.0 - p_home)
            else:
                mid = panel.loc[mask, "mid"].to_numpy(float)
                p[mask] = predict_offset(mdl, X, logit_p(mid))
        preds[mname] = np.clip(p, 1e-5, 1 - 1e-5)
    return preds


def eval_f3_score(panel, p_model, sport, model, markets, seed0=0):
    score_rows, formal = [], []
    if len(panel) == 0:
        return score_rows, formal
    p = np.asarray(p_model, float)
    y_all = panel["hit"].to_numpy(float)
    mid_all = panel["mid"].to_numpy(float)
    cells = [("ALL" if len(markets) > 1 else markets[0], np.ones(len(panel), bool))]
    if len(markets) > 1:
        cells += [(m, (panel["market"] == m).to_numpy()) for m in markets]
    for ci, (label, mask) in enumerate(cells):
        m = mask & np.isfinite(p)
        if m.sum() < 50:
            continue
        sub = panel.loc[m]
        pp = p[m]; pb = mid_all[m]; y = y_all[m]
        db = (pb - y) ** 2 - (pp - y) ** 2
        dl = logloss_vec(pb, y) - logloss_vec(pp, y)
        ci_d, p_d = cluster_boot(db, sub["date"].astype(str).values, label=f"f3sc_{sport}_{model}_{label}_d")
        ci_g, p_g = cluster_boot(db, sub["gid_cluster"].astype(str).values, label=f"f3sc_{sport}_{model}_{label}_g")
        ci_ld, p_ld = cluster_boot(dl, sub["date"].astype(str).values, label=f"f3sc_{sport}_{model}_{label}_ld")
        rec = {"sport": sport, "model": model, "market": label, "baseline": "Kalshi_mid",
               "n": int(len(sub)), "n_dates": int(sub["date"].nunique()),
               "n_games": int(sub["gid"].nunique()),
               "brier_model": float(np.mean((pp - y) ** 2)),
               "brier_mid": float(np.mean((pb - y) ** 2)),
               "dBrier_improve": float(db.mean()),
               "dBrier_ci_date": ci_d, "dBrier_p_date": p_d,
               "dBrier_ci_gid": ci_g, "dBrier_p_gid": p_g,
               "dLogLoss_improve": float(dl.mean()),
               "dLogLoss_ci_date": ci_ld, "dLogLoss_p_date": p_ld,
               "p_value": p_d if p_d is not None else p_g}
        score_rows.append(rec)
        formal.append({"family": "f3_score", "sport": sport, "model": model, "market": label,
                       "metric": "brier", "n": rec["n"], "n_dates": rec["n_dates"],
                       "delta": rec["dBrier_improve"], "ci_date": ci_d, "ci_gid": ci_g,
                       "p_value": rec["p_value"], "p_gid": p_g})
    return score_rows, formal


def eval_f3_roi(panel, p_model, sport, model, markets, seed0=0):
    roi, formal = {}, []
    if len(panel) == 0:
        return roi, formal
    p = np.asarray(p_model, float)
    ask = panel["ask"].to_numpy(float)
    hit = panel["hit"].to_numpy(float)
    def add_cell(label, mask):
        m = mask & np.isfinite(p)
        if m.sum() < 20:
            return
        a = ask[m]; cost = a + fee_ceil(a)
        rr = (hit[m] - cost) / cost
        sub = panel.loc[m]
        ci_d, p_d = cluster_boot(rr, sub["date"].astype(str).values, label=f"f3roi_{sport}_{model}_{label}_d")
        ci_g, p_g = cluster_boot(rr, sub["gid_cluster"].astype(str).values, label=f"f3roi_{sport}_{model}_{label}_g")
        roi[label] = {"n": int(len(sub)), "dates": int(sub["date"].nunique()),
                     "hit_rate": float(hit[m].mean()), "avg_ask": float(a.mean()),
                     "roi_net_fee": float(rr.mean()),
                     "roi_ci_date": ci_d, "roi_p_date": p_d,
                     "roi_ci_gid": ci_g, "roi_p_gid": p_g}
        formal.append({"family": "f3_roi", "sport": sport, "model": model, "market": label,
                       "metric": "roi", "n": int(len(sub)), "n_dates": int(sub["date"].nunique()),
                       "delta": float(rr.mean()), "ci_date": ci_d, "ci_gid": ci_g,
                       "p_value": p_d, "p_gid": p_g})
    add_cell("ALL" if len(markets) > 1 else markets[0], np.ones(len(panel), bool))
    add_cell("edge_pos", (p - ask) >= EDGE_MIN)
    add_cell("edge_2pct", (p - ask) >= 0.02)
    for mkt in markets:
        base = (panel["market"] == mkt).to_numpy()
        add_cell(f"edge_pos::{mkt}", base & ((p - ask) >= EDGE_MIN))
    return roi, formal


# ---------------------------------------------------------------------------
# Maker fill-conditional adverse-selection simulation (diagnostic only)
# ---------------------------------------------------------------------------
def run_maker_sim():
    log("maker fill-conditional simulation on shadow_sim.parquet (diagnostic)")
    result = {"available": False, "note": "shadow_sim.parquet missing", "cells": [], "tests": []}
    if not os.path.exists(SHADOW):
        return result
    sys.path.insert(0, HERE)
    import maker_fill_simulator as mfs
    sh = mfs.standardize_shadow_cache(SHADOW)
    if "sport" in sh.columns:
        sh = sh[sh["sport"].astype(str).isin(["NBA", "NCAAB", "NHL"])].copy()
    ac = sh[sh["ask_crosses_bid_pretip"] == 1] if "ask_crosses_bid_pretip" in sh.columns else sh.iloc[0:0]
    cells, tests = [], []
    for si, (series, side) in enumerate([("KXNBAPTS", "yes"), ("KXNBAPTS", "no"),
                                         ("KXNBAREB", "yes"), ("KXNBAREB", "no"),
                                         ("KXNCAAMBTOTAL", "yes"), ("KXNCAAMBTOTAL", "no"),
                                         ("KXNCAAMBSPREAD", "yes"), ("KXNCAAMBSPREAD", "no"),
                                         ("KXNHLPTS", "yes"), ("ALL", "yes"), ("ALL", "no")]):
        if series == "ALL":
            sub = sh[sh["side"].astype(str).str.lower() == side].copy()
        else:
            sub = sh[(sh["series"] == series) & (sh["side"].astype(str).str.lower() == side)].copy()
        if len(sub) < 10:
            continue
        for variant, limcol, filcol in [("bid", "L_bid", "fill_bid"), ("bid+1c", "L_1c", "fill_1c")]:
            try:
                st = mfs.cell_stats(sub, limcol, filcol, B=min(B_BOOT, 500), seed=SEED + 7000 + 100 * si)
            except Exception:
                continue
            if st is None:
                continue
            pt = st["point"]
            cg = st.get("ci_gid", {}); cd = st.get("ci_date", {})
            rec = {"cell": f"{series}_{side}_{variant}", "series": series, "side": side,
                   "variant": variant, "n": pt.get("n"), "n_fill": pt.get("n_fill"),
                   "fill_rate": pt.get("fill_rate"), "adverse_vs_all": pt.get("adverse_vs_all"),
                   "roi_fill_ceil": pt.get("roi_fill_ceil"), "n_games": pt.get("n_games"),
                   "n_dates": pt.get("n_dates"), "ci_roi_gid": cg.get("roi_fill_ceil"),
                   "ci_roi_date": cd.get("roi_fill_ceil"),
                   "pass_dates_15": bool((pt.get("n_dates") or 0) >= 15)}
            cells.append(rec)
            tests.append({"family": "maker_roi", "cell": rec["cell"], "metric": "roi",
                          "n": rec.get("n"), "n_dates": rec.get("n_dates"),
                          "delta": rec.get("roi_fill_ceil"), "ci_gid": rec.get("ci_roi_gid"),
                          "ci_date": rec.get("ci_roi_date"), "p_value": None, "p_gid": None})
    result.update({
        "available": True, "n_rows": int(len(sh)), "n_games": int(sh["gid"].nunique()),
        "n_dates": int(sh["slate_date"].nunique()),
        "dates": sorted(sh["slate_date"].astype(str).unique().tolist()),
        "ask_crosses_bid_rows": int(len(ac)),
        "ask_crosses_bid_hit_rate": float(ac["hit"].mean()) if len(ac) else None,
        "ask_crosses_bid_mean_ask": float(ac["ask"].mean()) if len(ac) else None,
        "E_y_given_ask_crosses_bid_pretip": float(ac["hit"].mean()) if len(ac) else None,
        "cells": cells, "tests": tests,
        "note": f"shadow_sim covers {sh['slate_date'].nunique()} dates (<15 required); maker gate cannot qualify",
    })
    return result


def run_frozen_verification(panel, p_model, variant_id):
    log("frozen_evaluator + blind_recompute on primary F3 predictions")
    preds_path = os.path.join(WORK, "f3_preds_tmp.csv")
    eval_path = os.path.join(WORK, "f3_eval_tmp.json")
    claimed_path = os.path.join(WORK, "f3_claimed_tmp.json")
    out = pd.DataFrame({
        "ticker": panel["ticker"].astype(str).to_numpy(),
        "gid": panel["gid_cluster"].astype(str).to_numpy(),
        "date": panel["date"].astype(str).to_numpy(),
        "outcome": panel["hit"].astype(float).to_numpy(),
        "p_market": np.clip(panel["mid"].to_numpy(float), 1e-5, 1 - 1e-5),
        "p_model": np.clip(np.asarray(p_model, float), 1e-5, 1 - 1e-5),
    })
    out.to_csv(preds_path, index=False)
    frozen = {"ran": False}; blind = {"ran": False}
    try:
        cmd = [sys.executable, FROZEN_EVAL, "eval", "--preds", preds_path,
               "--study-id", STUDY, "--variant-id", variant_id,
               "--family", "fbq735_player_psychology", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard", "--no-log", "--out", eval_path]
        r = subprocess.run(cmd, capture_output=True, text=True)
        frozen["ran"] = (r.returncode == 0)
        frozen["returncode"] = r.returncode
        frozen["stderr_tail"] = r.stderr[-500:]
        if os.path.exists(eval_path):
            with open(eval_path) as fh:
                ej = json.load(fh)
            met = ej.get("metrics", ej) if isinstance(ej, dict) else {}
            frozen["metrics"] = met
            claimed = {"n": met.get("n"), "brier": met.get("brier"),
                       "log_loss": met.get("log_loss"), "roi_post_fee": met.get("roi_post_fee")}
            with open(claimed_path, "w") as fh:
                json.dump(claimed, fh, indent=2)
            cmd2 = [sys.executable, BLIND, "--preds", preds_path, "--claimed", claimed_path,
                    "--tol", "0.01", "--min-n", "40", "--liquidity", "taker",
                    "--fee-series", "standard", "--json"]
            r2 = subprocess.run(cmd2, capture_output=True, text=True)
            blind["ran"] = True
            blind["returncode"] = r2.returncode
            blind["stdout_tail"] = r2.stdout[-3000:]
            blind["stderr_tail"] = r2.stderr[-500:]
            try:
                blind["parsed"] = json.loads(r2.stdout)
            except Exception:
                pass
        else:
            frozen["stdout_tail"] = r.stdout[-1000:]
    finally:
        for p in [preds_path, eval_path, claimed_path]:
            try:
                if os.path.exists(p):
                    os.remove(p)
            except Exception:
                pass
    log(f"frozen ran={frozen['ran']} blind ran={blind['ran']} rc={blind.get('returncode')}")
    return {"frozen": frozen, "blind": blind,
            "tmp_files_deleted": not any(os.path.exists(os.path.join(WORK, f)) for f in
                                         ["f3_preds_tmp.csv", "f3_eval_tmp.json", "f3_claimed_tmp.json"])}


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    res = {"study": STUDY, "generated_at": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
           "script": STEM + ".py",
           "config": {"seed": SEED, "B_boot": B_BOOT, "taker_fee": TAKER, "edge_min": EDGE_MIN,
                      "nov_excl": sorted(NOV_EXCL),
                      "folds": {"NBA/NHL/NFL": {"F1": {"train": ["2023-24"], "test": ["2024-25"]},
                                              "F2": {"train": ["2023-24", "2024-25"], "test": ["2025-26"]}},
                                "NCAAB": {"F1": {"train": [2024], "test": [2025]},
                                          "F2": {"train": [2024, 2025], "test": [2026]}}},
                      "slump_shrinkage_K": 8.0}}
    hist_rows, formal, oos_parts = [], [], []
    sport_keys = ["NBA", "NHL", "NFL", "NCAAB_SPREAD", "NCAAB_TOTAL"]
    pool_labels = {"NBA": "ALL", "NHL": "ALL", "NFL": "ALL",
                   "NCAAB_SPREAD": "spread", "NCAAB_TOTAL": "total"}
    folds_hk = [("F1", ["2023-24"], ["2024-25"]), ("F2", ["2023-24", "2024-25"], ["2025-26"])]
    folds_nc = [("F1", [2024], [2025]), ("F2", [2024, 2025], [2026])]

    # ---------------- historical: NBA ----------------
    nba_common, nba_slumps, nba_tg, nba_age = build_nba_features()
    nba_h = build_nba_hist(nba_common, nba_slumps, nba_tg, nba_age)
    r, f, o = run_hist_sport("NBA", nba_h, folds_hk, NBA_MODELS, univariate=NBA_CREATIVE, seed0=SEED + 100)
    hist_rows += r; formal += f
    for _f, _l in o.items():
        oos_parts.extend(_l)
    log(f"NBA hist tests={len(r)} formal={len(f)}")

    # ---------------- historical: NHL ----------------
    nhl_extras, nhl_slumps, nhl_comb = build_nhl_features()
    nhl_h = build_nhl_hist(nhl_extras, nhl_slumps)
    r, f, o = run_hist_sport("NHL", nhl_h, folds_hk, NHL_MODELS, univariate=NHL_CREATIVE, seed0=SEED + 200)
    hist_rows += r; formal += f
    for _f, _l in o.items():
        oos_parts.extend(_l)
    log(f"NHL hist tests={len(r)} formal={len(f)}")

    # ---------------- historical: NFL ----------------
    nfl_extras, nfl_slumps = build_nfl_features()
    nfl_h = build_nfl_hist(nfl_extras)
    r, f, o = run_hist_sport("NFL", nfl_h, folds_hk, NFL_MODELS, univariate=NFL_CREATIVE, seed0=SEED + 300)
    hist_rows += r; formal += f
    for _f, _l in o.items():
        oos_parts.extend(_l)
    log(f"NFL hist tests={len(r)} formal={len(f)}")

    # ---------------- historical: NCAAB ----------------
    tb_all = ncaab_team_table([2023, 2024, 2025, 2026, 2027])
    nc_hist = build_ncaab_hist(tb_all)
    r, f, o = run_hist_sport("NCAAB_SPREAD", nc_hist["spread"], folds_nc, NCAAB_MODELS_S,
                             univariate=NCAAB_CREATIVE_S, seed0=SEED + 400)
    hist_rows += r; formal += f
    for _f, _l in o.items():
        oos_parts.extend(_l)
    r, f, o = run_hist_sport("NCAAB_TOTAL", nc_hist["total"], folds_nc, NCAAB_MODELS_T,
                             univariate=NCAAB_CREATIVE_T, seed0=SEED + 500)
    hist_rows += r; formal += f
    for _f, _l in o.items():
        oos_parts.extend(_l)
    log(f"NCAAB hist tests total={len(hist_rows)}")

    # ---------------- model selection per sport ----------------
    hist_all = pd.DataFrame(hist_rows)
    model_summary, winners = {}, {}
    for key in sport_keys:
        sub = hist_all[(hist_all["sport"] == key) & (hist_all["market"] == pool_labels[key]) &
                       (~hist_all["model"].astype(str).str.startswith("UNI_"))]
        ms = {}
        for m in sorted(sub["model"].unique()):
            vals = pd.to_numeric(sub.loc[sub["model"] == m, "dBrier_improve"], errors="coerce").dropna()
            if len(vals):
                ms[m] = float(vals.mean())
        model_summary[key] = ms
        winners[key] = max(ms, key=ms.get) if ms else "M_ALL"
    log(f"winners={winners} summaries={ {k: {m: round(v, 5) for m, v in d.items()} for k, d in model_summary.items()} }")

    # ---------------- F3 panels ----------------
    audit = global_f3_audit()
    res_map = load_results_map()
    con = duckdb.connect()
    nba_f3 = build_nba_f3_panel(con, nba_common, nba_slumps, nba_tg, nba_age)
    nhl_f3 = build_nhl_f3_panel(con, nhl_extras)
    tb27 = tb_all[tb_all["season"] == 2027].copy()
    ncaab_f3 = build_ncaab_f3_panel(con, tb27)
    nc_f3_sp = ncaab_f3[ncaab_f3["market"] == "spread"].copy() if len(ncaab_f3) else pd.DataFrame()
    nc_f3_tt = ncaab_f3[ncaab_f3["market"] == "total"].copy() if len(ncaab_f3) else pd.DataFrame()

    # final fits on all historical seasons per market
    nba_markets = sorted(nba_h["market"].dropna().unique().tolist())
    nhl_markets = sorted(nhl_h["market"].dropna().unique().tolist())
    nba_fits = fit_final_models(nba_h, NBA_MODELS, nba_markets)
    nhl_fits = fit_final_models(nhl_h, NHL_MODELS, nhl_markets)
    fits_sp = fit_final_models(nc_hist["spread"], NCAAB_MODELS_S, ["spread"])
    fits_tt = fit_final_models(nc_hist["total"], NCAAB_MODELS_T, ["total"])

    f3_score, f3_roi_by_key, f3_pred_winner = [], {}, {}
    f3_panels = {"NBA": nba_f3, "NHL": nhl_f3, "NCAAB_SPREAD": nc_f3_sp, "NCAAB_TOTAL": nc_f3_tt}
    f3_mkts_all = {"NBA": nba_markets, "NHL": nhl_markets,
                   "NCAAB_SPREAD": ["spread"], "NCAAB_TOTAL": ["total"]}
    # NBA F3
    if len(nba_f3):
        mk_present = sorted(nba_f3["market"].dropna().unique().tolist())
        preds = predict_f3_panel(nba_f3, nba_fits, NBA_MODELS, nba_markets)
        for mname in NBA_MODELS:
            sc, fo = eval_f3_score(nba_f3, preds[mname], "NBA", mname, mk_present)
            f3_score += sc; formal += fo
        f3_pred_winner["NBA"] = preds[winners["NBA"]]
        roi, rf = eval_f3_roi(nba_f3, preds[winners["NBA"]], "NBA", winners["NBA"], mk_present)
        f3_roi_by_key["NBA"] = roi; formal += rf
    # NHL F3
    if len(nhl_f3):
        mk_present = sorted(nhl_f3["market"].dropna().unique().tolist())
        preds = predict_f3_panel(nhl_f3, nhl_fits, NHL_MODELS, nhl_markets)
        for mname in NHL_MODELS:
            sc, fo = eval_f3_score(nhl_f3, preds[mname], "NHL", mname, mk_present)
            f3_score += sc; formal += fo
        f3_pred_winner["NHL"] = preds[winners["NHL"]]
        roi, rf = eval_f3_roi(nhl_f3, preds[winners["NHL"]], "NHL", winners["NHL"], mk_present)
        f3_roi_by_key["NHL"] = roi; formal += rf
    # NCAAB F3 split by market
    for key, panel_m, fits_m, models_m in [("NCAAB_SPREAD", nc_f3_sp, fits_sp, NCAAB_MODELS_S),
                                           ("NCAAB_TOTAL", nc_f3_tt, fits_tt, NCAAB_MODELS_T)]:
        if len(panel_m) == 0:
            continue
        mk = [panel_m["market"].iloc[0]]
        preds = predict_f3_panel(panel_m, fits_m, models_m, mk, ncaab=True)
        for mname in models_m:
            sc, fo = eval_f3_score(panel_m, preds[mname], key, mname, mk)
            f3_score += sc; formal += fo
        f3_pred_winner[key] = preds[winners[key]]
        roi, rf = eval_f3_roi(panel_m, preds[winners[key]], key, winners[key], mk)
        f3_roi_by_key[key] = roi; formal += rf

    # ---------------- maker diagnostic ----------------
    maker = run_maker_sim()

    # ---------------- multiplicity across all tested arms ----------------
    pvals = [t.get("p_value") for t in formal]
    qs = bh_q(pvals); hs = holm_adj(pvals)
    for t, qv, hv in zip(formal, qs, hs):
        t["q_bh"] = float(qv); t["p_holm"] = float(hv)
        ci = t.get("ci_date")
        improving = bool((t.get("delta") or 0) > 0 and ci and ci[0] is not None and ci[0] > 0)
        t["ci_excludes_zero_dir"] = improving
        t["pass_bh"] = bool(qv <= 0.05 and improving)
        t["pass_holm"] = bool(hv <= 0.05 and improving)
    formal_summary = {"n": len(formal),
                      "pass_bh": int(sum(1 for t in formal if t["pass_bh"])),
                      "pass_holm": int(sum(1 for t in formal if t["pass_holm"])),
                      "by_family": {fam: int(sum(1 for t in formal if t["family"] == fam))
                                    for fam in sorted(set(t["family"] for t in formal))}}

    # ---------------- gates ----------------
    cov_ok = audit["full_f3_coverage_gate"]
    hist_pass, hist_detail = {}, {}
    for key in sport_keys:
        w = winners[key]
        rr = [x for x in hist_rows if x["sport"] == key and x["model"] == w and x["market"] == pool_labels[key]]
        det = []; ok_all = len(rr) > 0
        for rec in rr:
            ft = [t for t in formal if t["family"] == "hist_score" and t.get("sport") == key and
                  t.get("model") == w and t.get("fold") == rec["fold"] and t.get("market") == rec["market"]]
            qv = ft[0]["q_bh"] if ft else None
            ci = rec.get("dBrier_ci_date")
            ok = bool(rec["dBrier_improve"] > 0 and ci and ci[0] is not None and ci[0] > 0 and qv is not None and qv <= 0.05)
            det.append({"fold": rec["fold"], "n": rec["n"], "dBrier_improve": rec["dBrier_improve"],
                        "ci_date": ci, "q_bh": qv, "pass": ok})
            if not ok:
                ok_all = False
        hist_pass[key] = bool(ok_all); hist_detail[key] = det
    f3_pass, f3_detail = {}, {}
    for key in ["NBA", "NHL", "NCAAB_SPREAD", "NCAAB_TOTAL"]:
        w = winners[key]
        rr = [x for x in f3_score if x["sport"] == key and x["model"] == w and x["market"] == pool_labels[key]]
        det = []; ok_all = len(rr) > 0
        for rec in rr:
            ft = [t for t in formal if t["family"] == "f3_score" and t.get("sport") == key and
                  t.get("model") == w and t.get("market") == rec["market"]]
            qv = ft[0]["q_bh"] if ft else None
            ci = rec.get("dBrier_ci_date")
            ok = bool(rec["dBrier_improve"] > 0 and rec["dLogLoss_improve"] > 0 and ci and ci[0] is not None and
                      ci[0] > 0 and qv is not None and qv <= 0.05 and rec["n_dates"] >= 15)
            det.append({"market": rec["market"], "n": rec["n"], "n_dates": rec["n_dates"],
                        "dBrier_improve": rec["dBrier_improve"], "ci_date": ci,
                        "dLogLoss_improve": rec["dLogLoss_improve"], "q_bh": qv, "pass": ok})
            if not ok:
                ok_all = False
        f3_pass[key] = bool(ok_all); f3_detail[key] = det
    f3_pass["NFL"] = False
    f3_detail["NFL"] = [{"note": "Dec-2026 quote_time_log has no NFL player-prop legs; fail-closed"}]
    roi_pass, roi_best = {}, {}
    for key in ["NBA", "NHL", "NCAAB_SPREAD", "NCAAB_TOTAL"]:
        okk, best = False, None
        roi = f3_roi_by_key.get(key, {})
        w = winners[key]
        for lab, rc in roi.items():
            ft = [t for t in formal if t["family"] == "f3_roi" and t.get("sport") == key and
                  t.get("model") == w and t.get("market") == lab]
            qv = ft[0]["q_bh"] if ft else None
            ci = rc.get("roi_ci_date")
            if rc.get("n", 0) >= 50 and rc.get("dates", 0) >= 15 and rc.get("roi_net_fee", -1) > 0 and \
                    ci and ci[0] is not None and ci[0] > 0 and qv is not None and qv <= 0.05:
                okk = True
                best = {"cell": lab, **rc, "q_bh": qv}
        roi_pass[key] = bool(okk); roi_best[key] = best
    f3_pass["NFL"] = False; roi_pass["NFL"] = False; roi_best["NFL"] = None
    sport_edge = {k: bool(hist_pass.get(k) and f3_pass.get(k) and roi_pass.get(k) and cov_ok) for k in sport_keys}
    edge = bool(any(sport_edge.values()) and cov_ok)
    verdict = "EDGE" if edge else "NO EDGE"
    gates = {"verdict": verdict, "EDGE": edge, "DEPLOYABLE_FIX": False, "coverage_gate": cov_ok,
             "hist_pass": hist_pass, "hist_detail": hist_detail,
             "f3_pass": f3_pass, "f3_detail": f3_detail,
             "f3_roi_pass": roi_pass, "f3_roi_best": roi_best,
             "sport_edge": sport_edge,
             "maker_gate_pass": bool(maker.get("available") and (maker.get("n_dates") or 0) >= 15)}

    # ---------------- frozen verification on primary F3 predictions ----------------
    primary_key = None
    for k in ["NBA", "NCAAB_TOTAL", "NCAAB_SPREAD", "NHL"]:
        pan = f3_panels.get(k)
        if pan is not None and len(pan) >= 40 and k in f3_pred_winner:
            primary_key = k; break
    frozen = {"frozen": {"ran": False}, "blind": {"ran": False},
              "tmp_files_deleted": True, "primary": primary_key}
    if primary_key is not None:
        fv = run_frozen_verification(f3_panels[primary_key], f3_pred_winner[primary_key],
                                     f"F3_{primary_key}_{winners[primary_key]}_ALL_YES")
        fv["primary"] = primary_key
        frozen = fv

    # ---------------- OOS preds CSV (delete if not EDGE per disk hygiene) ----------------
    pred_frames = [x for x in oos_parts if isinstance(x, pd.DataFrame)]
    if pred_frames:
        preds_df = pd.concat(pred_frames, ignore_index=True)
        preds_df["stage"] = "hist_creative_OOS"
    if primary_key is not None:
        pan = f3_panels[primary_key]
        f3df = pd.DataFrame({"date": pan["date"].values, "gid": pan["gid"].values,
                             "p_model": f3_pred_winner[primary_key],
                             "p_market": pan["mid"].values, "outcome": pan["hit"].values})
        f3df["sport"] = primary_key; f3df["fold"] = "F3"; f3df["model"] = winners[primary_key]
        f3df["stage"] = "f3_primary"
        pred_frames.append(f3df)
    if pred_frames:
        pdf = pd.concat(pred_frames, ignore_index=True)
        cols = ["date", "gid", "p_model", "p_market", "outcome", "sport", "fold", "model", "stage"]
        pdf = pdf[[c for c in cols if c in pdf.columns]]
        try:
            pdf.to_csv(PREDS_CSV, index=False)
        except Exception:
            pass
    preds_deleted = False
    if verdict != "EDGE":
        try:
            if os.path.exists(PREDS_CSV):
                os.remove(PREDS_CSV); preds_deleted = True
        except Exception:
            pass

    # ---------------- coverage summaries ----------------
    def f3_cov(df, sport):
        if df is None or len(df) == 0:
            return {"sport": sport, "rows": 0, "dates": 0}
        return {"sport": sport, "rows": int(len(df)), "dates": int(df["date"].nunique()),
                "min_date": str(df["date"].min()), "max_date": str(df["date"].max()),
                "markets": df["market"].value_counts().to_dict(),
                "gids": int(df["gid"].nunique())}
    f3_covs = {k: f3_cov(v, k) for k, v in f3_panels.items()}
    guardrails = {
        "translated_main_fair_rows_used": 0, "fs_parlay_legs_translated_used": 0,
        "real_vig_consensus_or_book_contract_only": True,
        "book_contract_fair_eq_ask_rows_used": 0,
        "et_slate_date_joins": True, "utc_date_slicing_used": False,
        "nov28_29_excluded": True, "sqlite_opened": False,
        "f3_global_coverage_gate": cov_ok, "maker_diagnostic_only": True,
    }

    # ---------------- assemble output ----------------
    res.update({
        "global_coverage": audit, "guardrails": guardrails,
        "hist_counts": {"NBA": int(len(nba_h)), "NHL": int(len(nhl_h)), "NFL": int(len(nfl_h)),
                        "NCAAB_SPREAD": int(len(nc_hist["spread"])),
                        "NCAAB_TOTAL": int(len(nc_hist["total"]))},
        "hist_rows": hist_rows,
        "model_summary": model_summary, "winners": winners,
        "f3_coverage": f3_covs, "f3_score": f3_score, "f3_roi": f3_roi_by_key,
        "maker": maker, "formal": formal, "formal_summary": formal_summary,
        "gates": gates, "frozen": frozen, "preds_csv_deleted": preds_deleted, "verdict": verdict,
        "artifacts": {"script": STEM + ".py", "report": STEM + ".md", "metrics": STEM + ".json"},
        "strongest_counterargument": {
            "claim": "Psychology/motivation signals are folklore: volume/role effects are already in sharp market priors and are dominated by injury/rotation news.",
            "test": "All psychology arms are benchmarked against B1_market_close (F1/F2) and Kalshi mid/ask (F3) with strict chronological OOS, exact ceil taker fees, and global BH/Holm correction across every tested arm/slice. F3 real-ask ROI also requires positive net-fee ROI CI > 0.",
            "empirical_check": "See gates: hist_pass / f3_pass / f3_roi_pass per sport and F3 real-ask ROI cells."},
    })
    res_clean = clean(res)
    out_json = untracked_path(OUT_JSON)
    out_md = untracked_path(OUT_MD)
    with open(out_json, "w") as fh:
        json.dump(res_clean, fh, indent=2)

    # ---------------- markdown report ----------------
    L = []
    L.append("# FBQ-735 — Blaine EE Track #1: Player Psychology, Situational Motivation & Slump-Response Fingerprints Cross-Sport WF")
    L.append("")
    L.append(f"Generated: {res['generated_at']} | Verdict: **{verdict}** (EDGE={edge}, DEPLOYABLE_FIX=False) | B={B_BOOT} clustered bootstrap")
    L.append("")
    L.append("Research only. Zero live wiring, zero bets/API/secrets; no SQLite opened (derived parquet/pkl/json only; shadow_sim.parquet for maker diagnostic). CoS-064 guardrails: real-vig consensus / real-vig book_contract / real Kalshi asks only (`translated_main_fair` used=0), ET slate_date joins everywhere, full F3 coverage gate, maker simulation uses fill-conditional adverse selection and is diagnostic only (<15 dates).")
    L.append("")
    L.append("## 1. Data, coverage and guardrails")
    L.append(f"- Global F3 audit: quote files={audit['quote_files']}, pregame rows={audit['rows_pregame']}, unique legs={audit['unique_legs']}, ET dates={audit['et_dates']} ({audit['min_et']}..{audit['max_et']}); Dec-2026 settled results={audit['dec2026_settled_results']} across {audit['dec2026_settled_dates']} dates; full F3 coverage gate={cov_ok}; NFL player-prop legs in Dec-2026 quotes={audit['f3_nfl_player_prop_legs']} (fail-closed); NCAAB player-prop legs={audit['f3_ncaab_player_prop_legs']}.")
    L.append(f"- Historical rows: {json.dumps(res['hist_counts'])}. F1: train 2023-24 -> test 2024-25; F2: train 2023-24..2024-25 -> test 2025-26 (NCAAB: 2024 -> 2025, 2024-25 -> 2026). Zero gid overlap across folds; Nov 28-29 excluded; exact ceil taker fee `ceil(7*p*(1-p))/100`; spread<=0.05.")
    for k, cv in f3_covs.items():
        L.append(f"- F3 panel {k}: rows={cv.get('rows')}, ET dates={cv.get('dates')} ({cv.get('min_date')}..{cv.get('max_date')}), games={cv.get('gids')}, markets={cv.get('markets')}.")
    L.append("- Baselines: F1/F2 = B1_market_close (NBA real-vig devigged consensus `nv_over`; NHL/NFL real-vig `book_contract` `fair` with `fair != ask`; NCAAB real-vig multi-book closing consensus). F3 = real Kalshi mid/ask (YES side, ask-bid <= 0.05).")
    L.append("")
    L.append("## 2. Psychology / motivation mechanisms and features")
    L.append("- **NBA:** revenge games (causal prior-team set / first game back vs former team), contract/trade-deadline showcase (Feb 1-10), 65-game milestone & post-65 exhale, national-TV bounce-back after cold/hot game + prior-game benching, backup-to-starter motor (starter rate5 <0.5 / <0.3), eliminated-team veteran business decisions, OT/rivalry hangovers, party-city layover, and hierarchical empirical-Bayes (K=8) per-player slump-response fingerprints (response z and minutes-volume response after a prev game z<-0.75), plus 3 creative interactions (revenge x national TV, slump fingerprint x cold x national TV, eliminated veteran x starter).")
    L.append("- **NHL:** revenge/homecoming, schedule/travel hangover (rest, b2b, 3-in-4, travel_km, tz/east shift, trip index, divisional, backup goalie), power-play/TOI role, EB-shrunk slump-response fingerprints for points & SOG, plus 3 creative interactions (revenge x homecoming, slump x homecoming, backup x revenge).")
    L.append("- **NFL:** revenge games, new-coach 5-game bump (from nfl_games coach log), short-week/long-rest/weather/OT/party-city layovers, snap/target-share role motor & breakout, eliminated-team veteran behavior, EB-shrunk slump-response fingerprints for receptions / rec yds / rush yds, plus 3 creative interactions (revenge x primetime, slump x cold x primetime, new coach x snap jump).")
    L.append("- **NCAAB:** rematch/revenge (prior H2H loss), conference rivalry, rest/b2b/OT-hangover, late-season tank/locked/bubble, EB-shrunk team margin slump-response fingerprints, plus 3 creative interactions (revenge x b2b, slump x conference, OT x revenge).")
    L.append("")
    L.append("## 3. Historical OOS results vs B1_market_close")
    L.append(f"- Winners per sport by mean OOS dBrier improvement: `{json.dumps(winners)}`.")
    L.append("")
    L.append("| Sport | Fold | Model | Market | n | dBrier_improve | CI_date | p_date | q_BH | pass_BH |")
    L.append("|---|---|---|---|---:|---:|---|---:|---:|---|")
    def fmt_ci(ci):
        if not ci or ci[0] is None:
            return "NA"
        return f"[{ci[0]:.5f}, {ci[1]:.5f}]"
    # show winners pooled + creative univariate rows
    show = [x for x in hist_rows if (x["model"] == winners.get(x["sport"]) and x["market"] == pool_labels.get(x["sport"])) or
            str(x["model"]).startswith("UNI_")]
    for x in show:
        ft = [t for t in formal if t["family"] in ("hist_score", "hist_creative") and t.get("sport") == x["sport"] and
              t.get("model") == x["model"] and t.get("fold") == x["fold"] and t.get("market") == x["market"]]
        qv = ft[0]["q_bh"] if ft else None
        L.append(f"| {x['sport']} | {x['fold']} | {x['model']} | {x['market']} | {x['n']} | "
                 f"{x['dBrier_improve']:+.5f} | {fmt_ci(x.get('dBrier_ci_date'))} | "
                 f"{(x['p_value'] if x.get('p_value') is not None else float('nan')):.3f} | "
                 f"{(qv if qv is not None else float('nan')):.3f} | {ft[0]['pass_bh'] if ft else None} |")
    L.append("")
    L.append(f"- Historical gate detail: {json.dumps(clean(hist_detail))}")
    L.append("")
    L.append("## 4. F3 zero-refit Dec-2026 real Kalshi asks")
    L.append("| Sport | Model | Market | n | dates | dBrier_improve vs mid | CI_date | dLogLoss_improve | q_BH |")
    L.append("|---|---|---|---:|---:|---:|---|---:|---:|")
    for x in f3_score:
        if x["model"] == winners.get(x["sport"]) and x["market"] == pool_labels.get(x["sport"]):
            ft = [t for t in formal if t["family"] == "f3_score" and t.get("sport") == x["sport"] and
                  t.get("model") == x["model"] and t.get("market") == x["market"]]
            qv = ft[0]["q_bh"] if ft else None
            L.append(f"| {x['sport']} | {x['model']} | {x['market']} | {x['n']} | {x['n_dates']} | "
                     f"{x['dBrier_improve']:+.5f} | {fmt_ci(x['dBrier_ci_date'])} | {x['dLogLoss_improve']:+.5f} | "
                     f"{(qv if qv is not None else float('nan')):.3f} |")
    L.append("")
    L.append("### F3 real-ask net-fee ROI (winner models)")
    L.append("| Sport | Cell | n | dates | hit | avg_ask | ROI_net_fee | CI_date |")
    L.append("|---|---|---:|---:|---:|---:|---:|---|")
    for key, roi in f3_roi_by_key.items():
        for lab, rc in roi.items():
            L.append(f"| {key} | {lab} | {rc['n']} | {rc['dates']} | {rc['hit_rate']:.4f} | {rc['avg_ask']:.4f} | "
                     f"{rc['roi_net_fee']:+.4f} | {fmt_ci(rc['roi_ci_date'])} |")
    L.append("")
    L.append(f"- F3 gate detail: {json.dumps(clean(f3_detail))}")
    L.append("")
    L.append("## 5. Maker fill-conditional adverse-selection simulation (diagnostic)")
    if maker.get("available"):
        L.append(f"- shadow_sim rows={maker['n_rows']}, games={maker['n_games']}, ET dates={maker['n_dates']} (<15 -> diagnostic only, maker gate cannot qualify).")
        L.append(f"- Ask-crosses-bid pre-tip rows={maker['ask_crosses_bid_rows']}, E[y | ask_crosses_bid_pretip]={maker.get('E_y_given_ask_crosses_bid_pretip')}, mean ask={maker.get('ask_crosses_bid_mean_ask')}.")
        L.append("| Cell | n | fill_rate | adverse_vs_all | ROI_fill_ceil | dates | pass_15 |")
        L.append("|---|---:|---:|---:|---:|---:|---|")
        for c in maker["cells"]:
            L.append(f"| {c['cell']} | {c['n']} | {c['fill_rate']} | {c['adverse_vs_all']} | {c['roi_fill_ceil']} | {c['n_dates']} | {c['pass_dates_15']} |")
    else:
        L.append(f"- {maker.get('note')}")
    L.append("")
    L.append("## 6. Multiplicity, verification and gates")
    L.append(f"- Formal tests across all tested arms/slices: {formal_summary['n']}; BH q<=0.05 & CI>0 pass={formal_summary['pass_bh']}; Holm pass={formal_summary['pass_holm']}; by family={formal_summary['by_family']}.")
    L.append(f"- Gates: {json.dumps(clean(gates))}")
    fr = frozen.get("frozen", {}); bl = frozen.get("blind", {})
    L.append(f"- Frozen evaluator ({frozen.get('primary')}): ran={fr.get('ran')}, n={fr.get('metrics',{}).get('n')}, brier_model={fr.get('metrics',{}).get('brier')}, brier_market={fr.get('metrics',{}).get('brier_market')}, roi_post_fee={fr.get('metrics',{}).get('roi_post_fee')}; blind_recompute ran={bl.get('ran')}, rc={bl.get('returncode')}; tmp preds deleted={frozen.get('tmp_files_deleted')}; main OOS preds CSV deleted per disk hygiene (verdict!=EDGE)={preds_deleted}.")
    L.append("")
    L.append("## 7. Strongest counterargument")
    L.append(f"- **Claim:** {res['strongest_counterargument']['claim']}")
    L.append(f"- **Test:** {res['strongest_counterargument']['test']}")
    L.append(f"- **Result:** {json.dumps(clean({'hist_pass': hist_pass, 'f3_pass': f3_pass, 'f3_roi_pass': roi_pass, 'sport_edge': sport_edge}))}")
    L.append("")
    L.append("## 8. Verdict")
    L.append(f"- **{verdict}** (EDGE={edge}, DEPLOYABLE_FIX=False). " + (
        "At least one sport's psychology arm met the full promotion bar (hist vs B1 + F3 vs Kalshi mid + real-ask ROI)." if edge else
        "No psychology/motivation arm beats B1_market_close in F1/F2 and Kalshi mid in F3 after clustered 95% CIs and global BH/Holm correction, and no real-ask cell has positive post-fee ROI with 95% CI > 0; fail-closed to NO EDGE."))
    L.append("")
    L.append("## 9. Artifacts and compliance")
    L.append(f"- Script: `research/freebuff_runs/{STEM}.py`")
    L.append(f"- Metrics: `research/freebuff_runs/{os.path.basename(out_json)}`")
    L.append(f"- Report: `research/freebuff_runs/{os.path.basename(out_md)}`")
    L.append("- Read-only inputs, zero live wiring, no bets, no trading APIs, no credential reads, no SQLite writes, no git commit or push. Disk hygiene: intermediate/frozen temp preds deleted; non-EDGE main OOS preds CSV deleted.")
    with open(out_md, "w") as fh:
        fh.write("\n".join(L))

    # ---------------- MASTER_FINDINGS append ----------------
    marker = f"<!-- FBQ-735 {STEM} -->"
    appended = False
    try:
        existing = ""
        if os.path.exists(MASTER):
            with open(MASTER, "r", errors="ignore") as fh:
                existing = fh.read()
        if marker not in existing:
            f3_all_bits = []
            for x in f3_score:
                if x["model"] == winners.get(x["sport"]) and x["market"] == pool_labels.get(x["sport"]):
                    f3_all_bits.append(f"{x['sport']} dBrier={x['dBrier_improve']:.5f} CI={fmt_ci(x['dBrier_ci_date'])} n={x['n']} dates={x['n_dates']}")
            summary_lines = [
                marker,
                f"1. **FBQ-735 player psychology/motivation/slump fingerprints (NBA+NHL+NFL+NCAAB):** verdict=**{verdict}** (EDGE={edge}); winners per sport={json.dumps(winners)}; hist OOS dots vs B1_market_close: {json.dumps(clean({k: [{'fold': d['fold'], 'dBrier': round(d['dBrier_improve'], 5), 'ci': d['ci_date'], 'q_bh': d['q_bh'], 'pass': d['pass']} for d in v] for k, v in hist_detail.items()}))}.",
                f"2. **95% CI/coverage:** B={B_BOOT} game/ET-date clustered bootstrap; F3 quote_time_log ET dates={audit['et_dates']} (legs={audit['unique_legs']}), Dec-2026 settled results={audit['dec2026_settled_results']}, coverage gate={cov_ok}; F3 panels={json.dumps({k: {'rows': v.get('rows'), 'dates': v.get('dates')} for k, v in f3_covs.items()})}; translated_main_fair rows used=0; NFL player-prop F3 legs=0 fail-closed.",
                f"3. **Mechanism:** causal revenge, contract/trade-deadline milestone, national-TV/snub bounce-back, backup-to-starter motor, eliminated-veteran behavior, new-coach bump, OT/rivalry hangover, party-city layover, and hierarchical EB K=8 per-player/team slump-response fingerprints (z + volume response) + 3 creative interactions per sport; baseline B1_market_close (F1/F2) and real Kalshi mid/ask (F3). F3 winner results: {'; '.join(f3_all_bits) if f3_all_bits else 'n/a'}.",
                f"4. **Verdict:** {verdict} (EDGE={edge}, DEPLOYABLE_FIX=False); sport_edge={json.dumps(clean(sport_edge))}; BH pass={formal_summary['pass_bh']}/{formal_summary['n']}, Holm pass={formal_summary['pass_holm']}; maker shadow_sim dates={maker.get('n_dates')} (<15 diagnostic) E[y|ask_crosses_bid_pretip]={maker.get('E_y_given_ask_crosses_bid_pretip')}; fail-closed NO EDGE.",
                f"5. **Artifacts:** `research/freebuff_runs/{os.path.basename(out_json)}`, `{os.path.basename(out_md)}`, `{STEM}.py`; frozen_evaluator ran={fr.get('ran')} blind_recompute ran={bl.get('ran')} tmp_deleted={frozen.get('tmp_files_deleted')}; OOS preds CSV deleted (non-EDGE)={preds_deleted}; read-only derived parquet/pkl only, ET slate_date joins, exact ceil taker fees, zero translated_main_fair, no live/API/bets, no git commit or push.",
            ]
            with open(MASTER, "a") as fh:
                fh.write("\n" + "\n".join(summary_lines) + "\n")
            appended = True
    except Exception as e:
        log(f"master append failed: {e}")
    res_clean["master_append"] = {"appended": appended}
    with open(out_json, "w") as fh:
        json.dump(res_clean, fh, indent=2)

    log(f"DONE verdict={verdict} EDGE={edge} winners={winners} formal={formal_summary['n']} bh_pass={formal_summary['pass_bh']}")
    print(json.dumps(clean({"verdict": verdict, "EDGE": edge, "winners": winners,
                            "formal_summary": formal_summary, "gates": gates,
                            "coverage_gate": cov_ok, "f3_coverage": f3_covs,
                            "frozen_ran": fr.get("ran"), "blind_ran": bl.get("ran"),
                            "maker_dates": maker.get("n_dates")}), indent=2))


if __name__ == "__main__":
    main()
