import json,sys
from pathlib import Path
import numpy as np,pandas as pd
sys.path.insert(0,'/workspace/master-betting')
from models.harness import norm_name
HERE=Path(__file__).resolve().parent
P=pd.read_pickle(HERE/'work/preds.pkl');pp=pd.read_pickle(HERE/'work/d_patched.pkl')
legs=[json.loads(l) for l in open('/workspace/master-betting/research/bugs/feature_bug_affected_legs.jsonl')][1:]
tag={(l['game_id'],norm_name(l['player'])) for l in legs}
nm=pp.drop_duplicates('player_id').set_index('player_id').player_display_name.map(norm_name)
P['tagged']=[(g,nm.get(p)) in tag for g,p in zip(P.game_id,P.player_id)]
games=np.array(sorted(P.game_id.unique()));gi={g:i for i,g in enumerate(games)};IDX=np.random.default_rng(20261203).integers(0,len(games),(2000,len(games)))
def boot(sub):
 s=np.zeros(len(games));c=np.zeros(len(games));g=sub.groupby('game_id').d.agg(['sum','count']);ids=[gi[x] for x in g.index];s[ids]=g['sum'].values;c[ids]=g['count'].values
 v=s[IDX].sum(1)/np.maximum(c[IDX].sum(1),1);return dict(n=len(sub),diff=float(sub.d.mean()),lo=float(np.quantile(v,.025)),hi=float(np.quantile(v,.975)))
out={'tagged_rows_in_H1':int(P[(P.H=='H1')&(P.model=='A')].tagged.sum())}
for x,y in [('A','B'),('A','C'),('U','B')]:
 a=P[(P.H=='H1')&(P.model==x)].set_index(['market','row_id']);b=P[(P.H=='H1')&(P.model==y)].set_index(['market','row_id'])
 d=pd.DataFrame({'game_id':b.game_id,'tagged':b.tagged,'d':b.loss-a.loss})
 out[f'{y}-{x}']={'with_all':boot(d),'without_16_leg_rows':boot(d[~d.tagged]),'tagged_rows_only':boot(d[d.tagged])}
json.dump(out,open(HERE/'results_excl_legs.json','w'),indent=1);print(json.dumps(out,indent=1))
