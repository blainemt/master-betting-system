#!/usr/bin/env python3
"""GB200-007-R2 refill3: NEW variant masks only (no repeats of pass1/pass2/refill2).

New feature set vs prior ledgers:
  - timezone/travel (tz_cross2, tz_west, tz_east), ET hour/day buckets (late_et,
    early_et, weekend, midweek), g8/g14 density windows, home_streak_ge3,
    density_diff (team g7 minus opp g7)
  - cal_gap (price - cal_p; cal_p was NOT in the supervisor sweep dims) and
    model/cal agreement combos
  - alt_spread mtype2, side x role, proj_vs_l5, min_ratio, start_always/never
    crossed with new features
  - depth-3 triples not used in refill2
Kalshi quote-universe and fs_parlay_legs descriptive variants are also new.
"""
import numpy as np


def _m(x):
    return np.asarray(x.fillna(False) if hasattr(x, "fillna") else x, dtype=bool)


def build_real_variants(d):
    p = d["price"]
    sr = d["base_start_rate_l10"]
    l5 = d["base_l5_min"]
    l10 = d["base_l10_min"]
    seas = d["base_season_min"]
    sp = d["abs_spread"]
    dnp = d["base_dnp_l5"]
    mt = d["mtype"].astype(str)
    mt2 = d["mtype2"].astype(str) if "mtype2" in d.columns else pd_na(d)
    ha = d["home_away"].astype(str)
    is_prop = d["is_prop"] == True

    P8085 = p < 0.85
    P8590 = (p >= 0.85) & (p < 0.90)
    P9095 = p >= 0.90
    ss = (sr > 0) & (sr <= 0.5)
    snev = sr == 0
    sal = sr >= 0.8
    l5low = l5 < 25
    l5high = l5 >= 30
    dnp1 = dnp >= 1
    b2b = d["b2b"] == True
    rest2 = d["rest_days"] == 2
    rest3p = d["rest_days"] >= 3
    t34 = d["three_in_four"] == 1
    nsh = d["next_short"] == 1
    b2br = d["b2b_road"] == 1
    aws = d["away_streak_ge2"] == 1
    rdf = d["rest_diff"] >= 1
    radv2 = d["rest_adv2"] == 1
    orest = d["opp_rested3"] == 1
    acc_neg = (l5 - l10) <= -2
    acc_pos = (l5 - l10) >= 4
    shift5 = (l5 - seas).abs() >= 5
    tr10p = (l10 - seas) >= 3
    tr10n = (l10 - seas) <= -3
    home = ha == "home"
    away = ha == "away"
    sp_lo = sp <= 4
    tz_w = d["tz_west"] == 1
    tz_e = d["tz_east"] == 1
    tz_c2 = d["tz_cross2"] == 1
    late = d["late_et"] == 1
    early = d["early_et"] == 1
    wknd = d["weekend"] == 1
    midw = d["midweek"] == 1
    g8_5 = d["g8"] >= 5
    g8_6 = d["g8"] >= 6
    g14_8 = d["g14"] >= 8
    g14_9 = d["g14"] >= 9
    hst3 = d["home_streak_ge3"] == 1
    ddiff_p = d["density_diff"] >= 1
    ddiff_n = d["density_diff"] <= -1
    ddiff_p2 = d["density_diff"] >= 2
    ddiff_n2 = d["density_diff"] <= -2
    calg = d["cal_gap"]
    modg = d["model_gap"]
    cal_pos = calg > 0
    cal_neg = calg < 0
    cal_3p = calg >= 0.03
    cal_3n = calg <= -0.03
    lead_h = d["lead_h"]
    lead_lt1 = lead_h < 1
    lead_ge6 = lead_h >= 6
    altsp = mt2 == "alt_spread"
    side_no = d["side"].astype(str).str.lower() == "no"
    side_yes = d["side"].astype(str).str.lower() == "yes"
    per = d["period"].astype(str) == "period"
    pvl5 = d["proj_vs_l5"]
    ratio = d["min_ratio"]
    gline = ~is_prop

    def R(name, fam, mask):
        return {"rule": name, "family": fam, "mask": _m(mask)}

    v = []

    # ---- T1: timezone / ET bucket / density windows (new features) ----
    f = "tz_schedule_r4"
    v += [
        R("tz_west & b2b", f, tz_w & b2b),
        R("tz_east & b2b", f, tz_e & b2b),
        R("tz_cross2 & b2b", f, tz_c2 & b2b),
        R("tz_cross2 & rest2", f, tz_c2 & rest2),
        R("tz_west & rest2", f, tz_w & rest2),
        R("tz_east & rest2", f, tz_e & rest2),
        R("tz_west & rest3+", f, tz_w & rest3p),
        R("tz_east & rest3+", f, tz_e & rest3p),
        R("tz_cross2 & rest3+", f, tz_c2 & rest3p),
        R("late_et & b2b", f, late & b2b),
        R("early_et & b2b", f, early & b2b),
        R("late_et & three_in_four", f, late & t34),
        R("early_et & three_in_four", f, early & t34),
        R("weekend & b2b", f, wknd & b2b),
        R("weekend & three_in_four", f, wknd & t34),
        R("midweek & b2b", f, midw & b2b),
        R("g8>=5 (5+ games in 8 days)", f, g8_5),
        R("g8>=6 (6+ games in 8 days)", f, g8_6),
        R("g14>=8 (8+ games in 14 days)", f, g14_8),
        R("g14>=9 (9+ games in 14 days)", f, g14_9),
        R("home_streak_ge3", f, hst3),
        R("home_streak_ge3 & rest3+", f, hst3 & rest3p),
        R("density_diff>=1 (team denser than opp)", f, ddiff_p),
        R("density_diff<=-1 (team lighter than opp)", f, ddiff_n),
        R("density_diff>=2", f, ddiff_p2),
        R("density_diff<=-2", f, ddiff_n2),
        R("tz_west & three_in_four", f, tz_w & t34),
        R("tz_cross2 & three_in_four", f, tz_c2 & t34),
        R("tz_cross2 & props", f, tz_c2 & is_prop),
        R("late_et & props", f, late & is_prop),
    ]

    # ---- T2: role/minutes x new features ----
    f = "role_new_r4"
    v += [
        R("start_sometimes & tz_cross2", f, ss & tz_c2),
        R("start_sometimes & tz_west", f, ss & tz_w),
        R("start_sometimes & late_et", f, ss & late),
        R("start_sometimes & early_et", f, ss & early),
        R("start_sometimes & weekend", f, ss & wknd),
        R("start_sometimes & g8>=5", f, ss & g8_5),
        R("start_sometimes & home_streak_ge3", f, ss & hst3),
        R("start_sometimes & density_diff<=-1", f, ss & ddiff_n),
        R("start_sometimes & density_diff>=1", f, ss & ddiff_p),
        R("start_sometimes & proj_vs_l5>=2", f, ss & (pvl5 >= 2)),
        R("start_sometimes & proj_vs_l5<=-2", f, ss & (pvl5 <= -2)),
        R("start_always & l5<25", f, sal & l5low),
        R("start_never & l5>=20", f, snev & (l5 >= 20)),
        R("start_never & props", f, snev & is_prop),
        R("start_always & b2b_road", f, sal & b2br),
        R("start_always & three_in_four", f, sal & t34),
        R("start_always & rest_diff>=1", f, sal & rdf),
        R("start_never & rest3+", f, snev & rest3p),
        R("start_never & away_streak_ge2", f, snev & aws),
        R("base_dnp_l5>=1 & rest2", f, dnp1 & rest2),
        R("base_dnp_l5==0 & b2b & l5>=28", f, (dnp == 0) & b2b & (l5 >= 28)),
        R("min_accel<=-2 & start_sometimes", f, acc_neg & ss),
        R("min_accel>=4 & rest3+", f, acc_pos & rest3p),
        R("|l5-season|>=5 & rest2", f, shift5 & rest2),
        R("min_ratio>=1.25", f, ratio >= 1.25),
        R("min_ratio<=0.75", f, ratio <= 0.75),
        R("proj_vs_l5>=3", f, pvl5 >= 3),
        R("proj_vs_l5<=-3", f, pvl5 <= -3),
        R("min_trend_l10>=3 & rest3+", f, tr10p & rest3p),
        R("min_trend_l10<=-3 & rest3+", f, tr10n & rest3p),
        R("min_trend_l10>=3 & three_in_four", f, tr10p & t34),
        R("min_trend_l10<=-3 & three_in_four", f, tr10n & t34),
        R("start_sometimes & min_trend_l10>=3", f, ss & tr10p),
        R("start_sometimes & min_trend_l10<=-3", f, ss & tr10n),
    ]

    # ---- T3: market gap (cal_gap new; model/cal agreement) ----
    f = "market_gap_r4"
    v += [
        R("cal_gap>=0.03", f, cal_3p),
        R("cal_gap<=-0.03", f, cal_3n),
        R("cal_gap>=0.02 & props", f, (calg >= 0.02) & is_prop),
        R("cal_gap<=-0.02 & props", f, (calg <= -0.02) & is_prop),
        R("cal_gap>0 & start_sometimes", f, cal_pos & ss),
        R("cal_gap<0 & start_sometimes", f, cal_neg & ss),
        R("cal_gap>0 & b2b", f, cal_pos & b2b),
        R("cal_gap<0 & b2b", f, cal_neg & b2b),
        R("cal_gap>=0.02 & l5<25", f, (calg >= 0.02) & l5low),
        R("cal_gap<=-0.02 & l5<25", f, (calg <= -0.02) & l5low),
        R("model_gap>0 & cal_gap>0", f, (modg > 0) & cal_pos),
        R("model_gap<0 & cal_gap<0", f, (modg < 0) & cal_neg),
        R("P8085 & cal_gap>0", f, P8085 & cal_pos),
        R("P8085 & cal_gap<0", f, P8085 & cal_neg),
        R("P8590 & cal_gap>0", f, P8590 & cal_pos),
        R("P8590 & cal_gap<0", f, P8590 & cal_neg),
        R("P9095 & cal_gap>0", f, P9095 & cal_pos),
        R("P9095 & cal_gap<0", f, P9095 & cal_neg),
        R("lead_h<1 & cal_gap>0", f, lead_lt1 & cal_pos),
        R("lead_h>=6 & cal_gap>0", f, lead_ge6 & cal_pos),
        R("lead_h<1 & three_in_four", f, lead_lt1 & t34),
        R("lead_h>=6 & three_in_four", f, lead_ge6 & t34),
        R("lead_h<1 & tz_cross2", f, lead_lt1 & tz_c2),
        R("lead_h>=6 & density_diff<=-1", f, lead_ge6 & ddiff_n),
    ]

    # ---- T4: alt_spread / side / period interactions ----
    f = "alt_line_r4"
    v += [
        R("mtype2 alt_spread", f, altsp),
        R("alt_spread & three_in_four", f, altsp & t34),
        R("alt_spread & b2b", f, altsp & b2b),
        R("alt_spread & rest3+", f, altsp & rest3p),
        R("alt_spread & start_always", f, altsp & sal),
        R("alt_spread & l5<25", f, altsp & l5low),
        R("side=no & start_sometimes", f, side_no & ss),
        R("side=no & l5<25", f, side_no & l5low),
        R("side=no & rest_diff>=1", f, side_no & rdf),
        R("side=no & three_in_four", f, side_no & t34),
        R("side=yes & start_sometimes", f, side_yes & ss),
        R("side=no & b2b_road", f, side_no & b2br),
        R("1Q/1H & rest3+", f, per & rest3p),
        R("1Q/1H & l5<25", f, per & l5low),
    ]

    # ---- T5: depth-3 triples not used in refill2 ----
    f = "triple_r4"
    v += [
        R("P8085 & home & l5<25", f, P8085 & home & l5low),
        R("P8085 & home & rest3+", f, P8085 & home & rest3p),
        R("P8085 & away & rest3+", f, P8085 & away & rest3p),
        R("P8085 & away & l5<25", f, P8085 & away & l5low),
        R("P8590 & home & start_sometimes", f, P8590 & home & ss),
        R("P8590 & away & start_sometimes", f, P8590 & away & ss),
        R("P9095 & home & start_sometimes", f, P9095 & home & ss),
        R("P9095 & away & start_sometimes", f, P9095 & away & ss),
        R("P8590 & home & l5<25", f, P8590 & home & l5low),
        R("P9095 & home & l5<25", f, P9095 & home & l5low),
        R("P8085 & rest_diff>=1 & start_sometimes", f, P8085 & rdf & ss),
        R("P8590 & rest_diff>=1 & start_sometimes", f, P8590 & rdf & ss),
        R("P9095 & rest_diff>=1 & start_sometimes", f, P9095 & rdf & ss),
        R("P8085 & rest_diff>=1 & l5<25", f, P8085 & rdf & l5low),
        R("P8590 & rest_diff>=1 & l5<25", f, P8590 & rdf & l5low),
        R("P8085 & three_in_four & props", f, P8085 & t34 & is_prop),
        R("P8590 & three_in_four & props", f, P8590 & t34 & is_prop),
        R("P9095 & three_in_four & props", f, P9095 & t34 & is_prop),
        R("P8085 & three_in_four & l5<25", f, P8085 & t34 & l5low),
        R("P8590 & three_in_four & l5<25", f, P8590 & t34 & l5low),
        R("P8085 & next_short & props", f, P8085 & nsh & is_prop),
        R("P8085 & next_short & l5<25", f, P8085 & nsh & l5low),
        R("P8590 & next_short & l5<25", f, P8590 & nsh & l5low),
        R("P8085 & away_streak_ge2 & start_sometimes", f, P8085 & aws & ss),
        R("P8085 & away_streak_ge2 & l5<25", f, P8085 & aws & l5low),
        R("P8590 & b2b & props", f, P8590 & b2b & is_prop),
        R("P9095 & b2b & props", f, P9095 & b2b & is_prop),
        R("P8590 & rest3+ & props", f, P8590 & rest3p & is_prop),
        R("P9095 & rest3+ & props", f, P9095 & rest3p & is_prop),
        R("P8085 & dnp_l5>=1 & start_sometimes", f, P8085 & dnp1 & ss),
        R("P8590 & dnp_l5>=1 & rest2", f, P8590 & dnp1 & rest2),
        R("P8590 & home & start_always", f, P8590 & home & sal),
        R("P8085 & home & start_always", f, P8085 & home & sal),
        R("P9095 & home & rest3+", f, P9095 & home & rest3p),
        R("P8085 & home & rest_diff>=1", f, P8085 & home & rdf),
        R("P8590 & home & rest_diff>=1", f, P8590 & home & rdf),
    ]
    return v


def pd_na(d):
    return np.array([""] * len(d))


def build_kalshi_variants(k):
    rest_s = k["rest_s"]
    rdf = k["rest_diff"] >= 1
    radv2 = k["rest_adv2"] == 1
    rdis2 = k["rest_disadv2"] == 1
    b2b = k["b2b_s"] == 1
    home3 = k["game_key"].astype(str).str[-3:]
    home = (k["team_std"].astype(str) == home3) & k["team_std"].notna()
    away = (~home) & k["team_std"].notna()
    aws = k["away_streak_ge2"] == 1
    props = k["stat_family"].isin(["PTS", "REB", "AST", "3PM"])
    pts = k["stat_family"] == "PTS"
    ast = k["stat_family"] == "AST"
    tpm = k["stat_family"] == "3PM"
    sprd = k["stat_family"] == "Spread"
    tot = k["stat_family"] == "Total"
    ask = k["ask"]
    qm = k["quote_minutes_before_start"]
    side_no = k["side"].astype(str).str.lower() == "no"
    rest2 = rest_s == 2
    rest3p = rest_s >= 3
    t34 = k["three_in_four"] == 1
    tz_c2 = k["tz_cross2"] == 1
    tz_w = k["tz_west"] == 1
    tz_e = k["tz_east"] == 1
    g8_5 = k["g8"] >= 5
    g14_8 = k["g14"] >= 8
    hst3 = k["home_streak_ge3"] == 1
    ddiff_p = k["density_diff"] >= 1
    ddiff_n = k["density_diff"] <= -1
    late = k["late_et"] == 1
    early = k["early_et"] == 1
    wknd = k["weekend"] == 1
    midw = k["midweek"] == 1
    tb2b_or = k["team_b2b_opp_rested"] == 1

    def R(name, fam, mask):
        return {"rule": name, "family": fam, "mask": _m(mask)}

    f = "kalshi_r4"
    v = [
        R("K: tz_cross2 & b2b", f, tz_c2 & b2b),
        R("K: tz_west & b2b", f, tz_w & b2b),
        R("K: tz_east & rest2", f, tz_e & rest2),
        R("K: tz_west & rest2", f, tz_w & rest2),
        R("K: tz_cross2 & rest2", f, tz_c2 & rest2),
        R("K: tz_cross2 & props", f, tz_c2 & props),
        R("K: g8>=5", f, g8_5),
        R("K: g8>=5 & props", f, g8_5 & props),
        R("K: g14>=8", f, g14_8),
        R("K: g14>=8 & props", f, g14_8 & props),
        R("K: home_streak_ge3", f, hst3),
        R("K: home_streak_ge3 & props", f, hst3 & props),
        R("K: density_diff>=1", f, ddiff_p),
        R("K: density_diff<=-1", f, ddiff_n),
        R("K: density_diff<=-1 & props", f, ddiff_n & props),
        R("K: late_et & props", f, late & props),
        R("K: early_et & props", f, early & props),
        R("K: weekend & b2b", f, wknd & b2b),
        R("K: midweek & rest2", f, midw & rest2),
        R("K: rest_disadv2 & ask>=0.90", f, rdis2 & (ask >= 0.90)),
        R("K: ask>=0.92 & rest_s==2", f, (ask >= 0.92) & rest2),
        R("K: ask>=0.92 & b2b", f, (ask >= 0.92) & b2b),
        R("K: ask>=0.92 & three_in_four", f, (ask >= 0.92) & t34),
        R("K: ask>=0.90 & rest_adv2", f, (ask >= 0.90) & radv2),
        R("K: Total & rest_diff>=1", f, tot & rdf),
        R("K: Spread & away_streak_ge2", f, sprd & aws),
        R("K: Spread & b2b", f, sprd & b2b),
        R("K: props & game any_next7_ge4", f, props & (k["game_any_next7_ge4"] == 1)),
        R("K: props & game any_three_in_four", f, props & (k["game_any_three_in_four"] == 1)),
        R("K: side=no & rest_diff>=1", f, side_no & rdf),
        R("K: side=no & rest_s==2", f, side_no & rest2),
        R("K: quote<30m & b2b", f, (qm < 30) & b2b),
        R("K: quote<30m & rest_diff>=1", f, (qm < 30) & rdf),
        R("K: quote<30m & props", f, (qm < 30) & props),
        R("K: team_b2b_opp_rested & ask>=0.90", f, tb2b_or & (ask >= 0.90)),
        R("K: PTS & rest3+", f, pts & rest3p),
        R("K: AST & rest_s==2", f, ast & rest2),
        R("K: 3PM & rest_s==2", f, tpm & rest2),
        R("K: props & rest_disadv2", f, props & rdis2),
    ]
    return v


def build_fs_descriptive(tr):
    def R(name, fam, mask):
        return {"rule": name, "family": fam, "mask": _m(mask)}

    f = "fs_descriptive_r4"
    b2b = tr["f_b2b"] == 1
    t34 = tr["f_three_in_four"] == 1
    ob2b = tr["f_opp_b2b"] == 1
    p20 = tr["f_pct_min20"] < 0.5
    p24 = tr["f_pct_min24"] < 0.5
    return [
        R("f_pct_min24<0.5 & f_pace>=102", f, p24 & (tr["f_pace"] >= 102)),
        R("f_pct_min24<0.5 & f_pace<99", f, p24 & (tr["f_pace"] < 99)),
        R("f_min_mean<25 & f_pace>=102", f, (tr["f_min_mean"] < 25) & (tr["f_pace"] >= 102)),
        R("f_b2b==1 & f_pace>=102", f, b2b & (tr["f_pace"] >= 102)),
        R("f_b2b==1 & f_opp_b2b==1", f, b2b & ob2b),
        R("f_three_in_four==1 & f_travel>=500", f, t34 & (tr["f_travel"] >= 500)),
        R("f_travel>=1500", f, tr["f_travel"] >= 1500),
        R("f_travel>=1500 & f_pct_min24<0.5", f, (tr["f_travel"] >= 1500) & p24),
        R("f_tz<=-2", f, tr["f_tz"] <= -2),
        R("f_tz>=2", f, tr["f_tz"] >= 2),
        R("f_rest_days>=4 & f_pct_min24<0.5", f, (tr["f_rest_days"] >= 4) & p24),
        R("f_rest_days==2 & f_three_in_four==1", f, (tr["f_rest_days"] == 2) & t34),
        R("f_opp_b2b==1 & not f_b2b & f_pct_min24<0.5", f, ob2b & (~b2b) & p24),
        R("f_n_prior<=15 & f_three_in_four==1", f, (tr["f_n_prior"] <= 15) & t34),
        R("f_prior_over<=0.35 & f_b2b==1", f, (tr["f_prior_over"] <= 0.35) & b2b),
        R("f_prior_miss>=0.25 & f_b2b==1", f, (tr["f_prior_miss"] >= 0.25) & b2b),
        R("f_prior_miss>=0.25 & f_pct_min24<0.5", f, (tr["f_prior_miss"] >= 0.25) & p24),
        R("f_min_sd>=8 & f_b2b==1", f, (tr["f_min_sd"] >= 8) & b2b),
        R("f_blowout_rate>=0.4 & f_three_in_four==1", f, (tr["f_blowout_rate"] >= 0.4) & t34),
        R("f_dvp<=0.85 & f_pct_min24<0.5", f, (tr["f_dvp"] <= 0.85) & p24),
    ]
