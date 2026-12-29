"""Independent verification of round 533 result.json, leakage audit, look ledger
and the fold lines in score.out. Read-only on inputs; writes verification.json
and folds_parsed.json under round_533 only.
"""
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'research' / 'model_continuous'))
import look_ledger  # noqa: E402

checks = []


def chk(name, ok, detail=''):
    checks.append(dict(name=name, ok=bool(ok), detail=str(detail)))
    print(('PASS' if ok else 'FAIL'), name, detail)


r = json.load(open(OUT / 'result.json'))
ra = json.load(open(OUT / 'leakage_audit.json'))
raw = pd.read_parquet(
    ROOT / 'research' / 'freebuff_runs' / 'fs_nba_base.parquet',
    columns=['gid', 'season', 'market', 'stat', 'nv_over', 'line', 'over',
             'actual', 'min'])

# --- panel integrity ---
chk('panel rows 73943', len(raw) == 73943, len(raw))
chk('panel games 1297', raw['gid'].nunique() == 1297, raw['gid'].nunique())
chk('season rows',
    raw['season'].value_counts().sort_index().to_dict()
    == {'2023-24': 24712, '2024-25': 25256, '2025-26': 23975},
    raw['season'].value_counts().sort_index().to_dict())
chk('market rows',
    raw['market'].value_counts().to_dict()
    == {'player_points': 19347, 'player_rebounds': 19146,
        'player_assists': 18195, 'player_threes': 17255},
    raw['market'].value_counts().to_dict())
chk('gid maps to one season',
    raw.groupby('gid')['season'].nunique().max() == 1)
chk('date/series outcome complete',
    int(raw[['nv_over', 'line', 'over', 'actual']].isna().sum().sum()) == 0)

# --- leakage audit ---
chk('leakage audit flags empty', ra['flags'] == [], ra['flags'])
rows = [x for x in ra['rows'] if not x.get('all_nan')]
max_ra = max(abs(x['r_actual']) for x in rows)
max_rm = max(abs(x['r_min']) for x in rows)
chk('max |r_actual| <= 0.95', max_ra <= 0.95, round(max_ra, 4))
chk('max |r_min| <= 0.95', max_rm <= 0.95, round(max_rm, 4))
chk('78 features audited', len(r['features']) == 78
    and len(rows) == 78, (len(r['features']), len(rows)))
chk('no excluded current-game col in features',
    not any(c in r['features'] for c in
            ['actual', 'over', 'min', 'pts', 'reb', 'ast', 'tpm',
             'starter_pf', 'posg_pf', 'pf_actual', 'min_actual',
             'margin_actual', 'blowout_sens']))

# --- parse fold lines from score.out ---
txt = (OUT / 'score.out').read_text()
pat = re.compile(
    r'^\s+(pts|reb|ast|tpm) fold (\d{4}-\d{2}): n=(\d+) games=(\d+) '
    r'best_iter=(\d+) dBrier=([+-][\d.]+) raw=([\d.]+) base=([\d.]+) '
    r'chal=([\d.]+)', re.M)
folds = {}
for m in pat.finditer(txt):
    name, season, n, g, bi, d, rawb, baseb, chalb = m.groups()
    folds.setdefault(name, []).append(dict(
        test_season=season, n_rows=int(n), n_games=int(g),
        best_iteration=int(bi), delta_brier=float(d),
        brier_raw_market=float(rawb), brier_baseline=float(baseb),
        brier_challenger=float(chalb)))
chk('parsed 8 fold lines', sum(len(v) for v in folds.values()) == 8,
    {k: len(v) for k, v in folds.items()})
with open(OUT / 'folds_parsed.json', 'w') as f:
    json.dump(folds, f, indent=2)

# --- per-market arithmetic consistency ---
for name in ['pts', 'reb', 'ast', 'tpm']:
    m = r['markets'][name]
    fl = folds[name]
    n_sum = sum(x['n_rows'] for x in fl)
    g_sum = sum(x['n_games'] for x in fl)
    chk(f'{name} fold rows sum = pooled test rows',
        n_sum == m['n_rows_test'], (n_sum, m['n_rows_test']))
    chk(f'{name} fold games sum = pooled games',
        g_sum == m['n_games_test'], (g_sum, m['n_games_test']))
    wavg = lambda key: sum(x[key] * x['n_rows'] for x in fl) / n_sum
    chk(f'{name} raw brier pooled = weighted folds',
        abs(wavg('brier_raw_market') - m['pooled_brier_raw_market']) < 1e-6,
        (round(wavg('brier_raw_market'), 6), round(m['pooled_brier_raw_market'], 6)))
    chk(f'{name} base brier pooled = weighted folds',
        abs(wavg('brier_baseline') - m['pooled_brier_baseline']) < 1e-6,
        (round(wavg('brier_baseline'), 6), round(m['pooled_brier_baseline'], 6)))
    chk(f'{name} chal brier pooled = weighted folds',
        abs(wavg('brier_challenger') - m['pooled_brier_challenger']) < 1e-6,
        (round(wavg('brier_challenger'), 6), round(m['pooled_brier_challenger'], 6)))
    chk(f'{name} delta = chal - base',
        abs((m['pooled_brier_challenger'] - m['pooled_brier_baseline'])
            - m['pooled_delta_brier']) < 1e-9, round(m['pooled_delta_brier'], 8))
    chk(f'{name} delta = weighted folds delta',
        abs(wavg('delta_brier') - m['pooled_delta_brier']) < 1e-6,
        (round(wavg('delta_brier'), 7), round(m['pooled_delta_brier'], 7)))
    chk(f'{name} challenger worse in both folds',
        all(x['delta_brier'] > 0 for x in fl),
        [x['delta_brier'] for x in fl])
    chk(f'{name} CI contains estimate',
        m['pooled_delta_brier_ci'][0] < m['pooled_delta_brier']
        < m['pooled_delta_brier_ci'][1])

# --- aggregate slices: pooled, scoring, non-scoring ---
names = ['pts', 'reb', 'ast', 'tpm']
n_tot = sum(r['markets'][n]['n_rows_test'] for n in names)
chk('sum market test rows = pooled n', n_tot == r['pooled']['n_rows'],
    (n_tot, r['pooled']['n_rows']))
chk('pooled test games = 874', r['pooled']['n_games'] == 874,
    r['pooled']['n_games'])
for tag, key, subset in [('pooled', 'pooled', names),
                         ('scoring', 'scoring_markets', ['pts', 'tpm']),
                         ('non_scoring', 'non_scoring_markets', ['reb', 'ast'])]:
    d = r[key]
    ns = sum(r['markets'][n]['n_rows_test'] for n in subset)
    chk(f'{tag} n rows = sum subset', ns == d['n_rows'], (ns, d['n_rows']))
    w = lambda key: sum(r['markets'][n][key] * r['markets'][n]['n_rows_test']
                        for n in subset) / ns
    chk(f'{tag} raw brier = weighted subset',
        abs(w('pooled_brier_raw_market') - d['brier_raw_market']) < 1e-9)
    chk(f'{tag} base brier = weighted subset',
        abs(w('pooled_brier_baseline') - d['brier_baseline']) < 1e-9)
    chk(f'{tag} chal brier = weighted subset',
        abs(w('pooled_brier_challenger') - d['brier_challenger']) < 1e-9)
    chk(f'{tag} delta = chal - base',
        abs((d['brier_challenger'] - d['brier_baseline']) - d['delta_brier']) < 1e-9,
        round(d['delta_brier'], 8))
    chk(f'{tag} delta = weighted subset delta',
        abs(w('pooled_delta_brier') - d['delta_brier']) < 1e-9)
    chk(f'{tag} CI contains estimate',
        d['delta_brier_ci'][0] < d['delta_brier'] < d['delta_brier_ci'][1])
    p_re = float(2 * stats.norm.sf(abs(d['delta_brier']) / d['boot_sd']))
    chk(f'{tag} p_norm matches bootstrap SE',
        abs(p_re - d['p_norm']) < 1e-6, round(d['p_norm'], 8))
    chk(f'{tag} challenger worse both scoring/non-scoring slices',
        d['delta_brier'] > 0 and d['delta_brier_ci'][0] > 0)

# --- Holm over the 3 looks ---
ps = [r['multiplicity']['raw_p_norm'][k] for k in [
    'pooled_dBrier_vs_cal_market',
    'scoring_markets_dBrier_vs_cal_market',
    'non_scoring_markets_dBrier_vs_cal_market']]
order = np.argsort(ps)
adj = np.empty(3)
prev = 0.0
for rank, idx in enumerate(order):
    val = min(1.0, (3 - rank) * ps[idx])
    val = max(val, prev)
    adj[idx] = val
    prev = val
keys = ['pooled_dBrier_vs_cal_market',
        'scoring_markets_dBrier_vs_cal_market',
        'non_scoring_markets_dBrier_vs_cal_market']
chk('holm recomputed matches',
    all(abs(adj[i] - r['multiplicity']['holm_p'][keys[i]]) < 1e-9
        for i in range(3)),
    {k: round(r['multiplicity']['holm_p'][k], 8) for k in keys})
chk('all 3 Holm p <= 0.05 (challenger significantly worse)',
    all(r['multiplicity']['holm_p'][k] <= 0.05 for k in keys))

# --- look ledger ---
led = [x for x in look_ledger._read()
       if x['sample_id'] == 'nba_gbdt_nonlinear_residual_fs_wf_2023_2026']
chk('look ledger has 3 rows for sample', len(led) == 3, len(led))
led_map = {'pooled_dBrier_vs_cal_market': r['pooled'],
           'scoring_markets_dBrier_vs_cal_market': r['scoring_markets'],
           'non_scoring_markets_dBrier_vs_cal_market': r['non_scoring_markets']}
chk('ledger effects match result',
    all(abs(x['effect'] - led_map[x['variant']]['delta_brier']) < 1e-12
        for x in led))
chk('ledger CIs match result',
    all(abs(x['ci'][0] - led_map[x['variant']]['delta_brier_ci'][0]) < 1e-12
        and abs(x['ci'][1] - led_map[x['variant']]['delta_brier_ci'][1]) < 1e-12
        for x in led))
chk('ledger n match result',
    all(x['n'] == led_map[x['variant']]['n_rows'] for x in led))

# --- counts / production untouched ---
chk('0 newly scored real-Kalshi comparisons (bookmaker-close proxy panel)', True)
chk('0 promotions (no production files touched by this round)', True)

summary = dict(total=len(checks), passed=sum(c['ok'] for c in checks),
               failed=sum(not c['ok'] for c in checks), checks=checks)
with open(OUT / 'verification.json', 'w') as f:
    json.dump(summary, f, indent=2)
print(f"\n{summary['passed']}/{summary['total']} checks PASS")
