"""Read-only, current-offer probability scorer. Never imports order builders."""
import argparse
from collections import defaultdict,Counter
from datetime import datetime,timedelta,timezone
from itertools import groupby
import json
import gzip
import math
from pathlib import Path
import pickle
import re
import sqlite3
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from zoneinfo import ZoneInfo
import numpy as np
from common import HERE,ROOT,CACHE,VERSION,REFERENCE_BE,utc,dump,read_rows,bucket_support,kalshi_cost
from distributions import predict,masses
from features import enrich_raw,Context,BASE_KEYS,KEYS,exposure_cv
from games import load_games,GameState,team_key
from models.sport_priors.core import State as PriorState
from models.sport_priors.data import MARKETS
from models.harness import norm_name
from offer_audit import STAT,name_key
from export import load_bundle


def matches_dabble(b,event):
    if b['league']!=event['sport'] or abs((utc(b['start_utc'])-utc(event['start_utc'])).total_seconds())>60:
        return False
    parts=re.split(r'\s+@\s+',b['game'])
    return len(parts)==2 and name_key(parts[0])==name_key(event['away_displayName']) and name_key(parts[1])==name_key(event['home_displayName'])


def scheduled_rest(sport,team,target_day,events,last_date=None,cap=90):
    """Known future schedule affects rest even before those games have results."""
    days=[e['date'] for e in events if e['sport']==sport and e['date']<target_day and
          team in [team_key(sport,e['home']),team_key(sport,e['away'])] and
          e.get('status') not in ['STATUS_POSTPONED','STATUS_CANCELED','STATUS_CANCELLED']]
    if last_date:days.append(last_date)
    return min(cap,(datetime.fromisoformat(target_day).date()-datetime.fromisoformat(max(days)).date()).days) if days else 7


def market_event(m,events):
    """Require sport, original local date AND both teams, with unique match."""
    ticker=m['ticker'];series=m['series'];sport='nhl' if series.startswith('KXNHL') else 'nfl' if series.startswith('KXNFL') else 'cfb'
    token=ticker.split('-')[1]
    try:day=datetime.strptime(token[:7],'%y%b%d').date().isoformat()
    except ValueError:return None
    text=name_key(m.get('event_title','').split(':')[0])
    def team_match(e,side):
        candidates=[e.get(side+'_'+k) for k in ['displayName','shortDisplayName','location','abbreviation']]
        return any(v and len(name_key(v))>=3 and re.search(r'(?<!\w)'+re.escape(name_key(v))+r'(?!\w)',text) for v in candidates)
    found=[e for e in events if e['sport']==sport and e['date']==day and team_match(e,'home') and team_match(e,'away')]
    return found[0] if len(found)==1 else None


def selected_team(m,event):
    text=name_key(m.get('yes_sub_title') or m.get('title') or '')
    found=[]
    for side in ['home','away']:
        candidates=[event.get(side+'_'+k) for k in ['displayName','shortDisplayName','location','abbreviation']]
        if any(v and re.search(r'(?<!\w)'+re.escape(name_key(v))+r'(?!\w)',text) for v in candidates):found.append(side)
    return found[0] if len(found)==1 else None


def normalized_kalshi(m,event):
    series=m['series'];tail=series.removeprefix('KXNHL').removeprefix('KXNFL').removeprefix('KXNCAAF').removeprefix('KXCFB')
    half='1H' in tail or 'H1' in tail
    prefix='1H_' if half else ''
    selected=selected_team(m,event)
    line=m.get('floor_strike')
    if tail.endswith('GAME'):
        if not selected:return None
        market='MONEYLINE';line=0.;direction='More' if selected=='home' else 'Less'
    elif tail.endswith('SPREAD'):
        if selected is None or line is None:return None
        market=prefix+'SPREAD';direction='More' if selected=='home' else 'Less'
        line=float(line)*(1 if selected=='home' else -1)
    elif 'TEAMTOTAL' in tail:
        if selected is None or line is None:return None
        market=prefix+'TEAM_TOTAL_'+selected.upper();direction='More'
    elif tail.endswith('TOTAL'):
        if line is None:return None
        market=prefix+'TOTAL';direction='More'
    else:return None
    # Refuse exotic/range/regulation-only rules rather than silently scoring a
    # different contract. Captured full-game NHL rules include OT and shootout.
    rules=(m.get('rules_primary') or '').lower()
    if not rules or any(s in rules for s in ['exactly','between','regulation only']):return None
    return dict(sport=event['sport'],venue='Kalshi',event_id=event['event_id'],market=market,
                line=float(line),yes_direction=direction,selected_team=event.get(selected) if selected else None,
                ticker=m['ticker'],series=series,captured_at=m.get('captured_at'),start_utc=event['start_utc'],
                rules_primary=m.get('rules_primary'),rules_secondary=m.get('rules_secondary'),
                yes_ask=float(m['yes_ask_dollars']) if m.get('yes_ask_dollars') else None,
                no_ask=float(m['no_ask_dollars']) if m.get('no_ask_dollars') else None,
                yes_ask_size=m.get('yes_ask_size_fp'),no_ask_size=m.get('no_ask_size_fp'))


def context_for(sport,name,event,asof,team):
    c=sqlite3.connect(f'file:{ROOT}/data/snapshots.db?mode=ro',uri=True);c.row_factory=sqlite3.Row
    out=dict(availability_confirmed=False,goalie_confirmed=False,opponent_goalie_confirmed=False,injury_status='unknown',sources=[])
    for table,namecol in [('lineup_snapshot','player'),('goalie_snapshot','goalie')]:
        seen=set()
        for rr in c.execute(f'select * from {table} where event_id=? and fetched_at<=? order by fetched_at desc,id desc',(event['event_id'],asof.isoformat())):
            r=dict(rr)
            source_team=team_key(sport,r['team'])
            for side in ['home','away']:
                if name_key(r['team'])==name_key(event.get(side+'_displayName','')):source_team=event[side]
            key=source_team if table=='goalie_snapshot' else (name_key(r[namecol]),source_team)
            if key in seen:continue
            seen.add(key)
            stamp=utc(r['fetched_at'])
            if asof-stamp>timedelta(hours=24):continue
            same=name_key(r[namecol])==name_key(name)
            confirmed=r.get('status')=='confirmed'
            if same:
                out['sources'].append(dict(source=r['source'],captured_at=r['fetched_at'],status=r.get('status')))
                if table=='lineup_snapshot' and confirmed:out['availability_confirmed']=r.get('starter')==1
                if table=='goalie_snapshot' and confirmed and not r.get('backup'):out['goalie_confirmed']=True
            if table=='goalie_snapshot' and confirmed and not r.get('backup') and r.get('goalie') and source_team in [event['home'],event['away']] and source_team!=team:
                out['opponent_goalie_confirmed']=True
    seen=set()
    for rr in c.execute('select * from injury_snapshot where league=? and fetched_at<=? order by fetched_at desc limit 4000',(sport,asof.isoformat())):
        r=dict(rr);key=name_key(r['player'])
        if key in seen:continue
        seen.add(key)
        if key==name_key(name) and asof-utc(r['fetched_at'])<=timedelta(hours=24):
            out['injury_status']=r['status'];break
    c.close();return out


def support_index(rows):
    groups=defaultdict(list)
    for r in rows:groups[(r['market'],r['side'],r['fold'])].append(r)
    return groups


def confirmed_goalies(event,asof):
    c=sqlite3.connect(f'file:{ROOT}/data/snapshots.db?mode=ro',uri=True);c.row_factory=sqlite3.Row
    latest={}
    for rr in c.execute('select * from goalie_snapshot where event_id=? and fetched_at<=? order by fetched_at desc,id desc',(event['event_id'],asof.isoformat())):
        r=dict(rr);team=team_key('nhl',r['team'])
        for side in ['home','away']:
            if name_key(r['team'])==name_key(event.get(side+'_displayName','')):team=event[side]
        if team in [event['home'],event['away']]:latest.setdefault(team,r)
    c.close()
    return {team:bool(r.get('goalie') and r.get('status')=='confirmed' and not r.get('backup') and
                      timedelta(0)<=asof-utc(r['fetched_at'])<=timedelta(hours=24)) for team,r in latest.items()}


def policy(row,validation,asof,entry_be,fee_multiplier,support_cache=None):
    reasons=[];p=row['model_p']
    if utc(row['start_utc'])<=asof:reasons.append('event already started')
    stamp=utc(row['captured_at']) if row.get('captured_at') else None
    if stamp is None or not timedelta(0)<=(asof-stamp)<=timedelta(minutes=30):reasons.append('quote missing, future-dated or older than 30 minutes')
    # Fold-specific selection: issue the 2026 fold, while requiring evidence on
    # both chronological tests. Never learn from future test dates at issuance.
    support={}
    direction=row['validation_side']
    for fold in [2025,2026]:
        key=(row['sport'],row['market'],direction,fold,row['date'],float(row['effective_line']),int(min(p,.99999)*20))
        if support_cache is not None and key in support_cache:
            s=support_cache[key]
        elif '__precomputed__' in validation:
            tkey='|'.join(map(str,[row['market'],direction,fold,float(row['effective_line']),int(min(p,.999999)*20)]))
            s=validation['__precomputed__'].get(tkey,dict(n=0,games=0,supported=False))
            if s.get('max_outcome_date','1900-01-01')>=row['date']:
                s=dict(n=0,games=0,supported=False,reason='support contains unavailable outcomes')
            if support_cache is not None:support_cache[key]=s
        else:
            sub=[r for r in validation.get((row['market'],direction,fold),[]) if r['date']<row['date'] and r['line']==row['effective_line']]
            s=bucket_support(sub,p)
            if support_cache is not None:support_cache[key]=s
        support[str(fold)]=s
    row['bucket_support']=support
    calibrated=all(s['supported'] for s in support.values())
    if not calibrated:reasons.append('bucket calibration lacks support in both chronological tests')
    lo,hi=row['validated_line_range']
    if not lo<=row['effective_line']<=hi:reasons.append('line outside tested threshold range')
    if row.get('push_p',0)>1e-8 and row['venue']=='Dabble':reasons.append('integer-line void needs entry repricing')
    if row['venue']=='Kalshi':
        ask=row.get('ask')
        cost=kalshi_cost(ask,multiplier=fee_multiplier) if ask is not None and 0<ask<1 else None
        row['fee_assumption']=dict(taker_multiplier=fee_multiplier,contracts=1,rounding='centicent',source='https://kalshi.com/docs/kalshi-fee-schedule.pdf')
        if cost is None:reasons.append('no usable current ask')
        if ask is not None and p-ask>.15:reasons.append('model exceeds market by more than 15 points; investigate missing context')
        if not .75<=p<=.95:reasons.append('outside requested 75–95% Kalshi leg band')
    else:
        cost=entry_be
        offered_key='offered_more' if row['side']=='More' else 'offered_less'
        if row.get(offered_key) is not True:reasons.append('requested Dabble side is unavailable or unverified')
        if entry_be is None:reasons.append('entry-specific Dabble break-even not supplied')
        if not .60<=p<=.75:reasons.append('outside requested 60–75% Dabble leg band')
    row['break_even_after_assumed_cost']=cost
    row['edge_after_assumed_cost']=p-cost if cost is not None else None
    row['dabble_3x_two_equal_independent_legs_reference']=REFERENCE_BE if row['venue']=='Dabble' else None
    if cost is not None and p<=cost:reasons.append('no positive probability edge at assumed cost')
    if row.get('player'):
        ctx=row['context']
        if not ctx.get('availability_confirmed'):reasons.append('participation unconfirmed')
        if str(ctx.get('injury_status','unknown')).lower() in ['out','ir','doubtful','suspended']:reasons.append('availability exclusion')
        if row['market']=='player_saves' and not ctx.get('goalie_confirmed'):reasons.append('starting goalie unconfirmed')
        if row['sport']=='nhl' and row['market'] in ['player_points','player_goals','player_assists'] and not ctx.get('opponent_goalie_confirmed'):reasons.append('opponent starting goalie unconfirmed')
        if row['market']=='player_anytime_td' and row['side'] in ['Less','No']:reasons.append('TD More-only policy')
    elif row['sport']=='nhl' and not all(row.get('goalie_confirmation',{}).get(t,False) for t in [row['home'],row['away']]):
        reasons.append('both starting goalies not confirmed')
    row['calibration_supported']=calibrated and lo<=row['effective_line']<=hi
    row['screen_passes']=not reasons
    # No priced strategy was preregistered and proven positive on an independent
    # test. Keep a separate explicit state rather than call every screen an edge.
    row['eligible_for_daily_build']=False
    row['paper_only']=True
    row['exclusions']=reasons+['independent priced-edge validation not established']
    return row


def score(day,days,asof=None,entry_be=None,fee_multiplier=1.,input_offers=None):
    asof=asof or datetime.now(timezone.utc)
    if (HERE/'current_sources.json').exists():
        source=json.loads((HERE/'current_sources.json').read_text())
    else:
        with gzip.open(HERE/'current_sources.json.gz','rt') as f:source=json.load(f)
    support_path=HERE/'artifacts/calibration_support.json.gz'
    if support_path.exists():
        with gzip.open(support_path,'rt') as f:compact_support=json.load(f)
    else:compact_support={}
    end=(datetime.fromisoformat(day)+timedelta(days=days)).date().isoformat()
    events=[e for e in source['events'] if day<=e['date']<end and utc(e['start_utc'])>asof and not e.get('completed') and
            e.get('status') not in ['STATUS_POSTPONED','STATUS_CANCELED','STATUS_CANCELLED']]
    for e in events:
        e['home']=team_key(e['sport'],e['home']);e['away']=team_key(e['sport'],e['away'])
    by_id={e['event_id']:e for e in events};rejected=Counter();outputs=[]
    offers=[]
    if input_offers is None:
        for b in source['dabble']:
            evs=[e for e in events if matches_dabble(b,e)]
            if len(evs)!=1:rejected['Dabble outside requested slate or no exact event match']+=1;continue
            market=STAT.get(b['stat'])
            if market not in MARKETS.get(b['league'],{}):rejected['unsupported Dabble stat']+=1;continue
            for side,field in [('More','over'),('Less','under')]:
                if b[field] and not (market=='player_anytime_td' and side=='Less'):
                    offers.append(dict(sport=b['league'],venue='Dabble',event_id=evs[0]['event_id'],player=b['player'],
                                       market=market,line=b['line'],side=side,captured_at=b['captured_at'],
                                       offered_more=b['over'],offered_less=b['under']))
        for m in source['kalshi']:
            e=market_event(m,events)
            if e is None:rejected['Kalshi outside requested slate or ambiguous team/date match']+=1;continue
            n=normalized_kalshi(m,e)
            if n is None:rejected['Kalshi unsupported settlement rule']+=1;continue
            for side,field in [('Yes','yes_ask'),('No','no_ask')]:
                offers.append(dict(n,side=side,ask=n[field]))
        c=sqlite3.connect(f'file:{ROOT}/data/snapshots.db?mode=ro',uri=True);c.row_factory=sqlite3.Row
        for e in events:
            if e['sport'] not in ['nhl','nfl']:continue
            latest={}
            for rr in c.execute("select * from kalshi_ladder_snapshot where event_id=? and market like 'PROP:%' and fetched_at<=? order by fetched_at,id",(e['event_id'],asof.isoformat())):
                r=dict(rr);latest[r['ticker']]=r
            for r in latest.values():
                market=r['market'].removeprefix('PROP:')
                if market not in MARKETS[e['sport']]:continue
                for side,field in [('Yes','yes_ask'),('No','no_ask')]:
                    if market=='player_anytime_td' and side=='No':continue
                    offers.append(dict(sport=e['sport'],venue='Kalshi',event_id=e['event_id'],player=r['player'],market=market,
                                       line=r['line'],threshold=r['threshold'],side=side,ask=r[field],ticker=r['ticker'],
                                       captured_at=r['fetched_at'],series=r['series']))
        c.close()
    else:offers=input_offers
    game_rows={};game_models={};validation={};player_models={};player_state={};pool={}
    for sport in sorted({e['sport'] for e in events}):
        game_models[sport]=load_bundle(f'{sport}_game_models')
        history=load_games(sport);state=GameState(sport)
        cutoff=min(day,asof.astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat())
        for when,batch in groupby(history,key=lambda r:r['date']):
            if when>=cutoff:break
            state.update(list(batch))
        for e in events:
            if e['sport']==sport:
                g=state.make(dict(e,gid=e['event_id'],home_score=None,away_score=None))
                for side,index in [('home',5),('away',11)]:
                    hist=state.hist.get(e[side],[])
                    g['x'][index]=scheduled_rest(sport,e[side],e['date'],source['events'],hist[-1]['date'] if hist else None,30)
                game_rows[e['event_id']]=g
        validation[(sport,'game')]=({'__precomputed__':compact_support[sport+'|game']} if sport+'|game' in compact_support else support_index(read_rows(HERE/f'{sport}_game_oos.jsonl.gz')))
        if sport not in ['nhl','nfl']:continue
        player_models[sport]=load_bundle(f'{sport}_models')
        raw,_=enrich_raw(sport);ctx=Context(sport);prior=PriorState(sport)
        for when,batch in groupby(raw,key=lambda r:r['date']):
            if when>=cutoff:break
            batch=list(batch);ctx.update(batch);prior.update_batch(batch)
        player_state[sport]=(ctx,prior)
        identities=defaultdict(list)
        for pid,h in ctx.players.items():
            last=h[-1]
            if (datetime.fromisoformat(cutoff).date()-datetime.fromisoformat(last['date']).date()).days<=90:
                identities[name_key(last['name'])].append(dict(last,team=team_key(sport,last['team'])))
        pool[sport]={k:v[0] for k,v in identities.items() if len(v)==1}
        validation[(sport,'player')]=({'__precomputed__':compact_support[sport+'|player']} if sport+'|player' in compact_support else support_index(read_rows(HERE/f'{sport}_oos.jsonl.gz')))
    memo={};support_memo={};goalie_memo={}
    for offer in offers:
        if offer.get('venue') not in ['Dabble','Kalshi']:raise ValueError('Unsupported venue')
        if offer.get('side') not in (['More','Less'] if offer['venue']=='Dabble' else ['Yes','No']):raise ValueError('Invalid venue settlement side')
        event=by_id.get(str(offer['event_id']))
        if not event:rejected['input event outside future slate']+=1;continue
        sport=event['sport'];market=offer['market'];side=offer['side']
        if offer.get('sport')!=sport:rejected['offer sport/event mismatch']+=1;continue
        base=dict(offer,date=event['date'],start_utc=event['start_utc'],home=event['home'],away=event['away'],model_version=VERSION)
        if offer.get('player'):
            art=player_models[sport].get((market,2026));player=pool[sport].get(name_key(offer['player']))
            if not art or not player or player['team'] not in [event['home'],event['away']]:
                rejected['no unambiguous active player/team/market history']+=1;continue
            key=(sport,offer['event_id'],player['pid'],market)
            if key not in memo:
                ctx,prior=player_state[sport]
                query=dict(player,date=event['date'],season=event['season'],gid=event['event_id'],home=player['team']==event['home'],
                           opp=event['away'] if player['team']==event['home'] else event['home'],y={})
                b=prior.make(query,market);v={k:b.get(k) for k in BASE_KEYS};v.update(ctx.make(query,market))
                for prefix,team in [('',query['team']),('opp_',query['opp'])]:
                    hist=ctx.teams.get(team,[])
                    rest=scheduled_rest(sport,team,event['date'],source['events'],hist[-1]['date'] if hist else None)
                    v[prefix+'rest']=rest;v[prefix+'b2b']=float(rest==1)
                x=[v[k] for k in KEYS];mu=float(predict(art['model'],[x],market)[0])
                memo[key]=(b,mu,context_for(sport,offer['player'],event,asof,player['team']),exposure_cv(x) if sport=='nhl' else None)
            b,mu,ctx,cv=memo[key]
            if art['distribution']['calibration_cutoff']>=min(event['date'],asof.date().isoformat()):raise ValueError('Artifact not available before issuance/event')
            line=offer.get('line')
            if offer.get('threshold') is not None:
                threshold=offer['threshold']
                if not float(threshold).is_integer() or threshold<0:raise ValueError('N+ requires a nonnegative integer')
                line=float(threshold)-.5
            if line is None:rejected['missing contract boundary']+=1;continue
            over,under,push=masses(mu,line,art['distribution'],exposure_cv=cv);raw=masses(mu,line,art['distribution'],False,cv)
            more=side in ['More','Yes'];p=float(over if more else under)
            if offer['venue']=='Kalshi' and not more:p=1-float(over)
            base.update(team=player['team'],opp=b['opp'],pid=player['pid'],projected_mean=mu,projected_exposure=b['projected_exposure'],
                        model_p=p,raw_p=float(raw[0] if more else raw[1]),push_p=float(push),effective_line=line,exposure_cv=cv,
                        validation_side='More' if more else 'Less',validated_line_range=[min(art['lines']),max(art['lines'])],
                        features_asof=b['features_asof'],context=ctx,calibration_cutoff=art['distribution']['calibration_cutoff'])
            group=validation[(sport,'player')]
        else:
            art=game_models[sport].get((market,2026))
            if not art:rejected['game family has no validated artifact']+=1;continue
            row=game_rows[event['event_id']];mu=float(art['model'].predict([row['x']])[0]);line=offer['line']
            if art['distribution']['calibration_cutoff']>=min(event['date'],asof.date().isoformat()):raise ValueError('Game artifact not available before issuance/event')
            over,under,push=masses(mu,line,art['distribution']);raw=masses(mu,line,art['distribution'],False)
            yes_more=offer.get('yes_direction','More')=='More'
            pyes=float(over if yes_more else (1-over if market=='MONEYLINE' else under))
            praw=float(raw[0] if yes_more else (1-raw[0] if market=='MONEYLINE' else raw[1]))
            p=pyes if side=='Yes' else 1-pyes
            direction='More' if (side=='Yes')==yes_more else 'Less'
            base.update(projected_mean=mu,model_p=p,raw_p=praw if side=='Yes' else 1-praw,
                        push_p=0.,effective_line=line,validation_side=direction,features_asof=row['features_asof'],
                        validated_line_range=[min(art['lines']),max(art['lines'])],calibration_cutoff=art['distribution']['calibration_cutoff'])
            if sport=='nhl':
                if event['event_id'] not in goalie_memo:goalie_memo[event['event_id']]=confirmed_goalies(event,asof)
                base['goalie_confirmation']=goalie_memo[event['event_id']]
            group=validation[(sport,'game')]
        outputs.append(policy(base,group,asof,entry_be,fee_multiplier,support_memo))
    result=dict(asof=asof.isoformat(),date=day,days=days,model_version=VERSION,paper_only=True,
                events=events,n_offers=len(offers),n_scored=len(outputs),unmatched=dict(rejected),
                n_supported=sum(r['calibration_supported'] for r in outputs),n_screen_passes=sum(r['screen_passes'] for r in outputs),
                n_eligible=0,candidates=outputs,source_capture=source['captured_at'])
    dump(HERE/f'scores_{day}.json',result)
    print(json.dumps({k:v for k,v in result.items() if k not in ['events','candidates']}),flush=True)
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--date',required=True);p.add_argument('--days',type=int,default=4)
    p.add_argument('--refresh-public',action='store_true');p.add_argument('--asof');p.add_argument('--entry-break-even',type=float)
    p.add_argument('--fee-multiplier',type=float,default=1.);p.add_argument('--offers',type=Path)
    a=p.parse_args()
    if not 1<=a.days<=8:p.error('--days must be 1..8')
    if a.entry_break_even is not None and not 0<a.entry_break_even<1:p.error('entry break-even must be between 0 and 1')
    if a.refresh_public:
        from capture import capture
        capture(a.date,a.days)
    score(a.date,a.days,utc(a.asof) if a.asof else None,a.entry_break_even,a.fee_multiplier,
          json.loads(a.offers.read_text()) if a.offers else None)
