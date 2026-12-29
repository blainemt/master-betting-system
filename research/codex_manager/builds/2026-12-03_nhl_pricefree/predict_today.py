"""Write an immutable, paper-only slate snapshot; never fetch prices or submit bets."""
import datetime as dt
import glob
import hashlib
import json
from zoneinfo import ZoneInfo
from fetch_data import compact,get
from model import ROOT,load_games,rows_and_state,fit,predict

PT=ZoneInfo('America/Los_Angeles')

def add_scheduled_rest(features, game, game_date, schedule_games, last_date):
    """Count already-scheduled prior dates without incorporating their unknown results."""
    values=list(features); target=dt.date.fromisoformat(game_date)
    for side,rest_idx,b2b_idx in [('homeTeam',9,11),('awayTeam',10,12)]:
        team=game[side]['id']; previous=last_date.get(team)
        for scheduled, date in schedule_games:
            prior=dt.date.fromisoformat(date)
            if prior<target and team in (scheduled['homeTeam']['id'],scheduled['awayTeam']['id']):
                if previous is None or prior>previous: previous=prior
        if previous is not None:
            rest=min((target-previous).days,7); values[rest_idx]=rest; values[b2b_idx]=int(rest==1)
    return values

def main():
    now=dt.datetime.now(dt.timezone.utc); today=now.astimezone(PT).date(); tomorrow=today+dt.timedelta(days=1)
    cutoff=today.isoformat(); games={g['id']:g for g in load_games() if g['date']<cutoff}
    for path in glob.glob(str(ROOT.parents[3]/'data/raw/nhl_box/*.json')):
        with open(path) as f: g=json.load(f)
        if g.get('gameState') in ('OFF','FINAL') and str(g.get('id',''))[4:6]=='02' and g.get('gameDate','9999')<cutoff:
            games[g['id']]=compact(g)
    history=sorted(games.values(),key=lambda x:(x['date'],x['id']))
    rows,state=rows_and_state(history); models=fit(rows)
    dates={today,tomorrow}; schedule=get(f'schedule/{today.isoformat()}')
    candidates=[]; schedule_games=[]
    for day in schedule['gameWeek']:
        for g in day['games']:
            start=dt.datetime.fromisoformat(g['startTimeUTC'].replace('Z','+00:00'))
            if g.get('gameType')==2 and g.get('gameScheduleState')=='OK': schedule_games.append((g,day['date']))
            if g.get('gameType')==2 and start.astimezone(PT).date() in dates and g.get('gameState') in ('FUT','PRE'):
                candidates.append((g,start,day['date']))
    known=dt.datetime.now(dt.timezone.utc); model_hash=hashlib.sha256((ROOT/'model.py').read_bytes()).hexdigest()
    history_hash=hashlib.sha256(json.dumps(history,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    outputs=[]
    for g,start,game_date in sorted(candidates,key=lambda x:x[1]):
        if start<=known: continue
        features=state.features({'date':game_date,'homeTeam':g['homeTeam'],'awayTeam':g['awayTeam']})
        features=add_scheduled_rest(features,g,game_date,schedule_games,state.last_date)
        p,mu,o5,o6=predict(models,[features])
        outputs.append({'paper_only':True,'known_at':known.isoformat(),'game_id':g['id'],'game_date':game_date,'start_utc':g['startTimeUTC'],
                        'away':g['awayTeam']['abbrev'],'home':g['homeTeam']['abbrev'],'home_win_prob':float(p[0]),'away_win_prob':float(1-p[0]),
                        'expected_total_goals':float(mu[0]),'over_5_5_prob':float(o5[0]),'under_5_5_prob':float(1-o5[0]),
                        'over_6_5_prob':float(o6[0]),'under_6_5_prob':float(1-o6[0]),
                        'latest_history_date':history[-1]['date'],'training_games':len(rows),'model_sha256':model_hash,'generator_sha256':hashlib.sha256((ROOT/'predict_today.py').read_bytes()).hexdigest(),'history_sha256':history_hash,
                        'goalie_input':'most recent prior starter proxy; not confirmed'})
    path=ROOT/f'predictions_{today.isoformat()}.jsonl'
    with open(path,'x') as f:
        for item in outputs: f.write(json.dumps(item,sort_keys=True)+'\n')
    print(f'{path}: {len(outputs)} upcoming games, known_at {known.isoformat()}, history through {history[-1]["date"]}')
if __name__=='__main__': main()
