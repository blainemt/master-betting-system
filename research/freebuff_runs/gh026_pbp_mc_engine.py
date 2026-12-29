#!/usr/bin/env python3
"""GH-026 sharded PBP drive/play Monte Carlo engine (Agent37 worker).

For each assigned same-game NFL candidate game:
  * Build deterministic 2-4 leg same-game candidates (distinct players) from real-vig
    book_contract legs (fs_parlay_scored_nfl via gh026_legs_enriched).
  * Compute strictly pregame player usage shares and team context from nflfastR PBP
    (2018-2025) using dates < target game date only.
  * Build a training-season historical drive/play template library (seasons strictly
    before the target game season) and condition drive draws on a win-probability model
    (nflfastR WP) plus team prior EPA/play, CPOE, xYAC and pass rate.
  * Simulate B vectorized games per target game: alternate drives, sample drive templates
    matched to simulated game-state WP, allocate completed pass targets and rush attempts
    to prop-panel players via Dirichlet-smoothed usage CDFs; accumulate receptions,
    receiving yards, rushing yards.
  * Convert simulated player-market stats to uniform rank copulas and calibrate each leg
    marginal to the posted real-vig fair probability; joint MC probability is the mean
    product of calibrated leg events across draws.
Outputs one compact parquet per shard (no raw prediction dumps retained in final study).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
INPUT_DIR = Path(os.environ.get("AGENT37_INPUT_DIR", str(HERE / "gh026_work" / "agent_inputs")))
OUTPUT_DIR = Path(os.environ.get("AGENT37_OUTPUT_DIR", str(HERE / "gh026_work" / "smoke_output")))
SHARD_INDEX = int(os.environ.get("AGENT37_SHARD_INDEX", "0"))
SHARD_COUNT = int(os.environ.get("AGENT37_SHARD_COUNT", "1"))

MAXP = 24
MAX_DRIVES = 44
MARKET_CODES = {"player_receptions": "REC", "player_reception_yds": "RY", "player_rush_yds": "RU"}
MARKET_IDX = {"player_receptions": 0, "player_reception_yds": 1, "player_rush_yds": 2}
POS_PRIOR = {
    "TGT": {"WR": 0.16, "TE": 0.10, "RB": 0.07, "QB": 0.02},
    "DEEP": {"WR": 0.15, "TE": 0.07, "RB": 0.05, "QB": 0.01},
    "SHORT": {"WR": 0.15, "TE": 0.11, "RB": 0.08, "QB": 0.02},
    "RUSH": {"RB": 0.35, "QB": 0.08, "WR": 0.02, "TE": 0.01},
}
ALPHA = {"TGT": 30.0, "DEEP": 15.0, "SHORT": 20.0, "RUSH": 20.0}


def log(msg):
    print(f"[GH026 shard {SHARD_INDEX}/{SHARD_COUNT}] {msg}", flush=True)


def stable_seed(*parts):
    h = hashlib.sha256("|".join(str(p) for p in parts).encode()).hexdigest()[:8]
    return int(h, 16) % (2**31 - 1)


def find_input(name):
    p = INPUT_DIR / name
    if p.exists():
        return p
    hits = sorted(INPUT_DIR.rglob(name))
    if not hits:
        raise FileNotFoundError(f"{name} not found under {INPUT_DIR}")
    return hits[0]


def load_inputs():
    drv = pd.read_parquet(find_input("pbp_drives_2018_2025.parquet"))
    sp = pd.read_parquet(find_input("pbp_skill_plays_2018_2025.parquet"))
    pg = pd.read_parquet(find_input("pbp_player_games_2018_2025.parquet"))
    tg = pd.read_parquet(find_input("pbp_team_games_2018_2025.parquet"))
    legs = pd.read_parquet(find_input("gh026_legs_enriched.parquet"))
    return drv, sp, pg, tg, legs


def compute_team_prior(tg):
    """Strictly-prior weighted team efficiency/pass-rate features per (game_id, team)."""
    tg = tg.sort_values(["team", "game_date"]).reset_index(drop=True)
    league = {
        "pass_rate": float(tg["team_pass_rate"].mean()),
        "epa": float(tg["epa_mean"].mean()),
        "cpoe": float(tg["cpoe_mean"].mean()),
        "xyac": float(tg["xyac_mean"].mean()),
    }
    out = np.zeros((len(tg), 5), dtype=float)  # pass, epa, cpoe, xyac, n_prior
    dates = pd.to_datetime(tg["game_date"])
    for team, idx in tg.groupby("team").groups.items():
        idx = np.asarray(list(idx))
        order = np.argsort(dates.iloc[idx].values)
        idx = idx[order]
        d = dates.iloc[idx].values.astype("datetime64[D]")
        vals = tg.iloc[idx][["team_pass_rate", "epa_mean", "cpoe_mean", "xyac_mean"]].to_numpy(float)
        n = len(idx)
        for i in range(n):
            if i == 0:
                out[idx[i]] = [league["pass_rate"], league["epa"], league["cpoe"], league["xyac"], 0.0]
                continue
            days = (d[i] - d[:i]).astype(int)
            w = np.exp(-days / 120.0)
            sw = w.sum()
            if sw <= 0:
                out[idx[i]] = [league["pass_rate"], league["epa"], league["cpoe"], league["xyac"], 0.0]
                continue
            v = np.nanmean(vals[:i] * w[:, None] / sw, axis=0)
            v = np.where(np.isfinite(v), v, [league["pass_rate"], league["epa"], league["cpoe"], league["xyac"]])
            out[idx[i]] = [v[0], v[1], v[2], v[3], float(i)]
    prior = pd.DataFrame({
        "game_id": tg["game_id"].values, "team": tg["team"].values,
        "prior_pass": out[:, 0], "prior_epa": out[:, 1],
        "prior_cpoe": out[:, 2], "prior_xyac": out[:, 3], "prior_games": out[:, 4],
    })
    return prior, league


def build_library(drv, sp, tg, prior, season_cut, max_seasons_back=None):
    """Build padded drive/play template arrays from seasons strictly before season_cut."""
    seasons = sorted(int(s) for s in drv["season"].unique() if int(s) < season_cut)
    if max_seasons_back:
        seasons = seasons[-max_seasons_back:]
    d = drv[drv["season"].isin(seasons)].reset_index(drop=True)
    s = sp[sp["season"].isin(seasons)].copy()
    # attach team prior features by (game_id, posteam)
    psub = prior.rename(columns={"team": "posteam"})
    d = d.merge(psub, on=["game_id", "posteam"], how="left")
    lg = prior[["prior_pass", "prior_epa", "prior_cpoe", "prior_xyac"]].median()
    for c in ["prior_pass", "prior_epa", "prior_cpoe", "prior_xyac"]:
        d[c] = pd.to_numeric(d[c], errors="coerce").fillna(float(lg[c]))
    d["wp_bin"] = np.clip(np.floor(d["wp_start"].astype(float) * 10.0).astype(int), 0, 9)
    # padded skill plays
    nd = len(d)
    kind = np.zeros((nd, MAXP), dtype=np.int8)
    comp = np.zeros((nd, MAXP), dtype=np.int8)
    deep = np.zeros((nd, MAXP), dtype=np.int8)
    yards = np.zeros((nd, MAXP), dtype=np.float32)
    dpos = {did: i for i, did in enumerate(d["drive_id"].values)}
    if len(s):
        s = s[s["drive_id"].isin(dpos)].copy()
        s = s.sort_values(["drive_id", "play_id"]).reset_index(drop=True)
        s["slot"] = s.groupby("drive_id").cumcount()
        s = s[s["slot"] < MAXP]
        row = s["drive_id"].map(dpos).to_numpy(int)
        col = s["slot"].to_numpy(int)
        kind[row, col] = s["kind"].to_numpy(np.int8)
        comp[row, col] = np.nan_to_num(s["complete"].to_numpy(np.float64)).astype(np.int8)
        deep[row, col] = np.nan_to_num(s["deep"].to_numpy(np.float64)).astype(np.int8)
        yards[row, col] = np.nan_to_num(s["yards"].to_numpy(np.float64)).astype(np.float32)
    # WP model (OLS on logit WP) fit on this training library only
    sd = np.nan_to_num(d["start_score_diff"].to_numpy(float), nan=0.0)
    tf = np.clip(np.nan_to_num(d["start_gsc"].to_numpy(float), nan=3600.0) / 3600.0, 0.0, 1.0)
    imp = np.nan_to_num(d["implied_total"].to_numpy(float), nan=22.0)
    wp = np.clip(d["wp_start"].to_numpy(float), 0.02, 0.98)
    y = np.log(wp / (1.0 - wp))
    X = np.column_stack([np.ones(nd), sd, tf, sd * tf, imp - 22.0])
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    pred = 1.0 / (1.0 + np.exp(-np.clip(X @ beta, -20, 20)))
    r2 = float(1.0 - np.sum((wp - pred) ** 2) / max(1e-9, np.sum((wp - wp.mean()) ** 2)))
    # time scale so simulated game clock sums to 3600s
    game_sums = d.groupby("game_id")["time_consumed"].sum()
    mean_sum = float(game_sums.mean()) if len(game_sums) else 3600.0
    time_factor = float(np.clip(3600.0 / max(mean_sum, 1.0), 0.8, 1.3))
    lib = {
        "seasons": seasons,
        "n_drives": nd,
        "wp_bin": d["wp_bin"].to_numpy(int),
        "implied": d["implied_total"].to_numpy(float),
        "prior_pass": d["prior_pass"].to_numpy(float),
        "prior_epa": d["prior_epa"].to_numpy(float),
        "prior_cpoe": d["prior_cpoe"].to_numpy(float),
        "prior_xyac": d["prior_xyac"].to_numpy(float),
        "wp_start": d["wp_start"].to_numpy(float),
        "time": d["time_consumed"].to_numpy(float),
        "off_points": np.clip(d["off_points"].to_numpy(float), 0.0, 14.0),
        "def_points": np.clip(d["def_points"].to_numpy(float), 0.0, 14.0),
        "kind": kind, "complete": comp, "deep": deep, "yards": yards,
        "wp_beta": beta, "wp_r2": r2, "time_factor": time_factor,
        "mean_time_sum": mean_sum,
    }
    log(f"library season<{season_cut}: seasons={seasons} drives={nd} wp_r2={r2:.3f} time_factor={time_factor:.3f}")
    return lib


def team_pools(lib, target_ctx):
    """Per-team context: weighted drive index pools/CDFs for 10 WP bins."""
    bins = lib["wp_bin"]
    imp = lib["implied"]
    pp = lib["prior_pass"]
    pe = lib["prior_epa"]
    pc = lib["prior_cpoe"]
    px = lib["prior_xyac"]
    tout = []
    for b in range(10):
        pool = np.where(bins == b)[0]
        if len(pool) == 0:
            pool = np.arange(lib["n_drives"])
        w = np.exp(
            -((imp[pool] - target_ctx["implied"]) / 5.0) ** 2
            - ((pp[pool] - target_ctx["pass"]) / 0.08) ** 2
            - ((pe[pool] - target_ctx["epa"]) / 0.10) ** 2
            - ((pc[pool] - target_ctx["cpoe"]) / 0.10) ** 2
            - ((px[pool] - target_ctx["xyac"]) / 1.5) ** 2
        )
        s = float(w.sum())
        if not np.isfinite(s) or s <= 0:
            w = np.ones(len(pool))
            s = float(len(pool))
        cdf = np.cumsum(w / s)
        cdf[-1] = 1.0
        tout.append((pool.astype(np.int32), cdf.astype(np.float64)))
    return tout


def wp_predict(lib, sdiff, tf, implied):
    b = lib["wp_beta"]
    z = b[0] + b[1] * sdiff + b[2] * tf + b[3] * sdiff * tf + b[4] * (implied - 22.0)
    return 1.0 / (1.0 + np.exp(-np.clip(z, -20, 20)))


def player_prior_features(pg_team, tg_team, pid, pos, game_date, team_totals):
    """Strictly prior weighted usage shares for one player on one team."""
    days_ref = pd.Timestamp(game_date)
    row_p = pg_team[(pg_team["player_id"] == pid) & (pg_team["game_date"] < game_date)]
    if len(row_p):
        dp = (days_ref - pd.to_datetime(row_p["game_date"])).dt.days.to_numpy(float)
        wp = np.exp(-dp / 120.0)
        pt = float(np.sum(wp * row_p["targets"].to_numpy(float)))
        pdeep = float(np.sum(wp * row_p["deep_targets"].to_numpy(float)))
        prush = float(np.sum(wp * row_p["carries"].to_numpy(float)))
    else:
        pt = pdeep = prush = 0.0
    dg = days_ref - pd.to_datetime(tg_team["game_date"])
    wt = np.exp(-dg.dt.days.to_numpy(float) / 120.0) if len(tg_team) else np.array([])
    tt = float(team_totals["team_targets_w"])
    td = float(team_totals["team_deep_w"])
    ts = max(0.0, tt - td)
    tc = float(team_totals["team_carries_w"])
    pshort = max(0.0, pt - pdeep)
    tgt = (pt + ALPHA["TGT"] * POS_PRIOR["TGT"].get(pos, 0.05)) / (tt + ALPHA["TGT"])
    deep = (pdeep + ALPHA["DEEP"] * POS_PRIOR["DEEP"].get(pos, 0.04)) / (td + ALPHA["DEEP"])
    short = (pshort + ALPHA["SHORT"] * POS_PRIOR["SHORT"].get(pos, 0.05)) / (ts + ALPHA["SHORT"])
    rush = (prush + ALPHA["RUSH"] * POS_PRIOR["RUSH"].get(pos, 0.02)) / (tc + ALPHA["RUSH"])
    return {
        "tgt": float(np.clip(tgt, 0.001, 0.85)),
        "deep": float(np.clip(deep, 0.001, 0.85)),
        "short": float(np.clip(short, 0.001, 0.85)),
        "rush": float(np.clip(rush, 0.001, 0.85)),
        "prior_games": int(len(row_p)),
    }


def dirichlet_cdfs(shares, B, rng, alpha_total):
    """Dirichlet-smoothed CDF per draw for a share vector including residual 'other'."""
    s = np.asarray(shares, float).copy()
    s = np.maximum(s, 1e-4)
    s[-1] = max(s[-1], 0.02)
    s = s / s.sum()
    shapes = np.maximum(alpha_total * s, 0.05)
    draws = rng.gamma(shape=shapes[None, :], scale=1.0, size=(B, len(s)))
    draws = draws / draws.sum(axis=1, keepdims=True)
    cdf = np.cumsum(draws, axis=1)
    cdf[:, -1] = 1.0
    return cdf.astype(np.float64)


def normalise_shares(vals, cap=0.96):
    vals = np.asarray(vals, float)
    vals = np.clip(vals, 0.001, 0.85)
    s = vals.sum()
    if s > cap:
        vals = vals * (cap / s)
        s = cap
    res = max(0.02, 1.0 - s)
    return np.concatenate([vals, [res]])


def build_candidates(game_legs, rng, counts=(50, 30, 20)):
    players = sorted(game_legs["player_key"].unique().tolist())
    by_player = {p: game_legs[game_legs["player_key"] == p].reset_index(drop=True) for p in players}
    out, seen = [], set()
    n_p = len(players)
    for k, target in zip((2, 3, 4), counts):
        if n_p < k:
            continue
        made, tries = 0, 0
        max_tries = max(200, target * 30)
        while made < target and tries < max_tries:
            tries += 1
            ps = rng.choice(players, size=k, replace=False)
            rows = []
            leg_ids = []
            for p in ps:
                df = by_player[p]
                i = int(rng.integers(0, len(df)))
                r = df.iloc[i]
                rows.append(r)
                leg_ids.append(int(r["leg_id"]) if "leg_id" in r else i)
            key = tuple(sorted(leg_ids))
            if key in seen:
                continue
            seen.add(key)
            out.append(rows)
            made += 1
    return out


def make_candidate_row(rows, gid, date, season, season_num, week, idx):
    k = len(rows)
    rec = {
        "cand_id": f"{gid}_{k}_{idx}",
        "gid": gid, "date": date, "season": season, "season_num": int(season_num),
        "week": int(week), "k": int(k),
        "same_team": int(len({r["team"] for r in rows}) == 1),
        "market_mix": "+".join(sorted(MARKET_CODES.get(r["market"], str(r["market"])) for r in rows)),
        "n_yes": int(sum(str(r["side"]) == "YES" for r in rows)),
        "n_no": int(sum(str(r["side"]) == "NO" for r in rows)),
        "y": float(np.prod([float(r["hit"]) for r in rows])),
        "fair_prod": float(np.prod([float(r["fair"]) for r in rows])),
        "ask_prod": float(np.prod([float(r["ask"]) for r in rows])),
    }
    for j in range(4):
        if j < k:
            r = rows[j]
            rec[f"fair_{j}"] = float(r["fair"])
            rec[f"ask_{j}"] = float(r["ask"])
            rec[f"side_{j}"] = int(str(r["side"]) == "YES")
            rec[f"market_{j}"] = MARKET_CODES.get(r["market"], str(r["market"]))
            rec[f"player_{j}"] = str(r["player_key"])
            rec[f"team_{j}"] = str(r["team"])
        else:
            rec[f"fair_{j}"] = np.nan
            rec[f"ask_{j}"] = np.nan
            rec[f"side_{j}"] = -1
            rec[f"market_{j}"] = ""
            rec[f"player_{j}"] = ""
            rec[f"team_{j}"] = ""
    return rec


def simulate_game(lib, game_id, legs_game, tg_game, prior_map, pg_by_team, tg_by_team, B, rng, alpha_share):
    # teams and team context
    teams = sorted(legs_game["team"].unique().tolist())
    if len(teams) < 2:
        # add missing team from tg_game if props only on one team
        for t in tg_game["team"].tolist():
            if t not in teams:
                teams.append(t)
        teams = teams[:2]
    team_ctx = {}
    for t in teams:
        sub = tg_game[tg_game["team"] == t]
        if len(sub):
            imp = float(sub["implied_total"].iloc[0])
        else:
            imp = float(legs_game.loc[legs_game["team"] == t, "team_implied_pbp"].iloc[0])
        pr = prior_map.get((game_id, t))
        if pr is None:
            pr = {"prior_pass": 0.56, "prior_epa": 0.0, "prior_cpoe": 0.0, "prior_xyac": 7.0}
        team_ctx[t] = {"implied": imp, "pass": float(pr["prior_pass"]),
                       "epa": float(pr["prior_epa"]), "cpoe": float(pr["prior_cpoe"]),
                       "xyac": float(pr["prior_xyac"])}
    home_team, away_team = (teams[0], teams[1]) if len(teams) == 2 else (teams[0], teams[0])
    # identify actual home/away from tg_game
    if len(tg_game):
        hrows = tg_game[tg_game["home_flag"] == 1]
        if len(hrows):
            home_team = str(hrows["team"].iloc[0])
            arows = tg_game[tg_game["team"] != home_team]
            if len(arows):
                away_team = str(arows["team"].iloc[0])
        else:
            home_team, away_team = str(tg_game["team"].iloc[0]), str(tg_game["team"].iloc[1])
    # prop players
    pdf = legs_game[["player_key", "pid", "team", "position"]].drop_duplicates("player_key").reset_index(drop=True)
    N = len(pdf)
    p_index = {r.player_key: i for i, r in pdf.iterrows()}
    team_global = {t: np.array([p_index[r.player_key] for r in pdf[pdf["team"] == t].itertuples()], dtype=int) for t in teams}
    team_players = {t: pdf[pdf["team"] == t]["player_key"].tolist() for t in teams}
    # player share CDFs
    cdfs = {}
    for t in teams:
        plist = pdf[pdf["team"] == t]
        plist = plist[plist["player_key"].isin(team_players[t])]
        # team prior totals for sharing (from team games strictly before date)
        gdate = str(legs_game["date"].iloc[0])
        tg_team_all = tg_by_team.get(t, pd.DataFrame())
        if len(tg_team_all):
            sub = tg_team_all[tg_team_all["game_date"] < gdate]
            if len(sub):
                days = (pd.Timestamp(gdate) - pd.to_datetime(sub["game_date"])).dt.days.to_numpy(float)
                w = np.exp(-days / 120.0)
                team_totals = {
                    "team_targets_w": float(np.sum(w * sub["team_targets"].to_numpy(float))),
                    "team_deep_w": float(np.sum(w * sub["team_deep_targets"].to_numpy(float))),
                    "team_carries_w": float(np.sum(w * sub["team_carries"].to_numpy(float))),
                }
            else:
                team_totals = {"team_targets_w": 0.0, "team_deep_w": 0.0, "team_carries_w": 0.0}
        else:
            team_totals = {"team_targets_w": 0.0, "team_deep_w": 0.0, "team_carries_w": 0.0}
        pg_team = pg_by_team.get(t, pd.DataFrame())
        vals = {"deep": [], "short": [], "rush": []}
        for r in plist.itertuples():
            pos = str(getattr(r, "position", "") or "")
            pf = player_prior_features(pg_team, tg_team_all, getattr(r, "pid", ""), pos, gdate, team_totals)
            vals["deep"].append(pf["deep"])
            vals["short"].append(pf["short"])
            vals["rush"].append(pf["rush"])
        cdfs[t] = {
            "deep": dirichlet_cdfs(normalise_shares(vals["deep"]), B, rng, alpha_share),
            "short": dirichlet_cdfs(normalise_shares(vals["short"]), B, rng, alpha_share),
            "rush": dirichlet_cdfs(normalise_shares(vals["rush"]), B, rng, alpha_share),
        }
    # pools per team
    pools = {t: team_pools(lib, team_ctx[t]) for t in teams}
    # simulation arrays
    time_left = np.full(B, 3600.0, dtype=np.float64)
    home_score = np.zeros(B, dtype=np.float64)
    away_score = np.zeros(B, dtype=np.float64)
    stats = np.zeros((B, N, 3), dtype=np.float64)
    n_steps_done = 0
    pass_entries = 0
    rush_entries = 0
    for step in range(MAX_DRIVES):
        active_idx = np.where(time_left > 0.0)[0]
        if len(active_idx) == 0:
            break
        n_steps_done += 1
        off_t = away_team if (step % 2 == 0) else home_team
        if off_t not in teams:
            off_t = teams[0]
        if off_t == home_team:
            off_score = home_score
            def_score = away_score
            off_is_home = True
        else:
            off_score = away_score
            def_score = home_score
            off_is_home = False
        sdiff = off_score[active_idx] - def_score[active_idx]
        tf = time_left[active_idx] / 3600.0
        wp_hat = wp_predict(lib, sdiff, tf, team_ctx[off_t]["implied"])
        bin_idx = np.clip((wp_hat * 10.0).astype(int), 0, 9)
        drive_choice = np.empty(len(active_idx), dtype=np.int32)
        for b in np.unique(bin_idx):
            loc = np.where(bin_idx == b)[0]
            pool, cdf = pools[off_t][b]
            u = rng.random(len(loc))
            pos = np.searchsorted(cdf, u)
            pos = np.clip(pos, 0, len(pool) - 1)
            drive_choice[loc] = pool[pos]
        dur = lib["time"][drive_choice] * lib["time_factor"]
        time_left[active_idx] = np.maximum(0.0, time_left[active_idx] - dur)
        off_pts = lib["off_points"][drive_choice]
        def_pts = lib["def_points"][drive_choice]
        if off_is_home:
            home_score[active_idx] += off_pts
            away_score[active_idx] += def_pts
        else:
            away_score[active_idx] += off_pts
            home_score[active_idx] += def_pts
        # process plays
        kk = lib["kind"][drive_choice]  # (na, MAXP)
        comp = lib["complete"][drive_choice]
        deep = lib["deep"][drive_choice]
        yds = lib["yards"][drive_choice]
        n_tp = len(team_global[off_t])
        # pass completions only (incomplete targets do not enter any prop market)
        pi, sj = np.nonzero((kk == 1) & (comp == 1))
        if len(pi):
            pass_entries += len(pi)
            draw_g = active_idx[pi]
            dp = deep[pi, sj]
            cdf_d = cdfs[off_t]["deep"][draw_g]
            cdf_s = cdfs[off_t]["short"][draw_g]
            cdf_use = np.where(dp[:, None] == 1, cdf_d, cdf_s)
            u = rng.random(len(draw_g))
            loc_p = (u[:, None] > cdf_use).sum(axis=1)
            valid = loc_p < n_tp
            if valid.any():
                dg = draw_g[valid]
                gl = team_global[off_t][loc_p[valid]]
                yv = yds[pi[valid], sj[valid]].astype(float)
                flat = dg * N + gl
                stats[:, :, 0] += np.bincount(flat, minlength=B * N).reshape(B, N)
                stats[:, :, 1] += np.bincount(flat, weights=yv, minlength=B * N).reshape(B, N)
        ri, sj = np.nonzero(kk == 2)
        if len(ri):
            rush_entries += len(ri)
            draw_g = active_idx[ri]
            cdf_r = cdfs[off_t]["rush"][draw_g]
            u = rng.random(len(draw_g))
            loc_r = (u[:, None] > cdf_r).sum(axis=1)
            valid = loc_r < n_tp
            if valid.any():
                dg = draw_g[valid]
                gl = team_global[off_t][loc_r[valid]]
                yv = yds[ri[valid], sj[valid]].astype(float)
                flat = dg * N + gl
                stats[:, :, 2] += np.bincount(flat, weights=yv, minlength=B * N).reshape(B, N)
    frac_unfinished = float(np.mean(time_left > 0.0))
    # rank transform per market across draws with tie randomization
    U = np.zeros((N, 3, B), dtype=np.float32)
    cols = np.arange(N)[None, :]
    for m in range(3):
        x = stats[:, :, m] + rng.random((B, N)) * 0.99
        order = np.argsort(x, axis=0, kind="stable")
        ranks = np.empty((B, N), dtype=np.int32)
        ranks[order, cols] = np.arange(1, B + 1, dtype=np.int32)[:, None]
        U[:, m, :] = ((ranks - 0.5) / B).T.astype(np.float32)
    sim_meta = {
        "steps": n_steps_done,
        "frac_unfinished": frac_unfinished,
        "mean_home_points": float(home_score.mean()),
        "mean_away_points": float(away_score.mean()),
        "pass_entries": int(pass_entries),
        "rush_entries": int(rush_entries),
        "mean_receptions_total": float(stats[:, :, 0].sum(axis=1).mean()),
        "mean_rush_yds_total": float(stats[:, :, 2].sum(axis=1).mean()),
    }
    return p_index, U, sim_meta


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--B", type=int, default=4000)
    ap.add_argument("--games-limit", type=int, default=0)
    ap.add_argument("--alpha-share", type=float, default=40.0)
    ap.add_argument("--seed", type=int, default=20261227)
    ap.add_argument("--max-seasons-back", type=int, default=0)
    args = ap.parse_args()
    T0 = time.time()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    drv, sp, pg, tg, legs = load_inputs()
    prior, league = compute_team_prior(tg)
    prior_map = {(r.game_id, r.team): {"prior_pass": r.prior_pass, "prior_epa": r.prior_epa,
                                       "prior_cpoe": r.prior_cpoe, "prior_xyac": r.prior_xyac}
                 for r in prior.itertuples()}
    pg_by_team = {t: g.sort_values("game_date").reset_index(drop=True) for t, g in pg.groupby("team")}
    tg_by_team = {t: g.sort_values("game_date").reset_index(drop=True) for t, g in tg.groupby("team")}
    games = legs.groupby("gid").agg(season_num=("season_num", "first"), week=("week", "first"),
                                    date=("date", "first")).reset_index()
    games = games.sort_values(["season_num", "week", "gid"]).reset_index(drop=True)
    if args.games_limit > 0:
        games = games.head(args.games_limit).reset_index(drop=True)
    games = games[games.index % SHARD_COUNT == SHARD_INDEX].reset_index(drop=True)
    log(f"inputs loaded in {time.time()-T0:.1f}s; assigned games={len(games)} B={args.B}")
    lib_cache = {}
    all_rows = []
    meta = {"shard_index": SHARD_INDEX, "shard_count": SHARD_COUNT, "B": args.B,
            "alpha_share": args.alpha_share, "games": int(len(games)),
            "league_means": league, "game_meta": [], "errors": []}
    t_sim = time.time()
    for gi, g in enumerate(games.itertuples(index=False)):
        gid = g.gid
        season_num = int(g.season_num)
        if season_num not in lib_cache:
            lib_cache[season_num] = build_library(drv, sp, tg, prior, season_num,
                                                  max_seasons_back=(args.max_seasons_back or None))
        lib = lib_cache[season_num]
        legs_game = legs[legs["gid"] == gid].reset_index(drop=True)
        tg_game = tg[tg["game_id"] == gid]
        rng = np.random.default_rng(stable_seed(gid, args.seed))
        cands = build_candidates(legs_game, rng, counts=(50, 30, 20))
        if not cands:
            meta["errors"].append({"gid": gid, "error": "no_candidates"})
            continue
        try:
            pidx, U, sim_meta = simulate_game(lib, gid, legs_game, tg_game, prior_map,
                                              pg_by_team, tg_by_team, args.B, rng, args.alpha_share)
        except Exception as e:
            meta["errors"].append({"gid": gid, "error": repr(e)})
            log(f"ERROR {gid}: {e!r}")
            continue
        # build rows and J_mc
        rows_out = []
        # group candidates by k for vectorized J_mc
        cand_rows = [make_candidate_row(rows, gid, g.date, legs_game["season"].iloc[0],
                                        season_num, g.week, idx)
                     for idx, rows in enumerate(cands)]
        for k in (2, 3, 4):
            sub_idx = [i for i, r in enumerate(cand_rows) if r["k"] == k]
            if not sub_idx:
                continue
            nc = len(sub_idx)
            prod = np.ones((nc, args.B), dtype=bool)
            for j in range(k):
                pl = np.array([pidx[cand_rows[i][f"player_{j}"]] for i in sub_idx], dtype=int)
                mk = np.array([MARKET_IDX_from_code(cand_rows[i][f"market_{j}"]) for i in sub_idx], dtype=int)
                side = np.array([cand_rows[i][f"side_{j}"] for i in sub_idx], dtype=int)
                fair = np.array([cand_rows[i][f"fair_{j}"] for i in sub_idx], dtype=float)
                fair = np.clip(fair, 1e-4, 1 - 1e-4)
                Ul = U[pl, mk, :]  # (nc, B)
                ev = np.where(side[:, None] == 1,
                              Ul > (1.0 - fair)[:, None],
                              Ul < fair[:, None])
                prod &= ev
            J = prod.mean(axis=1)
            for r_i, c_i in enumerate(sub_idx):
                cand_rows[c_i]["J_mc"] = float(J[r_i])
        rows_out.extend(cand_rows)
        all_rows.extend(rows_out)
        meta["game_meta"].append({
            "gid": gid, "n_candidates": len(rows_out), "n_players": int(len(pidx)),
            "seasons_lib": lib["seasons"] if isinstance(lib.get("seasons"), list) else None,
            "wp_r2": float(lib["wp_r2"]), "time_factor": float(lib["time_factor"]),
            **sim_meta,
        })
        if gi % 10 == 0 or gi == len(games) - 1:
            log(f"game {gi+1}/{len(games)} {gid}: cands={len(rows_out)} "
                f"meanJ={np.mean([r['J_mc'] for r in rows_out]):.3f} "
                f"time={time.time()-t_sim:.1f}s")
    df_out = pd.DataFrame(all_rows)
    out_path = OUTPUT_DIR / f"gh026_preds_shard_{SHARD_INDEX}.parquet"
    df_out.to_parquet(out_path, index=False)
    meta["n_candidates"] = int(len(df_out))
    meta["n_games_done"] = int(df_out["gid"].nunique()) if len(df_out) else 0
    meta["seconds"] = float(time.time() - t_sim)
    meta["output_rows"] = int(len(df_out))
    meta["J_mc_quantiles"] = [float(x) for x in df_out["J_mc"].quantile([0.01, 0.1, 0.5, 0.9, 0.99]).values] if len(df_out) else []
    with open(OUTPUT_DIR / f"gh026_shard_meta_{SHARD_INDEX}.json", "w") as f:
        json.dump(meta, f, indent=1, default=str)
    log(f"done rows={len(df_out)} seconds={meta['seconds']:.1f}")


def MARKET_IDX_from_code(code):
    return {"REC": 0, "RY": 1, "RU": 2}.get(str(code), 1)


if __name__ == "__main__":
    main()
