#!/usr/bin/env python3
"""GB200-023 shared helpers: NCAAB minutes/role/rest/3-in-4/blowout lane.

Research only. Read-only inputs. No DB opens. All writes stay in the work dir
or the lane report path.
"""
import math
import re
import numpy as np
import pandas as pd
from scipy import stats
from difflib import SequenceMatcher

ROOT = "/workspace/master-betting"
INPUTS = f"{ROOT}/research/gb200_zero_miss/inputs"
LAKE = f"{ROOT}/data/lake/sport=ncaab"
WORK = f"{ROOT}/research/freebuff_runs/gb200_023_ncaab_minutes_rest_work"

# Primary band, matching GB200-001 / GB200-007: 0.80 <= price < 0.95.
BAND_LO, BAND_HI = 0.80, 0.95
# Chronological discovery folds for real Kalshi legs (chosen from date/volume only).
FOLD_CUTS = ("2026-12-03", "2026-12-08")
HOLDOUT_START = "2026-12-28"


# ----------------------------------------------------------------------------- stats helpers
def wilson_lo(hits, n, z=1.96):
    if n <= 0:
        return np.nan
    p = hits / n
    den = 1 + z * z / n
    cen = p + z * z / (2 * n)
    rad = z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n)
    return (cen - rad) / den


def cluster_p(r, clusters):
    """Two-sided cluster-robust t-test p for mean(r) == 0."""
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


def cluster_p_diff(df, mask, cluster="game_key"):
    """Two-sided cluster-robust test for mean residual (hit - price) flagged vs rest."""
    r = (df["hit"].values - df["price"].values).astype(float)
    flag = np.asarray(mask.fillna(False) if hasattr(mask, "fillna") else mask, dtype=bool)
    n1 = int(flag.sum())
    n0 = int((~flag).sum())
    if n1 < 3 or n0 < 3:
        return np.nan, np.nan
    cl = df[cluster].values if isinstance(cluster, str) else np.asarray(cluster)
    codes, uniq = pd.factorize(pd.Series(cl))
    G = len(uniq)
    if G < 2:
        return np.nan, np.nan
    f = flag.astype(float)
    nf = 1.0 - f
    s1 = np.bincount(codes, weights=r * f, minlength=G)
    n1g = np.bincount(codes, weights=f, minlength=G)
    s0 = np.bincount(codes, weights=r * nf, minlength=G)
    n0g = np.bincount(codes, weights=nf, minlength=G)
    mu1 = s1.sum() / n1
    mu0 = s0.sum() / n0
    diff = mu1 - mu0
    IF = (s1 - n1g * mu1) / n1 - (s0 - n0g * mu0) / n0
    var = (G / (G - 1.0)) * np.sum(IF ** 2)
    if var <= 1e-18:
        return float(diff), (0.0 if abs(diff) > 1e-12 else 1.0)
    t = diff / math.sqrt(var)
    return float(diff), float(2 * stats.t.sf(abs(t), df=G - 1))


def assign_folds_real(df):
    d = df["placed_date"].astype(str)
    f = np.zeros(len(df), dtype=int)
    f[d <= FOLD_CUTS[0]] = 1
    f[(d > FOLD_CUTS[0]) & (d <= FOLD_CUTS[1])] = 2
    f[d > FOLD_CUTS[1]] = 3
    return f


def summarize(df, mask, cluster_game="game_key", cluster_date="slate_date", min_fold_n=5, folds=(1, 2, 3)):
    """Summary statistics for a boolean mask on a dataframe."""
    sub = df[mask.fillna(False) if hasattr(mask, "fillna") else mask]
    n = int(len(sub))
    if n == 0:
        return {"n": 0, "games": 0, "dates": 0, "hits": 0, "hit": None, "price": None, "edge": None,
                "wilson_lo": None, "p_game": None, "p_date": None, "p_binom": None,
                "p_cons": None, "folds": {}, "fold_n_valid": 0, "fold_same_sign": 0,
                "fold_min_edge": None, "fold_stable": False}
    hits = int(sub["hit"].sum())
    hit = hits / n
    price = float(sub["price"].mean())
    edge = hit - price
    r = (sub["hit"].values - sub["price"].values)
    cg = cluster_game if cluster_game in sub.columns else "game_key"
    cd = cluster_date if cluster_date in sub.columns else "placed_date"
    p_game = cluster_p(r, sub[cg].values) if n >= 3 else np.nan
    p_date = cluster_p(r, sub[cd].values) if n >= 3 else np.nan
    try:
        p_binom = float(stats.binomtest(hits, n, p=min(max(price, 1e-9), 1 - 1e-9),
                                        alternative="two-sided").pvalue)
    except Exception:
        p_binom = np.nan
    ps = [p for p in (p_game, p_date, p_binom) if p is not None and pd.notna(p)]
    p_cons = max(ps) if ps else 1.0

    fdict = {}
    valid_edges = []
    for f in folds:
        if "fold" not in sub.columns:
            fdict[str(f)] = {"n": 0, "hit": None, "price": None, "edge": None}
            continue
        fs = sub[sub["fold"] == f]
        nf = int(len(fs))
        if nf == 0:
            fdict[str(f)] = {"n": 0, "hit": None, "price": None, "edge": None}
            continue
        hf = float(fs["hit"].mean())
        pf = float(fs["price"].mean())
        ef = hf - pf
        fdict[str(f)] = {"n": nf, "hit": hf, "price": pf, "edge": ef}
        if nf >= min_fold_n:
            valid_edges.append(ef)
    same_sign = sum(1 for e in valid_edges if np.sign(e) == np.sign(edge) and e != 0)
    fold_stable = (len(valid_edges) >= 2 and same_sign == len(valid_edges)
                   and min(abs(e) for e in valid_edges) >= 0.005)
    return {
        "n": n, "games": int(sub[cg].nunique()), "dates": int(sub[cd].nunique()),
        "hits": hits, "hit": hit, "price": price, "edge": edge,
        "wilson_lo": wilson_lo(hits, n),
        "p_game": None if pd.isna(p_game) else p_game,
        "p_date": None if pd.isna(p_date) else p_date,
        "p_binom": None if pd.isna(p_binom) else p_binom,
        "p_cons": p_cons,
        "folds": fdict, "fold_n_valid": len(valid_edges), "fold_same_sign": same_sign,
        "fold_min_edge": float(min(valid_edges)) if valid_edges else None,
        "fold_stable": bool(fold_stable),
    }


def bh_pass(pvals, q=0.10):
    p = np.asarray([1.0 if (x is None or pd.isna(x)) else float(x) for x in pvals])
    m = len(p)
    if m == 0:
        return np.array([]), np.array([], dtype=bool)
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
    return out, out <= q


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
    if isinstance(o, float):
        return None if (math.isnan(o) or math.isinf(o)) else o
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if o is pd.NA or o is pd.NaT:
        return None
    return o


# ----------------------------------------------------------------------------- schedule / role features
def _window_counts(dates, w):
    arr = dates.values.astype("datetime64[D]").astype(int)
    return [int((arr[:i + 1] >= arr[i] - w).sum()) for i in range(len(arr))]


def load_role_game_features():
    """Prior-game minutes/role proxies from lake player_box (pregame-knowable)."""
    rows = []
    for season in (2025, 2026, 2027):
        path = f"{LAKE}/table=player_box/season={season}/part.parquet"
        try:
            p = pd.read_parquet(path, columns=[
                "game_id", "game_date", "game_date_time", "team_abbreviation",
                "athlete_id", "athlete_display_name", "minutes", "starter", "did_not_play"])
        except Exception:
            continue
        rows.append(p)
    pb = pd.concat(rows, ignore_index=True)
    pb["minutes"] = pd.to_numeric(pb["minutes"], errors="coerce").fillna(0.0)
    dt = pd.to_datetime(pb["game_date_time"], utc=True, errors="coerce")
    pb["et_date"] = dt.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    pb["et_date"] = pb["et_date"].fillna(pb["game_date"].astype(str))
    pb["team_abbreviation"] = pb["team_abbreviation"].astype(str)
    pb["athlete_id"] = pb["athlete_id"].astype(str)

    played = pb[(pb["did_not_play"] != True) & (pb["minutes"] > 0)].copy()
    gcols = ["game_id", "team_abbreviation", "et_date"]
    played["team_total_min"] = played.groupby(gcols)["minutes"].transform("sum")
    played["share"] = played["minutes"] / played["team_total_min"].replace(0, np.nan)
    played["starter_min"] = np.where(played["starter"] == True, played["minutes"], 0.0)
    played = played.sort_values(gcols + ["minutes"], ascending=[True, True, True, False])
    played["rank_min"] = played.groupby(gcols).cumcount() + 1
    played["top3_min"] = np.where(played["rank_min"] <= 3, played["minutes"], 0.0)
    played["top1_min"] = np.where(played["rank_min"] == 1, played["minutes"], 0.0)
    played["hhi_part"] = played["share"] ** 2

    agg = played.groupby(gcols).agg(
        total_min=("minutes", "sum"),
        starter_min=("starter_min", "sum"),
        n_used=("minutes", "size"),
        top3_min=("top3_min", "sum"),
        top1_min=("top1_min", "sum"),
        hhi=("hhi_part", "sum"),
    ).reset_index()
    agg["role_starter_share"] = agg["starter_min"] / agg["total_min"].replace(0, np.nan)
    agg["role_top3_share"] = agg["top3_min"] / agg["total_min"].replace(0, np.nan)
    agg["role_top1_share"] = agg["top1_min"] / agg["total_min"].replace(0, np.nan)

    # Core-player absence / continuity: compute features for every prior-game
    # position k (number of box games strictly before target date), so upcoming
    # schedule games without a box row (e.g. holdout 12-29) still get pregame features.
    abs_lookup = {}
    pb["played_min"] = np.where((pb["did_not_play"] != True) & (pb["minutes"] > 0),
                                 pb["minutes"], 0.0)
    for team, grp in pb.groupby("team_abbreviation", sort=False):
        g = grp.groupby(["game_id", "et_date"], as_index=False)["played_min"].sum().sort_values(["et_date", "game_id"])
        if len(g) == 0:
            continue
        mat = grp.pivot_table(index="game_id", columns="athlete_id", values="played_min",
                              aggfunc="sum", fill_value=0.0)
        mat = mat.reindex(g["game_id"].values).fillna(0.0)
        vals = mat.values.astype(float)
        dates = g["et_date"].astype(str).values
        n_games = len(g)
        feats = np.full((n_games + 1, 5), np.nan)
        for k in range(1, n_games + 1):
            lo = max(0, k - 5)
            prior = vals[lo:k, :]
            if prior.shape[0] == 0:
                continue
            last = vals[k - 1, :]
            pmean = prior.mean(axis=0)
            prior_played = (prior > 0)
            core = (pmean >= 15.0) & (prior_played.sum(axis=0) >= min(2, prior.shape[0]))
            core_absent = int(np.sum(core & (last <= 0)))
            if pmean.max() > 0:
                star_idx = int(np.argmax(pmean))
                star_absent = int(last[star_idx] <= 0)
                denom = pmean.sum()
                cont = float(pmean[last > 0].sum() / denom) if denom > 0 else np.nan
            else:
                star_absent = 0
                cont = np.nan
            feats[k, :] = [float(core_absent), float(core_absent >= 1), float(star_absent),
                           cont, float(core.sum())]
        abs_lookup[team] = (dates, feats)
    return agg, abs_lookup


def build_ncaab_game_features(include_role=True):
    """Build game-level and team-game pregame features from the NCAAB lake schedule."""
    parts = []
    for season in (2025, 2026, 2027):
        path = f"{LAKE}/table=schedule/season={season}/part.parquet"
        try:
            cols = ["id", "game_id", "date", "season_type", "home_abbreviation", "away_abbreviation",
                    "home_score", "away_score", "neutral_site", "conference_competition",
                    "home_short_display_name", "away_short_display_name"]
            df = pd.read_parquet(path, columns=cols)
        except Exception:
            continue
        df["season_file"] = season
        parts.append(df)
    s = pd.concat(parts, ignore_index=True)
    s["home_abbreviation"] = s["home_abbreviation"].astype(str)
    s["away_abbreviation"] = s["away_abbreviation"].astype(str)
    s = s[(s["home_abbreviation"].str.len() > 0) & (s["away_abbreviation"].str.len() > 0)]
    s = s[~s["home_abbreviation"].isin(["TBD", "nan", "None"])]
    s = s[~s["away_abbreviation"].isin(["TBD", "nan", "None"])]
    s = s.dropna(subset=["date"]).copy()
    s["dt_utc"] = pd.to_datetime(s["date"], utc=True)
    s["et_dt"] = s["dt_utc"].dt.tz_convert("America/New_York")
    s["slate_date"] = s["et_dt"].dt.strftime("%Y-%m-%d")
    s["gk_date"] = s["slate_date"].apply(lambda d: pd.Timestamp(d).strftime("%y%b%d").upper())
    s["home_score"] = pd.to_numeric(s["home_score"], errors="coerce")
    s["away_score"] = pd.to_numeric(s["away_score"], errors="coerce")
    s = s.drop_duplicates(["game_id", "home_abbreviation", "away_abbreviation", "slate_date"])

    base_cols = ["game_id", "slate_date", "et_dt", "gk_date", "season_file", "season_type",
                 "home_abbreviation", "away_abbreviation", "home_score", "away_score",
                 "neutral_site", "conference_competition",
                 "home_short_display_name", "away_short_display_name"]
    home = s[base_cols].copy()
    home["team"] = s["home_abbreviation"]
    home["opp"] = s["away_abbreviation"]
    home["home_away"] = "home"
    home["team_score"] = s["home_score"]
    home["opp_score"] = s["away_score"]
    away = s[base_cols].copy()
    away["team"] = s["away_abbreviation"]
    away["opp"] = s["home_abbreviation"]
    away["home_away"] = "away"
    away["team_score"] = s["away_score"]
    away["opp_score"] = s["home_score"]
    tg = pd.concat([home, away], ignore_index=True)
    tg = tg.sort_values(["team", "et_dt", "game_id"]).reset_index(drop=True)
    tg["date_dt"] = pd.to_datetime(tg["slate_date"])

    # rest / schedule density (strictly prior games)
    prev_date = tg.groupby("team")["date_dt"].shift(1)
    prev_season = tg.groupby("team")["season_file"].shift(1)
    diff_days = (tg["date_dt"] - prev_date).dt.days
    tg["rest_days"] = np.where((diff_days >= 0) & (diff_days <= 14) & (prev_season == tg["season_file"]),
                              diff_days, np.nan)
    tg["b2b"] = (tg["rest_days"] == 1).astype(float)
    tg["games_last_4"] = tg.groupby("team")["date_dt"].transform(lambda x: pd.Series(_window_counts(x, 3), index=x.index))
    tg["three_in_four"] = (tg["games_last_4"] >= 3).astype(float)
    tg["games_last_6"] = tg.groupby("team")["date_dt"].transform(lambda x: pd.Series(_window_counts(x, 5), index=x.index))
    tg["four_in_six"] = (tg["games_last_6"] >= 4).astype(float)
    tg["games_last_7"] = tg.groupby("team")["date_dt"].transform(lambda x: pd.Series(_window_counts(x, 6), index=x.index))
    tg["games_last_14"] = tg.groupby("team")["date_dt"].transform(lambda x: pd.Series(_window_counts(x, 13), index=x.index))

    # postgame margin used only for PRIOR rolling strength proxies and diagnostics
    tg["margin"] = tg["team_score"] - tg["opp_score"]
    tg["total_pts"] = tg["team_score"] + tg["opp_score"]
    tg["win"] = (tg["margin"] > 0).astype(float)
    tg["prior_n"] = tg.groupby("team").cumcount()
    tg["prior_margin_l10"] = tg.groupby("team")["margin"].transform(
        lambda s: s.shift(1).rolling(10, min_periods=1).mean())
    tg["prior_margin_avg"] = tg.groupby("team")["margin"].transform(
        lambda s: s.shift(1).expanding().mean())
    tg["prior_total_l10"] = tg.groupby("team")["total_pts"].transform(
        lambda s: s.shift(1).rolling(10, min_periods=1).mean())
    tg["prior_win_pct"] = tg.groupby("team")["win"].transform(
        lambda s: s.shift(1).expanding().mean())

    # minutes/role features (prior games only, merged to team-game)
    role_cols = []
    if include_role:
        role, abs_lookup = load_role_game_features()
        tg = tg.merge(role, left_on=["game_id", "team"], right_on=["game_id", "team_abbreviation"],
                      how="left", suffixes=("", "_role"))
        if "et_date" in tg.columns:
            tg = tg.drop(columns=["et_date"])
        abs_cols = ["core_absent_prev", "any_core_absent_prev", "star_absent_prev",
                    "continuity_prev", "core_count_prev"]
        for c in abs_cols:
            tg[c] = np.nan
        tg["slate_date"] = tg["slate_date"].astype(str)
        for team, idxs in tg.groupby("team").groups.items():
            dates, feats = abs_lookup.get(team, (None, None))
            if dates is None:
                continue
            sd = tg.loc[idxs, "slate_date"].values.astype(str)
            ks = np.searchsorted(dates, sd, side="left")
            for j, c in enumerate(abs_cols):
                tg.loc[idxs, c] = feats[ks, j]
        role_cols = ["role_starter_share", "role_top3_share", "role_top1_share", "hhi",
                     "n_used", "total_min"] + abs_cols
        for c in role_cols:
            if c not in tg.columns:
                tg[c] = np.nan
        # prior rolling role features (strictly before current game)
        tg = tg.sort_values(["team", "et_dt", "game_id"]).reset_index(drop=True)
        for c in ("role_starter_share", "role_top3_share", "role_top1_share", "hhi", "n_used"):
            tg[f"{c}_l5"] = tg.groupby("team")[c].transform(
                lambda s: s.shift(1).rolling(5, min_periods=1).mean())
        tg["role_starter_share_std_l5"] = tg.groupby("team")["role_starter_share"].transform(
            lambda s: s.shift(1).rolling(5, min_periods=2).std())
        tg["role_top3_share_std_l5"] = tg.groupby("team")["role_top3_share"].transform(
            lambda s: s.shift(1).rolling(5, min_periods=2).std())
        tg["continuity_prev"] = tg.groupby("team")["continuity_prev"].transform(
            lambda s: s.shift(1)) if False else tg["continuity_prev"]

    # opponent features self-merge
    opp_src = tg[["game_id", "team", "rest_days", "b2b", "three_in_four", "four_in_six",
                  "prior_margin_l10", "prior_total_l10", "prior_win_pct",
                  "games_last_7", "games_last_14"]].copy()
    opp_src.columns = ["game_id", "opp", "opp_rest_days", "opp_b2b", "opp_three_in_four",
                       "opp_four_in_six", "opp_prior_margin_l10", "opp_prior_total_l10",
                       "opp_prior_win_pct", "opp_games_last_7", "opp_games_last_14"]
    tg = tg.merge(opp_src, on=["game_id", "opp"], how="left")

    # game-level table from home/away rows
    keep_team = ["game_id", "team", "home_away", "rest_days", "b2b", "three_in_four", "four_in_six",
                 "games_last_7", "games_last_14", "prior_margin_l10", "prior_margin_avg",
                 "prior_total_l10", "prior_win_pct", "opp_rest_days", "opp_b2b",
                 "opp_three_in_four", "opp_prior_margin_l10", "opp_prior_win_pct"]
    if include_role:
        keep_team += ["role_starter_share_l5", "role_top3_share_l5", "role_top1_share_l5",
                      "hhi_l5", "n_used_l5", "role_starter_share_std_l5",
                      "role_top3_share_std_l5", "any_core_absent_prev", "star_absent_prev",
                      "core_absent_prev", "continuity_prev"]
    h = tg[tg["home_away"] == "home"][keep_team].copy()
    a = tg[tg["home_away"] == "away"][keep_team].copy()
    g = s[base_cols].drop_duplicates("game_id").merge(h, on="game_id", how="left")
    g = g.merge(a, on="game_id", how="left", suffixes=("_home", "_away"))
    # collapse duplicate columns if any (team column from h/a)
    g["home_team"] = g["home_abbreviation"]
    g["away_team"] = g["away_abbreviation"]
    g["actual_margin"] = (g["home_score"] - g["away_score"]).abs()
    g["blowout20"] = (g["actual_margin"] >= 20).astype(float)
    g["game_total"] = g["home_score"] + g["away_score"]

    # favorite = better prior-margin team (pregame proxy); fall back to home
    hm = g["prior_margin_l10_home"]
    am = g["prior_margin_l10_away"]
    fav_home = np.where(hm.notna() & am.notna(), hm >= am,
                        np.where(hm.notna(), True, np.where(am.notna(), False, True)))
    g["fav_is_home"] = fav_home.astype(bool)
    g["fav_team"] = np.where(g["fav_is_home"], g["home_team"], g["away_team"])
    g["dog_team"] = np.where(g["fav_is_home"], g["away_team"], g["home_team"])

    def _pick(prefix, home_col, away_col):
        return np.where(g["fav_is_home"], g[home_col], g[away_col])

    g["fav_rest_days"] = _pick("fav", "rest_days_home", "rest_days_away")
    g["dog_rest_days"] = _pick("dog", "rest_days_away", "rest_days_home")
    g["fav_b2b"] = _pick("fav", "b2b_home", "b2b_away")
    g["dog_b2b"] = _pick("dog", "b2b_away", "b2b_home")
    g["fav_three_in_four"] = _pick("fav", "three_in_four_home", "three_in_four_away")
    g["dog_three_in_four"] = _pick("dog", "three_in_four_away", "three_in_four_home")
    g["fav_four_in_six"] = _pick("fav", "four_in_six_home", "four_in_six_away")
    g["dog_four_in_six"] = _pick("dog", "four_in_six_away", "four_in_six_home")
    g["fav_prior_margin"] = _pick("fav", "prior_margin_l10_home", "prior_margin_l10_away")
    g["dog_prior_margin"] = _pick("dog", "prior_margin_l10_away", "prior_margin_l10_home")
    g["fav_prior_total"] = _pick("fav", "prior_total_l10_home", "prior_total_l10_away")
    g["dog_prior_total"] = _pick("dog", "prior_total_l10_away", "prior_total_l10_home")
    g["fav_prior_win"] = _pick("fav", "prior_win_pct_home", "prior_win_pct_away")
    g["dog_prior_win"] = _pick("dog", "prior_win_pct_away", "prior_win_pct_home")

    g["any_b2b"] = ((g["b2b_home"] == 1) | (g["b2b_away"] == 1)).astype(float)
    g["both_b2b"] = ((g["b2b_home"] == 1) & (g["b2b_away"] == 1)).astype(float)
    g["any_three_in_four"] = ((g["three_in_four_home"] == 1) | (g["three_in_four_away"] == 1)).astype(float)
    g["both_three_in_four"] = ((g["three_in_four_home"] == 1) & (g["three_in_four_away"] == 1)).astype(float)
    g["any_four_in_six"] = ((g["four_in_six_home"] == 1) | (g["four_in_six_away"] == 1)).astype(float)
    g["min_rest_days"] = np.fmin(g["rest_days_home"], g["rest_days_away"])
    g["max_rest_days"] = np.fmax(g["rest_days_home"], g["rest_days_away"])
    g["rest_diff_fav_minus_dog"] = g["fav_rest_days"] - g["dog_rest_days"]
    g["rest_diff_abs"] = (g["rest_days_home"] - g["rest_days_away"]).abs()
    g["expected_blowout"] = (g["fav_prior_margin"] - g["dog_prior_margin"]).abs()
    g["expected_margin_fav"] = g["fav_prior_margin"] - g["dog_prior_margin"]
    g["expected_total"] = (g["prior_total_l10_home"] + g["prior_total_l10_away"]) / 2.0

    if include_role:
        g["fav_starter_share_l5"] = _pick("fav", "role_starter_share_l5_home", "role_starter_share_l5_away")
        g["dog_starter_share_l5"] = _pick("dog", "role_starter_share_l5_away", "role_starter_share_l5_home")
        g["fav_top3_share_l5"] = _pick("fav", "role_top3_share_l5_home", "role_top3_share_l5_away")
        g["dog_top3_share_l5"] = _pick("dog", "role_top3_share_l5_away", "role_top3_share_l5_home")
        g["fav_depth_l5"] = _pick("fav", "n_used_l5_home", "n_used_l5_away")
        g["dog_depth_l5"] = _pick("dog", "n_used_l5_away", "n_used_l5_home")
        g["fav_hhi_l5"] = _pick("fav", "hhi_l5_home", "hhi_l5_away")
        g["dog_hhi_l5"] = _pick("dog", "hhi_l5_away", "hhi_l5_home")
        g["fav_starter_std_l5"] = _pick("fav", "role_starter_share_std_l5_home", "role_starter_share_std_l5_away")
        g["dog_starter_std_l5"] = _pick("dog", "role_starter_share_std_l5_away", "role_starter_share_std_l5_home")
        g["fav_any_core_absent"] = _pick("fav", "any_core_absent_prev_home", "any_core_absent_prev_away")
        g["dog_any_core_absent"] = _pick("dog", "any_core_absent_prev_away", "any_core_absent_prev_home")
        both_na = g["any_core_absent_prev_home"].isna() & g["any_core_absent_prev_away"].isna()
        g["any_core_absent"] = np.where(both_na, np.nan,
                                        np.fmax(g["any_core_absent_prev_home"].fillna(0),
                                                g["any_core_absent_prev_away"].fillna(0)))
        both_na2 = g["star_absent_prev_home"].isna() & g["star_absent_prev_away"].isna()
        g["any_star_absent"] = np.where(both_na2, np.nan,
                                        np.fmax(g["star_absent_prev_home"].fillna(0),
                                                g["star_absent_prev_away"].fillna(0)))
        g["fav_continuity"] = _pick("fav", "continuity_prev_home", "continuity_prev_away")
        g["dog_continuity"] = _pick("dog", "continuity_prev_away", "continuity_prev_home")
        g["min_continuity"] = np.fmin(g["continuity_prev_home"], g["continuity_prev_away"])
        g["avg_starter_share_l5"] = (g["role_starter_share_l5_home"] + g["role_starter_share_l5_away"]) / 2.0
        g["avg_depth_l5"] = (g["n_used_l5_home"] + g["n_used_l5_away"]) / 2.0
    return g, tg


class GameMatcher:
    """Match Kalshi/real game keys (YYMONDD+AwayCode+HomeCode) to schedule games."""

    def __init__(self, games, vocab=None):
        self.by_date = {}
        for r in games.itertuples():
            self.by_date.setdefault(r.gk_date, []).append(
                (str(r.away_team), str(r.home_team), str(r.game_id), str(r.slate_date)))
        self.cache = {}
        self.vocab = set(vocab or [])

    @staticmethod
    def _splits(t):
        return [(t[:i], t[i:]) for i in range(1, len(t))]

    def match(self, gk):
        gk = str(gk)
        if gk in self.cache:
            return self.cache[gk]
        d = gk[:7].upper()
        tail = gk[7:]
        cands = self.by_date.get(d, [])
        best_any = (0.0, None, None, None, None, None, None, None)
        best_voc = (0.0, None, None, None, None, None, None, None)
        for (a, h, gid, sd) in cands:
            for (x, y) in self._splits(tail):
                sc1 = (SequenceMatcher(None, x, a).ratio() + SequenceMatcher(None, y, h).ratio()) / 2.0
                sc2 = (SequenceMatcher(None, x, h).ratio() + SequenceMatcher(None, y, a).ratio()) / 2.0
                if sc1 >= sc2:
                    sc, orientation = sc1, "ah"
                else:
                    sc, orientation = sc2, "ha"
                cand = (sc, a, h, gid, sd, x, y, orientation)
                if sc > best_any[0]:
                    best_any = cand
                if (not self.vocab or (x in self.vocab and y in self.vocab)) and sc > best_voc[0]:
                    best_voc = cand
        best = best_voc if best_voc[0] > 0 else best_any
        sc, a, h, gid, sd, x, y, orientation = best
        if gid is None or sc < 0.55:
            out = {"game_id": None, "match_score": float(sc), "away": None, "home": None,
                   "slate_date": None, "code_map": {}, "gk_date": d}
            self.cache[gk] = out
            return out
        if orientation == "ah":
            code_map = {x: a, y: h}
        else:
            code_map = {x: h, y: a}
        out = {"game_id": gid, "match_score": float(sc), "away": a, "home": h,
               "slate_date": sd, "code_map": code_map, "gk_date": d}
        self.cache[gk] = out
        return out


def ticker_code_vocab():
    """Kalshi team codes from NCAAB ticker suffixes (ML/Spread)."""
    vocab = set()
    d = pd.read_parquet(f"{INPUTS}/real_distinct_legs.parquet")
    c = d[d["sport"].astype(str).str.lower() == "cbb"]
    for t in c[c["mtype"].isin(["moneyline", "spread"])]["market_ticker"]:
        code = re.sub(r"\d+$", "", str(t).split("-")[-1])
        if code and not code.isdigit():
            vocab.add(code)
    k = pd.read_csv(f"{INPUTS}/kalshi_legs_85_95.csv.gz")
    n = k[k["sport"] == "NCAAB"]
    for t in n[n["stat_family"].isin(["ML", "Spread"])]["kalshi_ticker"]:
        code = re.sub(r"\d+$", "", str(t).split("-")[-1])
        if code and not code.isdigit():
            vocab.add(code)
    return vocab


def build_or_load_features(cache=True):
    path_g = f"{WORK}/cache_games.parquet"
    path_t = f"{WORK}/cache_team_games.parquet"
    if cache:
        try:
            g = pd.read_parquet(path_g)
            tg = pd.read_parquet(path_t)
            return g, tg
        except Exception:
            pass
    g, tg = build_ncaab_game_features(include_role=True)
    if cache:
        try:
            g.to_parquet(path_g, index=False)
            tg.to_parquet(path_t, index=False)
        except Exception as e:
            print("cache write failed:", e)
    return g, tg


def team_feature_columns(prefix=""):
    return [prefix + c for c in [
        "rest_days", "b2b", "three_in_four", "four_in_six", "games_last_7", "games_last_14",
        "prior_margin_l10", "prior_total_l10", "prior_win_pct", "opp_rest_days", "opp_b2b",
        "opp_three_in_four", "opp_prior_margin_l10",
        "role_starter_share_l5", "role_top3_share_l5", "role_top1_share_l5", "hhi_l5",
        "n_used_l5", "role_starter_share_std_l5", "role_top3_share_std_l5",
        "any_core_absent_prev", "star_absent_prev", "core_absent_prev", "continuity_prev"]]
