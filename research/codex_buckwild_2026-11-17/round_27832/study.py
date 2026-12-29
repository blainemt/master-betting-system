"""One-shot retrospective test; no database or forward-cohort access."""
from pathlib import Path
import importlib.util
import json
import subprocess
import warnings

import numpy as np
import pandas as pd
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
LEDGER = ROOT / 'research/codex_manager/look_ledger'
HELPER = HERE.parent / 'round_27831/study.py'
spec = importlib.util.spec_from_file_location('r27831', HELPER)
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
FAMILY = 'ncaab|team_points_70|turnover_steal_interaction'
SAMPLE = 'NCAAB-TEAM-SCORE-70-2025-2026-PRIOR10'
PRIOR = 'NCAAB_R27831_TEAM_TEMPO_SCORED.jsonl'
SCORED = LEDGER / 'NCAAB_R27832_TURNOVER_STEAL_SCORED.jsonl'
FEATURES = ['own_score', 'opp_allowed', 'own_pace', 'opp_pace', 'prior_turnover', 'opp_steal']


def prepare(frame):
    f = frame.copy()
    steals = pd.to_numeric(f.steals, errors='coerce')
    bad = ~np.isfinite(steals) | (steals < 0) | (steals != np.floor(steals))
    bad_ids = f.loc[bad, 'game_id'].unique()
    f = f[~f.game_id.isin(bad_ids)].copy()
    d, counts = base.prepare(f)
    stat = f.loc[f.game_id.isin(d.game_id), ['game_id', 'team_id', 'steals']]
    d = d.merge(stat, on=['game_id', 'team_id'], validate='one_to_one')
    d['turnover_rate'] = d.turnovers / d.pace
    d['steal_rate'] = d.steals / d.pace
    for col, output in [('turnover_rate', 'prior_turnover'), ('steal_rate', 'prior_steal')]:
        d[output] = d.groupby('team_id', sort=False)[col].transform(lambda x: x.shift().rolling(10, min_periods=5).mean())
    opp = d[['game_id', 'team_id', 'prior_steal']].rename(columns={'team_id':'opp_id', 'prior_steal':'opp_steal'})
    d = d.merge(opp, left_on=['game_id', 'opponent_team_id'], right_on=['game_id', 'opp_id'], validate='one_to_one')
    d['interaction'] = d.prior_turnover * d.opp_steal
    valid = np.isfinite(d[FEATURES + ['interaction']]).all(axis=1)
    d = d[valid.groupby(d.game_id).transform('all')].copy()
    if not d.groupby('game_id').size().eq(2).all():
        raise ValueError('incomplete game')
    counts.update({'invalid_steal_games': len(bad_ids), 'interaction_eligible_rows': len(d)})
    return d, counts


def forecasts(d):
    out=[]
    for season in (2025, 2026):
        train=d[d.season < season]
        test=d[d.season == season]
        if train.empty or test.empty or train.y.nunique() != 2:
            raise ValueError('empty fold or missing class')
        r=test[['game_id', 'team_id', 'season', 'y']].copy()
        for name, features in [('baseline', FEATURES), ('candidate', FEATURES + ['interaction'])]:
            scaler=StandardScaler().fit(train[features])
            if np.any(scaler.var_ <= 0):
                raise ValueError('constant feature')
            with warnings.catch_warnings():
                warnings.simplefilter('error', ConvergenceWarning)
                model=LogisticRegression(C=.1, solver='lbfgs', max_iter=1000).fit(scaler.transform(train[features]), train.y)
            r[name]=model.predict_proba(scaler.transform(test[features]))[:,1]
        r['train_n']=len(train)
        out.append(r)
    return pd.concat(out, ignore_index=True)


def custody():
    if (HERE/'results.json').exists() or SCORED.exists():
        raise RuntimeError('already scored')
    for path in (HERE/'PREREG.md', LEDGER/'NCAAB_R27832_TURNOVER_STEAL_LOOK.jsonl'):
        if subprocess.check_output(['git', 'show', f'adc7d441b:{path.relative_to(ROOT)}'], cwd=ROOT) != path.read_bytes():
            raise RuntimeError('registration changed')
    if base.sha(HELPER) != '17f3b42d21d7aae5ae60ee03f18c622bb0a1171e4da028e81b408830c63be34a':
        raise RuntimeError('helper changed')
    prior=[]
    for path in LEDGER.glob('*_SCORED.jsonl'):
        for line in path.read_text().splitlines():
            rec=json.loads(line)
            if rec.get('family_id') == FAMILY:
                raise RuntimeError('family already scored')
            if rec.get('sample_id') == SAMPLE:
                prior.append(path.name)
    if prior != [PRIOR]:
        raise RuntimeError(f'unexpected prior sample looks: {prior}')
    if [base.sha(p) for p in base.INPUTS] != base.EXPECTED:
        raise RuntimeError('source changed')


def main():
    custody()
    cols=['game_id','season','season_type','game_date','team_id','opponent_team_id','team_score','opponent_team_score','field_goals_attempted','free_throws_attempted','offensive_rebounds','turnovers','steals']
    frame=pd.concat([pd.read_parquet(p, columns=cols) for p in base.INPUTS], ignore_index=True)
    d, counts=prepare(frame)
    pred=forecasts(d)
    if [base.sha(p) for p in base.INPUTS] != base.EXPECTED:
        raise RuntimeError('source changed during processing')
    result=base.calculate(pred, draws=5000, seed=27832)
    result.update({'source_sha256':dict(zip(map(str,base.INPUTS),base.EXPECTED)), 'counts':counts, 'family_id':FAMILY, 'sample_id':SAMPLE})
    with (HERE/'results.json').open('x') as f:
        json.dump(result, f, indent=2)
        f.write('\n')
    print(json.dumps(result, indent=2))

if __name__ == '__main__':
    main()
