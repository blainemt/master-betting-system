from datetime import datetime, timezone
import json

import pytest

from research.early_season_spreads.run import analyze, bh, quote
from research.early_season_spreads.paper import connect, freeze, grade, export


def event(state='pre', final=False):
    return dict(id='g',date='2026-10-22T23:00:00Z',season=dict(year=2027,type=2),
                status=dict(type=dict(state=state,completed=final)),competitions=[dict(competitors=[
                dict(homeAway='home',score='105',team=dict(abbreviation='H')),
                dict(homeAway='away',score='100',team=dict(abbreviation='A'))])])


def test_sign_and_named_open_close():
    q=quote([dict(provider=dict(id='1'),spread=8,homeTeamOdds=dict(favorite=True))])
    assert q['handicap']==-8
    q=quote([dict(pointSpread=dict(home=dict(open=dict(line='-6.5'),close=dict(line='-8'))))])
    assert (q['handicap'],q['opening'])==(-8,-6.5)
    assert quote([dict(spread=8)]) is None


def test_freezer_clock_boundary_retro_and_immutable_grade(tmp_path):
    c=connect(tmp_path/'paper.sqlite')
    q=dict(handicap=-5,opening=None,book='1',closing_status='historical_current_proxy')
    freeze(c,event(),q,'2026-10-22T22:59:59Z','ESPN',True)
    freeze(c,event(),q,'2026-10-22T23:00:00Z','ESPN',True)
    freeze(c,event('in'),q,'2026-10-22T22:59:58Z','ESPN',True)
    freeze(c,event(),q,'2026-10-22T22:59:57Z','ESPN',True,force_retro=True)
    assert [r[0] for r in c.execute('SELECT timing FROM observations ORDER BY id')]==['pregame']+['retro/post_start']*3
    grade(c,event('post',True),'2026-10-23T02:00:00Z')
    grade(c,event('post',True),'2026-10-23T03:00:00Z')
    assert c.execute('SELECT count(*) FROM grades').fetchone()[0]==4
    assert {r[0] for r in c.execute('SELECT home_cover FROM grades')}=={'push'}
    result=export(c,tmp_path/'out.json')
    assert result['forward_first_entries']==1
    assert result['forward_grades']==dict(win=0,loss=0,push=1)


def test_pushes_sign_big_favorite_and_global_bh():
    # Home -8 winning by 8 pushes, by 10 favorite covers; away -8
    # winning by 10 also covers. Pick'em is home-only, not favorite.
    rows=[dict(season=2025,early=early,margin=m,handicap=h,opening=None)
          for early in (True,False) for m,h in [(8,-8),(10,-8),(-10,8),(1,0)]]
    result=analyze(rows)
    d=result['descriptive']['pooled']['early']
    assert d['pushes']==1 and d['n']==4
    assert d['favorite']['n']==2 and d['favorite']['wins']==2
    assert d['home']['n']==3 and d['home']['wins']==2
    assert d['big_favorite']['n']==2
    tests=[dict(p=p,q=None,survived=False) for p in (.01,.04,.2,None)]
    assert bh(tests)==3
    assert [t['q'] for t in tests]==[.03,.06,pytest.approx(.2),None]


def test_scheduler_hook_is_paper_only_and_isolates_feed_errors(monkeypatch):
    import pregame_freeze
    from research.early_season_spreads import paper
    calls=[]
    monkeypatch.setattr(paper,'run',lambda **kw:calls.append(kw))
    pregame_freeze.freeze_early_season_spreads(object())
    assert calls==[dict(days=2,throttle=True)]
    def fail(**kw):raise RuntimeError('feed unavailable')
    monkeypatch.setattr(paper,'run',fail)
    pregame_freeze.freeze_early_season_spreads(object())


def test_live_spreads_are_not_graded_as_closes(tmp_path):
    c=connect(tmp_path/'live.sqlite')
    q=dict(handicap=-44.5,opening=None,book='1',closing_status='live_not_close')
    freeze(c,event('in'),q,'2026-10-23T00:00:00Z','ESPN',True)
    grade(c,event('post',True),'2026-10-23T02:00:00Z')
    assert c.execute('SELECT count(*) FROM grades').fetchone()[0]==0


def test_allstar_and_cup_final_are_not_regular_season():
    from research.early_season_spreads.run import regular_event
    e=event()
    c=e['competitions'][0]
    c['type']=dict(abbreviation='STD')
    for n,t in enumerate(c['competitors'],1):t['team']['id']=str(n)
    assert regular_event(e)
    c['type']['abbreviation']='CC'
    assert not regular_event(e)
    c['type']['abbreviation']='STD';c['competitors'][0]['team']['id']='999'
    assert not regular_event(e)


def test_labeled_close_preferred_over_priority_zero_live_quote():
    live=dict(provider=dict(id='200',priority=0),spread=-44.5,homeTeamOdds=dict(favorite=True))
    close=dict(provider=dict(id='100',priority=1),homeTeamOdds=dict(close=dict(pointSpread=dict(american='-10.5')),open=dict(pointSpread=dict(american='-8.5'))))
    q=quote([live,close])
    assert (q['handicap'],q['opening'],q['book'])==(-10.5,-8.5,'100')


def test_espn_2023_price_in_close_pointspread_is_rejected():
    q=quote([dict(provider=dict(id='100'),homeTeamOdds=dict(
        close=dict(pointSpread=dict(american='-110')),
        current=dict(pointSpread=dict(american='-2.5'))))])
    assert q['handicap']==-2.5
    assert q['closing_status']=='historical_current_proxy'
