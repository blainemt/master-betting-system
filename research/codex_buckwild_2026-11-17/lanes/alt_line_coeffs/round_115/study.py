"""Registered exposed historical NCAAB spread research; paper only."""
import hashlib
import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.special import expit, logit, ndtr

HERE = Path(__file__).resolve().parent
LEDGER = Path('research/codex_manager/look_ledger/FROZEN_LOOKS.jsonl')
SAMPLE = 'NCAAB-PLAYER-POINTS-ENCODED-2024-R113'
spec = importlib.util.spec_from_file_location('r111', HERE.parent / 'round_111/study.py')
r111 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r111)
TERMS = ('b2b', 'form', 'matchup', 'coaching')


def team_states(games):
    history = {}
    records = []
    alpha = 1 - 2 ** (-1 / 3)
    for row in games.itertuples(index=False):
        day = row.game_date.date()
        hist = history.setdefault(row.team_id, [])
        prior = [h for h in hist if (day - h[0]).days >= 2][-10:]
        entry = {'game_id': row.game_id, 'team_id': row.team_id,
                 'b2b': float(any((day - h[0]).days == 1 for h in hist)),
                 'margin_mean': np.nan, 'margin_var': np.nan, 'form': np.nan, 'allowed': np.nan}
        if len(prior) >= 7:
            points = np.array([h[1] for h in prior], dtype=float)
            allowed = np.array([h[2] for h in prior], dtype=float)
            margins = points - allowed
            ew = points[0]
            for value in points[1:]:
                ew = (1 - alpha) * ew + alpha * value
            entry.update(margin_mean=float(margins.mean()), margin_var=float(margins.var(ddof=1)),
                         form=float(np.clip(np.log((ew + 1) / (points.mean() + 1)), -1, 1)),
                         allowed=float(allowed.mean()))
        records.append(entry)
        hist.append((day, float(row.team_score), float(row.opponent_team_score)))
    return pd.DataFrame(records)


def assemble(raw):
    games, conflicts = r111.prepare(raw)
    states = team_states(games)
    own = games.merge(states, on=['game_id', 'team_id'], validate='one_to_one')
    opp = states.rename(columns={c: 'opp_' + c for c in states.columns if c != 'game_id'})
    own = own.merge(opp, left_on=['game_id', 'opponent_team_id'],
                    right_on=['game_id', 'opp_team_id'], validate='one_to_one')
    own = own[(own.team_id < own.opponent_team_id)].dropna(
        subset=['margin_mean', 'margin_var', 'form', 'allowed', 'opp_margin_mean',
                'opp_margin_var', 'opp_form', 'opp_allowed']).copy()
    own['mu'] = (own.margin_mean - own.opp_margin_mean) / 2
    own['sigma'] = np.maximum(14., np.sqrt((own.margin_var + own.opp_margin_var) / 2))
    own['b2b'] = own.b2b - own.opp_b2b
    own['form'] = own.form - own.opp_form
    own['matchup'] = np.clip((own.opp_allowed - own.allowed) / 20, -2, 2)
    own['coaching'] = np.nan
    events = []
    for line in (-10.5, 10.5):
        x = own.copy()
        x['line'] = line
        x['p'] = np.clip(1 - ndtr((line - x.mu) / x.sigma), .001, .999)
        x['y'] = ((x.team_score - x.opponent_team_score) > line).astype(int)
        events.append(x)
    return pd.concat(events, ignore_index=True), conflicts


def score(rows):
    evaluation = rows[rows.season.eq(2024)]
    months = sorted(evaluation.game_date.dt.to_period('M').unique())
    output = {'evaluation_months': [str(m) for m in months], 'families': {}}
    metrics = []
    for term in TERMS:
        if term == 'coaching':
            output['families'][term] = {'status': 'unavailable: no dated coaching history'}
            metrics.extend([None, None])
            continue
        parts, folds, last_train = [], [], None
        for month in months:
            first = month.to_timestamp()
            train = rows[(rows.game_date < first - pd.Timedelta(days=1)) & rows[term].notna()]
            test = evaluation[(evaluation.game_date.dt.to_period('M') == month) & evaluation[term].notna()].copy()
            info = {'month': str(month), 'training_events': len(train),
                    'training_games': int(train.game_id.nunique()), 'evaluation_events': len(test),
                    'evaluation_games': int(test.game_id.nunique())}
            if len(train) < 100 or train.game_id.nunique() < 20 or train.y.nunique() < 2 or train[term].nunique() < 2 or not len(test):
                info['status'] = 'unavailable: gate'; folds.append(info); continue
            try:
                beta = r111.fit(train, term)
            except ValueError:
                info['status'] = 'unavailable: fitting'; folds.append(info); continue
            test['effect'] = beta * test[term]
            parts.append(test); last_train = train
            info.update(status='scored', coefficient=beta); folds.append(info)
        if not parts:
            output['families'][term] = {'status': 'unavailable: no folds', 'folds': folds}
            metrics.extend([None, None]); continue
        test = pd.concat(parts, ignore_index=True)
        comparison = r111.compare(test, 1., 'effect', draws=5000, seed=11502)
        p = test.p.to_numpy(); y = test.y.to_numpy()
        candidate = np.clip(expit(logit(p) + test.effect.to_numpy()), .001, .999)
        diffs = ((-y*np.log(candidate)-(1-y)*np.log1p(-candidate))-(-y*np.log(p)-(1-y)*np.log1p(-p)),
                 (candidate-y)**2-(p-y)**2)
        for m, diff in zip(comparison, diffs):
            if np.ptp(diff) < 1e-14:
                m['_p'] = 1.; m['ci95'] = None; m['inference'] = 'unavailable: degenerate'
        output['families'][term] = {'status': 'scored', 'folds': folds,
                                   'evaluation_events': len(test), 'evaluation_games': int(test.game_id.nunique()),
                                   'last_fold_coefficient_ci': r111.coefficient_interval(last_train, term, draws=500, seed=11501),
                                   'metrics': comparison}
        metrics.extend(comparison)
    for metric, adjusted in zip(metrics, r111.holm([1 if x is None else x['_p'] for x in metrics])):
        if metric is not None:
            del metric['_p']; metric['holm_p'] = float(adjusted)
    return output


def main():
    if (HERE / 'results.json').exists():
        raise RuntimeError('look already scored')
    records = [json.loads(x) for x in LEDGER.read_text().splitlines() if x.strip()]
    if sum(r.get('round') == 115 and r.get('status') == 'PLANNED_EXPLORATORY' for r in records) != 1:
        raise RuntimeError('planned look missing or duplicated')
    if sum(r.get('sample_id') == SAMPLE and str(r.get('status', '')).startswith('SCORED') for r in records) != 2:
        raise RuntimeError('unexpected overlap count')
    frames, hashes = [], {}
    for year in (2023, 2024):
        path = Path(f'data/cbb/team_box_{year}.parquet')
        frame = pq.read_table(path, columns=r111.COLS).to_pandas()
        hashes[str(path)] = hashlib.sha256(pd.util.hash_pandas_object(frame, index=False).values.tobytes()).hexdigest()
        frames.append(frame)
    rows, conflicts = assemble(pd.concat(frames, ignore_index=True))
    result = score(rows)
    result.update(source_selected_rows_sha256=hashes, assembled_events=len(rows), conflicting_games_removed=conflicts)
    (HERE / 'results.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
