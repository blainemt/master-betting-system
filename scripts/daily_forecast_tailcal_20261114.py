"""Walk-forward (prior-PT-slate-only) Platt recalibration diagnostic for frozen `forecasts` models.
Read-only on master.db; original forecasts untouched. Writes data/iteration/forecast_tailcal_2026-11-14.json."""
import sqlite3,math,json,collections
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
ROOT=Path(__file__).resolve().parents[1];PT=ZoneInfo('America/Los_Angeles')
def sig(z):z=max(-30,min(30,z));return 1/(1+math.exp(-z))
def lg(p):p=min(1-1e-4,max(1e-4,p));return math.log(p/(1-p))
def fit(xs,ys,it=200):
    a,b=0.0,1.0
    for _ in range(it):
        ga=gb=haa=hab=hbb=0.0
        for x,y in zip(xs,ys):
            p=sig(a+b*x);w=p*(1-p);ga+=p-y;gb+=(p-y)*x;haa+=w;hab+=w*x;hbb+=w*x*x
        haa+=1e-3;hbb+=1e-3+1.0;gb+=(b-1)*1.0  # ridge toward identity
        det=haa*hbb-hab*hab
        if not math.isfinite(det):break
        if det<=0:break
        da=(hbb*ga-hab*gb)/det;db=(haa*gb-hab*ga)/det;a-=max(-1,min(1,da));b-=max(-1,min(1,db))
        if abs(da)+abs(db)<1e-8:break
    return a,b
def ll(p,y):p=min(1-1e-6,max(1e-6,p));return -(y*math.log(p)+(1-y)*math.log(1-p))
c=sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro',uri=True,timeout=120)
by=collections.defaultdict(list)
for m,p,y,s in c.execute("SELECT model,prob,y,start_utc FROM forecasts WHERE y IS NOT NULL AND status='graded' AND locked_at<start_utc AND prob IS NOT NULL"):
    by[m].append((datetime.fromisoformat(s.replace('Z','+00:00')).astimezone(PT).date().isoformat(),float(p),int(y)))
out={}
for m,v in sorted(by.items()):
    dates=sorted({d for d,_,_ in v})
    res=[];tail=[]
    for d in dates:
        tr=[r for r in v if r[0]<d];te=[r for r in v if r[0]==d]
        if len(tr)<300 or len({r[0] for r in tr})<3:continue
        a,b=fit([lg(p) for _,p,_ in tr],[y for *_,y in tr])
        for _,p,y in te:
            q=sig(a+b*lg(p));res.append((ll(p,y),ll(q,y),(p-y)**2,(q-y)**2))
            if max(p,1-p)>=0.95:tail.append((max(p,1-p),max(q,1-q),y if p>=.5 else 1-y))
    if len(res)<200:continue
    n=len(res);dl=[r[1]-r[0] for r in res];mu=sum(dl)/n;sd=(sum((x-mu)**2 for x in dl)/(n-1))**.5
    full=fit([lg(p) for _,p,_ in v],[y for *_,y in v])
    out[m]=dict(n_oos=n,ll_raw=sum(r[0] for r in res)/n,ll_platt=sum(r[1] for r in res)/n,ll_diff=mu,ll_diff_ci95_naive=[mu-1.96*sd/n**.5,mu+1.96*sd/n**.5],
                brier_raw=sum(r[2] for r in res)/n,brier_platt=sum(r[3] for r in res)/n,
                raw95plus=dict(n=len(tail),pred=sum(t[0] for t in tail)/len(tail) if tail else None,recal_pred=sum(t[1] for t in tail)/len(tail) if tail else None,hit=sum(t[2] for t in tail)/len(tail) if tail else None),
                full_sample_platt=dict(a=full[0],b=full[1]))
    print(m,n,round(mu,4),[round(x,4) for x in out[m]['ll_diff_ci95_naive']],'tail',out[m]['raw95plus'],'b=%.2f'%full[1])
doc=dict(date='2026-11-14',deployed=False,method='Expanding-window Platt per forecast model, fit on prior PT slates only (>=300 rows, >=3 dates); naive row CI (not game-clustered). Diagnostic only; frozen forecasts unchanged; no real-line superiority implied.',models=out)
(ROOT/'data/iteration/forecast_tailcal_2026-11-14.json').write_text(json.dumps(doc,indent=2)+'\n')
