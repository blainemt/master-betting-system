"""Forecast scheduled games using saved Elo parameters and strictly earlier game results."""
import argparse,json,pickle,datetime as dt,sys
import pandas as pd
from fetch import espn,ROOT,get
sys.path.insert(0, str(ROOT))
from models.v2.runtime import RETIRED_GAME_LEAGUES
from train_eval import load_games,features,ART,team

def main():
 parser=argparse.ArgumentParser();parser.add_argument('--date',default=dt.date.today().isoformat());args=parser.parse_args();date=dt.date.fromisoformat(args.date).isoformat();output=[]
 for league in ['nfl','nba','nhl']:
  # These artifacts were retired in October, and their upstream archive inputs
  # intentionally removed. Never load or regenerate their daily derivatives.
  if league.upper() in RETIRED_GAME_LEAGUES:continue
  schedule=espn(league,date);events=[]
  from zoneinfo import ZoneInfo
  for e in schedule.get('events',[]):
   c=e['competitions'][0]
   local=dt.datetime.fromisoformat(c['date'].replace('Z','+00:00')).astimezone(ZoneInfo('America/New_York')).date().isoformat()
   if local!=date:continue
   h=next(x for x in c['competitors'] if x['homeAway']=='home');a=next(x for x in c['competitors'] if x['homeAway']=='away');events.append((e,c,h,a))
  if not events:continue
  path=ART/f'{league}_h2h.pkl'
  if not path.exists():raise RuntimeError(f'Missing {path}; run train_eval.py first')
  with path.open('rb') as fp:artifact=pickle.load(fp)
  # Cache recent scores before constructing the prior-only snapshot.
  for offset in range(1,15):
   day=(dt.date.fromisoformat(date)-dt.timedelta(days=offset)).isoformat()
   if league=='nba':espn(league,day)
   elif league=='nhl':get(f'https://api-web.nhle.com/v1/schedule/{day}',f'nhl_schedule_{day}.json')
  history=load_games(league,asof=date);history=history[history.date<date];dummy=[]
  for e,c,h,a in events:
   season=int(e['season']['year'])-(league!='nfl')
   dummy.append(dict(id=e['id'],date=date,season=season,home=team({'LAR':'LA','WSH':'WAS'}.get(h['team']['abbreviation'],h['team']['abbreviation']) if league=='nfl' else h['team']['name']),away=team({'LAR':'LA','WSH':'WAS'}.get(a['team']['abbreviation'],a['team']['abbreviation']) if league=='nfl' else a['team']['name']),hs=0.,aws=0.,neutral=c.get('neutralSite',False)))
  snap=features(pd.concat([history,pd.DataFrame(dummy)],ignore_index=True).sort_values(['date','id']).reset_index(drop=True),league,artifact['params']);snap=snap[snap.date==date]
  for e,c,h,a in events:
   r=snap[snap.id.astype(str)==str(e['id'])].iloc[0]
   # H2H chosen models use prior team features only; no current odds required.
   chosen=artifact['chosen'];one=snap.loc[snap.id.astype(str)==str(e['id']),artifact['cols']]
   if chosen=='elo':prob=float(r.elo_p)
   elif chosen=='ensemble':prob=float(sum(m.predict_proba(one)[0,1] for m in artifact['models'].values())/len(artifact['models']))
   else:prob=float(artifact['models'][chosen].predict_proba(one)[0,1])
   output.append(dict(league=league.upper(),date=date,home=h['team']['displayName'],away=a['team']['displayName'],home_abbr=h['team']['abbreviation'],away_abbr=a['team']['abbreviation'],p_home_win=prob,model=chosen,elo_home=float(r.elo_home),elo_away=float(r.elo_away),features_asof=r.features_asof))
 if not output:raise RuntimeError(f'No scheduled games found for {date}; no file written')
 payload={'games':output};p=ROOT/f'data/predictions/games_{date}.json';p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(payload,indent=2));print(f'Wrote {len(output)} games to {p.relative_to(ROOT)}')
if __name__=='__main__':main()
