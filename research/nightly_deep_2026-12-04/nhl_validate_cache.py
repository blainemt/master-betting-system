#!/usr/bin/env python3
"""Check final scores and situation observation denominators; no model fitting."""
from pathlib import Path
import json,collections
from nhl_pbp_common import game_extract
O=Path(__file__).resolve().parent;fs=sorted((O/'nhl_pbp_cache').glob('*.json.gz'));errors=[];counts=collections.Counter();bad=[];known=set()
for f in fs:
 try:
  g=game_extract(f)
  if not g:counts['excluded_nonfinal_or_no_third']+=1;continue
  counts['games']+=1;counts['season_'+str(g['season'])]+=1;counts['invalid_late_events']+=g['invalid_late_events'];known.add((g['date'],g['home'],g['away']));h=g['home_score']-g['reg_home'];a=g['away_score']-g['reg_away'];
  if h<0 or a<0 or h+a>1:bad.append([g['id'],'final_regulation_difference',h,a])
  for tid,s in g['stats'].items():
   counts['team_games']+=1;counts['team_games_with_observed_pull']+=int(s['pulls']>0);counts['two_goal_opportunities']+=s['two_opp'];counts['two_goal_pulls']+=s['two_pull'];counts['empty_net_seconds']+=s['own_secs'];counts['empty_net_goals_against']+=s['against']
   if s['own_secs']>300 or s['opp_secs']>300 or s['pull_time']>5 or s['two_pull']>s['two_opp']:bad.append([g['id'],str(tid),'invalid_situation_stats',s])
 except Exception as e:errors.append([f.name,type(e).__name__,str(e)[:200]])
canon=lambda v:{'LA':'LAK','NJ':'NJD','SJ':'SJS','TB':'TBL','UTAH':'UTA','WAS':'WSH'}.get(v,v)
events=[e for e in json.loads((O/'events.json').read_text()) if e['league']=='nhl' and e['completed']]
unmatched=[{'date':e['date'],'home':e['home_abbr'],'away':e['away_abbr']} for e in events if (e['date'],canon(e['home_abbr']),canon(e['away_abbr'])) not in known]
out={'counts':dict(counts),'errors':errors,'anomalies':bad,'local_final_event_coverage':{'events':len(events),'matched':len(events)-len(unmatched),'unmatched':unmatched},'note':'Diagnostic of cache observation and score consistency, not exact goalie substitution timing or feed completeness.'};(O/'nhl_cache_validation.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
