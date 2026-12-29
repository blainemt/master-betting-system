"""Book-NB math, timestamp isolation, and default-off integration checks."""
import json
import sqlite3
from datetime import datetime, timezone

import pytest
from scipy.stats import nbinom

from engine import book_floor as b
from scripts import daily_plan, best20


@pytest.mark.parametrize('league,market', list(b.SIZES))
def test_recovers_known_nb_tail_and_main_line(league, market):
    size=b.SIZES[league,market];mu=9.3;line=7.5
    p=float(nbinom.sf(7,size,size/(size+mu)))
    assert b.book_floor_prob(line,p,8,market,league)==pytest.approx(p,abs=1e-10)
    assert b.book_floor_prob(line,p,3,'PROP:player_'+market,league)==pytest.approx(nbinom.sf(2,size,size/(size+mu)),abs=1e-10)
    assert b.book_floor_prob(line,p,3,market,league)>b.book_floor_prob(line,p,4,market,league)


@pytest.mark.parametrize('args', [(5,.5,2,'points','nba'),(5.5,0,2,'points','nba'),(5.5,1,2,'points','nba'),
                                  (5.5,.5,2.1,'points','nba'),(5.5,.5,2,'receptions','nfl'),
                                  (float('nan'),.5,2,'points','nba'),(5.5,.5,None,'points','nba')])
def test_invalid_or_unsupported_inputs(args):
    assert b.book_floor_prob(*args) is None


def quote(book='FanDuel', line=9.5, side='over', time='2026-10-29T20:00:00Z',price=-110):
    return dict(league='nba',event_id='e',player='Test Player',market='PROP:player_points',book=book,
                line=line,selection=side,price=price,fetched_at=time)


def pair(**kw):return [quote(side=side,**kw) for side in ('over','under')]


def anchor(index,asof='2026-10-29T22:00:00Z'):
    return index.anchor('nba','e','Test Player','points','2026-10-29T23:00:00Z',asof)


def test_timestamp_safe_latest_modal_anchor_and_no_cross_time_pairing():
    qq=pair(line=7.5)+pair(line=9.5,time='2026-10-29T21:00:00Z')
    qq+=pair(book='DraftKings',line=9.5)+pair(book='Pinnacle',line=10.5)
    # At start, after start, and after forecast: none may move the anchor.
    qq+=pair(line=99.5,time='2026-10-29T23:00:00Z')
    qq+=pair(line=98.5,time='2026-10-29T23:01:00Z')
    qq+=pair(line=97.5,time='2026-10-29T22:01:00Z')
    qq+=[quote(book='BetMGM',line=99.5,side='over'),quote(book='BetMGM',line=99.5,side='under',time='2026-10-29T21:00:00Z')]
    a=anchor(b.QuoteIndex(qq))
    assert a['line']==9.5 and a['n_books']==2
    assert a['latest_at']=='2026-10-29T21:00:00+00:00'
    assert anchor(b.QuoteIndex(qq),'2026-10-29T19:00:00Z') is None


def test_median_devig_and_latest_snapshot_not_nearest_floor():
    qq=pair(line=2.5)+pair(line=10.5,time='2026-10-29T21:00:00Z')
    ix=b.QuoteIndex(qq)
    f=ix.fields('nba','e','Test Player','points',2,'2026-10-29T23:00:00Z','2026-10-29T22:00:00Z')
    assert f['book_nb_anchor']['line']==10.5
    assert f['book_nb_anchor']['p_over_nv']==.5
    assert f['book_nb']==b.book_floor_prob(10.5,.5,2,'points','nba')


def test_readonly_connection_loader():
    conns=[]
    for table,col in [('quotes','book'),('line_snapshot','source')]:
        c=sqlite3.connect(':memory:'); c.row_factory=sqlite3.Row
        c.execute(f'create table {table} (league,event_id,player,market,selection,line,price,fetched_at,{col})')
        for q in pair():
            c.execute(f'insert into {table} values (?,?,?,?,?,?,?,?,?)',tuple(q[k] for k in ('league','event_id','player','market','selection','line','price','fetched_at','book')))
        c.execute('PRAGMA query_only=ON');conns.append(c)
    assert anchor(b.QuoteIndex.from_connections(*conns,['e']))['line']==9.5
    assert anchor(b.QuoteIndex.from_connections(*conns,[])) is None


def accept_registry(rows, now=None):
    """Stand in for the shared selected-policy registry (fail-closed since 0b54e9545, Nov 5:
    zero operational certificates means every row is rejected). These tests exercise the
    Book-NB gate and report columns, not registry certification."""
    return list(rows), []


def test_optional_gate_does_not_change_incumbent_model(monkeypatch):
    r=dict(player='P',event_id='e',model=.95,yes_ask=.90,book_nb=.79,flags=[])
    monkeypatch.setattr(daily_plan,'registry_review',accept_registry)
    monkeypatch.delenv('BOOK_FLOOR_GATE',raising=False)
    assert daily_plan.eligible(r)
    monkeypatch.setenv('BOOK_FLOOR_GATE','1')
    assert not daily_plan.eligible(r)
    assert daily_plan.eligible(dict(r,book_nb=.8))
    assert daily_plan.eligible(dict(r,book_nb=None))
    assert r['model']==.95


def test_best20_propagates_report_and_optional_gate(tmp_path,monkeypatch):
    now=datetime(2026,10,29,20,tzinfo=timezone.utc)
    r=dict(player='P',event_id='e',league='nba',stat='points',k=10,ticker='T',game='A@B',strike='10+ Points',
           fetched_at=now.isoformat(),start_utc='2026-10-29T23:00:00Z',model=.95,yes_ask=.9,book_nb=.79,
           book_nb_anchor={'line':20.5},book_nb_provenance='B1')
    (tmp_path/'research/plans').mkdir(parents=True)
    (tmp_path/'research/plans/plan_2026-10-29.json').write_text(json.dumps({'list_a_soft':[r]}))
    monkeypatch.setattr(best20,'ROOT',tmp_path)
    monkeypatch.delenv('BOOK_FLOOR_GATE',raising=False)
    rows=best20.kalshi_rows('2026-10-29',now)
    assert rows[0]['book_nb']==.79 and rows[0]['model_prob']==.95
    assert rows[0]['book_nb_anchor']=={'line':20.5}
    monkeypatch.setenv('BOOK_FLOOR_GATE','1')
    assert best20.kalshi_rows('2026-10-29',now)==[]


def test_latest_integer_line_does_not_resurrect_older_half_line():
    assert anchor(b.QuoteIndex(pair(line=2.5)+pair(line=3,time='2026-10-29T21:00:00Z'))) is None


def test_best20_renders_report_column_with_no_ranking_change(monkeypatch):
    row=dict(league='nba',market='PROP:player_points',selection='over',venue='Kalshi',model_prob=.95,cal_p=.95,
             event_id='e',player='P',start_utc='2026-10-30T00:00:00+00:00',_notes=[],book_nb=.77,
             venue_price=.9,strike='10+ Points',price_text='Kalshi 90¢')
    monkeypatch.setattr(best20,'history',lambda c: [])
    monkeypatch.setattr(best20,'dabble_rows',lambda c,d,n: [])
    monkeypatch.setattr(best20,'kalshi_rows',lambda d,n: [dict(row)])
    monkeypatch.setattr(best20,'registry_review',accept_registry)
    data=best20.build(None,'2026-10-29',include_kalshi=True,board_check=False)
    output=best20.render(data)
    assert 'Book-NB %' in output and 'Pre-blend %' in output and '| 95.0 | 95.0 | 77.0 | 95.0 |' in output
    assert data['rows'][0]['honest_prob']==.95


def test_validation_vector_prices_match_runtime_and_cluster_bootstrap():
    import importlib.util
    from pathlib import Path
    import numpy as np
    path=Path(__file__).resolve().parents[1]/'research/loop_runs/build_2026-10-29/b1_validate.py'
    spec=importlib.util.spec_from_file_location('b1_validation_test',path)
    runner=importlib.util.module_from_spec(spec);spec.loader.exec_module(runner)
    rr=[dict(line=10.5,market_p=.46,k=3),dict(line=4.5,market_p=.54,k=2)]
    assert runner.predict(rr,8)==pytest.approx([b.book_floor_prob(r['line'],r['market_p'],r['k'],'points','nba') for r in rr],abs=1e-9)
    # Within-game row duplication must not create additional independent clusters.
    assert runner.bootstrap(np.array([.1,.1]),['same','same']) is None
    ci=runner.bootstrap(np.array([.1,.1,.3,.3]),['a','a','b','b'])
    assert ci==pytest.approx([.1,.3])


@pytest.mark.parametrize('date,book,flag,want,src', [
    ('2026-10-29', .80, None, .96, 'model'),                       # frozen Oct 29 slate: incumbent
    ('2026-10-30', .80, None, .88, 'blend50(model,book_nb)'),      # promoted default-on
    ('2026-11-15', .80, None, .88, 'blend50(model,book_nb)'),
    ('2026-10-30', None, None, .96, 'model (no book line)'),       # fallback to raw model
    ('2026-10-30', float('nan'), None, .96, 'model (no book line)'),
    ('2026-10-30', .80, '0', .96, 'model'),                        # kill switch
    ('2026-10-29', .80, '1', .88, 'blend50(model,book_nb)'),       # forced on
])
def test_promoted_blend_date_gate_fallback_and_switch(monkeypatch, date, book, flag, want, src):
    monkeypatch.delenv('BOOK_FLOOR_BLEND', raising=False)
    if flag is not None: monkeypatch.setenv('BOOK_FLOOR_BLEND', flag)
    p, s = b.blended(.96, book, date)
    assert p == pytest.approx(want) and s == src


def test_best20_keeps_pre_blend_and_book_columns(tmp_path, monkeypatch):
    now=datetime(2026,10,30,20,tzinfo=timezone.utc)
    r=dict(player='P',event_id='e',league='nba',stat='points',k=10,ticker='T',game='A@B',strike='10+ Points',
           fetched_at=now.isoformat(),start_utc='2026-10-30T23:00:00Z',model=.88,model_incumbent=.96,
           model_source='blend50(model,book_nb)',model_raw=.97,yes_ask=.9,book_nb=.80)
    (tmp_path/'research/plans').mkdir(parents=True)
    (tmp_path/'research/plans/plan_2026-10-30.json').write_text(json.dumps({'list_a_soft':[r]}))
    monkeypatch.setattr(best20,'ROOT',tmp_path)
    monkeypatch.delenv('BOOK_FLOOR_GATE',raising=False)
    row=best20.kalshi_rows('2026-10-30',now)[0]
    assert row['model_prob']==.88 and row['cal_p']==.88
    assert row['model_incumbent']==.96 and row['book_nb']==.80 and row['raw_model_prob']==.97
    assert row['model_source']=='blend50(model,book_nb)'


def test_alt50_markdown_shows_blend_inputs():
    import alt50
    row=dict(rank=1,league='nba',who='P',strike='10+ Points',game='A @ B',start_pt='4:00 PM PT',hit_prob=.88,
             model_incumbent=.96,book_nb=.80,yes_ask=85,implied=.85,gap=.03,flags=[],kalshi_ticker='T')
    md=alt50.to_md(dict(sport='nba',date='2026-10-30',as_of='x',verification={},rules={},rows=[row]))
    assert '| Model % | Pre-blend % | Book-NB % |' in md and '| 88.0% | 96.0% | 80.0% |' in md
    md=alt50.to_md(dict(sport='nba',date='2026-10-30',as_of='x',verification={},rules={},rows=[dict(row,book_nb=None,model_incumbent=.88)]))
    assert '| 88.0% | 88.0% | — |' in md


# MR-37 role-points cut (kill switch NBA_ROLE_PTS_CUT=0)
def test_role_points_cut_applies_only_to_role_nba_points_ge_80(monkeypatch):
    monkeypatch.delenv('NBA_ROLE_PTS_CUT', raising=False)
    a = dict(line=11.5)
    p, ok = b.role_points_cut('nba', 'points', .90, a)
    assert ok and p == pytest.approx(.90 + b.ROLE_PTS_CUT) and b.ROLE_PTS_CUT < 0
    assert b.role_points_cut('nba', 'points', .90, dict(line=15.5)) == (.90, False)      # star
    assert b.role_points_cut('nba', 'points', .90, dict(line=14.5))[1] is True
    assert b.role_points_cut('nba', 'points', .799, a) == (.799, False)                  # below .80
    assert b.role_points_cut('nba', 'rebounds', .90, a) == (.90, False)
    assert b.role_points_cut('nhl', 'points', .90, a) == (.90, False)
    assert b.role_points_cut('nba', 'points', None, a) == (None, False)
    assert b.role_points_cut('nba', 'points', .90, None) == (.90, False)
    assert b.role_points_cut('nba', 'PROP:player_points', .81, a)[1] is True


def test_role_points_cut_kill_switch_and_bounds(monkeypatch):
    monkeypatch.setenv('NBA_ROLE_PTS_CUT', '0')
    assert b.role_points_cut('nba', 'points', .90, dict(line=9.5)) == (.90, False)
    monkeypatch.delenv('NBA_ROLE_PTS_CUT')
    assert 0 <= b.role_points_cut('nba', 'points', 1.0, dict(line=9.5))[0] <= 1


def test_role_points_cut_moves_blend_by_half_and_keeps_pre_fix(monkeypatch):
    monkeypatch.delenv('NBA_ROLE_PTS_CUT', raising=False); monkeypatch.setenv('BOOK_FLOOR_BLEND', '1')
    cut, ok = b.role_points_cut('nba', 'points', .90, dict(line=9.5))
    pre, _ = b.blended(.88, .90, '2026-12-09'); post, _ = b.blended(.88, cut, '2026-12-09')
    assert ok and post - pre == pytest.approx(b.BLEND_WEIGHT * b.ROLE_PTS_CUT)
