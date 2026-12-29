#!/usr/bin/env python3
"""Independent source-join and arithmetic checks for the selected sample."""
import collections, hashlib, json, math
from decimal import Decimal, ROUND_CEILING
from pathlib import Path
p=Path('research/model_continuous/round_225'); out=json.loads((p/'results.json').read_text()); rows=[json.loads(s) for s in (p/'paired.jsonl').read_text().splitlines()]
manifest=json.loads(Path('research/model_continuous/round_194/results.json').read_text())['sources']
def sha(q): return hashlib.sha256(Path(q).read_bytes()).hexdigest()
for q,h in out['source_hashes'].items():assert sha(q)==h,q
for q,h in manifest['legs_file_sha256'].items():assert sha(q)==h,q
for q,key in [('research/strategy_lab/cache/kalshi_markets.json','cache_sha256'),('research/model_continuous/round_18/settlement_refresh.json','refresh_sha256'),('research/model_continuous/round_194/public_markets.json','public_sha256')]:assert sha(q)==manifest[key],q
ledger=[json.loads(s) for s in Path('data/real_kalshi_combos.jsonl').read_text().splitlines() if s.strip()]
settle=collections.defaultdict(list)
for r in ledger:
 if r.get('event')=='settlement':settle[r.get('ticker')].append(r)
cache=json.loads(Path('research/strategy_lab/cache/kalshi_markets.json').read_text());ref=json.loads(Path('research/model_continuous/round_18/settlement_refresh.json').read_text())['records'];pub=json.loads(Path('research/model_continuous/round_194/public_markets.json').read_text()); files={}
for r in rows:
 assert '-26NOV29' not in r['ticker']
 assert any(isinstance(s.get('won'),bool) and s.get('result') in ('yes','no') for s in settle[r['ticket']])
 if r['legs_file'] not in files: files[r['legs_file']]=json.loads(Path(r['legs_file']).read_text())
 f=files[r['legs_file']]; leg=(f if isinstance(f,list) else f['legs'])[r['leg_index']]
 assert float(leg[r['p_field']])==r['p']
 a=float(leg[r['ask_field']]);a=a/100 if r['ask_field']=='yes_ask' and a>1 else a
 assert a==r['ask']
 t=r['ticker']; source=r['settlement_source']; item=(ref[t]['body']['market'] if 'settlement_refresh' in source else pub[t] if 'public_markets' in source else cache[t]);assert item['status']=='finalized' and item['result']==r['market_result']
 assert r['hit']==int(r['side']==item['result'])
 fee=(Decimal(str(a))+Decimal('.07')*Decimal(str(a))*(1-Decimal(str(a)))).quantize(Decimal('.0001'),rounding=ROUND_CEILING)-Decimal(str(a))
 assert Decimal(str(r['assumed_fee']))==fee
assert len({(r['ticket'],r['ticker'],r['side']) for r in rows})==len(rows)==out['overall']['n']
assert len({(r['ticker'],r['side']) for r in rows})==out['settled_ticket_join']['unique_ticker_sides']
assert sum(r['hit'] for r in rows)==out['overall']['hits']
assert abs(sum((r['p']-r['hit'])**2-(r['ask']-r['hit'])**2 for r in rows)/len(rows)-out['overall']['brier_diff'])<1e-12
assert sum(1 for r in rows if Decimal(str(r['p'])) < Decimal(str(r['ask']))+Decimal(str(r['assumed_fee'])))==out['overall']['p_lt_ask_fee']
for name,lo,hi in [('<50%',0,.5),('50–<60%',.5,.6),('60–<70%',.6,.7),('70–<80%',.7,.8),('80–<90%',.8,.9),('90–<95%',.9,.95),('95–100%',.95,1.01),('70–<90%',.7,.9)]:
 s=[r for r in rows if lo<=r['p']<hi];b=out['bucket'][name];assert len(s)==b['n'];assert not s or sum(r['hit'] for r in s)==b['hits']
assert out['nov30']['n']==58 and out['nov30']['p_lt_ask_fee']==27
result={'verified_paired':len(rows),'verified_ticket_files':len(files),'fingerprinted_source_files':len(manifest['legs_file_sha256']),'nov30_crosscheck_ask_plus_fee_fails':27,'nov30_crosscheck_legs':58,'ok':True}
(p/'verification.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
