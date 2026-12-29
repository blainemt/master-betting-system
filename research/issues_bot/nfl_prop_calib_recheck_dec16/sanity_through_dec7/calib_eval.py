"""Issues Bot, Dec 9 2026. Before/after calibration of NFL player props.
Stage 0 served = pick_log model_prob (what tickets saw).
Stage 1 fresh  = same frozen p0 artifact, inputs rebuilt strictly as-of with complete snap counts (rescore_fresh.py).
Stage 2 fixed  = stage 1 shrunk toward the venue's own no-vig price, p = m + w*(p1 - m), w per market fit by
                 log loss on EARLIER weeks only (walk-forward; first week with >=300 prior legs), then capped.
Writes small CSV/JSON tables only."""
import json, numpy as np, pandas as pd
EPS=1e-4
def brier(p,y): return float(np.mean((p-y)**2))
def ll(p,y): p=np.clip(p,EPS,1-EPS); return float(-np.mean(y*np.log(p)+(1-y)*np.log(1-p)))
CAP=0.75
R=pd.read_csv('legs_fresh.csv')
R=R[R.p_fresh.notna()&R.mkt_p.notna()&R.y.notna()].copy()
R=R[R.mkt_p.between(.01,.99)]
# non-Dabble rows repeat one leg across tickets: keep the first per (venue,pt,player,stat,side,line)
R=pd.concat([R[R.venue=='Dabble'],R[R.venue!='Dabble'].drop_duplicates(['venue','pt','player','mtype','selection','line'])])
# weights are fit on Dabble (no-vig main lines) only and applied to every venue
ws=np.linspace(0,1,101)
def fit_w(tr):
    return float(min(ws,key=lambda w: ll(tr.mkt_p.values+w*(tr.p_fresh.values-tr.mkt_p.values),tr.y.values)))
weeks=sorted(R.week.unique()); R['w']=np.nan; R['wf_ok']=False; W={}
for wk in weeks:
    tr=R[(R.week<wk)&(R.venue=='Dabble')]
    if len(tr)<300: continue
    for mt in R.mtype.unique():
        t=tr[tr.mtype==mt]; w=fit_w(t) if len(t)>=100 else fit_w(tr)
        W[(wk,mt)]=w; R.loc[(R.week==wk)&(R.mtype==mt),'w']=w
    R.loc[R.week==wk,'wf_ok']=True
# leave-one-week-out (not pre-game: used only to score weeks without enough prior data)
for wk in weeks:
    if R.loc[R.week==wk,'wf_ok'].all(): continue
    tr=R[(R.week!=wk)&(R.venue=='Dabble')]
    for mt in R.mtype.unique():
        t=tr[tr.mtype==mt]; R.loc[(R.week==wk)&(R.mtype==mt),'w']=fit_w(t) if len(t)>=100 else fit_w(tr)
R['p_shrunk']=R.mkt_p+R.w*(R.p_fresh-R.mkt_p)
R['p_fixed']=R.p_shrunk.clip(upper=CAP)
FULLW={mt:fit_w(R[(R.mtype==mt)&(R.venue=='Dabble')]) for mt in R.mtype.unique()}
B=[0,.5,.6,.7,.8,1.0001]; LB=['<50','50-60','60-70','70-80','80+']
def table(df,pcol):
    b=pd.cut(df[pcol],B,labels=LB,right=False)
    t=df.groupby(b,observed=False).apply(lambda x: pd.Series(dict(n=len(x),mean_p=x[pcol].mean() if len(x) else np.nan,hit=x.y.mean() if len(x) else np.nan,
        brier=brier(x[pcol],x.y) if len(x) else np.nan,logloss=ll(x[pcol],x.y) if len(x) else np.nan)),include_groups=False)
    tot=pd.DataFrame([dict(n=len(df),mean_p=df[pcol].mean(),hit=df.y.mean(),brier=brier(df[pcol],df.y),logloss=ll(df[pcol],df.y))],index=['ALL'])
    return pd.concat([t,tot]).round(4)
out={}
def report(name,df):
    print(f'\n=== {name}  n={len(df)}  games={df.event_id.nunique()}')
    for p in ['model_prob','p_fresh','p_shrunk','p_fixed','mkt_p']:
        t=table(df,p); out[f'{name}|{p}']=t.reset_index().to_dict('records'); print(f'-- {p}'); print(t.to_string())
# the 176 set: Dabble served >=80%
D=R[R.venue=='Dabble']
S=pd.read_csv('set176_joined.csv')[['id']]
s176=D[D.id.isin(S.id)]
report('SET176',s176)
report('SET176_walkforward_only',s176[s176.wf_ok])
report('DABBLE_ALL',D)
report('DABBLE_walkforward_only',D[D.wf_ok])
report('DABBLE_post_restore_Nov25plus',D[D.pt>='2026-11-25'])
report('OTHER_VENUES(Kalshi/Bovada/Pinnacle/Underdog, mkt=implied w/ vig)',R[R.venue!='Dabble'])
report('KALSHI',R[R.venue=='Kalshi'])
# what the fixed model allows at >=70%
hi=R[R.p_shrunk>=.70]; print('\np_shrunk>=.70:',len(hi),'hit',hi.y.mean().round(3) if len(hi) else None,'mean p',hi.p_shrunk.mean().round(3) if len(hi) else None)
print(hi.groupby(['venue']).agg(n=('y','size'),hit=('y','mean'),p=('p_shrunk','mean'),mkt=('mkt_p','mean')).round(3))
# same 176 legs: where did they go
print('\n176 legs: mean served',s176.model_prob.mean().round(3),'fresh',s176.p_fresh.mean().round(3),'shrunk',s176.p_shrunk.mean().round(3),'hit',s176.y.mean().round(3),
      '| still >=.8 fresh:',(s176.p_fresh>=.8).sum(),'shrunk:',(s176.p_shrunk>=.8).sum())
print('walk-forward w by week/market:'); print(pd.Series({f'{k[0]} {k[1]}':v for k,v in W.items()}).to_string())
print('full-sample w (for serving):',FULLW)
json.dump(dict(cap=CAP,w=FULLW,walkforward_w={f'{k[0]}|{k[1]}':v for k,v in W.items()},tables=out),open('calib_results.json','w'),indent=1,default=float)
R.to_csv('legs_scored.csv',index=False)
# breakdowns of 176 by stage
s=s176.copy()
for k in ['mtype','selection','week']:
    print(s.groupby(k).agg(n=('y','size'),hit=('y','mean'),served=('model_prob','mean'),fresh=('p_fresh','mean'),fixed=('p_fixed','mean'),mkt=('mkt_p','mean')).round(3).to_string())

# game-clustered bootstrap of Brier gain (served - fixed) on the 176 set and on all Dabble legs
rng=np.random.default_rng(7)
def boot(df,a,b,n=2000):
    g=df.groupby('event_id'); keys=list(g.groups); idx={k:g.groups[k] for k in keys}; out=[]
    for _ in range(n):
        ks=rng.choice(keys,len(keys)); ii=np.concatenate([idx[k] for k in ks]); x=df.loc[ii]
        out.append(brier(x[a],x.y)-brier(x[b],x.y))
    return np.percentile(out,[2.5,97.5]).round(4)
for nm,df in [('SET176',s176),('DABBLE_ALL',D)]:
    df=df.reset_index(drop=True)
    print(nm,'Brier gain served->fresh CI',boot(df,'model_prob','p_fresh'),' served->fixed CI',boot(df,'model_prob','p_fixed'),' fixed vs market (mkt-fixed) CI',boot(df,'mkt_p','p_fixed'))
K=R[R.venue=='Kalshi']
print('Kalshi deduped legs',len(K),'weeks',K.week.value_counts().to_dict())
print(K.groupby(pd.cut(K.mkt_p,[0,.7,.8,.9,1])).agg(n=('y','size'),hit=('y','mean'),served=('model_prob','mean'),fresh=('p_fresh','mean'),fixed=('p_fixed','mean'),mkt=('mkt_p','mean')).round(3).to_string())
F=R[R.p_fresh>=.7]
print('fresh>=.70 by side/venue'); print(F.groupby(['venue','selection']).agg(n=('y','size'),hit=('y','mean'),fresh=('p_fresh','mean'),mkt=('mkt_p','mean')).round(3).to_string())
