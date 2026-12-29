#!/usr/bin/env python3
"""One prospective, public-GET-only, pregame snapshot; never fetch outcomes."""
import collections, datetime as dt, gzip, hashlib, json, math, re, sys, urllib.parse
from pathlib import Path
sys.dont_write_bytecode=True
import selector as s
H=Path(__file__).resolve().parent
DATE=dt.date(2026,12,1)
SERIES=('KXNCAAMBGAME','KXNCAAMBSPREAD')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def put(p,o):
 with p.open('x') as f:json.dump(o,f,sort_keys=True,indent=2,allow_nan=False);f.write('\n')
def num(m,k):
 v=float(m[k]);
 if not math.isfinite(v):raise ValueError('nonfinite')
 return v
def quote(m):
 b=num(m,'yes_bid_dollars');a=num(m,'yes_ask_dollars');n=num(m,'no_ask_dollars')
 ys=num(m,'yes_ask_size_fp');bs=num(m,'yes_bid_size_fp')
 if not(0<b<=a<1 and 0<n<1 and ys>0 and bs>0 and abs(n-(1-b))<1e-7):raise ValueError('quote_or_size')
 return {'bid':b,'ask':a,'no_ask':n,'yes_ask_size':ys,'no_ask_inferred_size_from_yes_bid':bs,'update_field':m.get('last_updated_time',m.get('updated_time'))}
def fee(p):return .07*p*(1-p)
def cost(a,b):
 def rounded(p):return math.ceil(round(100*fee(p),10))/100
 out={'asks':[a,b],'unrounded_cost':a+b+fee(a)+fee(b),'rounded_proxy_cost':a+b+rounded(a)+rounded(b)}
 out['conditional_1_minus_cost']=1-out['unrounded_cost']
 out['stress_1_minus_cost']=1-(a+.01+b+.01+fee(a+.01)+fee(b+.01)) if a+.01<=1 and b+.01<=1 else None
 return out
def select(schedule,winners,spreads,cutoff):
 sch=s.schedule(schedule,DATE);wm=s.event_map(winners,SERIES[0],DATE);sm=s.event_map(spreads,SERIES[1],DATE)
 c=collections.Counter(schedule_games=len(sch),winner_events=len(wm),spread_events=len(sm),shared_events=len(wm.keys()&sm.keys()));out=[];used=set()
 for suffix in sorted(wm.keys()&sm.keys()):
  try:
   we=wm[suffix];se=sm[suffix]; wr=s.rows(we)
   if len(wr)!=2:raise ValueError('two_winner_books')
   matches=[g for g in sch if s.same_teams(list(wr),g['teams'])]
   if len(matches)!=1:raise ValueError('unique_schedule')
   g=matches[0]
   if g['id'] in used:raise ValueError('duplicate_game')
   if (g['start']-cutoff).total_seconds()<95*60:raise ValueError('near_tip')
   raw={m.get('ticker'):m for m in we.get('markets',[])};candidates=[];seen=set();duplicate=False
   for m in se.get('markets',[]):
    try:
     if m.get('status') not in ('active','open') or m.get('event_ticker')!=se['event_ticker'] or not str(m.get('ticker','')).startswith(se['event_ticker']+'-'):raise ValueError('spread_identity')
     if m.get('strike_type')!='greater' or m.get('cap_strike') is not None:raise ValueError('strike_type')
     match=re.fullmatch(r'(.+?) wins by over (\d+(?:\.\d+)?) points',str(m.get('yes_sub_title','')),re.I)
     if not match:raise ValueError('subtitle')
     name=s.norm(match.group(1));k=num(m,'floor_strike')
     if name not in wr or not (.5<=k<=9.5) or abs(k-float(match.group(2)))>1e-8 or abs(k-math.floor(k)-.5)>1e-8:raise ValueError('team_or_floor')
     if (name,k) in seen:duplicate=True;raise ValueError('duplicate_strike')
     seen.add((name,k));w=raw[wr[name]['ticker']]
     if not all(isinstance(x.get(y),str) and x[y].strip() for x in (m,w) for y in ('rules_primary','rules_secondary')):raise ValueError('rules_missing')
     qw=quote(w);qs=quote(m)
     f=cost(qw['ask'],qs['no_ask']);rev=cost(qw['no_ask'],qs['ask'])
     candidates.append({'team':name,'strike':k,'winner_ticker':w['ticker'],'spread_ticker':m['ticker'],'spread_subtitle':m['yes_sub_title'],'winner_quote':qw,'spread_quote':qs,'winner_rules_primary':w['rules_primary'],'winner_rules_secondary':w['rules_secondary'],'spread_rules_primary':m['rules_primary'],'spread_rules_secondary':m['rules_secondary'],'floor_pair':f,'reverse_pair':rev})
    except (KeyError,TypeError,ValueError) as e:c['market_excluded_'+str(e)]+=1
   if not candidates:raise ValueError('no_eligible_pair')
   # Duplicate strikes indicate an ambiguous event, rather than a reason to pick a different rung.
   if duplicate:raise ValueError('duplicate_strike_event')
   chosen=min(candidates,key=lambda x:(round(x['winner_quote']['ask']+x['spread_quote']['no_ask'],8),x['winner_ticker'],x['spread_ticker']))
   chosen.update(event_suffix=suffix,schedule_id=g['id'],start=g['start'].isoformat(),cutoff=cutoff.isoformat(),eligible_pairs=len(candidates));out.append(chosen);used.add(g['id'])
  except (ValueError,KeyError,TypeError) as e:c['game_excluded_'+str(e)]+=1
 c['selected_games']=len(out);c['eligible_pairs_before_selection']=sum(x['eligible_pairs'] for x in out)
 c['positive_unrounded_floor']=sum(x['floor_pair']['conditional_1_minus_cost']>1e-10 for x in out)
 c['positive_rounded_floor']=sum(x['floor_pair']['rounded_proxy_cost']<1-1e-10 for x in out)
 c['positive_1c_stress']=sum(x['floor_pair']['stress_1_minus_cost'] is not None and x['floor_pair']['stress_1_minus_cost']>1e-10 for x in out)
 return out,dict(c)
def main():
 put(H/'claim.json',{'at_utc':s.now(),'hashes':{x:sha(H/x) for x in ('PREREG.md','capture.py','selector.py')}})
 reads=[];counts={};out=[];errors=[]
 try:
  url='https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/scoreboard?'+urllib.parse.urlencode({'dates':DATE.strftime('%Y%m%d'),'limit':1000,'groups':50})
  r=s.get(url);reads.append(r);schedule=s.body(r)['events'];inv={}
  for series in SERIES:
   rows=[];cursor='';seen=set();complete=False
   for _ in range(10):
    q={'series_ticker':series,'status':'open','with_nested_markets':'true','limit':200}
    if cursor:q['cursor']=cursor
    r=s.get(s.BASE+'events?'+urllib.parse.urlencode(q));reads.append(r);v=s.body(r)
    if not isinstance(v.get('events'),list):raise ValueError('missing_events')
    rows.extend(v['events']);cursor=v.get('cursor') or ''
    if not cursor:complete=True;break
    if cursor in seen:raise ValueError('cursor_loop')
    seen.add(cursor)
   if not complete:raise ValueError('incomplete_pagination')
   inv[series]=rows
  cutoff=dt.datetime.fromisoformat(reads[-1]['end']);out,counts=select(schedule,inv[SERIES[0]],inv[SERIES[1]],cutoff)
 except Exception as e:errors.append((type(e).__name__+': '+str(e))[:240]);out=[];counts={}
 receipt={'reads':reads,'hashes':{x:sha(H/x) for x in ('PREREG.md','capture.py','selector.py')}}
 with (H/'receipt.json.gz').open('xb') as f:
  with gzip.GzipFile(fileobj=f,mode='wb',mtime=0) as z:z.write(json.dumps(receipt,sort_keys=True,separators=(',',':')).encode())
 put(H/'cohort.json',{'date':str(DATE),'counts':counts,'selected':out,'errors':errors,'receipt_sha256':sha(H/'receipt.json.gz')})
 print(json.dumps({'counts':counts,'errors':errors,'receipt_bytes':(H/'receipt.json.gz').stat().st_size},sort_keys=True))
if __name__=='__main__':main()
