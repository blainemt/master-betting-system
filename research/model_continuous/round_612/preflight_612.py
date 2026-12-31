#!/usr/bin/env python3
"""Round 612 outcome-free preflight.

Reads the fresh never-scored NFL `game_snapshots` `totals` compact extract
(`AGENT37_INPUT_DIR/nfl_totals_extract.parquet`) and ONLY the identity/date
columns of `nfl_games.csv` (`game_id, season, gameday, home_team, away_team`)
for match-coverage metadata. Computes NO scores, NO y, NO outcome join scores,
NO Brier/LL/ROI.

Writes `preflight_612.json` and the outcome-free event-level panel
`panel_612.parquet` (identity, dates, close/open consensus fields; NO outcome
column) to AGENT37_OUTPUT_DIR.
"""
from __future__ import annotations

import json
import os
from collections import defaultdict
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

IN = Path(os.environ.get("AGENT37_INPUT_DIR", "."))
OUT = Path(os.environ.get("AGENT37_OUTPUT_DIR", "./out"))
OUT.mkdir(parents=True, exist_ok=True)
EXTRACT = IN / "nfl_totals_extract.parquet"
NFL_GAMES = IN / "nfl_games.csv"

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
    p = np.asarray(p, dtype=float)
    pc = np.clip(p, EPS, 1.0 - EPS)
    return np.log(pc / (1.0 - pc))


def desc(s):
    s = pd.to_numeric(pd.Series(s), errors="coerce").dropna()
    if len(s) == 0:
        return {"n": 0}
    return {
        "n": int(len(s)), "mean": float(s.mean()),
        "sd": float(s.std(ddof=1)) if len(s) > 1 else 0.0,
        "min": float(s.min()), "p25": float(s.quantile(0.25)),
        "median": float(s.median()), "p75": float(s.quantile(0.75)),
        "max": float(s.max()),
    }


def modal_line(vals):
    """Deterministic modal line: highest count; tie -> nearest median; tie -> smaller."""
    s = pd.Series(vals, dtype=float).dropna()
    if len(s) == 0:
        return np.nan, 0
    med = float(s.median())
    vc = s.round(4).value_counts()
    best_cnt = int(vc.max())
    cands = [float(v) for v in vc[vc == best_cnt].index]
    cands.sort(key=lambda v: (abs(v - med), v))
    return cands[0], best_cnt


def build_panel():
    d = pd.read_parquet(EXTRACT)
    rows_extract = int(len(d))
    events = d["event_id"].astype(str).nunique()
    books_all = d["bookmaker"].astype(str).unique()
    d["imp"] = imp(d["price"])
    d = d[np.isfinite(d["imp"]) & (d["imp"] > 0) & (d["imp"] < 1)].copy()
    is_over = d["outcome"].astype(str) == "Over"
    is_under = d["outcome"].astype(str) == "Under"
    mask = (is_over | is_under).to_numpy()
    d = d[mask].copy()
    d["side"] = np.where(is_over.to_numpy()[mask] & ~is_under.to_numpy()[mask], "Over", "Under")
    piv = d.pivot_table(
        index=["event_id", "bookmaker", "snapshot_ts", "home_team", "away_team", "commence_time"],
        columns="side", values=["imp", "point"], aggfunc="mean")
    piv.columns = [f"{a}_{b}" for a, b in piv.columns]
    piv = piv.reset_index()
    piv = piv.dropna(subset=["imp_Over", "imp_Under", "point_Over", "point_Under"])
    piv = piv[(piv["point_Over"] - piv["point_Under"]).abs() <= 1e-4].copy()
    piv["p_over"] = piv["imp_Over"] / (piv["imp_Over"] + piv["imp_Under"])
    piv["overround"] = piv["imp_Over"] + piv["imp_Under"] - 1.0
    bk = piv[np.isfinite(piv["p_over"]) & (piv["p_over"] > 0) & (piv["p_over"] < 1)].copy()
    bk["line_total"] = piv["point_Over"].astype(float)

    ev_rows = []
    for (eid, ts), g in bk.groupby(["event_id", "snapshot_ts"], sort=False):
        ln, cnt = modal_line(g["line_total"])
        if cnt < 3:
            continue
        on = g[g["line_total"].round(4) == round(ln, 4)]
        nbooks_total = int(g["bookmaker"].nunique())
        line_disp = float(g["line_total"].std(ddof=1)) if len(g) >= 2 else np.nan
        pin = g[g["bookmaker"].astype(str).str.lower() == "pinnacle"]
        pin_line = float(pin["line_total"].iloc[0]) if len(pin) else np.nan
        pin_p = float(pin["p_over"].mean()) if len(pin) else np.nan
        ev_rows.append({
            "event_id": str(eid), "snapshot_ts": ts,
            "home_team": g["home_team"].iloc[0], "away_team": g["away_team"].iloc[0],
            "commence_time": g["commence_time"].iloc[0],
            "line_close": ln, "nbooks_modal": int(cnt), "nbooks_total": nbooks_total,
            "p_cons": float(on["p_over"].median()),
            "disp": float(on["p_over"].std(ddof=1)) if len(on) >= 2 else np.nan,
            "line_disp": line_disp,
            "overround": float(on["overround"].mean()),
            "pin_line": pin_line, "pin_p": pin_p,
            "pin_on_modal": bool(len(pin) and abs(pin_line - ln) <= 1e-4),
        })
    qual = pd.DataFrame(ev_rows).sort_values(["event_id", "snapshot_ts"]).reset_index(drop=True)
    n_qual = qual.groupby("event_id").size().rename("n_snapshots_qual").reset_index()
    n_books_all = bk.groupby("event_id")["bookmaker"].nunique().rename("n_books_all").reset_index()
    close = qual.groupby("event_id").tail(1).copy()
    open_ = qual.groupby("event_id").head(1).copy()
    ev = close.rename(columns={
        "snapshot_ts": "close_snapshot_ts", "line_close": "line_total_close",
        "p_cons": "p_close", "disp": "disp_close", "line_disp": "line_disp_close",
        "nbooks_modal": "nbooks_modal_close", "nbooks_total": "nbooks_close",
        "overround": "overround_close",
        "pin_line": "pin_line_close", "pin_p": "p_pin_close",
        "pin_on_modal": "pin_on_modal_close"}).copy()
    op = open_[["event_id", "snapshot_ts", "line_close", "p_cons", "nbooks_modal"]].rename(columns={
        "snapshot_ts": "open_snapshot_ts", "line_close": "line_total_open",
        "p_cons": "p_open", "nbooks_modal": "nbooks_modal_open"}).copy()
    ev = ev.merge(op, on="event_id", how="left")
    ev = ev.merge(n_qual, on="event_id", how="left").merge(n_books_all, on="event_id", how="left")
    ev["has_two_snapshots"] = ev["open_snapshot_ts"] < ev["close_snapshot_ts"]
    ev["quote_age_h"] = (ev["commence_time"] - ev["close_snapshot_ts"]).dt.total_seconds() / 3600.0
    ev["line_move"] = ev["line_total_close"] - ev["line_total_open"]
    ev["move"] = logit(ev["p_close"]) - logit(ev["p_open"])
    ev["sharp_gap"] = logit(ev["p_close"]) - logit(ev["p_pin_close"])
    ev["pt_date"] = ev["commence_time"].dt.tz_convert("America/Los_Angeles").dt.strftime("%Y-%m-%d")
    ev["utc_date"] = ev["commence_time"].dt.strftime("%Y-%m-%d")
    pt = pd.to_datetime(ev["pt_date"])
    ev["season"] = np.where(pt.dt.month >= 8, pt.dt.year, pt.dt.year - 1).astype(int)
    ev["hk"] = ev["home_team"].map(NFL_TM)
    ev["ak"] = ev["away_team"].map(NFL_TM)
    ev["line_is_whole_close"] = (np.abs(ev["line_total_close"] - np.round(ev["line_total_close"])) < 1e-6).astype(int)
    meta = {
        "extract_rows": rows_extract,
        "extract_events": int(events),
        "read_books": sorted([str(x) for x in books_all]),
        "book_pair_rows": int(len(bk)),
        "qualifying_snapshots": int(len(qual)),
        "events_with_ge3book_modal_close": int(len(ev)),
        "events_two_qual_snapshots": int(ev["has_two_snapshots"].sum()),
        "events_with_line_disp_close": int(ev["line_disp_close"].notna().sum()),
        "events_with_pinnacle_close": int(ev["pin_line_close"].notna().sum()),
        "events_pinnacle_on_modal_close": int(ev["pin_on_modal_close"].fillna(False).sum()),
        "pt_date_range": [str(ev["pt_date"].min()), str(ev["pt_date"].max())],
        "months_pt": {str(k): int(v) for k, v in ev["pt_date"].str[:7].value_counts().sort_index().items()},
        "seasons": {str(k): int(v) for k, v in ev["season"].value_counts().sort_index().items()},
        "n_books": int(bk["bookmaker"].nunique()),
        "nbooks_close": desc(ev["nbooks_close"]),
        "nbooks_modal_close": desc(ev["nbooks_modal_close"]),
        "n_snapshots_qual": desc(ev["n_snapshots_qual"]),
        "quote_age_h": desc(ev["quote_age_h"]),
        "line_total_close": desc(ev["line_total_close"]),
        "line_is_whole_close": desc(ev["line_is_whole_close"]),
        "p_close": desc(ev["p_close"]),
        "p_open": desc(ev["p_open"]),
        "disp_close": desc(ev["disp_close"]),
        "overround_close": desc(ev["overround_close"]),
        "line_disp_close": desc(ev["line_disp_close"]),
        "line_move": desc(ev["line_move"]),
        "move_abs": desc(ev["move"].abs()),
        "sharp_gap": desc(ev["sharp_gap"]),
        "hk_unmapped": int(ev["hk"].isna().sum()),
        "ak_unmapped": int(ev["ak"].isna().sum()),
        "unmapped_team_names": sorted(
            set(ev.loc[ev["hk"].isna(), "home_team"].astype(str))
            | set(ev.loc[ev["ak"].isna(), "away_team"].astype(str)))[:30],
    }
    ff = {}
    for a, b in [("line_total_close", "p_close"), ("overround_close", "p_close"),
                 ("disp_close", "p_close"), ("line_disp_close", "p_close"),
                 ("line_total_close", "overround_close")]:
        sub = ev[[a, b]].dropna()
        ff[f"{a}~{b}"] = float(sub[a].corr(sub[b])) if len(sub) > 2 else None
    meta["factor_factor_corr"] = ff
    return ev, meta


def match_coverage(ev):
    """Outcome-free team/date match coverage against nfl_games.csv.
    Reads ONLY identity/date columns; NO scores."""
    if not NFL_GAMES.exists():
        return {"available": False}
    nf = pd.read_csv(NFL_GAMES, usecols=["game_id", "season", "gameday", "home_team", "away_team"])
    nf = nf[nf["season"].isin([2024, 2025, 2026])].copy()
    nf["match_date"] = nf["gameday"].astype(str).str[:10]
    by_pair = defaultdict(list)
    for r in nf.itertuples(index=False):
        by_pair[(str(r.home_team), str(r.away_team))].append(
            (str(r.match_date), str(r.game_id), int(r.season)))
    matched = unmatched = ambiguous = unmapped = 0
    per_season = defaultdict(lambda: {"matched": 0, "unmatched": 0, "ambiguous": 0, "unmapped": 0})
    unmatched_sample = []
    for r in ev.itertuples(index=False):
        sk = str(int(r.season))
        if not isinstance(r.hk, str) or not isinstance(r.ak, str):
            unmapped += 1
            per_season[sk]["unmapped"] += 1
            continue
        cands = []
        d0 = date.fromisoformat(r.pt_date)
        du = date.fromisoformat(r.utc_date)
        for gd, gid, mseason in by_pair.get((r.hk, r.ak), []):
            dg = date.fromisoformat(gd)
            dpt = abs((dg - d0).days)
            dut = abs((dg - du).days)
            if min(dpt, dut) <= 1:
                cands.append((min(dpt, dut), dpt, dut, gd, gid))
        if not cands:
            unmatched += 1
            per_season[sk]["unmatched"] += 1
            if len(unmatched_sample) < 20:
                unmatched_sample.append({"event_id": str(r.event_id), "pt_date": str(r.pt_date),
                                         "home": str(r.hk), "away": str(r.ak),
                                         "home_name": str(r.home_team), "away_name": str(r.away_team)})
            continue
        cands.sort()
        best = cands[0]
        ties = [c for c in cands if c[:4] == best[:4] and c[4] != best[4]]
        if ties:
            ambiguous += 1
            per_season[sk]["ambiguous"] += 1
            continue
        matched += 1
        per_season[sk]["matched"] += 1
    return {
        "nfl_games_rows_2024_2026": int(len(nf)),
        "events_in_panel": int(len(ev)),
        "matched": int(matched), "unmatched": int(unmatched),
        "ambiguous": int(ambiguous), "unmapped_team_events": int(unmapped),
        "by_season": {k: v for k, v in sorted(per_season.items())},
        "unmatched_sample": unmatched_sample,
    }


def main():
    ev, meta = build_panel()
    meta["match_coverage_outcome_free"] = match_coverage(ev)
    meta["sample_id"] = "oa_hist_nfl_gamesnap_totals_rest_div_wf_2024_2027"
    meta["note"] = "outcome-free preflight; no scores, no y, no fit"
    keep_cols = ["event_id", "home_team", "away_team", "hk", "ak", "pt_date", "utc_date",
                 "commence_time", "close_snapshot_ts", "open_snapshot_ts", "season",
                 "has_two_snapshots", "n_snapshots_qual", "n_books_all", "quote_age_h",
                 "line_total_close", "line_total_open", "line_move", "line_is_whole_close",
                 "p_close", "p_open", "disp_close", "overround_close",
                 "line_disp_close", "nbooks_modal_close", "nbooks_close",
                 "pin_line_close", "p_pin_close", "pin_on_modal_close", "sharp_gap"]
    ev[keep_cols].to_parquet(OUT / "panel_612.parquet", index=False)
    (OUT / "preflight_612.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps(meta, indent=2)[:8000], flush=True)


if __name__ == "__main__":
    main()
