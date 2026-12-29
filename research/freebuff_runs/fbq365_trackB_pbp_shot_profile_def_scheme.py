#!/usr/bin/env python3
"""FBQ-365: PBP Shot-Profile vs Defensive-Scheme Tactical Interaction Model (NBA).

Research only. Read-only sources:
  research/freebuff_runs/fs_nba_base.parquet (player names, read-only)
  research/freebuff_runs/fbq206_matchup_panel.parquet (market/prop panel, F1/F2)
  research/freebuff_runs/fs_parlay_forward_legs.parquet (supplemental F3 panel)
  data/nba_factors/player_features.pkl (player-game box logs, 2023-24..2025-26)
  data/nba_factors/team_games.pkl (team-game box totals, 2023-24..2025-26)
  data/raw/nba_box/*.json (2026-27 box scores 2026-11-19..2026-12-23)
  data/real_kalshi_combos.jsonl (read-only; Dec-2026 real Kalshi legs/asks/bids)
No SQLite opened. No bets, no live APIs, no secrets, no git push.

Structural mechanism (NOT a tabular rolling-average GBDT, NOT FBQ-316):
  1. Strictly causal player offensive shot-profile vector x (5D):
       rim/2PA share, 3PA rate, FTA rate, assisted-vs-self-created proxy (AST/FGM), usage proxy.
     Strictly causal opponent defensive-scheme vector d (6D):
       rim-protection (BLK per 2PA allowed), 3PA allowed rate, opponent AST/FGM allowed,
       foul rate, pace, starting-center availability.
     All profiles use only games with date strictly before the prop date.
  2. Residual bilinear factorization machine on top of closing market logit B1:
       eta_side = logit(p_market_side) + b0 + sign_side * (a.x + c.d + sum_r (U_r.x)(V_r.d))
     with sign_side = +1 for the over/YES side and -1 for the under/NO side, L2-regularized,
     rank R=2, fixed hyperparameters. Per-stat models (pts/reb/ast/tpm).
  3. OOS walk-forward folds F1 (2023-24 -> 2024-25), F2 (2023-24..24-25 -> 2025-26),
     zero gid overlap, Nov 28-29 excluded; Brier/log-loss contrasts vs B1 with game- and
     date-clustered bootstrap (B=1000) and BH/Holm.
  4. Zero-refit Dec-2026 real Kalshi ceil-fee ask check: settled, non-DNP, spread<=0.05 legs
     from real_kalshi_combos (primary) plus supplemental forward legs.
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

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit

warnings.filterwarnings("ignore")

HERE = Path("/workspace/master-betting/research/freebuff_runs")
REPO = HERE.parent.parent
PANEL = HERE / "fbq206_matchup_panel.parquet"
BASE = HERE / "fs_nba_base.parquet"
FWD_LEGS = HERE / "fs_parlay_forward_legs.parquet"
PF_PKL = REPO / "data/nba_factors/player_features.pkl"
TG_PKL = REPO / "data/nba_factors/team_games.pkl"
BOX_DIR = REPO / "data/raw/nba_box"
COMBO_JSONL = REPO / "data/real_kalshi_combos.jsonl"

STEM = "fbq365_trackB_pbp_shot_profile_def_scheme"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "fbq365_work"
STUDY = "FBQ-365"

SEED = 3652026
B = 1000
TAKER = 0.07
SPREAD_MAX = 0.05
BAD_MMDD = ("11-28", "11-29")
STATS = ("pts", "reb", "ast", "tpm")
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
P_FEATS = ["p_rim2", "p_3pa", "p_fta", "p_astfgm", "p_usage"]
D_FEATS = ["d_rim_blk", "d_3pa_allowed", "d_ast_per_fgm", "d_foul_rate", "d_pace", "d_center_avail"]
RANK = 2
LAM = 10.0
W_PLAYER = 20
MIN_PLAYER = 3
W_TEAM = 15
MIN_TEAM = 5
W_CENTER = 10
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
# Cluster bootstrap helpers
# ---------------------------------------------------------------------------
def boot_mean_diff_cluster(vals, clusters, seed, Bn=B):
    vals = np.asarray(vals, float)
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str), sort=False)
    C = len(uniq)
    if C == 0 or len(vals) == 0:
        return {"estimate": None, "ci95": [None, None], "p_two_sided": None, "n": 0, "n_clusters": 0}
    codes = np.asarray(codes, dtype=np.int64)
    sums = np.bincount(codes, weights=vals, minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    counts = rng.multinomial(C, np.full(C, 1.0 / C), size=Bn)
    den = counts @ cnts
    draws = (counts @ sums) / np.maximum(den, 1e-12)
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p = 2.0 * min((np.sum(draws <= 0) + 1) / (Bn + 1), (np.sum(draws >= 0) + 1) / (Bn + 1))
    return {"estimate": float(vals.mean()), "ci95": [float(lo), float(hi)],
            "p_two_sided": float(min(1.0, p)), "n": int(len(vals)), "n_clusters": int(C)}


def boot_roi_cluster(hit, cost, trade, clusters, seed, Bn=B):
    hit = np.asarray(hit, float)[trade]
    cost = np.asarray(cost, float)[trade]
    n = len(hit)
    if n == 0:
        return {"n_traded": 0, "roi": None, "ci95": [None, None], "p_le0": None}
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
# Box logs (2026-27) and combined player/team game tables
# ---------------------------------------------------------------------------
def parse_box():
    """Parse data/raw/nba_box/*.json into player rows + box index for settlement."""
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
    """Historical player_features + 2026-27 box logs, common schema."""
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
    comb = comb.reset_index(drop=True)
    return comb


def build_player_profiles(comb):
    """Causal (strictly prior, shift-1) 5D shot-profile vector per player-game row."""
    d = comb.sort_values(["pid", "date", "gid"]).reset_index(drop=True)
    d["_fga"] = d["fga"].fillna(0.0)
    d["_tpa"] = d["tpa"].fillna(0.0)
    d["_fta"] = d["fta"].fillna(0.0)
    d["_fgm"] = d["fgm"].fillna(0.0)
    d["_ast"] = d["ast"].fillna(0.0)
    d["_tov"] = d["tov"].fillna(0.0)
    d["_min"] = d["min"].fillna(0.0)
    d["_start"] = d["starter"].fillna(0.0)
    g = d.groupby("pid", sort=False)

    def prior_roll(col, w, minp, kind="sum"):
        s = g[col].shift(1)
        r = s.groupby(d["pid"], sort=False).rolling(w, min_periods=minp)
        out = r.sum() if kind == "sum" else r.mean()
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
        "pid": d["pid"].to_numpy(),
        "date": d["date"].to_numpy(),
        "prof_n": n_prior,
        "p_rim2": ratio(s_fga - s_tpa, s_fga, 5.0),
        "p_3pa": ratio(s_tpa, s_fga, 5.0),
        "p_fta": ratio(s_fta, s_fga, 5.0),
        "p_astfgm": ratio(s_ast, s_fgm, 5.0),
        "p_usage": ratio(s_fga + 0.44 * s_fta + s_tov, s_min, 10.0),
        "p_min": p_min,
    })
    return prof


def build_combined_team_games(comb, box_team):
    """Historical team_games + 2026-27 team-game totals derived from box logs."""
    tg = pd.read_pickle(TG_PKL)
    need = ["gid", "team", "date", "fga", "fgm", "tpa", "fta", "oreb", "dreb", "tov", "ast",
            "blk", "pf", "poss", "o_fga", "o_fgm", "o_tpa", "o_fta", "o_ast", "o_oreb", "o_dreb"]
    t = tg[need].copy()
    t["gid"] = t["gid"].astype(str)
    t["date"] = pd.to_datetime(t["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    t["opp"] = tg["opp"].astype(str).to_numpy()

    # 2026-27 team totals from box player rows (played games only)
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
    # attach opponent's totals (what this team allowed)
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
    """Causal defensive-scheme vector per team-game row (strict prior team games)."""
    # center-starter indicator per team-game from player logs
    c = comb.copy()
    c["is_c"] = (c["posg"].astype(str).str.upper() == "C").astype(int)
    c["started_c"] = ((c["starter"] == 1) & (c["is_c"] == 1) & (c["min"] > 0)).astype(int)
    cg = c.groupby(["team", "date", "gid"], as_index=False)["started_c"].max()
    # all team-dates (including box team rows without player? every game has players)
    cg = cg.sort_values(["team", "date", "gid"])
    cg["center_avail"] = (cg.groupby("team", sort=False)["started_c"].shift(1)
                          .groupby(cg["team"], sort=False).rolling(W_CENTER, min_periods=1).mean()
                          .reset_index(level=0, drop=True).to_numpy(float))
    cg = cg.drop_duplicates(["team", "date"], keep="last")[["team", "date", "center_avail"]]

    t = tg.sort_values(["team", "date", "gid"]).reset_index(drop=True)
    t["allow2pa"] = (t["o_fga"] - t["o_tpa"]).clip(lower=0.0)
    cols = ["blk", "allow2pa", "o_tpa", "o_fga", "o_ast", "o_fgm", "pf", "poss"]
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
        "team": t["team"].to_numpy(),
        "date": t["date"].to_numpy(),
        "d_rim_blk": ratio(s["blk"], s["allow2pa"]),
        "d_3pa_allowed": ratio(s["o_tpa"], s["o_fga"]),
        "d_ast_per_fgm": ratio(s["o_ast"], s["o_fgm"]),
        "d_foul_rate": ratio(s["pf"], s["poss"]),
        "d_pace": np.where(n_g > 0, s["poss"] / np.maximum(n_g, 1.0), np.nan),
        "d_n": n_g,
    })
    sch = sch.merge(cg, on=["team", "date"], how="left")
    # carry forward center availability if missing on that exact team-date
    sch = sch.sort_values(["team", "date"]).reset_index(drop=True)
    sch["d_center_avail"] = sch.groupby("team", sort=False)["center_avail"].ffill()
    return sch[["team", "date"] + D_FEATS + ["d_n"]]


def attach_asof(left, right, left_key, right_key, left_date, right_date, cols, prefix):
    """Attach right columns as of the latest right row with right_date strictly < left_date."""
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


# ---------------------------------------------------------------------------
# Bilinear factorization-machine residual model
# ---------------------------------------------------------------------------
def prep_arrays(df, model=None):
    X = df[P_FEATS].to_numpy(float)
    D = df[D_FEATS].to_numpy(float)
    if model is None:
        medx = np.nanmedian(X, axis=0)
        medx = np.where(np.isfinite(medx), medx, 0.0)
        medd = np.nanmedian(D, axis=0)
        medd = np.where(np.isfinite(medd), medd, 0.0)
        X = np.where(np.isnan(X), medx, X)
        D = np.where(np.isnan(D), medd, D)
        mux, sdx = X.mean(axis=0), X.std(axis=0)
        sdx = np.where(sdx > 0, sdx, 1.0)
        mud, sdd = D.mean(axis=0), D.std(axis=0)
        sdd = np.where(sdd > 0, sdd, 1.0)
        model = {"medx": medx, "medd": medd, "mux": mux, "sdx": sdx, "mud": mud, "sdd": sdd}
    X = np.where(np.isnan(X), model["medx"], X)
    D = np.where(np.isnan(D), model["medd"], D)
    Zx = (X - model["mux"]) / model["sdx"]
    Zd = (D - model["mud"]) / model["sdd"]
    return Zx, Zd, model


def fit_fm(train_df, rank=RANK, lam=LAM, linear_only=False):
    Zx, Zd, scaler = prep_arrays(train_df, None)
    off = logit(train_df["p_market"].to_numpy(float))
    y = train_df["y"].to_numpy(float)
    sign = (1.0 - 2.0 * train_df["pick_under"].to_numpy(float))
    n, kx = Zx.shape
    kd = Zd.shape[1]
    if linear_only:
        n_par = 1 + kx + kd
    else:
        n_par = 1 + kx + kd + rank * (kx + kd)

    def unpack(theta):
        b0 = theta[0]
        a = theta[1:1 + kx]
        c = theta[1 + kx:1 + kx + kd]
        if linear_only:
            return b0, a, c, None, None
        U = theta[1 + kx + kd:1 + kx + kd + rank * kx].reshape(rank, kx)
        V = theta[1 + kx + kd + rank * kx:].reshape(rank, kd)
        return b0, a, c, U, V

    def obj(theta):
        b0, a, c, U, V = unpack(theta)
        shift = a @ Zx.T + c @ Zd.T
        if not linear_only:
            Ux = U @ Zx.T  # rank x n
            Vd = V @ Zd.T
            shift = shift + np.sum(Ux * Vd, axis=0)
        eta = np.clip(off + b0 + sign * shift, -30, 30)
        p = expit(eta)
        ll = -np.mean(y * np.log(np.clip(p, 1e-12, 1.0)) + (1 - y) * np.log(np.clip(1 - p, 1e-12, 1.0)))
        pen = 0.5 * lam / n * float(np.dot(a, a) + np.dot(c, c))
        r = (p - y) / n
        gb0 = float(r.sum())
        ga = (Zx.T @ (r * sign)) + lam / n * a
        gc = (Zd.T @ (r * sign)) + lam / n * c
        if linear_only:
            penw = 0.0
            gU = gV = None
        else:
            penw = 0.5 * lam / n * float(np.sum(U * U) + np.sum(V * V))
            # grad U_r = (V_r . d) x ; grad V_r = (U_r . x) d
            Ux = U @ Zx.T
            Vd = V @ Zd.T
            gU = (Vd * (r * sign)[None, :]) @ Zx + lam / n * U
            gV = (Ux * (r * sign)[None, :]) @ Zd + lam / n * V
            pen += penw
        grad = [gb0, ga, gc] if linear_only else [gb0, ga, gc, gU.ravel(), gV.ravel()]
        return ll + pen, np.concatenate([np.atleast_1d(x) for x in grad])

    res = minimize(obj, np.zeros(n_par), jac=True, method="L-BFGS-B", options={"maxiter": 600})
    b0, a, c, U, V = unpack(res.x)
    return {"scaler": scaler, "b0": float(b0), "a": a, "c": c, "U": U, "V": V,
            "linear_only": linear_only, "rank": 0 if linear_only else rank,
            "converged": bool(res.success), "nir": int(res.nit), "fun": float(res.fun)}


def predict_fm(model, df):
    Zx, Zd, _ = prep_arrays(df, model["scaler"])
    off = logit(df["p_market"].to_numpy(float))
    sign = (1.0 - 2.0 * df["pick_under"].to_numpy(float))
    shift = model["a"] @ Zx.T + model["c"] @ Zd.T
    if not model["linear_only"]:
        shift = shift + np.sum((model["U"] @ Zx.T) * (model["V"] @ Zd.T), axis=0)
    eta = np.clip(off + model["b0"] + sign * shift, -30, 30)
    return expit(eta), shift


def predict_f3(model, df, p_market_side, side_yes):
    Zx, Zd, _ = prep_arrays(df, model["scaler"])
    off = logit(p_market_side)
    sign = np.where(np.asarray(side_yes) == 1, 1.0, -1.0)
    shift = model["a"] @ Zx.T + model["c"] @ Zd.T
    if not model["linear_only"]:
        shift = shift + np.sum((model["U"] @ Zx.T) * (model["V"] @ Zd.T), axis=0)
    eta = np.clip(off + model["b0"] + sign * shift, -30, 30)
    return expit(eta), shift


# ---------------------------------------------------------------------------
# Load panel + features
# ---------------------------------------------------------------------------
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
# F3 (Dec 2026) primary real Kalshi panel
# ---------------------------------------------------------------------------
def build_f3_primary(box):
    series_stat = {
        "KXNBAREB": "reb", "KXNBAREBPROT": "reb", "KXNBAPTS": "pts", "KXNBAPTSPROT": "pts",
        "KXNBA3PT": "tpm", "KXNBA3PTPROT": "tpm", "KXNBAAST": "ast", "KXNBAASTPROT": "ast",
    }
    # box lookup by (date, name_norm, team)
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

    cov = {
        "panel_rows": int(len(panel)),
        "panel_seasons": {str(k): int(v) for k, v in panel["season"].value_counts().sort_index().items()},
        "player_logs_rows": int(len(comb)),
        "player_logs_2026_27_rows": int((comb["date"] >= "2026-10-01").sum()),
        "box_2026_27_games": int(box["gid"].nunique()),
        "box_2026_27_dates": [str(box["date"].min()), str(box["date"].max())],
        "team_game_rows": int(len(tg)),
        "team_scheme_rows": int(len(sch)),
    }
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

    # ---------------- Walk-forward evaluation ----------------
    fm_preds = []
    lin_preds = []
    fold_meta = {}
    models_all = {}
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
            m = fit_fm(tr, rank=RANK, lam=LAM, linear_only=False)
            p, _ = predict_fm(m, te)
            piece = te[["date", "gid", "season", "market", "y", "p_market", "ask", "pick_under"]].copy()
            piece["p_model"] = p
            piece["fold"] = fn
            piece["stat"] = stat
            fm_preds.append(piece)
            ml = fit_fm(tr, rank=RANK, lam=LAM, linear_only=True)
            pl, _ = predict_fm(ml, te)
            piece_l = te[["date", "gid", "season", "market", "y", "p_market", "ask", "pick_under"]].copy()
            piece_l["p_model"] = pl
            piece_l["fold"] = fn
            piece_l["stat"] = stat
            lin_preds.append(piece_l)
            fold_meta[f"{fn}|{stat}"] = {
                "n_train": int(len(tr)), "n_test": int(len(te)),
                "train_date_max": str(tr["date"].max()), "test_date_min": str(te["date"].min()),
                "test_date_max": str(te["date"].max()),
                "gid_overlap": 0, "fm_converged": m["converged"], "fm_fun": m["fun"],
                "fm_b0": m["b0"], "linear_converged": ml["converged"],
            }
            log(f"{fn} {stat}: train={len(tr)} test={len(te)} fm_conv={m['converged']} "
                f"brier_mkt={np.mean((te['p_market']-te['y'])**2):.6f} "
                f"brier_fm={np.mean((p-te['y'])**2):.6f}")
    fmp = pd.concat(fm_preds, ignore_index=True)
    linp = pd.concat(lin_preds, ignore_index=True)

    def ll(p, y):
        p = np.clip(np.asarray(p, float), 1e-9, 1 - 1e-9)
        y = np.asarray(y, float)
        return -(y * np.log(p) + (1 - y) * np.log(1 - p))

    groups = list(STATS) + ["POOLED"]
    metric_rows = []
    contrasts = []
    seed_i = 0
    for fold in FOLDS:
        fn = fold["name"]
        for g in groups:
            f = fmp[fmp["fold"] == fn]
            if g != "POOLED":
                f = f[f["stat"] == g]
            y = f["y"].to_numpy(float)
            pm = f["p_market"].to_numpy(float)
            pf_ = f["p_model"].to_numpy(float)
            gid = f["gid"].to_numpy()
            dt = f["date"].to_numpy()
            b_m = float(np.mean((pm - y) ** 2))
            b_f = float(np.mean((pf_ - y) ** 2))
            l_m = float(ll(pm, y).mean())
            l_f = float(ll(pf_, y).mean())
            metric_rows.append({"fold": fn, "group": g, "n": int(len(y)),
                                "brier_market": b_m, "brier_fm": b_f,
                                "log_loss_market": l_m, "log_loss_fm": l_f})
            for metric, va, vb in [("brier", (pf_ - y) ** 2, (pm - y) ** 2),
                                   ("log_loss", ll(pf_, y), ll(pm, y))]:
                for cl, ids in [("gid", gid), ("date", dt)]:
                    seed_i += 1
                    r = boot_mean_diff_cluster(va - vb, ids, SEED + seed_i)
                    contrasts.append({"fold": fn, "group": g, "contrast": "fm_minus_market",
                                      "metric": metric, "cluster": cl, **r})

    # linear sensitivity (not in gate family)
    lin_contrasts = []
    seed_i = 0
    for fold in FOLDS:
        fn = fold["name"]
        f = linp[linp["fold"] == fn]
        y = f["y"].to_numpy(float)
        pm = f["p_market"].to_numpy(float)
        pl = f["p_model"].to_numpy(float)
        for metric, va, vb in [("brier", (pl - y) ** 2, (pm - y) ** 2),
                               ("log_loss", ll(pl, y), ll(pm, y))]:
            for cl, ids in [("gid", f["gid"].to_numpy()), ("date", f["date"].to_numpy())]:
                seed_i += 1
                lin_contrasts.append({"fold": fn, "group": "POOLED", "contrast": "linear_minus_market",
                                      "metric": metric, "cluster": cl,
                                      **boot_mean_diff_cluster(va - vb, ids, SEED + 50000 + seed_i)})

    # ---------------- Historical proxy-ask ROI (sportsbook ask + exact Kalshi fee) ----------------
    hist_roi = []
    for fold in FOLDS:
        fn = fold["name"]
        for g in ["POOLED"] + list(STATS):
            f = fmp[fmp["fold"] == fn]
            if g != "POOLED":
                f = f[f["stat"] == g]
            ask = f["ask"].to_numpy(float)
            valid = np.isfinite(ask) & (ask > 0) & (ask < 1)
            cost = np.where(valid, ask, 0.5) + np.where(valid, kalshi_fee(np.where(valid, ask, 0.5)), 0.0)
            for sname, pv in [("fm", f["p_model"].to_numpy(float)),
                              ("market", f["p_market"].to_numpy(float))]:
                trade = valid & np.isfinite(pv) & (pv > cost)
                d = boot_roi_cluster(f["y"].to_numpy(float), cost, trade,
                                     f["date"].astype(str).to_numpy(), SEED + 70000 + len(hist_roi))
                gd = boot_roi_cluster(f["y"].to_numpy(float), cost, trade,
                                      f["gid"].astype(str).to_numpy(), SEED + 80000 + len(hist_roi))
                hist_roi.append({
                    "fold": fn, "group": g, "strategy": sname,
                    "n_valid_ask": int(valid.sum()), "n_selected": int(trade.sum()),
                    "roi_post_fee": d["roi"], "roi_ci_date": d["ci95"],
                    "roi_ci_gid": gd["ci95"], "p_le0_date": d["p_le0"], "p_le0_gid": gd["p_le0"],
                })

    # ---------------- Frozen evaluator + blind recompute (compact, delete raw dumps) ----------------
    frozen_summary = {}
    for fold in FOLDS:
        fn = fold["name"]
        f = fmp[fmp["fold"] == fn][["date", "gid", "y", "p_market", "p_model"]].copy()
        f = f.rename(columns={"y": "outcome"})
        f["split"] = "test"
        pred_path = WORK / f"{STEM}_{fn}_preds.csv"
        f.to_csv(pred_path, index=False, float_format="%.8f")
        claim = {"n": int(len(f)), "hit_rate": float(f["outcome"].mean()),
                 "brier": float(np.mean((f["p_model"] - f["outcome"]) ** 2)),
                 "log_loss": float(ll(f["p_model"], f["outcome"]).mean())}
        claim_path = WORK / f"{STEM}_{fn}_claim.json"
        claim_path.write_text(json.dumps(claim, indent=2))
        out_eval = WORK / f"{STEM}_{fn}_frozen_eval.json"
        pe = subprocess.run([sys.executable, str(HERE / "frozen_evaluator.py"), "eval",
                             "--preds", str(pred_path), "--study-id", STUDY,
                             "--variant-id", f"{fn}_fm_rank2", "--family", "FBQ",
                             "--status", "discard", "--stake", "dollar", "--bootstrap", "1000",
                             "--no-log", "--out", str(out_eval)],
                            cwd=HERE, capture_output=True, text=True)
        out_blind = WORK / f"{STEM}_{fn}_blind.json"
        pb = subprocess.run([sys.executable, str(HERE / "blind_recompute.py"), "--preds", str(pred_path),
                             "--claimed", str(claim_path), "--tol", "0.005", "--min-n", "50",
                             "--stake", "dollar", "--json"], cwd=HERE, capture_output=True, text=True)
        try:
            blind_json = json.loads(pb.stdout)
        except Exception:
            blind_json = {"raw_stdout": pb.stdout[:1000], "raw_stderr": pb.stderr[:500], "rc": pb.returncode}
        out_blind.write_text(json.dumps(json_clean(blind_json), indent=2))
        try:
            pred_path.unlink()
        except Exception:
            pass
        frozen_summary[fn] = {
            "frozen_eval_rc": pe.returncode, "blind_rc": pb.returncode,
            "blind_result": blind_json.get("result"), "blind_blocks": blind_json.get("blocks"),
            "eval_json": f"fbq365_work/{out_eval.name}",
            "blind_json": f"fbq365_work/{out_blind.name}",
        }
        log(f"{fn}: frozen rc={pe.returncode} blind rc={pb.returncode} result={blind_json.get('result')}")

    # ---------------- Zero-refit models on all 3 seasons for F3 ----------------
    log("fitting zero-refit FM on all 3 seasons for F3")
    f3_models = {}
    for stat in STATS:
        tr = pf[pf["market"] == stat].copy()
        f3_models[stat] = fit_fm(tr, rank=RANK, lam=LAM, linear_only=False)

    log("building F3 Dec-2026 panels")
    f3_primary, n_raw = build_f3_primary(box)
    f3_primary = attach_asof(f3_primary, prof, "pid", "pid", "date", "date", P_FEATS + ["prof_n", "p_min"], "")
    f3_primary = attach_asof(f3_primary, sch, "opp", "team", "date", "date", D_FEATS + ["d_n"], "")
    for c in P_FEATS + D_FEATS:
        f3_primary[c] = pd.to_numeric(f3_primary[c], errors="coerce")

    f3_res = {"n_raw_unique_legs": int(n_raw), "n_settled_liquid_dedup": int(len(f3_primary))}
    f3_tests = []
    if len(f3_primary):
        # require profile info? predict with median imputation regardless, report coverage
        f3_primary["ask_fee"] = kalshi_fee(f3_primary["ask"].to_numpy(float))
        f3_primary["cost"] = f3_primary["ask"].to_numpy(float) + f3_primary["ask_fee"].to_numpy(float)
        pmod = np.full(len(f3_primary), np.nan)
        for stat in STATS:
            m = (f3_primary["stat"] == stat).to_numpy()
            if m.sum() == 0:
                continue
            sub = f3_primary.loc[m].copy()
            p, _ = predict_f3(f3_models[stat], sub, sub["mid"].to_numpy(float),
                              sub["side_yes"].to_numpy(int))
            pmod[m] = p
        f3_primary["p_model"] = np.clip(pmod, 1e-6, 1 - 1e-6)
        f3_primary["trade"] = f3_primary["p_model"].to_numpy(float) > f3_primary["cost"].to_numpy(float)
        y = f3_primary["y"].to_numpy(float)
        ask = f3_primary["ask"].to_numpy(float)
        cost = f3_primary["cost"].to_numpy(float)
        trade = f3_primary["trade"].to_numpy(bool)
        rd = boot_roi_cluster(y, cost, trade, f3_primary["date"].astype(str).to_numpy(), SEED + 9001)
        rg = boot_roi_cluster(y, cost, trade, f3_primary["gid"].astype(str).to_numpy(), SEED + 9002)
        all_mask = np.ones(len(f3_primary), bool)
        ad = boot_roi_cluster(y, cost, all_mask, f3_primary["date"].astype(str).to_numpy(), SEED + 9003)
        ag = boot_roi_cluster(y, cost, all_mask, f3_primary["gid"].astype(str).to_numpy(), SEED + 9004)
        pmod = f3_primary["p_model"].to_numpy(float)
        f3_res.update({
            "n_by_stat": {str(k): int(v) for k, v in f3_primary["stat"].value_counts().items()},
            "n_by_date": {str(k): int(v) for k, v in f3_primary["date"].value_counts().sort_index().items()},
            "profile_nonnull_rate": {c: float(f3_primary[c].notna().mean()) for c in P_FEATS + D_FEATS},
            "mean_ask": float(ask.mean()), "hit_rate": float(y.mean()),
            "brier_model": float(np.mean((pmod - y) ** 2)),
            "brier_market": float(np.mean((ask - y) ** 2)),
            "log_loss_model": float(ll(pmod, y).mean()),
            "log_loss_market": float(ll(ask, y).mean()),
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
                "p_le0_date": ad["p_le0"], "p_le0_gid": ag["p_le0"],
                "n": int(len(f3_primary)),
            },
        })
        f3_tests.append(("F3|primary|roi_date", rd["p_le0"]))
        f3_tests.append(("F3|primary|roi_gid", rg["p_le0"]))
        log(f"F3 primary n={len(f3_primary)} selected={int(trade.sum())} roi={rd['roi']}")
    else:
        f3_res.update({"n_model_selected": 0, "model_selected_roi": {}, "all_liquid_roi": {}})

    # supplemental F3 panel
    log("building supplemental F3 forward panel")
    supp = {}
    try:
        f3s = build_f3_supplemental(box)
        f3s = attach_asof(f3s, prof, "pid", "pid", "date", "date", P_FEATS + ["prof_n", "p_min"], "")
        f3s = attach_asof(f3s, sch, "opp", "team", "date", "date", D_FEATS + ["d_n"], "")
        for c in P_FEATS + D_FEATS:
            f3s[c] = pd.to_numeric(f3s[c], errors="coerce")
        if len(f3s):
            pmod = np.full(len(f3s), np.nan)
            for stat in STATS:
                m = (f3s["stat"] == stat).to_numpy()
                if m.sum() == 0:
                    continue
                sub = f3s.loc[m].copy()
                p, _ = predict_f3(f3_models[stat], sub, sub["ask"].to_numpy(float),
                                  sub["side_yes"].to_numpy(int))
                pmod[m] = p
            f3s["p_model"] = np.clip(pmod, 1e-6, 1 - 1e-6)
            fee = kalshi_fee(f3s["ask"].to_numpy(float))
            cost = f3s["ask"].to_numpy(float) + fee
            trade = f3s["p_model"].to_numpy(float) > cost
            y = f3s["y"].to_numpy(float)
            ask = np.clip(f3s["ask"].to_numpy(float), 1e-6, 1 - 1e-6)
            rd = boot_roi_cluster(y, cost, trade, f3s["date"].astype(str).to_numpy(), SEED + 9101)
            rg = boot_roi_cluster(y, cost, trade, f3s["gid"].astype(str).to_numpy(), SEED + 9102)
            supp = {
                "note": "fs_parlay_forward_legs.parquet NBA Dec-2026 kalshi_ask (ask==fair, no bid/ask spread, "
                        "DNP excluded where box matched); supplemental only, not the strict gate.",
                "n": int(len(f3s)), "n_traded": int(trade.sum()),
                "n_by_date": {str(k): int(v) for k, v in f3s["date"].value_counts().sort_index().items()},
                "brier_model": float(np.mean((f3s["p_model"] - y) ** 2)),
                "brier_market": float(np.mean((ask - y) ** 2)),
                "log_loss_model": float(ll(f3s["p_model"], y).mean()),
                "log_loss_market": float(ll(ask, y).mean()),
                "roi_model_selected": rd["roi"], "roi_ci_date": rd["ci95"], "roi_ci_gid": rg["ci95"],
                "p_le0_date": rd["p_le0"], "p_le0_gid": rg["p_le0"],
                "hit_rate": float(y.mean()), "mean_ask": float(ask.mean()),
            }
            f3_tests.append(("F3|supplemental|roi_date", rd["p_le0"]))
            f3_tests.append(("F3|supplemental|roi_gid", rg["p_le0"]))
            log(f"F3 supplemental n={len(f3s)} traded={int(trade.sum())} roi={rd['roi']}")
        else:
            supp = {"n": 0, "note": "no box-matched forward legs"}
    except Exception as e:
        supp = {"error": str(e)}
    f3_res["supplemental"] = supp
    f3_res["excluded_dates"] = list(BAD_MMDD)

    # ---------------- Multiplicity over pre-registered gate tests ----------------
    fam = []
    for c in contrasts:
        fam.append(("contrast", c["fold"], c["group"], c["contrast"], c["metric"], c["cluster"],
                    c["p_two_sided"]))
    for lab, p in f3_tests:
        fam.append(("f3_roi", lab, "F3", "fm_selected", "roi", lab.split("|")[-1], p))
    pvals = [x[6] for x in fam]
    qbh, pholm = bh_holm(pvals)
    for idx, x in enumerate(fam):
        key = x[:6]
        for c in contrasts:
            if ("contrast", c["fold"], c["group"], c["contrast"], c["metric"], c["cluster"]) == key:
                c["bh_q"] = float(qbh[idx])
                c["holm_p"] = float(pholm[idx])
                c["family_size"] = len(fam)
    f3_mult = {}
    for idx, x in enumerate(fam):
        if x[0] == "f3_roi":
            f3_mult[x[1]] = {"bh_q": float(qbh[idx]), "holm_p": float(pholm[idx]), "p": safe(x[6])}
    f3_res["multiplicity"] = {"family_size": len(fam), "f3_tests": f3_mult}

    # ---------------- Verdicts ----------------
    def cmp_of(fold, metric, cl, grp="POOLED"):
        for c in contrasts:
            if c["fold"] == fold and c["metric"] == metric and c["cluster"] == cl and c["group"] == grp:
                return c
        return None

    deploy_checks = {}
    for fold in FOLDS:
        fn = fold["name"]
        rows = {}
        for metric in ("brier", "log_loss"):
            for cl in ("gid", "date"):
                r = cmp_of(fn, metric, cl)
                ok = bool(r and r["estimate"] is not None and r["estimate"] < 0 and
                          r["ci95"][1] is not None and r["ci95"][1] < 0 and
                          (r.get("bh_q") is not None and r["bh_q"] <= 0.05))
                rows[f"{metric}|{cl}"] = {"estimate": r["estimate"] if r else None,
                                          "ci95": r["ci95"] if r else None,
                                          "p_two_sided": r["p_two_sided"] if r else None,
                                          "bh_q": r.get("bh_q") if r else None, "ok": ok}
        deploy_checks[fn] = {"all_ok": all(v["ok"] for v in rows.values()), "rows": rows}
    deployable = all(deploy_checks[fn]["all_ok"] for fn in deploy_checks)

    f3_roi_pos = bool(f3_res.get("model_selected_roi", {}).get("roi") is not None and
                      f3_res["model_selected_roi"]["roi"] > 0)
    edge = bool(deployable and f3_roi_pos)
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable else "NO EDGE")

    # per-stat summary
    per_stat = {}
    for g in STATS:
        per_stat[g] = {}
        for fold in FOLDS:
            fn = fold["name"]
            per_stat[g][fn] = {
                "brier_fm_minus_market_gid": cmp_of(fn, "brier", "gid", g),
                "brier_fm_minus_market_date": cmp_of(fn, "brier", "date", g),
                "logloss_fm_minus_market_gid": cmp_of(fn, "log_loss", "gid", g),
                "logloss_fm_minus_market_date": cmp_of(fn, "log_loss", "date", g),
            }

    result = {
        "study_id": STUDY,
        "harness_version": "frozen_evaluator/1.0.0",
        "verdict": verdict,
        "gates": {
            "EDGE": {"deployable_all_ok": deployable, "f3_real_kalshi_roi_positive": f3_roi_pos},
            "DEPLOYABLE_FIX": deploy_checks,
        },
        "config": {
            "folds": FOLDS, "stats": list(STATS), "B": B, "seed": SEED,
            "player_profile_dims": P_FEATS, "defensive_scheme_dims": D_FEATS,
            "player_window_games": W_PLAYER, "team_window_games": W_TEAM,
            "center_window_games": W_CENTER, "rank": RANK, "l2_lambda": LAM,
            "orientation": "eta_side = logit(p_market_side) + b0 + sign_side * (linear + bilinear) with sign=+1 over/YES, -1 under/NO",
            "market_reference": "fbq206_matchup_panel p_market = no-vig oriented side probability (closing market B1)",
            "historical_ask_source": "fbq206_matchup_panel ask = sportsbook best-price implied probability (proxy, not executable Kalshi ask)",
            "f3_primary_source": "data/real_kalshi_combos.jsonl Dec-2026 NBA single-stat legs, settled from data/raw/nba_box, DNP excluded, live excluded, ask-bid<=0.05, dedup by ticker",
            "f3_fee": "ceil(0.07 * ask * (1-ask) * 100)/100",
            "f3_supplemental_source": "fs_parlay_forward_legs.parquet NBA 2026-27-Dec kalshi_ask (ask==fair, no spread column)",
            "excluded_dates": list(BAD_MMDD),
        },
        "coverage": cov,
        "fold_meta": fold_meta,
        "metrics": metric_rows,
        "comparisons": contrasts,
        "linear_sensitivity_comparisons": lin_contrasts,
        "historical_proxy_roi": hist_roi,
        "f3_dec2026_real_kalshi": f3_res,
        "per_stat_summary": per_stat,
        "frozen_evaluator": frozen_summary,
        "models_all_seasons": {
            stat: {"b0": m["b0"], "converged": m["converged"], "rank": m["rank"]}
            for stat, m in f3_models.items()
        },
    }
    OUT_JSON.write_text(json.dumps(json_clean(result), indent=1, allow_nan=False) + "\n")
    log(f"verdict={verdict} deployable={deployable} f3_roi_pos={f3_roi_pos}")
    print(json.dumps(json_clean({
        "verdict": verdict,
        "deployable_checks": {k: v["all_ok"] for k, v in deploy_checks.items()},
        "f3_primary_n": f3_res.get("n_settled_liquid_dedup"),
        "f3_selected": f3_res.get("n_model_selected"),
        "f3_roi": f3_res.get("model_selected_roi", {}).get("roi"),
    }), indent=1))


if __name__ == "__main__":
    main()
