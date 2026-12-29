#!/usr/bin/env python3
"""Hash collected response archives. This is a custody inventory, not a score."""
import datetime as dt
import gzip
import hashlib
import json
from pathlib import Path

root = Path(__file__).resolve().parent
source = root / 'public_snapshot'
items = []
errors = []
for path in sorted(source.glob('*/*.json.gz')):
    try:
        raw = path.read_bytes()
        record = json.loads(gzip.decompress(raw))
        stamp = dt.datetime.fromisoformat(record['known_at'].replace('Z', '+00:00'))
        if stamp.tzinfo is None or stamp.utcoffset() is None:
            raise ValueError('missing timezone')
        items.append({'path': str(path.relative_to(root)),
                      'archive_sha256': hashlib.sha256(raw).hexdigest(),
                      'known_at': record['known_at'], 'url': record['url'],
                      'response_sha256': record['sha256']})
    except (OSError, ValueError, KeyError, TypeError) as exc:
        errors.append({'path': str(path.relative_to(root)), 'error': type(exc).__name__})
manifest = {'generated_at': dt.datetime.now(dt.timezone.utc).isoformat(),
            'note': 'Observed response timestamps; source completeness and historical availability are not established.',
            'files': items, 'errors': errors}
out = root / 'source_manifest.json'
with out.open('x') as f:
    json.dump(manifest, f, separators=(',', ':'))
    f.write('\n')
print('inventoried', len(items), 'unreadable', len(errors))
