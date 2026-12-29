"""Paper-only NHL v2 forward forecasts; fixed Dec 4 coefficients, no fitting."""
import datetime as dt, hashlib, json, math, os, shutil, sys, urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo
HERE=Path(__file__).resolve().parent
V2=HERE.parent/'2026-12-04_nhl_v2'
sys.path.insert(0,str(V2))
import model
PT=ZoneInfo('America/Los_Angeles')
PARAMS=HERE/'frozen_coefficients.json'
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def get(path):
    req=urllib.request.Request('https://api-web.nhle.com/v1/'+path,headers={'User-Agent':'nhl-price-free-research/2.0'})
    with urllib.request.urlopen(req,timeout=25) as f: return json.load(f)
def probability(x,p):
    if len(x)!=len(p['coef']) or any(not math.isfinite(float(v)) for v in x): raise ValueError('invalid features')
    z=p['intercept']+sum(c*(v-m)/s for v,m,s,c in zip(x,p['mean'],p['scale'],p['coef']))
    raw=1/(1+math.exp(-z)); clipped=min(1-1e-6,max(1e-6,raw))
    zc=p['cal_intercept']+p['cal_coef']*math.log(clipped/(1-clipped))
    return raw,1/(1+math.exp(-zc))
def check_dependencies(p):
    paths={'v2_model_sha256':V2/'model.py','v1_model_sha256':model.V1/'model.py','initial_data_sha256':model.V1/'games.json.gz','dec03_boxes_sha256':V2/'dec03_prior_boxes.json','oos_sha256':V2/'oos_predictions.csv'}
    for name,path in paths.items():
        if sha(path)!=p[name]: raise RuntimeError('frozen dependency changed: '+name)
def validate_slate(games,now):
    if not games: raise RuntimeError('No eligible regular-season games')
    if len({g['id'] for g in games})!=len(games): raise RuntimeError('duplicate game ID')
    for g in games:
        start=dt.datetime.fromisoformat(g['startTimeUTC'].replace('Z','+00:00'))
        if start<=now or g.get('gameState') not in ('FUT','PRE'): raise RuntimeError('Slate includes a started game; refusing partial freeze')
def compact_box(d):
    sides={}
    for side in ('homeTeam','awayTeam'):
        team=d[side]; goalies=d.get('playerByGameStats',{}).get(side,{}).get('goalies',[])
        sides[side]={'id':team['id'],'abbrev':team['abbrev'],'score':team['score'],'sog':team.get('sog'),'goalies':[{'id':q['playerId'],'starter':bool(q.get('starter')),'saves':q.get('saves'),'sa':q.get('shotsAgainst')} for q in goalies]}
    return {'id':d['id'],'date':d['gameDate'],'start':d['startTimeUTC'],**sides}
def run():
    if shutil.disk_usage('/').free<3*1024**3: raise RuntimeError('disk below 3 GiB; stop runner')
    now=dt.datetime.now(dt.timezone.utc); target=now.astimezone(PT).date()
    out=HERE/('predictions_'+target.isoformat()+'.jsonl')
    if out.exists(): raise FileExistsError('Freeze exists; refusing overwrite')
    p=json.loads(PARAMS.read_text()); check_dependencies(p)
    history={g['id']:g for g in model.v1.load_games() if g['date']<'2026-12-04'}
    for g in json.loads((V2/'dec03_prior_boxes.json').read_text()): history[g['id']]=g
    day=dt.date(2026,12,4)
    while day<target:
        date=day.isoformat(); daily=[g for g in get('score/'+date)['games'] if g.get('gameType')==2]
        if any(g.get('gameState') not in ('OFF','FINAL') for g in daily): raise RuntimeError('Prior slate incomplete: '+date)
        for g in daily:
            d=get('gamecenter/%s/boxscore'%g['id'])
            if d['id']!=g['id'] or d['gameState'] not in ('OFF','FINAL') or d['gameDate']!=date: raise RuntimeError('Prior box mismatch: '+str(g['id']))
            history[g['id']]=compact_box(d)
        day+=dt.timedelta(days=1)
    games=sorted(history.values(),key=lambda g:(g['date'],g['id'])); _,state=model.rows_and_state(games)
    schedule=get('schedule/'+target.isoformat()); days=[d for d in schedule['gameWeek'] if d['date']==target.isoformat()]
    if len(days)!=1: raise RuntimeError('Target date absent or duplicated in schedule')
    candidates=[g for g in days[0]['games'] if g.get('gameType')==2 and g.get('gameScheduleState')=='OK']
    now=dt.datetime.now(dt.timezone.utc); validate_slate(candidates,now)
    history_hash=hashlib.sha256(json.dumps(games,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    schedule_hash=hashlib.sha256(json.dumps(schedule,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    outrows=[]
    for g in sorted(candidates,key=lambda x:x['startTimeUTC']):
        x=state.features({'date':target.isoformat(),'homeTeam':g['homeTeam'],'awayTeam':g['awayTeam']}); raw,win=probability(x,p)
        outrows.append({'game_id':g['id'],'game_date':target.isoformat(),'start_utc':g['startTimeUTC'],'known_at':now.isoformat(),'home':g['homeTeam']['abbrev'],'away':g['awayTeam']['abbrev'],'home_win_prob':win,'away_win_prob':1-win,'raw_home_win_prob':raw,'features':x,'latest_completed_history_date':games[-1]['date'],'training_games':p['training_games'],'history_sha256':history_hash,'schedule_sha256':schedule_hash,'coefficients_sha256':sha(PARAMS),'model_sha256':p['v2_model_sha256'],'v1_model_sha256':p['v1_model_sha256'],'runner_sha256':sha(Path(__file__)),'goalie_input':'last prior starter proxy','paper_only':True})
    validate_slate(candidates,dt.datetime.now(dt.timezone.utc))
    content=''.join(json.dumps(row,sort_keys=True,allow_nan=False)+'\n' for row in outrows)
    with out.open('x') as f: f.write(content); f.flush(); os.fsync(f.fileno())
    print('FROZEN',len(outrows),target,now.isoformat(),flush=True)
if __name__=='__main__': run()
