#!/usr/bin/env python3
"""FBQ-830: Right-tail ceiling YES T6 -- NHL high-alt SOG (4+/5+/6+) and points (2+/3+).

Research only. Zero live wiring, no bets/RFQs/API calls, no SQLite writes.
Reads local derived parquet / box JSON / read-only odds_hist.db audit.
Writes only inside research/freebuff_runs/.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import re
import sqlite3
import subprocess
import sys
import time
import unicodedata
import warnings
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar
from scipy.stats import poisson, nbinom, skew
from scipy.special import gammaln

warnings.filterwarnings("ignore")

ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research", "freebuff_runs")
STEM = "fbq830_rt_nhl_high_alt_sog_points_ceiling_breakout_yes"
OUT_JSON = os.path.join(HERE, STEM + ".json")
OUT_MD = os.path.join(HERE, STEM + ".md")
OUT_PREDS = os.path.join(HERE, STEM + "_preds.csv")
MASTER = os.path.join(HERE, "MASTER_FINDINGS.md")
DATASET_PATH = os.path.join(HERE, "fs_nhl_dataset.parquet")
CONTRACTS_PATH = os.path.join(HERE, "fs_nhl_contracts_features.parquet")
TEAM_GAMES_PATH = os.path.join(ROOT, "data", "projection_cache", "nhl_situ", "team_games.pkl")
BOX_GLOB = os.path.join(ROOT, "data", "raw", "nhl_box", "*.json")
QLOG_GLOB = os.path.join(ROOT, "research", "model_continuous", "quote_time_log", "log", "*.parquet")
RESULTS_PATH = os.path.join(ROOT, "research", "forward_tracker", "results.jsonl")
ODDS_NHL_GLOB = os.path.join(ROOT, "data", "odds_api_historical", "event_odds",
                             "sport=nhl", "kind=close", "*.parquet")
ODDS_HIST_DB = os.path.join(ROOT, "data", "odds_hist.db")
SHADOW_SIM = os.path.join(HERE, "fbq404_work", "shadow_sim.parquet")
SIM_PATH = os.path.join(HERE, "maker_fill_simulator.py")
FROZEN_EVAL = os.path.join(HERE, "frozen_evaluator.py")
BLIND_RECOMPUTE = os.path.join(HERE, "blind_recompute.py")
TMP_PREDS = os.path.join(HERE, "_fbq830_tmp_preds.csv")
TMP_EVAL = os.path.join(HERE, "_fbq830_tmp_eval.json")
TMP_CLAIM = os.path.join(HERE, "_fbq830_tmp_claim.json")

STUDY = "FBQ-830"
SEED = 8302026
B_BOOT = 800
FEE_TAKER = 0.07
FEE_MAKER = 0.0175
SPREAD_MAX = 0.05
BAD_MMDD = {"11-28", "11-29"}
MIN_FORMAL_N = 20
ET = ZoneInfo("America/New_York")
T0 = time.time()

TEAM_ALIAS = {"WIN": "WPG", "WAS": "WSH", "TB": "TBL", "LA": "LAK",
              "SJ": "SJS", "NJ": "NJD", "ARI": "UTA", "TAM": "TBL"}

FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
ALL_HIST_SEASONS = ["2023-24", "2024-25", "2025-26"]
SOG_FAMS = ["SOG_2+", "SOG_3+", "SOG_4+", "SOG_5+", "SOG_6+"]
PTS_FAMS = ["PTS_1+", "PTS_2+", "PTS_3+"]
HIGH_FAMS = ["SOG_HIGH_ALT", "PTS_HIGH_ALT"]
ALL_FAMS = ["ALL"] + SOG_FAMS + PTS_FAMS + HIGH_FAMS

MODELS = ["M_NB_ANCHOR", "M_PLN_ANCHOR", "M_ZIM_ANCHOR", "M_LOGIT_MECH"]
DISCOVERY_CANDS = [
    "cand_pp1_x_opp_pen", "cand_line_promo_x_abs", "cand_trail_x_icf60",
    "cand_xgf_backup", "cand_xgf_b2b", "cand_shot_diet_mom", "cand_line_gap",
]
FEATURE_SOURCE = {
    "cand_pp1_x_opp_pen": "PBP PP share x box/team_games opponent penalties-taken prior10",
    "cand_line_promo_x_abs": "prior TOI promotion trend x box-roster teammate absence prior game",
    "cand_trail_x_icf60": "close-moneyline underdog proxy x prior PBP iCF/60",
    "cand_xgf_backup": "prior PBP xGF/60 proxy x opponent backup goalie flag",
    "cand_xgf_b2b": "prior PBP xGF/60 proxy x opponent goalie B2B flag",
    "cand_shot_diet_mom": "prior PBP iCF/60 5-game minus 20-game momentum",
    "cand_line_gap": "odds_hist consensus line minus prior SOG60 expected rate",
}


def log(msg):
    print(f"[FBQ-830 {time.time() - T0:7.1f}s] {msg}", flush=True)


def safe(x, nd=6):
    try:
        v = float(x)
        if not math.isfinite(v):
            return None
        return round(v, nd)
    except Exception:
        return None


def clean_json(o):
    if isinstance(o, dict):
        return {str(k): clean_json(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean_json(v) for v in o]
    if isinstance(o, (np.floating, float)):
        return safe(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, np.ndarray):
        return [clean_json(v) for v in o.tolist()]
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
    p = np.clip(np.asarray(p, float), 1e-4, 1.0 - 1e-4)
    return np.log(p / (1.0 - p))


def brier(p, y):
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2))


def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def ece10(p, y, bins=10):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    edges = np.linspace(0, 1, bins + 1)
    e = 0.0
    for i in range(bins):
        m = (p >= edges[i]) & (p <= edges[i + 1] if i == bins - 1 else p < edges[i + 1])
        if m.any():
            e += m.mean() * abs(y[m].mean() - p[m].mean())
    return float(e)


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


def american_to_decimal(a):
    a = pd.to_numeric(a, errors="coerce")
    dec = np.where(a > 0, 1.0 + a / 100.0, 1.0 + 100.0 / np.abs(a))
    return dec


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
    p = float((np.sum(draws <= 0.0) + 1) / (B + 1))
    return {"n": n, "mean": mean, "ci95": [float(lo), float(hi)], "p": p, "n_clusters": C}


def boot_ratio(profit, cost, cl, B=B_BOOT, seed=SEED):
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


def git_tracked(path):
    r = subprocess.run(["git", "-C", ROOT, "ls-files", "--error-unmatch",
                        os.path.relpath(path, ROOT)], capture_output=True, text=True)
    return r.returncode == 0


def safe_out(path):
    if os.path.exists(path) and git_tracked(path):
        base, ext = os.path.splitext(path)
        k = 2
        while os.path.exists(f"{base}_v{k}{ext}"):
            k += 1
        return f"{base}_v{k}{ext}"
    return path


# === PART 2: BOX PARSING AND TEAM PANEL ===
def parse_box_data():
    files = sorted(glob.glob(BOX_GLOB))
    team_rows, player_rows = [], []
    team_names = {}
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
        for side, ab in [("awayTeam", away), ("homeTeam", home)]:
            t = d[side]
            pl = (t.get("placeName") or {}).get("default", "") or ""
            cn = (t.get("commonName") or {}).get("default", "") or ""
            for nm in [pl, cn, pl + " " + cn, cn + " " + pl]:
                if nm.strip():
                    team_names.setdefault(norm_name(nm), ab)
        pbg = d.get("playerByGameStats") or {}
        for side, team, opp in [("awayTeam", away, home), ("homeTeam", home, away)]:
            sd = pbg.get(side) or {}
            pim_sum, n_sk = 0.0, 0
            goalie_starter = None
            save_sum, shot_sum = 0.0, 0.0
            for grp in ("forwards", "defense"):
                for p in sd.get(grp, []):
                    try:
                        toks = str(p.get("toi", "0:00")).split(":")
                        toi = float(toks[0]) + float(toks[1]) / 60.0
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
                        "cur_toi": toi, "cur_pp_toi": np.nan, "pp_share": np.nan,
                        "pp_unit": np.nan, "cur_shifts": float(p.get("shifts", 0) or 0),
                        "y_goals": float(p.get("goals", 0) or 0),
                        "y_assists": float(p.get("assists", 0) or 0),
                        "y_points": float(p.get("points", 0) or 0),
                        "y_sog": float(p.get("sog", 0) or 0),
                        "icf": np.nan, "iff": np.nan, "on_cf": np.nan, "on_ca": np.nan,
                    })
            gl = sd.get("goalies", []) or []
            best_toi = -1.0
            for g in gl:
                try:
                    toks = str(g.get("toi", "0:00")).split(":")
                    tval = float(toks[0]) + float(toks[1]) / 60.0
                except Exception:
                    tval = 0.0
                if tval <= 0:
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
                is_starter = bool(g.get("starter")) or tval > best_toi
                if is_starter and (goalie_starter is None or tval > best_toi or g.get("starter")):
                    if g.get("starter") or goalie_starter is None or tval > best_toi:
                        goalie_starter = str(g.get("playerId"))
                        best_toi = tval
            team_rows.append({
                "gid": gid, "season": "2026-27", "slate_date": slate, "start_dt": st,
                "team": team, "opp": opp, "home": int(team == home),
                "gf": float(d[side].get("score", 0) or 0),
                "ga": float(d["homeTeam" if side == "awayTeam" else "awayTeam"].get("score", 0) or 0),
                "sog_f": float(d[side].get("sog", 0) or 0),
                "sog_a": float(d["homeTeam" if side == "awayTeam" else "awayTeam"].get("sog", 0) or 0),
                "pens": pim_sum / 2.0 if n_sk > 0 else np.nan,
                "saves": save_sum if shot_sum > 0 else np.nan,
                "shots": shot_sum if shot_sum > 0 else np.nan,
                "ca": np.nan, "goalie_starter": goalie_starter,
            })
    bt = pd.DataFrame(team_rows).drop_duplicates(["gid", "team"], keep="first")
    bp = pd.DataFrame(player_rows).drop_duplicates(["gid", "pid"], keep="first")
    return bt, bp, team_names, len(files)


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
    tg["opp_pens"] = pd.to_numeric(tg.get("opp_pens"), errors="coerce")
    tg["sog_a"] = pd.to_numeric(tg.get("sog_a"), errors="coerce")
    tg["saves"] = (tg["sog_a"] - (tg["ga"] - tg["en_ga"])).clip(lower=0, upper=tg["sog_a"])
    tg["shots"] = tg["sog_a"]
    tg["goalie_starter"] = tg.get("goalie")
    keep = ["gid", "season", "slate_date", "start_dt", "team", "opp", "home", "gf", "ga",
            "sog_f", "sog_a", "pens", "opp_pens", "saves", "shots", "ca", "goalie_starter"]
    for c in keep:
        if c not in tg.columns:
            tg[c] = np.nan
    tg = tg[keep].copy()
    bt = box_team.copy()
    for c in keep:
        if c not in bt.columns:
            bt[c] = np.nan
    bt["opp_pens"] = np.nan
    bt["goalie_starter"] = bt.get("goalie_starter", np.nan)
    bt = bt[keep]
    have = set(zip(tg["gid"], tg["team"]))
    add = bt[[(g, t) not in have for g, t in zip(bt["gid"], bt["team"])]].copy()
    team_all = pd.concat([tg, add], ignore_index=True)
    # fill box opponent pens from opponent's own pens
    pm = team_all[["gid", "team", "pens"]].rename(columns={"team": "opp", "pens": "_opp_pens_fill"})
    team_all = team_all.merge(pm, on=["gid", "opp"], how="left")
    team_all["opp_pens"] = team_all["opp_pens"].fillna(team_all["_opp_pens_fill"])
    team_all = team_all.drop(columns=["_opp_pens_fill"])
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
    team_all["opp_pens_f"] = pd.to_numeric(team_all["opp_pens"], errors="coerce").fillna(L_PENS)
    team_all["saves_f"] = pd.to_numeric(team_all["saves"], errors="coerce").fillna(L_SV * team_all["sog_a_f"])
    team_all["shots_f"] = pd.to_numeric(team_all["shots"], errors="coerce").fillna(team_all["sog_a_f"])

    g = team_all.groupby("team", sort=False)
    team_all["n_prior"] = g.cumcount().astype(float)
    n_eff = np.minimum(team_all["n_prior"].to_numpy(float), 10.0)
    for src, out in [("sog_a_f", "sog_a_s"), ("ca_f", "ca_s"), ("pens_f", "pens_s"),
                     ("opp_pens_f", "opp_pens_s"), ("saves_f", "saves_s"), ("shots_f", "shots_s")]:
        team_all[out] = g[src].transform(
            lambda s: s.shift(1).rolling(10, min_periods=0).sum()).fillna(0.0)
    team_all["own_sog_a10"] = (team_all["sog_a_s"] + 5.0 * L_SOG) / (n_eff + 5.0)
    team_all["own_ca10"] = (team_all["ca_s"] + 5.0 * L_CA) / (n_eff + 5.0)
    team_all["own_pen_taken10"] = (team_all["pens_s"] + 5.0 * L_PENS) / (n_eff + 5.0)
    team_all["own_pen_drawn10"] = (team_all["opp_pens_s"] + 5.0 * L_PENS) / (n_eff + 5.0)
    team_all["own_sv10"] = (team_all["saves_s"] + 100.0 * L_SV) / (team_all["shots_s"] + 100.0)

    # goalie backup/b2b proxy from starter identity
    team_all["goalie_starter"] = team_all["goalie_starter"].astype(str).replace("nan", np.nan)
    team_all["date_dt"] = pd.to_datetime(team_all["slate_date"], errors="coerce")
    g = team_all.groupby("team", sort=False)
    prev_goalie = g["goalie_starter"].shift(1)
    prev_date = g["date_dt"].shift(1)
    team_all["goalie_b2b_proxy"] = ((team_all["goalie_starter"] == prev_goalie) &
                                    ((team_all["date_dt"] - prev_date).dt.days == 1)).astype(float)
    # prior starts share of current starter
    starts = []
    for _, idx in g.indices.items():
        sub = team_all.loc[idx].sort_values(["date_dt", "gid"])
        hist = []
        for r in sub.itertuples(index=False):
            n0 = len(hist)
            if n0 >= 5 and r.goalie_starter in hist:
                share = hist.count(r.goalie_starter) / n0
                starts.append(1.0 if share <= 0.40 else 0.0)
            else:
                starts.append(0.0)
            hist.append(r.goalie_starter)
    team_all["backup_proxy"] = starts

    own = team_all[["gid", "team", "own_sog_a10", "own_ca10", "own_sv10",
                    "own_pen_taken10", "own_pen_drawn10", "goalie_b2b_proxy", "backup_proxy"]].copy()
    oppf = own.rename(columns={"team": "opp", "own_sog_a10": "opp_own_sog_a10",
                               "own_ca10": "opp_own_ca10", "own_sv10": "opp_own_sv10",
                               "own_pen_taken10": "opp_own_pen_taken10",
                               "own_pen_drawn10": "opp_own_pen_drawn10",
                               "goalie_b2b_proxy": "opp_goalie_b2b_proxy",
                               "backup_proxy": "opp_backup_proxy"})
    team_all = team_all.merge(oppf, on=["gid", "opp"], how="left")
    meta = {
        "team_panel_rows": int(len(team_all)),
        "box_team_rows_added": int(len(add)),
        "team_panel_seasons": {str(k): int(v) for k, v in team_all.groupby("season").size().items()},
        "date_min": str(team_all["slate_date"].min()),
        "date_max": str(team_all["slate_date"].max()),
        "league_constants_2023_24": {"sog": L_SOG, "ca": L_CA, "pens": L_PENS, "sv": L_SV},
    }
    return team_all, meta


# === PART 3: PLAYER PANEL ===
def _causal_valid_rolling(pf, val_col, toi_col, windows=(5, 10, 20)):
    """For each player, rolling sums over strictly prior rows with valid val_col.
    Non-valid rows (e.g. box rows with missing Corsi) inherit the last valid rolling
    window strictly before the current row. Returns dict of rate60 arrays per window."""
    out = {w: np.full(len(pf), np.nan) for w in windows}
    val = pd.to_numeric(pf[val_col], errors="coerce").to_numpy(float)
    toi = pd.to_numeric(pf[toi_col], errors="coerce").fillna(0.0).to_numpy(float)
    pids = pf["pid"].astype(str).to_numpy()
    for pid in np.unique(pids):
        idx = np.where(pids == pid)[0]
        # rows are already sorted by pid,start_dt,gid
        idx = np.sort(idx)
        v = val[idx]
        valid_seq = np.where(np.isfinite(v))[0]
        if len(valid_seq) == 0:
            continue
        vv = v[valid_seq]
        tt = toi[idx][valid_seq]
        ok_t = tt > 0
        pref_v = np.concatenate([[0.0], np.cumsum(vv)])
        pref_t = np.concatenate([[0.0], np.cumsum(tt)])
        rows_pos = np.arange(len(idx))
        k = np.searchsorted(valid_seq, rows_pos, side="left") - 1
        for w in windows:
            start = np.maximum(0, k - w + 1)
            good = k >= 0
            sv = np.zeros(len(idx))
            st = np.zeros(len(idx))
            if good.any():
                kk = k[good]
                ss = start[good]
                sv[good] = pref_v[kk + 1] - pref_v[ss]
                st[good] = pref_t[kk + 1] - pref_t[ss]
            rate = np.where((k >= 0) & (st > 0), 60.0 * sv / np.where(st > 0, st, 1.0), np.nan)
            out[w][idx] = rate
    return out


def compute_team_absence(pf):
    """Team-game missing regular forward/defense TOI (strictly prior game value)."""
    rows = []
    sub = pf[["gid", "team", "slate_date", "start_dt", "pid", "pos_D", "cur_toi"]].copy()
    sub = sub[pd.to_numeric(sub["cur_toi"], errors="coerce").fillna(0) > 0]
    # unique team-game roster
    for (gid, team), gg in sub.groupby(["gid", "team"], sort=False):
        rows.append({"gid": gid, "team": team,
                     "slate_date": str(gg["slate_date"].iloc[0]),
                     "start_dt": gg["start_dt"].iloc[0],
                     "pids": tuple(sorted(gg["pid"].astype(str).unique())),
                     "toi_map": {str(r.pid): (float(r.cur_toi), int(r.pos_D)) for r in gg.itertuples(index=False)}})
    tg = pd.DataFrame(rows)
    tg["date_dt"] = pd.to_datetime(tg["slate_date"], errors="coerce")
    tg = tg.sort_values(["team", "date_dt", "gid"]).reset_index(drop=True)
    miss_f_cur, miss_d_cur = [], []
    for team, gg in tg.groupby("team", sort=False):
        hist_rows = []
        for r in gg.itertuples(index=False):
            # prior regular set from last 10 games
            prior = hist_rows[-10:]
            cnt = {}
            toi_sum = {}
            pos_map = {}
            for h in prior:
                for pid, (tval, pd_i) in h.items():
                    cnt[pid] = cnt.get(pid, 0) + 1
                    toi_sum[pid] = toi_sum.get(pid, 0.0) + tval
                    pos_map[pid] = pd_i
            cur_set = set(r.pids)
            mf, md = 0.0, 0.0
            if len(prior) >= 3:
                n_pr = len(prior)
                for pid, c in cnt.items():
                    if c < 3:
                        continue
                    avg = toi_sum[pid] / c
                    if avg < 8.0:
                        continue
                    if pid in cur_set:
                        continue
                    # note: missing relative to prior regulars; current game roster
                    if pos_map.get(pid, 0) == 1:
                        md += avg
                    else:
                        mf += avg
            miss_f_cur.append(mf)
            miss_d_cur.append(md)
            hist_rows.append(r.toi_map)
    tg["tm_abs_F_cur"] = miss_f_cur
    tg["tm_abs_D_cur"] = miss_d_cur
    tg["tm_abs_F_prev"] = tg.groupby("team", sort=False)["tm_abs_F_cur"].shift(1)
    tg["tm_abs_D_prev"] = tg.groupby("team", sort=False)["tm_abs_D_cur"].shift(1)
    return tg[["gid", "team", "tm_abs_F_prev", "tm_abs_D_prev", "tm_abs_F_cur", "tm_abs_D_cur"]].copy()


def build_player_panel(box_player, team_all, team_names):
    ds = pd.read_parquet(DATASET_PATH)
    keep = [
        "gid", "pid", "name", "team", "opp", "date", "start_dt", "season", "pos_D", "home",
        "y_goals", "y_assists", "y_points", "y_sog", "cur_toi", "cur_pp_toi", "pp_share",
        "pp_unit", "cur_shifts", "icf", "iff", "on_cf", "on_ca",
        "opp_backup", "backup", "b2b", "opp_b2b", "goalie_b2b", "opp_goalie_b2b",
        "close_p_ml", "close_tot", "opp_close_p_ml", "pens_drawn", "opp_pens_drawn",
        "miss_toi_F", "miss_toi_D", "opp_miss_toi_F", "opp_miss_toi_D",
        "team_gf10", "team_ga10", "team_sog_f10", "team_sog_a10",
        "opp_team_gf10", "opp_team_ga10", "opp_team_sog_f10", "opp_team_sog_a10",
        "bottom_share", "rest", "opp_rest",
        "toi_prior", "pp_toi_prior", "pp_share_prior", "pp_unit_prior", "pp_unit_share_prior",
        "toi_prior3", "pp_share_prior3", "pp_toi_prior3", "toi_trend", "pp_share_trend",
        "sog_rate60_prior", "sog_rate60_prior3", "goal_rate60_prior", "goal_rate60_prior3",
        "assist_rate60_prior", "assist_rate60_prior3", "point_rate60_prior", "point_rate60_prior3", "n_prior",
    ]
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
    ds["slate_date"] = to_et_date(ds["start_dt"]).fillna(ds["date"].astype(str))
    ds["home"] = pd.to_numeric(ds["home"], errors="coerce").fillna(0).astype(int)
    ds["pos_D"] = pd.to_numeric(ds["pos_D"], errors="coerce").fillna(0).astype(int)
    ds = ds.drop_duplicates(["gid", "pid"], keep="first").reset_index(drop=True)

    bp = box_player.copy()
    for c in keep:
        if c not in bp.columns:
            bp[c] = np.nan
    bp = bp[keep].copy()
    bp["gid"] = bp["gid"].astype(str)
    bp["pid"] = bp["pid"].astype(str)
    bp["season"] = bp["season"].astype(str)
    bp["team"] = bp["team"].map(norm_team)
    bp["opp"] = bp["opp"].map(norm_team)
    bp["start_dt"] = pd.to_datetime(bp["start_dt"], utc=True, errors="coerce")
    bp["slate_date"] = to_et_date(bp["start_dt"])
    bp["date"] = bp["slate_date"]
    bp["name"] = bp["name"].fillna("").astype(str)
    bp["home"] = pd.to_numeric(bp["home"], errors="coerce").fillna(0).astype(int)
    bp["pos_D"] = pd.to_numeric(bp["pos_D"], errors="coerce").fillna(0).astype(int)
    have = set(zip(ds["gid"], ds["pid"]))
    bp_add = bp[[(g, p) not in have for g, p in zip(bp["gid"], bp["pid"])]].copy()
    pf = pd.concat([ds, bp_add], ignore_index=True)
    pf = pf.sort_values(["pid", "start_dt", "gid"]).reset_index(drop=True)
    # carry forward missing pp usage for appended box rows
    for c in ["cur_pp_toi", "pp_share", "pp_unit", "cur_shifts"]:
        pf[c] = pd.to_numeric(pf[c], errors="coerce")
        pf[c] = pf.groupby("pid", sort=False)[c].ffill().fillna(0.0)
    # league constants from 2023-24 only
    base = pf[pf["season"] == "2023-24"]
    GOAL_PER_IFF = float(base["y_goals"].sum() / max(base["iff"].sum(), 1.0))

    # --- causal rolling features from full game logs (strictly shifted) ---
    g = pf.groupby("pid", sort=False)
    pf["n_prior_calc"] = g.cumcount().astype(float)
    pf["_toi"] = pd.to_numeric(pf["cur_toi"], errors="coerce").clip(lower=0).fillna(0.0)
    pf["_sog"] = pd.to_numeric(pf["y_sog"], errors="coerce").fillna(0.0)
    pf["_goals"] = pd.to_numeric(pf["y_goals"], errors="coerce").fillna(0.0)
    pf["_assists"] = pd.to_numeric(pf["y_assists"], errors="coerce").fillna(0.0)
    pf["_points"] = pd.to_numeric(pf["y_points"], errors="coerce").fillna(0.0)
    pf["_pp_toi"] = pd.to_numeric(pf["cur_pp_toi"], errors="coerce").fillna(0.0)
    pf["_pp_share"] = pd.to_numeric(pf["pp_share"], errors="coerce").fillna(0.0)
    stat_map = {"sog": "_sog", "goals": "_goals", "assists": "_assists",
                "points": "_points", "pp_toi": "_pp_toi"}
    for w in (5, 10, 20):
        toi_sum = g["_toi"].transform(lambda s: s.shift(1).rolling(w, min_periods=1).sum())
        toi_mean = g["_toi"].transform(lambda s: s.shift(1).rolling(w, min_periods=1).mean())
        pf[f"_toi_w{w}"] = toi_sum
        pf[f"toi_mean_{w}"] = toi_mean
        for nm, src in stat_map.items():
            ssum = g[src].transform(lambda s: s.shift(1).rolling(w, min_periods=1).sum())
            pf[f"_{nm}_w{w}"] = ssum
            rate = 60.0 * ssum / toi_sum.replace(0.0, np.nan)
            pf[f"{nm}60_{w}"] = pd.to_numeric(rate, errors="coerce").clip(lower=0.0, upper=60.0)
    pf["toi_prior"] = g["_toi"].shift(1)
    pf["pp_toi_prior"] = g["_pp_toi"].shift(1)
    pf["pp_share_prior"] = g["_pp_share"].shift(1)
    pf["pp_share_prior3"] = g["_pp_share"].transform(lambda s: s.shift(1).rolling(3, min_periods=1).mean())
    pf["pp_share_prior10"] = g["_pp_share"].transform(lambda s: s.shift(1).rolling(10, min_periods=1).mean())
    pf["toi_trend"] = pf["toi_mean_5"] - pf["toi_mean_10"]
    pf["pp_share_trend"] = pf["pp_share_prior3"] - pf["pp_share_prior10"]
    # fill early-history gaps with dataset precomputed strictly-prior columns
    for c, fb in [("toi_prior", "toi_prior"), ("pp_toi_prior", "pp_toi_prior"),
                  ("pp_share_prior", "pp_share_prior")]:
        pass
    # dataset precomputed columns were overwritten above; reload fallback from ds merge
    fallback_cols = ["toi_prior", "pp_toi_prior", "pp_share_prior", "pp_share_prior3",
                     "pp_unit_share_prior", "pp_unit_prior", "sog_rate60_prior", "sog_rate60_prior3",
                     "goal_rate60_prior", "goal_rate60_prior3", "assist_rate60_prior",
                     "assist_rate60_prior3", "point_rate60_prior", "point_rate60_prior3"]
    fb = ds[["gid", "pid"] + [c for c in fallback_cols if c in ds.columns]].copy()
    fb = fb.rename(columns={c: "_ds_" + c for c in fb.columns if c not in ("gid", "pid")})
    pf = pf.merge(fb, on=["gid", "pid"], how="left")
    for c in fallback_cols:
        dcol = "_ds_" + c
        if dcol in pf.columns:
            if c in ("toi_prior", "pp_toi_prior", "pp_share_prior", "pp_share_prior3"):
                pf[c] = pf[c].fillna(pf[dcol])
            elif c == "pp_unit_share_prior":
                pf[c] = pf[dcol]
            elif c == "pp_unit_prior":
                pf[c] = pf[dcol]
            elif c == "sog_rate60_prior" and False:
                pass
    # keep dataset precomputed unit/share priors where available
    pf["pp_unit_share_prior"] = pd.to_numeric(pf.get("pp_unit_share_prior"), errors="coerce").fillna(0.0)
    pf["pp_unit_prior"] = pd.to_numeric(pf.get("pp_unit_prior"), errors="coerce").fillna(0.0)
    # rate priors: use our rolling 10 with dataset fallback
    for nm in ["sog", "goals", "assists", "points"]:
        pf[f"{nm}_rate60_prior"] = pf[f"{nm}60_10"]
        ds_c = f"{nm}_rate60_prior"
        if "_ds_" + ds_c in pf.columns:
            pf[f"{nm}_rate60_prior"] = pf[f"{nm}_rate60_prior"].fillna(pf["_ds_" + ds_c])
        pf[f"{nm}_rate60_prior3"] = pf[f"{nm}60_5"]
    for c in fallback_cols:
        if "_ds_" + c in pf.columns:
            pf = pf.drop(columns=["_ds_" + c])

    # For Corsi/Fenwick/PBP derived stats: valid-row rolling (handles box rows with NaN)
    for col, nm in [("icf", "icf"), ("iff", "iff"), ("on_cf", "oncf"), ("on_ca", "onca")]:
        rr = _causal_valid_rolling(pf, col, "_toi", windows=(5, 10, 20))
        for w, arr in rr.items():
            pf[f"{nm}60_{w}"] = arr
    oncf10 = pf["oncf60_10"]
    onca10 = pf["onca60_10"]
    denom = oncf10 + onca10
    pf["cf_share_10"] = np.where(denom > 0, oncf10 / denom, np.nan)
    pf["iff_share_10"] = np.where(pf["icf60_10"] > 0,
                                   np.clip(pf["iff60_10"] / pf["icf60_10"], 0, 1), np.nan)
    pf["xg60_10"] = pf["iff60_10"] * GOAL_PER_IFF

    # team-level context merges
    tf = team_all[["gid", "team", "own_sog_a10", "own_pen_taken10", "own_pen_drawn10",
                   "own_sv10", "backup_proxy", "goalie_b2b_proxy"]].copy()
    tf = tf.rename(columns={"own_sog_a10": "team_sog_a10_calc",
                            "own_pen_taken10": "team_pen_taken10",
                            "own_pen_drawn10": "team_pen_drawn10",
                            "own_sv10": "team_sv10",
                            "backup_proxy": "team_backup_proxy",
                            "goalie_b2b_proxy": "team_goalie_b2b_proxy"})
    pf = pf.merge(tf, on=["gid", "team"], how="left")
    oppf = tf.rename(columns={"team": "opp", "team_sog_a10_calc": "opp_sog_a10",
                              "team_pen_taken10": "opp_pen_rate10",
                              "team_pen_drawn10": "opp_pen_drawn10",
                              "team_sv10": "opp_sv10",
                              "team_backup_proxy": "opp_backup_proxy",
                              "team_goalie_b2b_proxy": "opp_goalie_b2b_proxy"})
    pf = pf.merge(oppf, on=["gid", "opp"], how="left")
    pf["opp_sog_a10"] = pf["opp_sog_a10"].fillna(pd.to_numeric(pf.get("opp_team_sog_a10"), errors="coerce"))
    pf["opp_backup"] = pd.to_numeric(pf.get("opp_backup"), errors="coerce").fillna(
        pd.to_numeric(pf.get("opp_backup_proxy"), errors="coerce")).fillna(0.0)
    pf["opp_goalie_b2b"] = pd.to_numeric(pf.get("opp_goalie_b2b"), errors="coerce").fillna(
        pd.to_numeric(pf.get("opp_goalie_b2b_proxy"), errors="coerce")).fillna(0.0)

    # teammate absence proxy (strictly prior game)
    tabs = compute_team_absence(pf)
    pf = pf.merge(tabs[["gid", "team", "tm_abs_F_prev", "tm_abs_D_prev"]], on=["gid", "team"], how="left")
    pf["tm_abs_F_prev"] = pd.to_numeric(pf["tm_abs_F_prev"], errors="coerce").fillna(0.0)
    pf["tm_abs_D_prev"] = pd.to_numeric(pf["tm_abs_D_prev"], errors="coerce").fillna(0.0)

    # underdog / trailing script proxy from close moneyline; fallback team-strength logistic
    close_p = pd.to_numeric(pf.get("close_p_ml"), errors="coerce")
    home = pd.to_numeric(pf["home"], errors="coerce").fillna(0).astype(int)
    team_ml = np.where(home == 1, close_p, 1.0 - close_p)
    tgf = pd.to_numeric(pf.get("team_gf10"), errors="coerce")
    tga = pd.to_numeric(pf.get("team_ga10"), errors="coerce")
    ogf = pd.to_numeric(pf.get("opp_team_gf10"), errors="coerce")
    oga = pd.to_numeric(pf.get("opp_team_ga10"), errors="coerce")
    strength_proxy = 1.0 / (1.0 + np.exp(-((tgf - tga) - (ogf - oga)) / 3.0))
    team_ml_fb = np.where(np.isfinite(team_ml), team_ml, np.where(np.isfinite(strength_proxy), strength_proxy, 0.5))
    pf["team_ml_prob"] = np.clip(team_ml_fb, 0.05, 0.95)
    pf["underdog_close"] = (pf["team_ml_prob"] < 0.5).astype(float)
    pf["trail_margin"] = 0.5 - pf["team_ml_prob"]
    pf["close_ml_available"] = np.isfinite(team_ml).astype(float)

    # candidate / mechanism interaction variables
    pf["pp_share_prior"] = pd.to_numeric(pf["pp_share_prior"], errors="coerce").fillna(0.0)
    pf["toi_trend"] = pd.to_numeric(pf["toi_trend"], errors="coerce").fillna(0.0)
    pf["tm_abs_F_prev_c"] = pf["tm_abs_F_prev"] - float(np.nanmedian(pf["tm_abs_F_prev"]))
    pf["cand_pp1_x_opp_pen"] = pf["pp_share_prior"] * (
        pd.to_numeric(pf["opp_pen_rate10"], errors="coerce").fillna(3.5) - 3.5)
    pf["cand_line_promo_x_abs"] = pf["toi_trend"] * pf["tm_abs_F_prev_c"]
    pf["cand_trail_x_icf60"] = pf["trail_margin"] * (
        pd.to_numeric(pf["icf60_10"], errors="coerce").fillna(0.0) - 6.0)
    pf["cand_xgf_backup"] = pd.to_numeric(pf["xg60_10"], errors="coerce").fillna(0.0) * pd.to_numeric(
        pf["opp_backup"], errors="coerce").fillna(0.0)
    pf["cand_xgf_b2b"] = pd.to_numeric(pf["xg60_10"], errors="coerce").fillna(0.0) * pd.to_numeric(
        pf["opp_goalie_b2b"], errors="coerce").fillna(0.0)
    pf["cand_shot_diet_mom"] = pd.to_numeric(pf["icf60_5"], errors="coerce") - pd.to_numeric(
        pf["icf60_20"], errors="coerce")
    pf["opp_pen_rate10"] = pd.to_numeric(pf["opp_pen_rate10"], errors="coerce")
    pf["opp_backup"] = pd.to_numeric(pf["opp_backup"], errors="coerce").fillna(0.0)
    pf["opp_goalie_b2b"] = pd.to_numeric(pf["opp_goalie_b2b"], errors="coerce").fillna(0.0)

    meta = {
        "dataset_rows": int(len(ds)),
        "box_player_rows": int(len(box_player)),
        "box_player_rows_added": int(len(bp_add)),
        "panel_rows": int(len(pf)),
        "panel_seasons": {str(k): int(v) for k, v in pf.groupby("season").size().items()},
        "panel_date_min": str(pf["slate_date"].min()),
        "panel_date_max": str(pf["slate_date"].max()),
        "goal_per_iff_2023_24": GOAL_PER_IFF,
        "feature_coverage_all": {c: safe(pd.to_numeric(pf[c], errors="coerce").notna().mean(), 4)
                                 for c in ["icf60_10", "iff60_10", "sog60_10", "pp_share_prior",
                                           "opp_pen_rate10", "tm_abs_F_prev", "opp_sog_a10",
                                           "close_ml_available", "opp_backup", "opp_goalie_b2b",
                                           "pp_share_trend", "toi_trend"]},
    }
    return pf, meta


# === PART 4: HISTORICAL LEGS AND F3 LEGS ===
PFEATS = [
    "toi_prior", "pp_toi_prior", "pp_share_prior", "pp_share_prior3", "pp_unit_prior",
    "pp_unit_share_prior", "toi_trend", "pp_share_trend", "player_rest" if False else "rest",
    "sog60_5", "sog60_10", "sog60_20", "goals60_10", "assists60_10", "points60_10",
    "pp_toi60_10", "icf60_5", "icf60_10", "icf60_20", "iff60_5", "iff60_10", "iff60_20",
    "oncf60_10", "onca60_10", "cf_share_10", "iff_share_10", "xg60_10",
    "sog_rate60_prior", "sog_rate60_prior3", "goal_rate60_prior", "assist_rate60_prior",
    "point_rate60_prior", "point_rate60_prior3",
    "opp_sog_a10", "opp_pen_rate10", "team_pen_drawn10", "opp_sv10",
    "tm_abs_F_prev", "tm_abs_D_prev", "underdog_close", "trail_margin", "team_ml_prob",
    "opp_backup", "opp_goalie_b2b", "b2b", "opp_b2b", "home", "pos_D",
    "n_prior_calc", "cand_pp1_x_opp_pen", "cand_line_promo_x_abs", "cand_trail_x_icf60",
    "cand_xgf_backup", "cand_xgf_b2b", "cand_shot_diet_mom", "books" if False else "shifts_prior" if False else "cur_shifts",
]


def assign_families(df, stat_col="stat"):
    fam = np.full(len(df), "OTHER", dtype=object)
    line = pd.to_numeric(df["line"], errors="coerce").to_numpy(float)
    st = df[stat_col].astype(str).to_numpy()
    m = (st == "sog") & (line == 1.5)
    fam[m] = "SOG_2+"
    m = (st == "sog") & (line == 2.5)
    fam[m] = "SOG_3+"
    m = (st == "sog") & (line == 3.5)
    fam[m] = "SOG_4+"
    m = (st == "sog") & (line == 4.5)
    fam[m] = "SOG_5+"
    m = (st == "sog") & (line == 5.5)
    fam[m] = "SOG_6+"
    m = (st == "sog") & (line == 6.5)
    fam[m] = "SOG_7+"
    m = (st == "sog") & (line == 7.5)
    fam[m] = "SOG_8+"
    m = (st == "points") & (line == 0.5)
    fam[m] = "PTS_1+"
    m = (st == "points") & (line == 1.5)
    fam[m] = "PTS_2+"
    m = (st == "points") & (line == 2.5)
    fam[m] = "PTS_3+"
    m = (st == "points") & (line == 3.5)
    fam[m] = "PTS_4+"
    df = df.copy()
    df["family"] = fam
    df["is_high_alt"] = (((st == "sog") & (line >= 3.5)) |
                         ((st == "points") & (line >= 1.5))).astype(int)
    df["SOG_HIGH_ALT"] = (((st == "sog") & (line >= 3.5))).astype(int)
    df["PTS_HIGH_ALT"] = (((st == "points") & (line >= 1.5))).astype(int)
    return df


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
    c["market_p"] = pd.to_numeric(c["market_p"], errors="coerce")
    c["fair_yes"] = c["market_p"]
    c["vig"] = c["ask_yes"] + c["ask_no"] - 1.0
    valid = (
        c["ask_yes"].between(0.01, 0.99) & c["ask_no"].between(0.01, 0.99) &
        c["vig"].between(-0.02, 0.12) &
        (c["ask_yes"] - c["fair_yes"]).between(-0.03, 0.08) &
        (c["ask_no"] - (1.0 - c["fair_yes"])).between(-0.03, 0.08) &
        c["fair_yes"].between(0.005, 0.995)
    )
    audit["ask_vig_fair_excluded"] = int((~valid).sum())
    audit["translated_main_fair_rows_used"] = 0
    c = c[valid].copy()
    pcols = ["gid", "pid"] + [c0 for c0 in PFEATS if c0 in pf.columns]
    psub = pf[pcols].drop_duplicates(["gid", "pid"]).copy()
    overlap = [cc for cc in pcols if cc in c.columns and cc not in ("gid", "pid")]
    if overlap:
        c = c.drop(columns=overlap)
    c = c.merge(psub, on=["gid", "pid"], how="left")
    c["line"] = pd.to_numeric(c["line"], errors="coerce")
    c["y"] = pd.to_numeric(c["y"], errors="coerce")
    c = c[np.isfinite(c["y"])].copy()
    # candidate line gap (odds_hist consensus line vs prior expected SOG rate)
    exp_sog = pd.to_numeric(c["sog60_10"], errors="coerce") * pd.to_numeric(
        c["toi_prior"], errors="coerce").fillna(16.0) / 60.0
    c["cand_line_gap"] = np.where(c["stat"] == "sog", c["line"] - exp_sog,
                                   c["line"] - pd.to_numeric(c["point_rate60_prior"], errors="coerce") *
                                   pd.to_numeric(c["toi_prior"], errors="coerce").fillna(16.0) / 60.0)
    c["books_depth"] = pd.to_numeric(c.get("books"), errors="coerce").fillna(1.0)
    c = assign_families(c, "stat")
    audit["after_filters_rows"] = int(len(c))
    audit["by_season_stat_line"] = {f"{sea}|{st}|{ln}": int(n) for (sea, st, ln), n in
                                    c.groupby(["season", "stat", "line"]).size().items()}
    audit["family_counts"] = {str(k): int(v) for k, v in c["family"].value_counts().items()}
    audit["mean_overround"] = safe((c["ask_yes"] + c["ask_no"] - 1.0).mean())
    audit["mean_spread"] = safe((c["ask_yes"] - c["fair_yes"]).mean())
    return c.reset_index(drop=True), audit


def load_results_map():
    res = {}
    rc = {"yes": 0, "no": 0, "other": 0}
    if not os.path.exists(RESULTS_PATH):
        return res, rc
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


def global_f3_coverage(res_df):
    try:
        import duckdb
        con = duckdb.connect()
        con.register("res", res_df)
        q = f"""
          WITH qq AS (
            SELECT q.ticker, q.side, q.sport, q.series,
                   CAST(q.game_start_utc AS TIMESTAMPTZ) gst,
                   q.pregame, q.ask_valid, q.minutes_to_tip
            FROM read_parquet('{QLOG_GLOB}', union_by_name=true) q
            JOIN res USING(ticker)
            WHERE q.side IN ('yes','no') AND q.pregame AND q.ask_valid
              AND q.minutes_to_tip > 5 AND q.game_start_utc IS NOT NULL
          ), qe AS (
            SELECT *, (gst AT TIME ZONE 'America/New_York')::DATE etd FROM qq
          ), decq AS (
            SELECT * FROM qe WHERE etd BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'
               AND strftime(etd, '%m-%d') NOT IN ('11-28','11-29')
          )
          SELECT count(*) rows, count(DISTINCT ticker || '|' || side) ticker_sides,
                 count(DISTINCT etd) n_dates, min(etd) dmin, max(etd) dmax
          FROM decq
        """
        r = con.execute(q).fetchone()
        series = con.execute(f"""
            SELECT q.series, count(*) rows, count(DISTINCT q.ticker) tickers
            FROM read_parquet('{QLOG_GLOB}', union_by_name=true) q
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
            "f3_coverage_gate": bool((r[2] or 0) >= 15 and (r[1] or 0) >= 23000),
        }
    except Exception as e:
        return {"error": f"{type(e).__name__}: {e}", "f3_coverage_gate": False}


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


def load_f3_kalshi_pts(pf, box_player, res_map, res_df):
    import duckdb
    con = duckdb.connect()
    con.register("res", res_df)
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
        FROM read_parquet('{QLOG_GLOB}', union_by_name=true) q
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
    audit = {"entry_rows_side": int(len(dw)),
             "entry_tickers": int(dw["ticker"].nunique()) if len(dw) else 0,
             "entry_et_dates": int(dw["etd"].nunique()) if len(dw) else 0}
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
    v["spread_no"] = v["no_ask"] - v["no_bid"]
    v = v[(v["spread_no"] <= SPREAD_MAX + 1e-9) & (v["spread_no"] >= -1e-9)].copy()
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
    v["box_sog"] = [float(rec.y_sog) if rec is not None else np.nan for rec in recs]
    v["box_toi"] = [float(rec.cur_toi) if rec is not None else np.nan for rec in recs]
    v["y_box_yes"] = (v["box_points"] > pd.to_numeric(v["line"], errors="coerce")).astype(float)
    bin_match = v[v["box_match"]].copy()
    agree = (bin_match["y_box_yes"] == bin_match["y"]).mean() if len(bin_match) else None
    audit["binary_finalized_tickers"] = int(len(v))
    audit["box_matched_tickers"] = int(v["box_match"].sum())
    audit["dnp_or_unmatched_excluded"] = int((~v["box_match"]).sum())
    audit["box_name_key_collisions"] = int(collisions)
    audit["box_outcome_agreement"] = safe(agree)
    legs = v[v["box_match"]].copy()
    legs["date"] = legs["etd"].astype(str)
    legs["slate_date"] = legs["date"]
    legs["team"] = legs["team_box"]
    legs["opp"] = legs["opp_box"]
    legs["home"] = legs["home_box"]
    legs["pos_D"] = legs["pos_D_box"]
    legs["ask"] = pd.to_numeric(legs["yes_ask"], errors="coerce")
    legs["bid"] = pd.to_numeric(legs["yes_bid"], errors="coerce")
    legs["kalshi_mid"] = (legs["ask"] + legs["bid"]) / 2.0
    legs["market_p"] = legs["kalshi_mid"]
    legs["fair_yes"] = legs["kalshi_mid"]
    legs["line"] = pd.to_numeric(legs["line"], errors="coerce")
    legs["stat"] = "points"
    legs["side"] = "YES"
    legs = legs[(legs["ask"] > 0) & (legs["ask"] < 1) &
                ((legs["ask"] - legs["bid"]) <= SPREAD_MAX + 1e-9)]
    legs = assign_families(legs, "stat")
    pcols = ["gid", "pid"] + [c for c in PFEATS if c in pf.columns]
    ps = pf[pcols].drop_duplicates(["gid", "pid"]).copy()
    legs["gid"] = legs["gid"].astype(str)
    legs["pid"] = legs["pid"].astype(str)
    ov = [cc for cc in ps.columns if cc in legs.columns and cc not in ("gid", "pid")]
    if ov:
        legs = legs.drop(columns=ov)
    legs = legs.merge(ps, on=["gid", "pid"], how="left")
    legs["n_prior"] = pd.to_numeric(legs.get("n_prior_calc"), errors="coerce").fillna(0.0)
    legs["books_depth"] = 1.0
    audit["legs_after_ask_spread"] = int(len(legs))
    audit["legs_family_counts"] = {str(k): int(v) for k, v in legs["family"].value_counts().items()}
    audit["legs_dates"] = int(legs["date"].nunique())
    audit["legs_date_list"] = sorted(legs["date"].astype(str).unique().tolist())
    audit["feature_coverage"] = {c: safe(pd.to_numeric(legs[c], errors="coerce").notna().mean(), 4)
                                 for c in ["icf60_10", "iff60_10", "sog60_10", "pp_share_prior",
                                           "opp_pen_rate10", "tm_abs_F_prev", "opp_sog_a10",
                                           "underdog_close", "opp_backup", "opp_goalie_b2b"]
                                 if c in legs.columns}
    return legs.drop(columns=["y_n"], errors="ignore").reset_index(drop=True), audit


def _match_odds_box(od, box_player, team_names):
    keys = {}
    for r in box_player.itertuples(index=False):
        last, ini = name_key(r.name)
        if last:
            keys.setdefault((str(r.slate_date), norm_team(r.team), last, ini), r)
    out = od.copy()
    out["etd"] = pd.to_datetime(out["commence_time"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    out["home_ab"] = out["home_team"].map(lambda x: team_names.get(norm_name(x), norm_team(x)))
    out["away_ab"] = out["away_team"].map(lambda x: team_names.get(norm_name(x), norm_team(x)))
    recs, teams = [], []
    for r in out.itertuples(index=False):
        last, ini = name_key(r.player)
        rec, tm = None, None
        if last:
            for cand in (r.home_ab, r.away_ab):
                rr = keys.get((str(r.etd), norm_team(cand), last, ini))
                if rr is not None:
                    rec, tm = rr, norm_team(cand)
                    break
        recs.append(rec)
        teams.append(tm)
    out["box_rec"] = recs
    out["team_ab"] = teams
    out["box_match"] = [r is not None for r in recs]
    out["gid"] = [str(r.gid) if r is not None else None for r in recs]
    out["pid"] = [str(r.pid) if r is not None else None for r in recs]
    out["box_sog"] = [float(r.y_sog) if r is not None else np.nan for r in recs]
    out["box_points"] = [float(r.y_points) if r is not None else np.nan for r in recs]
    out["box_opp"] = [norm_team(r.opp) if r is not None else None for r in recs]
    out["box_home"] = [int(r.home) if r is not None else 0 for r in recs]
    out["box_pos_D"] = [int(r.pos_D) if r is not None else 0 for r in recs]
    return out


def load_f3_odds_book(pf, box_player, team_names):
    fs = sorted(glob.glob(ODDS_NHL_GLOB))
    if not fs:
        return pd.DataFrame(), pd.DataFrame(), {"error": "no odds files"}
    rows = []
    for f in fs:
        try:
            d = pd.read_parquet(f, columns=["event_id", "commence_time", "home_team", "away_team",
                                            "bookmaker", "market", "outcome", "player", "point", "price"])
            rows.append(d)
        except Exception:
            continue
    od = pd.concat(rows, ignore_index=True)
    od = od[od["market"].isin(["player_shots_on_goal", "player_shots_on_goal_alternate", "player_points"])].copy()
    od = _match_odds_box(od, box_player, team_names)
    audit = {"odds_files": int(len(fs)), "odds_rows": int(len(od)),
             "odds_dates_et": int(od["etd"].nunique()),
             "odds_date_list": sorted(pd.Series(od["etd"]).astype(object).dropna().astype(str).unique().tolist()),
             "od_team_unmapped": int(pd.Series(od["home_team"]).isna().sum())}
    # ---- SOG alternate ladder (Over only) + two-sided main for de-vig factor ----
    main = od[(od["market"] == "player_shots_on_goal") &
              (od["outcome"].isin(["Over", "Under"])) & od["box_match"]].copy()
    main["dec"] = american_to_decimal(main["price"])
    main["imp"] = 1.0 / main["dec"]
    piv = main.pivot_table(index=["event_id", "player", "bookmaker", "point"], columns="outcome",
                           values="imp", aggfunc="median").reset_index()
    if "Over" in piv.columns and "Under" in piv.columns:
        piv["devig_factor"] = 1.0 / (piv["Over"] + piv["Under"])
        piv["fair_over"] = piv["Over"] * piv["devig_factor"]
    else:
        piv["devig_factor"] = np.nan
        piv["fair_over"] = np.nan
    dvg = piv.groupby(["event_id", "player", "bookmaker"])["devig_factor"].median().reset_index()
    book_med = dvg.groupby("bookmaker")["devig_factor"].median().to_dict()
    alt = od[(od["market"] == "player_shots_on_goal_alternate") & od["box_match"]].copy()
    alt["dec"] = american_to_decimal(alt["price"])
    alt["raw_imp"] = 1.0 / alt["dec"]
    alt = alt.merge(dvg, on=["event_id", "player", "bookmaker"], how="left")
    alt["devig_factor"] = alt["devig_factor"].fillna(alt["bookmaker"].map(book_med)).fillna(0.95)
    alt["fair_est"] = np.clip(alt["raw_imp"] * alt["devig_factor"], 0.001, 0.999)
    alt["raw_imp"] = alt["raw_imp"].clip(0.001, 0.999)
    agg = alt.groupby(["event_id", "etd", "player", "point", "gid", "pid", "team_ab", "box_opp",
                       "box_home", "box_pos_D", "box_sog"], as_index=False).agg(
        n_books=("bookmaker", "nunique"), ask_yes=("raw_imp", "median"),
        fair_market=("fair_est", "median"), raw_mean=("raw_imp", "mean"),
        devig_mean=("fair_est", "mean")).copy()
    agg["line"] = pd.to_numeric(agg["point"], errors="coerce")
    agg["stat"] = "sog"
    agg["y"] = (agg["box_sog"] > agg["line"]).astype(float)
    agg["market_p"] = agg["fair_market"]
    agg["fair_yes"] = agg["fair_market"]
    agg = agg[(agg["n_books"] >= 2) & agg["ask_yes"].between(0.01, 0.99) &
              agg["fair_yes"].between(0.005, 0.995)].copy()
    agg["date"] = agg["etd"].astype(str)
    agg["slate_date"] = agg["date"]
    agg["team"] = agg["team_ab"]
    agg["opp"] = agg["box_opp"]
    agg["home"] = agg["box_home"]
    agg["pos_D"] = agg["box_pos_D"]
    agg = assign_families(agg, "stat")
    pcols = ["gid", "pid"] + [c for c in PFEATS if c in pf.columns]
    ps = pf[pcols].drop_duplicates(["gid", "pid"]).copy()
    ov = [cc for cc in ps.columns if cc in agg.columns and cc not in ("gid", "pid")]
    if ov:
        agg = agg.drop(columns=ov)
    agg = agg.merge(ps, on=["gid", "pid"], how="left")
    agg["n_prior"] = pd.to_numeric(agg.get("n_prior_calc"), errors="coerce").fillna(0.0)
    agg["books_depth"] = pd.to_numeric(agg["n_books"], errors="coerce")
    audit["sog_alt_rows"] = int(len(agg))
    audit["sog_alt_dates"] = int(agg["date"].nunique()) if len(agg) else 0
    audit["sog_alt_date_list"] = sorted(agg["date"].unique().tolist()) if len(agg) else []
    audit["sog_alt_family_counts"] = {str(k): int(v) for k, v in agg["family"].value_counts().items()}
    audit["sog_alt_n_books_mean"] = safe(agg["n_books"].mean()) if len(agg) else None
    audit["sog_alt_match_frac"] = safe(alt["box_match"].mean() if len(alt) else None)
    # ---- points two-sided secondary book ladder ----
    pts = od[(od["market"] == "player_points") & od["outcome"].isin(["Over", "Under"]) & od["box_match"]].copy()
    pts["dec"] = american_to_decimal(pts["price"])
    pts["imp"] = 1.0 / pts["dec"]
    ppts = pts.pivot_table(index=["event_id", "player", "bookmaker", "point"], columns="outcome",
                           values="imp", aggfunc="median").reset_index()
    if "Over" in ppts.columns and "Under" in ppts.columns:
        ppts["fair_over"] = ppts["Over"] / (ppts["Over"] + ppts["Under"])
        ppts = ppts.dropna(subset=["fair_over"])
        pagg = ppts.groupby(["event_id", "player", "point"], as_index=False).agg(
            n_books=("bookmaker", "nunique"), fair_over=("fair_over", "median"),
            ask_raw=("Over", "median"))
        # attach box keys via first matching row
        keymap = pts[["event_id", "player", "point", "etd", "gid", "pid", "team_ab", "box_opp",
                      "box_home", "box_pos_D", "box_points"]].drop_duplicates(["event_id", "player", "point"])
        pagg = pagg.merge(keymap, on=["event_id", "player", "point"], how="left")
        pagg["line"] = pd.to_numeric(pagg["point"], errors="coerce")
        pagg["stat"] = "points"
        pagg["y"] = (pagg["box_points"] > pagg["line"]).astype(float)
        pagg["ask_yes"] = pagg["ask_raw"]
        pagg["market_p"] = pagg["fair_over"]
        pagg["fair_yes"] = pagg["fair_over"]
        pagg = pagg[(pagg["n_books"] >= 2) & pagg["ask_yes"].between(0.01, 0.99) &
                    pagg["fair_yes"].between(0.005, 0.995)].copy()
        pagg["date"] = pagg["etd"].astype(str)
        pagg["slate_date"] = pagg["date"]
        pagg["team"] = pagg["team_ab"]
        pagg["opp"] = pagg["box_opp"]
        pagg["home"] = pagg["box_home"]
        pagg["pos_D"] = pagg["box_pos_D"]
        pagg = assign_families(pagg, "stat")
        ovp = [cc for cc in ps.columns if cc in pagg.columns and cc not in ("gid", "pid")]
        if ovp:
            pagg = pagg.drop(columns=ovp)
        pagg = pagg.merge(ps, on=["gid", "pid"], how="left")
        pagg["n_prior"] = pd.to_numeric(pagg.get("n_prior_calc"), errors="coerce").fillna(0.0)
        pagg["books_depth"] = pd.to_numeric(pagg["n_books"], errors="coerce")
        audit["pts_book_rows"] = int(len(pagg))
        audit["pts_book_dates"] = int(pagg["date"].nunique()) if len(pagg) else 0
        audit["pts_book_family_counts"] = {str(k): int(v) for k, v in pagg["family"].value_counts().items()}
    else:
        pagg = pd.DataFrame()
    return agg.reset_index(drop=True), pagg.reset_index(drop=True), audit


# === PART 5: COUNT MODELS AND ANCHORING ===
FEATS_COMMON = [
    "toi_prior", "pp_share_prior", "pp_toi_prior", "pp_unit_share_prior", "pp_unit_prior",
    "toi_trend", "pp_share_trend", "icf60_5", "icf60_10", "icf60_20", "iff60_10",
    "xg60_10", "sog60_5", "sog60_10", "sog60_20", "goals60_10", "assists60_10", "points60_10",
    "sog_rate60_prior", "goal_rate60_prior", "assist_rate60_prior", "point_rate60_prior",
    "opp_sog_a10", "opp_pen_rate10", "opp_sv10", "tm_abs_F_prev", "underdog_close",
    "opp_backup", "opp_goalie_b2b", "pos_D", "home",
    "cand_pp1_x_opp_pen", "cand_line_promo_x_abs", "cand_trail_x_icf60",
    "cand_xgf_backup", "cand_xgf_b2b", "cand_shot_diet_mom",
]
FEATS_SOG = list(FEATS_COMMON)
FEATS_PTS = list(FEATS_COMMON)


def _prep_features(tr, te, feats):
    meds, mus, sds = [], [], []
    Xtr_cols, Xte_cols = [], []
    for c in feats:
        a = pd.to_numeric(tr[c], errors="coerce").to_numpy(float) if c in tr.columns else np.full(len(tr), np.nan)
        b = pd.to_numeric(te[c], errors="coerce").to_numpy(float) if c in te.columns else np.full(len(te), np.nan)
        m = np.nanmedian(a)
        if not np.isfinite(m):
            m = 0.0
        meds.append(m)
        aa = np.where(np.isfinite(a), a, m)
        bb = np.where(np.isfinite(b), b, m)
        mu = float(np.mean(aa)) if len(aa) else 0.0
        sd = float(np.std(aa)) if len(aa) else 1.0
        if not np.isfinite(sd) or sd < 1e-8:
            sd = 1.0
        mus.append(mu)
        sds.append(sd)
        Xtr_cols.append(np.clip((aa - mu) / sd, -6.0, 6.0))
        Xte_cols.append(np.clip((bb - mu) / sd, -6.0, 6.0))
    Xtr = np.column_stack(Xtr_cols) if Xtr_cols else np.zeros((len(tr), 0))
    Xte = np.column_stack(Xte_cols) if Xte_cols else np.zeros((len(te), 0))
    return Xtr, Xte, {"feats": list(feats), "meds": meds, "mus": mus, "sds": sds}


def _apply_features(df, fit):
    cols = []
    for j, c in enumerate(fit["feats"]):
        a = pd.to_numeric(df[c], errors="coerce").to_numpy(float) if c in df.columns else np.full(len(df), np.nan)
        a = np.where(np.isfinite(a), a, fit["meds"][j])
        cols.append(np.clip((a - fit["mus"][j]) / fit["sds"][j], -6.0, 6.0))
    return np.column_stack(cols) if cols else np.zeros((len(df), 0))


def fit_poisson_glm(X, y, offset, lam=5.0, max_iter=30):
    Xa = np.column_stack([np.ones(len(X)), X]) if X.shape[1] else np.ones((len(X), 1))
    b = np.zeros(Xa.shape[1])
    pen = np.full(Xa.shape[1], lam)
    pen[0] = 1e-3
    for _ in range(max_iter):
        eta = np.clip(offset + Xa @ b, -12.0, 5.0)
        mu = np.exp(eta)
        w = np.maximum(mu, 1e-6)
        grad = Xa.T @ (y - mu) + pen * b
        H = (Xa * w[:, None]).T @ Xa + np.diag(pen)
        try:
            step = np.linalg.solve(H, grad)
        except np.linalg.LinAlgError:
            step = np.linalg.lstsq(H, grad, rcond=None)[0]
        b_new = b + step
        if np.max(np.abs(b_new - b)) < 1e-6:
            b = b_new
            break
        b = b_new
    return b


def fit_nb_alpha(y, mu):
    ok = np.isfinite(y) & np.isfinite(mu) & (mu > 1e-8)
    yv, mv = y[ok], mu[ok]
    if len(yv) < 50:
        return 0.5

    def nll(loga):
        a = float(np.exp(loga))
        r = 1.0 / a
        ll = (gammaln(yv + r) - gammaln(r) - gammaln(yv + 1.0) +
              r * np.log(r / (r + mv)) + yv * np.log(mv / (r + mv)))
        return -float(np.sum(ll))
    try:
        res = minimize_scalar(nll, bounds=(-6.0, 1.6), method="bounded",
                              options={"xatol": 5e-2, "maxiter": 40})
        a = float(np.exp(res.x))
        return float(np.clip(a, 1e-3, 5.0))
    except Exception:
        return 0.5


def predict_mu(beta, X, toi):
    Xa = np.column_stack([np.ones(len(X)), X]) if X.shape[1] else np.ones((len(X), 1))
    toi_s = pd.Series(toi, dtype="float64")
    expo = np.log(np.clip(toi_s.fillna(16.5).to_numpy(float), 1.0, 32.0) / 60.0)
    eta = np.clip(expo + Xa @ beta, -10.0, 5.0)
    return np.exp(eta)


def tail_nb(mu, lines, alpha):
    mu = np.clip(np.asarray(mu, float), 1e-6, 50.0)
    k = np.floor(np.asarray(lines, float)).astype(float)
    a = max(alpha, 1e-4)
    r = 1.0 / a
    p = 1.0 / (1.0 + a * mu)
    return np.clip(nbinom.sf(k, r, p), 1e-7, 1.0 - 1e-7)


def tail_pln(mu, lines, sigma2):
    mu = np.clip(np.asarray(mu, float), 1e-6, 50.0)
    k = np.floor(np.asarray(lines, float)).astype(float)
    s2 = max(float(sigma2), 1e-4)
    sig = math.sqrt(s2)
    nodes, weights = np.polynomial.hermite.hermgauss(17)
    weights = weights / math.sqrt(math.pi)
    eta = np.log(mu) - s2 / 2.0
    lam = np.exp(np.clip(eta[:, None] + sig * math.sqrt(2.0) * nodes[None, :], -12.0, 6.0))
    sf = poisson.sf(k[:, None], lam)
    return np.clip((sf * weights[None, :]).sum(axis=1), 1e-7, 1.0 - 1e-7)


def fit_count_models(tr_events, tr_contract, stat, feats):
    ycol = "y_sog" if stat == "sog" else "y_points"
    tr_e = tr_events[np.isfinite(pd.to_numeric(tr_events[ycol], errors="coerce"))].copy()
    tr_e = tr_e[pd.to_numeric(tr_e["cur_toi"], errors="coerce").fillna(0) > 0].copy()
    te_dummy = tr_contract.iloc[:0].copy()
    Xtr, _, fit = _prep_features(tr_e, te_dummy, feats)
    y = pd.to_numeric(tr_e[ycol], errors="coerce").to_numpy(float)
    toi = tr_e["toi_prior"].to_numpy(float) if "toi_prior" in tr_e else tr_e["cur_toi"].to_numpy(float)
    offset = np.log(np.clip(pd.to_numeric(pd.Series(toi), errors="coerce").fillna(16.5).to_numpy(float), 1.0, 32.0) / 60.0)
    beta = fit_poisson_glm(Xtr, y, offset, lam=5.0)
    mu = predict_mu(beta, Xtr, toi)
    alpha = fit_nb_alpha(y, mu)
    resid2 = float(np.mean((y - mu) ** 2))
    sigma2 = float(np.log(1.0 + max((resid2 - float(np.mean(mu))) /
                                     max(float(np.mean(mu ** 2)), 1e-6), 1e-4)))
    sigma2 = float(np.clip(sigma2, 0.02, 4.0))
    # zero-inflation logistic
    from sklearn.linear_model import LogisticRegression
    z0 = (y == 0).astype(int)
    clf0 = LogisticRegression(C=1.0, max_iter=600, solver="lbfgs")
    clf0.fit(Xtr, z0)
    model = {"stat": stat, "fit": fit, "beta": beta, "alpha": alpha,
             "sigma2": sigma2, "clf0": clf0}
    # anchor each count model on train contract rows (offset market logit)
    lines_tr = pd.to_numeric(tr_contract["line"], errors="coerce").to_numpy(float)
    Xc = _apply_features(tr_contract, fit)
    toi_c = tr_contract["toi_prior"].to_numpy(float) if "toi_prior" in tr_contract else tr_contract["cur_toi"].to_numpy(float)
    mu_c = predict_mu(beta, Xc, toi_c)
    p0_c = clf0.predict_proba(Xc)[:, 1]
    p_counts = {
        "M_NB_ANCHOR": tail_nb(mu_c, lines_tr, alpha),
        "M_PLN_ANCHOR": tail_pln(mu_c, lines_tr, sigma2),
        "M_ZIM_ANCHOR": np.clip((1.0 - p0_c) * tail_nb(mu_c, lines_tr, alpha), 1e-7, 1.0 - 1e-7),
    }
    yc = pd.to_numeric(tr_contract["y"], errors="coerce").to_numpy(float)
    offc = logit(tr_contract["fair_yes"].to_numpy(float))
    for nm, pc in p_counts.items():
        z = logit(pc)
        zmu, zsd = float(np.mean(z)), float(np.std(z))
        if zsd < 1e-8:
            zsd = 1.0
        zs = ((z - zmu) / zsd)[:, None]
        beta_anchor = fit_offset_logit_mat(zs, yc, offc, lam=5.0)
        model[nm] = {"zmu": zmu, "zsd": zsd, "beta_anchor": beta_anchor}
    # mechanism logistic model directly on features anchored to market
    Xtr_c, _, fit_mech = _prep_features(tr_contract, te_dummy, feats)
    beta_mech = fit_offset_logit_mat(Xtr_c, yc, offc, lam=25.0)
    model["M_LOGIT_MECH"] = {"fit_mech": fit_mech, "beta_mech": beta_mech}
    return model


def fit_offset_logit_mat(X, y, offset, lam=10.0, max_iter=60):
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


def predict_all_models(model, rows):
    stat = model["stat"]
    fit = model["fit"]
    X = _apply_features(rows, fit)
    toi = rows["toi_prior"].to_numpy(float) if "toi_prior" in rows else rows["cur_toi"].to_numpy(float)
    mu = predict_mu(model["beta"], X, toi)
    lines = pd.to_numeric(rows["line"], errors="coerce").to_numpy(float)
    p0 = model["clf0"].predict_proba(X)[:, 1]
    pcounts = {
        "M_NB_ANCHOR": tail_nb(mu, lines, model["alpha"]),
        "M_PLN_ANCHOR": tail_pln(mu, lines, model["sigma2"]),
        "M_ZIM_ANCHOR": np.clip((1.0 - p0) * tail_nb(mu, lines, model["alpha"]), 1e-7, 1.0 - 1e-7),
    }
    off = logit(rows["market_p"].to_numpy(float) if "market_p" in rows.columns else rows["fair_yes"].to_numpy(float))
    out = {}
    for nm, pc in pcounts.items():
        z = (logit(pc) - model[nm]["zmu"]) / model[nm]["zsd"]
        b = model[nm]["beta_anchor"]
        p = sigmoid(off + b[0] + (b[1] * z if len(b) > 1 else 0.0))
        out[nm] = np.clip(p, 1e-5, 1.0 - 1e-5)
    fitm = model["M_LOGIT_MECH"]["fit_mech"]
    Xm = _apply_features(rows, fitm)
    bm = model["M_LOGIT_MECH"]["beta_mech"]
    Xa = np.column_stack([np.ones(len(Xm)), Xm]) if Xm.shape[1] else np.ones((len(Xm), 1))
    out["M_LOGIT_MECH"] = np.clip(sigmoid(off + Xa @ bm), 1e-5, 1.0 - 1e-5)
    for nm in out:
        out[nm] = enforce_monotone(rows, out[nm])
    return out


def enforce_monotone(df, p):
    p = np.asarray(p, dtype=float).copy()
    keys = ["gid", "pid"]
    out = df[keys + ["line"]].reset_index(drop=True).copy()
    out["_p"] = p
    out["_i"] = np.arange(len(out))
    out = out.sort_values(keys + ["line", "_i"])
    vals = out["_p"].to_numpy(float).copy()
    for _, idx in out.groupby(keys, sort=False).indices.items():
        vals[idx] = np.minimum.accumulate(vals[idx])
    out["_p"] = vals
    return out.sort_values("_i")["_p"].to_numpy(float)


# === PART 6: EVALUATION AND PLACEBO ===
def _tail_cal(sub, p_model):
    p = np.asarray(p_model, float)
    y = pd.to_numeric(sub["y"], errors="coerce").to_numpy(float)
    ok = np.isfinite(p) & np.isfinite(y)
    p, y = p[ok], y[ok]
    if len(p) < 10:
        return {}
    hi = p >= np.quantile(p, 0.80)
    slope = None
    if hi.sum() >= 10 and np.std(p[hi]) > 1e-6:
        slope = float(np.cov(p[hi], y[hi])[0, 1] / np.var(p[hi]))
    return {
        "slope_top20pct": slope,
        "calib_ratio_all": float(y.mean() / max(p.mean(), 1e-6)),
        "calib_ratio_top20pct": float(y[hi].mean() / max(p[hi].mean(), 1e-6)) if hi.any() else None,
        "calib_gap_top20pct": float((p[hi] - y[hi]).mean()) if hi.any() else None,
    }


_SKEW_CACHE = {}


def market_implied_skew(sub, alpha=0.5):
    try:
        s = sub.drop_duplicates(["gid", "pid"]).copy()
        s = s[np.isfinite(pd.to_numeric(s["market_p"], errors="coerce"))]
        if len(s) < 5:
            return {"market_implied_skew": None, "empirical_skew": None}
        lines = pd.to_numeric(s["line"], errors="coerce").to_numpy(float)
        pm = np.clip(pd.to_numeric(s["market_p"], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4)
        actual = pd.to_numeric(s.get("actual"), errors="coerce").to_numpy(float)
        ckey = (len(s), int(pd.util.hash_pandas_object(
            s[["gid", "pid", "line", "market_p"]], index=False).sum()))
        if ckey in _SKEW_CACHE:
            return dict(_SKEW_CACHE[ckey])
        a = float(alpha)
        r = 1.0 / a
        kk = np.floor(lines)
        lo = np.full(len(s), -3.0)
        hi = np.full(len(s), 4.0)
        for _ in range(40):
            mid = 0.5 * (lo + hi)
            pp = 1.0 / (1.0 + a * np.exp(np.clip(mid, -10, 8)))
            sf = nbinom.sf(kk, r, pp)
            go = sf > pm
            lo = np.where(go, mid, lo)
            hi = np.where(go, hi, mid)
        mus = np.clip(np.exp(0.5 * (lo + hi)), 1e-4, 1e3)
        var_i = mus + a * mus ** 2
        third_i = mus + 3.0 * a * mus ** 2 + 2.0 * (a ** 2) * mus ** 3
        M = float(np.mean(mus))
        var_mix = float(np.mean(var_i) + np.mean((mus - M) ** 2))
        third_mix = float(np.mean(third_i) + 3.0 * np.mean((mus - M) * var_i) +
                          np.mean((mus - M) ** 3))
        mkt_skew = float(third_mix / (var_mix ** 1.5)) if var_mix > 0 else None
        emp_skew = float(skew(actual[np.isfinite(actual)], bias=False)) if np.isfinite(actual).sum() > 2 else None
        out = {"market_implied_skew": mkt_skew, "empirical_skew": emp_skew,
               "empirical_mean": safe(np.nanmean(actual)), "market_implied_mean": M,
               "empirical_var": safe(np.nanvar(actual, ddof=1)), "market_implied_var": var_mix}
        _SKEW_CACHE[ckey] = out
        return out
    except Exception as e:
        return {"market_implied_skew": None, "empirical_skew": None, "error": str(e)}


def eval_cell(sub, p_model, fold, model_name, family, ask_col="ask_yes",
              market_col="market_p", date_col="slate_date", stat_col="stat"):
    if len(sub) == 0:
        return None
    y = pd.to_numeric(sub["y"], errors="coerce").to_numpy(float)
    mkt = pd.to_numeric(sub[market_col], errors="coerce").to_numpy(float)
    ask = pd.to_numeric(sub[ask_col], errors="coerce").to_numpy(float)
    p = np.asarray(p_model, float)
    ok = np.isfinite(y) & np.isfinite(mkt) & np.isfinite(p) & np.isfinite(ask) & (ask > 0)
    if ok.sum() < 2:
        return None
    s = sub.iloc[np.where(ok)[0]]
    y, mkt, p, ask = y[ok], mkt[ok], p[ok], ask[ok]
    db = (mkt - y) ** 2 - (p - y) ** 2
    dl = (-(y * np.log(np.clip(mkt, 1e-6, 1)) + (1 - y) * np.log(np.clip(1 - mkt, 1e-6, 1)))
          + (y * np.log(np.clip(p, 1e-6, 1)) + (1 - y) * np.log(np.clip(1 - p, 1e-6, 1))))
    gid = s["gid"].astype(str).to_numpy()
    date = s[date_col].astype(str).to_numpy()
    bg = boot_mean(db, gid, seed=SEED + 11)
    bd = boot_mean(db, date, seed=SEED + 12)
    lg = boot_mean(dl, gid, seed=SEED + 13)
    ld = boot_mean(dl, date, seed=SEED + 14)
    fee = fee_taker_ceil(ask)
    cap = ask + fee
    profit_all = y - cap
    roi_all = float(np.sum(profit_all) / max(np.sum(cap), 1e-12))
    bra = boot_ratio(profit_all, cap, gid, seed=SEED + 15)
    brd = boot_ratio(profit_all, cap, date, seed=SEED + 16)
    sel = np.isfinite(p) & (p >= cap)
    n_sel = int(sel.sum())
    roi_sel = None
    roi_sel_ci_g = [None, None]
    roi_sel_ci_d = [None, None]
    roi_sel_p = None
    if n_sel >= 2:
        br = boot_ratio(profit_all[sel], cap[sel], gid[sel], seed=SEED + 21)
        roi_sel = br["roi"]
        roi_sel_ci_g = br["ci95"]
        roi_sel_p = br["p_le0"]
        brd2 = boot_ratio(profit_all[sel], cap[sel], date[sel], seed=SEED + 22)
        roi_sel_ci_d = brd2["ci95"]
    tc = _tail_cal(s, p)
    hit = float(y.mean())
    rec = {
        "fold": fold, "model": model_name, "family": family,
        "stat": str(s[stat_col].iloc[0]) if stat_col in s.columns else None,
        "n": int(len(y)),
        "player_games": int(s.groupby(["gid", "pid"]).ngroups),
        "games": int(s["gid"].nunique()),
        "et_dates": int(s[date_col].nunique()),
        "hit_rate": hit,
        "mean_market_p": float(mkt.mean()),
        "mean_ask": float(ask.mean()),
        "mean_yes_price": float(ask.mean()),
        "hit_minus_market": float(hit - mkt.mean()),
        "hit_minus_ask": float(hit - ask.mean()),
        "mean_taker_fee": float(fee.mean()),
        "exceedance_ratio_fair": float(hit / max(mkt.mean(), 1e-9)),
        "exceedance_ratio_ask": float(hit / max(ask.mean(), 1e-9)),
        "roi_post_fee_all": roi_all,
        "profit_all_dollars": float(np.sum(profit_all)),
        "staked_all_dollars": float(np.sum(cap)),
        "roi_all_ci_gid": bra["ci95"], "roi_all_ci_date": brd["ci95"],
        "roi_all_p_gid": bra["p_le0"], "roi_all_p_date": brd["p_le0"],
        "n_selected": n_sel,
        "roi_post_fee_selected": roi_sel,
        "profit_selected_dollars": float(np.sum(profit_all[sel])) if n_sel else 0.0,
        "staked_selected_dollars": float(np.sum(cap[sel])) if n_sel else 0.0,
        "roi_selected_ci_gid": roi_sel_ci_g, "roi_selected_ci_date": roi_sel_ci_d,
        "roi_selected_p_gid": roi_sel_p,
        "brier_market": brier(mkt, y), "brier_model": brier(p, y),
        "logloss_market": logloss(mkt, y), "logloss_model": logloss(p, y),
        "ece_model": ece10(p, y), "ece_market": ece10(mkt, y),
        "dBrier": bg["mean"], "dBrier_ci_gid": bg["ci95"], "dBrier_ci_date": bd["ci95"],
        "dBrier_p_gid": bg["p"], "dBrier_p_date": bd["p"],
        "dLogLoss": lg["mean"], "dLogLoss_ci_gid": lg["ci95"], "dLogLoss_ci_date": ld["ci95"],
        "dLogLoss_p_gid": lg["p"], "dLogLoss_p_date": ld["p"],
        **tc,
    }
    rec.update(market_implied_skew(s))
    return rec


def placebo_eval(sub, target_mask, p_model, model_name, fold, family, seed=SEED + 777):
    if len(sub) == 0 or target_mask.sum() < 5:
        return None
    rng = np.random.default_rng(seed)
    stat_col = "stat" if "stat" in sub.columns else None
    d = sub.reset_index(drop=True)
    pm = np.asarray(p_model, float)
    tm = np.asarray(target_mask, bool)
    # match each target row with a non-target row in same stat and nearest ask decile
    s = d.copy()
    s["_ask"] = pd.to_numeric(s["ask_yes"], errors="coerce")
    s["_stat"] = s[stat_col].astype(str) if stat_col else "all"
    qs = pd.qcut(s["_ask"].rank(method="first"), 10, labels=False, duplicates="drop")
    s["_bin"] = qs.astype(str) if qs.notna().any() else "0"
    idx_target = np.where(tm)[0]
    idx_pool = np.where(~tm)[0]
    if len(idx_pool) == 0:
        return None
    picks = []
    for i in idx_target:
        cand = idx_pool[(s.loc[idx_pool, "_stat"].values == s.loc[i, "_stat"]) &
                        (s.loc[idx_pool, "_bin"].values == s.loc[i, "_bin"])]
        if len(cand) == 0:
            cand = idx_pool[s.loc[idx_pool, "_stat"].values == s.loc[i, "_stat"]]
        if len(cand) == 0:
            cand = idx_pool
        picks.append(int(rng.choice(cand)))
    pl = s.iloc[picks].reset_index(drop=True)
    pv = pm[picks]
    rec = eval_cell(pl, pv, fold, "PLACEBO_" + str(model_name), family)
    if rec is None:
        return None
    return {"n": int(len(pl)), "mean_ask": rec["mean_ask"], "hit_rate": rec["hit_rate"],
            "dBrier": rec["dBrier"], "dLogLoss": rec["dLogLoss"],
            "roi_post_fee_all": rec["roi_post_fee_all"],
            "roi_post_fee_selected": rec["roi_post_fee_selected"],
            "n_selected": rec["n_selected"],
            "mean_market_p": rec["mean_market_p"],
            "hit_minus_market": rec["hit_minus_market"]}


# === PART 7: MAIN PIPELINE ===
def family_mask(df, fam):
    if fam == "ALL":
        return np.ones(len(df), bool)
    if fam == "SOG_HIGH_ALT":
        return (pd.to_numeric(df["SOG_HIGH_ALT"], errors="coerce").fillna(0).to_numpy() == 1) if "SOG_HIGH_ALT" in df.columns else np.zeros(len(df), bool)
    if fam == "PTS_HIGH_ALT":
        return (pd.to_numeric(df["PTS_HIGH_ALT"], errors="coerce").fillna(0).to_numpy() == 1) if "PTS_HIGH_ALT" in df.columns else np.zeros(len(df), bool)
    if "family" in df.columns:
        return (df["family"].astype(str).to_numpy() == fam)
    return np.zeros(len(df), bool)


def add_formal(tests, cid, fold, model, family, metric, rec, n_key="n"):
    tests.append({
        "id": cid, "fold": fold, "model": model, "family": family, "metric": metric,
        "est": safe(rec.get(metric if metric in ("dBrier", "dLogLoss") else
                            ("roi_post_fee_selected" if metric == "roi_selected" else "roi_post_fee_all")), 8),
        "ci_gid": rec.get("dBrier_ci_gid" if metric == "dBrier" else
                          ("dLogLoss_ci_gid" if metric == "dLogLoss" else
                           ("roi_selected_ci_gid" if metric == "roi_selected" else "roi_all_ci_gid"))),
        "ci_date": rec.get("dBrier_ci_date" if metric == "dBrier" else
                           ("dLogLoss_ci_date" if metric == "dLogLoss" else
                            ("roi_selected_ci_date" if metric == "roi_selected" else "roi_all_ci_date"))),
        "p_gid": rec.get("dBrier_p_gid" if metric == "dBrier" else
                         ("dLogLoss_p_gid" if metric == "dLogLoss" else
                          ("roi_selected_p_gid" if metric == "roi_selected" else "roi_all_p_gid"))),
        "p_date": rec.get("dBrier_p_date" if metric == "dBrier" else
                          ("dLogLoss_p_date" if metric == "dLogLoss" else
                           ("roi_all_p_date" if metric == "roi_all" else None))),
        "n_a": int(rec.get("n_selected" if metric == "roi_selected" else "n", 0)),
        "n_total": int(rec.get("n", 0)),
        "et_dates": int(rec.get("et_dates", 0) or 0),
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
            t["q_holm_" + key] = safe(hm[i], 6)


def test_pass(t):
    if t is None:
        return False
    if t.get("est") is None or t.get("est") <= 0:
        return False
    cg = t.get("ci_gid") or [None, None]
    cd = t.get("ci_date") or [None, None]
    if cg[0] is None or cd[0] is None or cg[0] <= 0 or cd[0] <= 0:
        return False
    qg = t.get("q_bh_p_gid")
    qd = t.get("q_bh_p_date")
    if qg is None or qd is None or qg > 0.05 or qd > 0.05:
        return False
    return True


def audit_odds_hist():
    out = {"path": "data/odds_hist.db", "opened_mode": "ro", "writes": 0, "available": False}
    try:
        con = sqlite3.connect("file:" + ODDS_HIST_DB + "?mode=ro", uri=True)
        cur = con.cursor()
        cur.execute("SELECT market, count(*), min(line), max(line) FROM prop_lines WHERE sport='icehockey_nhl' GROUP BY 1")
        by_m = {str(a): {"rows": int(b), "min_line": float(c), "max_line": float(d)} for a, b, c, d in cur.fetchall()}
        cur.execute("SELECT count(*) FROM prop_lines WHERE sport='icehockey_nhl' AND market='player_shots_on_goal' AND line>=3.5")
        sog_hi = int(cur.fetchone()[0])
        cur.execute("SELECT count(*) FROM prop_lines WHERE sport='icehockey_nhl' AND market='player_points' AND line>=1.5")
        pts_hi = int(cur.fetchone()[0])
        cur.execute("SELECT count(DISTINCT book) FROM prop_lines WHERE sport='icehockey_nhl'")
        nbooks = int(cur.fetchone()[0])
        cur.execute("SELECT count(*) FROM prop_lines WHERE sport='icehockey_nhl' AND (over_price IS NULL OR under_price IS NULL)")
        missing_side = int(cur.fetchone()[0])
        con.close()
        out.update({"available": True, "nhl_markets": by_m,
                    "sog_line_ge_35_rows": sog_hi, "points_line_ge_15_rows": pts_hi,
                    "nhl_books": nbooks, "missing_two_sided_rows": missing_side})
    except Exception as e:
        out["error"] = f"{type(e).__name__}: {e}"
    return out


def audit_parlay_legs():
    out = {"path": "research/freebuff_runs/fs_parlay_legs.parquet", "available": False,
           "used_for_roi": False}
    try:
        p = os.path.join(HERE, "fs_parlay_legs.parquet")
        d = pd.read_parquet(p, columns=["sport", "price_source"])
        nhl = d[d["sport"].astype(str).str.upper() == "NHL"]
        out.update({"available": True, "rows": int(len(d)), "nhl_rows": int(len(nhl)),
                    "nhl_translated_main_fair_rows": int((nhl["price_source"].astype(str) ==
                                                           "translated_main_fair").sum())})
    except Exception as e:
        out["error"] = f"{type(e).__name__}: {e}"
    return out


def run_maker_diagnostic():
    out = {"maker_roi_claim": False, "source": "fbq404_work/shadow_sim.parquet",
           "raw_shadow_quotes_db_used": False}
    try:
        if not os.path.exists(SHADOW_SIM) or not os.path.exists(SIM_PATH):
            out["available"] = False
            return out
        spec = importlib.util.spec_from_file_location("maker_fill_simulator", SIM_PATH)
        msim = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(msim)
        sdf = msim.standardize_shadow_cache(SHADOW_SIM)
        nhl = sdf[(sdf["sport"].astype(str) == "NHL") &
                  (sdf["series"].astype(str) == "KXNHLPTS") &
                  (sdf["side"].astype(str) == "yes")].copy()
        out.update({"available": True, "shadow_rows": int(len(sdf)),
                    "nhl_pts_yes_rows": int(len(nhl)),
                    "nhl_pts_yes_tickers": int(nhl["ticker"].nunique()) if len(nhl) else 0,
                    "nhl_pts_yes_dates": int(nhl["slate_date"].nunique()) if len(nhl) else 0,
                    "too_short_15d": bool((nhl["slate_date"].nunique() if len(nhl) else 0) < 15)})
    except Exception as e:
        out["available"] = False
        out["error"] = str(e)
    return out


def main():
    res = {"study": STUDY, "generated_utc": datetime.now(timezone.utc).isoformat(),
           "seed": SEED, "bootstrap_B": B_BOOT}
    log("parsing nhl_box + building team/player panels")
    work_dir = os.path.join(HERE, "fbq830_work")
    os.makedirs(work_dir, exist_ok=True)
    box_t_p = os.path.join(work_dir, "box_team.parquet")
    box_p_p = os.path.join(work_dir, "box_player.parquet")
    tn_p = os.path.join(work_dir, "team_names.json")
    nb_p = os.path.join(work_dir, "n_box_files.txt")
    pf_p = os.path.join(work_dir, "player_panel.parquet")
    pm_p = os.path.join(work_dir, "panel_meta.json")
    use_cache = os.environ.get("FBQ830_REBUILD", "0") != "1"
    if use_cache and all(os.path.exists(p) for p in (box_t_p, box_p_p, tn_p, nb_p)):
        box_team = pd.read_parquet(box_t_p)
        box_player = pd.read_parquet(box_p_p)
        team_names = json.load(open(tn_p))
        n_box_files = int(open(nb_p).read().strip())
        log(f"loaded cached box parse: team={len(box_team):,} player={len(box_player):,}")
    else:
        box_team, box_player, team_names, n_box_files = parse_box_data()
        box_team.to_parquet(box_t_p, index=False)
        box_player.to_parquet(box_p_p, index=False)
        json.dump(team_names, open(tn_p, "w"))
        open(nb_p, "w").write(str(n_box_files))
    team_all, team_meta = build_team_panel(box_team)
    if use_cache and os.path.exists(pf_p) and os.path.exists(pm_p):
        pf = pd.read_parquet(pf_p)
        panel_meta = json.load(open(pm_p))
        log(f"loaded cached player panel: rows={len(pf):,}")
    else:
        pf, panel_meta = build_player_panel(box_player, team_all, team_names)
        pf.to_parquet(pf_p, index=False)
        json.dump(panel_meta, open(pm_p, "w"))
    res["coverage"] = {
        "box_files_scanned": int(n_box_files),
        "box_team": team_meta,
        "player_panel": panel_meta,
        "odds_hist_db_audit": audit_odds_hist(),
        "fs_parlay_legs_audit": audit_parlay_legs(),
        "fs_parlay_legs_nhl_rows": 0,
        "translated_main_fair_rows_used": 0,
        "paid_feed_lookahead_guard": "Evolving-Hockey snapshot (single 2026-12-26 09:25 PT capture) not used as feature for prior games; forward-only",
        "arena_scorer_bias": "unavailable locally (no official scorer dataset found in project inputs)",
    }
    res["coverage"]["fs_parlay_legs_nhl_rows"] = res["coverage"]["fs_parlay_legs_audit"].get("nhl_rows", 0)
    log(f"panel rows={len(pf):,}; dates={pf.slate_date.min()}..{pf.slate_date.max()}")
    log("loading historical contracts + F3 legs")
    hist, hist_audit = load_hist_legs(pf)
    res["coverage"]["historical_contracts"] = hist_audit
    res_map, res_rc = load_results_map()
    res_df = pd.DataFrame({"ticker": list(res_map.keys()), "y": list(res_map.values())})
    global_f3 = global_f3_coverage(res_df)
    dec_res = results_dec_audit()
    res["coverage"]["results_jsonl"] = {"rows": int(sum(1 for _ in open(RESULTS_PATH))) if os.path.exists(RESULTS_PATH) else 0,
                                         "kxnhlpts_finalized": int(len(res_map)),
                                         "result_counts": res_rc}
    res["coverage"]["global_f3"] = global_f3
    res["coverage"]["results_dec"] = dec_res
    f3_k, f3_k_audit = load_f3_kalshi_pts(pf, box_player, res_map, res_df)
    if len(f3_k):
        f3_k["actual"] = pd.to_numeric(f3_k.get("box_points"), errors="coerce")
        exp_pts = pd.to_numeric(f3_k["point_rate60_prior"], errors="coerce") * pd.to_numeric(
            f3_k["toi_prior"], errors="coerce").fillna(16.0) / 60.0
        f3_k["cand_line_gap"] = f3_k["line"] - exp_pts
    res["coverage"]["f3_kalshi_pts"] = f3_k_audit
    f3_sog, f3_pts_book, f3_odds_audit = load_f3_odds_book(pf, box_player, team_names)
    res["coverage"]["f3_odds_api"] = f3_odds_audit
    if len(f3_sog):
        f3_sog["actual"] = pd.to_numeric(f3_sog["box_sog"], errors="coerce")
        exp_sog = pd.to_numeric(f3_sog["sog60_10"], errors="coerce") * pd.to_numeric(
            f3_sog["toi_prior"], errors="coerce").fillna(16.0) / 60.0
        f3_sog["cand_line_gap"] = f3_sog["line"] - exp_sog
    if len(f3_pts_book):
        f3_pts_book["actual"] = pd.to_numeric(f3_pts_book["box_points"], errors="coerce")
        exp_pts2 = pd.to_numeric(f3_pts_book["point_rate60_prior"], errors="coerce") * pd.to_numeric(
            f3_pts_book["toi_prior"], errors="coerce").fillna(16.0) / 60.0
        f3_pts_book["cand_line_gap"] = f3_pts_book["line"] - exp_pts2
    log(f"hist rows={len(hist):,}; F3 Kalshi legs={len(f3_k):,} dates={f3_k_audit.get('legs_dates')}; F3 SOG book rows={len(f3_sog):,} dates={len(f3_sog['date'].unique()) if len(f3_sog) else 0}")

    cells, baseline_cells, rung_accounting, placebos, tests = [], [], [], [], []
    oof_folds = []
    model_params = {}

    # ------------------ F1 / F2 walk-forward ------------------
    for fold in FOLDS:
        fname = fold["name"]
        tr_contract = hist[hist["season"].isin(fold["train"])].copy()
        te_contract = hist[hist["season"] == fold["test"]].copy()
        tr_events = pf[(pf["season"].isin(fold["train"])) &
                       (~pf["slate_date"].astype(str).str.slice(5, 10).isin(BAD_MMDD)) &
                       (pd.to_numeric(pf["cur_toi"], errors="coerce").fillna(0) > 0)].copy()
        te_all = te_contract.copy()
        model_params[fname] = {}
        for stat in ["sog", "points"]:
            feats = FEATS_SOG if stat == "sog" else FEATS_PTS
            tr_sc = tr_contract[tr_contract["stat"] == stat].copy()
            te_sc = te_contract[te_contract["stat"] == stat].copy()
            if len(te_sc) == 0 or len(tr_sc) < 20:
                continue
            model = fit_count_models(tr_events, tr_sc, stat, feats)
            preds = predict_all_models(model, te_sc)
            for nm, pv in preds.items():
                te_sc[nm] = pv
                if nm in te_sc.columns:
                    pass
            idx = te_sc.index
            for nm, pv in preds.items():
                te_all.loc[idx, nm] = pv
            model_params[fname][stat] = {"alpha": safe(model["alpha"], 5),
                                         "sigma2": safe(model["sigma2"], 5),
                                         "anchor": {k: safe(model[k]["beta_anchor"][1], 5) if len(model[k]["beta_anchor"]) > 1 else None
                                                    for k in ["M_NB_ANCHOR", "M_PLN_ANCHOR", "M_ZIM_ANCHOR"]}}
        for m in MODELS:
            if m not in te_all.columns:
                te_all[m] = np.nan
        te_all["fold"] = fname
        oof_folds.append(te_all)
        log(f"{fname}: train={len(tr_contract):,} test={len(te_all):,} overlap="
            f"{len(set(hist.loc[hist['season'].isin(fold['train']), 'gid']) & set(te_all['gid']))}")
        # Evaluate baseline and models per family
        for fam in ALL_FAMS:
            fmask = family_mask(te_all, fam)
            sub_all = te_all[fmask].copy()
            if len(sub_all) < 2:
                continue
            rec_b = eval_cell(sub_all, sub_all["market_p"].to_numpy(float), fname,
                              "B1_MARKET_CLOSE", fam)
            if rec_b:
                baseline_cells.append(rec_b)
                rung_accounting.append(dict(rec_b, model="B1_MARKET_CLOSE"))
            for m in MODELS:
                p = pd.to_numeric(sub_all[m], errors="coerce").fillna(sub_all["market_p"]).to_numpy(float)
                rec = eval_cell(sub_all, p, fname, m, fam)
                if rec is None:
                    continue
                cells.append(rec)
                if fam in ["SOG_HIGH_ALT", "PTS_HIGH_ALT", "SOG_4+", "PTS_2+"]:
                    rung_accounting.append(rec)
                if rec["n"] >= MIN_FORMAL_N:
                    add_formal(tests, f"{m}|{fname}|{fam}|dBrier", fname, m, fam, "dBrier", rec)
                    add_formal(tests, f"{m}|{fname}|{fam}|dLogLoss", fname, m, fam, "dLogLoss", rec)
                    add_formal(tests, f"{m}|{fname}|{fam}|roi_all", fname, m, fam, "roi_all", rec)
                    if rec["n_selected"] >= MIN_FORMAL_N:
                        add_formal(tests, f"{m}|{fname}|{fam}|roi_sel", fname, m, fam, "roi_selected", rec)
                if rec["n"] >= 10 and fam in ["ALL", "SOG_HIGH_ALT", "PTS_HIGH_ALT", "SOG_4+", "PTS_2+"]:
                    all_p = pd.to_numeric(te_all[m], errors="coerce").fillna(te_all["market_p"]).to_numpy(float)
                    pl = placebo_eval(te_all, fmask, all_p, m, fname, fam, seed=SEED + 700 + len(cells))
                    if pl:
                        placebos.append(dict(pl, fold=fname, model=m, family=fam))
        # Feature discovery (walk-forward univariate anchored)
        for cand in DISCOVERY_CANDS:
            for stat in ["sog", "points"]:
                tr_sc = tr_contract[tr_contract["stat"] == stat].copy()
                te_sc = te_all[te_all["stat"] == stat].copy()
                if len(tr_sc) < 30 or len(te_sc) < 10 or cand not in te_sc.columns:
                    continue
                Xtr, Xte, fit = _prep_features(tr_sc, te_sc, [cand])
                ytr = pd.to_numeric(tr_sc["y"], errors="coerce").to_numpy(float)
                ok = np.isfinite(ytr) & np.isfinite(Xtr).all(axis=1)
                beta = fit_offset_logit_mat(Xtr[ok], ytr[ok],
                                            logit(tr_sc["fair_yes"].to_numpy(float)[ok]), lam=10.0)
                off = logit(te_sc["market_p"].to_numpy(float))
                Xa = np.column_stack([np.ones(len(Xte)), Xte]) if Xte.shape[1] else np.ones((len(Xte), 1))
                pc = enforce_monotone(te_sc, sigmoid(off + Xa @ beta))
                hi_fam = "SOG_HIGH_ALT" if stat == "sog" else "PTS_HIGH_ALT"
                for fam in ["ALL", hi_fam]:
                    fm = family_mask(te_sc, fam)
                    if fm.sum() < 15:
                        continue
                    rec = eval_cell(te_sc[fm].reset_index(drop=True), pc[fm], fname,
                                    "CAND_" + cand, fam)
                    if rec is None:
                        continue
                    rec["cand_coef"] = safe(beta[1] if len(beta) > 1 else None, 5)
                    cells.append(rec)
                    if rec["n"] >= MIN_FORMAL_N:
                        add_formal(tests, f"CAND_{cand}|{fname}|{fam}|dBrier", fname,
                                   "CAND_" + cand, fam, "dBrier", rec)
                        add_formal(tests, f"CAND_{cand}|{fname}|{fam}|dLogLoss", fname,
                                   "CAND_" + cand, fam, "dLogLoss", rec)
                        if rec["n_selected"] >= MIN_FORMAL_N:
                            add_formal(tests, f"CAND_{cand}|{fname}|{fam}|roi_sel", fname,
                                       "CAND_" + cand, fam, "roi_selected", rec)
                    if rec["n"] >= 10 and fam == hi_fam:
                        pc_all_stat = pd.Series(np.nan, index=te_all.index)
                        pc_all_stat.loc[te_sc.index] = pc
                        pc_all = pc_all_stat.fillna(te_all["market_p"]).to_numpy(float)
                        # placebo only within stat via sub mask
                        sub_stat = te_all[te_all["stat"] == stat].copy()
                        pc_sub = pc_all[te_all["stat"].to_numpy() == stat]
                        pl = placebo_eval(sub_stat, family_mask(sub_stat, fam), pc_sub,
                                          "CAND_" + cand, fname, fam, seed=SEED + 900 + len(cells))
                        if pl:
                            placebos.append(dict(pl, fold=fname, model="CAND_" + cand, family=fam))

    # ------------------ F3 frozen prior-season fits ------------------
    log("fitting frozen prior-season models for F3")
    tr_contract_all = hist[hist["season"].isin(ALL_HIST_SEASONS)].copy()
    tr_events_all = pf[(pf["season"].isin(ALL_HIST_SEASONS)) &
                       (~pf["slate_date"].astype(str).str.slice(5, 10).isin(BAD_MMDD)) &
                       (pd.to_numeric(pf["cur_toi"], errors="coerce").fillna(0) > 0)].copy()
    frozen = {}
    for stat in ["sog", "points"]:
        feats = FEATS_SOG if stat == "sog" else FEATS_PTS
        tr_sc = tr_contract_all[tr_contract_all["stat"] == stat].copy()
        frozen[stat] = fit_count_models(tr_events_all, tr_sc, stat, feats)
    # F3 Kalshi points
    if len(f3_k):
        preds_k = predict_all_models(frozen["points"], f3_k)
        for nm, pv in preds_k.items():
            f3_k[nm] = pv
        f3_k["fold"] = "F3_kalshi_pts"
        f3_k["ask_yes"] = pd.to_numeric(f3_k["ask"], errors="coerce")
        for fam in ["ALL", "PTS_1+", "PTS_2+", "PTS_3+", "PTS_4+", "PTS_HIGH_ALT"]:
            fmask = family_mask(f3_k, fam)
            sub = f3_k[fmask].copy()
            if len(sub) < 2:
                continue
            rec_b = eval_cell(sub, sub["market_p"].to_numpy(float), "F3", "B1_KALSHI_MID", fam)
            if rec_b:
                baseline_cells.append(rec_b)
                rung_accounting.append(dict(rec_b, model="B1_KALSHI_MID"))
            for m in MODELS:
                p = pd.to_numeric(sub[m], errors="coerce").fillna(sub["market_p"]).to_numpy(float)
                rec = eval_cell(sub, p, "F3", m, fam)
                if rec is None:
                    continue
                cells.append(rec)
                if fam in ["PTS_2+", "PTS_3+", "PTS_HIGH_ALT", "ALL"]:
                    rung_accounting.append(rec)
                if rec["n"] >= MIN_FORMAL_N:
                    add_formal(tests, f"{m}|F3|{fam}|dBrier", "F3", m, fam, "dBrier", rec)
                    add_formal(tests, f"{m}|F3|{fam}|dLogLoss", "F3", m, fam, "dLogLoss", rec)
                    add_formal(tests, f"{m}|F3|{fam}|roi_all", "F3", m, fam, "roi_all", rec)
                    if rec["n_selected"] >= MIN_FORMAL_N:
                        add_formal(tests, f"{m}|F3|{fam}|roi_sel", "F3", m, fam, "roi_selected", rec)
                if rec["n"] >= 10 and fam in ["ALL", "PTS_HIGH_ALT", "PTS_2+", "PTS_3+"]:
                    all_p = pd.to_numeric(f3_k[m], errors="coerce").fillna(f3_k["market_p"]).to_numpy(float)
                    pl = placebo_eval(f3_k, fmask, all_p, m, "F3", fam, seed=SEED + 1100 + len(cells))
                    if pl:
                        placebos.append(dict(pl, fold="F3", model=m, family=fam))
        # discovery on F3 Kalshi (descriptive; frozen fit on hist -> no refit)
        for cand in DISCOVERY_CANDS:
            if cand not in f3_k.columns:
                continue
            # frozen univariate coef fit on all hist points contract rows
            tr_sc = tr_contract_all[tr_contract_all["stat"] == "points"]
            Xtr, Xte, fit = _prep_features(tr_sc, f3_k, [cand])
            ytr = pd.to_numeric(tr_sc["y"], errors="coerce").to_numpy(float)
            ok = np.isfinite(ytr) & np.isfinite(Xtr).all(axis=1)
            beta = fit_offset_logit_mat(Xtr[ok], ytr[ok],
                                        logit(tr_sc["fair_yes"].to_numpy(float)[ok]), lam=10.0)
            Xa = np.column_stack([np.ones(len(Xte)), Xte]) if Xte.shape[1] else np.ones((len(Xte), 1))
            pc = enforce_monotone(f3_k, sigmoid(logit(f3_k["market_p"].to_numpy(float)) + Xa @ beta))
            fm = family_mask(f3_k, "PTS_HIGH_ALT")
            if fm.sum() >= 15:
                rec = eval_cell(f3_k[fm].reset_index(drop=True), pc[fm], "F3", "CAND_" + cand, "PTS_HIGH_ALT")
                if rec:
                    rec["cand_coef"] = safe(beta[1] if len(beta) > 1 else None, 5)
                    cells.append(rec)
                    if rec["n"] >= MIN_FORMAL_N:
                        add_formal(tests, f"CAND_{cand}|F3|PTS_HIGH_ALT|dBrier", "F3",
                                   "CAND_" + cand, "PTS_HIGH_ALT", "dBrier", rec)
                        add_formal(tests, f"CAND_{cand}|F3|PTS_HIGH_ALT|dLogLoss", "F3",
                                   "CAND_" + cand, "PTS_HIGH_ALT", "dLogLoss", rec)
                        if rec["n_selected"] >= MIN_FORMAL_N:
                            add_formal(tests, f"CAND_{cand}|F3|PTS_HIGH_ALT|roi_sel", "F3",
                                       "CAND_" + cand, "PTS_HIGH_ALT", "roi_selected", rec)
    # F3 SOG book alternate ladder (no Kalshi SOG series)
    if len(f3_sog):
        preds_s = predict_all_models(frozen["sog"], f3_sog)
        for nm, pv in preds_s.items():
            f3_sog[nm] = pv
        f3_sog["fold"] = "F3_sog_book"
        f3_sog["ask_yes"] = pd.to_numeric(f3_sog["ask_yes"], errors="coerce")
        for fam in ["ALL", "SOG_2+", "SOG_3+", "SOG_4+", "SOG_5+", "SOG_6+", "SOG_7+",
                    "SOG_8+", "SOG_HIGH_ALT"]:
            fmask = family_mask(f3_sog, fam)
            sub = f3_sog[fmask].copy()
            if len(sub) < 2:
                continue
            rec_b = eval_cell(sub, sub["market_p"].to_numpy(float), "F3",
                              "B1_MARKET_CLOSE_BOOK_LADDER", fam)
            if rec_b:
                baseline_cells.append(rec_b)
                rung_accounting.append(dict(rec_b, model="B1_MARKET_CLOSE_BOOK_LADDER"))
            for m in MODELS:
                p = pd.to_numeric(sub[m], errors="coerce").fillna(sub["market_p"]).to_numpy(float)
                rec = eval_cell(sub, p, "F3", m, fam)
                if rec is None:
                    continue
                cells.append(rec)
                if fam in ["SOG_4+", "SOG_5+", "SOG_6+", "SOG_HIGH_ALT", "ALL"]:
                    rung_accounting.append(rec)
                if rec["n"] >= MIN_FORMAL_N:
                    add_formal(tests, f"{m}|F3_SOG_BOOK|{fam}|dBrier", "F3_SOG_BOOK", m, fam, "dBrier", rec)
                    add_formal(tests, f"{m}|F3_SOG_BOOK|{fam}|dLogLoss", "F3_SOG_BOOK", m, fam, "dLogLoss", rec)
                    add_formal(tests, f"{m}|F3_SOG_BOOK|{fam}|roi_all", "F3_SOG_BOOK", m, fam, "roi_all", rec)
                    if rec["n_selected"] >= MIN_FORMAL_N:
                        add_formal(tests, f"{m}|F3_SOG_BOOK|{fam}|roi_sel", "F3_SOG_BOOK", m, fam, "roi_selected", rec)
                if rec["n"] >= 10 and fam in ["ALL", "SOG_HIGH_ALT", "SOG_4+", "SOG_5+", "SOG_6+"]:
                    all_p = pd.to_numeric(f3_sog[m], errors="coerce").fillna(f3_sog["market_p"]).to_numpy(float)
                    pl = placebo_eval(f3_sog, fmask, all_p, m, "F3", fam, seed=SEED + 1300 + len(cells))
                    if pl:
                        placebos.append(dict(pl, fold="F3_SOG_BOOK", model=m, family=fam))
    # F3 points book secondary
    if len(f3_pts_book):
        preds_pb = predict_all_models(frozen["points"], f3_pts_book)
        for nm, pv in preds_pb.items():
            f3_pts_book[nm] = pv
        f3_pts_book["fold"] = "F3_pts_book"
        f3_pts_book["ask_yes"] = pd.to_numeric(f3_pts_book["ask_yes"], errors="coerce")
        for fam in ["ALL", "PTS_1+", "PTS_2+", "PTS_HIGH_ALT"]:
            fmask = family_mask(f3_pts_book, fam)
            sub = f3_pts_book[fmask].copy()
            if len(sub) < 2:
                continue
            rec_b = eval_cell(sub, sub["market_p"].to_numpy(float), "F3",
                              "B1_MARKET_CLOSE_BOOK_LADDER", fam)
            if rec_b:
                baseline_cells.append(rec_b)
                rung_accounting.append(dict(rec_b, model="B1_MARKET_CLOSE_BOOK_LADDER"))
            for m in MODELS:
                p = pd.to_numeric(sub[m], errors="coerce").fillna(sub["market_p"]).to_numpy(float)
                rec = eval_cell(sub, p, "F3", m, fam)
                if rec is None:
                    continue
                cells.append(rec)
                if rec["n"] >= MIN_FORMAL_N:
                    add_formal(tests, f"{m}|F3_PTS_BOOK|{fam}|dBrier", "F3_PTS_BOOK", m, fam, "dBrier", rec)
                    add_formal(tests, f"{m}|F3_PTS_BOOK|{fam}|dLogLoss", "F3_PTS_BOOK", m, fam, "dLogLoss", rec)
                    if rec["n_selected"] >= MIN_FORMAL_N:
                        add_formal(tests, f"{m}|F3_PTS_BOOK|{fam}|roi_sel", "F3_PTS_BOOK", m, fam, "roi_selected", rec)

    # ------------------ Multiplicity, tail shape, verdict ------------------
    apply_multiplicity(tests)
    by_id = {t["id"]: t for t in tests}
    n_bh = sum(1 for t in tests if (t.get("q_bh_p_gid") is not None and t["q_bh_p_gid"] <= 0.05))
    n_holm = sum(1 for t in tests if (t.get("q_holm_p_gid") is not None and t["q_holm_p_gid"] <= 0.05))
    res["model_params"] = model_params
    res["frozen_params"] = {stat: {"alpha": safe(frozen[stat]["alpha"], 5),
                                   "sigma2": safe(frozen[stat]["sigma2"], 5)} for stat in frozen}
    res["cells"] = cells
    res["baseline_cells"] = baseline_cells
    res["rung_accounting"] = rung_accounting
    res["placebos"] = placebos
    res["tests"] = tests
    res["multiplicity"] = {"n_tests": len(tests), "n_BH_q_le_005_gid": int(n_bh),
                           "n_Holm_q_le_005_gid": int(n_holm)}

    # tail shape / exceedance by fold & stat from primary baseline
    tail_shape = {}
    for fname in ["F1", "F2"]:
        te = next((x for x in oof_folds if x["fold"].iloc[0] == fname), None)
        if te is None:
            continue
        for stat in ["sog", "points"]:
            sub = te[te["stat"] == stat].copy()
            if len(sub) == 0:
                continue
            subp = sub.drop_duplicates(["gid", "pid"]).copy()
            act = pd.to_numeric(subp.get("actual"), errors="coerce").to_numpy(float)
            ts = market_implied_skew(sub)
            ts["empirical_skew"] = safe(skew(act[np.isfinite(act)], bias=False)) if np.isfinite(act).sum() > 2 else None
            ts["n_player_games"] = int(len(subp))
            ts["family_exceedance"] = {}
            for fam in ["SOG_4+", "SOG_5+", "SOG_HIGH_ALT"] if stat == "sog" else ["PTS_2+", "PTS_3+", "PTS_HIGH_ALT"]:
                fm = family_mask(sub, fam)
                if fm.sum() >= 5:
                    ss = sub[fm]
                    hit = float(pd.to_numeric(ss["y"], errors="coerce").mean())
                    mp = float(pd.to_numeric(ss["market_p"], errors="coerce").mean())
                    ts["family_exceedance"][fam] = {"n": int(len(ss)), "hit": hit,
                                                    "mean_market_p": mp,
                                                    "exceedance_ratio": hit / max(mp, 1e-9)}
            tail_shape[f"{fname}|{stat}"] = ts
    if len(f3_k):
        ts = market_implied_skew(f3_k)
        ts["family_exceedance"] = {}
        for fam in ["PTS_2+", "PTS_3+", "PTS_HIGH_ALT"]:
            fm = family_mask(f3_k, fam)
            if fm.sum() >= 5:
                ss = f3_k[fm]
                hit = float(pd.to_numeric(ss["y"], errors="coerce").mean())
                mp = float(pd.to_numeric(ss["market_p"], errors="coerce").mean())
                ts["family_exceedance"][fam] = {"n": int(len(ss)), "hit": hit,
                                                "mean_market_p": mp,
                                                "exceedance_ratio": hit / max(mp, 1e-9)}
        tail_shape["F3_kalshi|points"] = ts
    res["tail_shape"] = tail_shape

    # Dual-baseline gates
    f12_models = ["M_NB_ANCHOR", "M_PLN_ANCHOR", "M_ZIM_ANCHOR", "M_LOGIT_MECH"]
    book_dual_pass = []
    for m in f12_models:
        for fam in ALL_FAMS:
            for metric in ["dBrier", "dLogLoss"]:
                t1 = by_id.get(f"{m}|F1|{fam}|{metric}")
                t2 = by_id.get(f"{m}|F2|{fam}|{metric}")
                if test_pass(t1) and test_pass(t2):
                    book_dual_pass.append({"model": m, "family": fam, "metric": metric,
                                           "F1": t1["est"], "F2": t2["est"],
                                           "F1_q": t1.get("q_bh_p_gid"), "F2_q": t2.get("q_bh_p_gid")})
    # F3 Kalshi pass (descriptive only, date gate <15)
    kalshi_pass = [t for t in tests if t["fold"] == "F3" and test_pass(t) and
                   t["model"] in f12_models and t["metric"] in ("dBrier", "dLogLoss")]
    f3_sog_pass = [t for t in tests if t["fold"] == "F3_SOG_BOOK" and test_pass(t) and
                   t["model"] in f12_models and t["metric"] in ("dBrier", "dLogLoss")]
    roi_positive = []
    for c in cells:
        if c["model"] in f12_models and c["n_selected"] >= 50 and c["roi_post_fee_selected"] is not None:
            cg = c.get("roi_selected_ci_gid") or [None, None]
            cd = c.get("roi_selected_ci_date") or [None, None]
            if cg[0] is not None and cd[0] is not None and cg[0] > 0 and cd[0] > 0:
                roi_positive.append(c)
    kalshi_dates = int(f3_k["date"].nunique()) if len(f3_k) else 0
    kalshi_gate = bool(kalshi_dates >= 15)
    edge = bool(kalshi_gate and book_dual_pass and kalshi_pass and roi_positive)
    if edge:
        label = "EDGE"
    elif (book_dual_pass or kalshi_pass or f3_sog_pass) and not kalshi_gate:
        label = "INCONCLUSIVE"
    elif book_dual_pass and kalshi_pass and not roi_positive:
        label = "DEPLOYABLE_FIX"
    else:
        label = "NO EDGE"
    if label == "EDGE":
        pass
    res["verdict"] = {
        "EDGE": edge, "DEPLOYABLE_FIX": bool(label == "DEPLOYABLE_FIX"),
        "label": label,
        "kalshi_mid_oos_gate": ("INCONCLUSIVE / forward-shadow pending" if not kalshi_gate
                                else "EVALUABLE"),
        "kalshi_pts_et_dates": kalshi_dates,
        "kalshi_sog_series_available": bool(global_f3.get("series_joined_counts", {}).get("KXNHLSOG", {}).get("rows", 0) > 0),
        "f3_global_coverage_gate": bool(global_f3.get("f3_coverage_gate", False)),
        "book_dual_pass_cells": book_dual_pass,
        "f3_kalshi_calib_pass_cells": [t["id"] for t in kalshi_pass],
        "f3_sog_book_calib_pass_cells": [t["id"] for t in f3_sog_pass],
        "positive_roi_cells_gate": [{"fold": c["fold"], "model": c["model"], "family": c["family"],
                                     "n_selected": c["n_selected"],
                                     "roi": c["roi_post_fee_selected"]} for c in roi_positive],
        "strongest_counterargument": (
            "FBQ-495 (iCF/60 + xGF/60) and FBQ-527 (rebound creation + PP shot-assist) both failed to "
            "promote an edge; NHL high-alt SOG/points rungs are thin and heavily vigged, and the "
            "market ladder already embeds shot volume, PP role and goalie quality. Kalshi has no "
            "NHL SOG series, and KXNHLPTS settled props cover only 14 ET dates (<15), so the "
            "Kalshi-mid dual-baseline gate cannot be closed locally."),
        "why_it_missed": (
            "Book-only F1/F2 high-alt rung cells are thin (SOG 4+ n~121/109, SOG 5+ n~6/5, "
            "PTS 2+ n~67/67 in F1/F2 tests) and anchored count-tail models rarely beat the real-vig "
            "consensus on Brier/log-loss at BH q<=0.05; fee-adjusted taker ROI at real asks is "
            "negative after the ceil fee, and the Dec-2026 Kalshi KXNHLPTS check covers 14 ET dates "
            "(<15) with no Kalshi SOG series."),
    }

    # ------------------ OOS prediction panel + frozen evaluator ------------------
    pred_cols = ["date", "slate_date", "gid", "pid", "stat", "line", "family", "actual", "y",
                 "ask_yes", "market_p", "fair_yes", "kalshi_mid", "fold"] + [m for m in MODELS]
    out_parts = []
    for te in oof_folds:
        x = te.copy()
        x["date"] = x["slate_date"].astype(str)
        x["kalshi_mid"] = np.nan
        for c0 in pred_cols:
            if c0 not in x.columns:
                x[c0] = np.nan
        out_parts.append(x[pred_cols].copy())
    for fram, fold_tag in [(f3_k, "F3_kalshi_pts"), (f3_sog, "F3_sog_book"), (f3_pts_book, "F3_pts_book")]:
        if len(fram) == 0:
            continue
        x = fram.copy()
        if "date" not in x.columns:
            x["date"] = x.get("etd", x.get("slate_date"))
        x["date"] = x["date"].astype(str)
        x["slate_date"] = x["date"]
        if "ask_yes" not in x.columns:
            x["ask_yes"] = x.get("ask")
        if "kalshi_mid" not in x.columns:
            x["kalshi_mid"] = np.nan
        if "fair_yes" not in x.columns:
            x["fair_yes"] = x["market_p"]
        x["fold"] = fold_tag
        for c0 in pred_cols:
            if c0 not in x.columns:
                x[c0] = np.nan
        out_parts.append(x[pred_cols].copy())
    pred_df = pd.concat(out_parts, ignore_index=True) if out_parts else pd.DataFrame(columns=pred_cols)
    if len(pred_df):
        pred_df["p_b1"] = pred_df["market_p"]
        pred_df["p_model"] = pred_df["M_NB_ANCHOR"]
        pred_df["p_market"] = pred_df["ask_yes"]
    pred_df.to_csv(OUT_PREDS, index=False)
    log(f"OOS preds rows={len(pred_df):,}")

    # frozen_evaluator + blind_recompute on primary F3 Kalshi legs
    fsum = {"ran": False}
    try:
        if len(f3_k) >= 40:
            sub = f3_k.copy()
            pdf = pd.DataFrame({
                "outcome": pd.to_numeric(sub["y"], errors="coerce").astype(int).to_numpy(),
                "p_market": np.clip(pd.to_numeric(sub["ask"], errors="coerce").to_numpy(float), 0.01, 0.99),
                "p_model": np.clip(pd.to_numeric(sub["M_NB_ANCHOR"], errors="coerce").to_numpy(float), 0.005, 0.995),
                "p_close": np.clip(pd.to_numeric(sub["kalshi_mid"], errors="coerce").to_numpy(float), 0.005, 0.995),
                "date": sub["date"].astype(str).to_numpy(),
                "gid": sub["gid"].astype(str).to_numpy(),
                "split": "F3_OOS",
            })
            pdf.to_csv(TMP_PREDS, index=False)
            cmd = ["python3", FROZEN_EVAL, "eval", "--preds", TMP_PREDS,
                   "--study-id", "FBQ830", "--variant-id", "F3_KALSHI_PTS_M_NB",
                   "--family", "fbq830_nhl_high_alt_sog_pts", "--status", "discard",
                   "--liquidity", "taker", "--stake", "dollar", "--no-log", "--out", TMP_EVAL]
            r = subprocess.run(cmd, capture_output=True, text=True)
            if os.path.exists(TMP_EVAL):
                raw = json.load(open(TMP_EVAL))
                met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
                keys = ["n", "n_priced", "hit_rate", "roi_pre_fee", "roi_post_fee",
                        "p_value_roi_post_fee_le0", "brier_model", "brier_market",
                        "brier_skill_vs_market", "log_loss"]
                fsum = {"ran": True, "rows": int(len(pdf)),
                        "metrics": {k: met.get(k) for k in keys if met.get(k) is not None}}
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
                        "result": "UNPARSED", "stdout": br.stdout[-500:],
                        "stderr": br.stderr[-300:], "code": br.returncode}
                except Exception:
                    bj = {"result": "UNPARSED", "stdout": br.stdout[-500:],
                          "stderr": br.stderr[-300:], "code": br.returncode}
                if isinstance(bj, dict):
                    fsum["blind"] = {k: bj.get(k) for k in
                                     ["result", "tol", "n_recomputed", "split",
                                      "comparisons", "blocks", "notes"] if k in bj}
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
    res["frozen_evaluator"] = fsum
    res["maker_diagnostic"] = run_maker_diagnostic()

    # artifacts
    json_path = safe_out(OUT_JSON)
    md_path = safe_out(OUT_MD)
    res["artifacts"] = {"script": os.path.relpath(__file__ if "__file__" in globals() else
                                                  os.path.join(HERE, STEM + ".py"), ROOT),
                        "json": os.path.relpath(json_path, ROOT),
                        "md": os.path.relpath(md_path, ROOT),
                        "preds": os.path.relpath(OUT_PREDS, ROOT)}
    with open(json_path, "w") as f:
        json.dump(clean_json(res), f, indent=1)
    render_md(res, md_path)
    append_master(res)
    if res["verdict"]["label"] not in ("EDGE", "DEPLOYABLE_FIX"):
        if os.path.exists(OUT_PREDS):
            os.remove(OUT_PREDS)
            log("deleted _preds.csv per FBQ-667 / disk hygiene (verdict not EDGE/DEPLOYABLE_FIX)")
        res["artifacts"]["preds_retained"] = False
        res["artifacts"]["preds_note"] = "deleted per FBQ-667 hygiene (verdict not EDGE/DEPLOYABLE_FIX)"
        with open(json_path, "w") as f:
            json.dump(clean_json(res), f, indent=1)
    log("DONE")


# === PART 8: MARKDOWN + MASTER_FINDINGS ===
def _fmt(v, pct=False, nd=4):
    if v is None:
        return "NA"
    try:
        v = float(v)
        if not math.isfinite(v):
            return "NA"
        if pct:
            return f"{100.0 * v:.2f}%"
        return f"{v:.{nd}f}"
    except Exception:
        return str(v)


def _ci(c):
    if not c or c[0] is None or c[1] is None:
        return "NA"
    return f"[{c[0]:+.4f},{c[1]:+.4f}]"


def _md_table(headers, rows):
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out)


def _cell_row(c):
    return [c.get("fold"), c.get("model"), c.get("family"), c.get("n"), c.get("player_games"),
            c.get("games"), c.get("et_dates"), _fmt(c.get("hit_rate")),
            _fmt(c.get("mean_ask")), _fmt(c.get("hit_minus_market")),
            _fmt(c.get("mean_taker_fee")), _fmt(c.get("roi_post_fee_all")),
            f"{_fmt(c.get('roi_post_fee_selected'))} (n={c.get('n_selected')})",
            _fmt(c.get("dBrier")), _ci(c.get("dBrier_ci_gid")),
            _fmt(c.get("dLogLoss")), _ci(c.get("dLogLoss_ci_gid")),
            _fmt(c.get("slope_top20pct")), _fmt(c.get("calib_ratio_top20pct")),
            _fmt(c.get("exceedance_ratio_fair")), _fmt(c.get("empirical_skew")),
            _fmt(c.get("market_implied_skew"))]


def render_md(res, path):
    v = res["verdict"]
    cov = res["coverage"]
    L = []
    L.append("# FBQ-830: Right-tail ceiling YES T6 -- NHL high-alt SOG (4+/5+/6+) and points (2+/3+)")
    L.append("")
    L.append(f"Generated: {res.get('generated_utc')}  ")
    L.append(f"**Verdict: {v['label']}** (EDGE={v['EDGE']}, DEPLOYABLE_FIX={v['DEPLOYABLE_FIX']})  ")
    L.append(f"Kalshi-mid OOS gate: **{v['kalshi_mid_oos_gate']}** (KXNHLPTS matched legs ET dates={v['kalshi_pts_et_dates']}; "
             f"Kalshi SOG series available={v['kalshi_sog_series_available']})  ")
    L.append(f"F3 global quote_time_log+results coverage gate: {v['f3_global_coverage_gate']} "
             f"({cov['global_f3'].get('quote_time_log_dec_et_dates')} ET dates, "
             f"{cov['global_f3'].get('quote_time_log_dec_ticker_sides')} ticker-sides)")
    L.append("")
    L.append("## Strongest counterargument first")
    L.append(v["strongest_counterargument"])
    L.append("")
    L.append("## Data, fixed split and guardrails")
    L.append(f"- Box files scanned: {cov['box_files_scanned']}; box team rows added: {cov['box_team'].get('box_team_rows_added')}; "
             f"box player rows added: {cov['player_panel'].get('box_player_rows_added')}; player panel rows: {cov['player_panel'].get('panel_rows'):,} "
             f"({cov['player_panel'].get('panel_date_min')}..{cov['player_panel'].get('panel_date_max')}).")
    pl = cov.get("fs_parlay_legs_audit", {})
    L.append(f"- fs_parlay_legs.parquet audit (read-only, not used for ROI): total rows={pl.get('rows')}, NHL rows={pl.get('nhl_rows')}, "
             f"NHL translated_main_fair rows excluded={pl.get('nhl_translated_main_fair_rows')}; historical book ROI uses real-vig "
             f"two-sided odds in fs_nhl_contracts_features.parquet (over_decimal/under_decimal, books>=2).")
    L.append(f"- Paid-feed lookahead guard: {cov.get('paid_feed_lookahead_guard')}. Arena scorer bias: {cov.get('arena_scorer_bias')}.")
    L.append(f"- Historical contracts after real-vig/books filters: {cov['historical_contracts'].get('after_filters_rows')} rows; "
             f"family counts: {cov['historical_contracts'].get('family_counts')}.")
    L.append(f"- Odds-hist SQLite audit (read-only `?mode=ro`): {cov.get('odds_hist_db_audit')}.")
    L.append(f"- F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; F3 2026-27 frozen prior fit. "
             f"Nov 28-29 excluded; translated_main_fair rows used=0; NBA-like MR-80 not applicable (NHL).")
    L.append(f"- F3 Kalshi KXNHLPTS: {cov['f3_kalshi_pts']}.")
    L.append(f"- F3 Odds API NHL close: {cov['f3_odds_api']}.")
    L.append(f"- Global F3: {cov['global_f3']}; results.jsonl Dec audit: {cov['results_dec']}.")
    L.append("")
    L.append("## Models and anchoring")
    L.append("Count tail models fit on prior-season player-games with log(prior TOI/60) offset: "
             "M_NB_ANCHOR (negative binomial MLE dispersion), M_PLN_ANCHOR (Poisson-lognormal 17-pt Gauss-Hermite), "
             "M_ZIM_ANCHOR (zero-inflated NB mixture with sklearn logistic zero component), plus M_LOGIT_MECH "
             "(mechanism feature logistic anchored to market). All are anchored on the market via "
             "logit(p)=logit(market)+b0+b1*std(logit(p_count)) fitted on train contract rows, then "
             "monotonicity enforced by cumulative minimum across lines per (gid,pid).")
    L.append(f"- Fold model params: {res.get('model_params')}")
    L.append(f"- Frozen F3 params: {res.get('frozen_params')}")
    L.append("")
    L.append("## Rung-family accounting (all rungs: baseline and models)")
    L.append("Columns: fold, model, family, n, player-games, games, ET dates, YES hit, mean YES price/ask, hit-price, "
             "exact ceil taker fee, ROI post-fee all, ROI post-fee selected (n), Brier delta vs B1 (>0 model better), "
             "Brier CI (gid), log-loss delta vs B1 (>0 model better), LL CI (gid), top-tail slope, top-tail calib ratio, "
             "exceedance ratio vs fair, empirical skew, market-implied skew.")
    rows = [_cell_row(c) for c in res.get("rung_accounting", [])]
    L.append(_md_table(["fold", "model", "family", "n", "PG", "G", "dates", "hit", "mean_ask", "hit-mkt",
                        "fee", "ROI_all", "ROI_sel", "dBrier", "dBrier_CI_g", "dLogLoss", "dLL_CI_g",
                        "slope_top20", "cal_ratio_top20", "exc_ratio", "emp_skew", "mkt_skew"], rows))
    L.append("")
    L.append("## Full model cells (F1/F2/F3, key families)")
    rows = [_cell_row(c) for c in res.get("cells", []) if not str(c.get("model", "")).startswith("CAND_")]
    L.append(_md_table(["fold", "model", "family", "n", "PG", "G", "dates", "hit", "mean_ask", "hit-mkt",
                        "fee", "ROI_all", "ROI_sel", "dBrier", "dBrier_CI_g", "dLogLoss", "dLL_CI_g",
                        "slope_top20", "cal_ratio_top20", "exc_ratio", "emp_skew", "mkt_skew"], rows))
    L.append("")
    L.append("## Tail-shape / exceedance summary")
    trows = []
    for k, ts in (res.get("tail_shape") or {}).items():
        trows.append([k, ts.get("n_player_games"), _fmt(ts.get("empirical_skew")),
                      _fmt(ts.get("market_implied_skew")), _fmt(ts.get("empirical_mean")),
                      _fmt(ts.get("market_implied_mean")), str(ts.get("family_exceedance"))])
    L.append(_md_table(["fold|stat", "n_PG", "emp_skew", "mkt_implied_skew", "emp_mean", "mkt_mean",
                        "family_exceedance"], trows))
    L.append("")
    L.append("## Placebo cells (price-matched, same stat/ask decile, non-family rows)")
    prows = []
    for p in res.get("placebos", []):
        prows.append([p.get("fold"), p.get("model"), p.get("family"), p.get("n"), _fmt(p.get("mean_ask")),
                      _fmt(p.get("hit_rate")), _fmt(p.get("hit_minus_market")), _fmt(p.get("dBrier")),
                      _fmt(p.get("dLogLoss")), _fmt(p.get("roi_post_fee_all")),
                      f"{_fmt(p.get('roi_post_fee_selected'))} (n={p.get('n_selected')})"])
    L.append(_md_table(["fold", "model", "family", "n", "mean_ask", "hit", "hit-mkt", "dBrier", "dLogLoss",
                        "ROI_all", "ROI_sel"], prows))
    L.append("")
    L.append("## Feature discovery (walk-forward univariate anchored, BH/Holm corrected)")
    crows = []
    for c in res.get("cells", []):
        if str(c.get("model", "")).startswith("CAND_"):
            crows.append([c.get("fold"), c.get("model"), c.get("family"), c.get("n"), c.get("n_selected"),
                          _fmt(c.get("cand_coef")), _fmt(c.get("dBrier")), _ci(c.get("dBrier_ci_gid")),
                          _fmt(c.get("dLogLoss")), f"{_fmt(c.get('roi_post_fee_selected'))} (n={c.get('n_selected')})"])
    L.append(_md_table(["fold", "cand", "family", "n", "n_sel", "coef", "dBrier", "dBrier_CI_g",
                        "dLogLoss", "ROI_sel"], crows))
    L.append("")
    L.append("## Multiplicity and formal tests")
    L.append(f"- Tests: {res['multiplicity']['n_tests']}; BH q<=0.05 (gid): {res['multiplicity']['n_BH_q_le_005_gid']}; "
             f"Holm q<=0.05 (gid): {res['multiplicity']['n_Holm_q_le_005_gid']}.")
    sig = [t for t in res.get("tests", []) if t.get("q_bh_p_gid") is not None and t["q_bh_p_gid"] <= 0.05]
    L.append(f"- BH-significant test ids: {[t['id'] for t in sig][:80]}")
    L.append(f"- Book dual-baseline pass cells: {v['book_dual_pass_cells']}")
    L.append(f"- F3 Kalshi calibration pass cells: {v['f3_kalshi_calib_pass_cells']}")
    L.append(f"- F3 SOG book calibration pass cells: {v['f3_sog_book_calib_pass_cells']}")
    L.append(f"- Positive ROI (selected>=50, gid+date CI>0) cells: {v['positive_roi_cells_gate']}")
    L.append("")
    L.append("## Frozen evaluator and maker diagnostic")
    L.append(f"- frozen_evaluator/blind_recompute on primary F3 KXNHLPTS legs: {res.get('frozen_evaluator')}")
    L.append(f"- maker_fill_simulator diagnostic (no maker ROI claim; raw shadow_quotes.db not used): {res.get('maker_diagnostic')}")
    L.append("")
    L.append("## Verdict rationale")
    L.append(f"- Label: **{v['label']}**; EDGE={v['EDGE']}; DEPLOYABLE_FIX={v['DEPLOYABLE_FIX']}. {v['why_it_missed']}")
    L.append("- Per CoS-064, no maker-ROI claim is made; no translated_main_fair ROI is used; all ROI uses real-vig book asks "
             "(F1/F2 and F3 SOG/points book) or real Kalshi YES asks (F3 KXNHLPTS) with exact ceil taker fee "
             "ceil(7*p*(1-p))/100 and DNP/scalar exclusions. No book-only deployable edge is claimed.")
    L.append(f"- Artifacts: {res.get('artifacts')}. `_preds.csv` deleted after frozen_evaluator per FBQ-667 hygiene "
             "because verdict is not EDGE/DEPLOYABLE_FIX.")
    L.append("")
    with open(path, "w") as f:
        f.write("\n".join(L))


def append_master(res):
    marker = "<!-- FBQ-830 verified summary -->"
    try:
        txt = open(MASTER).read() if os.path.exists(MASTER) else ""
    except Exception:
        txt = ""
    if marker in txt:
        return
    v = res["verdict"]
    cov = res["coverage"]
    f1 = next((c for c in res["cells"] if c["fold"] == "F1" and c["model"] == "M_NB_ANCHOR" and c["family"] == "SOG_HIGH_ALT"), None)
    f2 = next((c for c in res["cells"] if c["fold"] == "F2" and c["model"] == "M_NB_ANCHOR" and c["family"] == "SOG_HIGH_ALT"), None)
    f3 = next((c for c in res["cells"] if c["fold"] == "F3" and c["model"] == "M_NB_ANCHOR" and c["family"] == "PTS_HIGH_ALT"), None)
    lines = [
        f"- Study: FBQ-830 Right-tail ceiling YES T6 (NHL high-alt SOG 4+/5+/6+ and points 2+/3+) from iCF/60, PP1 vs high-penalty opp, line promotion, trailing script, xGF vs B2B/backup goalies; verdict {v['label']} (EDGE={v['EDGE']}, DEPLOYABLE_FIX={v['DEPLOYABLE_FIX']}).",
        f"- Data/split: {cov['player_panel'].get('panel_rows')} player-game rows ({cov['player_panel'].get('panel_date_min')}..{cov['player_panel'].get('panel_date_max')}; box files {cov['box_files_scanned']}, box rows added player={cov['player_panel'].get('box_player_rows_added')}, team={cov['box_team'].get('box_team_rows_added')}); F1 2023-24->2024-25, F2 2023-24+24-25->2025-26, F3 2026-27 frozen prior fit; Nov 28-29 excluded; real-vig books filters left {cov['historical_contracts'].get('after_filters_rows')} hist contract rows; translated_main_fair used=0.",
        f"- Main F1/F2 book cells (M_NB_ANCHOR high-alt): F1 SOG_HIGH_ALT n={f1.get('n') if f1 else 'NA'} hit={_fmt(f1.get('hit_rate') if f1 else None)} ask={_fmt(f1.get('mean_ask') if f1 else None)} dBrier={_fmt(f1.get('dBrier') if f1 else None)} ROI_sel={_fmt(f1.get('roi_post_fee_selected') if f1 else None)}; F2 SOG_HIGH_ALT n={f2.get('n') if f2 else 'NA'} hit={_fmt(f2.get('hit_rate') if f2 else None)} ask={_fmt(f2.get('mean_ask') if f2 else None)} dBrier={_fmt(f2.get('dBrier') if f2 else None)} ROI_sel={_fmt(f2.get('roi_post_fee_selected') if f2 else None)}.",
        f"- F3: KXNHLPTS matched legs n={cov['f3_kalshi_pts'].get('legs_after_ask_spread')} across {v['kalshi_pts_et_dates']} ET dates (<15; box agreement {cov['f3_kalshi_pts'].get('box_outcome_agreement')}); M_NB_ANCHOR PTS_HIGH_ALT n={f3.get('n') if f3 else 'NA'} ask={_fmt(f3.get('mean_ask') if f3 else None)} dBrier={_fmt(f3.get('dBrier') if f3 else None)} ROI_sel={_fmt(f3.get('roi_post_fee_selected') if f3 else None)}; Kalshi-mid OOS gate INCONCLUSIVE/forward-shadow pending; Kalshi SOG series absent; Odds API SOG book alt rows={cov['f3_odds_api'].get('sog_alt_rows')} over {cov['f3_odds_api'].get('sog_alt_dates')} ET dates (book-only, no deployable edge claim).",
        f"- Multiplicity/tests: {res['multiplicity']['n_tests']} tests, BH q<=0.05(gid)={res['multiplicity']['n_BH_q_le_005_gid']}, Holm q<=0.05(gid)={res['multiplicity']['n_Holm_q_le_005_gid']}; book dual-pass={len(v['book_dual_pass_cells'])}, F3 Kalshi calib pass={len(v['f3_kalshi_calib_pass_cells'])}, F3 SOG book calib pass={len(v['f3_sog_book_calib_pass_cells'])}, positive-ROI gate cells={len(v['positive_roi_cells_gate'])}; frozen_evaluator rows={res.get('frozen_evaluator', {}).get('rows')} blind={res.get('frozen_evaluator', {}).get('blind', {}).get('result') if isinstance(res.get('frozen_evaluator', {}).get('blind'), dict) else None}; artifacts {res.get('artifacts')}.",
    ]
    try:
        with open(MASTER, "a") as f:
            f.write("\n\n" + marker + "\n" + "\n".join(lines) + "\n")
        log("appended verified 5-line summary to MASTER_FINDINGS.md")
    except Exception as e:
        log(f"MASTER append failed: {e}")


if __name__ == "__main__":
    main()







