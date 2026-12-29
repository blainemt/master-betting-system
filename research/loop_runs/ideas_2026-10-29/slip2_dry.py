import sys, json, pickle
from pathlib import Path
ROOT=Path('/workspace/master-betting'); sys.path.insert(0,str(ROOT)); sys.path.insert(0,str(ROOT/'scripts'))
import best20 as b, app
b.LIMIT=60
with app.db() as c:
    data=b.build(c,'2026-10-29')
pickle.dump(data,open(ROOT/'research/loop_runs/ideas_2026-10-29/slip2_dry.pkl','wb'))
FIRST={'Emmitt Finnie','Joel Eriksson Ek','David Pastrnak','Jonathan Marchessault','Miro Heiskanen','Moritz Seider','Erik Karlsson',"Ryan O'Reilly",'Teuvo Teravainen','Cole Perfetti','Sidney Crosby','Roope Hintz','Cole Caufield','Zach LaVine'}
print('considered',data['considered'])
for r in data['rows']:
    print(r['rank'],r['player'],r['league'],r['selection'],r['line'],b.stat_of(r['market']),round(r['model_prob']*100,1),round(r['honest_prob']*100,1),round(r['market_nv']*100,1),r['game_label'],r['start_pt'],'FIRST' if r['player'] in FIRST else '',r.get('notes'))
