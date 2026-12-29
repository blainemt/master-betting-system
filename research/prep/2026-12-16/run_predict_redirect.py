#!/usr/bin/env python3
"""Run models/v2/<lg>/predict_daily.py --date D with every file write redirected into
research/prep/2026-12-16/model_runs/<lg>/ (mirror of the original absolute path). Reads of a path that
was redirected earlier in the run see the redirected copy. Nothing outside model_runs is written.
Usage: run_predict_redirect.py <nba|nhl> <YYYY-MM-DD>"""
import sys, os, io, runpy, builtins, pathlib, json
lg, day = sys.argv[1], sys.argv[2]
ROOT = pathlib.Path('/workspace/master-betting')
MR = ROOT / 'research/prep/2026-12-16/model_runs' / lg
MR.mkdir(parents=True, exist_ok=True)
sys.dont_write_bytecode = True
_redirected = {}
LOG = []
def norm(p):
    try: return os.path.abspath(os.fspath(p))
    except TypeError: return None
def redir(p):
    s = norm(p)
    if s is None or s.startswith(str(MR)) or s.startswith('/dev/') or s.startswith('/proc/') or s.startswith('/tmp/'):
        return p
    d = MR / 'mirror' / s.lstrip('/')
    d.parent.mkdir(parents=True, exist_ok=True)
    _redirected[s] = str(d); LOG.append(('write', s, str(d)))
    return type(p)(d) if isinstance(p, pathlib.Path) else str(d)
def rd(p):
    s = norm(p)
    if s in _redirected:
        return type(p)(_redirected[s]) if isinstance(p, pathlib.Path) else _redirected[s]
    return p
def is_write(mode):
    return any(c in mode for c in 'wax+')
_open = builtins.open
def wopen(file, mode='r', *a, **k):
    if isinstance(file, int): return _open(file, mode, *a, **k)
    if is_write(mode):
        if 'r' in mode or 'a' in mode or '+' in mode:
            src = rd(file); dst = redir(file)
            if not os.path.exists(dst) and os.path.exists(src) and 'x' not in mode:
                import shutil; shutil.copyfile(src, dst)
            return _open(dst, mode, *a, **k)
        return _open(redir(file), mode, *a, **k)
    return _open(rd(file), mode, *a, **k)
builtins.open = wopen; io.open = wopen
_wt, _wb, _po = pathlib.Path.write_text, pathlib.Path.write_bytes, pathlib.Path.open
def wt(self, *a, **k): return _wt(pathlib.Path(redir(self)), *a, **k)
def wb(self, *a, **k): return _wb(pathlib.Path(redir(self)), *a, **k)
def po(self, mode='r', *a, **k):
    if is_write(mode):
        dst = pathlib.Path(redir(self)); src = pathlib.Path(rd(self))
        if not dst.exists() and src.exists() and ('+' in mode or 'a' in mode) and 'x' not in mode:
            import shutil; shutil.copyfile(src, dst)
        return _po(dst, mode, *a, **k)
    return _po(pathlib.Path(rd(self)), mode, *a, **k)
pathlib.Path.write_text, pathlib.Path.write_bytes, pathlib.Path.open = wt, wb, po
_rep, _ren = pathlib.Path.replace, pathlib.Path.rename
def prep_rep(self, target):
    s = norm(self); t = norm(target)
    src = _redirected.get(s, s)
    dst = _redirected.get(t) or str(redir(target))
    LOG.append(('replace', s, t)); return _rep(pathlib.Path(src), dst)
pathlib.Path.replace = prep_rep; pathlib.Path.rename = prep_rep
_mkdir = pathlib.Path.mkdir
def mk(self, *a, **k):
    s = norm(self)
    if s.startswith(str(MR)) or os.path.isdir(s): return _mkdir(self, *a, **k)
    return _mkdir(MR / 'mirror' / s.lstrip('/'), *a, **k)
pathlib.Path.mkdir = mk
_osrep, _osren = os.replace, os.rename
def orep(src, dst, *a, **k):
    s, t = norm(src), norm(dst)
    return _osrep(_redirected.get(s, s), _redirected.get(t) or str(redir(dst)), *a, **k)
os.replace = orep; os.rename = orep
_utime = os.utime
def utime(path, *a, **k):
    s = norm(path)
    return _utime(_redirected.get(s, path) if s else path, *a, **k)
os.utime = utime
_stat = os.stat
def ostat(path, *a, **k):
    if not isinstance(path, int):
        s = norm(path)
        if s in _redirected: path = _redirected[s]
    return _stat(path, *a, **k)
os.stat = ostat
_exists = os.path.exists
os.chdir(ROOT)
sys.path.insert(0, str(ROOT/'models'/'v2'/lg)); sys.path.insert(0, str(ROOT))
sys.argv = ['predict_daily.py', '--date', day]
rc = 0
try:
    runpy.run_path(str(ROOT/'models'/'v2'/lg/'predict_daily.py'), run_name='__main__')
except SystemExit as e:
    rc = e.code or 0
finally:
    (MR / 'write_log.json').write_text(json.dumps(LOG, indent=0))
    print('REDIRECTED WRITES', len(LOG), '->', MR)
sys.exit(rc if isinstance(rc, int) else 1)
