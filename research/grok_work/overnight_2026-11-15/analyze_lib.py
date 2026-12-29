import random, math, collections
random.seed(14)
def boot(rows, f, B=4000):
    byg = collections.defaultdict(list)
    for r in rows: byg[r['game']].append(r)
    G = list(byg); vals = []
    for _ in range(B):
        samp = [x for g in (random.choice(G) for _ in G) for x in byg[g]]
        if samp: vals.append(f(samp))
    vals.sort(); return [round(vals[int(.025 * len(vals))], 4), round(vals[int(.975 * len(vals)) - 1], 4)]
def ll(rows, key):
    e = 1e-6; return -sum(r['hit'] * math.log(max(e, min(1 - e, r[key]))) + (1 - r['hit']) * math.log(max(e, 1 - min(1 - e, r[key]))) for r in rows) / len(rows)
def summ(rows):
    if not rows: return {'n': 0}
    n = len(rows); hr = sum(r['hit'] for r in rows) / n
    return dict(n=n, games=len(set(r['game'] for r in rows)), hit=round(hr, 4), mean_ask=round(sum(r['ask'] for r in rows) / n, 4),
                mean_p=round(sum(r['p'] for r in rows) / n, 4),
                hit_minus_ask=round(hr - sum(r['ask'] for r in rows) / n, 4),
                hit_minus_ask_ci=boot(rows, lambda s: sum(r['hit'] - r['ask'] for r in s) / len(s)),
                hit_minus_p=round(hr - sum(r['p'] for r in rows) / n, 4),
                hit_minus_p_ci=boot(rows, lambda s: sum(r['hit'] - r['p'] for r in s) / len(s)),
                ll_model=round(ll(rows, 'p'), 4), ll_mid=round(ll(rows, 'mid'), 4),
                ll_model_minus_mid_ci=boot(rows, lambda s: ll(s, 'p') - ll(s, 'mid')))
