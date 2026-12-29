#!/usr/bin/env python3
import sqlite3, pandas as pd, numpy as np, re, unicodedata, gc, time, sys
t0=time.time()
def norm_name(x):
    x=unicodedata.normalize('NFKD',str(x)).encode('ascii','ignore').decode().lower()
    x=re.sub(r'\([^)]*\)',' ',x); x=re.sub(r'\btotal\b',' ',x)
    x=re.sub(r'\b(jr|sr|ii|iii|iv|v)\.?\b',' ',x); x=re.sub(r'\b([a-z])\.',r'\1 ',x)
    x=re.sub(r'[^a-z0-9 ]',' ',x); return re.sub(r'\s+',' ',x).strip()
def am2p(a):
    a=np.asarray(a,float)
    out=np.full(a.shape, np.nan, dtype=float)
    pos=a>0; neg=a<0
    out[pos]=100.0/(a[pos]+100.0)
    out[neg]=(-a[neg])/((-a[neg])+100.0)
    return out
smap={'basketball_nba':('NBA',{'player_points':'NBA_points','player_rebounds':'NBA_rebounds','player_assists':'NBA_assists','player_threes':'NBA_threes'}),
      'icehockey_nhl':('NHL',{'player_points':'NHL_points','player_shots_on_goal':'NHL_sog'}),
      'americanfootball_nfl':('NFL',{'player_reception_yds':'NFL_reception_yds','player_receptions':'NFL_receptions','player_rush_yds':'NFL_rush_yds'})}
con=sqlite3.connect('file:/workspace/master-betting/data/odds_hist.db?mode=ro', uri=True)
con.execute('PRAGMA query_only=ON')
for sport,(tag,mm) in smap.items():
    d=pd.read_sql_query("select event_id,commence_time,book,market,player,line,over_price,under_price,snapshot_ts from prop_lines where sport=?",con,params=(sport,))
    d['pn']=d.player.map(norm_name)
    d['ms']=d.market.map(mm)
    d['snap']=pd.to_datetime(d.snapshot_ts,utc=True)
    d['ct']=pd.to_datetime(d.commence_time,utc=True)
    d=d[d.snap<=d.ct].copy()
    d['po']=am2p(d.over_price.values)
    d['pu']=am2p(d.under_price.values)
    ok=d.po.between(.01,.99)&d.pu.between(.01,.99)&(d.over_price.abs()<=5000)&(d.under_price.abs()<=5000)
    d=d[ok].copy()
    ov=d.po+d.pu
    d['overround']=ov
    d=d[(ov>=.98)&(ov<=1.5)].copy()
    d['pnv']=d.po/(d.po+d.pu)
    d['lead_min']=(d.ct-d.snap).dt.total_seconds()/60.0
    d['date_et']=d.ct.dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d')
    yy=np.where(d.date_et.str[5:7].astype(int).values>=8, d.date_et.str[:4].astype(int).values, d.date_et.str[:4].astype(int).values-1)
    d['season']=pd.Series([f"{y}-{str((y+1)%100).zfill(2)}" for y in yy], index=d.index)
    d['ns']=d.groupby('event_id').snap.transform('nunique')
    d=d.sort_values(['event_id','snap','book','ms','pn','line'])
    d['pos']=d.groupby(['event_id','book','ms','pn','line']).cumcount()+1
    # per event snapshot rank (global snapshot position)
    srank=d[['event_id','snap']].drop_duplicates().sort_values(['event_id','snap'])
    srank['ev_pos']=srank.groupby('event_id').cumcount()+1
    d=d.merge(srank,on=['event_id','snap'],how='left')
    grp=['event_id','snap','ms','pn','line']
    g=d.groupby(grp)['pnv'].agg(['sum','count']).rename(columns={'sum':'psum','count':'nb'}).reset_index()
    d=d.merge(g,on=grp,how='left')
    d['peers']=d.nb-1
    d['cons']=np.where(d.peers>=2,(d.psum-d.pnv)/d.peers,np.nan)
    d['dev']=d.pnv-d.cons
    d['edge_over']=d.cons-d.po
    d['edge_under']=(1-d.cons)-d.pu
    d['edge']=np.maximum(d.edge_over,d.edge_under)
    d['side']=np.where(d.edge_over>=d.edge_under,'over','under')
    d['side_raw_p']=np.where(d.side=='over',d.po,d.pu)
    d['side_fair']=np.where(d.side=='over',d.cons,1-d.cons)
    b=pd.read_parquet(f'research/freebuff_runs/fs_parlay_work/stage/fs_parlay_base_{tag}.parquet',columns=['event_id','player','market_short','line','y_over','actual'])
    b['pn']=b.player.map(norm_name); b['line']=pd.to_numeric(b.line,errors='coerce')
    b=b.drop_duplicates(['event_id','market_short','pn','line']).rename(columns={'market_short':'ms'})
    d=d.merge(b[['event_id','ms','pn','line','y_over','actual']],on=['event_id','ms','pn','line'],how='left')
    d['y_side']=np.where(d.side=='over',d.y_over,1-d.y_over)
    print('===',sport,'rows',len(d),'cons rows',int(d.cons.notna().sum()),'multi rows',int((d.ns>=3).sum()),'multi events',d[d.ns>=3].event_id.nunique())
    for th in [0.02,0.03,0.05,0.08]:
        c=d[(d.cons.notna())&(d.edge>=th)&d.y_side.notna()]
        tot=min(len(c),999999)
        print(' edge>=',th,'rows',len(c),'keys',c[['event_id','ms','pn','line']].drop_duplicates().shape[0],'mean edge',round(c.edge.mean(),4),'hit',round(c.y_side.mean(),3),'fair',round(c.side_fair.mean(),3),'rawp',round(c.side_raw_p.mean(),4),'ROI',round((c.y_side/c.side_raw_p-1).mean(),4))
        print('   seas', c.groupby('season').apply(lambda z: pd.Series({'n':len(z),'hit':z.y_side.mean(),'fair':z.side_fair.mean(),'edge':z.edge.mean(),'roi':(z.y_side/z.side_raw_p-1).mean()}),include_groups=False).round(3).to_dict('index'))
    mm=d[d.ns>=3]
    print(' multi by season', mm.drop_duplicates('event_id').groupby('season').event_id.nunique().to_dict())
    del d,b; gc.collect()
con.close()
print('elapsed',round(time.time()-t0,1))
