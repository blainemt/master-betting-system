#!/usr/bin/env python3
"""Forward winner-route marks; no fill or settlement is assumed."""
import collections,datetime as dt,gzip,hashlib,json
from decimal import Decimal,InvalidOperation
from pathlib import Path
H=Path(__file__).resolve().parent
D=Decimal

def get(n):
 with gzip.open(H/(n+'.json.gz'),'rt') as f:return json.load(f)
def number(x):
 try:
  a=D(str(x));return a if a.is_finite() else None
 except (ValueError,InvalidOperation):return None
def cost(p):return p+D('.07')*p*(1-p)
def norm(m):
 a,b,n,az,bz=map(number,[m.get('yes_ask_dollars'),m.get('yes_bid_dollars'),m.get('no_ask_dollars'),m.get('yes_ask_size_fp'),m.get('yes_bid_size_fp')])
 if m.get('status') not in ('open','active') or any(x is None for x in (a,b,n,az,bz)):return None
 if not (0<a<1 and 0<b<1 and 0<n<1 and b<=a and n==1-b and az>0 and bz>0):return None
 return {'ticker':m['ticker'],'yes':a,'no':n,'yes_size':az,'no_size':bz}
def emap(p):
 return {e['event_ticker']:e for r in p['reads'] for e in r.get('body',{}).get('events',[]) if '26DEC01' in e.get('event_ticker','')}
def participants(e):return frozenset(e.get('sub_title','').split(' (')[0].split(' vs '))
def sched(p):
 a={'NY':'NYK','GS':'GSW','UTAH':'UTA'}; out={}
 for ev in p['reads'][0]['body']['events']:
  cs=ev['competitions'][0]['competitors'];teams=frozenset(a.get(c['team']['abbreviation'],c['team']['abbreviation']) for c in cs)
  out[teams]=dt.datetime.fromisoformat(ev['date'].replace('Z','+00:00'))
 return out
def markets(e,teams):
 ms=e.get('markets',[])
 if len(ms)!=2:return None
 if {m.get('ticker','').rsplit('-',1)[-1] for m in ms}!=set(teams):return None
 vals=[norm(m) for m in ms]
 if any(v is None for v in vals) or len({v['ticker'] for v in vals})!=2:return None
 return sorted(vals,key=lambda x:x['ticker'])
def main():
 p,q=get('pass1'),get('pass2'); es,fs=emap(p),emap(q); schedule=sched(p); counts=collections.Counter();rows=[]
 end1=dt.datetime.fromisoformat(p['completed_utc']); end2=dt.datetime.fromisoformat(q['completed_utc'])
 for eid,e in sorted(es.items()):
  teams=participants(e);tip=schedule.get(teams)
  if len(teams)!=2 or tip is None or tip<=end2:counts['unmatched_or_post_tip']+=1;continue
  counts['schedule_matched_pregame']+=1
  x=markets(e,teams)
  if x is None:counts['first_ineligible']+=1;continue
  counts['first_eligible']+=1
  e2=fs.get(eid,{})
  y=markets(e2,teams) if participants(e2)==teams else None
  if y is None or [z['ticker'] for z in x]!=[z['ticker'] for z in y]:counts['second_ineligible_or_missing']+=1;continue
  counts['paired_both_passes']+=1
  for i in (0,1):
   other=1-i;init_yes=x[i]['yes']; init_no=x[other]['no']; second_yes=y[i]['yes'];second_no=y[other]['no']
   chosen='YES' if cost(init_yes)<=cost(init_no) else 'NO'
   selected=second_yes if chosen=='YES' else second_no; alternate=second_no if chosen=='YES' else second_yes
   stressed=None if selected+D('.01')>=1 else cost(alternate)-cost(selected+D('.01'))
   rows.append({'event':eid,'team':x[i]['ticker'],'route_yes':x[i]['ticker'],'route_no':x[other]['ticker'],'first_d':float(cost(init_no)-cost(init_yes)),'second_d':float(cost(second_no)-cost(second_yes)),'first_yes':float(init_yes),'first_no':float(init_no),'second_yes':float(second_yes),'second_no':float(second_no),'first_yes_size':float(x[i]['yes_size']),'first_no_size':float(x[other]['no_size']),'second_yes_size':float(y[i]['yes_size']),'second_no_size':float(y[other]['no_size']),'selected_first':chosen,'second_selected_saving':float(cost(alternate)-cost(selected)),'stress_saving':float(stressed) if stressed is not None else None})
 summary={'errors_first':p['errors'],'errors_second':q['errors'],'schedule_games':len(schedule),'first_events':len(es),'second_events':len(fs),'gap_seconds':(end2-end1).total_seconds(),'counts':dict(counts),'by_direction':{},'tests_planned':4,'tests_run':0,'inference':'unavailable: one date; no official settlement or authenticated execution','hashes':{n:hashlib.sha256((H/(n+'.json.gz')).read_bytes()).hexdigest() for n in ('pass1','pass2')}}
 for i,label in enumerate(('A','B')):
  v=rows[i::2];d=[z['second_d'] for z in v];s=[z['stress_saving'] for z in v if z['stress_saving'] is not None]
  summary['by_direction'][label]={'n':len(v),'first_mean_d':sum(z['first_d'] for z in v)/len(v) if v else None,'second_mean_d':sum(d)/len(d) if d else None,'positive':sum(z>0 for z in d),'zero':sum(z==0 for z in d),'negative':sum(z<0 for z in d),'second_mean_change':sum(z['second_d']-z['first_d'] for z in v)/len(v) if v else None,'stress_eligible':len(s),'stress_mean_saving':sum(s)/len(s) if s else None,'stress_positive':sum(z>0 for z in s)}
 out={'summary':summary,'rows':rows};(H/'results.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n');print(json.dumps(summary,indent=2,sort_keys=True))
if __name__=='__main__':main()
