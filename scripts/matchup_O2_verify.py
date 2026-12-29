"""Independent incumbent roundtrip/provenance checks, only O2 outputs."""
import sys,os,json,hashlib,pickle,math
os.environ.setdefault('OPENBLAS_NUM_THREADS','1');os.environ.setdefault('OMP_NUM_THREADS','1')
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'scripts')]
from matchup_O2_replay import OUT,tail_runtime,market_quote
import numpy as np

def main():
    rs=json.load(open(OUT/'O2_PREDICTIONS.json'));mods={st:pickle.load(open(ROOT/f'models/v2/nhl/artifacts/p0/player_{st}.pkl','rb')) for st in ('points','shots_on_goal')}
    delta=[];bad=[];integer=[]
    for r in rs:
        m=mods[r['stat']];strike=r['line'] if r['side']=='over' else math.ceil(r['line'])-1
        p=float(m.dist.sf(np.array([strike]),np.array([r['mu_candidate']]))[0]);p=p if r['side']=='over' else 1-p
        actual=tail_runtime.adjust('nhl','player_'+r['stat'],r['side'],p,market_quote(r.get('nv')))['prob']
        d=abs(actual-r['incumbent']);delta.append(d)
        if d>1e-8:bad.append(dict(gid=r['gid'],pid=r['pid'],stat=r['stat'],side=r['side'],delta=d))
        if r['line']==int(r['line']):integer.append(r['line'])
        assert r['O2_feature_asof']<r['feature_cut'] and r['O2_pbp_asof']<r['feature_cut'] and m.train_max_date<r['feature_cut']
    files=['engine/matchup/nhl_O2_features.py','engine/matchup/nhl_O2_referees.py','scripts/matchup_O2_replay.py','engine/tail_runtime.py','models/v2/market/v3_common.py','models/v2/nhl/artifacts/p0/player_points.pkl','models/v2/nhl/artifacts/p0/player_shots_on_goal.pkl']
    report=dict(rows=len(rs),max_roundtrip_error=max(delta),mean_roundtrip_error=float(np.mean(delta)),failed_roundtrip=bad,tolerance=1e-8,integer_strike_rows=len(integer),all_feature_dates_and_artifact_fit_dates_strictly_earlier=True,sha256={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in files},route='Repaired Wave E/O top_lists current recipe, not ranked cal_blend or every platform route',certification_limit='Replayed current recipe on inspected dates; old immutable issued-forecast provenance remains incomplete')
    (OUT/'O2_PARITY.json').write_text(json.dumps(report,indent=2));print('O2 parity',len(rs),'maxerror',max(delta),'failures',len(bad),flush=True)
    if bad:raise SystemExit('Roundtrip mismatch blocks all promotions')
if __name__=='__main__':main()
