#!/usr/bin/env python3
import sqlite3, pandas as pd, numpy as np, re, unicodedata, gc
def norm_name(x):
    x=unicodedata.normalize('NFKD',str(x)).encode('ascii','ignore').decode().lower()
    x=re.sub(r'\([^)]*\)',' ',x); x=re.sub(r'\btotal\b',' ',x)
    x=re.sub(r'\b(jr|sr|ii|iii|iv|v)\.?\b',' ',x); x=re.sub(r'\b([a-z])\.',r'\1 ',x)
    x=re.sub(r'[^a-z0-9 ]',' ',x); return re.sub(r'\s+',' ',x).strip()
def am2p(a):
    a=np.asarray(a,float); out=np.full(a.shape,np.nan)
    pos=a>0; neg=a<0; out[pos]=100/(a[pos]+100); out[neg]=(-a[neg])/((-a[neg])+100)
    return out
con=sqlite3.connect('file:/workspace/master-betting/data/odds_hist.db?mode=ro', uri=True); con.execute('PRAGMA query_only=ON')
me=pd.read_sql_query("select event_id from prop_lines group by event_id having count(distinct snapshot_ts)>=3",con)
ids=tuple(me.event_id)
d=pd.read_sql_query(f"select event_id,sport,commence_time,book,market,player,line,over_price,under_price,snapshot_ts from prop_lines where event_id in ({','.join(['?']*len(ids))})",con,params=ids)
d['pn']=d.player.map(norm_name)
d['snap']=pd.to_datetime(d.snapshot_ts,utc=True); d['ct']=pd.to_datetime(d.commence_time,utc=True)
d=d[d.snap<=d.ct].copy()
d['po']=am2p(d.over_price.values); d['pu']=am2p(d.under_price.values)
d['overround']=d.po+d.pu; d['pnv']=d.po/(d.po+d.pu)
d['lead_min']=(d.ct-d.snap).dt.total_seconds()/60
d['date_et']=d.ct.dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d')
yy=np.where(d.date_et.str[5:7].astype(int).values>=8,d.date_et.str[:4].astype(int).values,d.date_et.str[:4].astype(int).values-1)
d['season']=[f"{y}-{str((y+1)%100).zfill(2)}" for y in yy]
d['ms']=d.market
# snapshot positions per event
srank=d[['event_id','snap']].drop_duplicates().sort_values(['event_id','snap'])
srank['ev_pos']=srank.groupby('event_id').cumcount()+1
d=d.merge(srank,on=['event_id','snap'],how='left')
grp=['event_id','snap','ms','pn','line']
g=d.groupby(grp)['pnv'].agg(['sum','count']).rename(columns={'sum':'psum','count':'nb'}).reset_index()
d=d.merge(g,on=grp,how='left')
d['peers']=d.nb-1
d['cons']=np.where(d.peers>=2,(d.psum-d.pnv)/d.peers,np.nan)
d['dev']=d.pnv-d.cons
# book-level next snapshot values: need align by event/book/ms/pn (line may change)
d=d.sort_values(['event_id','book','ms','pn','snap'])
key=['event_id','book','ms','pn']
g2=d.groupby(key,sort=False)
for c in ['line','over_price','under_price','po','pu','pnv','snap','ev_pos','lead_min']:
    d['next_'+c]=g2[c].shift(-1)
    d['prev_'+c]=g2[c].shift(1)
d['has_next']=d.next_snap.notna()
gaps=[]
print('rows',len(d),'keys',d.groupby(key).ngroups)
print('by ev_pos',d.ev_pos.value_counts().sort_index().to_dict())
print('cons share by ev_pos',d.groupby('ev_pos').cons.apply(lambda x:x.notna().mean()).round(3).to_dict())
print('dev quantiles all', d.dev.quantile([.01,.05,.5,.95,.99]).round(4).to_dict())
for pos in [1,2,3]:
    x=d[d.ev_pos==pos].dev
    print('pos',pos,'dev q',x.quantile([.01,.05,.5,.95,.99]).round(4).to_dict(),'|dev|>2pp',round((x.abs()>0.02).mean(),4),'>3pp',round((x.abs()>0.03).mean(),4))
# reversion for pos1/pos2: next dev (book pnv - next consensus?) compute next cons via merge
g_next=d[['event_id','book','snap','ms','pn','line','cons']].drop_duplicates(['event_id','book','snap','ms','pn','line']).rename(columns={'snap':'next_snap','line':'next_line','cons':'next_cons'})
d=d.merge(g_next,on=['event_id','book','next_snap','ms','pn','next_line'],how='left')
# above merge name line conflict; easier compute next_dev = pnv_next - next_cons from merged column next_cons
d['next_dev']=d.next_pnv-d.next_cons
d['d_dev']=d.next_dev-d.dev
# restrict transitions
tr=d[d.has_next].copy()
print('transitions',len(tr),'by season',tr.groupby('season').size().to_dict())
# conflict flags on transitions
tr['one_sided']=(tr.line==tr.next_line)&(((tr.over_price!=tr.next_over_price)&(tr.under_price==tr.next_under_price))|((tr.over_price==tr.next_over_price)&(tr.under_price!=tr.next_under_price)))
tr['line_chg_prices_same']=(tr.line!=tr.next_line)&(tr.over_price==tr.next_over_price)&(tr.under_price==tr.next_under_price)
tr['same_all']=(tr.line==tr.next_line)&(tr.over_price==tr.next_over_price)&(tr.under_price==tr.next_under_price)
print('flags one_sided',tr.one_sided.mean().round(4),'line_chg_prices_same',tr.line_chg_prices_same.mean().round(4),'same_all',tr.same_all.mean().round(4))
print('hold>1.12', (tr.overround>1.12).mean().round(4), 'hold>1.15',(tr.overround>1.15).mean().round(4))
# reversion by |dev| bucket for pos1->pos2 and pos2->pos3, and consensus aligned
for pos in [1,2]:
    x=tr[(tr.ev_pos==pos)&tr.cons.notna()&tr.next_cons.notna()].copy()
    if len(x)==0: continue
    print(f"--- pos{pos}->next n={len(x)} gap_h median={x.gap_h.median() if 'gap_h' in x else ((x.next_snap-x.snap).dt.total_seconds()/3600).median():.2f}")
    for lab,mask in [('all',np.ones(len(x),bool)),('dev<-5pp',x.dev<-0.05),('dev<-3pp',x.dev<-0.03),('dev<-2pp',x.dev<-0.02),('dev>+2pp',x.dev>0.02),('dev>+3pp',x.dev>0.03),('dev>+5pp',x.dev>0.05)]:
        z=x[mask]
        if len(z)<5: continue
        slope=np.polyfit(z.dev,z.next_dev,1)[0] if len(z)>2 and z.dev.std()>0 else np.nan
        print(f"  {lab:10s} n={len(z):6d} dev={z.dev.mean():+.4f} next_dev={z.next_dev.mean():+.4f} abs_keep={z.next_dev.abs().mean()/(z.dev.abs().mean()+1e-9):.3f} cons_move={(z.next_cons-z.cons).mean():+.4f} book_move={(z.next_pnv-z.pnv).mean():+.4f} slope={slope:.3f}")
    print('  slope all',np.polyfit(x.dev,x.next_dev,1)[0].round(4))
# does book move toward consensus? compare next_dev vs dev regression
x=tr[(tr.ev_pos==1)&tr.cons.notna()&tr.next_cons.notna()].copy()
print('corr dev next_dev', x[['dev','next_dev']].corr().iloc[0,1].round(4))
x2=tr[(tr.ev_pos==2)&tr.cons.notna()&tr.next_cons.notna()].copy()
print('corr pos2 dev next_dev', x2[['dev','next_dev']].corr().iloc[0,1].round(4))
# gap hours
tr['gap_h']=(tr.next_snap-tr.snap).dt.total_seconds()/3600
print('gap_h by pos', tr.groupby('ev_pos').gap_h.median().to_dict())
print('pos1->2 dev>2pp examples n', ((tr.ev_pos==1)&(tr.dev.abs()>0.02)).sum(), 'pos2->3', ((tr.ev_pos==2)&(tr.dev.abs()>0.02)).sum())