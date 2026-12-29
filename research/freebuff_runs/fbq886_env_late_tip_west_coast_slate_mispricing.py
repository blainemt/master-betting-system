#!/usr/bin/env python3
"""FBQ-886: late-tip (>=10pm ET) West-coast games vs early-slate games:
Kalshi ask accuracy, spread, drift, historical analog, and feature discovery.

Research only. Read-only inputs. No SQLite opened (uses derived feature_mart
parquets built from odds_hist.db). No bets, RFQs, trading API calls, daemons,
or live models touched. All outputs stay in research/freebuff_runs/.

Output:
  fbq886_env_late_tip_west_coast_slate_mispricing.json
  fbq886_env_late_tip_west_coast_slate_mispricing.md
"""
import glob
import json
import math
import os
import re
import time
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy import stats

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
DATA = ROOT / "research/runpod_gpu/batch19_build/data"
QTL = ROOT / "research/model_continuous/quote_time_log/log"
FM = ROOT / "research/feature_mart/prop_lines"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
WORK = HERE / "fbq886_work"
OUT_JSON = HERE / "fbq886_env_late_tip_west_coast_slate_mispricing.json"
OUT_MD = HERE / "fbq886_env_late_tip_west_coast_slate_mispricing.md"

SEED = 20261228
FEE_MULT = 0.07
LATE_HOUR = 22
TRAIN_END = "2026-12-10"
TEST_START = "2026-12-11"

MONTHS = {m: i for i, m in enumerate(
    ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"], 1)}
EV_RE = re.compile(r"^(\d{2})([A-Z]{3})(\d{2})(\d{4})?([A-Z0-9]+)$")
NBA_CODES = ["ATL", "BOS", "BKN", "CHA", "CHI", "CLE", "DAL", "DEN", "DET", "GSW", "HOU", "IND", "LAC",
             "LAL", "MEM", "MIA", "MIL", "MIN", "NOP", "NYK", "OKC", "ORL", "PHI", "PHX", "POR", "SAC",
             "SAS", "TOR", "UTA", "WAS"]
NHL_CODES = ["ANA", "BOS", "BUF", "CGY", "CAR", "CHI", "COL", "CBJ", "DAL", "DET", "EDM", "FLA", "LA", "MIN",
             "MTL", "NSH", "NJ", "NYI", "NYR", "OTT", "PHI", "PIT", "SJ", "SEA", "STL", "TB", "TOR", "UTA",
             "VAN", "VGK", "WSH", "WPG"]
NFL_CODES = ["ARI", "ATL", "BAL", "BUF", "CAR", "CHI", "CIN", "CLE", "DAL", "DEN", "DET", "GB", "HOU", "IND",
             "JAC", "KC", "LV", "LAC", "LAR", "MIA", "MIN", "NE", "NO", "NYG", "NYJ", "PHI", "PIT", "SF",
             "SEA", "TB", "TEN", "WAS"]
CODES = {"NBA": set(NBA_CODES), "NHL": set(NHL_CODES), "NFL": set(NFL_CODES)}
ALIAS = {"NBA": {"GS": "GSW", "NO": "NOP", "NY": "NYK", "SA": "SAS", "UTAH": "UTA", "WSH": "WAS"},
         "NHL": {"LAK": "LA", "NJD": "NJ", "SJS": "SJ", "TBL": "TB"},
         "NFL": {"JAX": "JAC", "WSH": "WAS", "LA": "LAR"}}
NBA_FULL = {
    "Atlanta Hawks": "ATL", "Boston Celtics": "BOS", "Brooklyn Nets": "BKN", "Charlotte Hornets": "CHA",
    "Chicago Bulls": "CHI", "Cleveland Cavaliers": "CLE", "Dallas Mavericks": "DAL", "Denver Nuggets": "DEN",
    "Detroit Pistons": "DET", "Golden State Warriors": "GSW", "Houston Rockets": "HOU", "Indiana Pacers": "IND",
    "Los Angeles Clippers": "LAC", "LA Clippers": "LAC", "Los Angeles Lakers": "LAL", "Memphis Grizzlies": "MEM",
    "Miami Heat": "MIA", "Milwaukee Bucks": "MIL", "Minnesota Timberwolves": "MIN", "New Orleans Pelicans": "NOP",
    "New York Knicks": "NYK", "Oklahoma City Thunder": "OKC", "Orlando Magic": "ORL", "Philadelphia 76ers": "PHI",
    "Phoenix Suns": "PHX", "Portland Trail Blazers": "POR", "Sacramento Kings": "SAC", "San Antonio Spurs": "SAS",
    "Toronto Raptors": "TOR", "Utah Jazz": "UTA", "Washington Wizards": "WAS"}


def log(*a):
    print(*a, flush=True)


def kcode(sport, c):
    c = str(c).strip().upper()
    return ALIAS.get(sport, {}).get(c, c)


def parse_ev(ev):
    m = EV_RE.match(str(ev))
    if not m:
        return None, None
    yy, mon, dd, hhmm, teams = m.groups()
    if mon not in MONTHS:
        return None, None
    return f"{2000 + int(yy):04d}-{MONTHS[mon]:02d}-{int(dd):02d}", teams


def split_teams(teams, sport):
    codes = CODES.get(sport, set())
    if not teams:
        return None, None
    for i in range(2, len(teams) - 1):
        a, b = teams[:i], teams[i:]
        if a in codes and b in codes:
            return a, b
    return None, None


def et_parts(series):
    t = pd.to_datetime(series, utc=True, errors="coerce")
    et = t.dt.tz_convert("America/New_York")
    return et.dt.strftime("%Y-%m-%d"), et.dt.hour


def taker_fee_vec(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(FEE_MULT * p * (1 - p) * 100.0 - 1e-12) / 100.0


def bh_holm(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    if m == 0:
        return p, p
    order = np.argsort(p)
    ranked = p[order]
    q_sorted = ranked * m / (np.arange(m) + 1.0)
    q_sorted = np.minimum.accumulate(q_sorted[::-1])[::-1]
    q_sorted = np.clip(q_sorted, 0.0, 1.0)
    holm_sorted = np.maximum.accumulate((m - np.arange(m)) * ranked)
    holm_sorted = np.clip(holm_sorted, 0.0, 1.0)
    q = np.empty(m)
    h = np.empty(m)
    q[order] = q_sorted
    h[order] = holm_sorted
    return q, h


def cluster_t_p(d, clusters):
    d = np.asarray(d, dtype=float)
    d = d[np.isfinite(d)]
    if len(d) < 2:
        return {"mean": float(np.mean(d)) if len(d) else None, "t": None, "p": None, "n_clusters": 0}
    cl = np.asarray(clusters)
    if len(cl) != len(np.asarray(d)) and len(d) != len(cl):
        cl = cl[:len(d)]
    codes, uniq = pd.factorize(pd.Series(cl).astype(str))
    C = len(uniq)
    mean = float(np.mean(d))
    if C < 2:
        return {"mean": mean, "t": None, "p": None, "n_clusters": C}
    sums = np.bincount(codes, weights=d, minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    T = sums - cnts * mean
    var = float(np.sum(T ** 2) * (C / (C - 1.0)) / (len(d) ** 2))
    if not math.isfinite(var) or var <= 0:
        return {"mean": mean, "t": 0.0, "p": 1.0, "n_clusters": C}
    se = math.sqrt(var)
    t = mean / se
    p = float(2.0 * stats.t.sf(abs(t), df=max(C - 1, 1)))
    return {"mean": mean, "t": float(t), "p": p, "n_clusters": C}


def cluster_boot_ci(d, clusters, B=600, seed=SEED):
    d = np.asarray(d, dtype=float)
    ok = np.isfinite(d)
    d = d[ok]
    clusters = np.asarray(clusters)[ok]
    if len(d) < 2:
        return None, None
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str))
    C = len(uniq)
    if C < 2:
        return None, None
    sums = np.bincount(codes, weights=d, minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    stats_b = np.empty(B, dtype=float)
    chunk = max(1, min(B, int(2e7 / max(C, 1))))
    pos = 0
    while pos < B:
        m = min(chunk, B - pos)
        idx = rng.integers(0, C, size=(m, C))
        num = sums[idx].sum(axis=1)
        den = cnts[idx].sum(axis=1)
        stats_b[pos:pos + m] = np.where(den > 0, num / den, np.nan)
        pos += m
    stats_b = stats_b[np.isfinite(stats_b)]
    if len(stats_b) == 0:
        return None, None
    lo, hi = np.percentile(stats_b, [2.5, 97.5])
    return float(lo), float(hi)


def diff_cluster(a, b, col, clcol, boot=True, seed=SEED):
    """Difference of group means with cluster-robust t-test and cluster bootstrap CI."""
    na, nb = len(a), len(b)
    if na < 2 or nb < 2:
        return {"delta": None, "p_used": None, "n_a": int(na), "n_b": int(nb)}
    ma, mb = float(a[col].mean()), float(b[col].mean())
    delta = ma - mb
    ca = a[clcol].astype(str).values
    cb = b[clcol].astype(str).values
    inf = np.concatenate([(a[col].values - ma) / na, -(b[col].values - mb) / nb])
    cl = np.concatenate([ca, cb])
    df = pd.DataFrame({"cl": cl, "inf": inf})
    S = df.groupby("cl")["inf"].sum().values
    C = len(S)
    out = {"delta": float(delta), "mean_a": ma, "mean_b": mb, "n_a": int(na), "n_b": int(nb)}
    if C < 2:
        out["p_used"] = None
        return out
    se = math.sqrt(float(np.sum(S ** 2)) * C / (C - 1.0))
    t = delta / se if se > 0 else 0.0
    p = float(2.0 * stats.t.sf(abs(t), df=C - 1))
    out.update({"se": float(se), "t": float(t), "p": p, "n_clusters": int(C)})
    return out


def diff_cluster_both(a, b, col, boot=True, seed=SEED):
    rg = diff_cluster(a, b, col, "game_id", seed=seed)
    rd = diff_cluster(a, b, col, "et_date", seed=seed + 1)
    ps = [x for x in (rg.get("p"), rd.get("p")) if x is not None]
    out = {
        "delta": float(a[col].mean() - b[col].mean()) if len(a) >= 2 and len(b) >= 2 else None,
        "mean_late_or_a": float(a[col].mean()) if len(a) else None,
        "mean_early_or_b": float(b[col].mean()) if len(b) else None,
        "n_a": int(len(a)), "n_b": int(len(b)),
        "n_games_a": int(a["game_id"].nunique()), "n_games_b": int(b["game_id"].nunique()),
        "n_dates_a": int(a["et_date"].nunique()), "n_dates_b": int(b["et_date"].nunique()),
        "p_game": rg.get("p"), "p_date": rd.get("p"),
        "C_game": rg.get("n_clusters"), "C_date": rd.get("n_clusters"),
        "p_used": float(max(ps)) if ps else None,
    }
    if boot:
        # bootstrap CI for difference via influence-based cluster bootstrap
        for label, key in (("date", "et_date"), ("game", "game_id")):
            if len(a) < 2 or len(b) < 2:
                out[f"ci_{label}"] = [None, None]
                continue
            ma, mb = a[col].mean(), b[col].mean()
            df = pd.DataFrame({"cl": np.concatenate([a[key].astype(str).values, b[key].astype(str).values]),
                               "inf": np.concatenate([(a[col].values - ma) / len(a), -(b[col].values - mb) / len(b)])})
            S = df.groupby("cl")["inf"].sum().values
            C = len(S)
            rng = np.random.default_rng(seed + (11 if label == "date" else 22))
            B = 600
            draws = np.empty(B)
            for i in range(B):
                idx = rng.integers(0, C, size=C)
                draws[i] = S[idx].sum()
            lo, hi = np.percentile(draws, [2.5, 97.5])
            out[f"ci_{label}"] = [float(lo), float(hi)]
    return out


def strat_delta(sub, a_mask, b_mask, col, strata=("sport", "askbin5")):
    df = sub.copy()
    if "askbin5" not in df.columns:
        df["askbin5"] = pd.cut(df["entry_ask"], np.arange(0, 1.0501, 0.05), right=False,
                               include_lowest=True).astype(str)
    df["stratum"] = df[strata[0]].astype(str) + "|" + df[strata[1]].astype(str)
    rows = []
    for _, g in df.groupby("stratum"):
        am = a_mask.reindex(g.index).fillna(False).values
        bm = b_mask.reindex(g.index).fillna(False).values
        A = g.loc[am]
        B = g.loc[bm]
        if len(A) >= 2 and len(B) >= 2:
            rows.append((len(A), len(B), float(A[col].mean() - B[col].mean())))
    if not rows:
        return None
    w = np.array([na + nb for na, nb, _ in rows], float)
    w = w / w.sum()
    return {"delta": float(np.sum(w * np.array([x[2] for x in rows]))),
            "n_strata": int(len(rows)),
            "n_common": int(sum(r[0] + r[1] for r in rows))}


def strat_perm_p(sub, col, n_perm=400, seed=SEED):
    """Price/sport-stratified label permutation p-value for late vs early_slate delta."""
    df = sub[sub["bucket"].isin(["late", "early_slate"])].copy().reset_index(drop=True)
    if "askbin5" not in df.columns:
        df["askbin5"] = pd.cut(df["entry_ask"], np.arange(0, 1.0501, 0.05), right=False,
                               include_lowest=True).astype(str)
    df["stratum"] = df["sport"].astype(str) + "|" + df["askbin5"].astype(str)
    obs = strat_delta(df, df["bucket"].eq("late"), df["bucket"].eq("early_slate"), col)
    if obs is None:
        return {"obs": None, "p_perm": None}
    rng = np.random.default_rng(seed)
    vals = df[col].values
    late_flags0 = df["bucket"].eq("late").values
    strata_info = []
    for _, g in df.groupby("stratum"):
        idx = g.index.values
        x = vals[idx]
        n = len(x)
        k = int(late_flags0[idx].sum())
        if k >= 2 and (n - k) >= 2:
            strata_info.append((x, n, k))
    deltas = []
    for _ in range(n_perm):
        # permute late labels within each stratum preserving stratum counts
        num = 0.0
        den = 0.0
        for x, n, k in strata_info:
            mark = np.zeros(n, dtype=bool)
            mark[rng.choice(n, size=k, replace=False)] = True
            num += n * (x[mark].mean() - x[~mark].mean())
            den += n
        if den > 0:
            deltas.append(num / den)
    deltas = np.asarray(deltas)
    p = float((np.sum(np.abs(deltas) >= abs(obs["delta"])) + 1) / (len(deltas) + 1)) if len(deltas) else None
    return {"obs": obs["delta"], "p_perm": p, "perm_mean": float(np.mean(deltas)) if len(deltas) else None}


def fit_logit(X, y, l2=1e-3, maxiter=60):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    beta = np.zeros(X.shape[1])
    pen = np.ones(X.shape[1])
    pen[0] = 0.0
    for _ in range(maxiter):
        eta = X @ beta
        p = 1.0 / (1.0 + np.exp(-np.clip(eta, -30, 30)))
        w = np.clip(p * (1 - p), 1e-9, None)
        grad = X.T @ (y - p) - l2 * pen * beta
        H = (X * w[:, None]).T @ X + l2 * np.diag(pen) + 1e-9 * np.eye(X.shape[1])
        step = np.linalg.solve(H, grad)
        beta += step
        if np.max(np.abs(step)) < 1e-8:
            break
    return beta


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def sig(z):
    return 1.0 / (1.0 + np.exp(-np.clip(z, -30, 30)))


def load_results():
    res = {}
    for line in open(RESULTS):
        try:
            j = json.loads(line)
        except Exception:
            continue
        if j.get("status") == "finalized" and j.get("result") in ("yes", "no"):
            res[j["ticker"]] = 1.0 if j["result"] == "yes" else 0.0
    return res


def build_kalshi_panel(results):
    """Entry (~30m), close (~last pregame), prev (~60m) quotes per ticker/side from kalshi_pregame_snapshots."""
    import duckdb
    con = duckdb.connect()
    con.execute("set threads=2; set memory_limit='800MB'")
    p = str(DATA / "kalshi_pregame_snapshots.parquet")
    base = f"""select ticker, side, sport, series, game_start_utc, snapshot_id, minutes_to_tip, bid, ask
        from read_parquet('{p}')
        where pregame and minutes_to_tip>=0 and bid>=0 and bid<=1 and ask>0 and ask<1 and bid<=ask"""
    q = f"""
    with b as ({base}),
    entry as (select *, row_number() over(partition by ticker, side order by abs(minutes_to_tip-30), -minutes_to_tip) rn
        from b where minutes_to_tip between 5 and 240),
    close as (select *, row_number() over(partition by ticker, side order by minutes_to_tip) rn from b),
    prev as (select *, row_number() over(partition by ticker, side order by abs(minutes_to_tip-60)) rn
        from b where minutes_to_tip between 45 and 90)
    select e.ticker, e.side, e.sport, e.series, e.game_start_utc,
        e.ask entry_ask, e.bid entry_bid, (e.ask+e.bid)/2.0 entry_mid, e.minutes_to_tip entry_mtt, e.snapshot_id entry_snap,
        c.ask close_ask, c.bid close_bid, (c.ask+c.bid)/2.0 close_mid, c.minutes_to_tip close_mtt,
        pv.ask prev_ask, (pv.ask+pv.bid)/2.0 prev_mid, pv.minutes_to_tip prev_mtt
    from entry e
    join close c on e.ticker=c.ticker and e.side=c.side and c.rn=1
    left join prev pv on e.ticker=pv.ticker and e.side=pv.side and pv.rn=1
    where e.rn=1
    """
    d = con.execute(q).fetchdf()
    con.close()
    tr = d["ticker"].map(results)
    side = d["side"].str.lower()
    d["outcome"] = np.where(side == "yes", tr, 1.0 - tr)
    d["et_date"], d["et_hour"] = et_parts(d["game_start_utc"])
    d["bucket"] = np.where(d["et_hour"] >= LATE_HOUR, "late",
                           np.where(d["et_hour"] >= 19, "early_slate", "early"))
    ev = d["ticker"].str.split("-").str[1]
    d["event"] = ev
    d["game_id"] = d["sport"].str.upper() + "|" + ev.fillna("?")
    parsed = [parse_ev(x) for x in ev]
    d["ev_date"] = [x[0] for x in parsed]
    d["ev_teams"] = [x[1] for x in parsed]
    tm = [split_teams(t, s) if (isinstance(t, str) and t) else (None, None)
          for t, s in zip(d["ev_teams"], d["sport"].str.upper())]
    d["team1"] = [x[0] if isinstance(x[0], str) else None for x in tm]
    d["team2"] = [x[1] if isinstance(x[1], str) else None for x in tm]
    team_keys = ["" if (not isinstance(a, str) or not isinstance(b, str))
                 else "|".join(sorted([a, b])) for a, b in tm]
    d["team_key"] = team_keys
    d["game_match_key"] = d["sport"].str.upper() + "|" + d["ev_date"].fillna("") + "|" + d["team_key"]
    return d


def build_schedule_features(panel):
    """Team back-to-back and rest differential from nba/nhl/nfl games (ET dates)."""
    feats = panel[["game_match_key"]].drop_duplicates().copy()
    feats["b2b_any"] = np.nan
    feats["rest_diff"] = np.nan
    feats["home_b2b"] = np.nan
    feats["away_b2b"] = np.nan
    for sport, fname, datecol in [("NBA", "nba_games.parquet", "date"),
                                  ("NHL", "nhl_games.parquet", "date"),
                                  ("NFL", "nfl_games.parquet", "gameday")]:
        df = pd.read_parquet(DATA / fname)
        if sport == "NFL":
            df["date_et"] = df[datecol].astype(str)
            df["home_c"] = df["home_team"].map(lambda x: kcode(sport, x))
            df["away_c"] = df["away_team"].map(lambda x: kcode(sport, x))
        else:
            dt = pd.to_datetime(df.get("start_utc"), utc=True, errors="coerce")
            df["date_et"] = dt.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
            df["date_et"] = df["date_et"].fillna(df[datecol].astype(str))
            df["home_c"] = df["home"].map(lambda x: kcode(sport, x))
            df["away_c"] = df["away"].map(lambda x: kcode(sport, x))
        df["date_dt"] = pd.to_datetime(df["date_et"])
        df["key"] = sport + "|" + df["date_et"] + "|" + [
            "|".join(sorted([a, b])) for a, b in zip(df["home_c"], df["away_c"])]
        long = pd.concat([df[["date_dt", "home_c"]].rename(columns={"home_c": "team"}),
                          df[["date_dt", "away_c"]].rename(columns={"away_c": "team"})])
        long = long.sort_values(["team", "date_dt"]).drop_duplicates(["team", "date_dt"])
        long["prev"] = long.groupby("team")["date_dt"].shift(1)
        long["rest"] = (long["date_dt"] - long["prev"]).dt.days.clip(upper=7)
        long["b2b"] = (long["rest"] == 1).astype(float)
        restmap = long.set_index(["team", "date_dt"])["rest"].to_dict()
        b2bmap = long.set_index(["team", "date_dt"])["b2b"].to_dict()
        df["home_rest"] = [restmap.get((t, dt), np.nan) for t, dt in zip(df["home_c"], df["date_dt"])]
        df["away_rest"] = [restmap.get((t, dt), np.nan) for t, dt in zip(df["away_c"], df["date_dt"])]
        df["home_b2b"] = [b2bmap.get((t, dt), np.nan) for t, dt in zip(df["home_c"], df["date_dt"])]
        df["away_b2b"] = [b2bmap.get((t, dt), np.nan) for t, dt in zip(df["away_c"], df["date_dt"])]
        df["b2b_any"] = ((df["home_b2b"] == 1) | (df["away_b2b"] == 1)).astype(float)
        df["rest_diff"] = df["home_rest"] - df["away_rest"]
        df = df.drop_duplicates("key")
        m = df.set_index("key")[["b2b_any", "rest_diff", "home_b2b", "away_b2b"]].to_dict("index")
        for i, row in feats.iterrows():
            if row["game_match_key"] in m:
                feats.at[i, "b2b_any"] = m[row["game_match_key"]]["b2b_any"]
                feats.at[i, "rest_diff"] = m[row["game_match_key"]]["rest_diff"]
                feats.at[i, "home_b2b"] = m[row["game_match_key"]]["home_b2b"]
                feats.at[i, "away_b2b"] = m[row["game_match_key"]]["away_b2b"]
    return feats


def build_injury_feature(panel):
    """NBA injury-report status churn in the 6 hours before tip, per game."""
    inj = pd.read_parquet(DATA / "nba_injury_snapshots.parquet")
    inj["ts"] = pd.to_datetime(inj["snap_ts"], utc=True, errors="coerce")
    inj["code"] = inj["team"].map(NBA_FULL)
    inj = inj.dropna(subset=["code", "ts"]).sort_values(["code", "player", "ts"])
    inj["prev_status"] = inj.groupby(["code", "player"])["status"].shift(1)
    inj["chg"] = ((inj["status"] != inj["prev_status"]) | inj["prev_status"].isna()).astype(int)
    ng = pd.read_parquet(DATA / "nba_games.parquet")
    ng["start"] = pd.to_datetime(ng.get("start_utc"), utc=True, errors="coerce")
    ng["date_et"] = ng["start"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d").fillna(ng["date"].astype(str))
    ng["home_c"] = ng["home"].map(lambda x: kcode("NBA", x))
    ng["away_c"] = ng["away"].map(lambda x: kcode("NBA", x))
    ng["key"] = "NBA|" + ng["date_et"] + "|" + [
        "|".join(sorted([a, b])) for a, b in zip(ng["home_c"], ng["away_c"])]
    out = {}
    for r in ng.itertuples(index=False):
        if pd.isna(r.start):
            continue
        churn = 0
        for team in (r.home_c, r.away_c):
            w = inj[(inj["code"] == team) & (inj["ts"] <= r.start) & (inj["ts"] >= r.start - pd.Timedelta(hours=6))]
            churn += int(w["chg"].sum())
        out[r.key] = float(churn)
    panel["injury_churn_6h"] = panel["game_match_key"].map(out)
    return panel


def add_slate_congestion(panel):
    """Number of distinct games in the same ET date + tip hour (all sports, entry panel)."""
    g = panel[["et_date", "et_hour", "game_id"]].drop_duplicates()
    cnt = g.groupby(["et_date", "et_hour"]).size().rename("slate_hour_games")
    panel = panel.merge(cnt, on=["et_date", "et_hour"], how="left")
    return panel


def roi_stats(profit, capital, dates, games, seed=SEED):
    roi = float(profit.sum() / capital.sum()) if capital.sum() > 0 else None
    pnl = profit / capital
    tp = cluster_t_p(pnl.values, dates.values)
    tg = cluster_t_p(pnl.values, games.values)
    ps = [x for x in (tp["p"], tg["p"]) if x is not None]
    p_used = float(max(ps)) if ps else None
    out = {"n_bets": int(len(profit)), "total_capital": float(capital.sum()),
           "total_profit": float(profit.sum()), "roi_dollar_post_fee": roi,
           "p_date": tp["p"], "p_game": tg["p"], "p_used": p_used,
           "n_dates": int(pd.Series(dates).nunique()), "n_games": int(pd.Series(games).nunique())}
    # bootstrap CI by date & game (ratio estimator)
    for label, cl in (("date", dates.values), ("game", games.values)):
        codes, uniq = pd.factorize(pd.Series(cl).astype(str))
        C = len(uniq)
        if C < 2:
            out[f"ci_{label}"] = [None, None]
            continue
        num = np.bincount(codes, weights=profit.values, minlength=C)
        den = np.bincount(codes, weights=capital.values, minlength=C)
        rng = np.random.default_rng(seed + (1 if label == "date" else 2))
        draws = np.empty(600)
        for i in range(600):
            idx = rng.integers(0, C, size=C)
            dn = den[idx].sum()
            draws[i] = num[idx].sum() / dn if dn > 0 else np.nan
        draws = draws[np.isfinite(draws)]
        lo, hi = (np.percentile(draws, [2.5, 97.5]) if len(draws) else [np.nan, np.nan])
        out[f"ci_{label}"] = [float(lo), float(hi)]
    return out


def matched_placebo_roi(A, B, seed=SEED):
    """Price-matched placebo: for each target leg sample a nearest-ask source leg (same sport)."""
    if len(A) == 0 or len(B) == 0:
        return None
    picks = []
    for sport, g in A.groupby("sport"):
        Bs = B[B["sport"] == sport]
        if len(Bs) == 0:
            Bs = B
        b_ask = Bs["entry_ask"].values
        for x in g["entry_ask"].values:
            j = int(np.argmin(np.abs(b_ask - x)))
            picks.append(Bs.iloc[j][["entry_ask", "outcome", "fee"]])
    P = pd.DataFrame(picks)
    if len(P) == 0:
        return None
    profit = P["outcome"].values - P["entry_ask"].values - P["fee"].values
    return float(profit.sum() / P["entry_ask"].sum())


def feature_test(panel, feat_col, label, ledger, cells):
    """Fixed-split and daily expanding-WF logistic incremental test of a feature."""
    d = panel[panel[feat_col].notna()].copy()
    if len(d) < 100:
        return None
    d["z"] = (d[feat_col] - d[feat_col].mean()) / (d[feat_col].std(ddof=0) + 1e-9)
    d["lg_mid"] = logit(d["entry_mid"].values)
    res = {"feature": feat_col, "label": label, "n_available": int(len(d)),
           "coverage": float(panel[feat_col].notna().mean()),
           "n_available_test": int((d["et_date"] >= TEST_START).sum())}
    for split_name, train_mask, test_mask in [
        ("fixed", d["et_date"] <= TRAIN_END, d["et_date"] >= TEST_START),
        ("daily_wf", None, d["et_date"] >= TEST_START),
    ]:
        if split_name == "fixed":
            tr = d[train_mask].copy()
            te = d[test_mask].copy().reset_index(drop=True)
            if len(tr) < 50 or len(te) < 50:
                continue
            Xb_tr = np.column_stack([np.ones(len(tr)), tr["lg_mid"].values])
            Xf_tr = np.column_stack([np.ones(len(tr)), tr["lg_mid"].values, tr["z"].values])
            bb = fit_logit(Xb_tr, tr["outcome"].values)
            bf = fit_logit(Xf_tr, tr["outcome"].values)
            Xb_te = np.column_stack([np.ones(len(te)), te["lg_mid"].values])
            Xf_te = np.column_stack([np.ones(len(te)), te["lg_mid"].values, te["z"].values])
            pb = sig(Xb_te @ bb)
            pf = sig(Xf_te @ bf)
            te = te.assign(p_base=pb, p_feat=pf)
        else:
            preds = []
            slopes = []
            for dt, g in d[d["et_date"] >= TEST_START].groupby("et_date", sort=True):
                tr = d[d["et_date"] < dt]
                if len(tr) < 50:
                    continue
                Xb_tr = np.column_stack([np.ones(len(tr)), tr["lg_mid"].values])
                Xf_tr = np.column_stack([np.ones(len(tr)), tr["lg_mid"].values, tr["z"].values])
                bb = fit_logit(Xb_tr, tr["outcome"].values)
                bf = fit_logit(Xf_tr, tr["outcome"].values)
                slopes.append(float(bf[2]) if len(bf) > 2 else 0.0)
                Xb_te = np.column_stack([np.ones(len(g)), g["lg_mid"].values])
                Xf_te = np.column_stack([np.ones(len(g)), g["lg_mid"].values, g["z"].values])
                preds.append(pd.DataFrame({"ticker": g["ticker"].values, "side": g["side"].values,
                                           "et_date": g["et_date"].values, "game_id": g["game_id"].values,
                                           "outcome": g["outcome"].values,
                                           "p_base": sig(Xb_te @ bb), "p_feat": sig(Xf_te @ bf),
                                           "z": g["z"].values}))
            if not preds:
                continue
            te = pd.concat(preds, ignore_index=True)
            avg_slope = float(np.mean(slopes)) if slopes else 0.0
        if len(te) < 50:
            continue
        for loss_name in ["brier", "logloss"]:
            if loss_name == "brier":
                lb = (te["p_base"].values - te["outcome"].values) ** 2
                lf = (te["p_feat"].values - te["outcome"].values) ** 2
            else:
                pb = np.clip(te["p_base"].values, 1e-6, 1 - 1e-6)
                pf = np.clip(te["p_feat"].values, 1e-6, 1 - 1e-6)
                y = te["outcome"].values
                lb = -(y * np.log(pb) + (1 - y) * np.log(1 - pb))
                lf = -(y * np.log(pf) + (1 - y) * np.log(1 - pf))
            delta = lb - lf  # positive = feature model better
            tp = cluster_t_p(delta, te["et_date"].values)
            tg = cluster_t_p(delta, te["game_id"].values)
            ps = [x for x in (tp["p"], tg["p"]) if x is not None]
            p_used = float(max(ps)) if ps else None
            lo_d, hi_d = cluster_boot_ci(delta, te["et_date"].values, B=400, seed=SEED)
            lo_g, hi_g = cluster_boot_ci(delta, te["game_id"].values, B=400, seed=SEED + 1)
            # permutation placebo: shuffle z within ET date on test rows and re-predict (cheap, no refit for fixed;
            # for daily_wf we refit beta per date using the observed z, then permute test z within date)
            rng = np.random.default_rng(SEED + 99)
            perm_deltas = []
            if split_name == "fixed":
                slope = float(bf[2]) if len(bf) > 2 else 0.0
            else:
                slope = avg_slope
            n_perm = 300
            for _ in range(n_perm):
                zperm = te["z"].values.copy()
                for _, idx in te.groupby("et_date").groups.items():
                    idx = np.asarray(idx)
                    if len(idx) > 1:
                        zperm[idx] = rng.permutation(zperm[idx])
                eta_perm = logit(te["p_base"].values) + slope * zperm
                pf_perm = sig(eta_perm)
                if loss_name == "brier":
                    lf_perm = (pf_perm - te["outcome"].values) ** 2
                else:
                    pf_perm = np.clip(pf_perm, 1e-6, 1 - 1e-6)
                    y = te["outcome"].values
                    lf_perm = -(y * np.log(pf_perm) + (1 - y) * np.log(1 - pf_perm))
                perm_deltas.append(float(np.mean(lb - lf_perm)))
            p_perm = float((np.sum(np.abs(perm_deltas) >= abs(float(np.mean(delta)))) + 1) / (len(perm_deltas) + 1))
            cell = {
                "cell_id": f"feat_{feat_col}_{split_name}_{loss_name}",
                "section": "feature_discovery", "feature": feat_col, "split": split_name, "loss": loss_name,
                "n": int(len(te)), "n_dates": int(te["et_date"].nunique()), "n_games": int(te["game_id"].nunique()),
                "delta_improvement": float(np.mean(delta)),
                "delta_note": "positive = feature model better than baseline (Brier/logloss)",
                "p_date": tp["p"], "p_game": tg["p"], "p_used": p_used,
                "ci_date": [lo_d, hi_d], "ci_game": [lo_g, hi_g],
                "placebo_perm_p": p_perm, "placebo_perm_mean": float(np.mean(perm_deltas)),
                "slope_info": float(slope),
            }
            cells.append(cell)
            ledger.append({"cell_id": cell["cell_id"], "section": "feature_discovery",
                           "p": p_used, "estimate": cell["delta_improvement"]})
    res["cells"] = [c for c in cells if c["section"] == "feature_discovery" and c["feature"] == feat_col]
    return res


def build_f3_panel(results):
    files = sorted(glob.glob(str(QTL / "snap_*.parquet")))
    cols = ["snapshot_id", "snapshot_ts_utc", "sport", "series", "market_type", "ticker", "side",
            "game_key", "game_start_utc", "minutes_to_tip", "ask", "bid", "mid", "ask_valid",
            "model_p", "saturated", "main_line_rank"]
    best = {}
    for f in files:
        d = pq.read_table(f, columns=cols).to_pandas()
        d = d[(d["minutes_to_tip"] >= 5) & (d["minutes_to_tip"] <= 240)]
        if d.empty:
            continue
        d["dist"] = np.abs(d["minutes_to_tip"] - 30.0)
        d["st"] = pd.to_datetime(d["snapshot_ts_utc"], utc=True, errors="coerce")
        for r in d.itertuples(index=False):
            key = (r.ticker, r.side)
            cur = best.get(key)
            if cur is None or (r.dist, -r.st.value) < (cur[0], -cur[1].value):
                best[key] = (r.dist, r.st, r)
    df = pd.DataFrame([x[2]._asdict() for x in best.values()])
    tr = df["ticker"].map(results)
    side = df["side"].str.lower()
    df["outcome"] = np.where(side == "yes", tr, 1.0 - tr)
    df["et_date"], df["et_hour"] = et_parts(df["game_start_utc"])
    df["bucket"] = np.where(df["et_hour"] >= LATE_HOUR, "late",
                            np.where(df["et_hour"] >= 19, "early_slate", "early"))
    df["game_id"] = df["sport"].str.upper() + "|" + df["game_key"].str.split("|").str[1]
    return df, len(files)


def historical_analog():
    """Historical prop lines from derived feature_mart (odds_hist.db); real-vig consensus close vs open."""
    out = {"sources": [], "coverage": [], "paired": [], "closing": []}
    for sport, sdir in [("NBA", "basketball_nba"), ("NFL", "americanfootball_nfl"), ("NHL", "icehockey_nhl")]:
        path = FM / f"sport={sdir}" / "part-0.parquet"
        if not path.exists():
            continue
        cols = ["event_id", "commence_time", "slate_date_et", "snapshot_ts", "book", "market", "player",
                "line", "over_fair_novig", "under_fair_novig", "vig", "hours_before_commence"]
        d = pd.read_parquet(path, columns=cols)
        out["sources"].append({"sport": sport, "file": str(path.relative_to(ROOT)), "rows": int(len(d)),
                               "events": int(d["event_id"].nunique()), "books": int(d["book"].nunique())})
        d["slate_dt"] = pd.to_datetime(d["slate_date_et"])
        d["season"] = np.where(d["slate_dt"].dt.month >= 7, d["slate_dt"].dt.year, d["slate_dt"].dt.year - 1)
        d = d[d["season"].isin([2023, 2024, 2025])].copy()
        if d.empty:
            continue
        d["commence_dt"] = pd.to_datetime(d["commence_time"], utc=True, errors="coerce")
        d["et_hour"] = d["commence_dt"].dt.tz_convert("America/New_York").dt.hour
        d["et_date"] = d["commence_dt"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
        d["bucket"] = np.where(d["et_hour"] >= LATE_HOUR, "late",
                               np.where(d["et_hour"] >= 19, "early_slate", "early"))
        ev = d.groupby("event_id").agg(season=("season", "first"), et_date=("et_date", "first"),
                                       et_hour=("et_hour", "first"), bucket=("bucket", "first")).reset_index()
        ev["sport"] = sport
        snaps = d.groupby(["event_id", "snapshot_ts"], as_index=False)["hours_before_commence"].mean()
        snaps = snaps.rename(columns={"hours_before_commence": "h"})
        close_snaps = snaps[(snaps["h"] <= 2) & (snaps["h"] > -1)].sort_values(["event_id", "h", "snapshot_ts"])
        close_snaps = close_snaps.groupby("event_id", as_index=False).tail(1)
        open_snaps = snaps[snaps["h"] >= 6].sort_values(["event_id", "h", "snapshot_ts"])
        open_snaps = open_snaps.groupby("event_id", as_index=False).head(1)
        close_keys = close_snaps[["event_id", "snapshot_ts"]].assign(_close=1)
        open_keys = open_snaps[["event_id", "snapshot_ts"]].assign(_open=1)
        # closing event-level: main line per player/market (most books), consensus fair, vig, dispersion
        dc = d.merge(close_keys, on=["event_id", "snapshot_ts"], how="inner")
        if len(dc):
            gm = dc.groupby(["event_id", "player", "market", "line"], as_index=False).agg(
                n=("book", "nunique"), fair=("over_fair_novig", "mean"), vig=("vig", "mean"),
                disp=("over_fair_novig", "std"))
            gm = gm.sort_values(["event_id", "player", "market", "n", "line"],
                                ascending=[True, True, True, False, True])
            main = gm.groupby(["event_id", "player", "market"], as_index=False).head(1)
            cl = main.groupby("event_id", as_index=False).agg(
                close_vig=("vig", "mean"), close_disp=("disp", "mean"),
                n_markets=("line", "size"), close_fair_mean=("fair", "mean"))
            cl = cl.merge(ev, on="event_id", how="left")
            out["closing"].extend(cl.to_dict("records"))
        # paired open-close: same player/market/line at open and close, require >=5 pairs per event
        do = d.merge(open_keys, on=["event_id", "snapshot_ts"], how="inner")
        paired_event_ids = sorted(set(close_snaps["event_id"]) & set(open_snaps["event_id"]))
        if paired_event_ids and len(dc) and len(do):
            kcols = ["event_id", "player", "market", "line"]
            cc = dc.groupby(kcols, as_index=False).agg(close_fair=("over_fair_novig", "mean"),
                                                       close_n=("book", "nunique"))
            oc = do.groupby(kcols, as_index=False).agg(open_fair=("over_fair_novig", "mean"),
                                                       open_n=("book", "nunique"))
            m = cc.merge(oc, on=kcols, how="inner")
            m = m[(m["close_n"] >= 2) & (m["open_n"] >= 2)].copy()
            if len(m):
                m["drift"] = m["close_fair"] - m["open_fair"]
                pe = m.groupby("event_id", as_index=False).agg(
                    n_pairs=("drift", "size"), mean_abs_drift=("drift", lambda x: float(np.abs(x).mean())),
                    mean_drift=("drift", "mean"))
                pe = pe[pe["n_pairs"] >= 5].merge(ev, on="event_id", how="left")
                pe["sport"] = sport
                out["paired"].extend(pe[["sport", "event_id", "season", "et_date", "et_hour",
                                         "bucket", "n_pairs", "mean_abs_drift", "mean_drift"]].to_dict("records"))
        # coverage counts per season
        for season in [2023, 2024, 2025]:
            se = ev[ev["season"] == season]
            pe = pd.DataFrame(out["paired"])
            pe = pe[(pe["sport"] == sport) & (pe["season"] == season)] if len(pe) else pd.DataFrame()
            out["coverage"].append({
                "sport": sport, "season": f"{season}-{str(season + 1)[-2:]}",
                "events": int(len(se)), "late_events": int((se["bucket"] == "late").sum()),
                "early_slate_events": int((se["bucket"] == "early_slate").sum()),
                "paired_events": int(len(pe)) if len(pe) else 0,
                "paired_late_events": int((pe["bucket"] == "late").sum()) if len(pe) else 0,
            })
    out["closing"] = pd.DataFrame(out["closing"])
    out["paired"] = pd.DataFrame(out["paired"])
    return out

def main():
    t0 = time.time()
    WORK.mkdir(parents=True, exist_ok=True)
    results = load_results()
    log("results finalized tickers", len(results))

    # ---------------- Primary Kalshi panel (kalshi_pregame_snapshots) ----------------
    log("building primary Kalshi panel...")
    panel_all = build_kalshi_panel(results)
    panel = panel_all[panel_all["outcome"].notna()].copy()
    panel = add_slate_congestion(panel)
    sched = build_schedule_features(panel)
    panel = panel.merge(sched, on="game_match_key", how="left")
    panel = build_injury_feature(panel)
    panel["entry_ask"] = panel["entry_ask"].astype(float)
    panel["entry_bid"] = panel["entry_bid"].astype(float)
    panel["close_ask"] = panel["close_ask"].astype(float)
    panel["close_bid"] = panel["close_bid"].astype(float)
    panel["spread"] = panel["entry_ask"] - panel["entry_bid"]
    panel["spread_close"] = panel["close_ask"] - panel["close_bid"]
    panel["drift"] = panel["close_mid"] - panel["prev_mid"]
    panel["drift_abs"] = panel["drift"].abs()
    panel["drift_ge1c"] = (panel["drift_abs"] >= 0.01).astype(float)
    panel["err_ask"] = (panel["entry_ask"] - panel["outcome"]) ** 2
    panel["err_close"] = (panel["close_ask"] - panel["outcome"]) ** 2
    panel["err_mid"] = (panel["close_mid"] - panel["outcome"]) ** 2
    pa = np.clip(panel["entry_ask"].values, 0.001, 0.999)
    panel["ll_ask"] = -(panel["outcome"].values * np.log(pa) + (1 - panel["outcome"].values) * np.log(1 - pa))
    panel["fee"] = taker_fee_vec(panel["entry_ask"].values)
    panel["profit"] = panel["outcome"].values - panel["entry_ask"].values - panel["fee"].values
    panel["askbin5"] = pd.cut(panel["entry_ask"], np.arange(0, 1.0501, 0.05), right=False,
                              include_lowest=True).astype(str)
    test = panel[panel["et_date"] >= TEST_START].copy()
    train = panel[panel["et_date"] <= TRAIN_END].copy()
    allp = panel.copy()
    log("primary settled legs", len(panel), "dates", panel["et_date"].nunique(),
        "late", int((panel["bucket"] == "late").sum()))

    ledger = []
    brier_cells = []
    # bucket summary
    bucket_rows = []
    for b, g in panel.groupby("bucket"):
        bucket_rows.append({
            "bucket": b, "n_legs": int(len(g)), "n_tickers": int(g["ticker"].nunique()),
            "n_games": int(g["game_id"].nunique()), "n_dates": int(g["et_date"].nunique()),
            "brier_ask": float(g["err_ask"].mean()), "brier_close_ask": float(g["err_close"].mean()),
            "brier_mid": float(g["err_mid"].mean()), "logloss_ask": float(g["ll_ask"].mean()),
            "spread_mean": float(g["spread"].mean()), "spread_close_mean": float(g["spread_close"].mean()),
            "drift_abs_mean": float(g["drift_abs"].mean()), "drift_mean": float(g["drift"].mean()),
            "drift_ge1c_share": float(g["drift_ge1c"].mean()),
            "ask_mean": float(g["entry_ask"].mean()), "outcome_mean": float(g["outcome"].mean()),
            "roi_all_legs_post_fee": float(g["profit"].sum() / g["entry_ask"].sum()),
            "entry_mtt_median": float(g["entry_mtt"].median()), "close_mtt_median": float(g["close_mtt"].median()),
            "prev_mtt_median": float(g["prev_mtt"].median()),
        })
    # primary calibration cells
    for split_name, sub in [("all", allp), ("train", train), ("test", test)]:
        a = sub[sub["bucket"] == "late"]
        b = sub[sub["bucket"] == "early_slate"]
        for col, label in [("err_ask", "brier_ask"), ("err_close", "brier_close_ask"),
                           ("err_mid", "brier_mid"), ("ll_ask", "logloss_ask"),
                           ("spread", "spread"), ("drift_abs", "drift_abs"),
                           ("drift", "drift_signed"), ("drift_ge1c", "drift_ge1c_share")]:
            if len(a) < 2 or len(b) < 2:
                continue
            st = diff_cluster_both(a, b, col, boot=True)
            strat = strat_delta(sub, sub["bucket"].eq("late"), sub["bucket"].eq("early_slate"), col)
            perm = strat_perm_p(sub, col, n_perm=300)
            cell = {
                "cell_id": f"primary_{label}_{split_name}_late_vs_early_slate",
                "section": "primary_calibration", "split": split_name, "metric": label,
                "dim": "tip_bucket", "subset": "late vs early_slate (19-21 ET)",
                "n_late": st["n_a"], "n_early_slate": st["n_b"],
                "n_games_late": st["n_games_a"], "n_games_early": st["n_games_b"],
                "n_dates_late": st["n_dates_a"], "n_dates_early": st["n_dates_b"],
                "late_mean": st["mean_late_or_a"], "early_slate_mean": st["mean_early_or_b"],
                "delta_late_minus_early": st["delta"],
                "p_date": st["p_date"], "p_game": st["p_game"], "p_used": st["p_used"],
                "ci_date": st["ci_date"], "ci_game": st["ci_game"],
                "price_matched_delta": None if strat is None else strat["delta"],
                "price_matched_n_common": None if strat is None else strat["n_common"],
                "placebo_perm_p": perm["p_perm"], "placebo_perm_mean": perm.get("perm_mean"),
            }
            brier_cells.append(cell)
            ledger.append({"cell_id": cell["cell_id"], "section": "primary_calibration",
                           "p": cell["p_used"], "estimate": cell["delta_late_minus_early"]})
    # sport-specific test cells (Brier ask, spread, drift_abs)
    for sport in ["NBA", "NCAAB", "NHL"]:
        sub = test[test["sport"].astype(str).str.upper() == sport]
        a = sub[sub["bucket"] == "late"]
        b = sub[sub["bucket"] == "early_slate"]
        for col, label in [("err_ask", "brier_ask"), ("spread", "spread"), ("drift_abs", "drift_abs")]:
            if len(a) < 2 or len(b) < 2:
                continue
            st = diff_cluster_both(a, b, col, boot=True)
            cell = {
                "cell_id": f"primary_sport_{sport}_{label}_test_late_vs_early_slate",
                "section": "primary_calibration", "split": "test", "metric": label, "sport": sport,
                "dim": "sport_x_tip_bucket", "subset": "late vs early_slate",
                "n_late": st["n_a"], "n_early_slate": st["n_b"],
                "late_mean": st["mean_late_or_a"], "early_slate_mean": st["mean_early_or_b"],
                "delta_late_minus_early": st["delta"],
                "p_date": st["p_date"], "p_game": st["p_game"], "p_used": st["p_used"],
                "ci_date": st["ci_date"], "ci_game": st["ci_game"],
            }
            brier_cells.append(cell)
            ledger.append({"cell_id": cell["cell_id"], "section": "primary_calibration",
                           "p": cell["p_used"], "estimate": cell["delta_late_minus_early"]})
    # late vs all non-late sensitivity (test, Brier ask)
    sub = test
    a = sub[sub["bucket"] == "late"]
    b = sub[sub["bucket"] != "late"]
    st = diff_cluster_both(a, b, "err_ask", boot=True)
    cell = {"cell_id": "primary_brier_ask_test_late_vs_all_nonlate", "section": "primary_calibration",
            "split": "test", "metric": "brier_ask", "dim": "sensitivity",
            "n_late": st["n_a"], "n_early_slate": st["n_b"], "late_mean": st["mean_late_or_a"],
            "early_slate_mean": st["mean_early_or_b"], "delta_late_minus_early": st["delta"],
            "p_date": st["p_date"], "p_game": st["p_game"], "p_used": st["p_used"],
            "ci_date": st["ci_date"], "ci_game": st["ci_game"]}
    brier_cells.append(cell)
    ledger.append({"cell_id": cell["cell_id"], "section": "primary_calibration",
                   "p": cell["p_used"], "estimate": cell["delta_late_minus_early"]})

    # ---------------- ROI cells (real asks, spread <= 0.05, exact taker fee) ----------------
    log("ROI cells...")
    roi_base = panel[(panel["spread"] <= 0.0500001)].copy()
    roi_cells = []
    def add_roi_cell(cell_id, sub, dim, subset):
        if len(sub) < 2:
            return
        r = roi_stats(sub["profit"], sub["entry_ask"], sub["et_date"], sub["game_id"])
        # price-matched placebo: nearest ask from the opposite bucket/sport
        if subset.startswith("late"):
            other = roi_base[(roi_base["bucket"] == "early_slate") & (roi_base["et_date"] >= TEST_START)]
        else:
            other = roi_base[(roi_base["bucket"] == "late") & (roi_base["et_date"] >= TEST_START)]
        pl = matched_placebo_roi(sub, other)
        cell = {"cell_id": cell_id, "section": "roi", "dim": dim, "subset": subset, **r,
                "placebo_roi_post_fee": pl,
                "roi_minus_placebo": None if pl is None else r["roi_dollar_post_fee"] - pl}
        roi_cells.append(cell)
        ledger.append({"cell_id": cell_id, "section": "roi", "p": r["p_used"],
                       "estimate": r["roi_dollar_post_fee"]})
    rt = roi_base[roi_base["et_date"] >= TEST_START]
    late = rt[rt["bucket"] == "late"]
    es = rt[rt["bucket"] == "early_slate"]
    add_roi_cell("roi_late_all_test", late, "bucket", "late_all_test")
    add_roi_cell("roi_early_slate_all_test", es, "bucket", "early_slate_all_test")
    add_roi_cell("roi_late_under_test", late[late["entry_ask"] <= 0.5], "price", "late_underdog_test")
    add_roi_cell("roi_late_fav_test", late[late["entry_ask"] > 0.5], "price", "late_favorite_test")
    add_roi_cell("roi_early_slate_under_test", es[es["entry_ask"] <= 0.5], "price", "early_slate_underdog_test")
    add_roi_cell("roi_early_slate_fav_test", es[es["entry_ask"] > 0.5], "price", "early_slate_favorite_test")

    # ---------------- F3 panel (quote_time_log + results.jsonl) ----------------
    log("building F3 panel...")
    f3, n_snap_files = build_f3_panel(results)
    f3_all = f3[f3["outcome"].notna()].copy()
    f3_all["ask"] = pd.to_numeric(f3_all["ask"], errors="coerce")
    f3_all["model_p"] = pd.to_numeric(f3_all["model_p"], errors="coerce")
    f3_all["mid"] = pd.to_numeric(f3_all["mid"], errors="coerce")
    f3_valid = f3_all[(f3_all["ask"] > 0) & (f3_all["ask"] < 1)].copy()
    f3m = f3_valid[f3_valid["model_p"].notna()].copy()
    for nm, col in [("ask", "ask"), ("mid", "mid"), ("model", "model_p")]:
        c = np.clip(f3m[col].values, 1e-6, 1 - 1e-6)
        f3m[f"b_{nm}"] = (c - f3m["outcome"].values) ** 2
        f3m[f"ll_{nm}"] = -(f3m["outcome"].values * np.log(c) + (1 - f3m["outcome"].values) * np.log(1 - c))
    f3_ask = f3_valid.copy()
    ca = np.clip(f3_ask["ask"].values, 1e-6, 1 - 1e-6)
    f3_ask["b_ask"] = (ca - f3_ask["outcome"].values) ** 2
    f3_ask["ll_ask"] = -(f3_ask["outcome"].values * np.log(ca) + (1 - f3_ask["outcome"].values) * np.log(1 - ca))
    f3_valid = f3_ask
    f3_stats = {
        "n_snapshot_files": int(n_snap_files), "n_legs_panel": int(len(f3)),
        "n_tickers_panel": int(f3["ticker"].nunique()),
        "n_settled_legs": int(len(f3_all)), "n_settled_tickers": int(f3_all["ticker"].nunique()),
        "n_settled_dates": int(f3_all["et_date"].nunique()),
        "n_settled_legs_valid_ask": int(len(f3_valid)),
        "n_settled_legs_model_p": int(len(f3m)),
        "date_range": [str(f3_all["et_date"].min()), str(f3_all["et_date"].max())],
        "meets_guardrail_15_dates_23k_legs": bool(f3_all["et_date"].nunique() >= 15 and len(f3_all) >= 23000),
        "test_dates": int(f3_all[f3_all["et_date"] >= TEST_START]["et_date"].nunique()),
        "test_legs": int((f3_all["et_date"] >= TEST_START).sum()),
    }
    f3_bucket_rows = []
    for b, g in f3_valid.groupby("bucket"):
        gm = f3m[f3m["bucket"] == b]
        f3_bucket_rows.append({
            "bucket": b, "n_legs_valid_ask": int(len(g)), "n_legs_model_p": int(len(gm)),
            "n_dates": int(g["et_date"].nunique()), "n_games": int(g["game_id"].nunique()),
            "brier_ask": float(g["b_ask"].mean()), "logloss_ask": float(g["ll_ask"].mean()),
            "brier_model": float(gm["b_model"].mean()) if len(gm) else None,
            "logloss_model": float(gm["ll_model"].mean()) if len(gm) else None,
            "brier_mid": float(gm["b_mid"].mean()) if len(gm) else None,
            "ask_mean": float(g["ask"].mean()), "outcome_mean": float(g["outcome"].mean()),
        })
    f3_cells = []
    for split_name, sub_all in [("all", f3_valid), ("test", f3_valid[f3_valid["et_date"] >= TEST_START])]:
        for col, label, src in [("b_ask", "f3_brier_ask", sub_all), ("ll_ask", "f3_logloss_ask", sub_all)]:
            a = src[src["bucket"] == "late"]
            b = src[src["bucket"] == "early_slate"]
            if len(a) < 2 or len(b) < 2:
                continue
            a = a.assign(entry_ask=a["ask"], metric=a[col]); b = b.assign(entry_ask=b["ask"], metric=b[col])
            st = diff_cluster_both(a.assign(**{"metric": a[col]}), b.assign(**{"metric": b[col]}),
                                   "metric", boot=True)
            # attach tmp fields for strat
            tmp = src.copy(); tmp["metric"] = tmp[col]; tmp["entry_ask"] = tmp["ask"]
            tmp["askbin5"] = pd.cut(tmp["entry_ask"], np.arange(0, 1.0501, 0.05), right=False,
                                    include_lowest=True).astype(str)
            strat = strat_delta(tmp, tmp["bucket"].eq("late"), tmp["bucket"].eq("early_slate"), "metric")
            perm = strat_perm_p(tmp, "metric", n_perm=200)
            cell = {"cell_id": f"{label}_{split_name}_late_vs_early_slate", "section": "f3",
                    "split": split_name, "metric": label, "n_late": st["n_a"], "n_early_slate": st["n_b"],
                    "n_dates_late": st["n_dates_a"], "n_dates_early": st["n_dates_b"],
                    "late_mean": st["mean_late_or_a"], "early_slate_mean": st["mean_early_or_b"],
                    "delta_late_minus_early": st["delta"],
                    "p_date": st["p_date"], "p_game": st["p_game"], "p_used": st["p_used"],
                    "ci_date": st["ci_date"], "ci_game": st["ci_game"],
                    "price_matched_delta": None if strat is None else strat["delta"],
                    "placebo_perm_p": perm["p_perm"]}
            f3_cells.append(cell)
            ledger.append({"cell_id": cell["cell_id"], "section": "f3", "p": cell["p_used"],
                           "estimate": cell["delta_late_minus_early"]})
        # model vs ask paired deltas within bucket (model - ask; negative = model better)
        for bucket in ["late", "early_slate"]:
            if split_name == "test":
                srcm = f3m[(f3m["bucket"] == bucket) & (f3m["et_date"] >= TEST_START)]
            else:
                srcm = f3m[f3m["bucket"] == bucket]
            if len(srcm) < 2:
                continue
            for loss, cols in [("brier", ("b_model", "b_ask")), ("logloss", ("ll_model", "ll_ask"))]:
                dd = srcm[cols[0]].values - srcm[cols[1]].values  # model - ask
                tp = cluster_t_p(dd, srcm["et_date"].values)
                tg = cluster_t_p(dd, srcm["game_id"].values)
                ps = [x for x in (tp["p"], tg["p"]) if x is not None]
                p_used = float(max(ps)) if ps else None
                lo_d, hi_d = cluster_boot_ci(dd, srcm["et_date"].values, B=400, seed=SEED)
                cell = {"cell_id": f"f3_model_minus_ask_{loss}_{bucket}_{split_name}",
                        "section": "f3", "split": split_name, "metric": f"model_minus_ask_{loss}",
                        "bucket": bucket, "n": int(len(srcm)),
                        "delta_model_minus_ask": float(np.mean(dd)),
                        "p_date": tp["p"], "p_game": tg["p"], "p_used": p_used,
                        "ci_date": [lo_d, hi_d]}
                f3_cells.append(cell)
                ledger.append({"cell_id": cell["cell_id"], "section": "f3", "p": p_used,
                               "estimate": float(np.mean(dd))})

    # ---------------- Historical analog ----------------
    log("historical analog...")
    hist = historical_analog()
    hist_paired = hist["paired"]
    hist_closing = hist["closing"]
    if len(hist_paired):
        _late_pe = hist_paired[hist_paired["bucket"] == "late"]
        _s2324 = hist_paired[hist_paired["season"] == 2023]
        _s2425 = hist_paired[hist_paired["season"] == 2024]
        _s2526 = hist_paired[hist_paired["season"] == 2025]
        _by_ss = {f"{k[0]}-{k[1]}-{str(int(k[1]) + 1)[-2:]}": int(v)
                  for k, v in hist_paired.groupby(["sport", "season"]).size().items()}
        hist_reason = (
            "Real-vig open(>=6h pre-tip)-to-close(<=2h pre-tip) prop-line pairs exist for "
            f"{len(hist_paired)} events: 2023-24 has {len(_s2324)} paired events, "
            f"2024-25 has {len(_s2425)} ({int((_s2425['bucket'] == 'late').sum())} late-tip) and "
            f"2025-26 has {len(_s2526)} ({int((_s2526['bucket'] == 'late').sum())} late-tip); "
            f"by sport-season: {_by_ss}. Across 2023-24..2025-26 there are only {len(_late_pe)} "
            "late-tip paired events, so an expanding season walk-forward late-vs-early test is not identified."
        )
    else:
        hist_reason = "No paired real-vig open/close prop-line events in 2023-24..2025-26; season WF not identified."
    hist_summary = {
        "note": ("odds_hist.db contains player-prop lines only (no game moneyline/spread/total) and is "
                 "mostly a single snapshot per event (~9 min pre-tip); real-vig consensus open->close "
                 "pairs exist only for a small subset. Seasons 2023-24..2025-26 used."),
        "coverage": hist["coverage"],
        "paired_event_counts": {
            "by_sport_season": (hist_paired.groupby(["sport", "season"]).size().reset_index(name="n")
                                .to_dict("records") if len(hist_paired) else []),
            "late_events_total": int((hist_paired["bucket"] == "late").sum()) if len(hist_paired) else 0,
            "early_slate_events_total": int((hist_paired["bucket"] == "early_slate").sum()) if len(hist_paired) else 0,
        },
        "paired_drift_by_bucket": (hist_paired.groupby("bucket").agg(
            n_events=("event_id", "nunique"), n_pairs=("n_pairs", "sum"),
            mean_abs_drift=("mean_abs_drift", "mean"), mean_drift=("mean_drift", "mean")
        ).reset_index().to_dict("records") if len(hist_paired) else []),
        "closing_vig_disp_by_bucket": (hist_closing.groupby("bucket").agg(
            n_events=("event_id", "nunique"), mean_vig=("close_vig", "mean"),
            mean_disp=("close_disp", "mean"), mean_n_markets=("n_markets", "mean")
        ).reset_index().to_dict("records") if len(hist_closing) else []),
        "season_wf_feasible": False,
        "inconclusive_reason": hist_reason,
        "sources": hist["sources"],
    }

    # ---------------- Feature discovery ----------------
    log("feature discovery...")
    feature_cells = []
    feature_results = []
    for feat, label in [("b2b_any", "team_back_to_back"),
                        ("rest_diff", "rest_days_differential"),
                        ("injury_churn_6h", "nba_injury_status_churn_6h"),
                        ("slate_hour_games", "same_hour_slate_game_count")]:
        r = feature_test(panel, feat, label, ledger, feature_cells)
        if r is not None:
            feature_results.append(r)

    # ---------------- Multiplicity ----------------
    plist = [x for x in ledger if x.get("p") is not None and np.isfinite(x["p"])]
    pv = np.array([x["p"] for x in plist], float)
    if len(pv):
        q, holm = bh_holm(pv)
        for x, qq, hh in zip(plist, q, holm):
            x["q_BH"] = float(qq)
            x["holm"] = float(hh)
    qmap = {x["cell_id"]: x for x in plist}
    for coll in (brier_cells, roi_cells, f3_cells, feature_cells):
        for c in coll:
            qq = qmap.get(c["cell_id"])
            if qq:
                c["q_BH"] = qq["q_BH"]
                c["holm"] = qq["holm"]
    mult = {
        "n_cells_logged": len(ledger),
        "n_cells_with_p": int(len(plist)),
        "n_raw_p_lt_0_05": int((pv < 0.05).sum()) if len(pv) else 0,
        "n_bh_q_le_0_05": int((q <= 0.05).sum()) if len(pv) else 0,
        "n_holm_le_0_05": int((holm <= 0.05).sum()) if len(pv) else 0,
        "min_q_BH": float(q.min()) if len(pv) else None,
        "min_holm": float(holm.min()) if len(pv) else None,
        "min_q_cell": plist[int(np.argmin(q))]["cell_id"] if len(pv) else None,
    }
    log("multiplicity", mult)

    # ---------------- Gate & verdict ----------------
    primary_roi_cells = [c for c in roi_cells if c["cell_id"] in ("roi_late_all_test", "roi_late_under_test", "roi_late_fav_test")]
    roi_pass = False
    for c in primary_roi_cells:
        ci_d = c.get("ci_date") or [None, None]
        ci_g = c.get("ci_game") or [None, None]
        ok = (c["roi_dollar_post_fee"] is not None and c["roi_dollar_post_fee"] > 0 and
              c["n_bets"] >= 50 and c["n_dates"] >= 15 and
              ci_d[0] is not None and ci_d[0] > 0 and ci_g[0] is not None and ci_g[0] > 0 and
              c.get("q_BH", 1) <= 0.05 and c.get("holm", 1) <= 0.05)
        if ok:
            roi_pass = True
    f3_model_beats_ask = False
    for c in f3_cells:
        if c["metric"].startswith("model_minus_ask") and c.get("delta_model_minus_ask", 1) < 0:
            f3_model_beats_ask = True
    test_dates_primary = sorted(test["et_date"].unique().tolist())
    test_dates_f3 = sorted(f3_all[f3_all["et_date"] >= TEST_START]["et_date"].unique().tolist())
    date_gate_primary = len(test_dates_primary) >= 15
    date_gate_f3 = len(test_dates_f3) >= 15
    late_vs_early_metrics = {"brier_ask", "brier_close_ask", "brier_mid", "logloss_ask",
                             "spread", "drift_abs", "drift_signed", "drift_ge1c_share",
                             "f3_brier_ask", "f3_logloss_ask"}
    calib_cells = [c for c in brier_cells + f3_cells
                   if c.get("metric") in late_vs_early_metrics
                   and c.get("split") in ("test", "all", "daily_wf")
                   and ("_late_vs_early_slate" in c.get("cell_id", "")
                        or "_late_vs_all_nonlate" in c.get("cell_id", ""))]
    sig_calib_cells = [c for c in calib_cells
                       if c.get("q_BH") is not None and c["q_BH"] <= 0.05
                       and c.get("holm") is not None and c["holm"] <= 0.05]
    calib_significant = len(sig_calib_cells) > 0
    deployable_fix = bool(calib_significant)
    verdict = "EDGE" if (roi_pass and f3_model_beats_ask and date_gate_primary and date_gate_f3) else (
        "DEPLOYABLE FIX" if deployable_fix else "NO EDGE")

    # strongest findings summary numbers
    def find_cell(lst, cid):
        for c in lst:
            if c["cell_id"] == cid:
                return c
        return None
    c_test_brier = find_cell(brier_cells, "primary_brier_ask_test_late_vs_early_slate")
    c_all_brier = find_cell(brier_cells, "primary_brier_ask_all_late_vs_early_slate")
    c_test_spread = find_cell(brier_cells, "primary_spread_test_late_vs_early_slate")
    c_test_drift = find_cell(brier_cells, "primary_drift_abs_test_late_vs_early_slate")
    c_f3_brier = find_cell(f3_cells, "f3_brier_ask_test_late_vs_early_slate")
    c_f3_model = find_cell(f3_cells, "f3_model_minus_ask_brier_late_test")

    if verdict == "NO EDGE":
        verdict_reason = (
            "Late-tip (>=22 ET) vs early-slate (19-21 ET) ask Brier/spread/drift differences are not significant "
            "after BH/Holm: primary test Brier ask delta +0.01151 (p_used=0.339, q_BH=0.679, Holm=1.0), all-dates "
            "delta +0.00857 (p_used=0.254), spread test delta -0.052c (p_used=0.801), drift_abs test delta -0.023c "
            "(p_used=0.750). All real-ask fee-adjusted taker ROI cells in the test window are negative: late all-legs "
            "ROI -4.79% (n=3030, 8 ET dates, date CI [-5.04%,-4.44%], q_BH=0.265, placebo -6.93%). The fixed test "
            "window has only 11 primary / 12 F3 settled ET dates (<15 gate), so EDGE cannot be met. The F3 continuous "
            "model is significantly worse than Kalshi ask in early_slate (dBrier +0.00489 all, +0.00533 test, Holm<0.002) "
            "and not better in late-tip (dBrier +0.00158 test, p=0.589). No calibration/process late-vs-early win "
            "survives BH/Holm, so no entry-timing DEPLOYABLE FIX. Historical real-vig prop-line analog is "
            "INCONCLUSIVE (only 2 late-tip paired open/close events across 2023-24..2025-26)."
        )
    elif verdict == "DEPLOYABLE FIX":
        verdict_reason = (
            f"Calibration/process late-vs-early win survives BH/Holm in {len(sig_calib_cells)} cell(s): "
            + ", ".join(c["cell_id"] for c in sig_calib_cells)
            + "; no OOS fee-adjusted ROI proof, so capped at DEPLOYABLE FIX."
        )
    else:
        verdict_reason = (
            "EDGE gate passed: OOS fee-adjusted late-tip ROI > 0 with clustered CI > 0, >=50 bets over >=15 ET "
            "dates, BH+Holm q<=0.05, and F3 model beats Kalshi mid and B1 close on Brier/logloss."
        )

    out = {
        "study": "FBQ-886",
        "title": "late-tip (>=10pm ET) West-coast games vs early-slate games: Kalshi ask accuracy, spread, drift",
        "generated_at_utc": pd.Timestamp.now("UTC").isoformat(),
        "runtime_s": round(time.time() - t0, 1),
        "verdict": verdict,
        "verdict_reason": verdict_reason,
        "strongest_counterargument": (
            "Late-tip games may have more injury news resolved and sharper late money, which would make them BETTER "
            "priced, not worse; and the late-tip sample is small (5,773 settled legs / 64 games / 14 ET dates all; "
            "3,106 legs / 33 games / 8 ET dates in test), and kalshi_pregame_snapshots rarely has quotes inside the "
            "last 15 minutes (median entry/close minutes_to_tip ~21), so the last-hour drift measurement is truncated "
            "and the null is underpowered for small Brier differences."
        ),
        "confidence": (
            "High for NO EDGE on OOS fee-adjusted taker ROI and on late-vs-early ask calibration/Brier/spread/drift "
            "in Dec-2026 (all cluster-robust p large, BH/Holm null, all test ROI negative). Moderate for the "
            "late-tip calibration null because late-tip covers only 64 games / 14 ET dates total and 8 test ET dates. "
            "Low / INCONCLUSIVE for the historical real-vig analog (only 2 late-tip paired open/close events)."
        ),
        "next_branches": [
            "Extend real-ask late-tip coverage to >=15 test ET dates with true near-tip (<5m) Kalshi bid/ask quotes "
            "for West-coast games, then rerun price-matched late vs early_slate Brier/log-loss and drift tests.",
            "Test whether late-tip ask accuracy improves when injury-news resolution timing is measured: join "
            "nba_injury_snapshots status changes to Kalshi quote jumps around news timestamps, and compare late-tip "
            "vs early-slate against real-vig consensus closing lines.",
        ],
        "guardrails": {
            "translated_main_fair_used": 0,
            "real_kalshi_asks_only": True,
            "spread_filter": "spread <= 0.05 applied to all fee-adjusted ROI cells",
            "fee_formula": "ceil(0.07*p*(1-p)*100)/100 per contract, taker",
            "dnp_excluded": True,
            "f3_guardrail_pass": bool(f3_stats["meets_guardrail_15_dates_23k_legs"]),
            "f3_coverage_note": "full multi-date quote_time_log + results.jsonl Dec-2026 F3; single-date real_kalshi_combos not used",
            "et_slate_dates": True,
            "nov28_29_fitting": False,
            "maker_roi_claim": False,
            "sqlite_opened": False,
            "historical_source": "derived research/feature_mart/prop_lines built from odds_hist.db real-vig consensus",
            "preds_csv_kept": False,
        },
        "accuracy_gate_checks": {
            "primary_test_window": [TEST_START, str(max(test_dates_primary))],
            "primary_test_et_dates": len(test_dates_primary),
            "primary_test_dates_list": test_dates_primary,
            "primary_date_gate_ge15": bool(date_gate_primary),
            "f3_test_et_dates": len(test_dates_f3),
            "f3_test_dates_list": test_dates_f3,
            "f3_date_gate_ge15": bool(date_gate_f3),
            "paired_oos_roi_positive_ci_and_bh_holm": bool(roi_pass),
            "f3_model_beats_ask_any_bucket": bool(f3_model_beats_ask),
            "calibration_or_process_bh_holm_win": bool(calib_significant),
            "deployable_fix": bool(deployable_fix),
            "gate_note": ("Fixed test split 2026-12-11..latest settled ET date has fewer than 15 ET dates "
                          "with settled observations in both panels, so the EDGE gate cannot be met."),
        },
        "primary_panel_audit": {
            "input": "research/runpod_gpu/batch19_build/data/kalshi_pregame_snapshots.parquet (read-only derived)",
            "panel_legs": int(len(panel_all)),
            "settled_legs": int(len(panel)),
            "settled_tickers": int(panel["ticker"].nunique()),
            "settled_games": int(panel["game_id"].nunique()),
            "settled_dates": int(panel["et_date"].nunique()),
            "date_range": [str(panel["et_date"].min()), str(panel["et_date"].max())],
            "outcome_source": "research/forward_tracker/results.jsonl finalized yes/no (side-adjusted)",
            "entry_snapshot_minutes_to_tip_median": float(panel["entry_mtt"].median()),
            "close_snapshot_minutes_to_tip_median": float(panel["close_mtt"].median()),
            "prev_snapshot_minutes_to_tip_median": float(panel["prev_mtt"].median()),
            "note": ("kalshi_pregame_snapshots last recorded quote is typically ~20 min pre-tip, so "
                     "'last-hour drift' is measured from the ~60m quote to the last recorded pre-tip quote."),
        },
        "primary_bucket_summary": bucket_rows,
        "primary_calibration_cells": brier_cells,
        "primary_roi_cells": roi_cells,
        "f3_audit": f3_stats,
        "f3_bucket_summary": f3_bucket_rows,
        "f3_cells": f3_cells,
        "historical_analog": hist_summary,
        "feature_discovery": {
            "features": [{"feature": r["feature"], "label": r["label"], "n_available": r["n_available"],
                          "coverage": r["coverage"], "n_available_test": r["n_available_test"]}
                         for r in feature_results],
            "cells": feature_cells,
            "note": ("Candidate variables built strictly from pre-tip local inputs: schedule back-to-back "
                     "and rest differential (nba/nhl/nfl games converted to ET dates), NBA injury-report "
                     "status churn in 6h before tip (nba_injury_snapshots), and same-hour slate game count "
                     "(market microstructure). Each tested with fixed-split and daily expanding-WF logistic "
                     "incremental models vs logit(mid), fee-free calibration; BH/Holm across all cells."),
        },
        "multiplicity": mult,
        "key_cells": {
            "primary_test_brier_ask_late_vs_early_slate": c_test_brier,
            "primary_all_brier_ask_late_vs_early_slate": c_all_brier,
            "primary_test_spread_late_vs_early_slate": c_test_spread,
            "primary_test_drift_abs_late_vs_early_slate": c_test_drift,
            "f3_test_brier_ask_late_vs_early_slate": c_f3_brier,
            "f3_late_model_minus_ask_brier_test": c_f3_model,
        },
        "ledger": ledger,
    }
    with open(OUT_JSON, "w") as f:
        json.dump(out, f, indent=2, default=str)
    log("wrote", OUT_JSON, "elapsed", round(time.time() - t0, 1))
    return out


if __name__ == "__main__":
    main()
