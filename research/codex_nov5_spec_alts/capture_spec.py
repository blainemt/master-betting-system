"""Read-only Nov 5 speculative-alt evidence. Authenticated GETs only."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
import hashlib
import json
import subprocess
import sys
import urllib.request

sys.dont_write_bytecode = True
ROOT = Path('/workspace/master-betting')
BASE = ROOT / 'research/codex_nov5_spec_alts'
CAP = BASE / 'capture'

def save(path, value):
    with path.open('x') as f:
        json.dump(value, f, indent=2, allow_nan=False)
        f.write('\n')

def main():
    CAP.mkdir(exist_ok=False)
    save(BASE / 'initial_index.json', subprocess.check_output(
        ['git', 'diff', '--cached', '--name-status'], cwd=ROOT, text=True))
    paths = ['data/iteration/cal_blend_v1.json',
             'research/catchup_recovery_2026_11_03/game_model_artifacts_v2.json']
    paths += [f'data/predictions/{s}_2026-11-05.json' for s in ('nba', 'nhl', 'nfl')]
    paths += ['research/megaparlay/certified_buckets.json']
    inputs = {}; hashes = {}
    for rel in paths:
        p = ROOT / rel
        if p.exists():
            raw = p.read_bytes(); inputs[rel] = json.loads(raw)
            hashes[rel] = hashlib.sha256(raw).hexdigest()
    save(BASE / 'model_inputs.json', inputs)
    save(BASE / 'model_hashes.json', hashes)
    auth = {}
    exec(Path('/tmp/kq.py').read_text().split('import sys')[0], auth)
    receipts = []
    def get(path):
        assert path.startswith(('/trade-api/v2/markets?',
            '/trade-api/v2/multivariate_event_collections/KXMVECROSSCATEGORY-R'))
        stamp = datetime.now(timezone.utc).isoformat()
        status, payload = auth['req']('GET', path)
        receipts.append(dict(method='GET', path=path, status=status, captured_at=stamp))
        if status != 200: raise RuntimeError((path, status))
        return payload, stamp
    def public(job):
        name, url = job
        with urllib.request.urlopen(url, timeout=35) as f: payload = json.load(f)
        save(CAP / name, dict(captured_at=datetime.now(timezone.utc).isoformat(), url=url, payload=payload))
        return name
    jobs = []
    for sport, path in [('nba','basketball/nba'),('nhl','hockey/nhl'),('nfl','football/nfl')]:
        dates = ['20261105'] if sport != 'nfl' else ['20261105','20261108','20261109']
        for day in dates:
            jobs.append((f'espn_{sport}_{day}.json', f'https://site.api.espn.com/apis/site/v2/sports/{path}/scoreboard?dates={day}&limit=1000'))
        jobs.append((f'injuries_{sport}.json', f'https://site.api.espn.com/apis/site/v2/sports/{path}/injuries?limit=1000'))
    with ThreadPoolExecutor(max_workers=4) as pool:
        print('public captures', list(pool.map(public, jobs)), flush=True)
    collection, stamp = get('/trade-api/v2/multivariate_event_collections/KXMVECROSSCATEGORY-R')
    save(CAP / 'collection.json', dict(captured_at=stamp, payload=collection))
    col = collection.get('multivariate_contract', collection)
    assoc = {e['ticker']:e for e in col['associated_events']}
    events = sorted(e for e in assoc if
        e.startswith(('KXNBA','KXNHL','KXNFL')) and
        any(day in e for day in (['26NOV05'] if not e.startswith('KXNFL') else ['26NOV05','26NOV08','26NOV09'])))
    print('collection size_max', col.get('size_max'), 'events', len(events),
          'series', sorted({e.split('-')[0] for e in events}), flush=True)
    def pull(event):
        rows = []; cursor = ''
        while True:
            q = dict(event_ticker=event, limit=1000)
            if cursor: q['cursor'] = cursor
            payload, at = get('/trade-api/v2/markets?' + urlencode(q))
            for m in payload.get('markets', []):
                assert m['event_ticker'] == event
                rows.append(dict(m, _capture_utc=at, _combo_rules=assoc[event]))
            cursor = payload.get('cursor')
            if not cursor: break
        return rows
    with ThreadPoolExecutor(max_workers=4) as pool:
        markets = [m for rows in pool.map(pull, events) for m in rows]
    save(CAP / 'markets.json', markets)
    save(CAP / 'receipts.json', receipts)
    print('markets', len(markets), 'GETs', len(receipts), flush=True)
    for p in sorted(CAP.glob('espn_*.json')):
        d = json.loads(p.read_text())['payload']
        print(p.name, [(e['id'],e['shortName'],e['date'],e['status']['type']['state']) for e in d.get('events',[])], flush=True)

if __name__ == '__main__': main()
