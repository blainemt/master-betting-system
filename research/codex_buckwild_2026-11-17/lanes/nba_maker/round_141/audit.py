#!/usr/bin/env python3
"""R140 archived pregame selection audit. No network, outcomes, or settlement."""
import base64, collections, datetime as dt, decimal, gzip, hashlib, json, math, re, urllib.parse
from pathlib import Path
from zoneinfo import ZoneInfo

HERE=Path(__file__).resolve().parent
SRC=HERE.parent/'round_140'/'receipt.json.gz'
D=decimal.Decimal
with gzip.open(SRC,'rt') as f: data=json.load(f)
receipts=data['receipts']; cohort=data['result']; errors=[]

def check(test,msg):
    if not test: errors.append(msg)
def when(s): return dt.datetime.fromisoformat(s.replace('Z','+00:00'))
def norm(s): return re.sub('[^a-z0-9]','',str(s).casefold())
def decoded(r):
    raw=base64.b64decode(r['raw_b64'],validate=True)
    check(hashlib.sha256(raw).hexdigest()==r['sha256'],'bad receipt digest')
    check(r.get('status')==200 and not r.get('error'),'bad response status')
    return json.loads(raw)

# Restrict field access to schedule status/identities, pregame listing and books.
sched_receipts=[r for r in receipts if '/scoreboard' in r['url']]
event_receipts=[r for r in receipts if urllib.parse.urlparse(r['url']).path.endswith('/events')]
book_receipts=[r for r in receipts if urllib.parse.urlparse(r['url']).path.endswith('/markets/orderbooks')]
check(len(sched_receipts)==1,'expected one schedule response')
sched_raw=decoded(sched_receipts[0]); schedule=[]; seen=set()
for e in sched_raw['events']:
    eid=str(e['id']); check(eid not in seen,'duplicate schedule id');seen.add(eid)
    start=when(e['date'])
    if start.astimezone(ZoneInfo('America/New_York')).date()!=dt.date(2026,12,1): continue
    if e.get('status',{}).get('type',{}).get('state')!='pre': continue
    competitors=e['competitions'][0]['competitors']
    if len(competitors)!=2: continue
    aliases=[]
    for c in competitors:
        t=c['team']; a={norm(t.get(k,'')) for k in ('displayName','shortDisplayName','location','name')};a.discard('');aliases.append(a)
    schedule.append((eid,start,aliases))

# Rebuild page sequence from the captured request parameters and returned cursors.
expect=''; event_data=[]
for r in event_receipts:
    args=urllib.parse.parse_qs(urllib.parse.urlparse(r['url']).query)
    check(args.get('cursor',[''])[0]==expect,'cursor chain mismatch')
    check(args.get('series_ticker')==['KXNCAAMBGAME'] and args.get('status')==['open'],'bad event query')
    page=decoded(r);event_data.extend(page['events']);expect=page.get('cursor') or ''
check(bool(event_receipts) and not expect,'incomplete event pagination')
events={}
for event in event_data:
    ticker=event.get('event_ticker','')
    if not ticker.startswith('KXNCAAMBGAME-26DEC01'):continue
    check(ticker not in events,'duplicate date event')
    events[ticker]=event

# Candidate stage runs after final event response and before first book request;
# compare both bounding clocks instead of assuming an unstored candidate timestamp.
lo=when(event_receipts[-1]['end_utc']); hi=when(book_receipts[0]['start_utc'])
check(lo<=hi,'candidate time bounds reversed')
candidates={}; exclusion=collections.Counter(); ambiguous_clock=0; selected_pairs={}; ambiguous_orientations=0
for event_ticker,e in events.items():
    valid={};names=set(); bad=False
    for m in e.get('markets',[]):
        if m.get('status') not in ('open','active'):continue
        n=norm(m.get('yes_sub_title',''));t=m.get('ticker','')
        if not n or n in names or not t.startswith(event_ticker+'-') or m.get('event_ticker',event_ticker)!=event_ticker:
            bad=True;break
        names.add(n)
        try:
            bid=float(m['yes_bid_dollars']) if m.get('yes_bid_dollars') is not None else float(m['yes_bid'])/100
            ask=float(m['yes_ask_dollars']) if m.get('yes_ask_dollars') is not None else float(m['yes_ask'])/100
        except (KeyError,TypeError,ValueError):continue
        if math.isfinite(bid) and math.isfinite(ask) and 0<bid<=ask<1:valid[n]=t
    if bad or len(valid)!=2: exclusion['not_two_priced_or_ambiguous']+=1;continue
    names=list(valid)
    matches=[g for g in schedule if ((names[0] in g[2][0] and names[1] in g[2][1]) or (names[0] in g[2][1] and names[1] in g[2][0]))]
    if len(matches)!=1:exclusion['nonunique_game']+=1;continue
    gid,start,aliases=matches[0]
    orientations=int(names[0] in aliases[0] and names[1] in aliases[1])+int(names[0] in aliases[1] and names[1] in aliases[0])
    if orientations!=1: ambiguous_orientations+=1
    if (start-lo).total_seconds()<3600:exclusion['too_near_tip']+=1;continue
    if (start-hi).total_seconds()<3600:ambiguous_clock+=1;continue
    if gid in selected_pairs:exclusion['duplicate_game']+=1;continue
    selected_pairs[gid]=set(valid.values())
    for t in valid.values():
        check(t not in candidates,'duplicate selected ticker')
        candidates[t]={'game':gid,'start':start.isoformat()}
check(candidates==cohort['markets'],'candidate mapping differs')
check(ambiguous_orientations==0,'team orientation is not unique')

# Independently parse and associate all best bids, request sets and monotonic times.
frames=collections.defaultdict(list); invalid_books=0; request_return_diff=0; clock_diff=[]; tip_margins=[]
for r in book_receipts:
    body=decoded(r);requested=urllib.parse.parse_qs(urllib.parse.urlparse(r['url']).query).get('tickers',[])
    returned=body['orderbooks']; ids=[b['ticker'] for b in returned]
    if len(set(ids))!=len(ids) or set(ids)!=set(requested) or len(requested)!=len(set(requested)):request_return_diff+=1
    end=when(r['end_utc']); wall=(end-when(r['start_utc'])).total_seconds(); mono=(r['end_mono_ns']-r['start_mono_ns'])/1e9
    clock_diff.append(abs(wall-mono));check(mono<=15 and abs(wall-mono)<=2,'request timing failed')
    for b in returned:
        t=b['ticker']; book={}
        for side in ('yes','no'):
            levels=[]
            for price,size in b.get('orderbook_fp',{}).get(side+'_dollars',[]):
                p=D(str(price));q=D(str(size))
                if p.is_finite() and q.is_finite() and 0<p<1 and q>=1 and p*100==(p*100).to_integral_value():levels.append((int(p*100),q))
            if not levels:break
            high=max(x[0] for x in levels);book[side]=(high,float(sum((x[1] for x in levels if x[0]==high),D(0))))
        if len(book)!=2 or sum(book[s][0] for s in ('yes','no'))>=100:invalid_books+=1;continue
        if t not in candidates:check(False,'book ticker outside candidate set');continue
        margin=(when(candidates[t]['start'])-end).total_seconds();tip_margins.append(margin)
        if margin<3600:continue
        frames[t].append({'book':book,'end':r['end_utc'],'mono':r['end_mono_ns'],'sha256':r['sha256']})
check(request_return_diff==0,'request/return mismatches')
check(invalid_books==0,'invalid two-sided books')
check(set(frames)==set(candidates),'missing candidate first book')
pair_incomplete=sum(1 for ts in selected_pairs.values() if any(len(frames[t])!=7 for t in ts))
check(pair_incomplete==0,'game pair lacks seven frames')
gaps=[]; calculated={}
for t,sequence in frames.items():
    first=sequence[0]; b=first['book']
    gaps.extend((v['mono']-u['mono'])/1e9 for u,v in zip(sequence,sequence[1:]))
    for side,opp in [('yes','no'),('no','yes')]:
        bid=b[side][0]; ask=100-b[opp][0]; mid=D(bid+ask)/2; floor=int(mid)
        for rule,p in [('mid',floor),('mid-1',floor-1),('mid-2',floor-2),('bid+1',bid+1)]:
            if not (1<=p<ask and D(p)<=mid):continue
            path=[];prev=first['mono'];censor='end_of_short_observation'
            for frame in sequence[1:]:
                if (frame['mono']-prev)/1e9>45:censor='gap_gt_45_seconds';break
                path.append((frame['end'],100-frame['book'][opp][0],frame['sha256']))
                prev=frame['mono']
            calculated[(t,side,rule)]=(p,cohort['markets'][t]['game'],path,censor)
observed={}
for row in cohort['intentions']:
    k=(row['ticker'],row['side'],row['rule']);check(k not in observed,'duplicate intention key')
    observed[k]=(row['paper_bid_cents'],row['game'],[(p['end'],p['ask_cents'],p['sha256']) for p in row['path']],row['censor'])
check(calculated==observed,'intention/path mismatch')
summary={
 'scope':'R140 archived pregame schedule, listing, books and intentions only; no settlement/outcomes',
 'source_gzip_sha256':hashlib.sha256(SRC.read_bytes()).hexdigest(), 'raw_receipts':len(receipts),'schedule_pregame':len(schedule),'date_events':len(events),'event_pages':len(event_receipts),
 'pagination_terminal':not bool(expect),'candidate_clock_ambiguous':ambiguous_clock,'team_orientation_ambiguous':ambiguous_orientations,
 'candidate_games':len(selected_pairs),'candidate_markets':len(candidates),'exclusion_counts':dict(exclusion),
 'book_responses':len(book_receipts),'request_return_mismatch_batches':request_return_diff,'invalid_book_frames':invalid_books,
 'valid_frames':sum(map(len,frames.values())),'games_missing_a_full_pair_path':pair_incomplete,
 'min_tip_margin_seconds':min(tip_margins) if tip_margins else None,'max_wall_vs_monotonic_duration_difference_seconds':max(clock_diff) if clock_diff else None,
 'max_interframe_gap_seconds':max(gaps) if gaps else None,'interframe_gaps_over_45_seconds':sum(x>45 for x in gaps),
 'reconstructed_intentions':len(calculated),'stored_intentions':len(observed),'intention_path_exact_match':calculated==observed,
 'anomalies':errors,
 'limitations':'No independent source truth, candidate evaluation timestamp, venue clock, intervening states, queue, fills, injuries, or outcomes authenticated.'}
(HERE/'audit_results.json').write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n')
print(json.dumps(summary,indent=2,sort_keys=True))
