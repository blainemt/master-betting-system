import sys; sys.path.insert(0, '../'); from common import *
SEED = 20261202 + 4; K = load(); S = K[(K.ask >= .10) & (K.ask <= .90) & K.rest.notna() & K.opp_rest.notna() & K.is_home.notna()].copy()
S['own_b2b'] = S.rest == 0; S['opp_b2b'] = S.opp_rest == 0; S['away_b2b'] = (S.is_home == 0) & (S.rest == 0)
out = dict(seed=SEED, n=len(S), support={w: {f: int(S[(S.win == w)][f].sum()) for f in ('own_b2b', 'opp_b2b', 'away_b2b')} for w in ('train', 'check', 'barred')}); tests = []
for side in ('yes', 'no'):
    for f in ('own_b2b', 'opp_b2b', 'away_b2b'):
        for lg in ('nba', 'nhl') if False else ('all',):
            T = S[S.side == side]; rec = dict(side=side, feature=f)
            for w in ('train', 'check', 'barred'):
                W = T[T.win == w]; d = boot_diff(W[W[f]], W[~W[f]], seed=SEED)
                rec[w] = {k: rnd(v) if isinstance(v, float) else v for k, v in d.items()} if d else None
                on = boot(W[W[f]], seed=SEED); rec[w + '_on_mean_r'] = rnd(on['mean']) if on else None
            tests.append(rec)
ps = [t['check']['p'] if t['check'] else 1.0 for t in tests]; hp = holm(ps)
for t, h in zip(tests, hp):
    t['holm_p_check'] = rnd(h); c = t['check']; tr = t['train']
    same_sign = bool(c and tr and c['est'] * tr['est'] > 0)
    t['verdict'] = 'CANDIDATE (TOO SHORT)' if (c and (c['lo'] > 0 or c['hi'] < 0) and h < .05 and same_sign) else 'PRICED IN / DEAD (no Holm-significant same-sign diff)'
    if c: ledger('klegs_rest_b2b_nov6_27', 'eb1202_E4', f"check_diff_{t['side']}_{t['feature']}", c['est'], c['lo'], c['hi'], c['nA'] + c['nB'])
out['tests'] = tests; dump('results.json', out)
print(out['support'])
for t in tests: print(t['side'], t['feature'], 'train', t['train'] and (t['train']['est'], t['train']['lo'], t['train']['hi']), 'check', t['check'] and (t['check']['est'], t['check']['lo'], t['check']['hi'], t['check']['nA']), 'holm', t['holm_p_check'], t['verdict'])
