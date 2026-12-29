#!/usr/bin/env python3
"""Build causal coach priors + state features for FBQ-891 hazard model."""
import os
import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
WORK = os.path.join(ROOT, "research", "freebuff_runs", "fbq891_work")
GA_PATH = os.path.join(ROOT, "research", "nhl_factors", "games_analysis.pkl")
SEASON_INT = {2023: "2023-24", 2024: "2024-25", 2025: "2025-26", 2026: "2026-27"}


def main():
    bins = pd.read_parquet(os.path.join(WORK, "pbp_bins.parquet"))
    games = pd.read_parquet(os.path.join(WORK, "pbp_games.parquet"))
    ga = pd.read_pickle(GA_PATH)
    ga["gid"] = ga["gid"].astype(str)
    ga["season_s"] = ga["season"].map(SEASON_INT)
    gcols = ["gid", "season_s", "close_tot", "close_p_over", "close_p_ml",
             "close_pl_fav_home", "close_p_pl_fav", "close_d_pl_fav", "open_tot", "open_p_over",
             "rest_h", "b2b_h", "three_in_four_h", "travel_km_h", "pdo10_h",
             "shot_minus_goal_h", "gf10_h", "ga10_h", "sogf10_h", "pace10_h",
             "rest_a", "b2b_a", "three_in_four_a", "travel_km_a", "pdo10_a",
             "shot_minus_goal_a", "gf10_a", "ga10_a", "sogf10_a", "pace10_a"]
    gcols = [c for c in gcols if c in ga.columns]
    gsub = ga[gcols].copy()
    gsub["home"] = ga["team_h"].astype(str)
    gsub["away"] = ga["team_a"].astype(str)
    games = games.merge(gsub.drop(columns=["season_s", "home", "away"]), on="gid", how="left")
    for a, b in [("open_tot", "close_tot"), ("open_p_over", "close_p_over")]:
        if a in games and b in games:
            games[a] = games[a].fillna(games[b])

    # ---------------- team-game trailing summary from bins ----------------
    b = bins.copy()
    tg_rows = []
    for (gid, side), grp in b.groupby(["gid", "trail_side"], sort=False):
        if not side:
            continue
        grp = grp.sort_values("bin")
        pe = grp[grp["pull_event"] == 1]
        fp_rem = float(pe["rem_s"].iloc[0]) if len(pe) else np.nan
        elig1 = int((grp["abs_margin"] == 1).any())
        elig2 = int((grp["abs_margin"] == 2).any())
        elig3 = int((grp["abs_margin"] == 3).any())
        pull1 = int(len(pe) > 0 and pe["abs_margin"].iloc[0] == 1)
        pull2 = int(len(pe) > 0 and pe["abs_margin"].iloc[0] == 2)
        pull3 = int(len(pe) > 0 and pe["abs_margin"].iloc[0] == 3)
        tg_rows.append(dict(gid=gid, date=grp["date"].iloc[0], season=grp["season"].iloc[0],
                            side=side, elig1=elig1, elig2=elig2, elig3=elig3,
                            pull1=pull1, pull2=pull2, pull3=pull3,
                            any_pull=int(len(pe) > 0), first_pull_rem=fp_rem,
                            en_for=int(grp["en_goal"].sum()),
                            en_against=int(grp["trail_goal_pulled"].sum())))
    tg = pd.DataFrame(tg_rows)
    lead_en = b[b["en_goal"] == 1].groupby(["gid", "lead_side"]).size().reset_index(name="en_scored")
    tg = tg.merge(lead_en, left_on=["gid", "side"], right_on=["gid", "lead_side"], how="left")
    tg["en_scored"] = tg["en_scored"].fillna(0).astype(int)
    # full schedule team-game rows with coach
    sch_h = games[["gid", "date", "home", "away", "coach_home", "coach_away"]].copy()
    sh = sch_h.assign(side="home", team_abbr=sch_h["home"], coach=sch_h["coach_home"])
    sa = sch_h.assign(side="away", team_abbr=sch_h["away"], coach=sch_h["coach_away"])
    sch = pd.concat([sh[["gid", "date", "side", "team_abbr", "coach"]],
                     sa[["gid", "date", "side", "team_abbr", "coach"]]], ignore_index=True)
    ev = tg[["gid", "side", "elig1", "elig2", "elig3", "pull1", "pull2", "pull3",
             "any_pull", "first_pull_rem", "en_scored"]]
    sch = sch.merge(ev, on=["gid", "side"], how="left")
    for c in ["elig1", "elig2", "elig3", "pull1", "pull2", "pull3", "any_pull", "en_scored"]:
        sch[c] = sch[c].fillna(0).astype(int)
    sch["n_game"] = 1
    # daily aggregates per coach over all played games
    daily = sch.groupby(["coach", "date"], as_index=False).agg(
        n_games=("n_game", "sum"), elig1=("elig1", "sum"), elig2=("elig2", "sum"),
        elig3=("elig3", "sum"), pull1=("pull1", "sum"), pull2=("pull2", "sum"),
        pull3=("pull3", "sum"), any_pull=("any_pull", "sum"), en_for=("en_scored", "sum"),
        first_pull_rem_sum=("first_pull_rem", "sum"), first_pull_n=("first_pull_rem", "count"),
    ).sort_values(["coach", "date"])
    agg_cols = ["n_games", "elig1", "elig2", "elig3", "pull1", "pull2", "pull3",
                "any_pull", "en_for", "first_pull_rem_sum", "first_pull_n"]
    for c in agg_cols:
        daily["prior_" + c] = daily.groupby("coach")[c].cumsum() - daily[c]
    ld = sch.groupby("date", as_index=False).agg(
        n_games=("n_game", "sum"), elig1=("elig1", "sum"), elig2=("elig2", "sum"),
        elig3=("elig3", "sum"), pull1=("pull1", "sum"), pull2=("pull2", "sum"),
        pull3=("pull3", "sum"), any_pull=("any_pull", "sum"), en_for=("en_scored", "sum"),
        first_pull_rem_sum=("first_pull_rem", "sum"), first_pull_n=("first_pull_rem", "count"),
    ).sort_values("date")
    for c in agg_cols:
        ld["L_" + c] = ld[c].cumsum() - ld[c]
    daily = daily.merge(ld[["date"] + ["L_" + c for c in agg_cols]], on="date", how="left")
    K1, K2, K3, KF, KE = 12.0, 12.0, 12.0, 8.0, 12.0
    lr1 = np.where(daily["L_elig1"].fillna(0) > 0, daily["L_pull1"] / np.maximum(daily["L_elig1"], 1.0), 0.35)
    lr2 = np.where(daily["L_elig2"].fillna(0) > 0, daily["L_pull2"] / np.maximum(daily["L_elig2"], 1.0), 0.35)
    lr3 = np.where(daily["L_elig3"].fillna(0) > 0, daily["L_pull3"] / np.maximum(daily["L_elig3"], 1.0), 0.20)
    lfpr = np.where(daily["L_first_pull_n"].fillna(0) > 0,
                    daily["L_first_pull_rem_sum"] / np.maximum(daily["L_first_pull_n"], 1.0), 170.0)
    lany = np.where(daily["L_n_games"].fillna(0) > 0,
                    daily["L_any_pull"] / np.maximum(daily["L_n_games"], 1.0), 0.39)
    len_ = np.where(daily["L_n_games"].fillna(0) > 0,
                    daily["L_en_for"] / np.maximum(daily["L_n_games"], 1.0), 0.18)
    daily["coach_pull1_eb"] = (daily["prior_pull1"] + K1 * lr1) / (daily["prior_elig1"] + K1)
    daily["coach_pull2_eb"] = (daily["prior_pull2"] + K2 * lr2) / (daily["prior_elig2"] + K2)
    daily["coach_pull3_eb"] = (daily["prior_pull3"] + K3 * lr3) / (daily["prior_elig3"] + K3)
    daily["coach_fpr_eb"] = (daily["prior_first_pull_rem_sum"] + KF * lfpr) / (daily["prior_first_pull_n"] + KF)
    daily["coach_pull_any_eb"] = (daily["prior_any_pull"] + 12.0 * lany) / (daily["prior_n_games"] + 12.0)
    daily["coach_en_eb"] = (daily["prior_en_for"] + KE * len_) / (daily["prior_n_games"] + KE)
    daily["coach_games"] = daily["prior_n_games"]
    feat_cols = ["coach_pull1_eb", "coach_pull2_eb", "coach_pull3_eb", "coach_fpr_eb",
                 "coach_pull_any_eb", "coach_en_eb", "coach_games"]
    prior_tab = daily[["coach", "date"] + feat_cols].copy()
    team_date = sch[["team_abbr", "date", "coach"]].drop_duplicates(["team_abbr", "date"])
    team_date = team_date.merge(prior_tab, on=["coach", "date"], how="left")

    # attach to bins by trailing/leading team abbrev + date
    b = bins.copy()
    b["trail_abbr"] = np.where(b["trail_side"] == "home", b["home"],
                              np.where(b["trail_side"] == "away", b["away"], ""))
    b["lead_abbr"] = np.where(b["lead_side"] == "home", b["home"],
                              np.where(b["lead_side"] == "away", b["away"], ""))
    tm = team_date.rename(columns={"team_abbr": "trail_abbr",
                                   **{c: "trail_" + c for c in feat_cols}})
    lm = team_date.rename(columns={"team_abbr": "lead_abbr",
                                   **{c: "lead_" + c for c in feat_cols}})
    b = b.merge(tm[["trail_abbr", "date"] + ["trail_" + c for c in feat_cols]],
                on=["trail_abbr", "date"], how="left")
    b = b.merge(lm[["lead_abbr", "date"] + ["lead_" + c for c in feat_cols]],
                on=["lead_abbr", "date"], how="left")
    # merge game pregame features (avoid duplicate date/season/home/away keys)
    g_feat = games.drop(columns=["date", "season", "home", "away", "final_h", "final_a",
                                 "total", "margin", "n_pull_events", "coach_home", "coach_away"],
                        errors="ignore")
    b = b.merge(g_feat, on="gid", how="left")
    b["rem_n"] = b["rem_s"] / 1200.0
    b["is_m1"] = (b["abs_margin"] == 1).astype(float)
    b["is_m2"] = (b["abs_margin"] == 2).astype(float)
    b["is_m3"] = (b["abs_margin"] == 3).astype(float)
    b["home_lead"] = (b["margin"] > 0).astype(float)
    b["logit_p_ml"] = np.log(np.clip(b["close_p_ml"], 0.02, 0.98) /
                             (1 - np.clip(b["close_p_ml"], 0.02, 0.98)))
    b["logit_p_over"] = np.log(np.clip(b["close_p_over"], 0.05, 0.95) /
                               (1 - np.clip(b["close_p_over"], 0.05, 0.95)))
    trail_is_home = (b["trail_side"] == "home")
    b["trail_logit_p_ml"] = np.where(trail_is_home, b["logit_p_ml"], -b["logit_p_ml"])
    # in-game PBP features
    trail_sog = np.where(trail_is_home, b["p3_sog_h"], b["p3_sog_a"])
    lead_sog = np.where(trail_is_home, b["p3_sog_a"], b["p3_sog_h"])
    trail_att = np.where(trail_is_home, b["p3_att_h"], b["p3_att_a"])
    lead_att = np.where(trail_is_home, b["p3_att_a"], b["p3_att_h"])
    trail_hits = np.where(trail_is_home, b["p3_hits_h"], b["p3_hits_a"])
    lead_hits = np.where(trail_is_home, b["p3_hits_a"], b["p3_hits_h"])
    trail_take = np.where(trail_is_home, b["p3_take_h"], b["p3_take_a"])
    lead_take = np.where(trail_is_home, b["p3_take_a"], b["p3_take_h"])
    trail_give = np.where(trail_is_home, b["p3_give_h"], b["p3_give_a"])
    lead_give = np.where(trail_is_home, b["p3_give_a"], b["p3_give_h"])
    b["trail_shot_share"] = trail_att / np.maximum(trail_att + lead_att, 1.0)
    b["trail_pressure"] = (trail_sog + 0.5 * trail_take) / np.maximum(b["p3_plays"], 1.0)
    b["lead_clear"] = (lead_take + 0.5 * lead_give) / np.maximum(b["p3_plays"], 1.0)
    b["trail_hits_minus_lead"] = trail_hits - lead_hits
    b["trail_turnover_net"] = (trail_take - trail_give) - (lead_take - lead_give)
    b["trail_sog_rate_p3"] = trail_sog / np.maximum(b["elapsed_s"] + 20.0, 20.0) * 60.0
    b["lead_sog_rate_p3"] = lead_sog / np.maximum(b["elapsed_s"] + 20.0, 20.0) * 60.0
    b["trail_sog_minus_lead_p3"] = b["trail_sog_rate_p3"] - b["lead_sog_rate_p3"]
    b["last_goal_is_trail"] = np.where(b["last_goal_side"] == "", -1.0,
                                       np.where(b["last_goal_side"] == b["trail_side"], 1.0, 0.0))
    b["total_rel"] = b["total"] - b["close_tot"]
    b["proj_close_x_late"] = np.exp(-np.abs(b["trail_logit_p_ml"])) * (1.0 - b["rem_n"])
    # trailing team schedule/luck features
    for src, dst in [("rest_h", "trail_rest"), ("b2b_h", "trail_b2b"),
                     ("three_in_four_h", "trail_three_in_four"), ("travel_km_h", "trail_travel_km"),
                     ("pdo10_h", "trail_pdo10"), ("shot_minus_goal_h", "trail_shot_minus_goal"),
                     ("rest_a", "lead_rest"), ("b2b_a", "lead_b2b"), ("pdo10_a", "lead_pdo10")]:
        if src not in b.columns:
            b[dst] = np.nan
            continue
        base = src[:-2]
        hcol, acol = base + "_h", base + "_a"
        if hcol in b.columns and acol in b.columns:
            b[dst] = np.where(trail_is_home, b[hcol], b[acol]) if dst.startswith("trail_") else \
                     np.where(trail_is_home, b[acol], b[hcol])
        else:
            b[dst] = b[src]
    b["trail_coach_pull_x_close"] = b["trail_coach_pull1_eb"] * np.exp(-np.abs(b["trail_logit_p_ml"]))
    b["trail_coach_pull_x_late"] = b["trail_coach_pull1_eb"] * (1.0 - b["rem_n"])
    b["trail_coach_fpr_x_late"] = (b["trail_coach_fpr_eb"] / 600.0) * (1.0 - b["rem_n"])
    keep = ["gid", "date", "season", "home", "away", "bin", "rem_s", "rem_n",
            "h_score", "a_score", "total", "margin", "abs_margin", "is_m1", "is_m2", "is_m3",
            "trail_side", "lead_side", "home_lead", "pull_start", "pull_event", "en_goal",
            "trail_goal_pulled", "other_goal", "p3_plays", "elapsed_s",
            "close_tot", "close_p_over", "close_p_ml", "logit_p_ml", "logit_p_over",
            "trail_logit_p_ml", "open_tot", "open_p_over",
            "trail_shot_share", "trail_pressure", "lead_clear", "trail_hits_minus_lead",
            "trail_turnover_net", "trail_sog_rate_p3", "lead_sog_rate_p3",
            "trail_sog_minus_lead_p3", "last_goal_age_min", "last_goal_is_trail", "total_rel",
            "proj_close_x_late",
            "trail_rest", "trail_b2b", "trail_three_in_four", "trail_travel_km",
            "trail_pdo10", "trail_shot_minus_goal", "lead_rest", "lead_b2b", "lead_pdo10",
            "trail_coach_pull1_eb", "trail_coach_pull2_eb", "trail_coach_pull3_eb",
            "trail_coach_fpr_eb", "trail_coach_pull_any_eb", "trail_coach_en_eb", "trail_coach_games",
            "lead_coach_pull1_eb", "lead_coach_pull2_eb", "lead_coach_fpr_eb",
            "lead_coach_en_eb", "lead_coach_games",
            "trail_coach_pull_x_close", "trail_coach_pull_x_late", "trail_coach_fpr_x_late"]
    keep = list(dict.fromkeys([c for c in keep if c in b.columns]))
    b = b[keep].copy()
    b.to_parquet(os.path.join(WORK, "state_features.parquet"), index=False)
    team_date.to_parquet(os.path.join(WORK, "team_date_coach_prior.parquet"), index=False)
    print("state_features", b.shape, "coach cov", round(float(b["trail_coach_pull1_eb"].notna().mean()), 4))
    print("risk", int(((b.abs_margin.between(1, 3)) & (b.rem_s <= 900)).sum()))


if __name__ == "__main__":
    main()
