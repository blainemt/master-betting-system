"""Paper-only Kalshi coinflip scanner. No credentials, orders or RFQs.

python3 research/coinflip/detect.py
python3 research/coinflip/detect.py --markets saved_markets.json --states saved_states.json

Default: both YES and NO; public paginated market GETs, public ESPN scoreboards/live NBA PBP,
and read-only local timestamped news/forecasts. Every >=85% model flag is
append-logged, including rejected flags. Missing model evidence is an abstention.
"""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import math
from pathlib import Path
import re
import resource
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote, urlencode

from common import ROOT, HERE, PT, API, day, epoch, fee, load, public_get, ro, save, sha, stamp
from two_sided import side_probability, side_quote

sys.path.insert(0,str(ROOT))
SERIES = {
    'nba':['KXNBAGAME','KXNBASPREAD','KXNBATOTAL','KXNBATEAMTOTAL','KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT','KXNBAPRA','KXNBAPA'],
    'nhl':['KXNHLGAME','KXNHLSPREAD','KXNHLTOTAL','KXNHLGOAL','KXNHLPTS','KXNHLSOG','KXNHLSAVES'],
    'nfl':['KXNFLGAME','KXNFLSPREAD','KXNFLTOTAL','KXNFLTEAMTOTAL','KXNFLPASSYDS','KXNFLRSHYDS','KXNFLRECYDS','KXNFLREC','KXNFLTD'],
    'cbb':['KXNCAAMBGAME','KXNCAAMBSPREAD','KXNCAAMBTOTAL'],
    'cfb':['KXNCAAFGAME','KXNCAAFSPREAD','KXNCAAFTOTAL'],
}
SPORTS={'nba':'basketball/nba','nhl':'hockey/nhl','nfl':'football/nfl',
        'cbb':'basketball/mens-college-basketball','cfb':'football/college-football'}
PROPS={'KXNBAPTS':'player_points','KXNBAREB':'player_rebounds','KXNBAAST':'player_assists',
       'KXNBA3PT':'player_threes','KXNBAPRA':'player_points_rebounds_assists','KXNBAPA':'player_points_assists',
       'KXNHLGOAL':'player_goals','KXNHLPTS':'player_points','KXNHLSOG':'player_shots_on_goal',
       'KXNHLSAVES':'player_saves','KXNFLPASSYDS':'player_pass_yds',
       'KXNFLRSHYDS':'player_rush_yds','KXNFLRECYDS':'player_reception_yds',
       'KXNFLREC':'player_receptions','KXNFLTD':'player_anytime_td'}
ALIASES={'GS':'GSW','SA':'SAS','NY':'NYK','NO':'NOP','UTAH':'UTA','WSH':'WAS'}


def norm(s):
    import unicodedata
    return ''.join(c for c in unicodedata.normalize('NFKD',str(s or '')).casefold() if c.isalnum())


def append_log(path, records):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('a') as f:
        fcntl.flock(f,fcntl.LOCK_EX)
        for r in records:f.write(json.dumps(r,allow_nan=False,sort_keys=True)+'\n')
        f.flush()
        fcntl.flock(f,fcntl.LOCK_UN)


def collect(leagues,max_pages):
    # Independent public series GETs can run together; pagination within a
    # series remains sequential. This keeps quotes close to the state capture.
    jobs=[(league,series) for league in leagues for series in SERIES[league]]
    def one(job):
        league,series=job
        return collect_series(league,series,max_pages)
    with ThreadPoolExecutor(max_workers=4) as pool:
        parts=list(pool.map(one,jobs))
    return dict(markets=[m for p in parts for m in p['markets']],
                requests=[r for p in parts for r in p['requests']],
                errors=[e for p in parts for e in p['errors']],collected_at=stamp())


def collect_series(league,series,max_pages):
    markets=[];receipts=[];errors=[]
    cursor=None;seen=set()
    for page in range(max_pages):
        params=dict(series_ticker=series,status='open',limit=1000)
        if cursor:params['cursor']=cursor
        try:
            d,receipt=public_get(API+'/markets?'+urlencode(params));receipts.append(receipt)
        except Exception as exc:
            errors.append(dict(series=series,error=str(exc)));break
        for m in d.get('markets',[]):
            markets.append(dict(m,league=league,quote_at=receipt['fetched_at'],
                                quote_receipt=receipt,series=series))
        cursor=d.get('cursor')
        if not cursor:break
        if cursor in seen:
            errors.append(dict(series=series,error='repeated pagination cursor'));break
        seen.add(cursor)
        if page==max_pages-1:errors.append(dict(series=series,error='pagination truncated'))
    return dict(markets=markets,requests=receipts,errors=errors,collected_at=stamp())


def collect_states(leagues):
    states=[];receipts=[];errors=[]
    for league in leagues:
        try:
            d,receipt=public_get('https://site.api.espn.com/apis/site/v2/sports/'+SPORTS[league]+'/scoreboard')
            receipts.append(receipt)
            for e in d.get('events',[]):
                comp=e['competitions'][0];teams={}
                for t in comp['competitors']:
                    code=ALIASES.get(t['team']['abbreviation'],t['team']['abbreviation'])
                    teams[t['homeAway']]=dict(abbr=code,name=t['team']['displayName'],score=t.get('score'))
                start=comp.get('date',e.get('date'));when=datetime.fromtimestamp(epoch(start),PT)
                key=when.strftime('%y%b%d').upper()+teams['away']['abbr']+teams['home']['abbr']
                state=dict(event_id=str(e['id']),league=league,key=key,start_utc=start,teams=teams,
                           state=e['status']['type']['state'],period=e['status'].get('period'),
                           display_clock=e['status'].get('displayClock'),state_at=receipt['fetched_at'],
                           state_receipt=receipt)
                if league=='nba' and state['state']=='in':
                    summary,rs=public_get('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?'+urlencode(dict(event=e['id'])))
                    state.update(summary=summary,state_at=rs['fetched_at'],state_receipt=rs)
                    receipts.append(rs)
                states.append(state)
        except Exception as exc:errors.append(dict(league=league,error=str(exc)))
    return dict(states=states,requests=receipts,errors=errors,collected_at=stamp())


def local_context():
    m,s=ro(ROOT/'data/master.db'),ro(ROOT/'data/snapshots.db')
    context=dict(forecasts=[dict(r) for r in m.execute('SELECT * FROM forecasts')],
                 events=[dict(r) for r in m.execute('SELECT * FROM events')],
                 news=[dict(r) for r in s.execute('SELECT * FROM news_event')])
    m.close();s.close();return context


def quote_for_side(m,side):
    """Normalize API dollar fields; preserve captured opposing order size."""
    normalized={}
    for key in ('yes_bid','yes_ask','no_bid','no_ask'):
        value=m.get(key+'_dollars',m.get(key))
        if value is not None and value!='':
            # Current public dollar strings take priority. Legacy API integer
            # cent fields are accepted without confusing them with dollar floats.
            normalized[key]=float(value) if key+'_dollars' in m or not isinstance(value,int) else value/100
    for key in ('yes_bid_size','yes_ask_size','no_ask_size'):
        normalized[key]=m.get(key+'_fp',m.get(key))
    ask,depth,error=side_quote(normalized,side)
    if error:raise ValueError(error)
    return ask,depth


def contract(m,state,side='yes'):
    ticker=m['ticker'];series=m.get('series',ticker.split('-')[0]);tail=ticker.split('-')[-1]
    ask,depth=quote_for_side(m,side)
    if ticker.split('-')[1]!=state['key']:raise ValueError('exact date/matchup mapping unavailable')
    codes=[state['teams'][side]['abbr'] for side in ['home','away']]
    team=next((code for code in codes if (ticker.split('-')[-2] if series in PROPS else tail).startswith(code)),None)
    title=m.get('yes_sub_title') or m.get('title','')
    market='ML' if series.endswith('GAME') else 'SPREAD' if series.endswith('SPREAD') else 'TEAM_TOTAL' if series.endswith('TEAMTOTAL') else 'TOTAL' if series.endswith('TOTAL') else 'PROP:'+PROPS.get(series,'unsupported')
    player=title.split(':')[0] if series in PROPS else 'GAME:'+state['key']
    threshold=None;line=None;selection=None;family=None
    if market=='ML':
        if tail not in codes:raise ValueError('winner team unavailable')
        team=tail;selection=next(side for side in ['home','away'] if state['teams'][side]['abbr']==team);family='win'
    elif market=='SPREAD':
        if not team:raise ValueError('spread team unavailable')
        match=re.fullmatch(re.escape(team)+r'(\d+)',tail)
        if not match:raise ValueError('unrecognized spread strike')
        threshold=int(match[1]);line=-(threshold-.5)
        if m.get('strike_type')!='greater' or float(m.get('floor_strike',-999))!=threshold-.5:
            raise ValueError('spread settlement boundary not verified as N+')
        selection=next(side for side in ['home','away'] if state['teams'][side]['abbr']==team)
    elif market=='TEAM_TOTAL':
        if not team:raise ValueError('team-total team unavailable')
        match=re.fullmatch(re.escape(team)+r'(\d+)',tail)
        if not match:raise ValueError('unrecognized team-total strike')
        threshold=int(match[1]);line=threshold-.5;selection='over';family='team_total'
        if m.get('strike_type')!='greater' or float(m.get('floor_strike',-999))!=line:
            raise ValueError('team-total settlement boundary not verified as N+')
    else:
        if not tail.isdigit():raise ValueError('explicit integer N+ strike unavailable')
        threshold=int(tail);line=threshold-.5;selection='over'
        if m.get('strike_type')!='greater' or float(m.get('floor_strike',-999))!=line:
            raise ValueError('contract settlement boundary not verified as N+')
        family='total' if market=='TOTAL' else {'player_points':'pts','player_rebounds':'reb',
            'player_assists':'ast','player_threes':'tpm'}.get(PROPS.get(series))
    return dict(ticker=ticker,event=m.get('event_ticker'),event_id=state['event_id'],game=state['teams']['away']['abbr']+' @ '+state['teams']['home']['abbr'],
        game_key=state['league']+':'+state['event_id'],start_utc=state['start_utc'],league=state['league'],
        team=team,player=player,market=market,selection=selection,line=line,threshold=threshold,family=family,
        leg=title,side=side,outcome_label=('YES: ' if side=='yes' else 'NO: ')+title,
        price=ask,yes_ask=quote_for_side(m,'yes')[0] if side=='yes' else None,
        ask_now=ask,quote_at=m.get('quote_at'),
        state_at=state['state_at'],state=state['state'],p=None,model_source=None,
        depth=depth if depth is not None else 0.,
        quote_basis='recorded YES ask' if side=='yes' else 'recorded NO ask, checked against 1 minus YES bid',
        no_depth_basis='NO ask size or identical opposing YES bid size' if side=='no' else None,
        status=m.get('status'),quote_receipt=m.get('quote_receipt'),state_receipt=state.get('state_receipt'),
        settlement_boundary_verified=True,order_ready=False,paper_only=True)


def score_pregame(row,ctx,now,state=None):
    candidates=[f for f in ctx['forecasts'] if str(f['event_id'])==row['event_id'] and
        norm(f['player'])==norm(row['player']) and 'PROP:'+f['market']==row['market'] and f['line']==row['line'] and
        epoch(f['locked_at']) is not None and epoch(f['start_utc']) is not None and
        epoch(f['locked_at'])<epoch(f['start_utc']) and epoch(f['locked_at'])<=now]
    if candidates:
        f=max(candidates,key=lambda f:(f['locked_at'],'v2' in f['model']))
        row.update(p=side_probability(f['prob'],row.get('side','yes')),model_yes_p=f['prob'],model_mean=f.get('mean'),
                   model_source=f['model'],model_at=f['locked_at'],model_id=f['id'],
                   probability_basis='exact-strike pregame frozen forecast; no news adjustment')
    elif row['market'] in ('ML','SPREAD','TOTAL','TEAM_TOTAL'):
        # Consume exact, timestamped model outputs; rebuilding whole historical
        # team panels inside a quote scan is too slow for a live detector.
        game_rows=[f for f in ctx.get('game_forecasts',[]) if
            f.get('ticker')==row['ticker'] and str(f.get('event_id'))==row['event_id'] and
            f.get('market')==row['market'] and f.get('selection')==row['selection'] and
            (row['market']!='TEAM_TOTAL' or f.get('team')==row.get('team')) and
            f.get('line')==row['line'] and f.get('source')=='our_model' and
            epoch(f.get('model_at')) is not None and epoch(f['model_at'])<=now and
            epoch(f.get('features_asof')) is not None and epoch(f['features_asof'])<epoch(row['start_utc']) and
            isinstance(f.get('prob'),(int,float)) and 0<=f['prob']<=1]
        if game_rows:
            f=max(game_rows,key=lambda r:r['model_at'])
            row.update(p=side_probability(f['prob'],row.get('side','yes')),model_yes_p=f['prob'],
                model_source=f.get('model_version'),model_at=f['model_at'],
                model_input_time_verified=True,model_provenance=f,
                probability_basis='supplied timestamped exact-contract output from our game model')
    # No book probability or uncalibrated injury bump is substituted for our model.
    return row


def validate(row,policy,now,slippage=.02,contracts=1):
    reasons=[]
    p=row.get('p');ask=row.get('price')
    if row.get('side','yes') not in ('yes','no'):reasons.append('unsupported_outcome_side')
    if not isinstance(p,(int,float)) or not math.isfinite(p) or not .85<=p<=1:reasons.append('model_probability_below_85_or_missing')
    if ask is None or not .35<=ask<=.65:reasons.append('outside_coinflip_ask_band')
    if row.get('status') not in ('active','open'):reasons.append('market_not_open')
    if row.get('depth',0)<contracts:reasons.append('insufficient_displayed_depth')
    if not row.get('event') or not row.get('game_key'):reasons.append('missing_exact_game_identity')
    if not row.get('settlement_boundary_verified'):reasons.append('unverified_settlement_boundary')
    for key,limit in [('quote_at',30 if row.get('state')=='in' else 120),('state_at',30 if row.get('state')=='in' else 120)]:
        t=epoch(row.get(key))
        if t is None or not 0<=now-t<=limit:reasons.append(key+'_missing_stale_or_future')
    q,s=epoch(row.get('quote_at')),epoch(row.get('state_at'))
    if q is not None and s is not None and abs(q-s)>(15 if row.get('state')=='in' else 120):reasons.append('unsynchronized_quote_and_state')
    for key in ['quote_receipt','state_receipt']:
        receipt=row.get(key) or {}
        # Both data feeds may serve cached responses. Receipt time alone is insufficient.
        from email.utils import parsedate_to_datetime
        try:
            server=parsedate_to_datetime(receipt.get('server_date','')).timestamp()
            age=float(receipt.get('cache_age') or 0)
            if not -2<=now-server<=120 or age>30:reasons.append(key+'_cached_or_stale')
        except (ValueError,TypeError,AttributeError):reasons.append(key+'_unverified_server_time')
    if row.get('state')=='post':reasons.append('game_finished')
    if row.get('state')=='pre' and (epoch(row.get('start_utc')) is None or epoch(row['start_utc'])<=now):reasons.append('scheduled_start_already_passed')
    if row.get('state')=='in' and not row.get('live_state_verified'):reasons.append('live_prefix_or_priors_unverified')
    if row.get('model_stale_after_news'):reasons.append('model_predates_material_news')
    if row.get('model_input_time_verified') is False:reasons.append('game_model_input_timestamp_unverified')
    if row.get('state')=='pre' and row.get('market','').startswith('PROP:') and (
        row.get('model_yes_p') in (0.,1.) or row.get('model_mean')==0.):
        # A missing exposure/role estimate can produce zero in a frozen forecast.
        # Complementing that value cannot establish a certain NO probability.
        reasons.append('degenerate_pregame_prop_distribution')
    certified=set(policy.get('certified_triggers',[]))
    supported=[]
    for cell in policy.get('tests',[]):
        ci=cell.get('representative_games_wilson95') or [None,None]
        stressed=(cell.get('economics',{}).get('0.05') or {}).get('roi')
        # Round 1 evidence tested YES only. It cannot certify its complement.
        if (cell.get('side','yes')==row.get('side','yes') and
            cell.get('trigger') in certified and cell.get('representative_games_n',0)>=100 and
            ci[0] is not None and ci[0]>=.85 and cell.get('by_q85',1)<=.05 and
            stressed is not None and stressed>0):supported.append(cell['trigger'])
    if not set(supported).intersection(row.get('triggers',[])):reasons.append('trigger_has_no_OOS_coinflip_certification')
    if ask is not None:
        fill=min(.99,ask+slippage);cost=fill+fee(fill,contracts)
        row.update(stressed_fill_price=fill,all_in_cost=cost,ev_per_contract=p-cost if isinstance(p,(int,float)) else None)
        if isinstance(p,(int,float)) and p<=cost:reasons.append('no_edge_after_slippage_and_fees')
    row.update(qualified=not reasons,rejections=reasons,paper_only=True,order_ready=False)
    return row


def scan(markets,states,ctx,policy,now,live_model=True,sides=('yes','no')):
    state_map={(s['league'],s['key']):s for s in states};rows=[];unmapped=Counter()
    for m,side in ((m,side) for m in markets for side in sides):
        try:
            ask,_=quote_for_side(m,side)
            if not .35<=ask<=.65:continue
            key=m['ticker'].split('-')[1];state=state_map.get((m.get('league'),key))
            if state is None:
                unmapped[m.get('league','unknown')]+=1;continue
            row=contract(m,state,side);row['triggers']=['all_coinflip']
            event_news=[n for n in ctx['news'] if str(n.get('event_id'))==row['event_id'] and
                        epoch(n['first_seen_at']) is not None and epoch(n['first_seen_at'])<=now]
            recent=[n for n in event_news if now-epoch(n['first_seen_at'])<=3600]
            row['news']=[{k:n.get(k) for k in ['id','player','team','kind','new_status','first_seen_at']} for n in recent]
            if any(n['kind']=='injury_status' and n['new_status']=='out' for n in recent):row['triggers'].append('injury_out_60m')
            if any(n['kind']=='lineup_confirmed' for n in recent):row['triggers'].append('lineup_60m')
            outs=[n for n in recent if n['kind']=='injury_status' and n['new_status']=='out']
            for n in outs:
                prior=[f for f in ctx['forecasts'] if f['league']=='nba' and f['market']=='player_points' and
                       norm(f['player'])==norm(n['player']) and f.get('mean') is not None and
                       epoch(f['start_utc']) is not None and epoch(f['locked_at']) is not None and
                       epoch(f['locked_at'])<epoch(f['start_utc'])<epoch(n['first_seen_at'])]
                if prior and max(prior,key=lambda f:f['locked_at'])['mean']>=20:
                    row['triggers'].append('star_out_60m');break
            full_team=next((v['name'] for v in state['teams'].values() if v['abbr']==row['team']),None)
            if full_team and any(norm(n['team'])==norm(full_team) and norm(n['player'])!=norm(row['player']) for n in outs):row['triggers'].append('teammate_out_60m')
            if state['state']=='in' and 0<=now-epoch(row['start_utc'])<=600:row['triggers'].append('scheduled_first_10m')
            updated=epoch(m.get('updated_time'))
            if updated is not None and now-updated>=600:row['triggers'].append('stale_update_10m')
            from datetime import timedelta
            previous=(datetime.fromisoformat(day(row['start_utc']))-timedelta(days=1)).date().isoformat()
            names={norm(v['name']) for v in state['teams'].values()}
            if any(e['league']==row['league'] and day(e['start_utc'])==previous and
                   names.intersection({norm(e['home']),norm(e['away'])}) for e in ctx.get('events',[])):
                row['triggers'].append('back_to_back')
            if row['depth'] and row['depth']<=5:row['triggers'].append('small_ask_size')
            if row['league'] in ('nhl','cbb','cfb'):row['triggers'].append(row['league'])
            if state['state']=='pre':score_pregame(row,ctx,now,state)
            row['model_stale_after_news']=bool(row.get('model_at') and any(
                n['kind'] in ('injury_status','lineup_confirmed') and epoch(n['first_seen_at'])>epoch(row['model_at']) for n in event_news))
            rows.append(row)
        except (ValueError,KeyError,TypeError,IndexError) as exc:unmapped[side+':'+str(exc)]+=1
    if live_model:
        grouped=defaultdict(list)
        for r in rows:
            if r['league']=='nba' and r['state']=='in' and r.get('family'):grouped[r['event_id']].append(r)
        if grouped:
            try:
                import joblib
                from research.live_snipe.rebuild_live import build
                model=joblib.load(ROOT/'research/codex_live_2026-11-03/model.joblib')
                evidence=load(ROOT/'research/codex_live_2026-11-03/evidence_policy.json')
                for eid,rr in grouped.items():
                    state=next(s for s in states if s['event_id']==eid and s['league']=='nba')
                    if not state.get('summary'):continue
                    # The existing PBP model predicts the native YES proposition.
                    # Score it once per ticker, then complement only the binary
                    # probability. This does not certify current role priors.
                    yes_rows={r['ticker']:dict(r,side='yes') for r in rr}
                    out=build(state['summary'],list(yes_rows.values()),model,evidence,epoch(state['state_at']),now)
                    scored={r['ticker']:r for r in out['candidates']}
                    for row in rr:
                        r=scored.get(row['ticker'],{})
                        if r.get('p_model') is not None:
                            row.update(p=side_probability(r['p_model'],row['side']),model_yes_p=r['p_model'],
                                model_source=out['model_version'],model_at=state['state_at'],
                                live_state_verified=False,live_model_rejections=r.get('rejections',[]),
                                probability_basis='PBP prefix model; missing current role priors, not certified for coinflip entry',
                                current=r.get('current'),remaining=r.get('remaining'),fouls=r.get('fouls'))
            except Exception as exc:unmapped['live_model_error:'+type(exc).__name__]+=1
    # Validate at completion so long scans cannot reuse an expired early quote.
    check_now=max(now,time.time())
    for row in rows:
        if row.get('p') is not None and row['p']>=.85:row['triggers'].append('model_ge85')
        if row.get('p') is not None and row['p']>=.90:row['triggers'].append('model_ge90')
        validate(row,policy,check_now)
    return rows,dict(unmapped)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--markets',type=Path);p.add_argument('--states',type=Path)
    p.add_argument('--leagues',default='nba,nhl,nfl,cbb,cfb')
    p.add_argument('--sides',default='yes,no',help='Comma-separated YES/NO research sides; tickets remain YES-only')
    p.add_argument('--max-pages',type=int,default=10)
    p.add_argument('--policy',type=Path,default=HERE/'policy.json')
    p.add_argument('--game-forecasts',type=Path,default=HERE/'game_forecasts.json',help='Timestamped exact-contract own-model forecast JSON list')
    p.add_argument('--output',type=Path)
    p.add_argument('--log',type=Path,default=ROOT/'research/paper_trading/coinflip_log.jsonl')
    p.add_argument('--no-live-model',action='store_true')
    p.add_argument('--capture-root',type=Path,default=HERE/'captures')
    args=p.parse_args(argv)
    args.capture_root=args.capture_root.resolve()
    if args.output and args.output.exists():raise FileExistsError('Refusing to overwrite prior detector output')
    if bool(args.markets)!=bool(args.states):p.error('supply both --markets and --states for offline replay')
    leagues=args.leagues.split(',')
    sides=tuple(args.sides.split(','))
    if not sides or not set(sides)<=set(('yes','no')) or len(sides)!=len(set(sides)):p.error('unsupported or duplicate sides')
    if not set(leagues)<=set(SERIES):p.error('unsupported league')
    if args.max_pages<1:p.error('max-pages must be positive')
    started=stamp();run=started.replace(':','').replace('+','_')
    directory=args.capture_root/run;directory.mkdir(parents=True,exist_ok=False)
    md=load(args.markets) if args.markets else collect(leagues,args.max_pages)
    sd=load(args.states) if args.states else collect_states(leagues)
    if isinstance(md,list):md=dict(markets=md)
    if isinstance(sd,list):sd=dict(states=sd)
    save(directory/'markets.json.gz',md);save(directory/'states.json.gz',sd)
    ctx=local_context();save(directory/'model_news_context.json.gz',ctx)
    if args.game_forecasts and args.game_forecasts.exists():
        ctx['game_forecasts']=load(args.game_forecasts)
        save(directory/'game_forecasts.json.gz',ctx['game_forecasts'])
    policy=load(args.policy) if args.policy.exists() else dict(certified_triggers=[])
    rows,unmapped=scan(md.get('markets',[]),sd.get('states',[]),ctx,policy,time.time(),not args.no_live_model,sides)
    records=[]
    for row in rows:
        if row.get('p') is None or row['p']<.85:continue
        body=dict(kind='flag',marker='coinflip_round_2',observed_at=stamp(),scan_started=started,
                  policy_sha256=sha(args.policy) if args.policy.exists() else None,**row)
        body['flag_id']=hashlib.sha256(json.dumps(body,sort_keys=True).encode()).hexdigest()[:24]
        records.append(body)
    result=dict(marker='coinflip_round_2',started_at=started,finished_at=stamp(),mode='paper_only',order_ready=False,
        peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        markets_scanned=len(md.get('markets',[])),mapped_coinflip_contracts=len(rows),flags=len(records),
        mapped_by_side=dict(Counter(r['side'] for r in rows)),requested_sides=list(sides),
        qualified=sum(r['qualified'] for r in rows),unmapped=unmapped,
        feed_errors=md.get('errors',[])+sd.get('errors',[]),
        states_by_league_state=dict(Counter(s['league']+':'+s['state'] for s in sd.get('states',[]))),
        capture_directory=str(directory.relative_to(ROOT)),candidates=rows)
    records.append({k:v for k,v in dict(kind='scan',**result).items() if k!='candidates'})
    append_log(args.log,records)
    target=args.output or directory/'flags.json'
    if target.exists():raise FileExistsError('Refusing to overwrite prior detector output')
    save(target,result)
    print(json.dumps({k:v for k,v in result.items() if k!='candidates'},indent=2))
    return 0


if __name__=='__main__':raise SystemExit(main())
