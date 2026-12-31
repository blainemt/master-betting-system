#!/usr/bin/env python3
"""GB200-007-R2 refill2: NEW variant masks only (no repeats of pass1/pass2).

Every mask here is a new construction relative to:
  pass1 = research/freebuff_runs/gb200_007_nba_minutes_rest/discovery_ledger.csv (146)
  pass2 = research/freebuff_runs/00_FBQ-GB200-007-R2_work/discovery_ledger.csv (184)
  supervisor sweep = outputs/leg_filter_scan_nba.csv (depth<=2 pairwise cells over
  {band, mtype, side, ha, rest_b, l5min_b, start_b, dnp_b, spread_b, prot_s,
  opp_b2b_s, gap_b, model_b, lead_b, live_s, period_s}) -- refill2 only uses
  depth>=3 interactions of those dims OR features outside that dim set
  (three_in_four, density windows, min trends/accel, opp rest_diff, base_n,
  player-level, period) crossed with role/rest.
"""
import numpy as np


def _m(x):
    return np.asarray(x, dtype=bool)


def build_real_variants(d):
    """Return list of dicts: {rule, family, mask (np bool array aligned to d)}."""
    p = d["price"]
    sr = d["base_start_rate_l10"]
    l5 = d["base_l5_min"]
    l10 = d["base_l10_min"]
    seas = d["base_season_min"]
    sp = d["abs_spread"]
    dnp = d["base_dnp_l5"]
    bn = d["base_n"]
    mt = d["mtype"].astype(str)
    ha = d["home_away"].astype(str)
    prot = d["prot"]
    is_prop = d["is_prop"] == True

    P8085 = p < 0.85
    P8590 = (p >= 0.85) & (p < 0.90)
    P9095 = p >= 0.90
    ss = (sr > 0) & (sr <= 0.5)          # unstable sometimes-starter (strict)
    snev = sr == 0                        # never started
    sal = sr >= 0.8                       # locked starter
    l5low = l5 < 25
    l5high = l5 >= 30
    dnp1 = dnp >= 1
    dnp2 = dnp >= 2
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
    tb2b_or = d["team_b2b_opp_rested"] == 1
    acc_neg = (l5 - l10) <= -2
    acc_pos = (l5 - l10) >= 4
    shift5 = (l5 - seas).abs() >= 5
    tr10p = (l10 - seas) >= 3
    tr10n = (l10 - seas) <= -3
    nlow = bn <= 10
    home = ha == "home"
    away = ha == "away"
    sp_lo = sp <= 4
    sp_mid = (sp >= 6) & (sp < 12)
    sp_hi = sp >= 12
    sp_9 = sp >= 9
    gline = ~is_prop
    per = d["period"].astype(str) == "period"

    def R(name, fam, mask):
        return {"rule": name, "family": fam, "mask": _m(mask)}

    v = []
    # ---- T1: band x role/minutes x rest (depth-3 of sweep dims) ----
    f = "triple_band_role_rest_r3"
    v += [
        R("P8085 & start_sometimes & b2b", f, P8085 & ss & b2b),
        R("P8085 & start_sometimes & rest2", f, P8085 & ss & rest2),
        R("P8085 & start_sometimes & rest3+", f, P8085 & ss & rest3p),
        R("P8590 & start_sometimes & b2b", f, P8590 & ss & b2b),
        R("P8590 & start_sometimes & rest3+", f, P8590 & ss & rest3p),
        R("P9095 & start_sometimes & b2b", f, P9095 & ss & b2b),
        R("P9095 & start_sometimes & rest3+", f, P9095 & ss & rest3p),
        R("P8085 & start_never & rest2", f, P8085 & snev & rest2),
        R("P8085 & start_never & b2b", f, P8085 & snev & b2b),
        R("P8590 & start_never & b2b", f, P8590 & snev & b2b),
        R("P8085 & start_always & b2b", f, P8085 & sal & b2b),
        R("P8590 & start_always & b2b", f, P8590 & sal & b2b),
        R("P8085 & l5<25 & b2b", f, P8085 & l5low & b2b),
        R("P8085 & l5<25 & rest2", f, P8085 & l5low & rest2),
        R("P8085 & l5<25 & rest3+", f, P8085 & l5low & rest3p),
        R("P8590 & l5<25 & b2b", f, P8590 & l5low & b2b),
        R("P9095 & l5<25 & b2b", f, P9095 & l5low & b2b),
        R("P8085 & l5>=30 & b2b", f, P8085 & l5high & b2b),
        R("P8085 & dnp_l5>=1 & b2b", f, P8085 & dnp1 & b2b),
        R("P8085 & dnp_l5>=1 & rest2", f, P8085 & dnp1 & rest2),
        R("P8085 & dnp_l5>=2", f, P8085 & dnp2),
        R("P8085 & away & b2b", f, P8085 & away & b2b),
        R("P8085 & home & b2b", f, P8085 & home & b2b),
        R("P8085 & away & start_sometimes", f, P8085 & away & ss),
        R("P8085 & home & start_sometimes", f, P8085 & home & ss),
    ]

    # ---- T2: role/minutes x schedule density & trend (features outside sweep dims) ----
    f = "role_x_density_r3"
    v += [
        R("three_in_four & start_sometimes", f, t34 & ss),
        R("three_in_four & start_never", f, t34 & snev),
        R("three_in_four & l5<25", f, t34 & l5low),
        R("three_in_four & dnp_l5>=1", f, t34 & dnp1),
        R("next_short & start_sometimes", f, nsh & ss),
        R("next_short & l5<25", f, nsh & l5low),
        R("next_short & dnp_l5>=1", f, nsh & dnp1),
        R("b2b_road & start_sometimes", f, b2br & ss),
        R("b2b_road & l5<25", f, b2br & l5low),
        R("away_streak_ge2 & start_sometimes", f, aws & ss),
        R("away_streak_ge2 & l5<25", f, aws & l5low),
        R("rest_diff>=1 & start_sometimes", f, rdf & ss),
        R("rest_adv2 & l5<25", f, radv2 & l5low),
        R("opp_rested3 & start_sometimes", f, orest & ss),
        R("team_b2b_opp_rested & l5<25", f, tb2b_or & l5low),
        R("min_accel<=-2 & b2b", f, acc_neg & b2b),
        R("min_accel<=-2 & rest3+", f, acc_neg & rest3p),
        R("min_accel>=4 & b2b", f, acc_pos & b2b),
        R("|l5-season|>=5 & b2b", f, shift5 & b2b),
        R("|l5-season|>=5 & three_in_four", f, shift5 & t34),
        R("min_trend_l10>=3 & b2b", f, tr10p & b2b),
        R("min_trend_l10<=-3 & b2b", f, tr10n & b2b),
    ]

    # ---- T3: price band x density/trend (non-dup vs pass1/pass2) ----
    f = "band_x_density_r3"
    v += [
        R("P8590 & next_short", f, P8590 & nsh),
        R("P9095 & next_short", f, P9095 & nsh),
        R("P8085 & away_streak_ge2", f, P8085 & aws),
        R("P8590 & away_streak_ge2", f, P8590 & aws),
        R("P9095 & away_streak_ge2", f, P9095 & aws),
        R("P8085 & rest_diff>=1", f, P8085 & rdf),
        R("P8590 & rest_diff>=1", f, P8590 & rdf),
        R("P9095 & rest_diff>=1", f, P9095 & rdf),
        R("P8085 & |l5-season|>=5", f, P8085 & shift5),
        R("P8590 & |l5-season|>=5", f, P8590 & shift5),
        R("P9095 & |l5-season|>=5", f, P9095 & shift5),
        R("P8085 & min_trend_l10>=3", f, P8085 & tr10p),
        R("P8085 & min_trend_l10<=-3", f, P8085 & tr10n),
        R("P8085 & base_n<=10", f, P8085 & nlow),
        R("P8590 & base_n<=10", f, P8590 & nlow),
        R("P8590 & min_accel<=-2", f, P8590 & acc_neg),
        R("P9095 & min_accel<=-2", f, P9095 & acc_neg),
        R("P8590 & b2b_road", f, P8590 & b2br),
        R("P9095 & b2b_road", f, P9095 & b2br),
        R("P8085 & opp_rested3", f, P8085 & orest),
        R("P8085 & team_b2b_opp_rested", f, P8085 & tb2b_or),
    ]

    # ---- T4: mtype x density/trend ----
    f = "mtype_x_density_r3"
    pts, reb, ast, tpt, pra = (mt == "prop_pts"), (mt == "prop_reb"), (mt == "prop_ast"), (mt == "prop_3pt"), (mt == "prop_pra")
    spread_m, total_m, tt_m = (mt == "spread"), (mt == "total"), (mt == "team_total")
    v += [
        R("prop_pts & rest_diff>=1", f, pts & rdf),
        R("prop_reb & rest_diff>=1", f, reb & rdf),
        R("prop_ast & rest_diff>=1", f, ast & rdf),
        R("prop_pts & away_streak_ge2", f, pts & aws),
        R("prop_reb & away_streak_ge2", f, reb & aws),
        R("prop_pts & |l5-season|>=5", f, pts & shift5),
        R("prop_reb & |l5-season|>=5", f, reb & shift5),
        R("prop_ast & |l5-season|>=5", f, ast & shift5),
        R("prop_3pt & |l5-season|>=5", f, tpt & shift5),
        R("prop_pra & |l5-season|>=5", f, pra & shift5),
        R("prop_pts & min_trend_l10>=3", f, pts & tr10p),
        R("prop_pts & base_n<=10", f, pts & nlow),
        R("prop_reb & base_n<=10", f, reb & nlow),
        R("spread & rest_diff>=1", f, spread_m & rdf),
        R("total & rest_diff>=1", f, total_m & rdf),
        R("team_total & rest_diff>=1", f, tt_m & rdf),
        R("spread & away_streak_ge2", f, spread_m & aws),
        R("game lines & away_streak_ge2", f, gline & aws),
        R("game lines & |l5-season|>=5", f, gline & shift5),
        R("game lines & rest_diff>=1", f, gline & rdf),
    ]

    # ---- T5: situational spread x rest/role (triples) ----
    f = "spread_situational_r3"
    v += [
        R("abs_spread<=4 & start_sometimes", f, sp_lo & ss),
        R("abs_spread<=4 & three_in_four", f, sp_lo & t34),
        R("abs_spread<=4 & start_always & l5>=30", f, sp_lo & sal & l5high),
        R("abs_spread>=12 & rest3+", f, sp_hi & rest3p),
        R("abs_spread>=12 & next_short", f, sp_hi & nsh),
        R("abs_spread>=12 & start_never", f, sp_hi & snev),
        R("abs_spread[6,12) & start_sometimes", f, sp_mid & ss),
        R("abs_spread[6,12) & |l5-season|>=5", f, sp_mid & shift5),
        R("abs_spread>=9 & b2b & props", f, sp_9 & b2b & is_prop),
        R("abs_spread>=9 & three_in_four & props", f, sp_9 & t34 & is_prop),
        R("abs_spread>=9 & start_always & props", f, sp_9 & sal & is_prop),
        R("abs_spread<=4 & rest3+ & props", f, sp_lo & rest3p & is_prop),
    ]

    # ---- T6: meta (prot/period) + props x role x rest ----
    f = "meta_role_rest_r3"
    v += [
        R("prot & |l5-season|>=5", f, prot & shift5),
        R("prot & min_accel<=-2", f, prot & acc_neg),
        R("prot & away_streak_ge2", f, prot & aws),
        R("prot & rest_diff>=1", f, prot & rdf),
        R("props & start_sometimes & b2b", f, is_prop & ss & b2b),
        R("props & start_sometimes & rest3+", f, is_prop & ss & rest3p),
        R("props & l5<25 & rest3+", f, is_prop & l5low & rest3p),
        R("1Q/1H period leg", f, per),
        R("1Q/1H & start_always", f, per & sal),
        R("1Q/1H & b2b", f, per & b2b),
    ]
    return v


def build_kalshi_variants(k):
    """New Kalshi quote-universe variants (supporting replication family)."""
    rest_s = k["rest_s"]
    rdf = k["rest_diff"] >= 1
    rdf2 = k["rest_diff"] >= 2
    b2b = k["b2b_s"] == 1
    # home flag derived from game_key (last 3 chars = home abbrev) vs team
    home3 = k["game_key"].astype(str).str[-3:]
    home = (k["team_std"].astype(str) == home3) & k["team_std"].notna()
    away = (~home) & k["team_std"].notna()
    aws = k["away_streak_ge2"] == 1
    n4 = k["next4_ge3"] == 1
    r5 = k["road5_ge3"] == 1
    props = k["stat_family"].isin(["PTS", "REB", "AST", "3PM"])
    pts = k["stat_family"] == "PTS"
    reb = k["stat_family"] == "REB"
    sprd = k["stat_family"] == "Spread"
    tot = k["stat_family"] == "Total"
    ask = k["ask"]
    qm = k["quote_minutes_before_start"]
    side_no = k["side"].astype(str).str.lower() == "no"
    rest2 = rest_s == 2
    rest3p = rest_s >= 3

    def R(name, fam, mask):
        return {"rule": name, "family": fam, "mask": np.asarray(mask.fillna(False) if hasattr(mask, "fillna") else mask, dtype=bool)}

    v = [
        R("K: rest_s==2", "kalshi_r3", rest2),
        R("K: rest_diff>=2 (same mask as pass2 K: rest_adv2 - replication)", "kalshi_r3", rdf2),
        R("K: b2b_home", "kalshi_r3", b2b & home),
        R("K: away & b2b (same mask as pass2 K: b2b_road - replication)", "kalshi_r3", away & b2b),
        R("K: away_streak>=3", "kalshi_r3", k["away_streak"] >= 3),
        R("K: road5_ge3 & rest3+", "kalshi_r3", r5 & rest3p),
        R("K: props & rest_s==2", "kalshi_r3", props & rest2),
        R("K: props & away_streak_ge2", "kalshi_r3", props & aws),
        R("K: props & rest_diff>=1", "kalshi_r3", props & rdf),
        R("K: PTS & rest_s==2", "kalshi_r3", pts & rest2),
        R("K: REB & rest_s==2", "kalshi_r3", reb & rest2),
        R("K: ask<0.90 & rest_s==2", "kalshi_r3", (ask < 0.90) & rest2),
        R("K: ask>=0.90 & rest_diff>=1", "kalshi_r3", (ask >= 0.90) & rdf),
        R("K: quote<60m & rest_diff>=1", "kalshi_r3", (qm < 60) & rdf),
        R("K: side=no & away_streak_ge2", "kalshi_r3", side_no & aws),
        R("K: Spread & rest_s==2", "kalshi_r3", sprd & rest2),
        R("K: Spread & rest_diff>=1", "kalshi_r3", sprd & rdf),
        R("K: b2b & away_streak_ge2", "kalshi_r3", b2b & aws),
        R("K: rest3+ & away_streak_ge2", "kalshi_r3", rest3p & aws),
        R("K: Total & game any_b2b_s (same mask as pass2 K total & game any_b2b - replication)", "kalshi_r3", tot & (k["game_any_b2b_s"] == 1)) if "game_any_b2b_s" in k.columns else None,
        R("K: props & game any_next_short", "kalshi_r3", props & (k["game_any_next_short"] == 1)) if "game_any_next_short" in k.columns else None,
    ]
    return [x for x in v if x is not None]


def build_fs_descriptive(tr):
    """FS multi-season SYNTHETIC zero-vig descriptive splits (NO edge/ROI claims)."""
    def R(name, fam, mask):
        return {"rule": name, "family": fam, "mask": np.asarray(mask.fillna(False), dtype=bool)}

    f = "fs_descriptive_r3"
    b2b = tr["f_b2b"] == 1
    t34 = tr["f_three_in_four"] == 1
    ob2b = tr["f_opp_b2b"] == 1
    p20 = tr["f_pct_min20"] < 0.5
    p24 = tr["f_pct_min24"] < 0.5
    return [
        R("f_rest_days>=4", f, tr["f_rest_days"] >= 4),
        R("f_rest_days==2 & f_pct_min24<0.5", f, (tr["f_rest_days"] == 2) & p24),
        R("f_b2b==1 & f_pct_min20<0.5", f, b2b & p20),
        R("f_three_in_four==1 & f_pct_min20<0.5", f, t34 & p20),
        R("f_opp_b2b==1 & f_pct_min24<0.5", f, ob2b & p24),
        R("f_opp_b2b==1 & f_pct_min20<0.5", f, ob2b & p20),
        R("f_b2b==1 & f_min_sd>=6", f, b2b & (tr["f_min_sd"] >= 6)),
        R("f_pct_min20<0.5 & f_abs_spread>=9", f, p20 & (tr["f_abs_spread"] >= 9)),
        R("f_b2b==1 & f_abs_spread>=9", f, b2b & (tr["f_abs_spread"] >= 9)),
        R("f_n_prior<=15 & f_b2b==1", f, (tr["f_n_prior"] <= 15) & b2b),
        R("f_n_prior<=15 & f_pct_min20<0.5", f, (tr["f_n_prior"] <= 15) & p20),
        R("f_blowout_rate>=0.4 & f_pct_min24<0.5", f, (tr["f_blowout_rate"] >= 0.4) & p24),
        R("f_three_in_four==1 & f_min_mean>=30", f, t34 & (tr["f_min_mean"] >= 30)),
        R("f_b2b==1 & f_min_mean>=30", f, b2b & (tr["f_min_mean"] >= 30)),
        R("f_travel>=500 & f_pct_min24<0.5", f, (tr["f_travel"] >= 500) & p24),
        R("f_tz<=-1 & f_pct_min24<0.5", f, (tr["f_tz"] <= -1) & p24),
    ]
