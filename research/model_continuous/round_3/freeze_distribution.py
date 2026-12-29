#!/usr/bin/env python3
"""Manual research-only score-distribution freeze from a supplied input bundle.

Does not collect, authenticate, commit, schedule, quote, grade or promote.
A local timestamp and exclusive file do not prove independent issuance.
"""
import argparse
import hashlib
import json
import os
from datetime import date, datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
import numpy
import scipy
from models import gamelines_certified as model
from evidence_gate import stamp


def sha(data):
    return hashlib.sha256(data).hexdigest()


def now():
    return datetime.now(timezone.utc)


def build(bundle_bytes, artifact_bytes, moment=None):
    """Return candidates; caller must recheck starts after all computation."""
    moment = moment or now()
    doc = json.loads(bundle_bytes)
    if not isinstance(doc, dict) or not isinstance(doc.get('events'), list) or not doc['events']:
        raise ValueError('nonempty events required')
    receipts = doc.get('source_receipts')
    if not isinstance(receipts, list) or not receipts:
        raise ValueError('source receipts required')
    for r in receipts:
        h = r.get('sha256') if isinstance(r, dict) else None
        if (not isinstance(h, str) or len(h) != 64 or any(c not in '0123456789abcdef' for c in h)
                or not r.get('source') or stamp(r.get('received_at')) > moment):
            raise ValueError('invalid source receipt')
    histories = doc.get('history')
    if not isinstance(histories, dict):
        raise ValueError('sport histories required')
    out, identities = [], set()
    with TemporaryDirectory(prefix='score-forecast-') as tmp:
        artifact_path = Path(tmp)/'artifact.json'
        artifact_path.write_bytes(artifact_bytes)
        for event in doc['events']:
            sport = event.get('sport')
            if sport not in ('nba', 'nhl') or not all(event.get(k) for k in ('event_id','home','away','date','start_utc')):
                raise ValueError('incomplete or unsupported event')
            if any(k in event for k in ('home_score', 'away_score', 'result', 'settlement', 'ask', 'bid')):
                raise ValueError('target event contains outcome or price fields')
            if event['home'] == event['away']:
                raise ValueError('identical teams')
            start = stamp(event['start_utc'])
            day = date.fromisoformat(event['date']).isoformat()
            if start <= moment or start.astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat() != day:
                raise ValueError('started event or Pacific date mismatch')
            key = (sport, str(event['event_id']))
            if key in identities:
                raise ValueError('duplicate event')
            identities.add(key)
            hist = histories.get(sport)
            if not isinstance(hist, list) or not hist or any(r.get('date', '9999') >= day for r in hist):
                raise ValueError('history missing or includes forecast date')
            target = dict(gid=str(event['event_id']), home=event['home'], away=event['away'],
                          season=int(day[:4])-(int(day[5:7]) < 7), neutral=bool(event.get('neutral', False)))
            result = model.forecast_game(sport, day, target, hist, 'ML', 'home', artifacts_path=artifact_path)
            mu = [result['home_mean'], result['away_mean']]
            cov = numpy.asarray(result['covariance'], dtype=float)
            if (not all(numpy.isfinite(v) and v >= 0 for v in mu) or cov.shape != (2, 2)
                    or not numpy.isfinite(cov).all() or not numpy.allclose(cov, cov.T)
                    or numpy.linalg.eigvalsh(cov).min() <= 0):
                raise ValueError('invalid score distribution')
            out.append(dict(sport=sport, event_id=str(event['event_id']), home=event['home'], away=event['away'],
                            date=day, start_utc=start.isoformat(), model_version=result['version'],
                            mean=mu, covariance=result['covariance'],
                            features_asof=result['features_asof'], injury_context='unknown; omitted',
                            source_receipts=receipts))
    return out


def freeze(bundle_path, output_path):
    bundle = Path(bundle_path).read_bytes()
    artifact = model.ARTIFACT.read_bytes()
    model_code = Path(model.__file__).read_bytes()
    tool_code = Path(__file__).read_bytes()
    started = now()
    forecasts = build(bundle, artifact, started)
    frozen = now()
    if any(stamp(row['start_utc']) <= frozen for row in forecasts):
        raise ValueError('event started during calculation')
    if model.ARTIFACT.read_bytes() != artifact or Path(model.__file__).read_bytes() != model_code:
        raise ValueError('model code or artifact changed during calculation')
    for row in forecasts:
        row['calculated_at'] = frozen.isoformat()
    result = dict(schema='research-manual-score-freeze-v1', calculated_at=frozen.isoformat(),
                  eligible_for_oos=False,
                  input_started_at=started.isoformat(),
                  limitations=['local time and source receipts are not independently authenticated',
                               'input market independence, schedule identity and settlement unverified',
                               'calculation time precedes file persistence and is not an issuance timestamp',
                               'not a custody certificate or production forecast'],
                  input_bundle_sha256=sha(bundle), input_bundle_utf8=bundle.decode('utf-8'),
                  artifact_sha256=sha(artifact), artifact_utf8=artifact.decode('utf-8'),
                  model_source_sha256=sha(model_code), producer_sha256=sha(tool_code),
                  python=sys.version, numpy=numpy.__version__, scipy=scipy.__version__, forecasts=forecasts)
    blob = (json.dumps(result, sort_keys=True, allow_nan=False, separators=(',', ':'))+'\n').encode()
    path = Path(output_path)
    with path.open('xb') as stream:
        stream.write(blob); stream.flush(); os.fsync(stream.fileno())
    return len(forecasts), sha(blob)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--bundle', required=True, help='JSON input bundle; no market or outcome data for target games')
    ap.add_argument('--output', required=True, help='new output file; never overwrites')
    args = ap.parse_args()
    n, digest = freeze(args.bundle, args.output)
    print(json.dumps({'forecasts': n, 'sha256': digest, 'custody_authenticated': False}))


if __name__ == '__main__':
    main()
