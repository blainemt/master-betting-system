#!/usr/bin/env python3
"""Round 595 outcome-free metadata preflight.

Reads only the fresh multi-season NFL snapshot tape
`data/odds_api_historical/game_snapshots/sport=nfl/*.parquet` (uploaded to
AGENT37_INPUT_DIR/sport=nfl/). Computes NO outcomes, NO outcome join, NO score
and NO factor-outcome statistic. Writes only `preflight_595.json` to
AGENT37_OUTPUT_DIR. Light memory (reads h2h rows file by file).
"""
from __future__ import annotations

import glob
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

IN = Path(os.environ.get("AGENT37_INPUT_DIR", "."))
OUT = Path(os.environ.get("AGENT37_OUTPUT_DIR", "./out"))
OUT.mkdir(parents=True, exist_ok=True)
SRC = IN / "sport=nfl"

EPS = 1e-6

NFL_TM = {'Arizona Cardinals': 'ARI', 'Atlanta Falcons': 'ATL', 'Baltimore Ravens': 'BAL', 'Buffalo Bills': 'BUF',
          'Carolina Panthers': 'CAR', 'Chicago Bears': 'CHI', 'Cincinnati Bengals': 'CIN', 'Cleveland Browns': 'CLE',
          'Dallas Cowboys': 'DAL', 'Denver Broncos': 'DEN', 'Detroit Lions': 'DET', 'Green Bay Packers': 'GB',
          'Houston Texans': 'HOU', 'Indianapolis Colts': 'IND', 'Jacksonville Jaguars': 'JAX',
          'Kansas City Chiefs': 'KC', 'Las Vegas Raiders': 'LV', 'Los Angeles Chargers': 'LAC',
          'Los Angeles Rams': 'LA', 'Miami Dolphins': 'MIA', 'Minnesota Vikings': 'MIN',
          'New England Patriots': 'NE', 'New Orleans Saints': 'NO', 'New York Giants': 'NYG',
          'New York Jets': 'NYJ', 'Philadelphia Eagles': 'PHI', 'Pittsburgh Steelers': 'PIT',
          'Seattle Seahawks': 'SEA', 'San Francisco 49ers': 'SF', 'Tampa Bay Buccaneers': 'TB',
          'Tennessee Titans': 'TEN', 'Washington Commanders': 'WAS'}


def imp(p):
    p = pd.to_numeric(p, errors="coerce")
    return np.where(p < 0, -p / (100.0 - p), 100.0 / (p + 100.0))


def logit(p):
    pc = np.clip(p, EPS, 1.0 - EPS)
    return np.log(pc / (1.0 - pc))


def desc(s):
    s = pd.to_numeric(pd.Series(s), errors="coerce").dropna()
    if len(s) == 0:
        return {"n": 0}
    return {
        "n": int(len(s)), "mean": float(s.mean()), "sd": float(s.std(ddof=1)) if len(s) > 1 else 0.0,
        "min": float(s.min()), "p25": float(s.quantile(0.25)), "median": float(s.median()),
        "p75": float(s.quantile(0.75)), "max": float(s.max()),
    }


def main():
    files = sorted(glob.glob(str(SRC / "*.parquet")))
    if not files:
        raise SystemExit(f"no parquet files under {SRC}")
    cols = ["snapshot_ts", "commence_time", "event_id", "home_team", "away_team",
            "bookmaker", "market", "outcome", "price"]
    parts = []
    rows_total = 0
    rows_h2h = 0
    for f in files:
        d = pd.read_parquet(f, columns=cols)
        rows_total += int(len(d))
        if len(d) == 0:
            continue
        d = d[d["market"].astype(str) == "h2h"].copy()
        if len(d) == 0:
            continue
        rows_h2h += int(len(d))
        d["snapshot_ts"] = pd.to_datetime(d["snapshot_ts"], utc=True, errors="coerce")
        d["commence_time"] = pd.to_datetime(d["commence_time"], utc=True, errors="coerce")
        d = d[d["snapshot_ts"].notna() & d["commence_time"].notna()]
        d = d[d["snapshot_ts"] < d["commence_time"]]
        if len(d) == 0:
            continue
        d["imp"] = imp(d["price"])
        d = d[np.isfinite(d["imp"]) & (d["imp"] > 0) & (d["imp"] < 1)]
        is_home = d["outcome"].astype(str) == d["home_team"].astype(str)
        is_away = d["outcome"].astype(str) == d["away_team"].astype(str)
        d = d[is_home | is_away].copy()
        if len(d) == 0:
            continue
        d["side"] = np.where(d["outcome"].astype(str) == d["home_team"].astype(str), "Home", "Away")
        piv = d.pivot_table(index=["event_id", "bookmaker", "snapshot_ts", "home_team", "away_team", "commence_time"],
                            columns="side", values="imp", aggfunc="mean").reset_index()
        piv = piv.dropna(subset=["Home", "Away"])
        if len(piv) == 0:
            continue
        piv["p_home"] = piv["Home"] / (piv["Home"] + piv["Away"])
        parts.append(piv[["event_id", "bookmaker", "snapshot_ts", "home_team", "away_team",
                           "commence_time", "p_home"]])
    bk = pd.concat(parts, ignore_index=True)
    print("files", len(files), "rows_total", rows_total, "rows_h2h_pregame", rows_h2h,
          "book_snap_rows", len(bk), flush=True)

    # per (event_id, snapshot_ts) consensus with >=3 books
    agg = bk.groupby(["event_id", "snapshot_ts"]).agg(
        p_med=("p_home", "median"),
        nbooks=("bookmaker", "nunique"),
        disp=("p_home", lambda v: v.std(ddof=1) if len(v) >= 2 else np.nan),
        home_team=("home_team", "first"), away_team=("away_team", "first"),
        commence_time=("commence_time", "first"),
    ).reset_index()
    pin = bk[bk["bookmaker"].astype(str).str.lower() == "pinnacle"].groupby(
        ["event_id", "snapshot_ts"])["p_home"].mean().reset_index().rename(columns={"p_home": "p_pin"})
    agg = agg.merge(pin, on=["event_id", "snapshot_ts"], how="left")
    n_snap_raw = bk.groupby("event_id")["snapshot_ts"].nunique().rename("n_snapshots_all_pre").reset_index()
    n_books_all = bk.groupby("event_id")["bookmaker"].nunique().rename("n_books_all").reset_index()
    qual = agg[agg["nbooks"] >= 3].sort_values(["event_id", "snapshot_ts"]).copy()
    n_qual = qual.groupby("event_id").size().rename("n_snapshots_qual").reset_index()
    close = qual.groupby("event_id").tail(1).copy()
    open_ = qual.groupby("event_id").head(1).copy()
    close = close.rename(columns={"snapshot_ts": "close_snapshot_ts", "p_med": "p_close",
                                  "disp": "disp_close", "nbooks": "nbooks_close", "p_pin": "p_pin_close"})
    open_ = open_.rename(columns={"snapshot_ts": "open_snapshot_ts", "p_med": "p_open",
                                  "nbooks": "nbooks_open", "p_pin": "p_pin_open"})
    ev = close[["event_id", "close_snapshot_ts", "p_close", "nbooks_close", "disp_close",
                "p_pin_close", "home_team", "away_team", "commence_time"]].copy()
    ev = ev.merge(open_[["event_id", "open_snapshot_ts", "p_open", "nbooks_open"]], on="event_id", how="left")
    ev = ev.merge(n_qual, on="event_id", how="left").merge(n_snap_raw, on="event_id", how="left").merge(
        n_books_all, on="event_id", how="left")
    ev["has_two_snapshots"] = ev["open_snapshot_ts"] < ev["close_snapshot_ts"]
    ev["quote_age_h"] = (ev["commence_time"] - ev["close_snapshot_ts"]).dt.total_seconds() / 3600.0
    ev["move"] = logit(ev["p_close"]) - logit(ev["p_open"])
    ev["move_abs"] = ev["move"].abs()
    ev["sharp_gap"] = logit(ev["p_close"]) - logit(ev["p_pin_close"])
    ev["pt_date"] = ev["commence_time"].dt.tz_convert("America/Los_Angeles").dt.strftime("%Y-%m-%d")
    ev["utc_date"] = ev["commence_time"].dt.strftime("%Y-%m-%d")
    pt = pd.to_datetime(ev["pt_date"])
    ev["season"] = np.where(pt.dt.month >= 8, pt.dt.year, pt.dt.year - 1).astype(int)
    ev["hk"] = ev["home_team"].map(NFL_TM)
    ev["ak"] = ev["away_team"].map(NFL_TM)

    unmapped_teams = sorted(set(ev.loc[ev["hk"].isna(), "home_team"].astype(str)) |
                            set(ev.loc[ev["ak"].isna(), "away_team"].astype(str)))
    # factor correlations among themselves (outcome-free)
    fcols = ["p_close", "p_open", "move_abs", "disp_close", "sharp_gap", "quote_age_h", "nbooks_close"]
    corr = {}
    for i, a in enumerate(fcols):
        for b in fcols[i + 1:]:
            s = ev[[a, b]].apply(pd.to_numeric, errors="coerce").dropna()
            if len(s) > 2:
                corr[f"{a}~{b}"] = float(s[a].corr(s[b]))

    seasons = {str(k): int(v) for k, v in ev["season"].value_counts().sort_index().items()}
    out = {
        "files": len(files),
        "rows_total": rows_total,
        "rows_h2h_pregame": rows_h2h,
        "book_snapshot_rows": int(len(bk)),
        "events_with_ge3books_close": int(len(ev)),
        "date_range_pt": [str(ev["pt_date"].min()), str(ev["pt_date"].max())],
        "seasons": seasons,
        "season_dates": {str(k): [str(g["pt_date"].min()), str(g["pt_date"].max())]
                         for k, g in ev.groupby("season")},
        "books": sorted(set(bk["bookmaker"].astype(str))),
        "n_books_all": desc(ev["n_books_all"]),
        "nbooks_close": desc(ev["nbooks_close"]),
        "n_snapshots_all_pre": desc(ev["n_snapshots_all_pre"]),
        "n_snapshots_qual": desc(ev["n_snapshots_qual"]),
        "events_two_snapshots": int(ev["has_two_snapshots"].sum()),
        "events_single_snapshot": int((~ev["has_two_snapshots"]).sum()),
        "quote_age_h": desc(ev["quote_age_h"]),
        "events_age_le6h": int((ev["quote_age_h"] <= 6).sum()),
        "events_age_le24h": int((ev["quote_age_h"] <= 24).sum()),
        "p_close": desc(ev["p_close"]),
        "p_open": desc(ev["p_open"]),
        "move_abs": desc(ev.loc[ev["has_two_snapshots"], "move_abs"]),
        "disp_close": desc(ev["disp_close"]),
        "sharp_gap": desc(ev["sharp_gap"]),
        "nonmissing": {
            "move_abs": int(ev.loc[ev["has_two_snapshots"], "move_abs"].notna().sum()),
            "disp_close": int(ev["disp_close"].notna().sum()),
            "sharp_gap": int(ev["sharp_gap"].notna().sum()),
            "pinnacle_fraction": float(ev["p_pin_close"].notna().mean()),
        },
        "unmapped_teams": unmapped_teams,
        "unmapped_events": int(ev["hk"].isna().sum() + ev["ak"].isna().sum()),
        "factor_corr": corr,
        "note": "outcome-free preflight; no score, no outcome join, no fit",
    }
    (OUT / "preflight_595.json").write_text(json.dumps(out, indent=2))
    print(json.dumps({k: v for k, v in out.items() if k not in ("books", "factor_corr")}, indent=2)[:4000], flush=True)


if __name__ == "__main__":
    main()
