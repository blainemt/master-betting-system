import json,hashlib
from pathlib import Path
import numpy as np,pandas as pd
from scipy.special import expit
P=Path(__file__).resolve().parent;R=P.parents[2]
d=pd.read_csv(P/'features.csv.gz',parse_dates=['date']);r=json.loads((P/'results.json').read_text());tr=d.season.isin(['2022-23','2023-24']).to_numpy();v=d.season.isin(['2024-25','2025-26']).to_numpy();y=d.homewin.to_numpy();assert d.gid.is_unique and set(d.season)=={'2022-23','2023-24','2024-25','2025-26'}
base=['hm','am','hb','ab','hd','ad','hz','az','hs','as_'];errs={}
def newton(X):
 beta=np.zeros(X.shape[1]);pen=np.diag([0]+[.02]*(X.shape[1]-1))
 for k in range(100):
  p=expit(X@beta);g=X.T@(p-y[tr])/len(p)+pen@beta;H=(X.T*(p*(1-p)))@X/len(p)+pen;step=np.linalg.solve(H,g);beta-=step
  if max(abs(step))<1e-11:break
 assert max(abs(g))<1e-8
 return beta
def ll(y,p):return -y*np.log(p)-(1-y)*np.log1p(-p)
for name,h,a in [('close','hc','ac'),('win15','hwins','awins'),('loss15','hloss','aloss')]:
 raw=np.column_stack([d[base].to_numpy(),d[h],d[a],d[h]*d.hb,d[a]*d.ab]);X=np.column_stack([np.ones(len(d)),(raw-raw[tr].mean(axis=0))/raw[tr].std(axis=0)]);b0=newton(X[tr,:-2]);b1=newton(X[tr]);p0=np.clip(expit(X[:,:-2]@b0),.001,.999);p1=np.clip(expit(X@b1),.001,.999);gain=float(np.mean(ll(y[v],p0[v])-ll(y[v],p1[v])));err=abs(gain-r['tests'][name]['metrics']['pooled']['gain']);assert err<1e-8;errs[name]=err
 archive=R/'lanes/nba_human/round_52/results.json';q=pd.DataFrame(json.loads(archive.read_text())['matched_rows']);q.date=pd.to_datetime(q.date).dt.normalize();key=['date','home','away'];q=q[~q.duplicated(key,keep=False)];u=d[d.season=='2025-26'].copy();u['p1']=p1[d.season=='2025-26'];u['hi']=u[h]*u.hb;u['ai']=u[a]*u.ab;u=u[~u.duplicated(key,keep=False)];j=q.merge(u,on=key,validate='one_to_one');j=j[(j.homewin_x.astype(int)==j.homewin_y.astype(int))&(j.homeask>0)&(j.homeask<.99)&(j.awayask>0)&(j.awayask<.99)&(abs(j.hi-j.ai)>1e-12)]
 for side in ['higher_interaction','opposite']:
  pick=(j.hi>j.ai).to_numpy();pick=pick if side=='higher_interaction' else ~pick;hit=np.where(pick,j.homewin_y,1-j.homewin_y);ask=np.where(pick,j.homeask,j.awayask);cost=ask+.07*ask*(1-ask);roi=sum(hit-cost)/sum(cost) if len(j) else None;actual=r['economic'][name+'_'+side];assert len(j)==actual['n'] and (not len(j) or abs(roi-actual['roi'])<1e-10)
print(json.dumps({'status':'PASS','maximum_gain_error':max(errs.values()),'gain_errors':errs,'scope':'independent Newton refit and copied-price ROI arithmetic; not independent source, provenance or interval validation'},indent=2))
(P/'verification.json').write_text(json.dumps({'status':'PASS','maximum_gain_error':max(errs.values()),'gain_errors':errs,'scope':'independent Newton refit and copied-price ROI arithmetic; not independent source, provenance or interval validation'},indent=2)+'\n')
