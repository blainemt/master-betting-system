#!/usr/bin/env python3
"""Current/future slate predictions. Historical injury snapshots are never fabricated."""
import os
os.environ.setdefault('OMP_NUM_THREADS','2')
os.environ.setdefault('OPENBLAS_NUM_THREADS','2')
import argparse
import concurrent.futures as cf
import datetime as dt
from zoneinfo import ZoneInfo
import json
from pathlib import Path
import pickle
import re
import sys
import numpy as np
import pandas as pd
from data import ROOT, RAW, BASE, cached, scoreboard, regular_events, fetch_range, fetch_injuries_fresh, effective_status
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'market'))
from features import STATS, build, load_games
from p0 import Core,NFLCore
from modeling import predict, pmf
sys.dont_write_bytecode=True
sys.path.insert(0,str(ROOT))
from models.harness import norm_name
from models.lab.projection import apply as signal_mean
from models.lab.vacated import prepare_daily, adjust_daily
from models import prop_participation
HERE=Path(__file__).resolve().parent

def parse_time(value):
    parsed = dt.datetime.fromisoformat(value.replace('Z', '+00:00'))
    if parsed.tzinfo is None:
        raise ValueError('Timestamp must include a timezone')
    return parsed.astimezone(dt.timezone.utc)


def pregame(event, now):
    status = event['competitions'][0]['status']['type']
    return (status.get('name') == 'STATUS_SCHEDULED' and not status.get('completed', False)
            and now < parse_time(event['date']))


def raw_player_rows(text):
    """Read the players object while retaining each original JSON value verbatim."""
    decoder = json.JSONDecoder()
    def whitespace(i):
        while i < len(text) and text[i].isspace(): i += 1
        return i
    def object_items(i):
        i = whitespace(i)
        if text[i] != '{': raise ValueError('Expected object')
        i = whitespace(i + 1)
        while text[i] != '}':
            key, i = decoder.raw_decode(text, i)
            i = whitespace(i)
            if text[i] != ':': raise ValueError('Expected colon')
            start = whitespace(i + 1)
            value, end = decoder.raw_decode(text, start)
            yield key, value, start, end
            i = whitespace(end)
            if text[i] == ',': i = whitespace(i + 1)
            elif text[i] != '}': raise ValueError('Expected comma')
    for key, value, start, end in object_items(0):
        if key == 'players':
            if not isinstance(value, dict): raise ValueError('Expected players object')
            return {name: (row, text[a:b]) for name, row, a, b in object_items(start)}
    return {}


def carry_started(date, events, destination):
    """Choose the latest provably pre-tip row for each player in started games."""
    tips = {str(e['id']): parse_time(e['date']) for e in events}
    selected = {}
    paths = [destination]
    archive = destination.parent / 'archive'
    if archive.is_dir():
        pattern = re.compile(r'^nba_' + re.escape(date) + r'_\d{4}(?:_\d+)?\.json$')
        paths += sorted((p for p in archive.iterdir() if pattern.fullmatch(p.name)),
                        key=lambda p: p.stat().st_mtime_ns, reverse=True)
    for path in paths:
        try:
            text = path.read_text()
            payload = json.loads(text)
            for name, (row, raw) in raw_player_rows(text).items():
                try:
                    event_id = str(row.get('event_id'))
                    if event_id not in tips: continue
                    tip = tips[event_id]
                    fetched = parse_time(row['injury_fetched_at'])
                    built = parse_time(row.get('forecast_built_at') or payload['generated'])
                    if fetched >= tip or built >= tip: continue
                    if row.get('injury_age_min_at_tip', 0) < 0: continue
                    key = (event_id, name)
                    if key not in selected or built > selected[key][0]:
                        selected[key] = (built, row, raw)
                except (ValueError, KeyError, TypeError, AttributeError):
                    continue
        except (OSError, ValueError, KeyError, TypeError, IndexError):
            continue
    return selected


def serialize_result(result, raw_rows):
    # Substitute complete JSON values after formatting, preserving their bytes.
    markers = {}
    copy = dict(result)
    copy['players'] = dict(result['players'])
    for index, (name, raw) in enumerate(raw_rows.items()):
        marker = '__CARRY_ROW_%d__' % index
        while marker in raw or marker in json.dumps(result): marker += '_'
        markers[json.dumps(marker)] = raw
        copy['players'][name] = marker
    text = json.dumps(copy, indent=2, allow_nan=False)
    for marker, raw in markers.items(): text = text.replace(marker, raw, 1)
    return text


def write_result(result, raw_rows, destination, now):
    text = serialize_result(result, raw_rows)
    destination.parent.mkdir(parents=True, exist_ok=True)
    # Exclusive creation prevents two builds in the same minute from overwriting.
    stem = destination.stem + '_' + now.astimezone(ZoneInfo('America/Los_Angeles')).strftime('%H%M')
    index = 0
    while True:
        window = destination.parent / (stem + (('_' + str(index)) if index else '') + '.json')
        try:
            with window.open('x') as file: file.write(text)
            break
        except FileExistsError:
            index += 1
    temp = destination.with_suffix('.tmp')
    temp.write_text(text)
    temp.replace(destination)

def run(date):
    now=dt.datetime.now(dt.timezone.utc); today=now.astimezone(ZoneInfo('America/Los_Angeles')).date(); requested=dt.date.fromisoformat(date)
    # Offline release switch: already-running consumers may have legacy imports.
    # Do not emit a new schema to them until writer/consumer acceptance is done.
    participation_semantics = os.environ.get('NBA_CONDITIONAL_PARTICIPATION', '0') == '1'
    if requested<today: raise ValueError('Historical daily predictions are unsupported: current rosters/injuries would leak future information')
    bundles={}
    selections=json.loads((HERE/'results.json').read_text())['markets']
    for market in selections:
        chosen=selections[market]['chosen']
        path=HERE/'artifacts'/('p0' if selections[market].get('p0_notes') else 'v3' if chosen.startswith('v3_') else '')/(market+'.pkl')
        with open(path,'rb') as file: bundles[market]=pickle.load(file)
        cutoff=bundles[market].train_max_date if not isinstance(bundles[market],dict) else bundles[market]['train_max_date']
        if isinstance(bundles[market],dict) and bundles[market]['chosen']!=chosen:raise ValueError('results.json selection does not match saved v2 artifact')
        if cutoff>=date: raise ValueError('Artifact cutoff must be strictly earlier than prediction date')
    sb=scoreboard(date); events=regular_events(sb)
    if not events: raise ValueError('No regular-season games on requested date; no predictions written')
    all_events = events
    events = [e for e in all_events if pregame(e, now)]
    if not events:
        raise ValueError('No pre-game events remain; refusing retrospective daily predictions')
    # Recheck the current regular-season window; old snapshots may have been cached
    # before completion. This also recovers gaps before the latest cached date.
    year=today.year if today.month>=8 else today.year-1
    start=dt.date(year,10,1)
    yesterday=today-dt.timedelta(days=1)
    if start<=yesterday:
        # cached schedule responses are immutable by design; refresh uses a new retrieval-date key
        # only when a past scoreboard still has pending games.
        day=start
        while day<=yesterday:
            ds=day.isoformat(); old=scoreboard(ds)
            if any(not e['competitions'][0]['status']['type'].get('completed') for e in regular_events(old)):
                fresh=cached(BASE+'scoreboard?dates='+ds.replace('-','')+'&limit=100',RAW/'updates'/today.isoformat()/(ds+'.json'))
                # Keep the original cache and save a refreshed version used by schedules().
                (RAW/'scoreboard_updates').mkdir(exist_ok=True)
                (RAW/'scoreboard_updates'/(ds+'.json')).write_text(json.dumps(fresh))
                from data import fetch_game
                for e in regular_events(fresh):
                    if e['competitions'][0]['status']['type'].get('completed'): fetch_game(e)
            day+=dt.timedelta(days=1)
        # Silence fetch progress so successful CLI output is exactly one line.
        import contextlib,io
        with contextlib.redirect_stdout(io.StringIO()): fetch_range(start.isoformat(),yesterday.isoformat())
    games=load_games()
    use_v3=any(e['chosen'].startswith('v3_') for e in selections.values())
    if use_v3:
        from v3_features import build3
        _,state=build3(games,until=date,history_only=True)
    else: _,state=build(games,until=date,history_only=True)
    teams={}
    for event in events:
        cc=event['competitions'][0]['competitors']
        for c in cc:
            t=c['team']; opponent=next(x['team']['abbreviation'] for x in cc if x['id']!=c['id'])
            teams[str(t['id'])]=dict(team=t['abbreviation'],team_name=t.get('displayName',t['abbreviation']),opponent=opponent,home=int(c['homeAway']=='home'),event_id=str(event['id']),game_tip_utc=event['date'])
    injuries, injury_source, injury_fetched_at = fetch_injuries_fresh(date, events)
    statuses={}; raw_statuses={}; injury_rows={}
    for team in injuries.get('injuries',[]):
        for item in team.get('injuries',[]):
            athlete=item.get('athlete',{}); name=norm_name(athlete.get('displayName',''))
            raw_statuses[name]=item.get('status','Unknown')
            statuses[name]=effective_status(item)
            injury_rows.setdefault(name, []).append(item)
    def roster(pair):
        tid,info=pair
        obj=cached(BASE+'teams/'+tid+'/roster',RAW/'rosters'/today.isoformat()/(tid+'.json'))
        if not obj.get('athletes'): raise ValueError('Missing roster for '+info['team'])
        return [(a,info) for a in obj['athletes']]
    with cf.ThreadPoolExecutor(6) as pool: roster_rows=[r for rr in pool.map(roster,teams.items()) for r in rr]
    if not roster_rows: raise ValueError('No roster players; no predictions written')
    frame=[]; entries=[]
    for athlete,info in roster_rows:
        pid=str(athlete['id']); display=athlete.get('displayName') or athlete['fullName']
        if use_v3:
            missing=[str(a['id']) for a,inf in roster_rows if inf['team']==info['team'] and statuses.get(norm_name(a.get('displayName') or a.get('fullName','')),'').strip().lower()=='out']
            f,asof,_=state.make3(pid,info['team'],info['opponent'],info['home'],date,missing)
        else:f,asof=state.make(pid,info['team'],info['opponent'],info['home'],date)
        frame.append(f); name=norm_name(display)
        entries.append((name,dict(display=display,team=info['team'],team_name=info['team_name'],event_id=info['event_id'],athlete_id=pid,injury_status=statuses.get(name,'Not listed'),
                                  injury_raw_status=raw_statuses.get(name,'Not listed'), injury_effective_status=statuses.get(name,'Not listed'),
                                  injury_source_file=injury_source, injury_fetched_at=injury_fetched_at,
                                  game_tip_utc=info['game_tip_utc'], forecast_built_at=now.isoformat(),
                                  injury_age_min_at_tip=(dt.datetime.fromisoformat(info['game_tip_utc'].replace('Z','+00:00'))-dt.datetime.fromisoformat(injury_fetched_at.replace('Z','+00:00'))).total_seconds()/60,
                                  cold_start=len(state.players[pid])<3,markets={}),asof))
        if participation_semantics:
            entries[-1][1]['participation'] = prop_participation.evidence(
                statuses.get(name, 'Not listed'), injury_rows.get(name, []),
                injuries.get('timestamp'), now.isoformat())
    df=pd.DataFrame(frame)
    df["pra_prior10"]=df.points_prior10+df.rebounds_prior10+df.assists_prior10
    vacated=prepare_daily('nba',[dict(pid=e['athlete_id'],name=e['display'],team=e['team'],team_name=e['team_name']) for _,e,_ in entries],date)
    from engine import blowout
    for i, (_, entry, _) in enumerate(entries):
        event = next((e for e in events if str(e['id']) == str(entry['event_id'])), {})
        context = dict(event_id=entry['event_id'], start_utc=event.get('date'), league='nba')
        exposure = blowout.cached(context)
        minutes = float(df.iloc[i].get('minutes_h7', df.iloc[i].get('min_ewma10', 0)))
        role = blowout.pregame_role(context, entry['display']) if blowout.MINUTES_ADJUSTMENT_ENABLED else None
        adjusted = blowout.adjusted_minutes(minutes, role, exposure['blowout_prob']) if blowout.MINUTES_ADJUSTMENT_ENABLED else minutes
        entry.update(exposure, projected_minutes=minutes, projected_minutes_adjusted=adjusted,
                     pregame_starter=role, blowout_adjustment_enabled=blowout.MINUTES_ADJUSTMENT_ENABLED)
    for market,bundle in bundles.items():
        family=selections[market]['chosen']
        if not isinstance(bundle,dict):means=signal_mean(bundle,df,'nba',market,date)
        else:means=predict(bundle,df,family); r=bundle['dispersion'][family]
        means,vac_meta=adjust_daily(bundle,means,'nba',market,date,vacated,[e['athlete_id'] for _,e,_ in entries])
        for i,(name,entry,asof) in enumerate(entries):
            # Availability is separate from conditional production. Never encode
            # an Out exclusion as an observed zero-stat count distribution.
            mu=float(means[i]) if participation_semantics or entry['injury_status'].strip().lower()!='out' else 0.
            mu = blowout.adjust_projection(mu, entry['projected_minutes'], entry['pregame_starter'], entry['blowout_prob'])
            payload=({'mean':0.,'pmf':[1.]} if mu==0 else bundle.dist.export(mu)) if not isinstance(bundle,dict) else dict(mean=mu,pmf=pmf(mu,r))
            if participation_semantics:
                payload = prop_participation.conditional(payload, now.isoformat())
            cutoff = bundle.get('train_max_date') if participation_semantics and isinstance(bundle, dict) else getattr(bundle,'train_max_date',None)
            entry['markets'][market]=dict(family=family,**payload,features_asof=asof,training_cutoff=cutoff,**vac_meta[i])
    for i,(name,entry,asof) in enumerate(entries):
        for market,value in entry['markets'].items():
            pp=value.get('pmf',[]);mu=value['mean']
            value.update(sample_n=int(df.iloc[i].get('history_n',0)),predictive_sd=float(np.sqrt(sum((k-mu)**2*p for k,p in enumerate(pp)))),uncertainty_validated=False)
    from models.history_metadata import from_rows
    for _, entry, _ in entries:
        entry.update(from_rows(state.players[entry['athlete_id']], date,
                               'local:nba_v2 completed regular-season positive-minutes boxes'))
    finished_at = dt.datetime.now(dt.timezone.utc)
    eligible_events = [e for e in events if pregame(e, finished_at)]
    if any(parse_time(injury_fetched_at) >= parse_time(e['date']) for e in eligible_events):
        raise ValueError('Injury snapshot must precede every predicted game tip')
    eligible = {str(e['id']) for e in eligible_events}
    if not eligible: raise ValueError('No pre-game events remain; refusing retrospective daily predictions')
    entries = [(name, entry, asof) for name, entry, asof in entries if entry['event_id'] in eligible]
    for _, entry, _ in entries:
        entry['forecast_built_at'] = finished_at.isoformat()
    players={name:entry for name,entry,_ in entries}
    if len(players)!=len(entries): raise ValueError('Normalized roster name collision; cannot safely overwrite player')
    destination=ROOT/'data/predictions'/('nba_'+date+'.json')
    started = [e for e in all_events if parse_time(e['date']) <= finished_at
               or e['competitions'][0]['status']['type'].get('state') in ('in', 'post')
               or e['competitions'][0]['status']['type'].get('completed', False)]
    carried = carry_started(date, started, destination)
    raw_rows = {}
    for (_, name), (_, row, raw) in carried.items():
        if name in players: raise ValueError('Normalized roster name collision with carried row')
        players[name] = row
        raw_rows[name] = raw
    found = {event_id for event_id, _ in carried}
    skipped = [str(e['id']) for e in started if str(e['id']) not in found]
    result=dict(skipped_started_games=skipped, generated=now.isoformat(),league='nba',date=date,model_version='nba-p0-cv-selected',
                injuries_asof=injuries.get('timestamp',today.isoformat()),fetched_at=injury_fetched_at,rosters_retrieved_date=today.isoformat(),
                notes='Conditional-on-playing means; OUT zeroed; availability features, when selected, use current explicit OUT statuses. Current roster/injury snapshot.',players=players)
    if participation_semantics:
        result.update(participation_schema=prop_participation.SCHEMA,
                      notes='Conditional-on-appearance forecasts preserved separately from participation evidence. Excluded, stale or unresolved availability has no usable runtime probability. Current roster/injury snapshot.')
        for name, entry in players.items():
            if name in raw_rows: continue
            for market, value in entry['markets'].items():
                checked = prop_participation.review(result, entry, market, as_of=now)
                value['participation_review_at_generation'] = dict(
                    resolved=checked['resolved'], reasons=checked['reasons'],
                    reviewed_at=now.isoformat(), certified=False)
    write_result(result, raw_rows, destination, now)
    scope = 'OUT exclusions; conditional forecasts retained' if participation_semantics else 'OUT zeroed'
    print(f"NBA {date}: {len(events)} games, {len(players)} players, {sum(e.get('injury_status', '').strip().lower()=='out' for e in players.values())} {scope}; {destination.relative_to(ROOT)}")

if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('--date',default=dt.datetime.now(dt.timezone.utc).date().isoformat()); args=parser.parse_args()
    try: run(args.date)
    except Exception as ex:
        print('NBA prediction failed: '+str(ex),file=sys.stderr); sys.exit(1)
