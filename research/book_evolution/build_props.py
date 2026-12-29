"""Build NBA cross-book prop panel 2023-24..2025-26 (odds_hist last pregame snapshot) joined to box-score outcomes. -> data/props_panel.parquet"""
import sqlite3, json, glob, re, os, numpy as np, pandas as pd
c=sqlite3.connect('file:/workspace/master-betting/data/odds_hist.db?mode=ro',uri=True)
q=pd.read_sql("select event_id,commence_time,home,away,snapshot_ts,book,market,player,line,over_price,under_price from prop_lines where sport='basketball_nba'",c)
q=q[q.snapshot_ts<=q.commence_time]
q=q.sort_values('snapshot_ts').groupby(['event_id','book','market','player']).tail(1)
q['date']=pd.to_datetime(q.commence_time).dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d')
q['mins_before']=(pd.to_datetime(q.commence_time)-pd.to_datetime(q.snapshot_ts)).dt.total_seconds()/60
def nn(s): s=str(s).lower(); s=re.sub(r"[\.\'\-]",'',s); s=re.sub(r'\s+(jr|sr|ii|iii|iv)$','',s.strip()); return re.sub(r'\s+',' ',s)
q['pn']=q.player.map(nn)
pf=pd.read_pickle('/workspace/master-betting/data/nba_factors/player_features.pkl')[['gid','pid','team','dnp','min','pts','reb','ast','tpm','date','season','starter']]
names={}
for f in glob.glob('/workspace/master-betting/data/nba_factors/athletes/*.json'):
    try: j=json.load(open(f)); names[str(j['id'])]=j.get('displayName')
    except Exception: pass
pf['pn']=pf.pid.astype(str).map(names).map(nn)
print('pf rows',len(pf),'named',pf.pn.notna().mean())
pf=pf.dropna(subset=['pn'])
pf=pf.sort_values('date')
pl=pf[pf.dnp==0].copy()
for st in ['pts','reb','ast','tpm']:
    pl[f'l3_{st}']=pl.groupby('pid')[st].transform(lambda x:x.shift(1).rolling(3,min_periods=3).mean())
pf=pf.merge(pl[['gid','pid']+[f'l3_{s}' for s in ['pts','reb','ast','tpm']]],on=['gid','pid'],how='left')
pf['avgmin']=pf.groupby(['pid','season'])['min'].transform(lambda x:x.shift(1).expanding().mean())
out=pf[(pf.dnp==1)&(pf.avgmin>=28)].groupby(['gid','team']).size().rename('n_star_out').reset_index()
pf=pf.merge(out,on=['gid','team'],how='left'); pf['n_star_out']=pf.n_star_out.fillna(0)
m=q.merge(pf,on=['date','pn'],how='inner')
mk={'player_points':'pts','player_rebounds':'reb','player_assists':'ast','player_threes':'tpm'}
m['stat']=np.select([m.market==k for k in mk],[m[v] for v in mk.values()],np.nan)
m['l3']=np.select([m.market==k for k in mk],[m['l3_'+v] for v in mk.values()],np.nan)
m=m[(m.dnp==0)&m.stat.notna()&m.over_price.notna()&m.under_price.notna()]
m['season_lbl']=np.where(m.date<'2024-08-01','2023-24',np.where(m.date<'2025-08-01','2024-25','2025-26'))
m.to_parquet('data/props_panel.parquet',index=False)
print(len(q),'quotes ->',len(m),'joined'); print(m.groupby(['season_lbl','book']).size().unstack(0))
print(m.mins_before.describe())
