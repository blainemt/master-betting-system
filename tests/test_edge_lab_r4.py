from datetime import datetime, timezone
from edge_lab.r4 import markets, inference

STAMP='2026-10-22T12:00:00+00:00'
NOW=datetime.fromisoformat(STAMP)

def quote(book,market,side,price,line=None,stamp=STAMP):
    return dict(source=book,market=market,selection=side,price=price,line=line,fetched_at=stamp)

def test_actual_lower_median_price_and_spread_pair_sign():
    rows=[]
    for book,price in [('A',-120),('B',-110),('C',100),('D',110)]:
        rows.extend([quote(book,'SPREAD','home',price,-3.5),quote(book,'SPREAD','away',-110,3.5)])
    board=markets(rows,NOW)['SPREAD']
    assert board['home']['source']=='B'
    assert board['home']['price']==-110
    assert board['line']==-3.5

def test_stale_unpaired_and_ambiguous_alternate_books_abstain():
    rows=[quote('stale','ML','home',-110,stamp='2026-10-22T11:39:00+00:00'),quote('stale','ML','away',-110,stamp='2026-10-22T11:39:00+00:00'),quote('solo','ML','home',-110)]
    for line in [-1.5,-2.5]:rows.extend([quote('alt','SPREAD','home',-110,line),quote('alt','SPREAD','away',-110,-line)])
    assert markets(rows,NOW)=={}

def test_pair_cannot_mix_capture_timestamps():
    assert markets([quote('A','ML','home',-110),quote('A','ML','away',-110,stamp='2026-10-22T11:59:00+00:00')],NOW)=={}

def test_push_refund_in_roi_and_small_sample_cannot_discover():
    out=inference([dict(result='win',decimal=2),dict(result='loss',decimal=2),dict(result='push',decimal=2)],1)
    assert out['n']==3 and out['roi']==0 and out['p']==1
