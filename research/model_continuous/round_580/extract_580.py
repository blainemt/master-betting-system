#!/usr/bin/env python3
"""Round 580: light read-only extraction of the 2026-27 sharp bookmaker tape's
alternate PLAYER-prop rungs (9 player_*_alternate markets, close snapshot,
Over-only one-sided quotes) joined to player box-score outcomes.

Writes only research/model_continuous/round_580/player_ladder_panel_580.csv and
extract_meta.json. No model fit, no bootstrap (CoS-108)."""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
TAPE = ROOT / "research/runpod_gpu/batch14_build/data/sharp_event_odds.parquet"
NBA_GAMES = ROOT / "research/runpod_gpu/batch14_build/data/nba_games.parquet"
NHL_GAMES = ROOT / "research/runpod_gpu/batch14_build/data/nhl_games.parquet"
NHL_BOX_PQ = ROOT / "research/runpod_gpu/batch14_build/data/nhl_box_player_games.parquet"
NBA_BOX = ROOT / "data/raw/nba_box"
GRADING = ROOT / "data/raw/grading"
NFL_GAMES_CSV = ROOT / "data/raw/nfl_games.csv"
NFL_WEEK_CSV = ROOT / "data/raw/nfl_week_2026.csv"

MARKETS = [
    "player_points_alternate", "player_rebounds_alternate", "player_assists_alternate",
    "player_threes_alternate", "player_pass_yds_alternate", "player_reception_yds_alternate",
    "player_receptions_alternate", "player_rush_yds_alternate", "player_shots_on_goal_alternate",
]
SPORTS = ["nba", "nfl", "nhl"]

NBA_TM = {'Atlanta Hawks': 'ATL', 'Boston Celtics': 'BOS', 'Brooklyn Nets': 'BKN', 'Charlotte Hornets': 'CHA',
          'Chicago Bulls': 'CHI', 'Cleveland Cavaliers': 'CLE', 'Dallas Mavericks': 'DAL', 'Denver Nuggets': 'DEN',
          'Detroit Pistons': 'DET', 'Golden State Warriors': 'GS', 'Houston Rockets': 'HOU', 'Indiana Pacers': 'IND',
          'Los Angeles Clippers': 'LAC', 'Los Angeles Lakers': 'LAL', 'Memphis Grizzlies': 'MEM', 'Miami Heat': 'MIA',
          'Milwaukee Bucks': 'MIL', 'Minnesota Timberwolves': 'MIN', 'New Orleans Pelicans': 'NO',
          'New York Knicks': 'NY', 'Oklahoma City Thunder': 'OKC', 'Orlando Magic': 'ORL',
          'Philadelphia 76ers': 'PHI', 'Phoenix Suns': 'PHX', 'Portland Trail Blazers': 'POR',
          'Sacramento Kings': 'SAC', 'San Antonio Spurs': 'SA', 'Toronto Raptors': 'TOR', 'Utah Jazz': 'UTAH',
          'Washington Wizards': 'WSH'}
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


def imp(p):
    p = pd.to_numeric(p, errors="coerce")
    return np.where(p < 0, -p / (100.0 - p), 100.0 / (p + 100.0))


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    s = s.lower().replace(".", " ").replace("'", "").replace("-", " ")
    s = re.sub(r"\s+", " ", s).strip()
    return s


SUFFIXES = {"jr", "sr", "ii", "iii", "iv", "v"}


def name_key(s: str):
    p = [x for x in norm(s).split() if x not in SUFFIXES]
    return (p[0], p[-1]) if len(p) >= 2 else (p[0], "")


def name_match(a: str, b: str) -> bool:
    (f1, l1), (f2, l2) = name_key(a), name_key(b)
    if l1 != l2:
        return False
    if f1 == f2:
        return True
    return (len(f1) >= 3 and f2.startswith(f1)) or (len(f2) >= 3 and f1.startswith(f2))


def nhl_key(s: str):
    toks = [t for t in norm(s).split() if t not in SUFFIXES]
    if not toks:
        return ("", "")
    return (toks[0][0], toks[-1])


def parse_groups(groups):
    out = []
    for g in groups:
        team = g.get("team")
        labels = g.get("labels") or []
        for a in g.get("athletes", []):
            nm = a.get("athlete", {}).get("displayName")
            if not nm:
                continue
            out.append({"team": team, "name": nm, "labels": labels,
                        "stats": a.get("stats") or [], "dnp": bool(a.get("didNotPlay"))})
    return out


def load_nba_box(gid: str):
    f = NBA_BOX / f"{gid}.json"
    if f.exists():
        d = json.load(open(f))
        groups = [{"team": t["team"]["displayName"],
                   "labels": (t["statistics"][0]["labels"] if t.get("statistics") else []),
                   "athletes": (t["statistics"][0].get("athletes", []) if t.get("statistics") else [])}
                  for t in d.get("players", [])]
        return parse_groups(groups), "nba_box"
    f2 = GRADING / f"espn_nba_{gid}.json"
    if f2.exists():
        d = json.load(open(f2))
        bp = d.get("boxscore", {}).get("players", [])
        groups = [{"team": (t.get("team") or {}).get("abbreviation") or (t.get("team") or {}).get("displayName"),
                   "labels": (t.get("statistics") or [{}])[0].get("labels", []),
                   "athletes": (t.get("statistics") or [{}])[0].get("athletes", [])}
                  for t in bp]
        return parse_groups(groups), "espn_grading"
    return None, "no_box"


def nba_stat(row, market):
    d = dict(zip(row["labels"], row["stats"]))
    try:
        if market == "player_points_alternate" and "PTS" in d:
            return float(d["PTS"])
        if market == "player_rebounds_alternate" and "REB" in d:
            return float(d["REB"])
        if market == "player_assists_alternate" and "AST" in d:
            return float(d["AST"])
        if market == "player_threes_alternate" and "3PT" in d:
            return float(str(d["3PT"]).split("-")[0])
    except Exception:
        return None
    return None


def main():
    s = pq.read_table(TAPE, columns=[
        "sport", "kind", "snapshot_ts", "commence_time", "event_id", "home_team", "away_team",
        "bookmaker", "market", "outcome", "player", "point", "price"]).to_pandas()
    a = s[s.sport.isin(SPORTS) & s.market.isin(MARKETS) & (s.kind == "close") & (s.outcome == "Over")].copy()
    a["imp"] = imp(a["price"])
    n_raw = len(a)
    a = a[np.isfinite(a["imp"]) & (a["imp"] > 0) & (a["imp"] < 1)].copy()
    a["pt_date"] = (pd.to_datetime(a["commence_time"], utc=True)
                    .dt.tz_convert("America/Los_Angeles").dt.strftime("%Y-%m-%d"))
    bk_keys = ["sport", "event_id", "pt_date", "home_team", "away_team", "player", "market", "point", "bookmaker"]
    bookq = a.groupby(bk_keys, sort=True)["imp"].median().rename("p_book").reset_index()
    keys = ["sport", "event_id", "pt_date", "home_team", "away_team", "player", "market", "point"]
    agg = bookq.groupby(keys, sort=True).agg(
        p_raw=("p_book", "median"), nbooks=("p_book", "size"),
        disp=("p_book", lambda v: float(np.std(v, ddof=1)) if len(v) >= 2 else np.nan),
    ).reset_index()
    lad = agg.groupby(["sport", "event_id", "player", "market"])["point"].nunique().rename("ladder_len").reset_index()
    agg = agg.merge(lad, on=["sport", "event_id", "player", "market"], how="left")
    rung_rows = len(agg)
    events_raw = agg.groupby(["sport", "event_id"]).ngroups

    # ---------------- event -> game mapping ----------------
    ev = agg.groupby(["sport", "event_id"]).agg(
        commence=("commence_time", "first"), home=("home_team", "first"),
        away=("away_team", "first"), pt_date=("pt_date", "first")).reset_index() \
        if "commence_time" in agg.columns else None
    # commence_time not carried in agg; rebuild from tape event table
    tev = a.groupby(["sport", "event_id"]).agg(commence_time=("commence_time", "first"),
                                               home=("home_team", "first"),
                                               away=("away_team", "first"),
                                               pt_date=("pt_date", "first")).reset_index()
    ev = tev.copy()

    event_game = {}   # (sport, event_id) -> game id or None
    match_meta = {}
    # ---- NBA ----
    ng = pd.read_parquet(NBA_GAMES)
    ng = ng[ng["date"] >= "2026-12-15"].copy()
    ng["gid"] = ng["gid"].astype(str)
    ng["start_dt"] = pd.to_datetime(ng["start_utc"], utc=True)
    evn = ev[ev.sport == "nba"].copy()
    evn["hk"] = evn.home.map(NBA_TM)
    evn["ak"] = evn.away.map(NBA_TM)
    assert evn["hk"].notna().all() and evn["ak"].notna().all()
    nba_unmatched, nba_multi = 0, 0
    for r in evn.itertuples():
        mm = ng[(ng["home"] == r.hk) & (ng["away"] == r.ak)].copy()
        if len(mm) == 0:
            event_game[("nba", r.event_id)] = None
            nba_unmatched += 1
            continue
        if len(mm) > 1:
            nba_multi += 1
        mm["dt"] = (mm["start_dt"] - pd.to_datetime(r.commence_time, utc=True)).abs()
        mm = mm.sort_values("dt")
        event_game[("nba", r.event_id)] = mm.iloc[0]["gid"]
    match_meta["nba"] = {"events": int(len(evn)), "unmatched": nba_unmatched,
                         "multi_game_windows": nba_multi,
                         "matched": int(sum(1 for k, v in event_game.items() if k[0] == "nba" and v))}
    # ---- NFL ----
    nf = pd.read_csv(NFL_GAMES_CSV)
    nf = nf[(nf.season == 2026) & nf.away_score.notna() & nf.home_score.notna()].copy()
    evf = ev[ev.sport == "nfl"].copy()
    evf["hk"] = evf.home.map(NFL_TM)
    evf["ak"] = evf.away.map(NFL_TM)
    assert evf["hk"].notna().all() and evf["ak"].notna().all()
    nfl_unmatched = 0
    for r in evf.itertuples():
        mm = nf[(nf["home_team"] == r.hk) & (nf["away_team"] == r.ak)].copy()
        if len(mm) == 0:
            event_game[("nfl", r.event_id)] = None
            nfl_unmatched += 1
            continue
        mm["dt"] = (pd.to_datetime(mm["gameday"]) - pd.to_datetime(r.pt_date)).abs()
        mm = mm.sort_values("dt")
        event_game[("nfl", r.event_id)] = str(mm.iloc[0]["game_id"])
    match_meta["nfl"] = {"events": int(len(evf)), "unmatched": nfl_unmatched,
                         "matched": int(sum(1 for k, v in event_game.items() if k[0] == "nfl" and v))}
    # ---- NHL ----
    nh = pd.read_parquet(NHL_GAMES)
    nh = nh[(nh["date"] >= "2026-12-15") & nh.away_score.notna() & nh.home_score.notna()].copy()
    nh["gid"] = nh["gid"].astype(str)
    evh = ev[ev.sport == "nhl"].copy()
    evh["hk"] = evh.home.map(NHL_TM)
    evh["ak"] = evh.away.map(NHL_TM)
    assert evh["hk"].notna().all() and evh["ak"].notna().all()
    nhl_unmatched, nhl_multi = 0, 0
    for r in evh.itertuples():
        mm = nh[(nh["home"] == r.hk) & (nh["away"] == r.ak)].copy()
        if len(mm) == 0:
            event_game[("nhl", r.event_id)] = None
            nhl_unmatched += 1
            continue
        if len(mm) > 1:
            nhl_multi += 1
        mm["dt"] = (pd.to_datetime(mm["date"]) - pd.to_datetime(r.pt_date)).abs()
        mm = mm.sort_values("dt")
        event_game[("nhl", r.event_id)] = mm.iloc[0]["gid"]
    match_meta["nhl"] = {"events": int(len(evh)), "unmatched": nhl_unmatched,
                         "multi_game_windows": nhl_multi,
                         "matched": int(sum(1 for k, v in event_game.items() if k[0] == "nhl" and v))}

    # ---------------- outcome loaders ----------------
    # NBA
    nba_box_cache = {}
    # NHL
    nhl_box = pq.read_table(NHL_BOX_PQ, columns=["game_id", "player", "sog"]).to_pandas()
    nhl_box["game_id"] = nhl_box["game_id"].astype(str)
    nhl_box["nkey"] = nhl_box["player"].map(nhl_key)
    nhl_group = {gid: grp for gid, grp in nhl_box.groupby("game_id", sort=True)}
    # NFL weekly
    wk = pd.read_csv(NFL_WEEK_CSV, low_memory=False)
    wk = wk[(wk.season == 2026) & (wk.season_type == "REG")].copy()
    wk["game_id"] = wk["game_id"].astype(str)
    wk_cols = ["game_id", "player_display_name", "passing_yards", "receiving_yards", "receptions", "rushing_yards"]
    wk = wk[wk_cols].copy()
    # de-duplicate (game_id, player_display_name) pairs: if conflicting stat values, mark ambiguous later
    wk_grp = {gid: grp for gid, grp in wk.groupby("game_id", sort=True)}
    NFL_COL = {"player_pass_yds_alternate": "passing_yards", "player_reception_yds_alternate": "receiving_yards",
               "player_receptions_alternate": "receptions", "player_rush_yds_alternate": "rushing_yards"}

    rows = []
    excl = {}
    src_counts = {}
    for rec in agg.to_dict("records"):
        sp = rec["sport"]
        rec["gid"] = f"{sp}:{rec['event_id']}"
        rec["game_id"] = event_game.get((sp, rec["event_id"]))
        if rec["game_id"] is None:
            rec["exclude"] = "no_game"
            rec["y"] = np.nan
            excl["no_game"] = excl.get("no_game", 0) + 1
            rows.append(rec)
            continue
        val = None
        src = ""
        exc = ""
        if sp == "nba":
            g = rec["game_id"]
            if g not in nba_box_cache:
                nba_box_cache[g] = load_nba_box(g)
            players, src = nba_box_cache[g]
            if players is None:
                exc = "no_box"
            else:
                hits = [p for p in players if name_match(rec["player"], p["name"])]
                if len(hits) == 0:
                    exc = "player_absent"
                elif len(hits) > 1:
                    exc = "ambiguous_name"
                else:
                    h = hits[0]
                    if h["dnp"] or not h["stats"]:
                        exc = "dnp_or_empty_stats"
                    else:
                        v = nba_stat(h, rec["market"])
                        if v is None:
                            exc = "stat_missing"
                        else:
                            val = float(v)
        elif sp == "nhl":
            grp = nhl_group.get(str(rec["game_id"]))
            if grp is None or len(grp) == 0:
                exc = "no_box"
            else:
                k = nhl_key(rec["player"])
                hits = grp[grp["nkey"] == k]
                if len(hits) == 0:
                    exc = "player_absent"
                elif len(hits) > 1:
                    exc = "ambiguous_name"
                else:
                    val = float(hits.iloc[0]["sog"])
                    src = "nhl_box_parquet"
        else:  # nfl
            grp = wk_grp.get(str(rec["game_id"]))
            if grp is None or len(grp) == 0:
                exc = "no_box"
            else:
                hits = grp[[name_match(rec["player"], nm) for nm in grp["player_display_name"]].__iter__()] \
                    if False else grp[[name_match(rec["player"], nm) for nm in grp["player_display_name"]]]
                if len(hits) == 0:
                    exc = "player_absent"
                elif len(hits) > 1:
                    # same player name may map to multiple rows only if name collisions; exclude
                    exc = "ambiguous_name"
                else:
                    col = NFL_COL[rec["market"]]
                    v = hits.iloc[0][col]
                    if pd.isna(v):
                        exc = "stat_missing"
                    else:
                        val = float(v)
                        src = "nfl_week_csv"
        if exc:
            rec["exclude"] = exc
            rec["y"] = np.nan
            excl[exc] = excl.get(exc, 0) + 1
            rows.append(rec)
            continue
        if abs(val - rec["point"]) < 1e-9:
            rec["exclude"] = "tie"
            rec["y"] = np.nan
            excl["tie"] = excl.get("tie", 0) + 1
            rows.append(rec)
            continue
        rec["actual"] = val
        rec["y"] = int(val > rec["point"])
        rec["stat_src"] = src
        rec["exclude"] = ""
        src_counts[src] = src_counts.get(src, 0) + 1
        rows.append(rec)

    panel = pd.DataFrame(rows)
    ex = panel[panel["exclude"] != ""].copy()
    excl_by_sport = {f"{sp}:{k}": int(v) for (sp, k), v in ex.groupby(["sport", "exclude"]).size().items()}
    panel = panel[panel["y"].notna()].copy()
    panel["y"] = panel["y"].astype(int)
    assert panel.duplicated(["sport", "event_id", "player", "market", "point"]).sum() == 0
    assert ((panel["p_raw"] > 0) & (panel["p_raw"] < 1)).all()
    assert set(panel["market"]) == set(MARKETS)
    assert np.allclose(panel["point"] % 1.0, 0.5)
    assert (panel["actual"] != panel["point"]).all()
    panel = panel[["sport", "event_id", "gid", "pt_date", "home_team", "away_team", "market", "player",
                   "point", "p_raw", "nbooks", "disp", "ladder_len", "actual", "y", "stat_src"]]
    panel = panel.sort_values(["pt_date", "sport", "event_id", "market", "player", "point"]).reset_index(drop=True)
    panel.to_csv(ROUND / "player_ladder_panel_580.csv", index=False)

    meta = {
        "tape_raw_alt_player_rows": int(n_raw),
        "per_book_quotes": int(len(bookq)),
        "book_dup_groups": int((bookq.groupby(bk_keys, sort=True)["p_book"].size() > 1).sum()),
        "rung_rows_before_outcome": int(rung_rows),
        "events_before_outcome": int(events_raw),
        "outcome_match": match_meta,
        "panel_rows": int(len(panel)),
        "panel_games": int(panel["gid"].nunique()),
        "panel_events_by_sport": {k: int(v) for k, v in panel.groupby("sport")["gid"].nunique().items()},
        "rows_by_sport_market": {f"{k[0]}:{k[1]}": int(v) for k, v in
                                 panel.groupby(["sport", "market"]).size().items()},
        "exclusions_total": int(len(ex)),
        "exclusions_by_reason": {k: int(v) for k, v in ex["exclude"].value_counts().items()},
        "exclusions_by_sport_reason": excl_by_sport,
        "stat_src": src_counts,
        "rows_by_fold_bucket": {
            "train1_le_2026-12-18": int((panel.pt_date <= "2026-12-18").sum()),
            "test1_2026-12-19_to_12-22": int(((panel.pt_date >= "2026-12-19") & (panel.pt_date <= "2026-12-22")).sum()),
            "test2_ge_2026-12-23": int((panel.pt_date >= "2026-12-23").sum()),
        },
        "games_by_fold_bucket": {
            "train1_le_2026-12-18": int(panel[panel.pt_date <= "2026-12-18"]["gid"].nunique()),
            "test1_2026-12-19_to_12-22": int(panel[(panel.pt_date >= "2026-12-19") & (panel.pt_date <= "2026-12-22")]["gid"].nunique()),
            "test2_ge_2026-12-23": int(panel[panel.pt_date >= "2026-12-23"]["gid"].nunique()),
        },
        "ladder_len_dist_by_sport_market": {
            f"{k[0]}:{k[1]}": {"n": int(v.size), "min": float(v.min()), "max": float(v.max()),
                               "mean": float(v.mean())}
            for k, v in panel.groupby(["sport", "market"])["ladder_len"]},
        "nbooks_dist": {str(k): int(v) for k, v in panel["nbooks"].value_counts().sort_index().items()},
        "test_look_counts": {
            "look1_all": {"n": int(len(panel[panel.pt_date >= "2026-12-19"])),
                          "games": int(panel[panel.pt_date >= "2026-12-19"]["gid"].nunique())},
            "look2_disp": {"n": int(panel[(panel.pt_date >= "2026-12-19") & panel.disp.notna()].shape[0]),
                           "games": int(panel[(panel.pt_date >= "2026-12-19") & panel.disp.notna()]["gid"].nunique())},
            "look3_all": {"n": int(len(panel[panel.pt_date >= "2026-12-19"])),
                          "games": int(panel[panel.pt_date >= "2026-12-19"]["gid"].nunique())},
        },
        "y_mean_by_sport_market": {f"{k[0]}:{k[1]}": float(v) for k, v in
                                   panel.groupby(["sport", "market"])["y"].mean().items()},
    }
    lg = np.log(panel.p_raw / (1 - panel.p_raw))
    meta["factor_describe"] = {
        "p_raw": {"n": int(len(panel)), "mean": float(panel.p_raw.mean()), "sd": float(panel.p_raw.std(ddof=0)),
                  "min": float(panel.p_raw.min()), "max": float(panel.p_raw.max())},
        "logit_p": {"n": int(len(panel)), "mean": float(lg.mean()), "sd": float(lg.std(ddof=0)),
                    "min": float(lg.min()), "max": float(lg.max())},
        "logit_sq": {"n": int(len(panel)), "mean": float((lg ** 2).mean()), "sd": float((lg ** 2).std(ddof=0))},
        "disp": {"n": int(panel.disp.notna().sum()), "mean": float(panel.disp.mean()),
                 "sd": float(panel.disp.std(ddof=0)), "median": float(panel.disp.median()),
                 "min": float(panel.disp.min()), "max": float(panel.disp.max())},
        "nbooks": {"n": int(len(panel)), "mean": float(panel.nbooks.mean()), "sd": float(panel.nbooks.std(ddof=0)),
                   "min": float(panel.nbooks.min()), "max": float(panel.nbooks.max())},
        "ladder_len": {"n": int(len(panel)), "mean": float(panel.ladder_len.mean()),
                       "sd": float(panel.ladder_len.std(ddof=0)),
                       "min": float(panel.ladder_len.min()), "max": float(panel.ladder_len.max())},
    }
    meta["leak_reference_corr_with_y"] = {
        "p_raw": float(panel.p_raw.corr(panel.y)),
        "logit_sq": float((lg ** 2).corr(panel.y)),
        "disp": float(panel.disp.corr(panel.y)),
        "nbooks": float(panel.nbooks.corr(panel.y)),
        "ladder_len": float(panel.ladder_len.corr(panel.y)),
        "point": float(panel.point.corr(panel.y)),
    }
    (ROUND / "extract_meta.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps({k: meta[k] for k in (
        "tape_raw_alt_player_rows", "per_book_quotes", "rung_rows_before_outcome", "events_before_outcome",
        "outcome_match", "panel_rows", "panel_games", "panel_events_by_sport", "rows_by_sport_market",
        "exclusions_total", "exclusions_by_reason", "stat_src", "rows_by_fold_bucket", "games_by_fold_bucket",
        "test_look_counts", "y_mean_by_sport_market", "factor_describe", "leak_reference_corr_with_y")},
        indent=2))


if __name__ == "__main__":
    main()
