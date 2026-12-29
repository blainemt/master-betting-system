"""BUG-018: Forward Tracker grader treats Kalshi result 'scalar' as a final void (Results & Grading rule).

Checks: (1) scalar becomes a stored void row, (2) a void is not re-fetched, (3) a void is not in the
hit-rate / calibration denominators and is counted separately in the reports. Offline: Kalshi is stubbed.
"""
import importlib.util, json, sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FT = ROOT / 'research' / 'forward_tracker'


def load_grader():
    sys.path.insert(0, str(FT)); sys.path.insert(0, str(ROOT))
    spec = importlib.util.spec_from_file_location('ft_grader_under_test', FT / 'grader.py')
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    return mod


def leg(name, side, ask=0.8, model_p=0.85):
    ev = f'KXTESTGAME-26DEC08{name}'
    return dict(leg=f'{ev}-X:{side}', ticker=f'{ev}-X', event=ev, side=side, ask=ask, model_p=model_p, cal_p=model_p,
                sport='nba', game_id=f'g{name}', logged_at='2026-12-08T10:00:00-08:00', tip='2026-12-08T16:00:00-08:00',
                fee=0.01, floor='80', market='moneyline', src='test')


MARKETS = {  # event -> Kalshi market payload
    'A': [dict(ticker='KXTESTGAME-26DEC08A-X', status='finalized', result='yes')],
    'B': [dict(ticker='KXTESTGAME-26DEC08B-X', status='finalized', result='no')],
    'C': [dict(ticker='KXTESTGAME-26DEC08C-X', status='finalized', result='scalar')],
}


@pytest.fixture
def env(tmp_path, monkeypatch):
    g = load_grader()
    d = tmp_path / 'ft'; d.mkdir(); out = tmp_path / 'out'; out.mkdir()
    logs = [leg('A', 'yes'), leg('B', 'yes'), leg('C', 'no')]
    (d / 'log.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in logs))
    monkeypatch.setattr(g, 'RES', d / 'results.jsonl'); monkeypatch.setattr(g, 'SV', d / 'results_scalar_sv.jsonl')
    monkeypatch.setattr(g.C, 'J', lambda url, tries=3: {'market': {}})  # BUG-019 sv backfill: offline
    calls = []

    def fake_kalshi(series=None, event=None, status='open'):
        calls.append(event)
        return MARKETS.get(event.replace('KXTESTGAME-26DEC08', ''), [])
    monkeypatch.setattr(g.C, 'kalshi_markets', fake_kalshi)

    def run(*extra):
        monkeypatch.setattr(sys, 'argv', ['grader.py', '--logs', str(d / 'log.jsonl'), '--out-dir', str(out), '--tag', 't', *extra])
        g.main()
        return json.loads((out / 'report_t.json').read_text())
    return dict(g=g, d=d, out=out, calls=calls, run=run)


def rows(p):
    return [json.loads(l) for l in p.read_text().splitlines() if l.strip()] if p.exists() else []


def test_scalar_becomes_void(env):
    s = env['run']()
    res = {r['ticker']: r for r in rows(env['d'] / 'results.jsonl')}
    c = res['KXTESTGAME-26DEC08C-X']
    assert c['result'] == 'scalar' and c['status'] == 'void' and c['kalshi_status'] == 'finalized'
    assert res['KXTESTGAME-26DEC08A-X']['status'] == 'finalized'  # yes/no rows unchanged
    assert s['void'] == 1 and s['void_by_sport'] == {'nba': 1}
    assert s['pending'] == 0


def test_void_is_not_refetched(env):
    env['run']()
    n_before = len(rows(env['d'] / 'results.jsonl'))
    env['calls'].clear()
    s = env['run']()
    assert 'KXTESTGAME-26DEC08C' not in env['calls']
    assert env['calls'] == []  # everything final: nothing due at all
    assert len(rows(env['d'] / 'results.jsonl')) == n_before  # append-only, no duplicate void row
    assert s['void'] == 1 and s['results_fetched_now'] == 0


def test_void_not_in_denominators(env):
    s = env['run']()
    allseg = next(x for x in s['segments'] if x['segment'] == 'all')
    # A yes/yes = hit, B no/yes = miss, C scalar = void -> denominator 2, hit 0.5 (would be 1/3 if void counted as a miss)
    assert s['graded'] == 2 and allseg['n'] == 2
    assert allseg['hit'] == pytest.approx(0.5)
    md = (env['out'] / 'report_t.md').read_text()
    assert 'void 1 (nba 1)' in md


def test_is_void_helper(env):
    g = env['g']
    assert g.is_void({'result': 'scalar', 'status': 'void'})
    assert g.is_void({'result': 'scalar', 'status': 'finalized'})
    assert not g.is_void({'result': 'yes', 'status': 'finalized'})
    assert not g.is_void(None)
