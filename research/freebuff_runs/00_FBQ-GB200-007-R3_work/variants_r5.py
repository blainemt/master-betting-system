#!/usr/bin/env python3
"""GB200-007-R3: NEW variant masks only (no repeats of pass1/R2/refill2/refill3).

New pregame-knowable features in this pass:
  - schedule: b3b (3 games in 3 nights), g3 windows, rest_s==4 / >=5, next_gap>=3 /
    next7<=1 / next4==0, away_streak>=3/4, road5_ge4, opp_four_in_five / opp_g7 /
    opp_g10 bands, b2b after long/short rest, first/last home-away spots,
    tz_cross3 and directional 2-zone travel, venue altitude (DEN/UTA), neutral site,
    slate game count, team games played this season (load), very-late/early ET hour
  - player: finer start-rate bins (exact 0.5/0.8, narrow bands), thin-history
    bands (base_n<=15 / 15-20), l10<20, recent-minute swing |l5-l10|>=3,
    |l10-season|>=3, monotone multi-window decline/rise, any-accel cuts
  - interactions of the above with rest/role/minutes/price/market/side/spread/lead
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
    bn = d["base_n"]
    sp = d["abs_spread"]
    dnp = d["base_dnp_l5"]
    mt = d["mtype"].astype(str)
    mt2 = d["mtype2"].astype(str)
    ha = d["home_away"].astype(str)
    is_prop = d["is_prop"] == True

    P8085 = p < 0.85
    P8590 = (p >= 0.85) & (p < 0.90)
    P9095 = p >= 0.90
    P9295 = p >= 0.92
    P8588 = (p >= 0.85) & (p < 0.88)
    P8892 = (p >= 0.88) & (p < 0.92)
    ss = (sr > 0) & (sr <= 0.5)
    snev = sr == 0
    sal9 = sr >= 0.9
    sr_00_20 = (sr > 0) & (sr <= 0.2)
    sr_20_40 = (sr > 0.2) & (sr <= 0.4)
    sr_40_60 = (sr > 0.4) & (sr <= 0.6)
    sr_60_80 = (sr > 0.6) & (sr <= 0.8)
    sr_eq05 = sr == 0.5
    sr_eq08 = sr == 0.8
    l5low = l5 < 25
    l5high = l5 >= 30
    l10low = l10 < 20
    bn15 = bn <= 15
    bn1520 = (bn > 15) & (bn <= 20)
    bn20 = bn < 20
    dnp1 = dnp >= 1
    b2b = d["b2b"] == True
    rest2 = d["rest_days"] == 2
    rest3p = d["rest_days"] >= 3
    rest4 = d["rest_days"] == 4
    rest5p = d["rest_days"] >= 5
    t34 = d["three_in_four"] == 1
    t35 = d["three_in_five"] == 1
    f45 = d["four_in_five"] == 1
    nsh = d["next_short"] == 1
    b2br = d["b2b_road"] == 1
    aws = d["away_streak_ge2"] == 1
    aws3 = d["away_streak"] >= 3
    aws4 = d["away_streak"] >= 4
    road54 = d["away5"] >= 4
    rdf = d["rest_diff"] >= 1
    rdis2 = d["rest_disadv2"] == 1
    ob2b = d["opp_b2b"] == True
    orest = d["opp_rested3"] == 1
    o45 = d["opp_four_in_five"] == 1
    og7_4 = d["opp_g7"] >= 4
    og10_6 = d["opp_g10"] >= 6
    b3b = d["b3b_s"] == 1
    g3_2 = d["g3"] == 2
    g3_3 = d["g3"] >= 3
    # NOTE: NBA schedule 2026-27 has no 3-in-3 (b3b/g3>=3) and no 4-in-5,
    # so those structural cells are empty and are NOT logged as variants.
    ng3 = d["next_gap"] >= 3
    ng2 = d["next_gap"] == 2
    n7_1 = d["next7"] <= 1
    n4_0 = d["next4"] == 0
    b2bl = d["b2b_long"] == 1
    b2bs = d["b2b_short"] == 1
    har = d["home_after_road"] == 1
    frg = d["first_road_game"] == 1
    tzc3 = d["tz_cross3"] == 1
    tzw2 = d["tz_west2"] == 1
    tze2 = d["tz_east2"] == 1
    altitude = d["venue_altitude"] == 1
    denver = d["venue_denver"] == 1
    neutral = d["neutral_site"] == 1
    slate_hi = d["slate_n_games"] >= 10
    slate_lo = d["slate_n_games"] <= 4
    gp_lo = d["gp_season"] <= 10
    gp_hi = d["gp_season"] >= 25
    late22 = d["et_hour"] >= 22
    early18 = d["et_hour"] <= 18
    acc_neg = (l5 - l10) <= -2
    acc_pos = (l5 - l10) >= 4
    acc_neg1 = (l5 - l10) <= -1
    acc_pos1 = (l5 - l10) >= 1
    swing3 = (l5 - l10).abs() >= 3
    swing10 = (l10 - seas).abs() >= 3
    monod = (l5 < l10) & (l10 < seas)
    monor = (l5 > l10) & (l10 > seas)
    tr10p = (l10 - seas) >= 3
    tr10n = (l10 - seas) <= -3
    shift5 = (l5 - seas).abs() >= 5
    ratio = d["min_ratio"]
    home = ha == "home"
    away = ha == "away"
    sp_lo1 = sp <= 1
    sp_lo3 = sp <= 3
    sp_lo4 = sp <= 4
    sp_612 = (sp >= 6) & (sp < 12)
    sp_1215 = (sp >= 12) & (sp < 15)
    sp_15p = sp >= 15
    sp_hi9 = sp >= 9
    sp_hi12 = sp >= 12
    calg = d["cal_gap"]
    modg = d["model_gap"]
    lead_h = d["lead_h"]
    lead_lt1 = lead_h < 1
    lead_ge6 = lead_h >= 6
    lead_ge12 = lead_h >= 12
    lead_ge24 = lead_h >= 24
    altsp = mt2 == "alt_spread"
    side_no = d["side"].astype(str).str.lower() == "no"
    side_yes = d["side"].astype(str).str.lower() == "yes"
    per = d["period"].astype(str) == "period"
    prot = d["prot"] == True

    def R(name, fam, mask):
        return {"rule": name, "family": fam, "mask": _m(mask)}

    v = []

    # ---- T1: NEW schedule / load / venue atoms (pregame-knowable) ----
    f = "schedule_new_r5"
    v += [
        R("g3==2 (2 games in last 3 days)", f, g3_2),
        R("rest_days==4", f, rest4),
        R("rest_days>=5 (extended rest)", f, rest5p),
        R("next_gap>=3 (3+ days to next game)", f, ng3),
        R("next_gap==2", f, ng2),
        R("next7<=1 (<=1 game in next 7 days)", f, n7_1),
        R("next4==0 (no game in next 4 days)", f, n4_0),
        R("away_streak>=3", f, aws3),
        R("away_streak>=4", f, aws4),
        R("opp_g7>=4 (opp 4+ games in 7 days)", f, og7_4),
        R("opp_g10>=6 (opp 6+ games in 10 days)", f, og10_6),
        R("b2b after long rest (3+ days then b2b)", f, b2bl),
        R("b2b after 2 days rest", f, b2bs),
        R("home_after_road (first home game after road)", f, har),
        R("first_road_game (first away game after home)", f, frg),
        R("tz_cross3 (3-zone travel)", f, tzc3),
        R("tz_west2 (2+ zones west)", f, tzw2),
        R("tz_east2 (2+ zones east)", f, tze2),
        R("venue_altitude (at DEN/UTA)", f, altitude),
        R("venue_denver (at DEN)", f, denver),
        R("neutral_site", f, neutral),
        R("slate_n_games>=10 (busy slate)", f, slate_hi),
        R("slate_n_games<=4 (light slate)", f, slate_lo),
        R("gp_season<=10 (early-season load)", f, gp_lo),
        R("gp_season>=25 (late-season load)", f, gp_hi),
        R("et_hour>=22 (very late ET)", f, late22),
        R("et_hour<=18 (early ET)", f, early18),
        R("altitude_away (away at DEN/UTA)", f, altitude & away),
        R("altitude & b2b", f, altitude & b2b),
    ]

    # ---- T2: NEW player role / minutes-shape atoms ----
    f = "role_new_r5"
    v += [
        R("start_rate in (0,0.2]", f, sr_00_20),
        R("start_rate in (0.2,0.4]", f, sr_20_40),
        R("start_rate in (0.4,0.6]", f, sr_40_60),
        R("start_rate in (0.6,0.8]", f, sr_60_80),
        R("start_rate == 0.5", f, sr_eq05),
        R("start_rate == 0.8", f, sr_eq08),
        R("start_rate >= 0.9", f, sal9),
        R("base_n<=15", f, bn15),
        R("base_n in (15,20]", f, bn1520),
        R("base_n<20", f, bn20),
        R("base_l10_min<20", f, l10low),
        R("min_accel (l5-l10) <= -1", f, acc_neg1),
        R("min_accel (l5-l10) >= 1", f, acc_pos1),
        R("min_swing |l5-l10| >= 3", f, swing3),
        R("min_swing_l10 |l10-season| >= 3", f, swing10),
        R("monotone decline (l5<l10<season)", f, monod),
        R("monotone rise (l5>l10>season)", f, monor),
        R("start_never & b2b", f, snev & b2b),
        R("start_never & three_in_four", f, snev & t34),
        R("start_always(>=0.9) & three_in_four", f, sal9 & t34),
        R("start_always(>=0.9) & b2b", f, sal9 & b2b),
    ]

    # ---- T3: NEW role/minutes x schedule interactions ----
    f = "interaction_new_r5"
    v += [
        R("start_sometimes & b2b", f, ss & b2b),
        R("start_sometimes & rest2", f, ss & rest2),
        R("start_sometimes & rest3+", f, ss & rest3p),
        R("start_sometimes & three_in_five", f, ss & t35),
        R("start_sometimes & b2b_long", f, ss & b2bl),
        R("start_sometimes & b2b_short", f, ss & b2bs),
        R("start_sometimes & rest_disadv2", f, ss & rdis2),
        R("start_sometimes & rest_days>=4", f, ss & (d["rest_days"] >= 4)),
        R("start_sometimes & next_gap>=3", f, ss & ng3),
        R("start_sometimes & opp_b2b", f, ss & ob2b),
        R("start_sometimes & tz_cross3", f, ss & tzc3),
        R("start_sometimes & altitude_away", f, ss & altitude & away),
        R("start_sometimes & base_n<=15", f, ss & bn15),
        R("start_sometimes & dnp_l5>=1", f, ss & dnp1),
        R("start_sometimes & l5<25 (strict)", f, ss & l5low),
        R("start_sometimes & l5>=25 (strict)", f, ss & (l5 >= 25)),
        R("start_sometimes & |l5-l10|>=3", f, ss & swing3),
        R("start_sometimes & |l5-season|>=5", f, ss & shift5),
        R("start_sometimes & monotone decline", f, ss & monod),
        R("start_sometimes & first_road_game", f, ss & frg),
        R("start_sometimes & home_after_road", f, ss & har),
        R("l5<25 & b2b", f, l5low & b2b),
        R("l5<25 & rest_disadv2", f, l5low & rdis2),
        R("l5>=30 & rest_disadv2", f, l5high & rdis2),
        R("l5<25 & next_gap>=3", f, l5low & ng3),
        R("l5<25 & b2b_short", f, l5low & b2bs),
        R("base_n<=15 & b2b", f, bn15 & b2b),
        R("base_n<=15 & three_in_four", f, bn15 & t34),
        R("base_n<=15 & start_sometimes", f, bn15 & ss),
        R("min_swing |l5-l10|>=3 & b2b", f, swing3 & b2b),
        R("min_swing |l5-l10|>=3 & rest3+", f, swing3 & rest3p),
        R("min_swing |l5-l10|>=3 & three_in_four", f, swing3 & t34),
        R("min_swing_l10>=3 & b2b", f, swing10 & b2b),
        R("monotone decline & b2b", f, monod & b2b),
        R("monotone decline & three_in_four", f, monod & t34),
        R("monotone decline & start_sometimes", f, monod & ss),
        R("monotone rise & b2b", f, monor & b2b),
        R("monotone rise & props", f, monor & is_prop),
        R("min_accel<=-1 & b2b", f, acc_neg1 & b2b),
        R("min_accel<=-1 & three_in_four", f, acc_neg1 & t34),
        R("min_trend_l10<=-3 & b2b", f, tr10n & b2b),
        R("min_trend_l10>=3 & b2b_short", f, tr10p & b2bs),
        R("|l5-season|>=5 & rest_disadv2", f, shift5 & rdis2),
        R("min_ratio>=1.25 & b2b", f, (ratio >= 1.25) & b2b),
        R("min_ratio<=0.75 & rest3+", f, (ratio <= 0.75) & rest3p),
        R("P9295 & start_sometimes", f, P9295 & ss),
        R("P9295 & b2b", f, P9295 & b2b),
        R("P9295 & three_in_four", f, P9295 & t34),
        R("P9295 & rest3+", f, P9295 & rest3p),
        R("P8588 & start_sometimes", f, P8588 & ss),
        R("P8892 & start_sometimes", f, P8892 & ss),
        R("P8588 & rest_diff>=1", f, P8588 & rdf),
        R("P8892 & b2b", f, P8892 & b2b),
        R("P8588 & b2b", f, P8588 & b2b),
    ]

    # ---- T4: NEW market / side / period interactions ----
    f = "market_side_new_r5"
    v += [
        R("prop_pts & start_sometimes (strict)", f, (mt == "prop_pts") & ss),
        R("prop_ast & start_sometimes (strict)", f, (mt == "prop_ast") & ss),
        R("prop_reb & start_sometimes (strict)", f, (mt == "prop_reb") & ss),
        R("prop_3pt & start_sometimes (strict)", f, (mt == "prop_3pt") & ss),
        R("all props & rest_diff>=1", f, is_prop & rdf),
        R("all props & rest_disadv2", f, is_prop & rdis2),
        R("all props & b2b_long", f, is_prop & b2bl),
        R("all props & away_streak_ge2", f, is_prop & aws),
        R("all props & b2b_short", f, is_prop & b2bs),
        R("all props & next_gap>=3", f, is_prop & ng3),
        R("spread & rest3+", f, (mt == "spread") & rest3p),
        R("spread & b2b_short", f, (mt == "spread") & b2bs),
        R("team_total & rest3+", f, (mt == "team_total") & rest3p),
        R("side=yes & b2b", f, side_yes & b2b),
        R("side=yes & rest3+", f, side_yes & rest3p),
        R("side=yes & rest_diff>=1", f, side_yes & rdf),
        R("side=yes & three_in_four", f, side_yes & t34),
        R("side=yes & l5<25", f, side_yes & l5low),
        R("side=no & away_streak_ge2", f, side_no & aws),
        R("side=no & next_short", f, side_no & nsh),
        R("side=no & rest_disadv2", f, side_no & rdis2),
        R("alt_spread & next_short", f, altsp & nsh),
        R("alt_spread & rest2", f, altsp & rest2),
        R("alt_spread & rest_diff>=1", f, altsp & rdf),
        R("alt_spread & away_streak_ge2", f, altsp & aws),
        R("alt_spread & tz_cross3", f, altsp & tzc3),
        R("period & next_short", f, per & nsh),
        R("period & b2b", f, per & b2b),
        R("period & rest_diff>=1", f, per & rdf),
    ]

    # ---- T5: NEW blowout / spread cells ----
    f = "blowout_new_r5"
    v += [
        R("abs_spread <= 1", f, sp_lo1),
        R("abs_spread in [12,15)", f, sp_1215),
        R("abs_spread >= 15", f, sp_15p),
        R("abs_spread <=3 & b2b", f, sp_lo3 & b2b),
        R("abs_spread <=3 & rest3+", f, sp_lo3 & rest3p),
        R("abs_spread <=3 & three_in_four", f, sp_lo3 & t34),
        R("abs_spread >=9 & rest3+", f, sp_hi9 & rest3p),
        R("abs_spread >=9 & rest_disadv2", f, sp_hi9 & rdis2),
        R("abs_spread >=9 & start_sometimes", f, sp_hi9 & ss),
        R("abs_spread >=9 & b2b_short", f, sp_hi9 & b2bs),
        R("abs_spread [6,12) & b2b", f, sp_612 & b2b),
        R("abs_spread [6,12) & rest3+", f, sp_612 & rest3p),
        R("abs_spread >=12 & b2b", f, sp_hi12 & b2b),
        R("abs_spread >=12 & start_sometimes", f, sp_hi12 & ss),
        R("abs_spread <=4 & b2b", f, sp_lo4 & b2b),
        R("abs_spread <=4 & rest_disadv2", f, sp_lo4 & rdis2),
    ]

    # ---- T6: NEW lead-time / market-gap / prot interactions ----
    f = "market_gap_new_r5"
    v += [
        R("lead_h<1 & b2b", f, lead_lt1 & b2b),
        R("lead_h<1 & start_sometimes", f, lead_lt1 & ss),
        R("lead_h<1 & rest3+", f, lead_lt1 & rest3p),
        R("lead_h>=6 & b2b", f, lead_ge6 & b2b),
        R("lead_h>=12 & b2b", f, lead_ge12 & b2b),
        R("lead_h>=12 & rest_diff>=1", f, lead_ge12 & rdf),
        R("lead_h>=6 & start_sometimes", f, lead_ge6 & ss),
        R("lead_h>=6 & rest3+", f, lead_ge6 & rest3p),
        R("cal_gap>=0.03 & b2b", f, (calg >= 0.03) & b2b),
        R("cal_gap>=0.03 & three_in_four", f, (calg >= 0.03) & t34),
        R("cal_gap<=-0.03 & start_sometimes", f, (calg <= -0.03) & ss),
        R("model_gap>0 & b2b", f, (modg > 0) & b2b),
        R("model_gap<0 & rest_diff>=1", f, (modg < 0) & rdf),
        R("prot & rest3+", f, prot & rest3p),
        R("prot & b2b", f, prot & b2b),
        R("prot & start_sometimes", f, prot & ss),
    ]
    return v


def build_kalshi_variants(k):
    rest_s = k["rest_s"]
    b2b = k["b2b_s"] == 1
    b3b = k["b3b_s"] == 1
    rest4 = rest_s == 4
    rest5p = rest_s >= 5
    t34 = k["three_in_four"] == 1
    t35 = k["three_in_five"] == 1
    nsh = k["next_short"] == 1
    ng3 = k["next_gap"] >= 3
    n7_1 = k["next7"] <= 1
    aws = k["away_streak_ge2"] == 1
    aws4 = k["away_streak"] >= 4
    og7_4 = k["opp_g7"] >= 4
    og10_6 = k["opp_g10"] >= 6
    b2bl = k["b2b_long"] == 1
    b2bs = k["b2b_short"] == 1
    har = k["home_after_road"] == 1
    frg = k["first_road_game"] == 1
    tzc3 = k["tz_cross3"] == 1
    altitude = k["venue_altitude"] == 1
    denver = k["venue_denver"] == 1
    neutral = k["neutral_site"] == 1
    slate_hi = k["slate_n_games"] >= 10
    slate_lo = k["slate_n_games"] <= 4
    gp_lo = k["gp_season"] <= 10
    gp_hi = k["gp_season"] >= 25
    late22 = k["et_hour"] >= 22
    rdis2 = k["rest_disadv2"] == 1
    rdf = k["rest_diff"] >= 1
    ob2b = k["opp_b2b_s"] == 1
    props = k["stat_family"].isin(["PTS", "REB", "AST", "3PM"])
    ask = k["ask"]

    def R(name, fam, mask):
        return {"rule": name, "family": fam, "mask": _m(mask)}

    f = "kalshi_r5"
    return [
        R("K: rest_s>=5", f, rest5p),
        R("K: rest_s==4", f, rest4),
        R("K: next_gap>=3", f, ng3),
        R("K: next7<=1", f, n7_1),
        R("K: away_streak>=4", f, aws4),
        R("K: opp_g7>=4", f, og7_4),
        R("K: opp_g10>=6", f, og10_6),
        R("K: b2b_long", f, b2bl),
        R("K: b2b_short", f, b2bs),
        R("K: home_after_road", f, har),
        R("K: first_road_game", f, frg),
        R("K: tz_cross3", f, tzc3),
        R("K: venue_altitude", f, altitude),
        R("K: venue_altitude & b2b", f, altitude & b2b),
        R("K: venue_altitude & props", f, altitude & props),
        R("K: venue_denver", f, denver),
        R("K: slate_n_games>=10", f, slate_hi),
        R("K: slate_n_games<=4", f, slate_lo),
        R("K: slate_n_games>=10 & props", f, slate_hi & props),
        R("K: et_hour>=22", f, late22),
        R("K: et_hour>=22 & props", f, late22 & props),
        R("K: neutral_site", f, neutral),
        R("K: gp_season<=10", f, gp_lo),
        R("K: gp_season>=25 & b2b", f, gp_hi & b2b),
        R("K: b2b & next_gap>=3", f, b2b & ng3),
        R("K: rest_s>=5 & props", f, rest5p & props),
        R("K: next_gap>=3 & props", f, ng3 & props),
        R("K: away_streak>=4 & props", f, aws4 & props),
        R("K: home_after_road & props", f, har & props),
        R("K: tz_cross3 & props", f, tzc3 & props),
        R("K: b2b_long & props", f, b2bl & props),
        R("K: b2b_short & props", f, b2bs & props),
        R("K: three_in_four & next_short", f, t34 & nsh),
        R("K: b2b & next_short (3-in-3)", f, b2b & nsh),
        R("K: three_in_four & away_streak_ge2", f, t34 & aws),
        R("K: rest_disadv2 & three_in_four", f, rdis2 & t34),
        R("K: opp_b2b & three_in_four", f, ob2b & t34),
        R("K: both_three_in_four & props", f, (k["both_three_in_four"] == 1) & props),
        R("K: game any_b2b_long", f, k["game_any_b2b_long"] == 1),
        R("K: props & rest_disadv2 & ask>=0.90", f, props & rdis2 & (ask >= 0.90)),
        R("K: rest_diff>=1 & rest_s==2", f, rdf & (rest_s == 2)),
        R("K: rest_diff>=1 & three_in_five", f, rdf & t35),
    ]


def build_fs_descriptive(tr):
    def R(name, fam, mask):
        return {"rule": name, "family": fam, "mask": _m(mask)}

    f = "fs_descriptive_r5"
    b2b = tr["f_b2b"] == 1
    t34 = tr["f_three_in_four"] == 1
    ob2b = tr["f_opp_b2b"] == 1
    p20 = tr["f_pct_min20"] < 0.5
    p24 = tr["f_pct_min24"] < 0.5
    pm = tr["f_prior_miss"] >= 0.25
    po = tr["f_prior_over"] <= 0.35
    np_ = tr["f_n_prior"] <= 15
    return [
        R("f_prior_miss>=0.25 & f_three_in_four==1", f, pm & t34),
        R("f_prior_miss>=0.25 & f_min_mean>=30", f, pm & (tr["f_min_mean"] >= 30)),
        R("f_prior_miss>=0.25 & f_min_mean<25", f, pm & (tr["f_min_mean"] < 25)),
        R("f_prior_miss>=0.25 & f_travel>=500", f, pm & (tr["f_travel"] >= 500)),
        R("f_prior_miss>=0.25 & f_pace>=102", f, pm & (tr["f_pace"] >= 102)),
        R("f_prior_miss>=0.25 & f_rest_days>=3", f, pm & (tr["f_rest_days"] >= 3)),
        R("f_prior_miss>=0.25 & f_opp_b2b==1", f, pm & ob2b),
        R("f_prior_over<=0.35 & f_three_in_four==1", f, po & t34),
        R("f_prior_over<=0.35 & f_pct_min24<0.5", f, po & p24),
        R("f_prior_over<=0.35 & f_travel>=500", f, po & (tr["f_travel"] >= 500)),
        R("f_n_prior<=15 & f_rest_days>=4", f, np_ & (tr["f_rest_days"] >= 4)),
        R("f_n_prior<=15 & f_pct_min24<0.5", f, np_ & p24),
        R("f_n_prior<=15 & f_travel>=500", f, np_ & (tr["f_travel"] >= 500)),
        R("f_b2b==1 & f_travel>=500 & f_pct_min24<0.5", f, b2b & (tr["f_travel"] >= 500) & p24),
        R("f_three_in_four==1 & f_pct_min24<0.5 & f_travel>=500", f, t34 & p24 & (tr["f_travel"] >= 500)),
        R("f_min_sd>=8 & f_three_in_four==1", f, (tr["f_min_sd"] >= 8) & t34),
        R("f_min_sd>=8 & f_min_mean<25", f, (tr["f_min_sd"] >= 8) & (tr["f_min_mean"] < 25)),
        R("f_pct_min24 in (0.5,0.8) & f_b2b==1", f, (tr["f_pct_min24"] > 0.5) & (tr["f_pct_min24"] < 0.8) & b2b),
        R("f_blowout_rate>=0.4 & f_b2b==1", f, (tr["f_blowout_rate"] >= 0.4) & b2b),
        R("f_blowout_rate>=0.4 & f_pct_min20<0.5", f, (tr["f_blowout_rate"] >= 0.4) & p20),
        R("f_tz<=-1 & f_b2b==1", f, (tr["f_tz"] <= -1) & b2b),
        R("f_tz<=-1 & f_three_in_four==1", f, (tr["f_tz"] <= -1) & t34),
        R("f_rest_days==1 & f_min_mean>=30", f, (tr["f_rest_days"] == 1) & (tr["f_min_mean"] >= 30)),
        R("f_opp_b2b==1 & f_three_in_four==1", f, ob2b & t34),
    ]
