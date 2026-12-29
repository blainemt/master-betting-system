"""F2 research safeguards: chronology, paired clusters and unavailable cohorts."""
import importlib.util
from pathlib import Path
import sqlite3
import pytest

PATH=Path(__file__).resolve().parents[1]/'research/loop_runs/fix_2026-10-29/f2_audit.py'
spec=importlib.util.spec_from_file_location('f2_audit',PATH)
f2=importlib.util.module_from_spec(spec)
spec.loader.exec_module(f2)


def test_shrink_uses_only_earlier_dates_and_types():
    rows=[dict(event_id=str(i),date='2026-10-20',type='a',p=.8,y=0) for i in range(5)]
    rows += [dict(event_id='hold',date='2026-10-21',type='a',p=.8,y=1),dict(event_id='other',date='2026-10-21',type='b',p=.8,y=0)]
    fits=f2.shrink(rows)
    assert rows[-2]['q']==pytest.approx(.7)
    assert rows[-1]['q']==.8
    assert all(r['q']==.8 for r in rows[:5])
    before=rows[-2]['q'];rows[-2]['y']=0
    f2.shrink(rows)
    assert rows[-2]['q']==before
    assert all(x['last_train_date'] is None or x['last_train_date']<x['date'] for x in fits)


def test_cluster_bootstrap_repeats_whole_games():
    # Unequal game sizes must not turn players into independent trials.
    assert f2.ci([1,1,1,-1],['a','a','a','b'])==[-1.,1.]
    assert f2.ci([1,0],['a','a']) is None
    assert f2.ci([1,1,1,-1],['a','a','a','b'])==f2.ci([1,1,1,-1],['a','a','a','b'])


def test_goal_pairs_never_mix_timestamps_or_strikes():
    lines=f2.Lines.__new__(f2.Lines)
    key=('e','PROP:player_goals','player')
    def q(side,time,line=.5):return dict(book='Pinnacle',fetched_at=time,line=line,selection=side,price=-110)
    lines.by={key:[q('over','2026-10-21T19:00:00Z'),q('under','2026-10-21T19:01:00Z'),q('over','2026-10-21T19:02:00Z',1.5),q('under','2026-10-21T19:02:00Z',1.5)]}
    assert not lines.paired('e','PROP:player_goals','2026-10-21T20:00:00Z','player')
    lines.by[key].append(q('under','2026-10-21T19:00:00Z'))
    pair=lines.paired('e','PROP:player_goals','2026-10-21T19:00:00Z','player')
    assert len(pair)==1 and pair[0]['line']==.5 and pair[0]['p']==.5


def test_quote_loader_excludes_at_tip_and_later():
    c=sqlite3.connect(':memory:');c.row_factory=sqlite3.Row
    c.execute('create table quotes(event_id,book,market,player,fetched_at,price)')
    c.executemany('insert into quotes values(?,?,?,?,?,?)', [('e','Pinnacle','ML',None,t,-110) for t in ['2026-10-21T18:59:00Z','2026-10-21T19:00:00Z','2026-10-21T19:01:00Z']])
    lines=f2.Lines(c,{'e':{'start_utc':'2026-10-21T19:00:00Z'}})
    assert len(lines.by[('e','ML','')])==1
    assert f2.day('2026-10-29T02:00:00Z')=='2026-10-28'


def test_selection_keeps_unknown_team_and_toi_unavailable():
    rows=[dict(event_id='e',league='nhl',player=str(i),type='nhl:no_goal',date='2026-10-21',p=.9,y=1) for i in range(8)]
    assert len(f2.select(rows,cap=2))==2
    assert not f2.select(rows,'team2')
    assert not f2.select(rows,'low_toi')
    assert not f2.combos(rows)['simulations']


def test_paired_selection_ci_retains_dropped_games():
    a=[dict(event_id='a',y=0),dict(event_id='b',y=1)]
    b=[dict(event_id='b',y=1)]
    assert f2.selection_ci(a,b)==[0.,.5]


def test_kalshi_probability_and_legacy_american_encodings():
    assert f2.kalshi_ask({'price':.74,'ask':None})==.74
    assert f2.kalshi_ask({'price':-400,'ask':None})==.8
    assert f2.kalshi_ask({'price':-400,'ask':.79})==.79
    assert f2.kalshi_ask({'price':-400,'ask':1}) is None
    assert f2.kalshi_ask({'price':1,'ask':None}) is None
