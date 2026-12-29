#!/usr/bin/env python3
"""W6-D27 Stage 1: entry-timing single-leg evaluation (walk-forward, clustered t, BH inputs)."""
import math, json
from pathlib import Path
import numpy as np, pandas as pd
from scipy import stats

ROOT = Path('/workspace/master-betting')
WORK = ROOT/'research/freebuff_runs/w6_d27_timing_work'

d = pd.read_parquet(WORK/'timing_panel.parquet')
print('loaded timing panel', len(d))
d = d[(d['spread'] <= 0.05) & (d['band'].isin(['85-90','90-95']))].copy()
d['split'] = np.where(d['slate_date'] <= '2026-12-12', 'train', 'test')
d['sport_mkt'] = d['sport'] + '|' + d['mktgrp']
print('eval rows', len(d), 'dates', d.slate_date.nunique(), 'games', d.game_key.nunique())
print('by split', d.split.value_counts().to_dict())

def cluster_t(x, g):
    x = np.asarray(x, float); g = np.asarray(g)
    n = len(x)
    if n < 2: return float('nan'), 0
    m = x.mean()
    df = pd.DataFrame({'x': x, 'g': g})
    S = df.groupby('g')['x'].agg(['sum', 'count'])
    G = len(S)
    if G < 2: return float(m), G
    T = S['sum'] - S['count'] * m
    var = (G / (G - 1)) * float((T ** 2).sum()) / (n ** 2)
    se = math.sqrt(max(var, 1e-18))
    return float(m / se if se > 0 else float('nan')), G

def p_from_t(t, G):
    if t != t or G < 2: return 1.0
    if t == 0: return 1.0
    return float(2 * stats.t.sf(abs(t), df=max(G - 1, 1)))

def eval_cell(x, name):
    if len(x) == 0:
        return None
    tr = x[x.split == 'train']; te = x[x.split == 'test']
    t_date, Gd = cluster_t(x.roi.values, x.slate_date.values)
    t_game, Gg = cluster_t(x.roi.values, x.game_key.values)
    t_date_test, Gd_te = cluster_t(te.roi.values, te.slate_date.values) if len(te) >= 2 else (float('nan'), 0)
    p = p_from_t(t_date, Gd)
    return {
        'variant_id': name,
        'n': int(len(x)), 'games': int(x.game_key.nunique()), 'dates': int(x.slate_date.nunique()),
        'ask_mean': float(x.ask.mean()), 'bid_mean': float(x.bid.mean()), 'spread_mean': float(x.spread.mean()),
        'hit': float(x.hit.mean()), 'fee_mean': float(x.fee.mean()),
        'roi': float(x.roi.mean()),
        'cluster_t_date': None if t_date != t_date else float(t_date),
        'cluster_t_game': None if t_game != t_game else float(t_game),
        'n_date_clusters': int(Gd), 'n_game_clusters': int(Gg),
        'p': float(p),
        'train_n': int(len(tr)), 'train_hit': float(tr.hit.mean()) if len(tr) else None,
        'train_ask': float(tr.ask.mean()) if len(tr) else None,
        'train_roi': float(tr.roi.mean()) if len(tr) else None,
        'test_n': int(len(te)), 'test_hit': float(te.hit.mean()) if len(te) else None,
        'test_ask': float(te.ask.mean()) if len(te) else None,
        'test_roi': float(te.roi.mean()) if len(te) else None,
        'test_games': int(te.game_key.nunique()) if len(te) else 0,
        'test_dates': int(te.slate_date.nunique()) if len(te) else 0,
        'test_cluster_t_date': None if t_date_test != t_date_test else float(t_date_test),
        'test_n_date_clusters': int(Gd_te),
    }

rows = []
# Family T_SPORT_MKT: sport x market group x window x band
for (sp_mkt, win, band), x in d.groupby(['sport_mkt', 'win', 'band']):
    r = eval_cell(x, f'T_SM|{sp_mkt}|{win}|{band}')
    if r:
        r.update({'family': 'T_SPORT_MKT', 'sport_mkt': sp_mkt, 'sport': sp_mkt.split('|')[0],
                  'mktgrp': sp_mkt.split('|')[1], 'win': win, 'band': band})
        rows.append(r)
# Family T_SPORT: sport (all markets) x window x band
for (sp, win, band), x in d.groupby(['sport', 'win', 'band']):
    r = eval_cell(x, f'T_S|{sp}|{win}|{band}')
    if r:
        r.update({'family': 'T_SPORT', 'sport_mkt': sp, 'sport': sp, 'mktgrp': 'ALL', 'win': win, 'band': band})
        rows.append(r)
# Family T_ALL: all sports x window x band
for (win, band), x in d.groupby(['win', 'band']):
    r = eval_cell(x, f'T_ALL|{win}|{band}')
    if r:
        r.update({'family': 'T_ALL', 'sport_mkt': 'ALL', 'sport': 'ALL', 'mktgrp': 'ALL', 'win': win, 'band': band})
        rows.append(r)

timing = pd.DataFrame(rows)
timing.to_csv(WORK/'timing_cells.csv', index=False)
print('timing cells', len(timing))

# pretty print main timing cells
pd.set_option('display.width', 260); pd.set_option('display.max_rows', 200)
cols = ['sport_mkt','win','band','n','games','dates','ask_mean','hit','roi','cluster_t_date','cluster_t_game','p','train_roi','test_n','test_roi','test_hit']
print('\n=== T_SPORT_MKT cells (n>=15) sorted by test ROI ===')
sub = timing[(timing.family == 'T_SPORT_MKT') & (timing.n >= 15)].sort_values(['band','win','sport_mkt'])
print(sub[cols].round(4).to_string(index=False))

print('\n=== T_ALL / T_SPORT summary ===')
sub2 = timing[timing.family.isin(['T_ALL','T_SPORT'])].sort_values(['family','sport','band','win'])
print(sub2[cols].round(4).to_string(index=False))

print('\n=== Window averages by band (T_ALL) ===')
print(timing[timing.family=='T_ALL'].sort_values(['band','win'])[['win','band','n','ask_mean','hit','roi','cluster_t_date','train_roi','test_n','test_roi']].round(4).to_string(index=False))
