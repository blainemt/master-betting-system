#!/usr/bin/env python3
"""Round 590 outcome-free preflight: fresh multi-season (2024-2025) NBA/NFL/NHL
`alternate_totals` close ladders from data/odds_api_historical (never used by
model_continuous before; round 588 used only NFL alternate_spreads on this source).

Streams each close_alts parquet file one at a time (light read-only local I/O),
keeps only `market == "alternate_totals"` rows with pt_date in
[2024-09-01, 2026-09-01) (2026-27 season excluded: overlaps closed batch14
scored slices), devigs each book's Over/Under pair at a point, and builds the
consensus rung table + ladder features. NO outcome join, NO score read, NO fit.

Writes: research/model_continuous/round_590/pre_consensus_590.csv
        research/model_continuous/round_590/preflight_590.json
"""
from __future__ import annotations

import glob
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
SRC_ROOT = ROOT / "data/odds_api_historical/event_odds"
SPORTS = ["nba", "nfl", "nhl"]
WIN_START, WIN_END = "2024-09-01", "2026-09-01"
COLS = ["event_id", "snapshot_ts", "commence_time", "home_team", "away_team",
        "bookmaker", "market", "outcome", "point", "price"]


def imp(price):
    p = pd.to_numeric(price, errors="coerce")
    out = np.where(p < 0, -p / (100.0 - p), 100.0 / (p + 100.0))
    return out


def logit_np(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1.0 - 1e-6)
    return np.log(p / (1.0 - p))


def process_sport(sport):
    files = sorted(glob.glob(str(SRC_ROOT / f"sport={sport}" / "kind=close_alts" / "*.parquet")))
    t0 = time.time()
    parts = []
    n_files = len(files)
    n_files_in_window = 0
    n_files_no_totals = 0
    n_files_multi_event = 0
    n_raw_totals_rows = 0
    n_files_bad = 0
    for f in files:
        try:
            t = pq.read_table(f, columns=COLS,
                              filters=[("market", "=", "alternate_totals")])
        except Exception:
            n_files_bad += 1
            continue
        if t.num_rows == 0:
            n_files_no_totals += 1
            continue
        d = t.to_pandas()
        n_raw_totals_rows += len(d)
        if d["event_id"].nunique() != 1:
            n_files_multi_event += 1
        # event date in PT
        ct = pd.to_datetime(d["commence_time"].iloc[0], utc=True, errors="coerce")
        if pd.isna(ct):
            continue
        pt_date = ct.tz_convert("America/Los_Angeles").strftime("%Y-%m-%d")
        if not (WIN_START <= pt_date < WIN_END):
            continue
        n_files_in_window += 1
        d = d[d["outcome"].isin(["Over", "Under"])].copy()
        d["imp"] = imp(d["price"])
        d = d[np.isfinite(d["imp"]) & (d["imp"] > 0) & (d["imp"] < 1)].copy()
        d["point"] = pd.to_numeric(d["point"], errors="coerce")
        d = d[np.isfinite(d["point"])].copy()
        if len(d) == 0:
            continue
        piv = d.pivot_table(index=["event_id", "bookmaker", "point"], columns="outcome",
                            values="imp", aggfunc="mean").reset_index()
        if "Over" not in piv.columns or "Under" not in piv.columns:
            continue
        piv = piv.dropna(subset=["Over", "Under"])
        piv = piv[(piv["Over"] > 0) & (piv["Under"] > 0)].copy()
        if len(piv) == 0:
            continue
        piv["p_book"] = piv["Over"] / (piv["Over"] + piv["Under"])
        piv["overround"] = piv["Over"] + piv["Under"] - 1.0
        piv["sport"] = sport
        piv["commence_time"] = str(d["commence_time"].iloc[0])
        piv["home_team"] = d["home_team"].iloc[0]
        piv["away_team"] = d["away_team"].iloc[0]
        piv["pt_date"] = pt_date
        parts.append(piv[["sport", "event_id", "commence_time", "home_team", "away_team",
                          "pt_date", "bookmaker", "point", "p_book", "overround"]])
    if not parts:
        return None, {"files": n_files, "files_in_window": 0}
    bp = pd.concat(parts, ignore_index=True)
    del parts
    meta = {
        "files": int(n_files), "files_in_window": int(n_files_in_window),
        "files_no_totals": int(n_files_no_totals), "files_multi_event": int(n_files_multi_event),
        "files_bad": int(n_files_bad), "raw_totals_rows_seen": int(n_raw_totals_rows),
        "book_pair_rows_in_window": int(len(bp)),
        "events_in_window": int(bp.groupby(["sport", "event_id"]).ngroups),
    }
    # consensus rung rows
    agg = bp.groupby(["sport", "event_id", "point"]).agg(
        p_raw=("p_book", "median"),
        nbooks=("bookmaker", "nunique"),
        disp=("p_book", lambda v: v.std(ddof=1) if len(v) >= 2 else np.nan),
        overround_mean=("overround", "mean"),
    ).reset_index()
    ev = bp.groupby(["sport", "event_id"]).agg(
        commence_time=("commence_time", "first"), home_team=("home_team", "first"),
        away_team=("away_team", "first"), pt_date=("pt_date", "first")).reset_index()
    agg = agg.merge(ev, on=["sport", "event_id"], how="left")
    agg = agg.rename(columns={"point": "rung"})
    agg["ladder_len"] = agg.groupby(["sport", "event_id"])["rung"].transform("size")

    # ladder local curvature: requires rung-1 and rung+1 present in the same ladder
    agg = agg.sort_values(["sport", "event_id", "rung"]).reset_index(drop=True)
    agg["_l"] = logit_np(agg["p_raw"].to_numpy(float))
    curv = np.full(len(agg), np.nan)
    for _, idx in agg.groupby(["sport", "event_id"], sort=False).groups.items():
        idx = np.asarray(list(idx))
        r = agg.loc[idx, "rung"].to_numpy(float)
        l = agg.loc[idx, "_l"].to_numpy(float)
        m = {float(rr): ll for rr, ll in zip(r, l)}
        for i, rr in zip(idx, r):
            lo = m.get(float(rr) - 1.0)
            hi = m.get(float(rr) + 1.0)
            if lo is not None and hi is not None:
                curv[i] = lo - 2.0 * m[float(rr)] + hi
    agg["ladder_curv"] = curv
    agg = agg.drop(columns=["_l"])
    agg["logit_sq"] = logit_np(agg["p_raw"].to_numpy(float)) ** 2
    meta["consensus_rows"] = int(len(agg))
    meta["seconds"] = round(time.time() - t0, 1)
    return agg, meta


def desc(s):
    s = pd.to_numeric(s, errors="coerce").dropna()
    if len(s) == 0:
        return {"n": 0}
    return {"n": int(len(s)), "mean": float(s.mean()), "sd": float(s.std(ddof=0)),
            "min": float(s.min()), "median": float(s.median()), "max": float(s.max())}


def main():
    t0 = time.time()
    out = []
    sport_meta = {}
    for sp in SPORTS:
        agg, meta = process_sport(sp)
        sport_meta[sp] = meta
        if agg is not None:
            out.append(agg)
        print(sp, meta, flush=True)
    d = pd.concat(out, ignore_index=True)
    d.to_csv(ROUND / "pre_consensus_590.csv", index=False)

    meta = {
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S %Z"),
        "window_pt": [WIN_START, WIN_END],
        "source": "data/odds_api_historical/event_odds/sport={nba,nfl,nhl}/kind=close_alts/*.parquet market=alternate_totals",
        "by_sport": sport_meta,
        "consensus_rows_total": int(len(d)),
        "events_total": int(d.groupby(["sport", "event_id"]).ngroups),
        "rows_by_sport": {k: int(v) for k, v in d.groupby("sport").size().items()},
        "events_by_sport": {k: int(v) for k, v in d.groupby("sport").event_id.nunique().items()},
        "date_range_by_sport": {k: [str(v.min()), str(v.max())] for k, v in d.groupby("sport").pt_date},
        "rows_by_month": {str(k): int(v) for k, v in d.pt_date.str[:7].value_counts().sort_index().items()},
        "events_by_month": {str(k): int(v) for k, v in d.groupby("sport").apply(
            lambda x: x.pt_date.str[:7].nunique()).items()} if False else None,
        "rows_by_sport_month": {f"{k[0]}:{k[1]}": int(v) for k, v in
                                d.groupby(["sport", d.pt_date.str[:7]]).size().items()},
        "events_by_sport_month": {f"{k[0]}:{k[1]}": int(v) for k, v in
                                  d.groupby(["sport", d.pt_date.str[:7]]).event_id.nunique().items()},
        "factor_describe": {
            "p_raw": desc(d.p_raw), "rung": desc(d.rung), "nbooks": desc(d.nbooks),
            "disp": desc(d.disp), "ladder_len": desc(d.ladder_len),
            "ladder_curv": desc(d.ladder_curv), "logit_sq": desc(d.logit_sq),
            "overround_mean": desc(d.overround_mean),
        },
        "nonmissing": {
            "disp": int(d.disp.notna().sum()),
            "disp_events": int(d[d.disp.notna()].groupby(["sport", "event_id"]).ngroups),
            "ladder_curv": int(d.ladder_curv.notna().sum()),
            "ladder_curv_events": int(d[d.ladder_curv.notna()].groupby(["sport", "event_id"]).ngroups),
        },
        "nbooks_dist": {str(k): int(v) for k, v in d.nbooks.value_counts().sort_index().items()},
        "nbooks_dist_by_sport": {f"{k[0]}:{k[1]}": int(v) for k, v in
                                 d.groupby(["sport", "nbooks"]).size().items()},
        "factor_nonmissing_by_sport": {
            "disp": {k: int(v) for k, v in d[d.disp.notna()].groupby("sport").size().items()},
            "ladder_curv": {k: int(v) for k, v in d[d.ladder_curv.notna()].groupby("sport").size().items()},
        },
        "factor_corr_pairwise": {
            "disp_logit_sq": float(d.disp.corr(d.logit_sq)),
            "ladder_curv_logit_sq": float(d.ladder_curv.corr(d.logit_sq)),
            "ladder_curv_disp": float(d.ladder_curv.corr(d.disp)),
            "ladder_len_logit_sq": float(d.ladder_len.corr(d.logit_sq)),
            "rung_logit_sq": float(d.rung.corr(d.logit_sq)),
        },
        "p_raw_eq_05_rows": int((np.isclose(d.p_raw, 0.5)).sum()),
        "seconds_total": round(time.time() - t0, 1),
    }
    meta.pop("events_by_month", None)
    (ROUND / "preflight_590.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps({k: meta[k] for k in ("consensus_rows_total", "events_total",
                                            "rows_by_sport", "events_by_sport",
                                            "rows_by_sport_month", "nonmissing",
                                            "factor_corr_pairwise")}, indent=2))


if __name__ == "__main__":
    main()
