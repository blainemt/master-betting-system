"""Bugs BUG-009 (Dec 9 2026): new pick_log receipts label which calibrator produced cal_p (cal_source / cal_applied),
without changing cal_p and without changing the pick_id dedupe key."""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import edge_log
from engine import cal_blend, cal_source
from models.capture_probabilities import freeze

NOW = datetime(2026, 12, 9, 9, 0, tzinfo=timezone.utc)
ROW = dict(league='nba', selection='over', market='PROP:player_points', start_utc='2026-12-10T02:00:00+00:00',
           raw_model_prob=0.62, market_nv=0.55)


def _params(monkeypatch, live):
    P = {'live': live, 'blend': {'over|nba': [0.0, 0.5, 0.5]}, 'platt': {'over|nba': [0.0, 0.9]}}
    monkeypatch.setattr(cal_blend, 'params', lambda path=None: P)
    monkeypatch.setattr(cal_source, 'calibrator_live', lambda: live)


def test_off_calibrator_labels_raw_and_keeps_cal_p(monkeypatch):
    _params(monkeypatch, False)
    out = freeze(dict(ROW), NOW)
    cp = out['capture_probabilities']
    assert out['cal_p'] == 0.62  # cal_prob returns raw while live=false: unchanged
    assert cp['cal_source'] == 'raw' and cp['cal_applied'] is False


def test_live_calibrator_labels_name(monkeypatch):
    _params(monkeypatch, True)
    out = freeze(dict(ROW), NOW)
    cp = out['capture_probabilities']
    assert out['cal_p'] != 0.62
    assert cp['cal_source'] == 'cal_blend_v1' and cp['cal_applied'] is True


def test_no_cal_p_labels_none(monkeypatch):
    _params(monkeypatch, False)
    out = freeze(dict(ROW, raw_model_prob=None), NOW)
    cp = out['capture_probabilities']
    assert out['cal_p'] is None
    assert cp['cal_source'] == 'none' and cp['cal_applied'] is False


def test_pick_id_snapshot_ignores_labels_only():
    base = {'capture_probabilities': {'cal_p': 0.6, 'raw_model_prob': 0.6}, 'x': 1}
    s0 = json.dumps(base, sort_keys=True)
    labelled = {'capture_probabilities': {'cal_p': 0.6, 'raw_model_prob': 0.6, 'cal_source': 'raw', 'cal_applied': False}, 'x': 1}
    s1 = json.dumps(labelled, sort_keys=True)
    assert s0 != s1
    assert edge_log._snapshot_without_cal_labels(s1) == s0
    assert edge_log._snapshot_without_cal_labels(s0) == s0
    assert edge_log._snapshot_without_cal_labels(None) is None
