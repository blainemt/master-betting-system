"""Pre-tip freeze (Nov 10 2026): NHL TOTAL over-k.5 probabilities, stale (Nov 4 snapshot)
vs point-in-time fresh history (models.history_freshness_nhl), plus latest captured Kalshi
KXNHLTOTAL two-sided mid. Pre-registered grading after finals: mean log loss and Brier over all
frozen strikes (and per-game-clustered), fresh vs stale vs market mid. Success = fresh beats
stale AND market on log loss; otherwise null recorded. One night is a tiny sample; any result
needs more nights before any promotion. Paper only."""
import json, sqlite3, zlib, hashlib, sys
from datetime import datetime, timezone
sys.path.insert(0, '.')
from models import gamelines_certified as gc, history_freshness_nhl as hn
NOW = datetime.now(timezone.utc)
DAY = '2026-11-10'
c = sqlite3.connect('file:data/snapshots.db?mode=ro', uri=True)
bid, = c.execute("select batch_id from kalshi_offer_capture where league='nhl' and series='KXNHLTOTAL' and phase='finished' order by fetched_at desc limit 1").fetchone()
sides = []
for (body,) in c.execute("select body from kalshi_offer_page where batch_id=? order by page_index", (bid,)):
    sides += [json.loads(l) for l in zlib.decompress(body).decode().splitlines()]
mk = {}
for s in sides:
    if s.get('event_mapping_status') != 'matched' or s['market_status'] != 'active': continue
    k = (s['event_id'], s['native_contract_id'])
    d = mk.setdefault(k, dict(event_id=s['event_id'], ticker=s['native_contract_id'], strike=s['native_terms']['floor_strike'],
                             start=s['game_start_at'], observed_at=s['observed_at']))
    d[s['side'] + '_ask'] = s['offer']['price']
fresh, rep = hn.fresh_nhl_history(NOW, DAY)
snap = [r for r in json.load(open('research/gamelines_rebuild_2026_11_04/history_snapshot.json'))['nhl'] if r['date'] < DAY]
ev = {str(e[0]): e for e in hn.master_events()}
rows = []
for (gid, t), m in sorted(mk.items()):
    if gid not in ev or datetime.fromisoformat(m['start']) <= NOW: continue
    _, start, h, a, *_ = ev[gid]
    tgt = dict(gid=gid, home=hn.canon(h), away=hn.canon(a), season=2026, neutral=False)
    line = float(m['strike'])
    mid = None
    if m.get('yes_ask') is not None and m.get('no_ask') is not None:
        mid = (m['yes_ask'] + 1 - m['no_ask']) / 2
    p = {arm: gc.forecast_game('nhl', DAY, tgt, hist, 'TOTAL', 'over', line)['prob'] for arm, hist in (('stale', snap), ('fresh', fresh))}
    rows.append(dict(m, home=tgt['home'], away=tgt['away'], line=line, market_mid=mid, p_stale=p['stale'], p_fresh=p['fresh']))
out = dict(frozen_at=NOW.isoformat(), day=DAY, kalshi_batch=bid, history_check=dict(stale_teams=rep['stale_teams'], appended=rep['appended']),
           n_contracts=len(rows), n_games=len({r['event_id'] for r in rows}), rows=rows)
blob = json.dumps(out, indent=1, sort_keys=True)
open('research/grok_work/nhl_prospective_2026-11-10/frozen.json', 'w').write(blob)
print(out['n_games'], out['n_contracts'], hashlib.sha256(blob.encode()).hexdigest())
