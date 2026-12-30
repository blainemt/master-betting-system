#!/usr/bin/env python3
"""Round 594 outcome-free preflight: fresh NCAAB `alternate_totals` close
ladders from data/odds_api_historical (never scored by model_continuous before;
round 590 tested NBA/NFL/NHL alternate_totals on this source and left NCAAB as
an explicit lead).

Streams each sport=ncaab kind=close_alts parquet file one at a time (light
read-only local I/O), keeps only `market == "alternate_totals"` rows with
pt_date in [2024-09-01, 2026-09-01), devigs each book's Over/Under pair at a
point, and builds the consensus rung table + ladder features. Also runs the
metadata-only event-name/date match coverage against `data/cbb/games.parquet`
(NO score columns read, NO outcome join, NO fit).

Writes: research/model_continuous/round_594/pre_consensus_594.csv
        research/model_continuous/round_594/preflight_594.json
"""
from __future__ import annotations

import glob
import json
import re
import time
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
SRC_ROOT = ROOT / "data/odds_api_historical/event_odds"
GAMES = ROOT / "data/cbb/games.parquet"
WIN_START, WIN_END = "2024-09-01", "2026-09-01"
COLS = ["event_id", "snapshot_ts", "commence_time", "home_team", "away_team",
        "bookmaker", "market", "outcome", "point", "price"]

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


def imp(price):
    p = pd.to_numeric(price, errors="coerce")
    out = np.where(p < 0, -p / (100.0 - p), 100.0 / (p + 100.0))
    return out


def logit_np(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1.0 - 1e-6)
    return np.log(p / (1.0 - p))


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


def load_game_meta():
    """Metadata ONLY: no score columns read."""
    g = pd.read_parquet(GAMES, columns=["game_id", "season", "start_utc",
                                        "home_name", "home_display",
                                        "away_name", "away_display"])
    g = g[g["season"].isin([2025, 2026])].copy()
    g["gd"] = pd.to_datetime(g["start_utc"], utc=True).dt.tz_convert(
        "America/Los_Angeles").dt.strftime("%Y-%m-%d")
    g = g[g["gd"].between("2024-09-01", "2026-08-31")].copy()
    by_date = defaultdict(list)
    for r in g.itertuples(index=False):
        ht = [tokens(r.home_name), tokens(r.home_display)]
        at = [tokens(r.away_name), tokens(r.away_display)]
        by_date[r.gd].append((str(r.game_id), r.gd, ht, at))
    return by_date, len(g)


def match_event(home_team, away_team, pt_date, utc_date, by_date):
    th = tokens(home_team)
    ta = tokens(away_team)
    d0 = date.fromisoformat(pt_date)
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
                dut = abs((date.fromisoformat(gd) - date.fromisoformat(utc_date)).days)
                cands.append((sc, min(dpt, dut), dpt, dut, "oriented" if sc_or >= sc_re else "reversed", gid, gd))
    if not cands:
        return None, 0
    cands.sort(key=lambda t: (-t[0], t[1], t[2], t[3], t[5]))
    best = cands[0]
    ties = [c for c in cands if c[0] == best[0] and c[1] == best[1] and c[2] == best[2]
            and c[3] == best[3] and c[5] != best[5]]
    if ties:
        return None, len(ties)
    return best, 0


def build_panel():
    files = sorted(glob.glob(str(SRC_ROOT / "sport=ncaab" / "kind=close_alts" / "*.parquet")))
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
        piv["commence_time"] = str(d["commence_time"].iloc[0])
        piv["home_team"] = d["home_team"].iloc[0]
        piv["away_team"] = d["away_team"].iloc[0]
        piv["pt_date"] = pt_date
        parts.append(piv[["event_id", "commence_time", "home_team", "away_team",
                          "pt_date", "bookmaker", "point", "p_book", "overround"]])
    bp = pd.concat(parts, ignore_index=True)
    del parts
    meta = {
        "files": int(n_files), "files_in_window": int(n_files_in_window),
        "files_no_totals": int(n_files_no_totals), "files_multi_event": int(n_files_multi_event),
        "files_bad": int(n_files_bad), "raw_totals_rows_seen": int(n_raw_totals_rows),
        "book_pair_rows_in_window": int(len(bp)),
        "events_in_window": int(bp.groupby("event_id").ngroups),
    }
    agg = bp.groupby(["event_id", "point"]).agg(
        p_raw=("p_book", "median"),
        nbooks=("bookmaker", "nunique"),
        disp=("p_book", lambda v: v.std(ddof=1) if len(v) >= 2 else np.nan),
        overround_mean=("overround", "mean"),
    ).reset_index()
    ev = bp.groupby("event_id").agg(
        commence_time=("commence_time", "first"), home_team=("home_team", "first"),
        away_team=("away_team", "first"), pt_date=("pt_date", "first")).reset_index()
    agg = agg.merge(ev, on="event_id", how="left")
    agg = agg.rename(columns={"point": "rung"})
    agg["ladder_len"] = agg.groupby("event_id")["rung"].transform("size")
    agg = agg.sort_values(["event_id", "rung"]).reset_index(drop=True)
    agg["_l"] = logit_np(agg["p_raw"].to_numpy(float))
    curv = np.full(len(agg), np.nan)
    for _, idx in agg.groupby("event_id", sort=False).groups.items():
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
    meta["consensus_events"] = int(agg["event_id"].nunique())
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
    d, meta_src = build_panel()
    d.to_csv(ROUND / "pre_consensus_594.csv", index=False)

    # outcome-free metadata match coverage (no scores)
    by_date, n_games_meta = load_game_meta()
    ev = d.drop_duplicates("event_id")[["event_id", "commence_time", "home_team",
                                        "away_team", "pt_date"]].copy()
    ev["utc_date"] = pd.to_datetime(ev["commence_time"], utc=True).dt.strftime("%Y-%m-%d")
    matched = 0
    unmatched = []
    ambiguous = []
    orientations = {"oriented": 0, "reversed": 0}
    days_dist = {"0": 0, "1": 0}
    for r in ev.itertuples(index=False):
        best, nties = match_event(r.home_team, r.away_team, r.pt_date, r.utc_date, by_date)
        if nties:
            ambiguous.append({"event_id": r.event_id, "home": r.home_team,
                              "away": r.away_team, "pt_date": r.pt_date})
        elif best is None:
            unmatched.append({"event_id": r.event_id, "home": r.home_team,
                              "away": r.away_team, "pt_date": r.pt_date})
        else:
            matched += 1
            orientations[best[4]] += 1
            days_dist[str(int(best[1]))] = days_dist.get(str(int(best[1])), 0) + 1

    folds = {
        "fold1_train_lt_2024_12_01": d[d.pt_date < "2024-12-01"],
        "fold1_test_2024_12_01_15": d[(d.pt_date >= "2024-12-01") & (d.pt_date <= "2024-12-15")],
        "fold2_train_lt_2024_12_16": d[d.pt_date < "2024-12-16"],
        "fold2_test_2024_12_16_31": d[(d.pt_date >= "2024-12-16") & (d.pt_date <= "2024-12-31")],
    }
    meta = {
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S %Z"),
        "window_pt": [WIN_START, WIN_END],
        "source": "data/odds_api_historical/event_odds/sport=ncaab/kind=close_alts/*.parquet market=alternate_totals",
        "source_counts": meta_src,
        "consensus_rows_total": int(len(d)),
        "events_total": int(d["event_id"].nunique()),
        "date_range": [str(d.pt_date.min()), str(d.pt_date.max())],
        "rows_by_month": {str(k): int(v) for k, v in d.pt_date.str[:7].value_counts().sort_index().items()},
        "events_by_month": {str(k): int(v) for k, v in d.groupby(d.pt_date.str[:7]).event_id.nunique().items()},
        "factor_describe": {
            "p_raw": desc(d.p_raw), "rung": desc(d.rung), "nbooks": desc(d.nbooks),
            "disp": desc(d.disp), "ladder_len": desc(d.ladder_len),
            "ladder_curv": desc(d.ladder_curv), "logit_sq": desc(d.logit_sq),
            "overround_mean": desc(d.overround_mean),
        },
        "nonmissing": {
            "disp": int(d.disp.notna().sum()),
            "disp_events": int(d[d.disp.notna()].groupby("event_id").ngroups),
            "ladder_curv": int(d.ladder_curv.notna().sum()),
            "ladder_curv_events": int(d[d.ladder_curv.notna()].groupby("event_id").ngroups),
        },
        "nbooks_dist": {str(k): int(v) for k, v in d.nbooks.value_counts().sort_index().items()},
        "factor_corr_pairwise": {
            "disp_logit_sq": float(d.disp.corr(d.logit_sq)),
            "ladder_curv_logit_sq": float(d.ladder_curv.corr(d.logit_sq)),
            "ladder_curv_disp": float(d.ladder_curv.corr(d.disp)),
            "ladder_len_logit_sq": float(d.ladder_len.corr(d.logit_sq)),
            "rung_logit_sq": float(d.rung.corr(d.logit_sq)),
        },
        "p_raw_eq_05_rows": int((np.isclose(d.p_raw, 0.5)).sum()),
        "folds": {k: {"rows": int(len(v)), "events": int(v.event_id.nunique())}
                  for k, v in folds.items()},
        "metadata_only_event_match": {
            "games_meta_rows": int(n_games_meta),
            "events": int(len(ev)),
            "matched": int(matched),
            "unmatched": int(len(unmatched)),
            "ambiguous": int(len(ambiguous)),
            "unmatched_sample": unmatched[:15],
            "ambiguous_sample": ambiguous[:10],
            "orientation": orientations,
            "date_distance": days_dist,
        },
        "seconds_total": round(time.time() - t0, 1),
    }
    (ROUND / "preflight_594.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps({k: meta[k] for k in (
        "source_counts", "consensus_rows_total", "events_total", "date_range",
        "rows_by_month", "events_by_month", "nonmissing", "nbooks_dist",
        "factor_corr_pairwise", "folds", "metadata_only_event_match")}, indent=2))


if __name__ == "__main__":
    main()
