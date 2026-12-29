#!/usr/bin/env python3
"""FBQ-476: Coach Closing-Lineup Offense/Defense Swaps & Q4 Stagger Microstructure.

Predicting late-game stat ceilings/floors:
  - 75-92c YES floors and 35-65c underdog alt-props.
  - Incremental OOS lift on top of FBQ-458's soft-monotone 37-feature ridge,
    benchmarked vs closing market B1 / prior baselines across:
      F1 (2023-24 -> 2024-25), F2 (2023-24..2024-25 -> 2025-26),
      F3 (full 15+ ET slate_date Dec-2026 real Kalshi asks).

Research only. Read-only derived parquet/pkl/json + read-only SQLite ONLY via
file:<path>?mode=ro (data/odds_hist.db, shadow_quotes.db if present; this study
needs neither). No DB writes, no bets/APIs/secrets/live processes/live wiring,
no git push. Writes only inside research/freebuff_runs/.

CoS-064 guardrails enforced:
  1. NO synthetic-ask ROI: translated_main_fair rows are BANNED everywhere
     (zero usage). F1/F2 use real-vig consensus_main NBA only; F3 uses real
     Kalshi asks (spread<=0.05, exact ceil taker fee, DNP/scalar excluded).
  2. ET slate_date joins: game_start_utc -> America/New_York; nba_box UTC ->
     ET before joins; full 15+ ET date Dec-2026 quote_time_log + results.jsonl
     coverage required (23k+ legs); Nov 28-29 excluded.
  3. ANY maker ROI/EDGE claim uses maker_fill_simulator.py against
     fbq404_work/shadow_sim.parquet (strict min ask <= L at bid and bid+1c)
     so fill-conditional adverse selection is priced in.

Local compute: Python + NumPy + SciPy + pandas; compact JSON/MD output only.
"""
from __future__ import annotations

import gc
import glob
import importlib.util
import json
import math
import os
import re
import resource
import shutil
import subprocess
import time
import warnings
from datetime import datetime
from zoneinfo import ZoneInfo

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
os.environ.setdefault("NUMEXPR_NUM_THREADS", "1")

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit

warnings.filterwarnings("ignore")

T0 = time.time()


def log(msg):
    print(f"[{time.time()-T0:7.1f}s | RSS {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024:.0f}MB] {msg}", flush=True)


ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research", "freebuff_runs")
WORK = os.path.join(HERE, "fbq476_work")
os.makedirs(WORK, exist_ok=True)
LEGS_PATH = os.path.join(HERE, "fs_parlay_legs.parquet")
NBA_BASE_PATH = os.path.join(HERE, "fs_nba_base.parquet")
PHYS_PATH = os.path.join(ROOT, "research", "matchup_features", "physicality", "nba_physicality.parquet")
SHADOW_SIM_PATH = os.path.join(HERE, "fbq404_work", "shadow_sim.parquet")
FBQ410_PATH = os.path.join(HERE, "fbq410_cos065_nba_matchup_scheme_pace_rebound_locks.py")
FBQ458_SCRIPT = os.path.join(HERE, "fbq458_soft_rescue_fbq402_audit.py")
SIM_PATH = os.path.join(HERE, "maker_fill_simulator.py")
FROZEN_EVAL = os.path.join(HERE, "frozen_evaluator.py")
BLIND_RECOMPUTE = os.path.join(HERE, "blind_recompute.py")
VERIFY = os.path.join(HERE, "verify_study_evidence.py")
OUT_STEM = "fbq476_feat_coach_closing_lineup_stagger_microstructure"
JSON_PATH = os.path.join(HERE, OUT_STEM + ".json")
MD_PATH = os.path.join(HERE, OUT_STEM + ".md")
MASTER_PATH = os.path.join(HERE, "MASTER_FINDINGS.md")

SEED = 4762026
B_BOOT = 2000
ET = ZoneInfo("America/New_York")
BAD_MMDD = {"11-28", "11-29"}
SPREAD_MAX = 0.05
FEE_TAKER = 0.07
FEE_MAKER = 0.0175
STATS = ("pts", "reb", "ast", "tpm")
FOLDS = {"F1": {"train": ["2023-24"], "test": ["2024-25"]},
         "F2": {"train": ["2023-24", "2024-25"], "test": ["2025-26"]}}
DECILES = [5, 10, 20]
LAM = 50.0
MIN_ROI_N = 20

# ---------------------------------------------------------------------------
# Small utilities / clustered bootstrap / multiplicity
# ---------------------------------------------------------------------------
def fee_taker_ceil(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(FEE_TAKER * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def fee_maker_ceil(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(FEE_MAKER * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 0.005, 0.995)
    return np.log(p / (1.0 - p))


def safe(x, nd=6):
    try:
        v = float(x)
        if not np.isfinite(v):
            return None
        return round(v, nd)
    except Exception:
        return None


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
        val = min(1.0, float(m - rank) * float(pv[idx]))
        if val > run:
            run = val
        adj[idx] = run
    tmp = np.empty(m)
    tmp[order] = adj
    out[ok] = tmp
    return out


def _cluster_codes(cl):
    cl = pd.Series(cl).astype(str).to_numpy()
    codes, uniq = pd.factorize(cl, sort=False)
    return codes, len(uniq)


def boot_mean(vals, cl, B=B_BOOT, seed=SEED, direction="gt0"):
    v = np.asarray(vals, dtype=float)
    ok = np.isfinite(v)
    v = v[ok]
    cl = np.asarray(cl, dtype=object)[ok]
    n = len(v)
    if n == 0:
        return {"n": 0, "mean": None, "ci95": [None, None], "p": None, "n_clusters": 0}
    codes, C = _cluster_codes(cl)
    mean = float(v.mean())
    if C < 2:
        return {"n": n, "mean": mean, "ci95": [None, None], "p": None, "n_clusters": C}
    s = np.bincount(codes, weights=v, minlength=C)
    c = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    draws = s[idx].sum(1) / c[idx].sum(1)
    lo, hi = np.quantile(draws, [0.025, 0.975])
    if direction == "gt0":
        p = float((np.sum(draws <= 0.0) + 1) / (B + 1))
    elif direction == "lt0":
        p = float((np.sum(draws >= 0.0) + 1) / (B + 1))
    else:
        p0 = float((np.sum(draws <= 0.0) + 1) / (B + 1))
        p = float(min(1.0, 2.0 * min(p0, 1.0 - p0 + 1.0 / (B + 1))))
    return {"n": n, "mean": mean, "ci95": [float(lo), float(hi)], "p": p, "n_clusters": C}


def boot_ratio(profit, cost, cl, B=B_BOOT, seed=SEED, direction="gt0"):
    profit = np.asarray(profit, dtype=float)
    cost = np.asarray(cost, dtype=float)
    cl = np.asarray(cl, dtype=object)
    ok = np.isfinite(profit) & np.isfinite(cost)
    profit, cost, cl = profit[ok], cost[ok], cl[ok]
    n = len(profit)
    tot_c = float(cost.sum())
    if n == 0 or tot_c <= 0:
        return {"n": n, "roi": None, "ci95": [None, None], "p_le0": None, "n_clusters": 0}
    codes, C = _cluster_codes(cl)
    roi = float(profit.sum() / tot_c)
    if C < 2:
        return {"n": n, "roi": roi, "ci95": [None, None], "p_le0": None, "n_clusters": C}
    pc = np.bincount(codes, weights=profit, minlength=C)
    cc = np.bincount(codes, weights=cost, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    num = pc[idx].sum(1)
    den = cc[idx].sum(1)
    draws = np.where(den > 0, num / den, np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) < 2:
        return {"n": n, "roi": roi, "ci95": [None, None], "p_le0": None, "n_clusters": C}
    lo, hi = np.quantile(draws, [0.025, 0.975])
    p_le0 = float((np.sum(draws <= 0.0) + 1) / (len(draws) + 1))
    return {"n": n, "roi": roi, "ci95": [float(lo), float(hi)], "p_le0": p_le0, "n_clusters": C}


def boot_diff_cluster(vals_a, cl_a, vals_b, cl_b, B=B_BOOT, seed=SEED, direction="gt0"):
    va = np.asarray(vals_a, dtype=float)
    vb = np.asarray(vals_b, dtype=float)
    ca = np.asarray(cl_a, dtype=object)
    cb = np.asarray(cl_b, dtype=object)
    oka = np.isfinite(va); okb = np.isfinite(vb)
    va, ca = va[oka], ca[oka]; vb, cb = vb[okb], cb[okb]
    if len(va) == 0 or len(vb) == 0:
        return {"n_a": len(va), "n_b": len(vb), "diff": None, "ci95": [None, None], "p": None}
    all_c = np.concatenate([ca, cb]).astype(str)
    _, inv_all = np.unique(all_c, return_inverse=True)
    C = int(inv_all.max()) + 1
    inv_a = inv_all[:len(ca)]; inv_b = inv_all[len(ca):]
    sa = np.bincount(inv_a, weights=va, minlength=C)
    na = np.bincount(inv_a, minlength=C).astype(float)
    sb = np.bincount(inv_b, weights=vb, minlength=C)
    nb = np.bincount(inv_b, minlength=C).astype(float)
    est = float(va.mean() - vb.mean())
    if C < 2:
        return {"n_a": len(va), "n_b": len(vb), "diff": est, "ci95": [None, None], "p": None}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    da = na[idx].sum(1); db = nb[idx].sum(1)
    ma = np.where(da > 0, sa[idx].sum(1) / da, np.nan)
    mb = np.where(db > 0, sb[idx].sum(1) / db, np.nan)
    draws = ma - mb
    draws = draws[np.isfinite(draws)]
    lo, hi = np.quantile(draws, [0.025, 0.975])
    if direction == "gt0":
        p = float((np.sum(draws <= 0.0) + 1) / (len(draws) + 1))
    elif direction == "lt0":
        p = float((np.sum(draws >= 0.0) + 1) / (len(draws) + 1))
    else:
        p0 = float((np.sum(draws <= 0.0) + 1) / (len(draws) + 1))
        p = float(min(1.0, 2.0 * min(p0, 1.0 - p0 + 1.0 / (len(draws) + 1))))
    return {"n_a": len(va), "n_b": len(vb), "diff": est, "ci95": [float(lo), float(hi)], "p": p}


def boot_as_reduction(sel_df, all_df, fill_col, cluster_col, B=B_BOOT, seed=SEED):
    """Bootstrap |Delta_AS| reduction: |AS_all| - |AS_sel| with |AS|=|E[y|fill]-E[y|all]|."""
    all_cl = all_df[cluster_col].astype(str).to_numpy()
    sel_cl = sel_df[cluster_col].astype(str).to_numpy()
    cats = np.unique(np.concatenate([all_cl, sel_cl]))
    if len(cats) < 2:
        return {"n_clusters": 0, "diff": None, "ci95": [None, None], "p": None}
    code = {c: i for i, c in enumerate(cats)}
    C = len(cats)

    def _cl_stats(df, clv):
        y = pd.to_numeric(df["hit"], errors="coerce").to_numpy(float)
        f = df[fill_col].astype(bool).to_numpy()
        codes = np.array([code[c] for c in clv], dtype=int)
        ysum = np.bincount(codes, weights=y, minlength=C)
        nsum = np.bincount(codes, minlength=C).astype(float)
        yf = np.bincount(codes, weights=y * f, minlength=C)
        nf = np.bincount(codes, weights=f.astype(float), minlength=C).astype(float)
        return ysum, nsum, yf, nf

    a = _cl_stats(all_df, all_cl)
    s = _cl_stats(sel_df, sel_cl)

    def _gap(st, idx):
        ysum, nsum, yf, nf = st
        ys = ysum[idx].sum(1); ns = nsum[idx].sum(1)
        yfs = yf[idx].sum(1); nfs = nf[idx].sum(1)
        with np.errstate(divide="ignore", invalid="ignore"):
            e_all = ys / ns
            e_fill = np.where(nfs > 0, yfs / nfs, np.nan)
        return e_fill - e_all

    ga_point = _gap(a, np.arange(C)[None, :])[0]
    gs_point = _gap(s, np.arange(C)[None, :])[0]
    diff0 = abs(float(ga_point)) - abs(float(gs_point)) if np.isfinite(ga_point) and np.isfinite(gs_point) else None
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    ga = _gap(a, idx)
    gs = _gap(s, idx)
    draws = np.abs(ga) - np.abs(gs)
    draws = draws[np.isfinite(draws)]
    if len(draws) < 2:
        return {"n_clusters": C, "diff": safe(diff0, 6), "ci95": [None, None], "p": None}
    lo, hi = np.quantile(draws, [0.025, 0.975])
    p = float((np.sum(draws <= 0.0) + 1) / (len(draws) + 1))
    return {"n_clusters": C, "diff": safe(diff0, 6), "ci95": [float(lo), float(hi)], "p": p}


def add_formal(tests, cid, family, fold, metric, est, ci_gid, ci_date, p_gid, p_date, n_a, n_b=None, extra=None):
    tests.append({"id": cid, "family": family, "fold": fold, "metric": metric,
                  "est": safe(est, 8), "ci_gid": ci_gid, "ci_date": ci_date,
                  "p_gid": p_gid, "p_date": p_date, "n_a": int(n_a),
                  "n_b": int(n_b) if n_b is not None else None,
                  "extra": extra or {}})


def apply_multiplicity(tests):
    if not tests:
        return
    for key in ("p_gid", "p_date"):
        ps = np.array([t.get(key) if t.get(key) is not None else np.nan for t in tests], dtype=float)
        bh = bh_adjust(ps)
        hm = holm_adjust(ps)
        for i, t in enumerate(tests):
            t["q_bh_" + key] = safe(bh[i], 6)
            t["p_holm_" + key] = safe(hm[i], 6)
    fams = sorted(set(t["family"] for t in tests))
    for fam in fams:
        idx = [i for i, t in enumerate(tests) if t["family"] == fam]
        for key in ("p_gid", "p_date"):
            ps = np.array([tests[i].get(key) if tests[i].get(key) is not None else np.nan for i in idx], dtype=float)
            bh = bh_adjust(ps)
            hm = holm_adjust(ps)
            for j, i in enumerate(idx):
                tests[i]["q_fam_" + key] = safe(bh[j], 6)
                tests[i]["p_fam_holm_" + key] = safe(hm[j], 6)


def _json_clean(o):
    if isinstance(o, dict):
        return {str(k): _json_clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_json_clean(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if np.isfinite(v) else None
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, np.ndarray):
        return _json_clean(o.tolist())
    return o


def load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------------------
# Team/name normalization and box parser (all available 2026-27 boxes)
# ---------------------------------------------------------------------------
TEAM_FIX = {
    "UTA": "UTAH", "UTH": "UTAH", "NOP": "NO", "NOH": "NO", "NOK": "NO",
    "NYK": "NY", "GSW": "GS", "GOS": "GS", "BRK": "BKN", "NJN": "BKN",
    "PHO": "PHX", "SAS": "SA", "SAN": "SA", "WAS": "WSH", "WASN": "WSH",
    "CHO": "CHA", "CHH": "CHA", "SEA": "OKC", "VAN": "MEM",
}


def norm_team(x):
    s = str(x or "").strip().upper()
    return TEAM_FIX.get(s, s)


def norm_name(s):
    s = str(s or "").lower().strip()
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", "", s)
    return re.sub(r"\s+", " ", s).strip()


def parse_box_multi():
    globs = [os.path.join(ROOT, "data", "raw", "nba_box", "*.json"),
             os.path.join(ROOT, "data", "raw", "nba_v2", "box", "*.json")]
    player_rows, team_rows = [], []
    seen = set()
    for g in globs:
        for p in sorted(glob.glob(g)):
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
            game_team_data = []
            for t in d.get("players", []) or []:
                team_obj = t.get("team") or {}
                team = norm_team(team_obj.get("abbreviation", ""))
                teammates = []
                for st in t.get("statistics", []) or []:
                    names = st.get("names", []) or []
                    nidx = {nm: i for i, nm in enumerate(names)}
                    for a in st.get("athletes", []) or []:
                        ath = a.get("athlete", {}) or {}
                        pid = str(ath.get("id", "") or "")
                        disp = str(ath.get("displayName", "") or "")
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
                        rec = {"gid": gid, "pid": pid, "date": date_et, "player": disp,
                               "name_norm": norm_name(disp), "team": team, "dnp": dnp,
                               "min": mn, "pts": num(gv("PTS", "points")),
                               "reb": num(gv("REB", "rebounds")), "ast": num(gv("AST", "assists")),
                               "tpm": tpm, "blk": num(gv("BLK")), "oreb": num(gv("OREB")),
                               "dreb": num(gv("DREB")), "stl": num(gv("STL")),
                               "pf": num(gv("PF")), "tov": num(gv("TO")),
                               "fgm": fgm, "fga": fga, "tpa": tpa,
                               "ftm": ftm, "fta": fta,
                               "starter": int(bool(a.get("starter")))}
                        teammates.append(rec)
                        player_rows.append(rec)
                if teammates:
                    pdt = pd.DataFrame(teammates).drop_duplicates(["pid"], keep="first")
                    played = pdt[pdt["dnp"] == 0]
                    tot = {c: float(np.nansum(played[c].to_numpy(float))) for c in
                           ["pts", "fgm", "fga", "tpm", "tpa", "ftm", "fta", "oreb", "dreb",
                            "ast", "blk", "stl", "pf", "tov"]}
                    tot["min"] = float(np.nansum(played["min"].to_numpy(float)))
                    game_team_data.append((team, tot))
            if len(game_team_data) == 2:
                for i, (team, tot) in enumerate(game_team_data):
                    opp, o = game_team_data[1 - i]
                    rec = {"gid": gid, "date": date_et, "team": team, "opp": opp}
                    rec.update(tot)
                    for k in ["pts", "fgm", "fga", "tpm", "tpa", "ftm", "fta", "oreb", "dreb",
                              "ast", "blk", "stl", "pf", "tov", "min"]:
                        rec["o_" + k] = o[k]
                    team_rows.append(rec)
    box_p = pd.DataFrame(player_rows).drop_duplicates(["gid", "pid"]).reset_index(drop=True)
    box_team = pd.DataFrame(team_rows).drop_duplicates(["gid", "team"]).reset_index(drop=True)
    if len(box_team):
        tmap = box_team[["gid", "team", "opp"]].drop_duplicates(["gid", "team"])
        opp_map = {(str(r.gid), str(r.team)): str(r.opp) for r in tmap.itertuples(index=False)}
        box_p["opp"] = [opp_map.get((str(g), str(t)), "") for g, t in zip(box_p["gid"], box_p["team"])]
    else:
        box_p["opp"] = ""
    return box_p, box_team


# ---------------------------------------------------------------------------
# Causal player role history (prior 20 player-games, strictly before date)
# ---------------------------------------------------------------------------
def build_player_roles(box_p):
    pf = pd.read_pickle(os.path.join(ROOT, "data", "nba_factors", "player_features.pkl"))
    pf["gid"] = pf["gid"].astype(str); pf["pid"] = pf["pid"].astype(str)
    pf["team"] = pf["team"].map(norm_team)
    pf["opp"] = pf.get("opp", "").map(norm_team)
    pf["date"] = pd.to_datetime(pf["date"]).dt.strftime("%Y-%m-%d")
    for c in ["min", "pts", "reb", "ast", "tpm", "fga", "tpa", "fta", "tov", "stl", "blk", "pf", "starter", "dnp", "height"]:
        pf[c] = pd.to_numeric(pf.get(c, np.nan), errors="coerce")
    pf["season"] = "20" + pf["season"].astype(str).str[-2:] + "-" + (pf["season"].astype(int) + 1).astype(str).str[-2:]
    cols = ["gid", "pid", "team", "opp", "date", "season", "starter", "dnp", "min", "pts", "reb", "ast", "tpm",
            "fga", "tpa", "fta", "tov", "stl", "blk", "pf", "height"]
    a = pf[[c for c in cols if c in pf.columns]].copy()
    bp = box_p.copy()
    bp["season"] = "2026-27"; bp["height"] = np.nan
    for c in cols:
        if c not in bp.columns:
            bp[c] = np.nan
    b = bp[cols].copy()
    allp = pd.concat([a, b], ignore_index=True)
    allp = allp[pd.to_numeric(allp["dnp"], errors="coerce").fillna(0) == 0].copy()
    allp = allp.drop_duplicates(["gid", "pid"], keep="first")
    allp["date_ord"] = pd.to_datetime(allp["date"], errors="coerce").map(
        lambda x: x.toordinal() if pd.notna(x) else -1).astype(np.int64)
    allp = allp[allp["date_ord"] > 0].copy()
    allp["gid"] = allp["gid"].astype(str); allp["pid"] = allp["pid"].astype(str)
    allp = allp.sort_values(["pid", "date_ord", "gid"]).reset_index(drop=True)
    allp["height"] = allp.groupby("pid")["height"].ffill()
    # aggregate per player-date
    d = allp.groupby(["pid", "date_ord"], as_index=False).agg(
        min=("min", "sum"), pts=("pts", "sum"), ast=("ast", "sum"), reb=("reb", "sum"),
        fga=("fga", "sum"), tpa=("tpa", "sum"), fta=("fta", "sum"), tov=("tov", "sum"),
        stl=("stl", "sum"), blk=("blk", "sum"), starter=("starter", "max"), ng=("gid", "count"))
    d = d.sort_values(["pid", "date_ord"]).reset_index(drop=True)
    gd = d.groupby("pid", sort=False)
    for c in ["min", "pts", "ast", "reb", "fga", "tpa", "fta", "tov", "stl", "blk", "starter", "ng"]:
        d["r_" + c] = gd[c].transform(lambda s: s.shift(1).rolling(20, min_periods=1).sum())
    r_ng = d["r_ng"].fillna(0.0)
    r_min = d["r_min"].fillna(0.0)

    def ratio(num, den, default):
        return np.where(den > 1e-6, num / den, default)

    d["role_min_mean"] = ratio(d["r_min"], r_ng, np.nan)
    d["role_pts_pm"] = ratio(d["r_pts"], d["r_min"], 0.35)
    d["role_ast_pm"] = ratio(d["r_ast"], d["r_min"], 0.05)
    d["role_reb_pm"] = ratio(d["r_reb"], d["r_min"], 0.15)
    d["role_usage_pm"] = ratio(d["r_fga"] + 0.44 * d["r_fta"] + d["r_tov"] + 0.5 * d["r_ast"], d["r_min"], 0.55)
    d["role_tpa_rate"] = ratio(d["r_tpa"], d["r_fga"], 0.25)
    d["role_tpa_pm"] = ratio(d["r_tpa"], d["r_min"], 0.05)
    d["role_stocks_pm"] = ratio(d["r_stl"] + d["r_blk"], d["r_min"], 0.05)
    d["role_starter_rate"] = ratio(d["r_starter"], r_ng, 0.4)
    d["role_has_prior"] = (r_ng >= 1).astype(float)
    ht = allp.groupby("pid")["height"].last()
    d["role_height"] = d["pid"].map(ht)
    ok = d["role_has_prior"] > 0

    def z(s):
        s = pd.to_numeric(s, errors="coerce")
        mu = float(s[ok].mean()) if ok.any() else 0.0
        sd = float(s[ok].std()) if ok.any() else 1.0
        if not np.isfinite(sd) or sd < 1e-9:
            sd = 1.0
        return ((s - mu) / sd).clip(-3, 3)

    d["z_usage"] = z(np.log1p(d["role_usage_pm"]))
    d["z_ast"] = z(np.log1p(d["role_ast_pm"]))
    d["z_tpa"] = z(d["role_tpa_pm"])
    d["z_stocks"] = z(np.log1p(d["role_stocks_pm"]))
    d["z_reb"] = z(d["role_reb_pm"])
    d["z_height"] = z(d["role_height"].fillna(d["role_height"].median() if d["role_height"].notna().any() else 78.5))
    d["off_score"] = 0.6 * d["z_usage"] + 0.4 * d["z_ast"] + 0.25 * d["z_tpa"]
    d["def_score"] = 0.5 * d["z_stocks"] + 0.25 * d["z_reb"] + 0.35 * d["z_height"]
    d["is_nonshooter"] = ((d["role_tpa_rate"] < 0.15) | (d["role_tpa_pm"] < 0.025)).astype(float)
    d["is_offspec"] = (d["off_score"] > 0.6).astype(float)
    d["is_defspec"] = ((d["def_score"] > 0.6) & (d["off_score"] < 0.2)).astype(float)
    d["star_score"] = d["role_min_mean"].fillna(0.0) * (d["role_pts_pm"] + 0.6 * d["role_ast_pm"] + 0.3 * d["role_reb_pm"])
    keep = ["pid", "date_ord", "role_min_mean", "role_pts_pm", "role_ast_pm", "role_reb_pm", "role_usage_pm",
            "role_tpa_rate", "role_tpa_pm", "role_stocks_pm", "role_starter_rate", "role_height",
            "off_score", "def_score", "is_nonshooter", "is_offspec", "is_defspec", "star_score", "role_has_prior"]
    role_tbl = d[keep].copy()
    role_tbl["date_ord"] = role_tbl["date_ord"].astype(int)
    log(f"roles: {len(role_tbl):,} player-date rows, players={role_tbl['pid'].nunique()}, prior cov={role_tbl['role_has_prior'].mean():.3f}")
    return role_tbl, allp


def build_starter_map(box_p):
    sm = {}
    pf = pd.read_pickle(os.path.join(ROOT, "data", "nba_factors", "player_features.pkl"))
    pf["gid"] = pf["gid"].astype(str); pf["pid"] = pf["pid"].astype(str); pf["team"] = pf["team"].map(norm_team)
    st = pf[(pd.to_numeric(pf["starter"], errors="coerce") == 1) & (pd.to_numeric(pf["dnp"], errors="coerce") == 0)]
    for r in st.itertuples(index=False):
        sm.setdefault((str(r.gid), str(r.team)), set()).add(str(r.pid))
    bp = box_p[(box_p["starter"] == 1) & (box_p["dnp"] == 0)]
    for r in bp.itertuples(index=False):
        sm.setdefault((str(r.gid), str(r.team)), set()).add(str(r.pid))
    bp2 = box_p[(box_p["dnp"] == 0)].copy()
    bp2["min"] = pd.to_numeric(bp2["min"], errors="coerce").fillna(0)
    for (g, t), gdf in bp2.groupby(["gid", "team"]):
        key = (str(g), str(t))
        if key not in sm or len(sm[key]) != 5:
            top = gdf.sort_values("min", ascending=False)["pid"].astype(str).head(5).tolist()
            if len(top) == 5:
                sm[key] = set(top)
    return sm


def role_lookup_from(role_tbl):
    rl = {}
    for r in role_tbl.itertuples(index=False):
        rl[(str(r.pid), int(r.date_ord))] = {
            "off_score": float(getattr(r, "off_score", 0.0) or 0.0),
            "def_score": float(getattr(r, "def_score", 0.0) or 0.0),
            "is_nonshooter": float(getattr(r, "is_nonshooter", 0.0) or 0.0),
            "is_offspec": float(getattr(r, "is_offspec", 0.0) or 0.0),
            "is_defspec": float(getattr(r, "is_defspec", 0.0) or 0.0),
            "star_score": float(getattr(r, "star_score", 0.0) or 0.0),
            "role_tpa_rate": float(getattr(r, "role_tpa_rate", 0.25) if np.isfinite(getattr(r, "role_tpa_rate", np.nan)) else 0.25),
            "role_height": float(getattr(r, "role_height", 78.5) if np.isfinite(getattr(r, "role_height", np.nan)) else 78.5),
        }
    return rl


# ---------------------------------------------------------------------------
# PBP substitution / lineup extractor
# ---------------------------------------------------------------------------
def clock_to_sec(c):
    try:
        s = str(c).strip()
        if not s:
            return None
        if ":" in s:
            m, ss = s.split(":")
            return float(m) * 60 + float(ss)
        return float(s)
    except Exception:
        return None


def process_pbp_file(path, kind, starter_map, role_lookup, gid_date):
    try:
        d = json.load(open(path))
    except Exception:
        return []
    if kind == "slim":
        gid = str(d.get("id") or os.path.basename(path).split(".")[0])
        date_raw = str(d.get("date") or "")
        comps = d.get("competitors") or []
        scores = {}
        for c in comps:
            try:
                scores[c.get("homeAway")] = float(c.get("score"))
            except Exception:
                scores[c.get("homeAway")] = np.nan
        plays = d.get("plays") or []
        home_comp = next((c for c in comps if c.get("homeAway") == "home"), None)
        away_comp = next((c for c in comps if c.get("homeAway") == "away"), None)
        home_abbr = norm_team(home_comp.get("abbr")) if home_comp else None
        away_abbr = norm_team(away_comp.get("abbr")) if away_comp else None
        id2abbr = {str(c.get("id")): norm_team(c.get("abbr")) for c in comps}
    else:
        gid = str(d.get("id") or d.get("header", {}).get("id") or os.path.basename(path).split(".")[0])
        comp = (d.get("header", {}).get("competitions") or [{}])[0]
        date_raw = str(comp.get("date") or d.get("date") or "")
        scores = {}
        for c in comp.get("competitors", []) or []:
            try:
                scores[c.get("homeAway")] = float(c.get("score"))
            except Exception:
                scores[c.get("homeAway")] = np.nan
        plays = d.get("plays") or []
        home_comp = next((c for c in comp.get("competitors", []) if c.get("homeAway") == "home"), None)
        away_comp = next((c for c in comp.get("competitors", []) if c.get("homeAway") == "away"), None)
        home_abbr = norm_team(home_comp["team"].get("abbreviation")) if home_comp else None
        away_abbr = norm_team(away_comp["team"].get("abbreviation")) if away_comp else None
        id2abbr = {str(c["team"].get("id")): norm_team(c["team"].get("abbreviation")) for c in comp.get("competitors", [])}
    try:
        date_et = datetime.fromisoformat(date_raw.replace("Z", "+00:00")).astimezone(ET).strftime("%Y-%m-%d")
    except Exception:
        date_et = date_raw[:10]
    if not date_et or date_et == "None":
        date_et = gid_date.get(gid, "")
    if home_abbr is None or away_abbr is None or home_abbr == away_abbr:
        return []
    final_home = scores.get("home"); final_away = scores.get("away")
    if not np.isfinite(final_home) or not np.isfinite(final_away):
        for p in reversed(plays):
            hh, aa = (p.get("h"), p.get("a")) if kind == "slim" else (p.get("homeScore"), p.get("awayScore"))
            if hh is not None and aa is not None:
                try:
                    final_home, final_away = float(hh), float(aa); break
                except Exception:
                    pass
    if not np.isfinite(final_home) or not np.isfinite(final_away):
        return []
    teams = {home_abbr: away_abbr, away_abbr: home_abbr}
    starters = {}
    for t in teams:
        s = starter_map.get((gid, t), set())
        if len(s) != 5:
            continue
        starters[t] = set(s)
    if len(starters) != 2:
        return []
    try:
        date_ord = datetime.strptime(date_et, "%Y-%m-%d").toordinal()
    except Exception:
        return []
    def role(pid):
        return role_lookup.get((str(pid), date_ord))
    events = []
    for p in plays:
        if kind == "slim":
            per = p.get("p"); clk = p.get("c"); typ = str(p.get("t") or ""); tm = p.get("tm")
            hh, aa = p.get("h"), p.get("a")
            ath = p.get("ath") or []
        else:
            per = (p.get("period") or {}).get("number")
            clk = (p.get("clock") or {}).get("displayValue")
            typ = str((p.get("type") or {}).get("text") or "")
            tm = (p.get("team") or {}).get("id")
            hh, aa = p.get("homeScore"), p.get("awayScore")
            ath = [str((x.get("athlete") or {}).get("id")) for x in (p.get("participants") or [])]
        try:
            per = int(per)
        except Exception:
            continue
        rem = clock_to_sec(clk)
        if rem is None:
            continue
        if per <= 4:
            plen = 720.0; pstart = (per - 1) * 720.0
        else:
            plen = 300.0; pstart = 2880.0 + (per - 5) * 300.0
        rem = max(0.0, min(rem, plen))
        t_abs = pstart + (plen - rem)
        try:
            nh = float(hh) if hh is not None else None
            na = float(aa) if aa is not None else None
        except Exception:
            nh, na = None, None
        events.append({"per": per, "rem": rem, "t": t_abs, "typ": typ,
                       "is_sub": "substitution" in typ.lower(),
                       "team": id2abbr.get(str(tm), ""), "ath": ath, "h": nh, "a": na})
    if not events:
        return []
    lineup = {t: set(starters[t]) for t in starters}
    acc = {t: {} for t in starters}
    intervals = {t: [] for t in starters}
    sub_counts = {t: {} for t in starters}
    seen_players = {t: set(starters[t]) for t in starters}

    def bump(dct, k, v):
        dct[k] = dct.get(k, 0.0) + float(v)

    cur_h, cur_a = 0.0, 0.0
    prev_t = 0.0
    for ev in events:
        t = ev["t"]
        dt = max(0.0, t - prev_t)
        if dt > 0 and ev["per"] == 4:
            margin = cur_h - cur_a
            close_game = abs(final_home - final_away) <= 5.0
            clutch_state = (abs(margin) <= 5.0) and (ev["rem"] <= 300.0 + 1e-9)
            for tm in starters:
                lu = lineup[tm]
                if not lu:
                    continue
                n_st = len(lu & starters[tm])
                n_players = max(len(lu), 1)
                bump(acc[tm], "q4_secs", dt)
                bump(acc[tm], "q4_starter_secs", n_st * dt)
                bump(acc[tm], "q4_players_secs", n_players * dt)
                if close_game:
                    bump(acc[tm], "q4_close_secs", dt)
                    bump(acc[tm], "q4_close_starter_secs", n_st * dt)
                    bump(acc[tm], "q4_close_players_secs", n_players * dt)
                    intervals[tm].append((t, ev["rem"], margin, set(lu)))
                if clutch_state:
                    bump(acc[tm], "clutch_secs", dt)
                    bump(acc[tm], "clutch_starter_secs", n_st * dt)
                    bump(acc[tm], "clutch_players_secs", n_players * dt)
        prev_t = t
        if ev["is_sub"]:
            tm = ev["team"]
            if tm in lineup and len(ev["ath"]) >= 2:
                enter = str(ev["ath"][0]); exitp = str(ev["ath"][1])
                seen_players[tm].add(enter); seen_players[tm].add(exitp)
                margin = cur_h - cur_a
                close_game = abs(final_home - final_away) <= 5.0
                in_q4 = ev["per"] == 4
                clutch_state = in_q4 and (abs(margin) <= 5.0) and (ev["rem"] <= 300.0 + 1e-9)
                if in_q4:
                    bump(sub_counts[tm], "q4_subs", 1)
                    if close_game:
                        bump(sub_counts[tm], "q4_close_subs", 1)
                    if clutch_state:
                        bump(sub_counts[tm], "q4_clutch_subs", 1)
                re_ = role(enter); rx_ = role(exitp)
                if re_ is not None and rx_ is not None:
                    off_diff = re_["off_score"] - rx_["off_score"]
                    def_diff = re_["def_score"] - rx_["def_score"]
                    pp_swap = (off_diff < -0.2) and (def_diff > 0.2)
                    nonshoot_bench = (rx_["is_nonshooter"] > 0.5) and (re_["is_nonshooter"] < 0.5)
                    nonshoot_exit = rx_["is_nonshooter"] > 0.5
                    shooter_enter = re_["off_score"] > rx_["off_score"] + 0.2
                    if in_q4:
                        if pp_swap: bump(sub_counts[tm], "q4_offdef_swaps", 1)
                        if nonshoot_bench: bump(sub_counts[tm], "q4_nonshooter_bench", 1)
                        if nonshoot_exit: bump(sub_counts[tm], "q4_nonshooter_exit", 1)
                        if shooter_enter: bump(sub_counts[tm], "q4_shooter_enter", 1)
                    if in_q4 and close_game:
                        if pp_swap: bump(sub_counts[tm], "q4_close_offdef_swaps", 1)
                        if nonshoot_bench: bump(sub_counts[tm], "q4_close_nonshooter_bench", 1)
                        if nonshoot_exit: bump(sub_counts[tm], "q4_close_nonshooter_exit", 1)
                        if shooter_enter: bump(sub_counts[tm], "q4_close_shooter_enter", 1)
                    if clutch_state:
                        if pp_swap: bump(sub_counts[tm], "q4_clutch_offdef_swaps", 1)
                        if nonshoot_bench: bump(sub_counts[tm], "q4_clutch_nonshooter_bench", 1)
                        if nonshoot_exit: bump(sub_counts[tm], "q4_clutch_nonshooter_exit", 1)
                        if shooter_enter: bump(sub_counts[tm], "q4_clutch_shooter_enter", 1)
                lineup[tm].discard(exitp)
                lineup[tm].add(enter)
        if ev["h"] is not None and ev["a"] is not None:
            cur_h, cur_a = ev["h"], ev["a"]
    rows = []
    for tm in starters:
        opp = teams[tm]
        final_margin = (final_home - final_away) if tm == home_abbr else (final_away - final_home)
        close_game = abs(final_home - final_away) <= 5.0
        q4_ints = intervals[tm]
        closing5 = set(q4_ints[-1][3]) if q4_ints else set(lineup[tm])
        star_cand = []
        for pid in seen_players[tm]:
            r = role(pid)
            if r is not None:
                star_cand.append((r["star_score"], pid))
        star_cand.sort(reverse=True)
        stars = set(pid for _, pid in star_cand[:2]) if star_cand else set()
        rec = {"gid": gid, "date": date_et, "team": tm, "opp": opp,
               "final_margin": final_margin, "close_game": float(close_game)}
        rec["q4_close_secs"] = acc[tm].get("q4_close_secs", 0.0)
        rec["q4_close_starter_share"] = (acc[tm].get("q4_close_starter_secs", 0.0) /
                                         max(acc[tm].get("q4_close_players_secs", 1.0), 1.0)) if close_game else np.nan
        rec["q4_clutch_secs"] = acc[tm].get("clutch_secs", 0.0)
        rec["q4_clutch_starter_share"] = (acc[tm].get("clutch_starter_secs", 0.0) /
                                          max(acc[tm].get("clutch_players_secs", 1.0), 1.0)) if acc[tm].get("clutch_secs", 0.0) > 0 else np.nan

        def wt(lst, pred):
            if not lst:
                return 0.0, 0.0
            tot = 0.0; hit = 0.0
            for j, x in enumerate(lst):
                t0 = x[0]
                t1 = lst[j + 1][0] if j + 1 < len(lst) else t0 + 5.0
                d = max(0.0, t1 - t0) or 5.0
                tot += d
                if pred(x[3]):
                    hit += d
            return hit, tot

        if q4_ints:
            last5 = [x for x in q4_ints if x[1] <= 300.0 + 1e-9]
            final2 = [x for x in q4_ints if x[1] <= 120.0 + 1e-9]
            h5, t5 = wt(last5, lambda lu: len(lu & closing5) >= 4)
            he, te = wt(last5, lambda lu: len(lu & closing5) == 5)
            h2, t2 = wt(final2, lambda lu: len(lu & closing5) >= 4)
            rec["closing5_retention_last5"] = h5 / t5 if t5 > 0 else np.nan
            rec["closing5_exact_last5"] = he / te if te > 0 else np.nan
            rec["closing5_retention_final2"] = h2 / t2 if t2 > 0 else np.nan
            if stars:
                h_off, t_off = wt(q4_ints, lambda lu: len(lu & stars) < len(stars))
                early = [x for x in q4_ints if x[1] >= 360.0 - 1e-9]
                eh, et = wt(early, lambda lu: len(lu & stars) < len(stars))
                f3 = [x for x in q4_ints if x[1] <= 180.0 + 1e-9]
                fh, ft = wt(f3, lambda lu: len(lu & stars) >= len(stars))
                rec["star_q4_off_share_close"] = h_off / t_off if t_off > 0 else np.nan
                rec["star_q4_early_off_share_close"] = eh / et if et > 0 else np.nan
                rec["star_closing_presence_final3"] = fh / ft if ft > 0 else np.nan
                best = 0.0; run = 0.0
                for j, x in enumerate(q4_ints):
                    t0 = x[0]; t1 = q4_ints[j + 1][0] if j + 1 < len(q4_ints) else t0 + 5.0
                    d = max(0.0, t1 - t0) or 5.0
                    if len(x[3] & stars) < len(stars):
                        run += d; best = max(best, run)
                    else:
                        run = 0.0
                rec["star_q4_longest_off_secs_close"] = best
            c_3pa, c_ht, c_od = [], [], []
            for pid in closing5:
                r = role(pid)
                if r is not None:
                    c_3pa.append(r["role_tpa_rate"]); c_ht.append(r["role_height"])
                    c_od.append(r["def_score"] - r["off_score"])
            rec["closing5_3pa_rate"] = float(np.nanmean(c_3pa)) if c_3pa else np.nan
            rec["closing5_height"] = float(np.nanmean(c_ht)) if c_ht else np.nan
            rec["closing5_offdef_balance"] = float(np.nanmean(c_od)) if c_od else np.nan
            rec["closing5_starter_count"] = float(len(closing5 & starters[tm]))
            rec["q4_close_distinct_players"] = float(len(set().union(*[x[3] for x in q4_ints]))) if q4_ints else np.nan
        sc = sub_counts[tm]
        pairs = [
            ("q4_subs", "q4_subs"), ("q4_close_subs", "q4_close_subs"), ("q4_clutch_subs", "q4_clutch_subs"),
            ("q4_offdef_swaps", "q4_offdef_swaps"), ("q4_close_offdef_swaps", "q4_close_offdef_swaps"),
            ("q4_clutch_offdef_swaps", "q4_clutch_offdef_swaps"),
            ("q4_nonshooter_bench", "q4_nonshooter_bench"), ("q4_close_nonshooter_bench", "q4_close_nonshooter_bench"),
            ("q4_clutch_nonshooter_bench", "q4_clutch_nonshooter_bench"),
            ("q4_close_nonshooter_exit", "q4_close_nonshooter_exit"),
            ("q4_clutch_nonshooter_exit", "q4_clutch_nonshooter_exit"),
            ("q4_close_shooter_enter", "q4_close_shooter_enter"),
            ("q4_clutch_shooter_enter", "q4_clutch_shooter_enter"),
        ]
        for outk, in_k in pairs:
            rec[outk] = sc.get(in_k, 0.0)
        cs = sc.get("q4_close_subs", 0.0)
        ct = sc.get("q4_clutch_subs", 0.0)
        rec["q4_offdef_swap_rate_close"] = sc.get("q4_close_offdef_swaps", 0.0) / cs if cs > 0 else np.nan
        rec["q4_nonshooter_bench_rate_close"] = sc.get("q4_close_nonshooter_bench", 0.0) / cs if cs > 0 else np.nan
        rec["q4_offdef_swap_rate_clutch"] = sc.get("q4_clutch_offdef_swaps", 0.0) / ct if ct > 0 else np.nan
        rec["q4_nonshooter_bench_rate_clutch"] = sc.get("q4_clutch_nonshooter_bench", 0.0) / ct if ct > 0 else np.nan
        rows.append(rec)
    return rows


PBP_RAW_COLS = [
    "closing5_retention_last5", "closing5_exact_last5", "closing5_retention_final2",
    "q4_close_starter_share", "q4_clutch_starter_share", "star_q4_off_share_close",
    "star_q4_early_off_share_close", "star_closing_presence_final3", "star_q4_longest_off_secs_close",
    "closing5_3pa_rate", "closing5_height", "closing5_offdef_balance", "closing5_starter_count",
    "q4_close_distinct_players", "q4_offdef_swap_rate_close", "q4_nonshooter_bench_rate_close",
    "q4_offdef_swap_rate_clutch", "q4_nonshooter_bench_rate_clutch",
    "q4_close_offdef_swaps", "q4_close_nonshooter_bench", "q4_clutch_offdef_swaps",
    "q4_clutch_nonshooter_bench", "q4_close_nonshooter_exit", "q4_clutch_nonshooter_exit",
    "q4_close_shooter_enter", "q4_clutch_shooter_enter", "q4_close_subs", "q4_clutch_subs", "close_game",
]


def build_pbp_raw(box_p, role_tbl):
    starter_map = build_starter_map(box_p)
    role_lookup = role_lookup_from(role_tbl)
    gid_date = box_p.drop_duplicates("gid").set_index("gid")["date"].to_dict() if len(box_p) else {}
    files = [(p, "slim") for p in sorted(glob.glob(os.path.join(ROOT, "data", "nba_factors", "summary_slim", "*.json")))]
    files += [(p, "v2") for p in sorted(glob.glob(os.path.join(ROOT, "data", "raw", "nba_v2", "summary", "*.json")))]
    rows = []
    n_fail = 0
    for i, (p, k) in enumerate(files):
        try:
            rr = process_pbp_file(p, k, starter_map, role_lookup, gid_date)
            if not rr:
                n_fail += 1
            rows.extend(rr)
        except Exception:
            n_fail += 1
        if (i + 1) % 400 == 0:
            log(f"  pbp files {i+1}/{len(files)} rows={len(rows)} fail={n_fail}")
    df = pd.DataFrame(rows)
    if len(df):
        df["gid"] = df["gid"].astype(str); df["team"] = df["team"].map(norm_team)
        df = df.drop_duplicates(["gid", "team"], keep="first").reset_index(drop=True)
        df["date"] = df["date"].astype(str).str[:10]
        df["date_ord"] = pd.to_datetime(df["date"], errors="coerce").map(
            lambda x: x.toordinal() if pd.notna(x) else -1).astype(np.int64)
        df = df[df["date_ord"] > 0].copy()
    log(f"PBP raw team-games={len(df):,} games={df['gid'].nunique() if len(df) else 0} failed_files={n_fail}")
    return df


# ---------------------------------------------------------------------------
# Box-score closing-lineup raw features + causal prior tables
# ---------------------------------------------------------------------------
BOX_RAW_COLS = [
    "close_starter_min_share", "close_top5_min_share", "close_star_min_share",
    "close_star_min_mean", "blowout_star_min_mean", "close_bench_min_share",
    "close_nonshooter_min_share", "close_defspec_min_share", "close_offspec_min_share",
    "close_offdef_balance", "close_nonshooter_bench_proxy", "close_star_rest_flag",
    "close_star_shortfall", "close_closing5_churn", "close_closing5_3pa_rate",
    "close_closing5_def_balance", "close_closing5_height",
    "close_nonshooter_starter_benchings", "close_game",
]


def build_team_game_table(box_team):
    tg = pd.read_pickle(os.path.join(ROOT, "data", "nba_factors", "team_games.pkl")).copy()
    tg["gid"] = tg["gid"].astype(str); tg["team"] = tg["team"].map(norm_team)
    tg["opp"] = tg["opp"].map(norm_team) if "opp" in tg.columns else ""
    tg["date"] = pd.to_datetime(tg["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    tg["season"] = "20" + pd.to_numeric(tg["season"], errors="coerce").fillna(0).astype(int).astype(str).str[-2:] + "-" + \
                   (pd.to_numeric(tg["season"], errors="coerce").fillna(0).astype(int) + 1).astype(str).str[-2:]
    tg["pts"] = pd.to_numeric(tg.get("pts"), errors="coerce")
    tg["opp_pts"] = pd.to_numeric(tg.get("opp_pts"), errors="coerce")
    if tg["opp_pts"].isna().all() and "o_pts" in tg.columns:
        tg["opp_pts"] = pd.to_numeric(tg["o_pts"], errors="coerce")
    a = tg[["gid", "date", "team", "opp", "season", "pts", "opp_pts"]].copy()
    bt = box_team.copy()
    bt["gid"] = bt["gid"].astype(str); bt["team"] = bt["team"].map(norm_team); bt["opp"] = bt["opp"].map(norm_team)
    bt["season"] = "2026-27"
    bt["opp_pts"] = pd.to_numeric(bt.get("o_pts"), errors="coerce")
    bt["pts"] = pd.to_numeric(bt.get("pts"), errors="coerce")
    b = bt[["gid", "date", "team", "opp", "season", "pts", "opp_pts"]].copy()
    out = pd.concat([a, b], ignore_index=True)
    out = out.drop_duplicates(["gid", "team"], keep="last").reset_index(drop=True)
    out["date"] = out["date"].astype(str).str[:10]
    out["date_ord"] = pd.to_datetime(out["date"], errors="coerce").map(
        lambda x: x.toordinal() if pd.notna(x) else -1).astype(np.int64)
    out = out[out["date_ord"] > 0].copy()
    out["margin"] = out["pts"] - out["opp_pts"]
    out["close_game"] = (out["margin"].abs() <= 5.0).astype(float)
    out["blowout_game"] = (out["margin"].abs() >= 15.0).astype(float)
    return out


def build_box_raw(allp, role_tbl, tg_all):
    # attach prior roles to played player rows
    p = allp.copy()
    p["date_ord"] = pd.to_numeric(p["date_ord"], errors="coerce").astype("Int64")
    p["pid"] = p["pid"].astype(str); p["gid"] = p["gid"].astype(str); p["team"] = p["team"].map(norm_team)
    p["min"] = pd.to_numeric(p["min"], errors="coerce")
    p = p[p["min"].notna() & (p["min"] > 0)].copy()
    p = p.merge(role_tbl, on=["pid", "date_ord"], how="left")
    for c in ["off_score", "def_score", "is_nonshooter", "is_offspec", "is_defspec", "star_score",
              "role_tpa_rate", "role_height"]:
        p[c] = pd.to_numeric(p.get(c), errors="coerce")
    p["off_score"] = p["off_score"].fillna(0.0)
    p["def_score"] = p["def_score"].fillna(0.0)
    p["is_nonshooter"] = p["is_nonshooter"].fillna(0.0)
    p["is_offspec"] = p["is_offspec"].fillna(0.0)
    p["is_defspec"] = p["is_defspec"].fillna(0.0)
    p["star_score"] = p["star_score"].fillna(0.0)
    p["role_tpa_rate"] = p["role_tpa_rate"].fillna(0.25)
    p["role_height"] = p["role_height"].fillna(78.5)
    # merge team info
    tinfo = tg_all[["gid", "team", "date", "date_ord", "pts", "opp_pts", "margin", "close_game", "blowout_game"]].drop_duplicates(["gid", "team"])
    p = p.drop(columns=[c for c in ["date", "date_ord"] if c in p.columns], errors="ignore")
    p = p.merge(tinfo, on=["gid", "team"], how="inner")
    rows = []
    for (gid, team), g in p.groupby(["gid", "team"], sort=False):
        date = str(g["date"].iloc[0]); date_ord = int(g["date_ord"].iloc[0])
        opp = str(g["opp"].iloc[0]) if "opp" in g.columns and pd.notna(g["opp"].iloc[0]) else ""
        margin = float(g["margin"].iloc[0]); close = float(g["close_game"].iloc[0]); blow = float(g["blowout_game"].iloc[0])
        mins = g["min"].to_numpy(float)
        tot = float(np.nansum(mins))
        st = g["starter"].fillna(0).to_numpy(float)
        order = np.argsort(-mins, kind="mergesort")
        top5 = g.iloc[order[:5]]
        top5_ids = "|".join(sorted(g.iloc[order[:5]]["pid"].astype(str).tolist()))
        # stars among played players by prior star score
        ss = g["star_score"].to_numpy(float)
        star_idx = np.argsort(-ss, kind="mergesort")[:2]
        is_star = np.zeros(len(g), dtype=float)
        if len(star_idx):
            is_star[star_idx] = 1.0
        rec = {"gid": gid, "date": date, "date_ord": date_ord, "team": team, "opp": opp,
               "margin": margin, "close_game": close, "blowout_game": blow, "top5_ids": top5_ids}
        def share(val):
            return float(np.nansum(val)) / max(tot, 1.0)
        if close > 0:
            rec["close_starter_min_share"] = share(mins * st)
            rec["close_top5_min_share"] = share(top5["min"].to_numpy(float))
            rec["close_star_min_share"] = share(mins * is_star)
            rec["close_star_min_mean"] = float(np.nanmean(g.loc[is_star > 0, "min"].to_numpy(float))) if (is_star > 0).any() else np.nan
            rec["close_bench_min_share"] = share(mins * (1.0 - st))
            rec["close_nonshooter_min_share"] = share(mins * g["is_nonshooter"].to_numpy(float))
            rec["close_defspec_min_share"] = share(mins * g["is_defspec"].to_numpy(float))
            rec["close_offspec_min_share"] = share(mins * g["is_offspec"].to_numpy(float))
            rec["close_offdef_balance"] = float(np.nansum(mins * (g["def_score"].to_numpy(float) - g["off_score"].to_numpy(float)))) / max(tot, 1.0)
            # non-shooter bench proxy: minutes share of non-shooter bench players
            rec["close_nonshooter_bench_proxy"] = share(mins * g["is_nonshooter"].to_numpy(float) * (1.0 - st))
            rec["close_star_rest_flag"] = float(rec["close_star_min_mean"] < 30.0) if np.isfinite(rec["close_star_min_mean"]) else np.nan
            rec["close_star_shortfall"] = max(0.0, 34.0 - rec["close_star_min_mean"]) if np.isfinite(rec["close_star_min_mean"]) else np.nan
            rec["close_closing5_3pa_rate"] = float(np.average(top5["role_tpa_rate"].to_numpy(float), weights=np.maximum(top5["min"].to_numpy(float), 1e-6)))
            rec["close_closing5_def_balance"] = float(np.average((top5["def_score"] - top5["off_score"]).to_numpy(float), weights=np.maximum(top5["min"].to_numpy(float), 1e-6)))
            rec["close_closing5_height"] = float(np.average(top5["role_height"].to_numpy(float), weights=np.maximum(top5["min"].to_numpy(float), 1e-6)))
            ns_start = (g["is_nonshooter"].to_numpy(float) > 0.5) & (st > 0.5) & (g["min"].to_numpy(float) < 20.0)
            rec["close_nonshooter_starter_benchings"] = float(ns_start.sum()) / 5.0
        else:
            for c in ["close_starter_min_share", "close_top5_min_share", "close_star_min_share",
                      "close_star_min_mean", "close_bench_min_share", "close_nonshooter_min_share",
                      "close_defspec_min_share", "close_offspec_min_share", "close_offdef_balance",
                      "close_nonshooter_bench_proxy", "close_star_rest_flag", "close_star_shortfall",
                      "close_closing5_3pa_rate", "close_closing5_def_balance", "close_closing5_height",
                      "close_nonshooter_starter_benchings"]:
                rec[c] = np.nan
        if blow > 0:
            rec["blowout_star_min_mean"] = float(np.nanmean(g.loc[is_star > 0, "min"].to_numpy(float))) if (is_star > 0).any() else np.nan
        else:
            rec["blowout_star_min_mean"] = np.nan
        rec["_top5_ids"] = top5_ids
        rows.append(rec)
    raw = pd.DataFrame(rows)
    # closing5 churn vs previous team game (top5 overlap)
    raw = raw.sort_values(["team", "date_ord", "gid"]).reset_index(drop=True)
    churn = np.full(len(raw), np.nan)
    prev = {}
    for i, r in raw.iterrows():
        team = r["team"]
        pv = prev.get(team)
        if pv is not None and r["top5_ids"] and pv[1]:
            a = set(str(r["top5_ids"]).split("|")); b = set(str(pv[1]).split("|"))
            c = 1.0 - len(a & b) / 5.0 if len(a) == 5 and len(b) == 5 else np.nan
            if r["close_game"] > 0:
                churn[i] = c
        prev[team] = (r["date_ord"], r["top5_ids"])
    raw["close_closing5_churn"] = churn
    raw = raw.drop(columns=["_top5_ids", "top5_ids"], errors="ignore")
    for c in BOX_RAW_COLS:
        if c not in raw.columns:
            raw[c] = np.nan
        raw[c] = pd.to_numeric(raw[c], errors="coerce")
    log(f"box raw team-games={len(raw):,} close_team_games={int((raw['close_game'] > 0).sum()):,}")
    return raw


def build_causal_prior(raw, raw_cols, value_cols, window, min_periods=2, prefix="tm_"):
    """Per-team rolling prior (shifted 1 row, strictly earlier games)."""
    r = raw.sort_values(["team", "date_ord", "gid"]).reset_index(drop=True)
    out = r[["gid", "date_ord", "team"]].copy()
    g = r.groupby("team", sort=False)
    for c in value_cols:
        if c not in r.columns:
            r[c] = np.nan
        r[c] = pd.to_numeric(r[c], errors="coerce")
        out[prefix + c] = g[c].transform(lambda s: s.shift(1).rolling(window, min_periods=min_periods).mean())
    return out


def attach_prior(df, tbl, cols, prefix, key="team"):
    df = df.copy()
    l = df.reset_index().rename(columns={"index": "_row"})
    l["_dt"] = pd.to_datetime(l["date"].astype(str).str[:10], errors="coerce").map(
        lambda x: x.toordinal() if pd.notna(x) else -1).astype(np.int64)
    l["_key"] = l[key].astype(str).map(norm_team)
    r = tbl[["team", "date_ord"] + cols].copy()
    r["_rk"] = r["team"].astype(str)
    r = r.sort_values("date_ord")
    m = pd.merge_asof(l.sort_values("_dt"), r, left_on="_dt", right_on="date_ord",
                      left_by="_key", right_by="_rk", direction="backward",
                      allow_exact_matches=False)
    m = m.sort_values("_row").reset_index(drop=True)
    l = l.sort_values("_row").reset_index(drop=True)
    for c in cols:
        df[prefix + c] = m[c].to_numpy()
    return df

# ---------------------------------------------------------------------------
# Engineered closing-lineup feature blocks
# ---------------------------------------------------------------------------
BOX_FEATS = [
    "cl_close_starter_ret", "cl_close_top5_ret", "cl_close_star_ret", "cl_close_star_min",
    "cl_star_blowout_delta", "cl_close_bench_share", "cl_close_nonshooter_share",
    "cl_close_defspec_share", "cl_close_offspec_share", "cl_close_offdef_balance",
    "cl_close_nonshooter_bench_proxy", "cl_star_rest_flag", "cl_star_shortfall",
    "cl_closing5_churn", "cl_closing5_3pa", "cl_closing5_def_balance", "cl_closing5_height",
    "cl_nonshooter_starter_bench", "cl_close_rate", "cl_star_ret_x_min", "cl_star_rest_x_min",
    "cl_star_rest_x_bench", "cl_nonshooter_share_x_usage", "cl_offdef_balance_x_opp3pa",
    "op_cl_close_starter_ret", "op_cl_offdef_balance", "op_cl_nonshooter_share", "op_cl_star_rest",
]
PBP_FEATS = [
    "pbp_closing5_retention", "pbp_closing5_exact", "pbp_q4_close_starter", "pbp_q4_clutch_starter",
    "pbp_star_q4_off", "pbp_star_q4_early_off", "pbp_star_closing_presence", "pbp_star_longest_off",
    "pbp_offdef_swap_close", "pbp_nonshooter_bench_close", "pbp_offdef_swap_clutch",
    "pbp_nonshooter_bench_clutch", "pbp_closing5_3pa", "pbp_closing5_height",
    "pbp_closing5_offdef_balance", "pbp_q4_close_distinct", "pbp_q4_close_subs",
    "pbp_offdef_swaps_close_cnt", "pbp_nonshooter_bench_close_cnt", "pbp_star_ret_x_min",
    "pbp_star_rest_x_min", "pbp_nonshooter_bench_x_usage", "pbp_offdef_swap_x_opp3pa",
    "pbp_star_rest_x_close_rate", "op_pbp_star_q4_off", "op_pbp_offdef_swap_close",
    "op_pbp_closing5_retention", "op_pbp_nonshooter_bench_close",
]


def add_cl_features(df, box_prior, pbp_prior):
    df = df.copy()
    if "date" not in df.columns or "team" not in df.columns:
        for f in BOX_FEATS + PBP_FEATS:
            df[f] = np.nan
        return df
    df = attach_prior(df, box_prior, BOX_RAW_COLS, "tm_", key="team")
    df = attach_prior(df, box_prior, BOX_RAW_COLS, "op_", key="opp")
    df = attach_prior(df, pbp_prior, PBP_RAW_COLS, "tm_", key="team")
    df = attach_prior(df, pbp_prior, PBP_RAW_COLS, "op_", key="opp")
    n = len(df)
    sgn = np.where(pd.to_numeric(df.get("side_yes", 0), errors="coerce").fillna(0).to_numpy() == 1, 1.0, -1.0)

    def c(name, default=np.nan):
        if name in df.columns:
            return pd.to_numeric(df[name], errors="coerce").to_numpy(float)
        return np.full(n, default, dtype=float)

    pmin = np.clip(np.nan_to_num(c("prior_min_mean", 22.0), nan=22.0) / 36.0, 0.0, 1.2)
    usage = np.clip(np.nan_to_num(c("prior_rate", 0.4), nan=0.4), 0.0, 3.0)
    opp3 = np.clip(np.nan_to_num(c("opp_3pa_share", 0.35), nan=0.35), 0.0, 1.0)
    nz = lambda x: np.nan_to_num(x, nan=np.nan)
    cl = lambda x, lo, hi: np.clip(x, lo, hi)
    tm_ret = cl(c("tm_close_starter_min_share"), 0, 1)
    tm_star_share = cl(c("tm_close_star_min_share"), 0, 1)
    tm_star_mean = c("tm_close_star_min_mean")
    tm_blow_star = c("tm_blowout_star_min_mean")
    tm_rest = cl(c("tm_close_star_rest_flag"), 0, 1)
    tm_ns = cl(c("tm_close_nonshooter_min_share"), 0, 1)
    tm_od = cl(c("tm_close_offdef_balance"), -2, 2)
    tm_close_rate = cl(c("tm_close_game"), 0, 1)
    op_ret = cl(c("op_close_starter_min_share"), 0, 1)
    op_od = cl(c("op_close_offdef_balance"), -2, 2)
    op_ns = cl(c("op_close_nonshooter_min_share"), 0, 1)
    op_rest = cl(c("op_close_star_rest_flag"), 0, 1)
    p_ret5 = cl(c("tm_closing5_retention_last5"), 0, 1)
    p_off = cl(c("tm_star_q4_off_share_close"), 0, 1)
    p_swap = cl(c("tm_q4_offdef_swap_rate_close"), 0, 1)
    p_ns_bench = cl(c("tm_q4_nonshooter_bench_rate_close"), 0, 1)
    p_pres = cl(c("tm_star_closing_presence_final3"), 0, 1)
    p_clutch_ns = cl(c("tm_q4_nonshooter_bench_rate_clutch"), 0, 1)
    feats = {
        "cl_close_starter_ret": sgn * tm_ret,
        "cl_close_top5_ret": sgn * cl(c("tm_close_top5_min_share"), 0, 1),
        "cl_close_star_ret": sgn * tm_star_share,
        "cl_close_star_min": sgn * cl(tm_star_mean / 36.0, 0, 1.5),
        "cl_star_blowout_delta": sgn * cl((tm_star_mean - tm_blow_star) / 10.0, -2, 2),
        "cl_close_bench_share": sgn * cl(c("tm_close_bench_min_share"), 0, 1),
        "cl_close_nonshooter_share": sgn * tm_ns,
        "cl_close_defspec_share": sgn * cl(c("tm_close_defspec_min_share"), 0, 1),
        "cl_close_offspec_share": sgn * cl(c("tm_close_offspec_min_share"), 0, 1),
        "cl_close_offdef_balance": sgn * tm_od,
        "cl_close_nonshooter_bench_proxy": sgn * cl(c("tm_close_nonshooter_bench_proxy"), 0, 1),
        "cl_star_rest_flag": sgn * tm_rest,
        "cl_star_shortfall": sgn * cl(c("tm_close_star_shortfall") / 5.0, 0, 2),
        "cl_closing5_churn": sgn * cl(c("tm_close_closing5_churn"), 0, 1),
        "cl_closing5_3pa": sgn * cl(c("tm_close_closing5_3pa_rate"), 0, 1),
        "cl_closing5_def_balance": sgn * cl(c("tm_close_closing5_def_balance"), -2, 2),
        "cl_closing5_height": sgn * cl((c("tm_close_closing5_height") - 78.5) / 3.0, -2, 2),
        "cl_nonshooter_starter_bench": sgn * cl(c("tm_close_nonshooter_starter_benchings"), 0, 1),
        "cl_close_rate": sgn * tm_close_rate,
        "cl_star_ret_x_min": sgn * tm_star_share * pmin,
        "cl_star_rest_x_min": sgn * tm_rest * pmin,
        "cl_star_rest_x_bench": sgn * tm_rest * (1.0 - pmin),
        "cl_nonshooter_share_x_usage": sgn * tm_ns * usage,
        "cl_offdef_balance_x_opp3pa": sgn * tm_od * opp3,
        "op_cl_close_starter_ret": sgn * op_ret,
        "op_cl_offdef_balance": sgn * op_od,
        "op_cl_nonshooter_share": sgn * op_ns,
        "op_cl_star_rest": sgn * op_rest,
        "pbp_closing5_retention": sgn * p_ret5,
        "pbp_closing5_exact": sgn * cl(c("tm_closing5_exact_last5"), 0, 1),
        "pbp_q4_close_starter": sgn * cl(c("tm_q4_close_starter_share"), 0, 1),
        "pbp_q4_clutch_starter": sgn * cl(c("tm_q4_clutch_starter_share"), 0, 1),
        "pbp_star_q4_off": sgn * p_off,
        "pbp_star_q4_early_off": sgn * cl(c("tm_star_q4_early_off_share_close"), 0, 1),
        "pbp_star_closing_presence": sgn * p_pres,
        "pbp_star_longest_off": sgn * cl(c("tm_star_q4_longest_off_secs_close") / 120.0, 0, 2),
        "pbp_offdef_swap_close": sgn * p_swap,
        "pbp_nonshooter_bench_close": sgn * p_ns_bench,
        "pbp_offdef_swap_clutch": sgn * cl(c("tm_q4_offdef_swap_rate_clutch"), 0, 1),
        "pbp_nonshooter_bench_clutch": sgn * p_clutch_ns,
        "pbp_closing5_3pa": sgn * cl(c("tm_closing5_3pa_rate"), 0, 1),
        "pbp_closing5_height": sgn * cl((c("tm_closing5_height") - 78.5) / 3.0, -2, 2),
        "pbp_closing5_offdef_balance": sgn * cl(c("tm_closing5_offdef_balance"), -2, 2),
        "pbp_q4_close_distinct": sgn * cl(c("tm_q4_close_distinct_players") / 10.0, 0, 1),
        "pbp_q4_close_subs": sgn * cl(c("tm_q4_close_subs") / 5.0, 0, 1),
        "pbp_offdef_swaps_close_cnt": sgn * cl(c("tm_q4_close_offdef_swaps"), 0, 3),
        "pbp_nonshooter_bench_close_cnt": sgn * cl(c("tm_q4_close_nonshooter_bench"), 0, 3),
        "pbp_star_ret_x_min": sgn * p_pres * pmin,
        "pbp_star_rest_x_min": sgn * p_off * pmin,
        "pbp_nonshooter_bench_x_usage": sgn * p_clutch_ns * usage,
        "pbp_offdef_swap_x_opp3pa": sgn * p_swap * opp3,
        "pbp_star_rest_x_close_rate": sgn * p_off * tm_close_rate,
        "op_pbp_star_q4_off": sgn * cl(c("op_star_q4_off_share_close"), 0, 1),
        "op_pbp_offdef_swap_close": sgn * cl(c("op_q4_offdef_swap_rate_close"), 0, 1),
        "op_pbp_closing5_retention": sgn * cl(c("op_closing5_retention_last5"), 0, 1),
        "op_pbp_nonshooter_bench_close": sgn * cl(c("op_q4_nonshooter_bench_rate_close"), 0, 1),
    }
    for k, v in feats.items():
        df[k] = np.asarray(v, dtype=float)
    return df


# ---------------------------------------------------------------------------
# Model fitting utilities (FBQ-458 soft-monotone ridge + free-sign new block)
# ---------------------------------------------------------------------------
def standardize_fit(df, feats):
    X = df[feats].to_numpy(dtype=float)
    mu = np.zeros(len(feats)); sd = np.ones(len(feats))
    for j in range(len(feats)):
        v = X[:, j]
        ok = np.isfinite(v)
        if ok.any():
            mu[j] = float(v[ok].mean())
            sd[j] = float(v[ok].std())
            if sd[j] < 1e-9:
                sd[j] = 1.0
    return mu, sd


def transform_X(df, feats, mu, sd):
    X = df[feats].to_numpy(dtype=float)
    X = np.where(np.isfinite(X), X, mu[None, :])
    Xs = (X - mu[None, :]) / sd[None, :]
    Xs = np.where(np.isfinite(Xs), Xs, 0.0)
    return Xs


def fit_ridge(X, y, lam=LAM, maxiter=150, w0=None, free_mask=None):
    y = np.asarray(y, dtype=float)
    n, p = X.shape
    if n < 200 or len(np.unique(y)) < 2:
        return None, 0.0, 0
    pbar = float(np.clip(y.mean(), 1e-3, 1 - 1e-3))
    b0 = float(np.log(pbar / (1 - pbar)))

    def obj(theta):
        w = theta[:-1]; b = theta[-1]
        z = X @ w + b
        pr = expit(z)
        loss = np.sum(np.logaddexp(0.0, z) - y * z) + 0.5 * lam * np.sum(w * w)
        g = X.T @ (pr - y)
        grad = np.concatenate([g + lam * w, [np.sum(pr - y)]])
        return float(loss), grad

    if w0 is None or len(w0) != p:
        th0 = np.concatenate([np.full(p, 0.05), [b0]])
    else:
        th0 = np.concatenate([np.asarray(w0, float), [b0]])
    if free_mask is None:
        bounds = [(0.0, None)] * p + [(None, None)]
    else:
        bounds = [((None, None) if bool(free_mask[j]) else (0.0, None)) for j in range(p)] + [(None, None)]
    res = minimize(obj, th0, jac=True, method="L-BFGS-B", bounds=bounds, options={"maxiter": int(maxiter)})
    w = res.x[:-1].copy()
    if free_mask is None or not np.any(free_mask):
        w = np.clip(w, 0.0, None)
    if float(np.sum(np.abs(w))) < 1e-9:
        w = np.full(p, 0.1)
    return w, float(res.x[-1]), int(res.nit)


def fit_panel(train, feats, maxiter=150, warm=None, lam=LAM, free_feats=None):
    free_feats = set(free_feats or [])
    free_mask = np.array([f in free_feats for f in feats], dtype=bool) if free_feats else None
    models = {}
    for st in STATS:
        sub = train[train["stat"].astype(str) == st]
        if len(sub) < 300:
            models[st] = None
            continue
        mu, sd = standardize_fit(sub, feats)
        X = transform_X(sub, feats, mu, sd)
        y = pd.to_numeric(sub["y"], errors="coerce").to_numpy(float)
        w0 = None
        if warm is not None and warm.get(st) is not None and len(warm[st]) == len(feats):
            w0 = warm[st]
        w, b, nit = fit_ridge(X, y, lam=lam, maxiter=maxiter, w0=w0, free_mask=free_mask)
        models[st] = {"mu": mu, "sd": sd, "coef": w, "intercept": b, "nit": nit}
    return models


def score_panel(df, models, feats):
    out = np.full(len(df), np.nan)
    st_arr = df["stat"].astype(str).to_numpy()
    for st in STATS:
        mask = st_arr == st
        if not mask.any():
            continue
        m = models.get(st)
        if m is None:
            continue
        Xs = transform_X(df.loc[mask], feats, m["mu"], m["sd"])
        out[mask] = expit(Xs @ m["coef"] + m["intercept"])
    if not np.isfinite(out).all():
        out[~np.isfinite(out)] = 0.5
    return np.clip(out, 0.005, 0.995)


def thresholds_from_scores(p, deciles=DECILES):
    return {f"q{100 - d}": float(np.quantile(p, 1.0 - d / 100.0)) for d in deciles}


def _point_metrics(y, p, b1):
    br1 = (b1 - y) ** 2; brp = (p - y) ** 2
    ll1 = -(y * np.log(b1) + (1 - y) * np.log(1 - b1))
    llp = -(y * np.log(p) + (1 - y) * np.log(1 - p))
    return {"n": int(len(y)), "hit": safe(y.mean()), "brier_b1": safe(br1.mean()),
            "brier_p": safe(brp.mean()), "dBrier": safe(br1.mean() - brp.mean()),
            "logloss_b1": safe(ll1.mean()), "logloss_p": safe(llp.mean()),
            "dLogLoss": safe(ll1.mean() - llp.mean()),
            "bust_all": safe(1 - y.mean()), "mean_b1": safe(b1.mean()), "mean_p": safe(p.mean())}


def eval_with_boot(test_df, p_pred, b1, train_p, fold_name, model_name, tests, add_formal_tests=True):
    y = pd.to_numeric(test_df["y"], errors="coerce").to_numpy(float)
    b1 = np.clip(np.asarray(b1, dtype=float), 0.005, 0.995)
    p = np.clip(np.asarray(p_pred, dtype=float), 0.005, 0.995)
    thresholds = thresholds_from_scores(train_p)
    gid = test_df["gid"].astype(str).to_numpy()
    date = test_df["date"].astype(str).str[:10].to_numpy()
    out = {"thresholds": {k: safe(v) for k, v in thresholds.items()}, "full": _point_metrics(y, p, b1), "deciles": {}, "bands": {}}
    br1 = (b1 - y) ** 2; brp = (p - y) ** 2
    ll1 = -(y * np.log(b1) + (1 - y) * np.log(1 - b1))
    llp = -(y * np.log(p) + (1 - y) * np.log(1 - p))
    for di, dec in enumerate(DECILES):
        thr = thresholds[f"q{100 - dec}"]
        mask = p >= thr
        n = int(mask.sum())
        if n == 0:
            out["deciles"][f"top{dec}"] = {"n": 0}
            continue
        ys = y[mask]; b1m = b1[mask]; pmv = p[mask]; gs = gid[mask]; ds = date[mask]
        dbr = br1[mask] - brp[mask]; dll = ll1[mask] - llp[mask]
        hmb = ys - b1m
        bg = boot_mean(dbr, gs, B_BOOT, SEED + 1000 + di, "gt0")
        bd = boot_mean(dbr, ds, B_BOOT, SEED + 2000 + di, "gt0")
        lg = boot_mean(dll, gs, B_BOOT, SEED + 3000 + di, "gt0")
        ld = boot_mean(dll, ds, B_BOOT, SEED + 4000 + di, "gt0")
        hg = boot_mean(hmb, gs, B_BOOT, SEED + 5000 + di, "gt0")
        hd = boot_mean(hmb, ds, B_BOOT, SEED + 6000 + di, "gt0")
        rg_bust = boot_mean(ys - b1m, gs, B_BOOT, SEED + 7000 + di, "gt0")
        rd_bust = boot_mean(ys - b1m, ds, B_BOOT, SEED + 8000 + di, "gt0")
        pm = _point_metrics(ys, pmv, b1m)
        rec = dict(pm)
        rec.update({"n_games": int(pd.Series(gs).nunique()), "n_dates": int(pd.Series(ds).nunique()),
                    "dBrier_ci_gid": bg.get("ci95"), "dBrier_ci_date": bd.get("ci95"),
                    "dBrier_p_gid": bg.get("p"), "dBrier_p_date": bd.get("p"),
                    "dLogLoss_ci_gid": lg.get("ci95"), "dLogLoss_ci_date": ld.get("ci95"),
                    "dLogLoss_p_gid": lg.get("p"), "dLogLoss_p_date": ld.get("p"),
                    "hit_minus_b1_ci_gid": hg.get("ci95"), "hit_minus_b1_ci_date": hd.get("ci95"),
                    "tail_bust_reduction_vs_b1": safe(float((ys - b1m).mean())),
                    "bust_reduction_ci_gid": rg_bust.get("ci95"), "bust_reduction_ci_date": rd_bust.get("ci95"),
                    "bust_reduction_p_gid": rg_bust.get("p"), "bust_reduction_p_date": rd_bust.get("p")})
        out["deciles"][f"top{dec}"] = rec
        if add_formal_tests:
            pref = f"{fold_name}|{model_name}|top{dec}"
            add_formal(tests, pref + "|dBrier", f"{model_name}_HIST_DBRIER", fold_name, "dBrier",
                       float(dbr.mean()), bg.get("ci95"), bd.get("ci95"), bg.get("p"), bd.get("p"), n, len(y),
                       {"decile": dec, "n_games": rec["n_games"], "n_dates": rec["n_dates"]})
            add_formal(tests, pref + "|dLogLoss", f"{model_name}_HIST_DLL", fold_name, "dLogLoss",
                       float(dll.mean()), lg.get("ci95"), ld.get("ci95"), lg.get("p"), ld.get("p"), n, len(y),
                       {"decile": dec})
            add_formal(tests, pref + "|tail_bust_reduction_vs_b1", f"{model_name}_HIST_BUST_RED", fold_name,
                       "tail_bust_reduction_vs_b1", float((ys - b1m).mean()), rg_bust.get("ci95"), rd_bust.get("ci95"),
                       rg_bust.get("p"), rd_bust.get("p"), n, len(y), {"decile": dec})
    # price bands (75-92c YES floors and 35-65c underdog/coinflip sides)
    for bi, (bname, lo, hi) in enumerate([("35_65", 0.35, 0.65), ("75_92", 0.75, 0.92)]):
        band_mask = (b1 >= lo) & (b1 <= hi)
        idxs = np.where(band_mask)[0]
        if len(idxs) < MIN_ROI_N:
            out["bands"][bname] = {"n": int(len(idxs)), "note": "n<20"}
            continue
        # all rows in band
        for subname, sub_idx in [(bname, idxs)] + [(f"{bname}_top10", idxs[np.argsort(-p[idxs], kind="mergesort")[:max(1, int(round(len(idxs) * 0.10)))]])]:
            n = len(sub_idx)
            if n < MIN_ROI_N:
                out["bands"][subname] = {"n": int(n)}
                continue
            ys = y[sub_idx]; b1m = b1[sub_idx]; pmv = p[sub_idx]; gs = gid[sub_idx]; ds = date[sub_idx]
            dbr = br1[sub_idx] - brp[sub_idx]; dll = ll1[sub_idx] - llp[sub_idx]
            bg = boot_mean(dbr, gs, B_BOOT, SEED + 11000 + bi, "gt0")
            bd = boot_mean(dbr, ds, B_BOOT, SEED + 12000 + bi, "gt0")
            lg = boot_mean(dll, gs, B_BOOT, SEED + 13000 + bi, "gt0")
            ld = boot_mean(dll, ds, B_BOOT, SEED + 14000 + bi, "gt0")
            rg_bust = boot_mean(ys - b1m, gs, B_BOOT, SEED + 15000 + bi, "gt0")
            rd_bust = boot_mean(ys - b1m, ds, B_BOOT, SEED + 16000 + bi, "gt0")
            pm = _point_metrics(ys, pmv, b1m)
            rec = dict(pm)
            rec.update({"n_games": int(pd.Series(gs).nunique()), "n_dates": int(pd.Series(ds).nunique()),
                        "dBrier_ci_gid": bg.get("ci95"), "dBrier_ci_date": bd.get("ci95"),
                        "dLogLoss_ci_gid": lg.get("ci95"), "dLogLoss_ci_date": ld.get("ci95"),
                        "tail_bust_reduction_vs_b1": safe(float((ys - b1m).mean())),
                        "bust_reduction_ci_gid": rg_bust.get("ci95"), "bust_reduction_ci_date": rd_bust.get("ci95")})
            out["bands"][subname] = rec
            if add_formal_tests and n >= 50:
                pref = f"{fold_name}|{model_name}|{subname}"
                add_formal(tests, pref + "|dBrier", f"{model_name}_HIST_DBRIER", fold_name, "dBrier",
                           float(dbr.mean()), bg.get("ci95"), bd.get("ci95"), bg.get("p"), bd.get("p"), n, len(y),
                           {"band": subname})
                add_formal(tests, pref + "|dLogLoss", f"{model_name}_HIST_DLL", fold_name, "dLogLoss",
                           float(dll.mean()), lg.get("ci95"), ld.get("ci95"), lg.get("p"), ld.get("p"), n, len(y),
                           {"band": subname})
                add_formal(tests, pref + "|tail_bust_reduction_vs_b1", f"{model_name}_HIST_BUST_RED", fold_name,
                           "tail_bust_reduction_vs_b1", float((ys - b1m).mean()), rg_bust.get("ci95"),
                           rd_bust.get("ci95"), rg_bust.get("p"), rd_bust.get("p"), n, len(y), {"band": subname})
    return out


def eval_incremental(test_df, p_new, p_base, fold_name, model_name, tests):
    y = pd.to_numeric(test_df["y"], errors="coerce").to_numpy(float)
    pn = np.clip(np.asarray(p_new, float), 0.005, 0.995)
    pb = np.clip(np.asarray(p_base, float), 0.005, 0.995)
    gid = test_df["gid"].astype(str).to_numpy(); date = test_df["date"].astype(str).str[:10].to_numpy()
    ll_n = -(y * np.log(pn) + (1 - y) * np.log(1 - pn))
    ll_b = -(y * np.log(pb) + (1 - y) * np.log(1 - pb))
    dll = ll_b - ll_n  # positive = new better than M37
    dbr = ((pb - y) ** 2) - ((pn - y) ** 2)
    out = {}
    for metric, d, seeds in [("dBrier", dbr, (21000, 22000)), ("dLogLoss", dll, (23000, 24000))]:
        bg = boot_mean(d, gid, B_BOOT, SEED + seeds[0], "gt0")
        bd = boot_mean(d, date, B_BOOT, SEED + seeds[1], "gt0")
        out[metric] = {"mean": safe(float(d.mean())), "ci_gid": bg.get("ci95"), "ci_date": bd.get("ci95"),
                       "p_gid": bg.get("p"), "p_date": bd.get("p")}
        add_formal(tests, f"{fold_name}|{model_name}|INC|{metric}", f"{model_name}_HIST_INC_{metric.upper()}",
                   fold_name, f"inc_{metric}", float(d.mean()), bg.get("ci95"), bd.get("ci95"),
                   bg.get("p"), bd.get("p"), len(y), len(y), {"vs": "M37"})
    return out


def make_inner_folds_2(train):
    ords = pd.to_datetime(train["date"].astype(str).str[:10]).map(datetime.toordinal).to_numpy()
    q60, q85 = np.quantile(ords, [0.60, 0.85]).astype(float)
    folds = []
    for lo, hi in [(q60, q85), (q85, float(ords.max()) + 1.0)]:
        tr = train.loc[ords <= lo].copy()
        va = train.loc[(ords > lo) & (ords <= hi)].copy()
        if len(tr) >= 1000 and len(va) >= 300:
            folds.append((tr, va))
    if not folds:
        n = len(train)
        folds = [(train.iloc[:int(n * 0.6)].copy(), train.iloc[int(n * 0.6):].copy())]
    return folds


def corr_prune_new(train, old_feats, new_feats, thresh=0.95):
    if not new_feats:
        return []
    cols = list(old_feats) + list(new_feats)
    X = train[cols].apply(pd.to_numeric, errors="coerce")
    X = X.fillna(X.mean())
    sd = X.std().to_numpy(float)
    keep_cols = [c for c, v in zip(cols, sd > 1e-9) if v]
    if len(keep_cols) < 2:
        return []
    C = np.abs(np.corrcoef(X[keep_cols].to_numpy(float), rowvar=False))
    idx = {c: i for i, c in enumerate(keep_cols)}
    kept = []
    for f in new_feats:
        if f not in idx:
            continue
        i = idx[f]
        if all(C[i, idx[o]] < thresh for o in old_feats if o in idx):
            if all(C[i, idx[o]] < thresh for o in kept if o in idx):
                kept.append(f)
    return kept


def inner_screen_scores(inner_pairs, old_feats, new_feats):
    agg = {f: [] for f in new_feats}; weights = []
    for itr, iva in inner_pairs:
        m37 = fit_panel(itr, old_feats, maxiter=80)
        p37 = np.clip(score_panel(iva, m37, old_feats), 0.005, 0.995)
        y = pd.to_numeric(iva["y"], errors="coerce").to_numpy(float)
        z0 = logit(p37)
        base_ll = float(np.mean(-(y * np.log(p37) + (1 - y) * np.log(1 - p37))))
        for f in new_feats:
            v = pd.to_numeric(itr[f], errors="coerce").to_numpy(float)
            ok = np.isfinite(v)
            mu = float(v[ok].mean()) if ok.any() else 0.0
            sd = float(v[ok].std()) if ok.any() else 0.0
            if sd < 1e-12:
                agg[f].append(0.0); continue
            xv = pd.to_numeric(iva[f], errors="coerce").to_numpy(float)
            xv = np.where(np.isfinite(xv), xv, mu)
            x = (xv - mu) / sd
            if float(np.std(x)) < 1e-12:
                agg[f].append(0.0); continue
            b = 0.0
            for _ in range(10):
                pr = expit(z0 + b * x)
                g = float(np.sum(x * (y - pr)))
                h = float(np.sum(x * x * pr * (1 - pr))) + 1e-6
                b = float(np.clip(b + g / h, -3.0, 3.0))
            pr = np.clip(expit(z0 + b * x), 0.005, 0.995)
            new_ll = float(np.mean(-(y * np.log(pr) + (1 - y) * np.log(1 - pr))))
            agg[f].append(base_ll - new_ll)
        weights.append(len(iva))
    return {f: (float(np.mean(vals)) if vals else 0.0) for f, vals in agg.items()}


def build_candidate_features(cid, old_feats, new_feats, inner_scores, train_for_corr):
    if cid == "S37":
        return list(old_feats)
    if cid == "ALL":
        return list(old_feats) + list(new_feats)
    if cid == "CORR":
        return list(old_feats) + corr_prune_new(train_for_corr, old_feats, new_feats)
    if cid in ("TOP8", "TOP16"):
        k = 8 if cid == "TOP8" else 16
        ranked = sorted([f for f in new_feats if inner_scores.get(f, 0.0) > 0],
                        key=lambda f: -inner_scores.get(f, 0.0))[:k]
        return list(old_feats) + ranked
    raise ValueError(cid)


CAND_IDS = ["S37", "ALL", "CORR", "TOP8", "TOP16"]


def nested_select_and_fit(train, old_feats, new_feats, label):
    inner = make_inner_folds_2(train)
    inner_eval = {cid: {"ll": [], "brier": [], "n": []} for cid in CAND_IDS}
    screen_by_fold = []
    for itr, iva in inner:
        m37 = fit_panel(itr, old_feats, maxiter=100)
        p37 = np.clip(score_panel(iva, m37, old_feats), 0.005, 0.995)
        y = pd.to_numeric(iva["y"], errors="coerce").to_numpy(float)
        screens = inner_screen_scores([(itr, iva)], old_feats, new_feats)
        screen_by_fold.append(screens)
        cand_lists = {cid: build_candidate_features(cid, old_feats, new_feats, screens, itr) for cid in CAND_IDS}
        for cid in CAND_IDS:
            fl = cand_lists[cid]
            if cid == "S37":
                pv = p37
            else:
                mods = fit_panel(itr, fl, maxiter=100, free_feats=(set(fl) - set(old_feats)))
                pv = score_panel(iva, mods, fl)
                del mods
            n = len(iva)
            ll = float(np.mean(-(y * np.log(pv) + (1 - y) * np.log(1 - pv))))
            br = float(np.mean((pv - y) ** 2))
            inner_eval[cid]["ll"].append(ll * n); inner_eval[cid]["brier"].append(br * n); inner_eval[cid]["n"].append(n)
    summary = {}
    for cid in CAND_IDS:
        ns = np.array(inner_eval[cid]["n"], dtype=float); tot = ns.sum()
        summary[cid] = {"mean_logloss": safe(float(np.sum(inner_eval[cid]["ll"]) / tot), 8) if tot > 0 else None,
                        "mean_brier": safe(float(np.sum(inner_eval[cid]["brier"]) / tot), 8) if tot > 0 else None,
                        "n_val": int(tot)}
    best_cid = min(CAND_IDS, key=lambda c: (summary[c]["mean_logloss"] if summary[c]["mean_logloss"] is not None else 1e9,
                                             summary[c]["mean_brier"] if summary[c]["mean_brier"] is not None else 1e9))
    mean_screen = {f: float(np.mean([sc.get(f, 0.0) for sc in screen_by_fold])) for f in new_feats}
    final_feats = build_candidate_features(best_cid, old_feats, new_feats, mean_screen, train)
    log(f"  {label} nested selected={best_cid} n_feats={len(final_feats)} best_inner_ll={summary[best_cid]['mean_logloss']}")
    return {"selected": best_cid, "inner_cv": summary, "final_feats": final_feats,
            "screen_scores": {k: safe(v, 8) for k, v in mean_screen.items()}}


def load_base_phys(full_phys=False):
    base_cols = ["gid", "pid", "stat", "dvp_stat", "dvp_posg_pts", "dvp_posg_reb",
                 "dvp_posg_ast", "dvp_posg_tpm", "pace_game", "blowout_proxy", "blowout_rate_prior",
                 "altitude_visitor", "rest_days", "b2b", "three_in_four", "four_in_six",
                 "games_last7", "travel_miles", "tz_shift", "opp_b2b", "rest_adv", "p_pf36",
                 "z_mean", "prior_over_main", "spread_proxy_home"]
    base = pd.read_parquet(NBA_BASE_PATH, columns=base_cols).copy()
    base["gid"] = base["gid"].astype(str); base["pid"] = base["pid"].astype(str)
    base["stat"] = base["stat"].astype(str)
    base = base.drop_duplicates(["gid", "pid", "stat"])
    base = base.add_prefix("b_").rename(columns={"b_gid": "gid", "b_pid": "pid", "b_stat": "stat"})
    phys = pd.read_parquet(PHYS_PATH).copy()
    phys["gid"] = phys["gid"].astype(str); phys["pid"] = phys["pid"].astype(str)
    pcols = ["gid", "pid"] + [c for c in ["nba_phys_size_vs_opp_fc", "nba_phys_rim_x_soft_rim",
                                           "nba_phys_oreb_x_opp_weak_dreb", "nba_phys_contact_x_soft_interior",
                                           "nba_p_rim_share_prior", "nba_p_fta36_prior",
                                           "nba_p_pf36_prior", "nba_phys_foul_trouble_risk",
                                           "nba_p_ftr_prior"] if c in phys.columns]
    phys = phys[pcols].drop_duplicates(["gid", "pid"])
    return base, phys


def merge_panel_base(df, base, phys):
    df = df.copy()
    for c in ["gid", "pid", "stat"]:
        df[c] = df[c].astype(str)
    df = df.merge(base, on=["gid", "pid", "stat"], how="left")
    df = df.merge(phys, on=["gid", "pid"], how="left", suffixes=("", "_phys"))
    return df


# ---------------------------------------------------------------------------
# Part 1: feature extraction audit
# ---------------------------------------------------------------------------
def run_part1(m410):
    log("PART 1: building causal PBP/box closing-lineup microstructure features")
    box_p, box_team = parse_box_multi()
    log(f"  box: games={box_team['gid'].nunique() if len(box_team) else 0}, player_rows={len(box_p):,}, team_rows={len(box_team):,}")
    role_tbl, allp = build_player_roles(box_p)
    pbp_raw = build_pbp_raw(box_p, role_tbl)
    tg_all = build_team_game_table(box_team)
    box_raw = build_box_raw(allp, role_tbl, tg_all)
    box_prior = build_causal_prior(box_raw, BOX_RAW_COLS, BOX_RAW_COLS, 15, min_periods=2, prefix="")
    pbp_prior = build_causal_prior(pbp_raw, PBP_RAW_COLS, PBP_RAW_COLS, 20, min_periods=2, prefix="")
    log(f"  prior tables: box={len(box_prior):,} pbp={len(pbp_prior):,}")
    pbp_dates = pbp_raw.groupby("date").size() if len(pbp_raw) else pd.Series(dtype=float)
    audit = {
        "coordinator": "team franchise as coach proxy (no coach-id field exists in any local NBA table)",
        "pbp_sources": ["data/nba_factors/summary_slim/*.json (2025-26 PBP)", "data/raw/nba_v2/summary/*.json (2026-27 PBP)",
                        "data/raw/nba_box/*.json + data/raw/nba_v2/box/*.json (2026-27 box)",
                        "data/nba_factors/player_features.pkl + data/nba_factors/team_games.pkl (2023-24..2025-26 box/PBP-derived)"],
        "box_games_2026_27": int(box_team["gid"].nunique()) if len(box_team) else 0,
        "pbp_games": int(pbp_raw["gid"].nunique()) if len(pbp_raw) else 0,
        "pbp_team_games": int(len(pbp_raw)),
        "pbp_dates": int(pbp_raw["date"].nunique()) if len(pbp_raw) else 0,
        "pbp_date_min": str(pbp_raw["date"].min()) if len(pbp_raw) else None,
        "pbp_date_max": str(pbp_raw["date"].max()) if len(pbp_raw) else None,
        "pbp_season_counts": {str(k): int(v) for k, v in pbp_raw.assign(season=np.where(pbp_raw["date"] >= "2026-07-01", "2026-27", "2025-26"))["season"].value_counts().items()} if len(pbp_raw) else {},
        "pbp_raw_means": {c: safe(float(pd.to_numeric(pbp_raw[c], errors="coerce").mean()), 4) for c in
                          ["closing5_retention_last5", "q4_close_starter_share", "star_q4_off_share_close",
                           "q4_offdef_swap_rate_close", "q4_nonshooter_bench_rate_close",
                           "star_q4_longest_off_secs_close", "close_game"] if c in pbp_raw.columns},
        "pbp_raw_nonnull": {c: safe(float(pd.to_numeric(pbp_raw[c], errors="coerce").notna().mean()), 4) for c in
                            ["closing5_retention_last5", "q4_close_starter_share", "star_q4_off_share_close",
                             "q4_offdef_swap_rate_close", "q4_nonshooter_bench_rate_close"] if c in pbp_raw.columns},
        "box_team_games": int(len(box_raw)),
        "box_close_team_games": int((box_raw["close_game"] > 0).sum()) if len(box_raw) else 0,
        "box_raw_means": {c: safe(float(pd.to_numeric(box_raw[c], errors="coerce").mean()), 4) for c in
                          ["close_starter_min_share", "close_star_min_share", "close_nonshooter_min_share",
                           "close_offdef_balance", "close_star_rest_flag", "close_closing5_churn"] if c in box_raw.columns},
        "coach_proxy_teams": int(box_raw["team"].nunique()) if len(box_raw) else 0,
        "features_box": BOX_FEATS, "features_pbp": PBP_FEATS,
        "feature_sources": {
            "box_closing": "prior 15-team-game rolling means (strictly prior dates) of close-game (|margin|<=5) starter/star/bench/non-shooter/off-def shares + player-role interactions",
            "pbp_microstructure": "prior 20-team-game rolling means (strictly prior dates) of exact Q4 closing-five retention, offense-for-defense swaps, clutch non-shooter benchings, star Q4 rest windows, closing-five spacing/height/defense",
            "player_roles": "prior 20 player-games expanding/shrunk usage, assists, 3PA rate, stocks, height -> off_score/def_score/non-shooter/star labels (leak-free)",
        },
        "translated_main_fair_rows_used": 0,
    }
    log(f"  PBP audit: games={audit['pbp_games']} dates={audit['pbp_dates']} ({audit['pbp_date_min']}..{audit['pbp_date_max']}); "
        f"box close team-games={audit['box_close_team_games']:,}")
    maps = m410.build_player_history(box_p)
    lookup = m410.build_team_lookup(box_p, box_team, maps)
    return {"box_p": box_p, "box_team": box_team, "maps": maps, "lookup": lookup,
            "box_prior": box_prior, "pbp_prior": pbp_prior, "audit": audit}

# ---------------------------------------------------------------------------
# Panel builders
# ---------------------------------------------------------------------------
def build_hist_panel(setup, m410, m458):
    hist = m410.load_hist_legs(setup["maps"], setup["lookup"])
    hist["gid"] = hist["gid"].astype(str); hist["pid"] = hist["pid"].astype(str)
    hist["stat"] = hist["stat"].astype(str)
    base, phys = load_base_phys()
    hist = merge_panel_base(hist, base, phys)
    del base, phys
    gc.collect()
    hist["stat"] = hist["stat"].astype(str)
    hist["side_yes"] = pd.to_numeric(hist["side_yes"], errors="coerce").fillna(0).astype(int)
    hist["y"] = pd.to_numeric(hist["y"], errors="coerce")
    hist["fair_b1"] = pd.to_numeric(hist["fair_b1"], errors="coerce")
    hist["date"] = hist["date"].astype(str).str[:10]
    hist["gid"] = hist["gid"].astype(str)
    hist["team"] = hist["team"].map(norm_team)
    hist["opp"] = hist["opp"].map(norm_team)
    hist = m458.build_soft_features(hist)
    hist = add_cl_features(hist, setup["box_prior"], setup["pbp_prior"])
    old_feats = list(m458.SOFT_FEATS)
    keep = ["gid", "pid", "date", "season", "stat", "side_yes", "y", "fair_b1", "line",
            "prior_n", "prior_mean", "prior_sd", "prior_min_mean", "prior_min_sd", "prior_rate"] + \
           old_feats + BOX_FEATS + PBP_FEATS
    hist = hist[[c for c in keep if c in hist.columns]].copy()
    for f in BOX_FEATS + PBP_FEATS:
        hist[f] = pd.to_numeric(hist[f], errors="coerce")
    return hist


def build_f3_panel(setup, m410, m458):
    res_map, n_scalar, n_other, g_audit = m410.load_results_map()
    f3, f3_meta = m410.build_f3_legs(setup["box_p"], setup["maps"], setup["lookup"], res_map)
    f3["gid"] = f3["gid"].astype(str); f3["pid"] = f3["pid"].astype(str); f3["stat"] = f3["stat"].astype(str)
    base, phys = load_base_phys()
    f3 = merge_panel_base(f3, base, phys)
    del base, phys
    gc.collect()
    f3["stat"] = f3["stat"].astype(str)
    f3["side_yes"] = pd.to_numeric(f3["side_yes"], errors="coerce").fillna(0).astype(int)
    f3["y"] = pd.to_numeric(f3["y"], errors="coerce")
    f3["fair_b1"] = pd.to_numeric(f3["fair_b1"], errors="coerce")
    f3["ask"] = pd.to_numeric(f3["ask"], errors="coerce")
    f3["bid"] = pd.to_numeric(f3["bid"], errors="coerce")
    f3["spread"] = pd.to_numeric(f3["spread"], errors="coerce")
    f3["date"] = f3["date"].astype(str).str[:10]
    f3["team"] = f3["team"].map(norm_team); f3["opp"] = f3["opp"].map(norm_team)
    f3 = m458.build_soft_features(f3)
    f3 = add_cl_features(f3, setup["box_prior"], setup["pbp_prior"])
    f3["side_str"] = np.where(f3["side_yes"] == 1, "yes", "no")
    old_feats = list(m458.SOFT_FEATS)
    keep = ["ticker", "gid", "pid", "date", "season", "stat", "side_yes", "side_str", "y", "fair_b1", "ask", "bid", "spread",
            "line", "dnp" if "dnp" in f3.columns else "stat", "prior_n", "prior_mean", "prior_sd",
            "prior_min_mean", "prior_min_sd", "prior_rate"] + old_feats + BOX_FEATS + PBP_FEATS
    f3 = f3[[c for c in keep if c in f3.columns]]
    f3 = f3.loc[:, ~f3.columns.duplicated()].copy()
    for f in BOX_FEATS + PBP_FEATS:
        f3[f] = pd.to_numeric(f3[f], errors="coerce")
    # global audit from results.jsonl via m410.load_results_map() (ticker-embedded ET slate dates)
    gbin = int(g_audit.get("global_binary_tickers", 0))
    gdates_n = int(g_audit.get("global_dates", 0))
    meta = dict(f3_meta)
    meta.update({"legs": int(len(f3)), "dates": int(f3["date"].nunique()),
                 "games": int(f3["gid"].nunique()), "date_min": str(f3["date"].min()),
                 "date_max": str(f3["date"].max()),
                 "global_binary_tickers": gbin,
                 "global_et_dates": gdates_n,
                 "global_date_min": g_audit.get("global_date_min"),
                 "global_date_max": g_audit.get("global_date_max"),
                 "global_date_source": "ticker-embedded ET slate date (e.g. 26DEC03) in results.jsonl across all sports; quote legs are NBA-only ET slate_date",
                 "n_scalar_dropped": int(n_scalar),
                 "n_results_other": int(n_other),
                 "coverage_gate": bool(len(f3) >= 23000 and f3["date"].nunique() >= 15 and
                                       gbin >= 23000 and gdates_n >= 15),
                 "feature_finite": {f: safe(float(np.isfinite(f3[f]).mean()), 4) for f in BOX_FEATS + PBP_FEATS},
                 "feature_nonzero_abs_gt_1e12": {f: safe(float((np.abs(f3[f]) > 1e-12).mean()), 4) for f in BOX_FEATS + PBP_FEATS}})
    # band counts on ask
    ask = f3["ask"].to_numpy(float); sy = f3["side_yes"].to_numpy()
    meta["band_counts"] = {
        "75_92_YES": int(((sy == 1) & (ask >= 0.75) & (ask <= 0.92)).sum()),
        "35_65": int(((ask >= 0.35) & (ask <= 0.65)).sum()),
        "75_92_ANY": int(((ask >= 0.75) & (ask <= 0.92)).sum()),
    }
    return f3, meta


# ---------------------------------------------------------------------------
# Part 2: F1/F2 real-vig consensus_main OOS + nested selection
# ---------------------------------------------------------------------------
def run_part2(m410, m458, setup, tests):
    log("PART 2: real-vig consensus_main panel + closing-lineup incremental models")
    cons = build_hist_panel(setup, m410, m458)
    old_feats = list(m458.SOFT_FEATS)
    box_feats = list(BOX_FEATS); pbp_feats = list(PBP_FEATS)
    log(f"  cons panel n={len(cons):,} seasons={cons['season'].value_counts().sort_index().to_dict()}")
    part2 = {
        "guardrail": "F1/F2 formal gate uses real-vig consensus_main ONLY (zero translated_main_fair)",
        "panel_audit": {"n_rows": int(len(cons)), "seasons": {str(k): int(v) for k, v in cons["season"].value_counts().sort_index().items()},
                        "n_games": int(cons["gid"].nunique()), "n_dates": int(cons["date"].nunique()),
                        "fair_quantiles": {str(q): safe(np.quantile(cons["fair_b1"], q)) for q in (0.05, 0.25, 0.5, 0.75, 0.95)},
                        "box_feature_finite": {f: safe(float(np.isfinite(cons[f]).mean()), 4) for f in box_feats},
                        "pbp_feature_finite": {f: safe(float(np.isfinite(cons[f]).mean()), 4) for f in pbp_feats},
                        "band_counts": {"35_65": int(((cons["fair_b1"] >= 0.35) & (cons["fair_b1"] <= 0.65)).sum()),
                                       "75_92": int(((cons["fair_b1"] >= 0.75) & (cons["fair_b1"] <= 0.92)).sum()),
                                       "75_92_YES": int(((cons["side_yes"] == 1) & (cons["fair_b1"] >= 0.75) & (cons["fair_b1"] <= 0.92)).sum())}},
        "old_features": old_feats, "box_features": box_feats, "pbp_features": pbp_feats,
        "folds": {}, "nested": {}, "models_all_seasons": {}}
    keep_models = {}
    for fold in ("F1", "F2"):
        fd = FOLDS[fold]
        train = cons[cons["season"].astype(str).isin(fd["train"])].copy()
        test = cons[cons["season"].astype(str).isin(fd["test"])].copy()
        log(f"  {fold}: train={len(train):,} test={len(test):,} gid_overlap={len(set(train['gid']) & set(test['gid']))}")
        models37 = fit_panel(train, old_feats, maxiter=200)
        models_box = fit_panel(train, old_feats + box_feats, maxiter=200, free_feats=box_feats)
        sel_box = nested_select_and_fit(train, old_feats, box_feats, f"{fold}_box")
        sel_box_feats = sel_box["final_feats"]
        models_box_pr = fit_panel(train, sel_box_feats, maxiter=200,
                                  free_feats=(set(sel_box_feats) - set(old_feats)))
        fold_res = {"train_n": int(len(train)), "test_n": int(len(test)),
                    "gid_overlap": int(len(set(train["gid"]) & set(test["gid"]))),
                    "nested_selected": sel_box["selected"], "nested_final_n_feats": len(sel_box_feats),
                    "nested_final_feats": sel_box_feats, "nested_inner_cv": sel_box["inner_cv"], "models": {}}
        preds = {}
        for mname, feats_use, mods, free in [
                ("M37", old_feats, models37, set()),
                ("MBOX", old_feats + box_feats, models_box, set(box_feats)),
                ("MBOX_PR", sel_box_feats, models_box_pr, set(sel_box_feats) - set(old_feats))]:
            p_tr = score_panel(train, mods, feats_use)
            p_te = score_panel(test, mods, feats_use)
            preds[mname] = p_te
            ev = eval_with_boot(test, p_te, test["fair_b1"].to_numpy(float), p_tr, fold, mname, tests, add_formal_tests=True)
            fold_res["models"][mname] = ev
            fold_res.setdefault("coefs", {})[mname] = {
                st: {f: safe(float(c), 5) for f, c in zip(feats_use, mods[st]["coef"]) if abs(c) > 0.005}
                for st in STATS if mods.get(st) is not None}
            log(f"    {fold} {mname}: full dBrier={ev['full']['dBrier']:.6f} dLL={ev['full']['dLogLoss']:.6f}; "
                f"top10 dBrier={ev['deciles'].get('top10', {}).get('dBrier')} dLL={ev['deciles'].get('top10', {}).get('dLogLoss')}")
        for mname in ("MBOX", "MBOX_PR"):
            fold_res["models"][mname]["incremental_vs_M37"] = eval_incremental(test, preds[mname], preds["M37"], fold, mname, tests)
        part2["folds"][fold] = fold_res
        part2["nested"][fold] = sel_box
        keep_models[fold] = {"M37": (old_feats, models37), "MBOX": (old_feats + box_feats, models_box),
                             "MBOX_PR": (sel_box_feats, models_box_pr)}
        del train, test
        gc.collect()
    # all-season models for F3
    log("  fitting all-season models (F3 training) + nested CV selection on 2023-24..2025-26")
    sel_box_f3 = nested_select_and_fit(cons, old_feats, box_feats, "F3_box")
    sel_all_f3 = nested_select_and_fit(cons, old_feats, box_feats + pbp_feats, "F3_all")
    box_pr_feats = sel_box_f3["final_feats"]
    all_pr_feats = sel_all_f3["final_feats"]
    models37_all = fit_panel(cons, old_feats, maxiter=200)
    models_box_all = fit_panel(cons, old_feats + box_feats, maxiter=200, free_feats=box_feats)
    models_box_pr_all = fit_panel(cons, box_pr_feats, maxiter=200, free_feats=(set(box_pr_feats) - set(old_feats)))
    models_all = fit_panel(cons, old_feats + box_feats + pbp_feats, maxiter=200, free_feats=box_feats + pbp_feats)
    models_pbp_pr_all = fit_panel(cons, all_pr_feats, maxiter=200, free_feats=(set(all_pr_feats) - set(old_feats)))
    part2["nested"]["F3_box"] = sel_box_f3
    part2["nested"]["F3_all"] = sel_all_f3
    part2["models_all_seasons"] = {"M37_feats": old_feats, "MBOX_feats": old_feats + box_feats,
                                    "MBOX_PR_feats": box_pr_feats, "MALL_feats": old_feats + box_feats + pbp_feats,
                                    "MPBP_PR_feats": all_pr_feats,
                                    "nested_selected_box": sel_box_f3["selected"],
                                    "nested_selected_all": sel_all_f3["selected"]}
    models_bundle = {
        "M37": (old_feats, models37_all),
        "MBOX": (old_feats + box_feats, models_box_all),
        "MBOX_PR": (box_pr_feats, models_box_pr_all),
        "MALL": (old_feats + box_feats + pbp_feats, models_all),
        "MPBP_PR": (all_pr_feats, models_pbp_pr_all),
    }
    del cons
    gc.collect()
    return part2, setup, models_bundle, tests

# ---------------------------------------------------------------------------
# Part 3: F3 real Kalshi ask evaluation, maker sim, frozen evaluator
# ---------------------------------------------------------------------------
def rank_top_mask(p, dec):
    n = len(p)
    k = max(1, int(round(n * dec / 100.0)))
    order = np.argsort(-np.asarray(p, dtype=float), kind="mergesort")
    mask = np.zeros(n, dtype=bool)
    mask[order[:k]] = True
    return mask


def _eval_f3_cell(f3, mask, p, model_name, cell_name, tests, add_formal_roi=True):
    n = int(mask.sum())
    if n < MIN_ROI_N:
        return {"n": n, "note": "n<20"}
    y = f3["y"].to_numpy(float)[mask]
    ask = np.clip(f3["ask"].to_numpy(float)[mask], 0.01, 0.99)
    fair = np.clip(f3["fair_b1"].to_numpy(float)[mask], 0.005, 0.995)
    pm = np.clip(np.asarray(p, float)[mask], 0.005, 0.995)
    gid = f3["gid"].astype(str).to_numpy()[mask]
    date = f3["date"].astype(str).to_numpy()[mask]
    fee = fee_taker_ceil(ask); cost = ask + fee; profit = y - cost
    rg = boot_ratio(profit, cost, gid, B_BOOT, SEED + 31000 + n % 97, "gt0")
    rd = boot_ratio(profit, cost, date, B_BOOT, SEED + 32000 + n % 97, "gt0")
    hg = boot_mean(y - fair, gid, B_BOOT, SEED + 33000 + n % 97, "gt0")
    hd = boot_mean(y - fair, date, B_BOOT, SEED + 34000 + n % 97, "gt0")
    rec = {"n": n, "n_games": int(pd.Series(gid).nunique()), "n_dates": int(pd.Series(date).nunique()),
           "hit": safe(y.mean()), "bust": safe(1 - y.mean()), "mean_ask": safe(ask.mean()),
           "mean_b1": safe(fair.mean()), "mean_p": safe(pm.mean()),
           "hit_minus_ask": safe((y - ask).mean()), "hit_minus_b1": safe((y - fair).mean()),
           "brier_b1": safe(((fair - y) ** 2).mean()), "brier_p": safe(((pm - y) ** 2).mean()),
           "logloss_b1": safe(-(y * np.log(fair) + (1 - y) * np.log(1 - fair)).mean()),
           "logloss_p": safe(-(y * np.log(pm) + (1 - y) * np.log(1 - pm)).mean()),
           "taker_roi_ceil": safe(rg.get("roi")), "roi_ci_gid": rg.get("ci95"),
           "roi_ci_date": rd.get("ci95"), "p_le0_gid": safe(rg.get("p_le0")),
           "p_le0_date": safe(rd.get("p_le0")),
           "hit_minus_b1_ci_gid": hg.get("ci95"), "hit_minus_b1_ci_date": hd.get("ci95")}
    if add_formal_roi:
        pref = f"F3|{model_name}|{cell_name}"
        add_formal(tests, pref + "|taker_roi_ceil", f"{model_name}_F3_TAKER_ROI", "F3", "taker_roi_ceil",
                   rg.get("roi"), rg.get("ci95"), rd.get("ci95"), rg.get("p_le0"), rd.get("p_le0"),
                   n, n, {"cell": cell_name, "n_dates": rec["n_dates"], "n_games": rec["n_games"]})
        add_formal(tests, pref + "|hit_minus_b1", f"{model_name}_F3_HIT_MINUS_B1", "F3", "hit_minus_b1",
                   float((y - fair).mean()), hg.get("ci95"), hd.get("ci95"), hg.get("p"), hd.get("p"),
                   n, n, {"cell": cell_name})
    return rec


def eval_f3_model(f3, p, model_name, tests):
    p = np.clip(np.asarray(p, float), 0.005, 0.995)
    ask = f3["ask"].to_numpy(float)
    sy = f3["side_yes"].to_numpy()
    out = {"full": _eval_f3_cell(f3, np.ones(len(f3), dtype=bool), p, model_name, "full", tests),
           "deciles": {}, "bands": {}}
    for dec in DECILES:
        mask = rank_top_mask(p, dec)
        out["deciles"][f"top{dec}"] = _eval_f3_cell(f3, mask, p, model_name, f"top{dec}", tests)
    bands = {
        "75_92_YES": (sy == 1) & (ask >= 0.75) & (ask <= 0.92),
        "35_65": (ask >= 0.35) & (ask <= 0.65),
    }
    for bname, bm in bands.items():
        idx = np.where(bm)[0]
        out["bands"][bname] = {"_band_n": int(len(idx))}
        if len(idx) < MIN_ROI_N:
            continue
        pb = p[idx]
        out["bands"][f"{bname}_all"] = _eval_f3_cell(f3, bm, p, model_name, f"{bname}_all", tests)
        order = np.argsort(-pb, kind="mergesort")
        for frac, tag in [(0.10, "top10"), (0.20, "top20")]:
            k = max(1, int(round(len(idx) * frac)))
            sel = np.zeros(len(f3), dtype=bool)
            sel[idx[order[:k]]] = True
            out["bands"][f"{bname}_{tag}"] = _eval_f3_cell(f3, sel, p, model_name, f"{bname}_{tag}", tests)
    return out


def run_maker_sim_f3(f3, p_primary, tests):
    log("  F3 maker fill-conditional sim via maker_fill_simulator on shadow_sim.parquet")
    sim = load_mod("maker_fill_simulator", SIM_PATH)
    sdf = sim.standardize_shadow_cache(SHADOW_SIM_PATH)
    sdf["sport"] = sdf["sport"].astype(str).str.upper()
    sdf["side"] = sdf["side"].astype(str).str.lower()
    sdf["ticker"] = sdf["ticker"].astype(str)
    sdf["gid"] = sdf["gid"].astype(str)
    sdf["slate_date"] = sdf["slate_date"].astype(str).str[:10]
    sdf = sdf[sdf["sport"] == "NBA"].copy()
    p_primary = np.clip(np.asarray(p_primary, float), 0.005, 0.995)
    ask = f3["ask"].to_numpy(float); sy = f3["side_yes"].to_numpy()
    top10 = rank_top_mask(p_primary, 10); top20 = rank_top_mask(p_primary, 20)
    band_h = (sy == 1) & (ask >= 0.75) & (ask <= 0.92)
    band_l = (ask >= 0.35) & (ask <= 0.65)
    sel_h10 = np.zeros(len(f3), dtype=bool)
    if band_h.any():
        idx = np.where(band_h)[0]; k = max(1, int(round(len(idx) * 0.10)))
        sel_h10[idx[np.argsort(-p_primary[idx], kind="mergesort")[:k]]] = True
    sel_l10 = np.zeros(len(f3), dtype=bool)
    if band_l.any():
        idx = np.where(band_l)[0]; k = max(1, int(round(len(idx) * 0.10)))
        sel_l10[idx[np.argsort(-p_primary[idx], kind="mergesort")[:k]]] = True
    fs = pd.DataFrame({"ticker": f3["ticker"].astype(str).to_numpy(),
                       "side_str": f3["side_str"].astype(str).to_numpy(),
                       "y_f3": f3["y"].to_numpy(float), "p_primary": p_primary,
                       "sel_top10": top10, "sel_top20": top20, "sel_band_h": band_h,
                       "sel_band_h_top10": sel_h10, "sel_band_l": band_l, "sel_band_l_top10": sel_l10})
    sub = sdf.merge(fs, left_on=["ticker", "side"], right_on=["ticker", "side_str"], how="inner")
    sub["hit"] = pd.to_numeric(sub["hit"], errors="coerce").fillna(0).astype(int)
    dates = sorted(sub["slate_date"].astype(str).unique().tolist())
    out = {"available": True, "source": "fbq404_work/shadow_sim.parquet (standardize_shadow_cache)",
           "n_shadow_nba_matched": int(len(sub)), "n_tickers": int(sub["ticker"].nunique()),
           "n_games": int(sub["gid"].nunique()), "n_dates": int(len(dates)), "dates": dates,
           "too_short_15d": bool(len(dates) < 15), "arms": {}, "adverse_selection": {}}
    arm_masks = {"full": np.ones(len(sub), dtype=bool), "top10": sub["sel_top10"].to_numpy(bool),
                 "top20": sub["sel_top20"].to_numpy(bool), "band75_92_YES": sub["sel_band_h"].to_numpy(bool),
                 "band75_92_top10": sub["sel_band_h_top10"].to_numpy(bool),
                 "band35_65": sub["sel_band_l"].to_numpy(bool), "band35_65_top10": sub["sel_band_l_top10"].to_numpy(bool)}
    for arm, mask in arm_masks.items():
        d = sub.loc[mask].copy()
        out["arms"][arm] = {"n": int(len(d)), "n_games": int(d["gid"].nunique()) if len(d) else 0,
                            "n_dates": int(d["slate_date"].nunique()) if len(d) else 0}
        for lbl, Lcol, Fcol in [("bid", "L_bid", "fill_bid"), ("bid1c_passive", "L_1c", "fill_1c")]:
            if len(d) == 0:
                continue
            cs = sim.cell_stats(d, Lcol, Fcol, B=1000, seed=SEED + 13000, rate=FEE_MAKER)
            point = (cs or {}).get("point", {}) if cs else {}
            keep_keys = ["n", "n_fill", "fill_rate", "y_all", "y_fill", "y_unfilled", "adverse_vs_all",
                         "adverse_vs_unfilled", "mean_ask", "roi_uncond_ceil", "roi_fill_ceil",
                         "roi_fill_ceil_07", "roi_fill_exact", "roi_fill_fee0", "n_games", "n_dates"]
            compact = {k: (safe(point.get(k), 6) if isinstance(point.get(k), (int, float, np.floating, np.integer)) else point.get(k))
                       for k in keep_keys if k in point}
            filled = d[d[Fcol].astype(int) == 1].copy()
            nf = len(filled)
            if nf >= 5:
                Lf = pd.to_numeric(filled[Lcol], errors="coerce").to_numpy(float)
                cf = Lf + fee_maker_ceil(Lf)
                pf = filled["hit"].to_numpy(float) - cf
                rg = boot_ratio(pf, cf, filled["gid"].astype(str).to_numpy(), B_BOOT, SEED + 13100, "gt0")
                rd = boot_ratio(pf, cf, filled["slate_date"].astype(str).to_numpy(), B_BOOT, SEED + 13101, "gt0")
                compact["fill_roi_boot_gid"] = rg.get("ci95")
                compact["fill_roi_boot_date"] = rd.get("ci95")
                compact["fill_roi_p_le0_gid"] = safe(rg.get("p_le0"))
                if arm in ("top10", "top20", "band75_92_YES", "band75_92_top10", "band35_65", "band35_65_top10"):
                    add_formal(tests, f"MAKER|MBOXPR|{arm}|{lbl}", "F3_MAKER_ROI", "shadow", "maker_fill_roi_ceil",
                               rg.get("roi"), rg.get("ci95"), rd.get("ci95"), rg.get("p_le0"), rd.get("p_le0"),
                               nf, None, {"arm": arm, "limit": lbl, "n_fill": int(nf)})
            out["arms"][arm][lbl] = compact
        if arm in ("top10", "top20", "band75_92_YES", "band75_92_top10", "band35_65", "band35_65_top10"):
            for lbl, Lcol, Fcol in [("bid", "L_bid", "fill_bid"), ("bid1c_passive", "L_1c", "fill_1c")]:
                if len(d) == 0:
                    continue
                rg = boot_as_reduction(d, sub, Fcol, "gid", B_BOOT, SEED + 13200)
                rd = boot_as_reduction(d, sub, Fcol, "slate_date", B_BOOT, SEED + 13201)
                out["adverse_selection"][f"{arm}|{lbl}"] = {"diff_abs_as_reduction_gid": rg.get("diff"),
                                                              "ci_gid": rg.get("ci95"), "p_gid": rg.get("p"),
                                                              "diff_abs_as_reduction_date": rd.get("diff"),
                                                              "ci_date": rd.get("ci95"), "p_date": rd.get("p")}
                add_formal(tests, f"ASRED|MBOXPR|{arm}|{lbl}", "F3_AS_REDUCTION", "shadow", "abs_as_reduction",
                           rg.get("diff"), rg.get("ci95"), rd.get("ci95"), rg.get("p"), rd.get("p"),
                           int(len(d)), None, {"arm": arm, "limit": lbl})
    return out


def run_frozen_eval_f3(f3, p_primary, variant="F3_MBOXPR_YES_all"):
    log("  frozen_evaluator + blind_recompute on primary F3 predictions")
    fsum = {"variant": variant, "preds_rows": 0}
    blind = None
    tmp_csv = os.path.join(WORK, "tmp_preds_F3.csv")
    outj = os.path.join(WORK, "tmp_eval_F3.json")
    cpath = os.path.join(WORK, "tmp_claimed.json")
    try:
        pdf = pd.DataFrame({
            "outcome": pd.to_numeric(f3["y"], errors="coerce").astype(int).to_numpy(),
            "p_market": pd.to_numeric(f3["ask"], errors="coerce").to_numpy(float),
            "p_model": np.clip(p_primary, 0.005, 0.995).astype(float),
            "date": f3["date"].astype(str).to_numpy(),
            "gid": f3["gid"].astype(str).to_numpy(),
            "split": "F3",
            "ticker": f3["ticker"].astype(str).to_numpy(),
            "series": f3["stat"].astype(str).to_numpy(),
        })
        fsum["preds_rows"] = int(len(pdf))
        pdf.to_csv(tmp_csv, index=False)
        cmd = ["python3", FROZEN_EVAL, "eval", "--preds", tmp_csv,
               "--study-id", "FBQ-476", "--variant-id", variant,
               "--family", "fbq476_coach_closing_lineup_stagger_microstructure", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard", "--no-log", "--out", outj]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if os.path.exists(outj):
            raw = json.load(open(outj))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keep_keys = ["n", "brier", "brier_model", "brier_market", "brier_skill_vs_market",
                         "log_loss", "ece_10bin", "roi_pre_fee", "roi_post_fee", "hit_rate",
                         "p_value_roi_post_fee_le0"]
            fsum["metrics"] = {k: safe(met.get(k), 6) for k in keep_keys if met.get(k) is not None}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
        if os.path.exists(outj):
            claimed = {k: (fsum.get("metrics", {}) or {}).get(k) for k in ["n", "brier", "log_loss", "roi_post_fee"]
                       if (fsum.get("metrics", {}) or {}).get(k) is not None}
            json.dump(claimed, open(cpath, "w"))
            bcmd = ["python3", BLIND_RECOMPUTE, "--preds", tmp_csv, "--claimed", cpath,
                    "--tol", "0.01", "--min-n", "40", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-800:], "stderr": br.stderr[-400:], "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-800:], "stderr": br.stderr[-400:], "code": br.returncode}
            if isinstance(bj, dict):
                for k in list(bj.keys()):
                    if "preds" in str(k).lower() or "claimed" in str(k).lower() or "path" in str(k).lower():
                        bj.pop(k, None)
                s = json.dumps(bj)
                if "fbq476_work" in s or "tmp_" in s:
                    bj = {"result": bj.get("result"), "n_recomputed": bj.get("n_recomputed"),
                          "tol": bj.get("tol"), "comparisons": bj.get("comparisons")}
            blind = bj
    except Exception as e:
        fsum["error"] = str(e)
    finally:
        for pth in (tmp_csv, outj, cpath):
            try:
                if os.path.exists(pth):
                    os.unlink(pth)
            except Exception:
                pass
    log("  frozen_evaluator + blind_recompute done; temp prediction files deleted")
    return fsum, blind


def run_part3(setup, models_bundle, m410, m458, tests):
    log("PART 3: F3 Dec-2026 real Kalshi asks (15+ ET dates, full coverage gate) + maker sim")
    f3, meta = build_f3_panel(setup, m410, m458)
    log(f"  F3 panel: n={len(f3):,} dates={f3['date'].nunique()} games={f3['gid'].nunique()} "
        f"coverage_gate={meta['coverage_gate']} bands={meta.get('band_counts')}")
    part3 = {"coverage": meta, "f3_models": {}, "maker": {}, "frozen_evaluator": None}
    preds = {}
    for mname in ("M37", "MBOX", "MBOX_PR", "MALL", "MPBP_PR"):
        feats_use, mods = models_bundle[mname]
        p = score_panel(f3, mods, feats_use)
        preds[mname] = p
        part3["f3_models"][mname] = eval_f3_model(f3, p, mname, tests)
        fm = part3["f3_models"][mname]["full"]
        log(f"  F3 {mname}: full taker ROI={fm.get('taker_roi_ceil')} top10={part3['f3_models'][mname]['deciles'].get('top10', {}).get('taker_roi_ceil')}"
            f" band75_92YES_all={part3['f3_models'][mname]['bands'].get('75_92_YES_all', {}).get('taker_roi_ceil')}"
            f" band35_65_all={part3['f3_models'][mname]['bands'].get('35_65_all', {}).get('taker_roi_ceil')}")
    part3["maker"] = run_maker_sim_f3(f3, preds["MBOX_PR"], tests)
    frozen, blind = run_frozen_eval_f3(f3, preds["MBOX_PR"], variant="F3_MBOXPR_YES_all")
    part3["frozen_evaluator"] = frozen
    part3["blind_recompute"] = blind
    try:
        lm = pd.read_parquet(LEGS_PATH, columns=["sport", "gid", "season"])
        hist_gids = set(lm[(lm["sport"] == "NBA") & (lm["season"].astype(str).isin(["2023-24", "2024-25", "2025-26"]))]["gid"].astype(str))
        part3["coverage"]["hist_f3_gid_overlap"] = int(len(hist_gids & set(f3["gid"].astype(str))))
        del lm
    except Exception:
        part3["coverage"]["hist_f3_gid_overlap"] = None
    return part3, preds

def _fmt(x, nd=4):
    if x is None:
        return "NA"
    if isinstance(x, (int, np.integer)):
        return f"{int(x):,}"
    try:
        v = float(x)
        if not np.isfinite(v):
            return "NA"
        return f"{v:.{nd}f}"
    except Exception:
        return str(x)


def _ci(ci, nd=4, pct=False):
    if not ci or ci[0] is None or ci[1] is None:
        return "NA"
    if pct:
        return f"[{ci[0]*100:.{nd}f}%, {ci[1]*100:.{nd}f}%]"
    return f"[{ci[0]:.{nd}f}, {ci[1]:.{nd}f}]"


def _is_sig(t, require_both_clusters=True, min_n=20):
    if t.get("est") is None or t["est"] <= 0:
        return False
    if int(t.get("n_a") or 0) < min_n:
        return False
    if (t.get("q_bh_p_gid") or 1.0) > 0.05:
        return False
    cg = t.get("ci_gid") or [None, None]
    cd = t.get("ci_date") or [None, None]
    if cg[0] is None:
        return False
    if require_both_clusters:
        if cd[0] is None:
            return False
        return cg[0] > 0 and cd[0] > 0
    return cg[0] > 0


def compute_gates(tests, part2, part3):
    all_models = ["M37", "MBOX", "MBOX_PR", "MALL", "MPBP_PR"]
    model_passes = {}
    for mname in all_models:
        mp = {"folds": {}, "F3": {}}
        for fold in ("F1", "F2"):
            if mname in ("MALL", "MPBP_PR"):
                continue
            dbr = [t for t in tests if t["fold"] == fold and t["family"] == f"{mname}_HIST_DBRIER"]
            dll = [t for t in tests if t["fold"] == fold and t["family"] == f"{mname}_HIST_DLL"]
            bu = [t for t in tests if t["fold"] == fold and t["family"] == f"{mname}_HIST_BUST_RED"]
            sig_dbr = [t for t in dbr if _is_sig(t, True, 100)]
            sig_dll = [t for t in dll if _is_sig(t, True, 100)]
            sig_bu = [t for t in bu if _is_sig(t, True, 100)]
            sig_dbr_cells = {t["id"].split("|")[-1] for t in sig_dbr}
            sig_dll_cells = {t["id"].split("|")[-1] for t in sig_dll}
            strict_cells = sorted(sig_dbr_cells & sig_dll_cells)
            mp["folds"][fold] = {
                "brier_or_ll_pass": bool(sig_dbr or sig_dll),
                "brier_and_ll_same_cell_pass": bool(strict_cells),
                "bust_pass": bool(sig_bu),
                "n_sig_dBrier": len(sig_dbr), "n_sig_dLL": len(sig_dll), "n_sig_bust": len(sig_bu),
                "strict_cells": strict_cells,
                "sig_hits": [t["id"] for t in (sig_dbr + sig_dll + sig_bu)],
            }
        f3roi = [t for t in tests if t["fold"] == "F3" and t["family"] == f"{mname}_F3_TAKER_ROI"]
        f3hm = [t for t in tests if t["fold"] == "F3" and t["family"] == f"{mname}_F3_HIT_MINUS_B1"]
        sig_roi = [t for t in f3roi if _is_sig(t, True, MIN_ROI_N)]
        sig_hm = [t for t in f3hm if _is_sig(t, True, MIN_ROI_N)]
        mp["F3"] = {"taker_roi_pass": bool(sig_roi), "taker_roi_gid_only_pass": bool(any(_is_sig(t, False, MIN_ROI_N) for t in f3roi)),
                    "n_sig_roi": len(sig_roi), "n_sig_hit_minus_b1": len(sig_hm),
                    "sig_hits": [t["id"] for t in (sig_roi + sig_hm)]}
        model_passes[mname] = mp
    maker_tests = [t for t in tests if t["family"] == "F3_MAKER_ROI"]
    as_tests = [t for t in tests if t["family"] == "F3_AS_REDUCTION"]
    shadow_dates = int(part3.get("maker", {}).get("n_dates", 0))
    maker_pass = any(_is_sig(t, True, 20) for t in maker_tests) and shadow_dates >= 15
    maker_gid_only = any(_is_sig(t, False, 20) for t in maker_tests)
    as_pass = any(_is_sig(t, True, 20) for t in as_tests)
    primary = "MBOX_PR"
    pp = model_passes[primary]
    f1 = pp["folds"]["F1"]; f2 = pp["folds"]["F2"]
    brier_ll_f1f2 = bool(f1["brier_or_ll_pass"] and f2["brier_or_ll_pass"])
    brier_ll_strict = bool(f1["brier_and_ll_same_cell_pass"] and f2["brier_and_ll_same_cell_pass"])
    bust_f1f2 = bool(f1["bust_pass"] and f2["bust_pass"])
    f3_roi_pass = bool(pp["F3"]["taker_roi_pass"] or maker_pass)
    cov_ok = bool(part3.get("coverage", {}).get("coverage_gate", False))
    nested = part2.get("nested", {})
    new_set = set(BOX_FEATS) | set(PBP_FEATS)
    selected_new = {}
    for k in ("F1", "F2", "F3_box", "F3_all"):
        fs = (nested.get(k) or {}).get("final_feats") or []
        selected_new[k] = sorted(set(fs) & new_set)
    closing_features_selected_f1f2 = bool(selected_new.get("F1") or selected_new.get("F2"))
    closing_features_selected_any = bool(any(selected_new.values()))
    EDGE_literal = bool(brier_ll_f1f2 and f3_roi_pass and cov_ok)
    DEPLOYABLE_FIX_literal = bool(brier_ll_f1f2 or bust_f1f2 or as_pass)
    # Attribution rule: verdict requires the nested-selected primary model to actually
    # use >=1 closing-lineup feature in an outer historical fold; otherwise the primary
    # model is an exact replication of the FBQ-458 M37 baseline and this study added nothing.
    EDGE = bool(EDGE_literal and closing_features_selected_f1f2)
    DEPLOYABLE_FIX = bool(DEPLOYABLE_FIX_literal and closing_features_selected_f1f2)
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    edge_hits = [t for t in tests if t["fold"] == "F3" and t["family"] in (f"{primary}_F3_TAKER_ROI", "F3_MAKER_ROI") and _is_sig(t, True, MIN_ROI_N)]
    deployable_hits = [t for t in tests if t["fold"] in ("F1", "F2") and
                       (str(t["family"]).startswith(primary + "_HIST_") or str(t["family"]).endswith("_HIST_INC_DBRIER") or str(t["family"]).endswith("_HIST_INC_DLL")) and
                       t["metric"] in ("dBrier", "dLogLoss", "tail_bust_reduction_vs_b1", "inc_dBrier", "inc_dLogLoss") and _is_sig(t, True, 100)]
    inc_tests = [t for t in tests if "_HIST_INC_" in str(t["family"])]
    inc_rows = [t for t in inc_tests if t["fold"] in ("F1", "F2") and _is_sig(t, True, 100)]
    inc_f1 = any(t["fold"] == "F1" for t in inc_rows)
    inc_f2 = any(t["fold"] == "F2" for t in inc_rows)
    return {"EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX, "verdict": verdict,
            "EDGE_literal_vs_B1_ignoring_baseline_attribution": EDGE_literal,
            "DEPLOYABLE_FIX_literal_vs_B1_ignoring_baseline_attribution": DEPLOYABLE_FIX_literal,
            "closing_features_selected_f1f2": closing_features_selected_f1f2,
            "closing_features_selected_any": closing_features_selected_any,
            "selected_closing_features": selected_new,
            "primary_model_matches_M37": bool(not closing_features_selected_any),
            "primary_model": primary, "model_passes": model_passes,
            "brier_ll_f1f2": brier_ll_f1f2, "brier_ll_strict_same_decile": brier_ll_strict,
            "bust_f1f2": bust_f1f2, "f3_taker_roi_pass": pp["F3"]["taker_roi_pass"],
            "f3_maker_pass_15d": maker_pass, "f3_maker_gid_only": maker_gid_only,
            "shadow_dates": shadow_dates, "as_reduction_pass": as_pass,
            "f3_coverage_gate": cov_ok,
            "incremental_pass_f1f2": bool(inc_f1 and inc_f2),
            "n_deployable_hits": len(deployable_hits), "n_edge_hits": len(edge_hits),
            "edge_hits": [t["id"] for t in edge_hits],
            "deployable_hits": [t["id"] for t in deployable_hits]}


def _md_table(headers, rows):
    out = ["| " + " | ".join(str(h) for h in headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join("" if v is None else str(v) for v in r) + " |")
    return "\n".join(out)


def write_report(res):
    L = []
    p1 = res["part1_feature_audit"]; p2 = res["part2_consensus"]; p3 = res["part3_f3"]; g = res["gates"]
    L.append("# FBQ-476 - Coach Closing-Lineup Offense/Defense Swaps & Q4 Stagger Microstructure")
    L.append("")
    L.append(f"Generated: {res['generated']} | Seed: {res['seed']} | B={res['bootstrap_B']} | Verdict: **{g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']})")
    L.append("")
    L.append("Research only. Read-only derived parquet/pkl/json; SQLite only via `?mode=ro` (not needed); no bets/APIs/secrets/live wiring. CoS-064 guardrails: `translated_main_fair` rows used=0; F1/F2 formal gate uses real-vig `consensus_main` only; F3 ROI uses real Kalshi asks (spread<=0.05, exact ceil taker fee, ET `slate_date`, DNP/scalar excluded); maker ROI uses `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`.")
    L.append("")
    L.append("## Part 1 - Causal PBP/Box Closing-Lineup Feature Extraction")
    L.append("")
    L.append(f"- Coordinator proxy: {p1.get('coordinator')}.")
    L.append(f"- Sources: {p1.get('pbp_sources')}.")
    L.append(f"- PBP: games={p1.get('pbp_games'):,}, team-games={p1.get('pbp_team_games'):,}, dates={p1.get('pbp_dates')} ({p1.get('pbp_date_min')}..{p1.get('pbp_date_max')}), season counts={p1.get('pbp_season_counts')}.")
    L.append(f"- PBP raw means: {json.dumps(p1.get('pbp_raw_means'))}; non-null: {json.dumps(p1.get('pbp_raw_nonnull'))}.")
    L.append(f"- Box raw: team-games={p1.get('box_team_games'):,}, close team-games={p1.get('box_close_team_games'):,}; means={json.dumps(p1.get('box_raw_means'))}.")
    L.append(f"- Box feature block ({len(BOX_FEATS)}): " + ", ".join(f"`{f}`" for f in BOX_FEATS) + ".")
    L.append(f"- PBP feature block ({len(PBP_FEATS)}): " + ", ".join(f"`{f}`" for f in PBP_FEATS) + ".")
    L.append(f"- Feature sources: {json.dumps(p1.get('feature_sources'))}.")
    L.append("")
    L.append("Guardrail note: exact PBP substitution events are available locally for 2025-26 (summary_slim) and 2026-27 (nba_v2 summary); 2023-24/2024-25 have only box-score + PBP-derived team_games aggregates. Therefore F1/F2 formal incremental tests use the BOX block (full coverage across all three historical seasons); the PBP block is included in all-season F3 models and reported as auxiliary F3 evidence.")
    L.append("")
    L.append("## Part 2 - F1/F2 Real-Vig Consensus Main Incremental Tests (vs FBQ-458 M37)")
    L.append("")
    pa = p2["panel_audit"]
    L.append(f"Panel rows={pa['n_rows']:,}, games={pa['n_games']:,}, dates={pa['n_dates']:,}, seasons={pa['seasons']}; bands={pa['band_counts']}.")
    L.append(f"Box feature finite coverage (mean)={_fmt(np.mean(list(pa['box_feature_finite'].values())),3)}; PBP feature finite coverage (mean)={_fmt(np.mean(list(pa['pbp_feature_finite'].values())),3)} (2023-24/24-25 missing, 2025-26 present).")
    L.append("")
    L.append("Nested time-series CV selection on outer training seasons only:")
    nrows = []
    for key in ("F1", "F2", "F3_box", "F3_all"):
        ns = p2["nested"].get(key, {})
        cv = ns.get("inner_cv", {})
        for cid, v in cv.items():
            nrows.append([key, cid, "YES" if cid == ns.get("selected") else "", _fmt(v.get("mean_logloss"), 6), _fmt(v.get("mean_brier"), 6), v.get("n_val")])
    L.append(_md_table(["outer", "candidate", "selected", "inner_logloss", "inner_brier", "n_inner_val"], nrows))
    L.append("")
    L.append("F1/F2 OOS model comparison vs B1 (real-vig consensus_main only; new block free-sign ridge):")
    mrows = []
    for fold in ("F1", "F2"):
        for mname in ("M37", "MBOX", "MBOX_PR"):
            ev = p2["folds"][fold]["models"][mname]
            fm = ev["full"]
            mrows.append([fold, mname, "full", fm["n"], _fmt(fm.get("dBrier"), 6), _fmt(fm.get("dLogLoss"), 6), "", ""])
            for d in DECILES:
                dm = ev["deciles"].get(f"top{d}", {})
                mrows.append([fold, mname, f"top{d}%", dm.get("n"), _fmt(dm.get("dBrier"), 6),
                              _fmt(dm.get("dLogLoss"), 6), _ci(dm.get("dBrier_ci_gid"), 6), _fmt(dm.get("hit"), 4)])
            for bn in ("35_65", "75_92"):
                dm = ev.get("bands", {}).get(bn, {})
                if dm.get("n", 0) >= MIN_ROI_N:
                    mrows.append([fold, mname, bn, dm.get("n"), _fmt(dm.get("dBrier"), 6),
                                  _fmt(dm.get("dLogLoss"), 6), _ci(dm.get("dBrier_ci_gid"), 6), _fmt(dm.get("hit"), 4)])
    L.append(_md_table(["fold", "model", "slice", "n", "dBrier", "dLogLoss", "dBrier_CI_gid", "hit"], mrows))
    L.append("")
    L.append("Incremental paired lift vs M37 (positive = closing block improves on FBQ-458 soft ridge):")
    irows = []
    for fold in ("F1", "F2"):
        for mname in ("MBOX", "MBOX_PR"):
            inc = p2["folds"][fold]["models"][mname].get("incremental_vs_M37", {})
            for k in ("dBrier", "dLogLoss"):
                v = inc.get(k, {})
                irows.append([fold, mname, k, _fmt(v.get("mean"), 6), _ci(v.get("ci_gid"), 6), _fmt(v.get("p_gid"), 4),
                              _ci(v.get("ci_date"), 6), _fmt(v.get("p_date"), 4)])
    L.append(_md_table(["fold", "model", "metric", "mean", "CI_gid", "p_gid", "CI_date", "p_date"], irows))
    L.append("")
    L.append("## Part 3 - F3 Dec-2026 Real Kalshi Asks (full 15+ ET slate_date coverage)")
    L.append("")
    cv = p3["coverage"]
    L.append(f"F3 legs={cv.get('legs'):,}, ET dates={cv.get('dates')} ({cv.get('date_min')}..{cv.get('date_max')}), games={cv.get('games')}, global results binary tickers={cv.get('global_binary_tickers'):,}, global ET dates={cv.get('global_et_dates')}, coverage gate={cv.get('coverage_gate')}, hist-F3 gid overlap={cv.get('hist_f3_gid_overlap')}, DNP dropped={cv.get('n_dnp_dropped')}, band_counts={cv.get('band_counts')}.")
    frows = []
    for mname in ("M37", "MBOX", "MBOX_PR", "MALL", "MPBP_PR"):
        fm = p3["f3_models"][mname]
        full = fm["full"]
        frows.append([mname, "full", full.get("n"), _fmt(full.get("hit"), 4), _fmt(full.get("mean_ask"), 4),
                      _fmt(full.get("taker_roi_ceil"), 4), _ci(full.get("roi_ci_gid"), 2, pct=True), _ci(full.get("roi_ci_date"), 2, pct=True)])
        for cell, v in fm["deciles"].items():
            frows.append([mname, cell, v.get("n"), _fmt(v.get("hit"), 4), _fmt(v.get("mean_ask"), 4),
                          _fmt(v.get("taker_roi_ceil"), 4), _ci(v.get("roi_ci_gid"), 2, pct=True), _ci(v.get("roi_ci_date"), 2, pct=True)])
        for cell in ("75_92_YES_all", "75_92_YES_top10", "35_65_all", "35_65_top10"):
            v = fm["bands"].get(cell, {})
            if v.get("n"):
                frows.append([mname, cell, v.get("n"), _fmt(v.get("hit"), 4), _fmt(v.get("mean_ask"), 4),
                              _fmt(v.get("taker_roi_ceil"), 4), _ci(v.get("roi_ci_gid"), 2, pct=True), _ci(v.get("roi_ci_date"), 2, pct=True)])
    L.append(_md_table(["model", "cell", "n", "hit", "mean_ask", "taker_ROI_ceil", "ROI_CI_gid", "ROI_CI_date"], frows))
    L.append("")
    mk = p3.get("maker", {})
    L.append(f"Maker fill-conditional sim (`maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`): matched NBA rows={mk.get('n_shadow_nba_matched')}, tickers={mk.get('n_tickers')}, games={mk.get('n_games')}, dates={mk.get('n_dates')} (too_short_15d={mk.get('too_short_15d')}).")
    for arm, av in (mk.get("arms", {}) or {}).items():
        for lbl in ("bid", "bid1c_passive"):
            v = av.get(lbl, {})
            if v:
                L.append(f"- maker {arm}|{lbl}: n={v.get('n')}, n_fill={v.get('n_fill')}, fill_rate={_fmt(v.get('fill_rate'),3)}, y_all={_fmt(v.get('y_all'),3)}, y_fill={_fmt(v.get('y_fill'),3)}, AS={_fmt(v.get('adverse_vs_all'),4)}, ROI_fill_ceil={_fmt(v.get('roi_fill_ceil'),4)} CI_gid={_ci(v.get('fill_roi_boot_gid'),2,pct=True)}.")
    arows = []
    for k, v in (mk.get("adverse_selection", {}) or {}).items():
        arows.append([k, _fmt(v.get("diff_abs_as_reduction_gid"), 4), _ci(v.get("ci_gid"), 4), _fmt(v.get("p_gid"), 4), _ci(v.get("ci_date"), 4)])
    if arows:
        L.append("Adverse-selection reduction (positive = |E[y|fill]-E[y|all]| smaller than all matched rows):")
        L.append(_md_table(["arm|limit", "diff_abs_AS_reduction", "CI_gid", "p_gid", "CI_date"], arows))
    L.append("")
    fe = p3.get("frozen_evaluator") or {}
    L.append(f"Frozen evaluator variant: {fe.get('variant')}; rows={fe.get('preds_rows')}; metrics={json.dumps(fe.get('metrics'))}")
    L.append(f"blind_recompute={json.dumps(p3.get('blind_recompute'))[:600]}")
    L.append("")
    L.append("## Multiplicity, Gate, Verdict & Limitations")
    L.append("")
    fs = res["formal_summary"]
    L.append(f"Formal tests={fs['n_tests']}; BH q(gid)<=0.05={fs['n_q_bh_gid_le05']}; BH q(date)<=0.05={fs['n_q_bh_date_le05']}; Holm p(gid)<=0.05={fs['n_holm_gid_le05']}; families={fs['families']}.")
    L.append(f"Gate: primary={g['primary_model']}; closing-lineup features selected in F1/F2={g['closing_features_selected_f1f2']}, in any fold={g['closing_features_selected_any']} (selected={json.dumps(g['selected_closing_features'])}); primary==FBQ-458 M37 baseline={g['primary_model_matches_M37']}.")
    L.append(f"Raw vs-B1 conditions: F1/F2 Brier-or-LL both-fold pass={g['brier_ll_f1f2']} (strict same-cell dBrier+dLL={g['brier_ll_strict_same_decile']}); incremental vs M37 both folds={g['incremental_pass_f1f2']}; F1/F2 tail-bust-reduction-vs-B1 both-fold pass={g['bust_f1f2']}; F3 taker ROI pass={g['f3_taker_roi_pass']}; maker pass(15d)={g['f3_maker_pass_15d']} (shadow_dates={g['shadow_dates']}); |Delta_AS| reduction pass={g['as_reduction_pass']}; F3 coverage gate={g['f3_coverage_gate']}.")
    L.append(f"Literal gate flags before baseline-attribution rule: EDGE_literal={g['EDGE_literal_vs_B1_ignoring_baseline_attribution']}, DEPLOYABLE_FIX_literal={g['DEPLOYABLE_FIX_literal_vs_B1_ignoring_baseline_attribution']}. Because nested selection retained only S37 in every fold, MBOX_PR is numerically identical to the FBQ-458 M37 baseline; the reported verdict applies the attribution rule that this study's closing-lineup block must be selected in at least one outer historical fold to count as a new fix/edge.")
    L.append(f"Per-model passes: {json.dumps(g['model_passes'])[:1800]}")
    L.append(f"**Verdict: {g['verdict']}** (`EDGE={g['EDGE']}`, `DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}`).")
    L.append("")
    L.append("### Interpretation & limitations")
    for t in res.get("limitations", []):
        L.append("- " + t)
    L.append("")
    L.append("## Artifacts")
    L.append(f"- Script: `{OUT_STEM}.py`; JSON: `{OUT_STEM}.json`; Report: `{OUT_STEM}.md`; 5-line summary appended to `MASTER_FINDINGS.md`; temp prediction files and `fbq476_work/` removed.")
    with open(MD_PATH, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    log(f"wrote {MD_PATH}")


def append_master(res):
    g = res["gates"]; p1 = res["part1_feature_audit"]; p2 = res["part2_consensus"]; p3 = res["part3_f3"]; fs = res["formal_summary"]
    f1p = p2["folds"]["F1"]["models"]["MBOX_PR"]["deciles"].get("top10", {})
    f2p = p2["folds"]["F2"]["models"]["MBOX_PR"]["deciles"].get("top10", {})
    f3p = p3["f3_models"]["MBOX_PR"]["deciles"].get("top10", {})
    f3b = p3["f3_models"]["MBOX_PR"]["bands"].get("75_92_YES_all", {})
    f3l = p3["f3_models"]["MBOX_PR"]["bands"].get("35_65_all", {})
    mk = p3.get("maker", {}); cov = p3.get("coverage", {})
    lines = [
        f"1. **FBQ-476 Coach Closing-Lineup Offense/Defense Swaps & Q4 Stagger Microstructure: verdict={g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; literal-vs-B1 EDGE/DEPLOYABLE={g['EDGE_literal_vs_B1_ignoring_baseline_attribution']}/{g['DEPLOYABLE_FIX_literal_vs_B1_ignoring_baseline_attribution']} but nested selection kept only S37 in every fold -> primary MBOX_PR==FBQ-458 M37 baseline, zero closing-lineup features selected; F3 coverage gate={cov.get('coverage_gate')}; tests={fs['n_tests']}, BH<=0.05={fs['n_q_bh_gid_le05']}, Holm<=0.05={fs['n_holm_gid_le05']}; B=2000 gid/ET-date clustered bootstrap).",
        f"2. **Feature extraction (coach proxy=franchise team; no coach-id locally):** PBP substitutions parsed games={p1.get('pbp_games'):,} team-games={p1.get('pbp_team_games'):,} dates={p1.get('pbp_dates')} ({p1.get('pbp_season_counts')}); box close team-games={p1.get('box_close_team_games'):,}; {len(BOX_FEATS)} box + {len(PBP_FEATS)} PBP closing-lineup features (retention, off-def swaps, non-shooter benchings, star Q4 rest windows); strict prior-date rolling, zero translated_main_fair rows.",
        f"3. **F1/F2 real-vig consensus_main OOS vs B1/M37:** primary MBOX_PR top10 F1 dBrier={_fmt(f1p.get('dBrier'),6)} dLL={_fmt(f1p.get('dLogLoss'),6)}; F2 dBrier={_fmt(f2p.get('dBrier'),6)} dLL={_fmt(f2p.get('dLogLoss'),6)}; nested selected F1={p2['folds']['F1'].get('nested_selected')} F2={p2['folds']['F2'].get('nested_selected')} F3_box={p2['models_all_seasons'].get('nested_selected_box')} F3_all={p2['models_all_seasons'].get('nested_selected_all')}; incremental vs M37 both folds={g['incremental_pass_f1f2']}.",
        f"4. **F3 real Kalshi asks ({cov.get('dates')} ET dates, {cov.get('legs'):,} legs; global binary tickers={cov.get('global_binary_tickers'):,}, global ET dates={cov.get('global_et_dates')}):** MBOX_PR top10 taker ROI={_fmt(f3p.get('taker_roi_ceil'),4)} CI_gid={_ci(f3p.get('roi_ci_gid'),2,pct=True)}; band75_92YES n={f3b.get('n')} ROI={_fmt(f3b.get('taker_roi_ceil'),4)}; band35_65 n={f3l.get('n')} ROI={_fmt(f3l.get('taker_roi_ceil'),4)}; maker sim via maker_fill_simulator on fbq404_work/shadow_sim.parquet matched={mk.get('n_shadow_nba_matched')} rows/dates={mk.get('n_dates')} (too_short_15d={mk.get('too_short_15d')}); maker 15d pass={g['f3_maker_pass_15d']}; |Delta_AS| reduction pass={g['as_reduction_pass']}.",
        f"5. **Artifacts/guardrails:** script `{OUT_STEM}.py`, JSON `{OUT_STEM}.json`, MD `{OUT_STEM}.md`; frozen_evaluator+blind_recompute run on primary F3 predictions then temp files and `fbq476_work/` deleted; ET slate_date joins + full 15+ date/23k+ leg coverage; real-vig/real-ask only for ROI; read-only inputs, no SQLite writes/live/API/secrets/bets/git push.",
    ]
    vtxt = ""
    try:
        rv = subprocess.run(["python3", VERIFY, JSON_PATH], capture_output=True, text=True)
        vtxt = (rv.stdout or "")[-800:]
        log(f"verify_study_evidence rc={rv.returncode}: {vtxt.strip().splitlines()[-1] if vtxt.strip() else ''}")
        if rv.returncode == 0:
            with open(MASTER_PATH, "a", encoding="utf-8") as fh:
                fh.write("\n" + "\n".join(lines) + "\n")
            log("appended 5-line summary to MASTER_FINDINGS.md")
        else:
            log(f"verify failed; not appending MASTER_FINDINGS: {vtxt}")
    except Exception as e:
        log(f"verify/append warning: {e}")
    return vtxt


def main():
    log("FBQ-476 start")
    m410 = load_mod("fbq410", FBQ410_PATH)
    m458 = load_mod("fbq458", FBQ458_SCRIPT)
    setup = run_part1(m410)
    tests = []
    part2, setup, models_bundle, tests = run_part2(m410, m458, setup, tests)
    part3, preds = run_part3(setup, models_bundle, m410, m458, tests)
    apply_multiplicity(tests)
    gates = compute_gates(tests, part2, part3)
    limitations = [
        "Nested time-series CV rejected every closing-lineup candidate (S37 selected alone) in F1, F2, F3_box, and F3_all; therefore the primary nested model MBOX_PR is numerically identical to the FBQ-458 M37 baseline and the study finds zero incremental lift from closing-lineup features. Any literal-vs-B1 baseline pass (e.g. M37 tail hit vs B1) is NOT attributed to this study's closing-lineup block; the attribution rule requires >=1 closing-lineup feature selected in F1/F2 for a DEPLOYABLE_FIX/EDGE verdict.",
        "Historical tail-bust metric is defined as mean(y - B1) on model-selected deciles/bands (positive = actual hit exceeds B1 implied probability, i.e. actual bust rate below B1-implied bust); it is compared with two-cluster bootstrap CIs and BH q<=0.05, not against the overall sample mean.",
        "No coach-id field exists in any local NBA table; franchise team is the coach proxy (documented, consistent with FBQ-363/436).",
        "Exact substitution-level PBP is local only for 2025-26 (summary_slim) and 2026-27 (nba_v2 summary); 2023-24/2024-25 have box-score + PBP-derived team_games aggregates, so F1/F2 formal incremental tests use the BOX block (full coverage) while the PBP block enters all-season F3 models as auxiliary evidence.",
        "Historical real-vig consensus_main is main-line only: 75-92c YES floors have n=3 rows (near-empty); F1/F2 formal power sits on the full panel and 35-65c band, while 75-92c YES floors are tested on F3 real Kalshi asks.",
        "New closing-lineup block uses free-sign L2 ridge while the FBQ-458 37-feature block stays non-negative monotone; this is a strict incremental test over the soft-monotone baseline.",
        "Maker cache (shadow_sim.parquet) covers only 9 ET dates for NBA (<15 required), so maker arms are auxiliary and cannot satisfy the 15-date maker gate; taker F3 uses all 16 ET dates.",
        "15+ ET-date F3 coverage gate and 23k+ legs are enforced; Nov 28-29 excluded; DNP/scalar excluded; translated_main_fair usage=0 throughout.",
    ]
    res = {
        "study": "FBQ-476 Coach Closing-Lineup Offense/Defense Swaps & Q4 Stagger Microstructure",
        "generated": datetime.now().astimezone().isoformat(), "seed": SEED, "bootstrap_B": B_BOOT,
        "guardrails": {
            "synthetic_ask_roi_banned": True, "translated_main_fair_rows_used": 0,
            "f1f2_price_source": "real-vig consensus_main only",
            "f3_real_kalshi": "quote_time_log real asks, spread<=0.05, exact ceil taker fee, ET slate_date, DNP/scalar excluded",
            "maker_sim": "maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (strict min ask<=L at bid and bid+1c)",
        },
        "part1_feature_audit": setup["audit"],
        "part2_consensus": part2,
        "part3_f3": part3,
        "formal_tests": tests,
        "formal_summary": {
            "n_tests": len(tests),
            "n_q_bh_gid_le05": int(sum(1 for t in tests if (t.get("q_bh_p_gid") or 1) <= 0.05)),
            "n_q_bh_date_le05": int(sum(1 for t in tests if (t.get("q_bh_p_date") or 1) <= 0.05)),
            "n_holm_gid_le05": int(sum(1 for t in tests if (t.get("p_holm_p_gid") or 1) <= 0.05)),
            "families": {f: int(sum(1 for t in tests if t["family"] == f)) for f in sorted(set(t["family"] for t in tests))},
        },
        "gates": gates, "limitations": limitations,
    }
    res = _json_clean(res)
    with open(JSON_PATH, "w") as fh:
        json.dump(res, fh, indent=1, allow_nan=False)
    log(f"Wrote {JSON_PATH} ({os.path.getsize(JSON_PATH)/1024:.0f} KB)")
    write_report(res)
    append_master(res)
    try:
        shutil.rmtree(WORK, ignore_errors=True)
    except Exception as e:
        log(f"cleanup warning: {e}")
    log(f"DONE verdict={gates['verdict']} EDGE={gates['EDGE']} DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} "
        f"formal={len(tests)} sigBH={res['formal_summary']['n_q_bh_gid_le05']}")
    print(json.dumps({"verdict": gates["verdict"], "EDGE": gates["EDGE"], "DEPLOYABLE_FIX": gates["DEPLOYABLE_FIX"],
                      "f3_coverage_gate": gates["f3_coverage_gate"], "formal": len(tests),
                      "sig_bh": res["formal_summary"]["n_q_bh_gid_le05"]}, indent=1))


if __name__ == "__main__":
    main()
