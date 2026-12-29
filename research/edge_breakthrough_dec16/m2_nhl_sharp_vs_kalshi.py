"""Mission 2: sharp-book (devigged multi-book consensus, odds_hist.db read-only) vs real Kalshi ask, NHL player points, Oct 2026 overlap only."""
import sqlite3, pandas as pd, numpy as np, os, sys, unicodedata
H=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,H); from common import *
c=sqlite3.connect('file:/workspace/master-betting/data/odds_hist.db?mode=ro',uri=True)
p=pd.read_sql("select commence_time,book,market,player,line,over_price,under_price,snapshot_ts from prop_lines where sport='icehockey_nhl' and commence_time>'2026-10' and market='player_points'",c)
def dec(a): a=np.asarray(a,float); return np.where(a>0,1+a/100,1+100/np.abs(a)) if np.nanmax(np.abs(a))>20 else a
p['io']=1/dec(p.over_price); p['iu']=1/dec(p.under_price)
p=p.sort_values('snapshot_ts').groupby(['commence_time','book','player','line']).tail(1)
p['fo']=p.io/(p.io+p.iu)
p['date']=(pd.to_datetime(p.commence_time)-pd.Timedelta(hours=8)).dt.strftime('%Y-%m-%d')
norm=lambda s: unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().lower().strip()
p['pk']=p.player.map(norm)
cons=p.groupby(['date','pk','line']).agg(fair_over=('fo','median'),nbooks=('book','nunique'),commence=('commence_time','first'),snap=('snapshot_ts','max')).reset_index()
f=pd.read_parquet('/workspace/master-betting/research/freebuff_runs/fs_parlay_forward_legs.parquet')
f=f[(f.sport=='NHL')&(f.market=='points')].copy(); f['pk']=f.player_key.map(norm); f['bline']=f.line-0.5
m=f.merge(cons,left_on=['date','pk','bline'],right_on=['date','pk','line'],how='inner',suffixes=('','_b'))
m['fair_side']=np.where(m.side=='YES',m.fair_over,1-m.fair_over)
m['gap']=m.fair_side-m.ask
print('matched legs',len(m),'games',m.gid.nunique(),'dates',m.date.nunique())
if len(m):
    print(m[['side','ask','fair_side','gap','hit']].describe().round(3).to_string())
    for name,g in (('all',m),('gap>fee',m[m.gap>fee(m.ask)]),('gap>0',m[m.gap>0])):
        if len(g)<10: print(name,len(g)); continue
        mm,lo,hi,pv=cluster_ci(roi_rows(g.ask,g.hit),g.gid,B=1000)
        print(name,'n',len(g),'hit',round(g.hit.mean(),3),'ask',round(g.ask.mean(),3),'fair',round(g.fair_side.mean(),3),'roi',round(mm,4),[round(lo,4),round(hi,4)],
              'brier_fair',round(np.mean((g.fair_side-g.hit)**2),4),'brier_ask',round(np.mean((g.ask-g.hit)**2),4))
    m.assign(outcome=m.hit,p_market=m.ask,p_model=m.fair_side)[['outcome','date','gid','p_market','p_model','side','line','snap','commence']].to_csv(H+'/preds_m2_nhl_sharp_vs_kalshi_all.csv',index=False)
