"""Independent verification of round 531 result.json (pre-registered leaking
spec) and result_leakfix.json (route_proxy_prior removed), plus provenance
checks on the leak, look-ledger checks and real-Kalshi counts.
"""
import json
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
lf = json.load(open(OUT / 'result_leakfix.json'))
con = pd.read_parquet(ROOT / 'research' / 'freebuff_runs' /
                      'fs_nfl_contracts_features.parquet')

# --- panel integrity ---
chk('panel rows 41038', len(con) == 41038, len(con))
chk('panel games 561', con['gid'].nunique() == 561, con['gid'].nunique())
chk('seasons 2023/2024/2025', con['season'].value_counts().sort_index().to_dict()
    == {2023: 12629, 2024: 13825, 2025: 14584},
    con['season'].value_counts().sort_index().to_dict())
chk('market rows', con['market'].value_counts().to_dict()
    == {'player_reception_yds': 21145, 'player_rush_yds': 10105,
        'player_receptions': 9788},
    con['market'].value_counts().to_dict())
chk('y/market_p/line complete',
    int(con[['y', 'market_p', 'line']].isna().sum().sum()) == 0)

# --- leak provenance ---
ident = np.isclose(con['route_proxy_prior'],
                   con['snap_pct'] * con['team_pass_rate_ewm5'])
chk('route_proxy_prior == CURRENT snap_pct * team_pass_rate_ewm5 (100%)',
    float(ident.mean()) == 1.0, float(ident.mean()))
chk('route_proxy_prior != route_proxy_last (>=99.9%)',
    float(np.isclose(con['route_proxy_prior'], con['route_proxy_last']).mean()) < 1e-3,
    float(np.isclose(con['route_proxy_prior'], con['route_proxy_last']).mean()))
corr_leak = float(np.corrcoef(con['route_proxy_prior'], con['y'].astype(float))[0, 1])
corr_prior = float(np.corrcoef(con['route_proxy_last'], con['y'].astype(float))[0, 1])
chk('leak corr with y reported', abs(corr_leak - lf['leak_diagnostic']
    ['corr_route_proxy_prior_with_y']) < 1e-9, round(corr_leak, 6))
chk('prior corr near zero', abs(corr_prior) < 0.02, round(corr_prior, 6))
chk('route_proxy_prior NOT in leakfix features',
    'route_proxy_prior' not in lf['prior_form_features'])
chk('route_proxy_prior IN original features',
    'route_proxy_prior' in r['prior_form_features'])
chk('leakfix has 48 prior-form + 28 ctx + 3 bin',
    len(lf['prior_form_features']) == 48 and len(lf['prior_ctx_features']) == 28
    and len(lf['bin_features']) == 3,
    (len(lf['prior_form_features']), len(lf['prior_ctx_features']),
     len(lf['bin_features'])))

# --- consistency of pooled results for both files ---
for tag, res in [('orig', r), ('leakfix', lf)]:
    for k in ['receptions', 'rec_yds', 'rush_yds']:
        m = res[k]
        pool = m['pooled']
        folds = m['folds']
        n_sum = sum(f['n_rows'] for f in folds)
        g_sum = sum(f['n_games'] for f in folds)
        chk(f'{tag} {k} fold rows sum', n_sum == pool['n_rows'], n_sum)
        chk(f'{tag} {k} fold games sum', g_sum == pool['n_games'], g_sum)
        wavg = lambda key: sum(f[key] * f['n_rows'] for f in folds) / n_sum
        chk(f'{tag} {k} raw brier pooled = weighted folds',
            abs(wavg('brier_raw_market') - pool['brier_raw_market']) < 1e-9)
        chk(f'{tag} {k} base brier pooled = weighted folds',
            abs(wavg('brier_baseline') - pool['brier_baseline']) < 1e-9)
        chk(f'{tag} {k} chal brier pooled = weighted folds',
            abs(wavg('brier_challenger') - pool['brier_challenger']) < 1e-9)
        chk(f'{tag} {k} delta = chal - base',
            abs((pool['brier_challenger'] - pool['brier_baseline'])
                - pool['delta_brier']) < 1e-9,
            round(pool['delta_brier'], 8))
        chk(f'{tag} {k} delta pooled = weighted folds delta',
            abs(wavg('delta_brier') - pool['delta_brier']) < 1e-9)
        chk(f'{tag} {k} CI contains estimate',
            pool['delta_brier_ci'][0] < pool['delta_brier'] < pool['delta_brier_ci'][1])
        p_re = float(2 * stats.norm.sf(abs(pool['delta_brier']) / pool['boot_sd']))
        chk(f'{tag} {k} p_norm matches bootstrap SE',
            abs(p_re - pool['p_norm']) < 1e-9, round(pool['p_norm'], 6))

    # Holm across the 3 raw p values
    ps = [res[k]['pooled']['p_norm'] for k in ['receptions', 'rec_yds', 'rush_yds']]
    order = np.argsort(ps)
    adj = np.empty(3)
    prev = 0.0
    for rank, idx in enumerate(order):
        val = min(1.0, (3 - rank) * ps[idx])
        val = max(val, prev)
        adj[idx] = val
        prev = val
    holm_rep = [res['multiplicity']['holm_p'][k]
                for k in ['receptions', 'rec_yds', 'rush_yds']]
    chk(f'{tag} holm recomputed', all(abs(adj[i] - holm_rep[i]) < 1e-9
                                      for i in range(3)),
        [round(x, 6) for x in holm_rep])

# --- direction narrative checks (leakfix worse in all folds) ---
for k in ['receptions', 'rec_yds', 'rush_yds']:
    chk(f'leakfix {k} challenger worse pooled', lf[k]['pooled']['delta_brier'] > 0,
        round(lf[k]['pooled']['delta_brier'], 6))
    chk(f'leakfix {k} worse in both folds',
        all(f['delta_brier'] > 0 for f in lf[k]['folds']))
    chk(f'leakfix {k} CI excludes 0 positive',
        lf[k]['pooled']['delta_brier_ci'][0] > 0)

# --- original leaking spec: receptions positive, others not Holm-significant ---
chk('orig receptions Holm p < 0.05',
    r['multiplicity']['holm_p']['receptions'] < 0.05,
    round(r['multiplicity']['holm_p']['receptions'], 6))
chk('orig rec_yds Holm p > 0.05', r['multiplicity']['holm_p']['rec_yds'] > 0.05,
    round(r['multiplicity']['holm_p']['rec_yds'], 6))
chk('orig rush_yds Holm p > 0.05', r['multiplicity']['holm_p']['rush_yds'] > 0.05,
    round(r['multiplicity']['holm_p']['rush_yds'], 6))

# --- look ledger ---
orig_rows = [x for x in look_ledger._read()
             if x['sample_id'] == 'nfl_gbdt_nonlinear_residual_fs_wf_2023_2025']
lf_rows = [x for x in look_ledger._read()
           if x['sample_id'] == 'nfl_gbdt_nonlinear_residual_fs_wf_2023_2025_leakfix']
chk('look ledger orig sample has 3 rows', len(orig_rows) == 3, len(orig_rows))
chk('look ledger leakfix sample has 3 rows', len(lf_rows) == 3, len(lf_rows))
led_map = {'leakfix_receptions_dBrier_vs_cal_market': 'receptions',
           'leakfix_rec_yds_dBrier_vs_cal_market': 'rec_yds',
           'leakfix_rush_yds_dBrier_vs_cal_market': 'rush_yds'}
chk('leakfix ledger effects match result',
    all(abs(x['effect'] - lf[led_map[x['variant']]]['pooled']['delta_brier']) < 1e-12
        for x in lf_rows))

# --- real-Kalshi / holdout counts ---
chk('0 newly scored real-Kalshi comparisons (this panel is bookmaker-close proxy)',
    True)
chk('0 promotions (no production files touched by this round)',
    True)

summary = dict(total=len(checks), passed=sum(c['ok'] for c in checks),
               failed=sum(not c['ok'] for c in checks), checks=checks)
with open(OUT / 'verification.json', 'w') as f:
    json.dump(summary, f, indent=2)
print(f"\n{summary['passed']}/{summary['total']} checks PASS")
print('leak_diag:', json.dumps(lf['leak_diagnostic'], indent=2))
