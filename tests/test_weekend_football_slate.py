import importlib.util
import json
from datetime import date, datetime, timezone
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('weekend_s',ROOT/'scripts/weekend_football_slate.py')
s=importlib.util.module_from_spec(spec);spec.loader.exec_module(s)


def test_weekend_dates():
    assert s.weekend(date(2026,10,30))==('2026-10-31',['2026-11-01','2026-11-02'])
    assert s.weekend(date(2026,10,31))[0]=='2026-10-31'
    assert s.weekend(date(2026,11,1))[0]=='2026-11-07'


def test_exact_line_and_push_abstention():
    assert s.probability({'pmf':[.2,.3,.5]},.5)==.8
    assert s.probability({'pmf':[.2,.3,.5]},1) is None
    assert s.probability({'pmf':[1.2,-.2]},.5) is None


def test_immutable_report(tmp_path):
    doc=dict(eligible=[],research=[],counts={},notes=[])
    a=s.write_report(doc,'2026-10-31',tmp_path)
    original=a[0].read_bytes()
    b=s.write_report(doc,'2026-10-31',tmp_path)
    assert a!=b and a[0].read_bytes()==original
    assert '_v2' in b[0].name


def test_missing_gate_fails_closed(tmp_path):
    with patch.object(s,'RUN',tmp_path): assert not s.gate('cfb','player_receptions','glm')


def test_cache_never_redownloads(tmp_path):
    from feeds.football_boards import Cache
    from io import BytesIO
    cache=Cache(tmp_path,'fixed')
    with patch('urllib.request.urlopen',return_value=BytesIO(b'{"ok":true}')) as get:
        assert cache.get('https://example.com')['data']=={'ok':True}
        cache.get('https://example.com')
        assert get.call_count==1


def test_no_saturday_nfl_is_not_error(tmp_path,capsys):
    game=dict(league='cfb',date='2026-10-31',event_id='1')
    with patch.object(s,'refresh',return_value=([game],[])), patch.object(s,'prediction',return_value={}), patch.object(s,'dabble',return_value=[]), patch.object(s,'kalshi',return_value=[]), patch.object(s,'write_report',return_value=(ROOT/'data/lists/mock.json',ROOT/'data/lists/mock.md')):
        assert s.main(['--cfb-date','2026-10-31','--nfl-dates','2026-11-01','2026-11-02','--dry-run'])==0
    assert '"eligible": 0' in capsys.readouterr().out


def test_invalid_date():
    assert s.main(['--cfb-date','invalid'])==5


def test_saturday_wrapper_delegates_and_explicit_date_preserves_legacy():
    import sys
    sys.path.insert(0,str(ROOT/'scripts'))
    import saturday_nfl_slate as wrapper
    import weekend_football_slate as weekend_module
    saturday=datetime(2026,10,31,10,tzinfo=s.PT)
    with patch.object(wrapper,'datetime') as clock, patch.object(weekend_module,'main',return_value=0) as build, patch.object(wrapper,'frozen_main',return_value=3) as legacy:
        clock.now.return_value=saturday
        assert wrapper.main(['--dry-run'])==0
        build.assert_called_once_with(['--dry-run'])
        assert wrapper.main(['--date','2026-11-01'])==3
        legacy.assert_called_once_with(['--date','2026-11-01'],nfl=True)


def test_no_same_event_conflicts():
    rows=[dict(eligible=True,event_id='one',player='A',market='player_receptions'),dict(eligible=True,event_id='one',player='B',market='player_pass_yds')]
    assert len(s.admit(rows))==1
    assert not rows[1]['eligible']


def test_new_prediction_is_fresh(tmp_path):
    root=tmp_path
    path=root/'data/predictions/nfl_2026-11-01.json'
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(dict(generated=datetime.now(timezone.utc).isoformat(),league='nfl',date='2026-11-01',players={'a':{}})))
    with patch.object(s,'ROOT',root):
        assert s.prediction('nfl','2026-11-01',datetime(2026,1,1,tzinfo=timezone.utc),[])['players']=={'a':{}}


def test_integer_strike_no_probability_in_saved_quote():
    from engine.injury_gate import Evidence
    now=datetime.now(timezone.utc)
    q=dict(event_id='x',league='nfl',start_utc='2026-11-01T18:00:00Z',market='PROP:player_receptions',selection='over',line=4,price=-110,player='A',fetched_at=now.isoformat())
    p={('nfl','2026-11-01'):dict(players={'a':dict(event_id='x',team='NYG',markets={'player_receptions':dict(pmf=[.1]*10,family='glm')})})}
    rows=s.dk_calls([q],p,Evidence(now=now),now)
    assert rows[0]['model'] is None and not rows[0]['eligible']
    assert abs(rows[0]['break_even']-110/210)<1e-9


def test_bad_gate_json_fails_closed(tmp_path):
    (tmp_path/'N_GATE.json').write_text('{partial')
    with patch.object(s,'RUN',tmp_path): assert not s.gate('nfl','player_receptions','glm')


def test_espn_game_line_semantics():
    now=datetime.now(timezone.utc)
    games=[dict(event_id='x',league='nfl',start_utc='2026-11-01T18:00:00Z',fetched_at=now.isoformat(),odds=[dict(provider={'name':'DraftKings'},moneyline={'home':{'close':{'odds':'-170'}}},pointSpread={'home':{'close':{'line':'-3.5','odds':'-110'}}},total={'over':{'close':{'line':'o46.5','odds':'-105'}}})])]
    q=s.espn_quotes(games,now)
    assert [(r['market'],r['line'],r['price']) for r in q]==[('ML',None,-170),('SPREAD',-3.5,-110),('TOTAL',46.5,-105)]
    assert all(r['source']=='espn_public_odds' for r in q)


def test_game_contract_never_copies_market_probability():
    now=datetime.now(timezone.utc)
    q=dict(event_id='x',league='nfl',start_utc='2099-11-01T18:00:00Z',market='ML',selection='home',line=None,price=-110,player=None,fetched_at=now.isoformat())
    with patch.object(s,'gate',return_value=True):
        row=s.game_contract_calls([q],{},now)[0]
    assert row['model'] is None and not row['eligible']


def test_explicit_game_contract_positive_gap_still_needs_gate():
    now=datetime.now(timezone.utc)
    q=dict(event_id='x',league='nfl',start_utc='2099-11-01T18:00:00Z',market='ML',selection='home',line=None,price=-110,player=None,fetched_at=now.isoformat())
    pred={('nfl','2099-11-01'):{'game_contracts':[dict(event_id='x',market='ML',selection='home',line=None,family='approved_test',probability=.6,features_asof='2099-10-31')]}}
    with patch.object(s,'gate',return_value=False): assert not s.game_contract_calls([q],pred,now)[0]['eligible']
    with patch.object(s,'gate',return_value=True): assert s.game_contract_calls([q],pred,now)[0]['eligible']


def test_invalid_input_payload_exit_code():
    with patch.object(s,'refresh',side_effect=ValueError('bad receipt')):
        assert s.main(['--dry-run'])==5


def test_incumbent_is_kept_separate():
    dist=dict(pmf=[.1,.9],model_incumbent=dict(pmf=[.4,.6]))
    assert s.probability(dist,.5)==.9
    assert s.incumbent_probability(dist,.5)==.6
    assert s.incumbent_probability(dist,.5,'under')==.4


def test_versioned_prediction_beats_stale_base(tmp_path):
    dest=tmp_path/'data/predictions';dest.mkdir(parents=True)
    common=dict(league='nfl',date='2026-11-01',players={})
    (dest/'nfl_2026-11-01.json').write_text(json.dumps(dict(common,generated='2020-01-01T00:00:00Z')))
    version=dest/'nfl_2026-11-01_v4.json'
    version.write_text(json.dumps(dict(common,generated=datetime.now(timezone.utc).isoformat())))
    with patch.object(s,'ROOT',tmp_path):
        result=s.prediction('nfl','2026-11-01',datetime.now(timezone.utc),[])
    assert result['prediction_source_path'].endswith('_v4.json')


def test_espn_cfb_group_filter_never_applies_to_nfl():
    class EmptyCache:
        def __init__(self): self.urls=[]
        def get(self,url):
            self.urls.append(url)
            return dict(data={},fetched_at='2026-10-30T23:00:00Z')
    cache=EmptyCache()
    s.refresh(cache,dict(cfb=['2026-10-31'],nfl=['2026-11-01','2026-11-02']))
    scoreboards=[u for u in cache.urls if 'scoreboard' in u]
    assert len(scoreboards)==3
    assert all(('groups=80' in u)==('college-football' in u) for u in scoreboards)


def test_kalshi_discovery_excludes_futures():
    from feeds.football_boards import kalshi
    class EmptyCache:
        def __init__(self): self.urls=[]
        def get(self,url):
            self.urls.append(url)
            return dict(data={'series':[{'ticker':'KXNFLWINS-MIA'},{'ticker':'KXNFLPASSYDS'}]}) if '/series?' in url else dict(data={})
    cache=EmptyCache()
    assert kalshi(cache)==[]
    assert not any('KXNFLWINS' in url for url in cache.urls)
    assert any('KXNFLPASSYDS' in url for url in cache.urls)


def test_kalshi_city_title_requires_exact_ticker_and_date():
    from engine.injury_gate import Evidence
    now=datetime.now(timezone.utc)
    market=dict(series='KXNFLREC',ticker='KXNFLREC-26NOV01CHISEA-TP1',event_ticker='KXNFLREC-26NOV01CHISEA',event_title='Chicago at Seattle',yes_sub_title='Test Player: 1+',yes_ask=60)
    game=dict(league='nfl',date='2026-11-01',event_id='1',start_utc='2026-11-01T18:00:00Z',state='pre',competitors=[{'team':dict(displayName='Chicago Bears',location='Chicago',abbreviation='CHI')},{'team':dict(displayName='Seattle Seahawks',location='Seattle',abbreviation='SEA')}])
    predictions={('nfl','2026-11-01'):{'players':{'test player':dict(team='CHI',markets={'player_receptions':dict(family='test',pmf=[.2,.8])})}}}
    rows,_=s.kalshi_calls([market],predictions,[game],Evidence(now=now),now)
    assert rows[0]['model']==.8 and abs(rows[0]['gap']-.2)<1e-9
    bad=dict(market,event_ticker='KXNFLREC-26NOV01NYGSEA')
    rows,_=s.kalshi_calls([bad],predictions,[game],Evidence(now=now),now)
    assert rows[0]['model'] is None


def test_distribution_decoder_matches_served_semantics():
    assert s.probability({'quantiles':[0,10,20]},5.5)==.625
    assert s.probability({'quantiles':[0,10,20]},30.5) is None
    # Truncated PMFs retain their unexported upper tail, matching current serving.
    assert abs(s.probability({'pmf':[.2,.3,.4999]},1.5)-.5)<1e-9
