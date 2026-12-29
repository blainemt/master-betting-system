"""Exp 232 POST-HOC (not in spec, labelled exploratory): daily shock z using a game-clustered se instead of binomial."""
import json, math, collections, runpy, io, contextlib
with contextlib.redirect_stdout(io.StringIO()): G = runpy.run_path('exp232_scout237_independence.py')
legs = G['legs']; Dg = collections.defaultdict(lambda: collections.defaultdict(float)); n = collections.Counter()
for x in legs: Dg[x['d']][x['g']] += x['y'] - x['m']; n[x['d']] += 1
out = []
for d in sorted(Dg):
    if n[d] < 50: continue
    g = Dg[d]; s = sum(g.values()); k = len(g); se = math.sqrt(sum(v * v for v in g.values()) * k / max(k - 1, 1))
    out.append(dict(date=d, n=n[d], games=k, z_cluster=round(s / se, 2) if se > 0 else None))
z = [o['z_cluster'] for o in out if o['z_cluster'] is not None]
res = dict(n_days=len(out), max_abs_z=max(abs(v) for v in z), days_abs_gt3=[o for o in out if abs(o['z_cluster']) > 3], sum_z2=round(sum(v * v for v in z), 2), days=out)
R = json.load(open('exp232_scout237_independence_results.json')); R['POSTHOC_M3_game_clustered'] = res
R['m'] = dict(m_start=3843, cells=19, m_new=3862, note='18 spec cells + 1 post-hoc clustered-day check')
json.dump(R, open('exp232_scout237_independence_results.json', 'w'), indent=1, default=float)
print(json.dumps({k: v for k, v in res.items() if k != 'days'}))
