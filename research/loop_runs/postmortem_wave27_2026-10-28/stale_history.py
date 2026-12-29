"""Counterfactual: NBA v1 prop prob with box history as it was (45 2026-27 games missing) vs backfilled. Strictly-prior games by start time."""
import sys, json, math, os
sys.path.insert(0, '/workspace/master-betting')
from models import nba
from models.harness import norm_name, nb_sf
from dataset import load
BACKFILLED = set(json.load(open('backfilled_ids.json')))
rows = [r for r in load() if r['league'] == 'nba' and r['market'] in ('PROP:player_points', 'PROP:player_rebounds', 'PROP:player_assists', 'PROP:player_threes')]
allrows = nba.load(); coef = json.load(open(nba.COEF))
by = {}
for x in allrows: by.setdefault(norm_name(x['name']), []).append(x)
tot = {k: sum(x[k] for x in allrows) for k in ('points', 'rebounds', 'assists', 'threes', 'minutes')}
league = {k: tot[k] / tot['minutes'] for k in ('points', 'rebounds', 'assists', 'threes')}
def prob(r, drop):
    k = nba.STATS[r['market'][5:]]; h = [x for x in by.get(norm_name(r['player']), []) if x['start'] < r['start'] and not (drop and x['gid'] in BACKFILLED)]
    f = nba.feats(h, league)
    if not f: return None, None, None
    mu = max(f[k], .05); p_over = nb_sf(r['line'], mu, coef['r'][k])
    return (p_over if r['side'] == 'over' else 1 - p_over), f['emin'], sum(1 for x in h[-10:] if x['date'] >= '2026-10-01')
out = []
for r in rows:
    ps, ems, ns = prob(r, True); pf, emf, nf = prob(r, False)
    if ps is None or pf is None: continue
    out.append(dict(r, p_stale=ps, p_full=pf, emin_stale=ems, emin_full=emf, cur_season_stale=ns, cur_season_full=nf))
json.dump(out, open('stale_history_rows.json', 'w'))
def m(rs, key):
    n = len(rs); return dict(n=n, mean=sum(r[key] for r in rs) / n, hit=sum(r['y'] for r in rs) / n, brier=sum((r[key] - r['y']) ** 2 for r in rs) / n)
for s in sorted({r['slate'] for r in out}):
    for side in ('under', 'over'):
        rs = [r for r in out if r['slate'] == s and r['side'] == side]
        if rs: print(s, side, 'logged', m(rs, 'p'), '\n   stale', m(rs, 'p_stale'), '\n   full ', m(rs, 'p_full'))
hi = [r for r in out if r['p_stale'] >= .8]
print('stale>=80', m(hi, 'p_stale'), 'same rows full', m(hi, 'p_full'))
hi = [r for r in out if r['p_full'] >= .8]
print('full>=80', m(hi, 'p_full'))
