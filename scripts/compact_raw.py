#!/usr/bin/env python3
"""Lossless compact of cold raw captures into zstd archives or in-place .zst files.

Verifies sha256 (in-place) or manifest sha256 + counts + byte totals (tar.zst)
BEFORE removing originals. Refuses to start or continue if free space would
drop below --min-free-gb. Never touches live DBs, WAL/SHM, lock/pid files,
box-store snaps, open files, or paths modified more recently than --days.

Examples:
  python3 scripts/compact_raw.py --dry-run
  python3 scripts/compact_raw.py --days 1 --targets pm gap_raw gap_normalized gap_game_lines_raw
  python3 scripts/compact_raw.py --days 2 --targets research_finished
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import stat
import sys
import tarfile
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARCHIVES = ROOT / 'data' / 'raw' / '.ops_archives'
# Content-addressed ESPN body that capture_gap_loop.depthchart_block re-reads.
KEEP_RAW = {
    '99d9548c930ca6d08e9f0bb1ca3cdd1e4047e4082de10404098721f83f1f577d',
}
SKIP_SUFFIXES = (
    '.sqlite3', '.sqlite', '.db', '.sqlite3-wal', '.sqlite3-shm',
    '.db-wal', '.db-shm', '.lock', '.pid', '.tmp',
    '.tar', '.gz', '.tgz', '.zst', '.tar.zst', '.tar.gz',
)
SKIP_NAMES = {
    'HEALTH.json', 'state.json', 'supervisor.lock',
    'game_lines.sqlite3.capture.lock',
}
SKIP_DIR_NAMES = {'.archives', '.ops_archives', '.git', '__pycache__'}
# Live models still glob and open these raw JSON trees; do not pack them.
DEFAULT_SKIP_TREES = {
    ROOT / 'data' / 'raw' / 'cfb',
    ROOT / 'data' / 'raw' / 'nba_v2',
}


def log(msg: str) -> None:
    ts = datetime.now().astimezone().strftime('%Y-%m-%d %H:%M:%S %Z')
    print(f'[{ts}] {msg}', flush=True)


def avail_bytes(path: Path) -> int:
    s = os.statvfs(path)
    return s.f_bavail * s.f_frsize


def require_free(path: Path, min_free: int, extra: int = 0) -> None:
    have = avail_bytes(path)
    if have - extra < min_free:
        raise SystemExit(
            f'refusing to continue: {have / (1<<30):.2f} GiB free, '
            f'need {min_free / (1<<30):.2f} GiB floor'
            + (f' plus {extra / (1<<30):.2f} GiB headroom' if extra else '')
        )


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def open_paths() -> set[str]:
    found: set[str] = set()
    for fd_dir in Path('/proc').glob('[0-9]*/fd'):
        try:
            for fd in fd_dir.iterdir():
                try:
                    target = os.readlink(fd)
                except OSError:
                    continue
                if target.startswith('/'):
                    found.add(os.path.realpath(target))
        except OSError:
            continue
    return found


def is_unsafe_name(path: Path) -> bool:
    name = path.name
    if name in SKIP_NAMES:
        return True
    if 'box-store-snap-' in name:
        return True
    if name.endswith(SKIP_SUFFIXES):
        return True
    if name.endswith('.tmp.zst') or name.endswith('.zst.tmp'):
        return True
    return False


def iter_files(root: Path):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIR_NAMES]
        for fn in filenames:
            yield Path(dirpath) / fn


def select_files(root: Path, cutoff: float, opened: set[str], extra_keep: set[str] | None = None) -> list[Path]:
    chosen: list[Path] = []
    extra_keep = extra_keep or set()
    for path in iter_files(root):
        try:
            st = path.lstat()
        except FileNotFoundError:
            continue
        if not stat.S_ISREG(st.st_mode):
            continue
        if st.st_mtime >= cutoff:
            continue
        if is_unsafe_name(path):
            continue
        real = os.path.realpath(path)
        if real in opened or real in extra_keep:
            continue
        if path.name in KEEP_RAW or path.name in extra_keep:
            continue
        chosen.append(path)
    chosen.sort()
    return chosen


def copy_game_lines_receipts() -> int:
    """Mirror the supervisor: copy uncopied game_lines receipts into receipts/."""
    src_dir = ROOT / 'data' / 'raw' / 'gap_capture' / 'game_lines_raw'
    dest_dir = ROOT / 'data' / 'raw' / 'gap_capture' / 'receipts'
    dest_dir.mkdir(parents=True, exist_ok=True)
    copied = 0
    if not src_dir.exists():
        return 0
    for path in src_dir.glob('*.receipt.json'):
        dest = dest_dir / ('game_lines_' + path.name)
        if dest.exists():
            continue
        dest.write_bytes(path.read_bytes())
        copied += 1
    return copied


# --- in-place --------------------------------------------------------------

def compact_inplace(files: list[Path], *, level: int, min_free: int, dry_run: bool) -> tuple[int, int, int]:
    raw_bytes = comp_bytes = done = 0
    for path in files:
        require_free(ROOT, min_free)
        zst = Path(str(path) + '.zst')
        size = path.stat().st_size
        raw_bytes += size
        if dry_run:
            continue
        if zst.exists():
            # Already compressed in a previous run; verify then drop the raw copy.
            try:
                from scripts.zst_file import decompress_bytes  # type: ignore
            except Exception:
                sys.path.insert(0, str(ROOT))
                from scripts.zst_file import decompress_bytes  # type: ignore
            if hashlib.sha256(decompress_bytes(zst)).hexdigest() != sha256_file(path):
                raise SystemExit(f'existing zst does not match original: {path}')
            path.unlink()
            comp_bytes += zst.stat().st_size
            done += 1
            continue
        orig_hash = sha256_file(path)
        sys.path.insert(0, str(ROOT))
        from scripts.zst_file import compress_file, decompress_bytes  # type: ignore
        compress_file(path, zst, level=level)
        if hashlib.sha256(decompress_bytes(zst)).hexdigest() != orig_hash:
            zst.unlink(missing_ok=True)
            raise SystemExit(f'verification failed, original left in place: {path}')
        path.unlink()
        comp_bytes += zst.stat().st_size
        done += 1
        if done % 500 == 0:
            log(f'  inplace {done}/{len(files)} files, {comp_bytes/(1<<30):.2f} GiB zst so far')
    return done, raw_bytes, comp_bytes


# --- tar.zst ---------------------------------------------------------------

def pack_tar_zst(files: list[Path], archive: Path, *, level: int, min_free: int, base: Path, dry_run: bool) -> tuple[int, int, int]:
    import zstandard as zstd

    manifest_rows = []
    raw_bytes = 0
    if dry_run:
        raw_bytes = sum(path.stat().st_size for path in files)
        return 0, raw_bytes, 0
    for path in files:
        st = path.stat()
        rel = str(path.relative_to(base))
        manifest_rows.append({
            'path': rel,
            'size': st.st_size,
            'sha256': sha256_file(path),
            'mtime': int(st.st_mtime),
            'mode': st.st_mode,
        })
        raw_bytes += st.st_size

    # JSON/JSONL typically shrinks 8-20x; reserve 2 GiB for the archive write,
    # or 15% of raw, whichever is larger, without pretending the archive equals the raw size.
    reserve = max(2 * (1 << 30), int(raw_bytes * 0.15))
    require_free(ROOT, min_free, extra=reserve)

    archive.parent.mkdir(parents=True, exist_ok=True)
    manifest_path = Path(str(archive) + '.manifest.jsonl')
    tmp = Path(str(archive) + '.tmp')
    man_tmp = Path(str(manifest_path) + '.tmp')
    with man_tmp.open('w') as mf:
        for row in manifest_rows:
            mf.write(json.dumps(row) + '\n')
    os.replace(man_tmp, manifest_path)

    params = zstd.ZstdCompressionParameters.from_level(level, threads=-1)
    cctx = zstd.ZstdCompressor(compression_params=params)
    log(f'  packing {len(files)} files, {raw_bytes/(1<<30):.2f} GiB -> {archive.name}')
    with tmp.open('wb') as out:
        with cctx.stream_writer(out) as writer:
            with tarfile.open(fileobj=writer, mode='w|') as tar:
                for row, path in zip(manifest_rows, files):
                    info = tarfile.TarInfo(name=row['path'])
                    info.size = row['size']
                    info.mtime = row['mtime']
                    info.mode = stat.S_IMODE(row['mode'])
                    with path.open('rb') as fh:
                        tar.addfile(info, fh)
    os.replace(tmp, archive)
    comp_bytes = archive.stat().st_size
    log(f'  archive {comp_bytes/(1<<30):.2f} GiB; verifying stream...')
    verify_tar_zst(archive, manifest_rows)
    log('  verification ok; removing originals')
    for path in files:
        path.unlink()
    return len(files), raw_bytes, comp_bytes


def verify_tar_zst(archive: Path, manifest_rows: list[dict]) -> None:
    import zstandard as zstd
    expected = {row['path']: row for row in manifest_rows}
    seen = 0
    total = 0
    dctx = zstd.ZstdDecompressor()
    with archive.open('rb') as fh, dctx.stream_reader(fh) as reader:
        with tarfile.open(fileobj=reader, mode='r|') as tar:
            while True:
                info = tar.next()
                if info is None:
                    break
                if not info.isfile():
                    continue
                row = expected.get(info.name)
                if row is None:
                    raise SystemExit(f'verify: unexpected member {info.name}')
                h = hashlib.sha256()
                src = tar.extractfile(info)
                assert src is not None
                while True:
                    chunk = src.read(1 << 20)
                    if not chunk:
                        break
                    h.update(chunk)
                digest = h.hexdigest()
                if digest != row['sha256'] or info.size != row['size']:
                    raise SystemExit(
                        f'verify mismatch {info.name}: sha {digest} vs {row["sha256"]}, '
                        f'size {info.size} vs {row["size"]}'
                    )
                seen += 1
                total += info.size
    if seen != len(manifest_rows):
        raise SystemExit(f'verify count {seen} != manifest {len(manifest_rows)}')
    if total != sum(r['size'] for r in manifest_rows):
        raise SystemExit('verify byte total mismatch')


def git_tracked(root: Path) -> set[str]:
    import subprocess
    try:
        out = subprocess.check_output(
            ['git', 'ls-files', '-z', '--', str(root.relative_to(ROOT))],
            cwd=ROOT,
        )
    except subprocess.CalledProcessError:
        return set()
    return {x.decode() for x in out.split(b'\0') if x}


def select_research_untracked(cutoff: float, opened: set[str], min_age_days: float) -> list[tuple[Path, list[Path]]]:
    """Finished research rounds only: untracked files older than cutoff.

    Skips currently active overnight_nov3 workstream folders (recently
    written or the live/previous Codex rounds).
    """
    groups: list[tuple[Path, list[Path]]] = []
    skip_exact = {
        ROOT / 'research' / 'overnight_nov3' / 'queue',
        ROOT / 'research' / 'overnight_nov3' / 'pids',
        ROOT / 'research' / 'overnight_nov3' / 'heartbeats',
    }
    # Live Codex rounds observed this session plus their immediate predecessors.
    skip_names = {
        'backtest_round_37', 'backtest_round_38',
        'dabble_round_34', 'dabble_round_35',
    }
    for base in (ROOT / 'research' / 'overnight_nov3', ROOT / 'research' / 'loop_runs'):
        if not base.exists():
            continue
        tracked = git_tracked(base)
        for child in sorted(p for p in base.iterdir() if p.is_dir()):
            if child in skip_exact or child.name in skip_names:
                continue
            # If anything in the round was written after cutoff, treat as live.
            newest = 0.0
            for path in iter_files(child):
                try:
                    newest = max(newest, path.stat().st_mtime)
                except FileNotFoundError:
                    continue
            if newest >= cutoff:
                continue
            chosen: list[Path] = []
            for path in iter_files(child):
                try:
                    st = path.lstat()
                except FileNotFoundError:
                    continue
                if not stat.S_ISREG(st.st_mode):
                    continue
                if st.st_mtime >= cutoff:
                    continue
                if is_unsafe_name(path):
                    # For research, sqlite copies *are* compactable (not live DBs).
                    # Only skip snaps/locks/tmp/already-compressed.
                    if 'box-store-snap-' in path.name or path.name.endswith(('.lock', '.pid', '.tmp', '.zst', '.tar.zst', '.tar.gz', '.tgz')):
                        continue
                    # allow .sqlite / .db in research
                    if path.suffix in {'.sqlite3', '.sqlite', '.db'} or path.name.endswith(('.sqlite3-wal', '.sqlite3-shm', '.db-wal', '.db-shm', '.before.sqlite')):
                        pass
                    else:
                        if path.name.endswith(('.gz', '.tar')):
                            continue
                real = os.path.realpath(path)
                if real in opened:
                    continue
                rel = str(path.relative_to(ROOT))
                if rel in tracked:
                    continue
                chosen.append(path)
            if chosen:
                groups.append((child, chosen))
    return groups


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--days', type=float, default=1.0, help='only files not modified in this many days (default 1)')
    p.add_argument('--min-free-gb', type=float, default=20.0)
    p.add_argument('--level', type=int, default=10)
    p.add_argument('--dry-run', action='store_true')
    p.add_argument(
        '--targets',
        nargs='+',
        default=['pm', 'gap_raw', 'gap_normalized', 'gap_game_lines_raw'],
        choices=['pm', 'gap_raw', 'gap_normalized', 'gap_game_lines_raw', 'research_finished', 'all'],
    )
    return p.parse_args()


def main() -> int:
    # Allow "from scripts.zst_file import ..." when run as a file.
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))

    args = parse_args()
    targets = set(args.targets)
    if 'all' in targets:
        targets = {'pm', 'gap_raw', 'gap_normalized', 'gap_game_lines_raw', 'research_finished'}
    cutoff = time.time() - args.days * 86400
    min_free = int(args.min_free_gb * (1 << 30))
    opened = open_paths()
    log(f'free {avail_bytes(ROOT)/(1<<30):.2f} GiB, cutoff {args.days}d, dry_run={args.dry_run}, open-files tracked={len(opened)}')
    require_free(ROOT, min_free)

    results = []

    if 'pm' in targets:
        root = ROOT / 'data' / 'raw' / 'pm'
        files = select_files(root, cutoff, opened)
        # Keep empty log files; they are tiny. In-place for cache + attempts.
        files = [p for p in files if p.suffix == '.json']
        log(f'pm: {len(files)} cold json files, {sum(p.stat().st_size for p in files)/(1<<30):.2f} GiB')
        n, raw, comp = compact_inplace(files, level=args.level, min_free=min_free, dry_run=args.dry_run)
        results.append(('pm (in-place zstd)', n, raw, comp))

    if 'gap_game_lines_raw' in targets:
        if args.dry_run:
            log('gap_game_lines_raw: skipping receipt copy in dry-run')
        else:
            copied = copy_game_lines_receipts()
            log(f'copied {copied} missing game_lines receipts into receipts/')
        root = ROOT / 'data' / 'raw' / 'gap_capture' / 'game_lines_raw'
        files = select_files(root, cutoff, opened)
        log(f'gap_game_lines_raw: {len(files)} cold files, {sum(p.stat().st_size for p in files)/(1<<30):.2f} GiB')
        stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
        archive = ARCHIVES / f'gap_capture-game_lines_raw-{stamp}.tar.zst'
        n, raw, comp = pack_tar_zst(files, archive, level=args.level, min_free=min_free, base=root, dry_run=args.dry_run) if files else (0, 0, 0)
        results.append(('gap_game_lines_raw (tar.zst)', n, raw, comp))

    if 'gap_raw' in targets:
        root = ROOT / 'data' / 'raw' / 'gap_capture' / 'raw'
        files = select_files(root, cutoff, opened)
        log(f'gap_raw: {len(files)} cold files, {sum(p.stat().st_size for p in files)/(1<<30):.2f} GiB')
        stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
        archive = ARCHIVES / f'gap_capture-raw-{stamp}.tar.zst'
        n, raw, comp = pack_tar_zst(files, archive, level=args.level, min_free=min_free, base=root, dry_run=args.dry_run) if files else (0, 0, 0)
        results.append(('gap_raw (tar.zst)', n, raw, comp))

    if 'gap_normalized' in targets:
        root = ROOT / 'data' / 'raw' / 'gap_capture' / 'normalized'
        files = select_files(root, cutoff, opened)
        log(f'gap_normalized: {len(files)} cold files, {sum(p.stat().st_size for p in files)/(1<<30):.2f} GiB')
        # Batch if needed so a worst-case archive cannot breach the floor.
        stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
        # Split into ~4 GiB uncompressed batches.
        batches: list[list[Path]] = []
        cur: list[Path] = []
        cur_sz = 0
        limit = 4 * (1 << 30)
        for path in files:
            sz = path.stat().st_size
            if cur and cur_sz + sz > limit:
                batches.append(cur)
                cur, cur_sz = [], 0
            cur.append(path)
            cur_sz += sz
        if cur:
            batches.append(cur)
        total_n = total_raw = total_comp = 0
        for i, batch in enumerate(batches, 1):
            archive = ARCHIVES / f'gap_capture-normalized-{stamp}-p{i:02d}.tar.zst'
            log(f'  normalized batch {i}/{len(batches)}')
            n, raw, comp = pack_tar_zst(batch, archive, level=args.level, min_free=min_free, base=root, dry_run=args.dry_run)
            total_n += n
            total_raw += raw
            total_comp += comp
        results.append(('gap_normalized (tar.zst)', total_n, total_raw, total_comp))

    if 'research_finished' in targets:
        groups = select_research_untracked(cutoff, opened, args.days)
        total_n = total_raw = total_comp = 0
        stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
        for child, files in groups:
            rel = child.relative_to(ROOT / 'research')
            size = sum(p.stat().st_size for p in files)
            if size < 8 * (1 << 20):
                continue  # skip tiny rounds; not worth an archive
            log(f'research {rel}: {len(files)} untracked files, {size/(1<<30):.2f} GiB')
            safe = str(rel).replace('/', '_')
            archive = ARCHIVES / f'research-{safe}-{stamp}.tar.zst'
            n, raw, comp = pack_tar_zst(files, archive, level=args.level, min_free=min_free, base=child, dry_run=args.dry_run)
            total_n += n
            total_raw += raw
            total_comp += comp
        results.append(('research_finished untracked (tar.zst)', total_n, total_raw, total_comp))

    log('summary:')
    saved = 0
    for name, n, raw, comp in results:
        gain = raw - comp
        saved += gain
        log(f'  {name}: files={n} raw={raw/(1<<30):.2f} GiB compressed={comp/(1<<30):.2f} GiB saved={gain/(1<<30):.2f} GiB')
    log(f'total saved {saved/(1<<30):.2f} GiB; free now {avail_bytes(ROOT)/(1<<30):.2f} GiB')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
