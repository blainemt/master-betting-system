import json, numpy as np, collections, sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
rng=np.random.default_rng(20261128); EPS=1e-3
d=json.load(open('../strategy_lab/real_legs_graded.json'))
seen={}; 
for l in d:
    if l.get('hit') not in (0,1) or l.get('p') is None or l.get('ask') is None or not 0<l['ask']<1: continue
    k=(l['date'],l['ticker'],l['side']); seen[k]=l
rows=list(seen.values()); print('graded legs w/ p&ask',len(rows), collections.Counter(r['sport'] for r in rows))
print('src',collections.Counter(r['src'] for r in rows))
W={'nba':.13,'nhl':.35,'nfl':0.,'cfb':0.}
def br(p,y): return float(np.mean((p-y)**2))
def ll(p,y): p=np.clip(p,EPS,1-EPS); return float(-np.mean(y*np.log(p)+(1-y)*np.log(1-p)))
for cut in ('all','>=2026-11-09'):
  print('\n##',cut)
  for sp in ('nba','nhl','nfl','cfb','ALL'):
    s=[r for r in rows if (sp=='ALL' or r['sport']==sp) and (cut=='all' or r['date']>='2026-11-09')]
    if len(s)<20: continue
    p=np.array([r['p'] for r in s]);a=np.array([r['ask'] for r in s]);y=np.array([r['hit'] for r in s],float);dt=np.array([r['date'] for r in s])
    w=np.array([W.get(r['sport'],0) for r in s]); pc=np.where(p>=.95,a,p); sl=w*pc+(1-w)*a
    # date-cluster bootstrap on raw-ask and sl-ask
    ds=sorted(set(dt)); 
    def bd(x,z):
        per=np.array([[ (dt==u).sum(), (((x-y)**2)[dt==u]).sum(), (((z-y)**2)[dt==u]).sum()] for u in ds]); out=[]
        for _ in range(2000):
            i=rng.integers(0,len(ds),len(ds)); t=per[i].sum(0); out.append((t[1]-t[2])/t[0])
        t=per.sum(0); return round((t[1]-t[2])/t[0],4),[round(float(np.percentile(out,2.5)),4),round(float(np.percentile(out,97.5)),4)]
    print(sp,'n',len(s),'dates',len(ds),'hit',round(y.mean(),3),'mean p',round(p.mean(),3),'mean ask',round(a.mean(),3))
    print('   brier raw/ask/sl',round(br(p,y),4),round(br(a,y),4),round(br(sl,y),4),' ll',round(ll(p,y),4),round(ll(a,y),4),round(ll(sl,y),4))
    print('   d(raw-ask)',bd(p,a),' d(sl-ask)',bd(sl,a),' d(sl-raw)',bd(sl,p))
    hi=p>=.95
    if hi.sum(): print('   p>=.95 n',int(hi.sum()),'hit',round(y[hi].mean(),3),'p',round(p[hi].mean(),3),'ask',round(a[hi].mean(),3))
