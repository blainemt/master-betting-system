"""One-time paper-only preregistered historical pitcher distribution test."""
from pathlib import Path
import hashlib
import json
import subprocess
import numpy as np
import pandas as pd
from scipy.stats import nbinom, poisson

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
LEDGER = ROOT / 'research/codex_manager/look_ledger'
LOOK = LEDGER / 'MLB_R27824_STARTER_ER_LOOK.jsonl'
SCORED = LEDGER / 'MLB_R27824_STARTER_ER_SCORED.jsonl'
COMMIT = '6ecd8aa69'
FAMILY = 'mlb|starting_pitcher_earned_run_count|fixed_negative_binomial_vs_poisson'
SAMPLE = 'MLB-STARTER-EARNED-RUNS-2024-2025-PRIOR10'
GAMES = ['game_pk', 'season', 'official_date', 'game_type', 'status']
PITCH = ['game_pk', 'player_id', 'is_starter', 'earnedRuns']


def prepare(games, pitchers):
    g = games[GAMES].copy()
    for c in ['game_pk', 'season']:
        g[c] = pd.to_numeric(g[c], errors='coerce')
    g['date'] = pd.to_datetime(g.official_date, errors='coerce', utc=True).dt.normalize()
    ok = (g.season.isin(range(2022, 2026)) & g.game_type.eq('R') &
          g.status.astype('string').str.lower().eq('final').fillna(False) &
          g.date.notna() & g.date.dt.year.eq(g.season) & g.game_pk.gt(0) &
          np.isfinite(g.game_pk) & g.game_pk.eq(np.floor(g.game_pk)))
    counts = {'game_rows': len(g), 'invalid_games': int((~ok).sum())}
    g = g.loc[ok].copy()
    dup = g.duplicated('game_pk', keep=False)
    counts['duplicate_games'] = int(dup.sum())
    g = g.loc[~dup, ['game_pk', 'season', 'date']]
    p = pitchers[PITCH].copy()
    for c in PITCH:
        p[c] = pd.to_numeric(p[c], errors='coerce')
    ok = p.is_starter.eq(1)
    for c in ['game_pk', 'player_id', 'earnedRuns']:
        ok &= np.isfinite(p[c]) & p[c].ge(0) & p[c].eq(np.floor(p[c]))
    ok &= p.game_pk.gt(0) & p.player_id.gt(0)
    counts['pitcher_rows'] = len(p)
    counts['invalid_or_nonstarter_rows'] = int((~ok).sum())
    p = p.loc[ok].copy()
    dup = p.duplicated(['game_pk', 'player_id'], keep=False)
    counts['duplicate_pitcher_game'] = int(dup.sum())
    p = p.loc[~dup].merge(g, on='game_pk', validate='many_to_one')
    dup = p.duplicated(['player_id', 'date'], keep=False)
    counts['duplicate_pitcher_date'] = int(dup.sum())
    p = p.loc[~dup].sort_values(['player_id', 'date', 'game_pk'], kind='stable')
    history = p.groupby('player_id', sort=False).earnedRuns
    p['n_prior'] = history.transform(lambda s: s.shift().rolling(10, min_periods=5).count())
    p['mu'] = history.transform(lambda s: s.shift().rolling(10, min_periods=5).mean())
    p = p.loc[p.n_prior.ge(5) & p.mu.notna()].copy()
    counts['eligible_history_rows'] = len(p)
    return p, counts


def calculate(z, draws=5000):
    if len(z) == 0 or z.game_pk.nunique() < 2:
        raise ValueError('Insufficient eligible evaluation games')
    mu = z.mu.to_numpy(float)
    ycount = z.earnedRuns.to_numpy(float)
    if not ((mu >= 0) & np.isfinite(mu) & (ycount >= 0) & np.isfinite(ycount)).all():
        raise ValueError('Invalid mean or outcome')
    codes, games = pd.factorize(z.game_pk, sort=True)
    ng = len(games)
    weights = np.random.default_rng(27824).multinomial(ng, np.full(ng, 1/ng), size=draws)
    den = weights @ np.bincount(codes, minlength=ng)
    scores, pvals, events = [], [], []
    for threshold in (2, 4):
        y = (ycount >= threshold).astype(float)
        base = poisson.sf(threshold - 1, mu)
        cand = nbinom.sf(threshold - 1, 1/.15, 1/(1+.15*mu))
        band = (cand >= .70) & (cand <= .90)
        events.append({'threshold':threshold, 'baseline_mean':float(base.mean()),
                       'candidate_mean':float(cand.mean()), 'hit_rate':float(y.mean()),
                       'band_n':int(band.sum()), 'band_mean':float(cand[band].mean()) if band.any() else None,
                       'band_hit':float(y[band].mean()) if band.any() else None})
        for metric in ('brier','log_loss'):
            if metric == 'brier':
                a, b = (base-y)**2, (cand-y)**2
            else:
                aa, bb = np.clip(base,.001,.999), np.clip(cand,.001,.999)
                a = -(y*np.log(aa)+(1-y)*np.log1p(-aa))
                b = -(y*np.log(bb)+(1-y)*np.log1p(-bb))
            d = b-a
            point = float(d.mean())
            boot = (weights @ np.bincount(codes, weights=d, minlength=ng)) / den
            pvals.append((1+np.count_nonzero(np.abs(boot-point) >= abs(point)))/(draws+1))
            scores.append({'threshold':threshold, 'metric':metric, 'baseline':float(a.mean()),
                           'candidate':float(b.mean()), 'difference':point,
                           'ci95':np.quantile(boot,[.025,.975]).tolist()})
    previous = 0.
    for rank, i in enumerate(np.argsort(pvals)):
        previous = max(previous, min(1., (len(pvals)-rank)*pvals[i]))
        scores[i]['holm_p'] = float(previous)
    return {'n_starts':len(z), 'n_games':ng, 'n_pitchers':int(z.player_id.nunique()),
            'by_season':{str(k):int(v) for k,v in z.groupby('season').size().items()},
            'events':events,'scores':scores}


def custody():
    if SCORED.exists() or (HERE/'results.json').exists():
        raise RuntimeError('Already scored')
    for path in (HERE/'PREREG.md', LOOK):
        saved = subprocess.check_output(['git', 'show', f'{COMMIT}:{path.relative_to(ROOT)}'], cwd=ROOT)
        if saved != path.read_bytes():
            raise RuntimeError('Registration differs from committed version')
    rec = json.loads(LOOK.read_text())
    if (rec['status'], rec['family_id'], rec['sample_id']) != ('PLANNED', FAMILY, SAMPLE):
        raise RuntimeError('Invalid registration')
    for term in (FAMILY,SAMPLE):
        found = subprocess.run(['rg','-l','-F',term,str(LEDGER),'-g','*SCORED.jsonl'],capture_output=True,text=True)
        if found.returncode != 1:
            raise RuntimeError('Previous score or ledger search error: '+found.stdout)


def hashes(paths):
    return {str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}


def main():
    custody()
    paths = [ROOT/f'research/mlb_specialist/data/{kind}/{y}.parquet' for kind in ('games','box_pit') for y in range(2022,2026)]
    before = hashes(paths)
    games = pd.concat([pd.read_parquet(p, columns=GAMES) for p in paths[:4]], ignore_index=True)
    pitchers = pd.concat([pd.read_parquet(p, columns=PITCH) for p in paths[4:]], ignore_index=True)
    rows, counts = prepare(games, pitchers)
    result = calculate(rows.loc[rows.season.isin([2024,2025])].copy())
    if before != hashes(paths):
        raise RuntimeError('Source files changed while scoring')
    result.update({'counts':counts, 'source_sha256':before, 'prereg_commit':COMMIT})
    with (HERE/'results.json').open('x') as f:
        json.dump(result,f,indent=2,allow_nan=False); f.write('\n')
    record = {'record_type':'scored_look','status':'SCORED','round':27824,'family_id':FAMILY,
              'family_look_index':1,'sample_id':SAMPLE,'sample_look_index':1,'max_scored_looks':3,
              'counts_toward_family_cap':True,'prereg_commit':COMMIT,'n_starts':result['n_starts'],
              'n_games':result['n_games'],'holm_p':[x['holm_p'] for x in result['scores']],
              'note':'Exposed historical sample; no prices or promotion.',
              'results_path':str((HERE/'results.json').relative_to(ROOT)),
              'report_path':str((HERE/'REPORT.md').relative_to(ROOT))}
    with SCORED.open('x') as f:
        f.write(json.dumps(record,sort_keys=True)+'\n')
    print(json.dumps(result,indent=2))

if __name__ == '__main__':
    main()
