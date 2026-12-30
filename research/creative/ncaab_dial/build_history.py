#!/usr/bin/env python3
"""Men's NCAAB historical closing-line table. NCAAB only.
Current-season rows on/after 2026-12-28 are dropped (holdout)."""
import json, sqlite3
import numpy as np, pandas as pd
from pathlib import Path
ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research/creative/ncaab_dial"
SKIP = {"teamrankings", "numberfire", "accuscore", "opening"}

def consensus_old():
    db = sqlite3.connect("/tmp/ncaabck/ncaab_odds_ckpt.sqlite")
    rows = []
    for payload, in db.execute("select payload from done where status='ok'"):
        rows.extend(json.loads(payload))
    d = pd.DataFrame(rows)
    d["book_l"] = d.book.astype(str).str.lower()
    out = []
    for gid, g in d.groupby("game_id"):
        cons = g[g.book_l == "consensus"]
        src = cons if len(cons) else g[~g.book_l.isin(SKIP)]
        if not len(src):
            continue
        out.append(dict(game_id=int(gid), season=int(g.season.iloc[0]),
                        home_spread=pd.to_numeric(src.home_spread, errors="coerce").median(),
                        total=pd.to_numeric(src.total, errors="coerce").median(),
                        n_books=int(src.book_l.nunique()), line_src="espn_backfill"))
    return pd.DataFrame(out)

def scores_old():
    parts = []
    for s in range(2014, 2021):
        d = pd.read_parquet(ROOT / f"data/lake/sport=ncaab/table=schedule/season={s}/part.parquet")
        d = d[d.status_type_completed == True]
        parts.append(pd.DataFrame(dict(
            game_id=d.game_id.astype("int64"), season=s,
            game_day=pd.to_datetime(d.game_date).dt.strftime("%Y-%m-%d"),
            start_utc=pd.to_datetime(d.start_date, utc=True, errors="coerce"),
            neutral=d.neutral_site.fillna(False).astype(bool),
            home_id=d.home_id, away_id=d.away_id,
            home_score=pd.to_numeric(d.home_score, errors="coerce"),
            away_score=pd.to_numeric(d.away_score, errors="coerce"),
            home_conf=d.home_conference_id, away_conf=d.away_conference_id,
            venue_id=d.venue_id, venue_state=d.venue_address_state,
            home_h1=np.nan, away_h1=np.nan)))
    return pd.concat(parts, ignore_index=True)

def later():
    g = pd.read_parquet(ROOT / "data/cbb/games.parquet")
    g = g[g.final == True].copy()
    c = pd.read_parquet(ROOT / "data/cbb/closing_lines.parquet")
    c = c.groupby(["game_id", "season"], as_index=False).agg(
        home_spread=("home_spread", "median"), total=("total", "median"))
    c["line_src"] = "cbb_closing"
    sched = []
    for s in range(2023, 2028):
        p = ROOT / f"data/cbb/schedule_{s}.parquet"
        if p.exists():
            sched.append(pd.read_parquet(p, columns=["game_id", "venue_id", "venue_address_state"]))
    sc = pd.concat(sched).drop_duplicates("game_id")
    g = g.merge(sc, on="game_id", how="left")
    base = pd.DataFrame(dict(
        game_id=g.game_id.astype("int64"), season=g.season.astype(int), game_day=g.game_day.astype(str),
        start_utc=pd.to_datetime(g.start_utc, utc=True), neutral=g.neutral.fillna(False).astype(bool),
        home_id=g.home_id, away_id=g.away_id, home_score=g.home_score, away_score=g.away_score,
        home_conf=g.home_conference, away_conf=g.away_conference, venue_id=g.venue_id,
        venue_state=g.venue_address_state, home_h1=g.home_h1, away_h1=g.away_h1))
    return base.merge(c, on=["game_id", "season"], how="left")

def main():
    old = scores_old().merge(consensus_old(), on=["game_id", "season"], how="left")
    df = pd.concat([old, later()], ignore_index=True)
    df = df[df.home_score.notna() & df.away_score.notna()].copy()
    df = df[~((df.season == 2027) & (df.game_day >= "2026-12-28"))]
    df["margin_home"] = df.home_score - df.away_score
    df["total_pts"] = df.home_score + df.away_score
    df.to_parquet(OUT / "history_games.parquet", index=False)
    cov = df.groupby("season").agg(
        games=("game_id", "size"),
        spread=("home_spread", lambda x: round(float(x.notna().mean()), 3)),
        total=("total", lambda x: round(float(x.notna().mean()), 3)),
        h1=("home_h1", lambda x: round(float(x.notna().mean()), 3)),
        d0=("game_day", "min"), d1=("game_day", "max"))
    print(cov.to_string())

if __name__ == "__main__":
    main()
