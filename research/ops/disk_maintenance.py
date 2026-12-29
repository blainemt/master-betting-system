#!/usr/bin/env python3
"""Copy data/raw captures older than seven days into verified archives.

Dry run unless --apply. Originals and database backups always stay in place.
Archives contain original relative paths and a SHA256 manifest. Every member is
read back and verified. No file or directory is removed.
"""
from __future__ import annotations

import argparse
import fcntl
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import stat
import sys
import tarfile
import time
import uuid

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from ops_runtime import write_json

AGE = 7 * 86400
ALERT_BYTES = 15_000_000_000  # 15 GB, decimal, as requested
ARCHIVES = '.ops_archives'
COMPRESSED = ('.gz', '.bz2', '.xz', '.zip', '.zst', '.tgz', '.7z')
CONTROL = ('.lock', '.partial', '.tmp', '.log', '.status', '.pid')
BACKUP_DB = re.compile(r'(?:master\.db[._-](?:bak|backup|box-store-snap).*|master[_-].*\.db)\Z')


def identity(s):
    return (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)


def sha256_file(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def regular(path):
    s = path.lstat()
    return stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and path.resolve() == path.absolute()


def raw_candidates(raw, now):
    if raw.is_symlink():
        raise ValueError('Refusing a symlink for data/raw')
    if not raw.exists():
        return []
    found = []
    for base, dirs, files in os.walk(raw, followlinks=False):
        dirs[:] = sorted(d for d in dirs if d != ARCHIVES and not (Path(base) / d).is_symlink())
        for name in sorted(files):
            p = Path(base) / name
            # Control files and database files are never raw capture candidates.
            if (name.endswith(COMPRESSED + CONTROL) or '.db' in name
                    or '.sqlite' in name or name.startswith('.')):
                continue
            if not regular(p):
                continue
            s = p.stat()
            # A newly copied/backdated capture may have an old mtime; ctime must
            # also be old. Never archive a file touched in the last seven days.
            if max(s.st_mtime, s.st_ctime) < now - AGE:
                found.append((p, s))
    return found


def groups(candidates, limit):
    batch, size = [], 0
    for item in candidates:
        if batch and size + item[1].st_size > limit:
            yield batch
            batch, size = [], 0
        batch.append(item)
        size += item[1].st_size
    if batch:
        yield batch


def verify_archive(path):
    """Read every byte, check gzip CRC/trailer, names, sizes and member hashes."""
    actual = {}
    manifest = None
    with tarfile.open(path, 'r|gz') as archive:
        for member in archive:
            if not member.isfile() or member.name in actual:
                raise ValueError(f'Unexpected or duplicate archive member: {member.name}')
            stream = archive.extractfile(member)
            if member.name == 'MANIFEST.json':
                if manifest is not None:
                    raise ValueError('Duplicate manifest')
                manifest = json.load(stream)
            else:
                if not member.name.startswith('captures/') or '..' in Path(member.name).parts:
                    raise ValueError('Unsafe archive member')
                h = hashlib.sha256()
                size = 0
                for block in iter(lambda: stream.read(1024 * 1024), b''):
                    size += len(block)
                    h.update(block)
                actual[member.name] = (size, h.hexdigest())
    # tarfile stops at tar EOF; gzip must also reach its own EOF to verify CRC.
    import gzip
    with gzip.open(path, 'rb') as compressed:
        while compressed.read(1024 * 1024):
            pass
    if not manifest or manifest.get('version') != 1:
        raise ValueError('Missing archive manifest')
    expected = {f'captures/{r["path"]}': (r['size'], r['sha256']) for r in manifest['files']}
    if len(expected) != len(manifest['files']) or actual != expected:
        raise ValueError('Archive contents failed SHA256/size verification')
    return manifest['files']


def archive_batch(raw, batch):
    target_dir = raw / ARCHIVES
    target_dir.mkdir(exist_ok=True)
    if target_dir.is_symlink():
        raise ValueError('Archive directory cannot be a symlink')
    description = [(str(p.relative_to(raw)), identity(s)) for p, s in batch]
    token = hashlib.sha256(json.dumps(description).encode()).hexdigest()[:24]
    target = target_dir / f'captures-{token}.tar.gz'
    if target.is_symlink():
        raise ValueError('Archive target cannot be a symlink')
    if not target.exists():
        temporary = target_dir / f'{target.name}.{uuid.uuid4().hex}.partial'
        manifest = []
        # Exclusive creation preserves unfinished archives from interrupted runs.
        with temporary.open('xb') as dest:
            with tarfile.open(fileobj=dest, mode='w:gz', compresslevel=3) as archive:
                for p, original_stat in batch:
                    if not regular(p) or identity(p.stat()) != identity(original_stat):
                        raise RuntimeError(f'Capture changed before compression: {p}')
                    relative = str(p.relative_to(raw))
                    info = archive.gettarinfo(str(p), arcname='captures/' + relative)
                    h = hashlib.sha256()
                    class Reader:
                        def read(self, size=-1):
                            block = source.read(size)
                            h.update(block)
                            return block
                    with p.open('rb') as source:
                        archive.addfile(info, Reader())
                    if identity(p.stat()) != identity(original_stat):
                        raise RuntimeError(f'Capture changed during compression: {p}')
                    manifest.append(dict(path=relative, size=info.size, sha256=h.hexdigest(),
                                         mtime_ns=original_stat.st_mtime_ns))
                body = json.dumps(dict(version=1, files=manifest)).encode()
                info = tarfile.TarInfo('MANIFEST.json')
                info.size = len(body)
                archive.addfile(info, io.BytesIO(body))
            dest.flush()
            os.fsync(dest.fileno())
        verify_archive(temporary)
        os.replace(temporary, target)
        fd = os.open(target_dir, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    verified = verify_archive(target)
    expected_paths = {str(p.relative_to(raw)) for p, _ in batch}
    if expected_paths != {r['path'] for r in verified}:
        raise ValueError('Existing archive does not match planned batch')
    by_path = {r['path']: r for r in verified}
    changed = []
    for p, original_stat in batch:
        # Runtime inputs also live under data/raw (names, weekly stats, boxes,
        # game histories). Age never establishes that a consumer can lose its
        # path. Archives are additional copies, never a reason to unlink data.
        record = by_path[str(p.relative_to(raw))]
        if (not regular(p) or identity(p.stat()) != identity(original_stat)
                or sha256_file(p) != record['sha256']
                or identity(p.stat()) != identity(original_stat)):
            changed.append(str(p))
            continue
    return dict(archive=str(target), verified=True, archived_files=len(batch),
                removed_files=0, original_bytes_removed=0,
                originals_kept=len(batch),
                compressed_bytes=target.stat().st_size, changed_files_kept=changed)


def backup_candidates(data):
    """Recognize loose master backups and dedicated backups_pre_*.tar.gz bundles.

    Do not recurse into research, raw, lists, real_bets or unrelated archives.
    """
    found = []
    for p in sorted(data.iterdir()):
        if not p.is_file() or not regular(p):
            continue
        if BACKUP_DB.fullmatch(p.name):
            found.append(p)
        elif re.fullmatch(r'backups_pre_[A-Za-z0-9_-]+\.tar\.gz', p.name):
            with tarfile.open(p, 'r:gz') as archive:
                if any(BACKUP_DB.fullmatch(Path(m.name).name) for m in archive if m.isfile()):
                    found.append(p)
    # Also support backup_sqlite.py's conventional data/backups*/master_*.db.
    for directory in sorted(data.glob('backups*')):
        if directory.is_dir() and not directory.is_symlink():
            found.extend(p for p in directory.iterdir() if p.is_file() and regular(p)
                         and BACKUP_DB.fullmatch(p.name))
    return sorted(found, key=lambda p: (p.stat().st_mtime_ns, str(p)), reverse=True)


def maintain(root=ROOT, apply=False, now=None, shard_bytes=512 * 1024 * 1024):
    root = Path(root).resolve()
    data, now = root / 'data', time.time() if now is None else now
    if data.is_symlink():
        raise ValueError('Refusing a symlink for data')
    raw = data / 'raw'
    candidates = raw_candidates(raw, now)
    backups = backup_candidates(data)
    result = dict(apply=apply, at_unix=now, deletion_disabled=True,
                  raw_eligible_files=len(candidates),
                  raw_eligible_bytes=sum(s.st_size for _, s in candidates),
                  backups_kept=[str(p) for p in backups[:2]],
                  backups_to_remove=[str(p) for p in backups[2:]],
                  backups_removed=[], archives=[], free_bytes_before=shutil.disk_usage(root).free)
    if apply:
        # Alert before compression too, so a later I/O failure cannot hide an
        # already-low disk. The independent watchdog also checks every minute.
        write_json(data / 'ops/disk.alert.json',
                   dict(active=result['free_bytes_before'] < ALERT_BYTES,
                        free_bytes=result['free_bytes_before'], threshold_bytes=ALERT_BYTES,
                        checked_at_unix=time.time()))
        for batch in groups(candidates, shard_bytes):
            receipt = archive_batch(raw, batch)
            result['archives'].append(receipt)
            print(json.dumps(dict(progress='archive_verified', **receipt)), flush=True)
        # Keep the retention plan visible, but --apply no longer authorizes
        # deleting backups either. Deletion needs a separate operator decision.
    result['free_bytes_after'] = shutil.disk_usage(root).free
    result['low_disk_alert'] = result['free_bytes_after'] < ALERT_BYTES
    if apply:
        ops = data / 'ops'
        write_json(ops / 'disk_maintenance.json', result)
        write_json(ops / 'disk.alert.json', dict(active=result['low_disk_alert'],
                   free_bytes=result['free_bytes_after'], threshold_bytes=ALERT_BYTES,
                   checked_at_unix=time.time()))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    if args.apply:
        (ROOT / 'data/ops').mkdir(parents=True, exist_ok=True)
        with (ROOT / 'data/ops/disk_maintenance.lock').open('a') as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                parser.exit(1, 'Another maintenance run holds the lock; no action taken.\n')
            result = maintain(apply=True)
    else:
        result = maintain()
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
