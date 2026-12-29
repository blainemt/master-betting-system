"""Append-only, content-addressed frozen forecast registry."""
import hashlib
import json
from pathlib import Path

REGISTRY=Path(__file__).resolve().parents[1]/'data/engine/registry.jsonl'


def _digest(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''): h.update(chunk)
    return h.hexdigest()


def _records():
    return [json.loads(s) for s in REGISTRY.read_text().splitlines() if s] if REGISTRY.exists() else []


def register(model_id, version, params, forecast_path):
    params=json.loads(json.dumps(params,sort_keys=True,allow_nan=False))
    row=dict(model_id=model_id,version=version,params=params,
             params_sha256=hashlib.sha256(json.dumps(params,sort_keys=True).encode()).hexdigest(),
             forecast_path=str(Path(forecast_path).resolve()),forecast_sha256=_digest(forecast_path))
    for old in _records():
        if (old['model_id'],old['version'])==(model_id,version):
            if any(old[k]!=row[k] for k in ('params_sha256','forecast_sha256')):
                raise ValueError('frozen model/version already registered with different hash')
            return old
    REGISTRY.parent.mkdir(parents=True,exist_ok=True)
    with REGISTRY.open('a') as f: f.write(json.dumps(row,sort_keys=True)+'\n')
    return row


def verify(model_id, version):
    for row in _records():
        if (row['model_id'],row['version'])==(model_id,version):
            return (_digest(row['forecast_path'])==row['forecast_sha256'] and
                    hashlib.sha256(json.dumps(row['params'],sort_keys=True).encode()).hexdigest()==row['params_sha256'])
    raise KeyError((model_id,version))
