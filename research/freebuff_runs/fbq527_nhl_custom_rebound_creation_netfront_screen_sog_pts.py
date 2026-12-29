#!/usr/bin/env python3
"""FBQ-527: NHL Custom Stat: High-Danger Rebound-Creation, Net-Front Screen &
PP1 Shot-Assist Index -> SOG & Points YES Hidden Locks (35-65c).

Research only. Zero live wiring, zero bets/API calls, no credential reads.
All new files stay under research/freebuff_runs/; intermediate prediction dumps
are deleted after frozen_evaluator + blind_recompute.

CoS-064 guardrails enforced:
  1. NO synthetic-ask ROI: translated_main_fair (fair == ask) rows are BANNED.
     F1/F2 use real-vig multi-book sportsbook consensus (fs_nhl_contracts_features:
     over/under decimal odds include vig; market_p is proportional de-vig fair).
     data/odds_hist.db is opened strictly read-only (?mode=ro) for a coverage
     audit only. F3 uses real Kalshi KXNHLPTS asks from quote_time_log +
     results.jsonl (spread <= 0.05, exact ceil taker fee, DNP/unmatched excluded).
  2. ET slate_date joins everywhere (UTC timestamps converted to
     America/New_York); Nov 28-29 excluded; full multi-date Dec-2026 F3
     coverage audited from quote_time_log + results.jsonl. KXNHLSOG has NO
     series/quote/results in the Dec-2026 F3 store (audited and disclosed);
     F3 is therefore KXNHLPTS-only.
  3. ANY maker ROI/EDGE claim uses FBQ-400 maker_fill_simulator.py against
     fbq404_work/shadow_sim.parquet (strict min ask <= L at bid and bid+1c;
     fill-conditional E[y | ask_crosses_bid_pretip], B=2000 gid/date clustered).

Data note: fs_nhl_base.parquet does not exist in this workspace and raw
data/raw/nhl_pbp is archived/offloaded. The canonical NHL player-game panel is
fs_nhl_dataset.parquet (derived PBP per-player Corsi/Fenwick/on-ice Corsi and
PP/TOI usage) plus fs_nhl_contracts_features.parquet and data/raw/nhl_box/*.json.
Rebound/high-danger/net-front/PP1 indices are built causally from those derived
PBP/box fields (disclosed limitations in the report).

Compute: local Python + NumPy + pandas + DuckDB only; compact JSON/MD output.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import re
import resource
import sqlite3
import subprocess
import time
import unicodedata
import warnings
from datetime import datetime
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

T0 = time.time()


def log(msg):
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    print(f"[{time.time() - T0:7.1f}s | RSS {rss:.0f}MB] {msg}", flush=True)


ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research", "freebuff_runs")
STEM = "fbq527_nhl_custom_rebound_creation_netfront_screen_sog_pts"
JSON_PATH = os.path.join(HERE, STEM + ".json")
MD_PATH = os.path.join(HERE, STEM + ".md")
MASTER_PATH = os.path.join(HERE, "MASTER_FINDINGS.md")
DATASET_PATH = os.path.join(HERE, "fs_nhl_dataset.parquet")
CONTRACTS_PATH = os.path.join(HERE, "fs_nhl_contracts_features.parquet")
TEAM_GAMES_PATH = os.path.join(ROOT, "data", "projection_cache", "nhl_situ", "team_games.pkl")
BOX_GLOB = os.path.join(ROOT, "data", "raw", "nhl_box", "*.json")
SNAP_GLOB = os.path.join(ROOT, "research", "model_continuous", "quote_time_log", "log", "*.parquet")
RESULTS_PATH = os.path.join(ROOT, "research", "forward_tracker", "results.jsonl")
SHADOW_SIM = os.path.join(HERE, "fbq404_work", "shadow_sim.parquet")
SIM_PATH = os.path.join(HERE, "maker_fill_simulator.py")
FROZEN_EVAL = os.path.join(HERE, "frozen_evaluator.py")
BLIND_RECOMPUTE = os.path.join(HERE, "blind_recompute.py")
TMP_PREDS = os.path.join(HERE, "_fbq527_tmp_preds.csv")
TMP_EVAL = os.path.join(HERE, "_fbq527_tmp_eval.json")
TMP_CLAIM = os.path.join(HERE, "_fbq527_tmp_claim.json")

STUDY = "FBQ-527"
SEED = 5272026
B_BOOT = 2000
ET = ZoneInfo("America/New_York")
BAD_MMDD = {"11-28", "11-29"}
SPREAD_MAX = 0.05
FEE_TAKER = 0.07
FEE_MAKER = 0.0175
MIN_FORMAL_N = 20
SH_K = 15.0
TEAM_W = 5.0
SV_SHOTS = 100.0
ROLL_N = 10

FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
ALL_HIST_SEASONS = ["2023-24", "2024-25", "2025-26"]
BANDS = [("35_65", 0.35, 0.65)]
STATS = ["ALL", "points", "sog"]
ARMS = ["M_CORE", "M_REB", "M_HD", "M_PP1", "M_OPP", "M_FULL", "M_CREATIVE", "M_ALL"]
F3_ARMS = ["ALL_YES", "POS_EDGE", "TOP_EDGE_20", "TOP_EDGE_10",
           "RULE_REB_PP1", "RULE_HD_SCREEN", "RULE_WEAK_OPP"]

TEAM_ALIAS = {"WIN": "WPG", "WAS": "WSH", "TB": "TBL", "LA": "LAK",
              "SJ": "SJS", "NJ": "NJD", "ARI": "UTA", "TAM": "TBL"}


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------
def safe(x, nd=6):
    try:
        v = float(x)
        if not math.isfinite(v):
            return None
        return round(v, nd)
    except Exception:
        return None


def to_jsonable(o):
    if isinstance(o, dict):
        return {str(k): to_jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [to_jsonable(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return safe(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, float):
        return safe(o)
    if isinstance(o, (pd.Timestamp, datetime)):
        return str(o)
    return o


def fee_taker_ceil(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(FEE_TAKER * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def fee_maker_ceil(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(FEE_MAKER * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def sigmoid(z):
    z = np.clip(np.asarray(z, float), -35.0, 35.0)
    return 1.0 / (1.0 + np.exp(-z))


def logit(p):
    p = np.clip(np.asarray(p, float), 0.005, 0.995)
    return np.log(p / (1.0 - p))


def norm_team(s):
    if s is None or (isinstance(s, float) and not math.isfinite(s)):
        return ""
    s = str(s).strip().upper()
    return TEAM_ALIAS.get(s, s)


def norm_name(s):
    if s is None or (isinstance(s, float) and not math.isfinite(s)):
        return ""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    s = s.lower().strip().replace("'", "").replace(".", " ").replace("-", " ")
    s = re.sub(r"\b(jr|sr|ii|iii|iv)\b", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def name_key(s):
    parts = norm_name(s).split()
    if not parts:
        return ("", "")
    return (parts[-1], parts[0][0] if len(parts) > 1 else "")


def to_et_date(ts_series):
    t = pd.to_datetime(ts_series, utc=True, errors="coerce")
    return t.dt.tz_convert(ET).dt.strftime("%Y-%m-%d")


def _cluster_codes(cl):
    cl = pd.Series(cl).astype(str).to_numpy()
    codes, uniq = pd.factorize(cl, sort=False)
    return codes.astype(int), len(uniq)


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
    draws = s[idx].sum(1) / np.maximum(c[idx].sum(1), 1.0)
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


def boot_two_group(vals_a, cl_a, vals_b, cl_b, B=B_BOOT, seed=SEED, direction="gt0"):
    va = np.asarray(vals_a, dtype=float)
    vb = np.asarray(vals_b, dtype=float)
    ca = np.asarray(cl_a, dtype=object)
    cb = np.asarray(cl_b, dtype=object)
    oka = np.isfinite(va)
    okb = np.isfinite(vb)
    va, ca = va[oka], ca[oka]
    vb, cb = vb[okb], cb[okb]
    if len(va) == 0 or len(vb) == 0:
        return {"n_a": len(va), "n_b": len(vb), "diff": None, "ci95": [None, None], "p": None}
    all_c = np.concatenate([ca, cb]).astype(str)
    _, inv_all = np.unique(all_c, return_inverse=True)
    C = int(inv_all.max()) + 1
    inv_a = inv_all[:len(ca)]
    inv_b = inv_all[len(ca):]
    sa = np.bincount(inv_a, weights=va, minlength=C)
    na = np.bincount(inv_a, minlength=C).astype(float)
    sb = np.bincount(inv_b, weights=vb, minlength=C)
    nb = np.bincount(inv_b, minlength=C).astype(float)
    est = float(va.mean() - vb.mean())
    if C < 2:
        return {"n_a": len(va), "n_b": len(vb), "diff": est, "ci95": [None, None], "p": None}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    da = na[idx].sum(1)
    db = nb[idx].sum(1)
    ma = np.where(da > 0, sa[idx].sum(1) / da, np.nan)
    mb = np.where(db > 0, sb[idx].sum(1) / db, np.nan)
    draws = ma - mb
    draws = draws[np.isfinite(draws)]
    if len(draws) < 2:
        return {"n_a": len(va), "n_b": len(vb), "diff": est, "ci95": [None, None], "p": None}
    lo, hi = np.quantile(draws, [0.025, 0.975])
    if direction == "gt0":
        p = float((np.sum(draws <= 0.0) + 1) / (len(draws) + 1))
    elif direction == "lt0":
        p = float((np.sum(draws >= 0.0) + 1) / (len(draws) + 1))
    else:
        p0 = float((np.sum(draws <= 0.0) + 1) / (len(draws) + 1))
        p = float(min(1.0, 2.0 * min(p0, 1.0 - p0 + 1.0 / (len(draws) + 1))))
    return {"n_a": len(va), "n_b": len(vb), "diff": est, "ci95": [float(lo), float(hi)], "p": p}


def boot_as_reduction(df, arm_mask, fill_col, cluster_col, B=B_BOOT, seed=SEED):
    """Paired cluster bootstrap for adverse-selection reduction vs band baseline."""
    if df is None or len(df) == 0:
        return {"est": None, "ci95": [None, None], "p": None, "n_clusters": 0}
    y = pd.to_numeric(df["hit"], errors="coerce").to_numpy(float)
    f = df[fill_col].to_numpy(bool).astype(float)
    arm = np.asarray(arm_mask, bool).astype(float)
    ok = np.isfinite(y)
    y, f, arm = y[ok], f[ok], arm[ok]
    cl = df[cluster_col].astype(str).to_numpy()[ok]
    codes, C = _cluster_codes(cl)
    if C < 2:
        return {"est": None, "ci95": [None, None], "p": None, "n_clusters": C}

    def gaps(yv, fv, av):
        nb = len(yv)
        nbf = fv.sum()
        naf = (av * fv).sum()
        na = av.sum()
        gb = (np.dot(yv, fv) / nbf - yv.mean()) if nbf > 0 and nb > 0 else np.nan
        ga = (np.dot(yv, av * fv) / naf - (np.dot(yv, av) / na)) if naf > 0 and na > 0 else np.nan
        return gb, ga

    gb0, ga0 = gaps(y, f, arm)
    est = float(gb0 - ga0) if np.isfinite(gb0) and np.isfinite(ga0) else None
    if est is None:
        return {"est": None, "ci95": [None, None], "p": None, "n_clusters": C}
    agg = {
        "n": np.bincount(codes, minlength=C).astype(float),
        "f": np.bincount(codes, weights=f, minlength=C),
        "af": np.bincount(codes, weights=arm * f, minlength=C),
        "a": np.bincount(codes, weights=arm, minlength=C),
        "y": np.bincount(codes, weights=y, minlength=C),
        "yf": np.bincount(codes, weights=y * f, minlength=C),
        "yaf": np.bincount(codes, weights=y * arm * f, minlength=C),
        "ya": np.bincount(codes, weights=y * arm, minlength=C),
    }
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    n = agg["n"][idx].sum(1)
    fsum = agg["f"][idx].sum(1)
    afsum = agg["af"][idx].sum(1)
    asum = agg["a"][idx].sum(1)
    ysum = agg["y"][idx].sum(1)
    yfsum = agg["yf"][idx].sum(1)
    yafsum = agg["yaf"][idx].sum(1)
    yasum = agg["ya"][idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        gb = np.where(fsum > 0, yfsum / fsum, np.nan) - np.where(n > 0, ysum / n, np.nan)
        ga = np.where(afsum > 0, yafsum / afsum, np.nan) - np.where(asum > 0, yasum / asum, np.nan)
    draws = gb - ga
    draws = draws[np.isfinite(draws)]
    if len(draws) < 2:
        return {"est": est, "ci95": [None, None], "p": None, "n_clusters": C}
    lo, hi = np.quantile(draws, [0.025, 0.975])
    p = float((np.sum(draws <= 0.0) + 1) / (len(draws) + 1))
    return {"est": est, "ci95": [float(lo), float(hi)], "p": p, "n_clusters": C}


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


def add_formal(tests, cid, family, fold, metric, est, ci_gid, ci_date, p_gid, p_date,
               n_a, n_b=None, extra=None):
    tests.append({
        "id": cid, "family": family, "fold": fold, "metric": metric,
        "est": safe(est, 8), "ci_gid": ci_gid, "ci_date": ci_date,
        "p_gid": p_gid, "p_date": p_date, "n_a": int(n_a),
        "n_b": int(n_b) if n_b is not None else None, "extra": extra or {},
    })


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
    for fam in sorted(set(t["family"] for t in tests)):
        idx = [i for i, t in enumerate(tests) if t["family"] == fam]
        for key in ("p_gid", "p_date"):
            ps = np.array([tests[i].get(key) if tests[i].get(key) is not None else np.nan
                           for i in idx], dtype=float)
            bh = bh_adjust(ps)
            hm = holm_adjust(ps)
            for j, i in enumerate(idx):
                tests[i]["q_fam_" + key] = safe(bh[j], 6)
                tests[i]["p_fam_holm_" + key] = safe(hm[j], 6)


# ---------------------------------------------------------------------------
# Box parsing (2026-27 season) + team/player causal panels
# ---------------------------------------------------------------------------
def parse_box_data():
    files = sorted(glob.glob(BOX_GLOB))
    team_rows, player_rows = [], []
    for path in files:
        try:
            d = json.load(open(path))
        except Exception:
            continue
        if d.get("gameState") not in ("OFF", "FINAL"):
            continue
        if not d.get("awayTeam") or not d.get("homeTeam"):
            continue
        gid = str(d.get("id"))
        st = pd.to_datetime(d.get("startTimeUTC"), utc=True, errors="coerce")
        if pd.isna(st):
            continue
        slate = st.tz_convert(ET).strftime("%Y-%m-%d")
        away = norm_team(d["awayTeam"].get("abbrev"))
        home = norm_team(d["homeTeam"].get("abbrev"))
        pbg = d.get("playerByGameStats") or {}
        team_pim, team_saves, team_shots = {}, {}, {}
        for side, team, opp in [("awayTeam", away, home), ("homeTeam", home, away)]:
            sd = pbg.get(side) or {}
            pim_sum, n_sk = 0.0, 0
            for grp in ("forwards", "defense"):
                for p in sd.get(grp, []):
                    try:
                        toi = (float(str(p.get("toi", "0:00")).split(":")[0]) +
                               float(str(p.get("toi", "0:00")).split(":")[1]) / 60.0)
                    except Exception:
                        toi = 0.0
                    if toi <= 0:
                        continue
                    n_sk += 1
                    pim_sum += float(p.get("pim", 0) or 0)
                    player_rows.append({
                        "gid": gid, "pid": str(p.get("playerId")),
                        "name": (p.get("name") or {}).get("default", ""),
                        "team": team, "opp": opp, "home": int(team == home),
                        "pos_D": 1 if grp == "defense" else 0,
                        "start_dt": st, "slate_date": slate, "season": "2026-27",
                        "cur_toi": toi, "cur_pp_toi": np.nan,
                        "y_goals": float(p.get("goals", 0) or 0),
                        "y_assists": float(p.get("assists", 0) or 0),
                        "y_points": float(p.get("points", 0) or 0),
                        "y_sog": float(p.get("sog", 0) or 0),
                        "icf": np.nan, "iff": np.nan, "on_cf": np.nan, "on_ca": np.nan,
                    })
            save_sum, shot_sum = 0.0, 0.0
            for g in sd.get("goalies", []):
                try:
                    t = (float(str(g.get("toi", "0:00")).split(":")[0]) +
                         float(str(g.get("toi", "0:00")).split(":")[1]) / 60.0)
                except Exception:
                    t = 0.0
                if t <= 0:
                    continue
                sh = g.get("shotsAgainst")
                sv = g.get("saves")
                if sh is None or sv is None:
                    ss = str(g.get("saveShotsAgainst", "0/0")).split("/")
                    try:
                        sv, sh = float(ss[0]), float(ss[1])
                    except Exception:
                        sv, sh = 0.0, 0.0
                save_sum += float(sv or 0)
                shot_sum += float(sh or 0)
            team_pim[team] = pim_sum / 2.0 if n_sk > 0 else np.nan
            team_saves[team] = save_sum if shot_sum > 0 else np.nan
            team_shots[team] = shot_sum if shot_sum > 0 else np.nan
        for side, team, opp in [("awayTeam", away, home), ("homeTeam", home, away)]:
            team_rows.append({
                "gid": gid, "season": "2026-27", "slate_date": slate, "start_dt": st,
                "team": team, "opp": opp, "home": int(team == home),
                "gf": float(d[side].get("score", 0) or 0),
                "ga": float(d["homeTeam" if side == "awayTeam" else "awayTeam"].get("score", 0) or 0),
                "sog_f": float(d[side].get("sog", 0) or 0),
                "sog_a": float(d["homeTeam" if side == "awayTeam" else "awayTeam"].get("sog", 0) or 0),
                "pens": team_pim.get(team, np.nan),
                "saves": team_saves.get(team, np.nan),
                "shots": team_shots.get(team, np.nan),
                "ca": np.nan,
            })
    tr = pd.DataFrame(team_rows).drop_duplicates(["gid", "team"], keep="first")
    pr = pd.DataFrame(player_rows).drop_duplicates(["gid", "pid"], keep="first")
    return tr, pr, len(files)


def build_team_panel(box_team):
    tg = pd.read_pickle(TEAM_GAMES_PATH)
    tg["gid"] = tg["gid"].astype(str)
    tg["team"] = tg["team"].map(norm_team)
    tg["opp"] = tg["opp"].map(norm_team)
    tg["start_dt"] = pd.to_datetime(tg["start"], utc=True, errors="coerce")
    tg["slate_date"] = to_et_date(tg["start"])
    tg["season"] = tg["season"].astype(int).map(
        {2023: "2023-24", 2024: "2024-25", 2025: "2025-26", 2026: "2026-27"})
    tg["en_ga"] = pd.to_numeric(tg.get("en_ga"), errors="coerce").fillna(0.0)
    tg["pens"] = pd.to_numeric(tg.get("pens"), errors="coerce")
    tg["saves"] = (tg["sog_a"] - (tg["ga"] - tg["en_ga"])).clip(lower=0, upper=tg["sog_a"])
    tg["shots"] = tg["sog_a"]
    keep = ["gid", "season", "slate_date", "start_dt", "team", "opp", "home", "gf", "ga",
            "sog_f", "sog_a", "pens", "saves", "shots", "ca"]
    tg = tg[keep].copy()
    bt = box_team.copy()
    bt["en_ga"] = 0.0
    bt["saves"] = pd.to_numeric(bt["saves"], errors="coerce")
    bt["shots"] = pd.to_numeric(bt["shots"], errors="coerce")
    bt.loc[~bt["shots"].gt(0), "shots"] = bt.loc[~bt["shots"].gt(0), "sog_a"]
    bt["saves"] = bt["saves"].fillna(
        (bt["sog_a"] - (bt["ga"] - bt["en_ga"])).clip(lower=0, upper=bt["sog_a"]))
    bt = bt[keep]
    have = set(zip(tg["gid"], tg["team"]))
    add = bt[[(g, t) not in have for g, t in zip(bt["gid"], bt["team"])]].copy()
    team_all = pd.concat([tg, add], ignore_index=True)
    team_all = team_all.sort_values(["team", "start_dt", "gid"]).reset_index(drop=True)
    team_all["slate_date"] = team_all["slate_date"].astype(str)
    team_all["season"] = team_all["season"].astype(str)

    base = team_all[team_all["season"] == "2023-24"]
    L_SOG = float(base["sog_a"].mean()) if len(base) else 30.0
    L_CA = float(base["ca"].mean()) if len(base) and base["ca"].notna().any() else 60.0
    L_PENS = float(base["pens"].mean()) if len(base) else 3.5
    L_SV = float(base["saves"].sum() / max(base["shots"].sum(), 1.0)) if len(base) else 0.90
    ratio_ca_sog = L_CA / max(L_SOG, 1e-6)
    team_all["ca_f"] = pd.to_numeric(team_all["ca"], errors="coerce")
    team_all["ca_f"] = team_all["ca_f"].fillna(ratio_ca_sog * team_all["sog_a"])
    team_all["sog_a_f"] = pd.to_numeric(team_all["sog_a"], errors="coerce").fillna(L_SOG)
    team_all["pens_f"] = pd.to_numeric(team_all["pens"], errors="coerce").fillna(L_PENS)
    team_all["saves_f"] = pd.to_numeric(team_all["saves"], errors="coerce").fillna(L_SV * team_all["sog_a_f"])
    team_all["shots_f"] = pd.to_numeric(team_all["shots"], errors="coerce").fillna(team_all["sog_a_f"])

    g = team_all.groupby("team", sort=False)
    team_all["n_prior"] = g.cumcount().astype(float)
    n_eff = np.minimum(team_all["n_prior"].to_numpy(float), float(ROLL_N))
    for src, out in [("sog_a_f", "sog_a_s"), ("ca_f", "ca_s"), ("pens_f", "pens_s"),
                     ("saves_f", "saves_s"), ("shots_f", "shots_s")]:
        team_all[out] = g[src].transform(
            lambda s: s.shift(1).rolling(ROLL_N, min_periods=0).sum()).fillna(0.0)
    team_all["own_sog_a10"] = (team_all["sog_a_s"] + TEAM_W * L_SOG) / (n_eff + TEAM_W)
    team_all["own_ca10"] = (team_all["ca_s"] + TEAM_W * L_CA) / (n_eff + TEAM_W)
    team_all["own_pen10"] = (team_all["pens_s"] + TEAM_W * L_PENS) / (n_eff + TEAM_W)
    team_all["own_sv10"] = (team_all["saves_s"] + SV_SHOTS * L_SV) / (team_all["shots_s"] + SV_SHOTS)

    own = team_all[["gid", "team", "own_sog_a10", "own_ca10", "own_sv10", "own_pen10"]].copy()
    own_lookup = {(str(r.gid), str(r.team)): (float(r.own_sog_a10), float(r.own_ca10),
                                             float(r.own_sv10), float(r.own_pen10))
                  for r in own.itertuples(index=False)}
    oppf = own.rename(columns={"team": "opp", "own_sog_a10": "opp_sog_a10",
                               "own_ca10": "opp_ca10", "own_sv10": "opp_sv10",
                               "own_pen10": "opp_pen10"})
    team_all = team_all.merge(oppf, on=["gid", "opp"], how="left")
    date_lookup = own.copy()
    date_lookup["slate_date"] = team_all["slate_date"].values
    date_lookup = date_lookup.sort_values(["slate_date", "team", "gid"]).drop_duplicates(
        ["slate_date", "team"], keep="last").set_index(["slate_date", "team"])
    meta = {
        "team_panel_rows": int(len(team_all)),
        "box_team_rows_added": int(len(add)),
        "box_files_scanned": int(len(glob.glob(BOX_GLOB))),
        "team_panel_seasons": {str(k): int(v) for k, v in team_all.groupby("season").size().items()},
        "date_min": str(team_all["slate_date"].min()),
        "date_max": str(team_all["slate_date"].max()),
        "league_constants_2023_24": {"sog": L_SOG, "ca": L_CA, "pens": L_PENS, "sv": L_SV},
        "ca_proxy_ratio": ratio_ca_sog,
    }
    return team_all, own_lookup, date_lookup, meta


PRIOR_COLS = [
    "toi_prior", "pp_toi_prior", "pp_share_prior", "ppg_prior", "pp_unit_prior",
    "pp_unit_seconds_prior", "toi_prior3", "pp_toi_prior3", "pp_share_prior3",
    "toi_trend", "pp_share_trend", "goal_rate60_prior", "goal_rate60_prior3",
    "goal_rate60_career", "assist_rate60_prior", "assist_rate60_prior3",
    "assist_rate60_career", "point_rate60_prior", "point_rate60_prior3",
    "point_rate60_career", "sog_rate60_prior", "sog_rate60_prior3",
    "sog_rate60_career", "has_pp_history", "pp_unit_share_prior", "player_rest",
]


def _numcol(df, c):
    if c in df.columns:
        return pd.to_numeric(df[c], errors="coerce")
    return pd.Series(np.nan, index=df.index, dtype=float)


def add_player_custom_features(df):
    """Causal custom indices from strictly prior rolled PBP/box fields."""
    df = df.copy()
    for w in (5, 10, 20):
        icf = _numcol(df, f"_icf_w{w}")
        iff = _numcol(df, f"_iff_w{w}")
        oncf = _numcol(df, f"_on_cf_w{w}")
        onca = _numcol(df, f"_on_ca_w{w}")
        toi = _numcol(df, f"_toi_w{w}")
        den = oncf + onca
        cf = pd.Series(np.where(den > 0, oncf / den.where(den > 0), np.nan), index=df.index)
        ifs = pd.Series(np.where(icf > 0, np.clip(iff / icf.where(icf > 0), 0.0, 1.0), np.nan),
                        index=df.index)
        df[f"cf_share_{w}"] = cf
        df[f"iff_share_{w}"] = ifs
        df[f"hd_sa_share_{w}"] = cf * ifs
        blocked = pd.Series(np.where(toi > 0, 60.0 * (icf - iff) / toi.where(toi > 0), np.nan),
                            index=df.index)
        df[f"blocked_att60_{w}"] = blocked.clip(-5.0, 60.0)
    df["netfront_screen_index_10"] = df["blocked_att60_10"]
    df["netfront_screen_index_5"] = df["blocked_att60_5"]
    df["netfront_screen_index_20"] = df["blocked_att60_20"]
    df["netfront_screen_mom_5_20"] = df["netfront_screen_index_5"] - df["netfront_screen_index_20"]
    df["hd_share_mom_5_20"] = df["hd_sa_share_5"] - df["hd_sa_share_20"]
    df["hd_quality_proxy_10"] = df["iff_share_10"] * _numcol(df, "iff60_10")
    if {"sh_recent_5", "sh_recent_10", "sh_recent_20"} <= set(df.columns):
        sh = {w: _numcol(df, f"sh_recent_{w}") for w in (5, 10, 20)}
        for w in (5, 10, 20):
            df[f"reb_gen_rate_{w}"] = _numcol(df, f"iff60_{w}") * (1.0 - sh[w])
        df["rebound_momentum_5_20"] = df["reb_gen_rate_5"] - df["reb_gen_rate_20"]
        df["miss_goal_proxy_10"] = _numcol(df, "iff60_10") - _numcol(df, "goals60_10")
        df["shot_volume_x_reb"] = _numcol(df, "sog60_10") * (1.0 - sh[10])
        df["screen_x_reb"] = df["hd_sa_share_10"] * df["reb_gen_rate_10"]
        df["reb_x_cold"] = df["reb_gen_rate_10"] * _numcol(df, "cold_sh_gap_10")
    else:
        for c in ["reb_gen_rate_10", "reb_gen_rate_5", "reb_gen_rate_20",
                  "rebound_momentum_5_20", "miss_goal_proxy_10", "shot_volume_x_reb",
                  "screen_x_reb", "reb_x_cold"]:
            df[c] = np.nan
    pp_share = _numcol(df, "pp_share_prior")
    pp_share3 = _numcol(df, "pp_share_prior3")
    a_prior = _numcol(df, "assist_rate60_prior")
    a_prior3 = _numcol(df, "assist_rate60_prior3")
    s_prior = _numcol(df, "sog_rate60_prior")
    sog10 = _numcol(df, "sog60_10")
    df["pp1_assist_rate_10"] = pp_share * a_prior
    df["pp1_assist_rate_3"] = pp_share3 * a_prior3
    df["pp1_shot_assist_index_10"] = pp_share * (a_prior + 0.5 * s_prior)
    df["pp1_x_sog"] = pp_share * sog10
    df["pp1_x_reb"] = pp_share * df["reb_gen_rate_10"]
    df["pp1_x_hd"] = pp_share * df["hd_sa_share_10"]
    df["pp1_x_netfront"] = pp_share * df["netfront_screen_index_10"]
    df["toi_x_hd"] = _numcol(df, "toi_prior") * df["hd_sa_share_10"]
    df["miss_goal_x_pp"] = df["miss_goal_proxy_10"] * pp_share
    df["hd_x_cold"] = df["hd_sa_share_10"] * _numcol(df, "cold_sh_gap_10")
    for c in ["hd_sa_share_10", "hd_sa_share_5", "hd_sa_share_20", "hd_share_mom_5_20",
              "netfront_screen_index_10", "netfront_screen_mom_5_20",
              "reb_gen_rate_10", "reb_gen_rate_5", "reb_gen_rate_20", "rebound_momentum_5_20",
              "miss_goal_proxy_10", "shot_volume_x_reb", "screen_x_reb",
              "pp1_assist_rate_10", "pp1_assist_rate_3", "pp1_shot_assist_index_10",
              "pp1_x_sog", "pp1_x_reb", "pp1_x_hd", "pp1_x_netfront", "toi_x_hd",
              "miss_goal_x_pp", "reb_x_cold", "hd_x_cold"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


def add_opp_interactions(df):
    df = df.copy()
    opp_ca = _numcol(df, "opp_ca10").clip(lower=0.0, upper=100.0)
    opp_sog = _numcol(df, "opp_sog_a10")
    opp_sv = _numcol(df, "opp_sv10")
    sog10 = _numcol(df, "sog60_10").clip(lower=0.0, upper=12.0)
    hd10 = _numcol(df, "hd_sa_share_10")
    reb10 = _numcol(df, "reb_gen_rate_10")
    pp_share = _numcol(df, "pp_share_prior")
    rate = pd.Series(np.where(opp_ca > 0, (opp_ca - opp_sog) / opp_ca.where(opp_ca > 0), np.nan),
                     index=df.index)
    df["opp_reb_allow_rate_10"] = rate.clip(-0.5, 1.0)
    df["opp_sv10_x_vol"] = (1.0 - opp_sv) * sog10
    df["opp_ca_x_pp"] = opp_ca * pp_share
    df["opp_sog_a_x_sog"] = opp_sog * sog10 / 100.0
    df["opp_reb_allow_x_sog"] = df["opp_reb_allow_rate_10"] * sog10
    df["opp_reb_allow_x_hd"] = df["opp_reb_allow_rate_10"] * hd10
    df["opp_reb_allow_x_reb"] = df["opp_reb_allow_rate_10"] * reb10
    df["opp_ca_x_hd"] = opp_ca * hd10
    df["pp1_x_opp_ca"] = pp_share * opp_ca
    return df


def build_player_panel(box_player, team_all, own_lookup, date_lookup):
    ds = pd.read_parquet(DATASET_PATH)
    keep = ["gid", "pid", "name", "team", "opp", "date", "start_dt", "season", "pos_D",
            "home", "y_goals", "y_assists", "y_points", "y_sog", "cur_toi", "cur_pp_toi",
            "icf", "iff", "on_cf", "on_ca"] + [c for c in PRIOR_COLS if c in ds.columns]
    for c in keep:
        if c not in ds.columns:
            ds[c] = np.nan
    ds = ds[keep].copy()
    ds["gid"] = ds["gid"].astype(str)
    ds["pid"] = ds["pid"].astype(str)
    ds["season"] = ds["season"].astype(str)
    ds["team"] = ds["team"].map(norm_team)
    ds["opp"] = ds["opp"].map(norm_team)
    ds["name"] = ds["name"].fillna("").astype(str)
    ds["start_dt"] = pd.to_datetime(ds["start_dt"], utc=True, errors="coerce")
    ds["slate_date"] = to_et_date(ds["start_dt"])
    ds["slate_date"] = ds["slate_date"].fillna(ds["date"].astype(str))
    ds["home"] = pd.to_numeric(ds["home"], errors="coerce").fillna(0).astype(int)
    ds["pos_D"] = pd.to_numeric(ds["pos_D"], errors="coerce").fillna(0).astype(int)
    ds = ds.drop_duplicates(["gid", "pid"], keep="first").reset_index(drop=True)

    # league constants from 2023-24 only (train season in both F1/F2; no test leakage)
    base = ds[ds["season"] == "2023-24"]
    LEAGUE_SH = float(base["y_goals"].sum() / max(base["y_sog"].sum(), 1.0))
    GOAL_PER_IFF = float(base["y_goals"].sum() / max(base["iff"].sum(), 1.0))
    GOAL_PER_ICF = float(base["y_goals"].sum() / max(base["icf"].sum(), 1.0))

    # append 2026-27 box player-games not already present in dataset
    bp = box_player.copy()
    bp["gid"] = bp["gid"].astype(str)
    bp["pid"] = bp["pid"].astype(str)
    bp["season"] = bp["season"].astype(str)
    bp["team"] = bp["team"].map(norm_team)
    bp["opp"] = bp["opp"].map(norm_team)
    bp["start_dt"] = pd.to_datetime(bp["start_dt"], utc=True, errors="coerce")
    bp["slate_date"] = to_et_date(bp["start_dt"])
    bp["date"] = bp["slate_date"]
    for c in keep:
        if c not in bp.columns:
            bp[c] = np.nan
    bp = bp[keep].copy()
    have = set(zip(ds["gid"], ds["pid"]))
    bp_add = bp[[(g, p) not in have for g, p in zip(bp["gid"], bp["pid"])]].copy()
    pf = pd.concat([ds, bp_add], ignore_index=True)
    pf["name"] = pf["name"].fillna("").astype(str)
    pf["start_dt"] = pd.to_datetime(pf["start_dt"], utc=True, errors="coerce")
    pf["slate_date"] = to_et_date(pf["start_dt"]).fillna(pf["date"].astype(str))
    pf["home"] = pd.to_numeric(pf["home"], errors="coerce").fillna(0).astype(int)
    pf["pos_D"] = pd.to_numeric(pf["pos_D"], errors="coerce").fillna(0).astype(int)
    pf = pf.sort_values(["pid", "start_dt", "gid"]).reset_index(drop=True)

    # carry-forward strictly prior precomputed prior columns for appended box rows
    g = pf.groupby("pid", sort=False)
    for c in PRIOR_COLS:
        pf[c] = pd.to_numeric(pf[c], errors="coerce")
        pf[c] = g[c].ffill()
    # causal rolling outcomes over strictly prior games
    pf["n_prior"] = g.cumcount().astype(float)
    pf["_toi"] = pd.to_numeric(pf["cur_toi"], errors="coerce").clip(lower=0).fillna(0.0)
    pf["_goals"] = pd.to_numeric(pf["y_goals"], errors="coerce").fillna(0.0)
    pf["_assists"] = pd.to_numeric(pf["y_assists"], errors="coerce").fillna(0.0)
    pf["_points"] = pd.to_numeric(pf["y_points"], errors="coerce").fillna(0.0)
    pf["_sog"] = pd.to_numeric(pf["y_sog"], errors="coerce").fillna(0.0)
    pf["_pp_toi"] = pd.to_numeric(pf["cur_pp_toi"], errors="coerce").fillna(0.0)
    for c, src in [("_icf", "icf"), ("_iff", "iff"), ("_on_cf", "on_cf"), ("_on_ca", "on_ca")]:
        pf[c] = pd.to_numeric(pf[src], errors="coerce")
    g = pf.groupby("pid", sort=False)
    base_map = {"icf": "_icf", "iff": "_iff", "sog": "_sog", "goals": "_goals",
                "assists": "_assists", "points": "_points", "on_cf": "_on_cf",
                "on_ca": "_on_ca", "pp_toi": "_pp_toi"}
    for w in (5, 10, 20):
        pf[f"_toi_w{w}"] = g["_toi"].transform(
            lambda s: s.shift(1).rolling(w, min_periods=1).sum())
        for name, src in base_map.items():
            pf[f"_{name}_w{w}"] = g[src].transform(
                lambda s: s.shift(1).rolling(w, min_periods=1).sum())
    name_map = {"icf": "icf60", "iff": "iff60", "sog": "sog60", "goals": "goals60",
                "assists": "assists60", "points": "points60", "on_cf": "oncf60",
                "on_ca": "onca60", "pp_toi": "pptoi60"}
    toi_w = {w: pf[f"_toi_w{w}"].replace(0.0, np.nan) for w in (5, 10, 20)}
    for w in (5, 10, 20):
        for name in base_map:
            out = f"{name_map[name]}_{w}"
            pf[out] = 60.0 * pf[f"_{name}_w{w}"] / toi_w[w]
            pf[out] = pd.to_numeric(pf[out], errors="coerce").clip(lower=-5.0, upper=60.0)

    oncf10 = pd.to_numeric(pf["_on_cf_w10"], errors="coerce")
    onca10 = pd.to_numeric(pf["_on_ca_w10"], errors="coerce")
    denom = oncf10 + onca10
    pf["cf_share_10"] = np.where(denom > 0, oncf10 / denom, np.nan)
    icf10 = pd.to_numeric(pf["_icf_w10"], errors="coerce")
    iff10 = pd.to_numeric(pf["_iff_w10"], errors="coerce")
    sog10 = pd.to_numeric(pf["_sog_w10"], errors="coerce")
    goals10 = pd.to_numeric(pf["_goals_w10"], errors="coerce")
    pf["iff_share_10"] = np.where(icf10 > 0, np.clip(iff10 / icf10, 0.0, 1.0), np.nan)
    pf["oncf_minus_onca60_10"] = pd.to_numeric(pf["oncf60_10"], errors="coerce") - pd.to_numeric(
        pf["onca60_10"], errors="coerce")
    pf["hd_quality_proxy_10"] = pd.to_numeric(pf["iff_share_10"], errors="coerce") * pd.to_numeric(
        pf["iff60_10"], errors="coerce")

    # empirical-Bayes cold shooting % regression features
    base_sh = pd.to_numeric(pf["goal_rate60_career"], errors="coerce") / pd.to_numeric(
        pf["sog_rate60_career"], errors="coerce").replace(0.0, np.nan)
    base_sh = base_sh.where((base_sh > 0.01) & (base_sh < 0.40), np.nan)
    pf["sh_base"] = base_sh.clip(0.02, 0.35).fillna(LEAGUE_SH)
    for w, k in ((5, SH_K * 0.5), (10, SH_K), (20, SH_K * 2.0)):
        sg = pd.to_numeric(pf[f"_sog_w{w}"], errors="coerce")
        gl = pd.to_numeric(pf[f"_goals_w{w}"], errors="coerce")
        sh_rec = (gl + k * LEAGUE_SH) / (sg + k)
        pf[f"sh_recent_{w}"] = sh_rec.clip(0.02, 0.35)
        pf[f"cold_sh_gap_{w}"] = (pf["sh_base"] - sh_rec).clip(-0.25, 0.25)
    pf["xg60_10"] = pd.to_numeric(pf["iff60_10"], errors="coerce") * GOAL_PER_IFF
    pf["xgf_minus_gf60_10"] = pd.to_numeric(pf["xg60_10"], errors="coerce") - pd.to_numeric(
        pf["goals60_10"], errors="coerce")
    pf["xgf_minus_gf60_10"] = pf["xgf_minus_gf60_10"].clip(-2.0, 2.0)
    pf["finish_resid_20"] = (pd.to_numeric(pf["iff60_20"], errors="coerce") * GOAL_PER_IFF -
                             pd.to_numeric(pf["goals60_20"], errors="coerce")).clip(-2.0, 2.0)
    pf["points_underperform_10"] = (pd.to_numeric(pf["point_rate60_prior"], errors="coerce") -
                                    pd.to_numeric(pf["points60_10"], errors="coerce")).clip(-3.0, 3.0)
    pf["cold_sh_x_vol_10"] = pf["cold_sh_gap_10"] * pd.to_numeric(
        pf["sog60_10"], errors="coerce").clip(0.0, 12.0)
    pf["iff_momentum_5_20"] = pd.to_numeric(pf["iff60_5"], errors="coerce") - pd.to_numeric(
        pf["iff60_20"], errors="coerce")
    pf["sog_momentum_5_20"] = pd.to_numeric(pf["sog60_5"], errors="coerce") - pd.to_numeric(
        pf["sog60_20"], errors="coerce")
    pf["cold_sh_gap_x_pp"] = pf["cold_sh_gap_10"] * pd.to_numeric(pf["pp_share_prior"], errors="coerce")
    pf["xgf_minus_gf_x_pp"] = pf["xgf_minus_gf60_10"] * pd.to_numeric(
        pf["pp_share_prior"], errors="coerce")
    pf = add_player_custom_features(pf)

    # opponent weak-suppression features
    team_feats = team_all[["gid", "team", "own_sog_a10", "own_ca10", "own_sv10", "own_pen10"]].copy()
    team_feats.columns = ["gid", "opp", "opp_sog_a10", "opp_ca10", "opp_sv10", "opp_pen10"]
    team_feats["gid"] = team_feats["gid"].astype(str)
    pf["gid"] = pf["gid"].astype(str)
    pf = pf.merge(team_feats, on=["gid", "opp"], how="left")
    # fallbacks by date/opp team
    L_SOG = float(team_all.loc[team_all["season"] == "2023-24", "sog_a_f"].mean())
    L_CA = float(team_all.loc[team_all["season"] == "2023-24", "ca_f"].mean())
    L_SV = float(team_all.loc[team_all["season"] == "2023-24", "saves_f"].sum() /
                 max(team_all.loc[team_all["season"] == "2023-24", "shots_f"].sum(), 1.0))
    L_PEN = float(team_all.loc[team_all["season"] == "2023-24", "pens_f"].mean())
    for col, fb in [("opp_sog_a10", L_SOG), ("opp_ca10", L_CA), ("opp_sv10", L_SV), ("opp_pen10", L_PEN)]:
        miss = ~np.isfinite(pf[col].to_numpy(float))
        if miss.any():
            vals = []
            for sl, op in zip(pf.loc[miss, "slate_date"].astype(str), pf.loc[miss, "opp"].astype(str)):
                row = None
                try:
                    row = date_lookup.loc[(sl, op)]
                except Exception:
                    row = None
                if row is not None:
                    vals.append({"opp_sog_a10": float(row["own_sog_a10"]),
                                 "opp_ca10": float(row["own_ca10"]),
                                 "opp_sv10": float(row["own_sv10"]),
                                 "opp_pen10": float(row["own_pen10"])}[col])
                else:
                    vals.append(fb)
            pf.loc[miss, col] = vals
        pf[col] = pf[col].fillna(fb)

    pf["opp_sv10_x_vol"] = (1.0 - pf["opp_sv10"]) * pd.to_numeric(
        pf["sog60_10"], errors="coerce").clip(0.0, 12.0)
    pf["opp_ca_x_pp"] = pd.to_numeric(pf["opp_ca10"], errors="coerce").clip(0.0, 100.0) * pd.to_numeric(
        pf["pp_share_prior"], errors="coerce")
    pf["opp_sog_a_x_sog"] = pd.to_numeric(pf["opp_sog_a10"], errors="coerce") * pd.to_numeric(
        pf["sog60_10"], errors="coerce") / 100.0
    pf["cold_sh_gap_x_opp_sog"] = pf["cold_sh_gap_10"] * (
        pd.to_numeric(pf["opp_sog_a10"], errors="coerce") - L_SOG)
    pf["vol_x_cold_sh_opp"] = pf["cold_sh_x_vol_10"] * (
        pd.to_numeric(pf["opp_sog_a10"], errors="coerce") - L_SOG) / 10.0
    pf = add_opp_interactions(pf)

    audit = {
        "dataset_rows": int(len(ds)),
        "box_player_rows": int(len(box_player)),
        "box_player_rows_added": int(len(bp_add)),
        "panel_rows": int(len(pf)),
        "season_counts": {str(k): int(v) for k, v in pf.groupby("season").size().items()},
        "league_constants_2023_24": {"sh": LEAGUE_SH, "goal_per_iff": GOAL_PER_IFF,
                                      "goal_per_icf": GOAL_PER_ICF},
    }
    return pf, audit


# ---------------------------------------------------------------------------
# Historical legs (real-vig book contract, YES only 35-70 / 75-89)
# ---------------------------------------------------------------------------
def load_hist_legs(pf):
    c = pd.read_parquet(CONTRACTS_PATH)
    c["gid"] = c["gid"].astype(str)
    c["pid"] = c["pid"].astype(str)
    c["stat"] = c["stat"].astype(str)
    c = c[(c["join_ok"] == True) & (c["outcome_match"] == True)].copy()
    c = c[c["season"].astype(str).isin(ALL_HIST_SEASONS)].copy()
    audit = {"contracts_rows_23_26": int(len(c))}
    gmap = pf[["gid", "slate_date"]].drop_duplicates("gid")
    c = c.drop(columns=["date"], errors="ignore").merge(gmap, on="gid", how="left")
    c["slate_date"] = c["slate_date"].astype(str)
    mmdd = c["slate_date"].str.slice(5, 10)
    n_nov = int(mmdd.isin(BAD_MMDD).sum())
    c = c[~mmdd.isin(BAD_MMDD)].copy()
    audit["nov_28_29_excluded"] = n_nov
    n_lt2 = int((c["books"] < 2).sum())
    c = c[c["books"] >= 2].copy()
    audit["books_lt2_excluded"] = n_lt2
    c["ask_yes"] = 1.0 / pd.to_numeric(c["over_decimal"], errors="coerce")
    c["ask_no"] = 1.0 / pd.to_numeric(c["under_decimal"], errors="coerce")
    c["fair_yes"] = pd.to_numeric(c["market_p"], errors="coerce")
    c["fair_no"] = 1.0 - c["fair_yes"]
    c["vig"] = c["ask_yes"] + c["ask_no"] - 1.0
    valid = (
        c["ask_yes"].between(0.01, 0.99) & c["ask_no"].between(0.01, 0.99) &
        c["vig"].between(-0.02, 0.12) &
        (c["ask_yes"] - c["fair_yes"]).between(-0.03, 0.08) &
        (c["ask_no"] - c["fair_no"]).between(-0.03, 0.08) &
        c["fair_yes"].between(0.005, 0.995)
    )
    audit["ask_vig_fair_excluded"] = int((~valid).sum())
    audit["translated_main_fair_rows_used"] = 0
    audit["price_source"] = ("real-vig multi-book sportsbook consensus "
                             "(over_decimal/under_decimal include vig; market_p is proportional de-vig fair)")
    c = c[valid].copy()
    pcols = ["gid", "pid", "team", "opp", "pos_D", "home"] + PRIOR_COLS + ALL_FEATURES + ["n_prior"]
    pcols = [x for x in dict.fromkeys(pcols) if x in pf.columns]
    psub = pf[pcols].copy()
    c = c.merge(psub, on=["gid", "pid"], how="left", suffixes=("", "_pf"))
    c = add_opp_interactions(c)
    c["line"] = pd.to_numeric(c["line"], errors="coerce")
    c["pos_D"] = pd.to_numeric(c["pos_D"], errors="coerce").fillna(0).astype(int)
    c["home"] = pd.to_numeric(c["home"], errors="coerce").fillna(0).astype(int)
    c["y"] = pd.to_numeric(c["y"], errors="coerce")
    c = c[np.isfinite(c["y"])].copy()
    c["band"] = np.select(
        [(c["ask_yes"] >= 0.35) & (c["ask_yes"] <= 0.65)],
        ["35_65"], default="other")
    audit["rows_by_season_stat_band"] = {}
    for (sea, st), g in c.groupby(["season", "stat"]):
        audit["rows_by_season_stat_band"][f"{sea}|{st}"] = {
            "n": int(len(g)),
            "35_65": int((g["band"] == "35_65").sum()),
            "other": int((g["band"] == "other").sum()),
        }
    audit["after_filters_rows"] = int(len(c))
    audit["band_counts"] = {str(k): int(v) for k, v in c["band"].value_counts().items()}
    audit["stat_counts"] = {str(k): int(v) for k, v in c["stat"].value_counts().items()}
    audit["match_team_frac"] = float(c["team"].notna().mean()) if "team" in c else None
    log(f"Historical contracts filtered: {len(c):,} rows; bands={audit['band_counts']}")
    return c.reset_index(drop=True), audit


# ---------------------------------------------------------------------------
# F3 Dec-2026 real Kalshi KXNHLPTS YES legs
# ---------------------------------------------------------------------------
def load_results_map():
    res = {}
    rc = {"yes": 0, "no": 0, "other": 0}
    for line in open(RESULTS_PATH):
        try:
            r = json.loads(line)
        except Exception:
            continue
        if not isinstance(r, dict) or not r.get("ticker"):
            continue
        rr = str(r.get("result", "")).lower()
        if rr in ("yes", "no") and str(r.get("status", "")).lower() == "finalized":
            res[str(r["ticker"])] = 1 if rr == "yes" else 0
            rc[rr] += 1
        else:
            rc["other"] += 1
    return res, rc


def audit_odds_hist_readonly():
    out = {"path": "data/odds_hist.db", "opened_mode": "ro", "writes": 0}
    p = os.path.join(ROOT, "data", "odds_hist.db")
    if not os.path.exists(p):
        out["available"] = False
        return out
    try:
        con = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
        try:
            r = con.execute(
                "SELECT count(*), count(DISTINCT book), min(commence_time), max(commence_time) "
                "FROM prop_lines WHERE sport='icehockey_nhl'").fetchone()
            mk = con.execute(
                "SELECT market, count(*) FROM prop_lines WHERE sport='icehockey_nhl' "
                "GROUP BY 1 ORDER BY 2 DESC").fetchall()
            out.update({
                "available": True,
                "nhl_prop_rows": int(r[0] or 0),
                "nhl_books": int(r[1] or 0),
                "nhl_min_commence_utc": str(r[2]) if r[2] is not None else None,
                "nhl_max_commence_utc": str(r[3]) if r[3] is not None else None,
                "nhl_markets": {str(a): int(b) for a, b in mk},
            })
        finally:
            con.close()
    except Exception as e:
        out["error"] = str(e)
    return out


def global_f3_coverage(res_df):
    con = duckdb.connect()
    con.register("res", res_df)
    q = f"""
      WITH qq AS (
        SELECT q.ticker, q.side, q.sport, q.series,
               CAST(q.game_start_utc AS TIMESTAMPTZ) gst,
               q.pregame, q.ask_valid, q.minutes_to_tip
        FROM read_parquet('{SNAP_GLOB}', union_by_name=true) q
        JOIN res USING(ticker)
        WHERE q.side IN ('yes','no') AND q.pregame AND q.ask_valid
          AND q.minutes_to_tip > 5 AND q.game_start_utc IS NOT NULL
      ), qe AS (
        SELECT *, (gst AT TIME ZONE 'America/New_York')::DATE etd FROM qq
      ), decq AS (
        SELECT * FROM qe WHERE etd BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'
           AND strftime(etd, '%m-%d') NOT IN ('11-28','11-29')
      )
      SELECT count(*) rows,
             count(DISTINCT ticker || '|' || side) ticker_sides,
             count(DISTINCT etd) n_dates,
             min(etd) dmin, max(etd) dmax
      FROM decq
    """
    r = con.execute(q).fetchone()
    series = con.execute(f"""
        SELECT q.series, count(*) rows, count(DISTINCT q.ticker) tickers
        FROM read_parquet('{SNAP_GLOB}', union_by_name=true) q
        JOIN res USING(ticker)
        WHERE q.series IN ('KXNHLPTS','KXNHLSOG')
        GROUP BY 1 ORDER BY 2 DESC
    """).fetchall()
    con.close()
    return {
        "quote_time_log_dec_rows_joined": int(r[0] or 0),
        "quote_time_log_dec_ticker_sides": int(r[1] or 0),
        "quote_time_log_dec_et_dates": int(r[2] or 0),
        "quote_time_log_dec_min": str(r[3]) if r[3] is not None else None,
        "quote_time_log_dec_max": str(r[4]) if r[4] is not None else None,
        "series_joined_counts": {str(a): {"rows": int(b), "tickers": int(c)} for a, b, c in series},
    }


def results_dec_audit():
    dates = []
    tickers = set()
    n_dec = 0
    for line in open(RESULTS_PATH):
        try:
            r = json.loads(line)
        except Exception:
            continue
        if not isinstance(r, dict):
            continue
        if str(r.get("result", "")).lower() not in ("yes", "no"):
            continue
        ts = r.get("settled") or r.get("fetched_at")
        try:
            dt = pd.to_datetime(ts, utc=True)
            if pd.isna(dt):
                continue
            d = dt.tz_convert(ET).strftime("%Y-%m-%d")
        except Exception:
            continue
        if d >= "2026-12-01" and d <= "2026-12-31":
            n_dec += 1
            dates.append(d)
            tickers.add(str(r.get("ticker")))
    return {"results_dec_rows": int(n_dec), "results_dec_tickers": int(len(tickers)),
            "results_dec_et_dates": int(len(set(dates))),
            "results_dec_et_min": min(dates) if dates else None,
            "results_dec_et_max": max(dates) if dates else None}


def load_f3_legs(pf, box_player, team_data, res_map, global_cov, res_audit):
    own_lookup, date_lookup = team_data
    con = duckdb.connect()
    rd = pd.DataFrame({"ticker": list(res_map.keys()), "y": list(res_map.values())})
    con.register("res", rd)
    q = f"""
      WITH qq AS (
        SELECT q.ticker, q.series, q.side, q.line, q.player, q.team,
               q.game_key, q.game_id,
               CAST(q.snapshot_ts_utc AS TIMESTAMPTZ) snap_ts,
               CAST(q.game_start_utc AS TIMESTAMPTZ) gst,
               (CAST(q.game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York')::DATE etd,
               q.minutes_to_tip, q.yes_bid, q.yes_ask, q.no_bid, q.no_ask,
               q.bid, q.ask, (q.ask - q.bid) AS spread,
               q.pregame, q.ask_valid, q.market_status, res.y,
               ROW_NUMBER() OVER (
                 PARTITION BY q.ticker, q.side
                 ORDER BY abs(q.minutes_to_tip - 60), CAST(q.snapshot_ts_utc AS TIMESTAMPTZ)
               ) rn
        FROM read_parquet('{SNAP_GLOB}', union_by_name=true) q
        JOIN res USING(ticker)
        WHERE q.series = 'KXNHLPTS' AND q.side IN ('yes','no')
          AND q.pregame AND q.ask_valid
          AND q.bid > 0 AND q.ask > 0 AND q.ask < 1
          AND (q.ask - q.bid) >= 0 AND (q.ask - q.bid) <= {SPREAD_MAX}
          AND q.minutes_to_tip > 5 AND q.minutes_to_tip < 400
          AND q.game_start_utc IS NOT NULL
      )
      SELECT * EXCLUDE (rn) FROM qq
      WHERE rn = 1 AND etd BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'
        AND strftime(etd, '%m-%d') NOT IN ('11-28','11-29')
    """
    dw = con.execute(q).fetchdf()
    con.close()
    audit = {
        "entry_rows_side": int(len(dw)),
        "entry_tickers": int(dw["ticker"].nunique()) if len(dw) else 0,
        "entry_et_dates": int(dw["etd"].nunique()) if len(dw) else 0,
        "kxnhl_sog_f3_series_rows": int((global_cov.get("series_joined_counts", {}).get("KXNHLSOG", {}) or {}).get("rows", 0)),
        "kxnhl_sog_f3_available": bool((global_cov.get("series_joined_counts", {}).get("KXNHLSOG", {}) or {}).get("rows", 0) > 0),
    }
    if len(dw) == 0:
        return pd.DataFrame(), audit
    ydf = dw[dw["side"] == "yes"].copy()
    ndf = dw[dw["side"] == "no"][["ticker", "yes_bid", "yes_ask", "no_bid", "no_ask", "y", "bid", "ask"]].copy()
    ndf.columns = ["ticker", "yes_bid_n", "yes_ask_n", "no_bid_n", "no_ask_n", "y_n", "bid_n", "ask_n"]
    v = ydf.merge(ndf, on="ticker", how="inner")
    v = v.dropna(subset=["yes_bid_n", "yes_ask_n", "no_bid_n", "no_ask_n"]).copy()
    v["yes_bid"] = pd.to_numeric(v["yes_bid_n"], errors="coerce")
    v["yes_ask"] = pd.to_numeric(v["yes_ask_n"], errors="coerce")
    v["no_bid"] = pd.to_numeric(v["no_bid_n"], errors="coerce")
    v["no_ask"] = pd.to_numeric(v["no_ask_n"], errors="coerce")
    v["y"] = pd.to_numeric(v["y"], errors="coerce")
    v = v[np.isfinite(v["y"])].copy()
    v["etd"] = pd.to_datetime(v["etd"], errors="coerce").dt.strftime("%Y-%m-%d")
    audit["paired_tickers_after_both_sides"] = int(len(v))
    audit["paired_dates"] = int(v["etd"].nunique()) if len(v) else 0

    keys = {}
    collisions = 0
    for r in box_player.itertuples(index=False):
        last, ini = name_key(r.name)
        if not last:
            continue
        k = (str(r.slate_date), norm_team(r.team), last, ini)
        if k in keys:
            collisions += 1
            continue
        keys[k] = r
    recs = []
    for r in v.itertuples(index=False):
        last, ini = name_key(r.player)
        rec = keys.get((str(r.etd), norm_team(r.team), last, ini)) if last else None
        recs.append(rec)
    v["box_match"] = [rec is not None for rec in recs]
    v["gid"] = [str(rec.gid) if rec is not None else None for rec in recs]
    v["pid"] = [str(rec.pid) if rec is not None else None for rec in recs]
    v["team_box"] = [norm_team(rec.team) if rec is not None else None for rec in recs]
    v["opp_box"] = [norm_team(rec.opp) if rec is not None else None for rec in recs]
    v["home_box"] = [int(rec.home) if rec is not None else 0 for rec in recs]
    v["pos_D_box"] = [int(rec.pos_D) if rec is not None else 0 for rec in recs]
    v["box_points"] = [float(rec.y_points) if rec is not None else np.nan for rec in recs]
    v["box_toi"] = [float(rec.cur_toi) if rec is not None else np.nan for rec in recs]
    v["y_box_yes"] = (v["box_points"] > pd.to_numeric(v["line"], errors="coerce")).astype(float)
    bin_match = v[v["box_match"]].copy()
    agree = (bin_match["y_box_yes"] == bin_match["y"]).mean() if len(bin_match) else None
    audit["binary_finalized_tickers"] = int(len(v))
    audit["box_matched_tickers"] = int(v["box_match"].sum())
    audit["dnp_or_unmatched_excluded"] = int((~v["box_match"]).sum())
    audit["box_name_key_collisions"] = int(collisions)
    audit["box_outcome_agreement"] = safe(agree)
    audit["settled_dates"] = sorted(v.loc[v["box_match"], "etd"].astype(str).unique().tolist())

    legs = v[v["box_match"]].copy()
    legs["date"] = legs["etd"].astype(str)
    legs["team"] = legs["team_box"]
    legs["opp"] = legs["opp_box"]
    legs["home"] = legs["home_box"]
    legs["pos_D"] = legs["pos_D_box"]
    legs["ask"] = pd.to_numeric(legs["yes_ask"], errors="coerce")
    legs["bid"] = pd.to_numeric(legs["yes_bid"], errors="coerce")
    legs["fair"] = (legs["ask"] + legs["bid"]) / 2.0
    legs["ask_no"] = pd.to_numeric(legs["no_ask"], errors="coerce")
    legs["bid_no"] = pd.to_numeric(legs["no_bid"], errors="coerce")
    legs["spread"] = legs["ask"] - legs["bid"]
    legs["spread_no"] = legs["ask_no"] - legs["bid_no"]
    legs = legs[(legs["ask"] > 0) & (legs["ask"] < 1) & (legs["spread"] <= SPREAD_MAX + 1e-9)]
    legs = legs[(legs["spread_no"] <= SPREAD_MAX + 1e-9) & (legs["spread_no"] >= -1e-9)]
    legs["line"] = pd.to_numeric(legs["line"], errors="coerce")
    legs["stat"] = "points"
    legs["side"] = "YES"
    legs["band"] = np.select(
        [(legs["ask"] >= 0.35) & (legs["ask"] <= 0.65)],
        ["35_65"], default="other")
    pcols = [c for c in pf.columns if c not in ("gid", "pid", "team", "opp", "home", "pos_D",
                                                "name", "date", "start_dt", "slate_date", "season")]
    ps = pf[["gid", "pid"] + pcols].copy()
    legs["gid"] = legs["gid"].astype(str)
    legs["pid"] = legs["pid"].astype(str)
    legs = legs.merge(ps, on=["gid", "pid"], how="left", suffixes=("", "_pf"))
    miss = legs["n_prior"].isna() if "n_prior" in legs else np.ones(len(legs), bool)
    if miss.any():
        pf2 = pf[["pid", "slate_date"] + pcols].copy()
        pf2 = pf2.sort_values(["pid", "slate_date"])
        for i in legs.index[miss]:
            pid_i = legs.at[i, "pid"]
            d_i = str(legs.at[i, "date"])
            subp = pf2[(pf2["pid"] == pid_i) & (pf2["slate_date"].astype(str) < d_i)]
            if len(subp):
                row = subp.iloc[-1]
                for c in pcols:
                    legs.at[i, c] = row[c]
    for col_def in [("opp_sog_a10", "own_sog_a10"), ("opp_ca10", "own_ca10"),
                    ("opp_sv10", "own_sv10"), ("opp_pen10", "own_pen10")]:
        col = col_def[0]
        if col not in legs.columns:
            legs[col] = np.nan
        m = ~np.isfinite(pd.to_numeric(legs[col], errors="coerce").to_numpy(float))
        if m.any():
            vals = []
            for sl, op in zip(legs.loc[m, "date"].astype(str), legs.loc[m, "opp"].astype(str)):
                try:
                    row = date_lookup.loc[(sl, op)]
                    vals.append(float(row[col_def[1]]))
                except Exception:
                    vals.append(np.nan)
            legs.loc[m, col] = vals
    legs["opp_sv10_x_vol"] = (1.0 - pd.to_numeric(legs["opp_sv10"], errors="coerce")) * pd.to_numeric(
        legs["sog60_10"], errors="coerce").clip(0.0, 12.0)
    legs["opp_ca_x_pp"] = pd.to_numeric(legs["opp_ca10"], errors="coerce").clip(0.0, 100.0) * pd.to_numeric(
        legs["pp_share_prior"], errors="coerce")
    legs["opp_sog_a_x_sog"] = pd.to_numeric(legs["opp_sog_a10"], errors="coerce") * pd.to_numeric(
        legs["sog60_10"], errors="coerce") / 100.0
    legs["cold_sh_gap_x_opp_sog"] = legs["cold_sh_gap_10"] * (
        pd.to_numeric(legs["opp_sog_a10"], errors="coerce") - 30.0)
    legs["vol_x_cold_sh_opp"] = legs["cold_sh_x_vol_10"] * (
        pd.to_numeric(legs["opp_sog_a10"], errors="coerce") - 30.0) / 10.0
    legs = add_opp_interactions(legs)
    legs["n_prior"] = pd.to_numeric(legs["n_prior"], errors="coerce").fillna(0.0)
    legs["pos_D"] = pd.to_numeric(legs["pos_D"], errors="coerce").fillna(0).astype(int)
    legs["home"] = pd.to_numeric(legs["home"], errors="coerce").fillna(0).astype(int)
    legs["is_pts"] = 1.0
    audit["legs_after_ask_spread"] = int(len(legs))
    audit["legs_band_counts"] = {str(k): int(v) for k, v in legs["band"].value_counts().items()}
    audit["legs_dates"] = int(legs["date"].nunique())
    audit["feature_coverage"] = {
        c: safe(pd.to_numeric(legs[c], errors="coerce").notna().mean(), 4)
        for c in ["hd_sa_share_10", "netfront_screen_index_10", "reb_gen_rate_10",
                  "pp1_shot_assist_index_10", "pp1_assist_rate_10",
                  "opp_reb_allow_rate_10", "sog60_10", "iff60_10", "pp_share_prior"]
        if c in legs.columns
    }
    log(f"F3 KXNHLPTS matched YES legs: {len(legs):,}; bands={audit['legs_band_counts']}; dates={audit['legs_dates']}")
    return legs.reset_index(drop=True), audit


# ---------------------------------------------------------------------------
# Feature groups / models
# ---------------------------------------------------------------------------
CTX = ["line", "pos_D", "home", "n_prior"]
CORE = [
    "toi_prior", "pp_share_prior", "pp_toi_prior", "pp_unit_prior",
    "pp_unit_seconds_prior", "sog_rate60_prior", "point_rate60_prior",
    "goal_rate60_prior", "assist_rate60_prior", "sog_rate60_prior3",
    "assist_rate60_prior3", "point_rate60_prior3", "icf60_10", "iff60_10",
    "sog60_10", "oncf60_10", "onca60_10", "cf_share_10", "iff_share_10",
    "sog60_5", "sog60_20", "iff60_5", "iff60_20",
]
HD_SCREEN = [
    "hd_sa_share_10", "hd_sa_share_5", "hd_sa_share_20", "hd_share_mom_5_20",
    "netfront_screen_index_10", "netfront_screen_mom_5_20", "cf_share_10",
    "iff_share_10", "hd_quality_proxy_10",
]
REBOUND = [
    "reb_gen_rate_10", "reb_gen_rate_5", "reb_gen_rate_20", "rebound_momentum_5_20",
    "miss_goal_proxy_10", "shot_volume_x_reb", "screen_x_reb", "iff60_10",
    "iff60_5", "iff60_20", "sog60_10",
]
PP1 = [
    "pp1_assist_rate_10", "pp1_assist_rate_3", "pp1_shot_assist_index_10",
    "pp1_x_sog", "pp1_x_reb", "pp1_x_hd", "pp1_x_netfront", "pp_share_prior",
    "pp_share_prior3", "pp_toi_prior", "pp_unit_prior", "pp_unit_seconds_prior",
    "pp_share_trend", "pp_toi_prior3",
]
OPP = [
    "opp_reb_allow_rate_10", "opp_reb_allow_x_sog", "opp_reb_allow_x_hd",
    "opp_reb_allow_x_reb", "opp_sog_a10", "opp_ca10", "opp_sv10", "opp_pen10",
    "opp_sv10_x_vol", "opp_ca_x_pp", "opp_sog_a_x_sog", "opp_ca_x_hd",
    "pp1_x_opp_ca",
]
CREATIVE = [
    "hd_sa_share_10", "hd_sa_share_5", "hd_sa_share_20", "hd_share_mom_5_20",
    "netfront_screen_index_10", "netfront_screen_mom_5_20",
    "reb_gen_rate_10", "reb_gen_rate_5", "reb_gen_rate_20", "rebound_momentum_5_20",
    "miss_goal_proxy_10", "shot_volume_x_reb", "screen_x_reb",
    "pp1_assist_rate_10", "pp1_assist_rate_3", "pp1_shot_assist_index_10",
    "pp1_x_sog", "pp1_x_reb", "pp1_x_hd", "pp1_x_netfront", "toi_x_hd",
    "miss_goal_x_pp", "reb_x_cold", "hd_x_cold", "cold_sh_gap_10",
    "cold_sh_x_vol_10", "iff_momentum_5_20", "sog_momentum_5_20",
]
ARM_FEATS = {
    "M_CORE": CTX + CORE,
    "M_REB": CTX + CORE + REBOUND,
    "M_HD": CTX + CORE + HD_SCREEN,
    "M_PP1": CTX + CORE + PP1,
    "M_OPP": CTX + CORE + OPP,
    "M_FULL": CTX + CORE + HD_SCREEN + REBOUND + PP1 + OPP,
    "M_CREATIVE": CTX + CREATIVE,
    "M_ALL": CTX + CORE + HD_SCREEN + REBOUND + PP1 + OPP + CREATIVE,
}
for _k in ARM_FEATS:
    ARM_FEATS[_k] = list(dict.fromkeys(ARM_FEATS[_k]))
T2735U_NEW = [
    "hd_sa_share_10", "hd_sa_share_5", "hd_sa_share_20",
    "netfront_screen_index_10", "netfront_screen_mom_5_20", "hd_share_mom_5_20",
    "reb_gen_rate_10", "reb_gen_rate_5", "reb_gen_rate_20",
    "rebound_momentum_5_20", "miss_goal_proxy_10", "pp1_assist_rate_10",
    "pp1_assist_rate_3", "pp1_shot_assist_index_10", "pp1_x_sog", "pp1_x_reb",
    "opp_reb_allow_rate_10", "opp_reb_allow_x_sog", "opp_reb_allow_x_hd",
    "screen_x_reb",
]
EXTRA_COLS = [
    "sh_base", "sh_recent_5", "sh_recent_10", "sh_recent_20",
    "cold_sh_gap_5", "cold_sh_gap_10", "cold_sh_gap_20",
    "xg60_10", "xgf_minus_gf60_10", "finish_resid_20",
    "points_underperform_10", "cold_sh_x_vol_10", "iff_momentum_5_20",
    "sog_momentum_5_20", "oncf_minus_onca60_10", "cold_sh_gap_x_pp",
    "xgf_minus_gf_x_pp", "cold_sh_gap_x_opp_sog", "vol_x_cold_sh_opp",
]
ALL_FEATURES = list(dict.fromkeys(CTX + CORE + HD_SCREEN + REBOUND + PP1 + OPP +
                                  CREATIVE + EXTRA_COLS))


def fit_offset_logit(X, y, offset, lam=20.0, max_iter=60):
    Xa = np.column_stack([np.ones(len(X)), X]) if X.shape[1] else np.ones((len(X), 1))
    b = np.zeros(Xa.shape[1])
    pen = np.full(Xa.shape[1], lam)
    pen[0] = 1e-4
    for _ in range(max_iter):
        z = np.clip(offset + Xa @ b, -35.0, 35.0)
        p = 1.0 / (1.0 + np.exp(-z))
        w = np.maximum(p * (1.0 - p), 1e-6)
        grad = Xa.T @ (p - y) + pen * b
        H = (Xa * w[:, None]).T @ Xa + np.diag(pen)
        try:
            step = np.linalg.solve(H, grad)
        except np.linalg.LinAlgError:
            step = np.linalg.lstsq(H, grad, rcond=None)[0]
        b_new = b - step
        if np.max(np.abs(b_new - b)) < 1e-6:
            b = b_new
            break
        b = b_new
    return b


def prep_transform(tr, te, feats):
    med = []
    Xtr_cols = []
    for c in feats:
        a = pd.to_numeric(tr[c], errors="coerce").to_numpy(float) if c in tr.columns else np.full(len(tr), np.nan)
        m = np.nanmedian(a)
        if not np.isfinite(m):
            m = 0.0
        med.append(m)
        Xtr_cols.append(np.where(np.isfinite(a), a, m))
    Xtr = np.column_stack(Xtr_cols) if Xtr_cols else np.zeros((len(tr), 0))
    Xte_cols = []
    for j, c in enumerate(feats):
        a = pd.to_numeric(te[c], errors="coerce").to_numpy(float) if c in te.columns else np.full(len(te), np.nan)
        Xte_cols.append(np.where(np.isfinite(a), a, med[j]))
    Xte = np.column_stack(Xte_cols) if Xte_cols else np.zeros((len(te), 0))
    mu = Xtr.mean(axis=0) if len(feats) else np.array([])
    sd = Xtr.std(axis=0) if len(feats) else np.array([])
    sd = np.where(sd > 1e-8, sd, 1.0)
    Xtr = np.clip((Xtr - mu) / sd, -6.0, 6.0) if len(feats) else Xtr
    Xte = np.clip((Xte - mu) / sd, -6.0, 6.0) if len(feats) else Xte
    return Xtr, Xte


def predict_prob(beta, X, offset):
    Xa = np.column_stack([np.ones(len(X)), X]) if X.shape[1] else np.ones((len(X), 1))
    return np.clip(sigmoid(offset + Xa @ beta), 0.005, 0.995)


def feats_for_arm(arm, stat):
    f = list(ARM_FEATS[arm])
    if stat == "ALL":
        f = f + ["is_pts"]
    return f


def eval_pair_hist(y, p_model, p_mkt, gid, date, seed):
    y = np.asarray(y, float)
    pm = np.asarray(p_model, float)
    pk = np.asarray(p_mkt, float)
    db = (pk - y) ** 2 - (pm - y) ** 2
    dl = (-(y * np.log(np.clip(pk, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(1 - np.clip(pk, 1e-6, 1 - 1e-6))) +
          (y * np.log(np.clip(pm, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(1 - np.clip(pm, 1e-6, 1 - 1e-6))))
    bg = boot_mean(db, gid, seed=seed + 11, direction="gt0")
    bd = boot_mean(db, date, seed=seed + 23, direction="gt0")
    lg = boot_mean(dl, gid, seed=seed + 31, direction="gt0")
    ld = boot_mean(dl, date, seed=seed + 43, direction="gt0")
    return {
        "n": int(len(y)), "hit": safe(y.mean()),
        "mean_model": safe(pm.mean()), "mean_market": safe(pk.mean()),
        "brier_model": safe(np.mean((pm - y) ** 2)),
        "brier_market": safe(np.mean((pk - y) ** 2)),
        "dBrier": safe(db.mean()), "dBrier_ci_gid": bg["ci95"], "dBrier_ci_date": bd["ci95"],
        "dBrier_p_gid": bg["p"], "dBrier_p_date": bd["p"],
        "logloss_model": safe(np.mean(-(y * np.log(np.clip(pm, 1e-6, 1 - 1e-6)) +
                                       (1 - y) * np.log(1 - np.clip(pm, 1e-6, 1 - 1e-6))))),
        "logloss_market": safe(np.mean(-(y * np.log(np.clip(pk, 1e-6, 1 - 1e-6)) +
                                         (1 - y) * np.log(1 - np.clip(pk, 1e-6, 1 - 1e-6))))),
        "dLogLoss": safe(dl.mean()), "dLogLoss_ci_gid": lg["ci95"],
        "dLogLoss_ci_date": ld["ci95"], "dLogLoss_p_gid": lg["p"], "dLogLoss_p_date": ld["p"],
    }


def eval_roi_f3(d, mask, seed):
    y = d["y"].to_numpy(float)[mask]
    ask = np.clip(d["ask"].to_numpy(float)[mask], 0.01, 0.99)
    fee = fee_taker_ceil(ask)
    cost = ask + fee
    profit = y - cost
    gid = d["gid"].astype(str).to_numpy()[mask]
    date = d["date"].astype(str).to_numpy()[mask]
    rg = boot_ratio(profit, cost, gid, seed=seed + 101, direction="gt0")
    rd = boot_ratio(profit, cost, date, seed=seed + 131, direction="gt0")
    fair = np.clip(d["fair"].to_numpy(float)[mask], 1e-4, 1 - 1e-4)
    pmod = np.clip(d["p_model"].to_numpy(float)[mask], 1e-4, 1 - 1e-4)
    db = (fair - y) ** 2 - (pmod - y) ** 2
    dl = (-(y * np.log(fair) + (1 - y) * np.log(1 - fair)) +
          (y * np.log(pmod) + (1 - y) * np.log(1 - pmod)))
    bg = boot_mean(db, gid, seed=seed + 151, direction="gt0")
    bd = boot_mean(db, date, seed=seed + 161, direction="gt0")
    lg = boot_mean(dl, gid, seed=seed + 171, direction="gt0")
    ld = boot_mean(dl, date, seed=seed + 181, direction="gt0")
    return {
        "n": int(mask.sum()), "n_dates": int(d["date"].astype(str)[mask].nunique()),
        "n_gids": int(d["gid"].astype(str)[mask].nunique()),
        "hit": safe(y.mean()), "mean_ask": safe(ask.mean()),
        "mean_fair": safe(fair.mean()), "mean_model": safe(pmod.mean()),
        "hit_minus_ask": safe((y - ask).mean()),
        "taker_roi_ceil": safe(rg["roi"]), "roi_ci_gid": rg["ci95"], "roi_ci_date": rd["ci95"],
        "p_le0_gid": rg["p_le0"], "p_le0_date": rd["p_le0"],
        "dBrier": safe(db.mean()), "dBrier_ci_gid": bg["ci95"], "dBrier_ci_date": bd["ci95"],
        "dBrier_p_gid": bg["p"], "dBrier_p_date": bd["p"],
        "dLogLoss": safe(dl.mean()), "dLogLoss_ci_gid": lg["ci95"],
        "dLogLoss_ci_date": ld["ci95"], "dLogLoss_p_gid": lg["p"], "dLogLoss_p_date": ld["p"],
        "brier_model": safe(((pmod - y) ** 2).mean()),
        "brier_market": safe(((fair - y) ** 2).mean()),
    }


def run_hist_study(hist, tests):
    results = {}
    pred_cache = {}
    for fold in FOLDS:
        fname = fold["name"]
        tr_all = hist[hist["season"].isin(fold["train"])].copy()
        te_all = hist[hist["season"] == fold["test"]].copy()
        results[fname] = {}
        for stat in STATS:
            tr_s = tr_all if stat == "ALL" else tr_all[tr_all["stat"] == stat]
            te_s = te_all if stat == "ALL" else te_all[te_all["stat"] == stat]
            tr_s = tr_s.copy()
            te_s = te_s.copy()
            if stat == "ALL":
                tr_s["is_pts"] = (tr_s["stat"] == "points").astype(float)
                te_s["is_pts"] = (te_s["stat"] == "points").astype(float)
            if len(tr_s) < 50 or len(te_s) < 10:
                results[fname][stat] = {"_error": f"insufficient rows train={len(tr_s)} test={len(te_s)}"}
                continue
            results[fname][stat] = {}
            y_tr = tr_s["y"].to_numpy(float)
            off_tr = logit(tr_s["fair_yes"].to_numpy(float))
            for arm in ARMS:
                feats = feats_for_arm(arm, stat)
                Xtr, _ = prep_transform(tr_s, te_s, feats)
                beta = fit_offset_logit(Xtr, y_tr, off_tr, lam=20.0)
                _, Xte = prep_transform(tr_s, te_s, feats)
                off_te = logit(te_s["fair_yes"].to_numpy(float))
                p_te = predict_prob(beta, Xte, off_te)
                te_s["p_model"] = p_te
                te_s["arm"] = arm
                pred_cache[(fname, stat, arm)] = te_s.copy()
                for band, lo, hi in BANDS:
                    m = (te_s["band"] == band).to_numpy()
                    if m.sum() == 0:
                        results[fname][stat][f"{band}|{arm}"] = {"n": 0}
                        continue
                    sub = te_s[m]
                    rec = eval_pair_hist(sub["y"], sub["p_model"], sub["fair_yes"],
                                         sub["gid"], sub["slate_date"],
                                         seed=SEED + 1000 + len(results[fname][stat]) * 13)
                    results[fname][stat][f"{band}|{arm}"] = rec
                    if rec["n"] >= MIN_FORMAL_N:
                        pref = f"{arm}|{fname}|{band}|{stat}"
                        add_formal(tests, pref + "|dBrier", "FBQ527_HIST_DBRIER", fname,
                                   "dBrier", rec["dBrier"], rec["dBrier_ci_gid"],
                                   rec["dBrier_ci_date"], rec["dBrier_p_gid"],
                                   rec["dBrier_p_date"], rec["n"], None,
                                   {"band": band, "stat": stat, "model": arm})
                        add_formal(tests, pref + "|dLogLoss", "FBQ527_HIST_DLL", fname,
                                   "dLogLoss", rec["dLogLoss"], rec["dLogLoss_ci_gid"],
                                   rec["dLogLoss_ci_date"], rec["dLogLoss_p_gid"],
                                   rec["dLogLoss_p_date"], rec["n"], None,
                                   {"band": band, "stat": stat, "model": arm})
        mech = pred_cache.get((fname, "ALL", "M_FULL"))
        if mech is not None and len(mech):
            tr_all_tmp = tr_all.copy()
            for c in T2735U_NEW:
                if c not in tr_all_tmp.columns:
                    tr_all_tmp[c] = np.nan
            thresh = {c: float(np.nanmedian(pd.to_numeric(tr_all_tmp[c], errors="coerce"))) if c in tr_all_tmp.columns else 0.0
                      for c in ["reb_gen_rate_10", "hd_sa_share_10", "pp1_shot_assist_index_10"]}
            te_b = mech[mech["band"] == "35_65"].copy()
            for c in thresh:
                v = pd.to_numeric(te_b[c], errors="coerce").to_numpy(float)
                ok = np.isfinite(v)
                hi = ok & (v > thresh[c])
                lo = ok & (v <= thresh[c])
                if hi.sum() >= MIN_FORMAL_N and lo.sum() >= MIN_FORMAL_N:
                    res_hi = te_b["y"].to_numpy(float)[hi] - te_b["fair_yes"].to_numpy(float)[hi]
                    res_lo = te_b["y"].to_numpy(float)[lo] - te_b["fair_yes"].to_numpy(float)[lo]
                    g = boot_two_group(res_hi, te_b["gid"].astype(str).to_numpy()[hi],
                                       res_lo, te_b["gid"].astype(str).to_numpy()[lo],
                                       seed=SEED + 5100 + len(tests) * 7, direction="gt0")
                    dt = boot_two_group(res_hi, te_b["slate_date"].astype(str).to_numpy()[hi],
                                        res_lo, te_b["slate_date"].astype(str).to_numpy()[lo],
                                        seed=SEED + 5200 + len(tests) * 7, direction="gt0")
                    results[fname].setdefault("_mechanism", {})[c] = {
                        "n_hi": int(hi.sum()), "n_lo": int(lo.sum()),
                        "resid_hi": safe(res_hi.mean()), "resid_lo": safe(res_lo.mean()),
                        "diff": safe(g["diff"]), "ci_gid": g["ci95"], "ci_date": dt["ci95"],
                        "p_gid": g["p"], "p_date": dt["p"],
                    }
                    add_formal(tests, f"{fname}|35_65|ALL|mechanism_{c}_hi_lo",
                               "FBQ527_HIST_MECH", fname, f"resid_{c}_hi_lo",
                               g["diff"], g["ci95"], dt["ci95"], g["p"], dt["p"],
                               int(hi.sum()), int(lo.sum()),
                               {"note": "mean(y-fair) high minus low feature quantile; train median split",
                                "n_dates": int(te_b["slate_date"].astype(str).nunique())})
    return results, pred_cache


def add_rule_features(f3, hist_tr):
    tr = hist_tr[hist_tr["stat"] == "points"].copy()
    q = {}
    for c in ["reb_gen_rate_10", "hd_sa_share_10", "netfront_screen_index_10",
              "pp1_shot_assist_index_10", "opp_reb_allow_rate_10", "sog60_10"]:
        v = pd.to_numeric(tr[c], errors="coerce").to_numpy(float) if c in tr.columns else np.array([])
        v = v[np.isfinite(v)]
        q[c] = float(np.quantile(v, 0.70)) if len(v) else 0.0
        q["med_" + c] = float(np.quantile(v, 0.50)) if len(v) else 0.0
    f3 = f3.copy()
    reb = pd.to_numeric(f3["reb_gen_rate_10"], errors="coerce").to_numpy(float)
    hd = pd.to_numeric(f3["hd_sa_share_10"], errors="coerce").to_numpy(float)
    nf = pd.to_numeric(f3["netfront_screen_index_10"], errors="coerce").to_numpy(float)
    pp1 = pd.to_numeric(f3["pp1_shot_assist_index_10"], errors="coerce").to_numpy(float)
    opp = pd.to_numeric(f3["opp_reb_allow_rate_10"], errors="coerce").to_numpy(float)
    vol = pd.to_numeric(f3["sog60_10"], errors="coerce").to_numpy(float)
    f3["mask_rule_reb_pp1"] = (reb >= q["reb_gen_rate_10"]) & (pp1 >= q["med_pp1_shot_assist_index_10"])
    f3["mask_rule_hd_screen"] = (hd >= q["hd_sa_share_10"]) & (nf >= q["med_netfront_screen_index_10"])
    f3["mask_rule_weak_opp"] = (opp >= q["med_opp_reb_allow_rate_10"]) & (vol >= q["med_sog60_10"])
    return f3, q


def run_f3_study(f3, hist, tests):
    hist25 = hist[hist["season"].isin(ALL_HIST_SEASONS)].copy()
    f3 = f3.copy()
    trp = hist25[hist25["stat"] == "points"].copy()
    trp["is_pts"] = 1.0
    f3["is_pts"] = 1.0
    f3, rule_q = add_rule_features(f3, hist25)
    for arm in ARMS:
        feats = feats_for_arm(arm, "points")
        Xtr, Xte = prep_transform(trp, f3, feats)
        beta = fit_offset_logit(Xtr, trp["y"].to_numpy(float),
                                logit(trp["fair_yes"].to_numpy(float)), lam=20.0)
        f3[f"p_{arm}"] = predict_prob(beta, Xte, logit(f3["fair"].to_numpy(float)))
    out = {"models": {}, "rules": rule_q, "primary_tag": "M_FULL"}
    for tag in ARMS:
        f3["p_model"] = f3[f"p_{tag}"]
        out["models"][tag] = {}
        for band, lo, hi in BANDS:
            bd = f3[f3["band"] == band].copy().reset_index(drop=True)
            out["models"][tag][band] = {"_band_n": int(len(bd))}
            if len(bd) == 0:
                continue
            fee = fee_taker_ceil(bd["ask"].to_numpy(float))
            edge = bd["p_model"].to_numpy(float) - bd["ask"].to_numpy(float) - fee
            masks = {
                "ALL_YES": np.ones(len(bd), bool),
                "POS_EDGE": edge > 0,
                "TOP_EDGE_20": edge >= np.quantile(edge, 0.80) if len(bd) >= 5 else np.zeros(len(bd), bool),
                "TOP_EDGE_10": edge >= np.quantile(edge, 0.90) if len(bd) >= 5 else np.zeros(len(bd), bool),
                "RULE_REB_PP1": bd["mask_rule_reb_pp1"].to_numpy(bool),
                "RULE_HD_SCREEN": bd["mask_rule_hd_screen"].to_numpy(bool),
                "RULE_WEAK_OPP": bd["mask_rule_weak_opp"].to_numpy(bool),
            }
            for arm_name in F3_ARMS:
                m = masks[arm_name]
                if m.sum() == 0:
                    out["models"][tag][band][arm_name] = {"n": 0}
                    continue
                rec = eval_roi_f3(bd, m, seed=SEED + 8000 + len(out["models"]) * 17 +
                                  len(bd) * 3 + len(arm_name))
                out["models"][tag][band][arm_name] = rec
                if rec["n"] >= MIN_FORMAL_N:
                    pref = f"{tag}|F3|{band}|{arm_name}"
                    add_formal(tests, pref + "|taker_roi_ceil", "FBQ527_F3_TAKER_ROI", "F3",
                               "taker_roi_ceil", rec["taker_roi_ceil"], rec["roi_ci_gid"],
                               rec["roi_ci_date"], rec["p_le0_gid"], rec["p_le0_date"],
                               rec["n"], None,
                               {"band": band, "arm": arm_name, "model": tag,
                                "n_dates": rec["n_dates"]})
                    add_formal(tests, pref + "|dBrier", "FBQ527_F3_DBRIER", "F3",
                               "dBrier", rec["dBrier"], rec["dBrier_ci_gid"],
                               rec["dBrier_ci_date"], rec["dBrier_p_gid"],
                               rec["dBrier_p_date"], rec["n"], None,
                               {"band": band, "arm": arm_name, "model": tag,
                                "n_dates": rec["n_dates"]})
                    add_formal(tests, pref + "|dLogLoss", "FBQ527_F3_DLL", "F3",
                               "dLogLoss", rec["dLogLoss"], rec["dLogLoss_ci_gid"],
                               rec["dLogLoss_ci_date"], rec["dLogLoss_p_gid"],
                               rec["dLogLoss_p_date"], rec["n"], None,
                               {"band": band, "arm": arm_name, "model": tag,
                                "n_dates": rec["n_dates"]})
    out["f3_band_counts"] = {band: {"n_all_yes": int((f3["band"] == band).sum()),
                                    "n_dates": int(f3.loc[f3["band"] == band, "date"].nunique())}
                             for band, _, _ in BANDS}
    return out, f3


def run_maker_sim(f3, tests):
    sim = importlib.util.spec_from_file_location("maker_fill_simulator", SIM_PATH)
    msim = importlib.util.module_from_spec(sim)
    sim.loader.exec_module(msim)
    out = {"available": False, "source": "fbq404_work/shadow_sim.parquet",
           "raw_shadow_quotes_db_used": False}
    try:
        sdf = msim.standardize_shadow_cache(SHADOW_SIM)
    except Exception as e:
        out["error"] = str(e)
        return out
    sdf = sdf[(sdf["sport"].astype(str) == "NHL") &
              (sdf["series"].astype(str) == "KXNHLPTS") &
              (sdf["side"].astype(str) == "yes")].copy()
    sdf["slate_date"] = sdf["slate_date"].astype(str)
    sdf = sdf[~sdf["slate_date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    if "ticker" in f3.columns:
        fcols = ["ticker", "p_M_FULL", "reb_gen_rate_10", "hd_sa_share_10",
                 "pp1_shot_assist_index_10", "opp_reb_allow_rate_10",
                 "mask_rule_reb_pp1", "mask_rule_hd_screen", "mask_rule_weak_opp"]
        fsub = f3[[c for c in fcols if c in f3.columns]].drop_duplicates("ticker")
        sdf = sdf.merge(fsub, on="ticker", how="left")
        out["panel_shadow_overlap_rows"] = int(sdf["p_M_FULL"].notna().sum()) if "p_M_FULL" in sdf else 0
        out["panel_shadow_overlap_frac"] = safe(out["panel_shadow_overlap_rows"] / max(len(sdf), 1))
    out["available"] = True
    out["n_rows_nhl_pts_yes"] = int(len(sdf))
    out["n_tickers"] = int(sdf["ticker"].nunique()) if len(sdf) else 0
    out["n_gids"] = int(sdf["gid"].nunique()) if len(sdf) else 0
    out["n_dates"] = int(sdf["slate_date"].nunique()) if len(sdf) else 0
    out["dates"] = sorted(sdf["slate_date"].unique().tolist()) if len(sdf) else []
    out["too_short_15d"] = bool(out["n_dates"] < 15)
    out["bands"] = {}
    for band, lo, hi in BANDS:
        sub = sdf[(sdf["ask"] >= lo) & (sdf["ask"] <= hi)].copy().reset_index(drop=True)
        bcombo = {"n": int(len(sub)), "n_dates": int(sub["slate_date"].nunique()) if len(sub) else 0,
                  "posting": {}}
        if len(sub) == 0:
            out["bands"][band] = bcombo
            continue
        arms = {"ALL_YES": np.ones(len(sub), bool)}
        if "mask_rule_reb_pp1" in sub:
            arms["RULE_REB_PP1"] = sub["mask_rule_reb_pp1"].fillna(False).to_numpy(bool)
            arms["RULE_HD_SCREEN"] = sub["mask_rule_hd_screen"].fillna(False).to_numpy(bool)
            arms["RULE_WEAK_OPP"] = sub["mask_rule_weak_opp"].fillna(False).to_numpy(bool)
        for post, Lcol, Fcol in [("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")]:
            pout = {}
            for arm_name, amask in arms.items():
                s = sub[amask].copy().reset_index(drop=True)
                if len(s) == 0:
                    pout[arm_name] = {"n": 0}
                    continue
                cs = msim.cell_stats(s, Lcol, Fcol, B=B_BOOT,
                                     seed=SEED + 13000 + len(arm_name) * 7 + len(s) * 3,
                                     rate=FEE_MAKER)
                rec = {
                    "n": int(len(s)),
                    "n_fill": int(cs["point"].get("n_fill", 0)),
                    "fill_rate": safe(cs["point"].get("fill_rate")),
                    "y_all": safe(cs["point"].get("y_all")),
                    "y_fill": safe(cs["point"].get("y_fill")),
                    "adverse_vs_all": safe(cs["point"].get("adverse_vs_all")),
                    "adverse_vs_unfilled": safe(cs["point"].get("adverse_vs_unfilled")),
                    "roi_fill_ceil": safe(cs["point"].get("roi_fill_ceil")),
                    "roi_uncond_ceil": safe(cs["point"].get("roi_uncond_ceil")),
                    "mean_L": safe(cs["point"].get("close_price")),
                    "ci_gid_roi_fill": cs.get("ci_gid", {}).get("roi_fill_ceil"),
                    "ci_date_roi_fill": cs.get("ci_date", {}).get("roi_fill_ceil"),
                    "ci_gid_adverse_vs_all": cs.get("ci_gid", {}).get("adverse_vs_all"),
                    "ci_date_adverse_vs_all": cs.get("ci_date", {}).get("adverse_vs_all"),
                }
                nf = rec["n_fill"]
                if nf >= 5:
                    filled = s[s[Fcol].astype(bool)].copy()
                    Lf = filled[Lcol].to_numpy(float)
                    cost = Lf + fee_maker_ceil(Lf)
                    profit = filled["hit"].to_numpy(float) - cost
                    rg = boot_ratio(profit, cost, filled["gid"].astype(str).to_numpy(),
                                    seed=SEED + 14000 + nf % 97, direction="gt0")
                    rd = boot_ratio(profit, cost, filled["slate_date"].astype(str).to_numpy(),
                                    seed=SEED + 14100 + nf % 97, direction="gt0")
                    rec["maker_roi_fill_ceil"] = safe(rg["roi"])
                    rec["maker_roi_ci_gid"] = rg["ci95"]
                    rec["maker_roi_ci_date"] = rd["ci95"]
                    rec["maker_p_le0_gid"] = rg["p_le0"]
                    rec["maker_p_le0_date"] = rd["p_le0"]
                    add_formal(tests, f"M_FULL|F3|{band}|{arm_name}|maker_{post}_roi_ceil",
                               "FBQ527_F3_MAKER_ROI", "F3", f"maker_{post}_roi_ceil",
                               rg["roi"], rg["ci95"], rd["ci95"], rg["p_le0"], rd["p_le0"],
                               nf, len(s),
                               {"band": band, "arm": arm_name, "model": "M_FULL",
                                "posting": post, "n_dates": int(s["slate_date"].nunique()),
                                "n_fill": nf})
                if arm_name != "ALL_YES" and nf >= 5:
                    try:
                        arm_mask_full = arms[arm_name]
                        red = boot_as_reduction(sub, arm_mask_full, Fcol, "gid",
                                                seed=SEED + 15000 + nf % 97)
                        redd = boot_as_reduction(sub, arm_mask_full, Fcol, "slate_date",
                                                 seed=SEED + 15100 + nf % 97)
                        rec["as_reduction_vs_band"] = safe(red.get("est"))
                        rec["as_reduction_ci_gid"] = red.get("ci95")
                        rec["as_reduction_ci_date"] = redd.get("ci95")
                        rec["as_reduction_p_gid"] = red.get("p")
                        if red.get("est") is not None:
                            add_formal(tests, f"M_FULL|F3|{band}|{arm_name}|as_reduction_{post}",
                                       "FBQ527_F3_MAKER_AS", "F3", f"as_reduction_{post}",
                                       red.get("est"), red.get("ci95"), redd.get("ci95"),
                                       red.get("p"), redd.get("p"), nf, len(sub),
                                       {"band": band, "arm": arm_name, "model": "M_FULL",
                                        "posting": post, "n_dates": int(sub["slate_date"].nunique()),
                                        "n_fill": nf})
                    except Exception:
                        pass
                pout[arm_name] = rec
            bcombo["posting"][post] = pout
        out["bands"][band] = bcombo
    log(f"Maker sim: NHL PTS YES rows={out['n_rows_nhl_pts_yes']}, dates={out['n_dates']} (<15 diagnostic)")
    return out


def test_pass(t, require_dates=None):
    if t is None:
        return False
    if not t.get("est") or t.get("est") <= 0:
        return False
    cg = t.get("ci_gid") or [None, None]
    cd = t.get("ci_date") or [None, None]
    if cg[0] is None or cd[0] is None or cg[0] <= 0 or cd[0] <= 0:
        return False
    qg = t.get("q_bh_p_gid")
    qd = t.get("q_bh_p_date")
    if qg is None or qd is None or qg > 0.05 or qd > 0.05:
        return False
    if require_dates is not None:
        nd = (t.get("extra") or {}).get("n_dates")
        if nd is None or nd < require_dates:
            return False
    return True


def compute_gates(results, tests):
    by_id = {t["id"]: t for t in tests}
    deploy_hits = []
    edge_hits = []
    as_hits = []
    maker_only_hits = []
    seen = set()
    for t in tests:
        parts = t["id"].split("|")
        if len(parts) < 5:
            continue
        arm, fold, band, stat, metric = parts[:5]
        if fold in ("F1", "F2") and metric in ("dBrier", "dLogLoss"):
            t1 = by_id.get(f"{arm}|F1|{band}|{stat}|{metric}")
            t2 = by_id.get(f"{arm}|F2|{band}|{stat}|{metric}")
            if test_pass(t1) and test_pass(t2) and (t1.get("n_a") or 0) >= MIN_FORMAL_N and (t2.get("n_a") or 0) >= MIN_FORMAL_N:
                key = (arm, band, stat, metric)
                if key not in seen:
                    seen.add(key)
                    deploy_hits.append({
                        "model": arm, "band": band, "stat": stat, "metric": metric,
                        "F1_est": t1["est"], "F2_est": t2["est"],
                        "F1_n": t1["n_a"], "F2_n": t2["n_a"],
                        "F1_q": t1.get("q_bh_p_gid"), "F2_q": t2.get("q_bh_p_gid"),
                    })
    for t in tests:
        if t.get("family") == "FBQ527_F3_MAKER_AS" and test_pass(t):
            rec = {"id": t["id"], "est": t["est"], "n_a": t["n_a"],
                   "n_dates": (t.get("extra") or {}).get("n_dates"),
                   "q_bh_gid": t.get("q_bh_p_gid")}
            if (t.get("n_a") or 0) >= 20:
                as_hits.append(rec)
    for t in tests:
        parts = t["id"].split("|")
        if len(parts) < 5:
            continue
        arm, fold, band, arm_f3, metric = parts[:5]
        if fold in ("F1", "F2") or metric not in ("dBrier", "dLogLoss"):
            continue
        hist_ok = all(
            test_pass(by_id.get(f"{arm}|F1|{band}|{stat}|{m}")) and
            test_pass(by_id.get(f"{arm}|F2|{band}|{stat}|{m}")) and
            (by_id.get(f"{arm}|F1|{band}|{stat}|{m}", {}).get("n_a") or 0) >= MIN_FORMAL_N and
            (by_id.get(f"{arm}|F2|{band}|{stat}|{m}", {}).get("n_a") or 0) >= MIN_FORMAL_N
            for stat in ("ALL", "points", "sog") for m in ("dBrier", "dLogLoss")
        )
        if not hist_ok:
            continue
        f3_taker = by_id.get(f"{arm}|F3|{band}|{arm_f3}|taker_roi_ceil")
        f3_maker = [tb for tb in tests
                    if tb.get("family") == "FBQ527_F3_MAKER_ROI" and
                    tb["id"].startswith(f"{arm}|F3|{band}|{arm_f3}|maker_")]
        taker_ok = test_pass(f3_taker, require_dates=15)
        maker_ok = any(test_pass(tb, require_dates=15) for tb in f3_maker)
        if taker_ok or maker_ok:
            edge_hits.append({
                "model": arm, "band": band, "arm": arm_f3,
                "F3_route": "taker" if taker_ok else "maker",
                "F3_est": (f3_taker or {}).get("est") if taker_ok else
                          next((tb.get("est") for tb in f3_maker if test_pass(tb, require_dates=15)), None),
            })
        for tb in f3_maker:
            if test_pass(tb, require_dates=15):
                maker_only_hits.append({"id": tb["id"], "est": tb["est"]})
    f3_gate = bool((results.get("data_coverage", {}) or {}).get("f3_coverage_gate"))
    EDGE = bool(len(edge_hits) > 0 and f3_gate)
    DEPLOYABLE_FIX = bool(len(deploy_hits) > 0 or len(as_hits) > 0)
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    return {
        "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX, "verdict": verdict,
        "edge_hits": edge_hits, "deployable_hits": deploy_hits,
        "maker_as_hits": as_hits, "maker_roi_hits_15d": maker_only_hits,
        "f3_coverage_gate": f3_gate,
        "note": ("F3 EDGE gate requires n_dates>=15 on the KXNHLPTS cell; KXNHLPTS "
                 "covers 14 ET dates in Dec-2026, and KXNHLSOG has zero F3 quotes/results."),
    }


def run_frozen_eval(f3, pcol, variant):
    log("running frozen_evaluator + blind_recompute on primary F3 taker rows ...")
    fsum = {"preds_rows": 0, "variant": variant}
    blind = None
    try:
        sub = f3[f3["band"] == "35_65"].copy()
        if len(sub) < 40:
            sub = f3.copy()
        if len(sub) < 40:
            fsum["error"] = "fewer than 40 primary rows"
            return fsum, blind
        pdf = pd.DataFrame({
            "outcome": sub["y"].astype(int).to_numpy(),
            "p_market": np.clip(sub["ask"].to_numpy(float), 0.01, 0.99),
            "p_model": np.clip(sub[pcol].to_numpy(float), 0.005, 0.995),
            "p_close": np.clip(sub["fair"].to_numpy(float), 0.005, 0.995),
            "date": sub["date"].astype(str).to_numpy(),
            "gid": sub["gid"].astype(str).to_numpy(),
            "split": "F3_OOS",
        })
        fsum["preds_rows"] = int(len(pdf))
        fsum["n_dates"] = int(sub["date"].nunique())
        pdf.to_csv(TMP_PREDS, index=False)
        cmd = ["python3", FROZEN_EVAL, "eval", "--preds", TMP_PREDS,
               "--study-id", "FBQ527", "--variant-id", variant,
               "--family", "fbq527_nhl_custom_rebound_creation_netfront_screen_sog_pts", "--status", "discard",
               "--liquidity", "taker", "--stake", "dollar", "--no-log", "--out", TMP_EVAL]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if os.path.exists(TMP_EVAL):
            raw = json.load(open(TMP_EVAL))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "n_priced", "hit_rate", "roi_pre_fee", "roi_post_fee",
                    "p_value_roi_post_fee_le0", "brier_model", "brier_market",
                    "brier_skill_vs_market", "log_loss"]
            fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: fsum["metrics"].get(k) for k in
                       ["n", "hit_rate", "roi_post_fee", "brier_model"]
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(TMP_CLAIM, "w"))
            bcmd = ["python3", BLIND_RECOMPUTE, "--preds", TMP_PREDS,
                    "--claimed", TMP_CLAIM, "--tol", "0.01", "--min-n", "40",
                    "--liquidity", "taker", "--stake", "dollar", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-600:],
                    "stderr": br.stderr[-300:], "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-600:],
                      "stderr": br.stderr[-300:], "code": br.returncode}
            if isinstance(bj, dict):
                blind = {k: bj.get(k) for k in
                         ["result", "tol", "n_recomputed", "split", "comparisons",
                          "blocks", "notes"] if k in bj}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
    except Exception as e:
        fsum["error"] = str(e)
    finally:
        for pth in (TMP_PREDS, TMP_EVAL, TMP_CLAIM):
            try:
                os.remove(pth)
            except Exception:
                pass
    log("frozen_evaluator + blind_recompute done; temp files deleted")
    return fsum, blind


def fmt(x, nd=4):
    if x is None:
        return "-"
    try:
        return f"{float(x):.{nd}f}"
    except Exception:
        return str(x)


def ci_txt(ci, nd=4):
    if not ci or ci[0] is None or ci[1] is None:
        return "-"
    return f"[{fmt(ci[0], nd)}, {fmt(ci[1], nd)}]"


def write_report(res):
    L = []
    L.append("# FBQ-527 — NHL Custom Stat: High-Danger Rebound-Creation, Net-Front Screen & PP1 Shot-Assist Index -> 35-65c SOG/PTS YES Hidden Locks")
    L.append("")
    L.append(f"- Study: **{STUDY}**; generated: {res['generated']}; seed: {SEED}; bootstrap B: {B_BOOT}.")
    L.append(f"- Verdict: **{res['gates']['verdict']}** (EDGE={res['gates']['EDGE']}, DEPLOYABLE_FIX={res['gates']['DEPLOYABLE_FIX']}).")
    L.append("")
    L.append("## 1. Data & coverage")
    L.append("")
    cov = res["data_coverage"]
    L.append(f"- `fs_nhl_base.parquet` is absent in this workspace and raw `data/raw/nhl_pbp` is archived/offloaded. Canonical panel used: `fs_nhl_dataset.parquet` ({cov['dataset_rows']:,} rows; derived per-player PBP Corsi/Fenwick/on-ice Corsi and PP/TOI usage) + `fs_nhl_contracts_features.parquet` + `data/raw/nhl_box/*.json` ({cov['box_files_scanned']} files).")
    L.append(f"- `data/odds_hist.db` opened strictly read-only (`?mode=ro`) for auditing only: `{json.dumps(cov.get('odds_hist_readonly_audit', {}))}`.")
    L.append(f"- Historical F1/F2 real-vig consensus YES contracts (2023-24..2025-26): **{cov['hist_rows_after_filters']:,}** rows after filters; bands: {cov['hist_band_counts']}; by season/stat/band: `{json.dumps(cov['hist_rows_by_season_stat_band'])[:500]}`.")
    L.append(f"- Historical filters: Nov 28-29 excluded={cov['hist_filters']['nov_28_29_excluded']}, books<2 excluded={cov['hist_filters']['books_lt2_excluded']}, ask/vig/fair excluded={cov['hist_filters']['ask_vig_fair_excluded']}; `translated_main_fair` rows used = **0**; ask is real-vig book decimal odds (1/over_decimal), fair is de-vigged `market_p`.")
    L.append(f"- F3 Dec-2026 real Kalshi (`quote_time_log` + `results.jsonl`): global joined Dec rows={cov['global_f3']['quote_time_log_dec_rows_joined']:,}, ticker-sides={cov['global_f3']['quote_time_log_dec_ticker_sides']:,}, ET dates={cov['global_f3']['quote_time_log_dec_et_dates']} ({cov['global_f3']['quote_time_log_dec_min']}..{cov['global_f3']['quote_time_log_dec_max']}); results Dec rows={cov['results_dec']['results_dec_rows']:,}, Dec tickers={cov['results_dec']['results_dec_tickers']:,}, Dec ET dates={cov['results_dec']['results_dec_et_dates']}. **Global F3 coverage gate (15+ dates, 23k+ ticker-sides) = {cov['f3_coverage_gate']}**.")
    L.append(f"- **KXNHLSOG has zero quote/results in the Dec-2026 F3 store** (series audit `{json.dumps(cov['global_f3']['series_joined_counts'])}`); F3 SOG is structurally unavailable and F3 is **KXNHLPTS-only**.")
    L.append(f"- F3 KXNHLPTS YES legs: paired tickers={cov['f3_nhl']['paired_tickers_after_both_sides']}, box-matched={cov['f3_nhl']['box_matched_tickers']}, DNP/unmatched excluded={cov['f3_nhl']['dnp_or_unmatched_excluded']}, box-vs-result agreement={fmt(cov['f3_nhl']['box_outcome_agreement'],4)}, legs after ask/spread={cov['f3_nhl']['legs_after_ask_spread']:,} over **{cov['f3_nhl']['legs_dates']} ET dates**; bands={cov['f3_nhl']['legs_band_counts']}. KXNHLPTS has **14 ET dates (<15)**; per-cell EDGE gate requires >=15 dates.")
    L.append(f"- F3 DNP/unmatched excluded: {cov['f3_nhl']['dnp_or_unmatched_excluded']}; spread<=0.05 both sides; exact ceil taker fee applied to ROI. `fbq404_work/shadow_sim.parquet` used for maker sim (raw `shadow_quotes.db` offloaded).")
    L.append("")
    L.append("## 2. Pre-tip causal custom features (t2735u creative candidates)")
    L.append("")
    L.append("- Rolling prior-game outcomes (strictly shifted before window, zero same-game leakage): Corsi/Fenwick volume `icf60_5/10/20`, `iff60_5/10/20`, `oncf60_10`, `onca60_10`, shot rate `sog60_5/10/20`; PP/TOI priors `pp_share_prior`, `pp_toi_prior`, `pp_unit_prior`, `pp_unit_seconds_prior`, `toi_prior`.")
    L.append("- **High-danger shot-attempt share proxy**: `hd_sa_share_W = cf_share_W * iff_share_W` (on-ice Corsi-for share x unblocked-attempt share, W=5/10/20), `hd_share_mom_5_20`, `hd_quality_proxy_10 = iff_share_10 * iff60_10`.")
    L.append("- **Net-front screen / traffic index**: `netfront_screen_index_W = blocked_att60_W = 60*(icf-iff)/toi_W` (blocked shot attempts per 60 = net-front traffic/screen proxy), `netfront_screen_mom_5_20`.")
    L.append("- **Rebound-generation rate**: `reb_gen_rate_W = iff60_W * (1 - sh_recent_W)` (unblocked attempt volume x non-goal/rebound likelihood; W=5/10/20), `rebound_momentum_5_20`, `miss_goal_proxy_10 = iff60_10 - goals60_10`, `shot_volume_x_reb`, `screen_x_reb`, `reb_x_cold`.")
    L.append("- **PP1 shot-assist efficiency**: `pp1_assist_rate_10 = pp_share_prior * assist_rate60_prior`, `pp1_assist_rate_3`, `pp1_shot_assist_index_10 = pp_share_prior*(assist_rate60_prior + 0.5*sog_rate60_prior)`, `pp1_x_sog`, `pp1_x_reb`, `pp1_x_hd`, `pp1_x_netfront`, `toi_x_hd`, `miss_goal_x_pp`.")
    L.append("- **Opponent goalie/team rebound-allowance rate**: `opp_ca10` (box 2026-27 CA proxy scaled from league CA/SOG ratio), `opp_sog_a10`, `opp_sv10`, `opp_pen10`, `opp_reb_allow_rate_10 = (opp_ca10 - opp_sog_a10)/opp_ca10`, `opp_reb_allow_x_sog`, `opp_reb_allow_x_hd`, `opp_reb_allow_x_reb`, `opp_ca_x_hd`, `pp1_x_opp_ca`.")
    L.append(f"- 20 t2735u creative candidate variables: `{', '.join(T2735U_NEW)}`.")
    L.append(f"- Feature finite coverage — hist: `{json.dumps(res['feature_coverage']['hist'])}`; F3: `{json.dumps(res['feature_coverage']['f3'])}`.")
    L.append("- Note: raw PBP event files are archived, so high-danger/rebound/net-front indices use derived PBP Corsi/Fenwick/on-ice Corsi and box fields. 2026-27 derived Corsi fields stop at 2026-10-20; F3 Dec games use box-updated SOG/points/TOI/PP/usage priors (disclosed).")
    L.append("")
    L.append("## 3. F1/F2 OOS probability results (real-vig consensus, vs B1_market_close)")
    L.append("")
    L.append("B1_market_close = de-vigged closing fair `market_p`. dBrier / dLogLoss > 0 means model beats B1. All formal cells n>=20; band 35-65c YES.")
    by_id = {t["id"]: t for t in res["formal_tests"]}
    for fname in ("F1", "F2"):
        L.append("")
        L.append(f"### {fname}")
        L.append("")
        L.append("| Stat | Band | Model | n | hit | mean B1 | mean model | dBrier | dBrier CI(gid) | dLogLoss | dLL CI(gid) | q_bh dBrier |")
        L.append("|---|---|---|---:|---:|---:|---:|---:|---|---:|---|---:|")
        for stat in STATS:
            fr = res["hist_results"].get(fname, {}).get(stat, {})
            for band, _, _ in BANDS:
                for arm in ARMS:
                    r = fr.get(f"{band}|{arm}")
                    if not r or r.get("n", 0) == 0:
                        continue
                    q = (by_id.get(f"{arm}|{fname}|{band}|{stat}|dBrier", {}) or {}).get("q_bh_p_gid")
                    L.append(f"| {stat} | {band} | {arm} | {r['n']:,} | {fmt(r.get('hit'),4)} | "
                             f"{fmt(r.get('mean_market'),4)} | {fmt(r.get('mean_model'),4)} | "
                             f"{fmt(r.get('dBrier'),5)} | {ci_txt(r.get('dBrier_ci_gid'),5)} | "
                             f"{fmt(r.get('dLogLoss'),5)} | {ci_txt(r.get('dLogLoss_ci_gid'),5)} | {fmt(q,3)} |")
    L.append("")
    L.append("### Historical mechanism tests (OOS residual y - fair, high minus low train-median feature split)")
    L.append("")
    L.append("| Fold | Feature | n_hi | n_lo | resid_hi | resid_lo | diff | CI(gid) | q_bh |")
    L.append("|---|---|---:|---:|---:|---:|---:|---|---:|")
    for fname in ("F1", "F2"):
        for c, r in (res["hist_results"].get(fname, {}).get("_mechanism", {}) or {}).items():
            q = (by_id.get(f"{fname}|35_65|ALL|mechanism_{c}_hi_lo", {}) or {}).get("q_bh_p_gid")
            L.append(f"| {fname} | {c} | {r['n_hi']} | {r['n_lo']} | {fmt(r['resid_hi'],4)} | "
                     f"{fmt(r['resid_lo'],4)} | {fmt(r['diff'],4)} | {ci_txt(r['ci_gid'],4)} | {fmt(q,3)} |")
    L.append("")
    L.append("## 4. F3 Dec-2026 real Kalshi KXNHLPTS YES results (exact ceil taker fees, spread<=0.05, 35-65c)")
    L.append("")
    L.append(f"- F3 band counts: `{json.dumps(res['f3_study']['f3_band_counts'])}`; rule thresholds: `{json.dumps({k: safe(v,4) for k,v in res['f3_study']['rules'].items()})}`.")
    L.append("- KXNHLSOG has zero F3 quotes/results; F3 is KXNHLPTS-only, 14 ET dates (<15 per-cell EDGE date gate).")
    for tag in ARMS:
        L.append("")
        L.append(f"### Model {tag}")
        L.append("")
        L.append("| Band | Arm | n | dates | hit | mean ask | mean fair | mean model | taker ROI ceil | ROI CI(gid) | ROI CI(date) | dBrier | q_bh ROI |")
        L.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|")
        for band, _, _ in BANDS:
            fr = res["f3_study"]["models"][tag][band]
            for arm_name in F3_ARMS:
                r = fr.get(arm_name)
                if not r or r.get("n", 0) == 0:
                    continue
                q = (by_id.get(f"{tag}|F3|{band}|{arm_name}|taker_roi_ceil", {}) or {}).get("q_bh_p_gid")
                L.append(f"| {band} | {arm_name} | {r['n']} | {r.get('n_dates',0)} | {fmt(r.get('hit'),4)} | "
                         f"{fmt(r.get('mean_ask'),4)} | {fmt(r.get('mean_fair'),4)} | {fmt(r.get('mean_model'),4)} | "
                         f"{fmt(r.get('taker_roi_ceil'),4)} | {ci_txt(r.get('roi_ci_gid'),4)} | "
                         f"{ci_txt(r.get('roi_ci_date'),4)} | {fmt(r.get('dBrier'),5)} | {fmt(q,3)} |")
    L.append("")
    L.append("## 5. Fill-conditional maker simulation (shadow_sim.parquet — diagnostic)")
    L.append("")
    mk = res["maker_sim"]
    if mk.get("available"):
        L.append(f"- Source `{mk.get('source')}` (raw `shadow_quotes.db` offloaded/absent; read-only cache used): NHL KXNHLPTS YES rows={mk.get('n_rows_nhl_pts_yes')}, tickers={mk.get('n_tickers')}, gids={mk.get('n_gids')}, ET dates={mk.get('n_dates')} ({', '.join(mk.get('dates', []))}); too_short_15d=**{mk.get('too_short_15d')}**.")
        L.append("- Fill rule: strict `min_side_ask_pretip <= L`; maker fee `ceil(0.0175*p*(1-p)*100)/100`; `E[y | fill]` and adverse selection priced.")
        L.append("")
        L.append("| Band | Posting | Arm | n | n_fill | fill rate | y_all | y_fill | AS vs all (y_fill-y_all) | AS CI(gid) | maker ROI fill ceil | ROI CI(gid) | CI dates |")
        L.append("|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|---|---|")
        for band, _, _ in BANDS:
            bc = mk.get("bands", {}).get(band, {})
            for post in ("bid", "bid1c"):
                for arm_name, r in (bc.get("posting", {}).get(post, {}) or {}).items():
                    if not r or r.get("n", 0) == 0:
                        continue
                    L.append(f"| {band} | {post} | {arm_name} | {r.get('n')} | {r.get('n_fill')} | "
                             f"{fmt(r.get('fill_rate'),3)} | {fmt(r.get('y_all'),4)} | {fmt(r.get('y_fill'),4)} | "
                             f"{fmt(r.get('adverse_vs_all'),4)} | {ci_txt(r.get('ci_gid_adverse_vs_all'),4)} | "
                             f"{fmt(r.get('roi_fill_ceil'),4)} | {ci_txt(r.get('ci_gid_roi_fill'),4)} | "
                             f"{ci_txt(r.get('ci_date_roi_fill'),4)} |")
    else:
        L.append(f"- Maker sim unavailable: {mk.get('error')}")
    L.append("")
    L.append("## 6. Multiplicity, gates & verdict")
    L.append("")
    fs = res["formal_summary"]
    L.append(f"- Formal tests={fs['n_tests']}, BH q<=0.05 (gid)={fs['n_q_bh_gid_le05']}, BH q<=0.05 (date)={fs['n_q_bh_date_le05']}, Holm<=0.05 (gid)={fs['n_holm_gid_le05']}, Holm<=0.05 (date)={fs['n_holm_date_le05']}; B={B_BOOT} gid/ET-date clustered.")
    g = res["gates"]
    L.append(f"- **EDGE gate -> {'PASS' if g['EDGE'] else 'FAIL'}**: needs F1 & F2 OOS beat B1_market_close (Brier+log-loss, clustered CI, BH q<=0.05) AND positive net-of-fee real-ask taker or fill-conditional maker ROI on 15+ ET dates Dec-2026 F3; edge_hits={len(g['edge_hits'])}; global F3 coverage gate={g['f3_coverage_gate']}.")
    L.append(f"- **DEPLOYABLE FIX gate -> {'PASS' if g['DEPLOYABLE_FIX'] else 'FAIL'}**: strictly beats B1_market_close on F1 & F2 OOS Brier/log-loss (or fill-conditional AS reduction) with BH q<=0.05; deployable_hits={len(g['deployable_hits'])}, maker_as_hits={len(g['maker_as_hits'])}.")
    L.append(f"- **Verdict: {g['verdict']}**.")
    if g.get("deployable_hits"):
        L.append("- Deployable hit keys: " + "; ".join(sorted({f"{h['model']}|{h['band']}|{h['stat']}|{h['metric']}" for h in g["deployable_hits"]})))
    L.append("")
    L.append("## 7. Frozen evaluator + blind recompute")
    L.append("")
    L.append(f"- Primary row variant: `{res['frozen_evaluator'].get('variant')}` ({res['frozen_evaluator'].get('preds_rows')} rows, {res['frozen_evaluator'].get('n_dates')} dates).")
    L.append(f"- frozen_evaluator: `{json.dumps(res['frozen_evaluator'].get('metrics', {}), default=str)[:700]}`")
    L.append(f"- blind_recompute: `{json.dumps(res['blind_recompute'], default=str)[:700]}`")
    L.append("")
    L.append("## 8. Guardrail audit")
    L.append("")
    L.append("- `translated_main_fair` / synthetic-ask rows used: **0**; historical asks are real-vig sportsbook decimal odds, fair is de-vigged consensus; F3 asks are real Kalshi asks.")
    L.append("- ET `slate_date` joins everywhere (UTC -> America/New_York); Nov 28-29 excluded; full multi-date Dec-2026 F3 audited from quote_time_log + results.jsonl; KXNHLSOG absent from F3 store (disclosed); KXNHLPTS 14 ET dates (<15) so per-cell EDGE date gate fails.")
    L.append("- Maker simulation runs `maker_fill_simulator.py` against `fbq404_work/shadow_sim.parquet` with strict min ask<=L fill rule and B=2000 gid/date clustered bootstrap; shadow cache covers 6 ET dates (<15), diagnostic only; no maker ROI/EDGE claim without it.")
    L.append("- Read-only inputs: `data/odds_hist.db` opened `?mode=ro` audit only (zero writes); master.db/pm.db/snapshots.db/WAL/SHM untouched; shadow_quotes.db untouched; no live wiring/API/secrets/bets/git push; temp prediction dumps deleted after frozen evaluator.")
    L.append("")
    L.append("## 9. Artifacts & limitations")
    L.append("")
    L.append(f"- Script: `research/freebuff_runs/{STEM}.py`")
    L.append(f"- Metrics: `research/freebuff_runs/{STEM}.json`")
    L.append(f"- Report: `research/freebuff_runs/{STEM}.md`")
    L.append("- Limitations: (1) raw PBP event files archived, so high-danger/rebound/net-front indices are derived Corsi/Fenwick/box proxies, not event-level verified HD/rebound coordinates; (2) local 2026-27 derived Corsi fields stop at 2026-10-20, so F3 Corsi coverage is low/imputed; (3) KXNHLSOG has no F3 series/quotes/results, so SOG is tested only in F1/F2; (4) KXNHLPTS has 14 ET dates (<15); (5) maker shadow cache covers 6 ET dates only.")
    L.append("")
    with open(MD_PATH, "w") as fh:
        fh.write("\n".join(L))


def append_master(res):
    g = res["gates"]
    cov = res["data_coverage"]
    f3 = res["f3_study"]["models"]["M_FULL"]
    r65 = f3.get("35_65", {}).get("ALL_YES", {})
    lines = [
        f"## FBQ-527 verified summary ({datetime.now(ET).strftime('%Y-%m-%d')})",
        f"1. **Verdict: {g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); NHL high-danger rebound-creation / net-front screen / PP1 shot-assist index custom stats -> 35-65c SOG & PTS YES; F1/F2 real-vig book consensus (translated_main_fair used=0), F3 Dec-2026 real Kalshi asks spread<=0.05 exact ceil fees DNP excluded; global F3 coverage gate={cov['f3_coverage_gate']} (Dec ET dates={cov['global_f3']['quote_time_log_dec_et_dates']}, ticker-sides={cov['global_f3']['quote_time_log_dec_ticker_sides']:,}); KXNHLSOG F3 series=0 quotes/results (F3 KXNHLPTS-only, 14 ET dates<15).",
        f"2. **Historical F1/F2:** contracts rows={cov['hist_rows_after_filters']:,}, bands={cov['hist_band_counts']}; formal tests={res['formal_summary']['n_tests']}, BH q<=0.05 gid={res['formal_summary']['n_q_bh_gid_le05']}, date={res['formal_summary']['n_q_bh_date_le05']}, Holm gid={res['formal_summary']['n_holm_gid_le05']}; deployable_hits={len(g['deployable_hits'])}; M_FULL vs B1_market_close F1/F2 dBrier/dLL per stat detailed in JSON; 20 t2735u creative candidates built from strictly prior PBP/box rolling windows.",
        f"3. **F3 KXNHLPTS YES real-ask taker:** 35-65c ALL_YES n={r65.get('n',0)} (dates={r65.get('n_dates',0)}) taker ROI={fmt(r65.get('taker_roi_ceil'),4)} CI_gid={ci_txt(r65.get('roi_ci_gid'),4)} CI_date={ci_txt(r65.get('roi_ci_date'),4)}; dBrier={fmt(r65.get('dBrier'),5)}; edge_hits={len(g['edge_hits'])}.",
        f"4. **Maker sim & guardrails:** maker_fill_simulator.py on fbq404_work/shadow_sim.parquet NHL KXNHLPTS YES rows={res['maker_sim'].get('n_rows_nhl_pts_yes')}, dates={res['maker_sim'].get('n_dates')} (<15 diagnostic) strict min ask<=L fill-conditional AS/ROI priced; zero translated_main_fair rows; ET slate_date everywhere, Nov28-29 excluded; data/odds_hist.db opened ?mode=ro audit only (zero writes); raw shadow_quotes.db not opened; frozen_evaluator+blind_recompute run on primary F3 rows then temp preds deleted.",
        f"5. **Artifacts:** `research/freebuff_runs/{STEM}.py`, `research/freebuff_runs/{STEM}.json`, `research/freebuff_runs/{STEM}.md`, this 5-line append; no live wiring/API/secrets/bets/git push.",
    ]
    if os.path.exists(MASTER_PATH):
        try:
            txt = open(MASTER_PATH, encoding="utf-8", errors="ignore").read()
            if "## FBQ-527 verified summary" in txt:
                log("MASTER_FINDINGS already has FBQ-527 summary; skip duplicate append")
                return
        except Exception:
            pass
    with open(MASTER_PATH, "a") as fh:
        fh.write("\n" + "\n".join(lines) + "\n")
    log("Appended 5-line verified summary to MASTER_FINDINGS.md")


def main():
    log("FBQ-527 start")
    for path in (JSON_PATH, MD_PATH):
        if os.path.exists(path):
            rel = os.path.relpath(path, ROOT)
            r = subprocess.run(["git", "-C", ROOT, "ls-files", "--error-unmatch", rel],
                               capture_output=True, text=True)
            if r.returncode == 0:
                raise SystemExit(f"NO-OVERWRITE GUARD: {rel} is git-tracked; aborting")
    log("Parsing nhl_box (2026-27)...")
    box_team, box_player, n_box = parse_box_data()
    log(f"Box rows: team={len(box_team)}, player={len(box_player)}, files={n_box}")
    log("Building causal team panel...")
    team_all, own_lookup, date_lookup, team_meta = build_team_panel(box_team)
    log(f"Team panel rows={len(team_all)}, seasons={team_meta['team_panel_seasons']}")
    log("Building causal player panel...")
    pf, pf_audit = build_player_panel(box_player, team_all, own_lookup, date_lookup)
    log(f"Player panel rows={len(pf)}, box appended={pf_audit['box_player_rows_added']}, "
        f"league={pf_audit['league_constants_2023_24']}")
    log("Building historical real-vig legs...")
    hist, hist_audit = load_hist_legs(pf)
    log("Auditing Dec-2026 F3 coverage + loading F3 KXNHLPTS legs...")
    res_map, res_counts = load_results_map()
    res_df = pd.DataFrame({"ticker": list(res_map.keys()), "y": list(res_map.values())})
    global_cov = global_f3_coverage(res_df)
    res_audit = results_dec_audit()
    f3, f3_audit = load_f3_legs(pf, box_player, (own_lookup, date_lookup),
                                res_map, global_cov, res_audit)
    f3_coverage_gate = bool(
        global_cov["quote_time_log_dec_et_dates"] >= 15 and
        global_cov["quote_time_log_dec_ticker_sides"] >= 23000 and
        res_audit["results_dec_et_dates"] >= 15
    )
    log(f"F3 coverage: global_dec_ticker_sides={global_cov['quote_time_log_dec_ticker_sides']:,}, "
        f"dec_et_dates={global_cov['quote_time_log_dec_et_dates']}, gate={f3_coverage_gate}; "
        f"KXNHLPTS legs={len(f3)}, dates={f3_audit.get('legs_dates')}")

    feat_cols_cov = [c for c in ["hd_sa_share_10", "netfront_screen_index_10",
                                 "reb_gen_rate_10", "pp1_shot_assist_index_10",
                                 "pp1_assist_rate_10", "opp_reb_allow_rate_10",
                                 "sog60_10", "iff60_10", "pp_share_prior"] if c in hist.columns]
    feature_cov = {
        "hist": {c: safe(pd.to_numeric(hist[c], errors="coerce").notna().mean(), 4) for c in feat_cols_cov},
        "f3": {c: safe(pd.to_numeric(f3[c], errors="coerce").notna().mean(), 4)
               for c in feat_cols_cov if c in f3.columns} if len(f3) else {},
    }

    tests = []
    log("Running F1/F2 walk-forward OOS evaluation vs B1_market_close...")
    hist_results, pred_cache = run_hist_study(hist, tests)
    log(f"Hist evaluations done; formal tests so far={len(tests)}")
    log("Running F3 evaluation on real Kalshi KXNHLPTS YES...")
    f3_study, f3 = run_f3_study(f3, hist, tests)
    log(f"F3 evaluation done; formal tests so far={len(tests)}")
    log("Running shadow_sim maker simulation...")
    maker_sim = run_maker_sim(f3, tests)
    log(f"Maker sim done; formal tests={len(tests)}")
    apply_multiplicity(tests)
    formal_summary = {
        "n_tests": int(len(tests)),
        "n_q_bh_gid_le05": int(sum(1 for t in tests if (t.get("q_bh_p_gid") or 1) <= 0.05)),
        "n_q_bh_date_le05": int(sum(1 for t in tests if (t.get("q_bh_p_date") or 1) <= 0.05)),
        "n_holm_gid_le05": int(sum(1 for t in tests if (t.get("p_holm_p_gid") or 1) <= 0.05)),
        "n_holm_date_le05": int(sum(1 for t in tests if (t.get("p_holm_p_date") or 1) <= 0.05)),
        "families": {str(k): int(v) for k, v in pd.Series([t["family"] for t in tests]).value_counts().items()},
    }
    odds_audit = audit_odds_hist_readonly()
    data_coverage = {
        "odds_hist_readonly_audit": odds_audit,
        "dataset_rows": pf_audit["dataset_rows"],
        "box_files_scanned": int(team_meta["box_files_scanned"]),
        "team_panel_rows": team_meta["team_panel_rows"],
        "team_panel_seasons": team_meta["team_panel_seasons"],
        "player_panel_rows": pf_audit["panel_rows"],
        "hist_rows_after_filters": hist_audit["after_filters_rows"],
        "hist_band_counts": hist_audit["band_counts"],
        "hist_stat_counts": hist_audit["stat_counts"],
        "hist_rows_by_season_stat_band": hist_audit["rows_by_season_stat_band"],
        "hist_filters": {
            "nov_28_29_excluded": hist_audit["nov_28_29_excluded"],
            "books_lt2_excluded": hist_audit["books_lt2_excluded"],
            "ask_vig_fair_excluded": hist_audit["ask_vig_fair_excluded"],
            "translated_main_fair_rows_used": 0,
        },
        "global_f3": global_cov,
        "results_dec": res_audit,
        "f3_coverage_gate": f3_coverage_gate,
        "f3_nhl": f3_audit,
        "kxnhl_sog_f3_available": bool(f3_audit.get("kxnhl_sog_f3_available")),
    }
    res = {
        "study": STUDY,
        "generated": str(pd.Timestamp.now(tz=ET)),
        "seed": SEED,
        "bootstrap_B": B_BOOT,
        "guardrails": {
            "synthetic_ask_roi_banned": True,
            "translated_main_fair_used": 0,
            "f1_f2_price_source": "real-vig multi-book sportsbook consensus (fs_nhl_contracts_features)",
            "f3_real_kalshi": True,
            "et_slate_date_joins": True,
            "nov_28_29_excluded": True,
            "maker_sim": "maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (strict min ask<=L)",
            "sqlite_opened": "data/odds_hist.db read-only (?mode=ro) audit only",
            "odds_hist_readonly_audit": data_coverage.get("odds_hist_readonly_audit"),
            "fs_nhl_base_present": False,
            "raw_nhl_pbp_available": False,
            "fs_nhl_panel_substituted": "fs_nhl_dataset.parquet (derived PBP Corsi/Fenwick/PP/TOI) + fs_nhl_contracts_features.parquet + nhl_box/*.json",
        },
        "feature_groups": {"CTX": CTX, "CORE": CORE, "HD_SCREEN": HD_SCREEN,
                           "REBOUND": REBOUND, "PP1": PP1, "OPP": OPP,
                           "CREATIVE": CREATIVE, "t2735u_new": T2735U_NEW,
                           "arm_feats": {k: v for k, v in ARM_FEATS.items()}},
        "feature_coverage": feature_cov,
        "data_coverage": data_coverage,
        "hist_results": hist_results,
        "f3_study": f3_study,
        "maker_sim": maker_sim,
        "formal_tests": tests,
        "formal_summary": formal_summary,
        "gates": compute_gates({"data_coverage": data_coverage}, tests),
    }
    log("Running frozen evaluator + blind recompute...")
    fsum, blind = run_frozen_eval(f3, "p_M_ALL", "FBQ527_PRIMARY_F3_OOS_35_65")
    res["frozen_evaluator"] = fsum
    res["blind_recompute"] = blind
    res = to_jsonable(res)
    with open(JSON_PATH, "w") as fh:
        json.dump(res, fh, indent=1)
    write_report(res)
    append_master(res)
    for pth in (TMP_PREDS, TMP_EVAL, TMP_CLAIM):
        if os.path.exists(pth):
            try:
                os.remove(pth)
            except Exception:
                pass
    g = res["gates"]
    print(json.dumps({
        "study": STUDY,
        "verdict": g["verdict"],
        "EDGE": g["EDGE"],
        "DEPLOYABLE_FIX": g["DEPLOYABLE_FIX"],
        "hist_rows": data_coverage["hist_rows_after_filters"],
        "f3_legs": f3_audit.get("legs_after_ask_spread"),
        "f3_dates": f3_audit.get("legs_dates"),
        "f3_coverage_gate": f3_coverage_gate,
        "formal_tests": formal_summary["n_tests"],
        "bh_gid_le05": formal_summary["n_q_bh_gid_le05"],
        "deployable_hits": len(g["deployable_hits"]),
        "edge_hits": len(g["edge_hits"]),
        "maker_rows": maker_sim.get("n_rows_nhl_pts_yes"),
        "frozen_metrics": fsum.get("metrics"),
        "blind_result": (blind or {}).get("result"),
        "json": JSON_PATH,
        "md": MD_PATH,
    }, indent=1))
    log("FBQ-527 done")


if __name__ == "__main__":
    main()
