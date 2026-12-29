import sys; sys.path.insert(0, '../'); from common import *
SEED = 20261202 + 5; K = load()
Y = K[K.side == 'yes'].copy(); Y['e'] = Y.y - Y.ask
# prior residual per (player,family): mean of e over YES legs on strictly earlier days, need >=6 legs on >=2 days
hist = Y[Y.player != ''].groupby(['player', 'family', 'day']).e.agg(['sum', 'size']).reset_index().sort_values('day')
feat = {}
for (p, f), g in hist.groupby(['player', 'family']):
    cs = g['sum'].cumsum().shift(1); cn = g['size'].cumsum().shift(1); nd = np.arange(len(g))
    for d, s_, n_, k in zip(g.day, cs, cn, nd):
        if k >= 2 and n_ >= 6: feat[(p, f, d)] = s_ / n_
K['hist'] = [feat.get((p, f, d), np.nan) for p, f, d in zip(K.player, K.family, K.day)]
S = K[(K.ask >= .10) & (K.ask <= .90) & K['hist'].notna()].copy()
q = S[S.win == 'train']['hist'].quantile([1/3, 2/3]).values; S['tier'] = np.where(S['hist'] <= q[0], 'cold', np.where(S['hist'] >= q[1], 'hot', 'mid'))
out = dict(seed=SEED, cuts_from_train=[rnd(x) for x in q], rows=len(S), by_win={w: int((S.win == w).sum()) for w in ('train', 'check', 'barred')}); tests = []
def mk(name, fn):
    rec = dict(name=name)
    for w in ('train', 'check', 'barred'):
        r_ = fn(S[S.win == w]); rec[w] = {k: rnd(v) if isinstance(v, float) else v for k, v in r_.items()} if r_ else None
    tests.append(rec)
def dif(side):  # hot - cold
    def f(W):
        W = W[W.side == side]; d = boot_diff(W[W.tier == 'hot'], W[W.tier == 'cold'], seed=SEED); return d
    return f
def lvl(side, tier):
    def f(W):
        W = W[(W.side == side) & (W.tier == tier)]; b = boot(W, seed=SEED); return dict(est=b['mean'], lo=b['lo'], hi=b['hi'], nA=b['n'], nB=0, p=b['p']) if b else None
    return f
mk('YES hot minus YES cold (mean r)', dif('yes')); mk('NO hot minus NO cold (mean r)', dif('no')); mk('YES on hot (mean r)', lvl('yes', 'hot')); mk('NO on cold (mean r)', lvl('no', 'cold'))
ps = [t['check']['p'] if t['check'] else 1. for t in tests]; hp = holm(ps)
for t, h in zip(tests, hp):
    c = t['check']; t['holm_p_check'] = rnd(h)
    lvl_ = ('YES on hot' in t['name'] or 'NO on cold' in t['name']); sig = bool(c and (c['lo'] > 0 or c['hi'] < 0) and h < .05)
    t['verdict'] = ('CANDIDATE (TOO SHORT)' if (lvl_ and c['lo'] > 0 and h < .05) else 'SPREAD-ONLY (not a winner vs ask)' if (sig and not lvl_) else 'DEAD / priced in')
    if c: ledger('klegs_hotstreak_nov6_27', 'eb1202_E5', 'check_' + t['name'], c['est'], c['lo'], c['hi'], c['nA'] + c['nB'])
out['tests'] = tests; dump('results.json', out)
for t in tests: print(t['name'], 'train', t['train'], 'check', t['check'], t['holm_p_check'], t['verdict'], 'barred', t['barred'] and (t['barred']['est'], t['barred']['nA']))
