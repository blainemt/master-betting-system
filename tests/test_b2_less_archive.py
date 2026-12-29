"""B2 offline calibration: temporal isolation, orientation, caps, cluster pairing."""
import importlib.util
from pathlib import Path
import sqlite3
import numpy as np
import pytest

P=Path(__file__).resolve().parents[1]/'research/loop_runs/build_2026-10-29/b2_less_archive.py'
spec=importlib.util.spec_from_file_location('b2_less_archive',P)
b2=importlib.util.module_from_spec(spec);spec.loader.exec_module(b2)


def test_curve_orientation_monotone_and_identity():
    p=np.repeat([.2,.5,.8],100)
    y=np.concatenate([np.r_[np.ones(n),np.zeros(100-n)] for n in [20,50,80]])
    w=b2.fit_curve(p,y)
    assert w==pytest.approx([0,1],abs=1e-5)
    assert np.all(np.diff(b2.logistic([.1,.3,.5,.8,.99],w))>=0)
    assert np.all(np.isfinite(b2.logistic([0,1],w)))


def test_caps_fixed_threshold_and_no_raise():
    assert b2.cap(.9,.6,.7,.6,.05)==pytest.approx(.65)
    assert b2.cap(.9,.6,.699,.6,.05)==.9
    assert b2.cap(.62,.6,.8,.6,.05)==.62
    assert b2.cap(.9,.6,.8,.6,.10)==pytest.approx(.7)
    assert b2.cap(.9,.6,.4,.6,.05)==.9


def test_date_and_grade_embargo():
    assert b2.earlier(dict(slate='2026-10-21',graded='2026-10-22T03:00:00+00:00'),'2026-10-22','2026-10-22T20:00:00+00:00')
    assert not b2.earlier(dict(slate='2026-10-22',graded='2026-10-22T03:00:00+00:00'),'2026-10-22','2026-10-22T20:00:00+00:00')
    assert not b2.earlier(dict(slate='2026-10-21',graded='2026-10-23T03:00:00+00:00'),'2026-10-22','2026-10-22T20:00:00+00:00')
    assert not b2.earlier(dict(slate='2026-10-21',graded=None),'2026-10-22','2026-10-22T20:00:00+00:00')


def test_whole_game_bootstrap_and_loss_direction():
    ci=b2.ci_values([1,1,-1,-1],['a','a','b','b'])
    assert ci==[[-1,1]]
    rows=[dict(event=e,y=1,base=.5,candidate=.8) for e in ['a','b']]
    s=b2.score(rows,'candidate')
    assert s['delta'][0]==pytest.approx(-.21)
    assert s['ci95'][0]==pytest.approx([-.21,-.21])
    assert b2.ci_values([1,2],['a','a']) is None


def test_honest_history_excludes_late_grades_and_current_slate():
    c=sqlite3.connect(':memory:');c.row_factory=sqlite3.Row
    c.executescript('''create table pick_log(id integer,shown_at text,league text,event_id text,player text,market text,selection text,line real,venue text,model_prob real,result text,flags text,start_utc text,graded_at text);
    create table events(event_id text,start_utc text);
    create table list_snapshots(id integer,tag text,list_date text,version integer,created_at text,rows_json text);
    create table list_grades(snapshot_id integer,idx integer,result text,graded_at text);''')
    for i,st,gr in [(1,'2026-10-21T23:00:00+00:00','2026-10-22T04:00:00+00:00'),(2,'2026-10-21T23:00:00+00:00','2026-10-23T04:00:00+00:00'),(3,'2026-10-22T23:00:00+00:00','2026-10-22T19:00:00+00:00')]:
        c.execute('insert into pick_log values(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',(i,'2026-10-21T20:00:00+00:00','nba',str(i),'p','PROP:player_points','under',20.5,'Dabble',.8,'win','',st,gr))
    tab,audit=b2.history_before(c,'2026-10-22','2026-10-22T20:00:00+00:00')
    assert audit==dict(pick_log=1,list=0)
    assert tab[('under',b2.best20.bucket(.8))][0]==1
    c.close()
