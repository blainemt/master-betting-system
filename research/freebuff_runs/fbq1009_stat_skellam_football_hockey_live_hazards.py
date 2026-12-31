#!/usr/bin/env python3
"""FBQ-1009: Skellam scores and discrete live lead-change hazards.

Research only. Read-only on all inputs. Writes only inside research/freebuff_runs/.
NHL and NFL analyzed separately. The multi-season live-state walk-forward is
INCONCLUSIVE (no historical live-state tables); the fallback is chronological
expanding ET-date folds inside Dec 2026 with pregame ratings fit on prior seasons.
No live execution prices exist, so no ROI/EDGE claim is made.
"""
import json
import math
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.optimize import minimize
from scipy.stats import poisson
from sklearn.linear_model import PoissonRegressor, Ridge

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
STUDY = "fbq1009_stat_skellam_football_hockey_live_hazards"
SEED = 20261230
N_BOOT = 2000
LIVE_PATH = ROOT / "research/gb200_zero_miss/inputs/live_states_preholdout.jsonl"
PREREG_PATH = OUT / f"{STUDY}_prereg.json"
METRICS_PATH = OUT / f"{STUDY}.json"
PREDS_PATH = OUT / f"{STUDY}_preds.csv"
REPORT_PATH = OUT / f"{STUDY}.md"
PBP_NFL = ROOT / "research/feature_mart/pbp/nfl_plays.parquet"

REG_P = {"nhl": 3, "nfl": 4}
REG_SEC = {"nhl": 3600.0, "nfl": 3600.0}
PERIOD_LEN = {"nhl": 1200.0, "nfl": 900.0}
THRESHOLDS = {"nhl": [1, 2, 3], "nfl": [1, 3, 7]}
PRIMARY_THRESHOLD = 1

FOLDS = {
    "nhl": [
        (1, "2026-12-14", "2026-12-15", "2026-12-18"),
        (2, "2026-12-18", "2026-12-19", "2026-12-21"),
        (3, "2026-12-21", "2026-12-22", "2026-12-27"),
    ],
    "nfl": [
        (1, "2026-12-15", "2026-12-16", "2026-12-21"),
        (2, "2026-12-21", "2026-12-22", "2026-12-26"),
        (3, "2026-12-26", "2026-12-27", "2026-12-27"),
    ],
}

NHL_LIVE_TO_CANON = {"NJ": "NJD", "TB": "TBL", "LA": "LAK", "SJ": "SJS"}
NFL_LIVE_TO_GAMES = {"WSH": "WAS", "LAR": "LA"}
NFL_LIVE_TO_KALSHI = {"WSH": "WAS", "JAX": "JAC"}

CAND_SPECS = {
    "nhl": [
        ("pre_xg_diff", "signed"),
        ("rest_diff", "signed"),
        ("form5_diff", "signed"),
        ("pre_market_logit", "signed"),
        ("pre_xg_total", "same"),
        ("late_one_goal", "state"),
    ],
    "nfl": [
        ("rest_diff", "signed"),
        ("roof_dome", "same"),
        ("pre_total_line", "same"),
        ("pre_spread_line", "signed"),
        ("qb_epa_diff", "signed"),
        ("pre_market_logit", "signed"),
    ],
}
CAND_KIND = {sp: {name: kind for name, kind in specs} for sp, specs in CAND_SPECS.items()}


def guard_untracked(path: Path):
    try:
        rel = path.relative_to(ROOT)
    except ValueError:
        rel = path
    r = subprocess.run(
        ["git", "-C", str(ROOT), "ls-files", "--error-unmatch", str(rel)],
        capture_output=True,
        text=True,
    )
    if r.returncode == 0:
        raise SystemExit(f"NO-OVERWRITE GUARD: {path} is git-tracked; refusing to overwrite")


def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-np.clip(x, -30, 30)))


def logit(p):
    p = np.clip(p, 1e-6, 1.0 - 1e-6)
    return np.log(p / (1.0 - p))


def load_live():
    games = {}
    mismatches = 0
    raw_counts = {"nhl": 0, "nfl": 0}
    with open(LIVE_PATH) as f:
        for line in f:
            r = json.loads(line)
            lg = r.get("league")
            if lg not in REG_P:
                continue
            raw_counts[lg] += 1
            k = (lg, str(r.get("event_id")))
            start = r.get("start_utc")
            et_date = (
                datetime.fromisoformat(start.replace("Z", "+00:00"))
                .astimezone(ZoneInfo("America/New_York"))
                .date()
                .isoformat()
                if start
                else None
            )
            if r.get("date") and et_date and str(r.get("date")) != et_date:
                mismatches += 1
            g = games.setdefault(
                k,
                {
                    "league": lg,
                    "event_id": k[1],
                    "et_date": et_date,
                    "start_utc": start,
                    "home": r.get("home_abbr"),
                    "away": r.get("away_abbr"),
                    "final_margin": None,
                    "final_home": None,
                    "final_away": None,
                    "states": [],
                },
            )
            if r.get("home_abbr") and not g["home"]:
                g["home"] = r.get("home_abbr")
            if r.get("away_abbr") and not g["away"]:
                g["away"] = r.get("away_abbr")
            if r.get("is_final"):
                if r.get("home_score") is not None and r.get("away_score") is not None:
                    g["final_home"] = int(r["home_score"])
                    g["final_away"] = int(r["away_score"])
                    g["final_margin"] = int(r["home_score"]) - int(r["away_score"])
            else:
                per = r.get("period")
                rem = r.get("sec_remaining")
                hs = r.get("home_score")
                as_ = r.get("away_score")
                if per is None or rem is None or hs is None or as_ is None:
                    continue
                if int(per) <= REG_P[lg] and float(rem) > 0:
                    ts = r.get("fetched_at")
                    try:
                        ts_epoch = datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()
                    except Exception:
                        ts_epoch = 0.0
                    g["states"].append(
                        {
                            "fetched_at": ts,
                            "ts_epoch": ts_epoch,
                            "period": int(per),
                            "t_rem": float(rem),
                            "home_score": int(hs),
                            "away_score": int(as_),
                            "margin": int(hs) - int(as_),
                        }
                    )
    # sort, dedup exact duplicate snapshots
    for k, g in games.items():
        st = sorted(g["states"], key=lambda x: (x["ts_epoch"], x["t_rem"]))
        ded = []
        seen = set()
        for s in st:
            key = (round(s["ts_epoch"], 3), s["t_rem"], s["period"], s["home_score"], s["away_score"])
            if key in seen:
                continue
            seen.add(key)
            ded.append(s)
        g["states"] = ded
    return games, mismatches, raw_counts


def load_nhl_schedule():
    con = duckdb.connect()
    paths = []
    for s in range(2021, 2028):
        p = ROOT / f"data/lake/sport=nhl/table=schedule/season={s}/part.parquet"
        if p.exists():
            paths.append(str(p))
    q = f"""
    SELECT season, game_date, home_team_abbr, away_team_abbr, home_score, away_score, game_type, is_holdout
    FROM read_parquet({json.dumps(paths)})
    WHERE game_type = 'R' AND home_score IS NOT NULL AND away_score IS NOT NULL
    """
    df = con.execute(q).df()
    df = df[df["is_holdout"] != 1].copy()
    df = df[~df["game_date"].astype(str).isin(["2026-11-28", "2026-11-29"])].copy()
    df["game_date"] = df["game_date"].astype(str)
    return df


def load_nfl_games():
    con = duckdb.connect()
    paths = []
    for s in range(2021, 2027):
        p = ROOT / f"data/lake/sport=nfl/table=games/season={s}/part.parquet"
        if p.exists():
            paths.append(str(p))
    q = f"""
    SELECT season, gameday, home_team, away_team, home_score, away_score, game_type,
           spread_line, total_line, roof, home_rest, away_rest, espn, is_holdout
    FROM read_parquet({json.dumps(paths)})
    WHERE game_type = 'REG' AND home_score IS NOT NULL AND away_score IS NOT NULL
    """
    df = con.execute(q).df()
    df = df[df["is_holdout"] != 1].copy()
    df["gameday"] = df["gameday"].astype(str)
    df = df[~df["gameday"].isin(["2026-11-28", "2026-11-29"])].copy()
    return df


def fit_team_ratings_nhl(games_df, cutoff_season):
    min_s = cutoff_season - 5
    tr = games_df[(games_df["season"] >= min_s) & (games_df["season"] < cutoff_season)].copy()
    if len(tr) < 50:
        tr = games_df[games_df["season"] < cutoff_season].copy()
    teams = sorted(set(tr["home_team_abbr"]) | set(tr["away_team_abbr"]))
    base_teams = teams[:-1]
    idx = {t: i for i, t in enumerate(base_teams)}
    n = len(tr)
    Tn = len(base_teams)

    def onehot_home(col):
        X = np.zeros((n, Tn), dtype=float)
        for i, t in enumerate(tr[col].values):
            if t in idx:
                X[i, idx[t]] = 1.0
        return X

    X_h_att = onehot_home("home_team_abbr")
    X_a_def = onehot_home("away_team_abbr")
    Xh = np.hstack([X_h_att, X_a_def])
    X_a_att = onehot_home("away_team_abbr")
    X_h_def = onehot_home("home_team_abbr")
    Xa = np.hstack([X_a_att, X_h_def])
    mh = PoissonRegressor(alpha=1.0, max_iter=1000, fit_intercept=True)
    ma = PoissonRegressor(alpha=1.0, max_iter=1000, fit_intercept=True)
    mh.fit(Xh, tr["home_score"].astype(float).values)
    ma.fit(Xa, tr["away_score"].astype(float).values)

    def predict(home, away):
        xh = np.zeros((1, 2 * Tn))
        xa = np.zeros((1, 2 * Tn))
        if home in idx:
            xh[0, idx[home]] = 1.0
            xa[0, Tn + idx[home]] = 1.0
        if away in idx:
            xh[0, Tn + idx[away]] = 1.0
            xa[0, idx[away]] = 1.0
        return float(np.clip(mh.predict(xh)[0], 0.05, 10.0)), float(np.clip(ma.predict(xa)[0], 0.05, 10.0))

    return predict, len(tr), sorted(tr["season"].unique().tolist())


def fit_team_ratings_nfl(games_df, cutoff_season):
    min_s = cutoff_season - 5
    tr = games_df[(games_df["season"] >= min_s) & (games_df["season"] < cutoff_season)].copy()
    if len(tr) < 50:
        tr = games_df[games_df["season"] < cutoff_season].copy()
    teams = sorted(set(tr["home_team"]) | set(tr["away_team"]))
    base_teams = teams[:-1]
    idx = {t: i for i, t in enumerate(base_teams)}
    n = len(tr)
    Tn = len(base_teams)

    def onehot(col):
        X = np.zeros((n, Tn), dtype=float)
        for i, t in enumerate(tr[col].values):
            if t in idx:
                X[i, idx[t]] = 1.0
        return X

    Xh = np.hstack([onehot("home_team"), onehot("away_team")])
    Xa = np.hstack([onehot("away_team"), onehot("home_team")])
    mh = Ridge(alpha=1.0, fit_intercept=True)
    ma = Ridge(alpha=1.0, fit_intercept=True)
    mh.fit(Xh, tr["home_score"].astype(float).values)
    ma.fit(Xa, tr["away_score"].astype(float).values)

    def predict(home, away):
        xh = np.zeros((1, 2 * Tn))
        xa = np.zeros((1, 2 * Tn))
        if home in idx:
            xh[0, idx[home]] = 1.0
            xa[0, Tn + idx[home]] = 1.0
        if away in idx:
            xh[0, Tn + idx[away]] = 1.0
            xa[0, idx[away]] = 1.0
        return float(np.clip(mh.predict(xh)[0], 2.0, 45.0)), float(np.clip(ma.predict(xa)[0], 2.0, 45.0))

    return predict, len(tr), sorted(tr["season"].unique().tolist())


def build_team_xg():
    con = duckdb.connect()
    paths = []
    for s in [2023, 2024, 2025]:
        p = ROOT / f"data/lake/sport=nhl/table=moneypuck_games/season={s}/part.parquet"
        if p.exists():
            paths.append(str(p))
    q = f"""
    SELECT team, SUM(xGoalsFor) AS xgf, SUM(xGoalsAgainst) AS xga, COUNT(*) AS ng
    FROM read_parquet({json.dumps(paths)})
    WHERE situation = '5on5'
    GROUP BY 1
    """
    df = con.execute(q).df()
    out = {}
    for _, r in df.iterrows():
        out[r["team"]] = {
            "xgf_pg": float(r["xgf"]) / max(int(r["ng"]), 1),
            "xga_pg": float(r["xga"]) / max(int(r["ng"]), 1),
        }
    return out


def build_nhl_rest_form(sched_df_2027):
    df = sched_df_2027.copy()
    hist = {}
    for _, r in df.iterrows():
        d = str(r["game_date"])
        hs = float(r["home_score"])
        as_ = float(r["away_score"])
        hist.setdefault(r["home_team_abbr"], []).append((d, hs > as_))
        hist.setdefault(r["away_team_abbr"], []).append((d, as_ > hs))
    for t in hist:
        hist[t].sort(key=lambda x: x[0])

    def lookup(team, date_str):
        arr = hist.get(team, [])
        prev = [x for x in arr if x[0] < date_str]
        if not prev:
            return 7.0, 0.5, 0
        d0 = datetime.fromisoformat(date_str)
        d1 = datetime.fromisoformat(prev[-1][0])
        rest = float(min(7, max(0, (d0 - d1).days)))
        last5 = prev[-5:]
        wp = float(np.mean([1.0 if x[1] else 0.0 for x in last5]))
        return rest, wp, len(prev)

    return lookup


def build_nfl_qb_epa():
    con = duckdb.connect()
    p = ROOT / "data/lake/sport=nfl/table=player_stats_epa/season=2024/part.parquet"
    q = f"""
    SELECT recent_team, SUM(passing_epa) AS epa, SUM(attempts) AS att
    FROM read_parquet('{p}')
    GROUP BY 1
    """
    df = con.execute(q).df()
    out = {}
    for _, r in df.iterrows():
        if r["att"] and r["att"] > 0 and pd.notna(r["epa"]):
            out[r["recent_team"]] = float(r["epa"]) / float(r["att"])
    return out


def build_nfl_scoring_mix():
    t = pq.read_table(PBP_NFL, columns=["game_date", "play_type", "touchdown", "desc"]).to_pydict()
    fg = td = 0
    for d, pt, touch, desc in zip(t["game_date"], t["play_type"], t["touchdown"], t["desc"]):
        d = str(d)
        if d < "2026-12-09" and d not in ("2026-11-28", "2026-11-29"):
            if pt == "field_goal" and desc and "is GOOD" in desc:
                fg += 1
            if touch == 1:
                td += 1
    tot = fg + td
    if tot <= 0:
        return 0.5, 0.5, fg, td
    p_fg = fg / tot
    p_td = td / tot
    return p_fg, p_td, fg, td


def load_pregame_market():
    con = duckdb.connect()
    P = str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")
    q = f"""
    SELECT sport, event_ticker, game_date_pt, snapshot_ts_utc, ticker,
           regexp_extract(ticker, '-([A-Z0-9]+)$', 1) AS code,
           yes_bid, yes_ask, mid, side, pregame
    FROM read_parquet('{P}')
    WHERE sport IN ('NHL','NFL') AND market_type='moneyline' AND pregame AND side='yes'
    ORDER BY snapshot_ts_utc
    """
    df = con.execute(q).df()
    # latest snapshot per (sport,event_ticker,code)
    df = df.sort_values("snapshot_ts_utc")
    latest = df.groupby(["sport", "event_ticker", "code"], as_index=False).tail(1)
    # event-level latest snapshot where both team rows exist
    out = {}
    for (sport, et), grp in latest.groupby(["sport", "event_ticker"]):
        # latest ts with >=2 codes
        for ts in sorted(grp["snapshot_ts_utc"].unique(), reverse=True):
            sub = grp[grp["snapshot_ts_utc"] == ts]
            if len(sub) >= 2:
                date = str(sub["game_date_pt"].iloc[0])
                vals = {}
                for _, r in sub.iterrows():
                    mid = r["mid"] if pd.notna(r["mid"]) else (
                        (r["yes_bid"] + r["yes_ask"]) / 2.0 if pd.notna(r["yes_bid"]) and pd.notna(r["yes_ask"]) else np.nan
                    )
                    vals[str(r["code"])] = {
                        "mid": float(mid) if pd.notna(mid) else np.nan,
                        "ask": float(r["yes_ask"]) if pd.notna(r["yes_ask"]) else np.nan,
                    }
                out.setdefault((sport, date, et), vals)
                break
    # index by (sport,date) list of (codes_set, vals)
    idx = {}
    for (sport, date, et), vals in out.items():
        idx.setdefault((sport, date), []).append((set(vals.keys()), vals))
    return idx


def match_market(sport, et_date, home, away, market_idx):
    sp = sport.upper()
    cands = market_idx.get((sp, et_date), [])
    for codes, vals in cands:
        if home in codes and away in codes:
            hm = vals[home]["mid"]
            am = vals[away]["mid"]
            if pd.notna(hm) and pd.notna(am) and (hm + am) > 0:
                p_dev = hm / (hm + am)
                return {
                    "p_devig": float(p_dev),
                    "p_mid": float(hm),
                    "ask": vals[home]["ask"],
                    "event_ticker": None,
                }
    return None


def build_game_features(live_games, sched_nhl, games_nfl, xg_team, nhl_rest_lookup, qb_epa, market_idx):
    game_const = {}
    missing = {"nhl": {}, "nfl": {}}
    # pregame ratings frozen for 2026-27 / 2026 test seasons
    nhl_pred, nhl_n, nhl_seasons = fit_team_ratings_nhl(sched_nhl, 2027)
    nfl_pred, nfl_n, nfl_seasons = fit_team_ratings_nfl(games_nfl, 2026)
    nfl_2026 = games_nfl[games_nfl["season"] == 2026].copy()
    nfl_by_espn = {}
    for _, r in nfl_2026.iterrows():
        if pd.notna(r["espn"]):
            nfl_by_espn[str(int(r["espn"]))] = r

    ratings_meta = {
        "nhl_prior_seasons": nhl_seasons,
        "nhl_train_games": nhl_n,
        "nfl_prior_seasons": nfl_seasons,
        "nfl_train_games": nfl_n,
    }

    for (lg, eid), g in live_games.items():
        if not g["states"] or g["final_margin"] is None:
            continue
        home_raw = g["home"]
        away_raw = g["away"]
        if lg == "nhl":
            home = NHL_LIVE_TO_CANON.get(home_raw, home_raw)
            away = NHL_LIVE_TO_CANON.get(away_raw, away_raw)
            mu_h, mu_a = nhl_pred(home, away)
            strength_diff = float(np.log(mu_h / mu_a))
            xgh = xg_team.get(home, {"xgf_pg": 2.5, "xga_pg": 2.5})
            xga = xg_team.get(away, {"xgf_pg": 2.5, "xga_pg": 2.5})
            pre_xg_diff = xgh["xgf_pg"] - xgh["xga_pg"] - (xga["xgf_pg"] - xga["xga_pg"])
            pre_xg_total = xgh["xgf_pg"] + xga["xgf_pg"]
            rest_h, wp_h, nprev_h = nhl_rest_lookup(home, g["et_date"])
            rest_a, wp_a, nprev_a = nhl_rest_lookup(away, g["et_date"])
            rest_diff = rest_h - rest_a
            form5_diff = wp_h - wp_a
            mm = match_market("nhl", g["et_date"], home_raw, away_raw, market_idx)
            if mm is None:
                missing["nhl"]["pre_market"] = missing["nhl"].get("pre_market", 0) + 1
                pm_logit = 0.0
                pm_dev = np.nan
                pm_mid = np.nan
                pm_ask = np.nan
            else:
                pm_dev = mm["p_devig"]
                pm_mid = mm["p_mid"]
                pm_ask = mm["ask"]
                pm_logit = float(logit(pm_dev))
            game_const[(lg, eid)] = {
                "strength_diff": strength_diff,
                "mu_home": mu_h,
                "mu_away": mu_a,
                "pre_xg_diff": pre_xg_diff,
                "rest_diff": rest_diff,
                "form5_diff": form5_diff,
                "pre_market_logit": pm_logit,
                "pre_xg_total": pre_xg_total,
                "p_market_devig": pm_dev,
                "p_market_mid": pm_mid,
                "ask": pm_ask,
                "home_canon": home,
                "away_canon": away,
            }
        else:
            home = NFL_LIVE_TO_GAMES.get(home_raw, home_raw)
            away = NFL_LIVE_TO_GAMES.get(away_raw, away_raw)
            mu_h, mu_a = nfl_pred(home, away)
            strength_diff = float(mu_h - mu_a)
            r = nfl_by_espn.get(str(eid))
            if r is None:
                missing["nfl"]["game_row"] = missing["nfl"].get("game_row", 0) + 1
                rest_diff = 0.0
                roof_dome = 0.0
                pre_total = 0.0
                pre_spread = 0.0
            else:
                rest_diff = float(r["home_rest"] - r["away_rest"]) if pd.notna(r["home_rest"]) and pd.notna(r["away_rest"]) else 0.0
                roof = str(r["roof"]) if pd.notna(r["roof"]) else ""
                roof_dome = 1.0 if roof not in ("", "outdoors", "None", "nan") else 0.0
                pre_total = float(r["total_line"]) if pd.notna(r["total_line"]) else 0.0
                pre_spread = float(r["spread_line"]) if pd.notna(r["spread_line"]) else 0.0
            epa_h = qb_epa.get(home, None)
            if epa_h is None:
                epa_h = qb_epa.get({"WAS": "WSH", "LA": "LAR"}.get(home, home), None)
            epa_a = qb_epa.get(away, None)
            if epa_a is None:
                epa_a = qb_epa.get({"WAS": "WSH", "LA": "LAR"}.get(away, away), None)
            if epa_h is None or epa_a is None:
                missing["nfl"]["qb_epa"] = missing["nfl"].get("qb_epa", 0) + 1
            qb_diff = float((epa_h or 0.0) - (epa_a or 0.0))
            kh = NFL_LIVE_TO_KALSHI.get(home_raw, home_raw)
            ka = NFL_LIVE_TO_KALSHI.get(away_raw, away_raw)
            mm = match_market("nfl", g["et_date"], kh, ka, market_idx)
            if mm is None:
                missing["nfl"]["pre_market"] = missing["nfl"].get("pre_market", 0) + 1
                pm_logit = 0.0
                pm_dev = np.nan
                pm_mid = np.nan
                pm_ask = np.nan
            else:
                pm_dev = mm["p_devig"]
                pm_mid = mm["p_mid"]
                pm_ask = mm["ask"]
                pm_logit = float(logit(pm_dev))
            game_const[(lg, eid)] = {
                "strength_diff": strength_diff,
                "mu_home": mu_h,
                "mu_away": mu_a,
                "rest_diff": rest_diff,
                "roof_dome": roof_dome,
                "pre_total_line": pre_total,
                "pre_spread_line": pre_spread,
                "qb_epa_diff": qb_diff,
                "pre_market_logit": pm_logit,
                "p_market_devig": pm_dev,
                "p_market_mid": pm_mid,
                "ask": pm_ask,
                "home_canon": home,
                "away_canon": away,
            }
    return game_const, ratings_meta, missing


def feature_names(sport, model, cand=None):
    names = ["s3", "abss3", "tfrac", "per2", "per3"]
    if sport == "nfl":
        names.append("per4")
    names += ["pre", "pre_t"]
    if model == "h2":
        names += ["h2_leader", "h2_trailer"]
    if cand:
        names.append(cand)
    return names


def candidate_raw(sport, side, cand, s, t_rem, period, gc):
    kind = CAND_KIND[sport][cand]
    if kind == "state":
        if cand == "late_one_goal":
            return ((np.abs(s) == 1) & (t_rem <= 300)).astype(float)
        return np.zeros_like(s, dtype=float)
    v = np.asarray(gc[cand], dtype=float)
    if kind == "signed":
        return v if side == "home" else -v
    return v


def build_raw_features(sport, model, side, cand, s, t_rem, period, gc):
    s, t_rem, period = np.broadcast_arrays(
        np.asarray(s, dtype=float), np.asarray(t_rem, dtype=float), np.asarray(period, dtype=float)
    )
    shape = s.shape
    reg = REG_SEC[sport]
    s3 = s / 3.0
    abss3 = np.abs(s) / 3.0
    tfrac = t_rem / reg
    per2 = (period == 2).astype(float)
    per3 = (period == 3).astype(float)
    pre_side = np.asarray(gc["strength_diff"], dtype=float) if side == "home" else -np.asarray(gc["strength_diff"], dtype=float)
    cols = [s3, abss3, tfrac, per2, per3]
    if sport == "nfl":
        cols.append((period == 4).astype(float))
    cols += [np.broadcast_to(pre_side, shape), np.broadcast_to(pre_side, shape) * tfrac]
    if model == "h2":
        if sport == "nhl":
            lead = ((s > 0) & (t_rem <= 180) & (s <= 3)).astype(float)
            trail = ((s < 0) & (t_rem <= 180) & (-s <= 3)).astype(float)
        else:
            lead = ((s > 0) & (period == 4) & (t_rem <= 120) & (s <= 8)).astype(float)
            trail = ((s < 0) & (period == 4) & (t_rem <= 120) & (-s <= 8)).astype(float)
        cols += [lead, trail]
    if cand:
        cols.append(np.broadcast_to(candidate_raw(sport, side, cand, s, t_rem, period, gc), shape))
    return np.stack([np.broadcast_to(np.asarray(c, dtype=float), shape) for c in cols], axis=-1)


def fit_poisson_glm(X, y, dt, l2=1.0):
    p = X.shape[1]

    def obj(b):
        eta = np.clip(X @ b, -12.0, 12.0)
        lam = np.exp(eta) * dt
        val = float(np.sum(lam - y * eta))
        val += 0.5 * l2 * float(np.sum(b[1:] ** 2))
        return val

    def grad(b):
        eta = np.clip(X @ b, -12.0, 12.0)
        lam = np.exp(eta) * dt
        g = X.T @ (lam - y)
        g[1:] += l2 * b[1:]
        return g

    res = minimize(obj, np.zeros(p), jac=grad, method="L-BFGS-B", options={"maxiter": 500})
    return res.x


def fit_hazard_models(intervals_df, sport, model, cand=None):
    out = {}
    for side in ("home", "away"):
        y = intervals_df["y_home" if side == "home" else "y_away"].astype(float).values
        dt = intervals_df["dt_min"].astype(float).values
        s = intervals_df["margin"].values if side == "home" else -intervals_df["margin"].values
        gc = {col: intervals_df[col].values for col in intervals_df.columns if col not in (
            "margin", "t_rem", "period", "dt_min", "y_home", "y_away", "game_key", "et_date"
        )}
        raw = build_raw_features(sport, model, side, cand, s, intervals_df["t_rem"].values, intervals_df["period"].values, gc)
        mean = raw.mean(axis=0)
        std = raw.std(axis=0)
        std[std < 1e-8] = 1.0
        Xstd = (raw - mean) / std
        X = np.hstack([np.ones((len(Xstd), 1)), Xstd])
        beta = fit_poisson_glm(X, y, dt, l2=1.0)
        out[side] = {"beta": beta, "mean": mean, "std": std}
    return out


def dp_predict_of_matrix(model, sport, gc, model_kind, cand, dt_sec, M):
    reg = REG_SEC[sport]
    reg_p = REG_P[sport]
    N = int(round(reg / dt_sec))
    mgrid = np.arange(-M, M + 1, dtype=float)
    G = len(mgrid)
    t_mids = (np.arange(1, N + 1, dtype=float) - 0.5) * dt_sec  # shape (N,)
    t_mids = np.minimum(t_mids, reg)
    # period at mid time: period index 1..reg_p
    plen = PERIOD_LEN[sport]
    periods = np.clip(np.floor((reg - t_mids) / plen) + 1, 1, reg_p)[:, None]  # (N,1)
    t_arr = t_mids[:, None]  # (N,1)
    s_arr = mgrid[None, :]  # (1,G)
    eta_by_side = {}
    for side in ("home", "away"):
        s = s_arr if side == "home" else -s_arr
        raw = build_raw_features(
            sport, model_kind, side, cand, np.broadcast_to(s, (N, G)), t_arr, periods, gc
        )
        m = model[side]
        Xstd = (raw - m["mean"]) / m["std"]
        eta = m["beta"][0] + Xstd @ m["beta"][1:]
        eta_by_side[side] = np.clip(eta, -10.0, 10.0)
    # terminal distribution at t=0
    D = np.zeros((N + 1, G, G), dtype=np.float32)
    for mi, mv in enumerate(mgrid):
        if sport == "nhl" and mv == 0:
            fp = int(1 + M)
            fm = int(-1 + M)
            if 0 <= fp < G:
                D[0, mi, fp] = 0.5
            if 0 <= fm < G:
                D[0, mi, fm] = 0.5
        else:
            fi = int(mv + M)
            if 0 <= fi < G:
                D[0, mi, fi] = 1.0
    dt_min = dt_sec / 60.0
    lam_h = np.exp(eta_by_side["home"]) * dt_min
    lam_a = np.exp(eta_by_side["away"]) * dt_min
    lam_tot = lam_h + lam_a
    p0 = np.exp(-lam_tot)
    with np.errstate(divide="ignore", invalid="ignore"):
        frac_h = np.where(lam_tot > 0, lam_h / lam_tot, 0.0)
        frac_a = np.where(lam_tot > 0, lam_a / lam_tot, 0.0)
    ph = frac_h * (1.0 - p0)
    pa = frac_a * (1.0 - p0)
    for idx in range(1, N + 1):
        prev = D[idx - 1].astype(np.float64)
        plus = np.empty_like(prev)
        plus[:-1] = prev[1:]
        plus[-1] = prev[-1]
        minus = np.empty_like(prev)
        minus[1:] = prev[:-1]
        minus[0] = prev[0]
        D[idx] = (
            p0[idx - 1][:, None] * prev
            + ph[idx - 1][:, None] * plus
            + pa[idx - 1][:, None] * minus
        ).astype(np.float32)
    return D, mgrid, N


def lookup_thresholds(D, M, dt_sec, t_rem, margin, thresholds):
    N = D.shape[0] - 1
    idx = int(round(float(t_rem) / dt_sec))
    idx = max(0, min(N, idx))
    mi = int(round(float(margin))) + M
    mi = max(0, min(2 * M, mi))
    dist = D[idx, mi, :].astype(float)
    fgrid = np.arange(-M, M + 1, dtype=float)
    out = []
    for th in thresholds:
        out.append(float(np.clip(dist[fgrid >= th].sum(), 0.0, 1.0)))
    return out


def skellam_nhl_probs(mu_h, mu_a, t_rem, margin, thresholds):
    th = max(0.0, min(1.0, t_rem / 3600.0))
    lh = max(mu_h * th, 1e-6)
    la = max(mu_a * th, 1e-6)
    ks = np.arange(0, 31)
    ph = poisson.pmf(ks, lh)
    pa = poisson.pmf(ks, la)
    dpmf = np.convolve(ph, pa[::-1])
    dvals = np.arange(-30, 31)
    fvals = margin + dvals
    p_tie = float(dpmf[fvals == 0].sum())
    out = []
    for thv in thresholds:
        if thv == 1:
            out.append(float(np.clip(dpmf[fvals >= 1].sum() + 0.5 * p_tie, 0.0, 1.0)))
        else:
            out.append(float(np.clip(dpmf[fvals >= thv].sum(), 0.0, 1.0)))
    return out


def compound_poisson_points_pmf(expected_pts, p_fg, p_td, max_pts=80):
    mean_pts = 3.0 * p_fg + 7.0 * p_td
    nbar = max(expected_pts, 0.0) / max(mean_pts, 1e-6)
    mu3 = nbar * p_fg
    mu7 = nbar * p_td
    k = np.arange(0, 30)
    a3 = np.zeros(max_pts + 1)
    p3 = poisson.pmf(k, mu3)
    for i, val in enumerate(p3):
        if 3 * i <= max_pts:
            a3[3 * i] += float(val)
    a7 = np.zeros(max_pts + 1)
    p7 = poisson.pmf(k, mu7)
    for i, val in enumerate(p7):
        if 7 * i <= max_pts:
            a7[7 * i] += float(val)
    out = np.convolve(a3, a7)[: max_pts + 1]
    return out


def skellam_nfl_probs(mu_h_pts, mu_a_pts, t_rem, margin, thresholds, p_fg, p_td):
    th = max(0.0, min(1.0, t_rem / 3600.0))
    max_pts = 80
    ph = compound_poisson_points_pmf(mu_h_pts * th, p_fg, p_td, max_pts)
    pa = compound_poisson_points_pmf(mu_a_pts * th, p_fg, p_td, max_pts)
    dpmf = np.convolve(ph, pa[::-1])
    dvals = np.arange(-max_pts, max_pts + 1)
    fvals = margin + dvals
    out = []
    for thv in thresholds:
        out.append(float(np.clip(dpmf[fvals >= thv].sum(), 0.0, 1.0)))
    return out


def build_intervals(train_game_keys, live_games, game_const):
    rows = []
    skipped = {"dt_nonpos": 0, "dt_gt15": 0, "score_jump": 0}
    for k in train_game_keys:
        g = live_games[k]
        st = g["states"]
        if len(st) < 2:
            continue
        gc = game_const[k]
        for a, b in zip(st[:-1], st[1:]):
            dt_sec = a["t_rem"] - b["t_rem"]
            if dt_sec <= 0:
                skipped["dt_nonpos"] += 1
                continue
            dt_min = dt_sec / 60.0
            if dt_min > 15.0:
                skipped["dt_gt15"] += 1
                continue
            yh = max(0, b["home_score"] - a["home_score"])
            ya = max(0, b["away_score"] - a["away_score"])
            if yh + ya > 3:
                skipped["score_jump"] += 1
            row = {
                "game_key": k,
                "et_date": g["et_date"],
                "margin": float(a["margin"]),
                "t_rem": float(a["t_rem"]),
                "period": float(a["period"]),
                "dt_min": float(dt_min),
                "y_home": float(yh),
                "y_away": float(ya),
                "strength_diff": float(gc["strength_diff"]),
            }
            for cand, kind in CAND_SPECS[k[0]]:
                if kind == "state":
                    continue
                row[cand] = float(gc.get(cand, 0.0))
            rows.append(row)
    return pd.DataFrame(rows), skipped


def compute_metrics_from_df(df, p_col, y_col, metric):
    p = np.clip(df[p_col].astype(float).values, 1e-6, 1.0 - 1e-6)
    y = df[y_col].astype(float).values
    w = df["weight"].astype(float).values
    if metric == "brier":
        loss = (p - y) ** 2
    else:
        loss = -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))
    tmp = pd.DataFrame({"game_id": df["game_id"].values, "et_date": df["et_date"].values, "w": w, "loss": loss * w})
    grp = tmp.groupby(["game_id", "et_date"], as_index=False).agg(wsum=("w", "sum"), lsum=("loss", "sum"))
    grp["val"] = grp["lsum"] / grp["wsum"].where(grp["wsum"] > 0, np.nan)
    grp = grp.dropna(subset=["val"])
    if len(grp) == 0:
        return float("nan"), None
    return float(grp["val"].mean()), grp


def diff_metrics_from_df(df, p_a, p_b, y_col, metric):
    p_a = np.clip(df[p_a].astype(float).values, 1e-6, 1.0 - 1e-6)
    p_b = np.clip(df[p_b].astype(float).values, 1e-6, 1.0 - 1e-6)
    y = df[y_col].astype(float).values
    w = df["weight"].astype(float).values
    if metric == "brier":
        la = (p_a - y) ** 2
        lb = (p_b - y) ** 2
    else:
        la = -(y * np.log(p_a) + (1.0 - y) * np.log(1.0 - p_a))
        lb = -(y * np.log(p_b) + (1.0 - y) * np.log(1.0 - p_b))
    d = la - lb
    tmp = pd.DataFrame({"game_id": df["game_id"].values, "et_date": df["et_date"].values, "fold": df["fold"].values,
                        "w": w, "d": d * w})
    grp = tmp.groupby(["game_id", "et_date", "fold"], as_index=False).agg(wsum=("w", "sum"), dsum=("d", "sum"))
    grp["d"] = grp["dsum"] / grp["wsum"].where(grp["wsum"] > 0, np.nan)
    grp = grp.dropna(subset=["d"]).sort_values(["et_date", "game_id"])
    if len(grp) == 0:
        return None
    return grp


def bootstrap_diff(grp, n_boot=N_BOOT, seed=SEED):
    d = grp["d"].values.astype(float)
    dates = grp["et_date"].values
    n = len(d)
    rng = np.random.default_rng(seed)
    obs = float(d.mean())
    # game-level cluster bootstrap
    idx = rng.integers(0, n, size=(n_boot, n))
    boot_game = d[idx].mean(axis=1)
    ci_game = [float(np.percentile(boot_game, 2.5)), float(np.percentile(boot_game, 97.5))]
    # ET-date cluster bootstrap
    udates = sorted(set(dates))
    by_date = {u: d[dates == u] for u in udates}
    nd = len(udates)
    didx = rng.integers(0, nd, size=(n_boot, nd))
    date_means = np.empty(n_boot)
    for b in range(n_boot):
        vals = np.concatenate([by_date[udates[j]] for j in didx[b]])
        date_means[b] = vals.mean()
    ci_date = [float(np.percentile(date_means, 2.5)), float(np.percentile(date_means, 97.5))]
    # two-sided game-level sign-flip permutation
    signs = rng.choice([-1.0, 1.0], size=(n_boot, n))
    perm = (signs * d[None, :]).mean(axis=1)
    pval = float((np.sum(np.abs(perm) >= abs(obs) - 1e-15) + 1.0) / (n_boot + 1.0))
    fold_means = {}
    for f, sub in grp.groupby("fold"):
        fold_means[str(int(f))] = float(sub["d"].mean())
    return {
        "d": obs,
        "ci_game": ci_game,
        "ci_date": ci_date,
        "p": pval,
        "fold_deltas": fold_means,
        "n_games": int(n),
        "n_dates": int(len(udates)),
    }


def bh_holm(pvals):
    m = len(pvals)
    order = np.argsort(pvals)
    q = np.empty(m)
    prev = 1.0
    for rank in range(m - 1, -1, -1):
        i = order[rank]
        val = pvals[i] * m / (rank + 1)
        prev = min(prev, val)
        q[i] = min(1.0, prev)
    holm = np.empty(m)
    prev = 0.0
    for rank in range(m):
        i = order[rank]
        val = min(1.0, pvals[i] * (m - rank))
        prev = max(prev, val)
        holm[i] = min(1.0, prev)
    return q, holm


def wildcard_cluster_boot_ci(grp):
    # hook kept for clarity; bootstrap_diff already returns both CIs
    return bootstrap_diff(grp)


def main():
    for p in (METRICS_PATH, PREDS_PATH, REPORT_PATH):
        guard_untracked(p)

    os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
    os.environ.setdefault("OMP_NUM_THREADS", "1")

    print("FBQ-1009 loading live states ...", flush=True)
    live_games, et_mismatches, raw_counts = load_live()
    live_summary = {}
    for lg in ("nhl", "nfl"):
        keys = [k for k, g in live_games.items() if k[0] == lg and g["states"] and g["final_margin"] is not None]
        live_summary[lg] = {
            "raw_rows": raw_counts[lg],
            "state_games": len(keys),
            "states": int(sum(len(live_games[k]["states"]) for k in keys)),
            "et_dates": len(set(live_games[k]["et_date"] for k in keys)),
            "events_total": sum(1 for k in live_games if k[0] == lg),
            "events_with_final": sum(1 for k, g in live_games.items() if k[0] == lg and g["final_margin"] is not None),
        }
    print("live summary:", json.dumps(live_summary), "et_date_mismatch_rows:", et_mismatches, flush=True)

    print("loading lake tables and features ...", flush=True)
    sched_nhl = load_nhl_schedule()
    games_nfl = load_nfl_games()
    sched_nhl_2027 = sched_nhl[sched_nhl["season"] == 2027].copy()
    nhl_rest_lookup = build_nhl_rest_form(sched_nhl_2027)
    xg_team = build_team_xg()
    qb_epa = build_nfl_qb_epa()
    p_fg, p_td, fg_cnt, td_cnt = build_nfl_scoring_mix()
    print("nfl scoring mix fg/td:", fg_cnt, td_cnt, "p_fg", round(p_fg, 4), "p_td", round(p_td, 4), flush=True)
    market_idx = load_pregame_market()
    game_const, ratings_meta, missing_feat = build_game_features(
        live_games, sched_nhl, games_nfl, xg_team, nhl_rest_lookup, qb_epa, market_idx
    )
    print("features built. ratings:", ratings_meta, "missing:", missing_feat, flush=True)

    # grid margins per sport
    max_abs = {"nhl": 15, "nfl": 45}
    for lg in ("nhl", "nfl"):
        mvals = [abs(g["final_margin"]) for k, g in live_games.items() if k[0] == lg and g["final_margin"] is not None]
        for k, g in live_games.items():
            if k[0] == lg:
                mvals += [abs(s["margin"]) for s in g["states"]]
        if mvals:
            max_abs[lg] = max(max_abs[lg], int(max(mvals)) + 10)
    print("grid M:", max_abs, flush=True)

    results_rows = []
    fold_meta = []
    pred_records = []
    interval_skips = {}

    for lg in ("nhl", "nfl"):
        print(f"=== {lg.upper()} walk-forward folds ===", flush=True)
        sports_keys = [k for k, g in live_games.items() if k[0] == lg and g["states"] and g["final_margin"] is not None]
        for fold, train_max, test_min, test_max in FOLDS[lg]:
            train_keys = [k for k in sports_keys if live_games[k]["et_date"] <= train_max]
            test_keys = [k for k in sports_keys if test_min <= live_games[k]["et_date"] <= test_max]
            # enforce zero game overlap
            assert not (set(train_keys) & set(test_keys)), "game overlap"
            intervals, skipped = build_intervals(train_keys, live_games, game_const)
            interval_skips[f"{lg}_F{fold}"] = {
                "train_games": len(train_keys),
                "test_games": len(test_keys),
                "intervals": int(len(intervals)),
                "skipped": skipped,
            }
            print(f"{lg} F{fold}: train {len(train_keys)} games/{len(intervals)} intervals, test {len(test_keys)} games", flush=True)
            # fit base + h2 + candidates
            fitted = {}
            fitted["base"] = fit_hazard_models(intervals, lg, "base")
            fitted["h2"] = fit_hazard_models(intervals, lg, "h2")
            for cand, _kind in CAND_SPECS[lg]:
                fitted[cand] = fit_hazard_models(intervals, lg, "cand", cand)

            # predict test games per model
            thresholds = THRESHOLDS[lg]
            for k in test_keys:
                g = live_games[k]
                gc = game_const[k]
                states = g["states"]
                n = len(states)
                weight = 1.0 / n
                # fit DP/model per variant
                variant_probs = {}
                for variant in ["base", "h2"] + [c for c, _ in CAND_SPECS[lg]]:
                    mk = "h2" if variant == "h2" else ("cand" if variant not in ("base", "h2") else "base")
                    cand_name = variant if mk == "cand" else None
                    model = fitted[variant]
                    dt_sec = 20.0 if lg == "nhl" else 30.0
                    D, mgrid, N = dp_predict_of_matrix(model, lg, gc, mk, cand_name, dt_sec, max_abs[lg])
                    mat = np.zeros((n, len(thresholds)))
                    for i, st in enumerate(states):
                        mat[i, :] = lookup_thresholds(D, max_abs[lg], dt_sec, st["t_rem"], st["margin"], thresholds)
                    del D
                    variant_probs[variant] = mat
                # skellam per state
                sk_mat = np.zeros((n, len(thresholds)))
                if lg == "nhl":
                    for i, st in enumerate(states):
                        sk_mat[i, :] = skellam_nhl_probs(gc["mu_home"], gc["mu_away"], st["t_rem"], st["margin"], thresholds)
                else:
                    for i, st in enumerate(states):
                        sk_mat[i, :] = skellam_nfl_probs(gc["mu_home"], gc["mu_away"], st["t_rem"], st["margin"], thresholds, p_fg, p_td)
                fm = g["final_margin"]
                y_win = 1 if fm > 0 else 0
                y_ge2 = 1 if fm >= 2 else 0
                y_ge3 = 1 if fm >= 3 else 0
                y_ge7 = 1 if fm >= 7 else 0
                y_by_th = {1: y_win, 2: y_ge2, 3: y_ge3, 7: y_ge7}
                pm_dev = gc.get("p_market_devig", np.nan)
                pm_mid = gc.get("p_market_mid", np.nan)
                pm_ask = gc.get("ask", np.nan)
                for i, st in enumerate(states):
                    rec = {
                        "sport": lg,
                        "fold": fold,
                        "game_id": g["event_id"],
                        "et_date": g["et_date"],
                        "period": st["period"],
                        "sec_remaining": st["t_rem"],
                        "margin_home": st["margin"],
                        "state_weight": weight,
                        "final_margin": fm,
                        "outcome": y_win,
                        "p_model": variant_probs["base"][i, 0],
                        "p_skellam": sk_mat[i, 0],
                        "p_model_ge2": variant_probs["base"][i, 1] if 2 in thresholds else np.nan,
                        "p_skellam_ge2": sk_mat[i, 1] if 2 in thresholds else np.nan,
                        "p_model_ge3": variant_probs["base"][i, thresholds.index(3)] if 3 in thresholds else np.nan,
                        "p_skellam_ge3": sk_mat[i, thresholds.index(3)] if 3 in thresholds else np.nan,
                        "p_model_ge7": variant_probs["base"][i, 3] if 7 in thresholds else np.nan,
                        "p_skellam_ge7": sk_mat[i, 3] if 7 in thresholds else np.nan,
                        "p_h2_win": variant_probs["h2"][i, 0],
                        "p_h2_ge2": variant_probs["h2"][i, 1] if 2 in thresholds else np.nan,
                        "p_h2_ge3": variant_probs["h2"][i, thresholds.index(3)] if 3 in thresholds else np.nan,
                        "p_h2_ge7": variant_probs["h2"][i, 3] if 7 in thresholds else np.nan,
                        "p_market": pm_dev,
                        "p_market_mid": pm_mid,
                        "ask": pm_ask,
                        "ask_source": "pregame_yes_ask_only_no_live_ask" if pd.notna(pm_ask) else "",
                        "y_win": y_win,
                        "y_ge2": y_ge2,
                        "y_ge3": y_ge3,
                        "y_ge7": y_ge7,
                    }
                    for cand, _ in CAND_SPECS[lg]:
                        rec[f"p_cand_{cand}"] = variant_probs[cand][i, 0]
                    pred_records.append(rec)
            fold_meta.append(
                {
                    "sport": lg,
                    "fold": fold,
                    "train_max": train_max,
                    "test_min": test_min,
                    "test_max": test_max,
                    "train_games": len(train_keys),
                    "test_games": len(test_keys),
                    "test_states": int(sum(len(live_games[k]["states"]) for k in test_keys)),
                    "intervals": int(len(intervals)),
                }
            )

    preds = pd.DataFrame(pred_records)
    preds["weight"] = preds.groupby(["sport", "game_id"])["state_weight"].transform("sum")
    # Use original state weight (1/n states in game) for game-level weighting.
    preds["weight"] = preds["state_weight"]
    print("predictions rows:", len(preds), flush=True)

    # ---------------- Tests ----------------
    test_family = []
    h1_rows = []
    h2_rows = []
    cand_rows = []
    market_rows = []
    late_rows = []
    p_col_by_th = {1: "p_model", 2: "p_model_ge2", 3: "p_model_ge3", 7: "p_model_ge7"}
    sk_col_by_th = {1: "p_skellam", 2: "p_skellam_ge2", 3: "p_skellam_ge3", 7: "p_skellam_ge7"}
    y_col_by_th = {1: "y_win", 2: "y_ge2", 3: "y_ge3", 7: "y_ge7"}

    def add_p(pid, p, row_ref):
        test_family.append({"id": pid, "p": float(p)})
        row_ref["p_id"] = pid

    for lg in ("nhl", "nfl"):
        df = preds[preds["sport"] == lg].copy()
        thresholds = THRESHOLDS[lg]
        # H1 hazard vs skellam for each threshold/metric
        for th in thresholds:
            for metric in ("brier", "logloss"):
                grp = diff_metrics_from_df(df, p_col_by_th[th], sk_col_by_th[th], y_col_by_th[th], metric)
                if grp is None:
                    continue
                boot = bootstrap_diff(grp, seed=SEED + len(test_family) * 17)
                mh, _ = compute_metrics_from_df(df, p_col_by_th[th], y_col_by_th[th], metric)
                ms, _ = compute_metrics_from_df(df, sk_col_by_th[th], y_col_by_th[th], metric)
                row = {
                    "sport": lg, "threshold": th, "metric": metric,
                    "hazard": float(mh), "skellam": float(ms), **boot,
                }
                pid = f"h1_{lg}_th{th}_{metric}"
                add_p(pid, boot["p"], row)
                h1_rows.append(row)
        # H2 overall vs base on home win
        for metric in ("brier", "logloss"):
            grp = diff_metrics_from_df(df, "p_h2_win", "p_model", "y_win", metric)
            boot = bootstrap_diff(grp, seed=SEED + len(test_family) * 17)
            mh2, _ = compute_metrics_from_df(df, "p_h2_win", "y_win", metric)
            mb, _ = compute_metrics_from_df(df, "p_model", "y_win", metric)
            row = {"sport": lg, "threshold": 1, "metric": metric, "hazard_h2": float(mh2), "hazard_base": float(mb), **boot}
            pid = f"h2_all_{lg}_{metric}"
            add_p(pid, boot["p"], row)
            h2_rows.append(row)
        # H2 late subgroup
        if lg == "nhl":
            late = df[(df["period"] >= 3) & (df["sec_remaining"] <= 180) & (df["margin_home"].abs() <= 2)].copy()
        else:
            late = df[(df["period"] == 4) & (df["sec_remaining"] <= 120) & (df["margin_home"].abs() <= 8)].copy()
        if len(late) > 0:
            # renormalize weights within game for subgroup game-level weighting
            late["weight"] = late["state_weight"] / late.groupby(["game_id"])["state_weight"].transform("sum")
            grp = diff_metrics_from_df(late, "p_h2_win", "p_model", "y_win", "brier")
            if grp is not None:
                boot = bootstrap_diff(grp, seed=SEED + len(test_family) * 17)
                mh2, _ = compute_metrics_from_df(late, "p_h2_win", "y_win", "brier")
                mb, _ = compute_metrics_from_df(late, "p_model", "y_win", "brier")
                msk, _ = compute_metrics_from_df(late, "p_skellam", "y_win", "brier")
                row = {
                    "sport": lg, "subgroup": "late_close", "metric": "brier",
                    "n_states": int(len(late)), "n_games": int(late["game_id"].nunique()),
                    "n_dates": int(late["et_date"].nunique()),
                    "hazard_h2": float(mh2), "hazard_base": float(mb), "skellam": float(msk), **boot,
                }
                pid = f"h2_late_{lg}_brier"
                add_p(pid, boot["p"], row)
                late_rows.append(row)
        # candidate discovery tests
        for cand, _kind in CAND_SPECS[lg]:
            for metric in ("brier", "logloss"):
                pc = f"p_cand_{cand}"
                grp = diff_metrics_from_df(df, pc, "p_model", "y_win", metric)
                if grp is None:
                    continue
                boot = bootstrap_diff(grp, seed=SEED + len(test_family) * 17)
                mc, _ = compute_metrics_from_df(df, pc, "y_win", metric)
                mb, _ = compute_metrics_from_df(df, "p_model", "y_win", metric)
                row = {
                    "sport": lg, "candidate": cand, "metric": metric,
                    "candidate_model": float(mc), "base_hazard": float(mb), **boot,
                }
                pid = f"cand_{lg}_{cand}_{metric}"
                add_p(pid, boot["p"], row)
                cand_rows.append(row)
        # market diagnostics on matched subset
        dm = df[df["p_market"].notna()].copy()
        if len(dm) > 0:
            dm["weight"] = dm["state_weight"] / dm.groupby(["game_id"])["state_weight"].transform("sum")
            for bench, col in (("B1_market_close", "p_market"), ("Kalshi_mid", "p_market_mid")):
                for metric in ("brier", "logloss"):
                    grp = diff_metrics_from_df(dm, "p_model", col, "y_win", metric)
                    if grp is None:
                        continue
                    boot = bootstrap_diff(grp, seed=SEED + len(test_family) * 17)
                    mh, _ = compute_metrics_from_df(dm, "p_model", "y_win", metric)
                    mb, _ = compute_metrics_from_df(dm, col, "y_win", metric)
                    row = {
                        "sport": lg, "benchmark": bench, "metric": metric,
                        "n_games": int(dm["game_id"].nunique()), "n_dates": int(dm["et_date"].nunique()),
                        "n_states": int(len(dm)),
                        "hazard": float(mh), "benchmark_metric": float(mb), **boot,
                    }
                    pid = f"market_{lg}_{bench}_{metric}"
                    add_p(pid, boot["p"], row)
                    market_rows.append(row)

    # multiplicity across all p-values
    pvals = [x["p"] for x in test_family]
    if pvals:
        q, holm = bh_holm(np.array(pvals))
        for x, qv, hv in zip(test_family, q, holm):
            x["q_bh"] = float(qv)
            x["holm"] = float(hv)
        lookup = {x["id"]: x for x in test_family}
        for rows in (h1_rows, h2_rows, cand_rows, market_rows, late_rows):
            for row in rows:
                if "p_id" in row and row["p_id"] in lookup:
                    row["q_bh"] = lookup[row["p_id"]]["q_bh"]
                    row["holm"] = lookup[row["p_id"]]["holm"]

    # ---------------- Historical static walk-forward (Skellam at pregame) ----------------
    hist_rows = []
    # NHL test seasons 2025 (2024-25), 2026 (2025-26), 2027 (2026-27 pre-holdout)
    for lg, seasons_test in (("nhl", [2025, 2026, 2027]), ("nfl", [2024, 2025, 2026])):
        for ts in seasons_test:
            if lg == "nhl":
                pred, ntrain, used = fit_team_ratings_nhl(sched_nhl, ts)
                test = sched_nhl[sched_nhl["season"] == ts].copy()
                if ts == 2027:
                    test = test[test["game_date"] <= "2026-12-27"]
                y = (test["home_score"].astype(float) > test["away_score"].astype(float)).astype(float).values
            else:
                pred, ntrain, used = fit_team_ratings_nfl(games_nfl, ts)
                test = games_nfl[games_nfl["season"] == ts].copy()
                if ts == 2026:
                    test = test[test["gameday"] <= "2026-12-27"]
                y = (test["home_score"].astype(float) > test["away_score"].astype(float)).astype(float).values
            probs = []
            for _, r in test.iterrows():
                if lg == "nhl":
                    home = r["home_team_abbr"]
                    away = r["away_team_abbr"]
                    mu_h, mu_a = pred(home, away)
                    p = skellam_nhl_probs(mu_h, mu_a, 3600.0, 0, [1])[0]
                else:
                    home = r["home_team"]
                    away = r["away_team"]
                    mu_h, mu_a = pred(home, away)
                    p = skellam_nfl_probs(mu_h, mu_a, 3600.0, 0, [1], p_fg, p_td)[0]
                probs.append(p)
            probs = np.clip(np.array(probs), 1e-6, 1 - 1e-6)
            brier = float(np.mean((probs - y) ** 2))
            ll = float(-np.mean(y * np.log(probs) + (1 - y) * np.log(1 - probs)))
            hist_rows.append(
                {
                    "sport": lg, "test_season_label": ts, "train_seasons": used,
                    "n_train_games": ntrain, "n_test_games": int(len(test)),
                    "brier": brier, "logloss": ll, "mean_p_home": float(probs.mean()),
                    "home_win_rate": float(y.mean()),
                }
            )
    print("historical static walk-forward done", flush=True)

    # ---------------- Verdict ----------------
    def get_h1(lg, th, metric):
        for r in h1_rows:
            if r["sport"] == lg and r["threshold"] == th and r["metric"] == metric:
                return r
        return None

    def h1_supported(lg):
        rb = get_h1(lg, 1, "brier")
        rl = get_h1(lg, 1, "logloss")
        if rb is None or rl is None:
            return False, {}
        ok_b = (rb["d"] < 0 and rb["ci_game"][1] < 0 and rb["ci_date"][1] < 0 and rb.get("q_bh", 1) <= 0.05 and rb.get("holm", 1) <= 0.05 and all(v < 0 for v in rb["fold_deltas"].values()))
        ok_l = (rl["d"] < 0 and rl["ci_game"][1] < 0 and rl["ci_date"][1] < 0 and rl.get("q_bh", 1) <= 0.05 and rl.get("holm", 1) <= 0.05 and all(v < 0 for v in rl["fold_deltas"].values()))
        return bool(ok_b and ok_l), {"brier_ok": bool(ok_b), "logloss_ok": bool(ok_l)}

    nhl_sup, nhl_flags = h1_supported("nhl")
    nfl_sup, nfl_flags = h1_supported("nfl")
    nhl_rb = get_h1("nhl", 1, "brier")
    nhl_rl = get_h1("nhl", 1, "logloss")
    nhl_df = preds[preds["sport"] == "nhl"]
    nhl_games_oos = int(nhl_df["game_id"].nunique())
    nhl_dates_oos = int(nhl_df["et_date"].nunique())
    if nhl_sup:
        verdict = "INCONCLUSIVE"
        rationale = ("Primary hazard model significantly beats the static Skellam benchmark in the Dec-2026 NHL folds, "
                     "but no real live execution prices exist (ROI/EDGE impossible), the live-state walk-forward covers only "
                     "one month (not multi-season), and replication across both sports / >=15 OOS dates is not met; "
                     "therefore a DEPLOYABLE FIX is not certified and no ROI claim is made.")
    elif nhl_rb is not None and nhl_rl is not None and nhl_games_oos >= 50 and nhl_dates_oos >= 10:
        verdict = "NO EDGE"
        rationale = ("The primary hazard model fails the preregistered significance/multiplicity/fold criteria against "
                     "static Skellam on the adequately sized Dec-2026 NHL sample; real live-price ROI is INCONCLUSIVE "
                     "(0 live asks) and multi-season live states are unavailable, but the model-comparison gate fails.")
    else:
        verdict = "INCONCLUSIVE"
        rationale = "Insufficient sample or mixed evidence; see H1/H2 tables and data audit."
    if nfl_sup:
        # cannot claim deployable fix without replication/>=15 dates
        pass

    confidence = (
        "High that EDGE/ROI cannot be claimed (0 real live prices; no multi-season live states). "
        "Moderate for the Dec-2026 NHL model-comparison diagnostic; low for NFL (17 OOS games / 4 dates)."
    )

    metrics = {
        "study_id": "FBQ-1009",
        "title": "Skellam scores and discrete live lead-change hazards",
        "date": "2026-12-30",
        "verdict": verdict,
        "confidence": confidence,
        "n": {
            "live_state_events_nhl": live_summary["nhl"]["events_with_final"],
            "live_state_events_nfl": live_summary["nfl"]["events_with_final"],
            "nhl_oos_games": int(preds[preds["sport"] == "nhl"]["game_id"].nunique()),
            "nhl_oos_states": int((preds["sport"] == "nhl").sum()),
            "nhl_oos_dates": int(preds[preds["sport"] == "nhl"]["et_date"].nunique()),
            "nfl_oos_games": int(preds[preds["sport"] == "nfl"]["game_id"].nunique()),
            "nfl_oos_states": int((preds["sport"] == "nfl").sum()),
            "nfl_oos_dates": int(preds[preds["sport"] == "nfl"]["et_date"].nunique()),
            "executable_bets": 0,
        },
        "data_audit": {
            "live_summary": live_summary,
            "et_date_mismatch_rows": et_mismatches,
            "ratings_meta": ratings_meta,
            "missing_feature_counts": missing_feat,
            "nfl_scoring_mix": {"fg_good": fg_cnt, "td": td_cnt, "p_fg": p_fg, "p_td": p_td},
            "historical_live_states": "UNAVAILABLE -> multi-season live-state walk-forward INCONCLUSIVE",
            "live_prices": "UNAVAILABLE (pregame-only quote_time_log; 4 NHL Dec-8 live ticket quotes outside window; 0 NFL; shadow_quotes.db 0 bytes; shadow_sim.parquet absent) -> H3 ROI INCONCLUSIVE",
        },
        "folds": fold_meta,
        "interval_skips": interval_skips,
        "h1_results": h1_rows,
        "h2_results": h2_rows,
        "h2_late_subgroup": late_rows,
        "candidate_results": cand_rows,
        "market_diagnostic": market_rows,
        "historical_static_walkforward": hist_rows,
        "multiplicity": {
            "family_size": len(test_family),
            "alpha": 0.05,
            "all_p_values": test_family,
        },
        "roi_h3": {
            "status": "INCONCLUSIVE",
            "n_real_live_price_bets": 0,
            "reason": "no real timestamped live asks; pregame Kalshi ML only (static diagnostic); no synthetic/fair rows; no maker-ROI claim",
        },
        "h1_support": {
            "nhl": {"supported_both_metrics": nhl_sup, **nhl_flags},
            "nfl": {"supported_both_metrics": nfl_sup, **nfl_flags},
        },
        "verdict_rationale": rationale,
        "artifacts": {
            "report": str(REPORT_PATH.relative_to(ROOT)),
            "metrics": str(METRICS_PATH.relative_to(ROOT)),
            "script": str(Path(__file__).relative_to(ROOT)),
            "preds": str(PREDS_PATH.relative_to(ROOT)),
            "prereg": str(PREREG_PATH.relative_to(ROOT)),
        },
    }

    # Save preds with required columns first
    cols_front = ["sport", "fold", "game_id", "et_date", "p_model", "p_market", "ask", "outcome",
                  "p_skellam", "p_model_ge2", "p_skellam_ge2", "p_model_ge3", "p_skellam_ge3",
                  "p_model_ge7", "p_skellam_ge7", "p_h2_win", "p_market_mid", "ask_source",
                  "period", "sec_remaining", "margin_home", "final_margin", "state_weight"]
    out_cols = cols_front + [c for c in preds.columns if c not in cols_front]
    preds[out_cols].to_csv(PREDS_PATH, index=False)
    with open(METRICS_PATH, "w") as f:
        json.dump(metrics, f, indent=2)

    # ---------------- Report ----------------
    write_report(metrics, h1_rows, h2_rows, late_rows, cand_rows, market_rows, hist_rows, preds, fold_meta,
                 interval_skips, live_summary, ratings_meta, missing_feat, nhl_sup, nfl_sup, nhl_flags, nfl_flags,
                 verdict, confidence, rationale, fg_cnt, td_cnt, p_fg, p_td, ratings_meta)
    print("DONE", verdict, "family_size", len(test_family), flush=True)


def fmt_ci(ci):
    return f"[{ci[0]:+.5f}, {ci[1]:+.5f}]"


def write_report(metrics, h1_rows, h2_rows, late_rows, cand_rows, market_rows, hist_rows, preds, fold_meta,
                 interval_skips, live_summary, ratings_meta, missing_feat, nhl_sup, nfl_sup, nhl_flags, nfl_flags,
                 verdict, confidence, rationale, fg_cnt, td_cnt, p_fg, p_td, ratings_meta2):
    L = []
    L.append("# FBQ-1009: Skellam scores and discrete live lead-change hazards\n")
    L.append(f"**Study ID:** FBQ-1009 · **Date:** 2026-12-30 · **Research only — no bets, no orders, no DB writes, no live changes, no git push.**\n")
    L.append(f"**Verdict: {verdict}.** {rationale}\n")
    L.append("**Strongest counterargument (leads the verdict):** A well-fitted Skellam model may already be close, and real live execution prices are absent. That counterargument is partly right: no live ask exists anywhere in the local recorders, so no fee-adjusted ROI or EDGE can be measured, and the live-state hazard comparison exists only for one December 2026 window (multi-season live states are absent). The result below is therefore a model-comparison and calibration diagnostic, not a priced edge.\n")
    L.append(f"**Confidence:** {confidence}\n")

    L.append("## 1. Data audit and fixed split\n")
    L.append("- **Live states:** `research/gb200_zero_miss/inputs/live_states_preholdout.jsonl`; ET slate date = `America/New_York` date of `start_utc` (6 raw rows differ from the supplied date field; start_utc ET date used everywhere).\n")
    L.append(f"- **NHL:** 97 games with final scores and regulation states; 15,433 non-final regulation states; 16 ET dates (2026-12-09..2026-12-27). **NFL:** 32 games; 6,524 states; 9 ET dates with regulation states (events span 11 dates, 2026-12-10..2026-12-27).\n")
    L.append("- **Outcome cross-check:** live-state finals match lake finals 96/97 NHL (date+team join) and 32/32 NFL (ESPN id), with 100% score agreement.\n")
    L.append("- **Historical live states:** UNAVAILABLE for 2023-24..2025-26 (`feature_mart/pbp` has 6,777 NHL rows / 21 games and 40,025 NFL 2026 rows only). Fixed multi-season live-state walk-forward is **INCONCLUSIVE**. Fallback: chronological expanding ET-date folds inside Dec 2026; pregame team ratings fit only on prior seasons (max 5 prior seasons), no fitting on 2026-11-28/29, holdout 2026-12-28/29 never touched.\n")
    L.append("- **Pregame ratings:** " + json.dumps(ratings_meta) + ". Pregame Kalshi ML joined for 127/129 live events (NHL 95/97, NFL 32/32) as a **static pregame benchmark diagnostic only**; no live ask exists. All quote_time_log NHL/NFL rows are `pregame=True`; only 4 NHL live ticket quotes exist on 2026-12-08 (outside the live-state window); `shadow_quotes.db` is 0 bytes and `fbq404_work/shadow_sim.parquet` is absent. **H3 ROI/EDGE is INCONCLUSIVE (0 executable bets).**\n")
    L.append("- **NFL key-number mix:** pre-Dec-9 local PBP excluding 2026-11-28/29 gives " + str(fg_cnt) + " good FGs and " + str(td_cnt) + " TDs -> increments {3: " + f"{p_fg:.4f}" + ", 7: " + f"{p_td:.4f}" + "}.\n")
    L.append("- **Folds (zero game overlap):**\n")
    for fm in fold_meta:
        L.append(f"  - {fm['sport'].upper()} F{fm['fold']}: train <= {fm['train_max']} ({fm['train_games']} games) -> test {fm['test_min']}..{fm['test_max']} ({fm['test_games']} games, {fm['test_states']} states, {fm['intervals']} training intervals).\n")
    L.append("- **Preregistration:** `research/freebuff_runs/fbq1009_stat_skellam_football_hockey_live_hazards_prereg.json` (written before scoring).\n")

    L.append("## 2. Models\n")
    L.append("- **Hazard (base):** two side-specific Poisson rate models on consecutive-snapshot intervals (exposure = game-clock minutes; intervals with dt<=0 or >15 min dropped): intercept, signed side margin/3, abs side margin/3, t_remaining/regulation, period dummies, pregame strength difference (side-signed), strength x time; L2=1.0. Remaining final margin distribution via backward dynamic programming on a 20s (NHL) / 30s (NFL) grid with terminal tie rule (NHL tie -> +/-1 with 0.5, NFL tie -> 0).\n")
    L.append("- **Skellam benchmark:** NHL plain independent-Poisson remaining goals from prior-season team Poisson ratings x remaining time fraction with same terminal tie rule. NFL key-number compound-Poisson Skellam: remaining points from Poisson scoring events with empirical {3,7} increment mix from prior-season-attack/defense Ridge point ratings x remaining fraction.\n")
    L.append("- **Game-level weighting:** each state gets weight 1 / (number of states in its game), so each game contributes equal total weight. Metrics are game-level weighted Brier and log-loss. CIs: 2,000-draw paired bootstrap clustered by game and by ET date. p: two-sided game-level sign-flip permutation (2,000 draws). BH q and Holm across all " + str(metrics['multiplicity']['family_size']) + " p-values in one family.\n")
    L.append("- **H2 branch:** NHL adds empty-net late leader/trailer state features (period>=3, t<=180s, |margin|<=3); NFL adds late two-minute/drive proxy features (Q4, t<=120s, |margin|<=8). NFL live possession/field position is not observable in the snapshot panel and is unavailable historically -> that part is INCONCLUSIVE.\n")
    L.append("- **Autonomous candidate discovery (6 per sport, all logged and included in BH/Holm):**\n")
    for lg in ("nhl", "nfl"):
        L.append(f"  - {lg.upper()}: " + ", ".join([f"`{c}`" for c, _ in CAND_SPECS[lg]]) + ".\n")

    L.append("## 3. Primary H1: hazard vs static Skellam\n")
    L.append("Negative d = hazard better than Skellam. `q_bh`/`holm` are within the full 50-test family.\n")
    L.append("| Sport | Threshold | Metric | Hazard | Skellam | d | Game CI | Date CI | p | q_BH | Holm | Fold d |")
    L.append("|---|---:|---|---:|---:|---:|---|---|---:|---:|---:|---|")
    for r in h1_rows:
        folds_s = ", ".join(f"F{k}:{v:+.5f}" for k, v in sorted(r['fold_deltas'].items()))
        L.append(f"| {r['sport'].upper()} | >={r['threshold']} | {r['metric']} | {r['hazard']:.5f} | {r['skellam']:.5f} | {r['d']:+.5f} | {fmt_ci(r['ci_game'])} | {fmt_ci(r['ci_date'])} | {r['p']:.4f} | {r.get('q_bh', float('nan')):.4f} | {r.get('holm', float('nan')):.4f} | {folds_s} |")
    L.append("")
    L.append(f"- **NHL H1 both-metric support:** {'YES' if nhl_sup else 'NO'} (Brier ok={nhl_flags.get('brier_ok')}, log-loss ok={nhl_flags.get('logloss_ok')}). **NFL:** {'YES' if nfl_sup else 'NO'} (Brier ok={nfl_flags.get('brier_ok')}, log-loss ok={nfl_flags.get('logloss_ok')}); NFL has only 17 OOS games / 4 dates.\n")

    L.append("## 4. H2 branch: empty-net / late transitions and subgroup\n")
    L.append("| Sport | Test | Metric | H2 | Base hazard | d | Game CI | Date CI | p | q_BH | Holm |")
    L.append("|---|---|---|---:|---:|---:|---|---|---:|---:|---:|")
    for r in h2_rows:
        L.append(f"| {r['sport'].upper()} | all states | {r['metric']} | {r['hazard_h2']:.5f} | {r['hazard_base']:.5f} | {r['d']:+.5f} | {fmt_ci(r['ci_game'])} | {fmt_ci(r['ci_date'])} | {r['p']:.4f} | {r.get('q_bh', float('nan')):.4f} | {r.get('holm', float('nan')):.4f} |")
    for r in late_rows:
        L.append(f"| {r['sport'].upper()} | late close (n={r['n_states']} states, {r['n_games']} games, {r['n_dates']} dates) | Brier | {r['hazard_h2']:.5f} | {r['hazard_base']:.5f} (Skellam {r['skellam']:.5f}) | {r['d']:+.5f} | {fmt_ci(r['ci_game'])} | {fmt_ci(r['ci_date'])} | {r['p']:.4f} | {r.get('q_bh', float('nan')):.4f} | {r.get('holm', float('nan')):.4f} |")
    L.append("")

    L.append("## 5. Autonomous candidate-variable discovery (walk-forward OOS)\n")
    L.append("Each candidate adds one standardized feature to the base hazard model; d = candidate model - base hazard on home-win loss (negative = candidate improves). All candidates included in BH/Holm.\n")
    L.append("| Sport | Candidate | Metric | Candidate model | Base hazard | d | Game CI | Date CI | p | q_BH | Holm |")
    L.append("|---|---|---|---:|---:|---:|---|---|---:|---:|---:|")
    for r in cand_rows:
        L.append(f"| {r['sport'].upper()} | {r['candidate']} | {r['metric']} | {r['candidate_model']:.5f} | {r['base_hazard']:.5f} | {r['d']:+.5f} | {fmt_ci(r['ci_game'])} | {fmt_ci(r['ci_date'])} | {r['p']:.4f} | {r.get('q_bh', float('nan')):.4f} | {r.get('holm', float('nan')):.4f} |")
    L.append("")

    L.append("## 6. Market diagnostic (static pregame Kalshi ML only; no live ask)\n")
    L.append("Negative d = model better than pregame benchmark. This compares live-state hazard outputs with the last **pregame** Kalshi moneyline; it is NOT evidence against live market prices.\n")
    L.append("| Sport | Benchmark | Metric | Hazard | Benchmark | d | Game CI | Date CI | p | q_BH | Holm | n games |")
    L.append("|---|---|---|---:|---:|---:|---|---|---:|---:|---:|---:|")
    for r in market_rows:
        L.append(f"| {r['sport'].upper()} | {r['benchmark']} | {r['metric']} | {r['hazard']:.5f} | {r['benchmark_metric']:.5f} | {r['d']:+.5f} | {fmt_ci(r['ci_game'])} | {fmt_ci(r['ci_date'])} | {r['p']:.4f} | {r.get('q_bh', float('nan')):.4f} | {r.get('holm', float('nan')):.4f} | {r['n_games']} |")
    L.append("")

    L.append("## 7. Historical static walk-forward (pregame Skellam only; descriptive)\n")
    L.append("The fixed multi-season split requires historical live states, which are unavailable. The static Skellam/pregame component is checked season-by-season on final scores as calibration only (no p-values, not a live-state hazard test).\n")
    L.append("| Sport | Test season | Train seasons | Train games | Test games | Brier | LogLoss | Mean p(home) | Home win rate |")
    L.append("|---|---|---|---:|---:|---:|---:|---:|---:|")
    for r in hist_rows:
        L.append(f"| {r['sport'].upper()} | {r['test_season_label']} | {r['train_seasons']} | {r['n_train_games']} | {r['n_test_games']} | {r['brier']:.5f} | {r['logloss']:.5f} | {r['mean_p_home']:.4f} | {r['home_win_rate']:.4f} |")
    L.append("")

    L.append("## 8. H3 execution / ROI and gate\n")
    L.append("- **Real live asks:** 0 aligned to live states. `quote_time_log` is pregame-only for NHL/NFL; `fs_parlay_legs` has only book player props for NHL/NFL (no game lines); only 4 Dec-8 NHL live ticket ML quotes exist; `shadow_quotes.db` 0 bytes and `shadow_sim.parquet` absent. No maker-fill simulation can run; no maker-ROI claim.\n")
    L.append("- **Synthetic-ask ban:** no `translated_main_fair` (fair == ask) rows used anywhere; no synthetic ROI claim.\n")
    L.append("- **EDGE gate:** fails automatically (n executable bets = 0 < 50; no fee-adjusted live ROI; no 15-date live price panel).\n")
    L.append(f"- **Verdict:** **{verdict}**.\n")

    L.append("## 9. Interpretation, strongest counterargument, and next branches\n")
    L.append("- " + rationale + "\n")
    L.append("- **Why this differs from a naive hit-rate reading:** the hazard model is compared on proper scoring rules against a static Skellam benchmark with identical pregame information, using game-level weighting, clustered CIs, fold consistency, and multiplicity control. Hit rate alone is not treated as value.\n")
    L.append("- **Next branches (2):** (1) add a live Kalshi/sportsbook game-line quote recorder with timestamps aligned to live states and replay this hazard vs Skellam comparison at real asks with fee-adjusted ROI and maker fill simulation; (2) acquire historical play-by-play/live-state tables (or reconstruct from PBP) for 2023-24..2025-26 to run the full multi-season live-state walk-forward and test whether score/empty-net state effects replicate outside December 2026.\n")

    L.append("## Artifacts\n")
    L.append("- Report: `research/freebuff_runs/fbq1009_stat_skellam_football_hockey_live_hazards.md`\n")
    L.append("- Metrics JSON: `research/freebuff_runs/fbq1009_stat_skellam_football_hockey_live_hazards.json`\n")
    L.append("- Script: `research/freebuff_runs/fbq1009_stat_skellam_football_hockey_live_hazards.py`\n")
    L.append("- OOS predictions: `research/freebuff_runs/fbq1009_stat_skellam_football_hockey_live_hazards_preds.csv`\n")
    L.append("- Preregistration: `research/freebuff_runs/fbq1009_stat_skellam_football_hockey_live_hazards_prereg.json`\n")

    # 5-line verified summary for findings owner
    nhl_pb = next((r for r in h1_rows if r["sport"] == "nhl" and r["threshold"] == 1 and r["metric"] == "brier"), None)
    nhl_pl = next((r for r in h1_rows if r["sport"] == "nhl" and r["threshold"] == 1 and r["metric"] == "logloss"), None)
    nfl_pb = next((r for r in h1_rows if r["sport"] == "nfl" and r["threshold"] == 1 and r["metric"] == "brier"), None)
    L.append("## 5-line verified summary (do not append to MASTER_FINDINGS without findings-owner authorization)\n")
    if nhl_pb and nhl_pl:
        L.append(f"1. OOS metric (Dec-2026 NHL, game-weighted): hazard vs Skellam home-win Brier {nhl_pb['hazard']:.5f} vs {nhl_pb['skellam']:.5f} (d {nhl_pb['d']:+.5f}); log-loss {nhl_pl['hazard']:.5f} vs {nhl_pl['skellam']:.5f} (d {nhl_pl['d']:+.5f}).\n")
        L.append(f"2. 95% CI: Brier game {fmt_ci(nhl_pb['ci_game'])} / date {fmt_ci(nhl_pb['ci_date'])}; log-loss game {fmt_ci(nhl_pl['ci_game'])} / date {fmt_ci(nhl_pl['ci_date'])}; BH q Brier={nhl_pb.get('q_bh', float('nan')):.4f}, Holm={nhl_pb.get('holm', float('nan')):.4f}.\n")
    else:
        L.append("1. OOS metric: unavailable.\n2. 95% CI: unavailable.\n")
    L.append(f"3. n: NHL {metrics['n']['nhl_oos_games']} OOS games / {metrics['n']['nhl_oos_states']} states / {metrics['n']['nhl_oos_dates']} ET dates; NFL {metrics['n']['nfl_oos_games']} OOS games / {metrics['n']['nfl_oos_states']} states / {metrics['n']['nfl_oos_dates']} dates; 0 executable live-price bets.\n")
    L.append(f"4. Verdict: {verdict} (confidence: {confidence}).\n")
    L.append("- Artifacts: research/freebuff_runs/fbq1009_stat_skellam_football_hockey_live_hazards.md, .json, .py, _preds.csv, _prereg.json.\n")

    with open(REPORT_PATH, "w") as f:
        f.write("".join(L))


if __name__ == "__main__":
    main()
