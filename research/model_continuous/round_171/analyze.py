import csv, hashlib, json
from pathlib import Path
from datetime import datetime
import numpy as np

root=Path('/workspace/master-betting/research/model_continuous')
src=root/'round_168/cohort.csv'
rows=[]
with src.open(newline='') as f:
    for r in csv.DictReader(f):
        try:
            last=float(r['last']); bid=float(r['yes_bid']); ask=float(r['yes_ask']); mid=float(r['mid']); y=int(r['y'])
            age=(datetime.fromisoformat(r['scheduled_start_utc'])-datetime.fromisoformat(r['candle_end_utc'])).total_seconds()/3600
            if not all(np.isfinite([last,bid,ask,mid,age])) or not (0<last<1 and 0<bid<=ask<1 and 0<mid<1 and age>=0 and y in (0,1)): continue
            assert abs(mid-(bid+ask)/2)<1e-9
            rows.append(dict(game_id=r['game_id'],ticker=r['ticker'],date=r['date_pt'],age=age,width=100*(ask-bid),mid=mid,ask=ask,last=last,y=y))
        except (ValueError,TypeError,KeyError): continue
assert len({r['game_id'] for r in rows})==len(rows)
train=[r for r in rows if r['date']<='2026-11-20']; test=[r for r in rows if '2026-11-21'<=r['date']<='2026-11-28']
assert len(train)+len(test)==len(rows) and train and test

def matrix(rs, interaction):
    z=np.array([[1,r['age'],r['width'],r['age']*r['width']] for r in rs],dtype=float)
    return z if interaction else z[:,:3]
def fit(interaction):
    x=matrix(train,interaction); z=np.array([r['last']-r['mid'] for r in train]); penalty=np.eye(x.shape[1]); penalty[0,0]=0
    return np.linalg.solve(x.T@x+penalty,x.T@z)
coef_a=fit(False);coef_i=fit(True)
xa=matrix(test,False);xi=matrix(test,True); da=xa@coef_a;di=xi@coef_i
for r,a,i in zip(test,da,di):
    r['div_add']=float(a);r['div_interaction']=float(i);r['p_add']=float(np.clip(r['mid']+a,.001,.999));r['p_interaction']=float(np.clip(r['mid']+i,.001,.999))
with (root/'round_171/cohort.csv').open('w',newline='') as f:
    writer=csv.DictWriter(f,fieldnames=list(test[0]));writer.writeheader();writer.writerows(test)
y=np.array([r['y'] for r in test]); observed=np.array([r['last']-r['mid'] for r in test]); scores={}
for name,key in [('interaction','p_interaction'),('additive','p_add'),('mid','mid'),('ask','ask')]:
    p=np.array([r[key] for r in test]);pclip=np.clip(p,.001,.999)
    scores[name]={'mean_p':float(np.mean(p)),'brier':float(np.mean((p-y)**2)),'ll':float(np.mean(-y*np.log(pclip)-(1-y)*np.log1p(-pclip)))}
D=lambda rs:len(set(r['date'] for r in rs))
result={'source_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'train_n':len(train),'train_dates':D(train),'test_n':len(test),'test_games':len(set(r['game_id'] for r in test)),'test_dates':D(test),'test_hits':int(y.sum()),'coef_additive':coef_a.tolist(),'coef_interaction':coef_i.tolist(),'divergence_mse_additive':float(np.mean((da-observed)**2)),'divergence_mse_interaction':float(np.mean((di-observed)**2)),'scores':scores,'bootstrap':None,'held_out_oos':0,'new_live_ask':0,'promotions':0}
if D(test)>=10:
    rng=np.random.default_rng(171); dates=np.array(sorted(set(r['date'] for r in test)));ix={d:np.flatnonzero(np.array([r['date'] for r in test])==d) for d in dates};draw=[]
    pi=np.array([r['p_interaction'] for r in test]);ask=np.array([r['ask'] for r in test]);padd=np.array([r['p_add'] for r in test])
    for _ in range(10000):
        ids=np.concatenate([ix[d] for d in rng.choice(dates,len(dates),replace=True)])
        ll=lambda p:-y[ids]*np.log(np.clip(p[ids],.001,.999))-(1-y[ids])*np.log1p(-np.clip(p[ids],.001,.999))
        draw.append([np.mean((di[ids]-observed[ids])**2-(da[ids]-observed[ids])**2),np.mean((pi[ids]-y[ids])**2-(ask[ids]-y[ids])**2),np.mean(ll(pi)-ll(ask)),np.mean((pi[ids]-y[ids])**2-(padd[ids]-y[ids])**2),np.mean(ll(pi)-ll(padd))])
    result['bootstrap']=dict(zip(['divergence_mse_interaction_minus_additive','brier_interaction_minus_ask','ll_interaction_minus_ask','brier_interaction_minus_additive','ll_interaction_minus_additive'],np.quantile(draw,[.025,.975],axis=0).T.tolist()))
(root/'round_171/results.json').write_text(json.dumps(result,indent=2)+'\n'); print(json.dumps(result,indent=2))
