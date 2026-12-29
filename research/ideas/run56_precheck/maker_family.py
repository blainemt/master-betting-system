# Per-leg maker markup by series family: OLS of log(best_quote/posted) on leg counts by family (quotes only, no outcomes).
import json, collections, numpy as np, re
Q=[q for q in json.load(open('research/ideas/run56_precheck/quotes_norm.json')) if q['legs'] and q['best_mult'] and q['posted']]
for q in Q: q['pct']=q['best_mult']/q['posted']
def fam(t):
    s=t.split('-')[0]
    return s
fams=collections.Counter(fam(l[0]) for q in Q for l in q['legs'])
keep=[f for f,c in fams.items() if c>=40]
print('rfqs',len(Q),'legs',sum(fams.values()),'families',fams.most_common(15))
X=[];y=[];dates=collections.Counter()
for q in Q:
    c=collections.Counter(fam(l[0]) for l in q['legs'])
    X.append([c.get(f,0) for f in keep]+[sum(v for k,v in c.items() if k not in keep),1.0]); y.append(np.log(q['pct']))
    dates[(q['ts'] or '')[:10]]+=1
X=np.array(X,float);y=np.array(y)
b,res,rk,sv=np.linalg.lstsq(X,y,rcond=None)
print('dates',sorted(dates.items()))
print('rank',rk,'of',X.shape[1])
for f,v in zip(keep+['other','const'],b): print('  %-22s per-leg factor %.4f (log %.4f)'%(f,np.exp(v),v))
# simple per-leg pct^(1/n)
pl=[q['pct']**(1/len(q['legs'])) for q in Q]
print('per-leg PCT^(1/n) median %.4f'%np.median(pl))
nl=np.array([len(q['legs']) for q in Q]); print('n_legs median',np.median(nl),'min',nl.min(),'max',nl.max())
print('corr log pct vs n_legs %.3f'%np.corrcoef(nl,y)[0,1])
