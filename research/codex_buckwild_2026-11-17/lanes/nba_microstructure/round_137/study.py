#!/usr/bin/env python3
"""Analyze the two preregistered forward listing receipts; never infer a fill."""
import collections,datetime as dt,gzip,hashlib,json,math
from decimal import Decimal,InvalidOperation
from pathlib import Path
H=Path(__file__).resolve().parent
D=Decimal

def read(name):
    with gzip.open(H/(name+'.json.gz'),'rt') as f:return json.load(f)
def dec(x):
    try:
        z=D(str(x)); return z if z.is_finite() else None
    except (InvalidOperation,ValueError):return None

def norm(m):
    y=dec(m.get('yes_ask_dollars')); b=dec(m.get('yes_bid_dollars')); n=dec(m.get('no_ask_dollars'))
    ys=dec(m.get('yes_ask_size_fp')); bs=dec(m.get('yes_bid_size_fp')); strike=dec(m.get('floor_strike'))
    if m.get('status') not in ('open','active') or strike is None:return None
    if any(x is None for x in (y,b,n,ys,bs)):return None
    if not (0<y<1 and 0<b<1 and 0<n<1 and ys>0 and bs>0 and b<=y and abs(n-(1-b))<=D('0.000001')):return None
    return {'ticker':m['ticker'],'strike':strike,'yes':y,'no':n,'yes_size':ys,'no_size':bs}
def fee(p):return p+D('.07')*p*(1-p)
def mark(a,b,stress=False):
    if stress:a+=D('.01');b+=D('.01')
    if a>=1 or b>=1:return None
    return 1-fee(a)-fee(b)
def eventmap(data):
    es=[]
    for r in data['reads']:
        if 'events?' in r['url']:es.extend(r['body'].get('events',[]))
    return {e['event_ticker']:e for e in es if '26DEC01' in e.get('event_ticker','')}
def schedule(data):
    aliases={'NY':'NYK','GS':'GSW','UTAH':'UTA'}; out={}
    for e in data['reads'][0]['body']['events']:
        c=e['competitions'][0]['competitors']; teams=frozenset(aliases.get(x['team']['abbreviation'],x['team']['abbreviation']) for x in c)
        out[teams]=dt.datetime.fromisoformat(e['date'].replace('Z','+00:00'))
    return out
def participants(e):
    try:return frozenset(e['sub_title'].split(' (')[0].split(' vs '))
    except (KeyError,AttributeError):return frozenset()
def analyze():
    x=read('pass1');z=read('pass2'); first=eventmap(x); second=eventmap(z); sched=schedule(x)
    end1=dt.datetime.fromisoformat(x['completed_utc']);end2=dt.datetime.fromisoformat(z['completed_utc'])
    summary={'pass1_errors':x['errors'],'pass2_errors':z['errors'],'schedule_games':len(sched),'first_events':len(first),'second_events':len(second),'pass_completion_gap_seconds':(end2-end1).total_seconds(),'event_counts':collections.Counter(),'markets':collections.Counter(),'pairs':collections.Counter(),'directions':{}}
    rows=[]
    for eid,e in sorted(first.items()):
        teams=participants(e);tip=sched.get(teams)
        if not tip or len(teams)!=2 or tip<=end2:
            summary['event_counts']['unmatched_or_not_pregame']+=1;continue
        summary['event_counts']['schedule_matched_pregame']+=1
        m=e.get('markets',[]); summary['markets']['first_total']+=len(m)
        counts=collections.Counter(str(n.get('floor_strike')) for n in m)
        one=[]
        for r in m:
            v=norm(r)
            if v and counts[str(r.get('floor_strike'))]==1:one.append(v)
            else:summary['markets']['first_ineligible']+=1
        one.sort(key=lambda r:(r['strike'],r['ticker']))
        byid={m['ticker']:norm(m) for m in second.get(eid,{}).get('markets',[])}
        for lo,hi in zip(one,one[1:]):
            summary['pairs']['first_eligible']+=1
            l2=byid.get(lo['ticker']);h2=byid.get(hi['ticker'])
            if not l2 or not h2 or l2['strike']!=lo['strike'] or h2['strike']!=hi['strike']:
                summary['pairs']['missing_or_ineligible_second']+=1;continue
            summary['pairs']['paired_both_passes']+=1
            rec={'event':eid,'low':lo['ticker'],'high':hi['ticker']}
            for name,a,b,c,d in [('protective',lo['yes'],hi['no'],l2['yes'],h2['no']),('reverse',hi['yes'],lo['no'],h2['yes'],l2['no'])]:
                for phase,p,q in [('first',a,b),('second',c,d)]:
                    rec[f'{name}_{phase}']=float(mark(p,q));st=mark(p,q,True)
                    rec[f'{name}_{phase}_stress']=float(st) if st is not None else None
            rows.append(rec)
    for direction in ('protective','reverse'):
        for phase in ('first','second'):
            values=[r[f'{direction}_{phase}'] for r in rows];stress=[r[f'{direction}_{phase}_stress'] for r in rows if r[f'{direction}_{phase}_stress'] is not None]
            summary['directions'][direction+'_'+phase]={'n':len(values),'positive_margin':sum(x>0 for x in values),'zero_margin':sum(x==0 for x in values),'negative_margin':sum(x<0 for x in values),'mean_margin':sum(values)/len(values) if values else None,'stress_eligible':len(stress),'stress_positive_margin':sum(x>0 for x in stress),'stress_mean_margin':sum(stress)/len(stress) if stress else None}
    for k in ('event_counts','markets','pairs'):summary[k]=dict(summary[k])
    summary['tests_planned']=4;summary['tests_run']=0;summary['inference']='unavailable: one game date and no settlement';summary['rules_compatible']='not independently verified';summary['execution']='not authenticated';summary['receipts']={n:hashlib.sha256((H/(n+'.json.gz')).read_bytes()).hexdigest() for n in ('pass1','pass2')}
    (H/'results.json').write_text(json.dumps({'summary':summary,'pairs':rows},indent=2,sort_keys=True)+'\n')
    print(json.dumps(summary,indent=2,sort_keys=True))
if __name__=='__main__':analyze()
