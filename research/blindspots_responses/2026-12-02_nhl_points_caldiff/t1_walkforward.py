#!/usr/bin/env python3
"""Task 1 part 5: walk-forward test (expanding by night, >=5 train nights) of candidate cal fixes on NHL points YES ask .50-.94 (paper-trial graded legs, Nov 6-30).
Descriptive only. Night-cluster bootstrap 2000 reps seed 20261202. Proposed fixes are NOT applied anywhere."""
import sys, json, gzip, glob, os, numpy as np
from sklearn.linear_model import LogisticRegression
ROOT='/workspace/master-betting'; rng=np.random.default_rng(20261202); EPS=1e-3
rows=[]
for dd in sorted(glob.glob(f'{ROOT}/data/paper_trial_2026-11-06_to_2026-12-05/days/2026-*')):
    fs=sorted(glob.glob(dd+'/leg_grades_*.json.gz'))
    if not fs: continue
    night=os.path.basename(dd); seen=set()
    for l in json.load(gzip.open(fs[-1])):
        if l.get('league')!='nhl' or l.get('market')!='PROP:player_points' or l.get('side')!='yes' or l.get('grade') not in('win','loss'): continue
        p,a=l.get('model_p'),l.get('ask')
        if p is None or a is None or not(.5<=a<=.94) or l['ticker'] in seen: continue
        seen.add(l['ticker']); rows.append((night,float(p),float(a),int(l['grade']=='win')))
N=np.array([r[0] for r in rows]); p=np.array([r[1] for r in rows]); a=np.array([r[2] for r in rows]); y=np.array([r[3] for r in rows],float)
print('n',len(y),'nights',len(set(N)),'range',min(N),max(N))
lg=lambda x:np.log(np.clip(x,EPS,1-EPS)/(1-np.clip(x,EPS,1-EPS))); sg=lambda z:1/(1+np.exp(-z))
nights=sorted(set(N)); pred={k:np.full(len(y),np.nan) for k in ['ask','raw','cal_prod(w=.35)','refit_w','ask+offset','cal+offset','stack_icpt','offset_by_askbucket']}
ll=lambda q,t:-np.mean(t*np.log(np.clip(q,EPS,1-EPS))+(1-t)*np.log(1-np.clip(q,EPS,1-EPS)))
for i,nt in enumerate(nights):
    if i<5: continue
    tr=np.isin(N,nights[:i]); te=N==nt
    pred['ask'][te]=a[te]; pred['raw'][te]=p[te]
    cal=lambda pp,aa:np.where(pp>=.95,aa,.35*pp+.65*aa)
    pred['cal_prod(w=.35)'][te]=cal(p[te],a[te])
    ws=np.linspace(0,1,101); w=ws[int(np.argmin([ll(x*p[tr]+(1-x)*a[tr],y[tr]) for x in ws]))]; pred['refit_w'][te]=w*p[te]+(1-w)*a[te]
    off=(y[tr]-a[tr]).mean(); pred['ask+offset'][te]=np.clip(a[te]+off,.01,.99)
    off2=(y[tr]-cal(p[tr],a[tr])).mean(); pred['cal+offset'][te]=np.clip(cal(p[te],a[te])+off2,.01,.99)
    m=LogisticRegression(C=1e6,max_iter=2000).fit(np.c_[lg(p[tr]),lg(a[tr])],y[tr]); pred['stack_icpt'][te]=m.predict_proba(np.c_[lg(p[te]),lg(a[te])])[:,1]
    q=np.empty(te.sum()); bk=lambda x:np.digitize(x,[.55,.60,.70])
    for j,(aa,bb) in enumerate(zip(a[te],bk(a[te]))):
        mm=tr&(bk(a)==bb); o=(y[mm]-a[mm]).mean() if mm.sum()>=20 else off; q[j]=aa+o
    pred['offset_by_askbucket'][te]=np.clip(q,.01,.99)
mask=~np.isnan(pred['ask']); print('OOS legs',mask.sum(),'nights',len(set(N[mask])),'first test night',min(N[mask].tolist()))
brier=lambda q,t:np.mean((q-t)**2)
# paired night-cluster bootstrap for Brier and logloss differences
us=sorted(set(N[mask])); idx=[np.where(mask&(N==u))[0] for u in us]
def pb(k1,k2,loss):
    per=np.array([[len(i),loss(pred[k1][i],y[i])*len(i),loss(pred[k2][i],y[i])*len(i)] for i in idx]); d=[]
    for _ in range(2000):
        s=per[rng.integers(0,len(us),len(us))].sum(0); d.append((s[1]-s[2])/s[0])
    s=per.sum(0); return (s[1]-s[2])/s[0],np.percentile(d,2.5),np.percentile(d,97.5)
print(f'\n{"method":22s} {"Brier":>8s} {"LL":>8s} {"mean p":>7s} {"hit":>6s} {"bias(p-y)":>9s} | dBrier vs prod cal [CI] | dLL vs prod cal [CI]')
for k in pred:
    d1=pb(k,'cal_prod(w=.35)',lambda q,t:np.mean((q-t)**2)) if k!='cal_prod(w=.35)' else (0,0,0); d2=pb(k,'cal_prod(w=.35)',ll) if k!='cal_prod(w=.35)' else (0,0,0)
    q=pred[k][mask]; print(f'{k:22s} {brier(q,y[mask]):8.5f} {ll(q,y[mask]):8.5f} {q.mean():7.4f} {y[mask].mean():6.4f} {q.mean()-y[mask].mean():+9.4f} | {d1[0]:+.5f} [{d1[1]:+.5f},{d1[2]:+.5f}] | {d2[0]:+.5f} [{d2[1]:+.5f},{d2[2]:+.5f}]')
