"""Immutable numeric serving inputs, independent of mutable historical schedules."""
import hashlib
import json
import math
from datetime import datetime
from zoneinfo import ZoneInfo


def history_cutoff(slate_date,issued_at):
    issued=datetime.fromisoformat(issued_at.replace('Z','+00:00'))
    if issued.tzinfo is None: raise ValueError('aware issuance required')
    return min(slate_date,issued.astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat())


def receipt(row, columns, artifact_path, signal_path=None):
    values={c:float(row[c]) for c in dict.fromkeys(list(columns)+['snap3','snap8']) if c in row}
    if not all(math.isfinite(v) for v in values.values()): raise ValueError('nonfinite serving feature')
    body=json.dumps(values,sort_keys=True,separators=(',',':'))
    return dict(schema='nfl-serving-inputs-v1',features=values,
                features_sha256=hashlib.sha256(body.encode()).hexdigest(),
                artifact_sha256=hashlib.sha256(artifact_path.read_bytes()).hexdigest(),
                signal_sha256=hashlib.sha256(signal_path.read_bytes()).hexdigest() if signal_path and signal_path.exists() else None,
                features_asof=str(row['features_asof']),
                schedule_policy='numeric features captured at forecast issuance; never reconstruct roof from a final-game table')


def verify(receipt):
    body=json.dumps(receipt['features'],sort_keys=True,separators=(',',':'))
    return receipt.get('schema')=='nfl-serving-inputs-v1' and hashlib.sha256(body.encode()).hexdigest()==receipt.get('features_sha256')
