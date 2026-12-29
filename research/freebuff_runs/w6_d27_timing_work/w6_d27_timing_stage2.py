#!/usr/bin/env python3
"""W6-D27 Stage 2: ladder consistency (monotonicity, adjacent gaps) and
safest-vs-best-value rung selection in the 85-95c band."""
import math, json
from pathlib import Path
import numpy as np, pandas as pd
from scipy import stats

ROOT = Path('/workspace/master-betting')
WORK = ROOT/'research/freebuff_runs/w6_d27_timing_work'
pd.set_option('display.width', 260); pd.set_option('display.max_rows', 300)

cols = ['win','snapshot_id','snapshot_ts_utc','game_key','sport','series','mktgrp','ladder_id',
        'ticker','ticker_prefix','side','line','player','ask','bid','spread','hit','roi',
        'slate_date','fee','result','minutes_to_tip']
raw = pd.read_parquet(WORK/'ladder_snapshots.parquet', columns=cols)
raw['line_f'] = pd.to_numeric(raw['line'], errors='coerce')
raw = raw[raw['line_f'].notna() & raw['ask'].notna() & raw['hit'].notna()].copy()
raw['split'] = np.where(raw['slate_date'] <= '2026-12-12', 'train', 'test')
print('ladder rows', len(raw), 'ladders', raw.ladder_id.nunique(), 'dates', raw.slate_date.nunique())

# dedupe exact duplicate rungs within snapshot+ladder+side+line (keep highest ask? keep first)
before = len(raw)
raw = raw.sort_values(['minutes_to_tip','ask']).drop_duplicates(
    subset=['win','snapshot_id','ladder_id','side','line_f'], keep='first').copy()
print('deduped duplicate rungs', before - len(raw), '->', len(raw))

def cluster_t(x, g):
    x = np.asarray(x, float); g = np.asarray(g); n = len(x)
    if n < 2: return float('nan'), 0
    m = x.mean()
    df = pd.DataFrame({'x': x, 'g': g})
    S = df.groupby('g')['x'].agg(['sum', 'count']); G = len(S)
    if G < 2: return float(m), G
    T = S['sum'] - S['count'] * m
    var = (G / (G - 1)) * float((T ** 2).sum()) / (n ** 2)
    se = math.sqrt(max(var, 1e-18))
    return float(m / se if se > 0 else float('nan')), G

def p_from_t(t, G):
    if t != t or G < 2 or t == 0: return 1.0
    return float(2 * stats.t.sf(abs(t), df=max(G - 1, 1)))

def eval_cell(x, name):
    if len(x) == 0: return None
    tr = x[x.split == 'train']; te = x[x.split == 'test']
    t_date, Gd = cluster_t(x.roi.values, x.slate_date.values)
    t_game, Gg = cluster_t(x.roi.values, x.game_key.values)
    t_te, Gdte = cluster_t(te.roi.values, te.slate_date.values) if len(te) >= 2 else (float('nan'), 0)
    return {
        'variant_id': name,
        'n': int(len(x)), 'games': int(x.game_key.nunique()), 'dates': int(x.slate_date.nunique()),
        'ask_mean': float(x.ask.mean()), 'bid_mean': float(x.bid.mean()), 'spread_mean': float(x.spread.mean()),
        'hit': float(x.hit.mean()), 'fee_mean': float(x.fee.mean()), 'roi': float(x.roi.mean()),
        'cluster_t_date': None if t_date != t_date else float(t_date),
        'cluster_t_game': None if t_game != t_game else float(t_game),
        'n_date_clusters': int(Gd), 'n_game_clusters': int(Gg),
        'p': float(p_from_t(t_date, Gd)),
        'train_n': int(len(tr)), 'train_hit': float(tr.hit.mean()) if len(tr) else None,
        'train_ask': float(tr.ask.mean()) if len(tr) else None,
        'train_roi': float(tr.roi.mean()) if len(tr) else None,
        'test_n': int(len(te)), 'test_hit': float(te.hit.mean()) if len(te) else None,
        'test_ask': float(te.ask.mean()) if len(te) else None,
        'test_roi': float(te.roi.mean()) if len(te) else None,
        'test_games': int(te.game_key.nunique()) if len(te) else 0,
        'test_dates': int(te.slate_date.nunique()) if len(te) else 0,
        'test_cluster_t_date': None if t_te != t_te else float(t_te),
        'test_n_date_clusters': int(Gdte),
    }

def band_of(a):
    if 0.85 <= a < 0.90: return '85-90'
    if 0.90 <= a <= 0.95: return '90-95'
    return None

pair_rows = []      # adjacent rung pair diagnostics (descriptive)
sel_rows = []       # selected rungs for rules
paired_rows = []    # safest vs best-value paired ROI deltas
n_ladders = 0

for (win, snap, lid, side), g in raw.groupby(['win','snapshot_id','ladder_id','side'], sort=False):
    g = g.sort_values('line_f')
    if len(g) < 2: continue
    n_ladders += 1
    sport = g['sport'].iloc[0]; series = g['series'].iloc[0]; mktgrp = g['mktgrp'].iloc[0]
    sport_mkt = f'{sport}|{mktgrp}'
    game_key = g['game_key'].iloc[0]; slate_date = g['slate_date'].iloc[0]; split = g['split'].iloc[0]
    # ordered safest -> least safe: YES safer = lower line; NO safer = higher line
    order = g.sort_values('line_f', ascending=(side == 'yes'))
    rs = order.to_dict('records')
    # --- descriptive adjacent pairs ---
    for i in range(len(rs) - 1):
        safe, uns = rs[i], rs[i+1]
        gap = float(safe['ask']) - float(uns['ask'])
        liquid_both = (safe['spread'] <= 0.05) and (uns['spread'] <= 0.05)
        b_safe = band_of(float(safe['ask'])); b_uns = band_of(float(uns['ask']))
        pair_rows.append({
            'win': win, 'sport': sport, 'mktgrp': mktgrp, 'sport_mkt': sport_mkt,
            'series': series, 'slate_date': slate_date, 'game_key': game_key,
            'safe_ask': float(safe['ask']), 'unsafe_ask': float(uns['ask']), 'gap': gap,
            'liquid_both': bool(liquid_both),
            'inversion': bool(gap < 0),
            'tiny_gap_1c': bool((0 <= gap <= 0.01)),
            'both_band': bool(b_safe and b_uns),
            'both_band_liquid': bool(b_safe and b_uns and liquid_both),
        })
    # --- eligible band rungs ---
    elig = order[(order['ask'] >= 0.85) & (order['ask'] <= 0.95) & (order['spread'] <= 0.05)]
    if len(elig) == 0:
        continue
    # safest eligible (first in safety order)
    safest = elig.iloc[0]
    b_safest = band_of(float(safest['ask']))
    sel_rows.append({**{k: safest[k] for k in ['ticker','ask','bid','spread','hit','roi','fee','game_key','slate_date','split','sport','series','mktgrp','win','snapshot_id','ladder_id','side','line_f']},
                     'rule': 'safest', 'band': b_safest, 'sport_mkt': sport_mkt, 'value_edge': np.nan, 'pair_gap': np.nan})
    # best-value via leave-one-out linear interpolation of side mid across other rungs
    lines = order['line_f'].values.astype(float)
    mids = ((order['bid'].values + order['ask'].values) / 2.0).astype(float)
    best_val = None; best_edge = -1e9
    if len(order) >= 3:
        for idx in range(len(order)):
            li = lines[idx]
            # require interior (rung on both sides in the full ladder)
            if not ((lines < li).any() and (lines > li).any()):
                continue
            row = order.iloc[idx]
            a = float(row['ask'])
            if not (0.85 <= a <= 0.95) or float(row['spread']) > 0.05:
                continue
            others = [j for j in range(len(order)) if j != idx]
            lo = max([j for j in others if lines[j] < li], key=lambda j: lines[j])
            hi = min([j for j in others if lines[j] > li], key=lambda j: lines[j])
            if lines[hi] == lines[lo]:
                continue
            p_loo = mids[lo] + (mids[hi] - mids[lo]) * (li - lines[lo]) / (lines[hi] - lines[lo])
            edge = float(p_loo - a)
            if edge > best_edge + 1e-12:
                best_edge = edge; best_val = (row, edge)
    if best_val is not None:
        row, edge = best_val
        sel_rows.append({**{k: row[k] for k in ['ticker','ask','bid','spread','hit','roi','fee','game_key','slate_date','split','sport','series','mktgrp','win','snapshot_id','ladder_id','side','line_f']},
                         'rule': 'bestval', 'band': band_of(float(row['ask'])), 'sport_mkt': sport_mkt, 'value_edge': edge, 'pair_gap': np.nan})
        if row['ticker'] != safest['ticker'] or row['side'] != safest['side']:
            paired_rows.append({
                'win': win, 'sport': sport, 'mktgrp': mktgrp, 'sport_mkt': sport_mkt,
                'game_key': game_key, 'slate_date': slate_date, 'split': split,
                'band_safest': b_safest, 'band_bestval': band_of(float(row['ask'])),
                'roi_safest': float(safest['roi']), 'roi_bestval': float(row['roi']),
                'delta_roi': float(safest['roi'] - row['roi']),
                'hit_safest': float(safest['hit']), 'hit_bestval': float(row['hit']),
                'edge_bestval': float(edge),
            })
    # --- anomaly rules: tiny gap / inversion pairs with both rungs in band and liquid ---
    pair_candidates_tiny = []; pair_candidates_inv = []
    for i in range(len(rs) - 1):
        safe, uns = rs[i], rs[i+1]
        a_s = float(safe['ask']); a_u = float(uns['ask'])
        if not (0.85 <= a_s <= 0.95 and 0.85 <= a_u <= 0.95): continue
        if safe['spread'] > 0.05 or uns['spread'] > 0.05: continue
        gap = a_s - a_u
        if gap < 0:
            pair_candidates_inv.append((gap, safe))
        elif gap <= 0.01:
            pair_candidates_tiny.append((gap, safe))
    if pair_candidates_tiny:
        # choose pair with smallest gap; tie -> safest rung (first in order)
        pair_candidates_tiny.sort(key=lambda t: (t[0], -t[1]['ask']))
        gap, safe = pair_candidates_tiny[0]
        sel_rows.append({**{k: safe[k] for k in ['ticker','ask','bid','spread','hit','roi','fee','game_key','slate_date','split','sport','series','mktgrp','win','snapshot_id','ladder_id','side','line_f']},
                         'rule': 'smallgap', 'band': band_of(float(safe['ask'])), 'sport_mkt': sport_mkt, 'value_edge': np.nan, 'pair_gap': gap})
    if pair_candidates_inv:
        pair_candidates_inv.sort(key=lambda t: (t[0], -t[1]['ask']))
        gap, safe = pair_candidates_inv[0]
        sel_rows.append({**{k: safe[k] for k in ['ticker','ask','bid','spread','hit','roi','fee','game_key','slate_date','split','sport','series','mktgrp','win','snapshot_id','ladder_id','side','line_f']},
                         'rule': 'inversion', 'band': band_of(float(safe['ask'])), 'sport_mkt': sport_mkt, 'value_edge': np.nan, 'pair_gap': gap})

pairs = pd.DataFrame(pair_rows)
print('\n=== Ladder snapshot pairs (descriptive) ===')
print('ladder-side snapshots', n_ladders, 'adjacent pairs', len(pairs))
print(pairs.groupby(['win']).agg(pairs=('gap','size'), inv=('inversion','sum'), tiny1c=('tiny_gap_1c','sum'),
      both_band=('both_band','sum'), both_band_liq=('both_band_liquid','sum')).to_string())
liq = pairs[pairs.liquid_both]
print('liquid pairs', len(liq), 'inversion rate', liq.inversion.mean().round(5), 'tiny<=1c rate', liq.tiny_gap_1c.mean().round(5))
print('gap quantiles (liquid):', liq.gap.quantile([0.001,0.01,0.05,0.1,0.25,0.5,0.75,0.9,0.99]).round(3).to_dict())
print('\n=== pair stats by sport_mkt (liquid, both-band) ===')
bb = pairs[pairs.both_band_liquid]
print(bb.groupby('sport_mkt').agg(pairs=('gap','size'), inv=('inversion','sum'), tiny=('tiny_gap_1c','sum'),
      mean_gap=('gap','mean'), median_gap=('gap','median')).round(4).to_string())
pairs.to_csv(WORK/'ladder_pair_stats.csv', index=False)

sel = pd.DataFrame(sel_rows)
print('\n=== selected rows per rule ===')
print(sel.groupby('rule').agg(n=('hit','size'), ladders=('ladder_id','nunique'), hit=('hit','mean'),
      ask=('ask','mean'), roi=('roi','mean')).round(4).to_string())
sel.to_csv(WORK/'ladder_selected_rows.csv', index=False)

# ---------------- rule evaluations ----------------
rows = []
for rule in ['safest','bestval']:
    x = sel[sel.rule == rule]
    for (sp_mkt, win, band), xx in x.groupby(['sport_mkt','win','band']):
        r = eval_cell(xx, f'R_{rule.upper()}|{sp_mkt}|{win}|{band}')
        if r:
            r.update({'family': f'R_{rule.upper()}', 'rule': rule, 'sport_mkt': sp_mkt,
                      'sport': sp_mkt.split('|')[0], 'mktgrp': sp_mkt.split('|')[1], 'win': win, 'band': band})
            rows.append(r)
for rule in ['smallgap','inversion']:
    x = sel[sel.rule == rule]
    for (sp, win, band), xx in x.groupby(['sport','win','band']):
        r = eval_cell(xx, f'R_{rule.upper()}|{sp}|{win}|{band}')
        if r:
            r.update({'family': f'R_{rule.upper()}', 'rule': rule, 'sport_mkt': sp,
                      'sport': sp, 'mktgrp': 'ALL', 'win': win, 'band': band})
            rows.append(r)

# paired safest - bestval delta
pairs_df = pd.DataFrame(paired_rows)
print('\n=== paired safest vs bestval ===')
print('paired ladders', len(pairs_df))
if len(pairs_df):
    print(pairs_df.groupby(['win']).agg(n=('delta_roi','size'), roi_safest=('roi_safest','mean'),
          roi_bestval=('roi_bestval','mean'), delta=('delta_roi','mean')).round(4).to_string())
    for (sp_mkt, win), xx in pairs_df.groupby(['sport_mkt','win']):
        t_d, Gd = cluster_t(xx.delta_roi.values, xx.slate_date.values)
        t_g, Gg = cluster_t(xx.delta_roi.values, xx.game_key.values)
        r = {
            'variant_id': f'R_CMP|{sp_mkt}|{win}', 'family': 'R_CMP', 'rule': 'safest_minus_bestval',
            'sport_mkt': sp_mkt, 'sport': sp_mkt.split('|')[0], 'mktgrp': sp_mkt.split('|')[1],
            'win': win, 'band': '85-95',
            'n': int(len(xx)), 'games': int(xx.game_key.nunique()), 'dates': int(xx.slate_date.nunique()),
            'delta': float(xx.delta_roi.mean()), 'roi_safest': float(xx.roi_safest.mean()),
            'roi_bestval': float(xx.roi_bestval.mean()),
            'cluster_t_date': None if t_d != t_d else float(t_d),
            'cluster_t_game': None if t_g != t_g else float(t_g),
            'n_date_clusters': int(Gd), 'p': float(p_from_t(t_d, Gd)),
            'train_n': int((xx.split == 'train').sum()), 'train_delta': float(xx[xx.split == 'train'].delta_roi.mean()) if (xx.split == 'train').any() else None,
            'test_n': int((xx.split == 'test').sum()), 'test_delta': float(xx[xx.split == 'test'].delta_roi.mean()) if (xx.split == 'test').any() else None,
        }
        rows.append(r)
    for win, xx in pairs_df.groupby('win'):
        t_d, Gd = cluster_t(xx.delta_roi.values, xx.slate_date.values)
        r = {
            'variant_id': f'R_CMP|ALL|{win}', 'family': 'R_CMP', 'rule': 'safest_minus_bestval',
            'sport_mkt': 'ALL', 'sport': 'ALL', 'mktgrp': 'ALL', 'win': win, 'band': '85-95',
            'n': int(len(xx)), 'games': int(xx.game_key.nunique()), 'dates': int(xx.slate_date.nunique()),
            'delta': float(xx.delta_roi.mean()), 'roi_safest': float(xx.roi_safest.mean()),
            'roi_bestval': float(xx.roi_bestval.mean()),
            'cluster_t_date': None if t_d != t_d else float(t_d),
            'n_date_clusters': int(Gd), 'p': float(p_from_t(t_d, Gd)),
            'train_n': int((xx.split == 'train').sum()), 'train_delta': float(xx[xx.split == 'train'].delta_roi.mean()) if (xx.split == 'train').any() else None,
            'test_n': int((xx.split == 'test').sum()), 'test_delta': float(xx[xx.split == 'test'].delta_roi.mean()) if (xx.split == 'test').any() else None,
        }
        rows.append(r)

ladder = pd.DataFrame(rows)
ladder.to_csv(WORK/'ladder_cells.csv', index=False)
print('\n=== ladder rule cells ===')
fcols = ['family','sport_mkt','win','band','n','games','dates','ask_mean','hit','roi','cluster_t_date','cluster_t_game','p','train_roi','test_n','test_roi','test_hit']
print(ladder[ladder.family != 'R_CMP'][fcols].sort_values(['family','sport_mkt','win','band']).round(4).to_string(index=False))
print('\n=== R_CMP cells ===')
if len(ladder[ladder.family == 'R_CMP']):
    print(ladder[ladder.family == 'R_CMP'][['sport_mkt','win','n','games','dates','roi_safest','roi_bestval','delta','cluster_t_date','cluster_t_game','p','train_delta','test_n','test_delta']].round(4).to_string(index=False))
