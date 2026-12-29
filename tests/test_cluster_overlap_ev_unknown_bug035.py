"""BUG-035: cluster_overlap counted tickets with no cal_joint_p as EV 0 (fake $0.00 policy EV)."""
import os, sys, subprocess
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from research.risk.ticket_ev import fill_cal_joint, leg_cal_p, joint, leg_raw_p


def test_raw_cal_p_is_not_calibrated():
    # DEC10B-shaped leg: cal_p == model_p, cal_applied False, model_p_kind raw
    leg = {'model_p': 0.8467, 'cal_p': 0.8467, 'p_cal': None, 'cal_applied': False, 'model_p_kind': 'raw'}
    assert leg_cal_p(leg) is None
    assert leg_raw_p(leg) == 0.8467


def test_p_cal_used_when_present():
    t = {'cal_joint': 0.0}
    fill_cal_joint(t, [{'p_cal': 0.9, 'model_p': 0.95}, {'p_cal': 0.8, 'model_p': 0.85}])
    assert t['cal_known'] and abs(t['cal_joint'] - 0.72) < 1e-9
    assert abs(t['raw_joint'] - 0.95 * 0.85) < 1e-9


def test_unknown_is_flagged_not_zero_ev():
    t = {'cal_joint': 0.0}
    fill_cal_joint(t, [{'p_cal': None, 'model_p': 0.95}, {'p_cal': 0.8}])
    assert t['cal_known'] is False and t['cal_joint'] == 0.0
    t2 = {'cal_joint': 0.0}
    fill_cal_joint(t2, None)
    assert t2['cal_known'] is False and t2['raw_joint'] is None


def test_existing_row_joint_kept():
    t = {'cal_joint': 0.31}
    fill_cal_joint(t, [{'p_cal': 0.5}])
    assert t['cal_known'] and t['cal_joint'] == 0.31


def test_joint_empty_is_none():
    assert joint([], leg_raw_p) is None


def test_dec10_readout_warns_uncalibrated():
    jl = os.path.join(ROOT, 'data', 'real_kalshi_combos.jsonl')
    if not os.path.exists(jl):
        return
    out = subprocess.run([sys.executable, os.path.join(ROOT, 'research/risk/cluster_overlap.py'), '2026-12-10'],
                         capture_output=True, text=True, timeout=240).stdout
    assert 'NO calibrated joint p' in out and 'EXCLUDES' in out and 'EV UNKNOWN' in out
