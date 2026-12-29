"""Step 1 (features only, NO outcomes joined): per (game, slot, player) main-line anchors.
Read-only: snapshots.db / master.db / odds_hist.db opened with mode=ro.
F  = 2026-27 forward capture (snapshots.db line_snapshot, scheduled slots T-6h,T-2h,T-60m,T-15m,T-3m), Pinnacle two-sided single-line anchor (live kalshi_alt.anchor path).
H  = odds_hist.db NBA 2023-26 historical snapshots, multi-book modal-line consensus (scout method).
Outputs anchors_F.pkl / anchors_H.pkl (no y)."""
import sqlite3, pandas as pd, numpy as np, time, sys
R='/workspace/master-betting'; OUT=f'{R}/research/model_continuous/lead_time_calib_2026-12-04'
SLOTS=['T-6h','T-2h','T-60m','T-15m','T-3m']
def prob(a): return 100/(a+100) if a>0 else -a/(100-a)

c=sqlite3.connect(f"file:{R}/data/snapshots.db?mode=ro",uri=True,timeout=30)
mx=c.execute("select max(id) from line_snapshot").fetchone()[0]; parts=[]
for lo in range(0,mx+1,250000):
    d=pd.read_sql("select id,source,league,event_id,market,player,selection,line,price,fetched_at,slot from line_snapshot where id>? and id<=? and league='nba' and market='PROP:player_points' and source='Pinnacle'",c,params=(lo,lo+250000))
    parts.append(d[d.slot.isin(SLOTS)])
p=pd.concat(parts); p['ts']=pd.to_datetime(p.fetched_at,utc=True,format='ISO8601')
m=sqlite3.connect(f"file:{R}/data/master.db?mode=ro",uri=True,timeout=30)
ev=pd.read_sql("select event_id,start_utc,home,away from events where league='nba'",m); ev['start']=pd.to_datetime(ev.start_utc,utc=True)
p=p.merge(ev[['event_id','start','home','away']],on='event_id',how='inner')
p['lead_h']=(p.start-p.ts).dt.total_seconds()/3600
rows=[]
for (e,s,pl),g in p.groupby(['event_id','slot','player']):
    if g.line.nunique()!=1: continue
    o=g[g.selection=='over']; u=g[g.selection=='under']
    if len(o)!=1 or len(u)!=1: continue
    a,b=prob(o.price.iloc[0]),prob(u.price.iloc[0])
    rows.append(dict(event_id=e,slot=s,player=pl,line=g.line.iloc[0],p_over_nv=a/(a+b),lead_h=g.lead_h.iloc[0],fetched_at=g.fetched_at.iloc[0],start=g.start.iloc[0],n_books=1))
F=pd.DataFrame(rows); F.to_pickle(f'{OUT}/anchors_F.pkl'); print('F',len(F),F.event_id.nunique(),F.groupby('slot').event_id.nunique().to_dict())

h=sqlite3.connect(f"file:{R}/data/odds_hist.db?mode=ro",uri=True,timeout=30)
d=pd.read_sql("select event_id,commence_time,snapshot_ts,book,player,line,over_price,under_price from prop_lines where sport='basketball_nba' and market='player_points' and over_price is not null and under_price is not null",h)
dec=lambda a: np.where(a>0,1+a/100,1+100/-a)
d['a']=1/dec(d.over_price.values); d['b']=1/dec(d.under_price.values); d['pn']=d.a/(d.a+d.b)
d['lead_h']=(pd.to_datetime(d.commence_time,utc=True)-pd.to_datetime(d.snapshot_ts,utc=True)).dt.total_seconds()/3600
g=d.groupby(['event_id','snapshot_ts','player','line']).agg(nb=('book','nunique'),p=('pn','mean'),lead_h=('lead_h','first')).reset_index()
g['dist']=(g.p-0.5).abs(); g=g.sort_values(['event_id','snapshot_ts','player','nb','dist'],ascending=[True,True,True,False,True])
H=g.groupby(['event_id','snapshot_ts','player']).head(1).rename(columns={'p':'p_over_nv','nb':'n_books'}).drop(columns='dist')
H.to_pickle(f'{OUT}/anchors_H.pkl'); print('H',len(H),H.event_id.nunique())
