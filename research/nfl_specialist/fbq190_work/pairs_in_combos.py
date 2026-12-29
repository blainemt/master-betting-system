import json, collections, re
def pkey(t):
    p=t.split('-'); return (p[1], p[2]) if len(p)>=3 else None
out=[]
lines=open('data/real_kalshi_combos.jsonl').read().splitlines()
for i,line in enumerate(lines):
    try: d=json.loads(line)
    except: continue
    legs=d.get('legs') if isinstance(d.get('legs'),list) else []
    rec=collections.defaultdict(list); ryd=collections.defaultdict(list)
    for l in legs:
        if not isinstance(l,dict): continue
        t=l.get('market_ticker') or l.get('ticker') or ''
        s=t.split('-')[0]
        if s in ('KXNFLREC','KXNFLRECPROT'): rec[pkey(t)].append(l)
        elif s in ('KXNFLRECYDS','KXNFLRECYDSPROT'): ryd[pkey(t)].append(l)
    for k in set(rec)&set(ryd):
        for a in rec[k]:
            for b in ryd[k]:
                out.append(dict(row=i, tag=d.get('tag'), placed=d.get('placed_at') or d.get('ts_pt'), n_legs=d.get('n_legs') or len(legs),
                  combo=d.get('market_ticker') or d.get('ticker'), cost=d.get('cost'), allin=d.get('allin') or d.get('actual_allin_cost'), payout=d.get('payout') or d.get('max_payout'),
                  filled_mult=d.get('filled_allin_mult'), posted_mult=d.get('posted_mult'), pct_posted=d.get('pct_of_posted'), result=d.get('result') or d.get('ticket_result'), won=d.get('won'),
                  rec_t=a.get('market_ticker') or a.get('ticker'), rec_side=a.get('side'), rec_ask=a.get('side_ask', a.get('ask')), rec_res=a.get('result') or a.get('outcome'),
                  ryd_t=b.get('market_ticker') or b.get('ticker'), ryd_side=b.get('side'), ryd_ask=b.get('side_ask', b.get('ask')), ryd_res=b.get('result') or b.get('outcome'),
                  rec_title=a.get('title'), ryd_title=b.get('title')))
for o in out: print(json.dumps(o))
# n_legs distribution for these tickets
print('min n_legs', min(o['n_legs'] for o in out if o['n_legs']))
