"""CoS-099: overnight Dabble capture and mixed-schema exp179 stakes.
All network calls and writes are isolated."""
import ast
import importlib.util
import io
import json
import math
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from feeds import dabble_board

ROOT = Path(__file__).resolve().parents[1]
PT = ZoneInfo('America/Los_Angeles')
EXP = ROOT / 'research/strategy_lab/exp179_v122b_ledger_addendum1.py'


def load(name, rel):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def fixture():
    return {'data': [{
        'id': 'f1', 'name': 'A @ B', 'advertisedStart': '2026-12-27T03:00:00Z',
        'status': 'open',
        'markets': [{'id': 'm1', 'resultingType': 'first-quarter-points'}],
        'prices': [{'selectionId': 's1', 'marketId': 'm1', 'price': 1.9}],
        'selections': [{'id': 's1', 'name': 'Player 5.5 over'}],
    }]}


@pytest.fixture
def dab(tmp_path, monkeypatch):
    m = load('dab_cos099', 'scripts/dabble_1q_capture.py')
    monkeypatch.setattr(m, 'OUT', tmp_path)
    monkeypatch.setattr(m.time, 'sleep', lambda _: None)
    clock = {'now': datetime(2026, 12, 25, 23, 59, 50, tzinfo=PT)}

    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            t = clock['now']
            return t.astimezone(tz) if tz else t.replace(tzinfo=None)

    monkeypatch.setattr(m, 'datetime', Clock)
    state = {'empty': False, 'cross': False, 'timeout': False, 'calls': []}

    class Resp(io.BytesIO):
        def __enter__(self): return self
        def __exit__(self, *args): return False

    def urlopen(req, timeout=None):
        state['calls'].append((req.full_url, timeout))
        if state['timeout']:
            raise TimeoutError('simulated timeout')
        if req.full_url.endswith('/competitions/active'):
            payload = {'data': {'activeCompetitions': [{'id': 'nba', 'code': 'NBA'}]}}
        else:
            if state['cross']:
                clock['now'] += timedelta(seconds=20)
            payload = {'data': []} if state['empty'] else fixture()
        return Resp(json.dumps(payload).encode())

    monkeypatch.setattr(urllib.request, 'urlopen', urlopen)
    return m, clock, state


@pytest.mark.parametrize('when', [
    '2026-12-25T19:44:00-08:00',
    '2026-12-26T00:00:01-08:00',
    '2026-12-26T09:00:00-08:00',
    '2026-12-26T12:00:00-08:00',
])
def test_capture_runs_inside_and_outside_old_window(dab, tmp_path, capsys, when):
    m, clock, state = dab
    clock['now'] = datetime.fromisoformat(when)
    assert m.loop_step(m.LoopState(), now_epoch=clock['now'].timestamp()) == m.BASE_SLEEP
    path = tmp_path / 'lines' / (when[:10] + '.jsonl')
    rows = [json.loads(x) for x in path.read_text().splitlines()]
    assert len(rows) == 1 and rows[0]['player'] == 'Player'
    assert [t for _, t in state['calls']] == [30, 30]
    status = json.loads((tmp_path / 'capture_status.json').read_text())
    assert status['rows'] == 1
    logs = [json.loads(x) for x in capsys.readouterr().out.splitlines()]
    if clock['now'].hour < 10 or clock['now'].hour >= 19:
        assert status['event'] == 'capture_heartbeat'
        assert any(x.get('event') == 'capture_heartbeat' and x['off_hours'] for x in logs)


def test_fetch_crossing_pacific_midnight_uses_row_date(dab, tmp_path):
    m, clock, state = dab
    state['cross'] = True
    assert m.capture() == 1
    assert not (tmp_path / 'lines/2026-12-25.jsonl').exists()
    rows = [json.loads(x) for x in (tmp_path / 'lines/2026-12-26.jsonl').read_text().splitlines()]
    assert datetime.fromisoformat(rows[0]['captured_at']).astimezone(PT).date().isoformat() == '2026-12-26'


def test_successive_cycles_roll_over_without_losing_previous_day(dab, tmp_path):
    m, clock, state = dab
    st = m.LoopState()
    m.loop_step(st, now_epoch=clock['now'].timestamp())
    clock['now'] += timedelta(seconds=20)
    m.loop_step(st, now_epoch=clock['now'].timestamp())
    for day in ('2026-12-25', '2026-12-26'):
        assert len((tmp_path / 'lines' / (day + '.jsonl')).read_text().splitlines()) == 1
    before = datetime(2026, 12, 25, 23, 59, 50, tzinfo=PT)
    assert m.sleep_until_next_cycle(1200, before) == 11
    assert m.sleep_until_next_cycle(1200, datetime(2026, 12, 26, 12, tzinfo=PT)) == 1200


def test_empty_cycle_and_explicit_off_hours_are_visible(dab, tmp_path, capsys):
    m, clock, state = dab
    state['empty'] = True
    m.loop_step(m.LoopState(), now_epoch=clock['now'].timestamp())
    logs = [json.loads(x) for x in capsys.readouterr().out.splitlines()]
    assert any(x.get('event') == 'capture_empty' and x['rows'] == 0 for x in logs)
    assert json.loads((tmp_path / 'capture_status.json').read_text())['rows'] == 0
    m.loop_step(m.LoopState(), capture_fn=lambda: pytest.fail('unexpected fetch'), in_window=False)
    assert json.loads((tmp_path / 'capture_status.json').read_text())['event'] == 'off_hours'


def test_overnight_timeout_backs_off_and_pause_is_respected(dab, tmp_path):
    m, clock, state = dab
    state['timeout'] = True
    st = m.LoopState()
    t = clock['now'].timestamp()
    m.loop_step(st, now_epoch=t)
    status = json.loads((tmp_path / 'capture_status.json').read_text())
    assert status['event'] == 'capture_failed' and status['kind'] == 'TimeoutError'
    assert st.next_attempt == t + m.BACKOFF_BASE
    calls = len(state['calls'])
    m.loop_step(st, now_epoch=t + 10)
    (tmp_path / 'capture.pause').write_text('')
    m.loop_step(st, now_epoch=t + 5000)
    assert len(state['calls']) == calls
    assert json.loads((tmp_path / 'capture_status.json').read_text())['event'] == 'paused'


def test_board_never_sends_unbounded_timeout(dab):
    _, _, state = dab
    dabble_board._get(dabble_board.API + '/competitions/active', timeout=None)
    assert state['calls'][-1][1] == 30
    for bad in (0, -1, float('inf'), float('nan')):
        with pytest.raises(ValueError):
            dabble_board._get(dabble_board.API + '/competitions/active', timeout=bad)


def helper():
    tree = ast.parse(EXP.read_text())
    fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'stake_allin_of')
    ns = {'math': math}
    exec(compile(ast.Module(body=[fn], type_ignores=[]), str(EXP), 'exec'), ns)
    return ns['stake_allin_of']


@pytest.mark.parametrize('row,expected', [
    ({'stake_allin': 1.25, 'all_in': 2}, 1.25),
    ({'stake_allin': 0, 'stake': 2}, 0),
    ({'actual_allin_cost': 2.4645, 'cost': 2.303893, 'fee': .160607}, 2.4645),
    ({'all_in': .856, 'stake': .8, 'gross_cost': .8, 'fee': .056}, .856),
    ({'allin': 1.5}, 1.5),
    ({'stake_dollars': '1.10'}, 1.10),
    ({'cost_dollars': .9573}, .9573),
    ({'stake': 1.0}, 1.0),
    ({'stake': .8, 'gross_cost': .8, 'fee': .056}, .856),
    ({'cost': .9, 'fee': .1}, 1.0),
    ({'stake_allin': None, 'stake': 1.2}, 1.2),
    ({'stake_allin': float('nan'), 'cost_dollars': 1.3}, 1.3),
    ({'requested_stake': 5, 'stake_target': 5}, None),
    ({'stake_allin': -1}, None),
    ({}, None),
])
def test_exp179_stake_fallback(row, expected):
    original = dict(row)
    got = helper()(row)
    if expected is None:
        assert got is None
    else:
        assert got == pytest.approx(expected)
    assert row.keys() == original.keys()


def test_exp179_pipeline_handles_mixed_and_incomplete_rows(tmp_path):
    """Execute the actual transformed data prefix against a synthetic ledger."""
    tree = ast.parse(EXP.read_text())
    stop = next(i for i, n in enumerate(tree.body)
                if isinstance(n, ast.Assign) and any(isinstance(t, ast.Tuple) and any(isinstance(e, ast.Name) and e.id == 'TM' for e in t.elts) for t in n.targets))
    prefix = ast.Module(body=tree.body[:stop], type_ignores=[])

    def ticket(name, **kw):
        row = dict(ticker=name, tag=name, ts_pt='2026-12-26T10:00:00-08:00', cal_joint=.8,
                   legs=[dict(ticker='KXNBATEAMTOTAL-26DEC26DALSAC-SAC94', side='yes', side_ask=.85, cal_use=.8)])
        row.update(kw)
        return row

    rows = [
        ticket('old', stake_allin=1.0),
        ticket('new', all_in=.856, stake=.8, fee=.056),
        ticket('unknown', requested_stake=5),
        ticket('noask', stake=1, legs=[dict(ticker='KXNBATEAMTOTAL-26DEC26DALSAC-DAL100', side='yes', cal_use=.8)]),
        ticket('nocal', stake=1, legs=[dict(ticker='KXNBATEAMTOTAL-26DEC26DALSAC-DAL110', side='yes', side_ask=.85, cal_p=.8)]),
    ]
    ledger = tmp_path / 'receipts.jsonl'
    content = ''.join(json.dumps(r) + chr(10) for r in rows)
    ledger.write_text(content)
    ns = {'__name__': 'test_exp179'}
    # Redirect only the synthetic input before executing the transformed prefix.
    exec_index = next(i for i, n in enumerate(prefix.body)
                      if isinstance(n, ast.Expr) and isinstance(n.value, ast.Call)
                      and isinstance(n.value.func, ast.Name) and n.value.func.id == 'exec')
    redirect = ast.parse('assert pre.count(TEST_OLD) == 1; pre = pre.replace(TEST_OLD, TEST_NEW)').body
    ns['TEST_OLD'] = "f'{R}/data/real_kalshi_combos.jsonl'"
    ns['TEST_NEW'] = repr(str(ledger))
    prefix.body[exec_index:exec_index] = redirect
    ast.fix_missing_locations(prefix)
    exec(compile(prefix, str(EXP), 'exec'), ns)
    result = ns['ns']
    assert {x['key']: x['s'] for x in result['TM']} == pytest.approx({'old': 1.0, 'new': .856})
    assert [x['key'] for x in result['SKIPPED_MISSING_STAKE']] == ['unknown']
    assert [x['key'] for x in result['SKIPPED_MISSING_ASK']] == ['noask']
    assert [x['key'] for x in result['SKIPPED_MISSING_CAL_USE']] == ['nocal']
    parsed = result['parse']('KXNBATEAMTOTAL-26DEC26DALSAC-SAC94')
    assert parsed['subj'] == 'SAC' and parsed['line'] == 94
    assert result['parse']('KXNBATOTAL-26DEC26DALSAC-220')['line'] == 220
    assert ledger.read_text() == content
