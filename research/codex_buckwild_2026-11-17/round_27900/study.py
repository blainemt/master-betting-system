"""R27900 historical clock study. Run once only after preregistration."""
from collections import Counter
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import json
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
SOURCE = ROOT / 'research/ideas/data_dig/clean/nfl_play_by_play_2025.parquet'
EXPECTED = '79e2e57c5fab184a45b4040287a0b624b02b058be3a829550ff76d48f7c5d633'
BOUNDARIES = (900, 1800, 2700, 3300)
PATH = HERE.parent / 'round_27894/clock_harness.py'
spec = spec_from_file_location('clock_harness', PATH)
clock = module_from_spec(spec)
spec.loader.exec_module(clock)
COLUMNS = ['play_id','game_id','home_team','away_team','season_type','week',
           'posteam','defteam','game_date','game_seconds_remaining','qtr','down',
           'posteam_score','defteam_score','home_score','away_score','spread_line']


def make_game(df):
    """Convert one game's records to fixed pre-play states, or explain rejection."""
    for name in ('game_id','home_team','away_team','week','game_date','spread_line','home_score','away_score'):
        if df[name].isna().any() or df[name].nunique() != 1:
            return None, 'missing_or_inconsistent_identity_or_result'
    home, away = df.home_team.iloc[0], df.away_team.iloc[0]
    if home == away:
        return None, 'invalid_teams'
    hs, aws = df.home_score.iloc[0], df.away_score.iloc[0]
    if hs == aws:
        return None, 'tied_final'
    eligible = df[(df.qtr.between(1,4)) & (df.down.between(1,4)) &
                  df.posteam.notna() & df.defteam.notna() & df.posteam_score.notna() &
                  df.defteam_score.notna() & df.game_seconds_remaining.notna() & df.play_id.notna()].copy()
    if eligible.play_id.duplicated().any():
        return None, 'duplicate_play_id'
    eligible = eligible.sort_values('play_id')
    if (eligible.game_seconds_remaining.diff().dropna() > 0).any():
        return None, 'clock_reversal'
    out, selected = [], set()
    for boundary in BOUNDARIES:
        matches = eligible[eligible.game_seconds_remaining <= 3600-boundary]
        if matches.empty:
            return None, 'missing_boundary'
        row = matches.iloc[0]
        if row.play_id in selected:
            return None, 'duplicate_boundary_play'
        selected.add(row.play_id)
        if {row.posteam, row.defteam} != {home, away}:
            return None, 'invalid_possession'
        home_ball = int(row.posteam == home)
        margin = row.posteam_score-row.defteam_score if home_ball else row.defteam_score-row.posteam_score
        if row.posteam_score < 0 or row.defteam_score < 0:
            return None, 'invalid_score'
        out.append({'game_id':row.game_id, 'state_id':str(boundary), 'date':str(row.game_date),
                    'week':int(row.week), 'home_win':int(hs > aws), 'score_diff':float(margin),
                    'seconds_remaining':float(row.game_seconds_remaining), 'home_possession':home_ball,
                    'period':int(row.qtr), 'home_spread':float(row.spread_line)})
    try:
        clock._validated(out)
    except (ValueError, TypeError):
        return None, 'invalid_state'
    return out, None


def predict(rows):
    predictions, folds = [], []
    for week in range(5,19):
        train = [r for r in rows if r['week'] < week]
        test = [r for r in rows if r['week'] == week]
        train_n = len({r['game_id'] for r in train})
        if train_n < 40 or len({r['home_win'] for r in train}) != 2:
            continue
        models = []
        for use_clock in (False,True):
            m = LogisticRegression(C=1.0,solver='lbfgs',max_iter=2000)
            m.fit([clock._features(r,use_clock) for r in train], [r['home_win'] for r in train],
                  sample_weight=clock._weights(train))
            models.append(m)
        for r in test:
            p = [float(m.predict_proba([clock._features(r,c)])[0,1]) for m,c in zip(models,(False,True))]
            predictions.append({k:r[k] for k in ('game_id','state_id','date','home_win')} |
                               {'no_clock':p[0], 'clock':p[1]})
        folds.append({'week':week,'train_games':train_n,'test_games':len({r['game_id'] for r in test})})
    return predictions, folds


def run():
    if (HERE/'results.json').exists():
        raise RuntimeError('existing result: no rerun')
    if sha256(SOURCE.read_bytes()).hexdigest() != EXPECTED:
        raise RuntimeError('source hash mismatch')
    df = pd.read_parquet(SOURCE, columns=COLUMNS)
    df = df[(df.season_type == 'REG') & df.week.between(1,18)]
    if df.game_id.isna().any():
        raise RuntimeError('missing game identity')
    rows, counts = [], Counter()
    for _, group in df.groupby('game_id',sort=True):
        state, reason = make_game(group)
        if reason:
            counts[reason] += 1
        else:
            rows.extend(state)
            counts['accepted'] += 1
    preds, folds = predict(rows)
    if len({r['game_id'] for r in preds}) < 100:
        raise RuntimeError('fewer than 100 test games')
    result = clock.compare(preds, draws=5000, seed=27900)
    game_outcomes = {r['game_id']:r['home_win'] for r in preds}
    selected = [r for r in preds if .70 <= r['clock'] <= .90]
    result.update({'source_sha256':EXPECTED,'source_exclusions':dict(counts),'folds':folds,
        'home_win_rate':float(np.mean(list(game_outcomes.values()))),
        'mean_clock_forecast':float(np.mean([r['clock'] for r in preds])),
        'mean_no_clock_forecast':float(np.mean([r['no_clock'] for r in preds])),
        'clock_70_90':{'n_states':len(selected),'n_games':len({r['game_id'] for r in selected}),
                       'mean_p':float(np.mean([r['clock'] for r in selected])) if selected else None,
                       'hit_rate':float(np.mean([r['home_win'] for r in selected])) if selected else None}})
    (HERE/'results.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    print(json.dumps(result,indent=2,sort_keys=True))

if __name__ == '__main__':
    run()
