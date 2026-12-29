#!/usr/bin/env python3
"""V2 NBA vectorized possession state-machine simulator.

Pillars implemented:
  - possession-level clock/score state machine with shot-location mix (rim/midrange/3P), turnovers, fouls, FTs, ORB
  - Q4 blowout benching + late-game foul/clock rules
  - on-court rotation minutes (starters/bench, per-quarter shares, foul trouble, blowout exit)
  - shared latent game shocks (pace, shooting environment, team flatness, whistle tightness)
  - sharp-consensus residual anchor when pregame market ladder is present (else rating anchor)
  - full-distribution percentile calibration + granular micro-component outputs
"""
import math
import os
import time
import numpy as np
import pandas as pd
from sim_v2_common import (log, save_json, calib_metrics, roi_cells, bh_qvalues,
                           parse_team_suffix, safety_cushion, barely_hit_flag,
                           mean_sd_bias, quantile_coverage)

K2E = {"GSW": "GS", "NOP": "NO", "NYK": "NY", "SAS": "SA", "UTA": "UTAH", "WAS": "WSH"}
E2K = {v: k for k, v in K2E.items()}
MK_MAP = {"prop_points": "pts", "prop_rebounds": "reb", "prop_assists": "ast", "prop_threes": "tpm"}
STAT_COLS = {"pts": "pts", "reb": "reb", "ast": "ast", "tpm": "tpm",
             "fga": "fga", "tpa": "tpa", "fta": "fta", "minutes": "minutes"}


def norm_team(x):
    if pd.isna(x):
        return x
    x = str(x).upper()
    return K2E.get(x, x)


def find_stage():
    cands = []
    base = os.environ.get("AGENT37_INPUT_DIR", "")
    if base:
        cands += [os.path.join(base, "stage"), base]
    cands += [os.path.join(os.getcwd(), "stage"),
              "/workspace/master-betting/research/game_sim/stage"]
    for c in cands:
        if os.path.exists(os.path.join(c, "nba_2627_games.parquet")):
            return c
    for root, dirs, files in os.walk(base or "."):
        if "nba_2627_games.parquet" in files:
            return root
        if root.count(os.sep) > 4:
            dirs[:] = []
    raise FileNotFoundError("stage dir not found")


def load_nba_stage(stage):
    hist_tg = pd.read_parquet(f"{stage}/nba_hist_team_games.parquet")
    hist_tg["date"] = pd.to_datetime(hist_tg["date"])
    for c in ["team", "opponent", "opp", "team"]:
        if c in hist_tg.columns:
            hist_tg[c] = hist_tg[c].map(norm_team)
    if "opp" not in hist_tg.columns:
        hist_tg["opp"] = hist_tg["opponent"]
    hist_tg = hist_tg[hist_tg.season != "2026-27"].copy()
    hist_tg["home"] = hist_tg["home"].astype(float)
    hist_tg["game_id"] = hist_tg["game_id"].astype(str)

    ng = pd.read_parquet(f"{stage}/nba_2627_games.parquet").copy()
    ng["date_et"] = pd.to_datetime(ng["date_et"])
    ng["game_id"] = ng["gid"].astype(str)
    ng["team"] = ng["home"].map(norm_team)
    ng["opp"] = ng["away"].map(norm_team)
    home_rows = pd.DataFrame({
        "game_id": ng.game_id, "team": ng.team, "date": ng.date_et, "opp": ng.opp,
        "home": 1.0, "team_pts": ng.home_score, "opp_pts": ng.away_score,
        "q1_team_pts": ng.q1_home, "q1_opp_pts": ng.q1_away,
        "q2_team_pts": ng.q2_home, "q3_team_pts": ng.q3_home, "q4_team_pts": ng.q4_home,
        "margin": ng.home_score - ng.away_score, "season": "2026-27"})
    away_rows = pd.DataFrame({
        "game_id": ng.game_id, "team": ng.away.map(norm_team), "date": ng.date_et,
        "opp": ng.home.map(norm_team), "home": 0.0, "team_pts": ng.away_score, "opp_pts": ng.home_score,
        "q1_team_pts": ng.q1_away, "q1_opp_pts": ng.q1_home,
        "q2_team_pts": ng.q2_away, "q3_team_pts": ng.q3_away, "q4_team_pts": ng.q4_away,
        "margin": ng.away_score - ng.home_score, "season": "2026-27"})
    tg26 = pd.concat([home_rows, away_rows], ignore_index=True).dropna(subset=["team_pts", "opp_pts"])
    cols = ["game_id", "team", "date", "opp", "home", "team_pts", "opp_pts",
            "q1_team_pts", "q1_opp_pts", "q2_team_pts", "q3_team_pts", "q4_team_pts", "margin", "season"]
    for c in cols:
        if c not in hist_tg.columns:
            hist_tg[c] = np.nan
    tg = pd.concat([hist_tg[cols], tg26[cols]], ignore_index=True)
    tg = tg.dropna(subset=["team_pts", "opp_pts"]).copy()
    tg["date"] = pd.to_datetime(tg["date"])
    tg = tg.sort_values(["season", "team", "date", "game_id"]).reset_index(drop=True)
    mu_prior = 112.0
    w = 5.0
    for col, name in [("team_pts", "prior_pts"), ("opp_pts", "prior_opp")]:
        s = tg.groupby(["season", "team"], sort=False)[col].shift(1)
        roll_mean = s.groupby([tg["season"], tg["team"]]).transform(lambda x: x.rolling(10, min_periods=1).mean())
        roll_cnt = s.groupby([tg["season"], tg["team"]]).transform(lambda x: x.rolling(10, min_periods=1).count())
        tg[name + "_raw"] = roll_mean
        tg[name + "_n"] = roll_cnt.fillna(0)
    tg["off"] = (tg["prior_pts_raw"].fillna(mu_prior) * tg["prior_pts_n"] + mu_prior * w) / (tg["prior_pts_n"] + w)
    tg["def"] = (tg["prior_opp_raw"].fillna(mu_prior) * tg["prior_opp_n"] + mu_prior * w) / (tg["prior_opp_n"] + w)
    r = tg[["game_id", "team", "off", "def"]].rename(columns={"team": "opp", "off": "off_opp", "def": "def_opp"})
    tg = tg.merge(r, on=["game_id", "opp"], how="left")
    tg["off"] = tg["off"].fillna(mu_prior)
    tg["def"] = tg["def"].fillna(mu_prior)
    tg["off_opp"] = tg["off_opp"].fillna(mu_prior)
    tg["def_opp"] = tg["def_opp"].fillna(mu_prior)

    hist_q1 = pd.read_parquet(f"{stage}/nba_q1_player.parquet")
    hist_q1["date"] = pd.to_datetime(hist_q1["date"])
    hist_q1["team"] = hist_q1["team"].map(norm_team)
    hist_q1["opponent"] = hist_q1["opponent"].map(norm_team)
    for c in ["points", "rebounds", "assists", "full_points", "full_rebounds", "full_minutes", "q1_minutes"]:
        if c in hist_q1.columns:
            hist_q1[c] = pd.to_numeric(hist_q1[c], errors="coerce")
    hist_legs = pd.read_parquet(f"{stage}/nba_hist_legs.parquet")
    hist_legs["date"] = pd.to_datetime(hist_legs["date"])
    hist_legs["team"] = hist_legs["team"].map(norm_team)
    hist_legs["opponent"] = hist_legs["opponent"].map(norm_team)
    hist_legs["gid"] = hist_legs["gid"].astype(str)
    f3_props = pd.read_parquet(f"{stage}/nba_f3_props.parquet")
    f3_props["game_id"] = f3_props["game_id"].astype(str)
    f3_props["team"] = f3_props["team"].map(norm_team)
    f3_props["game_date_pt"] = pd.to_datetime(f3_props["game_date_pt"]).dt.strftime("%Y-%m-%d")
    f3_game = pd.read_parquet(f"{stage}/f3_game_legs.parquet")
    f3_game_nba = f3_game[f3_game.sport == "NBA"].copy()
    f3_game_nba["game_id"] = f3_game_nba["game_id"].astype(str)
    periods = pd.read_parquet(f"{stage}/nba_periods_legs.parquet")
    box = pd.read_parquet(f"{stage}/nba_2627_players.parquet").copy()
    box["date"] = pd.to_datetime(box["date_et"])
    box["gid"] = box["gid"].astype(str)
    box["team"] = box["team"].map(norm_team)
    box["name_key"] = box["name_key"].astype(str).str.lower()
    for c in ["minutes", "pts", "fgm", "fga", "tpm", "tpa", "ftm", "fta", "reb", "ast", "tov", "stl", "blk", "oreb", "pf"]:
        if c in box.columns:
            box[c] = pd.to_numeric(box[c], errors="coerce").fillna(0.0)
    return dict(stage=stage, tg=tg, hist_tg=hist_tg, tg26=tg26, ng=ng, hist_q1=hist_q1,
                hist_legs=hist_legs, f3_props=f3_props, f3_game=f3_game_nba,
                periods=periods, box=box)


def fit_game_params(train_tg):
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
    a_pace = float(math.sqrt(max(0.0, min(0.5, corr))))
    q = tr.dropna(subset=["q1_team_pts"]).copy()
    if len(q) > 30:
        share = q["q1_team_pts"].astype(float) / q["team_pts"].astype(float).clip(lower=40)
        v = float(share.var())
        alpha_q = float(np.clip(0.1875 / v - 1.0 if v > 0.0002 else 50.0, 12.0, 150.0))
    else:
        alpha_q = 50.0
    # possession-level structural parameters (generic NBA constants, calibrated to training residual sd)
    p = {
        "mu": mu,
        "c_off": float(coef[0]), "c_def": float(coef[1]), "c_home": float(coef[2]),
        "sd_team": sd_team, "resid_corr": corr, "a_pace": a_pace, "alpha_q": alpha_q,
        "base_trip_sec": 14.55, "p_tov": 0.120, "p_foul": 0.095, "p_orb": 0.235,
        "p3_share": 0.40, "mid_share": 0.12,
        "rim_make": 0.700, "mid_make": 0.450, "three_make": 0.375,
        "ft_pct": 0.780, "ast_rate": 0.60, "ast3_rate": 0.80,
        "slope_off": 1.15, "slope_def": 0.0,
        "sd_env": 0.045, "sd_pace": 0.030, "sd_flat": 0.028, "sd_whistle": 0.10,
        "sigma_min_scale": 1.10,
    }
    return p


def exp_scores(row, params):
    mu = params["mu"]
    return float(mu + params["c_off"] * (row["off"] - mu)
                 + params["c_def"] * (row["def_opp"] - mu)
                 + params["c_home"] * row["home"])


def get_game_rows(data, season=None, gid=None):
    tg = data["tg"]
    if season is not None:
        sub = tg[(tg.season == season) & (tg.game_id == gid)]
    else:
        sub = tg[tg.game_id == gid]
    hrow = sub[sub.home == 1].iloc[0]
    arow = sub[sub.home == 0].iloc[0]
    return hrow, arow


def _fit_line_ladder(lines, probs):
    """Fit line = mu + sigma * logit(p); return mu (expected line at p=0.5)."""
    lines = np.asarray(lines, dtype=float)
    p = np.clip(np.asarray(probs, dtype=float), 0.03, 0.97)
    ok = np.isfinite(lines) & np.isfinite(p)
    if ok.sum() < 3:
        return np.nan
    l = lines[ok]
    z = np.log(p[ok] / (1.0 - p[ok]))
    if np.std(z) < 1e-6:
        return np.nan
    b, a = np.polyfit(z, l, 1)
    # extrapolating to logit 0; sanity clip vs line range
    mu = float(a)
    lo, hi = float(l.min()), float(l.max())
    span = max(hi - lo, 10.0)
    return float(np.clip(mu, lo - 0.5 * span, hi + 0.5 * span))


def extract_consensus_anchor(f3_game_nba, ng_by_gid, home, away):
    """Return (exp_h, exp_a, meta) from pregame Kalshi/consensus ladder if available."""
    meta = {"source": "none"}
    if f3_game_nba is None or len(f3_game_nba) == 0:
        return None
    sub = f3_game_nba[f3_game_nba.game_id == str(ng_by_gid)]
    if len(sub) == 0:
        return None
    if "minutes_to_tip" in sub.columns:
        s = sub[pd.to_numeric(sub["minutes_to_tip"], errors="coerce").fillna(99) > 0]
        if len(s) > 0:
            sub = s
    tot = sub[sub.market_type == "total"]
    spr = sub[sub.market_type == "spread"]
    ml = sub[sub.market_type == "moneyline"]
    exp_total = np.nan
    exp_margin = np.nan
    try:
        if len(tot) > 0:
            t = tot.copy()
            t["mid"] = (t["ask"].astype(float) + t["bid"].astype(float)) / 2.0
            yes = t[t.side.astype(str).str.lower() == "yes"]
            mu_t = _fit_line_ladder(yes["line"], yes["mid"])
            if np.isfinite(mu_t):
                exp_total = mu_t
        if len(spr) > 0:
            t = spr.copy()
            t["mid"] = (t["ask"].astype(float) + t["bid"].astype(float)) / 2.0
            suffix = t["ticker"].astype(str).str.split("-").str[-1].str.upper()
            codes = [E2K.get(home, home), E2K.get(away, away), home, away]
            parsed = [parse_team_suffix(s, codes)[0] for s in suffix]
            t["tm"] = [norm_team(p) if p else None for p in parsed]
            yes = t[t.side.astype(str).str.lower() == "yes"]
            mus = {}
            for tm, g in yes.groupby("tm"):
                if tm is None or tm not in (home, away):
                    continue
                mu_tm = _fit_line_ladder(g["line"], g["mid"])
                if np.isfinite(mu_tm):
                    mus[tm] = mu_tm
            if home in mus and away in mus:
                exp_margin = 0.5 * (mus[home] - mus[away])
            elif home in mus:
                exp_margin = mus[home]
            elif away in mus:
                exp_margin = -mus[away]
        if not np.isfinite(exp_margin) and len(ml) > 0:
            t = ml.copy()
            t["mid"] = (t["ask"].astype(float) + t["bid"].astype(float)) / 2.0
            suffix = t["ticker"].astype(str).str.split("-").str[-1].str.upper()
            codes = [E2K.get(home, home), E2K.get(away, away), home, away]
            parsed = [parse_team_suffix(s, codes)[0] for s in suffix]
            t["tm"] = [norm_team(p) if p else None for p in parsed]
            yes = t[(t.side.astype(str).str.lower() == "yes") & (t.tm == home)]
            if len(yes) > 0:
                ph = float(np.clip(yes["mid"].iloc[0], 0.03, 0.97))
                exp_margin = 11.5 * float((math.log(ph / (1 - ph)) / 1.702))
    except Exception:
        pass
    if np.isfinite(exp_total) and np.isfinite(exp_margin):
        eh = 0.5 * (exp_total + exp_margin)
        ea = 0.5 * (exp_total - exp_margin)
        meta = {"source": "consensus_ladder", "exp_total": float(exp_total), "exp_margin": float(exp_margin)}
        return eh, ea, meta
    if np.isfinite(exp_total) and np.isfinite(exp_margin) is False:
        return None
    if np.isfinite(exp_margin) and not np.isfinite(exp_total):
        return None
    return None


# ---------------------------------------------------------------------------
# Vectorized possession state machine
# ---------------------------------------------------------------------------
def sim_game_paths(rng, N, exp_h, exp_a, params, ot_minutes=5.0):
    p = params
    mu = p["mu"]
    # pre-game shared latent shocks
    z_env = rng.normal(0.0, p["sd_env"], N)
    z_pace = np.exp(rng.normal(0.0, p["sd_pace"], N))
    z_flat = rng.normal(0.0, p["sd_flat"], (N, 2))  # col 0 away, 1 home
    z_whistle = rng.normal(0.0, p["sd_whistle"], N)
    m_team = np.array([exp_a / mu, exp_h / mu], dtype=float)

    qtr = np.zeros(N, dtype=np.int8)  # 0..3 regulation; 4+ OT
    ot_started = np.zeros(N, dtype=bool)
    secs = np.full(N, 720.0)
    offense = rng.integers(0, 2, N, dtype=np.int8)  # 0=away, 1=home
    active = np.ones(N, dtype=bool)
    pts = np.zeros((N, 2), dtype=np.int32)
    qs = np.zeros((N, 4, 2), dtype=np.int16)
    stats = {k: np.zeros((N, 2), dtype=np.int32) for k in
             ["poss", "fga", "fgm", "tpa", "tpm", "fta", "ftm", "reb", "ast", "tov"]}

    base_sec = p["base_trip_sec"]
    for step in range(1500):
        idx = np.where(active)[0]
        if len(idx) == 0:
            break
        n = len(idx)
        q = qtr[idx]
        off = offense[idx]
        tleft = secs[idx]
        diff_home = pts[idx, 1] - pts[idx, 0]
        diff_off = np.where(off == 1, diff_home, -diff_home)
        late4 = (q == 3) & (tleft < 300.0)
        # clock per trip
        dt = base_sec / z_pace[idx] + rng.normal(0.0, 3.0, n)
        # trailing team speeds up; leading team slows down late
        dt += np.where(late4, np.clip(-0.04 * diff_off, -2.5, 2.5), 0.0)
        dt += np.where((q == 3) & (tleft < 180.0) & (diff_off > 0), 1.5, 0.0)
        dt = np.clip(dt, 4.0, 24.0)

        m_off = m_team[off]
        m_def = m_team[1 - off]
        zf = z_flat[idx, off]
        # probabilities
        p_tov = np.clip(p["p_tov"] * (1.0 + 0.12 * z_whistle[idx])
                        * (1.0 - 0.10 * (m_off - 1.0)) * (1.0 + 0.08 * (m_def - 1.0)), 0.04, 0.25)
        late_foul = np.where((q == 3) & (tleft < 90.0) & (diff_off > 0) & (diff_off <= 10), 0.10, 0.0)
        p_foul = np.clip(p["p_foul"] * (1.0 + 0.18 * z_whistle[idx]) + late_foul, 0.01, 0.22)
        p3 = np.clip(p["p3_share"] * (1.0 + 0.08 * z_env[idx])
                     * (1.0 + 0.10 * (m_off - 1.0) - 0.05 * (m_def - 1.0)), 0.18, 0.60)
        eff_adj = 1.0 + p["slope_off"] * (m_off - 1.0) - p["slope_def"] * (m_def - 1.0) \
            + z_env[idx] + 0.5 * zf
        p_make_rim = np.clip(p["rim_make"] * eff_adj, 0.10, 0.90)
        p_make_mid = np.clip(p["mid_make"] * eff_adj, 0.05, 0.80)
        p_make_3 = np.clip(p["three_make"] * eff_adj, 0.05, 0.75)

        u = rng.random((n, 5))
        is_tov = u[:, 0] < p_tov
        is_foul = (~is_tov) & (u[:, 1] < p_foul)
        remaining = (~is_tov) & (~is_foul)
        is_3 = remaining & (u[:, 2] < p3)
        is_mid = remaining & (~is_3) & (u[:, 2] < p3 + p["mid_share"])
        is_rim = remaining & (~is_3) & (~is_mid)
        p_make = np.where(is_3, p_make_3, np.where(is_mid, p_make_mid, p_make_rim))
        is_made = remaining & (u[:, 3] < p_make)
        foul_is_3 = is_foul & (u[:, 2] < p3)
        n_ft = np.where(foul_is_3, 3, 2)
        ft_pct = np.clip(p["ft_pct"] + 0.15 * z_env[idx], 0.55, 0.92)
        ft_m = rng.binomial(n_ft, ft_pct)
        miss = remaining & (~is_made)
        p_orb = np.clip(p["p_orb"] * (1.0 + 0.10 * (m_off - 1.0)), 0.10, 0.40)
        orb = miss & (u[:, 4] < p_orb)
        pts_add = np.where(is_made, np.where(is_3, 3, 2), 0)
        pts_add = np.where(is_foul, ft_m, pts_add).astype(np.int32)

        # update stats
        stats["poss"][idx, off] += 1
        shot_att = remaining
        stats["fga"][idx, off] += shot_att.astype(np.int32)
        stats["fgm"][idx, off] += is_made.astype(np.int32)
        stats["tpa"][idx, off] += is_3.astype(np.int32)
        stats["tpm"][idx, off] += (is_3 & is_made).astype(np.int32)
        stats["fta"][idx, off] += np.where(is_foul, n_ft, 0).astype(np.int32)
        stats["ftm"][idx, off] += np.where(is_foul, ft_m, 0).astype(np.int32)
        stats["tov"][idx, off] += is_tov.astype(np.int32)
        # rebounds: ORB to offense, defensive rebound to defense
        stats["reb"][idx, off] += orb.astype(np.int32)
        stats["reb"][idx, 1 - off] += (miss & (~orb)).astype(np.int32)
        # assists on made shots
        ast_p = np.where(is_3, p["ast3_rate"], p["ast_rate"])
        is_ast = is_made & (rng.random(n) < ast_p)
        stats["ast"][idx, off] += is_ast.astype(np.int32)

        # scores
        pts[idx, off] += pts_add
        reg = q < 4
        if reg.any():
            ri = idx[reg]
            qs[ri, q[reg], off[reg]] += pts_add[reg]

        # possession change: ORB keeps ball; otherwise switch
        new_off = np.where(orb, off, 1 - off)
        offense[idx] = new_off.astype(np.int8)

        # advance clock and quarters
        new_left = tleft - dt
        over = new_left <= 0.0
        if over.any():
            oi = idx[over]
            oq = q[over]
            secs[oi] = new_left[over]
            # who exhausted clock
            for oq_val in range(0, 4):
                m = oq == oq_val
                if not m.any():
                    continue
                ii = oi[m]
                if oq_val < 3:
                    qtr[ii] = oq_val + 1
                    secs[ii] = 720.0
                else:
                    # end Q4: tie -> OT, else inactive
                    tied = pts[ii, 0] == pts[ii, 1]
                    active[ii[~tied]] = False
                    ti = ii[tied]
                    if len(ti) > 0:
                        qtr[ti] = 4
                        ot_started[ti] = True
                        secs[ti] = ot_minutes * 60.0
                        # OT opening possession random
                        offense[ti] = rng.integers(0, 2, len(ti)).astype(np.int8)
            # overtime paths
            ot_mask = oq >= 4
            if ot_mask.any():
                oi2 = oi[ot_mask]
                tied = pts[oi2, 0] == pts[oi2, 1]
                active[oi2[~tied]] = False
                ti = oi2[tied]
                if len(ti) > 0:
                    # second OT allowed; after 2 OTs break tie by 2 points
                    ot2 = qtr[ti] >= 5
                    if ot2.any():
                        ti2 = ti[ot2]
                        win = rng.integers(0, 2, len(ti2))
                        pts[ti2, win] += 2
                        qs[ti2, 3, win] += 2
                        active[ti2] = False
                    ti_left = ti[~ot2]
                    if len(ti_left) > 0:
                        qtr[ti_left] += 1
                        secs[ti_left] = ot_minutes * 60.0
                        offense[ti_left] = rng.integers(0, 2, len(ti_left)).astype(np.int8)
            secs[oi] = np.maximum(secs[oi], 0.0)
            # remaining non-over paths just update clock
            secs[idx[~over]] = new_left[~over]
        else:
            secs[idx] = new_left

    # Final totals (defensive: ensure no ties remain)
    tied = pts[:, 0] == pts[:, 1]
    if tied.any():
        win = rng.integers(0, 2, int(tied.sum()))
        pts[np.where(tied)[0], win] += 2

    H = pts[:, 1]
    A = pts[:, 0]
    out = {
        "H": H, "A": A, "total": H + A, "margin": H - A,
        "q1_home": qs[:, 0, 1], "q1_away": qs[:, 0, 0],
        "q1_total": qs[:, 0, 1] + qs[:, 0, 0], "q1_margin": qs[:, 0, 1] - qs[:, 0, 0],
        "h1_home": qs[:, 0, 1] + qs[:, 1, 1], "h1_away": qs[:, 0, 0] + qs[:, 1, 0],
        "q2_home": qs[:, 1, 1], "q2_away": qs[:, 1, 0],
        "q3_home": qs[:, 2, 1], "q3_away": qs[:, 2, 0],
        "q4_home": qs[:, 3, 1], "q4_away": qs[:, 3, 0],
        "q1h1": None,
        "stats": stats, "exp_h": float(exp_h), "exp_a": float(exp_a),
        "z_env": z_env, "z_pace": z_pace, "z_flat": z_flat,
        "ot_flag": ot_started.astype(float),
    }
    out["h1_total"] = out["h1_home"] + out["h1_away"]
    out["h1_margin"] = out["h1_home"] - out["h1_away"]
    return out


# ---------------------------------------------------------------------------
# Player pregame features and rotation / attribution
# ---------------------------------------------------------------------------
def build_box_features(box):
    b = box.sort_values(["name_key", "date", "gid"]).reset_index(drop=True)
    b["played"] = (b["minutes"].fillna(0) > 0).astype(float)
    g = b.groupby("name_key", sort=False)
    out = pd.DataFrame({"name_key": b["name_key"], "gid": b["gid"], "team": b["team"]})
    stat_cols = {"pts": "pts", "reb": "reb", "ast": "ast", "tpm": "tpm",
                 "mins": "minutes", "fga": "fga", "tpa": "tpa", "fta": "fta"}
    for stat, col in stat_cols.items():
        s = b[col].where(b["played"] > 0).astype(float)
        shifted = s.groupby(b["name_key"]).shift(1)
        out[stat + "_mean"] = shifted.groupby(b["name_key"]).transform(lambda x: x.rolling(10, min_periods=1).mean())
        out[stat + "_sd"] = shifted.groupby(b["name_key"]).transform(lambda x: x.rolling(10, min_periods=2).std())
        out[stat + "_n"] = shifted.groupby(b["name_key"]).transform(lambda x: x.rolling(10, min_periods=1).count())
    st = b["starter"].astype(float) if "starter" in b.columns else (b["minutes"] > 0).astype(float) * 0.5
    out["start_rate"] = st.groupby(b["name_key"]).shift(1).groupby(b["name_key"]).transform(lambda x: x.rolling(10, min_periods=1).mean())
    out["played_rate"] = b["played"].groupby(b["name_key"]).shift(1).groupby(b["name_key"]).transform(lambda x: x.rolling(10, min_periods=1).mean())
    out["date"] = b["date"]
    return out


LEAGUE_M = {"pts": 11.0, "reb": 4.3, "ast": 2.8, "tpm": 1.3, "mins": 24.0,
            "fga": 9.0, "tpa": 3.2, "fta": 2.4}
LEAGUE_S = {"pts": 6.5, "reb": 3.3, "ast": 2.2, "tpm": 1.15, "mins": 7.0,
            "fga": 5.0, "tpa": 2.2, "fta": 2.0}


def shrink_feat(feat, stat, w=4.0):
    lm = LEAGUE_M.get(stat, 5.0)
    ls = LEAGUE_S.get(stat, 3.0)
    n = feat[stat + "_n"].fillna(0).clip(upper=10) if stat + "_n" in feat.columns else pd.Series(0, index=feat.index)
    m = (feat[stat + "_mean"].fillna(lm) * n + w * lm) / (n + w)
    sd = feat[stat + "_sd"].fillna(ls)
    sd = (sd * n + w * ls) / (n + w)
    return m, np.maximum(sd, 0.35 * ls)


def get_roster(team, gid, date, box_all, feat_idx, props_gid=None):
    """Build pregame roster for team/game: players with prior appearances in last 10 team games."""
    b = box_all[(box_all.team == team) & (box_all.date < date)].sort_values(["date", "gid"])
    last = b.groupby("name_key")["date"].max()
    if len(last) == 0:
        return pd.DataFrame()
    rec = []
    for nk, dt in last.items():
        days = (date - dt).days
        if days <= 45:
            rec.append(nk)
    # include prop listed players for this game
    if props_gid is not None and len(props_gid) > 0:
        for nk in props_gid["player_key"].unique():
            if nk not in rec:
                rec.append(nk)
    rows = feat_idx[feat_idx.name_key.isin(rec)].copy()
    if len(rows) == 0:
        return rows
    # take latest feature row per player before date
    prop_keys = set()
    if props_gid is not None and len(props_gid) > 0:
        prop_keys = {str(k).lower() for k in props_gid["player_key"].unique()}
    rows = rows[rows.date < date].sort_values(["name_key", "date"]).groupby("name_key").tail(1)
    # lighter shrinkage for rotation minutes/stats keeps stars at 32-36 min
    n_m = rows["mins_n"].fillna(0).clip(upper=10) if "mins_n" in rows.columns else pd.Series(0, index=rows.index)
    w_m = 2.0
    lm, ls = LEAGUE_M["mins"], LEAGUE_S["mins"]
    rows["mins_m"] = (rows["mins_mean"].fillna(lm) * n_m + w_m * lm) / (n_m + w_m)
    rows["mins_sd"] = np.maximum((rows["mins_sd"].fillna(ls) * n_m + w_m * ls) / (n_m + w_m), 0.35 * ls)
    rows["name_key"] = rows["name_key"].astype(str).str.lower()
    for stat in ["pts", "reb", "ast", "tpm", "fga", "tpa", "fta"]:
        m, s = shrink_feat(rows, stat, w=2.0)
        rows[stat + "_m"] = m.to_numpy()
        rows[stat + "_sd"] = s.to_numpy()
    rows["start_rate"] = rows["start_rate"].fillna(0.3).clip(0, 1).to_numpy()
    rows["played_rate"] = rows["played_rate"].fillna(0.7).clip(0, 1).to_numpy()
    # add fallback rows for prop-listed players with no prior box features
    have = set(rows["name_key"].astype(str))
    missing = sorted(prop_keys - have)
    if missing:
        fb = []
        for nk in missing:
            rr = {"name_key": nk, "team": team, "mins_m": 16.0, "mins_sd": 8.0,
                  "start_rate": 0.3, "played_rate": 0.75, "pts_m": 7.5, "reb_m": 3.0,
                  "ast_m": 1.8, "tpm_m": 0.9, "fga_m": 6.5, "tpa_m": 2.3, "fta_m": 1.6,
                  "pts_sd": 5.0, "reb_sd": 2.5, "ast_sd": 1.7, "tpm_sd": 1.0,
                  "fga_sd": 4.0, "tpa_sd": 1.8, "fta_sd": 1.5}
            fb.append(rr)
        rows = pd.concat([rows, pd.DataFrame(fb)], ignore_index=True)
    for stat in ["pts", "reb", "ast", "tpm", "fga", "tpa", "fta"]:
        rows[stat + "_rate"] = rows[stat + "_m"].to_numpy() / np.maximum(rows["mins_m"].to_numpy(), 4.0)
    rows = rows.sort_values("mins_m", ascending=False)
    keep = list(rows.head(10).index) + [i for i in rows.index if rows.loc[i, "name_key"] in prop_keys and i not in list(rows.head(10).index)]
    rows = rows.loc[keep].reset_index(drop=True)
    if len(rows) > 5:
        top5 = set(rows.sort_values(["start_rate", "mins_m"], ascending=False).head(5).name_key)
        rows["is_starter"] = rows.name_key.isin(top5).astype(float)
    else:
        rows["is_starter"] = 1.0
    # normalise expected minutes to 240
    tot = rows["mins_m"].sum()
    if tot > 0:
        rows["mins_m"] = rows["mins_m"] * 240.0 / tot
    return rows


def simulate_players(rng, N, path, roster, team_is_home, params, stats_team, ot_flag):
    """Simulate rotation minutes and allocate team box stats to players (conservation lock)."""
    P = len(roster)
    if P == 0:
        return None
    team_margin = path["margin"] if team_is_home else -path["margin"]
    abs_m = np.abs(team_margin)
    q4_blow = np.clip(abs_m - 12.0, 0.0, None)
    mu_min = roster["mins_m"].to_numpy(float)
    sd_ratio = np.clip(roster["mins_sd"].to_numpy(float) / np.maximum(mu_min, 1.0), 0.10, 0.38) * params["sigma_min_scale"]
    is_st = roster["is_starter"].to_numpy(float)
    played_rate = roster["played_rate"].to_numpy(float)
    # path-level minutes noise
    zmin = rng.normal(0.0, 1.0, (N, P))
    raw = mu_min[None, :] * np.exp(zmin * sd_ratio[None, :] - 0.5 * (sd_ratio[None, :] ** 2))
    # blowout exit / bench minutes
    blow_factor = np.where(is_st[None, :] >= 0.5,
                           np.clip(1.0 - 0.011 * q4_blow[:, None], 0.55, 1.05),
                           np.clip(1.0 + 0.013 * q4_blow[:, None], 1.0, 1.35))
    # foul trouble hazard: early fouls scale with expected minutes
    early_fouls = rng.poisson(0.095 * mu_min[None, :], size=(N, P))
    foul_factor = np.where(early_fouls >= 3, 0.80, np.where(early_fouls >= 2, 0.90, 1.0))
    # DNP probability for low-minute players
    dnp_roll = rng.random((N, P))
    p_play = np.clip(played_rate[None, :] * 0.98, 0.05, 0.99)
    played = dnp_roll < p_play
    minutes = raw * blow_factor * foul_factor * played
    # start impact: starters slightly more minutes in close games
    close = (abs_m < 5.0).astype(float)
    minutes *= np.where(is_st[None, :] >= 0.5, 1.0 + 0.02 * close[:, None], 1.0)
    minutes = np.clip(minutes, 0.0, 44.0)
    # normalise team minutes per path: 240 (+25 per OT)
    total_min = 240.0 + 25.0 * ot_flag
    s = minutes.sum(1, keepdims=True)
    # if all zero, fallback to mu_min
    bad = s[:, 0] <= 1e-6
    if bad.any():
        minutes[bad] = mu_min[None, :]
        s = minutes.sum(1, keepdims=True)
    minutes = minutes * (total_min[:, None] / np.maximum(s, 1e-6))
    minutes = np.clip(minutes, 0.0, 48.0)
    minutes = minutes * (total_min[:, None] / np.maximum(minutes.sum(1, keepdims=True), 1e-6))

    # per-quarter shares (starters ~Q1/Q4 slightly higher; Q4 blowout reduction)
    base_share = np.array([0.250, 0.251, 0.249, 0.250])[None, :, None]
    q_share = np.broadcast_to(np.repeat(base_share, P, axis=2), (N, 4, P)).copy()
    q_share[:, 0, :] += 0.010 * is_st[None, :]
    q_share[:, 3, :] += 0.015 * is_st[None, :]
    q_share[:, 3, :] -= 0.025 * q4_blow[:, None] * is_st[None, :]
    q_share[:, 3, :] = np.maximum(q_share[:, 3, :], 0.05)
    q_share = q_share / q_share.sum(axis=1, keepdims=True)
    q_minutes = np.zeros((N, 4, P), dtype=np.float32)
    for q in range(4):
        q_minutes[:, q, :] = minutes * q_share[:, q, :]
    q_minutes = q_minutes * (minutes[:, None, :] / np.maximum(q_minutes.sum(1, keepdims=True), 1e-6))

    # player stat allocation shares
    def shares_for(rate_col):
        w = minutes * roster[rate_col].to_numpy(float)[None, :]
        # Dirichlet-like usage noise via gamma
        noise = rng.gamma(shape=10.0, scale=0.1, size=(N, P))
        w = w * noise
        w = np.maximum(w, 1e-9)
        return w / w.sum(1, keepdims=True)

    def allocate(total_counts, shares):
        Nn, Pp = shares.shape
        shares = np.clip(shares, 0.0, 1.0)
        shares = shares / np.maximum(shares.sum(1, keepdims=True), 1e-9)
        rem = np.maximum(total_counts.astype(np.int32), 0).copy()
        out = np.zeros((Nn, Pp), dtype=np.int16)
        rem_share = np.ones(Nn)
        for j in range(Pp - 1):
            pj = np.clip(shares[:, j] / np.maximum(rem_share, 1e-9), 0.0, 1.0)
            c = rng.binomial(rem, pj)
            out[:, j] = c
            rem -= c
            rem_share -= shares[:, j]
        out[:, Pp - 1] = np.maximum(rem, 0)
        return out

    pts_sh = shares_for("pts_rate")
    reb_sh = shares_for("reb_rate")
    ast_sh = shares_for("ast_rate")
    tpm_sh = shares_for("tpm_rate")
    fga_sh = shares_for("fga_rate")
    tpa_sh = shares_for("tpa_rate")
    fta_sh = shares_for("fta_rate")

    team_pts = stats_team["pts"] if "pts" in stats_team else None
    # team total points is path total for this side
    PTS = path["H"] if team_is_home else path["A"]
    FGA = stats_team["fga"][:, 1 if team_is_home else 0]
    FGM = stats_team["fgm"][:, 1 if team_is_home else 0]
    TPA = stats_team["tpa"][:, 1 if team_is_home else 0]
    TPM = stats_team["tpm"][:, 1 if team_is_home else 0]
    FTA = stats_team["fta"][:, 1 if team_is_home else 0]
    REB = stats_team["reb"][:, 1 if team_is_home else 0]
    AST = stats_team["ast"][:, 1 if team_is_home else 0]
    p_out = {
        "minutes": minutes.astype(np.float32),
        "q_minutes": q_minutes.astype(np.float32),
        "pts": allocate(PTS, pts_sh).astype(np.float32),
        "reb": allocate(REB, reb_sh).astype(np.float32),
        "ast": allocate(AST, ast_sh).astype(np.float32),
        "tpm": allocate(TPM, tpm_sh).astype(np.float32),
        "fga": allocate(FGA, fga_sh).astype(np.float32),
        "tpa": allocate(TPA, tpa_sh).astype(np.float32),
        "fta": allocate(FTA, fta_sh).astype(np.float32),
        "early_fouls": early_fouls.astype(np.int8),
        "foul_trouble": ((early_fouls >= 2).any(1)).astype(bool),
        "blowout_exit": blow_factor[:, :].min(1),
        "roster": roster,
    }
    return p_out


def summarize_player(p_arr, idx, metrics=("minutes", "pts", "reb", "ast", "tpm", "fga", "tpa", "fta")):
    out = {}
    for m in metrics:
        a = p_arr[m][:, idx]
        qs = np.quantile(a, [0.05, 0.10, 0.50, 0.90, 0.95])
        out[m] = {
            "mean": float(a.mean()), "sd": float(a.std()),
            "q05": float(qs[0]), "q10": float(qs[1]), "q50": float(qs[2]),
            "q90": float(qs[3]), "q95": float(qs[4]),
        }
    qm = p_arr["q_minutes"][:, :, idx].mean(0)
    out["q_minutes_mean"] = [float(qm[q].mean()) for q in range(4)]
    return out


# ---------------------------------------------------------------------------
# Leg evaluation for NBA 2026-27
# ---------------------------------------------------------------------------
def game_p_yes(row, path, home_team, away_team):
    mt = row["market_type"]
    if mt == "total":
        return float(np.mean(path["total"] > float(row["line"])))
    tick = str(row["ticker"])
    suf = tick.split("-")[-1]
    codes = [E2K.get(home_team, home_team), E2K.get(away_team, away_team), home_team, away_team]
    tcode, _ = parse_team_suffix(suf, codes)
    team = None
    if tcode is not None and tcode != "TIE":
        tc = norm_team(K2E.get(tcode, tcode))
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


def period_p_yes(row, path, period, event_away, event_home):
    if period == "1Q":
        a_score, h_score = path["q1_away"], path["q1_home"]
    elif period == "1H":
        a_score, h_score = path["h1_away"], path["h1_home"]
    else:
        return np.nan
    mt = row["mtype"]
    if mt == "TOTAL":
        return float(np.mean((a_score + h_score) > float(row["strike"])))
    suf = str(row["suffix"])
    tcode, _ = parse_team_suffix(suf, [event_away, event_home])
    if mt == "SPREAD":
        if tcode == event_away:
            m = a_score - h_score
        elif tcode == event_home:
            m = h_score - a_score
        else:
            return np.nan
        return float(np.mean(m > float(row["strike"])))
    if mt == "WINNER":
        if tcode == "TIE":
            return float(np.mean(h_score == a_score))
        if tcode == event_away:
            return float(np.mean(a_score > h_score))
        if tcode == event_home:
            return float(np.mean(h_score > a_score))
        return np.nan
    if mt == "TEAMTOTAL":
        if tcode == event_away:
            return float(np.mean(a_score > float(row["strike"])))
        if tcode == event_home:
            return float(np.mean(h_score > float(row["strike"])))
        return np.nan
    return np.nan


def simulate_nba_game(rng, N, data, gid, params, anchor_df=None, season=None, props_gid=None,
                      box_feat=None, anchor_mode="consensus"):
    hrow, arow = get_game_rows(data, season=season, gid=gid)
    home = hrow["team"]
    away = arow["team"]
    date = hrow["date"]
    eh = exp_scores(hrow, params)
    ea = exp_scores(arow, params)
    meta = {"source": "rating"}
    if anchor_mode == "consensus" and anchor_df is not None:
        anc = extract_consensus_anchor(anchor_df, gid, home, away)
        if anc is not None:
            eh, ea, ameta = anc
            meta = ameta
    path = sim_game_paths(rng, N, eh, ea, params)
    path["home_team"] = home
    path["away_team"] = away
    path["game_id"] = gid
    path["date"] = date
    path["anchor"] = meta
    # players
    rosters = {}
    player_sims = {}
    for team, is_home in [(away, False), (home, True)]:
        pg = props_gid[props_gid.team == team] if props_gid is not None and len(props_gid) > 0 else None
        roster = get_roster(team, gid, date, data["box"], box_feat, props_gid=pg)
        if len(roster) == 0:
            continue
        rosters[team] = roster
        ot_flag = path.get("ot_flag", np.zeros(N, dtype=float))
        player_sims[team] = simulate_players(rng, N, path, roster, is_home, params, path["stats"], ot_flag)
    path["players"] = player_sims
    path["rosters"] = rosters
    return path


def eval_nba_props(path, props_rows, box_actual, rng=None, N=None):
    """Return per-leg records (compact dict list) for props_rows belonging to this game."""
    recs = []
    if len(props_rows) == 0:
        return recs
    home = path["home_team"]
    away = path["away_team"]
    box_idx = box_actual.set_index(["gid", "name_key"]) if len(box_actual) else None
    for (pkey, mtype), grp in props_rows.groupby(["player_key", "market_type"], sort=False):
        team = norm_team(grp["team"].iloc[0])
        psim = path["players"].get(team)
        if psim is None:
            continue
        roster = psim["roster"]
        hitmask = roster["name_key"].to_numpy() == str(pkey).lower()
        if not hitmask.any():
            continue
        j = int(np.where(hitmask)[0][0])
        stat = MK_MAP.get(mtype)
        if stat is None:
            continue
        arr = psim[stat][:, j]
        mean = float(arr.mean())
        sd = float(arr.std())
        q10 = float(np.quantile(arr, 0.10))
        q90 = float(np.quantile(arr, 0.90))
        # actual from box
        actual = np.nan
        if box_idx is not None and (str(grp.iloc[0]["game_id"]), str(pkey).lower()) in box_idx.index:
            actual = float(box_idx.loc[(str(grp.iloc[0]["game_id"]), str(pkey).lower()), stat])
        lines = grp["line"].to_numpy(float)
        uniq = np.unique(lines[np.isfinite(lines)])
        p_over_map = {float(l): float(np.mean(arr > l)) for l in uniq}
        for _, r in grp.iterrows():
            line = float(r["line"])
            if not np.isfinite(line) or line not in p_over_map:
                continue
            p_over = p_over_map[line]
            side_yes = str(r["side"]).lower() == "yes"
            p_side = p_over if side_yes else 1.0 - p_over
            recs.append({
                "market_type": mtype, "side": str(r["side"]).lower(), "line": line,
                "ask": float(r["ask"]), "bid": float(r["bid"]), "hit": float(r["hit"]),
                "p_sim": float(p_side), "p_over": float(p_over),
                "model_p": float(r["model_p"]) if pd.notna(r.get("model_p", np.nan)) else np.nan,
                "player_key": pkey, "team": team, "game_id": str(path["game_id"]),
                "game_date_pt": str(r["game_date_pt"]), "stat": stat,
                "sim_mean": mean, "sim_sd": sd, "sim_q10": q10, "sim_q90": q90,
                "actual": actual, "n_paths": int(arr.shape[0]),
            })
    return recs


def player_micro_records(path, box_actual, team_rosters):
    """Predicted vs actual micro components for actual players in this game."""
    recs = []
    if len(box_actual) == 0:
        return recs
    box_idx = box_actual.set_index(["gid", "name_key"])
    for team, psim in path["players"].items():
        roster = psim["roster"]
        for j, prow in roster.iterrows():
            nk = str(prow["name_key"]).lower()
            key = (str(path["game_id"]), nk)
            if key not in box_idx.index:
                continue
            a = box_idx.loc[key]
            if isinstance(a, pd.DataFrame):
                a = a.iloc[0]
            am = float(a["minutes"])
            if am <= 0:
                continue
            pm = psim["minutes"][:, j]
            rec = {
                "game_id": str(path["game_id"]), "player": nk, "team": team,
                "is_starter": bool(prow["is_starter"] >= 0.5),
                "team_margin": float(np.mean(path["margin"] if team == path["home_team"] else -path["margin"])),
                "abs_margin": float(np.mean(np.abs(path["margin"]))),
                "pred_minutes": float(pm.mean()), "pred_minutes_sd": float(pm.std()),
                "pred_minutes_q10": float(np.quantile(pm, 0.10)),
                "pred_minutes_q90": float(np.quantile(pm, 0.90)),
                "actual_minutes": am,
                "foul_trouble_prob": float(psim["foul_trouble"].mean()),
                "q_min_pred": [float(psim["q_minutes"][:, q, j].mean()) for q in range(4)],
            }
            for stat in ["pts", "reb", "ast", "tpm", "fga", "tpa", "fta"]:
                arr = psim[stat][:, j]
                rec[f"pred_{stat}"] = float(arr.mean())
                rec[f"pred_{stat}_sd"] = float(arr.std())
                rec[f"pred_{stat}_q10"] = float(np.quantile(arr, 0.10))
                rec[f"pred_{stat}_q90"] = float(np.quantile(arr, 0.90))
                rec[f"actual_{stat}"] = float(a.get(stat, np.nan))
            # rates per minute
            for stat in ["fga", "tpa", "fta", "reb", "ast"]:
                rec[f"pred_{stat}_per_min"] = rec[f"pred_{stat}"] / max(rec["pred_minutes"], 1e-6)
                rec[f"actual_{stat}_per_min"] = rec[f"actual_{stat}"] / max(am, 1e-6)
            rec["pred_usage"] = (rec["pred_fga"] + 0.44 * rec["pred_fta"]) / max(rec["pred_minutes"], 1e-6)
            rec["actual_usage"] = (rec["actual_fga"] + 0.44 * rec["actual_fta"]) / max(am, 1e-6)
            recs.append(rec)
    return recs


def collect_quantile_pairs(paths_team, paths_actual, key, actual_col):
    """Per-game simulated percentiles vs actual outcomes for distribution calibration."""
    out = []
    for gid, path in paths_team.items():
        if gid not in paths_actual:
            continue
        a = float(paths_actual[gid].get(actual_col, np.nan))
        if not np.isfinite(a):
            continue
        arr = path[key]
        out.append({
            "game_id": gid, "actual": a,
            "q05": float(np.quantile(arr, 0.05)), "q10": float(np.quantile(arr, 0.10)),
            "q25": float(np.quantile(arr, 0.25)), "q50": float(np.quantile(arr, 0.50)),
            "q75": float(np.quantile(arr, 0.75)), "q90": float(np.quantile(arr, 0.90)),
            "q95": float(np.quantile(arr, 0.95)),
            "sim_mean": float(arr.mean()), "sim_sd": float(arr.std()),
        })
    return out
