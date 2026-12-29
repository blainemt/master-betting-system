import copy
import pytest
from engine.matchup.nhl_O2_features import State,XG,extract,shots,multiplier,NAMES,ptday

def game(day='2026-10-20',gid=1):
    return dict(id=gid,startTimeUTC=day+'T23:00:00Z',homeTeam=dict(id=1,abbrev='COL',sog=30),awayTeam=dict(id=2,abbrev='UTA',sog=25),rosterSpots=[dict(playerId=10,teamId=1,positionCode='C'),dict(playerId=20,teamId=2,positionCode='D')],playerByGameStats={s:dict(forwards=[dict(playerId=10 if s=='homeTeam' else 20,toi='18:00',goals=1,assists=1)],defense=[],goalies=[dict(playerId=100 if s=='homeTeam' else 200,starter=True)]) for s in ('homeTeam','awayTeam')},plays=[])

def play(typ='shot-on-goal',pid=10,g=200,x=80,y=5,t='1:00',code='1551',**extra):
    d=dict(shootingPlayerId=pid,goalieInNetId=g,xCoord=x,yCoord=y,zoneCode='O',eventOwnerTeamId=1,shotType='wrist',**extra)
    if typ=='goal':d['scoringPlayerId']=d.pop('shootingPlayerId')
    return dict(typeDescKey=typ,periodDescriptor=dict(number=1,periodType='REG'),timeInPeriod=t,situationCode=code,details=d)

def test_xg_fit_embargo_and_so_empty_net_exclusion():
    d=game('2025-01-01');d['plays']=[play(),play('goal',t='1:02'),play(g=0,t='1:04'),dict(play(),periodDescriptor=dict(number=5,periodType='SO'))]
    x=XG();x.fit_game(d);assert x.total==[1,2]
    assert len(list(shots(d)))==2
    assert list(shots(d))[1]['key'][-1]==1
    with pytest.raises(ValueError):x.fit_game(game('2026-01-01'))
    assert x.max_date=='2025-01-01'

def test_null_details_and_coordinate_missing_excluded():
    d=game();d['plays']=[dict(typeDescKey='penalty',details=None),play()];del d['plays'][1]['details']['xCoord']
    assert extract(d,XG())['players']==[]

def test_all_flags_off_and_forced_bounded(monkeypatch):
    f={n:100 for n in NAMES}
    for n in NAMES:
        monkeypatch.delenv('NHL_MATCHUP_O2_'+n.upper(),raising=False)
        assert multiplier(f,n)==1
        assert multiplier(f,n,force=True)==1.15

def test_future_and_same_day_mutation_invariance():
    s=State();x=XG();d=game();d['plays']=[play(),play('goal',t='1:02')]
    s.add_box(d);s.add_pbp(extract(d,x));before=s.features(10,'F','COL','UTA',True,'2026-10-22')
    for day in ('2026-10-22','2026-10-23'):
        future=game(day);future['plays']=[play('goal')]*99
        s.add_box(future);s.add_pbp(extract(future,x))
    after=s.features(10,'F','COL','UTA',True,'2026-10-22')
    assert before==after
    assert before['asof']<'2026-10-22'

def test_oracle_identity_never_changes_projected_features():
    s=State();d=game();s.add_box(d);s.add_pbp(extract(d,XG()))
    a=s.features(10,'F','COL','UTA',True,'2026-10-22',oracle=999)
    b=s.features(10,'F','COL','UTA',True,'2026-10-22',oracle=200)
    assert a['projected_goalies']=={200:1.}
    assert not a['known_starter']
    for n in NAMES:
        if not n.startswith('oracle'):assert a[n]==b[n]

def test_penalty_team_attribution_and_pp_direction():
    d=game();p=play(code='1451');p['details']['eventOwnerTeamId']=2
    d['plays']=[p,dict(typeDescKey='penalty',details=dict(eventOwnerTeamId=2,typeCode='MIN',duration=2)),play('goal',code='1451',t='2:00')]
    r=extract(d,XG());assert r['teams']['COL']['ppshots']==2
    assert r['teams']['UTA']['taken']==1 and r['teams']['COL']['drawn']==1
    assert r['teams']['UTA']['pkgoals']==1

def test_cold_neutral_quality_features():
    f=State().features(99,'F','COL','UTA',True,'2026-10-22')
    for n in NAMES:assert f[n]==pytest.approx(1)

def test_pt_date_utc_boundary():
    d=game();d['startTimeUTC']='2026-10-22T02:00:00Z'
    assert ptday(d)=='2026-10-21'

def test_official_box_sv_used_and_prior_goalie_only():
    s=State();d=game();d['playerByGameStats']['awayTeam']['goalies'][0].update(saves=15,shotsAgainst=20)
    s.add_box(d)
    f=s.features(10,'F','COL','UTA',True,'2026-10-22')
    assert f['goalie_sv']>1
    # Missing PBP quality history stays neutral separately from official SV.
    assert f['goalie_xg']==1

def test_future_position_change_cannot_change_prior_league_quality():
    s=State();d=game();d['plays']=[play()];s.add_pbp(extract(d,XG()))
    before=s.features(10,'F','COL','UTA',True,'2026-10-22')
    row=extract(game('2026-10-23'),XG());row['players']=[dict(pid=10,pos='D',shots=999,xg=900,goals=900,ppshots=900)]
    s.add_pbp(row)
    assert before==s.features(10,'F','COL','UTA',True,'2026-10-22')

def test_blocks_credit_blocker_not_event_owner():
    d=game();d['plays']=[dict(typeDescKey='blocked-shot',details=dict(eventOwnerTeamId=1,shootingPlayerId=10,blockingPlayerId=20))]
    r=extract(d,XG());assert r['teams']['UTA']['blocks']==1
    assert r['teams'].get('COL',{}).get('blocks',0)==0

def test_confirmed_receipt_timestamp_gate():
    from engine.matchup.nhl_O2_features import confirmed_starter
    r=dict(event_id='1',team='COL',market='starting_goalie',status='confirmed',pregame=True,receipt_sha256='a',fetched_at='2026-10-30T22:00:00Z',start_utc='2026-10-31T01:00:00Z',player='Goalie')
    selected=confirmed_starter([r],'1','COL','2026-10-30T23:00:00Z',r['start_utc'])
    assert selected and selected['identity_join_required'] and selected['native_player_id'] is None
    for change in [dict(status='projected'),dict(fetched_at='2026-10-31T00:00:00Z'),dict(receipt_sha256=None),dict(start_utc='2026-11-01T01:00:00Z')]:
        assert confirmed_starter([dict(r,**change)],'1','COL','2026-10-30T23:00:00Z',r['start_utc']) is None
    assert confirmed_starter([r],'1','COL',r['start_utc'],r['start_utc']) is None

def test_crew_prior_only_and_default_off(monkeypatch):
    from engine.matchup.nhl_O2_referees import CrewState,crew_multiplier
    s=CrewState();s.add('2026-10-20',['COL','UTA'],{'COL':5,'UTA':4},['A','B'])
    before=s.feature(['A','B'],'2026-10-22');s.add('2026-10-22',['COL','UTA'],{'COL':99,'UTA':99},['A','B'])
    assert s.feature(['A','B'],'2026-10-22')==before
    assert not before['assignment_certified']
    monkeypatch.delenv('NHL_MATCHUP_O2_REFEREE_POINTS',raising=False)
    assert crew_multiplier(before,.5,'points')==1
    assert crew_multiplier(before,.5,'points',force=True)>1

def test_rink_counts_off(monkeypatch):
    from engine.matchup.nhl_O2_features import rink_count_multiplier
    for stat in ('sog','hits','blocks'):
        monkeypatch.delenv('NHL_MATCHUP_O2_RINK_COUNT_'+stat.upper(),raising=False)
        assert rink_count_multiplier(2,stat)==1
        assert 1<rink_count_multiplier(2,stat,True)<=1.15
