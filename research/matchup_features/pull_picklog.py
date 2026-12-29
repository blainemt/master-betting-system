"""Read-only pull of settled NBA pick_log rows (first pregame forecast per contract) into a scratch pickle.
master.db opened with mode=ro; one light query bounded by id range."""
import sqlite3, pandas as pd
c = sqlite3.connect('file:/workspace/master-betting/data/master.db?mode=ro', uri=True, timeout=60)
mx = list(c.execute('select max(id) from pick_log'))[0][0]
q = f"""select id,shown_at,league,event_id,player,market,selection,line,venue,venue_implied,model_prob,cal_p,market_nv,
projected_stat,projection_margin_sd,result,actual,start_utc,leg_key,model_version
from pick_log where id>{mx-400000} and league='NBA' and venue in ('Dabble','Kalshi') and result in ('win','loss')"""
df = pd.read_sql(q, c)
c.close()
df['start'] = pd.to_datetime(df.start_utc, utc=True, errors='coerce')
df['shown'] = pd.to_datetime(df.shown_at, utc=True, errors='coerce')
df = df[df.shown < df.start]
df = df.sort_values(['shown', 'id']).drop_duplicates(['venue', 'leg_key'], keep='first')
df['pt_date'] = df.start.dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d')
df['y'] = (df.result == 'win').astype(int)
df.to_pickle('/workspace/master-betting/research/matchup_features/scratch_picklog_nba.pkl')
print(len(df), df.pt_date.min(), df.pt_date.max())
print(df.groupby('venue').size())
print(df[df.venue=='Dabble'].market.value_counts().head(20))
print(df[df.venue=='Dabble'].head(3).T)
