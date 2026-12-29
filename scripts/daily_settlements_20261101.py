"""Import confirmed Oct31 receipts and capture public settlement; no order endpoints."""
import os,sys,json,sqlite3
from pathlib import Path
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT));os.environ['SCHEDULER']='0'
OUT=ROOT/'data/iteration';ledger=OUT/'confirmed_receipts_2026-11-01.jsonl'
def main():
 entries=[]
 for f in sorted((ROOT/'data/real_bets').glob('*receipt.json')):
  d=json.loads(f.read_text());r=d.get('receipt',{})
  if not r.get('placed_at') or not r.get('order_id'):continue
  if datetime.fromisoformat(r['placed_at'].replace('Z','+00:00')).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat()!='2026-10-31':continue
  legs=json.loads(Path(r['legs_file']).read_text());legs=legs.get('legs',[]) if isinstance(legs,dict) else legs
  entries.append(dict(r,id=r['order_id'],tag='real:kalshi',venue='Kalshi',source=str(f.relative_to(ROOT)),market_ticker=r['market'],legs=legs))
 ledger.write_text(''.join(json.dumps(e)+'\n' for e in entries))
 from recorder.http import Client
 c=sqlite3.connect(ROOT/'data/snapshots.db',timeout=120);client=Client(limit=180,backoff=c)
 doc=dict(source='Public exact-ticker GET, shared backoff; no orders',markets={},errors={})
 old=OUT/'venue_settlements_2026-10-31.json'
 if old.exists():doc['markets'].update(json.loads(old.read_text())['markets'])
 current=OUT/'venue_settlements_2026-11-01.json'
 if current.exists():doc['markets'].update(json.loads(current.read_text())['markets'])
 tickers=[e['market_ticker'] for e in entries]
 for e in entries:
  tickers.extend(l.get('ticker',l.get('kalshi_ticker')) for l in e['legs'])
 for t in dict.fromkeys(tickers):
  if not t or t in doc['markets']:continue
  try:doc['markets'][t]=client.json('https://api.elections.kalshi.com/trade-api/v2/markets/'+t)['market']
  except Exception as ex:doc['errors'][t]=str(ex)
  (OUT/'venue_settlements_2026-11-01.json').write_text(json.dumps(doc,indent=1)+'\n')
  if client.errors:break
 with c:
  c.executemany('INSERT OR REPLACE INTO kalshi_alt_cache VALUES(?,?,?)',[('settlement:'+t,json.dumps(m),datetime.now(timezone.utc).isoformat()) for t,m in doc['markets'].items() if m.get('status') in ('settled','finalized')])
 import app
 from models import real_kalshi
 from models.iterate import grade_pending
 real_kalshi.load(app,ledger);grade_pending(app)
 print('Imported receipts',[(e['id'],len(e['legs'])) for e in entries]);print('Errors',doc['errors'])
if __name__=='__main__':main()
