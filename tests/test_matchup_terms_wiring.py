"""Codex Manager, Dec 8 2026: matchup_terms promotion patch + ctx wiring. All terms must stay OFF and output unchanged."""
import json, os, sqlite3
import pytest
from engine import cal_blend, matchup_terms

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_all_terms_off():
    P = json.load(open(os.path.join(ROOT, 'data/iteration/matchup_terms_v1.json')))
    assert P['terms'] and all(t['live'] is False for t in P['terms'].values())


@pytest.mark.parametrize('league,side,market', [('nba', 'under', 'PROP:player_points'), ('nba', 'over', 'PROP:player_rebounds'),
                                                ('nhl', 'under', 'PROP:player_points'), ('nhl', 'over', 'PROP:player_shots_on_goal')])
def test_ctx_is_noop_while_terms_off(league, side, market):
    ctx = dict(market=market, projected_stat=15.0, f_ewm3=22.0, b2b=1, opp_b2b=1)
    for p in (0.05, 0.3, 0.55, 0.8, 0.95):
        base = cal_blend.cal_prob(p, 0.6, side, league)
        assert cal_blend.cal_prob(p, 0.6, side, league, ctx=ctx) == base
        assert matchup_terms.adjust(p, side=side, league=league, ctx=ctx) is None


def test_forced_live_term_changes_value_proving_wiring_reaches_terms(tmp_path):
    P = json.load(open(os.path.join(ROOT, 'data/iteration/matchup_terms_v1.json')))
    P['terms']['nba_b2b']['live'] = True
    f = tmp_path / 'mt.json'; f.write_text(json.dumps(P))
    q = matchup_terms.adjust(0.8, side='under', league='nba', ctx=dict(b2b=1, opp_b2b=0), path=str(f))
    assert q is not None and abs(q - 0.8) > 1e-6


def test_ctx_from_row():
    assert matchup_terms.ctx_from_row({'market': 'PROP:player_points', 'projected_stat': 10.0, 'other': 1}) == \
        {'market': 'PROP:player_points', 'projected_stat': 10.0}
    assert matchup_terms.ctx_from_row({'projected_stat': None}) is None
    assert matchup_terms.ctx_from_row(None) is None
    c = sqlite3.connect(':memory:'); c.row_factory = sqlite3.Row
    r = c.execute("select 1 as b2b, 'x' as market").fetchone()
    assert matchup_terms.ctx_from_row(r) == {'b2b': 1, 'market': 'x'}


def test_capture_freeze_passes_ctx_and_is_unchanged(monkeypatch):
    from datetime import datetime, timezone
    from models import capture_probabilities as cp
    seen = []
    real = cal_blend.cal_prob
    def spy(*a, **k):
        seen.append(k.get('ctx')); return real(*a, **k)
    monkeypatch.setattr(cal_blend, 'cal_prob', spy)
    row = dict(league='nba', selection='under', market='PROP:player_points', model_prob=0.8, market_nv=0.7,
               projected_stat=14.0, start_utc='2099-01-01T00:00:00+00:00')
    now = datetime(2026, 12, 8, tzinfo=timezone.utc)
    out = cp.freeze(dict(row), now)
    assert seen and seen[0] == {'market': 'PROP:player_points', 'projected_stat': 14.0}
    assert out['cal_p'] == real(0.8, 0.7, 'under', 'nba')
