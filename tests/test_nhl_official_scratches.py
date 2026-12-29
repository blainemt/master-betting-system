"""Synthetic contract fixtures, not observed live NHL confirmation receipts."""
import copy
import json
from datetime import datetime, timezone

import pytest
from recorder.nhl_scratches import explicit_scratches
from recorder.sources import Sources
from recorder.storage import connect

NOW = datetime(2026, 10, 28, 22, 58, tzinfo=timezone.utc)
EVENT = dict(league='nhl', event_id='espn-1', home='Boston', away='New York',
             home_abbr='BOS', away_abbr='NYR', start_utc='2026-10-28T23:00:00Z')
GAME = dict(id=7, startTimeUTC=EVENT['start_utc'], homeTeam=dict(id=1, abbrev='BOS'),
            awayTeam=dict(id=2, abbrev='NYR'))


def payloads():
    landing = dict(GAME, gameState='PRE', summary={'gameInfo':{'homeTeam':{'scratches':[{'id':10}]}}})
    roster = dict(GAME, gameState='PRE', rosterSpots=[dict(playerId=10, teamId=1,
                  positionCode='C', firstName={'default':'Named'}, lastName={'default':'Skater'})])
    return copy.deepcopy((landing, roster))


def parse(landing, roster, event=EVENT, stamp=NOW.isoformat()):
    return explicit_scratches(landing, roster, GAME, event, NOW, stamp)


def test_only_explicit_out_never_roster_in():
    landing, roster = payloads()
    assert parse(landing, roster) == [dict(event_id='espn-1', team='Boston',
        player='Named Skater', starter=0, status='confirmed')]
    landing['summary'] = {}
    assert parse(landing, roster) == []


@pytest.mark.parametrize('mutation', ['goalie','wrong_team','duplicate_id','no_name','no_id',
                                      'wrong_game','live','wrong_response_team','late','wrong_event'])
def test_fail_closed(mutation):
    landing, roster = payloads()
    player = roster['rosterSpots'][0]
    event, stamp = EVENT, NOW.isoformat()
    if mutation == 'goalie':player['positionCode']='G'
    if mutation == 'wrong_team':player['teamId']=2
    if mutation == 'duplicate_id':roster['rosterSpots'].append(dict(player))
    if mutation == 'no_name':player.pop('firstName')
    if mutation == 'no_id':player.pop('playerId')
    if mutation == 'wrong_game':landing['id']=8
    if mutation == 'live':roster['gameState']='LIVE'
    if mutation == 'wrong_response_team':landing['homeTeam']['id']=3
    if mutation == 'late':stamp=EVENT['start_utc']
    if mutation == 'wrong_event':event=dict(EVENT,away_abbr='TOR')
    assert parse(landing,roster,event,stamp) == []


class Client:
    def __init__(self):self.urls=[]
    def get(self,url):
        self.urls.append(url)
        if 'rotowire' in url:raise RuntimeError('fixture unavailable')
        if '/schedule/' in url:
            return json.dumps({'gameWeek':[{'date':'2026-10-28','games':[GAME]}]}).encode()
        landing, roster = payloads()
        return json.dumps(landing if url.endswith('/landing') else roster).encode()


def test_capture_path_independent_of_rotowire_and_raw_receipts():
    c=connect(':memory:')
    assert Sources(c,Client(),NOW,'T-3m').nhl_published_lines([EVENT]) == 1
    assert tuple(c.execute('SELECT source,status,starter FROM lineup_snapshot').fetchone()) == (
        'NHL official scratches','confirmed',0)
    assert c.execute('SELECT count(*) FROM raw_blob').fetchone()[0] == 3
    c.close()


def test_ambiguous_event_never_requests_gamecenter():
    c=connect(':memory:');client=Client()
    assert Sources(c,client,NOW,'T-3m').nhl_official_scratches([EVENT,dict(EVENT,event_id='other')]) == 0
    assert len(client.urls)==1
    c.close()


def test_official_out_cannot_admit_ticket():
    from engine.parlay_rules import admit, confirmed_nhl_participation
    c=connect(':memory:')
    Sources(c,Client(),NOW,'T-3m').nhl_published_lines([EVENT])
    ticket=dict(EVENT, player='Named Skater', market='PROP:player_points',
                shown_at='2026-10-28T22:59:00Z',p_model=.92,ask=.88)
    assert confirmed_nhl_participation(ticket,c) is False
    assert not admit(dict(ticket,in_lineup=False,pregame_starter=False))[0]
    assert confirmed_nhl_participation(dict(ticket,player='Unlisted'),c) is None
    c.close()
