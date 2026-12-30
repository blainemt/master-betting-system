import json, math, collections
D = '/workspace/master-betting/research/live_snipe/dec29_retry/'
c = json.load(open(D + 'candidates.json'))['legs']
g = collections.defaultdict(list)
for l in c: g[l['game']].append(l)

def distinct(cands):
    # collapse exact duplicate (ticker, side); sort by price asc, prefer non-morning
    seen = {}
    for l in cands:
        k = (l['ticker'], l['side'])
        seen[k] = l
    return sorted(seen.values(), key=lambda l: (l['side_ask'], l['morning'], l['ticker']))

A = []; B = []
for game, cands in sorted(g.items()):
    cs = distinct(cands)
    nonm = [l for l in cs if not l['morning']]
    pick_pool = nonm if nonm else cs
    a = pick_pool[0]
    A.append(a)
    rest = [l for l in pick_pool if (l['ticker'], l['side']) != (a['ticker'], a['side'])
            and not (l['player'] and a['player'] and l['player'] == a['player'])
            and l['ticker'] != a['ticker']]
    if rest:
        B.append(rest[0])
    else:
        B.append(a)  # unavoidable overlap
def stats(T):
    ps = [l['side_ask'] for l in T]
    return dict(n=len(T), posted=round(math.prod(1/p for p in ps), 1), min=min(ps), avg=round(sum(ps)/len(ps), 4),
                sports=dict(collections.Counter(l['sport'] for l in T)), morning=sum(l['morning'] for l in T))
ka = {(l['ticker'], l['side']) for l in A}; kb = {(l['ticker'], l['side']) for l in B}
print('A', stats(A)); print('B', stats(B)); print('overlap', len(ka & kb))
json.dump(dict(A=A, B=B), open(D + 'tickets_initial.json', 'w'), indent=1)
