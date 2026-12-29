import sqlite3
from datetime import datetime, timezone

import daily_top50 as d
import unders_list as u
import unders_tracking as tracking
import top_lists

NOW = datetime(2026, 10, 28, 18, tzinfo=timezone.utc)
DATE = '2026-10-28'


def db():
    c = sqlite3.connect(':memory:')
    c.row_factory = sqlite3.Row
    d.ensure(c)
    return c


def test_no_qualification_inspects_readiness_without_bypassing_gate(monkeypatch):
    monkeypatch.setattr(tracking, 'report', lambda c: {'qualifies': {}})
    monkeypatch.setattr(u, 'candidates', lambda *a: [dict(league='nba', market='PROP:player_assists', selection='under')])
    monkeypatch.setattr(top_lists, 'venue_eligibility', lambda *a: (_ for _ in ()).throw(AssertionError('gate bypassed')))
    data = u.build(db(), DATE, NOW)
    assert data['rows'] == []
    assert 'Zero qualifying markets' in data['empty_reason']
    assert data['readiness']['reason_counts']['qualification_blocked'] == 1
    assert '100 forward legs' in data['rules']['qualification_rule']
    assert '60%' in data['rules']['qualification_rule']


def test_empty_freeze_persists_and_is_idempotent(monkeypatch):
    monkeypatch.setattr(tracking, 'report', lambda c: {'qualifies': {'nba · assists': {'n': 100, 'lo': .61}}})
    monkeypatch.setattr(u, 'candidates', lambda *a: [])
    c = db()
    data = u.build(c, DATE, NOW)
    sid, version, created = u.freeze(c, data)
    assert sid and version == 1 and created
    assert u.freeze(c, data) == (sid, 1, False)
    assert d.snapshots(c, DATE, u.TAG)[0]['rows'] == []
    assert data['rules']['qualifies']
    assert 'Zero pregame candidates' in data['empty_reason']


def test_nonqualifying_and_overs_excluded_on_ranked_board(monkeypatch):
    monkeypatch.setattr(tracking, 'report', lambda c: {'qualifies': {'nba · assists': {}}})
    base = dict(league='nba', event_id='e', player='A', market='PROP:player_assists',
                selection='under', line=4.5, venue='Kalshi', venue_price=.85,
                model_prob=.94, shown_at=NOW.isoformat(), start_utc='2026-10-29T02:00:00+00:00')
    pool = [base, dict(base, player='B', market='PROP:player_points'),
            dict(base, player='C', selection='over'), dict(base, line=5.5),
            dict(base, player='D'), dict(base, player='E')]
    monkeypatch.setattr(u, 'candidates', lambda *a: pool)
    monkeypatch.setattr(top_lists, 'venue_eligibility', lambda *a: None)
    monkeypatch.setattr(u.blowout, 'annotate', lambda r: r)
    monkeypatch.setattr(u.rules, 'core_status', lambda *a: dict(pregame_starter=True, in_lineup=True, core=True))
    data = u.build(db(), DATE, NOW)
    assert len(data['rows']) == 4
    assert {r['market'] for r in data['rows']} == {'PROP:player_assists'}
    assert all(r['selection'] == 'under' for r in data['rows'])
    assert len({r['player'] for r in data['rows']}) == 3
    assert data['excluded']['not an under in a qualifying market'] == 2
    c = db()
    first = u.freeze(c, data)
    empty = dict(data, rows=[])
    assert u.freeze(c, empty)[1:] == (2, True)
    assert d.snapshots(c, DATE, u.TAG)[0]['rows'] == []
    assert first[1] == 1


def test_actual_qualification_boundary(monkeypatch):
    def evidence(n, wins):
        return [dict(league='nba', market='PROP:player_assists', venue='Dabble',
                     p=.89, y=int(i < wins), date=DATE) for i in range(n)]
    monkeypatch.setattr(tracking, 'rows', lambda c: evidence(99, 99))
    assert not tracking.report(None)['qualifies']
    monkeypatch.setattr(tracking, 'rows', lambda c: evidence(100, 60))
    assert not tracking.report(None)['qualifies']
    monkeypatch.setattr(tracking, 'rows', lambda c: evidence(100, 80))
    assert 'nba · assists' in tracking.report(None)['qualifies']


def test_ui_empty_qualified_freeze(monkeypatch):
    from contextlib import contextmanager
    from types import SimpleNamespace
    import ui_unders
    c = db()
    @contextmanager
    def connect():
        yield c
    stats = dict(n=100, hits=80, hit_rate=.8, model=.89, gap=-.09, lo=.71, hi=.87)
    monkeypatch.setattr(tracking, 'report', lambda c: dict(overall=stats, qualifies={'nba · assists': stats},
                                                         buckets={}, markets={}, venues={}, dates={}))
    app = SimpleNamespace(db=connect, page=lambda title, body, active: body)
    html = ui_unders.view(app, {'list': ['1']})
    assert 'Markets qualify but no ranked pregame freeze yet.' in html
    assert '/unders?list=1#frozen-unders' in html


def test_empty_explanation_changes_create_version(monkeypatch):
    monkeypatch.setattr(u, 'candidates', lambda *a: [])
    monkeypatch.setattr(tracking, 'report', lambda c: {'qualifies': {}})
    c = db()
    data = u.build(c, DATE, NOW)
    first = u.freeze(c, data)
    assert u.freeze(c, data) == (first[0], first[1], False)
    data['rules']['empty_reason'] = 'Zero pregame candidates after qualification.'
    assert u.freeze(c, data)[1:] == (2, True)
    assert d.snapshots(c, DATE, u.TAG)[0]['params']['rules']['empty_reason'] == data['rules']['empty_reason']


def test_overs_only_readiness(monkeypatch):
    monkeypatch.setattr(tracking, 'report', lambda c: {'qualifies': {'nba · assists': {}}})
    monkeypatch.setattr(u, 'candidates', lambda *a: [dict(league='nba', market='PROP:player_assists', selection='over')])
    data = u.build(db(), DATE, NOW)
    assert data['readiness']['over_candidates'] == 1
    assert data['readiness']['under_candidates'] == 0
    assert data['readiness']['reason_counts']['overs_only_pool'] == 1
    assert 'overs-only' in data['empty_reason']
    c = db()
    u.freeze(c, data)
    assert d.snapshots(c, DATE, u.TAG)[0]['params']['rules']['readiness_counts'] == data['readiness']


def test_readiness_only_change_versions_empty_freeze(monkeypatch):
    monkeypatch.setattr(tracking, 'report', lambda c: {'qualifies': {}})
    monkeypatch.setattr(u, 'candidates', lambda *a: [])
    c = db()
    data = u.build(c, DATE, NOW)
    u.freeze(c, data)
    data['rules']['readiness_counts']['candidate_count'] = 1
    assert u.freeze(c, data)[1:] == (2, True)


def test_ui_displays_frozen_readiness(monkeypatch):
    from contextlib import contextmanager
    from types import SimpleNamespace
    import ui_unders
    c = db()
    @contextmanager
    def connect():
        yield c
    stats = dict(n=0, hits=0, hit_rate=None, model=None, gap=None, lo=None, hi=None)
    monkeypatch.setattr(tracking, 'report', lambda c: dict(overall=stats, qualifies={}, buckets={}, markets={}, venues={}, dates={}))
    monkeypatch.setattr(d, 'snapshots', lambda *a, **k: [dict(rows=[], params=dict(rules=dict(empty_reason='Pool is overs-only', readiness_counts=dict(over_candidates=42, under_candidates=0))))])
    html = ui_unders.view(SimpleNamespace(db=connect, page=lambda title, body, active: body), {})
    assert 'Pool is overs-only' in html
    assert 'over_candidates' in html and '42' in html


def test_ranked_model_and_large_gap_admission(monkeypatch):
    monkeypatch.setattr(tracking, 'report', lambda c: {'qualifies': {'nba · assists': {}}})
    base = dict(league='nba', event_id='e', market='PROP:player_assists', selection='under',
                line=4.5, venue='Kalshi', shown_at=NOW.isoformat(), start_utc='2026-10-29T02:00:00+00:00')
    pool = [dict(base, player=name, model_prob=p, venue_price=ask)
            for name, p, ask in [('low', .70, .50), ('tie-small', .88, .80), ('tie-large', .88, .50), ('expensive', .80, .95), ('unpriced', .75, None)]]
    monkeypatch.setattr(u, 'candidates', lambda *a: pool)
    monkeypatch.setattr(top_lists, 'venue_eligibility', lambda *a: None)
    monkeypatch.setattr(u.blowout, 'annotate', lambda r: r)
    monkeypatch.setattr(u.rules, 'core_status', lambda *a: dict(pregame_starter=True, in_lineup=True, core=True))
    rows = u.build(db(), DATE, NOW)['rows']
    assert [r['player'] for r in rows] == ['tie-large', 'tie-small', 'expensive', 'unpriced', 'low']
    assert abs(rows[0]['gap'] - .38) < 1e-12
    assert rows[0]['break_even'] == .50
    assert rows[3]['break_even'] is None and rows[3]['gap'] is None


def test_started_under_is_not_ranked(monkeypatch):
    monkeypatch.setattr(tracking, 'report', lambda c: {'qualifies': {'nba · assists': {}}})
    monkeypatch.setattr(u, 'candidates', lambda *a: [dict(league='nba', market='PROP:player_assists',
        selection='under', venue='Dabble', model_prob=.85, start_utc=NOW.isoformat())])
    monkeypatch.setattr(top_lists, 'venue_eligibility', lambda *a: (_ for _ in ()).throw(AssertionError('started row reached pricing')))
    data = u.build(db(), DATE, NOW)
    assert not data['rows']
    assert data['excluded']['not pregame or in-game capture'] == 1


def test_ui_highlights_large_gap(monkeypatch):
    from contextlib import contextmanager
    from types import SimpleNamespace
    import ui_unders
    c = db()
    @contextmanager
    def connect():
        yield c
    stats = dict(n=0, hits=0, hit_rate=None, model=None, gap=None, lo=None, hi=None)
    monkeypatch.setattr(tracking, 'report', lambda c: dict(overall=stats, qualifies={}, buckets={}, markets={}, venues={}, dates={}))
    row = dict(player='A', league='nba', market='PROP:player_assists', line=4.5,
               venue_label='Dabble paper', hit_prob=.85, break_even=.50, gap=.35, start_utc='2026-10-29T02:00:00+00:00')
    monkeypatch.setattr(d, 'snapshots', lambda *a, **k: [dict(rows=[row], version=1)])
    html = ui_unders.view(SimpleNamespace(db=connect, page=lambda title, body, active: body), {})
    assert '+35.0 pts' in html and 'LARGE GAP' in html
    assert 'Model − market' in html


def test_unknown_lineup_only_allowed_on_ranked_unders():
    base = dict(player='A', selection='under', model_prob=.90, ask=.80,
                starter=None, in_lineup=None)
    assert u.rules.admit(base, ranked=True, ranked_unders=True)[0]
    assert not u.rules.admit(base, ranked=True)[0]
    assert not u.rules.admit(base)[0]
    assert not u.rules.admit(dict(base, selection='over'), ranked=True, ranked_unders=True)[0]
    for field in ('starter', 'in_lineup'):
        assert not u.rules.admit(dict(base, **{field: False}), ranked=True, ranked_unders=True)[0]


def test_build_annotates_unknown_and_excludes_bench(monkeypatch):
    monkeypatch.setattr(tracking, 'report', lambda c: {'qualifies': {'nba · assists': {}}})
    base = dict(league='nba', event_id='e', market='PROP:player_assists', selection='under',
                model_prob=.85, line=4.5, venue='Kalshi', venue_price=.70,
                shown_at=NOW.isoformat(), start_utc='2026-10-29T02:00:00+00:00')
    monkeypatch.setattr(u, 'candidates', lambda *a: [dict(base, player=p) for p in ('unknown', 'starter', 'bench')])
    monkeypatch.setattr(top_lists, 'venue_eligibility', lambda *a: None)
    monkeypatch.setattr(u.blowout, 'annotate', lambda r: r)
    def role(row, *args):
        v = {'unknown': None, 'starter': True, 'bench': False}[row['player']]
        return dict(pregame_starter=v, in_lineup=v)
    monkeypatch.setattr(u.rules, 'core_status', role)
    data = u.build(db(), DATE, NOW)
    assert {r['lineup_status'] for r in data['rows']} == {'unknown', 'confirmed_starter'}
    assert len(data['rows']) == 2


def test_ui_retains_nonempty_when_latest_readiness_empty(monkeypatch):
    from contextlib import contextmanager
    from types import SimpleNamespace
    import ui_unders
    c = db()
    @contextmanager
    def connect():
        yield c
    stats = dict(n=0, hits=0, hit_rate=None, model=None, gap=None, lo=None, hi=None)
    monkeypatch.setattr(tracking, 'report', lambda c: dict(overall=stats, qualifies={}, buckets={}, markets={}, venues={}, dates={}))
    row = dict(player='Retained player', league='nba', market='PROP:player_assists', line=4.5,
               venue_label='Dabble paper', hit_prob=.85, gap=None, start_utc='2026-10-29T02:00:00+00:00')
    snaps = [dict(rows=[], version=2, params=dict(rules=dict(empty_reason='After tip empty'))), dict(rows=[row], version=1)]
    monkeypatch.setattr(d, 'snapshots', lambda *a, **k: snaps)
    html = ui_unders.view(SimpleNamespace(db=connect, page=lambda title, body, active: body), {})
    assert 'Retained player' in html and 'Historical pregame freeze retained' in html
    assert 'After tip empty' in html


def test_rebuild_preserves_nonempty_json_on_empty_readiness(monkeypatch, tmp_path):
    monkeypatch.setattr(d, 'ROOT', tmp_path)
    monkeypatch.setattr(tracking, 'report', lambda c: {'qualifies': {}})
    monkeypatch.setattr(u, 'candidates', lambda *a: [])
    data = u.build(db(), DATE, NOW)
    c = db()
    # Persistence accepts historical rows independently of current eligibility.
    populated = dict(data, rows=[dict(league='nba', player='A', hit_prob=.85)])
    u.freeze(c, populated)
    target = tmp_path/'data/lists'/f'unders_{DATE}.json'
    target.parent.mkdir(parents=True)
    target.write_text('retained')
    monkeypatch.setattr(u, 'build', lambda *a: data)
    assert u.rebuild(c, DATE, NOW)['rows'] == []
    assert target.read_text() == 'retained'
    assert d.snapshots(c, DATE, u.TAG)[0]['rows'] == []
