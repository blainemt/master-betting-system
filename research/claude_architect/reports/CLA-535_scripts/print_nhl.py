"""Compact printer for res_nhl535.json."""
import json
R = json.load(open('/workspace/master-betting/research/claude_architect/reports/CLA-535_scripts/res_nhl535.json'))


def r3(x):
    return None if x is None else round(x, 4)


for leg, v in R['D_production_pmf'].items():
    if not isinstance(v, dict):
        print(leg, v)
        continue
    print(leg, 'n', v.get('n_test'), 'hit', r3(v.get('hit')), 'p', r3(v.get('p_mean')), 'Bb', r3(v.get('brier_base')))
    for k, f in v.get('feat', {}).items():
        print('   ', k, 'dB', round(f['dBrier'] * 1e4, 2), 'e-4 z', r3(f['z_date_clustered']), 'b', r3(f['last_slope_logit_per_sd']),
              'terc', [(t['n'], r3(t['hit']), r3(t['pb']), r3(t['z_game_clustered'])) for t in f['terciles']])
E = R['E_kalshi_pts']
print('E joined', E['legs_joined'], 'unjoined', E['legs_unjoined'], E['dates'], 'side85', E['side85_n'])
w = E['wf_vs_mid']
print(' wf n', w.get('n_test'), 'hit', r3(w.get('hit')), 'p', r3(w.get('p_mean')), 'Braw', r3(w.get('brier_raw')), 'Bb', r3(w.get('brier_base')))
for k, f in w.get('feat', {}).items():
    print('   ', k, 'dB', round(f['dBrier'] * 1e4, 2), 'e-4 z', r3(f['z_date_clustered']),
          'terc', [(t['n'], r3(t['hit']), r3(t['pb']), r3(t['z_game_clustered'])) for t in f['terciles']])
for k, cells in E['side85_terciles'].items():
    print(' side85', k, [(c['n'], c['games'], r3(c['hit']), r3(c['mid']), r3(c['z'])) for c in cells])
