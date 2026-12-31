#!/usr/bin/env python3
"""GB200-017-R2 NCAAB A_band_situations refill pass 2: one-pass frozen holdout scoring.

Loads frozen_rules.json (hash checked), scores each frozen rule ONCE on untouched
holdout rows dated >= 2026-12-28:
  U2 rules -> U2 holdout (real_distinct_legs is_holdout==1, 2026-12-29)
  U3 rules -> U3 holdout (holdout_priced_legs.parquet, 2026-12-28..29)
  U1 rules -> U3 holdout proxy (same market/side/price/line concepts)
  FS rules -> no holdout (INCONCLUSIVE)
Also runs red-team diagnostics (hit vs ask/mid/bid, leave-one-date-out, exclude Dec 2026,
and holdout scoring on both proxies) for R1 confirmed AVOID rules.
"""
import json, hashlib, time
import numpy as np
import pandas as pd
import r2_defs as D

T0 = time.time()
frozen = json.loads((D.WORK / 'frozen_rules.json').read_text())
sha_stored = frozen.pop('sha256')
js = json.dumps(frozen, sort_keys=True, separators=(',', ':'))
sha_now = hashlib.sha256(js.encode()).hexdigest()
assert sha_now == sha_stored, 'frozen_rules.json hash mismatch'
print('frozen hash verified:', sha_stored)

u2h = D.load_u2(holdout=True)
u3h = D.load_u3(holdout=True)
assert u2h['placed_date'].min() >= '2026-12-28', 'U2 holdout contaminated'
assert str(u3h['gd'].min()) >= '2026-12-28', 'U3 holdout contaminated'
print('U2 holdout', len(u2h), 'dates', u2h['date'].nunique(), 'games', u2h['cluster_game'].nunique(),
      'hit', round(float(u2h['hit'].mean()), 4), 'price', round(float(u2h['price'].mean()), 4))
print('U3 holdout', len(u3h), 'dates', u3h['gd'].nunique(), 'games', u3h['cluster_game'].nunique(),
      'hit', round(float(u3h['hit'].mean()), 4), 'ask', round(float(u3h['price'].mean()), 4))

M2H = D.u2_masks(u2h)
M3H = D.u3_masks(u3h)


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
    uni, key = sp['universe'], sp['key']
    if uni == 'U2':
        hs = edge_stats(u2h, M2H.get(key))
        hsrc = 'U2_holdout'
    elif uni == 'U3':
        hs = edge_stats(u3h, M3H.get(key))
        hsrc = 'U3_holdout'
    elif uni == 'U1':
        pk = D.U1_TO_U3H.get(key)
        if pk is None:
            hs = dict(n=0, hit=np.nan, price=np.nan, edge=np.nan, games=0, dates=0)
            hsrc = 'none'
        else:
            hs = edge_stats(u3h, M3H.get(pk))
            hsrc = 'U3_holdout_proxy'
    else:
        hs = dict(n=0, hit=np.nan, price=np.nan, edge=np.nan, games=0, dates=0)
        hsrc = 'none'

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
        id=sp['id'], row_type=rt, universe=uni, group=sp['group'], rule=sp['rule'],
        key=key, direction=sp['direction'],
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
    uni = c['universe']
    hdf, hm = (u3h, M3H) if uni == 'U3' else (u2h, M2H)
    sa = edge_stats(hdf, hm.get(c['a']))
    sb = edge_stats(hdf, hm.get(c['b']))
    he = sa['edge'] - sb['edge'] if (np.isfinite(sa['edge']) and np.isfinite(sb['edge'])) else np.nan
    crows.append(dict(
        id=c['id'], row_type='contrast', universe=uni, group='contrast', rule=c['rule'],
        key=f"{c['a']}-{c['b']}", direction='DIFF',
        disc_n=d.get('disc_n_a', np.nan), disc_hit=d.get('disc_hit', np.nan),
        disc_price=d.get('disc_price', np.nan), disc_edge=d.get('disc_edge', np.nan),
        p_cons=d.get('p_cons', np.nan),
        hold_source=('U3_holdout' if uni == 'U3' else 'U2_holdout'),
        hold_n=sa['n'], hold_hit=sa['hit'], hold_price=sa['price'], hold_edge=he,
        hold_edge_a=sa['edge'], hold_edge_b=sb['edge'], hold_n_a=sa['n'], hold_n_b=sb['n'],
        verdict='CONTRAST',
    ))
cfin = pd.DataFrame(crows)

out = pd.concat([fin, cfin], ignore_index=True)
out.to_csv(D.WORK / 'final_ledger.csv', index=False)
fin.to_csv(D.WORK / 'final_ledger_filters.csv', index=False)
cfin.to_csv(D.WORK / 'final_ledger_contrasts.csv', index=False)

filters = fin[fin['row_type'] == 'filter']
rt = fin[fin['row_type'] == 'redteam']
print('\nVerdict counts (filters, n=%d):' % len(filters))
print(filters['verdict'].value_counts().to_dict())
print('Discovery-qualified:', int(filters['disc_qualified'].sum()))

cols = ['id', 'universe', 'rule', 'disc_n', 'disc_hit', 'disc_price', 'disc_edge',
        'folds_same', 'folds_valid', 'hold_source', 'hold_n', 'hold_hit', 'hold_price',
        'hold_edge', 'verdict']
q = filters[filters['disc_qualified']].sort_values('p_cons')
print('\nDiscovery-qualified filters (frozen before holdout), sorted by p_cons:')
print(q[cols].to_string(index=False))
conf = filters[filters['verdict'] == 'CONFIRMED']
print('\nCONFIRMED filters (n=%d):' % len(conf))
print(conf[cols].to_string(index=False))
print('\nPositive-edge discovery-qualified filters:',
      int(((q['disc_edge'] > 0)).sum()), 'Negative-edge:', int(((q['disc_edge'] < 0)).sum()))
print('\nContrasts holdout:')
print(cfin[['id', 'universe', 'rule', 'disc_edge', 'p_cons', 'hold_n_a', 'hold_n_b',
            'hold_edge', 'hold_edge_a', 'hold_edge_b']].to_string(index=False))

# ---------------------------------------------------------------------------
# Red-team diagnostics on R1 confirmed AVOID rules
# ---------------------------------------------------------------------------
u1 = D.load_u1()
M1 = D.u1_masks(u1)
rt_rows = []
for sp in [s for s in frozen['variant_specs'] if s['row_type'] == 'redteam']:
    key = sp['key']
    m = M1.get(key)
    if m is None:
        continue
    m = np.asarray(m, dtype=bool)
    n = int(m.sum())
    rec = dict(id=sp['id'], rule=sp['rule'], n=n)
    if n == 0:
        rt_rows.append(rec)
        continue
    hit = u1['hit'].values[m].astype(float)
    ask = u1['ask'].values[m].astype(float)
    bid = u1['bid'].values[m].astype(float)
    mid = (ask + bid) / 2.0
    rec.update(hit=float(hit.mean()), ask=float(ask.mean()), bid=float(bid.mean()),
               mid=float(mid.mean()), edge_ask=float(hit.mean() - ask.mean()),
               edge_mid=float(hit.mean() - mid.mean()),
               edge_bid=float(hit.mean() - bid.mean()))
    # leave-one-date-out
    dates = np.asarray(u1['date'].values)[m]
    ud = pd.unique(dates)
    loo = []
    for dd in ud:
        sel = dates != dd
        if sel.sum() >= 5:
            loo.append(float(hit[sel].mean() - ask[sel].mean()))
    rec['loo_min'] = float(np.min(loo)) if loo else np.nan
    rec['loo_max'] = float(np.max(loo)) if loo else np.nan
    rec['loo_frac_neg'] = float(np.mean([x < 0 for x in loo])) if loo else np.nan
    # contribution of each date to total (hit-ask) sum
    per_date = []
    for dd in ud:
        sel = dates == dd
        per_date.append((dd, int(sel.sum()), float((hit[sel] - ask[sel]).sum())))
    total = sum(x[2] for x in per_date)
    top = max(per_date, key=lambda x: abs(x[2]))
    rec['top_date'] = str(top[0])
    rec['top_date_n'] = top[1]
    rec['top_date_share'] = float(abs(top[2]) / abs(total)) if total != 0 else np.nan
    rec['n_dates'] = int(len(ud))
    # exclude Dec 2026
    sel = np.array([pd.Timestamp(x).month != 12 or pd.Timestamp(x).year != 2026 for x in dates])
    if sel.sum() >= 5:
        rec['excl_dec26_n'] = int(sel.sum())
        rec['excl_dec26_edge'] = float(hit[sel].mean() - ask[sel].mean())
    # holdout proxies
    base_map = {
        'rt_sp_ge22_no': ('sp_ge22_no_h', 'u3'),
        'rt_sp_ge15_C': ('sp_ge15_C', 'u3'),
        'rt_sp_no_C': ('sp_no_C', 'u3'),
    }
    if key in base_map:
        pk, _ = base_map[key]
        h3 = D.u3_masks(u3h).get(pk)
        if h3 is not None:
            h3 = np.asarray(h3, dtype=bool)
            if h3.sum():
                rec['u3_hold_n'] = int(h3.sum())
                rec['u3_hold_hit'] = float(u3h['hit'].values[h3].mean())
                rec['u3_hold_ask'] = float(u3h['price'].values[h3].mean())
                rec['u3_hold_edge'] = float(rec['u3_hold_hit'] - rec['u3_hold_ask'])
    rt_rows.append(rec)

rtdf = pd.DataFrame(rt_rows)
rtdf.to_csv(D.WORK / 'redteam_analysis.csv', index=False)
print('\nRed-team diagnostics (U1 discovery accuracy vs ask / mid / bid + LOO):')
show = [c for c in ['id', 'n', 'hit', 'ask', 'edge_ask', 'edge_mid', 'edge_bid',
                    'loo_min', 'loo_max', 'loo_frac_neg', 'excl_dec26_n', 'excl_dec26_edge',
                    'u3_hold_n', 'u3_hold_edge'] if c in rtdf.columns]
print(rtdf[show].to_string(index=False))

summary = dict(
    holdout_u2=dict(n=len(u2h), dates=int(u2h['date'].nunique()), games=int(u2h['cluster_game'].nunique()),
                    hit=float(u2h['hit'].mean()), price=float(u2h['price'].mean())),
    holdout_u3=dict(n=len(u3h), dates=int(u3h['gd'].nunique()), games=int(u3h['cluster_game'].nunique()),
                    hit=float(u3h['hit'].mean()), ask=float(u3h['price'].mean())),
    verdict_counts=filters['verdict'].value_counts().to_dict(),
    confirmed_ids=conf['id'].tolist(),
    disc_qualified=int(filters['disc_qualified'].sum()),
    n_pos_qualified=int(((q['disc_edge'] > 0)).sum()),
    n_neg_qualified=int(((q['disc_edge'] < 0)).sum()),
    frozen_sha256=sha_stored,
)
(D.WORK / 'holdout_summary.json').write_text(json.dumps(summary, indent=1, default=float))
print('\nSeconds:', round(time.time() - T0, 1))
