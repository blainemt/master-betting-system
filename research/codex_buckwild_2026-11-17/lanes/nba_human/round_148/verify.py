#!/usr/bin/env python3
"""Compare one fabricated outcome vector with the original offline scoring functions."""
import importlib.util, json, math
from pathlib import Path
P=Path(__file__).resolve().parent

def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    obj=importlib.util.module_from_spec(spec);spec.loader.exec_module(obj)
    return obj

scenario=load('scenario',P/'scenario.py')
grader=load('original_grader',P.parent/'round_140'/'grade_after_settlement.py')
rows=json.loads(scenario.SOURCE.read_bytes())['rows']
synthetic=(1,0,1,0,1)
rows=[dict(r,y=y,date='2026-12-01') for r,y in zip(rows,synthetic)]
slots={s['name']:s for s in grader.summarize(rows)}
checks=0
for factor in 'AB':
    sub=[r for r in rows if r['flags'][factor]]
    ys=[r['y'] for r in sub]
    for sign in ('minus','plus'):
        result=scenario.evaluate(sub,ys,sign)
        econ=slots[factor+'-'+result['side']]
        model=slots[factor+'-model-'+sign]
        for actual,expected in [(result['roi'],econ['roi']),
          (result['stress_roi'],econ['stress_roi']),
          (result['losses']['model']['ll'],model['model_logloss']),
          (result['losses']['ask']['ll'],model['ask_logloss']),
          (result['losses']['mid']['ll'],model['mid_logloss']),
          (result['losses']['model']['brier'],model['model_brier']),
          (result['losses']['model']['calibration'],model['model_calibration'])]:
            assert math.isclose(actual,expected,rel_tol=1e-12,abs_tol=1e-12)
            checks+=1
        assert result['stress_excluded']==econ['stress_excluded']
        checks+=1
assert len(slots)==12 and slots['C-YES']['n']==0 and slots['C-model-plus']['n']==0
print(json.dumps({'fabricated_yes_vector':list(synthetic),'numeric_checks':checks,
                  'family_slots':len(slots),'empty_C_checked':True,
                  'note':'offline arithmetic comparison only; no outcomes accessed'}))
