"""Dec 10 dec10_hp rules: CBB one-line cap default, CBB alt-spread NO non-raw-edge filter, receipt source names dec10_hp."""
import os, sys, re
D = '/workspace/master-betting/research/live_snipe/dec10_hp'
sys.path.insert(0, D)
import guards, leg_log_fields

def _leg(**k):
    b = dict(t='KXNCAAMBSPREAD-26DEC10AAABBB-AAA5', ser='KXNCAAMBSPREAD', lg='cbb', side='no', ask=0.88, pre=0.93, p_cal=0.93)
    b.update(k); return b

def test_cbb_spread_no_dropped_without_edge():
    assert guards.pool_filter_reason(_leg()) == 'cbb alt-spread NO: no non-raw edge source'

def test_cbb_spread_yes_and_ml_not_affected(monkeypatch):
    # isolates the spread-NO rule; since 2:20 PM PT the V3 cert (CBB_V3_CERT) also drops these, see tests below
    monkeypatch.setenv('CBB_V3_CERT', '0')
    assert guards.pool_filter_reason(_leg(side='yes')) is None
    assert guards.pool_filter_reason(_leg(ser='KXNCAAMBGAME', t='KXNCAAMBGAME-26DEC10AAABBB-AAA')) is None

def test_nhl_spread_no_not_affected():
    assert guards.pool_filter_reason(_leg(lg='nhl', t='KXNHLSPREAD-26DEC10AAABBB-AAA2', ser='KXNHLSPREAD')) is None

def test_certified_dk_devig_edge_passes():
    assert guards.pool_filter_reason(_leg(dk_devig_p=0.95)) is None
    assert guards.pool_filter_reason(_leg(dk_devig_p=0.885)) is not None   # below ask + fee

def test_kill_switch(monkeypatch):
    monkeypatch.setenv('CBB_SPREAD_NO_EDGE_REQUIRE', '0'); monkeypatch.setenv('CBB_V3_CERT', '0')
    assert guards.pool_filter_reason(_leg()) is None

def test_cbb_one_line_cap_default_on_both_placers():
    for f in ('pp3.py', 'pp4.py'):
        s = open(os.path.join(D, f)).read()
        assert "os.environ.get('CBB_ONE_LINE','1')=='1'" in s, f

def test_receipt_source_names_dec10_script():
    assert leg_log_fields.script_name(os.path.join(D, 'pp4.py')) == 'research/live_snipe/dec10_hp/pp4.py'
    assert leg_log_fields.script_name(os.path.join(D, 'pp3.py')) == 'research/live_snipe/dec10_hp/pp3.py'
    for f in ('pp3.py', 'pp4.py'):
        s = open(os.path.join(D, f)).read()
        assert 'source=script_name(__file__)' in s and 'placer=script_name(__file__)' in s


# ---- Dec 10 2:20 PM PT: Blindspots QA-0953/1346 fee screen + V3 cert for all CBB ML/spread legs ----
def test_cbb_ml_rejected_qa_example():
    # ML leg p_cal = ask + 0.006 at ask 0.87 -> rejected (fee 0.0079 and V3 w=0.0)
    l = _leg(t='KXNCAAMBGAME-26DEC10NICHRICE-RICE', ser='KXNCAAMBGAME', side='yes', ask=0.87, pre=0.876, p_cal=0.876)
    assert guards.pool_filter_reason(l) is not None

def test_cbb_ml_rejected_even_with_big_raw_edge():
    l = _leg(t='KXNCAAMBGAME-26DEC10UNCAUST-UST', ser='KXNCAAMBGAME', side='yes', ask=0.85, pre=0.93, p_cal=0.93)
    assert 'V3' in guards.pool_filter_reason(l)

def test_cbb_spread_yes_now_needs_v3():
    l = _leg(side='yes', ask=0.85, pre=0.857, p_cal=0.857)
    assert 'V3' in guards.pool_filter_reason(l)

def test_fee_screen_nba():
    base = dict(t='KXNBAPTS-26DEC10AAABBB-X', ser='KXNBAPTS', lg='nba', side='no', src='model')
    assert guards.pool_filter_reason(dict(base, ask=0.88, p_cal=0.885, pre=0.885)) is not None   # +0.005 < fee 0.0074
    assert guards.pool_filter_reason(dict(base, ask=0.88, p_cal=0.90, pre=0.90)) is None
    assert guards.pool_filter_reason(dict(base, ask=0.88, p_cal=None, pre=None)) is not None

def test_fee_screen_kill_switch(monkeypatch):
    monkeypatch.setenv('FEE_SCREEN', '0')
    base = dict(t='KXNBAPTS-26DEC10AAABBB-X', ser='KXNBAPTS', lg='nba', side='no', src='model')
    assert guards.pool_filter_reason(dict(base, ask=0.88, p_cal=0.885, pre=0.885)) is None
