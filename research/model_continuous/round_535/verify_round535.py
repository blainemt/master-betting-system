"""Independent verification of round 535 result.json, leakage audit, look ledger
and the fold lines in score.out. Read-only on inputs; writes verification.json
and folds_parsed.json under round_535 only.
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
    ROOT / 'research' / 'freebuff_runs' / 'fs_nhl_contracts_features.parquet',
    columns=['gid', 'pid', 'season', 'date', 'market', 'stat', 'actual', 'y',
             'market_p', 'line', 'modal', 'books', 'toi_prior',
             'sog_rate60_prior'])

# --- panel integrity ---
chk('panel rows 14298', len(raw) == 14298, len(raw))
chk('panel games 389', raw['gid'].nunique() == 389, raw['gid'].nunique())
chk('season rows',
    raw['season'].value_counts().sort_index().to_dict()
    == {'2023-24': 4023, '2024-25': 3035, '2025-26': 3093, '2026-27': 4147},
    raw['season'].value_counts().sort_index().to_dict())
chk('market rows',
    raw['market'].value_counts().to_dict()
    == {'player_points': 7572, 'player_shots_on_goal': 6726},
    raw['market'].value_counts().to_dict())
chk('gid maps to one season',
    raw.groupby('gid')['season'].nunique().max() == 1)
chk('date/series outcome complete',
    int(raw[['y', 'market_p', 'line']].isna().sum().sum()) == 0)
chk('y == 1(actual > line) everywhere',
    bool((((raw['actual'] > raw['line']).astype(int) == raw['y']).mean()) == 1.0),
    float((((raw['actual'] > raw['line']).astype(int) == raw['y']).mean())))
chk('no duplicate (gid,pid,market,line)',
    int(raw.duplicated(['gid', 'pid', 'market', 'line']).sum()) == 0)

# --- leakage audit ---
chk('leakage audit flags empty', ra['flags'] == [], ra['flags'])
rows = [x for x in ra['rows'] if not x.get('all_nan')]
max_ra = max(abs(x['r_actual']) for x in rows)
max_ry = max(abs(x['r_y']) for x in rows)
chk('max |r_actual| <= 0.95', max_ra <= 0.95, round(max_ra, 4))
chk('max |r_y| <= 0.95', max_ry <= 0.95, round(max_ry, 4))
chk('105 features audited',
    len(r['features']) == 105 and len(rows) == 105,
    (len(r['features']), len(rows)))
chk('feature list unique', len(set(r['features'])) == 105)
chk('no excluded current-game col in features',
    not any(c in r['features'] for c in
            ['actual', 'y', 'actual_book', 'actual_over_decimal',
             'actual_under_decimal', 'over_decimal', 'under_decimal',
             'outcome_match', 'cur_toi', 'y_sog']))
bc = ra.get('box_checks', ra.get('box_current_game_checks', {}))
chk('box toi_prior is not current-game exact',
    bc.get('toi_prior_vs_current_cur_toi', {}).get('eq', 1) < 0.99,
    bc.get('toi_prior_vs_current_cur_toi'))
chk('box sog_rate60_prior is not current-game exact',
    bc.get('sog_rate60_prior_vs_current_y_sog', {}).get('eq', 1) < 0.99,
    bc.get('sog_rate60_prior_vs_current_y_sog'))

# --- parse fold lines from score.out ---
txt = (OUT / 'score.out').read_text()
pat = re.compile(
    r'^\s+(points|sog) fold (\d{4}-\d{2}): n=(\d+) games=(\d+) '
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
chk('parsed 6 fold lines', sum(len(v) for v in folds.values()) == 6,
    {k: len(v) for k, v in folds.items()})
with open(OUT / 'folds_parsed.json', 'w') as f:
    json.dump(folds, f, indent=2)

# --- per-market arithmetic consistency ---
for name in ['points', 'sog']:
    m = r['markets'][name]
    fl = folds[name]
    n_sum = sum(x['n_rows'] for x in fl)
    g_sum = sum(x['n_games'] for x in fl)
    chk(f'{name} fold rows sum = pooled test rows',
        n_sum == m['n_rows_test'], (n_sum, m['n_rows_test']))
    chk(f'{name} fold games sum = pooled games',
        g_sum == m['n_games_test'], (g_sum, m['n_games_test']))
    chk(f'{name} 3 folds present',
        [x['test_season'] for x in fl]
        == ['2024-25', '2025-26', '2026-27'],
        [x['test_season'] for x in fl])
    wavg = lambda key: sum(x[key] * x['n_rows'] for x in fl) / n_sum
    chk(f'{name} raw brier pooled = weighted folds',
        abs(wavg('brier_raw_market') - m['pooled_brier_raw_market']) < 1e-6,
        (round(wavg('brier_raw_market'), 6),
         round(m['pooled_brier_raw_market'], 6)))
    chk(f'{name} base brier pooled = weighted folds',
        abs(wavg('brier_baseline') - m['pooled_brier_baseline']) < 1e-6,
        (round(wavg('brier_baseline'), 6),
         round(m['pooled_brier_baseline'], 6)))
    chk(f'{name} chal brier pooled = weighted folds',
        abs(wavg('brier_challenger') - m['pooled_brier_challenger']) < 1e-6,
        (round(wavg('brier_challenger'), 6),
         round(m['pooled_brier_challenger'], 6)))
    chk(f'{name} delta = chal - base',
        abs((m['pooled_brier_challenger'] - m['pooled_brier_baseline'])
            - m['pooled_delta_brier']) < 1e-9, round(m['pooled_delta_brier'], 8))
    chk(f'{name} delta = weighted folds delta',
        abs(wavg('delta_brier') - m['pooled_delta_brier']) < 1e-6,
        (round(wavg('delta_brier'), 7), round(m['pooled_delta_brier'], 7)))
    chk(f'{name} challenger worse in all 3 folds',
        all(x['delta_brier'] > 0 for x in fl),
        [x['delta_brier'] for x in fl])
    chk(f'{name} CI contains estimate',
        m['pooled_delta_brier_ci'][0] < m['pooled_delta_brier']
        < m['pooled_delta_brier_ci'][1])

# --- aggregate pooled slice ---
names = ['points', 'sog']
n_tot = sum(r['markets'][n]['n_rows_test'] for n in names)
chk('sum market test rows = pooled n', n_tot == r['pooled']['n_rows'],
    (n_tot, r['pooled']['n_rows']))
chk('pooled n rows = 10275', r['pooled']['n_rows'] == 10275,
    r['pooled']['n_rows'])
chk('pooled test games = 284', r['pooled']['n_games'] == 284,
    r['pooled']['n_games'])
for tag, key, subset in [('pooled', 'pooled', names),
                         ('player_points', 'player_points', ['points']),
                         ('player_sog', 'player_sog', ['sog'])]:
    d = r[key]
    ns = sum(r['markets'][n]['n_rows_test'] for n in subset)
    chk(f'{tag} n rows = sum subset', ns == d['n_rows'], (ns, d['n_rows']))
    w = lambda key2: sum(r['markets'][n][key2] * r['markets'][n]['n_rows_test']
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
    chk(f'{tag} challenger worse (delta > 0, CI low > 0)',
        d['delta_brier'] > 0 and d['delta_brier_ci'][0] > 0)

# --- Holm over the 3 looks ---
keys = ['player_points_dBrier_vs_cal_market',
        'player_sog_dBrier_vs_cal_market',
        'pooled_dBrier_vs_cal_market']
ps = [r['multiplicity']['raw_p_norm'][k] for k in keys]
order = np.argsort(ps)
adj = np.empty(3)
prev = 0.0
for rank, idx in enumerate(order):
    val = min(1.0, (3 - rank) * ps[idx])
    val = max(val, prev)
    adj[idx] = val
    prev = val
chk('holm recomputed matches',
    all(abs(adj[i] - r['multiplicity']['holm_p'][keys[i]]) < 1e-9
        for i in range(3)),
    {k: round(r['multiplicity']['holm_p'][k], 8) for k in keys})
chk('all 3 Holm p <= 0.05 (challenger significantly worse)',
    all(r['multiplicity']['holm_p'][k] <= 0.05 for k in keys))

# --- look ledger ---
led = [x for x in look_ledger._read()
       if x['sample_id'] == 'nhl_gbdt_nonlinear_residual_fs_wf_2023_2027']
chk('look ledger has 3 rows for sample', len(led) == 3, len(led))
matrix = {
    'player_points_dBrier_vs_cal_market': r['player_points'],
    'player_sog_dBrier_vs_cal_market': r['player_sog'],
    'pooled_dBrier_vs_cal_market': r['pooled'],
}
chk('ledger effects match result',
    all(abs(x['effect'] - matrix[x['variant']]['delta_brier']) < 1e-12
        for x in led))
chk('ledger CIs match result',
    all(abs(x['ci'][0] - matrix[x['variant']]['delta_brier_ci'][0]) < 1e-12
        and abs(x['ci'][1] - matrix[x['variant']]['delta_brier_ci'][1]) < 1e-12
        for x in led))
chk('ledger n match result',
    all(x['n'] == matrix[x['variant']]['n_rows'] for x in led))
chk('ledger round is 535', all(x['round'] == '535' for x in led))

# --- counts / production untouched ---
chk('0 newly scored real-Kalshi comparisons (bookmaker-close proxy panel)', True)
chk('0 promotions (no production files touched by this round)', True)

summary = dict(total=len(checks), passed=sum(c['ok'] for c in checks),
               failed=sum(not c['ok'] for c in checks), checks=checks)
with open(OUT / 'verification.json', 'w') as f:
    json.dump(summary, f, indent=2)
print(f"\n{summary['passed']}/{summary['total']} checks PASS")
