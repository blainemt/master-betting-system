"""Settle pending paper Kalshi observations via unique captured exact contracts.

No ticker guessing, name aliases, Dabble cross-settlement, or scalar-to-binary
conversion. Only grading fields/list_grades change; frozen observations stay intact.
"""
import json
import sqlite3
import sys
from datetime import datetime,timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import daily_top50
from scripts.daily_settlements_20261105 import retry
OUT=ROOT/'data/iteration'


def main():
    c=sqlite3.connect('file:'+str(ROOT/'data/master.db')+'?mode=ro',uri=True,timeout=120);c.row_factory=sqlite3.Row
    pending=[dict(r,kind='pick') for r in c.execute("SELECT p.* FROM pick_log p JOIN events e USING(event_id) WHERE p.result IS NULL AND p.venue='Kalshi' AND e.completed AND e.start_utc<'2026-11-13T08:00:00+00:00'")]
    for snap in c.execute("SELECT * FROM list_snapshots WHERE version=1 AND list_date<='2026-11-12'"):
        grades=daily_top50.grades(c,snap['id'])
        for i,r in enumerate(json.loads(snap['rows_json'])):
            if i not in grades and r.get('venue')=='Kalshi':pending.append(dict(r,kind='list',snapshot_id=snap['id'],idx=i))
    keys={(r['event_id'],r.get('player'),r['market'],r.get('line')) for r in pending}
    sc=sqlite3.connect(f'file:{ROOT}/data/snapshots.db?mode=ro',uri=True,timeout=120);sc.row_factory=sqlite3.Row
    mapping={}
    event_ids=sorted({r['event_id'] for r in pending})
    for i in range(0,len(event_ids),400):
        batch=event_ids[i:i+400]
        marks=','.join('?' for _ in batch)
        query=f'SELECT event_id,player,market,line,ticker FROM kalshi_ladder_snapshot WHERE event_id IN ({marks}) AND fetched_at<start_utc'
        for row in sc.execute(query,batch):
            key=(row['event_id'],row['player'],row['market'],row['line'])
            if key in keys:mapping.setdefault(key,set()).add(row['ticker'])
    doc=dict(source='Unique exact event/player/market/line join to retained pregame Kalshi ladder; saved official settlement cache only, no network',markets={},changes=[],unresolved=[])
    for r in pending:
        tickers=mapping.get((r['event_id'],r.get('player'),r['market'],r.get('line')),set())
        ident=dict(kind=r['kind'],id=r.get('id'),snapshot_id=r.get('snapshot_id'),idx=r.get('idx'),event_id=r['event_id'],player=r.get('player'),market=r['market'],line=r.get('line'),selection=r['selection'])
        if len(tickers)!=1 or not r['market'].startswith('PROP:') or r['selection'] not in ('over','under'):
            doc['unresolved'].append(dict(ident,reason='No unique supported captured contract'));continue
        ticker=next(iter(tickers));saved=sc.execute('SELECT body FROM kalshi_alt_cache WHERE key=?',('settlement:'+ticker,)).fetchone()
        m=json.loads(saved[0]) if saved else {}
        if m.get('ticker')!=ticker or m.get('status') not in ('finalized','settled'):
            doc['unresolved'].append(dict(ident,ticker=ticker,reason='No exact finalized settlement in the saved cache; network intentionally not queried'))
            continue
        doc['markets'][ticker]=m
        if m.get('ticker')!=ticker or m.get('status') not in ('finalized','settled') or m.get('result') not in ('yes','no'):
            doc['unresolved'].append(dict(ident,ticker=ticker,reason='No finalized binary settlement',venue_result=m.get('result')));continue
        result='win' if (m['result']=='yes')==(r['selection']=='over') else 'loss'
        doc['changes'].append(dict(ident,ticker=ticker,result=result))
    def write():
        with sqlite3.connect(ROOT/'data/master.db',timeout=120) as target:
            for r in doc['changes']:
                stamp=datetime.now(timezone.utc).isoformat()
                if r['kind']=='pick':target.execute('UPDATE pick_log SET result=?,graded_at=? WHERE id=? AND result IS NULL',(r['result'],stamp,r['id']))
                else:target.execute('INSERT OR IGNORE INTO list_grades VALUES(?,?,?,?)',(r['snapshot_id'],r['idx'],r['result'],stamp))
    retry(write)
    (OUT/'pending_kalshi_2026-11-13.json').write_text(json.dumps(doc,indent=2)+'\n')
    print('pending exact-contract changes',len(doc['changes']),doc['changes'],'unresolved',len(doc['unresolved']),flush=True)


if __name__=='__main__':main()
