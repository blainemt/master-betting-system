import json
from pathlib import Path
from unittest.mock import patch
import pytest
from engine.leg_floor import check_slip,prefer_game_lines
from scripts.capture_gap_load import join_kalshi_events,asof


def test_configurable_floor_and_explicit_override(monkeypatch):
    monkeypatch.setenv('LEG_FLOOR_DK_KALSHI','.65')
    assert check_slip([dict(model=.64)],'kalshi')
    assert not check_slip([dict(model=.65)],'dk')
    assert not check_slip([dict(model=.3)],'dk',allow_longshot=True)
    assert check_slip([dict(p_market=.9)],'dk',allow_longshot=True)
    monkeypatch.setenv('LEG_FLOOR_DK_KALSHI','nan')
    assert check_slip([dict(model=.99)],'kalshi')


def test_builder_rejects_market_only_and_selects_available_favorite():
    import picks
    def leg(i,p,side='home',market='ML',game=None):
        return dict(id=i,event_id=game or i,player=None,team='A',market=market,
                    selection=side,p_model=p,p_market=.6,price_american=-110,book='Kalshi',
                    ask=.5,league='nba',start_utc='2026-11-01T20:00:00Z')
    # Final floor and pool preference do not use ask or ranking p as Model.
    low=leg('dog',.3,'away',game='g');high=leg('fav',.75,game='g')
    with patch('picks.parlay_decimal',return_value=dict(decimal=4.,flags=[])):
        result=picks.build_parlays([low,high,leg('other',.8)],sizes=(2,),sims=20)
    chosen=result['Lock'][0]['legs']
    assert {x['id'] for x in chosen}=={'fav','other'}
    assert not picks.build_parlays([leg('a',None),leg('b',None)],sizes=(2,),sims=20)['Lock']


def test_daily_plan_final_floor_after_swap():
    from scripts.daily_plan import stack
    legs=[dict(model=.59,yes_ask=.4),dict(model=.9,yes_ask=.5)]
    # Leg-floor policy: .59 is below the .60 floor; allow_longshot bypasses only that numeric floor.
    assert [v['reason'] for v in check_slip(legs,'kalshi')]==['below_leg_floor']
    assert check_slip(legs,'kalshi',allow_longshot=True)==[]
    # Since 0b54e9545 (Nov 5) daily_plan.stack never emits a combo: a marginal ask product is
    # not an executable combo quote, so it returns None regardless of the longshot override.
    assert stack(legs,5) is None
    assert stack(legs,5,allow_longshot=True) is None


def test_kalshi_schedule_identity_and_cutoff():
    event=dict(league='nfl',event_id='espn1',start_utc='2026-11-01T18:00Z',home='Buffalo Bills',away='Baltimore Ravens')
    row=dict(series='KXNFLGAME',sport='nfl',event_ticker='KXNFLGAME-26NOV01BALBUF',event_id='native',event_title='Baltimore at Buffalo',fetched_at='2026-10-31T02:00Z')
    matched=join_kalshi_events([row],[event])[0]
    assert matched['event_id']=='espn1' and matched['native_event_id']=='native'
    assert len(asof([matched],'2026-10-31T02:01Z'))==1
    assert not asof([matched],'2026-10-31T02:00Z')
    for broken in [dict(event,league='cfb'),dict(event,start_utc='2026-11-02T18:00Z'),dict(event,away='Chicago Bears')]:
        assert not join_kalshi_events([row],[broken])[0].get('start_utc')
    assert join_kalshi_events([row],[event,dict(event,event_id='other')])[0]['schedule_join']=='ambiguous'
    late=dict(row,fetched_at='2026-11-01T18:01Z')
    assert not asof(join_kalshi_events([late],[event]),'2026-11-01T18:02Z')


def test_cfb_schedule_does_not_use_expiration():
    event=dict(league='cfb',event_id='2',start_utc='2026-11-01T02:30Z',home='Texas Longhorns',away='Georgia Bulldogs')
    row=dict(series='KXNCAAFGAME',sport='cfb',event_ticker='KXNCAAFGAME-26OCT31UGATEX',event_title='Georgia vs Texas',fetched_at='2026-10-31T02:00Z',close_time='2026-11-05T18:00Z')
    assert join_kalshi_events([row],[event])[0]['start_utc']==event['start_utc']


@pytest.mark.parametrize('stamp,want',[
    ('2026-10-31T01:00:00Z','2026-10-30'),('2026-11-01T08:30:00Z','2026-11-01'),
    ('2026-11-01T09:30:00Z','2026-11-01'),('2026-10-31T18:00:00Z','2026-10-31'),
    ('2026-10-31T18:00:00',None),('bad',None),(None,None)])
def test_q1_event_date(stamp,want):
    from models.v2.nba_1q.predict import event_date_pt
    assert event_date_pt(dict(start_utc=stamp))==want


def test_calibration_output_respects_scratch_root(tmp_path,monkeypatch):
    import daily_top50 as d
    import top_lists
    from contextlib import contextmanager
    @contextmanager
    def connection():
        class Dummy:
            def execute(self,*args): return []
        yield Dummy()
    class App:
        db=staticmethod(connection)
    monkeypatch.setenv('MB_DATA_DIR',str(tmp_path))
    monkeypatch.setattr(d,'a',App,raising=False)
    monkeypatch.setattr(d,'ensure',lambda c:None)
    monkeypatch.setattr(d,'snapshots',lambda c,tag:[])
    received=[]
    monkeypatch.setattr(top_lists,'write_calibration',lambda c,path:received.append(path))
    assert d.grade(App)==0
    assert received==[tmp_path/'iteration']


def test_q1_inference_filters_capture_partition_by_event_date(tmp_path,monkeypatch):
    from models.v2.nba_1q import predict
    monkeypatch.setenv('NBA_1Q_MODEL','1');monkeypatch.setattr(predict,'OUT',tmp_path)
    (tmp_path/'lines').mkdir()
    rows=[dict(start_utc='2026-10-31T01:00:00Z',side='over'),dict(start_utc='2026-10-31T01:00:00Z',side='under'),dict(start_utc='2026-11-01T01:00:00Z'),dict(start_utc='bad')]
    (tmp_path/'lines/2026-10-30.jsonl').write_text('\n'.join(json.dumps(r) for r in rows))
    monkeypatch.setattr('scripts.dabble_1q_capture.last_pregame',lambda rows:rows)
    monkeypatch.setattr(predict,'probabilities',lambda date,rows:rows)
    assert len(predict.predict_1q('2026-10-30')['rows'])==2
    (tmp_path/'lines/2026-10-31.jsonl').write_text(json.dumps(rows[0]))
    assert predict.predict_1q('2026-10-31')['rows']==[]


def test_nfl_input_receipt_preserves_roof_and_detects_changes(tmp_path):
    from models.v2.nfl.serving_receipts import receipt,verify,history_cutoff
    artifact=tmp_path/'artifact';artifact.write_bytes(b'model')
    r=receipt(dict(dome=0,snap3=.4,snap8=.5,features_asof='2026-10-19'),['dome'],artifact)
    assert verify(r) and r['features']['dome']==0
    r['features']['dome']=1
    assert not verify(r)
    assert history_cutoff('2026-10-25','2026-10-21T06:02:41+00:00')=='2026-10-20'
    with pytest.raises(ValueError):history_cutoff('2026-10-25','2026-10-21T06:02:41')


def test_nfl_runtime_serves_latest_valid_immutable_export(tmp_path,monkeypatch):
    from models.v2 import runtime
    monkeypatch.setattr(runtime,'PRED',str(tmp_path));runtime._cache.clear()
    def write(name,day,issued,p):
        (tmp_path/name).write_text(json.dumps(dict(league='nfl',date=day,generated=issued,players={'p':{'markets':{'player_receptions':{'pmf':[1-p,p]}}}})))
    day='2026-11-01'
    write('nfl_'+day+'.json',day,'2026-10-29T12:00Z',.3)
    write('nfl_'+day+'_v4.json',day,'2026-10-30T12:00Z',.8)
    write('nfl_'+day+'_future.json',day,'2099-01-01T12:00Z',.99)
    write('nfl_'+day+'_wrong.json','2026-11-02','2026-10-30T13:00Z',.9)
    assert runtime.p_over('nfl',day,'P','player_receptions',.5)==.8
    monkeypatch.setenv('NFL_FORECAST_LATEST','0')
    assert runtime.p_over('nfl',day,'P','player_receptions',.5)==pytest.approx(.3)
    monkeypatch.delenv('NFL_FORECAST_LATEST')
    old='2026-10-30'
    write('nfl_'+old+'.json',old,'2026-10-29T12:00Z',.4)
    write('nfl_'+old+'_v4.json',old,'2026-10-30T12:00Z',.9)
    assert runtime.p_over('nfl',old,'P','player_receptions',.5)==.4


def test_dabble_paper_metadata_cannot_change_model_or_rank(monkeypatch):
    import top_lists as t
    monkeypatch.setattr('engine.tail_runtime.adjust',lambda *a,**kw:None)
    monkeypatch.setattr(t,'market_compare',lambda *a:(.5,'no-vig consensus'))
    monkeypatch.setattr(t.d,'best_price',lambda r:(None,None))
    r=dict(league='nba',event_id='e',market='PROP:player_points',selection='under',player='P',
           start_utc='2026-11-01T01:00:00Z',shown_at='2026-10-31T19:00:00Z',line=20.5,
           actual_payout_schedule_hits={0:0,1:0,2:3},actual_partner_probabilities=[.8])
    mp=dict(prob=.8,note='test',version='fixture')
    priced=(3**-.5,'Dabble','standard','fixture')
    a=t._row(r,'prop',mp,priced,'2026-10-31')
    b=t._row({k:v for k,v in r.items() if not k.startswith('actual_')},'prop',mp,priced,'2026-10-31')
    assert a['model_prob']==b['model_prob']==a['hit_prob']==.8
    assert a['gap']==b['gap'] and a['styles']==b['styles']
    assert a['paper_payout_qualification']['paper_only']
    assert b['paper_payout_qualification']['break_even'] is None


def test_app_available_game_lines_prefer_favorite_over_chasing_price():
    import app_picks
    dog=dict(id='dog',event_id='e',market='ML',p_model=.3,rel_edge=.2)
    favorite=dict(id='favorite',event_id='e',market='SPREAD',p_model=.8,rel_edge=.05)
    assert [r['id'] for r in app_picks.prefer_lines([dog,favorite],'Kalshi')]==['favorite']
