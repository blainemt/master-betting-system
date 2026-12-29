import json
from scripts import grade_plan as g


def espn(final=True, dnp=False):
    return {'header':{'competitions':[{'status':{'type':{'completed':final}}}]},
            'boxscore':{'players':[{'statistics':[{'labels':['PTS','REB','3PT'], 'athletes':[
                {'athlete':{'displayName':'Test Player'},'didNotPlay':dnp,'stats':['10','0','2-4']}]}]}]}}


def test_espn_fixture_final_live_dnp_and_zero():
    leg=dict(player='Test Player',league='nba',stat='points',floor=10)
    assert g.box_outcome(leg,espn())==(10,'win')
    assert g.box_outcome(leg,espn(False)) is None
    assert g.box_outcome(leg,espn(dnp=True))==(None,'void')
    assert g.box_outcome(dict(leg,stat='rebounds',floor=2),espn())==(0,'loss')
    assert g.box_outcome(dict(leg,stat='threes',floor=2),espn())==(2,'win')
    assert g.box_outcome(dict(leg,player='Missing'),espn()) is None


def test_nhl_and_nfl_fixtures():
    box={'gameState':'OFF','playerByGameStats':{'homeTeam':{'forwards':[
        {'name':{'default':'Test Player'},'sog':2,'goals':1,'assists':0,'toi':'12:01'}]}}}
    leg=dict(player='Test Player',league='nhl',stat='shots_on_goal',floor=2)
    assert g.box_outcome(leg,box)==(2,'win')
    box['_explicit_scratches']=['Scratched Player']
    assert g.box_outcome(dict(leg,player='Scratched Player'),box)==(None,'void')
    box['gameState']='LIVE'
    assert g.box_outcome(leg,box) is None
    box=espn(); group=box['boxscore']['players'][0]['statistics'][0]
    group.update(name='receiving',labels=['REC','YDS']);group['athletes'][0]['stats']=['2','18']
    assert g.box_outcome(dict(leg,league='nfl',stat='receptions'),box)==(2,'win')
    assert g.box_outcome(dict(leg,league='nfl',stat='rush_yds'),box) is None


def test_plan_dedup_and_rerun(tmp_path):
    leg=dict(player='Test Player',league='nba',stat='points',k=10,strike='10+ Points',
             ticker='T',event_id='1',model=.95,model_raw=.94,yes_ask=.9,floor_eligible=True,flags=[])
    plan=dict(list_a_soft=[leg],combo={'legs':[leg]})
    path=tmp_path/'research/plans/plan_2026-10-29.json';path.parent.mkdir(parents=True);path.write_text(json.dumps(plan))
    calls=[]
    def fetch(url,path):
        calls.append(url);return espn()
    first=g.run('2026-10-29',tmp_path,fetch)
    second=g.run('2026-10-29',tmp_path,fetch)
    assert first==second and len(first)==1
    assert first[0]['stack_membership']==['list_a_soft','combo']
    assert first[0]['model_raw']==.94
    assert g.run('2026-10-30',tmp_path,fetch)==first


def test_backfill_preserves_all_executed_observations():
    rows=g.real_backfill(g.ROOT,'2026-10-28')
    assert len(rows)==104 and len({r['ticker'] for r in rows})==93
    assert all(r['source']=='real_stack' for r in rows)
