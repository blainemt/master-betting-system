#!/usr/bin/env python3
"""FBQ-FS-20261228-1901-0034 cross-book lead-lag: lightweight local input prep.

Reads read-only derived parquet/json files and writes compact study panels into
this study work dir (inputs/). No SQLite opened, no bets/APIs, no live edits.
Heavy joins/models/bootstrap run later on Agent37.
"""
from __future__ import annotations

import glob
import json
import os
import re
import sys
import time
import unicodedata
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd

T0 = time.time()
ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research", "freebuff_runs")
WORK = os.path.join(HERE, "fbq_fs_20261228_1901_0034_work")
IN = os.path.join(WORK, "inputs")
CUTOFF_ET = "2026-12-26"
BAD_MMDD = {"11-28", "11-29"}
ET = ZoneInfo("America/New_York")

GAME_SERIES = ["KXNBAGAME", "KXNBASPREAD", "KXNBATOTAL",
               "KXNCAAMBGAME", "KXNCAAMBSPREAD", "KXNCAAMBTOTAL",
               "KXNHLGAME", "KXNHLSPREAD", "KXNHLTOTAL",
               "KXNFLGAME", "KXNFLSPREAD", "KXNFLTOTAL"]
SHARP_BOOKS = {"pinnacle", "circasports", "lowvig", "betonlineag", "matchbook"}
SNAP_DIR = os.path.join(ROOT, "data", "odds_api_historical", "game_snapshots")
QTL_GLOB = os.path.join(ROOT, "research", "model_continuous", "quote_time_log", "log", "snap_*.parquet")
KALSHI_SNAP = os.path.join(ROOT, "research", "runpod_gpu", "batch19_build", "data", "kalshi_pregame_snapshots.parquet")
B19 = os.path.join(ROOT, "research", "runpod_gpu", "batch19_build", "data")
RESULTS = os.path.join(ROOT, "research", "forward_tracker", "results.jsonl")


def log(msg):
    print(f"[prep {time.time() - T0:6.1f}s] {msg}", flush=True)


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def et_date_utc(s):
    x = pd.to_datetime(s, utc=True, errors="coerce")
    if hasattr(x, "dt"):
        return x.dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    return x.tz_convert(ET).strftime("%Y-%m-%d")


# ---------------------------------------------------------------- book snapshots
def agg_book_chunk(df):
    """Aggregate one chunk of raw odds-api game snapshot rows into compact rows."""
    if len(df) == 0:
        return None
    for c in ["price", "point"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["bookmaker"] = df["bookmaker"].astype(str).str.lower()
    price = df["price"].to_numpy(float)
    imp = np.where(price > 0, 100.0 / (price + 100.0),
                   np.where(price < 0, (-price) / ((-price) + 100.0), np.nan))
    df["imp"] = imp
    df = df[df["imp"].notna() & (df["imp"] > 0)].copy()
    if len(df) == 0:
        return None
    df["point"] = df["point"].fillna(-9999.0).round(2)
    # two-way de-vig per (event, snapshot, book, market)
    gcols = ["sport", "snapshot_ts", "event_id", "bookmaker", "market"]
    df["n"] = df.groupby(gcols)["imp"].transform("count")
    df["nu"] = df.groupby(gcols)["outcome"].transform("nunique")
    df["s"] = df.groupby(gcols)["imp"].transform("sum")
    df = df[(df["n"] == 2) & (df["nu"] == 2) & (df["s"] > 0)].copy()
    if len(df) == 0:
        return None
    df["fair"] = df["imp"] / df["s"]
    df["is_sharp"] = df["bookmaker"].isin(SHARP_BOOKS)
    df["is_pin"] = df["bookmaker"].eq("pinnacle")

    out = []
    # h2h: rows per outcome (team)
    h = df[df["market"] == "h2h"].copy()
    if len(h):
        bkeys = ["sport", "snapshot_ts", "event_id", "commence_time", "home_team", "away_team", "market", "outcome"]
        cons = h.groupby(bkeys)["fair"].median().rename("p_cons")
        nbooks = h.groupby(bkeys)["fair"].count().rename("n_books")
        soft = h[~h["is_sharp"]].groupby(bkeys)["fair"].median().rename("p_soft")
        sharp = h[h["is_sharp"]].groupby(bkeys)["fair"].median().rename("p_sharp")
        pin = h[h["is_pin"]].groupby(bkeys)["fair"].first().rename("p_pin")
        nsharp = h[h["is_sharp"]].groupby(bkeys)["fair"].count().rename("n_sharp")
        x = pd.concat([cons, nbooks, soft, sharp, pin, nsharp], axis=1).reset_index()
        x["sel"] = x["outcome"]
        x["point"] = np.nan
        x = x.rename(columns={"outcome": "outcome_orig"})
        out.append(x)
    # spreads: rows per (outcome team, point)
    sp = df[df["market"] == "spreads"].copy()
    if len(sp):
        bkeys = ["sport", "snapshot_ts", "event_id", "commence_time", "home_team", "away_team", "market", "outcome", "point"]
        cons = sp.groupby(bkeys)["fair"].median().rename("p_cons")
        nbooks = sp.groupby(bkeys)["fair"].count().rename("n_books")
        soft = sp[~sp["is_sharp"]].groupby(bkeys)["fair"].median().rename("p_soft")
        sharp = sp[sp["is_sharp"]].groupby(bkeys)["fair"].median().rename("p_sharp")
        pin = sp[sp["is_pin"]].groupby(bkeys)["fair"].first().rename("p_pin")
        nsharp = sp[sp["is_sharp"]].groupby(bkeys)["fair"].count().rename("n_sharp")
        x = pd.concat([cons, nbooks, soft, sharp, pin, nsharp], axis=1).reset_index()
        x["sel"] = x["outcome"]
        x = x.rename(columns={"outcome": "outcome_orig"})
        out.append(x)
    # totals: rows for Over only at each point
    tt = df[(df["market"] == "totals") & (df["outcome"].astype(str).str.lower() == "over")].copy()
    if len(tt):
        bkeys = ["sport", "snapshot_ts", "event_id", "commence_time", "home_team", "away_team", "market", "point"]
        cons = tt.groupby(bkeys)["fair"].median().rename("p_cons")
        nbooks = tt.groupby(bkeys)["fair"].count().rename("n_books")
        soft = tt[~tt["is_sharp"]].groupby(bkeys)["fair"].median().rename("p_soft")
        sharp = tt[tt["is_sharp"]].groupby(bkeys)["fair"].median().rename("p_sharp")
        pin = tt[tt["is_pin"]].groupby(bkeys)["fair"].first().rename("p_pin")
        nsharp = tt[tt["is_sharp"]].groupby(bkeys)["fair"].count().rename("n_sharp")
        x = pd.concat([cons, nbooks, soft, sharp, pin, nsharp], axis=1).reset_index()
        x["sel"] = "Over"
        x["outcome_orig"] = np.nan
        out.append(x)
    if not out:
        return None
    z = pd.concat(out, ignore_index=True)
    return z[["sport", "snapshot_ts", "event_id", "commence_time", "home_team", "away_team",
             "market", "sel", "point", "p_cons", "p_soft", "p_sharp", "p_pin", "n_books", "n_sharp"]]


def build_books(limit_per_sport=None):
    con = duckdb.connect()
    con.execute("SET memory_limit='350MB'; SET threads=1;")
    parts = []
    audit = {}
    for sport in ["nba", "nhl", "nfl", "ncaab"]:
        files = sorted(glob.glob(os.path.join(SNAP_DIR, f"sport={sport}", "*.parquet")))
        if limit_per_sport:
            files = files[:limit_per_sport]
        n_files = 0
        rows = 0
        for i in range(0, len(files), 120):
            batch = files[i:i + 120]
            q = f"""
              SELECT sport, snapshot_ts, event_id, commence_time, home_team, away_team,
                     bookmaker, market, outcome, point, price
              FROM read_parquet({[str(x) for x in batch]})
              WHERE market IN ('h2h','spreads','totals')
            """
            df = con.execute(q).fetchdf()
            if len(df) == 0:
                continue
            z = agg_book_chunk(df)
            if z is not None and len(z):
                parts.append(z)
                rows += len(z)
            n_files += len(batch)
            if (i // 120) % 5 == 0:
                log(f"books {sport} files {n_files}/{len(files)} compact_rows {rows}")
        audit[sport] = {"files": len(files), "compact_rows": rows}
        log(f"books {sport} done files={len(files)} compact_rows={rows}")
    b = pd.concat(parts, ignore_index=True)
    b["snapshot_ts"] = b["snapshot_ts"].astype(str)
    b["commence_time"] = b["commence_time"].astype(str)
    sn = pd.to_datetime(b["snapshot_ts"], utc=True, errors="coerce")
    cm = pd.to_datetime(b["commence_time"], utc=True, errors="coerce")
    b["lead_h"] = (cm - sn).dt.total_seconds() / 3600.0
    b = b[b["lead_h"] > 0].copy()
    b["et_date"] = et_date_utc(b["commence_time"])
    b = b[b["et_date"].notna() & (b["et_date"] <= CUTOFF_ET)].copy()
    b = b[~b["et_date"].str.slice(5).isin(BAD_MMDD)].copy()
    b["snapshot_ts"] = b["snapshot_ts"].str.slice(0, 19) + "Z"
    b = b.drop_duplicates(["sport", "event_id", "snapshot_ts", "market", "sel", "point"]).copy()
    for c in ["p_cons", "p_soft", "p_sharp", "p_pin"]:
        b[c] = pd.to_numeric(b[c], errors="coerce").round(6)
    b["point"] = pd.to_numeric(b["point"], errors="coerce").round(2)
    b["n_books"] = b["n_books"].astype("Int32")
    b["n_sharp"] = b["n_sharp"].fillna(0).astype("Int16")
    path = os.path.join(IN, "books_compact.parquet")
    b.to_parquet(path, index=False, compression="zstd")
    audit["total_rows"] = int(len(b))
    audit["size_mb"] = round(os.path.getsize(path) / 1e6, 2)
    audit["sports"] = b.groupby("sport").size().to_dict()
    audit["markets"] = b.groupby("market").size().to_dict()
    log(f"books_compact rows={len(b)} size={audit['size_mb']}MB")
    return audit


# ---------------------------------------------------------------- Kalshi metadata + quotes
def build_kalshi():
    con = duckdb.connect()
    con.execute("SET memory_limit='350MB'; SET threads=1;")
    # 1) ticker metadata from quote_time_log (selected cols only, filtered)
    q = f"""
      SELECT series, ticker,
             any_value(yes_sub_title) AS tname,
             any_value(line) AS line,
             any_value(game_key) AS game_key,
             any_value(game_start_utc) AS game_start_utc,
             any_value(game_id) AS game_id
      FROM read_parquet('{QTL_GLOB}', union_by_name=true)
      WHERE pregame = true AND side = 'yes'
        AND series IN ({','.join("'" + s + "'" for s in GAME_SERIES)})
      GROUP BY 1,2
    """
    meta = con.execute(q).fetchdf()
    meta["game_start_utc"] = meta["game_start_utc"].astype(str)
    meta["slate_date"] = et_date_utc(meta["game_start_utc"])
    meta["line"] = pd.to_numeric(meta["line"], errors="coerce")
    meta = meta[meta["slate_date"].notna() & (meta["slate_date"] <= CUTOFF_ET)].copy()
    meta = meta[~meta["slate_date"].str.slice(5).isin(BAD_MMDD)].copy()
    meta["sport"] = meta["series"].map(lambda s: "NBA" if s.startswith("KXNBA") else
                                       "NCAAB" if s.startswith("KXNCAAMB") else
                                       "NHL" if s.startswith("KXNHL") else "NFL")
    meta["kind"] = meta["series"].map(lambda s: "spread" if s.endswith("SPREAD") else
                                      "total" if s.endswith("TOTAL") else "moneyline")
    meta["ev"] = meta["ticker"].str.split("-").str[1]
    meta.to_parquet(os.path.join(IN, "kalshi_meta.parquet"), index=False)
    log(f"kalshi_meta tickers={len(meta)} dates={meta.slate_date.nunique()} "
        f"{meta.slate_date.min()}..{meta.slate_date.max()} "
        f"by_series={meta.groupby('series').size().to_dict()}")

    # 2) Kalshi pregame snapshot quotes (already compact) -> wide yes/no rows
    q2 = f"""
      SELECT snapshot_id, ticker, any_value(series) series, any_value(sport) sport,
             any_value(game_start_utc) game_start_utc,
             max(case when side='yes' then bid end) yes_bid,
             max(case when side='yes' then ask end) yes_ask,
             max(case when side='no' then bid end) no_bid,
             max(case when side='no' then ask end) no_ask,
             min(minutes_to_tip) minutes_to_tip
      FROM read_parquet('{KALSHI_SNAP}')
      WHERE pregame = true AND minutes_to_tip > 0
        AND series IN ({','.join("'" + s + "'" for s in GAME_SERIES)})
        AND snapshot_id < '20261228T0000Z'
      GROUP BY 1,2
    """
    kq = con.execute(q2).fetchdf()
    kq["game_start_utc"] = kq["game_start_utc"].astype(str)
    kq["slate_date"] = et_date_utc(kq["game_start_utc"])
    kq = kq[kq["slate_date"].notna() & (kq["slate_date"] <= CUTOFF_ET)].copy()
    kq = kq[~kq["slate_date"].str.slice(5).isin(BAD_MMDD)].copy()
    kq["snap_ts"] = pd.to_datetime(kq["snapshot_id"], format="%Y%m%dT%H%MZ", utc=True, errors="coerce")
    start = pd.to_datetime(kq["game_start_utc"], utc=True, errors="coerce")
    kq["minutes_to_tip"] = (start - kq["snap_ts"]).dt.total_seconds() / 60.0
    kq = kq[kq["minutes_to_tip"] > 0].copy()
    for c in ["yes_bid", "yes_ask", "no_bid", "no_ask"]:
        kq[c] = pd.to_numeric(kq[c], errors="coerce")
    kq["spread"] = (kq["no_ask"] - kq["yes_bid"]).round(4)
    kq["mid"] = ((kq["yes_bid"] + kq["yes_ask"]) / 2.0).round(4)
    kq = kq.merge(meta[["ticker", "kind", "ev", "tname", "line", "game_key", "game_id"]],
                  on="ticker", how="inner")
    kq = kq.drop_duplicates(["snapshot_id", "ticker"]).copy()
    kq.to_parquet(os.path.join(IN, "kalshi_quotes_preoutcome.parquet"), index=False, compression="zstd")
    log(f"kalshi_quotes rows={len(kq)} tickers={kq.ticker.nunique()} dates={kq.slate_date.nunique()} "
        f"size={round(os.path.getsize(os.path.join(IN, 'kalshi_quotes_preoutcome.parquet'))/1e6,2)}MB")
    return {"kalshi_meta_tickers": int(len(meta)),
            "kalshi_quotes_rows": int(len(kq)),
            "kalshi_quotes_tickers": int(kq.ticker.nunique()),
            "kalshi_quotes_dates": int(kq.slate_date.nunique())}


# ---------------------------------------------------------------- outcomes + coverage
ALIAS = {"NBA": {"GS": "GSW", "NO": "NOP", "NY": "NYK", "SA": "SAS", "UTAH": "UTA", "WSH": "WAS"},
         "NHL": {"LAK": "LA", "NJD": "NJ", "SJS": "SJ", "TBL": "TB"},
         "NFL": {"JAX": "JAC", "WSH": "WAS", "LA": "LAR"}}
GAMES2KALSHI = {"NBA": {"GS": "GSW", "NO": "NOP", "NY": "NYK", "SA": "SAS", "UTAH": "UTA", "WSH": "WAS"},
                "NHL": {"LAK": "LA", "NJD": "NJ", "SJS": "SJ", "TBL": "TB"},
                "NFL": {"JAX": "JAC", "LA": "LAR", "WSH": "WAS"}}


def kcode(sport, c):
    c = str(c).strip().upper()
    return ALIAS.get(sport, {}).get(c, c)


def games_code(sport, k):
    k = str(k).strip().upper()
    for g, kk in GAMES2KALSHI.get(sport, {}).items():
        if kk == k:
            return g
    return k


def build_outcomes_and_coverage():
    con = duckdb.connect()
    con.execute("SET memory_limit='350MB'; SET threads=1;")
    # results.jsonl settled map
    res = {}
    n_lines = 0
    with open(RESULTS) as fh:
        for line in fh:
            n_lines += 1
            try:
                d = json.loads(line)
            except Exception:
                continue
            tk = str(d.get("ticker", ""))
            r = str(d.get("result", "")).lower()
            if d.get("status") == "finalized" and r in ("yes", "no"):
                res[tk] = 1 if r == "yes" else 0
    # pro score tables
    scores = {}

    def add(sp, d, h, a, hs, as_):
        if pd.isna(hs) or pd.isna(as_):
            return
        h2, a2 = kcode(sp, h), kcode(sp, a)
        scores[(sp, str(d)[:10], frozenset([h2, a2]))] = {h2: float(hs), a2: float(as_)}

    g = pd.read_parquet(os.path.join(B19, "nba_games.parquet"),
                        columns=["date", "away", "home", "away_score", "home_score"])
    for r in g.itertuples(index=False):
        add("NBA", r.date, r.home, r.away, r.home_score, r.away_score)
    g = pd.read_parquet(os.path.join(B19, "nhl_games.parquet"),
                        columns=["date", "start_utc", "away", "home", "away_score", "home_score"])
    ed = et_date_utc(g["start_utc"])
    g["d_et"] = ed.where(ed.notna(), g["date"].astype(str).str[:10])
    for r in g.itertuples(index=False):
        add("NHL", r.d_et, r.home, r.away, r.home_score, r.away_score)
    g = pd.read_parquet(os.path.join(B19, "nfl_games.parquet"),
                        columns=["gameday", "away_team", "home_team", "away_score", "home_score"])
    for r in g.itertuples(index=False):
        add("NFL", str(r.gameday)[:10], r.home_team, r.away_team, r.home_score, r.away_score)
    log(f"outcomes loaded results={len(res)} pro_scores={len(scores)}")

    # Kalshi ticker event team codes from ticker itself
    meta = pd.read_parquet(os.path.join(IN, "kalshi_meta.parquet"))
    meta["code"] = None
    m = meta["kind"] == "moneyline"
    meta.loc[m, "code"] = meta.loc[m, "ticker"].str.rsplit("-", n=1).str[1]
    m = meta["kind"] == "spread"
    meta.loc[m, "code"] = meta.loc[m, "ticker"].str.rsplit("-", n=1).str[1].str.replace(r"\d+$", "", regex=True)
    meta.loc[m, "line"] = meta.loc[m, "ticker"].str.rsplit("-", n=1).str[1].str.extract(r"(\d+)$")[0].astype(float) - 0.5
    m = meta["kind"].eq("total")
    meta.loc[m, "line"] = meta.loc[m, "ticker"].str.rsplit("-", n=1).str[1].astype(float) - 0.5
    meta["code"] = meta["code"].where(meta["code"].notna(), None)
    # event -> two team codes (pro sports): from ML/spread tickers
    team_codes = {}
    for r in meta[meta["code"].notna()].itertuples(index=False):
        team_codes.setdefault((r.sport, r.ev), set()).add(kcode(r.sport, r.code))
    team_codes = {k: sorted(v) for k, v in team_codes.items() if len(v) >= 2}
    # grade yes outcome
    ys = []
    srcs = []
    for r in meta.itertuples(index=False):
        tk = r.ticker
        if tk in res:
            ys.append(res[tk]); srcs.append("results"); continue
        y = None; src = None
        if r.sport in ("NBA", "NHL", "NFL"):
            codes = team_codes.get((r.sport, r.ev))
            if codes and len(codes) == 2 and r.code is not None:
                sel = kcode(r.sport, r.code)
                s = scores.get((r.sport, r.slate_date, frozenset(codes)))
                if s is not None and sel in s:
                    oth = [v for k2, v in s.items() if k2 != sel][0]
                    if r.kind == "moneyline":
                        y = int(s[sel] > oth)
                    elif r.kind == "spread" and pd.notna(r.line):
                        y = int(s[sel] - oth >= float(r.line))
                    elif r.kind == "total" and pd.notna(r.line):
                        y = int(sum(s.values()) >= float(r.line))
                    src = "score" if y is not None else None
        ys.append(y); srcs.append(src)
    meta["y_yes"] = ys
    meta["grade_src"] = srcs
    meta.to_parquet(os.path.join(IN, "kalshi_meta.parquet"), index=False)
    log(f"graded kalshi tickers: {int(meta.y_yes.notna().sum())}/{len(meta)} "
        f"by_sport={meta[meta.y_yes.notna()].groupby('sport').size().to_dict()}")

    # join outcomes into quotes
    q = pd.read_parquet(os.path.join(IN, "kalshi_quotes_preoutcome.parquet"))
    q = q.merge(meta[["ticker", "y_yes", "grade_src", "code"]], on="ticker", how="left")
    q = q.drop_duplicates(["snapshot_id", "ticker"]).copy()
    path = os.path.join(IN, "kalshi_quotes.parquet")
    q.to_parquet(path, index=False, compression="zstd")
    os.remove(os.path.join(IN, "kalshi_quotes_preoutcome.parquet"))

    # coverage audit (global F3 gate: quote_time_log + results.jsonl, <= cutoff)
    qtl_stats = con.execute(f"""
      SELECT count(*) rows, count(distinct ticker) tickers,
             count(distinct strftime(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d')) et_dates,
             min(strftime(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d')) d_min,
             max(strftime(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d')) d_max,
             count(distinct snapshot_id) snaps
      FROM read_parquet('{QTL_GLOB}', union_by_name=true)
      WHERE pregame = true AND ask_valid = true AND minutes_to_tip > 0
        AND snapshot_id >= '20261203' AND snapshot_id < '20261227'
    """).fetchdf().iloc[0].to_dict()
    qtl_t = [r[0] for r in con.execute(f"""
      SELECT DISTINCT ticker FROM read_parquet('{QTL_GLOB}', union_by_name=true)
      WHERE pregame = true AND ask_valid = true AND minutes_to_tip > 0
        AND snapshot_id >= '20261203' AND snapshot_id < '20261227'
    """).fetchall()]
    qtl_dates = set(et_date_utc([r[0] for r in con.execute(f"""
      SELECT DISTINCT game_start_utc FROM read_parquet('{QTL_GLOB}', union_by_name=true)
      WHERE pregame = true AND ask_valid = true AND minutes_to_tip > 0
        AND snapshot_id >= '20261203' AND snapshot_id < '20261227'
    """).fetchall()]).dropna().tolist())
    joined = set(qtl_t) & set(res.keys())
    joined_dates = set()
    for t in joined:
        p = str(t).split("-")
        if len(p) > 1 and p[1].startswith("26DEC"):
            try:
                from datetime import datetime
                joined_dates.add(datetime.strptime(p[1][:7], "%y%b%d").date().isoformat())
            except Exception:
                pass
    cov = {
        "results_jsonl_lines": int(n_lines),
        "results_jsonl_finalized_tickers": int(len(res)),
        "quote_time_log_rows_pregame_valid": int(qtl_stats["rows"]),
        "quote_time_log_tickers": int(qtl_stats["tickers"]),
        "quote_time_log_et_dates": int(qtl_stats["et_dates"]),
        "quote_time_log_date_min": str(qtl_stats["d_min"]),
        "quote_time_log_date_max": str(qtl_stats["d_max"]),
        "quote_time_log_snapshots": int(qtl_stats["snaps"]),
        "joined_results_tickers": int(len(joined)),
        "joined_results_et_dates": int(len(joined_dates)),
        "joined_date_min": min(joined_dates) if joined_dates else None,
        "joined_date_max": max(joined_dates) if joined_dates else None,
        "gate_min_dates": 15,
        "gate_min_legs": 23000,
        "gate_pass": bool(len(joined) >= 23000 and len(joined_dates) >= 15),
        "kalshi_game_tickers_total": int(len(meta)),
        "kalshi_game_tickers_graded": int(meta.y_yes.notna().sum()),
        "kalshi_game_graded_by_sport": meta[meta.y_yes.notna()].groupby("sport").size().to_dict(),
        "kalshi_quotes_rows": int(len(q)),
        "kalshi_quotes_dates": int(q.slate_date.nunique()),
        "kalshi_quotes_date_min": str(q.slate_date.min()),
        "kalshi_quotes_date_max": str(q.slate_date.max()),
        "kalshi_quotes_tickers": int(q.ticker.nunique()),
        "kalshi_quotes_size_mb": round(os.path.getsize(path) / 1e6, 2),
    }
    with open(os.path.join(IN, "coverage_audit.json"), "w") as fh:
        json.dump(cov, fh, indent=2)
    log("coverage_audit " + json.dumps({k: cov[k] for k in (
        "results_jsonl_finalized_tickers", "quote_time_log_rows_pregame_valid",
        "quote_time_log_et_dates", "joined_results_tickers", "joined_results_et_dates",
        "gate_pass", "kalshi_game_tickers_graded", "kalshi_quotes_rows")}))
    return cov


def main():
    os.makedirs(IN, exist_ok=True)
    limit = None
    if "--limit" in sys.argv:
        limit = int(sys.argv[sys.argv.index("--limit") + 1])
    summary = {}
    summary["books"] = build_books(limit_per_sport=limit)
    summary["kalshi"] = build_kalshi()
    summary["outcomes_coverage"] = build_outcomes_and_coverage()
    with open(os.path.join(WORK, "prep_summary.json"), "w") as fh:
        json.dump(summary, fh, indent=2, default=str)
    log("PREP DONE")


if __name__ == "__main__":
    main()
