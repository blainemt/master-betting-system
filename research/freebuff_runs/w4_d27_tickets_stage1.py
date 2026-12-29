#!/usr/bin/env python3
"""W4-D27 stage 1: chronological cell evaluation, train-only leg selection, negative-correlation
bucket matrix (train dates only), and compact ticket pool export for Agent37.
Read-only inputs; outputs inside research/freebuff_runs/.
"""
import json, math, numpy as np, pandas as pd
from pathlib import Path

ROOT = Path('/workspace/master-betting')
RUNS = ROOT / 'research/freebuff_runs'
WORK = RUNS / 'w4_d27_tickets_work'
CUTOFF = '2026-12-26'

def fee_vec(p):
    p = np.clip(np.asarray(p, float), 0, 1)
    return np.ceil(0.07 * p * (1 - p) * 100 - 1e-12) / 100.0

def cluster_t(x, groups):
    x = np.asarray(x, float); g = np.asarray(groups)
    n = len(x)
    if n < 2:
        return np.nan, 0
    m = x.mean()
    d = pd.DataFrame({'x': x, 'g': g})
    S = d.groupby('g')['x'].agg(['sum', 'count'])
    G = len(S)
    if G < 2:
        return np.nan, G
    T = S['sum'] - S['count'] * m
    var = (G / (G - 1)) * float((T ** 2).sum()) / (n ** 2)
    se = math.sqrt(max(var, 1e-18))
    return float(m / se if se > 0 else np.nan), G

def cell_stats(g):
    fee = fee_vec(g['ask'].values)
    roi = (g['hit'].values - g['ask'].values - fee) / g['ask'].values
    t_date, G_date = cluster_t(roi, g['slate_date'].values)
    t_game, G_game = cluster_t(roi, g['game_key'].astype(str).values)
    return dict(n=int(len(g)), games=int(g['game_key'].nunique()), dates=int(g['slate_date'].nunique()),
                ask=float(g['ask'].mean()), hit=float(g['hit'].mean()),
                roi=float(roi.mean()), cluster_t_date=float(t_date) if t_date == t_date else None,
                cluster_t_game=float(t_game) if t_game == t_game else None)

def main():
    d = pd.read_parquet(WORK / 'f3_panel.parquet')
    d = d[d['slate_date'] <= CUTOFF].copy()
    d['spread'] = pd.to_numeric(d['spread'], errors='coerce')
    d['ask'] = pd.to_numeric(d['ask'], errors='coerce')
    d['hit'] = pd.to_numeric(d['hit'], errors='coerce').astype(int)
    d = d[(d['spread'] <= 0.05) & (d['ask'] > 0.85) & (d['ask'] <= 0.99)].copy()
    d['band'] = pd.cut(d['ask'], [0.85, 0.90, 0.96, 0.99], labels=['85-90', '90-96', '96-99']).astype(str)
    d['split'] = np.where(d['slate_date'] <= '2026-12-12', 'train', 'test')
    d['fee'] = fee_vec(d['ask'])
    d['roi'] = (d['hit'] - d['ask'] - d['fee']) / d['ask']
    d['side'] = d['side'].astype(str).str.lower()
    d['bucket'] = d[['sport', 'series', 'side', 'band']].astype(str).agg('|'.join, axis=1)
    print('band pool rows', len(d), 'dates', d.slate_date.nunique(), 'train/test',
          d.groupby('split').size().to_dict())

    # ---------- predeclared cell family: sport x series x side x ask band ----------
    cells = []
    for split in ['train', 'test', 'all']:
        sub = d if split == 'all' else d[d['split'] == split]
        for key, g in sub.groupby(['sport', 'series', 'side', 'band']):
            st = cell_stats(g)
            cells.append(dict(split=split, sport=key[0], series=key[1], side=key[2], band=key[3], **st))
    cells = pd.DataFrame(cells)
    tr_cells = cells[cells.split == 'train'].copy()
    te_map = cells[cells.split == 'test'].set_index(['sport', 'series', 'side', 'band']).to_dict('index')
    all_map = cells[cells.split == 'all'].set_index(['sport', 'series', 'side', 'band']).to_dict('index')
    # attach test stats to train cells
    tr_cells['test_n'] = [te_map.get((r.sport, r.series, r.side, r.band), {}).get('n', 0) for r in tr_cells.itertuples()]
    tr_cells['test_roi'] = [te_map.get((r.sport, r.series, r.side, r.band), {}).get('roi', np.nan) for r in tr_cells.itertuples()]
    tr_cells['test_hit'] = [te_map.get((r.sport, r.series, r.side, r.band), {}).get('hit', np.nan) for r in tr_cells.itertuples()]
    tr_cells['test_ask'] = [te_map.get((r.sport, r.series, r.side, r.band), {}).get('ask', np.nan) for r in tr_cells.itertuples()]
    tr_cells['all_n'] = [all_map.get((r.sport, r.series, r.side, r.band), {}).get('n', 0) for r in tr_cells.itertuples()]
    tr_cells['all_roi'] = [all_map.get((r.sport, r.series, r.side, r.band), {}).get('roi', np.nan) for r in tr_cells.itertuples()]

    def select_set(rows, min_n=25, bands=None):
        x = rows[(rows.n >= min_n) & (rows.roi > 0)].copy()
        if bands is not None:
            x = x[x.band.isin(bands)]
        return set(map(tuple, x[['sport', 'series', 'side', 'band']].values))

    pos85 = select_set(tr_cells)
    pos90 = select_set(tr_cells, bands=['90-96', '96-99'])
    print('train-positive cells: 85+', len(pos85), '90+', len(pos90))
    print('selected 85+ cells:')
    print(tr_cells[[tuple(x) in pos85 for x in tr_cells[['sport', 'series', 'side', 'band']].values]][
        ['sport', 'series', 'side', 'band', 'n', 'ask', 'hit', 'roi', 'test_n', 'test_roi']].round(4).to_string(index=False))

    # ---------- build test pools ----------
    te = d[d.split == 'test'].copy()
    def in_set(df, s):
        return np.array([tuple(x) in s for x in df[['sport', 'series', 'side', 'band']].values])

    pool_specs = {}
    def add_pool(name, mask, construction='random', base=None):
        sub = te[mask].copy()
        if len(sub) == 0:
            print('WARN empty pool', name); return
        sub['pool'] = name
        sub['split'] = 'test'
        sub['source'] = 'f3_kalshi'
        sub['construction'] = construction
        sub['base_pool'] = base or name
        pool_specs[name] = sub
        print(f'pool {name}: legs={len(sub)} games={sub.game_key.nunique()} dates={sub.slate_date.nunique()} '
              f'ask={sub.ask.mean():.4f} hit={sub.hit.mean():.4f} roi={(sub.hit-sub.ask-sub.fee).mean()/sub.ask.mean():.4f}')

    add_pool('unfilt_85', np.ones(len(te), bool))
    add_pool('unfilt_90', (te['ask'] > 0.90).values)
    add_pool('unfilt_85_cap96', (te['ask'] <= 0.96).values)
    add_pool('unfilt_90_cap96', ((te['ask'] > 0.90) & (te['ask'] <= 0.96)).values)
    m85 = in_set(te, pos85)
    m90 = in_set(te, pos90)
    add_pool('trainpos_85', m85, base='trainpos_85')
    add_pool('trainpos_90', m90, base='trainpos_90')
    add_pool('negcorr_trainpos_85', m85, construction='negcorr', base='trainpos_85')
    add_pool('negcorr_trainpos_90', m90, construction='negcorr', base='trainpos_90')
    pools = pd.concat(pool_specs.values(), ignore_index=True)

    # pool-level test stats for compact report
    pool_meta = []
    for name, sub in pool_specs.items():
        st = dict(pool=name, construction=sub['construction'].iloc[0], base_pool=sub['base_pool'].iloc[0],
                  source='f3_kalshi', **{k: v for k, v in cell_stats(sub).items()})
        st['sports'] = sub['sport'].value_counts().to_dict()
        st['bands'] = sub['band'].value_counts().to_dict()
        st['min_games_per_date'] = int(sub.groupby('slate_date')['game_key'].nunique().min())
        pool_meta.append(st)

    # ---------- negative-correlation bucket matrix (train dates ONLY) ----------
    tr = d[d.split == 'train'].copy()
    tr['resid'] = tr['hit'] - tr['ask']
    piv = tr.groupby(['bucket', 'slate_date']).agg(n=('resid', 'size'), m=('resid', 'mean')).reset_index()
    bs = piv[piv.n >= 5].groupby('bucket').agg(dates=('slate_date', 'nunique'), legs=('n', 'sum'))
    keep = bs[bs.dates >= 6].index.tolist()
    mat = piv[piv.bucket.isin(keep)].pivot(index='slate_date', columns='bucket', values='m')
    # require >=6 non-null dates; pairwise correlation on available dates
    corr = mat.corr(min_periods=6)
    corr = corr.fillna(0.0).copy()
    # add diagonal 1
    for i in range(len(corr)):
        corr.iat[i, i] = 1.0
    corr.to_csv(WORK / 'bucket_corr.csv')
    print('\nnegative-correlation buckets kept:', len(corr), 'min/median/max offdiag:',
          round(float(corr.values[np.triu_indices(len(corr), 1)].min()), 3),
          round(float(np.median(corr.values[np.triu_indices(len(corr), 1)])), 3),
          round(float(corr.values[np.triu_indices(len(corr), 1)].max()), 3))

    # save pools (test only) for Agent37
    keep_cols = ['pool', 'split', 'source', 'construction', 'base_pool', 'sport', 'series', 'side', 'band',
                 'bucket', 'slate_date', 'game_key', 'ticker', 'entity', 'ask', 'hit']
    pools[keep_cols].to_csv(WORK / 'ticket_pools.csv', index=False)
    print('saved ticket_pools.csv rows', len(pools), 'size_kb', round((WORK / 'ticket_pools.csv').stat().st_size / 1024, 1))

    out = {
        'study': 'FBQ-W4-SMALL-TICKETS-RFQ',
        'cutoff': CUTOFF,
        'split_cut': '2026-12-12',
        'rows_used': int(len(d)),
        'train_rows': int((d.split == 'train').sum()),
        'test_rows': int((d.split == 'test').sum()),
        'train_dates': sorted(d[d.split == 'train'].slate_date.unique().tolist()),
        'test_dates': sorted(d[d.split == 'test'].slate_date.unique().tolist()),
        'bands': {'85-90': int((d.band == '85-90').sum()), '90-96': int((d.band == '90-96').sum()),
                  '96-99': int((d.band == '96-99').sum())},
        'cells': cells.to_dict('records'),
        'train_cells_selected_85': sorted([list(x) for x in pos85]),
        'train_cells_selected_90': sorted([list(x) for x in pos90]),
        'pool_meta': pool_meta,
        'corr_summary': {'n_buckets': int(len(corr)), 'buckets': corr.columns.tolist(),
                         'min_offdiag': float(corr.values[np.triu_indices(len(corr), 1)].min()),
                         'median_offdiag': float(np.median(corr.values[np.triu_indices(len(corr), 1)])),
                         'max_offdiag': float(corr.values[np.triu_indices(len(corr), 1)].max())},
    }
    json.dump(out, open(WORK / 'stage1_output.json', 'w'), default=str, indent=1)
    print('saved stage1_output.json')

if __name__ == '__main__':
    main()
