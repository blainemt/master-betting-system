#!/usr/bin/env python3
"""Round 613 outcome-free preflight.

Reads the fresh never-scored NHL `game_snapshots` `spreads` + `h2h` compact
extract (`AGENT37_INPUT_DIR/nhl_sph_extract.parquet`) and ONLY the
identity/date columns of `nhl_games.parquet` (`gid, date, home, away`) for
match-coverage metadata. Computes NO scores, NO y, NO outcome join scores,
NO Brier/LL/ROI.

Writes `preflight_613.json` and the outcome-free event-level panel
`panel_613.parquet` (identity, dates, spread close/open consensus fields and
h2h moneyline close/open consensus fields; NO outcome column) to
AGENT37_OUTPUT_DIR.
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
EXTRACT = IN / "nhl_sph_extract.parquet"

EPS = 1e-6

NHL_TM = {
    "Anaheim Ducks": "ANA", "Boston Bruins": "BOS", "Buffalo Sabres": "BUF",
    "Calgary Flames": "CGY", "Carolina Hurricanes": "CAR", "Chicago Blackhawks": "CHI",
    "Colorado Avalanche": "COL", "Columbus Blue Jackets": "CBJ", "Dallas Stars": "DAL",
    "Detroit Red Wings": "DET", "Edmonton Oilers": "EDM", "Florida Panthers": "FLA",
    "Los Angeles Kings": "LAK", "Minnesota Wild": "MIN", "Montréal Canadiens": "MTL",
    "Montreal Canadiens": "MTL", "Nashville Predators": "NSH", "New Jersey Devils": "NJD",
    "New York Islanders": "NYI", "New York Rangers": "NYR", "Ottawa Senators": "OTT",
    "Philadelphia Flyers": "PHI", "Pittsburgh Penguins": "PIT", "San Jose Sharks": "SJS",
    "Seattle Kraken": "SEA", "St Louis Blues": "STL", "St. Louis Blues": "STL",
    "Tampa Bay Lightning": "TBL", "Toronto Maple Leafs": "TOR", "Utah Mammoth": "UTA",
    "Utah Hockey Club": "UTA", "Vancouver Canucks": "VAN", "Vegas Golden Knights": "VGK",
    "Washington Capitals": "WSH", "Winnipeg Jets": "WPG",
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
    events_all = d["event_id"].astype(str).nunique()
    books_all = d["bookmaker"].astype(str).unique()

    # ---------------- spreads ----------------
    sp = d[d["market"].astype(str) == "spreads"].copy()
    rows_sp = int(len(sp))
    sp_ev = sp["event_id"].astype(str).nunique()
    sp["imp"] = imp(sp["price"])
    sp = sp[np.isfinite(sp["imp"]) & (sp["imp"] > 0) & (sp["imp"] < 1)].copy()
    is_home = sp["outcome"].astype(str) == sp["home_team"].astype(str)
    is_away = sp["outcome"].astype(str) == sp["away_team"].astype(str)
    mask = (is_home | is_away).to_numpy()
    sp = sp[mask].copy()
    sp["side"] = np.where(is_home.to_numpy()[mask], "Home", "Away")
    keys = ["event_id", "bookmaker", "snapshot_ts", "home_team", "away_team", "commence_time"]
    h = sp[sp["side"] == "Home"][keys + ["imp", "point"]].groupby(
        keys + ["point"], as_index=False).agg(imp_h=("imp", "mean"))
    a = sp[sp["side"] == "Away"][keys + ["imp", "point"]].groupby(
        keys + ["point"], as_index=False).agg(imp_a=("imp", "mean"))
    m = h.merge(a, on=keys, suffixes=("_h", "_a"))
    m = m[(m["point_h"] + m["point_a"]).abs() <= 1e-4].copy()
    m["line_home"] = m["point_h"].astype(float)
    m["p_home_cover"] = m["imp_h"] / (m["imp_h"] + m["imp_a"])
    m["overround"] = m["imp_h"] + m["imp_a"] - 1.0
    bk = m[np.isfinite(m["p_home_cover"]) & (m["p_home_cover"] > 0) & (m["p_home_cover"] < 1)].copy()
    bk["line_r"] = bk["line_home"].round(4)

    # modal home handicap per (event, snapshot): most distinct books; tie -> nearest median; tie -> smaller
    cnt = bk.groupby(["event_id", "snapshot_ts", "line_r"])["bookmaker"].nunique().rename("line_cnt").reset_index()
    med = bk.groupby(["event_id", "snapshot_ts"])["line_r"].median().rename("line_med").reset_index()
    cand = cnt.merge(med, on=["event_id", "snapshot_ts"], how="left")
    cand["line_med"] = cand["line_med"].round(4)
    cand["_dist"] = (cand["line_r"] - cand["line_med"]).abs()
    cand = cand.sort_values(
        ["event_id", "snapshot_ts", "line_cnt", "_dist", "line_r"],
        ascending=[True, True, False, True, True], kind="mergesort")
    modal = cand.groupby(["event_id", "snapshot_ts"], sort=False).head(1).copy()
    modal = modal[modal["line_cnt"] >= 3].copy()
    on = bk.merge(modal[["event_id", "snapshot_ts", "line_r", "line_cnt"]],
                  on=["event_id", "snapshot_ts", "line_r"], how="inner")
    # snapshot-level aggregates (all quotes / modal-line quotes)
    snap_all = bk.groupby(["event_id", "snapshot_ts"]).agg(
        nbooks_total=("bookmaker", "nunique"),
        line_disp=("line_home", lambda v: v.std(ddof=1) if len(v) >= 2 else np.nan),
        home_team=("home_team", "first"), away_team=("away_team", "first"),
        commence_time=("commence_time", "first"),
    ).reset_index()
    agg = on.groupby(["event_id", "snapshot_ts"], as_index=False).agg(
        p_cons=("p_home_cover", "median"),
        disp=("p_home_cover", lambda v: v.std(ddof=1) if len(v) >= 2 else np.nan),
        nbooks_modal=("bookmaker", "nunique"),
        line_home=("line_home", "first"),
        overround=("overround", "mean"),
    )
    pin = bk[bk["bookmaker"].astype(str).str.lower() == "pinnacle"].groupby(
        ["event_id", "snapshot_ts"]).agg(
            pin_line=("line_home", "first"), pin_p=("p_home_cover", "mean")).reset_index()
    qual = modal[["event_id", "snapshot_ts", "line_cnt", "line_r"]].merge(
        agg, on=["event_id", "snapshot_ts"], how="inner")
    qual = qual.merge(snap_all, on=["event_id", "snapshot_ts"], how="left")
    qual = qual.merge(pin, on=["event_id", "snapshot_ts"], how="left")
    qual["pin_on_modal"] = np.isfinite(qual["pin_line"]) & (
        (qual["pin_line"] - qual["line_home"]).abs() <= 1e-4)
    qual = qual.sort_values(["event_id", "snapshot_ts"]).reset_index(drop=True)

    n_qual = qual.groupby("event_id").size().rename("n_snapshots_qual").reset_index()
    n_books_all = bk.groupby("event_id")["bookmaker"].nunique().rename("n_books_all").reset_index()
    close = qual.groupby("event_id").tail(1).copy()
    open_ = qual.groupby("event_id").head(1).copy()
    ev = close.rename(columns={
        "snapshot_ts": "close_snapshot_ts", "line_home": "line_home_close",
        "p_cons": "p_close", "disp": "disp_close", "line_disp": "line_disp_close",
        "line_cnt": "line_cnt_close", "nbooks_modal": "nbooks_modal_close",
        "nbooks_total": "nbooks_close", "overround": "overround_close",
        "pin_line": "pin_line_close", "pin_p": "p_pin_close",
        "pin_on_modal": "pin_on_modal_close"}).copy()
    op = open_[["event_id", "snapshot_ts", "line_home", "p_cons", "line_cnt"]].rename(columns={
        "snapshot_ts": "open_snapshot_ts", "line_home": "line_home_open",
        "p_cons": "p_open", "line_cnt": "line_cnt_open"}).copy()
    ev = ev.merge(op, on="event_id", how="left")
    ev = ev.merge(n_qual, on="event_id", how="left").merge(n_books_all, on="event_id", how="left")
    ev["has_two_snapshots"] = ev["open_snapshot_ts"] < ev["close_snapshot_ts"]
    ev["quote_age_h"] = (ev["commence_time"] - ev["close_snapshot_ts"]).dt.total_seconds() / 3600.0
    ev["line_move"] = ev["line_home_close"] - ev["line_home_open"]
    ev["move"] = logit(ev["p_close"]) - logit(ev["p_open"])
    ev["sharp_gap"] = logit(ev["p_close"]) - logit(ev["p_pin_close"])

    # ---------------- h2h (moneyline) close/open consensus ----------------
    h2 = d[d["market"].astype(str) == "h2h"].copy()
    rows_h2 = int(len(h2))
    h2_ev = h2["event_id"].astype(str).nunique()
    h2["imp"] = imp(h2["price"])
    h2 = h2[np.isfinite(h2["imp"]) & (h2["imp"] > 0) & (h2["imp"] < 1)].copy()
    is_home = h2["outcome"].astype(str) == h2["home_team"].astype(str)
    is_away = h2["outcome"].astype(str) == h2["away_team"].astype(str)
    mask = (is_home | is_away).to_numpy()
    h2 = h2[mask].copy()
    h2["side"] = np.where(is_home.to_numpy()[mask], "Home", "Away")
    hkeys = ["event_id", "bookmaker", "snapshot_ts", "home_team", "away_team", "commence_time"]
    hh = h2[h2["side"] == "Home"].groupby(hkeys, as_index=False).agg(imp_h=("imp", "mean"))
    ha = h2[h2["side"] == "Away"].groupby(hkeys, as_index=False).agg(imp_a=("imp", "mean"))
    hm = hh.merge(ha, on=hkeys, how="inner")
    hm["p_home"] = hm["imp_h"] / (hm["imp_h"] + hm["imp_a"])
    hb = hm[np.isfinite(hm["p_home"]) & (hm["p_home"] > 0) & (hm["p_home"] < 1)].copy()
    hagg = hb.groupby(["event_id", "snapshot_ts"], as_index=False).agg(
        p_med=("p_home", "median"),
        nbooks=("bookmaker", "nunique"),
        disp=("p_home", lambda v: v.std(ddof=1) if len(v) >= 2 else np.nan),
    )
    hqual = hagg[hagg["nbooks"] >= 3].sort_values(["event_id", "snapshot_ts"]).copy()
    hn_qual = hqual.groupby("event_id").size().rename("ml_n_snapshots_qual").reset_index()
    hclose = hqual.groupby("event_id").tail(1).copy()
    hopen = hqual.groupby("event_id").head(1).copy()
    hev = hclose.rename(columns={"snapshot_ts": "ml_close_snapshot_ts", "p_med": "p_ml_close",
                                 "nbooks": "ml_nbooks_close", "disp": "ml_disp_close"}).copy()
    hop = hopen[["event_id", "snapshot_ts", "p_med", "nbooks"]].rename(columns={
        "snapshot_ts": "ml_open_snapshot_ts", "p_med": "p_ml_open",
        "nbooks": "ml_nbooks_open"}).copy()
    hev = hev.merge(hop, on="event_id", how="left").merge(hn_qual, on="event_id", how="left")
    hev["ml_has_two"] = hev["ml_open_snapshot_ts"] < hev["ml_close_snapshot_ts"]
    hev["ml_move"] = np.where(
        hev["ml_has_two"],
        logit(hev["p_ml_close"]) - logit(hev["p_ml_open"]),
        np.nan)
    hcols = ["event_id", "p_ml_close", "p_ml_open", "ml_move", "ml_has_two",
             "ml_n_snapshots_qual", "ml_nbooks_close", "ml_disp_close",
             "ml_close_snapshot_ts", "ml_open_snapshot_ts"]
    ev = ev.merge(hev[hcols], on="event_id", how="left")

    # ---------------- dates, season, teams ----------------
    ev["pt_date"] = ev["commence_time"].dt.tz_convert("America/Los_Angeles").dt.strftime("%Y-%m-%d")
    ev["utc_date"] = ev["commence_time"].dt.strftime("%Y-%m-%d")
    pt = pd.to_datetime(ev["pt_date"])
    ev["season"] = np.where(pt.dt.month >= 8, pt.dt.year, pt.dt.year - 1).astype(int)
    ev["hk"] = ev["home_team"].map(NHL_TM)
    ev["ak"] = ev["away_team"].map(NHL_TM)
    ev["line_is_whole_close"] = (
        np.abs(ev["line_home_close"] - np.round(ev["line_home_close"])) < 1e-6).astype(int)
    ev["h2h_spread_logit_gap"] = logit(ev["p_ml_close"]) - logit(ev["p_close"])

    meta = {
        "extract_rows": rows_extract,
        "extract_events": int(events_all),
        "read_books": sorted([str(x) for x in books_all]),
        "spreads": {
            "rows_market": rows_sp,
            "events_market": int(sp_ev),
            "book_line_pairs": int(len(bk)),
            "qualifying_snapshots": int(len(qual)),
            "events_with_ge3book_modal_close": int(len(ev)),
            "events_two_qual_snapshots": int(ev["has_two_snapshots"].sum()),
            "n_books": int(bk["bookmaker"].nunique()),
            "line_home_close": desc(ev["line_home_close"]),
            "line_home_open": desc(ev["line_home_open"]),
            "p_close": desc(ev["p_close"]),
            "p_open": desc(ev["p_open"]),
            "line_is_whole_close": desc(ev["line_is_whole_close"]),
            "nbooks_close": desc(ev["nbooks_close"]),
            "nbooks_modal_close": desc(ev["nbooks_modal_close"]),
            "n_snapshots_qual": desc(ev["n_snapshots_qual"]),
            "quote_age_h": desc(ev["quote_age_h"]),
            "disp_close": desc(ev["disp_close"]),
            "overround_close": desc(ev["overround_close"]),
            "line_move": desc(ev["line_move"]),
            "move_abs": desc(ev["move"].abs()),
            "sharp_gap": desc(ev["sharp_gap"]),
            "line_values": {str(k): int(v) for k, v in
                            ev["line_home_close"].round(2).value_counts().sort_index().items()},
        },
        "h2h": {
            "rows_market": rows_h2,
            "events_market": int(h2_ev),
            "book_pairs": int(len(hb)),
            "qualifying_snapshots": int(len(hqual)),
            "events_with_ge3book_close": int(len(hev)),
            "events_two_qual_snapshots": int(hev["ml_has_two"].sum()),
            "p_ml_close": desc(hev["p_ml_close"]),
            "p_ml_open": desc(hev["p_ml_open"]),
            "ml_move": desc(hev["ml_move"].dropna()),
            "ml_nbooks_close": desc(hev["ml_nbooks_close"]),
            "ml_disp_close": desc(hev["ml_disp_close"]),
            "ml_n_snapshots_qual": desc(hev["ml_n_snapshots_qual"]),
        },
        "coverage_on_spread_panel": {
            "events": int(len(ev)),
            "p_ml_close_nonmissing": int(ev["p_ml_close"].notna().sum()),
            "ml_move_nonmissing": int(ev["ml_move"].notna().sum()),
            "h2h_logit_vs_spread_logit_corr": float(
                np.corrcoef(logit(ev["p_ml_close"].dropna()),
                            logit(ev.loc[ev["p_ml_close"].notna(), "p_close"]))[0, 1])
            if ev["p_ml_close"].notna().sum() > 2 else None,
            "h2h_spread_logit_gap": desc(ev["h2h_spread_logit_gap"]),
        },
        "pt_date_range": [str(ev["pt_date"].min()), str(ev["pt_date"].max())],
        "months_pt": {str(k): int(v) for k, v in ev["pt_date"].str[:7].value_counts().sort_index().items()},
        "seasons": {str(k): int(v) for k, v in ev["season"].value_counts().sort_index().items()},
        "hk_unmapped": int(ev["hk"].isna().sum()),
        "ak_unmapped": int(ev["ak"].isna().sum()),
        "unmapped_team_names": sorted(
            set(ev.loc[ev["hk"].isna(), "home_team"].astype(str))
            | set(ev.loc[ev["ak"].isna(), "away_team"].astype(str)))[:30],
    }
    return ev, meta


def match_coverage(ev):
    """Outcome-free team/date match coverage against nhl_games.parquet.
    Reads ONLY identity/date columns (gid, date, home, away); NO scores."""
    p = IN / "nhl_games.parquet"
    if not p.exists():
        return {"available": False}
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
    meta["sample_id"] = "oa_hist_nhl_gamesnap_spreads_crossmarket_tz_wf_2025_2027"
    meta["note"] = "outcome-free preflight; no scores, no y, no fit"
    keep_cols = ["event_id", "home_team", "away_team", "hk", "ak", "pt_date", "utc_date",
                 "commence_time", "close_snapshot_ts", "open_snapshot_ts", "season",
                 "has_two_snapshots", "n_snapshots_qual", "n_books_all", "quote_age_h",
                 "line_home_close", "line_home_open", "line_move", "line_is_whole_close",
                 "p_close", "p_open", "disp_close", "overround_close",
                 "line_disp_close", "nbooks_modal_close", "nbooks_close",
                 "pin_line_close", "p_pin_close", "pin_on_modal_close", "sharp_gap",
                 "p_ml_close", "p_ml_open", "ml_move", "ml_has_two",
                 "ml_n_snapshots_qual", "ml_nbooks_close", "ml_disp_close",
                 "ml_close_snapshot_ts", "ml_open_snapshot_ts", "h2h_spread_logit_gap"]
    ev[keep_cols].to_parquet(OUT / "panel_613.parquet", index=False)
    (OUT / "preflight_613.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps(meta, indent=2)[:9000], flush=True)


if __name__ == "__main__":
    main()
