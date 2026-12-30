#!/usr/bin/env python3
"""Pregame-knowable NBA filter grid for GB200-007 (minutes/role/rest/3-in-4/blowout).

Every mask is a boolean Series aligned to df. Missing values never satisfy a
condition unless the rule is explicitly a 'not X' contrast over non-null rows.
All features are known before the game starts (rest/minutes/role/spread/price/
market/side/home-away/prot). post-game fields (act_min, blowout20, game_margin)
are NOT used in any filter.
"""
import numpy as np
import pandas as pd


def _notna(df, c):
    return df[c].notna()


def build_variants(df):
    V = []

    def add(rule, family, mask):
        V.append({"rule": rule, "family": family, "mask": mask.fillna(False).astype(bool)})

    # --- baseline price sub-bands (reference partition) ---
    add("price 0.80-0.85", "price_baseline", df["price"] < 0.85)
    add("price 0.85-0.90", "price_baseline", (df["price"] >= 0.85) & (df["price"] < 0.90))
    add("price 0.90-0.95", "price_baseline", df["price"] >= 0.90)

    # --- rest / schedule ---
    add("b2b (team on back-to-back)", "rest", df["b2b"] == True)
    add("not b2b (rested team)", "rest", df["b2b"] == False)
    add("opp_b2b (opponent on back-to-back)", "rest", df["opp_b2b"] == True)
    add("opp not b2b (opponent rested)", "rest", df["opp_b2b"] == False)
    add("rest_days == 2", "rest", df["rest_days"] == 2)
    add("rest_days >= 3", "rest", df["rest_days"] >= 3)
    add("rest_days >= 4", "rest", df["rest_days"] >= 4)
    add("three_in_four (team 3 games in 4 days)", "rest", df["three_in_four"] == 1)
    add("not three_in_four (team not 3-in-4)", "rest", df["three_in_four"] == 0)
    add("four_in_six (team 4 games in 6 days)", "rest", df["four_in_six"] == 1)
    add("not four_in_six", "rest", df["four_in_six"] == 0)
    add("opp_three_in_four (opponent 3-in-4)", "rest", df["opp_three_in_four"] == 1)
    add("any_three_in_four (either team 3-in-4)", "rest", df["any_three_in_four"] == 1)
    add("three_in_four & b2b (rest_days==1)", "rest",
        (df["three_in_four"] == 1) & (df["rest_days"] == 1))
    add("three_in_four & rest_days==2", "rest",
        (df["three_in_four"] == 1) & (df["rest_days"] == 2))

    # --- minutes / role (player props; game-level rows are NaN -> False) ---
    for th in (20, 25, 28, 30, 32):
        add(f"base_l5_min >= {th}", "minutes_role", df["base_l5_min"] >= th)
    add("base_l5_min < 25", "minutes_role", df["base_l5_min"] < 25)
    add("base_l5_min < 20", "minutes_role", df["base_l5_min"] < 20)
    for th in (28, 30):
        add(f"base_l10_min >= {th}", "minutes_role", df["base_l10_min"] >= th)
    for th in (25, 28, 30):
        add(f"base_season_min >= {th}", "minutes_role", df["base_season_min"] >= th)
    add("min_trend (l5 - season) >= +3", "minutes_role", df["min_trend"] >= 3)
    add("min_trend (l5 - season) <= -3", "minutes_role", df["min_trend"] <= -3)
    add("min_trend (l5 - season) >= +5", "minutes_role", df["min_trend"] >= 5)
    add("min_trend (l5 - season) <= -5", "minutes_role", df["min_trend"] <= -5)
    add("base_start_rate_l10 == 1 (always starter)", "minutes_role",
        df["base_start_rate_l10"] == 1)
    add("base_start_rate_l10 >= 0.8", "minutes_role", df["base_start_rate_l10"] >= 0.8)
    add("base_start_rate_l10 <= 0.5", "minutes_role", df["base_start_rate_l10"] <= 0.5)
    add("base_start_rate_l10 == 0 (never started)", "minutes_role",
        df["base_start_rate_l10"] == 0)
    add("base_dnp_l5 >= 1 (recent DNP)", "minutes_role", df["base_dnp_l5"] >= 1)
    add("base_dnp_l5 == 0 (no recent DNP)", "minutes_role", df["base_dnp_l5"] == 0)
    add("base_n >= 10", "minutes_role", df["base_n"] >= 10)

    # --- market types ---
    add("player prop leg (is_prop)", "market", df["is_prop"] == True)
    add("game-level leg (not prop)", "market", df["is_prop"] == False)
    for mt in ("prop_pts", "prop_reb", "prop_ast", "prop_3pt", "prop_pra", "prop_stl",
               "spread", "total", "team_total"):
        add(f"mtype == {mt}", "market", df["mtype"] == mt)

    # --- pregame blowout risk (spread size) ---
    add("abs_spread <= 3", "blowout_risk", df["abs_spread"] <= 3)
    add("abs_spread >= 6", "blowout_risk", df["abs_spread"] >= 6)
    add("abs_spread >= 9", "blowout_risk", df["abs_spread"] >= 9)
    add("abs_spread >= 12", "blowout_risk", df["abs_spread"] >= 12)

    # --- context controls (pregame / placement-known) ---
    add("side == yes", "controls", df["side"] == "yes")
    add("side == no", "controls", df["side"] == "no")
    add("home_away == home", "controls", df["home_away"] == "home")
    add("home_away == away", "controls", df["home_away"] == "away")
    add("prot == True", "controls", df["prot"] == True)
    add("prot == False", "controls", df["prot"] == False)

    # --- lane-focused interactions: price band x core minutes/rest/blowout atoms ---
    bands = {
        "price 0.80-0.85": df["price"] < 0.85,
        "price 0.85-0.90": (df["price"] >= 0.85) & (df["price"] < 0.90),
        "price 0.90-0.95": df["price"] >= 0.90,
    }
    core = {
        "three_in_four": df["three_in_four"] == 1,
        "b2b": df["b2b"] == True,
        "rest_days>=3": df["rest_days"] >= 3,
        "base_l5_min>=28": df["base_l5_min"] >= 28,
        "base_l5_min<25": df["base_l5_min"] < 25,
        "base_start_rate_l10>=0.8": df["base_start_rate_l10"] >= 0.8,
        "base_start_rate_l10<=0.5": df["base_start_rate_l10"] <= 0.5,
        "abs_spread>=9": df["abs_spread"] >= 9,
        "base_dnp_l5>=1": df["base_dnp_l5"] >= 1,
        "min_trend<=-3": df["min_trend"] <= -3,
    }
    for bn, bm in bands.items():
        for cn, cm in core.items():
            add(f"{bn} & {cn}", "interaction_price_x_core", bm & cm)

    # --- mtype x core ---
    mt_core = {
        "b2b": df["b2b"] == True,
        "three_in_four": df["three_in_four"] == 1,
        "rest_days>=3": df["rest_days"] >= 3,
        "abs_spread>=9": df["abs_spread"] >= 9,
        "base_l5_min>=28": df["base_l5_min"] >= 28,
        "base_start_rate_l10>=0.8": df["base_start_rate_l10"] >= 0.8,
    }
    for mt in ("prop_pts", "prop_reb", "prop_ast", "prop_3pt"):
        for cn, cm in mt_core.items():
            add(f"{mt} & {cn}", "interaction_mtype_x_core", (df["mtype"] == mt) & cm)
    for mt in ("spread", "team_total"):
        for cn in ("b2b", "three_in_four"):
            add(f"{mt} & {cn}", "interaction_mtype_x_core", (df["mtype"] == mt) & mt_core[cn])
    for mt in ("spread", "total", "team_total"):
        add(f"{mt} & abs_spread>=9", "interaction_mtype_x_core",
            (df["mtype"] == mt) & (df["abs_spread"] >= 9))

    # --- role x rest / blowout interactions ---
    pairs = [
        ("base_start_rate_l10>=0.8 & b2b", (df["base_start_rate_l10"] >= 0.8) & (df["b2b"] == True)),
        ("base_start_rate_l10>=0.8 & three_in_four", (df["base_start_rate_l10"] >= 0.8) & (df["three_in_four"] == 1)),
        ("base_start_rate_l10>=0.8 & rest_days>=3", (df["base_start_rate_l10"] >= 0.8) & (df["rest_days"] >= 3)),
        ("base_l5_min>=30 & b2b", (df["base_l5_min"] >= 30) & (df["b2b"] == True)),
        ("base_l5_min>=30 & three_in_four", (df["base_l5_min"] >= 30) & (df["three_in_four"] == 1)),
        ("base_l5_min>=30 & rest_days>=3", (df["base_l5_min"] >= 30) & (df["rest_days"] >= 3)),
        ("base_l5_min>=30 & abs_spread>=9", (df["base_l5_min"] >= 30) & (df["abs_spread"] >= 9)),
        ("base_l5_min>=28 & abs_spread>=9", (df["base_l5_min"] >= 28) & (df["abs_spread"] >= 9)),
        ("base_start_rate_l10<=0.5 & abs_spread>=9", (df["base_start_rate_l10"] <= 0.5) & (df["abs_spread"] >= 9)),
        ("base_start_rate_l10>=0.8 & abs_spread<=3", (df["base_start_rate_l10"] >= 0.8) & (df["abs_spread"] <= 3)),
        ("base_l5_min<25 & abs_spread>=9", (df["base_l5_min"] < 25) & (df["abs_spread"] >= 9)),
        ("b2b & abs_spread>=9", (df["b2b"] == True) & (df["abs_spread"] >= 9)),
        ("three_in_four & abs_spread>=9", (df["three_in_four"] == 1) & (df["abs_spread"] >= 9)),
        ("opp_b2b & abs_spread>=9", (df["opp_b2b"] == True) & (df["abs_spread"] >= 9)),
        ("b2b & opp_b2b", (df["b2b"] == True) & (df["opp_b2b"] == True)),
        ("rested & opp_b2b", (df["b2b"] == False) & (df["opp_b2b"] == True)),
    ]
    for name, m in pairs:
        add(name, "interaction_role_x_rest_blowout", m)

    # --- blowout risk x prop types ---
    add("abs_spread>=9 & prop_pts", "interaction_blowout_x_prop", (df["abs_spread"] >= 9) & (df["mtype"] == "prop_pts"))
    add("abs_spread>=9 & prop_reb", "interaction_blowout_x_prop", (df["abs_spread"] >= 9) & (df["mtype"] == "prop_reb"))
    add("abs_spread>=9 & prop_ast", "interaction_blowout_x_prop", (df["abs_spread"] >= 9) & (df["mtype"] == "prop_ast"))
    add("abs_spread>=9 & prop_3pt", "interaction_blowout_x_prop", (df["abs_spread"] >= 9) & (df["mtype"] == "prop_3pt"))
    add("abs_spread>=12 & prop_pts", "interaction_blowout_x_prop", (df["abs_spread"] >= 12) & (df["mtype"] == "prop_pts"))
    add("abs_spread<=3 & prop_pts", "interaction_blowout_x_prop", (df["abs_spread"] <= 3) & (df["mtype"] == "prop_pts"))
    add("abs_spread>=9 & is_prop", "interaction_blowout_x_prop", (df["abs_spread"] >= 9) & (df["is_prop"] == True))

    return V
