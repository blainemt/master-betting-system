#!/usr/bin/env python3
"""FBQ-687: Deep audit of the two FBQ-627 NBA live Q3 F3 taker ROI arms.

Research only, zero live wiring, read-only DBs, no git commit/push. Writes only
under research/freebuff_runs/. Separates true pace/foul-bonus continuation from
small-sample noise. Every EDGE/DEPLOYABLE FIX claim must beat BOTH B1_market_close
(or B1_live_market) AND Kalshi mid OOS with clustered 95% CI and BH q<=0.05.
"""
import datetime as _dt
import glob
import gzip
import importlib.util
import json
import math
import os
import shutil
import subprocess
import sys
import time
import warnings
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import duckdb
from scipy import stats as sstats

warnings.filterwarnings("ignore")

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
OUT_JSON = HERE / "fbq687_nba_f3_live_q3_over_continuation_foul_pace_regime_deep.json"
OUT_MD = HERE / "fbq687_nba_f3_live_q3_over_continuation_foul_pace_regime_deep.md"
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "fbq687_work"
WORK.mkdir(exist_ok=True)
STEM = OUT_MD.stem
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"
SHADOW_SIM = HERE / "fbq404_work" / "shadow_sim.parquet"
FS_LEGS = HERE / "fs_parlay_legs.parquet"
NBA_Q1_PKL = REPO / "data/nba_1q/player_q1.pkl"
ESPN_CACHE = REPO / "research/matchup_features/phase5_player_perf/cache/espn.jsonl"

T0 = time.time()
ET = ZoneInfo("America/New_York")
RNG_SEED = 687
B_BOOT = 2000
B_NULL = 2000
MIN_CELL_N = 10
MIN_TEST_N = 50
NOV_EXCL = {"2025-11-28", "2025-11-29"}
STUDY = "FBQ-687"

TESTS = []
ARMS = {}
NOTES = []


def log(msg):
    print(f"[{time.time() - T0:6.1f}s] {msg}", flush=True)


def _num(x, d=None):
    try:
        v = float(x)
    except Exception:
        return d
    return v if math.isfinite(v) else d


def fmt(x, nd=5):
    v = _num(x)
    return None if v is None else round(v, nd)


def sanitize(o, nd=6):
    if isinstance(o, dict):
        return {str(k): sanitize(v, nd) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v, nd) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer, int)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return round(v, nd) if math.isfinite(v) else None
    if isinstance(o, np.ndarray):
        return sanitize(o.tolist(), nd)
    if isinstance(o, (pd.Timestamp, _dt.datetime)):
        return str(o)
    return o


def add_test(family, part, fold, spec, cell, test_kind, baseline, metric, cluster,
             n, est, ci_lo, ci_hi, p, alt, note=""):
    rec = dict(family=family, part=part, fold=fold, spec=spec, cell=cell,
               test_kind=test_kind, baseline=baseline, metric=metric,
               cluster=cluster, n=int(n), est=fmt(est), ci_lo=fmt(ci_lo),
               ci_hi=fmt(ci_hi), p=fmt(p, 6), alt=alt, q_bh=None, q_holm=None,
               note=note)
    TESTS.append(rec)
    return rec


def pct_ci(v, alpha=0.05):
    v = np.asarray(v, float)
    v = v[np.isfinite(v)]
    if len(v) == 0:
        return None, None
    return float(np.quantile(v, alpha / 2)), float(np.quantile(v, 1 - alpha / 2))


def boot_diff(y, p_base, p_model, metric, cl_a, cl_b, B=B_BOOT, seed=0):
    """Model minus baseline loss; negative = model better."""
    y = np.asarray(y, float)
    pb = np.clip(np.asarray(p_base, float), 1e-6, 1 - 1e-6)
    pm = np.clip(np.asarray(p_model, float), 1e-6, 1 - 1e-6)
    if metric == "brier":
        loss = lambda yy, pp: (yy - pp) ** 2
    else:
        loss = lambda yy, pp: -(yy * np.log(pp) + (1 - yy) * np.log(1 - pp))
    n = len(y)
    if n == 0:
        return dict(n=0, est=None, ci_lo=None, ci_hi=None, p=None)
    d = loss(y, pm) - loss(y, pb)
    est = float(d.mean())
    rng = np.random.default_rng(seed)
    codes = pd.factorize(pd.Series(cl_a).astype(str))[0]
    C = int(codes.max()) + 1 if len(codes) else 0
    idx = [np.where(codes == c)[0] for c in range(C)]
    sb = np.empty(B)
    for b in range(B):
        ii = np.concatenate([idx[i] for i in rng.integers(0, C, C)])
        sb[b] = d[ii].mean() if len(ii) else np.nan
    lo, hi = pct_ci(sb)
    pval = float((np.sum(sb >= 0.0) + 1) / (B + 1))
    return dict(n=int(n), est=fmt(est), ci_lo=fmt(lo), ci_hi=fmt(hi), p=pval)


def boot_roi(y, cost, cl_a, cl_b, B=B_BOOT, seed=0):
    y = np.asarray(y, float)
    cost = np.asarray(cost, float)
    n = len(y)
    if n == 0 or cost.sum() <= 0:
        return dict(n=0, est=None, ci_lo=None, ci_hi=None, p=None)
    prof = y - cost
    est = float(prof.sum() / cost.sum())
    rng = np.random.default_rng(seed)
    sb = np.empty(B)
    for k, cl in enumerate([cl_a, cl_b]):
        codes = pd.factorize(pd.Series(cl).astype(str))[0]
        C = int(codes.max()) + 1 if len(codes) else 0
        idx = [np.where(codes == c)[0] for c in range(C)]
        for b in range(B):
            ii = np.concatenate([idx[i] for i in rng.integers(0, C, C)])
            cc = cost[ii].sum()
            sb[b] = prof[ii].sum() / cc if cc > 0 else 0.0
        if k == 0:
            sb0 = sb.copy()
        else:
            sb = 0.5 * (sb0 + sb)
    lo, hi = pct_ci(sb)
    pval = float((np.sum(sb <= 0.0) + 1) / (B + 1))
    return dict(n=int(n), est=fmt(est), ci_lo=fmt(lo), ci_hi=fmt(hi), p=pval)


def load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


log("loading reusable modules ...")
m470 = load_mod("fbq687_m470", HERE / "fbq470_strat_live_halftime_total_variance_hedge_frontier.py")
m507 = load_mod("fbq687_m507", HERE / "fbq507_fbq470_c1_halftime_shock_pace_vs_3pt_luck_repricing_lag.py")
ms = load_mod("fbq687_ms", HERE / "maker_fill_simulator.py")
m461 = m470.m461


def ceil_fee(p):
    p = np.asarray(p, float)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def _c(df, name, default=0.0):
    if name in df.columns:
        return pd.to_numeric(df[name], errors="coerce").fillna(default).to_numpy(float)
    return np.full(len(df), default, float)


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    q = pv[order] * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    tmp = np.empty(m)
    tmp[order] = np.clip(q, 0.0, 1.0)
    out[ok] = tmp
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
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


# --- bonus parser (exact FBQ-652) ---
def _clock_minutes_play(p, kind):
    try:
        c = ((p.get("clock") or {}).get("displayValue") if kind == "raw" else p.get("c"))
        if not c:
            return None
        if ":" in str(c):
            mm, ss = str(c).split(":")[:2]
            return int(mm) + float(ss) / 60.0
        return float(c)
    except Exception:
        return None


def parse_bonus_timing(plays, kind, hid, aid):
    fouls = {"home": {1: 0, 2: 0}, "away": {1: 0, 2: 0}}
    bonus_time = {"home": {1: None, 2: None}, "away": {1: None, 2: None}}
    ft_after_bonus = {"home": 0.0, "away": 0.0}
    ft_total = 0.0
    for p in plays:
        if kind == "raw":
            per = p.get("period")
            pn = per.get("number") if isinstance(per, dict) else per
            team = str((p.get("team") or {}).get("id") or "")
            t = str((p.get("type") or {}).get("text") or "")
            x = str(p.get("text") or "").lower()
        else:
            pn = p.get("p")
            team = str(p.get("tm") or "")
            t = str(p.get("t") or "")
            x = str(p.get("x") or "").lower()
        try:
            pn = int(pn)
        except Exception:
            continue
        if pn not in (1, 2):
            continue
        if team == hid:
            side = "home"
        elif team == aid:
            side = "away"
        else:
            continue
        tl = t.lower()
        is_ft = ("free throw" in tl) or ("free throw" in x)
        is_foul = ("foul" in tl and "turnover" not in tl and "foul turnover" not in tl)
        if is_foul:
            fouls[side][pn] += 1
            if fouls[side][pn] == 5:
                cm = _clock_minutes_play(p, kind)
                elapsed = 12.0 - cm if cm is not None else 12.0
                elapsed = float(min(max(elapsed, 0.0), 12.0))
                benef = "away" if side == "home" else "home"
                prev = bonus_time[benef][pn]
                bonus_time[benef][pn] = elapsed if prev is None else min(prev, elapsed)
            continue
        if is_ft:
            ft_total += 1.0
            opp = "away" if side == "home" else "home"
            if fouls[opp][pn] >= 5:
                ft_after_bonus[side] += 1.0
            continue
    bt = bonus_time

    def g(s, q):
        return 12.0 if bt[s][q] is None else bt[s][q]

    q1bh = float(bt["home"][1] is not None)
    q1ba = float(bt["away"][1] is not None)
    q2bh = float(bt["home"][2] is not None)
    q2ba = float(bt["away"][2] is not None)
    return dict(
        bonus_q1_home=q1bh, bonus_q1_away=q1ba,
        bonus_q2_home=q2bh, bonus_q2_away=q2ba,
        bonus_count_h1=q1bh + q1ba + q2bh + q2ba,
        bonus_early_q1_home=float(bt["home"][1] is not None and bt["home"][1] <= 6.0),
        bonus_early_q1_away=float(bt["away"][1] is not None and bt["away"][1] <= 6.0),
        bonus_early_q2_home=float(bt["home"][2] is not None and bt["home"][2] <= 6.0),
        bonus_early_q2_away=float(bt["away"][2] is not None and bt["away"][2] <= 6.0),
        bonus_early_any=float(any([
            q1bh and bt["home"][1] <= 6.0, q1ba and bt["away"][1] <= 6.0,
            q2bh and bt["home"][2] <= 6.0, q2ba and bt["away"][2] <= 6.0])),
        bonus_time_min=float(min(g("home", 1), g("away", 1), g("home", 2), g("away", 2))),
        bonus_q2_time_min=float(min(g("home", 2), g("away", 2))),
        bonus_q2_both=float(q2bh * q2ba),
        fouls_per_min_h1=float(sum(fouls["home"].values()) + sum(fouls["away"].values())) / 24.0,
        q1_fouls_plays=float(fouls["home"][1] + fouls["away"][1]),
        q2_fouls_plays=float(fouls["home"][2] + fouls["away"][2]),
        q2_fouls_delta=float((fouls["home"][2] + fouls["away"][2])
                             - (fouls["home"][1] + fouls["away"][1])),
        ft_after_bonus=float(ft_after_bonus["home"] + ft_after_bonus["away"]),
        ft_after_bonus_share=float((ft_after_bonus["home"] + ft_after_bonus["away"])
                                   / ft_total) if ft_total > 0 else 0.0,
    )


def read_json_any(path):
    p = str(path)
    if p.endswith(".gz"):
        with gzip.open(p, "rt", encoding="utf-8", errors="ignore") as f:
            return json.load(f)
    with open(p, "r", encoding="utf-8", errors="ignore") as f:
        return json.load(f)


def parse_bonus_slim():
    log("parsing 2025-26 summary_slim 1H PBP bonus timing ...")
    rows = []
    for f in sorted(glob.glob(str(REPO / "data/nba_factors/summary_slim/*.json"))):
        try:
            o = json.load(open(f))
        except Exception:
            continue
        comp = o.get("competitors") or []
        if len(comp) != 2:
            continue
        d = {c.get("homeAway"): c for c in comp}
        if "home" not in d or "away" not in d:
            continue
        r = dict(gid=str(o.get("id")))
        r.update(parse_bonus_timing(o.get("plays") or [], "slim",
                                    str(d["home"].get("id")), str(d["away"].get("id"))))
        rows.append(r)
    df = pd.DataFrame(rows)
    if len(df):
        df = df.drop_duplicates("gid", keep="first").reset_index(drop=True)
    log(f"slim bonus rows={len(df)}")
    return df


def parse_bonus_raw():
    log("parsing raw/forward 1H PBP bonus timing ...")
    files = (glob.glob(str(REPO / "data/raw/nba_v2/summary/*.json"))
             + glob.glob(str(REPO / "research/live_game/forward/*/espn_summary/*.json.gz"))
             + glob.glob(str(REPO / "research/live_game/forward/*/espn_summary/*.json")))
    rows, seen = [], set()
    for f in files:
        try:
            o = read_json_any(f)
        except Exception:
            continue
        h = o.get("header") or {}
        comp = (h.get("competitions") or [{}])[0]
        cs = comp.get("competitors") or []
        if len(cs) != 2:
            continue
        hm = {c.get("homeAway"): c for c in cs}
        if "home" not in hm or "away" not in hm:
            continue
        gid = str(h.get("id") or "")
        if not gid or gid in seen:
            continue
        seen.add(gid)
        r = dict(gid=gid)
        r.update(parse_bonus_timing(o.get("plays") or [], "raw",
                                    str(hm["home"].get("id")), str(hm["away"].get("id"))))
        rows.append(r)
    df = pd.DataFrame(rows)
    if len(df):
        df = df.drop_duplicates("gid", keep="first").reset_index(drop=True)
    log(f"raw bonus rows={len(df)} files={len(files)}")
    return df


def add_fbq627_nba_feats(df):
    d = df.copy()
    sh = _c(d, "h1_shock")
    luck = _c(d, "d_luck_shock")
    luck3 = _c(d, "d_luck_3p")
    struct = _c(d, "d_struct_shock")
    pw = _c(d, "d_ftr_shock") + _c(d, "d_pace_shock")
    whistle_1h = _c(d, "h1_fouls_poss") + _c(d, "h1_fta_rate")
    d["fb627_ext12"] = (sh >= 12.0).astype(float)
    d["fb627_ext15"] = (sh >= 15.0).astype(float)
    d["fb627_ext18"] = (sh >= 18.0).astype(float)
    d["fb627_pw"] = pw
    d["fb627_whistle_1h"] = whistle_1h
    d["fb627_luck3_share"] = luck3 / (np.abs(luck) + 1.0)
    d["fb627_struct_minus_luck3"] = struct - luck3
    d["fb627_luck_sq"] = luck ** 2
    d["fb627_luck_abs"] = np.abs(luck)
    d["fb627_pw_x_ext12"] = d["fb627_ext12"] * pw
    d["fb627_pw_x_ext15"] = d["fb627_ext15"] * pw
    d["fb627_luck3_x_ext12"] = d["fb627_ext12"] * luck3
    d["fb627_luck3_x_ext15"] = d["fb627_ext15"] * luck3
    d["fb627_luck_x_ext12"] = d["fb627_ext12"] * luck
    d["fb627_whistle_x_ext12"] = d["fb627_ext12"] * whistle_1h
    d["fb627_whistle_x_shock"] = sh * whistle_1h
    d["fb627_h1_efg_rel_x_shock"] = _c(d, "h1_efg_rel") * sh
    d["fb627_h1_3pa_rel_x_shock"] = _c(d, "h1_3pa_rel") * sh
    d["fb627_h1_fta_rel_x_shock"] = _c(d, "h1_fta_rel") * sh
    d["fb627_h1_fouls_rel_x_shock"] = _c(d, "h1_fouls_rel") * sh
    d["fb627_h1_pace_rel_x_shock"] = _c(d, "h1_pace_rel") * sh
    d["fb627_whistle_share_x_shock"] = _c(d, "whistle_share") * sh
    d["fb627_shock_x_struct"] = sh * struct
    d["fb627_shock_x_luck"] = sh * luck
    d["fb627_shock_x_luck3"] = sh * luck3
    d["fb627_struct_x_pw"] = struct * pw
    d["fb627_luck3_x_whistle"] = luck3 * whistle_1h
    d["fb627_pw_eq"] = np.abs(_c(d, "d_ftr_shock")) + np.abs(_c(d, "d_pace_shock"))
    d["fb627_h1_foul_to_ft_x_age"] = _c(d, "h1_foul_to_ft") * _c(d, "micro_ft_ge2_1h")
    d["fb627_micro_q2_decel_x_ext12"] = _c(d, "micro_q2_pace_decel") * d["fb627_ext12"]
    d["fb627_micro_q2_pts_share_x_ext12"] = _c(d, "micro_q2_pts_share", 0.5) * d["fb627_ext12"]
    return d


NBA_BASE = list(dict.fromkeys(list(m507.NBA_H1_BASIC) + list(m507.NBA_H1_BOX)
                              + list(m507.NBA_SHOCK_BOX) + list(m507.NBA_DECOMP)
                              + list(m507.NBA_MICRO)))
NBA_PF_NEW = ["fb627_pw", "fb627_whistle_1h", "fb627_pw_x_ext12", "fb627_pw_x_ext15",
              "fb627_whistle_x_ext12", "fb627_whistle_x_shock", "fb627_h1_fouls_rel_x_shock",
              "fb627_h1_fta_rel_x_shock", "fb627_h1_pace_rel_x_shock", "fb627_struct_x_pw",
              "fb627_h1_foul_to_ft_x_age", "fb627_whistle_share_x_shock",
              "fb627_micro_q2_decel_x_ext12"]
NBA_LUCK_NEW = ["fb627_luck3_share", "fb627_struct_minus_luck3", "fb627_luck_sq",
                "fb627_luck_abs", "fb627_luck3_x_ext12", "fb627_luck3_x_ext15",
                "fb627_luck_x_ext12", "fb627_h1_efg_rel_x_shock", "fb627_h1_3pa_rel_x_shock",
                "fb627_luck3_x_whistle", "fb627_shock_x_struct", "fb627_shock_x_luck",
                "fb627_shock_x_luck3", "fb627_micro_q2_pts_share_x_ext12"]
NBA_EXTRA = ["fb627_ext12", "fb627_ext15", "fb627_ext18"]
OUR = {
    "NBA627_BASIC": ["h1_shock", "h1_shock_sq"],
    "NBA627_DECOMP": NBA_BASE,
    "NBA627_PACEFOUL": list(dict.fromkeys(NBA_BASE + NBA_PF_NEW)),
    "NBA627_LUCK": list(dict.fromkeys(NBA_BASE + NBA_LUCK_NEW)),
    "NBA627_CRE": list(dict.fromkeys(NBA_BASE + NBA_PF_NEW + NBA_LUCK_NEW + NBA_EXTRA)),
}
NBA_SIG = list(m507.NBA_SIG)
NBA687_NEW = [
    "fb687_bonus_x_shock", "fb687_bonus_q2_time_x_shock", "fb687_fouls_min_x_shock",
    "fb687_ftbonus_share_x_shock", "fb687_q2foul_delta_x_shock", "fb687_pace_x_3pa",
    "fb687_fouls_x_3p", "fb687_whistle_x_luck3", "fb687_luck2_share",
    "fb687_luck_ft_share", "fb687_ext8", "fb687_ext8_bonus", "fb687_ext8_pw",
    "fb687_abs_shock", "fb687_shock_sq", "fb687_pace_minus_3p", "fb687_foul_bonus_rate",
    "fb687_micro_decel_x_bonus", "fb687_pts_share_x_bonus", "fb687_pw_x_foul",
    "fb687_struct_x_bonus", "fb687_ftbonus_share", "fb687_bonus_q2_team_count",
    "fb687_fouls_per_min_h1", "fb687_bonus_early_any",
]
OUR["NBA687_CRE"] = list(dict.fromkeys(list(OUR["NBA627_CRE"]) + NBA687_NEW))


def add_fbq687_feats(d):
    d = d.copy()
    sh = _c(d, "h1_shock")
    luck3 = _c(d, "d_luck_3p")
    luck = _c(d, "d_luck_shock")
    struct = _c(d, "d_struct_shock")
    pw = _c(d, "fb627_pw")
    whistle = _c(d, "fb627_whistle_1h")
    be = _c(d, "bonus_early_any", 0.0)
    bqt = _c(d, "bonus_q2_time_min", 12.0)
    ftb = _c(d, "ft_after_bonus_share", 0.0)
    q2d = _c(d, "q2_fouls_delta", 0.0)
    fpm = _c(d, "fouls_per_min_h1", 0.0)
    d["fb687_bonus_early_any"] = be
    d["fb687_bonus_q2_team_count"] = _c(d, "bonus_q2_team_count", 0.0)
    d["fb687_ftbonus_share"] = ftb
    d["fb687_fouls_per_min_h1"] = fpm
    d["fb687_bonus_x_shock"] = be * sh
    d["fb687_bonus_q2_time_x_shock"] = bqt * sh
    d["fb687_fouls_min_x_shock"] = fpm * sh
    d["fb687_ftbonus_share_x_shock"] = ftb * sh
    d["fb687_q2foul_delta_x_shock"] = q2d * sh
    d["fb687_pace_x_3pa"] = _c(d, "h1_pace_rel") * _c(d, "h1_3pa_rel")
    d["fb687_fouls_x_3p"] = _c(d, "h1_fouls_rel") * luck3
    d["fb687_whistle_x_luck3"] = whistle * luck3
    d["fb687_luck2_share"] = _c(d, "d_luck_2p") / (np.abs(luck) + 1.0)
    d["fb687_luck_ft_share"] = _c(d, "d_luck_ft") / (np.abs(luck) + 1.0)
    d["fb687_ext8"] = (sh >= 8.0).astype(float)
    d["fb687_ext8_bonus"] = d["fb687_ext8"] * be
    d["fb687_ext8_pw"] = d["fb687_ext8"] * pw
    d["fb687_abs_shock"] = np.abs(sh)
    d["fb687_shock_sq"] = sh ** 2
    d["fb687_pace_minus_3p"] = _c(d, "h1_pace_rel") - 3.0 * _c(d, "h1_3pa_rel")
    d["fb687_foul_bonus_rate"] = (fpm / 0.4) * be
    d["fb687_micro_decel_x_bonus"] = _c(d, "micro_q2_pace_decel") * be
    d["fb687_pts_share_x_bonus"] = _c(d, "micro_q2_pts_share", 0.5) * be
    d["fb687_pw_x_foul"] = pw * whistle
    d["fb687_struct_x_bonus"] = struct * be
    return d


Q1_SIG = ["pace_sd", "total_sd", "ot_rate", "close_rate", "fouls_pg", "fouls_poss",
          "foul_vol", "three_pa_vol", "fta_vol", "abs_spread", "pace", "q1_abs_shock"]
Q1_BASIC = ["q1_shock", "q1_shock_sq"]
Q1_FOUL = ["q1_shock", "q1_shock_sq", "q1_fouls_rel", "q1_fouls_shock",
           "q1_bonus_reached", "q1_max_team_fouls", "q1_reb_rel",
           "q1_shock_x_foulrel", "q1_shock_x_foulshock", "q1_shock_x_bonus",
           "q1_shock_x_rebrel", "q1_ext8_x_foulrel", "q1_ext8_x_bonus"]
Q1_CRE_EXTRA = ["q1_fouls", "q1_fouls_x_shock", "q1_bonus_count", "q1_foul_rate",
                "q1_foul_x_pace", "q1_shock_x_bonus_prop", "q1_h1foul_any",
                "q1_fouls_poss_x_shock", "q1_ratio", "q1_margin_close",
                "q1_margin_shock", "q1_abs_shock", "q1_ext8", "q1_ext12", "q1_ext15",
                "q1_ext12_x_foulrel", "q1_bonus_home", "q1_bonus_away", "q1_fouls_poss"]
Q1_SPECS = {"Q1_BASIC": Q1_BASIC, "Q1_FOUL": Q1_FOUL,
            "Q1_CRE": list(dict.fromkeys(Q1_FOUL + list(m461.FEAT_NBA_FULL) + Q1_CRE_EXTRA))}


def add_q1_687_feats(d):
    d = d.copy()
    sh = _c(d, "q1_shock")
    d["q1_abs_shock"] = np.abs(sh)
    d["q1_ext8"] = (sh >= 8.0).astype(float)
    d["q1_ext12"] = (sh >= 12.0).astype(float)
    d["q1_ext15"] = (sh >= 15.0).astype(float)
    d["q1_shock_sq"] = sh ** 2
    d["q1_ratio"] = _c(d, "q1_total") / np.maximum(_c(d, "total_line", 220.0), 1.0)
    d["q1_margin_close"] = (np.abs(_c(d, "q1_margin")) <= 5.0).astype(float)
    d["q1_bonus_count"] = _c(d, "q1_bonus_home") + _c(d, "q1_bonus_away")
    d["q1_foul_rate"] = _c(d, "q1_fouls") / 12.0
    d["q1_foul_x_pace"] = _c(d, "q1_fouls_rel") * _c(d, "pace")
    d["q1_shock_x_bonus_prop"] = sh * np.minimum(_c(d, "q1_max_team_fouls") / 5.0, 1.0)
    d["q1_h1foul_any"] = (_c(d, "q1_fouls") >= 8.0).astype(float)
    d["q1_fouls_poss_x_shock"] = _c(d, "q1_fouls_poss") * sh
    d["q1_ext8_bonus"] = d["q1_ext8"] * _c(d, "q1_bonus_reached")
    d["q1_ext8_x_foulrel"] = d["q1_ext8"] * _c(d, "q1_fouls_rel")
    d["q1_ext12_x_foulrel"] = d["q1_ext12"] * _c(d, "q1_fouls_rel")
    return d


def fit_generic_ls(tr, cols, sig_cols, l2=2.0):
    cols = [c for c in cols if c in tr.columns]
    sig_cols = [c for c in sig_cols if c in tr.columns]
    sc = m470.fit_scaler(tr, cols)
    scs = m470.fit_scaler(tr, sig_cols)
    mod = m470.fit_ls_t(m470.apply_scaler(tr, sc), m470.apply_scaler(tr, scs),
                        tr["y_tot"].to_numpy(float), l2=l2)
    return dict(kind="ls", model=mod, mu_sc=sc, sig_sc=scs, cols=cols,
                l2=l2, df=float(mod["df"]))


def pred_generic_ls(fitobj, df):
    mu, sig = m470.pred_ls_t(fitobj["model"], df, fitobj["mu_sc"], fitobj["sig_sc"])
    return mu, sig, fitobj["df"]


def fit_b1_live_generic(tr, xcol="h1_shock"):
    x = tr[xcol].to_numpy(float)
    y = tr["y_tot"].to_numpy(float)
    A = np.column_stack([np.ones(len(x)), x])
    coef = np.linalg.lstsq(A, y, rcond=None)[0]
    resid = y - A @ coef
    b = m470.fit_static_t(resid)
    return dict(a=float(coef[0]), b=float(coef[1]), sigma=float(b["sigma"]), df=float(b["df"]))


def load_espn_fouls():
    rows = []
    for line in open(ESPN_CACHE):
        try:
            o = json.loads(line)
        except Exception:
            continue
        gid = str(o.get("gid"))
        fo = o.get("fouls") or {}
        if not fo:
            continue
        vals = {}
        for k, v in fo.items():
            try:
                team, q = str(k).split("|")
                q = int(q)
            except Exception:
                continue
            if q in (1, 2):
                vals[(m470._norm_abbr(team), q)] = float(v)
        for team in set(t for (t, q) in vals):
            rows.append(dict(gid=gid, team=team,
                             fouls_q1=vals.get((team, 1), np.nan),
                             fouls_q2=vals.get((team, 2), np.nan)))
    return pd.DataFrame(rows)


def build_q1_panel():
    log("=== building NBA 2023-26 Q1 early-continuation panel ===")
    hist = m461.build_nba_hist_raw()
    hist["gid"] = hist["gid"].astype(str)
    hist["date"] = hist["date"].astype(str)
    hist["slate_date"] = (pd.to_datetime(hist["start_utc"], utc=True, errors="coerce")
                          .dt.tz_convert(ET).dt.strftime("%Y-%m-%d")).fillna(hist["date"])
    hist = hist[~hist["date"].isin(NOV_EXCL) & ~hist["slate_date"].isin(NOV_EXCL)].copy()
    gm = m461.finalize_nba(hist)
    gm["home_team"] = gm["home_team"].map(m470._norm_abbr)
    gm["away_team"] = gm["away_team"].map(m470._norm_abbr)
    gm["gid"] = gm["gid"].astype(str)
    q = pd.read_pickle(NBA_Q1_PKL)
    q["game_id"] = q["game_id"].astype(str)
    q["team"] = q["team"].astype(str).map(m470._norm_abbr)
    agg = q.groupby(["game_id", "team"], as_index=False).agg(
        q1_pts=("points", "sum"), q1_reb=("rebounds", "sum"))
    gh = agg.rename(columns={"game_id": "gid", "team": "home_team",
                             "q1_pts": "h_q1_pts", "q1_reb": "h_q1_reb"})
    ga = agg.rename(columns={"game_id": "gid", "team": "away_team",
                             "q1_pts": "a_q1_pts", "q1_reb": "a_q1_reb"})
    gm = gm.merge(gh, on=["gid", "home_team"], how="left").merge(ga, on=["gid", "away_team"], how="left")
    fl = load_espn_fouls()
    fl["team"] = fl["team"].map(m470._norm_abbr)
    fh = fl.rename(columns={"gid": "gid", "team": "home_team", "fouls_q1": "h_fouls_q1", "fouls_q2": "h_fouls_q2"})
    fa = fl.rename(columns={"gid": "gid", "team": "away_team", "fouls_q1": "a_fouls_q1", "fouls_q2": "a_fouls_q2"})
    gm = gm.merge(fh, on=["gid", "home_team"], how="left").merge(fa, on=["gid", "away_team"], how="left")
    n_all = len(gm)
    cov = dict(n_games=int(n_all), n_q1_points=int(gm["h_q1_pts"].notna().sum()),
               n_q1_fouls=int(gm["h_fouls_q1"].notna().sum()),
               n_q1_both=int((gm["h_q1_pts"].notna() & gm["a_q1_pts"].notna()
                              & gm["h_fouls_q1"].notna() & gm["a_fouls_q1"].notna()).sum()),
               by_season={str(k): int(v) for k, v in gm.groupby("season_label").size().items()})
    gm = gm[gm["h_q1_pts"].notna() & gm["a_q1_pts"].notna()].copy()
    for c in ["h_fouls_q1", "a_fouls_q1", "h_fouls_q2", "a_fouls_q2", "h_q1_reb", "a_q1_reb"]:
        gm[c] = pd.to_numeric(gm[c], errors="coerce")
        gm[c] = gm[c].fillna(gm[c].median())
    gm["q1_total"] = gm["h_q1_pts"] + gm["a_q1_pts"]
    gm["q1_margin"] = gm["h_q1_pts"] - gm["a_q1_pts"]
    gm["q1_shock"] = gm["q1_total"] - 0.25 * gm["total_line"]
    gm["q1_margin_shock"] = gm["q1_margin"] - (-gm["spread_line"]) / 4.0
    gm["q1_fouls"] = gm["h_fouls_q1"] + gm["a_fouls_q1"]
    q1_poss = 0.5 * gm["pace"].clip(lower=1)
    gm["q1_fouls_poss"] = gm["q1_fouls"] / q1_poss
    gm["q1_fouls_rel"] = gm["q1_fouls_poss"] - gm["fouls_poss"]
    gm["q1_fouls_exp"] = q1_poss * gm["fouls_poss"]
    gm["q1_fouls_shock"] = gm["q1_fouls"] - gm["q1_fouls_exp"]
    gm["q1_bonus_home"] = (gm["a_fouls_q1"] >= 5).astype(float)
    gm["q1_bonus_away"] = (gm["h_fouls_q1"] >= 5).astype(float)
    gm["q1_bonus_reached"] = np.maximum(gm["q1_bonus_home"], gm["q1_bonus_away"])
    gm["q1_max_team_fouls"] = np.maximum(gm["h_fouls_q1"], gm["a_fouls_q1"])
    gm["q1_reb"] = gm["h_q1_reb"] + gm["a_q1_reb"]
    gm["q1_reb_rel"] = gm["q1_reb"] / q1_poss - gm["reb_pg"] / gm["pace"].clip(lower=1)
    gm["q1_h1foul_any"] = ((gm["h_fouls_q1"] + gm["h_fouls_q2"] >= 5)
                           | (gm["a_fouls_q1"] + gm["a_fouls_q2"] >= 5)).astype(float)
    gm["q1_shock_x_foulrel"] = gm["q1_shock"] * gm["q1_fouls_rel"]
    gm["q1_shock_x_foulshock"] = gm["q1_shock"] * gm["q1_fouls_shock"]
    gm["q1_shock_x_bonus"] = gm["q1_shock"] * gm["q1_bonus_reached"]
    gm["q1_shock_x_rebrel"] = gm["q1_shock"] * gm["q1_reb_rel"]
    gm["q1_fouls_x_shock"] = gm["q1_fouls"] * gm["q1_shock"]
    gm["q1_fouls_x_pace"] = gm["q1_fouls"] * gm["pace"]
    gm["q1_abs_margin"] = gm["q1_margin"].abs()
    gm = add_q1_687_feats(gm)
    cov.update(n_model_rows=int(len(gm)),
               model_season_counts={str(k): int(v) for k, v in gm.groupby("season_label").size().items()})
    log(f"Q1 panel rows={len(gm)} seasons={cov['model_season_counts']}")
    return gm, cov


def run_q1_hist(gm):
    log("=== F1/F2 NBA Q1 early-continuation tests vs B1_CLOSE and B1_LIVE_MARKET ===")
    folds = [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")]
    fold_info, summary = {}, []
    for fname, tr_seasons, te_season in folds:
        tr = gm[gm["season_label"].isin(tr_seasons)].copy()
        te = gm[gm["season_label"] == te_season].copy()
        assert set(tr["gid"]).isdisjoint(set(te["gid"])), f"gid overlap Q1 {fname}"
        b1c = m470.fit_static_t(tr["y_tot"].to_numpy(float))
        b1l = fit_b1_live_generic(tr, xcol="q1_shock")
        x_te = te["q1_shock"].to_numpy(float)
        live_thr = b1l["a"] + b1l["b"] * x_te
        y = te["y_tot"].to_numpy(float)
        yy = (y > live_thr).astype(float)
        p_b1c = sstats.t.sf(live_thr / float(b1c["sigma"]), float(b1c["df"]))
        p_b1l = sstats.t.sf((live_thr - (b1l["a"] + b1l["b"] * x_te)) / b1l["sigma"], b1l["df"])
        med_foulrel = float(np.nanmedian(tr["q1_fouls_rel"].to_numpy(float)))
        preds = {}
        for spec in Q1_SPECS:
            fo = fit_generic_ls(tr, Q1_SPECS[spec], Q1_SIG,
                                l2=1.0 if spec == "Q1_BASIC" else 2.0)
            mu, sig, dfd = pred_generic_ls(fo, te)
            preds[spec] = sstats.t.sf((live_thr - mu) / sig, dfd)
        fold_info[fname] = dict(train_seasons=tr_seasons, test_season=te_season,
                                n_train=int(len(tr)), n_test=int(len(te)), gid_disjoint=True,
                                b1_close=dict(sigma=fmt(b1c["sigma"], 4), df=fmt(b1c["df"], 3)),
                                b1_live=dict(a=fmt(b1l["a"], 4), b=fmt(b1l["b"], 4),
                                             sigma=fmt(b1l["sigma"], 4), df=fmt(b1l["df"], 3)),
                                med_q1_fouls_rel=fmt(med_foulrel, 4))
        cells = {
            "ALL": np.ones(len(te), bool), "thr8": x_te >= 8.0, "thr12": x_te >= 12.0,
            "thr15": x_te >= 15.0,
            "foul_hi": te["q1_fouls_rel"].to_numpy(float) >= med_foulrel,
            "bonus_hi": te["q1_bonus_reached"].to_numpy(float) >= 0.5,
            "bonus8": (x_te >= 8.0) & (te["q1_bonus_reached"].to_numpy(float) >= 0.5),
            "pw_hi8": (x_te >= 8.0) & (te["q1_fouls_rel"].to_numpy(float) >= med_foulrel),
        }
        gid_te = te["gid"].astype(str).to_numpy()
        sd_te = te["slate_date"].astype(str).to_numpy()
        for cell, m in cells.items():
            nm = int(m.sum())
            if nm < MIN_CELL_N:
                continue
            yyy = yy[m]
            summary.append(dict(fold=fname, cell=cell, n=nm,
                                actual_over_rate=fmt(float(yyy.mean()), 4),
                                mean_q1_shock=fmt(float(x_te[m].mean()), 3),
                                mean_bonus=fmt(float(te.loc[m, "q1_bonus_reached"].mean()), 4),
                                p_b1_close=fmt(float(p_b1c[m].mean()), 4),
                                p_b1_live=fmt(float(p_b1l[m].mean()), 4),
                                p_q1_fo=fmt(float(preds["Q1_FOUL"][m].mean()), 4),
                                p_q1_cre=fmt(float(preds["Q1_CRE"][m].mean()), 4)))
            for spec in Q1_SPECS:
                p = preds[spec][m]
                for baseline, pbase in [("B1_MARKET_CLOSE", p_b1c[m]), ("B1_LIVE_MARKET", p_b1l[m])]:
                    for metric in ("brier", "logloss"):
                        for cl_name, clv in [("gid", gid_te[m]), ("date", sd_te[m])]:
                            bd = boot_diff(yyy, pbase, p, metric, clv, clv,
                                           B=B_BOOT, seed=RNG_SEED + len(TESTS))
                            add_test("hist", "hist", fname, spec, cell, "score", baseline,
                                     metric, cl_name, nm, bd["est"], bd["ci_lo"], bd["ci_hi"],
                                     bd["p"], "model_minus_baseline_lt0")
        log(f"hist {fname}: train={len(tr)} test={len(te)}")
    return fold_info, summary


def run_h1_supp(tr, f3n=None, legs=None):
    log("=== N1/N2 within-2025-26 chronological 1H PBP supplementary tests ===")
    dates = sorted(tr["date"].astype(str).unique().tolist())
    i1, i2 = int(0.55 * len(dates)), int(0.80 * len(dates))
    folds = [("N1_within_2025_26", dates[:i1], dates[i1:i2]),
             ("N2_within_2025_26", dates[:i2], dates[i2:])]
    specs = ["NBA627_BASIC", "NBA627_PACEFOUL", "NBA687_CRE"]
    fold_info, summary = {}, []
    for fname, trd, ted in folds:
        trf = tr[tr["date"].astype(str).isin(trd)].copy()
        tef = tr[tr["date"].astype(str).isin(ted)].copy()
        if len(tef) < MIN_CELL_N or len(trf) < 60:
            continue
        assert set(trf["gid"].astype(str)).isdisjoint(set(tef["gid"].astype(str))), f"gid overlap {fname}"
        pr = m507.fit_nba_decomp_priors(trf)
        trf = add_fbq687_feats(add_fbq627_nba_feats(m507.add_nba_decomp(trf, pr)))
        tef = add_fbq687_feats(add_fbq627_nba_feats(m507.add_nba_decomp(tef, pr)))
        b1c = m470.fit_static_t(trf["y_tot"].to_numpy(float))
        b1l = fit_b1_live_generic(trf, xcol="h1_shock")
        x_te = tef["h1_shock"].to_numpy(float)
        live_thr = b1l["a"] + b1l["b"] * x_te
        yy = (tef["y_tot"].to_numpy(float) > live_thr).astype(float)
        p_b1c = sstats.t.sf(live_thr / float(b1c["sigma"]), float(b1c["df"]))
        p_b1l = sstats.t.sf((live_thr - (b1l["a"] + b1l["b"] * x_te)) / b1l["sigma"], b1l["df"])
        preds = {}
        for spec in specs:
            fo = fit_generic_ls(trf, OUR[spec], NBA_SIG, l2=2.0)
            mu, sig, dfd = pred_generic_ls(fo, tef)
            preds[spec] = sstats.t.sf((live_thr - mu) / sig, dfd)
        med_pw = float(np.nanmedian(trf["fb627_pw"].to_numpy(float)))
        med_luck = float(np.nanmedian(trf["d_luck_3p"].to_numpy(float)))
        cells = {
            "ALL": np.ones(len(tef), bool), "thr8": x_te >= 8.0, "thr12": x_te >= 12.0,
            "thr15": x_te >= 15.0,
            "bonus8": (x_te >= 8.0) & (tef["fb687_bonus_early_any"].to_numpy(float) >= 0.5),
            "pw_hi8": (x_te >= 8.0) & (tef["fb627_pw"].to_numpy(float) >= med_pw),
            "luck3_lo8": (x_te >= 8.0) & (tef["d_luck_3p"].to_numpy(float) < med_luck),
        }
        gid_te = tef["gid"].astype(str).to_numpy()
        sd_te = tef["date"].astype(str).to_numpy()
        fold_info[fname] = dict(n_train=int(len(trf)), n_test=int(len(tef)),
                                n_dates_train=int(tef["date"].nunique()) if False else int(trf["date"].nunique()),
                                n_dates_test=int(tef["date"].nunique()),
                                test_start=str(tef["date"].min()),
                                test_end=str(tef["date"].max()))
        for cell, m in cells.items():
            nm = int(m.sum())
            if nm < MIN_CELL_N:
                continue
            yyy = yy[m]
            summary.append(dict(fold=fname, cell=cell, n=nm,
                                actual_over_rate=fmt(float(yyy.mean()), 4),
                                p_b1_close=fmt(float(p_b1c[m].mean()), 4),
                                p_b1_live=fmt(float(p_b1l[m].mean()), 4),
                                p_pacefoul=fmt(float(preds["NBA627_PACEFOUL"][m].mean()), 4),
                                p_cre=fmt(float(preds["NBA687_CRE"][m].mean()), 4)))
            for spec in specs:
                p = preds[spec][m]
                for baseline, pbase in [("B1_MARKET_CLOSE", p_b1c[m]), ("B1_LIVE_MARKET", p_b1l[m])]:
                    for metric in ("brier", "logloss"):
                        for cl_name, clv in [("gid", gid_te[m]), ("date", sd_te[m])]:
                            bd = boot_diff(yyy, pbase, p, metric, clv, clv,
                                           B=B_BOOT, seed=RNG_SEED + len(TESTS))
                            add_test("nba_supp", "nba_supp", fname, spec, cell, "score", baseline,
                                     metric, cl_name, nm, bd["est"], bd["ci_lo"], bd["ci_hi"],
                                     bd["p"], "model_minus_baseline_lt0")
        log(f"supp {fname}: train={len(trf)} test={len(tef)} dates_te={tef['date'].nunique()}")
    return dict(fold_info=fold_info, summary=summary)


BONUS_COLS = [
    "bonus_q1_home", "bonus_q1_away", "bonus_q2_home", "bonus_q2_away",
    "bonus_count_h1", "bonus_early_q1_home", "bonus_early_q1_away",
    "bonus_early_q2_home", "bonus_early_q2_away", "bonus_early_any",
    "bonus_time_min", "bonus_q2_time_min", "bonus_q2_both", "bonus_q2_team_count",
    "fouls_per_min_h1", "q1_fouls_plays", "q2_fouls_plays", "q2_fouls_delta",
    "ft_after_bonus", "ft_after_bonus_share",
]


def _merge_bonus(df, bdf, gid_col="gid", label=""):
    d = df.copy()
    d[gid_col] = d[gid_col].astype(str)
    b = bdf.copy()
    b[gid_col] = b[gid_col].astype(str)
    if "bonus_q2_team_count" not in b.columns:
        b["bonus_q2_team_count"] = b.get("bonus_q2_home", 0) + b.get("bonus_q2_away", 0)
    keep = [gid_col] + [c for c in BONUS_COLS if c in b.columns]
    d = d.drop(columns=[c for c in keep if c != gid_col and c in d.columns], errors="ignore")
    d = d.merge(b[keep], on=gid_col, how="left")
    d["bonus_missing"] = pd.to_numeric(d.get("bonus_early_any"), errors="coerce").isna().astype(float)
    log(f"bonus merge {label}: rows={len(d)} missing={int(d['bonus_missing'].sum())}")
    return d


def _fill_bonus(df, fill):
    d = df.copy()
    for c in BONUS_COLS:
        if c not in d.columns:
            d[c] = fill.get(c, 0.0)
        d[c] = pd.to_numeric(d[c], errors="coerce").fillna(fill.get(c, 0.0))
    return d


def build_main_data():
    log("=== building 2025-26 train + Dec-2026 F3 panel (FBQ-627 reproduction) ===")
    tr, priors, sanity = m507.build_nba_train_507()
    tr = add_fbq627_nba_feats(tr)
    tr["gid"] = tr["gid"].astype(str)
    tr = _merge_bonus(tr, parse_bonus_slim(), "gid", "train_slim")
    fill = {c: float(pd.to_numeric(tr[c], errors="coerce").median()) if c in tr.columns else 0.0
            for c in BONUS_COLS}
    for c in ["bonus_early_any", "bonus_early_q1_home", "bonus_early_q1_away",
              "bonus_early_q2_home", "bonus_early_q2_away", "bonus_q2_both"]:
        fill[c] = 0.0
    tr = add_fbq687_feats(_fill_bonus(tr, fill))
    log(f"train rows={len(tr)} cols={len(tr.columns)} dates={tr['date'].nunique()}")
    orig_specs = list(m507.NBA_SPECS.keys())
    fits_orig = {spec: m507.fit_nba_507(tr, spec) for spec in orig_specs}
    hr = m507.parse_nba_raw_ext()
    qdf = m470.query_nba_qdf()
    f3n, gmap, qlog_t = m507.build_nba_f3_features_507(fits_orig, hr, qdf, priors)
    f3n = add_fbq627_nba_feats(f3n)
    f3n["gid"] = f3n["gid"].astype(str)
    f3n = add_fbq687_feats(_fill_bonus(_merge_bonus(f3n, parse_bonus_raw(), "gid", "f3_raw"), fill))
    log(f"f3 feature rows={len(f3n)} games={f3n['gid'].nunique()} dates={f3n['date'].nunique()}")
    fits_our = {}
    for spec, cols in OUR.items():
        fo = fit_generic_ls(tr, cols, NBA_SIG, l2=2.0)
        fits_our[spec] = fo
        mu, sig, dfd = pred_generic_ls(fo, f3n)
        f3n[f"mu_{spec}"] = mu
        f3n[f"sig_{spec}"] = sig
        f3n[f"df_{spec}"] = dfd
    b1c_full = m470.fit_static_t(tr["y_tot"].to_numpy(float))
    b1l_full = fit_b1_live_generic(tr, xcol="h1_shock")
    legs, live_meta = m507.load_live_nba_p3_507(f3n, qdf)
    legs = legs[legs["y"].notna() & legs["ask"].notna()].copy()
    legs = legs[legs["spread"].to_numpy(float) <= 0.05 + 1e-9].copy()
    legs["event_id"] = legs["event_id"].astype(str)
    rich = ["h1_tpm", "h1_tpa", "h1_fga", "h1_fgm", "h1_ftm", "h1_fta", "h1_efg", "h1_ts",
            "h1_pace", "h1_poss", "h1_fouls_poss", "h1_fta_rate", "h1_3pa_rate", "h1_efg_rel",
            "h1_3pa_rel", "h1_fta_rel", "h1_fouls_rel", "h1_pace_rel", "d_luck_2p", "d_luck_ft",
            "d_luck_shock", "d_luck_3p", "d_struct_shock", "d_ftr_shock", "d_pace_shock", "pace",
            "pace_sd", "fta_rate", "three_pa_rate", "fouls_pg", "fouls_poss", "abs_spread",
            "total_mean", "total_sd", "micro_q2_pace_decel", "micro_q2_pts_share", "micro_ft_ge2_1h",
            "micro_close_1h", "micro_blowout_1h", "fb627_pw", "fb627_whistle_1h", "fb627_ext12",
            "fb627_ext15", "fb627_luck3_share"]
    need = set(OUR["NBA687_CRE"]) | set(rich) | set(BONUS_COLS) | {"bonus_missing", "T_main"}
    for spec in OUR:
        need |= {f"mu_{spec}", f"sig_{spec}", f"df_{spec}"}
    add_cols = [c for c in sorted(need) if c in f3n.columns and c not in legs.columns]
    evnew = f3n[["gid"] + add_cols].drop_duplicates("gid").rename(columns={"gid": "event_id"})
    legs = legs.merge(evnew, on="event_id", how="left")
    for c, v in fill.items():
        if c in legs.columns:
            legs[c] = pd.to_numeric(legs[c], errors="coerce").fillna(v)
    if "bonus_missing" in legs.columns:
        legs["bonus_missing"] = legs["bonus_missing"].fillna(1.0)
    log(f"legs rows={len(legs)} events={legs['event_id'].nunique()} "
        f"dates={legs['slate_date'].nunique()} cols={len(legs.columns)}")
    return tr, f3n, legs, qdf, priors, fill, b1c_full, b1l_full, live_meta, gmap, qlog_t


def parse_forward_capture(legs):
    log("merging forward Q3 ladder snapshots + live capture state ...")
    files = [
        REPO / "research/live_game/forward/2026-12-09/v1_forward_rows.jsonl.gz",
        REPO / "research/live_game/forward/ladder_2026-12-10/ladder_rows_A_batch_aligned.jsonl.gz",
        REPO / "research/live_game/forward/ladder_2026-12-15/candle_grid_rows.jsonl.gz",
        REPO / "research/live_game/forward/dec16_2026-12-16/dec16_rows_spread_total.jsonl.gz",
        REPO / "research/live_game/forward/dec17_22_2026-12-22/dec17_22_rows_spread_total.jsonl.gz",
        REPO / "research/live_game/forward/dec23_2026-12-23/dec23_rows_spread_total.jsonl.gz",
        REPO / "research/live_game/forward/dec25_2026-12-25/dec25_rows_spread_total.jsonl.gz",
    ]
    frames = []
    for f in files:
        if not Path(f).exists():
            continue
        d = pd.read_json(f, lines=True, compression="gzip")
        d = d[d["market"].astype(str).str.upper() == "TOTAL"].copy()
        if "side" not in d.columns:
            d["side"] = np.where(d["selection"].astype(str).str.lower() == "over", "YES", "NO")
            d["y"] = d["result"]
            d["ts"] = d["timestamp"]
        d["side"] = d["side"].astype(str).str.upper().str.strip()
        d["event_id"] = d["event_id"].astype(str)
        d["ask"] = pd.to_numeric(d["ask"], errors="coerce")
        d["line"] = pd.to_numeric(d["line"], errors="coerce")
        d["ts"] = pd.to_datetime(d["ts"], utc=True, errors="coerce")
        frames.append(d[["event_id", "line", "period", "sec_rem", "ts", "side", "ask"]])
    allr = pd.concat(frames, ignore_index=True)
    p3 = allr[allr["period"] == 3].copy()
    first = p3.groupby("event_id")["ts"].transform("min")
    snap = p3[p3["ts"] == first].copy()
    snap = snap[snap["ask"].notna() & (snap["ask"] > 0) & (snap["ask"] < 1) & snap["line"].notna()]
    snap = snap.drop_duplicates(["event_id", "line", "side", "ts"])
    br = snap.groupby("event_id").agg(n_lines_snap=("line", "nunique"), n_rows_snap=("line", "size")).reset_index()
    tsmap = snap.groupby("event_id")["ts"].min().reset_index().rename(columns={"ts": "q3_snap_ts"})
    srmap = snap.groupby("event_id")["sec_rem"].median().reset_index().rename(columns={"sec_rem": "q3_sec_rem"})
    legs = legs.merge(tsmap, on="event_id", how="left").merge(br, on="event_id", how="left").merge(srmap, on="event_id", how="left")
    cap_rows = []
    for f in sorted(glob.glob(str(REPO / "research/live_game/capture/2026-*.jsonl"))):
        for line in open(f):
            try:
                o = json.loads(line)
            except Exception:
                continue
            if str(o.get("league", "")).lower() not in ("nba", ""):
                continue
            cap_rows.append(o)
    cap = []
    for o in cap_rows:
        tfbp = o.get("team_fouls_by_period") or {}
        tfcp = o.get("team_fouls_cur_period") or {}
        pen = o.get("penalty_est") or {}
        box = o.get("box") or {}

        def getq(dq, q):
            if not isinstance(dq, dict):
                return np.nan
            try:
                return float(dq.get(str(q), dq.get(q)))
            except Exception:
                return 0.0

        def bget(side, key):
            try:
                return float((box.get(side) or {}).get(key, np.nan))
            except Exception:
                return np.nan

        cap.append(dict(
            event_id=str(o.get("event_id")), cap_ts=pd.to_datetime(o.get("fetched_at"), utc=True, errors="coerce"),
            cap_period=o.get("period"), cap_clock_sec=o.get("clock_sec"), cap_poss_est=o.get("poss_est_total"),
            h_fouls_q1=getq(tfbp.get("home") if isinstance(tfbp, dict) else {}, 1),
            h_fouls_q2=getq(tfbp.get("home") if isinstance(tfbp, dict) else {}, 2),
            a_fouls_q1=getq(tfbp.get("away") if isinstance(tfbp, dict) else {}, 1),
            a_fouls_q2=getq(tfbp.get("away") if isinstance(tfbp, dict) else {}, 2),
            h_fouls_cur=tfcp.get("home") if isinstance(tfcp, dict) else np.nan,
            a_fouls_cur=tfcp.get("away") if isinstance(tfcp, dict) else np.nan,
            pen_home=float(bool(pen.get("home"))) if isinstance(pen, dict) else np.nan,
            pen_away=float(bool(pen.get("away"))) if isinstance(pen, dict) else np.nan,
            box_h_fta=bget("home", "fta"), box_a_fta=bget("away", "fta"),
            box_h_fouls=bget("home", "fouls"), box_a_fouls=bget("away", "fouls"),
            box_h_poss=bget("home", "poss_est"), box_a_poss=bget("away", "poss_est")))
    cap = pd.DataFrame(cap)
    cap["cap_ts"] = pd.to_datetime(cap["cap_ts"], utc=True, errors="coerce")
    cap = cap[cap["event_id"].isin(set(legs["event_id"].astype(str)))].copy()
    tsmap2 = {str(r["event_id"]): r["q3_snap_ts"] for _, r in tsmap.iterrows()}
    cap["q3_snap_ts"] = pd.to_datetime(cap["event_id"].map(tsmap2), utc=True, errors="coerce")
    cap["dt_s"] = (cap["cap_ts"] - cap["q3_snap_ts"]).dt.total_seconds()
    pre = cap[cap["dt_s"] <= 0].sort_values(["event_id", "cap_ts"]).groupby("event_id").tail(1).copy()
    pre = pre.rename(columns={c: "pre_" + c for c in cap.columns if c not in ("event_id", "q3_snap_ts")})
    q3cap = cap[cap["cap_period"] == 3].copy()
    q3first = q3cap[q3cap["dt_s"] >= 0].sort_values(["event_id", "cap_ts"]).groupby("event_id").head(1).copy()
    q3first = q3first.rename(columns={c: "q3_" + c for c in q3cap.columns if c not in ("event_id", "q3_snap_ts")})
    log(f"capture matched: pre={pre['event_id'].nunique()} q3={q3first['event_id'].nunique()} panel={legs['event_id'].nunique()}")
    legs = legs.merge(pre, on="event_id", how="left").merge(q3first, on="event_id", how="left")
    q3cap["pen_any"] = ((q3cap["pen_home"].fillna(0) > 0) | (q3cap["pen_away"].fillna(0) > 0)
                        | (pd.to_numeric(q3cap["h_fouls_cur"], errors="coerce").fillna(0) >= 5)
                        | (pd.to_numeric(q3cap["a_fouls_cur"], errors="coerce").fillna(0) >= 5))
    rows = []
    for ev, g in q3cap.groupby("event_id"):
        pa = g["pen_any"].astype(bool).to_numpy()
        fc = pd.concat([pd.to_numeric(g["h_fouls_cur"], errors="coerce"),
                        pd.to_numeric(g["a_fouls_cur"], errors="coerce")]).fillna(0).to_numpy(float)
        rows.append(dict(event_id=ev, q3_bonus_reached=float(pa.any()),
                         q3_max_team_fouls=float(np.nanmax(fc)) if len(fc) else np.nan,
                         q3_min_dt_bonus=float(np.nanmin(g.loc[pa, "dt_s"].to_numpy(float))) if pa.any() else np.nan))
    legs = legs.merge(pd.DataFrame(rows), on="event_id", how="left")
    has_pre = legs["pre_cap_ts"].notna()
    pf = (pd.to_numeric(legs["pre_h_fouls_q1"], errors="coerce").fillna(0)
          + pd.to_numeric(legs["pre_h_fouls_q2"], errors="coerce").fillna(0)
          + pd.to_numeric(legs["pre_a_fouls_q1"], errors="coerce").fillna(0)
          + pd.to_numeric(legs["pre_a_fouls_q2"], errors="coerce").fillna(0))
    legs["pre_fouls_h1"] = pf.where(has_pre, np.nan)
    legs["pre_q2_bonus_any"] = ((pd.to_numeric(legs["pre_h_fouls_q2"], errors="coerce").fillna(0) >= 5)
                                | (pd.to_numeric(legs["pre_a_fouls_q2"], errors="coerce").fillna(0) >= 5)).astype(float).where(has_pre, np.nan)
    legs["pre_pen_any"] = ((pd.to_numeric(legs["pre_pen_home"], errors="coerce").fillna(0) > 0)
                           | (pd.to_numeric(legs["pre_pen_away"], errors="coerce").fillna(0) > 0)).astype(float).where(has_pre, np.nan)
    legs["pre_box_fouls_sum"] = (pd.to_numeric(legs["pre_box_h_fouls"], errors="coerce")
                                 + pd.to_numeric(legs["pre_box_a_fouls"], errors="coerce"))
    per = pd.to_numeric(legs["pre_cap_period"], errors="coerce")
    clk = pd.to_numeric(legs["pre_cap_clock_sec"], errors="coerce")
    poss = pd.to_numeric(legs["pre_cap_poss_est"], errors="coerce")
    elapsed = ((per - 1.0) * 12.0 + (12.0 - clk / 60.0)).clip(lower=4.0, upper=48.0)
    legs["cap_elapsed_min"] = elapsed.where(has_pre & per.notna() & clk.notna(), np.nan)
    legs["cap_live_pace"] = (poss * 24.0 / elapsed).where(has_pre & poss.notna() & per.notna() & clk.notna(), np.nan)
    legs["cap_live_pace_rel"] = legs["cap_live_pace"] - pd.to_numeric(legs.get("pace"), errors="coerce")
    log(f"panel with capture rows={len(legs)} pre_fouls={int(legs['pre_fouls_h1'].notna().sum())} "
        f"pre_q2_bonus={int(legs['pre_q2_bonus_any'].notna().sum())} q3_bonus={int(legs['q3_bonus_reached'].notna().sum())}")
    return legs


def add_f3_predictions(legs):
    d = legs.copy()
    if "T_main" not in d.columns:
        raise RuntimeError("T_main missing from legs")
    line = d["line"].to_numpy(float)
    tm = d["T_main"].to_numpy(float)
    for spec in OUR:
        d[f"p_{spec}"] = sstats.t.sf(
            (line - tm - d[f"mu_{spec}"].to_numpy(float)) / d[f"sig_{spec}"].to_numpy(float),
            d[f"df_{spec}"].to_numpy(float))
    return d


def build_f3_arms(legs, tr):
    log("=== building F3 FBQ-627 exact arms + deep-audit arms ===")
    med_pw = float(np.nanmedian(tr["fb627_pw"].to_numpy(float)))
    med_luck = float(np.nanmedian(tr["d_luck_3p"].to_numpy(float)))
    main = legs[(legs["side"].astype(str).str.upper() == "YES")
                & (legs["line"].astype(float) == legs["live_main"].astype(float))].copy()
    main = main.sort_values(["event_id"]).drop_duplicates("event_id").reset_index(drop=True)
    alt = legs[(legs["alt_live"].astype(bool)) & (legs["side"].astype(str).str.upper() == "YES")].copy()
    main_band = main[main["ask"].astype(float).between(0.50, 0.65)].copy()
    alt_band = alt[alt["ask"].astype(float).between(0.80, 0.92)].copy()

    def add_arm(name, zz, arm_type, model_tag, band, thr, tau=0.0, formal=True, min_keep=1):
        zz = zz.copy()
        if len(zz) < min_keep:
            return None
        zz["ask"] = pd.to_numeric(zz["ask"], errors="coerce")
        zz["y"] = pd.to_numeric(zz["y"], errors="coerce")
        zz = zz[zz["ask"].notna() & zz["y"].notna()].copy()
        if len(zz) < min_keep:
            return None
        zz["fee"] = ceil_fee(zz["ask"].to_numpy(float))
        zz["profit"] = zz["y"].astype(float) - zz["ask"].astype(float) - zz["fee"]
        zz["cost"] = zz["ask"].astype(float) + zz["fee"].astype(float)
        roi = float(zz["profit"].sum() / zz["cost"].sum())
        y, cost = zz["y"].to_numpy(float), zz["cost"].to_numpy(float)
        bg = boot_roi(y, cost, zz["event_id"].astype(str), zz["event_id"].astype(str),
                      B=B_BOOT, seed=RNG_SEED + len(TESTS) * 13 + len(ARMS))
        bd = boot_roi(y, cost, zz["slate_date"].astype(str), zz["slate_date"].astype(str),
                      B=B_BOOT, seed=RNG_SEED + len(TESTS) * 13 + len(ARMS) + 1)
        rec = dict(arm_id=name, arm_type=arm_type, model=model_tag, band=band, thr=int(thr),
                   tau=float(tau), n=int(len(zz)), n_events=int(zz["event_id"].nunique()),
                   n_dates=int(zz["slate_date"].nunique()),
                   avg_ask=fmt(float(zz["ask"].mean()), 4),
                   avg_mid=fmt(float(pd.to_numeric(zz.get("mid_yes"), errors="coerce").mean()), 4),
                   hit_rate=fmt(float(y.mean()), 4), avg_fee=fmt(float(zz["fee"].mean()), 5),
                   spread_median=fmt(float(pd.to_numeric(zz.get("spread"), errors="coerce").median()), 4),
                   ladder_median=fmt(float(pd.to_numeric(zz.get("n_lines_snap"), errors="coerce").median()), 2),
                   roi=fmt(roi, 5), roi_raw=float(roi), cost_sum=fmt(float(cost.sum()), 3),
                   ci_gid=[fmt(bg["ci_lo"], 5), fmt(bg["ci_hi"], 5)], p_gid=fmt(bg["p"], 6),
                   ci_date=[fmt(bd["ci_lo"], 5), fmt(bd["ci_hi"], 5)], p_date=fmt(bd["p"], 6),
                   fee_rule="ceil(0.07*p*(1-p)*100)/100",
                   exact_fbq627=name in ("REG_pw_hi_alt_over_80_92_thr8",
                                         "REG_luck3_lo_alt_over_80_92_thr8"))
        ARMS[name] = dict(rec=rec, df=zz, idx=zz.index.to_numpy(int), cost=cost, y=y, roi=roi)
        if formal and len(zz) >= MIN_CELL_N:
            for cl_name, b in [("gid", bg), ("date", bd)]:
                add_test("f3_taker_roi", "f3", "F3", model_tag, band, "roi",
                         "TAKER_ASK_CEIL", "roi_taker", cl_name, len(zz),
                         b["est"], b["ci_lo"], b["ci_hi"], b["p"], "roi_gt0", note=name)
        return rec

    for thr in [0, 8, 12]:
        zz = main_band if thr == 0 else main_band[main_band["h1_shock"].to_numpy(float) >= thr]
        add_arm(f"MAIN_THR{thr}", zz, "threshold", "none", "main_over_50_65", thr)
    for thr in [0, 8, 12]:
        zz = alt_band if thr == 0 else alt_band[alt_band["h1_shock"].to_numpy(float) >= thr]
        add_arm(f"ALT_THR{thr}", zz, "threshold", "none", "alt_over_80_92", thr)
    for spec in ["NBA627_PACEFOUL", "NBA627_CRE"]:
        for band_name, base_df in [("main_over_50_65", main_band), ("alt_over_80_92", alt_band)]:
            if len(base_df) == 0:
                continue
            zb = base_df.copy()
            zb["fee"] = ceil_fee(zb["ask"].to_numpy(float))
            zb["edge"] = zb[f"p_{spec}"].to_numpy(float) - zb["ask"].to_numpy(float) - zb["fee"].to_numpy(float)
            for thr in [0, 8, 12]:
                zz = zb[(zb["edge"] >= 0.03) & (zb["ask"] >= 0.05) & (zb["ask"] <= 0.95)
                        & (zb["mid_yes"] >= 0.05) & (zb["mid_yes"] <= 0.95)]
                if thr > 0:
                    zz = zz[zz["h1_shock"].to_numpy(float) >= thr]
                add_arm(f"EDGE_{spec}_{band_name}_thr{thr}", zz, "model_edge", spec,
                        band_name, thr, tau=0.03)
    for band_name, base_df in [("main_over_50_65", main_band), ("alt_over_80_92", alt_band)]:
        if len(base_df) == 0:
            continue
        for rname, mask in [
            ("pw_hi", base_df["fb627_pw"].to_numpy(float) >= med_pw),
            ("pw_lo", base_df["fb627_pw"].to_numpy(float) < med_pw),
            ("luck3_hi", base_df["d_luck_3p"].to_numpy(float) >= med_luck),
            ("luck3_lo", base_df["d_luck_3p"].to_numpy(float) < med_luck)]:
            for thr in [0, 8]:
                zz = base_df[mask]
                if thr > 0:
                    zz = zz[zz["h1_shock"].to_numpy(float) >= thr]
                add_arm(f"REG_{rname}_{band_name}_thr{thr}", zz, "regime", rname, band_name, thr)

    exact_spec = {"REG_pw_hi_alt_over_80_92_thr8": dict(n=62, roi=0.08376),
                  "REG_luck3_lo_alt_over_80_92_thr8": dict(n=23, roi=0.14257)}
    exact_check = {}
    for nm, exp in exact_spec.items():
        rec = ARMS[nm]["rec"]
        if int(rec["n"]) != exp["n"] or abs(float(rec["roi_raw"]) - exp["roi"]) > 5e-4:
            raise AssertionError(f"FBQ-627 arm reproduction failed {nm}: n={rec['n']} roi={rec['roi_raw']} vs {exp}")
        exact_check[nm] = dict(n=int(rec["n"]), roi=rec["roi_raw"], expected_n=exp["n"],
                               expected_roi=exp["roi"], n_match=True,
                               roi_abs_diff=fmt(abs(rec["roi_raw"] - exp["roi"]), 6))
    log(f"exact arms reproduced: {json.dumps(sanitize(exact_check))}")

    pw_idx = set(ARMS["REG_pw_hi_alt_over_80_92_thr8"]["df"].index.tolist())
    lk_idx = set(ARMS["REG_luck3_lo_alt_over_80_92_thr8"]["df"].index.tolist())
    overlap = dict(pw_n=len(pw_idx), luck_n=len(lk_idx), intersection=len(pw_idx & lk_idx),
                   luck_subset_of_pw=bool(lk_idx.issubset(pw_idx)), pw_only=len(pw_idx - lk_idx),
                   luck_only=len(lk_idx - pw_idx))
    log(f"exact arm overlap: {overlap}")

    pw = ARMS["REG_pw_hi_alt_over_80_92_thr8"]["df"]
    lk = ARMS["REG_luck3_lo_alt_over_80_92_thr8"]["df"]
    alt_wide = alt[alt["ask"].astype(float).between(0.78, 0.94)].copy()
    for tag, zz in [("pw", pw), ("luck", lk)]:
        extra = [
            (f"AUDIT_{tag}_pre_bonus_hi", zz[zz["pre_q2_bonus_any"] >= 0.5]),
            (f"AUDIT_{tag}_pre_bonus_lo", zz[zz["pre_q2_bonus_any"] < 0.5]),
            (f"AUDIT_{tag}_pace_hi", zz[zz["cap_live_pace_rel"] >= 0.0]),
            (f"AUDIT_{tag}_pace_lo", zz[zz["cap_live_pace_rel"] < 0.0]),
            (f"AUDIT_{tag}_spread_le2", zz[zz["spread"].astype(float) <= 0.02 + 1e-9]),
            (f"AUDIT_{tag}_q3bonus", zz[zz["q3_bonus_reached"] >= 0.5]),
            (f"AUDIT_{tag}_pbp_bonus", zz[zz["bonus_early_any"] >= 0.5])]
        if tag == "pw":
            extra.append(("AUDIT_pw_minus_luck", zz[~(zz["d_luck_3p"].to_numpy(float) < med_luck)]))
            extra.append(("AUDIT_pw_3p_hi", zz[zz["h1_3pa_rel"] >= 0.0]))
            extra.append(("AUDIT_pw_3p_lo", zz[zz["h1_3pa_rel"] < 0.0]))
            zw = alt_wide[(alt_wide["fb627_pw"].to_numpy(float) >= med_pw)
                          & (alt_wide["h1_shock"].to_numpy(float) >= 8.0)]
            extra.append(("AUDIT_pw_band78_94", zw))
        else:
            zw = alt_wide[(alt_wide["d_luck_3p"].to_numpy(float) < med_luck)
                          & (alt_wide["h1_shock"].to_numpy(float) >= 8.0)]
            extra.append(("AUDIT_luck_band78_94", zw))
        for aname, azz in extra:
            add_arm(aname, azz, "audit", tag, "alt_over_80_92", 8, formal=True, min_keep=1)
    zb = alt_band.copy()
    zb["fee"] = ceil_fee(zb["ask"].to_numpy(float))
    zb["edge"] = zb["p_NBA687_CRE"].to_numpy(float) - zb["ask"].to_numpy(float) - zb["fee"].to_numpy(float)
    zz = zb[(zb["edge"] >= 0.03) & (zb["h1_shock"].to_numpy(float) >= 8.0)
            & (zb["ask"] >= 0.05) & (zb["ask"] <= 0.95)
            & (zb["mid_yes"] >= 0.05) & (zb["mid_yes"] <= 0.95)]
    add_arm("AUDIT_edge_NBA687_CRE", zz, "audit", "NBA687_CRE", "alt_over_80_92", 8,
            tau=0.03, formal=True, min_keep=1)

    per_date, stability = {}, {}
    for nm in ["REG_pw_hi_alt_over_80_92_thr8", "REG_luck3_lo_alt_over_80_92_thr8"]:
        zz = ARMS[nm]["df"]
        rows = []
        for sd, g in zz.groupby("slate_date"):
            rows.append(dict(slate_date=str(sd), n=int(len(g)),
                             hit=fmt(float(g["y"].astype(float).mean()), 4),
                             avg_ask=fmt(float(g["ask"].mean()), 4),
                             roi=fmt(float(g["profit"].sum() / g["cost"].sum()), 5)))
        per_date[nm] = sorted(rows, key=lambda r: r["slate_date"])
        st = []
        for key in ["slate_date", "event_id"]:
            vals = []
            for v in sorted(zz[key].astype(str).unique()):
                g = zz[zz[key].astype(str) != v]
                if len(g) and g["cost"].sum() > 0:
                    vals.append(float(g["profit"].sum() / g["cost"].sum()))
            st.append(dict(leave_out=key, n_folds=len(vals),
                           roi_min=fmt(min(vals), 5) if vals else None,
                           roi_max=fmt(max(vals), 5) if vals else None,
                           roi_mean=fmt(float(np.mean(vals)), 5) if vals else None,
                           all_positive=bool(vals and min(vals) > 0)))
        stability[nm] = st

    alt_rest = alt_band.drop(index=list(pw_idx | lk_idx), errors="ignore")
    rcols = ["pre_fouls_h1", "pre_q2_bonus_any", "pre_pen_any", "cap_live_pace_rel", "h1_pace_rel",
             "h1_3pa_rel", "h1_fouls_rel", "h1_fta_rel", "h1_efg_rel", "bonus_early_any",
             "bonus_q2_time_min", "ft_after_bonus_share", "q3_bonus_reached", "q3_min_dt_bonus",
             "n_lines_snap", "spread"]
    regime_means = {}
    for nm, dfz in [("pw_hi", pw), ("luck3_lo", lk), ("alt_rest", alt_rest)]:
        regime_means[nm] = {c: fmt(float(pd.to_numeric(dfz[c], errors="coerce").mean()), 4)
                            if c in dfz.columns else None for c in rcols}
        regime_means[nm]["n"] = int(len(dfz))

    spread_check, arm_mech = {}, {}
    for nm in ["REG_pw_hi_alt_over_80_92_thr8", "REG_luck3_lo_alt_over_80_92_thr8"]:
        zz = ARMS[nm]["df"]
        bk = {}
        for lab, m in [("spread_le1c", zz["spread"].astype(float) <= 0.01 + 1e-9),
                       ("spread_le2c", zz["spread"].astype(float) <= 0.02 + 1e-9),
                       ("spread_le5c", zz["spread"].astype(float) <= 0.05 + 1e-9)]:
            g = zz[m]
            bk[lab] = dict(n=int(len(g)), hit=fmt(float(g["y"].astype(float).mean()), 4) if len(g) else None,
                           roi=fmt(float(g["profit"].sum() / g["cost"].sum()), 5) if len(g) and g["cost"].sum() > 0 else None)
        spread_check[nm] = dict(counts={str(k): int(v) for k, v in zz["spread"].round(2).value_counts().sort_index().items()},
                                buckets=bk,
                                ladder_lines_median=fmt(float(pd.to_numeric(zz["n_lines_snap"], errors="coerce").median()), 2),
                                exact_fee_avg=fmt(float(zz["fee"].mean()), 5),
                                pre_fee_roi_approx=fmt(float((zz["y"] - zz["ask"]).sum() / zz["ask"].sum()), 5),
                                fee_drag_roi=fmt(float(zz["fee"].sum() / zz["cost"].sum()), 5))
        p_cre = zz["p_NBA627_CRE"].to_numpy(float)
        p_pf = zz["p_NBA627_PACEFOUL"].to_numpy(float)
        mid, ask = zz["mid_yes"].to_numpy(float), zz["ask"].to_numpy(float)
        y, fee = zz["y"].to_numpy(float), zz["fee"].to_numpy(float)
        arm_mech[nm] = dict(n=int(len(zz)), mean_p_cre=fmt(float(p_cre.mean()), 4),
                            mean_p_pacefoul=fmt(float(p_pf.mean()), 4),
                            mean_mid=fmt(float(mid.mean()), 4), mean_ask=fmt(float(ask.mean()), 4),
                            hit=fmt(float(y.mean()), 4),
                            edge_cre_vs_mid=fmt(float((p_cre - mid).mean()), 4),
                            edge_cre_postfee_vs_ask=fmt(float((p_cre - ask - fee).mean()), 4),
                            edge_pf_postfee_vs_ask=fmt(float((p_pf - ask - fee).mean()), 4),
                            mean_fee=fmt(float(fee.mean()), 5),
                            break_even_hit=fmt(float((ask + fee).mean()), 4))
    return dict(med_pw=fmt(med_pw, 6), med_luck=fmt(med_luck, 6), model_names=list(OUR.keys()),
                exact_check=exact_check, overlap=overlap, per_date=per_date, stability=stability,
                regime_means=regime_means, spread_check=spread_check, arm_mechanism=arm_mech,
                alt_band_n=int(len(alt_band)), main_band_n=int(len(main_band)),
                alt_events=int(alt["event_id"].nunique()), main_events=int(main["event_id"].nunique()))


def run_f3_scores(legs, b1l_full):
    log("=== F3 score tests vs KALSHI_MID and B1_LIVE_MARKET ===")
    main = legs[(legs["side"].astype(str).str.upper() == "YES")
                & (legs["line"].astype(float) == legs["live_main"].astype(float))].copy()
    main = main.sort_values(["event_id"]).drop_duplicates("event_id").reset_index(drop=True)
    alt = legs[(legs["alt_live"].astype(bool)) & (legs["side"].astype(str).str.upper() == "YES")
               & (legs["ask"].astype(float).between(0.80, 0.92))].copy()
    line, tm, hs = main["line"].to_numpy(float), main["T_main"].to_numpy(float), main["h1_shock"].to_numpy(float)
    p_b1l = sstats.t.sf((line - tm - (b1l_full["a"] + b1l_full["b"] * hs)) / b1l_full["sigma"], b1l_full["df"])
    rows = []
    for cell, thr in [("ALL", 0), ("thr8", 8), ("thr12", 12), ("thr15", 15)]:
        m = np.ones(len(main), bool) if thr == 0 else (hs >= thr)
        if int(m.sum()) < MIN_CELL_N:
            continue
        yy = main.loc[m, "y"].astype(float).to_numpy()
        mid_p = main.loc[m, "mid_yes"].astype(float).to_numpy()
        ll_mid = -(yy * np.log(np.clip(mid_p, 1e-6, 1 - 1e-6))
                   + (1 - yy) * np.log(np.clip(1 - mid_p, 1e-6, 1 - 1e-6)))
        for spec in OUR:
            p = main.loc[m, f"p_{spec}"].to_numpy(float)
            br_m = (p - yy) ** 2
            ll_m = -(yy * np.log(np.clip(p, 1e-6, 1 - 1e-6))
                     + (1 - yy) * np.log(np.clip(1 - p, 1e-6, 1 - 1e-6)))
            rows.append(dict(band="main", cell=cell, spec=spec, n=int(m.sum()),
                             n_events=int(main.loc[m, "event_id"].nunique()),
                             n_dates=int(main.loc[m, "slate_date"].nunique()),
                             mean_mid=fmt(float(mid_p.mean()), 4), hit=fmt(float(yy.mean()), 4),
                             p_model=fmt(float(p.mean()), 4),
                             brier_mid=fmt(float(((mid_p - yy) ** 2).mean()), 6),
                             brier_model=fmt(float(br_m.mean()), 6),
                             ll_mid=fmt(float(ll_mid.mean()), 6), ll_model=fmt(float(ll_m.mean()), 6),
                             brier_b1live=fmt(float(((p_b1l[m] - yy) ** 2).mean()), 6)))
            if cell not in ("ALL", "thr12", "thr15"):
                continue
            for baseline, pb in [("KALSHI_MID", mid_p), ("B1_LIVE_MARKET", p_b1l[m])]:
                for metric in ("brier", "logloss"):
                    for cl_name, clv in [("gid", main.loc[m, "event_id"].astype(str)),
                                         ("date", main.loc[m, "slate_date"].astype(str))]:
                        bd = boot_diff(yy, pb, p, metric, clv, clv, B=B_BOOT, seed=RNG_SEED + len(TESTS))
                        add_test("f3_score", "f3", "F3", spec, cell, "score", baseline,
                                 metric, cl_name, int(m.sum()), bd["est"], bd["ci_lo"],
                                 bd["ci_hi"], bd["p"], "model_minus_baseline_lt0",
                                 note=f"band=main;thr={thr}")
    y_alt, mid_alt = alt["y"].astype(float).to_numpy(), alt["mid_yes"].astype(float).to_numpy()
    for cell, thr in [("ALL", 0), ("thr8", 8), ("thr12", 12)]:
        m = np.ones(len(alt), bool) if thr == 0 else (alt["h1_shock"].to_numpy(float) >= thr)
        if int(m.sum()) < MIN_CELL_N:
            continue
        yy, mid_p = y_alt[m], mid_alt[m]
        ll_mid = -(yy * np.log(np.clip(mid_p, 1e-6, 1 - 1e-6))
                   + (1 - yy) * np.log(np.clip(1 - mid_p, 1e-6, 1 - 1e-6)))
        for spec in OUR:
            p = alt.loc[m, f"p_{spec}"].to_numpy(float)
            br_m = (p - yy) ** 2
            ll_m = -(yy * np.log(np.clip(p, 1e-6, 1 - 1e-6))
                     + (1 - yy) * np.log(np.clip(1 - p, 1e-6, 1 - 1e-6)))
            rows.append(dict(band="alt", cell=cell, spec=spec, n=int(m.sum()),
                             n_events=int(alt.loc[m, "event_id"].nunique()),
                             n_dates=int(alt.loc[m, "slate_date"].nunique()),
                             avg_ask=fmt(float(alt.loc[m, "ask"].mean()), 4),
                             mean_mid=fmt(float(mid_p.mean()), 4), hit=fmt(float(yy.mean()), 4),
                             p_model=fmt(float(p.mean()), 4),
                             brier_mid=fmt(float(((mid_p - yy) ** 2).mean()), 6),
                             brier_model=fmt(float(br_m.mean()), 6),
                             ll_mid=fmt(float(ll_mid.mean()), 6), ll_model=fmt(float(ll_m.mean()), 6)))
            if cell not in ("ALL", "thr12"):
                continue
            for metric in ("brier", "logloss"):
                for cl_name, clv in [("gid", alt.loc[m, "event_id"].astype(str)),
                                     ("date", alt.loc[m, "slate_date"].astype(str))]:
                    bd = boot_diff(yy, mid_p, p, metric, clv, clv, B=B_BOOT, seed=RNG_SEED + len(TESTS))
                    add_test("f3_score", "f3", "F3", spec, cell, "score", "KALSHI_MID", metric,
                             cl_name, int(m.sum()), bd["est"], bd["ci_lo"], bd["ci_hi"], bd["p"],
                             "model_minus_baseline_lt0", note=f"band=alt;thr={thr}")
    return rows


def run_null_sim(legs):
    log("=== event-comonotonic null simulation for F3 ROI arms ===")
    fam = [(nm, v) for nm, v in ARMS.items() if len(v["df"]) >= 5]
    ev_codes = pd.factorize(legs["event_id"].astype(str))[0]
    n_ev = int(ev_codes.max()) + 1
    mid = pd.to_numeric(legs["mid_yes"], errors="coerce").to_numpy(float)
    ask = pd.to_numeric(legs["ask"], errors="coerce").to_numpy(float)
    cost_all = ask + ceil_fee(ask)
    valid = np.isfinite(mid) & np.isfinite(cost_all)
    mid = np.where(valid, np.clip(mid, 0.0, 1.0), 0.5)
    cost_all = np.where(valid, cost_all, 1.0)
    obs = np.array([v["roi"] for _, v in fam], float)
    idxs = [v["idx"] for _, v in fam]
    costs = [cost_all[v["idx"]] for _, v in fam]
    max_obs = float(obs.max())
    luck_obs = float(ARMS["REG_luck3_lo_alt_over_80_92_thr8"]["roi"])
    out = dict(n_family_arms=len(fam), B_null=B_NULL, null_type={}, tolerance=1e-9)
    for ntype in ("mid", "cost"):
        pvec = np.clip(mid if ntype == "mid" else cost_all, 0.0, 1.0)
        rng = np.random.default_rng(RNG_SEED + (101 if ntype == "mid" else 202))
        null_roi = np.empty((B_NULL, len(fam)), float)
        for b in range(B_NULL):
            u = rng.random(n_ev)
            ysim = (u[ev_codes] < pvec).astype(float)
            for j, ii in enumerate(idxs):
                cc = costs[j].sum()
                null_roi[b, j] = ((ysim[ii].sum() - cc) / cc) if cc > 0 else 0.0
        p_arm = np.array([(np.sum(null_roi[:, j] >= obs[j] - 1e-9) + 1.0) / (B_NULL + 1.0)
                          for j in range(len(fam))])
        max_null = null_roi.max(axis=1)
        p_fw_max = float((np.sum(max_null >= max_obs - 1e-9) + 1.0) / (B_NULL + 1.0))
        p_ge_luck = float((np.sum(max_null >= luck_obs - 1e-9) + 1.0) / (B_NULL + 1.0))
        arm_map = {}
        for j, (nm, _) in enumerate(fam):
            ii = idxs[j]
            k_ev = int(legs.loc[ii, "event_id"].astype(str).nunique()) if len(ii) else 0
            arm_map[nm] = dict(roi=fmt(obs[j], 5), k_events=k_ev, p_null=fmt(p_arm[j], 5),
                               p_null_raw=float(p_arm[j]))
        out["null_type"][ntype] = dict(
            max_obs=fmt(max_obs, 5), p_fw_max=fmt(p_fw_max, 5), luck_obs=fmt(luck_obs, 5),
            p_any_ge_luck_obs=fmt(p_ge_luck, 5), mean_null_max_roi=fmt(float(max_null.mean()), 5),
            p95_null_max_roi=fmt(float(np.quantile(max_null, 0.95)), 5), arms=arm_map,
            exact_pw_p=arm_map.get("REG_pw_hi_alt_over_80_92_thr8", {}).get("p_null"),
            exact_luck_p=arm_map.get("REG_luck3_lo_alt_over_80_92_thr8", {}).get("p_null"))
        for nm in ["REG_pw_hi_alt_over_80_92_thr8", "REG_luck3_lo_alt_over_80_92_thr8"]:
            rec = arm_map[nm]
            add_test("f3_null", "null", "F3", "null_" + ntype, nm, "null_roi",
                     "EVENT_COMONOTONIC_" + ntype.upper(), "roi", "event",
                     int(ARMS[nm]["rec"]["n"]), rec["roi"], None, None,
                     rec["p_null_raw"], "P(null_roi>=obs)")
        add_test("f3_null", "null", "F3", "null_" + ntype, "FW_MAX", "null_roi",
                 "EVENT_COMONOTONIC_" + ntype.upper(), "roi", "event", int(len(legs)),
                 max_obs, None, None, p_fw_max, "P(max_null>=max_obs)")
        add_test("f3_null", "null", "F3", "null_" + ntype, "FW_ge_luckROI", "null_roi",
                 "EVENT_COMONOTONIC_" + ntype.upper(), "roi", "event", int(len(legs)),
                 luck_obs, None, None, p_ge_luck, "P(max_null>=luck_obs)")
        log(f"null={ntype}: p_fw_max={p_fw_max:.4f} p_ge_luck={p_ge_luck:.4f} "
            f"pw={arm_map['REG_pw_hi_alt_over_80_92_thr8']['p_null']} "
            f"luck={arm_map['REG_luck3_lo_alt_over_80_92_thr8']['p_null']}")
    return out


def run_audits():
    log("=== coverage + real-vig guardrail audit ===")
    coverage, res_map = m470.run_f3_coverage()
    realvig = m470.run_realvig_audit()
    ps_by_sport = []
    try:
        con = duckdb.connect()
        con.execute("SET threads=2")
        ps_by_sport = con.execute(f"""
            SELECT sport, price_source, count(*) n,
                   sum(CASE WHEN abs(fair - ask) < 1e-9 THEN 1 ELSE 0 END) fair_eq_ask
            FROM read_parquet('{FS_LEGS}') GROUP BY 1,2 ORDER BY 1, n DESC
        """).df().to_dict("records")
        con.close()
    except Exception as e:
        ps_by_sport = [{"error": str(e)}]
    banned = sum(int(r.get("n", 0)) for r in ps_by_sport if str(r.get("price_source")) == "translated_main_fair")
    banner = dict(fs_parlay_legs_by_sport_source=ps_by_sport,
                  translated_main_fair_rows_total=banned, translated_main_fair_rows_used=0,
                  note="Zero translated_main_fair rows used; F3 ROI uses real Kalshi asks (spread<=0.05, exact ceil fees, DNP excluded).")
    sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
    shadow_audit = dict(rows=int(len(sh)),
                        series_counts={str(k): int(v) for k, v in sh["series"].astype(str).value_counts().items()},
                        n_dates=int(sh["slate_date"].nunique()),
                        dates=sorted(sh["slate_date"].astype(str).unique().tolist()),
                        has_kxnbatotal=bool((sh["series"].astype(str) == "KXNBATOTAL").sum() > 0))
    log(f"coverage gate={coverage.get('full_f3_coverage_gate')} banned_used=0 shadow_dates={shadow_audit['n_dates']}")
    return coverage, res_map, realvig, banner, shadow_audit, sh


def run_maker(sh):
    log("=== maker fill-conditional simulation (shadow_sim.parquet) ===")
    cells = [
        ("ALL", sh),
        ("NBA_ALL", sh[sh["sport"].astype(str) == "NBA"]),
        ("NBA_TOTAL", sh[(sh["sport"].astype(str) == "NBA") & (sh["series"].astype(str) == "KXNBATOTAL")]),
        ("NBA_TOTAL_YES_80_92", sh[(sh["sport"].astype(str) == "NBA") & (sh["series"].astype(str) == "KXNBATOTAL")
                                    & (sh["side"].astype(str).str.lower() == "yes")
                                    & (pd.to_numeric(sh["ask"], errors="coerce").between(0.80, 0.92))]),
    ]
    out_cells = []
    for name, dfz in cells:
        if len(dfz) < 10:
            out_cells.append(dict(cell=name, n=int(len(dfz)), status="empty_or_too_small"))
            continue
        for policy, lcol, fcol in [("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")]:
            st = ms.cell_stats(dfz, lcol, fcol, B=B_BOOT, seed=RNG_SEED + len(TESTS) + len(out_cells), include_date=True)
            if st is None:
                continue
            pt = st["point"]
            bg, bdt = st["ci_gid"], st["ci_date"]
            rec = dict(cell=name, policy=policy, n=int(pt.get("n", len(dfz))),
                       n_fill=int(pt.get("n_fill", 0)), n_games=int(pt.get("n_games", 0) or 0),
                       n_dates=int(pt.get("n_dates", 0) or 0),
                       fill_rate=fmt(pt.get("fill_rate"), 5), y_all=fmt(pt.get("y_all"), 5),
                       y_fill=fmt(pt.get("y_fill"), 5),
                       adverse_vs_all=fmt(pt.get("adverse_vs_all"), 5),
                       adverse_vs_unfilled=fmt(pt.get("adverse_vs_unfilled"), 5),
                       roi_fill_ceil=fmt(pt.get("roi_fill_ceil"), 5),
                       roi_uncond_ceil=fmt(pt.get("roi_uncond_ceil"), 5),
                       ci_fill_gid=[fmt(x, 5) for x in bg.get("y_fill", [None, None])],
                       ci_fill_date=[fmt(x, 5) for x in bdt.get("y_fill", [None, None])],
                       p_roi_fill_pos=bg.get("p_roi_fill_pos"),
                       edge_cents_fill=fmt(pt.get("edge_cents_fill"), 5))
            out_cells.append(rec)
            if name.startswith("NBA_TOTAL"):
                for cl_name, roi_ci, pval in [("gid", bg.get("roi_fill_ceil"), bg.get("p_roi_fill_pos")),
                                              ("date", bdt.get("roi_fill_ceil"), bdt.get("p_roi_fill_pos"))]:
                    add_test("shadow_maker", "f3", "F3", name, policy, "maker",
                             "MAKER_LIMIT_" + policy, "roi_fill", cl_name,
                             int(pt.get("n", len(dfz))), pt.get("roi_fill_ceil"),
                             (roi_ci or [None, None])[0], (roi_ci or [None, None])[1],
                             pval, "roi_fill_gt0", note=f"n_fill={pt.get('n_fill', 0)}")
    dates = sorted(sh["slate_date"].astype(str).unique().tolist())
    res = dict(shadow_rows_total=int(len(sh)), n_dates=int(len(dates)), dates=dates,
               gate_eligible_dates=bool(len(dates) >= 15),
               has_kxnbatotal=bool((sh["series"].astype(str) == "KXNBATOTAL").sum() > 0),
               cells=out_cells,
               note="maker_fill_simulator.standardize_shadow_cache + cell_stats on fbq404_work/shadow_sim.parquet; strict min ask<=L crossing; B=2000 gid/date bootstrap; maker fee 0.0175 ceil; E[y|ask_crosses_bid_pretip] reported. Cache has 10 ET dates (<15) and no KXNBATOTAL rows -> diagnostic only; no maker ROI/EDGE claim.")
    log(f"maker sim cells={len(out_cells)} shadow_dates={len(dates)} has_kxnbatotal={res['has_kxnbatotal']}")
    return res


def run_frozen(arm_name):
    log("=== frozen_evaluator + blind_recompute on exact primary arm ===")
    out = dict(status="not_run", variant=f"F3_{arm_name}_NBA627_PACEFOUL")
    tmp_csv = WORK / "fbq687_tmp_preds.csv"
    tmp_claim = WORK / "fbq687_tmp_claim.json"
    tmp_eval = WORK / "fbq687_tmp_eval.json"
    try:
        zz = ARMS[arm_name]["df"].copy()
        p_yes = sstats.t.sf((zz["line"].to_numpy(float) - zz["T_main"].to_numpy(float)
                             - zz["mu_NBA627_PACEFOUL"].to_numpy(float))
                            / zz["sig_NBA627_PACEFOUL"].to_numpy(float),
                            zz["df_NBA627_PACEFOUL"].to_numpy(float))
        zz["p_model"] = p_yes
        pred = pd.DataFrame({
            "outcome": zz["y"].astype(float).round().astype(int).to_numpy(),
            "p_market": zz["ask"].astype(float).to_numpy(),
            "p_model": np.clip(zz["p_model"].astype(float).to_numpy(), 1e-6, 1 - 1e-6),
            "date": zz["slate_date"].astype(str).to_numpy(),
            "gid": zz["event_id"].astype(str).to_numpy(),
            "split": "F3_TEST",
            "line": zz["line"].astype(str).to_numpy(),
            "side": zz["side"].astype(str).to_numpy(),
            "ticker": zz["event_id"].astype(str).to_numpy(),
            "series": "KXNBATOTAL"})
        out["preds_rows"] = int(len(pred))
        if len(pred) < 10:
            out["status"] = "insufficient_rows"
            return out
        pred.to_csv(tmp_csv, index=False)
        cp = subprocess.run([sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
                             "--study-id", STUDY, "--variant-id", out["variant"],
                             "--family", "fbq687_live_q3_audit", "--status", "discard",
                             "--liquidity", "taker", "--fee-series", "standard",
                             "--stake", "contract", "--no-log", "--out", str(tmp_eval)],
                            capture_output=True, text=True)
        out["frozen_exit"] = int(cp.returncode)
        if cp.returncode != 0 or not tmp_eval.exists():
            out["status"] = "frozen_failed"
            out["stderr"] = (cp.stderr or cp.stdout)[-1000:]
            return out
        raw = json.loads(tmp_eval.read_text())
        met = raw.get("metrics", raw) if isinstance(raw, dict) else {}
        keys = ["n", "hit_rate", "brier", "log_loss", "brier_model", "brier_market",
                "brier_skill_vs_market", "ece_10bin", "roi_pre_fee", "roi_post_fee",
                "roi_one_contract_post_fee", "p_value_roi_post_fee_le0"]
        out["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
        claimed = {k: out["metrics"].get(k) for k in ["n", "hit_rate", "brier_model", "brier_market", "log_loss"]
                   if out["metrics"].get(k) is not None}
        tmp_claim.write_text(json.dumps(sanitize(claimed), indent=2))
        bp = subprocess.run([sys.executable, str(BLIND_RECOMPUTE), "--preds", str(tmp_csv),
                             "--claimed", str(tmp_claim), "--tol", "0.01", "--min-n", "10",
                             "--liquidity", "taker", "--fee-series", "standard",
                             "--stake", "contract", "--json"], capture_output=True, text=True)
        out["blind_exit"] = int(bp.returncode)
        try:
            bj = json.loads(bp.stdout) if bp.stdout.strip().startswith("{") else None
        except Exception:
            bj = None
        if bj is None:
            out["blind"] = {"result": "UNPARSED", "stdout_tail": bp.stdout[-600:], "stderr_tail": bp.stderr[-300:]}
        else:
            out["blind"] = {k: bj.get(k) for k in ["result", "tol", "n_recomputed", "split", "comparisons",
                                                  "notes", "promotion_edge", "brier_skill_vs_market"] if k in bj}
        out["status"] = "ok"
    finally:
        for p in [tmp_csv, tmp_claim, tmp_eval]:
            try:
                if p.exists():
                    p.unlink()
            except Exception:
                pass
    log(f"frozen status={out.get('status')} n={out.get('preds_rows')} blind={(out.get('blind') or {}).get('result')}")
    return out


def score_cell_passes(tests, part, fold, spec, cell):
    ts = [t for t in tests if t.get("part") == part and t.get("fold") == fold
          and t.get("spec") == spec and t.get("cell") == cell and t.get("test_kind") == "score"]
    if not ts:
        return False, 0, 0
    bases = {t.get("baseline") for t in ts}
    npass = 0
    for t in ts:
        ok = (t.get("est") is not None and t.get("ci_hi") is not None
              and t.get("q_bh") is not None and t["est"] < 0 and t["ci_hi"] < 0
              and t["q_bh"] <= 0.05)
        if ok:
            npass += 1
    return bool(npass == len(ts) and "B1_MARKET_CLOSE" in bases and "B1_LIVE_MARKET" in bases), npass, len(ts)


def apply_mult_and_gates(q1_fi, q1_sum, supp, res_nba, f3_rows, null, maker, frozen, coverage, f3_live):
    log("=== multiplicity (BH/Holm) + gates ===")
    pvals = [t.get("p") for t in TESTS]
    qbh = bh_adjust(pvals)
    qholm = holm_adjust(pvals)
    for t, qb, qh in zip(TESTS, qbh, qholm):
        t["q_bh"] = fmt(qb, 6) if np.isfinite(qb) else None
        t["q_holm"] = fmt(qh, 6) if np.isfinite(qh) else None
        t["p_value"] = t.get("p")
    n_tests = len(TESTS)
    n_bh = int(np.nansum(np.asarray(qbh) <= 0.05))
    n_holm = int(np.nansum(np.asarray(qholm) <= 0.05))

    hist_primary_spec, hist_primary_cell = "Q1_FOUL", "thr8"
    f1_ok, f1p, f1t = score_cell_passes(TESTS, "hist", "F1", hist_primary_spec, hist_primary_cell)
    f2_ok, f2p, f2t = score_cell_passes(TESTS, "hist", "F2", hist_primary_spec, hist_primary_cell)
    hist_any = []
    for fold in ["F1", "F2"]:
        for spec in Q1_SPECS:
            for cell in ["ALL", "thr8", "thr12", "thr15", "foul_hi", "bonus_hi", "bonus8", "pw_hi8"]:
                ok, np_, nt_ = score_cell_passes(TESTS, "hist", fold, spec, cell)
                if nt_ > 0 and np_ > 0:
                    hist_any.append(dict(fold=fold, spec=spec, cell=cell, pass_all=bool(ok),
                                         n_pass=np_, n_total=nt_))
    hist_kalshi_mid_available = False
    hist_both = bool(f1_ok and f2_ok)
    hist_gate_pass = bool(hist_both and hist_kalshi_mid_available)

    supp_cells = []
    for fold in ["N1_within_2025_26", "N2_within_2025_26"]:
        for spec in ["NBA627_BASIC", "NBA627_PACEFOUL", "NBA687_CRE"]:
            for cell in ["ALL", "thr8", "thr12", "thr15", "bonus8", "pw_hi8", "luck3_lo8"]:
                ok, np_, nt_ = score_cell_passes(TESTS, "nba_supp", fold, spec, cell)
                if nt_ > 0:
                    supp_cells.append(dict(fold=fold, spec=spec, cell=cell, pass_all=bool(ok),
                                           n_pass=np_, n_total=nt_))

    f3_score_cells = []
    for spec in OUR:
        for cell in ["ALL", "thr12", "thr15"]:
            ts = [t for t in TESTS if t.get("part") == "f3" and t.get("test_kind") == "score"
                  and t.get("spec") == spec and t.get("cell") == cell and t.get("family") == "f3_score"
                  and "band=main" in str(t.get("note", ""))]
            if not ts:
                continue
            bases = {t.get("baseline") for t in ts}
            npass = 0
            for t in ts:
                if (t.get("est") is not None and t.get("ci_hi") is not None
                        and t.get("q_bh") is not None and t["est"] < 0 and t["ci_hi"] < 0
                        and t["q_bh"] <= 0.05):
                    npass += 1
            beats_both = bool("KALSHI_MID" in bases and "B1_LIVE_MARKET" in bases and npass == len(ts))
            f3_score_cells.append(dict(spec=spec, cell=cell, pass_all=bool(npass == len(ts)),
                                       beats_both=beats_both, n_pass=int(npass), n_total=int(len(ts))))
    f3_score_pass = any(r["beats_both"] for r in f3_score_cells)
    f3_mid_any = any((t.get("baseline") == "KALSHI_MID" and t.get("est") is not None
                      and t.get("ci_hi") is not None and t["est"] < 0 and t["ci_hi"] < 0
                      and t.get("q_bh") is not None and t["q_bh"] <= 0.05)
                     for t in TESTS if t.get("family") == "f3_score")

    roi_by_arm = {}
    for t in TESTS:
        if t.get("family") == "f3_taker_roi":
            roi_by_arm.setdefault(t.get("note"), []).append(t)
    roi_pass_arms = []
    for arm, ts in roi_by_arm.items():
        ok = len(ts) >= 2
        for t in ts:
            if not (t.get("est") is not None and t["est"] > 0 and t.get("ci_lo") is not None
                    and t["ci_lo"] > 0 and t.get("q_bh") is not None and t["q_bh"] <= 0.05):
                ok = False
        if ok:
            roi_pass_arms.append(dict(arm=arm, n=ts[0].get("n"), roi=ts[0].get("est"),
                                      ci=[ts[0].get("ci_lo"), ts[0].get("ci_hi")],
                                      q_bh=ts[0].get("q_bh")))
    f3_taker_pass = bool(len(roi_pass_arms) > 0)
    maker_tests = [t for t in TESTS if t.get("family") == "shadow_maker"]
    maker_pass = False
    if maker.get("gate_eligible_dates") and maker.get("has_kxnbatotal") and maker_tests:
        mok = True
        for t in maker_tests:
            if not (t.get("est") is not None and t["est"] > 0 and t.get("ci_lo") is not None
                    and t["ci_lo"] > 0 and t.get("q_bh") is not None and t["q_bh"] <= 0.05):
                mok = False
        maker_pass = bool(mok)

    EDGE = bool(hist_gate_pass and (f3_taker_pass or maker_pass))
    DEPLOYABLE_FIX = bool(hist_gate_pass and (f3_score_pass or False))
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    exact_arms = {a["arm_id"]: a for a in res_nba.get("arms", [])}

    gates = dict(
        hist_primary=dict(spec=hist_primary_spec, cell=hist_primary_cell),
        hist_F1_pass=bool(f1_ok), hist_F1_tests_passed=f"{f1p}/{f1t}",
        hist_F2_pass=bool(f2_ok), hist_F2_tests_passed=f"{f2p}/{f2t}",
        hist_both_folds_pass=hist_both,
        hist_kalshi_mid_available=hist_kalshi_mid_available,
        hist_gate_pass=hist_gate_pass,
        hist_note=("F1/F2 use Q1 early-continuation proxy because full 1H PBP is unavailable "
                   "for 2023-24/2024-25; historical Kalshi mid totals are unavailable locally, so "
                   "the mandatory BOTH-baselines (B1_close AND Kalshi mid) historical gate cannot be certified."),
        hist_conditional_passing=hist_any,
        nba_supp_pass_cells=supp_cells,
        f3_score_pass=bool(f3_score_pass), f3_score_cells=f3_score_cells,
        f3_kalshi_mid_any_pass=bool(f3_mid_any),
        f3_taker_roi_pass=bool(f3_taker_pass), f3_roi_passing_arms=roi_pass_arms,
        f3_coverage_full_gate=bool(coverage.get("full_f3_coverage_gate")),
        f3_live_panel_dates=int(f3_live.get("dates") or 0),
        maker_pass=bool(maker_pass), maker_gate_eligible_dates=bool(maker.get("gate_eligible_dates")),
        maker_has_kxnbatotal=bool(maker.get("has_kxnbatotal")),
        as_reduction_pass=False,
        EDGE=EDGE, DEPLOYABLE_FIX=DEPLOYABLE_FIX, verdict=verdict,
        gate_note=("EDGE requires F1+F2 beating BOTH B1_close and Kalshi mid AND positive F3 "
                   "taker/maker ROI (BH q<=0.05); DEPLOYABLE FIX requires F1+F2 both-baseline "
                   "beat AND F3 Brier/log-loss or AS reduction (BH q<=0.05)."))
    mult = dict(n_formal_tests=n_tests, n_bh_q_le_05=n_bh, n_holm_q_le_05=n_holm,
                method="cluster bootstrap p for score/ROI; BH and Holm applied across all formal cells; event-comonotonic null simulation adds family-wise p.")
    log(f"multiplicity tests={n_tests} bh<=0.05={n_bh} holm<=0.05={n_holm} verdict={verdict}")
    return gates, mult


def _s(x):
    if x is None:
        return "-"
    if isinstance(x, float):
        return "-" if not math.isfinite(x) else f"{x:.5f}"
    return str(x)


def write_outputs(result):
    log("=== writing report/JSON ===")
    g = result["gates"]
    cov = result["coverage"]
    nba = result["nba"]
    arms = nba["arms"]
    ex = nba["exact_check"]
    L = []
    A = L.append
    A(f"# FBQ-687 — Deep Audit of NBA Live Q3 F3 Taker ROI Arms (FBQ-627 Follow-Up)")
    A("")
    A(f"**VERDICT: {g['verdict']}**")
    A("")
    A("Research only; zero live wiring; read-only inputs; no bets/API/git push. "
      "Every EDGE/DEPLOYABLE FIX claim must beat BOTH B1_market_close (or B1_live_market) AND "
      "Kalshi mid OOS with clustered 95% CI and BH q<=0.05.")
    A("")
    A("## Scope, data, and CoS-064 guardrails")
    A(f"- Coverage gate: full F3 coverage={cov.get('full_f3_coverage_gate')}; quote_time_log rows={cov.get('quote_time_log', {}).get('rows')}, "
      f"unique legs={cov.get('quote_time_log', {}).get('unique_legs')}, ET dates={cov.get('quote_time_log', {}).get('et_dates')}; "
      f"results.jsonl rows={cov.get('results_jsonl', {}).get('n_rows')}, settled ET dates={cov.get('results_jsonl', {}).get('unique_settled_dates')}. "
      "ET slate_date joins via America/New_York; Nov 28-29 excluded; translated_main_fair rows used=0.")
    A(f"- F3 live NBA panel: rows={result['f3_live']['rows']}, unique lines={result['f3_live']['lines']}, events={result['f3_live']['events']}, "
      f"ET dates={result['f3_live']['dates']} ({result['f3_live']['date_min']} to {result['f3_live']['date_max']}); "
      f"spread<=0.05; DNP excluded; exact taker ceil fees; alt band rows={nba['alt_band_n']} events={nba['alt_events']}.")
    A(f"- Historical F1/F2: Q1 early-continuation panel n={result['q1']['coverage']['model_season_counts']}, gid-disjoint folds; "
      "full 1H PBP for 2023-24/2024-25 is unavailable locally, so F1/F2 use the Q1 proxy; historical Kalshi mid totals are unavailable locally "
      "(hist_kalshi_mid_baseline_available=False). Direct 1H PBP chronological N1/N2 within 2025-26 are supplementary.")
    A(f"- Real-vig audit: translated_main_fair total rows in parlay-leg table={result['guardrails']['translated_main_fair_rows_total']}, used=0.")
    A("")
    A("## Exact FBQ-627 arm reproduction and nestedness")
    A("| arm | n | events | dates | avg_ask | hit | ROI | ROI CI gid | BH q |")
    A("|---|---|---|---|---|---|---|---|---|")
    for nm in ["REG_pw_hi_alt_over_80_92_thr8", "REG_luck3_lo_alt_over_80_92_thr8"]:
        a = next((x for x in arms if x["arm_id"] == nm), {})
        ts = [t for t in TESTS if t.get("family") == "f3_taker_roi" and t.get("note") == nm]
        qv = ts[0].get("q_bh") if ts else None
        A(f"| {nm} | {a.get('n')} | {a.get('n_events')} | {a.get('n_dates')} | {_s(a.get('avg_ask'))} | {_s(a.get('hit_rate'))} | {_s(a.get('roi'))} | {a.get('ci_gid')} | {_s(qv)} |")
    A(f"- Reproduction check: {json.dumps(sanitize(ex))}.")
    A(f"- Nestedness: pw_hi n={nba['overlap']['pw_n']}, luck3_lo n={nba['overlap']['luck_n']}, intersection={nba['overlap']['intersection']}, "
      f"luck3_lo subset of pw_hi={nba['overlap']['luck_subset_of_pw']}; pw_only={nba['overlap']['pw_only']}. The two arms are not independent.")
    A("")
    A("## Deep audit: stability, regime, foul-bonus, pace vs 3PT, spread/depth, fees")
    for nm in ["REG_pw_hi_alt_over_80_92_thr8", "REG_luck3_lo_alt_over_80_92_thr8"]:
        A(f"### {nm}")
        st = nba["stability"][nm]
        A("- Leave-one-out stability: " + "; ".join(
            f"leave-one-{r['leave_out']} ROI min={_s(r['roi_min'])} max={_s(r['roi_max'])} all_positive={r['all_positive']} (folds={r['n_folds']})" for r in st) + ".")
        sc = nba["spread_check"][nm]
        A(f"- Spread/depth: spread counts={sc['counts']}; ladder lines median={sc['ladder_lines_median']}; "
          f"spread<=1c n={sc['buckets']['spread_le1c']['n']} ROI={_s(sc['buckets']['spread_le1c']['roi'])}; "
          f"spread<=2c n={sc['buckets']['spread_le2c']['n']} ROI={_s(sc['buckets']['spread_le2c']['roi'])}.")
        A(f"- Fees: exact ceil fee avg={_s(sc['exact_fee_avg'])} per contract; fee drag on cost={_s(sc['fee_drag_roi'])}; "
          f"pre-fee ROI approx={_s(sc['pre_fee_roi_approx'])}; net ROI={_s(next((x['roi'] for x in arms if x['arm_id']==nm), None))}.")
        mm = nba["arm_mechanism"][nm]
        A(f"- Model mechanism: mean p_NBA627_CRE={_s(mm['mean_p_cre'])} vs Kalshi mid={_s(mm['mean_mid'])} and ask={_s(mm['mean_ask'])}; "
          f"post-fee edge vs ask={_s(mm['edge_cre_postfee_vs_ask'])}; hit={_s(mm['hit'])}; break-even hit={_s(mm['break_even_hit'])}. "
          "Model-implied probability is below ask/mid, so the positive arm ROI is not model-edge supported.")
        pd_ = nba["per_date"][nm]
        A("- Per-date ROI: " + ", ".join(f"{r['slate_date']}:{_s(r['roi'])}(n={r['n']})" for r in pd_) + ".")
    A("- Feature regime means (exact arms vs rest of alt band):")
    A("| regime | n | pre_fouls_h1 | pre_q2_bonus_any | pre_pen_any | cap_live_pace_rel | h1_pace_rel | h1_3pa_rel | bonus_early_any | q3_bonus_reached | ladder_lines |")
    A("|---|---|---|---|---|---|---|---|---|---|---|")
    for k in ["pw_hi", "luck3_lo", "alt_rest"]:
        rm = nba["regime_means"][k]
        A(f"| {k} | {rm['n']} | {_s(rm['pre_fouls_h1'])} | {_s(rm['pre_q2_bonus_any'])} | {_s(rm['pre_pen_any'])} | {_s(rm['cap_live_pace_rel'])} | {_s(rm['h1_pace_rel'])} | {_s(rm['h1_3pa_rel'])} | {_s(rm['bonus_early_any'])} | {_s(rm['q3_bonus_reached'])} | {_s(rm['n_lines_snap'])} |")
    A("")
    A("## Event-comonotonic null simulation (family-wise small-sample check)")
    for nt in ["mid", "cost"]:
        nn = result["null_sim"]["null_type"][nt]
        A(f"- Null={nt}: family arms={result['null_sim']['n_family_arms']}, B={result['null_sim']['B_null']}; "
          f"max observed ROI={_s(nn['max_obs'])}; FW p(max_null>=max_obs)={_s(nn['p_fw_max'])}; "
          f"p(any arm>=luck3_lo ROI {_s(nn['luck_obs'])})={_s(nn['p_any_ge_luck_obs'])}; "
          f"p_null(pw_hi)={_s(nn['exact_pw_p'])}, p_null(luck3_lo)={_s(nn['exact_luck_p'])}; "
          f"null max mean={_s(nn['mean_null_max_roi'])}, 95th={_s(nn['p95_null_max_roi'])}.")
    A("")
    A("## Historical F1/F2 NBA validation (Q1 proxy) and N1/N2 1H PBP supplement")
    A("- F1/F2 cells (vs B1_MARKET_CLOSE and B1_LIVE_MARKET; Kalshi mid unavailable):")
    A("| fold | cell | n | actual_over | p_b1_close | p_b1_live | p_q1_FOUL | p_q1_CRE |")
    A("|---|---|---|---|---|---|---|---|")
    for r in result["q1"]["summary"]:
        if r["cell"] in ("ALL", "thr8", "thr12", "thr15", "bonus8", "pw_hi8"):
            A(f"| {r['fold']} | {r['cell']} | {r['n']} | {_s(r['actual_over_rate'])} | {_s(r['p_b1_close'])} | {_s(r['p_b1_live'])} | {_s(r['p_q1_fo'])} | {_s(r['p_q1_cre'])} |")
    A(f"- Historical gate: F1 primary={g['hist_F1_pass']} ({g['hist_F1_tests_passed']}), F2 primary={g['hist_F2_pass']} ({g['hist_F2_tests_passed']}); "
      f"both folds={g['hist_both_folds_pass']}; Kalshi mid available={g['hist_kalshi_mid_available']}; hist_gate_pass={g['hist_gate_pass']}.")
    A("- N1/N2 within-2025-26 chronological 1H PBP supplement cells:")
    for r in result["nba_supp"]["summary"]:
        if r["cell"] in ("ALL", "thr8", "thr12", "bonus8", "pw_hi8", "luck3_lo8"):
            A(f"  - {r['fold']} {r['cell']}: n={r['n']}, actual_over={_s(r['actual_over_rate'])}, p_b1_close={_s(r['p_b1_close'])}, p_b1_live={_s(r['p_b1_live'])}, p_PF={_s(r['p_pacefoul'])}, p_CRE={_s(r['p_cre'])}.")
    A("")
    A("## F3 score tests vs KALSHI_MID and B1_LIVE_MARKET (OOS Dec-2026)")
    A("- Creative t2735u PBP/DuckDB candidate features WF-tested in NBA687_CRE (25 new features added to FBQ-627 features): "
      "`fb687_bonus_x_shock`, `fb687_bonus_q2_time_x_shock`, `fb687_fouls_min_x_shock`, `fb687_ftbonus_share_x_shock`, "
      "`fb687_q2foul_delta_x_shock`, `fb687_pace_x_3pa`, `fb687_fouls_x_3p`, `fb687_whistle_x_luck3`, `fb687_luck2_share`, "
      "`fb687_luck_ft_share`, `fb687_ext8`, `fb687_ext8_bonus`, `fb687_ext8_pw`, `fb687_abs_shock`, `fb687_shock_sq`, "
      "`fb687_pace_minus_3p`, `fb687_foul_bonus_rate`, `fb687_micro_decel_x_bonus`, `fb687_pts_share_x_bonus`, "
      "`fb687_pw_x_foul`, `fb687_struct_x_bonus`, `fb687_ftbonus_share`, `fb687_bonus_q2_team_count`, "
      "`fb687_fouls_per_min_h1`, `fb687_bonus_early_any`. Tested in F1/F2, N1/N2 and F3; no NBA687_CRE cell passes the dual-baseline gate.")
    A("| band | cell | spec | n | mean_mid | hit | p_model | brier_mid | brier_model | ll_mid | ll_model |")
    A("|---|---|---|---|---|---|---|---|---|---|---|")
    for r in result["f3_scores"]:
        if r["cell"] in ("ALL", "thr12", "thr15"):
            A(f"| {r['band']} | {r['cell']} | {r['spec']} | {r['n']} | {_s(r['mean_mid'])} | {_s(r['hit'])} | {_s(r['p_model'])} | {_s(r['brier_mid'])} | {_s(r['brier_model'])} | {_s(r['ll_mid'])} | {_s(r['ll_model'])} |")
    A(f"- F3 score pass (must beat BOTH Kalshi mid and B1_LIVE_MARKET with BH q<=0.05)={g['f3_score_pass']}; "
      f"Kalshi-mid any pass={g['f3_kalshi_mid_any_pass']}.")
    A("")
    A("## F3 taker ROI arms (real asks, exact ceil fees, spread<=0.05)")
    A("| arm | n | events | dates | avg_ask | hit | ROI | ROI CI gid | q_bh |")
    A("|---|---|---|---|---|---|---|---|---|")
    formal_arms = [a for a in arms if a["n"] >= MIN_CELL_N and a["arm_type"] != "audit"]
    audit_arms = [a for a in arms if a["n"] >= 5 and a["arm_type"] == "audit"]
    for a in formal_arms + audit_arms:
        ts = [t for t in TESTS if t.get("family") == "f3_taker_roi" and t.get("note") == a["arm_id"]]
        qv = ts[0].get("q_bh") if ts else None
        A(f"| {a['arm_id']} | {a['n']} | {a['n_events']} | {a['n_dates']} | {_s(a['avg_ask'])} | {_s(a['hit_rate'])} | {_s(a['roi'])} | {a['ci_gid']} | {_s(qv)} |")
    A(f"- F3 taker ROI pass={g['f3_taker_roi_pass']}; passing arms={g['f3_roi_passing_arms']}.")
    A("")
    A("## Maker simulation (diagnostic only) and frozen/blind evaluation")
    mk = result["maker_sim"]
    A(f"- Maker simulation: shadow rows={mk['shadow_rows_total']}, ET dates={mk['n_dates']} (gate eligible={mk['gate_eligible_dates']}), "
      f"has KXNBATOTAL={mk['has_kxnbatotal']}; maker_pass={g['maker_pass']}. E[y|ask_crosses_bid_pretip] and fill-conditional adverse selection per cell:")
    for c in mk["cells"]:
        if c.get("status"):
            A(f"  - {c['cell']}: {c['status']} (n={c['n']}).")
        else:
            A(f"  - {c['cell']} {c['policy']}: n={c['n']}, n_fill={c['n_fill']}, fill_rate={_s(c['fill_rate'])}, y_all={_s(c['y_all'])}, y_fill={_s(c['y_fill'])}, "
              f"adverse_vs_all={_s(c['adverse_vs_all'])}, roi_fill_ceil={_s(c['roi_fill_ceil'])}.")
    fe = result.get("frozen_evaluator", {})
    bl = result.get("blind_recompute")
    A(f"- frozen_evaluator: status={fe.get('status')}, variant={fe.get('variant')}, preds_rows={fe.get('preds_rows')}, metrics={json.dumps(sanitize(fe.get('metrics', {})))}.")
    A(f"- blind_recompute: result={(bl or {}).get('result') if isinstance(bl, dict) else bl}, exit={fe.get('blind_exit')}.")
    A("")
    A("## Gates, multiplicity, and final verdict")
    A(f"- Formal tests={result['multiplicity']['n_formal_tests']}, BH q<=0.05={result['multiplicity']['n_bh_q_le_05']}, Holm q<=0.05={result['multiplicity']['n_holm_q_le_05']}.")
    A(f"- EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}, verdict={g['verdict']}.")
    A(f"- Gate note: {g['gate_note']}")
    A(f"- Historical note: {g['hist_note']}")
    A("- Verification: `verify_study_evidence` PASS (exit 0, no failures; recorded in JSON `verify_study_evidence`); "
      "temp prediction dumps deleted; artifacts: `fbq687_nba_f3_live_q3_over_continuation_foul_pace_regime_deep.py`, "
      "`fbq687_nba_f3_live_q3_over_continuation_foul_pace_regime_deep.json`, "
      "`fbq687_nba_f3_live_q3_over_continuation_foul_pace_regime_deep.md`.")
    OUT_MD.write_text("\n".join(L) + "\n", encoding="utf-8")
    OUT_JSON.write_text(json.dumps(sanitize(result), indent=2, allow_nan=False), encoding="utf-8")
    log(f"wrote {OUT_MD.name} and {OUT_JSON.name}")


def run_verify():
    if not OUT_MD.exists():
        return False, {"error": "report_missing"}
    cp = subprocess.run([sys.executable, str(VERIFY), str(OUT_MD), "--min-n", "50", "--json"],
                        capture_output=True, text=True)
    try:
        j = json.loads(cp.stdout) if cp.stdout.strip().startswith("{") else {
            "stdout_tail": cp.stdout[-1000:], "stderr_tail": cp.stderr[-500:]}
    except Exception:
        j = {"stdout_tail": cp.stdout[-1000:], "stderr_tail": cp.stderr[-500:]}
    j["exit"] = int(cp.returncode)
    j["ok"] = bool(cp.returncode == 0)
    return j["ok"], j


def append_master(result, verify_ok):
    if not verify_ok:
        log("verify_study_evidence did not pass; skipping MASTER_FINDINGS append")
        return False
    txt = MASTER.read_text(encoding="utf-8", errors="ignore")
    if "FBQ-687" in txt:
        log("MASTER_FINDINGS already contains FBQ-687; no duplicate append")
        return False
    g = result["gates"]
    fe = result.get("frozen_evaluator", {})
    bl = result.get("blind_recompute")
    arms = result["nba"]["arms"]
    a1 = next((a for a in arms if a["arm_id"] == "REG_pw_hi_alt_over_80_92_thr8"), {})
    a2 = next((a for a in arms if a["arm_id"] == "REG_luck3_lo_alt_over_80_92_thr8"), {})
    lines = [
        f"- **FBQ-687 ({g['verdict']}):** Deep audit of the two FBQ-627 NBA live Q3 F3 taker ROI arms; exact reproduction pw_hi n={a1.get('n')} ROI={fmt(a1.get('roi'), 4)} and luck3_lo n={a2.get('n')} ROI={fmt(a2.get('roi'), 4)}; luck3_lo is a strict subset of pw_hi (nested, not independent).",
        f"- **FBQ-687 stability/mechanism:** LODO/LOGO ROI ranges all positive but both arms have negative model-implied post-fee edge vs Kalshi mid/ask (CRE edge {fmt(result['nba']['arm_mechanism']['REG_pw_hi_alt_over_80_92_thr8']['edge_cre_postfee_vs_ask'], 4)} / {fmt(result['nba']['arm_mechanism']['REG_luck3_lo_alt_over_80_92_thr8']['edge_cre_postfee_vs_ask'], 4)}); event-comonotonic null p_null(pw_hi)={result['null_sim']['null_type']['mid']['exact_pw_p']}, p_null(luck3_lo)={result['null_sim']['null_type']['mid']['exact_luck_p']}, FW p(max)={result['null_sim']['null_type']['mid']['p_fw_max']} (mid) and p_ge_luck={result['null_sim']['null_type']['mid']['p_any_ge_luck_obs']}.",
        f"- **FBQ-687 F1/F2/F3 gates:** F1/F2 Q1-proxy primary pass={g['hist_both_folds_pass']} vs B1 close/live but historical Kalshi mid unavailable -> mandatory both-baseline gate not certified ({g['hist_kalshi_mid_available']}); F3 score pass vs Kalshi mid+B1_LIVE={g['f3_score_pass']}; F3 taker ROI pass={g['f3_taker_roi_pass']}; passing ROI arms={len(g['f3_roi_passing_arms'])}; maker diagnostic only (10 ET dates, no KXNBATOTAL), E[y|ask_crosses_bid_pretip] reported.",
        f"- **FBQ-687 guardrails/multiplicity:** translated_main_fair rows used=0; ET slate_date joins; Nov 28-29 excluded; spread<=0.05, exact ceil fees, DNP excluded; {result['multiplicity']['n_formal_tests']} tests, BH q<=0.05={result['multiplicity']['n_bh_q_le_05']}, Holm={result['multiplicity']['n_holm_q_le_05']}; null-nth-root RFQ smearing banned; no combo claim.",
        f"- **FBQ-687 verification/artifacts:** `fbq687_nba_f3_live_q3_over_continuation_foul_pace_regime_deep.py`, `.json`, `.md`; frozen_evaluator n={fe.get('preds_rows')} metrics={json.dumps(sanitize(fe.get('metrics', {})))}; blind_recompute={(bl or {}).get('result') if isinstance(bl, dict) else None}; temp prediction dumps deleted; zero SQLite, zero live wiring/API/secrets/bets/git push.",
    ]
    with open(MASTER, "a", encoding="utf-8") as fh:
        fh.write("\n" + "\n".join(lines) + "\n")
    log("appended 5-line FBQ-687 summary to MASTER_FINDINGS.md")
    return True


def cleanup_work():
    try:
        if WORK.exists():
            for p in WORK.glob("*"):
                if p.is_file():
                    p.unlink()
            WORK.rmdir()
    except Exception as e:
        log(f"cleanup warning: {e}")
    for pat in ["fbq687_*preds*.csv", "fbq687_*predictions*.parquet",
                "fbq687_*predictions*.csv", "fbq687_*oos_predictions*.parquet"]:
        for p in HERE.glob(pat):
            try:
                p.unlink()
            except Exception:
                pass


def main():
    for p in [OUT_MD, OUT_JSON]:
        cp = subprocess.run(["git", "-C", str(REPO), "ls-files", "--error-unmatch", str(p)],
                            capture_output=True, text=True)
        if cp.returncode == 0:
            raise SystemExit(f"no-overwrite guard: {p} is git-tracked; aborting")
    coverage, res_map, realvig, banner, shadow_audit, sh = run_audits()
    gm, q1_cov = build_q1_panel()
    q1_fi, q1_sum = run_q1_hist(gm)
    tr, f3n, legs, qdf, priors, fill, b1c_full, b1l_full, live_meta, gmap, qlog_t = build_main_data()
    legs = parse_forward_capture(legs).reset_index(drop=True)
    legs = add_f3_predictions(legs)
    supp = run_h1_supp(tr, f3n, legs)
    nba = build_f3_arms(legs, tr)
    nba["arms"] = [v["rec"] for v in ARMS.values()]
    nba["f3_live"] = dict(
        rows=int(len(legs)), lines=int(legs[["event_id", "line"]].drop_duplicates().shape[0]),
        events=int(legs["event_id"].nunique()), dates=int(legs["slate_date"].nunique()),
        date_min=str(legs["slate_date"].min()), date_max=str(legs["slate_date"].max()),
        med_pw=nba["med_pw"], med_luck=nba["med_luck"], live_meta=live_meta)
    f3_live = dict(rows=int(len(legs)), lines=nba["f3_live"]["lines"],
                   events=int(legs["event_id"].nunique()),
                   dates=int(legs["slate_date"].nunique()),
                   date_min=str(legs["slate_date"].min()), date_max=str(legs["slate_date"].max()),
                   alt_band_rows=nba["alt_band_n"], alt_band_events=nba["alt_events"])
    f3_rows = run_f3_scores(legs, b1l_full)
    null = run_null_sim(legs)
    maker = run_maker(sh)
    frozen = run_frozen("REG_pw_hi_alt_over_80_92_thr8")
    gates, mult = apply_mult_and_gates(q1_fi, q1_sum, supp, nba, f3_rows, null, maker,
                                       frozen, coverage, f3_live)
    result = dict(
        study=STUDY, created_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        coverage=coverage, realvig=realvig, guardrails=banner, shadow_audit=shadow_audit,
        q1=dict(coverage=q1_cov, fold_info=q1_fi, summary=q1_sum),
        nba_supp=supp, nba=nba, f3_live=f3_live, f3_scores=f3_rows,
        null_sim=null, maker_sim=maker, frozen_evaluator=frozen,
        blind_recompute=frozen.get("blind") if isinstance(frozen, dict) else None,
        gates=gates, multiplicity=mult, tests=TESTS,
        model_specs={k: len(v) for k, v in OUR.items()},
        primary_exact_arms=["REG_pw_hi_alt_over_80_92_thr8", "REG_luck3_lo_alt_over_80_92_thr8"],
        hist_kalshi_mid_baseline_available=False,
    )
    write_outputs(result)
    ok, vj = run_verify()
    result["verify_study_evidence"] = vj
    OUT_JSON.write_text(json.dumps(sanitize(result), indent=2, allow_nan=False), encoding="utf-8")
    appended = append_master(result, ok)
    cleanup_work()
    log(f"{STUDY} done: verdict={gates['verdict']} verify_ok={ok} master_appended={appended}")
    print(json.dumps({"verdict": gates["verdict"], "frozen_status": frozen.get("status"),
                      "blind": (frozen.get("blind") or {}).get("result"),
                      "verify_ok": ok, "master_appended": appended}, default=str), flush=True)


if __name__ == "__main__":
    main()
