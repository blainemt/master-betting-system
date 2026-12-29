#!/usr/bin/env python3
"""Verify saved input hashes, quote arithmetic and replay the fixed Monte Carlo; no outcomes."""
import base64, collections, datetime as dt, gzip, hashlib, json, math
from pathlib import Path
import numpy as np
P=Path(__file__).resolve().parent
sha=lambda b: hashlib.sha256(b).hexdigest()
parse=lambda s:dt.datetime.fromisoformat(s.replace('Z','+00:00'))
s=json.loads((P/'summary.json').read_text()); packed=(P/'receipt.json.gz').read_bytes(); assert sha(packed)==s['receipt_sha256']
r=json.loads(gzip.decompress(packed));assert r['result']=={k:v for k,v in s.items() if k!='receipt_sha256'} and not s['settlement_read'] and s['clock_valid']
assert sha(json.dumps(r['source_rows'],sort_keys=True,separators=(',',':')).encode())==s['source_sha256']
books={}
for q in r['reads']:
 assert 'error' not in q
 raw=base64.b64decode(q['body'],validate=True); assert sha(raw)==q['sha256']
 assert '/markets/' not in q['url'] or '/orderbooks' in q['url']
 for b in json.loads(raw).get('orderbooks',[]):books[b['ticker']]=(b,q)
assert sha((P.parent/'round_50/game_logs_2025-26.parquet').read_bytes())==s['historical_sha256']
games=collections.defaultdict(list)
for x in s['selections']:games[x['event_id']].append(x)
assert len({x['ticker'] for x in s['selections']})==len(s['selections'])
for gid,rows in games.items():
 seed=(140+int.from_bytes(hashlib.sha256(gid.encode()).digest()[:8],'big')) % 2**64
 rng=np.random.default_rng(seed);G=np.exp(.08*rng.standard_normal(100000)-.5*.08**2)
 for x in sorted(rows,key=lambda z:z['ticker']):
  b,q=books[x['ticker']];assert x['source'] in r['source_rows']
  def top(side):
   p,v=map(float,b['orderbook_fp'][side+'_dollars'][-1]);return 1-p,v
  ya,ys=top('no');na,ns=top('yes');assert abs(ya-x['yes_ask'])<1e-10 and abs(na-x['no_ask'])<1e-10 and ys==x['yes_size'] and ns==x['no_size'] and min(ys,ns)>=1
  assert parse(q['end_utc'])+dt.timedelta(minutes=95)<=parse(x['tip'])
  assert abs(x['mid']-(ya+1-na)/2)<1e-10
  h=x['historical'];assert h['games']>=10 and abs(h['rate']-h['points_sum']/h['minutes_sum'])<1e-12
  raw=x['source']['minutes']+4*rng.standard_normal(100000);M=np.clip(raw,0,48);V=rng.gamma(8,1/8,100000)
  hit=int(np.sum(rng.poisson(h['rate']*M*G*V)>=x['threshold']));p=(hit+.5)/100001
  assert hit==x['sim_hits'] and abs(p-x['p_sim'])<1e-15
  adjusted=np.clip(raw-8*(rng.random(100000)<.15),0,48)
  ahit=int(np.sum(rng.poisson(h['rate']*adjusted*G*V)>=x['threshold'])); ap=(ahit+.5)/100001
  assert ahit==x['adjusted_hits'] and abs(ap-x['p_adjusted'])<1e-15
  assert x['adjusted_screen']==[side for side,v,a in [('yes',ap,ya),('no',1-ap,na)] if v>a+.07*a*(1-a)]
  assert x['screen']==[side for side,v,a in [('yes',p,ya),('no',1-p,na)] if v>a+.07*a*(1-a)]
out={'result':'PASS','receipt_sha256':s['receipt_sha256'],'selected':len(s['selections']),'games':len(games),'checks':'raw response and historical file hashes, selected orderbooks and sizes, time gates, source membership, stored rate arithmetic and deterministic simulation replay','limits':'does not reconstruct historical aggregates, full candidate eligibility, event/team identity, official injuries, venue rules, quote persistence, fills or outcome settlement'}
(P/'verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out))
