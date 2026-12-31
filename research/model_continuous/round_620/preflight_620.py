#!/usr/bin/env python3
"""Round 620 outcome-free preflight.

Reads the fresh never-scored multi-season NCAAF `alternate_totals`
closing-ladder extract (`AGENT37_INPUT_DIR/alt_totals_620_extract.parquet`)
and ONLY the identity/date/team columns of the NCAAF outcomes
(`outcomes_identity_620.parquet`; NO scores). Computes NO scores, NO y, NO
outcome join, NO Brier/LL/ROI, NO fit.

Mechanics (same as rounds 590/594 alternate_totals, strict pregame extract):
per (event_id, bookmaker, point) pair the Over and Under rows;
p_book = imp_over / (imp_over + imp_under); per (event_id, rung=point) take the
consensus across books (median p_book, n_books, dispersion, mean overround);
add outcome-free ladder features (logit_p, logit_sq, ladder_len, main_rung,
rung_distance, is_whole_rung, ladder_curv).

Writes `preflight_620.json` and the outcome-free rung-level panel
`panel_620.parquet` to AGENT37_OUTPUT_DIR.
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
EXTRACT = IN / "alt_totals_620_extract.parquet"
IDENT = IN / "outcomes_identity_620.parquet"
if not EXTRACT.exists():
    EXTRACT = next(IN.rglob("alt_totals_620_extract.parquet"))
if not IDENT.exists():
    IDENT = next(IN.rglob("outcomes_identity_620.parquet"))

WIN_START, WIN_END = "2024-08-01", "2027-01-01"
EPS = 1e-6
SAMPLE_ID = "oa_hist_ncaaf_alt_totals_microstructure_wf_2024_2027"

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


def imp(price):
    p = pd.to_numeric(price, errors="coerce")
    return np.where(p < 0, -p / (100.0 - p), 100.0 / (p + 100.0))


def logit(p):
    pc = np.clip(np.asarray(p, dtype=float), EPS, 1.0 - EPS)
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
    ev_all = int(d.groupby(["sport", "event_id"]).ngroups)
    meta_in = {
        "extract_rows": rows_extract,
        "extract_events": ev_all,
        "extract_books": sorted(d["bookmaker"].astype(str).unique().tolist()),
        "rows_by_sport": {str(k): int(v) for k, v in d.groupby("sport").size().items()},
    }
    d = d.copy()
    d["price"] = pd.to_numeric(d["price"], errors="coerce")
    d["point"] = pd.to_numeric(d["point"], errors="coerce")
    d["imp"] = imp(d["price"])
    d = d[np.isfinite(d["imp"]) & (d["imp"] > 0) & (d["imp"] < 1)].copy()
    d["side"] = d["side"].astype(str).str.lower()
    d = d[d["side"].isin(["over", "under"])].copy()
    keys = ["sport", "event_id", "home_team", "away_team", "pt_date",
            "commence_time", "bookmaker", "point"]
    grp = d.groupby(keys + ["side"], as_index=False)["imp"].mean()
    pv = grp.pivot_table(index=keys, columns="side", values="imp",
                         aggfunc="mean").reset_index()
    if "over" not in pv.columns or "under" not in pv.columns:
        raise SystemExit("missing paired Over/Under sides")
    pv = pv.dropna(subset=["over", "under"])
    pv = pv[(pv["over"] > 0) & (pv["under"] > 0)].copy()
    pv["p_book"] = pv["over"] / (pv["over"] + pv["under"])
    pv["overround"] = pv["over"] + pv["under"] - 1.0
    n_pairs = int(len(pv))

    ck = ["sport", "event_id", "home_team", "away_team", "pt_date",
          "commence_time", "point"]
    con = pv.groupby(ck, as_index=False).agg(
        p_raw=("p_book", "median"),
        n_books=("bookmaker", "nunique"),
        overround_mean=("overround", "mean"),
    )
    tmp = pv.groupby(ck)["p_book"].agg(["size", "mean", "std"]).reset_index()
    tmp = tmp.rename(columns={"size": "n_pb", "mean": "mean_pb", "std": "std_pb"})
    con = con.merge(tmp, on=ck, how="left")
    con["disp"] = np.where(con["n_books"] >= 2, con["std_pb"], np.nan)
    con = con.drop(columns=["n_pb", "mean_pb", "std_pb"])
    con = con.rename(columns={"point": "rung"})
    con = con[(con["p_raw"] > 0) & (con["p_raw"] < 1)].copy()
    con["logit_p"] = logit(con["p_raw"].to_numpy(float))
    con["logit_sq"] = con["logit_p"] ** 2
    con["ladder_len"] = con.groupby(["sport", "event_id"])["rung"].transform("size")
    con["utc_date"] = pd.to_datetime(con["commence_time"], utc=True).dt.strftime("%Y-%m-%d")

    # ladder local curvature (rung-1 and rung+1 present in the same ladder); descriptive only
    con = con.sort_values(["sport", "event_id", "rung"]).reset_index(drop=True)
    curv = np.full(len(con), np.nan)
    for _, idx in con.groupby(["sport", "event_id"], sort=False).groups.items():
        idx = np.asarray(list(idx))
        r = con.loc[idx, "rung"].to_numpy(float)
        l = con.loc[idx, "logit_p"].to_numpy(float)
        m = {float(rr): ll for rr, ll in zip(r, l)}
        for i, rr in zip(idx, r):
            lo = m.get(float(rr) - 1.0)
            hi = m.get(float(rr) + 1.0)
            if lo is not None and hi is not None:
                curv[i] = lo - 2.0 * m[float(rr)] + hi
    con["ladder_curv"] = curv

    # main_rung = rung closest to even probability; tie-break smaller |rung|, then smaller rung
    kk = con[["sport", "event_id", "rung", "p_raw"]].copy()
    kk["ad"] = (kk["p_raw"] - 0.5).abs()
    kk["ar"] = kk["rung"].abs()
    kk = kk.sort_values(["sport", "event_id", "ad", "ar", "rung"])
    mn = kk.groupby(["sport", "event_id"], as_index=False).head(1)[
        ["sport", "event_id", "rung"]].rename(columns={"rung": "main_rung"})
    con = con.merge(mn, on=["sport", "event_id"], how="left")
    con["rung_distance"] = (con["rung"] - con["main_rung"]).abs()
    con["is_whole_rung"] = (np.abs(con["rung"] - np.round(con["rung"])) < 1e-6).astype(int)

    cols = ["sport", "event_id", "home_team", "away_team", "pt_date", "utc_date",
            "commence_time", "rung", "p_raw", "n_books", "disp", "overround_mean",
            "ladder_len", "logit_sq", "main_rung", "rung_distance", "is_whole_rung",
            "ladder_curv", "logit_p"]
    panel = con[cols].sort_values(["sport", "event_id", "rung"]).reset_index(drop=True)
    return panel, meta_in, n_pairs


def match_coverage(panel, ident):
    idt = ident.copy()
    sched_names = set(idt["home"].dropna().astype(str)) | set(idt["away"].dropna().astype(str))
    mapper = build_team_mapper(sched_names)
    by_pair = defaultdict(list)
    for r in idt.itertuples(index=False):
        by_pair[(str(r.home), str(r.away))].append((str(r.date), str(r.utc_date), str(r.gid)))
    ev = panel.drop_duplicates(["sport", "event_id"]).copy()
    matched = unmatched = ambiguous = unmapped = 0
    unmapped_names = set()
    unmatched_sample = []
    for r in ev.itertuples(index=False):
        try:
            hk = mapper(str(r.home_team))
            ak = mapper(str(r.away_team))
        except Exception:
            hk = ak = None
        if hk is None or ak is None:
            unmapped += 1
            unmapped_names.add(str(r.home_team))
            unmapped_names.add(str(r.away_team))
            continue
        d0 = date.fromisoformat(str(r.pt_date))
        du = date.fromisoformat(str(r.utc_date))
        cands = []
        for gd, gdu, gid in by_pair.get((hk, ak), []):
            dp = abs((date.fromisoformat(gd) - d0).days)
            dc = abs((date.fromisoformat(gdu) - du).days)
            if min(dp, dc) <= 1:
                cands.append((min(dp, dc), dp, dc, gd, gid))
        if not cands:
            unmatched += 1
            if len(unmatched_sample) < 25:
                unmatched_sample.append({"event_id": str(r.event_id), "pt_date": str(r.pt_date),
                                         "home": hk, "away": ak,
                                         "home_name": str(r.home_team),
                                         "away_name": str(r.away_team)})
            continue
        cands.sort()
        best = cands[0]
        ties = [c for c in cands if c[:4] == best[:4] and c[4] != best[4]]
        if ties:
            ambiguous += 1
            continue
        matched += 1
    return {
        "identity_rows": int(len(idt)),
        "events_in_panel": int(len(ev)),
        "matched": int(matched), "unmatched": int(unmatched),
        "ambiguous": int(ambiguous), "unmapped_team_events": int(unmapped),
        "matched_share": float(matched / max(len(ev), 1)),
        "unmapped_team_names_sample": sorted(unmapped_names)[:40],
        "unmatched_sample": unmatched_sample,
    }


def main():
    panel, meta_in, n_pairs = build_panel()
    ident = pd.read_parquet(IDENT)

    pt = panel["pt_date"].astype(str)
    dpt = pd.to_datetime(pt)
    panel["season"] = np.where(dpt.dt.month >= 8, dpt.dt.year, dpt.dt.year - 1).astype(int)
    folds = {
        "train1": panel["season"] == 2024,
        "test1": panel["season"] == 2025,
        "train2": panel["season"].isin([2024, 2025]),
        "test2": panel["season"] == 2026,
    }
    fold_buckets = {}
    for k, m in folds.items():
        sub = panel[m]
        fold_buckets[k] = {
            "rows": int(len(sub)),
            "events": int(sub.groupby(["sport", "event_id"]).ngroups),
            "disp_rows": int(sub["disp"].notna().sum()),
        }

    fac_cols = ["logit_p", "logit_sq", "rung", "n_books", "overround_mean", "ladder_len",
                "rung_distance", "is_whole_rung", "disp", "p_raw"]
    ff = {}
    for i, a in enumerate(fac_cols):
        for b in fac_cols[i + 1:]:
            sub = panel[[a, b]].dropna()
            ff[f"{a}~{b}"] = round(float(sub[a].corr(sub[b])), 6) if len(sub) > 2 else None

    meta = {
        "sample_id": SAMPLE_ID,
        "note": "outcome-free preflight; no scores, no y, no fit",
        "window_pt": [WIN_START, WIN_END],
        "input": meta_in,
        "book_pair_rows": int(n_pairs),
        "consensus_rungs": int(len(panel)),
        "events": int(panel.groupby(["sport", "event_id"]).ngroups),
        "pt_date_range": [str(pt.min()), str(pt.max())],
        "months_pt": {str(k): int(v) for k, v in pt.str[:7].value_counts().sort_index().items()},
        "seasons": {str(k): int(v) for k, v in panel["season"].value_counts().sort_index().items()},
        "factor_describe": {c: desc(panel[c]) for c in
                            ["p_raw", "logit_p", "logit_sq", "rung", "main_rung",
                             "rung_distance", "n_books", "disp", "overround_mean",
                             "ladder_len", "is_whole_rung", "ladder_curv"]},
        "whole_rung_share": float(panel["is_whole_rung"].mean()),
        "nbooks_dist": {str(k): int(v) for k, v in
                        panel["n_books"].value_counts().sort_index().items()},
        "disp_nonmissing_rows": int(panel["disp"].notna().sum()),
        "disp_nonmissing_events": int(panel[panel["disp"].notna()]
                                      .groupby(["sport", "event_id"]).ngroups),
        "ladder_curv_nonmissing_rows": int(panel["ladder_curv"].notna().sum()),
        "rung_distance_counts": {str(k): int(v) for k, v in
                                 panel["rung_distance"].value_counts().sort_index().head(30).items()},
        "fold_buckets": fold_buckets,
        "factor_factor_corr": ff,
    }
    meta["match_coverage_outcome_free"] = match_coverage(panel, ident)
    panel = panel.drop(columns=["season"])
    panel.to_parquet(OUT / "panel_620.parquet", index=False)
    (OUT / "preflight_620.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps(meta, indent=2)[:16000], flush=True)


if __name__ == "__main__":
    main()
