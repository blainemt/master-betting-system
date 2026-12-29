#!/usr/bin/env python3
"""Restore missing paths from local ops archives; never replace existing data.

Uses bounded streaming reads and the archive SHA256 manifests. Dry run by default.
No network, database, service, list, or betting operations.
"""
from __future__ import annotations

import argparse
from collections import Counter
import gzip
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import tarfile
import uuid

ROOT = Path(__file__).resolve().parents[2]
BLOCK = 1024 * 1024


def destination(raw, relative):
    path = PurePosixPath(relative)
    if (not path.parts or path.is_absolute() or '..' in path.parts
            or path.parts[0].startswith('.') or '\\' in relative):
        raise ValueError(f'Unsafe raw path: {relative}')
    target = raw.joinpath(*path.parts)
    if any(p.is_symlink() for p in (target, *target.parents)):
        raise ValueError(f'Symlink in restore path: {relative}')
    return target


def inventory(raw):
    records = []
    for archive in sorted((raw / '.ops_archives').glob('captures-*.tar.gz')):
        if archive.is_symlink():
            raise ValueError('Symlink archive')
        manifest = None
        with tarfile.open(archive, 'r|gz') as source:
            for member in source:
                if member.name == 'MANIFEST.json':
                    manifest = json.load(source.extractfile(member))
                    break
        if not manifest or manifest.get('version') != 1:
            raise ValueError(f'Missing manifest: {archive}')
        for row in manifest['files']:
            target = destination(raw, row['path'])
            records.append(dict(row, archive=archive.name, missing=not target.exists()))
    if len({r['path'] for r in records}) != len(records):
        raise ValueError('Duplicate paths across archives require manual inspection')
    return records


def restore(raw, records):
    receipts = []
    by_archive = {}
    for row in records:
        by_archive.setdefault(row['archive'], {})['captures/' + row['path']] = row
    needed = sum(r['size'] for r in records if not destination(raw, r['path']).exists())
    if shutil.disk_usage(raw).free < needed + 2_000_000_000:
        raise RuntimeError('Insufficient disk for full restore plus 2 GB reserve')
    for name, expected in by_archive.items():
        seen = set()
        with tarfile.open(raw / '.ops_archives' / name, 'r|gz') as source:
            for member in source:
                if member.name == 'MANIFEST.json':
                    continue
                if member.name not in expected or not member.isfile() or member.name in seen:
                    raise ValueError(f'Unexpected archive member: {member.name}')
                seen.add(member.name)
                row = expected[member.name]
                if member.size != row['size']:
                    raise ValueError(f'Size mismatch: {member.name}')
                target = destination(raw, row['path'])
                if target.exists():
                    receipts.append(dict(path=row['path'], status='existing_preserved'))
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                temporary = target.with_name('.raw_restore_' + uuid.uuid4().hex + '.partial')
                digest = hashlib.sha256()
                with temporary.open('xb') as output:
                    stream = source.extractfile(member)
                    for block in iter(lambda: stream.read(BLOCK), b''):
                        digest.update(block)
                        output.write(block)
                    output.flush()
                    os.fsync(output.fileno())
                if digest.hexdigest() != row['sha256']:
                    # Retain a failed partial for inspection, never publish it.
                    raise ValueError(f'SHA256 mismatch: {member.name}; partial retained')
                os.utime(temporary, ns=(row['mtime_ns'], row['mtime_ns']))
                try:
                    # Atomic exclusive publication, even if a scheduler fetch
                    # created this path after the earlier existence check.
                    os.link(temporary, target)
                    status = 'restored_verified'
                except FileExistsError:
                    status = 'concurrent_existing_preserved'
                # Only our redundant temporary link is removed. All original
                # archives and every preexisting destination remain untouched.
                temporary.unlink()
                receipts.append(dict(path=row['path'], archive=name, status=status,
                                     size=row['size'], sha256=row['sha256']))
        if seen != set(expected):
            raise ValueError(f'Archive missing expected members: {name}')
        print(json.dumps(dict(archive=name, completed=len(seen))), flush=True)
    return receipts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--evidence', type=Path, required=True)
    args = parser.parse_args()
    args.evidence.mkdir(parents=True, exist_ok=True)
    raw = ROOT / 'data/raw'
    records = inventory(raw)
    with gzip.open(args.evidence / 'inventory.json.gz', 'xt') as stream:
        json.dump(records, stream)
    summary = dict(files=len(records), missing=sum(r['missing'] for r in records),
                   missing_bytes=sum(r['size'] for r in records if r['missing']),
                   missing_by_tree=dict(Counter(r['path'].split('/')[0]
                                                for r in records if r['missing'])))
    if args.apply:
        receipts = restore(raw, records)
        with gzip.open(args.evidence / 'restore_receipts.json.gz', 'xt') as stream:
            json.dump(receipts, stream)
        summary['statuses'] = dict(Counter(r['status'] for r in receipts))
        summary['remaining_missing'] = [r['path'] for r in records
                                        if not destination(raw, r['path']).exists()]
    (args.evidence / 'restore_summary.json').write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
