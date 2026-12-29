"""Paper-only all-sport captured-market scanner. Never imports execution clients.

python3 research/lockalts/scan.py --date 2026-11-04
python3 research/lockalts/scan.py --date 2026-11-05 --tickets 4 --max-legs 101

Output uses place_ab.py's {prod_ask, legs} schema. That executor only supports
YES legs, so NO opportunities remain diagnostic. This program never runs it.
"""
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
import argparse
import fcntl
import gzip
import json
import math

from common import ROOT, HERE, PT, VERSION, day, now, stamp, norm, number, market, ro, read, write, distance_bin, digest
from tail import corrected, family, cell
from contract_mapping import canonical_offer, pmf_probability


def recent_markets(asof, target):
    c=ro('data/snapshots.db')
    # Query by target date first; never use the final/latest row from the future
    # when evaluating a historical as-of. Raw_json carries status and rules.
    from audit import ticker_info
    latest={};seen=Counter()
    # A date substring is only a coarse filter; the parsed PT date below is
    # authoritative. This avoids copying multi-GB archives into the scanner.
    datecode=datetime.strptime(target,'%Y-%m-%d').strftime('%y%b%d').upper()
    for raw in c.execute('select * from kalshi_ladder_snapshot where ticker like ?',('%-'+datecode+'%',)):
        r=dict(raw);ts=stamp(r['fetched_at'])
        if ts is None or ts>asof:continue
        ti=ticker_info(r['ticker'])
        if (day(r['start_utc']) or ti['ticker_date'])!=target:continue
        seen[r['league']]+=1
        if r['ticker'] not in latest or ts>stamp(latest[r['ticker']]['fetched_at']):latest[r['ticker']]=r
    c.close()
    # Team totals / college ladders may exist only in the saved raw capture.
    # Keep this source read-only and do not pretend an old capture is current.
    paths=sorted((ROOT/'research').glob('codex_nov4*/capture/*markets*.json'))
    for path in paths:
        try:
            data=read(path);rows=data if isinstance(data,list) else data.get('markets',data.get('payload',{}))
            if isinstance(rows,dict):rows=rows.get('markets',[])
            if not isinstance(rows,list):continue
            capture=data.get('captured_at') if isinstance(data,dict) else None
            for raw in rows:
                ticker=raw.get('ticker');ti=ticker_info(ticker);ts=stamp(capture)
                if ti['ticker_date']!=target or ts is None or ts>asof:continue
                if ticker in latest and stamp(latest[ticker]['fetched_at'])>=ts:continue
                latest[ticker]=dict(ticker=ticker,league=ti['sport'],market=ti['market'],
                    event_id='',start_utc=raw.get('game_start'),fetched_at=capture,
                    yes_ask=number(raw.get('yes_ask_dollars')),no_ask=number(raw.get('no_ask_dollars')),
                    yes_ask_size=number(raw.get('yes_ask_size_fp')),no_ask_size=number(raw.get('no_ask_size_fp')),
                    player='',line=(-number(raw['floor_strike']) if ti['market']=='spread' and number(raw.get('floor_strike')) is not None else number(raw.get('floor_strike'))),raw_json=json.dumps(raw),
                    source_path=str(path.relative_to(ROOT)))
        except (ValueError,OSError,AttributeError):continue
    return list(latest.values()),dict(seen)


def forecasts(asof,target,explicit=None):
    """Only frozen distributions generated before as-of; never current replays."""
    index={};receipts=[]
    for path in sorted((ROOT/'data/predictions').glob('*.json')):
        try:d=read(path)
        except (ValueError,OSError):continue
        generated=d.get('generated');ts=stamp(generated)
        if d.get('date')!=target or ts is None or ts>asof:continue
        sport=d.get('league')
        for _,player in d.get('players',{}).items():
            for mk,distribution in player.get('markets',{}).items():
                if not isinstance(distribution,dict) or not distribution.get('pmf'):continue
                cutoff=str(distribution.get('features_asof') or player.get('features_asof') or '')[:10]
                if not cutoff or cutoff>=target:continue
                k=(sport,str(player.get('event_id') or ''),norm(player.get('display')),market(mk))
                if k not in index or ts>stamp(index[k]['issued_at']):
                    index[k]=dict(distribution=distribution,p=player,issued_at=generated,
                        model_version=d.get('model_version') or distribution.get('family') or 'unknown',
                        source=str(path.relative_to(ROOT)),features_asof=cutoff)
        receipts.append(dict(path=str(path.relative_to(ROOT)),sha256=digest(path),generated=generated))
    direct={}
    if explicit:
        d=read(explicit)
        if not isinstance(d,dict) or not isinstance(d.get('forecasts'),list):
            raise ValueError('--forecasts expects {generated_at, forecasts:[...]}')
        ts=stamp(d.get('generated_at'))
        if ts is None or ts>asof:raise ValueError('Explicit forecasts need a proven past generated_at')
        for row in d['forecasts']:
            if row.get('ticker'):
                direct[(row['ticker'],row.get('exchange_side','yes'))]=dict(row,issued_at=d['generated_at'])
        receipts.append(dict(path=str(explicit),sha256=digest(explicit),generated=d['generated_at']))
    return index,direct,receipts


def build_tickets(legs,count=4,maxlegs=101,minlegs=20,minmult=250.,retention=.8):
    """Balance 2-4 paper tickets with <=75% per-leg exposure and one/game.

    No unsupported same-game pair is allowed. Distinct ticket sets required.
    A no-certificate or too-small universe produces blocked schema packets.
    """
    if not 2<=count<=4:raise ValueError('tickets must be 2 through 4')
    if not 1<=maxlegs<=101:raise ValueError('max-legs must be 1 through 101')
    if not 1<=minlegs<=maxlegs:raise ValueError('min-legs must be <= max-legs')
    if not 0<retention<=1:raise ValueError('maker payout retention must be in (0,1]')
    exposure=Counter();packets=[];seen=set();cap=max(1,math.floor(.75*count))
    ordered=sorted([r for r in legs if number(r.get('p')) is not None and r['p']>=.97
                    and number(r.get('price')) is not None and .85<=r['price']<=.93],
                   key=lambda r:(-r['p']+r['price'],r['ticker']))
    for i in range(count):
        chosen=[];games=set()
        # Each ticket sees a rotated pool, then prefers lesser-used legs.
        rotated=ordered[i::count]+[r for j,r in enumerate(ordered) if j%count!=i]
        rank={r['ticker']:j for j,r in enumerate(rotated)}
        for r in sorted(rotated,key=lambda r:(exposure[r['ticker']],rank[r['ticker']])):
            if exposure[r['ticker']]>=cap or r['game_key'] in games:continue
            chosen.append(r);games.add(r['game_key'])
            if len(chosen)>=maxlegs:break
        product=math.prod(r['price'] for r in chosen)
        key=tuple(sorted(r['ticker'] for r in chosen))
        failures=[]
        if len(chosen)<minlegs:failures.append(f'fewer than {minlegs} certified distinct-game legs under exposure cap')
        if not chosen or retention/product<minmult:failures.append(f'illustrative maker multiplier below {minmult:g}x')
        if key in seen:failures.append('duplicate ticket composition')
        if failures:
            packets.append(dict(prod_ask=1.,legs=[],paper_only=True,status='blocked',
                reasons=failures,candidate_legs=len(chosen),candidate_posted_multiplier=1/product if chosen else None))
            continue
        seen.add(key)
        for r in chosen:exposure[r['ticker']]+=1
        pvalues=[r['p'] for r in chosen]
        packets.append(dict(prod_ask=product,legs=chosen,paper_only=True,status='paper_ready',
            posted_multiplier=1/product,illustrative_maker_multiplier=retention/product,
            probability_lower_without_dependence_assumption=max(0.,1-sum(1-p for p in pvalues)),
            probability_upper_without_dependence_assumption=min(pvalues),
            independence_probability_scenario=math.prod(pvalues),
            note='No calibrated joint ticket probability. Parent quote and fees are unknown. Never executed by this scanner.'))
    return packets,dict(exposure)


def append_paper(record):
    path=ROOT/'research/paper_trading/lockalts_log.jsonl'
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('a') as stream:
        fcntl.flock(stream,fcntl.LOCK_EX)
        stream.write(json.dumps(record,allow_nan=False)+'\n')
        stream.flush()
        fcntl.flock(stream,fcntl.LOCK_UN)


def run(args):
    scan_marker=getattr(args,'marker',VERSION)
    asof=stamp(args.as_of) if args.as_of else datetime.now(timezone.utc).timestamp()
    if asof is None:raise ValueError('--as-of needs a timezone-aware ISO timestamp')
    target=args.date or datetime.fromtimestamp(asof,PT).date().isoformat()
    tag=args.run_id or datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    if not tag.replace('_','').replace('-','').isalnum():raise ValueError('Invalid run id')
    out=HERE/'runs'/tag
    if out.exists():raise ValueError('Run folder already exists; use a new run id')
    artifact=read(HERE/'tail_model.json');registry=read(HERE/'certificates.json')
    artifact_in_future=stamp(artifact['generated_at'])>asof
    markets,coverage=recent_markets(asof,target)
    index,direct,receipts=forecasts(asof,target,args.forecasts)
    c=ro('data/master.db');events={(r['league'],str(r['event_id'])):dict(r) for r in c.execute('select * from events')};c.close()
    audited=[];admitted=[];reasons=Counter()
    for r in markets:
        raw=json.loads(r['raw_json']);mk=market(r['market']);sport=r['league'];eid=str(r.get('event_id') or '')
        e=events.get((sport,eid),{});start=r.get('start_utc') or e.get('start_utc')
        for exchange in ('yes','no'):
            ask=number(r.get(exchange+'_ask'));size=number(r.get(exchange+'_ask_size'))
            row=dict(ticker=r['ticker'],event=raw.get('event_ticker') or r['ticker'].rsplit('-',1)[0],
                sport=sport,event_id=eid,market=mk,side='over' if exchange=='yes' else 'under',exchange_side=exchange,
                mode='pregame',start_utc=start,price=ask,ask_now=ask,ask_size=size,
                captured_at=r['fetched_at'],line=number(r.get('line')),player=r.get('player') or raw.get('title',''),
                team='',game=e.get('away_abbr','')+' @ '+e.get('home_abbr',''),
                game_key=sport+':'+(eid or r['ticker'].split('-')[1]),model_version='unknown',p=None,
                distance_bin='unknown',paper_only=True,rejection_reasons=[])
            why=row['rejection_reasons']
            mapping,mapping_errors=canonical_offer(r,e,exchange)
            row.update(mapping)
            why.extend(mapping_errors)
            if ask is None or not .85<=ask<=.93:why.append('ask outside 85-93c')
            if stamp(start) is None or stamp(start)<=asof:why.append('missing start or game already started')
            if raw.get('status')!='active':why.append('market not active')
            if asof-stamp(r['fetched_at'])>args.max_quote_age:why.append('stale capture')
            if size is None or size<=0:why.append('unverified ask depth')
            if artifact_in_future:why.append('calibration artifact was created after as-of')
            supplied=direct.get((r['ticker'],exchange))
            f=index.get((sport,eid,norm(r.get('player')),mk))
            if supplied:
                row.update({k:supplied[k] for k in ('p','model_version','team','distance_bin') if k in supplied})
                row['issued_at']=supplied['issued_at']
                if supplied.get('independent_model') is not True:
                    why.append('explicit forecast lacks independent-model provenance')
                cutoff=str(supplied.get('features_asof') or '')[:10]
                if not cutoff or cutoff>=target:
                    why.append('explicit forecast lacks an earlier feature cutoff')
                if stamp(start) is None or stamp(row['issued_at']) is None or stamp(row['issued_at'])>=stamp(start):
                    why.append('explicit forecast issuance is not proven pregame')
                if supplied.get('team') and mapping.get('team') and supplied['team']!=mapping['team']:
                    why.append('explicit forecast team disagrees with exact contract')
            elif f and row['settlement_threshold'] is not None and mk.startswith('player_'):
                pmf=f['distribution']['pmf']
                try:
                    p=pmf_probability(pmf,row['settlement_threshold'],exchange)
                except ValueError:
                    why.append('invalid frozen PMF')
                else:
                    row.update(p=max(0.,min(1.,p)),model_version=f['model_version'],team=f['p'].get('team',''),
                        issued_at=f['issued_at'],probability_source=f['source'])
                    mu=number(f['distribution'].get('mean'));sd=number(f['distribution'].get('predictive_sd'))
                    if mu is not None and sd and sd>0:
                        row['distance_bin']=distance_bin((mu-row['line'])/sd*(1 if exchange=='yes' else -1))
            if row['p'] is None:
                why.append('no time-valid independent exact-contract forecast')
            else:
                p=number(row['p'])
                if p is None or not 0<=p<=1:why.append('invalid model probability');row['p']=None
                else:
                    family_fit=artifact['families'].get(family(row))
                    if not family_fit:why.append('no matching model-version tail fit')
                    else:
                        row['raw_p']=p;row['corrected_p']=corrected(p,family_fit['params']);row['p']=row['corrected_p']
                        certificate=registry['cells'].get(cell(row),{})
                        row['certificate_key']=cell(row)
                        if not certificate.get('certified'):why.append('no certified held-out market/side/distance/price cell')
                        elif certificate['test_end']>=target:why.append('certificate test period overlaps forecast date')
                        else:
                            # A certified lower bound, not the raw point estimate,
                            # is the probability used for ticket construction.
                            row['p']=min(row['p'],certificate['simultaneous_wilson_lower'],certificate['date_block_lower'])
                        if row['p']<.97:why.append('corrected probability below 97%')
            # Historical calibration cannot substitute for tonight's status.
            # Current context must be explicit, recent, and linked to evidence.
            context=supplied or (f['p'] if f else {})
            context_at=stamp(context.get('context_asof'))
            if (not context.get('context_evidence_id') or context_at is None or
                    not 0<=asof-context_at<=args.max_quote_age):
                why.append('missing fresh injury/minutes/game-script context evidence')
            if str(context.get('injury_status','')).lower() in ('out','doubtful','questionable','restricted') or context.get('cold_start'):
                why.append('unvalidated availability or role risk')
            if exchange!='yes':why.append('place_ab.py supports YES legs only')
            if not why:
                row['leg']=raw.get('title') or row['player'];row['selection']='yes'
                row['edge']=row['p']-ask;admitted.append(row)
            reasons.update(why);audited.append(row)
    tickets,exposure=build_tickets(admitted,args.tickets,args.max_legs,args.min_legs,args.min_multiplier,args.maker_retention)
    for i,packet in enumerate(tickets):
        packet.update(marker=scan_marker,generated_at=now(),as_of=datetime.fromtimestamp(asof,timezone.utc).isoformat(),date=target)
        write(out/f'chosen_{chr(65+i)}.json',packet)
    summary=dict(marker=scan_marker,generated_at=now(),date=target,as_of=datetime.fromtimestamp(asof,timezone.utc).isoformat(),
        paper_only=True,markets=len(markets),sides=len(audited),capture_counts_by_sport=coverage,
        contract_mapping_schema=2,mapped_game_line_sides=sum(r['market'] in ('spread','ml','total','team_total') and r['event_mapping_certified'] for r in audited),
        certified_mispriced_legs=len(admitted),ready_tickets=sum(t['status']=='paper_ready' for t in tickets),
        rejection_counts=dict(reasons),leg_exposure=exposure,forecasts=receipts,
        tail_model_sha256=digest(HERE/'tail_model.json'),certificates_sha256=digest(HERE/'certificates.json'),
        ticket_files=[str((out/f'chosen_{chr(65+i)}.json').relative_to(ROOT)) for i in range(len(tickets))],
        status='paper_ready' if any(t['status']=='paper_ready' for t in tickets) else 'blocked_no_certified_portfolio')
    write(out/'scan.json',summary);write(out/'candidates.json.gz',audited)
    if not getattr(args,'no_latest',False):write(HERE/'latest_scan.json',summary)
    append_paper(summary)
    print(json.dumps(summary,indent=2))
    return summary


def parser():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--date');ap.add_argument('--as-of');ap.add_argument('--run-id')
    ap.add_argument('--forecasts',type=Path,help='Optional dated independent exact-ticker forecasts')
    ap.add_argument('--tickets',type=int,default=4);ap.add_argument('--max-legs',type=int,default=101)
    ap.add_argument('--min-legs',type=int,default=20);ap.add_argument('--min-multiplier',type=float,default=250.)
    ap.add_argument('--maker-retention',type=float,default=.8)
    ap.add_argument('--max-quote-age',type=int,default=900)
    ap.add_argument('--no-latest',action='store_true',help='Preserve the previous latest_scan receipt')
    ap.add_argument('--marker',default=VERSION,help='Research round marker written into immutable receipts')
    return ap


if __name__=='__main__':run(parser().parse_args())
