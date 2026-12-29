#!/usr/bin/env python3
"""Forward-only, read-only source collector. No venue/account or settlement access."""
import argparse
import datetime as dt
import fcntl
import hashlib
import json
import math
import os
import sqlite3
import time
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[5]
HERE = Path(__file__).resolve().parent
PT = ZoneInfo('America/Los_Angeles')
UTC = dt.timezone.utc
START = dt.datetime(2026, 12, 3, tzinfo=PT).astimezone(UTC)

def timestamp(value):
    if not value:
        raise ValueError('missing timestamp')
    d = dt.datetime.fromisoformat(str(value).replace('Z', '+00:00'))
    if d.tzinfo is None:
        raise ValueError('timestamp has no timezone')
    return d.astimezone(UTC)

def ro(path):
    c = sqlite3.connect('file:' + str(path) + '?mode=ro', uri=True, timeout=5)
    c.row_factory = sqlite3.Row
    c.execute('PRAGMA query_only=ON')
    return c

def norm(s):
    return ' '.join(''.join(c.lower() if c.isalnum() else ' ' for c in str(s or '')).split())

def team_for_leg(q, event, prediction):
    market = q['market']
    if market == 'TOTAL':
        return event['home_abbr']
    if market == 'SPREAD':
        try:
            title = json.loads(q['raw_json'] or '{}').get('yes_sub_title', '')
            name, sep, _ = title.partition(' wins by over ')
            if not sep: return None
            aliases={'los angeles l':'lakers','los angeles c':'clippers'}
            hits = [event[x+'_abbr'] for x in ('home','away') if norm(name) and (norm(name) in (norm(event[x]), norm(event[x+'_abbr'])) or norm(event[x]).startswith(norm(name)+' ') or (norm(name) in aliases and norm(event[x]).endswith(aliases[norm(name)])))]
            return hits[0] if len(hits) == 1 else None
        except (ValueError, TypeError):
            return None
    if market.startswith('PROP:') and prediction:
        team = prediction.get('team')
        return team if team in (event['home_abbr'], event['away_abbr']) else None
    return None

def fatigue(team, event, schedule, decision):
    """Use only rows with source timestamps <= decision; lack of coverage fails closed."""
    if not team or not event.get('schedule_complete_since'):
        return None
    tip = timestamp(event['start_utc'])
    day = tip.astimezone(PT).date()
    complete = dt.date.fromisoformat(event['schedule_complete_since'])
    if complete > day - dt.timedelta(days=6):
        return None
    games = []
    for g in schedule:
        if timestamp(g['known_at']) > decision: raise ValueError('future schedule record')
        if team not in (g['home_abbr'],g['away_abbr']): continue
        st = timestamp(g['start_utc'])
        if st >= tip: continue
        if not g.get('completed'): return None
        if st + dt.timedelta(hours=4) > decision:
            # An earlier game may still be underway.
            return None
        games.append((st, g['home_abbr'] == team))
    games.sort(reverse=True)
    dates = [g[0].astimezone(PT).date() for g in games]
    b2b = int(day - dt.timedelta(days=1) in dates)
    count6 = sum(day-dt.timedelta(days=6) <= d < day for d in dates)
    if event['home_abbr'] == team:
        trip = 0
    else:
        trip = 1
        for _, home in games:
            if home: break
            trip += 1
        else:
            return None
    return {'value': 0.5*b2b + 0.3*(count6-3) + 0.2*trip,
            'b2b': b2b, 'games_last_6_days': count6, 'road_trip_game': trip,
            'known_at': decision.isoformat(), 'schedule_complete_since': complete.isoformat()}

def probability(q, prediction, side, ask, now):
    """Frozen engine calibration weights, cap and missing model fallback."""
    model = None
    forecast_at = None
    if q['market'].startswith('PROP:') and prediction:
        try:
            forecast_at = timestamp(prediction['forecast_built_at'])
            features_asof = prediction.get('market_features_asof')
            if forecast_at > now or not features_asof or dt.date.fromisoformat(features_asof[:10]) >= now.astimezone(PT).date():
                raise ValueError('forecast timestamp or feature date')
            pmf = prediction['pmf']
            strike = float(q['threshold'])
            if not math.isfinite(strike) or any(float(p) < 0 for p in pmf) or abs(sum(map(float,pmf))-1)>1e-3:
                raise ValueError('invalid pmf')
            yes = sum(float(p) for n,p in enumerate(pmf) if n >= strike)
            model = yes if side == 'yes' else 1-yes
        except (ValueError, TypeError, KeyError):
            model = None
            forecast_at = None
    weight = 0.13 if q['market'].startswith('PROP:') else 0.0
    usable = model is not None and .05+1e-12 < model < .95
    base = weight*model + (1-weight)*ask if usable and weight else ask
    return base, model, forecast_at.isoformat() if forecast_at else None

def load_predictions(event, now):
    day = timestamp(event['start_utc']).astimezone(PT).date()
    path = ROOT/'data'/'predictions'/('nba_'+day.isoformat()+'.json')
    try:
        obj = json.loads(path.read_text())
        if timestamp(obj['generated']) > now: return {}
        out = {}
        for name, p in obj['players'].items():
            if str(p.get('event_id')) != str(event['event_id']): continue
            for key, v in p.get('markets', {}).items():
                if 'pmf' not in v: continue
                d = dict(team=p.get('team'), forecast_built_at=p.get('forecast_built_at'),
                         market_features_asof=v.get('features_asof'), pmf=v['pmf'])
                out[(norm(name), key)] = d
        return out
    except (OSError, ValueError, KeyError, TypeError):
        return {}

PROP_MAP = {f'PROP:{x}': x for x in ('player_points','player_rebounds','player_assists',
            'player_threes','player_points_rebounds_assists','player_points_assists')}

def append_new(path, records):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'a+', encoding='utf-8') as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        f.seek(0)
        keys = set()
        for line in f:
            try:
                r = json.loads(line); keys.add((r['ticker'],r['side']))
            except (ValueError,KeyError):
                raise ValueError('invalid existing log; refusing to append')
        n=0
        for r in records:
            k=(r['ticker'],r['side'])
            if k in keys: continue
            f.write(json.dumps(r, sort_keys=True, allow_nan=False)+'\n')
            keys.add(k); n+=1
        f.flush(); os.fsync(f.fileno())
        return n

def schedule_from_sources(master, now):
    """Current point-in-time schedule, checked against the independent fixture list."""
    earliest = (now.astimezone(PT).date() - dt.timedelta(days=35)).isoformat()
    latest = (now.astimezone(PT).date() + dt.timedelta(days=4)).isoformat()
    source=ro(ROOT/'data/game_lines.db')
    fixtures=[dict(r) for r in source.execute("SELECT source_event_id,game_date,home,away FROM game_events WHERE sport='NBA' AND season=2026 AND game_date>=? AND game_date<?",(earliest,latest))]
    source.close()
    rows=master.execute("SELECT event_id,start_utc,home,away,home_abbr,away_abbr,updated_at,completed FROM events WHERE league='nba' AND start_utc>=? AND start_utc<?",(earliest,latest))
    events={str(r['event_id']):dict(r) for r in rows}
    return fixtures,events

def team_schedule(team, event, decision, sources):
    fixtures,events=sources
    day=timestamp(event['start_utc']).astimezone(PT).date()
    start=day-dt.timedelta(days=30)
    full=event['home'] if team==event['home_abbr'] else event['away']
    prior=sorted([f for f in fixtures if (f['home']==full or f['away']==full) and start<=dt.date.fromisoformat(f['game_date'])<day],key=lambda f:f['game_date'],reverse=True)
    needed=[]; found_home=(event['home_abbr']==team)
    for f in prior:
        if dt.date.fromisoformat(f['game_date'])<day-dt.timedelta(days=6) and found_home: break
        needed.append(f)
        if f['home']==full:found_home=True
    if not found_home or not needed: return None
    history=[]
    for f in needed:
        r=events.get(str(f['source_event_id']))
        if not r or not r['completed'] or not r['updated_at'] or timestamp(r['updated_at'])>decision:return None
        history.append({'start_utc':r['start_utc'],'home_abbr':r['home_abbr'],'away_abbr':r['away_abbr'],'known_at':r['updated_at'],'completed':True})
    e=dict(event, schedule_complete_since=(day-dt.timedelta(days=6)).isoformat())
    value=fatigue(team,e,history,decision)
    if value: value.update(source_published_at=decision.isoformat(), latest_schedule_update=max(r['known_at'] for r in history), source='master events cross-checked against game_lines NBA fixtures',fixture_count=len(needed))
    return value

def fitted_probability(base, feature, side, coefficients):
    if feature is None: return None
    b=coefficients.get('A2_'+side,{})
    if not isinstance(b,dict) or b.get('status')!='FITTED' or not b.get('population_sd'):
        return None
    z=(feature['value']-b['mean'])/b['population_sd']
    logit=math.log(base/(1-base))+b['beta']*z
    return 1/(1+math.exp(-max(-35,min(35,logit))))

def collect(now, output, schedule_path=None):
    now=timestamp(now.isoformat())
    master=ro(ROOT/'data/master.db'); snap=ro(ROOT/'data/snapshots.db')
    # Only schedule and quote fields are selected; no settlement or score columns.
    rows=master.execute("SELECT event_id,start_utc,home,away,home_abbr,away_abbr,updated_at FROM events WHERE league='nba' AND start_utc>=? AND start_utc<=?", ((now+dt.timedelta(minutes=30)).isoformat(),(now+dt.timedelta(days=3)).isoformat())).fetchall()
    records=[]
    source_schedule = schedule_from_sources(master, now)
    raw_betas=(HERE/'betas.json').read_bytes()
    betas_hash=hashlib.sha256(raw_betas).hexdigest()
    coefficients=json.loads(raw_betas).get('coefficients',{})
    schedule_doc = None
    if schedule_path:
        schedule_doc = json.loads(schedule_path.read_text())
        if timestamp(schedule_doc['published_at']) > now:
            raise ValueError('schedule published after decision')
    for row in rows:
        e=dict(row)
        try:
            tip=timestamp(e['start_utc'])
            if tip < START or tip-now < dt.timedelta(minutes=30): continue
            if timestamp(e['updated_at']) > now: continue
        except ValueError: continue
        predictions=load_predictions(e,now)
        quotes=snap.execute("SELECT ticker,market,player,player_norm,line,threshold,floor_strike,yes_ask,no_ask,yes_ask_size,no_ask_size,yes_bid_size,fetched_at,start_utc,raw_json FROM kalshi_ladder_snapshot WHERE event_id=? AND league='nba' AND fetched_at>=? AND fetched_at<=? ORDER BY fetched_at DESC,id DESC",(e['event_id'],(now-dt.timedelta(seconds=120)).isoformat(),now.isoformat()))
        seen=set()
        for q in quotes:
            if q['ticker'] in seen: continue
            seen.add(q['ticker'])
            market=q['market'] or ''
            try: status=json.loads(q['raw_json'] or '{}').get('status')
            except (ValueError,TypeError): continue
            if status not in ('active','open'): continue
            if market not in ('SPREAD','TOTAL') and not market.startswith('PROP:'): continue
            try:
                qt=timestamp(q['fetched_at'])
                if timestamp(q['start_utc']) != tip: continue
                if not (dt.timedelta(0)<=now-qt<=dt.timedelta(seconds=120)): continue
            except ValueError: continue
            pred=predictions.get((norm(q['player_norm'] or q['player']), PROP_MAP.get(market)))
            team=team_for_leg(q,e,pred)
            for side in ('yes','no'):
                side_team = team
                if market == 'SPREAD' and side == 'no' and team:
                    side_team = e['away_abbr'] if team == e['home_abbr'] else e['home_abbr']
                factor = None
                if not schedule_doc and side_team:
                    factor = team_schedule(side_team,e,now,source_schedule)
                if schedule_doc:
                    e['schedule_complete_since'] = schedule_doc['complete_since']
                    factor = fatigue(side_team,e,schedule_doc['games'],now)
                    if factor: factor['source_published_at'] = schedule_doc['published_at']
                try: ask=float(q[side+'_ask'])
                except (TypeError,ValueError): continue
                if not math.isfinite(ask) or not .60<=ask<=.95: continue
                size=q[side+'_ask_size']
                if side=='no' and size is None: size=q['yes_bid_size']
                try: size=float(size)
                except (TypeError, ValueError): continue
                if not math.isfinite(size) or size<=0: continue
                base, raw, built=probability(q,pred,side,ask,now)
                adjusted=fitted_probability(base,factor,side,coefficients)
                records.append(dict(record_type='forward_leg', sample_id='fwd_dec3_altcoef', event_id=e['event_id'],
                    tip_utc=tip.isoformat(), decision_at=now.isoformat(), ticker=q['ticker'], side=side,
                    market=market, market_status=status, player=q['player'], line=q['line'], threshold=q['threshold'], floor_strike=q['floor_strike'],
                    team=side_team, ask=ask, ask_size=size, quote_at=qt.isoformat(), base_p=base,
                    raw_model_p=raw, model_built_at=built, schedule_event_at=e['updated_at'],
                    features={'A1':None,'A2':factor,'A3':None,'A4':None},
                    feature_missing={'A1':'dated coach, close and rotation history unavailable',
                      'A2':None if factor else 'complete point-in-time schedule history not certified',
                      'A3':'point-in-time historical stat history not certified',
                      'A4':'point-in-time defensive, pace and rating histories not certified'},
                    model_p_by_factor={'A2':adjusted}, betas_sha256=betas_hash, paper_only=True))
    n=append_new(output,records)
    master.close(); snap.close()
    return n

def main():
    p=argparse.ArgumentParser();p.add_argument('--once',action='store_true');p.add_argument('--interval',type=int,default=60)
    p.add_argument('--output',type=Path,default=HERE/'forward_legs.jsonl')
    p.add_argument('--schedule',type=Path,help='certified as-of schedule JSON, see README')
    args=p.parse_args()
    if args.interval<30: p.error('interval must be at least 30 seconds')
    while True:
        try: print(json.dumps({'at':dt.datetime.now(UTC).isoformat(),'new':collect(dt.datetime.now(UTC),args.output,args.schedule)}),flush=True)
        except (OSError, sqlite3.Error, ValueError) as exc: print(json.dumps({'error':str(exc),'at':dt.datetime.now(UTC).isoformat()}),flush=True)
        if args.once: break
        time.sleep(args.interval)
if __name__=='__main__': main()
