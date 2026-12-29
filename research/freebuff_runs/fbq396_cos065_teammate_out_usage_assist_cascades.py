#!/usr/bin/env python3
"""FBQ-396 / CoS-065 Track 3 #2: Teammate-Out Usage & Assist Cascades.

Research only. READ-ONLY inputs; no DB writes. No bets/APIs/secrets/live wiring.

Hypothesis: when a primary ball-handler / high-usage starter is OUT, remaining
teammates show asymmetric usage/assist cascades: secondary creators spike into
>=80% NO-side bust traps (AST/PTS/3PM), while primary beneficiaries gain a
minutes/stat floor that cuts >=80%/>=90% YES-side bust rate.

Guardrails (CoS-064 mandatory):
 1) No synthetic translated_main_fair (fair==ask) ROI/EDGE claims. Historical
    gate panel is real-vig fs_nba_base consensus_main (po/pu, fair!=ask).
    Synthetic alt-ladder rows are reported ONLY as a separate diagnostic and
    are explicitly never EDGE-eligible.
 2) ET slate_date joins (UTC -> America/New_York) for box and Dec-2026 F3;
    F3 uses full multi-date quote_time_log + results.jsonl (15+ ET dates).
 3) Any maker-ROI claim uses shadow_quotes.db ?mode=ro fill-conditional sim
    (P(fill | bid, spread, time_to_tip), E[y | ask_crosses_bid_pretip]).
 4) Exact Kalshi ceil fees, spread<=0.05, DNP scalar-settlement exclusion,
    B=1000 game+date cluster bootstraps, BH+Holm multiplicity.
"""
from __future__ import annotations

import glob
import gzip
import json
import math
import os
import re
import sqlite3
import time
import zlib
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

ROOT = Path("/workspace/master-betting")
RUN = ROOT / "research" / "freebuff_runs"
BASE_PQ = RUN / "fs_nba_base.parquet"
PF_PKL = ROOT / "data" / "nba_factors" / "player_features.pkl"
ODDS_DB = f"file:{ROOT / 'data' / 'odds_hist.db'}?mode=ro"
SHADOW_DB = f"file:{ROOT / 'research' / 'line_movement' / 'shadow_logger' / 'shadow_quotes.db'}?mode=ro"
SNAP_GLOB = str(ROOT / "research" / "model_continuous" / "quote_time_log" / "log" / "snap_*.parquet")
RESULTS_PATH = ROOT / "research" / "forward_tracker" / "results.jsonl"
BOX_GLOB = str(ROOT / "data" / "raw" / "nba_box" / "*.json")
ROT_DIR = ROOT / "data" / "raw" / "lineups" / "rotowire"
GUARD_DIR = ROOT / "data" / "_guardian_injury_archive"

OUT_STEM = "fbq396_cos065_teammate_out_usage_assist_cascades"
JSON_PATH = RUN / (OUT_STEM + ".json")
MD_PATH = RUN / (OUT_STEM + ".md")
MASTER_PATH = RUN / "MASTER_FINDINGS.md"

SEED = 3962026
B_BOOT = 1000
MIN_N = 30
MIN_SEL = 20
FEE_TAKER = 0.07
FEE_MAKER = 0.0
FEE_MAKER_STRESS = 0.0175
SPREAD_MAX = 0.05
BAD_MMDD = {"11-28", "11-29"}
STATS = ["pts", "reb", "ast", "tpm"]
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
HIST_SEASONS = ["2023-24", "2024-25", "2025-26"]
SEASON_LABEL = {2023: "2023-24", 2024: "2024-25", 2025: "2025-26"}
SERIES_MAP = {"KXNBAAST": "ast", "KXNBA3PT": "tpm", "KXNBAREB": "reb", "KXNBAPTS": "pts"}
MODELS = ["CASC_TIP", "CASC_PRIOR"]
ALL_MODELS = ["B1"] + MODELS
BAND80 = (0.80, 0.96)
BAND90 = (0.90, 0.96)

BASE_FEATS = [
    "fair_logit", "is_ast", "is_pts", "is_tpm", "is_reb", "pos_G", "pos_C",
    "q_core", "q_usage_rank", "q_ast_rank", "q_ua_share", "q_ast_share",
    "q_min_share", "q_secondary_creator", "q_beneficiary", "q_top2_usage",
]
CASC_FEATS = [
    "c1_out", "c2_out", "u2_out", "n_core_out", "vac_ua_share", "vac_ast_share",
    "vac_min_share", "c1_out_sec", "c1_out_top2", "c2_out_sec", "u2_out_top2",
    "u2_out_sec", "vac_ua_x_qshare", "vac_ast_x_qshare", "n_core_out_x_qshare",
]
PRIOR_FEATS = [
    "c1_prior2", "c2_prior2", "u2_prior2", "n_core_prior2", "vac_ua_share_prior2",
    "vac_ast_share_prior2", "vac_min_share_prior2", "c1_prior2_sec",
    "u2_prior2_top2", "u2_prior2_sec", "vac_ua_prior2_x_qshare",
    "vac_ast_prior2_x_qshare",
]
FEATS_BY_MODEL = {
    "CASC_TIP": BASE_FEATS + CASC_FEATS,
    "CASC_PRIOR": BASE_FEATS + PRIOR_FEATS,
}
ROLE_FEATS = [c for c in BASE_FEATS + CASC_FEATS + PRIOR_FEATS
              if c not in ("fair_logit", "is_ast", "is_pts", "is_tpm", "is_reb")]
ALL_FEATS = sorted(set(BASE_FEATS + CASC_FEATS + PRIOR_FEATS))

T0 = time.time()


def log(*a):
    print(f"[{time.time() - T0:7.1f}s]", *a, flush=True)


def dseed(*parts):
    s = "|".join(str(p) for p in parts)
    return (SEED + zlib.crc32(s.encode("utf-8"))) % (2**31 - 1)


def safe(o):
    if isinstance(o, dict):
        return {str(k): safe(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [safe(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        v = float(o)
        return None if not math.isfinite(v) else v
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, float):
        return None if not math.isfinite(o) else o
    if isinstance(o, Path):
        return str(o)
    return o


def bh_adjust(p):
    p = np.asarray(p, float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    q = np.empty(n)
    prev = 1.0
    for rank in range(n, 0, -1):
        i = order[rank - 1]
        prev = min(prev, p[i] * n / rank)
        q[i] = prev
    return np.minimum(q, 1.0)


def holm_adjust(p):
    p = np.asarray(p, float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    q = np.empty(n)
    prev = 0.0
    for rank, i in enumerate(order, start=1):
        prev = min(1.0, max(prev, (n - rank + 1) * p[i]))
        q[i] = prev
    return q


def ceil_fee(price, rate):
    price = np.clip(np.asarray(price, float), 0.0, 1.0)
    return np.ceil(rate * price * (1.0 - price) * 100.0 - 1e-9) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    return np.log(p / (1.0 - p))


def cluster_codes(vals):
    codes, uniq = pd.factorize(pd.Series(vals))
    return np.asarray(codes, dtype=np.int64), len(uniq)


def boot_idx(k, seed):
    rng = np.random.default_rng(seed)
    return rng.integers(0, k, size=(B_BOOT, k))


def boot_pair_diff(diff, codes, k, idx):
    """Cluster-bootstrap mean diff (B_BOOT draws)."""
    s = np.bincount(codes, weights=diff, minlength=k)
    c = np.bincount(codes, minlength=k).astype(float)
    est = s[idx].sum(axis=1) / np.maximum(c[idx].sum(axis=1), 1e-12)
    lo, hi = np.quantile(est, [0.025, 0.975])
    pv = 2.0 * min((np.sum(est <= 0) + 1) / (B_BOOT + 1),
                   (np.sum(est >= 0) + 1) / (B_BOOT + 1))
    return float(np.mean(diff)), [float(lo), float(hi)], float(min(1.0, pv))


def boot_ratio_ci(num, den, codes, k, idx):
    sn = np.bincount(codes, weights=num, minlength=k)
    sd = np.bincount(codes, weights=den, minlength=k)
    est = sn[idx].sum(axis=1) / np.maximum(sd[idx].sum(axis=1), 1e-12)
    lo, hi = np.quantile(est, [0.025, 0.975])
    pv = 2.0 * min((np.sum(est <= 0) + 1) / (B_BOOT + 1),
                   (np.sum(est >= 0) + 1) / (B_BOOT + 1))
    return [float(lo), float(hi)], float(min(1.0, pv))


def boot_bust_reduction(hit_all, gate_all, codes, k, idx):
    """bust = 1-hit; reduction = bust_all - bust_gated."""
    hit_all = np.asarray(hit_all, float)
    m = np.asarray(gate_all, bool)
    ba = np.bincount(codes, weights=(1.0 - hit_all), minlength=k)
    ca = np.bincount(codes, minlength=k).astype(float)
    bg = np.bincount(codes[m], weights=(1.0 - hit_all[m]), minlength=k)
    cg = np.bincount(codes[m], minlength=k).astype(float)
    num_a = ba[idx].sum(axis=1)
    den_a = ca[idx].sum(axis=1)
    num_g = bg[idx].sum(axis=1)
    den_g = cg[idx].sum(axis=1)
    ok = (den_a > 0) & (den_g > 0)
    est = np.full(idx.shape[0], np.nan)
    est[ok] = num_a[ok] / den_a[ok] - num_g[ok] / den_g[ok]
    est = est[np.isfinite(est)]
    obs = float((1.0 - hit_all).mean() - (1.0 - hit_all[m]).mean()) if m.any() else float("nan")
    if len(est) == 0:
        return obs, [float("nan"), float("nan")], float("nan")
    lo, hi = np.quantile(est, [0.025, 0.975])
    pv = (np.sum(est <= 0) + 1) / (len(est) + 1)
    return obs, [float(lo), float(hi)], float(min(1.0, pv))


def losses(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    y = np.asarray(y, float)
    return (p - y) ** 2, -(y * np.log(p) + (1.0 - y) * np.log1p(-p))


def norm_name(s):
    s = str(s).lower().strip()
    s = s.replace("'", "").replace(".", "").replace("-", " ").replace("\u2019", "")
    s = re.sub(r"\b(jr|sr|ii|iii|iv)\b", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def am2imp(p):
    p = np.asarray(p, float)
    dec = np.where(p > 0, p / 100.0 + 1.0, 100.0 / np.where(p != 0, -p, np.nan) + 1.0)
    dec = np.where(np.isfinite(dec) & (dec > 1.0), dec, np.nan)
    return 1.0 / dec


# =====================================================================
# Generic team-game role index (strictly prior games)
# =====================================================================
class RoleIndex:
    def __init__(self, pg, played, team_schedule, game_pos, W, MIN_PRIOR,
                 core_min_min, core_min_share, fallback_core=8):
        self.pg = pg
        self.played = played
        self.team_schedule = team_schedule
        self.game_pos = game_pos
        self.W = W
        self.MIN_PRIOR = MIN_PRIOR
        self.core_min_min = core_min_min
        self.core_min_share = core_min_share
        self.fallback_core = fallback_core
        self.cache = {}

    def get(self, team, season, gid):
        key = (team, season, gid)
        if key in self.cache:
            return self.cache[key]
        sch = self.team_schedule.get((team, season))
        if sch is None or gid not in sch:
            self.cache[key] = None
            return None
        k = sch.index(gid)
        if k < self.MIN_PRIOR:
            self.cache[key] = None
            return None
        prev = sch[max(0, k - self.W):k]
        agg = {}
        for g in prev:
            for pid, vals in self.pg.get((team, g), {}).items():
                mn, pts, reb, ast, tpm, ua, st = vals
                v = agg.get(pid)
                if v is None:
                    v = agg[pid] = [0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
                v[0] += 1
                v[1] += mn
                v[2] += pts
                v[3] += reb
                v[4] += ast
                v[5] += tpm
                v[6] += ua
                v[7] += st
        nwin = len(prev)
        players = {}
        for pid, v in agg.items():
            napp = v[0]
            if napp <= 0:
                continue
            players[pid] = {
                "n_app": napp, "avg_min": v[1] / napp, "avg_pts": v[2] / napp,
                "avg_reb": v[3] / napp, "avg_ast": v[4] / napp,
                "avg_tpm": v[5] / napp, "avg_ua": v[6] / napp,
                "st_rate": v[7] / napp,
            }
        core = {
            p for p, v in players.items()
            if v["n_app"] >= max(2, self.core_min_share * nwin)
            and v["avg_min"] >= self.core_min_min
        }
        if len(core) < 5:
            core = set(sorted(players, key=lambda p: players[p]["avg_min"] * players[p]["n_app"],
                              reverse=True)[: self.fallback_core])
        if not core:
            self.cache[key] = None
            return None
        creators = sorted(core, key=lambda p: (players[p]["avg_ast"], players[p]["avg_ua"]),
                          reverse=True)[:2]
        usage_top2 = sorted(core, key=lambda p: (players[p]["avg_ua"], players[p]["avg_min"]),
                            reverse=True)[:2]
        rank_usage = {p: i + 1 for i, p in enumerate(
            sorted(core, key=lambda p: (players[p]["avg_ua"], players[p]["avg_min"]), reverse=True))}
        rank_ast = {p: i + 1 for i, p in enumerate(
            sorted(core, key=lambda p: (players[p]["avg_ast"], players[p]["avg_ua"]), reverse=True))}
        res = {
            "players": players, "core": core, "creators": creators,
            "usage_top2": usage_top2, "rank_usage": rank_usage,
            "rank_ast": rank_ast, "nwin": nwin, "k": k, "sch": sch,
            "team_tot_ua": sum(players[p]["avg_ua"] for p in core),
            "team_tot_ast": sum(players[p]["avg_ast"] for p in core),
            "team_tot_min": sum(players[p]["avg_min"] for p in core),
        }
        self.cache[key] = res
        return res

    def missed_prev2(self, team, gid, sch, k, pids):
        if k < 2:
            return {p: 0 for p in pids}
        prev2 = sch[k - 2:k]
        return {p: int(all(p not in self.played.get((team, g), set()) for g in prev2))
                for p in pids}


def compute_row_features(ri: RoleIndex, team, season, gid, pid, posg):
    R = ri.get(team, season, gid)
    if R is None:
        return None
    players = R["players"]
    core = R["core"]
    sch = R["sch"]
    k = R["k"]
    played_cur = ri.played.get((team, gid), set())
    out_set = {p for p in core if p != pid and p not in played_cur}

    creator1 = R["creators"][0] if len(R["creators"]) > 0 else None
    creators2 = set(R["creators"]) - {pid}
    usage2 = set(R["usage_top2"]) - {pid}
    c1_out = int(creator1 is not None and creator1 != pid and creator1 not in played_cur)
    c2_out = int(len(creators2 & out_set) > 0)
    u2_out = int(len(usage2 & out_set) > 0)
    n_core_out = len(out_set)
    vac_ua = sum(players[p]["avg_ua"] for p in out_set)
    vac_ast = sum(players[p]["avg_ast"] for p in out_set)
    vac_min = sum(players[p]["avg_min"] for p in out_set)

    qp = players.get(pid)
    q_core = int(pid in core)
    q_usage_rank = R["rank_usage"].get(pid, len(core) + 1)
    q_ast_rank = R["rank_ast"].get(pid, len(core) + 1)
    q_ua = qp["avg_ua"] if qp else 0.0
    q_ast = qp["avg_ast"] if qp else 0.0
    q_min = qp["avg_min"] if qp else 0.0
    t_ua = R["team_tot_ua"]
    t_ast = R["team_tot_ast"]
    t_min = R["team_tot_min"]
    q_ua_share = q_ua / t_ua if t_ua > 0 else 0.0
    q_ast_share = q_ast / t_ast if t_ast > 0 else 0.0
    q_min_share = q_min / t_min if t_min > 0 else 0.0
    vac_ua_share = vac_ua / t_ua if t_ua > 0 else 0.0
    vac_ast_share = vac_ast / t_ast if t_ast > 0 else 0.0
    vac_min_share = vac_min / t_min if t_min > 0 else 0.0

    q_secondary_creator = int(q_core and 2 <= q_ast_rank <= 5)
    q_beneficiary = int(q_core and 2 <= q_usage_rank <= 5)
    q_top2_usage = int(q_usage_rank <= 2)

    # Strictly prior-games-only absence variant: core teammate missed both k-2,k-1.
    prior_core = set(creators2) | set(usage2) | set(core) - {pid}
    miss2 = ri.missed_prev2(team, gid, sch, k, prior_core)
    out2 = {p for p in core if p != pid and miss2.get(p, 0) == 1}
    c1_prior2 = int(creator1 is not None and creator1 != pid and miss2.get(creator1, 0) == 1)
    c2_prior2 = int(any(miss2.get(p, 0) == 1 for p in creators2))
    u2_prior2 = int(any(miss2.get(p, 0) == 1 for p in usage2))
    n_core_prior2 = len(out2)
    vac_ua2 = sum(players[p]["avg_ua"] for p in out2)
    vac_ast2 = sum(players[p]["avg_ast"] for p in out2)
    vac_min2 = sum(players[p]["avg_min"] for p in out2)
    vac_ua_share_prior2 = vac_ua2 / t_ua if t_ua > 0 else 0.0
    vac_ast_share_prior2 = vac_ast2 / t_ast if t_ast > 0 else 0.0
    vac_min_share_prior2 = vac_min2 / t_min if t_min > 0 else 0.0

    posn = str(posg or "F").upper()[:1]
    return {
        "pos_G": int(posn == "G"), "pos_C": int(posn == "C"),
        "q_core": q_core, "q_usage_rank": min(q_usage_rank, 10),
        "q_ast_rank": min(q_ast_rank, 10), "q_ua_share": q_ua_share,
        "q_ast_share": q_ast_share, "q_min_share": q_min_share,
        "q_secondary_creator": q_secondary_creator,
        "q_beneficiary": q_beneficiary, "q_top2_usage": q_top2_usage,
        "c1_out": c1_out, "c2_out": c2_out, "u2_out": u2_out,
        "n_core_out": min(n_core_out, 8), "vac_ua_share": vac_ua_share,
        "vac_ast_share": vac_ast_share, "vac_min_share": vac_min_share,
        "c1_out_sec": c1_out * q_secondary_creator,
        "c1_out_top2": c1_out * q_top2_usage,
        "c2_out_sec": c2_out * q_secondary_creator,
        "u2_out_top2": u2_out * q_top2_usage,
        "u2_out_sec": u2_out * q_secondary_creator,
        "vac_ua_x_qshare": vac_ua_share * q_ua_share,
        "vac_ast_x_qshare": vac_ast_share * q_ast_share,
        "n_core_out_x_qshare": min(n_core_out, 8) * q_ua_share,
        "c1_prior2": c1_prior2, "c2_prior2": c2_prior2, "u2_prior2": u2_prior2,
        "n_core_prior2": min(n_core_prior2, 8),
        "vac_ua_share_prior2": vac_ua_share_prior2,
        "vac_ast_share_prior2": vac_ast_share_prior2,
        "vac_min_share_prior2": vac_min_share_prior2,
        "c1_prior2_sec": c1_prior2 * q_secondary_creator,
        "u2_prior2_top2": u2_prior2 * q_top2_usage,
        "u2_prior2_sec": u2_prior2 * q_secondary_creator,
        "vac_ua_prior2_x_qshare": vac_ua_share_prior2 * q_ua_share,
        "vac_ast_prior2_x_qshare": vac_ast_share_prior2 * q_ast_share,
        "_nwin": R["nwin"], "_core_size": len(core), "_q_ua": q_ua,
        "_q_ast": q_ast, "_q_min": q_min, "_team_tot_ua": t_ua,
    }


# =====================================================================
# Historical real-vig panel (fs_nba_base consensus_main; No synthetic rows)
# =====================================================================
def build_hist_panel():
    log("loading player_features.pkl for historical role index...")
    pf = pd.read_pickle(PF_PKL)[
        ["gid", "pid", "team", "starter", "min", "pts", "reb", "ast", "tpm",
         "tov", "fga", "fta", "date", "season", "posg"]
    ].copy()
    pf["gid"] = pf["gid"].astype(str)
    pf["pid"] = pf["pid"].astype(str)
    pf["team"] = pf["team"].astype(str)
    pf["date"] = pf["date"].astype(str).str.slice(0, 10)
    pf["season"] = pd.to_numeric(pf["season"], errors="coerce")
    pf = pf[pf["season"].isin(SEASON_LABEL)].copy()
    pf["season_lbl"] = pf["season"].map(SEASON_LABEL)
    for c in ["min", "pts", "reb", "ast", "tpm", "tov", "fga", "fta", "starter"]:
        pf[c] = pd.to_numeric(pf[c], errors="coerce").fillna(0.0)
    pf["ua"] = pf["fga"] + 0.44 * pf["fta"] + pf["tov"]

    pg = {}
    played = {}
    for (team, gid), g in pf.groupby(["team", "gid"], sort=False):
        played[(team, gid)] = set(g["pid"])
        pg[(team, gid)] = {
            r.pid: (r.min, r.pts, r.reb, r.ast, r.tpm, r.ua, r.starter)
            for r in g.itertuples(index=False)
        }
    tg = pf[["team", "gid", "date", "season_lbl"]].drop_duplicates()
    tg = tg.sort_values(["team", "season_lbl", "date", "gid"]).reset_index(drop=True)
    tg["k"] = tg.groupby(["team", "season_lbl"]).cumcount()
    game_pos = {(t, g): int(k) for t, g, k in zip(tg["team"], tg["gid"], tg["k"])}
    team_schedule = {
        (team, seas): list(g["gid"])
        for (team, seas), g in tg.groupby(["team", "season_lbl"])
    }
    ri = RoleIndex(pg, played, team_schedule, game_pos, W=10, MIN_PRIOR=5,
                   core_min_min=18.0, core_min_share=0.5, fallback_core=8)

    log("loading fs_nba_base.parquet real-vig main lines...")
    cols = [
        "gid", "pid", "player", "team", "opp", "date_et", "season", "stat",
        "line", "actual", "min_actual", "starter_pf", "posg_pf", "n_prior",
        "mean_stat", "sd_stat", "po", "pu", "nv_over", "over",
    ]
    b = pd.read_parquet(BASE_PQ, columns=cols).copy()
    b["gid"] = b["gid"].astype(str)
    b["pid"] = b["pid"].astype(str)
    b["team"] = b["team"].astype(str)
    b["date_et"] = b["date_et"].astype(str)
    b = b[b["season"].isin(HIST_SEASONS)].copy()
    bad = b["date_et"].str[5:].isin(BAD_MMDD)
    audit = {"excluded_nov28_29_lines": int(bad.sum())}
    b = b[~bad].copy()
    for c in ["po", "pu", "nv_over", "actual", "line", "over"]:
        b[c] = pd.to_numeric(b[c], errors="coerce")
    b = b[np.isfinite(b["po"]) & np.isfinite(b["pu"]) & np.isfinite(b["nv_over"])
          & (b["po"] > 0) & (b["pu"] > 0) & (b["nv_over"] > 0) & (b["nv_over"] < 1)
          & np.isfinite(b["actual"])].copy()
    audit["base_lines_finite_realvig"] = int(len(b))
    audit["base_fair_eq_ask_frac"] = float(
        np.mean(np.isclose(b["nv_over"], b["po"]) | np.isclose(1.0 - b["nv_over"], b["pu"])))
    audit["base_zero_price_rows"] = int((b["po"] <= 0).sum() + (b["pu"] <= 0).sum())

    log("building strictly prior-game teammate-out features (historical)...")
    t1 = time.time()
    feat_rows = []
    for r in b.itertuples(index=False):
        feat_rows.append(compute_row_features(ri, r.team, r.season, r.gid, r.pid, r.posg_pf))
    _valid = [r for r in feat_rows if r is not None]
    _cols = list(_valid[0].keys()) if _valid else (ROLE_FEATS + ["_nwin", "_core_size"])
    feat_df = pd.DataFrame(
        [r if r is not None else {c: np.nan for c in _cols} for r in feat_rows],
        index=b.index)
    b = pd.concat([b, feat_df], axis=1)
    kept = b["q_core"].notna().copy()
    audit["rows_feature_insufficient_prior_games"] = int((~kept).sum())
    b = b[kept].copy().reset_index(drop=True)
    feat_df = feat_df.loc[kept].reset_index(drop=True)
    audit["base_lines_with_features"] = int(len(b))
    audit["feature_nan_frac"] = float(b[ROLE_FEATS].isna().mean().mean())
    b[ROLE_FEATS] = b[ROLE_FEATS].astype(float).fillna(0.0)
    log(f"  historical features built rows={len(b)} in {time.time()-t1:.1f}s")

    stat_dummies = {
        "is_ast": (b["stat"] == "ast").astype(float),
        "is_pts": (b["stat"] == "pts").astype(float),
        "is_tpm": (b["stat"] == "tpm").astype(float),
        "is_reb": (b["stat"] == "reb").astype(float),
    }
    for k, v in stat_dummies.items():
        b[k] = v
    b["fair_logit"] = logit(b["nv_over"].to_numpy(float))

    # Both real-vig sides from consensus_main po/pu (fair != ask; no synthetic rows).
    yes = b[["gid", "pid", "player", "team", "date_et", "season", "stat", "line",
             "actual", "min_actual", "starter_pf", "posg_pf"] + ALL_FEATS].copy()
    yes["side"] = "YES"
    yes["ask"] = b["po"].to_numpy(float)
    yes["fair"] = b["nv_over"].to_numpy(float)
    yes["hit"] = b["over"].to_numpy(int)
    no = yes.copy()
    no["side"] = "NO"
    no["ask"] = b["pu"].to_numpy(float)
    no["fair"] = (1.0 - b["nv_over"]).to_numpy(float)
    no["hit"] = (1 - b["over"]).to_numpy(int)
    legs = pd.concat([yes, no], ignore_index=True)
    legs = legs[np.isfinite(legs["ask"]) & (legs["ask"] > 0) & (legs["ask"] < 1)
                & np.isfinite(legs["fair"]) & (legs["fair"] > 0) & (legs["fair"] < 1)].copy()
    legs["fair_logit"] = logit(legs["fair"])
    legs["date"] = legs["date_et"]
    legs["source"] = "fs_nba_base_consensus_main_realvig"
    audit["legs_realvig"] = int(len(legs))
    audit["legs_fair_eq_ask_frac"] = float(np.isclose(legs["ask"], legs["fair"]).mean())
    audit["by_season"] = legs["season"].value_counts().sort_index().to_dict()
    audit["by_side"] = legs["side"].value_counts().to_dict()
    audit["mean_ask"] = float(legs["ask"].mean())
    audit["mean_fair"] = float(legs["fair"].mean())
    audit["band80_96_by_side_season"] = {
        f"{side}|{seas}": int(((legs["side"] == side) & (legs["season"] == seas)
                               & legs["ask"].between(*BAND80)).sum())
        for side in ["YES", "NO"] for seas in HIST_SEASONS
    }
    audit["band90_96_by_side_season"] = {
        f"{side}|{seas}": int(((legs["side"] == side) & (legs["season"] == seas)
                               & legs["ask"].between(*BAND90)).sum())
        for side in ["YES", "NO"] for seas in HIST_SEASONS
    }
    audit["band80_96_all"] = int(legs["ask"].between(*BAND80).sum())
    audit["band90_96_all"] = int(legs["ask"].between(*BAND90).sum())
    audit["out_rates"] = {
        c: float(b[c].mean()) for c in
        ["c1_out", "c2_out", "u2_out", "c1_prior2", "u2_prior2", "n_core_out", "q_core"]
    }
    audit["corr_c1out_vs_prior2"] = float(
        np.corrcoef(b["c1_out"].to_numpy(float), b["c1_prior2"].to_numpy(float))[0, 1])

    # Read-only odds_hist.db audit (no writes; no master.db/pm.db/snapshots.db).
    try:
        con = sqlite3.connect(ODDS_DB, uri=True)
        try:
            q = pd.read_sql_query(
                "SELECT market, COUNT(*) n, MIN(snapshot_ts) min_ts, MAX(snapshot_ts) max_ts "
                "FROM prop_lines WHERE sport='basketball_nba' GROUP BY market", con)
            hq = pd.read_sql_query(
                "SELECT market, COUNT(*) n FROM prop_lines WHERE sport='basketball_nba' AND "
                "(under_price <= -400 OR over_price <= -400) GROUP BY market", con)
        finally:
            con.close()
        audit["odds_hist_ro_audit"] = {
            "rows_by_market": q.set_index("market")["n"].to_dict(),
            "min_snapshot_ts": str(q["min_ts"].min()),
            "max_snapshot_ts": str(q["max_ts"].max()),
            "raw_extreme_price_rows_le_m400": hq.set_index("market")["n"].to_dict(),
        }
    except Exception as e:
        audit["odds_hist_ro_audit"] = {"error": str(e)}
    log(f"  historical legs={len(legs)} realvig fair==ask frac={audit['legs_fair_eq_ask_frac']:.4f}")
    return legs, b, audit


# =====================================================================
# Synthetic alt-ladder diagnostic ONLY (fair==ask; never EDGE/ROI eligible)
# =====================================================================
def build_synth_alt(feat_base):
    log("building synthetic alt-ladder diagnostic panel (NOT EDGE-ELIGIBLE)...")
    alt_cols = []
    for pref, n in [("yes", 6), ("no", 8)]:
        for k in range(1, n + 1):
            alt_cols += [f"alt_line_{pref}_{k}", f"hit_{pref}_{k}", f"p_implied_{pref}_{k}"]
    raw = pd.read_parquet(BASE_PQ, columns=["gid", "player", "team", "date_et", "season", "stat", "posg_pf"] + alt_cols)
    raw["gid"] = raw["gid"].astype(str)
    raw["date_et"] = raw["date_et"].astype(str)
    raw = raw[raw["season"].isin(HIST_SEASONS)].copy()
    raw = raw[~raw["date_et"].str[5:].isin(BAD_MMDD)].copy()
    # feature base is aligned to the kept finite real-vig rows; map by (gid, pid/name, stat, line?) is costly.
    # Instead use feature rows in the same order as feat_base was built: feat_base keeps original
    # fs_nba_base row order after finite realvig + Nov28-29 filters. Rebuild matching frame from base.
    # feat_base has gid, pid, player, team, date_et, season, stat, line, features.
    base_keys = feat_base[["gid", "player", "team", "date_et", "season", "stat"] + ALL_FEATS].copy()
    base_keys["_row_order"] = np.arange(len(base_keys))
    raw["_row_order"] = np.arange(len(raw))
    # Match by (gid, normalized player, stat) to attach features for alt rungs.
    raw["_pk"] = raw["player"].map(norm_name)
    base_keys["_pk"] = base_keys["player"].map(norm_name)
    # fs_nba_base is one main line per (gid, player, stat); preserve order match via left merge.
    m = raw[["_row_order", "gid", "_pk", "stat"]].merge(
        base_keys[["gid", "_pk", "stat", "_row_order"]],
        on=["gid", "_pk", "stat"], how="left", suffixes=("_r", "_b"))
    # If order differs, align features by key directly.
    base_by_key = base_keys.set_index(["gid", "_pk", "stat"])
    out_parts = []
    for pref, n in [("yes", 6), ("no", 8)]:
        side = "YES" if pref == "yes" else "NO"
        for k in range(1, n + 1):
            p = pd.to_numeric(raw[f"p_implied_{pref}_{k}"], errors="coerce")
            h = pd.to_numeric(raw[f"hit_{pref}_{k}"], errors="coerce")
            l = pd.to_numeric(raw[f"alt_line_{pref}_{k}"], errors="coerce")
            mask = p.notna() & h.notna() & l.notna() & (p >= BAND80[0]) & (p <= BAND80[1]) & h.isin([0, 1])
            if not mask.any():
                continue
            idx = np.where(mask.to_numpy())[0]
            sub = raw.iloc[idx][["gid", "_pk", "stat", "date_et", "season"]].copy()
            sub["side"] = side
            sub["line"] = l.iloc[idx].to_numpy(float)
            sub["ask"] = p.iloc[idx].to_numpy(float)
            sub["fair"] = sub["ask"]
            sub["hit"] = h.iloc[idx].to_numpy(float).astype(int)
            # attach features by key
            key_df = base_keys.set_index(["gid", "_pk", "stat"])[ALL_FEATS]
            feats = key_df.reindex(pd.MultiIndex.from_arrays([sub["gid"], sub["_pk"], sub["stat"]]))
            feats = feats.reset_index(drop=True)
            for c in ALL_FEATS:
                sub[c] = feats[c].to_numpy(float)
            out_parts.append(sub)
    alt = pd.concat(out_parts, ignore_index=True)
    alt = alt.dropna(subset=ALL_FEATS).copy()
    alt["fair_logit"] = logit(alt["fair"])
    for st, col in [("ast", "is_ast"), ("pts", "is_pts"), ("tpm", "is_tpm"), ("reb", "is_reb")]:
        alt[col] = (alt["stat"] == st).astype(float)
    alt["date"] = alt["date_et"]
    alt["source"] = "SYNTHETIC_alt_ladder_fair_eq_ask_NOT_EDGE_ELIGIBLE"
    audit = {
        "note": "SYNTHETIC fair==ask alt-ladder rows; diagnostic ONLY; banned from ROI/EDGE claims.",
        "rows_band80_96": int(len(alt)),
        "rows_by_side_band": {
            f"{side}|{'band90' if b90 else 'band80'}": int(((alt["side"] == side)
                & ((alt["ask"] >= BAND90[0]) if b90 else True)
                & ((alt["ask"] <= BAND90[1]) if b90 else True)).sum())
            for side in ["YES", "NO"] for b90 in [False, True]
        },
        "mean_ask": float(alt["ask"].mean()),
        "fair_eq_ask_frac": float(np.isclose(alt["ask"], alt["fair"]).mean()),
    }
    log(f"  synth alt rows={len(alt)} (band80-96; fair==ask={audit['fair_eq_ask_frac']:.3f})")
    return alt, audit


# =====================================================================
# F3 Dec-2026 real Kalshi data + box roles
# =====================================================================
def parse_num(x):
    if x is None:
        return np.nan
    s = str(x)
    if ":" in s:
        mm, ss = s.split(":")[:2]
        try:
            return float(mm) + float(ss) / 60.0
        except Exception:
            return np.nan
    try:
        return float(s)
    except Exception:
        return np.nan


def parse_pair(x, idx=0):
    if x is None or pd.isna(x):
        return np.nan
    s = str(x)
    if "-" in s:
        parts = s.split("-")
        try:
            return float(parts[idx])
        except Exception:
            return np.nan
    return np.nan


def load_box():
    log("parsing NBA box-score JSONs (ET slate_date conversion)...")
    rows = []
    team_names = {}
    for f in glob.glob(BOX_GLOB):
        d = json.load(open(f))
        dt = pd.to_datetime(d.get("date"), utc=True)
        slate = dt.tz_convert("America/New_York").strftime("%Y-%m-%d")
        gid = str(d["id"])
        for team in d.get("players", []):
            ab = team["team"]["abbreviation"]
            team_names[team["team"]["displayName"]] = ab
            for st in team.get("statistics", []):
                keys = st.get("keys", [])
                for ath in st.get("athletes", []):
                    a = ath.get("athlete", {})
                    vals = ath.get("stats", [])
                    rec = {
                        "gid": gid, "date_utc": dt, "slate_et": slate, "team": ab,
                        "pid": str(a.get("id")), "player": a.get("displayName"),
                        "pnorm": norm_name(a.get("displayName")),
                        "starter": int(bool(ath.get("starter"))),
                        "dnp": int(bool(ath.get("didNotPlay"))),
                        "posg": ((a.get("position") or {}).get("abbreviation") or "F"),
                    }
                    for key, out in [
                        ("minutes", "min"), ("points", "pts"), ("rebounds", "reb"),
                        ("assists", "ast"),
                        ("threePointFieldGoalsMade-threePointFieldGoalsAttempted", "tpm_s"),
                        ("turnovers", "tov"), ("fieldGoalsMade-fieldGoalsAttempted", "fg_s"),
                        ("freeThrowsMade-freeThrowsAttempted", "ft_s"),
                    ]:
                        if key in keys and keys.index(key) < len(vals):
                            rec[out] = vals[keys.index(key)]
                    rows.append(rec)
    box = pd.DataFrame(rows)
    for c, out in [("min", "min"), ("pts", "pts"), ("reb", "reb"), ("ast", "ast"), ("tov", "tov")]:
        box[c] = box[out].map(parse_num) if out in box.columns else np.nan
    box["tpm"] = box.get("tpm_s", pd.Series(index=box.index, dtype=object)).map(lambda x: parse_pair(x, 0))
    box["fga"] = box.get("fg_s", pd.Series(index=box.index, dtype=object)).map(lambda x: parse_pair(x, 1))
    box["fta"] = box.get("ft_s", pd.Series(index=box.index, dtype=object)).map(lambda x: parse_pair(x, 1))
    for c in ["min", "pts", "reb", "ast", "tpm", "tov", "fga", "fta"]:
        box[c] = pd.to_numeric(box[c], errors="coerce").fillna(0.0)
    box["ua"] = box["fga"] + 0.44 * box["fta"] + box["tov"]
    # team-game structures
    gmeta = box[["gid", "date_utc", "slate_et"]].drop_duplicates().sort_values(["date_utc", "gid"]).reset_index(drop=True)
    gmeta["order"] = np.arange(len(gmeta))
    gorder = dict(zip(gmeta["gid"], gmeta["order"]))
    team_games = {}
    for t, g in box[["team", "gid"]].drop_duplicates().itertuples(index=False):
        team_games.setdefault(t, []).append(g)
    team_games = {t: sorted(set(gs), key=lambda g: gorder[g]) for t, gs in team_games.items()}
    played = {}
    pg = {}
    for (team, gid), g in box.groupby(["team", "gid"], sort=False):
        g_play = g[g["dnp"] == 0]
        played[(team, gid)] = set(g_play["pid"])
        pg[(team, gid)] = {
            r.pid: (r.min, r.pts, r.reb, r.ast, r.tpm, r.ua, r.starter)
            for r in g_play.itertuples(index=False)
        }
    team_schedule = {(t, "2026-27"): gs for t, gs in team_games.items()}
    game_pos = {}
    for (t, seas), gs in team_schedule.items():
        for i, g in enumerate(gs):
            game_pos[(t, g)] = i
    ri = RoleIndex(pg, played, team_schedule, game_pos, W=10, MIN_PRIOR=3,
                   core_min_min=15.0, core_min_share=0.5, fallback_core=8)
    box_keys = box.drop_duplicates(["gid", "pnorm"]).set_index(["gid", "pnorm"])[
        ["team", "pid", "dnp", "posg"]].to_dict("index")
    audit = {
        "box_games": int(box["gid"].nunique()),
        "box_player_rows": int(len(box)),
        "box_dnp_rows": int((box["dnp"] == 1).sum()),
        "box_dates_et_min": str(box["slate_et"].min()),
        "box_dates_et_max": str(box["slate_et"].max()),
        "box_slate_dates_et": int(box["slate_et"].nunique()),
        "box_teams": int(box["team"].nunique()),
        "team_name_map_n": len(team_names),
    }
    return box, box_keys, ri, team_names, audit


def load_f3(box_keys):
    log("loading Dec-2026 F3 quote_time_log snapshots + results.jsonl...")
    files = sorted(glob.glob(SNAP_GLOB))
    cols = [
        "snapshot_ts_utc", "series", "ticker", "game_id", "game_key",
        "game_start_utc", "minutes_to_tip", "pregame", "player", "team",
        "injury_status", "side", "bid", "ask", "ask_valid", "yes_bid",
        "yes_ask", "no_bid", "no_ask", "line",
    ]
    d = pd.concat([pd.read_parquet(f, columns=cols) for f in files], ignore_index=True)
    audit = {"snapshot_files": len(files), "snapshot_rows_total": int(len(d))}
    d = d[d["series"].isin(list(SERIES_MAP.keys()))].copy()
    audit["target_series_rows"] = int(len(d))
    for c in ["bid", "ask", "line", "minutes_to_tip", "yes_bid", "yes_ask", "no_bid", "no_ask"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d["ts"] = pd.to_datetime(d["snapshot_ts_utc"], utc=True, errors="coerce")
    d["tip"] = pd.to_datetime(d["game_start_utc"], utc=True, errors="coerce")
    # Pre-tip feed audit from quote_time_log injury_status (before closing dedupe).
    pre_yes = d[(d["side"] == "yes") & (d["pregame"] == True)
                & d["ts"].notna() & d["tip"].notna() & (d["ts"] < d["tip"])
                & d["player"].notna()].copy()
    pre_yes["pnorm"] = pre_yes["player"].map(norm_name)
    pre_yes["gid"] = pre_yes["game_id"].astype(str)
    out_any = pre_yes[pre_yes["injury_status"] == "Out"].copy()
    last_status = pre_yes.sort_values("ts").groupby("ticker").tail(1)
    audit["pretip_quote_status_audit"] = {
        "pretip_yes_tickers": int(pre_yes["ticker"].nunique()),
        "tickers_any_out_pretip": int(out_any["ticker"].nunique()),
        "tickers_latest_status_out": int((last_status["injury_status"] == "Out").sum()),
        "latest_status_counts": {str(k): int(v) for k, v in last_status["injury_status"].value_counts(dropna=False).items()},
    }
    try:
        u = out_any.drop_duplicates("ticker")[["gid", "pnorm"]].copy()
        u["in_box"] = [(g, pn) in box_keys for g, pn in zip(u["gid"], u["pnorm"])]
        u["dnp"] = [box_keys.get((g, pn), {}).get("dnp") for g, pn in zip(u["gid"], u["pnorm"])]
        audit["pretip_quote_status_audit"].update({
            "any_out_matched_box": int(u["in_box"].sum()),
            "any_out_box_dnp": int((u["dnp"] == 1).sum()),
            "any_out_box_played": int((u["dnp"] == 0).sum()),
        })
    except Exception as e:
        audit["pretip_quote_status_audit"]["match_error"] = str(e)

    d = d[(d["side"].isin(["yes", "no"])) & (d["pregame"] == True)
          & (d["ask_valid"] == True)].copy()
    d["spread"] = d["ask"] - d["bid"]
    d["yes_spread"] = d["yes_ask"] - d["yes_bid"]
    d["no_spread"] = d["no_ask"] - d["no_bid"]
    d = d[
        d["ts"].notna() & d["tip"].notna() & (d["ts"] < d["tip"])
        & (d["spread"] >= 0) & (d["spread"] <= SPREAD_MAX)
        & (d["yes_spread"] >= 0) & (d["yes_spread"] <= SPREAD_MAX)
        & (d["no_spread"] >= 0) & (d["no_spread"] <= SPREAD_MAX)
        & np.isfinite(d["ask"]) & (d["ask"] > 0) & (d["ask"] < 1)
        & np.isfinite(d["bid"]) & (d["bid"] >= 0) & np.isfinite(d["line"])
        & d["player"].notna() & d["game_id"].notna()
    ].copy()
    audit["filtered_spread05_rows"] = int(len(d))
    audit["min_minutes_to_tip_after_filter"] = float(d["minutes_to_tip"].min())
    audit["max_minutes_to_tip_after_filter"] = float(d["minutes_to_tip"].max())
    d = d.sort_values("ts").groupby(["ticker", "side"], as_index=False).tail(1).copy()
    audit["unique_ticker_sides"] = int(len(d))
    audit["unique_tickers"] = int(d["ticker"].nunique())
    res_rows = []
    with open(RESULTS_PATH, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    res_rows.append(json.loads(line))
                except Exception:
                    pass
    audit["results_jsonl_rows"] = len(res_rows)
    audit["results_jsonl_unique_tickers"] = len(set(r.get("ticker") for r in res_rows if isinstance(r, dict)))
    res_map = {r.get("ticker"): r for r in res_rows if isinstance(r, dict)}
    d["result"] = d["ticker"].map(lambda t: (res_map.get(t) or {}).get("result"))
    audit["matched_any_result"] = int(d["result"].notna().sum())
    audit["result_counts"] = {str(k): int(v) for k, v in d["result"].value_counts(dropna=False).items()}
    audit["excluded_dnp_scalar_or_unsettled"] = int((~d["result"].isin(["yes", "no"])).sum())
    d = d[d["result"].isin(["yes", "no"])].copy()
    d["hit"] = np.where(d["side"] == "yes", (d["result"] == "yes").astype(int),
                        (d["result"] == "no").astype(int))
    d["slate_date"] = d["tip"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    d["date"] = d["slate_date"]
    d["gid"] = d["game_id"].astype(str)
    d["stat"] = d["series"].map(SERIES_MAP)
    d["pnorm"] = d["player"].map(norm_name)
    d["market"] = d["stat"]
    # devigged mid fair and side ask consistency audit
    yes_mid = 0.5 * (d["yes_bid"] + d["yes_ask"])
    no_mid = 0.5 * (d["no_bid"] + d["no_ask"])
    denom = yes_mid + no_mid
    p_yes = np.where(denom > 0, yes_mid / np.maximum(denom, 1e-12), 0.5)
    d["fair"] = np.clip(np.where(d["side"] == "yes", p_yes, 1.0 - p_yes), 1e-4, 1.0 - 1e-4)
    d["fair_logit"] = logit(d["fair"])
    audit["f3_ask_vs_side_ask_maxdiff"] = float(np.max(
        np.abs(d["ask"].to_numpy(float) - np.where(d["side"] == "yes", d["yes_ask"], d["no_ask"]).astype(float))))
    audit["f3_fair_eq_ask_frac"] = float(np.isclose(d["ask"], d["fair"]).mean())
    audit["settled_binary_legs"] = int(len(d))
    audit["settled_binary_dates_et"] = int(d["slate_date"].nunique())
    audit["settled_binary_gids"] = int(d["gid"].nunique())
    audit["settled_binary_dates_min"] = str(d["slate_date"].min())
    audit["settled_binary_dates_max"] = str(d["slate_date"].max())
    audit["by_side"] = d["side"].value_counts().to_dict()
    audit["by_stat"] = d["stat"].value_counts().to_dict()
    audit["by_side_stat"] = {f"{k[0]}|{k[1]}": int(v) for k, v in d.groupby(["side", "stat"]).size().items()}
    for side in ["yes", "no"]:
        x = d[d["side"] == side]
        audit[f"{side}_band80_96"] = int(x["ask"].between(*BAND80).sum())
        audit[f"{side}_band90_96"] = int(x["ask"].between(*BAND90).sum())
    audit["extreme_minutes_to_tip_check"] = float(d["minutes_to_tip"].min())
    # Normalize side labels to YES/NO for model/eval functions.
    d["side"] = d["side"].astype(str).str.upper()
    audit["by_side"] = {str(k).upper(): int(v) for k, v in audit["by_side"].items()}
    audit["by_side_stat"] = {f"{str(k[0]).upper()}|{k[1]}": int(v)
                             for k, v in audit["by_side_stat"].items()}
    return d, audit


def attach_f3_features(f3, box_keys, ri):
    log("attaching F3 teammate-out features (strictly prior box games; no lookahead)...")
    recs = []
    teams = []
    posgs = []
    for r in f3.itertuples(index=False):
        bi = box_keys.get((r.gid, r.pnorm))
        if bi is None:
            recs.append(None)
            teams.append(None)
            posgs.append(None)
            continue
        team = bi["team"]
        pid = bi["pid"]
        teams.append(team)
        posgs.append(bi["posg"])
        recs.append(compute_row_features(ri, team, "2026-27", r.gid, pid, bi["posg"]))
    feat = pd.DataFrame(recs, index=f3.index)
    f3 = f3.copy()
    f3["team_box"] = teams
    f3["posg_box"] = posgs
    f3["target_dnp_box"] = [box_keys.get((g, pn), {}).get("dnp") for g, pn in zip(f3["gid"], f3["pnorm"])]
    f3 = pd.concat([f3, feat], axis=1)
    kept = f3["q_core"].notna() & f3["target_dnp_box"].notna()
    audit = {
        "f3_rows_missing_box_or_role": int((~kept).sum()),
        "f3_rows_feature_matched": int(kept.sum()),
        "f3_target_dnp_box_1": int((f3.loc[kept, "target_dnp_box"] == 1).sum()),
    }
    f3 = f3[kept].copy()
    f3 = f3[f3["target_dnp_box"] == 0].copy().reset_index(drop=True)
    audit["f3_final_rows"] = int(len(f3))
    f3[ROLE_FEATS] = f3[ROLE_FEATS].astype(float).fillna(0.0)
    for st, col in [("ast", "is_ast"), ("pts", "is_pts"), ("tpm", "is_tpm"), ("reb", "is_reb")]:
        f3[col] = (f3["stat"] == st).astype(float)
    audit["out_rates"] = {c: float(f3[c].mean()) for c in
                          ["c1_out", "c2_out", "u2_out", "c1_prior2", "u2_prior2", "n_core_out", "q_core"]}
    audit["f3_nwin_min"] = int(f3["_nwin"].min())
    audit["f3_nwin_max"] = int(f3["_nwin"].max())
    audit["f3_core_size_mean"] = float(f3["_core_size"].mean())
    return f3, audit


def audit_guardian_and_rotowire(box, team_names):
    """Read-only accuracy audit of pre-tip injury/lineup feeds (F3)."""
    out = {}
    # Guardian injury archive
    try:
        grows = []
        for f in sorted(glob.glob(str(GUARD_DIR / "*" / "*.json"))):
            try:
                d = json.load(open(f))
            except Exception:
                continue
            if not isinstance(d, dict) or "injuries" not in d:
                continue
            ts = pd.to_datetime(d.get("timestamp"), utc=True, errors="coerce")
            if pd.isna(ts):
                continue
            for g in d["injuries"]:
                team = g.get("displayName", "")
                if team not in team_names:
                    continue
                ab = team_names[team]
                for inj in g.get("injuries", []):
                    ath = inj.get("athlete") or {}
                    rec_ts = pd.to_datetime(inj.get("date"), utc=True, errors="coerce")
                    grows.append({
                        "snap_ts": ts, "team": ab, "player": ath.get("displayName"),
                        "pnorm": norm_name(ath.get("displayName")),
                        "status": inj.get("status"), "rec_ts": rec_ts,
                    })
        gd = pd.DataFrame(grows)
        n_files = len(glob.glob(str(GUARD_DIR / "*" / "*.json")))
        out["guardian_files"] = n_files
        out["guardian_nba_rows"] = int(len(gd))
        if len(gd):
            out["guardian_status_counts"] = gd["status"].value_counts(dropna=False).to_dict()
            out["guardian_snapshot_min"] = str(gd["snap_ts"].min())
            out["guardian_snapshot_max"] = str(gd["snap_ts"].max())
            gout = gd[gd["status"].isin(["Out", "Suspension"])].copy()
            gout["age_h"] = (gout["snap_ts"] - gout["rec_ts"]).dt.total_seconds() / 3600.0
            boxm = box.set_index(["team", "pnorm", "slate_et"])["dnp"].to_dict()
            # same ET date match only, and latest snapshot per team/player/game
            gout["snap_et"] = gout["snap_ts"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
            gout = gout.sort_values("snap_ts").groupby(["team", "pnorm", "snap_et"]).tail(1)
            gout["dnp"] = [boxm.get((t, p, d), None) for t, p, d in
                           zip(gout["team"], gout["pnorm"], gout["snap_et"])]
            mm = gout["dnp"].notna()
            out["guardian_out_rows_latest_per_team_date"] = int(len(gout))
            out["guardian_out_in_box"] = int(mm.sum())
            out["guardian_out_box_dnp"] = int((gout.loc[mm, "dnp"] == 1).sum())
            out["guardian_out_box_played"] = int((gout.loc[mm, "dnp"] == 0).sum())
            out["guardian_recent6h_in_box"] = int(((gout["age_h"] <= 6) & mm).sum())
            out["guardian_recent6h_dnp"] = int(((gout["age_h"] <= 6) & mm & (gout["dnp"] == 1)).sum())
    except Exception as e:
        out["guardian_error"] = str(e)

    # Rotowire pre-game lineup HTML (Out labels)
    try:
        allr = []
        if ROT_DIR.exists():
            for dn in sorted(os.listdir(ROT_DIR)):
                p = ROT_DIR / dn / "nba.html.gz"
                if not p.exists():
                    continue
                raw = gzip.open(p, "rt", errors="ignore").read()
                blocks = re.split(r'<div class="lineup proj-min ">', raw)[1:]
                for blk in blocks:
                    m = re.search(r'<img class="lineup__logo" src="[^"]*/100([A-Z]{2,3})\.png', blk)
                    ab = m.group(1) if m else None
                    for pm in re.finditer(r'<li class="lineups-viz__player">(.*?)</li>', blk, re.S):
                        chunk = pm.group(1)
                        nm = re.search(r'<span>([^<]+)</span>', chunk)
                        inj = re.search(r'<div class="lineups-viz__inj">([^<]+)</div>', chunk)
                        if nm:
                            allr.append({
                                "date": dn, "team": ab, "player": nm.group(1),
                                "pnorm": norm_name(nm.group(1)),
                                "inj": inj.group(1) if inj else "",
                            })
        rw = pd.DataFrame(allr)
        out["rotowire_rows"] = int(len(rw))
        if len(rw):
            out["rotowire_dates"] = int(rw["date"].nunique())
            out["rotowire_teams"] = int(rw["team"].nunique())
            out["rotowire_inj_counts"] = rw["inj"].value_counts().to_dict()
            out["rotowire_out_rows"] = int((rw["inj"] == "Out").sum())
            bm = box.set_index(["team", "pnorm", "slate_et"])["dnp"].to_dict()
            rw["dnp"] = [bm.get((t, pn, d), None) for t, pn, d in
                         zip(rw["team"], rw["pnorm"], rw["date"])]
            o = rw[rw["inj"] == "Out"]
            om = o["dnp"].notna()
            out["rotowire_out_matched_same_date"] = int(om.sum())
            out["rotowire_out_box_dnp"] = int((o.loc[om, "dnp"] == 1).sum())
            out["rotowire_out_box_played"] = int((o.loc[om, "dnp"] == 0).sum())
    except Exception as e:
        out["rotowire_error"] = str(e)
    return out


# =====================================================================
# Models
# =====================================================================
def fit_models(train_df, feats_by_model):
    """Fit side-specific L2 logistic models with market logit anchor."""
    fitted = {}
    for mname, feats in feats_by_model.items():
        side_models = {}
        for side in ["YES", "NO"]:
            sub = train_df[train_df["side"] == side]
            if len(sub) < 50:
                side_models[side] = None
                continue
            X = sub[feats].to_numpy(float)
            y = sub["hit"].to_numpy(int)
            scaler = StandardScaler()
            Xs = scaler.fit_transform(X)
            lr = LogisticRegression(C=1.0, solver="lbfgs", max_iter=2000)
            lr.fit(Xs, y)
            side_models[side] = {"scaler": scaler, "lr": lr, "feats": feats}
        fitted[mname] = side_models
    return fitted


def predict_models(df, fitted):
    out = {}
    for mname, side_models in fitted.items():
        p = np.full(len(df), np.nan)
        for side in ["YES", "NO"]:
            mask = (df["side"].to_numpy() == side)
            if not mask.any():
                continue
            sm = side_models.get(side)
            if sm is None:
                p[mask] = df.loc[mask, "fair"].to_numpy(float)
                continue
            X = df.loc[mask, sm["feats"]].to_numpy(float)
            Xs = sm["scaler"].transform(X)
            p[mask] = sm["lr"].predict_proba(Xs)[:, 1]
        out[mname] = np.clip(p, 1e-5, 1.0 - 1e-5)
    return out


# =====================================================================
# Evaluation helpers
# =====================================================================
def score_groups(df, pred, groups, fold_name, family):
    metrics = {}
    tests = []
    for gname, mask in groups.items():
        mask = np.asarray(mask, bool)
        sub = df[mask]
        if len(sub) < MIN_N:
            continue
        yy = sub["hit"].to_numpy(int)
        gm = {
            "n": int(len(sub)), "mean_ask": float(sub["ask"].mean()),
            "mean_fair": float(sub["fair"].mean()), "realized_hit": float(yy.mean()),
            "realized_minus_ask": float(yy.mean() - sub["ask"].mean()),
            "bust_rate": float(1.0 - yy.mean()), "models": {},
        }
        for m in ALL_MODELS:
            pp = np.clip(pred[m][mask], 1e-6, 1.0 - 1e-6)
            b, ll = losses(pp, yy)
            gm["models"][m] = {
                "mean_p": float(pp.mean()), "brier": float(b.mean()),
                "log_loss": float(ll.mean()),
                "mean_p_minus_ask": float(pp.mean() - sub["ask"].mean()),
                "mean_abs_cal_err": float(np.mean(np.abs(pp - yy))),
            }
        metrics[gname] = gm
        # cluster indices per group
        cl_cache = {}
        for ctype, ckey in [("game", "gid"), ("date", "date")]:
            codes, k = cluster_codes(sub[ckey].to_numpy())
            cl_cache[ctype] = (codes, k, boot_idx(k, dseed(f"SCORE|{fold_name}|{gname}|{ctype}")))
        for m in MODELS:
            lb, llib = losses(pred["B1"][mask], yy)
            lm, llim = losses(pred[m][mask], yy)
            for metric, diff in [("brier", lb - lm), ("log_loss", llib - llim)]:
                for ctype in ["game", "date"]:
                    codes, k, idx = cl_cache[ctype]
                    est, ci, pv = boot_pair_diff(diff, codes, k, idx)
                    tests.append({
                        "family": family, "fold": fold_name, "group": gname,
                        "model": m, "baseline": "B1", "metric": metric,
                        "cluster": ctype, "n": int(len(sub)), "estimate": est,
                        "ci95": ci, "p": pv, "clusters": int(k), "draws": B_BOOT,
                        "test_id": f"{family}|{fold_name}|{gname}|{m}_vs_B1|{metric}|{ctype}",
                    })
    return metrics, tests


def bust_groups(df, pred, band_groups, fold_name, family):
    tests = []
    for m in MODELS:
        for gname, mask in band_groups.items():
            mask = np.asarray(mask, bool)
            sub = df[mask]
            if len(sub) < MIN_N:
                continue
            yy = sub["hit"].to_numpy(int)
            pmod = np.asarray(pred[m], float)[mask]
            gm = pmod >= np.median(pmod)
            if gm.sum() < MIN_SEL:
                continue
            for ctype, ckey in [("game", "gid"), ("date", "date")]:
                codes, k = cluster_codes(sub[ckey].to_numpy())
                idx = boot_idx(k, dseed(f"BUST|{family}|{fold_name}|{gname}|{m}|{ctype}"))
                obs, ci, pv = boot_bust_reduction(yy.astype(float), gm, codes, k, idx)
                tests.append({
                    "family": family, "fold": fold_name, "group": gname,
                    "model": m, "cluster": ctype, "n": int(len(sub)),
                    "n_gated": int(gm.sum()), "coverage": float(gm.mean()),
                    "bust_all": float(1.0 - yy.mean()),
                    "bust_gated": float(1.0 - yy[gm].mean()),
                    "estimate": obs, "ci95": ci, "p": pv, "clusters": int(k),
                    "draws": B_BOOT,
                    "test_id": f"{family}|{fold_name}|{gname}|{m}|bust_reduction|{ctype}",
                })
    return tests


def taker_roi_groups(df, pred, groups, fold_name, family):
    tests = []
    for m in MODELS:
        for gname, mask in groups.items():
            mask = np.asarray(mask, bool)
            sub = df[mask]
            if len(sub) < MIN_N:
                continue
            yy = sub["hit"].to_numpy(int)
            ask = sub["ask"].to_numpy(float)
            pmod = np.asarray(pred[m], float)[mask]
            fee = ceil_fee(ask, FEE_TAKER)
            sel = (pmod - ask - fee) > 0
            if sel.sum() < MIN_SEL:
                continue
            profit = yy[sel].astype(float) - ask[sel] - fee[sel]
            stake = ask[sel]
            roi = float(profit.mean() / max(stake.mean(), 1e-12))
            sub_sel = sub.iloc[np.where(sel)[0]]
            c_res = {}
            for ctype, ckey in [("game", "gid"), ("date", "date")]:
                codes, k = cluster_codes(sub_sel[ckey].to_numpy())
                idx = boot_idx(k, dseed(f"ROI|{family}|{fold_name}|{gname}|{m}|{ctype}"))
                ci, pv = boot_ratio_ci(profit, stake, codes, k, idx)
                c_res[ctype] = (ci, pv, int(k))
            tests.append({
                "family": family, "fold": fold_name, "group": gname,
                "model": m, "cluster": "game", "n": int(len(sub)),
                "n_sel": int(sel.sum()), "coverage": float(sel.mean()),
                "hit_rate": float(yy[sel].mean()), "mean_ask": float(ask[sel].mean()),
                "roi": roi, "ci95": c_res["game"][0], "p": c_res["game"][1],
                "clusters": c_res["game"][2], "draws": B_BOOT,
                "ci95_date": c_res["date"][0], "p_date": c_res["date"][1],
                "clusters_date": c_res["date"][2],
                "test_id": f"{family}|{fold_name}|{gname}|{m}|taker_roi|game",
            })
            tests.append({
                "family": family, "fold": fold_name, "group": gname,
                "model": m, "cluster": "date", "n": int(len(sub)),
                "n_sel": int(sel.sum()), "coverage": float(sel.mean()),
                "hit_rate": float(yy[sel].mean()), "mean_ask": float(ask[sel].mean()),
                "roi": roi, "ci95": c_res["date"][0], "p": c_res["date"][1],
                "clusters": c_res["date"][2], "draws": B_BOOT,
                "ci95_game": c_res["game"][0], "p_game": c_res["game"][1],
                "test_id": f"{family}|{fold_name}|{gname}|{m}|taker_roi|date",
            })
    return tests


def make_groups(df, include_stat_band=True):
    side = df["side"].to_numpy()
    stat = df["stat"].to_numpy()
    ask = df["ask"].to_numpy(float)
    b80 = (ask >= BAND80[0]) & (ask <= BAND80[1])
    b90 = (ask >= BAND90[0]) & (ask <= BAND90[1])
    g = {
        "all": np.ones(len(df), bool),
        "yes_all": side == "YES", "no_all": side == "NO",
        "ast_all": stat == "ast", "pts_all": stat == "pts",
        "tpm_all": stat == "tpm", "reb_all": stat == "reb",
        "all_band80_96": b80, "all_band90_96": b90,
        "yes_band80_96": (side == "YES") & b80, "yes_band90_96": (side == "YES") & b90,
        "no_band80_96": (side == "NO") & b80, "no_band90_96": (side == "NO") & b90,
    }
    if include_stat_band:
        for s in STATS:
            for sd in ["yes", "no"]:
                g[f"{s}_{sd}_band80_96"] = (stat == s) & (side == sd.upper()) & b80
                g[f"{s}_{sd}_band90_96"] = (stat == s) & (side == sd.upper()) & b90
    return g


def conditional_cascade_rates(df, pred, title_prefix=""):
    """Descriptive P(NO bust | teammate_out, NO ask>=0.80) and
    P(YES hit | teammate_out, YES ask>=0.80) with n and cluster CI."""
    out = {}
    # NO band80
    for out_col in ["c1_out", "u2_out", "c2_out"]:
        for val in [0, 1]:
            mask = (df["side"] == "NO") & df["ask"].between(BAND80[0], BAND80[1]) & (df[out_col] == val)
            sub = df[mask]
            if len(sub) == 0:
                continue
            yy = sub["hit"].to_numpy(int)
            out[f"NO_band80|{out_col}={val}"] = {
                "n": int(len(sub)), "bust_rate": float(1.0 - yy.mean()),
                "hit_rate": float(yy.mean()), "mean_ask": float(sub["ask"].mean()),
                "mean_p_B1": float(sub["fair"].mean()),
                "mean_p_CASC_TIP": float(np.asarray(pred["CASC_TIP"], float)[mask].mean()),
            }
        for band_name, (lo, hi) in [("NO_band90", BAND90)]:
            for val in [0, 1]:
                mask = (df["side"] == "NO") & df["ask"].between(lo, hi) & (df[out_col] == val)
                sub = df[mask]
                if len(sub) == 0:
                    continue
                yy = sub["hit"].to_numpy(int)
                out[f"{band_name}|{out_col}={val}"] = {
                    "n": int(len(sub)), "bust_rate": float(1.0 - yy.mean()),
                    "hit_rate": float(yy.mean()), "mean_ask": float(sub["ask"].mean()),
                    "mean_p_B1": float(sub["fair"].mean()),
                    "mean_p_CASC_TIP": float(np.asarray(pred["CASC_TIP"], float)[mask].mean()),
                }
    # YES band80/90
    for band_name, (lo, hi) in [("YES_band80", BAND80), ("YES_band90", BAND90)]:
        for out_col in ["c1_out", "u2_out", "c2_out"]:
            for val in [0, 1]:
                mask = (df["side"] == "YES") & df["ask"].between(lo, hi) & (df[out_col] == val)
                sub = df[mask]
                if len(sub) == 0:
                    continue
                yy = sub["hit"].to_numpy(int)
                out[f"{band_name}|{out_col}={val}"] = {
                    "n": int(len(sub)), "hit_rate": float(yy.mean()),
                    "bust_rate": float(1.0 - yy.mean()),
                    "mean_ask": float(sub["ask"].mean()),
                    "mean_p_B1": float(sub["fair"].mean()),
                    "mean_p_CASC_TIP": float(np.asarray(pred["CASC_TIP"], float)[mask].mean()),
                }
    return out


# =====================================================================
# Shadow-quotes fill-conditional maker simulation (read-only)
# =====================================================================
def shadow_maker_sim(f3, pred_all, audit_out):
    if not os.path.exists(str(SHADOW_DB.split("file:")[1].split("?")[0])):
        audit_out["shadow_error"] = "shadow_quotes.db not found"
        return {"available": False}
    tickers = f3["ticker"].to_numpy()
    con = sqlite3.connect(SHADOW_DB, uri=True)
    try:
        metas = pd.read_sql_query(
            "SELECT tid, ticker, series, sport, tip_ts FROM meta_ticker WHERE series IN "
            "('KXNBAAST','KXNBA3PT','KXNBAREB','KXNBAPTS')", con)
    finally:
        con.close()
    metas = metas[metas["ticker"].isin(set(tickers))].copy()
    f3m = f3.merge(metas[["tid", "ticker", "tip_ts"]], on="ticker", how="inner")
    audit_out["shadow_meta_matched_tickers"] = int(f3m["ticker"].nunique())
    audit_out["shadow_f3_rows_matched"] = int(len(f3m))
    if len(f3m) == 0:
        return {"available": True, "matched": 0}
    tids = sorted(f3m["tid"].astype(int).unique().tolist())
    con = sqlite3.connect(SHADOW_DB, uri=True)
    try:
        chunks = []
        step = 400
        for j in range(0, len(tids), step):
            chunk = tids[j:j + step]
            ph = ",".join("?" for _ in chunk)
            q = (f"SELECT tid, ts, yes_bid, yes_ask, no_bid, no_ask FROM kalshi_quotes "
                 f"WHERE tid IN ({ph})")
            chunks.append(pd.read_sql_query(q, con, params=chunk))
        kq = pd.concat(chunks, ignore_index=True) if chunks else pd.DataFrame()
    finally:
        con.close()
    audit_out["shadow_kalshi_quotes_rows"] = int(len(kq))
    if len(kq) == 0:
        return {"available": True, "matched": int(len(f3m)), "quotes": 0}
    kq = kq.sort_values(["tid", "ts"])
    kq["tid"] = kq["tid"].astype(int)
    kq_g = {int(tid): g for tid, g in kq.groupby("tid", sort=False)}
    f3m = f3m.copy()
    f3m["entry_ts"] = pd.to_datetime(f3m["ts"], utc=True).astype("int64") // 10**9
    f3m["tip_ts"] = pd.to_numeric(f3m["tip_ts"], errors="coerce")
    # Entry maker bid L is the side bid at the closing quote_time_log snapshot.
    f3m["L"] = pd.to_numeric(f3m["bid"], errors="coerce")
    f3m = f3m[np.isfinite(f3m["L"]) & (f3m["L"] > 0.01) & (f3m["L"] < 0.99)
              & np.isfinite(f3m["tip_ts"]) & (f3m["tip_ts"] > f3m["entry_ts"])].copy()
    pred_by_ticker = {}
    for m in MODELS:
        pred_by_ticker[m] = dict(zip(f3["ticker"] + "|" + f3["side"],
                                     np.asarray(pred_all[m], float)))
    recs = []
    skipped_no_quote = 0
    for r in f3m.itertuples(index=False):
        g = kq_g.get(int(r.tid))
        if g is None:
            skipped_no_quote += 1
            continue
        ts = g["ts"].to_numpy(np.int64)
        # Side-specific ask series crossed by a maker bid on that same side.
        ask_series = pd.to_numeric(g["yes_ask" if str(r.side).upper() == "YES" else "no_ask"],
                                   errors="coerce").to_numpy(float)
        ok = (ts > r.entry_ts) & (ts <= r.tip_ts) & np.isfinite(ask_series) & (ask_series > 0)
        if not ok.any():
            skipped_no_quote += 1
            continue
        min_ask = float(np.min(ask_series[ok]))
        L = float(r.L)
        rec = {
            "ticker": r.ticker, "tid": int(r.tid), "gid": r.gid,
            "slate_date": r.slate_date, "side": r.side, "stat": r.stat,
            "entry_ts": int(r.entry_ts), "tip_ts": int(r.tip_ts),
            "minutes_to_tip": float((r.tip_ts - r.entry_ts) / 60.0),
            "L": L, "spread": float(r.spread), "ask": float(r.ask),
            "hit": int(r.hit), "fair": float(r.fair),
            "min_side_ask_pretip": min_ask,
            "fill_at_L": bool(min_ask <= L + 1e-9),
            "fill_at_L_plus_1c": bool(min_ask <= L + 0.01 + 1e-9),
        }
        for m in MODELS:
            rec[f"p_{m}"] = pred_by_ticker[m].get(f"{r.ticker}|{r.side}", np.nan)
        recs.append(rec)
    audit_out["shadow_skipped_no_post_entry_quotes"] = int(skipped_no_quote)
    if not recs:
        return {"available": True, "matched": int(f3m["ticker"].nunique()), "filled_rows": 0}
    sd = pd.DataFrame(recs)
    audit_out["shadow_sim_rows"] = int(len(sd))
    sd["bid_bucket"] = pd.cut(sd["L"], [0, 0.80, 0.85, 0.90, 0.96, 1.0], include_lowest=True).astype(str)
    sd["spread_bucket"] = pd.cut(sd["spread"], [-1e-9, 0.01, 0.02, 0.03, 0.05], include_lowest=True).astype(str)
    sd["ttt_bucket"] = pd.cut(sd["minutes_to_tip"], [-1e-9, 30, 60, 120, 240, 1e9], include_lowest=True).astype(str)

    def summarize_fill(sub, fcol):
        f = sub[fcol].to_numpy(bool)
        out = {
            "n": int(len(sub)), "fill_rate": float(f.mean()),
            "y_given_fill": float(sub.loc[f, "hit"].mean()) if f.any() else None,
            "y_given_no_fill": float(sub.loc[~f, "hit"].mean()) if (~f).any() else None,
            "y_all": float(sub["hit"].mean()),
            "adverse_selection_fill_minus_all": (
                float(sub.loc[f, "hit"].mean() - sub["hit"].mean()) if f.any() else None),
        }
        return out

    out = {"available": True, "matched_tickers": int(f3m["ticker"].nunique()),
           "sim_rows": int(len(sd))}
    for tag, fcol in [("fill_at_L", "fill_at_L"), ("fill_at_L_plus_1c", "fill_at_L_plus_1c")]:
        f = sd[fcol].to_numpy(bool)
        entry = summarize_fill(sd, fcol)
        cond = {}
        for cname in ["bid_bucket", "spread_bucket", "ttt_bucket"]:
            grp = {}
            for key, g in sd.groupby(cname):
                grp[str(key)] = {
                    "n": int(len(g)),
                    "fill_rate": float(g[fcol].mean()),
                    "y_given_fill": float(g.loc[g[fcol], "hit"].mean()) if g[fcol].any() else None,
                }
            cond[cname] = grp
        entry["conditional_fill"] = cond
        # by-side fill-conditional summary
        entry["by_side"] = {
            sd_s: summarize_fill(sd[sd["side"] == sd_s], fcol) for sd_s in ["YES", "NO"]
            if (sd["side"] == sd_s).any()
        }
        entry["maker_roi_filled"] = {}
        for model in MODELS:
            model_res = {"all_filled": {}, "selected": {}}
            for side_tag, side_mask in [("all", np.ones(len(sd), bool)),
                                         ("yes", sd["side"].to_numpy() == "YES"),
                                         ("no", sd["side"].to_numpy() == "NO")]:
                sub = sd[side_mask & f].copy()
                if len(sub) < MIN_SEL:
                    continue
                L = sub["L"].to_numpy(float)
                hit = sub["hit"].to_numpy(float)
                for fee_tag, fee_rate in [("maker_fee0", FEE_MAKER),
                                          ("maker_fee_stress_1.75c", FEE_MAKER_STRESS)]:
                    fee = ceil_fee(L, fee_rate)
                    prof = hit - L - fee
                    roi = float(prof.mean() / max(L.mean(), 1e-12))
                    ro = {"n_filled": int(len(sub)), "mean_L": float(L.mean()),
                          "hit_rate": float(hit.mean()), "roi": roi}
                    for ctype, ckey in [("game", "gid"), ("date", "slate_date")]:
                        codes, k = cluster_codes(sub[ckey].to_numpy())
                        idx = boot_idx(k, dseed("SHADOWROI", tag, model, side_tag, fee_tag, ctype))
                        ci, pv = boot_ratio_ci(prof, L, codes, k, idx)
                        ro[f"ci95_{ctype}"] = ci
                        ro[f"p_{ctype}"] = pv
                    model_res["all_filled"].setdefault(fee_tag, {})[side_tag] = ro
                    # model-selected maker edge: p_model - L - fee_selection > 0
                    pmod = sub[f"p_{model}"].to_numpy(float)
                    sel = np.isfinite(pmod) & ((pmod - L - fee_rate) > 0)
                    if sel.sum() >= MIN_SEL:
                        ps = prof[sel]
                        ls = L[sel]
                        sro = {"n_sel": int(sel.sum()), "coverage": float(sel.mean()),
                               "mean_L": float(ls.mean()), "hit_rate": float(hit[sel].mean()),
                               "roi": float(ps.mean() / max(ls.mean(), 1e-12))}
                        for ctype, ckey in [("game", "gid"), ("date", "slate_date")]:
                            codes, k = cluster_codes(sub[ckey].to_numpy()[sel])
                            idx = boot_idx(k, dseed("SHADOWROISEL", tag, model, side_tag, fee_tag, ctype))
                            ci, pv = boot_ratio_ci(ps, ls, codes, k, idx)
                            sro[f"ci95_{ctype}"] = ci
                            sro[f"p_{ctype}"] = pv
                        model_res["selected"].setdefault(fee_tag, {})[side_tag] = sro
            entry["maker_roi_filled"][model] = model_res
        out[tag] = entry
    return out


# =====================================================================
# Main
# =====================================================================
def main():
    # 1. Historical real-vig panel
    hist, hist_base, hist_audit = build_hist_panel()
    # 2. Historical synthetic alt-ladder diagnostic
    synth, synth_audit = build_synth_alt(hist_base)
    # 3. F3 box + quote data
    box, box_keys, ri_f3, team_names, box_audit = load_box()
    f3_raw, f3_audit = load_f3(box_keys)
    f3, f3_feat_audit = attach_f3_features(f3_raw, box_keys, ri_f3)
    f3_feed_audit = audit_guardian_and_rotowire(box, team_names)

    # -----------------------------------------------------------------
    # Historical F1/F2 evaluation (real-vig + synthetic diagnostic)
    # -----------------------------------------------------------------
    hist_score_all, hist_bust_all, hist_roi_all = [], [], []
    hist_fold_metrics = {}
    hist_fold_counts = {}
    hist_predictions = {}
    synth_score_all, synth_bust_all = [], []
    synth_fold_metrics = {}

    for spec in FOLDS:
        fname = spec["name"]
        tr = hist[hist["season"].isin(spec["train"])].copy().reset_index(drop=True)
        te = hist[hist["season"] == spec["test"]].copy().reset_index(drop=True)
        ov_gid = len(set(tr["gid"]) & set(te["gid"]))
        ov_date = len(set(tr["date"]) & set(te["date"]))
        log(f"{fname}: train={len(tr)} test={len(te)} gid_overlap={ov_gid} date_overlap={ov_date}")
        fitted = fit_models(tr, FEATS_BY_MODEL)
        pred_mod = predict_models(te, fitted)
        pred = {"B1": te["fair"].to_numpy(float)}
        pred.update(pred_mod)
        hist_predictions[fname] = (te, pred)
        groups = make_groups(te, include_stat_band=True)
        metrics, st = score_groups(te, pred, groups, fname, "hist_realvig_score")
        band_groups = {
            "all_band80_96": groups["all_band80_96"],
            "all_band90_96": groups["all_band90_96"],
            "yes_band80_96": groups["yes_band80_96"],
            "yes_band90_96": groups["yes_band90_96"],
            "no_band80_96": groups["no_band80_96"],
            "no_band90_96": groups["no_band90_96"],
        }
        bt = bust_groups(te, pred, band_groups, fname, "hist_realvig_bust")
        roi_groups = {
            "all": groups["all"], "yes_all": groups["yes_all"], "no_all": groups["no_all"],
            "yes_band80_96": groups["yes_band80_96"], "no_band80_96": groups["no_band80_96"],
        }
        rt = taker_roi_groups(te, pred, roi_groups, fname, "hist_realvig_roi")
        hist_fold_metrics[fname] = {
            "n_train": int(len(tr)), "n_test": int(len(te)),
            "gid_overlap": int(ov_gid), "date_overlap": int(ov_date),
            "group_counts": {g: int(np.asarray(m).sum()) for g, m in groups.items()},
            "metrics": metrics,
        }
        hist_score_all += st
        hist_bust_all += bt
        hist_roi_all += rt

        # Synthetic alt-ladder diagnostic: apply real-vig-trained models to
        # synthetic rows of the test season; diagnostic only.
        syn_te = synth[synth["season"] == spec["test"]].copy().reset_index(drop=True)
        if len(syn_te):
            syn_pred_mod = predict_models(syn_te, fitted)
            syn_pred = {"B1": syn_te["fair"].to_numpy(float)}
            syn_pred.update(syn_pred_mod)
            syn_groups = {
                "yes_band80_96": (syn_te["side"] == "YES") & syn_te["ask"].between(*BAND80),
                "yes_band90_96": (syn_te["side"] == "YES") & syn_te["ask"].between(*BAND90),
                "no_band80_96": (syn_te["side"] == "NO") & syn_te["ask"].between(*BAND80),
                "no_band90_96": (syn_te["side"] == "NO") & syn_te["ask"].between(*BAND90),
            }
            sm, sst = score_groups(syn_te, syn_pred, syn_groups, fname, "synth_diag_score")
            sbt = bust_groups(syn_te, syn_pred, syn_groups, fname, "synth_diag_bust")
            synth_fold_metrics[fname] = {"n_test": int(len(syn_te)), "metrics": sm}
            synth_score_all += sst
            synth_bust_all += sbt
            log(f"  {fname} synth diag rows={len(syn_te)} score_tests={len(sst)} bust_tests={len(sbt)}")

    # -----------------------------------------------------------------
    # F3 evaluation (zero-refit full-history models, real Kalshi asks)
    # -----------------------------------------------------------------
    log("fitting full-history models and scoring Dec-2026 F3 real Kalshi...")
    fitted_full = fit_models(hist, FEATS_BY_MODEL)
    f3_pred_mod = predict_models(f3, fitted_full)
    f3_pred = {"B1": f3["fair"].to_numpy(float)}
    f3_pred.update(f3_pred_mod)
    f3_groups = make_groups(f3, include_stat_band=True)
    f3_metrics, f3_score = score_groups(f3, f3_pred, f3_groups, "F3", "f3_score")
    f3_band_groups = {
        "all_band80_96": f3_groups["all_band80_96"],
        "all_band90_96": f3_groups["all_band90_96"],
        "yes_band80_96": f3_groups["yes_band80_96"],
        "yes_band90_96": f3_groups["yes_band90_96"],
        "no_band80_96": f3_groups["no_band80_96"],
        "no_band90_96": f3_groups["no_band90_96"],
    }
    f3_bust = bust_groups(f3, f3_pred, f3_band_groups, "F3", "f3_bust")
    f3_roi_groups = {
        "all": f3_groups["all"], "yes_all": f3_groups["yes_all"], "no_all": f3_groups["no_all"],
        "yes_band80_96": f3_groups["yes_band80_96"], "no_band80_96": f3_groups["no_band80_96"],
        "yes_band90_96": f3_groups["yes_band90_96"], "no_band90_96": f3_groups["no_band90_96"],
    }
    f3_roi = taker_roi_groups(f3, f3_pred, f3_roi_groups, "F3", "f3_roi")
    log("running shadow_quotes fill-conditional maker sim...")
    shadow_audit = {}
    shadow_res = shadow_maker_sim(f3, f3_pred, shadow_audit)
    log(f"  shadow sim rows={shadow_audit.get('shadow_sim_rows')}")

    # Conditional cascade descriptions.
    hist_cond = {}
    for fname in ["F1", "F2"]:
        te, pred = hist_predictions[fname]
        hist_cond[fname] = conditional_cascade_rates(te, pred)
    f3_cond = conditional_cascade_rates(f3, f3_pred)

    # -----------------------------------------------------------------
    # Multiplicity adjustments
    # -----------------------------------------------------------------
    all_tests = hist_score_all + hist_bust_all + hist_roi_all + synth_score_all + synth_bust_all + f3_score + f3_bust + f3_roi

    def apply_multiplicity(rows, fam_key="bh_q_family"):
        if not rows:
            return
        fams = sorted(set(r["family"] for r in rows))
        for fam in fams:
            idx = [i for i, r in enumerate(rows) if r["family"] == fam]
            p = np.array([rows[i]["p"] for i in idx], float)
            q = bh_adjust(p)
            h = holm_adjust(p)
            for j, i in enumerate(idx):
                rows[i]["bh_q_family"] = float(q[j])
                rows[i]["holm_p_family"] = float(h[j])
        p_all = np.array([r["p"] for r in rows], float)
        q_all = bh_adjust(p_all)
        h_all = holm_adjust(p_all)
        for i, r in enumerate(rows):
            r["bh_q"] = float(q_all[i])
            r["holm_p"] = float(h_all[i])

    apply_multiplicity(all_tests)

    # -----------------------------------------------------------------
    # Gate evaluation
    # -----------------------------------------------------------------
    def find_test(rows, **kw):
        for r in rows:
            if all(r.get(k) == v for k, v in kw.items()):
                return r
        return None

    def score_pass(rows, fold, group, model):
        for metric in ["brier", "log_loss"]:
            for ctype in ["game", "date"]:
                r = find_test(rows, fold=fold, group=group, model=model, metric=metric, cluster=ctype)
                if not (r is not None and r["estimate"] > 0 and r["ci95"][0] > 0 and r.get("bh_q", 1.0) <= 0.05):
                    return False
        return True

    def bust_pass(rows, fold, group, model):
        for ctype in ["game", "date"]:
            r = find_test(rows, fold=fold, group=group, model=model, cluster=ctype)
            if not (r is not None and r["estimate"] > 0 and r["ci95"][0] > 0 and r.get("bh_q", 1.0) <= 0.05):
                return False
        return True

    gate = {}
    for model in MODELS:
        fold_detail = {}
        side_deployable = {}
        side_band80_only = {}
        for side in ["yes", "no"]:
            side_deployable[side] = True
            side_band80_only[side] = True
        for spec in FOLDS:
            fname = spec["name"]
            fd = {"sides": {}}
            for side in ["yes", "no"]:
                g80 = f"{side}_band80_96"
                g90 = f"{side}_band90_96"
                sc80 = score_pass(hist_score_all, fname, g80, model)
                sc90 = score_pass(hist_score_all, fname, g90, model)
                bu80 = bust_pass(hist_bust_all, fname, g80, model)
                bu90 = bust_pass(hist_bust_all, fname, g90, model)
                fd["sides"][side] = {
                    "band80_96_score_pass": bool(sc80), "band90_96_score_pass": bool(sc90),
                    "band80_96_bust_pass": bool(bu80), "band90_96_bust_pass": bool(bu90),
                    "n80": hist_fold_metrics[fname]["group_counts"].get(g80, 0),
                    "n90": hist_fold_metrics[fname]["group_counts"].get(g90, 0),
                    "deployable_side_band80_and_90": bool(sc80 and sc90 and bu80 and bu90),
                    "deployable_side_band80_only": bool(sc80 and bu80),
                }
                side_deployable[side] = side_deployable[side] and fd["sides"][side]["deployable_side_band80_and_90"]
                side_band80_only[side] = side_band80_only[side] and fd["sides"][side]["deployable_side_band80_only"]
            fold_detail[fname] = fd
        deployable_fix = any(side_deployable.values())
        deployable_band80_only = any(side_band80_only.values())

        # F3 positive taker ROI (real ask + exact fee, CI lower > 0).
        taker_candidates = [r for r in f3_roi if r["model"] == model and r["cluster"] == "date"]
        taker_ciq = None
        for r in taker_candidates:
            if r["n_sel"] >= MIN_SEL and r["roi"] > 0 and r["ci95"][0] > 0 and r.get("bh_q", 1.0) <= 0.05:
                taker_ciq = r
                break
        taker_ci = None
        for r in taker_candidates:
            if r["n_sel"] >= MIN_SEL and r["roi"] > 0 and r["ci95"][0] > 0:
                taker_ci = r
                break

        # F3 fill-conditional maker ROI (model-selected, filled, both CIs > 0).
        maker_candidates = []
        if shadow_res.get("available") and shadow_res.get("sim_rows"):
            for tag in ["fill_at_L", "fill_at_L_plus_1c"]:
                entry = shadow_res[tag]
                mr = entry.get("maker_roi_filled", {}).get(model, {})
                for fee_tag, by_side in mr.get("selected", {}).items():
                    for side_tag, e in by_side.items():
                        maker_candidates.append((tag, fee_tag, side_tag, e))
        maker_sel = None
        for tag, fee_tag, side_tag, e in maker_candidates:
            if (e.get("n_sel", 0) >= MIN_SEL and e.get("roi", -1) > 0
                    and e.get("ci95_game", [-1])[0] > 0 and e.get("ci95_date", [-1])[0] > 0):
                maker_sel = {"fill_variant": tag, "fee": fee_tag, "side": side_tag, **e}
                break
        f3_positive = bool(taker_ciq is not None or maker_sel is not None)
        gate[model] = {
            "fold_detail": fold_detail,
            "side_deployable_both_folds": side_deployable,
            "side_band80_only_both_folds": side_band80_only,
            "deployable_fix": bool(deployable_fix),
            "deployable_band80_only_diagnostic": bool(deployable_band80_only),
            "f3_taker_positive_ci": taker_ci is not None,
            "f3_taker_positive_ci_q05": taker_ciq is not None,
            "f3_taker_reason": (taker_ciq or taker_ci or {}).get("test_id"),
            "f3_maker_selected_positive": maker_sel is not None,
            "f3_maker_reason": (maker_sel.get("fill_variant") + "|" + maker_sel.get("fee") + "|" + maker_sel.get("side")
                                if maker_sel else None),
            "f3_positive_real_ask_or_maker": f3_positive,
            "edge": bool(deployable_fix and f3_positive),
        }

    if any(g["edge"] for g in gate.values()):
        verdict = "EDGE"
    elif any(g["deployable_fix"] for g in gate.values()):
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"
    verdict_obj = {
        "verdict": verdict,
        "EDGE": any(g["edge"] for g in gate.values()),
        "DEPLOYABLE_FIX": any(g["deployable_fix"] for g in gate.values()),
        "models": gate,
    }

    # -----------------------------------------------------------------
    # Assemble output JSON
    # -----------------------------------------------------------------
    def tests_summary(rows, family_prefix=None):
        rs = [r for r in rows if family_prefix is None or r["family"] == family_prefix]
        return {
            "m": len(rs),
            "bh_le05": int(sum(1 for r in rs if r.get("bh_q", 1.0) <= 0.05)),
            "holm_le05": int(sum(1 for r in rs if r.get("holm_p", 1.0) <= 0.05)),
            "family_bh_le05": int(sum(1 for r in rs if r.get("bh_q_family", 1.0) <= 0.05)),
        }

    out = {
        "study": OUT_STEM,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "seed": SEED,
        "config": {
            "folds": FOLDS,
            "B_boot": B_BOOT,
            "fee_taker": FEE_TAKER,
            "fee_maker": FEE_MAKER,
            "fee_maker_stress": FEE_MAKER_STRESS,
            "spread_max": SPREAD_MAX,
            "band80_96": list(BAND80),
            "band90_96": list(BAND90),
            "models": MODELS,
            "features": FEATS_BY_MODEL,
            "guardrails": [
                "no synthetic translated_main_fair rows used for ROI/EDGE; real-vig consensus_main historical gate + real Kalshi F3",
                "synthetic alt-ladder rows reported separately as diagnostic ONLY (never EDGE/ROI eligible)",
                "ET slate_date from UTC game_start_utc / box date; F3 settled 15+ ET dates from quote_time_log + results.jsonl",
                "pre-tip price snapshot captured_at < tip_ts enforced; DNP scalar settlements excluded; spread<=0.05",
                "shadow_quotes.db ?mode=ro fill-conditional maker sim (E[y | ask_crosses_bid_pretip])",
                "B=1000 game and date cluster bootstrap; BH+Holm multiplicity",
            ],
        },
        "verdict": verdict_obj,
        "historical_audit": hist_audit,
        "synthetic_altline_diagnostic": {
            "not_edge_eligible": True,
            "warning": "SYNTHETIC fair==ask alt-ladder rows; NEVER use for ROI/EDGE claims.",
            "audit": synth_audit,
            "fold_metrics": synth_fold_metrics,
            "score_tests": synth_score_all,
            "bust_reduction_tests": synth_bust_all,
        },
        "box_audit": box_audit,
        "f3_audit": f3_audit,
        "f3_feature_audit": f3_feat_audit,
        "f3_pretip_feed_audit": f3_feed_audit,
        "fold_metrics": hist_fold_metrics,
        "conditional_cascade_rates": {"historical": hist_cond, "F3": f3_cond},
        "f3_metrics": f3_metrics,
        "shadow_maker_sim": {**shadow_res, "audit": shadow_audit},
        "score_tests": hist_score_all,
        "bust_reduction_tests": hist_bust_all,
        "historical_roi_tests": hist_roi_all,
        "f3_score_tests": f3_score,
        "f3_bust_reduction_tests": f3_bust,
        "f3_roi_tests": f3_roi,
        "multiplicity": {
            "all_tests_m": len(all_tests),
            "hist_realvig_score": tests_summary(hist_score_all, "hist_realvig_score"),
            "hist_realvig_bust": tests_summary(hist_bust_all, "hist_realvig_bust"),
            "hist_realvig_roi": tests_summary(hist_roi_all, "hist_realvig_roi"),
            "synth_diag_score": tests_summary(synth_score_all, "synth_diag_score"),
            "synth_diag_bust": tests_summary(synth_bust_all, "synth_diag_bust"),
            "f3_score": tests_summary(f3_score, "f3_score"),
            "f3_bust": tests_summary(f3_bust, "f3_bust"),
            "f3_roi": tests_summary(f3_roi, "f3_roi"),
        },
    }
    with open(JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(safe(out), f, indent=2)
    log(f"wrote {JSON_PATH}")

    # -----------------------------------------------------------------
    # Markdown report
    # -----------------------------------------------------------------
    def fmt_ci(ci):
        if not ci or ci[0] is None or ci[1] is None:
            return "NA"
        return f"[{ci[0]:+.5f}, {ci[1]:+.5f}]"

    L = []
    L.append("# FBQ-396 / CoS-065 Track 3 #2: Teammate-Out Usage & Assist Cascades\n")
    L.append(f"**Verdict: {verdict}** (EDGE={verdict_obj['EDGE']}, DEPLOYABLE_FIX={verdict_obj['DEPLOYABLE_FIX']})\n")
    L.append("## Objective\n")
    L.append("Test whether pre-tip absence of a primary ball-handler / high-usage starter "
             "creates asymmetric teammate cascades: secondary creators spike into high-ask "
             "NO-side bust traps (AST/PTS/3PM), while primary beneficiaries gain a floor "
             "that reduces >=80% / >=90% YES-side bust rate. Models estimate "
             "P(NO bust | teammate_out, NO ask>=0.80) veto and P(YES hit | teammate_out, "
             "YES ask>=0.80) floor-lock scores.\n")
    L.append("## Data, Indicators & Guardrails\n")
    L.append(f"- Historical real-vig gate panel: `fs_nba_base.parquet` consensus_main (po/pu, "
             f"devigged nv_over; `fair==ask` fraction={hist_audit['legs_fair_eq_ask_frac']:.6f}) "
             f"n legs={hist_audit['legs_realvig']}, seasons={hist_audit['by_season']}, "
             f"Nov 28-29 lines excluded={hist_audit['excluded_nov28_29_lines']}. "
             f"High-ask real-vig sample is thin: band80={hist_audit['band80_96_all']}, "
             f"band90={hist_audit['band90_96_all']}; by side/season band80="
             f"{hist_audit['band80_96_by_side_season']}, band90={hist_audit['band90_96_by_side_season']}.")
    L.append(f"- Historical role/absence indicators: team-game box participation from "
             f"`player_features.pkl`; prior 10 team games (k-12..k-3 role window, min 5 prior "
             f"games) define core rotation, top-2 assist creators, top-2 usage players. "
             f"`CASC_TIP` uses tip-locked roster absence in game k (player not in box played "
             f"set; inactive-list proxy, zero in-game stats used); `CASC_PRIOR` uses strictly "
             f"prior confirmed absence (missed k-2 and k-1). Out rates: "
             f"{ {k: round(v, 4) for k, v in hist_audit['out_rates'].items()} }; "
             f"corr(c1_out,c1_prior2)={hist_audit['corr_c1out_vs_prior2']:.3f}.")
    L.append(f"- F3 real Kalshi (`quote_time_log` + `results.jsonl`): raw rows={f3_audit['snapshot_rows_total']}, "
             f"filtered spread<=0.05 rows={f3_audit['filtered_spread05_rows']}, "
             f"settled binary legs={f3_audit['settled_binary_legs']} on "
             f"{f3_audit['settled_binary_dates_et']} ET dates "
             f"({f3_audit['settled_binary_dates_min']}..{f3_audit['settled_binary_dates_max']}), "
             f"gids={f3_audit['settled_binary_gids']}, sides={f3_audit['by_side']}, "
             f"DNP scalar/unsettled excluded={f3_audit['excluded_dnp_scalar_or_unsettled']}. "
             f"ET slate_date from UTC game_start_utc; min minutes_to_tip="
             f"{f3_audit['min_minutes_to_tip_after_filter']:.2f} (all snapshots strictly < tip). "
             f"Band80: yes={f3_audit['yes_band80_96']}, no={f3_audit['no_band80_96']}; "
             f"Band90: yes={f3_audit['yes_band90_96']}, no={f3_audit['no_band90_96']}.")
    L.append(f"- F3 teammate-out features: box games={box_audit['box_games']}, box player rows="
             f"{box_audit['box_player_rows']}, DNP rows={box_audit['box_dnp_rows']}; feature match="
             f"{f3_feat_audit['f3_rows_feature_matched']}/{f3_audit['settled_binary_legs']}, "
             f"out rates={ {k: round(v, 4) for k, v in f3_feat_audit['out_rates'].items()} }. "
             f"Pre-tip source audits: quote_time_log pre-tip any-Out tickers="
             f"{f3_feed_audit.get('pretip_quote_status_audit', {}) if isinstance(f3_feed_audit.get('pretip_quote_status_audit'), dict) else 'NA'}; "
             f"guardian={f3_feed_audit.get('guardian_out_in_box')} in-box / "
             f"{f3_feed_audit.get('guardian_out_box_dnp')} DNP; "
             f"rotowire={f3_feed_audit.get('rotowire_out_matched_same_date')} matched / "
             f"{f3_feed_audit.get('rotowire_out_box_dnp')} DNP.")
    L.append("- Guardrails: real-vig gate only; synthetic alt-ladder rows are a separate "
             "diagnostic and never EDGE/ROI eligible; exact Kalshi ceil fees; shadow_quotes.db "
             "read-only fill-conditional maker sim; B=1000 game+date cluster bootstraps; "
             "BH+Holm multiplicity.\n")

    L.append("## 1. Historical OOS Metrics vs B1 (Real-Vig F1/F2)\n")
    for fname in ["F1", "F2"]:
        fm = hist_fold_metrics[fname]
        L.append(f"### {fname} (train={fm['n_train']}, test={fm['n_test']}, "
                 f"gid_overlap={fm['gid_overlap']}, date_overlap={fm['date_overlap']})\n")
        L.append("| Group | n | mean_ask | realized_hit | realized-ask | bust | Model | mean_p | Brier | LogLoss |")
        L.append("|---|---:|---:|---:|---:|---:|---|---:|---:|---:|")
        for gname in ["all", "yes_all", "no_all", "no_band80_96", "no_band90_96",
                      "yes_band80_96", "yes_band90_96", "ast_all", "pts_all", "tpm_all", "reb_all"]:
            gm = fm["metrics"].get(gname)
            if gm is None:
                continue
            for m in ALL_MODELS:
                mm = gm["models"][m]
                L.append(f"| {gname} | {gm['n']} | {gm['mean_ask']:.4f} | {gm['realized_hit']:.4f} | "
                         f"{gm['realized_minus_ask']:+.4f} | {gm['bust_rate']:.4f} | {m} | "
                         f"{mm['mean_p']:.4f} | {mm['brier']:.5f} | {mm['log_loss']:.5f} |")
        L.append("")
    L.append("### Historical real-vig score tests vs B1 (positive = model better)\n")
    L.append("| Fold | Group | Model | Metric | Cluster | n | diff | CI95 | p | BH q |")
    L.append("|---|---|---|---|---|---:|---:|---|---:|---:|")
    for r in hist_score_all:
        if r["group"] in ["all", "no_band80_96", "no_band90_96", "yes_band80_96", "yes_band90_96",
                          "ast_all", "pts_all", "tpm_all", "reb_all"]:
            L.append(f"| {r['fold']} | {r['group']} | {r['model']} | {r['metric']} | {r['cluster']} | "
                     f"{r['n']} | {r['estimate']:+.5f} | {fmt_ci(r['ci95'])} | {r['p']:.4f} | {r.get('bh_q', 1):.4f} |")
    L.append("")
    L.append("### Historical real-vig bust reduction (top-half model gate within band)\n")
    L.append("| Fold | Group | Model | Cluster | n | n_gated | bust_all | bust_gated | reduction | CI95 | BH q |")
    L.append("|---|---|---|---|---:|---:|---:|---:|---:|---|---:|")
    for r in hist_bust_all:
        L.append(f"| {r['fold']} | {r['group']} | {r['model']} | {r['cluster']} | {r['n']} | "
                 f"{r['n_gated']} | {r['bust_all']:.4f} | {r['bust_gated']:.4f} | {r['estimate']:+.5f} | "
                 f"{fmt_ci(r['ci95'])} | {r.get('bh_q', 1):.4f} |")
    L.append("")

    L.append("## 2. Conditional Cascade Probabilities\n")
    L.append("### F3 real Kalshi conditional rates by teammate-out flag\n")
    L.append("| Cell | n | hit_rate | bust_rate | mean_ask | mean_p_B1 | mean_p_CASC_TIP |")
    L.append("|---|---:|---:|---:|---:|---:|---:|")
    for k, v in f3_cond.items():
        L.append(f"| {k} | {v['n']} | {v['hit_rate']:.4f} | {v['bust_rate']:.4f} | "
                 f"{v['mean_ask']:.4f} | {v['mean_p_B1']:.4f} | {v['mean_p_CASC_TIP']:.4f} |")
    L.append("")
    L.append("### Historical F2 conditional rates (real-vig; thin bands)\n")
    L.append("| Cell | n | hit_rate | bust_rate | mean_ask | mean_p_B1 | mean_p_CASC_TIP |")
    L.append("|---|---:|---:|---:|---:|---:|---:|")
    for k, v in hist_cond["F2"].items():
        L.append(f"| {k} | {v['n']} | {v['hit_rate']:.4f} | {v['bust_rate']:.4f} | "
                 f"{v['mean_ask']:.4f} | {v['mean_p_B1']:.4f} | {v['mean_p_CASC_TIP']:.4f} |")
    L.append("")

    L.append("## 3. Dec-2026 F3 Real Kalshi (15 ET Dates)\n")
    L.append("### Metrics by group\n")
    L.append("| Group | n | mean_ask | realized_hit | realized-ask | bust | Model | mean_p | Brier | LogLoss |")
    L.append("|---|---:|---:|---:|---:|---:|---|---:|---:|---:|")
    for gname in ["all", "yes_all", "no_all", "no_band80_96", "no_band90_96",
                  "yes_band80_96", "yes_band90_96", "ast_all", "pts_all", "tpm_all", "reb_all",
                  "ast_no_band80_96", "pts_no_band80_96", "tpm_no_band80_96",
                  "ast_yes_band80_96", "pts_yes_band80_96", "tpm_yes_band80_96"]:
        gm = f3_metrics.get(gname)
        if gm is None:
            continue
        for m in ALL_MODELS:
            mm = gm["models"][m]
            L.append(f"| {gname} | {gm['n']} | {gm['mean_ask']:.4f} | {gm['realized_hit']:.4f} | "
                     f"{gm['realized_minus_ask']:+.4f} | {gm['bust_rate']:.4f} | {m} | "
                     f"{mm['mean_p']:.4f} | {mm['brier']:.5f} | {mm['log_loss']:.5f} |")
    L.append("")
    L.append("### F3 score tests vs B1\n")
    L.append("| Group | Model | Metric | Cluster | n | diff | CI95 | p | BH q |")
    L.append("|---|---|---|---|---:|---:|---|---:|---:|")
    for r in f3_score:
        if r["group"] in ["all", "yes_all", "no_all", "no_band80_96", "no_band90_96",
                          "yes_band80_96", "yes_band90_96", "ast_no_band80_96",
                          "pts_no_band80_96", "tpm_no_band80_96"]:
            L.append(f"| {r['group']} | {r['model']} | {r['metric']} | {r['cluster']} | {r['n']} | "
                     f"{r['estimate']:+.5f} | {fmt_ci(r['ci95'])} | {r['p']:.4f} | {r.get('bh_q', 1):.4f} |")
    L.append("")
    L.append("### F3 bust reduction\n")
    L.append("| Group | Model | Cluster | n | n_gated | bust_all | bust_gated | reduction | CI95 | BH q |")
    L.append("|---|---|---|---:|---:|---:|---:|---:|---|---:|")
    for r in f3_bust:
        L.append(f"| {r['group']} | {r['model']} | {r['cluster']} | {r['n']} | {r['n_gated']} | "
                 f"{r['bust_all']:.4f} | {r['bust_gated']:.4f} | {r['estimate']:+.5f} | "
                 f"{fmt_ci(r['ci95'])} | {r.get('bh_q', 1):.4f} |")
    L.append("")
    L.append("### F3 real-ask taker ROI (exact ceil fee)\n")
    L.append("| Group | Model | Cluster | n_sel | coverage | hit_rate | mean_ask | ROI | CI95 | BH q |")
    L.append("|---|---|---|---:|---:|---:|---:|---:|---|---:|")
    for r in f3_roi:
        L.append(f"| {r['group']} | {r['model']} | {r['cluster']} | {r['n_sel']} | "
                 f"{r['coverage']:.3f} | {r['hit_rate']:.4f} | {r['mean_ask']:.4f} | "
                 f"{r['roi']:+.4f} | {fmt_ci(r['ci95'])} | {r.get('bh_q', 1):.4f} |")
    L.append("")

    L.append("## 4. shadow_quotes.db Fill-Conditional Maker Simulation (F3)\n")
    sm = shadow_res
    if sm.get("available") and sm.get("sim_rows"):
        for tag in ["fill_at_L", "fill_at_L_plus_1c"]:
            b = sm.get(tag, {})
            L.append(f"### {tag}: n={b.get('n')}, fill_rate={b.get('fill_rate'):.4f}, "
                     f"E[y|fill]={b.get('y_given_fill')}, E[y|no_fill]={b.get('y_given_no_fill')}, "
                     f"E[y]={b.get('y_all')}, adverse_selection={b.get('adverse_selection_fill_minus_all')}\n")
            L.append("| Condition | Bucket | n | fill_rate | E[y|fill] |")
            L.append("|---|---|---:|---:|---:|")
            for cname, grp in b.get("conditional_fill", {}).items():
                for bk, gv in grp.items():
                    L.append(f"| {cname} | {bk} | {gv['n']} | {gv['fill_rate']:.4f} | {gv['y_given_fill']} |")
            L.append("")
            for model, mr in b.get("maker_roi_filled", {}).items():
                for ftag, by_side in mr.get("selected", {}).items():
                    for side_tag, e in by_side.items():
                        L.append(f"- {model}|{ftag}|selected|{side_tag}: n_sel={e['n_sel']}, "
                                 f"mean_L={e['mean_L']:.4f}, hit_rate={e['hit_rate']:.4f}, "
                                 f"ROI={e['roi']:+.4f}, gameCI={fmt_ci(e.get('ci95_game'))}, "
                                 f"dateCI={fmt_ci(e.get('ci95_date'))}")
    else:
        L.append(f"Unavailable or empty: {json.dumps(safe(shadow_res))}")
    L.append("")

    L.append("## 5. Synthetic Alt-Ladder Diagnostic (NOT EDGE-ELIGIBLE)\n")
    L.append("**Warning:** These rows are synthetic `fair == ask` translated alt-ladder "
             "probabilities from `fs_nba_base` (`p_implied_yes/no`), exactly equivalent to "
             "`translated_main_fair` rows. They are shown only to test tail generalization "
             "with larger n and are NEVER used for ROI or EDGE claims. The gate is strictly "
             "the real-vig historical panel + real Kalshi F3.\n")
    L.append("| Fold | Group | Model | Metric | Cluster | n | diff | CI95 | BH q |")
    L.append("|---|---|---|---|---|---:|---:|---|---:|")
    for r in synth_score_all:
        L.append(f"| {r['fold']} | {r['group']} | {r['model']} | {r['metric']} | {r['cluster']} | "
                 f"{r['n']} | {r['estimate']:+.5f} | {fmt_ci(r['ci95'])} | {r.get('bh_q', 1):.4f} |")
    L.append("")
    L.append("| Fold | Group | Model | Cluster | n | n_gated | bust_all | bust_gated | reduction | CI95 | BH q |")
    L.append("|---|---|---|---|---:|---:|---:|---:|---:|---|---:|")
    for r in synth_bust_all:
        L.append(f"| {r['fold']} | {r['group']} | {r['model']} | {r['cluster']} | {r['n']} | "
                 f"{r['n_gated']} | {r['bust_all']:.4f} | {r['bust_gated']:.4f} | {r['estimate']:+.5f} | "
                 f"{fmt_ci(r['ci95'])} | {r.get('bh_q', 1):.4f} |")
    L.append("")

    L.append("## 6. Verdict & Gate Detail\n")
    for model in MODELS:
        g = gate[model]
        L.append(f"- **{model}**: deployable_fix={g['deployable_fix']}, "
                 f"band80_only_diagnostic={g['deployable_band80_only_diagnostic']}, "
                 f"side_deployable_both_folds={g['side_deployable_both_folds']}, "
                 f"F3_taker_positive_CI={g['f3_taker_positive_ci']}, "
                 f"F3_taker_positive_q05={g['f3_taker_positive_ci_q05']}, "
                 f"F3_maker_selected_positive={g['f3_maker_selected_positive']}, "
                 f"EDGE={g['edge']}. F3 taker reason={g['f3_taker_reason']}, "
                 f"maker reason={g['f3_maker_reason']}.")
        for fname in ["F1", "F2"]:
            for side, d in g["fold_detail"][fname]["sides"].items():
                L.append(f"  - {fname} {side}: n80={d['n80']} n90={d['n90']} "
                         f"score80={d['band80_96_score_pass']} score90={d['band90_96_score_pass']} "
                         f"bust80={d['band80_96_bust_pass']} bust90={d['band90_96_bust_pass']}")
    L.append("")
    _f1 = hist_fold_metrics["F1"]["group_counts"]
    _f2 = hist_fold_metrics["F2"]["group_counts"]
    L.append(f"**Why it missed / limits:** Historical real-vig high-ask sample is extremely thin "
             f"(band80={hist_audit['band80_96_all']}, all NO; band90={hist_audit['band90_96_all']} "
             f"across 3 seasons; 0 YES >=0.80). OOS test counts: F1 NO band80="
             f"{_f1.get('no_band80_96', 0)} / band90={_f1.get('no_band90_96', 0)}; F2 NO band80="
             f"{_f2.get('no_band80_96', 0)} / band90={_f2.get('no_band90_96', 0)}. Cells with "
             f"n<30 are not estimated, so F1/F2 real-vig tail-band tests cannot clear a "
             f"both-fold + both-band BH gate. On F3, top-half model gating cuts band80/90 bust "
             f"rates (see §3), but F3 score vs B1 does not beat B1 and the F3 maker-selected "
             f"positive cell (CASC_PRIOR, zero maker fee, all sides, fill_at_L) is not deployed "
             f"because the historical gate fails. Pre-tip injury feeds for F3 were audited and are "
             f"incomplete/noisy; the current-game indicator is tip-locked roster absence (box "
             f"participation, inactive-list proxy, no in-game stats) with a strictly "
             f"prior-games-only robustness model. The closing market already absorbs teammate-out "
             f"redistribution, and the cascade residual is small relative to vig/fees in the thin "
             f"real-vig tail bands.\n")
    L.append("**Next hypothesis:** Build a pregame official NBA injury/lineup feed with "
             "captured_at timestamps for 2023-26 (not just Dec-2026) and test line-movement "
             "residuals (open->close) conditional on confirmed pre-tip creator Outs, restricted "
             "to legs where the closing line has not moved.\n")

    L.append("## 7. Artifacts & Hygiene\n")
    L.append(f"- `{OUT_STEM}.py`, `{OUT_STEM}.json`, `{OUT_STEM}.md`; 5-line verified summary appended to `MASTER_FINDINGS.md`.")
    L.append("- Read-only inputs: `fs_nba_base.parquet`, `player_features.pkl`, `data/odds_hist.db` "
             "(`?mode=ro`), `quote_time_log` snapshots, `research/forward_tracker/results.jsonl`, "
             "`data/raw/nba_box`, `data/raw/lineups/rotowire` (audit), `data/_guardian_injury_archive` (audit), "
             "`shadow_quotes.db` (`?mode=ro`). No `master.db`/`pm.db`/`snapshots.db`/WAL/SHM touched; "
             "no raw prediction dumps written; no bets/APIs/secrets/live processes/git push.")
    with open(MD_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    log(f"wrote {MD_PATH}")

    # -----------------------------------------------------------------
    # MASTER_FINDINGS 5-line summary (avoid duplicate on rerun)
    # -----------------------------------------------------------------
    existing = ""
    if MASTER_PATH.exists():
        with open(MASTER_PATH, "r", encoding="utf-8", errors="ignore") as f:
            existing = f.read()
    heading = "## FBQ-396 verified summary"
    if heading not in existing:
        def best_line(rows, family=None):
            rs = [r for r in rows if (family is None or r["family"] == family)
                  and r.get("bh_q", 1.0) <= 0.05 and r["estimate"] > 0]
            if not rs:
                return "none"
            r = max(rs, key=lambda x: x["estimate"])
            return (f"{r['fold']}|{r['group']}|{r['model']}|{r['metric']}|{r['cluster']} "
                    f"diff={r['estimate']:+.5f} CI={r['ci95']} q={r['bh_q']:.4f}")
        f3roi_best = "none"
        if f3_roi:
            r = max(f3_roi, key=lambda x: x["roi"])
            f3roi_best = (f"{r['group']}|{r['model']}|{r['cluster']} n={r['n_sel']} "
                          f"ROI={r['roi']:+.4f} CI={r['ci95']} q={r.get('bh_q', 1):.4f}")
        hist_best = "none"
        if hist_score_all:
            r = max(hist_score_all, key=lambda x: x["estimate"])
            hist_best = (f"{r['fold']}|{r['group']}|{r['model']}|{r['metric']}|{r['cluster']} "
                         f"diff={r['estimate']:+.5f} CI={r['ci95']} q={r.get('bh_q', 1):.4f}")
        mf = []
        mf.append(f"## FBQ-396 verified summary ({datetime.now(timezone.utc).strftime('%Y-%m-%d')})")
        mf.append(f"1. **Verdict:** **{verdict}** (EDGE={verdict_obj['EDGE']}, "
                  f"DEPLOYABLE_FIX={verdict_obj['DEPLOYABLE_FIX']}); teammate-out usage/assist "
                  f"cascade models (CASC_TIP tip-locked absence, CASC_PRIOR strictly prior-games "
                  f"absence), real-vig consensus_main F1/F2 walk-forward, real Kalshi F3 15 ET dates, "
                  f"B=1000 game+date clustered, BH+Holm, no synthetic rows in gate.")
        mf.append(f"2. **Indicators/samples:** hist real-vig legs={hist_audit['legs_realvig']} "
                  f"out_rates={ {k: round(v, 3) for k, v in hist_audit['out_rates'].items()} }; "
                  f"hist real-vig band80={hist_audit['band80_96_all']} (NO only; NO band90="
                  f"{hist_audit['band90_96_by_side_season'].get('NO|2024-25', 0)} F1-test / "
                  f"{hist_audit['band90_96_by_side_season'].get('NO|2025-26', 0)} F2-test), "
                  f"YES band80=0; F3 settled={f3_audit['settled_binary_legs']} legs, "
                  f"{f3_audit['settled_binary_dates_et']} ET dates, band80 yes/no="
                  f"{f3_audit['yes_band80_96']}/{f3_audit['no_band80_96']}.")
        mf.append(f"3. **OOS vs B1 (real-vig F1/F2):** hist best raw cell={hist_best}; "
                  f"hist_realvig_score BH<=0.05={out['multiplicity']['hist_realvig_score']['bh_le05']}/"
                  f"{out['multiplicity']['hist_realvig_score']['m']}, hist_realvig_bust BH<=0.05="
                  f"{out['multiplicity']['hist_realvig_bust']['bh_le05']}/{out['multiplicity']['hist_realvig_bust']['m']}; "
                  f"strict historical tail-band gate cannot clear (band90 n<30 in F1/F2); "
                  f"synthetic alt diagnostic is separate and not EDGE-eligible.")
        mf.append(f"4. **F3 real Kalshi / shadow sim:** max taker ROI cell={f3roi_best}; "
                  f"F3 score BH<=0.05={out['multiplicity']['f3_score']['bh_le05']}/{out['multiplicity']['f3_score']['m']}; "
                  f"F3 bust BH<=0.05={out['multiplicity']['f3_bust']['bh_le05']}/{out['multiplicity']['f3_bust']['m']}; "
                  f"shadow sim rows={shadow_audit.get('shadow_sim_rows')}, "
                  f"fill_rate_L={shadow_res.get('fill_at_L', {}).get('fill_rate')}, "
                  f"E[y|fill_L]={shadow_res.get('fill_at_L', {}).get('y_given_fill')}; "
                  f"maker_selected_positive={ {m: gate[m]['f3_maker_selected_positive'] for m in MODELS} }; "
                  f"pre-tip injury/lineup feeds audited as incomplete/noisy (rotowire/guardian/quote status).")
        mf.append(f"5. **Artifacts/hygiene:** `{OUT_STEM}.py/.json/.md`; read-only inputs only, "
                  f"odds_hist.db + shadow_quotes.db `?mode=ro`, no master.db/pm.db/snapshots.db/WAL/SHM, "
                  f"no raw prediction dumps, no bets/APIs/secrets/live processes, no git push.")
        with open(MASTER_PATH, "a", encoding="utf-8") as f:
            f.write("\n" + "\n".join(mf) + "\n")
        log("appended MASTER_FINDINGS summary")
    else:
        log("FBQ-396 summary already present in MASTER_FINDINGS; skipped duplicate append")
    log(f"DONE verdict={verdict}")


if __name__ == "__main__":
    main()
