"""One registered, exposed historical joint continuity comparison."""
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
LEDGER = ROOT / 'research/codex_manager/look_ledger'
LOOK = LEDGER / 'NFL_R27839_OL_PAIR_RECENCY_LOOK.jsonl'
SCORED = LEDGER / 'NFL_R27839_OL_PAIR_RECENCY_SCORED.jsonl'
FAMILY = 'nfl|offensive_linemen_pair_90_snap_share|fixed_fgm_shared_snap'
SAMPLE = 'NFL-OL-SNAP-PCT-90-2024-2025-PRIOR10'
HELPER = ROOT / 'research/codex_buckwild_2026-11-17/round_27834/study.py'
HELPER_HASH = '648de9861fc84d992ca437b9320bdb924908b53e16394bd01339c06b8d5420ef'
COMMIT = '359ae9b86'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def helper_module():
    if sha(HELPER) != HELPER_HASH:
        raise RuntimeError('Preparation helper changed')
    spec = importlib.util.spec_from_file_location('prior_ol_study', HELPER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def custody(mod):
    if SCORED.exists() or (HERE / 'results.json').exists():
        raise RuntimeError('Already scored')
    for path in (HERE / 'PREREG.md', LOOK):
        original = subprocess.check_output(['git', 'show', f'{COMMIT}:{path.relative_to(ROOT)}'], cwd=ROOT)
        if original != path.read_bytes():
            raise RuntimeError('Preregistration changed')
    samples, families = [], []
    for path in LEDGER.glob('*SCORED.jsonl'):
        for line in path.read_text().splitlines():
            record = json.loads(line)
            if record.get('sample_id') == SAMPLE:
                samples.append(path.name)
            if record.get('family_id') == FAMILY:
                families.append(path.name)
    if set(samples) != {'NFL_R27834_OL_SNAP_RECENCY_SCORED.jsonl', 'NFL_R27835_OL_PAIR_SCORED.jsonl'} or len(samples) != 2:
        raise RuntimeError(f'Unexpected sample scores: {samples}')
    if families != ['NFL_R27835_OL_PAIR_SCORED.jsonl']:
        raise RuntimeError(f'Unexpected family scores: {families}')
    if [sha(path) for path in mod.INPUTS] != mod.EXPECTED:
        raise RuntimeError('Source hashes changed')


def pairs(x):
    cols = ['game_id', 'team', 'season', 'pfr_player_id', 'candidate', 'y']
    if x.duplicated(['game_id', 'pfr_player_id']).any():
        raise ValueError('Duplicate player-game')
    a = x[cols].merge(x[cols], on=['game_id','team','season'], suffixes=('_1','_2'), validate='many_to_many')
    a = a.loc[a.pfr_player_id_1 < a.pfr_player_id_2].copy()
    p, q = a.candidate_1.to_numpy(float), a.candidate_2.to_numpy(float)
    a['baseline'] = p*q
    a['candidate'] = p*q*(1+.25*(1-p)*(1-q))
    a['y'] = (a.y_1*a.y_2).astype(int)
    return a


def calculate(x, draws=5000, seed=27839):
    p, q, y = x.baseline.to_numpy(float), x.candidate.to_numpy(float), x.y.to_numpy(int)
    codes, games = pd.factorize(x.game_id, sort=True)
    n = len(games)
    if n < 2 or len(np.unique(y)) != 2 or not (((0 < p)&(p < 1)&(0 < q)&(q < 1)).all()):
        raise ValueError('Insufficient classes/games or invalid probabilities')
    weights = np.random.default_rng(seed).multinomial(n, np.full(n,1/n), size=draws)
    denominator = weights @ np.bincount(codes, minlength=n)
    scores, pvalues = [], []
    for metric in ('brier', 'log_loss'):
        if metric == 'brier':
            old, new = (p-y)**2, (q-y)**2
        else:
            old = -(y*np.log(p)+(1-y)*np.log1p(-p))
            new = -(y*np.log(q)+(1-y)*np.log1p(-q))
        difference = new-old
        point = float(difference.mean())
        bootstrap = (weights @ np.bincount(codes, weights=difference, minlength=n))/denominator
        pvalues.append((1+int((np.abs(bootstrap-point) >= abs(point)).sum()))/(draws+1))
        scores.append({'metric':metric, 'baseline':float(old.mean()), 'candidate':float(new.mean()), 'difference':point, 'ci95':np.quantile(bootstrap,[.025,.975]).tolist()})
    previous=0.
    for rank, idx in enumerate(np.argsort(pvalues)):
        previous=max(previous,min(1.,(len(pvalues)-rank)*pvalues[idx]))
        scores[idx]['holm_p']=float(previous)
    band=(q>=.7)&(q<=.9)
    return {'n_pairs':len(x),'n_games':n,'n_team_games':len(x[['game_id','team']].drop_duplicates()),
            'seasons':{str(k):{'pairs':len(v),'games':int(v.game_id.nunique())} for k,v in x.groupby('season')},
            'baseline_mean':float(p.mean()),'candidate_mean':float(q.mean()),'hit_rate':float(y.mean()),
            'band_n':int(band.sum()),'band_mean':float(q[band].mean()) if band.any() else None,
            'band_hit':float(y[band].mean()) if band.any() else None,'scores':scores}


def main():
    mod=helper_module()
    custody(mod)
    frames=[pd.read_csv(path,usecols=mod.COLS,low_memory=False) for path in mod.INPUTS]
    for year, frame in zip(range(2020,2026),frames):
        if not pd.to_numeric(frame.season,errors='coerce').eq(year).all():
            raise ValueError('Source year mismatch')
    appearances, counts=mod.prepare(pd.concat(frames,ignore_index=True))
    if len(appearances)!=5211 or appearances.game_id.nunique()!=540:
        raise RuntimeError('Prior appearance cohort counts differ')
    paired=pairs(appearances)
    if len(paired)!=11857 or paired.game_id.nunique()!=534:
        raise RuntimeError('Prior pair cohort counts differ')
    result=calculate(paired)
    result['source_appearance_counts']=counts
    result['source_sha256']=mod.EXPECTED
    if sha(HELPER)!=HELPER_HASH or [sha(path) for path in mod.INPUTS]!=mod.EXPECTED:
        raise RuntimeError('Source changed during scoring')
    (HERE/'results.json').write_text(json.dumps(result,indent=2)+'\n')
    record={'record_type':'scored_look','status':'SCORED','round':27839,'family_id':FAMILY,'sample_id':SAMPLE,
            'family_look_index':2,'sample_look_index':3,'max_scored_looks':3,'counts_toward_family_cap':True,
            'prereg_commit':COMMIT,'n_pairs':result['n_pairs'],'n_games':result['n_games'],'holm_tests':2,
            'report_path':str((HERE/'REPORT.md').relative_to(ROOT)),'results_path':str((HERE/'results.json').relative_to(ROOT)),
            'note':'Final sample look; sample and subsets closed. Exposed historical pairs conditional on participation; no prices or promotion.'}
    SCORED.write_text(json.dumps(record,sort_keys=True)+'\n')
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    main()
