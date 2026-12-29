"""One-shot preregistered nonstarter strikeout study; paper only."""
from pathlib import Path
import hashlib, json, subprocess
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import betaln

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
LEDGER = ROOT / "research/codex_manager/look_ledger"
LOOK = LEDGER / "MLB_R27822_NONSTARTER_STRIKEOUTS_LOOK.jsonl"
SCORED = LEDGER / "MLB_R27822_NONSTARTER_STRIKEOUTS_SCORED.jsonl"
FAMILY = "mlb|nonstarter_batter_any_strikeout|beta_binomial_training_shrinkage"
SAMPLE = "MLB-NONSTARTER-HITS-2024-2025-PRIOR10"
COMMIT = "4675d8956"
GAMES = ["game_pk", "season", "official_date", "game_type", "status"]
BATS = ["game_pk", "player_id", "starter", "plateAppearances", "strikeOuts"]

def prepare(games, batters):
    g = games[GAMES].copy()
    for col in ['game_pk', 'season']:
        g[col] = pd.to_numeric(g[col], errors='coerce')
    g['date'] = pd.to_datetime(g.official_date, errors='coerce', utc=True).dt.normalize()
    valid = (g.season.isin(range(2022, 2026)) & g.game_type.eq('R') &
             g.status.astype('string').str.lower().eq('final').fillna(False) &
             g.date.notna() & g.date.dt.year.eq(g.season) & np.isfinite(g.game_pk) &
             g.game_pk.gt(0) & g.game_pk.eq(np.floor(g.game_pk)))
    counts = {'game_rows': len(g), 'invalid_game_rows': int((~valid).sum())}
    g = g.loc[valid].copy()
    duplicate = g.duplicated('game_pk', keep=False)
    counts['duplicate_game_rows'] = int(duplicate.sum())
    g = g.loc[~duplicate, ['game_pk', 'season', 'date']]

    b = batters[BATS].copy()
    for col in BATS:
        b[col] = pd.to_numeric(b[col], errors='coerce')
    valid = b.starter.eq(0)
    for col in ('game_pk', 'player_id', 'plateAppearances', 'strikeOuts'):
        valid &= np.isfinite(b[col]) & b[col].ge(0) & b[col].eq(np.floor(b[col]))
    valid &= b.game_pk.gt(0) & b.player_id.gt(0) & b.plateAppearances.gt(0) & b.strikeOuts.le(b.plateAppearances)
    counts['batter_rows'] = len(b)
    counts['starter_or_invalid_rows'] = int((~valid).sum())
    b = b.loc[valid].copy()
    duplicate = b.duplicated(['player_id', 'game_pk'], keep=False)
    counts['duplicate_player_game_rows'] = int(duplicate.sum())
    b = b.loc[~duplicate].merge(g, on='game_pk', how='inner', validate='many_to_one')
    duplicate = b.duplicated(['player_id', 'date'], keep=False)
    counts['duplicate_player_date_rows'] = int(duplicate.sum())
    b = b.loc[~duplicate].sort_values(['player_id', 'date', 'game_pk'], kind='stable')
    b['success'] = b.strikeOuts.gt(0).astype(int)
    prior = b.groupby('player_id', sort=False).success
    b['n_prior'] = prior.transform(lambda s: s.shift().rolling(10, min_periods=5).count())
    b['k_prior'] = prior.transform(lambda s: s.shift().rolling(10, min_periods=5).sum())
    out = b.loc[b.season.isin([2022, 2023, 2024, 2025]) & b.n_prior.ge(5) & b.k_prior.notna()].copy()
    counts['valid_nonstarter_appearances'] = len(b)
    counts['evaluation_appearances'] = len(out)
    return out, counts


def fit_prior(rows):
    training = rows.loc[rows.season.isin([2022, 2023])]
    grouped = training.groupby('player_id').success.agg(['sum', 'count'])
    grouped = grouped.loc[grouped['count'] >= 5]
    if len(grouped) < 50 or training.success.nunique() != 2:
        raise ValueError('Insufficient training players or outcomes')
    k, n = grouped['sum'].to_numpy(), grouped['count'].to_numpy()
    def loss(ab):
        return -np.sum(betaln(k + ab[0], n - k + ab[1]) - betaln(ab[0], ab[1]))
    fit = minimize(loss, [2., 8.], method='L-BFGS-B', bounds=[(.05, 100.), (.05, 100.)])
    if not fit.success or not np.isfinite(fit.fun) or np.any(fit.x <= .0501) or np.any(fit.x >= 99.9999):
        raise ValueError(f'Invalid, nonconvergent or boundary prior fit: {fit.message}, {fit.x}')
    return fit.x, len(grouped), len(training)


def calculate(z, ab, draws=5000):
    if z.empty or z.game_pk.nunique() < 2:
        raise ValueError('Insufficient evaluation rows or games')
    codes, games = pd.factorize(z.game_pk, sort=True)
    ng = len(games)
    n, k, y = (z[c].to_numpy(float) for c in ('n_prior','k_prior','success'))
    if not ((n >= 5) & (n <= 10) & (k >= 0) & (k <= n) & np.isin(y, [0,1])).all():
        raise ValueError('Invalid history or outcome')
    p = (k + .5)/(n + 1)
    q = (k + ab[0])/(n + ab.sum())
    weights = np.random.default_rng(27822).multinomial(ng, np.full(ng, 1/ng), size=draws)
    denominator = weights @ np.bincount(codes, minlength=ng)
    scores, pvals = [], []
    for metric in ('brier', 'log_loss'):
        if metric == 'brier':
            a, b = (p-y)**2, (q-y)**2
        else:
            a = -(y*np.log(p) + (1-y)*np.log1p(-p))
            b = -(y*np.log(q) + (1-y)*np.log1p(-q))
        d = b-a
        point = float(d.mean())
        boot = (weights @ np.bincount(codes, weights=d, minlength=ng))/denominator
        pvals.append((1+np.count_nonzero(np.abs(boot-point) >= abs(point)))/(draws+1))
        scores.append({'metric':metric,'baseline':float(a.mean()),'candidate':float(b.mean()),
                       'difference':point,'ci95':np.quantile(boot,[.025,.975]).tolist()})
    prev = 0.
    for rank, i in enumerate(np.argsort(pvals)):
        prev = max(prev, min(1., (len(pvals)-rank)*pvals[i]))
        scores[i]['holm_p'] = float(prev)
    band = (q >= .70) & (q <= .90)
    return {'n_appearances':len(z),'n_games':ng,'n_players':int(z.player_id.nunique()),
            'by_season':{str(k):int(v) for k,v in z.groupby('season').size().items()},
            'baseline_mean':float(p.mean()),'candidate_mean':float(q.mean()),'hit_rate':float(y.mean()),
            'band_n':int(band.sum()),'band_mean':float(q[band].mean()) if band.any() else None,
            'band_hit':float(y[band].mean()) if band.any() else None,'scores':scores}


def custody():
    if SCORED.exists() or (HERE/'results.json').exists():
        raise RuntimeError('Already scored')
    for path in (HERE/'PREREG.md', LOOK):
        committed = subprocess.check_output(['git','show',f'{COMMIT}:{path.relative_to(ROOT)}'], cwd=ROOT)
        if committed != path.read_bytes():
            raise RuntimeError('Registration differs from commit')
    rec = json.loads(LOOK.read_text())
    if (rec['status'],rec['family_id'],rec['sample_id'],rec['sample_look_index']) != ('PLANNED',FAMILY,SAMPLE,3):
        raise RuntimeError('Invalid planned look')
    family = subprocess.run(['rg','-l','-F',FAMILY,str(LEDGER),'-g','*SCORED.jsonl'],capture_output=True,text=True)
    if family.returncode not in (0,1) or family.stdout.strip():
        raise RuntimeError('Family previously scored or ledger search failure')
    for file, number in [('MLB_R27821_NONSTARTER_PRIOR_OVERLAP.jsonl',1),('MLB_R27821_NONSTARTER_HITS_SCORED.jsonl',2)]:
        prior = json.loads((LEDGER/file).read_text())
        if (prior['sample_id'],prior['sample_look_index'],prior['status']) != (SAMPLE,number,'SCORED'):
            raise RuntimeError('Prior sample count invalid')
    matches = subprocess.run(['rg','-l','-F',SAMPLE,str(LEDGER),'-g','*SCORED.jsonl'],capture_output=True,text=True)
    if matches.returncode != 0 or {Path(x).name for x in matches.stdout.splitlines()} != {'MLB_R27821_NONSTARTER_HITS_SCORED.jsonl'}:
        raise RuntimeError('Additional scored sample look or ledger search failure')


def hashes(files):
    return {str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}


def main():
    custody()
    files = [ROOT/f'research/mlb_specialist/data/{kind}/{year}.parquet' for kind in ('games','box_bat') for year in range(2022,2026)]
    before = hashes(files)
    games = pd.concat([pd.read_parquet(p,columns=GAMES) for p in files[:4]],ignore_index=True)
    bats = pd.concat([pd.read_parquet(p,columns=BATS) for p in files[4:]],ignore_index=True)
    rows, counts = prepare(games,bats)
    ab, n_players, n_rows = fit_prior(rows)
    z = rows.loc[rows.season.isin([2024,2025])].copy()
    result = calculate(z,ab)
    if before != hashes(files):
        raise RuntimeError('Source changed while scoring')
    result.update({'alpha':float(ab[0]),'beta':float(ab[1]),'training_players':n_players,'training_eligible_rows':n_rows,
                   'source_sha256':before,'counts':counts,'prereg_commit':COMMIT})
    with (HERE/'results.json').open('x') as f:
        json.dump(result,f,indent=2,allow_nan=False); f.write('\n')
    entry = {'record_type':'scored_look','status':'SCORED','round':27822,'family_id':FAMILY,'family_look_index':1,
             'sample_id':SAMPLE,'sample_look_index':3,'max_scored_looks':3,'counts_toward_family_cap':True,
             'prereg_commit':COMMIT,'n_games':result['n_games'],'n_appearances':result['n_appearances'],
             'holm_p':[r['holm_p'] for r in result['scores']],'note':'Third and final overlapping nonstarter sample look; exposed historical appearance data; no prices or promotion.',
             'report_path':str((HERE/'REPORT.md').relative_to(ROOT)),'results_path':str((HERE/'results.json').relative_to(ROOT))}
    with SCORED.open('x') as f:
        f.write(json.dumps(entry,sort_keys=True)+'\n')
    print(json.dumps(result,indent=2))

if __name__ == '__main__':
    main()
