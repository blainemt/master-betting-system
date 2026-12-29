"""Check cluster bootstrap preserves identical group contributions."""
import ast
from pathlib import Path
import numpy as np

def test_one_step_bootstrap_resamples_groups():
    code=ast.parse((Path(__file__).parent/'nhl_experiment.py').read_text());fn=next(x for x in code.body if isinstance(x,ast.FunctionDef) and x.name=='coefficient_bootstrap');ns={'np':np,'rng':np.random.default_rng(20261204)};exec(compile(ast.Module(body=[fn],type_ignores=[]),'<nhl stats>','exec'),ns)
    x=np.array([[0.],[0.],[0.],[0.]]);y=np.array([1,1,1,1]);p=np.full(4,.5);coef=np.array([0.,0.]);ci,pvalues=ns['coefficient_bootstrap'](x,y,p,['a','b','c','d'],coef,draws=1000)
    assert ci.shape==(2,2) and np.allclose(ci,0) and len(pvalues)==2
    assert ns['coefficient_bootstrap'](x,y,p,['a']*4,coef,draws=10)==(None,None)
