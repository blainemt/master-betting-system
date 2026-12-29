import json
import math
import sqlite3

import pytest

from scripts.model_reliability import calibration_curve
from scripts.model_prob_platt_wf import fit, L, S, walk_forward
from scripts.cal89_report import history_freezes


def test_five_point_bins_include_boundaries_and_empty_bins():
    curve = calibration_curve([dict(p=p,y=1) for p in (.8,.85,.9,.95,1.)])
    assert len(curve)==20
    assert [b['n'] for b in curve[16:]] == [1,1,1,2]
    assert curve[0]['hit_rate'] is None
    assert sum(b['n'] for b in curve)==5


@pytest.mark.parametrize('y', [0,1])
def test_platt_separated_training_is_finite(y):
    a,b=fit([(L(1.),y)]*50)
    assert math.isfinite(a) and math.isfinite(b)
    assert 0<S(a+b*L(1.))<1


def test_holdout_labels_cannot_change_fitted_parameters():
    train=[dict(date='2026-10-20',p=.95,y=i%2,ask=.6,event_id=str(i)) for i in range(40)]
    test=[dict(date='2026-10-21',p=.95,y=1,ask=.6,event_id='new')]
    f=walk_forward(train+test)['folds'][0]
    g=walk_forward(train+[dict(test[0],y=0)])['folds'][0]
    assert f['platt']==g['platt']
    assert f['shrink_alpha']==g['shrink_alpha']
    assert f['train_dates']==['2026-10-20']
    m=f['methods']['shrink_ask']
    assert m['raw_ge89']['n']==m['same_raw_ge89_adjusted']['n']==1
    assert m['adjusted_ge89']['n']==0


def test_missing_ask_excluded_from_paired_shrink_comparison():
    rows=[dict(date='a',p=.9,y=i%2,event_id=str(i)) for i in range(40)]
    rows += [dict(date='b',p=.95,y=0,event_id='new')]
    f=walk_forward(rows)['folds'][0]
    assert f['shrink_alpha'] is None
    assert f['methods']['shrink_ask']['n']==0
    assert f['methods']['platt']['n']==1


def test_history_grade_join_uses_earliest_metadata_and_rejects_conflicts(monkeypatch):
    import daily_top50
    c=sqlite3.connect(':memory:'); c.row_factory=sqlite3.Row
    c.execute('CREATE TABLE list_snapshots(id INTEGER,created_at TEXT,rows_json TEXT)')
    row=dict(league='nba',event_id='e',player='A',market='points',selection='over',line=10,
             start_utc='2026-10-21T23:00:00Z',hit_prob=.95,history_n=5)
    for i,n in [(1,5),(2,35)]:
        c.execute('INSERT INTO list_snapshots VALUES(?,?,?)',(i,f'2026-10-21T1{i}:00:00Z',json.dumps([dict(row,history_n=n)])))
    monkeypatch.setattr(daily_top50,'grades',lambda c,i: {} if i==1 else {0:'win'})
    report=history_freezes(c)
    assert report['coverage']['joined_binary_contracts']==1
    assert report['strata']['0-9']['wins']==1
    assert report['strata']['30+']['n']==0
    monkeypatch.setattr(daily_top50,'grades',lambda c,i: {0:'loss' if i==1 else 'win'})
    report=history_freezes(c)
    assert report['coverage']['joined_binary_contracts']==0
    assert report['coverage']['conflicting_grade_contracts']==1


def test_history_can_join_pick_log_grade_without_later_metadata(monkeypatch):
    import daily_top50
    c=sqlite3.connect(':memory:'); c.row_factory=sqlite3.Row
    c.execute('CREATE TABLE list_snapshots(id INTEGER,created_at TEXT,rows_json TEXT)')
    c.execute('CREATE TABLE pick_log(league TEXT,event_id TEXT,player TEXT,market TEXT,selection TEXT,line REAL,result TEXT)')
    row=dict(league='nba',event_id='e',player='A',market='points',selection='over',line=10,
             start_utc='2026-10-21T23:00:00Z',hit_prob=.95,history_n=5)
    c.execute('INSERT INTO list_snapshots VALUES(1,?,?)',('2026-10-21T12:00:00Z',json.dumps([row])))
    c.execute("INSERT INTO pick_log VALUES('nba','e','A','points','over',10,'loss')")
    monkeypatch.setattr(daily_top50,'grades',lambda c,i: {})
    report=history_freezes(c)
    assert report['strata']['0-9']['n']==1
    assert report['strata']['0-9']['wins']==0
