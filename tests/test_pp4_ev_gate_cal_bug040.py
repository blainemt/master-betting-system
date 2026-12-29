"""BUG-040: pp4 EV gate read c.get('cal_use') from fw_pool legs, which never carry it -> every ticket refused."""
import json, os, sys
D = '/workspace/master-betting/research/live_snipe/dec11_hp'
sys.path.insert(0, D)
from ev_gate_cal import gate_cal_p


def test_cbb_model_leg_gets_calibrated_p():
    c = dict(t='KXNCAAMBGAME-26DEC11XXXYYY-YYY', side='yes', ask=0.87, lg='cbb', src='model_cbb', pre=0.91, p_raw=0.95)
    assert c.get('cal_use') is None          # what the old gate read
    assert abs(gate_cal_p(c) - 0.91) < 1e-12


def test_nba_raw_model_leg_refused():
    c = dict(t='KXNBAPTS-26DEC11SASBOS-BOSPPRITCHARD11-25', side='no', ask=0.94, lg='nba', src='model_rerun_nba_2026-12-11.json', pre=0.91)
    assert gate_cal_p(c) is None


def test_market_fallback_and_live_refused():
    assert gate_cal_p(dict(t='X', side='yes', ask=0.9, lg='nba', src='market_fallback', pre=None, cal_use=0.9)) is None
    assert gate_cal_p(dict(t='X', side='yes', ask=0.9, lg='nba', src='live_ingame', pre=None)) is None


def test_value_equal_to_ask_refused():
    c = dict(t='KXNCAAMBGAME-26DEC11XXXYYY-YYY', side='yes', ask=0.87, lg='cbb', src='model_cbb', pre=0.87)
    assert gate_cal_p(c) is None


def test_never_raises():
    assert gate_cal_p(dict(src='model', lg='cbb', pre='bad', ask=None)) is None


def test_pp4_gate_uses_helper():
    src = open(os.path.join(D, 'pp4.py')).read()
    patched = 'gate_cal_p(c) for c in sel' in src
    if not patched:
        import pytest; pytest.xfail('BUG-040 patch (research/bugs/pp4_ev_gate_cal_use_bug040.patch) not yet applied by Bet Placer')
    assert "_cal=[c.get('cal_use') for c in sel]" not in src
