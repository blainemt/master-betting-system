"""Build deduped graded-leg dataset (all Kalshi combo tickets) from data/real_kalshi_combos.jsonl leg_grades rows,
plus Dec 10 tickets (reconstructed legs; unfinalized legs resolved by public Kalshi GET). Read-only on DBs."""
import json,re,collections,urllib.request,time,sys
ROOT='/workspace/master-betting/'
rows=[json.loads(l) for l in open(ROOT+'data/real_kalshi_combos.jsonl')]
def parse(t):
    m=re.match(r'^(KX[A-Z0-9]+)-(\w+?)-(.+)-(-?[\d.]+)$',t)
    return m.group(1) if m else None, (float(m.group(4)) if m else None)
legs={}   # (ticker,side)-> dict
tickets=[] # per-ticket leg lists
# 1. leg_grades rows (latest version per corrects_ref_id)
lg={}
for r in rows:
    if r.get('row_type')=='leg_grades':
        key=r['corrects_ref_id'] if r.get('corrects_ref_id') else r['ref_id']
        n_fin=r['n_hit']+r['n_miss']+r['n_void']
        if key not in lg or n_fin>=lg[key]['n_hit']+lg[key]['n_miss']+lg[key]['n_void']: lg[key]=r
for key,r in lg.items():
    tl=[]
    for l in r['legs']:
        d=dict(ticker=l['market_ticker'],side=l['side'],ask=l['side_ask'],model_p=l['model_p'],outcome=l['outcome'],val=l['expiration_value'],series=l['series'],sport=l['sport'],status=l['market_status'])
        tl.append(d)
        k=(d['ticker'],d['side'])
        if k not in legs or (legs[k]['outcome'] not in('hit','miss') and d['outcome'] in('hit','miss')): legs[k]=dict(d,tickets=[])
        legs[k]['tickets'].append(r['tag'] or key)
    tickets.append(dict(ref=key,tag=r['tag'],legs=tl,result=r['ticket_result'],src='leg_grades'))
# 2. Dec10 tickets from placement rows
dec10={}
for r in rows:
    if r.get('tag') in('DEC10B','GB50','GB100','GB250','GB500','GB1000') and 'legs' in r and r.get('slate_date')=='2026-12-10':
        dec10[r['tag']]=r
json.dump({k:v['legs'] for k,v in dec10.items()},open('dec10_ticket_legs.json','w'))
print({k:len(v['legs']) for k,v in dec10.items()})
json.dump(dict(legs=list(legs.values()),tickets=tickets),open('graded_legs_prelim.json','w'))
print(len(legs),len(tickets))
