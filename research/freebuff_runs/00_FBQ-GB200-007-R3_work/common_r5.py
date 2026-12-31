#!/usr/bin/env python3
"""GB200-007-R3 shared helpers (NBA only, pregame-knowable features).
Research only; all inputs read-only; schedule UTC -> America/New_York ET slate dates.
Extends refill3 (common_r4) with NEW pregame schedule/load/altitude features.
"""
import math
import numpy as np
import pandas as pd
from scipy import stats

ROOT = "/workspace/master-betting"
DATA = "/workspace/master-betting/research/gb200_zero_miss/inputs"
WORK = "/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-007-R3_work"
SCHED = "/workspace/master-betting/data/lake/sport=nba/table=schedule/season=2027/part.parquet"
BAND_LO, BAND_HI = 0.80, 0.95
FOLD_CUTS = ("2026-12-03", "2026-12-18")
ABBR_MAP = {"GS": "GSW", "NO": "NOP", "NY": "NYK", "SA": "SAS", "UTAH": "UTA", "WSH": "WAS"}
STATE_TZ = {}
for _off, _states in {
    0: "CT DE DC FL GA IN KY MA MD ME NC NH NJ NY OH PA RI SC VA VT WV ON".split(),
    -1: "AL AR IA IL KS LA MN MO MS ND NE OK SD TN TX WI".split(),
    -2: "AZ CO ID MT NM UT WY".split(),
    -3: "AK CA HI NV OR WA".split(),
}.items():
    for _st in _states:
        STATE_TZ[_st] = _off


def std_abbr(x):
    return ABBR_MAP.get(x, x)


def _window_counts(dates, w):
    ds = list(dates)
    return [sum(1 for j in range(i + 1) if 0 <= (d - ds[j]).days <= w) for i, d in enumerate(ds)]


def build_schedule():
    s = pd.read_parquet(SCHED)
    s["dt_utc"] = pd.to_datetime(s["date"], utc=True)
    et = s["dt_utc"].dt.tz_convert("America/New_York")
    s["slate_date"] = et.dt.strftime("%Y-%m-%d")
    s["gk_date"] = et.dt.strftime("%y%b%d").str.upper()
    s["et_hour"] = et.dt.hour.astype(int)
    s["et_dow"] = et.dt.dayofweek.astype(int)
    s["et_month"] = et.dt.month.astype(int)
    if "season_type" in s.columns:
        s = s[s["season_type"] == 2].copy()
    s["away3"] = s["away_abbreviation"].map(std_abbr)
    s["home3"] = s["home_abbreviation"].map(std_abbr)
    s["gk"] = s["gk_date"] + s["away3"] + s["home3"]
    s["sd"] = pd.to_datetime(s["slate_date"])
    s["away3"] = s["away3"].astype(str)
    s["home3"] = s["home3"].astype(str)
    s["venue_tz"] = s["venue_address_state"].map(STATE_TZ)
    s.loc[s["home_location"].astype(str).str.contains("Toronto", na=False), "venue_tz"] = 0
    s["venue_tz"] = s["venue_tz"].fillna(0).astype(int)
    s["neutral_site"] = s["neutral_site"].fillna(False).astype(int) if "neutral_site" in s.columns else 0
    s["venue_altitude"] = (s["home3"].isin(["DEN", "UTA"]) & (s["neutral_site"] == 0)).astype(int)
    s["venue_denver"] = ((s["home3"] == "DEN") & (s["neutral_site"] == 0)).astype(int)
    s["slate_n_games"] = s.groupby("slate_date")["gk"].transform("nunique").astype(int)

    long = []
    for r in s.itertuples():
        long.append((r.away3, r.home3, r.sd, r.gk, 0, r.slate_date))
        long.append((r.home3, r.away3, r.sd, r.gk, 1, r.slate_date))
    tg = pd.DataFrame(long, columns=["team", "opp", "sd", "gk", "home", "slate_date"])
    tg = tg.drop_duplicates(["team", "sd"]).sort_values(["team", "sd"]).reset_index(drop=True)

    out = []
    for team, grp in tg.groupby("team", sort=False):
        grp = grp.sort_values("sd").copy()
        ds = list(grp["sd"])
        homes = list(grp["home"])
        rest = [np.nan] + [(ds[i] - ds[i - 1]).days for i in range(1, len(ds))]
        b2b = [0 if (not pd.notna(x) or x != 1) else 1 for x in rest]
        prev_b2b = [0] + b2b[:-1]
        b3b = [1 if (b2b[i] == 1 and prev_b2b[i] == 1) else 0 for i in range(len(ds))]
        g3 = _window_counts(ds, 2)
        g4 = _window_counts(ds, 3)
        g5 = _window_counts(ds, 4)
        g6 = _window_counts(ds, 5)
        g7 = _window_counts(ds, 6)
        g8 = _window_counts(ds, 7)
        g10 = _window_counts(ds, 9)
        g14 = _window_counts(ds, 13)
        gp_season = list(range(1, len(ds) + 1))
        b2b_long = [1 if (rest[i] == 1 and i >= 2 and pd.notna(rest[i - 1]) and rest[i - 1] >= 3) else 0
                    for i in range(len(ds))]
        b2b_short = [1 if (rest[i] == 1 and i >= 2 and pd.notna(rest[i - 1]) and rest[i - 1] == 2) else 0
                     for i in range(len(ds))]
        prev_home = [np.nan] + [homes[i - 1] for i in range(1, len(ds))]
        next_gap = [(ds[i + 1] - ds[i]).days if i + 1 < len(ds) else np.nan for i in range(len(ds))]
        next7 = [sum(1 for j in range(i + 1, len(ds)) if 0 < (ds[j] - ds[i]).days <= 7) for i in range(len(ds))]
        next4 = [sum(1 for j in range(i + 1, len(ds)) if 0 < (ds[j] - ds[i]).days <= 4) for i in range(len(ds))]
        away_streak, home_streak = [], []
        a, h = 0, 0
        for i in range(len(ds)):
            if homes[i] == 0:
                a += 1
                h = 0
            else:
                h += 1
                a = 0
            away_streak.append(a)
            home_streak.append(h)
        away5 = [sum(1 for j in range(i + 1) if 0 <= (ds[i] - ds[j]).days <= 4 and homes[j] == 0)
                 for i in range(len(ds))]
        tmp = pd.DataFrame({
            "team": team, "opp": grp["opp"].values, "sd": grp["sd"].values,
            "gk": grp["gk"].values, "home": grp["home"].values,
            "rest_s": rest, "b2b_s": b2b, "b3b_s": b3b,
            "g3": g3, "g4": g4, "g5": g5, "g6": g6, "g7": g7, "g8": g8, "g10": g10, "g14": g14,
            "next_gap": next_gap, "next7": next7, "next4": next4,
            "away_streak": away_streak, "home_streak": home_streak,
            "away5": away5, "gp_season": gp_season,
            "b2b_long": b2b_long, "b2b_short": b2b_short, "prev_home": prev_home,
        })
        out.append(tmp)
    tg = pd.concat(out, ignore_index=True)
    tg["three_in_four"] = (tg["g4"] >= 3).astype(int)
    tg["four_in_five"] = (tg["g5"] >= 4).astype(int)
    tg["three_in_five"] = (tg["g5"] >= 3).astype(int)
    tg["four_in_six"] = (tg["g6"] >= 4).astype(int)
    tg["five_in_seven"] = (tg["g7"] >= 5).astype(int)
    tg["four_in_seven"] = (tg["g7"] >= 4).astype(int)
    tg["six_in_ten"] = (tg["g10"] >= 6).astype(int)
    tg["next_short"] = (tg["next_gap"] <= 1).astype(int)
    tg["next7_ge4"] = (tg["next7"] >= 4).astype(int)
    tg["next4_ge3"] = (tg["next4"] >= 3).astype(int)
    tg["road5_ge3"] = (tg["away5"] >= 3).astype(int)
    tg["away_streak_ge2"] = (tg["away_streak"] >= 2).astype(int)
    tg["away_streak_ge3"] = (tg["away_streak"] >= 3).astype(int)
    tg["home_streak_ge3"] = (tg["home_streak"] >= 3).astype(int)
    tg["b2b_road"] = ((tg["b2b_s"] == 1) & (tg["home"] == 0)).astype(int)
    tg["b2b_home"] = ((tg["b2b_s"] == 1) & (tg["home"] == 1)).astype(int)

    opp_map = tg.set_index(["team", "gk"])[["rest_s", "b2b_s", "three_in_four", "four_in_five",
                                              "g7", "g10", "next_short"]]
    keys = list(zip(tg["opp"], tg["gk"]))
    for c in ["rest_s", "b2b_s", "three_in_four", "four_in_five", "g7", "g10", "next_short"]:
        tg[f"opp_{c}"] = [opp_map.loc[k, c] if k in opp_map.index else np.nan for k in keys]
    tg["rest_diff"] = tg["rest_s"] - tg["opp_rest_s"]
    tg["density_diff"] = tg["g7"] - tg["opp_g7"]
    tg["rest_adv2"] = (tg["rest_diff"] >= 2).astype(int)
    tg["rest_disadv2"] = (tg["rest_diff"] <= -2).astype(int)
    tg["both_three_in_four"] = ((tg["three_in_four"] == 1) & (tg["opp_three_in_four"] == 1)).astype(int)
    tg["both_b2b"] = ((tg["b2b_s"] == 1) & (tg["opp_b2b_s"] == 1)).astype(int)
    tg["team_b2b_opp_rested"] = ((tg["b2b_s"] == 1) & (tg["opp_b2b_s"] == 0)).astype(int)
    tg["opp_rested3"] = (tg["opp_rest_s"] >= 3).astype(int)
    tg["home_after_road"] = ((tg["home"] == 1) & (tg["prev_home"] == 0)).astype(int)
    tg["first_road_game"] = ((tg["home"] == 0) & (tg["prev_home"] == 1)).astype(int)
    tg["road_trip_ge3"] = (tg["away_streak"] >= 3).astype(int)

    # team home timezone (pregame static) and game venue timezone
    home_tz = s.groupby("home3")["venue_tz"].agg(lambda x: int(x.mode().iloc[0])).to_dict()
    tg["team_home_tz"] = tg["team"].map(home_tz).fillna(0).astype(int)
    ginfo = s[["gk", "venue_tz", "et_hour", "et_dow", "et_month", "neutral_site",
               "venue_altitude", "venue_denver", "slate_n_games"]].drop_duplicates("gk")
    tg = tg.merge(ginfo, on="gk", how="left", suffixes=("", "_g"))
    if "venue_tz_g" in tg.columns:
        tg["venue_tz"] = tg["venue_tz_g"]
        tg = tg.drop(columns=["venue_tz_g"])
    tg["tz_shift"] = tg["team_home_tz"] - tg["venue_tz"]
    tg["tz_east"] = (tg["tz_shift"] < 0).astype(int)
    tg["tz_west"] = (tg["tz_shift"] > 0).astype(int)
    tg["tz_cross2"] = (tg["tz_shift"].abs() >= 2).astype(int)
    tg["tz_cross3"] = (tg["tz_shift"].abs() >= 3).astype(int)
    tg["tz_west2"] = (tg["tz_shift"] >= 2).astype(int)
    tg["tz_east2"] = (tg["tz_shift"] <= -2).astype(int)
    tg["late_et"] = (tg["et_hour"] >= 21).astype(int)
    tg["early_et"] = (tg["et_hour"] <= 19).astype(int)
    tg["weekend"] = (tg["et_dow"] >= 5).astype(int)
    tg["midweek"] = tg["et_dow"].isin([1, 2, 3]).astype(int)

    gcols = ["b2b_s", "b3b_s", "b2b_long", "b2b_short", "three_in_four", "four_in_five", "three_in_five", "four_in_six",
             "five_in_seven", "next_short", "next7_ge4", "next4_ge3", "b2b_road",
             "late_et", "early_et", "weekend", "midweek", "neutral_site"]
    glev = tg.groupby("gk")[gcols].agg(["max", "min"])
    glev.columns = [f"game_{'any' if b == 'max' else 'both'}_{c}" for c, b in glev.columns]
    glev = glev.reset_index()
    ginfo2 = tg[["gk", "et_hour", "et_dow", "et_month", "venue_tz",
                 "venue_altitude", "venue_denver", "slate_n_games"]].drop_duplicates("gk")
    glev = glev.merge(ginfo2, on="gk", how="left")
    return tg, glev


TEAM_FEAT_COLS = [
    "rest_s", "b2b_s", "b3b_s", "three_in_four", "four_in_five", "three_in_five",
    "four_in_six", "five_in_seven", "four_in_seven", "six_in_ten", "next_gap",
    "next7", "next4", "next_short", "next7_ge4", "next4_ge3", "away5", "road5_ge3",
    "away_streak", "away_streak_ge2", "away_streak_ge3", "home_streak", "home_streak_ge3",
    "b2b_road", "b2b_home", "g3", "g7", "g8", "g10", "g14",
    "opp_rest_s", "opp_b2b_s", "opp_three_in_four", "opp_four_in_five", "opp_g7",
    "opp_g10", "opp_next_short", "rest_diff", "density_diff", "rest_adv2", "rest_disadv2",
    "both_three_in_four", "both_b2b", "team_b2b_opp_rested", "opp_rested3",
    "tz_shift", "tz_east", "tz_west", "tz_cross2", "tz_cross3", "tz_west2", "tz_east2",
    "late_et", "early_et", "weekend", "midweek", "et_hour", "et_dow", "et_month",
    "neutral_site", "venue_altitude", "venue_denver", "slate_n_games", "gp_season",
    "b2b_long", "b2b_short", "prev_home", "home_after_road", "first_road_game",
    "road_trip_ge3",
]


def enrich_team_game(df, team_col, gk_col):
    tg, glev = build_schedule()
    tg2 = tg[["team", "gk"] + TEAM_FEAT_COLS].copy()
    out = df.merge(tg2, left_on=[team_col, gk_col], right_on=["team", "gk"], how="left")
    if "team_x" in out.columns:
        out["team"] = out["team_x"]
        out = out.drop(columns=["team_x", "team_y"])
    out = out.merge(glev, left_on=gk_col, right_on="gk", how="left", suffixes=("", "_glev"))
    if "gk_glev" in out.columns:
        out = out.drop(columns=["gk_glev"])
    return out, tg, glev


def assign_folds(df):
    d = df["placed_date"].astype(str)
    f = np.zeros(len(df), dtype=int)
    f[d <= FOLD_CUTS[0]] = 1
    f[(d > FOLD_CUTS[0]) & (d <= FOLD_CUTS[1])] = 2
    f[d > FOLD_CUTS[1]] = 3
    return f


def in_band(df):
    return (df["price"] >= BAND_LO) & (df["price"] < BAND_HI)


def load_real():
    df = pd.read_parquet(f"{DATA}/real_distinct_legs.parquet")
    nba = df[df["sport"].astype(str).str.lower() == "nba"].copy()
    nba["is_prop"] = nba["mtype"].astype(str).str.startswith("prop")
    out, tg, glev = enrich_team_game(nba, "subject_team", "game_key")
    out["min_trend"] = out["base_l5_min"] - out["base_season_min"]
    out["min_accel"] = out["base_l5_min"] - out["base_l10_min"]
    out["min_trend_l10"] = out["base_l10_min"] - out["base_season_min"]
    out["min_abs_shift"] = (out["base_l5_min"] - out["base_season_min"]).abs()
    out["min_ratio"] = out["base_l5_min"] / out["base_season_min"].replace(0, np.nan)
    out["start_sometimes"] = ((out["base_start_rate_l10"] > 0) & (out["base_start_rate_l10"] <= 0.5)).astype(int)
    out["model_gap"] = out["price"] - out["model_p"]
    out["cal_gap"] = out["price"] - out["cal_p"]
    ist = out["injury_status"].astype(str).str.lower()
    out["injury_listed"] = (out["injury_status"].notna() & ~ist.str.contains("not listed", na=False)).astype(int)
    out["injury_notlisted"] = (out["injury_status"].notna() & ist.str.contains("not listed", na=False)).astype(int)
    out["proj_vs_l5"] = out["proj_min_logged"] - out["base_l5_min"]
    out["month"] = pd.to_datetime(out["placed_date"]).dt.month
    out["fold"] = assign_folds(out)
    return out, tg, glev


def load_kalshi():
    d = pd.read_csv(f"{DATA}/kalshi_legs_85_95.csv.gz")
    nb = d[d["sport"].astype(str).str.upper() == "NBA"].copy()
    code = nb["game"].astype(str).str.replace("NBA:", "", regex=False)
    date_tok = code.str[:7]
    rest = code.str[7:]
    away = rest.str[:3].map(std_abbr)
    home = rest.str[3:6].map(std_abbr)
    nb["game_key"] = date_tok + away + home
    et = pd.to_datetime(nb["date"]).dt.tz_localize("America/New_York")
    nb["slate_date"] = et.dt.strftime("%Y-%m-%d")
    nb["et_dow"] = et.dt.dayofweek
    nb["team_std"] = nb["team"].map(lambda x: std_abbr(x) if pd.notna(x) else np.nan)
    nb["mid"] = (nb["bid"] + nb["ask"]) / 2.0
    nb["width"] = nb["ask"] - nb["bid"]
    nb["hit"] = nb["outcome_hit"].astype(int)
    nb["placed_date"] = nb["date"].astype(str)
    nb["fold"] = assign_folds(nb)
    out, tg, glev = enrich_team_game(nb, "team_std", "game_key")
    out["placed_date"] = out["date"]
    out["month"] = pd.to_datetime(out["date"]).dt.month
    return out, tg, glev


def wilson_lo(hits, n, z=1.96):
    if n <= 0:
        return np.nan
    p = hits / n
    den = 1 + z * z / n
    cen = p + z * z / (2 * n)
    rad = z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n)
    return (cen - rad) / den


def cluster_p(r, clusters):
    r = np.asarray(r, dtype=float)
    n = len(r)
    if n < 3:
        return np.nan
    mu = r.mean()
    s = pd.Series(r).groupby(pd.Series(np.asarray(clusters)).values)
    sums = s.sum().values
    sizes = s.size().values
    G = len(sums)
    if G < 2:
        return np.nan
    cs = sums - sizes * mu
    var = (G / (G - 1.0)) * np.sum(cs ** 2) / (n ** 2)
    if var <= 1e-18:
        return 0.0 if abs(mu) > 1e-12 else 1.0
    t = mu / math.sqrt(var)
    return float(2 * stats.t.sf(abs(t), df=G - 1))


def summarize(df, mask, price_col="price", min_fold_n=5, use_folds=True):
    sub = df[mask]
    n = int(len(sub))
    if n == 0:
        return {"n": 0, "games": 0, "dates": 0, "hits": 0, "hit": None, "price": None, "edge": None,
                "wilson_lo": None, "p_game": None, "p_date": None, "p_binom": None,
                "p_cons": None, "folds": {}, "fold_n_valid": 0, "fold_same_sign": 0,
                "fold_min_edge": None, "fold_stable": False}
    hits = int(sub["hit"].sum())
    hit = hits / n
    price = float(sub[price_col].mean())
    edge = hit - price
    r = (sub["hit"].values - sub[price_col].values)
    p_game = cluster_p(r, sub["game_key"].values) if n >= 3 else np.nan
    p_date = cluster_p(r, sub["placed_date"].values) if n >= 3 else np.nan
    try:
        p_binom = float(stats.binomtest(hits, n, p=min(max(price, 1e-9), 1 - 1e-9),
                                        alternative="two-sided").pvalue)
    except Exception:
        p_binom = np.nan
    ps = [p for p in (p_game, p_date, p_binom) if p is not None and pd.notna(p)]
    p_cons = max(ps) if ps else 1.0

    folds = {}
    valid_edges = []
    for f in (1, 2, 3):
        fs = sub[sub["fold"] == f]
        nf = int(len(fs))
        if nf == 0:
            folds[f] = {"n": 0, "hit": None, "price": None, "edge": None}
            continue
        hf = float(fs["hit"].mean())
        pf = float(fs[price_col].mean())
        ef = hf - pf
        folds[f] = {"n": nf, "hit": hf, "price": pf, "edge": ef}
        if nf >= min_fold_n:
            valid_edges.append(ef)
    same_sign = sum(1 for e in valid_edges if np.sign(e) == np.sign(edge) and e != 0)
    fold_stable = (use_folds and len(valid_edges) >= 2 and same_sign == len(valid_edges)
                   and min(abs(e) for e in valid_edges) >= 0.005)
    return {
        "n": n, "games": int(sub["game_key"].nunique()), "dates": int(sub["placed_date"].nunique()),
        "hits": hits, "hit": hit, "price": price, "edge": edge,
        "wilson_lo": wilson_lo(hits, n),
        "p_game": None if pd.isna(p_game) else p_game,
        "p_date": None if pd.isna(p_date) else p_date,
        "p_binom": None if pd.isna(p_binom) else p_binom,
        "p_cons": p_cons,
        "folds": folds, "fold_n_valid": len(valid_edges), "fold_same_sign": same_sign,
        "fold_min_edge": float(min(valid_edges)) if valid_edges else None,
        "fold_stable": bool(fold_stable),
    }


def bh_pass(pvals, q=0.10):
    p = np.asarray([1.0 if (x is None or pd.isna(x)) else float(x) for x in pvals])
    m = len(p)
    if m == 0:
        return np.array([]), np.array([]), np.array([], dtype=bool)
    order = np.argsort(p)
    ranked = p[order]
    qv = np.empty(m)
    prev = 1.0
    for i in range(m - 1, -1, -1):
        val = min(prev, ranked[i] * m / (i + 1))
        qv[i] = val
        prev = val
    out = np.empty(m)
    out[order] = qv
    return out, ranked, out <= q


def clean_json(o):
    if isinstance(o, dict):
        return {str(k): clean_json(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean_json(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        v = float(o)
        return None if (math.isnan(v) or math.isinf(v)) else v
    if isinstance(o, (np.bool_,)):
        return bool(o)
    return o
