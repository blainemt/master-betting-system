#!/usr/bin/env python3
"""FBQ-346: Hidden Lock Detector #3 - Confirmed Goalie, Starting Lineup &
Late Rest-Status Shocks in 35-65c Legs.

Research only.  Read-only inputs:
  - research/freebuff_runs/fs_nhl_dataset.parquet
  - research/freebuff_runs/fs_nhl_contracts_features.parquet
  - research/freebuff_runs/fs_nba_base.parquet
  - research/freebuff_runs/fs_nfl_dataset.parquet
  - research/freebuff_runs/fs_nfl_contracts_features.parquet
  - research/freebuff_runs/injury_official_events.csv
  - research/freebuff_runs/injury_espn_events.csv
  - data/odds_hist.db (?mode=ro ONLY)
  - data/real_kalshi_combos.jsonl (read-only; coverage audit)
  - derived: research/nhl/near_tip/*.json (verified pre-tip goalie rows),
    research/nhl/goalie_features_cache/team_goalie_flags.pkl,
    research/model_continuous/quote_time_log/log/snap_*.parquet (Dec-2026
    real Kalshi asks with bid/ask spread),
    data/raw/nhl_box/*.json, data/raw/nba_v2/box/*.json,
    research/nhl/goalie_features_cache/nhl_games.pkl (outcomes).

No writes outside research/freebuff_runs/.  No bets, no APIs, no secrets,
no live processes, no git push.
"""
from __future__ import annotations

import glob
import json
import math
import os
import pickle
import re
import sqlite3
import time
import warnings
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd
from scipy.optimize import minimize

warnings.filterwarnings("ignore")

ROOT = "/workspace/master-betting"
HERE = ROOT + "/research/freebuff_runs"
ODDS_URI = f"file:{ROOT}/data/odds_hist.db?mode=ro"
OUT_JSON = HERE + "/fbq346_hidden_lock_goalie_lineup_shocks.json"
OUT_MD = HERE + "/fbq346_hidden_lock_goalie_lineup_shocks.md"
MASTER = HERE + "/MASTER_FINDINGS.md"
SEED = 3462026
B_BOOT = 1000
BAND = (0.35, 0.65)
SPREAD_MAX = 0.05
SPREAD_SENS = 0.06
BAD_MD = {"11-28", "11-29"}
MIN_CELL_N = 5
T0 = time.time()


def log(*a):
    print("[%7.1fs]" % (time.time() - T0), *a, flush=True)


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


def pt(s):
    if s is None:
        return pd.NaT
    try:
        return pd.to_datetime(s, utc=True)
    except Exception:
        return pd.NaT


def norm(s):
    s = str(s or "").lower()
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv)\b", "", s)
    return " ".join(s.split())


def sigmoid(z):
    z = np.clip(np.asarray(z, float), -30.0, 30.0)
    return 1.0 / (1.0 + np.exp(-z))


def logit(p, eps=1e-6):
    p = np.clip(np.asarray(p, float), eps, 1.0 - eps)
    return np.log(p / (1.0 - p))


def fee_vec(ask, rate):
    ask = np.clip(np.asarray(ask, float), 0.0, 1.0)
    return np.ceil(rate * ask * (1.0 - ask) * 100.0 - 1e-12) / 100.0


# ---------------------------------------------------------------------------
# Cluster bootstrap (vectorized, game & date clusters separately)
# ---------------------------------------------------------------------------
def cluster_boot_metrics(y, ask, mp, clusters, fee_t, fee_m, fair=None, B=B_BOOT, seed=SEED):
    y = np.asarray(y, float)
    ask = np.asarray(ask, float)
    mp = np.asarray(mp, float)
    n = len(y)
    if n == 0:
        return None
    cl = np.asarray(clusters).astype(str)
    _, inv = np.unique(cl, return_inverse=True)
    K = int(inv.max()) + 1
    pnl_t = y - ask - fee_t
    cost_t = ask + fee_t
    pnl_m = y - ask - fee_m
    cost_m = ask + fee_m
    edge_a = y - ask
    edge_m = y - np.nan_to_num(mp, nan=0.5)
    brier_m = (y - np.nan_to_num(mp, nan=0.5)) ** 2
    brier_a = (y - ask) ** 2
    if fair is not None:
        fair = np.asarray(fair, float)
        brier_f = (y - np.nan_to_num(fair, nan=0.5)) ** 2
        dbrier = brier_m - brier_f
    else:
        dbrier = brier_m - brier_a
    c_n = np.bincount(inv, minlength=K).astype(float)
    c_y = np.bincount(inv, weights=y, minlength=K)
    c_ask = np.bincount(inv, weights=ask, minlength=K)
    c_pt = np.bincount(inv, weights=pnl_t, minlength=K)
    c_ct = np.bincount(inv, weights=cost_t, minlength=K)
    c_pm = np.bincount(inv, weights=pnl_m, minlength=K)
    c_cm = np.bincount(inv, weights=cost_m, minlength=K)
    c_ea = np.bincount(inv, weights=edge_a, minlength=K)
    c_em = np.bincount(inv, weights=edge_m, minlength=K)
    c_db = np.bincount(inv, weights=dbrier, minlength=K)
    c_bm = np.bincount(inv, weights=brier_m, minlength=K)
    c_ba = np.bincount(inv, weights=brier_a, minlength=K)

    def point(a, b):
        return float(a.sum() / b.sum()) if b.sum() > 0 else 0.0

    pt_roi_t = point(c_pt, c_ct)
    pt_roi_m = point(c_pm, c_cm)
    pt_edge_a = float(c_ea.sum() / n)
    pt_edge_m = float(c_em.sum() / n)
    pt_db = float(c_db.sum() / n)
    if K < 2:
        return dict(
            K=K, n=n,
            roi_t=pt_roi_t, roi_t_ci=[pt_roi_t, pt_roi_t], p_roi_t=0.5,
            roi_m=pt_roi_m, roi_m_ci=[pt_roi_m, pt_roi_m],
            edge_a=pt_edge_a, edge_a_ci=[pt_edge_a, pt_edge_a], p_edge_a=0.5,
            edge_m=pt_edge_m, edge_m_ci=[pt_edge_m, pt_edge_m],
            dbrier=pt_db, dbrier_ci=[pt_db, pt_db], p_dbrier=0.5,
        )
    rng = np.random.default_rng(seed)
    W = rng.multinomial(K, np.full(K, 1.0 / K), size=B).astype(float)
    bn = W @ c_n
    by = W @ c_y
    bask = W @ c_ask
    bpt = W @ c_pt
    bct = W @ c_ct
    bpm = W @ c_pm
    bcm = W @ c_cm
    bea = W @ c_ea
    bem = W @ c_em
    bdb = W @ c_db
    bbm = W @ c_bm
    bba = W @ c_ba
    bn = np.maximum(bn, 1.0)
    roit = np.where(bct > 0, bpt / bct, 0.0)
    roim = np.where(bcm > 0, bpm / bcm, 0.0)
    ea = bea / bn
    em = bem / bn
    db = bdb / bn

    def ci(v):
        return [float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))]

    def p_pos(v):
        return float((1 + np.sum(v <= 0.0)) / (B + 1))

    def p_neg(v):
        return float((1 + np.sum(v >= 0.0)) / (B + 1))

    return dict(
        K=K, n=n,
        roi_t=pt_roi_t, roi_t_ci=ci(roit), p_roi_t=p_pos(roit),
        roi_m=pt_roi_m, roi_m_ci=ci(roim),
        edge_a=pt_edge_a, edge_a_ci=ci(ea), p_edge_a=p_pos(ea),
        edge_m=pt_edge_m, edge_m_ci=ci(em),
        dbrier=pt_db, dbrier_ci=ci(db), p_dbrier=p_neg(db),
    )


def eval_cell(df, name, meta=None, fair_col="fair_over_side", seed=SEED):
    meta = meta or {}
    if df is None or len(df) == 0:
        return dict(cell=name, n=0, **meta)
    d = df.copy()
    n = len(d)
    y = d["outcome"].astype(float).values
    ask = d["ask"].astype(float).values
    mp = d["model_p"].astype(float).values
    fair = d[fair_col].astype(float).values if fair_col in d.columns else None
    ft = fee_vec(ask, 0.07)
    fm = fee_vec(ask, 0.0175)
    pnl_t = y - ask - ft
    cost_t = ask + ft
    pnl_m = y - ask - fm
    cost_m = ask + fm

    game = d["game_key"].astype(str).values if "game_key" in d.columns else d["gid"].astype(str).values
    date = d["date"].astype(str).values if "date" in d.columns else d["gid"].astype(str).values

    gb = cluster_boot_metrics(y, ask, mp, game, ft, fm, fair=fair, B=B_BOOT, seed=seed)
    db = cluster_boot_metrics(y, ask, mp, date, ft, fm, fair=fair, B=B_BOOT, seed=seed + 1)

    rec = dict(
        cell=name, **meta,
        n=int(n),
        n_games=int(gb["K"]),
        n_dates=int(db["K"]),
        mean_ask=float(ask.mean()),
        mean_model_p=float(np.nanmean(mp)),
        realized_hit_rate=float(y.mean()),
        realized_minus_ask_pp=float(100.0 * (y - ask).mean()),
        realized_minus_model_pp=float(100.0 * (y - np.nan_to_num(mp, nan=0.5)).mean()),
        legs_per_day=float(n / max(db["K"], 1)),
        roi_taker=float(pnl_t.sum() / cost_t.sum()) if cost_t.sum() > 0 else 0.0,
        roi_maker=float(pnl_m.sum() / cost_m.sum()) if cost_m.sum() > 0 else 0.0,
        roi_taker_game_ci95=gb["roi_t_ci"],
        roi_taker_date_ci95=db["roi_t_ci"],
        roi_maker_game_ci95=gb["roi_m_ci"],
        roi_maker_date_ci95=db["roi_m_ci"],
        edge_ask_game_ci95=gb["edge_a_ci"],
        edge_ask_date_ci95=db["edge_a_ci"],
        edge_model_date_ci95=db["edge_m_ci"],
        brier_model=float(((y - np.nan_to_num(mp, nan=0.5)) ** 2).mean()),
        brier_ask=float(((y - ask) ** 2).mean()),
        dbrier_model_vs_ask=float((((y - np.nan_to_num(mp, nan=0.5)) ** 2).mean()) - (((y - ask) ** 2).mean())),
        dbrier_model_vs_fair=gb["dbrier"],
        dbrier_model_vs_fair_game_ci95=gb["dbrier_ci"],
        dbrier_model_vs_fair_date_ci95=db["dbrier_ci"],
        p_roi_taker_date=db["p_roi_t"],
        p_roi_taker_game=gb["p_roi_t"],
        p_edge_ask_date=db["p_edge_a"],
        p_edge_ask_game=gb["p_edge_a"],
        p_dbrier_date=db["p_dbrier"],
    )
    if "volume" in d.columns and d["volume"].notna().any():
        rec["volume_mean"] = float(pd.to_numeric(d["volume"], errors="coerce").mean())
        rec["volume_sum_per_day"] = float(pd.to_numeric(d["volume"], errors="coerce").sum() / max(db["K"], 1))
    for c in ["early_ask", "clv_mid", "early_edge_ask"]:
        if c in d.columns:
            rec["mean_" + c] = float(pd.to_numeric(d[c], errors="coerce").mean())
    if "clv_mid" in d.columns:
        rec["mean_clv_pp"] = float(100.0 * pd.to_numeric(d["clv_mid"], errors="coerce").mean())
    return rec


def bh_holm(pvals):
    p = np.asarray(pvals, float)
    m = len(p)
    q = np.full(m, np.nan)
    ho = np.full(m, np.nan)
    ok = np.isfinite(p)
    k = int(ok.sum())
    if k == 0:
        return q, ho
    pv = p[ok]
    order = np.argsort(pv)
    ranked = pv[order] * k / np.arange(1, k + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    ranked = np.minimum(ranked, 1.0)
    out = np.empty(k)
    out[order] = ranked
    q[ok] = out
    vals = pv[order] * (k - np.arange(k))
    vals = np.maximum.accumulate(vals)
    vals = np.minimum(vals, 1.0)
    o2 = np.empty(k)
    o2[order] = vals
    ho[ok] = o2
    return q, ho


# ---------------------------------------------------------------------------
# Logistic model (L2, standardized features, logit-fair anchor)
# ---------------------------------------------------------------------------
def fit_logit_l2(X, y, l2=50.0):
    n, d = X.shape
    Xa = np.column_stack([np.ones(n), X])

    def obj(w):
        z = Xa @ w
        p = sigmoid(z)
        loss = -np.mean(y * np.log(np.clip(p, 1e-9, 1.0)) + (1.0 - y) * np.log(np.clip(1.0 - p, 1e-9, 1.0)))
        g = (Xa.T @ (p - y)) / n
        if d > 0:
            loss += 0.5 * (l2 / n) * np.sum(w[1:] ** 2)
            g[1:] += (l2 / n) * w[1:]
        return loss, g

    w0 = np.zeros(d + 1)
    if d >= 1:
        w0[1] = 1.0
    res = minimize(obj, w0, jac=True, method="L-BFGS-B", options={"maxiter": 300})
    return res.x


def prep_X(df, feats, stats):
    X = np.zeros((len(df), len(feats)), float)
    for j, c in enumerate(feats):
        v = pd.to_numeric(df[c], errors="coerce").values if c in df.columns else np.zeros(len(df))
        v = np.where(np.isfinite(v), v, stats["med"][j])
        if stats["std"][j] > 1e-9:
            v = (v - stats["mean"][j]) / stats["std"][j]
        X[:, j] = v
    return X


# ---------------------------------------------------------------------------
# 1) Verified pre-tip goalie-confirmation coverage (strict timestamp guard)
# ---------------------------------------------------------------------------
def load_verified_goalie_rows():
    rows = []
    files = sorted(glob.glob(ROOT + "/research/nhl/near_tip/nhl_near_tip_*.json")) + [
        ROOT + "/research/nhl/pregame_2026-12-17/sidecar_nhl_near_tip_2026-12-17_1157.json"
    ]
    for f in files:
        try:
            d = json.load(open(f))
        except Exception:
            continue
        for gid, g in d.get("games", {}).items():
            st = pt(g.get("start_time_utc"))
            snap = pt(g.get("snapshot_pt"))
            for side in ["away_goalie", "home_goalie"]:
                gl = g.get(side) or {}
                if gl.get("status") == "CONFIRMED":
                    upd = pt(gl.get("status_updated_utc"))
                    # strict guard: captured_at (snapshot_pt) < start - 5min
                    if pd.notna(snap) and pd.notna(st) and snap < st - timedelta(minutes=5) \
                            and (pd.isna(upd) or upd < st - timedelta(minutes=5)):
                        rows.append(dict(
                            src=f.split("/")[-1], gid=str(gid), side=side,
                            team=(g.get("away") if side == "away_goalie" else g.get("home")),
                            away=g.get("away"), home=g.get("home"), name=gl.get("name"),
                            start_utc=st, captured_at=snap, status_updated_utc=upd,
                            status=gl.get("status")))
    # Dec 9 DFO archived HTML snapshot (capture 15:39 PT = 23:39Z, pre-tip)
    f = ROOT + "/research/nhl/pregame_2026-12-09/dfo_1209_1539.html"
    if os.path.exists(f):
        cap_utc = pt("2026-12-09T23:39:00Z")
        h = open(f, errors="ignore").read()
        m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', h, re.S)
        if m:
            dd = json.loads(m.group(1))["props"]["pageProps"]["data"]
            for g in dd:
                st = pt(g.get("dateGmt"))
                if pd.isna(st) or cap_utc >= st - timedelta(minutes=5):
                    continue
                nm_map9 = {"Detroit Red Wings": "DET", "New Jersey Devils": "NJD",
                           "Toronto Maple Leafs": "TOR", "Dallas Stars": "DAL",
                           "San Jose Sharks": "SJS", "Los Angeles Kings": "LAK"}
                syn_gid = "DFO_" + st.strftime("%Y%m%d%H%M") + "_" + str(nm_map9.get(g.get("awayTeamName"), g.get("awayTeamName"))) + "_" + str(nm_map9.get(g.get("homeTeamName"), g.get("homeTeamName")))
                for side, nk, gk, tk in [
                    ("away_goalie", "awayNewsStrengthName", "awayGoalieName", "awayTeamName"),
                    ("home_goalie", "homeNewsStrengthName", "homeGoalieName", "homeTeamName"),
                ]:
                    if str(g.get(nk, "")).lower() == "confirmed":
                        rows.append(dict(
                            src="dfo_1209_1539.html", gid=syn_gid, side=side,
                            team=nm_map9.get(g.get(tk), g.get(tk)),
                            away=nm_map9.get(g.get("awayTeamName"), g.get("awayTeamName")),
                            home=nm_map9.get(g.get("homeTeamName"), g.get("homeTeamName")),
                            name=g.get(gk), start_utc=st, captured_at=cap_utc,
                            status_updated_utc=pt(g.get("awayNewsCreatedAt" if side == "away_goalie" else "homeNewsCreatedAt")),
                            status="CONFIRMED"))
    df = pd.DataFrame(rows)
    if len(df) == 0:
        return df
    df["key_sig"] = df["gid"].fillna(df["start_utc"].astype(str) + df["side"]) + "|" + df["side"]
    df = df.sort_values("captured_at").drop_duplicates("key_sig", keep="first").reset_index(drop=True)
    return df


# ---------------------------------------------------------------------------
# 2) Historical panels
# ---------------------------------------------------------------------------
def load_historical_panels():
    panels = {}
    # ---- NHL ----
    log("loading NHL contracts + dataset + goalie flags...")
    nhl = pd.read_parquet(HERE + "/fs_nhl_contracts_features.parquet")
    ds = pd.read_parquet(HERE + "/fs_nhl_dataset.parquet",
                         columns=["gid", "pid", "team", "opp", "date", "home", "start_dt"])
    ds = ds.drop_duplicates(["gid", "pid"])
    nhl = nhl.merge(ds[["gid", "pid", "team", "opp"]], on=["gid", "pid"], how="left")
    tg = pickle.load(open(ROOT + "/research/nhl/goalie_features_cache/team_goalie_flags.pkl", "rb"))
    tg["gameId"] = tg["gameId"].astype(str)
    tg = tg[["gameId", "team", "g_q", "opp_g_q", "start_share", "opp_start_share"]].copy()
    nhl["gid"] = nhl["gid"].astype(str)
    nhl = nhl.merge(tg, left_on=["gid", "team"], right_on=["gameId", "team"], how="left")
    nhl["date"] = pd.to_datetime(nhl["date"]).dt.normalize()
    nhl = nhl[~nhl["date"].dt.strftime("%m-%d").isin(BAD_MD)].copy()
    nhl["season"] = nhl["season"].astype(str)
    nhl["over"] = pd.to_numeric(nhl["y"], errors="coerce").fillna(0).astype(int)
    nhl["ask_over"] = 1.0 / pd.to_numeric(nhl["over_decimal"], errors="coerce")
    nhl["ask_under"] = 1.0 / pd.to_numeric(nhl["under_decimal"], errors="coerce")
    nhl["fair_over"] = nhl["ask_over"] / (nhl["ask_over"] + nhl["ask_under"])
    for c in ["backup", "opp_backup", "goalie_b2b", "opp_goalie_b2b", "g_workload", "opp_g_workload",
              "b2b", "three_in_four", "opp_b2b", "opp_three_in_four", "pos_D", "toi_prior",
              "pp_share_prior", "toi_trend", "pp_share_trend", "g_q", "opp_g_q"]:
        if c in nhl.columns:
            nhl[c] = pd.to_numeric(nhl[c], errors="coerce")
    for c in ["backup", "opp_backup", "goalie_b2b", "opp_goalie_b2b", "b2b", "three_in_four",
              "opp_b2b", "opp_three_in_four", "pos_D"]:
        nhl[c] = nhl[c].fillna(0.0)
    nhl["trig_opp_backup"] = nhl["opp_backup"] >= 1
    nhl["trig_own_backup"] = nhl["backup"] >= 1
    nhl["trig_opp_backup_weak"] = (nhl["opp_backup"] >= 1) & (nhl["opp_g_q"].fillna(0) <= -0.005)
    nhl["trig_opp_goalie_b2b"] = nhl["opp_goalie_b2b"] >= 1
    nhl["trig_any_goalie"] = (nhl["trig_opp_backup"] | nhl["trig_own_backup"] |
                              nhl["trig_opp_goalie_b2b"] | (nhl["goalie_b2b"] >= 1))
    nhl["sport"] = "NHL"
    nhl["event_date"] = nhl["date"].astype(str)
    panels["NHL"] = nhl
    log("NHL rows", len(nhl), "seasons", nhl.season.value_counts().sort_index().to_dict(),
        "games", nhl.gid.nunique())

    # ---- NBA ----
    log("loading NBA base...")
    nba = pd.read_parquet(HERE + "/fs_nba_base.parquet")
    nba["date"] = pd.to_datetime(nba["date_et"]).dt.normalize()
    nba = nba[~nba["date"].dt.strftime("%m-%d").isin(BAD_MD)].copy()
    nba["season"] = nba["season"].astype(str)
    nba["ask_over"] = pd.to_numeric(nba["po"], errors="coerce")
    nba["ask_under"] = pd.to_numeric(nba["pu"], errors="coerce")
    nba["fair_over"] = nba["ask_over"] / (nba["ask_over"] + nba["ask_under"])
    nba["over"] = (pd.to_numeric(nba["actual"], errors="coerce") > pd.to_numeric(nba["line"], errors="coerce")).astype(int)
    nba = nba[pd.to_numeric(nba["actual"], errors="coerce") != pd.to_numeric(nba["line"], errors="coerce")].copy()
    nba["trig_b2b"] = pd.to_numeric(nba["b2b"], errors="coerce").fillna(0) >= 1
    nba["trig_three_in_four"] = pd.to_numeric(nba["three_in_four"], errors="coerce").fillna(0) >= 1
    nba["trig_rest_adv_ge2"] = pd.to_numeric(nba["rest_adv"], errors="coerce").fillna(0) >= 2
    nba["trig_opp_b2b"] = pd.to_numeric(nba["opp_b2b"], errors="coerce").fillna(0) >= 1
    nba["sport"] = "NBA"
    nba["event_date"] = nba["date"].astype(str)
    panels["NBA"] = nba
    log("NBA rows", len(nba), "seasons", nba.season.value_counts().sort_index().to_dict(),
        "games", nba.gid.nunique())

    # ---- NFL ----
    log("loading NFL contracts...")
    nfl = pd.read_parquet(HERE + "/fs_nfl_contracts_features.parquet")
    nfl["date"] = pd.to_datetime(nfl["date"]).dt.normalize()
    nfl = nfl[~nfl["date"].dt.strftime("%m-%d").isin(BAD_MD)].copy()
    nfl["season"] = nfl["season"].astype(str)
    nfl["ask_over"] = 1.0 / pd.to_numeric(nfl["over_decimal"], errors="coerce")
    nfl["ask_under"] = 1.0 / pd.to_numeric(nfl["under_decimal"], errors="coerce")
    nfl["fair_over"] = nfl["ask_over"] / (nfl["ask_over"] + nfl["ask_under"])
    nfl["over"] = pd.to_numeric(nfl["y"], errors="coerce").fillna(0).astype(int)
    nfl["trig_short_week"] = pd.to_numeric(nfl["short_week"], errors="coerce").fillna(0) >= 1
    nfl["trig_long_rest"] = pd.to_numeric(nfl["long_rest"], errors="coerce").fillna(0) >= 1
    nfl["sport"] = "NFL"
    nfl["event_date"] = nfl["date"].astype(str)
    panels["NFL"] = nfl
    log("NFL rows", len(nfl), "seasons", nfl.season.value_counts().sort_index().to_dict(),
        "games", nfl.gid.nunique())
    return panels


def build_odds_hist_early_close(panels):
    """Read-only odds_hist early vs close for matched prop rows (sharp-ish books)."""
    log("querying odds_hist (RO) early vs close for matched props...")
    con = sqlite3.connect(ODDS_URI, uri=True)
    rows = []
    spmap = {"NHL": "icehockey_nhl", "NBA": "basketball_nba", "NFL": "americanfootball_nfl"}
    for sport, sk in spmap.items():
        evs = set(panels[sport]["event_id"].astype(str).unique())
        q = ("select sport,event_id,player,market,line,snapshot_ts,book,over_price,under_price "
             "from prop_lines where sport=? and book in ('betonlineag','fanduel')")
        df = pd.read_sql(q, con, params=(sk,))
        df = df[df.event_id.astype(str).isin(evs)].copy()
        if len(df) == 0:
            continue
        df["snapshot_ts"] = pd.to_datetime(df["snapshot_ts"], utc=True)
        op = pd.to_numeric(df["over_price"], errors="coerce").values
        up = pd.to_numeric(df["under_price"], errors="coerce").values
        imp_o = np.where(op < 0, -op / (-op + 100.0), 100.0 / (op + 100.0))
        imp_u = np.where(up < 0, -up / (-up + 100.0), 100.0 / (up + 100.0))
        nov = imp_o / (imp_o + imp_u)
        df["novig_over"] = nov
        df["imp_over"] = imp_o
        df["imp_under"] = imp_u
        # consensus across books per snapshot
        g = df.groupby(["event_id", "player", "market", "line", "snapshot_ts"], as_index=False).agg(
            novig_over=("novig_over", "mean"), imp_over=("imp_over", "mean"),
            imp_under=("imp_under", "mean"))
        g = g.sort_values("snapshot_ts")
        out = []
        for (ev, pl, mk, ln), grp in g.groupby(["event_id", "player", "market", "line"], sort=False):
            if len(grp) == 0:
                continue
            e = grp.iloc[0]
            c = grp.iloc[-1]
            out.append(dict(
                sport=sport, event_id=ev, player=pl, market=mk, line=ln,
                n_snap=int(len(grp)),
                early_novig_over=float(e["novig_over"]),
                close_novig_over=float(c["novig_over"]),
                early_imp_over=float(e["imp_over"]),
                early_imp_under=float(e["imp_under"]),
                close_imp_over=float(c["imp_over"]),
                close_imp_under=float(c["imp_under"]),
            ))
        rows.extend(out)
    con.close()
    oc = pd.DataFrame(rows)
    log("odds_hist matched prop-line groups", len(oc))
    return oc


# ---------------------------------------------------------------------------
# 3) Historical walk-forward evaluation
# ---------------------------------------------------------------------------
def prepare_sport_side_rows(df, sport):
    over = df.copy()
    over["side"] = "over"
    over["ask"] = over["ask_over"]
    over["fair_over_side"] = over["fair_over"]
    over["outcome"] = over["over"].astype(float)
    under = df.copy()
    under["side"] = "under"
    under["ask"] = under["ask_under"]
    under["fair_over_side"] = 1.0 - under["fair_over"]
    under["outcome"] = 1.0 - under["over"].astype(float)
    return pd.concat([over, under], ignore_index=True)


def add_odds_hist_clv(sides, oc):
    if oc is None or len(oc) == 0:
        return sides
    s = sides.merge(
        oc, on=["sport", "event_id", "player", "market", "line"], how="left")
    is_over = (s["side"] == "over").values
    # side-signed early/close implied ask and no-vig
    s["early_ask"] = np.where(is_over, s["early_imp_over"], s["early_imp_under"])
    s["early_fair"] = np.where(is_over, s["early_novig_over"], 1.0 - s["early_novig_over"])
    s["close_fair_oh"] = np.where(is_over, s["close_novig_over"], 1.0 - s["close_novig_over"])
    s["clv_mid"] = s["close_fair_oh"] - s["early_fair"]
    s["early_edge_ask"] = s["outcome"] - s["early_ask"]
    s.loc[s["early_ask"].isna(), ["early_ask", "early_fair", "close_fair_oh", "clv_mid", "early_edge_ask"]] = np.nan
    return s


def run_historical(panels, oc):
    res = {"folds": {}, "cells": []}
    fold_defs = {
        "NHL": [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26"),
                ("F3", ["2023-24", "2024-25", "2025-26"], "2026-27")],
        "NBA": [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")],
        "NFL": [("F1", ["2023"], "2024"), ("F2", ["2023", "2024"], "2025")],
    }
    trig_cols = {
        "NHL": ["trig_opp_backup", "trig_own_backup", "trig_opp_backup_weak",
                "trig_opp_goalie_b2b", "trig_any_goalie"],
        "NBA": ["trig_b2b", "trig_three_in_four", "trig_rest_adv_ge2", "trig_opp_b2b"],
        "NFL": ["trig_short_week", "trig_long_rest"],
    }
    feats_map = {
        "NHL": ["logit_fair", "line", "backup", "opp_backup", "goalie_b2b", "opp_goalie_b2b",
                "g_workload", "opp_g_workload", "g_q", "opp_g_q", "b2b", "three_in_four",
                "opp_b2b", "opp_three_in_four", "pos_D", "toi_prior", "pp_share_prior",
                "toi_trend", "pp_share_trend"],
        "NBA": ["logit_fair", "line", "b2b", "three_in_four", "four_in_six", "five_in_eight",
                "rest_days", "opp_b2b", "rest_adv", "travel_miles", "tz_shift", "home"],
        "NFL": ["logit_fair", "line", "short_week", "long_rest", "team_rest", "player_rest_days",
                "spread_line", "total_line", "week"],
    }
    frozen = {}
    for sport in ["NHL", "NBA", "NFL"]:
        df = panels[sport].copy()
        stat_col = "stat" if "stat" in df.columns else "market"
        dum = pd.get_dummies(df[stat_col].astype(str), prefix="stat")
        for c in dum.columns:
            df[c] = dum[c].astype(float)
        stat_cols = list(dum.columns)
        feats = [c for c in feats_map[sport] if c in df.columns] + stat_cols
        df["logit_fair"] = logit(df["fair_over"].values)
        for c in feats:
            df[c] = pd.to_numeric(df[c], errors="coerce")
        df["gid"] = df["gid"].astype(str)
        for fname, tr_seasons, te_season in fold_defs[sport]:
            tr = df[df["season"].isin(tr_seasons)].copy()
            te = df[df["season"] == te_season].copy()
            if len(te) == 0:
                log("skip empty fold", sport, fname)
                continue
            overlap = set(tr["gid"]) & set(te["gid"])
            assert len(overlap) == 0, f"{sport} {fname} gid overlap {len(overlap)}"
            # scaler from train
            stats = {"mean": [], "std": [], "med": []}
            for c in feats:
                v = pd.to_numeric(tr[c], errors="coerce").values
                v = v[np.isfinite(v)]
                med = float(np.median(v)) if len(v) else 0.0
                vv = pd.to_numeric(tr[c], errors="coerce").fillna(med).values
                stats["mean"].append(float(np.mean(vv)))
                stats["std"].append(max(float(np.std(vv)), 1e-9))
                stats["med"].append(med)
            Xtr = prep_X(tr, feats, stats)
            ytr = tr["over"].astype(float).values
            w = fit_logit_l2(Xtr, ytr, l2=50.0)
            Xte = prep_X(te, feats, stats)
            z = np.column_stack([np.ones(len(Xte)), Xte]) @ w
            p_over = sigmoid(z)
            te["model_p_over"] = p_over
            # unstandardized betas for shock features (for frozen forward use)
            coef = {c: float(w[1 + j] / max(stats["std"][j], 1e-9)) for j, c in enumerate(feats)}
            if fname == "F2":
                frozen[sport] = coef
            # expand sides
            sides = prepare_sport_side_rows(te, sport)
            sides["model_p"] = np.where(sides["side"] == "over", p_over, 1.0 - p_over)[:len(sides)] if False else 0.0
            # set model_p by side properly
            sides = sides.reset_index(drop=True)
            over_mask = (sides["side"] == "over").values
            # p_over was aligned to te row order; concat preserved over then under blocks
            sides["model_p"] = np.concatenate([p_over, 1.0 - p_over])
            sides["sport"] = sport
            sides["fold"] = fname
            sides["gid"] = sides["gid"].astype(str)
            sides["game_key"] = sides["gid"]
            sides["date"] = sides["date"].astype(str)
            sides = sides[(sides["ask"] >= BAND[0]) & (sides["ask"] <= BAND[1])].copy()
            sides = add_odds_hist_clv(sides, oc)
            log(f"  {sport} {fname} band side rows {len(sides)} games {sides.gid.nunique()} dates {sides.date.nunique()}")
            res["folds"][f"{sport}_{fname}"] = dict(
                sport=sport, fold=fname, train_seasons=tr_seasons, test_season=te_season,
                gid_overlap=int(len(overlap)), n_band_side_rows=int(len(sides)),
                n_games=int(sides.gid.nunique()), n_dates=int(sides.date.nunique()),
                early_close_match_rate=float(sides["early_ask"].notna().mean()) if "early_ask" in sides.columns else 0.0,
                mean_ask=float(sides["ask"].mean()) if len(sides) else None,
                mean_model_p=float(sides["model_p"].mean()) if len(sides) else None,
                hit=float(sides["outcome"].mean()) if len(sides) else None,
                realized_minus_ask_pp=float(100 * (sides["outcome"] - sides["ask"]).mean()) if len(sides) else None,
                realized_minus_model_pp=float(100 * (sides["outcome"] - sides["model_p"]).mean()) if len(sides) else None,
                frozen_shock_beta={k: coef.get(k) for k in ["opp_backup", "backup", "opp_goalie_b2b",
                                                             "goalie_b2b", "opp_g_q", "g_q"]},
            )
            for t in trig_cols[sport]:
                sub = sides[sides[t].fillna(False)]
                cell_name = f"HIST_{sport}_{fname}_{t}"
                rec = eval_cell(sub, cell_name, meta=dict(
                    group="historical", sport=sport, fold=fname, trigger=t))
                res["cells"].append(rec)
            # pooled F1+F2 for this sport/fold pair handled after loop
        # pooled F1+F2 cells for each trigger (using saved test rows)
    return res, frozen


def run_historical_pooled(panels, frozen_by_fold, oc):
    """Re-run F1 & F2 test rows and pool by trigger for replication checks."""
    return None


# ---------------------------------------------------------------------------
# 4) Forward real-ask evaluation (Dec 2026, zero-refit)
# ---------------------------------------------------------------------------
NHL_ALIAS = {"LAK": "LA", "TBL": "TB", "NJD": "NJ", "SJS": "SJ"}
NHL_REV = {v: k for k, v in NHL_ALIAS.items()}
NBA_ALIAS = {"NOP": "NO", "GSW": "GS", "SAS": "SA", "NYK": "NY", "UTA": "UTAH"}


def load_qtl():
    log("loading quote_time_log snapshots (read-only derived parquet)...")
    fs = sorted(glob.glob(ROOT + "/research/model_continuous/quote_time_log/log/snap_*.parquet"))
    cols = ["snapshot_ts_utc", "sport", "series", "market_type", "event_ticker", "game_key", "ticker",
            "line", "game_id", "game_start_utc", "game_date_pt", "minutes_to_tip", "pregame",
            "yes_bid", "yes_ask", "no_bid", "no_ask", "bid", "ask", "ask_valid", "mid", "side",
            "yes_sub_title", "player", "team", "volume"]
    out = []
    for f in fs:
        d = pd.read_parquet(f, columns=cols)
        d = d[d["sport"].isin(["NHL", "NBA", "NFL"])]
        if len(d):
            out.append(d)
    q = pd.concat(out, ignore_index=True)
    q["snapshot_ts_utc"] = pd.to_datetime(q["snapshot_ts_utc"], utc=True, errors="coerce")
    q["game_start_utc"] = pd.to_datetime(q["game_start_utc"], utc=True, errors="coerce")
    q["spread"] = pd.to_numeric(q["ask"], errors="coerce") - pd.to_numeric(q["bid"], errors="coerce")
    q["ask"] = pd.to_numeric(q["ask"], errors="coerce")
    q["bid"] = pd.to_numeric(q["bid"], errors="coerce")
    q["mid"] = pd.to_numeric(q["mid"], errors="coerce")
    q = q.drop_duplicates(["ticker", "side", "snapshot_ts_utc"], keep="first")
    q["game_date_str"] = q["game_date_pt"].astype(str).str[:10]
    log("QTL rows", len(q), "sports", q.sport.value_counts().to_dict())
    return q


def qtl_games(q, sport):
    return q[q.sport == sport][["game_key", "game_id", "game_start_utc", "game_date_str"]].drop_duplicates("game_key")


def match_game_key(games, start_utc, away, home, alias=None):
    alias = alias or {}
    aw = alias.get(away, away)
    hm = alias.get(home, home)
    m = games[(games.game_start_utc == start_utc)]
    m = m[m.game_key.str.endswith(aw + hm)]
    if len(m) == 0:
        return None, None
    return m.game_key.iloc[0], str(m.game_id.iloc[0])


def load_outcomes():
    log("loading Dec-2026 outcomes (nhl_box, nba_v2 box, nhl gamelog)...")
    # NHL game outcomes keyed by (start_utc, awayKls, homeKls)
    nhl_games = {}
    for f in glob.glob(ROOT + "/data/raw/nhl_box/*.json"):
        try:
            d = json.load(open(f))
            st = pt(d.get("startTimeUTC"))
            aw = d["awayTeam"]["abbrev"]
            hm = d["homeTeam"]["abbrev"]
            key = (st, NHL_ALIAS.get(aw, aw), NHL_ALIAS.get(hm, hm))
            nhl_games[key] = dict(
                nhl_id=str(d.get("id")), home=hm, away=aw,
                home_score=float(d["homeTeam"]["score"]), away_score=float(d["awayTeam"]["score"]),
            )
        except Exception:
            continue
    # NHL player game log through Dec 22
    nhl_log = pickle.load(open(ROOT + "/research/nhl/goalie_features_cache/nhl_games.pkl", "rb"))
    nhl_log["name_norm"] = nhl_log["name"].map(norm)
    # key (nhl gameId, norm name, team)
    nhl_players = {}
    for r in nhl_log.itertuples(index=False):
        nhl_players[(str(r.gameId), r.name_norm, str(r.team))] = float(r.pts)
    # NBA box outcomes & player props
    nba_games = {}
    nba_players = {}
    nba_team_code = {}
    for f in glob.glob(ROOT + "/data/raw/nba_v2/box/*.json"):
        try:
            d = json.load(open(f))
            gid = str(d.get("id"))
            comp = d["header"]["competitions"][0]
            st = pt(comp.get("date") or d.get("date"))
            away = home = None
            as_ = hs = None
            for c in comp.get("competitors", []):
                ab = c["team"]["abbreviation"]
                sc = float(c.get("score", np.nan))
                if c.get("homeAway") == "home":
                    home, hs = ab, sc
                else:
                    away, as_ = ab, sc
            if home and away:
                nba_games[gid] = dict(home=home, away=away, home_score=hs, away_score=as_)
            for t in d.get("players", []):
                ab = t["team"]["abbreviation"]
                for stt in t.get("statistics", []):
                    names = stt.get("names", [])
                    ni = {x: i for i, x in enumerate(names)}
                    for a in stt.get("athletes", []):
                        ath = a.get("athlete", {})
                        nm = norm(ath.get("displayName", ""))
                        stats = a.get("stats", [])
                        dnp = int(bool(a.get("didNotPlay")))
                        def gv(*keys):
                            for k in keys:
                                if k in ni and ni[k] < len(stats):
                                    try:
                                        return float(str(stats[ni[k]]).split("-")[0])
                                    except Exception:
                                        return np.nan
                            return np.nan
                        nba_players[(gid, nm)] = dict(
                            team=ab, dnp=dnp, min=gv("MIN"), pts=gv("PTS"),
                            reb=gv("REB"), ast=gv("AST"), tpm=gv("3PT"))
                        nba_team_code[(gid, nm)] = ab
        except Exception:
            continue
    log("NHL box games", len(nhl_games), "NHL player rows", len(nhl_players),
        "NBA box games", len(nba_games), "NBA player rows", len(nba_players))
    return nhl_games, nhl_players, nba_games, nba_players, nba_team_code


def select_quote_states(qsub, confirm_ts_map):
    """For a QTL subset (already band/spread/pre-tip filtered), select early/post/close."""
    if len(qsub) == 0:
        return []
    rows = []
    qsub = qsub.sort_values("snapshot_ts_utc")
    for (ticker, side), g in qsub.groupby(["ticker", "side"], sort=False):
        gk = g["game_key"].iloc[0]
        early = g.iloc[0]
        close = g.iloc[-1]
        rows.append(("early", early))
        rows.append(("close", close))
        cts = confirm_ts_map.get(gk)
        if cts is not None and pd.notna(cts):
            post = g[g["snapshot_ts_utc"] >= cts]
            if len(post):
                rows.append(("post", post.iloc[0]))
    return rows


def grade_forward_legs(legs, nhl_games, nhl_players, nba_games, nba_players,
                       nba_scratch_players=None, nba_affected_team=None):
    """Grade forward legs. Returns dict of outcome per leg index (NaN if unscorable)."""
    res = np.full(len(legs), np.nan)
    nba_scratch_players = nba_scratch_players or set()
    for idx, L in enumerate(legs):
        sport = L["sport"]
        mk = L["market_type"]
        ticker = L["ticker"]
        side = L["side"]
        line = L["line"]
        outcome = np.nan
        if sport == "NHL":
            key = (L["game_start_utc"], *L["game_key"].split("|")[1][7:10], None)
            # reconstruct key from QTL game_key: YYMMMDD AWAY HOME (3+3)
            suf = L["game_key"].split("|")[1][7:]
            aw = suf[:3]; hm = suf[3:]
            ob = nhl_games.get((L["game_start_utc"], aw, hm))
            if mk == "prop_points":
                if ob is None:
                    continue
                pid = ob["nhl_id"]
                pl = norm(L.get("player", ""))
                team = L.get("team")
                val = nhl_players.get((pid, pl, str(team)))
                if val is None:
                    continue  # DNP / unmatched -> exclude
                if abs(float(line) - round(float(line))) < 1e-9:
                    continue
                hit_over = int(val > float(line))
                outcome = hit_over if side == "yes" else 1 - hit_over
            else:
                if ob is None:
                    continue
                hs, as_ = ob["home_score"], ob["away_score"]
                if mk == "total":
                    tot = hs + as_
                    if abs(tot - float(line)) < 1e-9:
                        continue
                    hit_over = int(tot > float(line))
                    outcome = hit_over if side == "yes" else 1 - hit_over
                else:
                    # team is ticker suffix (moneyline: letters; spread: letters + number)
                    tsuf = ticker.split("-")[-1]
                    m = re.match(r"^([A-Z]+)(\d+)?$", tsuf)
                    if not m:
                        continue
                    tcode = m.group(1)
                    tab = NHL_REV.get(tcode, tcode)
                    if tab == ob["home"]:
                        margin = hs - as_
                    elif tab == ob["away"]:
                        margin = as_ - hs
                    else:
                        continue
                    if mk == "moneyline":
                        if margin == 0:
                            continue
                        yes_win = margin > 0
                    elif mk == "spread":
                        if line is None or not np.isfinite(float(line)):
                            continue
                        kline = abs(float(line))
                        if abs(margin - kline) < 1e-9:
                            continue
                        yes_win = margin > kline
                    else:
                        continue
                    outcome = int(yes_win) if side == "yes" else int(1 - yes_win)
        elif sport == "NBA":
            gid = str(L["game_id"])
            ob = nba_games.get(gid)
            if ob is None:
                continue
            if mk.startswith("prop_"):
                pl = norm(L.get("player", ""))
                if (gid, pl) in nba_scratch_players:
                    continue
                pr = nba_players.get((gid, pl))
                if pr is None or pr["dnp"] == 1 or not np.isfinite(pr["min"]) or pr["min"] <= 0:
                    continue  # DNP scalar settlement exclusion
                st = {"prop_points": "pts", "prop_rebounds": "reb",
                      "prop_assists": "ast", "prop_threes": "tpm"}.get(mk)
                if st is None or not np.isfinite(pr.get(st, np.nan)):
                    continue
                val = pr[st]
                if abs(float(line) - round(float(line))) < 1e-9:
                    continue
                hit_over = int(val > float(line))
                outcome = hit_over if side == "yes" else 1 - hit_over
            else:
                hs, as_ = ob["home_score"], ob["away_score"]
                if mk == "total":
                    tot = hs + as_
                    if abs(tot - float(line)) < 1e-9:
                        continue
                    hit_over = int(tot > float(line))
                    outcome = hit_over if side == "yes" else 1 - hit_over
                else:
                    tsuf = ticker.split("-")[-1]
                    m = re.match(r"^([A-Z]+)(\d+)?$", tsuf)
                    if not m:
                        continue
                    tcode = m.group(1)
                    if tcode == ob["home"]:
                        margin = hs - as_
                    elif tcode == ob["away"]:
                        margin = as_ - hs
                    else:
                        # alias
                        mapped = NBA_ALIAS.get(tcode, tcode)
                        if mapped == ob["home"]:
                            margin = hs - as_
                        elif mapped == ob["away"]:
                            margin = as_ - hs
                        else:
                            continue
                    if mk == "moneyline":
                        if margin == 0:
                            continue
                        yes_win = margin > 0
                    elif mk == "spread":
                        if line is None or not np.isfinite(float(line)):
                            continue
                        kline = abs(float(line))
                        if abs(margin - kline) < 1e-9:
                            continue
                        yes_win = margin > kline
                    else:
                        continue
                    outcome = int(yes_win) if side == "yes" else int(1 - yes_win)
        res[idx] = outcome
    return res


def forward_nhl(q, verified, frozen, nhl_games, nhl_players, tg):
    log("building forward NHL confirmed-goalie shock panel...")
    qn = q[q.sport == "NHL"].copy()
    games = qtl_games(q, "NHL")
    # map verified rows to game_key
    v = verified.copy()
    keys = []
    for r in v.itertuples(index=False):
        k, _ = match_game_key(games, r.start_utc,
                              r.away if r.gid is not None else None,
                              r.home if r.gid is not None else None, NHL_ALIAS)
        keys.append(k)
    v["game_key"] = keys
    # Dec 9 rows: map via team name -> abbrev dict
    if v["game_key"].isna().any():
        nm_map = {"Detroit Red Wings": "DET", "New Jersey Devils": "NJD",
                  "Toronto Maple Leafs": "TOR", "Dallas Stars": "DAL",
                  "San Jose Sharks": "SJS", "Los Angeles Kings": "LAK"}
        for i in v.index[v["game_key"].isna()]:
            r = v.loc[i]
            aw = nm_map.get(str(r["away"]))
            hm = nm_map.get(str(r["home"]))
            if aw and hm:
                k, _ = match_game_key(games, r["start_utc"], aw, hm, NHL_ALIAS)
                v.loc[i, "game_key"] = k
    log("verified rows", len(v), "matched QTL game_key", int(v.game_key.notna().sum()),
        "of", len(v), "unique games", v.game_key.dropna().nunique())
    # backup flag join (gameId,team) then fallback (date,team)
    v["gid"] = v["gid"].astype(str)
    v["gdate"] = v["start_utc"].dt.tz_convert("America/Los_Angeles").dt.strftime("%Y-%m-%d")
    tg2 = tg[["gameId", "date", "team", "backup", "start_share", "g_q", "opp_g_q"]].copy()
    tg2["gameId"] = tg2["gameId"].astype(str)
    tg2["date"] = pd.to_datetime(tg2["date"]).dt.strftime("%Y-%m-%d")
    v = v.merge(tg2, left_on=["gid", "team"], right_on=["gameId", "team"], how="left", suffixes=("", "_tg"))
    miss = v["backup"].isna()
    if miss.any():
        v2 = v.loc[miss, ["gdate", "team"]].merge(
            tg2[["date", "team", "backup", "start_share", "g_q"]],
            left_on=["gdate", "team"], right_on=["date", "team"], how="left")
        v.loc[miss, "backup"] = v2["backup"].values
        v.loc[miss, "start_share"] = v2["start_share"].values
    v["is_backup"] = pd.to_numeric(v["backup"], errors="coerce").fillna(0).astype(int)
    log("verified goalie rows joined backup flag", int(pd.to_numeric(v["backup"], errors="coerce").notna().sum()),
        "backup rows", int((v["is_backup"] == 1).sum()), "starter rows", int((v["is_backup"] == 0).sum()))

    # game-level trigger sets
    v_ok = v[v["game_key"].notna()].copy()
    game_confirm = v_ok.groupby("game_key")["captured_at"].max().to_dict()
    backup_by_game = v_ok.groupby("game_key")["is_backup"].max().to_dict()
    confirmed_games = set(v_ok["game_key"])

    # late goalie flips
    lateflip_games = {}
    for f in sorted(glob.glob(ROOT + "/research/nhl/near_tip/nhl_near_tip_*.json")):
        d = json.load(open(f))
        for gid, g in d.get("games", {}).items():
            k, _ = match_game_key(games, pt(g.get("start_time_utc")), g.get("away"), g.get("home"), NHL_ALIAS)
            if k is None:
                continue
            for fl in g.get("goalie_flips", []) or []:
                if fl.get("late") or (fl.get("minutes_to_puck_drop") is not None and fl.get("minutes_to_puck_drop") <= 120):
                    lateflip_games[k] = dict(
                        team=fl.get("team"), to=fl.get("to"), detected_pt=pt(fl.get("detected_pt")),
                        minutes_to_puck_drop=fl.get("minutes_to_puck_drop"))
    # add flip detection time to confirm map (conservative max)
    for k, fl in lateflip_games.items():
        dt = fl["detected_pt"]
        if k not in game_confirm or (pd.notna(dt) and dt > game_confirm[k]):
            game_confirm[k] = dt

    # select rows for all verified games
    keys_need = confirmed_games | set(lateflip_games)
    qs = qn[qn.game_key.isin(keys_need)].copy()
    qs = qs[(qs.pregame == True) & qs.ask_valid & (qs.minutes_to_tip > 5) &
            (qs.snapshot_ts_utc < qs.game_start_utc - timedelta(minutes=5)) &
            (qs.spread >= -1e-9) & (qs.spread <= SPREAD_MAX) &
            qs.ask.between(BAND[0], BAND[1])].copy()
    qs["date"] = qs["game_date_str"]
    states = select_quote_states(qs, game_confirm)
    legs = []
    for state, r in states:
        legs.append(dict(
            state=state, sport="NHL", market_type=r["market_type"], ticker=r["ticker"], side=r["side"],
            line=r["line"], ask=float(r["ask"]), bid=float(r["bid"]), fair_over_side=float(r["mid"]),
            mid=float(r["mid"]), spread=float(r["spread"]), volume=float(r["volume"]) if pd.notna(r["volume"]) else np.nan,
            snapshot_ts_utc=r["snapshot_ts_utc"], game_key=r["game_key"], game_id=str(r["game_id"]),
            game_start_utc=r["game_start_utc"], date=r["game_date_str"], minutes_to_tip=float(r["minutes_to_tip"]),
            player=r.get("player"), team=r.get("team"), yes_sub_title=r.get("yes_sub_title"),
            confirm_ts=pd.Timestamp(game_confirm.get(r["game_key"], pd.NaT)) if isinstance(game_confirm.get(r["game_key"]), pd.Timestamp) else game_confirm.get(r["game_key"], pd.NaT),
        ))
    legdf = pd.DataFrame(legs)
    if len(legdf) == 0:
        log("no NHL forward legs")
        return [], []
    legdf = legdf.drop_duplicates(["state", "ticker", "side"]).reset_index(drop=True)
    # grade outcomes
    legdf["outcome"] = grade_forward_legs(legdf.to_dict("records"), nhl_games, nhl_players, {}, {})
    legdf = legdf[legdf["outcome"].notna()].copy()
    # fixed frozen shock delta from historical F2 model
    beta_opp_backup = float(frozen.get("NHL", {}).get("opp_backup", 0.0) or 0.0)
    beta_own_backup = float(frozen.get("NHL", {}).get("backup", 0.0) or 0.0)
    beta_opp_b2b = float(frozen.get("NHL", {}).get("opp_goalie_b2b", 0.0) or 0.0)
    log("frozen NHL shock betas (logit): opp_backup", beta_opp_backup, "own_backup", beta_own_backup)
    # trigger flags per leg
    legdf["is_backup_game"] = legdf["game_key"].map(lambda k: backup_by_game.get(k, 0) == 1)
    # which team(s) backup in game
    backup_teams = v_ok[v_ok.is_backup == 1].groupby("game_key")["team"].apply(set).to_dict()
    def shock_dir(r):
        # returns direction (+1 favors over/team side, -1 against) for model_p shift
        mk = r["market_type"]
        if mk == "total":
            return 1.0 if (r["game_key"] in backup_teams or r["game_key"] in lateflip_games) else 0.0
        # identify backed team from ticker suffix
        tsuf = str(r["ticker"]).split("-")[-1]
        m = re.match(r"^([A-Z]+)", tsuf)
        if not m:
            return 0.0
        tcode = m.group(1)
        if mk.startswith("prop_"):
            return 0.0
        # moneyline/spread: team is ticker suffix code (Kalshi code or NHL code)
        fair_codes = {r["team"], NHL_REV.get(r["team"], r["team"])}
        bts = backup_teams.get(r["game_key"], set())
        lf = lateflip_games.get(r["game_key"])
        if any(NHL_REV.get(t, t) in {tcode, m.group(1)} or t == tcode or NHL_REV.get(t, t) == tcode for t in bts):
            return -1.0  # backing the team with backup/late-flip goalie
        if lf is not None and (lf["team"] == tcode or lf["team"] == NHL_REV.get(tcode, tcode)):
            return -1.0
        if len(bts) > 0 or lf is not None:
            return 1.0   # backing opponent of backup team
        return 0.0
    # better directional mapping using ticker suffix directly against backup_teams codes
    dirs = []
    for r in legdf.itertuples(index=False):
        mk = r.market_type
        if mk == "total":
            dirs.append(1.0 if (r.game_key in backup_teams or r.game_key in lateflip_games) else 0.0)
            continue
        if mk.startswith("prop_"):
            team = str(r.team or "")
            # player team facing backup opponent / own backup
            bts = backup_teams.get(r.game_key, set())
            lf = lateflip_games.get(r.game_key)
            if team in bts:
                dirs.append(-1.0)
            elif len(bts) > 0 or lf is not None:
                dirs.append(1.0)
            else:
                dirs.append(0.0)
            continue
        tsuf = str(r.ticker).split("-")[-1]
        m = re.match(r"^([A-Z]+)", tsuf)
        tcode = m.group(1) if m else ""
        bts = backup_teams.get(r.game_key, set())
        lf = lateflip_games.get(r.game_key)
        # backup team codes in Kalshi style
        bts_k = {NHL_ALIAS.get(t, t) for t in bts}
        if tcode in bts_k:
            dirs.append(-1.0)
        elif len(bts) > 0 or lf is not None:
            # if late flip team matches tcode -> -1 else +1
            if lf is not None and tcode in {lf["team"], NHL_ALIAS.get(lf["team"], lf["team"])}:
                dirs.append(-1.0)
            else:
                dirs.append(1.0)
        else:
            dirs.append(0.0)
    legdf["shock_dir"] = dirs
    # model_p = sigmoid(logit(mid) + frozen shock beta * direction)
    delta = beta_opp_backup / 2.0 + beta_own_backup / 2.0
    legdf["model_p"] = sigmoid(logit(legdf["fair_over_side"].values) + delta * legdf["shock_dir"].values)
    legdf["shock_group"] = np.where(
        legdf["game_key"].isin(lateflip_games), "lateflip",
        np.where(legdf["is_backup_game"], "confirmed_backup", "confirmed_starter"))
    # cells
    cells = []
    scope_masks = {
        "all": np.ones(len(legdf), bool),
        "gameline": legdf["market_type"].isin(["moneyline", "spread", "total"]).values,
        "prop": (legdf["market_type"] == "prop_points").values,
    }
    for state in ["early", "post", "close"]:
        for grp in ["confirmed_backup", "confirmed_starter", "lateflip"]:
            for scope, sm in scope_masks.items():
                if scope == "prop" and grp == "lateflip":
                    pass
                d = legdf[(legdf.state == state) & (legdf.shock_group == grp) & sm]
                if scope == "all":
                    nm = f"FWD_NHL_{grp}_all_{state}"
                elif scope == "gameline":
                    if state == "post":
                        continue
                    nm = f"FWD_NHL_{grp}_gameline_{state}"
                else:
                    nm = f"FWD_NHL_{grp}_prop_{state}"
                if scope != "all" and state == "post":
                    continue
                cells.append(eval_cell(d, nm, meta=dict(group="forward", sport="NHL", fold="DEC2026",
                                                        trigger=grp, state=state, scope=scope,
                                                        spread_max=SPREAD_MAX)))
    # sensitivity spread<=0.06 at close all backup
    qs6 = qn[qn.game_key.isin(keys_need)].copy()
    qs6 = qs6[(qs6.pregame == True) & qs6.ask_valid & (qs6.minutes_to_tip > 5) &
              (qs6.snapshot_ts_utc < qs6.game_start_utc - timedelta(minutes=5)) &
              (qs6.spread >= -1e-9) & (qs6.spread <= SPREAD_SENS) &
              qs6.ask.between(BAND[0], BAND[1])].copy()
    st6 = select_quote_states(qs6, game_confirm)
    l6 = []
    for state, r in st6:
        if state != "close":
            continue
        l6.append(dict(state=state, sport="NHL", market_type=r["market_type"], ticker=r["ticker"], side=r["side"],
                       line=r["line"], ask=float(r["ask"]), bid=float(r["bid"]), fair_over_side=float(r["mid"]),
                       mid=float(r["mid"]), spread=float(r["spread"]), volume=float(r["volume"]) if pd.notna(r["volume"]) else np.nan,
                       snapshot_ts_utc=r["snapshot_ts_utc"], game_key=r["game_key"], game_id=str(r["game_id"]),
                       game_start_utc=r["game_start_utc"], date=r["game_date_str"], minutes_to_tip=float(r["minutes_to_tip"]),
                       player=r.get("player"), team=r.get("team")))
    l6 = pd.DataFrame(l6)
    if len(l6):
        l6 = l6.drop_duplicates(["ticker", "side"]).reset_index(drop=True)
        l6["outcome"] = grade_forward_legs(l6.to_dict("records"), nhl_games, nhl_players, {}, {})
        l6 = l6[l6["outcome"].notna()].copy()
        l6["is_backup_game"] = l6["game_key"].map(lambda k: backup_by_game.get(k, 0) == 1)
        l6["model_p"] = sigmoid(logit(l6["fair_over_side"].values))
        d6 = l6[l6["is_backup_game"]]
        cells.append(eval_cell(d6, "FWD_NHL_confirmed_backup_all_close_sp06",
                               meta=dict(group="forward", sport="NHL", fold="DEC2026",
                                         trigger="confirmed_backup", state="close", scope="all",
                                         spread_max=SPREAD_SENS)))
    log("NHL forward legs", len(legdf), "states", legdf.state.value_counts().to_dict(),
        "groups", legdf.groupby(["state", "shock_group"]).size().tail(20).to_dict())
    return cells, dict(verified_rows=len(v), verified_matched_games=int(v.game_key.dropna().nunique()),
                       backup_rows=int((v.is_backup == 1).sum()), late_flip_games=len(lateflip_games),
                       forward_legs=int(len(legdf)),
                       leg_counts=legdf.groupby(["state", "shock_group"]).size().to_dict())


def forward_nba(q, timed_out, frozen, nba_games, nba_players, nba_team_code):
    log("building forward NBA late-scratch panel...")
    qn = q[q.sport == "NBA"].copy()
    games = qtl_games(q, "NBA")
    # team display -> box abbrev map from box team data? build from games keys matching;
    # use known NBA full-name -> abbrev map
    team_full = {
        "Atlanta Hawks": "ATL", "Boston Celtics": "BOS", "Brooklyn Nets": "BKN",
        "Charlotte Hornets": "CHA", "Chicago Bulls": "CHI", "Cleveland Cavaliers": "CLE",
        "Dallas Mavericks": "DAL", "Denver Nuggets": "DEN", "Detroit Pistons": "DET",
        "Golden State Warriors": "GSW", "Houston Rockets": "HOU", "Indiana Pacers": "IND",
        "LA Clippers": "LAC", "Los Angeles Clippers": "LAC", "Los Angeles Lakers": "LAL",
        "Memphis Grizzlies": "MEM", "Miami Heat": "MIA", "Milwaukee Bucks": "MIL",
        "Minnesota Timberwolves": "MIN", "New Orleans Pelicans": "NOP", "New York Knicks": "NYK",
        "Oklahoma City Thunder": "OKC", "Orlando Magic": "ORL", "Philadelphia 76ers": "PHI",
        "Phoenix Suns": "PHX", "Portland Trail Blazers": "POR", "Sacramento Kings": "SAC",
        "San Antonio Spurs": "SAS", "Toronto Raptors": "TOR", "Utah Jazz": "UTA",
        "Washington Wizards": "WSH",
    }
    # events from official + espn
    evs = []
    off = pd.read_csv(HERE + "/injury_official_events.csv", low_memory=False)
    off = off[(off.same_day_game == 1) & (off.status_new == "Out")].copy()
    off["lead"] = pd.to_numeric(off.lead_min_before_tip, errors="coerce")
    off = off[(off.lead < 90) & (off.lead > 0)].copy()
    off["rep"] = pd.to_datetime(off.report_utc, utc=True, errors="coerce")
    off["tip"] = pd.to_datetime(off.tip_utc, utc=True, errors="coerce")
    off["away"] = off.matchup.str.split("@").str[0]
    off["home"] = off.matchup.str.split("@").str[1]
    off["team_abbr"] = off.team.map(team_full)
    off["player_norm"] = off.player.map(lambda s: norm(str(s).split(",")[1] + " " + str(s).split(",")[0]) if "," in str(s) else norm(s))
    for r in off.itertuples(index=False):
        if pd.isna(r.rep) or pd.isna(r.tip) or r.rep >= r.tip - timedelta(minutes=5):
            continue
        k, gid = match_game_key(games, r.tip, r.away, r.home, NBA_ALIAS)
        if k is None:
            continue
        evs.append(dict(game_key=k, game_id=gid, team_abbr=r.team_abbr, player_norm=r.player_norm,
                        player=r.player, report_ts=r.rep, tip=r.tip, lead=r.lead, src="official"))
    esp = pd.read_csv(HERE + "/injury_espn_events.csv", low_memory=False)
    esp = esp[(esp.sport == "nba") & (esp.status_new == "Out") & (esp.transition == "newly_listed_out")].copy()
    esp["lead"] = pd.to_numeric(esp.lead_min_before_tip, errors="coerce")
    esp = esp[(esp.lead < 90) & (esp.lead > 0)].copy()
    esp["rep"] = pd.to_datetime(esp.snapshot_ts, utc=True, errors="coerce")
    esp["tip"] = pd.to_datetime(esp.tip_utc, utc=True, errors="coerce")
    esp["team_abbr"] = esp.team.map(team_full)
    esp["player_norm"] = esp.player.map(norm)
    # need away/home from QTL game_key by tip & team; match games tip and key containing team abbr
    for r in esp.itertuples(index=False):
        if pd.isna(r.rep) or pd.isna(r.tip) or r.rep >= r.tip - timedelta(minutes=5):
            continue
        m = games[games.game_start_utc == r.tip]
        # QTL key contains team code alias
        code = NBA_ALIAS.get(r.team_abbr, r.team_abbr)
        m = m[m.game_key.str.contains(code)]
        if len(m) != 1:
            continue
        k = m.game_key.iloc[0]; gid = str(m.game_id.iloc[0])
        evs.append(dict(game_key=k, game_id=gid, team_abbr=r.team_abbr, player_norm=r.player_norm,
                        player=r.player, report_ts=r.rep, tip=r.tip, lead=r.lead, src="espn"))
    ev = pd.DataFrame(evs)
    if len(ev):
        ev = ev.drop_duplicates(["game_key", "team_abbr", "player_norm"]).reset_index(drop=True)
    log("NBA late-scratch verified events", len(ev), "games", ev.game_key.nunique() if len(ev) else 0,
        "dates", sorted(ev.game_key.str.split("|").str[1].str[:7].unique().tolist()) if len(ev) else [])
    if len(ev) == 0:
        return [], {"events": 0, "games": 0}
    # team confirm time = max report_ts across events for team/game
    team_confirm = ev.groupby(["game_key", "team_abbr"])["report_ts"].max().to_dict()
    game_confirm = ev.groupby("game_key")["report_ts"].max().to_dict()
    scratch_by_game_team = ev.groupby(["game_key", "team_abbr"])["player_norm"].apply(set).to_dict()

    # QTL rows in band+spread<=0.05 pre-tip for these games
    qs = qn[qn.game_key.isin(set(ev.game_key))].copy()
    qs = qs[(qs.pregame == True) & qs.ask_valid & (qs.minutes_to_tip > 5) &
            (qs.snapshot_ts_utc < qs.game_start_utc - timedelta(minutes=5)) &
            (qs.spread >= -1e-9) & (qs.spread <= SPREAD_MAX) &
            qs.ask.between(BAND[0], BAND[1])].copy()
    qs["date"] = qs["game_date_str"]
    # For post state use game_confirm (latest scratch in game) as conservative timestamp
    states = select_quote_states(qs, game_confirm)
    legs = []
    for state, r in states:
        legs.append(dict(
            state=state, sport="NBA", market_type=r["market_type"], ticker=r["ticker"], side=r["side"],
            line=r["line"], ask=float(r["ask"]), bid=float(r["bid"]), fair_over_side=float(r["mid"]),
            mid=float(r["mid"]), spread=float(r["spread"]), volume=float(r["volume"]) if pd.notna(r["volume"]) else np.nan,
            snapshot_ts_utc=r["snapshot_ts_utc"], game_key=r["game_key"], game_id=str(r["game_id"]),
            game_start_utc=r["game_start_utc"], date=r["game_date_str"], minutes_to_tip=float(r["minutes_to_tip"]),
            player=r.get("player"), team=r.get("team"), yes_sub_title=r.get("yes_sub_title")))
    legdf = pd.DataFrame(legs)
    if len(legdf) == 0:
        return [], {"events": len(ev), "games": int(ev.game_key.nunique())}
    legdf = legdf.drop_duplicates(["state", "ticker", "side"]).reset_index(drop=True)
    # grade (scratch player exclusion for props is per game/team; handle in grade function by scratch set)
    # build global scratch set (game_id, norm name) for exclusion; also DNP handled inside grader
    scratch_pairs = set()
    for (gk, team), pset in scratch_by_game_team.items():
        m = games[games.game_key == gk]
        gid = str(m.game_id.iloc[0]) if len(m) else None
        if gid:
            for pn in pset:
                scratch_pairs.add((gid, pn))
    legdf["outcome"] = grade_forward_legs(legdf.to_dict("records"), {}, {}, nba_games, nba_players,
                                          nba_scratch_players=scratch_pairs)
    legdf = legdf[legdf["outcome"].notna()].copy()
    # model_p = fair mid (zero-refit market model; no historical timestamped late-scratch beta)
    legdf["model_p"] = legdf["fair_over_side"].values
    # shock scope: team props mapping QTL team codes to box abbrevs via nba_team_code
    def qtl_team_to_box(r):
        if not r["market_type"].startswith("prop_"):
            return None
        pr = nba_players.get((str(r["game_id"]), norm(r.get("player", ""))))
        return pr["team"] if pr else None
    # team affected: compare QTL team code with event team via mapping QTL->box
    # Build game-level map from QTL team code to box abbrev using matched players
    code_map = {}
    for (gid, nm), ab in nba_team_code.items():
        code_map.setdefault((gid, nm), ab)
    # use team column values and box team via player present in nba_players if matched; else alias map
    def leg_affected(r):
        affected_teams = {team for (gk, team) in team_confirm if gk == r["game_key"]}
        if not affected_teams:
            return False
        if r["market_type"].startswith("prop_"):
            team = str(r.get("team") or "")
            # map QTL team code to box abbrevs
            mapped = {NBA_ALIAS.get(team, team), team}
            if team == "NO": mapped.add("NOP")
            if team == "GS": mapped.add("GSW")
            if team == "SA": mapped.add("SAS")
            if team == "NY": mapped.add("NYK")
            if team == "UTAH": mapped.add("UTA")
            if mapped & affected_teams:
                return True
            pr = nba_players.get((str(r["game_id"]), norm(r.get("player", ""))))
            if pr and pr["team"] in affected_teams:
                return True
            return False
        return True
    legdf["is_affected"] = [leg_affected(r) for r in legdf.to_dict("records")]
    legdf["is_prop"] = legdf["market_type"].str.startswith("prop_")
    legdf["is_gameline"] = legdf["market_type"].isin(["moneyline", "spread", "total"])
    cells = []
    for state in ["early", "post", "close"]:
        d_all = legdf[(legdf.state == state) & legdf.is_affected]
        cells.append(eval_cell(d_all, f"FWD_NBA_late_scratch_all_{state}",
                               meta=dict(group="forward", sport="NBA", fold="DEC2026",
                                         trigger="late_scratch", state=state, scope="all",
                                         spread_max=SPREAD_MAX)))
        d_g = d_all[d_all.is_gameline]
        cells.append(eval_cell(d_g, f"FWD_NBA_late_scratch_gameline_{state}",
                               meta=dict(group="forward", sport="NBA", fold="DEC2026",
                                         trigger="late_scratch", state=state, scope="gameline",
                                         spread_max=SPREAD_MAX)))
        d_p = d_all[d_all.is_prop & d_all.is_affected]
        cells.append(eval_cell(d_p, f"FWD_NBA_late_scratch_teamprop_{state}",
                               meta=dict(group="forward", sport="NBA", fold="DEC2026",
                                         trigger="late_scratch", state=state, scope="teamprop",
                                         spread_max=SPREAD_MAX)))
    # sensitivity spread<=0.06 close all
    qs6 = qn[qn.game_key.isin(set(ev.game_key))].copy()
    qs6 = qs6[(qs6.pregame == True) & qs6.ask_valid & (qs6.minutes_to_tip > 5) &
              (qs6.snapshot_ts_utc < qs6.game_start_utc - timedelta(minutes=5)) &
              (qs6.spread >= -1e-9) & (qs6.spread <= SPREAD_SENS) &
              qs6.ask.between(BAND[0], BAND[1])].copy()
    st6 = select_quote_states(qs6, game_confirm)
    l6 = []
    for state, r in st6:
        if state != "close":
            continue
        l6.append(dict(state=state, sport="NBA", market_type=r["market_type"], ticker=r["ticker"], side=r["side"],
                       line=r["line"], ask=float(r["ask"]), bid=float(r["bid"]), fair_over_side=float(r["mid"]),
                       mid=float(r["mid"]), spread=float(r["spread"]), volume=float(r["volume"]) if pd.notna(r["volume"]) else np.nan,
                       snapshot_ts_utc=r["snapshot_ts_utc"], game_key=r["game_key"], game_id=str(r["game_id"]),
                       game_start_utc=r["game_start_utc"], date=r["game_date_str"], minutes_to_tip=float(r["minutes_to_tip"]),
                       player=r.get("player"), team=r.get("team")))
    l6 = pd.DataFrame(l6)
    if len(l6):
        l6 = l6.drop_duplicates(["ticker", "side"]).reset_index(drop=True)
        l6["outcome"] = grade_forward_legs(l6.to_dict("records"), {}, {}, nba_games, nba_players,
                                           nba_scratch_players=scratch_pairs)
        l6 = l6[l6["outcome"].notna()].copy()
        l6["model_p"] = l6["fair_over_side"].values
        l6["is_affected"] = [leg_affected(r) for r in l6.to_dict("records")]
        d6 = l6[l6.is_affected]
        cells.append(eval_cell(d6, "FWD_NBA_late_scratch_all_close_sp06",
                               meta=dict(group="forward", sport="NBA", fold="DEC2026",
                                         trigger="late_scratch", state="close", scope="all",
                                         spread_max=SPREAD_SENS)))
    log("NBA forward legs", len(legdf), "states", legdf.state.value_counts().to_dict(),
        "affected", int(legdf.is_affected.sum()), "events", len(ev), "games", ev.game_key.nunique())
    meta = dict(events=int(len(ev)), games=int(ev.game_key.nunique()),
                forward_legs=int(len(legdf)), scratch_players=int(len(scratch_pairs)),
                leg_counts=legdf.groupby(["state", "is_gameline"]).size().to_dict())
    return cells, meta


# ---------------------------------------------------------------------------
# 5) Main
# ---------------------------------------------------------------------------
def main():
    res = {
        "study": "FBQ-346",
        "title": "Hidden Lock Detector #3: Confirmed Goalie, Starting Lineup & Late Rest-Status Shocks in 35-65c Legs",
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "band": list(BAND), "seed": SEED, "B_boot": B_BOOT,
        "spread_filter_primary": SPREAD_MAX, "spread_filter_sensitivity": SPREAD_SENS,
        "fees": {"taker": "ceil(0.07*p*(1-p)*100)/100", "maker": "ceil(0.0175*p*(1-p)*100)/100"},
        "verdict": {}, "coverage_audit": {}, "folds": {}, "cells": [],
        "notes": [],
    }

    # ---------- coverage audit: dfo_lines status / verified pre-tip rows ----------
    try:
        st = os.stat(ROOT + "/data/lineups.db")
        lineups_mtime = datetime.fromtimestamp(st.st_mtime, tz=timezone.utc).isoformat(timespec="seconds")
    except Exception:
        lineups_mtime = None
    fresh_path = ROOT + "/research/data_guardian/FRESHNESS.md"
    fresh_mtime = None
    lineup_repair_mention = False
    if os.path.exists(fresh_path):
        fresh_mtime = datetime.fromtimestamp(os.stat(fresh_path).st_mtime, tz=timezone.utc).isoformat(timespec="seconds")
        txt = open(fresh_path, errors="ignore").read().lower()
        lineup_repair_mention = any(k in txt for k in ["dfo_lines", "goalie feed", "lineup feed repaired"])
    # prior hidden lock audit recorded numbers (read-only derived JSON)
    prior_audit = {}
    try:
        pth = ROOT + "/research/model_researcher/hidden_lock_detector_2026-12-23/results.json"
        pdat = json.load(open(pth))
        m4 = pdat.get("step2_m4_lineup_goalie_rest") or pdat.get("m4_lineup_goalie_rest") or {}
        prior_audit = {k: m4.get(k) for k in ["dfo_lines_dec2026_rows", "dfo_lines_max_day",
                                              "nhl_games_with_pretip_dfo_goalie",
                                              "nhl_games_with_only_posttip_dfo_goalie",
                                              "goalie_data_gap_note"] if k in m4}
    except Exception as e:
        prior_audit = {"note": f"prior audit JSON read failed: {type(e).__name__}"}
    verified = load_verified_goalie_rows()
    v_rows = int(len(verified))
    v_games = int(verified["key_sig"].str.split("|").str[0].nunique())
    guard_pass = v_rows >= 30
    res["coverage_audit"] = {
        "lineups_db_mtime_utc": lineups_mtime,
        "lineups_db_opened": False,
        "lineups_db_note": "NOT opened (hard limit: only data/odds_hist.db may be opened, mode=ro).",
        "data_guardian_freshness_mtime_utc": fresh_mtime,
        "data_guardian_mentions_dfo_lines_or_goalie_feed_repair": bool(lineup_repair_mention),
        "prior_hidden_lock_audit_m4": prior_audit,
        "pre_tip_guard_rule": "captured_at (snapshot_pt) < game_start_utc - 5min AND DFO status_updated_utc < game_start_utc - 5min",
        "verified_pretip_goalie_rows": v_rows,
        "verified_pretip_goalie_games": v_games,
        "verified_sources": sorted(verified["src"].unique().tolist()) if v_rows else [],
        "guard_min_rows": 30,
        "guard_pass_rows": bool(guard_pass),
        "guard_note": ("Rows counted at team-goalie confirmation level (one row per confirmed goalie per game); "
                       "distinct games = %d (<30 if counted at game level). dfo_lines feed was NOT repaired; "
                       "only derived near-tip sidecar + Dec 9 archived DFO snapshot rows pass the strict guard." % v_games),
    }
    log("coverage audit: verified rows", v_rows, "games", v_games, "guard_pass", guard_pass)
    if not guard_pass:
        res["verdict"] = {
            "status": "BLOCKED_DATA",
            "EDGE": False, "DEPLOYABLE_FIX": False,
            "reason": f"<30 verified pre-tip goalie-confirmation rows remain ({v_rows}).",
        }
        write_json(res, OUT_JSON)
        write_report_md(res)
        log("ABORT BLOCKED_DATA (<30 verified pre-tip rows)")
        return

    # ---------- historical ----------
    panels = load_historical_panels()
    oc = build_odds_hist_early_close(panels)
    # run historical folds & save per-fold side rows for pooled cells
    hist_cells = []
    fold_defs = {
        "NHL": [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26"),
                ("F3", ["2023-24", "2024-25", "2025-26"], "2026-27")],
        "NBA": [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")],
        "NFL": [("F1", ["2023"], "2024"), ("F2", ["2023", "2024"], "2025")],
    }
    trig_cols = {
        "NHL": ["trig_opp_backup", "trig_own_backup", "trig_opp_backup_weak",
                "trig_opp_goalie_b2b", "trig_any_goalie"],
        "NBA": ["trig_b2b", "trig_three_in_four", "trig_rest_adv_ge2", "trig_opp_b2b"],
        "NFL": ["trig_short_week", "trig_long_rest"],
    }
    feats_map = {
        "NHL": ["logit_fair", "line", "backup", "opp_backup", "goalie_b2b", "opp_goalie_b2b",
                "g_workload", "opp_g_workload", "g_q", "opp_g_q", "b2b", "three_in_four",
                "opp_b2b", "opp_three_in_four", "pos_D", "toi_prior", "pp_share_prior",
                "toi_trend", "pp_share_trend"],
        "NBA": ["logit_fair", "line", "b2b", "three_in_four", "four_in_six", "five_in_eight",
                "rest_days", "opp_b2b", "rest_adv", "travel_miles", "tz_shift", "home"],
        "NFL": ["logit_fair", "line", "short_week", "long_rest", "team_rest", "player_rest_days",
                "spread_line", "total_line", "week"],
    }
    frozen = {}
    fold_panels = {}
    for sport in ["NHL", "NBA", "NFL"]:
        df = panels[sport].copy()
        stat_col = "stat" if "stat" in df.columns else "market"
        dum = pd.get_dummies(df[stat_col].astype(str), prefix="stat")
        for c in dum.columns:
            df[c] = dum[c].astype(float)
        stat_cols = list(dum.columns)
        feats = [c for c in feats_map[sport] if c in df.columns] + stat_cols
        df["logit_fair"] = logit(df["fair_over"].values)
        for c in feats:
            df[c] = pd.to_numeric(df[c], errors="coerce")
        df["gid"] = df["gid"].astype(str)
        for fname, tr_seasons, te_season in fold_defs[sport]:
            tr = df[df["season"].isin(tr_seasons)].copy()
            te = df[df["season"] == te_season].copy()
            if len(te) == 0:
                log("skip empty fold", sport, fname)
                continue
            overlap = set(tr["gid"]) & set(te["gid"])
            assert len(overlap) == 0, f"{sport} {fname} gid overlap {len(overlap)}"
            stats = {"mean": [], "std": [], "med": []}
            for c in feats:
                v = pd.to_numeric(tr[c], errors="coerce").values
                v = v[np.isfinite(v)]
                med = float(np.median(v)) if len(v) else 0.0
                vv = pd.to_numeric(tr[c], errors="coerce").fillna(med).values
                stats["mean"].append(float(np.mean(vv)))
                stats["std"].append(max(float(np.std(vv)), 1e-9))
                stats["med"].append(med)
            Xtr = prep_X(tr, feats, stats)
            ytr = tr["over"].astype(float).values
            w = fit_logit_l2(Xtr, ytr, l2=50.0)
            Xte = prep_X(te, feats, stats)
            p_over = sigmoid(np.column_stack([np.ones(len(Xte)), Xte]) @ w)
            coef = {c: float(w[1 + j] / max(stats["std"][j], 1e-9)) for j, c in enumerate(feats)}
            if fname == "F2":
                frozen[sport] = coef
            sides = prepare_sport_side_rows(te, sport)
            sides["model_p"] = np.concatenate([p_over, 1.0 - p_over])
            sides["sport"] = sport
            sides["fold"] = fname
            sides["gid"] = sides["gid"].astype(str)
            sides["game_key"] = sides["gid"]
            sides["date"] = sides["date"].astype(str)
            sides = sides[(sides["ask"] >= BAND[0]) & (sides["ask"] <= BAND[1])].copy()
            sides = add_odds_hist_clv(sides, oc)
            log(f"  {sport} {fname} band side rows {len(sides)} games {sides.gid.nunique()} dates {sides.date.nunique()} "
                f"early_close_match {sides['early_ask'].notna().mean():.2f}")
            res["folds"][f"{sport}_{fname}"] = dict(
                sport=sport, fold=fname, train_seasons=tr_seasons, test_season=te_season,
                gid_overlap=int(len(overlap)), n_band_side_rows=int(len(sides)),
                n_games=int(sides.gid.nunique()), n_dates=int(sides.date.nunique()),
                early_close_match_rate=float(sides["early_ask"].notna().mean()),
                mean_ask=float(sides["ask"].mean()) if len(sides) else None,
                mean_model_p=float(sides["model_p"].mean()) if len(sides) else None,
                realized_hit_rate=float(sides["outcome"].mean()) if len(sides) else None,
                realized_minus_ask_pp=float(100 * (sides["outcome"] - sides["ask"]).mean()) if len(sides) else None,
                realized_minus_model_pp=float(100 * (sides["outcome"] - sides["model_p"]).mean()) if len(sides) else None,
                frozen_shock_beta={k: coef.get(k) for k in ["opp_backup", "backup", "opp_goalie_b2b",
                                                             "goalie_b2b", "opp_g_q", "g_q"]},
            )
            for t in trig_cols[sport]:
                sub = sides[sides[t].fillna(False)]
                hist_cells.append(eval_cell(sub, f"HIST_{sport}_{fname}_{t}",
                                            meta=dict(group="historical", sport=sport, fold=fname,
                                                      trigger=t, state="closing_proxy", scope="all")))
            fold_panels[f"{sport}_{fname}"] = sides[["sport", "fold", "gid", "game_key", "date", "outcome",
                                                     "ask", "model_p", "fair_over_side", "early_ask", "clv_mid",
                                                     "early_edge_ask"] + trig_cols[sport]].copy()
    # pooled F1+F2 cells
    for sport in ["NHL", "NBA", "NFL"]:
        parts = []
        for fname in ["F1", "F2"]:
            k = f"{sport}_{fname}"
            if k in fold_panels:
                p = fold_panels[k].copy()
                p["key"] = p["gid"]
                parts.append(p)
        if not parts:
            continue
        pool = pd.concat(parts, ignore_index=True)
        # zero gid overlap between folds asserted earlier per sport; pooled key still gid
        for t in trig_cols[sport]:
            sub = pool[pool[t].fillna(False)]
            hist_cells.append(eval_cell(sub, f"HIST_{sport}_POOLED_F1F2_{t}",
                                        meta=dict(group="historical", sport=sport, fold="POOLED_F1F2",
                                                  trigger=t, state="closing_proxy", scope="all")))
    res["cells"].extend(hist_cells)
    log("historical cells", len(hist_cells))

    # ---------- forward Dec 2026 real-ask ----------
    q = load_qtl()
    nhl_games, nhl_players, nba_games, nba_players, nba_team_code = load_outcomes()
    tg = pickle.load(open(ROOT + "/research/nhl/goalie_features_cache/team_goalie_flags.pkl", "rb"))
    nhl_cells, nhl_meta = forward_nhl(q, verified, frozen, nhl_games, nhl_players, tg)
    nba_cells, nba_meta = forward_nba(q, None, frozen, nba_games, nba_players, nba_team_code)
    res["cells"].extend(nhl_cells)
    res["cells"].extend(nba_cells)
    res["coverage_audit"]["forward_nhl"] = nhl_meta
    res["coverage_audit"]["forward_nba"] = nba_meta
    res["coverage_audit"]["forward_nfl"] = {
        "status": "BLOCKED_DATA",
        "reason": "No NFL inactive-list / injury-status feed exists in the allowed sources "
                  "(injury_official_events.csv is NBA-only; injury_espn_events.csv covers nba/nhl; "
                  "fs_nfl_dataset.parquet has no pregame inactive status).",
    }
    log("forward cells", len(nhl_cells) + len(nba_cells))

    # ---------- multiplicity over full tested family ----------
    cells = [c for c in res["cells"] if c.get("n", 0) > 0]
    p_roi = np.array([c.get("p_roi_taker_date", np.nan) for c in cells], float)
    p_edge = np.array([c.get("p_edge_ask_date", np.nan) for c in cells], float)
    q_roi, h_roi = bh_holm(p_roi)
    q_edge, h_edge = bh_holm(p_edge)
    for i, c in enumerate(cells):
        c["bh_q_roi_taker"] = float(q_roi[i]) if np.isfinite(q_roi[i]) else None
        c["holm_p_roi_taker"] = float(h_roi[i]) if np.isfinite(h_roi[i]) else None
        c["bh_q_edge_ask"] = float(q_edge[i]) if np.isfinite(q_edge[i]) else None
        c["holm_p_edge_ask"] = float(h_edge[i]) if np.isfinite(h_edge[i]) else None
    # cells with n==0 also present without q
    for c in res["cells"]:
        if c.get("n", 0) == 0:
            c.setdefault("bh_q_roi_taker", None)
    res["multiplicity"] = {
        "family": "all cells with n>0 (historical folds + pooled + forward real-ask)",
        "tested_cells": int(len(cells)),
        "n_min_cell": MIN_CELL_N,
        "cells_n_ge_5": int(sum(1 for c in cells if c["n"] >= MIN_CELL_N)),
        "bh_q_roi_le_0_05": int(sum(1 for c in cells if c.get("bh_q_roi_taker") is not None and c["bh_q_roi_taker"] <= 0.05)),
        "holm_p_roi_le_0_05": int(sum(1 for c in cells if c.get("holm_p_roi_taker") is not None and c["holm_p_roi_taker"] <= 0.05)),
        "min_bh_q_roi_taker": float(np.nanmin(q_roi)) if np.isfinite(q_roi).any() else None,
        "min_holm_p_roi_taker": float(np.nanmin(h_roi)) if np.isfinite(h_roi).any() else None,
        "bh_q_edge_le_0_05": int(sum(1 for c in cells if c.get("bh_q_edge_ask") is not None and c["bh_q_edge_ask"] <= 0.05)),
        "holm_p_edge_le_0_05": int(sum(1 for c in cells if c.get("holm_p_edge_ask") is not None and c["holm_p_edge_ask"] <= 0.05)),
        "min_bh_q_edge_ask": float(np.nanmin(q_edge)) if np.isfinite(q_edge).any() else None,
        "min_holm_p_edge_ask": float(np.nanmin(h_edge)) if np.isfinite(h_edge).any() else None,
    }
    log("multiplicity", res["multiplicity"])

    # ---------- gates: EDGE & DEPLOYABLE FIX ----------
    cmap = {c["cell"]: c for c in res["cells"]}
    edge_candidates = []
    deploy_candidates = []
    # mechanism pairs: (trigger, forward prefix/cell needed)
    hist_mechs = []
    for sport, trigs in trig_cols.items():
        for t in trigs:
            hist_mechs.append((sport, t))
    for sport, t in hist_mechs:
        c1 = cmap.get(f"HIST_{sport}_F1_{t}")
        c2 = cmap.get(f"HIST_{sport}_F2_{t}")
        if not c1 or not c2 or c1.get("n", 0) == 0 or c2.get("n", 0) == 0:
            continue
        repl_roi = (c1["roi_taker_date_ci95"][0] > 0 and c2["roi_taker_date_ci95"][0] > 0)
        sig_q = (c1.get("bh_q_roi_taker") is not None and c1["bh_q_roi_taker"] <= 0.05 and
                 c2.get("bh_q_roi_taker") is not None and c2["bh_q_roi_taker"] <= 0.05)
        # forward matching cell if applicable
        fwd_cell = None
        if sport == "NHL" and t == "trig_opp_backup":
            fwd_cell = cmap.get("FWD_NHL_confirmed_backup_all_close")
        elif sport == "NHL" and t == "trig_own_backup":
            fwd_cell = cmap.get("FWD_NHL_confirmed_backup_all_close")
        elif sport == "NHL" and t == "trig_any_goalie":
            fwd_cell = cmap.get("FWD_NHL_confirmed_backup_all_close")
        fwd_ok = bool(fwd_cell and fwd_cell.get("n", 0) > 0 and fwd_cell.get("roi_taker", -1) >= 0)
        if repl_roi and sig_q and fwd_ok:
            edge_candidates.append(dict(sport=sport, trigger=t, rule="F1+F2 date CI>0, BH q<=0.05, Dec-2026 real-ask ROI>=0",
                                        F1_roi=c1["roi_taker"], F2_roi=c2["roi_taker"],
                                        FWD_roi=fwd_cell["roi_taker"] if fwd_cell else None))
        # deployable fix: replicated OOS Brier improvement vs fair (date & game CI upper < 0) both folds
        br1 = c1.get("dbrier_model_vs_fair")
        br2 = c2.get("dbrier_model_vs_fair")
        db1 = c1.get("dbrier_model_vs_fair_date_ci95") or [np.nan, np.nan]
        db2 = c2.get("dbrier_model_vs_fair_date_ci95") or [np.nan, np.nan]
        rep_brier = (br1 is not None and br2 is not None and db1[1] < 0 and db2[1] < 0)
        if rep_brier:
            deploy_candidates.append(dict(sport=sport, trigger=t, rule="F1&F2 dBrier vs fair CI upper<0 (model better)",
                                          F1_dbrier=br1, F2_dbrier=br2,
                                          F1_ci=db1, F2_ci=db2))
    res["verdict"] = {
        "status": "COMPLETED",
        "EDGE": bool(len(edge_candidates) > 0),
        "DEPLOYABLE_FIX": bool(len(deploy_candidates) > 0),
        "edge_candidates": edge_candidates,
        "deployable_fix_candidates": deploy_candidates,
        "verdict": "EDGE" if edge_candidates else ("DEPLOYABLE FIX" if deploy_candidates else "NO EDGE"),
    }
    if not edge_candidates and not deploy_candidates:
        res["verdict"]["verdict"] = "NO EDGE"
    res["notes"] = [
        "Historical prices in fs_*_contracts_features are sportsbook implied probabilities (ask proxies), not Kalshi asks; only the Dec-2026 quote_time_log forward panel has real Kalshi asks with bid/ask spread.",
        "NHL backup flags in fs_nhl_* use the actual starting goalie identity (gamesStarted=1) and prior-10 starts; no historical pre-tip goalie-confirmation timestamps exist, so historical backup cells assume the starter was known before the price bet (explicit causality caveat). Negative results are therefore conservative only if confirmation happened pre-tip.",
        "NHL forward confirmed-goalie rows pass captured_at (snapshot_pt) < game_start_utc - 5min AND DFO status_updated_utc < game_start_utc - 5min. dfo_lines in lineups.db was NOT opened and was not repaired (stale Dec 11); only derived near-tip sidecar + Dec 9 archived DFO snapshot rows are used.",
        "NBA late-scratch rows use official injury report transitions + ESPN newly-listed-Out transitions with lead <90min and pre-tip timestamps; DNP players are excluded from prop scoring (scalar settlement).",
        "NFL surprise-inactive mechanism is BLOCKED_DATA: no pregame inactive/injury feed in the allowed sources.",
        "Forward model_p for NBA late scratch is the devigged Kalshi mid (no historical timestamped late-scratch beta exists to fit zero-refit); NHL forward model_p applies frozen F2 historical shock log-odds coefficients to the Kalshi mid.",
        "Historical odds_hist early/close CLV uses betonlineag+fanduel snapshots only (sharp-ish books; DraftKings excluded from triggers).",
    ]
    write_json(res, OUT_JSON)
    write_report_md(res)
    log("wrote", OUT_JSON, OUT_MD)


def fmt_pp(x, digits=1):
    if x is None or not isinstance(x, (int, float)) or not math.isfinite(x):
        return "n/a"
    return f"{x:+.{digits}f}pp"


def fmt_pct(x, digits=1):
    if x is None or not isinstance(x, (int, float)) or not math.isfinite(x):
        return "n/a"
    return f"{100*x:+.{digits}f}%"


def fmt_ci(ci, pct=True):
    if not ci:
        return "n/a"
    if pct:
        return f"[{100*ci[0]:+.1f}%, {100*ci[1]:+.1f}%]"
    return f"[{ci[0]:+.4f}, {ci[1]:+.4f}]"


def write_report_md(res):
    L = []
    L.append("# FBQ-346: Hidden Lock Detector #3 — Confirmed Goalie, Starting Lineup & Late Rest-Status Shocks in 35-65c Legs\n")
    L.append(f"**Generated:** {res.get('generated_at')} UTC  ")
    L.append(f"**Band:** {res['band'][0]:.2f}–{res['band'][1]:.2f} ask  ")
    L.append(f"**Spread filter:** primary `bid_ask_spread <= {SPREAD_MAX:.2f}`; sensitivity `<= {SPREAD_SENS:.2f}`  ")
    L.append(f"**Fees:** taker `ceil(0.07*p*(1-p)*100)/100`, maker `ceil(0.0175*p*(1-p)*100)/100`  ")
    L.append(f"**Bootstrap:** B={B_BOOT}, game- and date-clustered 95% CIs; BH + Holm over full cell family\n")

    v = res.get("verdict", {})
    L.append("## Verdict\n")
    if v.get("status") == "BLOCKED_DATA":
        L.append(f"**BLOCKED_DATA** — {v.get('reason')}\n")
    else:
        L.append(f"**{v.get('verdict')}** — `EDGE={v.get('EDGE')}`, `DEPLOYABLE_FIX={v.get('DEPLOYABLE_FIX')}`.\n")
        if not v.get("edge_candidates"):
            L.append("- No mechanism met the EDGE gate (positive post-fee OOS ROI with date-clustered 95% CI > 0 in BOTH F1 and F2, BH q ≤ 0.05, and non-negative Dec-2026 real-ask ROI).")
        if not v.get("deployable_fix_candidates"):
            L.append("- No mechanism met the DEPLOYABLE FIX gate (replicated OOS Brier/CLV improvement on confirmed shock games across F1 and F2).")
        L.append("- NFL surprise-inactive mechanism: **BLOCKED_DATA** (no pregame inactive feed in allowed sources).")
        L.append("- Historical asks are sportsbook implied-probability proxies; only Dec-2026 forward rows are real Kalshi asks with a bid/ask spread.")
        near_hits = [c for c in res.get("cells", []) if c.get("p_edge_ask_date") is not None and c["p_edge_ask_date"] < 0.05 and (c.get("bh_q_edge_ask") or 1.0) > 0.05]
        if near_hits:
            L.append("- Nominal but non-replicated / non-significant cells: " + "; ".join(
                f"`{c['cell']}` realized−ask={c.get('realized_minus_ask_pp', float('nan')):+.1f}pp p={c['p_edge_ask_date']:.3f} BH q={c.get('bh_q_edge_ask'):.3f}"
                for c in near_hits) + ".")
        L.append("")

    L.append("## Data & Guardrail Audit\n")
    ca = res.get("coverage_audit", {})
    L.append("| Item | Value |")
    L.append("|---|---|")
    L.append(f"| `data/lineups.db` mtime (UTC) | {ca.get('lineups_db_mtime_utc')} |")
    L.append(f"| `data/lineups.db` opened? | {ca.get('lineups_db_opened')} — {ca.get('lineups_db_note')} |")
    L.append(f"| Data Guardian FRESHNESS mtime (UTC) | {ca.get('data_guardian_freshness_mtime_utc')} |")
    L.append(f"| Data Guardian mentions dfo_lines/goalie feed repair | {ca.get('data_guardian_mentions_dfo_lines_or_goalie_feed_repair')} |")
    L.append(f"| Prior hidden-lock audit M4 (recorded) | {json.dumps(clean(ca.get('prior_hidden_lock_audit_m4')))} |")
    L.append(f"| Strict pre-tip guard | {ca.get('pre_tip_guard_rule')} |")
    L.append(f"| Verified pre-tip goalie-confirmation rows | **{ca.get('verified_pretip_goalie_rows')}** (team-goalie rows) |")
    L.append(f"| Verified pre-tip goalie-confirmation games | **{ca.get('verified_pretip_goalie_games')}** |")
    L.append(f"| Guard threshold | >= {ca.get('guard_min_rows')} rows → pass={ca.get('guard_pass_rows')} |")
    L.append(f"| Verified sources | {', '.join(ca.get('verified_sources') or [])} |")
    L.append("")
    L.append(f"Guard note: {ca.get('guard_note')}\n")
    L.append("**Forward coverage:**")
    L.append(f"- NHL confirmed goalie: {json.dumps(clean(ca.get('forward_nhl')))}")
    L.append(f"- NBA late scratch: {json.dumps(clean(ca.get('forward_nba')))}")
    L.append(f"- NFL: {json.dumps(clean(ca.get('forward_nfl')))}\n")

    L.append("## Historical Fold Coverage\n")
    L.append("| Fold | Train | Test | gid overlap | Band side rows | Games | Dates | Mean ask | Mean model p | Hit rate | Realized−ask | Realized−model | Early/close match |")
    L.append("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for k, f in (res.get("folds") or {}).items():
        L.append(f"| {k} | {','.join(f['train_seasons'])} | {f['test_season']} | {f['gid_overlap']} | "
                 f"{f['n_band_side_rows']} | {f['n_games']} | {f['n_dates']} | "
                 f"{f['mean_ask']:.3f} | {f['mean_model_p']:.3f} | {f['realized_hit_rate']:.3f} | "
                 f"{fmt_pp(f['realized_minus_ask_pp'])} | {fmt_pp(f['realized_minus_model_pp'])} | "
                 f"{f['early_close_match_rate']:.2f} |")
    L.append("")
    L.append("Nov 28–29 excluded; zero `gid` overlap asserted per fold; one row per (line, side) in 35–65c band.\n")

    def table_section(title, rows, note=""):
        L.append(f"## {title}\n")
        if note:
            L.append(note + "\n")
        if not rows:
            L.append("_No cells with n>0._\n")
            return
        L.append("| Cell | n | games | dates | mean ask | mean model p | hit rate | realized−ask | realized−model | legs/day | ROI taker | ROI taker date 95% CI | ROI maker | dBrier vs fair | Brier fair date CI | BH q ROI | BH q edge |")
        L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---|---:|---:|")
        for c in rows:
            roi_t = c.get("roi_taker")
            roi_m = c.get("roi_maker")
            db = c.get("dbrier_model_vs_fair")
            L.append(f"| {c['cell']} | {c.get('n', 0)} | {c.get('n_games', 0)} | {c.get('n_dates', 0)} | "
                     f"{c.get('mean_ask', float('nan')):.3f} | {c.get('mean_model_p', float('nan')):.3f} | "
                     f"{c.get('realized_hit_rate', float('nan')):.3f} | "
                     f"{fmt_pp(c.get('realized_minus_ask_pp'))} | {fmt_pp(c.get('realized_minus_model_pp'))} | "
                     f"{c.get('legs_per_day', float('nan')):.1f} | "
                     f"{fmt_pct(roi_t)} | {fmt_ci(c.get('roi_taker_date_ci95'))} | {fmt_pct(roi_m)} | "
                     f"{db if db is None else f'{db:+.5f}'} | {fmt_ci(c.get('dbrier_model_vs_fair_date_ci95'), pct=False)} | "
                     f"{c.get('bh_q_roi_taker') if c.get('bh_q_roi_taker') is not None else 'n/a'} | "
                     f"{c.get('bh_q_edge_ask') if c.get('bh_q_edge_ask') is not None else 'n/a'} |")
        L.append("")

    hist = [c for c in res.get("cells", []) if c.get("group") == "historical"]
    fwd = [c for c in res.get("cells", []) if c.get("group") == "forward"]
    table_section("Historical Multi-Season Walk-Forward Cells (closing sportsbook ask proxy)",
                  hist,
                  "Cells select 35–65c ask-proxy band sides where the shock/rest trigger is true. Historical Robinhood-style ask proxies include vig; `fair_over_side` (devigged) is the B1 baseline for dBrier. Pre-reprice vs closing quote columns (`mean_early_ask`, `mean_clv_pp`) are computed from odds_hist betonlineag+fanduel snapshots where matched.")
    table_section("Dec-2026 Real-Ask Forward Check (quote_time_log, spread filter <=0.05)",
                  fwd,
                  "Early = earliest pre-tip band snapshot; post = first pre-tip band snapshot at/after shock confirmation; close = latest pre-tip band snapshot. All rows enforce ask in 35–65c, bid-ask spread <=0.05 (primary), ask_valid, pregame, and snapshot < tip − 5min. DNP players excluded from player props.")
    # historical pre-reprice vs closing quote comparison (latency vs residual)
    hearly = [c for c in hist if c.get("n", 0) > 0 and c.get("mean_early_ask") is not None]
    if hearly:
        L.append("### Historical Pre-Reprice vs Closing Quote (odds_hist early/close, betonlineag+fanduel)\n")
        L.append("| Cell | n | mean close ask | mean early ask | realized−ask (close) | realized−early ask | mean CLV (close−early, pp) |")
        L.append("|---|---:|---:|---:|---:|---:|---:|")
        for c in hearly:
            ea = c.get("mean_early_ask")
            e_clv = c.get("mean_clv_pp")
            margin_early = (100.0 * c.get("realized_hit_rate", np.nan) - 100.0 * ea) if ea is not None else np.nan
            if e_clv is None:
                L.append(f"| {c['cell']} | {c['n']} | {c.get('mean_ask', np.nan):.3f} | {ea:.3f} | "
                         f"{fmt_pp(c.get('realized_minus_ask_pp'))} | {margin_early:+.1f}pp | n/a |")
            else:
                L.append(f"| {c['cell']} | {c['n']} | {c.get('mean_ask', np.nan):.3f} | {ea:.3f} | "
                         f"{fmt_pp(c.get('realized_minus_ask_pp'))} | {margin_early:+.1f}pp | {e_clv:+.2f} |")
        L.append("")

    # volume/day for forward
    fvol = [c for c in fwd if c.get("n", 0) > 0 and c.get("volume_mean") is not None]
    if fvol:
        L.append("### Forward Volume / Day\n")
        L.append("| Cell | n | mean Kalshi volume | volume sum/day | legs/day |")
        L.append("|---|---:|---:|---:|---:|")
        for c in fvol:
            L.append(f"| {c['cell']} | {c['n']} | {c.get('volume_mean', float('nan')):.1f} | "
                     f"{c.get('volume_sum_per_day', float('nan')):.1f} | {c.get('legs_per_day', float('nan')):.1f} |")
        L.append("")

    m = res.get("multiplicity", {})
    L.append("## Multiplicity & Gate Audit\n")
    L.append(f"- Family: {m.get('family')}; tested cells (n>0): **{m.get('tested_cells')}**; cells with n≥{m.get('n_min_cell')}: {m.get('cells_n_ge_5')}.")
    L.append(f"- ROI taker (date-clustered one-sided bootstrap p): BH q≤0.05 count = **{m.get('bh_q_roi_le_0_05')}**; Holm p≤0.05 count = **{m.get('holm_p_roi_le_0_05')}**; min BH q = {m.get('min_bh_q_roi_taker')}; min Holm p = {m.get('min_holm_p_roi_taker')}.")
    L.append(f"- Realized−ask (date-clustered): BH q≤0.05 count = **{m.get('bh_q_edge_le_0_05')}**; Holm p≤0.05 count = **{m.get('holm_p_edge_le_0_05')}**; min BH q = {m.get('min_bh_q_edge_ask')}; min Holm p = {m.get('min_holm_p_edge_ask')}.")
    L.append(f"- EDGE candidates: {len(v.get('edge_candidates', []))}; DEPLOYABLE FIX candidates: {len(v.get('deployable_fix_candidates', []))}.\n")

    L.append("## Method & Caveats\n")
    for n in res.get("notes", []):
        L.append(f"- {n}")
    L.append("- Historical model: L2-regularized logistic regression anchored on devigged market logit plus shock/rest and role features, fit strictly on earlier seasons and applied to the test season (no `gid` overlap).")
    L.append("- Forward model: zero-refit; NHL applies frozen F2 shock log-odds coefficients to the Kalshi mid; NBA uses the devigged Kalshi mid as model_p because no historical timestamped late-scratch feed exists.")
    L.append("- `volume/day` for historical proxies is legs/day (parquet has no Kalshi volume); forward uses the Kalshi `volume` field.")
    L.append("- Post-fee ROI uses the exact Kalshi ceil-cent fee formula on ask (taker 7%, maker stress 1.75%).")
    L.append("- No bets, no trading APIs, no credential files, no writes outside `research/freebuff_runs/`, no git push.\n")
    L.append("## Artifacts\n")
    L.append("- `research/freebuff_runs/fbq346_hidden_lock_goalie_lineup_shocks.py`")
    L.append("- `research/freebuff_runs/fbq346_hidden_lock_goalie_lineup_shocks.json`")
    L.append("- `research/freebuff_runs/fbq346_hidden_lock_goalie_lineup_shocks.md`")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(L))


if __name__ == "__main__":
    main()
