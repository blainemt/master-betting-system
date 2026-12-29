"""Read-only sport candidate generators. Output is paper research, never orders.

Use current recorded offers, or explicit JSON input. Kalshi N+ means X>=N;
Dabble means X>line / X<line with an explicit integer push mass. Calibration
proof and priced-edge proof are separate requirements. Missing proof abstains.
"""
from collections import defaultdict
from datetime import datetime, timezone, timedelta
from itertools import groupby
from pathlib import Path
from zoneinfo import ZoneInfo
import csv
import gzip
import json
import sqlite3
from .data import ROOT, MARKETS, load
from .core import State, masses, VERSION
from .validation import kalshi_cost, validation_index
from models.harness import norm_name

RUN = ROOT / 'research/codex_allsports_2026-11-02'
PT = ZoneInfo('America/Los_Angeles')
ALIASES = {'shots_on_goal':'player_shots_on_goal','shots':'player_shots_on_goal','points':'player_points',
           'goals':'player_goals','assists':'player_assists','saves':'player_saves',
           'rushing_yards':'player_rush_yds','rush_yds':'player_rush_yds','receiving_yards':'player_reception_yds',
           'reception_yds':'player_reception_yds','passing_yards':'player_pass_yds','pass_yds':'player_pass_yds',
           'receptions':'player_receptions','anytime_td':'player_anytime_td'}
TEAM_ALIAS = {'JAC':'JAX','LAK':'LA','SJS':'SJ','TBL':'TB','NJD':'NJ','MTL':'MTL','WSH':'WSH','VGK':'VGK'}


def utc(s):
    d = datetime.fromisoformat(s.replace('Z','+00:00'))
    if d.tzinfo is None:
        raise ValueError('Timestamp requires timezone')
    return d.astimezone(timezone.utc)


def team_key(x):
    return TEAM_ALIAS.get(x, x)


def schedules(sport, day):
    path = RUN / 'sources' / f'{sport}_{day}.json'
    if not path.exists():
        return []
    receipt=path.with_name(path.stem+'.receipt.json')
    metadata=json.loads(receipt.read_text()) if receipt.exists() else {}
    result=[]
    for e in json.loads(path.read_text()).get('events', []):
        c=e['competitions'][0]
        ts={t['homeAway']:t['team'] for t in c['competitors']}
        result.append(dict(event_id=e['id'],start_utc=c['date'],home=ts['home']['id'] if sport=='cfb' else team_key(ts['home']['abbreviation']),
                           away=ts['away']['id'] if sport=='cfb' else team_key(ts['away']['abbreviation']),
                           home_name=ts['home']['displayName'],away_name=ts['away']['displayName'],
                           home_espn=ts['home']['id'],away_espn=ts['away']['id'],
                           odds=c.get('odds',[]),schedule_captured_at=metadata.get('fetched_at')))
    return result


def weather_context(sport, event, asof):
    if sport!='nfl' or not event or event['home']!='BAL':
        return {}
    path=RUN/'sources/bal_forecast.json'
    receipt=RUN/'sources/bal_forecast.receipt.json'
    if not path.exists() or not receipt.exists():
        return {}
    stamp=utc(json.loads(receipt.read_text())['fetched_at'])
    if not 0 <= (asof-stamp).total_seconds() <= 24*3600:
        return {}
    start=utc(event['start_utc'])
    forecast=json.loads(path.read_text())
    period=next((p for p in forecast.get('properties',{}).get('periods',[])
                 if utc(p['startTime'])<=start<utc(p['endTime'])),None)
    if not period:
        return {}
    return dict(weather_forecast_verified=True,weather_source='National Weather Service Baltimore kickoff period',
                weather_captured_at=stamp.isoformat(),weather_forecast=period,
                weather_used_in_probability=False,weather_effect_validation='unavailable: no comparable historical forecast archive')


def warm(rows, sport, cutoff):
    state=State(sport)
    for day,batch in groupby(rows,key=lambda r:r['date']):
        if day>=cutoff:
            break
        state.update_batch(list(batch))
    return state


def participation_context(sport, player, event_id, asof):
    """A roster, no injury row, or an expected goalie is not a confirmed lineup."""
    conn=sqlite3.connect(f'file:{ROOT}/data/snapshots.db?mode=ro',uri=True)
    conn.row_factory=sqlite3.Row
    result=dict(availability_confirmed=False,goalie_confirmed=False,injury_status='unknown',sources=[])
    for table,namecol in [('lineup_snapshot','player'),('goalie_snapshot','goalie')]:
        for rr in conn.execute(f'select * from {table} where event_id=? and fetched_at<=? order by fetched_at desc limit 1000',(event_id,asof.isoformat())):
            r=dict(rr)
            if norm_name(r[namecol])!=norm_name(player):
                continue
            stamp=utc(r['fetched_at'])
            if stamp>asof or asof-stamp>timedelta(hours=24):
                continue
            result['sources'].append({k:r.get(k) for k in ('source','fetched_at','status')})
            if r.get('status')=='confirmed':
                if table=='lineup_snapshot' and r.get('starter') in (0,1):
                    # Official scratch records also have confirmed + starter=0.
                    # Require an affirmative starter, never infer from absence.
                    result['availability_confirmed']=bool(r['starter'])
                if table=='goalie_snapshot' and not r.get('backup'):
                    result['goalie_confirmed']=True
            break
    for rr in conn.execute('select * from injury_snapshot where league=? and fetched_at<=? order by fetched_at desc limit 3000',(sport,asof.isoformat())):
        r=dict(rr)
        if norm_name(r['player'])==norm_name(player):
            if asof-utc(r['fetched_at'])<=timedelta(hours=24):
                result['injury_status']=r['status']
                result['sources'].append({k:r.get(k) for k in ('source','fetched_at','status')})
            break
    conn.close()
    return result


def player_pool(state, sport, events):
    pool={}
    identities=defaultdict(set)
    def insert(row):
        key=norm_name(row['name'])
        identities[key].add(str(row['pid']))
        pool[key]=row
    matches={team:(e,e['away'] if team==e['home'] else e['home']) for e in events for team in (e['home'],e['away'])}
    for pid,h in state.players.items():
        r=h[-1]
        team=team_key(r['team'])
        if team not in matches:
            continue
        e,opp=matches[team]
        if (datetime.fromisoformat(e['start_utc'].replace('Z','+00:00')).date()-datetime.fromisoformat(r['date']).date()).days>90:
            continue
        insert(dict(r,pid=pid,team=team,opp=opp,event_id=e['event_id'],start_utc=e['start_utc'],roster_verified=False))
    if sport=='nhl':
        for team,(e,opp) in matches.items():
            path=RUN/'sources'/f'roster_nhl_{team}.json'
            if not path.exists():
                nhl_code={'NJ':'NJD','TB':'TBL','SJ':'SJS','LA':'LAK'}.get(team,team)
                choices=[p for p in (ROOT/'data/raw/nhl_v2/rosters').glob(f'{nhl_code}_2026_*.json')
                         if p.stem.rsplit('_',1)[-1]<=e['start_utc'][:10]]
                if not choices:
                    continue
                path=max(choices,key=lambda p:p.name)
            roster=json.loads(path.read_text())
            for group in ('forwards','defensemen','goalies'):
                for p in roster.get(group,[]):
                    name=p['firstName']['default']+' '+p['lastName']['default']
                    insert(dict(pid=str(p['id']),name=name,team=team,opp=opp,
                        pos='G' if group=='goalies' else 'D' if group=='defensemen' else 'F',
                        event_id=e['event_id'],start_utc=e['start_utc'],y={},roster_verified=True))
    # Include rookies and movers from the latest cached NFL weekly roster. An
    # ACT status is merely roster evidence, not game-day availability.
    path=ROOT/'data/raw/nfl_v4/roster_weekly_2026.csv'
    if sport=='nfl' and path.exists():
        with path.open() as f:
            roster=list(csv.DictReader(f))
        weeks={t:max([int(r['week']) for r in roster if team_key(r['team'])==t] or [0]) for t in matches}
        for r in roster:
            team=team_key(r['team'])
            if team not in matches or int(r['week'])!=weeks[team] or r['status']!='ACT' or r['position'] not in ('QB','RB','WR','TE','FB') or not r['gsis_id']:
                continue
            e,opp=matches[team]
            insert(dict(pid=r['gsis_id'],name=r['full_name'],team=team,opp=opp,pos=r['position'],
                event_id=e['event_id'],start_utc=e['start_utc'],season=int(e['start_utc'][:4]),y={},roster_verified=True,roster_week=int(r['week'])))
    return {name:r for name,r in pool.items() if len(identities[name])==1}


def recorded_offers(sport, events, asof):
    offers=[]
    c=sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro',uri=True);c.row_factory=sqlite3.Row
    # Query bounded event subsets, rather than the full quote recorder.
    for event in events:
        latest={}
        for rr in c.execute("select * from quotes where event_id=? and book='Kalshi' and player is not null and fetched_at<=? and pregame=1 order by fetched_at,id",(event['event_id'],asof.isoformat())):
            r=dict(rr);market=r['market'].removeprefix('PROP:')
            if market not in MARKETS[sport] or r['line'] is None or r['ask'] is None:
                continue
            key=(norm_name(r['player']),market,r['selection'],r['line'])
            latest[key]=dict(name=r['player'],market=market,line=r['line'],side=r['selection'],venue='Kalshi',ask=r['ask'],
                captured_at=r['fetched_at'],event_id=event['event_id'],start_utc=event['start_utc'],quote_id=r['id'],threshold=None)
        offers.extend(latest.values())
    c.close()
    c=sqlite3.connect(f'file:{ROOT}/data/dabble_board.db?mode=ro',uri=True);c.row_factory=sqlite3.Row
    latest={}
    for rr in c.execute('select * from board where league=? and fetched_at<=? order by fetched_at',(sport,asof.isoformat())):
        r=dict(rr)
        ev=next((e for e in events if abs((utc(e['start_utc'])-utc(r['start_utc'])).total_seconds())<60 and
                 (e['home_name'].lower() in r['game'].lower() or e['away_name'].lower() in r['game'].lower())),None)
        market=ALIASES.get(r['stat'],r['stat'])
        if not ev or market not in MARKETS[sport]:
            continue
        for side in ('over','under'):
            if not r[side]:
                continue
            key=(r['player_key'],market,side,r['line'])
            latest[key]=dict(name=r['player'],market=market,line=r['line'],side=side,venue='Dabble',
                captured_at=r['fetched_at'],event_id=ev['event_id'],start_utc=ev['start_utc'],
                board_price=r[side+'_price'],payout_verified=False)
    c.close()
    offers.extend(latest.values())
    return offers


def make_candidate(features, offer, artifact, validation, context, asof, certificate=None):
    market=features['market'];line=offer.get('line')
    if offer.get('threshold') is not None:
        n=offer['threshold']
        if not isinstance(n,(float,int)) or n<0 or int(n)!=n:
            raise ValueError('Kalshi N+ requires a nonnegative integer N')
        line=float(n)-.5
    if line is None:
        raise ValueError('A line or N+ threshold is required')
    if artifact['calibration_cutoff']>=features['date'] or artifact['training_cutoff']>=features['date']:
        raise ValueError('Artifact cutoff must precede slate')
    over,under,push=masses(features['mean'],line,artifact)
    side=offer.get('side','over').lower()
    if side not in ('over','under','yes','no','more','less'):
        raise ValueError('Unknown settlement side')
    p=float(over if side in ('over','yes','more') else under)
    push=float(push)
    if isinstance(validation, list):
        validation=validation_index(validation)
    supported=min(MARKETS[features['sport']][market])<=line<=max(MARKETS[features['sport']][market])
    # Game-cluster calibration must pass separately on the frozen holdout and
    # current-season test, at exactly the offered line. No tail extrapolation.
    by_season={}
    for season in (2025,2026):
        key=(float(line),season,'over' if side in ('over','yes','more') else 'under',min(9,int(p*10)))
        by_season[str(season)]=validation.get(key,dict(proven=False,n=0,reason='no held-out support'))
    calibration_proven=supported and all(v['proven'] for v in by_season.values())
    reasons=[]
    if not calibration_proven:
        reasons.append('calibration not established for this line/bucket in both 2025 and 2026')
    price_proven=bool(certificate and certificate.get('version')==VERSION and certificate.get('market')==market and
                       certificate.get('n',0)>=200 and certificate.get('games',0)>=30 and
                       certificate.get('net_return_95',[0])[0]>0 and certificate.get('timing_certified') is True)
    if not price_proven:
        reasons.append('no independent timestamp-certified positive return certificate after costs')
    if not context.get('availability_confirmed'):
        reasons.append('participation unconfirmed')
    if context.get('injury_status') in (None,'unknown'):
        reasons.append('current injury status unknown')
    if str(context.get('injury_status') or 'unknown').lower() in ('out','ir','doubtful','suspended'):
        reasons.append('injury/availability exclusion')
    if market=='player_saves' and not context.get('goalie_confirmed'):
        reasons.append('starting goalie unconfirmed')
    if features['sport']=='nhl' and market in ('player_points','player_goals','player_assists') and not context.get('opponent_goalie_confirmed'):
        reasons.append('opponent starting goalie unconfirmed')
    if features['n_career']<3:
        reasons.append('rookie/new role: individual exposure unproven')
    if features['sport']=='cfb':
        reasons.append('CFB snap/availability and posted prop-price history unvalidated')
    if features['sport'] in ('nfl','cfb') and not context.get('weather_forecast_verified'):
        reasons.append('dated weather/roof forecast unavailable')
    start=utc(offer['start_utc']) if offer.get('start_utc') else None
    captured=utc(offer['captured_at']) if offer.get('captured_at') else None
    if not start or start<=asof:
        reasons.append('not a verified future event')
    if captured is None or captured>asof or asof-captured>timedelta(minutes=30) or start and captured>=start:
        reasons.append('missing or stale pregame quote')
    cost=None
    if offer['venue']=='Kalshi':
        ask=offer.get('ask')
        if ask is not None and 0<ask<1:
            cost=kalshi_cost(ask)
        else:
            reasons.append('no recorded executable Kalshi ask')
        if push>1e-9:
            reasons.append('Kalshi contract boundary must be specified without a push')
    elif offer['venue']=='Dabble':
        if offer.get('payout_verified') and offer.get('entry_break_even') is not None:
            cost=offer['entry_break_even']
        else:
            reasons.append('Dabble entry-specific payout/boost/shield unverified')
        if push>1e-9:
            reasons.append('integer-line void requires entry repricing')
    else:
        reasons.append('unsupported venue')
    if cost is not None and p<=cost:
        reasons.append('no positive model edge at quoted cost')
    result=dict(offer,**{k:features[k] for k in ('pid','team','opp','pos','date','market','features_asof','mean','n_current','n_last','n_career','projected_exposure','projected_snap_share','archetype_rate','last_season_rate','career_rate','cold_start')},
        effective_line=line,calibrated_p=p,push_p=push,p_conditional_nonpush=p/(1-push) if push<1 else None,
        over_p=float(over),under_p=float(under),calibration_proven=calibration_proven,
        calibration_by_season=by_season,price_edge_proven=price_proven,context=context,
        break_even_after_cost=cost,edge_after_cost=p-cost if cost is not None else None,
        dabble_standard_2pick_reference=.5773502691896258 if offer['venue']=='Dabble' else None,
        flagged=not reasons,abstention_reasons=reasons,model_version=VERSION)
    return result


def generate(sport, day, input_rows=None, asof=None):
    asof=asof or datetime.now(timezone.utc)
    if asof.tzinfo is None:
        raise ValueError('asof must be timezone aware')
    artifacts=json.loads((RUN/f'{sport}_artifacts.json').read_text())
    with gzip.open(RUN/f'{sport}_validation.json.gz','rt') as f:
        validation={m:validation_index(rs) for m,rs in json.load(f).items()}
    raw,game_history=load(sport)
    cutoff=min(day,asof.astimezone(PT).date().isoformat())
    if any(a['calibration_cutoff']>=cutoff for a in artifacts.values()):
        raise ValueError('Calibration must already be available before issuance')
    state=warm(raw,sport,cutoff)
    events=schedules(sport,day)
    pool=player_pool(state,sport,events)
    offers=recorded_offers(sport,events,asof) if input_rows is None else input_rows
    candidates=[];unmatched=[]
    represented=set()
    for offer in offers:
        market=offer['market'].removeprefix('PROP:')
        player=pool.get(norm_name(offer['name']))
        # Explicit input supports rookies with provided roster identity/position.
        if player is None and all(k in offer for k in ('pid','team','opp','pos')):
            player=offer
        if player is None or market not in artifacts:
            unmatched.append(dict(name=offer['name'],market=market,reason='no unambiguous current player/team/market match'))
            continue
        if offer.get('event_id') and player.get('event_id') and offer['event_id']!=player['event_id']:
            unmatched.append(dict(name=offer['name'],market=market,reason='event mismatch'));continue
        query=dict(player,date=day,gid=offer.get('event_id') or player.get('event_id') or 'input',season=int(day[:4])-(sport=='nhl' and int(day[5:7])<7),y={})
        feature=dict(state.make(query,market),sport=sport)
        context=participation_context(sport,offer['name'],offer.get('event_id'),asof) if offer.get('event_id') else {}
        context.update(weather_context(sport,next((e for e in events if e['event_id']==offer.get('event_id')),None),asof))
        candidate=make_candidate(feature,dict(offer,market=market),artifacts[market],validation[market],context,asof)
        candidates.append(candidate)
        represented.add((norm_name(offer['name']),market,offer['venue']))
    # Supply Kalshi N+ probability curves even when that venue has not posted an
    # offer. No price is invented and these rows remain unflagged.
    for name,player in sorted(pool.items()):
        query=dict(player,date=day,gid=player['event_id'],season=int(day[:4])-(sport=='nhl' and int(day[5:7])<7),y={})
        markets=player.get('y') or {m:None for m in MARKETS[sport]}
        for market in markets:
            if market not in artifacts or (name,market,'Kalshi') in represented:
                continue
            if sport=='nhl' and ((player['pos']=='G')!=(market=='player_saves')):
                continue
            if sport=='nfl' and (market=='player_pass_yds' and player['pos']!='QB' or market=='player_receptions' and player['pos']=='QB' or market=='player_reception_yds' and player['pos']=='QB'):
                continue
            if sport=='nfl' and market=='player_rush_yds' and player['pos'] not in ('QB','RB','FB'):
                continue
            feature=dict(state.make(query,market),sport=sport)
            for line in MARKETS[sport][market]:
                offer=dict(name=player['name'],market=market,venue='Kalshi',side='yes',threshold=int(line+1),
                           event_id=player['event_id'],start_utc=player['start_utc'],ask=None,hypothetical_contract=True)
                context=weather_context(sport,next((e for e in events if e['event_id']==player['event_id']),None),asof)
                candidates.append(make_candidate(feature,offer,artifacts[market],validation[market],context,asof))
    return dict(generated=asof.isoformat(),sport=sport,date=day,model_version=VERSION,paper_only=True,
                history_cutoff=cutoff,training_cutoff=max(a['training_cutoff'] for a in artifacts.values()),
                calibration_cutoff=max(a['calibration_cutoff'] for a in artifacts.values()),
                scheduled_games=events,n_candidates=len(candidates),n_flagged=sum(r['flagged'] for r in candidates),
                candidates=candidates,unmatched=unmatched,game_candidates=game_candidates(sport,day,events,game_history,asof),
                limitations=['Conditional on playing; roster candidates are not confirmed participants.',
                             'No model promotion or bet placement. Exact line/bucket calibration and independent priced evidence required.',
                             'Weather/injury/lineup context is gated; unvalidated effects are not arbitrary probability adjustments.'])


def game_candidates(sport, day, events, history, asof):
    """Daily score-distribution watchlist; uncertified games never get flags."""
    import numpy as np
    from .games import panel
    from .core import transform
    path=RUN/f'{sport}_game_artifacts.json'
    if not path.exists():
        return []
    artifacts=json.loads(path.read_text())
    future=[]
    for e in events:
        # ESPN summary spread convention is home favorite negative.
        odds=e.get('odds') or [{}]
        o=odds[0]
        spread=o.get('spread')
        home_o=o.get('homeTeamOdds',{})
        home_line=(-abs(float(spread)) if home_o.get('favorite') else abs(float(spread))) if spread is not None else None
        future.append(dict(gid=e['event_id'],date=day,season=int(day[:4])-(sport=='nhl' and int(day[5:7])<7),
            home=e['home'],away=e['away'],home_score=None,away_score=None,home_spread=home_line,total_line=o.get('overUnder')))
    cutoff=min(day,asof.astimezone(PT).date().isoformat())
    history=[dict(g,home=team_key(g['home']),away=team_key(g['away'])) for g in history if g['date']<cutoff]
    frame={r['gid']:r for r in panel(sorted(history+future,key=lambda g:(g['date'],g['gid'])),sport)}
    output=[]
    for e in events:
        r=frame[e['event_id']]
        for target,market in [('margin','SPREAD'),('total','TOTAL')]:
            if target not in artifacts:
                continue
            a=artifacts[target]
            if a['calibration_cutoff']>=day:
                raise ValueError('Game calibration cutoff must precede slate')
            mean=float(a['intercept']+np.sum((np.array(r['x'])-a['mean'])/a['scale']*a['coef']))
            line=(-r['home_spread'] if target=='margin' and r['home_spread'] is not None else r.get('total_line'))
            hypothetical=line is None
            if line is None:
                line=0. if target=='margin' else 6. if sport=='nhl' else 46. if sport=='nfl' else 56.
            def sf(bound):
                raw=1.-np.interp(bound-mean,a['residuals'],(np.arange(len(a['residuals']))+.5)/len(a['residuals']),left=0.,right=1.)
                return float(transform(raw,a['calibration']))
            over=sf(np.floor(line)+.5)
            atleast=sf(np.ceil(line)-.5)
            push=max(0.,atleast-over) if float(line).is_integer() else 0.
            output.append(dict(event_id=e['event_id'],start_utc=e['start_utc'],market=market,mean=mean,
                boundary=line,over_p=over,under_p=1-atleast,push_p=push,
                calibrated_p_conditional_nonpush=over/max(1-push,1e-12),hypothetical_line=hypothetical,
                flagged=False,paper_only=True,calibration_proven=False,price_edge_proven=False,
                abstention_reasons=['game model not proven against timestamp-certified prices after costs'],
                training_cutoff=a['training_cutoff'],calibration_cutoff=a['calibration_cutoff']))
    return output


def nhl_candidates(day, **kwargs):
    return generate('nhl',day,**kwargs)


def nfl_candidates(day, **kwargs):
    return generate('nfl',day,**kwargs)


def cfb_candidates(day, **kwargs):
    return generate('cfb',day,**kwargs)
