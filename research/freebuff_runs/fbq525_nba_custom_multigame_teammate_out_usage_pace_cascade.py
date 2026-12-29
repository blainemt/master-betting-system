#!/usr/bin/env python3
"""FBQ-525: NBA Custom Stat: Multi-Game Confirmed Teammate-OUT (>=2g) Usage,
Touch-Time & On/Off Pace Cascade Index.

Research only. Read-only inputs (derived parquet/pickle + read-only DuckDB scan
of quote_time_log/results.jsonl). No bets, no live APIs, no SQLite writes, no
secrets, no live wiring. Writes only under research/freebuff_runs/.

Design
------
Historical F1/F2 (real-vig consensus_main ONLY; translated_main_fair banned=0):
  F1: train 2023-24 -> test 2024-25
  F2: train 2023-24..2024-25 -> test 2025-26
  Panel: fs_parlay_legs.parquet NBA consensus_main (pts/reb/ast/tpm, YES+NO
  sides), joined to fs_nba_base.parquet for player/team/line/position.
  B1_market_close = real-vig consensus fair (fair < ask everywhere).
  Bands: 35-65c Hidden Lock YES/NO main-line sides (primary); 75-89c main-line
  high side is a historical proxy because real-vig consensus_main has no alt
  lines (alt_dist=0 zero nonzero rows).

Features (strictly pre-tip, prior box games only):
  - Multi-game confirmed teammate OUT regime entering game g: rotation
    teammate absent in >=2 consecutive prior team games (entering absence
    streak >=2); noisy single-game scratch regime: entering streak == 1.
  - Star = rotation med usage share >= 0.13; primary handler = rotation med
    assists >= 3.0 and med assist share >= 0.18.
  - On/off usage-redistribution deltas from focal player's prior 10 team
    games split by whether another star/handler teammate was actually absent
    in a confirmed multi-game regime (absent this prior game and prior game)
    vs single-game scratch (absent this game, played prior game) vs all-in.
  - Assist-share absorption index and team pace-shift index from prior games
    (possessions/pace from box team-games), plus touch-time box proxy
    (fga + 0.44*fta + ast + tov per minute/game).
  - Creative t2735u candidate variables invented and walk-forward tested.

F3 (Dec-2026 real Kalshi asks):
  quote_time_log (all 493 parquet snapshots) + results.jsonl; ET slate_date
  from game_start_utc -> America/New_York; nearest T-60m entry; pregame,
  ask_valid, spread<=0.05, 0<bid<ask<1, 0<minutes_to_tip; zero gid overlap;
  Nov 28-29 excluded; DNP excluded via 2026-27 raw box files. 35-65c Hidden
  Lock YES/NO main-line sides and 75-89c alt-floor YES lines (line < main
  line). Exact ceil taker fees. 15+ ET slate dates coverage gate.

Maker (CoS-064 Guardrail 3):
  maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (strict min ask
  <= L at bid and bid+1c), B=2000 game- and ET-date-clustered bootstrap,
  fill-conditional E[y | ask_crosses_bid_pretip] and adverse selection.

Bootstrap: B=2000 gid- and ET-date-clustered paired delta Brier/log-loss and
ROI CIs; BH and Holm across all formal tests. Frozen evaluator + blind
recompute on primary F3 predictions; temp prediction dumps deleted.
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
STUDY = "FBQ-525"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
STEM = "fbq525_nba_custom_multigame_teammate_out_usage_pace_cascade"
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
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_PATH = ROOT / "research/forward_tracker/results.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"
TMP_PREDS = HERE / "_fbq525_tmp_preds.csv"
TMP_CLAIM = HERE / "_fbq525_tmp_claim.json"
TMP_EVAL = HERE / "_fbq525_tmp_eval.json"

SEED = 5252026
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
PROP_SERIES = ["KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT"]
SERIES_STAT = {"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast",
               "KXNBA3PT": "tpm"}
STATS = ["pts", "reb", "ast", "tpm"]
STAR_USG = 0.13
HANDLER_AST = 3.0
HANDLER_AST_SHARE = 0.18
C_MODEL = 0.05
MIN_SD = {"pts": 1.0, "reb": 1.0, "ast": 0.5, "tpm": 0.5}
DELTA_FIELDS = ["min", "usg_share", "pts_rate", "reb_rate", "ast_rate",
                "tpm_rate", "touch_rate", "ast_share"]
CREATIVE_CANDIDATES = [
    "multi_confirm_sep", "cm_star_x_off_usg", "cm_handler_x_off_ast_share",
    "cm_touch_x_off_touch", "cm_pos_overlap_x_off_usg", "pace_cascade_index",
    "handler_x_prior_ast_share", "cm_star_x_z_side", "cm_off_usg_ratio",
    "vacated_touch_x_prior_usg", "cm_star_min_share", "scratch_noise_penalty",
]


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
    try:
        if isinstance(v, str):
            s = v.strip()
            if s in ("", "--", "-", "None", "null"):
                return default
            return float(s)
        f = float(v)
        return f if math.isfinite(f) else default
    except Exception:
        return default


def parse_espn_stat(v):
    if v is None:
        return 0.0, 0.0
    s = str(v).strip()
    if not s or s in ("--", "-"):
        return 0.0, 0.0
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
    q = np.empty(m)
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
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (int, np.integer)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        if not math.isfinite(v):
            return None
        return round(v, 8) if abs(v) >= 1e-5 else v
    if o is None or isinstance(o, str):
        return o
    if isinstance(o, Path):
        return str(o)
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return str(o)


def fmt(x, nd=4):
    if x is None:
        return "-"
    try:
        v = float(x)
        if not math.isfinite(v):
            return "-"
        return f"{v:.{nd}f}"
    except Exception:
        return str(x)


def pct(x, nd=2):
    if x is None:
        return "-"
    try:
        v = float(x)
        if not math.isfinite(v):
            return "-"
        return f"{100.0 * v:+.{nd}f}%"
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


# ------------------------------------------------------------------ bootstrap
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
    played_sets = {}
    game_dates = {}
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
                    name=name, nn=norm_name(name), posg=pos_group(pos), starter=int(bool(a.get("starter", False))),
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
            played_sets[(date_et, ab)] = set(
                r["pid"] for r in prows if r["gid"] == gid and r["team"] == ab and r["played"] == 1)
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
        if len(ab_list) == 2:
            game_dates[gid] = date_et
    opp_lookup = {(tr["gid"], tr["team"]): tr.get("opp", "") for tr in trows}
    for r in prows:
        r["opp"] = opp_lookup.get((r["gid"], r["team"]), "")
    pg_raw = pd.DataFrame(prows)
    tg_raw = pd.DataFrame(trows)
    log(f"Raw 2026-27 box: files={len(files)}, games={len(seen)}, player_rows={len(pg_raw):,}, "
        f"team_rows={len(tg_raw):,}, dates={pg_raw['date_et'].min() if len(pg_raw) else None}.."
        f"{pg_raw['date_et'].max() if len(pg_raw) else None}")
    return pg_raw, tg_raw, played_sets, game_dates


def load_combined_box():
    pg_raw, tg_raw, _, _ = parse_raw_boxes()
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
    for c in pg_raw.columns:
        if c not in cols:
            pg_raw[c] = np.nan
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
    for c in ["pace", "poss", "tmin"]:
        tg[c] = pd.to_numeric(tg.get(c), errors="coerce")
    tg["pace_est"] = tg["pace"]
    tg_hist = tg[["gid", "date_et", "season", "team", "opp", "pace_est", "poss", "tmin"]].copy()
    for c in ["fga", "fgm", "tpa", "tpm", "fta", "ftm", "oreb", "dreb", "reb",
              "tov", "ast", "stl", "blk", "pf", "pts"]:
        if c not in tg_raw.columns:
            tg_raw[c] = 0.0
    tg_raw2 = tg_raw[["gid", "date_et", "season", "team", "opp", "pace_est", "poss", "tmin"]].copy()
    tg_all = pd.concat([tg_hist, tg_raw2], ignore_index=True)
    tg_all["date_et"] = tg_all["date_et"].astype(str).str[:10]
    tg_all["date_ord"] = pd.to_datetime(tg_all["date_et"], errors="coerce").map(
        lambda d: d.toordinal() if pd.notna(d) else np.nan)
    tg_all = tg_all[tg_all["date_ord"].notna()].copy()
    tg_all["date_ord"] = tg_all["date_ord"].astype(int)
    tg_all["pace_est"] = pd.to_numeric(tg_all["pace_est"], errors="coerce")
    log(f"Combined box: player_rows={len(pg_all):,} (played={int(pg_all['played'].sum()):,}), "
        f"team_rows={len(tg_all):,}, games={tg_all['gid'].nunique():,}, "
        f"dates={tg_all['date_et'].min()}..{tg_all['date_et'].max()}")
    return pg_all, tg_all, pg_raw


# ------------------------------------------------------------------ box features
def _med(vals, key):
    if not vals:
        return 0.0
    return float(np.median([v[key] for v in vals]))


def _delta_mean(grp_vals, base_vals, key):
    if not grp_vals or not base_vals:
        return 0.0
    m1 = float(np.mean([v[key] for v in grp_vals]))
    m0 = float(np.mean([v[key] for v in base_vals]))
    n1 = len(grp_vals)
    return float((m1 - m0) * n1 / (n1 + 5.0))


def build_box_features(pg_all, tg_all):
    pg = pg_all[pg_all["played"] == 1].copy()
    for c in ["min", "pts", "reb", "ast", "tpm", "fga", "fta", "fgm", "ftm",
              "tpa", "tov", "stl", "blk", "oreb", "dreb", "reb", "pf", "starter"]:
        pg[c] = pd.to_numeric(pg[c], errors="coerce").fillna(0.0)
    pg["usg_raw"] = (pg["fga"] + 0.44 * pg["fta"] + pg["tov"]) / (pg["min"] + 1.0)
    tot = pg.groupby(["gid", "team"])["usg_raw"].transform("sum")
    pg["usg_share"] = np.where(tot > 0, pg["usg_raw"] / tot, 0.0)
    tot_a = pg.groupby(["gid", "team"])["ast"].transform("sum")
    pg["ast_share"] = np.where(tot_a > 0, pg["ast"] / tot_a, 0.0)
    den = pg["min"] + 1.0
    for c in ["pts", "reb", "ast", "tpm"]:
        pg[f"{c}_rate"] = pg[c] / den
    pg["touch_game"] = pg["fga"] + 0.44 * pg["fta"] + pg["ast"] + pg["tov"]
    pg["touch_rate"] = pg["touch_game"] / den
    rec_cols = ["min", "pts", "reb", "ast", "tpm", "fga", "fta", "fgm", "ftm",
                "tpa", "tov", "stl", "blk", "oreb", "dreb", "reb", "pf", "starter",
                "usg_share", "ast_share", "pts_rate", "reb_rate", "ast_rate",
                "tpm_rate", "touch_game", "touch_rate", "posg"]
    box = {}
    for (gid, team), grp in pg.groupby(["gid", "team"], sort=False):
        d = {}
        pids = grp["pid"].astype(str).tolist()
        arr = grp[rec_cols].to_numpy()
        for pid, vals in zip(pids, arr):
            d[pid] = dict(zip(rec_cols, vals))
        box[(str(gid), str(team))] = d

    tg = tg_all.sort_values(["team", "date_ord", "gid"]).reset_index(drop=True)
    seq = {}
    for team, grp in tg.groupby("team", sort=False):
        gl = [dict(date_et=str(r.date_et), date_ord=int(r.date_ord), gid=str(r.gid),
                   opp=str(r.opp), season=str(r.season),
                   pace_est=safe_float(r.pace_est, np.nan))
              for r in grp.itertuples(index=False)]
        for i, gg in enumerate(gl):
            if i > 0:
                rd = float(gg["date_ord"] - gl[i - 1]["date_ord"])
                gg["rest_days"] = rd
                gg["b2b"] = float(rd <= 1)
            else:
                gg["rest_days"] = 7.0
                gg["b2b"] = 0.0
        seq[team] = gl
    pace10 = {}
    for team, gl in seq.items():
        for i, g in enumerate(gl):
            pr = gl[max(0, i - 10):i]
            pv = [x["pace_est"] for x in pr if np.isfinite(x["pace_est"])]
            pace10[(g["gid"], team)] = float(np.mean(pv)) if pv else np.nan

    team_rows = []
    feat_rows = []
    pers = {"cm_streak_total": 0, "cm_streak_absent": 0,
            "scratch_streak_total": 0, "scratch_streak_absent": 0,
            "star_cm_total": 0, "star_cm_absent": 0,
            "handler_cm_total": 0, "handler_cm_absent": 0}
    pos_w = {"G": {"G": 1.0, "F": 0.5, "C": 0.0},
             "F": {"G": 0.5, "F": 1.0, "C": 0.5},
             "C": {"G": 0.0, "F": 0.5, "C": 1.0}}
    n_team_games = sum(len(v) for v in seq.values())
    log(f"Box feature pass: team_games={n_team_games:,}, box_team_games={len(box):,}")
    cnt = 0
    for team, gl in seq.items():
        for i, g in enumerate(gl):
            if i < 5:
                continue
            cnt += 1
            if cnt % 1500 == 0:
                log(f"  features {cnt}/{n_team_games} rows={len(feat_rows):,}")
            gid = g["gid"]
            date_et = g["date_et"]
            opp = g["opp"]
            prior = gl[:i]
            last10 = prior[-10:]
            hist = {}
            for gj in last10:
                b = box.get((gj["gid"], team), {})
                for pid, rec in b.items():
                    hist.setdefault(pid, []).append(rec)
            rotation = {}
            for pid, vals in hist.items():
                if len(vals) < 5:
                    continue
                mm = _med(vals, "min")
                if mm < 12.0:
                    continue
                mu = _med(vals, "usg_share")
                ma = _med(vals, "ast")
                mas = _med(vals, "ast_share")
                pos = str(vals[-1].get("posg", "?"))
                if pos not in ("G", "F", "C"):
                    pos = "F"
                star = int(mu >= STAR_USG)
                handler = int((ma >= HANDLER_AST) and (mas >= HANDLER_AST_SHARE))
                rotation[pid] = {
                    "min": mm, "usg": mu, "ast": ma, "ast_share": mas,
                    "pos": pos, "star": star, "handler": handler,
                    "pts_rate": _med(vals, "pts_rate"),
                    "reb_rate": _med(vals, "reb_rate"),
                    "ast_rate": _med(vals, "ast_rate"),
                    "tpm_rate": _med(vals, "tpm_rate"),
                    "touch_game": _med(vals, "touch_game"),
                    "touch_rate": _med(vals, "touch_rate"),
                    "starter_rate": float(np.mean([v["starter"] for v in vals])),
                }
            if not rotation:
                continue
            # entering absence streak for each rotation player
            streak = {}
            for pid in rotation:
                s = 0
                for gj in reversed(prior):
                    if pid in box.get((gj["gid"], team), {}):
                        break
                    s += 1
                streak[pid] = s
            cm_list = [pid for pid in rotation if streak[pid] >= 2]
            scratch_list = [pid for pid in rotation if streak[pid] == 1]
            cm_star = [p for p in cm_list if rotation[p]["star"]]
            cm_handler = [p for p in cm_list if rotation[p]["handler"]]
            sc_star = [p for p in scratch_list if rotation[p]["star"]]
            sc_handler = [p for p in scratch_list if rotation[p]["handler"]]
            cur_box = box.get((gid, team), {})
            for pid in cm_star:
                pers["star_cm_total"] += 1
                pers["star_cm_absent"] += int(pid not in cur_box)
            for pid in cm_handler:
                pers["handler_cm_total"] += 1
                pers["handler_cm_absent"] += int(pid not in cur_box)
            for pid in cm_list:
                pers["cm_streak_total"] += 1
                pers["cm_streak_absent"] += int(pid not in cur_box)
            for pid in scratch_list:
                pers["scratch_streak_total"] += 1
                pers["scratch_streak_absent"] += int(pid not in cur_box)

            tf = {}
            tf["cm_n"] = float(len(cm_list))
            tf["cm_usg"] = float(sum(rotation[p]["usg"] for p in cm_list))
            tf["cm_min"] = float(sum(rotation[p]["min"] for p in cm_list))
            tf["cm_ast_share"] = float(sum(rotation[p]["ast_share"] for p in cm_list))
            tf["cm_touch_game"] = float(sum(rotation[p]["touch_game"] for p in cm_list))
            tf["cm_star_n"] = float(len(cm_star))
            tf["cm_star_usg"] = float(sum(rotation[p]["usg"] for p in cm_star))
            tf["cm_star_min"] = float(sum(rotation[p]["min"] for p in cm_star))
            tf["cm_star_touch"] = float(sum(rotation[p]["touch_game"] for p in cm_star))
            tf["cm_handler_n"] = float(len(cm_handler))
            tf["cm_handler_ast_share"] = float(sum(rotation[p]["ast_share"] for p in cm_handler))
            tf["cm_handler_usg"] = float(sum(rotation[p]["usg"] for p in cm_handler))
            tf["cm_handler_min"] = float(sum(rotation[p]["min"] for p in cm_handler))
            tf["scratch_n"] = float(len(scratch_list))
            tf["scratch_usg"] = float(sum(rotation[p]["usg"] for p in scratch_list))
            tf["scratch_min"] = float(sum(rotation[p]["min"] for p in scratch_list))
            tf["scratch_ast_share"] = float(sum(rotation[p]["ast_share"] for p in scratch_list))
            tf["scratch_star_n"] = float(len(sc_star))
            tf["scratch_star_usg"] = float(sum(rotation[p]["usg"] for p in sc_star))
            tf["scratch_star_min"] = float(sum(rotation[p]["min"] for p in sc_star))
            tf["scratch_handler_n"] = float(len(sc_handler))
            tf["scratch_handler_ast_share"] = float(sum(rotation[p]["ast_share"] for p in sc_handler))
            tf["scratch_handler_usg"] = float(sum(rotation[p]["usg"] for p in sc_handler))
            tf["cm_minus_scratch_usg"] = tf["cm_star_usg"] - tf["scratch_star_usg"]
            tf["cm_handler_minus_scratch_ast"] = tf["cm_handler_ast_share"] - tf["scratch_handler_ast_share"]
            for pos in ["G", "F", "C"]:
                tf[f"cm_pos_usg_{pos}"] = float(sum(pos_w[pos][rotation[p]["pos"]] * rotation[p]["usg"] for p in cm_list))
                tf[f"cm_pos_min_{pos}"] = float(sum(pos_w[pos][rotation[p]["pos"]] * rotation[p]["min"] for p in cm_list))
                tf[f"scratch_pos_usg_{pos}"] = float(sum(pos_w[pos][rotation[p]["pos"]] * rotation[p]["usg"] for p in scratch_list))
            tf["team_pace10"] = pace10.get((gid, team), np.nan)
            tf["opp_pace10"] = pace10.get((gid, opp), np.nan)
            tf["game_pace"] = float(np.nanmean([tf["team_pace10"], tf["opp_pace10"]]))
            # prior-game absence regime sets for on/off deltas (actual missing in prior games)
            rot_sh = [p for p in rotation if rotation[p]["star"] or rotation[p]["handler"]]
            rot_handler = [p for p in rotation if rotation[p]["handler"]]
            sh_cm, sh_scr, sh_any = [], [], []
            hd_cm, hd_scr, hd_any = [], [], []
            for j, gj in enumerate(last10):
                prev_gid = last10[j - 1]["gid"] if j > 0 else None
                cur_present = set(box.get((gj["gid"], team), {}).keys())
                prev_present = set(box.get((prev_gid, team), {}).keys()) if prev_gid else None
                a_sh = [p for p in rot_sh if p not in cur_present]
                a_hd = [p for p in rot_handler if p not in cur_present]
                sh_cm_j = {p for p in a_sh if (prev_present is not None and p not in prev_present)}
                sh_scr_j = {p for p in a_sh if p not in sh_cm_j}
                hd_cm_j = {p for p in a_hd if (prev_present is not None and p not in prev_present)}
                hd_scr_j = {p for p in a_hd if p not in hd_cm_j}
                sh_cm.append(sh_cm_j)
                sh_scr.append(sh_scr_j)
                sh_any.append(set(a_sh))
                hd_cm.append(hd_cm_j)
                hd_scr.append(hd_scr_j)
                hd_any.append(set(a_hd))
            # team pace shift from prior games
            paces = [gj["pace_est"] for gj in last10]
            base_idx = [j for j in range(len(last10)) if not sh_any[j]]
            cm_idx = [j for j in range(len(last10)) if sh_cm[j]]
            scr_idx = [j for j in range(len(last10)) if (not sh_cm[j]) and sh_scr[j]]

            def _pace_delta(idxs, base):
                if not idxs or not base:
                    return 0.0
                a = [paces[j] for j in idxs if np.isfinite(paces[j])]
                b = [paces[j] for j in base if np.isfinite(paces[j])]
                if not a or not b:
                    return 0.0
                return float((np.mean(a) - np.mean(b)) * len(a) / (len(a) + 5.0))

            tf["team_pace_delta_cm"] = _pace_delta(cm_idx, base_idx)
            tf["team_pace_delta_scratch"] = _pace_delta(scr_idx, base_idx)
            team_rows.append(dict(gid=gid, team=team, date_et=date_et, season=g.get("season", ""), **tf))

            focal_pids = list(cur_box.keys())
            for pid in focal_pids:
                vals_p = [box[(gj["gid"], team)][pid] for gj in last10 if pid in box.get((gj["gid"], team), {})]
                n_prior = len(vals_p)
                if n_prior < MIN_PRIOR_GAMES:
                    continue
                pos_arr = [v.get("posg", "?") for v in vals_p]
                posg = pos_arr[-1] if pos_arr and pos_arr[-1] in ("G", "F", "C") else (
                    str(cur_box[pid].get("posg", "?")) if str(cur_box[pid].get("posg", "?")) in ("G", "F", "C") else "F")
                mins = np.array([v["min"] for v in vals_p], float)
                rec = dict(gid=gid, pid=pid, team=team, opp=opp, date_et=date_et, posg=posg,
                           season=g.get("season", ""), prior_n=float(n_prior))
                rec.update(tf)
                rec["cm_pos_overlap_usg"] = tf[f"cm_pos_usg_{posg}"]
                rec["cm_pos_overlap_min"] = tf[f"cm_pos_min_{posg}"]
                rec["scratch_pos_overlap_usg"] = tf[f"scratch_pos_usg_{posg}"]
                rec["prior_min"] = float(np.mean(mins))
                rec["prior_min_sd"] = float(np.std(mins, ddof=1)) if n_prior > 1 else 0.0
                rec["prior_min_last"] = float(mins[-1])
                rec["prior_usg"] = float(np.mean([v["usg_share"] for v in vals_p]))
                rec["prior_ast_share"] = float(np.mean([v["ast_share"] for v in vals_p]))
                rec["prior_touch_rate"] = float(np.mean([v["touch_rate"] for v in vals_p]))
                rec["prior_touch_game"] = float(np.mean([v["touch_game"] for v in vals_p]))
                rec["prior_starter_rate"] = float(np.mean([v["starter"] for v in vals_p]))
                rec["prior_pts_rate"] = float(np.mean([v["pts_rate"] for v in vals_p]))
                rec["prior_reb_rate"] = float(np.mean([v["reb_rate"] for v in vals_p]))
                rec["prior_ast_rate"] = float(np.mean([v["ast_rate"] for v in vals_p]))
                rec["prior_tpm_rate"] = float(np.mean([v["tpm_rate"] for v in vals_p]))
                for c in ["pts", "reb", "ast", "tpm"]:
                    arr = np.array([v[c] for v in vals_p], float)
                    rec[f"prior_{c}_mean"] = float(np.mean(arr))
                    rec[f"prior_{c}_sd"] = float(np.std(arr, ddof=1)) if n_prior > 1 else 0.0
                rec["is_guard"] = int(posg == "G")
                rec["is_wing"] = int(posg == "F")
                rec["is_big"] = int(posg == "C")
                rec["rest_days"] = float(g.get("rest_days", 7.0))
                rec["b2b"] = float(g.get("b2b", 0.0))
                # player-level on/off deltas
                cm_vals, scr_vals, base_vals = [], [], []
                hd_cm_vals, hd_scr_vals, hd_base_vals = [], [], []
                for j, gj in enumerate(last10):
                    if pid not in box.get((gj["gid"], team), {}):
                        continue
                    rv = box[(gj["gid"], team)][pid]
                    ocm = sh_cm[j] - {pid}
                    oscr = sh_scr[j] - {pid}
                    oany = sh_any[j] - {pid}
                    if ocm:
                        cm_vals.append(rv)
                    elif oscr:
                        scr_vals.append(rv)
                    elif not oany:
                        base_vals.append(rv)
                    oh_cm = hd_cm[j] - {pid}
                    oh_scr = hd_scr[j] - {pid}
                    oh_any = hd_any[j] - {pid}
                    if oh_cm:
                        hd_cm_vals.append(rv)
                    elif oh_scr:
                        hd_scr_vals.append(rv)
                    elif not oh_any:
                        hd_base_vals.append(rv)
                for fld in DELTA_FIELDS:
                    rec[f"off_{fld}_delta_cm"] = _delta_mean(cm_vals, base_vals, fld)
                    rec[f"off_{fld}_delta_scratch"] = _delta_mean(scr_vals, base_vals, fld)
                rec["off_ast_share_delta_handler_cm"] = _delta_mean(hd_cm_vals, hd_base_vals, "ast_share")
                rec["off_ast_share_delta_handler_scratch"] = _delta_mean(hd_scr_vals, hd_base_vals, "ast_share")
                abs_p, pres_p = [], []
                for j, gj in enumerate(last10):
                    if not np.isfinite(paces[j]):
                        continue
                    if pid in box.get((gj["gid"], team), {}):
                        pres_p.append(paces[j])
                    else:
                        abs_p.append(paces[j])
                if abs_p and pres_p:
                    rec["own_onoff_pace_delta"] = float((np.mean(abs_p) - np.mean(pres_p)) * len(abs_p) / (len(abs_p) + 5.0))
                else:
                    rec["own_onoff_pace_delta"] = 0.0
                feat_rows.append(rec)
    feat_df = pd.DataFrame(feat_rows)
    team_df = pd.DataFrame(team_rows)
    log(f"Box features built: player_rows={len(feat_df):,}, team_rows={len(team_df):,}, "
        f"persistence={pers}")
    return feat_df, team_df, pers


# ------------------------------------------------------------------ feature attach
BASE_FEATS = [
    "z_side", "cushion_side", "prior_min", "prior_stat_sd", "prior_stat_rate",
    "is_guard", "is_wing", "is_big", "rest_days", "b2b", "team_pace10",
    "opp_pace10", "prior_starter_rate", "prior_n", "side_yes",
]
CASCADE_FEATS = BASE_FEATS + [
    "cm_n", "cm_usg", "cm_min", "cm_ast_share", "cm_touch_game",
    "cm_star_n", "cm_star_usg", "cm_star_min", "cm_star_touch",
    "cm_handler_n", "cm_handler_ast_share", "cm_handler_usg",
    "scratch_n", "scratch_usg", "scratch_min", "scratch_ast_share",
    "scratch_star_n", "scratch_star_usg", "scratch_handler_n",
    "scratch_handler_ast_share",
    "cm_minus_scratch_usg", "cm_pos_overlap_usg", "cm_pos_overlap_min",
    "scratch_pos_overlap_usg",
    "prior_usg", "prior_ast_share", "prior_touch_rate", "prior_touch_game",
    "off_min_delta_cm", "off_usg_delta_cm", "off_pts_rate_delta_cm",
    "off_reb_rate_delta_cm", "off_ast_rate_delta_cm", "off_tpm_rate_delta_cm",
    "off_touch_rate_delta_cm", "off_ast_share_delta_cm",
    "off_min_delta_scratch", "off_usg_delta_scratch", "off_pts_rate_delta_scratch",
    "off_reb_rate_delta_scratch", "off_ast_rate_delta_scratch",
    "off_tpm_rate_delta_scratch", "off_touch_rate_delta_scratch",
    "off_ast_share_delta_scratch", "off_ast_share_delta_handler_cm",
    "off_ast_share_delta_handler_scratch", "team_pace_delta_cm",
    "team_pace_delta_scratch", "own_onoff_pace_delta", "game_pace",
    "usage_redistribution_index", "assist_absorption_index", "pace_shift_index",
    "cascade_index", "multi_confirm_ratio",
]
CREATIVE_FEATS = CASCADE_FEATS + CREATIVE_CANDIDATES
F3_FEATS_ALL = list(dict.fromkeys(CASCADE_FEATS + CREATIVE_CANDIDATES))


def _colnum(df, name, fill=0.0):
    if name in df.columns:
        s = pd.to_numeric(df[name], errors="coerce")
        if isinstance(s, pd.DataFrame):
            s = s.iloc[:, 0]
        return s.fillna(fill)
    return pd.Series(fill, index=df.index, dtype=float)


def prepare_side_features(df):
    df = df.copy()
    stat = df["market"].astype(str).to_numpy()
    pm = np.full(len(df), np.nan)
    ps = np.full(len(df), np.nan)
    pr = np.full(len(df), np.nan)
    msd = np.full(len(df), 1.0)
    for s in STATS:
        m = stat == s
        if not m.any():
            continue
        pm[m] = pd.to_numeric(df.loc[m, f"prior_{s}_mean"], errors="coerce").to_numpy(float)
        ps[m] = pd.to_numeric(df.loc[m, f"prior_{s}_sd"], errors="coerce").to_numpy(float)
        pr[m] = pd.to_numeric(df.loc[m, f"prior_{s}_rate"], errors="coerce").to_numpy(float)
        msd[m] = MIN_SD.get(s, 1.0)
    ps = np.where(np.isfinite(ps), np.maximum(ps, msd), msd)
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
    p_over = norm.sf((line - pm) / ps) if len(df) else np.array([])
    p_over = np.clip(p_over, 1e-4, 1.0 - 1e-4)
    df["p_CONT"] = np.where(yes == 1, p_over, 1.0 - p_over)
    # composites and t2735u creative candidates
    cm_star_min = _colnum(df, "cm_star_min")
    cm_star_usg = _colnum(df, "cm_star_usg")
    cm_handler_ast = _colnum(df, "cm_handler_ast_share")
    scratch_star_usg = _colnum(df, "scratch_star_usg")
    scratch_handler_ast = _colnum(df, "scratch_handler_ast_share")
    off_usg = _colnum(df, "off_usg_delta_cm")
    off_asst = _colnum(df, "off_ast_share_delta_cm")
    off_touch = _colnum(df, "off_touch_rate_delta_cm")
    cm_touch = _colnum(df, "cm_touch_game")
    prior_ast_share = _colnum(df, "prior_ast_share")
    prior_usg = _colnum(df, "prior_usg")
    game_pace = _colnum(df, "game_pace", 100.0)
    team_pace_d = _colnum(df, "team_pace_delta_cm")
    off_usg_sc = _colnum(df, "off_usg_delta_scratch")
    pos_ov = _colnum(df, "cm_pos_overlap_usg")
    df["usage_redistribution_index"] = (cm_star_usg * (1.0 + np.clip(off_usg, -0.5, 0.5))
                                         + 0.5 * cm_handler_ast * (1.0 + np.clip(off_asst, -0.2, 0.5)))
    df["assist_absorption_index"] = cm_handler_ast * (1.0 + np.clip(off_asst, -0.3, 0.3)) * (1.0 + prior_ast_share)
    df["pace_shift_index"] = (cm_star_min / 48.0) * (1.0 + np.clip(team_pace_d, -0.08, 0.08)) * (game_pace / 100.0)
    df["cascade_index"] = (df["usage_redistribution_index"] + 0.5 * df["assist_absorption_index"]
                           + df["pace_shift_index"] + 0.25 * cm_star_usg * prior_usg)
    denom = cm_star_usg + cm_handler_ast + scratch_star_usg + scratch_handler_ast + 1e-6
    df["multi_confirm_ratio"] = (cm_star_usg + cm_handler_ast) / denom
    df["multi_confirm_sep"] = cm_star_usg - scratch_star_usg
    df["cm_star_x_off_usg"] = cm_star_usg * off_usg
    df["cm_handler_x_off_ast_share"] = cm_handler_ast * off_asst
    df["cm_touch_x_off_touch"] = cm_touch * off_touch
    df["cm_pos_overlap_x_off_usg"] = pos_ov * off_usg
    df["pace_cascade_index"] = team_pace_d * (cm_star_min / 48.0) * (game_pace / 100.0)
    df["handler_x_prior_ast_share"] = cm_handler_ast * prior_ast_share
    df["cm_star_x_z_side"] = cm_star_usg * df["z_side"].fillna(0.0).to_numpy(float)
    df["cm_off_usg_ratio"] = off_usg / (1.0 + np.abs(off_usg_sc))
    df["vacated_touch_x_prior_usg"] = cm_touch * prior_usg
    df["cm_star_min_share"] = cm_star_min / 240.0
    df["scratch_noise_penalty"] = scratch_star_usg - cm_star_usg
    for c in F3_FEATS_ALL:
        if c not in df.columns:
            df[c] = 0.0
        df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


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
    audit["fair_eq_ask_rate"] = float((l["fair"] - l["ask"]).abs().le(1e-9).mean())
    l = l[(l["fair"] - l["ask"]).abs() > 1e-9].copy()  # ban fair==ask synthetic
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
    audit["base_join_match_rate"] = float(x["pid"].notna().mean())
    audit["line_match_rate"] = float((pd.to_numeric(x["line_x"], errors="coerce") ==
                                      pd.to_numeric(x["line_y"], errors="coerce")).mean())
    x = x[x["pid"].notna()].copy()
    x = x.rename(columns={"entity": "player", "line_x": "line", "market": "market"})
    x = x[["gid", "date", "season", "pid", "player", "market", "team", "opp", "line",
           "ask", "fair", "y", "side", "posg_pf"]].copy()
    x["season"] = x["season"].astype(str)
    x["date"] = x["date"].astype(str).str[:10]
    x["posg"] = x["posg_pf"].fillna("F").map(pos_group)
    x["posg"] = x["posg"].where(x["posg"].isin(["G", "F", "C"]), "F")
    fcols = [c for c in feat_df.columns if c not in ["date_et", "season", "team", "opp", "posg", "is_guard", "is_wing", "is_big"]]
    feat2 = feat_df[["gid", "pid"] + [c for c in fcols if c not in ("gid", "pid")]].copy()
    # pos-specific overlaps were computed with posg; on leg side use position from base
    for pos in ["G", "F", "C"]:
        feat2[f"cm_pos_usg_{pos}"] = feat_df[f"cm_pos_usg_{pos}"]
        feat2[f"cm_pos_min_{pos}"] = feat_df[f"cm_pos_min_{pos}"]
        feat2[f"scratch_pos_usg_{pos}"] = feat_df[f"scratch_pos_usg_{pos}"]
    x = x.merge(feat2.drop_duplicates(["gid", "pid"]), on=["gid", "pid"], how="left")
    x = x[x["prior_n"].notna() & (x["prior_n"] >= MIN_PRIOR_GAMES)].copy()
    # recompute pos overlap using base position + team features
    if "cm_pos_usg_G" in x.columns:
        x["cm_pos_overlap_usg"] = np.where(x["posg"] == "G", x["cm_pos_usg_G"],
                                   np.where(x["posg"] == "F", x["cm_pos_usg_F"], x["cm_pos_usg_C"]))
        x["cm_pos_overlap_min"] = np.where(x["posg"] == "G", x["cm_pos_min_G"],
                                   np.where(x["posg"] == "F", x["cm_pos_min_F"], x["cm_pos_min_C"]))
        x["scratch_pos_overlap_usg"] = np.where(x["posg"] == "G", x["scratch_pos_usg_G"],
                                        np.where(x["posg"] == "F", x["scratch_pos_usg_F"], x["scratch_pos_usg_C"]))
        x["is_guard"] = (x["posg"] == "G").astype(int)
        x["is_wing"] = (x["posg"] == "F").astype(int)
        x["is_big"] = (x["posg"] == "C").astype(int)
        x = x.drop(columns=[c for c in x.columns if c.startswith("cm_pos_usg_") or c.startswith("cm_pos_min_") or c.startswith("scratch_pos_usg_")], errors="ignore")
    x = prepare_side_features(x)
    x["is_hl"] = ((x["ask"] >= 0.35) & (x["ask"] <= 0.65)).astype(int)
    x["is_hi75"] = ((x["ask"] >= 0.75) & (x["ask"] <= 0.89)).astype(int)
    x["p_B1"] = np.clip(x["fair"], 1e-4, 1 - 1e-4)
    audit["featured_rows"] = int(len(x))
    audit["featured_by_season"] = {str(k): int(v) for k, v in x.groupby("season").size().items()}
    audit["hidden_lock_rows"] = int(x["is_hl"].sum())
    audit["hi75_rows"] = int(x["is_hi75"].sum())
    audit["gid_unique_by_season_sum"] = int(x.groupby("season")["gid"].nunique().sum())
    log(f"Hist legs: consensus_main rows={audit['nba_consensus_main_rows']:,}, featured={len(x):,}, "
        f"HL35-65={audit['hidden_lock_rows']:,}, HI75-89={audit['hi75_rows']:,}, "
        f"by_season={audit['featured_by_season']}")
    return x, audit


def cell_masks(df, thr, base_mask):
    base = base_mask.copy()
    cm_star = pd.to_numeric(df["cm_star_n"], errors="coerce").fillna(0) >= 1
    cm_handler = pd.to_numeric(df["cm_handler_n"], errors="coerce").fillna(0) >= 1
    cm_any = cm_star | cm_handler
    scratch_any = ((pd.to_numeric(df["scratch_star_n"], errors="coerce").fillna(0)
                    + pd.to_numeric(df["scratch_handler_n"], errors="coerce").fillna(0)) >= 1)
    cascade = pd.to_numeric(df["cascade_index"], errors="coerce") >= thr["cascade"]
    asst = pd.to_numeric(df["assist_absorption_index"], errors="coerce") >= thr["assist"]
    pace = pd.to_numeric(df["pace_shift_index"], errors="coerce") >= thr["pace"]
    return {
        "HL_ALL": base,
        "HL_MULTI_ANY": base & cm_any,
        "HL_MULTI_STAR": base & cm_star,
        "HL_MULTI_HANDLER": base & cm_handler,
        "HL_SCRATCH_ONLY": base & (~cm_any) & scratch_any,
        "HL_CASCADE": base & cascade,
        "HL_ASSIST_ABSORB": base & asst,
        "HL_PACE_SHIFT": base & pace,
    }


HIST_CELLS = ["HL_ALL", "HL_MULTI_ANY", "HL_MULTI_STAR", "HL_MULTI_HANDLER",
              "HL_SCRATCH_ONLY", "HL_CASCADE", "HL_ASSIST_ABSORB", "HL_PACE_SHIFT",
              "HI_75_89"]


def fit_predict_fold(tr, te, feats):
    p_all = np.full(len(te), np.nan)
    for stat in STATS:
        mtr = (tr["market"] == stat).to_numpy()
        mte = (te["market"] == stat).to_numpy()
        if mtr.sum() < 50 or mte.sum() == 0:
            continue
        mdl = OffsetLogit(C=C_MODEL).fit(
            tr.loc[mtr, feats].to_numpy(float),
            tr.loc[mtr, "y"].to_numpy(float),
            logit(np.clip(tr.loc[mtr, "p_B1"].to_numpy(float), 1e-4, 1 - 1e-4)))
        p_all[mte] = mdl.predict(
            te.loc[mte, feats].to_numpy(float),
            logit(np.clip(te.loc[mte, "p_B1"].to_numpy(float), 1e-4, 1 - 1e-4)))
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
        for mname, feats in [("CASCADE_LOGIT", CASCADE_FEATS), ("CREATIVE_CASCADE_LOGIT", CREATIVE_FEATS)]:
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
        masks = cell_masks(te, thr, base_mask=(te["is_hl"] == 1))
        masks["HI_75_89"] = (te["is_hi75"] == 1)
        for cell in HIST_CELLS:
            mask = masks.get(cell)
            if mask is None or int(mask.sum()) < MIN_CELL_N:
                fold_info["cells"][cell] = {"n": int(mask.sum()) if mask is not None else 0, "insufficient": True}
                continue
            sub = te[mask].copy()
            c_out = {"n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
                     "n_dates": int(sub["date"].nunique()),
                     "dates": [str(sub["date"].min()), str(sub["date"].max())]}
            for mname, pcol in [("CASCADE_LOGIT", "p_CASCADE_LOGIT"),
                                ("CREATIVE_CASCADE_LOGIT", "p_CREATIVE_CASCADE_LOGIT")]:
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
            f"chrono={chrono}, base_hl={int((te['is_hl']==1).sum()):,}, cells={HIST_CELLS}")
    return fold_out, formal


def run_t2735u_hist(hist, thr):
    """Walk-forward univariate tests of creative t2735u candidate variables on HL_ALL."""
    formal = []
    out = {}
    seed_i = 0
    for fold in FOLDS:
        tr = hist[hist["season"].isin(fold["train"])].copy()
        te = hist[hist["season"] == fold["test"]].copy()
        base_te = te[te["is_hl"] == 1].copy()
        for cand in CREATIVE_CANDIDATES:
            p_all = np.full(len(te), np.nan)
            for stat in STATS:
                mtr = (tr["market"] == stat).to_numpy()
                mte = (te["market"] == stat).to_numpy()
                if mtr.sum() < 50 or mte.sum() == 0:
                    continue
                Xtr = tr.loc[mtr, [cand]].to_numpy(float)
                Xte = te.loc[mte, [cand]].to_numpy(float)
                mdl = OffsetLogit(C=C_MODEL).fit(Xtr, tr.loc[mtr, "y"].to_numpy(float),
                                                  logit(np.clip(tr.loc[mtr, "p_B1"].to_numpy(float), 1e-4, 1 - 1e-4)))
                p_all[mte] = mdl.predict(Xte, logit(np.clip(te.loc[mte, "p_B1"].to_numpy(float), 1e-4, 1 - 1e-4)))
            te["p_cand"] = p_all
            sub = te[te["is_hl"] == 1].copy()
            if len(sub) < MIN_CELL_N or not sub["p_cand"].notna().all():
                continue
            seed_i += 1
            st = boot_two_metrics(sub["y"], sub["p_cand"], sub["p_B1"],
                                  sub["gid"].astype(str).to_numpy(),
                                  sub["date"].astype(str).to_numpy(),
                                  seed=SEED + 5000 + seed_i, B=B_BOOT)
            out[f"{fold['name']}|{cand}"] = {"n": int(st["n"]), "d_brier": st["d_brier"],
                                             "d_ll": st["d_ll"], "ci_gid_brier": st["ci_gid"]["d_brier"],
                                             "ci_date_brier": st["ci_date"]["d_brier"],
                                             "ci_gid_ll": st["ci_gid"]["d_ll"], "ci_date_ll": st["ci_date"]["d_ll"]}
            for metric in ["d_brier", "d_ll"]:
                formal.append({
                    "id": f"T2735U|{fold['name']}|{cand}|{metric}",
                    "family": "T2735U_HIST", "fold": fold["name"], "cell": "HL_ALL",
                    "model": cand, "metric": metric,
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
    total_rows = int(con.sql(f"SELECT count(*) FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)").fetchall()[0][0])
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
            WHERE q.sport = 'NBA' AND q.series IN ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT')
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
    # main line per player/series/game from yes-side mid closest to 0.5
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
    entry["is_alt_floor"] = ((entry["line"] < entry["main_line"]) &
                             (entry["side_l"] == "yes") &
                             (entry["ask"] >= 0.75) & (entry["ask"] <= 0.89)).astype(int)
    entry["is_alt_ceiling_no"] = ((entry["line"] > entry["main_line"]) &
                                  (entry["side_l"] == "no") &
                                  (entry["ask"] >= 0.75) & (entry["ask"] <= 0.89)).astype(int)
    entry["is_hl"] = entry["ask"].between(0.35, 0.65).astype(int)

    # map player to 2026-27 raw box (ET date + norm name; DNP excluded)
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
            is_main=int(r.is_main), is_alt_floor=int(r.is_alt_floor),
            is_alt_ceiling_no=int(r.is_alt_ceiling_no), is_hl=int(r.is_hl),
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
    fcols = [c for c in feat_df.columns if c not in ["date_et", "team", "opp", "posg"]]
    feat2 = feat_df[["gid", "pid"] + [c for c in fcols if c not in ("gid", "pid")]].drop_duplicates(["gid", "pid"])
    base = base.merge(feat2, on=["gid", "pid"], how="left")
    raw_feat_rows = int(len(base))
    base = base[base["prior_n"].notna() & (base["prior_n"] >= MIN_PRIOR_GAMES)].copy()
    if "cm_pos_usg_G" in base.columns:
        base["cm_pos_overlap_usg"] = np.where(base["posg"] == "G", base["cm_pos_usg_G"],
                                   np.where(base["posg"] == "F", base["cm_pos_usg_F"], base["cm_pos_usg_C"]))
        base["cm_pos_overlap_min"] = np.where(base["posg"] == "G", base["cm_pos_min_G"],
                                   np.where(base["posg"] == "F", base["cm_pos_min_F"], base["cm_pos_min_C"]))
        base["scratch_pos_overlap_usg"] = np.where(base["posg"] == "G", base["scratch_pos_usg_G"],
                                        np.where(base["posg"] == "F", base["scratch_pos_usg_F"], base["scratch_pos_usg_C"]))
        base["is_guard"] = (base["posg"] == "G").astype(int)
        base["is_wing"] = (base["posg"] == "F").astype(int)
        base["is_big"] = (base["posg"] == "C").astype(int)
        base = base.drop(columns=[c for c in base.columns if c.startswith("cm_pos_usg_") or c.startswith("cm_pos_min_") or c.startswith("scratch_pos_usg_")], errors="ignore")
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
        "settled_valid_tickers_dec": int(valid_dec["ticker"].nunique()),
        "nba_prop_tickers_dec": int(nba_meta["ticker"].nunique()),
        "nba_prop_dates_dec": int(nba_meta["date"].nunique()),
        "entry_ticker_sides": int(len(entry)), "entry_tickers": int(entry["ticker"].nunique()),
        "line_pair_rows": int(len(entry)), "row_dates": int(entry["date"].nunique()),
        "main_line_sides": int(entry["is_main"].sum()),
        "hl_35_65_all_sides": int(entry["is_hl"].sum()),
        "hl_35_65_main_sides": int(((entry["is_main"] == 1) & (entry["is_hl"] == 1)).sum()),
        "alt_floor_75_89_yes": int(entry["is_alt_floor"].sum()),
        "matched_box_raw": int(raw_feat_rows), "unmatched_box": int(n_unmatched),
        "dnp_excluded": int(n_dnp),
        "featured_rows": int(len(base)), "featured_dates": int(base["date"].nunique()),
        "featured_games": int(base["gid"].nunique()),
        "featured_main_hl": int(((base["is_main"] == 1) & (base["is_hl"] == 1)).sum()),
        "featured_alt_floor": int(base["is_alt_floor"].sum()),
        "forward_dec_all_legs": fwd_all_legs, "forward_dec_all_dates": fwd_all_dates,
        "forward_dec_nba_legs": fwd_nba_legs, "forward_dec_nba_dates": fwd_nba_dates,
        "translated_main_fair_rows_used": 0, "nov28_29_excluded": 1,
    }
    log(f"F3 panel: entry_sides={len(entry):,}, matched={raw_feat_rows:,}, featured={len(base):,}, "
        f"dates={cov['featured_dates']}, games={cov['featured_games']}, unmatched={n_unmatched}, dnp={n_dnp}")
    return base, cov


def train_final_models(hist):
    models = {}
    for mname, feats in [("CASCADE_LOGIT", CASCADE_FEATS), ("CREATIVE_CASCADE_LOGIT", CREATIVE_FEATS)]:
        ms = {}
        for stat in STATS:
            sub = hist[hist["market"] == stat].copy()
            if len(sub) < 50:
                continue
            ms[stat] = OffsetLogit(C=C_MODEL).fit(
                sub[feats].to_numpy(float), sub["y"].to_numpy(float),
                logit(np.clip(sub["p_B1"].to_numpy(float), 1e-4, 1 - 1e-4)))
        models[mname] = (feats, ms)
    return models


def predict_panel(df, models):
    df = df.copy()
    for mname, (feats, ms) in models.items():
        p = np.full(len(df), np.nan)
        for stat, mdl in ms.items():
            m = (df["market"] == stat).to_numpy()
            if not m.any():
                continue
            p[m] = mdl.predict(df.loc[m, feats].to_numpy(float),
                               logit(np.clip(df.loc[m, "p_B1"].to_numpy(float), 1e-4, 1 - 1e-4)))
        df["p_" + mname] = p
    return df


def eval_f3(f3, thr):
    out = {"cells": {}}
    formal = []
    base_mask = (f3["is_main"] == 1) & (f3["is_hl"] == 1)
    masks = cell_masks(f3, thr, base_mask)
    masks["ALL_35_65"] = (f3["is_hl"] == 1)
    masks["ALT_75_89"] = (f3["is_alt_floor"] == 1)
    cm_any = ((pd.to_numeric(f3["cm_star_n"], errors="coerce").fillna(0) >= 1) |
              (pd.to_numeric(f3["cm_handler_n"], errors="coerce").fillna(0) >= 1))
    masks["ALT_75_89_MULTI"] = masks["ALT_75_89"] & cm_any
    masks["ALT_NO_75_89"] = (f3["is_alt_ceiling_no"] == 1)
    seed_i = 0
    for cell, mask in masks.items():
        sub = f3[mask].copy()
        c_out = {"n": int(len(sub))}
        if len(sub) == 0:
            c_out["insufficient"] = True
            out["cells"][cell] = c_out
            continue
        c_out.update({"n_games": int(sub["gid_k"].nunique()), "n_dates": int(sub["date"].nunique()),
                      "n_tickers": int(sub["ticker"].nunique()),
                      "dates": [str(sub["date"].min()), str(sub["date"].max())],
                      "hit_rate": float(sub["y"].mean()), "mean_ask": float(sub["ask"].mean()),
                      "mean_p_model": float(sub["p_CASCADE_LOGIT"].mean())})
        sub["cost"] = sub["ask"] + taker_fee(sub["ask"].to_numpy(float))
        sub["profit"] = sub["y"] - sub["cost"]
        for mname in ["CASCADE_LOGIT", "CREATIVE_CASCADE_LOGIT"]:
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
            if arm == "ROI_ALL":
                s2 = sub
            else:
                s2 = sub[sub["p_CASCADE_LOGIT"] > sub["cost"]].copy()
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
                    "cell": cell, "model": "CASCADE_LOGIT", "metric": "roi",
                    "n": int(len(s2)), "delta": roi["roi"],
                    "ci_gid": roi["ci_gid"], "ci_date": roi["ci_date"],
                    "p_raw": roi["p_le0_cons"],
                    "n_dates": int(roi["n_dates"]),
                })
        out["cells"][cell] = c_out
    out["main_base_n"] = int(base_mask.sum())
    out["primary_f3_panel"] = f3[base_mask].copy()
    log(f"F3 eval: main_base={int(base_mask.sum()):,}, cells={list(masks.keys())}")
    return out, formal


def run_shadow_maker(f3, thr, pg_raw, feat_df):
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
    tickers = sh[["ticker"]].drop_duplicates().copy()
    con = duckdb.connect()
    con.register("tk", tickers)
    meta = con.sql(f"""
        SELECT q.ticker, any_value(q.player) player, any_value(q.team) team,
               any_value(q.line) line, any_value(q.series) series
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q JOIN tk USING(ticker)
        GROUP BY q.ticker
    """).fetchdf()
    con.close()
    sh = sh.merge(meta, on="ticker", how="left", suffixes=("", "_q"))
    if "series_q" in sh.columns:
        sh["series"] = sh["series"].fillna(sh["series_q"])
    sh["line"] = pd.to_numeric(sh["line"], errors="coerce")
    sh["team"] = sh["team"].map(norm_team)
    sh["market"] = sh["series"].map(SERIES_STAT)
    raw_map, raw_dup = {}, {}
    for r in pg_raw.itertuples(index=False):
        nn = norm_name(getattr(r, "name", ""))
        raw_map.setdefault((str(r.date_et), nn), r)
        raw_dup[(str(r.date_et), nn, norm_team(r.team))] = r
    recs = []
    n_unm = n_dnp = 0
    for r in sh.itertuples(index=False):
        nn = norm_name(getattr(r, "player", ""))
        br = raw_map.get((str(r.slate_date), nn))
        if br is None:
            br = raw_dup.get((str(r.slate_date), nn, norm_team(getattr(r, "team", ""))))
        if br is None:
            n_unm += 1
            continue
        if int(br.played) != 1:
            n_dnp += 1
            continue
        rec = dict(r._asdict())
        rec["gid_box"] = str(br.gid)
        rec["pid"] = str(br.pid)
        rec["posg"] = str(br.posg)
        rec["team"] = norm_team(br.team)
        rec["opp"] = norm_team(br.opp)
        rec["date"] = str(r.slate_date)
        recs.append(rec)
    base = pd.DataFrame(recs)
    if len(base) == 0:
        return {"shadow_cache_rows": int(len(sh)), "returns": {}, "insufficient": True}
    fcols = [c for c in feat_df.columns if c not in ["date_et", "team", "opp", "posg"]]
    feat2 = feat_df[["gid", "pid"] + [c for c in fcols if c not in ("gid", "pid")]].drop_duplicates(["gid", "pid"])
    base = base.merge(feat2, left_on=["gid_box", "pid"], right_on=["gid", "pid"], how="left", suffixes=("", "_f"))
    base = base[base["prior_n"].notna() & (base["prior_n"] >= MIN_PRIOR_GAMES)].copy()
    if "cm_pos_usg_G" in base.columns:
        base["cm_pos_overlap_usg"] = np.where(base["posg"] == "G", base["cm_pos_usg_G"],
                                   np.where(base["posg"] == "F", base["cm_pos_usg_F"], base["cm_pos_usg_C"]))
        base["cm_pos_overlap_min"] = np.where(base["posg"] == "G", base["cm_pos_min_G"],
                                   np.where(base["posg"] == "F", base["cm_pos_min_F"], base["cm_pos_min_C"]))
        base["scratch_pos_overlap_usg"] = np.where(base["posg"] == "G", base["scratch_pos_usg_G"],
                                        np.where(base["posg"] == "F", base["scratch_pos_usg_F"], base["scratch_pos_usg_C"]))
        base["is_guard"] = (base["posg"] == "G").astype(int)
        base["is_wing"] = (base["posg"] == "F").astype(int)
        base["is_big"] = (base["posg"] == "C").astype(int)
        base = base.drop(columns=[c for c in base.columns if c.startswith("cm_pos_usg_") or c.startswith("cm_pos_min_") or c.startswith("scratch_pos_usg_")], errors="ignore")
    base["posg"] = base["posg"].map(pos_group)
    base["posg"] = base["posg"].where(base["posg"].isin(["G", "F", "C"]), "F")
    base["is_guard"] = (base["posg"] == "G").astype(int)
    base["is_wing"] = (base["posg"] == "F").astype(int)
    base["is_big"] = (base["posg"] == "C").astype(int)
    base["side"] = base["side_l"]
    base = prepare_side_features(base)
    # ticker flags from F3 panel
    tmap = f3.drop_duplicates("ticker")[["ticker", "is_main", "is_alt_floor", "main_line"]].copy()
    base = base.merge(tmap, on="ticker", how="left")
    base["is_main"] = _colnum(base, "is_main").astype(int)
    base["is_alt_flag"] = _colnum(base, "is_alt_floor").astype(int)
    cells = {}
    main_base = (base["is_main"] == 1) & (base["ask"] >= 0.35) & (base["ask"] <= 0.65)
    cmasks = cell_masks(base, thr, main_base)
    for k in ["HL_ALL", "HL_MULTI_ANY", "HL_MULTI_STAR", "HL_MULTI_HANDLER", "HL_SCRATCH_ONLY", "HL_CASCADE"]:
        cells["SH_" + k] = cmasks[k]
    cells["SH_ALL_35_65"] = (base["ask"] >= 0.35) & (base["ask"] <= 0.65)
    cells["SH_ALT_75_89"] = (base["is_alt_flag"] == 1) & (base["side"] == "yes") & base["ask"].between(0.75, 0.89)
    out_cells = {}
    formal = []
    seed_i = 0
    for name, mask in cells.items():
        sub = base[mask].copy()
        if len(sub) == 0:
            out_cells[name] = {"n": 0, "insufficient": True}
            continue
        co = {"n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
              "n_dates": int(sub["slate_date"].nunique()),
              "n_fills_bid": int(pd.to_numeric(sub["fill_bid"], errors="coerce").fillna(0).sum()),
              "n_fills_1c": int(pd.to_numeric(sub["fill_1c"], errors="coerce").fillna(0).sum())}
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
        out_cells[name] = co
    log(f"Shadow maker: NBA rows={len(base):,}, dates={len(dates)}, unmatched={n_unm}, dnp={n_dnp}")
    return {"shadow_cache_rows": int(len(sh)), "shadow_nba_rows": int(len(base)),
            "unmatched_box": int(n_unm), "dnp_excluded": int(n_dnp),
            "shadow_dates": dates, "cells": out_cells, "formal": formal}


def run_empirical(pg_all, feat_df, team_df, pers):
    pg = pg_all[pg_all["played"] == 1].copy()
    for c in ["min", "pts", "reb", "ast", "tpm", "fga", "fta", "tov"]:
        pg[c] = pd.to_numeric(pg[c], errors="coerce").fillna(0.0)
    pg["usg_raw"] = (pg["fga"] + 0.44 * pg["fta"] + pg["tov"]) / (pg["min"] + 1.0)
    tot = pg.groupby(["gid", "team"])["usg_raw"].transform("sum")
    pg["usg_share"] = np.where(tot > 0, pg["usg_raw"] / tot, 0.0)
    tot_a = pg.groupby(["gid", "team"])["ast"].transform("sum")
    pg["ast_share"] = np.where(tot_a > 0, pg["ast"] / tot_a, 0.0)
    den = pg["min"] + 1.0
    pg["pts_rate"] = pg["pts"] / den
    pg["ast_rate"] = pg["ast"] / den
    pg["touch_rate"] = (pg["fga"] + 0.44 * pg["fta"] + pg["ast"] + pg["tov"]) / den
    cols = ["gid", "pid", "min", "usg_share", "ast_share", "pts_rate", "ast_rate", "touch_rate"]
    pg2 = pg[cols].drop_duplicates(["gid", "pid"]).copy()
    pg2["gid"] = pg2["gid"].astype(str)
    pg2["pid"] = pg2["pid"].astype(str)
    f = feat_df.copy()
    f["gid"] = f["gid"].astype(str)
    f["pid"] = f["pid"].astype(str)
    m = f.merge(pg2, on=["gid", "pid"], how="inner", suffixes=("", "_cur"))
    cm_any = ((m["cm_star_n"].fillna(0) >= 1) | (m["cm_handler_n"].fillna(0) >= 1)).astype(int)
    scratch_only = ((cm_any == 0) & ((m["scratch_star_n"].fillna(0) + m["scratch_handler_n"].fillna(0)) >= 1)).astype(int)
    base = ((cm_any == 0) & (scratch_only == 0)).astype(int)
    metrics = ["min", "usg_share", "ast_share", "pts_rate", "ast_rate", "touch_rate"]
    comps = {}
    for name, hi, lo in [("cm_any_vs_base", cm_any, base),
                         ("scratch_only_vs_base", scratch_only, base),
                         ("cm_any_vs_scratch", cm_any, scratch_only)]:
        for met in metrics:
            sel = (hi == 1) | (lo == 1)
            sub = m[sel].copy()
            st = boot_diff_means(sub[met].to_numpy(float), (hi[sel] == 1).astype(float).to_numpy(),
                                 sub["gid"].astype(str).to_numpy(), sub["date_et"].astype(str).to_numpy(),
                                 seed=SEED + 700 + len(comps), B=B_BOOT)
            comps[f"{name}|{met}"] = st
    pers_out = dict(pers)
    pers_out["cm_stay_out_rate"] = (pers["cm_streak_absent"] / pers["cm_streak_total"]
                                   if pers["cm_streak_total"] else None)
    pers_out["scratch_stay_out_rate"] = (pers["scratch_streak_absent"] / pers["scratch_streak_total"]
                                        if pers["scratch_streak_total"] else None)
    pers_out["star_cm_stay_out_rate"] = (pers["star_cm_absent"] / pers["star_cm_total"]
                                        if pers["star_cm_total"] else None)
    pers_out["handler_cm_stay_out_rate"] = (pers["handler_cm_absent"] / pers["handler_cm_total"]
                                           if pers["handler_cm_total"] else None)
    log(f"Empirical coupling: rows={len(m):,}, comparisons={len(comps)}, "
        f"cm_stay_out={fmt(pers_out['cm_stay_out_rate'],3)} vs scratch={fmt(pers_out['scratch_stay_out_rate'],3)}")
    return {"n_player_rows": int(len(m)), "persistence": pers_out, "comparisons": comps}


VARIANT = "FBQ525_PRIMARY_F3_OOS"
FAMILY = STEM
MASTER_PATH = MASTER


def prereg_thresholds(hist):
    tr = hist[hist["season"].isin(FOLDS[0]["train"])].copy()
    thr = {}
    for key, col in [("cascade", "cascade_index"), ("assist", "assist_absorption_index"),
                     ("pace", "pace_shift_index")]:
        v = pd.to_numeric(tr[col], errors="coerce")
        thr[key] = float(v.quantile(0.67)) if v.notna().any() else 0.0
    thr["f1_train_n"] = int(len(tr))
    thr["quantile"] = 0.67
    log(f"Pre-registered F1-train thresholds: { {k: round(v, 4) for k, v in thr.items() if isinstance(v, float)} }")
    return thr


def finalize_formal(formal):
    pvals = [r.get("p_raw") for r in formal]
    qb = bh_adjust(pvals)
    qh = holm_adjust(pvals)
    for r, a, b in zip(formal, qb, qh):
        r["q_bh"] = None if not np.isfinite(a) else float(a)
        r["q_holm"] = None if not np.isfinite(b) else float(b)
    return formal


def compute_gates(hist_formal, t2735_formal, f3_formal, maker_formal, cov, f3_out, shadow, thr):
    all_formal = hist_formal + t2735_formal + f3_formal + maker_formal
    cov_gate = bool(cov.get("settled_et_dates_dec", 0) >= 15 and
                    cov.get("settled_valid_ticker_sides_dec", 0) >= 23000 and
                    cov.get("featured_dates", 0) >= 15)
    by_id = {r["id"]: r for r in all_formal}

    def prob_pass(fold, cell, metric, model="CASCADE_LOGIT"):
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

    pairs = [(c, c) for c in ["HL_ALL", "HL_MULTI_ANY", "HL_MULTI_STAR", "HL_MULTI_HANDLER",
                              "HL_SCRATCH_ONLY", "HL_CASCADE", "HL_ASSIST_ABSORB", "HL_PACE_SHIFT"]]
    pairs.append(("HI_75_89", "ALT_75_89"))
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
    # maker adverse-selection reduction gate requires 15+ ET dates (shadow cache only <15 dates)
    maker_reduction_cells = []
    for k, c in (shadow.get("cells") or {}).items():
        if len(c) == 0 or c.get("insufficient"):
            continue
        for tag in ["bid", "bid1c"]:
            cc = c.get(tag) or {}
            pt = cc.get("point") or {}
            if pt.get("n_dates", 0) >= 15 and pt.get("adverse_vs_all") is not None:
                pass
        # diagnostic only: shadow dates < 15 so never counts toward DEPLOYABLE FIX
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
        if len(c) == 0 or c.get("insufficient"):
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
            "p_model": pd.to_numeric(z["p_CASCADE_LOGIT"], errors="coerce").clip(1e-6, 1 - 1e-6).to_numpy(float),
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


def write_report(results, verdict):
    cov = results["coverage"]
    ha = results["historical_audit"]
    thr = results["thresholds"]
    emp = results["empirical_box"]
    L = []
    A = L.append
    A("# FBQ-525: NBA Custom Stat: Multi-Game Confirmed Teammate-OUT (>=2g) Usage, Touch-Time & On/Off Pace Cascade Index")
    A(f"Generated: {results['generated_at']} | Seed: {results['seed']} | B={results['bootstrap_B']} | Verdict: **{verdict}**")
    A("")
    A("## Objective & Hypothesis")
    A("- Separate noisy single-game scratches from confirmed multi-game (>=2g) star/primary-handler OUT regimes; engineer pre-tip causal on/off usage-redistribution, assist-share absorption, touch-time proxy, and pace-shift cascade indices from prior box games and test 35-65c Hidden Lock YES/NO props and 75-89c alt-floor YES props strictly vs B1_market_close / real Kalshi ask.")
    A("- Counter-hypothesis: regime effects are already priced in the real-vig close/Kalshi ask and do not survive clustered uncertainty, exact ceil fees, and multiplicity control; NO EDGE.")
    A("")
    A("## Data & Fixed Split")
    A(f"- Historical F1/F2 real-vig `consensus_main` ONLY: total legs={ha['total_rows']:,}; banned translated_main_fair rows={ha['nba_translated_main_fair_banned']:,}; consensus_main rows={ha['nba_consensus_main_rows']:,}; fair==ask rate={fmt(ha['fair_eq_ask_rate'],6)}; featured legs={ha['featured_rows']:,}; by_season={ha['featured_by_season']}; Hidden Lock 35-65c rows={ha['hidden_lock_rows']:,}; 75-89c main-line proxy rows={ha['hi75_rows']:,}; base join match={fmt(ha['base_join_match_rate'],4)}, line match={fmt(ha['line_match_rate'],4)}.")
    A(f"- F3 Dec-2026 real Kalshi (`quote_time_log` + `results.jsonl`): quote files={cov['quote_files']}, quote rows={cov['quote_total_rows']:,}; Dec ET settled dates={cov['settled_et_dates_dec']}, valid settled ticker-sides={cov['settled_valid_ticker_sides_dec']:,}; NBA prop tickers={cov['nba_prop_tickers_dec']:,} across {cov['nba_prop_dates_dec']} ET dates; entry ticker-sides={cov['entry_ticker_sides']:,}; main-line sides={cov['main_line_sides']:,}; Hidden Lock 35-65c main sides={cov['hl_35_65_main_sides']:,}; alt-floor 75-89c YES sides={cov['alt_floor_75_89_yes']:,}; matched box={cov['matched_box_raw']:,}; DNP excluded={cov['dnp_excluded']}; unmatched={cov['unmatched_box']}; featured OOS rows={cov['featured_rows']:,} over {cov['featured_dates']} ET dates and {cov['featured_games']} games.")
    A(f"- Forward-leg coverage audit: Dec-2026 all-sport legs={cov['forward_dec_all_legs']:,} over {cov['forward_dec_all_dates']} ET dates; NBA legs={cov['forward_dec_nba_legs']:,} over {cov['forward_dec_nba_dates']} ET dates; multi-date gate (15+ dates, 23k+ valid sides)={results['gates']['coverage_gate']}.")
    A("- Fixed walk-forward split: F1 2023-24 -> 2024-25; F2 2023-24..2024-25 -> 2025-26; F3 Dec-2026 (16 ET dates) zero-refit models trained on 2023-24..2025-26 real-vig consensus_main. Zero gid overlap; strict chronology; Nov 28-29 excluded; ET slate_date joins everywhere (UTC->America/New_York).")
    A(f"- Pre-registered F1-train thresholds (q={thr['quantile']}, n={thr['f1_train_n']:,}): cascade_index>={fmt(thr['cascade'],4)}; assist_absorption_index>={fmt(thr['assist'],4)}; pace_shift_index>={fmt(thr['pace'],4)}.")
    A("")
    A("## Empirical Box Coupling (Strictly Prior-Causal Regime vs Realized Player Outcomes)")
    pe = emp["persistence"]
    A(f"- Confirmed multi-game OUT stay-out rate={fmt(pe['cm_stay_out_rate'],3)} vs single-game scratch stay-out rate={fmt(pe['scratch_stay_out_rate'],3)}; star stay-out={fmt(pe['star_cm_stay_out_rate'],3)}; handler stay-out={fmt(pe['handler_cm_stay_out_rate'],3)}.")
    for cname in ["cm_any_vs_base", "scratch_only_vs_base", "cm_any_vs_scratch"]:
        for met in ["min", "usg_share", "ast_share", "pts_rate", "ast_rate", "touch_rate"]:
            st = emp["comparisons"].get(f"{cname}|{met}")
            if st is None:
                continue
            A(f"- {cname} | {met}: n_hi={st['n_high']}, n_lo={st['n_low']}; delta={fmt(st['delta'],4)} CI_gid={fmt_ci(st['ci_gid'],4)} CI_date={fmt_ci(st['ci_date'],4)}")
    A("")
    A("## F1/F2 OOS Probability Results vs B1_market_close (real-vig consensus_main; conservative p=max gid/date; primary CASCADE_LOGIT)")
    A("| Fold | Cell | n | B1 Brier | Model Brier | dBrier | CI_gid dBrier | CI_date dBrier | dLL | CI_gid dLL | q_BH | q_Holm |")
    A("|---|---|---:|---:|---:|---:|---|---|---:|---|---:|---:|")
    byid = {r["id"]: r for r in results["formal_tests"]}
    for fold in ["F1", "F2"]:
        fo = results["historical_folds"][fold]
        for cell in HIST_CELLS:
            c = fo["cells"].get(cell, {})
            if not c or c.get("insufficient"):
                continue
            st = c.get("CASCADE_LOGIT") or {}
            if not st:
                continue
            r_b = byid.get(f"{fold}|{cell}|CASCADE_LOGIT|d_brier", {})
            A(f"| {fold} | {cell} | {st['n']} | {fmt(st['brier_market'])} | {fmt(st['brier_model'])} | {fmt(st['d_brier'])} | {fmt_ci(st['ci_gid']['d_brier'])} | {fmt_ci(st['ci_date']['d_brier'])} | {fmt(st['d_ll'])} | {fmt_ci(st['ci_gid']['d_ll'])} | {fmt(r_b.get('q_bh'),4)} | {fmt(r_b.get('q_holm'),4)} |")
    A("")
    A("## t2735u Creative Candidate Walk-Forward Tests (univariate offset logit on HL_ALL; ranked by mean dBrier)")
    for t in results["gates"]["t2735_rank"][:6]:
        A(f"- {t['candidate']}: mean_dBrier={fmt(t['mean_d_brier'],5)}, pass_both_folds_all_metrics={t['pass_both_folds_all_metrics']}")
    A("")
    A("## F3 Dec-2026 Real Kalshi Results (real asks, exact ceil taker fees, DNP excluded, B=2000 gid/ET-date clustered)")
    A("| Cell | n | dates | hit | mean ask | Brier mid | Brier Model | dBrier | ROI all | CI_gid | CI_date | q_BH | Edge n | Edge ROI | Edge CI_gid |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---|")
    for cell in ["ALL_35_65", "HL_ALL", "HL_MULTI_ANY", "HL_MULTI_STAR", "HL_MULTI_HANDLER",
                 "HL_SCRATCH_ONLY", "HL_CASCADE", "HL_ASSIST_ABSORB", "HL_PACE_SHIFT",
                 "ALT_75_89", "ALT_75_89_MULTI", "ALT_NO_75_89"]:
        c = results["f3"]["cells"].get(cell, {})
        if len(c) == 0 or c.get("insufficient"):
            continue
        ra = c.get("ROI_ALL") or {}
        re = c.get("ROI_EDGE") or {}
        rb = byid.get(f"F3|{cell}|ROI_ALL|roi", {})
        diag = c.get("diag_CASCADE_LOGIT") or {}
        A(f"| {cell} | {c['n']} | {c['n_dates']} | {fmt(c['hit_rate'],3)} | {fmt(c['mean_ask'],3)} | {fmt(diag.get('brier_market_mid'))} | {fmt(diag.get('brier_model'))} | {fmt(diag.get('brier_model',0)-diag.get('brier_market_mid',0) if diag else None)} | {pct(ra.get('roi'))} | {pct_ci(ra.get('ci_gid'))} | {pct_ci(ra.get('ci_date'))} | {fmt(rb.get('q_bh'),4)} | {re.get('n', 0) if not re.get('insufficient') else 0} | {pct(re.get('roi')) if re and not re.get('insufficient') else '-'} | {pct_ci(re.get('ci_gid')) if re and not re.get('insufficient') else '-'} |")
    A("")
    A("## Guardrail-3 Shadow Maker Simulation (shadow_sim.parquet, strict min ask <= L pre-tip, B=2000; diagnostic only: <15 ET dates, no maker-ROI EDGE claim)")
    sh = results["shadow_maker"]
    A(f"- Shadow cache rows={sh.get('shadow_cache_rows',0):,}; NBA matched rows={sh.get('shadow_nba_rows',0):,}; dates={len(sh.get('shadow_dates',[]))} ({sh.get('shadow_dates', ['-'])[0]}..{sh.get('shadow_dates', ['-'])[-1]}); DNP excluded={sh.get('dnp_excluded',0)}; unmatched={sh.get('unmatched_box',0)}.")
    A("| Cell | fill type | n | n_fill | fill_rate | y_fill | adverse_vs_all | ROI_fill_ceil | CI_gid ROI | CI_date ROI |")
    A("|---|---|---:|---:|---:|---:|---:|---:|---|---|")
    for k, c in (sh.get("cells") or {}).items():
        if len(c) == 0 or c.get("insufficient"):
            continue
        for tag in ["bid", "bid1c"]:
            cc = c.get(tag) or {}
            pt = cc.get("point") or {}
            if not pt:
                continue
            A(f"| {k} | {tag} | {pt.get('n',0)} | {pt.get('n_fill',0)} | {fmt(pt.get('fill_rate'),3)} | {fmt(pt.get('y_fill'),3)} | {fmt(pt.get('adverse_vs_all'),4)} | {pct(pt.get('roi_fill_ceil'))} | {pct_ci((cc.get('ci_gid') or {}).get('roi_fill_ceil'))} | {pct_ci((cc.get('ci_date') or {}).get('roi_fill_ceil'))} |")
    A("")
    A("## Multiplicity, Pass/Fail Gate and Verdict")
    g = results["gates"]
    A(f"- Formal tests={g['n_formal_tests']}; BH q<=0.05={g['bh_le_005']}; Holm q<=0.05={g['holm_le_005']}; B=2000 gid and ET-date clustered bootstrap; conservative p=max(cluster p).")
    A(f"- Coverage gate={g['coverage_gate']}; EDGE cells={g['edge_cells']}; DEPLOYABLE_FIX cells={g['deploy_cells']}; maker reduction cells={g['maker_reduction_cells']}.")
    for cell, d in g["cell_detail"].items():
        A(f"  - {cell}: F1_Brier={d['F1_d_brier']} F1_LL={d['F1_d_ll']} F2_Brier={d['F2_d_brier']} F2_LL={d['F2_d_ll']} prob_pass={d['prob_pass']} F3_ROI_pass={d['F3_roi_pass']}.")
    A(f"- **Verdict: {verdict}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}).")
    A("")
    A("## Limitations")
    A("- Historical OUT regime is an absence proxy from prior played box participation (official pre-tip injury timestamps exist only from late Nov 2026; F3 uses box absence plus quote-time injury snapshot audit only). Rotation thresholds (>=5 appearances in prior 10 team games, median min>=12; star median usage share>=0.13; primary handler median ast>=3.0 and ast share>=0.18) are fixed pre-tip and causal.")
    A("- Historical F1/F2 ask is real-vig sportsbook consensus, not executable Kalshi ask; F3 ROI uses real Kalshi asks with exact ceil taker fees. Historical real-vig main-line feeds have zero 75-89c alt-floor quotes; alt floors are formal only on real Kalshi alt lines in F3. Historical 75-89c is a main-line side proxy.")
    A("- Touch-time is a box-score proxy (fga+0.44*fta+ast+tov per minute/game); PBP shot-location tracking is unavailable for 2023-24/2024-25 so box/team-game features are used consistently across all folds. Pace uses team_games pace historical and box possessions*240/team-minutes for 2026-27.")
    A("- Shadow maker cache covers 10 ET dates (<15), so maker simulation is diagnostic only and cannot satisfy the 15-date F3 maker gate.")
    A("")
    A("## Artifacts and Compliance")
    A(f"- Artifacts: `{STEM}.py`, `{STEM}.json`, `{STEM}.md`; 5-line summary appended to `MASTER_FINDINGS.md`.")
    A("- Inputs read-only derived files: fs_nba_base.parquet, fs_parlay_legs.parquet, fs_parlay_forward_legs.parquet, player_features.pkl, team_games.pkl, results.jsonl, shadow_sim.parquet, maker_fill_simulator.py; quote_time_log parquet logs and raw 2026-27 box JSON files. No SQLite database was opened; raw shadow quote DB is offloaded (shadow_sim.parquet cache used).")
    fe = results.get("frozen_evaluator") or {}
    bl = results.get("blind_recompute") or {}
    A(f"- Frozen evaluator on primary F3 OOS panel: n={fe.get('preds_rows',0)}, brier_model={fmt((fe.get('metrics') or {}).get('brier_model'))}, brier_market={fmt((fe.get('metrics') or {}).get('brier_market'))}, log_loss={fmt((fe.get('metrics') or {}).get('log_loss'))}, brier_skill_vs_market={fmt((fe.get('metrics') or {}).get('brier_skill_vs_market'))}; blind_recompute={bl.get('result','-')} (n_recomputed={bl.get('n_recomputed','-')}).")
    A("- `translated_main_fair` rows used=0; ET slate_date joins; Nov 28-29 excluded; DNP excluded; frozen_evaluator+blind_recompute run on primary F3 OOS predictions and temp prediction files deleted; no live wiring, bets, APIs, secrets, DB writes, git commit/push.")
    return "\n".join(L) + "\n"


def append_master(results, verdict):
    marker = "## FBQ-525 verified summary"
    sh = results["shadow_maker"]
    g = results["gates"]
    cov = results["coverage"]
    ha = results["historical_audit"]
    f1c = results["historical_folds"]["F1"]["cells"]
    f2c = results["historical_folds"]["F2"]["cells"]

    def cell_summary(fc, cell):
        st = (fc.get(cell) or {}).get("CASCADE_LOGIT") or {}
        if not st:
            return "n=0 dBrier=- dLL=-"
        return f"n={st.get('n',0)} dBrier={fmt(st.get('d_brier'))} dLL={fmt(st.get('d_ll'))}"

    f3_main = results["f3"]["cells"].get("HL_ALL", {})
    ra = f3_main.get("ROI_ALL") or {}
    f3_alt = results["f3"]["cells"].get("ALT_75_89", {})
    sh_cell = ((sh.get("cells") or {}).get("SH_HL_ALL") or {}).get("bid") or {}
    sh_pt = sh_cell.get("point") or {}
    s1 = (f"1. **Verdict: {verdict}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); NBA multi-game confirmed teammate-OUT (>=2g) star/handler usage-redistribution, assist-absorption, touch-time & on/off pace cascade index on 35-65c Hidden Lock YES/NO and 75-89c alt-floor YES; coverage gate={g['coverage_gate']} (F3 Dec-2026 settled ET dates={cov['settled_et_dates_dec']}, valid settled ticker-sides={cov['settled_valid_ticker_sides_dec']:,}, F3 featured OOS rows={cov['featured_rows']:,} over {cov['featured_dates']} ET dates, DNP excluded={cov['dnp_excluded']}); formal tests={g['n_formal_tests']}, BH<=0.05={g['bh_le_005']}, Holm<=0.05={g['holm_le_005']}, B=2000 gid/ET-date clustered.")
    s2 = (f"2. **Empirical box coupling:** player-games={results['empirical_box']['n_player_rows']:,}; confirmed multi-game OUT stay-out={fmt(results['empirical_box']['persistence']['cm_stay_out_rate'],3)} vs scratch stay-out={fmt(results['empirical_box']['persistence']['scratch_stay_out_rate'],3)}; cm_any_vs_scratch usg_share delta={fmt((results['empirical_box']['comparisons'].get('cm_any_vs_scratch|usg_share') or {}).get('delta'))} CI_gid={fmt_ci((results['empirical_box']['comparisons'].get('cm_any_vs_scratch|usg_share') or {}).get('ci_gid'))}; ast_share delta={fmt((results['empirical_box']['comparisons'].get('cm_any_vs_scratch|ast_share') or {}).get('delta'))}.")
    s3 = (f"3. **F1/F2 OOS vs B1_market_close (real-vig consensus_main only, translated_main_fair used=0, zero gid overlap):** F1 HL_ALL {cell_summary(f1c,'HL_ALL')}; F2 HL_ALL {cell_summary(f2c,'HL_ALL')}; F1 HL_MULTI_ANY {cell_summary(f1c,'HL_MULTI_ANY')}; F2 HL_MULTI_ANY {cell_summary(f2c,'HL_MULTI_ANY')}; primary model CASCADE_LOGIT; passing F1+F2 Brier/log-loss gate={g['deploy_cells']}.")
    s4 = (f"4. **F3 Dec-2026 real Kalshi + maker sim:** main 35-65c HL_ALL n={f3_main.get('n',0)} over {f3_main.get('n_dates',0)} ET dates, hit={fmt(f3_main.get('hit_rate'),3)}, mean ask={fmt(f3_main.get('mean_ask'),3)}, ROI_all={pct(ra.get('roi'))} CI_gid={pct_ci(ra.get('ci_gid'))} CI_date={pct_ci(ra.get('ci_date'))}; ALT_75_89 n={f3_alt.get('n',0)}, ROI_all={pct((f3_alt.get('ROI_ALL') or {}).get('roi'))}; shadow maker rows={sh.get('shadow_cache_rows',0):,} NBA={sh.get('shadow_nba_rows',0):,} dates={len(sh.get('shadow_dates',[]))}, SH_HL_ALL bid AS={fmt(sh_pt.get('adverse_vs_all'))} ROI_fill={pct(sh_pt.get('roi_fill_ceil'))} (diagnostic <15 dates).")
    s5 = (f"5. **Artifacts/guardrails:** script `{STEM}.py`, JSON `{STEM}.json`, MD `{STEM}.md`, this 5-line append; ET slate_date from UTC->America/New_York everywhere; Nov 28-29 excluded; real-vig consensus_main / real Kalshi asks only (translated_main_fair used=0); shadow_sim fill-conditional maker sim; frozen_evaluator+blind_recompute on F3 primary OOS predictions with temp dumps deleted; no SQLite opened, no live wiring/API/secrets/bets/git commit/push.")
    lines = [s1, s2, s3, s4, s5]
    txt = open(MASTER_PATH, encoding="utf-8").read() if os.path.exists(MASTER_PATH) else ""
    if marker in txt:
        prefix = txt[: txt.index(marker)].rstrip("\n") + "\n"
    else:
        prefix = txt.rstrip("\n") + "\n" if txt else ""
    block = "\n".join([marker] + lines)
    with open(MASTER_PATH, "w", encoding="utf-8") as fh:
        fh.write(prefix + ("\n" if prefix else "") + block + "\n")
    log("appended 5-line verified summary to MASTER_FINDINGS.md")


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
    feat_df, team_df, pers = build_box_features(pg_all, tg_all)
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
        f3_out, f3_formal = {"cells": {}, "main_base_n": 0}, []
    shadow = run_shadow_maker(f3, thr, pg_raw, feat_df) if len(f3) > 0 else {"cells": {}, "formal": []}
    maker_formal = shadow.pop("formal", [])
    emp = run_empirical(pg_all, feat_df, team_df, pers)
    all_formal = hist_formal + t2735_formal + f3_formal + maker_formal
    finalize_formal(all_formal)
    gates = compute_gates(hist_formal, t2735_formal, f3_formal, maker_formal,
                          cov, f3_out, shadow, thr)
    primary_panel = f3_out.pop("primary_f3_panel", None)
    fe, blind = run_frozen_eval(primary_panel)
    results = {
        "study": STUDY,
        "title": "NBA Custom Stat: Multi-Game Confirmed Teammate-OUT (>=2g) Usage, Touch-Time & On/Off Pace Cascade Index",
        "generated_at": datetime.now(ZoneInfo("UTC")).isoformat(),
        "seed": SEED, "bootstrap_B": B_BOOT,
        "verdict": gates["verdict"],
        "coverage": cov, "historical_audit": hist_audit, "thresholds": thr,
        "results_counts": res_counts,
        "historical_folds": hist_folds,
        "t2735u": {"cells": t2735_out},
        "f3": {"cells": f3_out.get("cells", {}), "main_base_n": f3_out.get("main_base_n", 0)},
        "shadow_maker": shadow,
        "empirical_box": emp,
        "formal_tests": all_formal,
        "gates": gates,
        "frozen_evaluator": fe, "blind_recompute": blind,
        "config": {"min_cell_n": MIN_CELL_N, "min_roi_n": MIN_ROI_N,
                   "min_prior_games": MIN_PRIOR_GAMES, "C_model": C_MODEL,
                   "star_usg": STAR_USG, "handler_ast": HANDLER_AST,
                   "handler_ast_share": HANDLER_AST_SHARE, "spread_max": SPREAD_MAX,
                   "taker_fee": TAKER, "maker_fee": MAKER},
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
