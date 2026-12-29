#!/usr/bin/env python3
"""Independently reconcile R140's recorded eligible universe; never access outcomes."""
import base64
import collections
import datetime as dt
import gzip
import hashlib
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / 'round_140'
DAY = '2026-12-01'
ALIASES = {'NY':'NYK','GS':'GSW','UTAH':'UTA'}


def decode(record):
    if 'error' in record or record.get('status') != 200:
        raise ValueError('request failed')
    b = base64.b64decode(record['body_base64'], validate=True)
    if hashlib.sha256(b).hexdigest() != record['body_sha256']:
        raise ValueError('response hash mismatch')
    return json.loads(b)


def when(s):
    t = dt.datetime.fromisoformat(s.replace('Z', '+00:00'))
    if t.tzinfo is None:
        raise ValueError('naive timestamp')
    return t


def quote(m):
    try:
        a,b,n,az,bz = [float(m[k]) for k in ('yes_ask_dollars','yes_bid_dollars','no_ask_dollars','yes_ask_size_fp','yes_bid_size_fp')]
        if not all(math.isfinite(x) for x in (a,b,n,az,bz)): return None
        if m['status'] not in ('active','open') or not (0 < b <= a < 1 and az >= 1 and bz >= 1 and abs(n - (1-b)) < 1e-8): return None
        return {'ticker':m['ticker'],'ask':a,'bid':b,'ask_size':az,'bid_size':bz,'no_ask':n}
    except (KeyError, ValueError, TypeError):
        return None


def teamset(event):
    return frozenset(event.get('sub_title','').split(' (')[0].split(' vs '))


def reconstruct(receipt):
    if receipt['date_pt'] != DAY or receipt['errors']: raise ValueError('date or capture error')
    records = [receipt['schedule']] + receipt['first'] + receipt['second']
    if not receipt['first'] or not receipt['second']: raise ValueError('empty listing pass')
    for r in records:
        if when(r['start_utc']) > when(r['end_utc']): raise ValueError('request clock reversed')
    if when(receipt['first_completed_utc']) < when(receipt['first'][-1]['end_utc']): raise ValueError('first pass completion before last page')
    if when(receipt['second_started_utc']) != when(receipt['second'][0]['start_utc']): raise ValueError('second pass start mismatch')
    if (when(receipt['second_started_utc']) - when(receipt['first_completed_utc'])).total_seconds() < 60: raise ValueError('less than 60 seconds')
    if when(receipt['completed_utc']) < when(receipt['second'][-1]['end_utc']): raise ValueError('capture completion before last page')
    schedule = decode(receipt['schedule'])['events']
    times = collections.defaultdict(list)
    for e in schedule:
        teams = frozenset(ALIASES.get(c['team']['abbreviation'], c['team']['abbreviation']) for c in e['competitions'][0]['competitors'])
        times[teams].append(e['date'])
    passes=[]
    for pages in (receipt['first'],receipt['second']):
        events=[]
        for i,r in enumerate(pages):
            p=decode(r)
            cursor=p.get('cursor') or ''
            if (i == len(pages)-1) != (not cursor): raise ValueError('pagination incomplete or excessive')
            events.extend(e for e in p['events'] if '26DEC01' in e.get('event_ticker',''))
        passes.append(events)
    event_ids = [collections.Counter(e.get('event_ticker') for e in events) for events in passes]
    team_counts = [collections.Counter(teamset(e) for e in events) for events in passes]
    second_by_id = {e.get('event_ticker'): e for e in passes[1]}
    rows = {}
    counts=collections.Counter()
    covered=set()
    completed=when(receipt['completed_utc'])
    for e in passes[0]:
        eid=e.get('event_ticker',''); teams=teamset(e); game_times=times.get(teams,[])
        if len(teams)!=2 or len(game_times)!=1 or event_ids[0][eid]!=1 or team_counts[0][teams]!=1:
            counts['ambiguous_or_unmatched_first']+=1; continue
        covered.add(teams)
        if completed>=when(game_times[0]): counts['post_tip']+=1; continue
        other=second_by_id.get(eid)
        if other is None or event_ids[1][eid]!=1 or team_counts[1][teams]!=1 or teamset(other)!=teams:
            counts['missing_or_ambiguous_second']+=1; continue
        a,b=e.get('markets',[]),other.get('markets',[])
        def valid_identity(markets):
            tickers=[m.get('ticker','') for m in markets]
            return len(tickers)==2 and len(set(tickers))==2 and {t.rsplit('-',1)[-1] for t in tickers}==set(teams)
        if not valid_identity(a) or not valid_identity(b) or {m['ticker'] for m in a}!={m['ticker'] for m in b}:
            counts['bad_market_identity']+=1; continue
        counts['matched_pregame_games']+=1
        b_by_id={m['ticker']:m for m in b}
        for m in a:
            x,y=quote(m),quote(b_by_id[m['ticker']])
            if x is None or y is None: counts['invalid_ticker_quote']+=1; continue
            key=(eid,m['ticker'])
            if key in rows: raise ValueError('duplicate retained ticker')
            rows[key]={'event':eid,'scheduled_utc':game_times[0],'first':x,'second':y}
            counts['eligible_contracts']+=1
    return rows, {'schedule_games':sum(map(len,times.values())),
                  'unmatched_schedule_games':sum(len(v) for k,v in times.items() if k not in covered),
                  'first_events':len(passes[0]),'second_events':len(passes[1]),'counts':dict(counts),
                  'games_with_eligible_contract':len({k[0] for k in rows}), 'hashed_responses':len(records)}


def compare(receipt, cohort, capture_hash):
    expected, summary = reconstruct(receipt)
    differences=[]
    seen={}
    for row in cohort['rows']:
        key=(row['event'],row['second']['ticker'])
        if key in seen: differences.append('duplicate cohort key: '+repr(key))
        seen[key]={k:row[k] for k in ('event','scheduled_utc','first','second')}
    for key in sorted(expected.keys()-seen.keys()): differences.append('missing cohort key: '+repr(key))
    for key in sorted(seen.keys()-expected.keys()): differences.append('extra cohort key: '+repr(key))
    for key in sorted(expected.keys() & seen.keys()):
        if expected[key] != seen[key]: differences.append('source/cohort fields differ: '+repr(key))
    for key in ('schedule_games','unmatched_schedule_games','first_events','second_events','counts','games_with_eligible_contract'):
        if summary[key] != cohort['summary'].get(key): differences.append('summary differs: '+key)
    if cohort['summary'].get('capture_sha256')!=capture_hash: differences.append('compressed capture hash mismatch')
    return {'reconstructed':summary,'cohort_rows':len(cohort['rows']),'mismatch_count':len(differences), 'differences':differences,
            'limitations':'No source-clock, venue-universe, quote-arrival, liquidity, fill, rules or settlement verification.'}


def main():
    capture=SOURCE/('capture_'+DAY+'.json.gz'); cohort=SOURCE/('cohort_'+DAY+'.json')
    with gzip.open(capture, 'rt') as f: receipt=json.load(f)
    with cohort.open() as f: stored=json.load(f)
    result=compare(receipt,stored,hashlib.sha256(capture.read_bytes()).hexdigest())
    out=HERE/'reconciliation.json'
    with out.open('x') as f: json.dump(result,f,indent=2,sort_keys=True); f.write('\n')
    print(json.dumps(result,indent=2,sort_keys=True))
    if result['mismatch_count']: raise SystemExit(1)

if __name__=='__main__': main()
