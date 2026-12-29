# Builds historical NBA prop dataset: market main line + no-vig prob + pregame player signals + outcome.
import pandas as pd, numpy as np, sqlite3, json, glob, os, unicodedata, re
def norm(s):
    s=unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().lower()
    s=re.sub(r'[^a-z ]','',s); s=re.sub(r'\b(jr|sr|ii|iii|iv)\b','',s); return ' '.join(s.split())
pf=pd.read_pickle('../../data/nba_factors/player_features.pkl')
names={}
for f in glob.glob('../../data/nba_factors/athletes/*.json'):
    j=json.load(open(f)); names[str(j['id'])]=j.get('displayName')
pf['pid']=pf['pid'].astype(str); pf['name']=pf.pid.map(names); pf['nk']=pf.name.map(lambda x: norm(x) if x else None)
pf['date']=pd.to_datetime(pf['date']); pf=pf.sort_values(['pid','date'])
pf=pf[pf.dnp==0].copy()
g=pf.groupby('pid')
for s in ['pts','reb','ast','tpm','min','tpa','fga']:
    sh=g[s].shift(1)
    pf[f'{s}_l10']=sh.groupby(pf.pid).rolling(10,min_periods=5).mean().reset_index(level=0,drop=True)
    pf[f'{s}_l20']=sh.groupby(pf.pid).rolling(20,min_periods=8).mean().reset_index(level=0,drop=True)
    pf[f'{s}_sd10']=sh.groupby(pf.pid).rolling(10,min_periods=5).std().reset_index(level=0,drop=True)
    pf[f'{s}_l3']=sh.groupby(pf.pid).rolling(3,min_periods=3).mean().reset_index(level=0,drop=True)
    pf[f'{s}_prev']=sh
pf['fg3pct_l5']=(g['tpm'].shift(1).groupby(pf.pid).rolling(5,min_periods=3).sum().reset_index(level=0,drop=True)/
  g['tpa'].shift(1).groupby(pf.pid).rolling(5,min_periods=3).sum().reset_index(level=0,drop=True))
pf['fg3pct_l40']=(g['tpm'].shift(1).groupby(pf.pid).rolling(40,min_periods=10).sum().reset_index(level=0,drop=True)/
  g['tpa'].shift(1).groupby(pf.pid).rolling(40,min_periods=10).sum().reset_index(level=0,drop=True))
pf['starter_prev']=g['starter'].shift(1)
pf.to_pickle('cache/pf_roll.pkl')
c=sqlite3.connect('file:../../data/odds_hist.db?mode=ro',uri=True)
pl=pd.read_sql("select event_id,commence_time,home,away,snapshot_ts,book,market,player,line,over_price,under_price from prop_lines where sport='basketball_nba'",c)
pl=pl[pl.snapshot_ts<=pl.commence_time]
pl=pl.sort_values('snapshot_ts').groupby(['event_id','book','market','player']).tail(1)
def imp(a):
    a=np.asarray(a,float); return np.where(a<0,-a/(-a+100),100/(a+100))
pl=pl.dropna(subset=['over_price','under_price'])
po,pu=imp(pl.over_price),imp(pl.under_price); pl['p_over']=po/(po+pu)
# modal line per event/player/market, avg prob at that line
mode=pl.groupby(['event_id','market','player','line']).agg(n=('book','size'),p_over=('p_over','mean'),ct=('commence_time','first')).reset_index()
mode=mode.sort_values('n').groupby(['event_id','market','player']).tail(1)
mode['date']=(pd.to_datetime(mode.ct)-pd.Timedelta(hours=8)).dt.normalize().dt.tz_localize(None)
mode['nk']=mode.player.map(norm)
mode['stat']=mode.market.map({'player_points':'pts','player_rebounds':'reb','player_assists':'ast','player_threes':'tpm'})
m=mode.merge(pf,on=['nk','date'],how='inner')
print('props',len(mode),'joined',len(m))
m['actual']=m.apply(lambda r:r[r.stat],axis=1)
m['over']=(m.actual>m.line).astype(int)
m.to_pickle('cache/hist_props.pkl')
print(m.groupby(['stat','season']).size())
