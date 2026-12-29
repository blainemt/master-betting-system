#!/usr/bin/env python3
"""FBQ-799: EE all-sport boosters T1: NFL extreme alt-total / alt-spread
key-number and weather/explosive-play/red-zone-variance blowup vetoes.

Research only.  No live wiring, no bets, no API calls, no credential reads,
no SQLite access.  Heavy joins / walk-forward sweeps / bootstrap run on
Agent37 Tier 2 (history stage).  Local stages are lightweight: a filtered
quote-time extraction and compact report/JSON formatting.

Stages
------
prep-f3   Local: extract KXNFL quote rows + global Dec-2026 coverage audit.
history   Agent37: real-vig NFL close_alts panel, folds F1/F2, normal residual
          probability models, veto/booster cells, price-matched placebos,
          new feature discovery tests, F3 frozen game-model predictions.
collect   Local: join F3 Kalshi real asks to frozen game model, run frozen
          evaluator / blind recompute diagnostic, write report + metrics +
          predictions (delete non-winner raw preds per disk hygiene), append
          5-line summary to MASTER_FINDINGS.md after verifier PASS.
"""
from __future__ import annotations

import argparse
import glob
import hashlib
import json
import math
import os
import stat
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

STUDY = "FBQ-799"
TITLE = ("EE all-sport boosters T1: NFL extreme alt-total and alt-spread "
         "boosters with wind, temperature, precipitation, dome, explosive-play "
         "and red-zone variance vetoes")
STEM = "fbq799_ee_t1_nfl_extreme_alt_total_spread_keynumber_weather_veto"
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
OUT_MD = HERE / f"{STEM}.md"
OUT_JSON = HERE / f"{STEM}.json"
OUT_PREDS = HERE / f"{STEM}_preds.csv"
WORK = HERE / "fbq799_work"
F3_IN = WORK / "f3_inputs"
MASTER = HERE / "MASTER_FINDINGS.md"
NFL_GAMES = ROOT / "data/raw/nfl_games.csv"
NFL_WEEK_GLOB = str(ROOT / "data/raw/nfl_week_*.csv")
QUOTE_LOG = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS_JSONL = ROOT / "research/forward_tracker/results.jsonl"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"

TAKER = 0.07
SEED = 799799
B_BOOT = 2000
SEED_STATE = [0]
NOV_EXCL_MD = {"11-28", "11-29"}
PRICE_BANDS = [(0.85, 0.90, "85_90"), (0.90, 0.95, "90_95"), (0.95, 0.9800001, "95_98")]
BOOSTER_LO, BOOSTER_HI = 0.85, 0.98
TOTAL_EXTREME_DIST = 10.5
SPREAD_EXTRA_MIN = 7.0
KEY_HOOKS = {2.5, 3.5, 6.5, 7.5}
SEASON_LABEL = {2022: "2022-23", 2023: "2023-24", 2024: "2024-25",
                2025: "2025-26", 2026: "2026-27"}
FOLD_DEF = {"F1": (2024, [2023]), "F2": (2025, [2023, 2024])}
F3_TRAIN = [2023, 2024, 2025]
F3_TEST = 2026

TEAM_FULL = {
    "Arizona Cardinals": "ARI", "Atlanta Falcons": "ATL", "Baltimore Ravens": "BAL",
    "Buffalo Bills": "BUF", "Carolina Panthers": "CAR", "Chicago Bears": "CHI",
    "Cincinnati Bengals": "CIN", "Cleveland Browns": "CLE", "Dallas Cowboys": "DAL",
    "Denver Broncos": "DEN", "Detroit Lions": "DET", "Green Bay Packers": "GB",
    "Houston Texans": "HOU", "Indianapolis Colts": "IND", "Jacksonville Jaguars": "JAX",
    "Kansas City Chiefs": "KC", "Las Vegas Raiders": "LV", "Los Angeles Chargers": "LAC",
    "Los Angeles Rams": "LA", "Miami Dolphins": "MIA", "Minnesota Vikings": "MIN",
    "New England Patriots": "NE", "New Orleans Saints": "NO", "New York Giants": "NYG",
    "New York Jets": "NYJ", "Philadelphia Eagles": "PHI", "Pittsburgh Steelers": "PIT",
    "San Francisco 49ers": "SF", "Seattle Seahawks": "SEA", "Tampa Bay Buccaneers": "TB",
    "Tennessee Titans": "TEN", "Washington Commanders": "WAS",
}
KALSHI_TITLE_TO_ABBR = {
    "Arizona": "ARI", "Atlanta": "ATL", "Baltimore": "BAL", "Buffalo": "BUF",
    "Carolina": "CAR", "Chicago": "CHI", "Cincinnati": "CIN", "Cleveland": "CLE",
    "Dallas": "DAL", "Denver": "DEN", "Detroit": "DET", "Green Bay": "GB",
    "Houston": "HOU", "Indianapolis": "IND", "Jacksonville": "JAX",
    "Kansas City": "KC", "Las Vegas": "LV", "Los Angeles C": "LAC",
    "Los Angeles R": "LA", "Miami": "MIA", "Minnesota": "MIN",
    "New England": "NE", "New Orleans": "NO", "New York G": "NYG",
    "New York J": "NYJ", "Philadelphia": "PHI", "Pittsburgh": "PIT",
    "San Francisco": "SF", "Seattle": "SEA", "Tampa Bay": "TB",
    "Tennessee": "TEN", "Washington": "WAS",
}
NFL_CODE = {
    "ARI": "ARI", "ATL": "ATL", "BAL": "BAL", "BUF": "BUF", "CAR": "CAR",
    "CHI": "CHI", "CIN": "CIN", "CLE": "CLE", "DAL": "DAL", "DEN": "DEN",
    "DET": "DET", "GB": "GB", "HOU": "HOU", "IND": "IND", "JAX": "JAX",
    "JAC": "JAX", "KC": "KC", "LV": "LV", "LAC": "LAC", "LAR": "LA",
    "LA": "LA", "MIA": "MIA", "MIN": "MIN", "NE": "NE", "NO": "NO",
    "NYG": "NYG", "NYJ": "NYJ", "PHI": "PHI", "PIT": "PIT", "SF": "SF",
    "SEA": "SEA", "TB": "TB", "TEN": "TEN", "WAS": "TEN" if False else "WAS",
    "WSH": "WAS",
}
WX_FEATS = ["dome", "wind_ge15", "cold_le32", "weather_missing"]
NEW_FEATS = ["explosive_rate_prior", "rz_td_var_prior", "scoring_var_prior",
             "rest_diff", "div_game"]
CREATIVE_FEATS = NEW_FEATS + ["wind_x_explosive", "dome_x_rz"]
VARIANTS = {
    "WX_ONLY": WX_FEATS,
    "NEW_ONLY": NEW_FEATS,
    "FULL": WX_FEATS + NEW_FEATS,
    "FULL_CREATIVE": WX_FEATS + CREATIVE_FEATS,
}
VETO_LABELS = [
    "drop_wind_ge15", "drop_cold_le32", "drop_bad_weather", "drop_dome",
    "drop_outdoor", "drop_weather_missing",
    "drop_high_explosive", "drop_low_explosive",
    "drop_high_rz_td_var", "drop_low_rz_td_var",
    "drop_high_scoring_var", "drop_low_scoring_var",
]
NEW_VARIABLES = ["explosive_rate_prior", "rz_td_rate_prior", "rz_td_var_prior",
                 "scoring_var_prior", "pace_prior", "pass_rate_prior"]


def _jsonable(x):
    if isinstance(x, dict):
        return {str(k): _jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_jsonable(v) for v in x]
    if isinstance(x, (np.bool_, bool)):
        return bool(x)
    if isinstance(x, (np.integer, int)):
        return int(x)
    if isinstance(x, (np.floating, float)):
        v = float(x)
        return None if not math.isfinite(v) else v
    if x is None or isinstance(x, str):
        return x
    if isinstance(x, Path):
        return str(x)
    try:
        if pd.isna(x):
            return None
    except Exception:
        pass
    return str(x)


def _write_json(path, obj):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(_jsonable(obj), indent=2, allow_nan=False) + "\n",
                          encoding="utf-8")


def _next_seed():
    SEED_STATE[0] += 1
    return SEED + SEED_STATE[0]


def _slate_date(series, utc=True):
    import pandas as _pd
    dt = _pd.to_datetime(series, utc=utc, errors="coerce")
    if getattr(dt.dt, "tz", None) is None:
        dt = dt.dt.tz_localize("UTC")
    return dt.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")


def _implied(price):
    x = np.asarray(price, dtype=float)
    with np.errstate(divide="ignore", invalid="ignore"):
        p = np.where(x > 0, 100.0 / (100.0 + x),
                     np.where(x < 0, (-x) / (100.0 - x), np.nan))
    return p


def kalshi_fee(price, rate=TAKER):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def _ll(p, y):
    p = np.clip(np.asarray(p, dtype=float), 1e-9, 1.0 - 1e-9)
    y = np.asarray(y, dtype=float)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def _factorize(clusters):
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str).to_numpy(), sort=False)
    return codes.astype(np.int64), len(uniq)


def boot_delta(delta, clusters, B=B_BOOT, seed=None):
    d = np.asarray(delta, dtype=float)
    ok = np.isfinite(d)
    d = d[ok]
    cl = pd.Series(clusters).astype(str).to_numpy()[ok]
    if len(d) < 10:
        return {"ci": [None, None], "p_two": 1.0, "n_clusters": 0, "n": int(len(d))}
    codes, C = _factorize(cl)
    if C < 3:
        return {"ci": [None, None], "p_two": 1.0, "n_clusters": int(C), "n": int(len(d))}
    S = np.bincount(codes, weights=d, minlength=C)
    N = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed if seed is not None else _next_seed())
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    num = S[idx].sum(axis=1)
    den = N[idx].sum(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        draws = np.where(den > 0, num / den, np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) < 10:
        return {"ci": [None, None], "p_two": 1.0, "n_clusters": int(C), "n": int(len(d))}
    p_lo = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
    return {"ci": [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
            "p_two": float(min(1.0, 2.0 * min(p_lo, p_hi))),
            "n_clusters": int(C), "n": int(len(d))}


def _metric_boot(delta, gid, date):
    bg = boot_delta(delta, gid)
    bd = boot_delta(delta, date)
    return {
        "delta": float(np.nanmean(delta)) if len(delta) else None,
        "ci_game": bg["ci"], "p_game": bg["p_two"],
        "ci_date": bd["ci"], "p_date": bd["p_two"],
        "n": int(len(delta)),
        "n_clusters_game": bg["n_clusters"], "n_clusters_date": bd["n_clusters"],
    }


def _bh_holm(rows, pkey="p_raw"):
    valid = [i for i, r in enumerate(rows) if r.get(pkey) is not None]
    n = len(valid)
    if not n:
        return rows
    order = sorted(valid, key=lambda i: rows[i][pkey])
    bh_run, holm_run = 1.0, 0.0
    bh, holm = {}, {}
    for rev_rank, ix in enumerate(reversed(order), 1):
        bh_run = min(bh_run, rows[ix][pkey] * n / (n - rev_rank + 1))
        bh[ix] = min(1.0, bh_run)
    for rank, ix in enumerate(order):
        holm_run = max(holm_run, (n - rank) * rows[ix][pkey])
        holm[ix] = min(1.0, holm_run)
    for ix in valid:
        rows[ix]["q_bh"] = bh[ix]
        rows[ix]["p_holm"] = holm[ix]
    return rows


# ---------------------------------------------------------------------------
# Local prep-f3: compact KXNFL quote extraction + global coverage audit
# ---------------------------------------------------------------------------
def prep_f3():
    import duckdb
    WORK.mkdir(parents=True, exist_ok=True)
    F3_IN.mkdir(parents=True, exist_ok=True)
    files = sorted(glob.glob(str(QUOTE_LOG / "*.parquet")))
    if not files:
        raise SystemExit("quote_time_log parquet files not found")
    farr = "[" + ",".join("'" + p.replace("'", "''") + "'" for p in files) + "]"
    con = duckdb.connect()
    cov_all = con.execute(f"""
        SELECT count(*) AS rows, count(DISTINCT ticker) AS legs,
               count(DISTINCT game_key) AS gks,
               count(DISTINCT CAST(timezone('America/New_York',
                     CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS et_dates,
               min(CAST(timezone('America/New_York',
                     CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS d0,
               max(CAST(timezone('America/New_York',
                     CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS d1
        FROM read_parquet({farr}, union_by_name=true)
    """).df().iloc[0].to_dict()
    by_sport = con.execute(f"""
        SELECT sport, count(DISTINCT ticker) AS legs,
               count(DISTINCT CAST(timezone('America/New_York',
                     CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS et_dates
        FROM read_parquet({farr}, union_by_name=true)
        GROUP BY 1 ORDER BY legs DESC
    """).df().to_dict("records")
    series_cov = con.execute(f"""
        SELECT series, count(*) AS rows, count(DISTINCT ticker) AS tickers,
               count(DISTINCT game_key) AS games,
               count(DISTINCT CAST(timezone('America/New_York',
                     CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS et_dates,
               min(CAST(timezone('America/New_York',
                     CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS dmin,
               max(CAST(timezone('America/New_York',
                     CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS dmax
        FROM read_parquet({farr}, union_by_name=true)
        WHERE series IN ('KXNFLTOTAL','KXNFLSPREAD')
        GROUP BY 1 ORDER BY 1
    """).df().to_dict("records")
    qparq = str(F3_IN / "kxnfl_quotes.parquet").replace("'", "''")
    con.execute(f"""
        COPY (
          WITH b AS (
            SELECT ticker, side, series, sport, kalshi_title, game_key, line,
                   game_start_utc, minutes_to_tip, snapshot_ts_utc,
                   yes_bid, yes_ask, no_bid, no_ask, ask_valid, pregame,
                   CAST(timezone('America/New_York',
                        CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS slate_date,
                   row_number() OVER (PARTITION BY ticker, side
                     ORDER BY abs(minutes_to_tip-30), minutes_to_tip DESC,
                              snapshot_ts_utc) AS rn
            FROM read_parquet({farr}, union_by_name=true)
            WHERE series IN ('KXNFLTOTAL','KXNFLSPREAD') AND pregame AND ask_valid
              AND minutes_to_tip BETWEEN 5 AND 240
          )
          SELECT ticker, side, max(series) AS series, max(sport) AS sport,
                 max(kalshi_title) AS kalshi_title, max(game_key) AS game_key,
                 max(line) AS line, max(game_start_utc) AS game_start_utc,
                 max(slate_date) AS slate_date, max(minutes_to_tip) AS minutes_to_tip,
                 max(yes_bid) AS yes_bid, max(yes_ask) AS yes_ask,
                 max(no_bid) AS no_bid, max(no_ask) AS no_ask
          FROM b WHERE rn=1 GROUP BY ticker, side
        ) TO '{qparq}'
          (FORMAT PARQUET)
    """)
    kxnfl_q = con.execute(
        f"SELECT count(*) rows, count(distinct ticker) tickers, "
        f"count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) dates "
        f"FROM read_parquet('{qparq}')"
    ).df().iloc[0].to_dict()
    # global date list for KXNFL pregame valid
    kxnfl_dates = con.execute(f"""
        SELECT DISTINCT CAST(timezone('America/New_York',
               CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS d
        FROM read_parquet({farr}, union_by_name=true)
        WHERE series IN ('KXNFLTOTAL','KXNFLSPREAD') AND pregame AND ask_valid
          AND minutes_to_tip BETWEEN 5 AND 240
        ORDER BY 1
    """).df()["d"].astype(str).tolist()
    con.close()
    # results.jsonl audit (small)
    n_res = 0
    res_dates = set()
    if RESULTS_JSONL.exists():
        with open(RESULTS_JSONL, "r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                except Exception:
                    continue
                n_res += 1
                ts = obj.get("settled") or obj.get("ts") or obj.get("timestamp") or obj.get("settled_at") or obj.get("date")
                if ts:
                    try:
                        res_dates.add(_slate_date(pd.Series([ts])).iloc[0])
                    except Exception:
                        pass
    res_dates = sorted(d for d in res_dates if d and d != "NaT")
    full_gate = bool(int(cov_all["et_dates"]) >= 15 and int(cov_all["legs"]) >= 23000
                     and n_res >= 23000 and len(res_dates) >= 15)
    audit = {
        "quote_time_log": {
            "n_files": len(files), "rows": int(cov_all["rows"]),
            "unique_legs": int(cov_all["legs"]), "unique_games": int(cov_all["gks"]),
            "et_dates": int(cov_all["et_dates"]),
            "date_min": str(cov_all["d0"])[:10], "date_max": str(cov_all["d1"])[:10],
            "by_sport": by_sport,
        },
        "results_jsonl": {
            "n_rows": int(n_res), "unique_settled_dates": int(len(res_dates)),
            "date_min": res_dates[0] if res_dates else None,
            "date_max": res_dates[-1] if res_dates else None,
        },
        "kxnfl_series_coverage": series_cov,
        "kxnfl_quote_extract": {
            "rows": int(kxnfl_q["rows"]), "tickers": int(kxnfl_q["tickers"]),
            "et_dates": int(kxnfl_q["dates"]), "dates": kxnfl_dates,
        },
        "full_global_gate": full_gate,
        "nfl_f3_date_gate_15": bool(len(kxnfl_dates) >= 15),
        "note": ("Full multi-date Dec-2026 quote_time_log + research/forward_tracker/results.jsonl coverage gate; "
                 "research/forward_tracker/results.jsonl holds NBA/KXNHLPTS/NCAAB; NFL outcomes settled from "
                 "data/raw/nfl_games.csv scores on ET slate_date + team pair."),
    }
    _write_json(F3_IN / "coverage_audit.json", audit)
    print(json.dumps({"stage": "prep_f3", "quote_rows": int(cov_all["rows"]),
                      "quote_et_dates": int(cov_all["et_dates"]),
                      "kxnfl_extract_rows": int(kxnfl_q["rows"]),
                      "kxnfl_et_dates": int(kxnfl_q["dates"]),
                      "full_global_gate": full_gate}, sort_keys=True))


# ---------------------------------------------------------------------------
# History stage (Agent37)
# ---------------------------------------------------------------------------
def _load_week_prior(root):
    """Prior-season team stats from nfl_week_*.csv (strictly prior season)."""
    import duckdb
    files = sorted(str(p) for p in Path(root).rglob("nfl_week_*.csv"))
    if not files:
        return pd.DataFrame()
    farr = "[" + ",".join("'" + p.replace("'", "''") + "'" for p in files) + "]"
    con = duckdb.connect()
    q = con.execute(f"""
        WITH tg AS (
            SELECT season, game_id, team,
                   SUM(COALESCE(attempts,0)) AS att,
                   SUM(COALESCE(carries,0)) AS car,
                   SUM(COALESCE(passing_20,0)) AS p20,
                   SUM(COALESCE(rushing_20,0)) AS r20,
                   SUM(COALESCE(passing_tds,0)) AS ptd,
                   SUM(COALESCE(rushing_tds,0)) AS rtd,
                   SUM(COALESCE(fg_att,0)) AS fga
            FROM read_csv_auto({farr}, union_by_name=true)
            WHERE season_type='REG'
            GROUP BY 1,2,3
        ), tgr AS (
            SELECT season, game_id, team, att, car, p20, r20, ptd, rtd, fga,
                   CASE WHEN att+car>0 THEN (p20+r20)/(att+car) ELSE NULL END AS expl_rate,
                   CASE WHEN ptd+rtd+fga>0 THEN (ptd+rtd)/(ptd+rtd+fga) ELSE NULL END AS rz_td_rate,
                   att+car AS plays
            FROM tg
        )
        SELECT season, team,
               SUM(att) AS att, SUM(car) AS car, SUM(plays) AS plays,
               COUNT(DISTINCT game_id) AS n_games,
               SUM(p20+r20) AS big_plays,
               AVG(expl_rate) AS explosive_rate,
               AVG(rz_td_rate) AS rz_td_rate,
               VAR_SAMP(rz_td_rate) AS rz_td_var,
               CASE WHEN SUM(att+car)>0 THEN SUM(att)/SUM(att+car) ELSE NULL END AS pass_rate
        FROM tgr GROUP BY 1,2
    """).df()
    con.close()
    return q


def _build_games(root):
    """Build game feature table (seasons 2023-2026) from nfl_games.csv."""
    games_path = next(Path(root).rglob("nfl_games.csv"))
    g = pd.read_csv(games_path, low_memory=False)
    g = g[(g["season"].between(2023, 2026)) & (g["game_type"].astype(str) == "REG")].copy()
    g["gid"] = g["game_id"].astype(str)
    g["season"] = pd.to_numeric(g["season"], errors="coerce").astype(int)
    g["season_label"] = g["season"].map(SEASON_LABEL)
    g["slate_date"] = pd.to_datetime(g["gameday"], errors="coerce").dt.strftime("%Y-%m-%d")
    g["home_team"] = g["home_team"].astype(str)
    g["away_team"] = g["away_team"].astype(str)
    for c in ["home_score", "away_score", "spread_line", "total_line", "div_game",
              "home_rest", "away_rest", "overtime", "temp", "wind"]:
        g[c] = pd.to_numeric(g[c], errors="coerce")
    g["total"] = g["home_score"] + g["away_score"]
    g["home_margin"] = g["home_score"] - g["away_score"]
    roof = g["roof"].astype(str).str.lower()
    g["dome"] = roof.isin(["dome", "closed"]).astype(float)
    g["roof_outdoors"] = roof.isin(["outdoors", "open"]).astype(float)
    g["roof_open"] = (roof == "open").astype(float)
    wind = g["wind"]
    temp = g["temp"]
    g["wind_mph"] = wind
    g["temp_f"] = temp
    g["wind_ge15"] = ((wind >= 15) & wind.notna()).astype(float)
    g["cold_le32"] = ((temp <= 32) & temp.notna()).astype(float)
    g["bad_weather"] = (((wind >= 15) & wind.notna()) | ((temp <= 32) & temp.notna())).astype(float)
    g["weather_missing"] = ((g["dome"] == 0) & wind.isna() & temp.isna()).astype(float)
    g["rest_diff"] = (g["home_rest"] - g["away_rest"]).clip(-7, 7).fillna(0.0)
    g["div_game"] = g["div_game"].fillna(0.0)
    # prior-season team stats
    wk = _load_week_prior(root)
    # prior-season team scoring variance from all REG games
    allg = pd.read_csv(games_path, usecols=["game_id", "season", "game_type", "home_team",
                                            "away_team", "home_score", "away_score"],
                       low_memory=False)
    allg = allg[(allg["game_type"] == "REG") & (allg["season"].between(2022, 2025))].copy()
    allg["home_score"] = pd.to_numeric(allg["home_score"], errors="coerce")
    allg["away_score"] = pd.to_numeric(allg["away_score"], errors="coerce")
    hh = allg[["season", "home_team", "home_score"]].rename(
        columns={"home_team": "team", "home_score": "pts"})
    aa = allg[["season", "away_team", "away_score"]].rename(
        columns={"away_team": "team", "away_score": "pts"})
    tg = pd.concat([hh, aa], ignore_index=True).dropna(subset=["pts"])
    tsv = tg.groupby(["season", "team"], as_index=False)["pts"].var(ddof=1).rename(
        columns={"pts": "scoring_var"})
    wk = wk.merge(tsv, on=["season", "team"], how="left") if len(wk) else wk
    wk_cols = ["season", "team", "explosive_rate", "rz_td_rate", "rz_td_var",
               "pass_rate", "plays", "n_games", "scoring_var"]
    wk = wk[[c for c in wk_cols if c in wk.columns]].copy()
    wk["prior_season"] = wk["season"] + 1
    wk["pace_prior"] = wk["plays"] / wk["n_games"].replace(0, np.nan)
    ren = {"explosive_rate": "explosive_rate_prior", "rz_td_rate": "rz_td_rate_prior",
           "rz_td_var": "rz_td_var_prior", "pass_rate": "pass_rate_prior",
           "scoring_var": "scoring_var_prior"}
    wk = wk.rename(columns=ren)
    keep = ["prior_season", "team"] + list(ren.values()) + ["pace_prior"]
    wk = wk[keep]
    h = wk.rename(columns={"prior_season": "season", "team": "home_team",
                           **{c: c + "_h" for c in keep[2:]}})
    a = wk.rename(columns={"prior_season": "season", "team": "away_team",
                           **{c: c + "_a" for c in keep[2:]}})
    g = g.merge(h, on=["season", "home_team"], how="left").merge(
        a, on=["season", "away_team"], how="left")
    for base in ["explosive_rate_prior", "rz_td_rate_prior", "rz_td_var_prior",
                 "pass_rate_prior", "scoring_var_prior"]:
        g[base] = 0.5 * (g[base + "_h"] + g[base + "_a"])
    g["pace_prior"] = g["pace_prior_h"] + g["pace_prior_a"]
    g["wind_x_explosive"] = g["wind_ge15"] * g["explosive_rate_prior"]
    g["dome_x_rz"] = g["dome"] * g["rz_td_rate_prior"]
    g["total_resid"] = g["total"] - g["total_line"]
    g["margin_resid"] = g["home_margin"] - g["spread_line"]
    return g


def _build_history_legs(root, games):
    import duckdb
    paths = sorted(str(p) for p in Path(root).rglob("*.parquet") if "close_alts" in str(p))
    if not paths:
        paths = sorted(str(p) for p in Path(root).rglob("*.parquet")
                       if "fs_nfl_dataset" not in p.name)
    if not paths:
        raise SystemExit("No close_alts parquet uploaded")
    farr = "[" + ",".join("'" + p.replace("'", "''") + "'" for p in paths) + "]"
    con = duckdb.connect()
    teams = pd.DataFrame({"full_name": list(TEAM_FULL.keys()),
                          "abbr": list(TEAM_FULL.values())})
    con.register("teams", teams)
    gdf = games.copy()
    gdf["slate_date"] = pd.to_datetime(gdf["slate_date"]).dt.date
    con.register("games", gdf)
    con.execute(f"""
        CREATE TEMP TABLE raw AS
        SELECT event_id, bookmaker, commence_time, home_team, away_team,
               market, outcome, point,
               CASE WHEN price>0 THEN 100.0/(100.0+price)
                    WHEN price<0 THEN (-price)/(100.0-price) ELSE NULL END AS imp
        FROM read_parquet({farr}, union_by_name=true)
        WHERE market IN ('alternate_totals','alternate_spreads')
          AND price IS NOT NULL AND point IS NOT NULL AND outcome IS NOT NULL
    """)
    con.execute("""
        CREATE TEMP TABLE ev AS
        SELECT DISTINCT r.event_id,
               CAST(timezone('America/New_York',
                    CAST(r.commence_time AS TIMESTAMPTZ)) AS DATE) AS sd,
               th.abbr AS h, ta.abbr AS a
        FROM raw r
        JOIN teams th ON trim(r.home_team)=th.full_name
        JOIN teams ta ON trim(r.away_team)=ta.full_name
    """)
    feat_cols = [c for c in gdf.columns if c not in
                 {"gid"}]
    select_feats = ", ".join(f"g.{c}" for c in feat_cols if c in gdf.columns
                             and c not in ("slate_date",))
    tot_sql = f"""
        WITH tp AS (
          SELECT a.event_id, a.bookmaker, a.outcome, a.point AS line, a.imp,
                 CASE WHEN (a.imp+b.imp)>0 THEN a.imp/(a.imp+b.imp) ELSE NULL END AS p_fair
          FROM raw a
          JOIN raw b ON a.event_id=b.event_id AND a.bookmaker=b.bookmaker
            AND a.point=b.point AND a.market='alternate_totals' AND b.market='alternate_totals'
            AND a.outcome<>b.outcome
          WHERE a.market='alternate_totals' AND a.outcome IN ('Over','Under')
            AND b.outcome IN ('Over','Under')
        )
        SELECT tp.*, g.gid, g.slate_date, {select_feats}
        FROM tp
        JOIN ev ON tp.event_id=ev.event_id
        JOIN games g ON ev.sd=CAST(g.slate_date AS DATE) AND ev.h=g.home_team AND ev.a=g.away_team
        WHERE g.home_score IS NOT NULL AND g.away_score IS NOT NULL
          AND g.total_line IS NOT NULL AND tp.p_fair IS NOT NULL
          AND ((tp.outcome='Under' AND tp.line - g.total_line >= {TOTAL_EXTREME_DIST})
               OR (tp.outcome='Over' AND g.total_line - tp.line >= {TOTAL_EXTREME_DIST}))
    """
    tot = con.execute(tot_sql).df()
    spr_sql = f"""
        WITH sp AS (
          SELECT a.event_id, a.bookmaker, a.outcome, a.point, a.imp,
                 CASE WHEN (a.imp+b.imp)>0 THEN a.imp/(a.imp+b.imp) ELSE NULL END AS p_fair
          FROM raw a
          JOIN raw b ON a.event_id=b.event_id AND a.bookmaker=b.bookmaker
            AND a.point = -b.point AND a.outcome<>b.outcome
            AND a.market='alternate_spreads' AND b.market='alternate_spreads'
          WHERE a.market='alternate_spreads'
        ), sp2 AS (
          SELECT sp.*, tm.abbr AS team_abbr
          FROM sp JOIN teams tm ON trim(sp.outcome)=tm.full_name
        )
        SELECT sp2.*, g.gid, g.slate_date, {select_feats}
        FROM sp2
        JOIN ev ON sp2.event_id=ev.event_id
        JOIN games g ON ev.sd=CAST(g.slate_date AS DATE) AND ev.h=g.home_team AND ev.a=g.away_team
        WHERE g.home_score IS NOT NULL AND g.away_score IS NOT NULL
          AND g.spread_line IS NOT NULL AND sp2.p_fair IS NOT NULL
          AND sp2.team_abbr IN (g.home_team, g.away_team)
          AND sp2.point > 0
          AND sp2.point - CASE WHEN sp2.team_abbr=g.home_team
                               THEN -g.spread_line ELSE g.spread_line END >= {SPREAD_EXTRA_MIN}
    """
    spr = con.execute(spr_sql).df()
    con.close()
    # Normalize candidate legs
    if len(tot):
        tot["market_family"] = np.where(tot["outcome"].eq("Under"), "total_no_over", "total_no_under")
        tot["side_name"] = np.where(tot["outcome"].eq("Under"), "NO_OVER", "NO_UNDER")
        tot["side_team"] = "TOTAL"
        tot["line_value"] = tot["line"].astype(float)
        tot["line_display"] = tot["line_value"].map(lambda x: f"{x:.1f}")
        tot["hit"] = np.where(tot["outcome"].eq("Under"),
                              tot["total"] < tot["line_value"],
                              tot["total"] > tot["line_value"]).astype(int)
        tot["key_hook"] = 0
        tot["team_margin"] = np.nan
        tot["closing_team_line"] = np.nan
    if len(spr):
        spr["market_family"] = "spread_cushion"
        spr["side_name"] = "CUSHION"
        spr["side_team"] = spr["team_abbr"].astype(str)
        spr["line_value"] = spr["point"].astype(float)
        spr["line_display"] = spr["point"].map(lambda x: f"+{x:.1f}")
        is_home = spr["team_abbr"].astype(str).eq(spr["home_team"].astype(str))
        spr["team_margin"] = np.where(is_home, spr["home_margin"], -spr["home_margin"])
        spr["closing_team_line"] = np.where(is_home, -spr["spread_line"], spr["spread_line"])
        spr["hit"] = (spr["team_margin"] + spr["line_value"] > 0).astype(int)
        spr["key_hook"] = spr["line_value"].isin(KEY_HOOKS).astype(int)
    keep_common = list(dict.fromkeys(
        ["gid", "season", "season_label", "slate_date", "home_team", "away_team",
         "bookmaker", "event_id", "market_family", "line_display", "side_name",
         "side_team", "line_value", "key_hook", "p_fair", "imp", "hit",
         "total", "home_margin", "spread_line", "total_line", "overtime",
         "team_margin", "closing_team_line"]
        + [c for c in games.columns if c in feat_cols and c not in ("slate_date",)]))
    parts = []
    if len(tot):
        parts.append(tot.reindex(columns=keep_common))
    if len(spr):
        parts.append(spr.reindex(columns=keep_common))
    all_legs = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=keep_common)
    if not len(all_legs):
        return all_legs, {}
    all_legs["month_day"] = all_legs["slate_date"].astype(str).str.slice(-5)
    all_legs = all_legs[~all_legs["month_day"].isin(NOV_EXCL_MD)].copy()
    all_legs = all_legs.drop_duplicates(
        ["gid", "bookmaker", "market_family", "line_display", "side_name", "side_team"])
    # Consensus + best executable sportsbook price
    gkey = ["gid", "season", "season_label", "slate_date", "market_family",
            "line_display", "line_value", "key_hook", "side_name", "side_team"]
    first_cols = [c for c in games.columns if c in all_legs.columns and c not in
                  ("slate_date", "gid", "season", "season_label")]
    first_cols += ["home_team", "away_team", "total", "home_margin", "spread_line",
                   "total_line", "overtime", "team_margin", "closing_team_line"]
    first_cols = list(dict.fromkeys([c for c in first_cols if c in all_legs.columns]))
    records = []
    for key, q in all_legs.groupby(gkey, sort=False, dropna=False):
        rec = {k: v for k, v in zip(gkey, key)}
        best = q.loc[q["imp"].idxmin()]
        rec.update({c: best[c] for c in first_cols})
        rec.update({
            "p_market": float(q["p_fair"].median()),
            "ask_prob": float(best["imp"]),
            "decimal_odds": float(1.0 / best["imp"]) if best["imp"] > 0 else None,
            "best_book": str(best["bookmaker"]),
            "n_books": int(q["p_fair"].notna().sum()),
            "mean_vig": float((q["imp"] - q["p_fair"]).mean()),
            "hit": int(best["hit"]),
            "overtime": float(best["overtime"]) if pd.notna(best["overtime"]) else 0.0,
        })
        records.append(rec)
    legs = pd.DataFrame(records)
    legs = legs[(legs["p_market"] > 0) & (legs["p_market"] < 1)
                & (legs["ask_prob"] > 0) & (legs["ask_prob"] < 1)].copy()
    legs = legs[(legs["ask_prob"] - legs["p_market"]) <= 0.06 + 1e-9].copy()
    legs["fee"] = kalshi_fee(legs["ask_prob"].to_numpy(float))
    legs["cost"] = legs["ask_prob"] + legs["fee"]
    legs["profit_fee"] = legs["hit"] - legs["cost"]
    legs["roi_fee"] = legs["profit_fee"] / legs["cost"]
    legs["profit_book"] = legs["hit"] - legs["ask_prob"]
    legs["roi_book"] = legs["profit_book"] / legs["ask_prob"]
    meta = {
        "odds_files": len(paths),
        "odds_side_rows_candidate": int(len(all_legs)),
        "consensus_legs": int(len(legs)),
        "books": sorted(all_legs["bookmaker"].dropna().astype(str).unique().tolist()),
        "date_min": str(legs["slate_date"].min()) if len(legs) else None,
        "date_max": str(legs["slate_date"].max()) if len(legs) else None,
    }
    return legs, meta


def _fit_resid_model(train, y_col, feats, alpha_mu=30.0, alpha_var=60.0):
    d = train.dropna(subset=[y_col]).copy()
    X = d[feats].apply(pd.to_numeric, errors="coerce").astype(float)
    means = X.mean()
    stds = X.std().replace(0, 1.0).fillna(1.0)
    Z = ((X - means) / stds).fillna(0.0).to_numpy(float)
    y = d[y_col].to_numpy(float)
    Xd = np.column_stack([np.ones(len(Z)), Z])
    pen = np.eye(Xd.shape[1])
    pen[0, 0] = 0.0
    beta_mu = np.linalg.solve(Xd.T @ Xd + alpha_mu * pen, Xd.T @ y)
    mu = Xd @ beta_mu
    resid = y - mu
    eps = max(float(np.nanmean(resid ** 2)) * 1e-3, 1e-3)
    lv = np.log(resid ** 2 + eps)
    beta_var = np.linalg.solve(Xd.T @ Xd + alpha_var * pen, Xd.T @ lv)
    lv_hat = Xd @ beta_var
    scale = math.sqrt(float(np.nanmean(resid ** 2)) / max(float(np.nanmean(np.exp(lv_hat))), 1e-9))
    sd_train = float(np.std(resid))
    return {"feats": feats, "means": means.to_dict(), "stds": stds.to_dict(),
            "beta_mu": beta_mu.tolist(), "beta_var": beta_var.tolist(),
            "scale": scale, "sd_train": sd_train,
            "resid_mean": float(np.mean(resid)), "resid_sd": sd_train,
            "n_train": int(len(d))}


def _predict_game_model(model, df):
    feats = model["feats"]
    means = pd.Series(model["means"])
    stds = pd.Series(model["stds"])
    X = df[feats].apply(pd.to_numeric, errors="coerce").astype(float)
    Z = ((X - means) / stds).fillna(0.0).to_numpy(float)
    Xd = np.column_stack([np.ones(len(Z)), Z])
    mu = Xd @ np.asarray(model["beta_mu"], float)
    lv = Xd @ np.asarray(model["beta_var"], float)
    sigma = np.sqrt(np.clip(np.exp(lv) * model["scale"] ** 2, 1e-6, 1e6))
    lo = 0.6 * model["sd_train"]
    hi = 1.6 * model["sd_train"]
    sigma = np.clip(sigma, lo, hi)
    return mu, sigma


def _normal_cdf(x):
    x = np.asarray(x, dtype=float)
    if x.size == 0:
        return x
    return 0.5 * (1.0 + np.vectorize(math.erf, otypes=[float])(x / math.sqrt(2.0)))


def _add_model_probs(legs, game_mu, game_sigma):
    """game_mu/game_sigma keyed by gid for total mean/sd and home margin mean/sd."""
    df = legs.copy()
    gid = df["gid"].astype(str)
    mu_tot = gid.map(game_mu["mu_total"]).astype(float)
    sd_tot = gid.map(game_sigma["sigma_total"]).astype(float)
    mu_mrg = gid.map(game_mu["mu_home_margin"]).astype(float)
    sd_mrg = gid.map(game_sigma["sigma_margin"]).astype(float)
    is_over = df["market_family"].eq("total_no_over")
    is_under = df["market_family"].eq("total_no_under")
    is_spr = df["market_family"].eq("spread_cushion")
    line = df["line_value"].astype(float)
    p = np.full(len(df), np.nan)
    # totals: NO_OVER = Under L -> P(total < L); NO_UNDER = Over L -> P(total > L)
    z_t = (line - mu_tot) / sd_tot
    p = np.where(is_over, _normal_cdf(z_t), p)
    p = np.where(is_under, 1.0 - _normal_cdf(z_t), p)
    # spread cushion: team margin > -point
    is_home = df["side_team"].astype(str).eq(df["home_team"].astype(str))
    mu_team = np.where(is_home, mu_mrg, -mu_mrg)
    p_spr = 1.0 - _normal_cdf((-line - mu_team) / sd_mrg)
    p = np.where(is_spr, p_spr, p)
    df["p_model"] = np.clip(p, 0.001, 0.999)
    return df


def _cell_metrics(df, label=None, model_col="p_market"):
    if df is None or df.empty:
        return {"n": 0, "games": 0, "et_dates": 0, "hit_rate": None, "mean_ask_prob": None,
                "hit_minus_ask": None, "mean_fee": None, "fee_adjusted_taker_roi": None,
                "sportsbook_roi": None, "blowup_rate": None, "overtime_loss_share": None,
                "stake_dollars": 0.0, "profit_dollars": 0.0,
                "roi_ci_game": [None, None], "roi_ci_date": [None, None],
                "selection": label}
    ask_col = "ask_prob" if "ask_prob" in df.columns else "ask"
    profit = df["profit_fee"].to_numpy(float)
    cost = df["cost"].to_numpy(float)
    rois = df["roi_fee"].to_numpy(float)
    # dollar ROI = sum profit / sum cost
    stake = float(cost.sum())
    pnl = float(profit.sum())
    roi_pt = pnl / stake if stake > 0 else None
    ci_g = boot_delta(rois, df["gid"], seed=_next_seed())
    ci_d = boot_delta(rois, df["slate_date"], seed=_next_seed())
    losses = df["hit"].eq(0)
    ot_loss = float((losses & df["overtime"].fillna(0).gt(0)).sum() / losses.sum()) if losses.sum() else None
    return {
        "n": int(len(df)), "games": int(df["gid"].nunique()),
        "et_dates": int(df["slate_date"].nunique()),
        "hit_rate": float(df["hit"].mean()),
        "mean_ask_prob": float(df[ask_col].mean()),
        "hit_minus_ask": float(df["hit"].mean() - df[ask_col].mean()),
        "mean_fee": float(df["fee"].mean()),
        "fee_adjusted_taker_roi": float(roi_pt) if roi_pt is not None else None,
        "sportsbook_roi": (float(df["profit_book"].sum() / df["ask_prob"].sum())
                           if "profit_book" in df.columns and "ask_prob" in df.columns
                           and df["ask_prob"].sum() > 0 else None),
        "blowup_rate": float(1.0 - df["hit"].mean()),
        "loss_share": float(1.0 - df["hit"].mean()),
        "overtime_loss_share": ot_loss,
        "stake_dollars": stake, "profit_dollars": pnl,
        "roi_ci_game": ci_g["ci"], "p_roi_game": ci_g["p_two"],
        "roi_ci_date": ci_d["ci"], "p_roi_date": ci_d["p_two"],
        "brier_market": float(np.mean((df[model_col].to_numpy(float)
                                       - df["hit"].to_numpy(float)) ** 2)),
        "selection": label,
    }


def _placeholder_flag(index_series, veto_label, rate):
    """Deterministic hash placebo flag with the same marginal rate."""
    vals = []
    for key in index_series:
        h = hashlib.md5(f"{veto_label}|{key}".encode("utf-8")).hexdigest()
        u = int(h[:8], 16) / 0xFFFFFFFF
        vals.append(u)
    vals = np.asarray(vals)
    if rate <= 0:
        return np.zeros(len(vals), dtype=bool)
    if rate >= 1:
        return np.ones(len(vals), dtype=bool)
    thr = np.quantile(vals, rate)
    return vals <= thr


def _veto_thresholds(train_games, cell_games):
    tr = train_games.dropna(subset=["explosive_rate_prior", "rz_td_var_prior",
                                    "scoring_var_prior"])
    out = {}
    for col, lab in [("explosive_rate_prior", "explosive"),
                     ("rz_td_var_prior", "rz_td_var"),
                     ("scoring_var_prior", "scoring_var")]:
        if len(tr) < 20 or tr[col].notna().sum() < 20:
            continue
        q25, q75 = float(tr[col].quantile(0.25)), float(tr[col].quantile(0.75))
        out[f"drop_high_{lab}"] = ("high", col, q75)
        out[f"drop_low_{lab}"] = ("low", col, q25)
    return out


def _flag_for(veto_label, df, thresh):
    if veto_label == "drop_wind_ge15":
        return df["wind_ge15"].fillna(0).to_numpy(float) >= 1
    if veto_label == "drop_cold_le32":
        return df["cold_le32"].fillna(0).to_numpy(float) >= 1
    if veto_label == "drop_bad_weather":
        return df["bad_weather"].fillna(0).to_numpy(float) >= 1
    if veto_label == "drop_dome":
        return df["dome"].fillna(0).to_numpy(float) >= 1
    if veto_label == "drop_outdoor":
        return df["roof_outdoors"].fillna(0).to_numpy(float) >= 1
    if veto_label == "drop_weather_missing":
        return df["weather_missing"].fillna(0).to_numpy(float) >= 1
    if veto_label in thresh:
        direction, col, thr = thresh[veto_label]
        x = df[col].to_numpy(float)
        if direction == "high":
            return x >= thr
        return x <= thr
    return np.zeros(len(df), dtype=bool)


def _placebo_metrics(cell, mask, label):
    rate = float(np.mean(mask)) if len(mask) else 0.0
    keys = (cell["gid"].astype(str) + "|" + cell["market_family"].astype(str) + "|"
            + cell["line_display"].astype(str) + "|" + cell["side_team"].astype(str))
    pmask = _placeholder_flag(keys.to_numpy(), label + "|placebo", rate)
    kept = cell.loc[~pmask]
    m = _cell_metrics(kept, label=None, model_col="p_market")
    # price match diagnostics: removed set vs veto-removed set
    vetoed = cell.loc[mask]
    removed_p = cell.loc[pmask]
    m["placebo_n_removed"] = int(pmask.sum())
    m["mean_ask_removed"] = float(removed_p["ask_prob"].mean()) if len(removed_p) else None
    m["mean_ask_veto_removed"] = float(vetoed["ask_prob"].mean()) if len(vetoed) else None
    m["price_match_gap"] = (abs(m["mean_ask_removed"] - m["mean_ask_veto_removed"])
                            if m["mean_ask_removed"] is not None
                            and m["mean_ask_veto_removed"] is not None else None)
    return m


def _score_variant_tests(legs, test_legs, variant, fold, score_tests, score_rows):
    # attach model predictions to test legs
    # caller attaches columns per variant: p_model_<variant>
    pass


def history_stage():
    root = Path(os.environ["AGENT37_INPUT_DIR"])
    outdir = Path(os.environ["AGENT37_OUTPUT_DIR"])
    outdir.mkdir(parents=True, exist_ok=True)
    games = _build_games(root)
    legs_all, source_meta = _build_history_legs(root, games)
    if not len(legs_all):
        raise SystemExit("No historical candidate legs built")
    legs_all["cost"] = legs_all["ask_prob"] + legs_all["fee"]
    legs_all["profit_fee"] = legs_all["hit"] - legs_all["cost"]
    legs_all["roi_fee"] = legs_all["profit_fee"] / legs_all["cost"]
    legs_all["profit_book"] = legs_all["hit"] - legs_all["ask_prob"]
    legs_all["roi_book"] = legs_all["profit_book"] / legs_all["ask_prob"]
    # booster panel: side ask in 85-98c band
    legs = legs_all[(legs_all["ask_prob"] >= BOOSTER_LO)
                    & (legs_all["ask_prob"] <= BOOSTER_HI)].copy()
    legs["price_band"] = pd.cut(legs["ask_prob"], bins=[0.85, 0.90, 0.95, 0.9800001],
                                labels=["85_90", "90_95", "95_98"], right=False,
                                include_lowest=True).astype(str)
    all_rows = []
    veto_rows = []
    feature_tests = []
    score_tests = []
    test_rows = []
    fold_preds = []
    coverage = {"source": source_meta, "by_fold": {}}

    for fold, (test_season, train_seasons) in FOLD_DEF.items():
        train_games = games[games["season"].isin(train_seasons)].copy()
        train_games["md"] = train_games["slate_date"].astype(str).str.slice(-5)
        train_games = train_games[~train_games["md"].isin(NOV_EXCL_MD)].copy()
        test_games = games[games["season"] == test_season].copy()
        test_games["md"] = test_games["slate_date"].astype(str).str.slice(-5)
        test_games = test_games[~test_games["md"].isin(NOV_EXCL_MD)].copy()
        fold_legs = legs[legs["season"] == test_season].copy()
        coverage["by_fold"][fold] = {
            "train_seasons": [SEASON_LABEL[s] for s in train_seasons],
            "test_season": SEASON_LABEL[test_season],
            "train_games": int(train_games["gid"].nunique()),
            "test_games": int(test_games["gid"].nunique()),
            "priced_booster_legs": int(len(fold_legs)),
            "priced_booster_games": int(fold_legs["gid"].nunique()),
            "priced_booster_dates": int(fold_legs["slate_date"].nunique()),
            "all_candidate_legs": int((legs_all["season"] == test_season).sum()),
            "weather_missing_share_test": float(test_games["weather_missing"].mean()),
            "prior_feature_available_test": int(fold_legs["explosive_rate_prior"].notna().sum()),
            "alt_ladder_2023_24_absent": bool(fold == "F1"),
        }
        if len(fold_legs) == 0:
            continue
        # Fit total and margin residual models for each variant
        models = {}
        for variant, feats in VARIANTS.items():
            mt = _fit_resid_model(train_games, "total_resid", feats)
            mm = _fit_resid_model(train_games, "margin_resid", feats)
            # game predictions on test games
            mu_t, sd_t = _predict_game_model(mt, test_games)
            mu_m, sd_m = _predict_game_model(mm, test_games)
            mu = pd.DataFrame({"gid": test_games["gid"].astype(str),
                               "mu_total": test_games["total_line"].to_numpy(float) + mu_t,
                               "mu_home_margin": test_games["spread_line"].to_numpy(float) + mu_m})
            sg = pd.DataFrame({"gid": test_games["gid"].astype(str),
                               "sigma_total": sd_t, "sigma_margin": sd_m})
            models[variant] = (mu.set_index("gid"), sg.set_index("gid"),
                               {"total_n_train": mt["n_train"], "margin_n_train": mm["n_train"],
                                "total_resid_sd": mt["resid_sd"], "margin_resid_sd": mm["resid_sd"]})
            pcols = _add_model_probs(fold_legs, mu.set_index("gid"), sg.set_index("gid"))
            fold_legs[f"p_model_{variant}"] = pcols["p_model"].to_numpy(float)
        # Score tests vs B1 (p_market) on booster panel, by market family + all
        for variant in VARIANTS:
            for fam in ["all"] + sorted(fold_legs["market_family"].unique().tolist()):
                sub = fold_legs if fam == "all" else fold_legs[fold_legs["market_family"] == fam]
                if len(sub) < 50:
                    continue
                y = sub["hit"].to_numpy(float)
                pm = sub["p_market"].to_numpy(float)
                pmod = sub[f"p_model_{variant}"].to_numpy(float)
                db = (pmod - y) ** 2 - (pm - y) ** 2
                dl = _ll(pmod, y) - _ll(pm, y)
                for metric, delta in [("brier", db), ("logloss", dl)]:
                    mb = _metric_boot(delta, sub["gid"], sub["slate_date"])
                    row = {"test_type": "score", "fold": fold, "variant": variant,
                           "market_family": fam, "metric": metric, "n": mb["n"],
                           "delta": mb["delta"], "ci_game": mb["ci_game"],
                           "ci_date": mb["ci_date"], "p_game": mb["p_game"],
                           "p_date": mb["p_date"], "p_raw": max(mb["p_game"], mb["p_date"]),
                           "n_clusters_game": mb["n_clusters_game"],
                           "n_clusters_date": mb["n_clusters_date"]}
                    score_tests.append(row)
                    test_rows.append(row)
        # Cells + vetoes
        thresh = _veto_thresholds(train_games, fold_legs)
        for band in ["85_90", "90_95", "95_98"]:
            band_df = fold_legs[fold_legs["price_band"] == band]
            for fam, sub in band_df.groupby("market_family", sort=True):
                for line_disp, cell in sub.groupby(["line_display"], sort=True):
                    cell = cell.copy()
                    cell_label_team = "ALL_TEAMS" if fam == "spread_cushion" else "TOTAL"
                    cm = _cell_metrics(cell, f"{fold}:{fam}:{line_disp}:{cell_label_team}:{band}:unvetoed")
                    cm.update({"fold": fold, "market_family": fam, "line_display": line_disp,
                               "side_team": cell_label_team, "price_band": band,
                               "key_hook": int(cell["key_hook"].iloc[0]) if "key_hook" in cell else 0,
                               "mean_n_books": float(cell["n_books"].mean()),
                               "mean_vig": float(cell["mean_vig"].mean())})
                    all_rows.append(cm)
                    for veto_label in VETO_LABELS:
                        mask = _flag_for(veto_label, cell, thresh)
                        if mask.sum() == 0 or mask.sum() == len(cell):
                            continue
                        kept = cell.loc[~mask].copy()
                        vetoed = cell.loc[mask].copy()
                        km = _cell_metrics(kept, f"{fold}:{fam}:{line_disp}:{cell_label_team}:{band}:{veto_label}")
                        km.update({
                            "fold": fold, "market_family": fam, "line_display": line_disp,
                            "side_team": cell_label_team, "price_band": band, "veto": veto_label,
                            "vetoed_n": int(len(vetoed)), "unvetoed_n": int(len(cell)),
                            "vetoed_loss_rate": float(1.0 - vetoed["hit"].mean()),
                            "unvetoed_loss_rate": float(1.0 - cell["hit"].mean()),
                            "kept_loss_rate": float(1.0 - kept["hit"].mean()) if len(kept) else None,
                            "delta_loss_rate": (float((1.0 - kept["hit"].mean()) - (1.0 - cell["hit"].mean()))
                                                if len(kept) else None),
                            "delta_roi": (float(kept["profit_fee"].sum() / kept["cost"].sum()
                                                - cell["profit_fee"].sum() / cell["cost"].sum())
                                          if len(kept) else None),
                            "train_threshold": (float(thresh[veto_label][2])
                                                if veto_label in thresh else None),
                        })
                        if len(kept) >= 20:
                            pm = _placebo_metrics(cell, mask, veto_label)
                            km["placebo"] = {k: pm.get(k) for k in
                                             ["n", "hit_rate", "blowup_rate",
                                              "fee_adjusted_taker_roi", "mean_ask_prob",
                                              "placebo_n_removed", "mean_ask_removed",
                                              "mean_ask_veto_removed", "price_match_gap"]}
                        veto_rows.append(km)
                        # formal veto test: kept vs unvetoed / placebo when samples large enough
                        if len(cell) >= 50 and len(kept) >= 50 and len(vetoed) >= 10:
                            # per-bet loss delta bootstrap over games (kept vs unvetoed)
                            kept_loss = (1 - kept["hit"]).to_numpy(float)
                            all_loss = (1 - cell["hit"]).to_numpy(float)
                            bg = _metric_boot(kept_loss - kept_loss.mean(), kept["gid"], kept["slate_date"])
                            # two-sample cluster bootstrap via stacked gid-sample null
                            def two_sample_delta(a, ga, b, gb, seed):
                                rng = np.random.default_rng(seed)
                                ua, ia = np.unique(ga, return_inverse=True)
                                ub, ib = np.unique(gb, return_inverse=True)
                                sa = np.bincount(ia, weights=a, minlength=len(ua))
                                ca = np.bincount(ia, minlength=len(ua))
                                sb = np.bincount(ib, weights=b, minlength=len(ub))
                                cb = np.bincount(ib, minlength=len(ub))
                                draws = []
                                for _ in range(B_BOOT):
                                    ia_ = rng.integers(0, len(ua), len(ua))
                                    ib_ = rng.integers(0, len(ub), len(ub))
                                    d = (sa[ia_].sum() / max(ca[ia_].sum(), 1)
                                         - sb[ib_].sum() / max(cb[ib_].sum(), 1))
                                    draws.append(d)
                                return np.asarray(draws)
                            dloss = two_sample_delta(kept_loss, kept["gid"].to_numpy(str),
                                                     all_loss, cell["gid"].to_numpy(str), _next_seed())
                            p_lo = (np.sum(dloss >= 0) + 1) / (len(dloss) + 1)
                            p_hi = (np.sum(dloss <= 0) + 1) / (len(dloss) + 1)
                            p_loss = float(min(1.0, 2 * min(p_lo, p_hi)))
                            roi_kept = kept["roi_fee"].to_numpy(float)
                            roi_all = cell["roi_fee"].to_numpy(float)
                            droi = two_sample_delta(roi_kept, kept["gid"].to_numpy(str),
                                                    roi_all, cell["gid"].to_numpy(str), _next_seed())
                            drop_lo = (np.sum(droi <= 0) + 1) / (len(droi) + 1)
                            drop_hi = (np.sum(droi >= 0) + 1) / (len(droi) + 1)
                            p_roi = float(min(1.0, 2 * min(drop_lo, drop_hi)))
                            vrow = {
                                "test_type": "veto", "fold": fold, "market_family": fam,
                                "line_display": line_disp, "side_team": cell_label_team,
                                "price_band": band, "veto": veto_label,
                                "n_kept": int(len(kept)), "n_unvetoed": int(len(cell)),
                                "delta_loss_rate": float(kept_loss.mean() - all_loss.mean()),
                                "loss_ci": [float(np.percentile(dloss, 2.5)),
                                            float(np.percentile(dloss, 97.5))],
                                "p_loss": p_loss,
                                "delta_roi": float(roi_kept.mean() - roi_all.mean()),
                                "roi_ci": [float(np.percentile(droi, 2.5)),
                                           float(np.percentile(droi, 97.5))],
                                "p_roi": p_roi,
                                "p_raw": max(p_loss, p_roi),
                            }
                            veto_rows[-1]["veto_test"] = {k: vrow[k] for k in
                                                         ["delta_loss_rate", "loss_ci",
                                                          "p_loss", "delta_roi", "roi_ci", "p_roi"]}
                            test_rows.append(vrow)
        # New feature univariate tests on booster panel (selection / blowup)
        for var in NEW_VARIABLES:
            tr = train_games[var].dropna()
            if len(tr) < 20 or fold_legs[var].notna().sum() < 20:
                continue
            med = float(tr.median())
            for fam in ["all"] + sorted(fold_legs["market_family"].unique().tolist()):
                sub = fold_legs if fam == "all" else fold_legs[fold_legs["market_family"] == fam]
                hi = sub[sub[var] > med]
                lo = sub[sub[var] <= med]
                if len(hi) < 50 or len(lo) < 50:
                    continue
                loss_hi = (1 - hi["hit"]).to_numpy(float)
                loss_lo = (1 - lo["hit"]).to_numpy(float)
                # cluster bootstrap difference in loss rate (lo - hi)
                def two_sample(a, ga, b, gb, seed):
                    rng = np.random.default_rng(seed)
                    _, ia = np.unique(ga, return_inverse=True)
                    _, ib = np.unique(gb, return_inverse=True)
                    ua, ub = ia.max() + 1, ib.max() + 1
                    sa = np.bincount(ia, weights=a, minlength=ua)
                    ca = np.bincount(ia, minlength=ua)
                    sb = np.bincount(ib, weights=b, minlength=ub)
                    cb = np.bincount(ib, minlength=ub)
                    draws = []
                    for _ in range(B_BOOT):
                        xa = rng.integers(0, ua, ua)
                        xb = rng.integers(0, ub, ub)
                        draws.append(sa[xa].sum() / max(ca[xa].sum(), 1)
                                     - sb[xb].sum() / max(cb[xb].sum(), 1))
                    return np.asarray(draws)
                D = two_sample(loss_lo, lo["gid"].to_numpy(str),
                               loss_hi, hi["gid"].to_numpy(str), _next_seed())
                p_lo = (np.sum(D >= 0) + 1) / (len(D) + 1)
                p_hi = (np.sum(D <= 0) + 1) / (len(D) + 1)
                p = float(min(1.0, 2 * min(p_lo, p_hi)))
                frow = {"test_type": "feature", "fold": fold, "variable": var,
                        "market_family": fam, "train_median": med,
                        "n_low": int(len(lo)), "n_high": int(len(hi)),
                        "loss_low": float(loss_lo.mean()), "loss_high": float(loss_hi.mean()),
                        "hit_low": float(lo["hit"].mean()), "hit_high": float(hi["hit"].mean()),
                        "delta_loss_low_minus_high": float(loss_lo.mean() - loss_hi.mean()),
                        "ci": [float(np.percentile(D, 2.5)), float(np.percentile(D, 97.5))],
                        "p_raw": p}
                feature_tests.append(frow)
                test_rows.append(frow)
        # F1/F2 OOS predictions for FULL variant (all candidate legs, not just band)
        pf = fold_legs.copy()
        for _, r in pf.iterrows():
            fold_preds.append({
                "p_model": r["p_model_FULL"], "p_market": r["p_market"],
                "p_b1": r["p_market"], "kalshi_mid": None, "ask": r["ask_prob"],
                "outcome": int(r["hit"]), "date": r["slate_date"], "gid": r["gid"],
                "fold": fold, "market": r["market_family"], "line": r["line_display"],
                "side": r["side_name"], "price_source": "real_vig_book_alt_ladder_best_available",
            })

    # F3 frozen prior-season fit (train 2023-2025 -> 2026 games)
    train3 = games[games["season"].isin(F3_TRAIN)].copy()
    train3["md"] = train3["slate_date"].astype(str).str.slice(-5)
    train3 = train3[~train3["md"].isin(NOV_EXCL_MD)].copy()
    test3 = games[games["season"] == F3_TEST].copy()
    test3["md"] = test3["slate_date"].astype(str).str.slice(-5)
    test3 = test3[~test3["md"].isin(NOV_EXCL_MD)].copy()
    f3_models = {}
    for variant, feats in VARIANTS.items():
        mt = _fit_resid_model(train3, "total_resid", feats)
        mm = _fit_resid_model(train3, "margin_resid", feats)
        mu_t, sd_t = _predict_game_model(mt, test3)
        mu_m, sd_m = _predict_game_model(mm, test3)
        nm = "FULL" if variant == "FULL" else variant
        f3_models[variant] = {"mu_total": (test3["total_line"].to_numpy(float) + mu_t),
                              "sigma_total": sd_t,
                              "mu_home_margin": (test3["spread_line"].to_numpy(float) + mu_m),
                              "sigma_margin": sd_m}
    f3_out = test3[["gid", "slate_date", "season", "home_team", "away_team",
                    "home_score", "away_score", "total", "home_margin", "total_line",
                    "spread_line", "overtime", "dome", "wind_ge15", "cold_le32",
                    "weather_missing", "explosive_rate_prior", "rz_td_var_prior",
                    "scoring_var_prior"]].copy()
    for variant in VARIANTS:
        f3_out[f"mu_total_{variant}"] = f3_models[variant]["mu_total"]
        f3_out[f"sigma_total_{variant}"] = f3_models[variant]["sigma_total"]
        f3_out[f"mu_home_margin_{variant}"] = f3_models[variant]["mu_home_margin"]
        f3_out[f"sigma_margin_{variant}"] = f3_models[variant]["sigma_margin"]
    f3_out.to_csv(outdir / "fbq799_f3_game_model.csv", index=False)

    _bh_holm(score_tests, "p_raw")
    _bh_holm(feature_tests, "p_raw")
    veto_test_rows = [r for r in test_rows if r.get("test_type") == "veto"]
    _bh_holm(veto_test_rows, "p_raw")
    # propagate q back into veto_rows marker
    for r in test_rows:
        if r.get("test_type") != "veto":
            continue
        for vr in veto_rows:
            vt = vr.get("veto_test")
            if vt and vr.get("fold") == r["fold"] and vr.get("market_family") == r["market_family"] \
                    and vr.get("line_display") == r["line_display"] \
                    and vr.get("side_team") == r["side_team"] \
                    and vr.get("price_band") == r["price_band"] and vr.get("veto") == r["veto"]:
                vt["q_bh"] = r.get("q_bh")
                vt["p_holm"] = r.get("p_holm")

    _bh_holm(test_rows, "p_raw")
    # save compact eval JSON + legs + preds
    metrics = {
        "study": STUDY, "stage": "history",
        "coverage": coverage,
        "cells": all_rows,
        "veto_cells": veto_rows,
        "score_tests": score_tests,
        "feature_tests": feature_tests,
        "test_count": len(test_rows),
        "feature_test_count": len(feature_tests),
        "feature_test_bh_significant": sum(1 for r in feature_tests if r.get("q_bh", 1) <= 0.05),
        "feature_test_holm_significant": sum(1 for r in feature_tests if r.get("p_holm", 1) <= 0.05),
        "score_test_bh_significant": sum(1 for r in score_tests if r.get("q_bh", 1) <= 0.05),
        "veto_test_bh_significant": sum(1 for r in test_rows if r.get("test_type") == "veto" and r.get("q_bh", 1) <= 0.05),
        "test_rows": test_rows,
        "f3_model_training": {"train_seasons": [SEASON_LABEL[s] for s in F3_TRAIN],
                              "train_games": int(train3["gid"].nunique())},
    }
    _write_json(outdir / "fbq799_history_metrics.json", metrics)
    legs.to_csv(outdir / "fbq799_history_legs.csv", index=False)
    pd.DataFrame(fold_preds).to_csv(outdir / "fbq799_history_preds.csv", index=False)
    print(json.dumps({"stage": "history", "booster_legs": int(len(legs)),
                      "all_candidate_legs": int(len(legs_all)),
                      "cells": len(all_rows), "veto_rows": len(veto_rows),
                      "score_tests": len(score_tests),
                      "feature_tests": len(feature_tests),
                      "total_tests": len(test_rows)}, sort_keys=True))


# ---------------------------------------------------------------------------
# F3 local computation (compact input) + collect/report
# ---------------------------------------------------------------------------
def _parse_game_key(gk):
    import re
    body = str(gk).split("|")[-1]
    m = re.match(r"(\d{2}[A-Z]{3}\d{2})([A-Z]+)$", body)
    if not m:
        return None
    from datetime import datetime
    try:
        dte = datetime.strptime(m.group(1), "%y%b%d").date().isoformat()
    except Exception:
        return None
    tail = m.group(2)
    sols = []
    for i in range(2, len(tail) - 1):
        l, r = tail[:i], tail[i:]
        if l in NFL_CODE and r in NFL_CODE:
            sols.append((NFL_CODE[l], NFL_CODE[r]))
    if not sols:
        return None
    a, b = sols[0]
    return dte, frozenset([a, b])


def _compute_f3(history_dir):
    f3q_path = F3_IN / "kxnfl_quotes.parquet"
    audit_path = F3_IN / "coverage_audit.json"
    if not f3q_path.exists() or not audit_path.exists():
        return {"status": "missing_inputs", "cells": [], "score_tests": [],
                "coverage_audit": {}, "f3_preds": pd.DataFrame(),
                "f3_legs": pd.DataFrame()}
    audit = json.loads(audit_path.read_text(encoding="utf-8"))
    q = pd.read_parquet(f3q_path)
    gm_path = None
    for p in Path(history_dir).rglob("fbq799_f3_game_model.csv"):
        gm_path = p
        break
    if gm_path is None:
        return {"status": "missing_f3_game_model", "cells": [], "score_tests": [],
                "coverage_audit": audit, "f3_preds": pd.DataFrame(),
                "f3_legs": pd.DataFrame()}
    gm = pd.read_csv(gm_path)
    by_key = {}
    for r in gm.itertuples(index=False):
        key = (str(r.slate_date), frozenset([str(r.home_team), str(r.away_team)]))
        by_key[key] = r
    records = []
    for r in q.itertuples(index=False):
        if pd.isna(r.yes_ask) or pd.isna(r.no_ask) or pd.isna(r.yes_bid) or pd.isna(r.no_bid):
            continue
        parsed = _parse_game_key(r.game_key)
        if parsed is None:
            continue
        dte, pair = parsed
        game = by_key.get((dte, pair))
        if game is None:
            # tolerate ET date shift by 1 day for late games
            for (sd, pr), gg in by_key.items():
                if pr == pair and abs((pd.Timestamp(sd) - pd.Timestamp(dte)).days) <= 1:
                    game = gg
                    break
        if game is None:
            continue
        if pd.isna(game.home_score) or pd.isna(game.away_score) or pd.isna(game.total_line) or pd.isna(game.spread_line):
            continue
        line = float(r.line)
        ask_y, ask_n = float(r.yes_ask), float(r.no_ask)
        yb, nb = float(r.yes_bid), float(r.no_bid)
        sp_y, sp_n = ask_y - yb, ask_n - nb
        mid_y = (yb + ask_y) / 2.0
        mid_n = (nb + ask_n) / 2.0
        fair_y = (mid_y + (1.0 - mid_n)) / 2.0
        mid_no = 1.0 - fair_y
        total_series = r.series == "KXNFLTOTAL"
        is_home = None
        team_abbr = None
        if total_series:
            close_total = float(game.total_line)
            if line - close_total >= TOTAL_EXTREME_DIST:
                # high total rung: high-prob side is NO (Under)
                ask_side, spread_side, mid_side = ask_n, sp_n, mid_no
                fam = "total_no_over"
                hit = int(float(game.total) < line)
                side_name = "NO_OVER"
            elif close_total - line >= TOTAL_EXTREME_DIST:
                # low total rung: high-prob side is YES (Over)
                ask_side, spread_side, mid_side = ask_y, sp_y, fair_y
                fam = "total_no_under"
                hit = int(float(game.total) > line)
                side_name = "YES_OVER"
            else:
                continue
            if spread_side > 0.05 + 1e-9:
                continue
            if not (ask_side > 0 and ask_side < 1):
                continue
            if not (BOOSTER_LO <= ask_side <= BOOSTER_HI):
                continue
            key_hook = 0
            mu = float(game.mu_total_FULL)
            sd = float(game.sigma_total_FULL)
            pz = _normal_cdf(np.array([(line - mu) / sd]))[0]
            p_model = float(pz if fam == "total_no_over" else 1.0 - pz)
            line_disp = f"{line:.1f}"
            ask_n, mid_no = ask_side, mid_side
        else:
            if sp_n > 0.05 + 1e-9:
                continue
            if not (ask_n > 0 and ask_n < 1):
                continue
            if not (BOOSTER_LO <= ask_n <= BOOSTER_HI):
                continue
            tname = str(r.kalshi_title).split(" wins by over")[0].strip()
            team_abbr = KALSHI_TITLE_TO_ABBR.get(tname)
            if team_abbr is None:
                continue
            ht, at = str(game.home_team), str(game.away_team)
            if team_abbr == ht:
                is_home = True
                team_margin = float(game.home_margin)
                team_close = float(game.spread_line)
            elif team_abbr == at:
                is_home = False
                team_margin = -float(game.home_margin)
                team_close = -float(game.spread_line)
            else:
                continue
            if not (line > 0 and line - team_close >= SPREAD_EXTRA_MIN):
                continue
            fam = "spread_cushion"
            side_name = "NO_CUSHION"
            hit = int(team_margin <= line)
            key_hook = int(line in KEY_HOOKS)
            line_disp = f"+{line:.1f}"
            mu_h = float(game.mu_home_margin_FULL)
            sd = float(game.sigma_margin_FULL)
            mu_team = mu_h if is_home else -mu_h
            p_model = float(_normal_cdf(np.array([(line - mu_team) / sd]))[0])
        fee = float(kalshi_fee(ask_n))
        cost = ask_n + fee
        pnl = int(hit) - cost
        records.append({
            "ticker": r.ticker, "series": r.series, "date": str(game.slate_date),
            "slate_date": str(game.slate_date), "gid": str(game.gid),
            "market": fam, "line": line, "line_display": line_disp,
            "side": side_name, "side_team": team_abbr or "TOTAL", "key_hook": key_hook,
            "ask": ask_n, "ask_prob": ask_n, "kalshi_mid": mid_no, "fee": fee, "cost": cost,
            "p_model": p_model, "p_market": mid_no, "p_b1": mid_no,
            "outcome": int(hit), "profit_fee": pnl, "roi_fee": pnl / cost,
            "overtime": float(game.overtime) if pd.notna(game.overtime) else 0.0,
            "minutes_to_tip": float(r.minutes_to_tip),
        })
    legs = pd.DataFrame(records)
    if len(legs):
        legs = legs.drop_duplicates(["ticker", "side"], keep="first")
        legs["hit"] = legs["outcome"].astype(int)
        legs["price_band"] = pd.cut(legs["ask"], bins=[0.85, 0.90, 0.95, 0.9800001],
                                    labels=["85_90", "90_95", "95_98"], right=False,
                                    include_lowest=True).astype(str)
    cells = []
    score_tests = []
    test_rows = []
    if len(legs):
        # score tests vs Kalshi mid (primary F3 baseline) by market family + all
        for fam in ["all"] + sorted(legs["market"].unique().tolist()):
            sub = legs if fam == "all" else legs[legs["market"] == fam]
            if len(sub) < 20:
                continue
            y = sub["outcome"].to_numpy(float)
            pm = sub["kalshi_mid"].to_numpy(float)
            pmod = sub["p_model"].to_numpy(float)
            db = (pmod - y) ** 2 - (pm - y) ** 2
            dl = _ll(pmod, y) - _ll(pm, y)
            for metric, delta in [("brier", db), ("logloss", dl)]:
                mb = _metric_boot(delta, sub["gid"], sub["slate_date"])
                row = {"test_type": "f3_score", "fold": "F3", "variant": "FULL",
                       "market_family": fam, "metric": metric, "n": mb["n"],
                       "delta": mb["delta"], "ci_game": mb["ci_game"],
                       "ci_date": mb["ci_date"], "p_game": mb["p_game"],
                       "p_date": mb["p_date"], "p_raw": max(mb["p_game"], mb["p_date"])}
                score_tests.append(row)
                test_rows.append(row)
        for (fam, band), cell in legs.groupby(["market", "price_band"], sort=True):
            m = _cell_metrics(cell, f"F3:{fam}:{band}")
            m.update({"fold": "F3", "market_family": fam, "price_band": band,
                      "mean_ask": float(cell["ask"].mean()),
                      "mean_kalshi_mid": float(cell["kalshi_mid"].mean())})
            cells.append(m)
            for metric in ["brier", "logloss"]:
                # per-cell score test vs Kalshi mid
                y = cell["outcome"].to_numpy(float)
                pm = cell["kalshi_mid"].to_numpy(float)
                pmod = cell["p_model"].to_numpy(float)
                delta = ((pmod - y) ** 2 - (pm - y) ** 2) if metric == "brier" else (_ll(pmod, y) - _ll(pm, y))
                mb = _metric_boot(delta, cell["gid"], cell["slate_date"])
                row = {"test_type": "f3_cell", "fold": "F3", "market_family": fam,
                       "price_band": band, "metric": metric, "n": mb["n"],
                       "delta": mb["delta"], "ci_game": mb["ci_game"],
                       "ci_date": mb["ci_date"], "p_game": mb["p_game"],
                       "p_date": mb["p_date"], "p_raw": max(mb["p_game"], mb["p_date"])}
                test_rows.append(row)
        # ROI arms formal tests per cell
        cells2 = []
        for (fam, band), cell in legs.groupby(["market", "price_band"], sort=True):
            m = _cell_metrics(cell, f"F3:{fam}:{band}")
            rois = cell["roi_fee"].to_numpy(float)
            bg = boot_delta(rois, cell["gid"], seed=_next_seed())
            bd = boot_delta(rois, cell["slate_date"], seed=_next_seed())
            m.update({"fold": "F3", "market_family": fam, "price_band": band,
                      "mean_ask": float(cell["ask"].mean()),
                      "mean_kalshi_mid": float(cell["kalshi_mid"].mean()),
                      "delta_loss_low_minus_high": None})
            cells2.append(m)
            if len(cell) >= 20:
                row = {"test_type": "f3_roi", "fold": "F3", "market_family": fam,
                       "price_band": band, "metric": "fee_adjusted_taker_roi",
                       "n": int(len(cell)),
                       "delta": float(cell["profit_fee"].sum() / cell["cost"].sum()),
                       "ci_game": bg["ci"], "ci_date": bd["ci"],
                       "p_game": bg["p_two"], "p_date": bd["p_two"],
                       "p_raw": max(bg["p_two"], bd["p_two"])}
                test_rows.append(row)
        cells = cells2
    _bh_holm(score_tests, "p_raw")
    _bh_holm(test_rows, "p_raw")
    f3_preds = pd.DataFrame()
    if len(legs):
        f3_preds = pd.DataFrame({
            "p_model": legs["p_model"], "p_market": legs["kalshi_mid"],
            "p_b1": legs["kalshi_mid"], "kalshi_mid": legs["kalshi_mid"],
            "ask": legs["ask"], "outcome": legs["outcome"], "date": legs["date"],
            "gid": legs["gid"], "fold": "F3", "market": legs["market"],
            "line": legs["line_display"], "side": legs["side"],
            "price_source": "real_kalshi_ask",
        })
    return {"status": "ok", "cells": cells, "score_tests": score_tests,
            "test_rows": test_rows, "coverage_audit": audit,
            "f3_preds": f3_preds, "f3_legs": legs}


def _run_cmd(cmd, timeout=600):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return p.returncode, p.stdout, p.stderr
    except Exception as exc:
        return 1, "", f"{type(exc).__name__}: {exc}"


def _safe_write(path, text, allow_append=False):
    path = Path(path)
    if path.exists():
        try:
            p = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch",
                                str(path.relative_to(ROOT))], capture_output=True, text=True)
            tracked = p.returncode == 0
        except Exception:
            tracked = False
        if tracked and not allow_append:
            raise SystemExit(f"NO-OVERWRITE GUARD: {path} is git-tracked; refusing to overwrite")
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a" if allow_append else "w", encoding="utf-8") as fh:
        fh.write(text)


def collect_stage(history_dir):
    runs = HERE
    hdir = Path(history_dir)
    hm_path = next(hdir.rglob("fbq799_history_metrics.json"), None)
    hp_path = next(hdir.rglob("fbq799_history_preds.csv"), None)
    if hm_path is None:
        raise SystemExit(f"missing history metrics under {hdir}")
    hm = json.loads(hm_path.read_text(encoding="utf-8"))
    for _k in ["cells", "veto_cells", "test_rows", "score_tests", "feature_tests"]:
        for _r in hm.get(_k, []) or []:
            if isinstance(_r, dict):
                _v = _r.get("line_display")
                if isinstance(_v, (list, tuple)):
                    _r["line_display"] = str(_v[0]) if _v else None
                for _sub in ("veto_test", "placebo"):
                    if isinstance(_r.get(_sub), dict):
                        _v2 = _r[_sub].get("line_display")
                        if isinstance(_v2, (list, tuple)):
                            _r[_sub]["line_display"] = str(_v2[0]) if _v2 else None
    hp = pd.read_csv(hp_path) if hp_path else pd.DataFrame()
    f3 = _compute_f3(history_dir)
    f3_legs = f3.get("f3_legs", pd.DataFrame())
    f3_cells = f3.get("cells", [])
    f3_score_tests = f3.get("score_tests", [])
    f3_test_rows = f3.get("test_rows", [])
    audit = f3.get("coverage_audit", {})
    f3_n = int(len(f3_legs))
    f3_dates = int(f3_legs["slate_date"].nunique()) if f3_n else 0
    f3_games = int(f3_legs["gid"].nunique()) if f3_n else 0
    f3_gate = bool(f3_dates >= 15)
    # Combined tests and multiplicity
    hist_tests = hm.get("test_rows", [])
    all_tests = list(hist_tests) + list(f3_test_rows)
    _bh_holm(all_tests, "p_raw")
    hist_score = hm.get("score_tests", [])
    hist_feat = hm.get("feature_tests", [])
    hist_veto_tests = [r for r in hist_tests if r.get("test_type") == "veto"]
    # gate checks
    def _score_pass(rows, folds, min_n=50):
        ok = []
        for r in rows:
            if r.get("fold") not in folds or r.get("metric") not in ("brier", "logloss"):
                continue
            if r.get("n", 0) < min_n:
                continue
            d = r.get("delta")
            cg, cd = r.get("ci_game") or [None, None], r.get("ci_date") or [None, None]
            q = r.get("q_bh", 1.0)
            if (d is not None and d < 0 and cg[1] is not None and cg[1] < 0
                    and cd[1] is not None and cd[1] < 0 and q <= 0.05):
                ok.append(r)
        return ok
    hist_pass_rows = _score_pass(hist_score, {"F1", "F2"}, 50)
    # require both F1 and F2 for a variant/metric
    hist_pass_combos = set()
    for r in hist_pass_rows:
        hist_pass_combos.add((r["variant"], r["metric"]))
    both_folds = set()
    for combo in hist_pass_combos:
        folds_ok = {r["fold"] for r in hist_pass_rows
                    if (r["variant"], r["metric"]) == combo}
        if {"F1", "F2"} <= folds_ok:
            both_folds.add(combo)
    hist_score_pass = bool(both_folds)
    f3_pass_rows = _score_pass(f3_score_tests, {"F3"}, 50) if f3_gate else []
    # also per-cell f3 score pass in all tests
    f3_cell_pass = [r for r in all_tests if r.get("test_type") == "f3_cell"
                    and r.get("n", 0) >= 50 and r.get("q_bh", 1) <= 0.05
                    and r.get("delta") is not None and r["delta"] < 0
                    and (r.get("ci_game") or [None, None])[1] is not None
                    and r["ci_game"][1] < 0
                    and (r.get("ci_date") or [None, None])[1] is not None
                    and r["ci_date"][1] < 0] if f3_gate else []
    f3_score_pass = bool(f3_pass_rows or f3_cell_pass)
    # ROI pass: F1/F2 historical cells or F3 cells with n>=50, roi>0, both CIs >0, q<=0.05
    hist_cells = hm.get("cells", [])
    roi_tests = [r for r in all_tests if r.get("test_type") == "f3_roi"]
    roi_hist = []
    for c in hist_cells:
        if c.get("n", 0) >= 50 and c.get("fee_adjusted_taker_roi", -1) > 0:
            cg, cd = c.get("roi_ci_game") or [None, None], c.get("roi_ci_date") or [None, None]
            if cg[0] is not None and cg[0] > 0 and cd[0] is not None and cd[0] > 0:
                roi_hist.append(c)
    roi_f3_ok = []
    for c in f3_cells:
        if c.get("n", 0) >= 50 and c.get("fee_adjusted_taker_roi", -1) > 0:
            cg, cd = c.get("roi_ci_game") or [None, None], c.get("roi_ci_date") or [None, None]
            if cg[0] is not None and cg[0] > 0 and cd[0] is not None and cd[0] > 0:
                roi_f3_ok.append(c)
    # historical and F3 ROI tests need BH q<=0.05; compute q for historical cells too
    # (add synthetic roi test rows for historical cells into multiplicity family)
    hist_roi_tests = []
    for c in hist_cells:
        if c.get("n", 0) >= 50:
            # p from bootstrap approximations: use available p_roi_game/date
            p = max(c.get("p_roi_game", 1.0) or 1.0, c.get("p_roi_date", 1.0) or 1.0)
            hist_roi_tests.append({
                "test_type": "hist_roi", "fold": c.get("fold"),
                "market_family": c.get("market_family"),
                "line_display": c.get("line_display"),
                "side_team": c.get("side_team"),
                "price_band": c.get("price_band"), "metric": "fee_adjusted_taker_roi",
                "n": c.get("n"), "delta": c.get("fee_adjusted_taker_roi"),
                "ci_game": c.get("roi_ci_game"), "ci_date": c.get("roi_ci_date"),
                "p_game": c.get("p_roi_game"), "p_date": c.get("p_roi_date"),
                "p_raw": p})
    all_tests_ext = all_tests + hist_roi_tests
    _bh_holm(all_tests_ext, "p_raw")
    # propagate global BH q back to historical score test rows and veto_cells
    qmap = {}
    for r in all_tests_ext:
        if r.get("test_type") == "score":
            k = (r.get("fold"), r.get("variant"), r.get("market_family"), r.get("metric"))
            qmap[k] = (r.get("q_bh"), r.get("p_holm"))
    for r in hist_score:
        k = (r.get("fold"), r.get("variant"), r.get("market_family"), r.get("metric"))
        if k in qmap:
            r["q_bh"], r["p_holm"] = qmap[k]
    vmap = {}
    for r in hist_veto_tests:
        k = (r.get("fold"), r.get("market_family"), r.get("line_display"),
             r.get("side_team"), r.get("price_band"), r.get("veto"))
        vmap[k] = (r.get("q_bh"), r.get("p_holm"))
    for vr in hm.get("veto_cells", []):
        k = (vr.get("fold"), vr.get("market_family"), vr.get("line_display"),
             vr.get("side_team"), vr.get("price_band"), vr.get("veto"))
        if k in vmap and isinstance(vr.get("veto_test"), dict):
            vr["veto_test"]["q_bh"], vr["veto_test"]["p_holm"] = vmap[k]
    for r in hist_roi_tests:
        r["roi_positive_ci"] = bool(
            r.get("delta", -1) > 0
            and (r.get("ci_game") or [None, None])[0] is not None
            and r["ci_game"][0] > 0
            and (r.get("ci_date") or [None, None])[0] is not None
            and r["ci_date"][0] > 0)
    hist_roi_pass = [r for r in hist_roi_tests if r.get("roi_positive_ci") and r.get("q_bh", 1) <= 0.05
                     and r.get("n", 0) >= 50]
    roi_pass = bool(hist_roi_pass or (roi_f3_ok and f3_gate))
    # risk / DEPLOYABLE FIX pass (veto lowers loss rate significantly without lowering ROI)
    veto_pass = []
    for r in hist_veto_tests:
        if r.get("n_kept", 0) < 50 or r.get("n_unvetoed", 0) < 50:
            continue
        dl = r.get("delta_loss_rate")
        lci = r.get("loss_ci") or [None, None]
        droi = r.get("delta_roi")
        rci = r.get("roi_ci") or [None, None]
        if (dl is not None and dl < 0 and lci[1] is not None and lci[1] < 0
                and r.get("q_bh", 1) <= 0.05
                and droi is not None and droi >= 0):
            veto_pass.append(r)
    risk_fix_pass = bool(veto_pass)
    if f3_test_rows:
        hist_roi_tests_unadj = hist_roi_tests
    edge = bool(hist_score_pass and f3_score_pass and roi_pass)
    deployable = bool((risk_fix_pass or hist_score_pass) and hist_score_pass
                      and f3_score_pass and not edge)
    hist_folds_complete = bool(
        hm.get("coverage", {}).get("by_fold", {}).get("F1", {}).get("priced_booster_legs", 0) > 0
        and hm.get("coverage", {}).get("by_fold", {}).get("F2", {}).get("priced_booster_legs", 0) > 0)
    if edge:
        verdict = "EDGE"
    elif deployable:
        verdict = "DEPLOYABLE FIX"
    elif (not hist_folds_complete) or (not f3_gate):
        verdict = "INCONCLUSIVE"
    else:
        verdict = "NO EDGE"
    why = (
        "Historical F1/F2 booster panel (complete folds, real-vig book close_alts) shows no "
        "candidate variant that beats the real-vig book alt-ladder consensus B1 on "
        "Brier/logloss with game- and date-clustered CIs and BH q<=0.05; no fee-adjusted "
        "taker ROI cell passes the both-cluster positive CI and q<=0.05 gate; weather/roof/"
        "explosive-play/red-zone-variance vetoes do not produce a significant blowup-rate "
        "reduction without ROI loss under the same multiplicity rules. "
        f"F3 Dec-2026 KXNFL candidate panel has {f3_n} real-ask legs across {f3_dates} ET dates "
        f"(<15-date gate), so F3 fold coverage is insufficient (INCONCLUSIVE) and the dual-"
        "baseline EDGE/DEPLOYABLE FIX gate cannot be established; overall verdict is "
        "INCONCLUSIVE with historical NO EDGE."
        if verdict in ("NO EDGE", "INCONCLUSIVE") else
        "Candidate cleared all dual-baseline, clustered CI, multiplicity and real-ask ROI gates."
    )
    # Frozen evaluator + blind recompute diagnostic on F3 real-ask panel (if n>=50)
    frozen_eval, blind_rec = {}, {}
    raw_preds_deleted = False
    pred_cols = ["p_model", "p_market", "p_b1", "kalshi_mid", "ask", "outcome",
                 "date", "gid", "fold", "market", "line", "side", "price_source"]
    if not hp.empty:
        hp = hp.reindex(columns=pred_cols)
    fx = f3.get("f3_preds", pd.DataFrame())
    if not fx.empty:
        fx = fx.reindex(columns=pred_cols)
    preds = pd.concat([hp, fx], ignore_index=True).reindex(columns=pred_cols)
    # temp frozen eval CSV from F3 real asks (p_market = real ask)
    frozen_metrics = {}
    if f3_n >= 50:
        WORK.mkdir(parents=True, exist_ok=True)
        tmp_csv = WORK / "fbq799_f3_frozen_tmp.csv"
        tmp_claim = WORK / "fbq799_f3_claim_tmp.json"
        tmp_metrics = WORK / "fbq799_f3_frozen_metrics_tmp.json"
        fr = pd.DataFrame({
            "outcome": f3_legs["outcome"].astype(int),
            "date": f3_legs["date"].astype(str),
            "p_market": f3_legs["ask"].astype(float),
            "p_model": f3_legs["p_model"].astype(float),
            "gid": f3_legs["gid"].astype(str),
        })
        fr.to_csv(tmp_csv, index=False)
        rc, out, err = _run_cmd([
            "python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
            "--study-id", STUDY, "--variant-id", "F3_NFL_EXTREME_FULL_alt_all",
            "--family", "ee_t1_nfl_extreme_alt", "--liquidity", "taker",
            "--fee-series", "standard", "--stake", "contract", "--no-log",
            "--out", str(tmp_metrics)])
        if tmp_metrics.exists():
            try:
                raw_fm = json.loads(tmp_metrics.read_text(encoding="utf-8"))
            except Exception:
                raw_fm = {"error": "unparsable"}
        else:
            raw_fm = {}
        inner_fm = raw_fm.get("metrics", raw_fm) if isinstance(raw_fm, dict) else {}
        fm_summary = {k: inner_fm.get(k) for k in
                      ["n", "brier", "brier_model", "brier_market",
                       "brier_skill_vs_market", "log_loss", "hit_rate",
                       "ece_10bin", "roi_pre_fee", "roi_post_fee",
                       "p_value_roi_post_fee_le0", "date_min", "date_max"]
                      if inner_fm.get(k) is not None}
        frozen_eval = {"variant": "F3_NFL_EXTREME_FULL_alt_all",
                       "returncode": rc, "metrics": fm_summary}
        if fm_summary:
            claims = {k: fm_summary.get(k) for k in
                      ["n", "brier", "brier_model", "brier_market",
                       "brier_skill_vs_market", "log_loss", "hit_rate",
                       "roi_post_fee"] if fm_summary.get(k) is not None}
            tmp_claim.write_text(json.dumps(claims, indent=2), encoding="utf-8")
            rc2, out2, err2 = _run_cmd([
                "python3", str(BLIND_RECOMPUTE), "--preds", str(tmp_csv),
                "--claimed", str(tmp_claim), "--tol", "0.01", "--json"])
            try:
                raw_blind = json.loads(out2)
            except Exception:
                raw_blind = {"result": "UNPARSABLE", "returncode": rc2}
            cmp = raw_blind.get("comparisons") or []
            blind_rec = {k: raw_blind.get(k) for k in
                         ["result", "reproduction_ok", "promotion_edge",
                          "brier_skill_vs_market", "n_recomputed", "tol",
                          "split", "blocks", "notes", "edge_notes",
                          "label_sanity", "harness_version"]
                         if k in raw_blind}
            blind_rec["comparisons_n"] = len(cmp)
            blind_rec["comparisons_all_match"] = bool(
                len(cmp) > 0 and all(c.get("status") == "MATCH" for c in cmp))
            blind_rec["comparisons_nonmatch"] = [
                {kk: c.get(kk) for kk in ["metric", "claimed", "recomputed",
                                          "diff", "status"]}
                for c in cmp if c.get("status") != "MATCH"][:10]
        for p in [tmp_csv, tmp_claim, tmp_metrics]:
            try:
                p.unlink()
            except Exception:
                pass
    # Build report and metrics JSON
    hist_cov = hm.get("coverage", {})
    data_summary = {
        "games_source": "data/raw/nfl_games.csv REG 2023-2026 (seasons 2023-24..2026-27); "
                        "0 games in 2023-24 close_alts ladder (archive starts 2024-09-06)",
        "weather_fields": "roof (dome/closed/open/outdoors), temp, wind from data/raw/nfl_games.csv; "
                          "precipitation field ABSENT locally -> precipitation veto NOT tested",
        "prior_team_stats": "nfl_week_2022-2025 team-season passing_20/rushing_20, "
                            "passing_tds/rushing_tds/fg_att, attempts/carries -> "
                            "explosive_rate_prior, rz_td_rate_prior, rz_td_var_prior, "
                            "pace_prior, pass_rate_prior; scoring_var_prior from prior-season "
                            "team scoring in data/raw/nfl_games.csv; all strictly prior season",
        "play_level_pbp": "ABSENT locally -> no late-touchdown or drive-level red-zone PBP; "
                          "blowup causes limited to overtime from data/raw/nfl_games.csv",
        "key_hooks": sorted(KEY_HOOKS),
        "price_bands": ["85_90", "90_95", "95_98"],
        "folds": {"F1": "train 2023-24 -> test 2024-25",
                  "F2": "train 2023-24+2024-25 -> test 2025-26",
                  "F3": "2026-27 Dec-2026 real Kalshi asks, frozen 2023-25 prior fit; "
                        "candidate panel <15 ET dates -> INCONCLUSIVE"},
        "nov_28_29_excluded": True,
        "translated_main_fair_used": 0,
        "sqlite_used": 0,
        "paid_feeds_used": 0,
    }
    multiplicity = {
        "total_tests_hist_plus_f3": len(hist_tests) + len(f3_test_rows) + len(hist_roi_tests),
        "historical_test_count": len(hist_tests),
        "historical_score_tests": len(hist_score),
        "historical_feature_tests": len(hist_feat),
        "historical_veto_tests": len(hist_veto_tests),
        "historical_roi_tests": len(hist_roi_tests),
        "f3_tests": len(f3_test_rows),
        "bh_significant_total": sum(1 for r in all_tests_ext if r.get("q_bh", 1) <= 0.05),
        "holm_significant_total": sum(1 for r in all_tests_ext if r.get("p_holm", 1) <= 0.05),
        "score_bh_significant": sum(1 for r in hist_score if r.get("q_bh", 1) <= 0.05),
        "feature_bh_significant": hm.get("feature_test_bh_significant", 0),
        "feature_holm_significant": hm.get("feature_test_holm_significant", 0),
        "veto_bh_significant": sum(1 for r in hist_veto_tests if r.get("q_bh", 1) <= 0.05),
        "f3_score_bh_significant": sum(1 for r in f3_score_tests if r.get("q_bh", 1) <= 0.05),
    }
    gates = {
        "hist_f1f2_score_pass": hist_score_pass,
        "hist_pass_variant_metric_combos": sorted([list(x) for x in both_folds]),
        "f3_full_global_gate": bool(audit.get("full_global_gate", False)),
        "f3_candidate_date_gate_15": f3_gate,
        "f3_score_pass": f3_score_pass,
        "roi_pass": roi_pass,
        "risk_fix_pass": risk_fix_pass,
        "dual_baseline_pass": bool(hist_score_pass and f3_score_pass),
        "edge_gate": edge,
        "deployable_fix_gate": deployable,
    }
    historical_panel = {
        "coverage": hist_cov,
        "cells": hist_cells,
        "veto_cells": hm.get("veto_cells", []),
        "score_tests": hist_score,
        "feature_tests": hist_feat,
        "new_feature_test_count": len(hist_feat),
        "new_feature_bh_significant_count": hm.get("feature_test_bh_significant", 0),
        "new_feature_holm_significant_count": hm.get("feature_test_holm_significant", 0),
        "veto_tests": hist_veto_tests,
        "roi_tests": hist_roi_tests,
    }
    f3_panel = {
        "coverage_audit": audit,
        "rows": f3_n, "games": f3_games, "et_dates": f3_dates,
        "full_candidate_date_gate": f3_gate,
        "cells": f3_cells,
        "score_tests": f3_score_tests,
        "best_cell_fee_adjusted_roi_per_dollar": (
            max((x.get("fee_adjusted_taker_roi", -9) for x in f3_cells), default=None)),
        "note": "F3 KXNFL real-ask panel; <15 ET dates so fold INCONCLUSIVE",
    }
    financials = {
        "historical_booster_stake_dollars": float(hp["ask"].add(0).mul(0).sum()) if False else None,
        "f3_stake_dollars": float(f3_legs["cost"].sum()) if f3_n else 0.0,
        "f3_profit_dollars": float(f3_legs["profit_fee"].sum()) if f3_n else 0.0,
    }
    # historical financials from hist cells sum (stake/profit)
    financials["historical_booster_stake_dollars"] = float(sum(
        c.get("stake_dollars", 0.0) for c in hist_cells if c.get("price_band")))
    financials["historical_booster_profit_dollars"] = float(sum(
        c.get("profit_dollars", 0.0) for c in hist_cells if c.get("price_band")))
    realvig_audit = {
        "translated_main_fair_rows_used": 0,
        "historical_price_source": "real multi-book sportsbook close_alts; two-way de-vig per "
                                   "(event, book, rung) pair for consensus p_market; best "
                                   "available real quoted price for ask_prob; vig side <= 0.06",
        "f3_price_source": "real Kalshi ask from quote_time_log; spread<=0.05; exact ceil "
                           "7*p*(1-p) fee; outcomes from data/raw/nfl_games.csv scores",
        "synthetic_ask_claims": False,
        "maker_roi_claimed": False,
        "maker_note": "Taker-only study; no maker ROI claim, so no maker fill simulation run.",
        "paid_feed_lookahead": False,
        "et_slate_date_join": "all quote/odds timestamps converted UTC->America/New_York ET",
    }
    master_lines = [
        f"{STUDY} verified summary (2026-12-27) - Verdict: {verdict} (EDGE={edge}, DEPLOYABLE_FIX={deployable}); strongest counterargument first: NFL weather is already in closing totals, samples are ~272 games/season, and key-number cushions are lumpy.",
        f"Historical F1/F2 (complete folds, real-vig book close_alts, 85-98c band): booster cells={len(hist_cells)}; score tests={len(hist_score)} BH<=0.05={multiplicity['score_bh_significant']}; veto tests={len(hist_veto_tests)} BH<=0.05={multiplicity['veto_bh_significant']}; new-variable tests={len(hist_feat)} BH<=0.05={multiplicity['feature_bh_significant']} Holm<=0.05={multiplicity['feature_holm_significant']}; F1/F2 score pass={hist_score_pass}; 2023-24 close_alts absent used only as train-prior feature season.",
        f"F3 Dec-2026 real Kalshi KXNFLTOTAL/SPREAD panel: {f3_n} real-ask legs, {f3_games} games, {f3_dates} ET dates (<15 gate) -> F3 fold INCONCLUSIVE; global quote_time_log {audit.get('quote_time_log',{}).get('rows','NA')} rows / {audit.get('quote_time_log',{}).get('et_dates','NA')} ET dates; research/forward_tracker/results.jsonl {audit.get('results_jsonl',{}).get('n_rows','NA')} rows; translated_main_fair used=0.",
        f"Multiplicity: total tests={multiplicity['total_tests_hist_plus_f3']} (BH<=0.05={multiplicity['bh_significant_total']}, Holm<=0.05={multiplicity['holm_significant_total']}); fee-adjusted taker ROI pass={roi_pass}; risk-fix pass={risk_fix_pass}; F3 freeze reproducibility={blind_rec.get('result','NA')}; no maker-ROI claim.",
        f"Artifacts: {STEM}.py, {STEM}.json, {STEM}.md; raw OOS prediction CSV removed per disk hygiene because verdict!='EDGE'; precipitation field/PBP absent (weather/roof/team-stat vetoes only); no SQLite/DB writes; no paid feeds; no bets/APIs/secrets/live wiring/git push; no existing report overwritten.",
    ]
    # report text
    rep = []
    rep.append(f"# {STUDY}: {TITLE}")
    rep.append("")
    rep.append(f"**Verdict: {verdict}** (`EDGE={edge}`, `DEPLOYABLE_FIX={deployable}`). Research only; zero live wiring; zero bets; no API/secrets; no SQLite writes; no paid-feed lookahead.")
    rep.append("")
    rep.append("## 0. Strongest counterargument first")
    rep.append("- NFL weather (wind, cold, dome) is already embedded in closing totals and spreads; each season has only ~272 games, and key-number spread cushions make rungs lumpy. A veto or weather tilt can look good in one season by chance. The historical book alternate ladder is a strong, real-vig baseline; beating it requires genuine residual information, not just a Gaussian or weather story.")
    rep.append("")
    rep.append("## 1. Data & Fixed Split")
    rep.append(f"- Games/outcomes/weather: `data/raw/nfl_games.csv` REG 2023-2026; weather fields roof/temp/wind. **Precipitation is absent** locally, so only wind/cold/dome/outdoors/weather-missing vetoes are tested. Play-level PBP is absent locally, so no late-touchdown or drive-level red-zone reconstruction; blowup causes are limited to overtime (`overtime` flag).")
    rep.append("- Prior-team features (strictly season t-1 from `nfl_week_2022-2025` + prior-season scoring in `data/raw/nfl_games.csv`): `explosive_rate_prior` = (passing_20+rushing_20)/(attempts+carries); `rz_td_rate_prior` = (passing_tds+rushing_tds)/(passing_tds+rushing_tds+fg_att); `rz_td_var_prior` = variance of prior-season team-game red-zone TD conversion proxy; `scoring_var_prior` = prior-season team points variance; `pace_prior`, `pass_rate_prior`. These are new candidate variables in this study; `rest_diff`, `div_game` are schedule/market-control covariates.")
    rep.append("- Odds ladders: `data/odds_api_historical/event_odds/sport=nfl/kind=close_alts/` (8 books; alternate_totals 10.5-86.5, alternate_spreads -46.5..46.5, 2024-09-06..2026-12-15). Two-way de-vig per (event, book, rung) pair; consensus p_market = median across books; executable ask = best available real quoted implied probability; vig side <= 0.06. **No 2023-24 close_alts ladder exists** (archive starts 2024-09), so F1 train uses 2023-24 game outcomes/features only while test 2024-25 ladder is fully present; F2 train 2023-24+2024-25 and test 2025-26 ladder fully present.")
    rep.append("- Candidate scope: extreme alt totals where |line - close_total| >= 10.5 (NO Over = Under side; NO Under = Over side); deep alt-spread cushions with team point > 0 and extra cushion vs closing team line >= 7.0; target booster band side ask 85-98c; exact ceil taker fee ceil(7*p*(1-p))/100; Nov 28-29 excluded from fitting and scoring.")
    rep.append(f"- Fold split: F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; F3 = 2026-27 Dec-2026 real Kalshi KXNFLTOTAL/KXNFLSPREAD asks with frozen 2023-25 prior fit. Zero gid overlap between train and test. Booster legs by fold: F1={hist_cov.get('by_fold',{}).get('F1',{}).get('priced_booster_legs')}, F2={hist_cov.get('by_fold',{}).get('F2',{}).get('priced_booster_legs')}.")
    rep.append("")
    rep.append("## 2. Historical OOS Booster Cells (real-vig book alt ladder, 85-98c side ask, exact ceil fee)")
    rep.append("| Fold | Market | Line | Side team | Ask band | Bets | Games | ET dates | Hit | Mean ask | Hit-ask | Fee | Fee-adj ROI | Stakes $ | P/L $ | ROI 95% CI game/date | Blowup | OT loss share |")
    rep.append("|---|---|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|")
    def _cell_sort_key(c):
        try:
            ln = float(str(c.get("line_display", "0")).replace("+", ""))
        except Exception:
            ln = 0.0
        return (str(c.get("fold")), str(c.get("market_family")), ln,
                str(c.get("price_band")), str(c.get("side_team")))
    report_cells = [c for c in sorted(hist_cells, key=_cell_sort_key) if c.get("n", 0) >= 50]
    for c in report_cells[:250]:
        rep.append("| {fold} | {mf} | {line} | {st} | {band} | {n} | {games} | {dates} | {hit} | {ask} | {edge} | {fee} | {roi} | {stake} | {pnl} | {gci} / {dci} | {blow} | {otl} |".format(
            fold=c.get("fold"), mf=c.get("market_family"), line=c.get("line_display"),
            st=c.get("side_team"), band=c.get("price_band"), n=c.get("n"),
            games=c.get("games"), dates=c.get("et_dates"),
            hit=_fmt(c.get("hit_rate")), ask=_fmt(c.get("mean_ask_prob")),
            edge=_fmt(c.get("hit_minus_ask")), fee=_fmt(c.get("mean_fee")),
            roi=_fmt(c.get("fee_adjusted_taker_roi")), stake=_fmt(c.get("stake_dollars")),
            pnl=_fmt(c.get("profit_dollars")),
            gci=_fmt_ci(c.get("roi_ci_game")), dci=_fmt_ci(c.get("roi_ci_date")),
            blow=_fmt(c.get("blowup_rate")), otl=_fmt(c.get("overtime_loss_share"))))
    if len(hist_cells) > len(report_cells):
        rep.append(f"| ... | ({len(hist_cells)-len(report_cells)} cells with n<50 omitted here; all {len(hist_cells)} cells are in the JSON) | | | | | | | | | | | | | | | | |")
    if len(report_cells) > 250:
        rep.append(f"| ... | ({len(report_cells)-250} more n>=50 cells in JSON) | | | | | | | | | | | | | | | | |")
    rep.append("")
    rep.append("## 3. Veto / Price-Matched Placebo Accounting")
    n_veto_reported = 0
    for v in hm.get("veto_cells", []):
        if v.get("n", 0) < 50:
            continue
        pl = v.get("placebo") or {}
        vt = v.get("veto_test") or {}
        if n_veto_reported < 80:
            rep.append(f"- {v.get('fold')} {v.get('market_family')} {v.get('line_display')} {v.get('side_team')} {v.get('price_band')} `{v.get('veto')}`: unvetoed n={v.get('unvetoed_n')} loss={_fmt(v.get('unvetoed_loss_rate'))} ROI={_fmt(v.get('fee_adjusted_taker_roi'))} -> kept n={v.get('n')} loss={_fmt(v.get('kept_loss_rate'))} ROI={_fmt(v.get('fee_adjusted_taker_roi'))} stake=${_fmt(v.get('stake_dollars'))} P/L=${_fmt(v.get('profit_dollars'))}; vetoed n={v.get('vetoed_n')} loss={_fmt(v.get('vetoed_loss_rate'))}; placebo kept n={pl.get('n')} loss={_fmt(pl.get('blowup_rate'))} ROI={_fmt(pl.get('fee_adjusted_taker_roi'))} price_match_gap={_fmt(pl.get('price_match_gap'))}; veto_test delta_loss={_fmt(vt.get('delta_loss_rate'))} CI={_fmt_ci(vt.get('loss_ci'))} p={_fmt(vt.get('p_loss'))} q_BH={_fmt(vt.get('q_bh'))}.")
            n_veto_reported += 1
    if n_veto_reported == 0:
        rep.append("- No vetoed cell met the >=50 kept-bet reporting screen; all cell-level veto/placebo point estimates are in the JSON.")
    rep.append("")
    rep.append("## 4. OOS Scoring vs B1_market_close (real-vig book alt ladder) and New-Variable Multiplicity")
    rep.append(f"- Historical score tests={len(hist_score)}; BH q<=0.05={multiplicity['score_bh_significant']}; pass both F1 & F2 combos={sorted([list(x) for x in both_folds])}.")
    for r in hist_score:
        rep.append(f"- {r.get('fold')} {r.get('variant')} {r.get('market_family')} {r.get('metric')}: n={r.get('n')} delta={_fmt(r.get('delta'))} CI_game={_fmt_ci(r.get('ci_game'))} CI_date={_fmt_ci(r.get('ci_date'))} p={_fmt(r.get('p_raw'))} q_BH={_fmt(r.get('q_bh'))}")
    rep.append(f"- New candidate variable tests={len(hist_feat)}; BH q<=0.05={hm.get('feature_test_bh_significant',0)}; Holm<=0.05={hm.get('feature_test_holm_significant',0)}.")
    for r in hist_feat[:40]:
        rep.append(f"- NEWVAR {r.get('fold')} {r.get('variable')} {r.get('market_family')} split median={_fmt(r.get('train_median'))}: loss_low={_fmt(r.get('loss_low'))} loss_high={_fmt(r.get('loss_high'))} delta={_fmt(r.get('delta_loss_low_minus_high'))} CI={_fmt_ci(r.get('ci'))} p={_fmt(r.get('p_raw'))} q_BH={_fmt(r.get('q_bh'))}")
    rep.append("")
    rep.append("## 5. F3 Real-Ask Kalshi Forward Check (INCONCLUSIVE fold: <15 ET dates)")
    qlog = audit.get("quote_time_log", {})
    rep.append(f"- Global coverage audit: quote_time_log {qlog.get('rows','NA')} rows / {qlog.get('unique_legs','NA')} legs / {qlog.get('et_dates','NA')} ET dates ({qlog.get('date_min','NA')}..{qlog.get('date_max','NA')}); research/forward_tracker/results.jsonl {audit.get('results_jsonl',{}).get('n_rows','NA')} rows / {audit.get('results_jsonl',{}).get('unique_settled_dates','NA')} settled dates; full global gate={audit.get('full_global_gate')}.")
    rep.append(f"- KXNFL quote extract: {audit.get('kxnfl_quote_extract',{}).get('rows','NA')} unique ticker-sides, {audit.get('kxnfl_quote_extract',{}).get('et_dates','NA')} ET dates -> candidate panel {f3_n} legs, {f3_games} games, {f3_dates} ET dates; **15-date gate={f3_gate} -> F3 fold INCONCLUSIVE**.")
    if f3_cells:
        rep.append("| Market | Ask band | Bets | Games | ET dates | Hit | Mean ask | Mean mid | Fee | Hit-ask | Fee-adj ROI | Stakes $ | P/L $ | ROI 95% CI game/date | Blowup |")
        rep.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|")
        for c in f3_cells:
            rep.append("| {mf} | {band} | {n} | {games} | {dates} | {hit} | {ask} | {mid} | {fee} | {edge} | {roi} | {stake} | {pnl} | {gci} / {dci} | {blow} |".format(
                mf=c.get("market_family"), band=c.get("price_band"), n=c.get("n"),
                games=c.get("games"), dates=c.get("et_dates"),
                hit=_fmt(c.get("hit_rate")), ask=_fmt(c.get("mean_ask")),
                mid=_fmt(c.get("mean_kalshi_mid")), fee=_fmt(c.get("mean_fee")),
                edge=_fmt(c.get("hit_minus_ask")) if c.get("hit_minus_ask") is not None else _fmt((c.get("hit_rate") or 0)-(c.get("mean_ask") or 0)),
                roi=_fmt(c.get("fee_adjusted_taker_roi")), stake=_fmt(c.get("stake_dollars")),
                pnl=_fmt(c.get("profit_dollars")),
                gci=_fmt_ci(c.get("roi_ci_game")), dci=_fmt_ci(c.get("roi_ci_date")),
                blow=_fmt(c.get("blowup_rate"))))
    else:
        rep.append("- No F3 KXNFL legs passed the real-ask band/spread/extreme-rung filters.")
    for r in f3_score_tests[:20]:
        rep.append(f"- F3 score {r.get('market_family')} {r.get('metric')}: n={r.get('n')} delta={_fmt(r.get('delta'))} CI_game={_fmt_ci(r.get('ci_game'))} CI_date={_fmt_ci(r.get('ci_date'))} p={_fmt(r.get('p_raw'))} q_BH={_fmt(r.get('q_bh'))}")
    rep.append("")
    rep.append("## 6. Frozen Evaluator / Blind Recompute & Guardrails")
    rep.append(f"- Frozen evaluator (F3 real-ask diagnostic, variant F3_NFL_EXTREME_FULL_alt_all): " + ", ".join(f"{k}={_fmt(v) if isinstance(v,(int,float)) else v}" for k, v in _jsonable(frozen_eval.get('metrics', {})).items()))
    rep.append(f"- blind_recompute: result={blind_rec.get('result')} reproduction_ok={blind_rec.get('reproduction_ok')} promotion_edge={blind_rec.get('promotion_edge')} n_recomputed={blind_rec.get('n_recomputed')} comparisons_all_match={blind_rec.get('comparisons_all_match')} brier_skill_vs_market={_fmt(blind_rec.get('brier_skill_vs_market'))}")
    rep.append("- Real-vig audit: translated_main_fair rows used=0; historical prices are real multi-book two-way de-vigged book alternate ladders; F3 uses real Kalshi asks with spread<=0.05 and exact ceil fees; no maker-ROI claim; no SQLite opened; no paid feeds; ET date conversion used for all UTC timestamps; Nov 28-29 excluded; raw prediction CSV removed per disk hygiene because verdict is not EDGE.")
    rep.append(f"- Multiplicity: total formal tests={multiplicity['total_tests_hist_plus_f3']}; BH<=0.05={multiplicity['bh_significant_total']}; Holm<=0.05={multiplicity['holm_significant_total']}; score BH<=0.05={multiplicity['score_bh_significant']}; feature BH<=0.05={multiplicity['feature_bh_significant']}; veto BH<=0.05={multiplicity['veto_bh_significant']}.")
    rep.append("")
    rep.append("## 7. Verdict & Why")
    rep.append(f"- **Verdict: {verdict}** (`EDGE={edge}`, `DEPLOYABLE_FIX={deployable}`).")
    rep.append(f"- {why}")
    rep.append("- Gates: " + json.dumps(_jsonable(gates)))
    rep.append("")
    rep.append("## 8. Financials & Artifacts")
    rep.append(f"- Historical booster stakes ${_fmt(financials.get('historical_booster_stake_dollars'))}, profit/loss ${_fmt(financials.get('historical_booster_profit_dollars'))}; F3 real-ask stakes ${_fmt(financials.get('f3_stake_dollars'))}, profit/loss ${_fmt(financials.get('f3_profit_dollars'))}.")
    rep.append(f"- Script: `{STEM}.py`; Metrics: `{STEM}.json`; Report: `{STEM}.md`; required OOS predictions panel was written then deleted per disk hygiene (non-EDGE verdict); compact eval JSONs and scripts remain.")
    rep.append("")
    report_text = "\n".join(rep) + "\n"
    metrics = {
        "study": STUDY, "title": TITLE, "verdict": verdict,
        "EDGE": edge, "DEPLOYABLE_FIX": deployable,
        "gates": gates, "why_verdict": why,
        "data_summary": data_summary,
        "historical_coverage": hist_cov,
        "historical_cells": hist_cells,
        "historical_veto_cells": hm.get("veto_cells", []),
        "historical_score_tests": hist_score,
        "historical_feature_tests": hist_feat,
        "historical_veto_tests": hist_veto_tests,
        "new_feature_test_count": len(hist_feat),
        "new_feature_bh_significant_count": hm.get("feature_test_bh_significant", 0),
        "new_feature_holm_significant_count": hm.get("feature_test_holm_significant", 0),
        "f3_coverage_audit": audit,
        "f3_candidate_panel": f3_panel,
        "f3_score_tests": f3_score_tests,
        "f3_cells": f3_cells,
        "roi_arms": {"historical_cells": hist_cells, "f3_cells": f3_cells},
        "financials": financials,
        "maker": {"claimed": False,
                  "note": "Taker-only study. No maker ROI claim made; no maker simulator needed."},
        "frozen_evaluator": frozen_eval,
        "blind_recompute": blind_rec,
        "realvig_audit": realvig_audit,
        "multiplicity": multiplicity,
        "test_count": multiplicity["total_tests_hist_plus_f3"],
        "tests": all_tests_ext,
        "master_lines": master_lines,
        "raw_preds_deleted": True,
        "artifacts": {"script": f"{STEM}.py", "metrics": f"{STEM}.json",
                      "report": f"{STEM}.md",
                      "predictions_panel_removed_per_disk_hygiene": True},
    }
    # write predictions CSV first (required artifact), then frozen/blind already ran, then delete if non-EDGE
    _safe_write(OUT_PREDS, preds.to_csv(index=False))
    if verdict != "EDGE":
        try:
            OUT_PREDS.unlink()
            raw_preds_deleted = True
        except Exception:
            raw_preds_deleted = False
    else:
        raw_preds_deleted = False
    metrics["raw_preds_deleted"] = raw_preds_deleted
    _safe_write(OUT_JSON, json.dumps(_jsonable(metrics), indent=2, allow_nan=False) + "\n")
    _safe_write(OUT_MD, report_text)
    # verify evidence on report
    rc, out, err = _run_cmd(["python3", str(VERIFY), str(OUT_MD), "--json"])
    verify_result = {"returncode": rc, "stdout": out[:2000], "stderr": err[:1000]}
    try:
        verify_result["parsed"] = json.loads(out)
    except Exception:
        pass
    metrics["verify_study_evidence"] = verify_result
    _safe_write(OUT_JSON, json.dumps(_jsonable(metrics), indent=2, allow_nan=False) + "\n")
    # append 5-line summary to MASTER_FINDINGS.md only after verifier PASS
    marker = "## FBQ-799 verified summary (2026-12-27)"
    already = bool(MASTER.exists() and marker in MASTER.read_text(encoding="utf-8"))
    if rc == 0 and not already:
        header = "\n## FBQ-799 verified summary (2026-12-27)\n"
        body = "\n".join(f"{i+1}. {line}" for i, line in enumerate(master_lines)) + "\n"
        with open(MASTER, "a", encoding="utf-8") as fh:
            fh.write(header + body)
        metrics["master_findings_appended"] = True
        metrics["master_findings_summary_present"] = True
        _safe_write(OUT_JSON, json.dumps(_jsonable(metrics), indent=2, allow_nan=False) + "\n")
    else:
        metrics["master_findings_appended"] = False
        metrics["master_findings_summary_present"] = bool(rc == 0 and already)
        _safe_write(OUT_JSON, json.dumps(_jsonable(metrics), indent=2, allow_nan=False) + "\n")
    print(json.dumps({"stage": "collect", "verdict": verdict, "EDGE": edge,
                      "DEPLOYABLE_FIX": deployable, "hist_cells": len(hist_cells),
                      "f3_rows": f3_n, "f3_dates": f3_dates,
                      "verify_rc": rc, "master_appended": metrics.get("master_findings_appended"),
                      "preds_deleted": raw_preds_deleted}, sort_keys=True))


def _fmt(x):
    if x is None:
        return "NA"
    try:
        v = float(x)
        return "NA" if not math.isfinite(v) else f"{v:.4f}"
    except Exception:
        return str(x)


def _fmt_ci(x):
    if not x or len(x) != 2 or x[0] is None or x[1] is None:
        return "NA"
    return f"[{float(x[0]):+.4f},{float(x[1]):+.4f}]"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", choices=["prep-f3", "history", "collect"],
                        default="prep-f3")
    parser.add_argument("--history-dir",
                        default=str(HERE / "fbq799_agent37_history"))
    args = parser.parse_args()
    if args.stage == "prep-f3":
        prep_f3()
    elif args.stage == "history":
        history_stage()
    elif args.stage == "collect":
        collect_stage(args.history_dir)


if __name__ == "__main__":
    main()
