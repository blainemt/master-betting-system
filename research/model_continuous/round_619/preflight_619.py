#!/usr/bin/env python3
"""Round 619 outcome-free preflight.

Reads the fresh never-scored multi-season NCAAB `alternate_spreads`
closing-ladder extract (`AGENT37_INPUT_DIR/alt_spreads_619_extract.parquet`)
and ONLY the identity/date/team columns of the NCAAB outcomes
(`outcomes_identity_619.parquet`; NO scores). Computes NO scores, NO y, NO
outcome join, NO Brier/LL/ROI, NO fit.

Mechanics (same as rounds 617/618): per (event_id, bookmaker) pair the
home-team spread row at point L with the away-team spread row at the opposite
point -L (effective home line L = point for `side == "home"` else -point);
p_book = imp_home / (imp_home + imp_away); per (event_id, rung=L) take the
consensus across books (median p_book, nbooks, dispersion, mean overround);
add outcome-free ladder features (main_rung, rung_distance, is_whole_rung,
ladder_len). Match coverage uses the round 601 NCAAB token-set team matcher
over a +/-1 day window (no scores read).

Writes `preflight_619.json` and the outcome-free rung-level panel
`panel_619.parquet` to AGENT37_OUTPUT_DIR.
"""
from __future__ import annotations

import json
import os
import re
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

IN = Path(os.environ.get("AGENT37_INPUT_DIR", "."))
OUT = Path(os.environ.get("AGENT37_OUTPUT_DIR", "./out"))
OUT.mkdir(parents=True, exist_ok=True)
EXTRACT = IN / "alt_spreads_619_extract.parquet"
IDENT = IN / "outcomes_identity_619.parquet"
if not EXTRACT.exists():
    EXTRACT = next(IN.rglob("alt_spreads_619_extract.parquet"))
if not IDENT.exists():
    IDENT = next(IN.rglob("outcomes_identity_619.parquet"))

WIN_START, WIN_END = "2024-08-01", "2027-01-01"
EPS = 1e-6
SAMPLE_ID = "oa_hist_ncaab_alt_spreads_microstructure_wf_2025_2027"

ABBR = {
    "st": "state", "univ": "university", "intl": "international",
    "cal": "california", "csu": "cal state", "fiu": "florida international",
    "gw": "george washington", "sfsu": "san francisco state",
    "sbu": "st bonaventure", "ut": "texas", "utsa": "texas san antonio",
    "unlv": "nevada las vegas", "umbc": "maryland baltimore county",
    "uic": "illinois chicago", "siu": "southern illinois",
    "smiss": "southern mississippi", "umkc": "kansas city",
    "pitt": "pittsburgh",
}
STOP = {"at", "vs", "and", "of", "the"}


def tokens(x):
    x = str(x).lower().replace("&", " and ").replace("&amp;", " and ")
    x = x.replace("'", "").replace(".", " ").replace("-", " ")
    x = re.sub(r"[^a-z0-9 ]", " ", x)
    x = x.replace("ole miss", "mississippi")
    flat = []
    for t in x.split():
        t = ABBR.get(t, t)
        flat.extend(t.split())
    return [t for t in flat if t and t not in STOP]


def tscore(ta, tb):
    s = set(ta)
    t = set(tb)
    if not s or not t:
        return 0.0
    inter = len(s & t)
    if inter == 0:
        return 0.0
    return max(inter / min(len(s), len(t)), inter / len(s | t))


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
    d["L"] = np.where(d["side"].astype(str).to_numpy() == "home",
                      d["point"].to_numpy(float), -d["point"].to_numpy(float))
    keys = ["sport", "event_id", "home_team", "away_team", "pt_date",
            "commence_time", "bookmaker", "L"]
    grp = d.groupby(keys + ["side"], as_index=False)["imp"].mean()
    pv = grp.pivot_table(index=keys, columns="side", values="imp",
                         aggfunc="mean").reset_index()
    if "home" not in pv.columns or "away" not in pv.columns:
        raise SystemExit("missing paired sides")
    pv = pv.dropna(subset=["home", "away"])
    pv = pv[(pv["home"] > 0) & (pv["away"] > 0)].copy()
    pv["p_book"] = pv["home"] / (pv["home"] + pv["away"])
    pv["overround"] = pv["home"] + pv["away"] - 1.0
    n_pairs = int(len(pv))

    pv["p2"] = pv["p_book"] ** 2
    g = pv.groupby(["sport", "event_id", "home_team", "away_team", "pt_date",
                    "commence_time", "L"], as_index=False)
    agg = g.agg(
        p_raw=("p_book", "median"),
        n_books=("bookmaker", "nunique"),
        overround_mean=("overround", "mean"),
        sum_pb=("p_book", "sum"),
        sum_p2=("p2", "sum"),
    )
    agg["mean_pb"] = agg["sum_pb"] / agg["n_books"]
    num = (agg["sum_p2"] - agg["n_books"] * agg["mean_pb"] ** 2).clip(lower=0.0)
    agg["disp"] = np.where(agg["n_books"] >= 2,
                           np.sqrt(num / np.maximum(agg["n_books"] - 1, 1)), np.nan)
    agg = agg.drop(columns=["sum_pb", "sum_p2", "mean_pb"])
    agg = agg.rename(columns={"L": "rung"})
    agg = agg[(agg["p_raw"] > 0) & (agg["p_raw"] < 1)].copy()
    agg["logit_p"] = logit(agg["p_raw"].to_numpy(float))
    agg["ladder_len"] = agg.groupby(["sport", "event_id"])["rung"].transform("size")
    agg["utc_date"] = pd.to_datetime(agg["commence_time"], utc=True).dt.strftime("%Y-%m-%d")

    key = agg[["sport", "event_id", "rung", "p_raw"]].copy()
    key["ad"] = (key["p_raw"] - 0.5).abs()
    key["ar"] = key["rung"].abs()
    key = key.sort_values(["sport", "event_id", "ad", "ar", "rung"])
    main = key.groupby(["sport", "event_id"], as_index=False).head(1)[
        ["sport", "event_id", "rung"]].rename(columns={"rung": "main_rung"})
    agg = agg.merge(main, on=["sport", "event_id"], how="left")
    agg["rung_distance"] = (agg["rung"] - agg["main_rung"]).abs()
    agg["is_whole_rung"] = (np.abs(agg["rung"] - np.round(agg["rung"])) < 1e-6).astype(int)

    cols = ["sport", "event_id", "home_team", "away_team", "pt_date", "utc_date",
            "commence_time", "rung", "p_raw", "n_books", "disp", "overround_mean",
            "ladder_len", "main_rung", "rung_distance", "is_whole_rung", "logit_p"]
    panel = agg[cols].sort_values(["sport", "event_id", "rung"]).reset_index(drop=True)
    return panel, meta_in, n_pairs


def match_coverage(panel, ident):
    by_date = defaultdict(list)
    for r in ident.itertuples(index=False):
        ht = [tokens(r.home), tokens(r.home_display)]
        at = [tokens(r.away), tokens(r.away_display)]
        by_date[str(r.date)].append((str(r.gid), str(r.date), ht, at))
    ev = panel.drop_duplicates(["sport", "event_id"]).copy()
    matched = unmatched = ambiguous = 0
    unmatched_sample = []
    ambiguous_sample = []
    for r in ev.itertuples(index=False):
        th = tokens(r.home_team)
        ta = tokens(r.away_team)
        d0 = date.fromisoformat(str(r.pt_date))
        d_u = date.fromisoformat(str(r.utc_date))
        cands = []
        for k in (-1, 0, 1):
            dd = (d0 + timedelta(days=k)).isoformat()
            for gid, gd, hlist, alist in by_date.get(dd, []):
                sh = max(tscore(th, x) for x in hlist)
                sa = max(tscore(ta, x) for x in alist)
                so = max(tscore(th, x) for x in alist)
                sao = max(tscore(ta, x) for x in hlist)
                sc_or = min(sh, sa)
                sc_re = min(so, sao)
                if max(sc_or, sc_re) >= 0.5:
                    sc = max(sc_or, sc_re)
                    dpt = abs((date.fromisoformat(gd) - d0).days)
                    dut = abs((date.fromisoformat(gd) - d_u).days)
                    cands.append((sc, min(dpt, dut), dpt, dut,
                                  "oriented" if sc_or >= sc_re else "reversed",
                                  gid, gd))
        if not cands:
            unmatched += 1
            if len(unmatched_sample) < 25:
                unmatched_sample.append({"event_id": str(r.event_id),
                                         "pt_date": str(r.pt_date),
                                         "home": str(r.home_team),
                                         "away": str(r.away_team)})
            continue
        cands.sort(key=lambda t: (-t[0], t[1], t[2], t[3], t[5]))
        best = cands[0]
        ties = [c for c in cands if c[0] == best[0] and c[1] == best[1]
                and c[2] == best[2] and c[3] == best[3] and c[5] != best[5]]
        if ties:
            ambiguous += 1
            if len(ambiguous_sample) < 10:
                ambiguous_sample.append({"event_id": str(r.event_id),
                                         "pt_date": str(r.pt_date),
                                         "home": str(r.home_team),
                                         "away": str(r.away_team)})
            continue
        matched += 1
    return {
        "identity_rows": int(len(ident)),
        "events_in_panel": int(len(ev)),
        "matched": int(matched), "unmatched": int(unmatched),
        "ambiguous": int(ambiguous),
        "matched_share": float(matched / max(len(ev), 1)),
        "unmatched_sample": unmatched_sample,
        "ambiguous_sample": ambiguous_sample,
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
            "whole_rows": int(sub["is_whole_rung"].sum()),
        }

    fac_cols = ["logit_p", "rung", "n_books", "overround_mean", "ladder_len",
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
                            ["p_raw", "logit_p", "rung", "main_rung", "rung_distance",
                             "n_books", "disp", "overround_mean", "ladder_len",
                             "is_whole_rung"]},
        "whole_rung_share": float(panel["is_whole_rung"].mean()),
        "nbooks_dist": {str(k): int(v) for k, v in
                        panel["n_books"].value_counts().sort_index().items()},
        "disp_nonmissing_rows": int(panel["disp"].notna().sum()),
        "disp_nonmissing_events": int(panel[panel["disp"].notna()]
                                      .groupby(["sport", "event_id"]).ngroups),
        "rung_distance_counts": {str(k): int(v) for k, v in
                                 panel["rung_distance"].value_counts().sort_index().head(30).items()},
        "fold_buckets": fold_buckets,
        "factor_factor_corr": ff,
    }
    meta["match_coverage_outcome_free"] = match_coverage(panel, ident)
    panel = panel.drop(columns=["season"])
    panel.to_parquet(OUT / "panel_619.parquet", index=False)
    (OUT / "preflight_619.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps(meta, indent=2)[:16000], flush=True)


if __name__ == "__main__":
    main()
