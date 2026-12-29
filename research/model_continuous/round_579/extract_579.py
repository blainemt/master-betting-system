#!/usr/bin/env python3
"""Round 579: light read-only extraction of the 2026-27 sharp bookmaker tape's
alternate game-line rungs (NBA/NFL/NHL alternate_spreads + alternate_totals,
close ladder snapshot per event) joined to final scores.

Writes only research/model_continuous/round_579/game_ladder_panel_579.csv and
extract_meta.json. No model fit, no bootstrap (CoS-108)."""
from __future__ import annotations

import glob
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
TAPE = ROOT / "research/runpod_gpu/batch14_build/data/sharp_event_odds.parquet"
NBA_GAMES = ROOT / "research/runpod_gpu/batch14_build/data/nba_games.parquet"
NHL_GAMES = ROOT / "research/runpod_gpu/batch14_build/data/nhl_games.parquet"
NBA_SUMMARY = ROOT / "data/raw/nba_v2/summary"
GRADING = ROOT / "data/raw/grading"
NBA_BOX = ROOT / "data/raw/nba_box"
NFL_CSV = ROOT / "data/raw/nfl_games.csv"

MARKETS = ["alternate_spreads", "alternate_totals"]
SPORTS = ["nba", "nfl", "nhl"]

NFL_TM = {'Arizona Cardinals': 'ARI', 'Atlanta Falcons': 'ATL', 'Baltimore Ravens': 'BAL', 'Buffalo Bills': 'BUF',
          'Carolina Panthers': 'CAR', 'Chicago Bears': 'CHI', 'Cincinnati Bengals': 'CIN', 'Cleveland Browns': 'CLE',
          'Dallas Cowboys': 'DAL', 'Denver Broncos': 'DEN', 'Detroit Lions': 'DET', 'Green Bay Packers': 'GB',
          'Houston Texans': 'HOU', 'Indianapolis Colts': 'IND', 'Jacksonville Jaguars': 'JAX',
          'Kansas City Chiefs': 'KC', 'Las Vegas Raiders': 'LV', 'Los Angeles Chargers': 'LAC',
          'Los Angeles Rams': 'LA', 'Miami Dolphins': 'MIA', 'Minnesota Vikings': 'MIN',
          'New England Patriots': 'NE', 'New Orleans Saints': 'NO', 'New York Giants': 'NYG',
          'New York Jets': 'NYJ', 'Philadelphia Eagles': 'PHI', 'Pittsburgh Steelers': 'PIT',
          'Seattle Seahawks': 'SEA', 'San Francisco 49ers': 'SF', 'Tampa Bay Buccaneers': 'TB',
          'Tennessee Titans': 'TEN', 'Washington Commanders': 'WAS'}
NHL_TM = {'Anaheim Ducks': 'ANA', 'Boston Bruins': 'BOS', 'Buffalo Sabres': 'BUF', 'Calgary Flames': 'CGY',
          'Carolina Hurricanes': 'CAR', 'Chicago Blackhawks': 'CHI', 'Colorado Avalanche': 'COL',
          'Columbus Blue Jackets': 'CBJ', 'Dallas Stars': 'DAL', 'Detroit Red Wings': 'DET',
          'Edmonton Oilers': 'EDM', 'Florida Panthers': 'FLA', 'Los Angeles Kings': 'LAK', 'Minnesota Wild': 'MIN',
          'Montréal Canadiens': 'MTL', 'Nashville Predators': 'NSH', 'New Jersey Devils': 'NJD',
          'New York Islanders': 'NYI', 'New York Rangers': 'NYR', 'Ottawa Senators': 'OTT',
          'Philadelphia Flyers': 'PHI', 'Pittsburgh Penguins': 'PIT', 'San Jose Sharks': 'SJS',
          'Seattle Kraken': 'SEA', 'St Louis Blues': 'STL', 'Tampa Bay Lightning': 'TBL',
          'Toronto Maple Leafs': 'TOR', 'Utah Mammoth': 'UTA', 'Vancouver Canucks': 'VAN',
          'Vegas Golden Knights': 'VGK', 'Washington Capitals': 'WSH', 'Winnipeg Jets': 'WPG'}
NBA_ALIAS = {'LA Clippers': 'Los Angeles Clippers'}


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
    s = s[s.sport.isin(SPORTS) & s.market.isin(MARKETS) & s.kind.isin(["close", "close_alts"])].copy()
    # one close ladder per event: close if present else close_alts (verified no event has both)
    kk = s.groupby(["sport", "event_id"])["kind"].transform(lambda v: "close" if (v == "close").any() else "close_alts")
    s = s[s.kind == kk].copy()
    s["imp"] = imp(s["price"])
    s = s[np.isfinite(s["imp"]) & (s["imp"] > 0) & (s["imp"] < 1)].copy()

    parts = []
    # spreads: home/away pair at opposite points
    sp = s[s.market == "alternate_spreads"].copy()
    sp = sp[sp.outcome.isin(sp.home_team) | sp.outcome.isin(sp.away_team)]
    sp["is_home"] = sp.outcome == sp.home_team
    sp = sp[sp.is_home | (sp.outcome == sp.away_team)].copy()
    sp["rung"] = np.where(sp.outcome == sp.home_team, sp.point, -sp.point)
    sp["side"] = np.where(sp.outcome == sp.home_team, "Home", "Away")
    piv = sp.pivot_table(index=["sport", "event_id", "bookmaker", "rung"], columns="side",
                         values="imp", aggfunc="mean").reset_index()
    piv = piv.dropna(subset=["Home", "Away"])
    piv["p"] = piv["Home"] / (piv["Home"] + piv["Away"])
    parts.append(piv[["sport", "event_id", "bookmaker", "rung", "p"]].assign(market="alternate_spreads"))

    # totals: Over/Under at same point
    to = s[s.market == "alternate_totals"].copy()
    to = to[to.outcome.isin(["Over", "Under"])].copy()
    to["rung"] = to.point.astype(float)
    piv = to.pivot_table(index=["sport", "event_id", "bookmaker", "rung"], columns="outcome",
                         values="imp", aggfunc="mean").reset_index()
    piv = piv.dropna(subset=["Over", "Under"])
    piv["p"] = piv["Over"] / (piv["Over"] + piv["Under"])
    parts.append(piv[["sport", "event_id", "bookmaker", "rung", "p"]].assign(market="alternate_totals"))

    bp = pd.concat(parts, ignore_index=True)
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
    return agg, ev


def parse_espn_json(f):
    d = json.load(open(f))
    comp = (d.get("header", {}).get("competitions") or [{}])[0]
    date = comp.get("date", "")[:10]
    gid = str(d.get("header", {}).get("id") or Path(f).stem.replace("espn_nba_", ""))
    teams = {}
    for c in comp.get("competitors", []):
        t = c.get("team", {})
        teams[c.get("homeAway")] = (t.get("displayName"), c.get("score"))
    home = teams.get("home", (None, None))
    away = teams.get("away", (None, None))
    if not home[0] or not away[0] or home[1] is None or away[1] is None:
        return None
    return dict(gid=gid, date=date,
                home=NBA_ALIAS.get(home[0], home[0]), hs=float(home[1]),
                away=NBA_ALIAS.get(away[0], away[0]), as_=float(away[1]))


def load_nba_sources():
    rows = []
    for f in sorted(glob.glob(str(NBA_SUMMARY / "*.json"))):
        try:
            r = parse_espn_json(f)
        except Exception:
            r = None
        if r:
            rows.append({**r, "src": "nba_v2_summary"})
    for f in sorted(glob.glob(str(GRADING / "espn_nba_*.json"))):
        try:
            r = parse_espn_json(f)
        except Exception:
            r = None
        if r:
            rows.append({**r, "src": "espn_grading"})
    # nba_games fallback (abbreviations -> full names via nba_box team table)
    ab2name = {}
    for f in glob.glob(str(NBA_BOX / "*.json")):
        d = json.load(open(f))
        for p in d.get("players", []):
            t = p.get("team", {})
            if t.get("displayName") and t.get("abbreviation"):
                ab2name[t["abbreviation"]] = NBA_ALIAS.get(t["displayName"], t["displayName"])
    ng = pq.read_table(NBA_GAMES).to_pandas()
    ng = ng[(ng.sport == "NBA") & (ng.date >= "2026-09-01") & ng.away_score.notna() & ng.home_score.notna()]
    for r in ng.itertuples():
        h = ab2name.get(r.home)
        a = ab2name.get(r.away)
        if h and a:
            rows.append(dict(gid=str(r.gid), date=str(r.date)[:10], home=h, hs=float(r.home_score),
                             away=a, as_=float(r.away_score), src="nba_games_box"))
    return pd.DataFrame(rows)


def load_nfl_sources():
    nf = pd.read_csv(NFL_CSV)
    nf = nf[(nf.season == 2026) & nf.away_score.notna() & nf.home_score.notna()].copy()
    rows = []
    for r in nf.itertuples():
        rows.append(dict(gid=str(r.game_id), date=str(r.gameday)[:10], home=r.home_team, hs=float(r.home_score),
                         away=r.away_team, as_=float(r.away_score), src="nfl_games_csv"))
    return pd.DataFrame(rows)


def load_nhl_sources():
    nh = pq.read_table(NHL_GAMES).to_pandas()
    nh = nh[(nh.date >= "2026-09-01") & nh.away_score.notna() & nh.home_score.notna()]
    rows = []
    for r in nh.itertuples():
        rows.append(dict(gid=str(r.gid), date=str(r.date)[:10], home=r.home, hs=float(r.home_score),
                         away=r.away, as_=float(r.away_score), src="nhl_games_parquet"))
    return pd.DataFrame(rows)


def match_events(ev, src, sport):
    """Match every tape event to a final score (game-level de-duplicated). Returns (matched_df, report)."""
    ev = ev.copy()
    if sport == "nba":
        ev["hk"] = ev.home_team.map(lambda x: NBA_ALIAS.get(x, x))
        ev["ak"] = ev.away_team.map(lambda x: NBA_ALIAS.get(x, x))
    elif sport == "nfl":
        ev["hk"] = ev.home_team.map(NFL_TM)
        ev["ak"] = ev.away_team.map(NFL_TM)
    else:
        ev["hk"] = ev.home_team.map(NHL_TM)
        ev["ak"] = ev.away_team.map(NHL_TM)

    # game-level dedupe by source game id; conflicting scores for the same game id are excluded
    conflict_gids = []
    games = []
    for gid, grp in src.groupby("gid", sort=True):
        pairs = grp[["hs", "as_"]].drop_duplicates()
        if len(pairs) > 1:
            conflict_gids.append(gid)
            continue
        r = grp.sort_values(["date", "src"]).iloc[0]
        games.append(dict(gid=gid, date=str(r.date)[:10], home=r.home, hs=float(r.hs),
                          away=r.away, as_=float(r.as_), src=r.src,
                          n_src=int(grp.src.nunique())))
    games = pd.DataFrame(games)

    by_pair = {}
    for (h, a), grp in games.groupby(["home", "away"]):
        by_pair[(h, a)] = grp

    out = []
    rep = {"events": int(len(ev)), "matched": 0, "unmatched": [], "ambiguous": [],
           "src_used": {}, "game_id_score_conflicts": [str(g) for g in conflict_gids]}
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
                                     "home": r.home_team, "away": r.away_team, "why": "no_date_within_1d"})
            continue
        best = pool.sort_values(["d_pt", "d_utc", "date", "gid"]).iloc[0]
        rep["matched"] += 1
        rep["src_used"][best.src] = rep["src_used"].get(best.src, 0) + 1
        out.append(dict(event_id=r.event_id, hs=float(best.hs), as_=float(best.as_),
                        match_gid=str(best.gid), match_date=str(best.date), match_src=best.src,
                        n_games_in_window=int(len(pool)), n_src=int(best.n_src)))
    return pd.DataFrame(out), rep


def main():
    agg, ev = build_rungs()
    meta = {
        "rung_rows_total": int(len(agg)),
        "rung_rows_by_sport_market": {f"{k[0]}:{k[1]}": int(v) for k, v in
                                      agg.groupby(["sport", "market"]).size().items()},
        "events_by_sport": {k: int(v) for k, v in ev.groupby("sport").size().items()},
        "events_with_both_markets": int(ev.groupby(["sport", "event_id"])["event_id"].size().shape[0]),
    }
    # ladder kind used per sport
    meta["ladder_kind_by_sport"] = {f"{k[0]}:{k[1]}": int(v) for k, v in
                                    ev.groupby(["sport", "ladder_kind"]).size().items()}

    # ---- outcomes ----
    outcome_parts = []
    match_reports = {}
    nba_src = load_nba_sources()
    nfl_src = load_nfl_sources()
    nhl_src = load_nhl_sources()
    for sport, src in (("nba", nba_src), ("nfl", nfl_src), ("nhl", nhl_src)):
        e = ev[ev.sport == sport].copy()
        m, rep = match_events(e, src, sport)
        match_reports[sport] = {k: (len(v) if isinstance(v, list) else v) for k, v in rep.items()}
        match_reports[sport]["unmatched_list_sample"] = rep["unmatched"][:10]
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

    # outcome definitions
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

    # drop invalid p_raw
    p = p[np.isfinite(p.p_raw) & (p.p_raw > 0) & (p.p_raw < 1)].copy()
    p.to_csv(ROUND / "game_ladder_panel_579.csv", index=False)

    # ---- outcome-free-ish extraction metadata (counts/distributions only; no fit) ----
    meta["panel_rows"] = int(len(p))
    meta["panel_events"] = int(p.groupby(["sport", "event_id"]).ngroups)
    meta["rows_by_sport_market"] = {f"{k[0]}:{k[1]}": int(v) for k, v in
                                    p.groupby(["sport", "market"]).size().items()}
    meta["events_by_sport"] = {k: int(v) for k, v in p.groupby("sport").event_id.nunique().items()}
    meta["rows_by_fold_bucket"] = {
        "train1_le_2026-11-14": int((p.pt_date <= "2026-11-14").sum()),
        "test1_2026-11-15_to_12-04": int(((p.pt_date >= "2026-11-15") & (p.pt_date <= "2026-12-04")).sum()),
        "test2_ge_2026-12-05": int((p.pt_date >= "2026-12-05").sum()),
    }
    meta["events_by_fold_bucket"] = {
        "train1_le_2026-11-14": int(p[p.pt_date <= "2026-11-14"].groupby(["sport", "event_id"]).ngroups),
        "test1_2026-11-15_to_12-04": int(p[(p.pt_date >= "2026-11-15") & (p.pt_date <= "2026-12-04")].groupby(["sport", "event_id"]).ngroups),
        "test2_ge_2026-12-05": int(p[p.pt_date >= "2026-12-05"].groupby(["sport", "event_id"]).ngroups),
    }
    p["_logit"] = np.log(p.p_raw / (1 - p.p_raw))
    p["_logit2"] = p["_logit"] ** 2
    def desc(s):
        s = pd.to_numeric(s, errors="coerce").dropna()
        return {"n": int(len(s)), "mean": float(s.mean()), "sd": float(s.std(ddof=0)),
                "min": float(s.min()), "median": float(s.median()), "max": float(s.max())}
    meta["factor_describe"] = {
        "p_raw": desc(p.p_raw), "logit_p_raw": desc(p["_logit"]),
        "logit_sq": desc(p["_logit2"]), "disp": desc(p.disp), "nbooks": desc(p.nbooks),
        "integer_rung": desc(p.integer_rung), "rung": desc(p.rung),
    }
    meta["disp_nonmissing_rows"] = int(p.disp.notna().sum())
    meta["disp_nonmissing_events"] = int(p[p.disp.notna()].groupby(["sport", "event_id"]).ngroups)
    meta["integer_rung_rows_by_sport_market"] = {f"{k[0]}:{k[1]}": int(v) for k, v in
                                                 p[p.integer_rung == 1].groupby(["sport", "market"]).size().items()}
    meta["nbooks_dist"] = {str(k): int(v) for k, v in p.nbooks.value_counts().sort_index().items()}
    meta["y_mean_by_sport_market"] = {f"{k[0]}:{k[1]}": float(v) for k, v in
                                      p.groupby(["sport", "market"]).y.mean().items()}
    meta["leakage_guard_corr_y"] = {
        "p_raw": float(p.p_raw.corr(p.y)), "disp": float(p.disp.corr(p.y)),
        "nbooks": float(p.nbooks.corr(p.y)), "integer_rung": float(p.integer_rung.corr(p.y)),
        "logit_sq": float(p["_logit2"].corr(p.y)),
    }
    meta["rows_by_pt_date_month"] = {str(k): int(v) for k, v in p.pt_date.str[:7].value_counts().sort_index().items()}
    (ROUND / "extract_meta.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps({k: meta[k] for k in ("panel_rows", "panel_events", "rows_by_sport_market",
                                            "rows_by_fold_bucket", "events_by_fold_bucket",
                                            "disp_nonmissing_rows", "push_rows_total",
                                            "outcome_match", "leakage_guard_corr_y")}, indent=2, default=str))


if __name__ == "__main__":
    main()
