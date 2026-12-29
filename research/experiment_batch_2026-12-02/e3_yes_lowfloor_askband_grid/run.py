import sys; sys.path.insert(0, '../'); from common import *; from grid import run
K = load(); S = K[(K.side == 'yes') & (K.ask >= .70) & (K.ask < .95)].copy()
S['band'] = pd.cut(S.ask, [.70, .80, .90, .95], right=False).astype(str)
res = run(S, ['fam', 'band'], 20261202 + 3, 'YES low-floor lines, ask .70-.95, cell = league|family x ask band', 'klegs_yes_lowfloor_nov6_27', 'eb1202_E3')
dump('results.json', res)
for k, v in res.items():
    if k != 'table': print(k, v)
for r in res['table']: print(r)
