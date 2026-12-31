#!/usr/bin/env python3
"""GB200-017-R1 NCAAB A_band_situations refill pass 1: one-pass frozen holdout scoring.

Loads frozen_rules.json (hash checked), scores each frozen rule ONCE on the
U2 holdout (is_holdout==1, placed >= 2026-12-28). U1 rules are mapped onto the
same U2 holdout as a proxy where the field exists (market/side/price/line,
lead_h timing proxy); U1-only fields (quote width/timing, game quote depth,
slate size, season) have no holdout equivalent -> INCONCLUSIVE.
"""
import json, hashlib, time
import numpy as np
import pandas as pd
import ncaab_017_defs as D

T0 = time.time()
frozen = json.loads((D.WORK / 'frozen_rules.json').read_text())
sha_stored = frozen.pop('sha256')
js = json.dumps(frozen, sort_keys=True, separators=(',', ':'))
sha_now = hashlib.sha256(js.encode()).hexdigest()
assert sha_now == sha_stored, 'frozen_rules.json hash mismatch'
print('frozen hash verified:', sha_stored)

u2h = D.load_u2(holdout=True)
assert u2h['placed_date'].min() >= '2026-12-28', 'holdout universe contaminated'
assert u2h['placed_date'].max() >= '2026-12-28'
print('U2 holdout', len(u2h), 'dates', u2h['date'].nunique(), 'games', u2h['cluster_game'].nunique(),
      'hit', round(float(u2h['hit'].mean()), 4), 'price', round(float(u2h['price'].mean()), 4))


def edge_stats(df, mask):
    if mask is None:
        return dict(n=0, hit=np.nan, price=np.nan, edge=np.nan, games=0, dates=0)
    m = np.asarray(mask, dtype=bool)
    if m.ndim == 0:
        m = np.zeros(len(df), dtype=bool)
    n = int(m.sum())
    if n == 0:
        return dict(n=0, hit=np.nan, price=np.nan, edge=np.nan, games=0, dates=0)
    hit = float(df['hit'].values[m].mean())
    price = float(df['price'].values[m].mean())
    return dict(n=n, hit=hit, price=price, edge=hit - price,
                games=int(pd.Series(df['cluster_game'].values[m]).nunique()),
                dates=int(pd.Series(np.asarray(df['date'])[m]).nunique()))


disc = pd.read_csv(D.WORK / 'discovery_ledger_filters.csv')
disc_c = pd.read_csv(D.WORK / 'discovery_ledger_contrasts.csv')
dmap = disc.set_index('id').to_dict('index')

rows = []
for sp in frozen['variant_specs']:
    d = dmap[sp['id']]
    hm = D.hold_mask_for(sp, u2h)
    if hm is None:
        hs = dict(n=0, hit=np.nan, price=np.nan, edge=np.nan, games=0, dates=0)
        hsrc = 'none'
    elif sp['universe'] == 'U1':
        hs = edge_stats(u2h, hm)
        hsrc = 'U2_holdout_proxy'
    else:
        hs = edge_stats(u2h, hm)
        hsrc = 'U2_holdout'
    dq = bool(d['disc_qualified'])
    rt = sp['row_type']
    if rt == 'redteam':
        verdict = 'DIAGNOSTIC'
    elif d['disc_n'] < 20:
        verdict = 'INCONCLUSIVE'
    elif not dq:
        verdict = 'NOT CONFIRMED'
    elif hs['n'] < 20:
        verdict = 'INCONCLUSIVE'
    elif np.sign(hs['edge']) == np.sign(d['disc_edge']) and hs['edge'] != 0:
        verdict = 'CONFIRMED'
    else:
        verdict = 'NOT CONFIRMED'
    rows.append(dict(
        id=sp['id'], row_type=rt, universe=sp['universe'], group=sp['group'], rule=sp['rule'],
        key=sp['key'], direction=sp['direction'],
        disc_n=d['disc_n'], disc_hit=d['disc_hit'], disc_price=d['disc_price'], disc_edge=d['disc_edge'],
        p_game=d['p_game'], p_date=d['p_date'], p_cons=d['p_cons'],
        bh_q_filters=d['bh_q_filters'], bh_pass_filters=d['bh_pass_filters'],
        fold_stable=d['fold_stable'], folds_same=d['folds_same'], folds_valid=d['folds_valid'],
        disc_qualified=dq, qual_note=d['qual_note'],
        hold_source=hsrc, hold_n=hs['n'], hold_hit=hs['hit'], hold_price=hs['price'],
        hold_edge=hs['edge'], hold_games=hs['games'], hold_dates=hs['dates'], verdict=verdict,
    ))

fin = pd.DataFrame(rows)

crows = []
for c in frozen['contrast_specs']:
    d = disc_c.set_index('id').to_dict('index').get(c['id'], {})
    ma = D.contrast_hold_masks(c['universe'], c['a'], u2h)
    mb = D.contrast_hold_masks(c['universe'], c['b'], u2h)
    sa = edge_stats(u2h, ma)
    sb = edge_stats(u2h, mb)
    he = sa['edge'] - sb['edge'] if (np.isfinite(sa['edge']) and np.isfinite(sb['edge'])) else np.nan
    crows.append(dict(
        id=c['id'], row_type='contrast', universe=c['universe'], group='contrast', rule=c['rule'],
        key=f"{c['a']}-{c['b']}", direction='DIFF',
        disc_n=d.get('disc_n_a', np.nan), disc_hit=d.get('disc_hit', np.nan),
        disc_price=d.get('disc_price', np.nan), disc_edge=d.get('disc_edge', np.nan),
        p_cons=d.get('p_cons', np.nan),
        hold_source='U2_holdout_proxy' if c['universe'] == 'U1' else 'U2_holdout',
        hold_n=sa['n'], hold_hit=sa['hit'], hold_price=sa['price'], hold_edge=he,
        hold_edge_a=sa['edge'], hold_edge_b=sb['edge'], hold_n_a=sa['n'], hold_n_b=sb['n'],
        verdict='CONTRAST',
    ))
cfin = pd.DataFrame(crows)

out = pd.concat([fin, cfin], ignore_index=True)
out.to_csv(D.WORK / 'final_ledger.csv', index=False)

filters = fin[fin['row_type'] == 'filter']
rt = fin[fin['row_type'] == 'redteam']
print('\nVerdict counts (filters, n=%d):' % len(filters))
print(filters['verdict'].value_counts().to_dict())
print('Discovery-qualified:', int(filters['disc_qualified'].sum()))
print('\nDiscovery-qualified filters (frozen before holdout), sorted by p_cons:')
cols = ['id', 'universe', 'rule', 'disc_n', 'disc_hit', 'disc_price', 'disc_edge',
        'folds_same', 'folds_valid', 'hold_source', 'hold_n', 'hold_hit', 'hold_price', 'hold_edge', 'verdict']
q = filters[filters['disc_qualified']].sort_values('p_cons')
print(q[cols].to_string(index=False))

print('\nAny positive-edge discovery-qualified filter?',
      bool((q['disc_edge'] > 0).any()))
print('\nOriginal-report claim rows (frozen):')
print(filters[filters['id'].isin(['U2R-30', 'U2R-31', 'U2R-32', 'U2R-33', 'U2R-34', 'U2R-35', 'U2R-36',
                                  'U2R-46', 'U2R-47', 'U2R-48'])][cols].to_string(index=False))
print('\nRed-team season rows:')
print(rt[['id', 'rule', 'disc_n', 'disc_hit', 'disc_price', 'disc_edge', 'p_cons', 'bh_pass_filters', 'verdict']].to_string(index=False))
print('\nContrasts holdout:')
print(cfin[['id', 'universe', 'rule', 'disc_edge', 'p_cons', 'hold_n_a', 'hold_n_b', 'hold_edge', 'hold_edge_a', 'hold_edge_b']].to_string(index=False))

# top holdout-confirmed list
conf = filters[filters['verdict'] == 'CONFIRMED']
summary = dict(
    holdout_n=len(u2h), holdout_dates=int(u2h['date'].nunique()), holdout_games=int(u2h['cluster_game'].nunique()),
    holdout_hit=float(u2h['hit'].mean()), holdout_price=float(u2h['price'].mean()),
    verdict_counts=filters['verdict'].value_counts().to_dict(),
    confirmed_ids=conf['id'].tolist(),
    disc_qualified=int(filters['disc_qualified'].sum()),
    frozen_sha256=sha_stored,
)
(D.WORK / 'holdout_summary.json').write_text(json.dumps(summary, indent=1, default=float))
fin.to_csv(D.WORK / 'final_ledger_filters.csv', index=False)
cfin.to_csv(D.WORK / 'final_ledger_contrasts.csv', index=False)
print('\nSeconds:', round(time.time() - T0, 1))
