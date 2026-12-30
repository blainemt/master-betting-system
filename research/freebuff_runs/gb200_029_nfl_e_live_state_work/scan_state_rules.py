#!/usr/bin/env python3
"""GB200-029 NFL E_live_state: discovery scan of NFL live-state rules.

Discovery only (ET slate dates <= 2026-12-27, 32 games, 9 dates).
Holdout rows (ET dates >= 2026-12-28) are never read here for tuning.

Grid (pre-declared): period scope x clock threshold x lead margin threshold.
Scopes: Q1,Q2,Q3,Q4,Q4_OT,H1,H2 + GAME margin-only.
Conventions:
  period_clock = seconds remaining in the current quarter (Q1-Q4 900s; OT = OT clock remaining)
  rem_half     = seconds remaining in the 1st half (period<=2)
  reg_clock    = seconds remaining in regulation (period<=4; 0 in OT)
  abs_margin   = |score margin|; tied states are excluded from all variants.
Outcome: leader (side ahead in score) wins game (final incl. OT). hit=1 if leader wins.

Tests:
  H0_A (near-lock): leader-win <= 0.97. One-sided exact binomial on states +
     game-cluster and date-cluster one-sided normal tests; conservative p = max of 3.
  H0_B (80% band): leader-win <= 0.80. Same construction.
  BH q=0.10 within each family over all variants; Bonferroni alpha=0.10/m.

Freeze criteria (state_97 family):
  discovery state hit >= 0.97, discovery game-level first-entry hit >= 0.97,
  states >= 50, games >= 8, dates >= 5, BH q_097 <= 0.10,
  every fold with n>=10 has state hit >= 0.95, and every fold with games>=5 has
  game-level first-entry hit >= 0.90.
Freeze criteria (band_80_95 family):
  0.80 <= discovery state hit < 0.95, states>=50, games>=8, dates>=5, BH q_080<=0.10,
  every fold with n>=10 has state hit >= 0.80, every fold with games>=5 has
  game-level first-entry hit >= 0.70.
Representative frozen rules: per scope x representative margin, pick the broadest
clock window (largest T) that meets the family's freeze criteria (near-lock);
for the band family pick the eligible variant with the largest state n.
"""
import json, os, math
import numpy as np
import pandas as pd
from scipy.stats import binom, norm

HERE = os.path.dirname(os.path.abspath(__file__))
s = pd.read_parquet(f'{HERE}/panel_states.parquet')
s = s[(s['y'] >= 0) & (s['period'] >= 1)].copy()
disc = s[s['is_holdout'] == 0].copy().sort_values(['event_id', 'fetched_at']).reset_index(drop=True)
print('discovery state rows', len(disc), 'events', disc['event_id'].nunique(),
      'dates', disc['et_date'].nunique())

FOLDS = [
    ('F1', '2026-12-10', '2026-12-14'),
    ('F2', '2026-12-17', '2026-12-26'),
    ('F3', '2026-12-27', '2026-12-27'),
]

SCOPES = {
    'Q1':    lambda d: (d['period'] == 1, 'period_clock'),
    'Q2':    lambda d: (d['period'] == 2, 'period_clock'),
    'Q3':    lambda d: (d['period'] == 3, 'period_clock'),
    'Q4':    lambda d: (d['period'] == 4, 'period_clock'),
    'Q4_OT': lambda d: (d['period'] >= 4, 'period_clock'),
    'H1':    lambda d: (d['period'] <= 2, 'rem_half'),
    'H2':    lambda d: (d['period'] >= 3, 'reg_clock'),
}
QUARTER_SECS = [60, 120, 180, 240, 300, 420, 600, 900]
HALF_SECS = [60, 120, 180, 300, 420, 600, 900, 1200, 1800]
MARGINS = [1, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 20, 21, 24, 28]
REP_MARGIN_97 = [3, 4, 5, 7, 10, 14, 21]
REP_MARGIN_BAND = [1, 3, 4, 5, 7, 10, 14]


def cluster_p_mean(y, groups, thr):
    """One-sided cluster-robust p for mean(y - thr) > 0; normal approximation."""
    y = np.asarray(y, float)
    n = len(y)
    if n == 0:
        return 1.0
    edge = float(y.mean() - thr)
    gs = pd.Series(groups).values
    uniq = pd.unique(gs)
    G = len(uniq)
    if G < 2:
        return 1.0
    if edge <= 0:
        return 1.0
    dev = y - y.mean()
    sums = pd.Series(dev).groupby(gs).sum().values
    se = math.sqrt((G / (G - 1.0)) * float(np.sum(sums ** 2))) / n
    if se <= 0:
        return 0.0
    z = edge / se
    return float(1.0 - norm.cdf(z))


def eval_variant(sub, rule, params):
    n = len(sub)
    if n == 0:
        return None
    hits = int(sub['y'].sum())
    hit = hits / n
    first = sub.sort_values(['event_id', 'fetched_at']).groupby('event_id', sort=False).head(1)
    gn = len(first); ghits = int(first['y'].sum()); ghit = ghits / gn
    gdates = first['et_date'].nunique()
    folds = {}
    for fn, a, b in FOLDS:
        f = sub[(sub['et_date'] >= a) & (sub['et_date'] <= b)]
        ff = first[(first['et_date'] >= a) & (first['et_date'] <= b)]
        folds[fn] = dict(
            n=len(f), games=len(ff),
            hit=(round(float(f['y'].mean()), 6) if len(f) else None),
            game_hit=(round(float(ff['y'].mean()), 6) if len(ff) else None),
        )
    p_binom97 = float(binom.sf(hits - 1, n, 0.97)) if hits > 0 else 1.0
    p_g97 = cluster_p_mean(sub['y'].values, sub['event_id'].values, 0.97)
    p_d97 = cluster_p_mean(sub['y'].values, sub['et_date'].values, 0.97)
    p_cons97 = max(p_binom97, p_g97, p_d97)
    p_binom80 = float(binom.sf(hits - 1, n, 0.80)) if hits > 0 else 1.0
    p_g80 = cluster_p_mean(sub['y'].values, sub['event_id'].values, 0.80)
    p_d80 = cluster_p_mean(sub['y'].values, sub['et_date'].values, 0.80)
    p_cons80 = max(p_binom80, p_g80, p_d80)
    return dict(
        rule=rule, **params,
        n=n, hits=hits, hit=round(hit, 6),
        games=gn, game_hits=ghits, game_hit=round(ghit, 6), dates=gdates,
        p_binom97=p_binom97, p_game97=p_g97, p_date97=p_d97, p097=p_cons97,
        p_binom80=p_binom80, p_game80=p_g80, p_date80=p_d80, p080=p_cons80,
        folds=folds,
    )


rows = []
for sname, fn in SCOPES.items():
    pmask, clock_col = fn(disc)
    base = disc[pmask]
    secs = QUARTER_SECS if sname.startswith('Q') else HALF_SECS
    for M in MARGINS:
        mm = base[base['abs_margin'] >= M]
        for T in secs:
            sub = mm[mm[clock_col] <= T]
            v = eval_variant(sub, f'{sname}|margin>={M}|{clock_col}<={T}',
                             dict(scope=sname, margin_min=M, clock_col=clock_col, sec_max=T))
            if v is not None:
                rows.append(v)
# GAME margin-only variants
for M in MARGINS:
    sub = disc[disc['abs_margin'] >= M]
    v = eval_variant(sub, f'GAME|margin>={M}',
                     dict(scope='GAME', margin_min=M, clock_col=None, sec_max=None))
    if v is not None:
        rows.append(v)

res = pd.DataFrame(rows)
print('variants with n>0:', len(res))


def bh(pvals, alpha=0.10):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    order = np.argsort(p)
    q = np.empty(m)
    prev = 1.0
    for rank in range(m - 1, -1, -1):
        i = order[rank]
        val = p[i] * m / (rank + 1)
        prev = min(prev, val)
        q[i] = min(1.0, prev)
    return q <= alpha, q


rej97, q97 = bh(res['p097'].values, 0.10)
res['q097'] = q97
res['bh_pass97'] = rej97
res['bonf_pass97'] = res['p097'].values <= (0.10 / len(res))
rej80, q80 = bh(res['p080'].values, 0.10)
res['q080'] = q80
res['bh_pass80'] = rej80
res['bonf_pass80'] = res['p080'].values <= (0.10 / len(res))


def fold_ok_97(x):
    ok = True
    for fn, a, b in FOLDS:
        f = x['folds'].get(fn, {})
        if f.get('n', 0) >= 10 and (f.get('hit') is None or f['hit'] < 0.95):
            ok = False
        if f.get('games', 0) >= 5 and (f.get('game_hit') is None or f['game_hit'] < 0.90):
            ok = False
    return ok


def fold_ok_band(x):
    ok = True
    for fn, a, b in FOLDS:
        f = x['folds'].get(fn, {})
        if f.get('n', 0) >= 10 and (f.get('hit') is None or f['hit'] < 0.80):
            ok = False
        if f.get('games', 0) >= 5 and (f.get('game_hit') is None or f['game_hit'] < 0.70):
            ok = False
    return ok


elig97 = []
elig_band = []
for _, x in res.iterrows():
    d = x.to_dict()
    e97 = (x['hit'] >= 0.97 and x['game_hit'] >= 0.97 and x['n'] >= 50 and x['games'] >= 8
           and x['dates'] >= 5 and x['bh_pass97'] and fold_ok_97(d))
    eband = (0.80 <= x['hit'] < 0.95 and x['n'] >= 50 and x['games'] >= 8
             and x['dates'] >= 5 and x['bh_pass80'] and fold_ok_band(d))
    elig97.append(bool(e97))
    elig_band.append(bool(eband))
res['elig97'] = elig97
res['elig_band'] = elig_band

print('BH pass q097:', int(res['bh_pass97'].sum()), 'Bonferroni pass97:', int(res['bonf_pass97'].sum()))
print('BH pass q080:', int(res['bh_pass80'].sum()), 'Bonferroni pass80:', int(res['bonf_pass80'].sum()))
print('eligible near-lock (97%):', int(res['elig97'].sum()))
print('eligible 80-95 band:', int(res['elig_band'].sum()))

# representative frozen rules
frozen97 = []
for sname in ['Q4_OT', 'Q4', 'Q3', 'H2', 'H1', 'Q2', 'Q1']:
    for M in REP_MARGIN_97:
        sub = res[(res['scope'] == sname) & (res['margin_min'] == M) & (res['elig97'])]
        if len(sub):
            # broadest clock window
            best = sub.sort_values('sec_max', ascending=False).iloc[0]
            frozen97.append(dict(rule=best['rule'], scope=best['scope'], margin_min=int(best['margin_min']),
                                 sec_max=(None if pd.isna(best['sec_max']) else int(best['sec_max'])),
                                 clock_col=best['clock_col'],
                                 n=int(best['n']), hit=float(best['hit']),
                                 games=int(best['games']), game_hit=float(best['game_hit']),
                                 dates=int(best['dates']),
                                 p097=float(best['p097']), q097=float(best['q097']),
                                 folds=best['folds'], family='state_97'))

frozen_band = []
for sname in ['Q4_OT', 'Q4', 'Q3', 'H2', 'H1', 'Q2', 'Q1']:
    for M in REP_MARGIN_BAND:
        sub = res[(res['scope'] == sname) & (res['margin_min'] == M) & (res['elig_band'])]
        if len(sub):
            best = sub.sort_values(['n', 'sec_max'], ascending=[False, False]).iloc[0]
            frozen_band.append(dict(rule=best['rule'], scope=best['scope'], margin_min=int(best['margin_min']),
                                    sec_max=(None if pd.isna(best['sec_max']) else int(best['sec_max'])),
                                    clock_col=best['clock_col'],
                                    n=int(best['n']), hit=float(best['hit']),
                                    games=int(best['games']), game_hit=float(best['game_hit']),
                                    dates=int(best['dates']),
                                    p080=float(best['p080']), q080=float(best['q080']),
                                    folds=best['folds'], family='band_80_95'))

print('\nFrozen near-lock rules (97%+):')
for f in frozen97:
    print(f"{f['rule']:42s} n={f['n']:5d} hit={f['hit']:.4f} games={f['games']:2d} ghit={f['game_hit']:.4f} q97={f['q097']:.2g}")
print('\nFrozen band rules (80-95%):')
for f in frozen_band:
    print(f"{f['rule']:42s} n={f['n']:5d} hit={f['hit']:.4f} games={f['games']:2d} ghit={f['game_hit']:.4f} q80={f['q080']:.2g}")

os.makedirs(f'{HERE}/results', exist_ok=True)
res.to_json(f'{HERE}/results/state_rule_scan_discovery.json', orient='records')
with open(f'{HERE}/results/frozen_rules.json', 'w') as fh:
    json.dump({'created_for': 'GB200-029 NFL E_live_state',
               'frozen_before_holdout_scoring': True,
               'sport': 'NFL',
               'discovery_dates': '2026-12-10..2026-12-27 (9 ET dates)',
               'holdout_dates': '>=2026-12-28 (1 NFL game 2026-12-28)',
               'variant_count': int(len(res)),
               'criterion_97': 'hit>=0.97, game_hit>=0.97, n>=50, games>=8, dates>=5, BH q097<=0.10, fold state hit>=0.95 (n>=10), fold game hit>=0.90 (games>=5)',
               'criterion_band': '0.80<=hit<0.95, n>=50, games>=8, dates>=5, BH q080<=0.10, fold state hit>=0.80 (n>=10), fold game hit>=0.70 (games>=5)',
               'rules_97': frozen97, 'rules_band': frozen_band}, fh, indent=1, default=str)

# combined discovery ledger (every variant)
ledger = []
frozen97_rules = {f['rule'] for f in frozen97}
frozen_band_rules = {f['rule'] for f in frozen_band}
for _, x in res.iterrows():
    ledger.append(dict(
        variant_id='state::' + x['rule'], family='state_grid', sport='NFL',
        rule=x['rule'], scope=x['scope'], margin_min=int(x['margin_min']),
        clock_col=x['clock_col'], sec_max=(None if pd.isna(x['sec_max']) else int(x['sec_max'])),
        n=int(x['n']), hits=int(x['hits']), hit=float(x['hit']),
        games=int(x['games']), game_hit=float(x['game_hit']), dates=int(x['dates']),
        p097=float(x['p097']), q097=float(x['q097']),
        bh_pass97=bool(x['bh_pass97']), bonf_pass97=bool(x['bonf_pass97']),
        p080=float(x['p080']), q080=float(x['q080']),
        bh_pass80=bool(x['bh_pass80']), bonf_pass80=bool(x['bonf_pass80']),
        elig97=bool(x['elig97']), elig_band=bool(x['elig_band']),
        frozen_for_holdout=(x['rule'] in frozen97_rules or x['rule'] in frozen_band_rules),
        fold_detail=x['folds'],
    ))
with open(f'{HERE}/results/gb200_029_variant_ledger.jsonl', 'w') as f:
    for r in ledger:
        f.write(json.dumps(r, default=str) + '\n')
print('\nsaved', len(res), 'variants, frozen_97=', len(frozen97), 'frozen_band=', len(frozen_band))
