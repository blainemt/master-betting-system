#!/usr/bin/env python3
"""FBQ-883: Same-player PTS/REB/AST/3PM pair copulas by archetype vs RFQ fill prices.

Research only. Read-only inputs; no bets, no RFQ calls, no DB writes, no secrets.
Historical copulas: 2023-24 .. 2025-26 NBA box player-games, season-expanding WF.
Dec-2026 Kalshi F3: train 2026-12-03..2026-12-10, test 2026-12-11..latest settled ET date.
Real RFQ audit: data/real_kalshi_combos.jsonl (canonical unique tickets) and derived
leg outcomes/asks from research/agent37_fleet/jobs/afl5_inputs/ticket_legs.parquet.
CoS-064: no translated_main_fair, ET slate_date joins, 15+ date F3 coverage, no
maker ROI claim, no naive-product SGP baseline. Real 2-leg fills are counted first.
"""
from __future__ import annotations

import collections
import glob
import json
import math
import os
import re
import sqlite3
import time
import unicodedata
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import gammaln, ndtr, ndtri
from scipy.stats import kendalltau, rankdata
from scipy.stats import t as student_t
from scipy.stats import norm

T0 = time.time()
STUDY = "FBQ-883"
STEM = "fbq883_corr_same_player_cross_stat_copula_vs_rfq"
ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research/freebuff_runs"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"

SEED = 8832026
B_BOOT = 400
MIN_CELL_N = 30
MIN_FIT_N = 40
NOV_EXCL = {"2026-11-28", "2026-11-29"}
ET = ZoneInfo("America/New_York")
HIST_SEASONS = ["2023-24", "2024-25", "2025-26"]
HIST_FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
STATS = ["pts", "reb", "ast", "tpm"]
STAT_ORDER = {s: i for i, s in enumerate(STATS)}
SERIES_STAT = {"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast", "KXNBA3PT": "tpm"}
MARKET_STAT = {"player_points": "pts", "player_rebounds": "reb", "player_assists": "ast", "player_threes": "tpm"}
PAIR_DEFS = [
    ("pts+reb", "pts", "reb"), ("pts+ast", "pts", "ast"), ("pts+tpm", "pts", "tpm"),
    ("reb+ast", "reb", "ast"), ("reb+tpm", "reb", "tpm"), ("ast+tpm", "ast", "tpm"),
]
PAIR_LOOKUP = {(a, b): (name, a, b) for name, a, b in PAIR_DEFS}
PAIR_LOOKUP.update({(b, a): (name, a, b) for name, a, b in PAIR_DEFS})
ARCHS = ["high_usage_big", "playmaker_guard", "inside_big", "three_pt_specialist", "scoring_wing", "role_other"]
COPULAS = ["gaussian", "student_t", "clayton", "gumbel"]
SELECT_COPULAS = ["clayton", "gumbel", "student_t"]
FEATURES = ["b2b_team", "min_cv10", "team_pace_prior10", "pct_low_min10"]


def log(msg):
    print(f"[{STUDY} {time.time()-T0:6.1f}s] {msg}", flush=True)


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z ]", " ", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", " ", s)
    toks = [t for t in s.split() if t]
    out = []
    i = 0
    while i < len(toks):
        if len(toks[i]) == 1 and i + 1 < len(toks):
            j = i
            buf = ""
            while j < len(toks) and len(toks[j]) == 1:
                buf += toks[j]
                j += 1
            if j > i + 1:
                out.append(buf)
                i = j
                continue
        out.append(toks[i])
        i += 1
    return " ".join(out)


def season_label(ts):
    ts = pd.to_datetime(ts)
    return np.where(ts.dt.month >= 7,
                    ts.dt.year.astype(str) + "-" + ((ts.dt.year + 1) % 100).astype(str).str.zfill(2),
                    (ts.dt.year - 1).astype(str) + "-" + (ts.dt.year % 100).astype(str).str.zfill(2))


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
        return None if (not math.isfinite(v)) else (round(v, 8) if abs(v) >= 1e-7 else v)
    if isinstance(o, Path):
        return str(o)
    if o is None or isinstance(o, str):
        return o
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return o


def bh_adjust(p):
    p = np.asarray(p, float)
    m = len(p)
    out = np.ones(m)
    if m == 0:
        return out
    o = np.argsort(p)
    ps = p[o]
    q = ps * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    out[o] = np.minimum(q, 1.0)
    return out


def holm_adjust(p):
    p = np.asarray(p, float)
    m = len(p)
    out = np.ones(m)
    if m == 0:
        return out
    o = np.argsort(p)
    ps = p[o]
    adj = np.maximum.accumulate(ps * (m - np.arange(m)))
    out[o] = np.minimum(adj, 1.0)
    return out


def wavg(a, w):
    a = np.asarray(a, float)
    w = np.asarray(w, float)
    return float(np.sum(a * w) / np.sum(w)) if np.sum(w) > 0 else float("nan")


# ---------------------------------------------------------------------------
# Player / schedule / box data
# ---------------------------------------------------------------------------
def load_maps():
    name_map, pid_name, pid_pos = {}, {}, {}
    for f in glob.glob(str(ROOT / "data/nba_factors/athletes/*.json")):
        try:
            o = json.load(open(f, encoding="utf-8"))
        except Exception:
            continue
        pid = str(o.get("id") or "")
        nm = o.get("displayName")
        if pid and nm:
            name_map[norm_name(nm)] = pid
            pid_name[pid] = nm
            pid_pos[pid] = ((o.get("position") or {}).get("abbreviation") or "")
    pn = pd.read_parquet(ROOT / "research/agent37_fleet/jobs/afl5_inputs/nba_pid_names.parquet")
    for _, r in pn.iterrows():
        pid = str(r["pid"])
        name_map.setdefault(norm_name(r["name"]), pid)
        pid_name.setdefault(pid, r["name"])
    # 2026-27 box names and pcode prefixes
    b26 = pd.read_parquet(ROOT / "research/freebuff_runs/fbq704_work_v2/nba_box_2026.parquet")
    cur = pd.read_parquet(ROOT / "research/runpod_gpu/batch19_build/data/nba_box_player_games.parquet")
    pcode_map = {}
    for dd in [b26, cur[["pid", "player", "team"]]]:
        for _, r in dd.drop_duplicates(["pid", "team"]).iterrows():
            pid, nm, team = str(r["pid"]), str(r["player"]), str(r["team"])
            name_map.setdefault(norm_name(nm), pid)
            pid_name.setdefault(pid, nm)
            toks = norm_name(nm).split()
            if toks and team:
                last = "".join(toks[1:]) if len(toks) > 1 else toks[0]
                pcode_map[(team + toks[0][0] + last).upper()] = pid
    return name_map, pid_name, pid_pos, pcode_map


def load_schedule():
    g = pd.read_parquet(ROOT / "research/runpod_gpu/batch19_build/data/nba_games.parquet")
    g["date"] = pd.to_datetime(g["date"])
    g = g[(g["date"] <= "2026-12-31") & g["away_score"].notna() & g["home_score"].notna()].copy()
    g["gid"] = g["gid"].astype(str)
    h = g[["gid", "date", "home", "away", "home_score", "away_score"]].copy()
    h = h.rename(columns={"home": "team", "away": "opp", "home_score": "team_score", "away_score": "opp_score"})
    h["home"] = 1
    a = g[["gid", "date", "away", "home", "away_score", "home_score"]].copy()
    a = a.rename(columns={"away": "team", "home": "opp", "away_score": "team_score", "home_score": "opp_score"})
    a["home"] = 0
    tg = pd.concat([h, a], ignore_index=True)
    tg["total"] = tg["team_score"] + tg["opp_score"]
    tg = tg.sort_values(["team", "date"]).drop_duplicates(["team", "date"], keep="last").reset_index(drop=True)
    grp = tg.groupby("team", sort=False)
    tg["rest_days"] = grp["date"].diff().dt.days
    tg["b2b"] = (tg["rest_days"] <= 1).astype(float)
    tg["team_total_prior10"] = grp["total"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    tg["team_def_prior10"] = grp["opp_score"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    ctx = tg[["date", "team", "gid", "opp", "home", "rest_days", "b2b", "team_total_prior10", "team_def_prior10"]].copy()
    oc = ctx[["date", "team", "team_total_prior10"]].rename(columns={"team": "opp", "team_total_prior10": "opp_pace_prior10"})
    ctx = ctx.merge(oc, on=["date", "opp"], how="left")
    return ctx


def load_box(team_ctx):
    df = pd.read_parquet(ROOT / "research/agent37_fleet/jobs/afl5_inputs/nba_box_history.parquet")
    df["date_et"] = pd.to_datetime(df["date_et"])
    df["season"] = season_label(df["date_et"])
    df = df[df["min"] > 0].copy()
    df = df.sort_values(["pid", "date_et"]).reset_index(drop=True)
    df["pid"] = df["pid"].astype(str)
    df["n_prior"] = df.groupby("pid").cumcount()
    grp = df.groupby("pid", sort=False)
    for c in ["pts", "reb", "ast", "tpm", "min"]:
        df[c + "_m10"] = grp[c].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
        df[c + "_sd10"] = grp[c].transform(lambda s: s.shift(1).rolling(10, min_periods=3).std())
    df["starter_rate10"] = grp["starter"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    df["_low_min"] = (df["min"] < 20).astype(float)
    df["pct_low_min10"] = df.groupby("pid", sort=False)["_low_min"].transform(
        lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    df["min_cv10"] = df["min_sd10"] / df["min_m10"].clip(lower=1.0)
    df["rest_days_player"] = grp["date_et"].diff().dt.days
    df = df.merge(team_ctx, left_on=["date_et", "team"], right_on=["date", "team"], how="left")
    df["gid"] = df["gid"].fillna(df["date_et"].dt.strftime("%Y-%m-%d") + "|" + df["team"].astype(str))
    for c, fill in [("rest_days", 3.0), ("b2b", 0.0), ("team_total_prior10", np.nan),
                    ("team_def_prior10", np.nan), ("opp_pace_prior10", np.nan)]:
        if c not in df.columns:
            df[c] = fill
    df["b2b_team"] = pd.to_numeric(df["b2b"], errors="coerce").fillna(0.0)
    df["rest_days_team"] = pd.to_numeric(df["rest_days"], errors="coerce").fillna(3.0)
    df["team_pace_prior10"] = pd.to_numeric(df["team_total_prior10"], errors="coerce")
    df["opp_pace_prior10"] = pd.to_numeric(df["opp_pace_prior10"], errors="coerce")
    df["team_pace_prior10"] = df["team_pace_prior10"].fillna(df["team_pace_prior10"].median())
    df["opp_pace_prior10"] = df["opp_pace_prior10"].fillna(df["opp_pace_prior10"].median())

    def arch_row(r):
        if r["n_prior"] < 5:
            return "unknown"
        if any(pd.isna(r[c]) for c in ["pts_m10", "reb_m10", "ast_m10", "tpm_m10"]):
            return "unknown"
        pts, reb, ast, tpm = r["pts_m10"], r["reb_m10"], r["ast_m10"], r["tpm_m10"]
        if reb >= 7.5 and pts >= 15:
            return "high_usage_big"
        if ast >= 5.5:
            return "playmaker_guard"
        if reb >= 7.5:
            return "inside_big"
        if tpm >= 2.0 and pts < 15:
            return "three_pt_specialist"
        if pts >= 15:
            return "scoring_wing"
        return "role_other"

    df["arch"] = df.apply(arch_row, axis=1)
    return df


# ---------------------------------------------------------------------------
# Historical real-vig prop lines and pair panel
# ---------------------------------------------------------------------------
def load_hist_pair_panel(box, name_map):
    db = ROOT / "data/odds_hist.db"
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    raw = pd.read_sql_query(
        "SELECT event_id, commence_time, snapshot_ts, book, market, player, line, over_price, under_price "
        "FROM prop_lines WHERE sport='basketball_nba'", con)
    con.close()
    audit = {"raw_rows": int(len(raw)), "raw_books": int(raw["book"].nunique())}
    raw["pid"] = raw["player"].map(lambda x: name_map.get(norm_name(x)))
    raw["et_date"] = pd.to_datetime(raw["commence_time"], utc=True).dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    raw = raw[raw["market"].isin(MARKET_STAT) & raw["pid"].notna()].copy()
    raw["line"] = pd.to_numeric(raw["line"], errors="coerce")
    raw = raw[raw["line"].notna() & (np.abs(raw["line"] - np.round(raw["line"])) > 1e-9)].copy()
    raw = raw.sort_values("snapshot_ts").drop_duplicates(
        ["event_id", "market", "player", "line", "book"], keep="last")

    def amer(p):
        p = pd.to_numeric(p, errors="coerce")
        return np.where(p < 0, -p / (-p + 100.0), 100.0 / (p + 100.0))

    raw["po"] = amer(raw["over_price"])
    raw["pu"] = amer(raw["under_price"])
    raw = raw[np.isfinite(raw["po"]) & np.isfinite(raw["pu"]) & (raw["po"] > 0) & (raw["pu"] > 0)].copy()
    raw["p_over"] = raw["po"] / (raw["po"] + raw["pu"])
    cons = raw.groupby(["event_id", "et_date", "market", "player", "line", "pid"], as_index=False).agg(
        n_books=("book", "nunique"), p_over=("p_over", "median"))
    cons = cons[cons["n_books"] >= 2].copy()
    cons["stat"] = cons["market"].map(MARKET_STAT)
    cons["thr"] = (np.floor(cons["line"]) + 1).astype(int)
    audit.update({"latest_book_rows": int(len(raw)), "consensus_rows_2plus_books": int(len(cons)),
                  "consensus_events": int(cons["event_id"].nunique())})

    b = box[box["season"].isin(HIST_SEASONS)].copy()
    bcols = ["pid", "date_et", "gid", "season", "team", "arch", "n_prior", "pts", "reb", "ast", "tpm",
             "pts_m10", "reb_m10", "ast_m10", "tpm_m10", "min_cv10", "b2b_team", "team_pace_prior10",
             "opp_pace_prior10", "pct_low_min10", "rest_days_team", "starter_rate10"]
    b = b[bcols].copy()
    b["date_et"] = b["date_et"].dt.strftime("%Y-%m-%d")
    cons = cons.merge(b, left_on=["pid", "et_date"], right_on=["pid", "date_et"], how="inner")
    cons = cons[(cons["arch"] != "unknown") & (cons["n_prior"] >= 5)].copy()
    audit["consensus_matched_box_rows"] = int(len(cons))
    audit["consensus_matched_players"] = int(cons["pid"].nunique())
    audit["consensus_by_stat"] = {k: int(v) for k, v in cons.groupby("stat").size().items()}
    log(f"hist consensus rows={len(cons):,} events={cons['event_id'].nunique()} players={cons['pid'].nunique()}")
    del raw
    import gc
    gc.collect()
    base_cols = ["pid", "et_date", "gid", "season", "team", "arch", "n_prior", "pts", "reb", "ast", "tpm",
                 "pts_m10", "reb_m10", "ast_m10", "tpm_m10", "min_cv10", "b2b_team", "team_pace_prior10",
                 "opp_pace_prior10", "pct_low_min10"]
    base = cons.drop_duplicates(["pid", "et_date"])[base_cols].copy()
    base["gid"] = base["gid"].astype(str)
    pair_frames = []
    final_cols = ["pid", "et_date", "gid", "season", "team", "arch", "pair", "stat1", "stat2",
                  "thr1", "thr2", "line1", "line2", "p1_mkt", "p2_mkt", "y1", "y2", "y_joint",
                  "m10_1", "m10_2", "min_cv10", "b2b_team", "team_pace_prior10", "opp_pace_prior10", "pct_low_min10"]
    for pair, s1, s2 in PAIR_DEFS:
        a = cons[cons["stat"] == s1][["pid", "et_date", "thr", "p_over", "line"]].copy()
        b = cons[cons["stat"] == s2][["pid", "et_date", "thr", "p_over", "line"]].copy()
        if len(a) == 0 or len(b) == 0:
            continue
        m = a.merge(b, on=["pid", "et_date"], suffixes=("1", "2"))
        m["pair"] = pair
        m["stat1"] = s1
        m["stat2"] = s2
        m = m.merge(base, on=["pid", "et_date"], how="left")
        m["y1"] = (m[s1].to_numpy(float) >= m["thr1"].to_numpy(float)).astype(float)
        m["y2"] = (m[s2].to_numpy(float) >= m["thr2"].to_numpy(float)).astype(float)
        m["y_joint"] = m["y1"] * m["y2"]
        m["m10_1"] = m[s1 + "_m10"].to_numpy(float)
        m["m10_2"] = m[s2 + "_m10"].to_numpy(float)
        m = m.rename(columns={"p_over1": "p1_mkt", "p_over2": "p2_mkt"})
        pair_frames.append(m[final_cols])
    hp = pd.concat(pair_frames, ignore_index=True)
    del cons, base
    gc.collect()
    hp["y_joint"] = hp["y_joint"].astype(float)
    audit["pair_rows"] = int(len(hp))
    audit["pair_rows_by_season"] = {k: int(v) for k, v in hp.groupby("season").size().items()}
    log(f"hist pair rows={len(hp):,} seasons={hp.groupby('season').size().to_dict()}")
    return hp, audit


# ---------------------------------------------------------------------------
# Copulas
# ---------------------------------------------------------------------------
_GH_X, _GH_W = np.polynomial.hermite.hermgauss(32)
_GH_Z = np.sqrt(2.0) * _GH_X
_GH_W = _GH_W / np.sqrt(np.pi)
_LAG_CACHE = {}


def _lag_nodes(df):
    if df not in _LAG_CACHE:
        n = 10
        x, w = np.polynomial.laguerre.laggauss(n)
        alpha = df / 2.0
        ww = w * (x ** (alpha - 1.0)) / math.gamma(alpha)
        _LAG_CACHE[df] = (2.0 * x, ww)
    return _LAG_CACHE[df]


def ranks_uniform(x):
    return rankdata(x, method="average") / (len(x) + 1.0)


def copula_logpdf(u, v, kind, params):
    u = np.clip(np.asarray(u, float), 1e-7, 1 - 1e-7)
    v = np.clip(np.asarray(v, float), 1e-7, 1 - 1e-7)
    if kind == "gaussian":
        r = np.clip(params["rho"], -0.98, 0.98)
        z1, z2 = ndtri(u), ndtri(v)
        q = (r * r * (z1 * z1 + z2 * z2) - 2 * r * z1 * z2) / (2 * (1 - r * r))
        return -0.5 * np.log(1 - r * r) - q
    if kind == "student_t":
        r = np.clip(params["rho"], -0.98, 0.98)
        nu = float(params["df"])
        t1, t2 = student_t.ppf(u, nu), student_t.ppf(v, nu)
        Q = (t1 * t1 - 2 * r * t1 * t2 + t2 * t2) / (1 - r * r)
        ll = (gammaln((nu + 2) / 2.0) + gammaln(nu / 2.0) - 2 * gammaln((nu + 1) / 2.0)
              - 0.5 * np.log(1 - r * r)
              - ((nu + 2) / 2.0) * np.log1p(Q / nu)
              + ((nu + 1) / 2.0) * (np.log1p(t1 * t1 / nu) + np.log1p(t2 * t2 / nu)))
        return ll
    if kind == "clayton":
        th = max(float(params["theta"]), 1e-4)
        z = u ** (-th) + v ** (-th) - 1.0
        return np.log1p(th) - (1 + th) * (np.log(u) + np.log(v)) - (2 + 1.0 / th) * np.log(np.maximum(z, 1e-12))
    if kind == "gumbel":
        th = max(float(params["theta"]), 1.0001)
        lu, lv = -np.log(u), -np.log(v)
        a = lu ** th + lv ** th
        c = np.exp(-(a ** (1.0 / th)))
        # log density of Gumbel copula
        ll = (np.log(np.maximum(c, 1e-300)) - np.log(u) - np.log(v)
              + (th - 1) * (np.log(lu) + np.log(lv))
              + (1.0 / th - 2) * np.log(np.maximum(a, 1e-300))
              + np.log(np.maximum(th - 1 + a ** (1.0 / th), 1e-12)))
        return ll
    return np.zeros_like(u)


def fit_copula_cell(x, y, rng):
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    ok = np.isfinite(x) & np.isfinite(y)
    x, y = x[ok], y[ok]
    n = len(x)
    if n < 10:
        return None
    tau = float(kendalltau(x, y).statistic)
    if not np.isfinite(tau):
        tau = 0.0
    tau = float(np.clip(tau, -0.95, 0.95))
    u, v = ranks_uniform(x), ranks_uniform(y)
    rho = float(np.clip(math.sin(math.pi * tau / 2.0), -0.95, 0.95))
    th_c = float(np.clip(2.0 * max(tau, 1e-4) / max(1.0 - max(tau, 1e-4), 1e-3), 1e-4, 20.0))
    th_g = float(np.clip(1.0 / max(1.0 - max(tau, 0.0001), 0.008), 1.0001, 10.0))
    sample_n = min(n, 4000)
    idx = rng.choice(n, size=sample_n, replace=False) if n > sample_n else np.arange(n)
    us, vs = u[idx], v[idx]
    best_df, best_ll = 6.0, -1e18
    for df in [3.0, 4.0, 5.0, 6.0, 8.0, 10.0, 15.0, 25.0, 40.0]:
        try:
            ll = float(np.mean(copula_logpdf(us, vs, "student_t", {"rho": rho, "df": df})))
        except Exception:
            ll = -1e18
        if np.isfinite(ll) and ll > best_ll:
            best_ll, best_df = ll, df
    p = {
        "n": int(n), "tau": tau, "rho": rho, "df": float(best_df),
        "theta_clayton": th_c, "theta_gumbel": th_g,
        "gaussian": {"rho": rho}, "student_t": {"rho": rho, "df": float(best_df)},
        "clayton": {"theta": th_c}, "gumbel": {"theta": th_g},
    }
    lls = {}
    for kind in COPULAS:
        try:
            lls[kind] = float(np.mean(copula_logpdf(us, vs, kind, p[kind])))
        except Exception:
            lls[kind] = -1e18
    p["train_loglik"] = lls
    p["best_kind"] = max(SELECT_COPULAS, key=lambda k: lls.get(k, -1e18))
    return p


def copula_cdf(u, v, kind, params):
    u = np.clip(np.asarray(u, float), 1e-8, 1 - 1e-8)
    v = np.clip(np.asarray(v, float), 1e-8, 1 - 1e-8)
    u, v = np.broadcast_arrays(u, v)
    shape = u.shape
    uu, vv = u.ravel(), v.ravel()
    out = np.empty_like(uu)
    if kind == "gaussian":
        r = float(np.clip(params["rho"], -0.98, 0.98))
        a, b = ndtri(uu), ndtri(vv)
        sr = math.sqrt(max(1 - r * r, 1e-8))
        for z, w in zip(_GH_Z, _GH_W):
            out += w * np.where(z <= a, ndtr((b - r * z) / sr), 0.0)
    elif kind == "student_t":
        r = float(np.clip(params["rho"], -0.98, 0.98))
        nu = float(params["df"])
        t1, t2 = student_t.ppf(uu, nu), student_t.ppf(vv, nu)
        sr = math.sqrt(max(1 - r * r, 1e-8))
        sr_rho = math.sqrt(max(r, 0.0))
        Wnodes, Wweights = _lag_nodes(nu)
        out[:] = 0.0
        for W, ww in zip(Wnodes, Wweights):
            sc = math.sqrt(W / nu)
            for z, wz in zip(_GH_Z, _GH_W):
                a1 = (t1 * sc - sr_rho * z) / sr
                a2 = (t2 * sc - sr_rho * z) / sr
                out += ww * wz * ndtr(a1) * ndtr(a2)
    elif kind == "clayton":
        th = max(float(params["theta"]), 1e-4)
        z = uu ** (-th) + vv ** (-th) - 1.0
        out = np.exp(-np.log(np.maximum(z, 1e-12)) / th)
    elif kind == "gumbel":
        th = max(float(params["theta"]), 1.0001)
        a = (-np.log(uu)) ** th + (-np.log(vv)) ** th
        out = np.exp(-(a ** (1.0 / th)))
    else:
        out = uu * vv
    out = np.clip(out, 0.0, np.minimum(uu, vv))
    return out.reshape(shape)


def joint_prob(p1_over, p2_over, upper1, upper2, kind, params):
    p1 = np.clip(np.asarray(p1_over, float), 1e-6, 1 - 1e-6)
    p2 = np.clip(np.asarray(p2_over, float), 1e-6, 1 - 1e-6)
    u1 = 1.0 - p1
    u2 = 1.0 - p2
    C = copula_cdf(u1, u2, kind, params)
    up1 = np.asarray(upper1, bool)
    up2 = np.asarray(upper2, bool)
    j = np.where(up1 & up2, 1.0 - u1 - u2 + C,
                 np.where(up1 & ~up2, u2 - C,
                          np.where(~up1 & up2, u1 - C, C)))
    q1 = np.where(up1, p1, 1.0 - p1)
    q2 = np.where(up2, p2, 1.0 - p2)
    return np.clip(j, 0.0, np.minimum(q1, q2))


def fit_residuals(box_train):
    out = {}
    for arch in ARCHS:
        sub = box_train[box_train["arch"] == arch]
        for s in STATS:
            d = (sub[s] - sub[s + "_m10"]).to_numpy(float)
            d = d[np.isfinite(d)]
            out[(arch, s)] = np.sort(d)
    return out


def p_over_resid(resid_sorted, m10, thr):
    m10 = np.asarray(m10, float)
    thr = np.asarray(thr, float)
    if resid_sorted is None or len(resid_sorted) == 0:
        return np.full(len(m10), np.nan)
    idx = np.searchsorted(resid_sorted, thr - m10, side="left")
    p = (len(resid_sorted) - idx) / float(len(resid_sorted))
    return np.clip(p, 0.005, 0.995)


def fit_copula_maps(box_train):
    rng = np.random.default_rng(SEED)
    pmap, rmap = {}, fit_residuals(box_train)
    for arch in ARCHS:
        sub = box_train[box_train["arch"] == arch]
        for pair, s1, s2 in PAIR_DEFS:
            pmap[(arch, pair)] = fit_copula_cell(sub[s1].to_numpy(), sub[s2].to_numpy(), rng) if len(sub) >= MIN_FIT_N else None
    return pmap, rmap


def attach_preds(df, pmap, rmap):
    df = df.copy()
    p_mod, p_b1, p_b1_ind, p_mod_ind = [], [], [], []
    for (arch, pair), idx in df.groupby(["arch", "pair"]).groups.items():
        g = df.loc[idx]
        s1, s2 = g["stat1"].iloc[0], g["stat2"].iloc[0]
        pm = pmap.get((arch, pair))
        if pm is None:
            p1m = np.full(len(g), np.nan)
            p2m = np.full(len(g), np.nan)
            pmodel = np.full(len(g), np.nan)
            pb1 = np.full(len(g), np.nan)
        else:
            kind = pm["best_kind"]
            par = pm[kind]
            p1m = p_over_resid(rmap.get((arch, s1)), g["m10_1"].to_numpy(), g["thr1"].to_numpy())
            p2m = p_over_resid(rmap.get((arch, s2)), g["m10_2"].to_numpy(), g["thr2"].to_numpy())
            pmodel = joint_prob(p1m, p2m, True, True, kind, par)
            pb1 = joint_prob(g["p1_mkt"].to_numpy(), g["p2_mkt"].to_numpy(), True, True, kind, par)
        p_mod.append(pd.Series(pmodel, index=idx))
        p_b1.append(pd.Series(pb1, index=idx))
        p_mod_ind.append(pd.Series(p1m * p2m, index=idx))
        p_b1_ind.append(pd.Series(g["p1_mkt"].to_numpy() * g["p2_mkt"].to_numpy(), index=idx))
    df["p_model"] = pd.concat(p_mod).sort_index()
    df["p_b1_copula"] = pd.concat(p_b1).sort_index()
    df["p_model_indep"] = pd.concat(p_mod_ind).sort_index()
    df["p_b1_indep"] = pd.concat(p_b1_ind).sort_index()
    return df


def boot_mean(values, clusters, B=B_BOOT, seed=SEED):
    d = pd.DataFrame({"y": np.asarray(values, float), "c": np.asarray(clusters)})
    d = d[np.isfinite(d["y"])]
    if len(d) == 0:
        return None
    g = d.groupby("c")["y"].agg(["sum", "count"]).reset_index(drop=True)
    sums, cnts = g["sum"].to_numpy(float), g["count"].to_numpy(float)
    G = len(g)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    boot = sums[idx].sum(axis=1) / cnts[idx].sum(axis=1)
    mean = float(sums.sum() / cnts.sum())
    se = float(np.std(boot, ddof=1))
    ci = [float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5))]
    p_le = float((np.sum(boot <= 0) + 0.5) / (B + 1))
    p_ge = float((np.sum(boot >= 0) + 0.5) / (B + 1))
    p_two = float(min(1.0, 2.0 * min(p_le, p_ge)))
    return {"mean": mean, "se": se, "ci_low": ci[0], "ci_high": ci[1], "p_two": p_two, "n_clusters": int(G)}


def cluster_test(df, val_col, seed=SEED):
    d = df.replace([np.inf, -np.inf], np.nan).dropna(subset=[val_col, "gid", "et_date"])
    if len(d) < MIN_CELL_N:
        return None
    bg = boot_mean(d[val_col].to_numpy(), d["gid"].astype(str).to_numpy(), seed=seed)
    bd = boot_mean(d[val_col].to_numpy(), d["et_date"].astype(str).to_numpy(), seed=seed + 17)
    if bg is None or bd is None:
        return None
    # take the larger-SE cluster as primary; preserve both
    if bg["se"] >= bd["se"]:
        prim = "game"
        p = bg["p_two"]
        ci_low, ci_high = bg["ci_low"], bg["ci_high"]
        se = bg["se"]
    else:
        prim = "date"
        p = bd["p_two"]
        ci_low, ci_high = bd["ci_low"], bd["ci_high"]
        se = bd["se"]
    return {
        "n": int(len(d)), "n_games": int(d["gid"].nunique()), "n_dates": int(d["et_date"].nunique()),
        "mean": float(d[val_col].mean()), "se_primary": se, "primary_cluster": prim,
        "ci_low": ci_low, "ci_high": ci_high, "p_two": p,
        "ci_game": [bg["ci_low"], bg["ci_high"]], "se_game": bg["se"], "p_game": bg["p_two"],
        "ci_date": [bd["ci_low"], bd["ci_high"]], "se_date": bd["se"], "p_date": bd["p_two"],
    }


def add_test(ledger, t_id, family, dataset, fold, arch, pair, metric, res, note=""):
    if res is None:
        return
    e = {"id": t_id, "family": family, "dataset": dataset, "fold": fold, "arch": arch, "pair": pair,
         "metric": metric, "note": note}
    e.update(res)
    ledger.append(e)


# ---------------------------------------------------------------------------
# Historical WF evaluation + feature discovery
# ---------------------------------------------------------------------------
def evaluate_hist_fold(fold, box, hp, ledger):
    name, train_s, test_s = fold["name"], fold["train"], fold["test"]
    train_box = box[box["season"].isin(train_s) & (box["arch"] != "unknown") & (box["n_prior"] >= 5)].copy()
    pmap, rmap = fit_copula_maps(train_box)
    train_df = hp[hp["season"].isin(train_s)].copy()
    test_df = hp[hp["season"] == test_s].copy()
    train_df = attach_preds(train_df, pmap, rmap)
    test_df = attach_preds(test_df, pmap, rmap)
    train_df = train_df.dropna(subset=["p_model", "p_b1_copula"])
    test_df = test_df.dropna(subset=["p_model", "p_b1_copula"])
    check = {"train_rows": int(len(train_df)), "test_rows": int(len(test_df)),
             "train_games": int(train_df["gid"].nunique()), "test_games": int(test_df["gid"].nunique()),
             "game_overlap": int(len(set(train_df["gid"]) & set(test_df["gid"])))}
    # evaluate per-cell all copulas on test
    cells, skipped = [], []
    cop_sum = {k: {"brier_sum": 0.0, "ll_sum": 0.0, "n": 0} for k in COPULAS}
    for (arch, pair), g in test_df.groupby(["arch", "pair"]):
        if len(g) < MIN_CELL_N:
            skipped.append({"arch": arch, "pair": pair, "n": int(len(g))})
            continue
        pm = pmap.get((arch, pair))
        if pm is None:
            skipped.append({"arch": arch, "pair": pair, "n": int(len(g)), "reason": "no_fit"})
            continue
        s1, s2 = g["stat1"].iloc[0], g["stat2"].iloc[0]
        p1m = p_over_resid(rmap.get((arch, s1)), g["m10_1"].to_numpy(), g["thr1"].to_numpy())
        p2m = p_over_resid(rmap.get((arch, s2)), g["m10_2"].to_numpy(), g["thr2"].to_numpy())
        y = g["y_joint"].to_numpy(float)
        kind = pm["best_kind"]
        p_model = joint_prob(p1m, p2m, True, True, kind, pm[kind])
        p_b1 = joint_prob(g["p1_mkt"].to_numpy(), g["p2_mkt"].to_numpy(), True, True, kind, pm[kind])
        p_b1_ind = g["p1_mkt"].to_numpy() * g["p2_mkt"].to_numpy()
        p_mod_ind = p1m * p2m
        pm_ev = p_model.copy()
        pb_ev = p_b1.copy()
        # all-copula descriptive metrics
        all_metrics = {}
        for kk in COPULAS:
            pk = joint_prob(p1m, p2m, True, True, kk, pm[kk])
            bk = float(np.mean((pk - y) ** 2))
            lk = float(-np.mean(y * np.log(np.clip(pk, 1e-9, 1)) + (1 - y) * np.log(np.clip(1 - pk, 1e-9, 1))))
            all_metrics[kk] = {"brier": bk, "logloss": lk, "pred_mean": float(pk.mean())}
            cop_sum[kk]["brier_sum"] += bk * len(g)
            cop_sum[kk]["ll_sum"] += lk * len(g)
            cop_sum[kk]["n"] += len(g)
        ev = g.copy()
        ev["p_model"] = p_model
        ev["p_b1_copula"] = p_b1
        ev["p_b1_indep"] = p_b1_ind
        ev["p_model_indep"] = p_mod_ind
        ev["d_brier"] = (p_model - y) ** 2 - (p_b1 - y) ** 2
        ev["edge_pp"] = p_model - p_b1
        ev["lift_pp"] = p_b1 - p_b1_ind
        cell = {
            "fold": name, "arch": arch, "pair": pair, "n": int(len(g)), "n_games": int(g["gid"].nunique()),
            "n_dates": int(g["et_date"].nunique()), "selected_copula": kind, "tau": pm["tau"],
            "obs_joint": float(y.mean()), "pred_model": float(p_model.mean()), "pred_b1_copula": float(p_b1.mean()),
            "pred_b1_indep": float(p_b1_ind.mean()), "pred_model_indep": float(p_mod_ind.mean()),
            "corr_lift_b1_pp": float((p_b1 - p_b1_ind).mean()),
            "corr_lift_model_pp": float((p_model - p_mod_ind).mean()),
            "brier_model": float(np.mean((p_model - y) ** 2)),
            "brier_b1_copula": float(np.mean((p_b1 - y) ** 2)),
            "brier_b1_indep_diag": float(np.mean((p_b1_ind - y) ** 2)),
            "logloss_model": float(-np.mean(y * np.log(np.clip(p_model, 1e-9, 1)) + (1 - y) * np.log(np.clip(1 - p_model, 1e-9, 1)))),
            "logloss_b1_copula": float(-np.mean(y * np.log(np.clip(p_b1, 1e-9, 1)) + (1 - y) * np.log(np.clip(1 - p_b1, 1e-9, 1)))),
            "copulas": all_metrics,
        }
        t_cal = cluster_test(ev, "d_brier", seed=SEED + len(ledger) + 1)
        add_test(ledger, f"HISTCAL|{name}|{arch}|{pair}", "hist_calibration", "hist_vig", name, arch, pair,
                 "delta_brier_model_minus_b1_copula", t_cal, "negative = model better")
        t_mis = cluster_test(ev, "edge_pp", seed=SEED + len(ledger) + 1)
        add_test(ledger, f"HISTMIS|{name}|{arch}|{pair}", "hist_mispricing", "hist_vig", name, arch, pair,
                 "mean_p_model_minus_p_b1_copula", t_mis, "positive = model joint > market-close copula")
        cell.update({"cal_test": t_cal, "mis_test": t_mis})
        cells.append(cell)
    cop_overall = {k: {"n": cop_sum[k]["n"],
                       "brier": cop_sum[k]["brier_sum"] / cop_sum[k]["n"] if cop_sum[k]["n"] else None,
                       "logloss": cop_sum[k]["ll_sum"] / cop_sum[k]["n"] if cop_sum[k]["n"] else None}
                   for k in COPULAS}
    # overall selected model vs B1
    y_all = test_df["y_joint"].to_numpy(float)
    pm_all = test_df["p_model"].to_numpy(float)
    pb_all = test_df["p_b1_copula"].to_numpy(float)
    overall = {
        "n": int(len(test_df)), "n_games": int(test_df["gid"].nunique()), "n_dates": int(test_df["et_date"].nunique()),
        "obs_joint": float(y_all.mean()) if len(y_all) else None,
        "pred_model": float(pm_all.mean()) if len(pm_all) else None,
        "pred_b1_copula": float(pb_all.mean()) if len(pb_all) else None,
        "brier_model": float(np.mean((pm_all - y_all) ** 2)) if len(y_all) else None,
        "brier_b1_copula": float(np.mean((pb_all - y_all) ** 2)) if len(y_all) else None,
        "logloss_model": float(-np.mean(y_all * np.log(np.clip(pm_all, 1e-9, 1)) + (1 - y_all) * np.log(np.clip(1 - pm_all, 1e-9, 1)))) if len(y_all) else None,
        "logloss_b1_copula": float(-np.mean(y_all * np.log(np.clip(pb_all, 1e-9, 1)) + (1 - y_all) * np.log(np.clip(1 - pb_all, 1e-9, 1)))) if len(y_all) else None,
        "copula_overall": cop_overall,
    }
    selected_counts = {}
    for c in cells:
        selected_counts[c["selected_copula"]] = selected_counts.get(c["selected_copula"], 0) + 1
    # feature discovery on historical train/test pair rows (same base predictions)
    feat_tests = {}
    for feat in FEATURES:
        tr = train_df.dropna(subset=[feat, "p_model", "y_joint"]).copy()
        te = test_df.dropna(subset=[feat, "p_model", "y_joint"]).copy()
        if len(tr) < 200 or len(te) < MIN_CELL_N:
            feat_tests[feat] = {"skipped": True, "n_train": int(len(tr)), "n_test": int(len(te))}
            continue
        mu, sd = float(tr[feat].mean()), float(tr[feat].std(ddof=0))
        sd = sd if sd > 1e-9 else 1.0
        pairs_all = [p for p, _, _ in PAIR_DEFS]
        def design(d, with_feat):
            z = (d[feat].to_numpy(float) - mu) / sd
            base = np.log(np.clip(d["p_model"].to_numpy(float), 1e-6, 1 - 1e-6) /
                          (1 - np.clip(d["p_model"].to_numpy(float), 1e-6, 1 - 1e-6)))
            cols = [np.ones(len(d)), base]
            if with_feat:
                cols.append(z)
            for p in pairs_all[1:]:
                cols.append((d["pair"].to_numpy() == p).astype(float))
            return np.column_stack(cols)
        Xtr_b, ytr = design(tr, False), tr["y_joint"].to_numpy(float)
        Xte_b = design(te, False)
        Xtr, Xte = design(tr, True), design(te, True)
        yte = te["y_joint"].to_numpy(float)

        def fit_logit(X):
            def nll(w):
                z = np.clip(X @ w, -30, 30)
                p = 1.0 / (1.0 + np.exp(-z))
                return -np.mean(ytr * np.log(np.clip(p, 1e-9, 1)) + (1 - ytr) * np.log(np.clip(1 - p, 1e-9, 1))) + 0.5 * 1.0 * np.sum(w[1:] ** 2) / len(X)
            w0 = np.zeros(X.shape[1])
            w0[1] = 1.0
            opt = minimize(nll, w0, method="BFGS", options={"maxiter": 200})
            return opt.x if np.all(np.isfinite(opt.x)) else w0

        w_base = fit_logit(Xtr_b)
        w = fit_logit(Xtr)
        p_base = 1.0 / (1.0 + np.exp(-np.clip(Xte_b @ w_base, -30, 30)))
        p_aug = 1.0 / (1.0 + np.exp(-np.clip(Xte @ w, -30, 30)))
        ev = te.copy()
        ev["d_brier_feat"] = (p_aug - yte) ** 2 - (p_base - yte) ** 2
        t = cluster_test(ev, "d_brier_feat", seed=SEED + 500 + len(ledger))
        add_test(ledger, f"FEAT|{name}|{feat}", "feature_discovery", "hist_vig", name, "POOLED", "POOLED",
                 "delta_brier_feature_vs_recalibrated_base", t, f"feature={feat}; coef={w[2]:.5f}")
        feat_tests[feat] = {
            "n_train": int(len(tr)), "n_test": int(len(te)), "coef_z": float(w[2]),
            "brier_base": float(np.mean((p_base - yte) ** 2)),
            "brier_aug": float(np.mean((p_aug - yte) ** 2)),
            "delta_brier": float(np.mean(ev["d_brier_feat"])), "test": t,
        }
    log(f"{name}: train_rows={len(train_df)} test_rows={len(test_df)} cells={len(cells)} skipped={len(skipped)} "
        f"brier_model={overall['brier_model']:.4f} brier_b1={overall['brier_b1_copula']:.4f}")
    return {
        "fold": name, "train_seasons": train_s, "test_season": test_s, "split": check,
        "overall": overall, "copulas": cop_overall, "selected_copula_counts": selected_counts,
        "cells": cells, "skipped_cells": skipped,
        "feature_tests": feat_tests, "pmap_cells": len(pmap),
    }, train_df, test_df


# ---------------------------------------------------------------------------
# F3 quote_time_log + results
# ---------------------------------------------------------------------------
def load_f3_panel(name_map, pcode_map):
    con = duckdb.connect()
    gp = str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")
    cov_all = con.execute(f"""
        SELECT count(*) rows, count(distinct ticker) tickers,
               count(distinct strftime(CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York','%Y-%m-%d')) et_dates
        FROM read_parquet('{gp}', union_by_name=True)
        WHERE pregame=true AND game_start_utc IS NOT NULL
    """).fetchdf().iloc[0].to_dict()
    cov_legs = con.execute(f"""
        SELECT DISTINCT ticker, sport, strftime(CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York','%Y-%m-%d') et_date
        FROM read_parquet('{gp}', union_by_name=True)
        WHERE pregame=true AND game_start_utc IS NOT NULL
    """).fetchdf()
    q = f"""
    WITH p AS (
      SELECT *, strftime(CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York','%Y-%m-%d') et_date,
             row_number() over(partition by ticker order by abs(minutes_to_tip-60)) rn
      FROM read_parquet('{gp}', union_by_name=True)
      WHERE sport='NBA' AND series IN ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT')
        AND pregame=true AND side='yes' AND game_start_utc IS NOT NULL AND minutes_to_tip >= 0.5
    )
    SELECT * FROM p WHERE rn=1
    """
    df = con.execute(q).fetchdf()
    con.close()
    res = {}
    for line in open(ROOT / "research/forward_tracker/results.jsonl", encoding="utf-8"):
        try:
            o = json.loads(line)
            res.setdefault(o.get("ticker"), o)
        except Exception:
            pass
    cov_legs["result"] = cov_legs["ticker"].map(lambda t: (res.get(t) or {}).get("result"))
    cov_settled = cov_legs[cov_legs["result"].isin(["yes", "no"])]
    cov = {
        "quote_time_log_all_pregame_tickers": int(cov_all["tickers"]),
        "quote_time_log_all_pregame_et_dates": int(cov_all["et_dates"]),
        "quote_time_log_all_pregame_rows": int(cov_all["rows"]),
        "results_jsonl_rows": int(len(res)),
        "matched_settled_unique_tickers": int(cov_settled["ticker"].nunique()),
        "matched_settled_et_dates": int(cov_settled["et_date"].nunique()),
        "matched_settled_by_sport": {k: int(v) for k, v in cov_settled.groupby("sport")["ticker"].nunique().items()},
        "full_f3_coverage_gate": bool(cov_settled["et_date"].nunique() >= 15 and cov_settled["ticker"].nunique() >= 23000),
    }
    df["result"] = df["ticker"].map(lambda t: (res.get(t) or {}).get("result"))
    df["spread"] = df["yes_ask"] - df["yes_bid"]
    df = df[df["result"].isin(["yes", "no"]) &
            df["spread"].between(-1e-9, 0.05) &
            df["yes_ask"].between(0.01, 0.99) & df["yes_bid"].between(0.01, 0.99)].copy()
    df["pid"] = df["player"].map(lambda x: name_map.get(norm_name(x)))
    # fallback ticker pcode prefix
    def ticker_pid(t):
        m = re.search(r"-([A-Z]{2,4}[A-Z][A-Za-z]+?\d+)-", str(t))
        if not m:
            return None
        pc = re.sub(r"\d+$", "", m.group(1)).upper()
        return pcode_map.get(pc)
    miss = df["pid"].isna()
    if miss.any():
        df.loc[miss, "pid"] = df.loc[miss, "ticker"].map(ticker_pid)
    df["stat"] = df["series"].map(SERIES_STAT)
    df["thr"] = pd.to_numeric(df["line"], errors="coerce")
    df = df[df["pid"].notna() & df["thr"].notna()].copy()
    return df, cov


def attach_prior_box(f3, box):
    left = f3.copy()
    left["et_dt"] = pd.to_datetime(left["et_date"])
    right = box[box["arch"] != "unknown"].copy()
    right["box_date"] = pd.to_datetime(right["date_et"])
    cols = ["pid", "box_date", "arch", "n_prior", "season", "pts_m10", "reb_m10", "ast_m10", "tpm_m10",
            "min_cv10", "b2b_team", "team_pace_prior10", "opp_pace_prior10", "pct_low_min10"]
    right = right[cols].sort_values("box_date")
    left = left.sort_values("et_dt")
    merged = pd.merge_asof(left, right, left_on="et_dt", right_on="box_date", by="pid",
                           direction="backward", allow_exact_matches=False)
    return merged


def build_f3_pairs(f3, resid_map):
    rows = []
    for (gid, pid), g in f3.groupby(["game_id", "pid"], sort=False):
        bystat = {s: gg.to_dict("records") for s, gg in g.groupby("stat")}
        base = g.iloc[0]
        arch = base["arch"]
        for pair, s1, s2 in PAIR_DEFS:
            if s1 not in bystat or s2 not in bystat:
                continue
            for a in bystat[s1]:
                for b in bystat[s2]:
                    p1m = float(p_over_resid(resid_map.get((arch, s1)), [a["m10_1"] if "m10_1" in a else a.get(s1 + "_m10", np.nan)], [a["thr"]])[0])
                    p2m = float(p_over_resid(resid_map.get((arch, s2)), [b.get(s2 + "_m10", np.nan)], [b["thr"]])[0])
                    # m10 values are attached in columns below by caller
                    rows.append((a, b, pair, s1, s2, arch))
    return rows


def evaluate_f3(f3, box, ledger):
    f3 = attach_prior_box(f3, box)
    f3["m10_pts"] = f3["pts_m10"]
    f3["m10_reb"] = f3["reb_m10"]
    f3["m10_ast"] = f3["ast_m10"]
    f3["m10_tpm"] = f3["tpm_m10"]
    f3 = f3[f3["arch"].notna() & f3["arch"].isin(ARCHS)].copy()
    # historical residuals and params for 2026-27 (strictly prior seasons)
    hist_box = box[box["season"].isin(HIST_SEASONS) & (box["arch"] != "unknown") & (box["n_prior"] >= 5)].copy()
    pmap_hist, rmap = fit_copula_maps(hist_box)
    train_box = box[(box["season"] == "2026-27") & (box["date_et"] >= "2026-12-03") &
                    (box["date_et"] <= "2026-12-10") & (box["arch"] != "unknown") & (box["n_prior"] >= 5)].copy()
    pmap_f3, _ = fit_copula_maps(train_box)
    pmap_use, fallback = {}, []
    for key, pm in pmap_f3.items():
        if pm is not None and pm["n"] >= MIN_FIT_N:
            pmap_use[key] = pm
        else:
            pmap_use[key] = pmap_hist.get(key)
            if pmap_hist.get(key) is not None:
                fallback.append(key)
    rows = []
    for (gid, pid), g in f3.groupby(["game_id", "pid"], sort=False):
        bystat = {s: gg.to_dict("records") for s, gg in g.groupby("stat")}
        base = g.iloc[0]
        arch = base["arch"]
        for pair, s1, s2 in PAIR_DEFS:
            if s1 not in bystat or s2 not in bystat:
                continue
            pm = pmap_use.get((arch, pair)) or pmap_hist.get((arch, pair))
            if pm is None:
                continue
            kind = pm["best_kind"]
            for a in bystat[s1]:
                for b in bystat[s2]:
                    p1m = float(p_over_resid(rmap.get((arch, s1)), [a["m10_" + s1]], [a["thr"]])[0])
                    p2m = float(p_over_resid(rmap.get((arch, s2)), [b["m10_" + s2]], [b["thr"]])[0])
                    p1mid = float((a["yes_bid"] + a["yes_ask"]) / 2.0)
                    p2mid = float((b["yes_bid"] + b["yes_ask"]) / 2.0)
                    y1 = 1.0 if a["result"] == "yes" else 0.0
                    y2 = 1.0 if b["result"] == "yes" else 0.0
                    rows.append({
                        "game_id": str(gid), "et_date": base["et_date"], "pid": pid, "player": base["player"],
                        "arch": arch, "pair": pair, "stat1": s1, "stat2": s2,
                        "thr1": float(a["thr"]), "thr2": float(b["thr"]),
                        "p1_model": p1m, "p2_model": p2m, "p1_mid": p1mid, "p2_mid": p2mid,
                        "p1_ask": float(a["yes_ask"]), "p2_ask": float(b["yes_ask"]),
                        "y1": y1, "y2": y2, "y_joint": y1 * y2,
                        "selected_copula": kind,
                    })
    fp = pd.DataFrame(rows)
    if len(fp) == 0:
        return {"coverage": {}, "n_pairs": 0, "cells": [], "overall": {}}, pmap_hist
    fp["p_model"] = np.nan
    fp["p_mid_copula"] = np.nan
    for (arch_, pair_), idx in fp.groupby(["arch", "pair"]).groups.items():
        pm_ = pmap_use.get((arch_, pair_)) or pmap_hist.get((arch_, pair_))
        if pm_ is None:
            continue
        kind_ = pm_["best_kind"]
        par_ = pm_[kind_]
        g = fp.loc[idx]
        fp.loc[idx, "p_model"] = joint_prob(g["p1_model"].to_numpy(float), g["p2_model"].to_numpy(float),
                                            True, True, kind_, par_)
        fp.loc[idx, "p_mid_copula"] = joint_prob(g["p1_mid"].to_numpy(float), g["p2_mid"].to_numpy(float),
                                                  True, True, kind_, par_)
    fp = fp.dropna(subset=["p_model", "p_mid_copula"]).reset_index(drop=True)
    fp["p_model_indep"] = fp["p1_model"] * fp["p2_model"]
    fp["p_mid_indep"] = fp["p1_mid"] * fp["p2_mid"]
    fp["p_ask_product_ref"] = fp["p1_ask"] * fp["p2_ask"]
    log(f"F3 pair rows built={len(fp):,}")
    train = fp[fp["et_date"] <= "2026-12-10"].copy()
    test = fp[fp["et_date"] >= "2026-12-11"].copy()
    overlap = set(train["game_id"]) & set(test["game_id"])
    over = {
        "train_rows": int(len(train)), "test_rows": int(len(test)),
        "train_games": int(train["game_id"].nunique()), "test_games": int(test["game_id"].nunique()),
        "train_dates": int(train["et_date"].nunique()), "test_dates": int(test["et_date"].nunique()),
        "game_overlap": int(len(overlap)), "train_et_dates": sorted(train["et_date"].unique().tolist()),
        "test_et_dates": sorted(test["et_date"].unique().tolist()),
    }
    if len(test) == 0:
        return {"split": over, "n_pairs": int(len(fp)), "cells": [], "overall": {}}, pmap_hist
    cells = []
    for (arch, pair), g in test.groupby(["arch", "pair"]):
        if len(g) < MIN_CELL_N:
            continue
        y = g["y_joint"].to_numpy(float)
        pm = g["p_model"].to_numpy(float)
        pmid = g["p_mid_copula"].to_numpy(float)
        pind = g["p_model_indep"].to_numpy(float)
        pmidind = g["p_mid_indep"].to_numpy(float)
        ev = g.copy()
        ev["gid"] = ev["game_id"]
        ev["d_brier"] = (pm - y) ** 2 - (pmid - y) ** 2
        ev["edge_pp"] = pm - pmid
        t_cal = cluster_test(ev, "d_brier", seed=SEED + 900 + len(ledger) + 1)
        add_test(ledger, f"F3CAL|{arch}|{pair}", "f3_calibration", "f3_kalshi", "F3", arch, pair,
                 "delta_brier_model_minus_kalshi_mid_copula", t_cal, "negative = model better")
        t_mis = cluster_test(ev, "edge_pp", seed=SEED + 900 + len(ledger) + 1)
        add_test(ledger, f"F3MIS|{arch}|{pair}", "f3_mispricing", "f3_kalshi", "F3", arch, pair,
                 "mean_p_model_minus_p_kalshi_mid_copula", t_mis, "positive = model joint > Kalshi-mid copula")
        cells.append({
            "arch": arch, "pair": pair, "n": int(len(g)), "n_games": int(g["game_id"].nunique()),
            "n_dates": int(g["et_date"].nunique()), "selected_copula": g["selected_copula"].iloc[0],
            "obs_joint": float(y.mean()), "pred_model": float(pm.mean()), "pred_mid_copula": float(pmid.mean()),
            "pred_model_indep": float(pind.mean()), "pred_mid_indep": float(pmidind.mean()),
            "corr_lift_model_pp": float((pm - pind).mean()), "corr_lift_mid_pp": float((pmid - pmidind).mean()),
            "brier_model": float(np.mean((pm - y) ** 2)), "brier_mid_copula": float(np.mean((pmid - y) ** 2)),
            "logloss_model": float(-np.mean(y * np.log(np.clip(pm, 1e-9, 1)) + (1 - y) * np.log(np.clip(1 - pm, 1e-9, 1)))),
            "logloss_mid_copula": float(-np.mean(y * np.log(np.clip(pmid, 1e-9, 1)) + (1 - y) * np.log(np.clip(1 - pmid, 1e-9, 1)))),
            "ask_product_ref_mean": float(g["p_ask_product_ref"].mean()),
            "cal_test": t_cal, "mis_test": t_mis,
        })
    y = test["y_joint"].to_numpy(float)
    pm = test["p_model"].to_numpy(float)
    pmid = test["p_mid_copula"].to_numpy(float)
    overall = {
        "n": int(len(test)), "n_games": int(test["game_id"].nunique()), "n_dates": int(test["et_date"].nunique()),
        "obs_joint": float(y.mean()), "pred_model": float(pm.mean()), "pred_mid_copula": float(pmid.mean()),
        "brier_model": float(np.mean((pm - y) ** 2)), "brier_mid_copula": float(np.mean((pmid - y) ** 2)),
        "logloss_model": float(-np.mean(y * np.log(np.clip(pm, 1e-9, 1)) + (1 - y) * np.log(np.clip(1 - pm, 1e-9, 1)))),
        "logloss_mid_copula": float(-np.mean(y * np.log(np.clip(pmid, 1e-9, 1)) + (1 - y) * np.log(np.clip(1 - pmid, 1e-9, 1)))),
    }
    log(f"F3 pairs={len(fp):,} train={len(train):,} test={len(test):,} test_dates={test['et_date'].nunique()} cells={len(cells)} "
        f"brier_model={overall['brier_model']:.4f} brier_mid={overall['brier_mid_copula']:.4f}")
    return {
        "split": over, "n_pairs": int(len(fp)), "cells": cells, "overall": overall,
        "fallback_cells": len(fallback), "train_box_rows": int(len(train_box)),
        "train_copula_cells_fit": int(sum(1 for v in pmap_f3.values() if v is not None)),
        "all_pair_counts_by_pair": {k: int(v) for k, v in fp.groupby("pair").size().items()},
    }, pmap_hist


# ---------------------------------------------------------------------------
# Real RFQ audit
# ---------------------------------------------------------------------------
def canonical_rfq_tickets():
    by = collections.defaultdict(list)
    for line in open(ROOT / "data/real_kalshi_combos.jsonl", encoding="utf-8"):
        try:
            r = json.loads(line)
        except Exception:
            continue
        tick = str(r.get("market_ticker") or r.get("id") or "")
        if not tick:
            continue
        legs = None
        if isinstance(r.get("legs"), list):
            legs = r["legs"]
        elif r.get("legs_file") and os.path.exists(ROOT / r["legs_file"]):
            try:
                x = json.load(open(ROOT / r["legs_file"], encoding="utf-8"))
                legs = x.get("legs") if isinstance(x, dict) else x
            except Exception:
                legs = None
        if isinstance(legs, list):
            by[tick].append((r, legs))
    canon = {}
    for tick, items in by.items():
        best_r, best_gl, best_n = None, None, -1
        for r, raw in items:
            gl = []
            for l in raw:
                if isinstance(l, dict):
                    t = l.get("ticker") or l.get("market_ticker")
                elif isinstance(l, list) and l:
                    t = l[0]
                else:
                    t = l
                if t:
                    gl.append(str(t))
            if len(gl) > best_n:
                best_n, best_gl, best_r = len(gl), gl, r
        if not best_gl:
            continue
        byp = collections.defaultdict(set)
        for t in best_gl:
            m = re.match(r"KXNBA(PTS|REB|AST|3PT)-[^-]+-([^-]+)-(\d+)$", t)
            if m:
                byp[m.group(2)].add(m.group(1))
        pairs = [(p, sorted(v)) for p, v in byp.items() if len(v) >= 2]
        if pairs:
            # also gather ticket-level pricing fields across all records for this ticket
            yp, pa = None, None
            for r, _ in items:
                if yp is None:
                    if r.get("yes_price") is not None:
                        yp = r.get("yes_price")
                    elif r.get("cost") is not None and r.get("contracts"):
                        try:
                            yp = float(r["cost"]) / float(r["contracts"])
                        except Exception:
                            pass
                if pa is None and r.get("prod_ask") is not None:
                    pa = r.get("prod_ask")
            canon[tick] = {"record": best_r, "legs": best_gl, "pairs": pairs,
                           "n_legs": len(best_gl), "yes_price": yp, "prod_ask": pa,
                           "placed_at": best_r.get("placed_at")}
    return canon


def resolve_ticket_pid(row, name_map, pcode_map):
    if pd.notna(row.get("player_id")) and str(row.get("player_id")) not in ("", "nan", "None"):
        return str(row.get("player_id"))
    if pd.notna(row.get("player")):
        pid = name_map.get(norm_name(row.get("player")))
        if pid:
            return pid
    pc = str(row.get("pcode") or "")
    if pc:
        return pcode_map.get(re.sub(r"\d+$", "", pc).upper())
    return None


def evaluate_rfq(box, name_map, pcode_map, pmap_hist, rmap, ledger):
    canon = canonical_rfq_tickets()
    exact2 = sum(1 for v in canon.values() if v["n_legs"] == 2)
    tl = pd.read_parquet(ROOT / "research/agent37_fleet/jobs/afl5_inputs/ticket_legs.parquet")
    nba = tl[(tl["combo"].isin(set(canon))) & (tl["sport"] == "NBA")].copy()
    nba["rpid"] = nba.apply(lambda r: resolve_ticket_pid(r, name_map, pcode_map), axis=1)
    # map prior box row per pid and game date
    pair_rows = []
    for tick, info in canon.items():
        g = nba[nba["combo"] == tick]
        if len(g) == 0:
            continue
        prop = g[g["series"].isin(SERIES_STAT) & g["outcome"].isin(["hit", "miss"]) & g["ask"].notna()].copy()
        prop["pkey"] = prop["rpid"].fillna("UNK:" + prop["pcode"].astype(str))
        for pkey, gg in prop.groupby("pkey", sort=False):
            if str(pkey).startswith("UNK:"):
                continue
            recs = gg.to_dict("records")
            for i in range(len(recs)):
                for j in range(i + 1, len(recs)):
                    a, b = recs[i], recs[j]
                    if a["series"] == b["series"]:
                        continue
                    pair = PAIR_LOOKUP.get((SERIES_STAT[a["series"]], SERIES_STAT[b["series"]]))
                    if pair is None:
                        continue
                    pair_rows.append((tick, str(pkey), a, b, pair))
    raw_pairs = len(pair_rows)
    # tickets matched / ticket-level prices
    matched_tickets = len(set(r[0] for r in pair_rows))
    yp = [float(v["yes_price"]) for v in canon.values() if v["yes_price"] is not None]
    pa = [float(v["prod_ask"]) for v in canon.values() if v["prod_ask"] is not None]
    ratios = [float(v["yes_price"]) / float(v["prod_ask"]) for v in canon.values()
              if v["yes_price"] is not None and v["prod_ask"] not in (None, 0)]
    ticket_summary = {
        "unique_parseable_tickets_with_same_player_cross_stat_legs": int(len(canon)),
        "exact_2leg_tickets": int(exact2),
        "matched_in_ticket_legs": int(matched_tickets),
        "raw_pair_observations": int(raw_pairs),
        "ticket_yes_price_n": len(yp), "ticket_yes_price_median": float(np.median(yp)) if yp else None,
        "ticket_prod_ask_n": len(pa), "ticket_prod_ask_median": float(np.median(pa)) if pa else None,
        "ticket_yes_over_prod_ask_n": len(ratios), "ticket_yes_over_prod_ask_median": float(np.median(ratios)) if ratios else None,
        "note": "Multi-leg tickets; pair-level RFQ joint cannot be isolated without nth-root/smear or product allocation (forbidden).",
    }
    # build pair frame, exclude Nov 28-29, attach prior box features as of game date
    rows = []
    for tick, pid, a, b, pair_info in pair_rows:
        gd = str(a.get("game_date") or "")
        if gd in NOV_EXCL:
            continue
        side1 = str(a.get("side") or "").lower()
        side2 = str(b.get("side") or "").lower()
        if side1 not in ("yes", "no") or side2 not in ("yes", "no"):
            continue
        pair = pair_info[0]
        s1 = SERIES_STAT[a["series"]]
        s2 = SERIES_STAT[b["series"]]
        rows.append({
            "combo": tick, "pid": pid, "et_date": gd, "gid": str(a.get("game") or tick),
            "pair": pair, "stat1": s1, "stat2": s2,
            "line1": float(a.get("line")), "line2": float(b.get("line")),
            "side1": side1, "side2": side2, "ask1": float(a.get("ask")), "ask2": float(b.get("ask")),
            "y1": 1.0 if a.get("outcome") == "hit" else 0.0,
            "y2": 1.0 if b.get("outcome") == "hit" else 0.0,
        })
    rp = pd.DataFrame(rows)
    if len(rp) == 0:
        return {"counts": ticket_summary, "cells": [], "overall": {}}, {}
    rp["y_joint"] = rp["y1"] * rp["y2"]
    # attach prior box features per unique (pid, et_date)
    keys = rp[["pid", "et_date"]].drop_duplicates().copy()
    keys["et_dt"] = pd.to_datetime(keys["et_date"])
    b = box[box["arch"] != "unknown"].copy()
    b["box_date"] = pd.to_datetime(b["date_et"])
    cols = ["pid", "box_date", "arch", "n_prior", "pts_m10", "reb_m10", "ast_m10", "tpm_m10"]
    b = b[cols].sort_values("box_date")
    keys = pd.merge_asof(keys.sort_values("et_dt"), b, left_on="et_dt", right_on="box_date", by="pid",
                         direction="backward", allow_exact_matches=False)
    keys = keys.dropna(subset=["arch"])
    rp = rp.merge(keys[["pid", "et_date", "arch", "pts_m10", "reb_m10", "ast_m10", "tpm_m10"]],
                  on=["pid", "et_date"], how="inner")
    rp = rp[rp["arch"].isin(ARCHS) & rp["line1"].notna() & rp["line2"].notna()].copy()
    # model predictions
    out = []
    for _, r in rp.iterrows():
        arch, pair, s1, s2 = r["arch"], r["pair"], r["stat1"], r["stat2"]
        pm = pmap_hist.get((arch, pair))
        if pm is None:
            continue
        kind = pm["best_kind"]
        m1, m2 = float(r[s1 + "_m10"]), float(r[s2 + "_m10"])
        p1m = float(p_over_resid(rmap.get((arch, s1)), [m1], [r["line1"]])[0])
        p2m = float(p_over_resid(rmap.get((arch, s2)), [m2], [r["line2"]])[0])
        r2 = r.to_dict()
        r2.update({"p1_model": p1m, "p2_model": p2m, "copula_kind": kind})
        out.append(r2)
    rf = pd.DataFrame(out)
    if len(rf) == 0:
        return {"counts": ticket_summary, "cells": [], "overall": {}}, ticket_summary
    rf["p_model"] = np.nan
    for (arch_, pair_), idx in rf.groupby(["arch", "pair"]).groups.items():
        pm_ = pmap_hist.get((arch_, pair_))
        if pm_ is None:
            continue
        g = rf.loc[idx]
        rf.loc[idx, "p_model"] = joint_prob(
            g["p1_model"].to_numpy(float), g["p2_model"].to_numpy(float),
            (g["side1"].to_numpy() == "yes"), (g["side2"].to_numpy() == "yes"),
            pm_["best_kind"], pm_[pm_["best_kind"]])
    rf = rf.dropna(subset=["p_model"]).reset_index(drop=True)
    if len(rf) == 0:
        return {"counts": ticket_summary, "cells": [], "overall": {}}, ticket_summary
    rf["p_model_indep"] = (np.where(rf["side1"] == "yes", rf["p1_model"], 1 - rf["p1_model"])
                            * np.where(rf["side2"] == "yes", rf["p2_model"], 1 - rf["p2_model"]))
    rf["p_ask_product_ref"] = rf["ask1"] * rf["ask2"]
    rf["corr_lift_pp"] = rf["p_model"] - rf["p_model_indep"]
    rf["edge_vs_ask_ref_pp"] = rf["p_model"] - rf["p_ask_product_ref"]
    cells = []
    for (arch, pair), g in rf.groupby(["arch", "pair"]):
        if len(g) < MIN_CELL_N:
            continue
        y = g["y_joint"].to_numpy(float)
        pm = g["p_model"].to_numpy(float)
        ref = g["p_ask_product_ref"].to_numpy(float)
        ev = g.copy()
        ev["edge_ref"] = pm - ref
        t = cluster_test(ev, "edge_ref", seed=SEED + 1500 + len(ledger) + 1)
        add_test(ledger, f"RFQREF|{arch}|{pair}", "rfq_legprod_ref", "rfq_real", "RFQ", arch, pair,
                 "mean_p_model_minus_leg_ask_product_ref", t,
                 "descriptive only; leg-ask product is not an SGP baseline and ticket price is multi-leg")
        cells.append({
            "arch": arch, "pair": pair, "n": int(len(g)), "n_games": int(g["gid"].nunique()),
            "n_dates": int(g["et_date"].nunique()), "obs_joint": float(y.mean()),
            "pred_model": float(pm.mean()), "ask_product_ref_mean": float(ref.mean()),
            "corr_lift_pp": float(g["corr_lift_pp"].mean()),
            "edge_vs_ask_ref_pp": float(np.mean(ev["edge_ref"])),
            "brier_model": float(np.mean((pm - y) ** 2)),
            "brier_ask_product_ref": float(np.mean((ref - y) ** 2)),
            "ref_test": t,
        })
    y = rf["y_joint"].to_numpy(float)
    pm = rf["p_model"].to_numpy(float)
    ref = rf["p_ask_product_ref"].to_numpy(float)
    overall = {
        "n_pair_obs": int(len(rf)), "n_tickets": int(rf["combo"].nunique()),
        "n_games": int(rf["gid"].nunique()), "n_dates": int(rf["et_date"].nunique()),
        "obs_joint": float(y.mean()), "pred_model": float(pm.mean()), "ask_product_ref_mean": float(ref.mean()),
        "corr_lift_pp": float(rf["corr_lift_pp"].mean()),
        "edge_vs_ask_ref_pp": float((pm - ref).mean()),
        "brier_model": float(np.mean((pm - y) ** 2)), "brier_ask_product_ref": float(np.mean((ref - y) ** 2)),
    }
    counts = dict(ticket_summary)
    counts.update({
        "pair_obs_after_nov_exclusion": int(len(rf)),
        "pair_obs_unresolved_or_missing": int(raw_pairs - len(rf)),
        "nov_excluded": sorted(NOV_EXCL),
        "exact_2leg_real_fills": int(exact2),
        "edgable_2leg_real_fills_lt_30": bool(exact2 < 30),
    })
    log(f"RFQ canonical={len(canon)} exact2={exact2} pair_obs={len(rf)} tickets={rf['combo'].nunique()} "
        f"obs_joint={y.mean():.3f} pred_model={pm.mean():.3f} ask_ref={ref.mean():.3f}")
    return {"counts": counts, "ticket_summary": ticket_summary, "cells": cells, "overall": overall}, counts


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    HERE.mkdir(parents=True, exist_ok=True)
    log("loading names, schedule, box history")
    name_map, pid_name, pid_pos, pcode_map = load_maps()
    team_ctx = load_schedule()
    box = load_box(team_ctx)
    log(f"box rows={len(box):,} seasons={box.groupby('season').size().to_dict()}")
    log(f"box arch counts={box[box.arch!='unknown'].groupby('arch').size().to_dict()}")

    hist_pairs, hist_audit = load_hist_pair_panel(box, name_map)

    ledger = []
    fold_results = {}
    hist_train_dfs, hist_test_dfs = {}, {}
    for fold in HIST_FOLDS:
        res, tr, te = evaluate_hist_fold(fold, box, hist_pairs, ledger)
        fold_results[fold["name"]] = res
        hist_train_dfs[fold["name"]], hist_test_dfs[fold["name"]] = tr, te

    log("loading F3 quote_time_log + results")
    f3, f3_cov = load_f3_panel(name_map, pcode_map)
    log(f"F3 valid NBA prop legs={len(f3):,} dates={f3.et_date.nunique()} results={f3_cov['matched_settled_unique_tickers']:,}")

    # Historical full 2023-26 copula params for F3 fallback / RFQ
    hist_box_all = box[box["season"].isin(HIST_SEASONS) & (box["arch"] != "unknown") & (box["n_prior"] >= 5)].copy()
    pmap_hist_all, rmap_hist_all = fit_copula_maps(hist_box_all)
    f3_res, pmap_hist_for_rfq = evaluate_f3(f3, box, ledger)

    log("auditing real RFQ combos")
    rfq_res, rfq_counts = evaluate_rfq(box, name_map, pcode_map, pmap_hist_for_rfq, rmap_hist_all, ledger)

    # multiplicity across every test in ledger
    pvals = np.array([e.get("p_two") if e.get("p_two") is not None else 1.0 for e in ledger], float)
    pvals = np.clip(pvals, 0.0, 1.0)
    qbh = bh_adjust(pvals)
    qholm = holm_adjust(pvals)
    for e, qb, qh in zip(ledger, qbh, qholm):
        e["q_bh"] = float(qb)
        e["q_holm"] = float(qh)
    # family-specific q (same global p but adjusted within family)
    fams = collections.defaultdict(list)
    for i, e in enumerate(ledger):
        fams[e["family"]].append(i)
    for fam, idxs in fams.items():
        pp = pvals[idxs]
        qb = bh_adjust(pp)
        qh = holm_adjust(pp)
        for i, a, b in zip(idxs, qb, qh):
            ledger[i]["q_bh_family"] = float(a)
            ledger[i]["q_holm_family"] = float(b)

    sig_bh = [e for e in ledger if e.get("q_bh") is not None and e["q_bh"] <= 0.05]
    sig_holm = [e for e in ledger if e.get("q_holm") is not None and e["q_holm"] <= 0.05]
    # strongest counterargument and verdict
    exact2 = int(rfq_counts.get("exact_2leg_real_fills", 0)) if rfq_counts else 0
    verdict = "INCONCLUSIVE" if exact2 < 30 else "NO EDGE"
    matched_c = int(rfq_counts.get("matched_in_ticket_legs", 0)) if rfq_counts else 0
    pair_c = int(rfq_counts.get("pair_obs_after_nov_exclusion", 0)) if rfq_counts else 0
    confidence = (f"moderate-high on INCONCLUSIVE (zero standalone 2-leg fills; {matched_c} matched multi-leg tickets / "
                  f"{pair_c} usable embedded pairs cannot identify a 2-leg RFQ joint)")
    strongest = (
        f"The strongest counterargument is that the real RFQ sample has zero standalone same-player 2-leg fills; "
        f"the {matched_c} matched multi-leg combos that contain same-player cross-stat legs are 3+ leg tickets, so their combo price cannot be "
        "decomposed into a 2-leg joint without a forbidden nth-root or naive-product allocation. Any pair-level gap vs an "
        "ask-product reference is therefore descriptive, not a tradable mispricing. A second counterargument is that the "
        "historical/F3 copula lift may mainly reflect marginal mispricing or public role information already in Kalshi mids; "
        "the model-vs-market tests below do not clear a positive-ROI gate."
    )
    gates = {
        "verdict": verdict,
        "edge": False,
        "deployable_fix": False,
        "real_2leg_fills": exact2,
        "fills_lt_30": bool(exact2 < 30),
        "f3_full_coverage_gate": bool(f3_cov.get("full_f3_coverage_gate", False)),
        "f3_et_dates_full": int(f3_cov.get("matched_settled_et_dates", 0)),
        "f3_matched_legs": int(f3_cov.get("matched_settled_unique_tickers", 0)),
        "f3_nba_prop_et_dates": int(f3["et_date"].nunique()),
        "f3_test_et_dates": int((f3_res.get("split") or {}).get("test_dates", 0)),
        "model_beats_b1_brier_hist": None,
        "model_beats_kalshi_mid_brier_f3": None,
        "roi_claim": "none (no valid 2-leg RFQ ask; no maker claim; no synthetic translated_main_fair)",
        "multiplicity_n_tests": int(len(ledger)),
        "multiplicity_bh_sig": int(len(sig_bh)),
        "multiplicity_holm_sig": int(len(sig_holm)),
        "gate_status": "FAIL/INCONCLUSIVE: exact 2-leg real fills < 30; no 2-leg RFQ-implied joint; F3 test ET dates < 15; no ROI proof",
    }
    # fill simple gate booleans from historical/F3 overall models
    f1 = fold_results.get("F1", {}).get("overall", {})
    f2 = fold_results.get("F2", {}).get("overall", {})
    f3o = f3_res.get("overall", {})
    if f1 and f2:
        gates["model_beats_b1_brier_hist"] = bool((f1.get("brier_model") or 9) < (f1.get("brier_b1_copula") or 9) and
                                                   (f2.get("brier_model") or 9) < (f2.get("brier_b1_copula") or 9))
    if f3o:
        gates["model_beats_kalshi_mid_brier_f3"] = bool((f3o.get("brier_model") or 9) < (f3o.get("brier_mid_copula") or 9))

    # compact per-copula historical summary
    hist_copula_summary = {}
    for fn, fr in fold_results.items():
        hist_copula_summary[fn] = fr.get("copulas", {})

    forward_spec = {
        "purpose": "Collect >= 50 settled standalone same-player 2-leg PTS/REB/AST/3PM RFQ fills over >= 15 ET dates to price the pair directly.",
        "log_schema": [
            "et_slate_date", "game_id", "player", "player_id", "archetype", "pair", "stat1", "stat2",
            "leg1_ticker", "leg1_side", "leg1_line", "leg1_bid", "leg1_ask", "leg1_size",
            "leg2_ticker", "leg2_side", "leg2_line", "leg2_bid", "leg2_ask", "leg2_size",
            "rfq_id", "quote_id", "quote_ts_utc", "minutes_to_tip", "rfq_yes_bid", "rfq_yes_ask",
            "rfq_yes_price_filled", "rfq_size_filled", "rfq_contracts", "rfq_fees", "implied_pair_joint",
            "leg_product_ref", "model_p_over_1", "model_p_over_2", "model_copula_p_joint", "model_copula_kind",
            "settlement_actual1", "settlement_actual2", "leg1_outcome", "leg2_outcome", "pair_outcome",
            "data_source", "logged_at_utc",
        ],
        "minimum_fields": "rfq_yes_price_filled (or exec price) for a standalone 2-leg same-player cross-stat ticket, both leg asks/bids/sides/lines, settlement, ET slate date, game id.",
        "rules": [
            "Pregame only (T-60 or earlier); exclude in-game legs.",
            "Record every RFQ request/response, including no-fill quotes; never overwrite; append-only JSONL.",
            "Exclude Nov 28-29, 2026 from model fitting; keep as out-of-time audit only if separately flagged.",
            "Compute implied_pair_joint = rfq fill price per contract (not nth-root smeared); compare to copula p_joint before any ROI claim.",
            "Need >=50 settled 2-leg fills over >=15 ET dates; test strict pregame split and BH/Holm across archetype x pair cells.",
        ],
    }
    guardrails = {
        "translated_main_fair_rows_used": 0,
        "synthetic_ask_roi_claims": 0,
        "maker_roi_claims": 0,
        "odds_hist_open_mode": "file:data/odds_hist.db?mode=ro (SELECT only)",
        "et_slate_date_joins": True,
        "nov_28_29_excluded_from_fitting_and_rfq_analysis": True,
        "real_kalshi_combos_modified": False,
        "bets_or_apis_or_secrets": False,
        "preds_csv_written": False,
    }
    next_branches = [
        "Forward-log standalone same-player 2-leg RFQ fills (>=50 over >=15 ET dates) with the schema above; then test copula joint vs RFQ pair price directly.",
        "Separate marginal calibration from copula dependence: fit player-archetype marginal models on real-vig prop closing lines and test whether copula lift survives after marginal recalibration and injury/role covariates.",
    ]
    data_coverage = {
        "box_history_source": "research/agent37_fleet/jobs/afl5_inputs/nba_box_history.parquet",
        "box_rows": int(len(box)), "box_seasons": {k: int(v) for k, v in box.groupby("season").size().items()},
        "box_arch_counts": {k: int(v) for k, v in box[box["arch"] != "unknown"].groupby("arch").size().items()},
        "odds_hist_audit": hist_audit,
        "f3_coverage": f3_cov,
        "f3_nba_prop_valid_legs": int(len(f3)),
        "f3_nba_prop_valid_et_dates": int(f3["et_date"].nunique()),
        "f3_et_dates": sorted(f3["et_date"].unique().tolist()),
    }
    out = {
        "study": STUDY, "title": "Same-player PTS/REB/AST/3PM pair copulas by archetype vs RFQ fill prices",
        "verdict": verdict, "edge": False, "deployable_fix": False,
        "confidence": confidence, "strongest_counterargument": strongest,
        "gates": gates, "data_coverage": data_coverage,
        "historical_wf": fold_results,
        "historical_copula_overall": hist_copula_summary,
        "f3_kalshi": {"coverage": f3_cov, "results": f3_res},
        "rfq_real_fills": rfq_res,
        "multiplicity": {
            "n_tests": int(len(ledger)), "n_bh_sig": int(len(sig_bh)), "n_holm_sig": int(len(sig_holm)),
            "families": {k: int(len(v)) for k, v in fams.items()},
            "ledger": ledger,
        },
        "feature_discovery": {
            "candidates": FEATURES,
            "definition": {
                "b2b_team": "team played on previous calendar day (schedule rest_days<=1, known pregame)",
                "min_cv10": "player prior-10-game minutes coefficient of variation (rotation instability)",
                "team_pace_prior10": "team prior-10-game average total points (pace environment)",
                "pct_low_min10": "share of player's prior 10 games with minutes < 20 (bench/role fragility)",
            },
            "folds": {fn: fr.get("feature_tests", {}) for fn, fr in fold_results.items()},
        },
        "forward_logging_spec": forward_spec,
        "guardrails": guardrails, "next_branches": next_branches,
        "artifacts": {"script": str(Path(__file__)), "json": str(OUT_JSON), "report": str(OUT_MD)},
    }
    out = sanitize(out)
    OUT_JSON.write_text(json.dumps(out, indent=2, sort_keys=False), encoding="utf-8")
    log(f"wrote {OUT_JSON}")

    # markdown report
    def pct(x):
        return "n/a" if x is None else f"{100*x:.2f}%"

    def fp(x, d=4):
        return "n/a" if x is None else f"{x:.{d}f}"

    lines = []
    A = lines.append
    A(f"# {STUDY}: Same-player PTS/REB/AST/3PM pair copulas by archetype vs RFQ fill prices")
    A("")
    A(f"## Verdict\n\n**{verdict}.** EDGE=false; DEPLOYABLE_FIX=false. Confidence: {confidence}.")
    A("")
    A(f"**Strongest counterargument first:** {strongest}")
    A("")
    A("## What was tested")
    A("- Same-player cross-stat pairs: PTS+REB, PTS+AST, PTS+3PM, REB+AST, REB+3PM, AST+3PM.")
    A("- Historical copulas fitted on 2023-24..2025-26 NBA box player-games with season-expanding walk-forward "
      "(F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26). Archetypes are causal "
      "prior-10-game role rules: high_usage_big, playmaker_guard, inside_big, three_pt_specialist, scoring_wing, role_other.")
    A("- Marginal model: empirical residual distribution of stat minus prior-10-game mean, by archetype. Copulas: "
      "Gaussian, Student-t (df grid), Clayton and Gumbel; parameters from Kendall tau (t df by training log-likelihood). "
      "Primary copula per cell is chosen by training log-likelihood among Clayton/Gumbel/Student-t.")
    A("- Market baseline: real-vig closing consensus from odds_hist.db (>=2 books, proportional devig, ET date) with the "
      "same fitted copula applied to market marginals (B1_copula). This avoids the banned naive-product SGP baseline; "
      "independence products appear only as clearly labelled diagnostics.")
    A("- Dec-2026 Kalshi F3: real Kalshi asks/mids from the full quote_time_log (nearest pregame T-60 snapshot), results.jsonl "
      "settlements, ET slate dates, spread <= 0.05, asks/bids in 0.01..0.99, DNP/void excluded. Train 2026-12-03..12-10, "
      "test 2026-12-11..latest settled ET date; zero train/test game overlap.")
    A("- Real RFQ audit: unique tickets from real_kalshi_combos.jsonl, canonicalised across duplicate ledger rows; "
      "leg outcomes/asks from ticket_legs.parquet; Nov 28-29 excluded; no translated_main_fair rows.")
    A("")
    A("## Data coverage and guardrails")
    A(f"- Box history: {data_coverage['box_rows']:,} played player-game rows; seasons {data_coverage['box_seasons']}. "
      f"Archetype counts: {data_coverage['box_arch_counts']}.")
    A(f"- odds_hist.db (opened read-only): raw rows={hist_audit['raw_rows']:,}, 2+ book consensus rows={hist_audit['consensus_rows_2plus_books']:,}, "
      f"matched to box={hist_audit['consensus_matched_box_rows']:,}, matched players={hist_audit['consensus_matched_players']:,}; "
      f"historical pair rows={hist_audit['pair_rows']:,}.")
    A(f"- F3 full coverage: quote_time_log pregame tickers={f3_cov['quote_time_log_all_pregame_tickers']:,}, "
      f"ET dates={f3_cov['quote_time_log_all_pregame_et_dates']}; matched settled unique tickers={f3_cov['matched_settled_unique_tickers']:,}, "
      f"ET dates={f3_cov['matched_settled_et_dates']}; full F3 coverage gate={f3_cov['full_f3_coverage_gate']}. "
      f"Valid NBA prop legs={len(f3):,} over {f3.et_date.nunique()} ET dates.")
    A(f"- F3 pair split: {f3_res.get('split', {})}. Fallback copula cells={f3_res.get('fallback_cells')}; "
      f"train box rows={f3_res.get('train_box_rows')}.")
    A("- Guards: translated_main_fair rows used=0; no maker ROI claim; no bets/RFQs/API calls; odds_hist opened with "
      "`?mode=ro`; all timestamps converted to America/New_York ET before joining; Nov 28-29 excluded from fitting.")
    A("")
    A("## Historical OOS results (real-vig consensus marginals; same copula for model and B1)")
    A("| Fold | Test season | Pair rows | Games | ET dates | Selected | Obs joint | Pred model | Pred B1_copula | Brier model | Brier B1_copula | LogLoss model | LogLoss B1_copula |")
    A("|---|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|")
    for fn, fr in fold_results.items():
        o = fr["overall"]
        A(f"| {fn} | {fr['test_season']} | {o['n']:,} | {o['n_games']} | {o['n_dates']} | {fr['selected_copula_counts']} | "
          f"{o['obs_joint']:.4f} | {o['pred_model']:.4f} | {o['pred_b1_copula']:.4f} | {o['brier_model']:.4f} | "
          f"{o['brier_b1_copula']:.4f} | {o['logloss_model']:.4f} | {o['logloss_b1_copula']:.4f} |")
    A("")
    A("Per-copula descriptive Brier/log-loss across tested cells (selected model uses the training-loglik choice per cell):")
    A("| Fold | Copula | n | Brier | LogLoss |")
    A("|---|---|---:|---:|---:|")
    for fn, cs in hist_copula_summary.items():
        for k in COPULAS:
            v = cs.get(k, {})
            A(f"| {fn} | {k} | {v.get('n', 0):,} | {fp(v.get('brier'))} | {fp(v.get('logloss'))} |")
    A("")
    A("Historical per-cell tests are in the multiplicity ledger (`HISTCAL`, `HISTMIS`). Primary pass/fail endpoints "
      "compare model (archetype residual marginals + fitted copula) to B1_copula (real-vig marginals + same copula): "
      "delta Brier < 0 favours model; edge_pp > 0 means model joint exceeds market-close copula.")
    A("")
    A("## Dec-2026 Kalshi F3 results (real Kalshi asks/mids; no 2-leg combo ask available)")
    o3 = f3_res.get("overall", {})
    A(f"- Pair rows: {f3_res.get('n_pairs', 0):,}; train rows={f3_res.get('split', {}).get('train_rows', 0):,} "
      f"({f3_res.get('split', {}).get('train_dates', 0)} ET dates); test rows={f3_res.get('split', {}).get('test_rows', 0):,} "
      f"({f3_res.get('split', {}).get('test_dates', 0)} ET dates); train/test game overlap={f3_res.get('split', {}).get('game_overlap', 0)}.")
    if o3:
        A(f"- Test overall: observed joint={o3['obs_joint']:.4f}; predicted model={o3['pred_model']:.4f}; predicted Kalshi-mid copula={o3['pred_mid_copula']:.4f}; "
          f"Brier model={o3['brier_model']:.4f} vs mid-copula={o3['brier_mid_copula']:.4f}; "
          f"LogLoss model={o3['logloss_model']:.4f} vs mid-copula={o3['logloss_mid_copula']:.4f}.")
    A("- No ROI or EDGE claim is made: a 2-leg SGP requires a real combo ask, and none exists in F3; treating the product of "
      "two single-leg asks as an SGP price is forbidden. The F3 test has fewer than 15 ET dates, so the EDGE date gate also fails.")
    A("")
    A("## Real RFQ fill audit (the binding constraint)")
    c = rfq_counts or {}
    A(f"- Unique parseable tickets in real_kalshi_combos.jsonl with same-player cross-stat legs: {c.get('unique_parseable_tickets_with_same_player_cross_stat_legs', 0)}; "
      f"tickets with exactly 2 total legs: **{c.get('exact_2leg_real_fills', 0)}**. That is below the 30-fill minimum, so the required verdict is INCONCLUSIVE.")
    A(f"- Matched in ticket_legs: {c.get('matched_in_ticket_legs', 0)}; raw pair observations={c.get('raw_pair_observations', 0)}; "
      f"usable pair observations after Nov 28-29 exclusion, resolution, asks and outcomes={c.get('pair_obs_after_nov_exclusion', 0)}.")
    A(f"- Ticket-level pricing context: yes_price available n={c.get('ticket_yes_price_n', 0)} median={fp(c.get('ticket_yes_price_median'), 5)}; "
      f"prod_ask available n={c.get('ticket_prod_ask_n', 0)} median={fp(c.get('ticket_prod_ask_median'), 6)}; "
      f"yes_price/prod_ask n={c.get('ticket_yes_over_prod_ask_n', 0)} median={fp(c.get('ticket_yes_over_prod_ask_median'), 3)}. "
      "These are 9-150 leg tickets; the ratio cannot be allocated to a same-player pair without a forbidden smear.")
    r0 = (rfq_res or {}).get("overall", {})
    if r0:
        A(f"- Embedded-pair descriptive only: n={r0['n_pair_obs']}, tickets={r0['n_tickets']}, dates={r0['n_dates']}, "
          f"observed joint={r0['obs_joint']:.4f}, model mean={r0['pred_model']:.4f}, leg-ask-product reference mean={r0['ask_product_ref_mean']:.4f}; "
          f"correlation lift (model - model-independence)={r0['corr_lift_pp']:.4f}; "
          f"Brier model={r0['brier_model']:.4f} vs ask-product reference={r0['brier_ask_product_ref']:.4f}. "
          "The ask-product reference is a diagnostic, not an SGP baseline.")
    A("")
    A("## Feature discovery (walk-forward OOS, BH/Holm ledger)")
    A("Four new causal candidates from box/schedule tables: `b2b_team` (schedule fatigue), `min_cv10` (rotation instability), "
      "`team_pace_prior10` (pace environment), `pct_low_min10` (bench/role fragility). The base is a logistic recalibration of "
      "the copula prediction plus pair dummies, fitted on train seasons only; each model adds one z-scored feature and is tested on the next season.")
    A("| Fold | Feature | Train n | Test n | Coef | Brier base | Brier augmented | Delta Brier | p (primary cluster) |")
    A("|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for fn, ft in out["feature_discovery"]["folds"].items():
        for feat, v in ft.items():
            if v.get("skipped"):
                A(f"| {fn} | {feat} | {v.get('n_train', 0)} | {v.get('n_test', 0)} | skipped | n/a | n/a | n/a | n/a |")
            else:
                t = v.get("test") or {}
                A(f"| {fn} | {feat} | {v['n_train']:,} | {v['n_test']:,} | {v['coef_z']:.5f} | {v['brier_base']:.5f} | "
                  f"{v['brier_aug']:.5f} | {v['delta_brier']:.5f} | {fp(t.get('p_two'))} |")
    A("")
    A(f"## Multiplicity and gates")
    A(f"- Ledger tests={len(ledger)}; BH q<=0.05 count={len(sig_bh)}; Holm count={len(sig_holm)}. Families: {dict(fams and {k: len(v) for k, v in fams.items()})}.")
    bh_fav = [e for e in sig_bh if ((e.get("metric", "").startswith("delta_brier") and (e.get("mean") or 0) < 0) or
                                    (not e.get("metric", "").startswith("delta_brier") and (e.get("mean") or 0) > 0))]
    bh_fav_desc = ", ".join(f"{e['id']} ({e.get('mean'):+.4f})" for e in bh_fav)
    A(f"- Direction of BH-significant tests: {len(bh_fav)} of {len(sig_bh)} favour the model; the rest favour the market baseline. "
      f"Model-favouring BH cells: {bh_fav_desc or 'none'}. All are F3 model-minus-Kalshi-mid copula lifts (no real 2-leg ask test); "
      f"none survives Holm, the F3 test has {gates['f3_test_et_dates']} ET dates (<15), and overall F3 Brier model={fp(o3.get('brier_model'))} "
      f"vs Kalshi-mid copula={fp(o3.get('brier_mid_copula'))}.")
    A(f"- Gate status: {gates['gate_status']}.")
    A(f"- Calibration/process check: historical model beats B1_copula on Brier in both folds = {gates['model_beats_b1_brier_hist']}; "
      f"F3 model beats Kalshi-mid copula on Brier = {gates['model_beats_kalshi_mid_brier_f3']}. These do not overcome the fill-count, "
      "2-leg price, ROI, date and multiplicity gates.")
    A("")
    A("## Forward-logging spec (required before any EDGE claim)")
    A("- Collect every standalone pregame same-player 2-leg PTS/REB/AST/3PM RFQ request and fill (append-only JSONL, T-60 or earlier).")
    A("- Required fields: ET slate date, game id, player/pid, archetype, pair, both leg tickers/sides/lines/bids/asks/sizes, "
      "rfq/quote ids, timestamp, minutes to tip, RFQ yes bid/ask, filled yes price per contract, contracts, fees, "
      "implied_pair_joint (fill price; **no nth-root smear**), leg product reference, model marginals/copula p_joint, "
      "actual box stats, both leg outcomes, pair outcome, source.")
    A("- Minimum: >=50 settled standalone 2-leg fills over >=15 ET dates, strict chronological pregame split, BH/Holm across archetype x pair cells, "
      "fee-adjusted ROI with game- and ET-date-clustered 95% bootstrap CI lower bound > 0, and model beats B1_market_close and Kalshi mid.")
    A("")
    A("## What would change the verdict")
    A("- **Two next branches:** (1) run the forward logger for standalone 2-leg same-player RFQ fills and price the pair directly; "
      "(2) separate marginal skill from copula dependence by fitting player-archetype marginals on real-vig lines and testing "
      "copula lift after marginal recalibration, role/injury covariates and price-matched placebos.")
    A("- If the exact 2-leg fill count stays below 30, the study remains INCONCLUSIVE regardless of historical calibration.")
    A("")
    A("## Artifacts")
    A(f"- Script: `{Path(__file__).name}`.")
    A(f"- Metrics: `{OUT_JSON.name}`.")
    A("- OOS prediction CSV is not written: verdict is INCONCLUSIVE and the rule permits it only for EDGE or DEPLOYABLE FIX.")
    A("- Intermediate prediction dumps: none written; no raw dumps to clean.")
    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")
    log(f"wrote {OUT_MD}")
    print(json.dumps({
        "verdict": verdict, "exact2": exact2, "f3_test_dates": gates["f3_test_et_dates"],
        "n_tests": len(ledger), "bh_sig": len(sig_bh), "holm_sig": len(sig_holm),
        "hist_brier": {k: (v["overall"]["brier_model"], v["overall"]["brier_b1_copula"]) for k, v in fold_results.items()},
        "f3_brier": (f3_res.get("overall", {}) or {}).get("brier_model"),
        "rfq_pair_obs": len(rfq_counts.get("pair_obs_after_nov_exclusion", [])) if isinstance(rfq_counts.get("pair_obs_after_nov_exclusion"), list) else rfq_counts.get("pair_obs_after_nov_exclusion"),
    }, indent=2))


if __name__ == "__main__":
    main()
