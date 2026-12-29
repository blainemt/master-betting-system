"""Exploratory coherent matchup x baseline-favorite interaction, paper only."""
import hashlib
import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.optimize import minimize
from scipy.special import expit, logit

HERE = Path(__file__).resolve().parent
LEDGER = Path('research/codex_manager/look_ledger/FROZEN_LOOKS.jsonl')
SAMPLE = 'NCAAB-TEAM-TOTAL-2022-23-R116'
FAMILY = 'ncaab|team_total_alt|matchup_x_baseline_favorite_orientation'
spec = importlib.util.spec_from_file_location('r116', HERE.parent / 'round_116/study.py')
r116 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r116)
r111 = r116.r111


def assemble(raw):
    games, conflicts = r111.prepare(raw)
    rows = r111.assemble(games).dropna(subset=['matchup']).copy()
    rows['orientation'] = np.sign(rows.p - .5)
    rows['interaction'] = rows.matchup * rows.orientation
    return rows, conflicts


def fit(frame, full, weights=None):
    names = ['matchup', 'orientation'] + (['interaction'] if full else [])
    x = frame[names].to_numpy(float)
    y = frame.y.to_numpy(float)
    offset = logit(frame.p.to_numpy(float))
    w = np.ones(len(y)) if weights is None else np.asarray(weights, float)
    active = w > 0
    if w.sum() <= 0 or np.unique(y[active]).size < 2 or any(np.ptp(x[active, j]) < 1e-12 for j in range(x.shape[1])):
        raise ValueError('degenerate training set')
    def obj(beta):
        z = offset + x @ beta
        return (np.dot(w, np.logaddexp(0, z) - y*z)/w.sum() + .005*np.dot(beta,beta),
                x.T @ (w*(expit(z)-y))/w.sum() + .01*beta)
    opt = minimize(obj, np.zeros(x.shape[1]), jac=True, method='L-BFGS-B',
                   options={'maxiter':1000, 'ftol':1e-12, 'gtol':1e-9})
    if not opt.success or not np.isfinite(opt.x).all():
        raise ValueError('fit failure')
    return opt.x


def predict(frame, beta):
    names = ['matchup','orientation'] + (['interaction'] if len(beta)==3 else [])
    yes = np.clip(expit(logit(frame.p.to_numpy(float)) + frame[names].to_numpy(float) @ beta), .001, .999)
    return yes


def evaluate(rows):
    # Reuse the preregistered whole-game clustered month-forward inference.
    r116.fit = fit
    r116.predict = predict
    return r116.evaluate(rows)


def main():
    result = HERE / 'results.json'
    if result.exists():
        raise RuntimeError('look already scored')
    records = [json.loads(line) for line in LEDGER.read_text().splitlines() if line.strip()]
    plan = [r for r in records if r.get('round') == 118 and r.get('family_id') == FAMILY and r.get('status') == 'PLANNED_EXPLORATORY']
    scored = [r for r in records if r.get('sample_id') == SAMPLE and str(r.get('status','')).startswith('SCORED')]
    family_scored = [r for r in records if str(r.get('status','')).startswith('SCORED') and (r.get('family_id') == FAMILY or FAMILY in r.get('family_ids', []))]
    if len(plan) != 1 or len(scored) != 2 or len(family_scored) >= 3:
        raise RuntimeError('look absent, sample closed, or family closed')
    path = Path('data/cbb/team_box_2023.parquet')
    frame = pq.read_table(path, columns=r111.COLS).to_pandas()
    digest = hashlib.sha256(pd.util.hash_pandas_object(frame,index=False).values.tobytes()).hexdigest()
    events, conflicts = assemble(frame)
    out = evaluate(events)
    out.update(source_selected_rows_sha256={str(path):digest}, assembled_events=len(events), conflicting_team_games_removed=conflicts)
    with result.open('x') as f:
        json.dump(out, f, indent=2)
        f.write('\n')
    print(json.dumps(out, indent=2))

if __name__ == '__main__':
    main()
