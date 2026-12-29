"""Small event-sequence checks for the NHL opportunity extractor."""
import gzip,json
from pathlib import Path
from nhl_pbp_common import game_extract

def test_score_aware_pull_and_prior_date_filter(tmp_path):
    data={'id':2023020001,'season':20232024,'gameType':2,'gameDate':'2023-10-10','startTimeUTC':'2023-10-11T00:00:00Z','gameState':'OFF','homeTeam':{'id':1,'abbrev':'HOM','score':2},'awayTeam':{'id':2,'abbrev':'AWY','score':0},'plays':[
      {'period':3,'time':'16:00','sortOrder':1,'situationCode':'1551','type':'goal','owner':1},
      {'period':3,'time':'17:00','sortOrder':2,'situationCode':'0651','type':'faceoff'},
      {'period':3,'time':'17:30','sortOrder':3,'situationCode':'0651','type':'goal','owner':1},
      {'period':3,'time':'18:00','sortOrder':4,'situationCode':'1551','type':'faceoff'},
      {'period':3,'time':'20:00','sortOrder':5,'situationCode':'1551','type':'period-end'}]}
    path=tmp_path/'game.json.gz'
    with gzip.open(path,'wt') as f:json.dump(data,f)
    x=game_extract(path,cutoff='2023-10-10');assert x['leader17']==1
    away=x['stats'][2];home=x['stats'][1]
    assert away['pulls']==1 and away['pull_time']==3 and away['own_secs']==60
    assert away['against']==1 and home['en_scored']==1 and home['opp_secs']==60
    assert x['reg_home']==2 and x['reg_away']==0
    assert game_extract(path,cutoff='2023-10-09') is None
