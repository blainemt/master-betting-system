"""One-shot registered, retrospective college team-score tempo study."""
from pathlib import Path
import hashlib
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
FAMILY = 'ncaab|team_points_70|prior_possession_tempo'
SAMPLE = 'NCAAB-TEAM-SCORE-70-2025-2026-PRIOR10'
EXPECTED = ['35d8cfd907050331115f3a1c671e1e118396e10738b6079e8955a919977907c9', '9b136d22d106178f5c0143b884a5d107f0b51d2e074e5374df25eb986eb78a18', 'f805e10b5090910e4a7355be6e0e0b5ff2989a6e86a6b3d6500c27c34e04bf4a', '8ab1efb4ca4b2c3ee43724535be4e990194c0564abed1955546394c3cc31db0c']
INPUTS = [ROOT / f'data/cbb/team_box_{year}.parquet' for year in range(2023, 2027)]
FEATURES = ['own_score', 'opp_allowed', 'own_pace', 'opp_pace']


def prepare(frame):
    cols = ['game_id','season','season_type','game_date','team_id','opponent_team_id','team_score','opponent_team_score','field_goals_attempted','free_throws_attempted','offensive_rebounds','turnovers']
    d = frame[cols].copy()
    count_input = len(d)
    for c in cols:
        if c != 'game_date':
            d[c] = pd.to_numeric(d[c], errors='coerce')
    d['game_date'] = pd.to_datetime(d.game_date, errors='coerce')
    numeric = [c for c in cols if c != 'game_date']
    valid = np.isfinite(d[numeric]).all(axis=1) & d.game_date.notna() & d.season_type.eq(2)
    valid &= (d[numeric] >= 0).all(axis=1) & (d[numeric] == np.floor(d[numeric])).all(axis=1)
    valid &= (d[['game_id','team_id','opponent_team_id']] > 0).all(axis=1)
    d['pace'] = d.field_goals_attempted - d.offensive_rebounds + d.turnovers + 0.44 * d.free_throws_attempted
    valid &= d.pace.gt(0) & d.team_id.ne(d.opponent_team_id)
    # A bad row invalidates the whole game, including a missing or duplicate team.
    d['valid'] = valid
    groups = d.groupby('game_id', dropna=False)
    valid_game = groups.valid.transform('all') & groups.game_id.transform('size').eq(2)
    valid_game &= groups.season.transform('nunique').eq(1) & groups.game_date.transform('nunique').eq(1)
    d = d[valid_game].copy()
    other = d[['game_id','team_id','opponent_team_id','team_score','opponent_team_score']].rename(columns={'team_id':'other_id','opponent_team_id':'other_opp','team_score':'other_score','opponent_team_score':'other_opp_score'})
    d = d.merge(other, on='game_id', validate='many_to_many')
    d = d[(d.team_id == d.other_opp) & (d.opponent_team_id == d.other_id) & (d.team_score == d.other_opp_score) & (d.opponent_team_score == d.other_score)].copy()
    d = d[d.groupby('game_id').game_id.transform('size').eq(2)].copy()
    # Ambiguous same-date game ordering removes both teams in affected games.
    conflict = d.duplicated(['team_id','game_date'], keep=False)
    conflict_games = d.loc[conflict, 'game_id'].unique()
    d = d[~d.game_id.isin(conflict_games)].sort_values(['team_id','game_date','game_id']).copy()
    for col, out in [('team_score','own_score'), ('opponent_team_score','allowed'), ('pace','own_pace')]:
        d[out] = d.groupby('team_id', sort=False)[col].transform(lambda x: x.shift().rolling(10, min_periods=5).mean())
    matching = d[['game_id','team_id','allowed','own_pace']].rename(columns={'team_id':'other_id','allowed':'opp_allowed','own_pace':'opp_pace'})
    d = d.merge(matching, left_on=['game_id','opponent_team_id'], right_on=['game_id','other_id'], validate='one_to_one', suffixes=('','_match'))
    d = d.dropna(subset=FEATURES).copy()
    if not np.isfinite(d[FEATURES].to_numpy()).all():
        raise ValueError('nonfinite history')
    d['y'] = (d.team_score >= 70).astype(int)
    return d, {'input_rows':count_input, 'eligible_rows':len(d), 'conflict_games':len(conflict_games)}


def forecasts(d):
    out = []
    for season in (2025, 2026):
        train = d[d.season < season]
        test = d[d.season == season]
        if train.empty or test.empty or train.y.nunique() != 2:
            raise ValueError('empty train/test or missing class')
        result = test[['game_id','team_id','season','y']].copy()
        for name, features in [('baseline', FEATURES[:2]), ('candidate', FEATURES)]:
            scaler = StandardScaler().fit(train[features])
            if np.any(scaler.var_ <= 0):
                raise ValueError('zero variance training feature')
            with warnings.catch_warnings():
                warnings.simplefilter('error', ConvergenceWarning)
                model = LogisticRegression(C=.1, solver='lbfgs', max_iter=1000).fit(scaler.transform(train[features]), train.y)
            result[name] = model.predict_proba(scaler.transform(test[features]))[:, 1]
        result['train_n'] = len(train)
        out.append(result)
    return pd.concat(out, ignore_index=True)


def calculate(z, draws=5000, seed=27831):
    if z.empty or z.game_id.nunique() < 2:
        raise ValueError('insufficient games')
    y = z.y.to_numpy(float); a = z.baseline.to_numpy(float); b = z.candidate.to_numpy(float)
    if not (np.isfinite(a).all() and np.isfinite(b).all() and ((a>=0)&(a<=1)&(b>=0)&(b<=1)).all()):
        raise ValueError('invalid probabilities')
    ids, games = pd.factorize(z.game_id, sort=True); n = len(games)
    lengths = np.bincount(ids, minlength=n)
    scores = []
    for metric in ('brier', 'log_loss'):
        if metric == 'brier':
            base, cand = (a-y)**2, (b-y)**2
        else:
            aa, bb = np.clip(a,.001,.999), np.clip(b,.001,.999)
            base = -y*np.log(aa)-(1-y)*np.log1p(-aa)
            cand = -y*np.log(bb)-(1-y)*np.log1p(-bb)
        diff = cand-base
        scores.append({'metric':metric, 'baseline':float(base.mean()), 'candidate':float(cand.mean()), 'difference':float(diff.mean()), 'group_sums':np.bincount(ids,weights=diff,minlength=n)})
    rng = np.random.default_rng(seed)
    batches = [[] for _ in scores]
    for start in range(0, draws, 100):
        w = rng.multinomial(n, np.full(n,1/n), size=min(100,draws-start))
        denom = w @ lengths
        for k, score in enumerate(scores):
            batches[k].extend((w @ score['group_sums'] / denom).tolist())
    for score, samples in zip(scores, batches):
        boot = np.asarray(samples); delta = score['difference']
        score['ci95'] = np.quantile(boot,[.025,.975]).tolist()
        score['raw_p'] = (1+int(np.count_nonzero(np.abs(boot-delta)>=abs(delta))))/(draws+1)
        del score['group_sums']
    p = np.array([s['raw_p'] for s in scores]); running = 0.
    for rank, i in enumerate(np.argsort(p)):
        running = max(running,min(1.,(len(p)-rank)*p[i])); scores[i]['holm_p'] = float(running)
    band = (b >= .70) & (b <= .90)
    return {'rows':len(z), 'games':n, 'season_rows':{str(k):int(v) for k,v in z.groupby('season').size().items()}, 'training_rows':{str(int(k)):int(v.train_n.iloc[0]) for k,v in z.groupby('season')}, 'mean_baseline':float(a.mean()), 'mean_candidate':float(b.mean()), 'hit_rate':float(y.mean()), 'band_n':int(band.sum()), 'band_probability':float(b[band].mean()) if band.any() else None, 'band_hit_rate':float(y[band].mean()) if band.any() else None, 'scores':scores}


def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''): h.update(chunk)
    return h.hexdigest()


def custody():
    if (HERE/'results.json').exists() or (LEDGER/'NCAAB_R27831_TEAM_TEMPO_SCORED.jsonl').exists():
        raise RuntimeError('already scored')
    for p in (HERE/'PREREG.md', LEDGER/'NCAAB_R27831_TEAM_TEMPO_LOOK.jsonl'):
        if subprocess.check_output(['git','show',f'823bd5188:{p.relative_to(ROOT)}'],cwd=ROOT) != p.read_bytes():
            raise RuntimeError('registration changed')
    for p in LEDGER.glob('*_SCORED.jsonl'):
        for line in p.read_text().splitlines():
            rec=json.loads(line)
            if rec.get('family_id') == FAMILY or rec.get('sample_id') == SAMPLE:
                raise RuntimeError(f'prior family/sample record {p}')
    if [sha(p) for p in INPUTS] != EXPECTED:
        raise RuntimeError('source changed')


def main():
    custody()
    cols=['game_id','season','season_type','game_date','team_id','opponent_team_id','team_score','opponent_team_score','field_goals_attempted','free_throws_attempted','offensive_rebounds','turnovers']
    frame = pd.concat([pd.read_parquet(p, columns=cols) for p in INPUTS], ignore_index=True)
    data, counts = prepare(frame)
    pred = forecasts(data)
    if [sha(p) for p in INPUTS] != EXPECTED:
        raise RuntimeError('source changed during processing')
    result = calculate(pred)
    result.update({'source_sha256':dict(zip(map(str,INPUTS),EXPECTED)), 'counts':counts, 'family_id':FAMILY, 'sample_id':SAMPLE})
    (HERE/'results.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result, indent=2))

if __name__ == '__main__':
    main()
