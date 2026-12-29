import pytest
from engine.gap_trust import gap_trust, gap_features, adjusted_probability


def test_tiers_and_validation():
    assert gap_trust(.75,.70,.72)['tier']=='AGREE'
    assert gap_trust(.65,.70,.67)['tier']=='MILD'
    assert gap_trust(.8,.6,.72)['tier']=='BIG-GAP-FADE'
    assert gap_trust(.8,.6,.72,validated=True)['tier']=='BIG-GAP-TRUSTED'
    assert gap_trust(.8,.6,.65,validated=True)['tier']=='BIG-GAP-FADE'
    assert gap_trust(.75,.60,.70)['tier']=='BIG-GAP-FADE'
    assert gap_trust(.78,.70,.72)['tier']=='AGREE'


def test_missing_market_does_not_imply_agreement():
    result=gap_trust(.8,calibrated=.67)
    assert result['tier']=='MILD' and result['gap'] is None
    assert result['adjusted_prob']==pytest.approx(.67)
    assert gap_features(.8,None)=={}


def test_offset_direction_missing_context_and_finite_extremes():
    f=gap_features(.8,.5,'assists','context',{'n_books':5})
    assert f['missing:minutes_cv']==1
    assert f['n_books']==.5
    assert adjusted_probability(.7,f,{'gap':-1})<.7
    assert 0<adjusted_probability(1,{'a':100},{'a':100})<=1
    assert gap_trust(.8,.5,.7)['adjusted_prob']==pytest.approx(.7)


def test_legacy_frozen_row_display():
    from ui_unders import trust_display
    row=dict(hit_prob=.8,cal_p=.65,market_nv=.5)
    before=dict(row)
    assert 'BIG-GAP-FADE' in trust_display(row)
    assert row==before
