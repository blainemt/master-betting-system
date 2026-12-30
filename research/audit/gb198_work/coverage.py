import json, collections, re
ROOT='/workspace/master-betting'
rows=[json.loads(l) for l in open(ROOT+'/data/real_kalshi_combos.jsonl') if l.strip()]
DAYS=('2026-12-27','2026-12-28','2026-12-29')
fills=[r for r in rows if r.get('event')=='combo_fill' and (r.get('ts_pt') or '')[:10] in DAYS]
by_ticker={}
for r in fills:
    if r.get('legs'): by_ticker.setdefault(r.get('ticker'), r['legs'])

def sport_of(l):
    s=l.get('sport')
    t=(l.get('ticker') or '')
    ser=t.split('-')[0]
    if not s:
        for k,v in (('KXNCAAMB','NCAAB'),('KXNCAAB','NCAAB'),('KXNCAAWB','NCAAB'),('KXNHL','NHL'),('KXNBA','NBA'),('KXNFL','NFL'),('KXNCAAF','NCAAF')):
            if ser.startswith(k): s=v;break
    s={'CBB':'NCAAB','CFB':'NCAAF'}.get(s,s)
    return s or '?'

def market_of(l):
    ser=(l.get('ticker') or '').split('-')[0]
    if 'PROT' in ser or l.get('player'):
        m=re.sub(r'^KX(NCAAMB|NCAAB|NHL|NBA|NFL|NCAAF)','',ser).replace('PROT','')
        return 'prop:'+m
    m=re.sub(r'^KX(NCAAMB|NCAAB|NHL|NBA|NFL|NCAAF)','',ser)
    return 'game:'+m

cov=collections.defaultdict(lambda: collections.Counter())
seen=set()
for r in fills:
    legs=r.get('legs') or by_ticker.get(r.get('ticker')) or []
    for l in legs:
        key=(l.get('ticker'), l.get('side'))
        sp=sport_of(l); mk=market_of(l)
        for scope in ('ticket_legs','distinct'):
            if scope=='distinct':
                if key in seen: continue
            c=cov[(sp,mk)]
            c[scope]+=1
            if l.get('model_p') is not None: c[scope+'_model']+=1
        seen.add(key)
tot=collections.defaultdict(collections.Counter)
print('sport market | distinct legs | distinct w/ model_p | ticket-legs | ticket-legs w/ model_p')
for (sp,mk),c in sorted(cov.items()):
    print(f"{sp:6} {mk:22} {c['distinct']:6} {c['distinct_model']:6} {100*c['distinct_model']/max(c['distinct'],1):6.1f}% | {c['ticket_legs']:6} {c['ticket_legs_model']:6} {100*c['ticket_legs_model']/max(c['ticket_legs'],1):6.1f}%")
    kind='prop' if mk.startswith('prop') else 'game'
    for k in c: tot[(sp,kind)][k]+=c[k]; tot[('ALL',kind)][k]+=c[k]; tot[(sp,'all')][k]+=c[k]
print()
for k,c in sorted(tot.items()):
    print(k, 'distinct', c['distinct'], 'model', c['distinct_model'], f"{100*c['distinct_model']/max(c['distinct'],1):.1f}%", '| ticket-legs', c['ticket_legs'], c['ticket_legs_model'], f"{100*c['ticket_legs_model']/max(c['ticket_legs'],1):.1f}%")
json.dump({f'{a}|{b}':dict(c) for (a,b),c in cov.items()}, open(ROOT+'/research/audit/gb198_work/coverage.json','w'), indent=1)
