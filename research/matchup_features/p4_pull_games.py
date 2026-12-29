"""Phase 4 pull (read-only, nice): graded Kalshi NBA/NHL game-market rows (SPREAD/TOTAL/ML) Nov 15+ from pick_log -> scratch_p4_games.pkl.
Targeted query, mode=ro. Market baseline = venue_implied (Kalshi ask for the leg)."""
import sqlite3, pandas as pd
c = sqlite3.connect('file:/workspace/master-betting/data/master.db?mode=ro', uri=True, timeout=30)
q = """select id, shown_at, lower(league) league, event_id, market, selection, line, venue, venue_implied, market_nv, result, start_utc, leg_key
from pick_log where venue='Kalshi' and market in ('SPREAD','TOTAL','ML') and lower(league) in ('nba','nhl') and result in ('win','loss')
and shown_at >= '2026-11-14' """
d = pd.read_sql(q, c); c.close()
d['start'] = pd.to_datetime(d.start_utc, utc=True, format='ISO8601', errors='coerce'); d['shown'] = pd.to_datetime(d.shown_at, utc=True, format='ISO8601', errors='coerce')
d = d[d.shown < d.start]
d['pt_date'] = d.start.dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d')
d['y'] = (d.result == 'win').astype(int)
d.drop(columns=['start', 'shown']).to_pickle('/workspace/master-betting/research/matchup_features/scratch_p4_games.pkl')
print(len(d)); print(d.groupby(['league', 'market']).agg(n=('id', 'size'), games=('event_id', 'nunique'), mn=('pt_date', 'min'), mx=('pt_date', 'max'), px=('venue_implied', 'median')))
print(d.venue_implied.describe())
