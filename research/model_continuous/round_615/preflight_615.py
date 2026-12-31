#!/usr/bin/env python3
"""Round 615 outcome-free preflight.

Reads the fresh never-scored NCAAF `game_snapshots` `h2h` (moneyline) compact
extract (`AGENT37_INPUT_DIR/ncaaf_h2h_615_extract.parquet`) and ONLY the
identity/date/schedule-metadata columns of the NCAAF schedule table
(`ncaaf_schedule_identity_615.parquet`; NO scores). Computes NO scores, NO y, NO
outcome join, NO Brier/LL/ROI.

Writes `preflight_615.json` and the outcome-free event-level panel
`panel_615.parquet` to AGENT37_OUTPUT_DIR.
"""
from __future__ import annotations

import json
import os
import re
import unicodedata
from collections import defaultdict
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

IN = Path(os.environ.get("AGENT37_INPUT_DIR", "."))
OUT = Path(os.environ.get("AGENT37_OUTPUT_DIR", "./out"))
OUT.mkdir(parents=True, exist_ok=True)
EXTRACT = IN / "ncaaf_h2h_615_extract.parquet"
IDENT = IN / "ncaaf_schedule_identity_615.parquet"

EPS = 1e-6

ALIAS = {
    "Appalachian State Mountaineers": "App State",
    "Citadel Bulldogs": "The Citadel",
    "Hawaii Rainbow Warriors": "Hawai'i",
    "LIU Sharks": "Long Island University",
    "Southeastern Louisiana Lions": "SE Louisiana",
    "St. Francis (PA) Red Flash": "Saint Francis",
    "UMass Minutemen": "Massachusetts",
    "Youngstown St Penguins": "Youngstown State",
    "Albany": "UAlbany",
    "Houston Baptist Huskies": "Houston Christian",
    "Texas A&M-Commerce Lions": "East Texas A&M",
    "Southern Mississippi Golden Eagles": "Southern Miss",
}


def norm_name(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s))
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = s.lower().replace("&", "and")
    s = re.sub(r"[^a-z0-9]+", " ", s).strip()
    return " ".join(s.split())


def build_team_mapper(sched_names):
    sched = sorted(set(str(x) for x in sched_names if isinstance(x, str)))
    snorm = {x: norm_name(x) for x in sched}

    def one(full: str):
        if full in ALIAS:
            tgt = ALIAS[full]
            if tgt in snorm:
                return tgt
            raise KeyError((full, tgt))
        n = norm_name(full)
        cands = [x for x in sched if n == snorm[x] or n.startswith(snorm[x] + " ")]
        if len(cands) > 1:
            cands = sorted(cands, key=lambda x: -len(snorm[x]))
        if not cands:
            return None
        if len(cands) > 1 and len(snorm[cands[0]]) == len(snorm[cands[1]]):
            raise KeyError(("ambiguous", full, cands))
        return cands[0]

    return one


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

    sp = d[d["market"].astype(str) == "h2h"].copy()
    rows_mkt = int(len(sp))
    ev_mkt = sp["event_id"].astype(str).nunique()
    sp["imp"] = imp(sp["price"])
    sp = sp[np.isfinite(sp["imp"]) & (sp["imp"] > 0) & (sp["imp"] < 1)].copy()
    is_home = sp["outcome"].astype(str) == sp["home_team"].astype(str)
    is_away = sp["outcome"].astype(str) == sp["away_team"].astype(str)
    mask = (is_home | is_away).to_numpy()
    sp = sp[mask].copy()
    sp["side"] = np.where(is_home.to_numpy()[mask], "Home", "Away")
    keys = ["event_id", "bookmaker", "snapshot_ts", "home_team", "away_team", "commence_time"]
    h = sp[sp["side"] == "Home"].groupby(keys, as_index=False).agg(imp_h=("imp", "mean"))
    a = sp[sp["side"] == "Away"].groupby(keys, as_index=False).agg(imp_a=("imp", "mean"))
    m = h.merge(a, on=keys, how="inner")
    m["p_home"] = m["imp_h"] / (m["imp_h"] + m["imp_a"])
    m["overround"] = m["imp_h"] + m["imp_a"] - 1.0
    bk = m[np.isfinite(m["p_home"]) & (m["p_home"] > 0) & (m["p_home"] < 1)].copy()

    # qualifying snapshot: >=3 distinct books quoting both sides
    agg = bk.groupby(["event_id", "snapshot_ts"], as_index=False).agg(
        p_cons=("p_home", "median"),
        disp=("p_home", lambda v: v.std(ddof=1) if len(v) >= 2 else np.nan),
        nbooks=("bookmaker", "nunique"),
        overround=("overround", "mean"),
        home_team=("home_team", "first"), away_team=("away_team", "first"),
        commence_time=("commence_time", "first"),
    )
    pin = bk[bk["bookmaker"].astype(str).str.lower() == "pinnacle"].groupby(
        ["event_id", "snapshot_ts"]).agg(pin_p=("p_home", "mean")).reset_index()
    qual = agg[agg["nbooks"] >= 3].merge(pin, on=["event_id", "snapshot_ts"], how="left")
    qual = qual.sort_values(["event_id", "snapshot_ts"]).reset_index(drop=True)

    n_qual = qual.groupby("event_id").size().rename("n_snapshots_qual").reset_index()
    n_books_all = bk.groupby("event_id")["bookmaker"].nunique().rename("n_books_all").reset_index()
    close = qual.groupby("event_id").tail(1).copy()
    open_ = qual.groupby("event_id").head(1).copy()
    ev = close.rename(columns={
        "snapshot_ts": "close_snapshot_ts", "p_cons": "p_close",
        "disp": "disp_close", "nbooks": "nbooks_close",
        "overround": "overround_close", "pin_p": "p_pin_close"}).copy()
    op = open_[["event_id", "snapshot_ts", "p_cons"]].rename(columns={
        "snapshot_ts": "open_snapshot_ts", "p_cons": "p_open"}).copy()
    ev = ev.merge(op, on="event_id", how="left")
    ev = ev.merge(n_qual, on="event_id", how="left").merge(n_books_all, on="event_id", how="left")
    ev["has_two_snapshots"] = ev["open_snapshot_ts"] < ev["close_snapshot_ts"]
    ev["quote_age_h"] = (ev["commence_time"] - ev["close_snapshot_ts"]).dt.total_seconds() / 3600.0
    ev["p_move"] = logit(ev["p_close"]) - logit(ev["p_open"])
    ev["sharp_gap"] = logit(ev["p_close"]) - logit(ev["p_pin_close"])
    ev["pt_date"] = ev["commence_time"].dt.tz_convert("America/Los_Angeles").dt.strftime("%Y-%m-%d")
    ev["utc_date"] = ev["commence_time"].dt.strftime("%Y-%m-%d")
    pt = pd.to_datetime(ev["pt_date"])
    ev["season"] = np.where(pt.dt.month >= 8, pt.dt.year, pt.dt.year - 1).astype(int)

    # team mapping (schedule identity names only)
    idt = pd.read_parquet(IDENT)
    sched_names = set(idt["home_team"].dropna().astype(str)) | set(idt["away_team"].dropna().astype(str))
    mapper = build_team_mapper(sched_names)
    unm = []
    hk, ak = [], []
    for x in ev["home_team"].astype(str):
        try:
            t = mapper(x)
        except Exception:
            t = None
        if t is None:
            unm.append(x)
        hk.append(t)
    for x in ev["away_team"].astype(str):
        try:
            t = mapper(x)
        except Exception:
            t = None
        if t is None:
            unm.append(x)
        ak.append(t)
    ev["hk"] = hk
    ev["ak"] = ak

    meta = {
        "extract_rows": rows_extract,
        "extract_events": int(events_all),
        "read_books": sorted([str(x) for x in books_all]),
        "h2h": {
            "rows_market": rows_mkt,
            "events_market": int(ev_mkt),
            "book_pairs": int(len(bk)),
            "qualifying_snapshots": int(len(qual)),
            "events_with_ge3book_close": int(len(ev)),
            "events_two_qual_snapshots": int(ev["has_two_snapshots"].sum()),
            "n_books": int(bk["bookmaker"].nunique()),
            "p_close": desc(ev["p_close"]),
            "p_open": desc(ev["p_open"]),
            "p_move": desc(ev["p_move"]),
            "move_abs": desc(ev["p_move"].abs()),
            "nbooks_close": desc(ev["nbooks_close"]),
            "n_snapshots_qual": desc(ev["n_snapshots_qual"]),
            "quote_age_h": desc(ev["quote_age_h"]),
            "disp_close": desc(ev["disp_close"]),
            "overround_close": desc(ev["overround_close"]),
            "sharp_gap": desc(ev["sharp_gap"]),
        },
        "pt_date_range": [str(ev["pt_date"].min()), str(ev["pt_date"].max())],
        "months_pt": {str(k): int(v) for k, v in ev["pt_date"].str[:7].value_counts().sort_index().items()},
        "seasons": {str(k): int(v) for k, v in ev["season"].value_counts().sort_index().items()},
        "hk_unmapped": int(sum(1 for x in hk if x is None)),
        "ak_unmapped": int(sum(1 for x in ak if x is None)),
        "unmapped_team_names": sorted(set(unm))[:40],
    }
    return ev, meta


def match_coverage(ev, idt):
    """Outcome-free team/date match coverage against schedule identity metadata.
    Reads ONLY identity/date/schedule-metadata columns; NO scores."""
    by_pair = defaultdict(list)
    row_by_gid = {}
    for r in idt.itertuples(index=False):
        by_pair[(str(r.home_team), str(r.away_team))].append(
            (str(r.pt_date), str(r.utc_date), str(r.game_id)))
        row_by_gid[str(r.game_id)] = r
    matched = unmatched = ambiguous = unmapped = 0
    per_season = defaultdict(lambda: {"matched": 0, "unmatched": 0, "ambiguous": 0, "unmapped": 0})
    unmatched_sample = []
    matched_factors = []
    for r in ev.itertuples(index=False):
        sk = str(int(r.season))
        if not isinstance(r.hk, str) or not isinstance(r.ak, str):
            unmapped += 1
            per_season[sk]["unmapped"] += 1
            continue
        d0 = date.fromisoformat(r.pt_date)
        du = date.fromisoformat(r.utc_date)
        cands = []
        for gd_pt, gd_utc, gid in by_pair.get((r.hk, r.ak), []):
            dp = abs((date.fromisoformat(gd_pt) - d0).days)
            dc = abs((date.fromisoformat(gd_utc) - du).days)
            if min(dp, dc) <= 1:
                cands.append((min(dp, dc), dp, dc, gd_pt, gid))
        if not cands:
            unmatched += 1
            per_season[sk]["unmatched"] += 1
            if len(unmatched_sample) < 25:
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
        mr = row_by_gid[best[4]]
        hr = getattr(mr, "home_rank", np.nan)
        ar = getattr(mr, "away_rank", np.nan)
        rh = getattr(mr, "home_rest_days", np.nan)
        ra = getattr(mr, "away_rest_days", np.nan)
        matched_factors.append({
            "season": int(r.season),
            "home_ranked": int(pd.notna(hr)),
            "away_ranked": int(pd.notna(ar)),
            "either_ranked": int(pd.notna(hr) or pd.notna(ar)),
            "rank_gap": ((26.0 if pd.isna(ar) else float(ar)) -
                         (26.0 if pd.isna(hr) else float(hr))) / 10.0,
            "rest_available": int(pd.notna(rh) and pd.notna(ra)),
            "rest_diff": (float(rh) - float(ra)) if (pd.notna(rh) and pd.notna(ra)) else np.nan,
            "early_season": int(getattr(mr, "early_season", 0) or 0),
            "is_holdout": int(getattr(mr, "is_holdout", 0) or 0),
        })
    fac = {}
    if matched_factors:
        mf = pd.DataFrame(matched_factors)
        fac = {
            "matched_events": int(len(mf)),
            "home_ranked_true": int(mf["home_ranked"].sum()),
            "away_ranked_true": int(mf["away_ranked"].sum()),
            "either_ranked_true": int(mf["either_ranked"].sum()),
            "rank_gap": desc(mf["rank_gap"]),
            "rest_available_true": int(mf["rest_available"].sum()),
            "rest_diff": desc(mf["rest_diff"]),
            "early_season_true": int(mf["early_season"].sum()),
            "is_holdout_true": int(mf["is_holdout"].sum()),
            "by_season": {str(k): {
                "n": int(len(g)),
                "home_ranked_true": int(g["home_ranked"].sum()),
                "either_ranked_true": int(g["either_ranked"].sum()),
                "rest_available_true": int(g["rest_available"].sum()),
                "early_season_true": int(g["early_season"].sum()),
                "is_holdout_true": int(g["is_holdout"].sum()),
            } for k, g in mf.groupby("season")},
        }
    return {
        "identity_rows": int(len(idt)),
        "events_in_panel": int(len(ev)),
        "matched": int(matched), "unmatched": int(unmatched),
        "ambiguous": int(ambiguous), "unmapped_team_events": int(unmapped),
        "by_season": {k: v for k, v in sorted(per_season.items())},
        "unmatched_sample": unmatched_sample,
        "matched_schedule_factors_outcome_free": fac,
    }


def main():
    ev, meta = build_panel()
    idt = pd.read_parquet(IDENT)
    meta["match_coverage_outcome_free"] = match_coverage(ev, idt)
    meta["sample_id"] = "oa_hist_ncaaf_gamesnap_h2h_rank_rest_week_wf_2024_2027"
    meta["note"] = "outcome-free preflight; no scores, no y, no fit"
    keep_cols = ["event_id", "home_team", "away_team", "hk", "ak", "pt_date", "utc_date",
                 "commence_time", "close_snapshot_ts", "open_snapshot_ts", "season",
                 "has_two_snapshots", "n_snapshots_qual", "n_books_all", "quote_age_h",
                 "p_close", "p_open", "p_move", "disp_close", "overround_close",
                 "nbooks_close", "p_pin_close", "sharp_gap"]
    ev[keep_cols].to_parquet(OUT / "panel_615.parquet", index=False)
    (OUT / "preflight_615.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps(meta, indent=2)[:12000], flush=True)


if __name__ == "__main__":
    main()
