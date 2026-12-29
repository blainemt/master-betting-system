#!/usr/bin/env python3
"""Nightly Dec 16: (1) served p vs last pre-tip ask on NEW dates Dec 11-15 (game-cluster); (2) high-p bands Dec 3-15;
(3) frozen V4 (4391b18e0) interim look on post-freeze rows (earliest eligible quote, spread<=.10); (4) CBB legs where served p >= mid+.03.
Read-only; selected tracker rows."""
import json,numpy as np,pandas as pd
R='/workspace/master-betting'
def ll(y,p):p=np.clip(p,.001,.999);return -y*np.log(p)-(1-y)*np.log1p(-p)
def boot(d,col,unit='game',seed=20261216):
    t=d.groupby(unit)[col].agg(['sum','count']);s,n=t['sum'].to_numpy(),t['count'].to_numpy();v=float(s.sum()/n.sum())
    if len(n)<5:return [round(v,5),None,None]
    m=np.random.default_rng(seed).integers(0,len(n),(10000,len(n)));bb=s[m].sum(1)/n[m].sum(1)
    p=min(1.,float((2*min((bb<=0).sum(),(bb>=0).sum())+1)/10001));return [round(v,5),np.quantile(bb,[.025,.975]).round(5).tolist(),round(p,4)]
out={};H=pd.read_csv('health_rows_last.csv.gz')
D=H[H.date>='2026-12-16'].copy();D['bd']=(D.p-D.y)**2-(D.ask-D.y)**2;D['ld']=ll(D.y,D.p)-ll(D.y,D.ask)
out['rows_by_date_sport']={f'{k[0]}|{k[1]}':int(v) for k,v in D.groupby(['date','sport']).size().items()}
seg={}
for k,G in list(D.groupby(['sport','market']))+[(('nba','ALL_PROPS'),D[D.sport=='nba'])]:
    seg['|'.join(k)]=dict(n=len(G),games=int(G.game.nunique()),dates=sorted(G.date.unique()),hit=round(G.y.mean(),4),mean_p=round(G.p.mean(),4),mean_ask=round(G.ask.mean(),4),
        brier_p_minus_ask=boot(G,'bd'),ll_p_minus_ask=boot(G,'ld'))
out['dec16_last_quote_vs_ask']=seg
A=H[H.date>='2026-12-03'].copy();A['hm']=A.y-A.ask;A['hp']=A.y-A.p;bands={}
for sp,G in A.groupby('sport'):
    for lo,hi in [(.80,.90),(.90,.95),(.95,1.01)]:
        z=G[(G.p>=lo)&(G.p<hi)]
        if len(z)<20:continue
        bands[f'{sp}|p[{lo},{hi})']=dict(n=len(z),games=int(z.game.nunique()),hit=round(z.y.mean(),4),mean_p=round(z.p.mean(),4),mean_ask=round(z.ask.mean(),4),hit_minus_ask=boot(z,'hm'),hit_minus_p=boot(z,'hp'))
out['bands_dec03_16']=bands
# V4 interim
res={(r.ticker,r.side):r.y for r in H.itertuples()}
rows=[]
for l in open(R+'/research/forward_tracker/log.jsonl'):
    if '"2026-12-1' not in l:continue
    r=json.loads(l)
    if r.get('src')=='live':rows.append(r)
L=pd.DataFrame(rows);L['la']=pd.to_datetime(L.logged_at,utc=True);L['tp']=pd.to_datetime(L.tip,utc=True)
L['date']=L.tp.dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d');L=L[(L.la<L.tp)&(L.date<='2026-12-16')]
L['y']=[res.get((t,s)) for t,s in zip(L.ticker,L.side)];L=L[L.y.notna()]
L=L[(L.bid>0)&(L.bid<=L.ask)&(L.ask<1)&((L.ask-L.bid)<=.10)&L.cal_p.notna()]
for VER,FZ,PATH in [('v4','2026-12-11T01:03:59-08:00','nightly_2026-12-11/frozen_refits_v4.json'),('v5','2026-12-16T01:07:44-08:00','nightly_2026-12-16/frozen_refits_v5.json')]:
  fz=pd.Timestamp(FZ);Z=L[(L.la>fz)&(L.tp>fz)].sort_values('la').groupby(['ticker','side']).head(1).copy()
  W=json.load(open(R+'/research/model_continuous/'+PATH))['fits'];rep={}
  for cell,f in W.items():
    sp,m=cell.split('|');z=Z[(Z.sport==sp)&(Z.market==m)].copy()
    if not len(z):rep[cell]={'n':0};continue
    w=f['w'];z['q']=z.ask+w*(z.cal_p-z.ask);z['y']=z.y.astype(int);z['game']=z.game_id.astype(str)
    for a,b,nm in [('q','cal_p','cand_minus_prod'),('q','ask','cand_minus_ask'),('cal_p','ask','prod_minus_ask')]:
        z['B_'+nm]=(z[a]-z.y)**2-(z[b]-z.y)**2;z['L_'+nm]=ll(z.y,z[a])-ll(z.y,z[b])
    rep[cell]=dict(w=w,n=len(z),games=int(z.game.nunique()),dates=int(z.date.nunique()),date_list=sorted(z.date.unique()),**{c:boot(z,c) for c in z.columns if c[:2] in('B_','L_')},gate='needs >=100 games and >=30 dates')
  out[VER+'_interim_post_freeze']=rep
# (4) CBB: served p vs mid, last quote rows with bid
M=L.sort_values('la').groupby(['ticker','side']).tail(1).copy();M['mid']=(M.bid+M.ask)/2
C=M[M.sport=='ncaab'].copy();C['y']=C.y.astype(int);C['game']=C.game_id.astype(str);cb={}
for lab,sel in [('p>=mid+.03',C.cal_p>=C.mid+.03),('p>=mid+.08',C.cal_p>=C.mid+.08),('|p-mid|<.03',(C.cal_p-C.mid).abs()<.03)]:
    z=C[sel].copy();z['hm']=z.y-z.mid;z['hp']=z.y-z.cal_p
    cb[lab]=dict(n=len(z),games=int(z.game.nunique()),dates=int(z.date.nunique()),hit=round(z.y.mean(),4),mean_p=round(z.cal_p.mean(),4),mean_mid=round(z.mid.mean(),4),mean_ask=round(z.ask.mean(),4),hit_minus_mid=boot(z,'hm'),hit_minus_p=boot(z,'hp'))
    for d in ('2026-12-16',):
        zz=z[z.date==d]
        if len(zz):cb[lab+'|'+d]=dict(n=len(zz),hit=round(zz.y.mean(),4),mean_p=round(zz.cal_p.mean(),4),mean_mid=round(zz.mid.mean(),4))
out['cbb_model_vs_mid_spread_le_10c_last_quote_dec10_16']=cb
json.dump(out,open('review_dec16.json','w'),indent=1);print(json.dumps(out,indent=0))
