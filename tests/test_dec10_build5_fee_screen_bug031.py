"""BUG-031: dec10_hp guards fee screen must read build5-shaped rows (cal_p / p_adj), not drop them all as 'no model p'."""
import sys
D = '/workspace/master-betting/research/live_snipe/dec10_hp'
sys.path.insert(0, D)
import guards

def _b5(**k):
    b = dict(sport='nba', ticker='KXNBAPTS-26DEC10LALBOS-X', market='KXNBAPTS', side='no', ask=0.80, bid=0.79,
             model_p=0.93, p_adj=0.91, cal_p=0.91, cal_use=0.80)
    b.update(k); return b

def test_build5_nba_row_with_edge_passes():
    assert guards.pool_filter_reason(_b5()) is None

def test_build5_cbb_total_no_row_with_edge_passes():
    l = _b5(sport='cbb', ticker='KXNCAAMBTOTAL-26DEC10AAABBB-140', market='KXNCAAMBTOTAL', model_p=0.95, p_adj=0.92, cal_p=0.92)
    assert guards.pool_filter_reason(l) is None

def test_build5_row_inside_fee_still_dropped():
    r = guards.pool_filter_reason(_b5(p_adj=0.805, cal_p=0.805))
    assert r and r.startswith('fee screen: p-ask')

def test_build5_cbb_ml_still_needs_v3():
    l = _b5(sport='cbb', ticker='KXNCAAMBGAME-26DEC10AAABBB-AAA', market='KXNCAAMBML', p_adj=0.95, cal_p=0.95)
    assert 'V3' in guards.pool_filter_reason(l)

def test_fw_pool_row_prefers_p_cal_then_pre():
    assert guards._model_p(dict(p_cal=None, pre=0.9, cal_p=0.5)) == 0.9
    assert guards._model_p(dict(p_cal=0.88, pre=0.9)) == 0.88
