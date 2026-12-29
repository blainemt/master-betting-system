import pandas as pd, numpy as np, re, unicodedata
q=pd.read_parquet('kalshi_nfl_rec_quotes.parquet')
q=q[(q.pregame==1)].copy()
q['ft']=pd.to_datetime(q.fetched_at, format='ISO8601'); q['st']=pd.to_datetime(q.start_utc)
q=q[q.ft<q.st]
q['event_id']=q.event_id.astype(str)
# last pregame snapshot per event x market
last=q.groupby(['event_id','market']).ft.transform('max')
L=q[q.ft==last].copy()
P=L.pivot_table(index=['event_id','start_utc','player','market','line'], columns='selection', values='price', aggfunc='last').dropna().reset_index()
P['nv_over']=P['over']/(P['over']+P['under'])
P['vig']=P['over']+P['under']-1
# main line = rung whose nv_over is closest to 0.5
P['d']=(P.nv_over-0.5).abs()
M=P.sort_values(['d','line']).groupby(['event_id','player','market']).head(1)
P.to_parquet('kalshi_ladders_last.parquet'); M.to_parquet('kalshi_main_last.parquet')
print('ladder rows',len(P),'main rows',len(M), 'player-games', P.groupby(['event_id','player']).ngroups)
rec=M[M.market=='PROP:player_receptions']; ryd=M[M.market=='PROP:player_reception_yds']
pairs=rec.merge(ryd,on=['event_id','player'],suffixes=('_rec','_ryd'))
print('same-player main pairs', len(pairs), 'events', pairs.event_id.nunique())
# outcomes
s=pd.read_csv('stats_pw.csv')
g=pd.read_csv('/workspace/master-betting/data/raw/nfl_games.csv'); g=g[g.season==2026][['espn','week','game_id']].copy(); g['espn']=g.espn.astype(str)
def norm(x):
    x=unicodedata.normalize('NFKD',str(x)).encode('ascii','ignore').decode().lower()
    x=re.sub(r"[\.'\-]",'',x); x=re.sub(r'\b(jr|sr|ii|iii|iv|v)\b','',x); return re.sub(r'\s+',' ',x).strip()
s['pn']=s.player_display_name.map(norm)
s=s.groupby(['game_id','pn']).agg(receptions=('receptions','sum'),receiving_yards=('receiving_yards','sum'),team=('team','first')).reset_index()
pairs=pairs.merge(g,left_on='event_id',right_on='espn',how='left')
pairs['pn']=pairs.player.map(norm)
pairs=pairs.merge(s,on=['game_id','pn'],how='left')
print('unmatched outcomes', pairs.receptions.isna().sum())
print(pairs[pairs.receptions.isna()][['event_id','player','week']].to_string())
pairs.to_parquet('main_pairs.parquet')
