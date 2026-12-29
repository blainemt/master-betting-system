"""Opt-in whole-score-law bridge. No marginal calibration is transferred."""
from datetime import date
from functools import lru_cache
from pathlib import Path
import hashlib
import json
import re
import numpy as np

VERSION = 'raw-score-law-bridge-r2'
ROOT = Path(__file__).resolve().parents[2]
INPUTS = Path(__file__).with_name('scorelaw_inputs.json')
COLUMNS = ['sport','gid','date','home','away','home_mean','away_mean','cov_hh','cov_aa','cov_ha',
           'features_asof','mean_fit_cutoff','variance_cutoff','eligible_oos']


@lru_cache(maxsize=2)
def reviewed_rows(path, size, mtime_ns, expected_sha):
    # File metadata invalidates this small cache if a source changes. The full
    # content hash is checked before its forecast-only columns are accepted.
    h=hashlib.sha256()
    with Path(path).open('rb') as handle:
        for chunk in iter(lambda:handle.read(1024*1024),b''):
            h.update(chunk)
    if h.hexdigest()!=expected_sha:
        raise ValueError('score law source checksum changed')
    import pandas as pd
    rows=pd.read_parquet(path,columns=COLUMNS).to_dict('records')
    return {(str(r['gid']),r['date']):r for r in rows}


def resolve(law):
    try:
        inputs=json.loads(INPUTS.read_text())['sources']
        path=(ROOT/law['source']).resolve()
        relative=str(path.relative_to(ROOT))
        item=inputs[relative]
        if law['source_sha256']!=item['sha256'] or law['source_version']!=item['source_version']:
            raise ValueError('score law source version/checksum not reviewed')
        stat=path.stat()
        row=reviewed_rows(str(path),stat.st_size,stat.st_mtime_ns,item['sha256'])[law['game_id'],law['date']]
        if not row['eligible_oos']:
            raise ValueError('score law source row is not eligible OOS')
        return row
    except (OSError,KeyError,TypeError,json.JSONDecodeError) as exc:
        raise ValueError('score law source/fixture does not resolve to reviewed input') from exc



def validate(law, game):
    day = law['date']
    date.fromisoformat(day)
    if (law['sport'] != game.sport or str(law['game_id']) != game.game_id
            or law['home'] != game.home or law['away'] != game.away):
        raise ValueError('score law fixture mismatch')
    from zoneinfo import ZoneInfo
    from .types import timestamp
    local_day = timestamp(game.start_utc).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat()
    if day not in (local_day, game.start_utc[:10]):
        raise ValueError('score law date mismatch')
    if game.sport not in ('nba', 'ncaab'):
        raise ValueError('score law bridge supports basketball only')
    for key in ('features_asof', 'mean_fit_cutoff', 'variance_cutoff'):
        value = law[key]
        date.fromisoformat(value)
        if value >= day:
            raise ValueError('score law '+key+' must precede forecast date')
    if not law['source'] or not law['source_version'] or not re.fullmatch('[0-9a-f]{64}',law['source_sha256']):
        raise ValueError('score law requires versioned source provenance')
    mu, cov = np.asarray(law['mean'],float), np.asarray(law['covariance'],float)
    if (mu.shape != (2,) or cov.shape != (2,2) or not np.isfinite(mu).all()
            or (mu < 0).any() or not np.isfinite(cov).all() or not np.allclose(cov,cov.T)
            or np.linalg.eigvalsh(cov).min() <= 0):
        raise ValueError('invalid score law mean/covariance')
    row=resolve(law)
    if (law['sport'] != {'cbb':'ncaab'}.get(row['sport'],row['sport'])
            or law['home']!=row['home'] or law['away']!=row['away']
            or any(law[k]!=row[k] for k in ('features_asof','mean_fit_cutoff','variance_cutoff'))
            or not np.allclose(mu,[row['home_mean'],row['away_mean']],rtol=0,atol=1e-12)
            or not np.allclose(cov,[[row['cov_hh'],row['cov_ha']],[row['cov_ha'],row['cov_aa']]],rtol=0,atol=1e-12)):
        raise ValueError('score law differs from its reviewed source row')
    return mu, cov


def attach(game, row, *, source, source_sha256, source_version='gamelines-rebuild-v2'):
    """Attach an eligible chronological panel row; ignore every outcome column.

    This is a retrospectively reconstructed raw score law, not an archived
    issuance or a certified distribution. No Platt/isotonic p enters the engine.
    """
    from dataclasses import replace
    if not row['eligible_oos']:
        raise ValueError('score law is not eligible OOS')
    law = dict(sport={'cbb':'ncaab'}.get(row['sport'],row['sport']), game_id=str(row['gid']),
        date=row['date'],home=row['home'],away=row['away'],
        mean=[float(row['home_mean']),float(row['away_mean'])],
        covariance=[[float(row['cov_hh']),float(row['cov_ha'])],
                    [float(row['cov_ha']),float(row['cov_aa'])]],
        features_asof=row['features_asof'],mean_fit_cutoff=row['mean_fit_cutoff'],
        variance_cutoff=row['variance_cutoff'],source=str(source),source_sha256=source_sha256,
        source_version=source_version,version=VERSION,
        uncertainty='covariance of earlier OOF score errors includes forecast uncertainty; no extra score noise',
        certified=False)
    validate(law,game)
    return replace(game,context=dict(game.context,score_law=law))


def draw_scores(law, n, rng):
    """Integer, nonnegative full-game scores; reject ties before prop allocation."""
    mu, cov = np.asarray(law['mean']), np.asarray(law['covariance'])
    scores = np.empty((n,2),dtype=np.int32)
    filled = 0
    for _ in range(128):
        draws = np.maximum(0,np.rint(rng.multivariate_normal(mu,cov,size=n-filled))).astype(np.int32)
        draws = draws[draws[:,0] != draws[:,1]]
        scores[filled:filled+len(draws)] = draws
        filled += len(draws)
        if filled == n:
            return scores
    raise ValueError('score law generated too many ties; no probability returned')
