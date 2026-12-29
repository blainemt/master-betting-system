"""Held-out check: NHL ML-home and TOTAL over 6.0/5.5 forecasts for Nov 5-9 PT games, stale
(snapshot ends Nov 4) vs point-in-time fresh history (as_of = game day 1 PM PT). Pre-stated:
correctness fix ships regardless; promotion only if fresh beats stale AND beats market (market
not available here -> no promotion possible from this test)."""
import json, math, sys
from datetime import datetime
sys.path.insert(0, '.')
from models import gamelines_certified as gc, history_freshness_nhl as hn
from models.history_freshness import PT
snap = [r for r in json.load(open('research/gamelines_rebuild_2026_11_04/history_snapshot.json'))['nhl']]
full, _ = hn.fresh_nhl_history('2026-11-10T15:55:00+00:00', '2026-11-10')
games = [r for r in full if '2026-11-05' <= r['date'] <= '2026-11-09']
res = {'stale': [], 'fresh': []}; shifts = []
for g in games:
    # 'fresh' = all finals before the game day (complete-refresh arm). Point-in-time on
    # Nov 7-8 the box was frozen and those finals were not yet recorded; the loud check
    # correctly raises there (see REPORT). No target-day result enters either arm.
    fh = [r for r in full if r['date'] < g['date']]
    hs = [r for r in snap if r['date'] < g['date']]
    tgt = dict(gid=g['gid'], home=g['home'], away=g['away'], season=g['season'], neutral=False)
    ys = {'ML': float(g['home_score'] > g['away_score']), 'TOTAL': float(g['home_score'] + g['away_score'] > 5.5)}
    row = {}
    for arm, h in (('stale', hs), ('fresh', fh)):
        pm = gc.forecast_game('nhl', g['date'], tgt, h, 'ML', 'home')['prob']
        pt = gc.forecast_game('nhl', g['date'], tgt, h, 'TOTAL', 'over', 5.5)['prob']
        res[arm].append((pm, ys['ML'], pt, ys['TOTAL'])); row[arm] = (pm, pt)
    shifts.append(max(abs(row['fresh'][0] - row['stale'][0]), abs(row['fresh'][1] - row['stale'][1])))
def ll(p, y): p = min(max(p, 1e-6), 1 - 1e-6); return -(y * math.log(p) + (1 - y) * math.log(1 - p))
out = {'n_games': len(games), 'max_shift_pt': round(100 * max(shifts), 2), 'mean_shift_pt': round(100 * sum(shifts) / len(shifts), 2)}
for arm, v in res.items():
    out[arm] = {k: dict(logloss=round(sum(ll(x[i], x[i + 1]) for x in v) / len(v), 5), brier=round(sum((x[i] - x[i + 1]) ** 2 for x in v) / len(v), 5))
                for k, i in (('ML_home', 0), ('TOTAL_over5.5', 2))}
out['coinflip_ML_logloss'] = round(math.log(2), 5)
print(json.dumps(out, indent=1)); json.dump(out, open('research/grok_work/nhl_freshness_2026-11-10/evaluation.json', 'w'), indent=1)
