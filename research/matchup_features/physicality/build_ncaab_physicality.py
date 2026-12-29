"""Build leak-free, prior-only NCAAB physicality matchup features (2023-2027).
Output: research/matchup_features/physicality/ncaab_physicality.parquet keyed by game_id.
Combines:
- Multi-season team box scores (data/cbb/team_box_2023..2027.parquet): points_in_paint, fouls, FTA/FGA, OREB/DREB, blocks
- Multi-season rosters & player box scores (data/cbb/rosters_2025..2027.parquet, player_box_2023..2027.parquet): minutes-weighted frontcourt & team height/weight
All rolling/prior stats strictly use shift(1) within (team_id, season) ordered by (game_date, game_id).
"""
import glob, os
import numpy as np
import pandas as pd

BASE = "/workspace/master-betting"
OUT_DIR = os.path.dirname(os.path.abspath(__file__))

def shrunk_prior_rate(df, group_cols, num_col, den_col, window=12, k=6.0, prior_mean=0.0):
    # Fully vectorized strictly prior-only rolling sum: shift(1) then rolling(window)
    # Using cumsum - cumsum.shift(window) per group is O(N) with zero Python lambdas
    g = df.groupby(group_cols, sort=False)
    c_num = g[num_col].cumsum() - df[num_col]  # strictly prior cumulative sum
    c_den = g[den_col].cumsum() - df[den_col]
    ns = c_num - g[num_col].cumsum().shift(window).where(g.cumcount() >= window, 0.0)
    ds = c_den - g[den_col].cumsum().shift(window).where(g.cumcount() >= window, 0.0)
    # Recompute exact shifted cumsum inside group cleanly
    cs_num = g[num_col].cumsum()
    cs_den = g[den_col].cumsum()
    ns = (cs_num - df[num_col]) - cs_num.groupby([df[c] for c in group_cols], sort=False).shift(window + 1).fillna(0.0)
    ds = (cs_den - df[den_col]) - cs_den.groupby([df[c] for c in group_cols], sort=False).shift(window + 1).fillna(0.0)
    return (ns.fillna(0.0) + k * prior_mean) / (ds.fillna(0.0) + k)

def compute_game_sizes(pb_in, ros_in):
    if not (len(ros_in) and len(pb_in)):
        return pd.DataFrame(columns=["game_id", "team_id", "g_team_ht", "g_team_wt", "g_fc_ht", "g_fc_wt"])
    r = ros_in[["season", "team_id", "athlete_id", "height", "weight", "position_abbreviation"]].copy()
    r["team_id"] = pd.to_numeric(r["team_id"], errors="coerce").astype("Int64").astype(str)
    r["athlete_id"] = pd.to_numeric(r["athlete_id"], errors="coerce").astype("Int64").astype(str)
    # Parse height like "6' 8\"" and weight like "215 lbs"
    ht_ext = r["height"].astype(str).str.extract(r"(\d+)'\s*(\d+)")
    r["height"] = pd.to_numeric(ht_ext[0], errors="coerce") * 12.0 + pd.to_numeric(ht_ext[1], errors="coerce")
    r["weight"] = pd.to_numeric(r["weight"].astype(str).str.extract(r"(\d+)")[0], errors="coerce")
    r = r[r["athlete_id"] != "<NA>"].drop_duplicates(["season", "team_id", "athlete_id"])
    pb = pb_in[["game_id", "season", "team_id", "athlete_id", "minutes"]].copy()
    pb["game_id"] = pb["game_id"].astype(str)
    pb["team_id"] = pd.to_numeric(pb["team_id"], errors="coerce").astype("Int64").astype(str)
    pb["athlete_id"] = pd.to_numeric(pb["athlete_id"], errors="coerce").astype("Int64").astype(str)
    pb["minutes"] = pd.to_numeric(pb["minutes"], errors="coerce").fillna(0.0)
    pb = pb[pb["minutes"] > 0].merge(r, on=["season", "team_id", "athlete_id"], how="left")
    pb["is_fc"] = (pb["position_abbreviation"].fillna("").str.upper().str.contains("F|C") | (pb["height"].fillna(0) >= 79.0)).astype(float)
    pb["has_ht"] = pb["height"].notna().astype(float)
    pb["has_wt"] = pb["weight"].notna().astype(float)
    pb["ht_m"] = pb["height"].fillna(0) * pb["minutes"] * pb["has_ht"]
    pb["wt_m"] = pb["weight"].fillna(0) * pb["minutes"] * pb["has_wt"]
    pb["m_ht"] = pb["minutes"] * pb["has_ht"]
    pb["m_wt"] = pb["minutes"] * pb["has_wt"]
    pb["fc_ht_m"] = pb["height"].fillna(0) * pb["minutes"] * pb["is_fc"] * pb["has_ht"]
    pb["fc_wt_m"] = pb["weight"].fillna(0) * pb["minutes"] * pb["is_fc"] * pb["has_wt"]
    pb["m_fc_ht"] = pb["minutes"] * pb["is_fc"] * pb["has_ht"]
    pb["m_fc_wt"] = pb["minutes"] * pb["is_fc"] * pb["has_wt"]
    sz = pb.groupby(["game_id", "team_id"], as_index=False)[["ht_m", "wt_m", "m_ht", "m_wt", "fc_ht_m", "fc_wt_m", "m_fc_ht", "m_fc_wt"]].sum()
    sz["g_team_ht"] = np.where(sz["m_ht"] > 20, sz["ht_m"] / sz["m_ht"], np.nan)
    sz["g_team_wt"] = np.where(sz["m_wt"] > 20, sz["wt_m"] / sz["m_wt"], np.nan)
    sz["g_fc_ht"] = np.where(sz["m_fc_ht"] > 10, sz["fc_ht_m"] / sz["m_fc_ht"], np.nan)
    sz["g_fc_wt"] = np.where(sz["m_fc_wt"] > 10, sz["fc_wt_m"] / sz["m_fc_wt"], np.nan)
    return sz[["game_id", "team_id", "g_team_ht", "g_team_wt", "g_fc_ht", "g_fc_wt"]]

def build_features(tb_in, sz_in):
    tb = tb_in.copy()
    tb["game_id"] = tb["game_id"].astype(str)
    tb["team_id"] = tb["team_id"].astype(str)
    tb["game_date"] = pd.to_datetime(tb["game_date"])

    # Numeric cleanup
    num_cols = [
        "team_score", "field_goals_attempted", "three_point_field_goals_attempted",
        "free_throws_attempted", "offensive_rebounds", "defensive_rebounds",
        "fouls", "blocks", "points_in_paint",
    ]
    for c in num_cols:
        if c not in tb.columns:
            tb[c] = 0.0
        tb[c] = pd.to_numeric(tb[c], errors="coerce").fillna(0.0)

    # Merge pre-aggregated game sizes (still shifted by 1 below)
    if len(sz_in):
        tb = tb.merge(sz_in, on=["game_id", "team_id"], how="left")
    else:
        for c in ["g_team_ht", "g_team_wt", "g_fc_ht", "g_fc_wt"]:
            tb[c] = np.nan

    # Self-join opponent box stats within game_id
    opp_tb = tb[["game_id", "team_id", "field_goals_attempted", "three_point_field_goals_attempted", "offensive_rebounds", "defensive_rebounds", "points_in_paint"]].rename(
        columns={
            "team_id": "opp_team_id",
            "field_goals_attempted": "opp_fga",
            "three_point_field_goals_attempted": "opp_tpa",
            "offensive_rebounds": "opp_oreb",
            "defensive_rebounds": "opp_dreb",
            "points_in_paint": "opp_paint_pts",
        }
    )
    t = tb.merge(opp_tb, on="game_id", how="inner")
    t = t[t["team_id"] != t["opp_team_id"]].drop_duplicates(["game_id", "team_id"]).copy()
    t["opp_2pa"] = (t["opp_fga"] - t["opp_tpa"]).clip(lower=0)
    t["oreb_chances"] = t["offensive_rebounds"] + t["opp_dreb"]
    t["dreb_chances"] = t["defensive_rebounds"] + t["opp_oreb"]
    t["ones"] = 1.0

    # Strict sort for prior-only rolling stats
    t = t.sort_values(["team_id", "season", "game_date", "game_id"]).reset_index(drop=True)
    t["n_prior_t"] = t.groupby(["team_id", "season"], sort=False)["game_id"].cumcount()
    g = t.groupby(["team_id", "season"], sort=False)

    t["t_ftr_prior"] = shrunk_prior_rate(t, ["team_id", "season"], "free_throws_attempted", "field_goals_attempted", window=12, k=250.0, prior_mean=0.33)
    t["t_fouls_pg_prior"] = shrunk_prior_rate(t, ["team_id", "season"], "fouls", "ones", window=12, k=5.0, prior_mean=17.2)
    t["t_paint_share_prior"] = shrunk_prior_rate(t, ["team_id", "season"], "points_in_paint", "team_score", window=12, k=300.0, prior_mean=0.44)
    t["t_paint_allow_prior"] = shrunk_prior_rate(t, ["team_id", "season"], "opp_paint_pts", "ones", window=12, k=5.0, prior_mean=31.0)
    t["t_oreb_pct_prior"] = shrunk_prior_rate(t, ["team_id", "season"], "offensive_rebounds", "oreb_chances", window=12, k=150.0, prior_mean=0.28)
    t["t_dreb_pct_prior"] = shrunk_prior_rate(t, ["team_id", "season"], "defensive_rebounds", "dreb_chances", window=12, k=150.0, prior_mean=0.72)
    t["t_blk_rate_prior"] = shrunk_prior_rate(t, ["team_id", "season"], "blocks", "opp_2pa", window=12, k=150.0, prior_mean=0.095)

    for src_c, dst_c in [("g_team_ht", "t_team_ht_prior"), ("g_team_wt", "t_team_wt_prior"), ("g_fc_ht", "t_fc_ht_prior"), ("g_fc_wt", "t_fc_wt_prior")]:
        val = t[src_c].fillna(0.0)
        cnt = t[src_c].notna().astype(float)
        g_keys = [t["team_id"], t["season"]]
        cs_v = val.groupby(g_keys, sort=False).cumsum()
        cs_c = cnt.groupby(g_keys, sort=False).cumsum()
        sv = (cs_v - val) - cs_v.groupby(g_keys, sort=False).shift(6).fillna(0.0)
        sc = (cs_c - cnt) - cs_c.groupby(g_keys, sort=False).shift(6).fillna(0.0)
        t[dst_c] = np.where(sc > 0, sv / sc, np.nan)

    t["has_size_prior"] = t["t_fc_wt_prior"].notna().astype(int)
    t["t_team_ht_prior"] = t["t_team_ht_prior"].fillna(76.5)
    t["t_team_wt_prior"] = t["t_team_wt_prior"].fillna(205.0)
    t["t_fc_ht_prior"] = t["t_fc_ht_prior"].fillna(79.5)
    t["t_fc_wt_prior"] = t["t_fc_wt_prior"].fillna(222.0)

    # Pivot to game-level (home vs away)
    pcols = [
        "t_ftr_prior", "t_fouls_pg_prior", "t_paint_share_prior", "t_paint_allow_prior",
        "t_oreb_pct_prior", "t_dreb_pct_prior", "t_blk_rate_prior",
        "t_team_ht_prior", "t_team_wt_prior", "t_fc_ht_prior", "t_fc_wt_prior", "has_size_prior", "n_prior_t",
    ]
    home = t[t["team_home_away"] == "home"][["game_id", "season", "game_date", "team_id"] + pcols].rename(
        columns={"team_id": "home_id", **{c: f"home_{c[2:]}" if c.startswith("t_") else f"home_{c}" for c in pcols}}
    )
    away = t[t["team_home_away"] == "away"][["game_id", "team_id"] + pcols].rename(
        columns={"team_id": "away_id", **{c: f"away_{c[2:]}" if c.startswith("t_") else f"away_{c}" for c in pcols}}
    )
    gm = home.merge(away, on="game_id", how="inner")
    gm["cbb_has_size_both"] = ((gm["home_has_size_prior"] == 1) & (gm["away_has_size_prior"] == 1)).astype(int)

    # Differences & z-scores (fixed domain constants, zero future leakage)
    gm["cbb_fc_ht_diff"] = gm["home_fc_ht_prior"] - gm["away_fc_ht_prior"]
    gm["cbb_fc_wt_diff"] = gm["home_fc_wt_prior"] - gm["away_fc_wt_prior"]
    gm["cbb_team_ht_diff"] = gm["home_team_ht_prior"] - gm["away_team_ht_prior"]
    gm["cbb_team_wt_diff"] = gm["home_team_wt_prior"] - gm["away_team_wt_prior"]

    h_ftr_z = (gm["home_ftr_prior"] - 0.33) / 0.055
    a_ftr_z = (gm["away_ftr_prior"] - 0.33) / 0.055
    h_foul_z = (gm["home_fouls_pg_prior"] - 17.2) / 2.2
    a_foul_z = (gm["away_fouls_pg_prior"] - 17.2) / 2.2
    h_pnt_z = (gm["home_paint_share_prior"] - 0.44) / 0.075
    a_pnt_z = (gm["away_paint_share_prior"] - 0.44) / 0.075
    h_pnt_al_z = (gm["home_paint_allow_prior"] - 31.0) / 4.5
    a_pnt_al_z = (gm["away_paint_allow_prior"] - 31.0) / 4.5
    h_oreb_z = (gm["home_oreb_pct_prior"] - 0.28) / 0.045
    a_oreb_z = (gm["away_oreb_pct_prior"] - 0.28) / 0.045
    h_dreb_z = (gm["home_dreb_pct_prior"] - 0.72) / 0.045
    a_dreb_z = (gm["away_dreb_pct_prior"] - 0.72) / 0.045
    h_blk_z = (gm["home_blk_rate_prior"] - 0.095) / 0.025
    a_blk_z = (gm["away_blk_rate_prior"] - 0.095) / 0.025

    gm["cbb_phys_size_adv"] = (gm["cbb_fc_wt_diff"] / 12.0) * 0.6 + (gm["cbb_fc_ht_diff"] / 2.0) * 0.4
    gm["cbb_phys_foul_mismatch_net"] = (h_ftr_z * a_foul_z) - (a_ftr_z * h_foul_z)
    gm["cbb_phys_foul_total_pressure"] = (h_ftr_z * a_foul_z) + (a_ftr_z * h_foul_z)
    gm["cbb_phys_paint_mismatch_net"] = (h_pnt_z * a_pnt_al_z) - (a_pnt_z * h_pnt_al_z)
    gm["cbb_phys_glass_mismatch_net"] = (h_oreb_z * (-a_dreb_z)) - (a_oreb_z * (-h_dreb_z))
    gm["cbb_phys_rim_deterrence_diff"] = h_blk_z - a_blk_z
    gm["cbb_phys_composite_edge"] = (
        gm["cbb_phys_size_adv"] + gm["cbb_phys_foul_mismatch_net"] + gm["cbb_phys_paint_mismatch_net"] + gm["cbb_phys_glass_mismatch_net"]
    ) / 4.0

    feat_cols = [
        "home_ftr_prior", "away_ftr_prior", "home_fouls_pg_prior", "away_fouls_pg_prior",
        "home_paint_share_prior", "away_paint_share_prior", "home_paint_allow_prior", "away_paint_allow_prior",
        "home_oreb_pct_prior", "away_oreb_pct_prior", "home_dreb_pct_prior", "away_dreb_pct_prior",
        "home_blk_rate_prior", "away_blk_rate_prior",
        "cbb_fc_ht_diff", "cbb_fc_wt_diff", "cbb_team_ht_diff", "cbb_team_wt_diff",
        "cbb_phys_size_adv", "cbb_phys_foul_mismatch_net", "cbb_phys_foul_total_pressure",
        "cbb_phys_paint_mismatch_net", "cbb_phys_glass_mismatch_net", "cbb_phys_rim_deterrence_diff",
        "cbb_phys_composite_edge",
    ]
    keep = ["game_id", "season", "game_date", "home_id", "away_id", "home_n_prior_t", "away_n_prior_t", "cbb_has_size_both"] + feat_cols
    return gm[keep], feat_cols

def run_leakage_assertions(tb_in, sz_in, out_df, feat_cols):
    # First-game check
    g0 = out_df[out_df["home_n_prior_t"] == 0]
    assert np.allclose(g0["home_ftr_prior"], 0.33, atol=1e-9), "First-game prior leakage!"
    # Mutation test on latest date
    max_date = pd.to_datetime(tb_in["game_date"]).max()
    tb_mut = tb_in.copy()
    m = pd.to_datetime(tb_mut["game_date"]) == max_date
    for c in ["free_throws_attempted", "fouls", "points_in_paint", "offensive_rebounds", "blocks"]:
        if c in tb_mut.columns:
            tb_mut[c] = pd.to_numeric(tb_mut[c], errors='coerce').astype(float)
            tb_mut.loc[m, c] = 999.0
    sz_mut = sz_in.copy()
    max_gids = set(tb_mut.loc[m, 'game_id'].astype(str))
    sz_mut.loc[sz_mut['game_id'].isin(max_gids), ['g_team_ht', 'g_team_wt', 'g_fc_ht', 'g_fc_wt']] = 999.0
    out_mut, _ = build_features(tb_mut, sz_mut)
    a = out_df[out_df["game_date"] == max_date].sort_values("game_id")[feat_cols].reset_index(drop=True)
    b = out_mut[out_mut["game_date"] == max_date].sort_values("game_id")[feat_cols].reset_index(drop=True)
    max_diff = float(np.nanmax(np.abs(a.values - b.values)))
    assert max_diff < 1e-12, f"CAUSALITY MUTATION TEST FAILED: max_diff={max_diff}"
    return {"first_game_prior_exact": True, "mutation_test_max_diff": max_diff}

def main():
    tb = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(f"{BASE}/data/cbb/team_box_202*.parquet"))], ignore_index=True)
    pb = pd.concat([pd.read_parquet(f, columns=["game_id", "season", "team_id", "athlete_id", "minutes"]) for f in sorted(glob.glob(f"{BASE}/data/cbb/player_box_202*.parquet"))], ignore_index=True)
    ros = pd.concat([pd.read_parquet(f, columns=["season", "team_id", "athlete_id", "height", "weight", "position_abbreviation"]) for f in sorted(glob.glob(f"{BASE}/data/cbb/rosters_202*.parquet"))], ignore_index=True)
    sz = compute_game_sizes(pb, ros)
    out_df, feat_cols = build_features(tb, sz)
    leak = run_leakage_assertions(tb, sz, out_df, feat_cols)
    out_path = os.path.join(OUT_DIR, "ncaab_physicality.parquet")
    out_df.to_parquet(out_path, index=False)
    sz_2526 = round(float(out_df[out_df["season"].isin([2025, 2026])]["cbb_has_size_both"].mean() * 100), 2)
    print(f"NCAAB physicality built: {out_df.shape}, seasons={out_df['season'].value_counts().to_dict()}, size_cov_2025_2026={sz_2526}%")
    print(f"Leakage assertions: {leak}")

if __name__ == "__main__":
    main()
