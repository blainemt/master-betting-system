"""BUG-046 repair: back up a jsonl file, isolate unreadable lines (keeping a valid spliced suffix),
keep every valid row, and replace the file in place (same inode, so open appenders keep working).
Aborts if the file changed between read and write."""
import json, os, shutil, sys, time

def ok(b):
    try:
        json.loads(b); return True
    except Exception:
        return False

def repair(path, backup_dir, dry=False):
    st = os.stat(path)
    data = open(path, 'rb').read()
    if len(data) != st.st_size:
        raise RuntimeError('size changed while reading')
    lines = data.split(b'\n')
    trailing_nl = data.endswith(b'\n')
    out, isolated, kept_suffix = [], [], 0
    for i, l in enumerate(lines, 1):
        if not l.strip() or ok(l):
            out.append(l); continue
        suffix = None
        for k in range(1, len(l)):
            if l[k:k+1] == b'{' and ok(l[k:]):
                suffix = l[k:]; break
        isolated.append((i, l[:len(l) - len(suffix)] if suffix else l))
        if suffix:
            out.append(suffix); kept_suffix += 1
    if not isolated:
        return dict(path=path, changed=False)
    body = b'\n'.join(out)
    if body and not body.endswith(b'\n'):
        body += b'\n'
    valid_before = sum(1 for l in lines if l.strip() and ok(l))
    valid_after = sum(1 for l in body.split(b'\n') if l.strip() and ok(l))
    assert valid_after == valid_before + kept_suffix, (valid_before, valid_after, kept_suffix)
    res = dict(path=path, isolated_lines=[i for i, _ in isolated], kept_spliced_suffixes=kept_suffix,
               valid_rows_before=valid_before, valid_rows_after=valid_after)
    if dry:
        return res
    os.makedirs(backup_dir, exist_ok=True)
    base = path.replace('/', '__')
    bak = os.path.join(backup_dir, base + '.bak')
    if not os.path.exists(bak):
        shutil.copy2(path, bak)
        assert open(bak, 'rb').read() == data
    with open(os.path.join(backup_dir, base + '.isolated_lines.txt'), 'ab') as f:
        for i, frag in isolated:
            f.write(f'line {i}: '.encode() + frag + b'\n')
    # re-check unchanged, then rewrite same inode
    if open(path, 'rb').read() != data:
        raise RuntimeError('file changed after backup; not rewritten: ' + path)
    with open(path, 'r+b') as f:
        f.seek(0); f.write(body); f.truncate(); f.flush(); os.fsync(f.fileno())
    bad = [i for i, l in enumerate(open(path, 'rb').read().split(b'\n'), 1) if l.strip() and not ok(l)]
    res.update(backup=bak, bad_after=bad, ends_nl=open(path, 'rb').read().endswith(b'\n'))
    return res

if __name__ == '__main__':
    dry = '--dry' in sys.argv
    bdir = '/workspace/master-betting/research/bugs/repair_bug046/backups'
    for p in [a for a in sys.argv[1:] if a != '--dry']:
        print(json.dumps(repair(p, bdir, dry)))
