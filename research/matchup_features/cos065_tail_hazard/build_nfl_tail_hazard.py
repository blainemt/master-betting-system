"""Build strictly causal (shift(1), mutation_test_max_diff == 0.0) CoS-065 Track 2A
NFL Tail-Bust / Ceiling-Hazard & Floor-Hazard feature parquet (2023 .. 2025).

Keyed by (gid, pid) with ET slate_date. Namespace: th_nfl_* (0% nulls).
Incorporates all 3 CoS-065 pillars + NFL Specialist Track 1B specs (commit 8b1bcd5d6):
  1. Right-tail & left-tail empirical distribution stats (PASS_YDS, RUSH_YDS, REC_YDS, REC, TD):
     mean12 (for contract cushion_no), std12, max10, p90_12, p95_exp, skew12,
     discrete NegBin Fano factor (var/mean), spike15/20, last_spike,
     min10, p10_12, p05_exp, dud50, zero_rate12, cv12, downside_sd12.
  2. NFL Specialist priority lagged features & role/teammate-out elasticity:
     rb_snap_share_prior3 (l3_snap_mean & l3_snap_min), low_snap_tail_rate10, role_flip_rate10,
     snap_range10, snap_p90_m_p10, role_promo_spike_risk,
     lagged_adot, lagged_deep_tgt_rate (air_yards>=15), lagged_targets_pg, lagged_carries_pg,
     lagged_max_play_yds, lagged_rec25_rate (share of prior games with a 25+ yd catch),
     prior-week vacated targets/carries & player elasticity, pretip depth-chart RB2/promo flags.
  3. Pregame game-script tail proxies:
     team_spread, abs_spread, fav_ge10_flag (blowout benching risk), pregame_total,
     blowout_prob_proxy (sigma=13.5), tight_spread_flag (|spread|<=3.0), ot_risk_proxy,
     team/opp prior plays-per-game pace, plus explicit interactions.
"""
import gc, math, os
import numpy as np
import pandas as pd

BASE = "/workspace/master-betting"
RAW = "/workspace/nfl_cos050_051/raw"
OUT_DIR = os.path.dirname(os.path.abspath(__file__))


def _norm_cdf(x):
    return 0.5 * (1.0 + np.vectorize(math.erf)(x / math.sqrt(2.0)))


def _group_bounds(df, cols):
    codes = np.zeros(len(df), dtype=np.int64)
    for c in cols:
        codes = codes * 1000003 + pd.factorize(df[c], sort=False)[0]
    chg = np.flatnonzero(np.r_[True, codes[1:] != codes[:-1], True])
    return chg[:-1], chg[1:]


def _fast_tail_stats(x, starts, ends, win_s=10, win_l=12, min_spike_floor=1.0, fano_cap=80.0):
    n = len(x)
    out = {k: np.full(n, np.nan, dtype=np.float64) for k in [
        "mean12", "std12", "max10", "p90_12", "p95_exp", "skew12", "fano12",
        "spike15_12", "spike20_12", "last_spike",
        "min10", "p10_12", "p05_exp", "dud50_12", "zero_rate12", "cv12", "downside_sd12",
    ]}
    for s, e in zip(starts, ends):
        m = e - s
        if m <= 1:
            continue
        arr = x[s:e]
        sp15_h = np.zeros(m); sp20_h = np.zeros(m); dud_h = np.zeros(m)
        zero_h = (arr == 0.0).astype(np.float64)
        for i in range(1, m):
            lo_s = max(0, i - win_s); lo_l = max(0, i - win_l)
            ws = arr[lo_s:i]; wl = arr[lo_l:i]; we = arr[:i]
            cnt = len(wl)
            mu = float(wl.mean())
            out["mean12"][s + i] = mu
            out["max10"][s + i] = float(ws.max())
            out["min10"][s + i] = float(ws.min())
            if cnt >= 2:
                var = float(wl.var(ddof=0))
                sd = math.sqrt(var)
                out["std12"][s + i] = sd
                denom = max(mu, 0.1)
                out["fano12"][s + i] = min(var / denom, fano_cap)
                out["cv12"][s + i] = min(sd / denom, 4.0)
                d = np.minimum(wl - mu, 0.0)
                out["downside_sd12"][s + i] = math.sqrt(float(np.mean(d * d)))
                if cnt >= 4 and sd > 1e-9:
                    z = (wl - mu) / sd
                    out["skew12"][s + i] = float(np.clip(np.mean(z * z * z), -4.0, 4.0))
            if cnt >= 3:
                out["p90_12"][s + i] = float(np.percentile(wl, 90))
                out["p10_12"][s + i] = float(np.percentile(wl, 10))
                out["p95_exp"][s + i] = float(np.percentile(we, 95))
                out["p05_exp"][s + i] = float(np.percentile(we, 5))
            if i >= 2:
                prev_mu = out["mean12"][s + i - 1]
                prev_x = arr[i - 1]
                sp15_h[i - 1] = 1.0 if (prev_x > 0 and prev_x >= max(1.5 * prev_mu, min_spike_floor)) else 0.0
                sp20_h[i - 1] = 1.0 if (prev_x > 0 and prev_x >= max(2.0 * prev_mu, min_spike_floor)) else 0.0
                dud_h[i - 1] = 1.0 if (prev_x <= 0.5 * prev_mu or prev_x == 0.0) else 0.0
                out["last_spike"][s + i] = sp15_h[i - 1]
                out["spike15_12"][s + i] = float(sp15_h[lo_l:i].mean())
                out["spike20_12"][s + i] = float(sp20_h[lo_l:i].mean())
                out["dud50_12"][s + i] = float(dud_h[lo_l:i].mean())
                out["zero_rate12"][s + i] = float(zero_h[lo_l:i].mean())
    return out


def load_pbp_player_game_stats():
    usecols = [
        "game_id", "season", "week", "game_date", "posteam",
        "pass_attempt", "rush_attempt", "complete_pass",
        "passing_yards", "rushing_yards", "receiving_yards", "air_yards",
        "pass_touchdown", "rush_touchdown",
        "passer_player_id", "rusher_player_id", "receiver_player_id",
        "play_type",
    ]
    pg_parts, tm_parts = [], []
    for yr in (2023, 2024, 2025):
        fp = f"{RAW}/play_by_play_{yr}.csv.gz"
        df = pd.read_csv(fp, usecols=usecols, low_memory=False)
        df = df[df["posteam"].notna()].copy()

        scrim = df[df["play_type"].isin(["pass", "run"])]
        tm_pace = scrim.groupby(["game_id", "season", "week", "game_date", "posteam"], as_index=False).size().rename(
            columns={"game_id": "gid", "posteam": "team", "size": "tm_plays"}
        )
        tm_parts.append(tm_pace)

        p_pass = df[df["passer_player_id"].notna() & (df["pass_attempt"] == 1)].groupby(
            ["game_id", "season", "week", "posteam", "passer_player_id"], as_index=False
        ).agg(pass_yds=("passing_yards", "sum"), pass_td=("pass_touchdown", "sum")).rename(
            columns={"game_id": "gid", "posteam": "team", "passer_player_id": "pid"}
        )

        p_rush = df[df["rusher_player_id"].notna() & (df["rush_attempt"] == 1)].groupby(
            ["game_id", "season", "week", "posteam", "rusher_player_id"], as_index=False
        ).agg(
            rush_yds=("rushing_yards", "sum"),
            carries=("rush_attempt", "sum"),
            rush_td=("rush_touchdown", "sum"),
            max_rush_play=("rushing_yards", "max"),
        ).rename(columns={"game_id": "gid", "posteam": "team", "rusher_player_id": "pid"})

        rec_df = df[df["receiver_player_id"].notna() & (df["pass_attempt"] == 1)].copy()
        rec_df["ay_valid"] = rec_df["air_yards"].notna().astype(float)
        rec_df["ay_clean"] = rec_df["air_yards"].fillna(0.0)
        rec_df["deep_tgt"] = (rec_df["air_yards"].fillna(-99.0) >= 15.0).astype(float)
        rec_df["rec25_play"] = ((rec_df["complete_pass"] == 1) & (rec_df["receiving_yards"].fillna(0.0) >= 25.0)).astype(float)
        p_rec = rec_df.groupby(
            ["game_id", "season", "week", "posteam", "receiver_player_id"], as_index=False
        ).agg(
            rec_yds=("receiving_yards", "sum"),
            rec=("complete_pass", "sum"),
            targets=("pass_attempt", "sum"),
            rec_td=("pass_touchdown", "sum"),
            ay_sum=("ay_clean", "sum"),
            ay_cnt=("ay_valid", "sum"),
            deep_tgts=("deep_tgt", "sum"),
            max_rec_play=("receiving_yards", "max"),
            has_rec25=("rec25_play", "max"),
        ).rename(columns={"game_id": "gid", "posteam": "team", "receiver_player_id": "pid"})

        m = p_pass.merge(p_rush, on=["gid", "season", "week", "team", "pid"], how="outer")
        m = m.merge(p_rec, on=["gid", "season", "week", "team", "pid"], how="outer")
        for c in ["pass_yds", "pass_td", "rush_yds", "carries", "rush_td", "max_rush_play",
                  "rec_yds", "rec", "targets", "rec_td", "ay_sum", "ay_cnt", "deep_tgts", "max_rec_play", "has_rec25"]:
            m[c] = m[c].fillna(0.0)
        m["td"] = m["rush_td"] + m["rec_td"] + m["pass_td"]
        m["max_play_yds"] = np.maximum(m["max_rec_play"], m["max_rush_play"])
        pg_parts.append(m)
        del df, scrim, rec_df, p_pass, p_rush, p_rec
        gc.collect()

    return pd.concat(pg_parts, ignore_index=True), pd.concat(tm_parts, ignore_index=True)


def build_features(contracts_in, pg_in, tm_pace_in, nfl_shocks_in):
    c = contracts_in.copy()
    c["gid"] = c["gid"].astype(str); c["pid"] = c["pid"].astype(str)
    c["team"] = np.where(c["home"] == 1, c["home_team"], c["away_team"])
    c["opp"] = c["opponent"].astype(str)
    spine = c.groupby(["gid", "pid"], as_index=False).agg(
        season=("nfl_season", "first"), week=("week", "first"), date=("date", "first"),
        team=("team", "first"), opp=("opp", "first"),
        team_spread=("team_spread", "first"), abs_spread=("abs_spread", "first"),
        total_line=("total_line", "first"), snap_pct=("snap_pct", "first"),
    )
    spine["date"] = pd.to_datetime(spine["date"])
    spine["snap_pct"] = pd.to_numeric(spine["snap_pct"], errors="coerce").fillna(0.0)

    pg = pg_in.copy()
    pg["gid"] = pg["gid"].astype(str); pg["pid"] = pg["pid"].astype(str)
    pg_cols = ["pass_yds", "rush_yds", "rec_yds", "rec", "targets", "carries", "td",
               "ay_sum", "ay_cnt", "deep_tgts", "max_play_yds", "has_rec25"]
    df = spine.merge(pg[["gid", "pid"] + pg_cols].drop_duplicates(["gid", "pid"]), on=["gid", "pid"], how="left")
    for col in pg_cols:
        df[col] = df[col].fillna(0.0)

    df = df.sort_values(["pid", "season", "week", "gid"]).reset_index(drop=True)
    starts, ends = _group_bounds(df, ["pid", "season"])
    n = len(df)
    n_prior = np.zeros(n, dtype=np.float64)
    for s, e in zip(starts, ends):
        n_prior[s:e] = np.arange(e - s, dtype=np.float64)

    new_cols = {"n_prior_p": n_prior}

    # Pillar 1: 5 NFL stat categories (strictly shift(1))
    for st, flr in [("pass_yds", 15.0), ("rush_yds", 10.0), ("rec_yds", 10.0), ("rec", 1.0), ("td", 1.0)]:
        res = _fast_tail_stats(df[st].values.astype(np.float64), starts, ends, win_s=10, win_l=12, min_spike_floor=flr)
        for k, v in res.items():
            new_cols[f"th_nfl_{st}_{k}"] = v

    # NFL Specialist priority lagged features (strictly shift(1)):
    # rb_snap_share_prior3 (l3_snap_mean, l3_snap_min), lagged_adot, lagged_deep_tgt_rate,
    # lagged_targets_pg, lagged_carries_pg, lagged_max_play_yds, lagged_rec25_rate
    sn = df["snap_pct"].values.astype(np.float64)
    ay_s = df["ay_sum"].values.astype(np.float64); ay_c = df["ay_cnt"].values.astype(np.float64)
    dtgt = df["deep_tgts"].values.astype(np.float64); tgts = df["targets"].values.astype(np.float64)
    cars = df["carries"].values.astype(np.float64); mp = df["max_play_yds"].values.astype(np.float64)
    r25 = df["has_rec25"].values.astype(np.float64)

    sn_m10 = np.full(n, np.nan); sn_l3_m = np.full(n, np.nan); sn_l3_min = np.full(n, np.nan)
    sn_rng = np.full(n, np.nan); sn_p90p10 = np.full(n, np.nan); sn_p90 = np.full(n, np.nan)
    low_sn_r = np.full(n, np.nan); flip_r = np.full(n, np.nan)
    lag_adot = np.full(n, np.nan); lag_deep = np.full(n, np.nan)
    lag_tpg = np.full(n, np.nan); lag_cpg = np.full(n, np.nan)
    lag_maxp = np.full(n, np.nan); lag_r25 = np.full(n, np.nan)

    for s, e in zip(starts, ends):
        m = e - s
        if m <= 1:
            continue
        sna = sn[s:e]
        hi_sn = (sna >= 0.60).astype(np.float64)
        flips = np.zeros(m); flips[1:] = (hi_sn[1:] != hi_sn[:-1]).astype(np.float64)
        low_h = np.zeros(m)
        for i in range(1, m):
            lo10 = max(0, i - 10); lo3 = max(0, i - 3)
            w10 = sna[lo10:i]; w3 = sna[lo3:i]
            sn_m10[s + i] = float(w10.mean())
            sn_l3_m[s + i] = float(w3.mean())
            sn_l3_min[s + i] = float(w3.min())
            sn_rng[s + i] = float(w10.max() - w10.min())
            if len(w10) >= 3:
                p90 = float(np.percentile(w10, 90)); p10 = float(np.percentile(w10, 10))
                sn_p90[s + i] = p90; sn_p90p10[s + i] = p90 - p10
            flip_r[s + i] = float(flips[lo10:i].mean())
            if i >= 2:
                prev_m = sn_m10[s + i - 1]
                low_h[i - 1] = 1.0 if (prev_m >= 0.35 and sna[i - 1] <= 0.65 * prev_m) else 0.0
                low_sn_r[s + i] = float(low_h[lo10:i].mean())

            # Expanding prior PBP profile
            ayc = float(ay_c[s:s + i].sum())
            if ayc >= 1.0:
                lag_adot[s + i] = float(ay_s[s:s + i].sum()) / ayc
            tc = float(tgts[s:s + i].sum())
            if tc >= 1.0:
                lag_deep[s + i] = float(dtgt[s:s + i].sum()) / tc
            lag_tpg[s + i] = tc / i
            lag_cpg[s + i] = float(cars[s:s + i].sum()) / i
            lag_maxp[s + i] = float(mp[s:s + i].max())
            lag_r25[s + i] = float(r25[s:s + i].mean())

    new_cols["th_nfl_snap_mean10"] = sn_m10
    new_cols["th_nfl_rb_snap_share_prior3"] = sn_l3_m
    new_cols["th_nfl_l3_snap_min"] = sn_l3_min
    new_cols["th_nfl_low_snap_tail_rate10"] = low_sn_r
    new_cols["th_nfl_role_flip_rate10"] = flip_r
    new_cols["th_nfl_snap_range10"] = np.clip(sn_rng, 0.0, 1.0)
    new_cols["th_nfl_snap_p90_m_p10"] = np.clip(sn_p90p10, 0.0, 1.0)
    new_cols["th_nfl_role_promo_spike_risk"] = np.clip(1.0 - np.nan_to_num(sn_m10, nan=0.5), 0.0, 1.0) * np.maximum(0.0, np.nan_to_num(sn_p90 - sn_m10, nan=0.0))
    new_cols["th_nfl_lagged_adot"] = np.clip(lag_adot, -5.0, 35.0)
    new_cols["th_nfl_lagged_deep_tgt_rate"] = np.clip(lag_deep, 0.0, 1.0)
    new_cols["th_nfl_lagged_targets_pg"] = lag_tpg
    new_cols["th_nfl_lagged_carries_pg"] = lag_cpg
    new_cols["th_nfl_lagged_max_play_yds"] = lag_maxp
    new_cols["th_nfl_lagged_rec25_rate"] = lag_r25

    df = pd.concat([df, pd.DataFrame(new_cols, index=df.index)], axis=1)

    # Strictly causal pretip_* shocks from CoS-058
    if nfl_shocks_in is not None and len(nfl_shocks_in) > 0:
        sh = nfl_shocks_in[[
            "game_id", "pid", "pretip_vac_tgt_prevg", "pretip_vac_car_prevg",
            "pretip_wr1_out_prevg", "pretip_rb1_out_prevg", "pretip_dc_is_rb2", "pretip_dc_promo_to_1"
        ]].copy().rename(columns={"game_id": "gid"})
        sh["gid"] = sh["gid"].astype(str); sh["pid"] = sh["pid"].astype(str)
        df = df.merge(sh.drop_duplicates(["gid", "pid"]), on=["gid", "pid"], how="left")
    else:
        for c_sh in ["pretip_vac_tgt_prevg", "pretip_vac_car_prevg", "pretip_wr1_out_prevg", "pretip_rb1_out_prevg", "pretip_dc_is_rb2", "pretip_dc_promo_to_1"]:
            df[c_sh] = 0.0

    sh_cols = {}
    for old, new in [
        ("pretip_vac_tgt_prevg", "th_nfl_vac_tgt_prevg"),
        ("pretip_vac_car_prevg", "th_nfl_vac_car_prevg"),
        ("pretip_wr1_out_prevg", "th_nfl_wr1_out_prevg"),
        ("pretip_rb1_out_prevg", "th_nfl_rb1_out_prevg"),
        ("pretip_dc_is_rb2", "th_nfl_dc_is_rb2"),
        ("pretip_dc_promo_to_1", "th_nfl_dc_promo_to_1"),
    ]:
        sh_cols[new] = pd.to_numeric(df[old], errors="coerce").fillna(0.0).values
    df = pd.concat([df, pd.DataFrame(sh_cols, index=df.index)], axis=1)

    # Player historical target/carry elasticity when team had high prior-week vacated load (strictly shift(1))
    df = df.sort_values(["pid", "season", "week", "gid"]).reset_index(drop=True)
    is_hv_t = (df["th_nfl_vac_tgt_prevg"] >= 6.0).astype(float)
    is_hv_c = (df["th_nfl_vac_car_prevg"] >= 8.0).astype(float)
    df["_hvt_c"] = is_hv_t; df["_hvt_y"] = df["rec_yds"] * is_hv_t; df["_lvt_y"] = df["rec_yds"] * (1.0 - is_hv_t)
    df["_hvc_c"] = is_hv_c; df["_hvc_y"] = df["rush_yds"] * is_hv_c; df["_lvc_y"] = df["rush_yds"] * (1.0 - is_hv_c)
    gp3 = df.groupby(["pid", "season"], sort=False)
    hvt_n = gp3["_hvt_c"].transform(lambda s: s.shift(1).cumsum()).fillna(0.0)
    lvt_n = (df["n_prior_p"] - hvt_n).clip(lower=0.0)
    el_rec = np.where(
        (hvt_n >= 1) & (lvt_n >= 1),
        (hvt_n / (hvt_n + 3.0)) * (
            gp3["_hvt_y"].transform(lambda s: s.shift(1).cumsum()).fillna(0.0) / np.maximum(hvt_n, 1.0)
            - gp3["_lvt_y"].transform(lambda s: s.shift(1).cumsum()).fillna(0.0) / np.maximum(lvt_n, 1.0)
        ), 0.0
    )
    hvc_n = gp3["_hvc_c"].transform(lambda s: s.shift(1).cumsum()).fillna(0.0)
    lvc_n = (df["n_prior_p"] - hvc_n).clip(lower=0.0)
    el_rsh = np.where(
        (hvc_n >= 1) & (lvc_n >= 1),
        (hvc_n / (hvc_n + 3.0)) * (
            gp3["_hvc_y"].transform(lambda s: s.shift(1).cumsum()).fillna(0.0) / np.maximum(hvc_n, 1.0)
            - gp3["_lvc_y"].transform(lambda s: s.shift(1).cumsum()).fillna(0.0) / np.maximum(lvc_n, 1.0)
        ), 0.0
    )

    # Pillar 3: Game-script tail proxies
    tp = tm_pace_in.sort_values(["team", "season", "week", "gid"]).reset_index(drop=True)
    tp["pace_prior6"] = tp.groupby(["team", "season"], sort=False)["tm_plays"].transform(
        lambda s: s.shift(1).rolling(6, min_periods=1).mean()
    )
    pmap = tp[["gid", "team", "pace_prior6"]].drop_duplicates(["gid", "team"])
    df = df.merge(pmap.rename(columns={"pace_prior6": "th_nfl_team_pace_prior6"}), on=["gid", "team"], how="left")
    df = df.merge(pmap.rename(columns={"team": "opp", "pace_prior6": "th_nfl_opp_pace_prior6"}), on=["gid", "opp"], how="left")

    t_sp = pd.to_numeric(df["team_spread"], errors="coerce").fillna(0.0).values
    a_sp = pd.to_numeric(df["abs_spread"], errors="coerce").fillna(pd.Series(np.abs(t_sp), index=df.index)).values
    tot = pd.to_numeric(df["total_line"], errors="coerce").fillna(44.5).values
    tp6 = df["th_nfl_team_pace_prior6"].fillna(62.0).values
    op6 = df["th_nfl_opp_pace_prior6"].fillna(62.0).values
    penv = 0.5 * (tp6 + op6)

    p3 = {
        "th_nfl_vac_elast_rec_yds": el_rec,
        "th_nfl_vac_elast_rush_yds": el_rsh,
        "th_nfl_team_pace_prior6": tp6,
        "th_nfl_opp_pace_prior6": op6,
        "th_nfl_pace_env": penv,
        "th_nfl_team_spread": t_sp,
        "th_nfl_abs_spread": a_sp,
        "th_nfl_fav_ge10_flag": (t_sp <= -10.0).astype(float),
        "th_nfl_pregame_total": tot,
        "th_nfl_blowout_prob_proxy": (1.0 - _norm_cdf((14.0 - a_sp) / 13.5)) + _norm_cdf((-14.0 - a_sp) / 13.5),
        "th_nfl_tight_spread_flag": (a_sp <= 3.0).astype(float),
        "th_nfl_ot_risk_proxy": np.exp(-a_sp / 4.5),
    }
    df = pd.concat([df.drop(columns=["th_nfl_team_pace_prior6", "th_nfl_opp_pace_prior6"]), pd.DataFrame(p3, index=df.index)], axis=1)

    for c_col in [c for c in df.columns if c.startswith("th_nfl_")]:
        if df[c_col].isna().any():
            med = float(df[c_col].median()) if df[c_col].notna().any() else 0.0
            df[c_col] = df[c_col].fillna(med)

    ix = {
        "th_nfl_ix_ot_x_rec_fano": df["th_nfl_ot_risk_proxy"] * df["th_nfl_rec_fano12"],
        "th_nfl_ix_ot_x_rec_yds_p90": df["th_nfl_ot_risk_proxy"] * df["th_nfl_rec_yds_p90_12"],
        "th_nfl_ix_total_x_rec_yds_p90": (df["th_nfl_pregame_total"] - 44.5) * df["th_nfl_rec_yds_p90_12"],
        "th_nfl_ix_total_x_rush_yds_p90": (df["th_nfl_pregame_total"] - 44.5) * df["th_nfl_rush_yds_p90_12"],
        "th_nfl_ix_pace_x_rec_fano": (df["th_nfl_pace_env"] - 62.0) * df["th_nfl_rec_fano12"],
        "th_nfl_ix_blowout_x_snap_range": df["th_nfl_blowout_prob_proxy"] * df["th_nfl_snap_range10"],
        "th_nfl_ix_dog_x_rec_yds_p90": np.maximum(0.0, df["th_nfl_team_spread"]) * df["th_nfl_rec_yds_p90_12"],
        "th_nfl_ix_fav_x_rush_yds_p90": np.maximum(0.0, -df["th_nfl_team_spread"]) * df["th_nfl_rush_yds_p90_12"],
        "th_nfl_slate_date_dummy": 0.0,
    }
    ix.pop("th_nfl_slate_date_dummy")
    df = pd.concat([df, pd.DataFrame(ix, index=df.index)], axis=1)

    df["slate_date"] = df["date"].dt.strftime("%Y-%m-%d")
    th_cols = sorted([c for c in df.columns if c.startswith("th_nfl_")])
    keep = ["gid", "pid", "slate_date", "season", "week", "team", "opp", "n_prior_p"] + th_cols
    return df[keep].reset_index(drop=True), th_cols


def run_causality_mutation_test(contracts, pg, tm_pace, nfl_shocks, out_df, feat_cols):
    max_s = int(out_df["season"].max())
    max_w = int(out_df.loc[out_df["season"] == max_s, "week"].max())
    max_gids = set(out_df.loc[(out_df["season"] == max_s) & (out_df["week"] == max_w), "gid"])

    c_m = contracts.copy()
    c_m.loc[c_m["gid"].astype(str).isin(max_gids), "snap_pct"] = 999.0
    pg_m = pg.copy()
    pg_m.loc[pg_m["gid"].astype(str).isin(max_gids), ["pass_yds", "rush_yds", "rec_yds", "rec", "targets", "carries", "td", "ay_sum", "deep_tgts", "max_play_yds", "has_rec25"]] = 999.0
    tp_m = tm_pace.copy()
    tp_m.loc[tp_m["gid"].astype(str).isin(max_gids), "tm_plays"] = 999.0

    out_m, _ = build_features(c_m, pg_m, tp_m, nfl_shocks)
    a = out_df[out_df["gid"].isin(max_gids)].sort_values(["gid", "pid"])[feat_cols].reset_index(drop=True)
    b = out_m[out_m["gid"].isin(max_gids)].sort_values(["gid", "pid"])[feat_cols].reset_index(drop=True)
    max_diff = float(np.nanmax(np.abs(a.values - b.values)))
    assert max_diff == 0.0, f"NFL CAUSALITY MUTATION FAILED: max_diff={max_diff}"
    return {"season": max_s, "week": max_w, "n_mutated_gids": len(max_gids), "n_mutated_rows": len(a), "mutation_test_max_diff": max_diff}


def main():
    contracts = pd.read_parquet(f"{BASE}/research/freebuff_runs/fs_nfl_contracts_features.parquet", columns=[
        "gid", "pid", "nfl_season", "week", "date", "home_team", "away_team", "opponent",
        "home", "team_spread", "abs_spread", "total_line", "snap_pct"
    ])
    pg, tm_pace = load_pbp_player_game_stats()
    nfl_shocks = pd.read_parquet(f"{BASE}/research/matchup_features/cos058_shocks/nfl_shocks.parquet")

    out_df, th_cols = build_features(contracts, pg, tm_pace, nfl_shocks)
    leak = run_causality_mutation_test(contracts, pg, tm_pace, nfl_shocks, out_df, th_cols)

    out_path = os.path.join(OUT_DIR, "nfl_tail_hazard.parquet")
    out_df.to_parquet(out_path, index=False)
    null_max = float(out_df[th_cols].isna().mean().max())
    print(f"NFL tail-hazard built: shape={out_df.shape}, n_th_cols={len(th_cols)}, max_null_rate={null_max:.6f}")
    print("Mutation test:", leak)
    del contracts, pg, tm_pace, nfl_shocks, out_df
    gc.collect()


if __name__ == "__main__":
    main()
