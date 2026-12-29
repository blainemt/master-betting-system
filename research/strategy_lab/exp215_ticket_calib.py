"""Exp 215 (Dec 8 2026, Strategy Lab, paper/read-only): ticket-level calibration of Dec 3+ placed multi-leg tickets.
Rule (written before running): for each Dec 3+ multi-leg placed ticket in data/real_kalshi_combos.jsonl with a
settlement row, p_ask = product of leg ask-on-bought-side (side_ask if present else ask). Under H0 (asks fair,
legs independent) wins ~ Poisson-binomial(p_ask). Report expected wins, realized wins, exact P(wins <= realized).
Also realized/expected stake-weighted payout. Descriptive; no pass rule, cannot produce a winner."""
import json, math
import glob
L=[json.loads(l) for l in open('../../data/real_kalshi_combos.jsonl')]
sett={}
for d in L:
    if d.get('event')=='settlement':
        sett[(d.get('ref_id') or '')[:5]+'_'+str(d.get('tag'))]=d
tix={}
# ticket universe = exp158 side-check list (same 53 tickets the scorer window uses), legs from receipt files
for t in json.load(open('exp215_side_check.json'))['tickets']:
    d=json.load(open('../../'+t['source'])); d.setdefault('tag',t['tag']); d['slate_date']=t['night']
    if len(d.get('legs',[]))>1: tix['dec%s_%s'%(t['night'][8:10],t['tag'])]=d
rows=[]
for oid,d in tix.items():
    p=1.0
    for x in d['legs']:
        a=x.get('side_ask', x.get('ask'))
        p*=float(a)
    s=sett.get(oid)
    rows.append(dict(tag=d["tag"],date=str(d.get("slate_date")),n=len(d['legs']),p_ask=p,
                     settled=s is not None, won=(s or {}).get('won'), stake=(s or {}).get('stake', d.get('stake_allin')),
                     pnl=(s or {}).get('pnl')))
S=[r for r in rows if r['settled']]
# exact poisson-binomial
dist=[1.0]
for r in S:
    q=r['p_ask']; nd=[0.0]*(len(dist)+1)
    for k,v in enumerate(dist): nd[k]+=v*(1-q); nd[k+1]+=v*q
    dist=nd
w=sum(1 for r in S if r['won'])
out=dict(n_tickets=len(rows), n_settled=len(S), n_pending=len(rows)-len(S), realized_wins=w,
         expected_wins_at_ask=round(sum(r['p_ask'] for r in S),4), P_wins_le_realized=round(sum(dist[:w+1]),4),
         max_p_ask=round(max(r['p_ask'] for r in S),4),
         expected_wins_excl_top=round(sum(sorted(r['p_ask'] for r in S)[:-1]),4),
         total_stake=round(sum(r['stake'] or 0 for r in S),2), total_pnl=round(sum(r['pnl'] or 0 for r in S),2),
         dec8=dict(n=sum(r['date']=='2026-12-08' for r in S), wins=sum(1 for r in S if r['date']=='2026-12-08' and r['won']),
                   exp=round(sum(r['p_ask'] for r in S if r['date']=='2026-12-08'),4),
                   pnl=round(sum(r['pnl'] or 0 for r in S if r['date']=='2026-12-08'),2)),
         pending=[r['tag'] for r in rows if not r['settled']])
print(json.dumps(out,indent=1))
json.dump(dict(summary=out,rows=rows),open('exp215_ticket_calib_results.json','w'),indent=1)
