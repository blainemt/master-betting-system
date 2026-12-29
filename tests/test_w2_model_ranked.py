from datetime import datetime, timezone

from engine.placeable import ranked_confident
from scripts import nhl_neartip_capture as capture

NOW = datetime(2026, 10, 29, 0, 10, tzinfo=timezone.utc)


def test_confirmed_ranking_drops_old_gate_and_expired_games():
    row = dict(event_id='edm', player='Skater', market='PROP:SOG',
               selection='over', line=1.5, p_model=.87, ask=.95,
               starter=True, in_lineup=True, start_utc='2026-10-29T00:30:00+00:00')
    assert ranked_confident([dict(row, in_lineup=False)], NOW) == []
    rows = [row, dict(row, player='Higher', p_model=.93, ask=.20),
            dict(row, player='Passed', start_utc='2026-10-28T23:30:00+00:00'),
            dict(row, player='Live', live=True),
            dict(row, player='No model', p_model=None, mid=.99)]
    ranked = ranked_confident(rows, NOW)
    assert [r['player'] for r in ranked] == ['Higher', 'Skater']
    assert [r['model_rank'] for r in ranked] == [1, 2]


def test_ranked_handoff_ready_without_legacy_admissions(tmp_path, monkeypatch):
    monkeypatch.setattr(capture, 'WAVE', tmp_path)
    monkeypatch.setattr(capture, 'rebuild', lambda day: dict(ranked_legs=[{'p_model': .87}]))
    receipt = capture.handoff('2026-10-28', 'confirmed', 1)
    assert receipt['status'] == 'READY'
    assert receipt['ranked_legs'] == 1
    assert receipt['admitted'] == 0
    assert receipt['orders_placed'] is False


def test_canonical_model_p_beats_market_and_display_fields():
    row = dict(event_id='game', start_utc='2026-10-29T01:00:00+00:00',
               model_p=.82, p_model=.99, mid=.98, ask=.96)
    assert ranked_confident([row], NOW)[0]['p_model'] == .82
