import math
from engine.matchup.calib_cells import (earlier,consensus,cell_predict,beta_predict,
    blend_predict,enabled,FLAGS,tier)


def row(**kw):
    r=dict(date='2026-10-29',graded_at='2026-10-30T05:00:00Z',capture='2026-10-29T23:00:00Z',
           p=.93,market='player_points',side='under',line=20.5,y=0,event_id='1')
    r.update(kw);return r


def test_embargo_excludes_same_pt_date_and_future_grade():
    rs=[row(),row(date='2026-10-30'),row(graded_at='2026-10-31T01:00:00Z')]
    assert earlier(rs,'2026-10-30','2026-10-30T22:00:00Z')==[rs[0]]
    assert earlier(rs,'2026-10-30','2026-10-30T04:00:00Z')==[]


def test_future_outcome_mutations_cannot_change_prediction():
    tr=[row(event_id=str(j),y=j%2) for j in range(100)]
    future=row(date='2026-10-30',graded_at='2026-10-31T08:00:00Z')
    test=row(date='2026-10-30')
    a=earlier(tr+[future],test['date'],test['capture'])
    p=cell_predict(a,test)
    future['y']=1
    b=earlier(tr+[future],test['date'],test['capture'])
    assert cell_predict(b,test)==p
    assert beta_predict(a,[test])==beta_predict(b,[test])


def test_consensus_requires_timely_same_strike_pair():
    r=row();qs=[]
    for book in ('Pinnacle','FanDuel'):
        for side,price in [('over',-120),('under',100)]:
            qs.append(dict(book=book,selection=side,price=price,line=20.5,captured_at='2026-10-29T22:00:00Z'))
    out=consensus(qs,r)
    assert out['n_books']==2 and math.isclose(out['consensus'],.5/(.5+120/220))
    qs[0]['captured_at']='2026-10-29T23:01:00Z'
    assert consensus(qs,r)['consensus'] is None
    qs[0]['captured_at']='2026-10-29T22:00:00Z';qs[0]['line']=21.5
    assert consensus(qs,r)['consensus'] is None


def test_flags_default_off(monkeypatch):
    for flag in FLAGS:
        monkeypatch.delenv(flag,raising=False)
        assert not enabled(flag)


def test_tail_only_does_not_touch_lower_cohort_and_shrink_bounded():
    tr=[row(y=0) for _ in range(100)]
    r=row(date='2026-10-30',p=.65)
    assert cell_predict(tr,r,'tail')==.65
    assert .78<=cell_predict(tr,row(date='2026-10-30'))<=.93
    assert tier(.85)=='85+' and tier(.70)=='70-85' and tier(.60)=='60-70'


def test_stacking_never_fits_on_missing_components():
    tr=[row(event_id=str(i)) for i in range(100)]
    scored,params=blend_predict(tr,[row(date='2026-10-30')],'stack')
    assert scored==[] and params is None


def test_bootstrap_is_game_clustered_and_5000_draws():
    import sys
    from pathlib import Path
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'research/loop_runs/gap_register_2026-10-30'))
    from h_calibration import paired
    rs=[dict(row(event_id=str(i),league='nba'),q=.85) for i in range(4)]
    a=paired(rs);b=paired(rs*3)
    assert a['draws']>=5000
    assert a['brier_ci']==b['brier_ci']
    assert all(math.isclose(x,y,abs_tol=1e-12) for x,y in zip(a['logloss_ci'],b['logloss_ci']))
