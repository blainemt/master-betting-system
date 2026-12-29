"""Frozen train-only projection corrections approved by the offline signal lab.
No extra third-party dependency is needed by the serving app.
"""
import json
from functools import lru_cache
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]


@lru_cache(maxsize=16)
def _read(path, stamp):
    return json.loads(Path(path).read_text())


def config(league, market):
    path = ROOT/'models/lab/artifacts'/f'{league}_{market}.json'
    if not path.exists():
        return None
    return _read(str(path), path.stat().st_mtime_ns)


def apply(model, frame, league, market, date):
    """Return corrected means; fail closed if the frozen base no longer matches."""
    mu = model.mean(frame)
    cfg = config(league, market)
    if cfg is None:
        return mu
    if date <= cfg['train_max_date']:
        raise ValueError('Signal lab training cutoff must precede forecast date')
    if (model.family != cfg['base_family'] or model.train_max_date != cfg['base_train_max_date']):
        raise ValueError('Signal lab correction does not match current projection artifact; rerun lab')
    delta = cfg['intercept']
    for col, center, scale, coefficient in zip(cfg['columns'], cfg['center'], cfg['scale'], cfg['coefficients']):
        delta = delta + (frame[col].to_numpy(float)-center)/scale*coefficient
    return (mu+delta).clip(.01)
