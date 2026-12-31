#!/usr/bin/env python3
"""GB200-007-R2 new pregame-knowable NBA filter variants.

All masks use pregame-known features only (schedule density from the published
2026-27 NBA schedule, rest, minutes/role history, market type, price, spread,
side, home/away, prot). Post-game fields (act_min, blowout20, game_margin) are
never used in a filter.
"""
import numpy as np
import pandas as pd


def _ni(df, c):
    return df[c].notna()


def build_real_variants(d):
    V = []

    def add(rule, family, mask):
        m = mask.fillna(False).astype(bool) if hasattr(mask, "fillna") else pd.Series(mask, index=d.index).fillna(False).astype(bool)
        V.append({"rule": rule, "family": family, "mask": m})

    # ---------------- A. schedule density (team-level; props/spread/team_total) -------------
    add("three_in_five (team 3+ games in 5 days)", "schedule_density", d["three_in_five"] == 1)
    add("five_in_seven (team 5+ games in 7 days)", "schedule_density", d["five_in_seven"] == 1)
    add("four_in_seven (team 4+ games in 7 days)", "schedule_density", d["four_in_seven"] == 1)
    add("six_in_ten (team 6+ games in 10 days)", "schedule_density", d["six_in_ten"] == 1)
    add("next_short (team plays again next day)", "schedule_density", d["next_short"] == 1)
    add("next7_ge4 (team 4+ games in next 7 days)", "schedule_density", d["next7_ge4"] == 1)
    add("next4_ge3 (team 3+ games in next 4 days)", "schedule_density", d["next4_ge3"] == 1)
    add("road5_ge3 (team 3+ road games in last 5 days)", "schedule_density", d["road5_ge3"] == 1)
    add("away_streak_ge2 (2+ straight road games)", "schedule_density", d["away_streak_ge2"] == 1)
    add("b2b_road (back-to-back on road)", "schedule_density", d["b2b_road"] == 1)
    add("b2b_home (back-to-back at home)", "schedule_density", d["b2b_home"] == 1)
    add("rest_adv2 (team rest >= opp rest + 2)", "schedule_density", d["rest_adv2"] == 1)
    add("rest_disadv2 (team rest <= opp rest - 2)", "schedule_density", d["rest_disadv2"] == 1)
    add("rest_diff>=1 (team more rested than opp)", "schedule_density", d["rest_diff"] >= 1)
    add("rest_diff<=-1 (team less rested than opp)", "schedule_density", d["rest_diff"] <= -1)
    add("both_three_in_four (both teams 3-in-4)", "schedule_density", d["both_three_in_four"] == 1)
    add("team_b2b_opp_rested", "schedule_density", d["team_b2b_opp_rested"] == 1)
    add("opp_rested3 (opponent rest >=3 days)", "schedule_density", d["opp_rested3"] == 1)
    add("opp_four_in_five", "schedule_density", d["opp_four_in_five"] == 1)
    add("opp_next_short (opponent plays next day)", "schedule_density", d["opp_next_short"] == 1)
    add("three_in_four & opp_b2b", "schedule_density", (d["three_in_four"] == 1) & (d["opp_b2b_s"] == 1))
    add("three_in_five & b2b", "schedule_density", (d["three_in_five"] == 1) & (d["b2b_s"] == 1))
    add("away_streak_ge2 & b2b", "schedule_density", (d["away_streak_ge2"] == 1) & (d["b2b_s"] == 1))
    add("road5_ge3 & b2b", "schedule_density", (d["road5_ge3"] == 1) & (d["b2b_s"] == 1))
    add("next_short & three_in_four", "schedule_density", (d["next_short"] == 1) & (d["three_in_four"] == 1))
    add("next_short & b2b", "schedule_density", (d["next_short"] == 1) & (d["b2b_s"] == 1))
    add("next7_ge4 & three_in_four", "schedule_density", (d["next7_ge4"] == 1) & (d["three_in_four"] == 1))
    add("five_in_seven & b2b", "schedule_density", (d["five_in_seven"] == 1) & (d["b2b_s"] == 1))
    add("not b2b & next_short", "schedule_density", (d["b2b_s"] == 0) & (d["next_short"] == 1))
    add("away_streak_ge2 & rest>=3", "schedule_density", (d["away_streak_ge2"] == 1) & (d["rest_s"] >= 3))

    # ---------------- A2. game-level density (all rows incl totals) -------------------------
    add("game any_b2b (either team b2b)", "schedule_game_density", d["game_any_b2b_s"] == 1)
    add("game any_three_in_five (either team 3-in-5)", "schedule_game_density", d["game_any_three_in_five"] == 1)
    add("game any_four_in_six (either team 4-in-6)", "schedule_game_density", d["game_any_four_in_six"] == 1)
    add("game any_next_short", "schedule_game_density", d["game_any_next_short"] == 1)
    add("game any_next7_ge4", "schedule_game_density", d["game_any_next7_ge4"] == 1)
    add("game both_next7_ge4", "schedule_game_density", d["game_both_next7_ge4"] == 1)
    add("game any_b2b_road", "schedule_game_density", d["game_any_b2b_road"] == 1)
    add("game both_three_in_four", "schedule_game_density", d["game_both_three_in_four"] == 1)

    # ---------------- B. minutes / role new derived features --------------------------------
    l5, l10, sea = d["base_l5_min"], d["base_l10_min"], d["base_season_min"]
    add("base_l5_min in [20,25)", "minutes_role_r2", (l5 >= 20) & (l5 < 25))
    add("base_l5_min in [25,28)", "minutes_role_r2", (l5 >= 25) & (l5 < 28))
    add("base_l5_min in [28,30)", "minutes_role_r2", (l5 >= 28) & (l5 < 30))
    add("base_l5_min in [30,33)", "minutes_role_r2", (l5 >= 30) & (l5 < 33))
    add("base_l5_min >= 33", "minutes_role_r2", l5 >= 33)
    add("base_l10_min < 24", "minutes_role_r2", l10 < 24)
    add("base_l10_min in [24,28)", "minutes_role_r2", (l10 >= 24) & (l10 < 28))
    add("base_l10_min >= 32", "minutes_role_r2", l10 >= 32)
    add("base_season_min < 20", "minutes_role_r2", sea < 20)
    add("base_season_min in [20,25)", "minutes_role_r2", (sea >= 20) & (sea < 25))
    add("base_season_min in [25,28)", "minutes_role_r2", (sea >= 25) & (sea < 28))
    add("min_accel (l5-l10) >= 2", "minutes_role_r2", d["min_accel"] >= 2)
    add("min_accel (l5-l10) <= -2", "minutes_role_r2", d["min_accel"] <= -2)
    add("min_accel (l5-l10) >= 4", "minutes_role_r2", d["min_accel"] >= 4)
    add("min_accel (l5-l10) <= -4", "minutes_role_r2", d["min_accel"] <= -4)
    add("min_trend_l10 (l10-season) >= 3", "minutes_role_r2", d["min_trend_l10"] >= 3)
    add("min_trend_l10 (l10-season) <= -3", "minutes_role_r2", d["min_trend_l10"] <= -3)
    add("min_abs_shift |l5-season| >= 5", "minutes_role_r2", d["min_abs_shift"] >= 5)
    add("min_abs_shift |l5-season| >= 8", "minutes_role_r2", d["min_abs_shift"] >= 8)
    add("min_ratio l5/season >= 1.15", "minutes_role_r2", d["min_ratio"] >= 1.15)
    add("min_ratio l5/season <= 0.85", "minutes_role_r2", d["min_ratio"] <= 0.85)
    add("base_n <= 5 (tiny history sample)", "minutes_role_r2", d["base_n"] <= 5)
    add("base_n in (5,10)", "minutes_role_r2", (d["base_n"] > 5) & (d["base_n"] < 10))
    add("base_n >= 15", "minutes_role_r2", d["base_n"] >= 15)
    sr = d["base_start_rate_l10"]
    add("start_rate in (0,0.5] strict", "minutes_role_r2", (sr > 0) & (sr <= 0.5))
    add("start_rate in (0.5,0.8) strict", "minutes_role_r2", (sr > 0.5) & (sr < 0.8))
    add("stable starter: start>=0.8 & l5>=28", "minutes_role_r2", (sr >= 0.8) & (l5 >= 28))
    add("starter low minutes: start>=0.8 & l5<25", "minutes_role_r2", (sr >= 0.8) & (l5 < 25))
    add("bench high minutes: start<=0.5 & l5>=25", "minutes_role_r2", (sr <= 0.5) & (l5 >= 25))
    add("bench low minutes: start<=0.5 & l5<25", "minutes_role_r2", (sr <= 0.5) & (l5 < 25))
    add("no recent DNP & l5>=28", "minutes_role_r2", (d["base_dnp_l5"] == 0) & (l5 >= 28))
    add("recent DNP & l5<25", "minutes_role_r2", (d["base_dnp_l5"] >= 1) & (l5 < 25))
    add("recent DNP & start<=0.5", "minutes_role_r2", (d["base_dnp_l5"] >= 1) & (sr <= 0.5))
    add("no recent DNP & start<=0.5", "minutes_role_r2", (d["base_dnp_l5"] == 0) & (sr <= 0.5))
    add("min_accel<=-2 & start>=0.8", "minutes_role_r2", (d["min_accel"] <= -2) & (sr >= 0.8))
    add("min_accel>=2 & start<=0.5", "minutes_role_r2", (d["min_accel"] >= 2) & (sr <= 0.5))

    # ---------------- C. price sub-bands x new role / schedule ------------------------------
    prow = d["price"]
    pb = {
        "P0803": (prow >= 0.80) & (prow < 0.83),
        "P83085": (prow >= 0.83) & (prow < 0.85),
        "P08085": (prow >= 0.80) & (prow < 0.85),
        "P8588": (prow >= 0.85) & (prow < 0.88),
        "P8890": (prow >= 0.88) & (prow < 0.90),
        "P9093": (prow >= 0.90) & (prow < 0.93),
        "P9395": (prow >= 0.93) & (prow < 0.95),
        "P9095": (prow >= 0.90) & (prow < 0.95),
    }
    sr_le05 = sr <= 0.5
    l5_lt25 = l5 < 25
    l5_ge30 = l5 >= 30
    stable_star = (sr >= 0.8) & (l5 >= 28)
    add("P0803 & start_rate<=0.5", "price_x_role_r2", pb["P0803"] & sr_le05)
    add("P83085 & start_rate<=0.5", "price_x_role_r2", pb["P83085"] & sr_le05)
    add("P0803 & base_l5_min<25", "price_x_role_r2", pb["P0803"] & l5_lt25)
    add("P83085 & base_l5_min<25", "price_x_role_r2", pb["P83085"] & l5_lt25)
    add("P8588 & base_l5_min<25", "price_x_role_r2", pb["P8588"] & l5_lt25)
    add("P08085 & (start<=0.5 & l5<25) double-low role", "price_x_role_r2", pb["P08085"] & sr_le05 & l5_lt25)
    add("P08085 & dnp_l5>=1", "price_x_role_r2", pb["P08085"] & (d["base_dnp_l5"] >= 1))
    add("P08085 & min_accel<=-2", "price_x_role_r2", pb["P08085"] & (d["min_accel"] <= -2))
    add("P08085 & base_n<=5", "price_x_role_r2", pb["P08085"] & (d["base_n"] <= 5))
    add("P08085 & start_rate in (0,0.5] strict", "price_x_role_r2", pb["P08085"] & (sr > 0) & (sr <= 0.5))
    add("P8588 & start_rate<=0.5", "price_x_role_r2", pb["P8588"] & sr_le05)
    add("P8890 & start_rate<=0.5", "price_x_role_r2", pb["P8890"] & sr_le05)
    add("P9093 & start_rate<=0.5", "price_x_role_r2", pb["P9093"] & sr_le05)
    add("P9395 & start_rate<=0.5", "price_x_role_r2", pb["P9395"] & sr_le05)
    add("P8588 & base_l5_min>=30", "price_x_role_r2", pb["P8588"] & l5_ge30)
    add("P9093 & base_l5_min>=30", "price_x_role_r2", pb["P9093"] & l5_ge30)
    add("P9395 & base_l5_min>=30", "price_x_role_r2", pb["P9395"] & l5_ge30)
    add("P9093 & stable_starter (start>=0.8 & l5>=28)", "price_x_role_r2", pb["P9093"] & stable_star)
    add("P9395 & stable_starter (start>=0.8 & l5>=28)", "price_x_role_r2", pb["P9395"] & stable_star)
    add("P08085 & three_in_five", "price_x_role_r2", pb["P08085"] & (d["three_in_five"] == 1))
    add("P08085 & b2b_road", "price_x_role_r2", pb["P08085"] & (d["b2b_road"] == 1))
    add("P08085 & next_short", "price_x_role_r2", pb["P08085"] & (d["next_short"] == 1))
    add("P08085 & rest_adv2", "price_x_role_r2", pb["P08085"] & (d["rest_adv2"] == 1))
    add("P8588 & three_in_five", "price_x_role_r2", pb["P8588"] & (d["three_in_five"] == 1))
    add("P9095 & three_in_five", "price_x_role_r2", pb["P9095"] & (d["three_in_five"] == 1))

    # ---------------- D. market type x new role / schedule ---------------------------------
    mt = d["mtype"]
    for p in ("prop_pts", "prop_ast", "prop_reb", "prop_3pt", "prop_pra"):
        add(f"{p} & start_rate<=0.5", "mtype_x_role_r2", (mt == p) & sr_le05)
        add(f"{p} & base_l5_min<25", "mtype_x_role_r2", (mt == p) & l5_lt25)
        add(f"{p} & min_accel<=-2", "mtype_x_role_r2", (mt == p) & (d["min_accel"] <= -2))
        add(f"{p} & dnp_l5>=1", "mtype_x_role_r2", (mt == p) & (d["base_dnp_l5"] >= 1))
        add(f"{p} & three_in_five", "mtype_x_role_r2", (mt == p) & (d["three_in_five"] == 1))
        add(f"{p} & b2b_road", "mtype_x_role_r2", (mt == p) & (d["b2b_road"] == 1))
        add(f"{p} & next_short", "mtype_x_role_r2", (mt == p) & (d["next_short"] == 1))
        add(f"{p} & rest_adv2", "mtype_x_role_r2", (mt == p) & (d["rest_adv2"] == 1))
    isp = d["is_prop"] == True
    add("all props & start_rate<=0.5", "mtype_x_role_r2", isp & sr_le05)
    add("all props & base_l5_min<25", "mtype_x_role_r2", isp & l5_lt25)
    add("all props & three_in_five", "mtype_x_role_r2", isp & (d["three_in_five"] == 1))
    add("all props & five_in_seven", "mtype_x_role_r2", isp & (d["five_in_seven"] == 1))
    add("all props & next_short", "mtype_x_role_r2", isp & (d["next_short"] == 1))
    add("all props & b2b_road", "mtype_x_role_r2", isp & (d["b2b_road"] == 1))
    add("all props & rest_adv2", "mtype_x_role_r2", isp & (d["rest_adv2"] == 1))
    add("game lines (not prop) & three_in_five", "mtype_x_role_r2", (~isp) & (d["three_in_five"] == 1))
    add("game lines (not prop) & next_short", "mtype_x_role_r2", (~isp) & (d["next_short"] == 1))
    add("game lines (not prop) & rest_adv2", "mtype_x_role_r2", (~isp) & (d["rest_adv2"] == 1))
    add("game lines (not prop) & b2b_road", "mtype_x_role_r2", (~isp) & (d["b2b_road"] == 1))
    add("spread & three_in_five", "mtype_x_role_r2", (mt == "spread") & (d["three_in_five"] == 1))
    add("spread & next_short", "mtype_x_role_r2", (mt == "spread") & (d["next_short"] == 1))
    add("spread & rest_adv2", "mtype_x_role_r2", (mt == "spread") & (d["rest_adv2"] == 1))
    add("total & game any_three_in_five", "mtype_x_role_r2", (mt == "total") & (d["game_any_three_in_five"] == 1))
    add("total & game any_next_short", "mtype_x_role_r2", (mt == "total") & (d["game_any_next_short"] == 1))
    add("total & game both_b2b", "mtype_x_role_r2", (mt == "total") & (d["game_both_b2b_s"] == 1))
    add("team_total & three_in_five", "mtype_x_role_r2", (mt == "team_total") & (d["three_in_five"] == 1))
    add("team_total & b2b_road", "mtype_x_role_r2", (mt == "team_total") & (d["b2b_road"] == 1))

    # ---------------- E. blowout risk new bins x role / props ------------------------------
    sp = d["abs_spread"]
    add("abs_spread <= 2", "blowout_r2", sp <= 2)
    add("abs_spread in (3,6)", "blowout_r2", (sp > 3) & (sp < 6))
    add("abs_spread in [6,9)", "blowout_r2", (sp >= 6) & (sp < 9))
    add("abs_spread in [9,12)", "blowout_r2", (sp >= 9) & (sp < 12))
    add("abs_spread >= 14", "blowout_r2", sp >= 14)
    add("abs_spread <= 4", "blowout_r2", sp <= 4)
    add("abs_spread [9,12) & prop_pts", "blowout_r2", (sp >= 9) & (sp < 12) & (mt == "prop_pts"))
    add("abs_spread >= 14 & prop_pts", "blowout_r2", (sp >= 14) & (mt == "prop_pts"))
    add("abs_spread [9,12) & prop_ast", "blowout_r2", (sp >= 9) & (sp < 12) & (mt == "prop_ast"))
    add("abs_spread >= 9 & base_l5_min<25", "blowout_r2", (sp >= 9) & l5_lt25)
    add("abs_spread >= 9 & start_rate<=0.5", "blowout_r2", (sp >= 9) & sr_le05)
    add("abs_spread >= 9 & three_in_five", "blowout_r2", (sp >= 9) & (d["three_in_five"] == 1))
    add("abs_spread >= 9 & b2b_road", "blowout_r2", (sp >= 9) & (d["b2b_road"] == 1))
    add("abs_spread >= 9 & rest_adv2", "blowout_r2", (sp >= 9) & (d["rest_adv2"] == 1))
    add("abs_spread in [6,12) & prop_pts", "blowout_r2", (sp >= 6) & (sp < 12) & (mt == "prop_pts"))
    add("abs_spread <= 4 & base_l5_min<25", "blowout_r2", (sp <= 4) & l5_lt25)
    add("abs_spread <= 4 & prop_pts", "blowout_r2", (sp <= 4) & (mt == "prop_pts"))
    add("abs_spread >= 12 & start_rate<=0.5", "blowout_r2", (sp >= 12) & sr_le05)
    add("abs_spread >= 12 & base_l5_min<25", "blowout_r2", (sp >= 12) & l5_lt25)

    # ---------------- F. R1-candidate red-team composites (new masks) -----------------------
    tif = d["three_in_four"] == 1
    rd2 = d["rest_days"] == 2
    pts_ast = mt.isin(["prop_pts", "prop_ast"])
    add("RT: price<0.85 & low role (start<=0.5 or l5<25)", "redteam_composite_r2",
        (prow < 0.85) & (sr_le05 | l5_lt25))
    add("RT: price<0.85 & start<=0.5 & l5<25 & prop", "redteam_composite_r2",
        (prow < 0.85) & sr_le05 & l5_lt25 & isp)
    add("RT: price<0.85 & low role & game line", "redteam_composite_r2",
        (prow < 0.85) & (sr_le05 | l5_lt25) & (~isp))
    add("RT: price<0.85 & l5<25 & pts/ast", "redteam_composite_r2",
        (prow < 0.85) & l5_lt25 & pts_ast)
    add("RT: price<0.85 & start<=0.5 & pts/ast", "redteam_composite_r2",
        (prow < 0.85) & sr_le05 & pts_ast)
    add("RT: three_in_four & rest2 & props", "redteam_composite_r2", tif & rd2 & isp)
    add("RT: three_in_four & rest2 & game lines", "redteam_composite_r2", tif & rd2 & (~isp))
    add("RT: three_in_four & rest2 & pts/ast", "redteam_composite_r2", tif & rd2 & pts_ast)
    add("RT: three_in_four & rest2 & not pts/ast", "redteam_composite_r2", tif & rd2 & (~pts_ast))
    add("RT: min_trend>=5 & props", "redteam_composite_r2", (d["min_trend"] >= 5) & isp)
    add("RT: min_trend>=5 & game lines", "redteam_composite_r2", (d["min_trend"] >= 5) & (~isp))
    add("RT: start_rate<=0.5 & not pts/ast", "redteam_composite_r2", sr_le05 & (~pts_ast))
    add("RT: prot & pts/ast", "redteam_composite_r2", (d["prot"] == True) & pts_ast)
    add("RT: prot & not pts/ast", "redteam_composite_r2", (d["prot"] == True) & (~pts_ast))
    add("RT: prot & three_in_four", "redteam_composite_r2", (d["prot"] == True) & tif)
    add("RT: prot & price<0.85", "redteam_composite_r2", (d["prot"] == True) & (prow < 0.85))

    return V


def build_kalshi_variants(d):
    V = []

    def add(rule, family, mask):
        m = mask.fillna(False).astype(bool) if hasattr(mask, "fillna") else pd.Series(mask, index=d.index).fillna(False).astype(bool)
        V.append({"rule": rule, "family": family, "mask": m})

    sf = d["stat_family"].astype(str)
    is_prop = sf.isin(["PTS", "REB", "AST", "3PM"])
    is_spread = sf == "Spread"
    is_total = sf == "Total"
    d["_prop"] = is_prop

    # team-left features (team-known rows: props + team-side spreads)
    add("K: b2b", "kalshi_rest", d["b2b_s"] == 1)
    add("K: three_in_four", "kalshi_rest", d["three_in_four"] == 1)
    add("K: four_in_six", "kalshi_rest", d["four_in_six"] == 1)
    add("K: three_in_five", "kalshi_rest", d["three_in_five"] == 1)
    add("K: five_in_seven", "kalshi_rest", d["five_in_seven"] == 1)
    add("K: next_short", "kalshi_rest", d["next_short"] == 1)
    add("K: next7_ge4", "kalshi_rest", d["next7_ge4"] == 1)
    add("K: road5_ge3", "kalshi_rest", d["road5_ge3"] == 1)
    add("K: away_streak_ge2", "kalshi_rest", d["away_streak_ge2"] == 1)
    add("K: b2b_road", "kalshi_rest", d["b2b_road"] == 1)
    add("K: rest_adv2", "kalshi_rest", d["rest_adv2"] == 1)
    add("K: rest_disadv2", "kalshi_rest", d["rest_disadv2"] == 1)
    add("K: rest_diff>=1", "kalshi_rest", d["rest_diff"] >= 1)
    add("K: rest_diff<=-1", "kalshi_rest", d["rest_diff"] <= -1)
    add("K: both_three_in_four", "kalshi_rest", d["both_three_in_four"] == 1)
    add("K: team_b2b_opp_rested", "kalshi_rest", d["team_b2b_opp_rested"] == 1)
    add("K: opp_rested3", "kalshi_rest", d["opp_rested3"] == 1)
    add("K: opp_b2b", "kalshi_rest", d["opp_b2b_s"] == 1)
    add("K: opp_three_in_four", "kalshi_rest", d["opp_three_in_four"] == 1)
    add("K: rest_s>=3", "kalshi_rest", d["rest_s"] >= 3)

    add("K game: any_b2b", "kalshi_game_rest", d["game_any_b2b_s"] == 1)
    add("K game: both_b2b", "kalshi_game_rest", d["game_both_b2b_s"] == 1)
    add("K game: any_three_in_four", "kalshi_game_rest", d["game_any_three_in_four"] == 1)
    add("K game: both_three_in_four", "kalshi_game_rest", d["game_both_three_in_four"] == 1)
    add("K game: any_three_in_five", "kalshi_game_rest", d["game_any_three_in_five"] == 1)
    add("K game: any_four_in_six", "kalshi_game_rest", d["game_any_four_in_six"] == 1)
    add("K game: any_next_short", "kalshi_game_rest", d["game_any_next_short"] == 1)
    add("K game: any_next7_ge4", "kalshi_game_rest", d["game_any_next7_ge4"] == 1)
    add("K game: any_b2b_road", "kalshi_game_rest", d["game_any_b2b_road"] == 1)

    add("K props & b2b", "kalshi_mtype_rest", is_prop & (d["b2b_s"] == 1))
    add("K props & three_in_four", "kalshi_mtype_rest", is_prop & (d["three_in_four"] == 1))
    add("K props & three_in_five", "kalshi_mtype_rest", is_prop & (d["three_in_five"] == 1))
    add("K props & rest_adv2", "kalshi_mtype_rest", is_prop & (d["rest_adv2"] == 1))
    add("K props & b2b_road", "kalshi_mtype_rest", is_prop & (d["b2b_road"] == 1))
    add("K props & five_in_seven", "kalshi_mtype_rest", is_prop & (d["five_in_seven"] == 1))
    add("K spread & b2b", "kalshi_mtype_rest", is_spread & (d["b2b_s"] == 1))
    add("K spread & three_in_four", "kalshi_mtype_rest", is_spread & (d["three_in_four"] == 1))
    add("K spread & three_in_five", "kalshi_mtype_rest", is_spread & (d["three_in_five"] == 1))
    add("K spread & rest_adv2", "kalshi_mtype_rest", is_spread & (d["rest_adv2"] == 1))
    for fam in ("PTS", "REB", "AST", "3PM"):
        add(f"K {fam} & b2b", "kalshi_mtype_rest", (sf == fam) & (d["b2b_s"] == 1))
        add(f"K {fam} & three_in_four", "kalshi_mtype_rest", (sf == fam) & (d["three_in_four"] == 1))
    add("K side=no & b2b", "kalshi_side_rest", (d["side"] == "no") & (d["b2b_s"] == 1))
    add("K side=no & three_in_four", "kalshi_side_rest", (d["side"] == "no") & (d["three_in_four"] == 1))
    add("K side=yes & b2b", "kalshi_side_rest", (d["side"] == "yes") & (d["b2b_s"] == 1))
    add("K side=yes & three_in_four", "kalshi_side_rest", (d["side"] == "yes") & (d["three_in_four"] == 1))
    add("K total & game any_b2b", "kalshi_game_rest", is_total & (d["game_any_b2b_s"] == 1))
    add("K total & game both_b2b", "kalshi_game_rest", is_total & (d["game_both_b2b_s"] == 1))
    add("K total & game any_three_in_four", "kalshi_game_rest", is_total & (d["game_any_three_in_four"] == 1))
    add("K total & game any_three_in_five", "kalshi_game_rest", is_total & (d["game_any_three_in_five"] == 1))
    add("K ask>=0.90 & b2b", "kalshi_price_rest", (d["ask"] >= 0.90) & (d["b2b_s"] == 1))
    add("K ask>=0.90 & three_in_four", "kalshi_price_rest", (d["ask"] >= 0.90) & (d["three_in_four"] == 1))
    add("K ask<0.90 & b2b", "kalshi_price_rest", (d["ask"] < 0.90) & (d["b2b_s"] == 1))
    add("K ask<0.90 & three_in_four", "kalshi_price_rest", (d["ask"] < 0.90) & (d["three_in_four"] == 1))
    add("K quote<60m & b2b", "kalshi_quote_rest", (d["quote_minutes_before_start"] < 60) & (d["b2b_s"] == 1))
    add("K quote<60m & three_in_four", "kalshi_quote_rest", (d["quote_minutes_before_start"] < 60) & (d["three_in_four"] == 1))
    return V
