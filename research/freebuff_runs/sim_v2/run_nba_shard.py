#!/usr/bin/env python3
"""NBA V2 vs V1 benchmark shard runner (Agent37 Tier 2).

Modes:
  f3   : 2026-27 real-ask OOS benchmark (props, game lines, 1Q/1H periods, micro-components)
  hist : full-season walk-forward folds (2023-24 -> 2024-25, +2024-25 -> 2025-26),
         calibration only (historical asks are consensus-fair/synthetic; NO ROI claim)

Within a fold / game simulation, all rolling features and ratings use strictly earlier games.
"""
import argparse
import json
import math
import os
import time
import numpy as np
import pandas as pd

import sim_v2_nba as m
import v1_baselines as v1
from sim_v2_common import (log, save_json, calib_metrics, roi_cells, bh_qvalues,
                           safety_cushion, barely_hit_flag, parse_team_suffix)


def err_accum(prefix, pred, actual, q10=None, q90=None):
    p = np.asarray(pred, dtype=float)
    a = np.asarray(actual, dtype=float)
    mask = np.isfinite(p) & np.isfinite(a)
    p = p[mask]
    a = a[mask]
    out = {
        f"{prefix}_n": int(len(p)),
        f"{prefix}_sum_err": float(np.sum(p - a)),
        f"{prefix}_sum_abs": float(np.sum(np.abs(p - a))),
        f"{prefix}_sum_sq": float(np.sum((p - a) ** 2)),
        f"{prefix}_sum_pred": float(np.sum(p)),
        f"{prefix}_sum_act": float(np.sum(a)),
    }
    if q10 is not None and q90 is not None:
        q10 = np.asarray(q10, dtype=float)[mask]
        q90 = np.asarray(q90, dtype=float)[mask]
        out[f"{prefix}_n_q"] = int(len(a))
        out[f"{prefix}_cov10"] = float(np.sum(a <= q10))
        out[f"{prefix}_cov90"] = float(np.sum(a <= q90))
    return out


def merge_acc(dst, src):
    for k, v in src.items():
        if isinstance(v, (int, float)):
            dst[k] = dst.get(k, 0) + v


def safety_agg(rec, acc, family, sigma_col="sim_sd"):
    """Accumulate safety-cushion / barely-hit / inverse counterfactual aggregates."""
    fam = acc.setdefault(family, {"n": 0, "wins": 0, "losses": 0, "barely_hits": 0,
                                  "cushion_sum": 0.0, "cushion_win_sum": 0.0,
                                  "cushion_loss_sum": 0.0, "abs_cushion_sum": 0.0,
                                  "inverse_would_hit": 0, "inverse_sweat_events": 0,
                                  "sweat_n": 0, "p_win_sum": 0.0,
                                  "barely_p_win_sum": 0.0, "loss_p_win_sum": 0.0,
                                  "inverse_expected_hit": 0.0})
    fam["n"] += 1
    hit = float(rec.get("hit", np.nan))
    if not np.isfinite(hit):
        return
    fam["wins"] += int(hit > 0.5)
    fam["losses"] += int(hit <= 0.5)
    fam["p_win_sum"] += float(rec.get("p_sim", np.nan))
    fam["cushion_sum"] += float(rec.get("cushion", np.nan))
    fam["abs_cushion_sum"] += abs(float(rec.get("cushion", np.nan)))
    if hit > 0.5:
        fam["cushion_win_sum"] += float(rec.get("cushion", np.nan))
    else:
        fam["cushion_loss_sum"] += float(rec.get("cushion", np.nan))
    flag = bool(rec.get("barely_hit", False))
    if flag:
        fam["barely_hits"] += 1
        fam["barely_p_win_sum"] += float(rec.get("p_sim", np.nan))
        fam["inverse_sweat_events"] += 1
        fam["sweat_n"] += 1
        if bool(rec.get("inverse_hit", False)):
            fam["inverse_would_hit"] += 1
        fam["inverse_expected_hit"] += float(rec.get("inverse_p", np.nan))
    if hit <= 0.5:
        fam["inverse_sweat_events"] += 1
        fam["sweat_n"] += 1
        fam["loss_p_win_sum"] += float(rec.get("p_sim", np.nan))
        if bool(rec.get("inverse_hit", False)):
            fam["inverse_would_hit"] += 1
        fam["inverse_expected_hit"] += float(rec.get("inverse_p", np.nan))


def add_safety_fields(rec, actual, threshold, sigma, side, p_side, hit):
    rec["cushion"] = float(safety_cushion(actual, threshold, sigma, side))
    rec["barely_hit"] = bool(barely_hit_flag(actual, threshold, sigma, side, hit))
    inv_side = "under" if side in ("over", "yes", "yes_floor", "home", "away") else "over"
    rec["inverse_won"] = float(1.0 - hit) if np.isfinite(hit) else np.nan
    rec["inverse_hit"] = bool(rec["inverse_won"] > 0.5) if np.isfinite(rec["inverse_won"]) else False
    rec["inverse_p"] = float(1.0 - p_side) if np.isfinite(p_side) else np.nan
    return rec


def build_v1_props_features(props, box_feat, data):
    feat = box_feat.rename(columns={"name_key": "player_key", "gid": "game_id"}).copy()
    feat["game_id"] = feat["game_id"].astype(str)
    feat["player_key"] = feat["player_key"].astype(str).str.lower()
    feat = feat.drop(columns=["team", "date"], errors="ignore")
    p = props.copy()
    p["game_id"] = p["game_id"].astype(str)
    p["player_key"] = p["player_key"].astype(str).str.lower()
    p = p.merge(feat, on=["player_key", "game_id"], how="left")
    p["market_short"] = p["market_type"].map(m.MK_MAP)
    for short in ["pts", "reb", "ast", "tpm"]:
        mm, ss = m.shrink_feat(p, short)
        p[f"fmean_{short}"] = mm
        p[f"fsd_{short}"] = ss
    mm, ss = m.shrink_feat(p, "mins")
    p["fmin_mean"] = mm
    p["fmin_sd"] = ss
    p["start_rate"] = p["start_rate"].fillna(0.5)
    return p


def v1_props_for_game(rng, N, props_game, path_v1, params_v1, blow, vr, home_team, away_team):
    recs = []
    if len(props_game) == 0:
        return recs
    for (pkey, short), grp in props_game.groupby(["player_key", "market_short"], sort=False):
        r0 = grp.iloc[0]
        mval = float(r0[f"fmean_{short}"])
        sdval = float(r0[f"fsd_{short}"])
        team = m.norm_team(r0["team"])
        team_is_home = team == home_team
        out = v1.simulate_v1_player_stat(
            rng, N, path_v1, mval, sdval, float(r0["fmin_mean"]), float(r0["fmin_sd"]),
            float(r0["start_rate"]) if pd.notna(r0["start_rate"]) else 0.5,
            blow, short, team_is_home, vr.get(short, 1.0))
        if out is None:
            continue
        X, _ = out
        lines = grp["line"].to_numpy(float)
        uniq = np.unique(lines[np.isfinite(lines)])
        po = {float(l): float(np.mean(X > l)) for l in uniq}
        for _, r in grp.iterrows():
            line = float(r["line"])
            if not np.isfinite(line) or line not in po:
                continue
            p_over = po[line]
            side_yes = str(r["side"]).lower() == "yes"
            p_side = p_over if side_yes else 1.0 - p_over
            recs.append({
                "market_type": r["market_type"], "side": str(r["side"]).lower(), "line": line,
                "ask": float(r["ask"]), "bid": float(r["bid"]), "hit": float(r["hit"]),
                "p_sim": float(p_side), "p_over": float(p_over),
                "model_p": float(r["model_p"]) if pd.notna(r.get("model_p", np.nan)) else np.nan,
                "player_key": pkey, "team": team, "game_id": str(r["game_id"]),
                "game_date_pt": str(r["game_date_pt"]), "stat": short,
                "sim_mean": float(X.mean()), "sim_sd": float(X.std()),
                "sim_q10": float(np.quantile(X, 0.10)), "sim_q90": float(np.quantile(X, 0.90)),
                "actual": np.nan, "n_paths": int(N),
            })
    return recs


def run_f3(args, stage, data, box_feat, outdir):
    N = args.paths
    shard = args.shard
    shards = args.shards
    seed = args.seed
    rng = np.random.default_rng(seed + 1009 * shard)
    train_seasons = ["2023-24", "2024-25", "2025-26"]
    params = m.fit_game_params(data["tg"][data["tg"].season.isin(train_seasons)])
    if args.param_override:
        with open(args.param_override) as f:
            ov = json.load(f)
        for k, v in ov.get("nba", {}).items():
            if k in params:
                params[k] = float(v)
    # apply auto-tune shared scale params for round 2
    if getattr(args, "round", 1) >= 2:
        # V2.1 closed-loop auto-fix adjustments are applied through override file
        pass
    path_v1_params, blow, vr = v1.prep_v1_nba(data, train_seasons)

    props_all = data["f3_props"].copy()
    props_all["game_id"] = props_all["game_id"].astype(str)
    props_all["game_date_pt"] = pd.to_datetime(props_all["game_date_pt"]).dt.strftime("%Y-%m-%d")
    props_v1_feat = build_v1_props_features(props_all, box_feat, data)
    game_legs = data["f3_game"].copy()
    game_legs["game_id"] = game_legs["game_id"].astype(str)
    periods = data["periods"].copy()
    # map periods event key -> game_id (2026-27)
    ng = data["ng"]
    ev_map = {}
    for r in ng.itertuples(index=False):
        d = pd.Timestamp(r.date_et)
        away = m.E2K.get(r.away, r.away)
        home = m.E2K.get(r.home, r.home)
        key = d.strftime("%y%b%d").upper() + away + home
        ev_map[key] = str(r.gid)
    periods["event_key"] = periods["gid"].astype(str)
    periods["game_id"] = periods["event_key"].map(ev_map)

    # games to simulate: union of props, game legs, periods (mapped); require game + box coverage
    ng_ids = set(ng["game_id"].astype(str).unique())
    box_ids = set(data["box"]["gid"].astype(str).unique())
    valid_ids = ng_ids & box_ids
    props_raw_n = len(props_all)
    props_all = props_all[props_all.game_id.isin(valid_ids)].copy()
    props_v1_feat = props_v1_feat[props_v1_feat.game_id.isin(valid_ids)].copy()
    game_legs = game_legs[game_legs.game_id.isin(valid_ids)].copy()
    periods = periods[periods["game_id"].isin(valid_ids)].copy()
    log(f"coverage: valid_games={len(valid_ids)} props_rows_kept={len(props_all)}/{props_raw_n} ({len(props_all)/max(props_raw_n,1):.3f})")
    gids = set(props_all.game_id.unique()) | set(game_legs.game_id.unique())
    gids |= set(periods["game_id"].dropna().unique())
    gids = sorted(gids)
    my_gids = [g for i, g in enumerate(gids) if i % shards == shard]
    log(f"shard {shard}/{shards} f3 games={len(my_gids)} of {len(gids)} N={N}")

    props_recs = {"V2": [], "V1": []}
    game_recs = {"V2": [], "V1": []}
    period_recs = {"V2": [], "V1": []}
    micro_rows = []
    team_q = {k: [] for k in ["total", "margin", "H", "A", "q1_total", "h1_total"]}
    team_q_v1 = {k: [] for k in ["total", "margin", "H", "A", "q1_total", "h1_total"]}
    safety = {}
    anchor_counts = {}
    runtime_games = []
    box_by_gid = {k: v for k, v in data["box"].groupby("gid")}
    ng_by_gid = {str(r.gid): r for r in ng.itertuples(index=False)}
    periods_by_gid = {k: v for k, v in periods[periods.game_id.notna()].groupby("game_id")}
    gamelegs_by_gid = {k: v for k, v in game_legs.groupby("game_id")}
    props_by_gid = {k: v for k, v in props_all.groupby("game_id")}
    props_v1_by_gid = {k: v for k, v in props_v1_feat.groupby("game_id")}

    for gi, gid in enumerate(my_gids):
        if gid not in ng_by_gid:
            continue
        t0 = time.time()
        row = ng_by_gid[gid]
        try:
            pr = props_by_gid.get(gid, pd.DataFrame())
            path = m.simulate_nba_game(rng, N, data, gid, params, anchor_df=game_legs,
                                       props_gid=pr if len(pr) else None, box_feat=box_feat,
                                       anchor_mode="consensus")
        except Exception as e:
            log("sim fail", gid, repr(e))
            continue
        anchor_counts[path["anchor"].get("source", "none")] = anchor_counts.get(path["anchor"].get("source", "none"), 0) + 1
        # V1 path (same expected scores for like-for-like anchor)
        hrow, arow = m.get_game_rows(data, gid=gid)
        eh, ea = path["exp_h"], path["exp_a"]
        path_v1 = v1.sim_v1_nba_paths(rng, N, eh, ea, path_v1_params)
        path_v1["home_team"] = path["home_team"]
        path_v1["away_team"] = path["away_team"]
        path_v1["game_id"] = gid

        # team quantile pairs
        if gid in ng_by_gid:
            rr = ng_by_gid[gid]
            actuals = {
                "total": float(rr.home_score) + float(rr.away_score),
                "margin": float(rr.home_score) - float(rr.away_score),
                "H": float(rr.home_score), "A": float(rr.away_score),
                "q1_total": float(rr.q1_home) + float(rr.q1_away) if pd.notna(rr.q1_home) else np.nan,
                "h1_total": float(rr.h1_home) + float(rr.h1_away) if pd.notna(rr.h1_home) else np.nan,
            }
            for key, av in actuals.items():
                if not np.isfinite(av):
                    continue
                for tag, pth, store in [("V2", path, team_q), ("V1", path_v1, team_q_v1)]:
                    arr = pth[key]
                    entry = {"game_id": gid, "actual": av}
                    for q in [5, 10, 25, 50, 75, 90, 95]:
                        entry[f"q{q:02d}"] = float(np.quantile(arr, q / 100.0))
                    store[key].append(entry)

        # props
        if len(pr) > 0:
            recs_v2 = m.eval_nba_props(path, pr, data["box"])
            props_recs["V2"] += recs_v2
            pv1 = props_v1_by_gid.get(gid, pd.DataFrame())
            recs_v1 = v1_props_for_game(rng, N, pv1, path_v1, path_v1_params, blow, vr,
                                        path["home_team"], path["away_team"])
            # fill actual for V1 from box
            boxg = box_by_gid.get(gid)
            if boxg is not None and len(recs_v1):
                bidx = boxg.set_index("name_key")
                for r in recs_v1:
                    nk = str(r["player_key"]).lower()
                    if nk in bidx.index:
                        r["actual"] = float(bidx.loc[nk, r["stat"]]) if not isinstance(bidx.loc[nk], pd.DataFrame) else float(bidx.loc[nk].iloc[0][r["stat"]])
            props_recs["V1"] += recs_v1
            # safety audit for props V2/V1
            for tag, recs in [("V2", recs_v2), ("V1", recs_v1)]:
                for r in recs:
                    if not np.isfinite(r.get("actual", np.nan)):
                        continue
                    side = "over" if r["side"] == "yes" else "under"
                    add_safety_fields(r, r["actual"], r["line"], r["sim_sd"], side, r["p_sim"], r["hit"])
                    safety_agg(r, safety, f"{tag}|props|{r['market_type']}")
                    safety_agg(r, safety, f"{tag}|props|all")

        # game lines
        gl = gamelegs_by_gid.get(gid, pd.DataFrame())
        if len(gl) > 0:
            ht, at = path["home_team"], path["away_team"]
            for _, r in gl.iterrows():
                p2 = m.game_p_yes(r, path, ht, at)
                p1 = m.game_p_yes(r, path_v1, ht, at)
                if not np.isfinite(p2) and not np.isfinite(p1):
                    continue
                side_yes = str(r["side"]).lower() == "yes"
                p2s = p2 if side_yes else 1.0 - p2 if np.isfinite(p2) else np.nan
                p1s = p1 if side_yes else 1.0 - p1 if np.isfinite(p1) else np.nan
                hit = float(r["hit"]) if pd.notna(r["hit"]) else np.nan
                mt = r["market_type"]
                # sigma for cushion
                if mt == "total":
                    actual = float(r["home_score"]) + float(r["away_score"])
                    threshold = float(r["line"])
                    sigma = float(path["total"].std())
                    side = "over" if side_yes else "under"
                elif mt == "spread":
                    suf = str(r["ticker"]).split("-")[-1]
                    codes = [m.E2K.get(ht, ht), m.E2K.get(at, at), ht, at]
                    tcode, _ = parse_team_suffix(suf, codes)
                    tc = m.norm_team(m.K2E.get(tcode, tcode)) if tcode else None
                    if tc == ht:
                        actual = float(r["home_score"]) - float(r["away_score"])
                    elif tc == at:
                        actual = float(r["away_score"]) - float(r["home_score"])
                    else:
                        actual = np.nan
                    threshold = float(r["line"])
                    sigma = float(path["margin"].std())
                    side = "over" if side_yes else "under"
                else:
                    actual = np.nan
                    threshold = np.nan
                    sigma = np.nan
                    side = "over"
                for tag, ps in [("V2", p2s), ("V1", p1s)]:
                    rec = {"game_id": gid, "market_type": mt, "side": str(r["side"]).lower(),
                           "line": float(r["line"]) if pd.notna(r["line"]) else np.nan,
                           "ask": float(r["ask"]), "bid": float(r["bid"]), "hit": hit,
                           "p_sim": float(ps) if np.isfinite(ps) else np.nan,
                           "game_date_pt": str(r["game_date_pt"])}
                    if np.isfinite(actual) and np.isfinite(ps):
                        add_safety_fields(rec, actual, threshold, sigma, side, ps, hit)
                        safety_agg(rec, safety, f"{tag}|game|{mt}")
                        safety_agg(rec, safety, f"{tag}|game|all")
                    game_recs[tag].append(rec)

        # periods
        pg = periods_by_gid.get(gid, pd.DataFrame())
        if len(pg) > 0:
            ht, at = path["home_team"], path["away_team"]
            event_away = m.E2K.get(at, at)
            event_home = m.E2K.get(ht, ht)
            for _, r in pg.iterrows():
                p2 = m.period_p_yes(r, path, r["period"], event_away, event_home)
                p1 = m.period_p_yes(r, path_v1, r["period"], event_away, event_home)
                if not np.isfinite(p2) and not np.isfinite(p1):
                    continue
                side_yes = str(r["side"]).upper() == "YES"
                p2s = p2 if side_yes else 1.0 - p2 if np.isfinite(p2) else np.nan
                p1s = p1 if side_yes else 1.0 - p1 if np.isfinite(p1) else np.nan
                hit = float(r["hit"]) if pd.notna(r["hit"]) else np.nan
                # actual & sigma for safety audit
                if r["period"] == "1Q":
                    a_s, h_s = path["q1_away"], path["q1_home"]
                else:
                    a_s, h_s = path["h1_away"], path["h1_home"]
                mt = r["mtype"]
                actual = np.nan
                threshold = np.nan
                sigma = np.nan
                side = "over"
                if mt == "TOTAL":
                    actual = float(ng_by_gid[gid].q1_home + ng_by_gid[gid].q1_away) if r["period"] == "1Q" else float(ng_by_gid[gid].h1_home + ng_by_gid[gid].h1_away)
                    threshold = float(r["strike"])
                    sigma = float((h_s + a_s).std())
                    side = "over" if side_yes else "under"
                elif mt in ("SPREAD", "TEAMTOTAL", "WINNER"):
                    suf = str(r["suffix"])
                    tcode, _ = parse_team_suffix(suf, [event_away, event_home])
                    if mt == "TEAMTOTAL" and tcode in (event_away, event_home):
                        actual = float(ng_by_gid[gid].q1_away if tcode == event_away else ng_by_gid[gid].q1_home) if r["period"] == "1Q" else float(ng_by_gid[gid].h1_away if tcode == event_away else ng_by_gid[gid].h1_home)
                        threshold = float(r["strike"])
                        sigma = float((a_s if tcode == event_away else h_s).std())
                        side = "over" if side_yes else "under"
                    elif mt == "SPREAD" and tcode in (event_away, event_home):
                        if tcode == event_away:
                            actual = float(ng_by_gid[gid].q1_away - ng_by_gid[gid].q1_home) if r["period"] == "1Q" else float(ng_by_gid[gid].h1_away - ng_by_gid[gid].h1_home)
                            sigma = float((a_s - h_s).std())
                        else:
                            actual = float(ng_by_gid[gid].q1_home - ng_by_gid[gid].q1_away) if r["period"] == "1Q" else float(ng_by_gid[gid].h1_home - ng_by_gid[gid].h1_away)
                            sigma = float((h_s - a_s).std())
                        threshold = float(r["strike"])
                        side = "over" if side_yes else "under"
                    elif mt == "WINNER" and tcode in (event_away, event_home):
                        actual = 1.0 if (tcode == event_away and (a_s > h_s)) or (tcode == event_home and (h_s > a_s)) else 0.0
                        threshold = 0.5
                        sigma = 1.0
                        side = "over" if side_yes else "under"
                for tag, ps in [("V2", p2s), ("V1", p1s)]:
                    rec = {"game_id": gid, "market_type": mt, "period": r["period"],
                           "side": str(r["side"]).lower(), "line": float(r["strike"]),
                           "ask": float(r["ask_s"]), "bid": float(r["bid_s"]), "hit": hit,
                           "p_sim": float(ps) if np.isfinite(ps) else np.nan,
                           "game_date_pt": str(r["gamedate"])}
                    if np.isfinite(actual) and np.isfinite(ps):
                        add_safety_fields(rec, actual, threshold, sigma, side, ps, hit)
                        safety_agg(rec, safety, f"{tag}|periods|{mt}")
                        safety_agg(rec, safety, f"{tag}|periods|all")
                    period_recs[tag].append(rec)

        # micro components (actual players in box)
        boxg = box_by_gid.get(gid)
        if boxg is not None and len(boxg) > 0:
            mrows = m.player_micro_records(path, boxg, path["rosters"])
            # also add V1 minute/stat micro rows for comparison
            v1rows = []
            for tm, psim in path["players"].items():
                roster = psim["roster"]
                for j, prow in roster.iterrows():
                    nk = str(prow["name_key"]).lower()
                    bx = boxg[(boxg.name_key == nk)]
                    if len(bx) == 0 or float(bx.iloc[0]["minutes"]) <= 0:
                        continue
                    a = bx.iloc[0]
                    # use V2 roster feature values as pregame inputs for V1 too
                    mu_min = float(prow["mins_m"])
                    sd_min = float(prow["mins_sd"])
                    st_f = float(prow["is_starter"])
                    tm_home = tm == path["home_team"]
                    mvp = v1.v1_minutes_paths(rng, N, path_v1, mu_min, sd_min, st_f, blow, tm_home)
                    row = {
                        "game_id": gid, "player": nk, "team": tm,
                        "is_starter": bool(st_f >= 0.5),
                        "team_margin": float(np.mean(path_v1["margin"] if tm_home else -path_v1["margin"])),
                        "abs_margin": float(np.mean(np.abs(path_v1["margin"]))),
                        "pred_minutes": float(mvp.mean()), "pred_minutes_sd": float(mvp.std()),
                        "pred_minutes_q10": float(np.quantile(mvp, 0.10)),
                        "pred_minutes_q90": float(np.quantile(mvp, 0.90)),
                        "actual_minutes": float(a["minutes"]),
                        "foul_trouble_prob": np.nan,
                        "q_min_pred": [np.nan] * 4,
                    }
                    for stat in ["pts", "reb", "ast", "tpm"]:
                        mval = float(prow.get(stat + "_m", np.nan))
                        sdval = float(prow.get(stat + "_sd", np.nan))
                        out = v1.simulate_v1_player_stat(rng, N, path_v1, mval, sdval, mu_min, sd_min,
                                                         st_f, blow, stat, tm_home, 1.0)
                        if out is None:
                            arr = np.zeros(N)
                        else:
                            arr = out[0]
                        row[f"pred_{stat}"] = float(arr.mean())
                        row[f"pred_{stat}_sd"] = float(arr.std())
                        row[f"pred_{stat}_q10"] = float(np.quantile(arr, 0.10))
                        row[f"pred_{stat}_q90"] = float(np.quantile(arr, 0.90))
                        row[f"actual_{stat}"] = float(a[stat])
                        row[f"pred_{stat}_per_min"] = row[f"pred_{stat}"] / max(row["pred_minutes"], 1e-6)
                        row[f"actual_{stat}_per_min"] = float(a[stat]) / max(float(a["minutes"]), 1e-6)
                    row["pred_usage"] = np.nan
                    row["actual_usage"] = (float(a["fga"]) + 0.44 * float(a["fta"])) / max(float(a["minutes"]), 1e-6)
                    for c in ["pred_fga", "pred_tpa", "pred_fta", "pred_fga_per_min", "pred_tpa_per_min",
                              "pred_fta_per_min", "actual_fga_per_min", "actual_tpa_per_min", "actual_fta_per_min"]:
                        row[c] = np.nan
                    v1rows.append(row)
            for r in mrows:
                r["engine"] = "V2"
            for r in v1rows:
                r["engine"] = "V1"
            micro_rows += mrows + v1rows
        runtime_games.append(time.time() - t0)

    # write temp per-shard parquet dumps (aggregated locally then removed)
    os.makedirs(outdir, exist_ok=True)
    for tag in ["V2", "V1"]:
        if props_recs[tag]:
            pd.DataFrame(props_recs[tag]).to_parquet(os.path.join(outdir, f"nba_props_{tag}_{shard}.parquet"), index=False)
        if game_recs[tag]:
            pd.DataFrame(game_recs[tag]).to_parquet(os.path.join(outdir, f"nba_game_{tag}_{shard}.parquet"), index=False)
        if period_recs[tag]:
            pd.DataFrame(period_recs[tag]).to_parquet(os.path.join(outdir, f"nba_periods_{tag}_{shard}.parquet"), index=False)
    if micro_rows:
        pd.DataFrame(micro_rows).to_parquet(os.path.join(outdir, f"nba_micro_{shard}.parquet"), index=False)
    summary = {
        "mode": "f3", "shard": shard, "shards": shards, "n_paths": N, "seed": seed,
        "round": getattr(args, "round", 1),
        "n_games": len(runtime_games), "runtime_s": round(sum(runtime_games), 2),
        "anchor_counts": anchor_counts,
        "safety": safety,
        "team_quantiles": team_q, "team_quantiles_v1": team_q_v1,
        "params": params, "blow_v1": blow, "var_ratio_v1": vr,
    }
    save_json(summary, os.path.join(outdir, f"nba_f3_summary_{shard}.json"))
    log(f"shard {shard} done games={len(runtime_games)} t={round(sum(runtime_games),1)}s")


def run_hist(args, stage, data, box_feat, outdir):
    N = args.paths
    shard = args.shard
    shards = args.shards
    seed = args.seed
    rng = np.random.default_rng(seed + 2003 * shard)
    folds = [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")]
    hist_legs = data["hist_legs"]
    hist_legs["date"] = pd.to_datetime(hist_legs["date"])
    # tasks: (fold, train_seasons, test_season, gid)
    tasks = []
    fold_meta = {}
    for fold, train_seasons, test_season in folds:
        sub = hist_legs[hist_legs.season == test_season]
        gids = sorted(sub["gid"].unique())
        params = m.fit_game_params(data["tg"][data["tg"].season.isin(train_seasons)])
        if args.param_override:
            with open(args.param_override) as f:
                ov = json.load(f)
            for k, v in ov.get("nba", {}).items():
                if k in params:
                    params[k] = float(v)
        pv1, blow, vr = v1.prep_v1_nba(data, train_seasons)
        fold_meta[fold] = {"params": params, "v1_params": pv1, "blow": blow, "vr": vr,
                           "train_seasons": train_seasons, "test_season": test_season}
        for gid in gids:
            tasks.append((fold, gid))
    my_tasks = [t for i, t in enumerate(tasks) if i % shards == shard]
    log(f"shard {shard}/{shards} hist tasks={len(my_tasks)} of {len(tasks)} N={N}")
    props_recs = {"V2": [], "V1": []}
    team_q = {k: [] for k in ["total", "margin", "H", "A", "q1_total", "h1_total"]}
    team_q_v1 = {k: [] for k in ["total", "margin", "H", "A", "q1_total", "h1_total"]}
    legs_by_gid = {k: v for k, v in hist_legs.groupby("gid")}
    tg_by_gid = {k: v for k, v in data["tg"][data["tg"].season.isin(["2024-25", "2025-26"])].groupby("game_id")}
    for fold, gid in my_tasks:
        meta = fold_meta[fold]
        params = meta["params"]
        test_season = meta["test_season"]
        try:
            hrow, arow = m.get_game_rows(data, season=test_season, gid=gid)
        except Exception:
            continue
        eh = m.exp_scores(hrow, params)
        ea = m.exp_scores(arow, params)
        path = m.sim_game_paths(rng, N, eh, ea, params)
        path_v1 = v1.sim_v1_nba_paths(rng, N, eh, ea, meta["v1_params"])
        # quantiles actual
        tgrows = tg_by_gid.get(gid)
        if tgrows is not None and len(tgrows) == 2:
            hr = tgrows[tgrows.home == 1].iloc[0]
            ar = tgrows[tgrows.home == 0].iloc[0]
            actuals = {"total": float(hr.team_pts + hr.opp_pts), "margin": float(hr.team_pts - hr.opp_pts),
                       "H": float(hr.team_pts), "A": float(ar.team_pts)}
            if pd.notna(hr.get("q1_team_pts")) and pd.notna(ar.get("q1_team_pts")):
                actuals["q1_total"] = float(hr.q1_team_pts + ar.q1_team_pts)
            else:
                actuals["q1_total"] = np.nan
            actuals["h1_total"] = np.nan
            for key, av in actuals.items():
                if not np.isfinite(av):
                    continue
                for tag, pth, store in [("V2", path, team_q), ("V1", path_v1, team_q_v1)]:
                    arr = pth[key]
                    entry = {"game_id": gid, "season": test_season, "fold": fold, "actual": av}
                    for q in [5, 10, 25, 50, 75, 90, 95]:
                        entry[f"q{q:02d}"] = float(np.quantile(arr, q / 100.0))
                    store[key].append(entry)
        sub = legs_by_gid.get(gid)
        if sub is None or len(sub) == 0:
            continue
        # V2 hist player sim using hist_legs pregame features
        for (pkey, mkt), grp in sub.groupby(["player_key", "market"], sort=False):
            r0 = grp.iloc[0]
            mu_min = float(r0["f_min_mean"]) if pd.notna(r0["f_min_mean"]) else 24.0
            sd_min = float(r0["f_min_sd"]) if pd.notna(r0["f_min_sd"]) else 6.0
            fmean = float(r0["f_mean"]) if pd.notna(r0["f_mean"]) else 10.0
            fsd = float(r0["f_sd"]) if pd.notna(r0["f_sd"]) else 5.0
            st_f = float(r0["starter"]) if pd.notna(r0.get("starter", np.nan)) else 0.5
            team_is_home = int(r0["home"]) == 1
            # --- V2 state-driven minutes + team scaling ---
            tm_margin = path["margin"] if team_is_home else -path["margin"]
            abs_m = np.abs(tm_margin)
            blowf = np.where(st_f >= 0.5, np.clip(1.0 - 0.011 * np.maximum(0.0, abs_m - 12.0), 0.55, 1.05),
                             np.clip(1.0 + 0.013 * np.maximum(0.0, abs_m - 12.0), 1.0, 1.35))
            early = rng.poisson(0.095 * mu_min, N)
            foulf = np.where(early >= 3, 0.80, np.where(early >= 2, 0.90, 1.0))
            sigma_m = float(np.clip(sd_min / max(mu_min, 1.0), 0.10, 0.38)) * 1.10
            mins = np.clip(mu_min * np.exp(rng.normal(0, sigma_m, N) - 0.5 * sigma_m ** 2) * blowf * foulf, 0, 44)
            team_pts = path["H"] if team_is_home else path["A"]
            exp_side = eh if team_is_home else ea
            eff_ratio = np.clip(team_pts / max(exp_side, 1.0), 0.55, 1.65)
            rate = fmean / max(mu_min, 4.0)
            mean_path = rate * mins * (0.35 + 0.65 * eff_ratio)
            sd_path = fsd * np.sqrt(np.clip(mean_path / max(fmean, 0.5), 0.20, 3.0))
            X2 = np.maximum(mean_path + rng.normal(0, 1, N) * sd_path, 0.0)
            # --- V1 ---
            out = v1.simulate_v1_player_stat(rng, N, path_v1, fmean, fsd, mu_min, sd_min, st_f,
                                             meta["blow"], mkt, team_is_home, meta["vr"].get(mkt, 1.0))
            X1 = out[0] if out is not None else np.zeros(N)
            lines = grp["line"].to_numpy(float)
            uniq = np.unique(lines[np.isfinite(lines)])
            po2 = {float(l): float(np.mean(X2 > l)) for l in uniq}
            po1 = {float(l): float(np.mean(X1 > l)) for l in uniq}
            for _, r in grp.iterrows():
                line = float(r["line"])
                if not np.isfinite(line) or line not in po2:
                    continue
                side_yes = str(r["side"]).upper() == "YES"
                for tag, po, X in [("V2", po2, X2), ("V1", po1, X1)]:
                    p_over = po[line]
                    p_side = p_over if side_yes else 1.0 - p_over
                    props_recs[tag].append({
                        "fold": fold, "season": test_season, "market": mkt,
                        "side": str(r["side"]).lower(), "line": line,
                        "ask": float(r["ask"]) if pd.notna(r["ask"]) else np.nan,
                        "fair": float(r["fair"]) if pd.notna(r["fair"]) else np.nan,
                        "hit": float(r["hit"]) if pd.notna(r["hit"]) else np.nan,
                        "p_sim": float(p_side), "p_over": float(p_over),
                        "player_key": pkey, "game_id": gid, "game_date_pt": str(r["date"])[:10],
                        "stat": mkt, "sim_mean": float(X.mean()), "sim_sd": float(X.std()),
                        "actual": float(r["actual"]) if pd.notna(r["actual"]) else np.nan,
                    })
    os.makedirs(outdir, exist_ok=True)
    for tag in ["V2", "V1"]:
        if props_recs[tag]:
            pd.DataFrame(props_recs[tag]).to_parquet(os.path.join(outdir, f"nba_hist_props_{tag}_{shard}.parquet"), index=False)
    summary = {"mode": "hist", "shard": shard, "shards": shards, "n_paths": N, "seed": seed,
               "n_tasks": len(my_tasks), "team_quantiles": team_q, "team_quantiles_v1": team_q_v1,
               "fold_meta": {f: {"params": fm["params"], "blow": fm["blow"], "vr": fm["vr"]} for f, fm in fold_meta.items()}}
    save_json(summary, os.path.join(outdir, f"nba_hist_summary_{shard}.json"))
    log(f"shard {shard} hist done tasks={len(my_tasks)}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["f3", "hist"], default="f3")
    ap.add_argument("--paths", type=int, default=int(os.environ.get("SIM_PATHS", "100000")))
    ap.add_argument("--shard", type=int, default=int(os.environ.get("AGENT37_SHARD_INDEX", "0")))
    ap.add_argument("--shards", type=int, default=int(os.environ.get("AGENT37_SHARD_COUNT", "1")))
    ap.add_argument("--seed", type=int, default=20261228)
    ap.add_argument("--outdir", default=os.environ.get("AGENT37_OUTPUT_DIR", "./work/nba_out"))
    ap.add_argument("--param-override", default=None)
    ap.add_argument("--round", type=int, default=1)
    args = ap.parse_args()
    stage = m.find_stage()
    data = m.load_nba_stage(stage)
    box_feat = m.build_box_features(data["box"])
    if args.mode == "f3":
        run_f3(args, stage, data, box_feat, args.outdir)
    else:
        run_hist(args, stage, data, box_feat, args.outdir)


if __name__ == "__main__":
    main()
