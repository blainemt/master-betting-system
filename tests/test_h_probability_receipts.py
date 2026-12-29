"""Wave H receipts distinguish ranking and raw probability without changing either."""
import importlib.util
from pathlib import Path
import sqlite3
from datetime import datetime, timezone
import pytest


def test_dabble_receipt_preserves_repair_comparator_and_transformation():
    from engine import dabble_less_slips as w
    r=dict(player='Example',league='nba',event_id='e',market='PROP:player_assists',line=4.5,
           selection='under',venue='Dabble',model_prob=.71,model_incumbent=.76,market_nv=.55,
           fair_prob=None,shown_at='2026-10-29T10:00:00+00:00',start_utc='2026-10-29T20:00:00+00:00',
           dabble_line=4.5,venue_price=100,dabble_other_side=100,model_version='fixture')
    rows,_=w.pool([r],{('nba','PROP:player_assists')},params=dict(blend={},platt={}))
    assert len(rows)==1
    out=rows[0];receipt=out['probability_provenance']
    assert out['model_incumbent']==.76
    assert receipt['input_probability']==out['model_raw']==.71
    assert receipt['output_probability']==out['calibrated']
    assert receipt['ranking_field']=='calibrated'
    assert receipt['transformation']=='earlier_date_fit'
    assert receipt['market_probability']==.55


def test_unders_receipt_reports_calibrated_rank_without_overwriting_raw(monkeypatch):
    import unders_list as u
    import top_lists as t
    import daily_top50 as d
    from engine import cal_blend
    now=datetime(2026,10,28,18,tzinfo=timezone.utc)
    base=dict(league='nba',event_id='e',player='Example',market='PROP:player_assists',selection='under',
              line=4.5,venue='Kalshi',venue_price=.85,model_prob=.94,model_incumbent=.91,
              shown_at=now.isoformat(),start_utc='2026-10-29T02:00:00+00:00')
    monkeypatch.setattr(u.tracking,'report',lambda c:{'qualifies':{'nba · assists':{}}})
    monkeypatch.setattr(u,'candidates',lambda *a:[base])
    monkeypatch.setattr(t,'venue_eligibility',lambda *a:None)
    monkeypatch.setattr(u.blowout,'annotate',lambda r:r)
    monkeypatch.setattr(u.rules,'core_status',lambda *a:dict(pregame_starter=True,in_lineup=True,core=True))
    monkeypatch.setattr(cal_blend,'cal_prob',lambda *a,**k:.82)
    c=sqlite3.connect(':memory:');c.row_factory=sqlite3.Row;d.ensure(c)
    out=u.build(c,'2026-10-28',now)['rows'][0]
    assert out['hit_prob']==.94 and out['cal_p']==.82 and out['model_incumbent']==.91
    assert out['probability_provenance']['ranking_field']=='cal_p'
    assert out['probability_provenance']['input_probability']==.94
    assert out['probability_provenance']['output_probability']==.82
    c.close()


def h_module():
    path=Path(__file__).resolve().parents[1]/'research/loop_runs/gap_register_2026-10-30/h_calibration.py'
    spec=importlib.util.spec_from_file_location('h_calibration_test',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module


def test_chronology_rejects_same_day_and_late_grades():
    h=h_module()
    rows=[dict(date='2026-10-28',graded_at='2026-10-29T10:00:00+00:00'),
          dict(date='2026-10-29',graded_at='2026-10-29T01:00:00+00:00'),
          dict(date='2026-10-28',graded_at='2026-10-30T10:00:00+00:00')]
    assert h.earlier(rows,'2026-10-29','2026-10-29T11:00:00+00:00')==rows[:1]


def test_bootstrap_and_gate_shortfall_cannot_pass():
    h=h_module()
    rows=[dict(route='test',league='nhl',date='2026-10-29',event_id=str(i//2),player=str(i),market='player_points',line=.5,side='under',p=.65,q=.65,y=i%2) for i in range(12)]
    gain=h.paired(rows)
    assert gain['draws']>=5000 and gain['brier_ci']==[0.,0.] and gain['logloss_ci']==[0.,0.]
    selection=h.selection(rows,'gate70')
    assert selection['shortfalls'] and not selection['pass_noninferiority']


def test_top_list_receipt_preserves_display_and_raw(monkeypatch):
    # Reuse the existing isolated temp-DB fixture, with no network or real DB writes.
    path=Path(__file__).with_name('test_top_lists.py')
    spec=importlib.util.spec_from_file_location('h_top_list_fixture',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    cls=next(v for v in vars(module).values() if isinstance(v,type) and v.__module__==module.__name__ and hasattr(v,'add'))
    case=cls();case.setUp()
    try:
        case.add(player='P3')
        out=case.build('props50')['rows'][0]
        receipt=out['probability_provenance']
        assert receipt['ranking_field']==receipt['displayed_field']=='hit_prob'
        assert receipt['output_probability']==out['hit_prob']
        assert receipt['input_probability']==out['raw_model_prob']
        assert receipt['incumbent_field']=='model_incumbent'
        assert out['model_incumbent']==out['hit_prob']
    finally:
        case.tearDown()
