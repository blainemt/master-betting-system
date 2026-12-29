#!/usr/bin/env python3
"""Freeze *independent*, unpromoted college score distributions before game start.

Reads existing on-disk data only. No market reads; never overwrites a freeze. This
is not an R383-committed ledger and is not permission to bet. Missing current
box scores or a stale CFB schedule cause the affected sport to be omitted.
"""
import argparse, datetime as dt, hashlib, json, pickle, sys
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd

HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1]
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'research/cbb'))
from model import RatingEngine,apply_calibrator,gt_probability
from prepare import normalize_board
from models.v2.cfb.games import panel,COLS
from shadow_cbb_v2 import cbb_v2_shadow
from shadow_cfb_v2 import cfb_v2_shadow
from refresh_shadow_inputs import refresh
PT=ZoneInfo('America/Los_Angeles')

def now():return dt.datetime.now(dt.timezone.utc)
def day_of(timestamp):return pd.Timestamp(timestamp).tz_convert(PT).date().isoformat()
def event_days(prefix):
    events={}
    for p in sorted(HERE.glob('scoreboard_'+prefix+'_*.json')):
        for event in json.loads(p.read_text()).get('events',[]):events[event['id']]=event
    # A cached summary may be newer than the day's initial scoreboard.
    folder=HERE/('summaries' if prefix=='cbb' else 'cfb_summaries')
    if folder.exists():
        for path in folder.glob('*.json'):
            try:
                h=json.loads(path.read_text())['header'];c=h['competitions'][0];status=c['status'];t=status['type']
                existing=events.get(str(h['id']),{})
                if existing.get('status',{}).get('type',{}).get('completed'):continue
                if not (t.get('completed') and str(t.get('name','')).startswith('STATUS_FINAL')):continue
                status=dict(status);status.setdefault('period',max((len(x.get('linescores',[])) for x in c['competitors']),default=2))
                c=dict(c);c['status']=status
                competitors=[]
                for competitor in c['competitors']:
                    competitor=dict(competitor);lines=[]
                    for line in competitor.get('linescores',[]):
                        try:lines.append({'value':float(line.get('value',line.get('displayValue')))})
                        except (TypeError,ValueError):pass
                    competitor['linescores']=lines;competitors.append(competitor)
                c['competitors']=competitors
                events[str(h['id'])]={'id':str(h['id']),'date':c['date'],'season':h['season'],'competitions':[c],'status':status,'name':events.get(str(h['id']),{}).get('name','')}
            except (KeyError,ValueError,TypeError,IndexError):continue
    return events

def cbb_panel():
    old=pd.read_parquet(ROOT/'data/cbb/games.parquet');players=pd.read_parquet(ROOT/'data/cbb/participation.parquet')
    events=event_days('cbb'); normal=normalize_board({'events':list(events.values())});board=pd.DataFrame(normal)
    if board.empty:raise ValueError('CBB board unavailable')
    board['start_utc']=pd.to_datetime(board.start_utc,utc=True);board['game_day']=board.start_utc.map(day_of)
    board['possessions']=np.nan;board['minutes']=40+5*(pd.to_numeric(board.periods,errors='coerce').fillna(2)-2).clip(lower=0)
    board['tempo']=np.nan;board['box_valid']=False
    new_players=[]
    for idx,row in board[board.final].iterrows():
        p=HERE/'summaries'/f'{row.game_id}.json'
        if not p.exists():continue
        try:
            box=json.loads(p.read_text()); est=[]
            for team in box.get('boxscore',{}).get('teams',[]):
                st={s['name']:s['displayValue'] for s in team.get('statistics',[])}
                est.append(float(st['fieldGoalsMade-fieldGoalsAttempted'].split('-')[1])-float(st['offensiveRebounds'])+float(st['turnovers'])+.475*float(st['freeThrowsMade-freeThrowsAttempted'].split('-')[1]))
            if len(est)==2:
                poss=sum(est)/2;tempo=poss*40/row.minutes
                if 35<=poss<=130 and 40<=tempo<=100:
                    board.loc[idx,['possessions','tempo','box_valid']]=[poss,tempo,True]
            for team in box.get('boxscore',{}).get('players',[]):
                for group in team.get('statistics',[]):
                    if 'MIN' not in group.get('names',[]):continue
                    i=group['names'].index('MIN')
                    for a in group.get('athletes',[]):
                        try:
                            mins=float(a['stats'][i]);
                            if mins>0:new_players.append({'season':2027,'game_id':int(row.game_id),'team_id':int(team['team']['id']),'athlete_id':int(a['athlete']['id']),'minutes':mins})
                        except (ValueError,IndexError,KeyError,TypeError):pass
        except (ValueError,KeyError,IndexError,TypeError):continue
    # Preserve known valid old boxes when board updates an already known game.
    older=old.set_index('game_id');new=board.set_index('game_id')
    # An old pregame board must not erase a final already present in v1 data.
    prior_final=older['final'].reindex(new.index).fillna(False).astype(bool);new_final=new['final'].fillna(False).astype(bool);restore=prior_final & ~new_final
    for col in ['final','state','home_score','away_score','home_h1','away_h1','periods']:
        new.loc[restore,col]=older[col].reindex(new.index)[restore]
    for col in ['home_conference','away_conference','possessions','tempo','box_valid']:
        if col=='box_valid':
            original=older[col].reindex(new.index).fillna(False).astype(bool);new[col]=new[col].fillna(False).astype(bool)|original
        else:new[col]=new[col].combine_first(older[col].reindex(new.index))
    games=pd.concat([older.drop(index=new.index,errors='ignore'),new]).reset_index()
    games['start_utc']=pd.to_datetime(games.start_utc,utc=True);games['game_day']=games.start_utc.map(day_of)
    if new_players:players=pd.concat([players,pd.DataFrame(new_players)]).drop_duplicates(['game_id','team_id','athlete_id'],keep='last')
    return games,players,events

def cbb_features(target):
    games,players,events=cbb_panel()
    current=games[(games.season==2027)&games.final&(games.game_day<target)]
    valid=int(current.box_valid.sum());n=len(current)
    if n<50 or valid/max(n,1)<.90:raise ValueError(f'CBB final box coverage too low: {valid}/{n}; collect summaries first')
    slate=games[(games.season==2027)&(games.game_day==target)&(~games.final)&(games.start_utc>pd.Timestamp(now()))]
    if slate.empty:raise ValueError('no verified future CBB events in cached board')
    # Targets must be represented by a current scoreboard, not a stale schedule alone.
    slate=slate[slate.game_id.astype(str).isin(events)]
    if slate.empty:raise ValueError('no future CBB events in current scoreboard')
    engine=RatingEngine(games,players)
    for season in sorted(int(s) for s in games.season.unique() if int(s)<2027):
        before=games[(games.season==season)&games.final&(games.game_day<target)]
        if len(before):engine.previous=engine.fit(season,target,before)
    forecasts=cbb_v2_shadow(engine,games,slate,target)
    return forecasts,{'games':n,'valid_box_games':valid}

def cfb_features(target):
    events=event_days('cfb'); games=[]
    for e in events.values():
        try:
            c=e['competitions'][0];status=c.get('status',e['status'])['type'];start=pd.Timestamp(e['date']); day=day_of(start)
            sides=[]
            for s in c['competitors']:
                sides.append({'id':str(s['team']['id']),'abbr':s['team'].get('abbreviation',''),'home':s['homeAway']=='home','score':float(s['score']) if status.get('completed') and status.get('name','').startswith('STATUS_FINAL') else None,'stats':{}})
            if len(sides)!=2:continue
            sides.sort(key=lambda t: not t['home'])
            games.append({'event':e['id'],'date':day,'season':e['season']['year'],'completed':bool(status.get('completed') and status.get('name','').startswith('STATUS_FINAL')),'neutral':bool(c.get('neutralSite')),'teams':sides,'odds':[],'start_utc':start.isoformat(),'label':e['name']})
        except (KeyError,TypeError,ValueError):continue
    slate=[g for g in games if g['date']==target and not g['completed'] and pd.Timestamp(g['start_utc'])>pd.Timestamp(now())]
    if not slate:raise ValueError('no verified future CFB events in cached board')
    return cfb_v2_shadow(target,slate)

def main():
    a=argparse.ArgumentParser();a.add_argument('--date',required=True);a.add_argument('--no-network',action='store_true',help='use only already cached inputs');a.add_argument('--addendum',action='store_true',help='write a separately named v2 freeze without changing the first freeze');args=a.parse_args();target=dt.date.fromisoformat(args.date).isoformat()
    if target<now().astimezone(PT).date().isoformat():raise SystemExit('Refusing to create a backdated forecast')
    out=HERE/'shadow'/f"{target}{'-v2' if args.addendum else ''}.json";out.parent.mkdir(exist_ok=True)
    if out.exists():raise SystemExit(f'Freeze exists, refusing to overwrite: {out}')
    refresh_info={'status':'cached_only'} if args.no_network else refresh(target)
    rows=[];diagnostics={}
    for sport,fn in [('cbb',cbb_features),('cfb',cfb_features)]:
        try:r,coverage=fn(target);rows.extend(r);diagnostics[sport]={'status':'ok','coverage':coverage,'n_forecasts':len(r)}
        except (ValueError,KeyError,FileNotFoundError,TypeError) as e:diagnostics[sport]={'status':'omitted','reason':str(e)}
    rows=[r for r in rows if pd.Timestamp(r['start_utc'])>pd.Timestamp(now())]
    if not rows:raise SystemExit('No eligible forecasts; '+json.dumps(diagnostics))
    payload={'generated_utc':now().isoformat(),'date_pacific':target,'version':'college-v2-research-shadow-2026-11-28','unpromoted':True,'live_use_forbidden':True,'custody':'exclusive local freeze; not a committed R383 ledger','market_prices_used':False,'source_refresh':refresh_info,'diagnostics':diagnostics,'forecasts':rows}
    data=(json.dumps(payload,indent=2,allow_nan=False)+'\n').encode()
    with out.open('xb') as f:f.write(data)
    digest=hashlib.sha256(data).hexdigest()
    with out.with_suffix('.sha256').open('x') as f:f.write(digest+'  '+out.name+'\n')
    print(f'{len(rows)} unpromoted forecasts frozen to {out}; sha256={digest}; omitted={[s for s,d in diagnostics.items() if d["status"]!="ok"]}')
if __name__=='__main__':main()
