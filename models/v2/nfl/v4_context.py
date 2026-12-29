"""Cached public pregame context. Explanatory only until the v4 OOS gate passes."""
import json,math
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
import core
from v4_data import CACHE,cached_get
PT=ZoneInfo('America/Los_Angeles')
_RANK_CACHE={}
_INJURY_CACHE={}
_TEAM_USAGE_CACHE={}
ALIASES={'LAR':'LA','WSH':'WAS'}

def number(value):
 try:
  v=float(str(value).replace('o','').replace('u',''));return v if math.isfinite(v) else None
 except (ValueError,TypeError):return None

def load_json(path):return json.loads(path.read_text()) if path else {}

def game_context(date,games,issuance=None):
 issuance=issuance or datetime.now(timezone.utc).strftime('%Y%m%dT%H%MZ')
 # One distinct observation per run minute; cached bytes are immutable.
 score=cached_get(f'scoreboard_{date}_{issuance}.json',f'https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard?dates={date.replace("-","")}')
 payload=load_json(score);events={}
 for e in payload.get('events',[]):
  c=e['competitions'][0];stamp=datetime.fromisoformat(c['date'].replace('Z','+00:00'))
  if stamp.astimezone(PT).date().isoformat()!=date:continue
  home=next(x for x in c['competitors'] if x['homeAway']=='home');away=next(x for x in c['competitors'] if x['homeAway']=='away')
  pair=tuple(ALIASES.get(x['team']['abbreviation'],x['team']['abbreviation']) for x in (home,away));events[pair]=(e,c,stamp)
 out={}
 for g in games.itertuples():
  match=events.get((g.home_team,g.away_team))
  z=dict(source='public ESPN scoreboard',cache=str(score.relative_to(core.ROOT)) if score else None,verified_schedule=bool(match),total=None,home_spread=None,home_implied=None,away_implied=None,wind_mph=None,temp_f=None,precip_mm=None,roof=None,forecast_issued_at=None,weather_reason='No matched public event')
  if not match:out[g.game_id]=z;continue
  e,c,stamp=match;z['espn_event_id']=e['id'];z['kickoff_utc']=stamp.isoformat();z['kickoff_pt']=stamp.astimezone(PT).isoformat()
  z['home_team_name']=next(x['team']['displayName'] for x in c['competitors'] if x['homeAway']=='home');z['away_team_name']=next(x['team']['displayName'] for x in c['competitors'] if x['homeAway']=='away')
  z['pregame']=not bool(e.get('status',{}).get('type',{}).get('completed')) and datetime.now(timezone.utc)<stamp
  odds=next(iter(c.get('odds',[])),{});z['total']=number(odds.get('overUnder'));z['home_spread']=number(odds.get('pointSpread',{}).get('home',{}).get('close',{}).get('line'))
  if z['home_spread'] is None:
   # ESPN details are favored-team signed; never assume spread field is home signed.
   favorite=odds.get('homeTeamOdds',{}).get('favorite')
   v=number(odds.get('spread'));z['home_spread']=(-abs(v) if favorite else abs(v)) if v is not None and favorite is not None else None
  if z['total'] is not None and z['home_spread'] is not None:
   z['home_implied']=(z['total']-z['home_spread'])/2;z['away_implied']=(z['total']+z['home_spread'])/2
  opening_spread=number(odds.get('pointSpread',{}).get('home',{}).get('open',{}).get('line'));opening_total=number(odds.get('total',{}).get('over',{}).get('open',{}).get('line'))
  z['spread_movement']=z['home_spread']-opening_spread if z['home_spread'] is not None and opening_spread is not None else None
  z['total_movement']=z['total']-opening_total if z['total'] is not None and opening_total is not None else None
  v=c.get('venue',{});z['roof']='indoor' if v.get('indoor') else 'outdoor_or_unknown_roof';z['venue']=v.get('fullName')
  if v.get('indoor'):
   z['weather_reason']='ESPN indoor venue; outdoor forecast excluded';out[g.game_id]=z;continue
  venue=cached_get(f'venue_league_{v.get("id")}.json',f'https://sports.core.api.espn.com/v2/sports/football/leagues/nfl/venues/{v.get("id")}') if v.get('id') else None
  loc=load_json(venue);lat=loc.get('latitude');lon=loc.get('longitude')
  if lat is None or lon is None:
   from urllib.parse import quote
   city=v.get('address',{}).get('city')
   geo=cached_get(f'geocode_{v.get("id")}.json','https://geocoding-api.open-meteo.com/v1/search?name='+quote(city or '')+'&count=10&language=en&format=json&countryCode=US') if city else None
   hits=[x for x in load_json(geo).get('results',[]) if x.get('country_code')=='US']
   if hits:
    lat=hits[0]['latitude'];lon=hits[0]['longitude'];z['coordinate_precision']='ESPN venue city center; approximate stadium-area forecast';z['coordinate_source']=str(geo.relative_to(core.ROOT))
  if lat is None or lon is None:z['weather_reason']='Public venue coordinates unavailable';out[g.game_id]=z;continue
  z['latitude']=lat;z['longitude']=lon
  url=f'https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&hourly=temperature_2m,precipitation,wind_speed_10m&temperature_unit=fahrenheit&wind_speed_unit=mph&timezone=UTC&start_date={stamp.date().isoformat()}&end_date={stamp.date().isoformat()}'
  weather=cached_get(f'weather_{e["id"]}_{issuance}.json',url);w=load_json(weather);hour=w.get('hourly',{});times=hour.get('time',[]);key=stamp.strftime('%Y-%m-%dT%H:00')
  if key in times:
   i=times.index(key);z.update(wind_mph=number(hour['wind_speed_10m'][i]),temp_f=number(hour['temperature_2m'][i]),precip_mm=number(hour['precipitation'][i]),forecast_issued_at=json.loads((CACHE/(weather.name+'.receipt.json')).read_text())['fetched_at'],weather_reason='Forecast fetched before kickoff; hour containing kickoff; provider model run time not supplied',weather_cache=str(weather.relative_to(core.ROOT)))
  else:z['weather_reason']='Forecast unavailable for kickoff hour'
  out[g.game_id]=z
 return out

def injury_context(display,team_name,kickoff):
 issuance=datetime.now(timezone.utc).strftime('%Y%m%dT%H%MZ')
 if issuance not in _INJURY_CACHE:
  path=cached_get(f'injuries_current_{issuance}.json','https://site.api.espn.com/apis/site/v2/sports/football/nfl/injuries')
  _INJURY_CACHE[issuance]=(load_json(path),str(path.relative_to(core.ROOT)) if path else None)
 payload,path=_INJURY_CACHE[issuance];byname={}
 for team in payload.get('injuries',[]):
  if team.get('displayName')!=team_name:continue
  for r in team.get('injuries',[]):
   try:
    stamp=datetime.fromisoformat(r['date'].replace('Z','+00:00'))
    if stamp>datetime.now(timezone.utc) or (kickoff and stamp>=datetime.fromisoformat(kickoff)):continue
   except (KeyError,ValueError,TypeError):continue
   name=core.norm_name(r.get('athlete',{}).get('displayName',''))
   if name not in byname or stamp.isoformat()>byname[name]['published_at']:
    byname[name]=dict(status=r.get('status'),published_at=stamp.isoformat(),comment=r.get('shortComment'))
 own=byname.get(core.norm_name(display));absent=[dict(player=name,**r) for name,r in byname.items() if str(r['status']).lower() in ('out','doubtful','injured reserve') and name!=core.norm_name(display)]
 return dict(own=own,teammates_absent=absent,source_cache=path,source_timestamp=payload.get('timestamp'),note='Current public pregame reports; no unvalidated usage redistribution is applied. Missing own report is unknown, not confirmed healthy.')

def player_inputs(row,raw,games,context,model_cols,injury_meta=None):
 h=raw[raw.player_id.eq(row.player_id)&raw.date.lt(row.date)].sort_values('date');s=h[h.season.eq(row.season)];g=games.loc[row.game_id];home=row.team==g.home_team;opp=g.away_team if home else g.home_team
 stats={stat:{'L3':float(s[stat].tail(3).mean()) if len(s) else None,'L5':float(s[stat].tail(5).mean()) if len(s) else None,'season':float(s[stat].mean()) if len(s) else None,'n':len(s)} for stat in ('targets','receptions','receiving_yards','attempts','passing_yards','carries','rushing_yards')}
 stat=core.MARKETS[row.market][0];den='carries' if row.market=='player_rush_yds' else 'attempts' if row.market=='player_pass_yds' else 'targets'
 # Prior position allowed rates, with 50 exposure shrinkage; lower rank = fewer allowed.
 cachekey=(row.date,row.position,stat,den)
 if cachekey not in _RANK_CACHE:
  prior=raw[raw.date.lt(row.date)&raw.position.eq(row.position)].copy()
  hh=prior.game_id.map(games.home_team);aa=prior.game_id.map(games.away_team)
  prior['defense']=np.where(prior.team.eq(hh),aa,hh)
  ranks={}
  if stat!=den and len(prior):
   rates=prior.groupby('defense')[[stat,den]].sum();league=prior[stat].sum()/max(prior[den].sum(),1)
   ranks=((rates[stat]+50*league)/(rates[den]+50)).rank(method='min').to_dict()
  _RANK_CACHE[cachekey]=ranks
 rank=int(_RANK_CACHE[cachekey][opp]) if opp in _RANK_CACHE[cachekey] else None
 injuries=injury_context(row.player_display_name,context.get('home_team_name' if home else 'away_team_name'),context.get('kickoff_utc'))
 usagekey=(row.date,row.team)
 if usagekey not in _TEAM_USAGE_CACHE:
  t=raw[raw.team.eq(row.team)&raw.date.lt(row.date)].copy()
  t=t[pd.to_datetime(t.date).ge(pd.Timestamp(row.date)-pd.Timedelta(days=90))]
  recent=t.sort_values('date').groupby('player_id',sort=False).tail(5)
  means=recent.groupby(['player_id','player_display_name'])[['targets','carries','attempts']].mean() if len(recent) else pd.DataFrame()
  _TEAM_USAGE_CACHE[usagekey]=means
 means=_TEAM_USAGE_CACHE[usagekey];absent={x['player'] for x in injuries['teammates_absent']};injuries['prior_share_of_reported_absent']={}
 for volume in ('targets','carries'):
  if len(means):
   vals=means[volume];missing=[i for i in vals.index if core.norm_name(i[1]) in absent]
   injuries['prior_share_of_reported_absent'][volume]=float(vals.loc[missing].sum()/max(vals.sum(),1)) if missing else 0.
   leader=vals.idxmax()[1];injuries['prior_top_'+volume]=leader;injuries['prior_top_'+volume+'_out']=core.norm_name(leader) in absent
 if len(means):
  qb=means.attempts.idxmax()[1];injuries['recent_qb']=qb;injuries['recent_qb_reported_out']=core.norm_name(qb) in absent
 return dict(current_injuries=injuries,form=stats,form_L3=stats[stat]['L3'],form_L5=stats[stat]['L5'],snap_pct_L3=float(s.snap.tail(3).mean()) if len(s) else None,snap_pct_L8=float(s.snap.tail(8).mean()) if len(s) else None,target_share=float(s.target_share.tail(3).mean()) if len(s) else None,air_yards_share=float(s.air_yards_share.tail(3).mean()) if len(s) else None,route_proxy=float(row.snap_ewma*row.team_attempts),route_proxy_note='snaps x prior team attempts; not measured routes',opp_def_rank=rank,implied_total=context.get('home_implied' if home else 'away_implied'),spread=context.get('home_spread') if home else (-context['home_spread'] if context.get('home_spread') is not None else None),wind=context.get('wind_mph'),temp=context.get('temp_f'),precip=context.get('precip_mm'),weather=context,rest_days=float(row.rest),bye=bool(row.rest>=12),short_week=bool(row.rest<=5),home=bool(home),injuries_adjusted=bool((injury_meta or {}).get('vacated_adj',0)),injury_evidence=injury_meta or {},qb_change=None,qb_change_reason='No verified pregame starter announcement',new_team=bool(len(h) and h.iloc[-1].team!=row.team),travel_distance_km=None,time_zones_crossed=None,travel_reason='No verified itinerary; not fabricated',neutral_pass_rate=None,neutral_pass_rate_reason='Prior aggregate pass fraction is not neutral-situation rate',line_movement=dict(spread=context.get('spread_movement'),total=context.get('total_movement')),selected_model_columns=list(model_cols),unpromoted_context_note='Additional context is explanatory. Only selected artifact columns and existing approved signal correction affect the incumbent mean. Missing inputs are unknown, never fabricated.')
