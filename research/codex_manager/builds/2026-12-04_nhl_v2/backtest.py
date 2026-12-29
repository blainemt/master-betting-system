"""Daily expanding refits, past-OOS-only Platt calibration, paired bootstrap."""
import csv,json,math
from itertools import groupby
import numpy as np
from model import HERE,V1,v1,rows_and_state,fit,calibrate_fit,calibrate,sha

def main():
    games=v1.load_games();rows,_=rows_and_state(games)
    with (V1/'oos_predictions.csv').open() as f: old={int(r['id']):r for r in csv.DictReader(f)}
    dates=sorted(set(r['date'] for r in rows)); output=[];training=[]
    for date,group in groupby(rows,key=lambda r:r['date']):
        day=list(group)
        if any(r['id'] in old for r in day):
            assert all(r['id'] in old for r in day)
            model=fit(training);raw=model.predict_proba([r['x'] for r in day])[:,1];cal=calibrate_fit(output); ps=calibrate(cal,raw)
            for r,p,q in zip(day,raw,ps):
                o=old[r['id']];output.append(dict(id=r['id'],date=date,win=r['win'],raw=float(p),v2=float(q),v1=float(o['model']),elo=r['elo'],home=float(np.mean([t['win'] for t in training])),calibrated=cal is not None))
        training+=day
    with (HERE/'oos_predictions.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(output[0]));w.writeheader();w.writerows(output)
    y=np.array([r['win'] for r in output]); rng=np.random.default_rng(20261204); idx=rng.integers(0,len(y),size=(2000,len(y)))
    losses={}; metrics={}
    for name in ['v2','v1','elo','home']:
        p=np.clip(np.array([r[name] for r in output]),1e-9,1-1e-9)
        losses[name]={'log_loss':-(y*np.log(p)+(1-y)*np.log(1-p)),'brier':(p-y)**2}
        metrics[name]={k:float(np.mean(v)) for k,v in losses[name].items()}
    comparisons=[]
    for other in ['v1','elo','home']:
        for metric in ['log_loss','brier']:
            d=losses['v2'][metric]-losses[other][metric];est=float(np.mean(d)); boot=np.mean(d[idx],axis=1);ci=np.quantile(boot,[.025,.975]).tolist()
            p=min(1.,2*(min(np.sum(boot<=0),np.sum(boot>=0))+1)/(len(boot)+1))
            comparisons.append(dict(comparator=other,metric=metric,difference=est,ci=ci,p=p))
    order=sorted(range(len(comparisons)),key=lambda i:comparisons[i]['p']); running=0
    for rank,i in enumerate(order):running=max(running,min(1,(len(order)-rank)*comparisons[i]['p']));comparisons[i]['holm_p']=running
    bins=[]
    for low,high in [(.7,.8),(.8,.9)]:
        sides=[(p,z) for r in output for p,z in [(r['v2'],r['win']),(1-r['v2'],1-r['win'])] if low<=p<high]
        bins.append(dict(low=low,high=high,n=len(sides),mean_p=float(np.mean([x[0] for x in sides])) if sides else None,hit_rate=float(np.mean([x[1] for x in sides])) if sides else None))
    result=dict(n=len(y),dates=[output[0]['date'],output[-1]['date']],scores=metrics,comparisons=comparisons,bins=bins,calibrated_games=sum(r['calibrated'] for r in output),bootstrap_replicates=2000,market='unavailable',source_history_sha256=sha(V1/'games.json.gz'),v1_oos_sha256=sha(V1/'oos_predictions.csv'))
    (HERE/'oos_results.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
if __name__=='__main__':main()
