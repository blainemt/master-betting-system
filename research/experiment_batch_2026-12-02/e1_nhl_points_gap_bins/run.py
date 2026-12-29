"""E1 = IDEA-172. NHL points YES, ask .50-.94, bins of gap = model_p - ask. PREREG.md in this folder is binding."""
import sys; sys.path.insert(0, '../'); from common import *
SEED = 20261202 + 1; K = load()
S = K[(K.league == 'nhl') & (K.family == 'player_points') & (K.side == 'yes') & (K.ask >= .5) & (K.ask <= .94)].copy()
S['gap'] = S.model_p - S.ask
S['bin'] = np.where(S.gap < -.05, 'A_gap<-0.05', np.where(S.gap <= 0, 'B_-0.05..0', 'C_gap>0'))
S['half'] = np.where(S.day <= '2026-11-16', 'early_nov06_16', np.where(S.day <= '2026-11-27', 'late_nov17_27', 'barred'))
out = dict(seed=SEED, note='dropped model_p_raw>=.999/<=.001 and model_p>.9', n_rows=len(S))
rows = []
for b, T in S.groupby('bin'):
    for w in ('train', 'check', 'barred'):
        out[f'{b}|{w}'] = {k: rnd(v) if isinstance(v, float) else v for k, v in (boot(T[T.win == w], seed=SEED) or {}).items()}
    for h in ('early_nov06_16', 'late_nov17_27'):
        out[f'{b}|{h}'] = {k: rnd(v) if isinstance(v, float) else v for k, v in (boot(T[T.half == h], seed=SEED) or {}).items()}
    out[f'{b}|primary_nov06_27'] = {k: rnd(v) if isinstance(v, float) else v for k, v in (boot(T[T.win != 'barred'], seed=SEED) or {}).items()}
# primary tests: mean r of each bin on CHECK, Holm over 3; plus C - A difference on check
prim = [(b, boot(S[(S.bin == b) & (S.win == 'check')], seed=SEED)) for b in sorted(S.bin.unique())]
hp = holm([p['p'] for _, p in prim if p])
out['PRIMARY_check_by_bin'] = {b: dict(mean=rnd(p['mean']), ci=[rnd(p['lo']), rnd(p['hi'])], n=p['n'], games=p['clusters'], holm_p=rnd(h)) for (b, p), h in zip(prim, hp)}
d = boot_diff(S[(S.bin == 'C_gap>0') & (S.win == 'check')], S[(S.bin == 'A_gap<-0.05') & (S.win == 'check')], seed=SEED)
out['PRIMARY_check_C_minus_A'] = {k: rnd(v) if isinstance(v, float) else v for k, v in d.items()} if d else None
# slope of r on gap (train/check), game-clustered bootstrap
def slope(T):
    rng = np.random.default_rng(SEED); gs = T.groupby('game'); keys = list(gs.groups); idx = {k: T.index.get_indexer(gs.groups[k]) for k in keys}
    x = T.gap.values; y = T.r.values; est = np.polyfit(x, y, 1)[0]; bs = []
    for _ in range(2000):
        pick = rng.integers(0, len(keys), len(keys)); ii = np.concatenate([idx[keys[k]] for k in pick]); bs.append(np.polyfit(x[ii], y[ii], 1)[0])
    return dict(slope=rnd(est), ci=[rnd(np.percentile(bs, 2.5)), rnd(np.percentile(bs, 97.5))], n=len(T))
S = S.reset_index(drop=True)
for w in ('train', 'check', 'barred'): out[f'slope_r_on_gap|{w}'] = slope(S[S.win == w].reset_index(drop=True)) if (S.win == w).sum() > 30 else None
# ledger: the 3 bin looks + difference on check
for b, p in prim: ledger('klegs_nhl_points_yes_nov6_27', 'eb1202_E1', f'check_mean_r_{b}', p['mean'], p['lo'], p['hi'], p['n'])
if d: ledger('klegs_nhl_points_yes_nov6_27', 'eb1202_E1', 'check_C_minus_A', d['est'], d['lo'], d['hi'], d['nA'] + d['nB'])
dump('results.json', out)
for k, v in out.items(): print(k, v)
