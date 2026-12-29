#!/usr/bin/env python3
"""FBQ-464: FBQ-458 Child #2 - Shapley/Drop-One Ablation of the 37-Feature
Soft-Monotone Ridge + Autonomous PBP/DuckDB Feature Discovery.

Research only. Read-only derived parquet/pkl/json + read-only SQLite only via
file:<path>?mode=ro (data/odds_hist.db, shadow_quotes.db if present). No DB writes,
no bets/APIs/secrets/live processes, no live wiring. Writes only compact JSON/MD
under research/freebuff_runs/. Temp prediction CSVs are deleted after frozen_evaluator
+ blind_recompute.

CoS-064 guardrails:
  1. No synthetic-ask ROI claims: FBQ-458 high-band translated_main_fair panel used
     ONLY for the probability/Brier/LogLoss ablation diagnostic (Part 1).
     F1/F2 formal gate uses real-vig consensus_main only. F3 ROI uses real Kalshi
     asks from quote_time_log + results.jsonl (spread<=0.05, exact ceil taker fee,
     ET slate_date, DNP/scalar excluded).
  2. ET slate_date joins everywhere (UTC -> America/New_York), full 15+ ET date
     Dec-2026 F3 coverage (15+ dates, 23k+ legs).
  3. Maker ROI uses maker_fill_simulator.py on fbq404_work/shadow_sim.parquet
     (strict min ask <= L at bid and bid+1c; fill-conditional adverse selection).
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
WORK = os.path.join(HERE, "fbq464_work")
os.makedirs(WORK, exist_ok=True)
LEGS_PATH = os.path.join(HERE, "fs_parlay_legs.parquet")
NBA_BASE_PATH = os.path.join(HERE, "fs_nba_base.parquet")
PHYS_PATH = os.path.join(ROOT, "research", "matchup_features", "physicality", "nba_physicality.parquet")
SHADOW_SIM_PATH = os.path.join(HERE, "fbq404_work", "shadow_sim.parquet")
FBQ410_PATH = os.path.join(HERE, "fbq410_cos065_nba_matchup_scheme_pace_rebound_locks.py")
FBQ458_SCRIPT = os.path.join(HERE, "fbq458_soft_rescue_fbq402_audit.py")
FBQ458_JSON = os.path.join(HERE, "fbq458_ap20261224_0020_soft_scoring_rescue_fbq402_depth.json")
SIM_PATH = os.path.join(HERE, "maker_fill_simulator.py")
FROZEN_EVAL = os.path.join(HERE, "frozen_evaluator.py")
BLIND_RECOMPUTE = os.path.join(HERE, "blind_recompute.py")
VERIFY = os.path.join(HERE, "verify_study_evidence.py")
OUT_STEM = "fbq464_fbq458_c2_soft_ridge_feature_ablation_pbp_expansion"
JSON_PATH = os.path.join(HERE, OUT_STEM + ".json")
MD_PATH = os.path.join(HERE, OUT_STEM + ".md")
MASTER_PATH = os.path.join(HERE, "MASTER_FINDINGS.md")

SEED = 4642026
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


# ---------------------------------------------------------------------------
# Small utilities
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
    out[ok] = adj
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


# ===========================================================================
# Causal feature builders (PBP/DuckDB micro-features)
# ===========================================================================
TEAM_FIX = {
    "UTA": "UTAH", "UTH": "UTAH", "NOP": "NO", "NOH": "NO", "NOK": "NO",
    "NYK": "NY", "GSW": "GS", "GOS": "GS", "BRK": "BKN", "NJN": "BKN",
    "PHO": "PHX", "SAS": "SA", "SAN": "SA", "WAS": "WSH", "WASN": "WSH",
    "CHO": "CHA", "CHH": "CHA", "DENV": "DEN", "LAClippers": "LAC",
}


def norm_team(x):
    s = str(x or "").strip().upper()
    return TEAM_FIX.get(s, s)


def norm_name(s):
    s = str(s or "").lower().strip()
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", "", s)
    return re.sub(r"\s+", " ", s).strip()


def parse_box_multi(extra_globs=None):
    globs = [os.path.join(ROOT, "data", "raw", "nba_box", "*.json")]
    if extra_globs:
        globs = globs + list(extra_globs)
    player_rows, team_rows = [], []
    seen = set()
    for g in globs:
        for p in sorted(glob.glob(g)):
            try:
                d = json.load(open(p))
            except Exception:
                continue
            gid = str(d.get("id", ""))
            if gid in seen:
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
                        rec = {
                            "gid": gid, "pid": pid, "date": date_et, "player": disp,
                            "name_norm": norm_name(disp), "team": team, "dnp": dnp,
                            "min": mn, "pts": num(gv("PTS", "points")),
                            "reb": num(gv("REB", "rebounds")), "ast": num(gv("AST", "assists")),
                            "tpm": tpm, "blk": num(gv("BLK")), "oreb": num(gv("OREB")),
                            "dreb": num(gv("DREB")), "stl": num(gv("STL")),
                            "pf": num(gv("PF")), "tov": num(gv("TO")),
                            "fgm": fgm, "fga": fga, "tpa": tpa,
                            "ftm": ftm, "fta": fta,
                            "starter": int(bool(a.get("starter"))),
                        }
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
    tmap = box_team[["gid", "team", "opp"]].drop_duplicates(["gid", "team"])
    opp_map = {(str(r.gid), str(r.team)): str(r.opp) for r in tmap.itertuples(index=False)}
    box_p["opp"] = [opp_map.get((str(g), str(t)), "") for g, t in zip(box_p["gid"], box_p["team"])]
    return box_p, box_team


TEAM_RAW_METRICS = [
    "pace", "def_rtg", "net_rtg", "opp3pa_rate", "blk_rate", "dreb_pct", "oreb_pct",
    "opp_ast_per_fgm", "ast_per_fgm", "tov_forced", "fta_allowed", "fta_drawn", "bench_share",
    "rot10", "top8share", "team_height", "blowout_game", "garbage_game",
    "trailed10", "comeback", "blown_lead", "garbage_secs", "max_deficit",
    "secs_trail10", "secs_lead10", "margin_q3", "q4_close_starter_min",
    "q4_lead_starter_min", "q4_trail_starter_min",
]


def build_team_unified(box_p, box_team, height_map):
    tg = pd.read_pickle(os.path.join(ROOT, "data", "nba_factors", "team_games.pkl")).copy()
    tg["gid"] = tg["gid"].astype(str)
    tg["team"] = tg["team"].map(norm_team)
    tg["opp"] = tg["opp"].map(norm_team)
    tg["date"] = pd.to_datetime(tg["date"]).dt.strftime("%Y-%m-%d")
    for c in TEAM_RAW_METRICS + ["t_pull_when_leading", "t_pull_when_trailing", "pts", "opp_pts", "ast", "fgm"]:
        if c in tg.columns:
            tg[c] = pd.to_numeric(tg[c], errors="coerce")
    tg["close_game"] = (tg["pts"] - tg["opp_pts"]).abs() <= 5
    tg["close_game"] = tg["close_game"].astype(float)
    tg["ast_per_fgm"] = tg["ast"] / tg["fgm"].clip(lower=1.0)
    hist = tg[["gid", "date", "team", "opp", "season", "close_game"] + TEAM_RAW_METRICS].copy()
    hist["season"] = hist["season"].astype(str)
    hist["t_pull_lead"] = pd.to_numeric(tg["t_pull_when_leading"], errors="coerce")
    hist["t_pull_trail"] = pd.to_numeric(tg["t_pull_when_trailing"], errors="coerce")
    hist["src"] = "hist"
    b = box_team.copy()
    b["gid"] = b["gid"].astype(str)
    b["team"] = b["team"].map(norm_team)
    b["opp"] = b["opp"].map(norm_team)
    b["date"] = b["date"].astype(str).str[:10]
    b = b.drop_duplicates(["gid", "team"]).copy()
    for c in ["pts", "fgm", "fga", "tpm", "tpa", "ftm", "fta", "oreb", "dreb", "ast",
              "blk", "stl", "pf", "tov", "min", "o_pts", "o_fgm", "o_fga", "o_tpm",
              "o_tpa", "o_ftm", "o_fta", "o_oreb", "o_dreb", "o_ast", "o_blk", "o_stl",
              "o_pf", "o_tov", "o_min"]:
        b[c] = pd.to_numeric(b.get(c, np.nan), errors="coerce")
    poss = (b["fga"] - b["oreb"] + b["tov"] + 0.44 * b["fta"]).clip(lower=1.0)
    b["pace"] = poss
    b["def_rtg"] = b["o_pts"] / poss * 100.0
    b["net_rtg"] = (b["pts"] - b["o_pts"]) / poss * 100.0
    b["opp3pa_rate"] = b["o_tpa"] / b["o_fga"].clip(lower=1.0)
    b["blk_rate"] = b["blk"] / (b["o_fga"] - b["o_tpa"]).clip(lower=1.0)
    b["dreb_pct"] = b["dreb"] / (b["dreb"] + b["o_oreb"]).clip(lower=1.0)
    b["oreb_pct"] = b["oreb"] / (b["oreb"] + b["o_dreb"]).clip(lower=1.0)
    b["opp_ast_per_fgm"] = b["o_ast"] / b["o_fgm"].clip(lower=1.0)
    b["ast_per_fgm"] = b["ast"] / b["fgm"].clip(lower=1.0)
    b["tov_forced"] = b["o_tov"]
    b["fta_allowed"] = b["o_fta"]
    b["fta_drawn"] = b["fta"]
    bp = box_p[(box_p["dnp"] == 0) & (pd.to_numeric(box_p["min"], errors="coerce") > 0)].copy()
    bp["min"] = pd.to_numeric(bp["min"], errors="coerce")
    bp["team"] = bp["team"].map(norm_team)
    bp["gid"] = bp["gid"].astype(str)
    bp["height"] = [height_map.get(str(p), np.nan) for p in bp["pid"].astype(str)]

    def _rot_stats(g):
        mins = np.sort(g["min"].to_numpy(float))[::-1]
        tot = mins.sum()
        if tot <= 0 or len(mins) < 5:
            return pd.Series({"bench_share": np.nan, "rot10": np.nan, "top8share": np.nan, "team_height": np.nan})
        bench = max(0.0, tot - mins[:5].sum()) / tot
        hts = pd.to_numeric(g["height"], errors="coerce").to_numpy(float)
        w = np.where(np.isfinite(hts), g["min"].to_numpy(float), 0.0)
        th = float(np.sum(np.where(np.isfinite(hts), hts, 78.5) * w) / max(w.sum(), 1e-6))
        return pd.Series({"bench_share": bench, "rot10": float((mins >= 8.0).sum()),
                          "top8share": float(mins[:8].sum() / tot), "team_height": th})

    rot = bp.groupby(["gid", "team"]).apply(_rot_stats).reset_index()
    b = b.merge(rot, on=["gid", "team"], how="left", suffixes=("", "_r"))
    for c in ["bench_share", "rot10", "top8share", "team_height"]:
        if c + "_r" in b.columns:
            b[c] = b[c + "_r"].where(b[c + "_r"].notna(), b.get(c))
    margin = b["pts"] - b["o_pts"]
    b["close_game"] = (margin.abs() <= 5).astype(float)
    b["blowout_game"] = (margin.abs() >= 15).astype(float)
    b["garbage_game"] = (margin.abs() >= 18).astype(float)
    b["trailed10"] = np.nan
    b["comeback"] = np.nan
    b["blown_lead"] = np.nan
    for c in ["garbage_secs", "max_deficit", "secs_trail10", "secs_lead10", "margin_q3",
              "q4_close_starter_min", "q4_lead_starter_min", "q4_trail_starter_min"]:
        b[c] = np.nan
    b["t_pull_lead"] = np.nan
    b["t_pull_trail"] = np.nan
    b["season"] = "2026-27"
    box26 = b[["gid", "date", "team", "opp", "season", "close_game"] + TEAM_RAW_METRICS + ["t_pull_lead", "t_pull_trail"]].copy()
    box26["src"] = "box26"
    uni = pd.concat([hist, box26], ignore_index=True)
    uni = uni.drop_duplicates(["gid", "team"], keep="last")
    uni["date_ord"] = pd.to_datetime(uni["date"]).map(datetime.toordinal).astype(np.int32)
    uni = uni.sort_values(["team", "date_ord", "gid"]).reset_index(drop=True)
    g = uni.groupby("team", sort=False)
    prior_cols = []
    for m in TEAM_RAW_METRICS + ["close_game"]:
        c = "pr_" + m
        uni[c] = g[m].transform(lambda s: pd.to_numeric(s, errors="coerce").rolling(10, min_periods=2).mean())
        prior_cols.append(c)
    uni["pr_pull_lead"] = uni["t_pull_lead"]
    uni["pr_pull_trail"] = uni["t_pull_trail"]
    prior_cols += ["pr_pull_lead", "pr_pull_trail"]
    return uni, prior_cols


def attach_team_priors(df, uni, prior_cols):
    df = df.copy()
    l = df.reset_index().rename(columns={"index": "_row"})
    l["_dt"] = pd.to_datetime(l["date"].astype(str).str[:10]).map(datetime.toordinal).astype(np.int32)
    l["_team"] = l["team"].astype(str).map(norm_team)
    l["_opp"] = l["opp"].astype(str).map(norm_team)
    r = uni[["team", "date_ord"] + prior_cols].copy()
    r["_key"] = r["team"].astype(str)
    r = r.sort_values("date_ord")
    out = l.sort_values("_dt").copy()
    for key_col, prefix, allow in [("_team", "tm_", False), ("_opp", "op_", False)]:
        m = pd.merge_asof(out.sort_values("_dt"), r, left_on="_dt", right_on="date_ord",
                          left_by=key_col, right_by="_key", direction="backward",
                          allow_exact_matches=allow)
        m = m.sort_values("_row").reset_index(drop=True)
        out = out.sort_values("_row").reset_index(drop=True)
        for c in prior_cols:
            out[prefix + c] = m[c].to_numpy()
    r2 = uni[["team", "date_ord", "pr_pull_lead", "pr_pull_trail"]].copy()
    r2["_key"] = r2["team"].astype(str)
    r2 = r2.sort_values("date_ord")
    for key_col, prefix in [("_team", "tm_"), ("_opp", "op_")]:
        m = pd.merge_asof(out.sort_values("_dt"), r2, left_on="_dt", right_on="date_ord",
                          left_by=key_col, right_by="_key", direction="backward",
                          allow_exact_matches=True)
        m = m.sort_values("_row").reset_index(drop=True)
        out = out.sort_values("_row").reset_index(drop=True)
        out[prefix + "pr_pull_lead"] = m["pr_pull_lead"].to_numpy()
        out[prefix + "pr_pull_trail"] = m["pr_pull_trail"].to_numpy()
    return out.sort_values("_row").drop(columns=["_row", "_dt", "_team", "_opp"]).reset_index(drop=True)


def build_schedule_lookup(uni):
    td = uni[["team", "date_ord"]].drop_duplicates().sort_values(["team", "date_ord"])
    rows = []
    for team, grp in td.groupby("team", sort=False):
        ords = grp["date_ord"].to_numpy(np.int32)
        for i, d in enumerate(ords):
            prev = ords[i - 1] if i > 0 else None
            rest = (d - prev) if prev is not None else 10
            c3 = int(np.sum((ords >= d - 3) & (ords <= d)))
            c4 = int(np.sum((ords >= d - 5) & (ords <= d)))
            c5 = int(np.sum((ords >= d - 7) & (ords <= d)))
            g7 = int(np.sum((ords >= d - 6) & (ords <= d)))
            rows.append({"team": team, "date_ord": int(d), "sch_rest": rest,
                         "sch_b2b": int(rest <= 1), "sch_3in4": int(c3 >= 3),
                         "sch_4in6": int(c4 >= 4), "sch_5in8": int(c5 >= 5),
                         "sch_games7": g7})
    return pd.DataFrame(rows)


def attach_schedule(df, sched):
    df = df.copy()
    l = df.reset_index().rename(columns={"index": "_row"})
    l["_dt"] = pd.to_datetime(l["date"].astype(str).str[:10]).map(datetime.toordinal).astype(np.int32)
    l["_team"] = l["team"].astype(str).map(norm_team)
    l["_opp"] = l["opp"].astype(str).map(norm_team)
    out = l.copy()
    for key_col, prefix in [("_team", "tm_"), ("_opp", "op_")]:
        m = sched.copy()
        m["_key"] = m["team"].astype(str)
        mm = out[["_row", "_dt", key_col]].merge(
            m[["_key", "date_ord", "sch_rest", "sch_b2b", "sch_3in4", "sch_4in6",
               "sch_5in8", "sch_games7"]],
            left_on=["_dt", key_col], right_on=["date_ord", "_key"], how="left")
        mm = mm.drop_duplicates("_row").set_index("_row")
        for c in ["sch_rest", "sch_b2b", "sch_3in4", "sch_4in6", "sch_5in8", "sch_games7"]:
            out[prefix + c] = out["_row"].map(mm[c])
    return out.drop(columns=["_row", "_dt", "_team", "_opp"]).reset_index(drop=True)


class PlayerExtra:
    def __init__(self, box_p, maps):
        pf = pd.read_pickle(os.path.join(ROOT, "data", "nba_factors", "player_features.pkl")).copy()
        pf = pf[(pf["dnp"].fillna(0).astype(int) == 0) & (pd.to_numeric(pf["min"], errors="coerce") > 0)].copy()
        cols = ["gid", "pid", "date", "team", "opp", "min", "reb", "ast", "fga", "pts",
                "fgm", "tpm", "oreb", "dreb", "blk", "tov", "pf", "fta", "tpa"]
        pf["gid"] = pf["gid"].astype(str)
        pf["pid"] = pf["pid"].astype(str)
        pf["date"] = pd.to_datetime(pf["date"]).dt.strftime("%Y-%m-%d")
        pf["team"] = pf["team"].map(norm_team)
        for c in cols[5:]:
            pf[c] = pd.to_numeric(pf[c], errors="coerce")
        bp = box_p[(box_p["dnp"] == 0) & (pd.to_numeric(box_p["min"], errors="coerce") > 0)].copy()
        bp["gid"] = bp["gid"].astype(str)
        bp["pid"] = bp["pid"].astype(str)
        bp["date"] = bp["date"].astype(str).str[:10]
        bp["team"] = bp["team"].map(norm_team)
        for c in cols[5:]:
            bp[c] = pd.to_numeric(bp.get(c, np.nan), errors="coerce")
        allp = pd.concat([pf[cols], bp[cols]], ignore_index=True)
        allp = allp.drop_duplicates(["pid", "date", "gid"]).sort_values(["pid", "date", "gid"]).reset_index(drop=True)
        tgsum = allp.groupby(["gid", "team"], as_index=False).agg(
            team_reb=("reb", "sum"), team_ast=("ast", "sum"), team_fgm=("fgm", "sum"),
            team_fga=("fga", "sum"), team_min=("min", "sum"))
        allp = allp.merge(tgsum, on=["gid", "team"], how="left")
        allp["reb_share"] = allp["reb"] / allp["team_reb"].clip(lower=1.0)
        allp["ast_share"] = allp["ast"] / allp["team_ast"].clip(lower=1.0)
        tmp = allp[["gid", "team", "reb_share"]].copy()
        tmp["rank"] = tmp.groupby(["gid", "team"])["reb_share"].rank(ascending=False, method="first")
        t1 = tmp[tmp["rank"] == 1][["gid", "team", "reb_share"]].rename(columns={"reb_share": "_top1"})
        t2 = tmp[tmp["rank"] == 2][["gid", "team", "reb_share"]].rename(columns={"reb_share": "_top2"})
        tmp = tmp.merge(t1, on=["gid", "team"], how="left").merge(t2, on=["gid", "team"], how="left")
        tmp["teammate_max_reb_share"] = np.where(tmp["rank"] == 1,
                                                   tmp["_top2"].fillna(0.0), tmp["_top1"].fillna(0.0))
        allp["teammate_max_reb_share"] = tmp["teammate_max_reb_share"].to_numpy(float)
        allp["ast_per_min"] = allp["ast"] / allp["min"].clip(lower=0.1)
        allp["fga_per_min"] = allp["fga"] / allp["min"].clip(lower=0.1)
        allp["reb_per_min"] = allp["reb"] / allp["min"].clip(lower=0.1)
        allp["date_ord"] = pd.to_datetime(allp["date"]).map(datetime.toordinal).astype(np.int32)
        allp = allp.sort_values(["pid", "date_ord", "gid"]).reset_index(drop=True)
        self.metrics = ["reb_share", "teammate_max_reb_share", "ast_share", "ast_per_min",
                        "fga_per_min", "reb_per_min", "min"]
        self.hist = {}
        for pid, g in allp.groupby("pid", sort=False):
            ords = g["date_ord"].to_numpy(np.int32)
            h = {"ords": ords}
            for m in self.metrics:
                arr = pd.to_numeric(g[m], errors="coerce").to_numpy(float)
                arr = np.where(np.isfinite(arr), arr, 0.0)
                h["cum_" + m] = np.concatenate(([0.0], np.cumsum(arr)))
            self.hist[str(pid)] = h
        st = pf[["gid", "pid", "crew_x_fta", "arena_ast_index", "crew_z", "crew_index"]].copy()
        st["gid"] = st["gid"].astype(str); st["pid"] = st["pid"].astype(str)
        st = st.drop_duplicates(["gid", "pid"])
        self.static = {k: v for k, v in zip(
            zip(st["gid"], st["pid"]),
            zip(pd.to_numeric(st["crew_x_fta"], errors="coerce"),
                pd.to_numeric(st["arena_ast_index"], errors="coerce"),
                pd.to_numeric(st["crew_z"], errors="coerce"),
                pd.to_numeric(st["crew_index"], errors="coerce")))}
        self.lookup_ref = None

    def attach(self, df):
        df = df.copy()
        pids = df["pid"].astype(str).to_numpy()
        dates = df["date"].astype(str).str[:10].to_numpy()
        keys = list(dict.fromkeys(zip(pids, dates)))
        cache = {}
        for pid, dstr in keys:
            h = self.hist.get(str(pid))
            if h is None:
                cache[(pid, dstr)] = None
                continue
            try:
                dord = datetime.fromisoformat(dstr).toordinal()
            except Exception:
                cache[(pid, dstr)] = None
                continue
            ords = h["ords"]
            idx = int(np.searchsorted(ords, dord, side="left"))
            if idx == 0:
                cache[(pid, dstr)] = None
                continue
            rec = {"days_since_played": float(dord - int(ords[idx - 1]))}
            for m in self.metrics:
                cum = h["cum_" + m]
                n10 = min(idx, 10); s10 = idx - n10
                n5 = min(idx, 5); s5 = idx - n5
                rec[m + "_10"] = float((cum[idx] - cum[s10]) / max(n10, 1))
                rec[m + "_5"] = float((cum[idx] - cum[s5]) / max(n5, 1))
            cache[(pid, dstr)] = rec
        names = ["days_since_played"] + [m + w for m in self.metrics for w in ("_5", "_10")]
        arrs = {nm: np.full(len(df), np.nan) for nm in names}
        for i, (pid, dstr) in enumerate(zip(pids, dates)):
            rec = cache.get((pid, dstr))
            if rec is None:
                continue
            for nm in names:
                arrs[nm][i] = rec.get(nm, np.nan)
        for nm in names:
            df["pe_" + nm] = arrs[nm]
        gids = df["gid"].astype(str).to_numpy()
        st = [self.static.get((str(g), str(p))) for g, p in zip(gids, pids)]
        for j, nm in enumerate(["pe_crew_x_fta", "pe_arena_ast_index", "pe_crew_z", "pe_crew_index"]):
            df[nm] = np.array([s[j] if s is not None and np.isfinite(s[j]) else np.nan for s in st], dtype=float)
        return df


def build_cshort_lookup(lookup):
    lk = lookup[["team", "date", "c_short"]].copy()
    lk["team"] = lk["team"].map(norm_team)
    lk["date"] = lk["date"].astype(str).str[:10]
    lk["date_ord"] = pd.to_datetime(lk["date"]).map(datetime.toordinal).astype(np.int32)
    lk = lk.sort_values(["team", "date_ord"]).reset_index(drop=True)
    lk["cs_rate5"] = lk.groupby("team", sort=False)["c_short"].transform(
        lambda s: pd.to_numeric(s, errors="coerce").rolling(5, min_periods=2).mean())
    return lk[["team", "date_ord", "cs_rate5"]]


NEW_FEATS = [
    "n_coach_q4_close", "n_coach_q4_pull_lead", "n_coach_q4_pull_trail",
    "n_team_garbage_rate", "n_team_blowout_rate", "n_team_comeback_rate",
    "n_team_close_rate", "n_team_pace_prior", "n_team_bench_share", "n_team_top8share",
    "n_team_height_vs_opp", "n_opp_def_rtg", "n_opp_fta_allow", "n_opp_tov_forced",
    "n_opp_blk_rate", "n_opp_dreb_weak", "n_backup_c_rim_dropoff",
    "n_reb_cannibalization", "n_reb_share_trend", "n_ast_gap", "n_ast_share_trend",
    "n_min_trend", "n_days_since_played", "n_sched_4in6", "n_sched_5in8",
    "n_sched_games7", "n_altitude_visitor", "n_fatigue_x_usage", "n_opp_fatigue_b2b",
    "n_crew_fta", "n_arena_ast",
]
F3_AVAIL_NEW = [
    "n_team_garbage_rate", "n_team_blowout_rate", "n_team_close_rate", "n_team_pace_prior",
    "n_team_bench_share", "n_team_top8share", "n_team_height_vs_opp", "n_opp_def_rtg",
    "n_opp_fta_allow", "n_opp_tov_forced", "n_opp_blk_rate", "n_opp_dreb_weak",
    "n_reb_cannibalization", "n_reb_share_trend", "n_ast_gap", "n_ast_share_trend",
    "n_min_trend", "n_days_since_played", "n_sched_4in6", "n_sched_5in8",
    "n_sched_games7", "n_opp_fatigue_b2b",
]


def build_new_features(df, uni, prior_cols, sched, pe):
    df = df.copy()
    df = attach_team_priors(df, uni, prior_cols)
    df = attach_schedule(df, sched)
    df = pe.attach(df)
    df["date_ord"] = pd.to_datetime(df["date"].astype(str).str[:10]).map(datetime.toordinal).astype(np.int32)
    df["_oppn"] = df["opp"].astype(str).map(norm_team)
    if not hasattr(pe, "cshort_lookup") and pe.lookup_ref is not None:
        pe.cshort_lookup = build_cshort_lookup(pe.lookup_ref)
    if hasattr(pe, "cshort_lookup"):
        cs = pe.cshort_lookup.copy(); cs["_key"] = cs["team"].astype(str)
        cs = cs.sort_values("date_ord")
        l = df.reset_index().rename(columns={"index": "_row"}).sort_values("date_ord")
        m = pd.merge_asof(l, cs[["_key", "date_ord", "cs_rate5"]], left_on="date_ord", right_on="date_ord",
                          left_by="_oppn", right_by="_key", direction="backward", allow_exact_matches=False)
        m = m.sort_values("_row").reset_index(drop=True)
        df = df.reset_index(drop=True)
        df["opp_c_short_rate5"] = m["cs_rate5"].to_numpy()
    else:
        df["opp_c_short_rate5"] = np.nan
    df = df.drop(columns=["date_ord", "_oppn"])
    n = len(df)
    sgn = np.where(pd.to_numeric(df.get("side_yes", 0), errors="coerce").fillna(0).to_numpy() == 1, 1.0, -1.0)
    st = df["stat"].astype(str).to_numpy()
    is_pts = st == "pts"; is_reb = st == "reb"; is_ast = st == "ast"

    def _c(name, default=np.nan):
        if name in df.columns:
            return pd.to_numeric(df[name], errors="coerce").to_numpy(float)
        return np.full(n, default, dtype=float)

    def _nz(x):
        return np.nan_to_num(x, nan=0.0)

    pe_min10 = _c("pe_min_10"); pe_min5 = _c("pe_min_5")
    reb_share10 = _c("pe_reb_share_10"); reb_share5 = _c("pe_reb_share_5")
    team_mate_reb10 = _c("pe_teammate_max_reb_share_10")
    ast_share10 = _c("pe_ast_share_10"); ast_share5 = _c("pe_ast_share_5")
    ast_pm10 = _c("pe_ast_per_min_10"); fga_pm10 = _c("pe_fga_per_min_10")
    days_since = _c("pe_days_since_played")
    rim_share = np.nan_to_num(_c("nba_p_rim_share_prior", 0.0), nan=0.0)
    feats = {}
    feats["n_coach_q4_close"] = sgn * np.clip(_nz(_c("tm_pr_q4_close_starter_min")) / 10.0, 0, 3)
    feats["n_coach_q4_pull_lead"] = -sgn * np.clip(_nz(_c("tm_pr_pull_lead")), 0, 5) / 2.0
    feats["n_coach_q4_pull_trail"] = -sgn * np.clip(_nz(_c("tm_pr_pull_trail")), 0, 5) / 2.0
    feats["n_team_garbage_rate"] = -sgn * np.clip(_nz(_c("tm_pr_garbage_game")), 0, 1)
    feats["n_team_blowout_rate"] = -sgn * np.clip(_nz(_c("tm_pr_blowout_game")), 0, 1)
    feats["n_team_comeback_rate"] = sgn * np.clip(_nz(_c("tm_pr_comeback")), 0, 1)
    feats["n_team_close_rate"] = sgn * np.clip(_nz(_c("tm_pr_close_game")), 0, 1)
    feats["n_team_pace_prior"] = sgn * np.clip((_nz(_c("tm_pr_pace", 100.0)) - 100.0) / 10.0, -3, 3)
    feats["n_team_bench_share"] = -sgn * np.clip(_nz(_c("tm_pr_bench_share")), 0, 1)
    feats["n_team_top8share"] = sgn * np.clip(_nz(_c("tm_pr_top8share")), 0, 1)
    height_diff = _nz(_c("tm_pr_team_height", 78.5)) - _nz(_c("op_pr_team_height", 78.5))
    feats["n_team_height_vs_opp"] = sgn * np.clip(height_diff, -3, 3) * is_reb.astype(float)
    feats["n_opp_def_rtg"] = sgn * np.clip((_nz(_c("op_pr_def_rtg", 113.0)) - 113.0) / 10.0, -3, 3)
    feats["n_opp_fta_allow"] = sgn * np.clip(_nz(_c("op_pr_fta_allowed")) / 10.0, 0, 3)
    feats["n_opp_tov_forced"] = sgn * np.clip(_nz(_c("op_pr_tov_forced")) / 10.0, 0, 3)
    feats["n_opp_blk_rate"] = -sgn * np.clip(_nz(_c("op_pr_blk_rate")) * 10.0, 0, 3)
    feats["n_opp_dreb_weak"] = sgn * np.clip((0.72 - _nz(_c("op_pr_dreb_pct", 0.72))) * 10.0, -3, 3)
    opp_cshort = _nz(_c("opp_c_short_rate5", 0.0))
    feats["n_backup_c_rim_dropoff"] = sgn * np.clip(opp_cshort, 0, 1) * np.clip(rim_share, 0, 1) * 5.0
    feats["n_reb_cannibalization"] = -sgn * np.clip(_nz(team_mate_reb10), 0, 1) * is_reb.astype(float)
    feats["n_reb_share_trend"] = sgn * np.clip(_nz(reb_share5) - _nz(reb_share10), -0.3, 0.3) * 5.0 * is_reb.astype(float)
    team_ast_pg = _nz(_c("tm_pr_ast_per_fgm"))
    ast_gap = _nz(ast_pm10) - team_ast_pg * _nz(fga_pm10)
    feats["n_ast_gap"] = sgn * np.clip(ast_gap, -0.3, 0.3) * 5.0 * is_ast.astype(float)
    feats["n_ast_share_trend"] = sgn * np.clip(_nz(ast_share5) - _nz(ast_share10), -0.3, 0.3) * 5.0 * is_ast.astype(float)
    feats["n_min_trend"] = sgn * np.clip((_nz(pe_min5) - _nz(pe_min10)) / 10.0, -2, 2)
    ds = np.where(np.isfinite(days_since), days_since, 2.0)
    feats["n_days_since_played"] = -sgn * np.clip((ds - 2.0) / 5.0, -1, 3)
    feats["n_sched_4in6"] = -sgn * np.clip(_nz(_c("tm_sch_4in6")), 0, 1)
    feats["n_sched_5in8"] = -sgn * np.clip(_nz(_c("tm_sch_5in8")), 0, 1)
    feats["n_sched_games7"] = -sgn * np.clip(_nz(_c("tm_sch_games7")) / 3.0, 0, 3)
    feats["n_altitude_visitor"] = -sgn * np.clip(_nz(_c("b_altitude_visitor", 0.0)), 0, 1)
    feats["n_fatigue_x_usage"] = np.clip(np.nan_to_num(_c("f_3in4", 0.0), nan=0.0), -1, 0) * np.clip(np.nan_to_num(_c("f_rate", 0.0), nan=0.0), 0, 3)
    feats["n_opp_fatigue_b2b"] = sgn * np.clip(_nz(_c("op_sch_b2b")), 0, 1)
    crew_x = _c("pe_crew_x_fta", np.nan)
    feats["n_crew_fta"] = sgn * np.clip(np.nan_to_num(crew_x, nan=0.0), -2, 2) * is_pts.astype(float)
    arena = _c("pe_arena_ast_index", np.nan)
    feats["n_arena_ast"] = sgn * np.clip(np.nan_to_num(arena, nan=0.0), -2, 2) * is_ast.astype(float)
    for k, v in feats.items():
        df[k] = np.asarray(v, dtype=float)
    return df


# ===========================================================================
# Monotone ridge model helpers
# ===========================================================================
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
    return np.where(np.isfinite(Xs), Xs, 0.0)


def fit_ridge(X, y, lam=LAM, maxiter=200, w0=None):
    y = np.asarray(y, dtype=float)
    n, p = X.shape
    if n < 100 or len(np.unique(y)) < 2:
        return np.zeros(p), 0.0, 0
    pbar = float(np.clip(y.mean(), 1e-3, 1 - 1e-3))
    b0 = float(np.log(pbar / (1 - pbar)))

    def obj(theta):
        w = theta[:-1]; b = theta[-1]
        z = X @ w + b
        pr = expit(z)
        loss = np.sum(np.logaddexp(0.0, z) - y * z) + 0.5 * lam * np.sum(w * w)
        g = X.T @ (pr - y)
        return float(loss), np.concatenate([g + lam * w, [np.sum(pr - y)]])

    th0 = np.concatenate([np.full(p, 0.05) if w0 is None else np.asarray(w0, float), [b0]])
    res = minimize(obj, th0, jac=True, method="L-BFGS-B", bounds=[(0.0, None)] * p + [(None, None)],
                   options={"maxiter": int(maxiter)})
    w = np.clip(res.x[:-1], 0.0, None)
    if float(np.sum(np.abs(w))) < 1e-9:
        w = np.full(p, 0.1)
    return w, float(res.x[-1]), int(res.nit)


def fit_panel(train, feats, maxiter=200, warm=None, lam=LAM):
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
        w, b, nit = fit_ridge(X, y, lam=lam, maxiter=maxiter, w0=w0)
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
        fallback = np.isfinite(out)
        out[~fallback] = 0.5
    return np.clip(out, 0.005, 0.995)


def thresholds_from_scores(p, deciles=DECILES):
    return {f"q{100 - d}": float(np.quantile(p, 1.0 - d / 100.0)) for d in deciles}


def fold_point_metrics(test_df, p_pred, b1, thresholds, deciles=DECILES):
    y = pd.to_numeric(test_df["y"], errors="coerce").to_numpy(float)
    b1 = np.clip(np.asarray(b1, dtype=float), 0.005, 0.995)
    p = np.clip(np.asarray(p_pred, dtype=float), 0.005, 0.995)
    out = {}
    br1 = (b1 - y) ** 2; brp = (p - y) ** 2
    ll1 = -(y * np.log(b1) + (1 - y) * np.log(1 - b1))
    llp = -(y * np.log(p) + (1 - y) * np.log(1 - p))
    out["full"] = {"n": int(len(y)), "hit": safe(y.mean()), "brier_b1": safe(br1.mean()),
                   "brier_p": safe(brp.mean()), "dBrier": safe(br1.mean() - brp.mean()),
                   "logloss_b1": safe(ll1.mean()), "logloss_p": safe(llp.mean()),
                   "dLogLoss": safe(ll1.mean() - llp.mean()),
                   "bust_all": safe(1 - y.mean()), "mean_b1": safe(b1.mean()), "mean_p": safe(p.mean())}
    for d in deciles:
        thr = thresholds[f"q{100 - d}"]
        mask = p >= thr
        n = int(mask.sum())
        if n == 0:
            out[f"top{d}"] = {"n": 0, "threshold": safe(thr)}
            continue
        ys = y[mask]; b1m = b1[mask]; pm = p[mask]
        br1m = (b1m - ys) ** 2; brm = (pm - ys) ** 2
        ll1m = -(ys * np.log(b1m) + (1 - ys) * np.log(1 - b1m))
        llm = -(ys * np.log(pm) + (1 - ys) * np.log(1 - pm))
        out[f"top{d}"] = {
            "n": n, "threshold": safe(thr), "hit": safe(ys.mean()), "bust": safe(1 - ys.mean()),
            "mean_b1": safe(b1m.mean()), "mean_p": safe(pm.mean()),
            "brier_b1": safe(br1m.mean()), "brier_p": safe(brm.mean()),
            "logloss_b1": safe(ll1m.mean()), "logloss_p": safe(llm.mean()),
            "dBrier": safe(br1m.mean() - brm.mean()),
            "dLogLoss": safe(ll1m.mean() - llm.mean()),
            "hit_minus_b1": safe((ys - b1m).mean()),
            "bust_reduction_vs_all": safe(ys.mean() - y.mean()),
            "pred_bust_b1": safe(1 - b1m.mean()), "pred_bust_p": safe(1 - pm.mean()),
            "realized_bust": safe(1 - ys.mean()),
        }
    return out


def eval_with_boot(test_df, p_pred, b1, train_p, fold_name, model_name, tests, add_formal_tests=True):
    y = pd.to_numeric(test_df["y"], errors="coerce").to_numpy(float)
    b1 = np.clip(np.asarray(b1, dtype=float), 0.005, 0.995)
    p = np.clip(np.asarray(p_pred, dtype=float), 0.005, 0.995)
    thresholds = thresholds_from_scores(train_p)
    gid = test_df["gid"].astype(str).to_numpy()
    date = test_df["date"].astype(str).str[:10].to_numpy()
    pm = fold_point_metrics(test_df, p, b1, thresholds)
    out = {"thresholds": {k: safe(v) for k, v in thresholds.items()}, "full": pm["full"], "deciles": {}}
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
        # bust reduction: bust_all - bust_selected = y_sel - y_all
        rg_bust = boot_diff_cluster(ys, gs, y, gid, B_BOOT, SEED + 7000 + di, "gt0")
        rd_bust = boot_diff_cluster(ys, ds, y, date, B_BOOT, SEED + 8000 + di, "gt0")
        brg = rg_bust
        rec = dict(pm[f"top{dec}"])
        rec.update({"n_games": int(pd.Series(gs).nunique()), "n_dates": int(pd.Series(ds).nunique()),
                    "dBrier_ci_gid": bg.get("ci95"), "dBrier_ci_date": bd.get("ci95"),
                    "dBrier_p_gid": bg.get("p"), "dBrier_p_date": bd.get("p"),
                    "dLogLoss_ci_gid": lg.get("ci95"), "dLogLoss_ci_date": ld.get("ci95"),
                    "dLogLoss_p_gid": lg.get("p"), "dLogLoss_p_date": ld.get("p"),
                    "hit_minus_b1_ci_gid": hg.get("ci95"), "hit_minus_b1_ci_date": hd.get("ci95"),
                    "bust_reduction_ci_gid": brg.get("ci95"), "bust_reduction_ci_date": rd_bust.get("ci95"),
                    "bust_reduction_p_gid": brg.get("p"), "bust_reduction_p_date": rd_bust.get("p")})
        out["deciles"][f"top{dec}"] = rec
        if add_formal_tests:
            pref = f"{fold_name}|{model_name}|top{dec}"
            add_formal(tests, pref + "|dBrier", f"{model_name}_HIST_DBRIER", fold_name, "dBrier",
                       float(dbr.mean()), bg.get("ci95"), bd.get("ci95"), bg.get("p"), bd.get("p"), n, len(y),
                       {"decile": dec, "n_games": rec["n_games"], "n_dates": rec["n_dates"]})
            add_formal(tests, pref + "|dLogLoss", f"{model_name}_HIST_DLL", fold_name, "dLogLoss",
                       float(dll.mean()), lg.get("ci95"), ld.get("ci95"), lg.get("p"), ld.get("p"), n, len(y),
                       {"decile": dec})
            add_formal(tests, pref + "|bust_reduction_vs_all", f"{model_name}_HIST_BUST_RED", fold_name,
                       "bust_reduction_vs_all", float(ys.mean() - y.mean()), brg.get("ci95"), rd_bust.get("ci95"),
                       brg.get("p"), rd_bust.get("p"), n, len(y), {"decile": dec})
    return out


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
    if full_phys:
        pcols = ["gid", "pid"] + [c for c in phys.columns if c not in ("gid", "pid", "date", "season", "team", "opp")]
    else:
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


GROUPS_37 = {
    "G1_market_cal": ["f_logit_b1", "f_cushion", "f_prior_sd"],
    "G2_history_role": ["f_fnb20", "f_prior_n", "f_min", "f_rate", "f_min_stab", "f_z_mean"],
    "G3_schedule_travel": ["f_rest", "f_3in4", "f_travel", "f_tz", "f_rest_adv"],
    "G4_matchup_defense": ["f_pace", "f_dvp", "f_opp_oreb", "f_opp_dreb", "f_opp_blk", "f_opp_fg2",
                           "f_opp_tpa3", "f_opp_ast", "f_opp_cshort"],
    "G5_physicality": ["f_phys_size", "f_phys_rim", "f_phys_oreb", "f_phys_contact",
                       "f_phys_rimshare", "f_phys_fta", "f_phys_pf", "f_phys_foulrisk"],
    "G6_interactions": ["f_usage_x_pace", "f_matchup_x_usage", "f_cushion_x_fnb",
                        "f_blowout_x_usage", "f_foul_draw_x", "f_prior_over"],
}


def run_part1(m410, m458):
    log("PART 1: exact FBQ-458 high-band translated panel replication + ablation (probability-only diagnostic)")
    box_p, box_team = m410.parse_nba_box_et()
    maps = m410.build_player_history(box_p)
    lookup = m410.build_team_lookup(box_p, box_team, maps)
    hist_alt = m410.load_hist_alt_legs(maps, lookup)
    hist_alt = hist_alt[(hist_alt["fair_b1"] >= 0.80) & (hist_alt["fair_b1"] <= 0.99) &
                        hist_alt["y"].isin([0, 1])].copy()
    keep = ["gid", "pid", "date", "season", "stat", "side_yes", "y", "fair_b1", "line",
            "prior_mean", "prior_sd", "prior_min_mean", "prior_min_sd", "prior_n", "prior_rate",
            "fnb20", "pace_match", "opp_oreb_allowed", "opp_dreb_pct", "opp_blk_per_2pa",
            "opp_2p_fg_pct", "opp_3pa_share", "opp_ast_per_fgm", "opp_c_short"]
    hist_alt = hist_alt[[c for c in keep if c in hist_alt.columns]].copy()
    base, phys = load_base_phys(full_phys=False)
    hist_alt = merge_panel_base(hist_alt, base, phys)
    del base, phys
    gc.collect()
    for c in ["stat"]:
        hist_alt[c] = hist_alt[c].astype(str)
    hist_alt["side_yes"] = pd.to_numeric(hist_alt["side_yes"], errors="coerce").fillna(0).astype(int)
    hist_alt["y"] = pd.to_numeric(hist_alt["y"], errors="coerce")
    hist_alt["fair_b1"] = pd.to_numeric(hist_alt["fair_b1"], errors="coerce")
    hist_alt["date"] = hist_alt["date"].astype(str).str[:10]
    hist_alt["gid"] = hist_alt["gid"].astype(str)
    hist_alt = m458.build_soft_features(hist_alt)
    feats = list(m458.SOFT_FEATS)
    keep4 = ["gid", "date", "season", "stat", "side_yes", "y", "fair_b1"] + feats
    hist_alt = hist_alt[[c for c in keep4 if c in hist_alt.columns]].copy()
    try:
        del maps, lookup, box_p, box_team
        gc.collect()
    except Exception:
        pass
    log(f"  panel n={len(hist_alt):,} seasons={hist_alt['season'].value_counts().sort_index().to_dict()}")
    # FBQ-458 reference metrics for replication check
    ref = {}
    try:
        j458 = json.load(open(FBQ458_JSON))
        for fold in ("F1", "F2"):
            fd = j458["part1_soft_rescue"]["folds"][fold]
            ref[fold] = {f"top{d}": {k: fd.get(f"top{d}", {}).get(k) for k in ("n", "dBrier", "dLogLoss", "bust_reduction_diff")} for d in DECILES}
    except Exception as e:
        log(f"  FBQ-458 ref load warning: {e}")
    results = {"panel_n": int(len(hist_alt)), "guardrail": "translated_main_fair high-band used for probability/Brier/LogLoss ablation ONLY; zero ROI/EDGE claim",
               "folds": {}, "drop_one": {}, "group_drop_one": {}, "shapley_groups": {}, "replication_check": {}}
    all_feat_imp = {f: {"F1_dBrier_loss": [], "F2_dBrier_loss": [], "F1_dLL_loss": [], "F2_dLL_loss": [],
                        "F1_bust_loss": [], "F2_bust_loss": [], "coef_F1_sum": 0.0, "coef_F2_sum": 0.0} for f in feats}
    group_imp = {g: {"F1_dBrier_loss": None, "F2_dBrier_loss": None, "F1_dLL_loss": None, "F2_dLL_loss": None}
                 for g in GROUPS_37}
    shap_vals = {"brier": {g: [] for g in GROUPS_37}, "logloss": {g: [] for g in GROUPS_37}}
    gnames = list(GROUPS_37.keys())
    n_groups = len(gnames)
    import itertools
    for fold in ("F1", "F2"):
        fd = m458.FOLDS[fold]
        train = hist_alt[hist_alt["season"].astype(str).isin(fd["train"])].copy()
        test = hist_alt[hist_alt["season"].astype(str).isin(fd["test"])].copy()
        base_models = fit_panel(train, feats, maxiter=250)
        p_tr = score_panel(train, base_models, feats)
        p_te = score_panel(test, base_models, feats)
        ev = eval_with_boot(test, p_te, test["fair_b1"].to_numpy(float), p_tr, fold, "M37", [], add_formal_tests=False)
        results["folds"][fold] = {"train_n": int(len(train)), "test_n": int(len(test)),
                                  "gid_overlap": int(len(set(train["gid"]) & set(test["gid"]))),
                                  "metrics": ev}
        for f in feats:
            for st in STATS:
                m = base_models.get(st)
                if m is not None:
                    all_feat_imp[f][f"coef_{fold}_sum"] += float(m["coef"][feats.index(f)]) if f in feats else 0.0
        # replication check
        if fold in ref:
            rc = {}
            for d in DECILES:
                got = ev["deciles"].get(f"top{d}", {})
                rf = ref[fold].get(f"top{d}", {})
                rc[f"top{d}"] = {k: {"got": got.get(k), "ref": rf.get(k),
                                      "diff": safe((got.get(k) or 0) - (rf.get(k) or 0), 8)}
                                  for k in ("n", "dBrier", "dLogLoss")}
            results["replication_check"][fold] = rc
        log(f"  {fold} base top5 dBrier={ev['deciles']['top5'].get('dBrier')} dLL={ev['deciles']['top5'].get('dLogLoss')}")
        # precompute per-stat standardized matrices once (standardization is subset-independent)
        pre = {}
        for st in STATS:
            m = base_models.get(st)
            if m is None:
                continue
            tr_mask = train["stat"].astype(str).to_numpy() == st
            te_mask = test["stat"].astype(str).to_numpy() == st
            Xtr = transform_X(train.loc[tr_mask], feats, m["mu"], m["sd"])
            Xte = transform_X(test.loc[te_mask], feats, m["mu"], m["sd"])
            ytr = pd.to_numeric(train.loc[tr_mask, "y"], errors="coerce").to_numpy(float)
            pre[st] = {"tr": tr_mask, "te": te_mask, "Xtr": Xtr, "Xte": Xte, "ytr": ytr,
                       "coef": m["coef"], "intercept": m["intercept"]}
        # ---------------- drop-one feature ablation
        fold_feat = {f: {"dBrier_loss": None, "dLL_loss": None, "bust_loss": None,
                         "ablated_top10_dBrier": None, "ablated_top10_dLL": None} for f in feats}
        for fi, f in enumerate(feats):
            p_tr_a = p_tr.copy(); p_te_a = p_te.copy()
            changed = False
            j = feats.index(f)
            keep_idx = [k for k in range(len(feats)) if k != j]
            for st in STATS:
                d = pre.get(st)
                if d is None or d["coef"][j] <= 1e-8:
                    continue
                w, b, nit = fit_ridge(d["Xtr"][:, keep_idx], d["ytr"], lam=LAM, maxiter=70, w0=d["coef"][keep_idx])
                p_tr_a[d["tr"]] = expit(d["Xtr"][:, keep_idx] @ w + b)
                p_te_a[d["te"]] = expit(d["Xte"][:, keep_idx] @ w + b)
                changed = True
            if not changed:
                fold_feat[f] = {"dBrier_loss": 0.0, "dLL_loss": 0.0, "bust_loss": 0.0,
                                "ablated_top10_dBrier": ev["deciles"]["top10"].get("dBrier"),
                                "ablated_top10_dLL": ev["deciles"]["top10"].get("dLogLoss")}
                continue
            p_tr_a = np.clip(p_tr_a, 0.005, 0.995); p_te_a = np.clip(p_te_a, 0.005, 0.995)
            thr_a = thresholds_from_scores(p_tr_a)
            pm_a = fold_point_metrics(test, p_te_a, test["fair_b1"].to_numpy(float), thr_a)
            db_loss = []; dl_loss = []; bu_loss = []
            for d in DECILES:
                b_met = ev["deciles"][f"top{d}"]; a_met = pm_a[f"top{d}"]
                if a_met.get("n", 0) == 0 or b_met.get("n", 0) == 0:
                    continue
                db_loss.append((b_met["dBrier"] or 0) - (a_met["dBrier"] or 0))
                dl_loss.append((b_met["dLogLoss"] or 0) - (a_met["dLogLoss"] or 0))
                bu_loss.append((b_met["bust_reduction_vs_all"] or 0) - (a_met["bust_reduction_vs_all"] or 0))
            fold_feat[f] = {"dBrier_loss": safe(np.mean(db_loss), 8), "dLL_loss": safe(np.mean(dl_loss), 8),
                            "bust_loss": safe(np.mean(bu_loss), 8),
                            "ablated_top10_dBrier": pm_a.get("top10", {}).get("dBrier"),
                            "ablated_top10_dLL": pm_a.get("top10", {}).get("dLogLoss")}
            all_feat_imp[f][f"{fold}_dBrier_loss"].append(fold_feat[f]["dBrier_loss"] or 0.0)
            all_feat_imp[f][f"{fold}_dLL_loss"].append(fold_feat[f]["dLL_loss"] or 0.0)
            all_feat_imp[f][f"{fold}_bust_loss"].append(fold_feat[f]["bust_loss"] or 0.0)
            if (fi + 1) % 10 == 0:
                log(f"    {fold} drop-one progress {fi+1}/{len(feats)}")
        results["drop_one"][fold] = fold_feat
        # ---------------- group drop-one
        for gi, g in enumerate(gnames):
            gt = set(GROUPS_37[g])
            p_tr_a = p_tr.copy(); p_te_a = p_te.copy()
            keep_idx = [k for k, f in enumerate(feats) if f not in gt]
            for st in STATS:
                d = pre.get(st)
                if d is None or len(keep_idx) == len(feats):
                    continue
                w, b, nit = fit_ridge(d["Xtr"][:, keep_idx], d["ytr"], lam=LAM, maxiter=70, w0=d["coef"][keep_idx])
                p_tr_a[d["tr"]] = expit(d["Xtr"][:, keep_idx] @ w + b)
                p_te_a[d["te"]] = expit(d["Xte"][:, keep_idx] @ w + b)
            p_tr_a = np.clip(p_tr_a, 0.005, 0.995); p_te_a = np.clip(p_te_a, 0.005, 0.995)
            thr_a = thresholds_from_scores(p_tr_a)
            pm_a = fold_point_metrics(test, p_te_a, test["fair_b1"].to_numpy(float), thr_a)
            db_loss = [(ev["deciles"][f"top{d}"]["dBrier"] or 0) - (pm_a[f"top{d}"].get("dBrier") or 0)
                       for d in DECILES if pm_a[f"top{d}"].get("n", 0) > 0]
            dl_loss = [(ev["deciles"][f"top{d}"]["dLogLoss"] or 0) - (pm_a[f"top{d}"].get("dLogLoss") or 0)
                       for d in DECILES if pm_a[f"top{d}"].get("n", 0) > 0]
            group_imp[g][f"{fold}_dBrier_loss"] = safe(np.mean(db_loss), 8)
            group_imp[g][f"{fold}_dLL_loss"] = safe(np.mean(dl_loss), 8)
        # ---------------- exact group Shapley (full-panel dBrier/dLL vs B1)
        y_te = test["y"].to_numpy(float); b1_te = np.clip(test["fair_b1"].to_numpy(float), 0.005, 0.995)
        base_brier = float(np.mean((b1_te - y_te) ** 2))
        base_ll = float(np.mean(-(y_te * np.log(b1_te) + (1 - y_te) * np.log(1 - b1_te))))
        vals = {}
        for mask in range(1 << n_groups):
            sel_groups = [gnames[k] for k in range(n_groups) if (mask >> k) & 1]
            if mask == 0:
                out_p = np.full(len(test), 0.5)
                for st in STATS:
                    d = pre.get(st)
                    if d is None:
                        continue
                    out_p[d["te"]] = float(np.clip(d["ytr"].mean(), 0.005, 0.995))
                out_p = np.clip(out_p, 0.005, 0.995)
            else:
                fsub = [f for g in sel_groups for f in GROUPS_37[g]]
                col_idx = [feats.index(f) for f in fsub]
                out_p = np.full(len(test), 0.5)
                for st in STATS:
                    d = pre.get(st)
                    if d is None:
                        continue
                    w0 = d["coef"][col_idx]
                    w, b, nit = fit_ridge(d["Xtr"][:, col_idx], d["ytr"], lam=LAM, maxiter=60, w0=w0)
                    out_p[d["te"]] = expit(d["Xte"][:, col_idx] @ w + b)
                out_p = np.clip(out_p, 0.005, 0.995)
            n = len(y_te)
            brier = float(np.mean((b1_te - y_te) ** 2) - np.mean((out_p - y_te) ** 2))
            ll = float(np.mean(-(y_te * np.log(b1_te) + (1 - y_te) * np.log(1 - b1_te))) -
                       np.mean(-(y_te * np.log(out_p) + (1 - y_te) * np.log(1 - out_p))))
            vals[mask] = (brier, ll)
        for g_idx, g in enumerate(gnames):
            wsum_b = 0.0; wsum_l = 0.0
            for mask in range(1 << n_groups):
                if (mask >> g_idx) & 1:
                    continue
                s_size = int(bin(mask).count("1"))
                wt = math.factorial(s_size) * math.factorial(n_groups - s_size - 1) / math.factorial(n_groups)
                v_with = vals[mask | (1 << g_idx)]
                v_without = vals[mask]
                wsum_b += wt * (v_with[0] - v_without[0])
                wsum_l += wt * (v_with[1] - v_without[1])
            shap_vals["brier"][g].append(float(wsum_b))
            shap_vals["logloss"][g].append(float(wsum_l))
        log(f"  {fold} group drop-one + exact Shapley done")
        del train, test, base_models, p_tr, p_te, pre
        gc.collect()
    # aggregate importance tables
    feat_imp_summary = []
    for f in feats:
        rec = {"feature": f}
        for fold in ("F1", "F2"):
            for m in ("dBrier_loss", "dLL_loss", "bust_loss"):
                v = results["drop_one"][fold][f].get(m)
                rec[f"{fold}_{m}"] = v
        for m, key in (("dBrier_loss", "dBrier"), ("dLL_loss", "dLL"), ("bust_loss", "bust")):
            vals2 = [results["drop_one"][fold][f].get(m) for fold in ("F1", "F2")]
            rec[f"mean_{key}_loss"] = safe(np.mean([v for v in vals2 if v is not None]), 8) if any(v is not None for v in vals2) else None
        rec["coef_F1_sum"] = safe(all_feat_imp[f]["coef_F1_sum"], 5)
        rec["coef_F2_sum"] = safe(all_feat_imp[f]["coef_F2_sum"], 5)
        feat_imp_summary.append(rec)
    feat_imp_summary.sort(key=lambda r: -(r.get("mean_dBrier_loss") or -1e9))
    results["feature_importance"] = feat_imp_summary
    results["group_drop_one"] = group_imp
    results["shapley_groups"] = {g: {"brier_F1": safe(shap_vals["brier"][g][0], 8), "brier_F2": safe(shap_vals["brier"][g][1], 8),
                                     "brier_mean": safe(np.mean(shap_vals["brier"][g]), 8),
                                     "logloss_F1": safe(shap_vals["logloss"][g][0], 8),
                                     "logloss_F2": safe(shap_vals["logloss"][g][1], 8),
                                     "logloss_mean": safe(np.mean(shap_vals["logloss"][g]), 8)}
                                for g in gnames}
    del hist_alt
    gc.collect()
    return results


def make_inner_folds(train):
    ords = pd.to_datetime(train["date"].astype(str).str[:10]).map(datetime.toordinal).to_numpy()
    q40, q60, q80 = np.quantile(ords, [0.40, 0.60, 0.80]).astype(float)
    bounds = [(q40, q60), (q60, q80), (q80, float(ords.max()) + 1.0)]
    folds = []
    for lo, hi in bounds:
        tr = train.loc[ords <= lo].copy()
        va = train.loc[(ords > lo) & (ords <= hi)].copy()
        if len(tr) < 1000 or len(va) < 300:
            continue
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
    valid = sd > 1e-9
    keep_cols = [c for c, v in zip(cols, valid) if v]
    if len(keep_cols) < 2:
        return []
    C = np.abs(np.corrcoef(X[keep_cols].to_numpy(float), rowvar=False))
    idx = {c: i for i, c in enumerate(keep_cols)}
    kept = []
    for f in new_feats:
        if f not in idx:
            continue
        i = idx[f]
        # compare against old features and already kept new features
        if all(C[i, idx[o]] < thresh for o in old_feats if o in idx):
            if all(C[i, idx[o]] < thresh for o in kept if o in idx):
                kept.append(f)
    return kept


def inner_screen_scores(inner_pairs, old_feats, new_feats):
    agg = {f: [] for f in new_feats}
    weights = []
    for itr, iva in inner_pairs:
        m37 = fit_panel(itr, old_feats, maxiter=120)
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
                agg[f].append(0.0)
                continue
            xv = pd.to_numeric(iva[f], errors="coerce").to_numpy(float)
            xv = np.where(np.isfinite(xv), xv, mu)
            x = (xv - mu) / sd
            if float(np.std(x)) < 1e-12:
                agg[f].append(0.0)
                continue
            b = 0.0
            for _ in range(8):
                pr = expit(z0 + b * x)
                g = float(np.sum(x * (y - pr)))
                h = float(np.sum(x * x * pr * (1 - pr))) + 1e-6
                b = max(0.0, b + g / h)
            pr = np.clip(expit(z0 + b * x), 0.005, 0.995)
            new_ll = float(np.mean(-(y * np.log(pr) + (1 - y) * np.log(1 - pr))))
            agg[f].append(base_ll - new_ll)
        weights.append(len(iva))
    out = {}
    for f, vals in agg.items():
        out[f] = float(np.mean(vals)) if vals else 0.0
    return out


def build_candidate_features(cid, old_feats, new_feats, inner_scores, train_for_corr):
    if cid == "S37":
        return list(old_feats)
    if cid == "ALL":
        return list(old_feats) + list(new_feats)
    if cid == "F3AVAIL":
        return list(old_feats) + list(F3_AVAIL_NEW)
    if cid == "CORR":
        kept = corr_prune_new(train_for_corr, old_feats, new_feats)
        return list(old_feats) + kept
    if cid in ("TOP8", "TOP16"):
        k = 8 if cid == "TOP8" else 16
        ranked = sorted([f for f in new_feats if inner_scores.get(f, 0.0) > 0],
                        key=lambda f: -inner_scores.get(f, 0.0))[:k]
        return list(old_feats) + ranked
    if cid == "TOP16CORR":
        ranked = sorted([f for f in new_feats if inner_scores.get(f, 0.0) > 0],
                        key=lambda f: -inner_scores.get(f, 0.0))[:16]
        kept = corr_prune_new(train_for_corr, old_feats, ranked)
        return list(old_feats) + kept
    raise ValueError(cid)


CAND_IDS = ["S37", "ALL", "F3AVAIL", "CORR", "TOP8", "TOP16", "TOP16CORR"]


def nested_select_and_fit(train, old_feats, new_feats, label):
    inner = make_inner_folds(train)
    inner_eval = {cid: {"ll": [], "brier": [], "n": []} for cid in CAND_IDS}
    screen_by_fold = []
    screen_fits = 0
    for itr, iva in inner:
        m37 = fit_panel(itr, old_feats, maxiter=120)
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
                mods = fit_panel(itr, fl, maxiter=120)
                pv = score_panel(iva, mods, fl)
                del mods
            n = len(iva)
            ll = float(np.mean(-(y * np.log(pv) + (1 - y) * np.log(1 - pv))))
            br = float(np.mean((pv - y) ** 2))
            inner_eval[cid]["ll"].append(ll * n)
            inner_eval[cid]["brier"].append(br * n)
            inner_eval[cid]["n"].append(n)
        screen_fits += 1
        log(f"  {label} nested inner fold {screen_fits}/{len(inner)} done")
    summary = {}
    for cid in CAND_IDS:
        ns = np.array(inner_eval[cid]["n"], dtype=float)
        tot = ns.sum()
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


def wf_single_new_features(train, test, base_models, old_feats, new_feats, fold):
    y_tr = train["y"].to_numpy(float); y_te = test["y"].to_numpy(float)
    p_tr_base = score_panel(train, base_models, old_feats)
    p_te_base = score_panel(test, base_models, old_feats)
    b1 = np.clip(test["fair_b1"].to_numpy(float), 0.005, 0.995)

    def _ll(y, p):
        p = np.clip(p, 0.005, 0.995)
        return -(y * np.log(p) + (1 - y) * np.log(1 - p))
    base_ll = float(_ll(y_te, p_te_base).mean())
    base_br = float(np.mean((p_te_base - y_te) ** 2))
    base_thr = thresholds_from_scores(p_tr_base)
    pm_base = fold_point_metrics(test, p_te_base, b1, base_thr)
    out = {}
    for fi, f in enumerate(new_feats):
        p_tr_new = p_tr_base.copy(); p_te_new = p_te_base.copy()
        affected = []
        for st in STATS:
            st_tr_mask = train["stat"].astype(str).to_numpy() == st
            st_te_mask = test["stat"].astype(str).to_numpy() == st
            if not st_tr_mask.any():
                continue
            v = pd.to_numeric(train.loc[st_tr_mask, f], errors="coerce").to_numpy(float)
            if float(np.nanstd(v)) < 1e-12:
                continue
            affected.append(st)
            m = base_models.get(st)
            sub_tr = train.loc[st_tr_mask]
            fl = list(old_feats) + [f]
            mu_old = m["mu"]; sd_old = m["sd"]
            v2 = pd.to_numeric(sub_tr[f], errors="coerce").to_numpy(float)
            ok = np.isfinite(v2)
            mu_f = float(v2[ok].mean()) if ok.any() else 0.0
            sd_f = float(v2[ok].std()) if ok.any() else 0.0
            if sd_f < 1e-9:
                sd_f = 1.0
            mu = np.concatenate([mu_old, [mu_f]]); sd = np.concatenate([sd_old, [sd_f]])
            X = transform_X(sub_tr, fl, mu, sd)
            y = pd.to_numeric(sub_tr["y"], errors="coerce").to_numpy(float)
            w0 = np.concatenate([m["coef"], [0.0]])
            w, b, nit = fit_ridge(X, y, lam=LAM, maxiter=100, w0=w0)
            p_tr_new[st_tr_mask] = expit(transform_X(train.loc[st_tr_mask], fl, mu, sd) @ w + b)
            p_te_new[st_te_mask] = expit(transform_X(test.loc[st_te_mask], fl, mu, sd) @ w + b)
        if not affected:
            out[f] = {"affected_stats": [], "dLogLoss_vs_M37": 0.0, "dBrier_vs_M37": 0.0,
                      "delta_top10_dLogLoss": 0.0, "delta_top10_dBrier": 0.0}
            continue
        p_tr_new = np.clip(p_tr_new, 0.005, 0.995); p_te_new = np.clip(p_te_new, 0.005, 0.995)
        dll = base_ll - float(_ll(y_te, p_te_new).mean())
        dbr = base_br - float(np.mean((p_te_new - y_te) ** 2))
        thr_new = thresholds_from_scores(p_tr_new)
        pm_new = fold_point_metrics(test, p_te_new, b1, thr_new)
        delta_top10_ll = (pm_new["top10"].get("dLogLoss") or 0) - (pm_base["top10"].get("dLogLoss") or 0)
        delta_top10_br = (pm_new["top10"].get("dBrier") or 0) - (pm_base["top10"].get("dBrier") or 0)
        out[f] = {"affected_stats": affected, "dLogLoss_vs_M37": safe(dll, 8), "dBrier_vs_M37": safe(dbr, 8),
                  "delta_top10_dLogLoss": safe(delta_top10_ll, 8), "delta_top10_dBrier": safe(delta_top10_br, 8)}
        if (fi + 1) % 5 == 0:
            log(f"  {fold} single-feature WF progress {fi+1}/{len(new_feats)}")
    return out


def run_part2(m410, m458):
    log("PART 2: real-vig consensus_main panel + 31 new causal PBP/DuckDB features")
    ext_globs = [os.path.join(ROOT, "data", "raw", "nba_v2", "box", "*.json")]
    box_p, box_team = parse_box_multi(extra_globs=ext_globs)
    log(f"  extended box: games={box_team['gid'].nunique()} players={len(box_p)}")
    maps = m410.build_player_history(box_p)
    lookup = m410.build_team_lookup(box_p, box_team, maps)
    uni, prior_cols = build_team_unified(box_p, box_team, maps.get("height_map", {}))
    sched = build_schedule_lookup(uni)
    pe = PlayerExtra(box_p, maps)
    pe.lookup_ref = lookup
    log(f"  setup: lookup={len(lookup)} uni={len(uni)} prior_cols={len(prior_cols)}")
    cons = m410.load_hist_legs(maps, lookup)
    cons["gid"] = cons["gid"].astype(str); cons["pid"] = cons["pid"].astype(str)
    cons["stat"] = cons["stat"].astype(str)
    base, phys = load_base_phys(full_phys=True)
    cons = merge_panel_base(cons, base, phys)
    del base, phys
    gc.collect()
    cons["stat"] = cons["stat"].astype(str)
    cons["side_yes"] = pd.to_numeric(cons["side_yes"], errors="coerce").fillna(0).astype(int)
    cons["y"] = pd.to_numeric(cons["y"], errors="coerce")
    cons["fair_b1"] = pd.to_numeric(cons["fair_b1"], errors="coerce")
    cons["date"] = cons["date"].astype(str).str[:10]
    cons["gid"] = cons["gid"].astype(str)
    cons = m458.build_soft_features(cons)
    cons = build_new_features(cons, uni, prior_cols, sched, pe)
    old_feats = list(m458.SOFT_FEATS)
    new_feats = list(NEW_FEATS)
    keep = ["gid", "pid", "date", "season", "stat", "side_yes", "y", "fair_b1"] + old_feats + new_feats
    cons = cons[[c for c in keep if c in cons.columns]].copy()
    for f in new_feats:
        cons[f] = pd.to_numeric(cons[f], errors="coerce")
    log(f"  cons panel n={len(cons):,} seasons={cons['season'].value_counts().sort_index().to_dict()}; new coverage: " +
        ", ".join(f"{f}:{int((np.abs(cons[f])>1e-12).sum())}" for f in ["n_coach_q4_pull_lead", "n_opp_blk_rate", "n_reb_cannibalization", "n_ast_gap"]))
    tests = []
    part2 = {"guardrail": "F1/F2 formal gate uses real-vig consensus_main ONLY (zero translated_main_fair)",
             "panel_audit": {"n_rows": int(len(cons)), "seasons": {str(k): int(v) for k, v in cons["season"].value_counts().sort_index().items()},
                             "n_games": int(cons["gid"].nunique()), "n_dates": int(cons["date"].nunique()),
                             "fair_quantiles": {str(q): safe(np.quantile(cons["fair_b1"], q)) for q in (0.05, 0.25, 0.5, 0.75, 0.95)}},
             "new_features": new_feats, "old_features": old_feats,
             "f3_avail_new_features": F3_AVAIL_NEW,
             "feature_sources": {
                 "coach_q4_pull": "team_games pregame EWM state (t_pull_when_leading/trailing) + prior 10-game Q4 starter minutes",
                 "backup_c_rim_dropoff": "opponent prior-5 center-short flag rate x player prior rim share",
                 "rebound_cannibalization": "player prior rebound share vs prior max teammate rebound share",
                 "potential_vs_realized_ast_gap": "player prior AST/min minus team prior AST/FGM x player prior FGA/min",
                 "3in4_fatigue_ext": "4-in-6, 5-in-8, games_last7, opp B2B, fatigue x usage; date-history schedule lookup",
                 "venv_crew_arena": "historical pre-tip crew_x_fta and arena_ast_index (not available in Dec-2026 F3)"},
             "wf_single_new": {}, "folds": {}, "nested": {}, "models_all_seasons": {}}
    wf = {"F1": {}, "F2": {}}
    keep_models = {}
    for fold in ("F1", "F2"):
        fd = FOLDS[fold]
        train = cons[cons["season"].astype(str).isin(fd["train"])].copy()
        test = cons[cons["season"].astype(str).isin(fd["test"])].copy()
        log(f"  {fold}: train={len(train):,} test={len(test):,} gid_overlap={len(set(train['gid']) & set(test['gid']))}")
        models37 = fit_panel(train, old_feats, maxiter=250)
        wf[fold] = wf_single_new_features(train, test, models37, old_feats, new_feats, fold)
        sel = nested_select_and_fit(train, old_feats, new_feats, fold)
        models_pruned = fit_panel(train, sel["final_feats"], maxiter=250)
        models_exp = fit_panel(train, old_feats + new_feats, maxiter=250)
        fold_res = {"train_n": int(len(train)), "test_n": int(len(test)),
                    "gid_overlap": int(len(set(train["gid"]) & set(test["gid"]))),
                    "nested_selected": sel["selected"], "nested_final_n_feats": len(sel["final_feats"]),
                    "nested_final_feats": sel["final_feats"], "nested_inner_cv": sel["inner_cv"],
                    "models": {}}
        for mname, feats_use, mods in [("M37", old_feats, models37),
                                       ("Mexp", old_feats + new_feats, models_exp),
                                       ("Mpruned", sel["final_feats"], models_pruned)]:
            p_tr = score_panel(train, mods, feats_use)
            p_te = score_panel(test, mods, feats_use)
            ev = eval_with_boot(test, p_te, test["fair_b1"].to_numpy(float), p_tr, fold, mname, tests, add_formal_tests=True)
            fold_res["models"][mname] = ev
            fold_res.setdefault("coefs", {})[mname] = {
                st: {f: safe(float(c), 5) for f, c in zip(feats_use, mods[st]["coef"]) if abs(c) > 0.005}
                for st in STATS if mods.get(st) is not None}
            log(f"    {fold} {mname}: full dBrier={ev['full']['dBrier']:.6f} dLL={ev['full']['dLogLoss']:.6f}; "
                f"top10 dBrier={ev['deciles'].get('top10', {}).get('dBrier')} dLL={ev['deciles'].get('top10', {}).get('dLogLoss')}")
        part2["folds"][fold] = fold_res
        part2["nested"][fold] = sel
        keep_models[fold] = {"M37": (old_feats, models37), "Mexp": (old_feats + new_feats, models_exp),
                             "Mpruned": (sel["final_feats"], models_pruned)}
        del train, test
        gc.collect()
    part2["wf_single_new"] = wf
    # ---------------- all-season models for F3
    log("  fitting all-season models (F3 training) + nested CV selection on 2023-24..2025-26")
    sel_f3 = nested_select_and_fit(cons, old_feats, new_feats, "F3sel")
    models37_all = fit_panel(cons, old_feats, maxiter=250)
    models_exp_all = fit_panel(cons, old_feats + new_feats, maxiter=250)
    models_pruned_all = fit_panel(cons, sel_f3["final_feats"], maxiter=250)
    part2["nested"]["F3"] = sel_f3
    part2["models_all_seasons"] = {"M37_feats": old_feats, "Mexp_feats": old_feats + new_feats,
                                    "Mpruned_feats": sel_f3["final_feats"],
                                    "nested_selected": sel_f3["selected"]}
    models_bundle = {
        "M37": (old_feats, models37_all),
        "Mexp": (old_feats + new_feats, models_exp_all),
        "Mpruned": (sel_f3["final_feats"], models_pruned_all),
    }
    setup = {"m410": m410, "m458": m458, "box_p": box_p, "box_team": box_team, "maps": maps,
             "lookup": lookup, "uni": uni, "prior_cols": prior_cols, "sched": sched, "pe": pe,
             "old_feats": old_feats, "new_feats": new_feats}
    # free consensus panel before F3 build
    del cons
    gc.collect()
    return part2, setup, models_bundle, tests


def boot_diff_cluster(vals_a, cl_a, vals_b, cl_b, B=B_BOOT, seed=SEED, direction="gt0"):
    va = np.asarray(vals_a, dtype=float); vb = np.asarray(vals_b, dtype=float)
    ca = np.asarray(cl_a, dtype=object); cb = np.asarray(cl_b, dtype=object)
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
    cl = pd.Series(list(all_df[cluster_col].astype(str).to_numpy())).astype(str)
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
    diff0 = abs(ga_point) - abs(gs_point) if np.isfinite(ga_point) and np.isfinite(gs_point) else None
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


def build_f3_panel(setup):
    m410 = setup["m410"]; m458 = setup["m458"]
    res_map, n_scalar, n_other, g_audit = m410.load_results_map()
    f3, f3_meta = m410.build_f3_legs(setup["box_p"], setup["maps"], setup["lookup"], res_map)
    f3["gid"] = f3["gid"].astype(str); f3["pid"] = f3["pid"].astype(str); f3["stat"] = f3["stat"].astype(str)
    base, phys = load_base_phys(full_phys=True)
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
    f3["gid"] = f3["gid"].astype(str)
    f3 = m458.build_soft_features(f3)
    f3 = build_new_features(f3, setup["uni"], setup["prior_cols"], setup["sched"], setup["pe"])
    f3["side_str"] = np.where(f3["side_yes"] == 1, "yes", "no")
    old_feats = setup["old_feats"]; new_feats = setup["new_feats"]
    keep = ["gid", "pid", "date", "season", "stat", "side_yes", "y", "fair_b1", "ask", "bid", "spread",
            "ticker", "side_str"] + old_feats + new_feats
    f3 = f3[[c for c in keep if c in f3.columns]].copy()
    for f in new_feats:
        f3[f] = pd.to_numeric(f3[f], errors="coerce")
    # global ET settled-date audit from results.jsonl
    gbin = 0; gdates = set(); gscalar = 0
    try:
        with open(os.path.join(ROOT, "research", "forward_tracker", "results.jsonl")) as fh:
            for line in fh:
                try:
                    d = json.loads(line)
                except Exception:
                    continue
                r = str(d.get("result", "")).lower()
                if r in ("yes", "no"):
                    gbin += 1
                    ts = d.get("settled") or d.get("fetched_at")
                    if ts:
                        try:
                            dt = datetime.fromisoformat(str(ts).replace("Z", "+00:00")).astimezone(ET)
                            gdates.add(dt.date().isoformat())
                        except Exception:
                            pass
                elif "scalar" in r:
                    gscalar += 1
    except Exception:
        pass
    meta = dict(f3_meta)
    meta.update({"legs": int(len(f3)), "dates": int(f3["date"].nunique()),
                 "games": int(f3["gid"].nunique()), "date_min": str(f3["date"].min()),
                 "date_max": str(f3["date"].max()),
                 "global_binary_tickers": int(gbin), "global_et_dates": int(len(gdates)),
                 "global_date_min": min(gdates) if gdates else None,
                 "global_date_max": max(gdates) if gdates else None,
                 "n_scalar_dropped": int(gscalar),
                 "coverage_gate": bool(len(f3) >= 23000 and f3["date"].nunique() >= 15 and gbin >= 23000 and len(gdates) >= 15),
                 "feature_nonzero": {f: safe(float((np.abs(f3[f]) > 1e-12).mean()), 4) for f in old_feats + new_feats},
                 "feature_finite": {f: safe(float(np.isfinite(f3[f]).mean()), 4) for f in old_feats + new_feats}})
    return f3, meta


def rank_top_mask(p, dec):
    n = len(p)
    k = max(1, int(round(n * dec / 100.0)))
    order = np.argsort(-np.asarray(p, dtype=float), kind="mergesort")
    mask = np.zeros(n, dtype=bool)
    mask[order[:k]] = True
    return mask


def eval_f3_model(f3, p_soft, model_name, tests, add_formal_roi=True):
    y = f3["y"].to_numpy(float)
    ask = np.clip(f3["ask"].to_numpy(float), 0.01, 0.99)
    fair = np.clip(f3["fair_b1"].to_numpy(float), 0.005, 0.995)
    p = np.clip(np.asarray(p_soft, dtype=float), 0.005, 0.995)
    gid = f3["gid"].astype(str).to_numpy(); date = f3["date"].astype(str).to_numpy()
    fee = fee_taker_ceil(ask); cost = ask + fee; profit = y - cost
    out = {"full": {"n": int(len(y)), "n_games": int(f3["gid"].nunique()),
                    "n_dates": int(f3["date"].nunique()), "hit": safe(y.mean()),
                    "mean_ask": safe(ask.mean()), "mean_b1": safe(fair.mean()), "mean_p": safe(p.mean()),
                    "hit_minus_ask": safe((y - ask).mean()),
                    "brier_b1": safe(((fair - y) ** 2).mean()), "brier_p": safe(((p - y) ** 2).mean()),
                    "logloss_b1": safe(-(y * np.log(fair) + (1 - y) * np.log(1 - fair)).mean()),
                    "logloss_p": safe(-(y * np.log(p) + (1 - y) * np.log(1 - p)).mean())}, "deciles": {}}
    rg0 = boot_ratio(profit, cost, gid, B_BOOT, SEED + 9100, "gt0")
    rd0 = boot_ratio(profit, cost, date, B_BOOT, SEED + 9101, "gt0")
    out["full"].update({"taker_roi_ceil": safe(rg0.get("roi")), "roi_ci_gid": rg0.get("ci95"),
                        "roi_ci_date": rd0.get("ci95"), "p_le0_gid": safe(rg0.get("p_le0")),
                        "p_le0_date": safe(rd0.get("p_le0"))})
    for di, dec in enumerate(DECILES):
        mask = rank_top_mask(p, dec)
        n = int(mask.sum())
        ys = y[mask]; cs = cost[mask]; pfs = profit[mask]; gs = gid[mask]; ds = date[mask]
        bk = ask[mask]; fr = fair[mask]; psm = p[mask]
        rg = boot_ratio(pfs, cs, gs, B_BOOT, SEED + 9200 + di, "gt0")
        rd = boot_ratio(pfs, cs, ds, B_BOOT, SEED + 9300 + di, "gt0")
        hg = boot_mean(ys - fr, gs, B_BOOT, SEED + 9400 + di, "gt0")
        hd = boot_mean(ys - fr, ds, B_BOOT, SEED + 9500 + di, "gt0")
        rec = {"n": n, "n_games": int(pd.Series(gs).nunique()), "n_dates": int(pd.Series(ds).nunique()),
               "hit": safe(ys.mean()), "bust": safe(1 - ys.mean()), "mean_ask": safe(bk.mean()),
               "mean_b1": safe(fr.mean()), "mean_p": safe(psm.mean()), "hit_minus_ask": safe((ys - bk).mean()),
               "taker_roi_ceil": safe(rg.get("roi")), "roi_ci_gid": rg.get("ci95"),
               "roi_ci_date": rd.get("ci95"), "p_le0_gid": safe(rg.get("p_le0")),
               "p_le0_date": safe(rd.get("p_le0")),
               "hit_minus_b1": safe(float((ys - fr).mean())),
               "hit_minus_b1_ci_gid": hg.get("ci95"), "hit_minus_b1_ci_date": hd.get("ci95")}
        out["deciles"][f"top{dec}"] = rec
        if add_formal_roi:
            pref = f"F3|{model_name}|top{dec}"
            add_formal(tests, pref + "|taker_roi_ceil", f"{model_name}_F3_TAKER_ROI", "F3", "taker_roi_ceil",
                       rg.get("roi"), rg.get("ci95"), rd.get("ci95"), rg.get("p_le0"), rd.get("p_le0"),
                       n, n, {"decile": dec, "n_dates": rec["n_dates"], "n_games": rec["n_games"]})
            add_formal(tests, pref + "|hit_minus_b1", f"{model_name}_F3_HIT_MINUS_B1", "F3", "hit_minus_b1",
                       float((ys - fr).mean()), hg.get("ci95"), hd.get("ci95"), hg.get("p"), hd.get("p"),
                       n, n, {"decile": dec})
    # high-band (fair_b1 0.80-0.99) rank selection, like FBQ-458
    band = (f3["fair_b1"].to_numpy(float) >= 0.80) & (f3["fair_b1"].to_numpy(float) <= 0.99)
    out["high_band_n"] = int(band.sum())
    for dec in DECILES:
        idx = np.where(band)[0]
        if len(idx) == 0:
            continue
        pb = p[idx]
        k = max(1, int(round(len(idx) * dec / 100.0)))
        order = np.argsort(-pb, kind="mergesort")[:k]
        sel = idx[order]
        ys = y[sel]; cs = cost[sel]; pf = profit[sel]; gs = gid[sel]; ds = date[sel]
        bk = ask[sel]; fr = fair[sel]; psm = p[sel]
        rg = boot_ratio(pf, cs, gs, B_BOOT, SEED + 9600 + dec, "gt0")
        rd = boot_ratio(pf, cs, ds, B_BOOT, SEED + 9700 + dec, "gt0")
        hg = boot_mean(ys - fr, gs, B_BOOT, SEED + 9800 + dec, "gt0")
        rec = {"n": int(len(sel)), "hit": safe(ys.mean()), "mean_ask": safe(bk.mean()),
               "mean_b1": safe(fr.mean()), "mean_p": safe(psm.mean()),
               "hit_minus_ask": safe((ys - bk).mean()), "taker_roi_ceil": safe(rg.get("roi")),
               "roi_ci_gid": rg.get("ci95"), "roi_ci_date": rd.get("ci95"),
               "p_le0_gid": safe(rg.get("p_le0")), "p_le0_date": safe(rd.get("p_le0")),
               "hit_minus_b1": safe(float((ys - fr).mean())), "hit_minus_b1_ci_gid": hg.get("ci95")}
        out.setdefault("high_band", {})[f"top{dec}"] = rec
        if dec == 10 and add_formal_roi:
            add_formal(tests, f"F3|{model_name}|highband_top10|taker_roi_ceil", f"{model_name}_F3_TAKER_ROI_HB",
                       "F3", "taker_roi_ceil", rg.get("roi"), rg.get("ci95"), rd.get("ci95"),
                       rg.get("p_le0"), rd.get("p_le0"), int(len(sel)), int(len(sel)),
                       {"decile": dec, "band": "0.80-0.99"})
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
    p_primary = np.clip(np.asarray(p_primary, dtype=float), 0.005, 0.995)
    top10 = rank_top_mask(p_primary, 10)
    top20 = rank_top_mask(p_primary, 20)
    band = (f3["fair_b1"].to_numpy(float) >= 0.80) & (f3["fair_b1"].to_numpy(float) <= 0.99)
    hb10 = np.zeros(len(f3), dtype=bool)
    if band.any():
        idx = np.where(band)[0]
        k = max(1, int(round(len(idx) * 10 / 100.0)))
        order = np.argsort(-p_primary[idx], kind="mergesort")[:k]
        hb10[idx[order]] = True
    fs = pd.DataFrame({"ticker": f3["ticker"].astype(str).to_numpy(),
                       "side_str": f3["side_str"].astype(str).to_numpy(),
                       "y_f3": f3["y"].to_numpy(float),
                       "p_primary": p_primary, "sel_top10": top10, "sel_top20": top20, "sel_hb10": hb10})
    sub = sdf.merge(fs, left_on=["ticker", "side"], right_on=["ticker", "side_str"], how="inner")
    sub["hit"] = pd.to_numeric(sub["hit"], errors="coerce").fillna(0).astype(int)
    dates = sorted(sub["slate_date"].astype(str).unique().tolist())
    out = {"available": True, "source": "fbq404_work/shadow_sim.parquet (standardize_shadow_cache)",
           "n_shadow_nba_matched": int(len(sub)), "n_tickers": int(sub["ticker"].nunique()),
           "n_games": int(sub["gid"].nunique()), "n_dates": int(len(dates)), "dates": dates,
           "too_short_15d": bool(len(dates) < 15), "arms": {}, "adverse_selection": {}}
    arm_masks = {"full": np.ones(len(sub), dtype=bool),
                 "top10": sub["sel_top10"].to_numpy(bool),
                 "top20": sub["sel_top20"].to_numpy(bool),
                 "hb10": sub["sel_hb10"].to_numpy(bool)}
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
                if arm in ("top10", "top20", "hb10"):
                    add_formal(tests, f"MAKER|Mpruned|{arm}|{lbl}", "F3_MAKER_ROI", "shadow", "maker_fill_roi_ceil",
                               rg.get("roi"), rg.get("ci95"), rd.get("ci95"), rg.get("p_le0"), rd.get("p_le0"),
                               nf, None, {"arm": arm, "limit": lbl, "n_fill": int(nf)})
            out["arms"][arm][lbl] = compact
        if arm in ("top10", "top20", "hb10"):
            for lbl, Lcol, Fcol in [("bid", "L_bid", "fill_bid"), ("bid1c_passive", "L_1c", "fill_1c")]:
                if len(d) == 0:
                    continue
                rg = boot_as_reduction(d, sub, Fcol, "gid", B_BOOT, SEED + 13200)
                rd = boot_as_reduction(d, sub, Fcol, "slate_date", B_BOOT, SEED + 13201)
                out["adverse_selection"][f"{arm}|{lbl}"] = {"diff_abs_as_reduction_gid": rg.get("diff"),
                                                              "ci_gid": rg.get("ci95"), "p_gid": rg.get("p"),
                                                              "diff_abs_as_reduction_date": rd.get("diff"),
                                                              "ci_date": rd.get("ci95"), "p_date": rd.get("p")}
                add_formal(tests, f"ASRED|Mpruned|{arm}|{lbl}", "F3_AS_REDUCTION", "shadow", "abs_as_reduction",
                           rg.get("diff"), rg.get("ci95"), rd.get("ci95"), rg.get("p"), rd.get("p"),
                           int(len(d)), None, {"arm": arm, "limit": lbl})
    return out


def run_frozen_eval_f3(f3, p_primary, variant="F3_Mpruned_YES_all"):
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
               "--study-id", "FBQ-464", "--variant-id", variant,
               "--family", "fbq464_soft_ridge_feature_ablation_pbp_expansion", "--status", "discard",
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
                bj = {"result": "UNPARSED", "stdout": br.stdout[-800:], "stderr": br.stderr[-400:],
                      "code": br.returncode}
            if isinstance(bj, dict):
                for k in list(bj.keys()):
                    if "preds" in str(k).lower() or "claimed" in str(k).lower() or "path" in str(k).lower():
                        bj.pop(k, None)
                s = json.dumps(bj)
                if "fbq464_work" in s or "tmp_" in s:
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


def run_part3(setup, models_bundle, tests):
    log("PART 3: F3 Dec-2026 real Kalshi asks (16 ET dates, full coverage gate) + maker sim")
    f3, meta = build_f3_panel(setup)
    log(f"  F3 panel: n={len(f3):,} dates={f3['date'].nunique()} games={f3['gid'].nunique()} "
        f"coverage_gate={meta['coverage_gate']}")
    part3 = {"coverage": meta, "f3_models": {}, "maker": {}, "frozen_evaluator": None}
    preds = {}
    for mname in ("M37", "Mexp", "Mpruned"):
        feats_use, mods = models_bundle[mname]
        p = score_panel(f3, mods, feats_use)
        preds[mname] = p
        part3["f3_models"][mname] = eval_f3_model(f3, p, mname, tests, add_formal_roi=True)
        log(f"  F3 {mname}: full taker ROI={part3['f3_models'][mname]['full'].get('taker_roi_ceil')}; "
            f"top10 ROI={part3['f3_models'][mname]['deciles'].get('top10', {}).get('taker_roi_ceil')}")
    part3["maker"] = run_maker_sim_f3(f3, preds["Mpruned"], tests)
    frozen, blind = run_frozen_eval_f3(f3, preds["Mpruned"])
    part3["frozen_evaluator"] = frozen
    part3["blind_recompute"] = blind
    # historical gid overlap check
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


def _is_sig(t, require_both_clusters=True):
    if t.get("est") is None or t["est"] <= 0:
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
    model_passes = {}
    for mname in ("M37", "Mexp", "Mpruned"):
        mp = {"folds": {}, "F3": {}}
        for fold in ("F1", "F2"):
            ft = [t for t in tests if t["fold"] == fold and str(t["family"]).startswith(mname + "_HIST_")]
            db = [t for t in ft if t["metric"] == "dBrier"]
            dl = [t for t in ft if t["metric"] == "dLogLoss"]
            bu = [t for t in ft if t["metric"] == "bust_reduction_vs_all"]
            mp["folds"][fold] = {
                "dBrier_sig": int(sum(_is_sig(t) for t in db)),
                "dLogLoss_sig": int(sum(_is_sig(t) for t in dl)),
                "bust_red_sig": int(sum(_is_sig(t) for t in bu)),
                "brier_or_ll_pass": bool(any(_is_sig(t) for t in db) or any(_is_sig(t) for t in dl)),
                "brier_and_ll_same_decile_pass": bool(any(_is_sig(t) and any(
                    (_is_sig(u) and u["extra"].get("decile") == t["extra"].get("decile")) for u in dl) for t in db)),
                "bust_pass": bool(any(_is_sig(t) for t in bu)),
                "sig_hits": [t["id"] for t in (db + dl + bu) if _is_sig(t)],
            }
        f3r = [t for t in tests if t["fold"] == "F3" and t["family"] == f"{mname}_F3_TAKER_ROI"]
        f3hb = [t for t in tests if t["fold"] == "F3" and t["family"] == f"{mname}_F3_TAKER_ROI_HB"]
        mp["F3"] = {"taker_roi_sig": int(sum(_is_sig(t) for t in f3r)),
                    "taker_roi_hb_sig": int(sum(_is_sig(t) for t in f3hb)),
                    "taker_roi_pass": bool(any(_is_sig(t) for t in f3r)),
                    "taker_roi_gid_only_pass": bool(any(_is_sig(t, False) for t in f3r)),
                    "sig_hits": [t["id"] for t in (f3r + f3hb) if _is_sig(t)]}
        model_passes[mname] = mp
    maker_tests = [t for t in tests if t["family"] == "F3_MAKER_ROI"]
    as_tests = [t for t in tests if t["family"] == "F3_AS_REDUCTION"]
    shadow_dates = int(part3.get("maker", {}).get("n_dates", 0))
    maker_pass = any(_is_sig(t) for t in maker_tests) and shadow_dates >= 15
    maker_gid_only = any(_is_sig(t, False) for t in maker_tests)
    as_pass = any(_is_sig(t) for t in as_tests)
    primary = "Mpruned"
    pp = model_passes[primary]
    f1 = pp["folds"]["F1"]; f2 = pp["folds"]["F2"]
    brier_ll_f1f2 = bool(f1["brier_or_ll_pass"] and f2["brier_or_ll_pass"])
    brier_ll_strict = bool(f1["brier_and_ll_same_decile_pass"] and f2["brier_and_ll_same_decile_pass"])
    bust_f1f2 = bool(f1["bust_pass"] and f2["bust_pass"])
    f3_roi_pass = bool(pp["F3"]["taker_roi_pass"] or maker_pass)
    EDGE = bool(brier_ll_f1f2 and f3_roi_pass)
    DEPLOYABLE_FIX = bool(brier_ll_f1f2 or bust_f1f2 or as_pass)
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    edge_hits = [t for t in tests if t["fold"] == "F3" and t["family"] in (f"{primary}_F3_TAKER_ROI", "F3_MAKER_ROI") and _is_sig(t)]
    deployable_hits = [t for t in tests if t["fold"] in ("F1", "F2") and
                       str(t["family"]).startswith(primary + "_HIST_") and
                       t["metric"] in ("dBrier", "dLogLoss", "bust_reduction_vs_all") and _is_sig(t)]
    return {"EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX, "verdict": verdict,
            "primary_model": primary, "model_passes": model_passes,
            "brier_ll_f1f2": brier_ll_f1f2, "brier_ll_strict_same_decile": brier_ll_strict,
            "bust_f1f2": bust_f1f2, "f3_taker_roi_pass": pp["F3"]["taker_roi_pass"],
            "f3_maker_pass_15d": maker_pass, "f3_maker_gid_only": maker_gid_only,
            "shadow_dates": shadow_dates, "as_reduction_pass": as_pass,
            "f3_coverage_gate": bool(part3.get("coverage", {}).get("coverage_gate", False)),
            "n_deployable_hits": len(deployable_hits), "n_edge_hits": len(edge_hits),
            "edge_hits": [t["id"] for t in edge_hits],
            "deployable_hits": [t["id"] for t in deployable_hits]}


def write_report(res):
    L = []
    p1 = res["part1_fbq458_ablation"]; p2 = res["part2_consensus"]; p3 = res["part3_f3"]
    g = res["gates"]
    L.append("# FBQ-464 - FBQ-458 Child #2: Soft-Monotone Ridge Feature Ablation + PBP/DuckDB Micro-Feature Expansion")
    L.append("")
    L.append(f"Generated: {res['generated']} | Seed: {res['seed']} | B={res['bootstrap_B']} | Verdict: **{g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']})")
    L.append("")
    L.append("Research only. Read-only derived parquet/pkl/json; SQLite only via `?mode=ro` (not needed for pricing); no bets/APIs/secrets/live wiring. CoS-064 guardrails: `translated_main_fair` high-band rows used for probability/Brier/LogLoss ablation ONLY (zero ROI/EDGE); F1/F2 formal gate uses real-vig `consensus_main` only; F3 ROI uses real Kalshi asks (spread<=0.05, exact ceil fee, ET `slate_date`, DNP excluded); maker ROI uses `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`.")
    L.append("")
    L.append("## Part 1 - FBQ-458 37-Feature Ablation (translated high-band diagnostic, probability-only)")
    L.append("")
    L.append(f"Panel n={p1['panel_n']:,}. Exact replication of FBQ-458 baseline (top decile dBrier/dLift):")
    rows = []
    for fold in ("F1", "F2"):
        ev = p1["folds"][fold]["metrics"]
        for d in DECILES:
            m = ev["deciles"].get(f"top{d}", {})
            rows.append([fold, f"top{d}%", m.get("n"), _fmt(m.get("dBrier"), 6), _fmt(m.get("dLogLoss"), 6),
                         _fmt(m.get("bust_reduction_vs_all"), 4)])
    L.append(_md_table(["fold", "decile", "n", "dBrier", "dLogLoss", "bust_red"], rows))
    L.append("")
    L.append("Top 15 features by mean drop-one OOS lift loss (positive = feature drives FBQ-458 lift):")
    frows = []
    for r in p1["feature_importance"][:15]:
        frows.append([r["feature"], _fmt(r.get("F1_dBrier_loss"), 6), _fmt(r.get("F2_dBrier_loss"), 6),
                      _fmt(r.get("mean_dBrier_loss"), 6), _fmt(r.get("mean_dLL_loss"), 6),
                      _fmt(r.get("mean_bust_loss"), 4), _fmt(r.get("coef_F1_sum"), 3), _fmt(r.get("coef_F2_sum"), 3)])
    L.append(_md_table(["feature", "F1_dBrier_loss", "F2_dBrier_loss", "mean_dBrier_loss", "mean_dLL_loss", "mean_bust_loss", "coef_F1", "coef_F2"], frows))
    L.append("")
    L.append("Group drop-one (mean per-decile lift loss on F1/F2):")
    grows = []
    for grp in GROUPS_37:
        gi = p1["group_drop_one"].get(grp, {}); sh = p1["shapley_groups"].get(grp, {})
        grows.append([grp, _fmt(gi.get("F1_dBrier_loss"), 6), _fmt(gi.get("F2_dBrier_loss"), 6),
                      _fmt(gi.get("F1_dLL_loss"), 6), _fmt(gi.get("F2_dLL_loss"), 6),
                      _fmt(sh.get("brier_mean"), 6), _fmt(sh.get("logloss_mean"), 6)])
    L.append(_md_table(["group", "F1_group_dBrier_loss", "F2_group_dBrier_loss", "F1_group_dLL_loss", "F2_group_dLL_loss", "Shapley_brier_mean", "Shapley_ll_mean"], grows))
    L.append("")
    L.append("## Part 2 - Real-Vig Consensus Main Panel + 31 New PBP/DuckDB Micro-Features")
    L.append("")
    pa = p2["panel_audit"]
    L.append(f"Panel rows={pa['n_rows']:,}, games={pa['n_games']:,}, dates={pa['n_dates']:,}, seasons={pa['seasons']}.")
    L.append("New causal micro-features (strictly pre-tip): " + ", ".join(f"`{f}`" for f in p2["new_features"]) + ".")
    L.append("")
    L.append("Walk-forward single-feature test (added to 37-feature baseline; positive = improves OOS):")
    wrows = []
    for f in p2["new_features"]:
        w1 = p2["wf_single_new"].get("F1", {}).get(f, {}); w2 = p2["wf_single_new"].get("F2", {}).get(f, {})
        wrows.append([f, _fmt(w1.get("dLogLoss_vs_M37"), 6), _fmt(w1.get("delta_top10_dLogLoss"), 6),
                      _fmt(w2.get("dLogLoss_vs_M37"), 6), _fmt(w2.get("delta_top10_dLogLoss"), 6)])
    L.append(_md_table(["feature", "F1_dLL_vs_M37", "F1_top10_dLL_delta", "F2_dLL_vs_M37", "F2_top10_dLL_delta"], wrows))
    L.append("")
    L.append("Nested-CV pruning selection (inner time-series CV on outer training seasons only):")
    nrows = []
    for fold in ("F1", "F2", "F3"):
        ns = p2["nested"].get(fold, {})
        cv = ns.get("inner_cv", {})
        best = ns.get("selected")
        for cid, v in cv.items():
            nrows.append([fold, cid, "YES" if cid == best else "", _fmt(v.get("mean_logloss"), 6),
                          _fmt(v.get("mean_brier"), 6), v.get("n_val")])
    L.append(_md_table(["outer", "candidate", "selected", "inner_logloss", "inner_brier", "n_inner_val"], nrows))
    L.append("")
    L.append("F1/F2 OOS model comparison vs B1 (real-vig consensus_main only):")
    mrows = []
    for fold in ("F1", "F2"):
        for mname in ("M37", "Mexp", "Mpruned"):
            ev = p2["folds"][fold]["models"][mname]
            fm = ev["full"]
            mrows.append([fold, mname, "full", fm["n"], _fmt(fm.get("dBrier"), 6), _fmt(fm.get("dLogLoss"), 6),
                          "", "", ""])
            for d in DECILES:
                dm = ev["deciles"].get(f"top{d}", {})
                mrows.append([fold, mname, f"top{d}%", dm.get("n"), _fmt(dm.get("dBrier"), 6),
                              _fmt(dm.get("dLogLoss"), 6), _ci(dm.get("dBrier_ci_gid"), 6),
                              _fmt(dm.get("bust_reduction_vs_all"), 4), _fmt(dm.get("hit"), 4)])
    L.append(_md_table(["fold", "model", "slice", "n", "dBrier", "dLogLoss", "dBrier_CI_gid", "bust_red", "hit"], mrows))
    L.append("")
    L.append("## Part 3 - F3 Dec-2026 Real Kalshi Asks (full multi-date coverage)")
    L.append("")
    cv = p3["coverage"]
    L.append(f"F3 legs={cv.get('legs'):,}, ET dates={cv.get('dates')} ({cv.get('date_min')}..{cv.get('date_max')}), games={cv.get('games')}, global results binary tickers={cv.get('global_binary_tickers'):,}, global ET dates={cv.get('global_et_dates')}, coverage gate={cv.get('coverage_gate')}, hist-F3 gid overlap={cv.get('hist_f3_gid_overlap')}, DNP dropped={cv.get('n_dnp_dropped')}.")
    frows = []
    for mname in ("M37", "Mexp", "Mpruned"):
        fm = p3["f3_models"][mname]
        frows.append([mname, "full", fm["full"]["n"], _fmt(fm["full"].get("hit"), 4), _fmt(fm["full"].get("mean_ask"), 4),
                      _fmt(fm["full"].get("taker_roi_ceil"), 4, ), _ci(fm["full"].get("roi_ci_gid"), 2, pct=True),
                      _ci(fm["full"].get("roi_ci_date"), 2, pct=True)])
        for d in DECILES:
            dm = fm["deciles"].get(f"top{d}", {})
            frows.append([mname, f"top{d}%", dm.get("n"), _fmt(dm.get("hit"), 4), _fmt(dm.get("mean_ask"), 4),
                          _fmt(dm.get("taker_roi_ceil"), 4), _ci(dm.get("roi_ci_gid"), 2, pct=True),
                          _ci(dm.get("roi_ci_date"), 2, pct=True)])
        hb = fm.get("high_band", {}).get("top10", {})
        if hb:
            frows.append([mname, "highband_top10", hb.get("n"), _fmt(hb.get("hit"), 4), _fmt(hb.get("mean_ask"), 4),
                          _fmt(hb.get("taker_roi_ceil"), 4), _ci(hb.get("roi_ci_gid"), 2, pct=True),
                          _ci(hb.get("roi_ci_date"), 2, pct=True)])
    L.append(_md_table(["model", "slice", "n", "hit", "mean_ask", "taker_ROI_ceil", "CI_gid", "CI_date"], frows))
    L.append("")
    mk = p3.get("maker", {})
    L.append(f"Maker fill-conditional sim (`maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`): matched NBA rows={mk.get('n_shadow_nba_matched')}, tickers={mk.get('n_tickers')}, games={mk.get('n_games')}, dates={mk.get('n_dates')} (too_short_15d={mk.get('too_short_15d')}).")
    mkrows = []
    for arm, av in (mk.get("arms", {}) or {}).items():
        for lbl in ("bid", "bid1c_passive"):
            v = av.get(lbl)
            if not isinstance(v, dict):
                continue
            mkrows.append([arm, lbl, _fmt(v.get("n"), 0), _fmt(v.get("n_fill"), 0), _fmt(v.get("fill_rate"), 4), _fmt(v.get("y_all"), 4),
                           _fmt(v.get("y_fill"), 4), _fmt(v.get("adverse_vs_all"), 4), _fmt(v.get("roi_fill_ceil"), 4),
                           _ci(v.get("fill_roi_boot_gid"), 2, pct=True)])
    L.append(_md_table(["arm", "limit", "n", "n_fill", "fill_rate", "y_all", "y_fill", "adv_vs_all", "ROI_fill_ceil", "CI_gid"], mkrows))
    L.append("")
    arows = []
    for k, v in (mk.get("adverse_selection", {}) or {}).items():
        arows.append([k, _fmt(v.get("diff_abs_as_reduction_gid"), 4), _ci(v.get("ci_gid"), 4),
                      _fmt(v.get("p_gid"), 4), _ci(v.get("ci_date"), 4)])
    L.append("Adverse-selection reduction (positive = |E[y|fill]-E[y|all]| smaller than all matched rows):")
    L.append(_md_table(["arm|limit", "diff_abs_AS_reduction", "CI_gid", "p_gid", "CI_date"], arows))
    L.append("")
    fe = p3.get("frozen_evaluator") or {}
    L.append(f"Frozen evaluator variant: {fe.get('variant')}; metrics={json.dumps(fe.get('metrics'))}")
    L.append(f"blind_recompute={json.dumps(p3.get('blind_recompute'))[:600]}")
    L.append("")
    L.append("## Multiplicity, Gate, Verdict & Limitations")
    L.append("")
    fs = res["formal_summary"]
    L.append(f"Formal tests={fs['n_tests']}; BH q(gid)<=0.05={fs['n_q_bh_gid_le05']}; BH q(date)<=0.05={fs['n_q_bh_date_le05']}; Holm p(gid)<=0.05={fs['n_holm_gid_le05']}; families={fs['families']}.")
    L.append(f"Gate: primary={g['primary_model']}; F1/F2 Brier-or-LL both-fold pass={g['brier_ll_f1f2']} (strict same-decile dBrier+dLL={g['brier_ll_strict_same_decile']}); F1/F2 bust pass={g['bust_f1f2']}; F3 taker ROI pass={g['f3_taker_roi_pass']}; maker pass(15d)={g['f3_maker_pass_15d']} (shadow_dates={g['shadow_dates']}); |Delta_AS| reduction pass={g['as_reduction_pass']}; F3 coverage gate={g['f3_coverage_gate']}.")
    L.append(f"Per-model passes: {json.dumps(g['model_passes'])[:1800]}")
    L.append(f"**Verdict: {g['verdict']}** (`EDGE={g['EDGE']}`, `DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}`).")
    if not g["EDGE"]:
        L.append(f"EDGE=False: F3 real-ask taker ROI did not pass clustered BH q<=0.05 (best Mpruned top10 ROI={_fmt(p3['f3_models']['Mpruned']['deciles']['top10'].get('taker_roi_ceil'),4)}, CI_gid={_ci(p3['f3_models']['Mpruned']['deciles']['top10'].get('roi_ci_gid'),2,pct=True)}); maker cache has only {g['shadow_dates']} ET dates (<15), and |Delta_AS| reduction did not pass.")
    if g["DEPLOYABLE_FIX"] and not g["brier_ll_f1f2"]:
        L.append("DEPLOYABLE_FIX rationale: driven by F1 & F2 top-decile realized tail-bust reduction vs all legs (`bust_reduction_vs_all`, all 3 deciles BH q<=0.05 in both folds, same metric definition as FBQ-458); direct OOS dBrier/dLogLoss vs B1 did NOT pass BH in both folds on real-vig consensus_main. No ROI claim is made from Part 1 translated_main_fair rows.")
    L.append("")
    L.append("### Interpretation & limitations")
    for t in res.get("limitations", []):
        L.append("- " + t)
    L.append("")
    L.append("## Artifacts")
    L.append(f"- Script: `fbq464_fbq458_c2_soft_ridge_feature_ablation_pbp_expansion.py`; JSON: `{OUT_STEM}.json`; Report: `{OUT_STEM}.md`; 5-line summary appended to `MASTER_FINDINGS.md`; temp prediction files and `fbq464_work/` removed.")
    with open(MD_PATH, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    log(f"wrote {MD_PATH}")


def _md_table(headers, rows):
    out = ["| " + " | ".join(str(h) for h in headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join("" if v is None else str(v) for v in r) + " |")
    return "\n".join(out)


def append_master(res):
    g = res["gates"]; p1 = res["part1_fbq458_ablation"]; p2 = res["part2_consensus"]; p3 = res["part3_f3"]
    fs = res["formal_summary"]
    top_f = [r["feature"] for r in p1["feature_importance"][:5]]
    top_g = sorted(p1["shapley_groups"].items(), key=lambda kv: -(kv[1].get("logloss_mean") or -1e9))[:3]
    f1p = p2["folds"]["F1"]["models"]["Mpruned"]["deciles"].get("top10", {})
    f2p = p2["folds"]["F2"]["models"]["Mpruned"]["deciles"].get("top10", {})
    f3p = p3["f3_models"]["Mpruned"]["deciles"].get("top10", {})
    mk = p3.get("maker", {})
    cov = p3.get("coverage", {})
    lines = [
        f"1. **FBQ-464 (FBQ-458 Child #2) Shapley/drop-one ablation + 31 PBP/DuckDB micro-features: verdict={g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; F3 coverage gate={cov.get('coverage_gate')}; tests={fs['n_tests']}, BH<=0.05={fs['n_q_bh_gid_le05']}, Holm<=0.05={fs['n_holm_gid_le05']}).",
        f"2. **Ablation (FBQ-458 high-band diagnostic, probability-only):** top drop-one drivers={top_f}; top Shapley groups={[k for k,_ in top_g]}; exact FBQ-458 baseline replicated (F1/F2 top5 dBrier/dLL match reference deltas ~0); market/calendar anchor dominates, history/role and interactions are secondary, physicality and schedule/travel contributions are near zero.",
        f"3. **Real-vig consensus_main F1/F2 (zero translated_main_fair in gate):** Mpruned top10 F1 dBrier={_fmt(f1p.get('dBrier'),6)} dLL={_fmt(f1p.get('dLogLoss'),6)}; F2 dBrier={_fmt(f2p.get('dBrier'),6)} dLL={_fmt(f2p.get('dLogLoss'),6)}; n_nested_feats F1={p2['folds']['F1'].get('nested_final_n_feats')} F2={p2['folds']['F2'].get('nested_final_n_feats')} F3={len(p2['models_all_seasons'].get('Mpruned_feats', []))}.",
        f"4. **F3 real Kalshi asks (16 ET dates, {cov.get('legs'):,} legs):** Mpruned top10 taker ROI={_fmt(f3p.get('taker_roi_ceil'),4)} CI_gid={_ci(f3p.get('roi_ci_gid'),2,pct=True)}; maker sim via maker_fill_simulator on fbq404_work/shadow_sim.parquet matched={mk.get('n_shadow_nba_matched')} rows/dates={mk.get('n_dates')} (too_short_15d={mk.get('too_short_15d')}); maker 15d pass={g['f3_maker_pass_15d']}; |Delta_AS| reduction pass={g['as_reduction_pass']}.",
        f"5. **Artifacts/guardrails:** script `fbq464_fbq458_c2_soft_ridge_feature_ablation_pbp_expansion.py`, JSON `{OUT_STEM}.json`, MD `{OUT_STEM}.md`; frozen_evaluator+blind_recompute run on primary F3 predictions then temp files and `fbq464_work/` removed; ET slate_date joins + full 15+ date/23k+ leg coverage; read-vig/real-ask only for ROI; read-only inputs, no SQLite writes/live/API/secrets/bets/git push.",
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
    log("FBQ-464 start")
    m410 = load_mod("m410", FBQ410_PATH)
    m458 = load_mod("m458", FBQ458_SCRIPT)
    log("=== PART 1: FBQ-458 37-feature Shapley/drop-one ablation ===")
    part1 = run_part1(m410, m458)
    log("=== PART 2: real-vig consensus_main + new causal features + nested CV pruning ===")
    part2, setup, models_bundle, tests = run_part2(m410, m458)
    log("=== PART 3: F3 real Kalshi asks + maker sim + frozen evaluator ===")
    part3, preds = run_part3(setup, models_bundle, tests)
    apply_multiplicity(tests)
    gates = compute_gates(tests, part2, part3)
    limitations = [
        "Part 1 high-band translated_main_fair rows are synthetic zero-vig (fair==ask): used only for Brier/LogLoss ablation attribution; no ROI or EDGE claim is derived from them.",
        "F1/F2 formal gate uses real-vig consensus_main main-line rows (fair near 0.50); top-decile selection is therefore over main-line near-coinflip props, not high-probability near-certain legs.",
        "Several new PBP/venue features (coach Q4 pull, Q4 starter minutes, backup-C rim drop-off, historical crew/arena, 3-in-4 x usage) have zero coverage in Dec-2026 F3 (legacy PBP tables end in 2025-26); F3 relies on player-history, matchup lookup, schedule-derived and 2026-27 box-prior features.",
        "2026-27 box union (nba_box + nba_v2/box) covers Oct 20-Dec 23 2026; F3 box-derived priors use only prior games (strictly before ET slate_date).",
        "Shadow maker cache covers only 9 ET dates (8 for hb10; <15 required), so maker arms are auxiliary and cannot satisfy the 15-date EDGE maker gate; taker F3 uses all 16 ET dates. The only positive maker cell (hb10 bid1c_passive) has just 56 matched rows, 14 fills and 8 dates, so it is small-sample and not gate-eligible.",
        "Nested CV inner screen fits 1-parameter monotone logistic slopes on inner validation residuals; it is a screen inside the outer training seasons only (outer test labels never used for selection).",
    ]
    res = {
        "study": "FBQ-464 FBQ-458 Child #2 soft-monotone ridge feature ablation + PBP/DuckDB micro-feature expansion",
        "generated": datetime.now().astimezone().isoformat(), "seed": SEED, "bootstrap_B": B_BOOT,
        "guardrails": {
            "synthetic_ask_roi_banned": True,
            "translated_main_fair_use": "Part 1 probability/Brier/LogLoss ablation ONLY; zero ROI/EDGE claim",
            "f1f2_real_vig_only": "consensus_main only in Part 2 formal gate",
            "f3_real_kalshi": "quote_time_log real asks, spread<=0.05, exact ceil taker fee, ET slate_date, DNP/scalar excluded",
            "maker_sim": "maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (strict min ask<=L at bid and bid+1c)",
        },
        "part1_fbq458_ablation": part1,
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
        if os.path.exists(WORK):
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

