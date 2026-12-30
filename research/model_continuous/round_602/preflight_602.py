#!/usr/bin/env python3
"""Round 602 outcome-free metadata preflight.

Reads only the fresh never-scored NFL `game_snapshots` `spreads` tape
(`AGENT37_INPUT_DIR/sport=nfl/*.parquet`) plus identity/date columns from
`nfl_games.csv` (`AGENT37_INPUT_DIR/nfl_games.csv`) for match-coverage metadata.
Computes NO outcomes, NO outcome join scores, NO Brier/LL/ROI. Writes only
`preflight_602.json` to AGENT37_OUTPUT_DIR. Light memory (reads file by file).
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
            "bookmaker", "market", "outcome", "point", "price"]
    parts = []
    rows_total = 0
    rows_spreads = 0
    for f in files:
        d = pd.read_parquet(f, columns=cols)
        rows_total += int(len(d))
        if len(d) == 0:
            continue
        d = d[d["market"].astype(str) == "spreads"].copy()
        if len(d) == 0:
            continue
        rows_spreads += int(len(d))
        d["snapshot_ts"] = pd.to_datetime(d["snapshot_ts"], utc=True, errors="coerce")
        d["commence_time"] = pd.to_datetime(d["commence_time"], utc=True, errors="coerce")
        d = d[d["snapshot_ts"].notna() & d["commence_time"].notna()]
        d = d[d["snapshot_ts"] < d["commence_time"]]
        if len(d) == 0:
            continue
        d["imp"] = imp(d["price"])
        d["point"] = pd.to_numeric(d["point"], errors="coerce")
        d = d[np.isfinite(d["imp"]) & (d["imp"] > 0) & (d["imp"] < 1) & d["point"].notna()]
        is_home = d["outcome"].astype(str) == d["home_team"].astype(str)
        is_away = d["outcome"].astype(str) == d["away_team"].astype(str)
        d = d[is_home | is_away].copy()
        if len(d) == 0:
            continue
        d["side"] = np.where(is_home & ~is_away, "Home", "Away")
        piv = d.pivot_table(
            index=["event_id", "bookmaker", "snapshot_ts", "home_team", "away_team", "commence_time"],
            columns="side", values=["imp", "point"], aggfunc="mean")
        if len(piv) == 0:
            continue
        piv.columns = [f"{a}_{b}" for a, b in piv.columns]
        need = ["imp_Home", "imp_Away", "point_Home", "point_Away"]
        if any(c not in piv.columns for c in need):
            continue
        piv = piv.dropna(subset=need).reset_index()
        piv = piv[(piv["point_Home"] + piv["point_Away"]).abs() <= 1e-6].copy()
        if len(piv) == 0:
            continue
        piv["p_home"] = piv["imp_Home"] / (piv["imp_Home"] + piv["imp_Away"])
        piv["overround"] = piv["imp_Home"] + piv["imp_Away"] - 1.0
        parts.append(piv[["event_id", "bookmaker", "snapshot_ts", "home_team", "away_team",
                           "commence_time", "point_Home", "p_home", "overround"]])

    bk = pd.concat(parts, ignore_index=True)
    bk = bk[np.isfinite(bk["p_home"]) & (bk["p_home"] > 0) & (bk["p_home"] < 1)].copy()
    print("files", len(files), "rows_total", rows_total, "rows_spreads_pregame", rows_spreads,
          "book_snap_rows", len(bk), flush=True)

    recs = []
    for (eid, ts), g in bk.groupby(["event_id", "snapshot_ts"], sort=False):
        vc = g["point_Home"].value_counts()
        maxc = int(vc.max())
        modal = float(sorted(vc[vc == maxc].index.tolist())[0])
        gm = g[g["point_Home"] == modal]
        n = int(len(gm))
        if n < 3:
            continue
        ph = gm["p_home"].to_numpy(float)
        ov = gm["overround"].to_numpy(float)
        pin_rows = gm[gm["bookmaker"].astype(str).str.lower() == "pinnacle"]
        recs.append({
            "event_id": eid, "snapshot_ts": ts,
            "home_team": g["home_team"].iloc[0], "away_team": g["away_team"].iloc[0],
            "commence_time": g["commence_time"].iloc[0],
            "line_home": modal,
            "p_med": float(np.median(ph)),
            "overround_med": float(np.median(ov)),
            "nbooks": n,
            "disp": float(np.std(ph, ddof=1)) if n >= 2 else np.nan,
            "p_pin": float(pin_rows["p_home"].iloc[0]) if len(pin_rows) else np.nan,
            "pin_on_modal": bool(len(pin_rows) > 0),
        })
    q = pd.DataFrame(recs)
    if len(q) == 0:
        raise SystemExit("no qualifying >=3-book modal-line snapshots")
    q = q.sort_values(["event_id", "snapshot_ts"])

    n_snap_raw = bk.groupby("event_id")["snapshot_ts"].nunique().rename("n_snapshots_all_pre").reset_index()
    n_books_all = bk.groupby("event_id")["bookmaker"].nunique().rename("n_books_all").reset_index()
    n_qual = q.groupby("event_id").size().rename("n_snapshots_qual").reset_index()
    close = q.groupby("event_id").tail(1).copy()
    open_ = q.groupby("event_id").head(1).copy()
    close = close.rename(columns={"snapshot_ts": "close_snapshot_ts", "p_med": "p_close",
                                  "disp": "disp_close", "nbooks": "nbooks_close",
                                  "overround_med": "overround_close", "p_pin": "p_pin_close",
                                  "line_home": "line_home_close", "pin_on_modal": "pin_on_modal_close"})
    open_ = open_.rename(columns={"snapshot_ts": "open_snapshot_ts", "p_med": "p_open",
                                  "nbooks": "nbooks_open", "overround_med": "overround_open",
                                  "line_home": "line_home_open"}).copy()
    ev = close[["event_id", "close_snapshot_ts", "p_close", "nbooks_close", "disp_close",
                "overround_close", "p_pin_close", "line_home_close", "pin_on_modal_close",
                "home_team", "away_team", "commence_time"]].copy()
    ev = ev.merge(open_[["event_id", "open_snapshot_ts", "p_open", "nbooks_open",
                         "overround_open", "line_home_open"]], on="event_id", how="left")
    ev = ev.merge(n_qual, on="event_id", how="left").merge(n_snap_raw, on="event_id", how="left").merge(
        n_books_all, on="event_id", how="left")
    ev["has_two_snapshots"] = ev["open_snapshot_ts"] < ev["close_snapshot_ts"]
    ev["quote_age_h"] = (ev["commence_time"] - ev["close_snapshot_ts"]).dt.total_seconds() / 3600.0
    two = ev["has_two_snapshots"]
    ev["move"] = np.where(two, logit(ev["p_close"]) - logit(ev["p_open"]), np.nan)
    ev["move_abs"] = np.abs(ev["move"])
    ev["sharp_gap"] = logit(ev["p_close"]) - logit(ev["p_pin_close"])
    ev["line_move"] = np.where(two, ev["line_home_close"] - ev["line_home_open"], np.nan)
    ev["pt_date"] = ev["commence_time"].dt.tz_convert("America/Los_Angeles").dt.strftime("%Y-%m-%d")
    ev["utc_date"] = ev["commence_time"].dt.strftime("%Y-%m-%d")
    pt = pd.to_datetime(ev["pt_date"])
    ev["season"] = np.where(pt.dt.month >= 8, pt.dt.year, pt.dt.year - 1).astype(int)
    ev["hk"] = ev["home_team"].map(NFL_TM)
    ev["ak"] = ev["away_team"].map(NFL_TM)

    unmapped_teams = sorted(set(ev.loc[ev["hk"].isna(), "home_team"].astype(str)) |
                            set(ev.loc[ev["ak"].isna(), "away_team"].astype(str)))

    # Outcome-free identity/date match coverage against nfl_games.csv (no scores read)
    nf = pd.read_csv(IN / "nfl_games.csv", usecols=["game_id", "season", "gameday", "home_team", "away_team"])
    nf = nf[nf["season"].isin([2024, 2025, 2026])].copy()
    src = pd.DataFrame({
        "match_gid": nf["game_id"].astype(str),
        "match_date": nf["gameday"].astype(str).str[:10],
        "home": nf["home_team"].astype(str),
        "away": nf["away_team"].astype(str),
        "match_season": nf["season"].astype(int),
    }).sort_values(["match_date", "match_gid"]).drop_duplicates("match_gid").reset_index(drop=True)
    pool = ev.merge(src, left_on=["hk", "ak"], right_on=["home", "away"], how="left")
    pool["d_pt"] = (pd.to_datetime(pool["match_date"]) - pd.to_datetime(pool["pt_date"])).abs().dt.days
    pool["d_utc"] = (pd.to_datetime(pool["match_date"]) - pd.to_datetime(pool["utc_date"])).abs().dt.days
    pool["d_min"] = pool[["d_pt", "d_utc"]].min(axis=1)
    kept = pool[pool["d_min"].notna() & (pool["d_min"] <= 1)].copy()
    kept = kept.sort_values(["event_id", "d_pt", "d_utc", "match_date", "match_gid"]).drop_duplicates("event_id")
    matched_events = int(kept["event_id"].nunique())
    match_by_season = {str(k): int(v) for k, v in kept.drop_duplicates("event_id")["match_season"].value_counts().sort_index().items()}
    ev_by_season = {str(k): int(v) for k, v in ev["season"].value_counts().sort_index().items()}

    fcols = ["p_close", "p_open", "move_abs", "disp_close", "sharp_gap",
             "overround_close", "quote_age_h", "nbooks_close", "line_home_close"]
    corr = {}
    for i, a in enumerate(fcols):
        for b in fcols[i + 1:]:
            s = ev[[a, b]].apply(pd.to_numeric, errors="coerce").dropna()
            if len(s) > 2:
                corr[f"{a}~{b}"] = float(s[a].corr(s[b]))

    out = {
        "files": len(files),
        "rows_total": rows_total,
        "rows_spreads_pregame": rows_spreads,
        "book_snapshot_rows": int(len(bk)),
        "events_with_ge3books_close": int(len(ev)),
        "date_range_pt": [str(ev["pt_date"].min()), str(ev["pt_date"].max())],
        "seasons": ev_by_season,
        "season_dates": {str(k): [str(g["pt_date"].min()), str(g["pt_date"].max())]
                         for k, g in ev.groupby("season")},
        "months_pt": {str(k): int(v) for k, v in ev["pt_date"].str[:7].value_counts().sort_index().items()},
        "books": sorted(set(bk["bookmaker"].astype(str))),
        "n_books_all": desc(ev["n_books_all"]),
        "nbooks_close": desc(ev["nbooks_close"]),
        "n_snapshots_all_pre": desc(ev["n_snapshots_all_pre"]),
        "n_snapshots_qual": desc(ev["n_snapshots_qual"]),
        "events_two_snapshots": int(ev["has_two_snapshots"].sum()),
        "events_single_snapshot": int((~ev["has_two_snapshots"]).sum()),
        "quote_age_h": desc(ev["quote_age_h"]),
        "line_home_close": desc(ev["line_home_close"]),
        "line_move": desc(ev["line_move"]),
        "p_close": desc(ev["p_close"]),
        "p_open": desc(ev["p_open"]),
        "disp_close": desc(ev["disp_close"]),
        "overround_close": desc(ev["overround_close"]),
        "move_abs": desc(ev.loc[ev["has_two_snapshots"], "move_abs"]),
        "sharp_gap": desc(ev["sharp_gap"]),
        "nonmissing": {
            "move_abs": int(ev.loc[ev["has_two_snapshots"], "move_abs"].notna().sum()),
            "disp_close": int(ev["disp_close"].notna().sum()),
            "sharp_gap": int(ev["sharp_gap"].notna().sum()),
            "pinnacle_fraction": float(ev["p_pin_close"].notna().mean()),
        },
        "unmapped_teams": unmapped_teams,
        "unmapped_events": int(ev["hk"].isna().sum() + ev["ak"].isna().sum()),
        "match_coverage_outcome_free": {
            "nfl_games_scheduled_rows_2024_2026": int(len(nf)),
            "events_in_panel": int(len(ev)),
            "matched_events": matched_events,
            "unmatched_events": int(len(ev)) - matched_events,
            "matched_by_match_season": match_by_season,
        },
        "factor_corr": corr,
        "note": "outcome-free preflight; no score, no outcome join, no fit",
    }
    (OUT / "preflight_602.json").write_text(json.dumps(out, indent=2))
    print(json.dumps({k: v for k, v in out.items() if k not in ("books", "factor_corr")}, indent=2)[:5000], flush=True)


if __name__ == "__main__":
    main()
