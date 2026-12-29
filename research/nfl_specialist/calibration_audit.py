"""NFL 80%+ calibration audit + OOS recalibration test (Dec 8 2026).
Inputs: /tmp/nfl_graded.pkl from extract_nfl_graded.py (pick_log, master.db opened read-only).
Outputs: research/nfl_specialist/audit_out/*.csv|json. No DB writes, no model code changes."""
import sys, json, math
sys.path.insert(0,'research/nfl_specialist')
import numpy as np, pandas as pd
from prep import load
from sklearn.linear_model import LogisticRegression
from sklearn.isotonic import IsotonicRegression
OUT='research/nfl_specialist/audit_out'; import os; os.makedirs(OUT,exist_ok=True)
EPS=1e-4
lg=lambda p: np.log(np.clip(p,EPS,1-EPS)/(1-np.clip(p,EPS,1-EPS)))
sig=lambda x: 1/(1+np.exp(-x))
def brier(p,y): return float(np.mean((p-y)**2))
def ll(p,y): p=np.clip(p,EPS,1-EPS); return float(-np.mean(y*np.log(p)+(1-y)*np.log(1-p)))
R={}
df=load()
raw=pd.read_pickle('/tmp/nfl_graded.pkl')
# ---------- recent-form feature from prior graded actuals (strictly earlier games) ----------
raw['start']=pd.to_datetime(raw.start_utc,utc=True,errors='coerce',format='mixed')
g=raw[raw.player.notna()&raw.actual.notna()].copy()
g['mtype']=g.market.str.replace('PROP:player_','',regex=False)
g=g.drop_duplicates(['player','mtype','event_id'])[['player','mtype','event_id','start','actual']].sort_values('start')
def form(row):
    h=g[(g.player==row.player)&(g.mtype==row.mtype)&(g.start<row.start-pd.Timedelta(hours=12))].tail(3)
    return pd.Series({'form_n':len(h),'form_mean':h.actual.mean() if len(h) else np.nan})
D=df[(df.venue=='Dabble')&df.model_prob.notna()&df.mkt_p.notna()].copy()
D=pd.concat([D,D.apply(form,axis=1)],axis=1)
side=np.where(D.selection=='over',1,-1)
D['form_gap']=side*(D.form_mean-D.line)/np.maximum(D.line,1.0)   # >0 = recent form supports the side
D['proj_gap']=side*(D.projected_stat-D.line)/np.maximum(D.line,1.0)
D['gap_pts']=100*(D.model_prob-D.mkt_p)
D['bucket']=pd.cut(D.model_prob,[0,.5,.6,.7,.8,.85,.9,1.0],include_lowest=True).astype(str)
D['type']=D.mtype+'|'+D.selection
D.to_pickle('/tmp/nfl_audit_D.pkl')
def rel(x,p='model_prob'):
    return x.groupby('bucket').agg(n=('y','size'),hit=('y','mean'),model=(p,'mean'),market=('mkt_p','mean')).round(3)
R['n_dabble']=len(D); R['weeks']=D.groupby('week').size().to_dict()
rel(D).to_csv(f'{OUT}/reliability_dabble_all.csv')
H=D[D.model_prob>=.8]
R['dabble_80plus']=dict(n=len(H),hit=round(H.y.mean(),4),model=round(H.model_prob.mean(),4),market=round(H.mkt_p.mean(),4),games=int(H.event_id.nunique()))
H.groupby('type').agg(n=('y','size'),hit=('y','mean'),model=('model_prob','mean'),market=('mkt_p','mean'),proj_gap=('proj_gap','mean')).round(3).to_csv(f'{OUT}/dabble_80plus_by_type.csv')
D[D.model_prob>=.6].groupby(['type']).agg(n=('y','size'),hit=('y','mean'),model=('model_prob','mean'),market=('mkt_p','mean')).round(3).to_csv(f'{OUT}/dabble_60plus_by_type.csv')
# projection bias
pb=D[D.projected_stat.notna()].groupby('mtype').apply(lambda x: pd.Series(dict(n=len(x),actual_minus_proj=(x.actual-x.projected_stat).mean(),actual_minus_line=(x.actual-x.line).mean(),proj_minus_line=(x.projected_stat-x.line).mean(),median_actual_minus_proj=(x.actual-x.projected_stat).median()))).round(2)
pb.to_csv(f'{OUT}/projection_bias.csv')
# disagreement bands
D['gapband']=pd.cut(D.gap_pts,[-100,-10,0,10,20,30,100]).astype(str)
D.groupby('gapband').agg(n=('y','size'),hit=('y','mean'),model=('model_prob','mean'),market=('mkt_p','mean')).round(3).to_csv(f'{OUT}/by_model_minus_market.csv')
# form support for 80%+
H=D[D.model_prob>=.8].copy()
H['form_supports']=np.where(H.form_n==0,'no history',np.where(H.form_gap>0,'form supports side','form against side'))
H.groupby('form_supports').agg(n=('y','size'),hit=('y','mean'),model=('model_prob','mean'),market=('mkt_p','mean')).round(3).to_csv(f'{OUT}/dabble_80plus_by_form.csv')
cols=['pt','player','mtype','selection','line','model_prob','mkt_p','gap_pts','projected_stat','form_n','form_mean','actual','result','event_id']
H[cols].sort_values(['result','pt']).to_csv(f'{OUT}/dabble_80plus_legs.csv',index=False)
# ---------- OOS: methods ----------
def fit_predict(tr,te):
    P={}
    P['raw']=te.model_prob.values
    P['market']=te.mkt_p.values
    m=LogisticRegression(C=1e6).fit(lg(tr.model_prob.values)[:,None],tr.y); P['platt']=m.predict_proba(lg(te.model_prob.values)[:,None])[:,1]
    X=lambda d: np.c_[lg(d.model_prob.values),lg(d.mkt_p.values)]
    m=LogisticRegression(C=1e6).fit(X(tr),tr.y); P['blend_logit']=m.predict_proba(X(te))[:,1]; coef=m.coef_[0].tolist()
    ws=np.linspace(0,1,101); best=min(ws,key=lambda w: ll(tr.mkt_p.values+w*(tr.model_prob.values-tr.mkt_p.values),tr.y.values))
    P['shrink_to_market']=te.mkt_p.values+best*(te.model_prob.values-te.mkt_p.values)
    P['cap_mkt_pm10']=np.clip(te.model_prob.values,te.mkt_p.values-.10,te.mkt_p.values+.10)
    iso=IsotonicRegression(out_of_bounds='clip',y_min=.01,y_max=.99).fit(tr.model_prob,tr.y); P['isotonic']=iso.predict(te.model_prob)
    # per-side platt (over/under), fallback global
    pp=P['platt'].copy()
    for s in ['over','under']:
        a=tr.selection==s; b=(te.selection==s).values
        if a.sum()>=100 and b.sum():
            m=LogisticRegression(C=1e6).fit(lg(tr.model_prob[a].values)[:,None],tr.y[a]); pp[b]=m.predict_proba(lg(te.model_prob[b].values)[:,None])[:,1]
    P['platt_by_side']=pp
    # blend + recent-form feature (new feature -> OOS test)
    def XF(d):
        fg=d.form_gap.fillna(0).clip(-2,2).values; has=(d.form_n>0).astype(float).values
        return np.c_[lg(d.model_prob.values),lg(d.mkt_p.values),fg,has]
    m=LogisticRegression(C=1.0).fit(XF(tr),tr.y); P['blend_plus_form']=m.predict_proba(XF(te))[:,1]
    return P,dict(shrink_w=float(best),blend_coef=coef)
def score(P,te,tag):
    rows=[]
    y=te.y.values; hi=(te.model_prob>=.8).values
    for k,p in P.items():
        sel=p>=.8
        rows.append(dict(split=tag,method=k,n=len(y),brier=round(brier(p,y),4),logloss=round(ll(p,y),4),
            n_raw80=int(hi.sum()),brier_raw80=round(brier(p[hi],y[hi]),4) if hi.sum() else None,mean_p_raw80=round(float(p[hi].mean()),3) if hi.sum() else None,hit_raw80=round(float(y[hi].mean()),3) if hi.sum() else None,
            n_sel80=int(sel.sum()),hit_sel80=round(float(y[sel].mean()),3) if sel.sum() else None,mean_p_sel80=round(float(p[sel].mean()),3) if sel.sum() else None,
            n_sel70=int((p>=.7).sum()),hit_sel70=round(float(y[p>=.7].mean()),3) if (p>=.7).sum() else None,mean_p_sel70=round(float(p[p>=.7].mean()),3) if (p>=.7).sum() else None))
    return rows
weeks=sorted(D.week.unique())
tr=D[D.week<='2026-11-22']; te=D[D.week>='2026-11-29']
P,params=fit_predict(tr,te); R['split']=dict(train_weeks=sorted(tr.week.unique()),test_weeks=sorted(te.week.unique()),n_train=len(tr),n_test=len(te),**params)
rows=score(P,te,'fit<=Nov22,test Nov29+Dec6')
# test-set bucket calibration for raw vs top methods
bk=[]
for k in ['raw','market','platt','blend_logit','shrink_to_market','blend_plus_form']:
    t=te.assign(p=P[k]); t['pb']=pd.cut(t.p,[0,.5,.6,.7,.8,1.0],include_lowest=True).astype(str)
    b=t.groupby('pb').agg(n=('y','size'),hit=('y','mean'),mean_p=('p','mean')).round(3).reset_index(); b['method']=k; bk.append(b)
pd.concat(bk).to_csv(f'{OUT}/oos_bucket_calibration.csv',index=False)
# walk-forward by week (fit on all prior weeks)
wf=[];allp={}
for w in weeks:
    tr2=D[D.week<w]; te2=D[D.week==w]
    if len(tr2)<500 or len(te2)<50: continue
    P2,_=fit_predict(tr2,te2)
    for k,p in P2.items(): allp.setdefault(k,[]).append(p)
    allp.setdefault('_y',[]).append(te2.y.values); allp.setdefault('_hi',[]).append((te2.model_prob>=.8).values); allp.setdefault('_g',[]).append(te2.event_id.values)
    wf+=score(P2,te2,f'walkforward {w}')
y=np.concatenate(allp['_y']); hi=np.concatenate(allp['_hi']); gid=np.concatenate(allp['_g'])
pooled=[]
for k in [k for k in allp if not k.startswith('_')]:
    p=np.concatenate(allp[k]); sel=p>=.8
    pooled.append(dict(method=k,n=len(y),brier=round(brier(p,y),4),logloss=round(ll(p,y),4),brier_raw80=round(brier(p[hi],y[hi]),4),n_raw80=int(hi.sum()),n_sel80=int(sel.sum()),hit_sel80=round(float(y[sel].mean()),3) if sel.sum() else None,mean_p_sel80=round(float(p[sel].mean()),3) if sel.sum() else None,n_sel70=int((p>=.7).sum()),hit_sel70=round(float(y[p>=.7].mean()),3) if (p>=.7).sum() else None))
# game-clustered bootstrap of Brier/LL improvement vs raw (pooled walk-forward)
rng=np.random.default_rng(20261208); ug=np.unique(gid); idx={g:np.where(gid==g)[0] for g in ug}
praw=np.concatenate(allp['raw'])
for row in pooled:
    p=np.concatenate(allp[row['method']]); db=[];dl=[]
    for _ in range(2000):
        ii=np.concatenate([idx[g] for g in rng.choice(ug,len(ug))])
        db.append(brier(praw[ii],y[ii])-brier(p[ii],y[ii])); dl.append(ll(praw[ii],y[ii])-ll(p[ii],y[ii]))
    row['brier_gain_vs_raw_CI95']=[round(float(np.percentile(db,2.5)),4),round(float(np.percentile(db,97.5)),4)]
    row['ll_gain_vs_raw_CI95']=[round(float(np.percentile(dl,2.5)),4),round(float(np.percentile(dl,97.5)),4)]
R['walkforward_pooled_games']=int(len(ug))
pd.DataFrame(rows).to_csv(f'{OUT}/oos_split_metrics.csv',index=False)
pd.DataFrame(wf).to_csv(f'{OUT}/oos_walkforward_by_week.csv',index=False)
pd.DataFrame(pooled).to_csv(f'{OUT}/oos_walkforward_pooled.csv',index=False)
# ---------- Kalshi NFL prop legs (real tickets) ----------
K=df[(df.venue=='Kalshi')&df.model_prob.notna()&df.player.notna()].drop_duplicates(['pt','player','mtype','selection','line']).copy()
K['bucket']=pd.cut(K.model_prob,[0,.5,.6,.7,.8,.85,.9,1.0],include_lowest=True).astype(str)
K.groupby(['mtype','bucket']).agg(n=('y','size'),hit=('y','mean'),model=('model_prob','mean'),ask=('mkt_p','mean')).dropna().round(3).to_csv(f'{OUT}/kalshi_props_reliability.csv')
KH=K[K.model_prob>=.8]
R['kalshi_props_80plus']=dict(n=len(KH),hit=round(KH.y.mean(),4),model=round(KH.model_prob.mean(),4),ask=round(KH.mkt_p.mean(),4),weeks=KH.week.value_counts().to_dict(),games=int(KH.event_id.nunique()))
KH[['pt','player','mtype','selection','line','model_prob','mkt_p','actual','result']].sort_values(['result','pt']).to_csv(f'{OUT}/kalshi_80plus_legs.csv',index=False)
KH.groupby('mtype').agg(n=('y','size'),hit=('y','mean'),model=('model_prob','mean'),ask=('mkt_p','mean')).round(3).to_csv(f'{OUT}/kalshi_80plus_by_type.csv')
# Kalshi game lines: does any NFL model prob exist?
G=df[(df.venue=='Kalshi')&df.market.isin(['SPREAD','TOTAL','ML'])]
R['kalshi_gamelines']={m:dict(n=int((G.market==m).sum()),model_prob_present=int(G[G.market==m].model_prob.notna().sum()),blended_eq_0p5=int((G[G.market==m].blended_prob.round(4)==.5).sum())) for m in ['SPREAD','TOTAL','ML']}
ML=G[(G.market=='ML')&(G.blended_prob.round(4)!=.5)]
ML=ML.assign(bucket=pd.cut(ML.blended_prob,[0,.5,.6,.7,.8,1.0]).astype(str))
ML.groupby('bucket').agg(n=('y','size'),hit=('y','mean'),model=('blended_prob','mean'),ask=('venue_implied','mean')).round(3).to_csv(f'{OUT}/kalshi_ml_reliability.csv')
json.dump(R,open(f'{OUT}/summary.json','w'),indent=1,default=str)
print(json.dumps(R,indent=1,default=str))
