"""Check saved evaluation and prediction artifacts without rescoring the holdout."""
import json
import sys
import pandas as pd
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]

def main():
    results=json.loads((HERE/'results.json').read_text())
    selection=json.loads((HERE/'artifacts/selection.json').read_text())
    checks={}
    for market,entry in results['markets'].items():
        assert selection['choices'][market]==entry['chosen']
        assert all(check['passed'] for check in entry['leakage_checks']),entry['leakage_checks']
        chosen=entry['chosen']
        assert all((v['holdout'] is not None)==(k in {'v1_baseline',chosen}) for k,v in entry['families'].items())
        for fold in entry['cv_folds']+entry['holdout_folds']: assert fold['train_max_date']<fold['month']+'-01'
        for family in entry['families'].values():
            assert sum(bin['n'] for bin in family['calibration'])==family['cv']['line_observations']
        checks[market]=dict(chosen=chosen,cv_n=entry['families'][chosen]['cv']['n'],holdout_n=entry['families'][chosen]['holdout']['n'])
    output=ROOT/'data/predictions/nba_2026-10-21.json'
    prediction=json.loads(output.read_text()); assert prediction['players']
    out=0
    for name,player in prediction['players'].items():
        assert set(player['markets'])==set(results['markets'])
        is_out=player['injury_status'].lower()=='out'
        out+=is_out
        for market,p in player['markets'].items():
            assert p['features_asof']<prediction['date']
            pmf=np.asarray(p['pmf']); assert np.isfinite(pmf).all() and (pmf>=0).all()
            assert .999<=pmf.sum()<=1.00000001
            # The five-nines tail cut is sufficiently far out to preserve count means.
            assert abs(np.dot(np.arange(len(pmf)),pmf)-p['mean'])<.01
            if is_out: assert p['mean']==0 and p['pmf']==[1.]
    checks['daily']=dict(date=prediction['date'],players=len(prediction['players']),out_zeroed=int(out),pmf_mass_and_means='passed')
    sys.dont_write_bytecode=True
    sys.path.insert(0,str(ROOT))
    from models.nba import walk
    from features import load_games, STATS
    df=pd.read_pickle(HERE/'artifacts/features.pkl')
    lookup={(r.gid,r.pid):[getattr(r,k+'_baseline') for k in STATS.values()] for r in df.itertuples()}
    count=0; maxerr=0.
    for row,f in walk([r for g in load_games() for r in g['rows']]):
        values=lookup.get((row['gid'],row['pid']))
        if values is None: continue
        maxerr=max(maxerr,max(abs(x-f[k]) for x,k in zip(values,STATS.values())));count+=4
    assert maxerr<1e-9
    checks['v1_equivalence']=dict(count_predictions=count,max_absolute_difference=maxerr)
    (HERE/'verification.json').write_text(json.dumps(checks,indent=2))
    print(json.dumps(checks))

if __name__=='__main__':main()
