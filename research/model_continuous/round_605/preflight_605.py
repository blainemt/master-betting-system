#!/usr/bin/env python3
"""Round 605 outcome-free preflight.

Reads the fresh never-scored NBA `game_snapshots` `spreads` tape
(`AGENT37_INPUT_DIR/sport=nba/*.parquet`) and ONLY the identity/date columns
of `nba_outcomes_599.parquet` (`gid, date, home, away`) for match-coverage
metadata. Computes NO scores, NO y, NO outcome join scores, NO Brier/LL/ROI.

Writes `preflight_605.json` and the outcome-free event-level panel
`panel_605.parquet` (identity, dates, close/open consensus fields, factors;
NO outcome column) to AGENT37_OUTPUT_DIR.
"""
from __future__ import annotations

import glob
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
SRC = IN / "sport=nba"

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
    cols = ["snapshot_ts", "commence_time", "event_id", "home_team", "away_team",
            "bookmaker", "market", "outcome", "point", "price"]
    files = sorted(glob.glob(str(SRC / "*.parquet")))
    if not files:
        raise SystemExit(f"no parquet files under {SRC}")
    parts = []
    rows_total = 0
    rows_sp_raw = 0
    rows_sp_pregame = 0
    books = set()
    events_raw = set()
    for f in files:
        d = pd.read_parquet(f, columns=cols)
        rows_total += int(len(d))
        if len(d) == 0:
            continue
        d = d[d["market"].astype(str) == "spreads"].copy()
        if len(d) == 0:
            continue
        rows_sp_raw += int(len(d))
        st = pd.to_datetime(d["snapshot_ts"], utc=True, errors="coerce")
        ct = pd.to_datetime(d["commence_time"], utc=True, errors="coerce")
        keep = st.notna() & ct.notna() & (st < ct)
        d = d[keep].copy()
        if len(d) == 0:
            continue
        d["snapshot_ts"] = st[keep].astype("datetime64[ns, UTC]")
        d["commence_time"] = ct[keep].astype("datetime64[ns, UTC]")
        d["price"] = pd.to_numeric(d["price"], errors="coerce").astype("float32")
        d["point"] = pd.to_numeric(d["point"], errors="coerce").astype("float32")
        d = d[np.isfinite(d["price"]) & (d["price"] != 0) & np.isfinite(d["point"])]
        if len(d) == 0:
            continue
        rows_sp_pregame += int(len(d))
        events_raw |= set(d["event_id"].astype(str).unique())
        books |= set(d["bookmaker"].astype(str).unique())
        parts.append(d)
    d = pd.concat(parts, ignore_index=True)
    del parts
    d["imp"] = imp(d["price"])
    d = d[np.isfinite(d["imp"]) & (d["imp"] > 0) & (d["imp"] < 1)].copy()
    is_home = d["outcome"].astype(str) == d["home_team"].astype(str)
    is_away = d["outcome"].astype(str) == d["away_team"].astype(str)
    mask = (is_home | is_away).to_numpy()
    d = d[mask].copy()
    d["side"] = np.where(is_home.to_numpy()[mask] & ~is_away.to_numpy()[mask], "Home", "Away")
    piv = d.pivot_table(
        index=["event_id", "bookmaker", "snapshot_ts", "home_team", "away_team", "commence_time"],
        columns="side", values=["imp", "point"], aggfunc="mean")
    piv.columns = [f"{a}_{b}" for a, b in piv.columns]
    piv = piv.reset_index()
    piv = piv.dropna(subset=["imp_Home", "imp_Away", "point_Home", "point_Away"])
    # require opposite two-sided points
    piv = piv[(piv["point_Home"] + piv["point_Away"]).abs() <= 1e-4].copy()
    piv["p_home"] = piv["imp_Home"] / (piv["imp_Home"] + piv["imp_Away"])
    bk = piv[np.isfinite(piv["p_home"]) & (piv["p_home"] > 0) & (piv["p_home"] < 1)].copy()
    bk["line_home"] = piv["point_Home"].astype(float)

    # per (event, snapshot): modal line over books; consensus on modal line
    ev_rows = []
    for (eid, ts), g in bk.groupby(["event_id", "snapshot_ts"], sort=False):
        ln, cnt = modal_line(g["line_home"])
        on = g[g["line_home"].round(4) == round(ln, 4)]
        nbooks_total = int(g["bookmaker"].nunique())
        line_disp = float(g["line_home"].std(ddof=1)) if len(g) >= 2 else np.nan
        pin = g[g["bookmaker"].astype(str).str.lower() == "pinnacle"]
        pin_line = float(pin["line_home"].iloc[0]) if len(pin) else np.nan
        pin_p = float(pin["p_home"].mean()) if len(pin) else np.nan
        if cnt < 3:
            continue  # not a qualifying snapshot
        ev_rows.append({
            "event_id": str(eid), "snapshot_ts": ts,
            "home_team": g["home_team"].iloc[0], "away_team": g["away_team"].iloc[0],
            "commence_time": g["commence_time"].iloc[0],
            "line_close": ln, "nbooks_modal": int(cnt), "nbooks_total": nbooks_total,
            "p_cons": float(on["p_home"].median()),
            "disp": float(on["p_home"].std(ddof=1)) if len(on) >= 2 else np.nan,
            "line_disp": line_disp,
            "pin_line": pin_line, "pin_p": pin_p,
            "pin_on_modal": bool(len(pin) and abs(pin_line - ln) <= 1e-4),
        })
    qual = pd.DataFrame(ev_rows).sort_values(["event_id", "snapshot_ts"]).reset_index(drop=True)
    n_qual = qual.groupby("event_id").size().rename("n_snapshots_qual").reset_index()
    n_books_all = bk.groupby("event_id")["bookmaker"].nunique().rename("n_books_all").reset_index()
    close = qual.groupby("event_id").tail(1).copy()
    open_ = qual.groupby("event_id").head(1).copy()
    ev = close.rename(columns={
        "snapshot_ts": "close_snapshot_ts", "line_close": "line_home_close",
        "p_cons": "p_close", "disp": "disp_close", "line_disp": "line_disp_close",
        "nbooks_modal": "nbooks_modal_close", "nbooks_total": "nbooks_close",
        "pin_line": "pin_line_close", "pin_p": "p_pin_close",
        "pin_on_modal": "pin_on_modal_close"}).copy()
    op = open_[["event_id", "snapshot_ts", "line_close", "p_cons", "nbooks_modal"]].rename(columns={
        "snapshot_ts": "open_snapshot_ts", "line_close": "line_home_open",
        "p_cons": "p_open", "nbooks_modal": "nbooks_modal_open"}).copy()
    ev = ev.merge(op, on="event_id", how="left")
    ev = ev.merge(n_qual, on="event_id", how="left").merge(n_books_all, on="event_id", how="left")
    ev["has_two_snapshots"] = ev["open_snapshot_ts"] < ev["close_snapshot_ts"]
    ev["quote_age_h"] = (ev["commence_time"] - ev["close_snapshot_ts"]).dt.total_seconds() / 3600.0
    ev["line_move"] = ev["line_home_close"] - ev["line_home_open"]
    ev["pt_date"] = ev["commence_time"].dt.tz_convert("America/Los_Angeles").dt.strftime("%Y-%m-%d")
    ev["utc_date"] = ev["commence_time"].dt.strftime("%Y-%m-%d")
    pt = pd.to_datetime(ev["pt_date"])
    ev["season"] = np.where(pt.dt.month >= 8, pt.dt.year, pt.dt.year - 1).astype(int)
    ev["hk"] = ev["home_team"].map(NBA_TM)
    ev["ak"] = ev["away_team"].map(NBA_TM)
    # NEW pre-registered factors (NBA spread market)
    ev["abs_line_close"] = ev["line_home_close"].abs()
    ev["line_is_whole_close"] = (np.abs(ev["line_home_close"] - np.round(ev["line_home_close"])) < 1e-6).astype(int)
    ev["line_disp_close"] = ev["line_disp_close"].astype(float)
    ev["line_gap_pin_close"] = ev["line_home_close"] - ev["pin_line_close"]
    meta = {
        "files": len(files),
        "rows_total": int(rows_total),
        "rows_spreads_raw": int(rows_sp_raw),
        "rows_spreads_pregame": int(rows_sp_pregame),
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
        "books": sorted(bk["bookmaker"].astype(str).unique().tolist()),
        "nbooks_close": desc(ev["nbooks_close"]),
        "nbooks_modal_close": desc(ev["nbooks_modal_close"]),
        "n_snapshots_qual": desc(ev["n_snapshots_qual"]),
        "quote_age_h": desc(ev["quote_age_h"]),
        "line_home_close": desc(ev["line_home_close"]),
        "abs_line_close": desc(ev["abs_line_close"]),
        "line_is_whole_close": desc(ev["line_is_whole_close"]),
        "p_close": desc(ev["p_close"]),
        "disp_close": desc(ev["disp_close"]),
        "line_disp_close": desc(ev["line_disp_close"]),
        "line_disp_nonmissing": int(ev["line_disp_close"].notna().sum()),
        "line_gap_pin_close": desc(ev["line_gap_pin_close"]),
        "line_gap_pin_nonmissing": int(ev["line_gap_pin_close"].notna().sum()),
        "line_move": desc(ev["line_move"]),
        "hk_unmapped": int(ev["hk"].isna().sum()),
        "ak_unmapped": int(ev["ak"].isna().sum()),
        "unmapped_team_names": sorted(
            set(ev.loc[ev["hk"].isna(), "home_team"].astype(str))
            | set(ev.loc[ev["ak"].isna(), "away_team"].astype(str)))[:30],
    }
    ff = {}
    for a, b in [("abs_line_close", "line_disp_close"), ("abs_line_close", "line_is_whole_close"),
                 ("line_disp_close", "line_is_whole_close"), ("abs_line_close", "p_close"),
                 ("line_disp_close", "p_close"), ("line_is_whole_close", "p_close"),
                 ("line_gap_pin_close", "line_disp_close")]:
        sub = ev[[a, b]].dropna()
        ff[f"{a}~{b}"] = float(sub[a].corr(sub[b])) if len(sub) > 2 else None
    meta["factor_factor_corr"] = ff
    return ev, meta


def match_coverage(ev):
    """Outcome-free team/date match coverage against nba_outcomes_599.parquet.
    Reads ONLY identity/date columns (gid, date, home, away); NO scores."""
    p = IN / "nba_outcomes_599.parquet"
    g = pd.read_parquet(p, columns=["gid", "date", "home", "away"])
    g["gd"] = g["date"].astype(str).str[:10]
    by_pair = defaultdict(list)
    for r in g.itertuples(index=False):
        by_pair[(str(r.home), str(r.away))].append((str(r.gid), r.gd))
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
    meta["sample_id"] = "oa_hist_nba_gamesnap_spreads_wf_2024_2026"
    meta["note"] = "outcome-free preflight; no scores, no y, no fit"
    keep_cols = ["event_id", "home_team", "away_team", "hk", "ak", "pt_date", "utc_date",
                 "commence_time", "close_snapshot_ts", "open_snapshot_ts", "season",
                 "has_two_snapshots", "n_snapshots_qual", "n_books_all", "quote_age_h",
                 "line_home_close", "line_home_open", "line_move", "abs_line_close",
                 "line_is_whole_close", "p_close", "p_open", "disp_close",
                 "line_disp_close", "nbooks_modal_close", "nbooks_close",
                 "pin_line_close", "p_pin_close", "pin_on_modal_close",
                 "line_gap_pin_close"]
    ev[keep_cols].to_parquet(OUT / "panel_605.parquet", index=False)
    (OUT / "preflight_605.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps({k: v for k, v in meta.items() if k not in ("books",)}, indent=2)[:8000], flush=True)


if __name__ == "__main__":
    main()
