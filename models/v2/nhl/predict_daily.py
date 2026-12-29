import argparse
import sys
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'market'))
from core import *
from p0 import Core,NFLCore
from fetch import get
from models.harness import norm_name

def main():
 parser=argparse.ArgumentParser();parser.add_argument('--date',default=date.today().isoformat());args=parser.parse_args();day=args.date
 # Refresh all completed games since newest cached game, bounded by yesterday.
 latest=latest_game_date();end=min(day,date.today().isoformat())
 from datetime import timedelta
 cursor=date.fromisoformat(latest)
 while cursor.isoformat()<end:
  iso=cursor.isoformat();schedule=get(f'https://api-web.nhle.com/v1/schedule/{iso}',f'schedule/{iso}.json')
  for week in schedule.get('gameWeek',[]):
   for g in week.get('games',[]):
    if latest<=g.get('gameDate',week['date'])<end and g.get('gameState') in ('OFF','FINAL'):
     gid=g['id']
     if not (ROOT/f'data/raw/nhl_box/{gid}.json').exists():
      get(f'https://api-web.nhle.com/v1/gamecenter/{gid}/boxscore',f'box/{gid}.json')
      for report in ('timeonice','summary'):
       get(f'https://api.nhle.com/stats/rest/en/skater/{report}?isAggregate=false&isGame=true&limit=100&cayenneExp=gameId={gid}',f'complete_stats/new_{report}_{gid}.json')
  cursor+=timedelta(days=7)
 scoreboard=get(f'https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/scoreboard?dates={day.replace("-", "")}',f'espn/{day}.json')
 teams=[]
 for event in scoreboard.get('events',[]):
  comp=event['competitions'][0]['competitors'];teams.extend([x['team']['abbreviation'] for x in comp])
 schedule=get(f'https://api-web.nhle.com/v1/schedule/{day}',f'schedule/{day}.json');match=[];event_ids={}
 for w in schedule.get('gameWeek',[]):
  if w['date']==day:
   for g in w.get('games',[]):
    match.append((g['awayTeam']['abbrev'],g['homeTeam']['abbrev']));event_ids[g['awayTeam']['abbrev']]=event_ids[g['homeTeam']['abbrev']]=str(g['id'])
 if not match or not teams:raise RuntimeError('No dated NHL games in ESPN/NHL schedules; no predictions written')
 selections=json.load(open(ROOT/'models/v2/nhl/results.json'))['markets'];use_v3=any(e['chosen'].startswith(('v3_','p0_')) for e in selections.values())
 if use_v3:
  from v3_features import build3
  df,state=build3(until=day,history_only=True);ph,th=state.ph,state.th
 else:df,ph,th=build()
 season=str(int(day[:4])-(int(day[5:7])<7));players=[];incumbent_players=[]
 for away,home in match:
  for team,opp in [(away,home),(home,away)]:
   roster=get(f'https://api-web.nhle.com/v1/roster/{team}/{season}{int(season)+1}',f'rosters/{team}_{season}_{day}.json')
   for group in ('forwards','defensemen'):
    for p in roster.get(group,[]):
     pid=p['id'];display=p['firstName']['default']+' '+p['lastName']['default'];q={'playerId':pid,'position':p.get('positionCode','D' if group=='defensemen' else 'C')};f,asof=state.make(q,team,opp,day,season,team==home,goalie=None) if use_v3 else feature(q,team,opp,day,season,team==home,ph,th)
     assert asof<day
     players.append(dict(f,pid=pid,display=display,team=team,asof=asof))
     if use_v3 and state.incumbent is not None:
      fi,ai=state.incumbent.make(q,team,opp,day,season,team==home,goalie=None)
      assert ai<day
      incumbent_players.append(dict(fi,pid=pid,display=display,team=team,asof=ai))
 if not players:raise RuntimeError('No roster skaters; no predictions written')
 from models.lab.vacated import prepare_daily, adjust_daily
 vacated=prepare_daily('nhl',[dict(pid=str(r['pid']),name=r['display'],team=r['team']) for r in players],day)
 frame=pd.DataFrame(players);out={}
 for key in ('player_shots_on_goal','player_points'):
  family=selections[key]['chosen'];path=ROOT/'models/v2/nhl/artifacts'/('p0' if selections[key].get('p0_notes') else 'v3' if family.startswith('v3_') else '')/(key+'.pkl');artifact=pickle.load(open(path,'rb'))
  if not isinstance(artifact,dict) and artifact.train_max_date>=day:raise ValueError('Artifact cutoff must precede prediction date')
  if not isinstance(artifact,dict):mu=artifact.mean(frame)
  else:mu,a=predict(artifact['models'],frame,artifact['features'],artifact['market'])[family]
  mu,vac_meta=adjust_daily(artifact,mu,'nhl',key,day,vacated,[str(r['pid']) for r in players])
  incumbent_mu=None
  if incumbent_players:
   before=pd.DataFrame(incumbent_players)
   if not isinstance(artifact,dict):incumbent_mu=artifact.mean(before)
   else:incumbent_mu,incumbent_a=predict(artifact['models'],before,artifact['features'],artifact['market'])[family]
   incumbent_mu,_=adjust_daily(artifact,incumbent_mu,'nhl',key,day,vacated,[str(r['pid']) for r in players])
  for i,r in enumerate(players):
   normalized=norm_name(r['display']);entry=out.setdefault(normalized,dict(display=r['display'],team=r['team'],athlete_id=str(r['pid']),event_id=event_ids[r['team']],markets={}))
   if not isinstance(artifact,dict):
    entry['markets'][key]=dict(family=family,**vac_meta[i],**artifact.dist.export(float(mu[i])),features_asof=r['asof'],training_cutoff=artifact.train_max_date,uncertainty_validated=False)
   else:
    entry['markets'][key]=dict(family=family,**vac_meta[i],**count_distribution(float(mu[i]),a),features_asof=r['asof'])
   if incumbent_mu is not None:
    baseline=artifact.dist.export(float(incumbent_mu[i])) if not isinstance(artifact,dict) else count_distribution(float(incumbent_mu[i]),incumbent_a)
    entry['markets'][key].update(split_toi_repaired=True,split_toi_fallback_used=bool(r['split_toi_fallback_used']),split_toi_fallback_games=int(r['split_toi_fallback_games']),model_incumbent=dict(baseline,family=family,features_asof=incumbent_players[i]['asof']))
 output=dict(generated=datetime.now(timezone.utc).isoformat(),league='nhl',date=day,model_version='nhl-p0-cv-selected',players=out,notes='Season roster candidates, not confirmed active lineup; probabilities conditional on positive TOI. ESPN and NHL schedules checked. v3 goalie prior defaults to .900 without a cached pregame confirmation.')
 path=ROOT/f'data/predictions/nhl_{day}.json';path.parent.mkdir(exist_ok=True,parents=True);path.write_text(json.dumps(output,indent=2));print(f'NHL {day}: {len(out)} roster skaters, 2 markets; wrote {path}')
def count_distribution(mu,a):
 upper=int(nbinom.ppf(.99995,1/a,(1/a)/(1/a+mu)) if a>.00001 else poisson.ppf(.99995,mu));counts=np.arange(upper+1)
 pmf=nbinom.pmf(counts,1/a,(1/a)/(1/a+mu)) if a>.00001 else poisson.pmf(counts,mu)
 return dict(mean=float(mu),pmf=pmf.tolist())
if __name__=='__main__':
 try:main()
 except Exception as e:print(f'NHL prediction failed: {e}',file=sys.stderr);sys.exit(1)
