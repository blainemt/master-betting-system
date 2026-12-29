import json,re,collections,statistics as st
d=json.load(open('graded_legs_prelim.json'))
STEP={'KXNBAPTS':5,'KXNBAREB':2,'KXNBAAST':2,'KXNBA3PT':1,'KXNHLPTS':1,'KXNHLGOAL':1}
rows=[]
for l in d['legs']:
    if l['ask'] is None or l['outcome'] not in('hit','miss') or l['series'] not in STEP or l['side']!='no': continue
    try: a=float(l['val'])
    except: continue
    t=float(re.search(r'-(\d+)$',l['ticker']).group(1))
    rows.append(dict(l,thr=t,act=a,step=STEP[l['series']]))
def est_next(a,k=0.4): return min(0.99,1-k*(1-a))
def summarize(rs,name):
    if not rs: return
    h0=sum(r['outcome']=='hit' for r in rs)/len(rs)
    h1=sum(r['act']<r['thr']+r['step'] for r in rs)/len(rs)
    a0=st.mean(r['ask'] for r in rs); a1=st.mean(est_next(r['ask']) for r in rs)
    # per-leg EV (per $ staked, ignoring fee): hit/ask -1
    print(f"{name:22s} n={len(rs):4d} hit0={h0:.3f} ask0={a0:.3f} edge0={h0-a0:+.3f} | shifted hit1={h1:.3f} estask1={a1:.3f} edge1={h1-a1:+.3f} | misses left {(1-h1)/(1-h0):.2f}x")
    return h0,h1,a0,a1
print('NO legs, deduped distinct (ticker) ; ask band 0.80-0.97')
seen=set();R=[]
for r in rows:
    if r['ticker'] in seen: continue
    seen.add(r['ticker']);R.append(r)
print(len(R))
summarize(R,'ALL NO props')
for s in STEP: summarize([r for r in R if r['series']==s],s)
for lo,hi in [(0.7,0.8),(0.8,0.85),(0.85,0.9),(0.9,0.95),(0.95,1.01)]:
    summarize([r for r in R if lo<=r['ask']<hi],f'ask {lo}-{hi}')
# exact line vs further
print('misses by distance above thr (units of step):')
c=collections.Counter()
for r in R:
    if r['outcome']=='miss': c[(r['series'],int((r['act']-r['thr'])//r['step']))]+=1
print(sorted(c.items()))
json.dump(R,open('no_props_distinct.json','w'))
