import sys; sys.path.insert(0, '../'); from common import *; from grid import run
K = load(); S = K[(K.side == 'no') & (K.ask >= .5) & (K.ask <= .95)]
res = run(S, ['fam', 'lter'], 20261202 + 2, 'NO side, ask .50-.95, cell = league|family x ladder tercile', 'klegs_no_side_ladder_nov6_27', 'eb1202_E2')
dump('results.json', res)
for k, v in res.items():
    if k != 'table': print(k, v)
for r in res['table']: print(r)
