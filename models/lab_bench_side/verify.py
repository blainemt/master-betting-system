"""Independent integrity and statistical calculation checks; writes only the study report."""
from pathlib import Path
import ast,json
import numpy as np
import pandas as pd
from scipy.stats import norm, ttest_ind
from types import SimpleNamespace
P=(Path(__file__).resolve().parents[2]/'research/bench_side')
# Execute the small statistical helpers without running analysis or downloading.
tree=ast.parse((P.parent.parent/'models/lab_bench_side/analyze.py').read_text())
ns=dict(np=np,pd=pd,norm=norm,SimpleNamespace=SimpleNamespace)
for n in tree.body:
 if isinstance(n,ast.FunctionDef) and n.name in ('ols','bh'):
  exec(compile(ast.Module(body=[n],type_ignores=[]),'<stat_helpers>','exec'),ns)
x=np.array([-1]*15+[1]*20);y=np.arange(35)%7+3*x
m=ns['ols'](y,pd.DataFrame({'const':1.,'effect':x}))
assert np.isclose(m.params['effect'],(y[x==1].mean()-y[x==-1].mean())/2)
r,q=ns['bh']([.001,.02,.3,.8]);assert np.allclose(q,[.004,.04,.4,.8])
g=pd.read_csv(P/'games.csv');h=pd.read_csv(P/'team_halves.csv');r=json.loads((P/'results.json').read_text())
assert len(g)==2460 and len(h)==9840 and g.game_id.is_unique
assert h.groupby('game_id').size().eq(4).all()
assert np.allclose(h.groupby('game_id').points.sum().sort_index(),g.set_index('game_id').total_regulation.sort_index())
assert (h.fgm<=h.fga).all() and (h.fg3m<=h.fg3a).all()
assert (h.fg3a<=h.fga).all() and (h.fg3m<=h.fgm).all()
assert (h.points >= 2*h.fgm+h.fg3m).all()
assert (g.h1_side!=g.a1_side).all() and (g.h1_side!=g.h2_side).all()
assert h.coordinate_agreement.min()>=.95
pred=pd.read_csv(P/'half_profile_predictions.csv')
assert np.allclose(pred.pred_1h+pred.pred_2h,pred.aug_1h+pred.aug_2h)
assert r['multiple_testing']['n_tests']==len(r['hypotheses'])
# Regression helper vs explicit HC3 two-group variance.
x=np.array([-1]*15+[1]*20);X=np.column_stack([np.ones(35),x]);beta=np.linalg.lstsq(X,y,rcond=None)[0]
res=y-X@beta
var=(np.sum(res[x==-1]**2)/(15-1)**2+np.sum(res[x==1]**2)/(20-1)**2)/4
ci=m.conf_int().loc['effect'].to_numpy();assert np.isclose((ci[1]-ci[0])/(2*1.95996398454),np.sqrt(var))
(P/'validation.json').write_text(json.dumps({'status':'passed','checks':['exact season/game and half counts','score aggregation matches terminal scoreboards','FG and 3P bounds; field-goal points <= score','opposite ends and halftime reversals','full-court coordinate consistency','half allocation preserves full-game expected total','BH helper known vector','OLS effect equals group contrast','HC3 standard error equals independent two-group formula']},indent=2)+'\n')
print('All statistical and data integrity checks passed.')
