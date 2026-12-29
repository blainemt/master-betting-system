import sys,json,sqlite3
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from recorder.http import Client
out=Path('data/iteration/venue_settlements_2026-10-31.json')
doc={'source':'Kalshi public GET /markets/{exact captured ticker}; no orders/authenticated requests','markets':{},'errors':{}}
if out.exists():doc=json.loads(out.read_text())
c=sqlite3.connect('data/snapshots.db',timeout=60)
client=Client(limit=160,backoff=c)
entries=[r for r in map(json.loads,open('data/real_kalshi_combos.jsonl')) if '20261030' in r.get('id','') or '20261029' in r.get('id','')]
tickers=[]
for r in entries:
 tickers.append(r['market_ticker'])
 if '20261030' in r['id']:
  legs=json.load(open(r['legs_file']));legs=legs.get('legs',[]) if isinstance(legs,dict) else legs
  tickers.extend(l.get('ticker',l.get('kalshi_ticker')) for l in legs)
for t in dict.fromkeys(tickers):
 if not t or t in doc['markets']:continue
 try:doc['markets'][t]=client.json('https://api.elections.kalshi.com/trade-api/v2/markets/'+t)['market']
 except Exception as e:doc['errors'][t]=str(e)
 out.write_text(json.dumps(doc,indent=1)+'\n')
 print(t,doc['markets'].get(t,{}).get('result'),doc['errors'].get(t),flush=True)
 if client.errors:break
# Add only authoritative final responses to the recorder's existing settlement cache.
from datetime import datetime, timezone
with c:
 c.executemany('INSERT OR IGNORE INTO kalshi_alt_cache VALUES(?,?,?)',
  [('settlement:'+t,json.dumps(m),datetime.now(timezone.utc).isoformat())
   for t,m in doc['markets'].items() if m.get('status') in ('settled','finalized')])
