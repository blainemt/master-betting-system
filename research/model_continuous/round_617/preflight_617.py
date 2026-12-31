#!/usr/bin/env python3
"""Round 617 outcome-free preflight.

Reads the fresh never-scored multi-season NBA + NHL `alternate_spreads`
closing-ladder extract (`AGENT37_INPUT_DIR/alt_spreads_617_extract.parquet`)
and ONLY the identity/date/team columns of the NBA/NHL outcomes
(`outcomes_identity_617.parquet`; NO scores). Computes NO scores, NO y, NO
outcome join, NO Brier/LL/ROI, NO fit.

Mechanics: per (sport, event_id, bookmaker) pair the home-team spread row at
point L with the away-team spread row at the opposite point -L (effective home
line L = point for `side == "home"` else -point); p_book = imp_home /
(imp_home + imp_away); per (sport, event_id, rung=L) take the consensus across
books (median p_book, nbooks, dispersion, mean overround); add outcome-free
ladder features (main_rung, rung_distance, is_whole_rung, ladder_len).

Writes `preflight_617.json` and the outcome-free rung-level panel
`panel_617.parquet` to AGENT37_OUTPUT_DIR.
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
EXTRACT = IN / "alt_spreads_617_extract.parquet"
IDENT = IN / "outcomes_identity_617.parquet"
if not EXTRACT.exists():
    EXTRACT = next(IN.rglob("alt_spreads_617_extract.parquet"))
if not IDENT.exists():
    IDENT = next(IN.rglob("outcomes_identity_617.parquet"))

WIN_START, WIN_END = "2024-09-01", "2026-09-01"
EPS = 1e-6

NBA_NAME2ABBR = {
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
NHL_TM = {'Anaheim Ducks': 'ANA', 'Boston Bruins': 'BOS', 'Buffalo Sabres': 'BUF',
          'Calgary Flames': 'CGY', 'Carolina Hurricanes': 'CAR', 'Chicago Blackhawks': 'CHI',
          'Colorado Avalanche': 'COL', 'Columbus Blue Jackets': 'CBJ', 'Dallas Stars': 'DAL',
          'Detroit Red Wings': 'DET', 'Edmonton Oilers': 'EDM', 'Florida Panthers': 'FLA',
          'Los Angeles Kings': 'LAK', 'Minnesota Wild': 'MIN', 'Montréal Canadiens': 'MTL',
          'Nashville Predators': 'NSH', 'New Jersey Devils': 'NJD', 'New York Islanders': 'NYI',
          'New York Rangers': 'NYR', 'Ottawa Senators': 'OTT', 'Philadelphia Flyers': 'PHI',
          'Pittsburgh Penguins': 'PIT', 'San Jose Sharks': 'SJS', 'Seattle Kraken': 'SEA',
          'St Louis Blues': 'STL', 'Tampa Bay Lightning': 'TBL', 'Toronto Maple Leafs': 'TOR',
          'Utah Mammoth': 'UTA', 'Utah Hockey Club': 'UTA', 'Vancouver Canucks': 'VAN',
          'Vegas Golden Knights': 'VGK', 'Washington Capitals': 'WSH', 'Winnipeg Jets': 'WPG'}
TEAM_MAP = {"nba": NBA_NAME2ABBR, "nhl": NHL_TM}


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
        "extract_books_by_sport": {
            str(k): sorted(g["bookmaker"].astype(str).unique().tolist())
            for k, g in d.groupby("sport")},
        "rows_by_sport": {str(k): int(v) for k, v in d.groupby("sport").size().items()},
        "events_by_sport": {str(k): int(v) for k, v in
                            d.groupby("sport")["event_id"].nunique().items()},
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

    # main_rung = rung closest to even probability; tie-break smaller |rung|, then smaller rung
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
    by_pair = defaultdict(list)
    for r in ident.itertuples(index=False):
        by_pair[(str(r.sport), str(r.home), str(r.away))].append((str(r.date), str(r.gid)))
    ev = panel.drop_duplicates(["sport", "event_id"]).copy()
    matched = unmatched = ambiguous = unmapped = 0
    per_sport = defaultdict(lambda: {"matched": 0, "unmatched": 0, "ambiguous": 0, "unmapped": 0})
    unmatched_sample = []
    matched_events = set()
    for r in ev.itertuples(index=False):
        sp = str(r.sport)
        mp = TEAM_MAP[sp]
        hk = mp.get(str(r.home_team))
        ak = mp.get(str(r.away_team))
        if hk is None or ak is None:
            unmapped += 1
            per_sport[sp]["unmapped"] += 1
            continue
        d_pt = date.fromisoformat(str(r.pt_date))
        d_utc = date.fromisoformat(str(r.utc_date))
        cands = []
        for gd, gid in by_pair.get((sp, hk, ak), []):
            dg = date.fromisoformat(gd)
            dp = abs((dg - d_pt).days)
            dc = abs((dg - d_utc).days)
            if min(dp, dc) <= 1:
                cands.append((min(dp, dc), dp, dc, gd, gid))
        if not cands:
            unmatched += 1
            per_sport[sp]["unmatched"] += 1
            if len(unmatched_sample) < 25:
                unmatched_sample.append({"sport": sp, "event_id": str(r.event_id),
                                         "pt_date": str(r.pt_date),
                                         "home": hk, "away": ak,
                                         "home_name": str(r.home_team),
                                         "away_name": str(r.away_team)})
            continue
        cands.sort()
        best = cands[0]
        ties = [c for c in cands if c[:4] == best[:4] and c[4] != best[4]]
        if ties:
            ambiguous += 1
            per_sport[sp]["ambiguous"] += 1
            continue
        matched += 1
        per_sport[sp]["matched"] += 1
        matched_events.add((sp, str(r.event_id)))
    return {
        "identity_rows": int(len(ident)),
        "events_in_panel": int(len(ev)),
        "matched": int(matched), "unmatched": int(unmatched),
        "ambiguous": int(ambiguous), "unmapped_team_events": int(unmapped),
        "matched_share": float(matched / max(len(ev), 1)),
        "by_sport": {k: v for k, v in sorted(per_sport.items())},
        "unmatched_sample": unmatched_sample,
    }


def main():
    panel, meta_in, n_pairs = build_panel()
    ident = pd.read_parquet(IDENT)

    pt = panel["pt_date"].astype(str)
    folds = {
        "train1": pt < "2025-09-01",
        "test1": (pt >= "2025-09-01") & (pt <= "2025-12-31"),
        "train2": pt < "2026-01-01",
        "test2": (pt >= "2026-01-01") & (pt < "2026-09-01"),
    }
    fold_buckets = {}
    for k, m in folds.items():
        sub = panel[m]
        fold_buckets[k] = {
            "rows": int(len(sub)),
            "events": int(sub.groupby(["sport", "event_id"]).ngroups),
            "disp_rows": int(sub["disp"].notna().sum()),
            "by_sport_rows": {str(s): int(v) for s, v in sub.groupby("sport").size().items()},
        }

    fac_cols = ["logit_p", "rung", "n_books", "overround_mean", "ladder_len",
                "rung_distance", "is_whole_rung", "disp", "p_raw"]
    ff = {}
    for i, a in enumerate(fac_cols):
        for b in fac_cols[i + 1:]:
            sub = panel[[a, b]].dropna()
            ff[f"{a}~{b}"] = round(float(sub[a].corr(sub[b])), 6) if len(sub) > 2 else None

    meta = {
        "sample_id": "oa_hist_alt_spreads_microstructure_multi_season_wf_2024_2026",
        "note": "outcome-free preflight; no scores, no y, no fit",
        "window_pt": [WIN_START, WIN_END],
        "input": meta_in,
        "book_pair_rows": int(n_pairs),
        "consensus_rungs": int(len(panel)),
        "events": int(panel.groupby(["sport", "event_id"]).ngroups),
        "events_by_sport": {str(k): int(v) for k, v in
                            panel.groupby("sport")["event_id"].nunique().items()},
        "rungs_by_sport": {str(k): int(v) for k, v in panel.groupby("sport").size().items()},
        "pt_date_range": [str(pt.min()), str(pt.max())],
        "months_pt": {str(k): int(v) for k, v in pt.str[:7].value_counts().sort_index().items()},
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
    panel.to_parquet(OUT / "panel_617.parquet", index=False)
    (OUT / "preflight_617.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps(meta, indent=2)[:16000], flush=True)


if __name__ == "__main__":
    main()
