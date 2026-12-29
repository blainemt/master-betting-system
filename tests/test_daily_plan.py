from datetime import datetime, timedelta, timezone

import pytest

from scripts import daily_plan


def leg(player, ev, model, ask, flags=()):
    return dict(player=player, event_id=ev, model=model, yes_ask=ask,
                flags=list(flags), strike='2+ Rebounds', game='A@B', ticker='T')


@pytest.fixture
def accepted_registry(monkeypatch):
    """Exercise local planner rules independently of registry certification."""
    monkeypatch.setattr(daily_plan, 'registry_review',
                        lambda rows, now=None: (list(rows), []))


def test_eligibility_defensive_rules(accepted_registry, monkeypatch):
    monkeypatch.delenv('BOOK_FLOOR_GATE', raising=False)
    now = datetime.now(timezone.utc)
    a = leg('A', 1, .95, .90)
    assert daily_plan.eligible(a, now)
    for extra in [dict(emin=27), dict(spread=11), dict(injury_status='Questionable'),
                  dict(start_utc=now.isoformat()),
                  dict(fetched_at=(now-timedelta(minutes=91)).isoformat()),
                  dict(league='nhl', stat='points'), dict(floor_eligible=False),
                  dict(model=.89), dict(model=.89, yes_ask=.90),
                  dict(yes_ask=.79), dict(yes_ask=.98),
                  dict(flags=['injury: Out'])]:
        assert not daily_plan.eligible(dict(a, **extra), now), extra
    assert daily_plan.eligible(dict(a, spread=None), now)


def test_nhl_blowout_proxy(accepted_registry):
    r = dict(player='Test', league='nhl', stat='shots_on_goal', model=.96,
             yes_ask=.9, emin=16, spread=-1.5, flags=[], floor_eligible=True,
             moneyline_favorite_prob=.75)
    assert not daily_plan.eligible(r)
    r['moneyline_favorite_prob'] = .749
    assert daily_plan.eligible(r)
    r['emin'] = 15.99
    assert not daily_plan.eligible(r)


def test_registry_rejection_vetoes_eligible_leg(monkeypatch):
    calls = []
    def reject(rows, now=None):
        calls.append((rows, now))
        return [], list(rows)
    monkeypatch.setattr(daily_plan, 'registry_review', reject)
    now = datetime.now(timezone.utc)
    a = leg('A', 1, .95, .90)
    assert not daily_plan.eligible(a, now)
    assert calls == [([a], now)]


def test_stack_refuses_to_infer_combo_price_even_if_registry_accepts(accepted_registry):
    legs = [leg('A', 1, .95, .90), leg('B', 2, .95, .90)]
    assert daily_plan.stack(legs, 10) is None
    assert daily_plan.stack(legs, 10, allow_longshot=True) is None
    assert daily_plan.stack([], 10) is None


@pytest.mark.parametrize('options', [{}, {'alternative': True}, {'best_ev': True},
                                    {'max_legs': 2}, {'max_legs': 0}])
def test_combo_modes_do_not_emit_without_certified_joint_price(accepted_registry, options):
    legs = [leg(str(i), i, .99, .90) for i in range(5)]
    assert daily_plan.combo(legs, 10, **options) is None


def test_combo_max_hit_does_not_emit_without_certified_joint_price(accepted_registry):
    legs = [dict(leg(str(i), i, .97, .80), floor_eligible=True) for i in range(4)]
    result, note = daily_plan.combo_max_hit(legs, 10)
    assert result is None
    assert 'Display only' in note


def test_nfl_floor_haircut(monkeypatch):
    from scripts.daily_plan import nfl_floor_haircut, nfl_haircut_flag, NFL_FLOOR_HAIRCUT_DEFAULT
    monkeypatch.delenv('NFL_FLOOR_HAIRCUT', raising=False)
    assert nfl_floor_haircut() == NFL_FLOOR_HAIRCUT_DEFAULT == 0.02
    monkeypatch.setenv('NFL_FLOOR_HAIRCUT', '')
    assert nfl_floor_haircut() == 0.02
    monkeypatch.setenv('NFL_FLOOR_HAIRCUT', '0')
    assert nfl_floor_haircut() == 0.0
    monkeypatch.setenv('NFL_FLOOR_HAIRCUT', '0.03')
    assert nfl_floor_haircut() == 0.03
    monkeypatch.setenv('NFL_FLOOR_HAIRCUT', '-1')
    assert nfl_floor_haircut() == 0.02
    monkeypatch.setenv('NFL_FLOOR_HAIRCUT', 'nope')
    assert nfl_floor_haircut() == 0.02
    assert nfl_haircut_flag(0.02) == 'nfl haircut -2pp'
    assert nfl_haircut_flag(0.025) == 'nfl haircut -2.5pp'


def test_nfl_haircut_flag_does_not_veto_eligibility(accepted_registry):
    now = datetime.now(timezone.utc)
    a = leg('A', 1, .95, .90)
    a['start_utc'] = (now + timedelta(hours=2)).isoformat()
    a['fetched_at'] = now.isoformat()
    assert daily_plan.eligible(a, now)
    a['flags'] = ['nfl haircut -2pp']
    assert daily_plan.blocking_flags(a['flags']) == []
    assert daily_plan.eligible(a, now)
    assert not daily_plan.eligible(dict(a, model=.88), now)
    a['flags'] = ['nfl haircut -2pp', 'injury: Out']
    assert daily_plan.blocking_flags(a['flags']) == ['injury: Out']
    assert not daily_plan.eligible(dict(a, model=.95), now)
