#!/usr/bin/env python3
"""Join historical replay to exact native binary contracts; classify and score."""
import sys,json,gzip,re,collections,bisect,math
from pathlib import Path
import numpy as np,pandas as pd
R=Path(__file__).resolve().parents[2];O=Path(__file__).resolve().parent;sys.path.insert(0,str(R))
from models import gamelines_certified as m
from datetime import datetime

def parse(s):return datetime.fromisoformat(s.replace('Z','+00:00'))
def load(n):
 with gzip.open(O/n,'rt') as f:return json.load(f)
quotes=load('quotes.json.gz'); main=load('main_quotes.json.gz')
events={r['event_id']:r for r in json.loads((O/'events.json').read_text())}
dist={r['gid']:r for r in json.loads((O/'distributions.json').read_text())}
cals=json.loads((O/'prior_calibrators.json').read_text());refs=collections.defaultdict(list)
for r in main:
 if r['selection'] in ('home','over'):
  refs[(r['event_id'],r['market'],r['selection'])].append((parse(r['fetched_at']),r['line']))
for r in refs.values():r.sort()
out=[];reject=collections.Counter();seenrules={}
for j,q in enumerate(quotes):
 e=events[q['event_id']];g=dist.get(q['event_id']);market=q['series'].replace('KXNBA','').replace('KXNHL','')
 market={'GAME':'ML','SPREAD':'SPREAD','TOTAL':'TOTAL','TEAMTOTAL':'TEAM_TOTAL'}.get(market)
 if not market or not g:reject['missing_market_or_distribution']+=1;continue
 title=q.get('yes_sub_title') or '';rule=q.get('rules_primary') or '';line=q['floor_strike'];team=None;sel=None
 if market=='TOTAL':
  if not line or line%1!=.5 or 'over ' not in title.lower() or not any(x in rule.lower() for x in ('over ','more than ')):
   reject['unverified_total_rules_or_strike']+=1;continue
  sel='over'
 elif market=='SPREAD':
  if line is None or line%1!=.5 or 'wins by over ' not in title.lower() or not ('wins by' in rule.lower()):reject['unverified_spread_rules_or_strike']+=1;continue
  suffix=q['ticker'].split('-')[-1];prefix=re.sub(r'[0-9].*','',suffix).upper()
  aliases={'SAS':{'SAS','SA'},'NOP':{'NO','NOP'},'NYK':{'NY','NYK'},'GSW':{'GS','GSW'},'LAK':{'LA','LAK'},'NJD':{'NJ','NJD'},'SJS':{'SJ','SJS'},'TBL':{'TB','TBL'},'UTA':{'UTA','UTAH'},'WSH':{'WAS','WSH'}}
  match=[side for side in ('home','away') if prefix in aliases.get(g[side],{g[side]})]
  if len(match)!=1:reject['unmatched_spread_team']+=1;continue
  sel=match[0];line=-float(line)
 elif market=='ML':
  suffix=q['ticker'].split('-')[-1].upper()
  match=[side for side in ('home','away') if suffix in {g[side],e[side+'_abbr']}]
  if len(match)!=1 or 'win' not in rule.lower():reject['unverified_ml_team_or_rules']+=1;continue
  sel=match[0];line=0.
 else:
  reject['team_total_semantics_unimplemented']+=1;continue
 mu=[g['home_mean'],g['away_mean']];cov=np.array([[g['cov_hh'],g['cov_ha']],[g['cov_ha'],g['cov_aa']]])
 p=m.raw_probability(mu,cov,g['sport'],market,sel,line,team)
 if p['push']>1e-8:reject['push_mass_or_ambiguous']+=1;continue
 cal=m.calibrated(p['win'],cals[g['sport']][market],sel)
 # YES is selected-team cover, selected-team winner, or over; NO is its complement.
 prob=cal if q['side']=='yes' else 1-cal
 y=None
 if e['completed'] and e['home_score'] is not None and e['away_score'] is not None:
  result=m.truth({'home_score':e['home_score'],'away_score':e['away_score']},dict(market=market,selection=sel,line=line,team=team))
  if result not in ('win','loss'):reject['push_result']+=1;continue
  y=int(result=='win') if q['side']=='yes' else int(result=='loss')
 distance=None;signed_distance=None;ref_at=None;bucket='ML' if market=='ML' else 'unclassified';refline=None
 if market in ('SPREAD','TOTAL'):
  ls=refs.get((q['event_id'],market,'home' if market=='SPREAD' else 'over'),[])
  idx=bisect.bisect_right(ls,(parse(q['fetched_at']),float('inf')))-1
  if idx>=0:
   ref_at=ls[idx][0].isoformat();refline=ls[idx][1]
   target=(line if sel=='home' else -line) if market=='SPREAD' else line
   signed_distance=target-refline;distance=abs(signed_distance)
   a,b=(1,5) if q['sport']=='nba' else (.5,1.5)
   bucket='main' if distance<=a else 'near' if distance<=b else 'high-alt NO' if q['side']=='no' and q['ask']>=.8 else 'far'
 out.append(dict(sport=q['sport'],gid=q['event_id'],date=q['date'],horizon=q['horizon'],ticker=q['ticker'],market=market,side=q['side'],line=line,selection=sel,team=team,ask=q['ask'],bid=q['bid'],mid=(q['ask']+q['bid'])/2,ask_size=q['ask_size'],p=prob,y=y,bucket=bucket,distance=distance,signed_distance=signed_distance,ref_line=refline,ref_at=ref_at,fetched_at=q['fetched_at'],start_utc=q['start_utc'],age_hours=(parse(q['start_utc'])-parse(q['fetched_at'])).total_seconds()/3600))
 if j%5000==0:print('quotes',j,'/',len(quotes),'scored',len(out),flush=True)
f=pd.DataFrame(out);f.to_parquet(O/'joined.parquet',index=False)
(O/'join_manifest.json').write_text(json.dumps(dict(input_side_quotes=len(quotes),joined=len(f),rejected=reject,by_horizon=f.groupby(['horizon','sport','market'],observed=True).size().to_dict().__str__()),indent=2)+'\n')
print('joined',len(f),'rejected',dict(reject),flush=True)
