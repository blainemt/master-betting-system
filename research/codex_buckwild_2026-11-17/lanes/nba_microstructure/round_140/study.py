#!/usr/bin/env python3
"""Derive preregistered scenarios from receipts without reading settlement."""
import base64, collections, datetime as dt, gzip, hashlib, json, math, sys
from pathlib import Path
H=Path(__file__).resolve().parent

def body(r):
    b=base64.b64decode(r['body_base64'],validate=True)
    if hashlib.sha256(b).hexdigest()!=r['body_sha256']: raise ValueError('body hash mismatch')
    return json.loads(b)
def parse(s): return dt.datetime.fromisoformat(s.replace('Z','+00:00'))
def quote(m):
    try:
        a,b,n,az,bz=map(float,(m['yes_ask_dollars'],m['yes_bid_dollars'],m['no_ask_dollars'],m['yes_ask_size_fp'],m['yes_bid_size_fp']))
        if not all(map(math.isfinite,(a,b,n,az,bz))) or m['status'] not in ('active','open') or not (0<b<=a<1 and az>=1 and bz>=1 and abs(n-(1-b))<1e-8): return None
        return {'ticker':m['ticker'],'ask':a,'bid':b,'ask_size':az,'bid_size':bz,'no_ask':n}
    except (KeyError,ValueError,TypeError): return None
def scenario(q1,q2):
    delta=round((q1['ask']-q1['bid']-q2['ask']+q2['bid'])*1_000_000)
    sign=(delta>0)-(delta<0); mid=(q2['ask']+q2['bid'])/2
    clip=lambda x:max(.01,min(.99,x))
    return sign,clip(mid),clip(mid+.02*sign),clip(mid-.02*sign)
def fee(a): return .07*a*(1-a)
def market_selection(q1,q2):
    s,p0,plus,minus=scenario(q1,q2); signals={}
    for name,p in (('plus',plus),('minus',minus)):
        for side,prob,ask in (('YES',p,q2['ask']),('NO',1-p,q2['no_ask'])):
            if prob>ask+fee(ask):
                stress=ask+.01
                signals[name+'_'+side]={'probability':prob,'ask':ask,'fee':fee(ask),'stress_cost':stress+fee(stress) if stress<1 else None}
    return {'width_change_sign':s,'p0_yes':p0,'pplus_yes':plus,'pminus_yes':minus,'signals':signals}
def event_map(records, stamp):
    found=[]
    for rec in records:
        for e in body(rec)['events']:
            if stamp in e.get('event_ticker',''): found.append(e)
    return found,collections.Counter(e.get('event_ticker') for e in found),collections.Counter(frozenset(e.get('sub_title','').split(' (')[0].split(' vs ')) for e in found)
def main():
    if len(sys.argv)!=2: raise SystemExit('usage: study.py YYYY-MM-DD')
    day=dt.date.fromisoformat(sys.argv[1]); path=H/('capture_'+day.isoformat()+'.json.gz'); output=H/('cohort_'+day.isoformat()+'.json')
    if output.exists(): raise SystemExit('refusing to overwrite')
    with gzip.open(path,'rt') as f: r=json.load(f)
    if r['date_pt']!=day.isoformat() or r['prereg_sha256']!=hashlib.sha256((H/'PREREG.md').read_bytes()).hexdigest(): raise SystemExit('protocol/date mismatch')
    if r['errors']: raise SystemExit('incomplete capture: '+str(r['errors']))
    if (parse(r['second_started_utc'])-parse(r['first_completed_utc'])).total_seconds()<60: raise SystemExit('second pass started too soon')
    aliases={'NY':'NYK','GS':'GSW','UTAH':'UTA'}; sched={}
    for ev in body(r['schedule'])['events']:
        teams=frozenset(aliases.get(c['team']['abbreviation'],c['team']['abbreviation']) for c in ev['competitions'][0]['competitors'])
        sched.setdefault(teams,[]).append(ev['date'])
    stamp=day.strftime('%y%b%d').upper(); first,ids1,sets1=event_map(r['first'],stamp); second,ids2,sets2=event_map(r['second'],stamp)
    byid={e['event_ticker']:e for e in second}; counts=collections.Counter(); rows=[]; covered=set(); end=parse(r['completed_utc'])
    for ev in first:
        eid=ev.get('event_ticker',''); teams=frozenset(ev.get('sub_title','').split(' (')[0].split(' vs ')); times=sched.get(teams,[])
        if len(teams)!=2 or len(times)!=1 or ids1[eid]!=1 or sets1[teams]!=1: counts['ambiguous_or_unmatched_first']+=1; continue
        covered.add(teams)
        if end>=parse(times[0]): counts['post_tip']+=1; continue
        other=byid.get(eid)
        if other is None or ids2[eid]!=1 or sets2[teams]!=1 or frozenset(other.get('sub_title','').split(' (')[0].split(' vs '))!=teams:
            counts['missing_or_ambiguous_second']+=1; continue
        a,b=ev.get('markets',[]),other.get('markets',[])
        def identity(markets): return len(markets)==2 and {x.get('ticker','').rsplit('-',1)[-1] for x in markets}==set(teams)
        if not identity(a) or not identity(b) or {x.get('ticker') for x in a}!={x.get('ticker') for x in b}:
            counts['bad_market_identity']+=1; continue
        counts['matched_pregame_games']+=1; othermap={m['ticker']:m for m in b}
        for m in a:
            q1=quote(m); q2=quote(othermap[m['ticker']])
            if q1 is None or q2 is None: counts['invalid_ticker_quote']+=1; continue
            x={'event':eid,'scheduled_utc':times[0],'first':q1,'second':q2}; x.update(market_selection(q1,q2)); rows.append(x); counts['eligible_contracts']+=1
    summary={'capture_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'date_pt':day.isoformat(),'completed_utc':r['completed_utc'],
        'schedule_games':sum(map(len,sched.values())),'unmatched_schedule_games':sum(len(v) for k,v in sched.items() if k not in covered),
        'first_events':len(first),'second_events':len(second),'counts':dict(counts),'sign_counts':dict(collections.Counter(str(x['width_change_sign']) for x in rows)),
        'games_with_eligible_contract':len({x['event'] for x in rows}),'signal_counts':dict(collections.Counter(k for x in rows for k in x['signals'])),
        'settled':0,'tests_planned':4,'tests_run':0,'inference':'unavailable; outcomes not read'}
    output.write_text(json.dumps({'summary':summary,'rows':rows},sort_keys=True,indent=2)+'\n')
    print(json.dumps(summary,sort_keys=True,indent=2))
if __name__=='__main__': main()
