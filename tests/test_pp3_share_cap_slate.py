"""BUG-016: pp3 share() (MAXSHARE=3 leg cap) must count same-slate receipts placed before 16:30 on non-Dec-8 slates."""
import ast, json, os, collections, glob
SRC = '/workspace/master-betting/research/live_snipe/dec08_hp/pp3.py'

def _share(tmp, slate, env_cap=None, src=SRC):
    fn = next(n for n in ast.parse(open(src).read()).body if isinstance(n, ast.FunctionDef) and n.name == 'share')
    env = dict(os.environ); env.pop('CAP_SINCE', None)
    if env_cap: env['CAP_SINCE'] = env_cap
    class _OS:  # only os.environ is used
        environ = env
    ns = {'collections': collections, 'glob': glob, 'json': json, 'os': _OS, 'SLATE': slate, 'CAP_SINCE': env_cap or '16:30'}
    exec(compile(ast.Module([fn], []), 'pp3', 'exec'), ns)
    cwd = os.getcwd(); os.chdir(tmp)
    try: return ns['share']()
    finally: os.chdir(cwd)

def _write(tmp, name, ts, legs, slate=None):
    d = dict(ts_pt=ts, legs=[dict(ticker=t) for t in legs])
    if slate: d['slate_date'] = slate
    json.dump(d, open(os.path.join(tmp, 'placed_%s.json' % name), 'w'))

def test_daytime_wave_counts(tmp_path):
    _write(tmp_path, 'A1', '2026-12-09T10:05:00-08:00', ['X-26DEC09-1', 'Y'], '2026-12-09')
    _write(tmp_path, 'A2', '2026-12-09T10:20:00-08:00', ['X-26DEC09-1'])
    _write(tmp_path, 'OLD', '2026-12-08T18:10:00-08:00', ['Z-26DEC08'], '2026-12-08')
    c = _share(str(tmp_path), '2026-12-09')
    assert c['X-26DEC09-1'] == 2 and c['Y'] == 1 and c['Z-26DEC08'] == 0

def test_dec8_rule_unchanged(tmp_path):
    _write(tmp_path, 'E', '2026-12-08T15:00:00-08:00', ['EARLY'])
    _write(tmp_path, 'L', '2026-12-08T18:00:00-08:00', ['LATE'])
    c = _share(str(tmp_path), '2026-12-08')
    assert c['EARLY'] == 0 and c['LATE'] == 1

def test_explicit_env_cap_honoured(tmp_path):
    _write(tmp_path, 'A', '2026-12-09T10:05:00-08:00', ['AM'])
    _write(tmp_path, 'B', '2026-12-09T17:05:00-08:00', ['PM'])
    c = _share(str(tmp_path), '2026-12-09', env_cap='16:30')
    assert c['AM'] == 0 and c['PM'] == 1
