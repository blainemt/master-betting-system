#!/usr/bin/env python3
"""V2 NFL vectorized drive / down-distance state-machine simulator.

Pillars implemented:
  - drive-level state machine: field position, down/distance, clock, score, PROE / score-scripted play calling
  - scoreboard-driven coaching: trailing pass-rate surge, leading run clock-chew, 4th-down go/FG/punt, OT
  - context adjustments: team pass/run profile, shared latent game shocks (pace, offense flatness, script)
  - sharp-consensus residual anchor from pregame spread/total
  - player volume attribution (pass att/yds, rush att/yds, targets/receptions/rec yds/air yds, RZ touches)
"""
import math
import os
import re
import numpy as np
import pandas as pd
from sim_v2_common import (log, save_json, calib_metrics, roi_cells, bh_qvalues,
                           parse_team_suffix, safety_cushion, barely_hit_flag, mean_sd_bias)

TEAM_ALIASES = {"LAR": "LA", "WSH": "WAS", "JAC": "JAX", "LVR": "LV", "SFO": "SF",
                "TAM": "TB", "NWE": "NE", "GNB": "GB", "KAN": "KC", "NOR": "NO", "SD": "LAC"}
NFL_POS_MEAN = {"QB": {"pass_yds": 220.0, "att": 33.0},
                "RB": {"rush_yds": 38.0, "carries": 10.0, "rec": 2.5, "rec_yds": 20.0, "targets": 3.2, "air": 15.0},
                "WR": {"rec": 3.8, "rec_yds": 48.0, "targets": 6.0, "air": 65.0, "carries": 0.5, "rush_yds": 3.0},
                "TE": {"rec": 2.7, "rec_yds": 28.0, "targets": 4.0, "air": 35.0, "carries": 0.0, "rush_yds": 0.0}}


def find_stage():
    cands = []
    base = os.environ.get("AGENT37_INPUT_DIR", "")
    if base:
        cands += [os.path.join(base, "stage"), base]
    cands += [os.path.join(os.getcwd(), "stage"),
              "/workspace/master-betting/research/game_sim/stage"]
    for c in cands:
        if os.path.exists(os.path.join(c, "nfl_games.parquet")):
            return c
    for root, dirs, files in os.walk(base or "."):
        if "nfl_games.parquet" in files:
            return root
        if root.count(os.sep) > 4:
            dirs[:] = []
    raise FileNotFoundError("stage dir not found")


def load_nfl_stage(stage):
    games = pd.read_parquet(f"{stage}/nfl_games.parquet")
    games["gameday"] = pd.to_datetime(games["gameday"])
    for c in ["home_score", "away_score", "spread_line", "total_line"]:
        games[c] = pd.to_numeric(games[c], errors="coerce")
    drives = pd.read_parquet(f"{stage}/nfl_pbp_drives.parquet")
    quarters = pd.read_parquet(f"{stage}/nfl_pbp_quarters.parquet")
    week = pd.read_parquet(f"{stage}/nfl_week.parquet")
    clean = pd.read_parquet(f"{stage}/nfl_clean.parquet")
    clean["date"] = pd.to_datetime(clean["date"])
    f3_props = pd.read_parquet(f"{stage}/nfl_f3_props.parquet")
    f3_props["date"] = pd.to_datetime(f3_props["date"])
    f3_props["game_date_pt"] = f3_props["date"].dt.strftime("%Y-%m-%d")
    f3_game = pd.read_parquet(f"{stage}/f3_game_legs.parquet")
    f3_game_nfl = f3_game[f3_game.sport == "NFL"].copy()
    f3_game_nfl["game_date_pt"] = pd.to_datetime(f3_game_nfl["game_date_pt"]).dt.strftime("%Y-%m-%d")
    return dict(games=games, drives=drives, quarters=quarters, week=week, clean=clean,
                f3_props=f3_props, f3_game=f3_game_nfl)


def build_team_games(games):
    g = games.dropna(subset=["home_score", "away_score"]).copy()
    g["season"] = g["season"].astype(int)
    home = pd.DataFrame({
        "game_id": g["game_id"], "season": g["season"], "week": g["week"], "date": g["gameday"],
        "team": g["home_team"], "opp": g["away_team"], "home": 1.0,
        "team_pts": g["home_score"], "opp_pts": g["away_score"],
        "spread_line": g["spread_line"], "total_line": g["total_line"],
    })
    away = pd.DataFrame({
        "game_id": g["game_id"], "season": g["season"], "week": g["week"], "date": g["gameday"],
        "team": g["away_team"], "opp": g["home_team"], "home": 0.0,
        "team_pts": g["away_score"], "opp_pts": g["home_score"],
        "spread_line": g["spread_line"], "total_line": g["total_line"],
    })
    tg = pd.concat([home, away], ignore_index=True)
    tg["margin"] = tg["team_pts"] - tg["opp_pts"]
    tg = tg.sort_values(["season", "team", "date", "game_id"]).reset_index(drop=True)
    for col, name in [("team_pts", "prior_pts"), ("opp_pts", "prior_opp")]:
        s = tg.groupby(["season", "team"], sort=False)[col].shift(1)
        tg[name + "_raw"] = s.groupby([tg["season"], tg["team"]]).transform(lambda x: x.rolling(10, min_periods=1).mean())
        tg[name + "_n"] = s.groupby([tg["season"], tg["team"]]).transform(lambda x: x.rolling(10, min_periods=1).count()).fillna(0)
    mu_prior = 21.8
    w = 5.0
    tg["off"] = (tg["prior_pts_raw"].fillna(mu_prior) * tg["prior_pts_n"] + mu_prior * w) / (tg["prior_pts_n"] + w)
    tg["def"] = (tg["prior_opp_raw"].fillna(mu_prior) * tg["prior_opp_n"] + mu_prior * w) / (tg["prior_opp_n"] + w)
    r = tg[["game_id", "team", "off", "def"]].rename(columns={"team": "opp", "off": "off_opp", "def": "def_opp"})
    tg = tg.merge(r, on=["game_id", "opp"], how="left")
    for c in ["off", "def", "off_opp", "def_opp"]:
        tg[c] = tg[c].fillna(mu_prior)
    return tg


def fit_nfl_params(train_tg):
    tr = train_tg.dropna(subset=["team_pts", "off", "def_opp"]).copy()
    mu = float(tr.team_pts.mean())
    X = np.column_stack([tr.off.to_numpy(float) - mu, tr.def_opp.to_numpy(float) - mu,
                         tr.home.to_numpy(float)])
    y = tr.team_pts.to_numpy(float) - mu
    coef, *_ = np.linalg.lstsq(X, y, rcond=None)
    pred = mu + X @ coef
    res = tr.team_pts.to_numpy(float) - pred
    sd_team = float(np.std(res))
    tmp = pd.DataFrame({"game_id": tr.game_id.to_numpy(), "home": tr.home.to_numpy(float), "res": res})
    h = tmp[tmp.home == 1].set_index("game_id")["res"]
    a = tmp[tmp.home == 0].set_index("game_id")["res"]
    j = pd.concat([h.rename("h"), a.rename("a")], axis=1).dropna()
    corr = float(j["h"].corr(j["a"])) if len(j) > 5 else 0.05
    p = {
        "mu": mu, "c_off": float(coef[0]), "c_def": float(coef[1]), "c_home": float(coef[2]),
        "sd_team": sd_team, "resid_corr": corr,
        # drive-machine constants (generic NFL physics, calibrated to historical scoring dispersion)
        "play_sec": 32.5, "base_pass_1": 0.46, "base_pass_2": 0.55, "base_pass_3": 0.78,
        "p_comp": 0.645, "p_sack": 0.055, "p_int": 0.023, "p_fumble": 0.008,
        "pass_yds_mean": 10.4, "rush_yds_mean": 4.5,
        "fg_logit_mid": 50.0, "fg_logit_slope": 7.0,
        "xp_pct": 0.94, "sd_pace": 0.045, "sd_off": 0.10, "sd_script": 0.08,
        "sack_yards": -7.0, "punt_net": 42.0,
    }
    return p


def build_nfl_player_features(week):
    """Strictly-prior rolling player features aligned to each player-week row.

    For row (player_id, season, week) the features use only weeks < current week in the same
    season (and prior season rows are excluded to avoid cross-season leakage; 8-game rolling).
    """
    w = week.sort_values(["player_id", "season", "week"]).copy()
    w["player_id"] = w["player_id"].astype(str)
    stat_cols = ["attempts", "passing_yards", "carries", "rushing_yards", "targets",
                 "receptions", "receiving_yards", "receiving_air_yards"]
    for c in stat_cols:
        w[c] = pd.to_numeric(w[c], errors="coerce").fillna(0.0)
    keys = [w["player_id"], w["season"]]
    out = pd.DataFrame({
        "player_id": w["player_id"], "season": w["season"], "week": w["week"],
        "game_id": w["game_id"], "team": w["team"], "position": w["position"],
        "position_group": w.get("position_group", w["position"]),
    })
    for c in stat_cols:
        s = w[c].astype(float)
        shifted = s.groupby(keys).shift(1)
        gs = shifted.groupby(keys)
        out[c + "_m"] = gs.rolling(8, min_periods=1).mean().reset_index(level=[0, 1], drop=True).reindex(w.index).to_numpy()
        out[c + "_sd"] = gs.rolling(8, min_periods=2).std().reset_index(level=[0, 1], drop=True).reindex(w.index).to_numpy()
        out[c + "_n"] = gs.rolling(8, min_periods=1).count().reset_index(level=[0, 1], drop=True).reindex(w.index).to_numpy()
    out["gp_prior"] = out["attempts_n"].fillna(0)
    return out


def feature_lookup(feat, season, week):
    sub = feat[(feat["season"] == season) & (feat["week"] == week)].copy()
    return sub


def team_roster_from_features(feat_season, team, prop_pids=None, prop_pos=None):
    """Return roster DataFrame for team with prior feature rows."""
    r = feat_season[feat_season["team"] == team].copy()
    r["involvement"] = r["targets_m"].fillna(0) + r["carries_m"].fillna(0) + r["attempts_m"].fillna(0)
    r = r.sort_values("involvement", ascending=False)
    # keep top skill players plus all prop-listed players
    top = r.head(12)
    if prop_pids:
        extra = r[r.player_id.isin(prop_pids)]
        r = pd.concat([top, extra[~extra.player_id.isin(top.player_id)]]).drop_duplicates("player_id")
    else:
        r = top
    return r.reset_index(drop=True)


def sim_game_paths(rng, N, exp_h, exp_a, params):
    p = params
    mu = p["mu"]
    z_pace = np.exp(rng.normal(0.0, p["sd_pace"], N))
    z_off = rng.normal(0.0, p["sd_off"], (N, 2))
    z_script = rng.normal(0.0, p["sd_script"], N)
    m_team = np.array([exp_a / mu, exp_h / mu], dtype=float)
    m_team = np.clip(m_team, 0.60, 1.55)

    qtr = np.zeros(N, dtype=np.int8)
    ot_started = np.zeros(N, dtype=bool)
    secs = np.full(N, 900.0)
    offense = rng.integers(0, 2, N, dtype=np.int8)
    yard = np.full(N, 75.0)  # distance to opponent end zone
    down = np.ones(N, dtype=np.int8)
    ytg = np.full(N, 10.0)
    active = np.ones(N, dtype=bool)
    pts = np.zeros((N, 2), dtype=np.int32)
    qs = np.zeros((N, 4, 2), dtype=np.int16)
    stats = {k: np.zeros((N, 2), dtype=np.int32) for k in
             ["plays", "drives", "pass_att", "comp", "pass_yds", "rush_att", "rush_yds",
              "first_downs", "sacks", "ints", "fumbles", "turnovers", "rz_plays", "rz_tds"]}
    current_drive_started = np.zeros(N, dtype=bool)

    for step in range(1500):
        idx = np.where(active)[0]
        if len(idx) == 0:
            break
        n = len(idx)
        q = qtr[idx]
        off = offense[idx]
        yl = yard[idx]
        dn = down[idx]
        need = ytg[idx]
        tleft = secs[idx]
        diff_home = pts[idx, 1] - pts[idx, 0]
        diff_off = np.where(off == 1, diff_home, -diff_home)
        late = q == 3
        m_off = m_team[off]
        m_def = m_team[1 - off]
        zo = z_off[idx, off]
        zs = z_script[idx]

        # 4th down decision
        fg_make_p = 1.0 / (1.0 + np.exp((yl + 17.0 - p["fg_logit_mid"]) / p["fg_logit_slope"]))
        go_4 = ((need <= 2.0) & (yl <= 55.0)) | (late & (diff_off < 0) & (diff_off >= -14) & (yl <= 55.0)) | \
               (late & (tleft < 180.0) & (diff_off < 0))
        fg_try = (dn == 4) & (yl <= 36.0) & (~go_4)
        punt = (dn == 4) & (yl > 36.0) & (~go_4) & (~fg_try)
        # FG attempts
        fg_idx = np.where(fg_try)[0]
        if len(fg_idx) > 0:
            # record drive attempt
            made = rng.random(len(fg_idx)) < fg_make_p[fg_idx]
            ii = idx[fg_idx]
            oo = off[fg_idx]
            pts[ii[made], oo[made]] += 3
            qfg = q[fg_idx]
            if (made & (qfg < 4)).any():
                mmask = made & (qfg < 4)
                qs[ii[mmask], qfg[mmask], oo[mmask]] += 3
            # possession flips
            new_off = 1 - oo
            offense[ii] = new_off.astype(np.int8)
            miss = ~made
            yard[ii[miss]] = np.clip(100.0 - yl[fg_idx][miss], 15.0, 90.0)
            yard[ii[made]] = 75.0
            down[ii] = 1
            ytg[ii] = 10.0
            dt = np.full(len(fg_idx), 8.0)
            new_left = tleft[fg_idx] - dt
            secs[ii] = new_left
            current_drive_started[ii] = False
            # quarter advance handled after all plays via a helper below; mark over paths
            # We'll process clock generically after outcomes; redo here with simple boundaries:
            over = new_left <= 0
            if over.any():
                oi = ii[over]
                for oq_val in range(0, 4):
                    m = q[fg_idx][over] == oq_val
                    if not m.any():
                        continue
                    jj = oi[m]
                    if oq_val < 3:
                        qtr[jj] = oq_val + 1
                        secs[jj] = 900.0
                    else:
                        tied = pts[jj, 0] == pts[jj, 1]
                        active[jj[~tied]] = False
                        ti = jj[tied]
                        if len(ti):
                            qtr[ti] = 4
                            ot_started[ti] = True
                            secs[ti] = 600.0
                otm = q[fg_idx][over] >= 4
                if otm.any():
                    jj = oi[otm]
                    tied = pts[jj, 0] == pts[jj, 1]
                    active[jj[~tied]] = False
                    ti = jj[tied]
                    if len(ti):
                        ot2 = qtr[ti] >= 5
                        if ot2.any():
                            ti2 = ti[ot2]
                            win = rng.integers(0, 2, len(ti2))
                            pts[ti2, win] += 2
                            active[ti2] = False
                        ti = ti[~ot2]
                        if len(ti):
                            qtr[ti] += 1
                            secs[ti] = 600.0
        # punt paths
        punt_idx = np.where(punt)[0]
        if len(punt_idx) > 0:
            ii = idx[punt_idx]
            oo = off[punt_idx]
            new_off = 1 - oo
            offense[ii] = new_off.astype(np.int8)
            yard[ii] = np.clip(100.0 - yl[punt_idx] + p["punt_net"], 10.0, 95.0)
            down[ii] = 1
            ytg[ii] = 10.0
            current_drive_started[ii] = False
            new_left = tleft[punt_idx] - 12.0
            secs[ii] = new_left
            over = new_left <= 0
            if over.any():
                oi = ii[over]
                for oq_val in range(0, 4):
                    m = q[punt_idx][over] == oq_val
                    if not m.any():
                        continue
                    jj = oi[m]
                    if oq_val < 3:
                        qtr[jj] = oq_val + 1
                        secs[jj] = 900.0
                    else:
                        tied = pts[jj, 0] == pts[jj, 1]
                        active[jj[~tied]] = False
                        ti = jj[tied]
                        if len(ti):
                            qtr[ti] = 4
                            ot_started[ti] = True
                            secs[ti] = 600.0
                otm = q[punt_idx][over] >= 4
                if otm.any():
                    jj = oi[otm]
                    tied = pts[jj, 0] == pts[jj, 1]
                    active[jj[~tied]] = False
                    ti = jj[tied]
                    if len(ti):
                        ot2 = qtr[ti] >= 5
                        if ot2.any():
                            ti2 = ti[ot2]
                            win = rng.integers(0, 2, len(ti2))
                            pts[ti2, win] += 2
                            active[ti2] = False
                        ti = ti[~ot2]
                        if len(ti):
                            qtr[ti] += 1
                            secs[ti] = 600.0

        # main scrimmage-play block (skip FG/punt paths already handled)
        if not (fg_try | punt).all():
            keep = idx[~(fg_try | punt)]
            idx = keep
            n = len(idx)
            if n == 0:
                continue
            q_s = qtr[idx]
            off_s = offense[idx]
            yl_s = yard[idx]
            dn_s = down[idx]
            need_s = ytg[idx]
            t_s = secs[idx]
            diff_home = pts[idx, 1] - pts[idx, 0]
            diff_off = np.where(off_s == 1, diff_home, -diff_home)
            late = q_s == 3
            m_off = m_team[off_s]
            m_def = m_team[1 - off_s]
            zo = z_off[idx, off_s]
            zs = z_script[idx]
            # record drive start
            new_drive = ~current_drive_started[idx]
            if new_drive.any():
                stats["drives"][idx[new_drive], off_s[new_drive]] += 1
                current_drive_started[idx[new_drive]] = True
            stats["plays"][idx, off_s] += 1

            base_pass = np.where(dn_s == 1, p["base_pass_1"], np.where(dn_s == 2, p["base_pass_2"],
                                np.where(dn_s == 3, p["base_pass_3"], 0.65)))
            late_boost = np.where(late & (diff_off < 0), 0.12, 0.0) \
                + np.where(late & (t_s < 600.0) & (diff_off <= -7), 0.12, 0.0) \
                + np.where(late & (t_s < 180.0) & (diff_off < 0), 0.10, 0.0)
            lead_chew = np.where(late & (diff_off > 0), -0.08, 0.0) \
                + np.where(late & (t_s < 600.0) & (diff_off >= 7), -0.16, 0.0) \
                + np.where(late & (t_s < 240.0) & (diff_off > 0), -0.10, 0.0)
            p_pass = np.clip(base_pass + 0.05 * (m_off - 1.0) + 0.35 * zs + late_boost + lead_chew, 0.12, 0.92)
            is_pass = rng.random(n) < p_pass

            yds = np.zeros(n, dtype=float)
            is_comp = np.zeros(n, dtype=bool)
            is_sack = np.zeros(n, dtype=bool)
            is_int = np.zeros(n, dtype=bool)
            is_fum = np.zeros(n, dtype=bool)
            is_inc = np.zeros(n, dtype=bool)
            pa = is_pass
            if pa.any():
                u1 = rng.random(n)
                sack = pa & (u1 < p["p_sack"] * (1.0 + 0.15 * zs))
                u2 = rng.random(n)
                inter = pa & (~sack) & (u2 < p["p_int"] * (1.0 + 0.20 * (m_def - 1.0)))
                comp = pa & (~sack) & (~inter) & (rng.random(n) < np.clip(p["p_comp"] + 0.12 * (m_off - 1.0) + 0.5 * zo, 0.35, 0.82))
                inc = pa & (~sack) & (~inter) & (~comp)
                py = np.maximum(0.0, rng.gamma(shape=2.0, scale=p["pass_yds_mean"] / 2.0, size=n)
                                * (0.45 + 0.55 * m_off + 0.10 * zo))
                py = np.where(comp, py, 0.0)
                sack_y = p["sack_yards"] + rng.normal(0, 3.5, n)
                yds = np.where(comp, py, np.where(sack, sack_y, 0.0))
                is_comp = comp; is_sack = sack; is_int = inter; is_inc = inc
                is_fum = pa & (~sack) & (~inter) & (rng.random(n) < p["p_fumble"])
                stats["pass_att"][idx[pa], off_s[pa]] += 1
                stats["sacks"][idx[sack], off_s[sack]] += 1
                stats["comp"][idx[comp], off_s[comp]] += 1
            ru = ~is_pass
            if ru.any():
                ry = rng.normal(p["rush_yds_mean"] * (0.45 + 0.55 * m_off) + 3.0 * zo, 5.2, n)
                ry = np.clip(ry, -8.0, 80.0)
                yds = np.where(ru, ry, yds)
                is_fum = np.where(ru, rng.random(n) < p["p_fumble"], is_fum)
                stats["rush_att"][idx[ru], off_s[ru]] += 1
            rz_boost = np.where(yl_s <= 20.0, 1.30, 1.0)
            yds = np.where((yds > 0) & (rz_boost > 1.0), yds * rz_boost, yds)
            reached = (~is_sack) & (~is_int) & (yds >= yl_s)
            is_td = reached
            td_pts = 6 + (rng.random(n) < p["xp_pct"]).astype(int)
            if is_td.any():
                pts[idx[is_td], off_s[is_td]] += td_pts[is_td]
                reg = is_td & (q_s < 4)
                if reg.any():
                    ri = idx[reg]
                    qs[ri, q_s[reg], off_s[reg]] += td_pts[reg]
                stats["rz_tds"][idx[is_td], off_s[is_td]] += 1
            if is_comp.any():
                stats["pass_yds"][idx[is_comp], off_s[is_comp]] += np.maximum(yds[is_comp], 0).astype(np.int32)
            if ru.any():
                stats["rush_yds"][idx[ru], off_s[ru]] += np.round(yds[ru]).astype(np.int32)
            rzp = (yl_s <= 20) & (~is_sack) & (~is_int)
            if rzp.any():
                stats["rz_plays"][idx[rzp], off_s[rzp]] += 1
            turnover = is_int | is_fum
            new_yl = np.where(is_td, 0.0, yl_s - yds)
            gain_first = (~is_td) & (~turnover) & (yds >= need_s)
            if gain_first.any():
                stats["first_downs"][idx[gain_first], off_s[gain_first]] += 1
            failed4 = (~is_td) & (~turnover) & (dn_s == 4) & (~gain_first)
            turnover = turnover | failed4
            flip = is_td | turnover
            new_off = np.where(flip, 1 - off_s, off_s).astype(np.int8)
            spot_for_new = np.where(is_td, 75.0,
                             np.where(turnover, np.clip(100.0 - np.clip(new_yl, 1.0, 99.0), 5.0, 95.0), new_yl))
            offense[idx] = new_off
            yard[idx] = np.clip(spot_for_new, 1.0, 99.0)
            if flip.any():
                current_drive_started[idx[flip]] = False
            dn_out = np.where(flip, 1, np.where(gain_first, 1, dn_s + 1)).astype(np.int8)
            need_out = np.where(flip, 10.0,
                        np.where(gain_first, np.minimum(10.0, np.maximum(new_yl, 1.0)), np.maximum(need_s - yds, 0.5)))
            down[idx] = np.clip(dn_out, 1, 4)
            ytg[idx] = np.clip(need_out, 0.5, 99.0)
            if is_int.any():
                stats["ints"][idx[is_int], off_s[is_int]] += 1
            if is_fum.any():
                stats["fumbles"][idx[is_fum], off_s[is_fum]] += 1
            if turnover.any():
                stats["turnovers"][idx[turnover], off_s[turnover]] += 1
            dt = p["play_sec"] * (1.0 / z_pace[idx])
            dt = np.where(is_inc, 7.0, dt)
            dt = np.where(is_sack, 26.0, dt)
            dt = np.where(is_td | is_int | is_fum, 18.0, dt)
            dt = np.where(ru & (~is_fum), 33.0, dt)
            dt = np.clip(dt, 4.0, 45.0)
            new_left = t_s - dt
            secs[idx] = new_left
            over = new_left <= 0
            if over.any():
                oi = idx[over]
                oq = qtr[oi]
                for oq_val in range(0, 4):
                    m = oq == oq_val
                    if not m.any():
                        continue
                    jj = oi[m]
                    if oq_val < 3:
                        qtr[jj] = oq_val + 1
                        secs[jj] = 900.0
                    else:
                        tied = pts[jj, 0] == pts[jj, 1]
                        active[jj[~tied]] = False
                        ti = jj[tied]
                        if len(ti):
                            qtr[ti] = 4
                            ot_started[ti] = True
                            secs[ti] = 600.0
                            current_drive_started[ti] = False
                otm = oq >= 4
                if otm.any():
                    jj = oi[otm]
                    tied = pts[jj, 0] == pts[jj, 1]
                    active[jj[~tied]] = False
                    ti = jj[tied]
                    if len(ti):
                        ot2 = qtr[ti] >= 5
                        if ot2.any():
                            ti2 = ti[ot2]
                            win = rng.integers(0, 2, len(ti2))
                            pts[ti2, win] += 2
                            active[ti2] = False
                        ti = ti[~ot2]
                        if len(ti):
                            qtr[ti] += 1
                            secs[ti] = 600.0

    tied = pts[:, 0] == pts[:, 1]
    if tied.any():
        win = rng.integers(0, 2, int(tied.sum()))
        pts[np.where(tied)[0], win] += 2

    H = pts[:, 1]
    A = pts[:, 0]
    out = {
        "H": H, "A": A, "total": H + A, "margin": H - A,
        "q1_home": qs[:, 0, 1], "q1_away": qs[:, 0, 0],
        "q1_total": qs[:, 0, 1] + qs[:, 0, 0],
        "h1_home": qs[:, 0, 1] + qs[:, 1, 1], "h1_away": qs[:, 0, 0] + qs[:, 1, 0],
        "h1_total": qs[:, 0, 1] + qs[:, 1, 1] + qs[:, 0, 0] + qs[:, 1, 0],
        "stats": stats, "exp_h": float(exp_h), "exp_a": float(exp_a),
        "z_pace": z_pace, "z_off": z_off, "z_script": z_script,
        "ot_flag": ot_started.astype(float),
    }
    return out


# ---------------------------------------------------------------------------
# Player attribution
# ---------------------------------------------------------------------------
def _seq_binomial(total, shares, rng):
    """Allocate integer team total across players with per-path shares. Returns (N,P)."""
    total = np.maximum(np.asarray(total, dtype=np.int32), 0)
    shares = np.asarray(shares, dtype=float)
    N, P = shares.shape
    shares = np.clip(shares, 0, 1)
    shares = shares / np.maximum(shares.sum(1, keepdims=True), 1e-9)
    out = np.zeros((N, P), dtype=np.int32)
    rem = total.copy()
    rem_share = np.ones(N)
    for j in range(P - 1):
        pj = np.clip(shares[:, j] / np.maximum(rem_share, 1e-9), 0, 1)
        c = rng.binomial(rem, pj)
        out[:, j] = c
        rem -= c
        rem_share -= shares[:, j]
    out[:, P - 1] = np.maximum(rem, 0)
    return out


def _dirichlet_yards(total_yards, shares, rng, alpha=14.0):
    """Continuous allocation conserving team total yards with path-level shares."""
    total_yards = np.asarray(total_yards, dtype=float)
    shares = np.asarray(shares, dtype=float)
    N, P = shares.shape
    shares = np.clip(shares, 1e-4, 1)
    shares = shares / shares.sum(1, keepdims=True)
    gamma = rng.gamma(np.maximum(alpha * shares, 0.15))
    w = gamma / np.maximum(gamma.sum(1, keepdims=True), 1e-9)
    out = total_yards[:, None] * w
    return out


def prep_roster_features(roster, params):
    """Fill missing prior features with position-based league priors."""
    r = roster.copy()
    cols = ["passing_yards_m", "attempts_m", "carries_m", "rushing_yards_m", "targets_m",
            "receptions_m", "receiving_yards_m", "receiving_air_yards_m"]
    for c in cols:
        if c not in r.columns:
            r[c] = np.nan
    pos = r.get("position", pd.Series("WR", index=r.index)).astype(str).str.upper()
    for i in r.index:
        pos_i = pos.loc[i]
        pm = NFL_POS_MEAN.get(pos_i, NFL_POS_MEAN["WR"])
        r.loc[i, "targets_m"] = float(r.loc[i, "targets_m"]) if pd.notna(r.loc[i, "targets_m"]) else pm.get("targets", 0.0)
        r.loc[i, "receptions_m"] = float(r.loc[i, "receptions_m"]) if pd.notna(r.loc[i, "receptions_m"]) else pm.get("rec", 0.0)
        r.loc[i, "receiving_yards_m"] = float(r.loc[i, "receiving_yards_m"]) if pd.notna(r.loc[i, "receiving_yards_m"]) else pm.get("rec_yds", 0.0)
        r.loc[i, "receiving_air_yards_m"] = float(r.loc[i, "receiving_air_yards_m"]) if pd.notna(r.loc[i, "receiving_air_yards_m"]) else pm.get("air", pm.get("rec_yds", 0.0) * 1.35)
        r.loc[i, "carries_m"] = float(r.loc[i, "carries_m"]) if pd.notna(r.loc[i, "carries_m"]) else pm.get("carries", 0.0)
        r.loc[i, "rushing_yards_m"] = float(r.loc[i, "rushing_yards_m"]) if pd.notna(r.loc[i, "rushing_yards_m"]) else pm.get("rush_yds", 0.0)
        if pos_i == "QB":
            r.loc[i, "passing_yards_m"] = float(r.loc[i, "passing_yards_m"]) if pd.notna(r.loc[i, "passing_yards_m"]) else 220.0
            r.loc[i, "attempts_m"] = float(r.loc[i, "attempts_m"]) if pd.notna(r.loc[i, "attempts_m"]) else 33.0
        else:
            r.loc[i, "passing_yards_m"] = 0.0 if pd.isna(r.loc[i, "passing_yards_m"]) else float(r.loc[i, "passing_yards_m"])
            r.loc[i, "attempts_m"] = 0.0 if pd.isna(r.loc[i, "attempts_m"]) else float(r.loc[i, "attempts_m"])
    return r


def simulate_players(rng, N, path, roster, team_is_home):
    """Allocate team drive-machine volumes to skill players (conservation lock)."""
    P = len(roster)
    if P == 0:
        return None
    side = 1 if team_is_home else 0
    pos = roster["position"].astype(str).str.upper().to_numpy()
    pid = roster["player_id"].astype(str).to_numpy()

    # QB group
    qb_mask = (pos == "QB") & (roster["attempts_m"].fillna(0).to_numpy() > 0.2)
    if not qb_mask.any():
        qb_mask = pos == "QB"
    if not qb_mask.any():
        qb_mask = np.zeros(P, dtype=bool)
    # receivers: non-QB with target involvement
    rec_mask = (pos != "QB") & (roster["targets_m"].fillna(0).to_numpy() > 0.05)
    if not rec_mask.any():
        rec_mask = pos != "QB"
    rush_mask = roster["carries_m"].fillna(0).to_numpy() > 0.05

    out = {k: np.zeros((N, P), dtype=np.float32) for k in
           ["pass_att", "comp", "pass_yds", "rush_att", "rush_yds", "targets",
            "receptions", "rec_yds", "air_yds", "rz_touches"]}

    # QB passing
    if qb_mask.any():
        w = np.maximum(roster["attempts_m"].fillna(0).to_numpy()[qb_mask], 0.1)
        w = w / w.sum()
        sh = np.broadcast_to(w, (N, len(w))).copy()
        noise = rng.gamma(10.0, 0.1, (N, len(w)))
        sh = sh * noise
        sh = sh / np.maximum(sh.sum(1, keepdims=True), 1e-9)
        # backup gets small share if only one QB
        out["pass_att"][:, qb_mask] = _seq_binomial(path["stats"]["pass_att"][:, side], sh, rng)
        out["comp"][:, qb_mask] = _seq_binomial(path["stats"]["comp"][:, side], sh, rng)
        out["pass_yds"][:, qb_mask] = _dirichlet_yards(path["stats"]["pass_yds"][:, side], sh, rng)

    # Receiving
    if rec_mask.any():
        def norm_w(col, mask, floor=0.05):
            w = np.maximum(roster[col].fillna(0).to_numpy()[mask], floor)
            return w / w.sum()
        wt = norm_w("targets_m", rec_mask)
        wr = norm_w("receptions_m", rec_mask)
        wy = norm_w("receiving_yards_m", rec_mask)
        wa = norm_w("receiving_air_yards_m", rec_mask)
        def noisy(w):
            sh = np.broadcast_to(w, (N, len(w))).copy()
            sh = sh * rng.gamma(12.0, 1.0, (N, len(w)))
            return sh / np.maximum(sh.sum(1, keepdims=True), 1e-9)
        sh_t = noisy(wt); sh_r = noisy(wr); sh_y = noisy(wy); sh_a = noisy(wa)
        out["targets"][:, rec_mask] = _seq_binomial(path["stats"]["pass_att"][:, side], sh_t, rng)
        out["receptions"][:, rec_mask] = _seq_binomial(path["stats"]["comp"][:, side], sh_r, rng)
        out["rec_yds"][:, rec_mask] = _dirichlet_yards(path["stats"]["pass_yds"][:, side], sh_y, rng)
        air_total = path["stats"]["pass_yds"][:, side] * 0.55
        out["air_yds"][:, rec_mask] = _dirichlet_yards(air_total, sh_a, rng)

    # Rushing
    if rush_mask.any():
        w = np.maximum(roster["carries_m"].fillna(0).to_numpy()[rush_mask], 0.05)
        w = w / w.sum()
        sh = np.broadcast_to(w, (N, len(w))).copy()
        sh = sh * rng.gamma(12.0, 1.0, (N, len(w)))
        sh = sh / np.maximum(sh.sum(1, keepdims=True), 1e-9)
        out["rush_att"][:, rush_mask] = _seq_binomial(path["stats"]["rush_att"][:, side], sh, rng)
        out["rush_yds"][:, rush_mask] = _dirichlet_yards(path["stats"]["rush_yds"][:, side], sh, rng)

    # Red-zone touches (non-QB; weights carries + targets)
    rz_mask = rush_mask | rec_mask
    if rz_mask.any():
        w = roster["carries_m"].fillna(0).to_numpy() + roster["targets_m"].fillna(0).to_numpy()
        w = np.maximum(w[rz_mask], 0.05)
        w = w / w.sum()
        sh = np.broadcast_to(w, (N, len(w))).copy()
        sh = sh * rng.gamma(12.0, 1.0, (N, len(w)))
        sh = sh / np.maximum(sh.sum(1, keepdims=True), 1e-9)
        out["rz_touches"][:, rz_mask] = _seq_binomial(path["stats"]["rz_plays"][:, side], sh, rng)

    # predicted involvement/snap proxy and team plays
    team_plays = path["stats"]["plays"][:, side].mean()
    team_drives = path["stats"]["drives"][:, side].mean()
    out["team_plays_mean"] = float(team_plays)
    out["team_drives_mean"] = float(team_drives)
    out["roster"] = roster
    # predicted target/carry shares (path-level mean)
    tot_t = np.maximum(out["targets"].sum(1), 1e-6)
    tot_c = np.maximum(out["rush_att"].sum(1), 1e-6)
    out["target_share"] = (out["targets"] / tot_t[:, None])
    out["carry_share"] = (out["rush_att"] / tot_c[:, None])
    out["route_proxy"] = (out["targets"] / np.maximum(path["stats"]["plays"][:, side][:, None], 1))
    return out


def safety_from_rec(rec, actual, threshold, sigma, side, p_side, hit):
    rec["cushion"] = float(safety_cushion(actual, threshold, sigma, side))
    rec["barely_hit"] = bool(barely_hit_flag(actual, threshold, sigma, side, hit))
    inv = 1.0 - hit if np.isfinite(hit) else np.nan
    rec["inverse_won"] = inv
    rec["inverse_hit"] = bool(inv > 0.5) if np.isfinite(inv) else False
    rec["inverse_p"] = float(1.0 - p_side) if np.isfinite(p_side) else np.nan
    return rec
