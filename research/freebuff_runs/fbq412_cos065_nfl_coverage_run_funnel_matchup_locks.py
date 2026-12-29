#!/usr/bin/env python3
"""FBQ-412 / CoS-065 Tier-0 Matchup #3 (t2713u/t2714u):
NFL Coverage & Run-Funnel Matchups for Near-Certain YES Floors & Extreme NO Ceilings.

Research only. Read-only derived inputs + read-only SQLite ONLY on
data/odds_hist.db and research/line_movement/shadow_logger/shadow_quotes.db
(the brief's research/strategy_lab/shadow_quotes.db does not exist; the
verified shadow store is under research/line_movement/shadow_logger/).

CoS-064 guardrails enforced:
  1. No synthetic-ask ROI claims. Historical F1/F2 uses real-vig multi-book
     consensus (fs_nfl_contracts_features market_p / over_decimal / under_decimal,
     price_source=book_contract in fs_parlay_legs); no translated_main_fair rows.
     Probability/bust/Brier-only on F1/F2; no ROI claim there.
  2. ET slate_date joins + full multi-date Dec-2026 F3 audit. For NFL, F3 has
     no player-prop series in quote_time_log / results.jsonl (game-level
     KXNFLSPREAD/KXNFLTOTAL/KXNFLGAME only): F3 NFL prop coverage gate = False
     and no F3 taker/maker ROI is claimed.
  3. Maker adverse-selection sim is only claimed if shadow_quotes.db has NFL
     series. It has zero NFL series, so maker ROI is NOT estimable and not claimed.
  4. Prior-season calibrated p_cal only (logistic anchored on logit(B1)); no raw
     uncalibrated model_p. Game- and date-clustered 95% CIs (B=1000) + BH/Holm.

Outputs (inside research/freebuff_runs/ only):
  fbq412_cos065_nfl_coverage_run_funnel_matchup_locks.json
  fbq412_cos065_nfl_coverage_run_funnel_matchup_locks.md
  + 5-line verified summary appended to MASTER_FINDINGS.md
"""
from __future__ import annotations

import glob
import json
import math
import os
import re
import sqlite3
import unicodedata
import zlib
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

ROOT = "/workspace/master-betting"
RUN = os.path.join(ROOT, "research", "freebuff_runs")
DATA = os.path.join(ROOT, "data")
DATASET_PATH = os.path.join(RUN, "fs_nfl_dataset.parquet")
CONTRACTS_PATH = os.path.join(RUN, "fs_nfl_contracts_features.parquet")
PROPS_PATH = os.path.join(RUN, "fbq006_nfl_props_dataset.parquet")
LEGS_PATH = os.path.join(RUN, "fs_parlay_legs.parquet")
SNAP_GLOB = os.path.join(ROOT, "research", "model_continuous", "quote_time_log", "log", "*.parquet")
RESULTS_PATH = os.path.join(ROOT, "research", "forward_tracker", "results.jsonl")
SHADOW_DB_BRIEF = os.path.join(ROOT, "research", "strategy_lab", "shadow_quotes.db")
SHADOW_DB = os.path.join(ROOT, "research", "line_movement", "shadow_logger", "shadow_quotes.db")
ODDS_DB = os.path.join(DATA, "odds_hist.db")
OUT_STEM = "fbq412_cos065_nfl_coverage_run_funnel_matchup_locks"
JSON_PATH = os.path.join(RUN, OUT_STEM + ".json")
MD_PATH = os.path.join(RUN, OUT_STEM + ".md")
MASTER_PATH = os.path.join(RUN, "MASTER_FINDINGS.md")

ET = ZoneInfo("America/New_York")
SEED = 4122026
B_BOOT = 1000
BAD_MMDD = {"11-28", "11-29"}
FEE_TAKER = 0.07
SPREAD_MAX = 0.05
BAND_LO, BAND_HI = 0.80, 0.99
BAND90_LO = 0.90
MIN_SEL = 20
MIN_SEL_ALL = 30
PRIOR_N_MIN = 10
FLOOR_HIT_MIN = 0.70
CEIL_HIT_MAX = 0.30
HIST_VIG_MAX = 0.12
HIST_ASKFAIR_MAX = 0.12

FOLDS = [
    {"name": "F1", "train": [2023], "test": [2024]},
    {"name": "F2", "train": [2023, 2024], "test": [2025]},
]

STAT_MAP = {
    "player_receptions": "receptions",
    "player_reception_yds": "receiving_yards",
    "player_rush_yds": "rushing_yards",
}

# Pre-registered matchup buckets (<=10, fixed definitions; thresholds train-only).
BUCKETS = [
    {"name": "YES_RB_RUN_FUNNEL_CARRY", "side": "YES",
     "desc": "RB rush-yds YES; carries_ewm5>=q60; opp run-funnel (pass_epa_db - rush_epa_rush)>=q67; prior_hit20>=0.70"},
    {"name": "YES_RB_TOUGH_RUN_LOWLINE", "side": "YES",
     "desc": "RB rush-yds YES; carries_ewm5>=q60; opp rush_epa_per_rush<=q25 (bottom-quartile EPA/rush D); prior_hit20>=0.70"},
    {"name": "YES_RB_LEAD_SCRIPT", "side": "YES",
     "desc": "RB rush-yds YES; carries_ewm5>=q60; team_spread>=q50; team_implied_total>=q50; prior_hit20>=0.70"},
    {"name": "YES_WR_WEAK_PASSD", "side": "YES",
     "desc": "WR receptions YES; targets_ewm5>=q60; opp pass_epa_per_db>=q67; prior_hit20>=0.70"},
    {"name": "YES_TE_BLITZ_HOT", "side": "YES",
     "desc": "TE receptions YES; targets_ewm5>=q50; opp pressure_rate>=q67; prior_hit20>=0.70"},
    {"name": "NO_WR_DEEP_PRESSURE", "side": "NO",
     "desc": "WR rec-yds NO; prior_adot>=q67; opp pressure_rate>=q67; prior_hit20<=0.30"},
    {"name": "NO_WR_DEEP_SHUTDOWN", "side": "NO",
     "desc": "WR rec-yds NO; prior_adot>=q67; opp pd_rate>=q67 and opp pass_epa_per_db<=q33; prior_hit20<=0.30"},
    {"name": "NO_RB_TRAIL_TOUGHRUN", "side": "NO",
     "desc": "RB rush-yds NO; team_spread<=q50; opp rush_epa_per_rush<=q33; prior_hit20<=0.30"},
    {"name": "NO_TE_LOWTGT_COVER", "side": "NO",
     "desc": "TE rec-yds NO; targets_ewm5<=q50; (opp pass_epa_per_db<=q33 or opp pd_rate>=q67); prior_hit20<=0.30"},
    {"name": "NO_WR_LOWVOL_BLITZ", "side": "NO",
     "desc": "WR receptions NO; targets_ewm5<=q33; opp pressure_rate>=q50; prior_hit20<=0.30"},
]

RAW_DEF_COLS = [
    "raw_pressure_rate", "raw_sack_rate", "raw_pass_epa_per_db", "raw_rush_epa_per_rush",
    "raw_pd_rate", "raw_int_rate", "db_share", "lb_share", "dl_share",
    "te_share", "wr_share", "rb_share", "te_adot", "wr_adot", "rb_adot", "raw_funnel",
]

FEATURES = [
    "logit_b1", "prior_hit20", "cushion_z", "prior_adot", "prior_n_s",
    "log1p_carries", "log1p_targets", "snap_pct_ewm5", "air_yards_share_ewm5", "wopr_ewm5",
    "prior_raw_funnel", "prior_raw_rush_epa_per_rush", "prior_raw_pass_epa_per_db",
    "prior_raw_pressure_rate", "prior_raw_pd_rate", "prior_db_share", "prior_dl_share",
    "prior_te_share", "prior_wr_share", "prior_rb_share",
    "team_spread", "team_implied_total", "is_low_alt", "is_high_alt", "is_modal",
]

T0 = datetime.now(timezone.utc)


def log(msg):
    dt = (datetime.now(timezone.utc) - T0).total_seconds()
    print(f"[{dt:6.1f}s] {msg}", flush=True)


def dseed(*parts):
    s = "|".join(str(p) for p in parts)
    return (SEED + zlib.crc32(s.encode("utf-8"))) % (2 ** 31 - 1)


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
    if isinstance(o, (pd.Timestamp, datetime)):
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
    price = np.asarray(price, float)
    return np.ceil(rate * price * (1.0 - price) * 100.0 - 1e-9) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-5, 1 - 1e-5)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-np.clip(z, -35, 35)))


def wilson_ci(k, n, z=1.959963984540054):
    if n <= 0:
        return [None, None]
    phat = k / n
    denom = 1.0 + z * z / n
    center = (phat + z * z / (2.0 * n)) / denom
    half = (z / denom) * math.sqrt((phat * (1.0 - phat) / n) + (z * z / (4.0 * n * n)))
    return [float(max(0.0, center - half)), float(min(1.0, center + half))]


def cluster_codes(vals):
    codes, uniq = pd.factorize(pd.Series(vals).astype(str))
    return np.asarray(codes, dtype=np.int64), len(uniq)


def boot_idx(k, seed):
    rng = np.random.default_rng(seed)
    return rng.integers(0, k, size=(B_BOOT, k))


def boot_mean_vals(vals, codes, k, idx):
    """Cluster bootstrap mean; returns obs, lo, hi, p_one_sided_gt0."""
    vals = np.asarray(vals, float)
    if len(vals) == 0 or k < 2:
        return (float(vals.mean()) if len(vals) else float("nan")), float("nan"), float("nan"), float("nan")
    s = np.bincount(codes, weights=vals, minlength=k)
    c = np.bincount(codes, minlength=k).astype(float)
    den = c[idx].sum(axis=1)
    est = np.divide(s[idx].sum(axis=1), den, out=np.full(B_BOOT, np.nan), where=den > 0)
    est = est[np.isfinite(est)]
    obs = float(vals.mean())
    if len(est) == 0:
        return obs, float("nan"), float("nan"), float("nan")
    lo, hi = np.quantile(est, [0.025, 0.975])
    pv = (np.sum(est <= 0) + 1) / (len(est) + 1)
    return obs, float(lo), float(hi), float(min(1.0, pv))


def boot_ratio_ci(num, den, codes, k, idx):
    num = np.asarray(num, float)
    den = np.asarray(den, float)
    sn = np.bincount(codes, weights=num, minlength=k)
    sd = np.bincount(codes, weights=den, minlength=k)
    bd = sd[idx].sum(axis=1)
    bn = sn[idx].sum(axis=1)
    est = np.divide(bn, bd, out=np.full(B_BOOT, np.nan), where=bd > 0)
    est = est[np.isfinite(est)]
    obs = float(num.sum() / den.sum()) if den.sum() > 0 else float("nan")
    if len(est) == 0:
        return obs, float("nan"), float("nan"), float("nan")
    lo, hi = np.quantile(est, [0.025, 0.975])
    pv = (np.sum(est <= 0) + 1) / (len(est) + 1)
    return obs, float(lo), float(hi), float(min(1.0, pv))


def boot_diff_sel(base_vals, sel_mask, codes, k, idx):
    """Cluster bootstrap baseline mean minus selected mean (positive = selection cuts metric)."""
    base_vals = np.asarray(base_vals, float)
    sel_mask = np.asarray(sel_mask, bool)
    if not sel_mask.any():
        return float("nan"), float("nan"), float("nan"), float("nan")
    ba = np.bincount(codes, weights=base_vals, minlength=k)
    ca = np.bincount(codes, minlength=k).astype(float)
    bs = np.bincount(codes[sel_mask], weights=base_vals[sel_mask], minlength=k)
    cs = np.bincount(codes[sel_mask], minlength=k).astype(float)
    den_a = ca[idx].sum(axis=1)
    den_s = cs[idx].sum(axis=1)
    ma = np.divide(ba[idx].sum(axis=1), den_a, out=np.full(B_BOOT, np.nan), where=den_a > 0)
    ms = np.divide(bs[idx].sum(axis=1), den_s, out=np.full(B_BOOT, np.nan), where=den_s > 0)
    est = ma - ms
    est = est[np.isfinite(est)]
    obs = float(base_vals.mean() - base_vals[sel_mask].mean())
    if len(est) == 0:
        return obs, float("nan"), float("nan"), float("nan")
    lo, hi = np.quantile(est, [0.025, 0.975])
    pv = (np.sum(est <= 0) + 1) / (len(est) + 1)
    return obs, float(lo), float(hi), float(min(1.0, pv))


def norm_name(s):
    if s is None or (isinstance(s, float) and not math.isfinite(s)):
        return ""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    s = s.lower().strip().replace("'", "").replace(".", " ").replace("-", " ")
    s = re.sub(r"\b(jr|sr|ii|iii|iv)\b", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def to_et_date(ts_series):
    t = pd.to_datetime(ts_series, utc=True, errors="coerce")
    return t.dt.tz_convert(ET).dt.strftime("%Y-%m-%d")


# =====================================================================
# 1) Causal NFL team-defense panel (2020-2026 strictly prior games)
# =====================================================================
def build_team_defense():
    wcols = ["season", "week", "game_id", "team", "opponent_team", "position", "season_type",
             "targets", "receiving_air_yards", "def_sacks", "def_qb_hits",
             "def_pass_defended", "def_interceptions", "def_tackles_for_loss"]
    ws = []
    for f in sorted(glob.glob(os.path.join(DATA, "raw", "nfl_week_*.csv"))):
        d = pd.read_csv(f, usecols=lambda c: c in wcols)
        if "season_type" in d.columns:
            d = d[d["season_type"].astype(str).str.upper() == "REG"].copy()
        ws.append(d)
    w = pd.concat(ws, ignore_index=True)
    w["game_id"] = w["game_id"].astype(str)
    w["position"] = w["position"].astype(str).str.upper()
    w["pos_group"] = np.where(
        w["position"] == "WR", "WR",
        np.where(w["position"] == "TE", "TE",
                 np.where(w["position"].isin(["RB", "FB", "HB"]), "RB", "OTHER")))
    games = pd.read_csv(os.path.join(DATA, "raw", "nfl_games.csv"),
                        usecols=["game_id", "season", "week", "gameday", "home_team", "away_team"])
    games["game_id"] = games["game_id"].astype(str)
    games["date"] = pd.to_datetime(games["gameday"]).dt.strftime("%Y-%m-%d")
    w = w.merge(games[["game_id", "date"]].drop_duplicates("game_id"), on="game_id", how="left")

    def_agg = w.groupby(["game_id", "team"]).agg(
        def_sacks=("def_sacks", "sum"), def_qb_hits=("def_qb_hits", "sum"),
        def_pass_defended=("def_pass_defended", "sum"),
        def_interceptions=("def_interceptions", "sum"),
        season=("season", "first"), week=("week", "first"), date=("date", "first"),
    ).reset_index()

    off = w[w["pos_group"].isin(["WR", "TE", "RB"])].copy()
    tgt = off.pivot_table(index=["game_id", "opponent_team"], columns="pos_group",
                          values="targets", aggfunc="sum", fill_value=0.0).reset_index()
    air = off.pivot_table(index=["game_id", "opponent_team"], columns="pos_group",
                          values="receiving_air_yards", aggfunc="sum", fill_value=0.0).reset_index()
    tot = off.groupby(["game_id", "opponent_team"])["targets"].sum().reset_index().rename(
        columns={"targets": "total_targets"})
    allowed = tgt.rename(columns={"opponent_team": "team"}).merge(
        air.rename(columns={"opponent_team": "team"}), on=["game_id", "team"], how="outer", suffixes=("_t", "_a"))
    allowed = allowed.merge(tot.rename(columns={"opponent_team": "team"}), on=["game_id", "team"], how="left")
    for grp in ("WR", "TE", "RB"):
        tc = f"{grp}_t" if f"{grp}_t" in allowed.columns else grp
        ac = f"{grp}_a" if f"{grp}_a" in allowed.columns else grp
        allowed[f"{grp.lower()}_targets"] = pd.to_numeric(allowed.get(tc, 0.0), errors="coerce").fillna(0.0)
        allowed[f"{grp.lower()}_air"] = pd.to_numeric(allowed.get(ac, 0.0), errors="coerce").fillna(0.0)
        allowed[f"{grp.lower()}_share"] = np.where(
            allowed["total_targets"].fillna(0) > 0,
            allowed[f"{grp.lower()}_targets"] / allowed["total_targets"].replace(0, np.nan), 0.0)
        allowed[f"{grp.lower()}_adot"] = np.where(
            allowed[f"{grp.lower()}_targets"] > 0,
            allowed[f"{grp.lower()}_air"] / allowed[f"{grp.lower()}_targets"].replace(0, np.nan), 0.0)
    allowed = allowed[["game_id", "team", "te_share", "wr_share", "rb_share", "te_adot", "wr_adot", "rb_adot"]]

    pb = pd.concat([pd.read_csv(f) for f in sorted(
        glob.glob(os.path.join(DATA, "raw", "nfl_v2", "v3", "pbp_seasons", "*.csv")))], ignore_index=True)
    pb["game_id"] = pb["game_id"].astype(str)
    pb = pb.rename(columns={"defteam": "team"})
    pb["rush_plays"] = pd.to_numeric(pb["plays"], errors="coerce") - pd.to_numeric(pb["pass_plays"], errors="coerce")
    pb["rush_epa"] = pd.to_numeric(pb["epa"], errors="coerce") - pd.to_numeric(pb["pass_epa"], errors="coerce")
    pb_agg = pb.groupby(["game_id", "team"]).agg(
        pass_epa_allowed=("pass_epa", "sum"), dropbacks_allowed=("qb_dropback", "sum"),
        rush_plays_allowed=("rush_plays", "sum"), rush_epa_allowed=("rush_epa", "sum"),
    ).reset_index()

    sn = pd.concat([pd.read_csv(f, usecols=lambda c: c in ["game_id", "position", "team", "defense_snaps"])
                    for f in sorted(glob.glob(os.path.join(DATA, "raw", "nfl_v2", "snap_counts_*.csv")))],
                   ignore_index=True)
    sn["game_id"] = sn["game_id"].astype(str)
    sn = sn[pd.to_numeric(sn["defense_snaps"], errors="coerce").fillna(0) > 0].copy()

    def def_cat(p):
        p = str(p).upper()
        if p in ("CB", "DB", "FS", "SS", "S", "SAF") or p.startswith("CB") or p.startswith("DB"):
            return "DB"
        if "LB" in p:
            return "LB"
        if p in ("DE", "DT", "NT", "DL") or p.startswith("DE") or p.startswith("DT") or p.startswith("DL"):
            return "DL"
        return "OTHER"

    sn["cat"] = [def_cat(p) for p in sn["position"]]
    snp = sn.pivot_table(index=["game_id", "team"], columns="cat", values="defense_snaps",
                         aggfunc="sum", fill_value=0.0).reset_index()
    for c in ("DB", "LB", "DL"):
        if c not in snp.columns:
            snp[c] = 0.0
    snp["def_total_snaps"] = snp["DB"] + snp["LB"] + snp["DL"]
    for c in ("DB", "LB", "DL"):
        snp[f"{c.lower()}_share"] = np.where(snp["def_total_snaps"] > 0,
                                             snp[c] / snp["def_total_snaps"], np.nan)
    snp = snp[["game_id", "team", "db_share", "lb_share", "dl_share"]]

    tg = def_agg.merge(allowed, on=["game_id", "team"], how="left")
    tg = tg.merge(pb_agg, on=["game_id", "team"], how="left")
    tg = tg.merge(snp, on=["game_id", "team"], how="left")
    tg = tg.sort_values(["date", "game_id", "team"]).reset_index(drop=True)
    db = tg["dropbacks_allowed"].replace(0, np.nan)
    rp = tg["rush_plays_allowed"].replace(0, np.nan)
    tg["raw_pressure_rate"] = (tg["def_sacks"] + tg["def_qb_hits"]) / db
    tg["raw_sack_rate"] = tg["def_sacks"] / db
    tg["raw_pass_epa_per_db"] = tg["pass_epa_allowed"] / db
    tg["raw_rush_epa_per_rush"] = tg["rush_epa_allowed"] / rp
    tg["raw_pd_rate"] = (tg["def_pass_defended"] + tg["def_interceptions"]) / db
    tg["raw_int_rate"] = tg["def_interceptions"] / db
    tg["raw_funnel"] = tg["raw_pass_epa_per_db"] - tg["raw_rush_epa_per_rush"]
    for c in RAW_DEF_COLS:
        tg[c] = pd.to_numeric(tg[c], errors="coerce")
    pre = tg[tg["season"] < 2023]
    league_mean = {c: float(pre[c].mean()) if len(pre) and np.isfinite(pre[c].mean()) else float(tg[c].mean())
                   for c in RAW_DEF_COLS}
    tg["_n_prior"] = tg.groupby("team").cumcount().astype(float)
    for c in RAW_DEF_COLS:
        ewm = tg.groupby("team")[c].transform(lambda x: x.shift(1).ewm(span=8, min_periods=1).mean())
        prior = ewm.fillna(league_mean[c])
        tg["prior_" + c] = (tg["_n_prior"] * prior + 4.0 * league_mean[c]) / (tg["_n_prior"] + 4.0)
    meta = {
        "team_game_rows": int(len(tg)),
        "seasons": [int(x) for x in sorted(tg["season"].dropna().unique())],
        "date_min": str(tg["date"].min()), "date_max": str(tg["date"].max()),
        "weekly_reg_rows": int(len(w)),
        "pbp_seasons_files": len(glob.glob(os.path.join(DATA, "raw", "nfl_v2", "v3", "pbp_seasons", "*.csv"))),
        "snap_files": len(glob.glob(os.path.join(DATA, "raw", "nfl_v2", "snap_counts_*.csv"))),
        "league_mean_pre2023": league_mean,
        "proxies": {
            "run_funnel": "raw_funnel = pass_epa_allowed/dropback - rush_epa_allowed/rush (PBP)",
            "rush_epa": "rush_epa_allowed / (plays - pass_plays) (PBP)",
            "pass_epa": "pass_epa_allowed / qb_dropback (PBP)",
            "pressure_rate": "(def_sacks + def_qb_hits) / opponent dropbacks (weekly box)",
            "coverage": "(def_pass_defended + def_interceptions) / opponent dropbacks + DB/LB/DL snap shares",
            "target_redistribution": "opponent defense prior target share / aDOT allowed to WR/TE/RB (box)",
        },
        "unavailable_charting": [
            "blitz_rate_charted", "pressure_rate_charted", "man_vs_zone_rate",
            "slot_vs_perimeter_alignment", "CB1_shadow_coverage", "time_to_throw", "routes_run",
        ],
    }
    return tg, meta


# =====================================================================
# 2) Causal player history + contract panel (real-vig consensus)
# =====================================================================
def build_contract_panel(tg):
    ds = pd.read_parquet(DATASET_PATH, columns=[
        "gid", "pid", "date", "season", "week", "position", "targets", "carries", "receptions",
        "receiving_yards", "rushing_yards", "receiving_air_yards", "offense_snaps"])
    ds["pid"] = ds["pid"].astype(str)
    ds["date"] = pd.to_datetime(ds["date"]).dt.strftime("%Y-%m-%d")
    ds["pos"] = ds["position"].astype(str).str.upper()
    pos_map = ds.groupby("pid")["pos"].agg(lambda s: s.mode().iloc[0] if len(s.mode()) else "").to_dict()

    played = ds[pd.to_numeric(ds["offense_snaps"], errors="coerce").fillna(0) > 0].copy()
    played = played.sort_values(["pid", "date", "gid"]).reset_index(drop=True)
    arr_cols = ["targets", "carries", "receptions", "receiving_yards", "rushing_yards", "receiving_air_yards"]
    col_arr = {k: pd.to_numeric(played[k], errors="coerce").to_numpy(np.float64) for k in arr_cols}
    groups = {}
    for pid, idx in played.groupby("pid", sort=False).groups.items():
        ii = np.asarray(idx)
        groups[str(pid)] = (played["date"].to_numpy()[ii], {k: v[ii] for k, v in col_arr.items()})

    c = pd.read_parquet(CONTRACTS_PATH)
    c["gid"] = c["gid"].astype(str)
    c["pid"] = c["pid"].astype(str)
    c["date"] = pd.to_datetime(c["date"]).dt.strftime("%Y-%m-%d")
    c["season"] = c["season"].astype(int)
    c["team"] = np.where(pd.to_numeric(c["home_flag"], errors="coerce").fillna(0) == 1,
                         c["home_team"], c["away_team"]).astype(str)
    c["opponent"] = c["opponent"].astype(str)
    c["position"] = c["pid"].map(pos_map).astype(str)
    c["pos_group"] = np.where(c["position"].isin(["RB", "FB", "HB"]), "RB",
                              np.where(c["position"] == "WR", "WR",
                                       np.where(c["position"] == "TE", "TE", "OTHER")))
    c["stat"] = c["market"].map(STAT_MAP)

    # defense join by (gid, opponent)
    dcols = ["game_id", "team"] + ["prior_" + x for x in RAW_DEF_COLS]
    ct = tg[dcols].rename(columns={"game_id": "gid", "team": "opponent"})
    c = c.merge(ct, on=["gid", "opponent"], how="left", validate="many_to_one")

    # strictly causal player history as-of date
    keys = list(dict.fromkeys(zip(c["pid"], c["date"], c["stat"], c["line"].astype(float))))
    cache = {}
    for pid, dstr, st, line in keys:
        g = groups.get(str(pid))
        if g is None or st is None:
            cache[(pid, dstr, st, line)] = (0, np.nan, np.nan, np.nan, np.nan, np.nan, np.nan,
                                            np.nan, np.nan, np.nan, np.nan)
            continue
        dates, arrs = g
        idx = int(np.searchsorted(dates, dstr, side="left"))
        if idx == 0:
            cache[(pid, dstr, st, line)] = (0, np.nan, np.nan, np.nan, np.nan, np.nan, np.nan,
                                            np.nan, np.nan, np.nan, np.nan)
            continue
        lo = max(0, idx - 20)
        vals = arrs[st][lo:idx]
        vals = vals[np.isfinite(vals)]
        if len(vals) == 0:
            cache[(pid, dstr, st, line)] = (int(idx), np.nan, np.nan, np.nan, np.nan, np.nan, np.nan,
                                            np.nan, np.nan, np.nan, np.nan)
            continue
        thr = float(math.ceil(line - 1e-9))
        hitr = float((vals >= thr).mean())
        mean20 = float(vals.mean())
        sd20 = float(vals.std(ddof=1)) if len(vals) > 1 else 0.0
        adot = float(arrs["receiving_air_yards"][lo:idx].sum() / max(arrs["targets"][lo:idx].sum(), 1.0))
        cache[(pid, dstr, st, line)] = (
            int(idx), float(np.min(vals)), float(np.max(vals)), hitr, mean20, sd20, adot,
            float(arrs["carries"][lo:idx].mean()), float(arrs["targets"][lo:idx].mean()),
            float(vals.max() >= thr), float(vals.min() >= thr))
    arr = [cache[k] for k in zip(c["pid"], c["date"], c["stat"], c["line"].astype(float))]
    names = ["prior_n", "prior_min20", "prior_max20", "prior_hit20", "prior_mean20", "prior_sd20",
             "prior_adot", "prior_carries20", "prior_targets20", "ever_hit", "always_hit"]
    for j, nm in enumerate(names):
        c[nm] = [a[j] for a in arr]
    c["thr"] = np.ceil(pd.to_numeric(c["line"], errors="coerce") - 1e-9)
    c["floor_ok_hard"] = (c["prior_n"] >= PRIOR_N_MIN) & (c["prior_min20"] >= c["thr"])
    c["ceil_ok_hard"] = (c["prior_n"] >= PRIOR_N_MIN) & (c["prior_max20"] < c["thr"])
    c["cushion_z"] = (c["prior_mean20"] - pd.to_numeric(c["line"], errors="coerce")) / np.maximum(
        pd.to_numeric(c["prior_sd20"], errors="coerce").fillna(1.0), 0.5)
    c["prior_n_s"] = pd.to_numeric(c["prior_n"], errors="coerce").fillna(0) / 10.0
    c["log1p_carries"] = np.log1p(np.maximum(pd.to_numeric(c["carries_ewm5"], errors="coerce").fillna(0), 0))
    c["log1p_targets"] = np.log1p(np.maximum(pd.to_numeric(c["targets_ewm5"], errors="coerce").fillna(0), 0))
    c["is_low_alt"] = (c["alt_dir"].astype(str) == "low").astype(float)
    c["is_high_alt"] = (c["alt_dir"].astype(str) == "high").astype(float)
    c["is_modal"] = c["modal"].astype(bool).astype(float)

    # real-vig asks and fair
    c["ask_yes"] = 1.0 / pd.to_numeric(c["over_decimal"], errors="coerce")
    c["ask_no"] = 1.0 / pd.to_numeric(c["under_decimal"], errors="coerce")
    c["fair_yes"] = pd.to_numeric(c["market_p"], errors="coerce")
    c["fair_no"] = 1.0 - c["fair_yes"]
    c["vig"] = c["ask_yes"] + c["ask_no"] - 1.0
    c["logit_b1"] = logit(c["fair_yes"])

    meta = {
        "contracts_rows": int(len(c)),
        "contracts_seasons": {str(k): int(v) for k, v in c["season"].value_counts().sort_index().items()},
        "contracts_markets": {str(k): int(v) for k, v in c["market"].value_counts().items()},
        "positions": {str(k): int(v) for k, v in c["pos_group"].value_counts().items()},
        "player_history": {
            "dataset_rows": int(len(ds)),
            "dataset_seasons": {str(k): int(v) for k, v in ds["season"].value_counts().sort_index().items()},
            "played_offense_snaps_rows": int(len(played)),
            "dataset_date_min": str(ds["date"].min()), "dataset_date_max": str(ds["date"].max()),
            "lookback_games": 20,
            "defense_merge_coverage": float(c["prior_raw_funnel"].notna().mean()),
            "prior_n_ge10_rate": float((pd.to_numeric(c["prior_n"], errors="coerce") >= PRIOR_N_MIN).mean()),
            "hard_floor_rows": int(c["floor_ok_hard"].sum()),
            "hard_ceiling_rows": int(c["ceil_ok_hard"].sum()),
            "soft_floor_yes_rows": int((c["prior_hit20"] >= FLOOR_HIT_MIN).sum()),
            "soft_ceiling_no_rows": int((c["prior_hit20"] <= CEIL_HIT_MAX).sum()),
        },
        "book_coverage": {str(k): int(v) for k, v in c["books"].value_counts().sort_index().head(12).items()},
        "vig_quantiles": {str(k): float(v) for k, v in c["vig"].quantile([0.01, 0.5, 0.99]).items()},
    }
    return c, meta


def contract_to_legs(c):
    yes = c.copy()
    yes["side"] = "YES"
    yes["side_yes"] = 1
    yes["ask"] = c["ask_yes"].values
    yes["fair"] = c["fair_yes"].values
    yes["hit"] = pd.to_numeric(c["y"], errors="coerce").astype(float).values
    yes["p_cal"] = (c["p_cal_yes"].values if "p_cal_yes" in c.columns else c["fair_yes"].values)
    no = c.copy()
    no["side"] = "NO"
    no["side_yes"] = 0
    no["ask"] = c["ask_no"].values
    no["fair"] = c["fair_no"].values
    no["hit"] = 1.0 - pd.to_numeric(c["y"], errors="coerce").astype(float).values
    no["p_cal"] = (c["p_cal_no"].values if "p_cal_no" in c.columns else c["fair_no"].values)
    legs = pd.concat([yes, no], ignore_index=True)
    legs["band80"] = (legs["ask"] >= BAND_LO) & (legs["ask"] <= BAND_HI)
    legs["band90"] = (legs["ask"] >= BAND90_LO) & (legs["ask"] <= BAND_HI)
    legs["band80_fair"] = (legs["fair"] >= BAND_LO) & (legs["fair"] <= BAND_HI)
    legs["band90_fair"] = (legs["fair"] >= BAND90_LO) & (legs["fair"] <= BAND_HI)
    legs["slate_date"] = legs["date"].astype(str)
    return legs


def hist_filters(c):
    """Apply CoS-064 real-vig filters (no translated_main_fair rows)."""
    c = c.copy()
    mmdd = c["date"].astype(str).str.slice(5, 10)
    nov = int(mmdd.isin(BAD_MMDD).sum())
    c = c[~mmdd.isin(BAD_MMDD)].copy()
    valid_ask = (c["ask_yes"].between(0.01, 0.99)) & (c["ask_no"].between(0.01, 0.99))
    valid_vig = c["vig"].between(-0.02, HIST_VIG_MAX)
    fair_ok = ((c["ask_yes"] - c["fair_yes"]).between(-0.05, HIST_ASKFAIR_MAX)
               & (c["ask_no"] - c["fair_no"]).between(-0.05, HIST_ASKFAIR_MAX))
    audit = {
        "contracts_rows_prefilter": int(len(c) + nov),
        "nov_28_29_excluded": nov,
        "ask_out_of_range_excluded": int((~valid_ask).sum()),
        "vig_out_of_range_excluded": int((~valid_vig).sum()),
        "ask_fair_out_of_range_excluded": int((~fair_ok).sum()),
        "translated_main_fair_rows_used": 0,
        "price_source": "real-vig multi-book consensus (fs_nfl_contracts_features: over_decimal/under_decimal include vig; market_p is proportional de-vig fair); matches fs_parlay_legs price_source=book_contract",
        "books_ge2_rate": float((pd.to_numeric(c["books"], errors="coerce") >= 2).mean()),
    }
    c = c[valid_ask & valid_vig & fair_ok].copy()
    audit["contracts_rows_after_filter"] = int(len(c))
    return c, audit


# =====================================================================
# 3) Calibration (prior fold only; anchored on logit B1)
# =====================================================================
def fit_calibrator(train_c, market):
    tr = train_c[(train_c["market"] == market) &
                 (pd.to_numeric(train_c["prior_n"], errors="coerce") >= PRIOR_N_MIN)].copy()
    tr = tr[np.isfinite(tr["fair_yes"].to_numpy(float)) & np.isfinite(tr["y"].to_numpy(float))]
    info = {"market": market, "n_train": int(len(tr)), "fit": False, "features": FEATURES}
    if len(tr) < 200 or tr["y"].nunique() < 2:
        return None, info
    X = tr[FEATURES].apply(pd.to_numeric, errors="coerce").to_numpy(np.float64).copy()
    y = tr["y"].astype(int).to_numpy()
    ok = np.isfinite(y)
    X, y = X[ok], y[ok]
    med = np.nanmedian(X, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    ind = np.where(~np.isfinite(X))
    if len(ind[0]):
        X[ind] = np.take(med, ind[1])
    mu = X.mean(axis=0)
    sd = X.std(axis=0)
    sd = np.where(sd > 1e-9, sd, 1.0)
    Xs = (X - mu) / sd
    clf = LogisticRegression(C=1.0, max_iter=400, solver="lbfgs")
    clf.fit(Xs, y)
    p = np.clip(sigmoid(Xs @ clf.coef_[0] + clf.intercept_[0]), 0.005, 0.995)
    b1 = np.clip(tr["fair_yes"].to_numpy(float)[ok], 0.005, 0.995)
    info.update({
        "fit": True, "coef": [float(v) for v in clf.coef_[0]], "intercept": float(clf.intercept_[0]),
        "train_hit": float(y.mean()),
        "train_brier_pcal": float(np.mean((p - y) ** 2)),
        "train_brier_b1": float(np.mean((b1 - y) ** 2)),
    })
    return {"mu": mu, "sd": sd, "med": med, "coef": clf.coef_[0].copy(),
            "intercept": float(clf.intercept_[0]), "features": FEATURES}, info


def apply_calibrator(c, model, market):
    out = c.copy()
    if "p_cal_yes" not in out.columns:
        out["p_cal_yes"] = out["fair_yes"].clip(0.005, 0.995)
    m = (out["market"] == market)
    if model is not None and m.any():
        X = out.loc[m, FEATURES].apply(pd.to_numeric, errors="coerce").to_numpy(np.float64).copy()
        ind = np.where(~np.isfinite(X))
        if len(ind[0]):
            X[ind] = np.take(model["med"], ind[1])
        Xs = (X - model["mu"]) / model["sd"]
        out.loc[m, "p_cal_yes"] = np.clip(sigmoid(Xs @ model["coef"] + model["intercept"]), 0.005, 0.995)
    out["p_cal_no"] = 1.0 - out["p_cal_yes"]
    return out


# =====================================================================
# 4) Thresholds + pre-registered bucket masks
# =====================================================================
def compute_thresholds(train_legs):
    out = {}
    specs = [
        ("carries_ewm5", [0.25, 0.33, 0.50, 0.60, 0.67, 0.75]),
        ("targets_ewm5", [0.25, 0.33, 0.50, 0.60, 0.67, 0.75]),
        ("snap_pct_ewm5", [0.33, 0.50, 0.67]),
        ("prior_adot", [0.33, 0.50, 0.67]),
        ("prior_raw_funnel", [0.33, 0.50, 0.67]),
        ("prior_raw_rush_epa_per_rush", [0.25, 0.33, 0.50, 0.67]),
        ("prior_raw_pass_epa_per_db", [0.25, 0.33, 0.50, 0.67]),
        ("prior_raw_pressure_rate", [0.33, 0.50, 0.67]),
        ("prior_raw_pd_rate", [0.33, 0.50, 0.67]),
        ("team_spread", [0.33, 0.50, 0.67]),
        ("team_implied_total", [0.33, 0.50, 0.67]),
    ]
    for mk, g in train_legs.groupby("market"):
        t = {}
        for col, qs in specs:
            x = pd.to_numeric(g[col], errors="coerce")
            for q in qs:
                qn = int(round(q * 100))
                t[f"{col}__q{qn}"] = float(x.quantile(q)) if x.notna().any() else float("nan")
        out[str(mk)] = t
    return out


def _qarr(legs, thresholds, col, qname):
    mk = legs["market"].astype(str).to_numpy()
    arr = np.full(len(legs), np.nan)
    for market, t in thresholds.items():
        m = mk == market
        if m.any():
            arr[m] = t.get(f"{col}__{qname}", np.nan)
    return arr


def bucket_masks(legs, thresholds):
    pos = legs["pos_group"].astype(str).to_numpy()
    mk = legs["market"].astype(str).to_numpy()
    side = legs["side"].astype(str).to_numpy()
    pn = pd.to_numeric(legs["prior_n"], errors="coerce").to_numpy()
    base_ok = pn >= PRIOR_N_MIN
    car = pd.to_numeric(legs["carries_ewm5"], errors="coerce").to_numpy()
    tgt = pd.to_numeric(legs["targets_ewm5"], errors="coerce").to_numpy()
    hit20 = pd.to_numeric(legs["prior_hit20"], errors="coerce").to_numpy()
    adot = pd.to_numeric(legs["prior_adot"], errors="coerce").to_numpy()
    fn = pd.to_numeric(legs["prior_raw_funnel"], errors="coerce").to_numpy()
    re = pd.to_numeric(legs["prior_raw_rush_epa_per_rush"], errors="coerce").to_numpy()
    pe = pd.to_numeric(legs["prior_raw_pass_epa_per_db"], errors="coerce").to_numpy()
    pr = pd.to_numeric(legs["prior_raw_pressure_rate"], errors="coerce").to_numpy()
    pdv = pd.to_numeric(legs["prior_raw_pd_rate"], errors="coerce").to_numpy()
    sp = pd.to_numeric(legs["team_spread"], errors="coerce").to_numpy()
    im = pd.to_numeric(legs["team_implied_total"], errors="coerce").to_numpy()

    def q(col, name):
        return _qarr(legs, thresholds, col, name)

    yesb = side == "YES"
    nob = side == "NO"
    out = {}
    out["YES_RB_RUN_FUNNEL_CARRY"] = (
        yesb & (pos == "RB") & (mk == "player_rush_yds") & base_ok
        & (car >= q("carries_ewm5", "q60")) & (fn >= q("prior_raw_funnel", "q67"))
        & (hit20 >= FLOOR_HIT_MIN))
    out["YES_RB_TOUGH_RUN_LOWLINE"] = (
        yesb & (pos == "RB") & (mk == "player_rush_yds") & base_ok
        & (car >= q("carries_ewm5", "q60")) & (re <= q("prior_raw_rush_epa_per_rush", "q25"))
        & (hit20 >= FLOOR_HIT_MIN))
    out["YES_RB_LEAD_SCRIPT"] = (
        yesb & (pos == "RB") & (mk == "player_rush_yds") & base_ok
        & (car >= q("carries_ewm5", "q60")) & (sp >= q("team_spread", "q50"))
        & (im >= q("team_implied_total", "q50")) & (hit20 >= FLOOR_HIT_MIN))
    out["YES_WR_WEAK_PASSD"] = (
        yesb & (pos == "WR") & (mk == "player_receptions") & base_ok
        & (tgt >= q("targets_ewm5", "q60")) & (pe >= q("prior_raw_pass_epa_per_db", "q67"))
        & (hit20 >= FLOOR_HIT_MIN))
    out["YES_TE_BLITZ_HOT"] = (
        yesb & (pos == "TE") & (mk == "player_receptions") & base_ok
        & (tgt >= q("targets_ewm5", "q50")) & (pr >= q("prior_raw_pressure_rate", "q67"))
        & (hit20 >= FLOOR_HIT_MIN))
    out["NO_WR_DEEP_PRESSURE"] = (
        nob & (pos == "WR") & (mk == "player_reception_yds") & base_ok
        & (adot >= q("prior_adot", "q67")) & (pr >= q("prior_raw_pressure_rate", "q67"))
        & (hit20 <= CEIL_HIT_MAX))
    out["NO_WR_DEEP_SHUTDOWN"] = (
        nob & (pos == "WR") & (mk == "player_reception_yds") & base_ok
        & (adot >= q("prior_adot", "q67")) & (pdv >= q("prior_raw_pd_rate", "q67"))
        & (pe <= q("prior_raw_pass_epa_per_db", "q33")) & (hit20 <= CEIL_HIT_MAX))
    out["NO_RB_TRAIL_TOUGHRUN"] = (
        nob & (pos == "RB") & (mk == "player_rush_yds") & base_ok
        & (sp <= q("team_spread", "q50")) & (re <= q("prior_raw_rush_epa_per_rush", "q33"))
        & (hit20 <= CEIL_HIT_MAX))
    out["NO_TE_LOWTGT_COVER"] = (
        nob & (pos == "TE") & (mk == "player_reception_yds") & base_ok
        & (tgt <= q("targets_ewm5", "q50"))
        & ((pe <= q("prior_raw_pass_epa_per_db", "q33")) | (pdv >= q("prior_raw_pd_rate", "q67")))
        & (hit20 <= CEIL_HIT_MAX))
    out["NO_WR_LOWVOL_BLITZ"] = (
        nob & (pos == "WR") & (mk == "player_receptions") & base_ok
        & (tgt <= q("targets_ewm5", "q33")) & (pr >= q("prior_raw_pressure_rate", "q50"))
        & (hit20 <= CEIL_HIT_MAX))
    return out


# =====================================================================
# 5) F1/F2 evaluation
# =====================================================================
def loss_arrays(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    br = (p - y) ** 2
    ll = -(y * np.log(p) + (1 - y) * np.log(1 - p))
    return br, ll


def eval_fold(fold, test_legs, train_legs, tests_out):
    thresholds = compute_thresholds(train_legs)
    masks_np = bucket_masks(test_legs, thresholds)
    masks = {k: pd.Series(v, index=test_legs.index) for k, v in masks_np.items()}
    res = {"fold": fold["name"], "train": fold["train"], "test": fold["test"],
           "thresholds": thresholds, "baselines": {}, "buckets": {}, "all_legs_buckets": {}}
    # band baselines
    for band_name, band_col in [("band80", "band80"), ("band90", "band90")]:
        for side in ["YES", "NO"]:
            sub = test_legs[test_legs[band_col] & (test_legs["side"] == side)]
            if len(sub) == 0:
                res["baselines"][f"{band_name}|{side}"] = {"n": 0}
                continue
            y = sub["hit"].to_numpy(float)
            ask = sub["ask"].to_numpy(float)
            b1 = sub["fair"].to_numpy(float)
            pc = sub["p_cal"].to_numpy(float)
            br_b1, ll_b1 = loss_arrays(b1, y)
            br_pc, ll_pc = loss_arrays(pc, y)
            res["baselines"][f"{band_name}|{side}"] = {
                "n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
                "n_days": int(sub["slate_date"].nunique()),
                "hit_rate": float(y.mean()), "bust_rate": float(1 - y.mean()),
                "bust_wilson95": wilson_ci(int((1 - y).sum()), len(sub)),
                "mean_ask": float(ask.mean()), "mean_b1": float(b1.mean()),
                "mean_p_cal": float(pc.mean()),
                "realized_minus_ask": float(y.mean() - ask.mean()),
                "brier_b1": float(br_b1.mean()), "brier_p_cal": float(br_pc.mean()),
                "logloss_b1": float(ll_b1.mean()), "logloss_p_cal": float(ll_pc.mean()),
                "dBrier_vs_B1": float((br_b1 - br_pc).mean()),
                "dLogLoss_vs_B1": float((ll_b1 - ll_pc).mean()),
            }

    def score_selection(sel, base, band_name, bname, side, family):
        n_sel = int(len(sel))
        cell = {"bucket": bname, "side": side, "band": band_name,
                "n_sel": n_sel, "n_base": int(len(base))}
        if n_sel == 0:
            return cell, False
        y = sel["hit"].to_numpy(float)
        ask = sel["ask"].to_numpy(float)
        b1 = sel["fair"].to_numpy(float)
        pc = sel["p_cal"].to_numpy(float)
        hit = float(y.mean())
        br_b1, ll_b1 = loss_arrays(b1, y)
        br_pc, ll_pc = loss_arrays(pc, y)
        imp_br = br_b1 - br_pc
        imp_ll = ll_b1 - ll_pc
        base_y = base["hit"].to_numpy(float)
        base_bust = 1.0 - base_y
        sel_mask = np.isin(base.index.to_numpy(), sel.index.to_numpy())
        cell.update({
            "n_games": int(sel["gid"].nunique()), "n_days": int(sel["slate_date"].nunique()),
            "hit_rate": hit, "bust_rate": float(1 - hit),
            "bust_wilson95": wilson_ci(int((1 - y).sum()), n_sel),
            "baseline_bust_rate": float(1.0 - base_y.mean()),
            "mean_ask": float(ask.mean()), "mean_b1": float(b1.mean()),
            "mean_p_cal": float(pc.mean()),
            "realized_minus_ask": float(hit - ask.mean()),
            "brier_b1": float(br_b1.mean()), "brier_p_cal": float(br_pc.mean()),
            "logloss_b1": float(ll_b1.mean()), "logloss_p_cal": float(ll_pc.mean()),
            "dBrier_vs_B1": float(imp_br.mean()), "dLogLoss_vs_B1": float(imp_ll.mean()),
        })
        for ctype, ckey in [("game", "gid"), ("date", "slate_date")]:
            codes_b, kb = cluster_codes(base[ckey].to_numpy())
            idx_b = boot_idx(kb, dseed("HISTBUST", fold["name"], bname, band_name, side, ctype))
            est_b, lo_b, hi_b, p_b = boot_diff_sel(base_bust, sel_mask, codes_b, kb, idx_b)
            cell[f"bust_reduction_{ctype}"] = {
                "estimate": est_b, "ci95": [lo_b, hi_b], "p": p_b, "clusters": int(kb)}
            codes_s, ks = cluster_codes(sel[ckey].to_numpy())
            idx_br = boot_idx(ks, dseed("HISTBR", fold["name"], bname, band_name, side, ctype))
            est_br, lo_br, hi_br, p_br = boot_mean_vals(imp_br, codes_s, ks, idx_br)
            cell[f"brier_improvement_{ctype}"] = {
                "estimate": est_br, "ci95": [lo_br, hi_br], "p": p_br, "clusters": int(ks)}
            idx_ll = boot_idx(ks, dseed("HISTLL", fold["name"], bname, band_name, side, ctype))
            est_ll, lo_ll, hi_ll, p_ll = boot_mean_vals(imp_ll, codes_s, ks, idx_ll)
            cell[f"ll_improvement_{ctype}"] = {
                "estimate": est_ll, "ci95": [lo_ll, hi_ll], "p": p_ll, "clusters": int(ks)}
            if n_sel >= MIN_SEL:
                for metric, d in [("bust_reduction", cell[f"bust_reduction_{ctype}"]),
                                  ("brier_improvement", cell[f"brier_improvement_{ctype}"]),
                                  ("ll_improvement", cell[f"ll_improvement_{ctype}"])]:
                    tests_out.append({
                        "family": family, "fold": fold["name"], "bucket": bname, "side": side,
                        "band": band_name, "cluster": ctype, "metric": metric,
                        "n_sel": n_sel, "estimate": d["estimate"],
                        "ci_lo": d["ci95"][0], "ci_hi": d["ci95"][1], "p_raw": d["p"],
                    })
        return cell, True

    for band_name, band_col in [("band80", "band80"), ("band90", "band90")]:
        for b in BUCKETS:
            bname = b["name"]
            side = b["side"]
            base = test_legs[test_legs[band_col] & (test_legs["side"] == side)]
            if len(base) == 0:
                res["buckets"][f"{bname}|{band_name}"] = {
                    "bucket": bname, "side": side, "band": band_name, "n_sel": 0, "n_base": 0}
                continue
            sel = base[masks[bname].loc[base.index]]
            cell, _ = score_selection(sel, base, band_name, bname, side, "hist_oos_tail")
            res["buckets"][f"{bname}|{band_name}"] = cell

    # sensitivity: all matching legs (no price band), useful power for score/bust diagnostics
    for b in BUCKETS:
        bname = b["name"]
        side = b["side"]
        base = test_legs[test_legs["side"] == side]
        sel = test_legs[masks[bname].to_numpy(bool)]
        cell, ok = score_selection(sel, base, "all", bname, side, "hist_oos_all_legs")
        res["all_legs_buckets"][bname] = cell
    return res


# =====================================================================
# 6) F3 Dec-2026 real-Kalshi + shadow + odds_hist audits
# =====================================================================
def f3_audit():
    files = sorted(glob.glob(SNAP_GLOB))
    series_counts = {}
    nfl_rows = 0
    nfl_valid = 0
    nfl_tickers = set()
    nfl_dates = set()
    nfl_series = set()
    nfl_games = set()
    all_pre_rows = 0
    all_pre_tickers = set()
    for f in files:
        try:
            x = pd.read_parquet(f, columns=[c for c in ["series", "ticker", "game_start_utc", "minutes_to_tip",
                                                   "pregame", "ask_valid", "game_key"] if c in pd.read_parquet(f).columns])
        except Exception:
            continue
        sc = x["series"].astype(str)
        for k, v in sc.value_counts().items():
            series_counts[k] = series_counts.get(k, 0) + int(v)
        m_pre = (x["pregame"] == True) & (x["ask_valid"] == True)
        all_pre_rows += int(m_pre.sum())
        all_pre_tickers.update(x.loc[m_pre, "ticker"].astype(str).unique().tolist())
        nfl = x[sc.str.upper().str.contains("NFL")]
        if len(nfl):
            nfl_rows += len(nfl)
            nfl_series.update(nfl["series"].astype(str).unique().tolist())
            gs = pd.to_datetime(nfl["game_start_utc"], utc=True, errors="coerce")
            et = gs.dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
            nfl_tickers.update(nfl["ticker"].astype(str).unique().tolist())
            nfl_dates.update([d for d in et.dropna().unique().tolist() if d.startswith("2026-12")])
            valid = nfl[m_pre.loc[nfl.index]]
            nfl_valid += len(valid)
            if "game_key" in nfl.columns:
                nfl_games.update(valid["game_key"].astype(str).unique().tolist())
    # results.jsonl audit
    results_tickers = set()
    results_series = {}
    results_dates = set()
    nfl_results = 0
    nfl_prop_results = 0
    with open(RESULTS_PATH) as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except Exception:
                continue
            t = str(r.get("ticker", ""))
            results_tickers.add(t)
            ser = t.split("-")[0]
            results_series[ser] = results_series.get(ser, 0) + 1
            m = re.match(r"(KX[A-Z0-9]+)-(\d{2}[A-Z]{3}\d{2})", t)
            if m:
                results_dates.add(m.group(2))
            if "NFL" in ser.upper():
                nfl_results += 1
                if any(x in ser.upper() for x in ["REC", "RUSH", "YDS", "PASS"]):
                    nfl_prop_results += 1
    # nfl_week_2026 local outcome coverage
    w26 = pd.read_csv(os.path.join(DATA, "raw", "nfl_week_2026.csv"),
                      usecols=lambda c: c in ["season", "week", "season_type", "game_id"])
    if "season_type" in w26.columns:
        w26 = w26[w26["season_type"].astype(str).str.upper() == "REG"]
    g26 = pd.read_csv(os.path.join(DATA, "raw", "nfl_games.csv"),
                      usecols=["game_id", "season", "week", "gameday"])
    g26 = g26[g26["season"] == 2026].copy()
    g26["date"] = pd.to_datetime(g26["gameday"]).dt.strftime("%Y-%m-%d")
    w26_gids = set(w26["game_id"].astype(str).unique())
    g26["in_weekly"] = g26["game_id"].astype(str).isin(w26_gids)
    return {
        "snapshot_files_scanned": len(files),
        "series_counts_all": series_counts,
        "all_sports_pregame_valid_rows": int(all_pre_rows),
        "all_sports_pregame_valid_tickers": int(len(all_pre_tickers)),
        "nfl_series_names": sorted(nfl_series),
        "nfl_snapshot_rows_all": int(nfl_rows),
        "nfl_pregame_valid_rows": int(nfl_valid),
        "nfl_unique_tickers": int(len(nfl_tickers)),
        "nfl_dec2026_et_dates": sorted(nfl_dates),
        "nfl_game_keys_valid": int(len(nfl_games)),
        "nfl_player_prop_series_present": any(
            s in ("KXNFLPASSYDS", "KXNFLRUSHYDS", "KXNFLRECYDS", "KXNFLREC", "KXNFLRUSH", "KXNFLPASS")
            or ("KXNFL" in s and s not in ("KXNFLSPREAD", "KXNFLTOTAL", "KXNFLGAME"))
            for s in nfl_series),
        "results_jsonl_tickers": int(len(results_tickers)),
        "results_jsonl_dates": int(len(results_dates)),
        "results_jsonl_series_counts": results_series,
        "results_jsonl_nfl_tickers": int(nfl_results),
        "results_jsonl_nfl_prop_tickers": int(nfl_prop_results),
        "nfl_week_2026_max_week": int(w26["week"].max()) if len(w26) else None,
        "nfl_week_2026_games_rows": int(len(g26)),
        "nfl_week_2026_games_in_weekly": int(g26["in_weekly"].sum()),
        "nfl_week_2026_date_max": str(g26.loc[g26["in_weekly"], "date"].max()) if g26["in_weekly"].any() else None,
        "nfl_f3_prop_settled_dates": 0,
        "nfl_f3_prop_legs": 0,
        "nfl_f3_prop_coverage_gate": False,
        "note": ("Dec-2026 quote_time_log contains only NFL game-level markets (KXNFLSPREAD/KXNFLTOTAL/KXNFLGAME); "
                 "no KXNFL player-prop series exist in quote_time_log or results.jsonl. F3 NFL prop asks/settlements "
                 "are not available locally, so no F3 NFL prop taker/maker ROI is claimed."),
    }


def shadow_audit():
    out = {
        "brief_path": SHADOW_DB_BRIEF,
        "brief_path_exists": bool(os.path.exists(SHADOW_DB_BRIEF)),
        "verified_path": SHADOW_DB,
        "verified_path_exists": bool(os.path.exists(SHADOW_DB)),
        "nfl_series_meta_rows": 0,
        "maker_sim_estimable": False,
        "note": "",
    }
    if not out["verified_path_exists"]:
        out["note"] = "verified shadow_quotes.db missing; no maker sim possible."
        return out
    con = sqlite3.connect(f"file:{SHADOW_DB}?mode=ro", uri=True)
    try:
        rows = con.execute(
            "SELECT series, COUNT(*) FROM meta_ticker GROUP BY series ORDER BY COUNT(*) DESC").fetchall()
        out["series_counts"] = {str(k): int(v) for k, v in rows}
        nfl_rows = con.execute(
            "SELECT COUNT(*) FROM meta_ticker WHERE UPPER(COALESCE(series,'')) LIKE '%NFL%'").fetchone()[0]
        out["nfl_series_meta_rows"] = int(nfl_rows)
    finally:
        con.close()
    out["maker_sim_estimable"] = bool(out["nfl_series_meta_rows"] > 0)
    if not out["maker_sim_estimable"]:
        out["note"] = ("verified shadow_quotes.db has zero NFL rows in meta_ticker "
                       "(series are NBA/NCAAM/NHL only); fill-conditional maker adverse-selection "
                       "simulation is NOT estimable for NFL and no maker ROI is claimed.")
    return out


def odds_hist_audit():
    out = {"read_only_uri": True, "exists": bool(os.path.exists(ODDS_DB))}
    if not out["exists"]:
        return out
    con = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
    try:
        out["nfl_prop_rows"] = int(con.execute(
            "SELECT COUNT(*) FROM prop_lines WHERE sport='americanfootball_nfl'").fetchone()[0])
        out["nfl_events"] = int(con.execute(
            "SELECT COUNT(DISTINCT event_id) FROM prop_lines WHERE sport='americanfootball_nfl'").fetchone()[0])
        out["nfl_date_min_utc"], out["nfl_date_max_utc"] = con.execute(
            "SELECT MIN(commence_time), MAX(commence_time) FROM prop_lines WHERE sport='americanfootball_nfl'").fetchone()
        out["nfl_markets"] = {str(k): int(v) for k, v in con.execute(
            "SELECT market, COUNT(*) FROM prop_lines WHERE sport='americanfootball_nfl' GROUP BY market").fetchall()}
    finally:
        con.close()
    out["note"] = ("odds_hist.db read-only audit only; no rows used to construct prices. "
                   "Derived real-vig consensus in fs_nfl_contracts_features/fbq006 already aggregates "
                   "these book quotes; book-row extremes are capped near 0.89 over / 0.98 under.")
    return out


# =====================================================================
# 7) Main
# =====================================================================
def fmt(x, nd=4, pct=False):
    if x is None:
        return "NA"
    try:
        v = float(x)
    except Exception:
        return str(x)
    if not math.isfinite(v):
        return "NA"
    if pct:
        return f"{v * 100:.2f}%"
    return f"{v:.{nd}f}"


def ci_str(ci, nd=4, pct=False):
    if not ci or ci[0] is None or ci[1] is None:
        return "NA"
    if pct:
        return f"[{ci[0]*100:.2f}%, {ci[1]*100:.2f}%]"
    return f"[{ci[0]:.{nd}f}, {ci[1]:.{nd}f}]"


def main():
    log("FBQ-412: building causal NFL team-defense panel...")
    tg, def_meta = build_team_defense()
    log(f"  team-defense rows={def_meta['team_game_rows']} seasons={def_meta['seasons']} "
        f"dates={def_meta['date_min']}..{def_meta['date_max']}")

    log("building contract panel + causal player history...")
    c_raw, panel_meta = build_contract_panel(tg)
    log(f"  contracts={panel_meta['contracts_rows']} seasons={panel_meta['contracts_seasons']} "
        f"hard_floor={panel_meta['player_history']['hard_floor_rows']} "
        f"hard_ceil={panel_meta['player_history']['hard_ceiling_rows']}")

    c, hist_audit = hist_filters(c_raw)
    log(f"  filtered real-vig contracts={len(c)} audit={hist_audit}")

    # coverage by season/side/band (descriptive; before fold split)
    cov = {
        "hist_filters": hist_audit,
        "panel": panel_meta,
        "team_defense": def_meta,
        "by_season": {},
        "tail_floor_prevalence": {},
    }
    for s in sorted(c["season"].unique()):
        sub = c[c["season"] == s]
        d = {"contracts": int(len(sub)), "games": int(sub["gid"].nunique()),
             "dates": int(sub["date"].nunique())}
        for side, askcol in [("YES", "ask_yes"), ("NO", "ask_no")]:
            ask = pd.to_numeric(sub[askcol], errors="coerce")
            b80 = (ask >= 0.80) & (ask <= 0.99)
            b90 = (ask >= 0.90) & (ask <= 0.99)
            y = sub["y"].astype(float) if side == "YES" else 1.0 - sub["y"].astype(float)
            d[f"{side}_band80_n"] = int(b80.sum())
            d[f"{side}_band80_bust"] = float(1.0 - y[b80].mean()) if b80.any() else None
            d[f"{side}_band90_n"] = int(b90.sum())
            d[f"{side}_band90_bust"] = float(1.0 - y[b90].mean()) if b90.any() else None
            d[f"{side}_max_ask"] = float(ask.max()) if ask.notna().any() else None
        d["hard_floor_yes_rows"] = int(sub["floor_ok_hard"].sum())
        d["hard_ceiling_no_rows"] = int(sub["ceil_ok_hard"].sum())
        d["soft_floor_yes_rows"] = int((sub["prior_hit20"] >= FLOOR_HIT_MIN).sum())
        d["soft_ceiling_no_rows"] = int((sub["prior_hit20"] <= CEIL_HIT_MAX).sum())
        cov["by_season"][str(s)] = d
    log("coverage by season: " + json.dumps(safe(cov["by_season"])))

    # Build legs once; split by fold
    results = {
        "study": "FBQ-412 CoS-065 Tier-0 Matchup #3 NFL coverage/run-funnel matchups for YES floors & NO ceilings",
        "date": "2026-12-23",
        "seed": SEED,
        "bootstrap_B": B_BOOT,
        "guardrails": {
            "synthetic_ask_roi_banned": True,
            "historical_roi_claim": "NONE (F1/F2 are probability/bust/Brier-only, real-vig consensus asks; no ROI claim)",
            "f3_source": "real Kalshi asks (quote_time_log + results.jsonl, ET slate_date); NFL has 0 player-prop series -> F3 NFL ROI not estimable",
            "shadow_maker_sim": "shadow_quotes.db?mode=ro audited; zero NFL series in meta_ticker -> maker sim not estimable, no maker-ROI claim",
            "calibrated_probability": "prior-fold per-market logistic anchored on logit(B1 market_p) + causal features; zero refit on test seasons",
            "multiplicity": "BH FDR q and Holm p across all finite formal tests",
        },
        "definitions": {
            "historical_price_source": "real-vig multi-book consensus from fs_nfl_contracts_features (over_decimal/under_decimal vig-inclusive asks; market_p proportional de-vig fair = B1)",
            "B1": "closing market fair probability (market_p for YES, 1-market_p for NO)",
            "bands": "band80 = ask in [0.80, 0.99]; band90 = ask in [0.90, 0.99] (real-vig ask for F1/F2; no F3 NFL prop band)",
            "floor_consistency": f"prior_n>={PRIOR_N_MIN} over strictly prior played games; soft floor prior_hit20>={FLOOR_HIT_MIN} (YES) / ceiling prior_hit20<={CEIL_HIT_MAX} (NO); hard zero-bust prior_min20>=thr / prior_max20<thr reported separately",
            "fees": "exact Kalshi taker ceil fee ceil(0.07*p*(1-p)*100)/100; maker sim not estimable (no NFL shadow quotes)",
            "folds": "F1 train 2023 -> test 2024; F2 train 2023-24 -> test 2025; F3 Dec-2026 real Kalshi (NFL prop unavailable)",
            "funnel": "raw_funnel = pass_epa_allowed/dropback - rush_epa_allowed/rush (higher = run-funnel: allows relatively more rush EPA)",
        },
        "coverage": {**cov, "f3": f3_audit(), "shadow_maker": shadow_audit(), "odds_hist": odds_hist_audit()},
        "buckets_preregistered": BUCKETS,
        "calibration_models": {},
        "folds": {},
        "formal_tests": {},
        "verdict": {},
    }
    log("F3 audit: " + json.dumps(safe({k: v for k, v in results["coverage"]["f3"].items()
                                         if k not in ("series_counts_all", "results_jsonl_series_counts")})))
    log("Shadow audit: " + json.dumps(safe({k: v for k, v in results["coverage"]["shadow_maker"].items()
                                             if k != "series_counts"})))

    tests_out = []
    all_legs = contract_to_legs(c)
    log(f"total legs={len(all_legs)} band80={int(all_legs['band80'].sum())} band90={int(all_legs['band90'].sum())}")

    for fold in FOLDS:
        fname = fold["name"]
        train_c = c[c["season"].isin(fold["train"])].copy()
        test_c = c[c["season"].isin(fold["test"])].copy()
        overlap = len(set(train_c["gid"].astype(str)) & set(test_c["gid"].astype(str)))
        assert overlap == 0, f"gid overlap {fname}: {overlap}"
        assert str(train_c["date"].max()) < str(test_c["date"].min()), f"chronology violation {fname}"
        train_legs = contract_to_legs(train_c)
        test_cal = test_c.copy()
        for market in sorted(c["market"].unique()):
            model, info = fit_calibrator(train_c, market)
            results["calibration_models"][f"{fname}|{market}"] = info
            test_cal = apply_calibrator(test_cal, model, market)
        test_legs = contract_to_legs(test_cal)
        fold_res = eval_fold(fold, test_legs, train_legs, tests_out)
        fold_res["n_train_contracts"] = int(len(train_c))
        fold_res["n_test_contracts"] = int(len(test_c))
        fold_res["n_test_legs"] = int(len(test_legs))
        fold_res["n_test_games"] = int(test_c["gid"].nunique())
        fold_res["n_test_dates"] = int(test_c["date"].nunique())
        fold_res["gid_overlap"] = int(overlap)
        fold_res["train_max_date"] = str(train_c["date"].max())
        fold_res["test_min_date"] = str(test_c["date"].min())
        fold_res["test_max_date"] = str(test_c["date"].max())
        results["folds"][fname] = fold_res
        log(f"fold {fname}: train={len(train_c)} test={len(test_c)} "
            f"cal_fits={sum(1 for k,v in results['calibration_models'].items() if k.startswith(fname) and v.get('fit'))} "
            f"tests_so_far={len(tests_out)}")

    # Multiplicity
    p_raw = [t.get("p_raw") for t in tests_out]
    finite_idx = [i for i, p in enumerate(p_raw) if p is not None and np.isfinite(p)]
    pv = np.array([p_raw[i] for i in finite_idx], float)
    bh = bh_adjust(pv) if len(pv) else np.array([])
    holm = holm_adjust(pv) if len(pv) else np.array([])
    for j, i in enumerate(finite_idx):
        tests_out[i]["q_bh"] = float(bh[j])
        tests_out[i]["p_holm"] = float(holm[j])
    for t in tests_out:
        t.setdefault("q_bh", None)
        t.setdefault("p_holm", None)
    results["formal_tests"] = {
        "n_tests": len(tests_out), "n_finite": len(finite_idx), "cells": tests_out}
    log(f"multiplicity: {len(tests_out)} tests ({len(finite_idx)} finite)")

    # Gate checks
    cell_index = {}
    for t in tests_out:
        key = (t["fold"], t["bucket"], t["band"], t["cluster"], t["metric"])
        cell_index[key] = t

    def sig_pos(t):
        if not t or t.get("q_bh") is None:
            return False
        ci_lo = t.get("ci_lo")
        return (ci_lo is not None and np.isfinite(ci_lo) and ci_lo > 0 and t["q_bh"] <= 0.05)

    f3_cov_ok = bool(results["coverage"]["f3"]["nfl_f3_prop_coverage_gate"])
    gate_by_bucket = {}
    for b in BUCKETS:
        bname = b["name"]
        side = b["side"]
        flags = {}
        for metric in ["bust_reduction", "brier_improvement", "ll_improvement"]:
            per_fold = {}
            for fname in ["F1", "F2"]:
                ok_band = False
                hits = []
                for band in ["band80", "band90"]:
                    for cl in ["game", "date"]:
                        t = cell_index.get((fname, bname, band, cl, metric))
                        if sig_pos(t):
                            ok_band = True
                            hits.append({"band": band, "cluster": cl, "estimate": t["estimate"],
                                         "ci95": [t["ci_lo"], t["ci_hi"]], "q_bh": t["q_bh"],
                                         "n_sel": t["n_sel"]})
                per_fold[fname] = {"significant": ok_band, "hits": hits}
            flags[metric] = per_fold
        bust_ok = all(flags["bust_reduction"][f]["significant"] for f in ["F1", "F2"])
        brier_ok = all(flags["brier_improvement"][f]["significant"] for f in ["F1", "F2"])
        ll_ok = all(flags["ll_improvement"][f]["significant"] for f in ["F1", "F2"])
        f3_positive = False  # no F3 NFL prop quotes / no NFL shadow quotes
        edge_bucket = bool(f3_cov_ok and bust_ok and brier_ok and ll_ok and f3_positive)
        deployable_bucket = bool(bust_ok and brier_ok and ll_ok)
        gate_by_bucket[bname] = {
            "side": side,
            "bust_reduction_F1F2": bust_ok,
            "brier_improvement_F1F2": brier_ok,
            "ll_improvement_F1F2": ll_ok,
            "f3_taker_or_maker_roi_positive": f3_positive,
            "EDGE_bucket": edge_bucket,
            "DEPLOYABLE_bucket": deployable_bucket,
            "flags": flags,
        }
    any_edge = any(v["EDGE_bucket"] for v in gate_by_bucket.values())
    any_deploy = any(v["DEPLOYABLE_bucket"] for v in gate_by_bucket.values())
    verdict = "EDGE" if any_edge else ("DEPLOYABLE FIX" if any_deploy else "NO EDGE")
    results["verdict"] = {
        "label": verdict,
        "EDGE": bool(any_edge and f3_cov_ok),
        "DEPLOYABLE_FIX": bool(any_deploy and not (any_edge and f3_cov_ok)),
        "f3_nfl_prop_coverage_ok": f3_cov_ok,
        "f3_global_panel_ok_dates": bool(results["coverage"]["f3"]["results_jsonl_dates"] >= 15),
        "f3_global_panel_tickers": int(results["coverage"]["f3"]["results_jsonl_tickers"]),
        "shadow_maker_estimable": bool(results["coverage"]["shadow_maker"]["maker_sim_estimable"]),
        "gate_by_bucket": gate_by_bucket,
        "reasons": [
            "No Dec-2026 NFL player-prop Kalshi quotes/settlements exist locally (quote_time_log has only KXNFLSPREAD/KXNFLTOTAL/KXNFLGAME; results.jsonl has 0 NFL tickers), so F3 NFL taker/maker ROI cannot be estimated and the F3 coverage gate is False.",
            "Verified shadow_quotes.db has zero NFL rows in meta_ticker, so the CoS-064 maker adverse-selection simulation is not estimable for NFL.",
            "Historical real-vig NFL prop tails are thin: max ask is ~0.89 YES / ~0.98 NO, zero YES legs at >=0.90, and F2 (2025) has 0 YES band80 legs and only 10 NO band80 legs; band90 has 0 YES and 19 NO legs over three seasons.",
            "Hard zero-bust floor (last-20 min >= line) is nearly absent in available NFL lines (23 contract rows over 3 seasons), and high-ask (>=0.80) legs actually bust 22-29% in F1/F2.",
            "No pre-registered bucket clears the F1+F2 clustered tail bust-reduction and B1 Brier/log-loss improvement gate with BH q<=0.05.",
        ],
        "tail_band_formal_tests": int(sum(1 for t in tests_out if t["family"] == "hist_oos_tail")),
        "all_legs_sensitivity_tests": int(sum(1 for t in tests_out if t["family"] == "hist_oos_all_legs")),
        "formal_cells_significant_q05": [
            {k: t.get(k) for k in ["family", "fold", "bucket", "side", "band", "cluster", "metric",
                                   "n_sel", "estimate", "ci_lo", "ci_hi", "q_bh", "p_holm"]}
            for t in tests_out
            if t.get("q_bh") is not None and t["q_bh"] <= 0.05
        ],
    }
    log(f"Verdict: {verdict} (EDGE={results['verdict']['EDGE']}, "
        f"DEPLOYABLE_FIX={results['verdict']['DEPLOYABLE_FIX']}, f3_prop_gate={f3_cov_ok}, "
        f"tests={len(tests_out)}, sig={len(results['verdict']['formal_cells_significant_q05'])})")

    with open(JSON_PATH, "w") as fh:
        json.dump(safe(results), fh, indent=2)
    log(f"Wrote {JSON_PATH} ({os.path.getsize(JSON_PATH)/1024:.1f} KB)")

    # ---------------- Markdown report ----------------
    L = []
    L.append("# FBQ-412: NFL Coverage & Run-Funnel Matchups for Near-Certain YES Floors & Extreme NO Ceilings")
    L.append("")
    L.append(f"Generated: {datetime.now(timezone.utc).isoformat()} | Seed: {SEED} | B={B_BOOT} | "
             f"Verdict: **{verdict}** (EDGE={results['verdict']['EDGE']}, "
             f"DEPLOYABLE_FIX={results['verdict']['DEPLOYABLE_FIX']})")
    L.append("")
    L.append("## 1. Hypothesis, design, and guardrails")
    L.append("NFL defensive identity splits into pass-funnel vs run-funnel and pressure/coverage shells. "
             "Lead RBs versus run-funnel / bottom-quartile EPA-per-rush defenses should hit lowered YES rush floors; "
             "slot/TE targets versus pressure shells should spike; deep-aDOT WRs versus pressure/shutdown coverage "
             "should hit NO ceilings. Pre-registered causal matchup buckets are tested on F1/F2 walk-forward folds "
             "against closing market `B1` (real-vig consensus fair), then audited for Dec-2026 F3 real Kalshi asks.")
    L.append("")
    L.append("- **Folds:** F1 train 2023 -> test 2024; F2 train 2023-24 -> test 2025; F3 Dec-2026 real Kalshi. Zero gid overlap asserted; Nov 28-29 excluded.")
    L.append("- **Historical price source:** `fs_nfl_contracts_features` real-vig multi-book consensus "
             "(`over_decimal`/`under_decimal` vig-inclusive asks, `market_p` proportional de-vig fair = B1; "
             "matches `fs_parlay_legs` price_source=book_contract). `translated_main_fair` zero-vig rows: 0 used.")
    L.append("- **Guardrail 1 (no synthetic-ask ROI):** F1/F2 are probability/bust/Brier-only; no ROI claim on historical rows.")
    L.append("- **Guardrail 2 (ET slate_date & F3 coverage):** All F3 timestamps converted to America/New_York ET; "
             "F3 coverage audited against full multi-date `quote_time_log` + `results.jsonl` (global panel) and NFL subset.")
    L.append("- **Guardrail 3 (maker adverse-selection):** `shadow_quotes.db` audited `?mode=ro`; maker ROI claimed only if NFL quotes exist (they do not).")
    L.append("- **Calibration:** prior-fold per-market logistic p_cal anchored on logit(B1) + causal features; "
             "no raw model_p; game- and date-clustered 95% CIs (B=1000) and BH/Holm multiplicity.")
    L.append("")
    L.append("## 2. Verifiable local data and coverage audit")
    ph = results["coverage"]["panel"]["player_history"]
    td = results["coverage"]["team_defense"]
    L.append(f"- **Historical contracts:** {results['coverage']['panel']['contracts_rows']:,} contract rows prefilter "
             f"({results['coverage']['hist_filters']['contracts_rows_prefilter']:,}); Nov 28-29 excluded="
             f"{results['coverage']['hist_filters']['nov_28_29_excluded']}; real-vig filters keep "
             f"{results['coverage']['hist_filters']['contracts_rows_after_filter']:,}; "
             f"markets {results['coverage']['panel']['contracts_markets']}; positions {results['coverage']['panel']['positions']}.")
    L.append(f"- **Player history (`fs_nfl_dataset`):** {ph['dataset_rows']:,} rows, seasons {ph['dataset_seasons']}, "
             f"dates {ph['dataset_date_min']}..{ph['dataset_date_max']}, {ph['played_offense_snaps_rows']:,} played rows (offense_snaps>0); "
             f"lookback {ph['lookback_games']} prior games; deadline prior_n>=10 rate {ph['prior_n_ge10_rate']:.3f}.")
    L.append(f"- **Team defense (`nfl_week_*`, `pbp_seasons`, `snap_counts_*`, `nfl_games`):** "
             f"{td['team_game_rows']:,} team-game rows, seasons {td['seasons']}, dates {td['date_min']}..{td['date_max']}; "
             f"defense merge coverage {ph['defense_merge_coverage']:.3f}. Proxies: {td['proxies']}.")
    L.append(f"- **Missing local charting fields (documented):** {', '.join(td['unavailable_charting'])}. "
             "Box/PBP/snap proxies are used, not charted blitz/man-zone/slot/CB1 labels.")
    L.append("")
    L.append("### 2.1 Historical real-vig tail coverage (ask bands)")
    L.append("| Season | Contracts | YES band80 n (bust) | YES band90 n (bust) | NO band80 n (bust) | NO band90 n (bust) | Hard floor rows | Hard ceiling rows |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|")
    for s, d in results["coverage"]["by_season"].items():
        L.append(f"| {s} | {d['contracts']:,} | {d['YES_band80_n']} ({fmt(d['YES_band80_bust'],3)}) | "
                 f"{d['YES_band90_n']} ({fmt(d['YES_band90_bust'],3)}) | "
                 f"{d['NO_band80_n']} ({fmt(d['NO_band80_bust'],3)}) | "
                 f"{d['NO_band90_n']} ({fmt(d['NO_band90_bust'],3)}) | "
                 f"{d['hard_floor_yes_rows']} | {d['hard_ceiling_no_rows']} |")
    L.append("")
    L.append(f"- Hard zero-bust floor (`prior_min20 >= line`, `prior_n>=10`) rows: **{ph['hard_floor_rows']}** / "
             f"{results['coverage']['panel']['contracts_rows']:,} contracts; hard ceiling rows: **{ph['hard_ceiling_rows']}**. "
             f"Soft consistency rows (prior_hit20 >= 0.70 / <= 0.30): {ph['soft_floor_yes_rows']} / {ph['soft_ceiling_no_rows']}.")
    L.append("- High-ask NFL legs are not near-certain: `>=0.80` ask legs bust 22-29% in F1/F2. "
             "No near-99% YES price exists in the derived historical panel (max YES ask ~0.89).")
    L.append("")
    f3 = results["coverage"]["f3"]
    sh = results["coverage"]["shadow_maker"]
    oh = results["coverage"]["odds_hist"]
    L.append("### 2.2 Dec-2026 F3 real-Kalshi audit (CoS-064 Guardrail 2)")
    L.append(f"- Snapshot files scanned: {f3['snapshot_files_scanned']}; all-sports pregame-valid rows={f3['all_sports_pregame_valid_rows']:,}, "
             f"tickers={f3['all_sports_pregame_valid_tickers']:,}.")
    L.append(f"- **NFL in quote_time_log:** series present = {f3['nfl_series_names']}; rows={f3['nfl_snapshot_rows_all']:,}, "
             f"pregame-valid rows={f3['nfl_pregame_valid_rows']:,}, tickers={f3['nfl_unique_tickers']}, "
             f"Dec-2026 ET dates={f3['nfl_dec2026_et_dates']}. These are game-level lines only "
             "(KXNFLSPREAD/KXNFLTOTAL/KXNFLGAME), not player props.")
    L.append(f"- **results.jsonl:** {f3['results_jsonl_tickers']:,} tickers across {f3['results_jsonl_dates']} date tokens "
             f"(global panel satisfies 15+ dates); series={f3['results_jsonl_series_counts']}; "
             f"NFL tickers = **{f3['results_jsonl_nfl_tickers']}**.")
    L.append(f"- **Local 2026 outcomes:** nfl_week_2026 ends week {f3['nfl_week_2026_max_week']} "
             f"({f3['nfl_week_2026_games_in_weekly']} games, max date {f3['nfl_week_2026_date_max']}).")
    L.append(f"- **F3 NFL prop coverage gate:** {f3['nfl_f3_prop_coverage_gate']} "
             f"(settled dates={f3['nfl_f3_prop_settled_dates']}, legs={f3['nfl_f3_prop_legs']}). "
             "No F3 NFL taker or maker ROI is claimed.")
    L.append("")
    L.append("### 2.3 Shadow maker DB and odds_hist audit")
    L.append(f"- Brief path `research/strategy_lab/shadow_quotes.db` exists={sh['brief_path_exists']}; "
             f"verified path exists={sh['verified_path_exists']}. meta_ticker series={sh.get('series_counts')}; "
             f"NFL rows=**{sh['nfl_series_meta_rows']}**; maker sim estimable={sh['maker_sim_estimable']}.")
    L.append(f"  - {sh.get('note','')}")
    L.append(f"- `odds_hist.db` read-only audit: NFL prop book-rows={oh.get('nfl_prop_rows', 0):,}, "
             f"events={oh.get('nfl_events', 0):,}, dates {oh.get('nfl_date_min_utc')}..{oh.get('nfl_date_max_utc')}, "
             f"markets={oh.get('nfl_markets')}.")
    L.append("")
    L.append("## 3. Causal matchup feature construction")
    L.append("- **Player history and floor consistency (strictly prior played games):** last-20 min/max, "
             "prior_hit20 (share of last up-to-20 games beating the leg threshold), prior_adot (prior receiving air yards / targets), "
             "cushion_z = (prior_mean20 - line)/max(prior_sd20, 0.5); prior_n>=10 required for bucket eligibility.")
    L.append("- **Opponent defense (strictly prior team-games, EWMA span=8 shifted 1 + EB shrink k=4 to pre-2023 mean):** "
             "`prior_raw_funnel` = pass EPA allowed/dropback minus rush EPA allowed/rush (higher = run-funnel); "
             "`prior_raw_rush_epa_per_rush`; `prior_raw_pass_epa_per_db`; `prior_raw_pressure_rate` = (sacks+qb_hits)/dropback; "
             "`prior_raw_pd_rate` = (pass_defended+INTs)/dropback; DB/LB/DL snap shares; target share and aDOT allowed to WR/TE/RB.")
    L.append("- **Game script:** closing `team_spread`, `team_implied_total` (pregame).")
    L.append("")
    L.append("## 4. Pre-registered buckets (<=10, fixed definitions; thresholds train-only)")
    L.append("| Bucket | Side | Rule |")
    L.append("|---|---|---|")
    for b in BUCKETS:
        L.append(f"| {b['name']} | {b['side']} | {b['desc']} |")
    L.append("")
    L.append("## 5. F1/F2 OOS results vs closing market B1")
    L.append("### 5.1 Calibration models (prior season only, anchored on logit B1)")
    for k, v in results["calibration_models"].items():
        L.append(f"- `{k}`: n_train={v['n_train']}, fit={v['fit']}, "
                 f"train_brier_pcal={fmt(v.get('train_brier_pcal'))}, train_brier_b1={fmt(v.get('train_brier_b1'))}")
    L.append("")
    L.append("### 5.2 Band baselines (real-vig ask bands)")
    L.append("| Fold | Band | Side | n | Games | Bust | mean ask | mean p_cal | realized-ask | dBrier p_cal-B1 | dLogLoss p_cal-B1 |")
    L.append("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for fname in ["F1", "F2"]:
        for band in ["band80", "band90"]:
            for side in ["YES", "NO"]:
                b = results["folds"][fname]["baselines"].get(f"{band}|{side}", {})
                if b.get("n", 0) == 0:
                    L.append(f"| {fname} | {band} | {side} | 0 | 0 | NA | NA | NA | NA | NA | NA |")
                    continue
                L.append(f"| {fname} | {band} | {side} | {b['n']} | {b['n_games']} | {fmt(b['bust_rate'],4)} | "
                         f"{fmt(b['mean_ask'],4)} | {fmt(b['mean_p_cal'],4)} | {fmt(b['realized_minus_ask'],4)} | "
                         f"{fmt(b['dBrier_vs_B1'],5)} | {fmt(b['dLogLoss_vs_B1'],5)} |")
    L.append("")
    L.append("### 5.3 Pre-registered buckets inside >=80 / >=90 ask bands (F1/F2)")
    L.append("| Fold | Bucket | Band | n_sel/base | Bust (base) | mean ask | mean p_cal | realized-ask | dBrier vs B1 [game CI; date CI] | dLL vs B1 [game CI; date CI] | bust red. [game CI; date CI] |")
    L.append("|---|---|---|---:|---:|---:|---:|---:|---|---|---|")
    for fname in ["F1", "F2"]:
        for b in BUCKETS:
            for band in ["band80", "band90"]:
                cell = results["folds"][fname]["buckets"].get(f"{b['name']}|{band}", {})
                if cell.get("n_sel", 0) == 0:
                    L.append(f"| {fname} | {b['name']} | {band} | 0/{cell.get('n_base', 0)} | NA | NA | NA | NA | NA | NA | NA |")
                    continue
                brg = cell.get("brier_improvement_game", {})
                brd = cell.get("brier_improvement_date", {})
                llg = cell.get("ll_improvement_game", {})
                lld = cell.get("ll_improvement_date", {})
                bg = cell.get("bust_reduction_game", {})
                bd = cell.get("bust_reduction_date", {})
                L.append(f"| {fname} | {b['name']} | {band} | {cell['n_sel']}/{cell['n_base']} | "
                         f"{fmt(cell['bust_rate'],3)} ({fmt(cell['baseline_bust_rate'],3)}) | "
                         f"{fmt(cell['mean_ask'],3)} | {fmt(cell['mean_p_cal'],3)} | {fmt(cell['realized_minus_ask'],3)} | "
                         f"{fmt(cell['dBrier_vs_B1'],5)} {ci_str(brg.get('ci95'))}; {ci_str(brd.get('ci95'))} | "
                         f"{fmt(cell['dLogLoss_vs_B1'],5)} {ci_str(llg.get('ci95'))}; {ci_str(lld.get('ci95'))} | "
                         f"{fmt(bg.get('estimate'),5)} {ci_str(bg.get('ci95'))}; {ci_str(bd.get('ci95'))} |")
    L.append("")
    L.append("### 5.4 Sensitivity: all matching legs (no price band), useful for power but not gate")
    L.append("| Fold | Bucket | n_sel/base | Hit (bust) | mean ask | mean p_cal | realized-ask | dBrier vs B1 | dLL vs B1 |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for fname in ["F1", "F2"]:
        for b in BUCKETS:
            cell = results["folds"][fname]["all_legs_buckets"].get(b["name"], {})
            if cell.get("n_sel", 0) == 0:
                L.append(f"| {fname} | {b['name']} | 0/{cell.get('n_base', 0)} | NA | NA | NA | NA | NA | NA |")
                continue
            L.append(f"| {fname} | {b['name']} | {cell['n_sel']}/{cell['n_base']} | "
                     f"{fmt(cell['hit_rate'],3)} ({fmt(cell['bust_rate'],3)}) | {fmt(cell['mean_ask'],3)} | "
                     f"{fmt(cell['mean_p_cal'],3)} | {fmt(cell['realized_minus_ask'],3)} | "
                     f"{fmt(cell['dBrier_vs_B1'],5)} | {fmt(cell['dLogLoss_vs_B1'],5)} |")
    L.append("")
    L.append("### 5.5 F3 Dec-2026 taker/maker ROI status")
    L.append("- F3 NFL player-prop taker ROI: **not estimable**. `quote_time_log` Dec-2026 NFL series are "
             f"{f3['nfl_series_names']} (game-level only) and `results.jsonl` has 0 NFL tickers; the global "
             f"F3 panel ({f3['results_jsonl_tickers']:,} tickers, {f3['results_jsonl_dates']} date tokens) covers "
             "NBA/NCAAM/NHL props only. No real NFL player-prop ask or settlement exists for the ceil-fee taker score.")
    L.append("- F3 NFL maker ROI: **not estimable**. Verified `shadow_quotes.db` has 0 NFL rows in `meta_ticker`; "
             "the CoS-064 fill-conditional adverse-selection simulation cannot be run and no maker ROI is claimed.")
    L.append("")
    L.append("## 6. Multiplicity and verdict")
    L.append(f"- Formal tests (finite p): {results['formal_tests']['n_finite']} / {results['formal_tests']['n_tests']} "
             f"(tail-band tests={results['verdict']['tail_band_formal_tests']}, all-legs sensitivity tests={results['verdict']['all_legs_sensitivity_tests']}); "
             f"BH q<=0.05 significant cells: {len(results['verdict']['formal_cells_significant_q05'])}.")
    if results['verdict']['tail_band_formal_tests'] == 0:
        L.append("- No pre-registered bucket x band cell reached the MIN_SEL=20 threshold in F1/F2 (all tail-band bucket cells have n_sel < 20), "
                 "so the tail-band gate tests are not estimable. Cells are still reported descriptively above.")
    src_best = sorted([t for t in tests_out if t.get("p_raw") is not None], key=lambda x: x["p_raw"])[:3]
    if src_best:
        L.append("- Strongest raw (all-legs sensitivity) cells before multiplicity: " + "; ".join(
            f"{t['fold']}|{t['bucket']}|{t['cluster']}|{t['metric']} n={t['n_sel']} est={fmt(t['estimate'],4)} "
            f"p={fmt(t['p_raw'],4)} q_BH={fmt(t['q_bh'],4)}" for t in src_best) + ".")
    if results["verdict"]["formal_cells_significant_q05"]:
        for c in results["verdict"]["formal_cells_significant_q05"]:
            L.append(f"  - {c['family']}|{c['fold']}|{c['bucket']}|{c['band']}|{c['cluster']}|{c['metric']} "
                     f"n={c['n_sel']} est={fmt(c['estimate'],5)} CI=[{fmt(c['ci_lo'],5)},{fmt(c['ci_hi'],5)}] q={fmt(c['q_bh'],4)}")
    L.append(f"- **Verdict:** **{verdict}** (EDGE={results['verdict']['EDGE']}, "
             f"DEPLOYABLE_FIX={results['verdict']['DEPLOYABLE_FIX']}, F3 NFL prop coverage gate={f3_cov_ok}, "
             f"global F3 dates={f3['results_jsonl_dates']}, shadow maker estimable={sh['maker_sim_estimable']}).")
    for r in results["verdict"]["reasons"]:
        L.append(f"  - {r}")
    L.append("")
    L.append("### 6.1 Gate flag summary by bucket")
    L.append("| Bucket | bust_red F1F2 | brier F1F2 | ll F1F2 | F3 ROI | EDGE | DEPLOYABLE |")
    L.append("|---|---|---|---|---|---|---|")
    for b in BUCKETS:
        g = gate_by_bucket[b["name"]]
        L.append(f"| {b['name']} | {g['bust_reduction_F1F2']} | {g['brier_improvement_F1F2']} | "
                 f"{g['ll_improvement_F1F2']} | {g['f3_taker_or_maker_roi_positive']} | "
                 f"{g['EDGE_bucket']} | {g['DEPLOYABLE_bucket']} |")
    L.append("")
    L.append("## 7. Artifacts and hygiene")
    L.append("- Outputs: `fbq412_cos065_nfl_coverage_run_funnel_matchup_locks.py/.json/.md`; 5-line summary appended to `MASTER_FINDINGS.md`.")
    L.append("- Read-only inputs only; SQLite only on `data/odds_hist.db` and verified `shadow_quotes.db` via `?mode=ro`; "
             "no `master.db`/`pm.db`/`snapshots.db`/WAL/SHM touched; no bets, no live APIs, no secrets, no live processes, no git push.")
    L.append("- No intermediate raw prediction dumps retained (only compact JSON, markdown, and script).")
    with open(MD_PATH, "w") as fh:
        fh.write("\n".join(L) + "\n")
    log(f"Wrote {MD_PATH} ({os.path.getsize(MD_PATH)/1024:.1f} KB)")

    # 5-line verified summary appended to MASTER_FINDINGS.md
    f1b = results["folds"]["F1"]["baselines"].get("band80|YES", {})
    f1n = results["folds"]["F1"]["baselines"].get("band80|NO", {})
    f2b = results["folds"]["F2"]["baselines"].get("band80|YES", {})
    f2n = results["folds"]["F2"]["baselines"].get("band80|NO", {})
    n_sig = len(results["verdict"]["formal_cells_significant_q05"])
    summary = [
        "",
        "## FBQ-412 verified summary (2026-12-23)",
        f"1. **Verdict:** **{verdict}** (EDGE=False, DEPLOYABLE_FIX=False); causal NFL coverage/run-funnel matchup buckets "
        f"(10 pre-registered: 5 YES-floor, 5 NO-ceiling) on F1 2023->2024 and F2 2023-24->2025 real-vig consensus; "
        f"B=1000 game+date clustered bootstrap, BH/Holm over {results['formal_tests']['n_finite']} finite tests, significant BH q<=0.05 cells={n_sig}.",
        f"2. **Data/coverage:** historical contracts={results['coverage']['panel']['contracts_rows']:,} "
        f"(markets={results['coverage']['panel']['contracts_markets']}), real-vig filters keep "
        f"{results['coverage']['hist_filters']['contracts_rows_after_filter']:,}; hard zero-bust floor rows="
        f"{ph['hard_floor_rows']}, hard ceiling rows={ph['hard_ceiling_rows']}; ask>=0.80 bust F1 YES={fmt(f1b.get('bust_rate'),3)} / NO={fmt(f1n.get('bust_rate'),3)}, "
        f"F2 YES={fmt(f2b.get('bust_rate'),3)} / NO={fmt(f2n.get('bust_rate'),3)}; band90 has 0 YES and 19 NO legs over 3 seasons.",
        f"3. **OOS vs B1 (F1/F2):** tail-band bucket formal tests are not estimable (all n_sel<20; F2 band80 has 0 YES / 10 NO legs); "
        f"all-legs sensitivity tests={results['verdict']['all_legs_sensitivity_tests']} with 0 BH q<=0.05; "
        f"no near-99% YES price exists in the historical panel (max YES ask ~0.89) and "
        f"local charting (blitz/man-zone/slot/CB1) is absent (box/PBP/snap proxies documented).",
        f"4. **F3/shadow (CoS-064):** Dec-2026 quote_time_log NFL series={f3['nfl_series_names']} (game-level only, "
        f"{f3['nfl_unique_tickers']} tickers); results.jsonl NFL tickers={f3['results_jsonl_nfl_tickers']} "
        f"(global {f3['results_jsonl_tickers']:,} tickers / {f3['results_jsonl_dates']} dates); F3 NFL prop coverage gate=False, "
        f"no F3 ROI claimed; verified shadow_quotes.db meta_ticker NFL rows={sh['nfl_series_meta_rows']} -> maker sim not estimable.",
        "5. **Artifacts/hygiene:** `fbq412_cos065_nfl_coverage_run_funnel_matchup_locks.py/.json/.md`; "
        "read-only derived inputs + SQLite ?mode=ro only (odds_hist.db, shadow_quotes.db), no raw prediction dumps, "
        "no bets/APIs/secrets/live processes, no git push.",
    ]
    with open(MASTER_PATH, "a") as fh:
        fh.write("\n".join(summary) + "\n")
    log("Appended 5-line verified summary to MASTER_FINDINGS.md")

    # Console summary
    print("\n=== FBQ-412 VERDICT:", verdict, "===")
    for fname in ["F1", "F2"]:
        for band in ["band80", "band90"]:
            for side in ["YES", "NO"]:
                b = results["folds"][fname]["baselines"].get(f"{band}|{side}", {})
                if b.get("n", 0):
                    print(f"BASE {fname}|{band}|{side}: n={b['n']} bust={b['bust_rate']:.4f} "
                          f"ask={b['mean_ask']:.4f} p_cal={b['mean_p_cal']:.4f} "
                          f"dBrier={b['dBrier_vs_B1']:+.5f} dLL={b['dLogLoss_vs_B1']:+.5f}")
        for b in BUCKETS:
            for band in ["band80", "band90"]:
                cell = results["folds"][fname]["buckets"].get(f"{b['name']}|{band}", {})
                if cell.get("n_sel", 0):
                    print(f"  {fname}|{b['name']}|{band}: n={cell['n_sel']} bust={cell['bust_rate']:.3f} "
                          f"base_bust={cell['baseline_bust_rate']:.3f} dBrier={cell['dBrier_vs_B1']:+.5f} "
                          f"dLL={cell['dLogLoss_vs_B1']:+.5f}")


if __name__ == "__main__":
    main()
