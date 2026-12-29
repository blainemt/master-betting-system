"""Cross-check this morning's Dabble slips + best20 against the latest Dabble capture (read-only)."""
import json, sqlite3, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from models.harness import norm_name
ROOT = Path(__file__).resolve().parents[3]
c = sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro', uri=True, timeout=30); c.row_factory = sqlite3.Row
latest_ev = {r[0]: r[1] for r in c.execute("SELECT event_id,max(fetched_at) FROM quotes WHERE book='Dabble' AND fetched_at>'2026-10-30T12' GROUP BY event_id")}
rows = [dict(r) for r in c.execute("SELECT event_id,league,market,player,selection,line,price,fetched_at FROM quotes WHERE book='Dabble' AND fetched_at>'2026-10-30T12'")]
cur = {}
for r in rows:
    if r['fetched_at'] != latest_ev[r['event_id']] or not r['player']: continue
    cur.setdefault((norm_name(r['player']), r['market']), set()).add(r['line'])
def mkt(stat): return 'PROP:player_' + stat
def check(player, stat, line):
    lines = cur.get((norm_name(player), mkt(stat)))
    if not lines: return 'GONE', None
    if line in lines: return 'same', sorted(lines)
    return 'MOVED', sorted(lines)
out = {}
d = json.load(open(ROOT/'research/live_snipe/oct30/dabble_slips.json'))
for slip in ('slip1', 'slip2'):
    out[slip] = []
    for p in d[slip]['picks']:
        st, ls = check(p['player'], p['stat'], p['line'])
        out[slip].append(dict(rank=p['rank'], player=p['player'], pick=p['pick'], stat=p['stat'], line=p['line'], status=st, now=ls))
b = json.load(open(ROOT/'data/lists/best20_2026-10-30.json'))
out['best20'] = []
for i, r in enumerate(b['rows'], 1):
    stat = r['market'].split('player_', 1)[1]
    st, ls = check(r['player'], stat, r['line'])
    out['best20'].append(dict(rank=i, player=r['player'], pick=r['selection'], stat=stat, line=r['line'], status=st, now=ls))
out['latest_capture'] = max(latest_ev.values())
print(json.dumps(out, indent=1))
