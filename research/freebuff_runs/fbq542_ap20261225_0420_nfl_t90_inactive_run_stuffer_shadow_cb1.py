#!/usr/bin/env python3
"""FBQ-542: AP-2026-12-25-0420 NFL T-90 Game-Day Inactive Shock —
Opponent Run-Stuffer (NT/DT/MLB) & Shadow-CB1 Scratches -> RB1 Rush-Yds,
Goal-Line ATTD & WR1 Rec-Yds YES (35-70c).

Research only. Zero live wiring, zero bets/orders/APIs/secrets, zero SQLite opened.
Reads only existing derived parquet/csv/jsonl under the project:
  - research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet
  - data/raw/nfl_week_2020..2026.csv, data/raw/nfl_v2/snap_counts_2020..2026.csv,
    data/raw/nfl_games.csv, data/raw/nfl_v4/roster_weekly_2026.csv
  - research/nfl_specialist/ns9_cos028/raw/play_by_play_2023..2026.csv.gz,
    pbp_participation_2023..2025.parquet
  - research/model_continuous/quote_time_log/log/*.parquet (read via DuckDB)
  - research/forward_tracker/results.jsonl
  - research/freebuff_runs/fbq404_work/shadow_sim.parquet via maker_fill_simulator.py
Writes only inside research/freebuff_runs/.

CoS-064 guardrails:
  1. No synthetic-ask / translated_main_fair rows. Historical B1 = real-vig
     consensus_main `market_p` from the clean parquet; historical ask = real-vig
     `1/over_decimal`. F3 uses real Kalshi yes_ask, spread<=0.05, exact ceil
     taker fee, ET slate date, DNP excluded.
  2. ET slate_date joins + full Dec-2026 quote_time_log/results.jsonl audit
     (15+ ET dates, 23k+ legs); Nov 28-29 2026 excluded.
  3. Any maker claim must run maker_fill_simulator.py on shadow_sim.parquet;
     shadow_sim has 0 NFL rows, so no maker claim is made.
"""
from __future__ import annotations

import glob
import json
import os
import re
import subprocess
import sys
import time
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.stats import gamma as gamma_dist
from sklearn.linear_model import LogisticRegression

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
CLEAN = os.path.join(ROOT, "research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet")
PBP_RAW = os.path.join(ROOT, "research/nfl_specialist/ns9_cos028/raw")
OUT_JSON = os.path.join(HERE, "fbq542_ap20261225_0420_nfl_t90_inactive_run_stuffer_shadow_cb1.json")
OUT_MD = os.path.join(HERE, "fbq542_ap20261225_0420_nfl_t90_inactive_run_stuffer_shadow_cb1.md")
MASTER = os.path.join(HERE, "MASTER_FINDINGS.md")
TMP_PREDS = os.path.join(HERE, "_fbq542_tmp_preds.parquet")
T0 = time.time()
LOG = []


def log(msg):
    m = f"[{time.time()-T0:6.1f}s] {msg}"
    print(m, flush=True)
    LOG.append(m)


# No-overwrite guard: target reports must not be git-tracked.
for target in (OUT_JSON, OUT_MD):
    if os.path.exists(target):
        r = subprocess.run(["git", "ls-files", "--error-unmatch", target],
                           cwd=ROOT, capture_output=True, text=True)
        if r.returncode == 0:
            raise SystemExit(f"NO-OVERWRITE GUARD: {target} is git-tracked; stop.")

ALIAS = {"JAC": "JAX", "WSH": "WAS", "ARZ": "ARI", "LAR": "LA"}
ET = ZoneInfo("America/New_York")
BAD_MMDD = {"11-28", "11-29"}
B_BOOT = 2000
SEED = 5422026


def tns(s):
    return ALIAS.get(s, s) if isinstance(s, str) else s


def as_num(x):
    return pd.to_numeric(x, errors="coerce")


def norm_name(s):
    return re.sub(r"[^a-z]", "", str(s).lower())


def ceil_fee_1c(ask):
    a = np.clip(np.asarray(ask, float), 0.0, 1.0)
    return np.ceil(0.07 * a * (1.0 - a) * 100.0 - 1e-9) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-4, 1.0 - 1e-4)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    z = np.clip(np.asarray(z, float), -30.0, 30.0)
    return 1.0 / (1.0 + np.exp(-z))


def brier(p, y):
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2))


def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))


def bh_adjust(pvals):
    p = np.asarray(pvals, float)
    m = len(p)
    if m == 0:
        return np.array([])
    order = np.argsort(p)
    q = p[order] * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    out = np.empty(m)
    out[order] = np.minimum(q, 1.0)
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, float)
    m = len(p)
    if m == 0:
        return np.array([])
    order = np.argsort(p)
    q = p[order] * (m - np.arange(m))
    q = np.maximum.accumulate(q)
    out = np.empty(m)
    out[order] = np.minimum(q, 1.0)
    return out


def boot_mean_delta(delta_rows, clusters, B=B_BOOT, seed=SEED):
    d = np.asarray(delta_rows, float)
    point = float(np.mean(d)) if len(d) else None
    if len(d) == 0:
        return point, [None, None], 1.0
    codes, uniq = pd.factorize(pd.Series(list(clusters)).astype(str), sort=False)
    C = len(uniq)
    csum = np.bincount(codes, weights=d, minlength=C)
    ccnt = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    num = csum[idx].sum(axis=1)
    den = ccnt[idx].sum(axis=1)
    draws = num / np.where(den > 0, den, np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) == 0:
        return point, [None, None], 1.0
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p_le0 = float((np.sum(draws <= 0) + 1) / (len(draws) + 1))
    return point, [float(lo), float(hi)], p_le0


def boot_ratio(num_rows, den_rows, clusters, B=B_BOOT, seed=SEED):
    num = np.asarray(num_rows, float)
    den = np.asarray(den_rows, float)
    ok = np.isfinite(num) & np.isfinite(den) & (den > 0)
    num, den, clusters = num[ok], den[ok], np.asarray(clusters)[ok]
    if len(num) == 0 or den.sum() <= 0:
        return None, [None, None], 1.0
    point = float(num.sum() / den.sum())
    codes, uniq = pd.factorize(pd.Series(list(clusters)).astype(str), sort=False)
    C = len(uniq)
    nsum = np.bincount(codes, weights=num, minlength=C)
    dsum = np.bincount(codes, weights=den, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    nd = dsum[idx].sum(axis=1)
    draws = nsum[idx].sum(axis=1) / np.where(nd > 0, nd, np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) == 0:
        return point, [None, None], 1.0
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p_le0 = float((np.sum(draws <= 0) + 1) / (len(draws) + 1))
    return point, [float(lo), float(hi)], p_le0


# ---------------------------------------------------------------------------
# 1. Load weekly stats (2020-2026), build causal RB1/WR1 & goal-line RB flags
# ---------------------------------------------------------------------------
WCOLS = ["game_id", "season", "week", "season_type", "player_id", "player_display_name",
         "position", "team", "carries", "targets", "rushing_yards", "receiving_yards",
         "receptions", "rushing_tds", "receiving_tds", "receiving_air_yards",
         "target_share", "air_yards_share", "wopr", "attempts", "passing_yards",
         "def_tackles_solo", "def_tackles_for_loss", "def_sacks", "def_interceptions",
         "def_pass_defended"]
wf = []
for y in range(2020, 2027):
    p = os.path.join(ROOT, f"data/raw/nfl_week_{y}.csv")
    if not os.path.exists(p):
        continue
    hdr = pd.read_csv(p, nrows=0).columns.tolist()
    use = [c for c in WCOLS if c in hdr]
    d = pd.read_csv(p, low_memory=False, usecols=use)
    d["season"] = y
    wf.append(d)
wk = pd.concat(wf, ignore_index=True)
wk = wk[wk["season_type"].astype(str) == "REG"].copy()
for c in ["carries", "targets", "rushing_yards", "receiving_yards", "receptions",
          "rushing_tds", "receiving_tds", "receiving_air_yards", "attempts", "passing_yards"]:
    wk[c] = as_num(wk[c]).fillna(0.0)
wk["gid"] = wk["game_id"].astype(str)
wk["pid"] = wk["player_id"].astype(str)
wk["team"] = wk["team"].map(tns)
wk["nn"] = wk["player_display_name"].map(norm_name)
wk["wpos"] = wk["position"].astype(str).str.upper()
wk["rushing_tds"] = as_num(wk["rushing_tds"]).fillna(0.0)
wk["receiving_tds"] = as_num(wk["receiving_tds"]).fillna(0.0)
wk = wk.sort_values(["season", "week", "gid", "team", "pid"]).reset_index(drop=True)
gpid = wk.groupby("pid", sort=False)
for c, span in [("carries", 4), ("targets", 4), ("rushing_yards", 4),
                ("receiving_yards", 4), ("receptions", 4)]:
    wk[f"prior_{c}_ma{span}"] = gpid[c].transform(
        lambda s: s.shift(1).rolling(span, min_periods=1).mean())
wk["prior_games"] = gpid.cumcount().astype(float)
wk["prior_td_rate_ewm10"] = gpid["rushing_tds"].transform(
    lambda s: s.shift(1).rolling(10, min_periods=1).mean()) + \
    gpid["receiving_tds"].transform(lambda s: s.shift(1).rolling(10, min_periods=1).mean())

# Player-level position map (for snap-count role classification)
pos_map = wk[wk["position"].notna()].groupby("nn")["wpos"].agg(
    lambda s: s.mode().iloc[0] if len(s.mode()) else "")
pos_game_map = wk.dropna(subset=["position"]).drop_duplicates(["gid", "team", "nn"]).set_index(
    ["gid", "team", "nn"])["wpos"].to_dict()
log(f"weekly rows={len(wk)} seasons={sorted(wk['season'].unique().tolist())}")


def pick_role(df, poslist, value_col, min_val=0.0):
    sub = df[df["wpos"].isin(poslist)].copy()
    sub[value_col] = as_num(sub[value_col]).fillna(0.0)
    sub = sub[sub[value_col] >= min_val]
    if len(sub) == 0:
        return pd.DataFrame(columns=["gid", "team", "role_pid", "role_prior"])
    idx = sub.groupby(["gid", "team"])[value_col].idxmax()
    out = sub.loc[idx, ["gid", "team", "pid", value_col]].rename(
        columns={"pid": "role_pid", value_col: "role_prior"})
    return out


rb1_role = pick_role(wk, {"RB", "FB"}, "prior_carries_ma4", min_val=1.0).rename(
    columns={"role_pid": "rb1_pid", "role_prior": "rb1_prior_carries"})
wr1_role = pick_role(wk, {"WR"}, "prior_targets_ma4", min_val=1.0).rename(
    columns={"role_pid": "wr1_pid", "role_prior": "wr1_prior_targets"})
_gwk = wk[["gid", "season", "week"]].drop_duplicates("gid")
rb1_role = rb1_role.merge(_gwk, on="gid", how="left")
wr1_role = wr1_role.merge(_gwk, on="gid", how="left")
rb1_role_last = rb1_role.sort_values(["season", "week", "gid"]).groupby("team").last()
wr1_role_last = wr1_role.sort_values(["season", "week", "gid"]).groupby("team").last()
log(f"RB1 team-games={len(rb1_role)} WR1 team-games={len(wr1_role)}")

# ---------------------------------------------------------------------------
# 2. PBP 2023-2026: team defensive prior metrics + inside-5 carries
# ---------------------------------------------------------------------------
pbp_cols = ["game_id", "season", "week", "season_type", "posteam", "defteam",
            "play_type", "rush_attempt", "pass_attempt", "qb_dropback", "epa",
            "yardline_100", "pass_location", "air_yards", "complete_pass", "sack",
            "touchdown", "pass_touchdown", "rush_touchdown", "rushing_yards",
            "passing_yards", "rusher_player_id", "receiver_player_id", "tackled_for_loss"]
pfs = []
for y in range(2023, 2027):
    p = os.path.join(PBP_RAW, f"play_by_play_{y}.csv.gz")
    if os.path.exists(p):
        hdr = None
        d = pd.read_csv(p, low_memory=False, usecols=lambda c: c in pbp_cols)
        if "season" not in d.columns:
            d["season"] = y
        pfs.append(d)
pbp = pd.concat(pfs, ignore_index=True)
pbp = pbp[pbp["season_type"].astype(str) == "REG"].copy()
pbp["gid"] = pbp["game_id"].astype(str)
pbp["defteam"] = pbp["defteam"].map(tns)
pbp["posteam"] = pbp["posteam"].map(tns)
for c in ["epa", "yardline_100", "air_yards", "rushing_yards", "passing_yards"]:
    pbp[c] = as_num(pbp[c])
pbp["rush_attempt"] = as_num(pbp["rush_attempt"]).fillna(0)
pbp["pass_attempt"] = as_num(pbp["pass_attempt"]).fillna(0)
pbp["qb_dropback"] = as_num(pbp["qb_dropback"]).fillna(0)
pbp["sack"] = as_num(pbp["sack"]).fillna(0)
pbp["touchdown"] = as_num(pbp["touchdown"]).fillna(0)
pbp["tackled_for_loss"] = as_num(pbp["tackled_for_loss"]).fillna(0)

rush = pbp[pbp["rush_attempt"] == 1].copy()
rush["rush_succ"] = (rush["epa"] > 0).astype(float)
rush["rush_expl"] = (as_num(rush["rushing_yards"]).fillna(0) >= 10).astype(float)
rush["is_tfl"] = (rush["tackled_for_loss"] == 1).astype(float)
dgr = rush.groupby(["gid", "season", "week", "defteam"], as_index=False).agg(
    rush_n=("epa", "size"), rush_epa=("epa", "sum"), rush_succ=("rush_succ", "sum"),
    rush_expl=("rush_expl", "sum"), rush_tfl=("is_tfl", "sum"))
dgr["rush_epa_pa"] = dgr["rush_epa"] / dgr["rush_n"].replace(0, np.nan)
dgr["rush_succ_rate"] = dgr["rush_succ"] / dgr["rush_n"].replace(0, np.nan)
dgr["rush_expl_rate"] = dgr["rush_expl"] / dgr["rush_n"].replace(0, np.nan)
dgr["rush_tfl_rate"] = dgr["rush_tfl"] / dgr["rush_n"].replace(0, np.nan)

pas = pbp[pbp["qb_dropback"] == 1].copy()
pas["pass_succ"] = (pas["epa"] > 0).astype(float)
pas["deep_att"] = ((pas["pass_attempt"] == 1) & (as_num(pas["air_yards"]).fillna(0) >= 15)).astype(float)
dgp = pas.groupby(["gid", "season", "week", "defteam"], as_index=False).agg(
    pass_n=("epa", "size"), pass_epa=("epa", "sum"), pass_succ=("pass_succ", "sum"),
    pass_deep=("deep_att", "sum"))
dgp["pass_epa_pd"] = dgp["pass_epa"] / dgp["pass_n"].replace(0, np.nan)
dgp["pass_succ_rate"] = dgp["pass_succ"] / dgp["pass_n"].replace(0, np.nan)
dgp["pass_deep_rate"] = dgp["pass_deep"] / dgp["pass_n"].replace(0, np.nan)
dgt = dgr.merge(dgp, on=["gid", "season", "week", "defteam"], how="outer")
dgt = dgt.sort_values(["season", "week", "gid", "defteam"]).reset_index(drop=True)
for c in ["rush_epa_pa", "rush_succ_rate", "rush_expl_rate", "rush_tfl_rate",
          "pass_epa_pd", "pass_succ_rate", "pass_deep_rate"]:
    dgt["opp_" + c + "_prior"] = dgt.groupby("defteam")[c].transform(
        lambda s: s.shift(1).ewm(span=8, min_periods=2, adjust=False).mean())
PRIOR_TEAM_COLS = ["opp_rush_epa_pa_prior", "opp_rush_succ_rate_prior",
                   "opp_rush_expl_rate_prior", "opp_rush_tfl_rate_prior",
                   "opp_pass_epa_pd_prior", "opp_pass_succ_rate_prior",
                   "opp_pass_deep_rate_prior"]
log(f"PBP rows={len(pbp)} team-def-games={len(dgt)}")

# inside-5 carries per rusher-game (for goal-line RB identification)
rz = rush[rush["yardline_100"] <= 5].copy()
rz["pid"] = rz["rusher_player_id"].astype(str)
in5 = rz.groupby(["gid", "pid"], as_index=False).size().rename(columns={"size": "inside5_carries"})
# inside-20 carries too
rz20 = rush[rush["yardline_100"] <= 20].copy()
rz20["pid"] = rz20["rusher_player_id"].astype(str)
in20 = rz20.groupby(["gid", "pid"], as_index=False).size().rename(columns={"size": "rz_carries_g"})
in5 = in5.merge(in20, on=["gid", "pid"], how="outer")
wk = wk.merge(in5, left_on=["gid", "pid"], right_on=["gid", "pid"], how="left")
wk["inside5_carries"] = as_num(wk["inside5_carries"]).fillna(0.0)
wk["rz_carries_g"] = as_num(wk["rz_carries_g"]).fillna(0.0)
wk = wk.sort_values(["season", "week", "gid", "team", "pid"]).reset_index(drop=True)
wk["prior_inside5_ewm6"] = wk.groupby("pid")["inside5_carries"].transform(
    lambda s: s.shift(1).ewm(span=6, min_periods=1, adjust=False).mean())
wk["prior_rz_carries_ewm6"] = wk.groupby("pid")["rz_carries_g"].transform(
    lambda s: s.shift(1).ewm(span=6, min_periods=1, adjust=False).mean())
# Goal-line RB = team RB/FB with highest prior inside-5 carry rate
gl_role = pick_role(wk, {"RB", "FB"}, "prior_inside5_ewm6", min_val=0.15).rename(
    columns={"role_pid": "gl_pid", "role_prior": "gl_prior_in5"})
log(f"goal-line RB team-games={len(gl_role)}")

# ---------------------------------------------------------------------------
# 3. Defensive T-90 inactive / scratch shock from snap counts 2020-2026
# ---------------------------------------------------------------------------
snap_frames = []
for y in range(2020, 2027):
    p = os.path.join(ROOT, f"data/raw/nfl_v2/snap_counts_{y}.csv")
    if not os.path.exists(p):
        continue
    hdr = pd.read_csv(p, nrows=0).columns.tolist()
    use = [c for c in ["game_id", "season", "week", "game_type", "player", "pfr_player_id",
                       "position", "team", "opponent", "offense_snaps", "offense_pct",
                       "defense_snaps", "defense_pct"] if c in hdr]
    s = pd.read_csv(p, usecols=use, low_memory=False)
    s["season"] = y
    snap_frames.append(s)
snap = pd.concat(snap_frames, ignore_index=True)
snap = snap[snap["game_type"].astype(str) == "REG"].copy()
snap["gid"] = snap["game_id"].astype(str)
snap["team"] = snap["team"].map(tns)
snap["opponent"] = snap["opponent"].map(tns)
snap["defense_snaps"] = as_num(snap["defense_snaps"]).fillna(0.0)
snap["defense_pct"] = as_num(snap["defense_pct"]).fillna(0.0)
snap["nn"] = snap["player"].map(norm_name)
snap["snap_pos"] = snap["position"].astype(str).str.upper()
snap = snap.sort_values(["season", "week", "gid", "team", "nn"]).reset_index(drop=True)


def resolve_pos(row_gid, row_team, row_nn, snap_pos):
    wp = pos_game_map.get((row_gid, row_team, row_nn))
    if not wp:
        wp = pos_map.get(row_nn, "")
    if wp:
        return wp
    sp = str(snap_pos).upper()
    return sp


snap["role_pos"] = [
    resolve_pos(g, t, n, p)
    for g, t, n, p in zip(snap["gid"], snap["team"], snap["nn"], snap["snap_pos"])
]
RUN_STUFF = {"NT", "DT", "MLB", "ILB"}
CB_POS = {"CB"}
DEF_POS = {"NT", "DT", "DE", "MLB", "ILB", "OLB", "LB", "DL", "CB", "DB", "FS", "SS", "S", "SAF"}

# Team-game chronological list from snap counts (which games exist)
team_games = snap.groupby(["gid", "season", "week", "team", "opponent"], as_index=False).size()[
    ["gid", "season", "week", "team", "opponent"]]
team_games = team_games.sort_values(["season", "week", "gid", "team"]).reset_index(drop=True)
tg_by_team = {t: g.reset_index(drop=True) for t, g in team_games.groupby("team")}
snap_idx = {k: g for k, g in snap.groupby(["gid", "team"], sort=False)}

shock_rows = []
team_game_seq = {}
for team, tg in tg_by_team.items():
    # state per player: last team-game index, recent defense_pct list (last 4), role_pos
    state = {}
    for gi, row in tg.iterrows():
        gid = row["gid"]
        gdf = snap_idx.get((gid, team))
        if gdf is None:
            continue
        present = set(gdf.loc[gdf["defense_snaps"] > 0, "nn"].tolist())
        # role_pos current game for present players (for updating state)
        cur_pos = dict(zip(gdf["nn"], gdf["role_pos"]))
        cur_pct = dict(zip(gdf["nn"], gdf["defense_pct"]))
        # expected starters: played in last 3 team games and prior mean pct >= 0.45
        expected = []
        for pnn, st in state.items():
            if gi - st["last_gi"] <= 3 and st["mean_pct"] >= 0.45:
                expected.append((pnn, st["mean_pct"], st["last_pos"]))
        exp_total_wt = sum(x[1] for x in expected)
        exp_present = set(x[0] for x in expected) & present
        absent = [x for x in expected if x[0] not in present]
        rs_expected = [x for x in expected if x[2] in RUN_STUFF]
        rs_absent = [x for x in absent if x[2] in RUN_STUFF]
        rs_exp_wt = sum(x[1] for x in rs_expected)
        rs_abs_wt = sum(x[1] for x in rs_absent)
        cb_expected = sorted([x for x in expected if x[2] in CB_POS],
                             key=lambda x: -x[1])
        cb1_out, cb1_wt, cb1_prior = 0.0, 0.0, np.nan
        if cb_expected:
            cb1 = cb_expected[0]
            cb1_prior = cb1[1]
            if cb1[0] not in present:
                cb1_out = 1.0
                cb1_wt = cb1[1]
        cb_top2 = cb_expected[:2]
        cb2_exp_wt = sum(x[1] for x in cb_top2)
        cb2_abs_wt = sum(x[1] for x in cb_top2 if x[0] not in present)
        cb2_share = cb2_abs_wt / cb2_exp_wt if cb2_exp_wt > 0 else 0.0
        shock_rows.append({
            "gid": gid, "season": int(row["season"]), "week": int(row["week"]),
            "def_team": team, "def_opp": row["opponent"],
            "opp_rs_expected_cnt": float(len(rs_expected)),
            "opp_rs_scratch_cnt": float(len(rs_absent)),
            "opp_rs_scratch_wt": float(rs_abs_wt),
            "opp_rs_scratch_share": float(rs_abs_wt / rs_exp_wt) if rs_exp_wt > 0 else 0.0,
            "opp_rs_scratch_elite": float(any(x[1] >= 0.70 for x in rs_absent)),
            "opp_cb1_scratch": cb1_out,
            "opp_cb1_scratch_wt": float(cb1_wt),
            "opp_cb1_prior_pct": float(cb1_prior) if np.isfinite(cb1_prior) else np.nan,
            "opp_cb2_scratch_share": float(cb2_share),
            "opp_def_scratch_share": float(sum(x[1] for x in absent) / exp_total_wt) if exp_total_wt > 0 else 0.0,
            "opp_exp_starter_cnt": float(len(expected)),
        })
        # update state with current game players (any who took a snap)
        for pnn, pct in cur_pct.items():
            st = state.get(pnn)
            if st is None:
                st = {"last_gi": gi, "pcts": [], "mean_pct": 0.0, "last_pos": cur_pos.get(pnn, "")}
                state[pnn] = st
            st["last_gi"] = gi
            st["pcts"].append(float(pct))
            if len(st["pcts"]) > 4:
                st["pcts"].pop(0)
            st["mean_pct"] = float(np.mean(st["pcts"]))
            st["last_pos"] = cur_pos.get(pnn, st["last_pos"])
shock = pd.DataFrame(shock_rows)
shock["shock_known"] = 1.0
log(f"defense shock team-games={len(shock)} "
    f"rs_scratch_mean={shock['opp_rs_scratch_share'].mean():.4f} "
    f"cb1_scratch_rate={shock['opp_cb1_scratch'].mean():.4f}")

# Add scheduled team-games missing from snap counts (e.g. 2026 week 16 not yet played)
# so prior-only defensive features still attach; shock features stay 0/unknown.
gm_sched = pd.read_csv(os.path.join(ROOT, "data/raw/nfl_games.csv"), low_memory=False)
gm_sched = gm_sched[(gm_sched["game_type"].astype(str) == "REG") &
                    (gm_sched["season"].between(2020, 2026))].copy()
gm_sched["gid"] = gm_sched["game_id"].astype(str)
gm_sched["home_team"] = gm_sched["home_team"].map(tns)
gm_sched["away_team"] = gm_sched["away_team"].map(tns)
have_tg = set(zip(shock["gid"].astype(str), shock["def_team"].astype(str)))
add_rows = []
for row in gm_sched.itertuples(index=False):
    for dt_, ot_ in ((row.home_team, row.away_team), (row.away_team, row.home_team)):
        if (str(row.gid), str(dt_)) not in have_tg:
            add_rows.append({"gid": str(row.gid), "season": int(row.season),
                             "week": int(row.week), "def_team": dt_, "def_opp": ot_,
                             "opp_rs_expected_cnt": np.nan, "opp_rs_scratch_cnt": 0.0,
                             "opp_rs_scratch_wt": 0.0, "opp_rs_scratch_share": 0.0,
                             "opp_rs_scratch_elite": 0.0, "opp_cb1_scratch": 0.0,
                             "opp_cb1_scratch_wt": 0.0, "opp_cb1_prior_pct": np.nan,
                             "opp_cb2_scratch_share": 0.0, "opp_def_scratch_share": 0.0,
                             "opp_exp_starter_cnt": np.nan, "shock_known": 0.0})
if add_rows:
    shock = pd.concat([shock, pd.DataFrame(add_rows)], ignore_index=True)
log(f"shock table augmented with {len(add_rows)} scheduled-team-game rows (shock_known=0)")

# 2026 roster INA validation of the snap-absence shock proxy (weeks 1-15)
try:
    rost = pd.read_csv(os.path.join(ROOT, "data/raw/nfl_v4/roster_weekly_2026.csv"), low_memory=False)
    rost = rost[(rost["game_type"].astype(str) == "REG") & (rost["week"] <= 15)].copy()
    rost["nn"] = rost["full_name"].map(norm_name)
    rost["team"] = rost["team"].map(tns)
    ina = rost[rost["status"].astype(str).str.upper() == "INA"][["team", "week", "nn", "position"]].copy()
    ina_team_week = set(zip(ina["team"], ina["week"]))
    # find expected-starter absence proxy flags from snaps: compare defense pct 0 / missing
    s26 = snap[(snap["season"] == 2026) & (snap["week"] <= 15)].copy()
    # players with INA who appear with defense_snaps>0 (should be ~0)
    ina_present = s26.merge(ina[["team", "week", "nn"]], on=["team", "week", "nn"], how="inner")
    ina_present_def = int((as_num(ina_present["defense_snaps"]) > 0).sum())
    ro_ina_val = {
        "roster_ina_rows_2026_wk1_15": int(len(ina)),
        "roster_ina_rows_with_defense_snaps": ina_present_def,
        "note": "2026 roster_weekly INA players essentially absent from snap counts; snap absence is a consistent proxy.",
    }
except Exception as e:
    ro_ina_val = {"error": str(e)}
log(f"2026 roster INA validation: {ro_ina_val}")

# Participation 2023-2025: box / light-box / zone / man rates prior (strictly prior)
part_fs = []
for y in range(2023, 2026):
    p = os.path.join(PBP_RAW, f"pbp_participation_{y}.parquet")
    if os.path.exists(p):
        d = pd.read_parquet(p, columns=["nflverse_game_id", "possession_team", "defense_personnel",
                                        "defenders_in_box", "defense_man_zone_type"])
        d["season"] = y
        part_fs.append(d)
part = pd.concat(part_fs, ignore_index=True) if part_fs else pd.DataFrame()
if len(part):
    part["gid"] = part["nflverse_game_id"].astype(str)
    part["possession_team"] = part["possession_team"].map(tns)
    part = part.merge(
        snap[["gid", "team", "opponent"]].drop_duplicates(["gid", "team"]).rename(
            columns={"team": "def_team", "opponent": "off_team"}),
        on="gid", how="left")
    part["def_team"] = np.where(part["possession_team"] == part["off_team"],
                                part["def_team"], part["off_team"])
    lb_re = re.compile(r"(\d+)\s+([A-Z]+)\b")

    def lb_cnt(s):
        if not isinstance(s, str):
            return 0
        return sum(int(n) for n, pos in lb_re.findall(s) if pos in ("ILB", "OLB", "MLB", "LB"))
    u_def = {s: lb_cnt(s) for s in part["defense_personnel"].dropna().unique()}
    part["lb_cnt"] = part["defense_personnel"].map(u_def).fillna(0)
    part["lb_light"] = (part["lb_cnt"] <= 2).astype(float)
    part["zone"] = (part["defense_man_zone_type"] == "ZONE_COVERAGE").astype(float)
    part["man"] = (part["defense_man_zone_type"] == "MAN_COVERAGE").astype(float)
    part["box"] = as_num(part["defenders_in_box"])
    p_def = part.groupby(["gid", "season", "def_team"], as_index=False).agg(
        lb_light_rate=("lb_light", "mean"), zone_rate=("zone", "mean"),
        man_rate=("man", "mean"), box_mean=("box", "mean"))
    # need week for ordering
    gmweek = snap[["gid", "season", "week"]].drop_duplicates("gid")
    p_def = p_def.merge(gmweek, on=["gid", "season"], how="left")
    p_def = p_def.sort_values(["season", "week", "gid", "def_team"]).reset_index(drop=True)
    for c in ["lb_light_rate", "zone_rate", "man_rate", "box_mean"]:
        p_def["opp_" + c + "_prior"] = p_def.groupby("def_team")[c].transform(
            lambda s: s.shift(1).ewm(span=8, min_periods=2, adjust=False).mean())
    last_pdef = p_def.sort_values(["season", "week", "gid"]).groupby("def_team").last()
    PART_COLS = ["opp_lb_light_rate_prior", "opp_zone_rate_prior", "opp_man_rate_prior",
                 "opp_box_mean_prior"]
else:
    p_def = pd.DataFrame()
    last_pdef = pd.DataFrame()
    PART_COLS = ["opp_lb_light_rate_prior", "opp_zone_rate_prior", "opp_man_rate_prior",
                 "opp_box_mean_prior"]
    for c in PART_COLS:
        shock[c] = np.nan

# Merge participation prior features into shock table
if len(p_def):
    shock = shock.merge(
        p_def[["gid", "def_team"] + PART_COLS].drop_duplicates(["gid", "def_team"]),
        on=["gid", "def_team"], how="left")
    # 2026 carry forward last 2025 team values (strictly prior)
    m26 = shock["season"] == 2026
    for c in PART_COLS:
        lastv = last_pdef[c].to_dict() if len(last_pdef) else {}
        shock.loc[m26, c] = shock.loc[m26, c].fillna(shock.loc[m26, "def_team"].map(lastv))
else:
    for c in PART_COLS:
        shock[c] = shock[c] if c in shock.columns else np.nan

# Merge PBP team defensive prior features into shock table
shock = shock.merge(
    dgt[["gid", "defteam"] + PRIOR_TEAM_COLS].drop_duplicates(["gid", "defteam"]).rename(
        columns={"defteam": "def_team"}),
    on=["gid", "def_team"], how="left")
# Strictly-prior fill for scheduled team-games with no PBP game row (2026 week 16):
# use the last available prior EWM value per def_team (from games strictly before that week).
dgt_last = dgt.sort_values(["season", "week", "gid", "defteam"]).groupby("defteam").tail(1)
dgt_last_map = dgt_last.set_index("defteam")[PRIOR_TEAM_COLS]
miss_prior = (shock["season"] == 2026) & (shock["week"] >= 16)
for c in PRIOR_TEAM_COLS:
    fillv = shock.loc[miss_prior, "def_team"].map(dgt_last_map[c].to_dict())
    shock.loc[miss_prior, c] = shock.loc[miss_prior, c].where(shock.loc[miss_prior, c].notna(), fillv)
log(f"PBP prior fill for 2026 wk16 rows: {int(miss_prior.sum())} team-games")

SHOCK_CORE = ["opp_rs_expected_cnt", "opp_rs_scratch_cnt", "opp_rs_scratch_wt",
              "opp_rs_scratch_share", "opp_rs_scratch_elite", "opp_cb1_scratch",
              "opp_cb1_scratch_wt", "opp_cb1_prior_pct", "opp_cb2_scratch_share",
              "opp_def_scratch_share"]
PRIOR_DEF = PRIOR_TEAM_COLS + PART_COLS

# ---------------------------------------------------------------------------
# 4. Build the prop panels (RB1 rush-yards, WR1 rec-yards; historical + 2026)
# ---------------------------------------------------------------------------
d = pd.read_parquet(CLEAN)
d["gid"] = d["gid"].astype(str)
d["pid"] = d["pid"].astype(str)
d["team"] = d["team"].map(tns)
d["opponent"] = d["opponent"].map(tns)
d["game_date"] = pd.to_datetime(d["date"])
d["date_et"] = d["game_date"].dt.strftime("%Y-%m-%d")
d["ask"] = np.where(d["source"].astype(str) == "kalshi_2026",
                    as_num(d["yes_ask"]), 1.0 / as_num(d["over_decimal"]))
d["fee"] = ceil_fee_1c(d["ask"])
d["vig"] = d["ask"] - as_num(d["market_p"])
d["logit_market"] = logit(as_num(d["market_p"]))
d["spread"] = np.where(d["source"].astype(str) == "kalshi_2026",
                       as_num(d["kalshi_spread"]),
                       (1.0 / as_num(d["over_decimal"])) + (1.0 / as_num(d["under_decimal"])) - 1.0)

rb1 = d[(d["market"] == "player_rush_yds") & (d["position"].astype(str).isin(["RB", "FB"]))].copy()
rb1 = rb1.merge(rb1_role[["gid", "team", "rb1_pid", "rb1_prior_carries"]],
                on=["gid", "team"], how="left")
rb1["rb1_pid"] = rb1["rb1_pid"].where(rb1["rb1_pid"].notna(), rb1["team"].map(rb1_role_last["rb1_pid"].to_dict()))
rb1["is_rb1"] = (rb1["pid"].astype(str) == rb1["rb1_pid"].astype(str))
wr1 = d[(d["market"] == "player_reception_yds") & (d["position"].astype(str) == "WR")].copy()
wr1 = wr1.merge(wr1_role[["gid", "team", "wr1_pid", "wr1_prior_targets"]],
                on=["gid", "team"], how="left")
wr1["wr1_pid"] = wr1["wr1_pid"].where(wr1["wr1_pid"].notna(), wr1["team"].map(wr1_role_last["wr1_pid"].to_dict()))
wr1["is_wr1"] = (wr1["pid"].astype(str) == wr1["wr1_pid"].astype(str))
rb1 = rb1[rb1["is_rb1"]].copy()
wr1 = wr1[wr1["is_wr1"]].copy()
rb1["target_family"] = "rb1_rush"
wr1["target_family"] = "wr1_rec"
panel = pd.concat([rb1, wr1], ignore_index=True)
log(f"RB1 rush rows={len(rb1)} (hist {int((rb1['nfl_season']<=2025).sum())}, 2026 {int((rb1['nfl_season']==2026).sum())}); "
    f"WR1 rec rows={len(wr1)} (hist {int((wr1['nfl_season']<=2025).sum())}, 2026 {int((wr1['nfl_season']==2026).sum())})")

# Feature construction per family
panel["ys_prior"] = np.where(panel["target_family"] == "rb1_rush",
                             as_num(panel["rushing_yards_ewm5"]),
                             as_num(panel["receiving_yards_ewm5"]))
panel["line"] = as_num(panel["line"])
panel["line_rel"] = panel["line"] - panel["ys_prior"]
panel["log_line"] = np.log(np.clip(panel["line"], 1.0, 400.0))
panel["inside5_carry_share_ewm5"] = as_num(panel.get("inside5_carry_share_ewm5", np.nan))
panel["rz_carry_share_ewm5"] = as_num(panel.get("rz_carry_share_ewm5", np.nan))
panel["is_rb_target"] = (panel["target_family"] == "rb1_rush").astype(float)
panel["is_wr_target"] = (panel["target_family"] == "wr1_rec").astype(float)

# Merge defensive shock + prior defensive features by opponent defense
shock_cols_all = [c for c in shock.columns if c not in ("gid", "def_team", "season", "week", "def_opp", "shock_known")]
shock_m = shock[["gid", "def_team"] + shock_cols_all + ["shock_known"]].drop_duplicates(["gid", "def_team"])
panel = panel.merge(shock_m, left_on=["gid", "opponent"], right_on=["gid", "def_team"], how="left")
shock_known = as_num(panel["shock_known"]).fillna(0.0) if "shock_known" in panel.columns else as_num(panel["opp_exp_starter_cnt"]).notna().astype(float)
panel["shock_known"] = shock_known
for c in ["opp_rs_expected_cnt", "opp_rs_scratch_cnt", "opp_rs_scratch_wt",
          "opp_rs_scratch_share", "opp_rs_scratch_elite", "opp_cb1_scratch",
          "opp_cb1_scratch_wt", "opp_cb2_scratch_share", "opp_def_scratch_share"]:
    panel[c] = as_num(panel[c]).fillna(0.0)
# 2026 week-16 rows have no current-game snap-count/inactive realization -> shock 0, known=0
m26_no_shock = panel["nfl_season"] == 2026
panel.loc[m26_no_shock, "shock_known"] = 0.0
# Prior defensive fills
for c in PRIOR_DEF:
    if c not in panel.columns:
        panel[c] = np.nan
    panel[c] = as_num(panel[c])
# For 2026 week-16, PBP prior features exist (PBP through wk15); participation filled above in shock table.

# Creative t2735u interactions (strictly prior / pre-tip inputs)
def _f(x):
    return as_num(x).fillna(0.0)

panel["rs_scratch_x_rush_weak"] = panel["opp_rs_scratch_share"] * _f(panel["opp_rush_epa_pa_prior"])
panel["rs_scratch_x_player_rz"] = panel["opp_rs_scratch_share"] * _f(panel["inside5_carry_share_ewm5"])
panel["rs_scratch_x_player_carries"] = panel["opp_rs_scratch_share"] * _f(panel["carries_ewm5"])
panel["rs_scratch_x_lightbox"] = panel["opp_rs_scratch_share"] * _f(panel["opp_lb_light_rate_prior"])
panel["rs_scratch_x_implied"] = panel["opp_rs_scratch_share"] * _f(panel["team_implied_total"])
panel["rs_scratch_elite_x_inside5"] = panel["opp_rs_scratch_elite"] * _f(panel["inside5_carry_share_ewm5"])
panel["rs_scratch_x_tfl_weak"] = panel["opp_rs_scratch_share"] * (-_f(panel["opp_rush_tfl_rate_prior"]))
panel["cb1_scratch_x_wr_air"] = panel["opp_cb1_scratch"] * _f(panel["air_yards_share_ewm5"])
panel["cb1_scratch_x_wr_targets"] = panel["opp_cb1_scratch"] * _f(panel["targets_ewm5"])
panel["cb1_scratch_x_wr_adot"] = panel["opp_cb1_scratch"] * _f(panel["adot_ewm5"])
panel["cb1_scratch_x_pass_weak"] = panel["opp_cb1_scratch"] * _f(panel["opp_pass_epa_pd_prior"])
panel["cb1_scratch_x_zone"] = panel["opp_cb1_scratch"] * _f(panel["opp_zone_rate_prior"])
panel["cb1_elite_x_wr_air"] = (panel["opp_cb1_scratch"] * (_f(panel["opp_cb1_prior_pct"]) >= 0.75)) * _f(panel["air_yards_share_ewm5"])
panel["def_scratch_x_rz"] = panel["opp_def_scratch_share"] * _f(panel["inside5_carry_share_ewm5"])
panel["rs_scratch_x_spread"] = panel["opp_rs_scratch_share"] * _f(panel["team_spread"])

BASE_FEATS = ["targets_ewm5", "targets_ewm10", "carries_ewm5", "carries_ewm10",
              "receiving_yards_ewm5", "rushing_yards_ewm5", "receptions_ewm5",
              "snap_pct_ewm5", "snap_pct_ewm10", "target_share_ewm5", "air_yards_share_ewm5",
              "wopr_ewm5", "receiving_air_yards_ewm5", "adot_ewm5", "route_participation_ewm5",
              "rz_carries_ewm5", "rz_carry_share_ewm5", "inside5_carries_ewm5",
              "inside5_carry_share_ewm5", "rz_targets_ewm5", "rz_target_share_ewm5",
              "inside5_target_share_ewm5", "rush_epa_per_carry_ewm5", "rec_epa_per_target_ewm5",
              "games_played_prior", "team_pass_rate_ewm5", "team_implied_total",
              "abs_spread", "total_line", "home_flag", "dome", "wind_mph", "div_game",
              "line", "log_line", "line_rel", "opp_def_epa_per_play_ewm5",
              "opp_def_pass_epa_per_play_ewm5", "team_spread"]
SHOCK_FEATS = ["opp_rs_expected_cnt", "opp_rs_scratch_cnt", "opp_rs_scratch_wt",
               "opp_rs_scratch_share", "opp_rs_scratch_elite", "opp_cb1_scratch",
               "opp_cb1_scratch_wt", "opp_cb2_scratch_share", "opp_def_scratch_share",
               "opp_cb1_prior_pct"] + PRIOR_TEAM_COLS + PART_COLS
CREAT_FEATS = ["rs_scratch_x_rush_weak", "rs_scratch_x_player_rz", "rs_scratch_x_player_carries",
               "rs_scratch_x_lightbox", "rs_scratch_x_implied", "rs_scratch_elite_x_inside5",
               "rs_scratch_x_tfl_weak", "cb1_scratch_x_wr_air", "cb1_scratch_x_wr_targets",
               "cb1_scratch_x_wr_adot", "cb1_scratch_x_pass_weak", "cb1_scratch_x_zone",
               "cb1_elite_x_wr_air", "def_scratch_x_rz", "rs_scratch_x_spread"]
FEAT_SETS = {
    "M_PLATT": ["logit_market"],
    "M_CLEAN": ["logit_market"] + BASE_FEATS,
    "M_SHOCK": ["logit_market"] + BASE_FEATS + SHOCK_FEATS,
    "M_FULL": ["logit_market"] + BASE_FEATS + SHOCK_FEATS + CREAT_FEATS,
}
VARIANT_ORDER = ["M_PLATT", "M_CLEAN", "M_SHOCK", "M_FULL", "M_LGBM", "M_HURDLE"]

# Historical model panel: 2023-2025, real-vig, y present
hist_all = panel[panel["nfl_season"].isin([2023, 2024, 2025]) & panel["y"].notna() &
                 panel["vig"].le(0.05) & panel["ask"].gt(0) & panel["ask"].lt(1)].copy()
log(f"hist real-vig panel rows={len(hist_all)} (rb1={int((hist_all.target_family=='rb1_rush').sum())}, "
    f"wr1={int((hist_all.target_family=='wr1_rec').sum())})")

# ---------------------------------------------------------------------------
# 5. Models: anchored logistic, anchored LightGBM, Hurdle-Gamma residual
# ---------------------------------------------------------------------------
import lightgbm as lgb

LGBM_PARAMS = dict(objective="binary", learning_rate=0.03, num_leaves=15, min_data_in_leaf=40,
                   feature_fraction=0.7, bagging_fraction=0.8, bagging_freq=1, lambda_l2=5.0,
                   verbosity=-1, seed=SEED, deterministic=True, num_threads=2)
LGBM_REG_PARAMS = dict(LGBM_PARAMS, objective="regression")


def fit_logit(tr, cols, C=0.1, equalize_player_game=True, ycol="y"):
    X = tr[cols].apply(as_num).to_numpy(float, copy=True)
    X[~np.isfinite(X)] = np.nan
    med = np.nanmedian(X, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    X = np.where(np.isnan(X), med, X)
    mu = X.mean(axis=0)
    sd = X.std(axis=0)
    sd = np.where(sd > 1e-12, sd, 1.0)
    Z = np.clip((X - mu) / sd, -8.0, 8.0)
    sw = None
    if equalize_player_game and "gid" in tr.columns and "pid" in tr.columns:
        cnt = tr.groupby(["gid", "pid"])[ycol].transform("size").to_numpy(float)
        sw = 1.0 / np.maximum(cnt, 1.0)
    lr = LogisticRegression(C=C, max_iter=2000, solver="lbfgs")
    lr.fit(Z, tr[ycol].to_numpy(float), sample_weight=sw)
    return {"cols": cols, "med": med, "mu": mu, "sd": sd, "lr": lr}


def pred_logit(model, df):
    X = df[model["cols"]].apply(as_num).to_numpy(float, copy=True)
    X[~np.isfinite(X)] = np.nan
    X = np.where(np.isnan(X), model["med"], X)
    Z = np.clip((X - model["mu"]) / model["sd"], -8.0, 8.0)
    return model["lr"].predict_proba(Z)[:, 1]


def fit_lgbm_anchored(tr, cols):
    X = tr[cols].apply(as_num).to_numpy(float)
    y = tr["y"].to_numpy(float)
    anchor = tr["logit_market"].to_numpy(float)
    ds = lgb.Dataset(X, label=y, init_score=anchor, feature_name=[re.sub(r"[^a-zA-Z0-9_]", "_", c) for c in cols],
                     free_raw_data=False)
    booster = lgb.train(LGBM_PARAMS, ds, num_boost_round=200)
    return {"cols": cols, "booster": booster}


def pred_lgbm_anchored(model, df):
    X = df[model["cols"]].apply(as_num).to_numpy(float)
    anchor = df["logit_market"].to_numpy(float)
    raw = anchor + model["booster"].predict(X)
    return sigmoid(raw)


def _hg_components_fit(tr, cols):
    yy = as_num(tr["actual"]).to_numpy(float)
    ok = np.isfinite(yy)
    tr = tr.loc[ok].copy()
    yy = yy[ok]
    ypos = (yy > 0).astype(float)
    tr["_ypos"] = ypos
    hurdle = fit_logit(tr, cols, C=0.1, equalize_player_game=True, ycol="_ypos")
    pos = yy > 0
    Xp = tr.loc[pos, cols].apply(as_num).to_numpy(float)
    ylog = np.log(np.clip(yy[pos], 1.0, None))
    ds = lgb.Dataset(Xp, label=ylog,
                     feature_name=[re.sub(r"[^a-zA-Z0-9_]", "_", c) for c in cols],
                     free_raw_data=False)
    reg = lgb.train(LGBM_REG_PARAMS, ds, num_boost_round=200)
    mu_log_pos = reg.predict(Xp)
    smear = float(np.mean(np.exp(ylog - mu_log_pos)))
    mu_pos = np.exp(mu_log_pos) * smear
    var = float(np.mean((yy[pos] - mu_pos) ** 2))
    alpha = float(np.clip(np.mean(mu_pos ** 2) / max(var, 1e-6), 0.5, 20.0))
    return {"cols": cols, "hurdle": hurdle, "reg": reg, "smear": smear, "alpha": alpha}


def _hg_parts(model, df):
    p_pos = pred_logit(model["hurdle"], df)
    X = df[model["cols"]].apply(as_num).to_numpy(float)
    mu = np.exp(model["reg"].predict(X)) * model["smear"]
    line = as_num(df["line"]).to_numpy(float)
    sf = gamma_dist.sf(np.clip(line, 0.0, None), a=model["alpha"], scale=mu / model["alpha"])
    return np.clip(p_pos * sf, 1e-4, 1.0 - 1e-4)


def fit_hurdle_gamma(tr, cols):
    comp = _hg_components_fit(tr, cols)
    p_hg = _hg_parts(comp, tr)
    Xr = np.column_stack([tr["logit_market"].to_numpy(float), logit(p_hg)])
    mu = Xr.mean(axis=0)
    sd = Xr.std(axis=0)
    sd = np.where(sd > 1e-12, sd, 1.0)
    Z = np.clip((Xr - mu) / sd, -8.0, 8.0)
    lr = LogisticRegression(C=0.5, max_iter=2000, solver="lbfgs")
    lr.fit(Z, tr["y"].to_numpy(float))
    return {**comp, "res_mu": mu, "res_sd": sd, "res_lr": lr}


def pred_hurdle_gamma(model, df):
    p_hg = _hg_parts(model, df)
    Xr = np.column_stack([df["logit_market"].to_numpy(float), logit(p_hg)])
    Z = np.clip((Xr - model["res_mu"]) / model["res_sd"], -8.0, 8.0)
    return model["res_lr"].predict_proba(Z)[:, 1]


# ---------------------------------------------------------------------------
# 6. F1 / F2 walk-forward with cluster bootstrap + BH/Holm
# ---------------------------------------------------------------------------
FOLDS = [("F1", [2023], 2024), ("F2", [2023, 2024], 2025)]
TARGETS = ["rb1_rush", "wr1_rec"]
formal_cells = []
fold_summaries = {}
oos_primary = []
model_store = {}
for fold, train_seasons, test_season in FOLDS:
    fold_summaries[fold] = {"train_seasons": train_seasons, "test_season": test_season,
                            "targets": {}}
    for tfam in TARGETS:
        tr = hist_all[(hist_all["nfl_season"].isin(train_seasons)) &
                      (hist_all["target_family"] == tfam)].copy()
        te_ = hist_all[(hist_all["nfl_season"] == test_season) &
                       (hist_all["target_family"] == tfam) &
                       (hist_all["ask"] >= 0.35) & (hist_all["ask"] <= 0.70)].copy()
        gid_overlap = len(set(tr["gid"].astype(str)) & set(te_["gid"].astype(str)))
        assert gid_overlap == 0, f"gid overlap {fold} {tfam}"
        y = te_["y"].to_numpy(float)
        pm = as_num(te_["market_p"]).to_numpy(float)
        ask = as_num(te_["ask"]).to_numpy(float)
        fee = as_num(te_["fee"]).to_numpy(float)
        gid_cl = te_["gid"].astype(str).to_numpy()
        date_cl = te_["date_et"].astype(str).to_numpy()
        fsum = {
            "n_train_rows": int(len(tr)), "n_train_games": int(tr["gid"].nunique()),
            "n_test_band_rows": int(len(te_)), "n_test_games": int(te_["gid"].nunique()),
            "n_test_dates": int(te_["date_et"].nunique()), "gid_overlap": gid_overlap,
            "test_hit_rate": float(y.mean()) if len(y) else None,
            "mean_ask": float(ask.mean()) if len(ask) else None,
            "mean_market_p": float(pm.mean()) if len(pm) else None,
            "variants": {},
        }
        for vname in VARIANT_ORDER:
            if vname in ("M_PLATT", "M_CLEAN", "M_SHOCK", "M_FULL"):
                cols = FEAT_SETS[vname]
                mdl = fit_logit(tr, cols, C=0.1, equalize_player_game=True)
                p = pred_logit(mdl, te_)
            elif vname == "M_LGBM":
                cols = FEAT_SETS["M_FULL"]
                mdl = fit_lgbm_anchored(tr, cols)
                p = pred_lgbm_anchored(mdl, te_)
            else:
                cols = FEAT_SETS["M_FULL"]
                mdl = fit_hurdle_gamma(tr, cols)
                p = pred_hurdle_gamma(mdl, te_)
            model_store[(fold, tfam, vname)] = mdl
            sel = p >= (ask + fee)
            bm, bmod = brier(pm, y), brier(p, y)
            lm, lmod = logloss(pm, y), logloss(p, y)
            d_brier = (y - pm) ** 2 - (y - p) ** 2
            d_ll = (-(y * np.log(np.clip(pm, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(np.clip(1 - pm, 1e-6, 1 - 1e-6)))) - \
                   (-(y * np.log(np.clip(p, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(np.clip(1 - p, 1e-6, 1 - 1e-6))))
            fsum["variants"][vname] = {
                "n_features": len(cols), "brier_market": bm, "brier_model": bmod,
                "delta_brier": bm - bmod, "logloss_market": lm, "logloss_model": lmod,
                "delta_logloss": lm - lmod,
                "n_selected": int(sel.sum()),
                "hit_rate_selected": float(y[sel].mean()) if sel.sum() else None,
                "mean_p_model_minus_ask": float(np.mean(p - ask)),
            }
            for metric, d_, base_m, mod_m in [("brier", d_brier, bm, bmod),
                                               ("logloss", d_ll, lm, lmod)]:
                for clname, clvals in [("gid", gid_cl), ("date_et", date_cl)]:
                    seed = SEED + 1000 + len(formal_cells)
                    eff, ci, ple0 = boot_mean_delta(d_, clvals, B=B_BOOT, seed=seed)
                    formal_cells.append({
                        "family": "hist_b1", "fold": fold, "target": tfam, "variant": vname,
                        "metric": metric, "cluster": clname, "n": int(len(y)),
                        "market_metric": float(base_m), "model_metric": float(mod_m),
                        "effect": float(eff), "ci95": ci, "p_one_sided": float(ple0),
                    })
            num_sel = y[sel] - ask[sel] - fee[sel]
            den_sel = ask[sel] + fee[sel]
            for clname, clvals in [("gid", gid_cl), ("date_et", date_cl)]:
                seed = SEED + 1000 + len(formal_cells)
                roi, ci, ple0 = boot_ratio(num_sel, den_sel, clvals[sel], B=B_BOOT, seed=seed)
                formal_cells.append({
                    "family": "selection_roi", "fold": fold, "target": tfam, "variant": vname,
                    "metric": "roi_post_fee_1contract", "cluster": clname,
                    "n": int(len(y)), "n_selected": int(sel.sum()),
                    "hit_rate_selected": float(y[sel].mean()) if sel.sum() else None,
                    "effect": roi, "ci95": ci,
                    "p_one_sided": float(ple0) if roi is not None else 1.0,
                })
            if vname == "M_FULL":
                oos_primary.append(pd.DataFrame({
                    "fold": fold, "target": tfam, "gid": gid_cl,
                    "pid": te_["pid"].astype(str).to_numpy(),
                    "date_et": date_cl, "y": y, "market_p": pm, "p_model": p,
                    "ask": ask, "fee": fee, "selected": sel, "line": te_["line"].to_numpy(float),
                }))
        fold_summaries[fold]["targets"][tfam] = fsum
        log(f"{fold}/{tfam}: train={len(tr)} test_band={len(te_)} hit={y.mean():.4f} "
            f"gid_overlap={gid_overlap}")

pvals = [c["p_one_sided"] for c in formal_cells]
q_bh = bh_adjust(pvals)
q_holm = holm_adjust(pvals)
for c, qb, qh in zip(formal_cells, q_bh, q_holm):
    c["q_bh"] = float(qb)
    c["q_holm"] = float(qh)
    c["positive_ci_and_q05_bh"] = bool(c["effect"] is not None and c["effect"] > 0 and
                                        c["ci95"][0] is not None and c["ci95"][0] > 0 and qb <= 0.05)
log(f"formal cells={len(formal_cells)} BH q<=0.05: {int(np.sum(q_bh<=0.05))} "
    f"Holm q<=0.05: {int(np.sum(q_holm<=0.05))}")

cell_map = {(c["family"], c["fold"], c["target"], c["variant"], c["metric"], c["cluster"]): c
            for c in formal_cells}


def cget(fam, fold, tfam, variant, metric, cluster):
    return cell_map.get((fam, fold, tfam, variant, metric, cluster))


strict_variant_pass = {}
strict_variant_pass_by_target = {}
for v in VARIANT_ORDER:
    ok_all = True
    for tfam in TARGETS:
        ok_t = True
        for fold in ("F1", "F2"):
            for metric in ("brier", "logloss"):
                for cl in ("gid", "date_et"):
                    c = cget("hist_b1", fold, tfam, v, metric, cl)
                    ok_t = ok_t and bool(c and c["effect"] is not None and c["effect"] > 0 and
                                         c["ci95"][0] is not None and c["ci95"][0] > 0 and c["q_bh"] <= 0.05)
        strict_variant_pass_by_target.setdefault(v, {})[tfam] = ok_t
        ok_all = ok_all and ok_t
    strict_variant_pass[v] = ok_all
hist_b1_beats_f1_f2 = bool(any(strict_variant_pass.values()))
hist_sig_cells = [c for c in formal_cells if c["family"] == "hist_b1" and c["positive_ci_and_q05_bh"]]
sel_sig_cells = [c for c in formal_cells if c["family"] == "selection_roi" and c["positive_ci_and_q05_bh"]]
log(f"strict_variant_pass={strict_variant_pass}")

# ---------------------------------------------------------------------------
# 7. Goal-line RB ATTD causal diagnostic (no real ATTD market prices exist)
# ---------------------------------------------------------------------------
attd = wk[wk["wpos"].isin(["RB", "FB"]) & wk["season"].between(2023, 2026)].copy()
attd = attd.merge(gl_role[["gid", "team", "gl_pid", "gl_prior_in5"]],
                  on=["gid", "team"], how="left")
attd = attd[attd["pid"].astype(str) == attd["gl_pid"].astype(str)].copy()
attd["at_td_yes"] = ((attd["rushing_tds"] + attd["receiving_tds"]) > 0).astype(float)
attd["line"] = 0.5
attd["y"] = attd["at_td_yes"]
# load games for opponent + context
gm = pd.read_csv(os.path.join(ROOT, "data/raw/nfl_games.csv"), low_memory=False)
gm = gm[(gm["game_type"].astype(str) == "REG") & (gm["season"].between(2020, 2026))].copy()
gm["gid"] = gm["game_id"].astype(str)
gm["home_team"] = gm["home_team"].map(tns)
gm["away_team"] = gm["away_team"].map(tns)
gm["gameday"] = pd.to_datetime(gm["gameday"])
gm["opp_for_home"] = gm["away_team"]
gm["opp_for_away"] = gm["home_team"]
gm_u = gm.drop_duplicates("gid").set_index("gid")
attd["opp"] = [gm_u.at[g, "opp_for_home"] if t == gm_u.at[g, "home_team"]
               else gm_u.at[g, "opp_for_away"] for g, t in zip(attd["gid"], attd["team"])]
attd["is_home_at"] = [1.0 if t == gm_u.at[g, "home_team"] else 0.0
                      for g, t in zip(attd["gid"], attd["team"])]
attd["spread_at"] = [gm_u.at[g, "spread_line"] if h == 1.0 else -gm_u.at[g, "spread_line"]
                     for g, h in zip(attd["gid"], attd["is_home_at"])]
attd["total_at"] = [gm_u.at[g, "total_line"] for g in attd["gid"]]
attd["game_date"] = [gm_u.at[g, "gameday"] for g in attd["gid"]]
attd["date_et"] = attd["game_date"].dt.strftime("%Y-%m-%d")
attd = attd.merge(shock_m, left_on=["gid", "opp"], right_on=["gid", "def_team"], how="left")
for c in ["opp_rs_scratch_share", "opp_rs_scratch_elite", "opp_rs_scratch_cnt",
          "opp_cb1_scratch", "opp_def_scratch_share"]:
    attd[c] = as_num(attd[c]).fillna(0.0)
for c in PRIOR_DEF:
    if c in attd.columns:
        attd[c] = as_num(attd[c])
    else:
        attd[c] = np.nan
attd["rs_scratch_x_player_rz"] = attd["opp_rs_scratch_share"] * _f(attd["prior_rz_carries_ewm6"])
attd["rs_scratch_x_rush_weak"] = attd["opp_rs_scratch_share"] * _f(attd["opp_rush_epa_pa_prior"])
ATTD_FEATS = ["prior_carries_ma4", "prior_targets_ma4", "prior_rushing_yards_ma4",
              "prior_receiving_yards_ma4", "prior_td_rate_ewm10", "prior_games",
              "prior_inside5_ewm6", "prior_rz_carries_ewm6", "gl_prior_in5",
              "opp_rs_scratch_cnt", "opp_rs_scratch_share", "opp_rs_scratch_elite",
              "opp_cb1_scratch", "opp_def_scratch_share", "rs_scratch_x_player_rz",
              "rs_scratch_x_rush_weak", "is_home_at", "spread_at", "total_at"]
attd_hist = attd[attd["season"].between(2023, 2025)].copy()
attd_cells = []
attd_summary = {}
for fold, train_seasons, test_season in FOLDS:
    tr = attd_hist[attd_hist["season"].isin(train_seasons)].copy()
    te_ = attd_hist[attd_hist["season"] == test_season].copy()
    base_rate = float(tr["at_td_yes"].mean())
    mdl = fit_logit(tr, ATTD_FEATS, C=0.1, equalize_player_game=False)
    p = pred_logit(mdl, te_)
    y = te_["at_td_yes"].to_numpy(float)
    base = np.full(len(y), base_rate)
    bm, bmod = brier(base, y), brier(p, y)
    lm, lmod = logloss(base, y), logloss(p, y)
    d_b = (y - base) ** 2 - (y - p) ** 2
    d_l = (-(y * np.log(np.clip(base, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(np.clip(1 - base, 1e-6, 1 - 1e-6)))) - \
          (-(y * np.log(np.clip(p, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(np.clip(1 - p, 1e-6, 1 - 1e-6))))
    attd_summary[fold] = {
        "train_seasons": train_seasons, "test_season": test_season,
        "n_train": int(len(tr)), "n_test": int(len(y)),
        "train_td_rate": base_rate, "test_td_rate": float(y.mean()),
        "brier_base_rate": bm, "brier_model": bmod, "delta_brier": bm - bmod,
        "logloss_base_rate": lm, "logloss_model": lmod, "delta_logloss": lm - lmod,
        "gid_overlap": len(set(tr["gid"].astype(str)) & set(te_["gid"].astype(str))),
    }
    for metric, d_ in [("brier", d_b), ("logloss", d_l)]:
        for clname, clvals in [("gid", te_["gid"].astype(str).to_numpy()),
                               ("date_et", te_["date_et"].astype(str).to_numpy())]:
            eff, ci, ple0 = boot_mean_delta(d_, clvals, B=B_BOOT, seed=SEED + 2000 + len(attd_cells))
            attd_cells.append({"family": "attd_diag_no_market", "fold": fold,
                               "variant": "M_ATTD_LOGIT", "metric": metric, "cluster": clname,
                               "n": int(len(y)), "effect": float(eff), "ci95": ci,
                               "p_one_sided": float(ple0)})
if attd_cells:
    qb = bh_adjust([c["p_one_sided"] for c in attd_cells])
    qh = holm_adjust([c["p_one_sided"] for c in attd_cells])
    for c, a, b in zip(attd_cells, qb, qh):
        c["q_bh"] = float(a)
        c["q_holm"] = float(b)
# 2026 week-16 HOU_PHI goal-line RB ATTD diagnostic example
attd_2026 = attd[(attd["season"] == 2026) & (attd["week"] == 16) &
                 (attd["gid"] == "2026_16_HOU_PHI")].copy()
attd_2026_rows = []
if len(attd_2026):
    tr_all = attd_hist[attd_hist["season"].between(2023, 2025)].copy()
    mdl_all = fit_logit(tr_all, ATTD_FEATS, C=0.1, equalize_player_game=False)
    attd_2026["p_model_at"] = pred_logit(mdl_all, attd_2026)
    attd_2026_rows = attd_2026[["player_display_name", "team", "rushing_tds",
                                "receiving_tds", "at_td_yes", "p_model_at"]].round(4).to_dict("records")
log(f"ATTD diagnostic rows 2023-2025={len(attd_hist)} (TD rate={attd_hist['at_td_yes'].mean():.4f}); "
    f"2026 wk16 HOU_PHI goal-line RB={len(attd_2026)}")

# ---------------------------------------------------------------------------
# 8. F3 Dec-2026 real-quote coverage audit + derived 2026 Kalshi prop panel
# ---------------------------------------------------------------------------
qtl_glob = os.path.join(ROOT, "research/model_continuous/quote_time_log/log/*.parquet").replace("\\", "/")
con = duckdb.connect()
q_all = f"""SELECT count(*) AS rows, count(DISTINCT ticker) AS tickers,
 count(DISTINCT (CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York')::DATE) AS et_dates,
 count(DISTINCT (CAST(snapshot_ts_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York')::DATE) AS snapshot_et_dates
 FROM read_parquet('{qtl_glob}', union_by_name=true)"""
qa = con.execute(q_all).fetchdf().iloc[0].to_dict()
q_sport = f"""SELECT sport, count(*) AS rows, count(DISTINCT ticker) AS tickers,
 count(DISTINCT (CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York')::DATE) AS et_dates
 FROM read_parquet('{qtl_glob}', union_by_name=true) GROUP BY sport ORDER BY rows DESC"""
sport_df = con.execute(q_sport).fetchdf()
q_nfl = f"""SELECT series, market_type, count(*) AS rows, count(DISTINCT ticker) AS tickers,
 count(DISTINCT (CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York')::DATE) AS et_dates
 FROM read_parquet('{qtl_glob}', union_by_name=true) WHERE sport='NFL' GROUP BY 1,2 ORDER BY rows DESC"""
nfl_series_df = con.execute(q_nfl).fetchdf()
q_excl = f"""SELECT count(*) AS rows, count(DISTINCT ticker) AS tickers,
 count(DISTINCT (CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York')::DATE) AS et_dates
 FROM read_parquet('{qtl_glob}', union_by_name=true)
 WHERE NOT (strftime(CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York', '%m-%d') IN ('11-28','11-29'))"""
qa_excl = con.execute(q_excl).fetchdf().iloc[0].to_dict()
con.close()
nfl_series = nfl_series_df.to_dict("records")
nfl_prop_series = [r for r in nfl_series
                   if str(r.get("market_type", "")).lower() in
                   ("prop_points", "prop_rebounds", "prop_assists", "prop_reception_yds",
                    "prop_rec_yds", "prop_rush_yds", "prop_anytime_td", "prop_tds")
                   or "PROP" in str(r.get("series", "")).upper()]
n_res = 0
n_res_yesno = 0
n_res_nfl = 0
res_prefix = {}
with open(os.path.join(ROOT, "research/forward_tracker/results.jsonl")) as fh:
    for line in fh:
        if not line.strip():
            continue
        try:
            r = json.loads(line)
        except Exception:
            continue
        n_res += 1
        if r.get("result") in ("yes", "no"):
            n_res_yesno += 1
        tk = str(r.get("ticker", ""))
        pref = tk.split("-")[0] if tk else ""
        res_prefix[pref] = res_prefix.get(pref, 0) + 1
        if "NFL" in tk.upper():
            n_res_nfl += 1

# 2026 Kalshi props from the clean parquet (kalshi_2026 rows)
k26 = panel[panel["source"].astype(str) == "kalshi_2026"].copy()
k26["spread"] = as_num(k26["kalshi_spread"])
k26["fetched_dt"] = pd.to_datetime(k26["fetched_at"], utc=True, errors="coerce")
k26["start_dt"] = pd.to_datetime(k26["start_utc"], utc=True, errors="coerce")
k26["pregame_ok"] = k26["fetched_dt"] < k26["start_dt"]
k26_spread_ok = k26[k26["spread"] <= 0.05 + 1e-9].copy()
k26_band = k26[(k26["ask"] >= 0.35) & (k26["ask"] <= 0.70)].copy()
k26_band_spread = k26_spread_ok[(k26_spread_ok["ask"] >= 0.35) & (k26_spread_ok["ask"] <= 0.70)].copy()

# Fit 2023-2025 M_FULL per target and predict 2026 target rows
tr_f3 = hist_all[hist_all["nfl_season"].between(2023, 2025)].copy()
mdl_f3 = {}
for tfam in TARGETS:
    mdl_f3[tfam] = fit_logit(tr_f3[tr_f3["target_family"] == tfam], FEAT_SETS["M_FULL"],
                             C=0.1, equalize_player_game=True)
k26["p_model"] = np.nan
for tfam in TARGETS:
    m = k26["target_family"] == tfam
    if m.any():
        k26.loc[m, "p_model"] = pred_logit(mdl_f3[tfam], k26.loc[m])
k26_band_spread = k26_band_spread.copy()
for tfam in TARGETS:
    m = k26_band_spread["target_family"] == tfam
    if m.any():
        k26_band_spread.loc[m, "p_model"] = pred_logit(mdl_f3[tfam], k26_band_spread.loc[m])
k26_bs = k26_band_spread.copy()
k26_bs["sel"] = k26_bs["p_model"] >= (k26_bs["ask"] + k26_bs["fee"])

# Settled 2026 rows: grade HOU_PHI (Dec 24) from nfl_week_2026
w26 = pd.read_csv(os.path.join(ROOT, "data/raw/nfl_week_2026.csv"), low_memory=False)
w26 = w26[w26["season_type"].astype(str) == "REG"].copy()
w26["gid"] = w26["game_id"].astype(str)
w26["pid"] = w26["player_id"].astype(str)
settled_gids = set(w26.loc[w26["week"] == 16, "gid"].unique())
k26["actual_2026"] = np.nan
w26_sub = w26[["gid", "pid", "rushing_yards", "receiving_yards", "receptions", "passing_yards"]].drop_duplicates(["gid", "pid"])
k26_gr = k26.merge(w26_sub, on=["gid", "pid"], how="left")
k26_gr["actual_yards"] = np.where(k26_gr["market"] == "player_rush_yds", k26_gr["rushing_yards"],
                                  np.where(k26_gr["market"] == "player_reception_yds", k26_gr["receiving_yards"],
                                           np.where(k26_gr["market"] == "player_receptions", k26_gr["receptions"],
                                                    k26_gr["passing_yards"])))
k26_gr["played"] = k26_gr["actual_yards"].notna()
k26_gr["y_settled"] = np.where(k26_gr["played"], (k26_gr["actual_yards"] > k26_gr["line"]).astype(float), np.nan)
k26_bs_set = k26_gr[(k26_gr["gid"].isin(settled_gids)) & (k26_gr["spread"] <= 0.05 + 1e-9) &
                    (k26_gr["ask"] >= 0.35) & (k26_gr["ask"] <= 0.70) &
                    (k26_gr["target_family"].isin(TARGETS)) & (k26_gr["played"])].copy()
f3_settled = {"n_band_spread_played_rows": int(len(k26_bs_set))}
if len(k26_bs_set):
    for tfam in TARGETS:
        m = k26_bs_set["target_family"] == tfam
        if m.any():
            k26_bs_set.loc[m, "p_model"] = pred_logit(mdl_f3[tfam], k26_bs_set.loc[m])
    k26_bs_set["sel"] = k26_bs_set["p_model"] >= (k26_bs_set["ask"] + k26_bs_set["fee"])
    y_s = k26_bs_set["y_settled"].to_numpy(float)
    pm_s = as_num(k26_bs_set["market_p"]).to_numpy(float)
    p_s = as_num(k26_bs_set["p_model"]).to_numpy(float)
    ns = int(k26_bs_set["sel"].sum())
    roi = None
    if ns > 0:
        num = k26_bs_set.loc[k26_bs_set["sel"], "y_settled"] - k26_bs_set.loc[k26_bs_set["sel"], "ask"] - k26_bs_set.loc[k26_bs_set["sel"], "fee"]
        den = k26_bs_set.loc[k26_bs_set["sel"], "ask"] + k26_bs_set.loc[k26_bs_set["sel"], "fee"]
        roi = float(num.sum() / den.sum())
    f3_settled.update({
        "hit_rate": float(y_s.mean()),
        "brier_mid": brier(pm_s, y_s),
        "brier_model": brier(p_s, y_s),
        "mean_ask": float(as_num(k26_bs_set["ask"]).mean()),
        "n_selected": ns, "roi_post_fee_1contract_selected": roi,
        "by_target": k26_bs_set["target_family"].value_counts().to_dict(),
        "games": k26_bs_set["gid"].unique().tolist(),
    })

f3_pricing = {
    "target_rows_all_2026": int(len(k26)),
    "et_dates": int(k26["date_et"].nunique()),
    "games": int(k26["gid"].nunique()),
    "dates_list": sorted(k26["date_et"].unique().tolist()),
    "by_target": k26["target_family"].value_counts().to_dict(),
    "pregame_ok_rows": int(k26["pregame_ok"].sum()),
    "spread_le_0_05_rows": int(len(k26_spread_ok)),
    "band_35_70_rows": int(len(k26_band)),
    "band_and_spread_le_0_05_rows": int(len(k26_band_spread)),
    "band_and_spread_games": int(k26_band_spread["gid"].nunique()),
    "band_and_spread_dates": int(k26_band_spread["date_et"].nunique()),
    "band_and_spread_by_target": k26_band_spread["target_family"].value_counts().to_dict(),
    "mean_ask": float(k26_bs["ask"].mean()) if len(k26_bs) else None,
    "mean_mid": float(as_num(k26_bs["market_p"]).mean()) if len(k26_bs) else None,
    "mean_p_model_minus_ask": float((as_num(k26_bs["p_model"]) - as_num(k26_bs["ask"])).mean()) if len(k26_bs) else None,
    "n_selected": int(k26_bs["sel"].sum()) if len(k26_bs) else 0,
    "settled_rows_available": int(len(k26_bs_set)),
    "shock_known_rate_2026": float(as_num(k26["shock_known"]).mean()) if len(k26) else None,
}
f3_audit = {
    "quote_time_log": {
        "n_files": len(glob.glob(os.path.join(ROOT, "research/model_continuous/quote_time_log/log/*.parquet"))),
        "rows": int(qa["rows"]), "tickers": int(qa["tickers"]),
        "et_dates": int(qa["et_dates"]), "snapshot_et_dates": int(qa["snapshot_et_dates"]),
        "rows_excl_nov28_29": int(qa_excl["rows"]), "tickers_excl_nov28_29": int(qa_excl["tickers"]),
        "et_dates_excl_nov28_29": int(qa_excl["et_dates"]),
        "sport_rows": sport_df.to_dict("records"),
        "nfl_series": nfl_series,
        "nfl_prop_series": nfl_prop_series,
    },
    "results_jsonl": {"rows": int(n_res), "yesno_rows": int(n_res_yesno),
                      "nfl_ticker_rows": int(n_res_nfl), "prefixes": res_prefix},
    "global_f3_coverage_gate_15dates_23klegs": bool(qa["et_dates"] >= 15 and qa["tickers"] >= 23000 and n_res_yesno >= 23000),
    "nfl_prop_real_ask_f3_coverage_gate": False,
    "f3_gate_certifiable": False,
    "f3_gate_reason": (
        "quote_time_log has 23 ET dates / 65k tickers globally, but NFL has only "
        "KXNFLGAME/KXNFLSPREAD/KXNFLTOTAL (0 NFL player-prop series) and results.jsonl "
        "has 0 NFL rows; derived 2026 Kalshi RB1/WR1 prop panel covers only 5 ET dates "
        "(Dec 24-28), 16 games, and only 1 settled game (HOU_PHI). No 15+ ET-date settled "
        "NFL RB1/WR1 prop real-ask F3 panel exists."
    ),
    "derived_2026_target_props": f3_pricing,
    "settled_2026_diagnostic": f3_settled,
}
log(f"F3: quote_time_log rows={qa['rows']} tickers={qa['tickers']} et_dates={qa['et_dates']}; "
    f"2026 target rows={len(k26)} band+spread={len(k26_band_spread)} settled_rows={len(k26_bs_set)}")

# ---------------------------------------------------------------------------
# 9. Maker fill-conditional simulation check (CoS-064 Guardrail 3)
# ---------------------------------------------------------------------------
sys.path.insert(0, HERE)
import maker_fill_simulator as mfs
shadow_path = os.path.join(HERE, "fbq404_work/shadow_sim.parquet")
sh = mfs.standardize_shadow_cache(shadow_path)
sport_counts = {str(k): int(v) for k, v in sh["sport"].value_counts().items()}
nfl_sh = sh[sh["sport"].astype(str).str.upper() == "NFL"]
matched_tickers = len(set(sh["ticker"].astype(str)) & set(k26["ticker"].astype(str)))
maker_sim = {
    "shadow_path": "research/freebuff_runs/fbq404_work/shadow_sim.parquet",
    "rows": int(len(sh)), "sport_counts": sport_counts,
    "nfl_rows": int(len(nfl_sh)),
    "slate_dates_total": int(sh["slate_date"].astype(str).nunique()),
    "matched_2026_target_tickers": int(matched_tickers),
    "maker_roi_claim_possible": False,
    "note": ("shadow_sim.parquet has 0 NFL rows and 0 matching 2026 RB1/WR1 target tickers; "
             "no fill-conditional maker ROI or adverse-selection claim is possible. "
             "Raw shadow_quotes.db was not opened (offloaded)."),
}
log(f"maker_sim: rows={len(sh)} sports={sport_counts} nfl_rows={len(nfl_sh)} matched={matched_tickers}")

# ---------------------------------------------------------------------------
# 10. Frozen evaluator + blind recompute on primary OOS selected locks
# ---------------------------------------------------------------------------
import frozen_evaluator as fe
oos_band = pd.concat(oos_primary, ignore_index=True)
sel_rows = oos_band[oos_band["selected"]].copy()
fe_summary = {}
blind_summary = {"result": "NOT_RUN", "blocks": [], "notes": []}
blind_claims = {}
if len(sel_rows) > 0:
    pred = pd.DataFrame({
        "y": sel_rows["y"].astype(float).to_numpy(),
        "date": sel_rows["date_et"].astype(str).to_numpy(),
        "p_market": sel_rows["ask"].astype(float).to_numpy(),
        "p_model": sel_rows["p_model"].astype(float).to_numpy(),
        "gid": sel_rows["gid"].astype(str).to_numpy(),
        "split": "test",
    })
    try:
        pred.to_parquet(TMP_PREDS, index=False)
        colmap_fe = fe.resolve_columns(pred)
        fe_raw = fe.evaluate(pred, colmap_fe, liquidity="taker", fee_series="standard",
                             stake="contract", B=2000)
        fe_summary = {
            "n": int(fe_raw.get("n", 0)),
            "hit_rate": fe_raw.get("hit_rate"),
            "brier_model": fe_raw.get("brier_model"),
            "log_loss": fe_raw.get("log_loss"),
            "brier_ask_price_not_B1": fe_raw.get("brier_market"),
            "brier_skill_vs_ask_price_not_B1": fe_raw.get("brier_skill_vs_market"),
            "ece_10bin": fe_raw.get("ece_10bin"),
            "roi_pre_fee": fe_raw.get("roi_pre_fee"),
            "roi_post_fee": fe_raw.get("roi_post_fee"),
            "roi_post_fee_boot95_row": fe_raw.get("roi_post_fee_boot95_row"),
            "roi_post_fee_boot95_cluster_gid": fe_raw.get("roi_post_fee_boot95_cluster"),
            "p_value_roi_post_fee_le0": fe_raw.get("p_value_roi_post_fee_le0"),
            "cluster_col": fe_raw.get("cluster_col"),
            "n_clusters": fe_raw.get("n_clusters"),
            "stake": fe_raw.get("stake"),
            "note": ("p_market passed to frozen_evaluator is the executable ask (for ROI); "
                     "brier_ask_price_not_B1 is NOT the B1_market_close benchmark; formal B1 "
                     "comparisons are in walk_forward cells."),
        }
        blind_claims = {
            "n": int(fe_raw["n"]),
            "hit_rate": float(fe_raw["hit_rate"]),
            "brier_model": float(fe_raw["brier_model"]),
            "log_loss": float(fe_raw["log_loss"]),
            "roi_pre_fee": float(fe_raw["roi_pre_fee"]),
            "roi_post_fee": float(fe_raw["roi_post_fee"]),
        }
    except Exception:
        if os.path.exists(TMP_PREDS):
            os.remove(TMP_PREDS)
        raise
    log(f"frozen_evaluator selected OOS n={fe_summary.get('n')} brier_model={fe_summary.get('brier_model')} "
        f"roi_post_fee={fe_summary.get('roi_post_fee')}")
else:
    log("frozen_evaluator: 0 selected OOS rows; skipped")

# ---------------------------------------------------------------------------
# 11. Gates, JSON/MD artifacts, 5-line MASTER_FINDINGS append
# ---------------------------------------------------------------------------
def jsonable(o):
    if isinstance(o, dict):
        return {str(k): jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [jsonable(v) for v in o]
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        f = float(o)
        return None if (not np.isfinite(f)) else f
    if isinstance(o, (pd.Timestamp,)):
        return o.isoformat()
    if o is pd.NaT:
        return None
    return o


def write_json(obj):
    with open(OUT_JSON, "w") as fh:
        json.dump(jsonable(obj), fh, indent=2, allow_nan=False)


attd_sig_cells = [c for c in attd_cells if c.get("q_bh", 1.0) <= 0.05 and c["effect"] is not None and
                  c["effect"] > 0 and c["ci95"][0] is not None and c["ci95"][0] > 0]
f3_roi_positive_gate = False  # F3 coverage gate not certifiable: 1 settled game, 5 ET dates
f3_gate_certifiable = bool(f3_audit["f3_gate_certifiable"])
deployable_fix = bool(hist_b1_beats_f1_f2)
edge = bool(hist_b1_beats_f1_f2 and f3_gate_certifiable and f3_roi_positive_gate)
verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable_fix else "NO EDGE")

hist_band = hist_all[(hist_all["ask"] >= 0.35) & (hist_all["ask"] <= 0.70)]
feature_cov = {}
for season in (2023, 2024, 2025, 2026):
    sub = panel[panel["nfl_season"] == season]
    feature_cov[str(season)] = {
        c: float(as_num(sub[c]).notna().mean()) if c in sub.columns else 0.0
        for c in ["opp_rs_scratch_share", "opp_cb1_scratch", "opp_rs_expected_cnt",
                  "opp_rush_epa_pa_prior", "opp_pass_epa_pd_prior", "opp_box_mean_prior",
                  "opp_lane"] if c in sub.columns
    }
    feature_cov[str(season)].update({
        "shock_known_rate": float(as_num(sub["shock_known"]).mean()) if "shock_known" in sub.columns else 0.0,
    })
result = {
    "study_id": "FBQ-542",
    "title": "NFL T-90 Game-Day Inactive Shock — Opponent Run-Stuffer (NT/DT/MLB) & Shadow-CB1 Scratches -> RB1 Rush-Yds, Goal-Line ATTD & WR1 Rec-Yds YES (35-70c)",
    "generated_utc": pd.Timestamp.now(tz="UTC").isoformat(),
    "verdict": verdict,
    "gates": {
        "b1_market_close_required": True,
        "hist_b1_beats_f1_f2_both_metrics_both_clusters_bh_q05": hist_b1_beats_f1_f2,
        "strict_variant_pass": strict_variant_pass,
        "strict_variant_pass_by_target": strict_variant_pass_by_target,
        "hist_significant_cells_bh_q05": int(len(hist_sig_cells)),
        "selection_significant_cells_bh_q05": int(len(sel_sig_cells)),
        "f3_real_ask_coverage_gate": f3_gate_certifiable,
        "f3_roi_positive_gate": f3_roi_positive_gate,
        "attd_real_market_benchmark_available": False,
        "attd_gate_eligible": False,
        "maker_sim_gate_eligible": False,
        "deployable_fix": deployable_fix,
        "edge": edge,
        "verdict": verdict,
        "reason": ("No RB1 rush-yds / WR1 rec-yds shock model strictly beats B1_market_close "
                   "OOS on F1 & F2 Brier/log-loss with clustered 95% CI > 0 and BH q<=0.05, and "
                   "certifiable 15+ ET-date settled Dec-2026 NFL RB1/WR1 prop real-ask F3 "
                   "coverage does not exist in allowed inputs. ATTD has zero real market prices."),
    },
    "guards": {
        "research_only": True,
        "live_wiring": False,
        "sqlite_opened": [],
        "translated_main_fair_used": 0,
        "translated_columns_present": [c for c in panel.columns if "translated" in c.lower()],
        "historical_ask": "book_2023_2025 real-vig ask = 1/over_decimal; benchmark market_p = consensus_main fair",
        "f3_ask": "derived kalshi_2026 real yes_ask; benchmark market_p = (yes_bid+yes_ask)/2; spread<=0.05",
        "et_slate_dates": "historical clean dates are ET game dates; quote_time_log game_start_utc converted to America/New_York",
        "nov_28_29_2026_rows_in_model_panels": int(panel["date_et"].isin(["2026-11-28", "2026-11-29"]).sum()),
        "historical_calendar_nov_28_29_rows_2023_2025_retained": int(
            panel[panel["nfl_season"].isin([2023, 2024, 2025])]["date_et"].str[5:10].isin(["11-28", "11-29"]).sum()),
        "exact_taker_fee": "ceil(0.07*C*P*(1-P)*100)/100, one-contract capital-weighted ROI, DNP excluded on settled F3",
        "bootstrap_B": B_BOOT,
        "bootstrap_clusters": ["gid", "ET date"],
        "multiplicity": ["BH", "Holm"],
        "shock_definition": ("T-90 game-day inactive/scratch proxy: expected defensive starter (prior 4-game mean "
                             "defense_pct>=0.45, played in last 3 team games) with zero defensive snaps / absent "
                             "from current-game snap counts. Run-stuffer=NT/DT/MLB/ILB; shadow-CB1=top prior CB by "
                             "defense_pct (proxy). No timestamped inactive feed exists for 2023-2025 in allowed inputs; "
                             "2026 week-16 games had no snap-count/INA realization at run time."),
    },
    "coverage": {
        "panel_rows_total": int(len(panel)),
        "panel_rows_by_season": {str(k): int(v) for k, v in panel["nfl_season"].value_counts().sort_index().items()},
        "panel_rows_by_target": {str(k): int(v) for k, v in panel["target_family"].value_counts().items()},
        "source_counts": {str(k): int(v) for k, v in panel["source"].astype(str).value_counts().items()},
        "hist_real_vig_rows": int(len(hist_all)),
        "hist_real_vig_by_target": {str(k): int(v) for k, v in hist_all["target_family"].value_counts().items()},
        "hist_band_35_70_rows": int(len(hist_band)),
        "hist_band_35_70_by_target": {str(k): int(v) for k, v in hist_band["target_family"].value_counts().items()},
        "hist_band_by_season_target": {
            f"{s}|{t}": int(len(hist_band[(hist_band["nfl_season"] == s) & (hist_band["target_family"] == t)]))
            for s in (2023, 2024, 2025) for t in TARGETS},
        "hist_band_games": int(hist_band["gid"].nunique()),
        "hist_band_dates": int(hist_band["date_et"].nunique()),
        "hist_band_ask_mean": float(as_num(hist_band["ask"]).mean()),
        "hist_band_market_p_mean": float(as_num(hist_band["market_p"]).mean()),
        "hist_band_vig_mean": float(as_num(hist_band["vig"]).mean()),
        "feature_coverage_by_season": feature_cov,
        "roster_ina_validation_2026": ro_ina_val,
    },
    "walk_forward": fold_summaries,
    "formal_cells": formal_cells,
    "attd_diagnostic": {"summary": attd_summary, "cells": attd_cells,
                        "hou_phi_2026_wk16": attd_2026_rows,
                        "note": ("No real ATTD market prices exist in allowed inputs (odds_hist NFL props are "
                                 "only rec yds/receptions/rush yds; clean parquet has no ATTD; quote_time_log "
                                 "NFL series are only KXNFLGAME/SPREAD/TOTAL; results.jsonl has 0 NFL rows). "
                                 "ATTD is diagnostic vs train base rate only; never a B1_market_close claim.")},
    "f3_audit": f3_audit,
    "maker_sim": maker_sim,
    "frozen_evaluator": fe_summary,
    "blind_recompute_claims": blind_claims,
    "blind_recompute": blind_summary,
    "artifacts": {
        "script": "research/freebuff_runs/fbq542_ap20261225_0420_nfl_t90_inactive_run_stuffer_shadow_cb1.py",
        "report": "research/freebuff_runs/fbq542_ap20261225_0420_nfl_t90_inactive_run_stuffer_shadow_cb1.md",
        "metrics": "research/freebuff_runs/fbq542_ap20261225_0420_nfl_t90_inactive_run_stuffer_shadow_cb1.json",
        "master_findings_append": "research/freebuff_runs/MASTER_FINDINGS.md",
    },
    "limitations": [
        "ATTD has zero real market prices in allowed local inputs; cannot satisfy the mandatory B1_market_close/real-ask benchmark gate.",
        "No timestamped T-90 inactive feed exists for 2023-2025 seasons in allowed local inputs; game-day defensive scratches are proxied by expected-starter absence from current-game snap counts (zero defensive snaps). 2026 roster INA weeks 1-15 validate the proxy (INA players have zero defensive snaps).",
        "Shadow-CB1 is proxied by the defense's top prior CB by defensive snap share; no player-level shadow coverage assignment data exists locally.",
        "F3 NFL RB1/WR1 prop real-ask coverage is only 5 ET dates Dec 24-28 (16 games) with 1 settled game (HOU_PHI), not 15+ ET dates; quote_time_log has 0 NFL player-prop series and results.jsonl has 0 NFL rows. F3 gate cannot certify.",
        "2026 week-16 rows have no current-game snap-count/inactive realization; shock features are 0/unknown for 2026 (shock_known=0).",
        "shadow_sim.parquet contains 0 NFL rows; maker simulation and adverse-selection claims cannot be evaluated.",
        "Frozen evaluator p_market was supplied as executable ask for ROI replication; its brier_market field is ask-price Brier, not B1_market_close. Formal B1 comparisons are in walk_forward cells.",
    ],
}

# Provisional JSON needed as --claimed input for blind_recompute.
write_json(result)
if len(sel_rows) > 0 and os.path.exists(TMP_PREDS):
    try:
        proc = subprocess.run([sys.executable, os.path.join(HERE, "blind_recompute.py"),
                               "--preds", TMP_PREDS, "--claimed", OUT_JSON,
                               "--claims-path", "blind_recompute_claims",
                               "--stake", "contract", "--json"],
                              cwd=ROOT, capture_output=True, text=True)
        try:
            br = json.loads(proc.stdout)
        except Exception:
            br = {"result": "PARSE_ERROR", "returncode": proc.returncode,
                  "stdout": proc.stdout[-1500:], "stderr": proc.stderr[-1500:]}
        blind_summary = {
            "result": br.get("result"), "returncode": proc.returncode,
            "n_recomputed": br.get("n_recomputed"),
            "split": br.get("split"),
            "comparisons": [{k: c.get(k) for k in ("metric", "claimed", "recomputed", "status", "diff")}
                            for c in br.get("comparisons", [])],
            "blocks": br.get("blocks", []), "notes": br.get("notes", []),
        }
    finally:
        if os.path.exists(TMP_PREDS):
            os.remove(TMP_PREDS)
result["blind_recompute"] = blind_summary
write_json(result)
log(f"blind_recompute result={blind_summary.get('result')} blocks={blind_summary.get('blocks')}")

# ---------------------------------------------------------------------------
# 12. Markdown report
# ---------------------------------------------------------------------------
def fnum(x, nd=5):
    if x is None:
        return "n/a"
    try:
        if not np.isfinite(float(x)):
            return "n/a"
    except Exception:
        return "n/a"
    return f"{float(x):.{nd}f}"


def fpct(x):
    if x is None:
        return "n/a"
    try:
        if not np.isfinite(float(x)):
            return "n/a"
    except Exception:
        return "n/a"
    return f"{100.0 * float(x):+.2f}%"


L = []
L.append("# FBQ-542: NFL T-90 Game-Day Inactive Shock — Opponent Run-Stuffer (NT/DT/MLB) & Shadow-CB1 Scratches -> RB1 Rush-Yds, Goal-Line ATTD & WR1 Rec-Yds YES (35-70c)")
L.append("")
L.append(f"**Verdict: {verdict}**  (EDGE={edge}, DEPLOYABLE FIX={deployable_fix}; research only, zero live wiring)")
L.append("")
L.append("## Pass/Fail Gate")
L.append("")
L.append("| Gate | Result | Evidence |")
L.append("|---|---|---|")
L.append(f"| Beats `B1_market_close` F1 & F2 OOS Brier/log-loss (CI, BH q<=0.05) | **{hist_b1_beats_f1_f2}** | strict variants {strict_variant_pass}; hist significant cells={len(hist_sig_cells)}/{len([c for c in formal_cells if c['family']=='hist_b1'])} |")
L.append(f"| Positive net-of-fee real-ask taker ROI on 15+ ET-date Dec-2026 F3 (CI>0, BH q<=0.05) | **False** | F3 certifiable=False; 0 NFL prop series in quote_time_log; 1 settled 2026 game |")
L.append("| ATTD benchmark vs B1/real ask | **Not eligible** | 0 real ATTD market prices in allowed inputs |")
L.append("| Fill-conditional maker adverse-selection reduction | **Not eligible** | shadow_sim NFL rows=0, matched tickers=0 |")
L.append(f"| **Final verdict** | **{verdict}** | formal cells={len(formal_cells)}, BH q<=0.05={int(np.sum(q_bh<=0.05))}, Holm q<=0.05={int(np.sum(q_holm<=0.05))} |")
L.append("")
L.append("## Coverage & Guardrails")
L.append("")
L.append(f"- Panel rows: {len(panel)} (RB1 rush={int((panel.target_family=='rb1_rush').sum())}, WR1 rec={int((panel.target_family=='wr1_rec').sum())}); historical real-vig rows={len(hist_all)}, 35-70c band rows={len(hist_band)} across {hist_band['gid'].nunique()} games and {hist_band['date_et'].nunique()} ET dates.")
L.append(f"- Band by season|target: {result['coverage']['hist_band_by_season_target']}.")
L.append(f"- Historical asks are real-vig `1/over_decimal`; `market_p` is real-vig consensus main; `translated_main_fair` used=0 (columns present: {result['guards']['translated_columns_present']}).")
L.append("- F1: train 2023 -> test 2024; F2: train 2023-24 -> test 2025; zero gid overlap in all folds/targets. Band mean ask=" + fnum(result['coverage']['hist_band_ask_mean'], 4) + ", mean market_p=" + fnum(result['coverage']['hist_band_market_p_mean'], 4) + ", mean vig=" + fnum(result['coverage']['hist_band_vig_mean'], 4) + ".")
L.append("- Exact one-contract taker fee `ceil(0.07*P*(1-P)*100)/100`; B=2000 cluster bootstrap by gid and ET date; BH+Holm over all formal cells; Nov 28-29 2026 excluded (model-panel rows=0). Historical 2023-2025 calendar Nov 28/29 games retained.")
L.append("- SQLite opened: none (derived parquet/csv only). Shock proxy validated against 2026 roster INA: " + str(ro_ina_val) + ".")
L.append("- Feature coverage by season: " + json.dumps(feature_cov) + ".")
L.append("")
L.append("## F1/F2 Out-of-Sample vs `B1_market_close` (35-70c Hidden Locks)")
L.append("")
L.append("- `delta = B1 - model`; positive is better. Models: M_PLATT (market logit only), M_CLEAN (clean lags), M_SHOCK (+ T-90 defensive scratch features + prior defensive matchup), M_FULL (+ creative t2735u interactions), M_LGBM (anchored LightGBM over logit market), M_HURDLE (Hurdle-Gamma residual over logit market).")
L.append("- Hidden Lock selection: `p_model >= ask + exact taker fee`; ROI is one-contract post-fee capital-weighted.")
L.append("")
L.append("| Fold | Target | Variant | n | Brier mkt | Brier mod | dBrier | CI gid | q gid | CI date | q date | dLL gid | q gid | dLL date | q date |")
L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for fold in ("F1", "F2"):
    for tfam in TARGETS:
        for v in VARIANT_ORDER:
            cb = cget("hist_b1", fold, tfam, v, "brier", "gid")
            cbd = cget("hist_b1", fold, tfam, v, "brier", "date_et")
            cl = cget("hist_b1", fold, tfam, v, "logloss", "gid")
            cld = cget("hist_b1", fold, tfam, v, "logloss", "date_et")
            if cb is None:
                continue
            L.append(f"| {fold} | {tfam} | {v} | {cb['n']} | {fnum(cb['market_metric'])} | {fnum(cb['model_metric'])} | "
                     f"{cb['effect']:+.5f} | [{fnum(cb['ci95'][0])}, {fnum(cb['ci95'][1])}] | {cb['q_bh']:.3f} | "
                     f"[{fnum(cbd['ci95'][0])}, {fnum(cbd['ci95'][1])}] | {cbd['q_bh']:.3f} | "
                     f"{cl['effect']:+.5f} | {cl['q_bh']:.3f} | {cld['effect']:+.5f} | {cld['q_bh']:.3f} |")
L.append("")
L.append("### Hidden Lock Selection ROI (post-fee, one contract)")
L.append("")
L.append("| Fold | Target | Variant | n sel | hit sel | ROI | CI gid | p gid | q gid | CI date | p date | q date |")
L.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
for fold in ("F1", "F2"):
    for tfam in TARGETS:
        for v in VARIANT_ORDER:
            cg = cget("selection_roi", fold, tfam, v, "roi_post_fee_1contract", "gid")
            cd = cget("selection_roi", fold, tfam, v, "roi_post_fee_1contract", "date_et")
            if cg is None:
                continue
            L.append(f"| {fold} | {tfam} | {v} | {cg['n_selected']} | {fnum(cg['hit_rate_selected'], 3)} | {fpct(cg['effect'])} | "
                     f"[{fpct(cg['ci95'][0])}, {fpct(cg['ci95'][1])}] | {cg['p_one_sided']:.4f} | {cg['q_bh']:.3f} | "
                     f"[{fpct(cd['ci95'][0])}, {fpct(cd['ci95'][1])}] | {cd['p_one_sided']:.4f} | {cd['q_bh']:.3f} |")
L.append("")
L.append(f"Formal cells: {len(formal_cells)} total (hist_b1 + selection_roi); BH q<=0.05={int(np.sum(q_bh<=0.05))}, Holm q<=0.05={int(np.sum(q_holm<=0.05))}. Strict F1&F2 both-target/both-metric/both-cluster BH pass: {hist_b1_beats_f1_f2}.")
L.append("")
L.append("## Goal-Line RB ATTD Diagnostic (No Real Market Baseline Available)")
L.append("")
L.append("- " + result['attd_diagnostic']['note'])
for fold in ("F1", "F2"):
    s = attd_summary.get(fold, {})
    L.append(f"- {fold}: train n={s.get('n_train')} test n={s.get('n_test')} train TD rate={fnum(s.get('train_td_rate'),4)} test TD rate={fnum(s.get('test_td_rate'),4)} Brier base={fnum(s.get('brier_base_rate'))} model={fnum(s.get('brier_model'))} dBrier={fnum(s.get('delta_brier'))} dLL={fnum(s.get('delta_logloss'))}.")
L.append(f"- ATTD diagnostic cells with BH q<=0.05 and CI>0: {len(attd_sig_cells)} of {len(attd_cells)} (not gate-eligible). 2026 week-16 HOU_PHI goal-line RB rows: {len(attd_2026_rows)}.")
L.append("")
L.append("## F3 Dec-2026 Real-Ask Audit & 2026 RB1/WR1 Diagnostic")
L.append("")
L.append(f"- Global `quote_time_log`: {f3_audit['quote_time_log']['rows']:,} rows, {f3_audit['quote_time_log']['tickers']:,} tickers, {f3_audit['quote_time_log']['et_dates']} ET dates ({f3_audit['quote_time_log']['n_files']} files); excl Nov 28-29: {f3_audit['quote_time_log']['rows_excl_nov28_29']:,} rows/{f3_audit['quote_time_log']['et_dates_excl_nov28_29']} ET dates.")
L.append(f"- NFL in `quote_time_log`: series {[r.get('series') for r in nfl_series]} ({sum(int(r.get('rows',0)) for r in nfl_series):,} rows), NFL prop series={nfl_prop_series}; `results.jsonl`: {n_res:,} rows, {n_res_yesno:,} yes/no, 0 NFL rows (nfl_ticker_rows={n_res_nfl}).")
L.append(f"- Derived 2026 Kalshi RB1/WR1 real asks: {f3_pricing['target_rows_all_2026']} rows, {f3_pricing['et_dates']} ET dates {f3_pricing['dates_list']}, {f3_pricing['games']} games, pregame_ok={f3_pricing['pregame_ok_rows']}, spread<=0.05 rows={f3_pricing['spread_le_0_05_rows']}, band 35-70c rows={f3_pricing['band_35_70_rows']}, band+spread rows={f3_pricing['band_and_spread_le_0_05_rows']} ({f3_pricing['band_and_spread_games']} games).")
L.append(f"- **F3 certifiable gate=False**: no 15+ ET-date settled NFL RB1/WR1 prop real-ask panel exists. Settled HOU_PHI (2026-12-24) diagnostic: n={f3_settled.get('n_band_spread_played_rows', 0)}, hit={fnum(f3_settled.get('hit_rate'), 3)}, Brier mid={fnum(f3_settled.get('brier_mid'))}, Brier model={fnum(f3_settled.get('brier_model'))}, n_selected={f3_settled.get('n_selected', 0)}, ROI selected={fpct(f3_settled.get('roi_post_fee_1contract_selected'))} (diagnostic only, n small).")
L.append("")
L.append("## Maker Fill-Conditional Simulation Check (CoS-064 Guardrail 3)")
L.append("")
L.append(f"- `shadow_sim.parquet`: {maker_sim['rows']} rows, sport counts {maker_sim['sport_counts']}, NFL rows={maker_sim['nfl_rows']}, matched 2026 target tickers={maker_sim['matched_2026_target_tickers']}; `slate_dates_total`={maker_sim['slate_dates_total']}. No maker ROI/adverse-selection claim possible; raw `shadow_quotes.db` not opened.")
L.append("")
L.append("## Frozen Evaluator & Blind Recompute (Primary OOS Selected Locks)")
L.append("")
if fe_summary:
    L.append(f"- `frozen_evaluator.py` on M_FULL pooled F1+F2 selected OOS locks: n={fe_summary.get('n')}, hit_rate={fnum(fe_summary.get('hit_rate'),4)}, brier_model={fnum(fe_summary.get('brier_model'))}, log_loss={fnum(fe_summary.get('log_loss'))}, ece_10bin={fnum(fe_summary.get('ece_10bin'))}, roi_pre_fee={fpct(fe_summary.get('roi_pre_fee'))}, roi_post_fee={fpct(fe_summary.get('roi_post_fee'))}, cluster95_gid={fe_summary.get('roi_post_fee_boot95_cluster_gid')}.")
    L.append(f"- `blind_recompute.py` claims path `blind_recompute_claims`: result=**{blind_summary.get('result')}**, n_recomputed={blind_summary.get('n_recomputed')}, blocks={blind_summary.get('blocks')}, comparisons={[(c.get('metric'), c.get('status')) for c in blind_summary.get('comparisons', [])] }.")
else:
    L.append("- No selected OOS locks; frozen evaluator / blind recompute not applicable.")
L.append("- Temp OOS prediction parquet deleted after evaluation; no intermediate prediction dumps remain.")
L.append("")
L.append("## Limitations")
L.append("")
for lim in result["limitations"]:
    L.append(f"- {lim}")
L.append("")
L.append("## Artifacts")
L.append("")
L.append("- `research/freebuff_runs/fbq542_ap20261225_0420_nfl_t90_inactive_run_stuffer_shadow_cb1.py`")
L.append("- `research/freebuff_runs/fbq542_ap20261225_0420_nfl_t90_inactive_run_stuffer_shadow_cb1.json`")
L.append("- `research/freebuff_runs/fbq542_ap20261225_0420_nfl_t90_inactive_run_stuffer_shadow_cb1.md`")
L.append("- Appended 5-line verified summary to `research/freebuff_runs/MASTER_FINDINGS.md`.")
with open(OUT_MD, "w") as fh:
    fh.write("\n".join(L) + "\n")
log(f"wrote report {OUT_MD}")

# Append 5-line verified summary to MASTER_FINDINGS.md (only if marker absent)
try:
    with open(MASTER, "r") as fh:
        existing = fh.read()
except Exception:
    existing = ""
if "FBQ-542 verified summary" not in existing:
    best_b = max([c for c in formal_cells if c["family"] == "hist_b1" and c["metric"] == "brier"],
                 key=lambda c: c["effect"] if c["effect"] is not None else -9)
    summ = [
        "## FBQ-542 verified summary (2026-12-25)",
        f"1. **Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE FIX={deployable_fix}; formal={len(formal_cells)}, BH q<=0.05={int(np.sum(q_bh<=0.05))}, Holm q<=0.05={int(np.sum(q_holm<=0.05))}; B=2000 gid/ET-date clustered bootstrap; zero translated_main_fair rows).",
        f"2. **Data/guardrails:** RB1 rush-yds rows={int((panel.target_family=='rb1_rush').sum())}, WR1 rec-yds rows={int((panel.target_family=='wr1_rec').sum())}; historical real-vig rows={len(hist_all)} (35-70c band={len(hist_band)}, {hist_band['gid'].nunique()} games/{hist_band['date_et'].nunique()} dates); F1 2023->2024 and F2 2023-24->2025 zero gid overlap; T-90 defensive scratch proxy from current-game snap absence (expected starters prior 4-game defense_pct>=0.45; NT/DT/MLB/ILB run-stuffers, top prior CB shadow-CB1); 2026 roster INA validated; SQLite opened=none.",
        f"3. **F1/F2 OOS vs B1_market_close:** hist_score_pass={hist_b1_beats_f1_f2}; strict variant pass={strict_variant_pass}; best Brier delta cell={best_b['effect']:+.5f} ({best_b['fold']}|{best_b['target']}|{best_b['variant']}|{best_b['cluster']}, q={best_b['q_bh']:.3f}); M_FULL selected OOS locks n={len(sel_rows)}, post-fee ROI={fpct(fe_summary.get('roi_post_fee'))}.",
        f"4. **F3 Dec-2026, ATTD & maker:** global quote_time_log={f3_audit['quote_time_log']['tickers']:,} tickers/{f3_audit['quote_time_log']['et_dates']} ET dates, results={n_res:,} rows, but 0 NFL prop series/0 NFL results; derived 2026 Kalshi target props={f3_pricing['target_rows_all_2026']} rows/{f3_pricing['et_dates']} ET dates (band+spread={f3_pricing['band_and_spread_le_0_05_rows']}), 1 settled HOU_PHI game n={f3_settled.get('n_band_spread_played_rows',0)} -> F3 gate=False; ATTD market benchmark unavailable (0 real ATTD prices, diagnostic only); shadow_sim NFL rows=0 matched=0 -> no maker claim.",
        f"5. **Artifacts/guardrails:** `fbq542_ap20261225_0420_nfl_t90_inactive_run_stuffer_shadow_cb1.py`, `.json`, `.md`; frozen_evaluator ran (selected OOS n={fe_summary.get('n')}, brier_model={fnum(fe_summary.get('brier_model'))}, roi_post_fee={fpct(fe_summary.get('roi_post_fee'))}); blind_recompute={blind_summary.get('result')}; temp prediction dumps deleted; research only, zero live wiring/API/secrets/bets/git commit/push.",
    ]
    with open(MASTER, "a") as fh:
        fh.write("\n" + "\n".join(summ) + "\n")
    log("appended 5-line FBQ-542 summary to MASTER_FINDINGS.md")
else:
    log("MASTER_FINDINGS.md already has FBQ-542 marker; skipped append")

# Final disk hygiene: remove any temp predictions file
if os.path.exists(TMP_PREDS):
    os.remove(TMP_PREDS)
log(f"DONE verdict={verdict} json={OUT_JSON} md={OUT_MD}")
