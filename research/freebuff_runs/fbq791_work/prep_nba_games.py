#!/usr/bin/env python3
"""FBQ-791 local lightweight prep: NBA game-level table, tip times, closing totals."""
import glob, json, math, os, sqlite3
from pathlib import Path
import duckdb
import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research/freebuff_runs/fbq791_work"
BOX = ROOT / "research/freebuff_runs/fbq491_work/box_all.pkl"
NBA_BASE = ROOT / "research/freebuff_runs/fs_nba_base.parquet"
GS_DIR = ROOT / "data/odds_api_historical/game_snapshots/sport=nba"
EVENTS = ROOT / "data/odds_api_historical/events/sport=nba/events.parquet"
ODDS_DB = ROOT / "data/odds_hist.db"

NAME2ABBR = {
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

def pair_key(a, b):
    return "|".join(sorted([str(a), str(b)]))

def main():
    # 1. box_all -> game level
    box = pd.read_pickle(BOX)
    for c in ["pts", "fgm", "fga", "tpm", "tpa", "fta", "tov", "oreb", "dreb", "min"]:
        box[c] = pd.to_numeric(box[c], errors="coerce").fillna(0.0)
    team = box.groupby(["gid", "season_label", "date_et", "team", "opp"], as_index=False).agg(
        pts=("pts", "sum"), fgm=("fgm", "sum"), fga=("fga", "sum"), tpm=("tpm", "sum"),
        tpa=("tpa", "sum"), fta=("fta", "sum"), tov=("tov", "sum"), oreb=("oreb", "sum"),
        dreb=("dreb", "sum"), tmin=("min", "sum"))
    team["team_efg"] = (team.fgm + 0.5 * team.tpm) / team.fga.replace(0, np.nan)
    denom = team.fga + 0.44 * team.fta + team.tov
    team["team_tov"] = team.tov / denom.replace(0, np.nan)
    team["poss"] = team.fga + 0.44 * team.fta + team.tov - team.oreb
    team["team_pace"] = np.where(team.tmin > 100, team.poss * 240.0 / team.tmin, np.nan)
    # opponent dreb for oreb rate
    opp = team[["gid", "team", "dreb"]].rename(columns={"team": "opp", "dreb": "opp_dreb"})
    team = team.merge(opp, on=["gid", "opp"], how="left")
    team["team_oreb_rate"] = team.oreb / (team.oreb + team.opp_dreb).replace(0, np.nan)
    # totals
    tg = team.groupby(["gid", "season_label", "date_et"], as_index=False).agg(
        actual_total=("pts", "sum"),
        game_efg=("team_efg", "mean"), game_tov=("team_tov", "mean"),
        game_oreb_rate=("team_oreb_rate", "mean"), game_pace=("team_pace", "mean"),
        fga=("fga", "sum"), fgm=("fgm", "sum"), tpm=("tpm", "sum"), fta=("fta", "sum"),
        tov=("tov", "sum"), oreb=("oreb", "sum"))
    # pairs
    tp = team.groupby("gid", as_index=False).team.apply(lambda s: pair_key(list(s)[0], list(s)[1]))
    tp = tp.rename(columns={"team": "pair"})
    tg = tg.merge(tp, on="gid", how="left")
    tg = tg.sort_values(["season_label", "date_et", "gid"]).reset_index(drop=True)
    print("box games by season:", tg.groupby("season_label").size().to_dict())
    print("game total mean:", float(tg.actual_total.mean()), "pace mean:", float(tg.game_pace.mean()))

    # validate pace proxy against fs_nba_base pace_game
    con = duckdb.connect()
    bx = con.execute(f"SELECT CAST(gid AS VARCHAR) gid, ANY_VALUE(pace_game) pace_game FROM read_parquet('{NBA_BASE}') GROUP BY 1").df()
    mv = tg.merge(bx, on="gid", how="inner")
    print("pace validation n=", len(mv), "corr=", float(mv.game_pace.corr(mv.pace_game)),
          "mean_diff=", float((mv.game_pace - mv.pace_game).mean()),
          "sd_diff=", float((mv.game_pace - mv.pace_game).std()))

    # 2. schedules/tip times
    ev = pd.read_parquet(EVENTS)
    ev["home_abbr"] = ev.home_team.map(NAME2ABBR)
    ev["away_abbr"] = ev.away_team.map(NAME2ABBR)
    ev["tip_utc"] = pd.to_datetime(ev.commence_time, utc=True, errors="coerce")
    ev["date_et"] = ev.tip_utc.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    ev["pair"] = [pair_key(a, b) for a, b in zip(ev.home_abbr, ev.away_abbr)]
    ev = ev.dropna(subset=["tip_utc", "home_abbr", "away_abbr"]).copy()
    ev = ev.sort_values("tip_utc").drop_duplicates(["date_et", "pair"], keep="last")
    ev = ev[["date_et", "pair", "tip_utc"]].copy()
    ev["src"] = "game_snapshots_events"
    # odds_hist events for 2023-24 (and fallback)
    c = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
    oe = pd.read_sql_query("SELECT commence_time, home, away FROM events WHERE sport='basketball_nba'", c)
    c.close()
    oe["home_abbr"] = oe.home.map(NAME2ABBR)
    oe["away_abbr"] = oe.away.map(NAME2ABBR)
    oe["tip_utc"] = pd.to_datetime(oe.commence_time, utc=True, errors="coerce")
    oe["date_et"] = oe.tip_utc.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    oe["pair"] = [pair_key(a, b) for a, b in zip(oe.home_abbr, oe.away_abbr)]
    oe = oe.dropna(subset=["tip_utc", "home_abbr", "away_abbr"]).copy()
    oe = oe.sort_values("tip_utc").drop_duplicates(["date_et", "pair"], keep="last")
    oe = oe[["date_et", "pair", "tip_utc"]].copy()
    oe["src"] = "odds_hist_events"
    sched = pd.concat([oe[oe.date_et < "2024-10-01"], ev], ignore_index=True)
    sched = sched.sort_values("tip_utc").drop_duplicates(["date_et", "pair"], keep="last").reset_index(drop=True)
    # fallback odds_hist for any missing 2024-26 games
    miss0 = tg.merge(sched, on=["date_et", "pair"], how="left")
    print("schedule coverage before fallback:", float(miss0.tip_utc.notna().mean()),
          "missing by season:", miss0[miss0.tip_utc.isna()].groupby("season_label").size().to_dict())
    # try fallback on date+pair
    oe2 = oe.copy()
    sb = sched.merge(oe2, on=["date_et", "pair"], how="left", suffixes=("", "_oe"))
    sb["tip_utc"] = sb.tip_utc.fillna(sb.tip_utc_oe)
    sb["src"] = np.where(sb.src_oe.notna() & sb.tip_utc_oe.notna() & (sb.src == "game_snapshots_events") & (sb.tip_utc == sb.tip_utc_oe), sb.src, sb.src)
    sched2 = pd.concat([sched, oe2[~oe2.set_index(["date_et", "pair"]).index.isin(sched.set_index(["date_et", "pair"]).index)]], ignore_index=True)
    sched2 = sched2.sort_values("tip_utc").drop_duplicates(["date_et", "pair"], keep="last").reset_index(drop=True)
    m = tg.merge(sched2, on=["date_et", "pair"], how="left")
    print("schedule coverage after odds_hist fallback:", float(m.tip_utc.notna().mean()),
          "missing by season:", m[m.tip_utc.isna()].groupby("season_label").size().to_dict(),
          "src by season:", m.groupby("season_label").src.value_counts(dropna=False).to_dict())
    # tip ET date consistency
    m["tip_date_et"] = m.tip_utc.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d") if m.tip_utc.notna().any() else None
    print("tip_date != date_et:", int((m.tip_date_et.notna() & (m.tip_date_et != m.date_et)).sum()))
    tg = m.copy()

    # 3. closing totals from game_snapshots
    files = sorted(glob.glob(str(GS_DIR / "*.parquet")))
    farr = "[" + ",".join("'" + p + "'" for p in files) + "]"
    q = f"""
    WITH t AS (
      SELECT event_id, home_team, away_team, commence_time, snapshot_ts, bookmaker,
             outcome, point, price
      FROM read_parquet({farr}, union_by_name=true)
      WHERE market='totals' AND point IS NOT NULL AND snapshot_ts < commence_time
    ), mx AS (
      SELECT event_id, max(snapshot_ts) ms FROM t GROUP BY 1
    )
    SELECT t.event_id, any_value(t.home_team) home_team, any_value(t.away_team) away_team,
           any_value(t.commence_time) commence_time, max(t.snapshot_ts) snapshot_ts,
           t.bookmaker, t.outcome, t.point, t.price
    FROM t JOIN mx ON t.event_id = mx.event_id AND t.snapshot_ts = mx.ms
    GROUP BY t.event_id, t.bookmaker, t.outcome, t.point, t.price
    """
    ct = con.execute(q).df()
    con.close()
    print("closing totals rows:", len(ct), "events:", ct.event_id.nunique())
    # consensus main close line per event: median point across rows, fair over prob from devig across books with both sides
    ct["point"] = pd.to_numeric(ct["point"], errors="coerce")
    ct["price"] = pd.to_numeric(ct["price"], errors="coerce")
    def am2imp(p):
        p = np.asarray(p, float)
        return np.where(p > 0, 100.0 / (p + 100.0), np.where(p < 0, (-p) / ((-p) + 100.0), np.nan))
    ct["imp"] = am2imp(ct["price"].to_numpy(float))
    ct["outcome_l"] = ct["outcome"].astype(str).str.lower()
    ct["home_abbr"] = ct.home_team.map(NAME2ABBR)
    ct["away_abbr"] = ct.away_team.map(NAME2ABBR)
    ct["tip_utc"] = pd.to_datetime(ct.commence_time, utc=True, errors="coerce")
    ct["date_et"] = ct.tip_utc.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    ct["pair"] = [pair_key(a, b) for a, b in zip(ct.home_abbr, ct.away_abbr)]
    # per event: median line, per-book devig fair over
    piv = ct[ct.outcome_l.isin(["over", "under"])].copy()
    piv["line_key"] = piv["point"].round(1)
    # choose modal line (median) per event; keep rows at that line
    modal = piv.groupby("event_id").line_key.median().rename("close_line").reset_index()
    j = piv.merge(modal, on="event_id", how="left")
    j = j[(j.line_key - j.close_line).abs() <= 0.01].copy()
    bk = j.pivot_table(index=["event_id", "bookmaker"], columns="outcome_l", values="imp", aggfunc="mean").reset_index()
    if "over" in bk.columns and "under" in bk.columns:
        bk["fair_over"] = bk["over"] / (bk["over"] + bk["under"])
        cons = bk.groupby("event_id").agg(close_const=("fair_over", "mean"), n_books_cl=("fair_over", "size")).reset_index()
    else:
        cons = pd.DataFrame(columns=["event_id", "close_const", "n_books_cl"])
    close = modal.merge(cons, on="event_id", how="left")
    meta = ct.groupby("event_id").agg(date_et=("date_et", "first"), pair=("pair", "first"),
                                      tip_utc=("tip_utc", "first"), close_snap=("snapshot_ts", "max")).reset_index()
    close = close.merge(meta, on="event_id", how="left")
    print("close totals events joined meta:", len(close), "date range:", close.date_et.min(), close.date_et.max(),
          "n_books median:", float(close.n_books_cl.median()))
    close_out = close[["event_id", "date_et", "pair", "tip_utc", "close_line", "close_const", "n_books_cl", "close_snap"]]
    close_out.to_parquet(OUT / "nba_close_totals.parquet", index=False)
    # join to games
    cj = tg.merge(close_out[["date_et", "pair", "close_line", "close_const", "n_books_cl"]], on=["date_et", "pair"], how="left")
    print("game close coverage by season:", cj.groupby("season_label").close_line.apply(lambda s: float(s.notna().mean())).to_dict(),
          "n matched:", cj.groupby("season_label").close_line.count().to_dict())
    # only keep one close per date/pair; check duplicates
    print("dup close keys:", int(close_out.duplicated(["date_et", "pair"]).sum()))
    tg = cj.copy()
    tg.to_parquet(OUT / "nba_games_raw.parquet", index=False)
    print("saved nba_games_raw rows", len(tg))

if __name__ == "__main__":
    main()
