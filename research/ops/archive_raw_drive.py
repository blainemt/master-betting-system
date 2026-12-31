"""Batch-archive cold data/raw files for upload to Google Drive (Nov 15 2026).

build  BATCH  -> writes /workspace/tmp/rawarch/<name>-pNN.tar[.gz] + .files.json (members, sizes, sha256)
delete NAME   -> removes the local originals listed in NAME.files.json (only after Drive md5 verified)
Selection: files with mtime AND ctime older than 3 days, not open by any process, no locks/sqlite/wal.
Restore: download archive, then from repo root: tar -xf <archive>  (paths are data/raw/...)
"""
import hashlib, json, os, sys, tarfile, time
from pathlib import Path
import importlib.util as _keep_importlib
_keep_spec = _keep_importlib.spec_from_file_location('backup_keep_local', '/workspace/master-betting/research/ops/keep_local.py')
_keep_module = _keep_importlib.module_from_spec(_keep_spec)
_keep_spec.loader.exec_module(_keep_module)
keep_local_reason = _keep_module.keep_local_reason

ROOT = Path('/workspace/master-betting'); RAW = ROOT/'data/raw'; OUT = Path('/workspace/tmp/rawarch')
CUT = time.time() - 3*86400; CHUNK = 1_800_000_000; MIN_FREE = 8_000_000_000
BATCHES = {
  'ops_archives': (['.ops_archives'], ''),
  'pm': (['pm'], ''),
  'game_lines_capture': (['game_lines_capture'], 'gz'),
  'matchup': (['matchup_E','matchup_N','matchup_O2','matchup_P','matchup_P2','matchup_q'], 'gz'),
  'weekend_football_oct': ([f'weekend_football/{d}' for d in ['20261030T23','20261031T00','20261031T0040','20261031T0140','20261031T0150','20261031T0200','20261031T1700']], 'gz'),
}
BAD = ('.lock', '.sqlite3', '.sqlite3-shm', '.sqlite3-wal', '.db', '-wal', '-shm', '.partial', '.tmp')
def open_paths():
    s = set()
    for p in Path('/proc').iterdir():
        if not p.name.isdigit(): continue
        try:
            for fd in (p/'fd').iterdir():
                try: s.add(os.readlink(fd))
                except OSError: pass
        except OSError: pass
    return s
def sha(p, algo):
    h = hashlib.new(algo)
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1<<20), b''): h.update(b)
    return h.hexdigest()
def free(): st = os.statvfs(OUT); return st.f_bavail*st.f_frsize
def build(batch):
    dirs, comp = BATCHES[batch]; opened = open_paths(); files = []; skipped = []
    for d in dirs:
        for dp, dn, fn in os.walk(RAW/d):
            for n in sorted(fn):
                p = Path(dp)/n; st = p.lstat()
                if p.is_symlink() or n.endswith(BAD) or str(p) in opened or st.st_mtime > CUT or st.st_ctime > CUT:
                    skipped.append(str(p.relative_to(ROOT))); continue
                files.append((p, st.st_size))
    chunks, cur, sz = [], [], 0
    for p, s in sorted(files):
        if cur and sz + s > CHUNK: chunks.append(cur); cur, sz = [], 0
        cur.append((p, s)); sz += s
    if cur: chunks.append(cur)
    print(json.dumps({'batch': batch, 'files': len(files), 'bytes': sum(s for _, s in files), 'chunks': len(chunks), 'skipped_recent_or_open': len(skipped)}))
    json.dump(skipped, open(OUT/f'{batch}.skipped.json', 'w'))
    return chunks, comp
def write_chunk(batch, i, chunk, comp):
    i += len(list(OUT.glob(f'data_raw_{batch}-p*.files.json'))) + len(list((ROOT/'data').glob(f'raw_archive_parts/data_raw_{batch}-p*.files.json')))
    name = f'data_raw_{batch}-p{i:02d}.tar' + ('.gz' if comp else '')
    assert not (OUT/(name+'.files.json')).exists()
    need = sum(s for _, s in chunk)
    if free() - need < MIN_FREE: sys.exit(f'refusing: free {free()/1e9:.1f}GB too low for {need/1e9:.1f}GB chunk')
    arc = OUT/name; members = []
    with tarfile.open(arc, 'w:gz' if comp else 'w', compresslevel=6) if comp else tarfile.open(arc, 'w') as t:
        for p, s in chunk:
            if keep_local_reason(p): continue
            rel = str(p.relative_to(ROOT)); members.append({'path': rel, 'size': s, 'sha256': sha(p, 'sha256')})
            t.add(p, arcname=rel, recursive=False)
    meta = {'archive': name, 'batch': batch, 'bytes': arc.stat().st_size, 'orig_bytes': need, 'n_files': len(members),
            'sha256': sha(arc, 'sha256'), 'md5': sha(arc, 'md5'), 'members': members}
    # verify archive member list
    with tarfile.open(arc, 'r:*') as t: names = t.getnames()
    assert names == [m['path'] for m in members], 'member mismatch'
    json.dump(meta, open(OUT/(name+'.files.json'), 'w'))
    print(json.dumps({k: v for k, v in meta.items() if k != 'members'}))
def delete(name):
    meta = json.load(open(OUT/(name+'.files.json'))); assert meta.get('drive_md5_verified'), 'not verified in Drive'
    opened = open_paths(); freed = 0; kept = []
    for m in meta['members']:
        p = ROOT/m['path']
        if not p.exists(): continue
        if keep_local_reason(p):
            kept.append(m['path']); continue
        st = p.stat()
        if str(p) in opened or st.st_mtime > CUT or st.st_size != m['size'] or sha(p, 'sha256') != m['sha256']:
            kept.append(m['path']); continue
        p.unlink(); freed += st.st_size
    print(json.dumps({'archive': name, 'freed_bytes': freed, 'kept_changed': kept}))
if __name__ == '__main__':
    cmd, arg = sys.argv[1], sys.argv[2]
    if cmd == 'build':
        chunks, comp = build(arg)
        idx = [int(x) for x in sys.argv[3].split(',')] if len(sys.argv) > 3 else range(len(chunks))
        for i in idx: write_chunk(arg, i, chunks[i], comp)
    elif cmd == 'plan': build(arg)
    elif cmd == 'delete': delete(arg)
