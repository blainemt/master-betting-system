"""Export CFB research distributions; admission is explicit and defaults closed."""
import argparse
import datetime as dt
import json
import pickle
from pathlib import Path
import sys
import unicodedata
import re
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from models.v2.cfb.core import load,build,FEATURES
from models.v2.cfb.model import export_distribution
from models.v2.cfb.games import panel as game_panel,odds,COLS

HERE=Path(__file__).parent

def norm_name(name):
    from models.harness import norm_name as normalize
    return normalize(name)

def create(date):
    games,players=load();now=dt.datetime.now(dt.timezone.utc);slate=[g for g in games if g['date']==date and not g['completed'] and g.get('state') in (None, 'pre') and dt.datetime.fromisoformat(g['kickoff'].replace('Z','+00:00')) > now]
    if not slate:raise ValueError(f'missing unplayed CFB schedule for {date}')
    for name in ['models.pkl','games.pkl']:
        if not (HERE/'artifacts'/name).exists():raise ValueError(f'missing CFB artifact {name}; run train_eval.py')
    with (HERE/'artifacts/models.pkl').open('rb') as f:models=pickle.load(f)
    with (HERE/'artifacts/games.pkl').open('rb') as f:game_models=pickle.load(f)
    if not models or not all(k in game_models for k in ['margin','total']):raise ValueError('missing fitted CFB models')
    for bundle in models.values():
        for key in ['candidate','baseline']:
            if bundle[key]['train_max_date']>=date:raise ValueError('CFB artifact cutoff is not before target date')
    for obj in game_models.values():
        if obj['train_max_date']>=date:raise ValueError('CFB game artifact cutoff is not before target date')
    features=build([g for g in games if g['date']<date or g in slate],players,future_date=date)
    features=features[features.date==date]
    if features.empty:raise ValueError(f'missing eligible CFB player history for {date}')
    generated=dt.datetime.now(dt.timezone.utc).isoformat()
    payload={'generated':generated,'league':'cfb','date':date,'model_version':'cfb-c-research-v1','admitted_to_picks':False,'status':'RESEARCH ONLY: validation gates not passed; market-relative prop edge unproven','players':{},'abstentions':[]}
    identities={}
    for _,r in features.iterrows():identities.setdefault(norm_name(r.display),set()).add(r.player_id)
    ambiguous_names={k for k,v in identities.items() if len(v)>1}
    ambiguous_players=set(features.groupby('player_id').event.nunique().loc[lambda s:s>1].index)
    for name in sorted(ambiguous_names):payload['abstentions'].append({'normalized_name':name,'player_ids':sorted(identities[name]),'reason':'normalized name collision; no ambiguous identity export'})
    for pid in sorted(ambiguous_players):payload['abstentions'].append({'player_id':pid,'reason':'current roster matches multiple scheduled events'})
    for _,r in features.iterrows():
        if norm_name(r.display) in ambiguous_names or r.player_id in ambiguous_players:continue
        if r.market not in models:continue
        bundle=models[r.market];one=r.to_frame().T
        candidate=export_distribution(bundle['candidate'],one);baseline=export_distribution(bundle['baseline'],one)
        key=norm_name(r.display)
        if key in payload['players'] and payload['players'][key]['player_id']!=r.player_id:
            raise ValueError(f'normalized CFB name collision: {r.display}; refusing ambiguous export')
        p=payload['players'].setdefault(key,{'display':r.display,'player_id':r.player_id,'team':r.team_abbr,'team_id':r.team,'event_id':r.event,'markets':{},'inputs':{'used':{},'limitations':['current ESPN roster membership is not confirmed game-day active','reception share is not target share','prior QB leader change is not a current starter announcement','vacated usage proxy is not injury news','role position inferred from box category if ESPN position absent','weather and historical odds are missing, not observed zeroes']}})
        p['markets'][r.market]={**candidate,'unconfirmed':True,'admitted_to_picks':False,'model_incumbent':baseline,'market_relative_edge':'unproven: pseudo-line evidence only'}
        p['inputs']['used'][r.market]={k:float(r[k]) for k in FEATURES}
        game=next(g for g in slate if g['event']==r.event)
        p['inputs']['context']={'pregame_ESPN_odds':odds(game),'odds_used_by_model':False,'weather_used_by_model':False,'injury_report_available':False,'confirmed_active_available':False,'measured_targets_available':not bool(r.targets_missing),'snap_counts_available':False,'transfer_registry_available':False,'current_roster_available':any(t.get('roster') is not None for t in game['teams'] if t['id']==r.team),'current_QB_announcement_available':False}
        weather=ROOT/'data/raw/cfb/weather'/f'current_{r.event}.json'
        if weather.exists():
            p['inputs']['context']['forecast_cache']=str(weather.relative_to(ROOT))
            wb=json.loads(weather.read_text());hour=game['kickoff'][:13]+':00'
            times=wb.get('hourly',{}).get('time',[])
            if hour in times:
                index=times.index(hour)
                p['inputs']['context']['kickoff_hour_forecast']={k:v[index] for k,v in wb['hourly'].items() if k!='time'}
                p['inputs']['context']['forecast_units']=wb.get('hourly_units',{})
                p['inputs']['context']['forecast_hour_utc']=hour
        athlete=next((a for t in game['teams'] if t['id']==r.team for a in t.get('roster',[]) if str(a['id'])==r.player_id),None)
        if athlete:
            p['inputs']['context']['roster_status']=athlete.get('status')
            p['inputs']['context']['roster_injuries']=athlete.get('injuries',[])
            p['inputs']['context']['roster_position']=athlete.get('position',{}).get('abbreviation')
    if not payload['players']:raise ValueError('CFB models match no eligible scheduled players')
    scheduled_teams={t['id'] for g in slate for t in g['teams']};covered={p['team_id'] for p in payload['players'].values()}
    payload['abstentions'].extend({'team_id':t,'reason':'no eligible prior-three-appearance players'} for t in sorted(scheduled_teams-covered))
    exported_ids={p['player_id'] for p in payload['players'].values()}
    for game in slate:
        for team in game['teams']:
            for athlete in team.get('roster',[]):
                pid=str(athlete['id'])
                if pid not in exported_ids and pid not in ambiguous_players and norm_name(athlete.get('displayName','')) not in ambiguous_names:
                    payload['abstentions'].append({'player_id':pid,'display':athlete.get('displayName'),'team_id':team['id'],'reason':'no matched eligible three-appearance market history'})
    game_rows=game_panel([g for g in games if g['date']<date or g in slate]);game_rows=game_rows[game_rows.date==date]
    game_payload={'generated':generated,'league':'cfb','date':date,'model_version':'cfb-c-games-research-v1','admitted_to_picks':False,'status':'MARKET ONLY; independent research distributions are not pick probabilities','games':[]}
    for _,r in game_rows.iterrows():
        g=next(g for g in slate if g['event']==r.event)
        item={'event_id':r.event,'home_team_id':r.home_id,'away_team_id':r.away_id,'kickoff':g['kickoff'],'market_only':True,'admitted_to_picks':False,'market':odds(g),'research_distributions':{},'inputs':{k:float(r[k]) for k in COLS}}
        for target,obj in game_models.items():
            item['research_distributions'][target]={'family':'ridge_gaussian','mean':float(obj['estimator'].predict(r.to_frame().T[COLS])[0]),'sd':obj['sd'],'train_max_date':obj['train_max_date'],'research_only':True}
        item['model_incumbent']={'spread_nv':item['market'].get('spread_nv'),'total_nv':item['market'].get('total_nv'),'source':'ESPN market no-vig; unavailable if both-side prices absent'}
        game_payload['games'].append(item)
    if not game_payload['games']:raise ValueError('missing CFB game feature rows')
    return payload,game_payload

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--date',required=True);args=ap.parse_args()
    try:
        dt.date.fromisoformat(args.date)
        # Complete validation and serialization before creating either output.
        props,games=create(args.date);texts=[json.dumps(x,indent=2,allow_nan=False) for x in [props,games]]
    except (ValueError,FileNotFoundError,KeyError,TypeError) as exc:
        print(f'CFB no output: {exc}',file=sys.stderr);return 1
    dest=ROOT/'data/predictions';dest.mkdir(exist_ok=True)
    paths=[dest/f'cfb_{args.date}.json',dest/f'cfb_games_{args.date}.json']
    for path,txt in zip(paths,texts):
        tmp=path.with_suffix('.tmp');tmp.write_text(txt);tmp.replace(path)
    print(f'CFB {args.date}: {len(props["players"])} research players, {len(games["games"])} games; props NO GO, games MARKET ONLY')
    return 0

if __name__=='__main__':raise SystemExit(main())
