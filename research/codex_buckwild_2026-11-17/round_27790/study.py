"""Fixed, registered historical punter attempt study; no live data."""
from pathlib import Path
import hashlib
import json
import numpy as np
import pandas as pd
from scipy.stats import nbinom, poisson

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
THRESHOLDS = (3, 5)
DISPERSION = .15


def prepare(d):
    punts = pd.to_numeric(d.pt_att, errors='coerce')
    season = pd.to_numeric(d.season, errors='coerce')
    week = pd.to_numeric(d.week, errors='coerce')
    ok = (d.season_type.eq('REG') & d.position.eq('P') & d.player_id.notna()
          & d.game_id.notna() & np.isfinite(punts) & (punts >= 0)
          & (punts == np.floor(punts)) & season.isin(range(2020, 2026))
          & week.between(1, 18) & (week == np.floor(week)))
    x = d.loc[ok, ['player_id', 'game_id', 'season', 'week']].copy()
    x['season'] = season[ok].astype(int)
    x['week'] = week[ok].astype(int)
    x['punts'] = punts[ok].astype(float)
    n = len(x)
    x = x.loc[~x.duplicated(['player_id', 'game_id'], keep=False)]
    duplicate_game = n - len(x)
    n = len(x)
    x = x.loc[~x.duplicated(['player_id', 'season', 'week'], keep=False)]
    duplicate_week = n - len(x)
    x = x.sort_values(['player_id', 'season', 'week'], kind='stable')
    x['mu'] = x.groupby('player_id', sort=False).punts.transform(
        lambda s: s.shift(1).rolling(8, min_periods=5).mean())
    x = x.loc[x.season.isin([2024, 2025]) & x.mu.notna()].copy()
    return x, {'input_rows': len(d), 'invalid_or_other_rows': int((~ok).sum()),
               'duplicate_game_rows_removed': duplicate_game,
               'duplicate_week_rows_removed': duplicate_week,
               'eligible_player_games': len(x), 'games': int(x.game_id.nunique())}


def probabilities(mu, threshold):
    mu = np.asarray(mu, float)
    if np.any(mu < 0) or not np.isfinite(mu).all():
        raise ValueError('invalid prior mean')
    r = 1 / DISPERSION
    base = poisson.sf(threshold - 1, mu)
    candidate = nbinom.sf(threshold - 1, r, r / (r + mu))
    base = np.where(mu == 0, .001, base)
    candidate = np.where(mu == 0, .001, candidate)
    return base, candidate


def holm(p):
    p = np.asarray(p, float)
    order = np.argsort(p)
    out = np.empty(len(p))
    prev = 0.
    for rank, idx in enumerate(order):
        prev = max(prev, min(1., (len(p)-rank)*p[idx]))
        out[idx] = prev
    return out


def calculate(x, draws=5000):
    games, ids = pd.factorize(x.game_id, sort=True)
    n = len(ids)
    weights = np.random.default_rng(27790).multinomial(n, np.full(n, 1/n), size=draws)
    denominator = weights @ np.bincount(games, minlength=n)
    rows, pvals = [], []
    for threshold in THRESHOLDS:
        truth = (x.punts.to_numpy() >= threshold).astype(float)
        a, b = probabilities(x.mu.to_numpy(), threshold)
        for metric in ('brier', 'log_loss'):
            if metric == 'brier':
                la, lb = (a-truth)**2, (b-truth)**2
            else:
                pa, pb = np.clip(a,.001,.999), np.clip(b,.001,.999)
                la = -(truth*np.log(pa)+(1-truth)*np.log1p(-pa))
                lb = -(truth*np.log(pb)+(1-truth)*np.log1p(-pb))
            delta = lb - la
            point = float(delta.mean())
            boot = (weights @ np.bincount(games, weights=delta, minlength=n))/denominator
            p = (1 + np.count_nonzero(np.abs(boot-point) >= abs(point))) / (draws+1)
            pvals.append(float(p))
            rows.append({'threshold':threshold, 'metric':metric, 'baseline':float(la.mean()),
                         'candidate':float(lb.mean()), 'difference':point,
                         'game_ci_95':[float(v) for v in np.quantile(boot,[.025,.975])]})
        band = (b >= .70) & (b <= .90)
        rows.append({'threshold':threshold, 'metric':'candidate_band_70_90_descriptive',
                     'n':int(band.sum()), 'mean_p':float(b[band].mean()) if band.any() else None,
                     'hit_rate':float(truth[band].mean()) if band.any() else None})
    adj = iter(holm(pvals))
    for row in rows:
        if row['metric'] != 'candidate_band_70_90_descriptive':
            row['holm_p'] = float(next(adj))
    return rows


def main():
    ledger = ROOT / 'research/codex_manager/look_ledger/NFL_R27790_PUNT_LOOK.jsonl'
    scored = ROOT / 'research/codex_manager/look_ledger/NFL_R27790_PUNT_SCORED.jsonl'
    if scored.exists():
        raise RuntimeError('already scored; do not rescore')
    import subprocess
    for path in (ledger, OUT / 'PREREG.md'):
        rel = str(path.relative_to(ROOT))
        committed = subprocess.check_output(['git', 'show', 'b2a583f73:' + rel], cwd=ROOT)
        if committed != path.read_bytes():
            raise RuntimeError('registration differs from committed protocol')
    record = json.loads(ledger.read_text())
    if record.get('status') != 'PLANNED' or record.get('round') != 27790:
        raise RuntimeError('valid pre-score registration required')
    files = [ROOT / 'data/raw' / f'nfl_week_{year}.csv' for year in range(2020, 2026)]
    cols = ['player_id','game_id','season','week','season_type','position','pt_att']
    hashes = {str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    d = pd.concat([pd.read_csv(p, usecols=cols, low_memory=False) for p in files], ignore_index=True)
    x, counts = prepare(d)
    if x.empty or counts['games'] < 2:
        raise RuntimeError('insufficient eligible data')
    out = {'prereg_commit':'b2a583f73', 'sources_sha256':hashes, 'counts':counts,
           'by_season':{str(k):int(v) for k,v in x.groupby('season').size().items()},
           'results':calculate(x)}
    (OUT/'results.json').write_text(json.dumps(out,indent=2)+'\n')
    print(json.dumps(out,indent=2))

if __name__ == '__main__':
    main()
