from datetime import datetime, timezone
from unittest.mock import patch

import pytest

import alt50
import daily_top50 as d
import list_guard
import top_lists
import unders_list
from engine import blowout, injury_gate
from models import history_metadata
from research.calibration_registry import adapters
from scripts import rebuild_freezes

NOW = datetime(2026, 12, 26, 18, 55, tzinfo=timezone.utc)
DATE = '2026-12-26'


def leg():
    return dict(id=1, event_id='e', league='nba', player='Test Player', who='Test Player',
                market='PROP:points', selection='over', line=10.5, venue='Dabble',
                venue_price=-110, model_prob=.7, fair_prob=.65, blended_prob=.68,
                hit_prob=.7, uncalibrated=False, kalshi_ticker='TEST-TICKER',
                start_utc='2026-12-27T01:00:00+00:00',
                shown_at='2026-12-26T18:00:00+00:00', flags=[], home='Home', away='Away')


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(injury_gate, 'load', lambda *a, **k: injury_gate.Evidence(now=NOW))
    monkeypatch.setattr(blowout, 'annotate', lambda r: dict(r))
    monkeypatch.setattr(history_metadata, 'annotate', lambda r: dict(r))
    monkeypatch.setattr(history_metadata, 'snapshot', lambda r: {})


def rejected(route='alt50'):
    accepted, denied = adapters.review([leg()], route, NOW)
    assert accepted == []
    assert len(denied) == 1
    assert denied[0]['registry_certified'] is False
    return denied


def test_top50_reports_certification_rejection_for_pregame_legs(monkeypatch, tmp_path):
    monkeypatch.setattr(d, 'candidates', lambda c, date, now: [leg()])
    monkeypatch.setattr(d, 'best_price', lambda r: (None, None))
    monkeypatch.setattr(d, 'kalshi_alts', lambda c, r: [])
    data = d.build(None, DATE, now=NOW)
    assert data['rows'] == []
    assert data['considered'] == 1
    assert len(data['registry_rejected']) == 1
    out = tmp_path / 'top50.md'
    out.write_text(d.to_md(data))
    text = out.read_text()
    assert 'calibration registry rejected 1 eligible legs' in text
    assert 'registry_expired_or_evaluation_not_started' in text
    assert 'no_operational_certificate_for_exact_selected_policy_scope' in text
    assert 'No eligible pregame-frozen picks' not in text


def test_top50_without_pregame_legs_keeps_original_message(monkeypatch):
    monkeypatch.setattr(d, 'candidates', lambda c, date, now: [])
    data = d.build(None, DATE, now=NOW)
    assert 'No eligible pregame-frozen picks for games that have not started.' in d.to_md(data)
    assert 'calibration registry rejected' not in d.to_md(data)


def alt_data(denied):
    return dict(date=DATE, sport='all', rows=[], as_of='2026-12-26 10:55:00 AM PT',
                registry_rejected=denied,
                rules=dict(readiness='Recent ladder capture available; eligibility and model gates still apply.'),
                verification=dict(candidates=1, verified=1, dropped={}))


def test_alt50_build_reports_registry_rejection(monkeypatch):
    monkeypatch.setattr(alt50, 'verify', lambda rows, now=None, fetch=None:
                        ([leg()], dict(candidates=1, verified=1, dropped={})))
    data = alt50.build(None, DATE, now=NOW, pool=[leg()])
    assert data['rows'] == []
    data['rules']['readiness'] = 'Recent ladder capture available; eligibility and model gates still apply.'
    text = alt50.to_md(data, 1)
    assert 'Empty: No certified selected-policy probabilities: calibration registry rejected 1' in text

    diagnostic = alt50.build(None, DATE, now=NOW, pool=[leg()], diagnostic=True)
    assert len(diagnostic['rows']) == 1
    assert diagnostic['certified'] is False


def test_alt50_missing_capture_keeps_freshness_message():
    data = alt_data([])
    data['rules']['readiness'] = 'No fresh Kalshi ladders (five-minute capture window).'
    assert 'Empty: No fresh Kalshi ladders' in alt50.to_md(data)


@pytest.mark.parametrize('kind', ['props50', 'all100'])
def test_sport_lists_report_registry_rejection(kind):
    data = dict(kind=kind, sport='nba', date=DATE, generated_at=NOW.isoformat(),
                rows=[], considered=1, excluded={}, registry_rejected=rejected('top_lists'),
                empty_reason='No Dabble candidates passed quote/model eligibility: {}')
    text = top_lists.to_md(data)
    assert 'calibration registry rejected 1 eligible legs' in text
    assert 'No Dabble candidates passed' not in text
    data['registry_rejected'] = []
    assert 'No Dabble candidates passed quote/model eligibility' in top_lists.to_md(data)


def test_repair_preserves_latest_empty_alt50_render(monkeypatch, tmp_path):
    folder = tmp_path / 'data' / 'lists'
    folder.mkdir(parents=True)
    monkeypatch.setattr(d, 'ROOT', tmp_path)
    monkeypatch.setattr(d, 'ensure', lambda c: None)
    monkeypatch.setattr(list_guard, '_today', lambda: DATE)
    old = dict(n=0, rows=[], version=1, created_at='2026-12-25T04:00:00+00:00',
               params=dict(rules=dict(readiness='No fresh Kalshi ladders'),
                           verification=dict(candidates=1, verified=0, dropped={'missing ticker': 1})))
    monkeypatch.setattr(d, 'snapshots', lambda c, date, tag: [old])
    current = alt50.to_md(alt_data(rejected()), 1)
    path = folder / f'alt50_all_{DATE}.md'
    path.write_text(current)

    rebuild_freezes.repair_alt_markdown(None, DATE)

    assert path.read_text() == current
    missing = folder / f'alt50_nba_{DATE}.md'
    assert 'Empty: No fresh Kalshi ladders' in missing.read_text()

    # A formerly populated board must still be cleared if no eligible rows remain.
    path.write_text("# Alt 50 · ALL · 2026-12-26" + chr(10) + "| 1 | NBA | stale row |" + chr(10))
    rebuild_freezes.repair_alt_markdown(None, DATE)
    assert 'stale row' not in path.read_text()
    assert 'Empty: No fresh Kalshi ladders' in path.read_text()
