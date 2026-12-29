#!/usr/bin/env python3
"""Inspect R247 custody, then fetch only its exact public market settlements."""
import base64, datetime as dt, gzip, hashlib, json, subprocess, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal as D
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / 'round_247'
OUT = HERE / 'settlements.json.gz'
if OUT.exists():
    raise SystemExit('Refusing to overwrite settlement receipt')

def sha(b): return hashlib.sha256(b).hexdigest()
def ts(s): return dt.datetime.fromisoformat(s.replace('Z', '+00:00'))
def commit_time(c):
    return ts(subprocess.check_output(['git', 'show', '-s', '--format=%aI', c], text=True).strip())
def exact_commit(c, name):
    return subprocess.check_output(['git', 'show', f'{c}:research/codex_buckwild_2026-11-17/round_247/{name}'])

reg = commit_time('7fe6564f5'); freeze = commit_time('e80af8240')
for c, name in [('7fe6564f5', 'PREREG.md'), ('e80af8240', 'freeze_summary.json'), ('e80af8240', 'freeze_receipt.json.gz')]:
    assert (SRC/name).read_bytes() == exact_commit(c, name), (c, name)
summary = json.loads((SRC/'freeze_summary.json').read_text())
with gzip.open(SRC/'freeze_receipt.json.gz', 'rt') as f: frozen = json.load(f)
assert frozen['summary'] == summary and summary['series'] == 'KXNHLTOTAL'
assert not summary['errors'] and not summary['schedule_rejections']
assert len(summary['games']) == 14 and summary['inventory_pages'] == 1
rows = [r for r in summary['games'] if r['reason'] == 'book_observed_rules_and_forecast_unverified']
excluded = [r for r in summary['games'] if r not in rows]
assert len(rows) == 12 and len(excluded) == 2
assert all(r['reason'] == 'missing_or_ambiguous_event_or_late_inventory' for r in excluded)
assert len({r['ticker'] for r in rows}) == len({r['game_id'] for r in rows}) == 12
books = {}
inventory = {}
for receipt in frozen['reads']:
    body = base64.b64decode(receipt['body_b64']); assert sha(body) == receipt['sha256']
    assert receipt['http_status'] == 200
    if '/orderbook?' in receipt['url']:
        books[receipt['url'].split('/markets/')[1].split('/orderbook')[0]] = (receipt, json.loads(body))
    elif '/events?' in receipt['url']:
        for event in json.loads(body).get('events', []):
            for market in event.get('markets', []): inventory[market['ticker']] = market
assert len(books) == 12
for row in rows:
    assert row['ticker'].startswith('KXNHLTOTAL-26NOV25')
    rec, raw = books[row['ticker']]; book = raw['orderbook_fp']
    assert rec['sha256'] == row['book_sha256'] and rec['end'] == row['book_received_utc']
    assert reg <= ts(rec['start']) <= ts(rec['end']) < ts(row['start']) and freeze < ts(row['start'])
    yes = max((D(p), D(n)) for p,n in book['yes_dollars']); no = max((D(p), D(n)) for p,n in book['no_dollars'])
    assert yes[0]+no[0] < 1 and min(yes[1],no[1]) >= 1
    assert D(1)-no[0] == D(row['over_ask']) and no[1] == D(row['over_depth'])
    assert D(1)-yes[0] == D(row['under_ask']) and yes[1] == D(row['under_depth'])
    old=inventory[row['ticker']]
    assert old['rules_primary'] == row['selected_rules_primary'] and D(str(old['floor_strike'])) == D(str(row['strike']))
meta={'prereg_commit_time':reg.isoformat(),'freeze_commit_time':freeze.isoformat(),
      'prereg_sha256':sha((SRC/'PREREG.md').read_bytes()),'summary_sha256':sha((SRC/'freeze_summary.json').read_bytes()),
      'receipt_sha256':sha((SRC/'freeze_receipt.json.gz').read_bytes()),'scheduled':14,'selected':12,'excluded':2}
(HERE/'custody.json').write_text(json.dumps(meta, indent=2)+'\n')

def get(row):
    ticker=row['ticker']; url='https://api.elections.kalshi.com/trade-api/v2/markets/'+urllib.parse.quote(ticker, safe='')
    start=dt.datetime.now(dt.timezone.utc).isoformat()
    try:
        with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'paper-research-r1001/1.0'}),timeout=15) as r:
            body=r.read(1000001); status=r.status
        if len(body)>1000000: raise ValueError('response too large')
        return {'ticker':ticker,'start':start,'end':dt.datetime.now(dt.timezone.utc).isoformat(),
                'status':status,'sha256':sha(body),'body_b64':base64.b64encode(body).decode()}
    except Exception as e:
        return {'ticker':ticker,'start':start,'end':dt.datetime.now(dt.timezone.utc).isoformat(),'error':f'{type(e).__name__}: {e}'}

with ThreadPoolExecutor(max_workers=3) as pool: replies=list(pool.map(get,rows))
with OUT.open('xb') as f:
    f.write(gzip.compress(json.dumps(replies,sort_keys=True,separators=(',',':')).encode(),mtime=0))
for r in replies:
    if 'error' in r: print(json.dumps({'ticker':r['ticker'],'error':r['error']})); continue
    market=json.loads(base64.b64decode(r['body_b64']))['market']
    print(json.dumps({'ticker':r['ticker'],'status':market.get('status'),'binary':market.get('result') in ('yes','no'),
                      'rules_primary':market.get('rules_primary'),'rules_secondary':market.get('rules_secondary'),
                      'settlement_ts':market.get('settlement_ts')}))
