#!/usr/bin/env python3
"""FBQ-FS-20261229-0502-0051: build compact read-only panels for NCAAB favorite alt-spread cushions.

Re-run (fleet backlog refill) of FBQ-FS-20261228-1812-0027 on the same cutoff-2026-12-26 data,
with a new versioned study ID and an explicit full quote_time_log coverage audit.

Sources (derived/read-only, no SQLite, no live APIs):
  research/model_continuous/quote_time_log/log/snap_*.parquet  (real Kalshi NCAAB spread asks)
  research/forward_tracker/results.jsonl                       (settled ticker outcomes)
  data/odds_api_historical/event_odds/sport=ncaab/kind=close_alts  (2024-25 closing alt ladders)
  data/odds_api_historical/event_odds/sport=ncaab/kind=close       (Dec-2026 closing alt ladders)
  data/cbb/games.parquet                                       (final scores)
All inputs <= 2026-12-26 for the study cutoff (Dec 28-29 Kalshi rows are dropped).
Writes only compact CSV panels under research/freebuff_runs/fbq_fs_20261229_0502_0051_work/.
"""
from __future__ import annotations

import glob
import json
import math
import re
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path("/workspace/master-betting")
RUN = BASE / "research/freebuff_runs"
WORK = RUN / "fbq_fs_20261229_0502_0051_work"
WORK.mkdir(parents=True, exist_ok=True)
CUTOFF_ET = "2026-12-26"
EXCLUDE_MMDD = {"11-28", "11-29"}

TEAM_ALIAS = {
    "albany great danes": "UAlbany Great Danes",
    "american eagles": "American University Eagles",
    "arkansas-little rock trojans": "Little Rock Trojans",
    "army knights": "Army Black Knights",
    "boston univ. terriers": "Boston University Terriers",
    "csu bakersfield roadrunners": "Cal State Bakersfield Roadrunners",
    "csu fullerton titans": "Cal State Fullerton Titans",
    "csu northridge matadors": "Cal State Northridge Matadors",
    "cal baptist lancers": "California Baptist Lancers",
    "central connecticut st blue devils": "Central Connecticut Blue Devils",
    "florida intl golden panthers": "Florida International Panthers",
    "fort wayne mastodons": "Purdue Fort Wayne Mastodons",
    "gw revolutionaries": "George Washington Revolutionaries",
    "gardner-webb bulldogs": "Gardner-Webb Runnin' Bulldogs",
    "grambling st tigers": "Grambling Tigers",
    "grand canyon antelopes": "Grand Canyon Lopes",
    "liu sharks": "Long Island University Sharks",
    "long beach st 49ers": "Long Beach State Beach",
    "loyola (chi) ramblers": "Loyola Chicago Ramblers",
    "loyola (md) greyhounds": "Loyola Maryland Greyhounds",
    "miss valley st delta devils": "Mississippi Valley State Delta Devils",
    "mt. st. marys mountaineers": "Mount St. Mary's Mountaineers",
    "n colorado bears": "Northern Colorado Bears",
    "nicholls st colonels": "Nicholls Colonels",
    "prairie view panthers": "Prairie View A&M Panthers",
    "regent university royals": "Regent Royals",
    "se missouri st redhawks": "Southeast Missouri State Redhawks",
    "sam houston st bearkats": "Sam Houston Bearkats",
    "seattle redhawks": "Seattle U Redhawks",
    "st. thomas (mn) tommies": "St. Thomas-Minnesota Tommies",
    "tenn-martin skyhawks": "UT Martin Skyhawks",
    "texas a&m-cc islanders": "Texas A&M-Corpus Christi Islanders",
    "umkc kangaroos": "Kansas City Roos",
    "iupui jaguars": "IU Indianapolis Jaguars",
}


def norm_name(s):
    s = str(s).lower().replace(".", "").replace("'", "")
    s = re.sub(r"\bst\b", "state", s)
    s = s.replace("&", "and").replace("-", " ")
    return re.sub(r"\s+", " ", s).strip()


def name_mapper(names):
    import difflib
    nn = {}
    for x in names:
        nn.setdefault(norm_name(x), x)

    def map_name(x):
        if x in names:
            return x
        k = norm_name(x)
        if k in nn:
            return nn[k]
        if k in TEAM_ALIAS:
            t = norm_name(TEAM_ALIAS[k])
            if t in nn:
                return nn[t]
            cand = difflib.get_close_matches(t, list(nn), n=1, cutoff=0.6)
            if cand:
                return nn[cand[0]]
        cand = difflib.get_close_matches(k, list(nn), n=1, cutoff=0.72)
        if cand:
            return nn[cand[0]]
        return None
    return map_name


def am2imp(price):
    p = np.asarray(price, float)
    return np.where(p > 0, 100.0 / (100.0 + p), np.abs(p) / (100.0 + np.abs(p)))


def team_code(ticker):
    last = str(ticker).rsplit("-", 1)[-1]
    return re.sub(r"\d+$", "", last)


# ---------------------------------------------------------------- Kalshi F3
def build_kalshi():
    import duckdb
    files = sorted(glob.glob(str(BASE / "research/model_continuous/quote_time_log/log/snap_*.parquet")))
    farr = "[" + ",".join("'" + f.replace("'", "''") + "'" for f in files) + "]"
    con = duckdb.connect()
    con.execute("set memory_limit='350MB'")
    con.execute("set threads=1")
    q = f"""
    with base as (
      select ticker, event_ticker, side, line, yes_bid, yes_ask, no_bid, no_ask,
             bid, ask, ask_valid, minutes_to_tip, snapshot_id, snapshot_ts_utc,
             game_key, game_start_utc, kalshi_title, yes_sub_title, main_line_rank,
             strftime(timezone('America/New_York', cast(game_start_utc as timestamptz)), '%Y-%m-%d') as slate_date
      from read_parquet({farr}, union_by_name=true)
      where sport='NCAAB' and series='KXNCAAMBSPREAD'
        and pregame and ask_valid and ticker is not null
        and minutes_to_tip between 5 and 240
        and game_start_utc is not null
    ),
    snaps as (
      select event_ticker, snapshot_id, min(minutes_to_tip) as mtt, min(snapshot_ts_utc) as ts
      from base
      where slate_date >= '2026-12-01' and slate_date <= '{CUTOFF_ET}'
      group by event_ticker, snapshot_id
    ),
    pick as (
      select event_ticker, snapshot_id from (
        select event_ticker, snapshot_id,
               row_number() over (partition by event_ticker
                                  order by abs(mtt - 30), mtt desc, ts) as rn
        from snaps
      ) where rn = 1
    )
    select b.ticker, b.event_ticker, b.side, b.line, b.yes_bid, b.yes_ask, b.no_bid, b.no_ask,
           b.bid, b.ask, b.minutes_to_tip, b.snapshot_id, b.snapshot_ts_utc,
           b.game_key, b.game_start_utc, b.kalshi_title, b.yes_sub_title,
           b.main_line_rank, b.slate_date
    from base b
    join pick p on b.event_ticker = p.event_ticker and b.snapshot_id = p.snapshot_id
    where b.slate_date <= '{CUTOFF_ET}'
    """
    df = con.execute(q).df()
    con.close()
    if not len(df):
        raise SystemExit("no Kalshi NCAAB spread rows")
    df["line"] = pd.to_numeric(df["line"], errors="coerce")
    for c in ["yes_bid", "yes_ask", "no_bid", "no_ask", "bid", "ask", "minutes_to_tip"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=["line", "ask", "bid", "ticker", "side"]).copy()
    df["team_code"] = df["ticker"].map(team_code)
    tn = df["yes_sub_title"].astype(str).str.extract(r"^(.+?) wins by over [\d.]+ points$")[0]
    df["team_name"] = tn
    df["spread_width"] = df["ask"] - df["bid"]

    # outcomes
    res = {}
    with open(BASE / "research/forward_tracker/results.jsonl", "r", encoding="utf-8") as fh:
        for line in fh:
            try:
                o = json.loads(line)
            except Exception:
                continue
            t = str(o.get("ticker", ""))
            if t.startswith("KXNCAAMBSPREAD"):
                r = str(o.get("result", "")).lower()
                if r in ("yes", "no"):
                    res[t] = r
    df["result"] = df["ticker"].map(res)
    df["settled"] = df["result"].isin(["yes", "no"]).astype(int)
    df["hit"] = (((df["side"].eq("yes")) & (df["result"].eq("yes")))
                 | ((df["side"].eq("no")) & (df["result"].eq("no")))).astype(int)
    df.to_csv(WORK / "kalshi_spread_all.csv", index=False)
    meta = {
        "kalshi_rows": int(len(df)),
        "kalshi_events": int(df["event_ticker"].nunique()),
        "kalshi_dates": sorted(df["slate_date"].dropna().unique().tolist()),
        "kalshi_n_dates": int(df["slate_date"].nunique()),
        "kalshi_settled_rows": int(df["settled"].sum()),
        "kalshi_settled_events": int(df.loc[df["settled"].eq(1), "event_ticker"].nunique()),
    }
    print(json.dumps(meta, indent=2))
    return meta


# ---------------------------------------------------------------- book alt panels
def load_games():
    import duckdb
    con = duckdb.connect()
    con.execute("set memory_limit='350MB'")
    con.execute("set threads=1")
    g = con.execute("""
        select game_id, season, start_utc, final, home_display, away_display,
               home_abbr, away_abbr, home_score, away_score
        from read_parquet('data/cbb/games.parquet')
    """).df()
    con.close()
    g = g[pd.to_numeric(g["home_score"], errors="coerce").notna()
          & pd.to_numeric(g["away_score"], errors="coerce").notna()].copy()
    g["game_id"] = pd.to_numeric(g["game_id"], errors="coerce").astype("int64")
    start = pd.to_datetime(g["start_utc"], utc=True, errors="coerce")
    g["slate_date"] = start.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    g["margin"] = g["home_score"] - g["away_score"]
    g["pair"] = [tuple(sorted([str(a), str(b)]))
                 for a, b in zip(g["home_display"], g["away_display"])]
    g = g.dropna(subset=["slate_date"]).drop_duplicates(["slate_date", "pair"])
    return g


def read_odds(kind):
    import duckdb
    if kind == "close_alts":
        files = sorted(glob.glob(str(BASE / "data/odds_api_historical/event_odds/sport=ncaab/kind=close_alts/*.parquet")))
    else:
        files = sorted(glob.glob(str(BASE / "data/odds_api_historical/event_odds/sport=ncaab/kind=close/*.parquet")))
    if not files:
        raise SystemExit(f"no odds files {kind}")
    farr = "[" + ",".join("'" + f.replace("'", "''") + "'" for f in files) + "]"
    con = duckdb.connect()
    con.execute("set memory_limit='350MB'")
    con.execute("set threads=1")
    df = con.execute(f"""
        select event_id, commence_time, home_team, away_team, bookmaker, market,
               outcome, point, price
        from read_parquet({farr}, union_by_name=true)
        where market = 'alternate_spreads'
          and point is not null and price is not null and price <> 0
    """).df()
    con.close()
    return df


def build_book(kind, season, date_min, date_max, tag):
    games = load_games()
    gm = games[games["season"].eq(season)].copy()
    raw = read_odds(kind)
    con_meta = pd.DataFrame({
        "event_id": raw["event_id"], "commence_time": raw["commence_time"],
        "home_team": raw["home_team"], "away_team": raw["away_team"],
    }).drop_duplicates("event_id")
    ct = pd.to_datetime(con_meta["commence_time"], utc=True, errors="coerce")
    con_meta["slate_date"] = ct.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    names = sorted(set(gm["home_display"].dropna()) | set(gm["away_display"].dropna()))
    mapper = name_mapper(names)
    team_vals = sorted(set(raw["home_team"].dropna()) | set(raw["away_team"].dropna())
                       | set(raw.loc[:, "outcome"].dropna()))
    tmap = {x: mapper(x) for x in team_vals}
    con_meta["home_display"] = con_meta["home_team"].map(tmap)
    con_meta["away_display"] = con_meta["away_team"].map(tmap)
    con_meta = con_meta.dropna(subset=["home_display", "away_display"]).copy()
    con_meta["pair"] = [tuple(sorted([str(a), str(b)]))
                        for a, b in zip(con_meta["home_display"], con_meta["away_display"])]
    ev = con_meta.merge(
        gm[["game_id", "slate_date", "pair", "home_display", "away_display",
            "home_score", "away_score", "margin"]],
        on=["slate_date", "pair"], how="inner", suffixes=("", "_g"))
    ev = ev[(ev["slate_date"] >= date_min) & (ev["slate_date"] <= date_max)].copy()
    ev["mmdd"] = ev["slate_date"].astype(str).str[5:10]
    ev = ev[~ev["mmdd"].isin(EXCLUDE_MMDD)].copy()
    ev_map = ev[["event_id", "game_id", "slate_date", "home_display", "away_display",
                 "home_score", "away_score", "margin"]].drop_duplicates("event_id")

    spr = raw.merge(ev_map, on="event_id", how="inner")
    spr["team"] = spr["outcome"].map(tmap)
    spr = spr.dropna(subset=["team"]).copy()
    spr["opp_team"] = np.where(spr["team"].eq(spr["home_display"]),
                               spr["away_display"], spr["home_display"])
    spr["imp"] = am2imp(spr["price"].to_numpy(float))
    spr["line"] = pd.to_numeric(spr["point"], errors="coerce")
    # collapse duplicate rows per bookmaker/line/team
    spr = spr.groupby(["event_id", "bookmaker", "team", "opp_team", "home_display",
                       "away_display", "game_id", "slate_date", "margin", "line"],
                      as_index=False).agg(imp=("imp", "median"))
    peer = spr[["event_id", "bookmaker", "line", "team", "imp"]].rename(
        columns={"line": "peer_line", "team": "opp_team", "imp": "peer_imp"})
    spr = spr.merge(peer, on=["event_id", "bookmaker", "opp_team"], how="left")
    spr = spr[spr["line"].eq(-spr["peer_line"])].copy()
    spr["p_fair"] = spr["imp"] / (spr["imp"] + spr["peer_imp"])
    spr["team_margin"] = np.where(spr["team"].eq(spr["home_display"]),
                                  spr["margin"], -spr["margin"])
    spr["hit"] = ((spr["team_margin"] + spr["line"]) > 0).astype(int)
    spr = spr[(spr["team_margin"] + spr["line"]).abs() > 1e-9].copy()
    # consensus per event/team/line
    cons = spr.groupby(["event_id", "team", "opp_team", "line", "home_display",
                        "away_display", "game_id", "slate_date", "team_margin",
                        "hit"], as_index=False).agg(
        p_fair=("p_fair", "median"), n_books=("bookmaker", "nunique"))
    # main line per event/team = consensus p_fair closest to 0.50
    cons["d"] = (cons["p_fair"] - 0.5).abs()
    ms = cons.sort_values(["event_id", "team", "d", "line"]).groupby(
        ["event_id", "team"], as_index=False).first()
    ms = ms[["event_id", "team", "line"]].rename(columns={"line": "main_line"})
    cons = cons.merge(ms, on=["event_id", "team"], how="left")
    # favorite = team with the more negative main line
    per_ev = ms.sort_values(["event_id", "main_line"]).groupby("event_id", as_index=False).first()
    per_ev = per_ev[["event_id", "team"]].rename(columns={"team": "fav_team"})
    cons = cons.merge(per_ev, on="event_id", how="left")
    cons["is_fav"] = cons["team"].eq(cons["fav_team"]).astype(int)
    cons["cushion"] = np.where(cons["is_fav"].eq(1), cons["line"] - cons["main_line"], np.nan)
    cons["date"] = cons["slate_date"].astype(str)
    cons = cons.drop(columns=["d"])
    cons.to_csv(WORK / f"book_{tag}_panel.csv", index=False)
    meta = {
        "tag": tag, "kind": kind, "season": int(season),
        "events_raw": int(raw["event_id"].nunique()),
        "events_mapped": int(ev_map["event_id"].nunique()),
        "rows": int(len(cons)),
        "games": int(cons["game_id"].nunique()),
        "dates": int(cons["date"].nunique()),
        "date_min": str(cons["date"].min()),
        "date_max": str(cons["date"].max()),
        "fav_rows": int(cons["is_fav"].sum()),
        "fav_cushion_rows": int(((cons["is_fav"].eq(1)) & (cons["cushion"] > 0)).sum()),
    }
    print(json.dumps(meta, indent=2))
    return meta


def audit_quote_coverage():
    import duckdb
    files = sorted(glob.glob(str(BASE / "research/model_continuous/quote_time_log/log/snap_*.parquet")))
    farr = "[" + ",".join("'" + f.replace("'", "''") + "'" for f in files) + "]"
    con = duckdb.connect()
    con.execute("set memory_limit='350MB'")
    con.execute("set threads=1")
    q = f"""
    select series, count(distinct ticker) tickers, count(distinct event_ticker) events,
           count(distinct strftime(timezone('America/New_York', cast(game_start_utc as timestamptz)), '%Y-%m-%d')) n_dates
    from read_parquet({farr}, union_by_name=true)
    where sport='NCAAB' and ticker is not null and pregame
      and strftime(timezone('America/New_York', cast(game_start_utc as timestamptz)), '%Y-%m-%d') between '2026-12-01' and '{CUTOFF_ET}'
    group by 1 order by tickers desc
    """
    df = con.execute(q).df()
    tot = con.execute(f"""
    select count(distinct ticker) tickers, count(distinct event_ticker) events,
           count(distinct strftime(timezone('America/New_York', cast(game_start_utc as timestamptz)), '%Y-%m-%d')) n_dates
    from read_parquet({farr}, union_by_name=true)
    where sport='NCAAB' and ticker is not null and pregame
      and strftime(timezone('America/New_York', cast(game_start_utc as timestamptz)), '%Y-%m-%d') between '2026-12-01' and '{CUTOFF_ET}'
    """).df().iloc[0].to_dict()
    con.close()
    out = {str(r["series"]): {"tickers": int(r["tickers"]), "events": int(r["events"]), "n_dates": int(r["n_dates"])}
           for _, r in df.iterrows()}
    out["_all_series_total"] = {"tickers": int(tot["tickers"]), "events": int(tot["events"]), "n_dates": int(tot["n_dates"])}
    out["_window"] = f"2026-12-01..{CUTOFF_ET} pregame, ticker not null"
    print(json.dumps(out, indent=2))
    return out


def main():
    meta = {}
    meta["kalshi"] = build_kalshi()
    meta["book_hist_2024_25"] = build_book("close_alts", 2025, "2024-11-01", "2024-12-31", "hist2025")
    meta["book_dec2026"] = build_book("close", 2027, "2026-12-15", "2026-12-24", "dec2026")
    meta["quote_coverage_audit"] = audit_quote_coverage()
    (WORK / "panel_build_meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    print("DONE")


if __name__ == "__main__":
    main()
