"""Per-family exposed scores: hit, p, ask, Brier model vs ask, fee-adjusted return; game-clustered bootstrap (2000, seed 20261203)."""
import csv, collections, numpy as np, json
R = list(csv.DictReader(open('dec08_legs.csv')))
def f(v):
    return None if v in ('', None) else float(v)
for r in R:
    r['y_'] = f(r['y']); r['ask_'] = f(r['ask_mean']); r['mp_'] = f(r['model_p']); r['cal_'] = f(r['p_cal']); r['cu_'] = f(r['cal_use']); r['pa_'] = f(r['p_mkt_anchor']); r['pca_'] = f(r['p_cal_anchored'])
    r['game'] = r['ticker'].split('-')[1]

def fam_group(r):
    fm = r['family']
    if fm in ('NCAAB favorite-by-X NO', 'NCAAB dog/pick-by-X NO'):
        return fm
    return fm

rng = np.random.default_rng(20261203)
def boot(rows, fn, B=2000):
    games = sorted({r['game'] for r in rows})
    by = collections.defaultdict(list)
    for r in rows: by[r['game']].append(r)
    if len(games) < 3:
        return None
    vals = []
    for b in range(B):
        gs = rng.choice(games, size=len(games), replace=True)
        s = [r for g in gs for r in by[g]]
        vals.append(fn(s))
    return (float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5)))

def summ(rows, label):
    rows = [r for r in rows if r['y_'] is not None]
    n = len(rows)
    if n == 0:
        return dict(family=label, n=0)
    y = np.array([r['y_'] for r in rows]); a = np.array([r['ask_'] for r in rows])
    fee = 0.07 * a * (1 - a)
    out = dict(family=label, n=n, games=len({r['game'] for r in rows}), hits=int(y.sum()), hit=float(y.mean()), ask=float(a.mean()),
               hit_minus_ask=float((y - a).mean()), fee_ret=float((y - a - fee).mean()))
    out['hit_minus_ask_ci'] = boot(rows, lambda s: np.mean([r['y_'] - r['ask_'] for r in s]))
    out['fee_ret_ci'] = boot(rows, lambda s: np.mean([r['y_'] - r['ask_'] - 0.07 * r['ask_'] * (1 - r['ask_']) for r in s]))
    out['brier_ask'] = float(np.mean((y - a) ** 2))
    for key, name in (('mp_', 'model_p'), ('cal_', 'p_cal'), ('cu_', 'cal_use'), ('pca_', 'p_cal_anchored')):
        sub = [r for r in rows if r[key] is not None]
        if not sub:
            continue
        yy = np.array([r['y_'] for r in sub]); p = np.array([r[key] for r in sub]); aa = np.array([r['ask_'] for r in sub])
        out[f'n_{name}'] = len(sub)
        out[f'mean_{name}'] = float(p.mean())
        out[f'hit_{name}'] = float(yy.mean())
        out[f'hit_minus_{name}'] = float((yy - p).mean())
        out[f'hit_minus_{name}_ci'] = boot(sub, lambda s, key=key: np.mean([r['y_'] - r[key] for r in s]))
        bm = float(np.mean((yy - p) ** 2)); ba = float(np.mean((yy - aa) ** 2))
        out[f'brier_{name}'] = bm; out[f'brier_ask_same_{name}'] = ba
        out[f'brier_{name}_minus_ask'] = bm - ba
        out[f'brier_{name}_minus_ask_ci'] = boot(sub, lambda s, key=key: np.mean([(r['y_'] - r[key]) ** 2 - (r['y_'] - r['ask_']) ** 2 for r in s]))
    return out

fams = collections.OrderedDict()
order = ['NCAAB total over', 'NCAAB favorite-by-X NO', 'NCAAB dog/pick-by-X NO', 'NCAAB other', 'live_ingame margin/total NO', 'live_ingame other', 'NHL points', 'NBA', 'other']
res = []
fin = [r for r in R if r['y_'] is not None]
for fm in order:
    res.append(summ([r for r in R if r['family'] == fm], fm))
res.append(summ([r for r in R if r['family'] in ('NCAAB favorite-by-X NO', 'NCAAB dog/pick-by-X NO')], 'NCAAB all team-by-X NO (fav+dog)'))
res.append(summ([r for r in R if r['context'] == 'live'], 'ALL live_ingame'))
res.append(summ(R, 'ALL finalized Dec 8 legs'))
def fm_(x, d=3):
    return '' if x is None else f'{x:+.{d}f}'
def ci(c):
    return '' if c is None else f'[{c[0]:+.3f}, {c[1]:+.3f}]'
print('| family | n legs | games | hits | hit | mean ask | hit−ask [CI] | fee-adj ret [CI] | n w/ model | mean model_p | hit−model_p [CI] | Brier model_p−ask [CI] | n w/ p_cal | mean p_cal | hit−p_cal | Brier p_cal−ask [CI] |')
print('|'+'---|'*17)
for o in res:
    if o['n'] == 0:
        print(f"| {o['family']} | 0 |"); continue
    print(f"| {o['family']} | {o['n']} | {o['games']} | {o['hits']} | {o['hit']:.3f} | {o['ask']:.3f} | {o['hit_minus_ask']:+.3f} {ci(o['hit_minus_ask_ci'])} | {o['fee_ret']:+.3f} {ci(o['fee_ret_ci'])} | "
          f"{o.get('n_model_p','')} | {'' if o.get('mean_model_p') is None else f'{o[chr(109)+chr(101)+chr(97)+chr(110)+chr(95)+chr(109)+chr(111)+chr(100)+chr(101)+chr(108)+chr(95)+chr(112)]:.3f}'} | "
          f"{fm_(o.get('hit_minus_model_p'))} {ci(o.get('hit_minus_model_p_ci'))} | {fm_(o.get('brier_model_p_minus_ask'),4)} {ci(o.get('brier_model_p_minus_ask_ci'))} | "
          f"{o.get('n_p_cal','')} | {'' if o.get('mean_p_cal') is None else f'{o[chr(109)+chr(101)+chr(97)+chr(110)+chr(95)+chr(112)+chr(95)+chr(99)+chr(97)+chr(108)]:.3f}'} | {fm_(o.get('hit_minus_p_cal'))} | {fm_(o.get('brier_p_cal_minus_ask'),4)} {ci(o.get('brier_p_cal_minus_ask_ci'))} |")
json.dump(res, open('family_summary.json', 'w'), indent=1, default=str)
