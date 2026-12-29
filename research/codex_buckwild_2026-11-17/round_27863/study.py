"""One-shot historical conditional interval study; no execution or live sources."""
from pathlib import Path
import hashlib
import json
import subprocess
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
SOURCE = ROOT / 'data/nba_factors/player_features.pkl'
LEDGER = ROOT / 'research/codex_manager/look_ledger'
FAMILY = 'nba|player_points10_pra_under20_joint|conditional_component_interval'
SAMPLE = 'NBA-PLAYER-POINTS10-PRAUNDER20-2024-2025-PRIOR20'
HASH = 'd9ee10f73a9ca5bad466bce5736a772fb3855dcb8844ed084068811dcb8f9c53'
COMMIT = 'df26c44db'
COLUMNS = ['gid', 'pid', 'date', 'season', 'dnp', 'min', 'pts', 'reb', 'ast']


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda: f.read(1024 * 1024), b''):
            h.update(b)
    return h.hexdigest()


def prepare(raw):
    d = raw[COLUMNS].copy()
    d['date'] = pd.to_datetime(d.date, utc=True, errors='coerce').dt.normalize()
    for c in ('season','dnp','min','pts','reb','ast'):
        d[c] = pd.to_numeric(d[c], errors='coerce')
    d = d.loc[d.season.isin([2023, 2024, 2025])].copy()
    counts = {'season_rows': len(d)}
    ident = d[['gid','pid','date']].notna().all(axis=1)
    for c in ('gid', 'pid'):
        ident &= d[c].astype(str).str.strip().ne('')
    duplicate = (d.duplicated(['pid','gid'], keep=False) | d.duplicated(['pid','date'], keep=False)) & ident
    counts['duplicate_identity_rows'] = int(duplicate.sum())
    valid = ident & ~duplicate & d.dnp.eq(0) & np.isfinite(d['min']) & d['min'].gt(0)
    for c in ('pts', 'reb', 'ast'):
        valid &= np.isfinite(d[c]) & d[c].ge(0) & d[c].eq(np.floor(d[c]))
    counts['excluded_rows'] = int((~valid).sum())
    d = d.loc[valid].sort_values(['pid','date','gid'], kind='stable').copy()
    counts['eligible_appearances'] = len(d)
    d['interval'] = (d.pts.ge(10) & d.pts.lt(20)).astype(int)
    d['joint'] = (d.interval.eq(1) & (d.pts + d.reb + d.ast).lt(20)).astype(int)
    out = []
    for _, g in d.groupby('pid', sort=False):
        times = g.date.to_numpy(dtype='datetime64[ns]')
        rows = list(g.itertuples(index=False))
        for i, x in enumerate(rows):
            if x.season not in (2024, 2025):
                continue
            end = int(np.searchsorted(times, times[i] - np.timedelta64(2, 'D'), side='right'))
            history = rows[max(0, end-20):end]
            n = len(history)
            if n < 10:
                continue
            m = sum(z.interval for z in history)
            j = sum(z.joint for z in history)
            p = (m+1)/(n+2)
            q = p*(j+1)/(m+2)
            out.append((x.gid, x.pid, int(x.season), int(x.joint), p, q))
    return pd.DataFrame(out, columns=['game','player','season','y','base','candidate']), counts


def score(z, draws=5000):
    if z.empty or z.game.nunique() < 2 or z.y.nunique() != 2:
        raise ValueError('insufficient games or outcome classes')
    y, a, b = (z[c].to_numpy(float) for c in ['y','base','candidate'])
    if not (np.isfinite(a).all() and np.isfinite(b).all() and ((a > 0) & (a < 1) & (b > 0) & (b < 1) & (b <= a)).all()):
        raise ValueError('invalid probabilities')
    ids, games = pd.factorize(z.game, sort=True)
    ng = len(games)
    rng = np.random.default_rng(27863)
    weights = rng.multinomial(ng, np.full(ng, 1/ng), size=draws)
    denominator = weights @ np.bincount(ids, minlength=ng)
    metrics, ps = {}, []
    for name in ('brier','log_loss'):
        if name == 'brier':
            x, v = (a-y)**2, (b-y)**2
        else:
            ac, bc = np.clip(a,.001,.999), np.clip(b,.001,.999)
            x = -y*np.log(ac)-(1-y)*np.log1p(-ac)
            v = -y*np.log(bc)-(1-y)*np.log1p(-bc)
        delta = float(np.mean(v-x))
        boot = (weights @ np.bincount(ids, weights=v-x, minlength=ng))/denominator
        p = (1+np.count_nonzero(np.abs(boot-delta) >= abs(delta)))/(draws+1)
        ps.append(p)
        metrics[name] = {'baseline': float(x.mean()), 'candidate': float(v.mean()), 'difference': delta, 'ci95': np.quantile(boot,[.025,.975]).tolist()}
    adjusted = np.zeros(2); last = 0.
    for rank, i in enumerate(np.argsort(ps)):
        last = max(last, min(1., ps[i]*(2-rank)))
        adjusted[i] = last
    for name, p in zip(('brier','log_loss'), adjusted):
        metrics[name]['holm_p'] = float(p)
    band = (b >= .70) & (b <= .90)
    return {'n':len(z),'games':ng,'players':int(z.player.nunique()), 'seasons':{str(s):int(z.season.eq(s).sum()) for s in (2024,2025)}, 'observed':float(y.mean()), 'mean_baseline':float(a.mean()), 'mean_candidate':float(b.mean()), 'band_70_90':{'n':int(band.sum()),'mean_p':float(b[band].mean()) if band.any() else None,'observed':float(y[band].mean()) if band.any() else None}, 'metrics':metrics}


def custody():
    for path in (HERE/'PREREG.md', LEDGER/'NBA_R27863_COMPONENT_PRA_LOOK.jsonl'):
        committed = subprocess.check_output(['git','show',f'{COMMIT}:{path.relative_to(ROOT)}'], cwd=ROOT)
        if committed != path.read_bytes():
            raise RuntimeError('registration changed since commitment')
    if (HERE/'results.json').exists() or (LEDGER/'NBA_R27863_COMPONENT_PRA_SCORED.jsonl').exists():
        raise RuntimeError('already scored')
    for path in LEDGER.glob('*.jsonl'):
        for line in path.read_text().splitlines():
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            if str(r.get('status','')).upper().startswith('SCORED') and (r.get('family_id') == FAMILY or r.get('sample_id') == SAMPLE):
                raise RuntimeError(f'conflicting scored look in {path}')
    if digest(SOURCE) != HASH:
        raise RuntimeError('source hash mismatch')


def main():
    custody()
    d = pd.read_pickle(SOURCE)
    z, counts = prepare(d)
    result = score(z)
    result['counts'] = counts
    result['source_sha256'] = HASH
    if digest(SOURCE) != HASH:
        raise RuntimeError('source changed during scoring')
    with (HERE/'results.json').open('x') as f:
        json.dump(result, f, indent=2); f.write('\n')
    print(json.dumps(result, indent=2))

if __name__ == '__main__':
    main()
