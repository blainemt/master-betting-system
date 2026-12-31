#!/usr/bin/env python3
"""GB200-015 R2 (refill pass 3): schedule + STRICT PREGAME features, extended.

New in this pass vs refill2:
  - team game number of season (gno), early-season flag
  - strict pregame prior-10 blowout rate and close-game rate
  - static team timezone map and away-team eastward travel shift
  - opponent offense/defense (opp_pre_gf10 / opp_pre_ga10)
  - game-level rest_sum / max_rest / expected total / tz shift
All rolling/expanding features use shift(1) inside team (no post-game leakage).
Research only; read-only inputs; writes only in this work dir.
"""
import numpy as np
import pandas as pd
import common_r2 as C


def _cnt(x, w):
    ds = list(x)
    return [sum(1 for j in range(i + 1) if 0 <= (d - ds[j]).days <= w) for i, d in enumerate(ds)]


def _roadtrip(is_home_vals):
    out, cnt = [], 0
    for v in is_home_vals:
        cnt = 0 if v else cnt + 1
        out.append(cnt)
    return out


def b2b_or(a, b):
    try:
        return (a == 1) or (b == 1)
    except Exception:
        return False


# Static NHL team timezone offset relative to ET (hours behind ET).
TZ_OFF = {}
for t in ["BOS", "BUF", "CAR", "CBJ", "DET", "FLA", "MTL", "NJD", "NYI", "NYR",
          "OTT", "PHI", "PIT", "TBL", "TOR", "WSH"]:
    TZ_OFF[t] = 0
for t in ["CHI", "DAL", "MIN", "NSH", "STL", "WPG"]:
    TZ_OFF[t] = 1
for t in ["COL", "EDM", "CGY", "UTA"]:
    TZ_OFF[t] = 2
for t in ["ANA", "LAK", "SJS", "SEA", "VGK", "VAN"]:
    TZ_OFF[t] = 3


def load_schedule_full(season_path=C.SCHED27, regular_only=True):
    s = pd.read_parquet(season_path)
    if regular_only:
        s = s[s.game_type == "R"].copy()
    s["date"] = pd.to_datetime(s.game_date).dt.strftime("%Y-%m-%d")
    s["away"] = s.away_team_abbr.map(C.canon_team)
    s["home"] = s.home_team_abbr.map(C.canon_team)
    s["pair"] = [tuple(sorted([a, h])) for a, h in zip(s.away, s.home)]
    s["gkey"] = s.date + "_" + s.pair.map(lambda p: "-".join(p))
    s = s.sort_values(["date", "game_id"]).reset_index(drop=True)

    rows = []
    for g in s.itertuples():
        for tm, opp, is_home in ((g.away, g.home, False), (g.home, g.away, True)):
            rows.append((g.date, tm, opp, g.game_id, g.home_score, g.away_score, is_home,
                         g.gkey, g.game_state))
    tg = pd.DataFrame(rows, columns=["date", "team", "opp", "game_id", "home_score",
                                     "away_score", "is_home", "gkey", "game_state"])
    tg = tg.drop_duplicates(["date", "team"]).sort_values(["team", "date"]).reset_index(drop=True)
    tg["d"] = pd.to_datetime(tg.date)
    tg["rest"] = tg.groupby("team")["d"].diff().dt.days
    tg["b2b"] = (tg.rest == 1).astype(int)
    tg["g4"] = tg.groupby("team")["d"].transform(lambda x: _cnt(x, 3))
    tg["three4"] = (tg.g4 >= 3).astype(int)
    tg["g6"] = tg.groupby("team")["d"].transform(lambda x: _cnt(x, 5))
    tg["four6"] = (tg.g6 >= 4).astype(int)
    tg["g7"] = tg.groupby("team")["d"].transform(lambda x: _cnt(x, 6))
    tg["g14"] = tg.groupby("team")["d"].transform(lambda x: _cnt(x, 13))
    tg["roadtrip"] = tg.groupby("team", group_keys=False).apply(
        lambda x: pd.Series(_roadtrip(x.is_home.tolist()), index=x.index), include_groups=False
    ).reindex(tg.index).fillna(0).astype(int)

    tg["team_margin"] = np.where(tg.is_home, tg.home_score - tg.away_score,
                                 tg.away_score - tg.home_score)
    tg["game_margin"] = (tg.home_score - tg.away_score).abs()
    tg["gf"] = np.where(tg.is_home, tg.home_score, tg.away_score)
    tg["ga"] = np.where(tg.is_home, tg.away_score, tg.home_score)
    tg["win"] = np.where(pd.isna(tg.team_margin), np.nan, (tg.team_margin > 0).astype(float))
    tg["blowout_game"] = np.where(pd.isna(tg.game_margin), np.nan,
                                  (tg.game_margin >= 3).astype(float))
    tg["close_game_res"] = np.where(pd.isna(tg.game_margin), np.nan,
                                    (tg.game_margin <= 1).astype(float))

    # Strict pregame rolling/expanding: shift(1) inside team before window.
    tg = tg.sort_values(["team", "date"]).reset_index(drop=True)
    tg["gno"] = tg.groupby("team").cumcount() + 1
    gb = tg.groupby("team", group_keys=False)
    for src, dst, w in [("win", "pre_win10", 10), ("team_margin", "pre_gd10", 10),
                        ("gf", "pre_gf10", 10), ("ga", "pre_ga10", 10),
                        ("win", "pre_win5", 5), ("team_margin", "pre_gd5", 5),
                        ("blowout_game", "pre_blowout10", 10),
                        ("close_game_res", "pre_close10", 10)]:
        tg[dst] = gb[src].transform(
            lambda x, w=w: x.shift(1).rolling(w, min_periods=3).mean())
    tg["pre_win_st"] = gb["win"].transform(
        lambda x: x.shift(1).expanding(min_periods=2).mean())
    tg["pre_gd_st"] = gb["team_margin"].transform(
        lambda x: x.shift(1).expanding(min_periods=2).mean())
    tg["pre_last_win"] = gb["win"].transform(lambda x: x.shift(1))
    tg["tz_off"] = tg.team.map(TZ_OFF)

    key_cols = ["date", "team"]
    opp_fields = ["rest", "b2b", "three4", "four6", "g7", "g14",
                  "pre_win10", "pre_gd10", "pre_win_st", "pre_gd_st",
                  "pre_gf10", "pre_ga10", "pre_blowout10", "pre_close10"]
    opp_map = tg.set_index(key_cols)[opp_fields].to_dict("index")
    for f in opp_fields:
        tg[f"opp_{f}"] = [opp_map.get((d, o), {}).get(f, np.nan)
                          for d, o in zip(tg.date, tg.opp)]
    tg["rest_diff"] = tg.rest - tg.opp_rest
    tg["gd_gap"] = tg.pre_gd10 - tg.opp_pre_gd10
    tg["win_gap"] = tg.pre_win10 - tg.opp_pre_win10
    tg["gd_st_gap"] = tg.pre_gd_st - tg.opp_pre_gd_st
    tg["win_st_gap"] = tg.pre_win_st - tg.opp_pre_win_st
    tg["off_vs_oppga"] = tg.pre_gf10 - tg.opp_pre_ga10

    tg_map = tg.set_index([key_cols[0], key_cols[1]]).to_dict("index")

    gm = {}
    for gk, z in tg.groupby("gkey", sort=False):
        hs = z[z.is_home == True]
        as_ = z[z.is_home == False]
        if len(hs) == 0 or len(as_) == 0:
            continue
        home, away = hs.iloc[0], as_.iloc[0]
        tz_shift = TZ_OFF.get(away.team, np.nan) - TZ_OFF.get(home.team, np.nan) \
            if away.team in TZ_OFF and home.team in TZ_OFF else np.nan
        rec = {
            "date": home.date, "home": home.team, "away": away.team,
            "rest_home": home.rest, "rest_away": away.rest,
            "home_margin": home.team_margin, "away_margin": away.team_margin,
            "game_margin": home.game_margin,
            "any_b2b": int(b2b_or(home.b2b, away.b2b)),
            "both_b2b": int(home.b2b == 1 and away.b2b == 1),
            "any_three4": int(home.three4 == 1 or away.three4 == 1),
            "any_four6": int(home.four6 == 1 or away.four6 == 1),
            "any_g7_3": int(home.g7 >= 3 or away.g7 >= 3),
            "min_rest": np.nanmin([home.rest, away.rest]),
            "max_rest": np.nanmax([home.rest, away.rest]),
            "rest_sum": home.rest + away.rest,
            "home_win10": home.pre_win10, "away_win10": away.pre_win10,
            "home_gd10": home.pre_gd10, "away_gd10": away.pre_gd10,
            "home_win5": home.pre_win5, "away_win5": away.pre_win5,
            "home_gd5": home.pre_gd5, "away_gd5": away.pre_gd5,
            "home_win_st": home.pre_win_st, "away_win_st": away.pre_win_st,
            "home_gd_st": home.pre_gd_st, "away_gd_st": away.pre_gd_st,
            "home_gf10": home.pre_gf10, "home_ga10": home.pre_ga10,
            "away_gf10": away.pre_gf10, "away_ga10": away.pre_ga10,
            "home_blowout10": home.pre_blowout10, "away_blowout10": away.pre_blowout10,
            "home_close10": home.pre_close10, "away_close10": away.pre_close10,
            "win_gap": home.pre_win10 - away.pre_win10,
            "gd_gap": home.pre_gd10 - away.pre_gd10,
            "win_st_gap": home.pre_win_st - away.pre_win_st,
            "gd_st_gap": home.pre_gd_st - away.pre_gd_st,
            "abs_win_gap": abs(home.pre_win10 - away.pre_win10)
            if pd.notna(home.pre_win10) and pd.notna(away.pre_win10) else np.nan,
            "abs_gd_gap": abs(home.pre_gd10 - away.pre_gd10)
            if pd.notna(home.pre_gd10) and pd.notna(away.pre_gd10) else np.nan,
            "exp_total": (home.pre_gf10 + home.pre_ga10 +
                          away.pre_gf10 + away.pre_ga10)
            if all(pd.notna(x) for x in [home.pre_gf10, home.pre_ga10,
                                         away.pre_gf10, away.pre_ga10]) else np.nan,
            "gno_home": home.gno, "gno_away": away.gno,
            "tz_shift": tz_shift,
            "game_blowout10": np.nanmax([home.pre_blowout10, away.pre_blowout10])
            if pd.notna(home.pre_blowout10) and pd.notna(away.pre_blowout10) else np.nan,
        }
        gm[gk] = rec
    return tg, tg_map, gm


def ols_cluster(df, ycol, xcols, cluster="game_key"):
    """OLS with cluster-robust SE. Returns coef/se/t/p (same units as y)."""
    d = df.copy()
    X = np.column_stack([np.ones(len(d))] + [d[c].astype(float).values for c in xcols])
    y = d[ycol].astype(float).values
    ok = np.isfinite(y) & np.isfinite(X).all(axis=1)
    d, X, y = d[ok], X[ok], y[ok]
    if len(d) <= X.shape[1] + 2:
        return {}
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    n, k = X.shape
    XtX_inv = np.linalg.pinv(X.T @ X)
    meat = np.zeros((k, k))
    cl = d[cluster].values
    for g in np.unique(cl):
        idx = cl == g
        s = X[idx].T @ resid[idx]
        meat += np.outer(s, s)
    G = len(np.unique(cl))
    if G > 1:
        meat *= G / (G - 1)
    V = XtX_inv @ meat @ XtX_inv
    se = np.sqrt(np.maximum(np.diag(V), 0))
    from scipy import stats
    out = {}
    for i, c in enumerate(xcols, start=1):
        t = beta[i] / se[i] if se[i] > 0 else np.nan
        p = float(2 * stats.t.sf(abs(t), df=max(G - 1, 1))) if se[i] > 0 else np.nan
        out[c] = {"coef": round(float(beta[i]), 5), "se": round(float(se[i]), 5),
                  "t": round(float(t), 3) if t == t else None,
                  "p": round(p, 4) if p == p else None}
    out["_n"] = int(n)
    out["_clusters"] = int(G)
    return out


def ols_fe(df, ycol, xcols, fe_cols, cluster="game_key"):
    """OLS with fixed effects (dummy variables) and cluster-robust SE."""
    d = df.copy()
    parts = [np.ones((len(d), 1))]
    names = ["_const"]
    for c in xcols:
        parts.append(d[c].astype(float).values.reshape(-1, 1))
        names.append(c)
    for fc in fe_cols:
        dum = pd.get_dummies(d[fc].astype(str), drop_first=True, dtype=float)
        parts.append(dum.values)
        names.extend([f"{fc}={x}" for x in dum.columns])
    X = np.hstack(parts)
    y = d[ycol].astype(float).values
    ok = np.isfinite(y) & np.isfinite(X).all(axis=1)
    d, X, y = d[ok], X[ok], y[ok]
    if len(d) <= X.shape[1] + 2:
        return {}
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    n, k = X.shape
    XtX_inv = np.linalg.pinv(X.T @ X)
    meat = np.zeros((k, k))
    cl = d[cluster].values
    for g in np.unique(cl):
        idx = cl == g
        s = X[idx].T @ resid[idx]
        meat += np.outer(s, s)
    G = len(np.unique(cl))
    if G > 1:
        meat *= G / (G - 1)
    V = XtX_inv @ meat @ XtX_inv
    se = np.sqrt(np.maximum(np.diag(V), 0))
    from scipy import stats
    out = {}
    for i, c in enumerate(names):
        if i == 0:
            continue
        if c not in xcols:
            continue
        t = beta[i] / se[i] if se[i] > 0 else np.nan
        p = float(2 * stats.t.sf(abs(t), df=max(G - 1, 1))) if se[i] > 0 else np.nan
        out[c] = {"coef": round(float(beta[i]), 5), "se": round(float(se[i]), 5),
                  "t": round(float(t), 3) if t == t else None,
                  "p": round(p, 4) if p == p else None}
    out["_n"] = int(n)
    out["_clusters"] = int(G)
    return out
