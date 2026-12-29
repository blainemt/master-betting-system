#!/usr/bin/env python3
"""MR-45 scorer. Follows PREREG.md (commit 7f150211e). Read-only inputs. python3 run_mr45.py"""
import json, re, math, sys
import numpy as np, pandas as pd
from scipy.stats import norm, skewnorm
from scipy.optimize import minimize
ROOT='/workspace/master-betting'; MY=ROOT+'/research/model_continuous/mr45_cbb_skew_margin_2026-12-09'
SEED=20261203; B=2000; CS=np.arange(8,23,2); EPS=1e-4
# ---------- data
cl=pd.read_parquet(ROOT+'/data/cbb/closing_lines.parquet')[['game_id','home_spread']].groupby('game_id',as_index=False).median()
g=pd.read_parquet(ROOT+'/data/cbb/games.parquet'); g=g[g.final==True]
d=g.merge(cl,on='game_id').dropna(subset=['home_spread','home_score','away_score'])
d=d[d.home_spread!=0].copy()
d['S']=d.home_spread.abs()
hfav=d.home_spread<0
d['M']=np.where(hfav,d.home_score-d.away_score,d.away_score-d.home_score)   # fav margin
d['R']=d.M-d.S
d['month']=d.game_day.str[5:7].astype(int)
d['bk']=np.where(d.S<8,0,np.where(d.S<15,1,2))
d=d.reset_index(drop=True)
FIT=d.season<=2025; HO=d.season>=2026
# ---------- models
class Norm:
    def __init__(s,mu,sd,name): s.mu,s.sd,s.name=mu,sd,name
    def cdf(s,x,df): 
        sd=s.sd(df) if callable(s.sd) else s.sd
        sd=np.asarray(sd).reshape(-1,1) if np.ndim(sd) else sd
        return norm.cdf((x-s.mu)/sd)
class SKN:
    name='SKN'
    def __init__(s,r):
        def nll(p): return -skewnorm.logpdf(r,np.clip(p[2],-10,10),loc=p[0],scale=math.exp(p[1])).sum()
        best=None
        a_s,l_s,s_s=skewnorm.fit(r)   # PREREG: scipy skewnorm.fit, shape bounded to [-10,10]; NM refinements from scipy's solution and from the sample moments
        starts=[[l_s,math.log(s_s),float(np.clip(a_s,-9.9,9.9))],[r.mean(),math.log(r.std()),0.5],[r.mean(),math.log(r.std()),-0.5]]
        for st in starts:
            o=minimize(nll,st,method='Nelder-Mead',options=dict(xatol=1e-5,fatol=1e-7,maxiter=4000))
            if best is None or o.fun<best.fun: best=o
        s.loc,s.scale,s.a=best.x[0],math.exp(best.x[1]),float(np.clip(best.x[2],-10,10)); s.nll=best.fun
    def cdf(s,x,df): return skewnorm.cdf(x,s.a,loc=s.loc,scale=s.scale)
class EMP:
    name='EMP'
    def __init__(s,r):
        s.r=np.sort(r); iqr=np.subtract(*np.percentile(r,[75,25]))
        s.bw=0.9*min(r.std(),iqr/1.34)*len(r)**-0.2
    def cdf(s,x,df):
        x=np.asarray(x); out=np.empty(x.shape)
        fl=x.ravel(); res=np.empty(fl.size)
        for i in range(0,fl.size,4000):
            res[i:i+4000]=norm.cdf((fl[i:i+4000,None]-s.r[None,:])/s.bw).mean(1)
        return res.reshape(x.shape)
def build(bk):
    r=d.loc[FIT&(d.bk==bk),'R'].values
    sdfit=float(np.sqrt((r**2).mean()))
    m={'N112':Norm(0,11.2,'N112'),'NFIT':Norm(0,sdfit,'NFIT'),'NFITMU':Norm(r.mean(),r.std(),'NFITMU'),
       'N286':Norm(0,lambda df:np.where(df.month.isin([11,12]),11.66,11.2),'N286'),
       'N125':Norm(0,12.5 if bk==2 else 11.2,'N125'),'SKN':SKN(r),'EMP':EMP(r)}
    return m,dict(n_fit=len(r),mean=float(r.mean()),sd=float(r.std()),rms=sdfit,skew=float(pd.Series(r).skew()))
def oracle(bk,sub):
    r=d.loc[sub&(d.bk==bk),'R'].values
    return Norm(r.mean(),r.std(),'NORACLE')
# ---------- leg losses
def legs(df,model):
    S=df.S.values[:,None]; M=df.M.values[:,None]; c=CS[None,:]
    Kf=S-c; Kd=S+c
    Tf=np.floor(Kf)+0.5-S; Td=np.floor(Kd)+0.5-S
    pf=1-model.cdf(Tf,df); pd_=model.cdf(Td,df)
    yf=(M>Kf).astype(float); yd=(M<=Kd).astype(float)
    P=np.clip(np.hstack([pf,pd_]),EPS,1-EPS); Y=np.hstack([yf,yd])
    return P,Y
def ll(P,Y): return -(Y*np.log(P)+(1-Y)*np.log(1-P))
def resid_ll(df,model):
    r=df.R.values.reshape(-1,1)
    p=model.cdf(r+0.5,df)-model.cdf(r-0.5,df)
    return -np.log(np.clip(p,1e-6,None))[:,0]
rng=np.random.default_rng(SEED)
def boot(diff,w=None,n=None):
    """diff: per-cluster values (mean) ; if w (counts) given, ratio estimator"""
    k=len(diff); idx=np.random.default_rng(SEED).integers(0,k,size=(B,k))
    if w is None: bs=diff[idx].mean(1); est=diff.mean()
    else: bs=(diff[idx]).sum(1)/w[idx].sum(1); est=diff.sum()/w.sum()
    lo,hi=np.percentile(bs,[2.5,97.5]); p=min(1,2*min((bs>=0).mean(),(bs<=0).mean()))
    return dict(est=float(est),lo=float(lo),hi=float(hi),p=float(max(p,1/B)))
# ---------- history scoring
models={bk:build(bk) for bk in (0,1,2)}
res={'fit':{bk:models[bk][1] for bk in models}}
SETS={'ho_2026':d.season==2026,'ho_2027':d.season==2027,'ho_pooled':HO}
cols={'both':slice(0,16),'dog':slice(8,16),'fav':slice(0,8)}
out={}
names=['N112','NFIT','NFITMU','N286','N125','SKN','EMP','NORACLE']
LOSS={}   # (bk,set,model)-> (n,16) loss
RLL={}
for bk in (0,1,2):
    for sn,sm in SETS.items():
        df=d[sm&(d.bk==bk)]
        for nm in names:
            m=oracle(bk,HO&(d.bk==bk)) if nm=='NORACLE' else models[bk][0][nm]
            P,Y=legs(df,m); LOSS[(bk,sn,nm)]=ll(P,Y); RLL[(bk,sn,nm)]=resid_ll(df,m)
            LOSS[(bk,sn,nm,'P')]=P
# best normal
elig=['N112','NFIT','NFITMU','N286','N125']
tab={}
for bk in (0,1,2):
    for sn in SETS:
        for nm in names:
            tab[f'bk{bk}|{sn}|{nm}']=dict(n=int(len(LOSS[(bk,sn,nm)])),ll_both=float(LOSS[(bk,sn,nm)].mean()),ll_dog=float(LOSS[(bk,sn,nm)][:,8:].mean()),
                ll_fav=float(LOSS[(bk,sn,nm)][:,:8].mean()),resid_ll=float(RLL[(bk,sn,nm)].mean()))
best={bk:min(elig,key=lambda nm:LOSS[(bk,'ho_pooled',nm)].mean()) for bk in (0,1,2)}
res['best_normal']=best; res['table']=tab
cmp={}
for bk in (0,1,2):
    for sn in SETS:
        for sk in ('SKN','EMP'):
            for base in sorted(set([best[bk]]+elig+['NORACLE'])):
                for cn,cs in cols.items():
                    diff=(LOSS[(bk,sn,sk)][:,cs]-LOSS[(bk,sn,base)][:,cs]).mean(1)
                    cmp[f'bk{bk}|{sn}|{sk}-{base}|{cn}']=boot(diff)
                rd=RLL[(bk,sn,sk)]-RLL[(bk,sn,base)]
                cmp[f'bk{bk}|{sn}|{sk}-{base}|resid']=boot(rd)
res['cmp']=cmp
# per-c, bucket 2 pooled holdout, skew vs best normal
perc={}
for sk in ('SKN','EMP','NFIT','N125'):
    for j,c in enumerate(CS):
        for side,off in (('fav',0),('dog',8)):
            diff=LOSS[(2,'ho_pooled',sk)][:,off+j]-LOSS[(2,'ho_pooled',best[2])][:,off+j]
            perc[f'{sk}-{best[2]}|c{c}|{side}']=boot(diff)
    # high-prob subset
res['perc']=perc
# high-prob (best normal p>=.80) legs, bucket 2
P0=LOSS[(2,'ho_pooled',best[2],'P')]
mask=P0>=0.80
for sk in ('SKN','EMP','N125','NFIT'):
    dd=(LOSS[(2,'ho_pooled',sk)]-LOSS[(2,'ho_pooled',best[2])])*mask
    res.setdefault('hiprob',{})[sk]=boot(dd.sum(1),w=mask.sum(1).astype(float)+1e-9)
res['hiprob_n_legs']=int(mask.sum())
# calibration (observed vs predicted) in bucket 2 holdout by side for best normal / SKN / EMP, mean over c
Y=legs(d[HO&(d.bk==2)],models[2][0]['N112'])[1]
cal={}
for nm in ['N112','NFIT','N125','SKN','EMP']:
    P=LOSS[(2,'ho_pooled',nm,'P')]
    cal[nm]={f'{side}_c{c}':[float(P[:,off+j].mean()),float(Y[:,off+j].mean())] for side,off in (('fav',0),('dog',8)) for j,c in enumerate(CS) if c in (10,14,18,22)}
res['cal_pred_obs']=cal
# descriptive skew
for sn,sm in SETS.items():
    r=d[sm&(d.bk==2)].R.values
    k=len(r); idx=np.random.default_rng(SEED).integers(0,k,size=(B,k)); x=r[idx]
    sk=((x-x.mean(1,keepdims=True))**3).mean(1)/x.std(1)**3
    res.setdefault('holdout_skew',{})[sn]=dict(n=k,skew=float(pd.Series(r).skew()),lo=float(np.percentile(sk,2.5)),hi=float(np.percentile(sk,97.5)),mean=float(r.mean()),sd=float(r.std()))
# SKN params
res['skn_params']={bk:dict(loc=models[bk][0]['SKN'].loc,scale=models[bk][0]['SKN'].scale,a=models[bk][0]['SKN'].a) for bk in (0,1,2)}
res['emp_bw']={bk:models[bk][0]['EMP'].bw for bk in (0,1,2)}
# ---------- Kalshi legs
def pt(s): return pd.Timestamp(s).tz_convert('UTC') if pd.Timestamp(s).tzinfo else pd.Timestamp(s,tz='UTC')
last={}
for l in open(ROOT+'/research/forward_tracker/log.jsonl'):
    try: r=json.loads(l)
    except: continue
    if r.get('sport')!='ncaab' or r.get('market')!='spread': continue
    try: tip=pt(r['tip']); la=pt(r['logged_at']); a=float(r['ask']); b=r.get('bid'); b=None if b is None else float(b)
    except: continue
    lead=(tip-la).total_seconds()/3600
    if not (0<lead<=3) or not(0<a<1) or b is None or b<=0: continue
    k=(r['ticker'],r['side'])
    if k not in last or la>last[k]['la']: last[k]=dict(la=la,ask=a,bid=b,X=float(r['threshold']),side=r['side'],game_id=int(r['game_id']),ticker=r['ticker'],event=r['event'],lead=lead)
resm={}
for l in open(ROOT+'/research/forward_tracker/results.jsonl'):
    try: x=json.loads(l); resm[x['ticker']]=x.get('result')
    except: pass
try:
    for l in open(ROOT+'/research/market_scout/sweep17_settlements.jsonl'):
        x=json.loads(l); resm.setdefault(x['ticker'],x.get('result'))
except Exception: pass
gi=d.set_index('game_id')
K=[];skipped=dict(nogame=0,noresult=0,ambig=0)
for k,r in last.items():
    if r['game_id'] not in gi.index: skipped['nogame']+=1; continue
    rs=resm.get(r['ticker'])
    if rs not in ('yes','no'): skipped['noresult']+=1; continue
    ev=r['event'].split('-')[1][7:]; suf=r['ticker'].split('-')[-1]; code=re.sub(r'\d+$','',suf)
    hs=ev.endswith(code); aw=ev.startswith(code)
    if hs==aw: skipped['ambig']+=1; continue
    gr=gi.loc[r['game_id']]
    home_fav=gr.home_spread<0
    team_fav=(hs==home_fav)
    # team margin
    Mhome=gr.home_score-gr.away_score; Mt=Mhome if hs else -Mhome
    yes_derived=Mt>r['X']
    r.update(rs=rs,team_fav=bool(team_fav),S=float(gr.S),M=float(gr.M),season=int(gr.season),month=int(gr.month),yes_der=bool(yes_derived),game=r['game_id'])
    K.append(r)
kd=pd.DataFrame(K)
res['kalshi_counts']=dict(rows=len(kd),skipped=skipped,mismatch_vs_final=int((kd.yes_der!=(kd.rs=='yes')).sum()) if len(kd) else 0)
kd=kd[kd.yes_der==(kd.rs=='yes')].copy()
def pyes(model,df):
    S=df.S.values; X=df.X.values
    # team is fav: P(M>X) ; dog: P(M_fav < -X)
    Tf=np.floor(X)+0.5-S
    n=np.ceil(-X)-1; Td=n+0.5-S
    cf=model.cdf(Tf.reshape(-1,1),df)[:,0]; cd=model.cdf(Td.reshape(-1,1),df)[:,0]
    return np.where(df.team_fav.values,1-cf,cd)
kd['y']=(kd.side==kd.rs).astype(float)
kd['mid']=(kd.bid+kd.ask)/2
kres={}
for bk,lab in ((2,'S>=15'),(None,'all')):
    sub=kd if bk is None else kd[kd.S>=15]
    if len(sub)==0: continue
    sub=sub.copy()
    # models are bucket-specific: bucket of the game
    sub['bk']=np.where(sub.S<8,0,np.where(sub.S<15,1,2))
    pm={}
    for nm in ['N112','NFIT','NFITMU','N286','N125','SKN','EMP']:
        pv=np.zeros(len(sub))
        for b in (0,1,2):
            ix=(sub.bk==b).values
            if ix.any(): pv[ix]=pyes(models[b][0][nm],sub[ix])
        ps=np.where(sub.side=='yes',pv,1-pv)
        pm[nm]=np.clip(ps,EPS,1-EPS)
    L=lambda p: -(sub.y.values*np.log(p)+(1-sub.y.values)*np.log(1-p))
    losses={nm:L(p) for nm,p in pm.items()}
    losses['KALSHI_MID']=L(np.clip(sub.mid.values,EPS,1-EPS)); losses['KALSHI_ASK']=L(np.clip(sub.ask.values,EPS,1-EPS))
    gids=sub.game.values; ug,inv=np.unique(gids,return_inverse=True)
    cnt=np.bincount(inv).astype(float)
    def cl_(v): return np.bincount(inv,weights=v)
    entry=dict(n_legs=int(len(sub)),n_games=int(len(ug)),mean_ll={k:float(v.mean()) for k,v in losses.items()},hit=float(sub.y.mean()),mean_mid=float(sub.mid.mean()),mean_ask=float(sub.ask.mean()),
               n_dog_team_legs=int((~sub.team_fav).sum()),side_counts=sub.side.value_counts().to_dict(),dates=[str(sub.la.min())[:10],str(sub.la.max())[:10]])
    cm={}
    for a in ('SKN','EMP','NFIT','N125','N286','N112'):
        for bsl in ('KALSHI_MID','KALSHI_ASK',best[2] if a in('SKN','EMP') else None):
            if bsl is None or a==bsl: continue
            cm[f'{a}-{bsl}']=boot(cl_(losses[a]-losses[bsl]),w=cnt)
    cm[f'{best[2]}-KALSHI_MID']=boot(cl_(losses[best[2]]-losses['KALSHI_MID']),w=cnt)
    entry['cmp']=cm
    kres[lab]=entry
res['kalshi']=kres
json.dump(res,open(MY+'/results.json','w'),indent=1,default=str)
print('best normal',best); print(json.dumps(res['fit'],indent=0)[:600])
