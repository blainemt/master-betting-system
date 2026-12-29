"""CBB-only storage. Raw GET receipts are content addressed and never replaced."""
from datetime import datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path
import time

import requests

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / 'data/cbb'
HERE = Path(__file__).resolve().parent


def now():
    return datetime.now(timezone.utc).isoformat()


def save_json(path, value):
    path = Path(path)
    if not (path.resolve().is_relative_to(DATA) or path.resolve().is_relative_to(HERE)):
        raise ValueError('Writes must stay in data/cbb or research/cbb')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + '\n')


def body_is_valid(raw, binary=False):
    if binary:
        return raw.startswith(b'PAR1')
    try:
        json.loads(raw)
        return True
    except ValueError:
        return False


def load_receipt(directory, receipt, url, binary=False):
    if receipt['url'] != url:
        raise ValueError('Cache label URL collision')
    raw = gzip.decompress((directory / receipt['body']).read_bytes())
    if hashlib.sha256(raw).hexdigest() != receipt['sha256']:
        raise ValueError('Receipt checksum mismatch')
    if receipt.get('http_status') not in (None, 200) or not body_is_valid(raw, binary):
        return None
    return raw, receipt


def fetch(url, label, refresh=False, binary=False):
    """Read-only network, append-only receipts; cached unless explicitly refreshed.

    Invalid cached bodies (non-200, non-JSON, non-Parquet) are skipped so a
    failed refresh cannot poison later default runs. Failed attempts are not
    written as receipts.
    """
    directory = DATA / 'raw' / label
    directory.mkdir(parents=True, exist_ok=True)
    prior = sorted(directory.glob('*.receipt.json'))
    if prior and not refresh:
        last_error = None
        for path in reversed(prior):
            receipt = json.loads(path.read_text())
            try:
                loaded = load_receipt(directory, receipt, url, binary)
            except ValueError as exc:
                last_error = exc
                continue
            if loaded:
                raw, receipt = loaded
                return raw if binary else json.loads(raw), receipt
        # Fall through and refetch when every receipt is invalid.
    headers = {'User-Agent': 'master-betting-cbb-collect/1.0'}
    for attempt in range(3):
        try:
            response = requests.get(url, timeout=65, headers=headers, allow_redirects=True)
            if response.status_code != 200:
                raise requests.HTTPError(f'{response.status_code} for {url}', response=response)
            raw = response.content
            if not body_is_valid(raw, binary):
                raise ValueError(f'unexpected body for {url} ({len(raw)} bytes)')
            break
        except (requests.RequestException, ValueError):
            if attempt == 2:
                raise
            time.sleep(1 + attempt)
    digest = hashlib.sha256(raw).hexdigest()
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    body = digest + '.gz'
    if not (directory / body).exists():
        (directory / body).write_bytes(gzip.compress(raw, mtime=0))
    receipt = dict(url=url, fetched_at=now(), sha256=digest, body=body,
                   http_status=response.status_code, bytes=len(raw))
    save_json(directory / (stamp + '.receipt.json'), receipt)
    return raw if binary else json.loads(raw), receipt
