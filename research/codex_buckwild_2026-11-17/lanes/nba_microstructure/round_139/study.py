#!/usr/bin/env python3
"""Freeze quote-derived NBA winner scenarios; never read settlement."""
from collections import Counter
import datetime as dt
from decimal import Decimal, InvalidOperation
import gzip
import hashlib
import json
from pathlib import Path

H = Path(__file__).resolve().parent
D = Decimal

def dec(value):
    try:
        number = D(str(value))
        return number if number.is_finite() else None
    except (InvalidOperation, ValueError):
        return None

def cost(price):
    return price + D('.07') * price * (1 - price)

def quote(m):
    a,b,n,az,bz = map(dec, (m.get('yes_ask_dollars'),m.get('yes_bid_dollars'),m.get('no_ask_dollars'),m.get('yes_ask_size_fp'),m.get('yes_bid_size_fp')))
    if m.get('status') not in ('open','active') or any(v is None for v in (a,b,n,az,bz)):
        return None
    if not (0 < b <= a < 1 and 0 < n < 1 and n == 1-b and az > 0 and bz > 0):
        return None
    return {'ticker':m.get('ticker'), 'ask':a, 'bid':b, 'ask_size':az, 'bid_size':bz}

def predictions(a, b):
    lo,hi=D('.01'),D('.99')
    clip=lambda x: max(lo, min(hi,x))
    mid_a=(a['bid']+a['ask'])/2
    mid_b=(b['bid']+b['ask'])/2
    p0=clip((mid_a+1-mid_b)/2)
    delta=(b['ask']-b['bid'])-(a['ask']-a['bid'])
    s=(delta>0)-(delta<0)
    return p0, clip(p0+D('.02')*s), clip(p0-D('.02')*s), s

def main():
    p=H/'capture_dec01.json.gz'
    with gzip.open(p,'rt') as f:
        record=json.load(f)
    if record['prereg_sha256']!=hashlib.sha256((H/'PREREG.md').read_bytes()).hexdigest():
        raise SystemExit('prereg hash mismatch')
    aliases={'NY':'NYK','GS':'GSW','UTAH':'UTA'}
    schedule={}
    for ev in record['reads'][0].get('body',{}).get('events',[]):
        teams=frozenset(aliases.get(c['team']['abbreviation'],c['team']['abbreviation']) for c in ev['competitions'][0]['competitors'])
        schedule.setdefault(teams,[]).append(dt.datetime.fromisoformat(ev['date'].replace('Z','+00:00')))
    events=[e for r in record['reads'][1:] for e in r.get('body',{}).get('events',[]) if '26DEC01' in e.get('event_ticker','')]
    eventids=Counter(e.get('event_ticker') for e in events)
    teamsets=Counter(frozenset(e.get('sub_title','').split(' (')[0].split(' vs ')) for e in events)
    counts=Counter(); rows=[]
    end=dt.datetime.fromisoformat(record['completed_utc'])
    for ev in events:
        eid=ev.get('event_ticker','')
        teams=frozenset(ev.get('sub_title','').split(' (')[0].split(' vs '))
        times=schedule.get(teams,[])
        if len(teams)!=2 or len(times)!=1 or eventids[eid]!=1 or teamsets[teams]!=1:
            counts['ambiguous_or_unmatched']+=1; continue
        if times[0]<=end:
            counts['post_tip']+=1; continue
        counts['matched_pregame']+=1
        raw=ev.get('markets',[])
        if len(raw)!=2 or {m.get('ticker','').rsplit('-',1)[-1] for m in raw}!=set(teams):
            counts['market_identity']+=1; continue
        values=[quote(m) for m in raw]
        if any(v is None for v in values):
            counts['quote_ineligible']+=1; continue
        a,b=sorted(values,key=lambda v:v['ticker'])
        p0,plus,minus,sign=predictions(a,b)
        item={'event':eid, 'start_utc':times[0].isoformat(), 'A':{k:float(v) if isinstance(v,D) else v for k,v in a.items()},
              'B':{k:float(v) if isinstance(v,D) else v for k,v in b.items()}, 'p0_A':float(p0), 'pplus_A':float(plus),
              'pminus_A':float(minus), 'width_sign':sign, 'signals':{}}
        for label,pred in (('plus',plus),('minus',minus)):
            item['signals'][label]=[]
            for side,q,pr in (('A',a,pred),('B',b,1-pred)):
                if pr>cost(q['ask']):
                    item['signals'][label].append({'side':side,'probability':float(pr),'fee_proxy_cost':float(cost(q['ask'])),
                       'stress_cost':float(cost(q['ask']+D('.01'))) if q['ask']+D('.01')<1 else None})
        rows.append(item); counts['eligible']+=1
    out={'summary':{'captured_utc':record['completed_utc'],'errors':record['errors'],
         'schedule_games':sum(map(len,schedule.values())),'matched_dec01_event_count':len(events),'counts':dict(counts),
         'non_tied_games':sum(r['width_sign']!=0 for r in rows),
         'sign_counts':dict(Counter(str(r['width_sign']) for r in rows)),
         'signals_plus':sum(len(r['signals']['plus']) for r in rows),'signals_minus':sum(len(r['signals']['minus']) for r in rows),
         'planned_tests':4,'tests_run':0,'settled_games':0,'inference':'not available: only one forward date; outcomes not read',
         'capture_sha256':hashlib.sha256(p.read_bytes()).hexdigest()}, 'rows':rows}
    path=H/'cohort_dec01.json'
    if path.exists(): raise SystemExit('refusing to overwrite cohort')
    path.write_text(json.dumps(out,sort_keys=True,indent=2)+'\n')
    print(json.dumps(out['summary'],sort_keys=True,indent=2))

if __name__=='__main__':main()
