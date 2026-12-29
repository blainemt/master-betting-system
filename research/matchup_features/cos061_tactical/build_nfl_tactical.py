"""Build strictly leak-free NFL CoS-061 Track A (game-script PROE, spread x state-time shift,
backfield/receiver situational rotation) and Track B (FTN blitz/box + NGS separation/8box +
PBP aDOT/deep-allowed coverage proxies x receiver/rusher profiles) across 2023-2025.
Output: research/matchup_features/cos061_tactical/nfl_tactical_features.parquet keyed by (gid, pid).
"""
import gc, os
import numpy as np
import pandas as pd

BASE = "/workspace/master-betting"
RAW = "/workspace/nfl_cos050_051/raw"
OUT_DIR = os.path.dirname(os.path.abspath(__file__))

PBP_COLS = [
    "game_id", "play_id", "season", "week", "posteam", "defteam",
    "play_type", "pass_attempt", "rush_attempt", "complete_pass",
    "qb_dropback", "qb_hit", "sack", "pass_oe",
    "score_differential", "down", "yardline_100",
    "air_yards", "yards_after_catch",
    "receiver_player_id", "rusher_player_id",
]
FTN_COLS = [
    "nflverse_game_id", "nflverse_play_id",
    "n_defense_box", "n_blitzers", "is_contested_ball", "is_play_action", "is_screen_pass",
]

def load_pbp_ftn_agg(seasons=(2023, 2024, 2025)):
    """Stream 1 season of PBP + FTN at a time (RAM-lean) into player-game and team-game raw counts."""
    pg_list, tg_off_list, tg_def_list = [], [], []
    for yr in seasons:
        pbp = pd.read_csv(f"{RAW}/play_by_play_{yr}.csv.gz", usecols=PBP_COLS, low_memory=False)
        ftn = pd.read_csv(f"{RAW}/ftn_charting_{yr}.csv", usecols=FTN_COLS, low_memory=False)
        df = pbp.merge(ftn, left_on=["game_id", "play_id"], right_on=["nflverse_game_id", "nflverse_play_id"], how="left")
        del pbp, ftn
        gc.collect()

        # Filter to scrimmage plays (pass or rush)
        scrim = df[(df["pass_attempt"] == 1) | (df["rush_attempt"] == 1) | (df["qb_dropback"] == 1)].copy()
        del df
        scrim["is_blitz"] = (scrim["n_blitzers"].fillna(0) >= 1).astype(float)
        scrim["is_pressure"] = ((scrim["qb_hit"].fillna(0) == 1) | (scrim["sack"].fillna(0) == 1)).astype(float)
        scrim["is_sack"] = (scrim["sack"].fillna(0) == 1).astype(float)
        scrim["is_8box"] = (scrim["n_defense_box"].fillna(0) >= 8).astype(float)
        scrim["is_trail7"] = (scrim["score_differential"].fillna(0) <= -7).astype(float)
        scrim["is_lead7"] = (scrim["score_differential"].fillna(0) >= 7).astype(float)
        scrim["is_neutral"] = (scrim["score_differential"].fillna(0).abs() < 7).astype(float)
        scrim["is_rz"] = (scrim["yardline_100"].fillna(99) <= 20).astype(float)
        scrim["is_gl"] = (scrim["yardline_100"].fillna(99) <= 5).astype(float)
        scrim["is_3rd4th"] = scrim["down"].isin([3, 4]).astype(float)
        scrim["is_pass"] = (scrim["pass_attempt"].fillna(0) == 1).astype(float)
        scrim["is_rush"] = (scrim["rush_attempt"].fillna(0) == 1).astype(float)
        scrim["is_dropback"] = (scrim["qb_dropback"].fillna(0) == 1).astype(float)
        scrim["is_comp"] = (scrim["complete_pass"].fillna(0) == 1).astype(float)
        scrim["is_short_ay"] = ((scrim["is_pass"] == 1) & (scrim["air_yards"].notna()) & (scrim["air_yards"] <= 5)).astype(float)
        scrim["is_deep_ay"] = ((scrim["is_pass"] == 1) & (scrim["air_yards"].notna()) & (scrim["air_yards"] >= 15)).astype(float)
        scrim["has_ay"] = ((scrim["is_pass"] == 1) & (scrim["air_yards"].notna())).astype(float)
        scrim["ay_clean"] = np.where(scrim["has_ay"] == 1, scrim["air_yards"].fillna(0.0), 0.0)
        scrim["yac_clean"] = np.where(scrim["is_comp"] == 1, scrim["yards_after_catch"].fillna(0.0), 0.0)
        scrim["contested"] = scrim["is_contested_ball"].fillna(0).astype(float)

        # ---- Team offense game aggregates (for denominators + PROE) ----
        t_off = scrim.groupby(["game_id", "season", "week", "posteam"], as_index=False).agg(
            tm_proe_sum=("pass_oe", "sum"),
            tm_proe_cnt=("pass_oe", "count"),
            tm_pass_trail7=("is_pass", lambda s: float(s[scrim.loc[s.index, "is_trail7"] == 1].sum())),
            tm_pass_lead7=("is_pass", lambda s: float(s[scrim.loc[s.index, "is_lead7"] == 1].sum())),
            tm_pass_neut=("is_pass", lambda s: float(s[scrim.loc[s.index, "is_neutral"] == 1].sum())),
            tm_rush_lead7=("is_rush", lambda s: float(s[scrim.loc[s.index, "is_lead7"] == 1].sum())),
            tm_rush_trail7=("is_rush", lambda s: float(s[scrim.loc[s.index, "is_trail7"] == 1].sum())),
            tm_rz_plays=("is_rz", "sum"),
            tm_gl_rushes=("is_gl", lambda s: float(((s == 1) & (scrim.loc[s.index, "is_rush"] == 1)).sum())),
            tm_pass_34=("is_pass", lambda s: float(s[scrim.loc[s.index, "is_3rd4th"] == 1].sum())),
            tm_pass_blitz=("is_pass", lambda s: float(s[scrim.loc[s.index, "is_blitz"] == 1].sum())),
            tm_pass_noblitz=("is_pass", lambda s: float(s[scrim.loc[s.index, "is_blitz"] == 0].sum())),
        ).rename(columns={"game_id": "gid", "posteam": "team"})
        tg_off_list.append(t_off)

        # ---- Team defense game aggregates (scheme proxies allowed) ----
        db = scrim[scrim["is_dropback"] == 1]
        d_pass = db.groupby(["game_id", "season", "week", "defteam"], as_index=False).agg(
            def_dropbacks=("is_dropback", "sum"),
            def_blitzes=("is_blitz", "sum"),
            def_pressures=("is_pressure", "sum"),
            def_sacks=("is_sack", "sum"),
            def_ay_sum=("ay_clean", "sum"),
            def_ay_cnt=("has_ay", "sum"),
            def_deep_cnt=("is_deep_ay", "sum"),
            def_yac_sum=("yac_clean", "sum"),
            def_comp_cnt=("is_comp", "sum"),
        ).rename(columns={"game_id": "gid", "defteam": "team"})
        rs = scrim[scrim["is_rush"] == 1]
        d_rush = rs.groupby(["game_id", "season", "week", "defteam"], as_index=False).agg(
            def_rushes=("is_rush", "sum"),
            def_8box_cnt=("is_8box", "sum"),
            def_box_sum=("n_defense_box", "sum"),
            def_box_n=("n_defense_box", "count"),
        ).rename(columns={"game_id": "gid", "defteam": "team"})
        t_def = d_pass.merge(d_rush, on=["gid", "season", "week", "team"], how="outer")
        tg_def_list.append(t_def)

        # ---- Player-game receiving aggregates ----
        rec = scrim[scrim["receiver_player_id"].notna() & (scrim["is_pass"] == 1)].copy()
        rec["tgt_trail7"] = rec["is_trail7"]
        rec["tgt_lead7"] = rec["is_lead7"]
        rec["tgt_neut"] = rec["is_neutral"]
        rec["tgt_rz"] = rec["is_rz"]
        rec["tgt_34"] = rec["is_3rd4th"]
        rec["tgt_blitz"] = rec["is_blitz"]
        rec["tgt_noblitz"] = 1.0 - rec["is_blitz"]
        p_rec = rec.groupby(["game_id", "season", "week", "posteam", "receiver_player_id"], as_index=False).agg(
            p_tgts=("is_pass", "sum"),
            p_recs=("is_comp", "sum"),
            p_ay_sum=("ay_clean", "sum"),
            p_ay_cnt=("has_ay", "sum"),
            p_short_tgts=("is_short_ay", "sum"),
            p_deep_tgts=("is_deep_ay", "sum"),
            p_yac_sum=("yac_clean", "sum"),
            p_contested=("contested", "sum"),
            p_tgt_trail7=("tgt_trail7", "sum"),
            p_tgt_lead7=("tgt_lead7", "sum"),
            p_tgt_neut=("tgt_neut", "sum"),
            p_tgt_rz=("tgt_rz", "sum"),
            p_tgt_34=("tgt_34", "sum"),
            p_tgt_blitz=("tgt_blitz", "sum"),
            p_tgt_noblitz=("tgt_noblitz", "sum"),
        ).rename(columns={"game_id": "gid", "posteam": "team", "receiver_player_id": "pid"})

        # ---- Player-game rushing aggregates ----
        rsh = scrim[scrim["rusher_player_id"].notna() & (scrim["is_rush"] == 1)].copy()
        p_rsh = rsh.groupby(["game_id", "season", "week", "posteam", "rusher_player_id"], as_index=False).agg(
            p_carries=("is_rush", "sum"),
            p_car_lead7=("is_lead7", "sum"),
            p_car_trail7=("is_trail7", "sum"),
            p_car_rz=("is_rz", "sum"),
            p_car_gl=("is_gl", "sum"),
        ).rename(columns={"game_id": "gid", "posteam": "team", "rusher_player_id": "pid"})

        pg = p_rec.merge(p_rsh, on=["gid", "season", "week", "team", "pid"], how="outer")
        pg_list.append(pg)
        del scrim, rec, rsh, db, rs, p_rec, p_rsh, t_off, t_def
        gc.collect()

    return (
        pd.concat(pg_list, ignore_index=True),
        pd.concat(tg_off_list, ignore_index=True),
        pd.concat(tg_def_list, ignore_index=True),
    )

def load_ngs():
    """Load NGS receiving & rushing for 2023-2025, STRICTLY dropping week == 0 (season totals!)."""
    nr = pd.read_csv(f"{RAW}/ngs_receiving.csv.gz", usecols=[
        "season", "week", "player_gsis_id", "avg_cushion", "avg_separation", "targets"
    ])
    nr = nr[(nr["season"].isin([2023, 2024, 2025])) & (nr["week"] > 0)].rename(columns={"player_gsis_id": "pid"})
    nr = nr.groupby(["season", "week", "pid"], as_index=False).agg(
        ngs_cush=("avg_cushion", "mean"), ngs_sep=("avg_separation", "mean")
    )

    nru = pd.read_csv(f"{RAW}/ngs_rushing.csv.gz", usecols=[
        "season", "week", "player_gsis_id", "percent_attempts_gte_eight_defenders", "rush_yards_over_expected_per_att"
    ])
    nru = nru[(nru["season"].isin([2023, 2024, 2025])) & (nru["week"] > 0)].rename(columns={"player_gsis_id": "pid"})
    nru = nru.groupby(["season", "week", "pid"], as_index=False).agg(
        ngs_8box=("percent_attempts_gte_eight_defenders", "mean"),
        ngs_ryoe=("rush_yards_over_expected_per_att", "mean"),
    )
    return nr, nru

def build_features(contracts_in, pg_in, tg_off_in, tg_def_in, ngs_rec, ngs_rsh):
    # Base unique (gid, pid) keys from fs_nfl_contracts_features
    base_cols = ["gid", "pid", "nfl_season", "week", "date", "home_team", "away_team", "opponent",
                 "home", "team_spread", "abs_spread", "total_line", "snap_pct"]
    base = contracts_in[base_cols].drop_duplicates(["gid", "pid"]).copy()
    base["gid"] = base["gid"].astype(str)
    base["pid"] = base["pid"].astype(str)
    base["season"] = base["nfl_season"].astype(int)
    base["week"] = base["week"].astype(int)
    base["team"] = np.where(base["home"] == 1, base["home_team"], base["away_team"])
    base["opp"] = base["opponent"].astype(str)

    # ---- 1. TEAM OFFENSE PROE PRIOR (strictly shift(1) within season) ----
    toff = tg_off_in.sort_values(["team", "season", "week", "gid"]).reset_index(drop=True)
    go = toff.groupby(["team", "season"], sort=False)
    proe_s = go["tm_proe_sum"].transform(lambda s: s.shift(1).rolling(6, min_periods=1).sum()).fillna(0.0)
    proe_c = go["tm_proe_cnt"].transform(lambda s: s.shift(1).rolling(6, min_periods=1).sum()).fillna(0.0)
    toff["ta_nfl_team_proe_prior6"] = proe_s / (proe_c + 80.0)

    # ---- 2. OPPONENT DEFENSE TACTICAL SCHEME PRIORS (strictly shift(1) rolling 6g shrunk) ----
    tdef = tg_def_in.sort_values(["team", "season", "week", "gid"]).reset_index(drop=True)
    gd = tdef.groupby(["team", "season"], sort=False)
    def d_ratio(num_c, den_c, prior, k):
        ns = gd[num_c].transform(lambda s: s.shift(1).rolling(6, min_periods=1).sum()).fillna(0.0)
        ds = gd[den_c].transform(lambda s: s.shift(1).rolling(6, min_periods=1).sum()).fillna(0.0)
        return (ns + k * prior) / (ds + k)

    tdef["tb_nfl_opp_blitz_rate"] = d_ratio("def_blitzes", "def_dropbacks", 0.27, 40.0)
    tdef["tb_nfl_opp_pressure_rate"] = d_ratio("def_pressures", "def_dropbacks", 0.22, 40.0)
    tdef["tb_nfl_opp_sack_rate"] = d_ratio("def_sacks", "def_dropbacks", 0.068, 40.0)
    tdef["tb_nfl_opp_adot_allowed"] = d_ratio("def_ay_sum", "def_ay_cnt", 8.0, 40.0)
    tdef["tb_nfl_opp_deep_allowed_rate"] = d_ratio("def_deep_cnt", "def_ay_cnt", 0.18, 40.0)
    tdef["tb_nfl_opp_yac_allowed"] = d_ratio("def_yac_sum", "def_comp_cnt", 5.0, 30.0)
    tdef["tb_nfl_opp_stacked_box_rate"] = d_ratio("def_8box_cnt", "def_rushes", 0.20, 30.0)
    tdef["tb_nfl_opp_avg_box"] = d_ratio("def_box_sum", "def_box_n", 6.65, 30.0)

    opp_def_cols = [c for c in tdef.columns if c.startswith("tb_nfl_opp_")]

    # ---- 3. PLAYER-GAME RAW MERGED WITH TEAM DENOMINATORS & NGS (strictly shift(1) rolling 6g) ----
    pg = pg_in.merge(
        tg_off_in[["gid", "team", "tm_pass_trail7", "tm_pass_lead7", "tm_pass_neut",
                   "tm_rush_lead7", "tm_rush_trail7", "tm_rz_plays", "tm_gl_rushes",
                   "tm_pass_34", "tm_pass_blitz", "tm_pass_noblitz"]],
        on=["gid", "team"], how="left"
    )
    # Union with base (gid, pid) so players with 0 targets/carries in a game still get their prior history!
    all_keys = base[["gid", "pid", "season", "week", "team", "snap_pct"]].merge(
        pg, on=["gid", "pid", "season", "week", "team"], how="outer"
    )
    all_keys = all_keys.merge(ngs_rec, on=["season", "week", "pid"], how="left")
    all_keys = all_keys.merge(ngs_rsh, on=["season", "week", "pid"], how="left")
    for c in [col for col in pg.columns if col not in ("gid", "pid", "season", "week", "team")]:
        all_keys[c] = all_keys[c].fillna(0.0)
    all_keys["p_rz_touches"] = all_keys["p_tgt_rz"] + all_keys["p_car_rz"]

    all_keys = all_keys.sort_values(["pid", "season", "week", "gid"]).reset_index(drop=True)
    gp = all_keys.groupby(["pid", "season"], sort=False)
    all_keys["n_prior_p"] = gp.cumcount()

    def p_ratio(num_c, den_c, prior, k, n=6):
        ns = gp[num_c].transform(lambda s: s.shift(1).rolling(n, min_periods=1).sum()).fillna(0.0)
        ds = gp[den_c].transform(lambda s: s.shift(1).rolling(n, min_periods=1).sum()).fillna(0.0)
        return (ns + k * prior) / (ds + k)

    # Track A player situational role shares & snap volatility
    all_keys["ta_nfl_p_tgt_share_trail7"] = p_ratio("p_tgt_trail7", "tm_pass_trail7", 0.14, 15.0)
    all_keys["ta_nfl_p_tgt_share_lead7"] = p_ratio("p_tgt_lead7", "tm_pass_lead7", 0.14, 15.0)
    all_keys["ta_nfl_p_tgt_share_neutral"] = p_ratio("p_tgt_neut", "tm_pass_neut", 0.14, 15.0)
    all_keys["ta_nfl_p_carry_share_lead7"] = p_ratio("p_car_lead7", "tm_rush_lead7", 0.25, 10.0)
    all_keys["ta_nfl_p_carry_share_trail7"] = p_ratio("p_car_trail7", "tm_rush_trail7", 0.25, 10.0)
    all_keys["ta_nfl_p_rz_touch_share"] = p_ratio("p_rz_touches", "tm_rz_plays", 0.15, 10.0)
    all_keys["ta_nfl_p_gl_carry_share"] = p_ratio("p_car_gl", "tm_gl_rushes", 0.25, 6.0)
    all_keys["ta_nfl_p_3rd4th_tgt_share"] = p_ratio("p_tgt_34", "tm_pass_34", 0.14, 12.0)

    all_keys["ta_nfl_snap_std5"] = gp["snap_pct"].transform(lambda s: s.shift(1).rolling(5, min_periods=2).std()).fillna(0.12)
    snap_m5 = gp["snap_pct"].transform(lambda s: s.shift(1).rolling(5, min_periods=1).mean()).fillna(0.65)
    all_keys["ta_nfl_snap_cv5"] = all_keys["ta_nfl_snap_std5"] / np.maximum(snap_m5, 0.15)

    # Track B player target/rush tactical profile
    all_keys["tb_nfl_p_adot_prior"] = p_ratio("p_ay_sum", "p_ay_cnt", 8.5, 10.0)
    all_keys["tb_nfl_p_yac_per_rec_prior"] = p_ratio("p_yac_sum", "p_recs", 5.0, 8.0)
    all_keys["tb_nfl_p_short_tgt_share"] = p_ratio("p_short_tgts", "p_ay_cnt", 0.35, 10.0)
    all_keys["tb_nfl_p_deep_tgt_share"] = p_ratio("p_deep_tgts", "p_ay_cnt", 0.18, 10.0)
    all_keys["tb_nfl_p_contested_rate"] = p_ratio("p_contested", "p_tgts", 0.16, 10.0)
    sh_bl = p_ratio("p_tgt_blitz", "tm_pass_blitz", 0.14, 10.0)
    sh_nb = p_ratio("p_tgt_noblitz", "tm_pass_noblitz", 0.14, 15.0)
    all_keys["tb_nfl_p_tgt_share_vs_blitz"] = sh_bl - sh_nb

    # NGS strictly prior (shift(1) rolling 6g mean, shrunk to neutral)
    for col, out_c, prior in [
        ("ngs_sep", "tb_nfl_p_ngs_sep_prior", 2.9),
        ("ngs_cush", "tb_nfl_p_ngs_cush_prior", 6.1),
        ("ngs_8box", "tb_nfl_p_ngs_8box_prior", 20.0),
        ("ngs_ryoe", "tb_nfl_p_ngs_ryoe_prior", 0.0),
    ]:
        s_sum = gp[col].transform(lambda s: s.shift(1).rolling(6, min_periods=1).sum()).fillna(0.0)
        s_cnt = gp[col].transform(lambda s: s.shift(1).rolling(6, min_periods=1).count()).fillna(0.0)
        all_keys[out_c] = (s_sum + 2.0 * prior) / (s_cnt + 2.0)

    # ---- 4. JOIN BACK TO BASE (gid, pid) & COMPUTE INTERACTIONS ----
    p_feat_cols = [c for c in all_keys.columns if c.startswith("ta_nfl_") or c.startswith("tb_nfl_")]
    X = base.merge(all_keys[["gid", "pid", "n_prior_p"] + p_feat_cols].drop_duplicates(["gid", "pid"]), on=["gid", "pid"], how="left")
    X = X.merge(toff[["gid", "team", "ta_nfl_team_proe_prior6"]].drop_duplicates(["gid", "team"]), on=["gid", "team"], how="left")
    X = X.merge(tdef[["gid", "team"] + opp_def_cols].rename(columns={"team": "opp"}).drop_duplicates(["gid", "opp"]), on=["gid", "opp"], how="left")

    X["ta_nfl_team_spread"] = X["team_spread"].fillna(0.0)
    X["ta_nfl_abs_spread"] = X["abs_spread"].fillna(X["ta_nfl_team_spread"].abs())
    X["ta_nfl_total_line"] = X["total_line"].fillna(44.0)
    X["ta_nfl_team_proe_prior6"] = X["ta_nfl_team_proe_prior6"].fillna(0.0)
    for c, v in [
        ("tb_nfl_opp_blitz_rate", 0.27), ("tb_nfl_opp_pressure_rate", 0.22),
        ("tb_nfl_opp_sack_rate", 0.068), ("tb_nfl_opp_adot_allowed", 8.0),
        ("tb_nfl_opp_deep_allowed_rate", 0.18), ("tb_nfl_opp_yac_allowed", 5.0),
        ("tb_nfl_opp_stacked_box_rate", 0.20), ("tb_nfl_opp_avg_box", 6.65),
    ]:
        X[c] = X[c].fillna(v)

    # Track A spread x script interactions
    X["ta_nfl_ix_dog_x_trail_tgt"] = np.maximum(0.0, X["ta_nfl_team_spread"]) * (X["ta_nfl_p_tgt_share_trail7"] - X["ta_nfl_p_tgt_share_neutral"])
    X["ta_nfl_ix_fav_x_lead_carry"] = np.maximum(0.0, -X["ta_nfl_team_spread"]) * (X["ta_nfl_p_carry_share_lead7"] - X["ta_nfl_p_carry_share_trail7"])
    X["ta_nfl_ix_spread_x_proe"] = X["ta_nfl_team_spread"] * X["ta_nfl_team_proe_prior6"]
    X["ta_nfl_ix_total_x_rz_share"] = (X["ta_nfl_total_line"] - 44.0) * X["ta_nfl_p_rz_touch_share"]

    # Track B tactical coverage/blitz/box interactions
    X["tb_nfl_ix_low_adot_x_blitz"] = X["tb_nfl_p_short_tgt_share"] * (X["tb_nfl_opp_blitz_rate"] - 0.27)
    X["tb_nfl_ix_adot_x_blitz"] = (X["tb_nfl_p_adot_prior"] - 8.5) * (X["tb_nfl_opp_blitz_rate"] - 0.27)
    X["tb_nfl_ix_deep_x_deep_allowed"] = X["tb_nfl_p_deep_tgt_share"] * (X["tb_nfl_opp_deep_allowed_rate"] - 0.18)
    X["tb_nfl_ix_adot_x_adot_allowed"] = (X["tb_nfl_p_adot_prior"] - 8.5) * (X["tb_nfl_opp_adot_allowed"] - 8.0)
    X["tb_nfl_ix_yac_x_yac_allowed"] = (X["tb_nfl_p_yac_per_rec_prior"] - 5.0) * (X["tb_nfl_opp_yac_allowed"] - 5.0)
    X["tb_nfl_ix_blitz_tgt_x_opp_blitz"] = X["tb_nfl_p_tgt_share_vs_blitz"] * (X["tb_nfl_opp_blitz_rate"] - 0.27)
    X["tb_nfl_ix_rush_x_stacked_box"] = X["tb_nfl_p_ngs_ryoe_prior"] * (X["tb_nfl_opp_stacked_box_rate"] - 0.20)

    ta_cols = sorted([c for c in X.columns if c.startswith("ta_nfl_")])
    tb_cols = sorted([c for c in X.columns if c.startswith("tb_nfl_")])
    keep = ["gid", "pid", "season", "week", "date", "team", "opp", "n_prior_p"] + ta_cols + tb_cols
    return X[keep], ta_cols, tb_cols

def run_causality_mutation_test(contracts, pg, tg_off, tg_def, ngs_rec, ngs_rsh, out_df, feat_cols):
    max_s = int(out_df["season"].max())
    max_w = int(out_df.loc[out_df["season"] == max_s, "week"].max())
    max_gids = set(out_df.loc[(out_df["season"] == max_s) & (out_df["week"] == max_w), "gid"])

    c_m = contracts.copy()
    c_m.loc[c_m["gid"].astype(str).isin(max_gids), "snap_pct"] = 999.0
    pg_m = pg.copy()
    pg_m.loc[pg_m["gid"].isin(max_gids), ["p_tgts", "p_ay_sum", "p_yac_sum", "p_carries", "p_tgt_trail7", "p_car_lead7"]] = 999.0
    to_m = tg_off.copy()
    to_m.loc[to_m["gid"].isin(max_gids), ["tm_proe_sum", "tm_pass_trail7"]] = 999.0
    td_m = tg_def.copy()
    td_m.loc[td_m["gid"].isin(max_gids), ["def_blitzes", "def_ay_sum", "def_8box_cnt"]] = 999.0
    nr_m = ngs_rec.copy()
    nr_m.loc[(nr_m["season"] == max_s) & (nr_m["week"] == max_w), ["ngs_sep", "ngs_cush"]] = 999.0
    nru_m = ngs_rsh.copy()
    nru_m.loc[(nru_m["season"] == max_s) & (nru_m["week"] == max_w), ["ngs_8box", "ngs_ryoe"]] = 999.0

    out_m, _, _ = build_features(c_m, pg_m, to_m, td_m, nr_m, nru_m)
    a = out_df[out_df["gid"].isin(max_gids)].sort_values(["gid", "pid"])[feat_cols].reset_index(drop=True)
    b = out_m[out_m["gid"].isin(max_gids)].sort_values(["gid", "pid"])[feat_cols].reset_index(drop=True)
    max_diff = float(np.nanmax(np.abs(a.values - b.values)))
    assert max_diff < 1e-12, f"NFL CAUSALITY MUTATION FAILED: max_diff={max_diff}"
    return {"season": max_s, "week": max_w, "n_mutated_gids": len(max_gids), "mutation_test_max_diff": max_diff}

def main():
    contracts = pd.read_parquet(f"{BASE}/research/freebuff_runs/fs_nfl_contracts_features.parquet", columns=[
        "gid", "pid", "nfl_season", "week", "date", "home_team", "away_team", "opponent",
        "home", "team_spread", "abs_spread", "total_line", "snap_pct"
    ])
    pg, tg_off, tg_def = load_pbp_ftn_agg()
    ngs_rec, ngs_rsh = load_ngs()

    out_df, ta_cols, tb_cols = build_features(contracts, pg, tg_off, tg_def, ngs_rec, ngs_rsh)
    leak = run_causality_mutation_test(contracts, pg, tg_off, tg_def, ngs_rec, ngs_rsh, out_df, ta_cols + tb_cols)

    out_path = os.path.join(OUT_DIR, "nfl_tactical_features.parquet")
    out_df.to_parquet(out_path, index=False)
    null_max = float(out_df[ta_cols + tb_cols].isna().mean().max())
    print(f"NFL tactical features built: shape={out_df.shape}, ta={len(ta_cols)}, tb={len(tb_cols)}, max_null_rate={null_max:.6f}")
    print("Mutation test:", leak)
    del contracts, pg, tg_off, tg_def, ngs_rec, ngs_rsh, out_df
    gc.collect()

if __name__ == "__main__":
    main()
