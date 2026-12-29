#!/usr/bin/env python3
"""Round 582: light read-only extraction of the 2026-27 sharp bookmaker tape's
college alternate game-line rungs (NCAAB + NCAAF alternate_spreads +
alternate_totals, close snapshot per event) joined to final scores.

NCAAB finals: data/cbb/scoreboard_YYYYMMDD.json (completed events, ESPN).
NCAAF finals: data/raw/cfb/scoreboard/*.json (completed events, ESPN; latest
snapshot per event, conflict-checked).

Writes only research/model_continuous/round_582/college_game_ladder_panel_582.csv
and extract_meta.json. No model fit, no bootstrap (CoS-108)."""
from __future__ import annotations

import glob
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from difflib import get_close_matches

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
TAPE = ROOT / "research/runpod_gpu/batch14_build/data/sharp_event_odds.parquet"

MARKETS = ["alternate_spreads", "alternate_totals"]
SPORTS = ["ncaab", "ncaaf"]

# Explicit aliases for tape team names that do not fuzzy-match the ESPN names
# (identified in preflight, before any fit). All verified against the ESPN
# scoreboard displayName strings.
ALIAS = {
    "CSU Fullerton Titans": "Cal State Fullerton Titans",
    "UMKC Kangaroos": "Kansas City Roos",
    "IUPUI Jaguars": "IU Indianapolis Jaguars",
    "LIU Sharks": "Long Island University Sharks",
    "GW Revolutionaries": "George Washington Revolutionaries",
}

WORD_MAP = {
    "st": "state", "intl": "international", "mt": "mount", "ft": "fort",
    "n": "northern", "s": "southern", "e": "eastern", "w": "western",
    "cal": "california", "se": "southeast", "ne": "northeast",
    "nw": "northwest", "sw": "southwest",
}


def norm_team(s):
    s = str(s).lower()
    for a, b in (("'", ""), (".", ""), ("&", "and"), ("-", " "), ("(", " "), (")", " ")):
        s = s.replace(a, b)
    s = re.sub(r"\s+", " ", s).strip()
    return " ".join(WORD_MAP.get(w, w) for w in s.split())


def imp(p):
    p = pd.to_numeric(p, errors="coerce")
    return np.where(p < 0, -p / (100.0 - p), 100.0 / (p + 100.0))


def pt_date_of(series):
    return pd.to_datetime(series).dt.tz_convert("America/Los_Angeles").dt.strftime("%Y-%m-%d")


def us_date_of(series):
    return pd.to_datetime(series).dt.strftime("%Y-%m-%d")


def build_rungs():
    cols = ["sport", "kind", "snapshot_ts", "commence_time", "event_id", "home_team", "away_team",
            "bookmaker", "market", "outcome", "point", "price"]
    s = pq.read_table(TAPE, columns=cols).to_pandas()
    s = s[s.sport.isin(SPORTS) & s.market.isin(MARKETS) & (s.kind == "close")].copy()
    meta_kind = {f"{k[0]}:{k[1]}": int(v) for k, v in s.groupby(["sport", "kind"]).size().items()}
    s["imp"] = imp(s["price"])
    s = s[np.isfinite(s["imp"]) & (s["imp"] > 0) & (s["imp"] < 1)].copy()

    parts = []
    # spreads: home/away pair at opposite points
    sp = s[s.market == "alternate_spreads"].copy()
    sp = sp[sp.outcome.isin(sp.home_team) | sp.outcome.isin(sp.away_team)]
    sp["side"] = np.where(sp.outcome == sp.home_team, "Home", "Away")
    sp["rung"] = np.where(sp.outcome == sp.home_team, sp.point, -sp.point)
    # collapse any duplicate (event, book, rung, side) rows by mean implied prob
    spg = sp.groupby(["sport", "event_id", "bookmaker", "rung", "side"], as_index=False)["imp"].mean()
    piv = spg.pivot_table(index=["sport", "event_id", "bookmaker", "rung"], columns="side",
                          values="imp", aggfunc="mean").reset_index()
    piv = piv.dropna(subset=["Home", "Away"])
    piv["p"] = piv["Home"] / (piv["Home"] + piv["Away"])
    parts.append(piv[["sport", "event_id", "bookmaker", "rung", "p"]].assign(market="alternate_spreads"))

    # totals: Over/Under at same point
    to = s[s.market == "alternate_totals"].copy()
    to = to[to.outcome.isin(["Over", "Under"])].copy()
    to["rung"] = to.point.astype(float)
    tog = to.groupby(["sport", "event_id", "bookmaker", "rung", "outcome"], as_index=False)["imp"].mean()
    piv = tog.pivot_table(index=["sport", "event_id", "bookmaker", "rung"], columns="outcome",
                          values="imp", aggfunc="mean").reset_index()
    piv = piv.dropna(subset=["Over", "Under"])
    piv["p"] = piv["Over"] / (piv["Over"] + piv["Under"])
    parts.append(piv[["sport", "event_id", "bookmaker", "rung", "p"]].assign(market="alternate_totals"))

    bp = pd.concat(parts, ignore_index=True)
    meta_pair = {"book_pairs": int(len(bp)),
                 "by_sport_market": {f"{k[0]}:{k[1]}": int(v) for k, v in
                                     bp.groupby(["sport", "market"]).size().items()}}
    agg = bp.groupby(["sport", "event_id", "market", "rung"]).agg(
        p_raw=("p", "median"), nbooks=("bookmaker", "nunique"),
        disp=("p", lambda v: v.std(ddof=1) if len(v) >= 2 else np.nan)).reset_index()
    agg["integer_rung"] = (agg.rung % 1 == 0).astype(int)

    ev = s.groupby(["sport", "event_id"]).agg(
        commence_time=("commence_time", "first"), home_team=("home_team", "first"),
        away_team=("away_team", "first"), ladder_kind=("kind", "first")).reset_index()
    ev["pt_date"] = pt_date_of(ev.commence_time)
    ev["utc_date"] = us_date_of(ev.commence_time)
    agg = agg.merge(ev, on=["sport", "event_id"], how="left")
    agg["pt_date"] = pt_date_of(agg.commence_time)
    agg["utc_date"] = us_date_of(agg.commence_time)
    return agg, ev, meta_kind, meta_pair


def parse_espn_comp(comp):
    st = comp.get("status", {}).get("type", {})
    if not st.get("completed"):
        return None
    teams = {}
    for c in comp.get("competitors", []):
        t = c.get("team", {})
        teams[c.get("homeAway")] = (t.get("displayName"), c.get("score"))
    home = teams.get("home", (None, None))
    away = teams.get("away", (None, None))
    if not home[0] or not away[0] or home[1] in (None, "") or away[1] in (None, ""):
        return None
    try:
        hs, as_ = float(home[1]), float(away[1])
    except (TypeError, ValueError):
        return None
    return home[0], hs, away[0], as_


def load_ncaab_sources():
    rows = []
    files = sorted(glob.glob(str(ROOT / "data/cbb/scoreboard_*.json")))
    for f in files:
        try:
            d = json.load(open(f))
        except Exception:
            continue
        for e in d.get("events", []):
            comps = e.get("competitions") or []
            if not comps:
                continue
            r = parse_espn_comp(comps[0])
            if not r:
                continue
            home, hs, away, as_ = r
            rows.append(dict(gid=str(e.get("id")), date=str(e.get("date", ""))[:10],
                             home=home, hs=hs, away=away, as_=as_, src="cbb_scoreboard"))
    return pd.DataFrame(rows)


def load_ncaaf_sources():
    rows = []
    files = [f for f in glob.glob(str(ROOT / "data/raw/cfb/scoreboard/*.json"))
             if "receipt" not in f and not f.endswith(".tmp")]
    for f in sorted(files):
        try:
            d = json.load(open(f))
        except Exception:
            continue
        for e in d.get("events", []):
            comps = e.get("competitions") or []
            if not comps:
                continue
            r = parse_espn_comp(comps[0])
            if not r:
                continue
            home, hs, away, as_ = r
            rows.append(dict(gid=str(e.get("id")), date=str(e.get("date", ""))[:10],
                             home=home, hs=hs, away=away, as_=as_, src="cfb_scoreboard"))
    return pd.DataFrame(rows)


def resolve_names(ev, src):
    src_names = sorted(set(src.home.dropna()) | set(src.away.dropna()))
    sb_norm = {}
    for n in src_names:
        sb_norm.setdefault(norm_team(n), n)
    tape_names = sorted(set(ev.home_team.dropna()) | set(ev.away_team.dropna()))
    resolved = {}
    auto = {}
    unresolved = []
    for x in tape_names:
        n = norm_team(x)
        if n in sb_norm:
            resolved[x] = sb_norm[n]
            continue
        if x in ALIAS:
            resolved[x] = ALIAS[x]
            continue
        cand = get_close_matches(n, list(sb_norm.keys()), n=1, cutoff=0.72)
        if cand:
            resolved[x] = sb_norm[cand[0]]
            auto[x] = sb_norm[cand[0]]
        else:
            unresolved.append(x)
    return resolved, auto, unresolved, src_names


def match_events(ev, src):
    ev = ev.copy()
    resolved, auto, unresolved, src_names = resolve_names(ev, src)
    ev["hk"] = ev.home_team.map(resolved)
    ev["ak"] = ev.away_team.map(resolved)

    conflict_gids = []
    games = []
    for gid, grp in src.groupby("gid", sort=True):
        pairs = grp[["hs", "as_"]].drop_duplicates()
        if len(pairs) > 1:
            conflict_gids.append(str(gid))
            continue
        r = grp.sort_values(["date", "src"]).iloc[0]
        games.append(dict(gid=str(gid), date=str(r.date)[:10], home=r.home, hs=float(r.hs),
                          away=r.away, as_=float(r.as_), src=r.src, n_src=int(grp.src.nunique())))
    games = pd.DataFrame(games, columns=["gid", "date", "home", "hs", "away", "as_", "src", "n_src"])

    # Register both orientations: neutral-site games can have the tape home team
    # listed as the ESPN away team (verified pre-fit on 16 NCAAB + 1 NCAAF games).
    # Scores are oriented to the tape home/away names.
    orient = []
    for r in games.itertuples():
        orient.append(dict(gid=r.gid, date=r.date, home=r.home, hs=float(r.hs),
                           away=r.away, as_=float(r.as_), src=r.src, n_src=int(r.n_src),
                           hk=r.home, ak=r.away, orient="same"))
        orient.append(dict(gid=r.gid, date=r.date, home=r.away, hs=float(r.as_),
                           away=r.home, as_=float(r.hs), src=r.src, n_src=int(r.n_src),
                           hk=r.away, ak=r.home, orient="reversed"))
    og = pd.DataFrame(orient)
    by_pair = {}
    for (h, a), grp in og.groupby(["hk", "ak"]):
        by_pair[(h, a)] = grp

    out = []
    rep = {"events": int(len(ev)), "matched": 0, "unmatched": [], "ambiguous": [],
           "src_used": {}, "orient_used": {}, "game_id_score_conflicts": conflict_gids,
           "tape_names": int(len(resolved) + len(unresolved)),
           "resolved_auto_aliases": auto, "unresolved_names": unresolved,
           "manual_aliases_used": {k: v for k, v in resolved.items()
                                   if k in ALIAS and k in set(ev.home_team) | set(ev.away_team)}}
    for r in ev.itertuples():
        grp = by_pair.get((r.hk, r.ak))
        if grp is None or len(grp) == 0:
            rep["unmatched"].append({"event_id": r.event_id, "pt_date": r.pt_date,
                                     "home": r.home_team, "away": r.away_team, "why": "no_team_pair"})
            continue
        pool = grp.copy()
        pool["d_pt"] = (pd.to_datetime(pool.date) - pd.to_datetime(r.pt_date)).abs().dt.days
        pool["d_utc"] = (pd.to_datetime(pool.date) - pd.to_datetime(r.utc_date)).abs().dt.days
        pool["d_min"] = pool[["d_pt", "d_utc"]].min(axis=1)
        pool = pool[pool.d_min <= 1]
        if len(pool) == 0:
            rep["unmatched"].append({"event_id": r.event_id, "pt_date": r.pt_date,
                                     "home": r.home_team, "away": r.away_team,
                                     "why": "no_date_within_1d"})
            continue
        # ambiguous if more than one distinct game id survives in the 1-day window
        if pool.gid.nunique() > 1:
            rep["ambiguous"].append({"event_id": r.event_id, "pt_date": r.pt_date,
                                     "home": r.home_team, "away": r.away_team,
                                     "gids": sorted(pool.gid.unique().tolist())[:5]})
        best = pool.sort_values(["d_pt", "d_utc", "date", "gid", "orient"]).iloc[0]
        rep["matched"] += 1
        rep["src_used"][best.src] = rep["src_used"].get(best.src, 0) + 1
        rep["orient_used"][best.orient] = rep["orient_used"].get(best.orient, 0) + 1
        out.append(dict(event_id=r.event_id, hs=float(best.hs), as_=float(best.as_),
                        match_gid=str(best.gid), match_date=str(best.date), match_src=best.src,
                        match_orient=str(best.orient),
                        n_games_in_window=int(pool.gid.nunique()), n_src=int(best.n_src)))
    return pd.DataFrame(out), rep


def main():
    agg, ev, meta_kind, meta_pair = build_rungs()
    meta = {
        "rung_rows_total": int(len(agg)),
        "rung_rows_by_sport_market": {f"{k[0]}:{k[1]}": int(v) for k, v in
                                      agg.groupby(["sport", "market"]).size().items()},
        "events_by_sport": {k: int(v) for k, v in ev.groupby("sport").size().items()},
        "events_by_sport_ptdate": {f"{k[0]}:{k[1]}": int(v) for k, v in
                                   ev.groupby(["sport", "pt_date"]).size().items()},
        "raw_rows_by_sport_kind": meta_kind,
        "book_pairs": meta_pair,
    }

    outcome_parts = []
    match_reports = {}
    ncaab_src = load_ncaab_sources()
    ncaaf_src = load_ncaaf_sources()
    meta["source_rows"] = {"ncaab": int(len(ncaab_src)), "ncaaf": int(len(ncaaf_src))}
    meta["source_games"] = {"ncaab": int(ncaab_src.gid.nunique()), "ncaaf": int(ncaaf_src.gid.nunique())}
    for sport, src in (("ncaab", ncaab_src), ("ncaaf", ncaaf_src)):
        e = ev[ev.sport == sport].copy()
        m, rep = match_events(e, src)
        match_reports[sport] = {k: (len(v) if isinstance(v, list) else v) for k, v in rep.items()}
        match_reports[sport]["unmatched_list_sample"] = rep["unmatched"][:20]
        match_reports[sport]["ambiguous_list"] = rep["ambiguous"][:10]
        match_reports[sport]["game_id_score_conflicts"] = rep["game_id_score_conflicts"][:10]
        match_reports[sport]["n_multi_game_windows"] = int((m["n_games_in_window"] > 1).sum()) if len(m) else 0
        if len(m):
            m["sport"] = sport
            outcome_parts.append(m)
    outcomes = pd.concat(outcome_parts, ignore_index=True)
    meta["outcome_match"] = match_reports

    p = agg.merge(outcomes, on=["sport", "event_id"], how="inner")
    meta["events_with_outcome"] = int(p.groupby(["sport", "event_id"]).ngroups)
    meta["rung_rows_with_outcome_before_push"] = int(len(p))

    is_total = p.market == "alternate_totals"
    total_pts = p.hs + p.as_
    margin = p.hs - p.as_
    y = np.where(is_total, (total_pts > p.rung).astype(float), ((margin + p.rung) > 0).astype(float))
    push = np.where(is_total, total_pts == p.rung, (margin + p.rung) == 0)
    p["push"] = push.astype(int)
    p["y"] = y
    meta["push_rows_by_sport_market"] = {f"{k[0]}:{k[1]}": int(v) for k, v in
                                         p[p.push == 1].groupby(["sport", "market"]).size().items()}
    meta["push_rows_total"] = int(p.push.sum())
    p = p[p.push == 0].copy()

    p = p[np.isfinite(p.p_raw) & (p.p_raw > 0) & (p.p_raw < 1)].copy()
    p.to_csv(ROUND / "college_game_ladder_panel_582.csv", index=False)

    meta["panel_rows"] = int(len(p))
    meta["panel_events"] = int(p.groupby(["sport", "event_id"]).ngroups)
    meta["rows_by_sport_market"] = {f"{k[0]}:{k[1]}": int(v) for k, v in
                                    p.groupby(["sport", "market"]).size().items()}
    meta["events_by_sport"] = {k: int(v) for k, v in p.groupby("sport").event_id.nunique().items()}
    meta["rows_by_sport_ptdate"] = {f"{k[0]}:{k[1]}": int(v) for k, v in
                                    p.groupby(["sport", "pt_date"]).size().items()}
    meta["events_by_sport_ptdate"] = {f"{k[0]}:{k[1]}": int(v) for k, v in
                                      p.drop_duplicates(["sport", "event_id"]).groupby(
                                          ["sport", "pt_date"]).size().items()}
    meta["pt_date_range"] = {"min": str(p.pt_date.min()), "max": str(p.pt_date.max())}
    meta["nbooks_stats"] = {
        "n": int(p.nbooks.notna().sum()),
        "single_book_rows": int((p.nbooks == 1).sum()),
        "single_book_share": float((p.nbooks == 1).mean()),
        "median": float(p.nbooks.median()),
        "mean": float(p.nbooks.mean()),
    }
    meta["disp_stats"] = p.disp.describe().to_dict()
    meta["p_raw_stats"] = p.p_raw.describe().to_dict()
    meta["rung_stats"] = p.rung.describe().to_dict()
    meta["means"] = {f"{k[0]}:{k[1]}": float(v) for k, v in
                     p.groupby(["sport", "market"]).p_raw.mean().items()}
    meta["mean_y"] = {f"{k[0]}:{k[1]}": float(v) for k, v in
                      p.groupby(["sport", "market"]).y.mean().items()}
    (ROUND / "extract_meta.json").write_text(json.dumps(meta, indent=2, default=str))
    print(json.dumps({k: meta[k] for k in (
        "rung_rows_total", "events_by_sport", "panel_rows", "panel_events",
        "rows_by_sport_market", "outcome_match", "push_rows_total",
        "rows_by_sport_ptdate", "nbooks_stats")}, indent=2, default=str)[:6000])


if __name__ == "__main__":
    main()
