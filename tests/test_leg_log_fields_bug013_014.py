"""Bugs BUG-013 (CBB market-anchor flag) and BUG-014 (unpriced legs cal_source 'none' for exp157 v2.3)."""
import os, sys
D = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'research', 'live_snipe', 'dec08_hp')
sys.path.insert(0, D)
import leg_log_fields as L

def test_unpriced_legs_cal_source_none():
    for src in ('market_fallback', 'live_ingame'):
        f = L.leg_fields(dict(t='KXNBAPTS-26DEC09A-B-1', side='yes', lg='nba', src=src, ask=0.9, bid=0.88, pre=None, cal_use=0.93))
        assert f['cal_source'] == 'none' and f['cal_p'] is None and f['cal_use'] is None and f['cal_applied'] is False
        assert f['model_source'] == src

def test_cbb_anchor_flag():
    c = dict(t='T', side='no', lg='cbb', src='model', pre=0.86, p_cal_preanchor=0.91)
    f = L.leg_fields(c)
    assert f['cal_mkt_anchored'] is True and f['p_cal_preanchor'] == 0.91
    f = L.leg_fields(dict(c, pre=0.91))
    assert f['cal_mkt_anchored'] is False
    f = L.leg_fields(dict(t='T', side='yes', lg='nba', src='model', pre=0.8))
    assert f['cal_mkt_anchored'] is None and f['p_cal_preanchor'] is None
