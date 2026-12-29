# scout357: what placing 4-8h early costs vs ~1h before tip: Brier of early vs late Kalshi mid, and drift-on-outcome. Read-only, exploratory.
import json, math, numpy as np
from datetime import datetime
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
T=lambda s: datetime.fromisoformat(s.replace('Z','+00:00'))
res={}
for l in open('research/forward_tracker/results.jsonl'):
    try: x=json.loads(l)
    except: continue
    if x.get('status') in ('finalized','settled') and x.get('result') in ('yes','no'): res[x['ticker']]=x['result']
Q={}
for l in open('research/forward_tracker/log.jsonl'):
    try: x=json.loads(l)
    except: continue
    if x.get('src')!='live' or x.get('ticker') not in res or x.get('ask') is None or x.get('bid') is None: continue
    try: lead=(T(x['tip'])-T(x['logged_at'])).total_seconds()/3600
    except: continue
    if lead<0 or lead>8: continue
    a,b=float(x['ask']),float(x['bid'])
    if a-b>0.06: continue
    Q.setdefault(x['leg'],[]).append(dict(lead=lead,mid=(a+b)/2,ask=a,sport=x['sport'],market=x.get('market'),game=x.get('game_id') or x.get('event'),y=1 if res[x['ticker']]==x['side'] else 0,date=x['tip'][:10]))
R=[]
for k,v in Q.items():
    e=[q for q in v if 4<=q['lead']<=8]; l=[q for q in v if q['lead']<=1]
    if not e or not l: continue
    e=max(e,key=lambda q:q['lead']); l=min(l,key=lambda q:q['lead'])
    R.append(dict(e=e['mid'],ea=e['ask'],l=l['mid'],la=l['ask'],y=e['y'],sport=e['sport'],market=e['market'],game=e['game'],date=e['date'],le=e['lead'],ll=l['lead']))
P('legs with a <=6c book quote at 4-8h AND at <=1h before tip:',len(R),'dates',min(r['date'] for r in R),max(r['date'] for r in R))
def cse(q,f):
    g={}
    for r in q: g.setdefault(r['game'],[]).append(f(r))
    gv=np.array([sum(v) for v in g.values()]); return math.sqrt(len(gv)*np.var(gv))/len(q)
for sp in ['ALL']+sorted(set(r['sport'] for r in R)):
    q=R if sp=='ALL' else [r for r in R if r['sport']==sp]
    if len(q)<150: continue
    be=np.mean([(r['e']-r['y'])**2 for r in q]); bl=np.mean([(r['l']-r['y'])**2 for r in q])
    d=np.array([r['l']-r['e'] for r in q]); res_=np.array([r['y']-r['e'] for r in q])
    X=np.c_[np.ones(len(q)),d]; bta=np.linalg.lstsq(X,res_,rcond=None)[0]
    P(f"  {sp:6s} n {len(q):5d} games {len(set(r['game'] for r in q)):4d} brier early {be:.4f} late {bl:.4f} | mean |drift| {np.mean(np.abs(d)):.3f} | slope of (y-early) on drift {bta[1]:+.2f} (1 = late mid fully right)")
P('Floor legs at entry (early mid >=0.80): what the early entry costs vs waiting')
for sp in ['ALL']+sorted(set(r['sport'] for r in R)):
    q=[r for r in R if r['e']>=0.80 and (sp=='ALL' or r['sport']==sp)]
    if len(q)<100: continue
    P(f"  {sp:6s} n {len(q):5d} hit {np.mean([r['y'] for r in q]):.3f} early mid {np.mean([r['e'] for r in q]):.3f} late mid {np.mean([r['l'] for r in q]):.3f} hit-early ask {np.mean([r['y']-r['ea'] for r in q]):+.4f} (se {cse(q,lambda r:r['y']-r['ea']):.4f}) hit-late ask {np.mean([r['y']-r['la'] for r in q]):+.4f}")
    for lab,f in (('drift<=-3c',lambda r:r['l']-r['e']<=-0.03),('flat',lambda r:abs(r['l']-r['e'])<0.03),('drift>=+3c',lambda r:r['l']-r['e']>=0.03)):
        qq=[r for r in q if f(r)]
        if len(qq)>=30: P(f"     {lab:11s} n {len(qq):5d} share {len(qq)/len(q):.2f} hit {np.mean([r['y'] for r in qq]):.3f} early {np.mean([r['e'] for r in qq]):.3f} late {np.mean([r['l'] for r in qq]):.3f}")
qs=[r for r in R if r['l']>=0.80]; qe=[r for r in R if r['e']>=0.80]
P(f"Pool size: legs >=0.80 at early mid {len(qe)}, at late mid {len(qs)}; both {len([r for r in R if r['e']>=0.8 and r['l']>=0.8])}")
open('research/web_scout/scout357_early_vs_late_mid.out.txt','w').write('\n'.join(out)+'\n')
