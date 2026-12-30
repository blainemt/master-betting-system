#!/usr/bin/env python3
"""Round 600 outcome-free preflight.

Reads only the fresh never-scored NCAAB `game_snapshots` moneyline (`h2h`)
tape extract `AGENT37_INPUT_DIR/ncaab_h2h_extract.parquet` (or the
`sport=ncaab/` directory if present) plus outcome-free identity/date/status
columns from `games.parquet` (uploaded to AGENT37_INPUT_DIR/games.parquet) for
match-coverage metadata only. Computes NO outcomes, NO outcome join scores, NO
Brier/LL/ROI.

Builds the event-level closing moneyline consensus panel fields (p_close,
p_open, disp_close, overround_close, p_pin_close, move, move_abs, sharp_gap)
and an outcome-free coverage/match report. Writes only `preflight_600.json` to
AGENT37_OUTPUT_DIR.
"""
from __future__ import annotations

import glob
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
SRC = IN / "sport=ncaab"
EXTRACT = IN / "ncaab_h2h_extract.parquet"

EPS = 1e-6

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


def imp(p):
    p = pd.to_numeric(p, errors="coerce")
    return np.where(p < 0, -p / (100.0 - p), 100.0 / (p + 100.0))


def logit(p):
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
    files = sorted(glob.glob(str(SRC / "*.parquet")))
    if not files and EXTRACT.exists():
        files = [str(EXTRACT)]
    if not files:
        raise SystemExit(f"no parquet files under {SRC} or {EXTRACT}")
    parts = []
    rows_total = 0
    rows_h2h = 0
    for f in files:
        if "ncaab_h2h_extract" in f:
            d = pd.read_parquet(f)
            rows_total += int(len(d))
            rows_h2h += int(len(d))
        else:
            d = pd.read_parquet(f, columns=["snapshot_ts", "commence_time", "event_id",
                                            "home_team", "away_team", "bookmaker",
                                            "market", "outcome", "price"])
            rows_total += int(len(d))
            if len(d) == 0:
                continue
            d = d[d["market"].astype(str) == "h2h"].copy()
            rows_h2h += int(len(d))
        if len(d) == 0:
            continue
        d["snapshot_ts"] = pd.to_datetime(d["snapshot_ts"], utc=True, errors="coerce")
        d["commence_time"] = pd.to_datetime(d["commence_time"], utc=True, errors="coerce")
        d = d[d["snapshot_ts"].notna() & d["commence_time"].notna()]
        d = d[d["snapshot_ts"] < d["commence_time"]]
        if len(d) == 0:
            continue
        d["imp"] = imp(d["price"])
        d = d[np.isfinite(d["imp"]) & (d["imp"] > 0) & (d["imp"] < 1)]
        is_home = d["outcome"].astype(str) == d["home_team"].astype(str)
        is_away = d["outcome"].astype(str) == d["away_team"].astype(str)
        d = d[is_home | is_away].copy()
        if len(d) == 0:
            continue
        d["side"] = np.where(is_home & ~is_away, "Home", "Away")
        piv = d.pivot_table(
            index=["event_id", "bookmaker", "snapshot_ts", "home_team", "away_team", "commence_time"],
            columns="side", values="imp", aggfunc="mean").reset_index()
        if len(piv) == 0:
            continue
        need = ["Home", "Away"]
        if any(c not in piv.columns for c in need):
            continue
        piv = piv.dropna(subset=need)
        piv["p_home"] = piv["Home"] / (piv["Home"] + piv["Away"])
        piv["overround"] = piv["Home"] + piv["Away"] - 1.0
        parts.append(piv[["event_id", "bookmaker", "snapshot_ts", "home_team", "away_team",
                           "commence_time", "p_home", "overround"]])
    bk = pd.concat(parts, ignore_index=True)
    bk = bk[np.isfinite(bk["p_home"]) & (bk["p_home"] > 0) & (bk["p_home"] < 1)].copy()

    recs = []
    for (eid, ts), g in bk.groupby(["event_id", "snapshot_ts"], sort=False):
        n = int(g["bookmaker"].nunique())
        if n < 3:
            continue
        ph = g["p_home"].to_numpy(float)
        ov = g["overround"].to_numpy(float)
        pin_rows = g[g["bookmaker"].astype(str).str.lower() == "pinnacle"]
        recs.append({
            "event_id": eid, "snapshot_ts": ts,
            "home_team": g["home_team"].iloc[0], "away_team": g["away_team"].iloc[0],
            "commence_time": g["commence_time"].iloc[0],
            "p_med": float(np.median(ph)),
            "overround_med": float(np.median(ov)),
            "nbooks": n,
            "disp": float(np.std(ph, ddof=1)) if n >= 2 else np.nan,
            "p_pin": float(pin_rows["p_home"].iloc[0]) if len(pin_rows) else np.nan,
            "pin_present": bool(len(pin_rows) > 0),
        })
    q = pd.DataFrame(recs)
    if len(q) == 0:
        raise SystemExit("no qualifying >=3-book snapshots")
    q = q.sort_values(["event_id", "snapshot_ts"])

    n_snap_raw = bk.groupby("event_id")["snapshot_ts"].nunique().rename("n_snapshots_all_pre").reset_index()
    n_books_all = bk.groupby("event_id")["bookmaker"].nunique().rename("n_books_all").reset_index()
    n_qual = q.groupby("event_id").size().rename("n_snapshots_qual").reset_index()
    close = q.groupby("event_id").tail(1).copy()
    open_ = q.groupby("event_id").head(1).copy()

    ev = close.rename(columns={
        "snapshot_ts": "close_snapshot_ts", "p_med": "p_close",
        "overround_med": "overround_close", "disp": "disp_close",
        "nbooks": "nbooks_close", "p_pin": "p_pin_close",
        "pin_present": "pin_present_close"}).copy()
    op = open_[["event_id", "snapshot_ts", "p_med", "overround_med", "nbooks", "disp"]].rename(columns={
        "snapshot_ts": "open_snapshot_ts", "p_med": "p_open",
        "overround_med": "overround_open", "nbooks": "nbooks_open", "disp": "disp_open"}).copy()
    ev = ev.merge(op, on="event_id", how="left")
    ev = ev.merge(n_qual, on="event_id", how="left").merge(n_snap_raw, on="event_id", how="left").merge(
        n_books_all, on="event_id", how="left")
    ev["has_two_snapshots"] = ev["open_snapshot_ts"] < ev["close_snapshot_ts"]
    ev["quote_age_h"] = (ev["commence_time"] - ev["close_snapshot_ts"]).dt.total_seconds() / 3600.0
    two = ev["has_two_snapshots"]
    ev["move"] = np.where(two, logit(ev["p_close"]) - logit(ev["p_open"]), np.nan)
    ev["move_abs"] = np.abs(ev["move"])
    ev["sharp_gap"] = logit(ev["p_close"]) - logit(ev["p_pin_close"])
    ev["pt_date"] = ev["commence_time"].dt.tz_convert("America/Los_Angeles").dt.strftime("%Y-%m-%d")
    ev["utc_date"] = ev["commence_time"].dt.strftime("%Y-%m-%d")
    pt = pd.to_datetime(ev["pt_date"])
    ev["season"] = np.where(pt.dt.month >= 8, pt.dt.year, pt.dt.year - 1).astype(int)

    meta = {
        "files": len(files),
        "rows_total": rows_total,
        "rows_h2h_pregame": rows_h2h,
        "book_snapshot_rows": int(len(bk)),
        "events_close_ge3_books": int(len(ev)),
        "events_two_qual_snapshots": int(ev["has_two_snapshots"].sum()),
        "events_pin_present_close": int(ev["pin_present_close"].fillna(False).sum()),
        "events_overround_nonmissing": int(ev["overround_close"].notna().sum()),
        "events_disp_nonmissing": int(ev["disp_close"].notna().sum()),
        "months_pt": {str(k): int(v) for k, v in ev["pt_date"].str[:7].value_counts().sort_index().items()},
        "seasons": {str(k): int(v) for k, v in ev["season"].value_counts().sort_index().items()},
        "date_range_pt": [str(ev["pt_date"].min()), str(ev["pt_date"].max())],
        "nbooks_close": desc(ev["nbooks_close"]),
        "n_books_all": desc(ev["n_books_all"]),
        "n_snapshots_qual": desc(ev["n_snapshots_qual"]),
        "quote_age_h": desc(ev["quote_age_h"]),
        "p_close": desc(ev["p_close"]),
        "p_open": desc(ev["p_open"]),
        "overround_close": desc(ev["overround_close"]),
        "overround_open": desc(ev["overround_open"]),
        "disp_close": desc(ev["disp_close"]),
        "move_nonmissing": int(ev["move"].notna().sum()),
        "move": desc(ev["move"]),
        "move_abs": desc(ev["move_abs"]),
        "sharp_gap_nonmissing": int(ev["sharp_gap"].notna().sum()),
        "sharp_gap": desc(ev["sharp_gap"]),
        "pin_present_close_true": int(ev["pin_present_close"].fillna(False).sum()),
        "books": sorted(bk["bookmaker"].astype(str).unique().tolist()),
        "n_books": int(bk["bookmaker"].nunique()),
    }
    return ev, meta


def match_coverage(ev):
    """Outcome-free team/date/status match coverage against games.parquet.
    Reads only identity/date/status columns; NO scores."""
    g = pd.read_parquet(IN / "games.parquet", columns=[
        "game_id", "season", "start_utc", "state", "final",
        "home_name", "home_display", "home_abbr", "away_name", "away_display", "away_abbr"])
    g["gid"] = g["game_id"].astype(str)
    g["gd"] = pd.to_datetime(g["start_utc"], utc=True).dt.tz_convert(
        "America/Los_Angeles").dt.strftime("%Y-%m-%d")
    sc = g[g["season"].isin([2025, 2027])].copy()
    sc = sc[(sc["state"] == "post") & (sc["final"] == True)]
    by_date = defaultdict(list)
    for r in sc.itertuples(index=False):
        ht = [tokens(r.home_name), tokens(r.home_display)]
        at = [tokens(r.away_name), tokens(r.away_display)]
        by_date[r.gd].append((str(r.game_id), r.gd, ht, at))
    matched = 0
    unmatched = 0
    ambiguous = 0
    per_season = defaultdict(lambda: {"matched": 0, "unmatched": 0, "ambiguous": 0})
    unmatched_sample = []
    ambiguous_sample = []
    for r in ev.itertuples(index=False):
        th = tokens(r.home_team)
        ta = tokens(r.away_team)
        d0 = date.fromisoformat(r.pt_date)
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
                    s = max(sc_or, sc_re)
                    dpt = abs((date.fromisoformat(gd) - d0).days)
                    dut = abs((date.fromisoformat(gd) - date.fromisoformat(r.utc_date)).days)
                    cands.append((s, min(dpt, dut), dpt, dut, gid))
        season_key = str(int(r.season))
        if not cands:
            unmatched += 1
            per_season[season_key]["unmatched"] += 1
            if len(unmatched_sample) < 15:
                unmatched_sample.append({"event_id": str(r.event_id), "pt_date": str(r.pt_date),
                                         "home": str(r.home_team), "away": str(r.away_team)})
            continue
        cands.sort(key=lambda t: (-t[0], t[1], t[2], t[3], t[4]))
        best = cands[0]
        ties = [c for c in cands if c[0] == best[0] and c[1] == best[1] and c[2] == best[2]
                and c[3] == best[3] and c[4] != best[4]]
        if ties:
            ambiguous += 1
            per_season[season_key]["ambiguous"] += 1
            if len(ambiguous_sample) < 15:
                ambiguous_sample.append({"event_id": str(r.event_id), "pt_date": str(r.pt_date),
                                         "home": str(r.home_team), "away": str(r.away_team),
                                         "gids": [c[4] for c in [best] + ties]})
            continue
        matched += 1
        per_season[season_key]["matched"] += 1
    return {
        "games_post_final_rows_seasons_2025_2027": int(len(sc)),
        "events_in_panel": int(len(ev)),
        "matched": int(matched),
        "unmatched": int(unmatched),
        "ambiguous": int(ambiguous),
        "by_season": {k: v for k, v in sorted(per_season.items())},
        "unmatched_sample": unmatched_sample,
        "ambiguous_sample": ambiguous_sample,
    }


def main():
    ev, meta = build_panel()
    meta["match_coverage_outcome_free"] = match_coverage(ev)
    meta["sample_id"] = "oa_hist_ncaab_gamesnap_moneyline_wf_2025_2027"
    (OUT / "preflight_600.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps({k: v for k, v in meta.items() if k not in ("books",)}, indent=2)[:8000], flush=True)


if __name__ == "__main__":
    main()
