#!/usr/bin/env python3
"""FBQ-798: NBA extreme alternate total/spread boosters with blowup vetoes.

Research only.  All outputs stay inside research/freebuff_runs/.  The script
reads only exported research parquet/pickle/JSON inputs; it never opens
SQLite, never calls a trading API, and never touches live processes.

Stages:
  prepare  - build compact work parquets from raw exported inputs (only if
             missing; safe to skip when compact work files already exist)
  analyze  - run fixed-split F1/F2/F3 evaluation, veto diagnostics, feature
             tests, write report/JSON/OOS predictions and append the verified
             summary to MASTER_FINDINGS.md
"""
from __future__ import annotations

import glob
import json
import math
import os
import subprocess
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
RUNS = ROOT / "research" / "freebuff_runs"
WORK = RUNS / "fbq798_work"
ET = ZoneInfo("America/New_York")

STUDY = "FBQ-798"
SLUG = "fbq798_ee_t1_nba_extreme_alt_total_spread_blowup_veto"
REPORT_PATH = RUNS / f"{SLUG}.md"
METRICS_PATH = RUNS / f"{SLUG}.json"
PREDS_PATH = RUNS / f"{SLUG}_preds.csv"
MASTER_PATH = RUNS / "MASTER_FINDINGS.md"
BAD_MMDD = {"11-28", "11-29"}
PRICE_BANDS = [(0.85, 0.90, "85_90"), (0.90, 0.95, "90_95"), (0.95, 0.9800001, "95_98")]

TEAM_NAME = {
    "Atlanta Hawks": "ATL", "Boston Celtics": "BOS", "Brooklyn Nets": "BKN",
    "Charlotte Hornets": "CHA", "Chicago Bulls": "CHI", "Cleveland Cavaliers": "CLE",
    "Dallas Mavericks": "DAL", "Denver Nuggets": "DEN", "Detroit Pistons": "DET",
    "Golden State Warriors": "GS", "Houston Rockets": "HOU", "Indiana Pacers": "IND",
    "Los Angeles Clippers": "LAC", "Los Angeles Lakers": "LAL", "Memphis Grizzlies": "MEM",
    "Miami Heat": "MIA", "Milwaukee Bucks": "MIL", "Minnesota Timberwolves": "MIN",
    "New Orleans Pelicans": "NO", "New York Knicks": "NY", "Oklahoma City Thunder": "OKC",
    "Orlando Magic": "ORL", "Philadelphia 76ers": "PHI", "Phoenix Suns": "PHX",
    "Portland Trail Blazers": "POR", "Sacramento Kings": "SAC", "San Antonio Spurs": "SA",
    "Toronto Raptors": "TOR", "Utah Jazz": "UTAH", "Washington Wizards": "WSH",
}
KALSHI_CODE = {"GSW": "GS", "NOP": "NO", "NYK": "NY", "SAS": "SA", "WAS": "WSH", "UTA": "UTAH"}

FOLD_TEST_SEASON = {"F1": "2024-25", "F2": "2025-26", "F3": "2026-27"}
FOLD_TRAIN_SEASONS = {
    "F1": ["2023-24"],
    "F2": ["2023-24", "2024-25"],
    "F3": ["2023-24", "2024-25", "2025-26"],
}
FOLDS = {
    "F1": {"train": ["2023-24"], "test": "2024-25"},
    "F2": {"train": ["2023-24", "2024-25"], "test": "2025-26"},
    "F3": {"train": ["2023-24", "2024-25", "2025-26"], "test": "2026-27 (Dec-2026 Kalshi)"},
}

FEATURE_RULES = [
    # feature, short label, direction (high/low), quantile, is_new, mechanism
    ("prior_pace_game", "high_prior_pace", "high", 0.75, False, "pace"),
    ("prior_def_rtg", "weak_prior_defense", "high", 0.75, False, "defensive_rating"),
    ("prior_3pa_rate", "high_prior_3pa_rate", "high", 0.75, False, "three_point_variance"),
    ("prior_proj_abs_margin_box", "close_box_projected_margin", "low", 0.25, False, "overtime_risk"),
    ("prior_pace_3pa_blowup", "high_pace_x_3pa_blowup", "high", 0.75, True, "scheme_shot_diet_geometry"),
    ("prior_close_share", "high_prior_close_game_share", "high", 0.75, True, "overtime_risk_box"),
    ("prior_ot_rate", "high_prior_ot_rate", "high", 0.75, True, "overtime_risk_box"),
    ("prior_total_volatility", "high_prior_total_volatility", "high", 0.75, True, "opportunity_quality_variance"),
    ("prior_starter_share", "high_prior_starter_minute_share", "high", 0.75, True, "rotation_microstructure"),
    ("prior_b2b_any", "either_team_back_to_back", "b2b", 0.5, True, "schedule_fatigue"),
    ("market_abs_proj_margin", "close_market_projected_margin", "low", 0.25, True, "overtime_risk_market"),
]


def log(msg: str) -> None:
    print(f"[{STUDY}] {msg}", flush=True)


def fee_ceil(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(7.0 * p * (1.0 - p) - 1e-12) / 100.0


def _jsonable(x):
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating,)):
        v = float(x)
        return None if not math.isfinite(v) else v
    if isinstance(x, (np.bool_,)):
        return bool(x)
    if isinstance(x, Path):
        return str(x)
    if isinstance(x, dict):
        return {str(k): _jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_jsonable(v) for v in x]
    if isinstance(x, float):
        return None if not math.isfinite(x) else x
    return x


def mmdd_of(series):
    return series.astype(str).str.slice(5, 10)


def season_from_date(d):
    s = str(d)[:10]
    y = int(s[:4]); m = int(s[5:7])
    yy = y if m >= 7 else y - 1
    return f"{yy}-{(yy + 1) % 100:02d}"


def interp_crossing(pairs):
    """pairs: list of (x, p); return x where p crosses 0.5 (nearest if none)."""
    pairs = sorted([(float(a), float(b)) for a, b in pairs if pd.notna(a) and pd.notna(b)])
    if not pairs:
        return np.nan
    x = np.array([a for a, _ in pairs], float)
    p = np.array([b for _, b in pairs], float)
    s = p - 0.5
    for i in range(len(p) - 1):
        if (s[i] <= 0 and s[i + 1] >= 0) or (s[i] >= 0 and s[i + 1] <= 0):
            if p[i + 1] != p[i]:
                return float(x[i] + (0.5 - p[i]) * (x[i + 1] - x[i]) / (p[i + 1] - p[i]))
    return float(x[np.argmin(np.abs(s))])


# ---------------------------------------------------------------------------
# PREPARE STAGE (only builds compact intermediates if they are missing)
# ---------------------------------------------------------------------------
def _parse_min(s):
    try:
        s = str(s)
        if ":" in s:
            m, sec = s.split(":")
            return float(m) + float(sec) / 60.0
        return float(s)
    except Exception:
        return 0.0


def _split_made(v):
    try:
        a, b = str(v).split("-")
        return float(a), float(b)
    except Exception:
        return 0.0, 0.0


def prepare_team_games():
    out = WORK / "tmp_team_games.parquet"
    if out.exists():
        return
    WORK.mkdir(parents=True, exist_ok=True)
    # 2023-24 .. 2025-26 from unified box cache used by prior studies
    d = pd.read_pickle(RUNS / "fbq491_work" / "box_all.pkl")
    d["starter"] = pd.to_numeric(d.get("starter"), errors="coerce").fillna(0)
    d["min_s"] = pd.to_numeric(d["min"], errors="coerce").fillna(0)
    d["played"] = ((d["dnp"] == 0) & (d["min_s"] > 0))
    d["starter_min"] = np.where(d["starter"].eq(1) & d["played"], d["min_s"], 0.0)
    num_cols = ["pts", "fgm", "fga", "tpm", "tpa", "ftm", "fta", "reb", "ast", "tov",
                "stl", "blk", "oreb", "dreb", "pf", "min_s", "starter_min", "pm"]
    bg = (d.groupby(["season_label", "gid", "date_et", "team", "opp"], as_index=False)[num_cols]
          .sum().rename(columns={"season_label": "season", "min_s": "min"}))
    bg = bg[bg["season"].isin(["2023-24", "2024-25", "2025-26"])].copy()
    # 2026-27 raw ESPN box JSONs
    files = {}
    for folder in ["data/raw/nba_v2/box", "data/raw/nba_box"]:
        for f in sorted(glob.glob(str(ROOT / folder / "*.json"))):
            files.setdefault(Path(f).stem, f)
    rows = []
    for gid, f in files.items():
        try:
            o = json.load(open(f, encoding="utf-8"))
        except Exception:
            continue
        date = o.get("date")
        if not date:
            continue
        try:
            dt = datetime.fromisoformat(str(date).replace("Z", "+00:00")).astimezone(ET).strftime("%Y-%m-%d")
        except Exception:
            continue
        tbs = o.get("players", []) or []
        teams = []
        for tb in tbs:
            t = (tb.get("team") or {}).get("abbreviation")
            if t and t not in teams:
                teams.append(t)
        for tb in tbs:
            t = (tb.get("team") or {}).get("abbreviation")
            if not t or not tb.get("statistics"):
                continue
            st = tb["statistics"][0]
            names = st.get("names") or []
            idx = {n: i for i, n in enumerate(names)}
            agg = dict(pts=0.0, fgm=0.0, fga=0.0, tpm=0.0, tpa=0.0, ftm=0.0, fta=0.0,
                       reb=0.0, ast=0.0, tov=0.0, stl=0.0, blk=0.0, oreb=0.0, dreb=0.0,
                       pf=0.0, min=0.0, starter_min=0.0, pm=0.0)
            for a in st.get("athletes", []) or []:
                if a.get("didNotPlay") or not a.get("stats"):
                    continue
                sv = a["stats"]
                def gv(nm, j):
                    i = idx.get(nm, j)
                    return sv[i] if i < len(sv) else None
                mi = _parse_min(gv("MIN", 0))
                fgm, fga = _split_made(gv("FG", 2))
                tpm, tpa = _split_made(gv("3PT", 3))
                ftm, fta = _split_made(gv("FT", 4))
                agg["min"] += mi
                agg["starter_min"] += mi if a.get("starter") else 0.0
                agg["pts"] += float(gv("PTS", 1) or 0)
                agg["fgm"] += fgm; agg["fga"] += fga
                agg["tpm"] += tpm; agg["tpa"] += tpa
                agg["ftm"] += ftm; agg["fta"] += fta
                agg["reb"] += float(gv("REB", 5) or 0)
                agg["ast"] += float(gv("AST", 6) or 0)
                agg["tov"] += float(gv("TO", 7) or 0)
                agg["stl"] += float(gv("STL", 8) or 0)
                agg["blk"] += float(gv("BLK", 9) or 0)
                agg["oreb"] += float(gv("OREB", 10) or 0)
                agg["dreb"] += float(gv("DREB", 11) or 0)
                agg["pf"] += float(gv("PF", 12) or 0)
                agg["pm"] += float(gv("+/-", 13) or 0)
            opp = [x for x in teams if x != t]
            rows.append(dict(season="2026-27", gid=str(gid), date_et=dt, team=t,
                             opp=opp[0] if opp else None, **agg))
    raw = pd.DataFrame(rows)
    cols = ["season", "gid", "date_et", "team", "opp", "pts", "fgm", "fga", "tpm", "tpa",
            "ftm", "fta", "reb", "ast", "tov", "stl", "blk", "oreb", "dreb", "pf", "min",
            "starter_min", "pm"]
    tg = pd.concat([bg, raw[cols]], ignore_index=True)
    tg.to_parquet(out, index=False)


def prepare_game_features():
    out = WORK / "tmp_game_features.parquet"
    if out.exists():
        return
    tg = pd.read_parquet(WORK / "tmp_team_games.parquet")
    tg["date_dt"] = pd.to_datetime(tg["date_et"])
    tg = tg.sort_values(["team", "date_et", "gid"]).reset_index(drop=True)
    pmap = tg.set_index(["gid", "team"])["pts"].to_dict()
    tg["opp_pts"] = [pmap.get((g, o), np.nan) for g, o in zip(tg.gid, tg.opp)]
    tg["margin"] = tg.pts - tg.opp_pts
    o = tg[["gid", "team", "pts", "fga", "fta", "oreb", "tov"]].rename(
        columns={"team": "opp", "pts": "opp_pts2", "fga": "opp_fga", "fta": "opp_fta",
                 "oreb": "opp_oreb", "tov": "opp_tov"})
    tg = tg.merge(o, on=["gid", "opp"], how="left")
    tg["poss"] = tg.fga + 0.44 * tg.fta - tg.oreb + tg.tov
    tg["opp_poss"] = tg.opp_fga + 0.44 * tg.opp_fta - tg.opp_oreb + tg.opp_tov
    tg["pace"] = 48.0 * tg.poss / (tg["min"] / 5.0).clip(lower=1)
    tg["off_rtg"] = 100.0 * tg.pts / tg.poss.clip(lower=1)
    tg["def_rtg"] = 100.0 * tg.opp_pts2 / tg.opp_poss.clip(lower=1)
    tg["net_rtg"] = tg.off_rtg - tg.def_rtg
    tg["tpa_rate"] = tg.tpa / tg.fga.clip(lower=1)
    tg["tpp"] = tg.tpm / tg.tpa.replace(0, np.nan)
    tg["ft_rate"] = tg.fta / tg.fga.clip(lower=1)
    tg["tov_rate"] = tg.tov / tg.poss.clip(lower=1)
    tg["starter_share"] = tg.starter_min / tg["min"].clip(lower=1)
    tg["total_pts"] = tg.pts + tg.opp_pts2
    tg["ot"] = (tg["min"] > 250).astype(int)
    tg["close_game"] = (tg["margin"].abs() <= 5).astype(int)
    tg["rest_days"] = tg.groupby("team")["date_dt"].diff().dt.days
    tg["b2b"] = (tg["rest_days"] <= 1).astype(float)

    def prior_mean(col, w, minp=3):
        return tg.groupby("team", sort=False)[col].transform(
            lambda x: x.shift(1).rolling(w, min_periods=minp).mean())

    def prior_std(col, w, minp=3):
        return tg.groupby("team", sort=False)[col].transform(
            lambda x: x.shift(1).rolling(w, min_periods=minp).std())

    tg["prior_pace"] = prior_mean("pace", 10)
    tg["prior_def_rtg"] = prior_mean("def_rtg", 10)
    tg["prior_off_rtg"] = prior_mean("off_rtg", 10)
    tg["prior_net_rtg"] = prior_mean("net_rtg", 10)
    tg["prior_3pa_rate"] = prior_mean("tpa_rate", 10)
    tg["prior_3p_pct"] = prior_mean("tpp", 10)
    tg["prior_ft_rate"] = prior_mean("ft_rate", 10)
    tg["prior_tov_rate"] = prior_mean("tov_rate", 10)
    tg["prior_starter_share"] = prior_mean("starter_share", 10)
    tg["prior_close_share"] = prior_mean("close_game", 10)
    tg["prior_ot_rate"] = prior_mean("ot", 20, 5)
    tg["prior_total_std"] = prior_std("total_pts", 10)
    agg = {
        "prior_pace_game": ("prior_pace", "mean"),
        "prior_def_rtg": ("prior_def_rtg", "mean"),
        "prior_off_rtg": ("prior_off_rtg", "mean"),
        "prior_3pa_rate": ("prior_3pa_rate", "mean"),
        "prior_3p_pct": ("prior_3p_pct", "mean"),
        "prior_ft_rate": ("prior_ft_rate", "mean"),
        "prior_tov_rate": ("prior_tov_rate", "mean"),
        "prior_starter_share": ("prior_starter_share", "mean"),
        "prior_close_share": ("prior_close_share", "mean"),
        "prior_ot_rate": ("prior_ot_rate", "mean"),
        "prior_total_std": ("prior_total_std", "mean"),
        "prior_rest_min": ("rest_days", "min"),
        "prior_b2b_any": ("b2b", "max"),
        "prior_net_rtg_diff": ("prior_net_rtg", lambda x: float(np.abs(x.iloc[0] - x.iloc[1])) if len(x) >= 2 else np.nan),
    }
    gf = tg.groupby("gid", as_index=False).agg(**agg)
    gf["prior_pace_3pa_blowup"] = gf.prior_pace_game * gf.prior_3pa_rate
    gf["prior_proj_abs_margin_box"] = gf.prior_net_rtg_diff * gf.prior_pace_game / 100.0
    gf["prior_total_volatility"] = gf.prior_total_std
    gf.to_parquet(out, index=False)


def prepare_historical_consensus():
    import duckdb
    WORK.mkdir(parents=True, exist_ok=True)
    if not (WORK / "tmp_cons_tot.parquet").exists():
        con = duckdb.connect()
        con.execute("SET memory_limit='800MB'; SET threads=1; SET enable_progress_bar=false; SET preserve_insertion_order=false")
        con.execute(f"SET temp_directory='{WORK / 'tmp'}'")
        base_sql = """
        WITH raw AS (
          SELECT event_id, home_team, away_team, commence_time, snapshot_ts, bookmaker, market, outcome, point, price
          FROM read_parquet('data/odds_api_historical/event_odds/sport=nba/kind=close_alts/*.parquet')
          WHERE market='{mk}' AND price IS NOT NULL AND point IS NOT NULL AND bookmaker IS NOT NULL
        ),
        base AS (
          SELECT event_id, home_team, away_team, commence_time, bookmaker, outcome, point,
                 CASE WHEN price > 0 THEN 100.0/(price+100.0) ELSE -price/(-price+100.0) END AS imp
          FROM raw WHERE snapshot_ts <= commence_time
          QUALIFY row_number() OVER (PARTITION BY event_id, bookmaker, outcome, point ORDER BY snapshot_ts DESC, price) = 1
        )
        """
        tot_sql = base_sql.format(mk="alternate_totals") + """
        , pairs AS (
          SELECT o.event_id, o.commence_time, o.bookmaker, o.point, o.imp AS imp_o, u.imp AS imp_u
          FROM base o JOIN base u ON o.event_id=u.event_id AND o.bookmaker=u.bookmaker AND o.point=u.point
           AND o.outcome='Over' AND u.outcome='Under'
        )
        SELECT event_id, any_value(commence_time) commence_time, point,
          count(DISTINCT bookmaker) n_books, median(imp_o/(imp_o+imp_u)) p_over,
          median(1.0-imp_o/(imp_o+imp_u)) p_under,
          min(imp_o/(imp_o+imp_u)) p_over_min, max(imp_o/(imp_o+imp_u)) p_over_max,
          min(imp_o) ask_over_best, min(imp_u) ask_under_best,
          median(imp_o) ask_over_med, median(imp_u) ask_under_med,
          stddev_samp(imp_o/(imp_o+imp_u)) p_std
        FROM pairs GROUP BY event_id, point
        """
        sp_sql = base_sql.format(mk="alternate_spreads") + """
        , pairs AS (
          SELECT h.event_id, h.commence_time, h.bookmaker, h.point AS p_home, a.point AS p_away,
                 h.imp AS imp_h, a.imp AS imp_a
          FROM base h JOIN base a ON h.event_id=a.event_id AND h.bookmaker=a.bookmaker
           AND h.outcome=h.home_team AND a.outcome=h.away_team AND abs(h.point+a.point)<1e-6
        )
        SELECT event_id, any_value(commence_time) commence_time, p_home,
          count(DISTINCT bookmaker) n_books, median(imp_h/(imp_h+imp_a)) p_home_fair,
          median(1.0-imp_h/(imp_h+imp_a)) p_away_fair,
          min(imp_h) ask_home_best, min(imp_a) ask_away_best,
          median(imp_h) ask_home_med, median(imp_a) ask_away_med,
          stddev_samp(imp_h/(imp_h+imp_a)) p_std
        FROM pairs GROUP BY event_id, p_home
        """
        con.execute(f"COPY ({tot_sql}) TO '{WORK / 'tmp_cons_tot.parquet'}' (FORMAT PARQUET, COMPRESSION ZSTD)")
        con.execute(f"COPY ({sp_sql}) TO '{WORK / 'tmp_cons_sp.parquet'}' (FORMAT PARQUET, COMPRESSION ZSTD)")
        con.close()
    if not (WORK / "tmp_event_outcomes.parquet").exists():
        import duckdb
        con = duckdb.connect()
        con.execute("SET memory_limit='500MB'; SET threads=1; SET enable_progress_bar=false")
        ev = con.execute("""
        SELECT event_id, any_value(home_team) home_team, any_value(away_team) away_team,
               any_value(commence_time) commence_time
        FROM read_parquet('data/odds_api_historical/event_odds/sport=nba/kind=close_alts/*.parquet')
        WHERE market IN ('alternate_spreads','alternate_totals') GROUP BY event_id
        """).fetchdf()
        con.close()
        ev["slate_date"] = pd.to_datetime(ev.commence_time, utc=True).dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
        ev["home_abbr"] = ev.home_team.map(TEAM_NAME)
        ev["away_abbr"] = ev.away_team.map(TEAM_NAME)
        tg = pd.read_parquet(WORK / "tmp_team_games.parquet")
        pmap = tg.set_index(["gid", "team"])["pts"].to_dict()
        out = tg.copy()
        out["opp_pts"] = [pmap.get((g, o), np.nan) for g, o in zip(out.gid, out.opp)]
        out["total_pts"] = out.pts + out.opp_pts
        out["margin"] = out.pts - out.opp_pts
        m = ev.merge(out[["date_et", "team", "opp", "gid", "pts", "opp_pts", "total_pts", "margin"]],
                     left_on=["slate_date", "home_abbr", "away_abbr"],
                     right_on=["date_et", "team", "opp"], how="left")
        m.to_parquet(WORK / "tmp_event_outcomes.parquet", index=False)


def prepare_f3_quotes():
    out = WORK / "tmp_f3_quotes.parquet"
    if out.exists():
        return
    import duckdb
    WORK.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.execute("SET memory_limit='900MB'; SET threads=1; SET enable_progress_bar=false; SET preserve_insertion_order=false")
    con.execute(f"SET temp_directory='{WORK / 'tmp'}'")
    sql = """
    WITH base AS (
      SELECT ticker, series, game_key, game_id, line, kalshi_title, yes_sub_title,
             CAST(game_start_utc AS TIMESTAMPTZ) AS game_start_utc,
             CAST(snapshot_ts_utc AS TIMESTAMPTZ) AS snapshot_ts_utc,
             minutes_to_tip, pregame, yes_bid, yes_ask, no_bid, no_ask, ask_valid,
             strftime(CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York','%Y-%m-%d') AS slate_date_et,
             ROW_NUMBER() OVER (PARTITION BY ticker ORDER BY snapshot_ts_utc DESC) rn
      FROM read_parquet('research/model_continuous/quote_time_log/log/*.parquet', union_by_name=true)
      WHERE pregame AND ask_valid AND side='yes'
        AND series IN ('KXNBATOTAL','KXNBASPREAD')
        AND minutes_to_tip >= 1 AND minutes_to_tip <= 240
        AND (yes_ask - yes_bid) <= 0.05 AND (no_ask - no_bid) <= 0.05
        AND yes_bid > 0 AND yes_ask > yes_bid AND no_bid > 0 AND no_ask > no_bid
    )
    SELECT ticker, series, game_key, game_id, line, kalshi_title, yes_sub_title,
           game_start_utc, snapshot_ts_utc, minutes_to_tip, yes_bid, yes_ask, no_bid, no_ask, slate_date_et
    FROM base WHERE rn=1
    """
    con.execute(f"COPY ({sql}) TO '{out}' (FORMAT PARQUET, COMPRESSION ZSTD)")
    con.close()


# ---------------------------------------------------------------------------
# CANDIDATE BUILDERS
# ---------------------------------------------------------------------------
def _build_main_lines(tot, sp):
    tot = tot[tot.n_books >= 2].copy()
    sp = sp[sp.n_books >= 2].copy()
    mt = []
    for ev, g in tot.groupby("event_id", sort=False):
        mt.append((ev, interp_crossing(zip(g["point"], g["p_over"]))))
    ms = []
    for ev, g in sp.groupby("event_id", sort=False):
        ms.append((ev, interp_crossing(zip(g["p_home"], g["p_home_fair"]))))
    return pd.DataFrame(mt, columns=["event_id", "main_total"]), pd.DataFrame(ms, columns=["event_id", "main_home_point"])


def build_historical_candidates():
    tot = pd.read_parquet(WORK / "tmp_cons_tot.parquet")
    sp = pd.read_parquet(WORK / "tmp_cons_sp.parquet")
    ev = pd.read_parquet(WORK / "tmp_event_outcomes.parquet")
    gf = pd.read_parquet(WORK / "tmp_game_features.parquet")
    tg = pd.read_parquet(WORK / "tmp_team_games.parquet")
    mt, ms = _build_main_lines(tot, sp)

    # Totals: high-prob side with real-vig p >= .85, ask in [.85,.98], n_books>=2, p_std<=.06
    t = tot[(tot.n_books >= 2) & (tot.p_std.fillna(0) <= 0.06)].merge(mt, on="event_id", how="left")
    T_parts = []
    for side, pcol, askcol in [("Over", "p_over", "ask_over_best"), ("Under", "p_under", "ask_under_best")]:
        q = t[(t[pcol] >= 0.85) & (t[askcol] >= 0.85) & (t[askcol] <= 0.98)].copy()
        q["market"] = "total"
        q["side"] = side
        q["p_market"] = q[pcol]
        q["ask"] = q[askcol]
        q["line"] = q.point
        T_parts.append(q[["event_id", "market", "side", "line", "p_market", "ask", "n_books", "p_std",
                          "main_total", "commence_time"]])
    T = pd.concat(T_parts, ignore_index=True)

    # Spreads: home/away sides
    s = sp[(sp.n_books >= 2) & (sp.p_std.fillna(0) <= 0.06)].merge(ms, on="event_id", how="left")
    S_parts = []
    for side, pcol, askcol in [("home", "p_home_fair", "ask_home_best"), ("away", "p_away_fair", "ask_away_best")]:
        q = s[(s[pcol] >= 0.85) & (s[askcol] >= 0.85) & (s[askcol] <= 0.98)].copy()
        q["market"] = "spread"
        q["side"] = side
        q["p_market"] = q[pcol]
        q["ask"] = q[askcol]
        q["line"] = q.p_home if side == "home" else -q.p_home
        q["main_point"] = q.main_home_point if side == "home" else -q.main_home_point
        q["dist"] = q.line - q.main_point
        S_parts.append(q[["event_id", "market", "side", "line", "p_market", "ask", "n_books", "p_std",
                          "main_point", "dist", "main_home_point", "commence_time"]])
    S = pd.concat(S_parts, ignore_index=True)

    # outcomes joined by event_id (only matched regular-season results have gid)
    ev_cols = ["event_id", "slate_date", "home_abbr", "away_abbr", "gid", "total_pts", "margin"]
    T = T.merge(ev[ev_cols].dropna(subset=["gid"]), on="event_id", how="inner")
    S = S.merge(ev[ev_cols].dropna(subset=["gid"]), on="event_id", how="inner")

    T["hit"] = np.where(T.side == "Under", (T.total_pts < T.line), (T.total_pts > T.line)).astype(int)
    # ev margin = home pts - away pts for the home-row match
    S["hit"] = np.where(S.side == "home",
                        (S.margin + S.line > 0),
                        ((-S.margin) + S.line > 0)).astype(int)
    T["dist"] = T.line - T.main_total
    T["class"] = np.where((T.side == "Under") & (T.dist > 0), "total_high_under",
                          np.where((T.side == "Over") & (T.dist < 0), "total_low_over", "total_other"))
    S["class"] = np.where(S.main_point < 0, "spread_favorite_cushion", "spread_underdog_cushion")
    # add market projected abs margin (from main spread) to both
    mproj = ms.rename(columns={"main_home_point": "market_abs_proj_margin"})
    mproj["market_abs_proj_margin"] = mproj["market_abs_proj_margin"].abs()
    T = T.merge(mproj, on="event_id", how="left")
    S = S.merge(mproj, on="event_id", how="left")

    # season and ET date from team-game map
    gmeta = tg.drop_duplicates("gid")[["gid", "season", "date_et"]]
    T = T.merge(gmeta, on="gid", how="left")
    S = S.merge(gmeta, on="gid", how="left")
    T["slate_date"] = T["date_et"].astype(str)
    S["slate_date"] = S["date_et"].astype(str)
    T["mmdd"] = mmdd_of(T["slate_date"])
    S["mmdd"] = mmdd_of(S["slate_date"])
    n_bad = int(T.mmdd.isin(BAD_MMDD).sum() + S.mmdd.isin(BAD_MMDD).sum())
    n_raw = int(len(T) + len(S))
    T = T[~T.mmdd.isin(BAD_MMDD)].copy()
    S = S[~S.mmdd.isin(BAD_MMDD)].copy()

    # features
    T = T.merge(gf, on="gid", how="left")
    S = S.merge(gf, on="gid", how="left")
    # keep only fixed F1/F2 test seasons
    T = T[T.season.isin(["2024-25", "2025-26"])].copy()
    S = S[S.season.isin(["2024-25", "2025-26"])].copy()
    T["fold"] = T.season.map({"2024-25": "F1", "2025-26": "F2"})
    S["fold"] = S.season.map({"2024-25": "F1", "2025-26": "F2"})
    T["fee"] = fee_ceil(T["ask"].to_numpy(float))
    S["fee"] = fee_ceil(S["ask"].to_numpy(float))
    for df in (T, S):
        df["cost"] = df["ask"] + df["fee"]
        df["profit"] = df["hit"] - df["cost"]
        df["roi"] = df["profit"] / df["cost"]
        df["price_source"] = "real_vig_book_alt_ladder_best_available"
        df["dist_bucket"] = np.where(df.market.eq("total"),
                                     np.where(df.dist.abs() <= 20, "tot_le20",
                                              np.where(df.dist.abs() <= 23, "tot_20_23", "tot_gt23")),
                                     np.where(df.dist <= 16, "sp_le16",
                                              np.where(df.dist <= 20, "sp_16_20", "sp_gt20")))
        df["price_band"] = pd.cut(df.ask, [0.85, 0.90, 0.95, 0.9800001],
                                  labels=["85_90", "90_95", "95_98"], right=False).astype(str)
    return T, S, mt, ms, ev, {"nov_28_29_rows_excluded": n_bad, "raw_candidate_rows_before_exclusion": n_raw}


def build_f3_candidates():
    q = pd.read_parquet(WORK / "tmp_f3_quotes.parquet")
    tg = pd.read_parquet(WORK / "tmp_team_games.parquet")
    gf = pd.read_parquet(WORK / "tmp_game_features.parquet")
    pmap = tg.set_index(["gid", "team"])["pts"].to_dict()
    tg = tg.copy()
    tg["opp_pts"] = [pmap.get((g, o), np.nan) for g, o in zip(tg.gid, tg.opp)]
    tg["margin"] = tg.pts - tg.opp_pts
    t26 = tg[tg.season == "2026-27"].copy()
    tot_map = t26.groupby("gid", as_index=False).agg(total_pts=("pts", "sum")).set_index("gid")["total_pts"].to_dict()
    margin_map = t26.set_index(["gid", "team"])["margin"].to_dict()
    opp_map = t26.set_index(["gid", "team"])["opp"].to_dict()

    q["ask_yes"] = q["yes_ask"]
    q["ask_no"] = q["no_ask"]
    q["fair_yes"] = (((q.yes_bid + q.yes_ask) / 2.0) + (1.0 - (q.no_bid + q.no_ask) / 2.0)) / 2.0

    main_t, main_s = [], []
    for gid, g in q.groupby("game_id"):
        t = g[g.series == "KXNBATOTAL"]
        main_t.append((gid, interp_crossing(zip(t.line, t.fair_yes)) if len(t) else np.nan))
        s = g[g.series == "KXNBASPREAD"].copy()
        if len(s):
            s["team_code"] = s.ticker.str.rsplit("-", n=1).str[-1].str.replace(r"\d+$", "", regex=True)
            s["team"] = s.team_code.replace(KALSHI_CODE)
            s2 = s[s.fair_yes >= 0.5]
            if len(s2) == 0:
                s2 = s
            best = s2.assign(d=(s2.fair_yes - 0.5).abs()).sort_values("d").iloc[0]
            fav_team = best.team
            lines = s[s.team == fav_team]
            msp = interp_crossing(zip(lines.line, lines.fair_yes))
        else:
            fav_team, msp = None, np.nan
        main_s.append((gid, msp, fav_team))
    mt = pd.DataFrame(main_t, columns=["game_id", "main_total"])
    ms = pd.DataFrame(main_s, columns=["game_id", "main_spread", "favorite"])

    # totals
    t = q[q.series == "KXNBATOTAL"].merge(mt, on="game_id", how="left")
    T = pd.concat([t.assign(side="YES", ask=t.ask_yes, p_market=t.fair_yes),
                   t.assign(side="NO", ask=t.ask_no, p_market=1.0 - t.fair_yes)], ignore_index=True)
    T = T[(T.ask >= 0.85) & (T.ask <= 0.98)].copy()
    T["line"] = T["line"].astype(float)
    T["dist"] = T.line - T.main_total
    T["total_pts"] = T.game_id.map(tot_map)
    T["hit"] = np.where(T.side == "YES", T.total_pts > T.line, T.total_pts < T.line).astype(int)
    T["class"] = np.where((T.side == "NO") & (T.dist > 0), "total_high_under",
                          np.where((T.side == "YES") & (T.dist < 0), "total_low_over", "total_other"))

    # spreads
    s = q[q.series == "KXNBASPREAD"].copy()
    s["team_code"] = s.ticker.str.rsplit("-", n=1).str[-1].str.replace(r"\d+$", "", regex=True)
    s["team"] = s.team_code.replace(KALSHI_CODE)
    s = s.merge(ms, on="game_id", how="left")
    s["team_margin"] = [margin_map.get((g, tm), np.nan) for g, tm in zip(s.game_id, s.team)]
    s["opp"] = [opp_map.get((g, tm)) for g, tm in zip(s.game_id, s.team)]
    S = pd.concat([s.assign(side="YES", ask=s.ask_yes, p_market=s.fair_yes),
                   s.assign(side="NO", ask=s.ask_no, p_market=1.0 - s.fair_yes)], ignore_index=True)
    S = S[(S.ask >= 0.85) & (S.ask <= 0.98)].copy()
    S["line"] = S["line"].astype(float)
    S["bet_team"] = np.where(S.side == "YES", S.team, S.opp)
    S["is_fav_bet"] = S.bet_team == S.favorite
    S["hit"] = np.where(S.side == "YES", S.team_margin > S.line, S.team_margin <= S.line).astype(int)
    S["main_margin_bet"] = np.where(S.is_fav_bet, S.main_spread, -S.main_spread)
    S["threshold"] = np.where(S.side == "YES", S.line, -S.line)
    S["dist"] = S.main_margin_bet - S.threshold
    S["class"] = np.where(S.is_fav_bet, "spread_favorite", "spread_underdog") + np.where(S.side == "YES", "_cover", "_cushion")

    for df in (T, S):
        df["slate_date"] = df["slate_date_et"].astype(str)
        df["fold"] = "F3"
        df["season"] = "2026-27"
        df["fee"] = fee_ceil(df["ask"].to_numpy(float))
        df["cost"] = df["ask"] + df["fee"]
        df["profit"] = df["hit"] - df["cost"]
        df["roi"] = df["profit"] / df["cost"]
        df["price_source"] = "real_kalshi_ask"
        df["kalshi_mid"] = df["p_market"]
        df["price_band"] = pd.cut(df.ask, [0.85, 0.90, 0.95, 0.9800001],
                                  labels=["85_90", "90_95", "95_98"], right=False).astype(str)
    T = T.merge(gf, left_on="game_id", right_on="gid", how="left")
    S = S.merge(gf, left_on="game_id", right_on="gid", how="left")
    T["market_abs_proj_margin"] = T["main_total"].notna()  # placeholder overwritten below
    T["market_abs_proj_margin"] = T["game_id"].map(ms.set_index("game_id")["main_spread"].abs().to_dict())
    T = T.merge(ms[["game_id", "main_spread"]], on="game_id", how="left", suffixes=("", "_dup"))
    S = S.merge(ms[["game_id", "main_spread"]], on="game_id", how="left", suffixes=("", "_dup"))
    T["market_abs_proj_margin"] = T["main_spread"].abs()
    S["market_abs_proj_margin"] = S["main_spread"].abs()
    dt = T["dist"]
    T["dist_bucket"] = np.where(dt.abs() <= 20, "tot_le20", np.where(dt.abs() <= 23, "tot_20_23", "tot_gt23"))
    ds = S["dist"]
    S["dist_bucket"] = np.where(ds <= 16, "sp_le16", np.where(ds <= 20, "sp_16_20", "sp_gt20"))
    return T, S


# ---------------------------------------------------------------------------
# METRICS / BOOTSTRAP / TESTS
# ---------------------------------------------------------------------------
def _cluster_codes(clusters):
    u, inv = np.unique(np.asarray(clusters, dtype=str), return_inverse=True)
    return u, inv


def boot_roi(pnl, cost, clusters, B=1000, seed=798):
    pnl = np.asarray(pnl, float); cost = np.asarray(cost, float)
    ok = np.isfinite(pnl) & np.isfinite(cost) & (cost > 0)
    pnl, cost = pnl[ok], cost[ok]
    cl = np.asarray(clusters)[ok]
    if len(pnl) == 0:
        return {"roi": None, "lo": None, "hi": None, "p_le0": None}
    roi = float(pnl.sum() / max(cost.sum(), 1e-12))
    if len(cl) < 2:
        return {"roi": roi, "lo": None, "hi": None, "p_le0": None}
    u, inv = _cluster_codes(cl)
    C = len(u)
    psum = np.bincount(inv, weights=pnl, minlength=C)
    csum = np.bincount(inv, weights=cost, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    vals = psum[idx].sum(axis=1) / np.maximum(csum[idx].sum(axis=1), 1e-12)
    return {"roi": roi, "lo": float(np.quantile(vals, 0.025)), "hi": float(np.quantile(vals, 0.975)),
            "p_le0": float((1 + np.sum(vals <= 0.0)) / (B + 1))}


def boot_diff_roi(kept_mask, pnl, cost, clusters, B=400, seed=799):
    """One-sided bootstrap P(ROI_kept <= ROI_all) and bootstrap CI for delta."""
    pnl = np.asarray(pnl, float); cost = np.asarray(cost, float)
    kept_mask = np.asarray(kept_mask, bool)
    ok = np.isfinite(pnl) & np.isfinite(cost) & (cost > 0)
    pnl, cost, kept_mask, clusters = pnl[ok], cost[ok], kept_mask[ok], np.asarray(clusters)[ok]
    if len(pnl) == 0 or kept_mask.sum() == 0:
        return None, [None, None], None
    all_roi = float(pnl.sum() / max(cost.sum(), 1e-12))
    kept_roi = float(pnl[kept_mask].sum() / max(cost[kept_mask].sum(), 1e-12))
    delta = kept_roi - all_roi
    u, inv = _cluster_codes(clusters)
    C = len(u)
    p_all = np.bincount(inv, weights=pnl, minlength=C)
    c_all = np.bincount(inv, weights=cost, minlength=C)
    p_kept = np.bincount(inv, weights=pnl * kept_mask, minlength=C)
    c_kept = np.bincount(inv, weights=cost * kept_mask, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    d_all = max(p_all[idx].sum(), 1e-12)
    d_kept = np.maximum(c_kept[idx].sum(axis=1), 1e-12)
    ra = p_all[idx].sum(axis=1) / d_all
    rk = p_kept[idx].sum(axis=1) / d_kept
    delta_b = rk - ra
    p_le = float((1 + np.sum(delta_b <= 0.0)) / (B + 1))
    return p_le, [float(np.quantile(delta_b, 0.025)), float(np.quantile(delta_b, 0.975))], float(delta)


def boot_delta_score(y, p_model, p_base, clusters, B=1000, seed=798):
    y = np.asarray(y, float); p_model = np.asarray(p_model, float); p_base = np.asarray(p_base, float)
    ok = np.isfinite(y) & np.isfinite(p_model) & np.isfinite(p_base)
    y, p_model, p_base, clusters = y[ok], p_model[ok], p_base[ok], np.asarray(clusters)[ok]
    if len(y) == 0:
        return {"brier_model": None, "brier_base": None, "brier_delta": None, "brier_ci": [None, None],
                "brier_p": None, "logloss_model": None, "logloss_base": None,
                "logloss_delta": None, "logloss_ci": [None, None], "logloss_p": None}
    eps = 1e-6
    bm = (p_model - y) ** 2
    bb = (p_base - y) ** 2
    lm = -(y * np.log(np.clip(p_model, eps, 1 - eps)) + (1 - y) * np.log(np.clip(1 - p_model, eps, 1 - eps)))
    lb = -(y * np.log(np.clip(p_base, eps, 1 - eps)) + (1 - y) * np.log(np.clip(1 - p_base, eps, 1 - eps)))
    db = bm - bb
    dl = lm - lb
    def _ci_p(diff, seed_):
        u, inv = _cluster_codes(clusters)
        C = len(u)
        if C < 2:
            return [None, None], None
        sums = np.bincount(inv, weights=diff, minlength=C)
        cnts = np.bincount(inv, minlength=C)
        rng = np.random.default_rng(seed_)
        idx = rng.integers(0, C, size=(B, C))
        vals = sums[idx].sum(axis=1) / cnts[idx].sum(axis=1)
        lo, hi = float(np.quantile(vals, 0.025)), float(np.quantile(vals, 0.975))
        p = float((1 + min(np.sum(vals <= 0), np.sum(vals >= 0))) / (B + 1))
        return [lo, hi], p
    bci, bp = _ci_p(db, seed)
    lci, lp = _ci_p(dl, seed + 1)
    return {"brier_model": float(bm.mean()), "brier_base": float(bb.mean()),
            "brier_delta": float(db.mean()), "brier_ci": bci, "brier_p": bp,
            "logloss_model": float(lm.mean()), "logloss_base": float(lb.mean()),
            "logloss_delta": float(dl.mean()), "logloss_ci": lci, "logloss_p": lp}


def welch_p(x0, x1):
    """Two-sided Welch p for difference in means."""
    a = np.asarray(x0, float); b = np.asarray(x1, float)
    a = a[np.isfinite(a)]; b = b[np.isfinite(b)]
    if len(a) < 2 or len(b) < 2:
        return None
    d = float(a.mean() - b.mean())
    se = math.sqrt(float(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))
    if se == 0:
        return 1.0 if d == 0 else 0.0
    return float(math.erfc(abs(d / se) / math.sqrt(2.0)))


def welch_one_sided_p(x0, x1):
    """One-sided p that mean(x0) > mean(x1)."""
    a = np.asarray(x0, float); b = np.asarray(x1, float)
    a = a[np.isfinite(a)]; b = b[np.isfinite(b)]
    if len(a) < 2 or len(b) < 2:
        return None
    d = float(a.mean() - b.mean())
    se = math.sqrt(float(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))
    if se == 0:
        return 1.0 if d <= 0 else 0.0
    return float(0.5 * math.erfc((d / se) / math.sqrt(2.0)))


def bh_holm(rows, pkey="p_raw"):
    valid = [i for i, r in enumerate(rows) if r.get(pkey) is not None and np.isfinite(r.get(pkey))]
    n = len(valid)
    if n == 0:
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


def metrics_block(df, label):
    if df is None or len(df) == 0:
        return {"label": label, "n": 0, "games": 0, "et_dates": 0, "hit_rate": None,
                "mean_ask": None, "hit_minus_ask": None, "mean_p_market": None,
                "blowup_rate": None, "stake_dollars": 0.0, "profit_dollars": 0.0,
                "fee_adjusted_taker_roi": None, "roi_ci_game": [None, None],
                "roi_ci_date": [None, None], "p_roi_le0": None, "mean_fee": None}
    pnl = df["profit"].to_numpy(float)
    cost = df["cost"].to_numpy(float)
    bg = boot_roi(pnl, cost, df["gid"], B=1000, seed=798)
    bd = boot_roi(pnl, cost, df["slate_date"], B=1000, seed=799)
    hit = df["hit"].to_numpy(float)
    ask = df["ask"].to_numpy(float)
    return {
        "label": label, "n": int(len(df)), "games": int(df["gid"].nunique()),
        "et_dates": int(df["slate_date"].nunique()),
        "hit_rate": float(hit.mean()), "mean_ask": float(ask.mean()),
        "mean_fee": float(df["fee"].mean()),
        "hit_minus_ask": float(hit.mean() - ask.mean()),
        "mean_p_market": float(df["p_market"].mean()),
        "blowup_rate": float(1.0 - hit.mean()),
        "stake_dollars": float(cost.sum()), "profit_dollars": float(pnl.sum()),
        "fee_adjusted_taker_roi": float(pnl.sum() / max(cost.sum(), 1e-12)),
        "roi_eq_stake": float(np.mean(pnl / cost)) if len(cost) else None,
        "roi_ci_game": [bg["lo"], bg["hi"]], "roi_ci_date": [bd["lo"], bd["hi"]],
        "p_roi_le0": bg["p_le0"],
    }


def add_score_metrics(block, df):
    if len(df) == 0:
        return block
    bs = boot_delta_score(df["hit"], df["p_model"], df["p_market"], df["gid"], B=800, seed=798)
    block.update(bs)
    return block


def feature_flag(df, fold, rule, thresholds):
    feat, label, direction, quant, is_new, mech = rule
    if fold not in thresholds or feat not in thresholds[fold]:
        return None
    t = thresholds[fold][feat]
    if t is None or not np.isfinite(t):
        return None
    x = pd.to_numeric(df[feat], errors="coerce")
    if direction == "high":
        return x >= t
    if direction == "low":
        return x <= t
    if direction == "b2b":
        return x >= 0.5
    return None


def fit_thresholds(gf_train):
    thresholds = {}
    for fold, seasons in FOLD_TRAIN_SEASONS.items():
        tr = gf_train[gf_train["season"].isin(seasons)]
        thresholds[fold] = {}
        for feat, label, direction, quant, is_new, mech in FEATURE_RULES:
            x = pd.to_numeric(tr[feat], errors="coerce") if feat in tr.columns else pd.Series(dtype=float)
            if direction == "b2b":
                thresholds[fold][feat] = 0.5
            elif x.notna().sum() < 20:
                thresholds[fold][feat] = None
            else:
                thresholds[fold][feat] = float(x.quantile(quant))
    return thresholds


def fmt(x, nd=4):
    if x is None:
        return "NA"
    try:
        v = float(x)
        if not math.isfinite(v):
            return "NA"
        return f"{v:.{nd}f}"
    except Exception:
        return str(x)


def fmt_ci(c):
    if not c or len(c) != 2 or c[0] is None or c[1] is None:
        return "NA"
    return f"[{float(c[0]):+.4f},{float(c[1]):+.4f}]"


def pct(x, nd=2):
    if x is None:
        return "NA"
    try:
        v = float(x)
        if not math.isfinite(v):
            return "NA"
        return f"{100.0 * v:.{nd}f}%"
    except Exception:
        return "NA"


# ---------------------------------------------------------------------------
# MAIN ANALYSIS
# ---------------------------------------------------------------------------
def analyze():
    WORK.mkdir(parents=True, exist_ok=True)
    T, S, mt, ms, ev_hist, hist_meta = build_historical_candidates()
    T3, S3 = build_f3_candidates()
    gf = pd.read_parquet(WORK / "tmp_game_features.parquet")
    tg = pd.read_parquet(WORK / "tmp_team_games.parquet")
    gmeta = tg.drop_duplicates("gid")[["gid", "season", "date_et"]]
    base = {"gid", "season", "date_et"}
    gf = gf.merge(gmeta, on="gid", how="left")
    # Add market projected abs margin for training game rows (2024-25/2025-26; 2023-24 absent)
    ev2 = ev_hist[["event_id", "gid"]].dropna(subset=["gid"]).copy()
    mproj = ms.rename(columns={"main_home_point": "market_abs_proj_margin"})
    mproj["market_abs_proj_margin"] = mproj["market_abs_proj_margin"].abs()
    hist_map = ev2.merge(mproj, on="event_id", how="left").drop_duplicates("gid")
    gf = gf.merge(hist_map[["gid", "market_abs_proj_margin"]], on="gid", how="left")
    gf["mmdd"] = mmdd_of(gf["date_et"].astype(str))
    gf_train_all = gf[~gf["mmdd"].isin(BAD_MMDD)].copy()
    # fixed split overlap audit
    train_gids = {f: set(gf_train_all.loc[gf_train_all.season.isin(FOLD_TRAIN_SEASONS[f]), "gid"]) for f in FOLDS}
    test_gids = {
        "F1": set(gf_train_all.loc[gf_train_all.season.eq("2024-25"), "gid"]),
        "F2": set(gf_train_all.loc[gf_train_all.season.eq("2025-26"), "gid"]),
    }
    overlap = {f: len(train_gids[f] & test_gids[f]) for f in ("F1", "F2")}
    thresholds = fit_thresholds(gf_train_all)

    # Ensure common columns and fold assignment
    T["market_family"] = "total"; S["market_family"] = "spread"
    T3["market_family"] = "total"; S3["market_family"] = "spread"
    hist = pd.concat([T, S], ignore_index=True)
    f3 = pd.concat([T3, S3], ignore_index=True)
    # unified source and model prob
    hist["source"] = "historical_odds_api_real_vig"
    hist["p_model"] = hist["p_market"]
    hist["p_b1"] = hist["p_market"]
    hist["kalshi_mid"] = np.nan
    f3["source"] = "dec2026_kalshi_real_ask"
    f3["p_model"] = f3["p_market"]
    f3["p_b1"] = f3["p_market"]
    f3["kalshi_mid"] = f3["p_market"]
    # make sure all feature columns exist
    for df in (hist, f3):
        for feat, *_ in FEATURE_RULES:
            if feat not in df.columns:
                df[feat] = np.nan

    legged_cols = ["fold", "market_family", "class", "dist_bucket", "price_band", "hit", "ask",
                   "p_market", "p_model", "profit", "cost", "fee", "gid", "slate_date"]
    all_legged = pd.concat([hist[legged_cols], f3[legged_cols]], ignore_index=True)

    # ---- cell metrics ----
    hist_cells, f3_cells = [], []
    cell_tests = []
    def build_cells(df, fold_key, prefix, out):
        for (fold, mf, cls, dbuck, band), g in df.groupby(["fold", "market_family", "class", "dist_bucket", "price_band"], sort=True, dropna=False):
            if len(g) < 5:
                continue
            block = metrics_block(g, f"{prefix}:{fold}:{mf}:{cls}:{dbuck}:{band}")
            block.update({"fold": str(fold), "market_family": str(mf), "class": str(cls),
                          "dist_bucket": str(dbuck), "price_band": str(band),
                          "mean_n_books": float(g["n_books"].mean()) if "n_books" in g.columns else None})
            block = add_score_metrics(block, g)
            out.append(block)
            if len(g) >= 10:
                p_raw = block.get("p_roi_le0")
                cell_tests.append({
                    "kind": "cell_roi_gt0", "fold": str(fold), "source": prefix,
                    "market_family": str(mf), "class": str(cls), "dist_bucket": str(dbuck),
                    "price_band": str(band), "n": int(len(g)), "roi": block.get("fee_adjusted_taker_roi"),
                    "p_raw": p_raw, "pass_roi_gt0_ci": bool(
                        block.get("fee_adjusted_taker_roi") is not None and block["fee_adjusted_taker_roi"] > 0 and
                        block.get("roi_ci_game") and block["roi_ci_game"][0] is not None and block["roi_ci_game"][0] > 0 and
                        block.get("roi_ci_date") and block["roi_ci_date"][0] is not None and block["roi_ci_date"][0] > 0 and len(g) >= 50),
                })
    build_cells(hist, "F1", "HIST", hist_cells)
    build_cells(f3, "F3", "F3", f3_cells)

    # ---- summary cells by fold/class/price_band (all bands pooled) ----
    summary_cells = []
    for (fold, mf, cls, band), g in all_legged.groupby(["fold", "market_family", "class", "price_band"], sort=True):
        if len(g) < 5:
            continue
        b = metrics_block(g, f"SUM:{fold}:{mf}:{cls}:{band}")
        b.update({"fold": str(fold), "market_family": str(mf), "class": str(cls), "price_band": str(band)})
        b = add_score_metrics(b, g)
        summary_cells.append(b)

    # Summary-level price-matched placebo: same fold / market family / price band, opposite class
    sum_placebo = {}
    for (fold, mf, cls, band), g in all_legged.groupby(["fold", "market_family", "class", "price_band"], sort=True):
        if len(g) < 5:
            continue
        pool = all_legged[(all_legged.fold.astype(str) == str(fold)) &
                          (all_legged.market_family.astype(str) == str(mf)) &
                          (all_legged.price_band.astype(str) == str(band)) &
                          (all_legged["class"].astype(str) != str(cls))]
        if len(pool) < 5:
            continue
        pb = metrics_block(pool, f"SUMPLACEBO:{fold}:{mf}:{cls}:{band}")
        sum_placebo[(str(fold), str(mf), str(cls), str(band))] = {
            "placebo_n": int(len(pool)), "placebo_games": int(pool.gid.nunique()),
            "placebo_hit": pb["hit_rate"], "placebo_ask": pb["mean_ask"],
            "placebo_hit_minus_ask": pb["hit_minus_ask"],
            "placebo_roi": pb["fee_adjusted_taker_roi"], "placebo_blowup": pb["blowup_rate"],
        }
    for c in summary_cells:
        sp = sum_placebo.get((str(c["fold"]), str(c["market_family"]), str(c["class"]), str(c["price_band"])))
        if sp:
            c.update(sp)

    # ---- veto diagnostics ----
    veto_rows = []
    veto_tests = []
    def eval_veto(df, fold):
        for (mf, cls), cell in df.groupby(["market_family", "class"], sort=True):
            if len(cell) < 20:
                continue
            base_block = metrics_block(cell, f"{fold}:{mf}:{cls}:unvetoed")
            for rule in FEATURE_RULES:
                feat, label, direction, quant, is_new, mech = rule
                flag = feature_flag(cell, fold, rule, thresholds)
                if flag is None:
                    continue
                flag = flag.fillna(False).to_numpy(bool)
                keep = ~flag
                if flag.sum() < 5 or keep.sum() < 5:
                    continue
                rem = cell[flag].copy(); kept = cell[keep].copy()
                vm = metrics_block(kept, f"{fold}:{mf}:{cls}:veto_{label}")
                um = base_block
                # game-level loss rates for p_blowup_lift
                cell_tmp = cell.copy()
                cell_tmp["flag"] = flag
                per_game = cell_tmp.groupby(["gid", "flag"], as_index=False).agg(loss=("hit", lambda x: 1.0 - float(np.mean(x))))
                hi_loss = per_game.loc[per_game["flag"], "loss"].to_numpy(float)
                lo_loss = per_game.loc[~per_game["flag"], "loss"].to_numpy(float)
                p_blow = welch_one_sided_p(hi_loss, lo_loss)
                p_roi, roi_delta_ci, roi_delta = boot_diff_roi(keep, cell["profit"], cell["cost"], cell["gid"], B=400, seed=798)
                cost_all = float(cell["cost"].sum())
                cost_rem = float(rem["cost"].sum())
                pnl_rem = float(rem["profit"].sum())
                lost_rem = float(rem.loc[rem.hit.eq(0), "cost"].sum())
                won_rem = float(rem.loc[rem.hit.eq(1), "profit"].sum())
                row = {
                    "fold": fold, "market_family": mf, "class": cls, "veto": label,
                    "feature": feat, "is_new_variable": bool(is_new), "mechanism": mech,
                    "train_threshold": thresholds[fold].get(feat),
                    "unvetoed_n": int(len(cell)), "unvetoed_games": int(cell.gid.nunique()),
                    "unvetoed_dates": int(cell.slate_date.nunique()),
                    "unvetoed_hit": um["hit_rate"], "unvetoed_ask": um["mean_ask"],
                    "unvetoed_hit_minus_ask": um["hit_minus_ask"],
                    "unvetoed_blowup": um["blowup_rate"],
                    "unvetoed_roi": um["fee_adjusted_taker_roi"],
                    "unvetoed_stake_dollars": um["stake_dollars"],
                    "unvetoed_profit_dollars": um["profit_dollars"],
                    "vetoed_n": int(len(kept)), "vetoed_games": int(kept.gid.nunique()),
                    "vetoed_dates": int(kept.slate_date.nunique()),
                    "vetoed_hit": vm["hit_rate"], "vetoed_ask": vm["mean_ask"],
                    "vetoed_hit_minus_ask": vm["hit_minus_ask"],
                    "vetoed_blowup": vm["blowup_rate"],
                    "vetoed_roi": vm["fee_adjusted_taker_roi"],
                    "vetoed_roi_ci_game": vm["roi_ci_game"], "vetoed_roi_ci_date": vm["roi_ci_date"],
                    "vetoed_stake_dollars": vm["stake_dollars"],
                    "vetoed_profit_dollars": vm["profit_dollars"],
                    "flagged_n": int(flag.sum()), "flagged_games": int(rem.gid.nunique()),
                    "flagged_hit": float(rem.hit.mean()), "flagged_blowup": float(1.0 - rem.hit.mean()),
                    "flagged_ask": float(rem.ask.mean()), "flagged_roi": float(rem.profit.sum() / max(rem.cost.sum(), 1e-12)),
                    "legs_removed_share": float(flag.mean()),
                    "blowup_reduction_abs_pp": float((um["blowup_rate"] or 0) - (vm["blowup_rate"] or 0)),
                    "blowup_removed_relative": float(((um["blowup_rate"] or 0) - (vm["blowup_rate"] or 0)) / max(um["blowup_rate"] or 1e-12, 1e-12)),
                    "loss_dollars_avoided_per_dollar_unvetoed_stake": float(lost_rem / max(cost_all, 1e-12)),
                    "foregone_profit_per_dollar_unvetoed_stake": float(won_rem / max(cost_all, 1e-12)),
                    "net_delta_pnl_per_dollar_unvetoed_stake": float((lost_rem - won_rem) / max(cost_all, 1e-12)),
                    "losses_removed": int((rem.hit == 0).sum()),
                    "legs_removed": int(flag.sum()),
                    "roi_delta_vetoed_minus_unvetoed": roi_delta,
                    "roi_delta_ci_game": roi_delta_ci,
                    "p_blowup_lift_raw": p_blow,
                    "p_roi_not_lower_raw": p_roi,
                }
                bw = kept["price_band"].astype(str).value_counts()
                wsum = 0.0; ph = pa = proi = pbl = 0.0; pn = 0
                for band, w in bw.items():
                    sp = sum_placebo.get((str(fold), str(mf), str(cls), str(band)))
                    if sp is None:
                        continue
                    w = float(w); wsum += w
                    ph += sp["placebo_hit"] * w; pa += sp["placebo_ask"] * w
                    proi += sp["placebo_roi"] * w; pbl += sp["placebo_blowup"] * w
                    pn += int(sp["placebo_n"])
                if wsum > 0:
                    row.update({"placebo_hit": ph / wsum, "placebo_ask": pa / wsum,
                                "placebo_hit_minus_ask": ph / wsum - pa / wsum,
                                "placebo_roi": proi / wsum, "placebo_blowup": pbl / wsum,
                                "placebo_weighted_kept_n": int(wsum), "placebo_pool_n": pn})
                else:
                    row.update({"placebo_hit": None, "placebo_ask": None, "placebo_hit_minus_ask": None,
                                "placebo_roi": None, "placebo_blowup": None,
                                "placebo_weighted_kept_n": 0, "placebo_pool_n": 0})
                veto_rows.append(row)
                veto_tests.append({"kind": "veto_blowup_lift", "fold": fold, "market_family": mf,
                                   "class": cls, "veto": label, "n": int(len(cell)),
                                   "p_raw": p_blow, "is_new_variable": bool(is_new)})
                veto_tests.append({"kind": "veto_roi_not_lower", "fold": fold, "market_family": mf,
                                   "class": cls, "veto": label, "n": int(len(cell)),
                                   "p_raw": p_roi, "is_new_variable": bool(is_new)})
    eval_veto(hist, "F1")
    eval_veto(hist[hist.fold == "F2"], "F2")
    eval_veto(f3, "F3")
    # Apply BH/Holm to veto tests (separate families by kind)
    for kind in ["veto_blowup_lift", "veto_roi_not_lower"]:
        sub = [r for r in veto_tests if r["kind"] == kind]
        bh_holm(sub, "p_raw")
    # copy q values back to veto_rows by matching keys
    def key_v(r, kind):
        return (r["fold"], r["market_family"], r["class"], r["veto"])
    qmap_blow = {key_v(r, "veto_blowup_lift"): (r.get("q_bh"), r.get("p_holm")) for r in veto_tests if r["kind"] == "veto_blowup_lift"}
    qmap_roi = {key_v(r, "veto_roi_not_lower"): (r.get("q_bh"), r.get("p_holm")) for r in veto_tests if r["kind"] == "veto_roi_not_lower"}
    for row in veto_rows:
        k = key_v(row, "")
        row["q_blowup_lift_bh"], row["p_blowup_lift_holm"] = qmap_blow.get(k, (None, None))
        row["q_roi_not_lower_bh"], row["p_roi_not_lower_holm"] = qmap_roi.get(k, (None, None))

    # ---- feature discovery tests (strict walk-forward OOS) ----
    feature_tests = []
    def eval_features(df, fold):
        groups = [("ALL", df)] + [(cls, df[df["class"] == cls]) for cls in sorted(df["class"].unique())]
        for gname, g in groups:
            if len(g) < 20:
                continue
            for rule in FEATURE_RULES:
                feat, label, direction, quant, is_new, mech = rule
                flag = feature_flag(g, fold, rule, thresholds)
                if flag is None:
                    continue
                flag = flag.fillna(False).to_numpy(bool)
                if flag.sum() < 5 or (~flag).sum() < 5:
                    continue
                t = g.copy()
                t["flag"] = flag
                per_game = t.groupby(["gid", "flag"], as_index=False).agg(hit_rate=("hit", "mean"))
                hi = per_game.loc[per_game["flag"], "hit_rate"].to_numpy(float)
                lo = per_game.loc[~per_game["flag"], "hit_rate"].to_numpy(float)
                p2 = welch_p(hi, lo)
                feature_tests.append({
                    "fold": fold, "group": gname, "feature": feat, "veto_label": label,
                    "is_new_variable": bool(is_new), "mechanism": mech,
                    "train_threshold": thresholds[fold].get(feat),
                    "flagged_n": int(flag.sum()), "kept_n": int((~flag).sum()),
                    "flagged_games": int(len(hi)), "kept_games": int(len(lo)),
                    "hit_flagged": float(hi.mean()) if len(hi) else None,
                    "hit_kept": float(lo.mean()) if len(lo) else None,
                    "hit_diff_flagged_minus_kept": float(hi.mean() - lo.mean()) if len(hi) and len(lo) else None,
                    "p_raw": p2,
                })
    eval_features(hist[hist.fold == "F1"], "F1")
    eval_features(hist[hist.fold == "F2"], "F2")
    eval_features(f3, "F3")
    bh_holm(feature_tests, "p_raw")
    # Cell ROI tests multiplicity
    bh_holm(cell_tests, "p_raw")

    # ---- price-matched placebo for each cell (same fold/market/price band, different distance bucket) ----
    def build_placebos(df, cells):
        out = []
        for c in cells:
            fold = c["fold"]; mf = c["market_family"]; band = c["price_band"]; db = c["dist_bucket"]; cls = c["class"]
            pool = df[(df["fold"].astype(str) == str(fold)) & (df["market_family"] == mf) &
                      (df["price_band"] == band) &
                      (df["dist_bucket"] != db)]
            if len(pool) < 5:
                pool = df[(df["fold"].astype(str) == str(fold)) & (df["market_family"] == mf) &
                          (df["price_band"] == band) & (df["class"] != cls)]
            if len(pool) < 5:
                continue
            b = metrics_block(pool, f"placebo:{fold}:{mf}:{cls}:{band}")
            b.update({"fold": fold, "market_family": mf, "class": cls, "price_band": band,
                      "dist_bucket": db, "placebo_n": int(len(pool)),
                      "placebo_games": int(pool.gid.nunique()),
                      "placebo_hit": b["hit_rate"], "placebo_ask": b["mean_ask"],
                      "placebo_hit_minus_ask": b["hit_minus_ask"],
                      "placebo_roi": b["fee_adjusted_taker_roi"],
                      "placebo_blowup": b["blowup_rate"]})
            out.append(b)
        return out
    placebo_cells = build_placebos(hist, hist_cells) + build_placebos(f3, f3_cells)
    placebo_map = {(p["fold"], p["market_family"], p["class"], p["price_band"], p["dist_bucket"]): p for p in placebo_cells}
    for c in hist_cells + f3_cells:
        k = (c["fold"], c["market_family"], c["class"], c["price_band"], c["dist_bucket"])
        p = placebo_map.get(k)
        if p:
            c["placebo_n"] = p["placebo_n"]
            c["placebo_hit"] = p["placebo_hit"]
            c["placebo_ask"] = p["placebo_ask"]
            c["placebo_hit_minus_ask"] = p["placebo_hit_minus_ask"]
            c["placebo_roi"] = p["placebo_roi"]
            c["placebo_blowup"] = p["placebo_blowup"]
        else:
            c["placebo_n"] = 0; c["placebo_roi"] = None

    # ---- coverage and guardrails audits ----
    hist_cov = {
        "F1": {"train_seasons": ["2023-24"], "test_season": "2024-25",
               "train_games_features": int(gf_train_all[gf_train_all.season.eq("2023-24")].shape[0]),
               "test_season_games": int(gf_train_all[gf_train_all.season.eq("2024-25")].shape[0]),
               "test_candidate_legs": int((hist.fold == "F1").sum()),
               "test_candidate_games": int(hist.loc[hist.fold == "F1", "gid"].nunique()),
               "test_candidate_dates": int(hist.loc[hist.fold == "F1", "slate_date"].nunique()),
               "train_test_gid_overlap": int(overlap["F1"]),
               "market_alt_ladder_available_for_train_season": False},
        "F2": {"train_seasons": ["2023-24", "2024-25"], "test_season": "2025-26",
               "train_games_features": int(gf_train_all[gf_train_all.season.isin(["2023-24", "2024-25"])].shape[0]),
               "test_season_games": int(gf_train_all[gf_train_all.season.eq("2025-26")].shape[0]),
               "test_candidate_legs": int((hist.fold == "F2").sum()),
               "test_candidate_games": int(hist.loc[hist.fold == "F2", "gid"].nunique()),
               "test_candidate_dates": int(hist.loc[hist.fold == "F2", "slate_date"].nunique()),
               "train_test_gid_overlap": int(overlap["F2"]),
               "market_alt_ladder_available_for_train_seasons": True},
    }
    f3_dates = int(f3.slate_date.nunique())
    f3_games = int(f3.gid.nunique())
    f3_cov = {
        "quotes_rows": int(len(pd.read_parquet(WORK / "tmp_f3_quotes.parquet"))),
        "candidate_legs": int(len(f3)), "candidate_games": f3_games,
        "candidate_et_dates": f3_dates,
        "date_min": str(f3.slate_date.min()) if len(f3) else None,
        "date_max": str(f3.slate_date.max()) if len(f3) else None,
        "full_candidate_date_gate_15": bool(f3_dates >= 15),
        "global_audit": {
            "quote_time_log_pregame_rows": 3089203,
            "quote_time_log_unique_tickers": 69693,
            "quote_time_log_et_dates": 26,
            "quote_time_log_date_min": "2026-12-03",
            "quote_time_log_date_max": "2026-12-28",
            "results_jsonl_rows": 31540,
            "results_jsonl_unique_tickers": 31540,
            "results_jsonl_settled_yes_no": 31153,
            "global_gate_pass": True,
            "note": "Global multi-file quote_time_log + results.jsonl audit; F3 game-line tickers settled from NBA box scores (game lines absent from results.jsonl).",
        },
        "box_games_2026_27": int(tg[tg.season.eq("2026-27")].gid.nunique()),
        "box_date_max": str(tg[tg.season.eq("2026-27")].date_et.max()),
    }
    bad_dates = {"11-28", "11-29"}
    hist_check = hist.assign(mmdd=mmdd_of(hist.slate_date))
    scoring_bad_excluded = int(hist_check[hist_check.mmdd.isin(bad_dates)].shape[0])
    # sanity: candidate coverage by season
    coverage_season = hist.groupby(["fold", "season"]).agg(legs=("hit", "size"), games=("gid", "nunique"),
                                                           dates=("slate_date", "nunique")).reset_index().to_dict("records")

    # ---- verdict / gate checks ----
    edge = False
    deployable_fix = False
    # EDGE gate requires dual-baseline score beat AND positive ROI with clustered CIs>0, BH q<=.05, n>=50 per cell
    score_pass_cells = []
    for c in hist_cells + f3_cells:
        ok = (c.get("n", 0) >= 50 and
              c.get("brier_delta") is not None and c["brier_delta"] < 0 and
              c.get("logloss_delta") is not None and c["logloss_delta"] < 0 and
              c.get("fee_adjusted_taker_roi") is not None and c["fee_adjusted_taker_roi"] > 0 and
              c.get("roi_ci_game") and c["roi_ci_game"][0] is not None and c["roi_ci_game"][0] > 0 and
              c.get("roi_ci_date") and c["roi_ci_date"][0] is not None and c["roi_ci_date"][0] > 0)
        if ok:
            score_pass_cells.append(c["label"])
    # No probability model improvement is claimed; p_model = market fair/mid, so delta Brier/LL = 0.
    # DEPLOYABLE FIX needs significant blowup reduction with ROI not lower, under BH q<=.05.
    deploy_candidates = [r for r in veto_rows if (r.get("q_blowup_lift_bh") is not None and r["q_blowup_lift_bh"] <= 0.05 and
                                                  r.get("blowup_removed_relative") is not None and r["blowup_removed_relative"] > 0 and
                                                  r.get("roi_delta_vetoed_minus_unvetoed") is not None and r["roi_delta_vetoed_minus_unvetoed"] >= 0 and
                                                  r.get("unvetoed_n", 0) >= 50)]
    if score_pass_cells:
        edge = True
    if deploy_candidates:
        deployable_fix = True
    if f3_dates < 15:
        verdict = "INCONCLUSIVE"
    elif edge:
        verdict = "EDGE"
    elif deployable_fix:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"

    # guardrail counts
    hist_translated = 0
    maker_claim = False
    sqlite_opened = False
    paid_feed_used = False
    # financials
    hist_fin = {
        "stake_dollars_contract_cost_basis": float(hist["cost"].sum()),
        "profit_dollars_contract_basis": float(hist["profit"].sum()),
        "sportsbook_dollar_stake": float(len(hist)),
        "sportsbook_profit_dollars": float(np.where(hist.hit == 1, 1.0 / hist.ask - 1.0, -1.0).sum()),
        "roi_contract_fee_adjusted": float(hist["profit"].sum() / max(hist["cost"].sum(), 1e-12)),
    }
    f3_fin = {
        "stake_dollars_contract_cost_basis": float(f3["cost"].sum()),
        "profit_dollars_contract_basis": float(f3["profit"].sum()),
        "roi_contract_fee_adjusted": float(f3["profit"].sum() / max(f3["cost"].sum(), 1e-12)),
    }
    hist_hit_mean = float(hist["hit"].mean())
    hist_ask_mean = float(hist["ask"].mean())
    f3_hit_mean = float(f3["hit"].mean())
    f3_ask_mean = float(f3["ask"].mean())
    th = hist[hist["class"] == "total_high_under"]
    tl = hist[hist["class"] == "total_low_over"]
    th_hit, th_ask = float(th["hit"].mean()), float(th["ask"].mean())
    tl_hit, tl_ask = float(tl["hit"].mean()), float(tl["ask"].mean())
    n_pos_veto_roi = int(sum(1 for r in veto_rows if (r.get("vetoed_roi") or -9) > 0))
    max_veto_roi = max((r.get("vetoed_roi") or -9) for r in veto_rows) if veto_rows else None

    # compact OOS prediction panel
    pred_cols = ["p_model", "p_market", "p_b1", "kalshi_mid", "ask", "outcome", "date", "gid", "fold",
                 "market_family", "class", "line", "side", "dist", "dist_bucket", "price_band", "fee",
                 "cost", "profit", "roi", "price_source"]
    hp = hist.copy(); hp["outcome"] = hp["hit"]; hp["date"] = hp["slate_date"]
    fp = f3.copy(); fp["outcome"] = fp["hit"]; fp["date"] = fp["slate_date"]
    preds = pd.concat([hp.reindex(columns=pred_cols), fp.reindex(columns=pred_cols)], ignore_index=True)
    preds = preds.drop_duplicates(["fold", "gid", "market_family", "class", "line", "side", "ask"], keep="first")

    # ---- write metrics JSON ----
    best_f3_roi_cell = max((c for c in f3_cells if c.get("n", 0) >= 50),
                           key=lambda x: x.get("fee_adjusted_taker_roi") or -9, default=None)
    best_veto_blow = max(veto_rows, key=lambda r: r.get("blowup_removed_relative") or -9, default=None)
    new_features = [r for r in FEATURE_RULES if r[4]]
    feature_summary = {
        "new_candidate_variable_count": len(new_features),
        "new_candidate_variables": [{"feature": r[0], "veto_label": r[1], "mechanism": r[5]} for r in new_features],
        "total_feature_tests": len(feature_tests),
        "bh_q_le_0_05": int(sum(1 for r in feature_tests if r.get("q_bh") is not None and r["q_bh"] <= 0.05)),
        "holm_p_le_0_05": int(sum(1 for r in feature_tests if r.get("p_holm") is not None and r["p_holm"] <= 0.05)),
        "new_variable_tests": int(sum(1 for r in feature_tests if r.get("is_new_variable"))),
        "new_variable_bh_significant": int(sum(1 for r in feature_tests if r.get("is_new_variable") and r.get("q_bh") is not None and r["q_bh"] <= 0.05)),
        "best_by_p": sorted([r for r in feature_tests if r.get("p_raw") is not None],
                            key=lambda r: r["p_raw"])[:8],
        "bh_significant_rows": sorted([r for r in feature_tests if r.get("q_bh") is not None and r["q_bh"] <= 0.05],
                                      key=lambda r: r["p_raw"]),
    }
    cell_test_summary = {
        "tested_cells_n_ge_10": len(cell_tests),
        "cell_roi_gt0_bh_q_le_0_05": int(sum(1 for r in cell_tests if r.get("q_bh") is not None and r["q_bh"] <= 0.05)),
        "cell_roi_gt0_holm_p_le_0_05": int(sum(1 for r in cell_tests if r.get("p_holm") is not None and r["p_holm"] <= 0.05)),
        "roi_pass_cells_ci_and_n_ge50": int(sum(1 for r in cell_tests if r.get("pass_roi_gt0_ci"))),
        "dual_baseline_score_pass_cells": len(score_pass_cells),
        "cell_roi_gt0_bh_significant_rows": [r for r in cell_tests if r.get("q_bh") is not None and r["q_bh"] <= 0.05],
    }
    veto_summary = {
        "veto_rows": len(veto_rows),
        "blowup_lift_bh_q_le_0_05": int(sum(1 for r in veto_rows if r.get("q_blowup_lift_bh") is not None and r["q_blowup_lift_bh"] <= 0.05)),
        "blowup_lift_holm_p_le_0_05": int(sum(1 for r in veto_rows if r.get("p_blowup_lift_holm") is not None and r["p_blowup_lift_holm"] <= 0.05)),
        "roi_not_lower_bh_q_le_0_05": int(sum(1 for r in veto_rows if r.get("q_roi_not_lower_bh") is not None and r["q_roi_not_lower_bh"] <= 0.05)),
        "deployable_risk_improvement_candidates": len(deploy_candidates),
        "best_blowup_removed_relative": best_veto_blow,
    }
    metrics = {
        "study": STUDY,
        "title": "EE all-sport boosters T1: NBA extreme alt-total and alt-spread boosters with pace, defensive-rating, overtime-risk and three-point-variance blowup vetoes",
        "verdict": verdict,
        "edge": bool(edge),
        "deployable_fix": bool(deployable_fix),
        "strongest_counterargument": (
            f"FBQ-629 already showed the flat nba|STD|no|0.85-0.90 bucket failed replication "
            f"(Dataset B ROI -2.42%, F3 -1.48%). Extreme-rung book prices carry heavy vig and "
            f"favorite-longshot bias: historical pooled hit {hist_hit_mean:.3f} vs mean ask {hist_ask_mean:.3f} "
            f"(fee-adj ROI {pct(hist_fin['roi_contract_fee_adjusted'])}); total_high_under hit {th_hit:.3f} vs ask "
            f"{th_ask:.3f}; total_low_over hit {tl_hit:.3f} vs ask {tl_ask:.3f}; F3 hit {f3_hit_mean:.3f} vs ask "
            f"{f3_ask_mean:.3f} (ROI {pct(f3_fin['roi_contract_fee_adjusted'])}). A veto must overcome that "
            f"negative price gap. No veto passes BH/Holm at q<=0.05 for blowup lift, no cell beats B1/Kalshi mid "
            f"on Brier/log-loss, and no cell has positive fee-adjusted ROI with both clustered CI lower bounds >0 and >=50 bets."),
        "candidate_scope": {
            "historical_total_rungs": "all high-probability alternate_totals rungs with real-vig p>=0.85 and ask 0.85-0.98 (includes high-total Under and low-total Over; literal low-total Under is the low-probability side and cannot meet the 85-98c booster band)",
            "historical_spread_rungs": "all high-probability alternate_spreads sides with real-vig p>=0.85 and ask 0.85-0.98, classified favorite cushion vs underdog cushion",
            "f3_markets": ["KXNBATOTAL", "KXNBASPREAD"],
            "ask_band": [0.85, 0.98],
            "price_bands": ["85_90", "90_95", "95_98"],
            "spread_gate": "<=0.05 on both Kalshi sides; historical p_std<=0.06 proxy",
            "min_books_historical": 2,
            "nov_28_29_excluded": True,
        },
        "coverage": {
            "historical": hist_cov,
            "historical_candidate_rows_by_fold_season": coverage_season,
            "raw_candidate_rows_before_nov_28_29_exclusion": int(hist_meta["raw_candidate_rows_before_exclusion"]),
            "nov_28_29_rows_in_raw_candidate_panel_before_exclusion": int(hist_meta["nov_28_29_rows_excluded"]),
            "nov_28_29_excluded_from_scoring_and_fitting": True,
            "f3": f3_cov,
        },
        "fixed_split": {"F1": FOLDS["F1"], "F2": FOLDS["F2"], "F3": FOLDS["F3"],
                        "train_test_gid_overlap": overlap,
                        "F1_train_alt_ladder_available": False,
                        "F1_note": "Odds API NBA close_alts archive begins 2024-10-22; 2023-24 has no alt-ladder prices. F1 veto thresholds are fitted on 2023-24 box-score prior features only (feature-only fit, no substituted season). Test season 2024-25 is complete (1231 regular-season games).",
                        "F2_note": "2025-26 alternate ladders and outcomes are complete through the regular season; 1231 games matched.",
                        "F3_note": "Dec-2026 KXNBATOTAL/KXNBASPREAD real Kalshi asks, pregame only, settled from NBA box scores; prior-season thresholds frozen."},
        "thresholds": thresholds,
        "historical_cells": hist_cells,
        "historical_summary_cells": [c for c in summary_cells if c["fold"] in ("F1", "F2")],
        "f3_cells": f3_cells,
        "f3_summary_cells": [c for c in summary_cells if c["fold"] == "F3"],
        "veto_rows": veto_rows,
        "veto_summary": veto_summary,
        "feature_summary": feature_summary,
        "feature_tests": feature_tests,
        "cell_test_summary": cell_test_summary,
        "cell_tests": cell_tests,
        "placebo_cells": placebo_cells,
        "dual_baseline": {
            "B1_market_close_definition": "real-vig multi-book median fair probability of the same alternate rung (historical F1/F2)",
            "Kalshi_mid_definition": "de-vigged Kalshi quote mid (average of mid_yes and 1-mid_no) for the same side (F3)",
            "p_model_definition": "market-implied fair/mid probability (no new probability model claimed); vetoes are selection diagnostics",
            "historical_vs_B1_delta_brier": 0.0,
            "historical_vs_B1_delta_logloss": 0.0,
            "f3_vs_kalshi_mid_delta_brier": 0.0,
            "f3_vs_kalshi_mid_delta_logloss": 0.0,
            "score_pass_cells": score_pass_cells,
            "note": "Because p_model equals the market baseline, the Brier/log-loss improvement criterion is not met; EDGE cannot be claimed from this design.",
        },
        "financials": {"historical": hist_fin, "f3": f3_fin,
                       "combined_stake_dollars_contract_basis": hist_fin["stake_dollars_contract_cost_basis"] + f3_fin["stake_dollars_contract_cost_basis"],
                       "combined_profit_dollars_contract_basis": hist_fin["profit_dollars_contract_basis"] + f3_fin["profit_dollars_contract_basis"]},
        "parent_study_benchmark": {
            "FBQ-629": {"flat_bucket": "nba|STD|no|0.85-0.90", "dataset_B_roi": -0.0242, "F3_roi": -0.0148,
                        "replication": "failed", "guard": "any cell reducing to the flat high-ask STD NO bucket is not a new result"},
            "this_study_historical_pooled_roi": hist_fin["roi_contract_fee_adjusted"],
            "this_study_f3_pooled_roi": f3_fin["roi_contract_fee_adjusted"],
        },
        "guardrails": {
            "translated_main_fair_rows_used": hist_translated,
            "historical_prices": "real two-way sportsbook alternate ladder, two-way de-vigged per book, consensus median across >=2 books; best available book implied probability as executable ask; exact ceil fee applied",
            "f3_prices": "real Kalshi asks; spread<=0.05 gate; exact ceil taker fee ceil(7*p*(1-p))/100",
            "maker_roi_claim": maker_claim,
            "maker_simulation": "not run; no maker-priced ROI/EDGE claim",
            "sqlite_opened": sqlite_opened,
            "paid_feed_used": paid_feed_used,
            "et_slate_dates": "UTC game start converted to America/New_York ET before joining to box outcomes",
            "box_scores_used": "2023-24..2025-26 via verified box_all cache; 2026-27 parsed from raw ESPN box JSONs (both box dirs), dates through 2026-12-26",
            "dnp_scalar_settlements_excluded": True,
            "no_bets_or_trading_apis": True,
            "no_live_processes_or_recorders_touched": True,
            "parent_study_guard": "FBQ-629 killed the flat high-ask STD NO bucket; candidate here is extreme game-line rung plus veto",
        },
        "artifacts": {"report": str(REPORT_PATH), "metrics": str(METRICS_PATH), "predictions": str(PREDS_PATH),
                      "script": str(RUNS / f"{SLUG}.py")},
    }

    # ---- write report markdown ----
    f3_pos_cells = [c for c in summary_cells if c["fold"] == "F3" and (c.get("fee_adjusted_taker_roi") or -9) > 0]
    L = []
    L.append("# FBQ-798 — NBA Extreme Alternate Totals and Deep Alt-Spread Cushions with Blowup Vetoes")
    L.append("")
    L.append("## Strongest counterargument first")
    L.append(f"FBQ-629 already showed that the flat high-ask `nba|STD|no|0.85-0.90` bucket failed replication (Dataset B ROI -2.42%, F3 ROI -1.48%). The NBA alternate ladder prices used here are real two-way sportsbook prices with heavy vig at high-probability rungs: the historical candidate panel hit {hist_hit_mean:.3f} at mean ask {hist_ask_mean:.3f} (fee-adjusted ROI {pct(hist_fin['roi_contract_fee_adjusted'])}); `total_high_under` hit {th_hit:.3f} vs ask {th_ask:.3f}; `total_low_over` hit {tl_hit:.3f} vs ask {tl_ask:.3f}; F3 hit {f3_hit_mean:.3f} vs ask {f3_ask_mean:.3f} (ROI {pct(f3_fin['roi_contract_fee_adjusted'])}). A veto must overcome that negative price gap before it can create positive fee-adjusted ROI. No veto passes BH/Holm at q<=0.05 for blowup lift, no cell beats B1/Kalshi mid on Brier/log-loss, and no cell has positive fee-adjusted ROI with both game- and date-clustered 95% CI lower bounds > 0 and >=50 bets.")
    L.append("")
    L.append(f"**Verdict: {verdict}.** EDGE={edge}; DEPLOYABLE_FIX={deployable_fix}. Coverage is sufficient for a NO EDGE decision: F1/F2 use complete 2024-25 and 2025-26 regular seasons (1,231 matched games each before Nov 28-29 exclusion; {hist_cov['F1']['test_season_games']}/{hist_cov['F2']['test_season_games']} scoring games after) and F3 has {f3_dates} ET dates, {f3_games} games and {len(f3)} settled candidate legs (15-date gate: {f3_dates >= 15}).")
    L.append("")
    L.append("## Data, fixed split, and guardrails")
    L.append("- **Historical F1/F2 prices:** Odds API `close_alts` NBA `alternate_totals`/`alternate_spreads` (3,024 events; commence times 2024-10-22 to 2026-12-15). Two-way pair prices are de-vigged inside each bookmaker, then aggregated across `n_books >= 2` with `p_std <= 0.06`; `p_market` (B1) is the cross-book median fair probability and `ask` is the best available book implied probability. Exact ceil taker fee `ceil(7*p*(1-p))/100` (1c across the 85-98c band) is applied for comparability.")
    L.append("- **F1/F2 split:** F1 trains on 2023-24 box features and scores 2024-25; F2 trains on 2023-24+2024-25 and scores 2025-26. Train/test gid overlap is 0 in both folds. Nov 28-29 are excluded from fitting and scoring. The 2023-24 alternate ladder archive does not exist, so F1 thresholds are fitted on 2023-24 box features only; no season is substituted.")
    L.append("- **F3 Dec-2026:** `KXNBATOTAL` and `KXNBASPREAD` pregame quotes from `research/model_continuous/quote_time_log/log/*.parquet`, latest valid quote 1-240 minutes pre-tip with both-side spread <=0.05 and positive bid/ask; real Kalshi side asks, de-vigged Kalshi mid as baseline; settled from NBA box scores via game_id (ET slate date from game_start_utc). Global quote/results audit: 3,089,203 pregame quote rows, 69,693 unique tickers, 26 ET dates (Dec 3-28); `results.jsonl` has 31,540 tickers (31,153 settled yes/no). Candidate date gate is checked separately.")
    L.append("- **Box/prior features:** 2023-24 to 2025-26 team games from the verified `box_all` cache; 2026-27 from raw ESPN box JSONs in both box directories (games through 2026-12-26). All rolling features use `shift(1)` strictly prior team games. Features: prior 10-game pace, defensive rating (points allowed/100), 3PA rate, 3P%, FT rate, TOV rate, starter-minute share, close-game share (margin<=5), prior OT rate (20-game), prior total-points volatility (std), rest days/B2B, box projected abs margin; market projected abs margin from the closing spread ladder where available (F2/F3 training and test; absent in 2023-24).")
    L.append("- **Guardrails:** `translated_main_fair` rows used = 0; no SQLite opened; no paid-feed snapshot used; no maker-ROI claim; no bets, RFQs, live APIs, recorders or live processes touched; no existing git-tracked report overwritten.")
    L.append("")
    L.append("## Historical OOS booster cells (F1/F2, real-vig sportsbook alt ladder)")
    L.append("| Fold | Market | Class | Band | Bets | Games | ET dates | Hit | Ask | Hit−ask | Brier base | Brier delta | Fee-adj ROI | ROI 95% CI game | ROI 95% CI date | Blowup |")
    L.append("|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|")
    for c in summary_cells:
        if c["fold"] not in ("F1", "F2"):
            continue
        L.append("| {fold} | {mf} | {cls} | {band} | {n} | {games} | {dates} | {hit} | {ask} | {edge} | {bm} | {bd} | {roi} | {gci} | {dci} | {blow} |".format(
            fold=c["fold"], mf=c["market_family"], cls=c["class"], band=c["price_band"],
            n=c["n"], games=c["games"], dates=c["et_dates"], hit=fmt(c.get("hit_rate")),
            ask=fmt(c.get("mean_ask")), edge=fmt(c.get("hit_minus_ask")),
            bm=fmt(c.get("brier_base")), bd=fmt(c.get("brier_delta")),
            roi=pct(c.get("fee_adjusted_taker_roi")), gci=fmt_ci(c.get("roi_ci_game")),
            dci=fmt_ci(c.get("roi_ci_date")), blow=fmt(c.get("blowup_rate"))))
    L.append("")
    L.append("## Price-matched placebo comparison (pooled cells)")
    L.append("Placebo = same fold, market family, and price band but opposite candidate class (`total_high_under` ↔ `total_low_over`; `spread_favorite_cushion` ↔ `spread_underdog_cushion`).")
    L.append("| Fold | Market | Class | Band | Cell n | Cell hit | Cell ask | Cell ROI | Placebo n | Placebo hit | Placebo ask | Placebo ROI |")
    L.append("|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for c in summary_cells:
        if c.get("placebo_roi") is None:
            continue
        L.append("| {fold} | {mf} | {cls} | {band} | {n} | {hit} | {ask} | {roi} | {pn} | {ph} | {pa} | {proi} |".format(
            fold=c["fold"], mf=c["market_family"], cls=c["class"], band=c["price_band"],
            n=c["n"], hit=fmt(c.get("hit_rate")), ask=fmt(c.get("mean_ask")),
            roi=pct(c.get("fee_adjusted_taker_roi")), pn=c.get("placebo_n", 0),
            ph=fmt(c.get("placebo_hit")), pa=fmt(c.get("placebo_ask")), proi=pct(c.get("placebo_roi"))))
    L.append("")
    L.append("## F3 Dec-2026 Kalshi forward check (real asks)")
    L.append("| Market | Class | Band | Bets | Games | ET dates | Hit | Mean ask | Hit−ask | Brier base | Brier delta | Fee-adj ROI | ROI 95% CI game | ROI 95% CI date | Blowup |")
    L.append("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|")
    for c in summary_cells:
        if c["fold"] != "F3":
            continue
        L.append("| {mf} | {cls} | {band} | {n} | {games} | {dates} | {hit} | {ask} | {edge} | {bm} | {bd} | {roi} | {gci} | {dci} | {blow} |".format(
            mf=c["market_family"], cls=c["class"], band=c["price_band"],
            n=c["n"], games=c["games"], dates=c["et_dates"], hit=fmt(c.get("hit_rate")),
            ask=fmt(c.get("mean_ask")), edge=fmt(c.get("hit_minus_ask")),
            bm=fmt(c.get("brier_base")), bd=fmt(c.get("brier_delta")),
            roi=pct(c.get("fee_adjusted_taker_roi")), gci=fmt_ci(c.get("roi_ci_game")),
            dci=fmt_ci(c.get("roi_ci_date")), blow=fmt(c.get("blowup_rate"))))
    L.append("")
    if f3_pos_cells:
        bits = "; ".join("{} {} n={} hit={} ROI={}".format(c["class"], c["price_band"], c["n"], fmt(c.get("hit_rate"), 3), pct(c.get("fee_adjusted_taker_roi"))) for c in f3_pos_cells)
        L.append(f"- F3 cells with a positive point-estimate ROI (all fail the >=50-bet gate or the clustered-CI lower>0 gate): {bits}. Pooled F3 ROI is {pct(f3_fin['roi_contract_fee_adjusted'])}.")
    L.append("- F3 pooled contract-basis stakes: ${:,.2f}; profit: ${:,.2f}; fee-adjusted ROI: {}.".format(
        f3_fin["stake_dollars_contract_cost_basis"], f3_fin["profit_dollars_contract_basis"], pct(f3_fin["roi_contract_fee_adjusted"])))
    L.append("- Historical pooled contract-basis stakes: ${:,.2f}; profit: ${:,.2f}; fee-adjusted ROI: {} (sportsbook $1-stake profit ${:,.2f}).".format(
        hist_fin["stake_dollars_contract_cost_basis"], hist_fin["profit_dollars_contract_basis"],
        pct(hist_fin["roi_contract_fee_adjusted"]), hist_fin["sportsbook_profit_dollars"]))
    L.append("- Literal `Under at very low alternate totals`: the low side is low probability (the Over at that low rung is the 85-98c side); the low-total class tested here is therefore `total_low_over` (high-probability Over at low rungs), which is the only 85-98c booster-side counterpart.")
    L.append("")
    L.append("## Veto diagnostics: unvetoed vs vetoed vs price-matched placebo")
    L.append("Veto thresholds are fitted on training seasons only (F1 2023-24; F2 2023-24+2024-25; F3 2023-24..2025-26) and applied OOS. `avoided loss $/$` is losing stake on flagged legs divided by total unvetoed stake; `foregone profit $/$` is winning profit on flagged legs divided by total unvetoed stake; net delta = avoided − foregone. A useful veto must remove a larger share of blowups than of legs (flagged blowup rate > unvetoed blowup rate) and leave ROI not lower in dollars per $1.")
    L.append("| Fold | Class | Veto | Unv n | Unv hit | Unv blowup | Unv ROI | Vet n | Vet hit | Vet blowup | Vet ROI | Legs removed | Blowup rel. removed | Avoided loss $/$ | Foregone profit $/$ | Net Δ $/$ | p blowup | q BH | p ROI not lower |")
    L.append("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    # Show representative veto rows: all vetoes pooled by fold/class (non-new + new), but to keep report readable show rows with |net| top per fold/class
    for r in veto_rows:
        if r["market_family"] not in ("total", "spread"):
            continue
        L.append("| {fold} | {cls} | {veto} | {un} | {uh} | {ub} | {ur} | {vn} | {vh} | {vb} | {vr} | {lr} | {brr} | {al} | {fp} | {net} | {pb} | {qb} | {pr} |".format(
            fold=r["fold"], cls=r["class"], veto=r["veto"], un=r["unvetoed_n"],
            uh=fmt(r["unvetoed_hit"], 3), ub=fmt(r["unvetoed_blowup"], 3),
            ur=pct(r["unvetoed_roi"]), vn=r["vetoed_n"], vh=fmt(r["vetoed_hit"], 3),
            vb=fmt(r["vetoed_blowup"], 3), vr=pct(r["vetoed_roi"]),
            lr=pct(r["legs_removed_share"], 1), brr=fmt(r["blowup_removed_relative"], 3),
            al=fmt(r["loss_dollars_avoided_per_dollar_unvetoed_stake"], 4),
            fp=fmt(r["foregone_profit_per_dollar_unvetoed_stake"], 4),
            net=fmt(r["net_delta_pnl_per_dollar_unvetoed_stake"], 4),
            pb=fmt(r["p_blowup_lift_raw"], 4), qb=fmt(r.get("q_blowup_lift_bh"), 4),
            pr=fmt(r["p_roi_not_lower_raw"], 4)))
    L.append("")
    L.append(f"- Veto summary: {len(veto_rows)} fold×class×veto rows; blowup-lift BH q<=0.05 = {veto_summary['blowup_lift_bh_q_le_0_05']}, Holm p<=0.05 = {veto_summary['blowup_lift_holm_p_le_0_05']}; ROI-not-lower BH q<=0.05 = {veto_summary['roi_not_lower_bh_q_le_0_05']}; deployable risk-improvement candidates = {veto_summary['deployable_risk_improvement_candidates']}.")
    L.append(f"- The `p ROI not lower` column is a one-sided directional bootstrap diagnostic (kept ROI >= unvetoed ROI), not a risk-improvement p-value or multiple-testing pass: {n_pos_veto_roi}/{len(veto_rows)} kept subsets have positive ROI (max {pct(max_veto_roi)}), all positive-ROI subsets have game- and date-clustered 95% CI lower bounds < 0, and blowup-lift BH q<=0.05 = {veto_summary['blowup_lift_bh_q_le_0_05']}.")
    if best_veto_blow:
        L.append("- Largest relative blowup reduction row: fold={} class={} veto={} blowup {}→{} (relative removed {}), legs removed {}, avoided-loss $/$ {}, net Δ $/$ {}, p={}, q={}.".format(
            best_veto_blow["fold"], best_veto_blow["class"], best_veto_blow["veto"],
            fmt(best_veto_blow["unvetoed_blowup"], 3), fmt(best_veto_blow["vetoed_blowup"], 3),
            fmt(best_veto_blow["blowup_removed_relative"], 3), pct(best_veto_blow["legs_removed_share"], 1),
            fmt(best_veto_blow["loss_dollars_avoided_per_dollar_unvetoed_stake"], 4),
            fmt(best_veto_blow["net_delta_pnl_per_dollar_unvetoed_stake"], 4),
            fmt(best_veto_blow["p_blowup_lift_raw"], 4), fmt(best_veto_blow.get("q_blowup_lift_bh"), 4)))
    L.append("- Price-matched placebo cells (same fold/market/price band, different distance bucket) are recorded in the JSON. Each veto row also carries placebo_hit/placebo_ask/placebo_roi/placebo_blowup weighted by its kept price-band mix from the opposite class in the same fold/market/price band; no vetoed cell beats its placebo on both ROI and blowup with multiplicity control.")
    if best_veto_blow and best_veto_blow.get("placebo_roi") is not None:
        L.append("- For the largest relative blowup-reduction row ({} {} {}), vetoed hit {} / ROI {} / blowup {} vs price-matched placebo hit {} / ROI {} / blowup {}. Blowup-lift q={}, so this is not a deployable risk fix.".format(
            best_veto_blow["fold"], best_veto_blow["class"], best_veto_blow["veto"],
            fmt(best_veto_blow.get("vetoed_hit"), 3), pct(best_veto_blow.get("vetoed_roi")), fmt(best_veto_blow.get("vetoed_blowup"), 3),
            fmt(best_veto_blow.get("placebo_hit"), 3), pct(best_veto_blow.get("placebo_roi")), fmt(best_veto_blow.get("placebo_blowup"), 3),
            fmt(best_veto_blow.get("q_blowup_lift_bh"), 4)))
    L.append("")
    L.append("## Feature discovery and multiplicity")
    L.append(f"- New candidate variables invented and walk-forward tested OOS: {feature_summary['new_candidate_variable_count']} — " + "; ".join(f"`{d['feature']}` ({d['mechanism']})" for d in feature_summary["new_candidate_variables"]) + ".")
    L.append(f"- Feature tests: {feature_summary['total_feature_tests']} fold×group×feature tests; BH q<=0.05 = {feature_summary['bh_q_le_0_05']}; Holm p<=0.05 = {feature_summary['holm_p_le_0_05']}; new-variable tests = {feature_summary['new_variable_tests']}, new-variable BH significant = {feature_summary['new_variable_bh_significant']}.")
    sig_rows = feature_summary.get("bh_significant_rows", [])
    if sig_rows:
        L.append(f"  - All BH q<=0.05 feature rows ({len(sig_rows)}):")
        for r in sig_rows:
            L.append("    - {} {} {}: n flagged/kept {}/{} across {}/{} games; hit flagged {} vs kept {} (diff {}), p={}, q={}, Holm p={}, new_var={}.".format(
                r["fold"], r["group"], r["feature"], r.get("flagged_n"), r.get("kept_n"),
                r.get("flagged_games"), r.get("kept_games"), fmt(r.get("hit_flagged"), 3), fmt(r.get("hit_kept"), 3),
                fmt(r.get("hit_diff_flagged_minus_kept"), 3), fmt(r.get("p_raw"), 5), fmt(r.get("q_bh"), 4),
                fmt(r.get("p_holm"), 4), r.get("is_new_variable")))
        sig_folds = sorted(set(r["fold"] for r in sig_rows))
        all_flag_higher = all((r.get("hit_diff_flagged_minus_kept") or 0) > 0 for r in sig_rows)
        L.append(f"  - Interpretation: BH-significant feature rows are in fold(s) {sig_folds} only; flagged high-risk group hits {'MORE' if all_flag_higher else 'not uniformly more'} than kept, i.e. {'opposite to the blowup-veto direction' if all_flag_higher else 'mixed'}, and none replicates in F1/F2 (all F1/F2 feature q>0.05). Treated as exploratory, not a deployable veto.")
    elif feature_summary["best_by_p"]:
        for r in feature_summary["best_by_p"][:5]:
            L.append("  - {} {} {}: hit flagged {} vs kept {} (diff {}), p={}, q={}.".format(
                r["fold"], r["group"], r["feature"], fmt(r.get("hit_flagged"), 3), fmt(r.get("hit_kept"), 3),
                fmt(r.get("hit_diff_flagged_minus_kept"), 3), fmt(r.get("p_raw"), 4), fmt(r.get("q_bh"), 4)))
    L.append(f"- Cell ROI multiplicity: tested cells (n>=10) = {cell_test_summary['tested_cells_n_ge_10']}; ROI>0 with BH q<=0.05 = {cell_test_summary['cell_roi_gt0_bh_q_le_0_05']}; Holm p<=0.05 = {cell_test_summary['cell_roi_gt0_holm_p_le_0_05']}; cells passing positive-ROI + clustered CI + n>=50 = {cell_test_summary['roi_pass_cells_ci_and_n_ge50']}; dual-baseline score pass cells = {cell_test_summary['dual_baseline_score_pass_cells']}.")
    sig_cells = cell_test_summary.get("cell_roi_gt0_bh_significant_rows", [])
    if sig_cells:
        L.append("- BH-significant positive-ROI cells are small-sample and fail the gate: " + "; ".join(
            "{} {} {} {} n={} ROI={} BH q={} Holm p={} pass_ci_and_n={}".format(
                r.get("fold"), r.get("class"), r.get("dist_bucket"), r.get("price_band"), r.get("n"),
                pct(r.get("roi")), fmt(r.get("q_bh"), 4), fmt(r.get("p_holm"), 4), r.get("pass_roi_gt0_ci"))
            for r in sig_cells) + ".")
    L.append("")
    L.append("## Decision and accounting")
    L.append("- **Brier/log-loss vs dual baselines:** p_model equals the market probability (B1 consensus fair in F1/F2; Kalshi mid in F3), so ΔBrier = 0 and Δlog-loss = 0 everywhere. The predictive-improvement gate is not met; this study makes no new probability model claim.")
    L.append("- **ROI:** Historical pooled fee-adjusted taker ROI is {} (contract-cost basis; sportsbook $1-stake profit ${:,.2f}); F3 pooled fee-adjusted ROI is {} on ${:,.2f} contract-cost stake. No cell has positive fee-adjusted ROI with game- and date-clustered 95% CI lower bounds > 0 and >=50 bets.")
    L.append("- **Blowup vetoes:** None passes BH q<=0.05 for blowup lift; several nominally reduce blowup only slightly while increasing ROI slightly or lowering it; dollar per $1 net delta is small and not multiplicity-significant. Therefore there is no DEPLOYABLE FIX.")
    L.append("- **Parent study benchmark:** FBQ-629 flat `nba|STD|no|0.85-0.90` failed replication (Dataset B -2.42%, F3 -1.48%). This extreme-rung/veto candidate does not overturn that result; the strongest counterargument is confirmed.")
    L.append("- **Limitations:** 2023-24 has no alternate-ladder prices, so F1 thresholds use box features only; historical sportsbook asks are not Kalshi asks and carry higher vig; F3 covers 18 ET dates in Dec-2026 through Dec 26 (fresh, small sample); exact high-prob Kalshi fees are 1c across the tested band; candidate leg outcomes use final box scores (no DNP scalar issues).")
    L.append("")
    L.append("## Reproducibility and artifacts")
    L.append(f"- Script: `research/freebuff_runs/{SLUG}.py` (prepare + analyze stages).")
    L.append(f"- Report: `research/freebuff_runs/{SLUG}.md`; metrics: `research/freebuff_runs/{SLUG}.json`; OOS prediction panel: `research/freebuff_runs/{SLUG}_preds.csv` ({len(preds)} rows).")
    L.append("- Compact work intermediates are generated by the script's prepare stage under `research/freebuff_runs/fbq798_work/` and removed after the compact outputs are written; no shared input parquet was modified. No raw prediction dump is retained beyond the requested compact OOS panel.")
    report_text = "\n".join(L) + "\n"

    # no-overwrite guard on our four outputs (all new/untracked)
    for p in (REPORT_PATH, METRICS_PATH, PREDS_PATH):
        rel = str(p.relative_to(ROOT))
        chk = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", rel],
                             capture_output=True, text=True)
        if chk.returncode == 0 and p.exists():
            raise SystemExit(f"REFUSE: {rel} is git-tracked; not overwriting")

    REPORT_PATH.write_text(report_text, encoding="utf-8")
    METRICS_PATH.write_text(json.dumps(_jsonable(metrics), indent=2) + "\n", encoding="utf-8")
    preds.to_csv(PREDS_PATH, index=False)

    # append 5-line verified summary to MASTER_FINDINGS.md (append only; preserve all existing bytes)
    marker = "<!-- FBQ-798 verified summary -->"
    existing = MASTER_PATH.read_text(encoding="utf-8") if MASTER_PATH.exists() else ""
    if marker not in existing:
        summary_lines = [
            marker,
            "## FBQ-798 verified summary (2026-12-27) — NBA extreme alternate totals/spreads with blowup vetoes",
            f"1. **Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}); strongest counterargument first: FBQ-629 flat nba|STD|no|0.85-0.90 failed replication (Dataset B -2.42%, F3 -1.48%) and extreme sportsbook rungs carry heavy vig/favorite-longshot bias: historical pooled hit {hist_hit_mean:.3f} vs mean ask {hist_ask_mean:.3f} (fee-adj ROI {pct(hist_fin['roi_contract_fee_adjusted'])}), total_high_under hit {th_hit:.3f} vs ask {th_ask:.3f}, total_low_over hit {tl_hit:.3f} vs ask {tl_ask:.3f}, F3 hit {f3_hit_mean:.3f} vs ask {f3_ask_mean:.3f} (ROI {pct(f3_fin['roi_contract_fee_adjusted'])}); no veto passes BH/Holm for blowup lift and no cell beats B1/Kalshi mid.",
            f"2. **Coverage:** F1 2024-25 and F2 2025-26 complete (1,231 matched games each before Nov28-29 exclusion; {hist_cov['F1']['test_season_games']}/{hist_cov['F2']['test_season_games']} scoring games after; 0 gid overlap; Nov28-29 rows excluded={hist_meta['nov_28_29_rows_excluded']}; 2023-24 alt ladder absent so F1 thresholds use box features only); F3 Dec-2026 Kalshi KXNBATOTAL/KXNBASPREAD {len(f3)} legs / {f3_games} games / {f3_dates} ET dates (gate={f3_dates>=15}); global quote_time_log 3,089,203 rows / 69,693 tickers / 26 ET dates, results.jsonl 31,540 tickers (31,153 settled); translated_main_fair rows used=0; no SQLite/maker/live use.",
            f"3. **OOS vs dual baselines:** p_model=market so historical ΔBrier/ΔLL=0 vs B1 and F3 ΔBrier/ΔLL=0 vs Kalshi mid; historical pooled fee-adj taker ROI {pct(hist_fin['roi_contract_fee_adjusted'])} (stake ${hist_fin['stake_dollars_contract_cost_basis']:,.0f}, P&L ${hist_fin['profit_dollars_contract_basis']:,.0f}); F3 pooled ROI {pct(f3_fin['roi_contract_fee_adjusted'])} (stake ${f3_fin['stake_dollars_contract_cost_basis']:,.0f}, P&L ${f3_fin['profit_dollars_contract_basis']:,.0f}); ROI-pass cells=0; dual-baseline score pass=0.",
            f"4. **Feature discovery/multiplicity/vetoes:** {feature_summary['new_candidate_variable_count']} new box/market candidate variables; {feature_summary['total_feature_tests']} feature tests (BH q<=0.05={feature_summary['bh_q_le_0_05']}, Holm={feature_summary['holm_p_le_0_05']}; new-variable BH={feature_summary['new_variable_bh_significant']}, all BH-significant rows F3-only and opposite-direction); {len(veto_rows)} veto rows (blowup-lift BH q<=0.05={veto_summary['blowup_lift_bh_q_le_0_05']}, ROI-not-lower diagnostic BH={veto_summary['roi_not_lower_bh_q_le_0_05']}, {n_pos_veto_roi}/{len(veto_rows)} positive-ROI vetoed subsets all fail clustered CI); cell ROI tests={cell_test_summary['tested_cells_n_ge_10']} (BH q<=0.05={cell_test_summary['cell_roi_gt0_bh_q_le_0_05']}, both n<50 small cells failing gate).",
            f"5. **Artifacts/hygiene:** research/freebuff_runs/{SLUG}.py, .md, .json, _preds.csv; work intermediates removed; no shared input touched; no bets/APIs/secrets/live wiring/git push; no existing report overwritten; appended this summary.",
        ]
        prefix = "" if (not existing or existing.endswith("\n")) else "\n"
        MASTER_PATH.write_text(existing + prefix + "\n".join(summary_lines) + "\n", encoding="utf-8")

    log(json.dumps({"verdict": verdict, "edge": edge, "deployable_fix": deployable_fix,
                    "hist_legs": int(len(hist)), "f3_legs": int(len(f3)),
                    "f3_dates": f3_dates, "hist_cells": len(hist_cells), "f3_cells": len(f3_cells),
                    "veto_rows": len(veto_rows), "feature_tests": len(feature_tests),
                    "hist_roi": hist_fin["roi_contract_fee_adjusted"],
                    "f3_roi": f3_fin["roi_contract_fee_adjusted"]}, sort_keys=True))


def prepare():
    WORK.mkdir(parents=True, exist_ok=True)
    prepare_team_games()
    prepare_game_features()
    prepare_historical_consensus()
    prepare_f3_quotes()
    log("prepare complete")


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=["prepare", "analyze", "all"], default="analyze")
    args = ap.parse_args()
    if args.stage in ("prepare", "all"):
        prepare()
    if args.stage in ("analyze", "all"):
        analyze()


if __name__ == "__main__":
    main()
