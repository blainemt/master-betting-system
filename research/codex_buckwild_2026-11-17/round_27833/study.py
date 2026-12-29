"""One-shot preregistered college scoring comparison; historical files only."""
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
FAMILY = 'ncaab|team_points_70|three_attempt_foul_interaction'
SAMPLE = 'NCAAB-TEAM-SCORE-70-2025-2026-PRIOR10'
FEATURES = ['own_score', 'opp_allowed', 'own_pace', 'opp_pace', 'prior_three_share', 'opp_foul_rate']
SCORED = LEDGER / 'NCAAB_R27833_THREE_FOUL_SCORED.jsonl'


def prepare(frame):
    f = frame.copy()
    threes = pd.to_numeric(f.three_point_field_goals_attempted, errors='coerce')
    fga = pd.to_numeric(f.field_goals_attempted, errors='coerce')
    fouls = pd.to_numeric(f.fouls, errors='coerce')
    bad = (~np.isfinite(threes) | (threes < 0) | (threes != np.floor(threes)) |
           ~np.isfinite(fga) | (fga <= 0) | (threes > fga) |
           ~np.isfinite(fouls) | (fouls < 0) | (fouls != np.floor(fouls)))
    bad_ids = f.loc[bad, 'game_id'].unique()
    f = f[~f.game_id.isin(bad_ids)].copy()
    d, counts = base.prepare(f)
    stats = f.loc[f.game_id.isin(d.game_id), ['game_id','team_id','three_point_field_goals_attempted','fouls']]
    d = d.merge(stats, on=['game_id','team_id'], validate='one_to_one')
    d = d.sort_values(['team_id','game_date','game_id']).copy()
    d['three_share'] = d.three_point_field_goals_attempted / d.field_goals_attempted
    d['foul_rate'] = d.fouls / d.pace
    for col, out in [('three_share','prior_three_share'), ('foul_rate','prior_foul_rate')]:
        d[out] = d.groupby('team_id', sort=False)[col].transform(lambda x: x.shift().rolling(10, min_periods=5).mean())
    opp = d[['game_id','team_id','prior_foul_rate']].rename(columns={'team_id':'opp_id','prior_foul_rate':'opp_foul_rate'})
    d = d.merge(opp, left_on=['game_id','opponent_team_id'], right_on=['game_id','opp_id'], validate='one_to_one')
    d['interaction'] = d.prior_three_share * d.opp_foul_rate
    valid = np.isfinite(d[FEATURES + ['interaction']]).all(axis=1)
    d = d[valid.groupby(d.game_id).transform('all')].copy()
    if not d.groupby('game_id').size().eq(2).all():
        raise ValueError('incomplete game')
    counts.update({'invalid_three_or_foul_games':len(bad_ids), 'interaction_eligible_rows':len(d)})
    return d, counts


def forecasts(d):
    out = []
    for season in (2025, 2026):
        train, test = d[d.season < season], d[d.season == season]
        if train.empty or test.empty or train.y.nunique() != 2:
            raise ValueError('empty fold or missing class')
        r = test[['game_id','team_id','season','y']].copy()
        for name, feats in [('baseline', FEATURES), ('candidate', FEATURES + ['interaction'])]:
            scaler = StandardScaler().fit(train[feats])
            if np.any(scaler.var_ <= 0):
                raise ValueError('constant feature')
            with warnings.catch_warnings():
                warnings.simplefilter('error', ConvergenceWarning)
                model = LogisticRegression(C=.1, solver='lbfgs', max_iter=1000).fit(scaler.transform(train[feats]), train.y)
            r[name] = model.predict_proba(scaler.transform(test[feats]))[:,1]
        r['train_n'] = len(train)
        out.append(r)
    return pd.concat(out, ignore_index=True)


def custody():
    if (HERE/'results.json').exists() or SCORED.exists():
        raise RuntimeError('already scored')
    for p in (HERE/'PREREG.md', LEDGER/'NCAAB_R27833_THREE_FOUL_LOOK.jsonl'):
        if subprocess.check_output(['git','show',f'8ee570d03:{p.relative_to(ROOT)}'], cwd=ROOT) != p.read_bytes():
            raise RuntimeError('registration changed')
    if base.sha(HELPER) != '17f3b42d21d7aae5ae60ee03f18c622bb0a1171e4da028e81b408830c63be34a':
        raise RuntimeError('helper changed')
    prior = []
    for p in LEDGER.glob('*_SCORED.jsonl'):
        for line in p.read_text().splitlines():
            rec = json.loads(line)
            if rec.get('family_id') == FAMILY:
                raise RuntimeError('family already scored')
            if rec.get('sample_id') == SAMPLE:
                prior.append(p.name)
    expected = ['NCAAB_R27831_TEAM_TEMPO_SCORED.jsonl', 'NCAAB_R27832_TURNOVER_STEAL_SCORED.jsonl']
    if sorted(prior) != sorted(expected):
        raise RuntimeError(f'unexpected prior sample looks: {prior}')
    if [base.sha(p) for p in base.INPUTS] != base.EXPECTED:
        raise RuntimeError('source changed')


def main():
    custody()
    cols = ['game_id','season','season_type','game_date','team_id','opponent_team_id','team_score','opponent_team_score','field_goals_attempted','free_throws_attempted','offensive_rebounds','turnovers','three_point_field_goals_attempted','fouls']
    f = pd.concat([pd.read_parquet(p, columns=cols) for p in base.INPUTS], ignore_index=True)
    d, counts = prepare(f)
    pred = forecasts(d)
    if [base.sha(p) for p in base.INPUTS] != base.EXPECTED:
        raise RuntimeError('source changed during processing')
    result = base.calculate(pred, draws=5000, seed=27833)
    result.update({'source_sha256':dict(zip(map(str,base.INPUTS),base.EXPECTED)), 'counts':counts, 'family_id':FAMILY, 'sample_id':SAMPLE})
    with (HERE/'results.json').open('x') as f:
        json.dump(result, f, indent=2)
        f.write('\n')
    print(json.dumps(result, indent=2))

if __name__ == '__main__':
    main()
