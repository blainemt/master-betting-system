#!/usr/bin/env python3
"""Print a Kalshi paper plan from local, timestamped evidence. Never trades.

Default: today's PT date, real current time, local recorded quotes. An empty
recommendation is a valid, useful result. --as-of is an explicit archival replay;
it never asserts that an old quote is executable now. Output goes to stdout.
No networking, credentials, operational imports, or shared-directory writes.
"""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
import json
import math
from pathlib import Path
import sys
from zoneinfo import ZoneInfo

from common import HERE, ROOT, FIX, VERSION, connect, stamp, number, cost, fee, kelly

PT=ZoneInfo('America/Los_Angeles')


def validate(r, asof, day, policy):
    if not isinstance(r,dict):
        return 'invalid_candidate_record'
    required=['ticker','selection','ask','model_p','captured_at','start_utc','event_id','player_key',
              'model_policy','probability_asof','projection_generated_at']
    if any(k not in r for k in required):
        return 'missing_required_fields'
    if not isinstance(r['ticker'],str) or not r['ticker'].startswith('KX'):
        return 'invalid_ticker'
    if r['selection'] not in ('over','under') or not all(number(r[x]) and 0<r[x]<1 for x in ['ask','model_p']):
        return 'invalid_probability_price_or_side'
    if r.get('sport','nba') not in ('nba','nfl','nhl','cfb'):
        return 'unsupported_sport'
    captured,start,pa,generated=map(stamp,[r['captured_at'],r['start_utc'],r['probability_asof'],r['projection_generated_at']])
    if None in (captured,start,pa,generated):
        return 'invalid_or_naive_timestamp'
    if start.astimezone(PT).date().isoformat()!=day:
        return 'outside_requested_PT_date'
    if not captured<=asof<start or r.get('state')!='pre':
        return 'future_quote_or_started_event'
    if (start-asof).total_seconds()<600:
        return 'less_than_10_minutes_to_start'
    if (asof-captured).total_seconds()>60*policy['max_quote_age_minutes']:
        return 'stale_quote'
    if pa>generated or generated>asof or (asof-generated).total_seconds()>60*policy['max_projection_age_minutes']:
        return 'stale_or_future_projection'
    # Prevent probability metadata claiming access to target-day final boxes.
    if pa>=start:
        return 'post_start_probability'
    if not policy['model_versions_by_sport'].get(r.get('sport','nba')) or r['model_policy']!=policy['model_versions_by_sport'][r.get('sport','nba')]:
        return 'unreviewed_model_version'
    if r.get('availability_confirmed') is not True:
        return 'availability_not_confirmed'
    if r.get('rules_verified') is not True:
        return 'settlement_rules_not_verified'
    if r.get('role_status') not in ('stable','confirmed_starter'):
        return 'role_not_verified'
    if r.get('injury_status') not in ('clear','available'):
        return 'injury_not_cleared'
    if not number(r.get('bid')) or not 0<=r['bid']<r['ask']:
        return 'missing_or_crossed_book'
    if r['ask']-r['bid']>.10+1e-8:
        return 'spread_over_10c'
    if r.get('fee_schedule_verified') is not True:
        return 'fee_schedule_not_verified'
    if any(k in r and (not number(r[k]) or r[k]<0 or r[k]>.14) for k in ['maker_fee_rate','taker_fee_rate']):
        return 'invalid_fee_rate'
    return None


def allocate(candidates, bankroll, policy, method='taker', exposure=None):
    """Integer contracts, fee-inclusive Kelly, absolute/game/daily risk caps.

    Does not round a small Kelly amount UP to an exchange minimum. Maker sizes
    reserve collateral even though the order might never fill.
    """
    exposure=exposure or {}
    out=[];used=exposure.get('total_at_risk',0.);event_spend=defaultdict(float,exposure.get('event_at_risk',{}));players=set();pending=[]
    players.update(tuple(p) for p in exposure.get('players',[]))
    cash=exposure.get('available_cash',bankroll)
    new_spend=0.
    for r in candidates:
        risk_p=max(.001,r['model_p']-policy['risk_haircut'])
        if method=='maker':
            limit=math.floor((r['ask']-.02+1e-9)*100)/100
            rate=r.get('maker_fee_rate',policy['maker_rate_assumption'])
        else:
            limit=r['ask'];rate=r.get('taker_fee_rate',.07)
        if limit<=0 or not number(rate) or rate<0:
            continue
        unit=cost(limit,rate=rate,quantum=policy['fee_rounding_quantum'])
        edge=risk_p-unit
        if edge<policy['minimum_net_probability_edge']:
            continue
        pending.append((edge/unit,r,limit,rate,risk_p,unit))
    pending.sort(key=lambda x:(-x[0],x[1]['ticker'],x[1]['selection']))
    for _,r,limit,rate,risk_p,unit in pending:
        who=(r.get('sport','nba'),r['player_key'])
        if who in players:
            continue
        budget=min(bankroll*kelly(risk_p,unit,policy['kelly_fraction']),
                   bankroll*policy['max_single_bankroll_fraction'],
                   bankroll*policy['max_event_bankroll_fraction']-event_spend[r['event_id']],
                   bankroll*policy['max_daily_bankroll_fraction']-used,cash-new_spend)
        # Use the conservative per-contract rounded fee for sizing; recalculate
        # the actual grouped order debit below (it can be smaller, never bigger).
        quantity=max(0,math.floor((budget+1e-10)/unit))
        depth=r.get('ask_size')
        if method=='taker':
            quantity=min(quantity,math.floor(depth)) if number(depth) and depth>=0 else 0
        if quantity<policy['minimum_contracts']:
            continue
        stake=cost(limit,count=quantity,rate=rate,quantum=policy['fee_rounding_quantum'])
        if stake>budget+1e-8:
            continue
        out.append(dict(ticker=r['ticker'],side='yes' if r['selection']=='over' else 'no',
            selection=r['selection'],sport=r.get('sport','nba'),event_id=r['event_id'],player=r.get('player',r['player_key']),
            market=r.get('market'),line=r.get('line'),order_type=method,price_limit=limit,
            contracts=quantity,stake=round(stake,8),fees=fee(limit,quantity,rate,policy['fee_rounding_quantum']),
            model_p=r['model_p'],risk_p=risk_p,raw_edge=r['model_p']-limit,
            net_edge=risk_p-stake/quantity,expected_roi=r['model_p']/(stake/quantity)-1,
            risk_adjusted_expected_roi=risk_p/(stake/quantity)-1,
            captured_at=r['captured_at'],expire_at=min(stamp(r['start_utc'])-timedelta(minutes=5),stamp(r['captured_at'])+timedelta(minutes=5)).isoformat(),
            status='paper_only',fill_assumption='not guaranteed' if method=='maker' else 'displayed size must be rechecked'))
        used+=stake;new_spend+=stake;event_spend[r['event_id']]+=stake;players.add(who)
        if len(out)>=policy['max_singles']:
            break
    return out


def local_candidates(asof, day, policy):
    """Recompute revised NBA p using strictly earlier-date boxes and artifact.

    Local quotes alone do not prove lineup/availability/rules. Those gates are
    deliberately false until a timestamped reviewed candidate feed supplies
    that evidence. We do not fabricate them from final participation.
    """
    sys.path.insert(0,str(ROOT))
    from models.nba_hierarchical import State, load_games, probability, MARKETS, VERSION as MODEL_VERSION
    from models.harness import norm_name
    c=connect('snapshots');latest={};inventory=Counter()
    for x in c.execute('SELECT league,event_id,start_utc,ticker,market,player,line,yes_bid,yes_ask,no_bid,no_ask,yes_ask_size,no_ask_size,fetched_at FROM kalshi_ladder_snapshot ORDER BY fetched_at,id'):
        r=dict(x);t=stamp(r['fetched_at']);st=stamp(r['start_utc'])
        if not t or not st or st.astimezone(PT).date().isoformat()!=day or t>asof:
            continue
        inventory[r['league']+'_recorded_quotes_for_date']+=1
        latest[r['ticker']]=r
    c.close()
    # Entire scheduled UTC date is excluded, even if a game finished earlier.
    dates={stamp(r['start_utc']).date().isoformat() for r in latest.values() if r['league']=='nba'}
    if not dates:
        return [],dict(inventory)
    state=State();names={};states={}
    games=load_games(ROOT);cursor=0
    for target in sorted(dates):
        cutoff=min(target,asof.date().isoformat())
        while cursor<len(games) and games[cursor]['date']<cutoff:
            g=games[cursor]
            state.update(g['rows'])
            for r in g['rows']:
                names[norm_name(r['name'])]=r['pid']
            cursor+=1
        states[target]={}
        for q in latest.values():
            if q['league']=='nba' and stamp(q['start_utc']).date().isoformat()==target:
                name=norm_name(q['player'] or '')
                if name in names:
                    states[target][name]=state.project(names[name],target)
    artifact=json.loads((FIX/'model_artifact.json').read_text())
    out=[]
    for q in latest.values():
        market=q['market'].removeprefix('PROP:');date=stamp(q['start_utc']).date().isoformat();name=norm_name(q['player'] or '')
        if q['league']!='nba' or market not in MARKETS:
            inventory['no_approved_probability_adapter_'+q['league']]+=1;continue
        proj=states.get(date,{}).get(name)
        if not proj:
            inventory['no_prior_projection']+=1;continue
        for selection,prefix in [('over','yes'),('under','no')]:
            ask=q[prefix+'_ask']
            if not number(ask) or not 0<ask<1:
                continue
            out.append(dict(sport='nba',event_id=str(q['event_id']),player=q['player'],player_key=name,market=market,line=q['line'],ticker=q['ticker'],
                selection=selection,ask=ask,bid=q[prefix+'_bid'],ask_size=q[prefix+'_ask_size'],model_p=probability(proj,market,q['line'],selection,artifact),
                model_policy=MODEL_VERSION,calibration_status='research_only',captured_at=q['fetched_at'],start_utc=q['start_utc'],state='pre',
                probability_asof=target_prior_cutoff(min(date,asof.date().isoformat())),projection_generated_at=asof.isoformat(),
                availability_confirmed=False,rules_verified=False,role_status='unknown',injury_status='unknown',fee_schedule_verified=False))
    return out,dict(inventory)


def target_prior_cutoff(date):
    return date+'T00:00:00+00:00'


def combo_watchlist(candidates, asof):
    # These are research *requests for a quote*, never priceable recommendations.
    normal=[r for r in candidates if r.get('is_main') is True and r.get('main_line_source') and .25<=r['ask']<=.75
            and r['model_p']-.05-cost(r['ask'])>=.03]
    if not normal:
        return {'small':[],'normal_500_1000x':[],'reason':'No fresh verified normal-line candidates; exact RFQ and joint calibration required.'}
    sys.path.insert(0,str(FIX))
    from build_normal_combo import search
    rows=[dict(r,log_cost=-math.log(r['ask']),log_p=math.log(r['model_p']),edge=r['model_p']-r['ask']) for r in normal]
    small=[];players=set();games=set()
    for r in sorted(rows,key=lambda r:-(r['model_p']-r['ask'])):
        if r['player_key'] not in players and r['event_id'] not in games:
            small.append(r);players.add(r['player_key']);games.add(r['event_id'])
        if len(small)==3:
            break
    s=[]
    for n in [2,3]:
        if len(small)>=n:
            legs=small[:n];ps=[r['model_p'] for r in legs]
            s.append(dict(legs=[dict(ticker=r['ticker'],side='yes' if r['selection']=='over' else 'no') for r in legs],
                independent_p=math.prod(ps),frechet_joint_bounds=[max(0,sum(ps)-(n-1)),min(ps)],
                indicative_product_price=math.prod(r['ask'] for r in legs),stake=0,status='requires_exact_RFQ_and_joint_validation'))
    combo=search(rows,min_legs=8,max_legs=15,max_per_event=2,beam=500)
    big=[]
    if combo:
        big=[dict(combo,stake=0,status='indicative_product_only_requires_exact_RFQ_and_joint_validation')]
    return dict(small=s,normal_500_1000x=big)


def plan(candidates,asof,day,bankroll,policy,research=False,exposure=None):
    rejected=Counter();accepted=[]
    for r in candidates:
        reason=validate(r,asof,day,policy)
        if reason:
            rejected[reason]+=1
        else:
            accepted.append(r)
    validated=[r for r in accepted if policy['status']=='validated' and r.get('segment') in policy['validated_segments'] and r.get('calibration_status')=='validated']
    et=stamp((exposure or {}).get('captured_at'))
    high=(exposure or {}).get('high_water_bankroll')
    drawdown=max(0,1-bankroll/high) if number(high) and high>0 else None
    account_verified=(exposure or {}).get('verified') is True and et is not None and 0<=(asof-et).total_seconds()<=300 and number(high) and high>=bankroll
    effective=dict(policy)
    risk_multiplier=0. if drawdown is not None and drawdown>=.20-1e-10 else .5 if drawdown is not None and drawdown>=.10-1e-10 else 1.
    for k in ['kelly_fraction','max_single_bankroll_fraction','max_event_bankroll_fraction','max_daily_bankroll_fraction']:
        effective[k]*=risk_multiplier
    if not account_verified:
        validated=[]
    recommendations=allocate(validated,bankroll,effective,exposure=exposure)
    makers=allocate(validated,bankroll,effective,'maker',exposure)
    # Maker and taker are alternative plans, never simultaneous duplicate risk.
    result=dict(version=VERSION,mode='archival_paper_replay' if research else 'current_paper_plan',asof=asof.isoformat(),date_PT=day,
        bankroll=bankroll,policy_status=policy['status'],recommended_bets=recommendations,
        maker_alternative_bets=makers,alternative_plans_do_not_combine=True,
        total_stake=sum(r['stake'] for r in recommendations),available_cash=(exposure or {}).get('available_cash',bankroll)-sum(r['stake'] for r in recommendations),
        rejection_counts=dict(rejected),accepted_evidence_rows=len(accepted),validated_evidence_rows=len(validated),account_state_verified=account_verified,
        research_paper_bets=allocate(accepted,bankroll,effective,exposure=exposure) if research else [],
        drawdown=drawdown,risk_multiplier=risk_multiplier,stop_reason='20pct_bankroll_drawdown' if risk_multiplier==0 else None,
        combo_watchlist=combo_watchlist(accepted,asof),
        reason='No validated positive-edge segment is currently enabled; hold cash.' if not validated else 'Paper recommendations only; recheck quotes and outstanding exposure.',
        safety='No order, RFQ, cancellation, credentials, network calls, or shared data writes exist in this script.')
    # Even evidence-rejected candidates can be inspected with zero allocated
    # stake. These do not bypass any gate or revive stale/started prices.
    watch=[]
    for r in candidates:
        if not isinstance(r,dict):
            continue
        t=stamp(r.get('captured_at'));st=stamp(r.get('start_utc'))
        if t and st and st.astimezone(PT).date().isoformat()==day and t<=asof<st and (asof-t).total_seconds()<=60*policy['max_quote_age_minutes'] and number(r.get('model_p')) and number(r.get('ask')) and .0<r['ask']<1 and r.get('selection') in ('over','under'):
            net=r['model_p']-.05-cost(r['ask'])
            if net>=.03:
                watch.append(dict(ticker=r['ticker'],side='yes' if r['selection']=='over' else 'no',price_limit=r['ask'],stake=0,
                    model_p=r['model_p'],risk_p=max(.001,r['model_p']-.05),net_edge=net,blocked_by=validate(r,asof,day,policy) or 'validation_gate'))
    result['zero_stake_watchlist']=sorted(watch,key=lambda r:-r['net_edge'])[:12]
    return result


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--date',help='PT slate date; defaults to current PT date')
    ap.add_argument('--as-of',help='Explicit timestamped archival replay (timezone required)')
    ap.add_argument('--bankroll',type=float,default=10.)
    ap.add_argument('--input',type=Path,help='Reviewed candidate JSON: list or object with candidates array')
    ap.add_argument('--exposure',type=Path,help='Read-only cash/open-bet/resting-order state JSON; required for future validated plans')
    ap.add_argument('--research-only',action='store_true',help='Also size evidence-complete research candidates, always paper only')
    args=ap.parse_args()
    asof=stamp(args.as_of) if args.as_of else datetime.now(timezone.utc)
    if asof is None or not number(args.bankroll) or args.bankroll<=0:
        ap.error('timezone-aware --as-of and finite positive --bankroll required')
    day=args.date or asof.astimezone(PT).date().isoformat()
    try:datetime.strptime(day,'%Y-%m-%d')
    except ValueError:ap.error('--date must be YYYY-MM-DD')
    policy=json.loads((HERE/'policy.json').read_text())
    if args.input:
        data=json.loads(args.input.read_text());candidates=data['candidates'] if isinstance(data,dict) else data;inventory={}
    else:
        candidates,inventory=local_candidates(asof,day,policy)
    if not isinstance(candidates,list):
        ap.error('candidate input must be an array')
    exposure=json.loads(args.exposure.read_text()) if args.exposure else None
    if exposure is not None:
        amounts=[exposure.get('total_at_risk'),exposure.get('available_cash'),*exposure.get('event_at_risk',{}).values()]
        if not all(number(v) and v>=0 for v in amounts):
            ap.error('exposure cash and risk amounts must be finite and nonnegative')
    result=plan(candidates,asof,day,args.bankroll,policy,bool(args.as_of or args.research_only),exposure)
    result['mode']='archival_paper_replay' if args.as_of else 'current_paper_plan'
    result['source_inventory']=inventory
    print(json.dumps(result,indent=2,allow_nan=False))


if __name__=='__main__':
    main()
