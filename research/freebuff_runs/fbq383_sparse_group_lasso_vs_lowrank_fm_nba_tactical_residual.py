#!/usr/bin/env python3
"""FBQ-383: Variance-Reduced Sparse Tactical Interactions over Closing Market Logit (NBA).

Research only. Read-only sources:
  research/freebuff_runs/fbq206_matchup_panel.parquet (market/prop panel, F1/F2, B1)
  research/freebuff_runs/fs_nba_base.parquet (player names, read-only)
  research/freebuff_runs/fs_parlay_forward_legs.parquet (supplemental F3 panel)
  data/nba_factors/player_features.pkl (player-game box logs, 2023-24..2025-26)
  data/nba_factors/team_games.pkl (team-game box totals + pbp context)
  data/nba_factors/pbp_team.pkl (team-game garbage-time / margin context)
  data/nba_factors/summary_slim/*.json (2025-26 shot-type validation only; no 2023-24/24-25)
  data/raw/nba_box/*.json (2026-27 box scores)
  data/real_kalshi_combos.jsonl (read-only; Dec-2026 real Kalshi legs/asks/bids)
No SQLite opened. No bets, no live APIs, no secrets, no git push.

Hypothesis: FBQ-365's dense rank-2 FM overfit in F1 (+73 bps Brier penalty) and was flat
in F2 (+4.4 bps). Replace it with strongly regularized sparse/domain-constrained
architectures on the top 10 basketball-mechanistic player shot-profile x opponent
defensive-scheme interactions, anchored on offset = logit(B1):
  M1 ElasticNet / L1-sparse residual logistic (alpha/l1_ratio by inner chronological CV)
  M2 Rank-1 Empirical-Bayes shrunk bilinear interaction (MacKay evidence updates)
  M3 Monotonic-constrained LightGBM (depth<=3, strong L2, init_score=offset)
  M4 Temperature + Venn-Abers calibrated ensemble of M1-M3 (inner OOF calibration)
Walk-forward F1 (2023-24 -> 2024-25), F2 (2023-24..2024-25 -> 2025-26); zero-refit
Dec-2026 real Kalshi primary ask check; Nov 28-29 excluded; no gid overlap.
"""
from __future__ import annotations

import glob
import json
import math
import re
import subprocess
import sys
import time
import unicodedata
import warnings
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
from scipy.optimize import minimize, minimize_scalar
from scipy.special import expit

warnings.filterwarnings("ignore")

HERE = Path("/workspace/master-betting/research/freebuff_runs")
REPO = HERE.parent.parent
PANEL = HERE / "fbq206_matchup_panel.parquet"
BASE = HERE / "fs_nba_base.parquet"
FWD_LEGS = HERE / "fs_parlay_forward_legs.parquet"
PF_PKL = REPO / "data/nba_factors/player_features.pkl"
TG_PKL = REPO / "data/nba_factors/team_games.pkl"
PBP_PKL = REPO / "data/nba_factors/pbp_team.pkl"
SUMM_DIR = REPO / "data/nba_factors/summary_slim"
BOX_DIR = REPO / "data/raw/nba_box"
COMBO_JSONL = REPO / "data/real_kalshi_combos.jsonl"

STEM = "fbq383_sparse_group_lasso_vs_lowrank_fm_nba_tactical_residual"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "fbq383_work"
STUDY = "FBQ-383"

SEED = 3832026
B = 2000
TAKER = 0.07
SPREAD_MAX = 0.05
BAD_MMDD = ("11-28", "11-29")
STATS = ("pts", "reb", "ast", "tpm")
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
MODELS = ("M1", "M2", "M3", "M4")
P_FEATS = ["p_rim2", "p_3pa", "p_fta", "p_astfgm", "p_usage"]
D_FEATS = ["d_rim_blk", "d_3pa_allowed", "d_ast_per_fgm", "d_foul_rate",
           "d_pace", "d_center_avail", "d_garbage_share"]

# Top 10 pre-registered basketball-mechanistic interactions.
# (name, player_dim_index, defense_dim_index, pre-registered monotone sign for over tendency)
PAIRS = [
    ("p_3pa_x_d_3pa_allowed", 1, 1, +1),
    ("p_rim2_x_d_rim_blk", 0, 0, -1),
    ("p_astfgm_x_d_ast_per_fgm", 3, 2, +1),
    ("p_fta_x_d_foul_rate", 2, 3, +1),
    ("p_usage_x_d_center_avail", 4, 5, -1),
    ("p_3pa_x_d_ast_per_fgm", 1, 2, +1),
    ("p_rim2_x_d_center_avail", 0, 5, -1),
    ("p_fta_x_d_rim_blk", 2, 0, +1),
    ("p_usage_x_d_pace", 4, 4, +1),
    ("p_usage_x_d_garbage_share", 4, 6, -1),
]
PAIR_P = np.array([x[1] for x in PAIRS], dtype=int)
PAIR_Q = np.array([x[2] for x in PAIRS], dtype=int)
MONO_SIGNS = [int(x[3]) for x in PAIRS]

W_PLAYER = 20
MIN_PLAYER = 3
W_TEAM = 15
MIN_TEAM = 5
W_CENTER = 10
INNER_K = 4
VA_BINS = 200
T0 = time.time()


def log(*a):
    print(f"[{time.time()-T0:7.1f}s]", *a, flush=True)


def safe(x):
    try:
        x = float(x)
    except Exception:
        return None
    return x if math.isfinite(x) else None


def json_clean(o):
    if isinstance(o, dict):
        return {str(k): json_clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [json_clean(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        return safe(o)
    if isinstance(o, np.bool_):
        return bool(o)
    return o


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    z = np.clip(np.asarray(z, dtype=float), -30.0, 30.0)
    return expit(z)


def logloss(p, y):
    p = np.clip(np.asarray(p, dtype=float), 1e-9, 1 - 1e-9)
    y = np.asarray(y, dtype=float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def kalshi_fee(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(np.round(TAKER * p * (1.0 - p) * 100.0, 6) - 1e-9) / 100.0


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    toks = [t for t in re.sub(r"[^a-z ]", " ", s).split()
            if t not in ("jr", "sr", "ii", "iii", "iv", "v")]
    return " ".join(toks)


def parse_line(lg):
    if lg.get("line") is not None:
        try:
            return float(lg["line"])
        except Exception:
            pass
    m = re.search(r":\s*(\d+(?:\.\d+)?)\+", str(lg.get("title", "")))
    if m:
        return float(m.group(1))
    m = re.search(r"(\d+(?:\.\d+)?)\+", str(lg.get("title", "")))
    return float(m.group(1)) if m else None


# ---------------------------------------------------------------------------
# Cluster bootstrap and multiplicity
# ---------------------------------------------------------------------------
def boot_mean_diff_cluster(vals, clusters, seed, Bn=B):
    vals = np.asarray(vals, float)
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str), sort=False)
    C = len(uniq)
    if C == 0 or len(vals) == 0:
        return {"estimate": None, "ci95": [None, None], "p_two_sided": None,
                "p_improve_le": None, "n": 0, "n_clusters": 0}
    codes = np.asarray(codes, dtype=np.int64)
    sums = np.bincount(codes, weights=vals, minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    counts = rng.multinomial(C, np.full(C, 1.0 / C), size=Bn)
    den = counts @ cnts
    draws = (counts @ sums) / np.maximum(den, 1e-12)
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p = 2.0 * min((np.sum(draws <= 0) + 1) / (Bn + 1), (np.sum(draws >= 0) + 1) / (Bn + 1))
    # one-sided p for improvement (true diff < 0): P(draw >= 0)
    p_imp = (np.sum(draws >= 0) + 1) / (Bn + 1)
    return {"estimate": float(vals.mean()), "ci95": [float(lo), float(hi)],
            "p_two_sided": float(min(1.0, p)), "p_improve_le": float(min(1.0, p_imp)),
            "n": int(len(vals)), "n_clusters": int(C)}


def boot_roi_cluster(hit, cost, trade, clusters, seed, Bn=B):
    hit = np.asarray(hit, float)[trade]
    cost = np.asarray(cost, float)[trade]
    n = len(hit)
    if n == 0:
        return {"n_traded": 0, "roi": None, "ci95": [None, None], "p_le0": None, "n_clusters": 0}
    codes, uniq = pd.factorize(pd.Series(np.asarray(clusters)[trade]).astype(str), sort=False)
    C = len(uniq)
    num = np.bincount(codes, weights=hit - cost, minlength=C)
    den = np.bincount(codes, weights=cost, minlength=C)
    rng = np.random.default_rng(seed)
    counts = rng.multinomial(C, np.full(C, 1.0 / C), size=Bn)
    d = counts @ den
    draws = (counts @ num) / np.maximum(d, 1e-12)
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p_le0 = float((np.sum(draws <= 0) + 1) / (Bn + 1))
    roi = float((hit - cost).sum() / cost.sum()) if cost.sum() > 0 else None
    return {"n_traded": int(n), "roi": roi, "ci95": [float(lo), float(hi)],
            "p_le0": p_le0, "n_clusters": int(C)}


def bh_holm(pvals):
    p = np.asarray([1.0 if (v is None or not np.isfinite(v)) else float(np.clip(v, 0, 1))
                    for v in pvals], float)
    m = len(p)
    if m == 0:
        return np.array([]), np.array([])
    order = np.argsort(p, kind="mergesort")
    q = np.empty(m)
    ranked = p[order] * m / np.arange(1, m + 1)
    for i in range(m - 2, -1, -1):
        ranked[i] = min(ranked[i], ranked[i + 1])
    q[order] = np.clip(ranked, 0, 1)
    h = np.empty(m)
    vals = p[order] * (m - np.arange(m))
    vals = np.maximum.accumulate(vals)
    h[order] = np.clip(vals, 0, 1)
    return h, q


# ---------------------------------------------------------------------------
# Data builders (same verified causal panel construction as FBQ-365,
# extended with pbp_team garbage-time context and summary_slim validation)
# ---------------------------------------------------------------------------
def parse_box():
    rows = []
    team_rows = []
    for path in sorted(glob.glob(str(BOX_DIR / "*.json"))):
        d = json.load(open(path))
        date = str(d.get("date", ""))[:10]
        gid = str(d.get("id", ""))
        team_names = [t["team"]["abbreviation"] for t in d.get("players", [])]
        for tobj in d.get("players", []):
            team = tobj["team"]["abbreviation"]
            opp = [t for t in team_names if t != team]
            opp = opp[0] if opp else None
            for st in tobj.get("statistics", []):
                names = st.get("names", [])
                nidx = {nm: i for i, nm in enumerate(names)}
                for a in st.get("athletes", []):
                    ath = a.get("athlete", {})
                    nm = ath.get("displayName", "")
                    nk = norm_name(nm)
                    pid = str(ath.get("id", ""))
                    vals = a.get("stats", [])

                    def gv(*keys):
                        for k in keys:
                            if k in nidx and nidx[k] < len(vals):
                                return vals[nidx[k]]
                        return None

                    def num(x):
                        try:
                            return float(x)
                        except Exception:
                            return np.nan

                    def split_made(x):
                        try:
                            return float(str(x).split("-")[0])
                        except Exception:
                            return np.nan

                    def split_att(x):
                        try:
                            return float(str(x).split("-")[1])
                        except Exception:
                            return np.nan

                    fg = gv("FG")
                    tp = gv("3PT")
                    ft = gv("FT")
                    pos = (ath.get("position") or {}).get("abbreviation")
                    rows.append({
                        "gid": gid, "date": date, "pid": pid, "name_norm": nk, "player": nm,
                        "team": team, "opp": opp, "starter": int(bool(a.get("starter"))),
                        "dnp": int(bool(a.get("didNotPlay"))), "posg": pos,
                        "min": num(gv("MIN")), "pts": num(gv("PTS")), "reb": num(gv("REB")),
                        "ast": num(gv("AST")), "tov": num(gv("TO")), "stl": num(gv("STL")),
                        "blk": num(gv("BLK")), "oreb": num(gv("OREB")), "dreb": num(gv("DREB")),
                        "pf": num(gv("PF")), "fgm": split_made(fg), "fga": split_att(fg),
                        "tpm": split_made(tp), "tpa": split_att(tp),
                        "ftm": split_made(ft), "fta": split_att(ft),
                    })
                    team_rows.append({"gid": gid, "date": date, "team": team, "opp": opp})
    box = pd.DataFrame(rows)
    box_team = pd.DataFrame(team_rows).drop_duplicates(["gid", "team"]).reset_index(drop=True)
    return box, box_team


def build_combined_player_logs(box):
    pf = pd.read_pickle(PF_PKL)
    base = pd.read_parquet(BASE, columns=["pid", "player"])
    pn = base.drop_duplicates("pid").copy()
    pn["pid"] = pn["pid"].astype(str)
    pn["name_norm"] = pn["player"].map(norm_name)
    pid2name = dict(zip(pn["pid"], pn["name_norm"]))

    num_cols = ["min", "pts", "reb", "ast", "tov", "stl", "blk", "oreb", "dreb", "pf",
                "fgm", "fga", "tpm", "tpa", "ftm", "fta"]
    h = pf.copy()
    for c in num_cols:
        h[c] = pd.to_numeric(h[c], errors="coerce")
    h = h[h["dnp"].fillna(0).astype(int) == 0].copy()
    h["pid"] = h["pid"].astype(str)
    h["date"] = pd.to_datetime(h["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    h["name_norm"] = h["pid"].map(pid2name)
    h["starter"] = pd.to_numeric(h["starter"], errors="coerce").fillna(0).astype(int)
    h["posg"] = h.get("posg", "unknown")
    hist = h[["gid", "date", "pid", "name_norm", "team", "opp", "starter", "min", "pts", "reb",
              "ast", "tov", "stl", "blk", "oreb", "dreb", "pf", "fgm", "fga", "tpm", "tpa",
              "ftm", "fta", "posg"]].copy()
    hist["gid"] = hist["gid"].astype(str)

    bx = box[box["dnp"] == 0].copy()
    bx = bx[bx["min"].fillna(0) > 0].copy()
    bx["name_norm"] = bx["name_norm"].fillna(bx["pid"].map(pid2name))
    bx["posg"] = bx["posg"].fillna("unknown")
    b = bx[["gid", "date", "pid", "name_norm", "team", "opp", "starter", "min", "pts", "reb",
            "ast", "tov", "stl", "blk", "oreb", "dreb", "pf", "fgm", "fga", "tpm", "tpa",
            "ftm", "fta", "posg"]].copy()
    b["gid"] = b["gid"].astype(str)
    comb = pd.concat([hist, b], ignore_index=True)
    comb["name_norm"] = comb["name_norm"].fillna("")
    comb = comb.dropna(subset=["pid", "date"])
    comb = comb[~comb["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    comb = comb.sort_values(["pid", "date", "gid"]).drop_duplicates(["pid", "date"], keep="last")
    return comb.reset_index(drop=True)


def build_player_profiles(comb):
    d = comb.sort_values(["pid", "date", "gid"]).reset_index(drop=True)
    d["_min"] = pd.to_numeric(d["min"], errors="coerce")
    d["_fga"] = pd.to_numeric(d["fga"], errors="coerce")
    d["_tpa"] = pd.to_numeric(d["tpa"], errors="coerce")
    d["_fta"] = pd.to_numeric(d["fta"], errors="coerce")
    d["_fgm"] = pd.to_numeric(d["fgm"], errors="coerce")
    d["_ast"] = pd.to_numeric(d["ast"], errors="coerce")
    d["_tov"] = pd.to_numeric(d["tov"], errors="coerce")
    g = d.groupby("pid", sort=False)

    def prior_roll(col, w, minp, how="sum"):
        s = g[col].shift(1)
        r = s.groupby(d["pid"], sort=False).rolling(w, min_periods=minp)
        out = r.sum() if how == "sum" else r.mean()
        out.index = d.index
        return out.to_numpy(float)

    s_fga = prior_roll("_fga", W_PLAYER, MIN_PLAYER)
    s_tpa = prior_roll("_tpa", W_PLAYER, MIN_PLAYER)
    s_fta = prior_roll("_fta", W_PLAYER, MIN_PLAYER)
    s_fgm = prior_roll("_fgm", W_PLAYER, MIN_PLAYER)
    s_ast = prior_roll("_ast", W_PLAYER, MIN_PLAYER)
    s_tov = prior_roll("_tov", W_PLAYER, MIN_PLAYER)
    s_min = prior_roll("_min", W_PLAYER, MIN_PLAYER)
    p_min = prior_roll("_min", W_PLAYER, MIN_PLAYER, "mean")
    n_prior = g.cumcount().to_numpy(float)

    def ratio(num, den, min_den):
        return np.where((den >= min_den) & np.isfinite(den) & np.isfinite(num), num / den, np.nan)

    prof = pd.DataFrame({
        "pid": d["pid"].to_numpy(), "date": d["date"].to_numpy(), "prof_n": n_prior,
        "p_rim2": ratio(s_fga - s_tpa, s_fga, 5.0),
        "p_3pa": ratio(s_tpa, s_fga, 5.0),
        "p_fta": ratio(s_fta, s_fga, 5.0),
        "p_astfgm": ratio(s_ast, s_fgm, 5.0),
        "p_usage": ratio(s_fga + 0.44 * s_fta + s_tov, s_min, 10.0),
        "p_min": p_min,
    })
    return prof


def build_combined_team_games(comb, box_team):
    tg = pd.read_pickle(TG_PKL)
    need = ["gid", "team", "date", "fga", "fgm", "tpa", "fta", "oreb", "dreb", "tov", "ast",
            "blk", "pf", "poss", "o_fga", "o_fgm", "o_tpa", "o_fta", "o_ast", "o_oreb", "o_dreb"]
    t = tg[need].copy()
    t["gid"] = t["gid"].astype(str)
    t["date"] = pd.to_datetime(t["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    t["opp"] = tg["opp"].astype(str).to_numpy()

    bx = comb[comb["date"] >= "2026-10-01"].copy()
    bx["mins"] = bx["min"].fillna(0.0)
    agg = bx.groupby(["gid", "date", "team", "opp"], as_index=False).agg({
        "fga": "sum", "fgm": "sum", "tpa": "sum", "fta": "sum", "oreb": "sum", "dreb": "sum",
        "tov": "sum", "ast": "sum", "blk": "sum", "pf": "sum",
    })
    agg["poss"] = agg["fga"] - agg["oreb"] + agg["tov"] + 0.44 * agg["fta"]
    atk_cols = ["fga", "fgm", "tpa", "fta", "oreb", "dreb", "tov", "ast"]
    attack = agg[["gid", "team"] + atk_cols].copy()
    attack = attack.rename(columns={c: f"o_{c}" for c in atk_cols})
    agg2 = agg.merge(attack, on=["gid", "team"], how="left")
    oppa = agg[["gid", "team", "fga", "fgm", "tpa", "fta", "ast", "oreb", "dreb"]].copy()
    oppa = oppa.rename(columns={"team": "opp", "fga": "o_fga", "fgm": "o_fgm", "tpa": "o_tpa",
                                "fta": "o_fta", "ast": "o_ast", "oreb": "o_oreb", "dreb": "o_dreb"})
    agg2 = agg2.drop(columns=["o_fga", "o_fgm", "o_tpa", "o_fta", "o_ast", "o_oreb", "o_dreb"])
    agg2 = agg2.merge(oppa, on=["gid", "opp"], how="left")
    box_tg = agg2[need + ["opp"]].copy()
    out = pd.concat([t[need + ["opp"]], box_tg], ignore_index=True)
    out = out[~out["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    out["team"] = out["team"].astype(str)
    out["opp"] = out["opp"].astype(str)
    for c in need:
        if c not in ("gid", "team", "date"):
            out[c] = pd.to_numeric(out[c], errors="coerce")
    out = out.sort_values(["team", "date", "gid"]).drop_duplicates(["team", "date"], keep="last")
    return out.reset_index(drop=True)


def build_team_schemes(comb, tg, box_team):
    """Causal defensive-scheme vector per team-game row (strict prior team games),
    including pbp_team garbage-time context."""
    c = comb.copy()
    c["is_c"] = (c["posg"].astype(str).str.upper() == "C").astype(int)
    c["started_c"] = ((c["starter"] == 1) & (c["is_c"] == 1) & (c["min"] > 0)).astype(int)
    cg = c.groupby(["team", "date", "gid"], as_index=False)["started_c"].max()
    cg = cg.sort_values(["team", "date", "gid"])
    cg["center_avail"] = (cg.groupby("team", sort=False)["started_c"].shift(1)
                          .groupby(cg["team"], sort=False).rolling(W_CENTER, min_periods=1).mean()
                          .reset_index(level=0, drop=True).to_numpy(float))
    cg = cg.drop_duplicates(["team", "date"], keep="last")[["team", "date", "center_avail"]]

    t = tg.merge(cg, on=["team", "date"], how="left")
    # Explicit pbp_team garbage-time context (available 2023-24..2025-26)
    pbp = pd.read_pickle(PBP_PKL)
    pbp["gid"] = pbp["gid"].astype(str)
    pbp["team"] = pbp["team"].astype(str)
    pbp = pbp[["gid", "team", "garbage_secs", "margin_q3"]].drop_duplicates(["gid", "team"])
    pbp["garbage_secs"] = pd.to_numeric(pbp["garbage_secs"], errors="coerce")
    t = t.merge(pbp[["gid", "team", "garbage_secs"]], on=["gid", "team"], how="left")
    t["garbage_secs"] = pd.to_numeric(t["garbage_secs"], errors="coerce")
    t = t.sort_values(["team", "date", "gid"]).reset_index(drop=True)
    t["allow2pa"] = (t["o_fga"] - t["o_tpa"]).clip(lower=0.0)
    cols = ["blk", "allow2pa", "o_tpa", "o_fga", "o_ast", "o_fgm", "pf", "poss", "garbage_secs"]
    g = t.groupby("team", sort=False)

    def prior_roll(col, w, minp):
        s = g[col].shift(1)
        r = s.groupby(t["team"], sort=False).rolling(w, min_periods=minp)
        out = r.sum()
        out.index = t.index
        return out.to_numpy(float)

    def prior_count(w, minp):
        s = g["poss"].shift(1).notna().astype(float)
        r = s.groupby(t["team"], sort=False).rolling(w, min_periods=minp).sum()
        out = r
        out.index = t.index
        return out.to_numpy(float)

    s = {col: prior_roll(col, W_TEAM, MIN_TEAM) for col in cols}
    n_g = prior_count(W_TEAM, MIN_TEAM)

    def ratio(num, den):
        return np.where((den > 0) & np.isfinite(num) & np.isfinite(den), num / den, np.nan)

    sch = pd.DataFrame({
        "team": t["team"].to_numpy(), "date": t["date"].to_numpy(),
        "d_rim_blk": ratio(s["blk"], s["allow2pa"]),
        "d_3pa_allowed": ratio(s["o_tpa"], s["o_fga"]),
        "d_ast_per_fgm": ratio(s["o_ast"], s["o_fgm"]),
        "d_foul_rate": ratio(s["pf"], s["poss"]),
        "d_pace": np.where(n_g > 0, s["poss"] / np.maximum(n_g, 1.0), np.nan),
        "d_center_avail": t["center_avail"].to_numpy(),
        "d_garbage_share": np.where(n_g > 0, s["garbage_secs"] / np.maximum(n_g, 1.0) / 2880.0, np.nan),
        "d_n": n_g,
    })
    sch = sch.sort_values(["team", "date"]).reset_index(drop=True)
    sch["d_center_avail"] = sch.groupby("team", sort=False)["d_center_avail"].ffill()
    return sch[["team", "date"] + D_FEATS + ["d_n"]]


def attach_asof(left, right, left_key, right_key, left_date, right_date, cols, prefix):
    r = right[[right_key, right_date] + cols].copy()
    r = r.rename(columns={right_key: "_rk", right_date: "_rd"})
    r["_rk"] = np.asarray(r["_rk"].astype(str), dtype=object)
    r["_rd"] = pd.to_datetime(r["_rd"], errors="coerce")
    r = r.dropna(subset=["_rd"]).sort_values("_rd").reset_index(drop=True)
    l = left.copy()
    l["_row"] = np.arange(len(l))
    l2 = pd.DataFrame({"_row": l["_row"].to_numpy(),
                       "_lk": np.asarray(l[left_key].astype(str), dtype=object),
                       "_ld": pd.to_datetime(l[left_date], errors="coerce")})
    l2 = l2.sort_values("_ld").reset_index(drop=True)
    m = pd.merge_asof(l2, r, left_on="_ld", right_on="_rd", left_by="_lk", right_by="_rk",
                      direction="backward", allow_exact_matches=False)
    m = m.sort_values("_row").reset_index(drop=True)
    for c in cols:
        l[f"{prefix}{c}"] = m[c].to_numpy() if c in m.columns else np.nan
    return l


def load_panel():
    p = pd.read_parquet(PANEL)
    need = ["season", "date", "gid", "pid", "market", "team", "opp", "line", "p_market", "y",
            "ask", "pick_under"]
    missing = sorted(set(need) - set(p.columns))
    if missing:
        raise ValueError(f"panel missing columns {missing}")
    p = p[need].copy()
    p["date"] = p["date"].astype(str).str[:10]
    p["gid"] = p["gid"].astype(str)
    p["pid"] = p["pid"].astype(str)
    p["team"] = p["team"].astype(str)
    p["opp"] = p["opp"].astype(str)
    p = p[~p["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    p = p[p["market"].isin(STATS)].copy()
    p["pick_under"] = pd.to_numeric(p["pick_under"], errors="coerce").fillna(0.0)
    for c in ["line", "p_market", "y", "ask"]:
        p[c] = pd.to_numeric(p[c], errors="coerce")
    p = p.dropna(subset=["p_market", "y", "line"]).copy()
    p["y"] = p["y"].astype(int)
    return p.reset_index(drop=True)


def build_hist_panel_features(panel, prof, sch):
    out = attach_asof(panel, prof, "pid", "pid", "date", "date", P_FEATS + ["prof_n", "p_min"], "")
    out = attach_asof(out, sch, "opp", "team", "date", "date", D_FEATS + ["d_n"], "")
    return out


# ---------------------------------------------------------------------------
# F3 (Dec 2026) primary real Kalshi panel + supplemental
# ---------------------------------------------------------------------------
def build_f3_primary(box):
    series_stat = {
        "KXNBAREB": "reb", "KXNBAREBPROT": "reb", "KXNBAPTS": "pts", "KXNBAPTSPROT": "pts",
        "KXNBA3PT": "tpm", "KXNBA3PTPROT": "tpm", "KXNBAAST": "ast", "KXNBAASTPROT": "ast",
    }
    bx = box.copy()
    bx["date"] = bx["date"].astype(str).str[:10]
    key = {}
    for r in bx.itertuples(index=False):
        key[(r.date, r.name_norm, r.team)] = r
    key_nt = {}
    for r in bx.itertuples(index=False):
        key_nt.setdefault((r.date, r.name_norm), []).append(r)

    raw = []
    seen = set()
    with open(COMBO_JSONL) as fh:
        for line in fh:
            try:
                d = json.loads(line)
            except Exception:
                continue
            if not str(d.get("placed_at", "")).startswith("2026-12"):
                continue
            slate = str(d.get("slate_date", ""))[:10]
            for lg in d.get("legs", []) or []:
                if not isinstance(lg, dict):
                    continue
                if str(lg.get("sport", "")).lower() != "nba":
                    continue
                st = series_stat.get(str(lg.get("series", "")))
                if st is None:
                    continue
                tk = lg.get("ticker") or lg.get("market_ticker") or lg.get("leg")
                if tk in seen:
                    continue
                seen.add(tk)
                raw.append((slate, lg, st))

    next_day = lambda ds: (pd.Timestamp(ds) + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    recs = []
    for slate, lg, st in raw:
        line = parse_line(lg)
        if line is None or not slate:
            continue
        nk = norm_name(lg.get("player", ""))
        team = str(lg.get("team")) if lg.get("team") else None
        br = None
        if team:
            for dd in (next_day(slate), slate):
                br = key.get((dd, nk, team))
                if br is not None:
                    break
        if br is None:
            for dd in (next_day(slate), slate):
                cands = key_nt.get((dd, nk), [])
                if len(cands) == 1:
                    br = cands[0]
                    break
        if br is None:
            continue
        if int(getattr(br, "dnp", 0)) == 1 or not np.isfinite(getattr(br, "min", np.nan)) or getattr(br, "min") <= 0:
            continue
        actual = float(getattr(br, st, np.nan))
        if not np.isfinite(actual):
            continue
        side = str(lg.get("side", "")).lower()
        if side not in ("yes", "no"):
            continue
        ask = lg.get("ask")
        bid = lg.get("bid")
        if ask is None or bid is None:
            continue
        ask, bid = float(ask), float(bid)
        if not (0 < ask < 1 and 0 <= bid <= 1):
            continue
        if bool(lg.get("live")) if lg.get("live") is not None else False:
            continue
        if ask - bid > SPREAD_MAX + 1e-9:
            continue
        mid = lg.get("mid")
        try:
            mid = float(mid)
        except Exception:
            mid = (ask + bid) / 2.0
        if not (0 < mid < 1):
            mid = (ask + bid) / 2.0
        T = int(math.ceil(line - 1e-9))
        hit = int(actual >= T) if side == "yes" else int(actual < T)
        recs.append({
            "date": slate, "gid": str(br.gid), "pid": str(br.pid), "name_norm": nk,
            "player": lg.get("player"), "team": str(br.team), "opp": str(br.opp),
            "stat": st, "line": float(line), "T": T, "side_yes": int(side == "yes"),
            "y": hit, "ask": ask, "bid": bid, "spread": ask - bid, "mid": mid,
            "actual": actual, "box_date": str(br.date), "ticker": lg.get("ticker"),
        })
    df = pd.DataFrame(recs)
    if len(df):
        df = df[~df["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
        df = df.sort_values(["date", "gid", "pid", "stat", "side_yes", "line", "ticker"])
        df = df.drop_duplicates(["date", "gid", "pid", "stat", "side_yes", "line"], keep="first")
        df = df.reset_index(drop=True)
    return df, len(raw)


def build_f3_supplemental(box):
    fw = pd.read_parquet(FWD_LEGS)
    fw = fw[(fw["sport"] == "NBA") & (fw["season"] == "2026-27-Dec")].copy()
    mkt = {"points": "pts", "rebounds": "reb", "assists": "ast", "threes": "tpm"}
    fw["stat"] = fw["market"].map(mkt)
    fw = fw.dropna(subset=["stat"]).copy()
    bx = box.copy()
    bx["date"] = bx["date"].astype(str).str[:10]
    key_nt = {}
    for r in bx.itertuples(index=False):
        if int(getattr(r, "dnp", 0)) == 1 or not np.isfinite(r.min) or r.min <= 0:
            continue
        key_nt.setdefault((r.date, r.name_norm), []).append(r)
    next_day = lambda ds: (pd.Timestamp(ds) + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    recs = []
    for r in fw.itertuples(index=False):
        nk = norm_name(r.entity)
        br = None
        for dd in (next_day(str(r.date)), str(r.date)):
            cands = key_nt.get((dd, nk), [])
            if len(cands) == 1:
                br = cands[0]
                break
        if br is None:
            continue
        ask = float(r.ask) if np.isfinite(r.ask) else np.nan
        if not (0 < ask < 1):
            continue
        side = str(r.side).upper()
        if side not in ("YES", "NO"):
            continue
        recs.append({
            "date": str(r.date), "gid": str(r.gid), "pid": str(br.pid), "name_norm": nk,
            "player": r.entity, "team": str(br.team), "opp": str(br.opp), "stat": r.stat,
            "line": float(r.line), "T": int(math.ceil(float(r.line) - 1e-9)),
            "side_yes": int(side == "YES"), "y": int(r.hit), "ask": ask, "bid": np.nan,
            "mid": ask, "actual": np.nan, "box_date": str(br.date), "ticker": None,
        })
    df = pd.DataFrame(recs)
    if len(df):
        df = df[~df["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
        df = df.drop_duplicates(["date", "gid", "pid", "stat", "side_yes", "line"], keep="first")
        df = df.reset_index(drop=True)
    return df


# ---------------------------------------------------------------------------
# Summary_slim 2025-26 shot-type validation (not used in gate features; no
# 2023-24/2024-25 coverage)
# ---------------------------------------------------------------------------
def validate_summary_slim(tg):
    files = sorted(glob.glob(str(SUMM_DIR / "*.json")))
    rows = []
    n_files = 0
    n_2025_26 = 0
    for f in files:
        try:
            d = json.load(open(f))
        except Exception:
            continue
        n_files += 1
        ds = str(d.get("date", ""))[:10]
        if not (ds >= "2025-10-01" and ds < "2026-09-01"):
            continue
        n_2025_26 += 1
        gid = str(d.get("id", ""))
        team_abbr = {str(c["id"]): c["abbr"] for c in d.get("competitors", [])}
        cnt = {}
        for p in d.get("plays", []):
            ab = team_abbr.get(str(p.get("tm")))
            if ab is None:
                continue
            txt = str(p.get("x", "")).lower()
            tt = str(p.get("t", "")).lower()
            if "free throw" in txt or "free throw" in tt:
                continue
            if "makes" not in txt and "misses" not in txt:
                continue
            rec = cnt.setdefault(ab, {"fga": 0, "tpa": 0, "rim": 0, "pull": 0})
            if "three point" in txt or "three point" in tt:
                rec["tpa"] += 1
                rec["fga"] += 1
                if "pullup" in tt or "pullup" in txt:
                    rec["pull"] += 1
            elif any(k in tt for k in ["layup", "dunk", "tip", "hook"]) or any(k in txt for k in ["layup", "dunk"]):
                rec["rim"] += 1
                rec["fga"] += 1
            elif ("jump shot" in tt or "jumper" in txt or "jump shot" in txt
                  or "fade away" in tt or "floating" in tt):
                rec["fga"] += 1
        for ab, v in cnt.items():
            rows.append({"gid": gid, "date": ds, "team": ab, **v})
    df = pd.DataFrame(rows)
    out = {"n_files": int(n_files), "n_files_2025_26": int(n_2025_26),
           "n_team_game_rows": int(len(df)),
           "date_min": str(df["date"].min()) if len(df) else None,
           "date_max": str(df["date"].max()) if len(df) else None}
    if len(df):
        tgg = tg[["gid", "team", "date", "tpa", "fga"]].copy()
        tgg["gid"] = tgg["gid"].astype(str)
        m = df.merge(tgg, on=["gid", "team"], how="left", suffixes=("_plays", "_box"))
        m = m[m["fga_box"].notna() & (m["fga_box"] > 20)].copy()
        if len(m):
            plays3 = m["tpa_plays"] / m["fga_plays"].clip(lower=1)
            box3 = m["tpa_box"] / m["fga_box"]
            rim = m["rim"] / m["fga_plays"].clip(lower=1)
            box2 = (m["fga_box"] - m["tpa_box"]) / m["fga_box"]
            out.update({
                "matched_team_games": int(len(m)),
                "corr_plays_3pa_rate_vs_box_3pa_rate": safe(np.corrcoef(plays3, box3)[0, 1]),
                "mean_abs_diff_3pa_rate": safe(np.mean(np.abs(plays3 - box3))),
                "mean_rim_rate_plays": safe(rim.mean()),
                "corr_rim_rate_vs_box_2pa_share": safe(np.corrcoef(rim, box2)[0, 1]),
                "note": "summary_slim covers 2025-26 (+2 games 2026-27) only; used as proxy validation, not as causal F1/F2 training input",
            })
    return out


# ---------------------------------------------------------------------------
# Design matrix: top 10 mechanistic interactions, causal standardization
# ---------------------------------------------------------------------------
def make_design_multi(tr_df, tr_sign, df_list, sign_list):
    Xtr = tr_df[P_FEATS].to_numpy(float)
    Dtr = tr_df[D_FEATS].to_numpy(float)
    medx = np.nanmedian(Xtr, axis=0)
    medx = np.where(np.isfinite(medx), medx, 0.0)
    medd = np.nanmedian(Dtr, axis=0)
    medd = np.where(np.isfinite(medd), medd, 0.0)
    Xtr = np.where(np.isnan(Xtr), medx, Xtr)
    Dtr = np.where(np.isnan(Dtr), medd, Dtr)
    mux, sdx = Xtr.mean(axis=0), Xtr.std(axis=0)
    sdx = np.where(sdx > 0, sdx, 1.0)
    mud, sdd = Dtr.mean(axis=0), Dtr.std(axis=0)
    sdd = np.where(sdd > 0, sdd, 1.0)
    Zx_tr = (Xtr - mux) / sdx
    Zd_tr = (Dtr - mud) / sdd
    F_tr = np.column_stack([Zx_tr[:, p] * Zd_tr[:, q] for p, q in zip(PAIR_P, PAIR_Q)])
    mu_f, sd_f = F_tr.mean(axis=0), F_tr.std(axis=0)
    sd_f = np.where(sd_f > 0, sd_f, 1.0)

    def transform(df, sign):
        X = df[P_FEATS].to_numpy(float)
        D = df[D_FEATS].to_numpy(float)
        X = np.where(np.isnan(X), medx, X)
        D = np.where(np.isnan(D), medd, D)
        Zx = (X - mux) / sdx
        Zd = (D - mud) / sdd
        F = np.column_stack([Zx[:, p] * Zd[:, q] for p, q in zip(PAIR_P, PAIR_Q)])
        Fz = (F - mu_f) / sd_f
        S = np.asarray(sign, float)[:, None] * Fz
        return S

    S_tr = transform(tr_df, tr_sign)
    S_others = [transform(df, s) for df, s in zip(df_list, sign_list)]
    info = {"medx": medx, "medd": medd, "mux": mux, "sdx": sdx,
            "mud": mud, "sdd": sdd, "mu_f": mu_f, "sd_f": sd_f}
    return S_tr, S_others, info


# ---------------------------------------------------------------------------
# M1: ElasticNet residual logistic with offset (coordinate descent)
# ---------------------------------------------------------------------------
def soft_threshold(x, thr):
    return np.sign(x) * max(abs(x) - thr, 0.0)


def fit_elasticnet(S, off, y, alpha, l1_ratio, max_sweeps=60, tol=1e-6):
    n, p = S.shape
    beta = np.zeros(p)
    eta = np.asarray(off, float).copy()
    b0 = 0.0
    l1 = alpha * l1_ratio
    l2 = alpha * (1.0 - l1_ratio)
    for sweep in range(max_sweeps):
        p_ = sigmoid(eta)
        g0 = np.mean(y - p_)
        h0 = np.mean(p_ * (1.0 - p_))
        d0 = g0 / max(h0, 1e-9)
        b0 += d0
        eta = eta + d0
        max_delta = abs(d0)
        for j in range(p):
            xj = S[:, j]
            bj = beta[j]
            eta_no = eta - xj * bj if bj != 0.0 else eta
            p_no = sigmoid(eta_no)
            w = p_no * (1.0 - p_no)
            g = np.mean(xj * (y - p_no))
            h = np.mean(xj * xj * w)
            denom = h + l2 + 1e-12
            new = soft_threshold(g, l1) / denom
            if new != bj:
                beta[j] = new
                eta = eta_no + xj * new
                max_delta = max(max_delta, abs(new - bj))
        if max_delta < tol:
            break
    return {"b0": float(b0), "beta": beta}


def predict_linear(model, S, off):
    return sigmoid(np.asarray(off, float) + model["b0"] + S @ model["beta"])


# ---------------------------------------------------------------------------
# M2: Rank-1 Empirical-Bayes shrunk bilinear interaction (MacKay updates)
# ---------------------------------------------------------------------------
def fit_rank1_eb(S, off, y, n_p=len(P_FEATS), n_d=len(D_FEATS), max_eb=6):
    n = len(y)
    off = np.asarray(off, float)
    y = np.asarray(y, float)
    # ridge logistic init for SVD rank-1 factor
    def ridge_obj(b):
        eta = np.clip(off + S @ b, -30, 30)
        p = sigmoid(eta)
        return (-np.mean(y * np.log(np.clip(p, 1e-12, 1.0)) + (1 - y) * np.log(np.clip(1 - p, 1e-12, 1.0)))
                + 0.5 * 1e-3 * float(b @ b))
    r0 = minimize(ridge_obj, np.zeros(S.shape[1]), method="BFGS", options={"maxiter": 200})
    b_init = r0.x if np.all(np.isfinite(r0.x)) else np.zeros(S.shape[1])
    W = np.zeros((n_p, n_d))
    for k, (i, j) in enumerate(zip(PAIR_P, PAIR_Q)):
        W[i, j] = b_init[k]
    U, sv, Vt = np.linalg.svd(W)
    init = np.zeros(1 + n_p + n_d)
    if sv[0] > 1e-8:
        init[1:1 + n_p] = np.sqrt(sv[0]) * U[:, 0]
        init[1 + n_p:] = np.sqrt(sv[0]) * Vt[0]
    else:
        init[1:1 + n_p] = 0.01
        init[1 + n_p:] = 0.01

    def obj(theta, tau):
        b0 = theta[0]
        u = theta[1:1 + n_p]
        v = theta[1 + n_p:]
        coef = u[PAIR_P] * v[PAIR_Q]
        eta = np.clip(off + b0 + S @ coef, -30, 30)
        p = sigmoid(eta)
        nll = -np.mean(y * np.log(np.clip(p, 1e-12, 1.0)) + (1 - y) * np.log(np.clip(1 - p, 1e-12, 1.0)))
        r = (p - y) / n
        gc = S.T @ r
        gu = np.zeros(n_p)
        gv = np.zeros(n_d)
        for k, (ii, jj) in enumerate(zip(PAIR_P, PAIR_Q)):
            gu[ii] += gc[k] * v[jj]
            gv[jj] += gc[k] * u[ii]
        pen = 0.5 * tau * float(u @ u + v @ v)
        return nll + pen, np.concatenate([[r.sum()], gu + tau * u, gv + tau * v])

    tau = 0.01
    theta = init
    conv = False
    for it in range(max_eb):
        res = minimize(obj, theta, args=(tau,), jac=True, method="L-BFGS-B",
                       options={"maxiter": 300, "ftol": 1e-12})
        if not np.all(np.isfinite(res.x)):
            break
        theta = res.x
        conv = bool(res.success)
        b0 = theta[0]
        u = theta[1:1 + n_p]
        v = theta[1 + n_p:]
        coef = u[PAIR_P] * v[PAIR_Q]
        p = sigmoid(off + b0 + S @ coef)
        w = p * (1.0 - p)
        G = np.zeros((n, 1 + n_p + n_d))
        G[:, 0] = 1.0
        for k, (ii, jj) in enumerate(zip(PAIR_P, PAIR_Q)):
            G[:, 1 + ii] += v[jj] * S[:, k]
            G[:, 1 + n_p + jj] += u[ii] * S[:, k]
        Hlik = (G.T * w) @ G / n
        H = Hlik + tau * np.diag([0.0] + [1.0] * (n_p + n_d))
        Hinv = np.linalg.pinv(H)
        gamma = (1 + n_p + n_d) - tau * np.sum(np.diag(Hinv)[1:])
        norm2 = float(u @ u + v @ v)
        if norm2 < 1e-14:
            tau = 1e3
            break
        tau_new = gamma / max(n * norm2, 1e-12)
        if not np.isfinite(tau_new):
            break
        tau_new = float(np.clip(tau_new, 1e-6, 1e3))
        if abs(tau_new - tau) / max(tau, 1e-12) < 1e-3:
            tau = tau_new
            break
        tau = tau_new
    b0 = float(theta[0])
    u = theta[1:1 + n_p]
    v = theta[1 + n_p:]
    coef = u[PAIR_P] * v[PAIR_Q]
    return {"b0": b0, "u": u, "v": v, "coef": coef, "tau": float(tau),
            "converged": conv, "ridge_beta": b_init}


def predict_rank1(model, S, off):
    return sigmoid(np.asarray(off, float) + model["b0"] + S @ model["coef"])


# ---------------------------------------------------------------------------
# M3: Monotonic-constrained LightGBM with offset (strong L2, depth<=3)
# ---------------------------------------------------------------------------
def lgb_params():
    return {
        "objective": "binary",
        "boosting": "gbdt",
        "max_depth": 3,
        "num_leaves": 8,
        "min_data_in_leaf": 200,
        "min_sum_hessian_in_leaf": 10.0,
        "learning_rate": 0.02,
        "lambda_l2": 100.0,
        "lambda_l1": 0.0,
        "feature_fraction": 1.0,
        "bagging_fraction": 0.8,
        "bagging_freq": 1,
        "monotone_constraints": MONO_SIGNS,
        "seed": SEED,
        "deterministic": True,
        "force_col_wise": True,
        "verbose": -1,
        "num_threads": 4,
    }


def fit_lgbm(S, off, y, rounds=200):
    ds = lgb.Dataset(S, label=np.asarray(y, float), init_score=np.asarray(off, float),
                     params=lgb_params(), free_raw_data=True)
    model = lgb.train(lgb_params(), ds, num_boost_round=rounds)
    return model


def predict_lgbm(model, S, off):
    raw = model.predict(S, raw_score=True)
    return sigmoid(np.asarray(off, float) + raw), raw


# ---------------------------------------------------------------------------
# M4 calibration helpers: temperature + binary Venn-Abers (binned inductive)
# ---------------------------------------------------------------------------
def pav_weighted(w, ysum):
    n = len(w)
    out = np.zeros(n)
    stack = []
    for i in range(n):
        wi = float(w[i])
        yi = float(ysum[i])
        start = i
        if wi <= 0:
            continue
        while stack:
            pw, py, ps, pe = stack[-1]
            if py / pw > yi / wi:
                stack.pop()
                wi += pw
                yi += py
                start = ps
            else:
                break
        stack.append([wi, yi, start, i])
    for wsum, ysum_, s, e in stack:
        out[s:e + 1] = ysum_ / wsum if wsum > 0 else 0.5
    return out


class VennAbersBinary:
    def __init__(self, n_bins=VA_BINS):
        self.n_bins = n_bins

    def fit(self, scores, y):
        scores = np.asarray(scores, float)
        y = np.asarray(y, float)
        qs = np.linspace(0.0, 1.0, self.n_bins + 1)
        edges = np.unique(np.quantile(scores, qs))
        if len(edges) < 2:
            span = max(1e-6, float(np.max(scores) - np.min(scores)))
            edges = np.array([float(np.min(scores) - span), float(np.max(scores) + span)])
        self.inner = edges[1:-1]
        self.nb = len(self.inner) + 1
        idx = np.searchsorted(self.inner, scores, side="right")
        counts = np.bincount(idx, minlength=self.nb).astype(float)
        pos = np.bincount(idx, weights=y, minlength=self.nb).astype(float)
        self.counts = counts
        self.pos = pos
        pred = np.empty(self.nb)
        width = np.empty(self.nb)
        for b in range(self.nb):
            c0 = counts.copy()
            p0 = pos.copy()
            c0[b] += 1.0
            out0 = pav_weighted(c0, p0)[b]
            c1 = counts.copy()
            p1 = pos.copy()
            c1[b] += 1.0
            p1[b] += 1.0
            out1 = pav_weighted(c1, p1)[b]
            pred[b] = 0.5 * (out0 + out1)
            width[b] = abs(out1 - out0)
        self.pred = np.clip(pred, 1e-6, 1 - 1e-6)
        self.width = width
        self.n_fit = int(len(y))
        self.lo = float(np.min(scores))
        self.hi = float(np.max(scores))
        return self

    def predict(self, scores):
        scores = np.asarray(scores, float)
        idx = np.searchsorted(self.inner, scores, side="right")
        idx = np.clip(idx, 0, self.nb - 1)
        return self.pred[idx], self.width[idx]


def fit_temperature(logits, y):
    logits = np.asarray(logits, float)
    y = np.asarray(y, float)

    def f(T):
        return float(logloss(sigmoid(logits / T), y).mean())

    res = minimize_scalar(f, bounds=(0.2, 5.0), method="bounded", options={"xatol": 1e-4})
    return float(res.x) if np.isfinite(res.x) else 1.0


def inner_folds_by_date(dates, K=INNER_K):
    dates = np.asarray(dates).astype(str)
    u = np.sort(pd.unique(dates))
    if len(u) < K * 2:
        K = 2
    blocks = np.array_split(u, K)
    d2b = {}
    for b, arr in enumerate(blocks):
        for d in arr:
            d2b[d] = b
    bids = np.array([d2b[d] for d in dates], dtype=int)
    folds = []
    for k in range(1, K):
        tr = np.where(bids < k)[0]
        va = np.where(bids == k)[0]
        if len(tr) >= 50 and len(va) >= 20:
            folds.append((tr, va))
    return folds, K


# ---------------------------------------------------------------------------
# Fit all four families on a context (train arrays + test arrays)
# ---------------------------------------------------------------------------
def fit_predict_families(S_tr, off_tr, y_tr, dates_tr, S_te, off_te, y_te=None, tag=""):
    n_tr = len(y_tr)
    folds, K = inner_folds_by_date(dates_tr)
    info = {"inner_K": K, "inner_folds": len(folds)}

    # ---------------- M1: select alpha/l1 by inner chronological CV ----------------
    alphas = [1e-4, 3e-4, 1e-3, 3e-3, 1e-2, 3e-2]
    l1s = [0.2, 0.5, 0.9]
    best_m1 = None
    for alpha in alphas:
        for l1 in l1s:
            losses, weights = [], []
            for tr_i, va_i in folds:
                m = fit_elasticnet(S_tr[tr_i], off_tr[tr_i], y_tr[tr_i], alpha, l1)
                p = predict_linear(m, S_tr[va_i], off_tr[va_i])
                losses.append(float(logloss(p, y_tr[va_i]).mean()))
                weights.append(len(va_i))
            score = float(np.average(losses, weights=weights)) if losses else 1e9
            if best_m1 is None or score < best_m1["cv_logloss"]:
                best_m1 = {"alpha": alpha, "l1_ratio": l1, "cv_logloss": score}
    m1_final = fit_elasticnet(S_tr, off_tr, y_tr, best_m1["alpha"], best_m1["l1_ratio"])
    p_m1_te = predict_linear(m1_final, S_te, off_te)
    # M1 inner OOF shifts (for M4)
    oof_m1 = np.full(n_tr, np.nan)
    for tr_i, va_i in folds:
        m = fit_elasticnet(S_tr[tr_i], off_tr[tr_i], y_tr[tr_i], best_m1["alpha"], best_m1["l1_ratio"])
        oof_m1[va_i] = m["b0"] + S_tr[va_i] @ m["beta"]
    info["M1_alpha"] = best_m1["alpha"]
    info["M1_l1_ratio"] = best_m1["l1_ratio"]
    info["M1_cv_logloss"] = best_m1["cv_logloss"]
    info["M1_n_nonzero"] = int(np.sum(np.abs(m1_final["beta"]) > 1e-8))
    info["M1_beta"] = [float(x) for x in m1_final["beta"]]
    info["M1_b0"] = m1_final["b0"]

    # ---------------- M2: rank-1 Empirical-Bayes bilinear ----------------
    m2_final = fit_rank1_eb(S_tr, off_tr, y_tr)
    p_m2_te = predict_rank1(m2_final, S_te, off_te)
    oof_m2 = np.full(n_tr, np.nan)
    for tr_i, va_i in folds:
        m = fit_rank1_eb(S_tr[tr_i], off_tr[tr_i], y_tr[tr_i])
        oof_m2[va_i] = m["b0"] + S_tr[va_i] @ m["coef"]
    info["M2_tau"] = m2_final["tau"]
    info["M2_converged"] = bool(m2_final["converged"])
    info["M2_b0"] = m2_final["b0"]
    info["M2_coef"] = [float(x) for x in m2_final["coef"]]

    # ---------------- M3: monotone LightGBM with offset ----------------
    m3_final = fit_lgbm(S_tr, off_tr, y_tr)
    p_m3_te, sh_m3_te = predict_lgbm(m3_final, S_te, off_te)
    oof_m3 = np.full(n_tr, np.nan)
    for tr_i, va_i in folds:
        m = fit_lgbm(S_tr[tr_i], off_tr[tr_i], y_tr[tr_i])
        _, sh = predict_lgbm(m, S_tr[va_i], off_tr[va_i])
        oof_m3[va_i] = sh
    info["M3_rounds"] = 200
    info["M3_lambda_l2"] = 100.0

    # ---------------- M4: temperature + Venn-Abers calibrated ensemble ----------------
    oof_idx = np.concatenate([va_i for _, va_i in folds]) if folds else np.array([], dtype=int)
    oof_idx = np.unique(oof_idx)
    if len(oof_idx) >= 50:
        sh_oof = (oof_m1[oof_idx] + oof_m2[oof_idx] + oof_m3[oof_idx]) / 3.0
        z_oof = off_tr[oof_idx] + sh_oof
        T = fit_temperature(z_oof, y_tr[oof_idx])
        va = VennAbersBinary(VA_BINS).fit(z_oof / T, y_tr[oof_idx])
        ens_te = (p_m1_te * 0 + 0)  # placeholder to keep structure clear
        # compute ensemble test logit from stored final shifts
        sh1_te = m1_final["b0"] + S_te @ m1_final["beta"]
        sh2_te = m2_final["b0"] + S_te @ m2_final["coef"]
        sh3_te = sh_m3_te
        z_te = (off_te + (sh1_te + sh2_te + sh3_te) / 3.0) / T
        p_m4_va, va_width_te = va.predict(z_te)
        p_m4_temp = sigmoid(z_te)
        out_of_range = (z_te < va.lo) | (z_te > va.hi)
        p_m4_te = np.where(out_of_range, p_m4_temp, p_m4_va)
        info["M4_temperature"] = T
        info["M4_va_mean_width_oof"] = float(np.mean(va.width))
        info["M4_va_mean_width_test"] = float(np.mean(va_width_te[~out_of_range])) if np.any(~out_of_range) else 0.0
        info["M4_frac_test_out_of_va_range"] = float(np.mean(out_of_range))
        info["M4_n_cal"] = int(len(oof_idx))
        info["M4_calibration"] = ("temperature + binary Venn-Abers on inner chrono-OOF ensemble logits; "
                                  "out-of-range test scores fall back to temperature-calibrated logit")
    else:
        # fallback: ensemble without calibration (should not happen)
        sh1_te = m1_final["b0"] + S_te @ m1_final["beta"]
        sh2_te = m2_final["b0"] + S_te @ m2_final["coef"]
        z_te = off_te + (sh1_te + sh2_te + sh_m3_te) / 3.0
        p_m4_te = sigmoid(z_te)
        info["M4_temperature"] = 1.0
        info["M4_n_cal"] = int(len(oof_idx))
        info["M4_calibration"] = "fallback_uncalibrated_ensemble"

    preds = {"M1": p_m1_te, "M2": p_m2_te, "M3": p_m3_te, "M4": p_m4_te}
    info["tag"] = tag
    return preds, info


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    WORK.mkdir(exist_ok=True)
    log("loading panel and constructing causal profiles")
    panel = load_panel()
    box, box_team = parse_box()
    comb = build_combined_player_logs(box)
    prof = build_player_profiles(comb)
    tg = build_combined_team_games(comb, box_team)
    sch = build_team_schemes(comb, tg, box_team)

    pbp = pd.read_pickle(PBP_PKL)
    pbp_gids = set(pbp["gid"].astype(str))
    tg_gids = set(tg["gid"].astype(str))
    cov = {
        "panel_rows": int(len(panel)),
        "panel_seasons": {str(k): int(v) for k, v in panel["season"].value_counts().sort_index().items()},
        "player_logs_rows": int(len(comb)),
        "player_logs_2026_27_rows": int((comb["date"] >= "2026-10-01").sum()),
        "box_2026_27_games": int(box["gid"].nunique()),
        "box_2026_27_dates": [str(box["date"].min()), str(box["date"].max())],
        "team_game_rows": int(len(tg)),
        "team_scheme_rows": int(len(sch)),
        "pbp_team_rows": int(len(pbp)),
        "pbp_team_gid_overlap_with_team_games": int(len(pbp_gids & tg_gids)),
        "pbp_team_d_garbage_share_nonnull": float(sch["d_garbage_share"].notna().mean()),
    }
    log("validating summary_slim shot-type proxies (2025-26 only)")
    try:
        cov["summary_slim_validation"] = validate_summary_slim(tg)
    except Exception as e:
        cov["summary_slim_validation"] = {"error": str(e)}
    log(f"summary_slim validation: {cov['summary_slim_validation']}")

    log("attaching causal profiles to historical panel")
    pf = build_hist_panel_features(panel, prof, sch)
    for c in P_FEATS + D_FEATS:
        pf[c] = pd.to_numeric(pf[c], errors="coerce")
    cov["panel_profile_nonnull_rate"] = {c: float(pf[c].notna().mean()) for c in P_FEATS + D_FEATS}
    cov["panel_profile_nonnull_rate_by_season"] = {
        str(s): {c: float(pf.loc[pf["season"] == s, c].notna().mean()) for c in P_FEATS + D_FEATS}
        for s in sorted(pf["season"].unique())
    }
    log(f"profile coverage: {cov['panel_profile_nonnull_rate']}")

    # ---------------- Walk-forward F1/F2 evaluation ----------------
    eval_pieces = []
    fold_meta = {}
    for fold in FOLDS:
        fn = fold["name"]
        for stat in STATS:
            tr = pf[(pf["season"].isin(fold["train"])) & (pf["market"] == stat)].copy()
            te = pf[(pf["season"] == fold["test"]) & (pf["market"] == stat)].copy()
            if tr.empty or te.empty:
                raise ValueError(f"{fn} {stat}: empty train/test")
            if set(tr["gid"]) & set(te["gid"]):
                raise ValueError(f"{fn} {stat}: gid overlap")
            if tr["date"].max() >= te["date"].min():
                raise ValueError(f"{fn} {stat}: look-ahead")
            sign_tr = (1.0 - 2.0 * tr["pick_under"].to_numpy(float))
            sign_te = (1.0 - 2.0 * te["pick_under"].to_numpy(float))
            S_tr, (S_te,), _ = make_design_multi(tr, sign_tr, [te], [sign_te])
            off_tr = logit(tr["p_market"].to_numpy(float))
            off_te = logit(te["p_market"].to_numpy(float))
            y_tr = tr["y"].to_numpy(float)
            y_te = te["y"].to_numpy(float)
            preds, info = fit_predict_families(S_tr, off_tr, y_tr, tr["date"].to_numpy(),
                                               S_te, off_te, y_te, tag=f"{fn}|{stat}")
            piece = te[["date", "gid", "season", "market", "y", "p_market", "ask",
                        "pick_under"]].copy()
            for m in MODELS:
                piece[f"p_{m}"] = preds[m]
            eval_pieces.append(piece)
            fold_meta[f"{fn}|{stat}"] = {
                "n_train": int(len(tr)), "n_test": int(len(te)),
                "train_date_max": str(tr["date"].max()),
                "test_date_min": str(te["date"].min()), "test_date_max": str(te["date"].max()),
                "gid_overlap": 0, **info,
            }
            bm = np.mean((te["p_market"].to_numpy(float) - y_te) ** 2)
            log(f"{fn} {stat}: train={len(tr)} test={len(te)} mkt_brier={bm:.6f} "
                f"M1={np.mean((preds['M1']-y_te)**2):.6f} M2={np.mean((preds['M2']-y_te)**2):.6f} "
                f"M3={np.mean((preds['M3']-y_te)**2):.6f} M4={np.mean((preds['M4']-y_te)**2):.6f} "
                f"(alpha={info.get('M1_alpha')}, l1={info.get('M1_l1_ratio')}, tau={info.get('M2_tau'):.5f})")
    ev = pd.concat(eval_pieces, ignore_index=True)

    # ---------------- Metrics and contrasts vs B1 ----------------
    groups = list(STATS) + ["POOLED"]
    metric_rows = []
    contrasts = []
    seed_i = 0
    for fold in FOLDS:
        fn = fold["name"]
        for g in groups:
            f = ev[ev["season"] == fold["test"]]
            if g != "POOLED":
                f = f[f["market"] == g]
            y = f["y"].to_numpy(float)
            pm = f["p_market"].to_numpy(float)
            gid = f["gid"].to_numpy()
            dt = f["date"].to_numpy()
            b_m = float(np.mean((pm - y) ** 2))
            l_m = float(logloss(pm, y).mean())
            for m in MODELS:
                pf_ = f[f"p_{m}"].to_numpy(float)
                metric_rows.append({
                    "fold": fn, "group": g, "model": m, "n": int(len(y)),
                    "brier_market": b_m, "brier_model": float(np.mean((pf_ - y) ** 2)),
                    "log_loss_market": l_m, "log_loss_model": float(logloss(pf_, y).mean()),
                })
                for metric, va, vb in [("brier", (pf_ - y) ** 2, (pm - y) ** 2),
                                       ("log_loss", logloss(pf_, y), logloss(pm, y))]:
                    for cl, ids in [("gid", gid), ("date", dt)]:
                        seed_i += 1
                        r = boot_mean_diff_cluster(va - vb, ids, SEED + seed_i)
                        contrasts.append({
                            "fold": fn, "group": g, "model": m,
                            "contrast": f"{m}_minus_market", "metric": metric, "cluster": cl, **r,
                        })

    # ---------------- Historical proxy-ask ROI ----------------
    hist_roi = []
    for fold in FOLDS:
        fn = fold["name"]
        for g in groups:
            f = ev[ev["season"] == fold["test"]]
            if g != "POOLED":
                f = f[f["market"] == g]
            ask = f["ask"].to_numpy(float)
            valid = np.isfinite(ask) & (ask > 0) & (ask < 1)
            ask_c = np.clip(np.where(valid, ask, 0.5), 1e-6, 1 - 1e-6)
            fee = kalshi_fee(ask_c)
            cost = np.where(valid, ask_c + fee, 0.5)
            for m in MODELS:
                pv = f[f"p_{m}"].to_numpy(float)
                trade = valid & np.isfinite(pv) & (pv > cost)
                d = boot_roi_cluster(f["y"].to_numpy(float), cost, trade,
                                     f["date"].astype(str).to_numpy(), SEED + 70000 + len(hist_roi))
                gd = boot_roi_cluster(f["y"].to_numpy(float), cost, trade,
                                      f["gid"].astype(str).to_numpy(), SEED + 80000 + len(hist_roi))
                hist_roi.append({
                    "fold": fn, "group": g, "model": m,
                    "n_valid_ask": int(valid.sum()), "n_selected": int(trade.sum()),
                    "roi_post_fee": d["roi"], "roi_ci_date": d["ci95"],
                    "roi_ci_gid": gd["ci95"], "p_le0_date": d["p_le0"], "p_le0_gid": gd["p_le0"],
                })

    # ---------------- Zero-refit all-season models for F3 ----------------
    log("building F3 Dec-2026 primary real Kalshi panel")
    f3_primary, n_raw = build_f3_primary(box)
    f3_primary = attach_asof(f3_primary, prof, "pid", "pid", "date", "date",
                             P_FEATS + ["prof_n", "p_min"], "")
    f3_primary = attach_asof(f3_primary, sch, "opp", "team", "date", "date",
                             D_FEATS + ["d_n"], "")
    for c in P_FEATS + D_FEATS:
        f3_primary[c] = pd.to_numeric(f3_primary[c], errors="coerce")

    f3_res = {"n_raw_unique_legs": int(n_raw), "n_settled_liquid_dedup": int(len(f3_primary))}
    f3_tests = []
    f3_models_info = {}
    if len(f3_primary):
        f3_primary["ask_fee"] = kalshi_fee(f3_primary["ask"].to_numpy(float))
        f3_primary["cost"] = f3_primary["ask"].to_numpy(float) + f3_primary["ask_fee"].to_numpy(float)
        for m in MODELS:
            f3_primary[f"p_{m}"] = np.nan
        for stat in STATS:
            mask = (f3_primary["stat"] == stat).to_numpy()
            if mask.sum() == 0:
                continue
            tr_all = pf[pf["market"] == stat].copy()
            te3 = f3_primary.loc[mask].copy()
            sign_tr = (1.0 - 2.0 * tr_all["pick_under"].to_numpy(float))
            sign_te = np.where(te3["side_yes"].to_numpy(int) == 1, 1.0, -1.0)
            S_tr, (S_te,), _ = make_design_multi(tr_all, sign_tr, [te3], [sign_te])
            off_tr = logit(tr_all["p_market"].to_numpy(float))
            off_te = logit(te3["mid"].to_numpy(float))
            y_tr = tr_all["y"].to_numpy(float)
            y_te = te3["y"].to_numpy(float)
            preds, info = fit_predict_families(S_tr, off_tr, y_tr, tr_all["date"].to_numpy(),
                                               S_te, off_te, y_te, tag=f"F3_all|{stat}")
            f3_models_info[stat] = info
            for m in MODELS:
                f3_primary.loc[mask, f"p_{m}"] = preds[m]
            log(f"F3 {stat}: n={int(mask.sum())} M4_selected="
                f"{int((preds['M4'] > te3['cost'].to_numpy(float)).sum())}")
        f3_by_model = {}
        y = f3_primary["y"].to_numpy(float)
        ask = np.clip(f3_primary["ask"].to_numpy(float), 1e-6, 1 - 1e-6)
        cost = f3_primary["cost"].to_numpy(float)
        for m in MODELS:
            pmod = np.clip(f3_primary[f"p_{m}"].to_numpy(float), 1e-6, 1 - 1e-6)
            trade = pmod > cost
            rd = boot_roi_cluster(y, cost, trade, f3_primary["date"].astype(str).to_numpy(), SEED + 9001)
            rg = boot_roi_cluster(y, cost, trade, f3_primary["gid"].astype(str).to_numpy(), SEED + 9002)
            all_mask = np.ones(len(f3_primary), bool)
            ad = boot_roi_cluster(y, cost, all_mask, f3_primary["date"].astype(str).to_numpy(), SEED + 9003)
            ag = boot_roi_cluster(y, cost, all_mask, f3_primary["gid"].astype(str).to_numpy(), SEED + 9004)
            f3_by_model[m] = {
                "brier_model": float(np.mean((pmod - y) ** 2)),
                "brier_market": float(np.mean((ask - y) ** 2)),
                "log_loss_model": float(logloss(pmod, y).mean()),
                "log_loss_market": float(logloss(ask, y).mean()),
                "n_model_selected": int(trade.sum()),
                "model_selected_roi": {
                    "roi": rd["roi"], "roi_ci_date": rd["ci95"], "roi_ci_gid": rg["ci95"],
                    "p_le0_date": rd["p_le0"], "p_le0_gid": rg["p_le0"],
                    "n_traded": rd["n_traded"],
                    "n_dates_selected": int(f3_primary.loc[trade, "date"].nunique()),
                    "n_games_selected": int(f3_primary.loc[trade, "gid"].nunique()),
                },
                "all_liquid_roi": {
                    "roi": ad["roi"], "roi_ci_date": ad["ci95"], "roi_ci_gid": ag["ci95"],
                    "p_le0_date": ad["p_le0"], "p_le0_gid": ag["p_le0"], "n": int(len(f3_primary)),
                },
            }
            f3_tests.append((f"F3|primary|{m}|roi_date", rd["p_le0"]))
            f3_tests.append((f"F3|primary|{m}|roi_gid", rg["p_le0"]))
        f3_res.update({
            "n_by_stat": {str(k): int(v) for k, v in f3_primary["stat"].value_counts().items()},
            "n_by_date": {str(k): int(v) for k, v in f3_primary["date"].value_counts().sort_index().items()},
            "profile_nonnull_rate": {c: float(f3_primary[c].notna().mean()) for c in P_FEATS + D_FEATS},
            "mean_ask": float(ask.mean()), "hit_rate": float(y.mean()),
            "by_model": f3_by_model,
        })
        log(f"F3 primary n={len(f3_primary)}: "
            + " ".join(f"{m}_sel={f3_by_model[m]['n_model_selected']}:roi={f3_by_model[m]['model_selected_roi']['roi']}"
                       for m in MODELS))
    else:
        f3_res.update({"by_model": {}, "note": "no settled liquid legs"})

    # ---------------- F3 supplemental ----------------
    log("building supplemental F3 forward panel")
    supp = {}
    supp_tests = []
    try:
        f3s = build_f3_supplemental(box)
        f3s = attach_asof(f3s, prof, "pid", "pid", "date", "date",
                          P_FEATS + ["prof_n", "p_min"], "")
        f3s = attach_asof(f3s, sch, "opp", "team", "date", "date", D_FEATS + ["d_n"], "")
        for c in P_FEATS + D_FEATS:
            f3s[c] = pd.to_numeric(f3s[c], errors="coerce")
        if len(f3s):
            for m in MODELS:
                f3s[f"p_{m}"] = np.nan
            for stat in STATS:
                mask = (f3s["stat"] == stat).to_numpy()
                if mask.sum() == 0:
                    continue
                tr_all = pf[pf["market"] == stat].copy()
                te3 = f3s.loc[mask].copy()
                sign_tr = (1.0 - 2.0 * tr_all["pick_under"].to_numpy(float))
                sign_te = np.where(te3["side_yes"].to_numpy(int) == 1, 1.0, -1.0)
                S_tr, (S_te,), _ = make_design_multi(tr_all, sign_tr, [te3], [sign_te])
                off_tr = logit(tr_all["p_market"].to_numpy(float))
                off_te = logit(te3["mid"].to_numpy(float))
                y_tr = tr_all["y"].to_numpy(float)
                # reuse F3 all-season fitted models? Refit for clarity; same zero-refit protocol.
                # To save time, use the same fit_predict_families (strictly before Dec-2026).
                preds, info = fit_predict_families(S_tr, off_tr, y_tr, tr_all["date"].to_numpy(),
                                                   S_te, off_te, te3["y"].to_numpy(float),
                                                   tag=f"F3supp_all|{stat}")
                for m in MODELS:
                    f3s.loc[mask, f"p_{m}"] = preds[m]
            y = f3s["y"].to_numpy(float)
            ask = np.clip(f3s["ask"].to_numpy(float), 1e-6, 1 - 1e-6)
            fee = kalshi_fee(ask)
            cost = ask + fee
            by_model = {}
            for m in MODELS:
                pmod = np.clip(f3s[f"p_{m}"].to_numpy(float), 1e-6, 1 - 1e-6)
                trade = pmod > cost
                rd = boot_roi_cluster(y, cost, trade, f3s["date"].astype(str).to_numpy(), SEED + 9101)
                rg = boot_roi_cluster(y, cost, trade, f3s["gid"].astype(str).to_numpy(), SEED + 9102)
                by_model[m] = {
                    "n_traded": int(trade.sum()),
                    "roi_model_selected": rd["roi"], "roi_ci_date": rd["ci95"],
                    "roi_ci_gid": rg["ci95"], "p_le0_date": rd["p_le0"], "p_le0_gid": rg["p_le0"],
                    "brier_model": float(np.mean((pmod - y) ** 2)),
                    "brier_market": float(np.mean((ask - y) ** 2)),
                    "log_loss_model": float(logloss(pmod, y).mean()),
                    "log_loss_market": float(logloss(ask, y).mean()),
                }
                supp_tests.append((f"F3|supplemental|{m}|roi_date", rd["p_le0"]))
                supp_tests.append((f"F3|supplemental|{m}|roi_gid", rg["p_le0"]))
            supp = {
                "note": "fs_parlay_forward_legs.parquet NBA Dec-2026 kalshi_ask (ask==fair, no bid/ask spread, "
                        "DNP excluded where box matched); supplemental only, not the strict gate.",
                "n": int(len(f3s)),
                "n_by_date": {str(k): int(v) for k, v in f3s["date"].value_counts().sort_index().items()},
                "hit_rate": float(y.mean()), "mean_ask": float(ask.mean()),
                "by_model": by_model,
            }
            log(f"F3 supplemental n={len(f3s)}: "
                + " ".join(f"{m}_sel={by_model[m]['n_traded']}:roi={by_model[m]['roi_model_selected']}"
                           for m in MODELS))
        else:
            supp = {"n": 0, "note": "no box-matched forward legs"}
    except Exception as e:
        supp = {"error": str(e)}
    f3_res["supplemental"] = supp
    f3_res["excluded_dates"] = list(BAD_MMDD)

    # ---------------- Multiplicity: pre-registered gate family (40) ----------------
    # 4 models x 2 folds x 2 metrics x 2 cluster types (POOLED) = 32
    # + 4 models x 2 cluster types F3 primary selected ROI = 8
    gate_entries = []
    for c in contrasts:
        if c["group"] == "POOLED":
            gate_entries.append(("contrast", c))
    f3_primary_tests = [(lab, p) for lab, p in f3_tests]
    p_gate = ([c["p_two_sided"] for _, c in gate_entries] + [p for _, p in f3_primary_tests])
    qbh, pholm = bh_holm(p_gate)
    for idx, (_, c) in enumerate(gate_entries):
        c["bh_q"] = float(qbh[idx])
        c["holm_p"] = float(pholm[idx])
        c["family"] = "gate_pooled"
        c["family_size"] = len(p_gate)
    for j, (lab, p) in enumerate(f3_primary_tests):
        idx = len(gate_entries) + j
        f3_res.setdefault("multiplicity_tests", {})[lab] = {
            "p": safe(p), "bh_q": float(qbh[idx]), "holm_p": float(pholm[idx]),
            "family": "gate_pooled", "family_size": len(p_gate),
        }
    # exploratory per-stat family (128) and supplemental F3 family (8)
    exp_entries = [c for c in contrasts if c["group"] != "POOLED"]
    if exp_entries:
        qe, he = bh_holm([c["p_two_sided"] for c in exp_entries])
        for idx, c in enumerate(exp_entries):
            c["bh_q_exploratory"] = float(qe[idx])
            c["holm_p_exploratory"] = float(he[idx])
            c["family"] = "exploratory_per_stat"
            c["family_size"] = len(exp_entries)
    if supp_tests:
        qs_, hs_ = bh_holm([p for _, p in supp_tests])
        for idx, (lab, p) in enumerate(supp_tests):
            supp.setdefault("multiplicity_tests", {})[lab] = {
                "p": safe(p), "bh_q": float(qs_[idx]), "holm_p": float(hs_[idx]),
                "family": "exploratory_f3_supplemental", "family_size": len(supp_tests),
            }
    f3_res["multiplicity"] = {
        "gate_family_size": len(p_gate),
        "gate_family_definition": "4 models x 2 folds x 2 metrics x 2 cluster types (POOLED) = 32, "
                                  "+ 4 models x 2 cluster types F3 primary selected-leg ROI = 8, total 40",
        "exploratory_per_stat_family_size": len(exp_entries),
        "exploratory_f3_supplemental_family_size": len(supp_tests),
        "gate_tests": f3_res.get("multiplicity_tests", {}),
    }

    # ---------------- Gates and verdicts ----------------
    def cmp_of(fold, metric, cl, model, grp="POOLED"):
        for c in contrasts:
            if (c["fold"] == fold and c["metric"] == metric and c["cluster"] == cl
                    and c["model"] == model and c["group"] == grp):
                return c
        return None

    def hist_roi_of(fold, model, grp="POOLED"):
        for r in hist_roi:
            if r["fold"] == fold and r["model"] == model and r["group"] == grp:
                return r
        return None

    deploy_checks = {}
    deployable_models = []
    for m in MODELS:
        per_fold = {}
        for fold in FOLDS:
            fn = fold["name"]
            rows = {}
            for metric in ("brier", "log_loss"):
                for cl in ("gid", "date"):
                    r = cmp_of(fn, metric, cl, m)
                    ok = bool(r and r["estimate"] is not None and r["estimate"] < 0 and
                              r["ci95"][1] is not None and r["ci95"][1] < 0 and
                              (r.get("bh_q") is not None and r["bh_q"] <= 0.05))
                    rows[f"{metric}|{cl}"] = {
                        "estimate": r["estimate"] if r else None,
                        "ci95": r["ci95"] if r else None,
                        "p_two_sided": r["p_two_sided"] if r else None,
                        "p_improve_le": r.get("p_improve_le") if r else None,
                        "bh_q": r.get("bh_q") if r else None,
                        "ok": ok,
                    }
            per_fold[fn] = {"all_ok": all(v["ok"] for v in rows.values()), "rows": rows}
        deploy_ok = all(per_fold[fn]["all_ok"] for fn in per_fold)
        if deploy_ok:
            deployable_models.append(m)
        deploy_checks[m] = {"all_ok": deploy_ok, "folds": per_fold}

    deployable = len(deployable_models) > 0

    # EDGE per deployable model: historical proxy-ask pooled ROI positive CI in F1/F2
    # + F3 primary selected-leg ROI non-negative.
    edge_models = []
    if deployable:
        for m in deployable_models:
            h1 = hist_roi_of("F1", m)
            h2 = hist_roi_of("F2", m)
            h_ok = bool(
                h1 and h1["roi_post_fee"] is not None and h1["roi_post_fee"] > 0
                and h1["roi_ci_date"][0] is not None and h1["roi_ci_date"][0] > 0
                and h1["roi_ci_gid"][0] is not None and h1["roi_ci_gid"][0] > 0
                and h2 and h2["roi_post_fee"] is not None and h2["roi_post_fee"] > 0
                and h2["roi_ci_date"][0] is not None and h2["roi_ci_date"][0] > 0
                and h2["roi_ci_gid"][0] is not None and h2["roi_ci_gid"][0] > 0
            )
            f3m = f3_res.get("by_model", {}).get(m, {})
            f3_roi = f3m.get("model_selected_roi", {}).get("roi")
            f3_ok = bool(f3_roi is not None and f3_roi >= 0)
            if h_ok and f3_ok:
                edge_models.append(m)
    edge = len(edge_models) > 0
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable else "NO EDGE")
    headline_model = edge_models[0] if edge_models else (
        deployable_models[0] if deployable_models else "M4")

    log(f"verdict={verdict} deployable={deployable} models={deployable_models} edge_models={edge_models}")

    # ---------------- Frozen evaluator + blind recompute on headline model ----------------
    frozen_summary = {}
    for fold in FOLDS:
        fn = fold["name"]
        f = ev[ev["season"] == fold["test"]][["date", "gid", "y", "p_market", f"p_{headline_model}"]].copy()
        f = f.rename(columns={"y": "outcome", f"p_{headline_model}": "p_model"})
        f["split"] = "test"
        pred_path = WORK / f"{STEM}_{fn}_preds.csv"
        f.to_csv(pred_path, index=False, float_format="%.8f")
        claim = {
            "n": int(len(f)), "hit_rate": float(f["outcome"].mean()),
            "brier": float(np.mean((f["p_model"] - f["outcome"]) ** 2)),
            "log_loss": float(logloss(f["p_model"], f["outcome"]).mean()),
        }
        claim_path = WORK / f"{STEM}_{fn}_claim.json"
        claim_path.write_text(json.dumps(claim, indent=2))
        out_eval = WORK / f"{STEM}_{fn}_frozen_eval.json"
        pe = subprocess.run([sys.executable, str(HERE / "frozen_evaluator.py"), "eval",
                             "--preds", str(pred_path), "--study-id", STUDY,
                             "--variant-id", f"{fn}_{headline_model}",
                             "--family", "FBQ", "--status", "discard" if not edge else "keep",
                             "--stake", "dollar", "--bootstrap", "1000", "--no-log",
                             "--out", str(out_eval)],
                            cwd=HERE, capture_output=True, text=True)
        out_blind = WORK / f"{STEM}_{fn}_blind.json"
        pb = subprocess.run([sys.executable, str(HERE / "blind_recompute.py"),
                             "--preds", str(pred_path), "--claimed", str(claim_path),
                             "--tol", "0.005", "--min-n", "50", "--stake", "dollar", "--json"],
                            cwd=HERE, capture_output=True, text=True)
        try:
            blind_json = json.loads(pb.stdout)
        except Exception:
            blind_json = {"raw_stdout": pb.stdout[:1000], "raw_stderr": pb.stderr[:500], "rc": pb.returncode}
        out_blind.write_text(json.dumps(json_clean(blind_json), indent=2))
        # DISK HYGIENE: delete raw prediction dump unless certified EDGE winner
        try:
            if verdict == "EDGE" and headline_model in edge_models:
                import gzip
                gzp = pred_path.with_suffix(".csv.gz")
                with open(pred_path, "rb") as src, gzip.open(gzp, "wb") as dst:
                    dst.write(src.read())
                pred_path.unlink()
            else:
                pred_path.unlink()
        except Exception:
            pass
        frozen_summary[fn] = {
            "model": headline_model,
            "frozen_eval_rc": pe.returncode, "blind_rc": pb.returncode,
            "blind_result": blind_json.get("result"), "blind_blocks": blind_json.get("blocks"),
            "eval_json": f"fbq383_work/{out_eval.name}",
            "blind_json": f"fbq383_work/{out_blind.name}",
            "raw_preds_retained": bool(verdict == "EDGE" and headline_model in edge_models),
        }
        log(f"{fn} headline={headline_model}: frozen rc={pe.returncode} blind rc={pb.returncode} "
            f"result={blind_json.get('result')}")

    # ---------------- Build result JSON ----------------
    per_stat = {}
    for g in STATS:
        per_stat[g] = {}
        for fold in FOLDS:
            fn = fold["name"]
            per_stat[g][fn] = {
                m: {
                    "brier_minus_market_gid": cmp_of(fn, "brier", "gid", m, g),
                    "brier_minus_market_date": cmp_of(fn, "brier", "date", m, g),
                    "logloss_minus_market_gid": cmp_of(fn, "log_loss", "gid", m, g),
                    "logloss_minus_market_date": cmp_of(fn, "log_loss", "date", m, g),
                } for m in MODELS
            }

    result = {
        "study_id": STUDY,
        "harness_version": "frozen_evaluator/1.0.0",
        "verdict": verdict,
        "headline_model": headline_model,
        "gates": {
            "DEPLOYABLE_FIX": deploy_checks,
            "DEPLOYABLE_FIX_any_model": deployable,
            "deployable_models": deployable_models,
            "EDGE": {"deployable_all_ok": deployable, "edge_models": edge_models},
        },
        "config": {
            "folds": FOLDS, "stats": list(STATS), "models": list(MODELS),
            "B": B, "seed": SEED,
            "player_profile_dims": P_FEATS, "defensive_scheme_dims": D_FEATS,
            "top10_interaction_terms": [
                {"name": x[0], "player_dim": P_FEATS[x[1]], "defense_dim": D_FEATS[x[2]],
                 "monotone_sign_over_tendency": x[3]} for x in PAIRS
            ],
            "player_window_games": W_PLAYER, "team_window_games": W_TEAM,
            "center_window_games": W_CENTER, "inner_K": INNER_K,
            "orientation": "eta_side = logit(p_market_side) + b0 + f(sign_side * z_player * z_defense), "
                           "sign_side=+1 over/YES, -1 under/NO",
            "market_reference": "fbq206_matchup_panel p_market = no-vig oriented closing side probability (B1)",
            "historical_ask_source": "fbq206_matchup_panel ask = sportsbook best-price implied probability (proxy, not executable Kalshi ask)",
            "f3_primary_source": "data/real_kalshi_combos.jsonl Dec-2026 NBA single-stat legs, settled from data/raw/nba_box, DNP excluded, live excluded, ask-bid<=0.05, dedup by ticker",
            "f3_fee": "ceil(0.07 * ask * (1-ask) * 100)/100",
            "f3_supplemental_source": "fs_parlay_forward_legs.parquet NBA 2026-27-Dec kalshi_ask (ask==fair, no spread column)",
            "excluded_dates": list(BAD_MMDD),
            "inputs_note": "data/nba_factors/player_features.pkl + data/raw/nba_box provide causal player shot-profile vectors; "
                           "data/nba_factors/team_games.pkl + data/nba_factors/pbp_team.pkl provide causal defensive-scheme and garbage-time context; "
                           "data/nba_factors/summary_slim covers 2025-26 only and is used as shot-type proxy validation, not training input; "
                           "fbq206_matchup_panel.parquet provides the market/B1 panel for F1/F2; "
                           "fs_parlay_forward_legs.parquet provides supplemental F3.",
        },
        "coverage": cov,
        "fold_meta": fold_meta,
        "metrics": metric_rows,
        "comparisons": contrasts,
        "historical_proxy_roi": hist_roi,
        "f3_dec2026_real_kalshi": f3_res,
        "f3_models_info": f3_models_info,
        "per_stat_summary": per_stat,
        "frozen_evaluator": frozen_summary,
    }
    OUT_JSON.write_text(json.dumps(json_clean(result), indent=1, allow_nan=False) + "\n")
    log(f"wrote {OUT_JSON}")

    # ---------------- Markdown report ----------------
    write_report(result)

    print(json.dumps(json_clean({
        "verdict": verdict,
        "deployable_models": deployable_models,
        "edge_models": edge_models,
        "headline_model": headline_model,
        "f3_primary_n": f3_res.get("n_settled_liquid_dedup"),
        "f3_selected": {m: f3_res.get("by_model", {}).get(m, {}).get("n_model_selected") for m in MODELS},
        "f3_roi": {m: f3_res.get("by_model", {}).get(m, {}).get("model_selected_roi", {}).get("roi") for m in MODELS},
    }), indent=1))


def write_report(result):
    def fmt(x, nd=6):
        if x is None:
            return "None"
        try:
            return f"{float(x):.{nd}f}"
        except Exception:
            return str(x)

    def ci(c):
        if not c or c[0] is None or c[1] is None:
            return "None"
        return f"[{c[0]:+.6f}, {c[1]:+.6f}]"

    def cipct(c):
        if not c or c[0] is None or c[1] is None:
            return "None"
        return f"[{100*c[0]:+.2f}%, {100*c[1]:+.2f}%]"

    def find_cmp(fold, group, model, metric, cl):
        for c in result["comparisons"]:
            if (c["fold"] == fold and c["group"] == group and c["model"] == model
                    and c["metric"] == metric and c["cluster"] == cl):
                return c
        return None

    def find_metric(fold, group, model):
        for r in result["metrics"]:
            if r["fold"] == fold and r["group"] == group and r["model"] == model:
                return r
        return None

    def find_hist(fold, group, model):
        for r in result["historical_proxy_roi"]:
            if r["fold"] == fold and r["group"] == group and r["model"] == model:
                return r
        return None

    lines = []
    lines.append("# FBQ-383: Variance-Reduced Sparse Tactical Interactions over Closing Market Logit (NBA)")
    lines.append("")
    lines.append(f"**Verdict: {result['verdict']}** (headline model {result['headline_model']}).")
    lines.append("")
    lines.append("## Hypothesis and design")
    lines.append("- Parent FBQ-365: dense rank-2 residual bilinear FM on 5D player shot-profile x 6D opponent defensive-scheme vectors. F1 (train 2023-24 -> test 2024-25) worsened B1 Brier by +0.000732 (p=0.002); F2 (train 2023-24..2024-25 -> test 2025-26) was flat (+0.000044, CI crosses 0). Classic high-variance overfit.")
    lines.append("- This study keeps the same strictly causal panel and offset `logit(B1)`, but restricts to 10 pre-registered basketball-mechanistic interaction terms and benchmarks 4 variance-reduced families:")
    lines.append("  - **M1** ElasticNet / L1-sparse residual logistic (alpha/l1_ratio selected by inner chronological CV strictly inside train).")
    lines.append("  - **M2** Rank-1 Empirical-Bayes shrunk bilinear interaction (factorized over the 10 mechanistic pairs; MacKay evidence updates for L2 shrinkage).")
    lines.append("  - **M3** Monotonic-constrained LightGBM (depth<=3, strong L2, `init_score=offset`, pre-registered monotone signs).")
    lines.append("  - **M4** Temperature + binary Venn-Abers calibrated ensemble of M1-M3 (calibration fit on inner chronological OOF predictions only).")
    lines.append("")
    lines.append("### Top 10 interaction terms")
    lines.append("| term | player dim | defense dim | monotone sign (over tendency) |")
    lines.append("|---|---|---|---:|")
    for x in result["config"]["top10_interaction_terms"]:
        lines.append(f"| {x['name']} | {x['player_dim']} | {x['defense_dim']} | {x['monotone_sign_over_tendency']:+d} |")
    lines.append("")
    cov = result["coverage"]
    lines.append("## Data, coverage and causality")
    lines.append(f"- Panel: `fbq206_matchup_panel.parquet`, {cov['panel_rows']} oriented main-line prop legs; seasons {cov['panel_seasons']}; Nov 28-29 excluded; zero gid overlap and train date < test date asserted in every fold.")
    lines.append(f"- Player shot-profile source: `data/nba_factors/player_features.pkl` ({cov['player_logs_rows']} played player-games combined with 2026-27 box logs; 2026-27 dates {cov['box_2026_27_dates']}).")
    lines.append(f"- Opponent defensive-scheme source: `data/nba_factors/team_games.pkl` ({cov['team_game_rows']} team-game rows) plus `data/nba_factors/pbp_team.pkl` ({cov['pbp_team_rows']} rows; {cov['pbp_team_gid_overlap_with_team_games']} gid overlap), giving causal garbage-time share `d_garbage_share` for 2023-24..2025-26 (2026-27 F3 median-imputed).")
    lines.append(f"- Historical profile non-null rates: {json.dumps(cov['panel_profile_nonnull_rate'])}.")
    if "summary_slim_validation" in cov:
        ss = cov["summary_slim_validation"]
        lines.append(f"- `data/nba_factors/summary_slim/` covers 2025-26 (plus 2 games 2026-27) only; used as shot-type proxy validation, not as causal F1/F2 training input. Files={ss.get('n_files')}, 2025-26 files={ss.get('n_files_2025_26')}, matched team-games={ss.get('matched_team_games')}, corr(play 3PA rate, box 3PA rate)={fmt(ss.get('corr_plays_3pa_rate_vs_box_3pa_rate'),4)}, mean abs diff={fmt(ss.get('mean_abs_diff_3pa_rate'),4)}, mean rim attempt rate={fmt(ss.get('mean_rim_rate_plays'),4)}.")
    lines.append("- Strict causality: every player profile value for a prop at date d uses only that player's games dated strictly before d (shift-1 rolling 20-game window, minimum 3 games; `merge_asof` with `allow_exact_matches=False`). Every team scheme value uses only that defense's games dated strictly before d (shift-1 rolling 15-game window, minimum 5 games).")
    lines.append("")
    lines.append("## OOS Brier and log-loss (walk-forward)")
    lines.append("Pooled metrics (B1 = closing no-vig market side probability):")
    lines.append("")
    lines.append("| fold | n | B1 Brier | M1 | M2 | M3 | M4 | B1 LogLoss | M1 | M2 | M3 | M4 |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for fn in ("F1", "F2"):
        r0 = find_metric(fn, "POOLED", "M1")
        if not r0:
            continue
        rr = {m: find_metric(fn, "POOLED", m) for m in MODELS}
        lines.append(f"| {fn} | {r0['n']} | {fmt(r0['brier_market'])} | "
                     + " | ".join(fmt(rr[m]['brier_model']) for m in MODELS)
                     + f" | {fmt(r0['log_loss_market'])} | "
                     + " | ".join(fmt(rr[m]['log_loss_model']) for m in MODELS) + " |")
    lines.append("")
    lines.append("Pooled model-minus-B1 contrasts (negative = model better; B=2000 cluster bootstrap; BH q over the 40-test pre-registered gate family):")
    lines.append("")
    lines.append("| fold | model | metric | cluster | estimate | 95% CI | p (2-sided) | BH q | Holm p |")
    lines.append("|---|---|---|---|---:|---|---:|---:|---:|")
    for fn in ("F1", "F2"):
        for m in MODELS:
            for metric in ("brier", "log_loss"):
                for cl in ("gid", "date"):
                    r = find_cmp(fn, "POOLED", m, metric, cl)
                    if r:
                        lines.append(f"| {fn} | {m} | {metric} | {cl} | {r['estimate']:+.6f} | {ci(r['ci95'])} | "
                                     f"{fmt(r['p_two_sided'],4)} | {fmt(r.get('bh_q'),4)} | {fmt(r.get('holm_p'),4)} |")
    lines.append("")
    lines.append("Per-stat pooled-direction summary (exploratory; see JSON for all cells and separate exploratory BH/Holm):")
    lines.append("")
    lines.append("| fold | stat | model | dBrier (gid) | 95% CI gid | BH q exploratory | dLogLoss (gid) | 95% CI gid |")
    lines.append("|---|---|---|---:|---|---:|---:|---|---|")
    for fn in ("F1", "F2"):
        for stat in STATS:
            for m in MODELS:
                rb = find_cmp(fn, stat, m, "brier", "gid")
                rl = find_cmp(fn, stat, m, "log_loss", "gid")
                if rb and rl:
                    lines.append(f"| {fn} | {stat} | {m} | {rb['estimate']:+.6f} | {ci(rb['ci95'])} | "
                                 f"{fmt(rb.get('bh_q_exploratory'),4)} | {rl['estimate']:+.6f} | {ci(rl['ci95'])} |")
    lines.append("")
    lines.append("### Gate checks per model")
    for m in MODELS:
        dc = result["gates"]["DEPLOYABLE_FIX"][m]
        lines.append(f"- **{m} DEPLOYABLE_FIX={dc['all_ok']}**; " + "; ".join(
            f"{fn} all_ok={dc['folds'][fn]['all_ok']}" for fn in dc["folds"]))
    lines.append("")
    lines.append("## Historical proxy-ask ROI (sportsbook ask + exact Kalshi taker fee)")
    lines.append("Pooled legs selected when `p_model > ask + fee`; historical asks are sportsbook best-price implied probabilities, not executable Kalshi quotes.")
    lines.append("")
    lines.append("| fold | model | n selected | ROI post-fee | date 95% CI | gid 95% CI |")
    lines.append("|---|---|---:|---:|---|---|")
    for fn in ("F1", "F2"):
        for m in MODELS:
            r = find_hist(fn, "POOLED", m)
            if r:
                lines.append(f"| {fn} | {m} | {r['n_selected']} | {100*r['roi_post_fee']:+.2f}% | "
                             f"{cipct(r['roi_ci_date'])} | {cipct(r['roi_ci_gid'])} |")
    lines.append("")
    lines.append("## Zero-refit Dec-2026 real Kalshi ceil-fee ask check")
    f3 = result["f3_dec2026_real_kalshi"]
    lines.append(f"- Primary panel: `data/real_kalshi_combos.jsonl` Dec-2026 NBA single-stat legs, deduplicated by ticker, settled from `data/raw/nba_box` (slate date or slate+1 box file, team match), DNP excluded, live excluded, `ask - bid <= 0.05`, exact fee `ceil(0.07 * ask * (1-ask) * 100)/100`.")
    lines.append(f"- Funnel: {f3.get('n_raw_unique_legs')} unique Dec-2026 NBA stat legs -> {f3.get('n_settled_liquid_dedup')} settled liquid legs; by stat {f3.get('n_by_stat')}; dates {f3.get('n_by_date')}.")
    lines.append(f"- Calibration: mean ask {fmt(f3.get('mean_ask'))}, hit rate {fmt(f3.get('hit_rate'))}; profile coverage {json.dumps(f3.get('profile_nonnull_rate'))}.")
    if f3.get("by_model"):
        lines.append("")
        lines.append("| model | Brier model | Brier ask | LogLoss model | LogLoss ask | n selected | ROI selected | date 95% CI | gid 95% CI | all-liquid ROI |")
        lines.append("|---|---:|---:|---:|---:|---:|---:|---|---|---:|")
        for m in MODELS:
            bm = f3["by_model"].get(m, {})
            sel = bm.get("model_selected_roi", {})
            allr = bm.get("all_liquid_roi", {})
            lines.append(f"| {m} | {fmt(bm.get('brier_model'))} | {fmt(bm.get('brier_market'))} | "
                         f"{fmt(bm.get('log_loss_model'))} | {fmt(bm.get('log_loss_market'))} | "
                         f"{bm.get('n_model_selected')} | {fmt(sel.get('roi'))} | "
                         f"{cipct(sel.get('roi_ci_date'))} | {cipct(sel.get('roi_ci_gid'))} | "
                         f"{fmt(allr.get('roi'))} |")
    supp = f3.get("supplemental", {})
    if supp and "by_model" in supp:
        lines.append("")
        lines.append(f"- Supplemental `fs_parlay_forward_legs.parquet` NBA Dec-2026 kalshi_ask panel: n={supp.get('n')}, mean ask={fmt(supp.get('mean_ask'))}, hit rate={fmt(supp.get('hit_rate'))}; by model ROI: "
                     + "; ".join(f"{m}: sel={supp['by_model'][m]['n_traded']}, ROI={fmt(supp['by_model'][m]['roi_model_selected'])}"
                                 for m in MODELS) + ".")
    lines.append("")
    lines.append("## Gate assessment")
    dep = result["gates"]["DEPLOYABLE_FIX_any_model"]
    lines.append(f"- **DEPLOYABLE FIX: {'PASS' if dep else 'FAIL'}.** Models passing both F1 and F2 Brier AND log-loss gates (95% CI < 0, BH q <= 0.05): {result['gates']['deployable_models'] or 'none'}.")
    lines.append(f"- **EDGE: {'PASS' if result['verdict'] == 'EDGE' else 'FAIL'}.** Models passing DEPLOYABLE FIX plus positive post-fee F1/F2 ROI (clustered CI > 0) and non-negative Dec-2026 primary ROI: {result['gates']['EDGE']['edge_models'] or 'none'}.")
    lines.append(f"- Verdict: **{result['verdict']}**.")
    lines.append("")
    lines.append("## Why it missed / next hypothesis")
    lines.append("- Variance reduction removes the dense-bilinear overfit direction, but the 10 box-proxy interactions carry little incremental information beyond the closing market B1 after strict causal construction. A deployable fix requires a genuinely negative OOS Brier and log-loss contrast in both F1 and F2 with BH q <= 0.05; the calibrated ensemble and sparse families show the direction and magnitude in the tables above.")
    lines.append("- Next hypothesis: use true tracking/shot-zone data (corner-3 share, rim FG% allowed, drop-coverage labels) instead of box proxies, or test hierarchical partial pooling across stats/positions with a pre-registered interaction prior. Revisit only if a new, causally available defensive-coverage signal is found.")
    lines.append("")
    lines.append("## Verified artifacts")
    lines.append(f"- Script: `{STEM}.py`")
    lines.append(f"- Metrics JSON: `{STEM}.json`")
    lines.append(f"- Compact frozen-evaluator and blind-recompute JSONs: `fbq383_work/{STEM}_F{{1,2}}_{{frozen_eval,blind}}.json` (headline model {result['headline_model']}; raw prediction dumps deleted after evaluation unless a certified EDGE winner).")
    fs = result["frozen_evaluator"]
    for fn in ("F1", "F2"):
        if fn in fs:
            lines.append(f"- {fn}: frozen_eval_rc={fs[fn]['frozen_eval_rc']}, blind_rc={fs[fn]['blind_rc']}, blind_result={fs[fn]['blind_result']}.")
    lines.append("- No bets, no live APIs, no SQLite writes (no SQLite opened), no secrets, no git push.")
    OUT_MD.write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
