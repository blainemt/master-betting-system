import copy
import socket

import pytest

from research.live_snipe import dry_run, live_placeable


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail('Network is forbidden in the live-placeable audit')
    monkeypatch.setattr(socket, 'socket', forbidden)
    monkeypatch.setattr(socket, 'create_connection', forbidden)


def fixture():
    f = dry_run.demo_fixture()
    now = f['now']
    row = f['scan_rows'][0]
    row.update(strike=10, player='Demo Player', p_model=.01, est=.01,
               live_state=dict(fetched_at=now, state='in', elapsed=24,
                               rem_game=24, period=2, margin=2,
                               players={'Demo Player': dict(pts=12, mins=20,
                                                            starter=True, fouls=1)}))
    f['fresh_rows'] = [copy.deepcopy(row)]
    f['plan']['legs'] = [copy.deepcopy(row)]
    return f


def test_recomputed_candidate_passes_admit_and_freshness():
    f = fixture()
    result = dry_run.run(f)
    assert result['would_accept'] and not result['accepted']
    assert result['verdict']['legs'][0]['p'] >= .89
    assert f['fresh_rows'][0]['p_model'] == .01


@pytest.mark.parametrize('change,reason', [
    ('stale', 'live state stale'),
    ('quote', 'market quote stale'),
    ('model', 'Model probability'),
    ('lineup', 'confirmed lineup'),
])
def test_rescan_recomputes_and_fails_closed(change, reason):
    f = fixture()
    row = f['fresh_rows'][0]
    if change == 'stale':
        row['live_state']['fetched_at'] -= 61
    elif change == 'quote':
        row['quote_ts'] -= 61
    elif change == 'model':
        row['p_model'] = .999
        row['live_state']['players']['Demo Player']['pts'] = 0
    else:
        row['live_state']['players']['Demo Player']['starter'] = False
    result = dry_run.run(f)
    assert not result['would_accept']
    assert any(reason in r for r in result['reasons'])
    assert not any(e['stage'] == 'accept_stub' for e in result['events'])


def test_missing_source_inputs_cannot_use_stored_probability():
    f = fixture()
    del f['fresh_rows'][0]['live_state']['players']['Demo Player']['fouls']
    assert not dry_run.run(f)['would_accept']


def test_grade_selected_no_side_and_deduplicate():
    row = dict(ticker='TEST', game='A@B', player='P', aid='1', stat='pts',
               strike=10, cur=12, mins=20, fouls=1, starter=True,
               rem_game=24, period=2, margin=2, ask=.89, bid=.87,
               scan_ts=100)
    finals = {'A@B': {'_players': {'1': {'name': 'P', 'pts': 12}}}}
    assert live_placeable.outcome(dict(row, side='no'), finals) == 0
    result = live_placeable.audit([row, row], finals)
    assert result['input_observations'] == 1
    assert result['admitted']['unique_legs'] == 1
    assert result['admitted']['hits'] == 1
    assert result['freshness_evidence_observations'] == 0


def test_archived_candidate_cannot_manufacture_freshness():
    import json
    from pathlib import Path
    from engine import parlay_rules
    from research.live_snipe import select_combo

    path = Path(__file__).resolve().parents[1] / 'data/live_snipe/scans_2026-10-21.jsonl'
    if not path.exists():
        pytest.skip('Historical archive unavailable')
    for line in path.read_text().splitlines():
        try:
            row = live_placeable.recompute(json.loads(line))
        except ValueError:
            continue
        if parlay_rules.select([select_combo.to_leg(row)])['n_legs']:
            break
    else:
        pytest.fail('Expected at least one historically selectable candidate')
    f = dry_run.demo_fixture()
    f.update(scan_rows=[row], fresh_rows=[row], now=row['scan_ts'],
             quote_fetched_at=row['scan_ts'])
    f['plan']['legs'] = [row]
    result = dry_run.run(f)
    assert not result['would_accept']
    assert any('missing live state' in reason for reason in result['reasons'])
    # Required archive evidence is now validated before selection/rescan.
    assert not any(e['stage'] == 'accept_stub' for e in result['events'])
