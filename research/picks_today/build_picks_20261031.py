"""All-slate pregame picks for Oct 31 2026 (paper; no orders). Pool = latest pick_log rows for today
(+ frozen-list rows via unders_list.candidates) run through scripts/best20.build (injury gate, cal_blend,
honest-% cohort correction, live Dabble board check) with no row cap, plus Kalshi floors from today's plan.
Slip-use adjustment: NBA Less at >=85% minus 10 pts. Leg floor guard applied to slips."""
import json, sqlite3, sys, unicodedata
from collections import defaultdict
from datetime import datetime, timezone, timedelta
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / 'scripts'))
import app, unders_list as u, daily_top50 as d
import best20 as b
from engine import injury_gate, leg_floor
PT = timezone(timedelta(hours=-7)); DATE = '2026-10-31'
now = datetime.now(timezone.utc)

def norm(s): return ''.join(ch for ch in unicodedata.normalize('NFKD', str(s or '')) if not unicodedata.combining(ch)).lower().replace('.', '').replace("'", '').strip()

def team_map():
    m = {}
    c = sqlite3.connect(f'file:{ROOT}/data/lineups.db?mode=ro', uri=True)
    for t, n in c.execute('SELECT teamAbbreviation,name FROM dfo_lines ORDER BY captured_at'): m[norm(n)] = t
    for t, n in c.execute('SELECT team,name FROM rw_proj_minutes ORDER BY captured_at'): m.setdefault(norm(n), t)
    s = sqlite3.connect(f'file:{ROOT}/data/snapshots.db?mode=ro', uri=True)
    for t, n in s.execute('SELECT team,player FROM lineup_snapshot ORDER BY fetched_at'): m[norm(n)] = t
    for t, n in s.execute('SELECT team,player FROM injury_snapshot ORDER BY fetched_at'): m.setdefault(norm(n), t)
    return m

orig = u.candidates
def wide_candidates(c, date, now):
    pool = orig(c, date, now)
    lo, hi = d.day_bounds(date)
    c.row_factory = sqlite3.Row
    for r in c.execute("SELECT * FROM pick_log WHERE start_utc>=? AND start_utc<? AND venue='Dabble' AND model_prob IS NOT NULL AND player IS NOT NULL", (lo, hi)):
        r = dict(r)
        if r['start_utc'] and d._ts(r['shown_at']) <= now < d._ts(r['start_utc']): pool.append(r)
    latest = {}
    for row in pool:
        key = tuple(row.get(k) for k in ('league', 'event_id', 'player', 'market', 'selection', 'line', 'venue'))
        if key not in latest or str(row['shown_at']) > str(latest[key]['shown_at']): latest[key] = row
    return injury_gate.load(now).filter(list(latest.values()))
u.candidates = wide_candidates
b.LIMIT, b.MAX_PER_GAME, b.MAX_PER_PLAYER = 10000, 10000, 10

with app.db() as c:
    data = b.build(c, DATE, now=now, include_kalshi=True, min_honest=0.50, board_check=True)
# event labels
ev = {}
c = sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro', uri=True); c.row_factory = sqlite3.Row
try:
    for r in c.execute("SELECT * FROM events WHERE start_utc>=? AND start_utc<?", d.day_bounds(DATE)): ev[str(r['event_id'] if 'event_id' in r.keys() else r['id'])] = dict(r)
except Exception as e: print('events', e)
tm = team_map()
rows = []
for r in data['rows']:
    p = r['honest_prob']; side = r['selection']
    adj = p - .10 if (r['league'] == 'nba' and side == 'under' and p >= .85) else p
    r['slip_p'] = adj
    r['team'] = tm.get(norm(r['player']), '')
    if not r['team'] and r.get('kalshi_ticker'):
        seg = r['kalshi_ticker'].split('-')[2]; r['team'] = seg[:3]
    e = ev.get(str(r['event_id']), {})
    r['game_name'] = (f"{e.get('away_abbr') or e.get('away')}@{e.get('home_abbr') or e.get('home')}" if e else r.get('game_label'))
    rows.append(r)
json.dump(dict(generated_at=now.isoformat(), rows=rows, excluded=data['excluded'], rules=data['rules']), open(ROOT / 'research/picks_today/pool_2026-10-31.json', 'w'), indent=1, default=str)
print(len(rows), 'rows')
