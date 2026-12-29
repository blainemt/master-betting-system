"""Out-of-process UNCERTIFIED diagnostic lists (diagnostic_lists.py path) for a date, while :8787 is down.
master.db and snapshots.db are opened mode=ro only; nothing is frozen into list_snapshots; existing files are never overwritten.
Kalshi alt verification uses a plain public GET (no http_backoff/lock writes).
Usage: build_diag_lists_ro.py <date> <sport> [outdir]   (default outdir = data/lists/diagnostic)"""
import os, sys, json, sqlite3, pathlib, urllib.request, urllib.parse
os.environ['SCHEDULER'] = '0'
root = pathlib.Path(__file__).resolve().parents[3]
os.chdir(root); sys.path.insert(0, str(root))
import app
def ro():
    c = sqlite3.connect(f'file:{root}/data/master.db?mode=ro', uri=True, timeout=30, factory=app.AppConnection)
    c.row_factory = sqlite3.Row; c.execute('PRAGMA query_only=1'); return c
app.db = ro
import diagnostic_lists as dl, alt50
from recorder.kalshi_alt import BASE
date, sport = sys.argv[1], sys.argv[2]
outdir = pathlib.Path(sys.argv[3]) if len(sys.argv) > 3 else dl.OUT_DIR
def fetch(tickers):
    out = {}
    for i in range(0, len(tickers), 50):
        u = BASE + '/markets?' + urllib.parse.urlencode(dict(tickers=','.join(tickers[i:i+50]), limit=1000))
        with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'master-betting/0.1 read-only'}), timeout=20) as r:
            out.update((m['ticker'], m) for m in json.load(r)['markets'])
    return out
lists = {}
with ro() as c:
    lists[f'all100:{sport}'] = dl.build_all100(c, date, sport)
    lists[f'props50:{sport}'] = dl.build_props50(c, date, sport)
    lists['unders'] = dl.build_unders(c, date, sport=sport)
    try:
        lists[f'alt50:{sport}'] = dl.wrap(alt50.build(c, date, sport=sport, fetch=fetch, diagnostic=True), 'alt50', sport, date)
    except Exception as ex:
        print('alt50 diag failed', repr(ex))
outdir.mkdir(parents=True, exist_ok=True)
for key, data in lists.items():
    stem = f"{data['kind']}_{data.get('sport') or 'all'}_{data['date']}"
    jp, mp = outdir / f'{stem}.json', outdir / f'{stem}.md'
    if jp.exists() or mp.exists():
        stem += '.issues_rerun'; jp, mp = outdir / f'{stem}.json', outdir / f'{stem}.md'
        if jp.exists() or mp.exists(): print('skip (exists)', stem); continue
    jp.write_text(json.dumps(dl._json_ready(data), indent=2) + '\n'); mp.write_text(dl.to_md(data))
    print(key, 'rows=%d' % len(data['rows']), 'market_only=%d' % len(data.get('market_only') or []), '->', mp, '|', data.get('empty_reason'))
