#!/usr/bin/env python3
"""Independent arithmetic, settlement and source-fingerprint checks; no network."""
import collections,hashlib,json,math,re
from pathlib import Path
R=Path(__file__).resolve().parents[3]; P=Path(__file__).parent
for fn in ['results.json','results_refreshed.json']:
 d=json.loads((P/fn).read_text()); rows=d['rows']; s=d['all']
 assert len(rows)==len({(x['date'],x['ticker'],x['side']) for x in rows})==s['n']
 assert all(0<x['p']<1 and 0<x['ask']<1 and x['hit'] in (0,1) for x in rows)
 assert sum(x['hit'] for x in rows)==s['wins']
 assert len({x['date'] for x in rows})==s['nights']
 assert len({re.match(r'^KXNHLPTS-(26NOV\d\d[A-Z]+)-',x['ticker']).group(1) for x in rows})==s['games']
 for k,val in [('mean_p',sum(x['p'] for x in rows)/len(rows)),('mean_ask',sum(x['ask'] for x in rows)/len(rows)),('hit_rate',sum(x['hit'] for x in rows)/len(rows)),('brier_delta',sum((x['p']-x['hit'])**2-(x['ask']-x['hit'])**2 for x in rows)/len(rows)),('logloss_delta',sum(math.log((x['ask'] if x['hit'] else 1-x['ask'])/(x['p'] if x['hit'] else 1-x['p'])) for x in rows)/len(rows))]:
  assert math.isclose(s[k],val,abs_tol=1e-12),(fn,k,s[k],val)
 assert all(hashlib.sha256((R/p).read_bytes()).hexdigest()==h for p,h in d['input_hashes'].items())
 assert sum(v['n'] for v in d['by_line'].values() if v)==len(rows)
 assert sum(v['n'] for v in d['by_method'].values() if v)==len(rows)
 print(fn,'verified',s['n'],'rows',s['games'],'games',s['nights'],'dates')
r=json.loads((P/'settlement_refresh.json').read_text())['records']
s=collections.Counter(v.get('body',{}).get('market',{}).get('result','ERROR') for v in r.values())
assert s=={'no':35,'yes':7,'scalar':6},s
assert all(v['body']['market']['ticker']==t and v['body']['market']['status']=='finalized' for t,v in r.items())
old=json.loads((P/'results.json').read_text());new=json.loads((P/'results_refreshed.json').read_text())
newby={(x['date'],x['ticker'],x['side']):x for x in new['rows']};oldkeys={(x['date'],x['ticker'],x['side']) for x in old['rows']}
assert all(newby[(x['date'],x['ticker'],x['side'])]['hit']==x['hit'] for x in old['rows'])
extra=[x for k,x in newby.items() if k not in oldkeys]
assert len(extra)==42 and all(x['hit']==int(r[x['ticker']]['body']['market']['result']=='no') for x in extra)
print('refresh verified',dict(s),'added',len(extra))
