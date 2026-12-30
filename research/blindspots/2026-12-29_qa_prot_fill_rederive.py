
import json,collections,math
rows=[json.loads(l) for l in open('data/real_kalshi_combos.jsonl') if l.strip()]
lg=[r for r in rows if r.get('row_type')=='leg_grades']
print('leg_grades rows',len(lg))
ser=collections.Counter()
for r in lg:
    for l in r.get('legs') or []:
        ser[str(l.get('series'))]+=1
print([s for s in ser if 'PROT' in s.upper()][:10])
# dedupe legs
seen={}
for r in lg:
    for l in r.get('legs') or []:
        k=(l.get('market_ticker'),l.get('side'))
        res=l.get('result')
        if k not in seen: seen[k]=dict(l)
        else:
            if seen[k].get('side_ask') is None and l.get('side_ask') is not None: seen[k]['side_ask']=l['side_ask']
            if l.get('result') in ('yes','no'): seen[k]['result']=l['result']
print('results',collections.Counter(v.get('result') for v in seen.values()))
def isprot(l): return 'PROT' in (str(l.get('series'))+str(l.get('market_ticker'))).upper()
def game(l):
    t=str(l.get('market_ticker')); p=t.split('-'); return p[1] if len(p)>1 else t
def stats(sel,label):
    by=collections.defaultdict(lambda:[0,0,0.0])
    n=0;h=0;a=0
    for l in sel:
        g=game(l); x=1 if l['result']==l.get('side') else 0; s=float(l['side_ask'])
        by[g][0]+=1;by[g][1]+=x;by[g][2]+=s; n+=1;h+=x;a+=s
    if n==0: print(label,'n0');return
    d=(h-a)/n
    # cluster SE of mean of (x-ask)
    num=sum(((v[1]-v[2])-d*v[0])**2 for v in by.values())
    se=math.sqrt(num)/n if n else 0
    print(f"{label}: n={n} games={len(by)} hit={h/n:.3f} ask={a/n:.3f} diff={d*100:+.1f}pp z={d/se if se else 0:.2f}")
ok=[v for v in seen.values() if v.get('result') in ('yes','no') and v.get('side_ask') is not None]
py=[v for v in ok if isprot(v) and v.get('side')=='yes']
stats(py,'PROT YES all')
for lo,hi in [(0,.8),(.8,.85),(.85,.9),(.9,.95),(.95,1.01)]:
    stats([v for v in py if lo<=float(v['side_ask'])<hi],f'PROT YES [{lo},{hi})')
stats([v for v in ok if not isprot(v) and v.get('side')=='yes' and float(v['side_ask'])>=.85],'nonPROT YES>=.85')
stats([v for v in ok if not isprot(v) and v.get('side')=='no' and float(v['side_ask'])>=.85],'nonPROT NO>=.85')
# Dec 28 only: legs from leg_grades rows with D28 tags
_d={}
for r in lg:
    if 'D28' in str(r.get('tag')): _d[r.get('order_id') or r.get('tag')]=r
d28=list(_d.values())
print('D28 leg_grade tickets',len(d28), 'stake',round(sum(float(r.get('stake') or 0) for r in d28),2),'pnl',round(sum(float(r.get('pnl') or 0) for r in d28 if r.get('pnl') is not None),2))
print(collections.Counter(r.get('ticket_result') for r in d28))
slots=[l for r in d28 for l in (r.get('legs') or [])]
print('D28 slots',len(slots),'prot yes',sum(1 for l in slots if isprot(l) and l.get('side')=='yes'),
 'prot yes <.95',sum(1 for l in slots if isprot(l) and l.get('side')=='yes' and l.get('side_ask') is not None and float(l['side_ask'])<.95),
 'model_p null',sum(1 for l in slots if l.get('model_p') is None),
 'model_p<ask',sum(1 for l in slots if l.get('model_p') is not None and l.get('side_ask') is not None and float(l['model_p'])<float(l['side_ask'])))
print('builder_model_floor null',sum(1 for r in d28 if r.get('builder_model_floor') is None), [r.get('builder_model_floor') for r in d28][:5])
# D28 ladder: leg-level actual results for slots
dd={}
for l in slots:
    k=(l.get('market_ticker'),l.get('side')); dd[k]=seen.get(k,l)
u=[v for v in dd.values() if v.get('result') in ('yes','no') and v.get('side_ask') is not None]
stats([v for v in u if isprot(v) and v.get('side')=='yes'],'D28 unique PROT YES')
stats([v for v in u if not (isprot(v) and v.get('side')=='yes')],'D28 unique other')
fills=[r for r in rows if r.get('event')=='combo_fill' and str(r.get('slate_date'))=='2026-12-28']
print('D28 fills',len(fills),'cost',round(sum(float(r.get('cost_dollars') or 0)+float(r.get('fee') or 0) for r in fills),2))
print(collections.Counter((r.get('prebet_audit_verdict'),r.get('preflight_status')) for r in fills))
print(collections.Counter(r.get('tag','')[:12] for r in fills))
st=[r for r in rows if r.get('event')=='settlement' and str(r.get('slate_date'))=='2026-12-28']
print('D28 settlements',len(st),'pnl',round(sum(float(r.get('pnl') or 0) for r in st),2),'won',sum(1 for r in st if r.get('won')))
print('fill_to_fair',sorted(round(float(r['fill_to_fair']),3) for r in st if r.get('fill_to_fair') is not None))

# per-day PROT YES <.95 over recent slates
for day in ['D26','D27','D28']:
    _t={}
    for r in lg:
        if day in str(r.get('tag')): _t[r.get('order_id') or r.get('tag')]=r
    ks=set((l.get('market_ticker'),l.get('side')) for r in _t.values() for l in r.get('legs') or [])
    u=[seen[k] for k in ks if seen[k].get('result') in ('yes','no') and seen[k].get('side_ask') is not None]
    stats([v for v in u if isprot(v) and v.get('side')=='yes' and float(v['side_ask'])<.95],day+' PROT YES <.95')
    stats([v for v in u if isprot(v) and v.get('side')=='yes' and float(v['side_ask'])>=.95],day+' PROT YES >=.95')
    stats([v for v in u if not isprot(v) and float(v['side_ask'])>=.85],day+' nonPROT >=.85')
