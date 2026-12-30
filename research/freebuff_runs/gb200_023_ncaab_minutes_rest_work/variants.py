#!/usr/bin/env python3
"""Pregame-knowable NCAAB filter grid for GB200-023.

Every mask is a boolean Series aligned to df. Missing values never satisfy a
condition. post-game fields (actual margin, blowout20, game_total) are NOT used
in any filter. All features are known before tip:
  - rest/back-to-back/three-in-four/four-in-six and opponent rest (schedule)
  - team-level minutes/role proxies from PRIOR games (player_box)
  - pregame strength/blowout proxies from PRIOR results (prior margin/total)
  - market/ticker fields known at placement (price, market, side, spread/total line)
"""
import numpy as np
import pandas as pd


def _col(df, c):
    return df[c] if c in df.columns else pd.Series(np.nan, index=df.index)


def build_variants(df, universe="real"):
    V = []

    def add(rule, family, mask):
        if not isinstance(mask, pd.Series):
            mask = pd.Series(mask, index=df.index)
        V.append({"rule": rule, "family": family, "mask": mask.fillna(False).astype(bool)})

    # ---------------- baselines / market context ----------------
    add("price 0.80-0.85", "price_baseline", df["price"] < 0.85)
    add("price 0.85-0.90", "price_baseline", (df["price"] >= 0.85) & (df["price"] < 0.90))
    add("price 0.90-0.95", "price_baseline", df["price"] >= 0.90)

    if "mkt" in df.columns:
        add("market == total", "market", df["mkt"] == "total")
        add("market == spread", "market", df["mkt"] == "spread")
        add("market == moneyline", "market", df["mkt"] == "moneyline")
    if "side" in df.columns:
        add("side == yes", "market", df["side"] == "yes")
        add("side == no", "market", df["side"] == "no")
    if "live_flag" in df.columns:
        add("live leg (placed after start)", "market", df["live_flag"] == True)
        add("pregame leg (not live)", "market", df["live_flag"] == False)
    if "period" in df.columns and df["period"].nunique() > 1:
        add("period == full game", "market", df["period"] == "full")
    if "quote_minutes_before_start" in df.columns:
        q = df["quote_minutes_before_start"]
        add("quote <= 30 min before start", "market", q <= 30)
        add("quote <= 60 min before start", "market", q <= 60)
        add("quote >= 180 min before start", "market", q >= 180)
    if "neutral_site" in df.columns:
        add("neutral site", "context", df["neutral_site"] == True)
        add("not neutral site", "context", df["neutral_site"] == False)
    if "conference_competition" in df.columns:
        add("conference game", "context", df["conference_competition"] == True)
        add("non-conference game", "context", df["conference_competition"] == False)

    # ---------------- rest / schedule ----------------
    for col, label in [("fav_b2b", "fav b2b"), ("dog_b2b", "dog b2b"),
                       ("any_b2b", "either team b2b"), ("both_b2b", "both teams b2b")]:
        s = _col(df, col)
        add(f"{label}", "rest", s == 1)
    for col, label in [("fav_rest_days", "fav rest_days"), ("dog_rest_days", "dog rest_days")]:
        s = _col(df, col)
        add(f"{label} <= 2", "rest", s <= 2)
        add(f"{label} >= 4", "rest", s >= 4)
    rd = _col(df, "rest_diff_fav_minus_dog")
    add("rest edge fav >= +2 days", "rest", rd >= 2)
    add("rest edge fav <= -2 days", "rest", rd <= -2)
    add("rest equal (fav == dog)", "rest", rd == 0)

    for col, label in [("fav_three_in_four", "fav three-in-four"),
                       ("dog_three_in_four", "dog three-in-four"),
                       ("any_three_in_four", "either team three-in-four"),
                       ("both_three_in_four", "both teams three-in-four")]:
        s = _col(df, col)
        add(label, "rest", s == 1)
    for col, label in [("fav_four_in_six", "fav four-in-six"),
                       ("any_four_in_six", "either team four-in-six")]:
        s = _col(df, col)
        add(label, "rest", s == 1)
    # 3+ games in last 7 days (team-level, pregame)
    if "games_last_7_home" in df.columns:
        h7 = _col(df, "games_last_7_home")
        a7 = _col(df, "games_last_7_away")
        add("either team >=3 games in last 7d", "rest", (h7 >= 3) | (a7 >= 3))
        add("both teams >=3 games in last 7d", "rest", (h7 >= 3) & (a7 >= 3))
    if "games_last_14_home" in df.columns:
        h14 = _col(df, "games_last_14_home")
        a14 = _col(df, "games_last_14_away")
        add("either team >=5 games in last 14d", "rest", (h14 >= 5) | (a14 >= 5))

    # subject-team rest (team legs only)
    if "subject_team" in df.columns:
        known = df["subject_team"].notna()
        sb = _col(df, "subj_b2b")
        add("subject team b2b", "rest", known & (sb == 1))
        sr = _col(df, "subj_rest_days")
        add("subject rest_days <= 2", "rest", known & (sr <= 2))
        add("subject rest_days >= 4", "rest", known & (sr >= 4))
        s3 = _col(df, "subj_three_in_four")
        add("subject team three-in-four", "rest", known & (s3 == 1))
        s4 = _col(df, "subj_four_in_six")
        add("subject team four-in-six", "rest", known & (s4 == 1))
        s_opp_rest = _col(df, "subj_opp_rest_days")
        s_adv = sr - s_opp_rest
        add("subject rest edge >= +2 days", "rest", known & (s_adv >= 2))
        add("subject rest edge <= -2 days", "rest", known & (s_adv <= -2))
        if "subject_is_fav" in df.columns:
            add("subject team is pregame favorite", "role_market", known & (df["subject_is_fav"] == True))
            add("subject team is pregame underdog", "role_market", known & (df["subject_is_fav"] == False))

    # ---------------- pregame blowout / pace proxies ----------------
    eb = _col(df, "expected_blowout")
    add("expected blowout proxy <= 3", "blowout_risk", eb <= 3)
    add("expected blowout proxy >= 6", "blowout_risk", eb >= 6)
    add("expected blowout proxy >= 9", "blowout_risk", eb >= 9)
    add("expected blowout proxy >= 12", "blowout_risk", eb >= 12)
    add("expected blowout proxy >= 15", "blowout_risk", eb >= 15)
    et = _col(df, "expected_total")
    add("expected total proxy >= 155", "blowout_risk", et >= 155)
    add("expected total proxy >= 160", "blowout_risk", et >= 160)
    add("expected total proxy <= 140", "blowout_risk", et <= 140)
    # ticker line magnitude (known at placement)
    sl = _col(df, "spread_line")
    add("spread leg line >= 10", "blowout_risk", sl >= 10)
    add("spread leg line >= 15", "blowout_risk", sl >= 15)
    add("spread leg line >= 20", "blowout_risk", sl >= 20)
    tl = _col(df, "total_line")
    add("total leg line >= 150", "blowout_risk", tl >= 150)
    add("total leg line >= 160", "blowout_risk", tl >= 160)
    add("total leg line <= 130", "blowout_risk", tl <= 130)

    # ---------------- minutes / role (team-level prior-game proxies) ----------------
    fss = _col(df, "fav_starter_share_l5")
    add("fav starter minutes share l5 >= 0.65", "minutes_role", fss >= 0.65)
    add("fav starter minutes share l5 >= 0.70", "minutes_role", fss >= 0.70)
    add("fav starter minutes share l5 <= 0.60", "minutes_role", fss <= 0.60)
    dss = _col(df, "dog_starter_share_l5")
    add("dog starter minutes share l5 >= 0.65", "minutes_role", dss >= 0.65)
    add("dog starter minutes share l5 <= 0.60", "minutes_role", dss <= 0.60)
    ass = _col(df, "avg_starter_share_l5")
    add("avg starter minutes share l5 >= 0.68", "minutes_role", ass >= 0.68)
    add("avg starter minutes share l5 <= 0.62", "minutes_role", ass <= 0.62)
    fd = _col(df, "fav_depth_l5")
    add("fav rotation depth l5 >= 11", "minutes_role", fd >= 11)
    add("fav rotation depth l5 <= 9.5", "minutes_role", fd <= 9.5)
    ad = _col(df, "avg_depth_l5")
    add("avg rotation depth l5 >= 11", "minutes_role", ad >= 11)
    add("avg rotation depth l5 <= 10", "minutes_role", ad <= 10)
    fstd = _col(df, "fav_starter_std_l5")
    add("fav starter-share volatility l5 >= 0.04", "minutes_role", fstd >= 0.04)
    add("fav starter-share volatility l5 <= 0.02", "minutes_role", fstd <= 0.02)
    aca = _col(df, "any_core_absent")
    add("any team core player absent in prior game", "minutes_role", aca == 1)
    add("no core player absent in prior game", "minutes_role", aca == 0)
    add("fav core player absent in prior game", "minutes_role", _col(df, "fav_any_core_absent") == 1)
    add("dog core player absent in prior game", "minutes_role", _col(df, "dog_any_core_absent") == 1)
    add("any team star absent in prior game", "minutes_role", _col(df, "any_star_absent") == 1)
    fc = _col(df, "fav_continuity")
    add("fav rotation continuity < 0.90", "minutes_role", fc < 0.90)
    mc = _col(df, "min_continuity")
    add("min team rotation continuity < 0.85", "minutes_role", mc < 0.85)

    if "subject_team" in df.columns:
        known = df["subject_team"].notna()
        sss = _col(df, "subj_role_starter_share_l5")
        add("subject starter minutes share l5 >= 0.65", "minutes_role", known & (sss >= 0.65))
        add("subject starter minutes share l5 <= 0.60", "minutes_role", known & (sss <= 0.60))
        add("subject core player absent in prior game", "minutes_role",
            known & (_col(df, "subj_any_core_absent_prev") == 1))
        add("subject rotation continuity < 0.85", "minutes_role",
            known & (_col(df, "subj_continuity_prev") < 0.85))
        add("subject starter-share volatility l5 >= 0.04", "minutes_role",
            known & (_col(df, "subj_role_starter_share_std_l5") >= 0.04))

    # ---------------- lane-focused interactions ----------------
    bands = {
        "price 0.80-0.85": df["price"] < 0.85,
        "price 0.85-0.90": (df["price"] >= 0.85) & (df["price"] < 0.90),
        "price 0.90-0.95": df["price"] >= 0.90,
    }
    atoms = {
        "expected_blowout>=9": eb >= 9,
        "expected_blowout>=12": eb >= 12,
        "fav_starter_share_l5>=0.65": fss >= 0.65,
        "fav_starter_share_l5<=0.60": fss <= 0.60,
        "any_core_absent": aca == 1,
        "rest_diff>=2": rd >= 2,
        "subject_is_fav": (_col(df, "subject_team").notna() & (df.get("subject_is_fav", pd.Series(False, index=df.index)) == True)),
        "spread_line>=15": sl >= 15,
        "total_line>=150": tl >= 150,
    }
    for bn, bm in bands.items():
        for an, am in atoms.items():
            add(f"{bn} & {an}", "interaction_price_x_lane", bm & am)

    if "mkt" in df.columns:
        mkt = df["mkt"]
        add("total & any_core_absent", "interaction_market_x_lane", (mkt == "total") & (aca == 1))
        add("total & expected_blowout>=9", "interaction_market_x_lane", (mkt == "total") & (eb >= 9))
        add("total & expected_total>=155", "interaction_market_x_lane", (mkt == "total") & (et >= 155))
        add("total & total_line>=150", "interaction_market_x_lane", (mkt == "total") & (tl >= 150))
        add("spread & expected_blowout>=9", "interaction_market_x_lane", (mkt == "spread") & (eb >= 9))
        add("spread & spread_line>=15", "interaction_market_x_lane", (mkt == "spread") & (sl >= 15))
        add("spread & fav_starter_share_l5>=0.65", "interaction_market_x_lane", (mkt == "spread") & (fss >= 0.65))
        add("spread & subject_is_fav", "interaction_market_x_lane",
            (mkt == "spread") & _col(df, "subject_team").notna() &
            (df.get("subject_is_fav", pd.Series(False, index=df.index)) == True))
        add("moneyline & expected_blowout>=9", "interaction_market_x_lane", (mkt == "moneyline") & (eb >= 9))

    # role x rest / blowout interactions
    add("any_core_absent & expected_blowout>=9", "interaction_lane",
        (aca == 1) & (eb >= 9))
    add("fav_starter_share_l5>=0.65 & any_core_absent", "interaction_lane",
        (fss >= 0.65) & (aca == 1))
    add("fav_starter_share_l5>=0.65 & rest_diff>=2", "interaction_lane",
        (fss >= 0.65) & (rd >= 2))
    add("fav_starter_share_l5>=0.65 & expected_blowout>=9", "interaction_lane",
        (fss >= 0.65) & (eb >= 9))

    return V
