#!/usr/bin/env python3
"""Round 614 outcome-free preflight.

Reads the fresh never-scored NCAAF `game_snapshots` `spreads` compact extract
(`AGENT37_INPUT_DIR/ncaaf_sph_extract.parquet`) and ONLY the identity/date/
schedule-metadata columns of the NCAAF schedule table
(`ncaaf_schedule_identity.parquet`; NO scores). Computes NO scores, NO y, NO
outcome join, NO Brier/LL/ROI.

Writes `preflight_614.json` and the outcome-free event-level panel
`panel_614.parquet` (identity, dates, closing spread consensus fields; NO
outcome column) to AGENT37_OUTPUT_DIR.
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
EXTRACT = IN / "ncaaf_sph_extract.parquet"
IDENT = IN / "ncaaf_schedule_identity.parquet"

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

    # modal home handicap per (event, snapshot): most distinct books; tie -> nearest
    # median; tie -> smaller line
    cnt = bk.groupby(["event_id", "snapshot_ts", "line_r"])["bookmaker"].nunique()
    cnt = cnt.rename("line_cnt").reset_index()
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
    ev["pt_date"] = ev["commence_time"].dt.tz_convert("America/Los_Angeles").dt.strftime("%Y-%m-%d")
    ev["utc_date"] = ev["commence_time"].dt.strftime("%Y-%m-%d")
    pt = pd.to_datetime(ev["pt_date"])
    ev["season"] = np.where(pt.dt.month >= 8, pt.dt.year, pt.dt.year - 1).astype(int)
    ev["line_is_whole_close"] = (
        np.abs(ev["line_home_close"] - np.round(ev["line_home_close"])) < 1e-6).astype(int)
    ev["line_is_whole_open"] = (
        np.abs(ev["line_home_open"] - np.round(ev["line_home_open"])) < 1e-6).astype(int)

    # team mapping (schedule identity names only)
    idt = pd.read_parquet(IDENT)
    sched_names = set(idt["home_team"].dropna().astype(str)) | set(idt["away_team"].dropna().astype(str))
    mapper = build_team_mapper(sched_names)
    unm = []
    hk = []
    ak = []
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
            "line_values_top": {str(k): int(v) for k, v in
                                ev["line_home_close"].round(2).value_counts().head(20).sort_index().items()},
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
        matched_factors.append({
            "season": int(r.season),
            "neutral_site": bool(getattr(mr, "neutral_site", False)),
            "conference_game": bool(getattr(mr, "conference_game", False)),
            "fbs_game": bool(getattr(mr, "fbs_game", False)),
            "is_holdout": int(getattr(mr, "is_holdout", 0) or 0),
        })
    fac = {}
    if matched_factors:
        mf = pd.DataFrame(matched_factors)
        fac = {
            "matched_events": int(len(mf)),
            "neutral_site_true": int(mf["neutral_site"].sum()),
            "conference_game_true": int(mf["conference_game"].sum()),
            "fbs_game_true": int(mf["fbs_game"].sum()),
            "is_holdout_true": int(mf["is_holdout"].sum()),
            "by_season": {str(k): {
                "n": int(len(g)),
                "neutral_site_true": int(g["neutral_site"].sum()),
                "conference_game_true": int(g["conference_game"].sum()),
                "fbs_game_true": int(g["fbs_game"].sum()),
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
    meta["sample_id"] = "oa_hist_ncaaf_gamesnap_spreads_schedule_context_wf_2024_2027"
    meta["note"] = "outcome-free preflight; no scores, no y, no fit"
    keep_cols = ["event_id", "home_team", "away_team", "hk", "ak", "pt_date", "utc_date",
                 "commence_time", "close_snapshot_ts", "open_snapshot_ts", "season",
                 "has_two_snapshots", "n_snapshots_qual", "n_books_all", "quote_age_h",
                 "line_home_close", "line_home_open", "line_move", "line_is_whole_close",
                 "line_is_whole_open", "p_close", "p_open", "disp_close",
                 "overround_close", "line_disp_close", "nbooks_modal_close",
                 "nbooks_close", "pin_line_close", "p_pin_close",
                 "pin_on_modal_close", "sharp_gap"]
    ev[keep_cols].to_parquet(OUT / "panel_614.parquet", index=False)
    (OUT / "preflight_614.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps(meta, indent=2)[:10000], flush=True)


if __name__ == "__main__":
    main()
