import json,sys,math,collections
import numpy as np,pandas as pd
from scipy.optimize import minimize_scalar
from scipy.special import expit,logit
from scipy.stats import norm
sys.path.insert(0,'/workspace/master-betting/research/cbb')
import market_anchor as MA
R='/workspace/master-betting/research/'
SEED=20261203;B=2000
fee=lambda a:0.07*a*(1-a)
res={}
for l in open(R+'forward_tracker/results.jsonl'):
    x=json.loads(l); res[x['ticker']]=x['result']
for x in json.load(open('results_dec9_fetch.json')):
    if x['result'] in('yes','no') and x['ticker'] not in res: res[x['ticker']]=x['result']
last={}
for l in open(R+'forward_tracker/log.jsonl'):
    r=json.loads(l)
    if r['sport']!='ncaab' or r['market']!='total' or r['logged_at']>=r['tip']: continue
    k=(r['ticker'],r['side'])
    if k not in last or r['logged_at']>last[k]['logged_at']: last[k]=r
rows=[]
for (tk,sd),r in last.items():
    rs=res.get(tk)
    y=float(rs==sd) if rs in('yes','no') else np.nan
    bid,ask=r['bid'],r['ask']
    mid=(bid+ask)/2 if (bid is not None and ask is not None and bid>0 and ask<1) else np.nan
    from datetime import datetime
    stale=(datetime.fromisoformat(r['tip'])-datetime.fromisoformat(r['logged_at'])).total_seconds()/3600
    rows.append(dict(ticker=tk,side=sd,game=r['event'],X=r['threshold'],model_p=r['model_p'],C=r['cal_p'],ask=ask,bid=bid,mid=mid,y=y,day=r['tip'][:10],stale=stale))
df=pd.DataFrame(rows)
print('last-pregame legs',len(df),'settled',df.y.notna().sum())
# anchor line per game
ln={}
for g,d in df.groupby('game'):
    pts=[]
    for _,r in d.iterrows():
        if r.mid!=r.mid: continue
        m=r.mid if r.side=='yes' else 1-r.mid
        if .05<=m<=.95: pts.append(math.floor(r.X+.5)-0.5+0.0 if False else (math.floor(r.X)+.5)-16.5318*norm.ppf(1-m))
    ln[g]=float(np.mean(pts)) if pts else None
def anch(r):
    L=ln.get(r.game)
    if L is None: return r.C
    pa=MA.anchored_side_p('TOTAL',r.X,'over',r.side,line_total=L,model_p=r.model_p)
    return r.C if pa is None else min(r.C,pa)
df['A']=df.apply(anch,axis=1)
print('games with anchor line',sum(v is not None for v in ln.values()),'/',len(ln),'; A<C on',(df.A<df.C-1e-9).mean())
df=df[df.y.notna()&df.ask.notna()&(df.ask>0)&(df.ask<1)].reset_index(drop=True)
df['ret']=df.y-df.ask-fee(df.ask)
df['gside']=df.game+'|'+df.side
days=sorted(df.day.unique()); print(days, df.groupby('day').size().to_dict())
def fit(z,y,w,tau=.5):
    f=lambda d:-(w*(y*np.log(expit(z+d))+(1-y)*np.log(1-expit(z+d)))).sum()+d*d/(2*tau*tau)
    return minimize_scalar(f,bounds=(-1.5,1.5),method='bounded').x
cl=lambda p:np.clip(p,.001,.999)
def walk(base):
    out=pd.Series(np.nan,index=df.index); deltas={}
    for d in days:
        te=df.index[df.day==d]; tr=df[(df.day<d)&(df[base]>=.75)]
        for sd in('yes','no'):
            t=tr[tr.side==sd]; delta=0.0
            if len(t)>=150:
                w=1/t.groupby('game').game.transform('size').values
                delta=fit(logit(cl(t[base].values)),t.y.values,w)
            deltas[(d,sd)]=(delta,len(t),t.game.nunique())
            ix=[i for i in te if df.side[i]==sd]
            out[ix]=expit(logit(cl(df.loc[ix,base].values))+delta)
    return out,deltas
df['S'],dS=walk('C'); df['S2'],dS2=walk('A')
test_days=days[days.index('2026-12-05'):]
print('deltas S',{k:(round(v[0],3),v[1],v[2]) for k,v in dS.items()})
print('deltas S2',{k:(round(v[0],3),v[1],v[2]) for k,v in dS2.items()})
T=df[df.day.isin(test_days)].copy()
T['mid_ok']=T.mid.notna()
games=T.game.unique(); gi={g:i for i,g in enumerate(games)}; T['gi']=T.game.map(gi)
rng=np.random.default_rng(SEED); BI=rng.integers(0,len(games),(B,len(games)))
def boot(sub,v):
    """cluster bootstrap CI of sum(v)/n over sub rows; returns mean,lo,hi,n,games"""
    s=np.bincount(sub.gi,weights=v,minlength=len(games)); c=np.bincount(sub.gi,minlength=len(games)).astype(float)
    S=s[BI].sum(1); N=c[BI].sum(1); m=S/np.where(N==0,np.nan,N)
    return float(v.sum()/len(v)),float(np.nanpercentile(m,2.5)),float(np.nanpercentile(m,97.5)),len(v),int(sub.game.nunique()),m
def lossv(p,y,kind): 
    p=cl(p)
    return (p-y)**2 if kind=='brier' else -(y*np.log(p)+(1-y)*np.log(1-p))
def cmp(sub,a,b,kind,mid=False):
    if mid: sub=sub[sub.mid_ok]
    pa=sub.mid if a=='M' else sub[a]; pb=sub.mid if b=='M' else sub[b]
    v=lossv(pa.values,sub.y.values,kind)-lossv(pb.values,sub.y.values,kind)
    r=boot(sub,v); return dict(mean=r[0],lo=r[1],hi=r[2],n=r[3],games=r[4],p_boot=float(min(1,2*min((r[5]>=0).mean(),(r[5]<=0).mean()))))
out={'deltas_S':{f'{k[0]}|{k[1]}':v for k,v in dS.items()},'deltas_S2':{f'{k[0]}|{k[1]}':v for k,v in dS2.items()}}
sets={'P_C>=.75':T[T.C>=.75]}
sets['P_yes']=sets['P_C>=.75'][sets['P_C>=.75'].side=='yes']; sets['P_no']=sets['P_C>=.75'][sets['P_C>=.75'].side=='no']
sets['ALL']=T
sets['ALL_yes']=T[T.side=='yes'];sets['ALL_no']=T[T.side=='no']
# A-based P set for S2 (original A>=.75)
sets['PA_A>=.75']=T[T.A>=.75]
cmps=[('S','C',0),('S2','A',0),('S','A',0),('S','M',1),('C','M',1),('A','M',1),('S2','M',1),('S','M',0)]
out['cmp']={}
for sn,sub in sets.items():
    for a,b,m in cmps:
        if a=='S' and b=='M' and m==0: continue
        for kind in('brier','logloss'):
            out['cmp'][f'{sn}|{a}-{b}|{kind}']=cmp(sub,a,b,kind,bool(m))
# bands
out['bands']={}
bands=[(.70,.75),(.75,.80),(.80,.85),(.85,.90),(.90,.95),(.95,1.01)]
for sd in('yes','no'):
    for lo,hi in bands:
        s=T[(T.side==sd)&(T.C>=lo)&(T.C<hi)]
        if len(s)==0: continue
        sm=s[s.mid_ok]
        d=dict(n=len(s),games=int(s.game.nunique()),hit=float(s.y.mean()),C=float(s.C.mean()),A=float(s.A.mean()),S=float(s.S.mean()),S2=float(s.S2.mean()),ask=float(s.ask.mean()),n_mid=len(sm),mid=float(sm.mid.mean()) if len(sm) else None,hit_mid_ok=float(sm.y.mean()) if len(sm) else None,C_mid_ok=float(sm.C.mean()) if len(sm) else None,ret=float(s.ret.mean()))
        for a,b in(('S','C'),('S2','A')):
            d[f'brier_{a}-{b}']=float((lossv(s[a].values,s.y.values,'brier')-lossv(s[b].values,s.y.values,'brier')).mean())
        out['bands'][f'{sd}|{lo:.2f}-{min(hi,1):.2f}']=d
# descriptive scout replication on set P
out['desc']={}
for sd in('yes','no'):
    s=T[(T.side==sd)&(T.C>=.75)]; sm=s[s.mid_ok]
    out['desc'][sd]=dict(n=len(s),games=int(s.game.nunique()),hit=float(s.y.mean()),C=float(s.C.mean()),gap_pp=float(100*(s.y.mean()-s.C.mean())),n_mid=len(sm),hit_minus_mid_pp=float(100*(sm.y-sm.mid).mean()),C_minus_mid_pp=float(100*(sm.C-sm.mid).mean()),stale_med_h=float(s.stale.median()))
# betting
def floor_ok(p,ask): return (np.minimum(p,ask)>=.80)&(ask>=.825)
out['bet']={}
for nm in ('C','A','S','S2'):
    s=T[floor_ok(T[nm].values,T.ask.values)]
    if len(s)==0: out['bet'][nm]=dict(n=0); continue
    r=boot(s,s.ret.values); out['bet'][nm]=dict(n=r[3],games=r[4],hit=float(s.y.mean()),ret=r[0],lo=r[1],hi=r[2],mean_ask=float(s.ask.mean()))
for nm in ('S','S2'):
    base='C' if nm=='S' else 'A'
    qb=floor_ok(T[base].values,T.ask.values); qs=floor_ok(T[nm].values,T.ask.values)
    for lab,msk in((f'{nm}_removes_vs_{base}',qb&~qs),(f'{nm}_adds_vs_{base}',qs&~qb)):
        s=T[msk]
        if len(s)==0: out['bet'][lab]=dict(n=0); continue
        r=boot(s,s.ret.values); out['bet'][lab]=dict(n=r[3],games=r[4],hit=float(s.y.mean()),ret=r[0],lo=r[1],hi=r[2])
for sd in('yes','no'):
    s=T[(T.side==sd)&(T.ask>=.825)]
    if len(s): r=boot(s,s.ret.values); out['bet'][f'all_ask>=.825_{sd}']=dict(n=r[3],games=r[4],hit=float(s.y.mean()),ret=r[0],lo=r[1],hi=r[2])
out['meta']=dict(test_days=test_days,legs_test=len(T),games_test=len(games),legs_all_settled=len(df),stale_med_h=float(T.stale.median()),stale_p90_h=float(T.stale.quantile(.9)),mid_defined=float(T.mid_ok.mean()),anchor_lowered_frac=float((T.A<T.C-1e-9).mean()),legs_by_day=T.groupby('day').size().to_dict(),games_by_day=T.groupby('day').game.nunique().to_dict())
json.dump(out,open('results.json','w'),indent=1,default=float)
print(json.dumps(out['meta'],default=float))
# ---- extras (registered Holm + per-day stability) ----
ks=['P_C>=.75|S-C|brier','P_C>=.75|S-C|logloss','P_C>=.75|S2-A|brier','P_C>=.75|S2-A|logloss']
ps=[out['cmp'][k]['p_boot'] for k in ks]
order=np.argsort(ps); holm={}
run=0
for rank,i in enumerate(order):
    run=max(run,min(1,(len(ps)-rank)*ps[i])); holm[ks[i]]=run
out['holm']={k:dict(p_boot=out['cmp'][k]['p_boot'],p_holm=holm[k]) for k in ks}
out['byday']={}
P=sets['P_C>=.75']
for d in test_days:
    s=P[P.day==d]
    out['byday'][d]=dict(n=len(s),games=int(s.game.nunique()),brier_S_minus_C=float((lossv(s.S.values,s.y.values,'brier')-lossv(s.C.values,s.y.values,'brier')).mean()),brier_S2_minus_A=float((lossv(s.S2.values,s.y.values,'brier')-lossv(s.A.values,s.y.values,'brier')).mean()),brier_M_minus_C=float((lossv(s.mid.values,s.y.values,'brier')-lossv(s.C.values,s.y.values,'brier')).mean()))
json.dump(out,open('results.json','w'),indent=1,default=float)
print(json.dumps(out['holm'],indent=0)); print(json.dumps(out['byday']))
