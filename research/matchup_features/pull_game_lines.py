"""Read-only: NBA/NHL pregame spread/total captures from data/game_lines.db (ESPN/DraftKings pregame captures, with fetched_at)
for Nov 2026+, joined to ESPN event ids via game_events.source_event_id. Small scratch output."""
import sqlite3, pandas as pd
c = sqlite3.connect('file:/workspace/master-betting/data/game_lines.db?mode=ro', uri=True, timeout=10)
q = """select l.sport, l.game_date, l.event_key, l.home, l.away, l.market, l.line, l.fetched_at, e.source_event_id
from game_lines l left join game_events e on e.event_key=l.event_key
where l.sport in ('NBA','NHL') and l.game_date>='2026-11-10' and l.market in ('spread','total') and l.is_open=0 and l.is_close=0 and l.line is not null"""
d = pd.read_sql(q, c); c.close()
d.to_pickle('/workspace/master-betting/research/matchup_features/scratch_game_lines.pkl')
print(len(d), d.groupby('sport').source_event_id.nunique(), d.source_event_id.isna().mean())
print(d.head(4).to_string())
