#!/usr/bin/env python3
"""Round 588 outcome-free metadata preflight.

Reads only the fresh multi-season NFL alternate-spread close ladder in
`data/odds_api_historical/event_odds/sport=nfl/kind=close_alts/` and the
metadata columns of the closed round-587 panel (for overlap checking).
Computes NO outcomes, NO outcome join, NO score and NO factor-outcome
statistic. Writes only `preflight_588.json`.
"""
from __future__ import annotations

import glob
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
SRC = ROOT / "data/odds_api_historical/event_odds/sport=nfl/kind=close_alts"
R587_PANEL = ROOT / "research/model_continuous/round_587/nfl_keynum_altspread_panel_587.csv"

KEYS = (3.0, -3.0, 7.0, -7.0)
EXACT = (-7.0, -3.0, 3.0, 7.0)


def imp(p):
    p = pd.to_numeric(p, errors="coerce")
    return np.where(p < 0, -p / (100.0 - p), 100.0 / (p + 100.0))


def main():
    files = sorted(glob.glob(str(SRC / "*.parquet")))
    rows = []
    tape_rows = 0
    empty_events = 0
    markets_seen = set()
    books = set()
    for f in files:
        d = pd.read_parquet(
            f,
            columns=["event_id", "commence_time", "home_team", "away_team",
                     "bookmaker", "market", "outcome", "point", "price"],
        )
        tape_rows += int(len(d))
        if len(d) == 0 or d["market"].isna().all():
            empty_events += 1
            continue
        markets_seen.update(str(x) for x in d["market"].dropna().unique())
        books.update(str(x) for x in d["bookmaker"].dropna().unique())
        d = d[d["market"] == "alternate_spreads"].copy()
        if len(d) == 0:
            continue
        d["imp"] = imp(d["price"])
        d = d[np.isfinite(d["imp"]) & (d["imp"] > 0) & (d["imp"] < 1)]
        d = d[d["outcome"].isin(d["home_team"]) | d["outcome"].isin(d["away_team"])]
        if len(d) == 0:
            continue
        d["rung"] = np.where(d["outcome"] == d["home_team"], d["point"], -d["point"])
        d["side"] = np.where(d["outcome"] == d["home_team"], "Home", "Away")
        piv = d.pivot_table(index=["event_id", "bookmaker", "rung"], columns="side",
                            values="imp", aggfunc="mean").reset_index()
        piv = piv.dropna(subset=["Home", "Away"])
        if len(piv) == 0:
            continue
        piv["p"] = piv["Home"] / (piv["Home"] + piv["Away"])
        agg = piv.groupby(["event_id", "rung"]).agg(
            p_raw=("p", "median"), nbooks=("bookmaker", "nunique")).reset_index()
        agg["commence_time"] = d["commence_time"].iloc[0]
        agg["home_team"] = d["home_team"].iloc[0]
        agg["away_team"] = d["away_team"].iloc[0]
        rows.append(agg)

    a = pd.concat(rows, ignore_index=True)
    a["pt"] = pd.to_datetime(a["commence_time"]).dt.tz_convert("America/Los_Angeles")
    a["pt_date"] = a["pt"].dt.strftime("%Y-%m-%d")
    a["season"] = np.where(a["pt"].dt.month >= 8, a["pt"].dt.year, a["pt"].dt.year - 1)

    # overlap metadata with the closed round-587 2026 panel (no outcomes read)
    r587 = pd.read_csv(R587_PANEL, usecols=["event_id"])
    r587_ids = set(r587["event_id"].astype(str).unique())
    overlap_2026 = sorted(set(a.loc[a["season"] == 2026, "event_id"].astype(str)) & r587_ids)

    fresh = a[a["season"].isin([2024, 2025])].copy()
    rung = fresh["rung"].to_numpy(float)
    sign = np.zeros(len(rung), dtype=int)
    keyv = np.full(len(rung), np.nan)
    for m in KEYS:
        rp = -m + 0.5
        rm = -m - 0.5
        ap = np.isclose(rung, rp, atol=1e-9)
        am = np.isclose(rung, rm, atol=1e-9)
        sign[ap] = 1
        keyv[ap] = m
        sign[am] = -1
        keyv[am] = m
    fresh["key_inclusion"] = sign
    fresh["key_exact_rung"] = fresh["rung"].isin(EXACT).astype(int)

    pt = fresh["pt_date"].astype(str)
    fresh["fold_bucket"] = np.where(
        pt <= "2025-02-28", "train1_2024",
        np.where(pt <= "2025-11-15", "test1_2025_early", "test2_2025_late"))

    meta = {
        "source_dir": str(SRC.relative_to(ROOT)),
        "files": len(files),
        "tape_rows_total": int(tape_rows),
        "empty_or_marketless_files": int(empty_events),
        "markets_seen": sorted(markets_seen),
        "books_seen": sorted(books),
        "rung_rows_all_seasons": int(len(a)),
        "events_all_seasons": int(a["event_id"].nunique()),
        "rows_events_by_season": {
            str(s): {"rows": int((a["season"] == s).sum()),
                     "events": int(a.loc[a["season"] == s, "event_id"].nunique())}
            for s in (2024, 2025, 2026)},
        "round587_panel_events": int(len(r587_ids)),
        "overlap_2026_events_with_round587": int(len(overlap_2026)),
        "fresh_2024_2025_rows": int(len(fresh)),
        "fresh_2024_2025_events": int(fresh["event_id"].nunique()),
        "fresh_rungs_per_event": {
            "median": float(fresh.groupby("event_id")["rung"].size().median()),
            "min": int(fresh.groupby("event_id")["rung"].size().min()),
            "max": int(fresh.groupby("event_id")["rung"].size().max())},
        "fresh_nbooks_dist": {str(k): int(v) for k, v in fresh["nbooks"].value_counts().sort_index().items()},
        "fresh_p_raw": {
            "mean": float(fresh["p_raw"].mean()),
            "median": float(fresh["p_raw"].median()),
            "min": float(fresh["p_raw"].min()),
            "max": float(fresh["p_raw"].max())},
        "fresh_boundary_rows": int((fresh["key_inclusion"] != 0).sum()),
        "fresh_boundary_plus": int((fresh["key_inclusion"] == 1).sum()),
        "fresh_boundary_minus": int((fresh["key_inclusion"] == -1).sum()),
        "fresh_exact_key_rows_pre_push": int(fresh["key_exact_rung"].sum()),
        "fresh_rows_by_fold_bucket": {str(k): int(v) for k, v in fresh["fold_bucket"].value_counts().sort_index().items()},
        "fresh_events_by_fold_bucket": {str(k): int(v) for k, v in fresh.groupby("fold_bucket")["event_id"].nunique().sort_index().items()},
        "fresh_boundary_by_fold_bucket": {str(k): int(v) for k, v in fresh[fresh["key_inclusion"] != 0]["fold_bucket"].value_counts().sort_index().items()},
        "fresh_exact_by_fold_bucket": {str(k): int(v) for k, v in fresh[fresh["key_exact_rung"] == 1]["fold_bucket"].value_counts().sort_index().items()},
        "fresh_boundary_events_by_fold_bucket": {str(k): int(v) for k, v in fresh[fresh["key_inclusion"] != 0].groupby("fold_bucket")["event_id"].nunique().sort_index().items()},
        "fresh_exact_events_by_fold_bucket": {str(k): int(v) for k, v in fresh[fresh["key_exact_rung"] == 1].groupby("fold_bucket")["event_id"].nunique().sort_index().items()},
        "fresh_pt_date_range": [str(fresh["pt_date"].min()), str(fresh["pt_date"].max())],
        "fresh_events_by_pt_month": {str(k): int(v) for k, v in fresh.groupby(fresh["pt"].dt.strftime("%Y-%m"))["event_id"].nunique().sort_index().items()},
        "outcomes_used": False,
    }
    (ROUND / "preflight_588.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
