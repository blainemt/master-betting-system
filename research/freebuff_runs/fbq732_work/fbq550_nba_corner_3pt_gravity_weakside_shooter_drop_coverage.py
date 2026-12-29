#!/usr/bin/env python3
"""FBQ-550: NBA Corner-3PT vs Above-the-Break Geometry:
Opponent Corner-3 Allowed x Star Drive-and-Kick Gravity -> Role-Player 3PM YES (35-70c).

Research only. Strictly read-only inputs (derived parquet/pickle + read-only DuckDB
scan of quote_time_log/results.jsonl + read-only JSON raw boxes/summaries). No bets,
no live APIs, no SQLite writes, no secrets, no live wiring. Writes only under
research/freebuff_runs/.

Design
------
Historical F1/F2 (real-vig `consensus_main` ONLY; translated_main_fair banned=0):
  F1: train 2023-24 -> test 2024-25
  F2: train 2023-24..2024-25 -> test 2025-26
  Panel: fs_parlay_legs.parquet NBA consensus_main 3PM (tpm) YES+NO sides joined
  to fs_nba_base.parquet (pid/team/opp/posg/line). B1_market_close = real-vig fair.
  Primary target cell: 3PM YES 35-70c; role-player = non-star rotation shooter
  (prior 10g med/min >=12, prior usg share <0.13, prior 3PA >=1.5/g).

Causal pre-tip features (prior box games only, all seasons 2023-24..2026-27):
  - Player role 3PM profile: prior tpm/tpa/min/usg/ast share/3P% shrunk/rates.
  - Opponent corner-3 / paint-pack proxy: opponent prior-10 3PA allowed share and
    rate, 2PA allowed share, 3PM allowed, 3P% allowed, FTA allowed, AST/FGM,
    block rate; opp_pack_paint_index = 3PA_share_allowed - 2PA_share_allowed.
  - Own star drive-and-kick gravity: team prior-10 top-usage rotation star's
    AST/36, FTA/36, AST share, usage x team prior 3PA share and 3PM rate.
  - Weakside corner gravity = opp concede-3 proxy x star drive-kick gravity;
    role corner exposure = weakside gravity x player 3PA rate.
  - Creative t2735u candidates (14) tested univariate walk-forward vs B1.
  - PBP-derived exact corner-3 (distance <=23 ft) allowed & star-assisted 3PM
    features (available 2025-26 summary_slim + 2026-27 raw summaries): empirical
    validation against box proxies and a supplementary PBP arm (train 2025-26 ->
    Dec-2026 F3; within-2025-26 chronological split).

F3 (Dec-2026 real Kalshi asks):
  quote_time_log (all snapshots) + results.jsonl; ET slate_date from
  game_start_utc -> America/New_York; nearest T-60m entry; pregame, ask_valid,
  spread<=0.05, 0<bid<ask<1, 0<minutes_to_tip; zero gid overlap; Nov 28-29
  excluded; DNP excluded via 2026-27 raw box files. 15+ ET slate dates gate.
  Main-line 3PM YES 35-70c and role-player / paint-pack / star-gravity cells.
  Exact ceil taker fees.

Maker (CoS-064 Guardrail 3):
  maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (strict min ask <= L
  at bid and bid+1c), B=2000 game- and ET-date-clustered bootstrap,
  fill-conditional E[y | ask_crosses_bid_pretip] and adverse selection.

Bootstrap: B=2000 gid- and ET-date-clustered paired delta Brier/log-loss and
ROI CIs; BH and Holm across all formal tests. Frozen evaluator + blind recompute
on primary F3 OOS predictions; temp prediction dumps deleted.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit
from scipy.stats import norm

T0 = time.time()
STUDY = "FBQ-550"
HERE = Path("/workspace/master-betting/research/freebuff_runs/fbq667_work")
ROOT = Path("/workspace/master-betting")
STEM = "fbq550_nba_corner_3pt_gravity_weakside_shooter_drop_coverage"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
BASE_PATH = HERE / "fs_nba_base.parquet"
LEGS_PATH = HERE / "fs_parlay_legs.parquet"
FWD_PATH = HERE / "fs_parlay_forward_legs.parquet"
PF_PATH = ROOT / "data/nba_factors/player_features.pkl"
TG_PATH = ROOT / "data/nba_factors/team_games.pkl"
BOX_GLOBS = [str(ROOT / "data/raw/nba_v2/box/*.json"),
             str(ROOT / "data/raw/nba_box/*.json")]
RAW_SUMMARY_GLOB = str(ROOT / "data/raw/nba_v2/summary/*.json")
SLIM_SUMMARY_GLOB = str(ROOT / "data/nba_factors/summary_slim/*.json")
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_PATH = ROOT / "research/forward_tracker/results.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"
TMP_PREDS = HERE / "_fbq550_tmp_preds.csv"
TMP_CLAIM = HERE / "_fbq550_tmp_claim.json"
TMP_EVAL = HERE / "_fbq550_tmp_eval.json"

SEED = 5502026
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
MIN_CELL_N = 30
MIN_ROI_N = 10
MIN_PRIOR_GAMES = 3
NOV_EXCL = {"11-28", "11-29"}
ET = ZoneInfo("America/New_York")
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
ALL_HIST = ["2023-24", "2024-25", "2025-26"]
PROP_SERIES = ["KXNBA3PT"]
SERIES_STAT = {"KXNBA3PT": "tpm"}
STATS = ["tpm"]
STAR_USG = 0.13
ROLE_MIN = 12.0
ROLE_TPA = 1.5
C_MODEL = 0.05
MIN_SD_TPM = 0.5
THR_Q = 0.60

HIST_CELLS = ["YES_35_70", "HL_35_65", "ROLE_YES_35_70", "ROLE_WING_YES_35_70",
              "ROLE_PACK_PAINT", "ROLE_STAR_GRAVITY", "ROLE_CORNER_GRAVITY",
              "ROLE_CORNER_GRAVITY_TOP"]
F3_CELLS = HIST_CELLS + ["ALL_LINES_YES_35_70", "ALT_YES_35_70"]

BASE_FEATS = [
    "z_side", "cushion_side", "prior_min", "prior_stat_sd", "prior_stat_rate",
    "is_guard", "is_wing", "is_big", "rest_days", "b2b", "team_pace10",
    "opp_pace10", "prior_starter_rate", "prior_n", "side_yes",
    "prior_tpm_mean", "prior_tpa_mean", "prior_usg_share", "prior_ast_share",
    "prior_tpa_rate", "prior_tpm_rate", "prior_3p_pct",
]
GRAVITY_FEATS = BASE_FEATS + [
    "opp_def_3pa_share10", "opp_def_3pa_rate10", "opp_def_2pa_share10",
    "opp_def_3pm_rate10", "opp_def_3p_pct10", "opp_def_fta_rate10",
    "opp_def_ast_per_fgm10", "opp_def_blk_rate10", "opp_pack_paint_index",
    "star_usg", "star_ast_rate", "star_ast_share", "star_fta_rate",
    "team_3pa_share10", "team_3pm_rate10", "star_drive_kick_gravity",
    "star_assist_3pm_proxy", "weakside_gravity", "corner_gravity_index",
    "role_player",
]
CREATIVE_CANDIDATES = [
    "corner_gravity_index", "role_corner_exposure", "paint_pack_x_player3pa",
    "star_grav_x_player3pa", "star_assist3_x_player3pa", "corner3_ceiling_index",
    "weakside_lowusg", "corner_x_cushion", "paint_pack_x_star",
    "opp_switch_x_star", "opp_rim_x_star", "grav_x_min30", "c3_pt_diet",
    "star_usg_x_concede",
]
CREATIVE_FEATS = GRAVITY_FEATS + CREATIVE_CANDIDATES
PBP_EXTRA = [
    "opp_pbp_def_c3_share10", "opp_pbp_def_c3_rate10",
    "star_pbp_ast3pm_rate10", "team_pbp_c3_share10",
    "team_pbp_ast3pm_rate10", "player_pbp_c3_share_prior10",
]
PBP_FEATS = GRAVITY_FEATS + PBP_EXTRA
VARIANT = "FBQ550_TPM_YES_35_70_PRIMARY_F3_OOS"
FAMILY = "FBQ550_NBA_CORNER3_GRAVITY"


def log(msg: str) -> None:
    print(f"[{STUDY} {time.time() - T0:7.1f}s] {msg}", flush=True)


def norm_name(s) -> str:
    s = str(s or "").lower().strip()
    s = s.replace("\u2019", "'")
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


def pos_group(p) -> str:
    s = str(p or "").upper().strip()
    if s.startswith("C"):
        return "C"
    if s.startswith("G"):
        return "G"
    if s.startswith("F"):
        return "F"
    return "?"


def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-np.clip(z, -30.0, 30.0)))


def safe_float(x, default=0.0):
    try:
        v = float(x)
        return v if math.isfinite(v) else default
    except Exception:
        return default


def _num(v, default=np.nan):
    if v is None:
        return default
    if isinstance(v, (int, float, np.integer, np.floating)):
        try:
            f = float(v)
            return f if math.isfinite(f) else default
        except Exception:
            return default
    s = str(v).strip()
    if s == "" or s.lower() in ("nan", "none", "null", "-", "did not play", "dnp"):
        return default
    try:
        return float(s)
    except Exception:
        return default


def parse_espn_stat(v):
    if v is None:
        return 0.0, 0.0
    s = str(v).strip()
    if "-" in s:
        a, b = s.split("-", 1)
        return _num(a, 0.0), _num(b, 0.0)
    x = _num(s, 0.0)
    return x, x


def fee_ceil(price, rate):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def taker_fee(price):
    return fee_ceil(price, TAKER)


def maker_fee(price):
    return fee_ceil(price, MAKER)


def bh_adjust(pvals):
    p = np.asarray([1.0 if (v is None or not np.isfinite(v)) else float(v) for v in pvals], float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    ranked = pv[order] * m / np.arange(1, m + 1)
    for i in range(m - 2, -1, -1):
        ranked[i] = min(ranked[i], ranked[i + 1])
    q = np.clip(ranked, 0.0, 1.0)
    tmp = np.empty(m)
    tmp[order] = q
    out[ok] = tmp
    return out


def holm_adjust(pvals):
    p = np.asarray([1.0 if (v is None or not np.isfinite(v)) else float(v) for v in pvals], float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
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
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if math.isfinite(v) else None
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, (pd.Timestamp, datetime)):
        return o.isoformat()
    return o


def fmt(x, nd=4):
    if x is None:
        return "-"
    try:
        v = float(x)
        if not math.isfinite(v):
            return "-"
        return f"{v:.{nd}f}"
    except Exception:
        return "-"


def pct(x, nd=2):
    if x is None:
        return "-"
    try:
        v = float(x)
        if not math.isfinite(v):
            return "-"
        return f"{100.0 * v:.{nd}f}%"
    except Exception:
        return "-"


def fmt_ci(ci, nd=4):
    if not ci or len(ci) < 2 or ci[0] is None or ci[1] is None:
        return "-"
    return f"[{fmt(ci[0], nd)}, {fmt(ci[1], nd)}]"


def pct_ci(ci, nd=2):
    if not ci or len(ci) < 2 or ci[0] is None or ci[1] is None:
        return "-"
    return f"[{100.0 * float(ci[0]):.{nd}f}%, {100.0 * float(ci[1]):.{nd}f}%]"


def _cluster_codes(cl):
    codes, uniq = pd.factorize(pd.Series(cl).astype(str), sort=False)
    return codes.astype(int), len(uniq)


def _boot_idx(C, B, rng):
    return rng.integers(0, C, size=(B, C))


def _ci95(draws):
    d = np.asarray(draws, float)
    d = d[np.isfinite(d)]
    if len(d) == 0:
        return [None, None]
    return [float(np.nanpercentile(d, 2.5)), float(np.nanpercentile(d, 97.5))]


def boot_two_metrics(y, p_mod, p_mkt, gid, date, seed=0, B=B_BOOT):
    y = np.asarray(y, float)
    pm = np.clip(np.asarray(p_mod, float), 1e-6, 1 - 1e-6)
    pk = np.clip(np.asarray(p_mkt, float), 1e-6, 1 - 1e-6)
    br_m = (pm - y) ** 2
    br_k = (pk - y) ** 2
    ll_m = -(y * np.log(pm) + (1 - y) * np.log(1 - pm))
    ll_k = -(y * np.log(pk) + (1 - y) * np.log(1 - pk))
    d_br = br_m - br_k
    d_ll = ll_m - ll_k
    out = {
        "n": int(len(y)), "hit_rate": float(np.mean(y)),
        "mean_model": float(np.mean(pm)), "mean_market": float(np.mean(pk)),
        "brier_model": float(np.mean(br_m)), "brier_market": float(np.mean(br_k)),
        "d_brier": float(np.mean(d_br)), "logloss_model": float(np.mean(ll_m)),
        "logloss_market": float(np.mean(ll_k)), "d_ll": float(np.mean(d_ll)),
    }
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, C = _cluster_codes(cl)
        if C < 2:
            out[f"ci_{tag}"] = {"d_brier": [None, None], "d_ll": [None, None]}
            out[f"p_{tag}"] = {"d_brier": None, "d_ll": None}
            continue
        sums_br = np.bincount(codes, weights=d_br, minlength=C)
        sums_ll = np.bincount(codes, weights=d_ll, minlength=C)
        cnts = np.bincount(codes, minlength=C).astype(float)
        rng = np.random.default_rng(seed + (11 if tag == "gid" else 23))
        idx = _boot_idx(C, B, rng)
        cb = cnts[idx].sum(axis=1)
        bb = sums_br[idx].sum(axis=1) / np.maximum(cb, 1)
        bl = sums_ll[idx].sum(axis=1) / np.maximum(cb, 1)
        out[f"ci_{tag}"] = {"d_brier": _ci95(bb), "d_ll": _ci95(bl)}
        out[f"p_{tag}"] = {
            "d_brier": float((np.sum(bb >= 0.0) + 1.0) / (B + 1.0)),
            "d_ll": float((np.sum(bl >= 0.0) + 1.0) / (B + 1.0)),
        }
    out["p_cons"] = {
        "d_brier": float(max(out["p_gid"]["d_brier"] if out["p_gid"]["d_brier"] is not None else 0.0,
                             out["p_date"]["d_brier"] if out["p_date"]["d_brier"] is not None else 0.0))
        if any(out[k]["d_brier"] is not None for k in ["p_gid", "p_date"]) else None,
        "d_ll": float(max(out["p_gid"]["d_ll"] if out["p_gid"]["d_ll"] is not None else 0.0,
                          out["p_date"]["d_ll"] if out["p_date"]["d_ll"] is not None else 0.0))
        if any(out[k]["d_ll"] is not None for k in ["p_gid", "p_date"]) else None,
    }
    return out


def boot_roi(profit, cost, gid, date, seed=0, B=B_BOOT):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    out = {"n": int(len(profit)), "cost_sum": float(np.sum(cost)),
           "profit_sum": float(np.sum(profit)),
           "roi": float(np.sum(profit) / np.sum(cost)) if np.sum(cost) > 0 else None}
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, C = _cluster_codes(cl)
        if C < 2:
            out[f"ci_{tag}"] = [None, None]
            out[f"p_le0_{tag}"] = None
            continue
        sp = np.bincount(codes, weights=profit, minlength=C)
        sc = np.bincount(codes, weights=cost, minlength=C)
        rng = np.random.default_rng(seed + (31 if tag == "gid" else 37))
        idx = _boot_idx(C, B, rng)
        pb = sp[idx].sum(axis=1)
        cbb = sc[idx].sum(axis=1)
        rb = np.where(cbb > 0, pb / np.maximum(cbb, 1e-12), np.nan)
        out[f"ci_{tag}"] = _ci95(rb)
        out[f"p_le0_{tag}"] = float((np.sum(rb <= 0.0) + 1.0) / (B + 1.0))
    vals = [x for x in [out.get("p_le0_gid"), out.get("p_le0_date")] if x is not None]
    out["p_le0_cons"] = float(max(vals)) if vals else None
    return out


def boot_diff_means(y, flag, gid, date, seed=0, B=B_BOOT):
    y = np.asarray(y, float)
    f = np.asarray(flag, float)
    ok = np.isfinite(y) & np.isfinite(f)
    y, f = y[ok], f[ok]
    gid = np.asarray(gid)[ok]
    date = np.asarray(date)[ok]
    hi = f > 0.5
    lo = ~hi
    out = {"n": int(len(y)), "n_high": int(hi.sum()), "n_low": int(lo.sum()),
           "mean_high": float(np.mean(y[hi])) if hi.any() else None,
           "mean_low": float(np.mean(y[lo])) if lo.any() else None,
           "delta": float(np.mean(y[hi]) - np.mean(y[lo])) if hi.any() and lo.any() else None}
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, C = _cluster_codes(cl)
        if C < 2:
            out[f"ci_{tag}"] = [None, None]
            out[f"p_{tag}"] = None
            continue
        sh = np.bincount(codes, weights=np.where(hi, y, 0.0), minlength=C)
        sl = np.bincount(codes, weights=np.where(lo, y, 0.0), minlength=C)
        ch = np.bincount(codes, weights=hi.astype(float), minlength=C)
        cl_ = np.bincount(codes, weights=lo.astype(float), minlength=C)
        rng = np.random.default_rng(seed + (41 if tag == "gid" else 43))
        idx = _boot_idx(C, B, rng)
        bh = np.where(ch[idx].sum(1) > 0, sh[idx].sum(1) / np.maximum(ch[idx].sum(1), 1), np.nan)
        bl = np.where(cl_[idx].sum(1) > 0, sl[idx].sum(1) / np.maximum(cl_[idx].sum(1), 1), np.nan)
        db = bh - bl
        out[f"ci_{tag}"] = _ci95(db)
        out[f"p_{tag}"] = float((np.sum(db <= 0.0) + 1.0) / (B + 1.0))
    vals = [x for x in [out.get("p_gid"), out.get("p_date")] if x is not None]
    out["p_cons"] = float(max(vals)) if vals else None
    return out


class OffsetLogit:
    def __init__(self, C=C_MODEL):
        self.C = C
        self.med = None
        self.mu = None
        self.sd = None
        self.w = None

    def fit(self, X, y, offset):
        X = np.asarray(X, float)
        if X.ndim == 1:
            X = X.reshape(-1, 1)
        y = np.asarray(y, float)
        offset = np.clip(np.asarray(offset, float), -6.0, 6.0)
        self.med = np.nanmedian(X, axis=0)
        self.med = np.where(np.isfinite(self.med), self.med, 0.0)
        Xi = np.where(np.isfinite(X), X, self.med[None, :])
        self.mu = Xi.mean(axis=0)
        sd = Xi.std(axis=0)
        self.sd = np.where(sd > 1e-9, sd, 1.0)
        Xs = (Xi - self.mu) / self.sd
        reg = 1.0 / max(2.0 * self.C, 1e-6)

        def obj(w):
            z = offset + Xs @ w
            loss = float(np.sum(np.logaddexp(0.0, z) - y * z) + 0.5 * reg * np.sum(w * w))
            grad = Xs.T @ (sigmoid(z) - y) + reg * w
            return loss, grad

        res = minimize(obj, np.zeros(Xs.shape[1]), jac=True, method="L-BFGS-B",
                       options={"maxiter": 300})
        self.w = np.asarray(res.x, float)
        return self

    def predict(self, X, offset):
        X = np.asarray(X, float)
        if X.ndim == 1:
            X = X.reshape(-1, 1)
        Xi = np.where(np.isfinite(X), X, self.med[None, :])
        Xs = (Xi - self.mu) / self.sd
        offset = np.clip(np.asarray(offset, float), -6.0, 6.0)
        return np.clip(sigmoid(offset + Xs @ self.w), 1e-4, 1.0 - 1e-4)


# ------------------------------------------------------------------ raw boxes
def parse_raw_boxes():
    files = []
    for pat in BOX_GLOBS:
        files.extend(sorted(glob.glob(pat)))
    seen = set()
    prows, trows = [], []
    for p in files:
        try:
            d = json.load(open(p))
        except Exception:
            continue
        gid = str(d.get("id", ""))
        if not gid or gid in seen:
            continue
        seen.add(gid)
        raw = str(d.get("date", ""))
        try:
            date_et = datetime.fromisoformat(raw.replace("Z", "+00:00")).astimezone(ET).strftime("%Y-%m-%d")
        except Exception:
            date_et = raw[:10]
        season = "2026-27"
        teams = {}
        blocks = d.get("players", []) or []
        for t in blocks:
            ab = norm_team((t.get("team") or {}).get("abbreviation", ""))
            if not ab:
                continue
            st = (t.get("statistics") or [{}])[0]
            names = [str(x).upper() for x in (st.get("names") or [])]
            idx = {nm: i for i, nm in enumerate(names)}
            tr = dict(gid=gid, date_et=date_et, season=season, team=ab,
                      fga=0.0, fgm=0.0, tpa=0.0, tpm=0.0, fta=0.0, ftm=0.0,
                      oreb=0.0, dreb=0.0, reb=0.0, tov=0.0, ast=0.0, stl=0.0,
                      blk=0.0, pf=0.0, pts=0.0, tmin=0.0)
            for a in st.get("athletes", []) or []:
                ath = a.get("athlete", {}) or {}
                pid = str(ath.get("id", "") or "")
                name = str(ath.get("displayName", "") or "")
                pos_obj = ath.get("position") or {}
                pos = str(pos_obj.get("abbreviation", "") or pos_obj.get("name", "") or "")
                vals = a.get("stats", []) or []

                def gv(key, default=None):
                    i = idx.get(key)
                    if i is None or i >= len(vals):
                        return default
                    return vals[i]

                mn = _num(gv("MIN"))
                fgm, fga = parse_espn_stat(gv("FG"))
                tpm, tpa = parse_espn_stat(gv("3PT"))
                ftm, fta = parse_espn_stat(gv("FT"))
                dnp_flag = bool(a.get("didNotPlay", False))
                played = int((not dnp_flag) and np.isfinite(mn) and mn > 0)
                rec = dict(
                    gid=gid, date_et=date_et, season=season, team=ab, pid=pid,
                    name=name, nn=norm_name(name), posg=pos_group(pos),
                    starter=int(bool(a.get("starter", False))),
                    min=mn if played else 0.0,
                    pts=_num(gv("PTS"), 0.0) if played else 0.0,
                    reb=_num(gv("REB"), 0.0) if played else 0.0,
                    ast=_num(gv("AST"), 0.0) if played else 0.0,
                    tpm=tpm if played else 0.0, tpa=tpa if played else 0.0,
                    fgm=fgm if played else 0.0, fga=fga if played else 0.0,
                    ftm=ftm if played else 0.0, fta=fta if played else 0.0,
                    blk=_num(gv("BLK"), 0.0) if played else 0.0,
                    stl=_num(gv("STL"), 0.0) if played else 0.0,
                    pf=_num(gv("PF"), 0.0) if played else 0.0,
                    oreb=_num(gv("OREB"), 0.0) if played else 0.0,
                    dreb=_num(gv("DREB"), 0.0) if played else 0.0,
                    tov=_num(gv("TO"), 0.0) if played else 0.0,
                    played=played,
                )
                prows.append(rec)
                if played:
                    for k in ["fga", "fgm", "tpa", "tpm", "fta", "ftm", "oreb", "dreb",
                              "reb", "tov", "ast", "stl", "blk", "pf", "pts"]:
                        tr[k] += float(rec[k])
                    tr["tmin"] += float(rec["min"])
            teams[ab] = tr
        ab_list = list(teams.keys())
        opp_map = {}
        if len(ab_list) == 2:
            opp_map[ab_list[0]] = ab_list[1]
            opp_map[ab_list[1]] = ab_list[0]
        for ab, tr in teams.items():
            tr["opp"] = opp_map.get(ab, "")
            tr["poss"] = tr["fga"] + 0.44 * tr["fta"] - tr["oreb"] + tr["tov"]
            tr["pace_est"] = tr["poss"] * 240.0 / max(tr["tmin"], 1.0) if tr["tmin"] > 0 else np.nan
            trows.append(tr)
    opp_lookup = {(tr["gid"], tr["team"]): tr.get("opp", "") for tr in trows}
    for r in prows:
        r["opp"] = opp_lookup.get((r["gid"], r["team"]), "")
    pg_raw = pd.DataFrame(prows)
    tg_raw = pd.DataFrame(trows)
    log(f"Raw 2026-27 box: files={len(files)}, games={len(seen)}, player_rows={len(pg_raw):,}, "
        f"team_rows={len(tg_raw):,}, dates={pg_raw['date_et'].min() if len(pg_raw) else None}.."
        f"{pg_raw['date_et'].max() if len(pg_raw) else None}")
    return pg_raw, tg_raw


def load_combined_box():
    pg_raw, tg_raw = parse_raw_boxes()
    pf = pd.read_pickle(PF_PATH).copy()
    pf = pf[pd.to_numeric(pf.get("season"), errors="coerce").isin([2023, 2024, 2025])].copy()
    pf["season"] = pf["season"].astype(int).map(lambda s: f"{s}-{str(s + 1)[-2:]}")
    pf["date_et"] = pf["date"].astype(str).str[:10]
    pf["gid"] = pf["gid"].astype(str)
    pf["pid"] = pf["pid"].astype(str)
    pf["team"] = pf["team"].map(norm_team)
    pf["opp"] = pf["opp"].map(norm_team)
    pf["posg"] = pf["posg"].fillna("").map(pos_group)
    pf["played"] = 1
    pf["name"] = ""
    pf["nn"] = ""
    for c in ["min", "pts", "reb", "ast", "tpm", "fga", "fta", "fgm", "ftm",
              "tpa", "tov", "stl", "blk", "oreb", "dreb", "reb", "pf", "starter"]:
        pf[c] = pd.to_numeric(pf.get(c), errors="coerce").fillna(0.0)
    cols = list(dict.fromkeys(["gid", "date_et", "season", "team", "opp", "pid", "name", "nn", "posg",
                               "starter", "min", "pts", "reb", "ast", "tpm", "tpa", "fgm", "fga",
                               "ftm", "fta", "blk", "stl", "pf", "oreb", "dreb", "tov", "played"]))
    pg_hist = pf[cols].copy()
    for c in cols:
        if c not in pg_raw.columns:
            pg_raw[c] = np.nan if c not in ("gid", "date_et", "season", "team", "opp", "pid", "name",
                                            "nn", "posg") else ""
    pg_raw = pg_raw[cols].copy()
    pg_all = pd.concat([pg_hist, pg_raw], ignore_index=True)
    pg_all["date_et"] = pg_all["date_et"].astype(str).str[:10]
    pg_all["date_ord"] = pd.to_datetime(pg_all["date_et"], errors="coerce").map(
        lambda d: d.toordinal() if pd.notna(d) else np.nan)
    pg_all = pg_all[pg_all["date_ord"].notna()].copy()
    pg_all["date_ord"] = pg_all["date_ord"].astype(int)
    pg_all["nn"] = pg_all["name"].fillna("").map(norm_name)

    tg = pd.read_pickle(TG_PATH).copy()
    tg = tg[pd.to_numeric(tg.get("season"), errors="coerce").isin([2023, 2024, 2025])].copy()
    tg["season"] = tg["season"].astype(int).map(lambda s: f"{s}-{str(s + 1)[-2:]}")
    tg["date_et"] = tg["date"].astype(str).str[:10]
    tg["gid"] = tg["gid"].astype(str)
    tg["team"] = tg["team"].map(norm_team)
    tg["opp"] = tg["opp"].map(norm_team)
    tg_cols = ["gid", "date_et", "season", "team", "opp", "pace_est", "poss", "tmin",
               "fga", "fgm", "tpa", "tpm", "fta", "ftm", "oreb", "dreb", "reb", "tov",
               "ast", "stl", "blk", "pf", "pts"]
    tg_hist = pd.DataFrame(index=tg.index)
    tg_hist["gid"] = tg["gid"]
    tg_hist["date_et"] = tg["date_et"]
    tg_hist["season"] = tg["season"]
    tg_hist["team"] = tg["team"]
    tg_hist["opp"] = tg["opp"]
    tg_hist["pace_est"] = pd.to_numeric(tg.get("pace"), errors="coerce")
    tg_hist["poss"] = pd.to_numeric(tg.get("poss"), errors="coerce")
    tg_hist["tmin"] = pd.to_numeric(tg.get("tmin"), errors="coerce")
    tg_hist["ftm"] = pd.to_numeric(tg["ftm"], errors="coerce") if "ftm" in tg.columns else 0.0
    tg_hist["reb"] = pd.to_numeric(tg["reb"], errors="coerce") if "reb" in tg.columns else 0.0
    for c in ["fga", "fgm", "tpa", "tpm", "fta", "oreb", "dreb", "tov",
              "ast", "stl", "blk", "pf", "pts"]:
        tg_hist[c] = (pd.to_numeric(tg[c], errors="coerce").fillna(0.0)
                      if c in tg.columns else 0.0)
    tg_hist = tg_hist.fillna(0.0)[tg_cols].copy()
    for c in tg_cols:
        if c not in tg_raw.columns:
            tg_raw[c] = np.nan if c not in ("gid", "date_et", "season", "team", "opp") else ""
    tg_raw2 = tg_raw[tg_cols].copy()
    for c in ["pace_est", "poss", "tmin", "fga", "fgm", "tpa", "tpm", "fta", "ftm", "oreb",
              "dreb", "reb", "tov", "ast", "stl", "blk", "pf", "pts"]:
        tg_raw2[c] = pd.to_numeric(tg_raw2[c], errors="coerce").fillna(0.0)
    tg_hist = tg_hist.fillna(0.0)
    tg_all = pd.concat([tg_hist, tg_raw2], ignore_index=True)
    tg_all["date_et"] = tg_all["date_et"].astype(str).str[:10]
    tg_all["date_ord"] = pd.to_datetime(tg_all["date_et"], errors="coerce").map(
        lambda d: d.toordinal() if pd.notna(d) else np.nan)
    tg_all = tg_all[tg_all["date_ord"].notna()].copy()
    tg_all["date_ord"] = tg_all["date_ord"].astype(int)
    tg_all["pace_est"] = pd.to_numeric(tg_all["pace_est"], errors="coerce")
    tg_all["poss"] = pd.to_numeric(tg_all["poss"], errors="coerce")
    log(f"Combined box: player_rows={len(pg_all):,}, team_rows={len(tg_all):,}, "
        f"games={tg_all['gid'].nunique():,}, dates={tg_all['date_et'].min()}..{tg_all['date_et'].max()}")
    return pg_all, tg_all, pg_raw


# ------------------------------------------------------------------ box features
def _roll_team(df, cols, prefix):
    """Prior-10 rolling mean per team; strictly shift(1)."""
    out = {}
    g = df.groupby("team", sort=False)
    for c in cols:
        s = pd.to_numeric(df[c], errors="coerce")
        r = g[c].transform(lambda x: x.where(np.isfinite(x)).shift(1).rolling(10, min_periods=3).mean()) if False else None
        # vectorized below
    return out


def build_features(pg_all, tg_all):
    pg = pg_all[pg_all["played"] == 1].copy()
    for c in ["min", "pts", "reb", "ast", "tpm", "tpa", "fga", "fta", "fgm", "ftm",
              "tov", "stl", "blk", "oreb", "dreb", "reb", "pf", "starter"]:
        pg[c] = pd.to_numeric(pg.get(c), errors="coerce").fillna(0.0)
    # per-game shares/rates
    pg["usg_raw"] = pg["fga"] + 0.44 * pg["fta"] + pg["tov"]
    team_tot = pg.groupby(["gid", "team"])["usg_raw"].transform("sum").replace(0, np.nan)
    pg["usg_share"] = (pg["usg_raw"] / team_tot).fillna(0.0)
    team_ast = pg.groupby(["gid", "team"])["ast"].transform("sum").replace(0, np.nan)
    pg["ast_share"] = (pg["ast"] / team_ast).fillna(0.0)
    team_fga = pg.groupby(["gid", "team"])["fga"].transform("sum").replace(0, np.nan)
    team_fta = pg.groupby(["gid", "team"])["fta"].transform("sum").replace(0, np.nan)
    pg["fga_share"] = (pg["fga"] / team_fga).fillna(0.0)
    pg["fta_share"] = (pg["fta"] / team_fta).fillna(0.0)
    mins = pg["min"].replace(0, np.nan)
    pg["tpa_rate"] = (pg["tpa"] / mins * 36.0).fillna(0.0)
    pg["tpm_rate"] = (pg["tpm"] / mins * 36.0).fillna(0.0)
    pg["ast_rate"] = (pg["ast"] / mins * 36.0).fillna(0.0)
    pg["fta_rate"] = (pg["fta"] / mins * 36.0).fillna(0.0)
    pg["pts_rate"] = (pg["pts"] / mins * 36.0).fillna(0.0)
    pg["three_pct"] = np.where(pg["tpa"] > 0, pg["tpm"] / pg["tpa"], np.nan)
    pg = pg.sort_values(["pid", "date_ord", "gid"]).reset_index(drop=True)
    gp = pg.groupby("pid", sort=False)
    roll_cols = {
        "prior_min": "min", "prior_tpm_mean": "tpm", "prior_tpa_mean": "tpa",
        "prior_pts_mean": "pts", "prior_usg_share": "usg_share",
        "prior_ast_share": "ast_share", "prior_tpa_rate": "tpa_rate",
        "prior_tpm_rate": "tpm_rate", "prior_ast_rate": "ast_rate",
        "prior_fta_rate": "fta_rate", "prior_starter_rate": "starter",
    }
    for out_c, src in roll_cols.items():
        pg[out_c] = gp[src].transform(
            lambda x: x.shift(1).rolling(10, min_periods=3).mean())
    for out_c, src in {"prior_min_sd": "min", "prior_tpm_sd": "tpm",
                       "prior_tpa_sd": "tpa"}.items():
        pg[out_c] = gp[src].transform(
            lambda x: x.shift(1).rolling(10, min_periods=3).std(ddof=1))
    pg["prior_n"] = gp["min"].transform(
        lambda x: x.shift(1).rolling(10, min_periods=1).count())
    sum_tpm = gp["tpm"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).sum())
    sum_tpa = gp["tpa"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).sum())
    pg["prior_3p_pct"] = (sum_tpm + 0.36 * 20.0) / (sum_tpa + 20.0)
    # player prior means ast needed for star gravity
    pg["prior_ast_mean"] = gp["ast"].transform(
        lambda x: x.shift(1).rolling(10, min_periods=3).mean())

    # ---- team rolling context
    tg = tg_all.sort_values(["team", "date_ord", "gid"]).reset_index(drop=True).copy()
    for c in ["pace_est", "poss", "tmin", "fga", "fgm", "tpa", "tpm", "fta", "ftm",
              "oreb", "dreb", "reb", "tov", "ast", "stl", "blk", "pf", "pts"]:
        tg[c] = pd.to_numeric(tg.get(c), errors="coerce").fillna(0.0)
    # opponent totals via merge on (gid, opp) -> (gid, team)
    own_cols = ["gid", "team", "fga", "fgm", "tpa", "tpm", "fta", "ast", "tov", "poss"]
    opp_map = tg[own_cols].rename(columns={**{c: "o_" + c for c in own_cols if c not in ("gid", "team")},
                                            "team": "opp"})
    tg = tg.merge(opp_map, on=["gid", "opp"], how="left")
    for c in ["o_fga", "o_fgm", "o_tpa", "o_tpm", "o_fta", "o_ast", "o_tov", "o_poss"]:
        tg[c] = pd.to_numeric(tg.get(c), errors="coerce").fillna(0.0)
    poss = tg["poss"].replace(0, np.nan)
    oposs = tg["o_poss"].replace(0, np.nan)
    tg["g_pace"] = tg["pace_est"]
    tg["g_tpa_share"] = (tg["tpa"] / tg["fga"].replace(0, np.nan)).fillna(0.0)
    tg["g_tpa_rate"] = (tg["tpa"] / poss * 100.0).fillna(0.0)
    tg["g_tpm_rate"] = (tg["tpm"] / poss * 100.0).fillna(0.0)
    tg["g_tpm_pct"] = np.where(tg["tpa"] > 0, tg["tpm"] / tg["tpa"], 0.0)
    tg["g_ast_per_fgm"] = (tg["ast"] / tg["fgm"].replace(0, np.nan)).fillna(0.0)
    tg["g_fta_rate"] = (tg["fta"] / poss * 100.0).fillna(0.0)
    tg["g_def_3pa_share"] = (tg["o_tpa"] / tg["o_fga"].replace(0, np.nan)).fillna(0.0)
    tg["g_def_2pa_share"] = ((tg["o_fga"] - tg["o_tpa"]) / tg["o_fga"].replace(0, np.nan)).fillna(0.0)
    tg["g_def_3pa_rate"] = (tg["o_tpa"] / oposs * 100.0).fillna(0.0)
    tg["g_def_3pm_rate"] = (tg["o_tpm"] / oposs * 100.0).fillna(0.0)
    tg["g_def_3p_pct"] = np.where(tg["o_tpa"] > 0, tg["o_tpm"] / tg["o_tpa"], 0.0)
    tg["g_def_fta_rate"] = (tg["o_fta"] / oposs * 100.0).fillna(0.0)
    tg["g_def_ast_per_fgm"] = (tg["o_ast"] / tg["o_fgm"].replace(0, np.nan)).fillna(0.0)
    tg["g_def_blk_rate"] = (tg["blk"] / tg["o_fga"].replace(0, np.nan)).fillna(0.0)
    tg["g_def_tov_forced"] = (tg["o_tov"] / oposs * 100.0).fillna(0.0)
    tg_roll = {
        "team_pace10": "g_pace", "team_3pa_share10": "g_tpa_share",
        "team_3pa_rate10": "g_tpa_rate", "team_3pm_rate10": "g_tpm_rate",
        "team_3p_pct10": "g_tpm_pct", "team_ast_per_fgm10": "g_ast_per_fgm",
        "team_fta_rate10": "g_fta_rate",
        "def_3pa_share10": "g_def_3pa_share", "def_2pa_share10": "g_def_2pa_share",
        "def_3pa_rate10": "g_def_3pa_rate", "def_3pm_rate10": "g_def_3pm_rate",
        "def_3p_pct10": "g_def_3p_pct", "def_fta_rate10": "g_def_fta_rate",
        "def_ast_per_fgm10": "g_def_ast_per_fgm", "def_blk_rate10": "g_def_blk_rate",
        "def_tov_forced10": "g_def_tov_forced",
    }
    gtg = tg.groupby("team", sort=False)
    for out_c, src in tg_roll.items():
        tg[out_c] = gtg[src].transform(
            lambda x: x.shift(1).rolling(10, min_periods=3).mean())
    # rest / b2b per team game
    def _rest(grp):
        rd = grp["date_ord"].diff()
        return rd
    tg["rest_days"] = gtg["date_ord"].transform(lambda x: x.diff().fillna(7.0))
    tg["b2b"] = (tg["rest_days"] <= 1).astype(float)
    tg_keep = ["gid", "team", "date_et", "season", "opp", "rest_days", "b2b"] + list(tg_roll.keys())
    team_roll = tg[tg_keep].copy()

    # ---- attach own team and opponent defensive context to player rows
    feat = pg.copy()
    own_off = team_roll[["gid", "team", "rest_days", "b2b", "team_pace10",
                         "team_3pa_share10", "team_3pa_rate10", "team_3pm_rate10",
                         "team_3p_pct10", "team_ast_per_fgm10", "team_fta_rate10"]].copy()
    feat = feat.merge(own_off, on=["gid", "team"], how="left")
    opp_def = team_roll[["gid", "team", "team_pace10", "def_3pa_share10", "def_2pa_share10",
                         "def_3pa_rate10", "def_3pm_rate10", "def_3p_pct10",
                         "def_fta_rate10", "def_ast_per_fgm10", "def_blk_rate10",
                         "def_tov_forced10"]].copy()
    opp_def = opp_def.rename(columns={
        "team": "opp", "team_pace10": "opp_pace10",
        "def_3pa_share10": "opp_def_3pa_share10", "def_2pa_share10": "opp_def_2pa_share10",
        "def_3pa_rate10": "opp_def_3pa_rate10", "def_3pm_rate10": "opp_def_3pm_rate10",
        "def_3p_pct10": "opp_def_3p_pct10", "def_fta_rate10": "opp_def_fta_rate10",
        "def_ast_per_fgm10": "opp_def_ast_per_fgm10", "def_blk_rate10": "opp_def_blk_rate10",
        "def_tov_forced10": "opp_def_tov_forced10",
    })
    feat = feat.merge(opp_def, on=["gid", "opp"], how="left")

    # ---- star drive-and-kick gravity per team-game (prior-10 rotation top usage)
    eligible = feat[(feat["prior_n"] >= MIN_PRIOR_GAMES) & (feat["prior_min"] >= ROLE_MIN)].copy()
    if len(eligible) == 0:
        eligible = feat[feat["prior_n"] >= MIN_PRIOR_GAMES].copy()
    eligible["_order"] = eligible["prior_usg_share"].fillna(-1.0)
    idx = eligible.groupby(["gid", "team"], sort=False)["_order"].idxmax()
    star_rows = eligible.loc[idx].copy()
    star_rows["star_pid"] = star_rows["pid"]
    star_rows["star_usg"] = star_rows["prior_usg_share"].fillna(0.0)
    star_rows["star_ast_rate"] = star_rows["prior_ast_rate"].fillna(0.0)
    star_rows["star_ast_share"] = star_rows["prior_ast_share"].fillna(0.0)
    star_rows["star_fta_rate"] = star_rows["prior_fta_rate"].fillna(0.0)
    star_rows["star_tpm_rate"] = star_rows["prior_tpm_rate"].fillna(0.0)
    star_cols = ["gid", "team", "star_pid", "star_usg", "star_ast_rate",
                 "star_ast_share", "star_fta_rate", "star_tpm_rate"]
    star_keep = star_rows[star_cols].drop_duplicates(["gid", "team"])
    feat = feat.merge(star_keep, on=["gid", "team"], how="left")
    for c in ["star_usg", "star_ast_rate", "star_ast_share", "star_fta_rate", "star_tpm_rate"]:
        feat[c] = pd.to_numeric(feat[c], errors="coerce").fillna(0.0)
    feat["star_drive_kick_gravity"] = feat["star_ast_rate"] * feat["team_3pa_share10"].fillna(0.0)
    feat["star_assist_3pm_proxy"] = feat["star_ast_share"] * feat["team_3pm_rate10"].fillna(0.0)
    feat["role_player"] = (
        (feat["prior_min"].fillna(0.0) >= ROLE_MIN) &
        (feat["prior_usg_share"].fillna(0.0) < STAR_USG) &
        (feat["prior_tpa_mean"].fillna(0.0) >= ROLE_TPA)
    ).astype(float)
    feat["opp_pack_paint_index"] = feat["opp_def_3pa_share10"].fillna(0.0) - feat["opp_def_2pa_share10"].fillna(0.0)
    feat["weakside_gravity"] = feat["opp_def_3pa_share10"].fillna(0.0) * feat["star_drive_kick_gravity"]
    feat["corner_gravity_index"] = feat["weakside_gravity"] * feat["prior_tpa_rate"].fillna(0.0)
    feat["role_corner_exposure"] = feat["role_player"] * feat["corner_gravity_index"]
    feat["corner3_ceiling_index"] = (feat["prior_tpm_rate"].fillna(0.0) *
                                     (1.0 + feat["opp_def_3pa_share10"].fillna(0.0)) *
                                     (1.0 + feat["star_drive_kick_gravity"]))
    feat["paint_pack_x_player3pa"] = feat["opp_pack_paint_index"] * feat["prior_tpa_rate"].fillna(0.0)
    feat["star_grav_x_player3pa"] = feat["star_drive_kick_gravity"] * feat["prior_tpa_rate"].fillna(0.0)
    feat["star_assist3_x_player3pa"] = feat["star_assist_3pm_proxy"] * feat["prior_tpa_rate"].fillna(0.0)
    feat["weakside_lowusg"] = feat["weakside_gravity"] * (1.0 - feat["prior_usg_share"].fillna(0.0))
    feat["paint_pack_x_star"] = feat["opp_pack_paint_index"] * feat["star_drive_kick_gravity"]
    feat["opp_switch_x_star"] = feat["opp_def_ast_per_fgm10"].fillna(0.0) * feat["star_ast_rate"].fillna(0.0)
    feat["opp_rim_x_star"] = feat["opp_def_fta_rate10"].fillna(0.0) * feat["star_drive_kick_gravity"]
    feat["grav_x_min30"] = feat["star_drive_kick_gravity"] * (feat["prior_min"].fillna(0.0) / 30.0)
    feat["c3_pt_diet"] = feat["prior_tpa_rate"].fillna(0.0) * (1.0 + feat["opp_pack_paint_index"])
    feat["star_usg_x_concede"] = feat["star_usg"] * feat["opp_def_3pa_share10"].fillna(0.0)
    feat["is_guard"] = (feat["posg"] == "G").astype(int)
    feat["is_wing"] = (feat["posg"] == "F").astype(int)
    feat["is_big"] = (feat["posg"] == "C").astype(int)
    for c in ["team_pace10", "opp_pace10", "opp_def_3pa_share10", "opp_def_2pa_share10",
              "opp_def_3pa_rate10", "opp_def_3pm_rate10", "opp_def_3p_pct10",
              "opp_def_fta_rate10", "opp_def_ast_per_fgm10", "opp_def_blk_rate10",
              "team_3pa_share10", "team_3pm_rate10", "rest_days", "b2b"]:
        feat[c] = pd.to_numeric(feat[c], errors="coerce").fillna(0.0)
    feat_cols = [c for c in feat.columns if c not in ("name", "nn")]
    feat_df = feat[feat_cols].copy()
    # team_df for validation / PBP star mapping
    team_df = team_roll.copy()
    team_df = team_df.merge(
        star_keep[["gid", "team", "star_pid", "star_usg", "star_ast_rate",
                   "star_ast_share", "star_fta_rate"]], on=["gid", "team"], how="left")
    team_df["star_drive_kick_gravity"] = (
        team_df["star_ast_rate"].fillna(0.0) * team_df["team_3pa_share10"].fillna(0.0))
    log(f"Box features built: player_rows={len(feat_df):,}, team_rows={len(team_df):,}")
    return feat_df, team_df


# ------------------------------------------------------------------ side prep
def _colnum(df, name, fill=0.0):
    if name in df.columns:
        s = pd.to_numeric(df[name], errors="coerce")
        if isinstance(s, pd.DataFrame):
            s = s.iloc[:, 0]
        return s.fillna(fill)
    return pd.Series(fill, index=df.index, dtype=float)


def prepare_side_features(df):
    df = df.copy()
    pm = pd.to_numeric(df.get("prior_tpm_mean"), errors="coerce").to_numpy(float)
    ps = pd.to_numeric(df.get("prior_tpm_sd"), errors="coerce").to_numpy(float)
    ps = np.where(np.isfinite(ps), np.maximum(ps, MIN_SD_TPM), MIN_SD_TPM)
    pr = pd.to_numeric(df.get("prior_tpm_rate"), errors="coerce").to_numpy(float)
    pr = np.where(np.isfinite(pr), pr, 0.0)
    line = pd.to_numeric(df["line"], errors="coerce").to_numpy(float)
    side_l = df["side"].astype(str).str.lower().to_numpy()
    yes = (side_l == "yes").astype(int)
    sign = np.where(yes == 1, 1.0, -1.0)
    df["side_yes"] = yes
    df["prior_stat_mean"] = pm
    df["prior_stat_sd"] = ps
    df["prior_stat_rate"] = pr
    df["z_side"] = sign * (pm - line) / ps
    df["cushion_side"] = sign * (pm - line)
    zz = (line - pm) / ps
    p_over = np.clip(norm.sf(zz), 1e-4, 1.0 - 1e-4)
    df["p_CONT"] = np.where(yes == 1, p_over, 1.0 - p_over)
    cg = _colnum(df, "corner_gravity_index")
    df["corner_x_cushion"] = cg * df["cushion_side"].fillna(0.0)
    for c in CREATIVE_FEATS:
        if c not in df.columns:
            df[c] = 0.0
        df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0.0)
    for c in PBP_FEATS:
        if c not in df.columns:
            df[c] = np.nan
        df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


# ------------------------------------------------------------------ PBP parse
def _map_slim(d):
    out = {}
    for c in d.get("competitors") or []:
        if c.get("id") is not None and c.get("abbr"):
            out[str(c["id"])] = norm_team(c["abbr"])
    return out


def _map_raw(d):
    out = {}
    bx = d.get("boxscore") or {}
    for t in bx.get("teams") or []:
        tm = t.get("team") or {}
        if tm.get("id") is not None and tm.get("abbreviation"):
            out[str(tm["id"])] = norm_team(tm["abbreviation"])
    return out


PBP_DIST_RE = re.compile(r"(\d+)[- ]foot three point")


def parse_pbp_all():
    team_counts = {}
    player_counts = {}
    assist_counts = {}
    gmeta = {}
    gteams = {}
    files = [(p, "slim") for p in sorted(glob.glob(SLIM_SUMMARY_GLOB))]
    files += [(p, "raw") for p in sorted(glob.glob(RAW_SUMMARY_GLOB))]
    n_ok = 0
    for p, kind in files:
        try:
            d = json.load(open(p))
        except Exception:
            continue
        if kind == "slim":
            gid = str(d.get("id", ""))
            raw_date = str(d.get("date", ""))
            season = "2025-26"
            tmap = _map_slim(d)
            plays = d.get("plays") or []
        else:
            hdr = d.get("header") or {}
            gid = str(hdr.get("id", ""))
            comps = hdr.get("competitions") or [{}]
            raw_date = str(comps[0].get("date", "") if comps else "")
            season = "2026-27"
            tmap = _map_raw(d)
            plays = d.get("plays") or []
        if not gid or not tmap or not plays:
            continue
        try:
            date_et = datetime.fromisoformat(raw_date.replace("Z", "+00:00")).astimezone(ET).strftime("%Y-%m-%d")
        except Exception:
            date_et = raw_date[:10]
        if not date_et or date_et == "":
            continue
        n_ok += 1
        gmeta[gid] = dict(date_et=date_et, season=season)
        for pl in plays:
            if kind == "slim":
                txt = str(pl.get("t", "")) + " " + str(pl.get("x", ""))
                tid = str(pl.get("tm", ""))
                ath = pl.get("ath") or []
                shooter = str(ath[0]) if ath else ""
                assister = str(ath[1]) if len(ath) > 1 else ""
            else:
                txt = str(pl.get("text", ""))
                tid = str((pl.get("team") or {}).get("id", ""))
                parts = pl.get("participants") or []
                shooter = str(((parts[0] or {}).get("athlete") or {}).get("id", "")) if parts else ""
                assister = str(((parts[1] or {}).get("athlete") or {}).get("id", "")) if len(parts) > 1 else ""
            low = txt.lower()
            if "three point" not in low:
                continue
            team = tmap.get(tid, "")
            if not team:
                continue
            made = ("makes" in low) and ("misses" not in low)
            m = PBP_DIST_RE.search(low)
            dist = int(m.group(1)) if m else None
            corner = bool(dist is not None and dist <= 23)
            key = (gid, team)
            tc = team_counts.get(key)
            if tc is None:
                tc = dict(c3_pa=0, c3_pm=0, t3_pa=0, t3_pm=0, ab3_pa=0, ab3_pm=0, ast3_pm=0)
                team_counts[key] = tc
            tc["t3_pa"] += 1
            if made:
                tc["t3_pm"] += 1
            if corner:
                tc["c3_pa"] += 1
                if made:
                    tc["c3_pm"] += 1
            else:
                tc["ab3_pa"] += 1
                if made:
                    tc["ab3_pm"] += 1
            if made and assister and "assists" in low:
                tc["ast3_pm"] += 1
                ak = (gid, team, assister)
                assist_counts[ak] = assist_counts.get(ak, 0) + 1
            if shooter:
                pk = (gid, shooter)
                pc = player_counts.get(pk)
                if pc is None:
                    pc = dict(c3_pa=0, c3_pm=0, t3_pa=0, t3_pm=0)
                    player_counts[pk] = pc
                pc["t3_pa"] += 1
                if made:
                    pc["t3_pm"] += 1
                if corner:
                    pc["c3_pa"] += 1
                    if made:
                        pc["c3_pm"] += 1
            gteams.setdefault(gid, set()).add(team)
    rows = []
    for (gid, team), tc in team_counts.items():
        gm = gmeta.get(gid, {})
        rows.append(dict(gid=gid, team=team, date_et=gm.get("date_et", ""),
                         season=gm.get("season", ""), **tc))
    pbp_team = pd.DataFrame(rows)
    prows = []
    for (gid, pid), pc in player_counts.items():
        gm = gmeta.get(gid, {})
        prows.append(dict(gid=gid, pid=pid, date_et=gm.get("date_et", ""),
                          season=gm.get("season", ""), **pc))
    pbp_player = pd.DataFrame(prows)
    assign = pd.DataFrame([dict(gid=a, team=b, assist_pid=c, ast3=v)
                           for (a, b, c), v in assist_counts.items()])
    if len(assign):
        assign["assist_pid"] = assign["assist_pid"].astype(str)
    else:
        assign = pd.DataFrame(columns=["gid", "team", "assist_pid", "ast3"])
    log(f"PBP parsed: files_ok={n_ok}, team_games={len(pbp_team):,}, player_games={len(pbp_player):,}, "
        f"team_3pa={int(pbp_team['t3_pa'].sum()) if len(pbp_team) else 0}, "
        f"corner_3pa={int(pbp_team['c3_pa'].sum()) if len(pbp_team) else 0}")
    return pbp_team, pbp_player, assign, gteams


def build_pbp_features(pbp_team, pbp_player, assign, gteams, tg_all, team_df):
    if len(pbp_team) == 0:
        return {}, {}
    p = pbp_team.copy()
    p["gid"] = p["gid"].astype(str)
    p["team"] = p["team"].map(norm_team)
    # opp pairing
    p["opp"] = ""
    for gid, grp in p.groupby("gid", sort=False):
        teams = grp["team"].tolist()
        if len(teams) == 2:
            m = {teams[0]: teams[1], teams[1]: teams[0]}
            p.loc[grp.index, "opp"] = grp["team"].map(m)
    # poss from tg_all
    poss_df = tg_all[["gid", "team", "poss"]].copy()
    poss_df["gid"] = poss_df["gid"].astype(str)
    poss_df["team"] = poss_df["team"].map(norm_team)
    poss_df = poss_df.drop_duplicates(["gid", "team"])
    p = p.merge(poss_df, on=["gid", "team"], how="left")
    p["poss"] = pd.to_numeric(p["poss"], errors="coerce").fillna(100.0).replace(0, 100.0)
    # opponent offense (def allowed)
    opp = p[["gid", "team", "c3_pa", "c3_pm", "t3_pa", "t3_pm", "poss"]].rename(columns={
        "team": "opp", "c3_pa": "o_c3_pa", "c3_pm": "o_c3_pm",
        "t3_pa": "o_t3_pa", "t3_pm": "o_t3_pm", "poss": "o_poss"})
    p = p.merge(opp, on=["gid", "opp"], how="left")
    for c in ["o_c3_pa", "o_c3_pm", "o_t3_pa", "o_t3_pm", "o_poss"]:
        p[c] = pd.to_numeric(p.get(c), errors="coerce").fillna(0.0)
    # star-assisted 3PM
    star_map = team_df[["gid", "team", "star_pid"]].copy() if "star_pid" in team_df.columns else pd.DataFrame(columns=["gid", "team", "star_pid"])
    star_map["gid"] = star_map["gid"].astype(str)
    star_map["team"] = star_map["team"].map(norm_team)
    star_map = star_map.drop_duplicates(["gid", "team"])
    a = assign.copy()
    if len(a):
        a["gid"] = a["gid"].astype(str)
        a["team"] = a["team"].map(norm_team)
        a = a.merge(star_map, on=["gid", "team"], how="left")
        a["is_star"] = (a["assist_pid"].astype(str) == a["star_pid"].astype(str)).astype(int)
        sa = a[a["is_star"] == 1].groupby(["gid", "team"], as_index=False)["ast3"].sum().rename(
            columns={"ast3": "star_ast3pm"})
    else:
        sa = pd.DataFrame(columns=["gid", "team", "star_ast3pm"])
    p = p.merge(sa, on=["gid", "team"], how="left")
    p["star_ast3pm"] = pd.to_numeric(p.get("star_ast3pm"), errors="coerce").fillna(0.0)
    # per-game rates
    p["own_c3_share_g"] = (p["c3_pa"] / p["t3_pa"].replace(0, np.nan)).fillna(0.0)
    p["own_c3_rate_g"] = p["c3_pa"] / p["poss"] * 100.0
    p["star_ast3pm_rate_g"] = p["star_ast3pm"] / p["poss"] * 100.0
    p["ast3pm_rate_g"] = p["ast3_pm"] / p["poss"] * 100.0 if "ast3_pm" in p.columns else 0.0
    p["def_c3_share_g"] = (p["o_c3_pa"] / p["o_t3_pa"].replace(0, np.nan)).fillna(0.0)
    p["def_c3_rate_g"] = p["o_c3_pa"] / p["o_poss"].replace(0, np.nan).fillna(100.0) * 100.0
    p["date_et"] = p["date_et"].astype(str).str[:10]
    p["date_ord"] = pd.to_datetime(p["date_et"], errors="coerce").map(
        lambda d: d.toordinal() if pd.notna(d) else np.nan)
    p = p[p["date_ord"].notna()].copy()
    p["date_ord"] = p["date_ord"].astype(int)
    p = p.sort_values(["team", "date_ord", "gid"]).reset_index(drop=True)
    gp = p.groupby("team", sort=False)
    roll_map = {
        "team_pbp_c3_share10": "own_c3_share_g",
        "team_pbp_c3_rate10": "own_c3_rate_g",
        "star_pbp_ast3pm_rate10": "star_ast3pm_rate_g",
        "team_pbp_ast3pm_rate10": "ast3pm_rate_g",
        "def_pbp_c3_share_allowed10": "def_c3_share_g",
        "def_pbp_c3_rate_allowed10": "def_c3_rate_g",
    }
    for out_c, src in roll_map.items():
        p[out_c] = gp[src].transform(lambda x: x.shift(1).rolling(10, min_periods=3).mean())
    p["team_pbp_n"] = gp["own_c3_share_g"].transform(
        lambda x: x.shift(1).rolling(10, min_periods=1).count())
    own = p[["gid", "team", "team_pbp_c3_share10", "team_pbp_c3_rate10",
             "star_pbp_ast3pm_rate10", "team_pbp_ast3pm_rate10", "team_pbp_n"]].copy()
    ded = p[["gid", "team", "def_pbp_c3_share_allowed10", "def_pbp_c3_rate_allowed10",
             "team_pbp_n"]].copy().rename(columns={
        "team": "opp", "def_pbp_c3_share_allowed10": "opp_pbp_def_c3_share10",
        "def_pbp_c3_rate_allowed10": "opp_pbp_def_c3_rate10", "team_pbp_n": "opp_pbp_def_n"})
    # player PBP rolling corner-3 share
    pp = pbp_player.copy()
    pp["gid"] = pp["gid"].astype(str)
    pp["pid"] = pp["pid"].astype(str)
    pp["date_et"] = pp["date_et"].astype(str).str[:10]
    pp["date_ord"] = pd.to_datetime(pp["date_et"], errors="coerce").map(
        lambda d: d.toordinal() if pd.notna(d) else np.nan)
    pp = pp[pp["date_ord"].notna()].copy()
    pp["date_ord"] = pp["date_ord"].astype(int)
    pp = pp.sort_values(["pid", "date_ord", "gid"]).reset_index(drop=True)
    gp2 = pp.groupby("pid", sort=False)
    sum_c3 = gp2["c3_pa"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).sum())
    sum_t3 = gp2["t3_pa"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).sum())
    pp["player_pbp_c3_share_prior10"] = (sum_c3 + 0.5) / (sum_t3 + 2.0)
    pp["player_pbp_n"] = gp2["c3_pa"].transform(
        lambda x: x.shift(1).rolling(10, min_periods=1).count())
    pplayer = pp[["gid", "pid", "player_pbp_c3_share_prior10", "player_pbp_n"]].copy()
    return {"own": own, "def": ded, "player": pplayer, "team_pbp": p}


def load_hist_legs(feat_df):
    l = pd.read_parquet(LEGS_PATH)
    audit = {
        "total_rows": int(len(l)),
        "nba_rows": int((l["sport"] == "NBA").sum()),
        "nba_translated_main_fair_banned": int(((l["sport"] == "NBA") &
                                               (l["price_source"] == "translated_main_fair")).sum()),
        "nba_consensus_main_rows": int(((l["sport"] == "NBA") &
                                        (l["price_source"] == "consensus_main")).sum()),
    }
    l = l[(l["sport"] == "NBA") & (l["price_source"] == "consensus_main") &
          (l["market"].isin(STATS)) &
          (l["side"].astype(str).str.upper().isin(["YES", "NO"]))].copy()
    l["fair"] = pd.to_numeric(l["fair"], errors="coerce")
    l["ask"] = pd.to_numeric(l["ask"], errors="coerce")
    l["line"] = pd.to_numeric(l["line"], errors="coerce")
    l["y"] = pd.to_numeric(l["hit"], errors="coerce")
    l = l[l["fair"].notna() & l["ask"].notna() & l["line"].notna() & l["y"].notna()]
    l = l[l["fair"].between(1e-4, 1 - 1e-4) & l["ask"].between(1e-4, 1 - 1e-4)]
    audit["fair_eq_ask_rate"] = float((l["fair"] - l["ask"]).abs().le(1e-9).mean()) if len(l) else None
    l = l[(l["fair"] - l["ask"]).abs() > 1e-9].copy()
    audit["alt_dist_nonzero"] = int((pd.to_numeric(l.get("alt_dist"), errors="coerce").fillna(0) != 0).sum()) if "alt_dist" in l.columns else 0
    l["gid"] = l["gid"].astype(str)
    l["nn"] = l["entity"].map(norm_name)
    l["date"] = l["date"].astype(str).str[:10]
    l = l[~l["date"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    b = pd.read_parquet(BASE_PATH).copy()
    b["gid"] = b["gid"].astype(str)
    b["pid"] = b["pid"].astype(str)
    b["nn"] = b["player"].map(norm_name)
    bb = b.drop_duplicates(["gid", "nn", "stat"])[["gid", "nn", "stat", "pid", "team", "opp", "line", "posg_pf"]].copy()
    x = l.merge(bb, left_on=["gid", "nn", "market"], right_on=["gid", "nn", "stat"], how="left")
    audit["base_join_match_rate"] = float(x["pid"].notna().mean()) if len(x) else None
    audit["line_match_rate"] = float((pd.to_numeric(x["line_x"], errors="coerce") ==
                                      pd.to_numeric(x["line_y"], errors="coerce")).mean()) if len(x) else None
    x = x[x["pid"].notna()].copy()
    x = x.rename(columns={"entity": "player", "line_x": "line", "market": "market"})
    keep = ["gid", "date", "season", "pid", "player", "market", "team", "opp", "line",
            "ask", "fair", "y", "side", "posg_pf"]
    x = x[keep].copy()
    x["season"] = x["season"].astype(str)
    x["date"] = x["date"].astype(str).str[:10]
    x["posg"] = x["posg_pf"].fillna("F").map(pos_group)
    x["posg"] = x["posg"].where(x["posg"].isin(["G", "F", "C"]), "F")
    fcols = [c for c in feat_df.columns if c not in ["date_et", "season", "team", "opp", "posg"]]
    feat2 = feat_df[["gid", "pid"] + [c for c in fcols if c not in ("gid", "pid")]].copy()
    feat2 = feat2.drop_duplicates(["gid", "pid"])
    x = x.merge(feat2, on=["gid", "pid"], how="left")
    x = x[x["prior_n"].notna() & (x["prior_n"] >= MIN_PRIOR_GAMES)].copy()
    x["is_guard"] = (x["posg"] == "G").astype(int)
    x["is_wing"] = (x["posg"] == "F").astype(int)
    x["is_big"] = (x["posg"] == "C").astype(int)
    x = prepare_side_features(x)
    x["is_main"] = 1
    x["is_hl"] = x["ask"].between(0.35, 0.65).astype(int)
    x["p_B1"] = np.clip(x["fair"], 1e-4, 1 - 1e-4)
    audit["featured_rows"] = int(len(x))
    audit["featured_by_season"] = {str(k): int(v) for k, v in x.groupby("season").size().items()}
    audit["yes_35_70_rows"] = int(((x["side_yes"] == 1) & x["ask"].between(0.35, 0.70)).sum())
    audit["role_yes_35_70_rows"] = int(((x["side_yes"] == 1) & x["ask"].between(0.35, 0.70) &
                                        (x["role_player"] == 1)).sum())
    audit["gid_unique_by_season_sum"] = int(x.groupby("season")["gid"].nunique().sum())
    log(f"Hist legs: consensus_main tpm rows={audit['nba_consensus_main_rows']:,}, featured={len(x):,}, "
        f"YES35-70={audit['yes_35_70_rows']:,}, ROLE_YES35-70={audit['role_yes_35_70_rows']:,}, "
        f"by_season={audit['featured_by_season']}")
    return x, audit


def prereg_thresholds(hist):
    tr = hist[(hist["season"] == "2023-24") & (hist["side_yes"] == 1) &
              (hist["ask"].between(0.35, 0.70)) & (hist["role_player"] == 1)].copy()
    if len(tr) < 30:
        tr = hist[(hist["season"] == "2023-24") & (hist["side_yes"] == 1) &
                  (hist["ask"].between(0.35, 0.70))].copy()
    q = THR_Q
    thr = {
        "quantile": q, "f1_train_n": int(len(tr)),
        "pack_paint": float(np.nanquantile(tr["opp_pack_paint_index"], q)),
        "star_gravity": float(np.nanquantile(tr["star_drive_kick_gravity"], q)),
        "weakside_gravity": float(np.nanquantile(tr["weakside_gravity"], q)),
        "corner_gravity": float(np.nanquantile(tr["corner_gravity_index"], q)),
    }
    log(f"Prereg thresholds (F1 train n={thr['f1_train_n']:,}): {thr}")
    return thr


def cell_masks(df, thr, main_only=True):
    side_yes = pd.to_numeric(df["side_yes"], errors="coerce").fillna(0) == 1
    askv = pd.to_numeric(df["ask"], errors="coerce")
    role = pd.to_numeric(df.get("role_player"), errors="coerce").fillna(0) >= 0.5
    main = (pd.to_numeric(df.get("is_main"), errors="coerce").fillna(1) == 1)
    # role_pack_paint etc computed from role flag AND thresholds (role already on player, thresholds on features)
    base_yes = side_yes & askv.between(0.35, 0.70)
    base_hl = side_yes & askv.between(0.35, 0.65)
    if main_only:
        base_yes = base_yes & main
        base_hl = base_hl & main
    pack = pd.to_numeric(df.get("opp_pack_paint_index"), errors="coerce").fillna(-9) >= thr["pack_paint"]
    grav = pd.to_numeric(df.get("star_drive_kick_gravity"), errors="coerce").fillna(-9) >= thr["star_gravity"]
    ws = pd.to_numeric(df.get("weakside_gravity"), errors="coerce").fillna(-9) >= thr["weakside_gravity"]
    cg = pd.to_numeric(df.get("corner_gravity_index"), errors="coerce").fillna(-9) >= thr["corner_gravity"]
    role_yes = base_yes & role
    masks = {
        "YES_35_70": base_yes,
        "HL_35_65": base_hl,
        "ROLE_YES_35_70": role_yes,
        "ROLE_WING_YES_35_70": role_yes & ((pd.to_numeric(df.get("is_guard"), errors="coerce").fillna(0) >= 1) |
                                           (pd.to_numeric(df.get("is_wing"), errors="coerce").fillna(0) >= 1)),
        "ROLE_PACK_PAINT": role_yes & pack,
        "ROLE_STAR_GRAVITY": role_yes & grav,
        "ROLE_CORNER_GRAVITY": role_yes & ws,
        "ROLE_CORNER_GRAVITY_TOP": role_yes & cg,
    }
    return masks


def fit_predict_fold(tr, te, feats):
    p_all = np.full(len(te), np.nan)
    # Train YES-side only: YES/NO mirror rows cancel symmetric feature gradients.
    tr_all = tr[(tr["market"] == "tpm") & (tr["side_yes"] == 1)]
    te_all = te[(te["market"] == "tpm") & (te["side_yes"] == 1)]
    if len(tr_all) < 50 or len(te_all) == 0:
        return p_all
    mdl = OffsetLogit(C=C_MODEL).fit(
        tr_all[feats].to_numpy(float),
        tr_all["y"].to_numpy(float),
        logit(np.clip(tr_all["p_B1"].to_numpy(float), 1e-4, 1 - 1e-4)))
    pos = te.index.get_indexer(te_all.index)
    p_all[pos] = mdl.predict(
        te_all[feats].to_numpy(float),
        logit(np.clip(te_all["p_B1"].to_numpy(float), 1e-4, 1 - 1e-4)))
    return p_all


def run_hist_folds(hist, thr):
    formal = []
    fold_out = {}
    seed_i = 0
    for fold in FOLDS:
        tr = hist[hist["season"].isin(fold["train"])].copy()
        te = hist[hist["season"] == fold["test"]].copy()
        overlap = len(set(tr["gid"]) & set(te["gid"]))
        chrono = bool(pd.to_datetime(tr["date"]).max() < pd.to_datetime(te["date"]).min())
        preds = {}
        for mname, feats in [("GRAVITY_LOGIT", GRAVITY_FEATS),
                             ("CREATIVE_GRAVITY_LOGIT", CREATIVE_FEATS)]:
            preds[mname] = fit_predict_fold(tr, te, feats)
        te = te.copy()
        for mname, p in preds.items():
            te["p_" + mname] = p
        fold_info = {
            "train_rows": int(len(tr)), "test_rows": int(len(te)),
            "train_seasons": fold["train"], "test_season": fold["test"],
            "gid_overlap": int(overlap), "chronology": chrono,
            "test_dates": [str(te["date"].min()), str(te["date"].max())],
            "train_dates": [str(tr["date"].min()), str(tr["date"].max())],
            "cells": {},
        }
        masks = cell_masks(te, thr, main_only=False)
        for cell in HIST_CELLS:
            mask = masks.get(cell)
            if mask is None or int(mask.sum()) < MIN_CELL_N:
                fold_info["cells"][cell] = {"n": int(mask.sum()) if mask is not None else 0,
                                            "insufficient": True}
                continue
            sub = te[mask].copy()
            c_out = {"n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
                     "n_dates": int(sub["date"].nunique()),
                     "dates": [str(sub["date"].min()), str(sub["date"].max())]}
            for mname in ["GRAVITY_LOGIT", "CREATIVE_GRAVITY_LOGIT"]:
                pcol = "p_" + mname
                if not sub[pcol].notna().all():
                    continue
                seed_i += 1
                st = boot_two_metrics(sub["y"], sub[pcol], sub["p_B1"],
                                      sub["gid"].astype(str).to_numpy(),
                                      sub["date"].astype(str).to_numpy(),
                                      seed=SEED + 1000 + seed_i, B=B_BOOT)
                st["brier_B1_cont"] = float(np.mean((sub["p_CONT"] - sub["y"]) ** 2))
                st["logloss_B1_cont"] = float(-np.mean(
                    sub["y"] * np.log(sub["p_CONT"].clip(1e-6, 1)) +
                    (1 - sub["y"]) * np.log((1 - sub["p_CONT"]).clip(1e-6, 1))))
                c_out[mname] = st
                for metric in ["d_brier", "d_ll"]:
                    formal.append({
                        "id": f"{fold['name']}|{cell}|{mname}|{metric}",
                        "family": "HIST_PROB", "fold": fold["name"], "cell": cell,
                        "model": mname, "metric": metric,
                        "n": int(st["n"]), "delta": st[metric],
                        "ci_gid": st["ci_gid"][metric], "ci_date": st["ci_date"][metric],
                        "p_raw": st["p_cons"][metric],
                    })
            fold_info["cells"][cell] = c_out
        fold_out[fold["name"]] = fold_info
        log(f"Fold {fold['name']}: train={len(tr):,}, test={len(te):,}, overlap={overlap}, "
            f"chrono={chrono}, cells={HIST_CELLS}")
    return fold_out, formal


def run_t2735u_hist(hist, thr):
    formal = []
    out = {}
    seed_i = 0
    for fold in FOLDS:
        tr = hist[hist["season"].isin(fold["train"])].copy()
        te = hist[hist["season"] == fold["test"]].copy()
        base_te = te[(te["side_yes"] == 1) & (te["ask"].between(0.35, 0.70)) &
                     (te["role_player"] == 1)].copy()
        for cand in CREATIVE_CANDIDATES:
            if cand not in tr.columns:
                continue
            p_all = np.full(len(te), np.nan)
            tr_all = tr[(tr["market"] == "tpm") & (tr["side_yes"] == 1)]
            te_all = te[(te["market"] == "tpm") & (te["side_yes"] == 1)]
            if len(tr_all) < 50 or len(te_all) == 0:
                continue
            mdl = OffsetLogit(C=C_MODEL).fit(
                tr_all[[cand]].to_numpy(float),
                tr_all["y"].to_numpy(float),
                logit(np.clip(tr_all["p_B1"].to_numpy(float), 1e-4, 1 - 1e-4)))
            p_all[te.index.get_indexer(te_all.index)] = mdl.predict(
                te_all[[cand]].to_numpy(float),
                logit(np.clip(te_all["p_B1"].to_numpy(float), 1e-4, 1 - 1e-4)))
            te["p_cand"] = p_all
            sub = te[(te["side_yes"] == 1) & (te["ask"].between(0.35, 0.70)) &
                     (te["role_player"] == 1)].copy()
            if len(sub) < MIN_CELL_N or not sub["p_cand"].notna().all():
                continue
            seed_i += 1
            st = boot_two_metrics(sub["y"], sub["p_cand"], sub["p_B1"],
                                  sub["gid"].astype(str).to_numpy(),
                                  sub["date"].astype(str).to_numpy(),
                                  seed=SEED + 5000 + seed_i, B=B_BOOT)
            out[f"{fold['name']}|{cand}"] = {
                "n": int(st["n"]), "d_brier": st["d_brier"], "d_ll": st["d_ll"],
                "ci_gid_brier": st["ci_gid"]["d_brier"], "ci_date_brier": st["ci_date"]["d_brier"],
                "ci_gid_ll": st["ci_gid"]["d_ll"], "ci_date_ll": st["ci_date"]["d_ll"],
            }
            for metric in ["d_brier", "d_ll"]:
                formal.append({
                    "id": f"T2735U|{fold['name']}|{cand}|{metric}",
                    "family": "T2735U_HIST", "fold": fold["name"],
                    "cell": "ROLE_YES_35_70", "model": cand, "metric": metric,
                    "n": int(st["n"]), "delta": st[metric],
                    "ci_gid": st["ci_gid"][metric], "ci_date": st["ci_date"][metric],
                    "p_raw": st["p_cons"][metric],
                })
    log(f"t2735u creative WF tests: {len(formal)} formal cells")
    return out, formal


# ------------------------------------------------------------------ F3 panel
def load_results_map():
    rc = {"yes": 0, "no": 0, "scalar": 0, "void": 0, "other": 0}
    res = {}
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
                rc[rr] += 1
                res[str(r["ticker"])] = 1 if rr == "yes" else 0
            elif rr == "scalar":
                rc["scalar"] += 1
            elif rr == "void":
                rc["void"] += 1
            else:
                rc["other"] += 1
    return res, rc


def load_f3_panel(feat_df, pg_raw, res_map):
    res_df = pd.DataFrame({"ticker": list(res_map.keys()), "y": list(res_map.values())})
    con = duckdb.connect()
    con.register("res", res_df)
    snaps = sorted(glob.glob(QUOTE_GLOB))
    total_rows = int(con.sql(
        f"SELECT count(*) FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)").fetchall()[0][0])
    meta = con.sql(f"""
        SELECT q.ticker, any_value(q.series) series, any_value(q.sport) sport,
               any_value(q.game_start_utc) gst
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q JOIN res USING(ticker)
        GROUP BY q.ticker
    """).fetchdf()
    meta["date"] = pd.to_datetime(meta["gst"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    dec_meta = meta[(meta["date"] >= "2026-12-01") & (meta["date"] <= "2026-12-31") &
                    ~meta["date"].astype(str).str.slice(5, 10).isin(NOV_EXCL)].copy()
    nba_meta = dec_meta[(dec_meta["sport"] == "NBA") & (dec_meta["series"].isin(PROP_SERIES))].copy()
    valid_sides = con.sql(f"""
        SELECT q.ticker, q.side, any_value(q.series) series, any_value(q.sport) sport,
               any_value(q.game_start_utc) gst
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q JOIN res USING(ticker)
        WHERE q.side IN ('yes','no') AND q.pregame AND q.ask_valid
          AND q.bid > 0 AND q.ask > 0 AND q.ask < 1
          AND (q.ask - q.bid) >= 0 AND (q.ask - q.bid) <= {SPREAD_MAX}
          AND q.minutes_to_tip > 5 AND q.game_start_utc IS NOT NULL
        GROUP BY q.ticker, q.side
    """).fetchdf()
    valid_sides["date"] = pd.to_datetime(valid_sides["gst"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    valid_dec = valid_sides[(valid_sides["date"] >= "2026-12-01") & (valid_sides["date"] <= "2026-12-31") &
                            ~valid_sides["date"].astype(str).str.slice(5, 10).isin(NOV_EXCL)].copy()
    entry = con.sql(f"""
        WITH q AS (
            SELECT q.ticker, q.side, q.series, q.line, q.player, q.team, q.game_key,
                   q.snapshot_ts_utc, q.game_start_utc, q.minutes_to_tip,
                   q.bid, q.ask, q.yes_bid, q.yes_ask, q.no_bid, q.no_ask, q.injury_status, res.y,
                   ROW_NUMBER() OVER (PARTITION BY q.ticker, q.side
                       ORDER BY abs(q.minutes_to_tip - 60), CAST(q.snapshot_ts_utc AS TIMESTAMPTZ)) rn
            FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q JOIN res USING(ticker)
            WHERE q.sport = 'NBA' AND q.series IN ('KXNBA3PT')
              AND q.side IN ('yes','no') AND q.pregame AND q.ask_valid
              AND q.bid > 0 AND q.ask > 0 AND q.ask < 1
              AND (q.ask - q.bid) >= 0 AND (q.ask - q.bid) <= {SPREAD_MAX}
              AND q.minutes_to_tip > 5 AND q.minutes_to_tip < 400
              AND q.game_start_utc IS NOT NULL
        )
        SELECT * EXCLUDE (rn) FROM q WHERE rn = 1
    """).fetchdf()
    con.close()
    entry["date"] = pd.to_datetime(entry["game_start_utc"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    entry = entry[(entry["date"] >= "2026-12-01") & (entry["date"] <= "2026-12-31") &
                  ~entry["date"].astype(str).str.slice(5, 10).isin(NOV_EXCL)].copy()
    entry["ticker"] = entry["ticker"].astype(str)
    entry["side_l"] = entry["side"].astype(str).str.lower()
    entry["ask"] = pd.to_numeric(entry["ask"], errors="coerce")
    entry["bid"] = pd.to_numeric(entry["bid"], errors="coerce")
    entry["line"] = pd.to_numeric(entry["line"], errors="coerce")
    entry["y_side"] = np.where(entry["side_l"] == "yes", entry["y"].astype(float),
                               1.0 - entry["y"].astype(float))
    entry["team"] = entry["team"].map(norm_team)
    entry["market"] = entry["series"].map(SERIES_STAT)
    ydf = entry[entry["side_l"] == "yes"].copy()
    ydf["yes_mid"] = (ydf["bid"] + ydf["ask"]) / 2.0
    ydf["d50"] = (ydf["yes_mid"] - 0.5).abs()
    ydf = ydf.sort_values(["date", "game_key", "series", "player", "team", "d50", "line", "ticker"])
    ydf["rk"] = ydf.groupby(["date", "game_key", "series", "player", "team"]).cumcount() + 1
    ml = ydf[ydf["rk"] == 1][["date", "game_key", "series", "player", "team", "line"]].rename(
        columns={"line": "main_line"})
    entry = entry.merge(ml, on=["date", "game_key", "series", "player", "team"], how="left")
    entry = entry[entry["main_line"].notna()].copy()
    entry["is_main"] = (entry["line"] == entry["main_line"]).astype(int)
    entry["is_alt"] = (entry["is_main"] == 0).astype(int)
    entry["is_hl"] = entry["ask"].between(0.35, 0.65).astype(int)

    raw_map, raw_dup = {}, {}
    for r in pg_raw.itertuples(index=False):
        nn = norm_name(getattr(r, "name", ""))
        key = (str(r.date_et), nn)
        raw_map.setdefault(key, r)
        raw_dup[(str(r.date_et), nn, norm_team(r.team))] = r
    recs = []
    n_unmatched = n_dnp = 0
    for r in entry.itertuples(index=False):
        nn = norm_name(getattr(r, "player", ""))
        br = raw_map.get((str(r.date), nn))
        if br is None:
            br = raw_dup.get((str(r.date), nn, norm_team(getattr(r, "team", ""))))
        if br is None:
            n_unmatched += 1
            continue
        if int(br.played) != 1:
            n_dnp += 1
            continue
        rec = dict(
            gid=str(br.gid), pid=str(br.pid), date=str(r.date), season="2026-27",
            player=str(r.player), market=str(r.market), series=str(r.series),
            team=norm_team(br.team), opp=norm_team(br.opp), posg=str(br.posg),
            line=float(r.line), ask=float(r.ask), bid=float(r.bid),
            y=float(r.y_side), side=str(r.side_l), ticker=str(r.ticker),
            gid_k=str(r.game_key), main_line=float(r.main_line),
            is_main=int(r.is_main), is_alt=int(r.is_alt), is_hl=int(r.is_hl),
            p_market_mid=float((r.bid + r.ask) / 2.0),
            minutes_to_tip=float(r.minutes_to_tip), injury_status=str(r.injury_status),
        )
        recs.append(rec)
    base = pd.DataFrame(recs)
    if len(base) == 0:
        cov = {"quote_files": len(snaps), "quote_total_rows": total_rows,
               "settled_et_dates_dec": int(dec_meta["date"].nunique()),
               "settled_valid_ticker_sides_dec": int(len(valid_dec)),
               "featured_dates": 0}
        return base, cov
    fcols = [c for c in feat_df.columns if c not in ["date_et", "team", "opp", "posg", "season"]]
    feat2 = feat_df[["gid", "pid"] + [c for c in fcols if c not in ("gid", "pid")]].drop_duplicates(["gid", "pid"])
    base = base.merge(feat2, on=["gid", "pid"], how="left")
    raw_feat_rows = int(len(base))
    base = base[base["prior_n"].notna() & (base["prior_n"] >= MIN_PRIOR_GAMES)].copy()
    base["posg"] = base["posg"].map(pos_group)
    base["posg"] = base["posg"].where(base["posg"].isin(["G", "F", "C"]), "F")
    base["is_guard"] = (base["posg"] == "G").astype(int)
    base["is_wing"] = (base["posg"] == "F").astype(int)
    base["is_big"] = (base["posg"] == "C").astype(int)
    base = prepare_side_features(base)
    base["p_B1"] = np.clip(pd.to_numeric(base["p_market_mid"], errors="coerce"), 1e-4, 1 - 1e-4)
    fwd_all_legs = fwd_all_dates = fwd_nba_legs = fwd_nba_dates = 0
    try:
        fw = pd.read_parquet(FWD_PATH, columns=["sport", "date"])
        fw["date"] = fw["date"].astype(str).str[:10]
        fw_dec = fw[(fw["date"] >= "2026-12-01") & (fw["date"] <= "2026-12-31") &
                    ~fw["date"].str.slice(5, 10).isin(NOV_EXCL)]
        fwd_all_legs = int(len(fw_dec))
        fwd_all_dates = int(fw_dec["date"].nunique())
        fw_nba = fw_dec[fw_dec["sport"] == "NBA"]
        fwd_nba_legs = int(len(fw_nba))
        fwd_nba_dates = int(fw_nba["date"].nunique())
    except Exception as e:
        log(f"forward legs coverage warning: {e}")
    cov = {
        "quote_files": int(len(snaps)), "quote_total_rows": int(total_rows),
        "settled_et_dates_dec": int(dec_meta["date"].nunique()),
        "settled_valid_ticker_sides_dec": int(len(valid_dec)),
        "nba_3pt_tickers_dec": int(nba_meta["ticker"].nunique()),
        "nba_3pt_dates_dec": int(nba_meta["date"].nunique()),
        "entry_ticker_sides": int(len(entry)), "entry_tickers": int(entry["ticker"].nunique()),
        "row_dates": int(entry["date"].nunique()),
        "main_line_sides": int(entry["is_main"].sum()),
        "yes_35_70_main": int(((entry["side_l"] == "yes") & (entry["ask"].between(0.35, 0.70)) &
                               (entry["is_main"] == 1)).sum()),
        "yes_35_70_all_lines": int(((entry["side_l"] == "yes") & (entry["ask"].between(0.35, 0.70))).sum()),
        "matched_box_raw": int(raw_feat_rows), "unmatched_box": int(n_unmatched),
        "dnp_excluded": int(n_dnp),
        "featured_rows": int(len(base)), "featured_dates": int(base["date"].nunique()),
        "featured_games": int(base["gid"].nunique()),
        "featured_main_yes_35_70": int(((base["side_yes"] == 1) & (base["ask"].between(0.35, 0.70)) &
                                        (base["is_main"] == 1)).sum()),
        "featured_main_role_yes_35_70": int(((base["side_yes"] == 1) & (base["ask"].between(0.35, 0.70)) &
                                             (base["is_main"] == 1) & (base["role_player"] == 1)).sum()),
        "forward_dec_all_legs": fwd_all_legs, "forward_dec_all_dates": fwd_all_dates,
        "forward_dec_nba_legs": fwd_nba_legs, "forward_dec_nba_dates": fwd_nba_dates,
        "translated_main_fair_rows_used": 0, "nov28_29_excluded": 1,
    }
    log(f"F3 panel: entry_sides={len(entry):,}, matched={raw_feat_rows:,}, featured={len(base):,}, "
        f"dates={cov['featured_dates']}, games={cov['featured_games']}, unmatched={n_unmatched}, dnp={n_dnp}, "
        f"main_yes_35_70={cov['featured_main_yes_35_70']}, role_main_yes_35_70={cov['featured_main_role_yes_35_70']}")
    return base, cov


def train_final_models(hist):
    models = {}
    h = hist[(hist["market"] == "tpm") & (hist["side_yes"] == 1)].copy()
    for mname, feats in [("GRAVITY_LOGIT", GRAVITY_FEATS),
                         ("CREATIVE_GRAVITY_LOGIT", CREATIVE_FEATS)]:
        mdl = OffsetLogit(C=C_MODEL).fit(
            h[feats].to_numpy(float), h["y"].to_numpy(float),
            logit(np.clip(h["p_B1"].to_numpy(float), 1e-4, 1 - 1e-4)))
        models[mname] = (feats, mdl)
    return models


def predict_panel(df, models):
    df = df.copy()
    for mname, (feats, mdl) in models.items():
        p = mdl.predict(df[feats].to_numpy(float),
                        logit(np.clip(df["p_B1"].to_numpy(float), 1e-4, 1 - 1e-4)))
        df["p_" + mname] = p
    return df


def eval_f3(f3, thr):
    out = {"cells": {}}
    formal = []
    masks = cell_masks(f3, thr, main_only=True)
    # extra descriptive cells (all lines / alt lines)
    side_yes = f3["side_yes"] == 1
    askv = f3["ask"]
    masks["ALL_LINES_YES_35_70"] = side_yes & askv.between(0.35, 0.70)
    masks["ALT_YES_35_70"] = side_yes & askv.between(0.35, 0.70) & (f3["is_main"] == 0)
    seed_i = 0
    for cell in F3_CELLS:
        mask = masks.get(cell)
        if mask is None or int(mask.sum()) == 0:
            out["cells"][cell] = {"n": 0, "insufficient": True}
            continue
        sub = f3[mask].copy()
        c_out = {"n": int(len(sub)), "n_games": int(sub["gid_k"].nunique()),
                 "n_dates": int(sub["date"].nunique()),
                 "n_tickers": int(sub["ticker"].nunique()),
                 "dates": [str(sub["date"].min()), str(sub["date"].max())],
                 "hit_rate": float(sub["y"].mean()), "mean_ask": float(sub["ask"].mean()),
                 "mean_p_model": float(sub["p_GRAVITY_LOGIT"].mean())}
        sub["cost"] = sub["ask"] + taker_fee(sub["ask"].to_numpy(float))
        sub["profit"] = sub["y"] - sub["cost"]
        for mname in ["GRAVITY_LOGIT", "CREATIVE_GRAVITY_LOGIT"]:
            pcol = "p_" + mname
            pm = np.clip(sub[pcol].to_numpy(float), 1e-6, 1 - 1e-6)
            y = sub["y"].to_numpy(float)
            mk = np.clip(sub["p_market_mid"].to_numpy(float), 1e-6, 1 - 1e-6)
            c_out[f"diag_{mname}"] = {
                "brier_model": float(np.mean((pm - y) ** 2)),
                "brier_market_mid": float(np.mean((mk - y) ** 2)),
                "logloss_model": float(-np.mean(y * np.log(pm) + (1 - y) * np.log(1 - pm))),
                "logloss_market_mid": float(-np.mean(y * np.log(mk) + (1 - y) * np.log(1 - mk))),
            }
        for arm in ["ROI_ALL", "ROI_EDGE"]:
            s2 = sub if arm == "ROI_ALL" else sub[sub["p_GRAVITY_LOGIT"] > sub["cost"]].copy()
            if len(s2) == 0:
                c_out[arm] = {"n": 0, "insufficient": True}
                continue
            seed_i += 1
            roi = boot_roi(s2["profit"].to_numpy(float), s2["cost"].to_numpy(float),
                           s2["gid_k"].astype(str).to_numpy(), s2["date"].astype(str).to_numpy(),
                           seed=SEED + 2000 + seed_i, B=B_BOOT)
            roi["hit_rate"] = float(s2["y"].mean())
            roi["mean_ask"] = float(s2["ask"].mean())
            roi["n_games"] = int(s2["gid_k"].nunique())
            roi["n_dates"] = int(s2["date"].nunique())
            c_out[arm] = roi
            if len(s2) >= MIN_ROI_N:
                formal.append({
                    "id": f"F3|{cell}|{arm}|roi", "family": "F3_ROI", "fold": "F3",
                    "cell": cell, "model": "GRAVITY_LOGIT", "metric": "roi",
                    "n": int(len(s2)), "delta": roi["roi"],
                    "ci_gid": roi["ci_gid"], "ci_date": roi["ci_date"],
                    "p_raw": roi["p_le0_cons"], "n_dates": int(roi["n_dates"]),
                })
        out["cells"][cell] = c_out
    out["main_base_n"] = int(masks["YES_35_70"].sum())
    out["primary_f3_panel"] = f3[masks["YES_35_70"]].copy()
    log(f"F3 eval: main_base={int(masks['YES_35_70'].sum())}, cells={F3_CELLS}")
    return out, formal


def run_shadow_maker(f3, thr):
    spec = importlib.util.spec_from_file_location("maker_fill_simulator", str(MAKER_SIM))
    MS = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(MS)
    sh = MS.standardize_shadow_cache(str(SHADOW_SIM))
    sh["slate_date"] = sh["slate_date"].astype(str)
    sh["gid"] = sh["gid"].astype(str)
    sh["side_l"] = sh["side"].astype(str).str.lower()
    sh["spread"] = pd.to_numeric(sh["spread"], errors="coerce")
    sh["minutes_to_tip"] = pd.to_numeric(sh["minutes_to_tip"], errors="coerce")
    sh = sh[(sh["sport"] == "NBA") & (sh["series"].isin(PROP_SERIES)) &
            (sh["side_l"].isin(["yes", "no"])) & (sh["spread"] <= SPREAD_MAX + 1e-6) &
            (sh["minutes_to_tip"] > 0) & (sh["bid"] > 0) & (sh["ask"] > 0) & (sh["ask"] < 1)].copy()
    dates = sorted(sh["slate_date"].dropna().unique().tolist())
    # merge static features/flags from F3 panel on ticker+side
    f3cols = ["ticker", "side", "gid", "pid", "posg", "team", "opp", "line", "main_line",
              "is_main", "is_alt", "is_hl", "role_player", "is_guard", "is_wing", "is_big",
              "opp_pack_paint_index", "star_drive_kick_gravity", "weakside_gravity",
              "corner_gravity_index", "prior_n", "prior_tpm_mean", "prior_tpm_sd",
              "prior_tpm_rate", "p_GRAVITY_LOGIT", "p_B1"]
    for c in GRAVITY_FEATS + CREATIVE_FEATS:
        if c not in f3cols and c in f3.columns:
            f3cols.append(c)
    f3cols = list(dict.fromkeys([c for c in f3cols if c in f3.columns]))
    base = sh.merge(f3[f3cols], on=["ticker", "side"], how="inner", suffixes=("", "_f"))
    n_unm = int(len(sh) - len(base))
    if len(base) == 0:
        return {"shadow_cache_rows": int(len(sh)), "returns": {}, "insufficient": True,
                "formal": []}
    base["ask"] = pd.to_numeric(base["ask"], errors="coerce")
    base["side_yes"] = (base["side_l"] == "yes").astype(int)
    # rebuild side features only where missing? F3 already has p_B1/p_GRAVITY_LOGIT.
    base["model_p"] = pd.to_numeric(base.get("p_GRAVITY_LOGIT"), errors="coerce")
    base["hit"] = pd.to_numeric(base["hit"], errors="coerce")
    masks = cell_masks(base, thr, main_only=True)
    masks["SH_HL_35_65"] = (base["side_yes"] == 1) & base["ask"].between(0.35, 0.65) & (base["is_main"] == 1)
    masks["SH_ALL_LINES_YES_35_70"] = (base["side_yes"] == 1) & base["ask"].between(0.35, 0.70)
    out_cells = {}
    formal = []
    seed_i = 0
    for name, mask in masks.items():
        sub = base[mask].copy()
        if len(sub) == 0:
            out_cells["SH_" + name] = {"n": 0, "insufficient": True}
            continue
        co = {"n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
              "n_dates": int(sub["slate_date"].nunique()),
              "n_fills_bid": int(pd.to_numeric(sub.get("fill_at_L"), errors="coerce").fillna(0).sum())}
        for tag, lim, fill in [("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")]:
            seed_i += 1
            try:
                st = MS.cell_stats(sub, lim, fill, B=B_BOOT, seed=SEED + 3000 + seed_i, include_date=True)
            except Exception as e:
                co[tag] = {"error": str(e)}
                continue
            if st is None:
                continue
            pt = st["point"]
            co[tag] = {
                "point": {kk: pt.get(kk) for kk in [
                    "n", "n_fill", "fill_rate", "y_all", "y_fill", "y_unfilled",
                    "adverse_vs_all", "adverse_vs_unfilled", "mean_ask", "realized_minus_ask",
                    "tail_bust_rate", "roi_fill_ceil", "roi_fill_ceil_07", "roi_fill_exact",
                    "roi_fill_fee0", "roi_uncond_ceil", "close_price", "edge_cents_fill",
                    "n_games", "n_dates"]},
                "ci_gid": {kk: st.get("ci_gid", {}).get(kk) for kk in
                           ["roi_fill_ceil", "adverse_vs_all", "y_fill", "fill_rate"]},
                "ci_date": {kk: st.get("ci_date", {}).get(kk) for kk in
                            ["roi_fill_ceil", "adverse_vs_all", "y_fill", "fill_rate"]},
                "p_roi_gid": st.get("ci_gid", {}).get("p_roi_fill_pos"),
                "p_roi_date": st.get("ci_date", {}).get("p_roi_fill_pos"),
            }
            if tag == "bid" and pt.get("n_fill", 0) >= MIN_ROI_N:
                pvals = [x for x in [co[tag]["p_roi_gid"], co[tag]["p_roi_date"]] if x is not None]
                formal.append({
                    "id": f"MAKER|{name}|{tag}|roi_fill", "family": "MAKER", "fold": "F3",
                    "cell": name, "model": "MAKER", "metric": "roi_fill",
                    "n": int(pt.get("n_fill", 0)), "delta": pt.get("roi_fill_ceil"),
                    "ci_gid": co[tag]["ci_gid"].get("roi_fill_ceil"),
                    "ci_date": co[tag]["ci_date"].get("roi_fill_ceil"),
                    "p_raw": float(max(pvals)) if pvals else None,
                    "n_dates": int(pt.get("n_dates", 0)),
                })
        out_cells["SH_" + name] = co
    log(f"Shadow maker: NBA 3PT rows={len(base):,}, dates={len(dates)}, unmatched={n_unm}, "
        f"cells={list(out_cells.keys())}")
    return {"shadow_cache_rows": int(len(sh)), "shadow_nba_rows": int(len(base)),
            "unmatched_ticker_side": int(n_unm), "shadow_dates": dates,
            "cells": out_cells, "formal": formal}


# ------------------------------------------------------------------ PBP arm / empirical
def run_pbp_arm(hist, f3, thr, models_final):
    """Empirical box-vs-PBP validation + supplementary PBP arm."""
    # Train PBP model on 2025-26 consensus main rows with finite PBP features
    out = {"empirical": None, "arm_f3": None, "hist_split": None, "formal": []}
    formal = []
    pbp_cols = PBP_EXTRA
    h26 = hist[(hist["season"] == "2025-26") & (hist["side_yes"] == 1)].copy()
    need = h26[pbp_cols].notna().all(axis=1)
    h26p = h26[need].copy()
    if len(h26p) >= 200 and len(f3) > 0:
        mdl = OffsetLogit(C=C_MODEL).fit(
            h26p[PBP_FEATS].to_numpy(float), h26p["y"].to_numpy(float),
            logit(np.clip(h26p["p_B1"].to_numpy(float), 1e-4, 1 - 1e-4)))
        f3p = f3.copy()
        pbp_ok = f3p[pbp_cols].notna().any(axis=1)
        p = np.full(len(f3p), np.nan)
        if int(pbp_ok.sum()) > 0:
            p[pbp_ok.to_numpy()] = mdl.predict(
                f3p.loc[pbp_ok, PBP_FEATS].to_numpy(float),
                logit(np.clip(f3p.loc[pbp_ok, "p_B1"].to_numpy(float), 1e-4, 1 - 1e-4)))
        f3p["p_PBP_LOGIT"] = p
        out["arm_f3"] = {"n_f3_pbp_rows": int(pbp_ok.sum()),
                         "n_train_rows": int(len(h26p)), "cells": {}}
        masks = cell_masks(f3p, thr, main_only=True)
        seed_i = 0
        for cell in ["YES_35_70", "ROLE_YES_35_70", "ROLE_CORNER_GRAVITY"]:
            mask = masks.get(cell)
            if mask is None:
                continue
            sub = f3p[mask & f3p["p_PBP_LOGIT"].notna()].copy()
            if len(sub) == 0:
                out["arm_f3"]["cells"][cell] = {"n": 0}
                continue
            sub["cost"] = sub["ask"] + taker_fee(sub["ask"].to_numpy(float))
            sub["profit"] = sub["y"] - sub["cost"]
            co = {"n": int(len(sub)), "n_dates": int(sub["date"].nunique()),
                  "hit_rate": float(sub["y"].mean()), "mean_ask": float(sub["ask"].mean())}
            for arm in ["ROI_ALL", "ROI_EDGE"]:
                s2 = sub if arm == "ROI_ALL" else sub[sub["p_PBP_LOGIT"] > sub["cost"]].copy()
                if len(s2) == 0:
                    co[arm] = {"n": 0, "insufficient": True}
                    continue
                seed_i += 1
                roi = boot_roi(s2["profit"].to_numpy(float), s2["cost"].to_numpy(float),
                               s2["gid_k"].astype(str).to_numpy(), s2["date"].astype(str).to_numpy(),
                               seed=SEED + 7000 + seed_i, B=B_BOOT)
                roi["n_dates"] = int(s2["date"].nunique())
                co[arm] = roi
                if arm == "ROI_ALL" and len(s2) >= MIN_ROI_N:
                    formal.append({
                        "id": f"PBP_F3|{cell}|{arm}|roi", "family": "PBP_F3",
                        "fold": "F3", "cell": cell, "model": "PBP_LOGIT", "metric": "roi",
                        "n": int(len(s2)), "delta": roi["roi"],
                        "ci_gid": roi["ci_gid"], "ci_date": roi["ci_date"],
                        "p_raw": roi["p_le0_cons"], "n_dates": int(roi["n_dates"]),
                    })
            out["arm_f3"]["cells"][cell] = co
        out["arm_f3"]["formal"] = formal
    # Within-2025-26 chronological split (PBP features)
    if len(h26p) >= 200:
        dates = sorted(h26p["date"].astype(str).unique())
        cut = dates[int(len(dates) * 0.6)] if len(dates) >= 5 else dates[len(dates) // 2]
        tr = h26p[h26p["date"] < cut].copy()
        te = h26p[h26p["date"] >= cut].copy()
        if len(tr) >= 100 and len(te) >= 100:
            mdl2 = OffsetLogit(C=C_MODEL).fit(
                tr[PBP_FEATS].to_numpy(float), tr["y"].to_numpy(float),
                logit(np.clip(tr["p_B1"].to_numpy(float), 1e-4, 1 - 1e-4)))
            te["p_PBP_LOGIT"] = mdl2.predict(
                te[PBP_FEATS].to_numpy(float),
                logit(np.clip(te["p_B1"].to_numpy(float), 1e-4, 1 - 1e-4)))
            masks = cell_masks(te, thr, main_only=False)
            hs = {"cut_date": str(cut), "train_n": int(len(tr)), "test_n": int(len(te)),
                  "cells": {}}
            seed_i = 0
            for cell in ["YES_35_70", "ROLE_YES_35_70"]:
                mask = masks.get(cell)
                if mask is None or int(mask.sum()) < MIN_CELL_N:
                    hs["cells"][cell] = {"n": int(mask.sum()) if mask is not None else 0}
                    continue
                sub = te[mask]
                seed_i += 1
                st = boot_two_metrics(sub["y"], sub["p_PBP_LOGIT"], sub["p_B1"],
                                      sub["gid"].astype(str).to_numpy(),
                                      sub["date"].astype(str).to_numpy(),
                                      seed=SEED + 7500 + seed_i, B=B_BOOT)
                hs["cells"][cell] = {"n": int(st["n"]), "d_brier": st["d_brier"],
                                     "d_ll": st["d_ll"],
                                     "ci_gid_brier": st["ci_gid"]["d_brier"],
                                     "ci_date_brier": st["ci_date"]["d_brier"],
                                     "ci_gid_ll": st["ci_gid"]["d_ll"],
                                     "ci_date_ll": st["ci_date"]["d_ll"]}
                for metric in ["d_brier", "d_ll"]:
                    formal.append({
                        "id": f"PBP_HIST|{cell}|PBP_LOGIT|{metric}",
                        "family": "PBP_HIST", "fold": "F2b",
                        "cell": cell, "model": "PBP_LOGIT", "metric": metric,
                        "n": int(st["n"]), "delta": st[metric],
                        "ci_gid": st["ci_gid"][metric], "ci_date": st["ci_date"][metric],
                        "p_raw": st["p_cons"][metric],
                    })
            out["hist_split"] = hs
    out["formal"] = formal
    return out


# ------------------------------------------------------------------ bootstrap / gates
def finalize_formal(formal):
    pvals = [r.get("p_raw") for r in formal]
    qb = bh_adjust(pvals)
    qh = holm_adjust(pvals)
    for r, a, b in zip(formal, qb, qh):
        r["q_bh"] = None if not np.isfinite(a) else float(a)
        r["q_holm"] = None if not np.isfinite(b) else float(b)
    return formal


def compute_gates(hist_formal, t2735_formal, f3_formal, maker_formal, pbp_formal,
                  cov, f3_out, shadow, thr):
    all_formal = hist_formal + t2735_formal + f3_formal + maker_formal + pbp_formal
    cov_gate = bool(cov.get("settled_et_dates_dec", 0) >= 15 and
                    cov.get("settled_valid_ticker_sides_dec", 0) >= 23000 and
                    cov.get("featured_dates", 0) >= 15)
    by_id = {r["id"]: r for r in all_formal}

    def prob_pass(fold, cell, metric, model="GRAVITY_LOGIT"):
        r = by_id.get(f"{fold}|{cell}|{model}|{metric}")
        if r is None:
            return False
        ci_g = r.get("ci_gid") or [None, None]
        ci_d = r.get("ci_date") or [None, None]
        return bool(r.get("delta") is not None and r["delta"] < 0 and
                    ci_g[1] is not None and ci_g[1] < 0 and
                    ci_d[1] is not None and ci_d[1] < 0 and
                    r.get("q_bh") is not None and r["q_bh"] <= 0.05 and
                    r.get("n", 0) >= MIN_CELL_N)

    def f3_roi_pass(cell_main):
        c = f3_out["cells"].get(cell_main, {})
        if len(c) == 0 or c.get("insufficient"):
            return False
        for tag in ["ROI_ALL", "ROI_EDGE"]:
            r = by_id.get(f"F3|{cell_main}|{tag}|roi")
            if r is None:
                continue
            ci_g = r.get("ci_gid") or [None, None]
            ci_d = r.get("ci_date") or [None, None]
            if (r.get("n_dates", 0) >= 15 and r.get("n", 0) >= MIN_ROI_N and
                    r.get("delta") is not None and r["delta"] > 0 and
                    ci_g[0] is not None and ci_g[0] > 0 and
                    ci_d[0] is not None and ci_d[0] > 0 and
                    r.get("q_bh") is not None and r["q_bh"] <= 0.05):
                return True
        return False

    pairs = [(c, c) for c in HIST_CELLS]
    deploy_cells, edge_cells, cell_detail = [], [], {}
    for hcell, fcell in pairs:
        ok_f1_b = prob_pass("F1", hcell, "d_brier")
        ok_f1_l = prob_pass("F1", hcell, "d_ll")
        ok_f2_b = prob_pass("F2", hcell, "d_brier")
        ok_f2_l = prob_pass("F2", hcell, "d_ll")
        ok_prob = ok_f1_b and ok_f1_l and ok_f2_b and ok_f2_l
        ok_f3 = f3_roi_pass(fcell) if cov_gate else False
        if ok_prob:
            deploy_cells.append(hcell)
        if ok_prob and ok_f3:
            edge_cells.append(hcell)
        cell_detail[hcell] = {"F1_d_brier": ok_f1_b, "F1_d_ll": ok_f1_l,
                              "F2_d_brier": ok_f2_b, "F2_d_ll": ok_f2_l,
                              "prob_pass": ok_prob, "F3_roi_pass": ok_f3, "f3_cell": fcell}
    EDGE = bool(len(edge_cells) > 0 and cov_gate)
    maker_reduction_cells = []
    for k, c in (shadow.get("cells") or {}).items():
        if not isinstance(c, dict) or c.get("insufficient"):
            continue
        for tag in ["bid", "bid1c"]:
            cc = c.get(tag) or {}
            pt = cc.get("point") or {}
            if pt.get("n_dates", 0) >= 15 and pt.get("adverse_vs_all") is not None:
                pass
    deployable_fix = bool(len(deploy_cells) > 0 or len(maker_reduction_cells) > 0)
    t2735_rank = []
    for cand in CREATIVE_CANDIDATES:
        ok = True
        ds = []
        for fold in ["F1", "F2"]:
            for metric in ["d_brier", "d_ll"]:
                r = by_id.get(f"T2735U|{fold}|{cand}|{metric}")
                if r is None:
                    ok = False
                    continue
                ci_g = r.get("ci_gid") or [None, None]
                ci_d = r.get("ci_date") or [None, None]
                if not (r.get("delta") is not None and r["delta"] < 0 and
                        ci_g[1] is not None and ci_g[1] < 0 and
                        ci_d[1] is not None and ci_d[1] < 0 and
                        r.get("q_bh") is not None and r["q_bh"] <= 0.05):
                    ok = False
                if metric == "d_brier" and r.get("delta") is not None:
                    ds.append(r["delta"])
        t2735_rank.append({"candidate": cand, "pass_both_folds_all_metrics": bool(ok),
                           "mean_d_brier": float(np.mean(ds)) if ds else None})
    t2735_rank.sort(key=lambda x: (x["mean_d_brier"] if x["mean_d_brier"] is not None else 9e9))
    as_cells = []
    for k, c in (shadow.get("cells") or {}).items():
        if not isinstance(c, dict) or c.get("insufficient"):
            continue
        for tag in ["bid", "bid1c"]:
            pt = (c.get(tag) or {}).get("point") or {}
            if pt.get("adverse_vs_all") is not None and pt.get("n_fill", 0) >= MIN_ROI_N:
                as_cells.append({"cell": k, "tag": tag, "n_fill": pt.get("n_fill"),
                                 "adverse_vs_all": pt.get("adverse_vs_all"),
                                 "roi_fill_ceil": pt.get("roi_fill_ceil")})
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if deployable_fix else "NO EDGE")
    return {
        "coverage_gate": cov_gate, "EDGE": EDGE, "DEPLOYABLE_FIX": deployable_fix,
        "verdict": verdict, "deploy_cells": deploy_cells, "edge_cells": edge_cells,
        "cell_detail": cell_detail, "t2735_rank": t2735_rank,
        "maker_reduction_cells": maker_reduction_cells,
        "maker_as_cells_note": as_cells,
        "n_formal_tests": int(len(all_formal)),
        "bh_le_005": int(sum(1 for r in all_formal if (r.get("q_bh") or 1) <= 0.05)),
        "holm_le_005": int(sum(1 for r in all_formal if (r.get("q_holm") or 1) <= 0.05)),
    }


def run_frozen_eval(primary_rows):
    fsum = {"preds_rows": 0, "variant": None}
    blind_summary = None
    try:
        if primary_rows is None or len(primary_rows) < 50:
            return fsum, blind_summary
        z = primary_rows.copy()
        pdf = pd.DataFrame({
            "outcome": pd.to_numeric(z["y"], errors="coerce").astype(int).to_numpy(),
            "p_market": pd.to_numeric(z["p_B1"], errors="coerce").to_numpy(float),
            "p_model": pd.to_numeric(z["p_GRAVITY_LOGIT"], errors="coerce").clip(1e-6, 1 - 1e-6).to_numpy(float),
            "date": z["date"].astype(str).to_numpy(),
            "gid": z["gid"].astype(str).to_numpy(),
            "split": "F3_WF_OOS",
        })
        fsum["preds_rows"] = int(len(pdf))
        pdf.to_csv(TMP_PREDS, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(TMP_PREDS),
               "--study-id", STUDY, "--variant-id", VARIANT, "--family", FAMILY,
               "--status", "discard", "--liquidity", "taker", "--fee-series", "standard",
               "--stake", "contract", "--no-log", "--out", str(TMP_EVAL)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if os.path.exists(TMP_EVAL):
            raw = json.load(open(TMP_EVAL))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "hit_rate", "brier", "log_loss", "brier_model", "brier_market",
                    "brier_skill_vs_market"]
            fsum["variant"] = VARIANT
            fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: fsum["metrics"].get(k) for k in ["n", "hit_rate", "brier_model",
                                                           "brier_market", "log_loss"]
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


# ------------------------------------------------------------------ reports
def write_report(results, verdict):
    cov = results["coverage"]
    ha = results["historical_audit"]
    thr = results["thresholds"]
    L = []
    A = L.append
    A("# FBQ-550: NBA Corner-3PT vs Above-the-Break Geometry: Opponent Corner-3 Allowed x Star Drive-and-Kick Gravity -> Role-Player 3PM YES (35-70c)")
    A(f"Generated: {results['generated_at']} | Seed: {results['seed']} | B={results['bootstrap_B']} | Verdict: **{verdict}**")
    A("")
    A("## Objective & Hypothesis")
    A("- Role-player 3PM ceilings depend on whether the opponent packs the paint (conceding weakside corner 3s) vs switching perimeter screens; engineer causal pre-tip opponent corner-3 allowed and star drive-and-kick gravity proxies from prior box/PBP games and test role-player 3PM YES 35-70c strictly over logit(B1_market_close) / real Kalshi ask.")
    A("- Counter-hypothesis: corner-3 conceding and star gravity are already priced in the real-vig close/Kalshi ask and do not survive clustered uncertainty, exact ceil fees, and multiplicity control; NO EDGE.")
    A("")
    A("## Data & Fixed Split")
    A(f"- Historical F1/F2 real-vig `consensus_main` ONLY: total legs={ha['total_rows']:,}; banned translated_main_fair rows={ha['nba_translated_main_fair_banned']:,}; consensus_main rows={ha['nba_consensus_main_rows']:,}; fair==ask rate={fmt(ha['fair_eq_ask_rate'],6)}; featured legs={ha['featured_rows']:,}; by_season={ha['featured_by_season']}; YES 35-70 rows={ha['yes_35_70_rows']:,}; role YES 35-70 rows={ha['role_yes_35_70_rows']:,}; base join match={fmt(ha['base_join_match_rate'],4)}, line match={fmt(ha['line_match_rate'],4)}.")
    A(f"- F3 Dec-2026 real Kalshi (`quote_time_log` + `results.jsonl`, KXNBA3PT only): quote files={cov['quote_files']}, quote rows={cov['quote_total_rows']:,}; Dec ET settled dates={cov['settled_et_dates_dec']}, valid settled ticker-sides={cov['settled_valid_ticker_sides_dec']:,}; NBA 3PT tickers={cov['nba_3pt_tickers_dec']:,} across {cov['nba_3pt_dates_dec']} ET dates; entry sides={cov['entry_ticker_sides']:,}; main-line YES 35-70 sides={cov['yes_35_70_main']:,}; all-line YES 35-70 sides={cov['yes_35_70_all_lines']:,}; matched box={cov['matched_box_raw']:,}; DNP excluded={cov['dnp_excluded']}; unmatched={cov['unmatched_box']}; featured OOS rows={cov['featured_rows']:,} over {cov['featured_dates']} ET dates and {cov['featured_games']} games.")
    A(f"- Forward-leg coverage audit: Dec-2026 all-sport legs={cov['forward_dec_all_legs']:,} over {cov['forward_dec_all_dates']} ET dates; NBA legs={cov['forward_dec_nba_legs']:,} over {cov['forward_dec_nba_dates']} ET dates; multi-date gate (15+ dates, 23k+ valid sides)={results['gates']['coverage_gate']}.")
    A("- Fixed walk-forward split: F1 2023-24 -> 2024-25; F2 2023-24..2024-25 -> 2025-26; F3 Dec-2026 (16 ET dates) zero-refit models trained on 2023-24..2025-26 real-vig consensus_main. Zero gid overlap; strict chronology; Nov 28-29 excluded; ET slate_date joins everywhere (UTC->America/New_York).")
    A(f"- Pre-registered F1-train thresholds (q={thr['quantile']}, n={thr['f1_train_n']:,}): opp_pack_paint_index>={fmt(thr['pack_paint'],4)}; star_drive_kick_gravity>={fmt(thr['star_gravity'],4)}; weakside_gravity>={fmt(thr['weakside_gravity'],4)}; corner_gravity_index>={fmt(thr['corner_gravity'],4)}.")
    A("")
    A("## Feature Engineering (Strictly Prior-Causal)")
    A("- Player role 3PM profile (prior 10 games): tpm/tpa/min/usg share/ast share/3P% shrunk/3PA & 3PM per 36; role-player = prior min>=12, prior usg share<0.13, prior 3PA>=1.5/g.")
    A("- Opponent corner-3 / paint-pack proxy: opponent prior-10 3PA allowed share/rate, 2PA allowed share, 3PM allowed rate, 3P% allowed, FTA allowed, AST/FGM, block rate, TOV forced; opp_pack_paint_index = 3PA_share_allowed - 2PA_share_allowed.")
    A("- Own star drive-and-kick gravity: prior-10 rotation top-usage star's AST/36, usage, AST share, FTA/36 x team prior 3PA share and team prior 3PM rate; weakside_gravity = opp concede-3 share x star drive-kick gravity; corner_gravity_index = weakside_gravity x player 3PA rate.")
    A("- Creative t2735u candidates (14) tested univariate walk-forward vs B1 on ROLE_YES_35_70: " + ", ".join(CREATIVE_CANDIDATES) + ".")
    pbp = results.get("pbp") or {}
    emp = pbp.get("empirical") or {}
    if emp:
        A(f"- PBP-derived exact corner-3 (distance <=23 ft) allowed & star-assisted 3PM (2025-26 summary_slim + 2026-27 raw summaries): team-games parsed={emp.get('pbp_team_games',0):,}, 3PA={emp.get('pbp_3pa',0):,}, corner-3 PA={emp.get('pbp_c3pa',0):,}; box opp_def_3pa_share10 vs PBP opp corner-3 share allowed corr={fmt(emp.get('corr_box_vs_pbp_opp_c3_share'),3)}; box star_drive_kick_gravity vs PBP star-assisted 3PM rate corr={fmt(emp.get('corr_box_vs_pbp_star_ast3pm'),3)}.")
        hd = emp.get("role_hit_high_vs_low_pbp_opp_c3") or {}
        if hd:
            A(f"- 2025-26 ROLE YES 35-70 hit rate by median true PBP opponent corner-3 allowed share: high={fmt(hd.get('mean_high'),3)} (n={hd.get('n_high')}) vs low={fmt(hd.get('mean_low'),3)} (n={hd.get('n_low')}); delta={fmt(hd.get('delta'),4)} CI_gid={fmt_ci(hd.get('ci_gid'),4)} CI_date={fmt_ci(hd.get('ci_date'),4)}.")
    A("")
    A("## F1/F2 OOS Probability Results vs B1_market_close (real-vig consensus_main; conservative p=max gid/date; primary GRAVITY_LOGIT)")
    A("| Fold | Cell | n | B1 Brier | Model Brier | dBrier | CI_gid dBrier | CI_date dBrier | dLL | CI_gid dLL | q_BH | q_Holm |")
    A("|---|---|---:|---:|---:|---:|---|---|---:|---|---:|---:|")
    byid = {r["id"]: r for r in results["formal_tests"]}
    for fold in ["F1", "F2"]:
        fo = results["historical_folds"][fold]
        for cell in HIST_CELLS:
            c = fo["cells"].get(cell, {})
            if not c or c.get("insufficient"):
                continue
            st = c.get("GRAVITY_LOGIT") or {}
            if not st:
                continue
            r_b = byid.get(f"{fold}|{cell}|GRAVITY_LOGIT|d_brier", {})
            A(f"| {fold} | {cell} | {st['n']} | {fmt(st['brier_market'])} | {fmt(st['brier_model'])} | {fmt(st['d_brier'])} | {fmt_ci(st['ci_gid']['d_brier'])} | {fmt_ci(st['ci_date']['d_brier'])} | {fmt(st['d_ll'])} | {fmt_ci(st['ci_gid']['d_ll'])} | {fmt(r_b.get('q_bh'),4)} | {fmt(r_b.get('q_holm'),4)} |")
    A("")
    A("## t2735u Creative Candidate Walk-Forward Tests (univariate offset logit on ROLE_YES_35_70; ranked by mean dBrier)")
    for t in results["gates"]["t2735_rank"][:8]:
        A(f"- {t['candidate']}: mean_dBrier={fmt(t['mean_d_brier'],5)}, pass_both_folds_all_metrics={t['pass_both_folds_all_metrics']}")
    if pbp.get("hist_split"):
        hs = pbp["hist_split"]
        A("")
        A(f"## Supplementary PBP Arm (within-2025-26 chronological split; cut={hs.get('cut_date')}, train n={hs.get('train_n')}, test n={hs.get('test_n')})")
        for cell, st in (hs.get("cells") or {}).items():
            if not st or "d_brier" not in st:
                continue
            A(f"- {cell}: n={st['n']}, dBrier={fmt(st['d_brier'])}, CI_gid={fmt_ci(st['ci_gid_brier'])}, CI_date={fmt_ci(st['ci_date_brier'])}, dLL={fmt(st['d_ll'])}, CI_gid={fmt_ci(st['ci_gid_ll'])}")
    A("")
    A("## F3 Dec-2026 Real Kalshi Results (real asks, exact ceil taker fees, DNP excluded, B=2000 gid/ET-date clustered)")
    A("| Cell | n | dates | hit | mean ask | Brier mid | Brier Model | dBrier | ROI all | CI_gid | CI_date | q_BH | Edge n | Edge ROI | Edge CI_gid |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---|")
    for cell in F3_CELLS:
        c = results["f3"]["cells"].get(cell, {})
        if not c or c.get("insufficient"):
            continue
        diag = (c.get("diag_GRAVITY_LOGIT") or {})
        ra = c.get("ROI_ALL") or {}
        re = c.get("ROI_EDGE") or {}
        rb = byid.get(f"F3|{cell}|ROI_ALL|roi", {})
        A(f"| {cell} | {c.get('n',0)} | {c.get('n_dates',0)} | {fmt(c.get('hit_rate'),3)} | {fmt(c.get('mean_ask'),3)} | {fmt(diag.get('brier_market_mid'))} | {fmt(diag.get('brier_model'))} | {fmt((diag.get('brier_model',0)-diag.get('brier_market_mid',0)) if diag else None)} | {pct(ra.get('roi'))} | {pct_ci(ra.get('ci_gid'))} | {pct_ci(ra.get('ci_date'))} | {fmt(rb.get('q_bh'),4)} | {re.get('n',0)} | {pct(re.get('roi'))} | {pct_ci(re.get('ci_gid'))} |")
    if pbp.get("arm_f3"):
        af = pbp["arm_f3"]
        A("")
        A(f"## Supplementary PBP Arm F3 (train 2025-26 n={af.get('n_train_rows')}, F3 PBP rows={af.get('n_f3_pbp_rows')})")
        for cell, c in (af.get("cells") or {}).items():
            if not c or c.get("n", 0) == 0:
                continue
            ra = c.get("ROI_ALL") or {}
            re = c.get("ROI_EDGE") or {}
            A(f"- {cell}: n={c.get('n',0)}, dates={c.get('n_dates',0)}, hit={fmt(c.get('hit_rate'),3)}, mean ask={fmt(c.get('mean_ask'),3)}, ROI_all={pct(ra.get('roi'))} CI_gid={pct_ci(ra.get('ci_gid'))} CI_date={pct_ci(ra.get('ci_date'))}, ROI_edge n={re.get('n',0)} roi={pct(re.get('roi'))}")
    A("")
    A("## Maker Fill-Conditional Simulation (CoS-064 Guardrail 3: shadow_sim.parquet; strict min ask <= L at bid and bid+1c)")
    sh = results["shadow_maker"]
    A(f"- shadow cache rows={sh.get('shadow_cache_rows',0):,}; NBA KXNBA3PT matched rows={sh.get('shadow_nba_rows',0):,}; dates={len(sh.get('shadow_dates',[]))} (diagnostic <15 dates; not gate-qualifying).")
    for k, c in (sh.get("cells") or {}).items():
        if not isinstance(c, dict) or c.get("insufficient"):
            continue
        for tag in ["bid", "bid1c"]:
            cc = c.get(tag) or {}
            pt = cc.get("point") or {}
            if not pt:
                continue
            A(f"- {k} | {tag}: n={pt.get('n',0)}, fills={pt.get('n_fill',0)}, fill_rate={fmt(pt.get('fill_rate'),3)}, y_fill={fmt(pt.get('y_fill'),3)}, y_all={fmt(pt.get('y_all'),3)}, AS={fmt(pt.get('adverse_vs_all'),4)} CI_gid={fmt_ci((cc.get('ci_gid') or {}).get('adverse_vs_all'),4)}, ROI_fill={pct(pt.get('roi_fill_ceil'))} CI_gid={pct_ci((cc.get('ci_gid') or {}).get('roi_fill_ceil'))}")
    A("")
    A("## Gates & Ruling")
    g = results["gates"]
    A(f"- Coverage gate (15+ ET dates, 23k+ valid sides, 15+ featured dates)={g['coverage_gate']}; formal tests={g['n_formal_tests']}; BH<=0.05={g['bh_le_005']}; Holm<=0.05={g['holm_le_005']}; EDGE={g['EDGE']}; DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; deck cells={g['deploy_cells']}; edge cells={g['edge_cells']}.")
    A(f"- Verdict: **{verdict}**.")
    fe = results.get("frozen_evaluator") or {}
    bl = results.get("blind_recompute") or {}
    A("")
    A("## Frozen Evaluator & Blind Recompute")
    A(f"- Frozen evaluator preds rows={fe.get('preds_rows',0)}, variant={fe.get('variant')}, metrics={json.dumps(fe.get('metrics', {}))}; blind recompute result={bl.get('result')}, n_recomputed={bl.get('n_recomputed')}.")
    A("")
    A("## Limitations")
    A("- PBP corner-3 geometry (distance <=23 ft) exists only for 2025-26 and 2026-27; F1/F2 primary folds rely on box-score proxies validated against PBP in 2025-26.")
    A("- F3 KXNBA3PT main-line YES 35-70c sample is thin (~172 sides over 16 ET dates), so clustered CIs are wide and small cells are descriptive only.")
    A("- Shadow maker cache covers 9 ET dates (<15), so maker results are diagnostic and cannot qualify the EDGE gate.")
    A("")
    A("## Artifacts")
    A(f"- Script `{STEM}.py`; metrics `{STEM}.json`; report `{STEM}.md`; 5-line verified summary appended to `MASTER_FINDINGS.md`.")
    return "\n".join(L) + "\n"


def append_master(results, verdict):
    marker = "## FBQ-550 verified summary"
    g = results["gates"]
    cov = results["coverage"]
    ha = results["historical_audit"]
    f1c = results["historical_folds"]["F1"]["cells"]
    f2c = results["historical_folds"]["F2"]["cells"]
    sh = results["shadow_maker"]
    pbp = results.get("pbp") or {}
    emp = pbp.get("empirical") or {}

    def cell_summary(fc, cell):
        st = (fc.get(cell) or {}).get("GRAVITY_LOGIT") or {}
        if not st:
            return "n=0 dBrier=- dLL=-"
        return f"n={st.get('n',0)} dBrier={fmt(st.get('d_brier'))} dLL={fmt(st.get('d_ll'))}"

    f3_main = results["f3"]["cells"].get("ROLE_YES_35_70", {})
    ra = f3_main.get("ROI_ALL") or {}
    re = f3_main.get("ROI_EDGE") or {}
    s1 = (f"1. **Verdict: {verdict}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); NBA corner-3 allowed x star drive-and-kick gravity -> role-player 3PM YES 35-70c tested strictly over logit(B1_market_close); coverage gate={g['coverage_gate']} (Dec ET settled dates={cov['settled_et_dates_dec']}, valid settled ticker-sides={cov['settled_valid_ticker_sides_dec']:,}, F3 featured rows={cov['featured_rows']:,} over {cov['featured_dates']} ET dates, DNP excluded={cov['dnp_excluded']}); formal tests={g['n_formal_tests']}, BH<=0.05={g['bh_le_005']}, Holm<=0.05={g['holm_le_005']}, B=2000 gid/ET-date clustered.")
    s2 = (f"2. **Empirical/PBP coupling:** box opp_def_3pa_share10 vs PBP true opponent corner-3 share allowed corr={fmt(emp.get('corr_box_vs_pbp_opp_c3_share'),3)}; box star_drive_kick_gravity vs PBP star-assisted 3PM rate corr={fmt(emp.get('corr_box_vs_pbp_star_ast3pm'),3)}; 2025-26 ROLE YES 35-70 hit rate high vs low PBP opp corner-3 allowed delta={fmt((emp.get('role_hit_high_vs_low_pbp_opp_c3') or {}).get('delta'),4)}.")
    s3 = (f"3. **F1/F2 OOS vs B1_market_close (real-vig consensus_main only, translated_main_fair used=0, zero gid overlap):** F1 ROLE_YES_35_70 {cell_summary(f1c,'ROLE_YES_35_70')}; F2 ROLE_YES_35_70 {cell_summary(f2c,'ROLE_YES_35_70')}; F1 ROLE_CORNER_GRAVITY {cell_summary(f1c,'ROLE_CORNER_GRAVITY')}; F2 ROLE_CORNER_GRAVITY {cell_summary(f2c,'ROLE_CORNER_GRAVITY')}; primary model GRAVITY_LOGIT; passing F1+F2 Brier/log-loss gate={g['deploy_cells']}.")
    s4 = (f"4. **F3 Dec-2026 real Kalshi + maker sim:** main-line ROLE YES 35-70 n={f3_main.get('n',0)} over {f3_main.get('n_dates',0)} ET dates, hit={fmt(f3_main.get('hit_rate'),3)}, mean ask={fmt(f3_main.get('mean_ask'),3)}, ROI_all={pct(ra.get('roi'))} CI_gid={pct_ci(ra.get('ci_gid'))} CI_date={pct_ci(ra.get('ci_date'))}, ROI_edge n={re.get('n',0)} roi={pct(re.get('roi'))}; shadow maker rows={sh.get('shadow_cache_rows',0):,} NBA3PT={sh.get('shadow_nba_rows',0):,} dates={len(sh.get('shadow_dates',[]))} (diagnostic <15 dates).")
    s5 = (f"5. **Artifacts/guardrails:** script `{STEM}.py`, JSON `{STEM}.json`, MD `{STEM}.md`, this 5-line append; ET slate_date from UTC->America/New_York everywhere; Nov 28-29 excluded; real-vig consensus_main / real Kalshi asks only (translated_main_fair used=0); shadow_sim fill-conditional maker sim; frozen_evaluator+blind_recompute on F3 primary OOS predictions with temp dumps deleted; no SQLite opened, no live wiring/API/secrets/bets/git commit/push.")
    lines = [s1, s2, s3, s4, s5]
    txt = open(MASTER, encoding="utf-8").read() if os.path.exists(MASTER) else ""
    if marker in txt:
        prefix = txt[: txt.index(marker)].rstrip("\n") + "\n"
    else:
        prefix = txt.rstrip("\n") + "\n" if txt else ""
    block = "\n".join([marker] + lines)
    with open(MASTER, "w", encoding="utf-8") as fh:
        fh.write(prefix + ("\n" if prefix else "") + block + "\n")
    log("appended 5-line verified summary to MASTER_FINDINGS.md")


# ------------------------------------------------------------------ main
def main():
    log(f"start {STUDY}")
    for pth in [OUT_JSON, OUT_MD]:
        rel = os.path.relpath(pth, ROOT)
        r = subprocess.run(["git", "ls-files", "--error-unmatch", rel], cwd=str(ROOT),
                           capture_output=True, text=True)
        if r.returncode == 0:
            raise SystemExit(f"NO-OVERWRITE GUARD: target is git-tracked: {rel}")
        if pth.exists():
            raise SystemExit(f"NO-OVERWRITE GUARD: target already exists: {rel}")
    res_map, res_counts = load_results_map()
    pg_all, tg_all, pg_raw = load_combined_box()
    feat_df, team_df = build_features(pg_all, tg_all)
    # PBP parse + causal PBP features
    pbp_team, pbp_player, pbp_assign, gteams = parse_pbp_all()
    pbp_tables = build_pbp_features(pbp_team, pbp_player, pbp_assign, gteams, tg_all, team_df)
    if pbp_tables:
        feat_df = feat_df.merge(pbp_tables["own"], on=["gid", "team"], how="left")
        feat_df = feat_df.merge(pbp_tables["def"], on=["gid", "opp"], how="left")
        feat_df = feat_df.merge(pbp_tables["player"], on=["gid", "pid"], how="left")
        log(f"PBP features attached: own={pbp_tables['own']['team_pbp_c3_share10'].notna().sum():,}, "
            f"def={pbp_tables['def']['opp_pbp_def_c3_share10'].notna().sum():,}, "
            f"player={pbp_tables['player']['player_pbp_c3_share_prior10'].notna().sum():,}")
    hist, hist_audit = load_hist_legs(feat_df)
    thr = prereg_thresholds(hist)
    hist_folds, hist_formal = run_hist_folds(hist, thr)
    t2735_out, t2735_formal = run_t2735u_hist(hist, thr)
    f3, cov = load_f3_panel(feat_df, pg_raw, res_map)
    if len(f3) > 0:
        models = train_final_models(hist)
        f3 = predict_panel(f3, models)
        f3_out, f3_formal = eval_f3(f3, thr)
    else:
        models = {}
        f3_out, f3_formal = {"cells": {}, "main_base_n": 0}, []
    shadow = run_shadow_maker(f3, thr) if len(f3) > 0 else {"cells": {}, "formal": []}
    maker_formal = shadow.pop("formal", [])
    # PBP arm + empirical
    pbp_out = run_pbp_arm(hist, f3, thr, models) if len(f3) > 0 else {"formal": []}
    pbp_formal = pbp_out.pop("formal", [])
    # empirical PBP validation (box vs PBP) using team_df & pbp_tables
    emp = {}
    if pbp_tables and len(team_df) > 0:
        tb = team_df.copy()
        tb["gid"] = tb["gid"].astype(str)
        tb["team"] = tb["team"].map(norm_team)
        tb["opp"] = tb["opp"].map(norm_team)
        # box opponent defensive proxy entering game = opp team's own def_3pa_share10
        opp_box = tb[["gid", "team", "def_3pa_share10"]].rename(
            columns={"team": "opp", "def_3pa_share10": "opp_box_def_3pa_share10"})
        v = tb.merge(opp_box, on=["gid", "opp"], how="left")
        # PBP own features keyed (gid,team) and PBP def keyed (gid,opp)
        pown2 = pbp_tables["own"][["gid", "team", "star_pbp_ast3pm_rate10", "team_pbp_c3_share10"]].copy()
        pown2["gid"] = pown2["gid"].astype(str)
        pown2["team"] = pown2["team"].map(norm_team)
        pdef_opp = pbp_tables["def"][["gid", "opp", "opp_pbp_def_c3_share10"]].copy()
        pdef_opp["gid"] = pdef_opp["gid"].astype(str)
        pdef_opp["opp"] = pdef_opp["opp"].map(norm_team)
        v = v.merge(pown2, on=["gid", "team"], how="left")
        v = v.merge(pdef_opp, on=["gid", "opp"], how="left")
        v26 = v[v["season"] == "2025-26"].copy()
        fin1 = v26["opp_box_def_3pa_share10"].notna() & v26["opp_pbp_def_c3_share10"].notna()
        fin2 = v26["star_drive_kick_gravity"].notna() & v26["star_pbp_ast3pm_rate10"].notna()
        c1 = float(np.corrcoef(v26.loc[fin1, "opp_box_def_3pa_share10"],
                               v26.loc[fin1, "opp_pbp_def_c3_share10"])[0, 1]) if fin1.sum() > 30 else None
        c2 = float(np.corrcoef(v26.loc[fin2, "star_drive_kick_gravity"],
                               v26.loc[fin2, "star_pbp_ast3pm_rate10"])[0, 1]) if fin2.sum() > 30 else None
        emp = {
            "pbp_team_games": int(len(pbp_team)),
            "pbp_3pa": int(pbp_team["t3_pa"].sum()) if len(pbp_team) else 0,
            "pbp_c3pa": int(pbp_team["c3_pa"].sum()) if len(pbp_team) else 0,
            "pbp_c3pm": int(pbp_team["c3_pm"].sum()) if len(pbp_team) else 0,
            "corr_box_vs_pbp_opp_c3_share": c1,
            "corr_box_vs_pbp_star_ast3pm": c2,
            "n_games_corr1": int(fin1.sum()), "n_games_corr2": int(fin2.sum()),
        }
        # role-player hit rate 2025-26 high vs low PBP opponent corner3 allowed
        h26 = hist[(hist["season"] == "2025-26") & (hist["side_yes"] == 1) &
                   (hist["ask"].between(0.35, 0.70)) & (hist["role_player"] == 1)].copy()
        if len(h26) > 30:
            ok = pd.to_numeric(h26.get("opp_pbp_def_c3_share10"), errors="coerce").notna() if "opp_pbp_def_c3_share10" in h26.columns else pd.Series(False, index=h26.index)
            if ok.sum() > 30:
                med = float(np.nanmedian(h26.loc[ok, "opp_pbp_def_c3_share10"]))
                flag = (h26.loc[ok, "opp_pbp_def_c3_share10"] >= med).astype(float)
                st = boot_diff_means(h26.loc[ok, "y"], flag,
                                     h26.loc[ok, "gid"].astype(str),
                                     h26.loc[ok, "date"].astype(str),
                                     seed=SEED + 9000, B=B_BOOT)
                st["median_split"] = med
                emp["role_hit_high_vs_low_pbp_opp_c3"] = st
    pbp_out["empirical"] = emp
    all_formal = hist_formal + t2735_formal + f3_formal + maker_formal + pbp_formal
    finalize_formal(all_formal)
    gates = compute_gates(hist_formal, t2735_formal, f3_formal, maker_formal, pbp_formal,
                          cov, f3_out, shadow, thr)
    primary_panel = f3_out.pop("primary_f3_panel", None)
    fe, blind = run_frozen_eval(primary_panel)
    results = {
        "study": STUDY,
        "title": "NBA Corner-3PT vs Above-the-Break Geometry: Opponent Corner-3 Allowed x Star Drive-and-Kick Gravity -> Role-Player 3PM YES (35-70c)",
        "generated_at": datetime.now(ZoneInfo("UTC")).isoformat(),
        "seed": SEED, "bootstrap_B": B_BOOT,
        "verdict": gates["verdict"],
        "coverage": cov, "historical_audit": hist_audit, "thresholds": thr,
        "results_counts": res_counts,
        "historical_folds": hist_folds,
        "t2735u": {"cells": t2735_out},
        "f3": {"cells": f3_out.get("cells", {}), "main_base_n": f3_out.get("main_base_n", 0)},
        "shadow_maker": shadow,
        "pbp": pbp_out,
        "formal_tests": all_formal,
        "gates": gates,
        "frozen_evaluator": fe, "blind_recompute": blind,
        "config": {"min_cell_n": MIN_CELL_N, "min_roi_n": MIN_ROI_N,
                   "min_prior_games": MIN_PRIOR_GAMES, "C_model": C_MODEL,
                   "star_usg": STAR_USG, "role_min": ROLE_MIN, "role_tpa": ROLE_TPA,
                   "spread_max": SPREAD_MAX, "taker_fee": TAKER, "maker_fee": MAKER,
                   "min_sd_tpm": MIN_SD_TPM, "thr_q": THR_Q,
                   "corner3_dist_ft_le": 23},
    }
    safe = sanitize(results)
    txt_json = json.dumps(safe, indent=2, allow_nan=False)
    if re.search(r"(?<![A-Za-z0-9_])(?:nan|NaN|NAN|-?inf|-?Inf|-?INF|Infinity|-Infinity)(?![A-Za-z0-9_])", txt_json):
        raise SystemExit("non-finite token in JSON")
    OUT_JSON.write_text(txt_json + "\n", encoding="utf-8")
    md = write_report(safe, gates["verdict"])
    OUT_MD.write_text(md, encoding="utf-8")
    log(f"wrote {OUT_JSON.name} ({OUT_JSON.stat().st_size} bytes) and {OUT_MD.name} ({OUT_MD.stat().st_size} bytes)")
    v = subprocess.run(["python3", str(VERIFY), str(OUT_JSON), "--min-n", "50", "--json"],
                       capture_output=True, text=True)
    log(f"verify_study_evidence rc={v.returncode}")
    if v.returncode != 0:
        print((v.stdout or v.stderr)[-2000:], flush=True)
    if v.returncode == 0:
        append_master(safe, gates["verdict"])
    else:
        log("MASTER append SKIPPED because verifier failed")
    print(json.dumps({
        "verdict": gates["verdict"], "EDGE": gates["EDGE"],
        "DEPLOYABLE_FIX": gates["DEPLOYABLE_FIX"],
        "coverage_gate": gates["coverage_gate"],
        "formal_tests": gates["n_formal_tests"],
        "bh_le_005": gates["bh_le_005"], "holm_le_005": gates["holm_le_005"],
        "deploy_cells": gates["deploy_cells"], "edge_cells": gates["edge_cells"],
        "hist_rows": hist_audit["featured_rows"], "f3_rows": cov["featured_rows"],
        "f3_dates": cov["featured_dates"],
        "verify_rc": v.returncode,
        "frozen_metrics": fe.get("metrics"), "blind_result": (blind or {}).get("result"),
    }, indent=2), flush=True)


if __name__ == "__main__":
    main()
