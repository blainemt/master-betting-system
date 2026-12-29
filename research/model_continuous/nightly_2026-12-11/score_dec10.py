#!/usr/bin/env python3
"""Dec 10 review: (1) served p vs last pre-tip ask on Dec 10 tracker rows (game-cluster bootstrap);
(2) high-p bands on all last-quote rows Dec 3-10; (3) frozen V3 (87121901d) and V2 (ddd785e90) candidates on post-freeze Dec 10 rows.
Read-only. Selected tracker rows only."""
import json,numpy as np,pandas as pd
R='/workspace/master-betting'
def ll(y,p):p=np.clip(p,.001,.999);return -y*np.log(p)-(1-y)*np.log1p(-p)
def boot(d,col,unit='game',seed=20261211):
    t=d.groupby(unit)[col].agg(['sum','count']);s,n=t['sum'].to_numpy(),t['count'].to_numpy();v=float(s.sum()/n.sum())
    if len(n)<5:return [round(v,5),None,None]
    b=s[np.random.default_rng(seed).integers(0,len(n),(10000,len(n)))];m=np.random.default_rng(seed).integers(0,len(n),(10000,len(n)))
    bb=s[m].sum(1)/n[m].sum(1);p=min(1.,float((2*min((bb<=0).sum(),(bb>=0).sum())+1)/10001))
    return [round(v,5),np.quantile(bb,[.025,.975]).round(5).tolist(),round(p,4)]
out={}
H=pd.read_csv('health_rows_last.csv.gz')
D=H[H.date=='2026-12-10'].copy()
D['bd']=(D.p-D.y)**2-(D.ask-D.y)**2;D['ld']=ll(D.y,D.p)-ll(D.y,D.ask)
seg={}
for k,G in list(D.groupby(['sport','market']))+[(('nba','ALL_PROPS'),D[D.sport=='nba'])]:
    seg['|'.join(k)]=dict(n=len(G),games=int(G.game.nunique()),hit=round(G.y.mean(),4),mean_p=round(G.p.mean(),4),mean_ask=round(G.ask.mean(),4),
        model_brier=round(((G.p-G.y)**2).mean(),5),ask_brier=round(((G.ask-G.y)**2).mean(),5),brier_p_minus_ask=boot(G,'bd'),ll_p_minus_ask=boot(G,'ld'))
out['dec10_last_quote_vs_ask']=seg
# by side for NBA (NO-heavy high-alt) 
nb={}
for (m,s),G in D[D.sport=='nba'].groupby(['market','side']):
    nb[f'{m}|{s}']=dict(n=len(G),games=int(G.game.nunique()),hit=round(G.y.mean(),4),mean_p=round(G.p.mean(),4),mean_ask=round(G.ask.mean(),4),brier_p_minus_ask=boot(G,'bd'))
out['dec10_nba_by_side']=nb
# high bands Dec 3-10, all last-quote rows
A=H[H.date>='2026-12-03'].copy();A['hm']=A.y-A.ask;A['hp']=A.y-A.p
bands={}
for sp,G in A.groupby('sport'):
    for lo,hi in [(.80,.90),(.90,.95),(.95,1.01)]:
        z=G[(G.p>=lo)&(G.p<hi)]
        if len(z)<20:continue
        bands[f'{sp}|p[{lo},{hi})']=dict(n=len(z),games=int(z.game.nunique()),hit=round(z.y.mean(),4),mean_p=round(z.p.mean(),4),mean_ask=round(z.ask.mean(),4),hit_minus_ask=boot(z,'hm'),hit_minus_p=boot(z,'hp'))
out['bands_dec03_10']=bands
# Frozen candidates on post-freeze rows: earliest eligible post-freeze quote per ticker-side, spread<=.10 (size not logged -> unchecked)
res={(r.ticker,r.side):r.y for r in H.itertuples()}
rows=[]
for l in open(R+'/research/forward_tracker/log.jsonl'):
    if '"2026-12-1' not in l:continue
    r=json.loads(l)
    if r.get('src')!='live':continue
    rows.append(r)
L=pd.DataFrame(rows);L['la']=pd.to_datetime(L.logged_at,utc=True);L['tp']=pd.to_datetime(L.tip,utc=True)
L['date']=L.tp.dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d')
L=L[(L.date=='2026-12-10')&(L.la<L.tp)]
L['y']=[res.get((t,s)) for t,s in zip(L.ticker,L.side)];L=L[L.y.notna()]
L=L[(L.bid>0)&(L.bid<=L.ask)&(L.ask<1)&((L.ask-L.bid)<=.10)&L.cal_p.notna()]
def cand(F,cells,freeze,yes_only,cap,label):
    fz=pd.Timestamp(freeze);Z=F[(F.la>fz)&(F.tp>fz)].sort_values('la').groupby(['ticker','side']).head(1).copy()
    rep={}
    for (sp,m),w in cells.items():
        z=Z[(Z.sport==sp)&(Z.market==m)].copy()
        if yes_only:z=z[z.side=='yes']
        if not len(z):rep[f'{sp}|{m}']={'n':0};continue
        sp_=z.cal_p.copy()
        if cap:sp_=np.where((z.model_p<=.05)|(z.model_p>=.95),z.ask,sp_)
        z['q']=z.ask+w*(sp_-z.ask);z['y']=z.y.astype(int);z['game']=z.game_id.astype(str)
        for a,b,nm in [('q','cal_p','cand_minus_prod'),('q','ask','cand_minus_ask'),('cal_p','ask','prod_minus_ask')]:
            z['B_'+nm]=(z[a]-z.y)**2-(z[b]-z.y)**2;z['L_'+nm]=ll(z.y,z[a])-ll(z.y,z[b])
        rep[f'{sp}|{m}']=dict(w=w,n=len(z),games=int(z.game.nunique()),dates=1,**{c:boot(z,c) for c in z.columns if c[:2] in('B_','L_')},gate='needs >=100 games and >=30 dates; 1 date -> not eligible')
    out[label]=rep
cand(L,{('ncaab','spread'):.01,('ncaab','total'):.19,('ncaab','moneyline'):0.0,('nhl','player_points'):.39},'2026-12-10T01:06:24-08:00',False,False,'v3_87121901d_on_dec10')
cand(L,{('ncaab','spread'):.33,('ncaab','total'):1.0},'2026-12-09T01:16:09-08:00',True,True,'v2_ddd785e90_on_dec10')
json.dump(out,open('dec10_review.json','w'),indent=1)
print(json.dumps(out,indent=0))
