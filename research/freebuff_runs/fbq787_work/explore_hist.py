import sqlite3, duckdb, pandas as pd, numpy as np, re, unicodedata
from pathlib import Path
ROOT=Path('/workspace/master-betting'); HERE=ROOT/'research/freebuff_runs'
def norm_name(s):
    s=unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().lower().strip()
    return re.sub(r'[^a-z ]','',s).replace('  ',' ')
def am2p(x):
    x=pd.to_numeric(x,errors='coerce')
    return np.where(x>0,100/(x+100), (-x)/((-x)+100))
con=sqlite3.connect(f'file:{ROOT}/data/odds_hist.db?mode=ro', uri=True)
df=pd.read_sql_query("SELECT sport,event_id,commence_time,book,market,player,line,over_price,under_price,snapshot_ts FROM prop_lines", con)
con.close()
print('raw rows',len(df))
df['ct']=pd.to_datetime(df['commence_time'],utc=True,errors='coerce')
df['st']=pd.to_datetime(df['snapshot_ts'],utc=True,errors='coerce')
df=df[df.ct.notna()&df.st.notna()&df.line.notna()&df.player.notna()].copy()
df=df[df.st<df.ct].copy()
print('pre-tip rows',len(df))
# last per book/event/player/market/line
df=df.sort_values('st').groupby(['sport','event_id','book','market','player','line'],as_index=False).tail(1)
po=am2p(df.over_price); pu=am2p(df.under_price)
df['raw_over']=po; df['fair_over']=po/(po+pu)
df['date']=df['ct'].dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d')
df['player_norm']=df['player'].map(norm_name)
g=df.groupby(['sport','event_id','date','player_norm','market','line']).agg(nbooks=('book','nunique'),fair=('fair_over','median'),raw_over=('raw_over','median'),player=('player','first'),ct=('ct','first')).reset_index()
print('consensus lines',len(g))
print(g.groupby(['sport','market']).agg(n=('line','size'),ev=('event_id','nunique'),nb=('nbooks','mean'),fair=('fair','mean')).to_string())
# ladder sizes
lad=g.groupby(['sport','event_id','player_norm','market']).size().rename('nrungs').reset_index()
print(lad.groupby(['sport','market'])['nrungs'].describe().to_string())
# join outcomes
db=duckdb.connect()
nba=db.execute(f"SELECT gid,date_et,season,stat,player,actual FROM read_parquet('{HERE}/fs_nba_base.parquet')").fetchdf()
nba['date']=nba['date_et'].astype(str).str[:10]; nba['player_norm']=nba['player'].map(norm_name)
nba_map=nba[nba.actual.notna()].drop_duplicates(['date','player_norm','stat']).rename(columns={'stat':'mkt'})
nba_map['market']='player_'+nba_map['mkt'].map({'pts':'points','reb':'rebounds','ast':'assists','tpm':'threes'})
nba_j=nba_map[['date','player_norm','market','actual','gid','season']]
nfl=db.execute(f"SELECT gid,date,season,market,player_key,actual FROM read_parquet('{HERE}/fs_parlay_legs.parquet') WHERE sport='NFL' AND price_source='book_contract'").fetchdf()
nfl['player_norm']=nfl['player_key'].map(norm_name)
nfl_map=nfl.drop_duplicates(['date','player_norm','market'])[['date','player_norm','market','actual','gid','season']]
nhl=db.execute(f"SELECT gid,date,season,market,player_key,actual FROM read_parquet('{HERE}/fs_parlay_legs.parquet') WHERE sport='NHL' AND price_source='book_contract'").fetchdf()
nhl['player_norm']=nhl['player_key'].map(norm_name)
nhl_map=nhl.drop_duplicates(['date','player_norm','market'])[['date','player_norm','market','actual','gid','season']]
outmap=pd.concat([nba_j,nfl_map,nhl_map],ignore_index=True)
outmap['sport']=np.where(outmap['market'].str.contains('rebound|assist|points|threes') & outmap['gid'].astype(str).str.startswith('4'),'basketball_nba',np.where(outmap['market'].str.startswith('player_rush|player_reception')|outmap['market'].isin(['player_receptions','player_reception_yds','player_rush_yds']),'americanfootball_nfl','icehockey_nhl'))
# better sport labels from map parts
nba_j['sport']='basketball_nba'; nfl_map['sport']='americanfootball_nfl'; nhl_map['sport']='icehockey_nhl'
outmap=pd.concat([nba_j,nfl_map,nhl_map],ignore_index=True)
m=g.merge(outmap,on=['sport','date','player_norm','market'],how='left',suffixes=('','_o'))
print('matched outcome frac',m.actual.notna().mean(), 'rows',len(m),'matched',m.actual.notna().sum())
print(m.groupby(['sport','market']).agg(n=('line','size'),matched=('actual','count')).to_string())
m['hit']=(m['actual']>m['line']).astype(float)
print(m[m.actual.notna()].groupby(['sport','market']).agg(n=('hit','size'),hit=('hit','mean'),n_ev=('gid','nunique'),seasons=('season',lambda s: sorted(s.dropna().unique()))).to_string())
