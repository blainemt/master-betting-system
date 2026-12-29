"""BUG-019 (Blindspots pass 98): Kalshi 'scalar' is a DNP fair-price settle, not a refund.

The grader must keep settlement_value_dollars on scalar rows, backfill it for rows cached before the fix
(sidecar, results.jsonl untouched), still exclude scalar legs from hit-rate denominators, and report
their P&L at (side value - ask - fee). Offline: Kalshi is stubbed.
"""
import json, sys

import pytest

from test_forward_tracker_grader_void import load_grader, leg, rows

EV = 'KXTESTGAME-26DEC08'


@pytest.fixture
def env(tmp_path, monkeypatch):
    g = load_grader()
    d = tmp_path / 'ft'; d.mkdir(); out = tmp_path / 'out'; out.mkdir()
    logs = [leg('A', 'yes', ask=0.8), leg('C', 'no', ask=0.5), leg('D', 'yes', ask=0.5)]
    (d / 'log.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in logs))
    monkeypatch.setattr(g, 'RES', d / 'results.jsonl'); monkeypatch.setattr(g, 'SV', d / 'results_scalar_sv.jsonl')
    mk = {'A': [dict(ticker=f'{EV}A-X', status='finalized', result='yes')],
          'C': [dict(ticker=f'{EV}C-X', status='finalized', result='scalar', settlement_value_dollars='0.9200', expiration_value='Confirmed DNP')],
          'D': [dict(ticker=f'{EV}D-X', status='finalized', result='scalar', settlement_value_dollars='0.3000')]}
    monkeypatch.setattr(g.C, 'kalshi_markets', lambda series=None, event=None, status='open': mk.get(event.replace(EV, ''), []))
    gets = []

    def fake_get(url, tries=3):
        t = url.rsplit('/', 1)[1]; gets.append(t)
        m = mk.get(t.replace(EV, '').replace('-X', ''), [{}])[0]
        return {'market': m}
    monkeypatch.setattr(g.C, 'J', fake_get)

    def run(*extra):
        monkeypatch.setattr(sys, 'argv', ['grader.py', '--logs', str(d / 'log.jsonl'), '--out-dir', str(out), '--tag', 't', *extra])
        g.main()
        return json.loads((out / 'report_t.json').read_text())
    return dict(g=g, d=d, run=run, gets=gets)


def test_new_scalar_rows_keep_settlement_value_and_pnl(env):
    s = env['run']()
    res = {r['ticker']: r for r in rows(env['d'] / 'results.jsonl')}
    assert res[f'{EV}C-X']['settlement_value'] == pytest.approx(0.92)
    assert res[f'{EV}C-X']['settle_kind'] == 'scalar_fair_price'
    assert s['graded'] == 1 and s['void'] == 2 and s['void_with_sv'] == 2
    # C: NO at 0.50, value 1-0.92=0.08 -> 0.08-0.5-0.01 ; D: YES at 0.50, value 0.30 -> 0.30-0.5-0.01
    assert s['void_pnl_total'] == pytest.approx((0.08 - 0.51) + (0.30 - 0.51), abs=1e-4)
    assert s['pnl_total_incl_void'] == pytest.approx(s['pnl_total_graded'] + s['void_pnl_total'], abs=1e-4)
    seg_all = [x for x in s['segments'] if x['segment'] == 'all'][0]
    assert seg_all['n'] == 1  # hit-rate denominator still excludes scalar legs
    assert env['gets'] == []  # nothing needed backfilling


def test_pre_fix_scalar_rows_backfilled_via_sidecar(env):
    old = [dict(ticker=f'{EV}A-X', result='yes', status='finalized', fetched_at='2026-12-09T07:00:00-08:00'),
           dict(ticker=f'{EV}C-X', result='scalar', status='void', kalshi_status='finalized', fetched_at='2026-12-09T07:00:00-08:00'),
           dict(ticker=f'{EV}D-X', result='scalar', status='void', kalshi_status='finalized', fetched_at='2026-12-09T07:00:00-08:00')]
    body = ''.join(json.dumps(r) + '\n' for r in old)
    (env['d'] / 'results.jsonl').write_text(body)
    s = env['run']()
    assert (env['d'] / 'results.jsonl').read_text() == body  # results.jsonl untouched
    assert sorted(env['gets']) == [f'{EV}C-X', f'{EV}D-X']
    assert s['void_with_sv'] == 2 and s['void_missing_sv'] == 0 and s['sv_fetched_now'] == 2
    env['gets'].clear(); s2 = env['run']()
    assert env['gets'] == [] and s2['sv_fetched_now'] == 0 and s2['void_pnl_total'] == s['void_pnl_total']
    assert len(rows(env['d'] / 'results_scalar_sv.jsonl')) == 2


def test_no_fetch_reports_missing_sv(env):
    (env['d'] / 'results.jsonl').write_text(json.dumps(dict(ticker=f'{EV}C-X', result='scalar', status='void')) + '\n')
    s = env['run']('--no-fetch')
    assert env['gets'] == [] and s['void_missing_sv'] >= 1
