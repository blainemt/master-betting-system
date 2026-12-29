"""Read-only: fetch projected_stat / projection_margin_sd for the calib slice rows by rowid (cheap), save NBA+NHL Dabble slices."""
import sqlite3, pandas as pd
D = '/workspace/master-betting/research/matchup_features'
d = pd.read_pickle('/tmp/calib_df.pkl')
d = d[(d.venue == 'Dabble') & d.league.isin(['nba', 'nhl'])][['id', 'shown_at', 'league', 'event_id', 'player', 'market', 'selection', 'line', 'venue',
     'venue_implied', 'model_prob', 'cal_p', 'market_nv', 'result', 'start_utc', 'leg_key', 'pt_date', 'y']]
c = sqlite3.connect('file:/workspace/master-betting/data/master.db?mode=ro', uri=True, timeout=30)
ids = d.id.astype(int).tolist(); out = []
for i in range(0, len(ids), 900):
    ch = ids[i:i + 900]
    out += c.execute(f"select id, projected_stat, projection_margin_sd from pick_log where id in ({','.join('?'*len(ch))})", ch).fetchall()
c.close()
p = pd.DataFrame(out, columns=['id', 'projected_stat', 'proj_sd'])
d = d.merge(p, on='id', how='left')
d[d.league == 'nba'].to_pickle(f'{D}/scratch_calib_nba_dabble.pkl')
d[d.league == 'nhl'].to_pickle(f'{D}/scratch_calib_nhl_dabble.pkl')
print(d.groupby('league').agg(n=('id', 'size'), mp=('model_prob', 'count'), ps=('projected_stat', 'count')))
