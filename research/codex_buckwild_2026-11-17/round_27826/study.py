"""Single preregistered, historical-only starter home-run score."""
from pathlib import Path
import hashlib
import importlib.util
import json
import subprocess
import numpy as np
import pandas as pd
from scipy.stats import poisson, nbinom

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
LEDGER = ROOT / 'research/codex_manager/look_ledger'
LOOK = LEDGER / 'MLB_R27826_STARTER_HR_LOOK.jsonl'
SCORED = LEDGER / 'MLB_R27826_STARTER_HR_SCORED.jsonl'
COMMIT = '59a73c074'
FAMILY = 'mlb|starting_pitcher_home_runs_allowed|fixed_negative_binomial_vs_poisson'
SAMPLE = 'MLB-STARTER-EARNED-RUNS-2024-2025-PRIOR10'

def load_previous():
    path = ROOT / 'research/codex_buckwild_2026-11-17/round_27824/study.py'
    committed = subprocess.check_output(['git','show','b640040b4:research/codex_buckwild_2026-11-17/round_27824/study.py'],cwd=ROOT)
    if committed != path.read_bytes():
        raise RuntimeError('prior preparation code changed')
    spec = importlib.util.spec_from_file_location('r27824', path)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module

def prepare(base, games, pitchers):
    # Reuse prior selection twice; the second pass substitutes home runs only
    # after retaining the original eligibility. Its keys/history must agree.
    er, counts = base.prepare(games, pitchers)
    q = pitchers.copy()
    hr = pd.to_numeric(q.homeRuns, errors='coerce')
    earned = pd.to_numeric(q.earnedRuns, errors='coerce')
    starter = pd.to_numeric(q.is_starter, errors='coerce').eq(1)
    eligible_earned = np.isfinite(earned) & earned.ge(0) & earned.eq(np.floor(earned))
    invalid_hr = starter & eligible_earned & (~np.isfinite(hr) | hr.lt(0) | ~hr.eq(np.floor(hr)))
    if invalid_hr.any():
        raise ValueError('invalid homeRuns among starter candidates')
    q['earnedRuns'] = hr.where(eligible_earned)
    x, _ = base.prepare(games, q)
    keys = ['game_pk','player_id','date','season','n_prior']
    if not er[keys].reset_index(drop=True).equals(x[keys].reset_index(drop=True)):
        raise ValueError('home-run and original eligibility histories differ')
    x = x.rename(columns={'earnedRuns':'home_runs'})
    return x, counts

def calculate(z, draws=5000):
    mu = z.mu.to_numpy(float); v = z.home_runs.to_numpy(float)
    if len(z) == 0 or z.game_pk.nunique() < 2 or not (np.isfinite(mu)&(mu>=0)&np.isfinite(v)&(v>=0)).all():
        raise ValueError('invalid sample')
    codes, games = pd.factorize(z.game_pk, sort=True); n = len(games)
    w = np.random.default_rng(27826).multinomial(n, np.full(n,1/n),size=draws)
    denominator = w @ np.bincount(codes,minlength=n)
    metrics=[]; pvalues=[]; events=[]
    for threshold in (1,2):
        y=(v>=threshold).astype(float)
        a=poisson.sf(threshold-1,mu); b=nbinom.sf(threshold-1,1/.15,1/(1+.15*mu))
        band=(b>=.70)&(b<=.90)
        events.append({'threshold':threshold,'baseline_mean':float(a.mean()),'candidate_mean':float(b.mean()),'hit_rate':float(y.mean()),'band_n':int(band.sum()),'band_mean':float(b[band].mean()) if band.any() else None,'band_hit':float(y[band].mean()) if band.any() else None})
        for metric in ('brier','log_loss'):
            if metric=='brier': u=(a-y)**2; t=(b-y)**2
            else:
                aa=np.clip(a,.001,.999); bb=np.clip(b,.001,.999)
                u=-(y*np.log(aa)+(1-y)*np.log1p(-aa)); t=-(y*np.log(bb)+(1-y)*np.log1p(-bb))
            d=t-u; point=float(d.mean())
            boot=(w @ np.bincount(codes,weights=d,minlength=n))/denominator
            pvalues.append((1+int(np.count_nonzero(np.abs(boot-point)>=abs(point))))/(draws+1))
            metrics.append({'threshold':threshold,'metric':metric,'baseline':float(u.mean()),'candidate':float(t.mean()),'difference':point,'ci95':np.quantile(boot,[.025,.975]).tolist()})
    previous=0.
    for rank,i in enumerate(np.argsort(pvalues)):
        previous=max(previous,min(1.,(len(pvalues)-rank)*pvalues[i])); metrics[i]['holm_p']=float(previous)
    return {'n_starts':len(z),'n_games':n,'n_pitchers':int(z.player_id.nunique()),'by_season':{str(k):int(v) for k,v in z.groupby('season').size().items()},'events':events,'scores':metrics}

def custody():
    if SCORED.exists() or (HERE/'results.json').exists(): raise RuntimeError('already scored')
    for p in (HERE/'PREREG.md',LOOK):
        if subprocess.check_output(['git','show',f'{COMMIT}:{p.relative_to(ROOT)}'],cwd=ROOT)!=p.read_bytes(): raise RuntimeError('registration changed')
    rec=json.loads(LOOK.read_text())
    if (rec['status'],rec['family_id'],rec['sample_id'])!=('PLANNED',FAMILY,SAMPLE): raise RuntimeError('invalid planned record')
    sample=[]; family=[]
    for p in LEDGER.glob('*_SCORED.jsonl'):
        for line in p.read_text().splitlines():
            x=json.loads(line)
            if x.get('sample_id')==SAMPLE: sample.append(x.get('round'))
            if x.get('family_id')==FAMILY: family.append(x)
    if sorted(sample)!=[27824,27825] or family: raise RuntimeError(f'look capacity conflict {sample} {family}')

def main():
    custody(); base=load_previous()
    expected=json.loads((ROOT/'research/codex_buckwild_2026-11-17/round_27824/results.json').read_text())['source_sha256']
    paths=[ROOT/f'research/mlb_specialist/data/{kind}/{year}.parquet' for kind in ('games','box_pit') for year in range(2022,2026)]
    before=base.hashes(paths)
    if before!=expected: raise RuntimeError('source hashes differ from prior study')
    games=pd.concat([pd.read_parquet(p,columns=base.GAMES) for p in paths[:4]],ignore_index=True)
    pitchers=pd.concat([pd.read_parquet(p,columns=base.PITCH+['homeRuns']) for p in paths[4:]],ignore_index=True)
    x,counts=prepare(base,games,pitchers); z=x.loc[x.season.isin([2024,2025])].copy()
    if len(z)!=8856 or z.game_pk.nunique()!=4807: raise RuntimeError('prior sample mismatch')
    result=calculate(z)
    if base.hashes(paths)!=before: raise RuntimeError('source files changed')
    result.update({'counts':counts,'source_sha256':before,'prereg_commit':COMMIT})
    with (HERE/'results.json').open('x') as f: json.dump(result,f,indent=2,allow_nan=False);f.write('\n')
    record={'record_type':'scored_look','status':'SCORED','round':27826,'family_id':FAMILY,'family_look_index':1,'sample_id':SAMPLE,'sample_look_index':3,'max_scored_looks':3,'sample_status':'CLOSED','counts_toward_family_cap':True,'prereg_commit':COMMIT,'n_starts':result['n_starts'],'n_games':result['n_games'],'holm_p':[x['holm_p'] for x in result['scores']],'results_path':str((HERE/'results.json').relative_to(ROOT)),'report_path':str((HERE/'REPORT.md').relative_to(ROOT)),'note':'Final overlapping sample look; exposed historical data, no market or promotion.'}
    with SCORED.open('x') as f: f.write(json.dumps(record,sort_keys=True)+'\n')
    print(json.dumps(result,indent=2))
if __name__=='__main__': main()
