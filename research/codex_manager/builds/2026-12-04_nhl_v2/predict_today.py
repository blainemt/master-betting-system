"""Freeze one paper-only December 4 slate. Requires completed v2 OOS backtest."""
import csv,datetime as dt,hashlib,json,urllib.request
from zoneinfo import ZoneInfo
from model import HERE,V1,v1,rows_and_state,fit,calibrate_fit,calibrate,sha
PT=ZoneInfo('America/Los_Angeles'); TARGET='2026-12-04'
def get(path):
    req=urllib.request.Request('https://api-web.nhle.com/v1/'+path,headers={'User-Agent':'nhl-price-free-research/2.0'})
    with urllib.request.urlopen(req,timeout=25) as f:return json.load(f)
def main():
    now=dt.datetime.now(dt.timezone.utc)
    if now.astimezone(PT).date()!=dt.date.fromisoformat(TARGET):raise RuntimeError('Forecast freeze requires Dec 4 Pacific time')
    out=HERE/'predictions_2026-12-04.jsonl'
    if out.exists():raise FileExistsError('Freeze exists; do not overwrite')
    score=get('score/2026-12-03'); ids=[g['id'] for g in score['games'] if g['gameType']==2]
    if not ids or any(g['gameState'] not in ('OFF','FINAL') for g in score['games'] if g['gameType']==2):raise RuntimeError('prior slate incomplete')
    history={g['id']:g for g in v1.load_games() if g['date']<TARGET}
    for gid in ids:
        d=get(f'gamecenter/{gid}/boxscore')
        if d['gameState'] not in ('OFF','FINAL') or d['gameDate']>=TARGET:raise ValueError('invalid prior game')
        sides={}
        for side in ['homeTeam','awayTeam']:
            team=d[side];goalies=d.get('playerByGameStats',{}).get(side,{}).get('goalies',[])
            sides[side]={'id':team['id'],'abbrev':team['abbrev'],'score':team['score'],'sog':team.get('sog'),'goalies':[{'id':q['playerId'],'starter':bool(q.get('starter')),'saves':q.get('saves'),'sa':q.get('shotsAgainst')} for q in goalies]}
        history[gid]={'id':gid,'date':d['gameDate'],'start':d['startTimeUTC'],**sides}
    games=sorted(history.values(),key=lambda g:(g['date'],g['id']))
    (HERE/'dec03_prior_boxes.json').write_text(json.dumps([history[i] for i in ids],sort_keys=True,indent=2)+'\n')
    rows,state=rows_and_state(games); model=fit(rows)
    with (HERE/'oos_predictions.csv').open() as f:earlier=[{'raw':float(r['raw']),'win':int(r['win'])} for r in csv.DictReader(f) if r['date']<TARGET]
    cal=calibrate_fit(earlier);schedule=get('schedule/'+TARGET); candidates=[]
    for day in schedule['gameWeek']:
        if day['date']!=TARGET:continue
        candidates=[g for g in day['games'] if g.get('gameType')==2 and g.get('gameScheduleState')=='OK']
    if not candidates:raise RuntimeError('No eligible games')
    now=dt.datetime.now(dt.timezone.utc); outrows=[]
    for g in sorted(candidates,key=lambda x:x['startTimeUTC']):
        start=dt.datetime.fromisoformat(g['startTimeUTC'].replace('Z','+00:00'))
        if start<=now or g.get('gameState') not in ('FUT','PRE'):raise RuntimeError('Slate includes started game; do not create incomplete freeze')
        x=state.features({'date':TARGET,'homeTeam':g['homeTeam'],'awayTeam':g['awayTeam']});raw=float(model.predict_proba([x])[0,1]);p=float(calibrate(cal,[raw])[0])
        outrows.append({'game_id':g['id'],'game_date':TARGET,'start_utc':g['startTimeUTC'],'known_at':now.isoformat(),'home':g['homeTeam']['abbrev'],'away':g['awayTeam']['abbrev'],'home_win_prob':p,'away_win_prob':1-p,'raw_home_win_prob':raw,'latest_completed_history_date':games[-1]['date'],'training_games':len(rows),'features':x,'history_sha256':hashlib.sha256(json.dumps(games,sort_keys=True,separators=(',',':')).encode()).hexdigest(),'model_sha256':sha(HERE/'model.py'),'generator_sha256':sha(HERE/'predict_today.py'),'oos_sha256':sha(HERE/'oos_predictions.csv'),'goalie_input':'last prior starter proxy; no confirmed starter or GSAx','paper_only':True})
    with out.open('x') as f:
        for r in outrows:f.write(json.dumps(r,sort_keys=True)+'\n')
    print('FROZEN',len(outrows),'known_at',now.isoformat())
if __name__=='__main__':main()
