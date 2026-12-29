"""One registered, exposed historical MLB joint-scoring comparison; no live sources."""
from pathlib import Path
import hashlib
import importlib.util
import json
import subprocess
import numpy as np
import pandas as pd
from scipy.stats import nbinom

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
LEDGER = ROOT / 'research/codex_manager/look_ledger'
PLAN = LEDGER / 'MLB_R27809_TEAM_JOINT_LOOK.jsonl'
SCORED = LEDGER / 'MLB_R27809_TEAM_JOINT_SCORED.jsonl'
FAMILY = 'mlb|opposing_team_runs_joint|fixed_positive_fgm_vs_independence'
SAMPLE = 'MLB-TEAM-RUNS-2024-2025-PRIOR20'
COMMIT = '1b3f8c0e7'
PREV = ROOT / 'research/codex_buckwild_2026-11-17/round_27807/study.py'
spec = importlib.util.spec_from_file_location('r27807_preparation', PREV)
prior = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prior)


def custody():
    if SCORED.exists() or (OUT / 'results.json').exists():
        raise RuntimeError('This look has already been scored')
    for p in (OUT / 'PREREG.md', PLAN):
        saved = subprocess.check_output(['git', 'show', f'{COMMIT}:{p.relative_to(ROOT)}'], cwd=ROOT)
        if saved != p.read_bytes():
            raise RuntimeError('Protocol or registration differs from committed copy')
    matches = []
    for path in LEDGER.glob('*SCORED.jsonl'):
        for line in path.read_text().splitlines():
            item = json.loads(line)
            if item.get('status') == 'SCORED' and (item.get('family_id') == FAMILY or item.get('sample_id') == SAMPLE):
                matches.append((path.name, item))
    if len(matches) != 1 or matches[0][0] != 'MLB_R27807_TEAM_RUNS_SCORED.jsonl':
        raise RuntimeError(f'Unexpected family/sample history: {[p for p,_ in matches]}')


def pair(z):
    counts = z.groupby('game').size()
    good = set(counts[counts == 2].index)
    z = z[z.game.isin(good)].sort_values(['game','team'], kind='stable')
    if z.empty or z.duplicated(['game','team']).any():
        raise ValueError('Missing pairs or duplicate team in game')
    a, b = z.iloc[::2].reset_index(drop=True), z.iloc[1::2].reset_index(drop=True)
    if not (a.game.to_numpy() == b.game.to_numpy()).all() or not (a.season.to_numpy() == b.season.to_numpy()).all():
        raise ValueError('Mismatched game pairs')
    pa = nbinom.sf(2, 1/.15, (1/.15)/(1/.15+a.mu.to_numpy()))
    pb = nbinom.sf(2, 1/.15, (1/.15)/(1/.15+b.mu.to_numpy()))
    return pd.DataFrame({'game':a.game, 'season':a.season, 'p1':pa, 'p2':pb,
                         'y1':(a.runs>=3).astype(int), 'y2':(b.runs>=3).astype(int)})


def calculate(z, draws=5000):
    p=z.p1.to_numpy(); q=z.p2.to_numpy(); y=(z.y1*z.y2).to_numpy(); n=len(z)
    if n < 2: raise ValueError('At least two games required')
    base=p*q; candidate=base*(1+.5*(1-p)*(1-q))
    rng=np.random.default_rng(27809)
    weights=rng.multinomial(n,np.full(n,1/n),size=draws)
    scores=[]; ps=[]
    for metric in ('brier','log_loss'):
        if metric=='brier': a=(base-y)**2; b=(candidate-y)**2
        else:
            x=np.clip(base,.001,.999); c=np.clip(candidate,.001,.999)
            a=-(y*np.log(x)+(1-y)*np.log1p(-x)); b=-(y*np.log(c)+(1-y)*np.log1p(-c))
        delta=b-a; point=float(delta.mean()); boot=(weights@delta)/n
        ps.append((1+np.count_nonzero(np.abs(boot-point)>=abs(point)))/(draws+1))
        scores.append({'metric':metric,'baseline':float(a.mean()),'candidate':float(b.mean()),'difference':point,'ci95':np.quantile(boot,[.025,.975]).tolist()})
    last=0.
    for rank,i in enumerate(np.argsort(ps)):
        last=max(last,min(1.,(len(ps)-rank)*ps[i])); scores[i]['holm_p']=float(last)
    return {'n_games':n,'by_season':{str(k):int(v) for k,v in z.groupby('season').size().items()},
            'marginal_mean':float(np.mean(np.r_[p,q])), 'marginal_hit_rate':float(np.mean(np.r_[z.y1,z.y2])),
            'independent_mean':float(base.mean()),'candidate_mean':float(candidate.mean()),'joint_hit_rate':float(y.mean()), 'scores':scores}


def main():
    custody()
    files=[ROOT/f'research/mlb_specialist/data/games/{year}.parquet' for year in range(2022,2026)]
    hashes={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    data=pd.concat([pd.read_parquet(p,columns=prior.COLS) for p in files],ignore_index=True)
    rows,counts=prior.prepare(data)
    paired=pair(rows); result=calculate(paired)
    result.update({'counts':counts,'unpaired_team_rows':int(len(rows)-2*len(paired)), 'sources_sha256':hashes,
                   'preparation_script_sha256':hashlib.sha256(PREV.read_bytes()).hexdigest(),'prereg_commit':COMMIT})
    with (OUT/'results.json').open('x') as f: json.dump(result,f,indent=2); f.write('\n')
    print(json.dumps(result,indent=2))

if __name__=='__main__': main()
