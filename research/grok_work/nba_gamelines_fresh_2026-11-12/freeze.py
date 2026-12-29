"""Pre-tip freeze (Nov 12 2026, 2nd-date replication of Nov 11): NBA TOTAL over-k.5 probabilities, stale (Nov 4 snapshot) vs
point-in-time fresh history (models.history_freshness.fresh_nba_history), plus latest captured Kalshi
KXNBATOTAL two-sided mid. Pre-registered (COACH_NOTES_engine NEXT TEST): after finals, game-clustered
mean log loss / Brier over all frozen strikes, fresh vs stale vs market mid. Success = fresh beats
stale AND market on LL; else null. Retro Nov 5/6/9 was a wash. Paper only. Usage: freeze.py [--dry]"""
import json, sqlite3, zlib, hashlib, sys
from datetime import datetime, timezone
sys.path.insert(0, '.')
from models import gamelines_certified as gc, history_freshness as hf
DRY = '--dry' in sys.argv
NOW = datetime.now(timezone.utc)
DAY = '2026-11-12'
OUT = 'research/grok_work/nba_gamelines_fresh_2026-11-12/' + ('dry.json' if DRY else 'frozen.json')
c = sqlite3.connect('file:data/snapshots.db?mode=ro', uri=True)
bid, = c.execute("select batch_id from kalshi_offer_capture where league='nba' and series='KXNBATOTAL' and phase='finished' order by fetched_at desc limit 1").fetchone()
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
fresh, rep = hf.fresh_nba_history(NOW, DAY)
snap = [r for r in json.load(open(hf.SNAPSHOT))['nba'] if r['date'] < DAY]
m = sqlite3.connect('file:data/master.db?mode=ro', uri=True)
ev = {str(e[0]): e for e in m.execute("select event_id,start_utc,home_abbr,away_abbr from events where league='nba' and start_utc>='2026-11-12'")}
rows, skipped = [], 0
for (gid, t), mm in sorted(mk.items()):
    if gid not in ev or datetime.fromisoformat(mm['start']) <= NOW: skipped += 1; continue
    _, start, h, a = ev[gid]
    tgt = dict(gid=gid, home=hf.canon(h), away=hf.canon(a), season=2026, neutral=False)
    line = float(mm['strike'])
    mid = (mm['yes_ask'] + 1 - mm['no_ask']) / 2 if mm.get('yes_ask') is not None and mm.get('no_ask') is not None else None
    p = {arm: gc.forecast_game('nba', DAY, tgt, hist, 'TOTAL', 'over', line)['prob'] for arm, hist in (('stale', snap), ('fresh', fresh))}
    rows.append(dict(mm, home=tgt['home'], away=tgt['away'], line=line, market_mid=mid, p_stale=p['stale'], p_fresh=p['fresh']))
out = dict(frozen_at=NOW.isoformat(), day=DAY, kalshi_batch=bid, history_check=dict(stale_teams=rep.get('stale_teams'), appended=rep['appended']),
           n_contracts=len(rows), n_games=len({r['event_id'] for r in rows}), skipped=skipped, rows=rows)
blob = json.dumps(out, indent=1, sort_keys=True, default=str)
open(OUT, 'w').write(blob)
print(OUT, out['n_games'], out['n_contracts'], 'skipped', skipped, hashlib.sha256(blob.encode()).hexdigest()[:12])
