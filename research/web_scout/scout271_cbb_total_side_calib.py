# scout271: forward check of #270 on our own model. CBB total legs in research/forward_tracker (Dec 2026), last snapshot <=3h before tip,
# settled yes/no. Over-side = YES on an 'over X' ticket; under-side = NO on it. Does cal_p overstate over-side hits and understate under-side?
# read-only, exploratory. Cluster se by game.
import json, numpy as np
from datetime import datetime
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
T=lambda s: datetime.fromisoformat(s.replace('Z','+00:00')).timestamp()
res={}
for l in open('research/forward_tracker/results.jsonl'):
    try: r=json.loads(l)
    except: continue
    if r.get('status') in ('finalized','settled') and r.get('result') in ('yes','no'): res[r['ticker']]=r['result']
last={}
for l in open('research/forward_tracker/log.jsonl'):
    if '"ncaab"' not in l or '"total"' not in l: continue
    try: r=json.loads(l)
    except: continue
    tk=r.get('ticker')
    if r.get('sport')!='ncaab' or r.get('market')!='total' or tk not in res or r.get('cal_p') is None: continue
    if not r.get('tip') or not r.get('logged_at'): continue
    lead=(T(r['tip'])-T(r['logged_at']))/3600
    if lead<=0 or lead>3: continue
    k=(tk,r.get('side'))
    if k not in last or lead<last[k][0]: last[k]=(lead,r)
rows=[]
for (tk,side),(lead,r) in last.items():
    if side not in ('yes','no'): continue
    over = (r.get('team')=='over')==(side=='yes')
    a,b=r.get('ask'),r.get('bid'); mid=(a+b)/2 if a is not None and b is not None and a>b else None
    rows.append(dict(y=1.0 if res[tk]==side else 0.0,cp=r['cal_p'],mp=r.get('model_p'),mid=mid,a=a,over=over,g=r.get('game_id') or r.get('event'),team=r.get('team'),day=r['tip'][:10]))
P('settled near-tip CBB total legs with cal_p:',len(rows),'days',min(x['day'] for x in rows),'to',max(x['day'] for x in rows),'team field values',sorted(set(str(x['team']) for x in rows)))
def rep(v,lbl):
    if len(v)<40: P(f'  {lbl:34s} n={len(v)} (too few)'); return
    d={}
    for x in v: d.setdefault(x['g'],[]).append(x['y']-x['cp'])
    m=np.mean([x['y']-x['cp'] for x in v]); se=np.sqrt(sum((sum(z)-m*len(z))**2 for z in d.values()))/len(v)
    vm=[x for x in v if x['mid'] is not None]
    P(f'  {lbl:34s} n={len(v):5d} games={len(d):4d} hit {100*np.mean([x["y"] for x in v]):5.1f} cal_p {100*np.mean([x["cp"] for x in v]):5.1f} hit-cal {100*m:+5.1f} (cl se {100*se:.1f}) | mid {100*np.mean([x["mid"] for x in vm]):5.1f} hit-mid {100*np.mean([x["y"]-x["mid"] for x in vm]):+5.1f} (n {len(vm)})')
for lo,hi in [(0.75,0.85),(0.85,0.95),(0.95,1.01),(0.75,1.01)]:
    P(f'== cal_p {lo:.2f}-{min(hi,1):.2f}')
    rep([x for x in rows if x['over'] and lo<=x['cp']<hi],'over side (YES on over X)')
    rep([x for x in rows if not x['over'] and lo<=x['cp']<hi],'under side (NO on over X)')
open('research/web_scout/scout271_cbb_total_side_calib.out.txt','w').write('\n'.join(out)+'\n')
P('== by tip date, cal_p 0.75-1.00 (over side hit-cal / under side hit-cal)')
for dday in sorted(set(x['day'] for x in rows)):
    o=[x['y']-x['cp'] for x in rows if x['day']==dday and x['over'] and x['cp']>=0.75]; u=[x['y']-x['cp'] for x in rows if x['day']==dday and not x['over'] and x['cp']>=0.75]
    P(f'  {dday}: over n={len(o):4d} {100*np.mean(o) if o else float("nan"):+5.1f} | under n={len(u):4d} {100*np.mean(u) if u else float("nan"):+5.1f}')
open('research/web_scout/scout271_cbb_total_side_calib.out.txt','w').write('\n'.join(out)+'\n')
