#!/usr/bin/env python3
"""Round 599 outcome-free preflight #2 (enriched identity-only outcome map).

Reads only the fresh never-scored NBA `game_snapshots` h2h extract
`AGENT37_INPUT_DIR/nba_h2h_extract.parquet` plus outcome-free identity/date
columns from `nba_games.parquet` (gid, date, home, away; NO scores) for
match-coverage metadata only. Computes NO outcomes, NO outcome join scores, NO
Brier/LL/ROI.

Builds the event-level closing-moneyline consensus panel fields and an
outcome-free coverage/match report. Writes only `preflight_599.json` to
AGENT37_OUTPUT_DIR.

New factor family (consensus-path dynamics, within-event open->close):
  move_signed = logit(p_close) - logit(p_open)
  nbooks_delta = nbooks_close - nbooks_open
  disp_change = disp_close - disp_open
defined only when the event has >= 2 qualifying (>=3-book) pregame snapshots.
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
EXTRACT = IN / "nba_h2h_extract.parquet"

EPS = 1e-6

NBA_TM = {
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


def build_panel():
    d = pd.read_parquet(EXTRACT)
    rows_extract = int(len(d))
    rows_total_meta = int(json.load(open(IN / "extract_599_meta.json"))["rows_total"]) \
        if (IN / "extract_599_meta.json").exists() else None
    d = d[d["market"].astype(str) == "h2h"].copy()
    d["snapshot_ts"] = pd.to_datetime(d["snapshot_ts"], utc=True, errors="coerce")
    d["commence_time"] = pd.to_datetime(d["commence_time"], utc=True, errors="coerce")
    d = d[d["snapshot_ts"].notna() & d["commence_time"].notna()]
    d = d[d["snapshot_ts"] < d["commence_time"]]
    d["imp"] = imp(d["price"])
    d = d[np.isfinite(d["imp"]) & (d["imp"] > 0) & (d["imp"] < 1)]
    is_home = d["outcome"].astype(str) == d["home_team"].astype(str)
    is_away = d["outcome"].astype(str) == d["away_team"].astype(str)
    mask = (is_home | is_away).to_numpy()
    d = d[mask].copy()
    d["side"] = np.where(is_home.to_numpy()[mask] & ~is_away.to_numpy()[mask], "Home", "Away")
    piv = d.pivot_table(
        index=["event_id", "bookmaker", "snapshot_ts", "home_team", "away_team", "commence_time"],
        columns="side", values="imp", aggfunc="mean").reset_index()
    piv = piv.dropna(subset=["Home", "Away"])
    piv["p_home"] = piv["Home"] / (piv["Home"] + piv["Away"])
    bk = piv[np.isfinite(piv["p_home"]) & (piv["p_home"] > 0) & (piv["p_home"] < 1)].copy()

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

    qual = agg[agg["nbooks"] >= 3].sort_values(["event_id", "snapshot_ts"]).copy()
    n_qual = qual.groupby("event_id").size().rename("n_snapshots_qual").reset_index()
    n_snap_raw = bk.groupby("event_id")["snapshot_ts"].nunique().rename("n_snapshots_all_pre").reset_index()
    n_books_all = bk.groupby("event_id")["bookmaker"].nunique().rename("n_books_all").reset_index()
    rng = qual.groupby("event_id")["p_med"].agg(["max", "min", "count"]).reset_index()
    rng["p_range"] = np.where(rng["count"] >= 2, rng["max"] - rng["min"], np.nan)
    rng = rng[["event_id", "p_range"]]

    close = qual.groupby("event_id").tail(1).copy()
    open_ = qual.groupby("event_id").head(1).copy()
    ev = close.rename(columns={
        "snapshot_ts": "close_snapshot_ts", "p_med": "p_close", "disp": "disp_close",
        "nbooks": "nbooks_close", "p_pin": "p_pin_close"}).copy()
    op = open_[["event_id", "snapshot_ts", "p_med", "nbooks", "disp", "p_pin"]].rename(columns={
        "snapshot_ts": "open_snapshot_ts", "p_med": "p_open", "nbooks": "nbooks_open",
        "disp": "disp_open", "p_pin": "p_pin_open"}).copy()
    ev = ev.merge(op, on="event_id", how="left")
    ev = ev.merge(n_qual, on="event_id", how="left").merge(n_snap_raw, on="event_id", how="left").merge(
        n_books_all, on="event_id", how="left").merge(rng, on="event_id", how="left")
    ev["has_two_snapshots"] = ev["open_snapshot_ts"] < ev["close_snapshot_ts"]
    ev["quote_age_h"] = (ev["commence_time"] - ev["close_snapshot_ts"]).dt.total_seconds() / 3600.0
    ev["move"] = logit(ev["p_close"]) - logit(ev["p_open"])
    ev["move_abs"] = ev["move"].abs()
    ev["sharp_gap"] = logit(ev["p_close"]) - logit(ev["p_pin_close"])
    # NEW consensus-path factors (only when >=2 qualifying snapshots)
    two = ev["has_two_snapshots"]
    ev["move_signed"] = np.where(two, ev["move"], np.nan)
    ev["nbooks_delta"] = np.where(two, ev["nbooks_close"] - ev["nbooks_open"], np.nan)
    ev["disp_change"] = np.where(two, ev["disp_close"] - ev["disp_open"], np.nan)
    ev["pt_date"] = ev["commence_time"].dt.tz_convert("America/Los_Angeles").dt.strftime("%Y-%m-%d")
    ev["utc_date"] = ev["commence_time"].dt.strftime("%Y-%m-%d")
    pt = pd.to_datetime(ev["pt_date"])
    ev["season"] = np.where(pt.dt.month >= 8, pt.dt.year, pt.dt.year - 1).astype(int)
    ev["hk"] = ev["home_team"].map(NBA_TM)
    ev["ak"] = ev["away_team"].map(NBA_TM)

    meta = {
        "extract_rows": rows_extract,
        "rows_total_meta": rows_total_meta,
        "book_snapshot_rows": int(len(bk)),
        "events_close_ge3books": int(len(ev)),
        "events_two_qual_snapshots": int(ev["has_two_snapshots"].sum()),
        "events_p_range_nonmissing": int(ev["p_range"].notna().sum()),
        "months_pt": {str(k): int(v) for k, v in ev["pt_date"].str[:7].value_counts().sort_index().items()},
        "seasons": {str(k): int(v) for k, v in ev["season"].value_counts().sort_index().items()},
        "date_range_pt": [str(ev["pt_date"].min()), str(ev["pt_date"].max())],
        "nbooks_close": desc(ev["nbooks_close"]),
        "n_books_all": desc(ev["n_books_all"]),
        "n_snapshots_qual": desc(ev["n_snapshots_qual"]),
        "quote_age_h": desc(ev["quote_age_h"]),
        "p_close": desc(ev["p_close"]),
        "p_open": desc(ev["p_open"]),
        "p_range": desc(ev["p_range"]),
        "disp_close": desc(ev["disp_close"]),
        "disp_open": desc(ev["disp_open"]),
        "sharp_gap": desc(ev["sharp_gap"]),
        "sharp_gap_nonmissing": int(ev["sharp_gap"].notna().sum()),
        "pin_close_nonmissing": int(ev["p_pin_close"].notna().sum()),
        "move_abs": desc(ev["move_abs"]),
        "move_signed": desc(ev["move_signed"]),
        "nbooks_delta": desc(ev["nbooks_delta"]),
        "disp_change": desc(ev["disp_change"]),
        "hk_unmapped": int(ev["hk"].isna().sum()),
        "ak_unmapped": int(ev["ak"].isna().sum()),
        "unmapped_team_names": sorted(set(ev.loc[ev["hk"].isna(), "home_team"].astype(str))
                                      | set(ev.loc[ev["ak"].isna(), "away_team"].astype(str)))[:30],
        "books": sorted(bk["bookmaker"].astype(str).unique().tolist()),
        "n_books": int(bk["bookmaker"].nunique()),
    }
    ff = {}
    for a, b in [("move_signed", "nbooks_delta"), ("move_signed", "disp_change"),
                 ("nbooks_delta", "disp_change"), ("move_signed", "p_close"),
                 ("nbooks_delta", "p_close"), ("disp_change", "p_close"),
                 ("disp_change", "nbooks_delta")]:
        sub = ev[[a, b]].dropna()
        ff[f"{a}~{b}"] = float(sub[a].corr(sub[b])) if len(sub) > 2 else None
    meta["factor_factor_corr"] = ff
    return ev, meta


def match_coverage(ev):
    """Outcome-free team/date match coverage against the enriched identity map
    `nba_outcomes_identity_599.csv` (gid,date,home,away,src). NO scores."""
    p = IN / "nba_outcomes_identity_599.csv"
    if not p.exists():
        return {"available": False}
    g = pd.read_csv(p, dtype=str)
    g = g[["gid", "date", "home", "away"]].copy()
    g["gd"] = g["date"].astype(str).str[:10]
    by_pair = defaultdict(list)
    for r in g.itertuples(index=False):
        by_pair[(str(r.home), str(r.away))].append((str(r.gid), r.gd))
    matched = 0
    unmatched = 0
    ambiguous = 0
    unmapped = 0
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
        for gid, gd in by_pair.get((r.hk, r.ak), []):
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
        "games_rows": int(len(g)),
        "events_in_panel": int(len(ev)),
        "matched": int(matched), "unmatched": int(unmatched),
        "ambiguous": int(ambiguous), "unmapped_team_events": int(unmapped),
        "by_season": {k: v for k, v in sorted(per_season.items())},
        "unmatched_sample": unmatched_sample,
    }


def main():
    ev, meta = build_panel()
    meta["match_coverage_outcome_free"] = match_coverage(ev)
    meta["sample_id"] = "oa_hist_nba_gamesnap_path_wf_2024_2026"
    (OUT / "preflight2_599.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps({k: v for k, v in meta.items() if k not in ("books",)}, indent=2)[:8000], flush=True)


if __name__ == "__main__":
    main()
