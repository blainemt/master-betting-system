"""Near-miss forensics: do multiple legs on the same player (same day) bust together more than independent asks imply?
Rule-style legs only (model>=.75 & ask>=.75), unique ticker+side per day, Nov 13-15. Paper only."""
import json, collections, random, math
R = '/workspace/master-betting/research'
cache = json.load(open('mkt_cache.json'))
S14 = json.load(open(f'{R}/grok_work/daily_panel/grade_2026-11-14/hspread/settle_nov14.json'))
S13 = {k: v['result'] for k, v in json.load(open(f'{R}/grok_work/ticket_forensics_2026-11-14/settlements.json'))['markets'].items()}
S15 = {k: v.get('result') for k, v in cache.items()}
src = [('11-13', [f'{R}/live_snipe/nov13_oneoff/placed.json'], S13), ('11-14', [f'{R}/live_snipe/nov14_oneoff/placed.json'], S14),
       ('11-15', [f'{R}/live_snipe/{d}/placed.json' for d in ('nov15_oneoff', 'nov15_big_X250', 'nov15_big_X500', 'nov15_big_X1000')], S15)]
rows = []
for day, files, S in src:
    seen = set()
    for f in files:
        for k, T in json.load(open(f)).items():
            if not T.get('order_id') or not isinstance(T.get('legs'), list) or k.startswith('TD'): continue
            for l in T['legs']:
                if l.get('model_p') is None or 'side' not in l: continue
                key = (l['ticker'], l['side']); res = S.get(l['ticker'])
                if key in seen or res not in ('yes', 'no'): continue
                if not (l['model_p'] >= .75 and l['market_ask'] >= .75): continue
                seen.add(key); txt = l['leg'].replace('NOT: ', '')
                player = txt.split(':')[0] if ':' in txt and 'Full Game' not in txt else None
                rows.append(dict(day=day, game=l['game'], player=player, ask=l['market_ask'], hit=int(res == l['side'])))
grp = collections.defaultdict(list)
for r in rows:
    if r['player']: grp[(r['day'], r['player'])].append(r)
multi = [g for g in grp.values() if len(g) >= 2]; single = [g for g in grp.values() if len(g) == 1]
def stats(gs):
    obs_any = sum(any(x['hit'] == 0 for x in g) for g in gs)
    exp_any = sum(1 - math.prod(x['ask'] for x in g) for g in gs)
    legs = [x for g in gs for x in g]
    return dict(groups=len(gs), legs=len(legs), leg_hit=round(sum(x['hit'] for x in legs) / len(legs), 4), leg_ask=round(sum(x['ask'] for x in legs) / len(legs), 4),
                groups_with_miss=obs_any, exp_groups_with_miss_indep=round(exp_any, 2),
                multi_miss_groups=sum(sum(x['hit'] == 0 for x in g) >= 2 for g in gs),
                exp_multi_miss_indep=round(sum(1 - math.prod(x['ask'] for x in g) - sum((1 - x['ask']) * math.prod(y['ask'] for y in g if y is not x) for x in g) for g in gs), 2))
# permutation-free check: Monte Carlo under independence at ask for count of groups with >=2 misses
random.seed(16); sims = []
for _ in range(20000):
    sims.append(sum(sum(random.random() > x['ask'] for x in g) >= 2 for g in multi))
obs = stats(multi)['multi_miss_groups']; pval = sum(s >= obs for s in sims) / len(sims)
out = dict(n_rows=len(rows), multi=stats(multi), single=stats(single), mc_p_multi_miss_ge_obs=pval,
           by_day={d: stats([g for g in multi if g[0]['day'] == d]) for d in ('11-13', '11-14', '11-15')},
           busted_multi=[(g[0]['day'], g[0]['game'], g[0]['player'], len(g), sum(x['hit'] == 0 for x in g)) for g in multi if any(x['hit'] == 0 for x in g)])
json.dump(out, open('cluster.json', 'w'), indent=1); print(json.dumps(out, indent=1))
