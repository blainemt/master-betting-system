import json, hashlib
from pathlib import Path
from score_priced import read
p=Path('research/quant_models_2026-11-30/results')
j={name:json.loads((p/(name+'.json')).read_text()) for name in ['joint_copula','shrinkage','ensemble','minutes','kelly']}
d=read()
print('sample',len(d), d.game.nunique(),len(d[d.day<='2026-11-21']),len(d[d.day>='2026-11-22']), 'null player',int(d[d.prop].player.isna().sum()),'zero model',int(d.model_p.eq(0).sum()))
print('SHA256',hashlib.sha256(Path('research/mass_search/data/k_legs.parquet').read_bytes()).hexdigest())
for s in ['train','eval','pooled']:
 print('dispersion',s,j['joint_copula']['dispersion'][s])
print('joint rho',j['joint_copula']['rho_C1'],j['joint_copula']['rho_C2'])
for m in ['C1','C2']:
 print(m,j['joint_copula'][m+'_status'],j['joint_copula']['metrics']['ask'][m]['pooled'])
for n in ['S1','S2','S3','S4']:
 x=j['shrinkage'][n]; print(n,x['status'],x['weights'],x['metrics'])
for n in ['E1','E2']:
 print(n,j['ensemble'][n])
print('minutes',j['minutes'])
print('kelly counts',j['kelly']['counts'],'nask',j['kelly']['n_ask'],'eval',j['kelly']['eval'])
print('joint tickets paper/real',j['joint_copula']['tickets']['n_tickets'],j['joint_copula']['real_tickets']['n_tickets'])
