#!/usr/bin/env python3
"""FBQ-468: Opponent 3PA-Rate x Long-Rebound Guard/Wing Coupling &
Center Rebound Cannibalization Copula.

Research only. Read-only derived inputs. No writes outside research/freebuff_runs.
No bets, no live APIs, no secrets. CoS-064 guardrails enforced:
  1. No synthetic-ask ROI claims: F1/F2 use real-vig consensus_main rows only
     (zero translated_main_fair rows); F3 uses real Kalshi bids/asks from
     quote_time_log + results.jsonl with spread<=0.05, exact ceil taker fees,
     DNP excluded.
  2. ET slate_date joins everywhere (UTC -> America/New_York), full multi-date
     Dec-2026 F3 coverage (15+ ET dates, 23k+ legs).
  3. Maker ROI uses fill-conditional adverse-selection simulation via
     maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (strict min
     ask <= L at bid and bid+1c), B=2000 game/date clustered bootstrap.
"""
from __future__ import annotations

import glob
import json
import math
import os
import re
import resource
import subprocess
import time
from datetime import datetime
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from scipy.optimize import minimize
from scipy.special import ndtr, ndtri
from scipy import stats

ROOT = "/workspace/master-betting"
RUN = os.path.join(ROOT, "research", "freebuff_runs")
BASE_PATH = os.path.join(RUN, "fs_nba_base.parquet")
LEGS_PATH = os.path.join(RUN, "fs_parlay_legs.parquet")
FWD_PATH = os.path.join(RUN, "fs_parlay_forward_legs.parquet")
TEAM_GAMES_PATH = os.path.join(ROOT, "data", "nba_factors", "team_games.pkl")
PLAYER_FEATURES_PATH = os.path.join(ROOT, "data", "nba_factors", "player_features.pkl")
BOX_GLOB = os.path.join(ROOT, "data", "raw", "nba_box", "*.json")
SNAP_GLOB = os.path.join(ROOT, "research", "model_continuous", "quote_time_log", "log", "*.parquet")
RESULTS_PATH = os.path.join(ROOT, "research", "forward_tracker", "results.jsonl")
SHADOW_SIM = os.path.join(RUN, "fbq404_work", "shadow_sim.parquet")
MASTER_PATH = os.path.join(RUN, "MASTER_FINDINGS.md")
FROZEN_EVAL = os.path.join(RUN, "frozen_evaluator.py")
BLIND_RECOMPUTE = os.path.join(RUN, "blind_recompute.py")
STEM = "fbq468_corr_opponent_3pa_missed_shot_rebound_coupling"
JSON_PATH = os.path.join(RUN, STEM + ".json")
MD_PATH = os.path.join(RUN, STEM + ".md")

SEED = 4682026
B_BOOT = 2000
ET = ZoneInfo("America/New_York")
BAD_MMDD = {"11-28", "11-29"}
SPREAD_MAX = 0.05
FEE_TAKER_RATE = 0.07
FEE_MAKER_RATE = 0.0175
H_GRID = [0.618, 0.7705, 0.90, 1.00]
MIN_PRIOR_GAMES = 2
MIN_CELL_N = 30
MIN_ROI_N = 10
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
MODEL_NAMES = [
    "PROPOSED_GAUSSIAN_REGIME_COPULA",
    "IND_CAL",
    "COPULA_GAUSSIAN_CONST",
    "COPULA_STUDENT_T",
    "COPULA_CLAYTON",
    "COPULA_GUMBEL",
    "T2735U_LOGIT_PAIR",
]
PRIMARY_MODELS = ["PROPOSED_GAUSSIAN_REGIME_COPULA", "T2735U_LOGIT_PAIR"]
CELL_NAMES = [
    "WING_ALL",
    "WING_HIGH_OPP3PA",
    "WING_LOW_OPP3PA",
    "CENTER_ALL",
    "CENTER_HIGH_OPP3PA",
]
STUDY = "FBQ-468"
VARIANT = "FBQ468_PRIMARY_OOS"
FAMILY = "fbq468_corr_opponent_3pa_missed_shot_rebound_coupling"
TMP_PREDS = os.path.join(RUN, "_fbq468_tmp_preds.csv")
TMP_CLAIM = os.path.join(RUN, "_fbq468_tmp_claim.json")
TMP_EVAL = os.path.join(RUN, "_fbq468_tmp_eval.json")
T0 = time.time()


def rss_mb() -> float:
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0


def log(msg: str) -> None:
    print(f"[{time.time() - T0:6.1f}s | RSS {rss_mb():5.1f}MB] {msg}", flush=True)


def norm_name(s) -> str:
    s = str(s or "").lower().strip()
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", "", s)
    return re.sub(r"\s+", " ", s).strip()


TEAM_FIX = {
    "UTA": "UTAH", "UTH": "UTAH", "NOP": "NO", "NOH": "NO", "NOK": "NO",
    "NYK": "NY", "GSW": "GS", "GOS": "GS", "BRK": "BKN", "NJN": "BKN",
    "PHO": "PHX", "SAS": "SA", "SAN": "SA", "WAS": "WSH", "WASN": "WSH",
    "CHO": "CHA", "CHH": "CHA", "DENV": "DEN", "LAClippers": "LAC",
}


def norm_team(x) -> str:
    s = str(x or "").strip().upper()
    return TEAM_FIX.get(s, s)


def pos_group(pos) -> str:
    p = str(pos or "").upper().strip()
    if p.startswith("C"):
        return "C"
    if p.startswith("G") or p.startswith("F"):
        return "W"
    return "?"


def sigmoid(z):
    z = np.clip(np.asarray(z, dtype=float), -35.0, 35.0)
    return 1.0 / (1.0 + np.exp(-z))


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-4, 1.0 - 1e-4)
    return np.log(p / (1.0 - p))


def fee_ceil(price, rate):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def taker_fee(price):
    return fee_ceil(price, FEE_TAKER_RATE)


def maker_fee(price):
    return fee_ceil(price, FEE_MAKER_RATE)


def bh_adjust(pvals):
    p = np.asarray([np.nan if x is None else float(x) for x in pvals], dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv, kind="mergesort")
    q = pv[order] * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    tmp = np.empty(m)
    tmp[order] = np.clip(q, 0.0, 1.0)
    out[ok] = tmp
    return out


def holm_adjust(pvals):
    p = np.asarray([np.nan if x is None else float(x) for x in pvals], dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv, kind="mergesort")
    adj = np.empty(m)
    run = 0.0
    for rank, idx in enumerate(order):
        run = max(run, min(1.0, (m - rank) * pv[idx]))
        adj[idx] = run
    tmp = np.empty(m)
    tmp[order] = adj
    out[ok] = tmp
    return out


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
        x = float(o)
        return None if (math.isnan(x) or math.isinf(x)) else x
    if isinstance(o, np.ndarray):
        return sanitize(o.tolist())
    if isinstance(o, pd.Timestamp):
        return o.isoformat()
    if o is None:
        return None
    return o


# ---------------------------------------------------------------- copula math
_LEG_X, _LEG_W = np.polynomial.legendre.leggauss(48)


def phi2_cdf_vec(z1, z2, rho):
    """Vectorized bivariate standard-normal CDF for arrays z1,z2,rho."""
    z1 = np.clip(np.asarray(z1, dtype=float), -6.0, 6.0)
    z2 = np.clip(np.asarray(z2, dtype=float), -6.0, 6.0)
    rho = np.clip(np.asarray(rho, dtype=float), -0.99, 0.99)
    if np.ndim(rho) == 0:
        rho = np.full(len(z1), float(rho))
    s = np.sqrt(np.maximum(1.0 - rho * rho, 1e-9))
    a = -6.0
    mid = 0.5 * (a + z1)[:, None]
    half = 0.5 * (z1 - a)[:, None]
    t = mid + half * _LEG_X[None, :]
    integrand = np.exp(-0.5 * t * t) / math.sqrt(2.0 * math.pi) * \
        ndtr((z2[:, None] - rho[:, None] * t) / s[:, None])
    return np.clip(np.sum(integrand * _LEG_W[None, :] * half, axis=1), 0.0, 1.0)


def clayton_cdf(u, v, theta):
    u = np.clip(np.asarray(u, float), 1e-9, 1.0)
    v = np.clip(np.asarray(v, float), 1e-9, 1.0)
    th = np.clip(np.asarray(theta, float), 1e-4, 50.0)
    return np.clip((u ** (-th) + v ** (-th) - 1.0) ** (-1.0 / th), 0.0, 1.0)


def gumbel_cdf(u, v, theta):
    u = np.clip(np.asarray(u, float), 1e-9, 1.0)
    v = np.clip(np.asarray(v, float), 1e-9, 1.0)
    th = np.clip(np.asarray(theta, float), 1.0, 50.0)
    return np.exp(-(((-np.log(u)) ** th + (-np.log(v)) ** th) ** (1.0 / th)))


def archimedean_joint(u, v, tau, kind):
    tau = np.asarray(tau, float)
    a = np.clip(np.abs(tau), 1e-4, 0.95)
    if kind == "clayton":
        theta = np.clip(2.0 * a / np.maximum(1.0 - a, 1e-6), 0.01, 50.0)
        fn = clayton_cdf
    else:
        theta = np.clip(1.0 / np.maximum(1.0 - a, 1e-6), 1.0, 50.0)
        fn = gumbel_cdf
    out = np.where(tau >= 0, fn(u, v, theta), u + v - 1.0 + fn(1.0 - u, 1.0 - v, theta))
    return np.clip(out, 0.0, 1.0)


def t_copula_joint_vec(u, v, rho, nu, n_strata=16):
    u = np.clip(np.asarray(u, float), 1e-6, 1.0 - 1e-6)
    v = np.clip(np.asarray(v, float), 1e-6, 1.0 - 1e-6)
    t1 = stats.t.ppf(u, nu)
    t2 = stats.t.ppf(v, nu)
    qs = (np.arange(n_strata) + 0.5) / n_strata
    wmix = stats.chi2.ppf(qs, nu)
    rho_arr = np.asarray(rho, float)
    if rho_arr.ndim == 0:
        rho_arr = np.full(len(u), float(rho_arr))
    out = np.zeros(len(u))
    for w in wmix:
        scale = math.sqrt(float(w) / nu)
        out += phi2_cdf_vec(t1 * scale, t2 * scale, rho_arr)
    return np.clip(out / n_strata, 0.0, 1.0)


def gauss_copula_joint(u, v, rho):
    u = np.clip(np.asarray(u, float), 1e-6, 1.0 - 1e-6)
    v = np.clip(np.asarray(v, float), 1e-6, 1.0 - 1e-6)
    rho = np.asarray(rho, float)
    return np.clip(phi2_cdf_vec(ndtri(u), ndtri(v), rho), 0.0, 1.0)


def copula_bernoulli_ll(p11, u, v, hitA, hitB):
    p11 = np.clip(p11, 1e-8, 1.0 - 1e-8)
    p10 = np.clip(u - p11, 1e-8, 1.0 - 1e-8)
    p01 = np.clip(v - p11, 1e-8, 1.0 - 1e-8)
    p00 = np.clip(1.0 - u - v + p11, 1e-8, 1.0 - 1e-8)
    ll = np.where((hitA == 1) & (hitB == 1), np.log(p11),
                  np.where((hitA == 1) & (hitB == 0), np.log(p10),
                           np.where((hitA == 0) & (hitB == 1), np.log(p01), np.log(p00))))
    return float(np.sum(ll))


# ---------------------------------------------------------------- box / histories
STAT_COLS = ["min", "pts", "reb", "ast", "tpm", "tpa", "fga"]


def parse_nba_box_et():
    prows, trows = [], []
    for p in sorted(glob.glob(BOX_GLOB)):
        try:
            d = json.load(open(p))
        except Exception:
            continue
        raw = str(d.get("date", ""))
        try:
            date_et = datetime.fromisoformat(raw.replace("Z", "+00:00")).astimezone(ET).strftime("%Y-%m-%d")
        except Exception:
            date_et = raw[:10]
        gid = str(d.get("id", ""))
        game_teams = []
        for t in d.get("players", []) or []:
            team = norm_team((t.get("team") or {}).get("abbreviation", ""))
            tm = []
            for st in t.get("statistics", []) or []:
                names = st.get("names", []) or []
                nidx = {nm: i for i, nm in enumerate(names)}
                for a in st.get("athletes", []) or []:
                    ath = a.get("athlete", {}) or {}
                    pid = str(ath.get("id", "") or "")
                    disp = str(ath.get("displayName", "") or "")
                    pos = str((ath.get("position") or {}).get("abbreviation", "") or "")
                    vals = a.get("stats", []) or []

                    def gv(*keys):
                        for k in keys:
                            if k in nidx and nidx[k] < len(vals):
                                return vals[nidx[k]]
                        return None

                    def num(x):
                        try:
                            v = float(x)
                            return v if np.isfinite(v) else np.nan
                        except Exception:
                            return np.nan

                    def split(x):
                        if x is None:
                            return np.nan, np.nan
                        try:
                            a0, a1 = str(x).split("-")
                            return float(a0), float(a1)
                        except Exception:
                            return np.nan, np.nan

                    mn = num(gv("MIN", "minutes"))
                    fgm, fga = split(gv("FG"))
                    tpm, tpa = split(gv("3PT"))
                    ftm, fta = split(gv("FT"))
                    dnp = int(bool(a.get("didNotPlay")) or (not np.isfinite(mn)) or (mn <= 0))
                    rec = dict(
                        gid=gid, pid=pid, date=date_et, player=disp, name_norm=norm_name(disp),
                        team=team, pos=pos, grp=pos_group(pos), dnp=dnp, min=mn,
                        pts=num(gv("PTS", "points")), reb=num(gv("REB", "rebounds")),
                        ast=num(gv("AST", "assists")), tpm=tpm, blk=num(gv("BLK")),
                        oreb=num(gv("OREB")), dreb=num(gv("DREB")), stl=num(gv("STL")),
                        pf=num(gv("PF")), tov=num(gv("TO")), fgm=fgm, fga=fga,
                        tpa=tpa, ftm=ftm, fta=fta,
                    )
                    tm.append(rec)
                    prows.append(rec)
            if tm:
                tdf = pd.DataFrame(tm)
                played = tdf[tdf["dnp"] == 0]
                tot = {k: float(pd.to_numeric(played[k], errors="coerce").fillna(0).sum())
                       for k in ["pts", "fgm", "fga", "tpm", "tpa", "ftm", "fta",
                                 "oreb", "dreb", "reb", "ast", "tov", "stl", "blk", "pf", "min"]}
                game_teams.append((team, tot))
        if len(game_teams) == 2:
            for i, (team, tot) in enumerate(game_teams):
                opp, _ = game_teams[1 - i]
                rec = {"gid": gid, "date": date_et, "team": team, "opp": opp}
                rec.update(tot)
                trows.append(rec)
    box_p = pd.DataFrame(prows).drop_duplicates(["gid", "pid"]).reset_index(drop=True)
    box_team = pd.DataFrame(trows).drop_duplicates(["gid", "team"]).reset_index(drop=True)
    if len(box_team):
        omap = {(r.gid, r.team): r.opp for r in box_team.itertuples(index=False)}
        box_p["opp"] = [omap.get((r.gid, r.team), "") for r in box_p.itertuples(index=False)]
    else:
        box_p["opp"] = ""
    log(f"Parsed nba_box ET: players={len(box_p):,}, dnp={int(box_p.dnp.sum()) if len(box_p) else 0}, "
        f"team_games={len(box_team):,}, games={box_team.gid.nunique() if len(box_team) else 0}, "
        f"dates={box_p.date.min() if len(box_p) else None}..{box_p.date.max() if len(box_p) else None}")
    return box_p, box_team


def build_histories(box_p, box_team):
    pf = pd.read_pickle(PLAYER_FEATURES_PATH).copy()
    pf["pid"] = pf["pid"].astype(str)
    pf["gid"] = pf["gid"].astype(str)
    pf["date"] = pd.to_datetime(pf["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    pf = pf[pf["date"].notna()].copy()
    pf["dnp"] = ((pf["dnp"].fillna(0).astype(int) == 1) | (~np.isfinite(pf["min"])) | (pf["min"] <= 0)).astype(int)
    for c in STAT_COLS:
        pf[c] = pd.to_numeric(pf[c], errors="coerce")
    pf_play = pf[(pf["dnp"] == 0) & (pf["min"] > 0)].copy()
    pf_play["team"] = pf_play["team"].map(norm_team)
    pf_play["opp"] = pf_play["opp"].map(norm_team)
    pf_play["posg"] = pf_play["posg"].astype(str).str.upper().str[0]
    pfa = pf_play[["pid", "date", "team", "opp", "posg", "min", "pts", "reb", "ast", "tpm", "tpa", "fga", "gid"]].copy()
    pfa["src"] = "pf"

    bplay = box_p[(box_p["dnp"] == 0) & (box_p["min"] > 0)].copy()
    bpa = bplay[["pid", "date", "team", "opp", "grp", "min", "pts", "reb", "ast", "tpm", "tpa", "fga", "gid"]].copy()
    bpa["posg"] = bpa["grp"]
    bpa = bpa.drop(columns=["grp"])
    bpa["src"] = "box"
    hist = pd.concat([pfa, bpa], ignore_index=True).drop_duplicates(["pid", "gid"])
    hist["date_ord"] = pd.to_datetime(hist["date"], errors="coerce").map(datetime.toordinal)
    hist = hist[hist["date_ord"].notna()].copy()
    for c in STAT_COLS:
        hist[c] = pd.to_numeric(hist[c], errors="coerce")
    HIST = {}
    for pid, g in hist.sort_values("date_ord").groupby("pid"):
        o = g["date_ord"].to_numpy(np.int64)
        d = {"ord": o}
        for c in STAT_COLS:
            v = pd.to_numeric(g[c], errors="coerce").to_numpy(float)
            v = np.where(np.isfinite(v), v, 0.0)
            d[c] = np.concatenate(([0.0], np.cumsum(v)))
        HIST[str(pid)] = d

    # team histories: team_games 2023-24..2025-26 + box 2026-27
    tg = pd.read_pickle(TEAM_GAMES_PATH).copy()
    tg = tg[pd.to_numeric(tg.get("season"), errors="coerce").isin([2023, 2024, 2025])].copy()
    tg["date"] = pd.to_datetime(tg["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    tg = tg[tg["date"].notna()].copy()
    tg["team"] = tg["team"].map(norm_team)
    tg["opp"] = tg["opp"].map(norm_team)
    tg["gid"] = tg["gid"].astype(str)
    need_tg = ["gid", "date", "team", "opp", "tpa", "tpm", "fga", "fta", "tov", "oreb", "dreb", "poss"]
    for c in need_tg:
        if c not in tg.columns:
            tg[c] = np.nan
    tg2 = tg[need_tg].copy()

    def agg_reb(df):
        if len(df) == 0:
            return pd.DataFrame(columns=["date", "team", "wing_reb", "center_reb"])
        d = df.groupby(["date", "team"]).apply(
            lambda g: pd.Series({
                "wing_reb": float(pd.to_numeric(g.loc[g.grp == "W", "reb"], errors="coerce").fillna(0).sum()),
                "center_reb": float(pd.to_numeric(g.loc[g.grp == "C", "reb"], errors="coerce").fillna(0).sum()),
            }), include_groups=False).reset_index()
        d["team"] = d["team"].map(norm_team)
        return d

    pfa2 = pfa.copy()
    pfa2["grp"] = pfa2["posg"].map(pos_group)
    agg_pf = agg_reb(pfa2)
    box_play = box_p[(box_p["dnp"] == 0) & (box_p["min"] > 0)].copy()
    agg_box = agg_reb(box_play)
    tg2 = tg2.merge(agg_pf, on=["date", "team"], how="left")
    box2 = box_team[["gid", "date", "team", "opp", "tpa", "tpm", "fga", "fta", "tov", "oreb", "dreb"]].copy()
    box2["poss"] = box2["fga"] + 0.44 * box2["fta"] - box2["oreb"] + box2["tov"]
    box2 = box2.merge(agg_box, on=["date", "team"], how="left")
    tg_all = pd.concat([tg2, box2], ignore_index=True)
    for c in ["tpa", "tpm", "fga", "fta", "tov", "oreb", "dreb", "poss", "wing_reb", "center_reb"]:
        tg_all[c] = pd.to_numeric(tg_all[c], errors="coerce")
    tg_all["tpa_rate"] = tg_all["tpa"] / tg_all["fga"].clip(lower=1)
    tg_all["tpm_rate"] = tg_all["tpm"] / tg_all["tpa"].clip(lower=1)
    tg_all["miss3_rate"] = np.maximum(tg_all["tpa"] - tg_all["tpm"], 0) / tg_all["fga"].clip(lower=1)
    tg_all["wing_share"] = tg_all["wing_reb"] / np.maximum(tg_all["wing_reb"] + tg_all["center_reb"], 1)
    tg_all["center_share"] = tg_all["center_reb"] / np.maximum(tg_all["wing_reb"] + tg_all["center_reb"], 1)
    tg_all["team"] = tg_all["team"].map(norm_team)
    tg_all["opp"] = tg_all["opp"].map(norm_team)

    td = tg_all.groupby(["date", "team"]).agg(
        tpa_rate=("tpa_rate", "mean"), tpm_rate=("tpm_rate", "mean"),
        miss3_rate=("miss3_rate", "mean"), poss=("poss", "mean"),
        wing_share=("wing_share", "mean"), center_share=("center_share", "mean")).reset_index()
    td["date_ord"] = pd.to_datetime(td["date"], errors="coerce").map(datetime.toordinal)
    td = td[td["date_ord"].notna()].sort_values(["team", "date_ord"])
    for c in ["tpa_rate", "tpm_rate", "miss3_rate", "poss", "wing_share", "center_share"]:
        td["prior_" + c] = td.groupby("team")[c].transform(
            lambda s: s.shift(1).rolling(8, min_periods=1).mean())
    TD = {t: g.reset_index(drop=True) for t, g in td.groupby("team")}

    # realized opponent terms for empirical box coupling
    opp_rows = tg_all[["gid", "team", "tpa", "tpm", "fga"]].rename(
        columns={"team": "opp", "tpa": "opp_real_tpa", "tpm": "opp_real_tpm", "fga": "opp_real_fga"})
    tg_emp = tg_all.merge(opp_rows, on=["gid", "opp"], how="left")
    tg_emp["opp_real_tpa_rate"] = tg_emp["opp_real_tpa"] / tg_emp["opp_real_fga"].clip(lower=1)
    tg_emp["opp_real_miss3"] = np.maximum(tg_emp["opp_real_tpa"] - tg_emp["opp_real_tpm"], 0) / tg_emp["opp_real_fga"].clip(lower=1)
    tg_emp["opp_real_tpm_rate"] = tg_emp["opp_real_tpm"] / tg_emp["opp_real_tpa"].clip(lower=1)
    log(f"Team history: rows={len(tg_all):,}, team-dates={len(td):,}, dates="
        f"{tg_all.date.min()}..{tg_all.date.max()}, wing_share_cov={tg_all.wing_share.notna().mean():.3f}")
    return {"HIST": HIST, "TD": TD, "tg_all": tg_all, "tg_emp": tg_emp}


def player_feats(pid, date_str, hist_map, window=20):
    h = hist_map.get(str(pid))
    if h is None:
        return None
    try:
        do = datetime.fromisoformat(str(date_str)[:10]).toordinal()
    except Exception:
        return None
    i = int(np.searchsorted(h["ord"], do, side="left"))
    if i <= 0:
        return None
    a = max(0, i - window)
    n = i - a
    out = {c: float((h[c][i] - h[c][a]) / n) for c in STAT_COLS}
    out["prior_n"] = float(n)
    return out


def team_feats(team, date_str, td_map):
    team = norm_team(team)
    g = td_map.get(team)
    if g is None:
        return None
    try:
        do = datetime.fromisoformat(str(date_str)[:10]).toordinal()
    except Exception:
        return None
    sub = g[g["date_ord"] < do]
    if len(sub) == 0:
        return None
    r = sub.iloc[-1]
    return {c: float(r["prior_" + c]) for c in
            ["tpa_rate", "tpm_rate", "miss3_rate", "poss", "wing_share", "center_share"]}


# ---------------------------------------------------------------- historical legs/pairs
def build_hist_legs(hist_map, td_map):
    l = pd.read_parquet(LEGS_PATH)
    audit = {
        "total_rows": int(len(l)),
        "nba_rows": int((l["sport"] == "NBA").sum()),
        "nba_translated_main_fair_rows_banned": int(((l["sport"] == "NBA") & (l["price_source"] == "translated_main_fair")).sum()),
        "nba_consensus_main_rows": int(((l["sport"] == "NBA") & (l["price_source"] == "consensus_main")).sum()),
    }
    l = l[(l["sport"] == "NBA") & (l["price_source"] == "consensus_main")].copy()
    audit["consensus_main_fair_eq_ask_rate"] = float((pd.to_numeric(l["fair"], errors="coerce") == pd.to_numeric(l["ask"], errors="coerce")).mean())
    audit["consensus_main_alt_dist_nonzero"] = int((pd.to_numeric(l.get("alt_dist"), errors="coerce").fillna(0) != 0).sum()) if "alt_dist" in l.columns else 0
    l["gid"] = l["gid"].astype(str)
    l["nn"] = l["entity"].map(norm_name)
    b = pd.read_parquet(BASE_PATH).copy()
    b["gid"] = b["gid"].astype(str)
    b["pid"] = b["pid"].astype(str)
    b["nn"] = b["player"].map(norm_name)
    bcols = ["gid", "pid", "nn", "stat", "posg_pf", "team", "opp", "line", "date_et"]
    for c in ["home", "pace_game", "spread_proxy_home"]:
        if c in b.columns:
            bcols.append(c)
    bb = b.drop_duplicates(["gid", "pid", "stat"])[bcols].copy()
    x = l.merge(bb, left_on=["gid", "nn", "market"], right_on=["gid", "nn", "stat"], how="left")
    audit["base_join_match_rate"] = float(x["pid"].notna().mean())
    audit["line_match_rate"] = float((pd.to_numeric(x["line_x"], errors="coerce") == pd.to_numeric(x["line_y"], errors="coerce")).mean())
    x = x[x["pid"].notna()].copy()
    x = x[~x["date"].astype(str).str.slice(5, 10).isin(BAD_MMDD)].copy()
    x["side_u"] = x["side"].astype(str).str.upper()
    p = x.pivot_table(index=["gid", "date", "season", "pid", "entity", "market"], columns="side_u",
                      values=["fair", "ask", "hit", "line_x"], aggfunc="first").reset_index()
    p.columns = ["_".join([c for c in col if c]) if isinstance(col, tuple) else col for col in p.columns]
    meta = x.drop_duplicates(["gid", "pid", "market"])[
        ["gid", "pid", "market", "posg_pf", "team", "opp"] +
        [c for c in ["home", "pace_game", "spread_proxy_home"] if c in x.columns]].copy()
    p = p.merge(meta, on=["gid", "pid", "market"], how="left")
    p["grp"] = np.where(p["posg_pf"].isin(["G", "F"]), "W", np.where(p["posg_pf"] == "C", "C", "?"))
    p["line"] = pd.to_numeric(p["line_x_YES"], errors="coerce")
    p["team"] = p["team"].map(norm_team)
    p["opp"] = p["opp"].map(norm_team)
    p["date"] = p["date"].astype(str).str[:10]
    p = p[p["date"].notna()].copy()
    pf_cache, tf_cache = {}, {}

    def get_pf(pid, dt):
        k = (str(pid), str(dt))
        if k not in pf_cache:
            pf_cache[k] = player_feats(pid, dt, hist_map)
        return pf_cache[k]

    def get_tf(team, dt):
        k = (norm_team(team), str(dt))
        if k not in tf_cache:
            tf_cache[k] = team_feats(team, dt, td_map)
        return tf_cache[k]

    reb_rows, tpm_rows = [], []
    n_drop_feat = 0
    for r in p.itertuples(index=False):
        if r.market not in ("reb", "tpm"):
            continue
        pf_ = get_pf(r.pid, r.date)
        tf_ = get_tf(r.team, r.date)
        of_ = get_tf(r.opp, r.date)
        if pf_ is None or tf_ is None or of_ is None or pf_["prior_n"] < MIN_PRIOR_GAMES:
            n_drop_feat += 1
            continue
        base = dict(
            gid=str(r.gid), date=str(r.date), season=str(r.season), pid=str(r.pid),
            player=str(r.entity), team=r.team, opp=r.opp, grp=r.grp, line=float(r.line) if np.isfinite(r.line) else np.nan,
            prior_n=pf_["prior_n"], prior_min=pf_["min"], prior_reb=pf_["reb"], prior_ast=pf_["ast"],
            prior_tpm=pf_["tpm"], prior_tpa=pf_["tpa"], prior_fga=pf_["fga"],
            own_tpa=tf_["tpa_rate"], opp_tpa=of_["tpa_rate"],
            own_tpmr=tf_["tpm_rate"], opp_tpmr=of_["tpm_rate"],
            own_miss3=tf_["miss3_rate"], opp_miss3=of_["miss3_rate"],
            own_poss=tf_["poss"], opp_poss=of_["poss"],
            own_wing=tf_["wing_share"], own_center=tf_["center_share"],
            opp_wing=of_["wing_share"], opp_center=of_["center_share"],
            ticker="",
        )
        if r.market == "reb":
            rec = dict(base)
            rec.update(fair=float(r.fair_YES), y=float(r.hit_YES), ask=float(r.ask_YES))
            reb_rows.append(rec)
        else:
            rec = dict(base)
            rec.update(fair=float(r.fair_NO), y=float(r.hit_NO), ask=float(r.ask_NO))
            tpm_rows.append(rec)
    reb = pd.DataFrame(reb_rows)
    tpm = pd.DataFrame(tpm_rows)
    audit["leg_rows_featured"] = int(len(reb) + len(tpm))
    audit["leg_rows_dropped_no_prior_or_team"] = int(n_drop_feat)
    audit["reb_yes_legs"] = int(len(reb))
    audit["tpm_no_legs"] = int(len(tpm))
    audit["seasons"] = {str(k): int(v) for k, v in p.groupby("season")["gid"].nunique().items()}
    log(f"Historical legs: consensus_main rows={audit['nba_consensus_main_rows']:,} "
        f"(translated_main_fair BANNED={audit['nba_translated_main_fair_rows_banned']:,}), "
        f"featured reb={len(reb):,} tpm={len(tpm):,}, dropped_no_feat={n_drop_feat:,}")
    return reb, tpm, audit


def make_pair_frame(A, B, family, has_ticker=False):
    if len(A) == 0 or len(B) == 0:
        return pd.DataFrame()
    keys = ["gid", "date", "season", "opp"]
    right_keys = ["gid", "date", "season", "team"]
    m = A.merge(B, left_on=keys, right_on=right_keys, suffixes=("_A", "_B"))
    if len(m) == 0:
        return pd.DataFrame()
    rows = []
    for r in m.itertuples(index=False):
        # itertuples has prefixed cols; use row dict via m row
        pass
    cols = {c: m[c].to_numpy() for c in m.columns if c != "_"}
    # Build pair frame by explicit rename: A/B suffixed columns
    out = pd.DataFrame(index=range(len(m)))
    out["family"] = family
    out["gid"] = m["gid"].astype(str).to_numpy()
    out["date"] = m["date"].astype(str).to_numpy()
    out["season"] = m["season"].astype(str).to_numpy()
    out["A_pid"] = m["pid_A"].astype(str).to_numpy()
    out["B_pid"] = m["pid_B"].astype(str).to_numpy()
    out["A_player"] = m["player_A"].astype(str).to_numpy()
    out["B_player"] = m["player_B"].astype(str).to_numpy()
    out["A_team"] = m["team_A"].astype(str).to_numpy()
    out["B_team"] = m["team_B"].astype(str).to_numpy()
    out["A_grp"] = m["grp_A"].astype(str).to_numpy()
    out["B_grp"] = m["grp_B"].astype(str).to_numpy()
    for src_prefix, out_prefix, base_cols in [
        ("_A", "A_", ["fair", "y", "ask", "line", "prior_n", "prior_min", "prior_reb", "prior_ast", "prior_tpm", "prior_tpa", "prior_fga",
                       "own_tpa", "opp_tpa", "own_tpmr", "opp_tpmr", "own_miss3", "opp_miss3", "own_poss", "opp_poss",
                       "own_wing", "own_center", "opp_wing", "opp_center"]),
        ("_B", "B_", ["fair", "y", "ask", "line", "prior_n", "prior_min", "prior_reb", "prior_ast", "prior_tpm", "prior_tpa", "prior_fga",
                       "own_tpa", "opp_tpa", "own_tpmr", "opp_tpmr", "own_miss3", "opp_miss3", "own_poss", "opp_poss",
                       "own_wing", "own_center", "opp_wing", "opp_center"]),
    ]:
        for c in base_cols:
            col = c + src_prefix
            if col in m.columns:
                out[out_prefix + c] = pd.to_numeric(m[col], errors="coerce").to_numpy(float)
    if has_ticker and "ticker_A" in m.columns:
        out["A_ticker"] = m["ticker_A"].astype(str).to_numpy()
        out["B_ticker"] = m["ticker_B"].astype(str).to_numpy()
    out["A_hit"] = pd.to_numeric(out["A_y"], errors="coerce").to_numpy(float)
    out["B_hit"] = pd.to_numeric(out["B_y"], errors="coerce").to_numpy(float)
    out["pA_mkt"] = pd.to_numeric(out["A_fair"], errors="coerce").to_numpy(float)
    out["pB_mkt"] = pd.to_numeric(out["B_fair"], errors="coerce").to_numpy(float)
    out["y"] = out["A_hit"] * out["B_hit"]
    out["p_B1"] = out["pA_mkt"] * out["pB_mkt"]
    out["A_ask"] = out["A_ask"]
    out["B_ask"] = out["B_ask"]
    out["opp3pa_prior"] = out["A_opp_tpa"]
    out["own3pa_prior"] = out["A_own_tpa"]
    out["opp_tpm_rate"] = out["A_opp_tpmr"]
    out["opp_miss3_rate"] = out["A_opp_miss3"]
    out["own_wing_share"] = out["A_own_wing"]
    out["own_center_share"] = out["A_own_center"]
    out["opp_wing_share"] = out["A_opp_wing"]
    out["opp_center_share"] = out["A_opp_center"]
    out["pace_match"] = (out["A_own_poss"] + out["A_opp_poss"]) / 2.0
    out["A_reb_cushion"] = out["A_prior_reb"] - out["A_line"]
    out["A_reb_rate"] = out["A_prior_reb"] / np.maximum(out["A_prior_min"], 1.0) * 36.0
    out["B_tpm_cushion"] = out["B_prior_tpm"] - out["B_line"]
    out["B_tpa_rate"] = out["B_prior_tpa"] / np.maximum(out["B_prior_min"], 1.0) * 36.0
    out["B_tpm_pct"] = out["B_prior_tpm"] / np.maximum(out["B_prior_tpa"], 0.1)
    out["opp_miss3_pressure"] = out["opp3pa_prior"] * (1.0 - out["opp_tpm_rate"])
    out["long_rebound_index"] = out["opp_miss3_pressure"] * out["own_wing_share"]
    out["center_cannibal_index"] = out["opp3pa_prior"] * out["own_center_share"]
    out["A_opp3pa_x_wing"] = out["opp3pa_prior"] * out["own_wing_share"]
    out["A_opp3pa_x_center"] = out["opp3pa_prior"] * out["own_center_share"]
    ok = np.isfinite(out["pA_mkt"]) & np.isfinite(out["pB_mkt"]) & (out["pA_mkt"] > 0) & (out["pA_mkt"] < 1) & \
        (out["pB_mkt"] > 0) & (out["pB_mkt"] < 1) & np.isfinite(out["y"]) & \
        np.isfinite(out["askA"] if "askA" in out.columns else out["A_ask"]) & \
        np.isfinite(out["B_ask"]) if False else True
    # base validity uses fair/y; F3 asks checked separately
    ok = np.isfinite(out["pA_mkt"]) & np.isfinite(out["pB_mkt"]) & np.isfinite(out["y"]) & \
        (out["pA_mkt"] > 0) & (out["pA_mkt"] < 1) & (out["pB_mkt"] > 0) & (out["pB_mkt"] < 1)
    out = out[ok].reset_index(drop=True)
    return out


def build_canonical_pairs(reb, tpm, family, has_ticker=False):
    if len(reb) == 0 or len(tpm) == 0:
        return pd.DataFrame()
    a = reb.copy()
    a["rk"] = a.sort_values(["gid", "team", "prior_reb", "pid"], ascending=[True, True, False, True]).groupby(["gid", "team"]).cumcount() + 1 if False else 0
    # deterministic rank: prior_reb desc, pid asc
    a = a.sort_values(["gid", "team", "prior_reb", "pid"], ascending=[True, True, False, True])
    a["rk"] = a.groupby(["gid", "team"]).cumcount() + 1
    b = tpm.sort_values(["gid", "team", "prior_tpa", "pid"], ascending=[True, True, False, True]).copy()
    b["rk"] = b.groupby(["gid", "team"]).cumcount() + 1
    a1 = a[a["rk"] == 1].copy()
    b1 = b[b["rk"] == 1].copy()
    return make_pair_frame(a1, b1, family, has_ticker=has_ticker)


# ---------------------------------------------------------------- F3 panel
def load_f3_panel(hist_map, td_map, box_p, box_team):
    # results audit
    res_counts = {"yes": 0, "no": 0, "scalar": 0, "void": 0, "other": 0}
    res_map = {}
    with open(RESULTS_PATH) as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except Exception:
                continue
            if not isinstance(r, dict) or not r.get("ticker"):
                continue
            rr = str(r.get("result", "")).lower()
            if rr in ("yes", "no"):
                res_counts[rr] += 1
                res_map[str(r["ticker"])] = 1 if rr == "yes" else 0
            elif rr == "scalar":
                res_counts["scalar"] += 1
            elif rr == "void":
                res_counts["void"] += 1
            else:
                res_counts["other"] += 1
    res_df = pd.DataFrame({"ticker": list(res_map.keys()), "y": list(res_map.values())})
    con = duckdb.connect()
    con.register("res", res_df)
    snaps = sorted(glob.glob(SNAP_GLOB))
    total_rows = int(con.sql(f"SELECT count(*) FROM read_parquet('{SNAP_GLOB}', union_by_name=true)").fetchall()[0][0])
    meta = con.sql(f"""
        SELECT q.ticker, any_value(q.series) series, any_value(q.sport) sport,
               any_value(q.game_start_utc) gst
        FROM read_parquet('{SNAP_GLOB}', union_by_name=true) q JOIN res USING(ticker)
        GROUP BY q.ticker
    """).fetchdf()
    meta["date"] = pd.to_datetime(meta["gst"], utc=True, errors="coerce").dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    dec_meta = meta[(meta["date"] >= "2026-12-01") & (meta["date"] <= "2026-12-31")]
    nba_meta = dec_meta[dec_meta["series"].isin(["KXNBAREB", "KXNBA3PT"])]
    # valid settled ticker-sides across all sports Dec ET dates
    valid_sides = con.sql(f"""
        SELECT q.ticker, q.side, any_value(q.series) series, any_value(q.sport) sport,
               any_value(q.game_start_utc) gst
        FROM read_parquet('{SNAP_GLOB}', union_by_name=true) q JOIN res USING(ticker)
        WHERE q.side IN ('yes','no') AND q.pregame AND q.ask_valid
          AND q.bid > 0 AND q.ask > 0 AND q.ask < 1
          AND (q.ask - q.bid) >= 0 AND (q.ask - q.bid) <= {SPREAD_MAX}
          AND q.minutes_to_tip > 5 AND q.game_start_utc IS NOT NULL
        GROUP BY q.ticker, q.side
    """).fetchdf()
    valid_sides["date"] = pd.to_datetime(valid_sides["gst"], utc=True, errors="coerce").dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    valid_dec = valid_sides[(valid_sides["date"] >= "2026-12-01") & (valid_sides["date"] <= "2026-12-31") & ~valid_sides["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()

    # T-60m entry selection per ticker-side (DuckDB window)
    entry = con.sql(f"""
        WITH q AS (
            SELECT q.ticker, q.side, q.series, q.line, q.player, q.team, q.game_key,
                   CAST(q.snapshot_ts_utc AS TIMESTAMPTZ) ts,
                   CAST(q.game_start_utc AS TIMESTAMPTZ) gst,
                   q.minutes_to_tip, q.bid, q.ask,
                   q.yes_bid, q.yes_ask, q.no_bid, q.no_ask, res.y,
                   ROW_NUMBER() OVER (PARTITION BY q.ticker, q.side
                       ORDER BY abs(q.minutes_to_tip - 60), CAST(q.snapshot_ts_utc AS TIMESTAMPTZ)) rn
            FROM read_parquet('{SNAP_GLOB}', union_by_name=true) q JOIN res USING(ticker)
            WHERE q.series IN ('KXNBAREB','KXNBA3PT') AND q.side IN ('yes','no')
              AND q.pregame AND q.ask_valid
              AND q.bid > 0 AND q.ask > 0 AND q.ask < 1
              AND (q.ask - q.bid) >= 0 AND (q.ask - q.bid) <= {SPREAD_MAX}
              AND q.minutes_to_tip > 5 AND q.minutes_to_tip < 400
              AND q.game_start_utc IS NOT NULL
        )
        SELECT * EXCLUDE (rn) FROM q WHERE rn = 1
    """).fetchdf()
    entry["date"] = pd.to_datetime(entry["gst"], utc=True, errors="coerce").dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    entry = entry[(entry["date"] >= "2026-12-01") & (entry["date"] <= "2026-12-31")].copy()
    entry = entry[~entry["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    v = entry.pivot_table(index=["date", "game_key", "series", "player", "team", "line", "ticker"],
                          columns="side", values=["bid", "ask", "y"], aggfunc="first").reset_index()
    v.columns = ["_".join([c for c in col if c]) if isinstance(col, tuple) else col for col in v.columns]
    v = v.dropna(subset=["ask_yes", "ask_no", "bid_yes", "bid_no"]).copy()
    v["yes_mid"] = (v["bid_yes"] + v["ask_yes"]) / 2.0
    v["d50"] = (v["yes_mid"] - 0.5).abs()
    v = v[((v["ask_yes"] - v["bid_yes"]) <= SPREAD_MAX + 1e-6) & ((v["ask_no"] - v["bid_no"]) <= SPREAD_MAX + 1e-6)].copy()
    main = v.sort_values(["date", "game_key", "series", "player", "d50", "line"]).drop_duplicates(
        ["date", "game_key", "series", "player"]).copy()
    main["nn"] = main["player"].map(norm_name)
    main["team_n"] = main["team"].map(norm_team)
    bmap = {(r.date, r.name_norm): r for r in box_p.itertuples(index=False)}
    bdup = {(r.date, r.name_norm, r.team): r for r in box_p.itertuples(index=False)}
    tmap = {(r.date, r.team): r.opp for r in box_team.itertuples(index=False)}
    pf_cache, tf_cache = {}, {}

    def get_pf(pid, dt):
        k = (str(pid), str(dt))
        if k not in pf_cache:
            pf_cache[k] = player_feats(pid, dt, hist_map)
        return pf_cache[k]

    def get_tf(team, dt):
        k = (norm_team(team), str(dt))
        if k not in tf_cache:
            tf_cache[k] = team_feats(team, dt, td_map)
        return tf_cache[k]

    rows = []
    n_unmatched, n_dnp, n_nofeat = 0, 0, 0
    for r in main.itertuples(index=False):
        br = bmap.get((r.date, r.nn))
        if br is None:
            br = bdup.get((r.date, r.nn, r.team_n))
        if br is None:
            n_unmatched += 1
            continue
        if int(br.dnp) != 0:
            n_dnp += 1
            continue
        team = norm_team(br.team)
        opp = tmap.get((r.date, team), "")
        pf_ = get_pf(br.pid, r.date)
        tf_ = get_tf(team, r.date)
        of_ = get_tf(opp, r.date)
        if pf_ is None or tf_ is None or of_ is None or pf_["prior_n"] < MIN_PRIOR_GAMES:
            n_nofeat += 1
            continue
        base = dict(
            gid=str(r.game_key), date=str(r.date), season="2026-27", pid=str(br.pid),
            player=str(r.player), team=team, opp=opp, grp=pos_group(br.pos), pos=str(br.pos),
            line=float(r.line) if np.isfinite(r.line) else np.nan,
            prior_n=pf_["prior_n"], prior_min=pf_["min"], prior_reb=pf_["reb"], prior_ast=pf_["ast"],
            prior_tpm=pf_["tpm"], prior_tpa=pf_["tpa"], prior_fga=pf_["fga"],
            own_tpa=tf_["tpa_rate"], opp_tpa=of_["tpa_rate"],
            own_tpmr=tf_["tpm_rate"], opp_tpmr=of_["tpm_rate"],
            own_miss3=tf_["miss3_rate"], opp_miss3=of_["miss3_rate"],
            own_poss=tf_["poss"], opp_poss=of_["poss"],
            own_wing=tf_["wing_share"], own_center=tf_["center_share"],
            opp_wing=of_["wing_share"], opp_center=of_["center_share"],
            ticker=str(r.ticker),
        )
        if r.series == "KXNBAREB":
            rec = dict(base)
            rec.update(fair=float((r.bid_yes + r.ask_yes) / 2.0),
                       y=float(r.y_yes), ask=float(r.ask_yes))
            rows.append(("reb", rec))
        else:
            rec = dict(base)
            rec.update(fair=float((r.bid_no + r.ask_no) / 2.0),
                       y=float(1.0 - r.y_yes), ask=float(r.ask_no))
            rows.append(("tpm", rec))
    reb = pd.DataFrame([rec for tag, rec in rows if tag == "reb"])
    tpm = pd.DataFrame([rec for tag, rec in rows if tag == "tpm"])
    # forward legs coverage
    fwd_nba_legs, fwd_all_legs, fwd_nba_dates, fwd_all_dates = 0, 0, 0, 0
    try:
        fw = pd.read_parquet(FWD_PATH, columns=["sport", "date", "market", "side", "entity"])
        fw["date"] = fw["date"].astype(str).str[:10]
        fw_dec = fw[(fw["date"] >= "2026-12-01") & (fw["date"] <= "2026-12-31")]
        fwd_all_legs = int(len(fw_dec))
        fwd_all_dates = int(fw_dec["date"].nunique())
        fw_nba = fw_dec[fw_dec["sport"] == "NBA"]
        fwd_nba_legs = int(len(fw_nba))
        fwd_nba_dates = int(fw_nba["date"].nunique())
    except Exception as e:
        log(f"forward legs coverage read warning: {e}")
    cov = {
        "quote_files": int(len(snaps)),
        "quote_total_rows": total_rows,
        "results_counts": res_counts,
        "settled_tickers": int(meta["ticker"].nunique()),
        "settled_et_dates_dec": int(dec_meta["date"].nunique()),
        "settled_valid_ticker_sides_dec": int(len(valid_dec)),
        "settled_valid_tickers_dec": int(valid_dec["ticker"].nunique()),
        "nba_prop_tickers_dec": int(nba_meta["ticker"].nunique()),
        "nba_prop_dates_dec": int(nba_meta["date"].nunique()),
        "entry_ticker_sides": int(len(entry)),
        "entry_tickers": int(entry["ticker"].nunique()),
        "main_line_tickers": int(len(main)),
        "main_line_unmatched_box": int(n_unmatched),
        "main_line_dnp_excluded": int(n_dnp),
        "main_line_dropped_nofeat": int(n_nofeat),
        "f3_reb_legs": int(len(reb)),
        "f3_tpm_legs": int(len(tpm)),
        "f3_legs_dates": int(main["date"].nunique()),
        "f3_legs_games": int(main["game_key"].nunique()),
        "f3_legs_date_min": str(main["date"].min()) if len(main) else None,
        "f3_legs_date_max": str(main["date"].max()) if len(main) else None,
        "forward_dec_all_legs": fwd_all_legs,
        "forward_dec_all_dates": fwd_all_dates,
        "forward_dec_nba_legs": fwd_nba_legs,
        "forward_dec_nba_dates": fwd_nba_dates,
        "multi_date_gate_15plus": bool(dec_meta["date"].nunique() >= 15 and valid_dec["ticker"].nunique() >= 23000),
        "nba_prop_gate_15plus": bool(main["date"].nunique() >= 15),
    }
    con.close()
    log(f"F3 coverage: quote_rows={total_rows:,}, Dec settled ET dates={cov['settled_et_dates_dec']}, "
        f"valid settled ticker-sides={cov['settled_valid_ticker_sides_dec']:,}, "
        f"NBA prop tickers={cov['nba_prop_tickers_dec']:,}, main lines={len(main):,}, "
        f"reb legs={len(reb):,}, tpm legs={len(tpm):,}, dnp_excluded={n_dnp}, unmatched={n_unmatched}")
    return reb, tpm, cov


# ---------------------------------------------------------------- models
class MarginalModel:
    def __init__(self, role):
        self.role = role
        self.med = None
        self.mu = None
        self.sd = None
        self.clf = None

    def fit(self, X, y):
        X = np.asarray(X, float)
        y = np.asarray(y, float)
        self.med = np.nanmedian(X, axis=0)
        self.med = np.where(np.isfinite(self.med), self.med, 0.0)
        Xi = np.where(np.isfinite(X), X, self.med[None, :])
        self.mu = Xi.mean(axis=0)
        sd = Xi.std(axis=0)
        self.sd = np.where(sd > 1e-9, sd, 1.0)
        self.clf = LogisticRegression(C=0.5, max_iter=1000, solver="lbfgs")
        self.clf.fit((Xi - self.mu) / self.sd, y.astype(int))
        return self

    def predict(self, X):
        X = np.asarray(X, float)
        Xi = np.where(np.isfinite(X), X, self.med[None, :])
        p = self.clf.predict_proba((Xi - self.mu) / self.sd)[:, 1]
        return np.clip(p, 1e-4, 1.0 - 1e-4)


def _arr(df, prefix, col):
    key = prefix + col
    if key not in df.columns:
        return np.full(len(df), np.nan)
    return pd.to_numeric(df[key], errors="coerce").to_numpy(float)


def matrix_A(df, role, prefix=""):
    fair = _arr(df, prefix, "fair")
    prior_reb = _arr(df, prefix, "prior_reb")
    line = _arr(df, prefix, "line")
    prior_min = _arr(df, prefix, "prior_min")
    own_tpa = _arr(df, prefix, "own_tpa")
    opp_tpa = _arr(df, prefix, "opp_tpa")
    opp_miss3 = _arr(df, prefix, "opp_miss3")
    own_wing = _arr(df, prefix, "own_wing")
    opp_wing = _arr(df, prefix, "opp_wing")
    own_center = _arr(df, prefix, "own_center")
    opp_center = _arr(df, prefix, "opp_center")
    own_poss = _arr(df, prefix, "own_poss")
    opp_poss = _arr(df, prefix, "opp_poss")
    cols = [
        logit(fair),
        prior_reb - line,
        prior_reb / np.maximum(prior_min, 1.0) * 36.0,
        own_tpa, opp_tpa, opp_miss3,
    ]
    if role == "WING":
        cols += [own_wing, opp_wing]
    else:
        cols += [own_center, opp_center]
    cols += [(own_poss + opp_poss) / 2.0, prior_min, line]
    return np.column_stack(cols)


def matrix_B(df, prefix=""):
    fair = _arr(df, prefix, "fair")
    prior_tpm = _arr(df, prefix, "prior_tpm")
    prior_tpa = _arr(df, prefix, "prior_tpa")
    line = _arr(df, prefix, "line")
    prior_min = _arr(df, prefix, "prior_min")
    own_tpa = _arr(df, prefix, "own_tpa")
    opp_tpa = _arr(df, prefix, "opp_tpa")
    own_miss3 = _arr(df, prefix, "own_miss3")
    opp_miss3 = _arr(df, prefix, "opp_miss3")
    own_wing = _arr(df, prefix, "own_wing")
    own_center = _arr(df, prefix, "own_center")
    opp_wing = _arr(df, prefix, "opp_wing")
    opp_center = _arr(df, prefix, "opp_center")
    own_poss = _arr(df, prefix, "own_poss")
    opp_poss = _arr(df, prefix, "opp_poss")
    return np.column_stack([
        logit(fair),
        prior_tpm - line,
        prior_tpa / np.maximum(prior_min, 1.0) * 36.0,
        prior_tpm / np.maximum(prior_tpa, 0.1),
        own_tpa, opp_tpa, own_miss3, opp_miss3,
        own_wing, own_center, opp_wing, opp_center,
        (own_poss + opp_poss) / 2.0, prior_min, line,
    ])


def fit_marginals(reb_legs, tpm_legs):
    w = reb_legs[reb_legs["grp"] == "W"].copy()
    c = reb_legs[reb_legs["grp"] == "C"].copy()
    mw = MarginalModel("WING").fit(matrix_A(w, "WING"), w["y"].to_numpy(float))
    mc = MarginalModel("CENTER").fit(matrix_A(c, "CENTER"), c["y"].to_numpy(float))
    mb = MarginalModel("TPM_NO").fit(matrix_B(tpm_legs), tpm_legs["y"].to_numpy(float))
    return {"WING": mw, "CENTER": mc, "TPM_NO": mb}


def marginal_probs(pair_df, mmodels):
    n = len(pair_df)
    qA = np.full(n, np.nan)
    qB = np.full(n, np.nan)
    if n == 0:
        return qA, qB
    role = str(pair_df["family"].iloc[0]) if "family" in pair_df.columns else "WING"
    role_key = "WING" if role.startswith("WING") else "CENTER"
    qA = mmodels[role_key].predict(matrix_A(pair_df, role_key, "A_"))
    qB = mmodels["TPM_NO"].predict(matrix_B(pair_df, "B_"))
    return qA, qB


def pair_feature_matrix(df, role):
    role_share_col = "own_wing_share" if role == "WING" else "own_center_share"
    role_x_col = "A_opp3pa_x_wing" if role == "WING" else "A_opp3pa_x_center"
    cols = [
        logit(df["pA_mkt"].to_numpy(float)),
        logit(df["pB_mkt"].to_numpy(float)),
        pd.to_numeric(df["opp3pa_prior"], errors="coerce").to_numpy(float),
        pd.to_numeric(df["opp_miss3_pressure"], errors="coerce").to_numpy(float),
        pd.to_numeric(df[role_share_col], errors="coerce").to_numpy(float),
        pd.to_numeric(df["A_reb_cushion"], errors="coerce").to_numpy(float),
        pd.to_numeric(df["B_tpm_cushion"], errors="coerce").to_numpy(float),
        pd.to_numeric(df["pace_match"], errors="coerce").to_numpy(float),
        pd.to_numeric(df["A_reb_rate"], errors="coerce").to_numpy(float),
        pd.to_numeric(df["B_tpa_rate"], errors="coerce").to_numpy(float),
        pd.to_numeric(df["B_tpm_pct"], errors="coerce").to_numpy(float),
        pd.to_numeric(df[role_x_col], errors="coerce").to_numpy(float),
    ]
    return np.column_stack(cols)


class CopulaFit:
    def __init__(self, role):
        self.role = role
        self.zcols = ["opp3pa_prior", "own_wing_share" if role == "WING" else "own_center_share"]
        self.mu = None
        self.sd = None
        self.w_reg = None
        self.w_const = None
        self.nu = 5.0
        self.train_rho_mean = None

    def _z(self, df):
        X = df[self.zcols].apply(pd.to_numeric, errors="coerce").to_numpy(float)
        Xi = np.where(np.isfinite(X), X, self.mu[None, :])
        return (Xi - self.mu) / self.sd

    def fit(self, df, qA, qB):
        hitA = pd.to_numeric(df["A_hit"], errors="coerce").to_numpy(float)
        hitB = pd.to_numeric(df["B_hit"], errors="coerce").to_numpy(float)
        X = df[self.zcols].apply(pd.to_numeric, errors="coerce").to_numpy(float)
        self.mu = np.nanmean(X, axis=0)
        self.mu = np.where(np.isfinite(self.mu), self.mu, 0.0)
        sd = np.nanstd(X, axis=0)
        self.sd = np.where(sd > 1e-9, sd, 1.0)
        Z = self._z(df)
        D = np.column_stack([np.ones(len(df)), Z])

        def negll(w):
            rho = np.tanh(D @ w)
            p11 = gauss_copula_joint(qA, qB, rho)
            ll = copula_bernoulli_ll(p11, qA, qB, hitA, hitB)
            return -ll + 0.05 * float(np.sum(np.square(w[1:])))

        res = minimize(negll, np.zeros(D.shape[1]), method="Nelder-Mead",
                       options={"maxiter": 140, "xatol": 1e-3, "fatol": 1e-4})
        self.w_reg = res.x if np.all(np.isfinite(res.x)) else np.zeros(D.shape[1])

        def negll_const(w):
            rho = np.full(len(df), math.tanh(float(w[0])))
            p11 = gauss_copula_joint(qA, qB, rho)
            return -copula_bernoulli_ll(p11, qA, qB, hitA, hitB)

        rc = minimize(negll_const, [0.0], method="Nelder-Mead", options={"maxiter": 80, "xatol": 1e-3})
        self.w_const = float(rc.x[0]) if np.all(np.isfinite(rc.x)) else 0.0
        rho_train = np.tanh(D @ self.w_reg)
        self.train_rho_mean = float(np.mean(rho_train))
        best_nu, best_ll = 5.0, -np.inf
        for nu in [3.0, 4.0, 5.0, 7.0, 10.0, 15.0, 30.0]:
            try:
                p11 = t_copula_joint_vec(qA, qB, rho_train, nu)
                ll = copula_bernoulli_ll(p11, qA, qB, hitA, hitB)
            except Exception:
                ll = -np.inf
            if ll > best_ll:
                best_ll, best_nu = ll, nu
        self.nu = float(best_nu)
        return self

    def predict(self, df, qA, qB):
        Z = self._z(df)
        D = np.column_stack([np.ones(len(df)), Z])
        rho = np.clip(np.tanh(D @ self.w_reg), -0.95, 0.95)
        rho_c = np.full(len(df), math.tanh(self.w_const))
        p_gauss = gauss_copula_joint(qA, qB, rho)
        p_gauss_c = gauss_copula_joint(qA, qB, rho_c)
        p_t = t_copula_joint_vec(qA, qB, rho, self.nu)
        tau = (2.0 / math.pi) * np.arcsin(np.clip(rho, -0.99, 0.99))
        p_clay = archimedean_joint(qA, qB, tau, "clayton")
        p_gumb = archimedean_joint(qA, qB, tau, "gumbel")
        return {
            "PROPOSED_GAUSSIAN_REGIME_COPULA": np.clip(p_gauss, 1e-4, 1.0 - 1e-4),
            "IND_CAL": np.clip(qA * qB, 1e-4, 1.0 - 1e-4),
            "COPULA_GAUSSIAN_CONST": np.clip(p_gauss_c, 1e-4, 1.0 - 1e-4),
            "COPULA_STUDENT_T": np.clip(p_t, 1e-4, 1.0 - 1e-4),
            "COPULA_CLAYTON": np.clip(p_clay, 1e-4, 1.0 - 1e-4),
            "COPULA_GUMBEL": np.clip(p_gumb, 1e-4, 1.0 - 1e-4),
        }


class LogitPairModel:
    def __init__(self, role):
        self.role = role
        self.med = None
        self.mu = None
        self.sd = None
        self.clf = None

    def fit(self, df):
        X = pair_feature_matrix(df, self.role)
        y = pd.to_numeric(df["y"], errors="coerce").to_numpy(float)
        self.med = np.nanmedian(X, axis=0)
        self.med = np.where(np.isfinite(self.med), self.med, 0.0)
        Xi = np.where(np.isfinite(X), X, self.med[None, :])
        self.mu = Xi.mean(axis=0)
        sd = Xi.std(axis=0)
        self.sd = np.where(sd > 1e-9, sd, 1.0)
        self.clf = LogisticRegression(C=0.5, max_iter=1000, solver="lbfgs")
        self.clf.fit((Xi - self.mu) / self.sd, y.astype(int))
        return self

    def predict(self, df):
        X = pair_feature_matrix(df, self.role)
        Xi = np.where(np.isfinite(X), X, self.med[None, :])
        p = self.clf.predict_proba((Xi - self.mu) / self.sd)[:, 1]
        return np.clip(p, 1e-4, 1.0 - 1e-4)


def fit_pair_bundle(reb_legs, tpm_legs, rev_pairs_wing, rev_pairs_center):
    mmodels = fit_marginals(reb_legs, tpm_legs)
    cfits, lfits, summaries = {}, {}, {}
    for role, df in [("WING", rev_pairs_wing), ("CENTER", rev_pairs_center)]:
        if len(df) < 10:
            cfits[role] = None
            lfits[role] = None
            continue
        qA, qB = marginal_probs(df, mmodels)
        cf = CopulaFit(role).fit(df, qA, qB)
        lf = LogitPairModel(role).fit(df)
        cfits[role] = cf
        lfits[role] = lf
        summaries[role] = {
            "n_train_pairs": int(len(df)),
            "w_reg": [float(x) for x in cf.w_reg],
            "w_const": float(cf.w_const),
            "nu_student_t": float(cf.nu),
            "train_rho_mean": float(cf.train_rho_mean),
            "zcols": cf.zcols,
            "logit_coef": [float(x) for x in lf.clf.coef_[0]],
            "logit_intercept": float(lf.clf.intercept_[0]),
        }
    return {"marginals": mmodels, "copulas": cfits, "logits": lfits, "summary": summaries}


def predict_pair_bundle(df, bundle):
    if len(df) == 0:
        return {}, np.array([]), np.array([])
    role = "WING" if str(df["family"].iloc[0]).startswith("WING") else "CENTER"
    qA, qB = marginal_probs(df, bundle["marginals"])
    preds = {}
    if bundle["copulas"].get(role) is not None:
        preds.update(bundle["copulas"][role].predict(df, qA, qB))
        preds["T2735U_LOGIT_PAIR"] = bundle["logits"][role].predict(df)
    else:
        preds["PROPOSED_GAUSSIAN_REGIME_COPULA"] = np.clip(qA * qB, 1e-4, 1.0 - 1e-4)
        preds["IND_CAL"] = np.clip(qA * qB, 1e-4, 1.0 - 1e-4)
        for k in MODEL_NAMES[2:]:
            preds[k] = np.clip(qA * qB, 1e-4, 1.0 - 1e-4)
    for k in MODEL_NAMES:
        if k not in preds:
            preds[k] = np.clip(qA * qB, 1e-4, 1.0 - 1e-4)
    return preds, qA, qB


def model_summary(bundle):
    return sanitize(bundle.get("summary", {})) if bundle else {}


# ---------------------------------------------------------------- evaluation helpers
def _cluster_codes(clusters):
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str), sort=False)
    return codes, len(uniq)


def _percentile_ci(draws):
    d = np.asarray(draws, float)
    d = d[np.isfinite(d)]
    if len(d) < 2:
        return [None, None]
    return [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))]


def cluster_boot_ratio(num, den, clusters, seed=0, B=B_BOOT):
    """Bootstrap ratio mean(num)/mean(den) over clusters; p_le0 one-sided."""
    num = np.asarray(num, float)
    den = np.asarray(den, float)
    ok = np.isfinite(num) & np.isfinite(den)
    num, den = num[ok], den[ok]
    cl = np.asarray(clusters, dtype=object)[ok]
    n = len(num)
    if n == 0:
        return {"n": 0, "ratio": None, "ci95": [None, None], "p_le0": None, "n_clusters": 0}
    codes, C = _cluster_codes(cl)
    point = float(num.sum() / den.sum()) if den.sum() > 0 else None
    if C < 2:
        return {"n": int(n), "ratio": point, "ci95": [None, None], "p_le0": None, "n_clusters": int(C)}
    sn = np.bincount(codes, weights=num, minlength=C)
    sd = np.bincount(codes, weights=den, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    nb = sn[idx].sum(axis=1)
    db = sd[idx].sum(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        draws = np.where(db > 0, nb / db, np.nan)
    p_le0 = (np.sum(draws <= 0.0) + 1.0) / (np.isfinite(draws).sum() + 1.0)
    return {"n": int(n), "ratio": point, "ci95": _percentile_ci(draws),
            "p_le0": float(p_le0), "n_clusters": int(C)}


def cluster_boot_lift(y, p, clusters, seed=0, B=B_BOOT):
    """Bootstrap lift = mean(y)/mean(p); p_le1 one-sided."""
    y = np.asarray(y, float)
    p = np.asarray(p, float)
    ok = np.isfinite(y) & np.isfinite(p)
    y, p = y[ok], p[ok]
    cl = np.asarray(clusters, dtype=object)[ok]
    n = len(y)
    if n == 0:
        return {"n": 0, "lift": None, "ci95": [None, None], "p_le1": None}
    codes, C = _cluster_codes(cl)
    point = float(y.mean() / p.mean()) if p.mean() > 0 else None
    if C < 2:
        return {"n": int(n), "lift": point, "ci95": [None, None], "p_le1": None}
    sy = np.bincount(codes, weights=y, minlength=C)
    sp = np.bincount(codes, weights=p, minlength=C)
    sn = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    yb = sy[idx].sum(axis=1)
    pb = sp[idx].sum(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        draws = np.where(pb > 0, yb / pb, np.nan)
    p_le1 = (np.sum(draws <= 1.0) + 1.0) / (np.isfinite(draws).sum() + 1.0)
    return {"n": int(n), "lift": point, "ci95": _percentile_ci(draws), "p_le1": float(p_le1)}


def brier_ll_rows(y, p):
    p = np.clip(np.asarray(p, float), 1e-12, 1.0 - 1e-12)
    y = np.asarray(y, float)
    return (y - p) ** 2, -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def eval_predictions_boot(df, preds, seed=0, B=B_BOOT):
    """Point metrics + clustered bootstrap deltas vs B1 for all models."""
    n = len(df)
    if n == 0:
        return {"n": 0, "models": {}}
    y = pd.to_numeric(df["y"], errors="coerce").to_numpy(float)
    pB1 = np.clip(pd.to_numeric(df["p_B1"], errors="coerce").to_numpy(float), 1e-4, 1.0 - 1e-4)
    bB1, lB1 = brier_ll_rows(y, pB1)
    tail_mask = pB1 >= np.quantile(pB1, 0.75) if n >= 8 else np.ones(n, dtype=bool)
    gids = df["gid"].astype(str).to_numpy()
    dates = df["date"].astype(str).to_numpy()
    out = {"n": int(n), "n_games": int(pd.Series(gids).nunique()),
           "n_dates": int(pd.Series(dates).nunique()),
           "hit_rate": float(y.mean()), "mean_p_B1": float(pB1.mean()),
           "brier_B1": float(bB1.mean()), "logloss_B1": float(lB1.mean()),
           "tail_brier_B1": float(bB1[tail_mask].mean()), "models": {}}
    for m in MODEL_NAMES:
        if m not in preds:
            continue
        p = np.clip(np.asarray(preds[m], float), 1e-4, 1.0 - 1e-4)
        bm, lm = brier_ll_rows(y, p)
        db = bm - bB1
        dl = lm - lB1
        dt_full = np.where(tail_mask, db, 0.0)
        rec = {
            "mean_p": float(p.mean()),
            "brier": float(bm.mean()), "logloss": float(lm.mean()),
            "tail_brier": float(bm[tail_mask].mean()),
            "delta_brier": float(db.mean()), "delta_logloss": float(dl.mean()),
            "delta_tail_brier": float(db[tail_mask].mean()),
        }
        for cname, cl in [("gid", gids), ("date", dates)]:
            codes, C = _cluster_codes(cl)
            if C < 2:
                rec[f"ci_{cname}"] = {"brier": [None, None], "logloss": [None, None], "tail_brier": [None, None]}
                rec[f"p_{cname}"] = {"brier": None, "logloss": None, "tail_brier": None}
                continue
            cnt_all = np.bincount(codes, minlength=C).astype(float)
            cnt_tail = np.bincount(codes, weights=tail_mask.astype(float), minlength=C)
            sum_db = np.bincount(codes, weights=db, minlength=C)
            sum_dl = np.bincount(codes, weights=dl, minlength=C)
            sum_dt = np.bincount(codes, weights=dt_full, minlength=C)
            rng = np.random.default_rng(seed + (11 if cname == "gid" else 23))
            idx = rng.integers(0, C, size=(B, C))
            den_all = cnt_all[idx].sum(axis=1)
            den_tail = cnt_tail[idx].sum(axis=1)
            with np.errstate(divide="ignore", invalid="ignore"):
                bdraws = sum_db[idx].sum(axis=1) / den_all
                ldraws = sum_dl[idx].sum(axis=1) / den_all
                tdraws = np.where(den_tail > 0, sum_dt[idx].sum(axis=1) / den_tail, np.nan)
            rec[f"ci_{cname}"] = {
                "brier": _percentile_ci(bdraws),
                "logloss": _percentile_ci(ldraws),
                "tail_brier": _percentile_ci(tdraws),
            }
            rec[f"p_{cname}"] = {
                "brier": float((np.sum(bdraws >= 0.0) + 1.0) / (np.isfinite(bdraws).sum() + 1.0)),
                "logloss": float((np.sum(ldraws >= 0.0) + 1.0) / (np.isfinite(ldraws).sum() + 1.0)),
                "tail_brier": float((np.sum(tdraws >= 0.0) + 1.0) / (np.isfinite(tdraws).sum() + 1.0)),
            }
        out["models"][m] = rec
    return out


def corr_slope_boot(df, xcol, ycol, seed=0, B=B_BOOT):
    d = df[["gid", xcol, ycol]].copy()
    for c in [xcol, ycol]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d = d[np.isfinite(d[xcol]) & np.isfinite(d[ycol])].reset_index(drop=True)
    if len(d) < 10:
        return {"n": int(len(d)), "insufficient": True}
    x = d[xcol].to_numpy(float)
    y = d[ycol].to_numpy(float)
    codes, C = _cluster_codes(d["gid"].astype(str).to_numpy())

    def stats(xv, yv, w):
        w = np.asarray(w, float)
        sw = w.sum()
        mx = (w * xv).sum() / sw
        my = (w * yv).sum() / sw
        cov = (w * (xv - mx) * (yv - my)).sum() / sw
        vx = (w * (xv - mx) ** 2).sum() / sw
        vy = (w * (yv - my) ** 2).sum() / sw
        r = cov / math.sqrt(max(vx * vy, 1e-18))
        slope = cov / max(vx, 1e-18)
        return float(r), float(slope)

    w0 = np.ones(len(d))
    r0, sl0 = stats(x, y, w0)
    q33, q67 = np.quantile(x, [1 / 3, 2 / 3])
    hi = (x >= q67).astype(float)
    lo = (x <= q33).astype(float)
    hi_mean = float(y[hi > 0].mean()) if hi.sum() > 0 else None
    lo_mean = float(y[lo > 0].mean()) if lo.sum() > 0 else None
    diff0 = (hi_mean - lo_mean) if (hi_mean is not None and lo_mean is not None) else None
    # cluster sufficient sums for boot
    def csum(v):
        return np.bincount(codes, weights=v, minlength=C)
    cnt = csum(np.ones(len(d)))
    sx, sy = csum(x), csum(y)
    sxx, syy, sxy = csum(x * x), csum(y * y), csum(x * y)
    shi, shiy, shiw = csum(hi), csum(hi * y), csum(hi)
    slo, sloy, slow = csum(lo), csum(lo * y), csum(lo)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    nb = cnt[idx].sum(axis=1)
    xb, yb = sx[idx].sum(axis=1) / nb, sy[idx].sum(axis=1) / nb
    xxb, yyb, xyb = sxx[idx].sum(axis=1) / nb, syy[idx].sum(axis=1) / nb, sxy[idx].sum(axis=1) / nb
    covb = xyb - xb * yb
    vxb = xxb - xb * xb
    vyb = yyb - yb * yb
    with np.errstate(divide="ignore", invalid="ignore"):
        rb = covb / np.sqrt(np.maximum(vxb * vyb, 1e-18))
        slb = covb / np.maximum(vxb, 1e-18)
    hw = shi[idx].sum(axis=1)
    lw = slo[idx].sum(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        hm = np.where(hw > 0, shiy[idx].sum(axis=1) / hw, np.nan)
        lm = np.where(lw > 0, sloy[idx].sum(axis=1) / lw, np.nan)
        diffb = hm - lm
    return {
        "n": int(len(d)), "n_games": int(C),
        "corr": r0, "corr_ci95": _percentile_ci(rb),
        "slope_per_1_sd": float(sl0 * x.std(ddof=1)),
        "slope_ci95": _percentile_ci(slb * x.std(ddof=1)),
        "tercile_low": float(q33), "tercile_high": float(q67),
        "high_mean": hi_mean, "low_mean": lo_mean, "high_minus_low": diff0,
        "high_minus_low_ci95": _percentile_ci(diffb),
    }


def pair_lift_stats(df, cuts, seed=0, B=B_BOOT):
    y = pd.to_numeric(df["y"], errors="coerce").to_numpy(float)
    p = pd.to_numeric(df["p_B1"], errors="coerce").to_numpy(float)
    x = pd.to_numeric(df["opp3pa_prior"], errors="coerce").to_numpy(float)
    gids = df["gid"].astype(str).to_numpy()
    dates = df["date"].astype(str).to_numpy()
    out = {}
    sets = {"ALL": np.ones(len(df), dtype=bool)}
    if cuts and len(df):
        sets["HIGH_OPP3PA"] = x >= cuts[1]
        sets["LOW_OPP3PA"] = x <= cuts[0]
    for tag, mask in sets.items():
        if mask.sum() == 0:
            out[tag] = {"n": 0, "insufficient": True}
            continue
        lift_g = cluster_boot_lift(y[mask], p[mask], gids[mask], seed=seed + 101)
        lift_d = cluster_boot_lift(y[mask], p[mask], dates[mask], seed=seed + 202)
        out[tag] = {
            "n": int(mask.sum()), "n_games": int(pd.Series(gids[mask]).nunique()),
            "n_dates": int(pd.Series(dates[mask]).nunique()),
            "hit_A": float(pd.to_numeric(df.loc[mask, "A_hit"], errors="coerce").mean()),
            "hit_B": float(pd.to_numeric(df.loc[mask, "B_hit"], errors="coerce").mean()),
            "joint_hit": float(y[mask].mean()), "mean_B1": float(p[mask].mean()),
            "lift": lift_g["lift"], "lift_ci95_gid": lift_g["ci95"],
            "lift_ci95_date": lift_d["ci95"], "p_le1_gid": lift_g["p_le1"],
        }
    return out


# ---------------------------------------------------------------- empirical & shadow
def empirical_box(tg_emp, td_map):
    d = tg_emp.copy()
    d["date"] = d["date"].astype(str).str[:10]
    cache = {}
    for i, r in enumerate(d.itertuples(index=False)):
        k = (r.opp, r.date)
        if k not in cache:
            cache[k] = team_feats(r.opp, r.date, td_map)
        tf = cache[k]
        if tf is not None:
            d.at[i, "opp_prior_tpa_rate"] = tf["tpa_rate"]
            d.at[i, "opp_prior_miss3_rate"] = tf["miss3_rate"]
    # note: itertuples iteration uses original index; ensure alignment
    # rebuild arrays safely
    prior_tpa, prior_miss = [], []
    for r in d.itertuples(index=False):
        k = (r.opp, r.date)
        tf = cache.get(k)
        prior_tpa.append(tf["tpa_rate"] if tf is not None else np.nan)
        prior_miss.append(tf["miss3_rate"] if tf is not None else np.nan)
    d["opp_prior_tpa_rate"] = prior_tpa
    d["opp_prior_miss3_rate"] = prior_miss
    eras = {
        "historical_2023_24_to_2025_26": d[(d["date"] >= "2023-10-24") & (d["date"] <= "2026-06-30")].copy(),
        "box_2026_27_Nov18_Dec23": d[(d["date"] >= "2026-11-18") & (d["date"] <= "2026-12-31")].copy(),
    }
    out = {"note": "Team-game regressions use ET game dates; causal prior opponent 3PA is strictly earlier ET dates (rolling last 8), realized opponent terms are same-game box/team totals.", "eras": {}}
    seed_i = 0
    for era, sub in eras.items():
        res = {"n_team_games": int(len(sub)), "n_games": int(sub["gid"].nunique()),
               "n_dates": int(sub["date"].nunique()), "tests": {}}
        specs = [
            ("wing_share_vs_opp_real_tpa_rate", "opp_real_tpa_rate", "wing_share"),
            ("center_share_vs_opp_real_tpa_rate", "opp_real_tpa_rate", "center_share"),
            ("wing_share_vs_opp_real_miss3", "opp_real_miss3", "wing_share"),
            ("center_share_vs_opp_real_miss3", "opp_real_miss3", "center_share"),
            ("wing_share_vs_opp_prior_tpa_rate", "opp_prior_tpa_rate", "wing_share"),
            ("center_share_vs_opp_prior_tpa_rate", "opp_prior_tpa_rate", "center_share"),
        ]
        for name, xc, yc in specs:
            seed_i += 1
            res["tests"][name] = corr_slope_boot(sub, xc, yc, seed=SEED + 900 + seed_i)
        out["eras"][era] = res
    return out


def run_shadow_maker(f3_wing, f3_center, box_p):
    import sys
    sys.path.insert(0, RUN)
    import maker_fill_simulator as MS
    sh = MS.standardize_shadow_cache(SHADOW_SIM)
    sh["spread"] = pd.to_numeric(sh["spread"], errors="coerce")
    sh["minutes_to_tip"] = pd.to_numeric(sh["minutes_to_tip"], errors="coerce")
    sh["hit"] = pd.to_numeric(sh["hit"], errors="coerce").fillna(0).astype(int)
    sh["slate_date"] = sh["slate_date"].astype(str)
    sh["gid"] = sh["gid"].astype(str)
    sh["side_l"] = sh["side"].astype(str).str.lower()
    nba = sh[(sh["sport"] == "NBA") & (sh["series"].isin(["KXNBAREB", "KXNBA3PT"])) &
             (sh["spread"] <= SPREAD_MAX + 1e-6) & (sh["minutes_to_tip"] > 0)].copy()
    con = duckdb.connect()
    meta = con.sql(f"""
        SELECT ticker, any_value(player) player, any_value(team) team,
               any_value(series) series, any_value(line) line
        FROM read_parquet('{SNAP_GLOB}', union_by_name=true)
        WHERE series IN ('KXNBAREB','KXNBA3PT')
        GROUP BY ticker
    """).fetchdf()
    con.close()
    nba = nba.merge(meta, on="ticker", how="left", suffixes=("", "_q"))
    nba["nn"] = nba["player"].map(norm_name)
    bmap = {(r.date, r.name_norm): r for r in box_p.itertuples(index=False)}
    grps, poss, teams, opps, dnps = [], [], [], [], []
    for r in nba.itertuples(index=False):
        br = bmap.get((r.slate_date, r.nn))
        if br is not None:
            grps.append(pos_group(br.pos))
            poss.append(str(br.pos))
            teams.append(norm_team(br.team))
            opps.append(norm_team(getattr(br, "opp", "")))
            dnps.append(int(br.dnp))
        else:
            grps.append("?")
            poss.append("")
            teams.append(norm_team(getattr(r, "team", "")))
            opps.append("")
            dnps.append(0)
    nba["grp"] = grps
    nba["box_pos"] = poss
    nba["box_team"] = teams
    nba["box_opp"] = opps
    nba["dnp"] = dnps
    nba = nba[(nba["dnp"] == 0) & (nba["grp"] != "?")].copy()
    cells = {
        "ALL_NBA_PROP": nba,
        "WING_REB_YES": nba[(nba["series"] == "KXNBAREB") & (nba["side_l"] == "yes") & (nba["grp"] == "W")].copy(),
        "CENTER_REB_YES": nba[(nba["series"] == "KXNBAREB") & (nba["side_l"] == "yes") & (nba["grp"] == "C")].copy(),
        "OPP_TPM_NO": nba[(nba["series"] == "KXNBA3PT") & (nba["side_l"] == "no")].copy(),
    }
    out = {"shadow_cache_rows": int(len(sh)), "shadow_nba_rows": int(len(nba)),
           "shadow_dates": sorted(nba["slate_date"].dropna().unique().tolist()),
           "shadow_games": int(nba["gid"].nunique()) if len(nba) else 0,
           "cells": {}, "matched_canonical": {}}
    for k, sub in cells.items():
        if len(sub) == 0:
            out["cells"][k] = {"n": 0, "insufficient": True}
            continue
        c_out = {"n": int(len(sub)), "n_fills_bid": int(sub["fill_bid"].sum()),
                 "n_fills_1c": int(sub["fill_1c"].sum()),
                 "dates": int(sub["slate_date"].nunique()), "games": int(sub["gid"].nunique())}
        for tag, lim, fill in [("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")]:
            st = MS.cell_stats(sub, lim, fill, B=B_BOOT, seed=SEED + 300 + len(out["cells"]) * 10 + (0 if tag == "bid" else 1), include_date=True)
            if st is None:
                continue
            pt = st["point"]
            c_out[tag] = {
                "point": {k2: pt.get(k2) for k2 in ["n", "n_fill", "fill_rate", "y_all", "y_fill", "adverse_vs_all", "roi_fill_ceil", "tail_bust_rate", "p_roi_fill_pos"]},
                "ci_gid": {k2: st.get("ci_gid", {}).get(k2) for k2 in ["roi_fill_ceil", "adverse_vs_all", "y_fill"]},
                "ci_date": {k2: st.get("ci_date", {}).get(k2) for k2 in ["roi_fill_ceil", "adverse_vs_all", "y_fill"]},
                "p_gid": st.get("ci_gid", {}).get("p_roi_fill_pos"),
                "p_date": st.get("ci_date", {}).get("p_roi_fill_pos"),
            }
        out["cells"][k] = c_out
    # canonical F3 pair shadow match: require both leg tickers present on same shadow date
    sh_key = {(str(r.ticker), str(r.side_l)): r for r in nba.itertuples(index=False)}
    def match_pairs(pair_df, tag):
        if len(pair_df) == 0 or "A_ticker" not in pair_df.columns:
            return {"n_pairs": 0, "n_matched": 0}
        recs = []
        for r in pair_df.itertuples(index=False):
            a = sh_key.get((str(r.A_ticker), "yes"))
            b = sh_key.get((str(r.B_ticker), "no"))
            if a is None or b is None:
                continue
            if str(a.slate_date) != str(r.date) or str(b.slate_date) != str(r.date):
                continue
            recs.append({
                "gid": str(r.gid), "date": str(r.date), "pair_role": tag,
                "L_A": float(a.L_bid), "fill_A": int(a.fill_bid), "hit_A": float(a.hit),
                "L_B": float(b.L_bid), "fill_B": int(b.fill_bid), "hit_B": float(b.hit),
                "L1_A": float(a.L_1c), "fill1_A": int(a.fill_1c),
                "L1_B": float(b.L_1c), "fill1_B": int(b.fill_1c),
                "ask_A": float(a.ask), "ask_B": float(b.ask),
            })
        if not recs:
            return {"n_pairs": int(len(pair_df)), "n_matched": 0}
        m = pd.DataFrame(recs)
        m["cost_A"] = m["L_A"] + maker_fee(m["L_A"])
        m["cost_B"] = m["L_B"] + maker_fee(m["L_B"])
        m["cost"] = m["cost_A"] + m["cost_B"]
        m["payoff"] = m["hit_A"] + m["hit_B"]
        m["both_fill"] = (m["fill_A"] == 1) & (m["fill_B"] == 1)
        m["cost1_A"] = m["L1_A"] + maker_fee(m["L1_A"])
        m["cost1_B"] = m["L1_B"] + maker_fee(m["L1_B"])
        m["cost1"] = m["cost1_A"] + m["cost1_B"]
        m["both_fill1"] = (m["fill1_A"] == 1) & (m["fill1_B"] == 1)
        res = {"n_pairs": int(len(pair_df)), "n_matched": int(len(m)),
               "dates": int(m["date"].nunique()), "games": int(m["gid"].nunique()),
               "n_both_fill_bid": int(m["both_fill"].sum()),
               "n_both_fill_1c": int(m["both_fill1"].sum()),
               "adverse_vs_all_bid": None, "roi_both_fill_bid": None,
               "adverse_vs_all_1c": None, "roi_both_fill_1c": None}
        for tag2, fillcol, costcol in [("bid", "both_fill", "cost"), ("1c", "both_fill1", "cost1")]:
            f = m[fillcol].to_numpy(bool)
            if f.sum() > 0:
                res[f"adverse_vs_all_{tag2}"] = float(m.loc[f, "payoff"].mean() - m["payoff"].mean())
                roi = cluster_boot_ratio((m.loc[f, "payoff"] - m.loc[f, costcol]).to_numpy(float),
                                         m.loc[f, costcol].to_numpy(float), m.loc[f, "gid"].astype(str).to_numpy(),
                                         seed=SEED + 510 + (0 if tag2 == "bid" else 1))
                roi_d = cluster_boot_ratio((m.loc[f, "payoff"] - m.loc[f, costcol]).to_numpy(float),
                                           m.loc[f, costcol].to_numpy(float), m.loc[f, "date"].astype(str).to_numpy(),
                                           seed=SEED + 520 + (0 if tag2 == "bid" else 1))
                res[f"roi_both_fill_{tag2}"] = roi
                res[f"roi_both_fill_{tag2}_date"] = roi_d
        out["matched_canonical"][tag] = res
        return res
    match_pairs(f3_wing, "WING")
    match_pairs(f3_center, "CENTER")
    return out


# ---------------------------------------------------------------- main evaluation
def add_metric_formal(formal, ev, fold_label, cell, family_label):
    if ev is None or ev.get("n", 0) < MIN_CELL_N:
        return
    for model in MODEL_NAMES:
        rec = ev.get("models", {}).get(model)
        if rec is None:
            continue
        for metric in ["brier", "logloss", "tail_brier"]:
            b1key = {"brier": "brier_B1", "logloss": "logloss_B1", "tail_brier": "tail_brier_B1"}[metric]
            for cluster in ["gid", "date"]:
                praw = rec.get(f"p_{cluster}", {}).get(metric)
                ci = rec.get(f"ci_{cluster}", {}).get(metric)
                if praw is None or not np.isfinite(praw):
                    continue
                formal.append({
                    "id": f"{fold_label}|{cell}|{model}|{metric}|{cluster}",
                    "family": family_label, "fold": fold_label, "cell": cell,
                    "model": model, "metric": metric, "cluster": cluster,
                    "n": int(ev["n"]), "metric_val": rec.get(metric),
                    "b1_val": ev.get(b1key), "delta": rec.get("delta_" + metric),
                    "ci95": ci, "p_raw": float(praw),
                })


def add_roi_formal(formal, cell, tag, df, cost, payoff, model="PROPOSED_GAUSSIAN_REGIME_COPULA", seed=0):
    n = len(df)
    res = {"n": int(n), "tag": tag, "cell": cell}
    if n < MIN_ROI_N:
        res["insufficient"] = True
        return res
    cost = np.asarray(cost, float)
    payoff = np.asarray(payoff, float)
    profit = payoff - cost
    res["n_games"] = int(df["gid"].nunique())
    res["n_dates"] = int(df["date"].nunique())
    res["cost_sum"] = float(cost.sum())
    res["cost_mean"] = float(cost.mean())
    res["hit_rate"] = float(payoff.mean())
    rg = cluster_boot_ratio(profit, cost, df["gid"].astype(str).to_numpy(), seed=seed + 31)
    rd = cluster_boot_ratio(profit, cost, df["date"].astype(str).to_numpy(), seed=seed + 37)
    res["roi"] = rg["ratio"]
    res["ci95_gid"] = rg["ci95"]
    res["ci95_date"] = rd["ci95"]
    res["p_le0_gid"] = rg["p_le0"]
    res["p_le0_date"] = rd["p_le0"]
    if res["roi"] is not None and len(df) >= MIN_ROI_N:
        for cluster, rr, ss in [("gid", rg, seed + 31), ("date", rd, seed + 37)]:
            formal.append({
                "id": f"F3|{cell}|{tag}|roi|{cluster}",
                "family": "F3_ROI", "fold": "F3", "cell": cell,
                "model": model, "metric": "roi", "cluster": cluster,
                "n": int(n), "metric_val": rr["ratio"], "b1_val": None,
                "delta": rr["ratio"], "ci95": rr["ci95"],
                "p_raw": rr["p_le0"],
            })
    return res


def cell_mask(df, cuts):
    x = pd.to_numeric(df["opp3pa_prior"], errors="coerce").to_numpy(float)
    return x


def main_core():
    box_p, box_team = parse_nba_box_et()
    hist = build_histories(box_p, box_team)
    hist_map, td_map = hist["HIST"], hist["TD"]
    tg_all, tg_emp = hist["tg_all"], hist["tg_emp"]
    emp_box = empirical_box(tg_emp, td_map)
    log("empirical box coupling computed")
    reb_legs, tpm_legs, hist_audit = build_hist_legs(hist_map, td_map)
    hist_wing = build_canonical_pairs(reb_legs[reb_legs["grp"] == "W"], tpm_legs, "WING")
    hist_center = build_canonical_pairs(reb_legs[reb_legs["grp"] == "C"], tpm_legs, "CENTER")
    log(f"Historical canonical pairs: wing={len(hist_wing):,}, center={len(hist_center):,}; "
        f"by season wing={hist_wing.groupby('season').size().to_dict() if len(hist_wing) else {}} "
        f"center={hist_center.groupby('season').size().to_dict() if len(hist_center) else {}}")

    f3_reb, f3_tpm, f3_cov = load_f3_panel(hist_map, td_map, box_p, box_team)
    f3_wing = build_canonical_pairs(f3_reb[f3_reb["grp"] == "W"], f3_tpm, "WING", has_ticker=True)
    f3_center = build_canonical_pairs(f3_reb[f3_reb["grp"] == "C"], f3_tpm, "CENTER", has_ticker=True)
    for df_ in (f3_wing, f3_center):
        if len(df_) == 0:
            continue
        ok = np.isfinite(pd.to_numeric(df_["A_ask"], errors="coerce")) & np.isfinite(pd.to_numeric(df_["B_ask"], errors="coerce")) & \
             (pd.to_numeric(df_["A_ask"], errors="coerce") > 0) & (pd.to_numeric(df_["A_ask"], errors="coerce") < 1) & \
             (pd.to_numeric(df_["B_ask"], errors="coerce") > 0) & (pd.to_numeric(df_["B_ask"], errors="coerce") < 1)
        df_.drop(df_[~ok].index, inplace=True)
        df_.reset_index(drop=True, inplace=True)
    f3_cov["f3_wing_pairs"] = int(len(f3_wing))
    f3_cov["f3_center_pairs"] = int(len(f3_center))
    f3_cov["f3_wing_pair_dates"] = int(f3_wing["date"].nunique()) if len(f3_wing) else 0
    f3_cov["f3_wing_pair_games"] = int(f3_wing["gid"].nunique()) if len(f3_wing) else 0
    f3_cov["f3_center_pair_dates"] = int(f3_center["date"].nunique()) if len(f3_center) else 0
    f3_cov["f3_center_pair_games"] = int(f3_center["gid"].nunique()) if len(f3_center) else 0
    log(f"F3 canonical pairs: wing={len(f3_wing):,} ({f3_cov['f3_wing_pair_dates']} dates, {f3_cov['f3_wing_pair_games']} games), "
        f"center={len(f3_center):,}")

    cuts_full = None
    if len(hist_wing) >= 30:
        x = pd.to_numeric(hist_wing["opp3pa_prior"], errors="coerce").dropna()
        cuts_full = (float(x.quantile(1 / 3)), float(x.quantile(2 / 3)))
    empirical_pair = {
        "cuts_full_hist_wing_q33_q67": cuts_full,
        "historical_wing": pair_lift_stats(hist_wing, cuts_full, seed=SEED + 1) if len(hist_wing) else {},
        "historical_center": pair_lift_stats(hist_center, cuts_full, seed=SEED + 2) if len(hist_center) else {},
        "f3_wing": pair_lift_stats(f3_wing, cuts_full, seed=SEED + 3) if len(f3_wing) else {},
        "f3_center": pair_lift_stats(f3_center, cuts_full, seed=SEED + 4) if len(f3_center) else {},
    }

    formal = []
    hist_folds = {}
    for fi, fold in enumerate(FOLDS):
        fn, tr_s, te_s = fold["name"], fold["train"], fold["test"]
        tr_wing = hist_wing[hist_wing["season"].isin(tr_s)].copy()
        tr_center = hist_center[hist_center["season"].isin(tr_s)].copy()
        te_wing = hist_wing[hist_wing["season"] == te_s].copy()
        te_center = hist_center[hist_center["season"] == te_s].copy()
        ov_gid = len(set(tr_wing["gid"]).intersection(set(te_wing["gid"])))
        ov_date = len(set(tr_wing["date"]).intersection(set(te_wing["date"])))
        assert ov_gid == 0 and ov_date == 0, f"{fn} split leakage gid={ov_gid} date={ov_date}"
        tr_reb = reb_legs[reb_legs["season"].isin(tr_s)].copy()
        tr_tpm = tpm_legs[tpm_legs["season"].isin(tr_s)].copy()
        bundle = fit_pair_bundle(tr_reb, tr_tpm, tr_wing, tr_center)
        q33, q67 = (float("nan"), float("nan"))
        if len(tr_wing) >= 30:
            xx = pd.to_numeric(tr_wing["opp3pa_prior"], errors="coerce").dropna()
            q33, q67 = float(xx.quantile(1 / 3)), float(xx.quantile(2 / 3))
        cuts = (q33, q67)
        fold_out = {"train_seasons": tr_s, "test_season": te_s,
                    "n_train_wing": int(len(tr_wing)), "n_train_center": int(len(tr_center)),
                    "n_test_wing": int(len(te_wing)), "n_test_center": int(len(te_center)),
                    "gid_overlap": int(ov_gid), "date_overlap": int(ov_date),
                    "cuts_q33_q67": [q33, q67], "bundle_summary": model_summary(bundle),
                    "cells": {}}
        cell_specs = []
        if len(te_wing):
            preds_w, qAw, qBw = predict_pair_bundle(te_wing, bundle)
            xw = pd.to_numeric(te_wing["opp3pa_prior"], errors="coerce").to_numpy(float)
            cell_specs.append(("WING_ALL", te_wing, preds_w, np.ones(len(te_wing), bool)))
            cell_specs.append(("WING_HIGH_OPP3PA", te_wing, preds_w, xw >= q67))
            cell_specs.append(("WING_LOW_OPP3PA", te_wing, preds_w, xw <= q33))
        if len(te_center):
            preds_c, qAc, qBc = predict_pair_bundle(te_center, bundle)
            xc = pd.to_numeric(te_center["opp3pa_prior"], errors="coerce").to_numpy(float)
            cell_specs.append(("CENTER_ALL", te_center, preds_c, np.ones(len(te_center), bool)))
            cell_specs.append(("CENTER_HIGH_OPP3PA", te_center, preds_c, xc >= q67))
        ci = 0
        for cell, base_df, base_preds, mask in cell_specs:
            ci += 1
            sub = base_df.loc[mask].reset_index(drop=True)
            if len(sub) == 0:
                fold_out["cells"][cell] = {"n": 0, "insufficient": True}
                continue
            psub = {m: np.asarray(base_preds[m])[mask] for m in base_preds}
            ev = eval_predictions_boot(sub, psub, seed=SEED + 1000 * fi + 50 * ci)
            add_metric_formal(formal, ev, fn, cell, "HIST")
            fold_out["cells"][cell] = ev
            pm = ev.get("models", {}).get("PROPOSED_GAUSSIAN_REGIME_COPULA", {})
            log(f"{fn} {cell}: n={ev['n']} B1_brier={ev['brier_B1']:.4f} "
                f"prop_brier={pm.get('brier')} dBrier={pm.get('delta_brier')} dLL={pm.get('delta_logloss')}")
        hist_folds[fn] = fold_out
        log(f"{fn} done: cuts=({q33:.4f},{q67:.4f}), bundle_roles={list(bundle['summary'].keys())}")

    # F3 full-train model, zero refit on F3
    full_bundle = fit_pair_bundle(reb_legs, tpm_legs, hist_wing, hist_center)
    f3_out = {"bundle_summary": model_summary(full_bundle), "cuts_q33_q67": list(cuts_full) if cuts_full else None,
              "cells": {}, "roi": {}}
    f3_pred_frames = {}
    f3_specs = []
    if len(f3_wing):
        preds_fw, qAfw, qBfw = predict_pair_bundle(f3_wing, full_bundle)
        xfw = pd.to_numeric(f3_wing["opp3pa_prior"], errors="coerce").to_numpy(float)
        f3_specs.append(("WING_ALL", f3_wing, preds_fw, qAfw, qBfw, np.ones(len(f3_wing), bool)))
        if cuts_full:
            f3_specs.append(("WING_HIGH_OPP3PA", f3_wing, preds_fw, qAfw, qBfw, xfw >= cuts_full[1]))
            f3_specs.append(("WING_LOW_OPP3PA", f3_wing, preds_fw, qAfw, qBfw, xfw <= cuts_full[0]))
        f3_pred_frames["WING"] = (f3_wing, preds_fw)
    if len(f3_center):
        preds_fc, qAfc, qBfc = predict_pair_bundle(f3_center, full_bundle)
        xfc = pd.to_numeric(f3_center["opp3pa_prior"], errors="coerce").to_numpy(float)
        f3_specs.append(("CENTER_ALL", f3_center, preds_fc, qAfc, qBfc, np.ones(len(f3_center), bool)))
        if cuts_full:
            f3_specs.append(("CENTER_HIGH_OPP3PA", f3_center, preds_fc, qAfc, qBfc, xfc >= cuts_full[1]))
        f3_pred_frames["CENTER"] = (f3_center, preds_fc)
    ci = 0
    for cell, base_df, base_preds, qA_base, qB_base, mask in f3_specs:
        ci += 1
        sub = base_df.loc[mask].reset_index(drop=True)
        f3_out["cells"][cell] = {"n": int(len(sub))}
        if len(sub) == 0:
            continue
        psub = {m: np.asarray(base_preds[m])[mask] for m in base_preds}
        ev = eval_predictions_boot(sub, psub, seed=SEED + 7000 + 50 * ci)
        add_metric_formal(formal, ev, "F3", cell, "F3")
        f3_out["cells"][cell] = ev
        qA = np.asarray(qA_base)[mask]
        qB = np.asarray(qB_base)[mask]
        A_ask = pd.to_numeric(sub["A_ask"], errors="coerce").to_numpy(float)
        B_ask = pd.to_numeric(sub["B_ask"], errors="coerce").to_numpy(float)
        A_hit = pd.to_numeric(sub["A_hit"], errors="coerce").to_numpy(float)
        B_hit = pd.to_numeric(sub["B_hit"], errors="coerce").to_numpy(float)
        y = pd.to_numeric(sub["y"], errors="coerce").to_numpy(float)
        cost_w2 = (A_ask + taker_fee(A_ask)) + (B_ask + taker_fee(B_ask))
        payoff_w2 = A_hit + B_hit
        roi = {}
        roi["W2_TAKER_ALL"] = add_roi_formal(formal, cell, "W2_TAKER_ALL", sub, cost_w2, payoff_w2, seed=SEED + 800 + ci)
        edge_mask = np.isfinite(qA) & np.isfinite(qB) & ((qA + qB - cost_w2) > 0)
        roi["W2_TAKER_MODEL_EDGE"] = add_roi_formal(
            formal, cell, "W2_TAKER_MODEL_EDGE", sub.loc[edge_mask].reset_index(drop=True),
            cost_w2[edge_mask], payoff_w2[edge_mask], seed=SEED + 850 + ci)
        for hi, H in enumerate(H_GRID):
            price = np.clip(A_ask * B_ask / H, 0.01, 0.98)
            cost_h = price + taker_fee(price)
            tag = f"W1_H{H}_TAKER_ALL"
            roi[tag] = add_roi_formal(formal, cell, tag, sub, cost_h, y, seed=SEED + 900 + ci * 10 + hi)
            if H in (0.618, 0.90):
                p_prop = np.asarray(base_preds["PROPOSED_GAUSSIAN_REGIME_COPULA"])[mask]
                edge_mask_h = p_prop > cost_h
                roi[f"W1_H{H}_MODEL_EDGE"] = add_roi_formal(
                    formal, cell, f"W1_H{H}_MODEL_EDGE", sub.loc[edge_mask_h].reset_index(drop=True),
                    cost_h[edge_mask_h], y[edge_mask_h], seed=SEED + 950 + ci * 10 + hi)
        f3_out["roi"][cell] = roi
        pm = ev.get("models", {}).get("PROPOSED_GAUSSIAN_REGIME_COPULA", {})
        log(f"F3 {cell}: n={ev['n']} dBrier={pm.get('delta_brier')} "
            f"W2_ROI={roi['W2_TAKER_ALL'].get('roi')} W2_EDGE_n={roi['W2_TAKER_MODEL_EDGE'].get('n')} "
            f"W2_EDGE_ROI={roi['W2_TAKER_MODEL_EDGE'].get('roi')}")

    # shadow maker sim
    shadow = run_shadow_maker(f3_wing, f3_center, box_p)
    # add shadow formal records for bid / bid1c fill-conditional maker ROI
    for kcell, cv in shadow.get("cells", {}).items():
        if not isinstance(cv, dict):
            continue
        for tag in ["bid", "bid1c"]:
            tv = cv.get(tag)
            if not tv:
                continue
            pt = tv.get("point", {})
            n = pt.get("n", 0) or 0
            for cluster, cikey, pkey in [("gid", "ci_gid", "p_gid"), ("date", "ci_date", "p_date")]:
                prow = tv.get(pkey) if tv.get(pkey) is not None else tv.get(cikey, {}).get("p_roi_fill_pos")
                if n < MIN_CELL_N or prow is None or not np.isfinite(prow):
                    continue
                formal.append({
                    "id": f"F3|SHADOW|{kcell}|{tag}|maker_roi|{cluster}",
                    "family": "F3_SHADOW_MAKER", "fold": "F3", "cell": f"SHADOW_{kcell}_{tag}",
                    "model": "SHADOW_MAKER", "metric": "maker_roi", "cluster": cluster,
                    "n": int(n), "metric_val": pt.get("roi_fill_ceil"), "b1_val": None,
                    "delta": pt.get("roi_fill_ceil"),
                    "ci95": tv.get(cikey, {}).get("roi_fill_ceil"), "p_raw": float(prow),
                })
    log(f"Shadow maker: NBA rows={shadow['shadow_nba_rows']:,}, matched wing={shadow['matched_canonical'].get('WING', {}).get('n_matched')}, "
        f"matched center={shadow['matched_canonical'].get('CENTER', {}).get('n_matched')}")

    # multiplicity across all formal cells
    pvals = [r.get("p_raw") for r in formal]
    qbh = bh_adjust(pvals)
    qholm = holm_adjust(pvals)
    for r, qb, qh in zip(formal, qbh, qholm):
        r["q_bh"] = None if not np.isfinite(qb) else float(qb)
        r["q_holm"] = None if not np.isfinite(qh) else float(qh)
    log(f"Formal tests: {len(formal)}, BH<=0.05: {sum(1 for r in formal if (r.get('q_bh') or 1) <= 0.05)}, "
        f"Holm<=0.05: {sum(1 for r in formal if (r.get('q_holm') or 1) <= 0.05)}")

    # gate evaluation
    def find_rec(fold, cell, model, metric, cluster):
        for r in formal:
            if (r["fold"] == fold and r["cell"] == cell and r["model"] == model and
                    r["metric"] == metric and r["cluster"] == cluster):
                return r
        return None

    def beat_metric(fold, cell, model, metric):
        rg = find_rec(fold, cell, model, metric, "gid")
        rd = find_rec(fold, cell, model, metric, "date")
        if rg is None or rd is None:
            return False
        def ok(rec):
            ci = rec.get("ci95")
            return (rec.get("delta") is not None and rec["delta"] < 0 and
                    ci and ci[0] is not None and ci[1] is not None and ci[1] < 0 and
                    rec.get("q_bh") is not None and rec["q_bh"] <= 0.05)
        return ok(rg) and ok(rd)

    def roi_positive(cell, tag, model=None, cluster="both"):
        rg = None
        rd = None
        for r in formal:
            if r["fold"] == "F3" and r["cell"] == cell and r["metric"] == "roi":
                tag_id = r["id"]
                if f"|{tag}|roi|" in tag_id and (model is None or r["model"] == model):
                    if r["cluster"] == "gid":
                        rg = r
                    elif r["cluster"] == "date":
                        rd = r
        if rg is None or rd is None:
            return False
        def ok(rec):
            ci = rec.get("ci95")
            return (rec.get("metric_val") is not None and rec["metric_val"] > 0 and
                    ci and ci[0] is not None and ci[0] > 0 and
                    rec.get("q_bh") is not None and rec["q_bh"] <= 0.05)
        return ok(rg) and ok(rd)

    cells_gate = ["WING_ALL", "WING_HIGH_OPP3PA", "CENTER_ALL", "CENTER_HIGH_OPP3PA"]
    model_gates = {}
    for model in PRIMARY_MODELS:
        hist_ok_cell = None
        hist_tail_cell = None
        for cell in cells_gate:
            if all(beat_metric(fn, cell, model, "brier") and beat_metric(fn, cell, model, "logloss")
                   for fn in ["F1", "F2"]):
                hist_ok_cell = cell
                break
        for cell in cells_gate:
            if all(beat_metric(fn, cell, model, "tail_brier") for fn in ["F1", "F2"]):
                hist_tail_cell = cell
                break
        taker_pass = False
        taker_cell = None
        for cell in cells_gate:
            for tag in ["W2_TAKER_ALL", "W2_TAKER_MODEL_EDGE"]:
                if roi_positive(cell, tag):
                    taker_pass = True
                    taker_cell = f"{cell}|{tag}"
                    break
            if taker_pass:
                break
        maker_pass = False
        maker_cell = None
        for r in formal:
            if r["family"] == "F3_SHADOW_MAKER" and r["metric"] == "maker_roi" and r["cluster"] == "gid":
                ci = r.get("ci95")
                if (r.get("metric_val") is not None and r["metric_val"] > 0 and ci and ci[0] is not None and ci[0] > 0 and
                        r.get("q_bh") is not None and r["q_bh"] <= 0.05):
                    maker_pass = True
                    maker_cell = r["cell"]
                    break
        model_gates[model] = {
            "hist_brier_logloss_cell": hist_ok_cell,
            "hist_tail_cell": hist_tail_cell,
            "f3_taker_pass": bool(taker_pass), "f3_taker_cell": taker_cell,
            "f3_maker_pass": bool(maker_pass), "f3_maker_cell": maker_cell,
            "EDGE": bool(hist_ok_cell is not None and (taker_pass or maker_pass)),
            "DEPLOYABLE_FIX": bool((hist_ok_cell is not None or hist_tail_cell is not None) and not (hist_ok_cell is not None and (taker_pass or maker_pass))),
        }
    edge = any(g["EDGE"] for g in model_gates.values())
    deploy = any(g["DEPLOYABLE_FIX"] for g in model_gates.values())
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deploy else "NO EDGE")
    gates = {"EDGE": bool(edge), "DEPLOYABLE_FIX": bool(deploy), "verdict": verdict,
             "model_gates": model_gates,
             "detail": "gate requires primary/principal model beat B1 on BOTH F1 & F2 OOS Brier AND log-loss (or tail Brier for DEPLOYABLE FIX) with clustered CI/q_BH<=0.05; EDGE also requires positive net-of-fee real-ask taker or shadow fill-conditional maker ROI on 15+ ET-date Dec-2026 F3 with both gid and date clustered CI>0 and q_BH<=0.05."}
    log(f"GATES: EDGE={edge} DEPLOYABLE_FIX={deploy} verdict={verdict}")

    # primary F3 prediction frame for frozen evaluator
    f3_primary_rows = None
    if "WING" in f3_pred_frames:
        df_w, preds_w = f3_pred_frames["WING"]
        f3_primary_rows = df_w[["gid", "date", "y", "p_B1"]].copy()
        f3_primary_rows["p_model"] = np.asarray(preds_w["PROPOSED_GAUSSIAN_REGIME_COPULA"])
        f3_primary_rows["split"] = "F3_WF_OOS"
    frozen_sum, blind_sum = run_frozen_eval(f3_primary_rows)

    return {
        "generated_at": datetime.now(ET).isoformat(),
        "seed": SEED, "bootstrap_B": B_BOOT,
        "coverage": f3_cov, "historical_audit": hist_audit,
        "empirical_box": emp_box, "empirical_pair_lift": empirical_pair,
        "historical_folds": hist_folds, "f3": f3_out,
        "shadow_maker": shadow, "formal_tests": formal,
        "gates": gates, "frozen_evaluator": frozen_sum, "blind_recompute": blind_sum,
        "notes": "F1/F2 are probability-only OOS (real-vig consensus_main); F3 ROI uses real Kalshi single-leg asks (W2 uncoupled taker) and explicitly labelled RFQ combo proxy grid (W1 H grid) and shadow_sim fill-conditional maker simulation. DNP excluded; Nov 28-29 excluded; ET slate dates everywhere.",
    }


# ---------------------------------------------------------------- harness & outputs
def run_frozen_eval(primary_rows):
    fsum = {"preds_rows": 0, "variant": None}
    blind_summary = None
    try:
        if primary_rows is None or len(primary_rows) < 40:
            return fsum, blind_summary
        z = primary_rows.copy()
        pdf = pd.DataFrame({
            "outcome": pd.to_numeric(z["y"], errors="coerce").astype(int).to_numpy(),
            "p_market": pd.to_numeric(z["p_B1"], errors="coerce").to_numpy(float),
            "p_model": pd.to_numeric(z["p_model"], errors="coerce").clip(1e-6, 1 - 1e-6).to_numpy(float),
            "date": z["date"].astype(str).to_numpy(),
            "gid": z["gid"].astype(str).to_numpy(),
            "split": "F3_WF_OOS",
        })
        fsum["preds_rows"] = int(len(pdf))
        pdf.to_csv(TMP_PREDS, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(TMP_PREDS),
               "--study-id", STUDY, "--variant-id", VARIANT,
               "--family", FAMILY, "--status", "keep" if False else "discard",
               "--liquidity", "taker", "--fee-series", "standard", "--stake", "contract",
               "--no-log", "--out", str(TMP_EVAL)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if os.path.exists(TMP_EVAL):
            raw = json.load(open(TMP_EVAL))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "hit_rate", "brier", "log_loss", "brier_model", "brier_market", "brier_skill_vs_market"]
            fsum["variant"] = VARIANT
            fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: fsum["metrics"].get(k) for k in ["n", "hit_rate", "brier_model", "brier_market", "log_loss"]
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(TMP_CLAIM, "w"))
            bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(TMP_PREDS),
                    "--claimed", str(TMP_CLAIM), "--tol", "0.01", "--min-n", "50",
                    "--liquidity", "taker", "--fee-series", "standard", "--stake", "contract", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-600:], "stderr": br.stderr[-300:],
                    "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-600:], "stderr": br.stderr[-300:]}
            if isinstance(bj, dict):
                blind_summary = {k: bj.get(k) for k in ["result", "tol", "n_recomputed", "split",
                                                       "comparisons", "blocks", "notes"] if k in bj}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
    except Exception as e:
        fsum["error"] = str(e)
    finally:
        for pth in (TMP_PREDS, TMP_EVAL, TMP_CLAIM):
            try:
                os.unlink(pth)
            except Exception:
                pass
    log("frozen_evaluator + blind_recompute done; temp prediction files deleted")
    return fsum, blind_summary


def fmt(x, nd=4):
    if x is None:
        return "-"
    try:
        xv = float(x)
        if not math.isfinite(xv):
            return "-"
        return f"{xv:.{nd}f}"
    except Exception:
        return str(x)


def pct(x, nd=2):
    if x is None:
        return "-"
    try:
        xv = float(x)
        if not math.isfinite(xv):
            return "-"
        return f"{100.0 * xv:+.{nd}f}%"
    except Exception:
        return "-"


def fmt_ci(ci, nd=4):
    if not ci or ci[0] is None or ci[1] is None:
        return "-"
    return f"[{fmt(ci[0], nd)}, {fmt(ci[1], nd)}]"


def pct_ci(ci):
    if not ci or ci[0] is None or ci[1] is None:
        return "-"
    return f"[{100.0 * ci[0]:+.1f}%, {100.0 * ci[1]:+.1f}%]"


def write_report(results, verdict):
    cov = results["coverage"]
    ha = results["historical_audit"]
    L = []
    A = L.append
    A("# FBQ-468: Opponent 3PA-Rate x Long-Rebound Guard/Wing Coupling & Center Rebound Cannibalization Copula")
    A(f"Generated: {results['generated_at']} | Seed: {results['seed']} | B={results['bootstrap_B']} | Verdict: **{verdict}**")
    A("")
    A("## Objective & Hypothesis")
    A("- High-3PA opponents generate long rebounds that shift rebound share from centers to guards/wings and couple opponent 3PM-NO with wing REB-YES; test whether Kalshi RFQ misprices guard-REB + opp-3PM-NO same-game pairs.")
    A("- Counter-hypothesis: any coupling is small relative to vig/RFQ haircut and market fair product B1 is already well calibrated.")
    A("")
    A("## Data & Fixed Split")
    A(f"- Historical F1/F2 (real-vig `consensus_main` ONLY): rows={ha['nba_consensus_main_rows']:,}; "
      f"banned `translated_main_fair` rows={ha['nba_translated_main_fair_rows_banned']:,}; "
      f"fair==ask rate={ha['consensus_main_fair_eq_ask_rate']:.4f}; featured reb={ha['reb_yes_legs']:,}, tpm={ha['tpm_no_legs']:,}.")
    A(f"- F3 Dec-2026 real Kalshi (`quote_time_log` + `results.jsonl`): quote files={cov['quote_files']}, quote rows={cov['quote_total_rows']:,}, "
      f"settled ticker-sides Dec-2026 ET dates={cov['settled_et_dates_dec']}, valid settled ticker-sides={cov['settled_valid_ticker_sides_dec']:,}; "
      f"NBA prop tickers={cov['nba_prop_tickers_dec']:,} across {cov['nba_prop_dates_dec']} ET dates; "
      f"T-60m entry ticker-sides={cov['entry_ticker_sides']:,}; main-line tickers={cov['main_line_tickers']:,}; "
      f"box-match=100% for matched lines, DNP excluded={cov['main_line_dnp_excluded']}, unmatched={cov['main_line_unmatched_box']}.")
    A(f"- Forward-leg coverage audit: Dec-2026 `fs_parlay_forward_legs.parquet` all-sport legs={cov['forward_dec_all_legs']:,} "
      f"over {cov['forward_dec_all_dates']} ET dates; NBA legs={cov['forward_dec_nba_legs']:,} over {cov['forward_dec_nba_dates']} dates; "
      f"Gate(15+ ET dates & 23k+ legs)={cov['multi_date_gate_15plus']}; NBA prop dates={cov['f3_legs_dates']}.")
    A(f"- Fixed WF: F1 2023-24 -> 2024-25; F2 2023-24..2024-25 -> 2025-26; F3 Dec-2026 (16 ET dates, {cov['f3_wing_pair_games']} games). Zero gid/date overlap asserted; Nov 28-29 excluded.")
    A("- ET slate_date joins everywhere: UTC `game_start_utc`/box timestamps converted to America/New_York before joins; never sliced raw UTC dates.")
    A("")
    A("## Empirical Shot-Diet / Box-Score Coupling")
    A("- Team-game regressions (cluster bootstrap by game, B=2000): realized opponent 3PA rate and strictly prior causal opponent 3PA rate vs wing/center rebound share.")
    for era, er in results["empirical_box"]["eras"].items():
        A(f"- **{era}** (team-games={er['n_team_games']:,}, games={er['n_games']}, dates={er['n_dates']}):")
        for nm, st in er["tests"].items():
            A(f"  - {nm}: n={st.get('n')}, r={fmt(st.get('corr'))} CI={fmt_ci(st.get('corr_ci95'))}, "
              f"slope/1SD={fmt(st.get('slope_per_1_sd'))} CI={fmt_ci(st.get('slope_ci95'))}, "
              f"high-low={fmt(st.get('high_minus_low'))} CI={fmt_ci(st.get('high_minus_low_ci95'))}")
    A("- Canonical pair joint-hit lift vs B1 product (lift = joint hit / mean B1; empirical terciles of prior opp 3PA; cluster bootstrap):")
    for key, tag in [("historical_wing", "Historical WING"), ("historical_center", "Historical CENTER"), ("f3_wing", "F3 WING"), ("f3_center", "F3 CENTER")]:
        st = results["empirical_pair_lift"].get(key, {})
        if not st:
            continue
        for reg in ["ALL", "HIGH_OPP3PA", "LOW_OPP3PA"]:
            r = st.get(reg)
            if not r or r.get("insufficient"):
                continue
            A(f"  - {tag} {reg}: n={r['n']}, joint={fmt(r['joint_hit'])}, mean_B1={fmt(r['mean_B1'])}, "
              f"lift={fmt(r['lift'],3)} CI_gid={fmt_ci(r['lift_ci95_gid'],3)} CI_date={fmt_ci(r['lift_ci95_date'],3)} "
              f"hitA={fmt(r['hit_A'],3)} hitB={fmt(r['hit_B'],3)}")
    A("")
    A("## Models")
    A("- Pre-registered canonical pair per game-direction: A = highest causal prior-REB wing/guard (G/F, or C for center diagnostic) on team T with REB-YES main line; "
      "B = opponent O player with highest causal prior-3PA volume on TPM-NO main line. Strictly prior rolling player (20 games) and team (8 games) features from box/team histories.")
    A("- Primary PROPOSED: marginal-calibrated logistic models per leg role + Gaussian copula with regime-dependent residual correlation rho(z) on causal opponent 3PA rate and wing/center reb share, fitted by Bernoulli-copula MLE on train only. "
      "Comparators: B1 market product (independence of real-vig/real-mid fair), IND_CAL, constant Gaussian, Student-t, Clayton, Gumbel, and creative T2735U direct logistic pair model.")
    A("- F3 execution arms: W2 real-ask uncoupled taker singles (real asks + exact ceil taker fee, payoff hitA+hitB); W1 RFQ combo proxy grid H in {0.618,0.7705,0.90,1.00} (price=clip(askA*askB/H,0.01,0.98), explicitly proxy); shadow maker fill-conditional via maker_fill_simulator.py.")
    A("")
    A("## F1/F2 OOS Results (Probability Only, Real-Vig B1)")
    A("| Fold | Cell | n | B1 Brier | PROPOSED Brier | dBrier vs B1 | dBrier CI(gid) | dBrier CI(date) | dLogLoss vs B1 | dLL CI(gid) | dLL CI(date) | q_BH(Brier,gid) |")
    A("|---|---|---:|---:|---:|---:|---|---|---:|---|---|---:|")
    for fn in ["F1", "F2"]:
        fo = results["historical_folds"][fn]
        for cell, ev in fo["cells"].items():
            if not ev or ev.get("n", 0) == 0:
                continue
            pm = ev.get("models", {}).get("PROPOSED_GAUSSIAN_REGIME_COPULA", {})
            qb = None
            for r in results["formal_tests"]:
                if r["fold"] == fn and r["cell"] == cell and r["model"] == "PROPOSED_GAUSSIAN_REGIME_COPULA" and r["metric"] == "brier" and r["cluster"] == "gid":
                    qb = r.get("q_bh")
                    break
            A(f"| {fn} | {cell} | {ev['n']} | {fmt(ev['brier_B1'])} | {fmt(pm.get('brier'))} | {fmt(pm.get('delta_brier'))} | "
              f"{fmt_ci(pm.get('ci_gid', {}).get('brier'))} | {fmt_ci(pm.get('ci_date', {}).get('brier'))} | "
              f"{fmt(pm.get('delta_logloss'))} | {fmt_ci(pm.get('ci_gid', {}).get('logloss'))} | "
              f"{fmt_ci(pm.get('ci_date', {}).get('logloss'))} | {fmt(qb, 4)} |")
    A("")
    A("## F3 Dec-2026 Real Kalshi Results (15+ ET Dates, Real Asks, Exact Ceil Fees)")
    A("| Cell | n | B1 Brier | PROPOSED Brier | dBrier | W2 Taker ROI all | CI_gid | CI_date | W2 Edge n | W2 Edge ROI | W2 Edge CI_gid | W1 H0.618 ROI (proxy) | W1 H0.90 ROI (proxy) |")
    A("|---|---:|---:|---:|---:|---:|---|---|---:|---:|---|---:|---:|")
    for cell, ev in results["f3"]["cells"].items():
        roi = results["f3"]["roi"].get(cell, {})
        w2 = roi.get("W2_TAKER_ALL", {})
        w2e = roi.get("W2_TAKER_MODEL_EDGE", {})
        w618 = roi.get("W1_H0.618_TAKER_ALL", {})
        w90 = roi.get("W1_H0.9_TAKER_ALL") or roi.get("W1_H0.90_TAKER_ALL") or {}
        pm = ev.get("models", {}).get("PROPOSED_GAUSSIAN_REGIME_COPULA", {})
        A(f"| {cell} | {ev.get('n')} | {fmt(ev.get('brier_B1'))} | {fmt(pm.get('brier'))} | {fmt(pm.get('delta_brier'))} | "
          f"{pct(w2.get('roi'))} | {pct_ci(w2.get('ci95_gid'))} | {pct_ci(w2.get('ci95_date'))} | "
          f"{w2e.get('n', 0)} | {pct(w2e.get('roi'))} | {pct_ci(w2e.get('ci95_gid'))} | "
          f"{pct(w618.get('roi'))} | {pct(w90.get('roi'))} |")
    A("")
    A("## Guardrail-3 Shadow Maker Simulation (shadow_sim.parquet, B=2000)")
    sh = results["shadow_maker"]
    A(f"- Shadow cache rows={sh['shadow_cache_rows']:,}; NBA KXNBAREB/KXNBA3PT rows={sh['shadow_nba_rows']:,}; "
      f"dates={len(sh.get('shadow_dates', []))} ({min(sh.get('shadow_dates', ['-']))}..{max(sh.get('shadow_dates', ['-']))}).")
    A("| Cell | fill type | n | n_fill | fill_rate | y_fill | adverse_vs_all | ROI_fill_ceil | CI_gid | CI_date | p_ROI<=0 |")
    A("|---|---|---:|---:|---:|---:|---:|---:|---|---|---:|")
    for cell, cv in sh.get("cells", {}).items():
        if not isinstance(cv, dict):
            continue
        for tag in ["bid", "bid1c"]:
            tv = cv.get(tag)
            if not tv:
                continue
            pt = tv.get("point", {})
            A(f"| {cell} | {tag} | {pt.get('n')} | {pt.get('n_fill')} | {fmt(pt.get('fill_rate'),3)} | "
              f"{fmt(pt.get('y_fill'),3)} | {fmt(pt.get('adverse_vs_all'),4)} | {pct(pt.get('roi_fill_ceil'))} | "
              f"{pct_ci(tv.get('ci_gid', {}).get('roi_fill_ceil'))} | {pct_ci(tv.get('ci_date', {}).get('roi_fill_ceil'))} | "
              f"{fmt(tv.get('p_gid'),4)} |")
    mcw = sh.get("matched_canonical", {}).get("WING", {})
    mcc = sh.get("matched_canonical", {}).get("CENTER", {})
    A(f"- Matched canonicals: WING pairs matched={mcw.get('n_matched')} (both-fill bid={mcw.get('n_both_fill_bid')}, 1c={mcw.get('n_both_fill_1c')}, "
      f"AS_bid={fmt(mcw.get('adverse_vs_all_bid'),4)}, ROI_bid={pct((mcw.get('roi_both_fill_bid') or {}).get('roi'))}); "
      f"CENTER pairs matched={mcc.get('n_matched')} (both-fill bid={mcc.get('n_both_fill_bid')}, AS_bid={fmt(mcc.get('adverse_vs_all_bid'),4)}).")
    A("")
    A("## Multiplicity & Pass/Fail Gate")
    ft = results["formal_tests"]
    A(f"- Formal tests={len(ft)}; BH q<=0.05: {sum(1 for r in ft if (r.get('q_bh') or 1) <= 0.05)}; "
      f"Holm q<=0.05: {sum(1 for r in ft if (r.get('q_holm') or 1) <= 0.05)}; B=2000 game- and ET-date-clustered bootstrap CIs.")
    gt = results["gates"]
    A(f"- Verdict: **{gt['verdict']}** (EDGE={gt['EDGE']}, DEPLOYABLE_FIX={gt['DEPLOYABLE_FIX']}).")
    for model, g in gt["model_gates"].items():
        A(f"  - {model}: hist_brier_ll_cell={g['hist_brier_logloss_cell']}, hist_tail_cell={g['hist_tail_cell']}, "
          f"F3_taker_pass={g['f3_taker_pass']} ({g['f3_taker_cell']}), F3_maker_pass={g['f3_maker_pass']} ({g['f3_maker_cell']}).")
    A("")
    A("## Harness & Guardrails")
    A(f"- frozen_evaluator: {json.dumps(sanitize(results.get('frozen_evaluator')), sort_keys=True)[:900]}")
    A(f"- blind_recompute: {json.dumps(sanitize(results.get('blind_recompute')), sort_keys=True)[:900]}")
    A("- Read-only derived inputs; no SQLite writes; no live wiring/API/secrets/bets/git commit/push; temp prediction files deleted after harness; only outputs inside research/freebuff_runs/.")
    A(f"- Artifacts: script `{STEM}.py`, metrics `{STEM}.json`, report `{STEM}.md`, and 5-line verified summary appended to `MASTER_FINDINGS.md`.")
    return "\n".join(L) + "\n"


def append_master(results, verdict):
    cov = results["coverage"]
    gt = results["gates"]
    marker = "## FBQ-468 verified summary (2026-12-24)"
    # derive compact numbers for summary
    f1w = results["historical_folds"]["F1"]["cells"].get("WING_ALL", {})
    f2w = results["historical_folds"]["F2"]["cells"].get("WING_ALL", {})
    f1h = results["historical_folds"]["F1"]["cells"].get("WING_HIGH_OPP3PA", {})
    f2h = results["historical_folds"]["F2"]["cells"].get("WING_HIGH_OPP3PA", {})
    def pm(ev):
        return (ev or {}).get("models", {}).get("PROPOSED_GAUSSIAN_REGIME_COPULA", {})
    f3w = results["f3"]["cells"].get("WING_ALL", {})
    f3roi = results["f3"]["roi"].get("WING_ALL", {})
    w2 = f3roi.get("W2_TAKER_ALL", {})
    w2e = f3roi.get("W2_TAKER_MODEL_EDGE", {})
    sh = results["shadow_maker"]
    wing_sh = sh.get("cells", {}).get("WING_REB_YES", {}) or {}
    wing_bid = wing_sh.get("bid", {}) or {}
    wpt = wing_bid.get("point", {}) or {}
    summary = [
        f"1. **Verdict: {verdict}** (EDGE={gt['EDGE']}, DEPLOYABLE_FIX={gt['DEPLOYABLE_FIX']}); FBQ-468 Opponent 3PA-Rate x Long-Rebound Guard/Wing Coupling & Center Rebound Cannibalization Copula; F3 coverage gate={cov['multi_date_gate_15plus']} (quote_time_log+results Dec-2026 ET dates={cov['settled_et_dates_dec']}, valid settled ticker-sides={cov['settled_valid_ticker_sides_dec']:,}, NBA prop main lines={cov['main_line_tickers']:,}, wing pairs={cov['f3_wing_pairs']}, center pairs={cov['f3_center_pairs']}).",
        f"2. **Method:** causal prior-rolling opponent 3PA-rate and wing/center rebound-share features from team/player box histories; canonical same-game cross-team pairs (wing/guard REB-YES highest prior rebound + opponent player TPM-NO highest prior 3PA volume); marginal-calibrated logistic + Gaussian regime copula (plus Student-t/Clayton/Gumbel/constant copulas and T2735U direct logistic pair model) vs B1 market fair product; F1/F2 real-vig consensus_main only (zero translated_main_fair rows={results['historical_audit']['nba_translated_main_fair_rows_banned']:,}), F3 Dec-2026 real Kalshi asks (spread<=0.05, exact ceil fees, DNP excluded={cov['main_line_dnp_excluded']}).",
        f"3. **OOS metrics:** F1 WING_ALL n={f1w.get('n')} B1_Brier={fmt(f1w.get('brier_B1'))} proposed_Brier={fmt(pm(f1w).get('brier'))} dBrier={fmt(pm(f1w).get('delta_brier'))} dLL={fmt(pm(f1w).get('delta_logloss'))}; F2 WING_ALL n={f2w.get('n')} dBrier={fmt(pm(f2w).get('delta_brier'))} dLL={fmt(pm(f2w).get('delta_logloss'))}; F1 HIGH_OPP3PA n={f1h.get('n')} dBrier={fmt(pm(f1h).get('delta_brier'))}; F2 HIGH_OPP3PA n={f2h.get('n')} dBrier={fmt(pm(f2h).get('delta_brier'))}; F3 WING_ALL n={f3w.get('n')} B1_Brier={fmt(f3w.get('brier_B1'))} proposed_Brier={fmt(pm(f3w).get('brier'))} W2_taker_ROI={pct(w2.get('roi'))} CI_gid={pct_ci(w2.get('ci95_gid'))} edge_n={w2e.get('n', 0)} edge_ROI={pct(w2e.get('roi'))}; empirical box historical wing_r vs opp_real_3PA={fmt(results['empirical_box']['eras'].get('historical_2023_24_to_2025_26', {}).get('tests', {}).get('wing_share_vs_opp_real_tpa_rate', {}).get('corr'))}, center_r={fmt(results['empirical_box']['eras'].get('historical_2023_24_to_2025_26', {}).get('tests', {}).get('center_share_vs_opp_real_tpa_rate', {}).get('corr'))}.",
        f"4. **Guardrail-3 maker sim & multiplicity:** maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (cache rows={sh['shadow_cache_rows']:,}, NBA KXNBAREB/KXNBA3PT rows={sh['shadow_nba_rows']:,}, dates={len(sh.get('shadow_dates', []))}); WING_REB_YES bid fill_rate={fmt(wpt.get('fill_rate'),3)} AS={fmt(wpt.get('adverse_vs_all'),4)} ROI_fill={pct(wpt.get('roi_fill_ceil'))}; formal tests={len(results['formal_tests'])}, BH<=0.05={sum(1 for r in results['formal_tests'] if (r.get('q_bh') or 1) <= 0.05)}, Holm<=0.05={sum(1 for r in results['formal_tests'] if (r.get('q_holm') or 1) <= 0.05)}, B=2000 gid/ET-date clustered.",
        f"5. **Artifacts/guardrails:** script `{STEM}.py`, JSON `{STEM}.json`, MD `{STEM}.md`, this 5-line append; ET slate_date from UTC->America/New_York everywhere; Nov 28-29 excluded; real Kalshi quotes/consensus_main only (zero translated_main_fair); read-only derived inputs; frozen_evaluator+blind_recompute run on primary F3 OOS pair preds then temp prediction CSV deleted; no live wiring/API/secrets/bets/git commit/push.",
    ]
    txt = open(MASTER_PATH, encoding="utf-8").read() if os.path.exists(MASTER_PATH) else ""
    if marker in txt:
        prefix = txt[: txt.index(marker)].rstrip("\n") + "\n"
    else:
        prefix = txt.rstrip("\n") + "\n" if txt else ""
    block = "\n".join([marker] + summary).lstrip("\n")
    with open(MASTER_PATH, "w", encoding="utf-8") as fh:
        fh.write(prefix + ("\n" if prefix else "") + block + "\n")
    log("appended 5-line verified summary to MASTER_FINDINGS.md")


def main():
    results = main_core()
    verdict = results["gates"]["verdict"]
    md = write_report(results, verdict)
    with open(MD_PATH, "w", encoding="utf-8") as fh:
        fh.write(md)
    with open(JSON_PATH, "w", encoding="utf-8") as fh:
        json.dump(sanitize(results), fh, indent=2, allow_nan=False)
    log(f"wrote {STEM}.md and {STEM}.json")
    # verify evidence before appending MASTER_FINDINGS
    vr = subprocess.run(["python3", os.path.join(RUN, "verify_study_evidence.py"), JSON_PATH],
                        capture_output=True, text=True)
    if vr.returncode == 0:
        append_master(results, verdict)
    else:
        log("verify_study_evidence FAILED; not appended:")
        print((vr.stdout + "\n" + vr.stderr)[-2000:], flush=True)
    log(f"DONE verdict={verdict} EDGE={results['gates']['EDGE']} DEPLOYABLE_FIX={results['gates']['DEPLOYABLE_FIX']} elapsed={time.time() - T0:.1f}s")


if __name__ == "__main__":
    main()
