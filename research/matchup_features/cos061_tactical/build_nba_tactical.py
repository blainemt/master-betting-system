"""Build strictly leak-free NBA CoS-061 Track A (game-script/rotation/foul-cascade)
and Track B (tactical shot-profile x defensive-scheme) features across 2023-24 .. 2025-26.
Output: research/matchup_features/cos061_tactical/nba_tactical_features.parquet keyed by (gid, pid).
"""
import gc, json, os
import numpy as np
import pandas as pd

BASE = "/workspace/master-betting"
OUT_DIR = os.path.dirname(os.path.abspath(__file__))

def load_espn_jsonl():
    odds_rows, team_rows, player_rows, foul_rows = [], [], [], []
    path = f"{BASE}/research/matchup_features/phase5_player_perf/cache/espn.jsonl"
    with open(path) as f:
        for line in f:
            r = json.loads(line)
            gid = str(r["gid"])
            home = r.get("home")
            od = [
                o for o in r.get("odds", [])
                if o.get("prov") and "live" not in o["prov"].lower()
                and str(o.get("pid", "0")).isdigit() and int(o["pid"]) < 1000
            ]
            sp = [o["spread"] for o in od if isinstance(o.get("spread"), (int, float))]
            to = [o["total"] for o in od if isinstance(o.get("total"), (int, float)) and o["total"] > 150]
            odds_rows.append({
                "gid": gid, "home_espn": home,
                "spread_home": float(np.median(sp)) if sp else np.nan,
                "total_pre": float(np.median(to)) if to else np.nan,
            })
            for tm, d in (r.get("team") or {}).items():
                team_rows.append({
                    "gid": gid, "team": tm,
                    "rim_a": float(d.get("rim_a", 0)), "rim_m": float(d.get("rim_m", 0)),
                    "s2_a": float(d.get("s2_a", 0)), "s2_m": float(d.get("s2_m", 0)),
                    "l2_a": float(d.get("l2_a", 0)), "l2_m": float(d.get("l2_m", 0)),
                    "z3_a": float(d.get("z3_a", 0)), "z3_m": float(d.get("z3_m", 0)),
                })
            for pid, d in (r.get("player") or {}).items():
                player_rows.append({
                    "gid": gid, "pid": str(pid),
                    "p_rim_a": float(d.get("rim_a", 0)), "p_rim_m": float(d.get("rim_m", 0)),
                    "p_s2_a": float(d.get("s2_a", 0)), "p_l2_a": float(d.get("l2_a", 0)),
                    "p_z3_a": float(d.get("z3_a", 0)),
                })
            fl = r.get("fouls") or {}
            tms = set(k.split("|")[0] for k in fl if "|" in k)
            for tm in tms:
                q12 = float(fl.get(f"{tm}|1", 0)) + float(fl.get(f"{tm}|2", 0))
                q34 = float(fl.get(f"{tm}|3", 0)) + float(fl.get(f"{tm}|4", 0))
                foul_rows.append({"gid": gid, "team": tm, "pf_q12": q12, "pf_q34": q34, "pf_pbp": q12 + q34})
    return (
        pd.DataFrame(odds_rows),
        pd.DataFrame(team_rows),
        pd.DataFrame(player_rows),
        pd.DataFrame(foul_rows),
    )

def build_features(pf_in, tg_in, of_in, odds_df, tshot_df, pshot_df, tfoul_df):
    pf = pf_in.copy()
    pf["gid"] = pf["gid"].astype(str)
    pf["pid"] = pf["pid"].astype(str)
    pf["date"] = pd.to_datetime(pf["date"])

    tg = tg_in.copy()
    tg["gid"] = tg["gid"].astype(str)
    tg["date"] = pd.to_datetime(tg["date"])

    # ---- 1. REFEREE CREW PRIOR WHISTLE RATE (strictly prior dates) ----
    gt = tg.groupby("gid", as_index=False).agg(date=("date", "first"), g_pf=("pf", "sum"), g_fta=("fta", "sum"))
    of = of_in.copy()
    of["gid"] = of["gid"].astype(str)
    R = of.explode("officials").rename(columns={"officials": "ref"}).merge(gt, on="gid", how="inner")
    R = R.sort_values(["ref", "date", "gid"]).reset_index(drop=True)
    # Date-level expanding league mean strictly prior to target date
    gt_d = gt.groupby("date", as_index=False).agg(d_pf=("g_pf", "sum"), d_fta=("g_fta", "sum"), d_n=("gid", "count")).sort_values("date")
    gt_d["lg_pf"] = (gt_d["d_pf"].cumsum().shift(1) / gt_d["d_n"].cumsum().shift(1)).fillna(39.0)
    gt_d["lg_fta"] = (gt_d["d_fta"].cumsum().shift(1) / gt_d["d_n"].cumsum().shift(1)).fillna(44.0)
    # Ref strictly prior dates (sum by ref-date, then shift(1) cumsum)
    rd = R.groupby(["ref", "date"], as_index=False).agg(r_pf=("g_pf", "sum"), r_fta=("g_fta", "sum"), r_n=("gid", "count")).sort_values(["ref", "date"])
    rd["r_pf_s"] = rd.groupby("ref")["r_pf"].transform(lambda s: s.shift(1).cumsum()).fillna(0.0)
    rd["r_fta_s"] = rd.groupby("ref")["r_fta"].transform(lambda s: s.shift(1).cumsum()).fillna(0.0)
    rd["r_n_s"] = rd.groupby("ref")["r_n"].transform(lambda s: s.shift(1).cumsum()).fillna(0.0)
    R = R.merge(rd[["ref", "date", "r_pf_s", "r_fta_s", "r_n_s"]], on=["ref", "date"], how="left")
    R = R.merge(gt_d[["date", "lg_pf", "lg_fta"]], on="date", how="left")
    kk = 15.0
    R["ref_pf_prior"] = (R["r_pf_s"] + kk * R["lg_pf"]) / (R["r_n_s"] + kk) - R["lg_pf"]
    R["ref_fta_prior"] = (R["r_fta_s"] + kk * R["lg_fta"]) / (R["r_n_s"] + kk) - R["lg_fta"]
    ref_g = R.groupby("gid", as_index=False).agg(
        ta_nba_ref_pf_prior=("ref_pf_prior", "mean"),
        ta_nba_ref_fta_prior=("ref_fta_prior", "mean"),
    )

    # ---- 2. TEAM-LEVEL TRACK A (COACH ROTATION/PULL/GARBAGE) & TRACK B (DEFENSIVE SCHEME) ----
    # Merge shot zones and quarter fouls onto team_games
    tg = tg.merge(tshot_df, on=["gid", "team"], how="left")
    tg = tg.merge(tfoul_df, on=["gid", "team"], how="left")
    # Also attach opponent's offensive shot zones & fouls in THIS game (so we know what THIS team ALLOWED)
    opp_view = tg[["gid", "team", "fga", "fgm", "tpa", "fta", "ast", "oreb", "dreb", "tov", "blk", "pf", "pf_q12",
                   "rim_a", "rim_m", "s2_a", "l2_a", "z3_a"]].rename(
        columns=lambda c: c if c in ("gid", "team") else "opp_g_" + c
    )
    tg = tg.merge(opp_view.rename(columns={"team": "opp"}), on=["gid", "opp"], how="left")

    # Compute raw single-game rates (ONLY used via strictly shift(1) rolling windows!)
    tg["g_opp_fga"] = tg["opp_g_fga"].replace(0, np.nan)
    tg["g_opp_rim_rate"] = tg["opp_g_rim_a"] / tg["g_opp_fga"]
    tg["g_opp_rim_fg"] = tg["opp_g_rim_m"] / tg["opp_g_rim_a"].replace(0, np.nan)
    tg["g_opp_mid_rate"] = (tg["opp_g_s2_a"].fillna(0) + tg["opp_g_l2_a"].fillna(0)) / tg["g_opp_fga"]
    tg["g_opp_3pa_rate"] = tg["opp_g_tpa"] / tg["g_opp_fga"]
    tg["g_opp_ast_per_fgm"] = tg["opp_g_ast"] / tg["opp_g_fgm"].replace(0, np.nan)
    tg["g_opp_fta_rate"] = tg["opp_g_fta"] / tg["g_opp_fga"]
    tg["g_opp_oreb_rate"] = tg["opp_g_oreb"] / (tg["opp_g_oreb"] + tg["dreb"]).replace(0, np.nan)
    tg["g_foul_drawn"] = tg["opp_g_pf"]  # fouls committed by opp = fouls drawn by this team
    tg["g_early_foul_drawn"] = tg["opp_g_pf_q12"]  # Q1+Q2 fouls committed by opp
    tg["g_garbage_flag"] = (tg["garbage_secs"].fillna(0) > 60).astype(float)
    tg["g_pull_lead"] = np.where(tg["margin"] >= 15, tg["starter_min"], np.nan)
    tg["g_pull_trail"] = np.where(tg["margin"] <= -15, tg["starter_min"], np.nan)
    tg["g_close_smin"] = np.where(tg["margin"].abs() < 10, tg["starter_min"], np.nan)

    tg = tg.sort_values(["team", "season", "date", "gid"]).reset_index(drop=True)
    grp_t = tg.groupby(["team", "season"], sort=False)

    def roll_shrunk(col, prior_mean, n=15, k=5.0):
        s_sum = grp_t[col].transform(lambda s: s.shift(1).rolling(n, min_periods=1).sum()).fillna(0.0)
        s_cnt = grp_t[col].transform(lambda s: s.shift(1).rolling(n, min_periods=1).count()).fillna(0.0)
        return (s_sum + k * prior_mean) / (s_cnt + k)

    # Track A coach/team priors (own team)
    tg["ta_nba_coach_rot10_prior"] = roll_shrunk("rot10", 9.2, 15, 4.0)
    tg["ta_nba_coach_top8share_prior"] = roll_shrunk("top8share", 0.90, 15, 4.0)
    tg["ta_nba_coach_bench_share_prior"] = roll_shrunk("bench_share", 0.36, 15, 4.0)
    tg["ta_nba_coach_garbage_rate_prior"] = roll_shrunk("g_garbage_flag", 0.22, 15, 5.0)
    close_sm = roll_shrunk("g_close_smin", 158.0, 20, 4.0)
    lead_sm = roll_shrunk("g_pull_lead", 145.0, 20, 4.0)
    trail_sm = roll_shrunk("g_pull_trail", 142.0, 20, 4.0)
    tg["ta_nba_coach_pull_lead_prior"] = close_sm - lead_sm
    tg["ta_nba_coach_pull_trail_prior"] = close_sm - trail_sm

    # Opponent-facing foul draw & defensive scheme priors (calculated per team, then joined as OPP)
    tg["t_foul_draw_15g"] = roll_shrunk("g_foul_drawn", 19.5, 15, 5.0)
    tg["t_early_foul_draw_15g"] = roll_shrunk("g_early_foul_drawn", 9.2, 15, 5.0)
    tg["t_def_rim_rate"] = roll_shrunk("g_opp_rim_rate", 0.31, 15, 6.0) - 0.31
    tg["t_def_rim_fg"] = roll_shrunk("g_opp_rim_fg", 0.63, 15, 6.0) - 0.63
    tg["t_def_mid_rate"] = roll_shrunk("g_opp_mid_rate", 0.28, 15, 6.0) - 0.28
    tg["t_def_3pa_rate"] = roll_shrunk("g_opp_3pa_rate", 0.40, 15, 6.0) - 0.40
    tg["t_def_ast_per_fgm"] = roll_shrunk("g_opp_ast_per_fgm", 0.63, 15, 6.0) - 0.63
    tg["t_def_blk_rate"] = roll_shrunk("blk_rate", 0.055, 15, 6.0) - 0.055
    tg["t_def_tov_forced"] = roll_shrunk("tov_forced", 13.5, 15, 6.0) - 13.5
    tg["t_def_fta_allowed"] = roll_shrunk("g_opp_fta_rate", 0.245, 15, 6.0) - 0.245
    tg["t_def_oreb_allowed"] = roll_shrunk("g_opp_oreb_rate", 0.25, 15, 6.0) - 0.25

    own_cols = [
        "gid", "team", "opp", "home",
        "ta_nba_coach_rot10_prior", "ta_nba_coach_top8share_prior",
        "ta_nba_coach_bench_share_prior", "ta_nba_coach_garbage_rate_prior",
        "ta_nba_coach_pull_lead_prior", "ta_nba_coach_pull_trail_prior",
    ]
    opp_def_cols = {
        "t_foul_draw_15g": "ta_nba_opp_foul_draw_15g",
        "t_early_foul_draw_15g": "ta_nba_opp_early_foul_draw_15g",
        "t_def_rim_rate": "tb_nba_opp_rim_rate_allowed",
        "t_def_rim_fg": "tb_nba_opp_rim_fg_allowed",
        "t_def_mid_rate": "tb_nba_opp_mid_rate_allowed",
        "t_def_3pa_rate": "tb_nba_opp_3pa_rate_allowed",
        "t_def_ast_per_fgm": "tb_nba_opp_ast_per_fgm_allowed",
        "t_def_blk_rate": "tb_nba_opp_blk_rate",
        "t_def_tov_forced": "tb_nba_opp_tov_forced",
        "t_def_fta_allowed": "tb_nba_opp_fta_allowed",
        "t_def_oreb_allowed": "tb_nba_opp_oreb_allowed",
    }
    opp_df = tg[["gid", "team"] + list(opp_def_cols.keys())].rename(columns={"team": "opp", **opp_def_cols})

    # ---- 3. PLAYER-LEVEL TRACK A & TRACK B PRIORS (strictly shift(1)) ----
    p = pf[["gid", "pid", "team", "date", "season", "starter", "min", "pf", "fga", "tpa", "fta", "ast", "oreb", "dreb", "margin"]].copy()
    p = p.merge(pshot_df, on=["gid", "pid"], how="left")
    p["p_mid_a"] = p["p_s2_a"].fillna(0.0) + p["p_l2_a"].fillna(0.0)
    p["p_rim_a"] = p["p_rim_a"].fillna(0.0)
    p["p_rim_m"] = p["p_rim_m"].fillna(0.0)
    p["p_foul5"] = (p["pf"] >= 5).astype(float)
    p["min_blow"] = np.where(p["margin"].abs() >= 15, p["min"], np.nan)
    p["min_close"] = np.where(p["margin"].abs() < 10, p["min"], np.nan)
    p["min_lead15"] = np.where(p["margin"] >= 15, p["min"], np.nan)
    p["min_trail15"] = np.where(p["margin"] <= -15, p["min"], np.nan)

    p = p.sort_values(["pid", "date", "gid"]).reset_index(drop=True)
    gp = p.groupby("pid", sort=False)

    p["n_prior_p"] = gp.cumcount()
    # Track A player rotation/volatility
    p["ta_nba_min_std10"] = gp["min"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).std()).fillna(5.0)
    min_m10 = gp["min"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean()).fillna(24.0)
    p["ta_nba_min_cv10"] = p["ta_nba_min_std10"] / np.maximum(min_m10, 8.0)
    p["ta_nba_starter_rate10"] = gp["starter"].transform(lambda s: s.shift(1).rolling(10, min_periods=1).mean()).fillna(0.5)
    p["ta_nba_starter_stab10"] = 1.0 - 2.0 * np.abs(p["ta_nba_starter_rate10"] - 0.5)

    # Blowout/game-script sensitivity (shrunk to 0)
    def p_roll_shrunk(col, prior, n=15, k=4.0):
        s_sum = gp[col].transform(lambda s: s.shift(1).rolling(n, min_periods=1).sum()).fillna(0.0)
        s_cnt = gp[col].transform(lambda s: s.shift(1).rolling(n, min_periods=1).count()).fillna(0.0)
        return (s_sum + k * prior) / (s_cnt + k)

    m_cl = p_roll_shrunk("min_close", 26.0, 20, 4.0)
    m_bl = p_roll_shrunk("min_blow", 26.0, 20, 4.0)
    m_ld = p_roll_shrunk("min_lead15", 26.0, 20, 4.0)
    m_tr = p_roll_shrunk("min_trail15", 26.0, 20, 4.0)
    p["ta_nba_blowout_min_diff15"] = m_bl - m_cl
    p["ta_nba_lead_blowout_sens15"] = m_ld - m_cl
    p["ta_nba_trail_blowout_sens15"] = m_tr - m_cl

    # Foul rate priors
    pf15 = gp["pf"].transform(lambda s: s.shift(1).rolling(15, min_periods=1).sum()).fillna(0.0)
    min15 = gp["min"].transform(lambda s: s.shift(1).rolling(15, min_periods=1).sum()).fillna(0.0)
    p["ta_nba_p_pf36_15g"] = (pf15 * 36.0 + 3.0 * 120.0) / (min15 + 120.0)
    p["ta_nba_p_foul5_rate15"] = p_roll_shrunk("p_foul5", 0.08, 15, 5.0)

    # Track B player shot-zone & creation profile (15g shrunk)
    fga15 = gp["fga"].transform(lambda s: s.shift(1).rolling(15, min_periods=1).sum()).fillna(0.0)
    rima15 = gp["p_rim_a"].transform(lambda s: s.shift(1).rolling(15, min_periods=1).sum()).fillna(0.0)
    rimm15 = gp["p_rim_m"].transform(lambda s: s.shift(1).rolling(15, min_periods=1).sum()).fillna(0.0)
    mida15 = gp["p_mid_a"].transform(lambda s: s.shift(1).rolling(15, min_periods=1).sum()).fillna(0.0)
    tpa15 = gp["tpa"].transform(lambda s: s.shift(1).rolling(15, min_periods=1).sum()).fillna(0.0)
    fta15 = gp["fta"].transform(lambda s: s.shift(1).rolling(15, min_periods=1).sum()).fillna(0.0)
    ast15 = gp["ast"].transform(lambda s: s.shift(1).rolling(15, min_periods=1).sum()).fillna(0.0)
    oreb15 = gp["oreb"].transform(lambda s: s.shift(1).rolling(15, min_periods=1).sum()).fillna(0.0)
    dreb15 = gp["dreb"].transform(lambda s: s.shift(1).rolling(15, min_periods=1).sum()).fillna(0.0)

    p["tb_nba_p_rim_share"] = (rima15 + 0.31 * 30.0) / (fga15 + 30.0)
    p["tb_nba_p_rim_fg_pct"] = (rimm15 + 0.63 * 15.0) / (rima15 + 15.0)
    p["tb_nba_p_mid_share"] = (mida15 + 0.28 * 30.0) / (fga15 + 30.0)
    p["tb_nba_p_3pa_share"] = (tpa15 + 0.40 * 30.0) / (fga15 + 30.0)
    p["tb_nba_p_fta_rate"] = (fta15 + 0.25 * 30.0) / (fga15 + 30.0)
    p["tb_nba_p_ast_rate"] = (ast15 + 0.12 * 120.0) / (min15 + 120.0)
    p["tb_nba_p_oreb_rate"] = (oreb15 + 0.04 * 120.0) / (min15 + 120.0)
    p["tb_nba_p_dreb_rate"] = (dreb15 + 0.14 * 120.0) / (min15 + 120.0)

    # ---- 4. JOIN TEAM, OPP, ODDS, REFS & COMPUTE INTERACTIONS ----
    X = p.merge(tg[own_cols], on=["gid", "team"], how="left")
    X = X.merge(opp_df, on=["gid", "opp"], how="left")
    X = X.merge(ref_g, on="gid", how="left")
    X = X.merge(odds_df, on="gid", how="left")

    X["ta_nba_ref_pf_prior"] = X["ta_nba_ref_pf_prior"].fillna(0.0)
    X["ta_nba_ref_fta_prior"] = X["ta_nba_ref_fta_prior"].fillna(0.0)
    X["ta_nba_team_spread"] = np.where(X["team"] == X["home_espn"], X["spread_home"], -X["spread_home"])
    X["ta_nba_team_spread"] = X["ta_nba_team_spread"].fillna(0.0)
    X["ta_nba_abs_spread"] = X["ta_nba_team_spread"].abs()

    # Fill remaining team/opp nulls with neutral priors
    for c, v in [
        ("ta_nba_opp_foul_draw_15g", 19.5), ("ta_nba_opp_early_foul_draw_15g", 9.2),
        ("ta_nba_coach_rot10_prior", 9.2), ("ta_nba_coach_top8share_prior", 0.90),
        ("ta_nba_coach_bench_share_prior", 0.36), ("ta_nba_coach_garbage_rate_prior", 0.22),
        ("ta_nba_coach_pull_lead_prior", 13.0), ("ta_nba_coach_pull_trail_prior", 16.0),
    ]:
        X[c] = X[c].fillna(v)
    for c in opp_def_cols.values():
        if c.startswith("tb_"):
            X[c] = X[c].fillna(0.0)

    # Track A interactions
    X["ta_nba_spread_x_blowout_sens"] = X["ta_nba_abs_spread"] * X["ta_nba_blowout_min_diff15"]
    X["ta_nba_spread_x_starter"] = X["ta_nba_abs_spread"] * X["ta_nba_starter_rate10"]
    X["ta_nba_fav_x_coach_pull_lead"] = np.maximum(0.0, -X["ta_nba_team_spread"]) * X["ta_nba_coach_pull_lead_prior"]
    X["ta_nba_dog_x_coach_pull_trail"] = np.maximum(0.0, X["ta_nba_team_spread"]) * X["ta_nba_coach_pull_trail_prior"]
    pf_z = (X["ta_nba_p_pf36_15g"] - 3.0) / 1.0
    opp_fd_z = (X["ta_nba_opp_foul_draw_15g"] - 19.5) / 2.0
    ref_z = X["ta_nba_ref_pf_prior"] / 2.0
    X["ta_nba_foul_cascade_3way"] = pf_z * opp_fd_z * (1.0 + 0.5 * ref_z)
    X["ta_nba_foul_cascade_ref"] = X["ta_nba_p_pf36_15g"] * X["ta_nba_ref_pf_prior"]
    X["ta_nba_foul5_x_opp_early"] = X["ta_nba_p_foul5_rate15"] * (X["ta_nba_opp_early_foul_draw_15g"] - 9.2)

    # Track B tactical interactions
    X["tb_nba_ix_rim_x_rim_conc"] = X["tb_nba_p_rim_share"] * X["tb_nba_opp_rim_rate_allowed"]
    X["tb_nba_ix_rim_x_rim_prot"] = X["tb_nba_p_rim_share"] * X["tb_nba_opp_rim_fg_allowed"]
    X["tb_nba_ix_mid_x_drop"] = X["tb_nba_p_mid_share"] * X["tb_nba_opp_mid_rate_allowed"]
    X["tb_nba_ix_3pa_x_3pa_conc"] = X["tb_nba_p_3pa_share"] * X["tb_nba_opp_3pa_rate_allowed"]
    X["tb_nba_ix_3pa_x_help_rot"] = X["tb_nba_p_3pa_share"] * X["tb_nba_opp_ast_per_fgm_allowed"]
    X["tb_nba_ix_ast_x_help_rot"] = X["tb_nba_p_ast_rate"] * X["tb_nba_opp_ast_per_fgm_allowed"]
    X["tb_nba_ix_fta_x_foul_conc"] = X["tb_nba_p_fta_rate"] * X["tb_nba_opp_fta_allowed"]
    X["tb_nba_ix_oreb_x_oreb_conc"] = X["tb_nba_p_oreb_rate"] * X["tb_nba_opp_oreb_allowed"]

    ta_cols = sorted([c for c in X.columns if c.startswith("ta_nba_")])
    tb_cols = sorted([c for c in X.columns if c.startswith("tb_nba_")])
    keep = ["gid", "pid", "date", "season", "team", "opp", "n_prior_p"] + ta_cols + tb_cols
    return X[keep], ta_cols, tb_cols

def run_causality_mutation_test(pf, tg, of, odds_df, tshot_df, pshot_df, tfoul_df, out_df, feat_cols):
    max_date = pd.to_datetime(pf["date"]).max()
    max_gids = set(pf.loc[pd.to_datetime(pf["date"]) == max_date, "gid"].astype(str))

    pf_m = pf.copy()
    pf_m.loc[pf_m["gid"].astype(str).isin(max_gids), ["min", "pf", "fga", "tpa", "fta", "ast", "oreb", "dreb", "margin"]] = 999.0
    tg_m = tg.copy()
    tg_m.loc[tg_m["gid"].astype(str).isin(max_gids), ["pf", "fta", "fga", "fgm", "tpa", "ast", "oreb", "dreb", "starter_min", "bench_share", "rot10", "margin"]] = 999.0
    tshot_m = tshot_df.copy()
    tshot_m.loc[tshot_m["gid"].isin(max_gids), ["rim_a", "rim_m", "s2_a", "l2_a", "z3_a"]] = 999.0
    pshot_m = pshot_df.copy()
    pshot_m.loc[pshot_m["gid"].isin(max_gids), ["p_rim_a", "p_rim_m", "p_s2_a", "p_l2_a", "p_z3_a"]] = 999.0
    tfoul_m = tfoul_df.copy()
    tfoul_m.loc[tfoul_m["gid"].isin(max_gids), ["pf_q12", "pf_q34", "pf_pbp"]] = 999.0

    out_m, _, _ = build_features(pf_m, tg_m, of, odds_df, tshot_m, pshot_m, tfoul_m)
    a = out_df[out_df["gid"].isin(max_gids)].sort_values(["gid", "pid"])[feat_cols].reset_index(drop=True)
    b = out_m[out_m["gid"].isin(max_gids)].sort_values(["gid", "pid"])[feat_cols].reset_index(drop=True)
    max_diff = float(np.nanmax(np.abs(a.values - b.values)))
    assert max_diff < 1e-12, f"NBA CAUSALITY MUTATION FAILED: max_diff={max_diff}"
    return {"max_date": str(max_date.date()), "n_mutated_gids": len(max_gids), "mutation_test_max_diff": max_diff}

def main():
    odds_df, tshot_df, pshot_df, tfoul_df = load_espn_jsonl()
    pf = pd.read_pickle(f"{BASE}/data/nba_factors/player_features.pkl")
    pf = pf[pf["season"].isin([2023, 2024, 2025])][
        ["gid", "pid", "team", "date", "season", "starter", "min", "pf", "fga", "tpa", "fta", "ast", "oreb", "dreb", "margin"]
    ].copy()
    tg = pd.read_pickle(f"{BASE}/data/nba_factors/team_games.pkl")
    tg = tg[tg["season"].isin([2023, 2024, 2025])][
        ["gid", "team", "opp", "home", "date", "season", "fga", "fgm", "tpa", "fta", "ast", "oreb", "dreb", "tov", "blk", "pf",
         "starter_min", "bench_share", "rot10", "top8share", "margin", "garbage_secs", "blk_rate", "tov_forced"]
    ].copy()
    of = pd.read_pickle(f"{BASE}/data/nba_factors/officials.pkl")

    out_df, ta_cols, tb_cols = build_features(pf, tg, of, odds_df, tshot_df, pshot_df, tfoul_df)
    leak = run_causality_mutation_test(pf, tg, of, odds_df, tshot_df, pshot_df, tfoul_df, out_df, ta_cols + tb_cols)

    out_path = os.path.join(OUT_DIR, "nba_tactical_features.parquet")
    out_df.to_parquet(out_path, index=False)
    null_max = float(out_df[ta_cols + tb_cols].isna().mean().max())
    print(f"NBA tactical features built: shape={out_df.shape}, ta={len(ta_cols)}, tb={len(tb_cols)}, max_null_rate={null_max:.6f}")
    print("Mutation test:", leak)
    del pf, tg, of, out_df
    gc.collect()

if __name__ == "__main__":
    main()
