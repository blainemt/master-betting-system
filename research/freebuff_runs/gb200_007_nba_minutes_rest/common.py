#!/usr/bin/env python3
"""GB200-007 shared helpers: NBA minutes/role/rest/three-in-four/blowout lane.

Research only. Read-only inputs. No DB opens. All writes stay in this work dir
or the lane report path.
"""
import math
import numpy as np
import pandas as pd
from scipy import stats

ROOT = "/workspace/master-betting"
INPUTS = f"{ROOT}/research/gb200_zero_miss/inputs"
SCHED = f"{ROOT}/data/lake/sport=nba/table=schedule/season=2027/part.parquet"
WORK = f"{ROOT}/research/freebuff_runs/gb200_007_nba_minutes_rest"

# Primary band, matching GB200-001 / leg_filter_scan: 0.80 <= price < 0.95.
BAND_LO, BAND_HI = 0.80, 0.95
FOLD_CUTS = ("2026-12-03", "2026-12-18")  # balanced chronological discovery folds


def load_real(enrich=True):
    df = pd.read_parquet(f"{INPUTS}/real_distinct_legs.parquet")
    nba = df[df["sport"].astype(str).str.lower() == "nba"].copy()
    nba["is_prop"] = nba["mtype"].astype(str).str.startswith("prop")
    if not enrich:
        return nba

    # ---- 2026-27 NBA schedule -> team rest / three-in-four (ET slate date) ----
    s = pd.read_parquet(SCHED)
    s["dt_utc"] = pd.to_datetime(s["date"], utc=True)
    s["slate_date"] = s["dt_utc"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    s["gk_date"] = s["dt_utc"].dt.tz_convert("America/New_York").dt.strftime("%y%b%d").str.upper()
    # Keep regular season only (season_type == 2) if the field exists.
    if "season_type" in s.columns:
        s = s[s["season_type"] == 2].copy()
    mp = {"GS": "GSW", "NO": "NOP", "NY": "NYK", "SA": "SAS", "UTAH": "UTA", "WSH": "WAS"}
    s["away3"] = s["away_abbreviation"].map(lambda x: mp.get(x, x))
    s["home3"] = s["home_abbreviation"].map(lambda x: mp.get(x, x))
    s["gk"] = s["gk_date"] + s["away3"] + s["home3"]
    s = s[(s["slate_date"] >= "2026-09-01") & (s["slate_date"] <= "2026-12-31")].copy()
    s["sd"] = pd.to_datetime(s["slate_date"])

    long = []
    for r in s.itertuples():
        long.append((r.home3, r.sd, r.gk, True))
        long.append((r.away3, r.sd, r.gk, False))
    tg = (pd.DataFrame(long, columns=["team", "sd", "gk", "home"])
          .drop_duplicates(["team", "sd"])
          .sort_values(["team", "sd"]).reset_index(drop=True))
    tg["rest_s"] = tg.groupby("team")["sd"].diff().dt.days
    tg["b2b_s"] = (tg["rest_s"] == 1).astype(int)

    def _cnt(x, w):
        ds = list(x)
        return [sum(1 for j in range(i + 1) if 0 <= (d - ds[j]).days <= w) for i, d in enumerate(ds)]

    tg["g4"] = tg.groupby("team")["sd"].transform(lambda x: _cnt(x, 3))
    tg["three_in_four"] = (tg["g4"] >= 3).astype(int)
    tg["g6"] = tg.groupby("team")["sd"].transform(lambda x: _cnt(x, 5))
    tg["four_in_six"] = (tg["g6"] >= 4).astype(int)

    # opponent flags per (team, game)
    g2t = tg[["team", "gk"]].drop_duplicates()
    # each game has 2 teams; pair them
    pair = {}
    for gk, grp in tg.groupby("gk"):
        teams = list(grp["team"])
        if len(teams) == 2:
            pair[gk] = (teams[0], teams[1])
    opp = {}
    flag = {(r.team, r.gk): (int(r.three_in_four), float(r.rest_s) if pd.notna(r.rest_s) else np.nan)
            for r in tg.itertuples()}
    feats = {}
    for gk, (a, b) in pair.items():
        for t, o in ((a, b), (b, a)):
            ot, orst = flag[(o, gk)]
            feats[(t, gk)] = (ot, orst)
    tg["opp_three_in_four"] = [feats.get((r.team, r.gk), (np.nan, np.nan))[0] for r in tg.itertuples()]
    tg["opp_rest_s"] = [feats.get((r.team, r.gk), (np.nan, np.nan))[1] for r in tg.itertuples()]
    # any-team 3-in-4 for game-level keys (e.g. totals)
    any3 = {gk: int((tg[tg.gk == gk]["three_in_four"].max() >= 1)) for gk in tg.gk.unique()}

    feat = tg[["team", "gk", "rest_s", "b2b_s", "three_in_four", "four_in_six",
               "opp_three_in_four", "opp_rest_s"]]
    out = nba.merge(feat, left_on=["subject_team", "game_key"], right_on=["team", "gk"],
                    how="left", suffixes=("", "_s"))
    out["any_three_in_four"] = out["game_key"].map(any3)
    out["min_trend"] = out["base_l5_min"] - out["base_season_min"]
    out["fold"] = assign_folds(out)
    return out


def assign_folds(df):
    """Chronological discovery folds by placed_date; holdout = 0 (unused)."""
    d = df["placed_date"].astype(str)
    f = np.zeros(len(df), dtype=int)
    f[d <= FOLD_CUTS[0]] = 1
    f[(d > FOLD_CUTS[0]) & (d <= FOLD_CUTS[1])] = 2
    f[d > FOLD_CUTS[1]] = 3
    return f


def in_band(df):
    return (df["price"] >= BAND_LO) & (df["price"] < BAND_HI)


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


def summarize(df, mask, min_fold_n=5):
    """Summary statistics for a boolean mask on a dataframe."""
    sub = df[mask]
    n = int(len(sub))
    if n == 0:
        return {"n": 0, "games": 0, "hits": 0, "hit": None, "price": None, "edge": None,
                "wilson_lo": None, "p_game": None, "p_date": None, "p_binom": None,
                "p_cons": None, "folds": {}, "fold_n_valid": 0, "fold_same_sign": 0,
                "fold_min_edge": None, "fold_stable": False}
    hits = int(sub["hit"].sum())
    hit = hits / n
    price = float(sub["price"].mean())
    edge = hit - price
    r = (sub["hit"].values - sub["price"].values)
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
        pf = float(fs["price"].mean())
        ef = hf - pf
        folds[f] = {"n": nf, "hit": hf, "price": pf, "edge": ef}
        if nf >= min_fold_n:
            valid_edges.append(ef)
    same_sign = sum(1 for e in valid_edges if np.sign(e) == np.sign(edge) and e != 0)
    fold_stable = (len(valid_edges) >= 2 and same_sign == len(valid_edges)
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
    """Benjamini-Hochberg q-values and pass flags. NaN treated as 1."""
    p = np.asarray([1.0 if (x is None or pd.isna(x)) else float(x) for x in pvals])
    m = len(p)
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
    if o is pd.NA:
        return None
    return o
