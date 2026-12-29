"""One registered historical QB/receiver joint-probability comparison."""
from pathlib import Path
import hashlib
import json
import subprocess
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
LEDGER = ROOT / 'research/codex_manager/look_ledger'
LOOK = LEDGER / 'NFL_R27813_QB_WR_JOINT_LOOK.jsonl'
SCORED = LEDGER / 'NFL_R27813_QB_WR_JOINT_SCORED.jsonl'
FAMILY = 'nfl|qb_rush_over_teammate_wr_receiving_under_joint|fixed_fgm'
SAMPLE = 'NFL-QB20-TEAMMATE-WR-UNDER40-2024-2025-PRIOR8'
COMMIT = '0c24e733e'
COLS = ['player_id', 'position', 'season', 'week', 'season_type', 'game_id', 'team', 'attempts', 'targets', 'rushing_yards', 'receiving_yards']


def custody():
    if SCORED.exists() or (HERE / 'results.json').exists():
        raise RuntimeError('This look has already been scored')
    for path in (HERE / 'PREREG.md', LOOK):
        saved = subprocess.check_output(['git', 'show', f'{COMMIT}:{path.relative_to(ROOT)}'], cwd=ROOT)
        if path.read_bytes() != saved:
            raise RuntimeError('Committed registration mismatch')
    for ident in (FAMILY, SAMPLE):
        for path in (LEDGER, ROOT / 'research/model_continuous/look_ledger/ledger.json'):
            cmd = ['rg', '-l', '-F', ident, str(path)]
            if path.is_dir(): cmd += ['-g', '*SCORED.jsonl']
            result = subprocess.run(cmd, capture_output=True, text=True)
            if result.returncode not in (0, 1): raise RuntimeError('Ledger search failed')
            if result.stdout.strip(): raise RuntimeError('Matching scored family or sample requires audit')


def prepare(data):
    x = data[COLS].copy()
    for col in ['season', 'week', 'attempts', 'targets', 'rushing_yards', 'receiving_yards']:
        x[col] = pd.to_numeric(x[col], errors='coerce')
    good = x.season.isin(range(2020, 2026)) & x.week.between(1, 18) & x.season_type.eq('REG') & x.position.isin(['QB', 'WR'])
    for col in ['player_id', 'game_id', 'team']:
        good &= x[col].notna() & x[col].astype('string').str.strip().ne('').fillna(False)
    for col in ['attempts', 'targets', 'rushing_yards', 'receiving_yards']:
        good &= np.isfinite(x[col])
    good &= x.attempts.ge(0) & x.targets.ge(0)
    counts = {'input_rows': len(x), 'outside_scope_or_invalid': int((~good).sum())}
    x = x.loc[good].copy()
    for keys, name in [(['player_id', 'game_id'], 'duplicate_player_game_rows'), (['player_id', 'season', 'week'], 'duplicate_player_week_rows')]:
        duplicate = x.duplicated(keys, keep=False)
        counts[name] = int(duplicate.sum())
        x = x.loc[~duplicate].copy()
    x = x.sort_values(['player_id', 'season', 'week', 'game_id'], kind='stable')
    x['event'] = np.where(x.position.eq('QB'), x.rushing_yards.ge(20), x.receiving_yards.lt(40)).astype(int)
    x['volume'] = np.where(x.position.eq('QB'), x.attempts, x.targets)
    g = x.groupby('player_id', sort=False)
    n = g.event.transform(lambda s: s.shift().rolling(8, min_periods=5).count())
    x['prob'] = (g.event.transform(lambda s: s.shift().rolling(8, min_periods=5).sum()) + 1) / (n + 2)
    x['prior_volume'] = g.volume.transform(lambda s: s.shift().rolling(8, min_periods=5).mean())
    x = x.loc[x.season.isin([2024, 2025]) & x.prob.notna()].copy()
    counts['qualified_player_rows'] = len(x)
    # A source inconsistency affecting a team-game invalidates the whole team-game.
    metadata = x.groupby(['game_id', 'team'])[['season', 'week']].nunique()
    bad = metadata.index[(metadata > 1).any(axis=1)]
    counts['inconsistent_team_games'] = len(bad)
    idx = pd.MultiIndex.from_frame(x[['game_id', 'team']])
    x = x.loc[~idx.isin(bad)].copy()
    x = x.sort_values(['game_id', 'team', 'position', 'prior_volume', 'player_id'], ascending=[True, True, True, False, True], kind='stable')
    x = x.drop_duplicates(['game_id', 'team', 'position'], keep='first')
    qb = x.loc[x.position.eq('QB'), ['game_id', 'team', 'season', 'week', 'player_id', 'prob', 'event']].rename(columns={'player_id':'qb_id','prob':'p','event':'rush_hit'})
    wr = x.loc[x.position.eq('WR'), ['game_id', 'team', 'season', 'week', 'player_id', 'prob', 'event']].rename(columns={'player_id':'wr_id','prob':'q','event':'under_hit'})
    z = qb.merge(wr, on=['game_id','team','season','week'], validate='one_to_one')
    counts['qualified_qb_team_games'] = len(qb)
    counts['qualified_wr_team_games'] = len(wr)
    counts['paired_team_games'] = len(z)
    return z, counts


def probabilities(p, q):
    p, q = np.asarray(p, dtype=float), np.asarray(q, dtype=float)
    if np.any(~np.isfinite(p)) or np.any(~np.isfinite(q)) or np.any((p<0)|(p>1)|(q<0)|(q>1)):
        raise ValueError('Invalid marginal probabilities')
    return p*q, p*q*(1 + .5*(1-p)*(1-q))


def holm(pvalues):
    out = np.zeros(len(pvalues)); last = 0.
    for rank, idx in enumerate(np.argsort(pvalues)):
        last = max(last, min(1., (len(pvalues)-rank)*pvalues[idx])); out[idx] = last
    return out


def calculate(z, draws=5000):
    if z.empty: raise ValueError('No eligible team-games')
    codes, games = pd.factorize(z.game_id, sort=True); n = len(games)
    if n < 2: raise ValueError('Insufficient games')
    weights = np.random.default_rng(27813).multinomial(n, np.full(n, 1/n), size=draws)
    denom = weights @ np.bincount(codes, minlength=n)
    p, q = z.p.to_numpy(float), z.q.to_numpy(float)
    a, b = probabilities(p, q)
    y = (z.rush_hit * z.under_hit).to_numpy(float)
    band = (b >= .7) & (b <= .9)
    scores = []; pvals = []
    for metric in ('brier', 'log_loss'):
        if metric == 'brier':
            base, cand = (a-y)**2, (b-y)**2
        else:
            aa, bb = np.clip(a,.001,.999), np.clip(b,.001,.999)
            base = -(y*np.log(aa)+(1-y)*np.log1p(-aa))
            cand = -(y*np.log(bb)+(1-y)*np.log1p(-bb))
        diff = cand-base; point = float(diff.mean())
        boot = (weights @ np.bincount(codes, weights=diff, minlength=n))/denom
        pvals.append((1+np.count_nonzero(np.abs(boot-point) >= abs(point)))/(draws+1))
        scores.append({'metric':metric,'baseline':float(base.mean()),'candidate':float(cand.mean()),'difference':point,'game_ci95':np.quantile(boot,[.025,.975]).tolist()})
    for score, pvalue in zip(scores, holm(pvals)): score['holm_p'] = float(pvalue)
    return {'n_team_games':len(z),'n_games':n,'n_qbs':int(z.qb_id.nunique()),'n_wrs':int(z.wr_id.nunique()),'by_season':{str(k):int(v) for k,v in z.groupby('season').size().items()},'qb_rush_p':float(p.mean()),'qb_rush_hit':float(z.rush_hit.mean()),'wr_under_p':float(q.mean()),'wr_under_hit':float(z.under_hit.mean()),'joint_independence_p':float(a.mean()),'joint_candidate_p':float(b.mean()),'joint_hit':float(y.mean()),'candidate_70_90':{'n':int(band.sum()),'mean':float(b[band].mean()) if band.any() else None,'hit_rate':float(y[band].mean()) if band.any() else None},'scores':scores}


def main():
    custody()
    files = [ROOT / f'data/raw/nfl_week_{year}.csv' for year in range(2020,2026)]
    hashes = {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest() for path in files}
    data = pd.concat([pd.read_csv(path, usecols=COLS, low_memory=False) for path in files], ignore_index=True)
    z, counts = prepare(data)
    result = calculate(z)
    result.update(counts=counts, sources_sha256=hashes, prereg_commit=COMMIT)
    with (HERE / 'results.json').open('x') as f:
        json.dump(result, f, indent=2, allow_nan=False); f.write('\n')
    record = {'record_type':'scored_look','status':'SCORED','round':27813,'family_id':FAMILY,'family_look_index':1,'sample_id':SAMPLE,'sample_look_index':1,'max_scored_looks':3,'prereg_commit':COMMIT,'n_team_games':result['n_team_games'],'n_games':result['n_games'],'holm_p':[s['holm_p'] for s in result['scores']],'results_path':str((HERE/'results.json').relative_to(ROOT)),'report_path':str((HERE/'REPORT.md').relative_to(ROOT)),'note':'Exposed historical data; retrospective appearance selection; no prices or promotion.'}
    with SCORED.open('x') as f: f.write(json.dumps(record,sort_keys=True)+'\n')
    print(json.dumps(result,indent=2))


if __name__ == '__main__': main()
