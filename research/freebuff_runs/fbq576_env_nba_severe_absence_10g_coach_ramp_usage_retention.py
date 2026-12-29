#!/usr/bin/env python3
"""FBQ-576: Branching FBQ-551 -> NBA Severe-Absence (>=10g) Return x Coach
Proxy Ramp-Conservatism x Blowout/B2B -> Star Minutes-Cap NO & Secondary-Creator
Usage Retention.

Research only. Read-only derived parquet/pickle/jsonl inputs; local DuckDB scan
of quote_time_log/results.jsonl. Zero live wiring, zero bets/orders/APIs/secrets,
zero SQLite opened, no live processes touched. Writes only inside
research/freebuff_runs/.

Design
------
Hypothesis: FBQ-551's >=5g absence filter mixed minor/rest absences with major
injuries (star return minutes delta only -0.64 min NS). Restrict strictly to
severe absences (>=10 team-game gap), conditioned on coach-proxy historical
return-ramp conservatism (franchise team is the coach proxy; no coach-id field
exists locally, consistent with FBQ-363/436/476) and blowout-proxy / B2B
contexts, to isolate a real minutes-restriction shock that beats
B1_market_close on star PTS/REB/AST NO and secondary-creator YES.

Coach-proxy conservatism: strictly causal expanding team-game historical mean
of rotation player minute ratio (realized min / prior mean min) in (a) severe
return ramp games (1-3 games back after >=10g gap), (b) prior blowout-proxy /
realized-blowout games, (c) B2B games, shrunk toward league mean with
empirical-Bayes pseudo-counts (k=20 ramp; k=50 blowout/B2B player-games).
Blowout proxy is the causal absolute difference of prior-10-game team point
differentials (box-derived; no same-game outcome used as feature).

Historical folds (real-vig consensus_main ONLY; translated_main_fair banned=0):
  F1: train 2023-24 -> test 2024-25
  F2: train 2023-24..2024-25 -> test 2025-26
  Panel: fs_parlay_legs.parquet NBA consensus_main PTS/REB/AST YES+NO legs
  joined to fs_nba_base.parquet for pid/posg, then to strictly-prior causal box
  features built from data/nba_factors/player_features.pkl + team_games.pkl.
  B1_market_close = real-vig consensus fair (fair != ask everywhere).

F3 (Dec-2026 real Kalshi asks):
  quote_time_log (all 492 parquet snapshots) + results.jsonl; ET slate_date
  from game_start_utc -> America/New_York; nearest T-60m entry; pregame,
  ask_valid, spread<=0.05, 0<bid<ask<1, 0<minutes_to_tip; zero gid overlap;
  Nov 28-29 excluded; DNP excluded via 2026-27 raw box files. Main-line
  PTS/REB/AST sides; exact ceil taker fees. 15+ ET slate dates coverage gate.
  2026-27 causal box features parsed from raw box JSON (deduped by game id).

Causal return-state features (strictly prior box games only):
  - entering absence gap, return-game flag (gap >= 5 team games), games since
    return gsr in {1,2,3}, absence length abslen, rotation/star role from prior
    10 team-game box appearances (rotation: >=5 appearances, median min>=12;
    star: median min>=24 or prior usage share>=0.13), team returning-star
    aggregates, and bench teammate flag (rotation non-star teammate of a
    returning star).
  - Creative t2735u candidates invented and walk-forward tested univariately:
    gsr x abslen interactions, prior-minute exposure, previous-return-game
    observed minutes delta (strictly prior for gsr>=2), first-game-back b2b,
    return ramp decay, teammate prior usage, pace interaction, absence>=10
    buckets, and prior-game teammate usage shift.

Models: offset logistic anchored at logit(B1_market_close), per stat, with
three pre-registered variants: BASE_LOGIT, RAMP_LOGIT (base + return/ramp),
CREATIVE_LOGIT (RAMP + creative candidates). Head-to-head vs B1_market_close
on F1/F2 OOS Brier/log-loss and on F3 real-ask net-of-fee ROI.
Bootstrap: B=2000 gid- and ET-date-clustered paired delta Brier/log-loss and
ROI CIs; BH and Holm across all formal tests.
Maker (CoS-064 Guardrail 3): maker_fill_simulator.py on
fbq404_work/shadow_sim.parquet (strict min ask <= L at bid and bid+1c; 10 ET
dates <15 -> diagnostic only, no maker-ROI claim).
Frozen evaluator + blind recompute on primary F3 predictions; temp dumps
deleted.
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
STUDY = "FBQ-576"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
STEM = "fbq576_env_nba_severe_absence_10g_coach_ramp_usage_retention"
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
TMP_PREDS = HERE / "_fbq576_tmp_preds.csv"
TMP_CLAIM = HERE / "_fbq576_tmp_claim.json"
TMP_EVAL = HERE / "_fbq576_tmp_eval.json"

SEED = 5762026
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
STATS = ["pts", "reb", "ast"]
PROP_SERIES = ["KXNBAPTS", "KXNBAREB", "KXNBAAST"]
SERIES_STAT = {"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast"}
ABS_MIN = 10
ROT_MIN_APPEAR = 5
ROT_MED_MIN = 12.0
STAR_MED_MIN = 24.0
STAR_MED_USG = 0.13
SEC_USG_MIN = 0.10
SEC_AST_MIN = 2.5
K_SHRINK_RAMP = 20.0
K_SHRINK_CTX = 50.0
C_MODEL = 0.05
MIN_SD = {"pts": 1.0, "reb": 1.0, "ast": 0.5}

HIST_CELLS = ["ALL_MAIN", "SEV_RET_ALL", "SEV_STAR_RET_G1_3", "SEV_STAR_RET_NO",
              "SEV_STAR_RET_G1", "SEV_STAR_RET_G2_3", "SEV_SEC_CREATOR_ALL",
              "SEV_SEC_CREATOR_YES", "SEV_RET_UNION"]
F3_CELLS = ["ALL_MAIN", "MAIN_35_65", "SEV_RET_ALL", "SEV_STAR_RET_G1_3",
            "SEV_STAR_RET_NO", "SEV_STAR_RET_G1", "SEV_STAR_RET_G2_3",
            "SEV_SEC_CREATOR_ALL", "SEV_SEC_CREATOR_YES", "SEV_RET_UNION"]

BASE_FEATS = ["side_yes", "z_side", "cushion_side", "prior_min_s", "prior_stat_sd",
              "prior_n", "prior_starter_s", "prior_usg_s", "team_pace10_s",
              "opp_pace10_s", "rest_days_s", "b2b_s", "is_guard", "is_wing", "is_big"]
RAMP_EXTRA = ["sev_ret_under", "star_sev_ret_under", "star_sev_ret_g1_under",
              "star_sev_ret_g2_under", "star_sev_ret_g3_under",
              "star_sev_ret_x_abs_under", "star_sev_ret_x_gsr_under",
              "star_sev_ret_x_coach_ramp_under",
              "star_sev_ret_x_coach_blowout_under",
              "star_sev_ret_x_coach_b2b_under",
              "star_sev_ret_x_blowout_under", "star_sev_ret_x_b2b_under",
              "sec_sev_over", "sec_sev_x_gsr_over", "sec_sev_x_abs_over",
              "sec_sev_x_coach_ramp_over", "sec_sev_x_coach_blowout_over",
              "sec_sev_x_coach_b2b_over", "sec_sev_x_blowout_over",
              "sec_sev_x_b2b_over", "team_sev_star_n_s", "team_sev_star_usg_s",
              "team_sev_star_abs_s", "coach_ramp_cons_s", "coach_blowout_cons_s",
              "coach_b2b_cons_s"]
CREATIVE_NEW = ["star_sev_prev_touch_delta_under", "star_sev_x_prior_touch_under",
                "star_sev_x_prior_starter_under", "star_sev_prev_usg_delta_under",
                "star_sev_g1_b2b_under", "star_sev_x_team_pace_under",
                "sec_sev_prev_touch_gain_over", "sec_sev_x_prior_touch_over",
                "sec_sev_x_prior_usg_over", "sec_sev_x_prior_starter_over",
                "sec_sev_x_prev_min_delta_over", "sec_sev_x_team_ret_abs_over"]
RAMP_FEATS = BASE_FEATS + RAMP_EXTRA
CREATIVE_FEATS = RAMP_FEATS + CREATIVE_NEW
MODEL_ORDER = ["BASE_LOGIT", "RAMP_LOGIT", "CREATIVE_LOGIT"]
MODEL_FEATS = {"BASE_LOGIT": BASE_FEATS, "RAMP_LOGIT": RAMP_FEATS,
               "CREATIVE_LOGIT": CREATIVE_FEATS}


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
    "CHO": "CHA", "CHH": "CHA", "DENV": "DEN", "LACLIPPERS": "LAC",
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
    if isinstance(o, np.ndarray):
        return [sanitize(v) for v in o.tolist()]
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


def boot_improve(y, p_mod, p_mkt, gid, date, seed=0, B=B_BOOT):
    """Paired OOS improvement of model over market: positive = model better."""
    y = np.asarray(y, float)
    pm = np.clip(np.asarray(p_mod, float), 1e-6, 1 - 1e-6)
    pk = np.clip(np.asarray(p_mkt, float), 1e-6, 1 - 1e-6)
    br_m = (pm - y) ** 2
    br_k = (pk - y) ** 2
    ll_m = -(y * np.log(pm) + (1 - y) * np.log(1 - pm))
    ll_k = -(y * np.log(pk) + (1 - y) * np.log(1 - pk))
    d_br = br_k - br_m
    d_ll = ll_k - ll_m
    out = {
        "n": int(len(y)), "hit_rate": float(np.mean(y)),
        "mean_model": float(np.mean(pm)), "mean_market": float(np.mean(pk)),
        "brier_model": float(np.mean(br_m)), "brier_market": float(np.mean(br_k)),
        "d_brier": float(np.mean(d_br)),
        "logloss_model": float(np.mean(ll_m)), "logloss_market": float(np.mean(ll_k)),
        "d_ll": float(np.mean(d_ll)),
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
            "d_brier": float((np.sum(bb <= 0.0) + 1.0) / (B + 1.0)),
            "d_ll": float((np.sum(bl <= 0.0) + 1.0) / (B + 1.0)),
        }
    out["p_cons"] = {}
    for m in ["d_brier", "d_ll"]:
        vals = [out[f"p_{t}"][m] for t in ["gid", "date"] if out[f"p_{t}"][m] is not None]
        out["p_cons"][m] = float(max(vals)) if vals else None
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
        cb = sc[idx].sum(axis=1)
        rb = np.where(cb > 0, pb / np.maximum(cb, 1e-12), np.nan)
        out[f"ci_{tag}"] = _ci95(rb)
        out[f"p_le0_{tag}"] = float((np.sum(rb <= 0.0) + 1.0) / (B + 1.0))
    vals = [x for x in [out.get("p_le0_gid"), out.get("p_le0_date")] if x is not None]
    out["p_le0_cons"] = float(max(vals)) if vals else None
    return out


def boot_group_diff(y, hi, lo, gid, date, seed=0, B=B_BOOT):
    y = np.asarray(y, float)
    hi = np.asarray(hi, bool)
    lo = np.asarray(lo, bool)
    gid = np.asarray(gid)
    date = np.asarray(date)
    sel = (hi | lo) & np.isfinite(y)
    y = y[sel]; hi = hi[sel]; lo = lo[sel]; gid = gid[sel]; date = date[sel]
    nh = int(hi.sum()); nl = int(lo.sum())
    out = {"n": int(len(y)), "n_high": nh, "n_low": nl,
           "mean_high_delta": float(np.mean(y[hi])) if nh else None,
           "mean_low_delta": float(np.mean(y[lo])) if nl else None,
           "delta": (float(np.mean(y[hi]) - np.mean(y[lo])) if nh and nl else None)}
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
        sd = Xi.std(axis=0)
        nz = np.mean(np.abs(Xi) > 1e-12, axis=0)
        # Rare/binary features keep natural scale: standardizing them to unit
        # variance amplifies tiny-event indicators into extreme logit shifts.
        rare = (nz < 0.05) | (sd <= 1e-9)
        self.mu = np.where(rare, 0.0, Xi.mean(axis=0))
        self.sd = np.where(rare, 1.0, sd)
        Xs = np.clip((Xi - self.mu) / self.sd, -5.0, 5.0)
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
        Xs = np.clip((Xi - self.mu) / self.sd, -5.0, 5.0)
        offset = np.clip(np.asarray(offset, float), -6.0, 6.0)
        return np.clip(sigmoid(offset + Xs @ self.w), 1e-4, 1.0 - 1e-4)


# ------------------------------------------------------------------ box parsing
def parse_raw_boxes():
    files = []
    for pat in BOX_GLOBS:
        files.extend(sorted(glob.glob(pat)))
    seen = set()
    prows, trows = [], []
    raw_map, raw_dup = {}, {}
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
            dt = datetime.fromisoformat(raw.replace("Z", "+00:00")).astimezone(ET)
            date_et = dt.strftime("%Y-%m-%d")
        except Exception:
            dt = None
            date_et = raw[:10]
        teams = {}
        for t in d.get("players", []) or []:
            ab = norm_team((t.get("team") or {}).get("abbreviation", ""))
            if not ab:
                continue
            st = (t.get("statistics") or [{}])[0]
            names = [str(x).upper() for x in (st.get("names") or [])]
            idx = {nm: i for i, nm in enumerate(names)}
            tr = dict(gid=gid, date_et=date_et, season="2026-27", team=ab,
                      tmin=0.0, pts=0.0, fga=0.0, fta=0.0, oreb=0.0, tov=0.0,
                      ast=0.0, reb=0.0, tpm=0.0, fgm=0.0, tpa=0.0, ftm=0.0)
            for a in st.get("athletes", []) or []:
                ath = a.get("athlete", {}) or {}
                pid = str(ath.get("id", "") or "")
                name = str(ath.get("displayName", "") or "")
                pos_obj = ath.get("position") or {}
                pos = str(pos_obj.get("abbreviation", "") or pos_obj.get("name", "") or "")
                vals = a.get("stats", []) or []

                def gv(key):
                    i = idx.get(key)
                    if i is None or i >= len(vals):
                        return None
                    return vals[i]

                mn = _num(gv("MIN"))
                fgm, fga = parse_espn_stat(gv("FG"))
                tpm, tpa = parse_espn_stat(gv("3PT"))
                ftm, fta = parse_espn_stat(gv("FT"))
                dnp_flag = bool(a.get("didNotPlay", False))
                played = int((not dnp_flag) and np.isfinite(mn) and mn > 0)
                rec = dict(
                    gid=gid, date_et=date_et, season="2026-27", team=ab, pid=pid,
                    name=name, nn=norm_name(name), posg=pos_group(pos),
                    starter=int(bool(a.get("starter", False))),
                    min=mn if played else 0.0,
                    pts=_num(gv("PTS"), 0.0) if played else 0.0,
                    reb=_num(gv("REB"), 0.0) if played else 0.0,
                    ast=_num(gv("AST"), 0.0) if played else 0.0,
                    tpm=tpm if played else 0.0, tpa=tpa if played else 0.0,
                    fgm=fgm if played else 0.0, fga=fga if played else 0.0,
                    ftm=ftm if played else 0.0, fta=fta if played else 0.0,
                    oreb=_num(gv("OREB"), 0.0) if played else 0.0,
                    tov=_num(gv("TO"), 0.0) if played else 0.0,
                    played=played,
                )
                prows.append(rec)
                if played:
                    for k in ["pts", "fga", "fta", "oreb", "tov", "ast", "reb", "tpm"]:
                        tr[k] += float(rec[k])
                    tr["tmin"] += float(rec["min"])
                key = (date_et, rec["nn"])
                if key not in raw_map or (played and int(raw_map[key].get("played", 0)) != 1):
                    raw_map[key] = rec
                raw_dup[(date_et, rec["nn"], ab)] = rec
            teams[ab] = tr
        abl = list(teams.keys())
        opp_map = {}
        if len(abl) == 2:
            opp_map = {abl[0]: abl[1], abl[1]: abl[0]}
        for ab, tr in teams.items():
            opp_ab = opp_map.get(ab, "")
            tr["opp"] = opp_ab
            tr["opp_pts"] = float(teams.get(opp_ab, {}).get("pts", 0.0)) if opp_ab else 0.0
            tr["order_ts"] = dt.isoformat() if dt else raw
            trows.append(tr)
    opp_lookup = {(str(r["gid"]), str(r["team"])): str(r["opp"]) for r in trows}
    for rec in prows:
        rec["opp"] = opp_lookup.get((rec["gid"], rec["team"]), "")
    pg = pd.DataFrame(prows)
    tg = pd.DataFrame(trows)
    log(f"Raw 2026-27 boxes: games={len(seen)}, player_rows={len(pg):,}, "
        f"played_rows={int(pg['played'].sum()):,}, teams={tg['team'].nunique()}, "
        f"dates={pg['date_et'].min()}..{pg['date_et'].max()}")
    return pg, tg, raw_map, raw_dup


def load_hist_box():
    pf = pd.read_pickle(PF_PATH).copy()
    pf = pf[pd.to_numeric(pf.get("season"), errors="coerce").isin([2023, 2024, 2025])].copy()
    pf["season"] = pf["season"].astype(int).map(lambda s: f"{s}-{str(s + 1)[-2:]}")
    pf["date_et"] = pf["date"].astype(str).str[:10]
    pf["gid"] = pf["gid"].astype(str)
    pf["pid"] = pf["pid"].astype(str)
    pf["team"] = pf["team"].map(norm_team)
    pf["opp"] = pf["opp"].map(norm_team)
    pf["posg"] = pf["posg"].fillna("").map(pos_group)
    for c in ["min", "pts", "reb", "ast", "tpm", "fga", "fta", "oreb", "tov", "starter"]:
        pf[c] = pd.to_numeric(pf[c], errors="coerce").fillna(0.0)
    pf["played"] = 1
    keep = ["gid", "date_et", "season", "team", "opp", "pid", "posg", "starter",
            "min", "pts", "reb", "ast", "tpm", "fga", "fta", "oreb", "tov", "played"]
    pg_hist = pf[keep].copy()
    tg = pd.read_pickle(TG_PATH).copy()
    tg = tg[pd.to_numeric(tg.get("season"), errors="coerce").isin([2023, 2024, 2025])].copy()
    tg["season"] = tg["season"].astype(int).map(lambda s: f"{s}-{str(s + 1)[-2:]}")
    tg["date_et"] = tg["date"].astype(str).str[:10]
    tg["gid"] = tg["gid"].astype(str)
    tg["team"] = tg["team"].map(norm_team)
    tg["opp"] = tg["opp"].map(norm_team)
    tg["order_ts"] = tg["date_et"] + "_" + tg["gid"]
    tg_hist = tg[["gid", "date_et", "season", "team", "opp", "order_ts", "pts", "opp_pts"]].copy()
    for c in ["pts", "opp_pts"]:
        tg_hist[c] = pd.to_numeric(tg_hist[c], errors="coerce").fillna(0.0)
    log(f"Hist box input: player_rows={len(pg_hist):,}, team_games={len(tg_hist):,}, "
        f"seasons={sorted(pg_hist['season'].unique())}")
    return pg_hist, tg_hist


def build_box_features(pg, tg):
    pgp = pg[pg["played"] == 1].copy()
    for c in ["min", "pts", "reb", "ast", "tpm", "fga", "fta", "oreb", "tov", "starter"]:
        pgp[c] = pd.to_numeric(pgp[c], errors="coerce").fillna(0.0)
    pgp["usg_raw"] = (pgp["fga"] + 0.44 * pgp["fta"] + pgp["tov"]) / (pgp["min"] + 1.0)
    tot = pgp.groupby(["season", "gid", "team"])["usg_raw"].transform("sum")
    pgp["usg_share"] = np.where(tot > 0, pgp["usg_raw"] / tot, 0.0)

    team_tot = pgp.groupby(["season", "gid", "team"], as_index=False).agg(
        tmin=("min", "sum"), fga=("fga", "sum"), fta=("fta", "sum"),
        oreb=("oreb", "sum"), tov=("tov", "sum"))
    team_tot["poss"] = team_tot["fga"] + 0.44 * team_tot["fta"] - team_tot["oreb"] + team_tot["tov"]
    team_tot["pace_est"] = np.where(team_tot["tmin"] > 0,
                                    team_tot["poss"] * 240.0 / team_tot["tmin"], np.nan)
    tgs = tg.merge(team_tot[["season", "gid", "team", "pace_est"]],
                   on=["season", "gid", "team"], how="left")
    for c in ["pts", "opp_pts"]:
        tgs[c] = pd.to_numeric(tgs[c], errors="coerce").fillna(0.0) if c in tgs.columns else 0.0
    tgs["margin"] = tgs["pts"] - tgs["opp_pts"]
    tgs = tgs.sort_values(["season", "team", "order_ts", "gid"]).reset_index(drop=True)
    tgs["tgi"] = tgs.groupby(["season", "team"]).cumcount()
    tgs["_d"] = pd.to_datetime(tgs["date_et"], errors="coerce")
    tgs["prev_d"] = tgs.groupby(["season", "team"])["_d"].shift(1)
    rd = (tgs["_d"] - tgs["prev_d"]).dt.days - 1
    tgs["rest_days"] = rd.fillna(7.0).clip(lower=0, upper=7).astype(float)
    tgs["b2b"] = (tgs["rest_days"] <= 0).astype(float)

    pace10 = {}
    for (s, t), grp in tgs.groupby(["season", "team"], sort=False):
        vals = grp["pace_est"].tolist()
        gids = grp["gid"].astype(str).tolist()
        for i, g in enumerate(gids):
            pv = [x for x in vals[max(0, i - 10):i] if pd.notna(x) and np.isfinite(x)]
            pace10[(s, t, g)] = float(np.mean(pv)) if pv else np.nan

    net10 = {}
    for (s, t), grp in tgs.groupby(["season", "team"], sort=False):
        vals = grp["margin"].tolist()
        gids = grp["gid"].astype(str).tolist()
        for i, g in enumerate(gids):
            pv = [x for x in vals[max(0, i - 10):i] if pd.notna(x) and np.isfinite(x)]
            net10[(s, t, g)] = float(np.mean(pv)) if pv else np.nan

    box = {}
    for key, grp in pgp.groupby(["season", "gid", "team"], sort=False):
        d = {}
        for r in grp.itertuples(index=False):
            d[str(r.pid)] = dict(
                min=float(r.min), pts=float(r.pts), reb=float(r.reb),
                ast=float(r.ast), tpm=float(r.tpm), fga=float(r.fga),
                fta=float(r.fta), tov=float(r.tov), starter=float(r.starter),
                posg=str(r.posg), usg_share=float(r.usg_share))
        box[(key[0], str(key[1]), str(key[2]))] = d

    seqmap = {}
    for (s, t), grp in tgs.groupby(["season", "team"], sort=False):
        seqmap[(s, t)] = list(zip(
            grp["gid"].astype(str), grp["opp"].astype(str),
            grp["date_et"].astype(str), grp["rest_days"].astype(float),
            grp["b2b"].astype(float),
            [net10.get((s, t, str(g)), np.nan) for g in grp["gid"]],
            [net10.get((s, str(o), str(g)), np.nan)
             for g, o in zip(grp["gid"], grp["opp"])],
            grp["margin"].astype(float)))

    rows = []
    state = {}
    for (s, t), seq in seqmap.items():
        for i, (g, opp, gdate, rest, b2b, t_net, o_net, margin_now) in enumerate(seq):
            t_net = 0.0 if not np.isfinite(t_net) else float(t_net)
            o_net = 0.0 if not np.isfinite(o_net) else float(o_net)
            team_blowout = int(abs(float(margin_now)) >= 15.0) if pd.notna(margin_now) else 0
            b = box.get((s, g, t), {})
            # Full prior team-game history (strictly causal); player role/baseline
            # uses the player's last 10 prior appearances, so a severe >=10-game
            # absence still recovers the pre-absence rotation/star role.
            prior_seq = seq[:i]
            hist = {}
            for item in prior_seq:
                gj = item[0]
                for pid, rec in box.get((s, gj, t), {}).items():
                    hist.setdefault(pid, []).append(rec)
            recs = []
            for pid, rec in b.items():
                st = state.setdefault((s, t, pid), {
                    "app_idx": [], "ramp_gsr": 0, "ret_abs": 0,
                    "ret_prior_min": 0.0, "last_min": 0.0, "last_usg": 0.0,
                    "last_touch": 0.0, "last_prior_touch": 0.0})
                last_idx = st["app_idx"][-1] if st["app_idx"] else None
                enter_gap = (i - last_idx - 1) if last_idx is not None else -1
                if (last_idx is not None and enter_gap == 0 and 0 < st["ramp_gsr"] < 3):
                    gsr = st["ramp_gsr"] + 1
                    abslen = st["ret_abs"]
                elif enter_gap >= ABS_MIN:
                    gsr = 1
                    abslen = int(enter_gap)
                else:
                    gsr = 0
                    abslen = 0
                hv = hist.get(pid, [])[-10:]
                npr = len(hv)
                medmin = float(np.median([x["min"] for x in hv])) if npr else 0.0
                medusg = float(np.median([x["usg_share"] for x in hv])) if npr else 0.0
                rot = int((npr >= ROT_MIN_APPEAR) and medmin >= ROT_MED_MIN)
                star = int(rot and (medmin >= STAR_MED_MIN or medusg >= STAR_MED_USG))
                prior_min = float(np.mean([x["min"] for x in hv])) if npr else 0.0
                prior_min_sd = float(np.std([x["min"] for x in hv], ddof=1)) if npr > 1 else 0.0
                prior_usg = float(np.mean([x["usg_share"] for x in hv])) if npr else 0.0
                prior_starter_rate = float(np.mean([x["starter"] for x in hv])) if npr else 0.0
                rec_stat = {}
                for stat in STATS:
                    arr = np.array([x[stat] for x in hv], float)
                    rec_stat[f"prior_{stat}_mean"] = float(arr.mean()) if len(arr) else 0.0
                    rec_stat[f"prior_{stat}_sd"] = float(arr.std(ddof=1)) if len(arr) > 1 else 0.0
                touch_vals = [(x["fga"] + 0.44 * x["fta"] + x["tov"] + x["ast"]) / max(x["min"], 1.0)
                              for x in hv]
                prior_touch_pm = float(np.mean(touch_vals)) if touch_vals else 0.0
                prev_delta = float(st["last_min"] - st["ret_prior_min"]) if gsr >= 2 else 0.0
                prev_usg_delta = (float(st["last_usg"] - prior_usg)
                                  if (last_idx is not None and enter_gap == 0 and npr > 0) else 0.0)
                prev_touch_delta = (float(st["last_touch"] - st["last_prior_touch"])
                                    if (last_idx is not None and enter_gap == 0 and npr > 0) else 0.0)
                sec_creator = int(rot == 1 and star == 0 and
                                  (prior_usg >= SEC_USG_MIN or
                                   rec_stat.get("prior_ast_mean", 0.0) >= SEC_AST_MIN))
                posg = rec["posg"]
                if posg not in ("G", "F", "C"):
                    posg = hv[-1]["posg"] if (hv and hv[-1]["posg"] in ("G", "F", "C")) else "F"
                d = dict(
                    season=s, date_et=gdate, gid=g, team=t, opp=opp, pid=pid, posg=posg,
                    starter_cur=rec["starter"], min_actual=rec["min"], pts_actual=rec["pts"],
                    reb_actual=rec["reb"], ast_actual=rec["ast"], tpm_actual=rec["tpm"],
                    usg_actual=rec["usg_share"], gsr=int(gsr), abslen=int(abslen),
                    enter_gap=int(enter_gap), ret_flag=int(1 if 1 <= gsr <= 3 else 0),
                    rot=int(rot), star=int(star), medmin=medmin, medusg=medusg,
                    n_prior=int(npr), prior_min=prior_min, prior_min_sd=prior_min_sd,
                    prior_usg=prior_usg, prior_starter_rate=prior_starter_rate,
                    prev_ret_min_delta=prev_delta, prev_usg_delta=prev_usg_delta,
                    prev_touch_delta=prev_touch_delta, prior_touch_pm=prior_touch_pm,
                    sec_creator=int(sec_creator),
                    rest_days=float(rest), b2b=float(b2b),
                    team_net10=t_net, opp_net10=o_net,
                    blowout_proxy=float(abs(t_net - o_net) / 10.0),
                    team_blowout=int(team_blowout),
                    is_star_ret=int(1 if (star and 1 <= gsr <= 3) else 0))
                d.update(rec_stat)
                recs.append(d)
                st["app_idx"].append(i)
                if gsr == 1:
                    st["ramp_gsr"] = 1
                    st["ret_abs"] = int(abslen)
                    st["ret_prior_min"] = prior_min
                elif gsr > 1:
                    st["ramp_gsr"] = int(gsr)
                else:
                    st["ramp_gsr"] = 0
                st["last_min"] = float(rec["min"])
                st["last_usg"] = float(rec["usg_share"])
                st["last_touch"] = float((rec["fga"] + 0.44 * rec["fta"] + rec["tov"] + rec["ast"])
                                         / max(rec["min"], 1.0))
                st["last_prior_touch"] = float(prior_touch_pm)

            ret_stars = [r for r in recs if r["star"] == 1 and 1 <= r["gsr"] <= 3]
            sev_stars = [r for r in ret_stars if r["abslen"] >= ABS_MIN]
            tn = len(ret_stars)
            sn = len(sev_stars)
            tusg = float(sum(r["medusg"] for r in ret_stars))
            tabs = int(max([r["abslen"] for r in ret_stars], default=0))
            tgsr = int(max([r["gsr"] for r in ret_stars], default=0))
            tg1 = int(sum(1 for r in ret_stars if r["gsr"] == 1))
            tprev = float(sum(r["prev_ret_min_delta"] for r in ret_stars))
            tminv = float(sum(r["prior_min"] for r in ret_stars))
            susg = float(sum(r["medusg"] for r in sev_stars))
            sabs = int(max([r["abslen"] for r in sev_stars], default=0))
            for r in recs:
                r["team_ret_star_n"] = tn
                r["team_ret_star_usg"] = tusg
                r["team_ret_star_abs"] = tabs
                r["team_ret_star_max_gsr"] = tgsr
                r["team_ret_star_g1_n"] = tg1
                r["team_ret_star_prev_delta"] = tprev
                r["team_ret_star_min"] = tminv
                r["team_sev_star_n"] = sn
                r["team_sev_star_usg"] = susg
                r["team_sev_star_abs"] = sabs
                r["is_sev_ret"] = int(1 <= r["gsr"] <= 3 and r["abslen"] >= ABS_MIN)
                r["is_star_sev_ret"] = int(r["star"] == 1 and r["is_sev_ret"] == 1)
                r["is_sev_sec_creator"] = int(r["sec_creator"] == 1 and sn >= 1)
                r["is_bench_ret"] = int(r["rot"] == 1 and r["star"] == 0 and tn >= 1)
                r["team_pace10"] = pace10.get((s, r["team"], r["gid"]), np.nan)
                r["opp_pace10"] = pace10.get((s, r["opp"], r["gid"]), np.nan)
            rows.extend(recs)
    f = pd.DataFrame(rows)
    f["team_pace10"] = pd.to_numeric(f["team_pace10"], errors="coerce").fillna(100.0)
    f["opp_pace10"] = pd.to_numeric(f["opp_pace10"], errors="coerce").fillna(100.0)

    # ---- coach-proxy (franchise team) expanding historical minute-ratio conservatism ----
    rotm = (pd.to_numeric(f["rot"], errors="coerce").fillna(0) == 1) & \
           (pd.to_numeric(f["prior_min"], errors="coerce") > 0)
    ratio = np.clip(pd.to_numeric(f["min_actual"], errors="coerce").to_numpy(float) /
                    np.maximum(pd.to_numeric(f["prior_min"], errors="coerce").to_numpy(float), 1e-6),
                    0.0, 2.0)
    sev_mask = rotm.to_numpy() & (pd.to_numeric(f["is_sev_ret"], errors="coerce").fillna(0) == 1).to_numpy()
    blow_mask = rotm.to_numpy() & (pd.to_numeric(f["team_blowout"], errors="coerce").fillna(0) == 1).to_numpy()
    b2b_mask = rotm.to_numpy() & (pd.to_numeric(f["b2b"], errors="coerce").fillna(0) == 1).to_numpy()
    f["ramp_min_ratio"] = np.where(sev_mask, ratio, np.nan)
    f["blow_min_ratio"] = np.where(blow_mask, ratio, np.nan)
    f["b2b_min_ratio"] = np.where(b2b_mask, ratio, np.nan)
    gm = f.groupby(["season", "team", "gid", "date_et"], as_index=False).agg(
        ramp_sum=("ramp_min_ratio", "sum"), ramp_n=("ramp_min_ratio", "count"),
        blow_sum=("blow_min_ratio", "sum"), blow_n=("blow_min_ratio", "count"),
        b2b_sum=("b2b_min_ratio", "sum"), b2b_n=("b2b_min_ratio", "count"))
    gm = gm.sort_values(["team", "date_et", "gid"]).reset_index(drop=True)
    league_ramp = float(np.nanmean(f["ramp_min_ratio"])) if f["ramp_min_ratio"].notna().any() else 1.0
    league_blow = float(np.nanmean(f["blow_min_ratio"])) if f["blow_min_ratio"].notna().any() else 1.0
    league_b2b = float(np.nanmean(f["b2b_min_ratio"])) if f["b2b_min_ratio"].notna().any() else 1.0
    gmt = gm.groupby("team", sort=False)
    for c in ["ramp_sum", "ramp_n", "blow_sum", "blow_n", "b2b_sum", "b2b_n"]:
        gm["p_" + c] = gmt[c].cumsum().groupby(gm["team"], sort=False).shift(1)
    gm["coach_ramp_cons"] = (gm["p_ramp_sum"].fillna(0) + K_SHRINK_RAMP * league_ramp) / \
                             (gm["p_ramp_n"].fillna(0) + K_SHRINK_RAMP)
    gm["coach_blowout_cons"] = (gm["p_blow_sum"].fillna(0) + K_SHRINK_CTX * league_blow) / \
                                (gm["p_blow_n"].fillna(0) + K_SHRINK_CTX)
    gm["coach_b2b_cons"] = (gm["p_b2b_sum"].fillna(0) + K_SHRINK_CTX * league_b2b) / \
                            (gm["p_b2b_n"].fillna(0) + K_SHRINK_CTX)
    f = f.merge(gm[["season", "team", "gid", "coach_ramp_cons",
                    "coach_blowout_cons", "coach_b2b_cons"]],
                on=["season", "team", "gid"], how="left")
    fill_map = {"coach_ramp_cons": league_ramp, "coach_blowout_cons": league_blow,
                "coach_b2b_cons": league_b2b}
    for c, fv in fill_map.items():
        f[c] = pd.to_numeric(f[c], errors="coerce").fillna(fv)
    log(f"Coach-proxy conservatism: league_ramp={league_ramp:.4f}, league_blow={league_blow:.4f}, "
        f"league_b2b={league_b2b:.4f}")
    log(f"Box features built: rows={len(f):,}, games={f['gid'].nunique():,}, "
        f"sev_ret_rows={int(f['is_sev_ret'].sum()):,}, "
        f"star_sev_ret_rows={int(f['is_star_sev_ret'].sum()):,}, "
        f"sev_sec_creator_rows={int(f['is_sev_sec_creator'].sum()):,}, "
        f"seasons={f['season'].value_counts().to_dict()}")
    return f


# ------------------------------------------------------------------ side features
def _colnum(df, name, fill=0.0):
    if name in df.columns:
        s = pd.to_numeric(df[name], errors="coerce")
        if isinstance(s, pd.DataFrame):
            s = s.iloc[:, 0]
        return s.fillna(fill)
    return pd.Series(fill, index=df.index, dtype=float)


def prepare_side_features(df):
    df = df.copy()
    side_l = df["side"].astype(str).str.lower()
    side_yes = (side_l == "yes").astype(int).to_numpy()
    sgn_over = np.where(side_yes == 1, 1.0, -1.0)
    sgn_under = -sgn_over
    df["side_l"] = side_l
    df["side_u"] = side_l.str.upper()
    df["side_yes"] = side_yes
    df["_sgn_over"] = sgn_over
    df["_sgn_under"] = sgn_under

    stat = df["market"].astype(str).str.lower().to_numpy()
    pm = np.full(len(df), np.nan)
    ps = np.full(len(df), np.nan)
    for s in STATS:
        m = stat == s
        if not m.any():
            continue
        pm[m] = pd.to_numeric(df.loc[m, f"prior_{s}_mean"], errors="coerce").to_numpy(float)
        ps[m] = pd.to_numeric(df.loc[m, f"prior_{s}_sd"], errors="coerce").to_numpy(float)
        msd = MIN_SD.get(s, 1.0)
        ps[m] = np.where(np.isfinite(ps[m]), np.maximum(ps[m], msd), msd)
    pm = np.where(np.isfinite(pm), pm, 0.0)
    ps = np.where(np.isfinite(ps), ps, 1.0)
    line = pd.to_numeric(df["line"], errors="coerce").to_numpy(float)
    df["prior_stat_mean"] = pm
    df["prior_stat_sd"] = ps
    df["z_side"] = sgn_over * (pm - line) / ps
    df["cushion_side"] = sgn_over * (pm - line)
    p_over = np.clip(norm.sf((line - pm) / ps), 1e-4, 1.0 - 1e-4)
    df["p_CONT"] = np.where(side_yes == 1, p_over, 1.0 - p_over)

    def g(name):
        return pd.to_numeric(df[name], errors="coerce").fillna(0.0).to_numpy(float) if name in df.columns else np.zeros(len(df))

    gsr = g("gsr")
    abslen = g("abslen")
    is_star_sev_ret = g("is_star_sev_ret")
    is_sev_ret = g("is_sev_ret")
    is_sev_sec_creator = g("is_sev_sec_creator")
    team_sev_n = g("team_sev_star_n")
    team_sev_usg = g("team_sev_star_usg")
    team_sev_abs = g("team_sev_star_abs")
    coach_ramp = g("coach_ramp_cons")
    coach_blow = g("coach_blowout_cons")
    coach_b2b = g("coach_b2b_cons")
    blowout_proxy = g("blowout_proxy")
    prior_touch = g("prior_touch_pm")
    prev_touch_delta = g("prev_touch_delta")
    prev_delta = g("prev_ret_min_delta")
    prev_usg_delta = g("prev_usg_delta")
    prior_min = g("prior_min")
    prior_usg = g("prior_usg")
    prior_starter = g("prior_starter_rate")
    rest_days = g("rest_days")
    b2b = g("b2b")
    team_pace = g("team_pace10")
    opp_pace = g("opp_pace10")
    prior_n = g("n_prior")

    df["prior_min_s"] = sgn_over * prior_min
    df["prior_usg_s"] = sgn_over * prior_usg
    df["prior_starter_s"] = sgn_over * prior_starter
    df["prior_n"] = prior_n
    df["team_pace10_s"] = sgn_over * (team_pace / 100.0)
    df["opp_pace10_s"] = sgn_over * (opp_pace / 100.0)
    df["rest_days_s"] = sgn_over * rest_days
    df["b2b_s"] = sgn_over * b2b
    posg = df["posg"].astype(str).to_numpy() if "posg" in df.columns else np.array(["F"] * len(df))
    df["is_guard"] = (posg == "G").astype(float)
    df["is_wing"] = (posg == "F").astype(float)
    df["is_big"] = (posg == "C").astype(float)

    lg_abs = np.log1p(np.maximum(abslen, 0.0))
    c_ramp = coach_ramp - 1.0
    c_blow = coach_blow - 1.0
    c_b2b = coach_b2b - 1.0
    df["sev_ret_under"] = sgn_under * is_sev_ret
    df["star_sev_ret_under"] = sgn_under * is_star_sev_ret
    df["star_sev_ret_g1_under"] = sgn_under * is_star_sev_ret * (gsr == 1).astype(float)
    df["star_sev_ret_g2_under"] = sgn_under * is_star_sev_ret * (gsr == 2).astype(float)
    df["star_sev_ret_g3_under"] = sgn_under * is_star_sev_ret * (gsr == 3).astype(float)
    df["star_sev_ret_x_abs_under"] = sgn_under * is_star_sev_ret * lg_abs
    df["star_sev_ret_x_gsr_under"] = sgn_under * is_star_sev_ret * gsr
    df["star_sev_ret_x_coach_ramp_under"] = sgn_under * is_star_sev_ret * c_ramp
    df["star_sev_ret_x_coach_blowout_under"] = sgn_under * is_star_sev_ret * c_blow
    df["star_sev_ret_x_coach_b2b_under"] = sgn_under * is_star_sev_ret * c_b2b
    df["star_sev_ret_x_blowout_under"] = sgn_under * is_star_sev_ret * blowout_proxy
    df["star_sev_ret_x_b2b_under"] = sgn_under * is_star_sev_ret * b2b
    df["sec_sev_over"] = sgn_over * is_sev_sec_creator
    df["sec_sev_x_gsr_over"] = sgn_over * is_sev_sec_creator * gsr
    df["sec_sev_x_abs_over"] = sgn_over * is_sev_sec_creator * lg_abs
    df["sec_sev_x_coach_ramp_over"] = sgn_over * is_sev_sec_creator * c_ramp
    df["sec_sev_x_coach_blowout_over"] = sgn_over * is_sev_sec_creator * c_blow
    df["sec_sev_x_coach_b2b_over"] = sgn_over * is_sev_sec_creator * c_b2b
    df["sec_sev_x_blowout_over"] = sgn_over * is_sev_sec_creator * blowout_proxy
    df["sec_sev_x_b2b_over"] = sgn_over * is_sev_sec_creator * b2b
    df["team_sev_star_n_s"] = sgn_over * team_sev_n
    df["team_sev_star_usg_s"] = sgn_over * team_sev_usg
    df["team_sev_star_abs_s"] = sgn_over * np.log1p(np.maximum(team_sev_abs, 0.0))
    df["coach_ramp_cons_s"] = c_ramp
    df["coach_blowout_cons_s"] = c_blow
    df["coach_b2b_cons_s"] = c_b2b
    # creative t2735u post-injury touch-rate & substitution-stint terms
    df["star_sev_prev_touch_delta_under"] = sgn_under * is_star_sev_ret * prev_touch_delta
    df["star_sev_x_prior_touch_under"] = sgn_under * is_star_sev_ret * prior_touch
    df["star_sev_x_prior_starter_under"] = sgn_under * is_star_sev_ret * prior_starter
    df["star_sev_prev_usg_delta_under"] = sgn_under * is_star_sev_ret * prev_usg_delta
    df["star_sev_g1_b2b_under"] = sgn_under * is_star_sev_ret * (gsr == 1).astype(float) * b2b
    df["star_sev_x_team_pace_under"] = sgn_under * is_star_sev_ret * (team_pace / 100.0)
    df["sec_sev_prev_touch_gain_over"] = sgn_over * is_sev_sec_creator * prev_touch_delta
    df["sec_sev_x_prior_touch_over"] = sgn_over * is_sev_sec_creator * prior_touch
    df["sec_sev_x_prior_usg_over"] = sgn_over * is_sev_sec_creator * prior_usg
    df["sec_sev_x_prior_starter_over"] = sgn_over * is_sev_sec_creator * prior_starter
    df["sec_sev_x_prev_min_delta_over"] = sgn_over * is_sev_sec_creator * (prev_delta / 10.0)
    df["sec_sev_x_team_ret_abs_over"] = sgn_over * is_sev_sec_creator * np.log1p(np.maximum(team_sev_abs, 0.0))

    for c in list(dict.fromkeys(BASE_FEATS + RAMP_EXTRA + CREATIVE_NEW)):
        if c not in df.columns:
            df[c] = 0.0
        df[c] = pd.to_numeric(df[c], errors="coerce").replace([np.inf, -np.inf], np.nan).fillna(0.0)
    for c in ["gsr", "abslen", "ret_flag", "is_star_ret", "is_sev_ret", "is_star_sev_ret",
              "is_bench_ret", "sec_creator", "is_sev_sec_creator", "star", "rot",
              "team_ret_star_n", "team_sev_star_n", "n_prior", "team_ret_star_usg",
              "team_ret_star_abs", "team_ret_star_max_gsr", "team_sev_star_usg",
              "team_sev_star_abs", "coach_ramp_cons", "coach_blowout_cons",
              "coach_b2b_cons", "blowout_proxy"]:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0.0)
    return df


# ------------------------------------------------------------------ historical panel
def load_hist_legs(feat_hist):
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
    for c in ["fair", "ask", "line", "hit"]:
        l[c] = pd.to_numeric(l[c], errors="coerce")
    l["y"] = l["hit"].astype(float)
    l = l[l["fair"].notna() & l["ask"].notna() & l["line"].notna() & l["y"].notna()]
    l = l[l["fair"].between(1e-4, 1 - 1e-4) & l["ask"].between(1e-4, 1 - 1e-4)]
    audit["fair_eq_ask_rate"] = float((l["fair"] - l["ask"]).abs().le(1e-9).mean())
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
    bb = b.drop_duplicates(["gid", "nn", "stat"])[["gid", "nn", "stat", "pid", "posg_pf", "line"]].copy()
    x = l.merge(bb, left_on=["gid", "nn", "market"], right_on=["gid", "nn", "stat"], how="left")
    audit["base_join_match_rate"] = float(x["pid"].notna().mean())
    audit["line_match_rate"] = float((pd.to_numeric(x["line_x"], errors="coerce") ==
                                      pd.to_numeric(x["line_y"], errors="coerce")).mean()) if "line_y" in x.columns else None
    x = x[x["pid"].notna()].copy()
    x = x.rename(columns={"entity": "player", "line_x": "line", "market": "market"})
    fcols = [c for c in feat_hist.columns if c not in ["season", "gid", "pid"]]
    feat2 = feat_hist[["gid", "pid"] + fcols].drop_duplicates(["gid", "pid"])
    x = x.merge(feat2, on=["gid", "pid"], how="left")
    x = x[x["n_prior"].notna() & (x["n_prior"] >= MIN_PRIOR_GAMES)].copy()
    x["date"] = x["date"].astype(str)
    x["season"] = x["season"].astype(str)
    x["p_B1"] = np.clip(x["fair"].to_numpy(float), 1e-4, 1 - 1e-4)
    x = prepare_side_features(x)
    x["is_hl"] = ((x["ask"] >= 0.35) & (x["ask"] <= 0.65)).astype(int)
    audit["featured_rows"] = int(len(x))
    audit["featured_by_season"] = {str(k): int(v) for k, v in x.groupby("season").size().items()}
    audit["featured_gid_unique"] = int(x["gid"].nunique())
    log(f"Hist legs: consensus_main rows={audit['nba_consensus_main_rows']:,}, "
        f"featured={len(x):,}, fair==ask ban rate={audit['fair_eq_ask_rate']:.6f}, "
        f"base join={audit['base_join_match_rate']:.4f}, by_season={audit['featured_by_season']}")
    return x, audit


def cell_masks(df, main_only=False):
    base = pd.Series(True, index=df.index)
    if main_only and "is_main" in df.columns:
        base = pd.to_numeric(df["is_main"], errors="coerce").fillna(0) == 1
    side_u = df["side"].astype(str).str.upper() if "side" in df.columns else pd.Series("", index=df.index)
    gsr = pd.to_numeric(df.get("gsr", 0), errors="coerce").fillna(0)
    is_star = pd.to_numeric(df.get("is_star_sev_ret", 0), errors="coerce").fillna(0) == 1
    is_sec = pd.to_numeric(df.get("is_sev_sec_creator", 0), errors="coerce").fillna(0) == 1
    sev_ret = pd.to_numeric(df.get("is_sev_ret", 0), errors="coerce").fillna(0) == 1
    masks = {
        "ALL_MAIN": base,
        "MAIN_35_65": base & (pd.to_numeric(df.get("ask", np.nan), errors="coerce").between(0.35, 0.65)),
        "SEV_RET_ALL": base & sev_ret,
        "SEV_STAR_RET_G1_3": base & is_star,
        "SEV_STAR_RET_NO": base & is_star & (side_u == "NO"),
        "SEV_STAR_RET_G1": base & is_star & (gsr == 1),
        "SEV_STAR_RET_G2_3": base & is_star & (gsr >= 2) & (gsr <= 3),
        "SEV_SEC_CREATOR_ALL": base & is_sec,
        "SEV_SEC_CREATOR_YES": base & is_sec & (side_u == "YES"),
        "SEV_RET_UNION": base & (is_star | is_sec),
    }
    return {k: v.to_numpy(bool) for k, v in masks.items()}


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


def run_hist_folds(hist):
    formal = []
    fold_out = {}
    seed_i = 0
    for fold in FOLDS:
        tr = hist[hist["season"].isin(fold["train"])].copy()
        te = hist[hist["season"] == fold["test"]].copy()
        overlap = len(set(tr["gid"]) & set(te["gid"]))
        chrono = bool(pd.to_datetime(tr["date"]).max() < pd.to_datetime(te["date"]).min())
        assert overlap == 0, f"gid overlap in {fold['name']}"
        te = te.copy()
        for mname in MODEL_ORDER:
            te["p_" + mname] = fit_predict_fold(tr, te, MODEL_FEATS[mname])
        fold_info = {
            "train_rows": int(len(tr)), "test_rows": int(len(te)),
            "train_seasons": fold["train"], "test_season": fold["test"],
            "gid_overlap": int(overlap), "chronology": chrono,
            "test_dates": [str(te["date"].min()), str(te["date"].max())],
            "train_dates": [str(tr["date"].min()), str(tr["date"].max())],
            "cells": {},
        }
        masks = cell_masks(te, main_only=False)
        for cell in HIST_CELLS:
            mask = masks.get(cell)
            if mask is None or int(mask.sum()) < MIN_CELL_N:
                fold_info["cells"][cell] = {"n": int(mask.sum()) if mask is not None else 0,
                                            "insufficient": True}
                continue
            sub = te[mask].copy()
            c_out = {"n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
                     "n_dates": int(sub["date"].nunique()),
                     "dates": [str(sub["date"].min()), str(sub["date"].max())],
                     "hit_rate": float(sub["y"].mean()),
                     "mean_ask": float(sub["ask"].mean())}
            for mname in MODEL_ORDER:
                pcol = "p_" + mname
                if not sub[pcol].notna().all():
                    continue
                seed_i += 1
                st = boot_improve(sub["y"].to_numpy(float), sub[pcol].to_numpy(float),
                                  sub["p_B1"].to_numpy(float),
                                  sub["gid"].astype(str).to_numpy(),
                                  sub["date"].astype(str).to_numpy(),
                                  seed=SEED + 1000 + seed_i, B=B_BOOT)
                c_out[mname] = st
                if mname in ("RAMP_LOGIT", "CREATIVE_LOGIT"):
                    for metric in ["d_brier", "d_ll"]:
                        formal.append({
                            "id": f"{fold['name']}|{cell}|{mname}|{metric}",
                            "family": "HIST_PROB", "fold": fold["name"], "cell": cell,
                            "model": mname, "metric": metric, "n": int(st["n"]),
                            "delta": st[metric],
                            "ci_gid": st["ci_gid"][metric],
                            "ci_date": st["ci_date"][metric],
                            "p_raw": st["p_cons"][metric],
                        })
            fold_info["cells"][cell] = c_out
        fold_out[fold["name"]] = fold_info
        log(f"Fold {fold['name']}: train={len(tr):,}, test={len(te):,}, overlap={overlap}, "
            f"chrono={chrono}, cells=" + ", ".join(
                f"{c}:{fold_info['cells'][c]['n']}" for c in HIST_CELLS))
    return fold_out, formal


def run_t2735u_hist(hist):
    formal = []
    out = {}
    seed_i = 0
    tr_all = hist
    for fold in FOLDS:
        tr = tr_all[tr_all["season"].isin(fold["train"])].copy()
        te = tr_all[tr_all["season"] == fold["test"]].copy()
        te_masks = cell_masks(te, main_only=False)
        cell_mask = te_masks["SEV_RET_UNION"]
        if int(cell_mask.sum()) < MIN_CELL_N:
            continue
        for cand in CREATIVE_NEW:
            p_all = np.full(len(te), np.nan)
            for stat in STATS:
                mtr = (tr["market"] == stat).to_numpy()
                mte = (te["market"] == stat).to_numpy()
                if mtr.sum() < 50 or mte.sum() == 0:
                    continue
                mdl = OffsetLogit(C=C_MODEL).fit(
                    tr.loc[mtr, [cand]].to_numpy(float),
                    tr.loc[mtr, "y"].to_numpy(float),
                    logit(np.clip(tr.loc[mtr, "p_B1"].to_numpy(float), 1e-4, 1 - 1e-4)))
                p_all[mte] = mdl.predict(
                    te.loc[mte, [cand]].to_numpy(float),
                    logit(np.clip(te.loc[mte, "p_B1"].to_numpy(float), 1e-4, 1 - 1e-4)))
            sub = te[cell_mask].copy()
            sub["p_cand"] = p_all[cell_mask]
            if len(sub) < MIN_CELL_N or not sub["p_cand"].notna().all():
                continue
            seed_i += 1
            st = boot_improve(sub["y"].to_numpy(float), sub["p_cand"].to_numpy(float),
                              sub["p_B1"].to_numpy(float),
                              sub["gid"].astype(str).to_numpy(),
                              sub["date"].astype(str).to_numpy(),
                              seed=SEED + 5000 + seed_i, B=B_BOOT)
            out[f"{fold['name']}|{cand}"] = {
                "n": int(st["n"]), "d_brier": st["d_brier"], "d_ll": st["d_ll"],
                "ci_gid_brier": st["ci_gid"]["d_brier"],
                "ci_date_brier": st["ci_date"]["d_brier"],
                "ci_gid_ll": st["ci_gid"]["d_ll"],
                "ci_date_ll": st["ci_date"]["d_ll"],
                "p_cons_brier": st["p_cons"]["d_brier"],
                "p_cons_ll": st["p_cons"]["d_ll"],
            }
            for metric in ["d_brier", "d_ll"]:
                formal.append({
                    "id": f"T2735U|{fold['name']}|{cand}|{metric}",
                    "family": "T2735U_HIST", "fold": fold["name"],
                    "cell": "SEV_RET_UNION", "model": cand, "metric": metric,
                    "n": int(st["n"]), "delta": st[metric],
                    "ci_gid": st["ci_gid"][metric],
                    "ci_date": st["ci_date"][metric],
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


def load_f3_panel(feat_raw, raw_map, raw_dup, res_map):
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
    nba_meta = dec_meta[(dec_meta["sport"] == "NBA") &
                        (dec_meta["series"].isin(PROP_SERIES))].copy()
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
    series_sql = ",".join(f"'{s}'" for s in PROP_SERIES)
    entry = con.sql(f"""
        WITH q AS (
            SELECT q.ticker, q.side, q.series, q.line, q.player, q.team, q.game_key,
                   q.snapshot_ts_utc, q.game_start_utc, q.minutes_to_tip,
                   q.bid, q.ask, q.yes_bid, q.yes_ask, q.no_bid, q.no_ask, q.injury_status, res.y,
                   ROW_NUMBER() OVER (PARTITION BY q.ticker, q.side
                       ORDER BY abs(q.minutes_to_tip - 60), CAST(q.snapshot_ts_utc AS TIMESTAMPTZ)) rn
            FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q JOIN res USING(ticker)
            WHERE q.sport = 'NBA' AND q.series IN ({series_sql})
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
    entry["is_alt_floor"] = ((entry["line"] < entry["main_line"]) & (entry["side_l"] == "yes") &
                             (entry["ask"] >= 0.75) & (entry["ask"] <= 0.89)).astype(int)
    entry["is_hl"] = entry["ask"].between(0.35, 0.65).astype(int)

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
        if int(br.get("played", 0)) != 1:
            n_dnp += 1
            continue
        rec = dict(
            gid=str(br["gid"]), pid=str(br["pid"]), date=str(r.date), season="2026-27",
            player=str(r.player), market=str(r.market), series=str(r.series),
            team=norm_team(br["team"]), opp=norm_team(br["opp"]), posg=str(br["posg"]),
            line=float(r.line), ask=float(r.ask), bid=float(r.bid), y=float(r.y_side),
            side=str(r.side_l), ticker=str(r.ticker), gid_k=str(r.game_key),
            main_line=float(r.main_line), is_main=int(r.is_main),
            is_alt_floor=int(r.is_alt_floor), is_hl=int(r.is_hl),
            p_market_mid=float((r.bid + r.ask) / 2.0),
            minutes_to_tip=float(r.minutes_to_tip),
            injury_status=str(r.injury_status),
        )
        recs.append(rec)
    base = pd.DataFrame(recs)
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
        "settled_valid_tickers_dec": int(valid_dec["ticker"].nunique()) if len(valid_dec) else 0,
        "nba_prop_tickers_dec": int(nba_meta["ticker"].nunique()) if len(nba_meta) else 0,
        "nba_prop_dates_dec": int(nba_meta["date"].nunique()) if len(nba_meta) else 0,
        "entry_ticker_sides": int(len(entry)),
        "entry_tickers": int(entry["ticker"].nunique()) if len(entry) else 0,
        "line_pair_rows": int(len(entry)),
        "row_dates": int(entry["date"].nunique()) if len(entry) else 0,
        "main_line_sides": int(entry["is_main"].sum()) if len(entry) else 0,
        "hl_35_65_all_sides": int(entry["is_hl"].sum()) if len(entry) else 0,
        "hl_35_65_main_sides": int(((entry["is_main"] == 1) & (entry["is_hl"] == 1)).sum()) if len(entry) else 0,
        "matched_box_raw": 0, "unmatched_box": int(n_unmatched), "dnp_excluded": int(n_dnp),
        "featured_rows": 0, "featured_dates": 0, "featured_games": 0,
        "featured_main_hl": 0, "featured_star_ret_rows": 0, "featured_bench_ret_rows": 0,
        "forward_dec_all_legs": fwd_all_legs, "forward_dec_all_dates": fwd_all_dates,
        "forward_dec_nba_legs": fwd_nba_legs, "forward_dec_nba_dates": fwd_nba_dates,
        "translated_main_fair_rows_used": 0, "nov28_29_excluded": 1,
    }
    if len(base) == 0:
        log("F3 panel: no matched rows")
        return base, cov
    fcols = [c for c in feat_raw.columns if c not in ["season", "gid", "pid", "team", "opp", "posg", "date_et", "name", "nn"]]
    feat2 = feat_raw[["gid", "pid"] + fcols].drop_duplicates(["gid", "pid"])
    base = base.merge(feat2, on=["gid", "pid"], how="left")
    cov["matched_box_raw"] = int(len(base))
    base = base[base["n_prior"].notna() & (base["n_prior"] >= MIN_PRIOR_GAMES)].copy()
    base["posg"] = base["posg"].map(pos_group)
    base["posg"] = base["posg"].where(base["posg"].isin(["G", "F", "C"]), "F")
    base = prepare_side_features(base)
    base["p_B1"] = np.clip(pd.to_numeric(base["p_market_mid"], errors="coerce"), 1e-4, 1 - 1e-4)
    cov["featured_rows"] = int(len(base))
    cov["featured_dates"] = int(base["date"].nunique()) if len(base) else 0
    cov["featured_games"] = int(base["gid"].nunique()) if len(base) else 0
    cov["featured_main_hl"] = int(((base["is_main"] == 1) & (base["is_hl"] == 1)).sum())
    cov["featured_star_ret_rows"] = int((base["is_star_sev_ret"] == 1).sum())
    cov["featured_bench_ret_rows"] = int((base["is_sev_sec_creator"] == 1).sum())
    log(f"F3 panel: entry_sides={len(entry):,}, matched={cov['matched_box_raw']:,}, "
        f"featured={len(base):,}, dates={cov['featured_dates']}, games={cov['featured_games']}, "
        f"unmatched={n_unmatched}, dnp={n_dnp}, star_ret_rows={cov['featured_star_ret_rows']}, "
        f"bench_ret_rows={cov['featured_bench_ret_rows']}")
    return base, cov


def train_final_models(hist):
    models = {}
    for mname in ["RAMP_LOGIT", "CREATIVE_LOGIT"]:
        feats = MODEL_FEATS[mname]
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


def eval_f3(f3):
    out = {"cells": {}}
    formal = []
    masks = cell_masks(f3, main_only=True)
    seed_i = 0
    for cell in F3_CELLS:
        mask = masks.get(cell)
        if mask is None:
            continue
        sub = f3[mask].copy()
        c_out = {"n": int(len(sub))}
        if len(sub) == 0:
            c_out["insufficient"] = True
            out["cells"][cell] = c_out
            continue
        c_out.update({
            "n_games": int(sub["gid_k"].nunique()), "n_dates": int(sub["date"].nunique()),
            "n_tickers": int(sub["ticker"].nunique()),
            "dates": [str(sub["date"].min()), str(sub["date"].max())],
            "hit_rate": float(sub["y"].mean()), "mean_ask": float(sub["ask"].mean()),
            "mean_p_model": float(sub["p_CREATIVE_LOGIT"].mean()) if sub["p_CREATIVE_LOGIT"].notna().any() else None,
        })
        sub["cost"] = sub["ask"] + taker_fee(sub["ask"].to_numpy(float))
        sub["profit"] = sub["y"] - sub["cost"]
        for mname in ["RAMP_LOGIT", "CREATIVE_LOGIT"]:
            pcol = "p_" + mname
            if not sub[pcol].notna().all():
                continue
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
                s2 = sub[sub["p_CREATIVE_LOGIT"] > sub["cost"]].copy()
            if len(s2) == 0:
                c_out[arm] = {"n": 0, "insufficient": True}
                continue
            seed_i += 1
            roi = boot_roi(s2["profit"].to_numpy(float), s2["cost"].to_numpy(float),
                           s2["gid_k"].astype(str).to_numpy(),
                           s2["date"].astype(str).to_numpy(),
                           seed=SEED + 2000 + seed_i, B=B_BOOT)
            roi["hit_rate"] = float(s2["y"].mean())
            roi["mean_ask"] = float(s2["ask"].mean())
            roi["n_games"] = int(s2["gid_k"].nunique())
            roi["n_dates"] = int(s2["date"].nunique())
            c_out[arm] = roi
            if len(s2) >= MIN_ROI_N:
                formal.append({
                    "id": f"F3|{cell}|{arm}|roi", "family": "F3_ROI", "fold": "F3",
                    "cell": cell, "model": "CREATIVE_LOGIT", "metric": "roi",
                    "n": int(len(s2)), "delta": roi["roi"],
                    "ci_gid": roi["ci_gid"], "ci_date": roi["ci_date"],
                    "p_raw": roi["p_le0_cons"], "n_dates": int(roi["n_dates"]),
                })
        out["cells"][cell] = c_out
    out["main_base_n"] = int((pd.to_numeric(f3["is_main"], errors="coerce").fillna(0) == 1).sum())
    out["primary_f3_panel"] = f3[pd.to_numeric(f3["is_main"], errors="coerce").fillna(0) == 1].copy()
    log(f"F3 eval: main_base={out['main_base_n']:,}, cells=" + ", ".join(
        f"{c}:{out['cells'].get(c,{}).get('n',0)}" for c in F3_CELLS))
    return out, formal


def run_shadow_maker(f3, feat_raw, raw_map, raw_dup):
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
    if len(sh) == 0:
        return {"shadow_cache_rows": 0, "returns": {}, "insufficient": True}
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
        if int(br.get("played", 0)) != 1:
            n_dnp += 1
            continue
        rec = r._asdict()
        rec["gid_box"] = str(br["gid"])
        rec["pid"] = str(br["pid"])
        rec["posg"] = str(br["posg"])
        rec["team"] = norm_team(br["team"])
        rec["opp"] = norm_team(br["opp"])
        rec["date"] = str(r.slate_date)
        recs.append(rec)
    base = pd.DataFrame(recs)
    if len(base) == 0:
        return {"shadow_cache_rows": int(len(sh)), "shadow_nba_rows": 0,
                "unmatched_box": int(n_unm), "dnp_excluded": int(n_dnp),
                "shadow_dates": dates, "cells": {}, "formal": []}
    fcols = [c for c in feat_raw.columns if c not in ["season", "gid", "pid", "team", "opp", "posg", "date_et", "name", "nn"]]
    feat2 = feat_raw[["gid", "pid"] + fcols].drop_duplicates(["gid", "pid"])
    base = base.merge(feat2, left_on=["gid_box", "pid"], right_on=["gid", "pid"],
                      how="left", suffixes=("", "_f"))
    base = base[base["n_prior"].notna() & (base["n_prior"] >= MIN_PRIOR_GAMES)].copy()
    base["posg"] = base["posg"].map(pos_group)
    base["posg"] = base["posg"].where(base["posg"].isin(["G", "F", "C"]), "F")
    base["side"] = base["side_l"]
    base = prepare_side_features(base)
    tmap = f3.drop_duplicates("ticker")[["ticker", "is_main", "is_alt_floor", "main_line"]].copy()
    base = base.merge(tmap, on="ticker", how="left")
    base["is_main"] = _colnum(base, "is_main").astype(int)
    base["is_alt_flag"] = _colnum(base, "is_alt_floor").astype(int)
    cells = {}
    main_base = (base["is_main"] == 1)
    cells["SH_SEV_STAR_RET"] = (pd.to_numeric(base["is_star_sev_ret"], errors="coerce").fillna(0) == 1)
    cells["SH_SEV_STAR_RET_NO"] = cells["SH_SEV_STAR_RET"] & (base["side_l"] == "no")
    cells["SH_SEV_SEC_CREATOR"] = (pd.to_numeric(base["is_sev_sec_creator"], errors="coerce").fillna(0) == 1)
    cells["SH_SEV_SEC_CREATOR_YES"] = cells["SH_SEV_SEC_CREATOR"] & (base["side_l"] == "yes")
    cells["SH_SEV_RET_ALL"] = (pd.to_numeric(base["is_sev_ret"], errors="coerce").fillna(0) == 1)
    cells["SH_SEV_RET_UNION"] = cells["SH_SEV_STAR_RET"] | cells["SH_SEV_SEC_CREATOR"]
    cells["SH_MAIN_ALL"] = main_base
    cells["SH_MAIN_35_65"] = main_base & base["ask"].between(0.35, 0.65)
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
                st = MS.cell_stats(sub, lim, fill, B=B_BOOT, seed=SEED + 3000 + seed_i,
                                   include_date=True)
            except Exception as e:
                co[tag] = {"error": str(e)}
                continue
            if st is None:
                continue
            pt = st["point"]
            co[tag] = {
                "point": {kk: pt.get(kk) for kk in [
                    "n", "n_fill", "fill_rate", "y_all", "y_fill", "y_unfilled",
                    "adverse_vs_all", "adverse_vs_unfilled", "mean_ask",
                    "realized_minus_ask", "tail_bust_rate", "roi_fill_ceil",
                    "roi_fill_ceil_07", "roi_fill_exact", "roi_fill_fee0",
                    "roi_uncond_ceil", "close_price", "edge_cents_fill",
                    "n_games", "n_dates"]},
                "ci_gid": {kk: st.get("ci_gid", {}).get(kk) for kk in
                           ["roi_fill_ceil", "adverse_vs_all", "y_fill", "fill_rate"]},
                "ci_date": {kk: st.get("ci_date", {}).get(kk) for kk in
                            ["roi_fill_ceil", "adverse_vs_all", "y_fill", "fill_rate"]},
                "p_roi_gid": st.get("ci_gid", {}).get("p_roi_fill_pos"),
                "p_roi_date": st.get("ci_date", {}).get("p_roi_fill_pos"),
            }
            if tag == "bid" and pt.get("n_fill", 0) >= MIN_ROI_N and name in (
                    "SH_SEV_STAR_RET", "SH_SEV_SEC_CREATOR", "SH_SEV_RET_UNION"):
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
    log(f"Shadow maker: NBA rows={len(base):,}, dates={len(dates)} ({dates[0] if dates else '-'}.."
        f"{dates[-1] if dates else '-'}), unmatched={n_unm}, dnp={n_dnp}")
    return {"shadow_cache_rows": int(len(sh)), "shadow_nba_rows": int(len(base)),
            "unmatched_box": int(n_unm), "dnp_excluded": int(n_dnp),
            "shadow_dates": dates, "cells": out_cells, "formal": formal}


def run_empirical(feat_hist):
    f = feat_hist[feat_hist["n_prior"] >= MIN_PRIOR_GAMES].copy()
    f["gid"] = f["gid"].astype(str)
    f["date"] = f["date_et"].astype(str)
    metrics = {
        "min": ("min_actual", "prior_min"),
        "pts": ("pts_actual", "prior_pts_mean"),
        "reb": ("reb_actual", "prior_reb_mean"),
        "ast": ("ast_actual", "prior_ast_mean"),
        "usg": ("usg_actual", "prior_usg"),
    }
    comps = {}
    seed_i = 0
    for mname, (act_col, base_col) in metrics.items():
        y = pd.to_numeric(f[act_col], errors="coerce").to_numpy(float) - \
            pd.to_numeric(f[base_col], errors="coerce").to_numpy(float)
        star_ret = (pd.to_numeric(f["is_star_sev_ret"], errors="coerce").fillna(0) == 1).to_numpy()
        star_norm = ((pd.to_numeric(f["star"], errors="coerce").fillna(0) == 1) &
                     (pd.to_numeric(f["is_sev_ret"], errors="coerce").fillna(0) == 0)).to_numpy()
        bench_ret = (pd.to_numeric(f["is_sev_sec_creator"], errors="coerce").fillna(0) == 1).to_numpy()
        bench_norm = ((pd.to_numeric(f["sec_creator"], errors="coerce").fillna(0) == 1) &
                      (pd.to_numeric(f["is_sev_sec_creator"], errors="coerce").fillna(0) == 0)).to_numpy()
        for cname, hi, lo in [("star_sev_ret_vs_star_normal", star_ret, star_norm),
                              ("star_sev_g1_vs_star_normal",
                               star_ret & (pd.to_numeric(f["gsr"], errors="coerce").fillna(0) == 1).to_numpy(),
                               star_norm),
                              ("star_sev_g2_3_vs_star_normal",
                               star_ret & (pd.to_numeric(f["gsr"], errors="coerce").fillna(0) >= 2).to_numpy(),
                               star_norm),
                              ("sec_sev_vs_sec_normal", bench_ret, bench_norm)]:
            seed_i += 1
            st = boot_group_diff(y, hi, lo, f["gid"].to_numpy(), f["date"].to_numpy(),
                                 seed=SEED + 700 + seed_i, B=B_BOOT)
            comps[f"{cname}|{mname}"] = st
    log(f"Empirical box coupling: rows={len(f):,}, comparisons={len(comps)}")
    return {"n_rows": int(len(f)), "comparisons": comps}


# ------------------------------------------------------------------ frozen eval
def run_frozen_eval(primary_rows):
    fsum = {"preds_rows": 0, "variant": None}
    blind_summary = None
    try:
        if primary_rows is None or len(primary_rows) < 50:
            return fsum, blind_summary
        z = primary_rows.copy()
        z = z[z["p_CREATIVE_LOGIT"].notna()].copy()
        if len(z) < 50:
            return fsum, blind_summary
        pdf = pd.DataFrame({
            "outcome": pd.to_numeric(z["y"], errors="coerce").astype(int).to_numpy(),
            "p_market": pd.to_numeric(z["p_B1"], errors="coerce").to_numpy(float),
            "p_model": pd.to_numeric(z["p_CREATIVE_LOGIT"], errors="coerce").clip(1e-6, 1 - 1e-6).to_numpy(float),
            "date": z["date"].astype(str).to_numpy(),
            "gid": z["gid_k"].astype(str).to_numpy(),
            "split": "F3_WF_OOS",
        })
        fsum["preds_rows"] = int(len(pdf))
        pdf.to_csv(TMP_PREDS, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(TMP_PREDS),
               "--study-id", STUDY, "--variant-id", "FBQ551_PRIMARY_F3_OOS",
               "--family", STEM, "--status", "discard", "--liquidity", "taker",
               "--fee-series", "standard", "--stake", "contract", "--no-log",
               "--out", str(TMP_EVAL)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if os.path.exists(TMP_EVAL):
            raw = json.load(open(TMP_EVAL))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "hit_rate", "brier", "log_loss", "brier_model", "brier_market",
                    "brier_skill_vs_market"]
            fsum["variant"] = "FBQ551_PRIMARY_F3_OOS"
            fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: fsum["metrics"].get(k) for k in
                       ["n", "hit_rate", "brier_model", "brier_market", "log_loss"]
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(TMP_CLAIM, "w"))
            bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(TMP_PREDS),
                    "--claimed", str(TMP_CLAIM), "--tol", "0.01", "--min-n", "50",
                    "--liquidity", "taker", "--fee-series", "standard",
                    "--stake", "contract", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-600:],
                    "stderr": br.stderr[-300:], "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-600:],
                      "stderr": br.stderr[-300:]}
            if isinstance(bj, dict):
                blind_summary = {k: bj.get(k) for k in
                                 ["result", "tol", "n_recomputed", "split",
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


# ------------------------------------------------------------------ gates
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

    def prob_pass(fold, cell, metric, model):
        r = by_id.get(f"{fold}|{cell}|{model}|{metric}")
        if r is None:
            return False
        ci_g = r.get("ci_gid") or [None, None]
        ci_d = r.get("ci_date") or [None, None]
        return bool(r.get("delta") is not None and r["delta"] > 0 and
                    ci_g[0] is not None and ci_g[0] > 0 and
                    ci_d[0] is not None and ci_d[0] > 0 and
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

    deploy_cells = []
    deploy_pairs = []
    edge_cells = []
    cell_detail = {}
    for cell in HIST_CELLS:
        ok_by_model = {}
        for model in ["RAMP_LOGIT", "CREATIVE_LOGIT"]:
            ok_f1_b = prob_pass("F1", cell, "d_brier", model)
            ok_f1_l = prob_pass("F1", cell, "d_ll", model)
            ok_f2_b = prob_pass("F2", cell, "d_brier", model)
            ok_f2_l = prob_pass("F2", cell, "d_ll", model)
            ok = ok_f1_b and ok_f1_l and ok_f2_b and ok_f2_l
            ok_by_model[model] = {"F1_d_brier": ok_f1_b, "F1_d_ll": ok_f1_l,
                                  "F2_d_brier": ok_f2_b, "F2_d_ll": ok_f2_l,
                                  "prob_pass": ok}
            if ok:
                deploy_pairs.append({"cell": cell, "model": model})
                if cell not in deploy_cells:
                    deploy_cells.append(cell)
        ok_prob_any = any(ok_by_model[m]["prob_pass"] for m in ok_by_model)
        ok_f3 = f3_roi_pass(cell) if cov_gate else False
        if ok_prob_any and ok_f3:
            edge_cells.append(cell)
        cell_detail[cell] = {"models": ok_by_model, "prob_pass_any": ok_prob_any,
                             "F3_roi_pass": ok_f3}
    EDGE = bool(len(edge_cells) > 0 and cov_gate)
    maker_reduction_cells = []
    for k, c in (shadow.get("cells") or {}).items():
        if len(c) == 0 or c.get("insufficient"):
            continue
        for tag in ["bid", "bid1c"]:
            cc = c.get(tag) or {}
            pt = cc.get("point") or {}
            if pt.get("n_dates", 0) >= 15 and pt.get("adverse_vs_all") is not None:
                pass  # shadow cache covers <15 ET dates -> no maker reduction claim
    deployable_fix = bool(len(deploy_cells) > 0 or len(maker_reduction_cells) > 0)
    t2735_rank = []
    for cand in CREATIVE_NEW:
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
                if not (r.get("delta") is not None and r["delta"] > 0 and
                        ci_g[0] is not None and ci_g[0] > 0 and
                        ci_d[0] is not None and ci_d[0] > 0 and
                        r.get("q_bh") is not None and r["q_bh"] <= 0.05):
                    ok = False
                if metric == "d_brier" and r.get("delta") is not None:
                    ds.append(r["delta"])
        t2735_rank.append({"candidate": cand, "pass_both_folds_all_metrics": bool(ok),
                           "mean_d_brier": float(np.mean(ds)) if ds else None})
    t2735_rank.sort(key=lambda x: -(x["mean_d_brier"] if x["mean_d_brier"] is not None else -9e9))
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if deployable_fix else "NO EDGE")
    return {
        "coverage_gate": cov_gate, "EDGE": EDGE, "DEPLOYABLE_FIX": deployable_fix,
        "verdict": verdict, "deploy_cells": deploy_cells, "deploy_pairs": deploy_pairs,
        "edge_cells": edge_cells, "cell_detail": cell_detail,
        "t2735_rank": t2735_rank, "maker_reduction_cells": maker_reduction_cells,
        "n_formal_tests": int(len(all_formal)),
        "bh_le_005": int(sum(1 for r in all_formal if (r.get("q_bh") or 1) <= 0.05)),
        "holm_le_005": int(sum(1 for r in all_formal if (r.get("q_holm") or 1) <= 0.05)),
    }


def write_report(results, verdict):
    cov = results["coverage"]
    ha = results["historical_audit"]
    emp = results["empirical_box"]
    L = []
    A = L.append
    A("# FBQ-576: NBA Severe-Absence (>=10g) Return x Coach-Proxy Ramp-Conservatism x Blowout/B2B -> Star Minutes-Cap NO & Secondary-Creator Usage Retention")
    A(f"Generated: {results['generated_at']} | Seed: {results['seed']} | B={results['bootstrap_B']} | Verdict: **{verdict}**")
    A("")
    A("## Objective & Hypothesis")
    A("- Branching FBQ-551 (whose >=5g absence filter mixed minor/rest absences with major injuries, star return minutes delta only -0.64 min NS): restrict strictly to severe absences (>=10 team-game gap), conditioned on coach-proxy historical return-ramp conservatism (franchise team is the coach proxy; no coach-id field exists locally) and blowout-proxy / B2B contexts, to isolate a real minutes-restriction shock strictly over logit(B1_market_close).")
    A("- Star NO hypothesis: returning severe-absence star PTS/REB/AST NO sides are underpriced by the market close; Secondary-creator YES hypothesis: rotation non-star secondary creators (prior usage share>=0.10 or prior ast mean>=2.5) on teams with a returning severe-absence star are underpriced on YES. Counter-hypothesis: regime effects are already priced in real-vig close / real Kalshi ask and do not survive clustered uncertainty, exact ceil fees, and multiplicity control; NO EDGE.")
    A("")
    A("## Data & Fixed Split")
    A(f"- Historical F1/F2 real-vig `consensus_main` ONLY: total legs={ha['total_rows']:,}; banned translated_main_fair rows={ha['nba_translated_main_fair_banned']:,}; consensus_main rows={ha['nba_consensus_main_rows']:,}; fair==ask rate={fmt(ha['fair_eq_ask_rate'],6)}; featured legs={ha['featured_rows']:,}; by_season={ha['featured_by_season']}; base join match={fmt(ha['base_join_match_rate'],4)}; line match={fmt(ha['line_match_rate'],4)}; alt_dist nonzero={ha['alt_dist_nonzero']}.")
    A(f"- F3 Dec-2026 real Kalshi (`quote_time_log` + `results.jsonl`): quote files={cov['quote_files']}, quote rows={cov['quote_total_rows']:,}; Dec ET settled dates={cov['settled_et_dates_dec']}, valid settled ticker-sides={cov['settled_valid_ticker_sides_dec']:,}; NBA prop tickers={cov['nba_prop_tickers_dec']:,} across {cov['nba_prop_dates_dec']} ET dates; entry ticker-sides={cov['entry_ticker_sides']:,}; main-line sides={cov['main_line_sides']:,}; matched box={cov['matched_box_raw']:,}; DNP excluded={cov['dnp_excluded']}; unmatched={cov['unmatched_box']}; featured OOS rows={cov['featured_rows']:,} over {cov['featured_dates']} ET dates and {cov['featured_games']} games; featured severe star-return rows={cov['featured_star_ret_rows']}, severe sec-creator rows={cov['featured_bench_ret_rows']}.")
    A(f"- Forward-leg coverage audit: Dec-2026 all-sport legs={cov['forward_dec_all_legs']:,} over {cov['forward_dec_all_dates']} ET dates; NBA legs={cov['forward_dec_nba_legs']:,} over {cov['forward_dec_nba_dates']} ET dates; multi-date gate (15+ dates, 23k+ valid sides)={results['gates']['coverage_gate']}.")
    A("- Fixed walk-forward split: F1 2023-24 -> 2024-25; F2 2023-24..2024-25 -> 2025-26; F3 Dec-2026 zero-refit models trained on 2023-24..2025-26 real-vig consensus_main. Zero gid overlap; strict chronology; Nov 28-29 excluded; ET slate_date joins everywhere (UTC->America/New_York).")
    A("- Causal box features: strictly prior box games only. Role/baseline uses the player's last 10 prior appearances from full causal prior team-game history (so a severe >=10-game absence still recovers the pre-absence role): rotation = >=5 appearances and median min>=12; star = rotation and (median min>=24 or prior usage share>=0.13); secondary creator = rotation non-star with prior usage share>=0.10 or prior ast mean>=2.5. Severe return ramp gsr in {1,2,3} after entering gap >=10 team games; absence length carried across the ramp; team severe-returning-star aggregates and secondary-creator flag (rotation non-star secondary creator teammate of a returning severe-absence star).")
    A("- Coach-proxy conservatism (franchise team; no coach-id locally, consistent with FBQ-363/436/476): strictly causal expanding team-game mean of rotation-player minute ratio (realized/prior mean) in (a) severe-return ramp games (k=20), (b) prior realized-blowout games (k=50), (c) B2B games (k=50), shrunk to league mean. Blowout proxy = causal |prior-10-game team point-diff - opponent point-diff|/10; no same-game outcome is a feature.")
    A("")
    A("## Empirical Box Coupling (Strictly Prior-Causal Return Regime vs Realized Box Outcomes)")
    ce = emp["comparisons"]
    A("| Comparison | Metric | n_high | n_low | Mean delta high | Mean delta low | Delta | CI_gid | CI_date | p_cons |")
    A("|---|---|---:|---:|---:|---:|---:|---|---|---:|")
    for cname in ["star_sev_ret_vs_star_normal", "star_sev_g1_vs_star_normal",
                  "star_sev_g2_3_vs_star_normal", "sec_sev_vs_sec_normal"]:
        for met in ["min", "pts", "reb", "ast", "usg"]:
            st = ce.get(f"{cname}|{met}")
            if st is None:
                continue
            A(f"| {cname} | {met} | {st['n_high']} | {st['n_low']} | {fmt(st['mean_high_delta'])} | {fmt(st['mean_low_delta'])} | {fmt(st['delta'])} | {fmt_ci(st['ci_gid'])} | {fmt_ci(st['ci_date'])} | {fmt(st['p_cons'])} |")
    A("")
    A("## F1/F2 OOS Probability Results vs B1_market_close (real-vig consensus_main; positive dBrier/dL = improvement; primary CREATIVE_LOGIT, with RAMP_LOGIT in JSON)")
    A("| Fold | Cell | n | B1 Brier | Model Brier | dBrier | CI_gid dBrier | CI_date dBrier | dLL | CI_gid dLL | q_BH | q_Holm |")
    A("|---|---|---:|---:|---:|---:|---|---|---:|---|---:|---:|")
    byid = {r["id"]: r for r in results["formal_tests"]}
    for fold in ["F1", "F2"]:
        fo = results["historical_folds"][fold]
        for cell in HIST_CELLS:
            c = fo["cells"].get(cell, {})
            if not c or c.get("insufficient"):
                continue
            st = c.get("CREATIVE_LOGIT") or {}
            if not st:
                continue
            r_b = byid.get(f"{fold}|{cell}|CREATIVE_LOGIT|d_brier", {})
            A(f"| {fold} | {cell} | {st['n']} | {fmt(st['brier_market'])} | {fmt(st['brier_model'])} | {fmt(st['d_brier'])} | {fmt_ci(st['ci_gid']['d_brier'])} | {fmt_ci(st['ci_date']['d_brier'])} | {fmt(st['d_ll'])} | {fmt_ci(st['ci_gid']['d_ll'])} | {fmt(r_b.get('q_bh'),4)} | {fmt(r_b.get('q_holm'),4)} |")
    A("")
    A("## t2735u Creative Candidate Walk-Forward Tests (univariate offset logit on SEV_RET_UNION; positive dBrier = beats B1)")
    for t in results["gates"]["t2735_rank"]:
        A(f"- {t['candidate']}: mean_dBrier={fmt(t['mean_d_brier'],5)}, pass_both_folds_all_metrics={t['pass_both_folds_all_metrics']}")
    A("")
    A("## F3 Dec-2026 Real Kalshi Results (real asks, exact ceil taker fees, DNP excluded, B=2000 gid/ET-date clustered)")
    A("| Cell | n | dates | hit | mean ask | Brier mid | Brier Model | dBrier | ROI all | CI_gid | CI_date | q_BH | Edge n | Edge ROI | Edge CI_gid |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---|")
    for cell in F3_CELLS:
        c = results["f3"]["cells"].get(cell, {})
        if len(c) == 0 or c.get("insufficient"):
            continue
        ra = c.get("ROI_ALL") or {}
        re = c.get("ROI_EDGE") or {}
        rb = byid.get(f"F3|{cell}|ROI_ALL|roi", {})
        diag = c.get("diag_CREATIVE_LOGIT") or {}
        db = (diag.get('brier_model', 0) - diag.get('brier_market_mid', 0)) if diag else None
        A(f"| {cell} | {c['n']} | {c['n_dates']} | {fmt(c['hit_rate'],3)} | {fmt(c['mean_ask'],3)} | {fmt(diag.get('brier_market_mid'))} | {fmt(diag.get('brier_model'))} | {fmt(db)} | {pct(ra.get('roi'))} | {pct_ci(ra.get('ci_gid'))} | {pct_ci(ra.get('ci_date'))} | {fmt(rb.get('q_bh'),4)} | {re.get('n', 0) if not re.get('insufficient') else 0} | {pct(re.get('roi')) if re and not re.get('insufficient') else '-'} | {pct_ci(re.get('ci_gid')) if re and not re.get('insufficient') else '-'} |")
    A("")
    A("## Guardrail-3 Shadow Maker Simulation (shadow_sim.parquet, strict min ask <= L pre-tip, B=2000; diagnostic only: 10 ET dates <15, no maker-ROI EDGE claim)")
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
    A(f"- Coverage gate={g['coverage_gate']}; EDGE cells={g['edge_cells']}; DEPLOYABLE_FIX cells={g['deploy_cells']}; deploy_pairs={g['deploy_pairs']}; maker reduction cells={g['maker_reduction_cells']}.")
    for cell, d in g["cell_detail"].items():
        A(f"  - {cell}: prob_pass_any={d['prob_pass_any']} models={ {m: v['prob_pass'] for m, v in d['models'].items()} } F3_ROI_pass={d['F3_roi_pass']}.")
    A(f"- **Verdict: {verdict}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}).")
    A("")
    A("## Limitations")
    A("- Historical absence/return flags are derived from prior box participation (player missing from team box games), not official pre-tip injury timestamps; feature is strictly prior to the target game, and the panel conditions on player participation (DNP excluded in F3; historical legs all played). Public injury reports exist only from late Nov 2026; quote-time injury_status is stored as diagnostic only and not a model feature.")
    A("- Historical F1/F2 ask is real-vig sportsbook consensus, not executable Kalshi ask; F3 ROI uses real Kalshi asks with exact ceil taker fees. Historical real-vig main-line feeds have no alt lines (alt_dist nonzero=0).")
    A("- No coach-id field exists in any local NBA table; franchise team is the coach proxy (documented, consistent with FBQ-363/436/476). Coach-proxy conservatism is a team-level expanding time-series estimator, not an official coach-firing split.")
    A("- Star/rotation/secondary-creator role definitions (player's last 10 prior appearances in full causal prior team-game history; rotation median min>=12; star median min>=24 or usage>=0.13; secondary creator prior usage>=0.10 or prior ast mean>=2.5) are fixed pre-tip and causal. F3 Dec-2026 severe-absence (>=10g) return cells are tiny because early-season long absences barely have time to end by late December; any insufficient cell is underpowered.")
    A("- Absence length is a proxy for injury severity; no official minutes-cap label is available historically. Previous-return-game minutes/touch delta is strictly prior for gsr>=2 and 0 for gsr=1. Touch-rate is box-derived (fga+0.44*fta+tov+ast)/min; no local player-level PBP touch feed exists.")
    A("- Shadow maker cache covers 10 ET dates (<15), so maker simulation is diagnostic only and cannot satisfy the 15-date F3 maker gate.")
    A("")
    A("## Artifacts and Compliance")
    A(f"- Artifacts: `{STEM}.py`, `{STEM}.json`, `{STEM}.md`; 5-line summary appended to `MASTER_FINDINGS.md`.")
    A("- Inputs read-only derived files: research/freebuff_runs/fs_nba_base.parquet, research/freebuff_runs/fs_parlay_legs.parquet, research/freebuff_runs/fs_parlay_forward_legs.parquet, data/nba_factors/player_features.pkl, data/nba_factors/team_games.pkl, research/forward_tracker/results.jsonl, research/freebuff_runs/fbq404_work/shadow_sim.parquet, research/freebuff_runs/maker_fill_simulator.py; quote_time_log parquet logs and raw 2026-27 box JSON files. No SQLite database was opened; shadow_sim.parquet cache used.")
    fe = results.get("frozen_evaluator") or {}
    bl = results.get("blind_recompute") or {}
    A(f"- Frozen evaluator on primary F3 OOS main-line panel: n={fe.get('preds_rows',0)}, brier_model={fmt((fe.get('metrics') or {}).get('brier_model'))}, brier_market={fmt((fe.get('metrics') or {}).get('brier_market'))}, log_loss={fmt((fe.get('metrics') or {}).get('log_loss'))}, brier_skill_vs_market={fmt((fe.get('metrics') or {}).get('brier_skill_vs_market'))}; blind_recompute={bl.get('result','-')} (n_recomputed={bl.get('n_recomputed','-')}).")
    A("- `translated_main_fair` rows used=0; ET slate_date joins; Nov 28-29 excluded; DNP excluded; frozen_evaluator+blind_recompute run on primary F3 OOS predictions and temp prediction files deleted; no live wiring, bets, APIs, secrets, DB writes, git commit/push.")
    return "\n".join(L) + "\n"


def append_master(results, verdict):
    marker = "## FBQ-576 verified summary"
    sh = results["shadow_maker"]
    g = results["gates"]
    cov = results["coverage"]
    ha = results["historical_audit"]

    def cell_summary(fold, cell, model="CREATIVE_LOGIT"):
        st = (results["historical_folds"][fold]["cells"].get(cell) or {}).get(model) or {}
        if not st:
            return "n=0 dBrier=- dL=-"
        return f"n={st.get('n',0)} dBrier={fmt(st.get('d_brier'))} dL={fmt(st.get('d_ll'))}"

    f3_star = results["f3"]["cells"].get("SEV_STAR_RET_G1_3", {})
    f3_bench = results["f3"]["cells"].get("SEV_SEC_CREATOR_YES", {})
    sr = f3_star.get("ROI_ALL") or {}
    br = f3_bench.get("ROI_ALL") or {}
    sh_cell = ((sh.get("cells") or {}).get("SH_SEV_STAR_RET") or {}).get("bid") or {}
    sh_pt = sh_cell.get("point") or {}
    s1 = (f"1. **Verdict: {verdict}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); NBA severe-absence (>=10g) return x coach-proxy ramp-conservatism x blowout/B2B -> star PTS/REB/AST NO & secondary-creator YES; coverage gate={g['coverage_gate']} (F3 Dec-2026 settled ET dates={cov['settled_et_dates_dec']}, valid settled ticker-sides={cov['settled_valid_ticker_sides_dec']:,}, F3 featured OOS rows={cov['featured_rows']:,} over {cov['featured_dates']} ET dates, severe star-return rows={cov['featured_star_ret_rows']}, severe sec-creator rows={cov['featured_bench_ret_rows']}, DNP excluded={cov['dnp_excluded']}); formal tests={g['n_formal_tests']}, BH<=0.05={g['bh_le_005']}, Holm<=0.05={g['holm_le_005']}, B=2000 gid/ET-date clustered.")
    s2 = (f"2. **Empirical box coupling:** player-games={results['empirical_box']['n_rows']:,}; severe star return vs star normal minutes delta={fmt((results['empirical_box']['comparisons'].get('star_sev_ret_vs_star_normal|min') or {}).get('delta'))} CI_gid={fmt_ci((results['empirical_box']['comparisons'].get('star_sev_ret_vs_star_normal|min') or {}).get('ci_gid'))}; severe star return usg delta={fmt((results['empirical_box']['comparisons'].get('star_sev_ret_vs_star_normal|usg') or {}).get('delta'))}; severe secondary-creator minutes delta={fmt((results['empirical_box']['comparisons'].get('sec_sev_vs_sec_normal|min') or {}).get('delta'))}.")
    s3 = (f"3. **F1/F2 OOS vs B1_market_close (real-vig consensus_main only, translated_main_fair used=0, zero gid overlap):** F1 SEV_STAR_RET_G1_3 {cell_summary('F1','SEV_STAR_RET_G1_3')}; F2 SEV_STAR_RET_G1_3 {cell_summary('F2','SEV_STAR_RET_G1_3')}; F1 SEV_SEC_CREATOR_YES {cell_summary('F1','SEV_SEC_CREATOR_YES')}; F2 SEV_SEC_CREATOR_YES {cell_summary('F2','SEV_SEC_CREATOR_YES')}; primary model CREATIVE_LOGIT; passing deploy pairs={g['deploy_pairs']}.")
    s4 = (f"4. **F3 Dec-2026 real Kalshi + maker sim:** SEV_STAR_RET_G1_3 n={f3_star.get('n',0)} over {f3_star.get('n_dates',0)} ET dates, hit={fmt(f3_star.get('hit_rate'),3)}, ROI_all={pct(sr.get('roi'))} CI_gid={pct_ci(sr.get('ci_gid'))}; SEV_SEC_CREATOR_YES n={f3_bench.get('n',0)} over {f3_bench.get('n_dates',0)} ET dates, hit={fmt(f3_bench.get('hit_rate'),3)}, ROI_all={pct(br.get('roi'))} CI_gid={pct_ci(br.get('ci_gid'))}; shadow maker rows={sh.get('shadow_cache_rows',0):,} NBA={sh.get('shadow_nba_rows',0):,} dates={len(sh.get('shadow_dates',[]))}, SH_SEV_STAR_RET bid AS={fmt(sh_pt.get('adverse_vs_all'))} ROI_fill={pct(sh_pt.get('roi_fill_ceil'))} (diagnostic <15 dates).")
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
    pg_hist, tg_hist = load_hist_box()
    pg_raw, tg_raw, raw_map, raw_dup = parse_raw_boxes()
    pg_all = pd.concat([pg_hist, pg_raw], ignore_index=True)
    tg_all = pd.concat([tg_hist, tg_raw], ignore_index=True)
    feat_all = build_box_features(pg_all, tg_all)
    feat_hist = feat_all[feat_all["season"] != "2026-27"].copy()
    feat_raw = feat_all[feat_all["season"] == "2026-27"].copy()
    hist, hist_audit = load_hist_legs(feat_hist)
    hist_folds, hist_formal = run_hist_folds(hist)
    t2735_out, t2735_formal = run_t2735u_hist(hist)
    f3, cov = load_f3_panel(feat_raw, raw_map, raw_dup, res_map)
    if len(f3) > 0:
        models = train_final_models(hist)
        f3 = predict_panel(f3, models)
        f3_out, f3_formal = eval_f3(f3)
    else:
        f3_out, f3_formal = {"cells": {}, "main_base_n": 0, "primary_f3_panel": None}, []
    shadow = run_shadow_maker(f3, feat_raw, raw_map, raw_dup) if len(f3) > 0 else {
        "shadow_cache_rows": 0, "shadow_nba_rows": 0, "shadow_dates": [], "cells": {}, "formal": []}
    maker_formal = shadow.pop("formal", [])
    emp = run_empirical(feat_hist)

    all_formal = hist_formal + t2735_formal + f3_formal + maker_formal
    finalize_formal(all_formal)
    gates = compute_gates(hist_formal, t2735_formal, f3_formal, maker_formal,
                          cov, f3_out, shadow, {})
    primary_panel = f3_out.pop("primary_f3_panel", None)
    fe, blind = run_frozen_eval(primary_panel)

    results = {
        "study": STUDY,
        "title": "NBA Severe-Absence (>=10g) Return x Coach-Proxy Ramp-Conservatism x Blowout/B2B -> Star Minutes-Cap NO & Secondary-Creator Usage Retention",
        "generated_at": datetime.now(ZoneInfo("UTC")).isoformat(),
        "seed": SEED, "bootstrap_B": B_BOOT, "verdict": gates["verdict"],
        "coverage": cov, "historical_audit": hist_audit,
        "results_counts": res_counts, "historical_folds": hist_folds,
        "t2735u": {"cells": t2735_out}, "f3": {"cells": f3_out.get("cells", {}),
                                               "main_base_n": f3_out.get("main_base_n", 0)},
        "shadow_maker": shadow, "empirical_box": emp,
        "formal_tests": all_formal, "gates": gates,
        "frozen_evaluator": fe, "blind_recompute": blind,
        "config": {"min_cell_n": MIN_CELL_N, "min_roi_n": MIN_ROI_N,
                   "min_prior_games": MIN_PRIOR_GAMES, "C_model": C_MODEL,
                   "abs_min": ABS_MIN, "rot_med_min": ROT_MED_MIN,
                   "star_med_min": STAR_MED_MIN, "star_med_usg": STAR_MED_USG,
                   "spread_max": SPREAD_MAX, "taker_fee": TAKER, "maker_fee": MAKER},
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
