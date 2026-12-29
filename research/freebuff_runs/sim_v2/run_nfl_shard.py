#!/usr/bin/env python3
"""NFL V2 vs V1 benchmark shard runner (Agent37 Tier 2).

f3   : 2026-27 week 13-16 real-ask OOS benchmark (6 prop games + 39 game-line games)
hist : 2025 season walk-forward calibration (train seasons 2023-24; calibration only, no ROI claim)
"""
import argparse
import json
import math
import os
import re
import time
import numpy as np
import pandas as pd

import sim_v2_nfl as m
from sim_v2_common import (log, save_json, calib_metrics, roi_cells, bh_qvalues,
                           parse_team_suffix, safety_cushion, barely_hit_flag)


def parse_event_teams(event_ticker, teams):
    s = str(event_ticker).split("-", 1)[1]
    mm = re.match(r"^\d{2}[A-Z]{3}\d{2}(.*)$", s)
    rest = mm.group(1) if mm else s
    for k in range(2, len(rest) - 1):
        a, b = rest[:k], rest[k:]
        a2 = m.TEAM_ALIASES.get(a, a)
        b2 = m.TEAM_ALIASES.get(b, b)
        if a2 in teams and b2 in teams:
            return a2, b2
    return None, None


def build_f3_game_map(data):
    g26 = data["games"][data["games"].season == 2026].copy()
    teams = set(g26.home_team) | set(g26.away_team)
    out = {}
    for gid, sub in data["f3_game"].groupby("game_id"):
        r0 = sub.iloc[0]
        a, b = parse_event_teams(r0["event_ticker"], teams)
        date = str(r0["game_date_pt"])
        if a is None:
            continue
        cand = g26[(g26.gameday.dt.strftime("%Y-%m-%d") == date)
                   & (((g26.home_team == a) & (g26.away_team == b))
                      | ((g26.home_team == b) & (g26.away_team == a)))]
        if len(cand) == 0:
            continue
        row = cand.iloc[0]
        out[str(gid)] = row
    return out


def sim_v1_nfl_paths(rng, N, exp_h, exp_a, params):
    sd = params["sd_team"]
    corr = params["resid_corr"]
    a = math.sqrt(max(0.0, min(0.5, corr if corr > 0 else 0.0)))
    zc = rng.standard_normal(N)
    zh = rng.standard_normal(N)
    za = rng.standard_normal(N)
    b = math.sqrt(max(0.0, 1.0 - a * a))
    H = np.maximum(np.rint(exp_h + sd * (a * zc + b * zh)), 0)
    A = np.maximum(np.rint(exp_a + sd * (a * zc + b * za)), 0)
    tie = H == A
    if tie.any():
        win = rng.integers(0, 2, int(tie.sum()))
        ii = np.where(tie)[0]
        H[ii[win == 1]] += 3
        A[ii[win == 0]] += 3
    alpha = 15.0
    sh_h = rng.dirichlet([alpha] * 4, size=N)
    sh_a = rng.dirichlet([alpha] * 4, size=N)
    qh = np.rint(H[:, None] * sh_h)
    qa = np.rint(A[:, None] * sh_a)
    return {
        "H": H, "A": A, "total": H + A, "margin": H - A,
        "q1_home": qh[:, 0], "q1_away": qa[:, 0], "q1_total": qh[:, 0] + qa[:, 0],
        "h1_home": qh[:, 0] + qh[:, 1], "h1_away": qa[:, 0] + qa[:, 1],
        "h1_total": qh[:, 0] + qh[:, 1] + qa[:, 0] + qa[:, 1],
        "exp_h": exp_h, "exp_a": exp_a,
    }


def v1_player_mu_sd(row, market):
    pos = str(row.get("position", "WR")).upper()
    n = float(row.get("gp_prior", 0) or 0)
    pm = m.NFL_POS_MEAN.get(pos, m.NFL_POS_MEAN["WR"])
    def pick(col_m, col_sd, fallback_m, fallback_sd, w=3.0):
        mv = row.get(col_m, np.nan)
        sdv = row.get(col_sd, np.nan)
        wgt = min(max(n, 0.0), 8.0)
        mu = (float(mv) * wgt + w * fallback_m) / (wgt + w) if pd.notna(mv) else fallback_m
        sd = (float(sdv) * wgt + w * fallback_sd) / (wgt + w) if pd.notna(sdv) and np.isfinite(sdv) else fallback_sd
        return max(mu, 0.1), max(sd, 0.4 * fallback_sd)
    if market == "player_pass_yds":
        return pick("passing_yards_m", "passing_yards_sd", pm.get("pass_yds", 200.0), 72.0)
    if market == "player_rush_yds":
        return pick("rushing_yards_m", "rushing_yards_sd", pm.get("rush_yds", 25.0), 23.0)
    if market == "player_receptions":
        return pick("receptions_m", "receptions_sd", pm.get("rec", 2.5), 1.9)
    if market == "player_reception_yds":
        return pick("receiving_yards_m", "receiving_yards_sd", pm.get("rec_yds", 30.0), 25.0)
    return 20.0, 15.0


def v1_props_for_game(rng, N, props_rows, feat_lookup, market_map):
    """Static Gaussian V1 baseline: independent Normal(mu, sd) per player-market."""
    recs = []
    if len(props_rows) == 0:
        return recs
    by_pm = props_rows.groupby(["pid", "market"], sort=False)
    cache = {}
    for (pid, mkt), grp in by_pm:
        pid = str(pid)
        frow = feat_lookup.get(pid)
        if frow is None:
            mu, sd = 30.0, 25.0
        else:
            mu, sd = v1_player_mu_sd(frow, mkt)
        X = np.maximum(rng.normal(mu, sd, N), 0.0)
        cache[(pid, mkt)] = X
        lines = grp["line"].to_numpy(float)
        uniq = np.unique(lines[np.isfinite(lines)])
        po = {float(l): float(np.mean(X > l)) for l in uniq}
        for _, r in grp.iterrows():
            line = float(r["line"])
            if not np.isfinite(line) or line not in po:
                continue
            recs.append({
                "market": mkt, "line": line, "pid": pid,
                "p_over": po[line], "sim_mean": float(X.mean()), "sim_sd": float(X.std()),
                "sim_q10": float(np.quantile(X, 0.10)), "sim_q90": float(np.quantile(X, 0.90)),
            })
    return recs


def nfl_team_actual(game_row, data, gid):
    """Actual team/quarter outcomes for an nfl_games row."""
    out = {"total": float(game_row.home_score + game_row.away_score),
           "margin": float(game_row.home_score - game_row.away_score),
           "H": float(game_row.home_score), "A": float(game_row.away_score)}
    q = data["quarters"]
    qq = q[q.game_id == gid]
    if len(qq) > 0:
        q1 = qq[qq.qtr == 1]
        if len(q1):
            out["q1_total"] = float(q1.home_score_q.iloc[0] + q1.away_score_q.iloc[0])
        q2 = qq[qq.qtr <= 2].sort_values("qtr").groupby("game_id").last()
        if len(q2):
            out["h1_total"] = float(q2.home_score_q.iloc[0] + q2.away_score_q.iloc[0])
    return out


def quantile_entry(gid, actuals, path):
    out = []
    for key, av in actuals.items():
        if not np.isfinite(av):
            continue
        arr = path[key]
        e = {"game_id": gid, "actual": float(av)}
        for q in [5, 10, 25, 50, 75, 90, 95]:
            e[f"q{q:02d}"] = float(np.quantile(arr, q / 100.0))
        out.append((key, e))
    return out


def safety_from_rec(rec, actual, threshold, sigma, side, p_side, hit):
    rec["cushion"] = float(safety_cushion(actual, threshold, sigma, side))
    rec["barely_hit"] = bool(barely_hit_flag(actual, threshold, sigma, side, hit))
    inv = 1.0 - float(hit) if np.isfinite(hit) else np.nan
    rec["inverse_won"] = inv
    rec["inverse_hit"] = bool(inv > 0.5) if np.isfinite(inv) else False
    rec["inverse_p"] = float(1.0 - p_side) if np.isfinite(p_side) else np.nan
    return rec


def safety_agg(rec, acc, family):
    fam = acc.setdefault(family, {"n": 0, "wins": 0, "losses": 0, "barely_hits": 0,
                                  "cushion_sum": 0.0, "abs_cushion_sum": 0.0,
                                  "inverse_would_hit": 0, "sweat_n": 0,
                                  "p_win_sum": 0.0, "inverse_expected_hit": 0.0})
    hit = float(rec.get("hit", np.nan))
    if not np.isfinite(hit):
        return
    fam["n"] += 1
    fam["wins"] += int(hit > 0.5)
    fam["losses"] += int(hit <= 0.5)
    fam["p_win_sum"] += float(rec.get("p_sim", np.nan))
    fam["cushion_sum"] += float(rec.get("cushion", np.nan))
    fam["abs_cushion_sum"] += abs(float(rec.get("cushion", np.nan)))
    if bool(rec.get("barely_hit", False)):
        fam["barely_hits"] += 1
        fam["sweat_n"] += 1
        fam["inverse_would_hit"] += int(bool(rec.get("inverse_hit", False)))
        fam["inverse_expected_hit"] += float(rec.get("inverse_p", np.nan))
    if hit <= 0.5:
        fam["sweat_n"] += 1
        fam["inverse_would_hit"] += int(bool(rec.get("inverse_hit", False)))
        fam["inverse_expected_hit"] += float(rec.get("inverse_p", np.nan))


def game_leg_p_yes(row, path, home_team, away_team):
    mt = row["market_type"]
    if mt == "total":
        return float(np.mean(path["total"] > float(row["line"])))
    tick = str(row["ticker"])
    suf = tick.split("-")[-1]
    codes = [home_team, away_team]
    # add alias forms
    inv_aliases = {}
    for k, v in m.TEAM_ALIASES.items():
        inv_aliases.setdefault(v, []).append(k)
    all_codes = codes + [a for c in codes for a in inv_aliases.get(c, [])]
    tcode, _ = parse_team_suffix(suf, all_codes)
    team = None
    if tcode is not None and tcode != "TIE":
        tc = m.TEAM_ALIASES.get(tcode, tcode)
        if tc == home_team:
            team = "home"
        elif tc == away_team:
            team = "away"
    if team is None:
        return np.nan
    if mt == "moneyline":
        return float(np.mean((path["H"] > path["A"]) if team == "home" else (path["A"] > path["H"])))
    if mt == "spread":
        tm = (path["H"] - path["A"]) if team == "home" else (path["A"] - path["H"])
        return float(np.mean(tm > float(row["line"])))
    return np.nan


def eval_nfl_props_game(path, ps_by_team, props_rows, feat_lookup, box_actual_idx=None):
    recs_v2 = []
    if len(props_rows) == 0:
        return recs_v2
    market_map = {"player_pass_yds": "pass_yds", "player_reception_yds": "rec_yds",
                  "player_receptions": "receptions", "player_rush_yds": "rush_yds"}
    for (pid, mkt), grp in props_rows.groupby(["pid", "market"], sort=False):
        pid = str(pid)
        team = str(grp["team"].iloc[0])
        ps = ps_by_team.get(team)
        stat = market_map.get(mkt)
        if ps is None or stat is None:
            continue
        roster = ps["roster"]
        hitmask = roster["player_id"].astype(str).to_numpy() == pid
        if not hitmask.any():
            continue
        j = int(np.where(hitmask)[0][0])
        arr = ps[stat][:, j]
        mean = float(arr.mean()); sd = float(arr.std())
        q10 = float(np.quantile(arr, 0.10)); q90 = float(np.quantile(arr, 0.90))
        lines = grp["line"].to_numpy(float)
        uniq = np.unique(lines[np.isfinite(lines)])
        po = {float(l): float(np.mean(arr > l)) for l in uniq}
        for _, r in grp.iterrows():
            line = float(r["line"])
            if not np.isfinite(line) or line not in po:
                continue
            p_over = po[line]
            recs_v2.append({
                "market": mkt, "line": line, "pid": pid, "player": str(r.get("player", "")),
                "team": team, "game_id": str(r["game_id"]), "game_date_pt": str(r["date"])[:10],
                "p_over": p_over, "p_sim": p_over, "sim_mean": mean, "sim_sd": sd,
                "sim_q10": q10, "sim_q90": q90,
                "ask": float(r["yes_ask"]) if pd.notna(r.get("yes_ask", np.nan)) else np.nan,
                "ask_no": float(r["no_ask"]) if pd.notna(r.get("no_ask", np.nan)) else np.nan,
                "hit": float(r["hit_yes"]) if pd.notna(r.get("hit_yes", np.nan)) else np.nan,
                "actual": float(r["actual_grade"]) if pd.notna(r.get("actual_grade", np.nan)) else np.nan,
                "model_p": float(r["market_p"]) if pd.notna(r.get("market_p", np.nan)) else np.nan,
                "n_paths": int(arr.shape[0]),
            })
    return recs_v2


def run_f3(args, data, feat, outdir):
    N = args.paths
    shard, shards, seed = args.shard, args.shards, args.seed
    rng = np.random.default_rng(seed + 4001 * shard)
    tg = m.build_team_games(data["games"])
    train_tg = tg[tg.season.isin([2023, 2024, 2025])]
    params = m.fit_nfl_params(train_tg)
    if args.param_override:
        with open(args.param_override) as f:
            ov = json.load(f)
        for k, v in ov.get("nfl", {}).items():
            if k in params:
                params[k] = float(v)
    # feature rows for week 16 2026 for props games; game-legs use team-level only
    fmap = build_f3_game_map(data)
    # tasks: game-legs gids (ESPN id) and prop games (gsis id)
    prop_games = sorted(data["f3_props"]["game_id"].astype(str).unique())
    f3p = data["f3_props"].copy(); f3p["game_id"] = f3p["game_id"].astype(str)
    prop_by_game = {k: v for k, v in f3p.groupby("game_id")}
    gamelegs = data["f3_game"].copy(); gamelegs["game_id"] = gamelegs["game_id"].astype(str)
    gl_by_game = {k: v for k, v in gamelegs.groupby("game_id")}
    # map gsis id -> espn gid for props games (via mapping)
    gsis_to_gid = {}
    for gid, row in fmap.items():
        gsis_to_gid[str(row.game_id)] = gid
    # build unified task list: ('prop', gsis) or ('gl', espn_gid)
    tasks = [("prop", g) for g in prop_games]
    prop_espn = {gsis_to_gid.get(g) for g in prop_games}
    gl_only = [g for g in glm_gid_list(gamelegs) if g not in prop_espn]
    tasks += [("gl", g) for g in gl_only]
    tasks = sorted(tasks)
    my_tasks = [t for i, t in enumerate(tasks) if i % shards == shard]
    log(f"shard {shard}/{shards} NFL f3 tasks={len(my_tasks)} of {len(tasks)} N={N}")
    props_v2, props_v1 = [], []
    gl_v2, gl_v1 = [], []
    micro_rows = []
    team_q = {k: [] for k in ["total", "margin", "H", "A", "q1_total", "h1_total"]}
    team_q_v1 = {k: [] for k in ["total", "margin", "H", "A", "q1_total", "h1_total"]}
    safety = {}
    feat16 = feat[(feat["season"] == 2026) & (feat["week"] == 16)].copy()
    feat16_by_team = {k: v for k, v in feat16.groupby("team")}
    week16_by_game = data["week"][data["week"].season == 2026]
    week16_by_game = week16_by_game[week16_by_game.week == 16]
    actual_by_game_team = {}
    for (gid, team), grp in week16_by_game.groupby(["game_id", "team"]):
        actual_by_game_team[(str(gid), str(team))] = grp
    for kind, gid in my_tasks:
        t0 = time.time()
        if kind == "prop":
            gsis = gid
            espn_gid = str(gsis_to_gid.get(gsis, ""))
            grow = data["games"][data["games"].game_id == gsis]
            if len(grow) == 0:
                continue
            grow = grow.iloc[0]
        else:
            espn_gid = gid
            row = fmap.get(espn_gid)
            if row is None:
                continue
            gsis = str(row.game_id)
            grow = row
        # simulate game once per task
        tot = float(grow.total_line) if pd.notna(grow.total_line) else np.nan
        spr = float(grow.spread_line) if pd.notna(grow.spread_line) else np.nan
        if not np.isfinite(tot) or not np.isfinite(spr):
            # rating fallback
            hr = tg[(tg.game_id == gsis) & (tg.home == 1)]
            ar = tg[(tg.game_id == gsis) & (tg.home == 0)]
            if len(hr) and len(ar):
                tot = float(hr.team_pts.iloc[0] + ar.team_pts.iloc[0])
                spr = float(hr.team_pts.iloc[0] - ar.team_pts.iloc[0])
            else:
                continue
        eh = (tot + spr) / 2.0
        ea = (tot - spr) / 2.0
        path = m.sim_game_paths(rng, N, eh, ea, params)
        path_v1 = sim_v1_nfl_paths(rng, N, eh, ea, params)
        home_team = str(grow.home_team)
        away_team = str(grow.away_team)
        # team quantiles (actual from nfl_games row)
        actuals = nfl_team_actual(grow, data, gsis)
        for key, e in quantile_entry(gsis, actuals, path):
            team_q[key].append(e)
        for key, e in quantile_entry(gsis, actuals, path_v1):
            team_q_v1[key].append(e)
        # props
        if kind == "prop" and gsis in prop_by_game:
            pr = prop_by_game[gsis]
            rosters = {}
            ps_by_team = {}
            for team, is_home in [(away_team, False), (home_team, True)]:
                tprops = pr[pr.team == team]
                pi = set(tprops["pid"].astype(str))
                fteam = feat16_by_team.get(team)
                if fteam is None:
                    fteam = feat16
                roster = m.team_roster_from_features(fteam, team, prop_pids=pi,
                                                     prop_pos=dict(zip(tprops["pid"].astype(str), tprops["position"])))
                # fallback for prop pids not present in feat team rows
                have = set(roster["player_id"].astype(str))
                miss = pi - have
                if miss:
                    fb = []
                    for pid in sorted(miss):
                        pos = str(tprops[tprops.pid.astype(str) == pid]["position"].iloc[0])
                        fb.append({"player_id": pid, "season": 2026, "week": 16, "game_id": gsis,
                                   "team": team, "position": pos, "position_group": pos,
                                   "attempts_m": np.nan, "passing_yards_m": np.nan, "carries_m": np.nan,
                                   "rushing_yards_m": np.nan, "targets_m": np.nan, "receptions_m": np.nan,
                                   "receiving_yards_m": np.nan, "receiving_air_yards_m": np.nan,
                                   "_m": np.nan, "gp_prior": 0})
                        fb.append({k: v for k, v in fb[-1].items() if k != "_m"})
                    roster = pd.concat([roster, pd.DataFrame(fb).drop_duplicates("player_id")], ignore_index=True) if len(roster) else pd.DataFrame(fb).drop_duplicates("player_id").reset_index(drop=True)
                roster = m.prep_roster_features(roster, params)
                rosters[team] = roster
                ps_by_team[team] = m.simulate_players(rng, N, path, roster, is_home)
            recs2 = eval_nfl_props_game(path, ps_by_team, pr, {}, None)
            # attach V1 predictions on same lines
            v1_by_pm = {}
            for (pid, mkt), grp in pr.groupby(["pid", "market"], sort=False):
                pid = str(pid)
                row = feat16[feat16.player_id.astype(str) == pid]
                frow = row.iloc[0].to_dict() if len(row) else None
                mu, sd = v1_player_mu_sd(frow, mkt) if frow is not None else (30.0, 25.0)
                X = np.maximum(rng.normal(mu, sd, N), 0.0)
                lines = grp["line"].to_numpy(float)
                uniq = np.unique(lines[np.isfinite(lines)])
                v1_by_pm[(pid, mkt)] = {"po": {float(l): float(np.mean(X > l)) for l in uniq},
                                        "mean": float(X.mean()), "sd": float(X.std()),
                                        "q10": float(np.quantile(X, 0.10)), "q90": float(np.quantile(X, 0.90))}
            for r in recs2:
                # safety for V2 (over side; YES contract)
                if np.isfinite(r.get("actual", np.nan)) and r.get("sim_sd", 0) > 0:
                    safety_from_rec(r, r["actual"], r["line"], r["sim_sd"], "over", r["p_over"], r["hit"])
                    safety_agg(r, safety, f"V2|props|{r['market']}")
                    safety_agg(r, safety, "V2|props|all")
                    r["ask_inv"] = r.get("ask_no", np.nan)
                props_v2.append(r)
                key = (str(r["pid"]), r["market"])
                v = v1_by_pm.get(key)
                if v is None:
                    continue
                p_over = v["po"].get(float(r["line"]), np.nan)
                if not np.isfinite(p_over):
                    continue
                r1 = {"market": r["market"], "line": r["line"], "pid": r["pid"], "player": r["player"],
                      "team": r["team"], "game_id": r["game_id"], "game_date_pt": r["game_date_pt"],
                      "p_over": p_over, "p_sim": p_over, "sim_mean": v["mean"], "sim_sd": v["sd"],
                      "sim_q10": v["q10"], "sim_q90": v["q90"], "ask": r["ask"], "ask_no": r["ask_no"],
                      "hit": r["hit"], "actual": r["actual"], "model_p": r["model_p"], "n_paths": N}
                if np.isfinite(r1.get("actual", np.nan)) and r1["sim_sd"] > 0:
                    safety_from_rec(r1, r1["actual"], r1["line"], r1["sim_sd"], "over", r1["p_over"], r1["hit"])
                    safety_agg(r1, safety, f"V1|props|{r1['market']}")
                    safety_agg(r1, safety, "V1|props|all")
                props_v1.append(r1)
            # micro components for actual nfl_week players
            for team, ps in ps_by_team.items():
                act = actual_by_game_team.get((gsis, team))
                if act is None:
                    continue
                act_idx = act.set_index(act["player_id"].astype(str))
                roster = ps["roster"]
                for j, prow in roster.iterrows():
                    pid = str(prow["player_id"])
                    if pid not in act_idx.index:
                        continue
                    a = act_idx.loc[pid]
                    if isinstance(a, pd.DataFrame):
                        a = a.iloc[0]
                    # only record if player had involvement actual or predicted
                    rec = {"game_id": gsis, "player_id": pid, "team": team,
                           "position": str(prow.get("position", "")),
                           "team_plays_pred": ps["team_plays_mean"], "team_drives_pred": ps["team_drives_mean"],
                           "team_plays_actual": np.nan, "team_drives_actual": np.nan}
                    for stat, acol in [("pass_att", "attempts"), ("pass_yds", "passing_yards"),
                                       ("rush_att", "carries"), ("rush_yds", "rushing_yards"),
                                       ("targets", "targets"), ("receptions", "receptions"),
                                       ("rec_yds", "receiving_yards"), ("air_yds", "receiving_air_yards")]:
                        arr = ps[stat][:, j]
                        rec[f"pred_{stat}"] = float(arr.mean())
                        rec[f"pred_{stat}_sd"] = float(arr.std())
                        rec[f"pred_{stat}_q10"] = float(np.quantile(arr, 0.10))
                        rec[f"pred_{stat}_q90"] = float(np.quantile(arr, 0.90))
                        rec[f"actual_{stat}"] = float(a.get(acol, np.nan))
                    for stat, acol in [("target_share", "target_share"), ("air_share", "air_yards_share")]:
                        if stat in ps:
                            arr = ps[stat][:, j]
                            rec[f"pred_{stat}"] = float(arr.mean())
                            rec[f"pred_{stat}_sd"] = float(arr.std())
                        rec[f"actual_{stat}"] = float(a.get(acol, np.nan))
                    # V1 micro means (prior feature expectations)
                    frow = feat16[feat16.player_id.astype(str) == pid]
                    if len(frow):
                        fr = frow.iloc[0]
                        for stat, col in [("pass_yds", "passing_yards_m"), ("rush_yds", "rushing_yards_m"),
                                          ("receptions", "receptions_m"), ("rec_yds", "receiving_yards_m"),
                                          ("targets", "targets_m"), ("rush_att", "carries_m"),
                                          ("air_yds", "receiving_air_yards_m")]:
                            rec[f"v1_pred_{stat}"] = float(fr.get(col, np.nan)) if pd.notna(fr.get(col, np.nan)) else np.nan
                    micro_rows.append(rec)
        # game legs
        gl_key = espn_gid if espn_gid in gl_by_game else (gid if gid in gl_by_game else None)
        if gl_key is not None:
            gl = gl_by_game[gl_key]
            for _, r in gl.iterrows():
                p2 = game_leg_p_yes(r, path, home_team, away_team)
                p1 = game_leg_p_yes(r, path_v1, home_team, away_team)
                if not np.isfinite(p2) and not np.isfinite(p1):
                    continue
                side_yes = str(r["side"]).lower() == "yes"
                p2s = p2 if side_yes else 1.0 - p2 if np.isfinite(p2) else np.nan
                p1s = p1 if side_yes else 1.0 - p1 if np.isfinite(p1) else np.nan
                hit = float(r["hit"]) if pd.notna(r["hit"]) else np.nan
                mt = r["market_type"]
                actual = np.nan; threshold = np.nan; sigma = np.nan; side = "over"
                if mt == "total":
                    actual = float(r["home_score"]) + float(r["away_score"])
                    threshold = float(r["line"]); sigma = float(path["total"].std())
                    side = "over" if side_yes else "under"
                elif mt == "spread":
                    suf = str(r["ticker"]).split("-")[-1]
                    inv_aliases = {}
                    for k, v in m.TEAM_ALIASES.items():
                        inv_aliases.setdefault(v, []).append(k)
                    codes = [home_team, away_team] + [a for c in [home_team, away_team] for a in inv_aliases.get(c, [])]
                    tcode, _ = parse_team_suffix(suf, codes)
                    tc = m.TEAM_ALIASES.get(tcode, tcode) if tcode else None
                    if tc == home_team:
                        actual = float(r["home_score"]) - float(r["away_score"])
                    elif tc == away_team:
                        actual = float(r["away_score"]) - float(r["home_score"])
                    threshold = float(r["line"]); sigma = float(path["margin"].std())
                    side = "over" if side_yes else "under"
                for tag, ps in [("V2", p2s), ("V1", p1s)]:
                    rec = {"game_id": gl_key, "market_type": mt, "side": str(r["side"]).lower(),
                           "line": float(r["line"]) if pd.notna(r["line"]) else np.nan,
                           "ask": float(r["ask"]), "bid": float(r["bid"]), "hit": hit,
                           "p_sim": float(ps) if np.isfinite(ps) else np.nan,
                           "game_date_pt": str(r["game_date_pt"])}
                    if np.isfinite(actual) and np.isfinite(ps):
                        safety_from_rec(rec, actual, threshold, sigma, side, ps, hit)
                        safety_agg(rec, safety, f"{tag}|game|{mt}")
                        safety_agg(rec, safety, f"{tag}|game|all")
                    (gl_v2 if tag == "V2" else gl_v1).append(rec)
    # team plays/drives actual for prop games (from nfl_pbp_drives)
    if micro_rows:
        dr = data["drives"]
        for gid in prop_games:
            sub = dr[dr.game_id == gid]
            if len(sub) == 0:
                continue
            agg = sub.groupby("posteam").agg(plays=("n_plays", "sum"), drives=("drive", "nunique"))
            # map to team in micro rows
            for r in micro_rows:
                if r["game_id"] != gid:
                    continue
                tm = r["team"]
                if tm in agg.index:
                    r["team_plays_actual"] = float(agg.loc[tm, "plays"])
                    r["team_drives_actual"] = float(agg.loc[tm, "drives"])
        for r in micro_rows:
            r["engine"] = "V2"
    os.makedirs(outdir, exist_ok=True)
    for tag, rows in [("V2", props_v2), ("V1", props_v1)]:
        if rows:
            pd.DataFrame(rows).to_parquet(os.path.join(outdir, f"nfl_props_{tag}_{shard}.parquet"), index=False)
    for tag, rows in [("V2", gl_v2), ("V1", gl_v1)]:
        if rows:
            pd.DataFrame(rows).to_parquet(os.path.join(outdir, f"nfl_game_{tag}_{shard}.parquet"), index=False)
    if micro_rows:
        pd.DataFrame(micro_rows).to_parquet(os.path.join(outdir, f"nfl_micro_{shard}.parquet"), index=False)
    summary = {"mode": "f3", "shard": shard, "shards": shards, "n_paths": N, "seed": seed,
               "n_tasks": len(my_tasks), "safety": safety,
               "team_quantiles": team_q, "team_quantiles_v1": team_q_v1, "params": params}
    save_json(summary, os.path.join(outdir, f"nfl_f3_summary_{shard}.json"))
    log(f"shard {shard} NFL f3 done tasks={len(my_tasks)}")


def glm_gid_list(gamelegs):
    return sorted(gamelegs["game_id"].astype(str).unique())


def run_hist(args, data, feat, outdir):
    N = args.paths
    shard, shards, seed = args.shard, args.shards, args.seed
    rng = np.random.default_rng(seed + 5003 * shard)
    tg = m.build_team_games(data["games"])
    train_tg = tg[tg.season.isin([2023, 2024])]
    params = m.fit_nfl_params(train_tg)
    if args.param_override:
        with open(args.param_override) as f:
            ov = json.load(f)
        for k, v in ov.get("nfl", {}).items():
            if k in params:
                params[k] = float(v)
    g25 = data["games"][(data["games"].season == 2025) & data["games"].home_score.notna()].copy()
    g25["gid"] = g25["game_id"].astype(str)
    tasks = sorted(g25.gid.unique())
    my_tasks = [g for i, g in enumerate(tasks) if i % shards == shard]
    log(f"shard {shard}/{shards} NFL hist tasks={len(my_tasks)} of {len(tasks)} N={N}")
    clean = data["clean"]
    clean25 = clean[clean.target_season == 2025].copy()
    clean25["game_id"] = clean25["game_id"].astype(str)
    clean_by_game = {k: v for k, v in clean25.groupby("game_id")}
    feat25 = feat[feat.season == 2025].copy()
    feat_by_gw = {(int(w), str(t)): g for (w, t), g in feat25.groupby(["week", "team"])}
    week25 = data["week"][data["week"].season == 2025]
    actual_by_game_team = {}
    for (gid, team), grp in week25.groupby(["game_id", "team"]):
        actual_by_game_team[(str(gid), str(team))] = grp
    props_v2, props_v1 = [], []
    micro_rows = []
    team_q = {k: [] for k in ["total", "margin", "H", "A", "q1_total", "h1_total"]}
    team_q_v1 = {k: [] for k in ["total", "margin", "H", "A", "q1_total", "h1_total"]}
    for gid in my_tasks:
        grow = g25[g25.gid == gid].iloc[0]
        tot = float(grow.total_line) if pd.notna(grow.total_line) else 44.0
        spr = float(grow.spread_line) if pd.notna(grow.spread_line) else 0.0
        eh = (tot + spr) / 2.0
        ea = (tot - spr) / 2.0
        path = m.sim_game_paths(rng, N, eh, ea, params)
        path_v1 = sim_v1_nfl_paths(rng, N, eh, ea, params)
        actuals = nfl_team_actual(grow, data, gid)
        for key, e in quantile_entry(gid, actuals, path):
            team_q[key].append(e)
        for key, e in quantile_entry(gid, actuals, path_v1):
            team_q_v1[key].append(e)
        pr = clean_by_game.get(gid)
        if pr is None or len(pr) == 0:
            continue
        wk = int(grow.week)
        home_team = str(grow.home_team)
        away_team = str(grow.away_team)
        ps_by_team = {}
        for team, is_home in [(away_team, False), (home_team, True)]:
            tprops = pr[pr.team == team]
            pi = set(tprops["pid"].astype(str))
            fteam = feat_by_gw.get((wk, team))
            if fteam is None:
                fteam = feat25[(feat25.week == wk) & (feat25.team == team)]
            roster = m.team_roster_from_features(fteam, team, prop_pids=pi,
                                                 prop_pos=dict(zip(tprops["pid"].astype(str), tprops["position"])))
            have = set(roster["player_id"].astype(str))
            miss = pi - have
            if miss:
                fb = []
                for pid in sorted(miss):
                    pos = str(tprops[tprops.pid.astype(str) == pid]["position"].iloc[0])
                    fb.append({"player_id": pid, "season": 2025, "week": wk, "game_id": gid,
                               "team": team, "position": pos, "position_group": pos,
                               "attempts_m": np.nan, "passing_yards_m": np.nan, "carries_m": np.nan,
                               "rushing_yards_m": np.nan, "targets_m": np.nan, "receptions_m": np.nan,
                               "receiving_yards_m": np.nan, "receiving_air_yards_m": np.nan,
                               "gp_prior": 0})
                    fb.append(dict(fb[-1]))
                roster = pd.concat([roster, pd.DataFrame(fb).drop_duplicates("player_id")], ignore_index=True)
            roster = m.prep_roster_features(roster, params)
            ps_by_team[team] = m.simulate_players(rng, N, path, roster, is_home)
        # props V2
        market_map = {"player_pass_yds": "pass_yds", "player_reception_yds": "rec_yds",
                      "player_receptions": "receptions", "player_rush_yds": "rush_yds"}
        feat_lookup = {}
        for team in [home_team, away_team]:
            ft = feat_by_gw.get((wk, team))
            if ft is None:
                ft = feat25[(feat25.week == wk) & (feat25.team == team)]
            for _, fr in ft.iterrows():
                feat_lookup[str(fr["player_id"])] = fr.to_dict()
        for (pid, mkt), grp in pr.groupby(["pid", "market"], sort=False):
            pid = str(pid)
            team = str(grp["team"].iloc[0])
            ps = ps_by_team.get(team)
            stat = market_map.get(mkt)
            if ps is None or stat is None:
                continue
            roster = ps["roster"]
            hm = roster["player_id"].astype(str).to_numpy() == pid
            if not hm.any():
                continue
            j = int(np.where(hm)[0][0])
            arr = ps[stat][:, j]
            lines = grp["line"].to_numpy(float)
            uniq = np.unique(lines[np.isfinite(lines)])
            po2 = {float(l): float(np.mean(arr > l)) for l in uniq}
            frow = feat_lookup.get(pid)
            mu1, sd1 = v1_player_mu_sd(frow, mkt) if frow is not None else (30.0, 25.0)
            X1 = np.maximum(rng.normal(mu1, sd1, N), 0.0)
            po1 = {float(l): float(np.mean(X1 > l)) for l in uniq}
            for _, r in grp.iterrows():
                line = float(r["line"])
                if not np.isfinite(line) or line not in po2:
                    continue
                hit = float(r["y"]) if pd.notna(r["y"]) else np.nan
                act = float(r["actual"]) if pd.notna(r["actual"]) else np.nan
                base = {"market": mkt, "line": line, "pid": pid, "player": str(r["player"]),
                        "team": team, "game_id": gid, "game_date_pt": str(r["date"])[:10],
                        "hit": hit, "actual": act, "model_p": float(r["market_p"]) if pd.notna(r.get("market_p", np.nan)) else np.nan,
                        "n_paths": N}
                r2 = dict(base, p_over=po2[line], p_sim=po2[line], sim_mean=float(arr.mean()),
                          sim_sd=float(arr.std()), sim_q10=float(np.quantile(arr, 0.10)),
                          sim_q90=float(np.quantile(arr, 0.90)), season=2025, fold="2025")
                r1 = dict(base, p_over=po1[line], p_sim=po1[line], sim_mean=float(X1.mean()),
                          sim_sd=float(X1.std()), sim_q10=float(np.quantile(X1, 0.10)),
                          sim_q90=float(np.quantile(X1, 0.90)), season=2025, fold="2025")
                props_v2.append(r2); props_v1.append(r1)
        # micro for actual players in this game
        for team, ps in ps_by_team.items():
            act = actual_by_game_team.get((gid, team))
            if act is None:
                continue
            act_idx = act.set_index(act["player_id"].astype(str))
            for j, prow in ps["roster"].iterrows():
                pid = str(prow["player_id"])
                if pid not in act_idx.index:
                    continue
                a = act_idx.loc[pid]
                if isinstance(a, pd.DataFrame):
                    a = a.iloc[0]
                rec = {"game_id": gid, "player_id": pid, "team": team,
                       "position": str(prow.get("position", "")),
                       "team_plays_pred": ps["team_plays_mean"], "team_drives_pred": ps["team_drives_mean"],
                       "team_plays_actual": np.nan, "team_drives_actual": np.nan}
                for stat, acol in [("pass_att", "attempts"), ("pass_yds", "passing_yards"),
                                   ("rush_att", "carries"), ("rush_yds", "rushing_yards"),
                                   ("targets", "targets"), ("receptions", "receptions"),
                                   ("rec_yds", "receiving_yards"), ("air_yds", "receiving_air_yards")]:
                    arr = ps[stat][:, j]
                    rec[f"pred_{stat}"] = float(arr.mean())
                    rec[f"pred_{stat}_sd"] = float(arr.std())
                    rec[f"pred_{stat}_q10"] = float(np.quantile(arr, 0.10))
                    rec[f"pred_{stat}_q90"] = float(np.quantile(arr, 0.90))
                    rec[f"actual_{stat}"] = float(a.get(acol, np.nan))
                for stat, acol in [("target_share", "target_share"), ("air_share", "air_yards_share")]:
                    if stat in ps:
                        arr = ps[stat][:, j]
                        rec[f"pred_{stat}"] = float(arr.mean())
                        rec[f"pred_{stat}_sd"] = float(arr.std())
                    rec[f"actual_{stat}"] = float(a.get(acol, np.nan))
                frow = feat_lookup.get(pid)
                if frow is not None:
                    for stat, col in [("pass_yds", "passing_yards_m"), ("rush_yds", "rushing_yards_m"),
                                      ("receptions", "receptions_m"), ("rec_yds", "receiving_yards_m"),
                                      ("targets", "targets_m"), ("rush_att", "carries_m"),
                                      ("air_yds", "receiving_air_yards_m")]:
                        val = frow.get(col, np.nan)
                        rec[f"v1_pred_{stat}"] = float(val) if pd.notna(val) else np.nan
                rec["engine"] = "V2"
                micro_rows.append(rec)
    # actual team plays/drives for micro (nfl_pbp_drives covers 2025 too)
    if micro_rows:
        dr = data["drives"]
        gids_m = {r["game_id"] for r in micro_rows}
        dr_sub = dr[dr.game_id.isin(gids_m)]
        if len(dr_sub):
            agg = dr_sub.groupby(["game_id", "posteam"]).agg(plays=("n_plays", "sum"), drives=("drive", "nunique"))
            for r in micro_rows:
                key = (r["game_id"], r["team"])
                if key in agg.index:
                    r["team_plays_actual"] = float(agg.loc[key, "plays"])
                    r["team_drives_actual"] = float(agg.loc[key, "drives"])
    os.makedirs(outdir, exist_ok=True)
    for tag, rows in [("V2", props_v2), ("V1", props_v1)]:
        if rows:
            pd.DataFrame(rows).to_parquet(os.path.join(outdir, f"nfl_hist_props_{tag}_{shard}.parquet"), index=False)
    if micro_rows:
        pd.DataFrame(micro_rows).to_parquet(os.path.join(outdir, f"nfl_hist_micro_{shard}.parquet"), index=False)
    summary = {"mode": "hist", "shard": shard, "shards": shards, "n_paths": N, "seed": seed,
               "n_tasks": len(my_tasks), "team_quantiles": team_q, "team_quantiles_v1": team_q_v1,
               "params": params}
    save_json(summary, os.path.join(outdir, f"nfl_hist_summary_{shard}.json"))
    log(f"shard {shard} NFL hist done tasks={len(my_tasks)}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["f3", "hist"], default="f3")
    ap.add_argument("--paths", type=int, default=int(os.environ.get("SIM_PATHS", "100000")))
    ap.add_argument("--shard", type=int, default=int(os.environ.get("AGENT37_SHARD_INDEX", "0")))
    ap.add_argument("--shards", type=int, default=int(os.environ.get("AGENT37_SHARD_COUNT", "1")))
    ap.add_argument("--seed", type=int, default=20261228)
    ap.add_argument("--outdir", default=os.environ.get("AGENT37_OUTPUT_DIR", "./work/nfl_out"))
    ap.add_argument("--param-override", default=None)
    args = ap.parse_args()
    stage = m.find_stage()
    data = m.load_nfl_stage(stage)
    feat = m.build_nfl_player_features(data["week"])
    if args.mode == "f3":
        run_f3(args, data, feat, args.outdir)
    else:
        run_hist(args, data, feat, args.outdir)


if __name__ == "__main__":
    main()
