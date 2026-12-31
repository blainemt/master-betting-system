#!/usr/bin/env python3
"""GB200-015 refill pass 1 helpers: NHL rest schedule + clustering stats.

Research only. Read-only inputs. All writes go to this work directory.
"""
import math
import numpy as np
import pandas as pd
from scipy import stats

ROOT = "/workspace/master-betting"
INPUTS = f"{ROOT}/research/gb200_zero_miss/inputs"
WORK = f"{ROOT}/research/freebuff_runs/gb200_015_refill1_nhl_minutes_rest_work"
SCHED27 = f"{ROOT}/data/lake/sport=nhl/table=schedule/season=2027/part.parquet"
BAND_LO, BAND_HI = 0.80, 0.95

TEAM_CAN = {
    "LA": "LAK", "SJ": "SJS", "NJ": "NJD", "TB": "TBL", "VG": "VGK",
    "MON": "MTL", "CAL": "CGY", "WIN": "WPG", "TAM": "TBL", "SAN": "SJS",
    "LOS": "LAK", "NEW": "NJD", "NAS": "NSH", "CLB": "CBJ", "WAS": "WSH",
}
MON = {m: i + 1 for i, m in enumerate(
    ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"])}
NHL_TEAMS = {
    'ANA', 'BOS', 'BUF', 'CAR', 'CBJ', 'CGY', 'CHI', 'COL', 'DAL', 'DET', 'EDM',
    'FLA', 'LAK', 'MIN', 'MTL', 'NJD', 'NSH', 'NYI', 'NYR', 'OTT', 'PHI', 'PIT',
    'SEA', 'SJS', 'STL', 'TBL', 'TOR', 'UTA', 'VAN', 'VGK', 'WPG', 'WSH',
}


def canon_team(t):
    if t is None or (isinstance(t, float) and math.isnan(t)):
        return None
    t = str(t).strip().upper()
    return TEAM_CAN.get(t, t)


def parse_gk(gk):
    """Parse Kalshi/real game key like 26OCT29BOSSTL or 26OCT29OTTLA -> (date, teamA, teamB)."""
    if not isinstance(gk, str):
        return None
    gk = gk.replace("NHL:", "").strip()
    if len(gk) < 10:
        return None
    yy, mon, dd = gk[:2], gk[2:5], gk[5:7]
    rest = gk[7:]
    if mon.upper() not in MON:
        return None
    try:
        date = f"20{int(yy)}-{MON[mon.upper()]:02d}-{int(dd):02d}"
    except Exception:
        return None
    for i in (2, 3):
        a, b = rest[:i], rest[i:]
        if len(b) not in (2, 3):
            continue
        A, B = canon_team(a), canon_team(b)
        if A in NHL_TEAMS and B in NHL_TEAMS and A != B:
            return date, A, B
    return None


def _cnt(x, w):
    ds = list(x)
    return [sum(1 for j in range(i + 1) if 0 <= (d - ds[j]).days <= w) for i, d in enumerate(ds)]


def load_schedule(season_path=SCHED27):
    """Load regular-season NHL schedule and build team-game and game-level rest features."""
    s = pd.read_parquet(season_path)
    s = s[s.game_type == "R"].copy()
    s["date"] = pd.to_datetime(s.game_date).dt.strftime("%Y-%m-%d")
    s["away"] = s.away_team_abbr.map(canon_team)
    s["home"] = s.home_team_abbr.map(canon_team)
    s["pair"] = [tuple(sorted([a, h])) for a, h in zip(s.away, s.home)]
    s["gkey"] = s.date + "_" + s.pair.map(lambda p: "-".join(p))
    s = s.sort_values(["date", "game_id"]).reset_index(drop=True)

    # team game rows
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

    # road trip length: consecutive away games ending at this game
    def _roadtrip(g):
        vals = list(g.is_home)
        out = []
        cnt = 0
        for v in vals:
            cnt = 0 if v else cnt + 1
            out.append(cnt)
        return out
    tg["roadtrip"] = tg.groupby("team", group_keys=False).apply(
        lambda x: pd.Series(_roadtrip(x), index=x.index), include_groups=False
    ).reindex(tg.index).fillna(0).astype(int)

    tg["team_margin"] = np.where(tg.is_home, tg.home_score - tg.away_score,
                                 tg.away_score - tg.home_score)
    tg["game_margin"] = (tg.home_score - tg.away_score).abs()
    # opponent rest features
    key_cols = ["date", "team"]
    opp_map = tg.set_index(key_cols)[["rest", "b2b", "three4", "four6", "g7"]].to_dict("index")
    for f in ["rest", "b2b", "three4", "four6", "g7"]:
        tg[f"opp_{f}"] = [opp_map.get((d, o), {}).get(f, np.nan)
                          for d, o in zip(tg.date, tg.opp)]
    tg["rest_diff"] = tg.rest - tg.opp_rest

    tg_map = tg.set_index(["date", "team"]).to_dict("index")

    # game-level lookup
    gm = {}
    for r in tg.groupby("gkey", sort=False):
        gk, z = r
        home = z[z.is_home == True].iloc[0] if (z.is_home == True).any() else None
        if home is None:
            continue
        other = z[z.is_home == False].iloc[0] if (z.is_home == False).any() else None
        if other is None:
            continue
        rec = {
            "date": home.date, "home": home.team, "away": other.team,
            "rest_home": home.rest, "rest_away": other.rest,
            "home_margin": home.team_margin, "away_margin": other.team_margin,
            "game_margin": home.game_margin,
            "any_b2b": int(b2b_or(home.b2b, other.b2b)),
            "both_b2b": int(home.b2b == 1 and other.b2b == 1),
            "any_three4": int(home.three4 == 1 or other.three4 == 1),
            "any_four6": int(home.four6 == 1 or other.four6 == 1),
            "min_rest": np.nanmin([home.rest, other.rest]) if not (
                pd.isna(home.rest) or pd.isna(other.rest)) else np.nan,
            "max_rest": np.nanmax([home.rest, other.rest]) if not (
                pd.isna(home.rest) or pd.isna(other.rest)) else np.nan,
            "rest_sum": (home.rest + other.rest) if not (
                pd.isna(home.rest) or pd.isna(other.rest)) else np.nan,
        }
        gm[gk] = rec
    return tg, tg_map, gm


def b2b_or(a, b):
    try:
        return (a == 1) or (b == 1)
    except Exception:
        return False


def gkey_of(gk_str):
    p = parse_gk(gk_str)
    if p is None:
        return None
    d, a, b = p
    return d + "_" + "-".join(sorted([a, b]))


# ---------------- stats helpers ----------------

def cluster_stats(g, ycol="y", cluster="game_key"):
    n = len(g)
    if n == 0:
        return dict(n=0, hits=0, hit=np.nan, price=np.nan, edge=np.nan, se=np.nan,
                    t=np.nan, p2=np.nan, p_binom=np.nan, p_cons=np.nan,
                    games=0, wilson_lo=np.nan)
    y = g[ycol].values.astype(float)
    edge = float(np.mean(y))
    grp = g.groupby(cluster)[ycol].agg(["sum", "count"])
    m = len(grp)
    if m < 2:
        se = np.nan
        p2 = np.nan
        t = np.nan
    else:
        resid = grp["sum"].values - grp["count"].values * edge
        var = (m / (m - 1)) * np.sum(resid ** 2) / (n ** 2)
        se = float(math.sqrt(max(var, 1e-18)))
        if se == 0:
            t = np.nan
            p2 = 0.0 if abs(edge) > 0 else 1.0
        else:
            t = edge / se
            p2 = float(2 * stats.t.sf(abs(t), df=m - 1))
    hit = float(g["hit"].mean()) if "hit" in g else np.nan
    k = int(g["hit"].sum()) if "hit" in g else 0
    pr = float(g["price"].mean())
    z = 1.96
    den = 1 + z * z / n
    c = hit + z * z / (2 * n)
    wl = (c - z * math.sqrt(hit * (1 - hit) / n + z * z / (4 * n * n))) / den
    if "hit" in g and 0 < pr < 1:
        try:
            p_binom = float(stats.binomtest(k, n, p=min(max(pr, 1e-9), 1 - 1e-9),
                                            alternative="two-sided").pvalue)
        except Exception:
            p_binom = np.nan
    else:
        p_binom = np.nan
    if p2 == p2:
        p_cons = max(float(p2), float(p_binom)) if p_binom == p_binom else float(p2)
    else:
        p_cons = float(p_binom) if p_binom == p_binom else np.nan
    return dict(n=int(n), hits=int(k), hit=round(hit, 4), price=round(pr, 4),
                edge=round(edge, 4), se=round(se, 4) if se == se else np.nan,
                t=round(t, 3) if t == t else np.nan,
                p2=round(p2, 4) if p2 == p2 else np.nan,
                p_binom=round(p_binom, 6) if p_binom == p_binom else np.nan,
                p_cons=round(p_cons, 6) if p_cons == p_cons else np.nan,
                games=int(g[cluster].nunique()), wilson_lo=round(wl, 4))


def cluster_p(g, ycol="y", cluster="game_key"):
    if len(g) < 2 or g[cluster].nunique() < 2:
        return np.nan
    y = g[ycol].values.astype(float)
    edge = float(np.mean(y))
    grp = g.groupby(cluster)[ycol].agg(["sum", "count"])
    m = len(grp)
    resid = grp["sum"].values - grp["count"].values * edge
    var = (m / (m - 1)) * np.sum(resid ** 2) / (len(g) ** 2)
    se = math.sqrt(max(var, 1e-18))
    if se == 0:
        return 0.0 if abs(edge) > 0 else 1.0
    return float(2 * stats.t.sf(abs(edge / se), df=m - 1))


def date_p(g, date_col="placed_date"):
    if len(g) < 2 or g[date_col].nunique() < 2:
        return np.nan
    return cluster_p(g, "y", date_col)


def bh_pass(p, q=0.10):
    p = np.asarray(p, float)
    n = len(p)
    out = np.zeros(n, bool)
    if n == 0:
        return out
    valid = np.isfinite(p)
    if valid.sum() == 0:
        return out
    pv = p[valid]
    o = np.argsort(pv)
    ok = pv[o] <= q * np.arange(1, len(pv) + 1) / len(pv)
    k = int(np.max(np.where(ok)[0])) + 1 if ok.any() else 0
    vout = np.zeros(len(pv), bool)
    vout[o[:k]] = True
    out[valid] = vout
    return out


def fold_info(g, fold_col="fold", min_n=10):
    out = {}
    edges = []
    for f in ["F1", "F2", "F3"]:
        gg = g[g[fold_col] == f]
        out[f"n_{f}"] = int(len(gg))
        out[f"edge_{f}"] = round(float(gg["y"].mean()), 4) if len(gg) else np.nan
        if len(gg) >= min_n and len(gg) > 0:
            edges.append(out[f"edge_{f}"])
    sign = 1 if g["y"].mean() > 0 else -1
    out["folds_valid"] = len(edges)
    out["folds_same_sign"] = int(sum((1 if e > 0 else -1) == sign for e in edges))
    out["fold_min_edge"] = round(float(min(edges)), 4) if edges else np.nan
    out["fold_max_edge"] = round(float(max(edges)), 4) if edges else np.nan
    out["fold_stable"] = bool(len(edges) >= 2 and out["folds_same_sign"] == len(edges) and
                              min(abs(e) for e in edges) >= 0.005)
    return out
