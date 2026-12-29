"""Grade the Nov 10 CBB prospective Kalshi freeze (plan in CHECKPOINT.md Step 2): model_p vs two-sided market
mid, per kind, game-clustered. Success = model LL < market LL with clustered CI upper < 0."""
import json, re, math, random, difflib, collections
d = json.load(open('kalshi_prospective_20261110.json'))
E = {e['id']: e['competitions'][0] for e in json.load(open('espn_scoreboard_20261110.json'))['events']}
def res(gid):
    c = E.get(str(gid))
    if not c or not c['status']['type']['completed']: return None
    o = {t['homeAway']: (float(t['score']), t.get('linescores', [{}])[0].get('value')) for t in c['competitors']}
    return o
def ishome(name, r):
    a = difflib.SequenceMatcher(None, name.lower(), r['home'].lower()).ratio()
    b = difflib.SequenceMatcher(None, name.lower(), r['away'].lower()).ratio()
    return a > b, abs(a - b)
ask = {(r['ticker'], r['side']): r['ask'] for r in d['rows']}
rows, amb, skipped = [], 0, collections.Counter()
for r in d['rows']:
    if r['side'] != 'yes': continue
    if r['start_utc'] < d['captured_at']: skipped['started'] += 1; continue
    o = res(r['game_id'])
    na = ask.get((r['ticker'], 'no'))
    if o is None: skipped['nofinal'] += 1; continue
    if r['ask'] is None or na is None: skipped['nomid'] += 1; continue
    mid = (r['ask'] + 1 - na) / 2
    t = r['title']; hs, as_ = o['home'][0], o['away'][0]
    if r['kind'] == 'total':
        y = int(hs + as_ > float(re.search(r'Over ([\d.]+)', t).group(1)))
    elif t.startswith('Tie in the 1st half'):
        if o['home'][1] is None: skipped['no1h'] += 1; continue
        y = int(o['home'][1] == o['away'][1])
    else:
        team = re.match(r'(.+?) wins', t).group(1); h, gap = ishome(team, r)
        if gap < 0.05: amb += 1; continue
        if r['kind'] == 'moneyline': m = hs - as_
        elif r['kind'] == 'first_half_winner':
            if o['home'][1] is None: skipped['no1h'] += 1; continue
            m = o['home'][1] - o['away'][1]
        else: m = hs - as_
        m = m if h else -m
        y = int(m > float(re.search(r'over ([\d.]+)', t).group(1))) if r['kind'] == 'spread' else int(m > 0)
    rows.append(dict(g=r['game_id'], k=r['kind'], y=y, p=r['model_p'], m=mid))
ll = lambda p, y: -math.log(min(max(p if y else 1 - p, 1e-6), 1 - 1e-6))
def summ(R):
    G = collections.defaultdict(list)
    for x in R: G[x['g']].append(ll(x['p'], x['y']) - ll(x['m'], x['y']))
    gs = list(G); random.seed(7); bs = []
    for _ in range(2000):
        s = [random.choice(gs) for _ in gs]; v = [z for g in s for z in G[g]]; bs.append(sum(v) / len(v))
    bs.sort()
    return dict(n=len(R), games=len(G), LL_model=round(sum(ll(x['p'], x['y']) for x in R) / len(R), 4),
                LL_mkt=round(sum(ll(x['m'], x['y']) for x in R) / len(R), 4), diff_CI=[round(bs[50], 4), round(bs[1949], 4)])
out = dict(skipped=dict(skipped), ambiguous_team=amb, pooled=summ(rows),
           by_kind={k: summ([x for x in rows if x['k'] == k]) for k in sorted({x['k'] for x in rows})})
out['success'] = out['pooled']['diff_CI'][1] < 0
json.dump(out, open('grade_kalshi.json', 'w'), indent=1); print(json.dumps(out, indent=1))
