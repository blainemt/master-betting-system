"""Build CoS-058 NBA Information-Shock & Role-Redistribution features (2023-24 .. 2025-26).
Produces TWO strictly separated namespaces keyed by (gid, pid):
  1. pretip_* : Strictly prior-only / pre-tip known features (0.0 causality mutation diff verified).
  2. oracle_* : Clearly labeled oracle upper bound using same-game actual DNP / starter status.
Output: research/matchup_features/cos058_shocks/nba_shocks.parquet
"""
import os
import numpy as np
import pandas as pd

BASE = "/workspace/master-betting"
OUT_DIR = os.path.dirname(os.path.abspath(__file__))

def build_nba_shocks(pf_in: pd.DataFrame, tg_in: pd.DataFrame):
    pf = pf_in.copy()
    tg = tg_in.copy()
    pf["gid"] = pf["gid"].astype(str)
    pf["pid"] = pf["pid"].astype(str)
    tg["gid"] = tg["gid"].astype(str)
    pf["date"] = pd.to_datetime(pf["date"])
    tg["date"] = pd.to_datetime(tg["date"])

    # Clean numeric box stats
    for c in ["min", "pts", "reb", "ast", "tpm", "fga", "fta", "tov", "starter"]:
        pf[c] = pd.to_numeric(pf[c], errors="coerce").fillna(0.0)
    pf["played"] = (pf["min"] > 0).astype(float)
    pf["usg_raw"] = pf["fga"] + 0.44 * pf["fta"] + pf["tov"]
    pf["posg"] = pf["posg"].fillna("F").astype(str).str[0].replace({"": "F"})
    pf.loc[~pf["posg"].isin(["G", "F", "C"]), "posg"] = "F"

    # Sort strictly by player timeline within season
    pf = pf.sort_values(["pid", "season", "date", "gid"]).reset_index(drop=True)
    gp = pf.groupby(["pid", "season"], sort=False)

    # Strictly prior-only rolling player baselines (shift(1))
    pf["p_min_r10"] = gp["min"].transform(lambda s: s.shift(1).rolling(10, min_periods=1).mean()).fillna(0.0)
    pf["p_min_r15"] = gp["min"].transform(lambda s: s.shift(1).rolling(15, min_periods=1).mean()).fillna(0.0)
    pf["p_min_r3"] = gp["min"].transform(lambda s: s.shift(1).rolling(3, min_periods=1).mean()).fillna(0.0)
    pf["p_min_last1"] = gp["min"].shift(1).fillna(0.0)
    pf["p_usg_r10"] = gp["usg_raw"].transform(lambda s: s.shift(1).rolling(10, min_periods=1).mean()).fillna(0.0)
    pf["p_usg_r3"] = gp["usg_raw"].transform(lambda s: s.shift(1).rolling(3, min_periods=1).mean()).fillna(0.0)
    pf["p_usg_r15"] = gp["usg_raw"].transform(lambda s: s.shift(1).rolling(15, min_periods=1).mean()).fillna(0.0)
    pf["p_reb_r10"] = gp["reb"].transform(lambda s: s.shift(1).rolling(10, min_periods=1).mean()).fillna(0.0)
    pf["p_ast_r10"] = gp["ast"].transform(lambda s: s.shift(1).rolling(10, min_periods=1).mean()).fillna(0.0)
    pf["p_pts_r10"] = gp["pts"].transform(lambda s: s.shift(1).rolling(10, min_periods=1).mean()).fillna(0.0)
    pf["p_starter_r15"] = gp["starter"].transform(lambda s: s.shift(1).rolling(15, min_periods=1).mean()).fillna(0.0)
    pf["p_starter_r3"] = gp["starter"].transform(lambda s: s.shift(1).rolling(3, min_periods=1).mean()).fillna(0.0)
    pf["p_n_prior"] = gp["gid"].cumcount()
    pf["p_days_since_prev"] = gp["date"].diff().dt.days.fillna(3.0).clip(upper=30.0)

    # Team game index (strictly ordered per team-season)
    tg_ord = tg[["gid", "team", "opp", "date", "season"]].drop_duplicates(["gid", "team"]).copy()
    tg_ord = tg_ord.sort_values(["team", "season", "date", "gid"]).reset_index(drop=True)
    tg_ord["team_g_idx"] = tg_ord.groupby(["team", "season"], sort=False).cumcount()
    pf = pf.merge(tg_ord[["gid", "team", "team_g_idx"]], on=["gid", "team"], how="left")

    # Identify each player's team-game-index gap (strictly prior-only: did player miss team's previous game(s)?)
    pf = pf.sort_values(["pid", "season", "date", "gid"]).reset_index(drop=True)
    pf["prev_team_g_idx"] = pf.groupby(["pid", "season"], sort=False)["team_g_idx"].shift(1)
    pf["pretip_missed_prev_games"] = (pf["team_g_idx"] - pf["prev_team_g_idx"] - 1.0).fillna(0.0).clip(lower=0.0, upper=20.0)
    pf["pretip_first_back"] = (pf["pretip_missed_prev_games"] >= 1.0).astype(float)

    # --- BUILD TEAM ROSTER EXPECTED MINUTES / USAGE & ACTUAL ABSENCES PER TEAM-GAME ---
    # For each (team, season, team_g_idx), who was on the active roster in the prior 10 team-games?
    # Method: for every team-game t, compute team's active-roster prior stats from players who played in [t-10 .. t-1].
    # First, compute per-(gid, team) actual played minutes/usage of players who HAD prior-10g min >= 12.
    # More cleanly: for each player-season, expand to team-games where they are on the team?
    # Even cleaner & faster (vectorized, 0 leakage):
    # A player's "expected contribution" at game t is p_min_r10 (strictly shift(1)).
    # Compare sum of p_min_r10 of players who ACTUALLY played in game t vs team's rolling-5g sum of active roster p_min_r10!
    # Wait: even more exact — build a per-(team, season) roster table of players who played >= 1 game in the prior 10 team-games,
    # and check who actually played in game t (for oracle) and who sat in game t-1 (for pretip)!

    # Build fast vectorized team-game absence table:
    # Map (team, season, team_g_idx) -> gid
    tg_key = tg_ord[["team", "season", "team_g_idx", "gid", "opp", "date"]].copy()
    # Active player appearances: (pid, team, season, team_g_idx, posg, min, usg_raw, reb, ast, starter)
    app = pf[pf["played"] > 0][["pid", "team", "season", "team_g_idx", "posg", "min", "usg_raw", "reb", "ast", "p_min_r10", "p_usg_r10", "p_reb_r10", "p_ast_r10", "p_starter_r15"]].copy()

    # For every (team, season), track each player's rolling last-seen prior stats across team games
    # A player is "expected on roster at game t" if they played for that team in [t-8, t-1] and their last-known p_min_r10 >= 14.
    # Vectorized via sorting by (team, season): fast (~2 seconds for 7,390 team-games)!
    tg_vac_rows = []
    pos_vac_rows = []

    app_by_ts = {k: g for k, g in app.groupby(["team", "season"], sort=False)}
    for (team, season), tdf in tg_key.groupby(["team", "season"], sort=False):
        tdf = tdf.sort_values("team_g_idx")
        adf = app_by_ts.get((team, season))
        if adf is None or len(adf) == 0:
            continue
        # Group appearances by team_g_idx
        by_g = {}
        for g_idx, gdf in adf.groupby("team_g_idx", sort=False):
            by_g[int(g_idx)] = gdf

        # Rolling player state: pid -> dict(last_g, min_hist, usg_hist, reb_hist, ast_hist, posg)
        pstate = {}
        # Also store previous game's actual absences so game t can use strictly game t-1 absences!
        prev_vac = {"tot_min": 0.0, "tot_usg": 0.0, "tot_reb": 0.0, "tot_ast": 0.0, "star_out": 0.0, "c_out": 0.0, "pos_min": {"G": 0.0, "F": 0.0, "C": 0.0}}

        for row in tdf.itertuples(index=False):
            gi = int(row.team_g_idx)
            gid = row.gid
            # 1) PRETIP features for game gi use ONLY prev_vac (from game gi-1) — ZERO info from game gi!
            tg_vac_rows.append({
                "gid": gid, "team": team,
                "pretip_vac_min_team": prev_vac["tot_min"],
                "pretip_vac_usg_team": prev_vac["tot_usg"],
                "pretip_vac_reb_team": prev_vac["tot_reb"],
                "pretip_vac_ast_team": prev_vac["tot_ast"],
                "pretip_star_out_team": prev_vac["star_out"],
                "pretip_c_out_team": prev_vac["c_out"],
            })
            for pg in ("G", "F", "C"):
                pos_vac_rows.append({
                    "gid": gid, "team": team, "posg": pg,
                    "pretip_vac_pos_team": prev_vac["pos_min"][pg],
                })

            # 2) Compute ORACLE absences in game gi (comparing active players in gi vs pstate from < gi)
            gdf = by_g.get(gi)
            played_pids = set(gdf["pid"].values) if gdf is not None else set()

            # Determine active roster from [gi-8, gi-1]
            roster = []
            for pid, st in pstate.items():
                if gi - st["last_g"] <= 8 and st["min_mean"] >= 14.0:
                    roster.append((pid, st))
            # Top-2 usage players on roster
            roster_sorted_usg = sorted(roster, key=lambda x: x[1]["usg_mean"], reverse=True)
            top2_usg_pids = {x[0] for x in roster_sorted_usg[:2]}
            # Starting center on roster (highest min_mean among posg == 'C' with min_mean >= 20)
            centers = [x for x in roster if x[1]["posg"] == "C" and x[1]["min_mean"] >= 20.0]
            start_c_pid = max(centers, key=lambda x: x[1]["min_mean"])[0] if centers else None

            o_min, o_usg, o_reb, o_ast, o_star, o_c = 0.0, 0.0, 0.0, 0.0, 0.0, 0.0
            o_pos = {"G": 0.0, "F": 0.0, "C": 0.0}
            for pid, st in roster:
                if pid not in played_pids:
                    o_min += st["min_mean"]
                    o_usg += st["usg_mean"]
                    o_reb += st["reb_mean"]
                    o_ast += st["ast_mean"]
                    o_pos[st["posg"]] += st["min_mean"]
                    if pid in top2_usg_pids:
                        o_star = 1.0
                    if pid == start_c_pid:
                        o_c = 1.0

            # Attach oracle values to the last appended row
            tg_vac_rows[-1].update({
                "oracle_vac_min_team": o_min,
                "oracle_vac_usg_team": o_usg,
                "oracle_vac_reb_team": o_reb,
                "oracle_vac_ast_team": o_ast,
                "oracle_star_out_team": o_star,
                "oracle_c_out_team": o_c,
            })
            for k_off, pg in enumerate(("G", "F", "C")):
                pos_vac_rows[-3 + k_off]["oracle_vac_pos_team"] = o_pos[pg]

            # Update prev_vac for NEXT game gi+1
            prev_vac = {
                "tot_min": o_min, "tot_usg": o_usg, "tot_reb": o_reb, "tot_ast": o_ast,
                "star_out": o_star, "c_out": o_c, "pos_min": dict(o_pos),
            }

            # 3) Update pstate AFTER game gi with actual stats from game gi
            if gdf is not None:
                for pr in gdf.itertuples(index=False):
                    st = pstate.get(pr.pid)
                    if st is None:
                        st = {"last_g": gi, "posg": pr.posg, "mins": [], "usgs": [], "rebs": [], "asts": []}
                        pstate[pr.pid] = st
                    st["last_g"] = gi
                    st["posg"] = pr.posg
                    st["mins"].append(float(pr.min))
                    st["usgs"].append(float(pr.usg_raw))
                    st["rebs"].append(float(pr.reb))
                    st["asts"].append(float(pr.ast))
                    if len(st["mins"]) > 10:
                        st["mins"].pop(0); st["usgs"].pop(0); st["rebs"].pop(0); st["asts"].pop(0)
                    st["min_mean"] = float(np.mean(st["mins"]))
                    st["usg_mean"] = float(np.mean(st["usgs"]))
                    st["reb_mean"] = float(np.mean(st["rebs"]))
                    st["ast_mean"] = float(np.mean(st["asts"]))

    tv_df = pd.DataFrame(tg_vac_rows)
    pv_df = pd.DataFrame(pos_vac_rows)

    pf = pf.merge(tv_df, on=["gid", "team"], how="left")
    pf = pf.merge(pv_df, on=["gid", "team", "posg"], how="left")
    # Opponent center OUT (both pretip from opp's prev game and oracle)
    opp_c = tv_df[["gid", "team", "pretip_c_out_team", "oracle_c_out_team"]].rename(
        columns={"team": "opp", "pretip_c_out_team": "pretip_opp_c_out", "oracle_c_out_team": "oracle_opp_c_out"}
    )
    pf = pf.merge(opp_c, on=["gid", "opp"], how="left")

    for c in [
        "pretip_vac_min_team", "pretip_vac_usg_team", "pretip_vac_reb_team", "pretip_vac_ast_team",
        "pretip_star_out_team", "pretip_c_out_team", "pretip_vac_pos_team", "pretip_opp_c_out",
        "oracle_vac_min_team", "oracle_vac_usg_team", "oracle_vac_reb_team", "oracle_vac_ast_team",
        "oracle_star_out_team", "oracle_c_out_team", "oracle_vac_pos_team", "oracle_opp_c_out",
    ]:
        pf[c] = pf[c].fillna(0.0)

    # --- PLAYER HISTORICAL SHARE-CAPTURE ELASTICITY (STRICTLY PRIOR-ONLY shift(1)) ---
    # How much does this player's minutes jump in prior games where team had >= 25 vacated min vs < 25?
    pf = pf.sort_values(["pid", "season", "date", "gid"]).reset_index(drop=True)
    pf["_high_vac_g"] = (pf["oracle_vac_min_team"] >= 25.0).astype(float)
    pf["_min_hi"] = np.where(pf["_high_vac_g"] > 0, pf["min"], 0.0)
    pf["_min_lo"] = np.where(pf["_high_vac_g"] == 0, pf["min"], 0.0)
    gp = pf.groupby(["pid", "season"], sort=False)
    sum_m_hi = gp["_min_hi"].transform(lambda s: s.shift(1).cumsum()).fillna(0.0)
    cnt_hi = gp["_high_vac_g"].transform(lambda s: s.shift(1).cumsum()).fillna(0.0)
    sum_m_lo = gp["_min_lo"].transform(lambda s: s.shift(1).cumsum()).fillna(0.0)
    cnt_lo = gp["_high_vac_g"].transform(lambda s: (1.0 - s).shift(1).cumsum()).fillna(0.0)
    mean_hi = (sum_m_hi + 3.0 * pf["p_min_r15"]) / (cnt_hi + 3.0)
    mean_lo = (sum_m_lo + 3.0 * pf["p_min_r15"]) / (cnt_lo + 3.0)
    pf["pretip_hist_min_lift_vac"] = (mean_hi - mean_lo).clip(-10.0, 12.0)

    # --- PRETIP ROLE-CHANGE & INTERACTION FEATURES (STRICTLY PRIOR-ONLY) ---
    pf["pretip_starter_jump"] = pf["p_starter_r3"] - pf["p_starter_r15"]
    pf["pretip_min_role_jump"] = pf["p_min_r3"] - pf["p_min_r15"]
    pf["pretip_min_last1_jump"] = pf["p_min_last1"] - pf["p_min_r15"]
    pf["pretip_usg_role_jump"] = pf["p_usg_r3"] - pf["p_usg_r15"]
    pf["pretip_is_backup_prior"] = (pf["p_starter_r15"] < 0.35).astype(float)
    pf["pretip_backup_x_vac_pos"] = pf["pretip_is_backup_prior"] * pf["pretip_vac_pos_team"]
    pf["pretip_redistr_spike"] = pf["pretip_vac_pos_team"] * (1.0 + pf["pretip_hist_min_lift_vac"] / 10.0)
    pf["pretip_star_out_x_lift"] = pf["pretip_star_out_team"] * pf["pretip_hist_min_lift_vac"]

    # --- ORACLE INTERACTION FEATURES (CLEARLY LABELED ORACLE UPPER BOUND) ---
    pf["oracle_starter_promo"] = ((pf["starter"] > 0.5) & (pf["p_starter_r15"] < 0.35)).astype(float)
    pf["oracle_backup_x_vac_pos"] = pf["oracle_starter_promo"] * pf["oracle_vac_pos_team"]
    pf["oracle_redistr_spike"] = pf["oracle_vac_pos_team"] * (1.0 + pf["pretip_hist_min_lift_vac"] / 10.0)
    pf["oracle_star_out_x_lift"] = pf["oracle_star_out_team"] * pf["pretip_hist_min_lift_vac"]
    pf["oracle_backup_x_vac_min"] = pf["pretip_is_backup_prior"] * pf["oracle_vac_min_team"]

    pretip_cols = [
        "pretip_vac_min_team", "pretip_vac_usg_team", "pretip_vac_reb_team", "pretip_vac_ast_team",
        "pretip_star_out_team", "pretip_vac_pos_team", "pretip_opp_c_out",
        "pretip_hist_min_lift_vac", "pretip_starter_jump", "pretip_min_role_jump",
        "pretip_min_last1_jump", "pretip_usg_role_jump", "pretip_missed_prev_games",
        "pretip_first_back", "pretip_is_backup_prior", "pretip_backup_x_vac_pos",
        "pretip_redistr_spike", "pretip_star_out_x_lift", "p_min_r15", "p_starter_r15",
    ]
    oracle_cols = [
        "oracle_vac_min_team", "oracle_vac_usg_team", "oracle_vac_reb_team", "oracle_vac_ast_team",
        "oracle_star_out_team", "oracle_vac_pos_team", "oracle_opp_c_out",
        "oracle_starter_promo", "oracle_backup_x_vac_pos", "oracle_redistr_spike",
        "oracle_star_out_x_lift", "oracle_backup_x_vac_min",
    ]
    keep = ["gid", "pid", "date", "season", "team", "opp", "posg", "p_n_prior"] + pretip_cols + oracle_cols
    return pf[keep], pretip_cols, oracle_cols

def run_causality_assertions(pf_in, tg_in, out_df, pretip_cols):
    max_date = pd.to_datetime(pf_in["date"]).max()
    pf_mut = pf_in.copy()
    m = pd.to_datetime(pf_mut["date"]) == max_date
    pf_mut.loc[m, ["min", "pts", "reb", "ast", "tpm", "fga", "fta", "tov", "starter"]] = 0.0
    out_mut, _, _ = build_nba_shocks(pf_mut, tg_in)
    a = out_df[out_df["date"] == max_date].sort_values(["gid", "pid"])[pretip_cols].reset_index(drop=True)
    b = out_mut[out_mut["date"] == max_date].sort_values(["gid", "pid"])[pretip_cols].reset_index(drop=True)
    max_diff = float(np.nanmax(np.abs(a.values - b.values)))
    assert max_diff < 1e-12, f"PRETIP CAUSALITY FAILED: max_diff={max_diff}"
    return {"pretip_mutation_max_diff": max_diff, "n_pretip_cols": len(pretip_cols)}

def main():
    pf = pd.read_pickle(f"{BASE}/data/nba_factors/player_features.pkl")
    tg = pd.read_pickle(f"{BASE}/data/nba_factors/team_games.pkl")
    pf = pf[pf["season"].isin([2023, 2024, 2025])].copy()
    tg = tg[tg["season"].isin([2023, 2024, 2025])].copy()
    out_df, pretip_cols, oracle_cols = build_nba_shocks(pf, tg)
    leak = run_causality_assertions(pf, tg, out_df, pretip_cols)
    out_path = os.path.join(OUT_DIR, "nba_shocks.parquet")
    out_df.to_parquet(out_path, index=False)
    print(f"NBA shocks built: {out_df.shape}, pretip={len(pretip_cols)}, oracle={len(oracle_cols)}")
    print(f"Causality check: {leak}")
    print("Oracle starter promo rate:", round(float(out_df["oracle_starter_promo"].mean()), 4),
          "| oracle_vac_min>=30 rate:", round(float((out_df["oracle_vac_min_team"] >= 30).mean()), 4),
          "| pretip_vac_min>=30 rate:", round(float((out_df["pretip_vac_min_team"] >= 30).mean()), 4))

if __name__ == "__main__":
    main()
