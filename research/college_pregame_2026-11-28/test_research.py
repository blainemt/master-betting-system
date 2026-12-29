import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from candles import select
from eval_cbb_context import conditional
from scipy.special import ndtr

def test_only_whole_candles_before_start():
 m={'start_utc':'2026-11-28T20:30:00Z','open_utc':'2026-11-28T18:00:00Z'}
 def candle(t,b,a):return {'end_period_ts':t,'yes_bid':{'close':b},'yes_ask':{'close':a},'price':{'close':None,'previous':'0.5000'},'volume':'3.00'}
 # 20:00 candle qualifies; the 21:00 candle overlaps the 20:30 start.
 cs=[candle(1795888800,'0.40','0.60'),candle(1795896000,'0.46','0.54'),candle(1795899600,'0.99','1.00')]
 result=select(m,cs)
 assert result['last']['end_period_ts']==1795896000
 assert result['last']['yes_ask']==.54
 assert result['last']['last'] is None
 assert result['last']['previous_trade_price']==.5
 assert result['t6'] is None

def test_integer_push_conditioning():
 # Symmetry around an integer line yields a 50/50 conditional over probability.
 assert abs(float(conditional(140,16,140))-.5)<1e-12

def test_replay_forecasts_are_prior_day_and_month_or_week():
 import pandas as pd
 root=Path(__file__).resolve().parent
 cbb=pd.read_parquet(root/'cbb_2026_27_replay_forecasts.parquet')
 cfb=pd.read_parquet(root/'cfb_2026_replay_forecasts.parquet')
 assert len(cbb)>0 and len(cfb)>0
 assert ((cbb.features_asof.isna()) | (cbb.features_asof<cbb.day)).all()
 assert (cbb.train_max_date<cbb.day).all()
 assert ((cfb.features_asof.isna()) | (cfb.features_asof<cfb.start_utc.str[:10])).all()
 assert (cfb.training_max_date<cfb.start_utc.str[:10]).all()
 assert not {'y','result','ask','bid','home_score','away_score'} & set(cbb.columns)
 assert not {'y','result','ask','bid','home_score','away_score'} & set(cfb.columns)

def test_shadow_is_frozen_before_each_game_and_contains_no_prices():
 import json
 import pandas as pd
 path=Path(__file__).resolve().parent/'shadow/2026-11-28-v2.json'
 obj=json.loads(path.read_text());issued=pd.Timestamp(obj['generated_utc'])
 assert obj['unpromoted'] and obj['market_prices_used'] is False
 assert {x['sport'] for x in obj['forecasts']}=={'cbb','cfb'}
 assert all(issued<pd.Timestamp(x['start_utc']) for x in obj['forecasts'])
 assert all(not ({'ask','bid','result'} & set(x)) for x in obj['forecasts'])

def test_live_batch_keeps_only_each_markets_prestart_candle(monkeypatch):
 import candles
 ts='2026-11-28T20:30:00Z'
 group=[{'ticker':'X-A','event_ticker':'X','series':'X','start_utc':ts,'open_utc':'2026-11-28T18:00:00Z'}, {'ticker':'Y-B','event_ticker':'Y','series':'Y','start_utc':ts,'open_utc':'2026-11-28T18:00:00Z'}]
 def fake_get(url,params):
  def c(end,bid,ask):return {'end_period_ts':end,'yes_bid':{'close_dollars':bid},'yes_ask':{'close_dollars':ask},'price':{'close_dollars':None},'volume_fp':'1.00'}
  return {'markets':[{'market_ticker':'X-A','candlesticks':[c(1795896000,'0.42','0.58'),c(1795899600,'0.01','0.99')]},{'market_ticker':'Y-B','candlesticks':[c(1795896000,'0.52','0.62')]}]}
 monkeypatch.setattr(candles,'get',fake_get)
 r=candles.fetch_one(('batch_live',group));assert len(r)==2
 assert r[0]['prices']['last']['yes_ask']==.58
 assert r[1]['prices']['last']['yes_bid']==.52
 assert all(x['tier']=='live' and x['error'] is None for x in r)

def test_late_final_summary_upgrades_cached_in_progress_board(monkeypatch,tmp_path):
 import json
 import predict_shadow as shadow
 monkeypatch.setattr(shadow,'HERE',tmp_path)
 team=lambda i,home:{'homeAway':home,'team':{'id':str(i),'location':str(i),'abbreviation':str(i),'displayName':str(i)},'score':'3','linescores':[{'displayValue':'3'}]}
 status=lambda final:{'type':{'completed':final,'name':'STATUS_FINAL' if final else 'STATUS_IN_PROGRESS','state':'post' if final else 'in'},'period':2}
 c={'date':'2026-11-27T12:00Z','competitors':[team(1,'home'),team(2,'away')],'status':status(False)}
 (tmp_path/'scoreboard_cbb_20261127.json').write_text(json.dumps({'events':[{'id':'1','date':c['date'],'season':{'year':2027},'competitions':[c],'status':c['status']}]}))
 (tmp_path/'summaries').mkdir();c['status']=status(True)
 (tmp_path/'summaries'/'1.json').write_text(json.dumps({'header':{'id':'1','season':{'year':2027},'competitions':[c]}}))
 e=shadow.event_days('cbb')['1'];assert e['status']['type']['completed'] is True
 assert e['competitions'][0]['competitors'][0]['linescores'][0]['value']==3.0

def test_shadow_cli_refuses_to_overwrite(monkeypatch,tmp_path):
 import datetime as dt
 import pytest
 import predict_shadow as shadow
 monkeypatch.setattr(shadow,'HERE',tmp_path)
 stamp=dt.datetime(2026,11,28,18,tzinfo=dt.timezone.utc)
 monkeypatch.setattr(shadow,'now',lambda:stamp)
 prediction={'sport':'cbb','game_id':1,'start_utc':'2026-11-29T01:00:00+00:00','p_home_win':.5}
 monkeypatch.setattr(shadow,'cbb_features',lambda _:([prediction],{'games':100}))
 monkeypatch.setattr(shadow,'cfb_features',lambda _: (_ for _ in ()).throw(ValueError('missing')))
 monkeypatch.setattr(sys,'argv',['predict_shadow.py','--date','2026-11-28','--no-network'])
 shadow.main();f=tmp_path/'shadow/2026-11-28.json';original=f.read_bytes()
 with pytest.raises(SystemExit,match='refusing to overwrite'):shadow.main()
 assert f.read_bytes()==original

def test_family_diagnostics_refit_before_each_game():
 import pandas as pd
 root=Path(__file__).resolve().parent
 for sport in ('cbb','cfb'):
  d=pd.read_parquet(root/f'{sport}_family_development_predictions.parquet')
  assert len(d)>0 and (d.train_max_date<d.date).all()
  for family in ('glm','xgboost','lightgbm','ensemble'):
   assert (d[family+'_home']>0).all() and (d[family+'_away']>0).all()
