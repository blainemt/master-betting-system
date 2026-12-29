"""Read public exact-ticker settlements and import confirmed receipts, never orders.

Source receipts are read-only. Derived evidence and an idempotent import ledger
live in data/iteration. All requests use recorder.http's shared spacing/backoff.
"""
import json
import os
import sqlite3
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ['SCHEDULER'] = '0'
OUT = ROOT / 'data/iteration'
LEDGER = OUT / 'confirmed_receipts_2026-11-03.jsonl'
EVIDENCE = OUT / 'venue_settlements_2026-11-03.json'


def retry(fn):
    for attempt in range(8):
        try:
            return fn()
        except sqlite3.OperationalError as ex:
            if 'locked' not in str(ex).lower() or attempt == 7:
                raise
            time.sleep(min(10, 1 + attempt))


def receipts():
    entries = {}
    for path in sorted((ROOT / 'data/real_bets').glob('*receipt.json')):
        raw = json.loads(path.read_text())
        r = dict(raw.get('receipt', raw))
        stamp = r.get('placed_at', r.get('filled_utc'))
        if not stamp:
            continue
        day = datetime.fromisoformat(stamp.replace('Z', '+00:00')).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat()
        if day > '2026-11-02':
            continue
        # These two retained fill receipts have no order_id; use their recorded
        # market as identity and the adjacent retained legs export, not an RFQ.
        legs_path = Path(r.get('legs_file', str(path).replace('_receipt.json', '_legs.json')))
        if not legs_path.is_absolute():
            legs_path = ROOT / legs_path
        if not legs_path.exists() or not (r.get('order_id') or r.get('filled_utc')):
            continue
        legs = json.loads(legs_path.read_text())
        legs = legs.get('legs', []) if isinstance(legs, dict) else legs
        if not legs:
            continue
        ident = r.get('order_id', r['market'])
        r.update(id=ident, tag='real:kalshi', venue='Kalshi', source=str(path.relative_to(ROOT)),
                 placed_at=stamp, market_ticker=r['market'], legs=legs,
                 max_payout=r.get('max_payout', r.get('contracts')))
        entries[ident] = r
        if r.get('filled_utc'):
            log = ROOT / 'data/live_snipe/combos_2026-11-02_k3.jsonl'
            accepted = [json.loads(line) for line in log.read_text().splitlines()]
            accepted = [x for x in accepted if x.get('stage') == 'accept_sent'
                        and x.get('market', '').startswith(r['market'] + '-')
                        and x.get('resp', [None])[0] == 204
                        and abs(x.get('ts', 0) - datetime.fromisoformat(stamp.replace('Z', '+00:00')).timestamp()) < 60]
            if len(accepted) == 1:
                resolved = dict(r, id=ident + ':exact-ticker', supersedes_receipt=ident,
                                market_ticker=accepted[0]['market'],
                                ticker_evidence=str(log.relative_to(ROOT)),
                                execution_tag=accepted[0]['tag'])
                entries[resolved['id']] = resolved
    return list(entries.values())


def import_receipts(entries):
    import app
    from models import real_kalshi
    LEDGER.write_text(''.join(json.dumps(e) + '\n' for e in entries))
    retry(lambda: real_kalshi.load(app, LEDGER))
    with app.db() as c:
        tickets = [dict(t) for t in c.execute("SELECT * FROM ticket_log WHERE mode='real:kalshi_combo'")]
    imported = {json.loads(t['rules_json']).get('id') for t in tickets}
    absent = [dict(id=e['id'], source=e['source'], n=len(e['legs'])) for e in entries if e['id'] not in imported]
    print('confirmed receipts', len(entries), 'unimported', absent, flush=True)
    return tickets, absent


def main():
    entries = receipts()
    tickets, absent = import_receipts(entries)
    doc = dict(source='Public exact-ticker GET via recorder.http.Client; shared spacing/backoff; no orders',
               at=datetime.now(timezone.utc).isoformat(), markets={}, errors={}, unimported=absent,
               leg_grade_changes=[])
    if EVIDENCE.exists():
        doc.update(json.loads(EVIDENCE.read_text()))
    from recorder.http import Client
    c = sqlite3.connect(ROOT / 'data/snapshots.db', timeout=120)
    c.execute('PRAGMA busy_timeout=120000')
    client = Client(limit=850, backoff=c)
    tickers = []
    for ticket in tickets:
        tickers.append(json.loads(ticket['rules_json'])['market_ticker'])
    with sqlite3.connect('file:' + str(ROOT / 'data/master.db') + '?mode=ro', uri=True, timeout=120) as master:
        for flags, in master.execute("SELECT flags FROM pick_log WHERE venue='Kalshi' AND ticket_key LIKE '%real:%'"):
            tickers.extend(f.split('=', 1)[1] for f in json.loads(flags or '[]') if f.startswith('kalshi_ticker='))
    for entry in entries:
        tickers.extend(l.get('ticker', l.get('kalshi_ticker')) for l in entry['legs'])
    for i, ticker in enumerate(dict.fromkeys(tickers)):
        if not ticker:
            continue
        saved = c.execute('SELECT body FROM kalshi_alt_cache WHERE key=?', ('settlement:' + ticker,)).fetchone()
        market = json.loads(saved[0]) if saved else doc['markets'].get(ticker, {})
        if market.get('ticker') != ticker or market.get('status') not in ('settled', 'finalized'):
            try:
                market = client.json('https://api.elections.kalshi.com/trade-api/v2/markets/' + ticker)['market']
                if market.get('ticker') != ticker:
                    raise ValueError('response ticker mismatch')
                doc['errors'].pop(ticker, None)
            except Exception as ex:
                doc['errors'][ticker] = str(ex)
                EVIDENCE.write_text(json.dumps(doc, indent=1) + '\n')
                if client.errors or 'backoff' in str(ex):
                    break
                continue
        doc['markets'][ticker] = market
        if market.get('status') in ('settled', 'finalized'):
            def save():
                with c:
                    c.execute('INSERT OR REPLACE INTO kalshi_alt_cache VALUES(?,?,?)',
                              ('settlement:' + ticker, json.dumps(market), datetime.now(timezone.utc).isoformat()))
            retry(save)
        EVIDENCE.write_text(json.dumps(doc, indent=1) + '\n')
        if i % 40 == 0:
            print('settlement progress', i, 'HTTP', client.requests, 'errors', len(doc['errors']), flush=True)
    # Only real Kalshi legs with an exact finalized binary contract are updated.
    # Scalar/DNP outcomes retain explicit uncertainty; actual box stats are kept.
    import app
    from models import real_kalshi
    from models.iterate import grade_pending
    retry(lambda: grade_pending(app))
    def grade_exact():
        changes = []
        with app.db() as master:
            sides = {}
            real_ids = set()
            for ticket in master.execute("SELECT legs_ids_json,rules_json FROM ticket_log WHERE mode='real:kalshi_combo'"):
                ids = json.loads(ticket['legs_ids_json'] or '[]')
                real_ids.update(ids)
                entry = json.loads(ticket['rules_json'])
                source_legs = entry.get('legs')
                if not source_legs and entry.get('legs_file'):
                    source_legs = json.loads((ROOT / entry['legs_file']).read_text())
                if isinstance(source_legs, dict):
                    source_legs = source_legs.get('legs', [])
                for ident, source_leg in zip(ids, source_legs or []):
                    sides[ident] = source_leg.get('side', 'yes') == 'yes'
            for row in master.execute("SELECT id,flags,result FROM pick_log WHERE venue='Kalshi'").fetchall():
                if row['id'] not in real_ids:
                    continue
                ticker = next((f.split('=', 1)[1] for f in json.loads(row['flags'] or '[]') if f.startswith('kalshi_ticker=')), None)
                market = doc['markets'].get(ticker, {})
                if market.get('ticker') != ticker or market.get('status') not in ('settled', 'finalized') or market.get('result') not in ('yes', 'no'):
                    continue
                # Recover side from this receipt, including opposing positions
                # in the same ticker across separate tickets.
                leg = master.execute('SELECT selection FROM pick_log WHERE id=?', (row['id'],)).fetchone()
                yes_side = sides.get(row['id'], leg['selection'] not in ('under',))
                result = 'win' if (market['result'] == 'yes') == yes_side else 'loss'
                if row['result'] != result:
                    changes.append(dict(id=row['id'], ticker=ticker, previous=row['result'], result=result))
                    master.execute('UPDATE pick_log SET result=?,graded_at=? WHERE id=?',
                                   (result, datetime.now(timezone.utc).isoformat(), row['id']))
        return changes
    doc['leg_grade_changes'] += retry(grade_exact)
    retry(lambda: real_kalshi.report(app))
    EVIDENCE.write_text(json.dumps(doc, indent=1) + '\n')
    print('official markets', len(doc['markets']), 'errors', doc['errors'], 'leg updates', len(doc['leg_grade_changes']), flush=True)


if __name__ == '__main__':
    main()
