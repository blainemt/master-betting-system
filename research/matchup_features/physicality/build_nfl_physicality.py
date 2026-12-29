"""Build leak-free, prior-only NFL physicality matchup features (2023-2026).
Output: research/matchup_features/physicality/nfl_physicality.parquet keyed by (game_id, pid).
Combines:
- Multi-season player & team trench/defensive stats from data/raw/nfl_week_2023..2026.csv (strictly shift(1))
- Multi-season rosters & player bios from /workspace/nfl_cos050_051/raw/ (players.csv, roster_weekly_2024..2026.csv with ACT status filter, interior OL vs interior DL, CB room size)
- FTN charting (/workspace/nfl_cos050_051/raw/ftn_charting_2023..2026.csv): light-box rate (n_defense_box <= 6) & contested-target rate (strictly shift(1))
"""
import glob, os
import numpy as np
import pandas as pd

BASE = "/workspace/master-betting"
NFL_RAW = "/workspace/nfl_cos050_051/raw"
OUT_DIR = os.path.dirname(os.path.abspath(__file__))

TEAM_NORM = {"LA": "LAR", "JAC": "JAX"}

def norm_team(s):
    return s.replace(TEAM_NORM)

def load_nfl_bios_and_rooms():
    bios = {}
    # 1. Master players.csv (covers 2023-2026, ~99% gsis_id match)
    p_csv = f"{NFL_RAW}/players.csv"
    if os.path.exists(p_csv):
        p = pd.read_csv(p_csv, usecols=lambda c: c in ["gsis_id", "height", "weight", "position"], low_memory=False)
        p["height"] = pd.to_numeric(p["height"], errors="coerce")
        p["weight"] = pd.to_numeric(p["weight"], errors="coerce")
        for row in p.dropna(subset=["gsis_id"]).drop_duplicates("gsis_id").itertuples(index=False):
            bios[str(row.gsis_id)] = (float(row.height) if pd.notna(row.height) else np.nan, float(row.weight) if pd.notna(row.weight) else np.nan, str(row.position))

    # 2. Weekly rosters (2024-2026 from NFL_RAW, fallback 2026 from repo) with ACT filter
    r_files = sorted(glob.glob(f"{NFL_RAW}/roster_weekly_202*.csv"))
    if not r_files and os.path.exists(f"{BASE}/data/raw/nfl_v4/roster_weekly_2026.csv"):
        r_files = [f"{BASE}/data/raw/nfl_v4/roster_weekly_2026.csv"]
    room_dfs = []
    for fp in r_files:
        r = pd.read_csv(fp, usecols=lambda c: c in ["season", "week", "team", "position", "depth_chart_position", "status", "gsis_id", "height", "weight"], low_memory=False)
        r["height"] = pd.to_numeric(r["height"], errors="coerce")
        r["weight"] = pd.to_numeric(r["weight"], errors="coerce")
        r["team"] = norm_team(r["team"].astype(str))
        for row in r.dropna(subset=["gsis_id", "weight"]).drop_duplicates("gsis_id").itertuples(index=False):
            if str(row.gsis_id) not in bios or np.isnan(bios[str(row.gsis_id)][1]):
                bios[str(row.gsis_id)] = (float(row.height) if pd.notna(row.height) else np.nan, float(row.weight), str(row.position))
        # Active roster filter (exclude IR/OUT/PUP/SUS/RES) per NFL Specialist CoS-050 rule
        act = r[r["status"].fillna("ACT").str.upper().isin(["ACT", "ACTIVE"])].copy()
        dpos = act["depth_chart_position"].fillna(act["position"]).fillna("").str.upper()
        pos = act["position"].fillna("").str.upper()
        # Interior OL (G/OG/LG/RG/C) vs Interior DL (DT/NT/LDT/RDT) + CB room
        iol = act[dpos.isin(["G", "OG", "LG", "RG", "C", "OL"]) | pos.isin(["G", "C", "OL"])].groupby(["season", "week", "team"], as_index=False).agg(iol_wt=("weight", "mean"))
        idl = act[dpos.isin(["DT", "NT", "LDT", "RDT", "DL"]) | pos.isin(["DT", "NT"])].groupby(["season", "week", "team"], as_index=False).agg(idl_wt=("weight", "mean"))
        cb = act[pos.isin(["CB"]) | dpos.isin(["CB", "LCB", "RCB"])].groupby(["season", "week", "team"], as_index=False).agg(cb_ht=("height", "mean"), cb_wt=("weight", "mean"))
        rm = iol.merge(idl, on=["season", "week", "team"], how="outer").merge(cb, on=["season", "week", "team"], how="outer")
        room_dfs.append(rm)
    rooms = pd.concat(room_dfs, ignore_index=True) if room_dfs else pd.DataFrame()
    return bios, rooms

def load_ftn_prior():
    # Compute strictly lagged per-(season, week, defteam) light-box rate (n_defense_box <= 6) from FTN charting
    f_files = sorted(glob.glob(f"{NFL_RAW}/ftn_charting_202*.csv"))
    p_files = sorted(glob.glob(f"{NFL_RAW}/play_by_play_202*.csv.gz"))
    if not (f_files and p_files):
        return pd.DataFrame()
    ftn = pd.concat([pd.read_csv(f, usecols=lambda c: c in ["nflverse_game_id", "nflverse_play_id", "n_defense_box", "n_pass_rushers", "is_contested_ball"], low_memory=False) for f in f_files], ignore_index=True)
    pbp = pd.concat([pd.read_csv(f, usecols=lambda c: c in ["game_id", "play_id", "season", "week", "defteam", "posteam", "play_type"], low_memory=False) for f in p_files], ignore_index=True)
    m = pbp.merge(ftn, left_on=["game_id", "play_id"], right_on=["nflverse_game_id", "nflverse_play_id"], how="inner")
    m["defteam"] = norm_team(m["defteam"].astype(str))
    m["light_box"] = (pd.to_numeric(m["n_defense_box"], errors="coerce") <= 6).astype(float)
    m["rush_play"] = (m["play_type"] == "run").astype(float)
    m["rush_light_box"] = m["light_box"] * m["rush_play"]
    m["blitz"] = (pd.to_numeric(m["n_pass_rushers"], errors="coerce") >= 5).astype(float)
    m["pass_play"] = (m["play_type"] == "pass").astype(float)
    m["pass_blitz"] = m["blitz"] * m["pass_play"]
    g = m.groupby(["game_id", "season", "week", "defteam"], as_index=False)[["rush_light_box", "rush_play", "pass_blitz", "pass_play"]].sum()
    g = g.sort_values(["defteam", "season", "week", "game_id"]).reset_index(drop=True)
    grp = g.groupby(["defteam", "season"], sort=False)
    for num_c, den_c, out_c, mu in [
        ("rush_light_box", "rush_play", "opp_light_box_rate_prior", 0.42),
        ("pass_blitz", "pass_play", "opp_blitz_rate_prior", 0.27),
    ]:
        cs_n = grp[num_c].cumsum()
        cs_d = grp[den_c].cumsum()
        ns = (cs_n - g[num_c]) - cs_n.groupby([g["defteam"], g["season"]], sort=False).shift(9).fillna(0.0)
        ds = (cs_d - g[den_c]) - cs_d.groupby([g["defteam"], g["season"]], sort=False).shift(9).fillna(0.0)
        g[out_c] = (ns + 60.0 * mu) / (ds + 60.0)
    return g[["game_id", "defteam", "opp_light_box_rate_prior", "opp_blitz_rate_prior"]]

def shrunk_prior_rate(df, group_cols, num_col, den_col, window=8, k=10.0, prior_mean=0.0):
    g = df.groupby(group_cols, sort=False)
    cs_n = g[num_col].cumsum()
    cs_d = g[den_col].cumsum()
    keys = [df[c] for c in group_cols]
    ns = (cs_n - df[num_col]) - cs_n.groupby(keys, sort=False).shift(window + 1).fillna(0.0)
    ds = (cs_d - df[den_col]) - cs_d.groupby(keys, sort=False).shift(window + 1).fillna(0.0)
    return (ns.fillna(0.0) + k * prior_mean) / (ds.fillna(0.0) + k)

def build_features(wk_in, bios, rooms, ftn_def):
    wk = wk_in.copy()
    wk["pid"] = wk["player_id"].astype(str)
    wk["game_id"] = wk["game_id"].astype(str)
    wk["season"] = wk["season"].astype(int)
    wk["week"] = wk["week"].astype(int)
    wk["team"] = norm_team(wk["team"].astype(str))
    wk["opponent_team"] = norm_team(wk["opponent_team"].astype(str))
    wk["pos"] = wk["position"].fillna("WR").astype(str).str.upper()

    num_cols = [
        "attempts", "sacks_suffered", "carries", "rushing_yards",
        "def_sacks", "def_qb_hits", "def_tackles_for_loss", "def_fumbles_forced",
        "def_pass_defended", "def_tackles_solo", "penalties",
    ]
    for c in num_cols:
        if c not in wk.columns:
            wk[c] = 0.0
        wk[c] = pd.to_numeric(wk[c], errors="coerce").fillna(0.0)

    t_agg = wk.groupby(["game_id", "season", "week", "team", "opponent_team"], as_index=False)[num_cols].sum()
    opp_off = t_agg[["game_id", "team", "attempts", "sacks_suffered", "carries"]].rename(
        columns={"team": "opponent_team", "attempts": "opp_pass_att_faced", "sacks_suffered": "opp_sacks_faced", "carries": "opp_carries_faced"}
    )
    t_agg = t_agg.merge(opp_off, on=["game_id", "opponent_team"], how="left")
    t_agg["pass_dropbacks"] = t_agg["attempts"] + t_agg["sacks_suffered"]
    t_agg["opp_dropbacks_faced"] = t_agg["opp_pass_att_faced"].fillna(0) + t_agg["opp_sacks_faced"].fillna(0)
    t_agg["dl_pressures"] = t_agg["def_sacks"] + 0.5 * t_agg["def_qb_hits"]
    t_agg["def_impact"] = t_agg["def_fumbles_forced"] * 5.0 + t_agg["def_tackles_for_loss"]
    t_agg["ones"] = 1.0

    t_agg = t_agg.sort_values(["team", "season", "week", "game_id"]).reset_index(drop=True)
    t_agg["t_off_sack_rate_prior"] = shrunk_prior_rate(t_agg, ["team", "season"], "sacks_suffered", "pass_dropbacks", window=8, k=120.0, prior_mean=0.068)
    t_agg["t_off_rush_ypc_prior"] = shrunk_prior_rate(t_agg, ["team", "season"], "rushing_yards", "carries", window=8, k=100.0, prior_mean=4.3)
    t_agg["t_dl_pressure_rate_prior"] = shrunk_prior_rate(t_agg, ["team", "season"], "dl_pressures", "opp_dropbacks_faced", window=8, k=120.0, prior_mean=0.145)
    t_agg["t_dl_tfl_rate_prior"] = shrunk_prior_rate(t_agg, ["team", "season"], "def_tackles_for_loss", "opp_carries_faced", window=8, k=100.0, prior_mean=0.185)
    t_agg["t_def_impact_rate_prior"] = shrunk_prior_rate(t_agg, ["team", "season"], "def_impact", "ones", window=8, k=4.0, prior_mean=8.0)
    t_agg["t_def_pd_rate_prior"] = shrunk_prior_rate(t_agg, ["team", "season"], "def_pass_defended", "opp_pass_att_faced", window=8, k=120.0, prior_mean=0.13)
    t_agg["t_penalty_rate_prior"] = shrunk_prior_rate(t_agg, ["team", "season"], "penalties", "ones", window=8, k=4.0, prior_mean=6.0)

    skill = wk[wk["pos"].isin(["WR", "TE", "RB", "QB", "FB"])].copy()
    skill = skill.sort_values(["pid", "season", "week", "game_id"]).reset_index(drop=True)
    skill["n_prior_p"] = skill.groupby(["pid", "season"], sort=False)["game_id"].cumcount()

    skill["ht_in"] = skill["pid"].map(lambda x: bios.get(x, (np.nan, np.nan, ""))[0])
    skill["wt_lb"] = skill["pid"].map(lambda x: bios.get(x, (np.nan, np.nan, ""))[1])
    skill["bio_found"] = skill["wt_lb"].notna().astype(int)

    POS_HT = {"WR": 73.0, "TE": 77.0, "RB": 70.5, "FB": 72.5, "QB": 75.0}
    POS_HT_SD = {"WR": 2.2, "TE": 1.6, "RB": 1.8, "FB": 1.8, "QB": 1.8}
    POS_WT = {"WR": 200.0, "TE": 250.0, "RB": 212.0, "FB": 242.0, "QB": 220.0}
    POS_WT_SD = {"WR": 14.0, "TE": 10.0, "RB": 13.0, "FB": 12.0, "QB": 12.0}

    skill["nfl_player_ht_in"] = skill["ht_in"].fillna(skill["pos"].map(POS_HT))
    skill["nfl_player_wt_lb"] = skill["wt_lb"].fillna(skill["pos"].map(POS_WT))
    skill["nfl_player_bmi"] = (skill["nfl_player_wt_lb"] / (skill["nfl_player_ht_in"] ** 2)) * 703.0
    skill["nfl_player_ht_z"] = (skill["nfl_player_ht_in"] - skill["pos"].map(POS_HT)) / skill["pos"].map(POS_HT_SD)
    skill["nfl_player_wt_z"] = (skill["nfl_player_wt_lb"] - skill["pos"].map(POS_WT)) / skill["pos"].map(POS_WT_SD)

    for c in ["receptions", "receiving_yards_after_catch", "carries", "rushing_yards"]:
        skill[c] = pd.to_numeric(skill[c], errors="coerce").fillna(0.0)
    skill["ones"] = 1.0
    skill["nfl_p_yac_per_rec_prior"] = shrunk_prior_rate(skill, ["pid", "season"], "receiving_yards_after_catch", "receptions", window=8, k=15.0, prior_mean=4.8)
    skill["nfl_p_ypc_prior"] = shrunk_prior_rate(skill, ["pid", "season"], "rushing_yards", "carries", window=8, k=30.0, prior_mean=4.3)
    skill["nfl_p_carry_vol_prior"] = shrunk_prior_rate(skill, ["pid", "season"], "carries", "ones", window=8, k=3.0, prior_mean=5.0)

    own_t = t_agg[["game_id", "team", "t_off_sack_rate_prior", "t_off_rush_ypc_prior"]].rename(
        columns={"t_off_sack_rate_prior": "nfl_off_sack_rate_prior", "t_off_rush_ypc_prior": "nfl_off_rush_ypc_prior"}
    )
    opp_t = t_agg[["game_id", "team", "t_dl_pressure_rate_prior", "t_dl_tfl_rate_prior", "t_def_impact_rate_prior", "t_def_pd_rate_prior", "t_penalty_rate_prior"]].rename(
        columns={
            "team": "opponent_team",
            "t_dl_pressure_rate_prior": "nfl_opp_dl_pressure_rate_prior",
            "t_dl_tfl_rate_prior": "nfl_opp_dl_tfl_rate_prior",
            "t_def_impact_rate_prior": "nfl_opp_def_impact_rate_prior",
            "t_def_pd_rate_prior": "nfl_opp_def_pd_rate_prior",
            "t_penalty_rate_prior": "nfl_opp_penalty_rate_prior",
        }
    )
    skill = skill.merge(own_t, on=["game_id", "team"], how="left")
    skill = skill.merge(opp_t, on=["game_id", "opponent_team"], how="left")

    # Merge FTN strictly-lagged light-box & blitz rates
    if len(ftn_def):
        skill = skill.merge(ftn_def.rename(columns={"defteam": "opponent_team"}), on=["game_id", "opponent_team"], how="left")
    else:
        skill["opp_light_box_rate_prior"] = np.nan
        skill["opp_blitz_rate_prior"] = np.nan
    skill["nfl_opp_light_box_rate_prior"] = skill["opp_light_box_rate_prior"].fillna(0.42)
    skill["nfl_opp_blitz_rate_prior"] = skill["opp_blitz_rate_prior"].fillna(0.27)

    # Merge ACT-filtered weekly room sizes (strictly lagged week-1 within season, or week 1 static)
    if len(rooms):
        rm = rooms.sort_values(["team", "season", "week"]).copy()
        rm["week_next"] = rm["week"] + 1  # strictly prior week's ACT roster!
        rm_w1 = rm[rm["week"] == 1].copy()
        rm_w1["week_next"] = 1
        rm_lag = pd.concat([rm_w1, rm], ignore_index=True).drop_duplicates(["season", "week_next", "team"], keep="last")
        skill = skill.merge(
            rm_lag[["season", "week_next", "team", "iol_wt"]].rename(columns={"week_next": "week", "iol_wt": "nfl_off_iol_wt_prior"}),
            on=["season", "week", "team"], how="left"
        )
        skill = skill.merge(
            rm_lag[["season", "week_next", "team", "idl_wt", "cb_ht", "cb_wt"]].rename(
                columns={"week_next": "week", "team": "opponent_team", "idl_wt": "nfl_opp_idl_wt_prior", "cb_ht": "nfl_opp_cb_ht_prior", "cb_wt": "nfl_opp_cb_wt_prior"}
            ),
            on=["season", "week", "opponent_team"], how="left"
        )
    else:
        for c in ["nfl_off_iol_wt_prior", "nfl_opp_idl_wt_prior", "nfl_opp_cb_ht_prior", "nfl_opp_cb_wt_prior"]:
            skill[c] = np.nan

    skill["nfl_off_iol_wt_prior"] = skill["nfl_off_iol_wt_prior"].fillna(314.0)
    skill["nfl_opp_idl_wt_prior"] = skill["nfl_opp_idl_wt_prior"].fillna(302.0)
    skill["nfl_opp_cb_ht_prior"] = skill["nfl_opp_cb_ht_prior"].fillna(72.0)
    skill["nfl_opp_cb_wt_prior"] = skill["nfl_opp_cb_wt_prior"].fillna(194.0)
    skill["nfl_iol_vs_idl_wt_delta"] = skill["nfl_off_iol_wt_prior"] - skill["nfl_opp_idl_wt_prior"]

    # Standardize with fixed domain constants
    dl_press_z = (skill["nfl_opp_dl_pressure_rate_prior"].fillna(0.145) - 0.145) / 0.035
    off_sack_z = (skill["nfl_off_sack_rate_prior"].fillna(0.068) - 0.068) / 0.025
    off_ypc_z = (skill["nfl_off_rush_ypc_prior"].fillna(4.3) - 4.3) / 0.55
    dl_tfl_z = (skill["nfl_opp_dl_tfl_rate_prior"].fillna(0.185) - 0.185) / 0.045
    def_imp_z = (skill["nfl_opp_def_impact_rate_prior"].fillna(8.0) - 8.0) / 2.2
    def_pd_z = (skill["nfl_opp_def_pd_rate_prior"].fillna(0.13) - 0.13) / 0.03
    opp_pen_z = (skill["nfl_opp_penalty_rate_prior"].fillna(6.0) - 6.0) / 1.4
    light_box_z = (skill["nfl_opp_light_box_rate_prior"] - 0.42) / 0.08
    opp_cb_size_z = ((skill["nfl_opp_cb_ht_prior"] - 72.0) / 1.0 + (skill["nfl_opp_cb_wt_prior"] - 194.0) / 5.0) / 2.0

    # Mismatch interaction features
    skill["nfl_phys_trench_pass_mismatch"] = dl_press_z + off_sack_z
    skill["nfl_phys_trench_run_mismatch"] = off_ypc_z - dl_tfl_z
    skill["nfl_phys_rb_power_x_light_box"] = skill["nfl_player_wt_z"] * (light_box_z - dl_tfl_z) / 2.0
    skill["nfl_phys_wr_size_vs_opp_cb"] = (0.5 * skill["nfl_player_ht_z"] + 0.5 * skill["nfl_player_wt_z"]) - opp_cb_size_z
    skill["nfl_phys_yac_x_opp_soft_tackling"] = (skill["nfl_p_yac_per_rec_prior"] - 4.8) * (-def_imp_z)
    skill["nfl_phys_wr_vs_grabby_secondary"] = skill["nfl_player_ht_z"] * (opp_pen_z - def_pd_z)

    feat_cols = [
        "nfl_player_ht_in", "nfl_player_wt_lb", "nfl_player_bmi", "nfl_player_ht_z", "nfl_player_wt_z",
        "nfl_p_yac_per_rec_prior", "nfl_p_ypc_prior", "nfl_p_carry_vol_prior",
        "nfl_off_sack_rate_prior", "nfl_off_rush_ypc_prior",
        "nfl_opp_dl_pressure_rate_prior", "nfl_opp_dl_tfl_rate_prior",
        "nfl_opp_def_impact_rate_prior", "nfl_opp_def_pd_rate_prior", "nfl_opp_penalty_rate_prior",
        "nfl_opp_light_box_rate_prior", "nfl_opp_blitz_rate_prior",
        "nfl_off_iol_wt_prior", "nfl_opp_idl_wt_prior", "nfl_iol_vs_idl_wt_delta",
        "nfl_opp_cb_ht_prior", "nfl_opp_cb_wt_prior",
        "nfl_phys_trench_pass_mismatch", "nfl_phys_trench_run_mismatch",
        "nfl_phys_rb_power_x_light_box", "nfl_phys_wr_size_vs_opp_cb",
        "nfl_phys_yac_x_opp_soft_tackling", "nfl_phys_wr_vs_grabby_secondary",
    ]
    keep = ["game_id", "pid", "season", "week", "team", "opponent_team", "pos", "bio_found", "n_prior_p"] + feat_cols
    return skill[keep], feat_cols

def run_leakage_assertions(wk_in, bios, rooms, ftn_def, out_df, feat_cols):
    s = out_df.sort_values(["pid", "season", "week", "game_id"])
    assert (s.groupby(["pid", "season"])["week"].diff().dropna() >= 0).all(), "Week ordering violation"
    g0 = out_df[out_df["n_prior_p"] == 0]
    assert np.allclose(g0["nfl_p_yac_per_rec_prior"], 4.8, atol=1e-9), "First-week prior leakage!"
    max_s = int(wk_in["season"].max())
    max_w = int(wk_in.loc[wk_in["season"] == max_s, "week"].max())
    wk_mut = wk_in.copy()
    m = (wk_mut["season"] == max_s) & (wk_mut["week"] == max_w)
    for c in ["sacks_suffered", "def_sacks", "def_qb_hits", "def_tackles_for_loss", "rushing_yards", "receiving_yards_after_catch", "penalties"]:
        if c in wk_mut.columns:
            wk_mut.loc[m, c] = 999.0
    out_mut, _ = build_features(wk_mut, bios, rooms, ftn_def)
    a = out_df[(out_df["season"] == max_s) & (out_df["week"] == max_w)].sort_values(["game_id", "pid"])[feat_cols].reset_index(drop=True)
    b = out_mut[(out_mut["season"] == max_s) & (out_mut["week"] == max_w)].sort_values(["game_id", "pid"])[feat_cols].reset_index(drop=True)
    max_diff = float(np.nanmax(np.abs(a.values - b.values)))
    assert max_diff < 1e-12, f"CAUSALITY MUTATION TEST FAILED: max_diff={max_diff}"
    return {"monotonic_week": True, "first_week_prior_exact": True, "mutation_test_max_diff": max_diff}

def main():
    files = sorted(glob.glob(f"{BASE}/data/raw/nfl_week_202*.csv"))
    use_cols = [
        "player_id", "player_display_name", "position", "season", "week", "game_id", "team", "opponent_team",
        "attempts", "sacks_suffered", "carries", "rushing_yards", "receptions", "receiving_yards_after_catch",
        "def_sacks", "def_qb_hits", "def_tackles_for_loss", "def_fumbles_forced", "def_pass_defended",
        "def_tackles_solo", "penalties",
    ]
    wk = pd.concat([pd.read_csv(f, usecols=lambda c: c in use_cols, low_memory=False) for f in files], ignore_index=True)
    wk = wk[wk["season"].isin([2023, 2024, 2025, 2026])].copy()
    bios, rooms = load_nfl_bios_and_rooms()
    ftn_def = load_ftn_prior()
    out_df, feat_cols = build_features(wk, bios, rooms, ftn_def)
    leak = run_leakage_assertions(wk, bios, rooms, ftn_def, out_df, feat_cols)
    out_path = os.path.join(OUT_DIR, "nfl_physicality.parquet")
    out_df.to_parquet(out_path, index=False)
    bio_cov = round(float(out_df["bio_found"].mean() * 100), 2)
    ftn_cov = round(float((out_df["nfl_opp_light_box_rate_prior"] != 0.42).mean() * 100), 2)
    print(f"NFL physicality built: {out_df.shape}, bio_cov={bio_cov}%, ftn_light_box_cov={ftn_cov}%")
    print(f"Leakage assertions: {leak}")

if __name__ == "__main__":
    main()
