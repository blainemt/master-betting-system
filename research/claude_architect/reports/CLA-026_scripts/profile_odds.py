"""CLA-026: read-only profile of NFL Odds API historical parquet. No SQLite."""
import glob
import os

import duckdb

os.chdir("/workspace/master-betting")
c = duckdb.connect()
B = "data/odds_api_historical"

for kind in [
    "game_snapshots/sport=nfl",
    "event_odds/sport=nfl/kind=open",
    "event_odds/sport=nfl/kind=close",
    "events/sport=nfl",
    "targets/sport=nfl",
]:
    g = f"{B}/{kind}/*.parquet"
    files = glob.glob(g)
    print("==", kind, len(files))
    if not files:
        continue
    r = f"read_parquet('{g}', union_by_name=true)"
    cols = [x[0] for x in c.sql(f"describe select * from {r}").fetchall()]
    print(cols)
    print("rows", c.sql(f"select count(*) from {r}").fetchone()[0])
    if "commence_time" in cols:
        print(c.sql(f"select min(commence_time), max(commence_time) from {r}").fetchone())
    eid = "event_id" if "event_id" in cols else ("id" if "id" in cols else None)
    mk = "market" if "market" in cols else ("market_key" if "market_key" in cols else None)
    bk = "bookmaker" if "bookmaker" in cols else ("book" if "book" in cols else "bookmaker_key")
    if eid:
        print("events", c.sql(f"select count(distinct {eid}) from {r}").fetchone()[0])
    if mk:
        print(c.sql(
            f"select {mk}, count(*) n, count(distinct {eid}) ev, count(distinct {bk}) books "
            f"from {r} group by 1 order by n desc"
        ).df().to_string())
    print(c.sql(f"select * from {r} limit 3").df().T.to_string())
