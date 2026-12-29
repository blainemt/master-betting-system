from engine.matchup.nhl_o_features import MatchupState,multiplier,FLAGS,implied_total

def record(day='2026-10-20',sog=3):
    return dict(date=day,pid=1,pos='F',opp='BOS',toi=16,sog=sog,points=1,goals=1)

def test_strict_date_and_current_outcome_invariance():
    a=MatchupState();a.update([record()]);before=a.features(1,'F','BOS','2026-10-21')
    a.update([record('2026-10-21',99),record('2026-10-22',200)])
    assert a.features(1,'F','BOS','2026-10-21')==before
    assert before['asof']<'2026-10-21'

def test_all_flags_default_off(monkeypatch):
    for name,flag in FLAGS.items():
        monkeypatch.delenv(flag,raising=False)
        assert multiplier({name:2},name)==1
        monkeypatch.setenv(flag,'1')
        assert 1<multiplier({name:2},name)<=1.15

def test_home_sign_and_symmetry():
    assert implied_total(6,-1,True)==3.5
    assert implied_total(6,-1,False)==2.5

def test_prior_and_home_last_change():
    f=MatchupState().features(1,'D','BOS','2026-10-21')
    assert f['position_shots']==1
    assert multiplier(dict(last_change=2),'last_change',home=True,force=True)==1

def test_pbp_shooter_identity_coordinates_and_pp():
    from engine.matchup.nhl_o_pbp import extract
    d=dict(homeTeam=dict(id=1,abbrev='BOS'),awayTeam=dict(id=2,abbrev='NYR'),rosterSpots=[dict(playerId=10,teamId=1,positionCode='D')],plays=[dict(typeDescKey='goal',situationCode='1451',details=dict(scoringPlayerId=10,xCoord=80,yCoord=10,eventOwnerTeamId=2))])
    r=extract(d)[0]
    assert r['opp']=='NYR' and r['target']==r['slot']==r['pp']==1

def test_pbp_strict_cut_and_default_flags(monkeypatch):
    from engine.matchup.nhl_o_pbp import PBPState,multiplier,NAMES
    s=PBPState();before=s.features(1,'F','BOS','2026-10-21')
    s.add('2026-10-21',[dict(pid=1,pos='F',opp='BOS',attempts=99,target=99,located=99,slot=99,pp=99)])
    assert before==s.features(1,'F','BOS','2026-10-21')
    for name in NAMES:
        monkeypatch.delenv('NHL_MATCHUP_O_'+name.upper(),raising=False)
        assert multiplier({name:2},name)==1

def test_missing_quote_must_remain_none_in_replay():
    # JSON null becomes NaN in pandas: preserve the no-market tail path.
    import math
    from engine import tail_runtime
    from engine.matchup.nhl_o_pbp import market_quote
    assert market_quote(float('nan')) is None
    assert market_quote(None) is None
    assert market_quote(.6)==.6
    assert math.isclose(tail_runtime.adjust('nhl','player_shots_on_goal','over',.7,market_quote(float('nan')))['prob'],tail_runtime.adjust('nhl','player_shots_on_goal','over',.7,None)['prob'])

def test_shootout_is_not_official_shot_volume():
    from engine.matchup.nhl_o_pbp import extract
    d=dict(homeTeam=dict(id=1,abbrev='BOS'),awayTeam=dict(id=2,abbrev='NYR'),rosterSpots=[dict(playerId=10,teamId=1,positionCode='D')],plays=[dict(typeDescKey='goal',periodDescriptor=dict(periodType='SO'),details=dict(scoringPlayerId=10))])
    assert extract(d)==[]
