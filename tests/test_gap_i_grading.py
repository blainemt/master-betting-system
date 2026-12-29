import copy
import pytest
from models.v2.cfb.posted_line_grader import grade,over_probability,report
from models.v2.nfl.asof_context import context_asof,implied_team_totals


def inputs():
 q=dict(sport='cfb',event_id='1',player_id='2',market='player_rush_yds',line=2.5,fetched_at='2026-10-31T15:00:00Z',start_utc='2026-10-31T16:00:00Z',pregame=True,source='public',source_receipt='raw.json')
 f=dict(event_id='1',player_id='2',market='player_rush_yds',generated='2026-10-31T14:00:00Z',features_asof='2026-10-30',train_max_date='2026-10-30',distribution={'quantiles':[1,2,3]},model_incumbent={'quantiles':[0,1,2]},model_version='test')
 o=dict(event_id='1',player_id='2',market='player_rush_yds',actual=3,completed=True)
 return q,f,o


def test_more_less_exact_serving_format_and_duplicates():
 q,f,o=inputs();r=grade([q,q],[f],[o]);assert len(r['rows'])==1
 row=r['rows'][0];assert row['More']==pytest.approx(.375);assert row['Less']==pytest.approx(.625)
 assert row['truth']==1;assert row['incumbent']==pytest.approx(.125)
 assert report(r)['promotion'] is False


@pytest.mark.parametrize('field,value',[('generated','2026-10-31T15:01:00Z'),('features_asof','2026-10-31'),('train_max_date','2026-10-31')])
def test_late_forecast_or_same_day_features_fail(field,value):
 q,f,o=inputs();f[field]=value;assert not grade([q],[f],[o])['rows']


@pytest.mark.parametrize('field,value',[('pregame',False),('source_receipt',None),('player_id',None),('fetched_at','2026-10-31T16:00:00Z'),('sport','nfl')])
def test_invalid_quote_fails(field,value):
 q,f,o=inputs();q[field]=value;assert not grade([q],[f],[o])['rows']


def test_identity_void_push_and_missing_distinct():
 q,f,o=inputs();o['player_id']='3';assert not grade([q],[f],[o])['rows']
 o['player_id']='2';o['void']=True;assert grade([q],[f],[o])['excluded']=={'void/DNP':1}
 o['void']=False;o['actual']=2.5;assert grade([q],[f],[o])['excluded']=={'push':1}
 with pytest.raises(ValueError):over_probability({'quantiles':[1,3,2]},2.5)
 with pytest.raises(ValueError):over_probability({'quantiles':[1,2,3]},2)


def test_context_observed_weather_and_late_receipt_never_asof():
 r=dict(event_id='1',kind='weather_forecast',weather_kind='observed',issued_at='2026-10-31T14:00:00Z',fetched_at='2026-10-31T14:30:00Z',valid_at='2026-10-31T16:00:00Z',source_receipt='raw')
 args=('1','2026-10-31T15:00:00Z','2026-10-31T16:00:00Z','weather_forecast')
 assert context_asof([r],*args) is None
 r['weather_kind']='forecast';assert context_asof([r],*args)==r
 r['fetched_at']='2026-10-31T15:01:00Z';assert context_asof([r],*args) is None
 assert implied_team_totals(45,-7)=={'home':26,'away':19}
