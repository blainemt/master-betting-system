import pytest
from recorder.storage import connect, insert
from engine import parlay_rules as rules
from engine.blowout import freeze_lineup


def row():
    return dict(league='nhl', market='PROP:player_points', player='Skater', event_id='g',
                home='Home', away='Away', home_abbr='H', away_abbr='A',
                start_utc='2026-10-28T20:00:00+00:00', shown_at='2026-10-28T19:00:00+00:00',
                p_model=.92, ask=.88)


def capture(c, flag=1, status='confirmed', at='2026-10-28T18:00:00+00:00', **kw):
    insert(c, 'lineup_snapshot', source='confirmed lines fixture', league='nhl',
           event_id='g', team='Home', player='Skater', starter=flag, status=status,
           fetched_at=at, slot=at, **kw)


@pytest.mark.parametrize('flag,status,expected', [(1,'confirmed',True),(0,'confirmed',False),
                                                (1,'unknown',None),(1,'probable',None)])
def test_nhl_roles_and_admission(flag,status,expected,monkeypatch):
    c=connect(':memory:'); capture(c,flag,status)
    r=freeze_lineup(row(),c)
    assert r['pregame_starter'] is expected and r['in_lineup'] is expected
    assert rules.admit(r)[0] is (expected is True)
    original=rules.confirmed_nhl_participation
    monkeypatch.setattr(rules,'confirmed_nhl_participation',lambda r:original(r,c))
    assert rules.core_status(row())['in_lineup'] is expected
    c.close()


@pytest.mark.parametrize('at', [None,'2026-10-28T19:00:00+00:00','2026-10-28T21:00:00+00:00'])
def test_missing_or_late_evidence(at):
    c=connect(':memory:')
    if at: capture(c,at=at)
    r=freeze_lineup(row(),c)
    assert r['in_lineup'] is None
    assert not rules.admit(r)[0]
    c.close()


def test_latest_unknown_invalidates_confirmation_and_no_absence_inference():
    c=connect(':memory:'); capture(c)
    assert rules.confirmed_nhl_participation(dict(row(),player='Unlisted'),c) is None
    capture(c,status='unknown',at='2026-10-28T18:30:00+00:00')
    assert rules.confirmed_nhl_participation(row(),c) is None
    c.close()


def test_conflicting_capture_fails_closed():
    c=connect(':memory:'); capture(c,1); capture(c,0)
    assert rules.confirmed_nhl_participation(row(),c) is None
    c.close()


def test_nhl_game_and_live_not_stamped():
    c=connect(':memory:'); capture(c)
    for r in (dict(row(), market='ML'), dict(row(),live=True)):
        assert 'in_lineup' not in freeze_lineup(r,c)
    c.close()


@pytest.mark.parametrize('flag,status,expected', [(1, 'confirmed', True), (0, 'confirmed', False), (1, 'projected', None)])
def test_freeze_replaces_stale_starter_alias(flag, status, expected):
    c = connect(':memory:')
    try:
        capture(c, flag, status)
        frozen = dict(row(), starter=not bool(expected), in_lineup=True, pregame_starter=True)
        stamped = freeze_lineup(frozen, c)
        assert stamped['starter'] is expected
        assert rules.admit(stamped)[0] is (expected is True)
        assert frozen['starter'] is not bool(expected)
    finally:
        c.close()


@pytest.mark.parametrize('at,expected', [
    ('2026-10-28T19:15:00+00:00', True),
    ('2026-10-28T19:30:00+00:00', None),
    ('2026-10-28T20:00:00+00:00', None),
])
def test_explicit_rebuild_lineup_asof_never_looks_past_asof_or_tip(at, expected):
    c = connect(':memory:')
    try:
        capture(c, at=at)
        original = row()
        assert freeze_lineup(original, c)['in_lineup'] is None
        context = dict(original, lineup_asof='2026-10-28T19:30:00+00:00')
        updated = freeze_lineup(context, c)
        assert updated['in_lineup'] is expected
        assert updated['shown_at'] == original['shown_at']
    finally:
        c.close()
