#!/usr/bin/env python3
"""Derive frozen cohort from exact-byte receipts, before target outcomes."""
import base64,collections,datetime as dt,gzip,hashlib,json,math,urllib.parse
from pathlib import Path
from zoneinfo import ZoneInfo
P=Path(__file__).resolve().parent; PT=ZoneInfo('America/Los_Angeles'); TARGET=dt.date(2026,12,1)
ALIASES={'NY':'NYK','GS':'GSW','UTAH':'UTA','NO':'NOP','SA':'SAS','WSH':'WAS'}
def canon(s):return ALIASES.get(s,s)
def ts(s):return dt.datetime.fromisoformat(s.replace('Z','+00:00'))
def decode(r):
 raw=base64.b64decode(r['body_b64'],validate=True)
 if hashlib.sha256(raw).hexdigest()!=r['sha256']:raise ValueError('receipt hash mismatch')
 return json.loads(raw)
def match(e):
 c=e['competitions'][0];teams={v['homeAway']:v for v in c['competitors']}
 if set(teams)!={'home','away'}:raise ValueError('bad team sides')
 return c,teams,ts(e['date'])
def main():
 data=json.load(gzip.open(P/'receipt.json.gz','rt'))
 if data['protocol_sha256']!=hashlib.sha256((P/'PREREG.md').read_bytes()).hexdigest() or data['errors'] or not data['pagination_complete']:raise ValueError('incomplete custody')
 schedules={};events=[];books={}
 for r in data['receipts']:
  b=decode(r);u=r['url']
  if 'scoreboard?' in u:schedules[urllib.parse.parse_qs(urllib.parse.urlparse(u).query)['dates'][0]]=b['events']
  elif '/events?' in u:events.extend(b['events'])
  elif '/orderbook?' in u:books[u.split('/markets/')[1].split('/orderbook')[0]]=(r,b)
 if set(schedules)!={'20261128','20261129','20261130','20261201'}:raise ValueError('missing schedule dates')
 prior=collections.defaultdict(list)
 for day in ('20261128','20261129','20261130'):
  for e in schedules[day]:
   c,teams,start=match(e)
   if start.astimezone(PT).date() not in {TARGET-dt.timedelta(days=i) for i in (1,2,3)}:continue
   for side in ('home','away'):
    team=canon(teams[side]['team']['abbreviation']);opp='away' if side=='home' else 'home'
    status=e.get('status',{});st=status.get('type',{})
    prior[team].append({'id':str(e['id']),'start':start,'state':st.get('name'),'completed':st.get('completed') is True,'period':status.get('period'),'score':teams[side].get('score'),'opp_score':teams[opp].get('score')})
 evmap=collections.defaultdict(list)
 for e in events:
  if '26DEC01' in e.get('event_ticker',''):evmap[e['event_ticker']].append(e)
 rows=[];excluded=[];counts=collections.Counter();eligible=collections.Counter()
 for e in schedules['20261201']:
  c,teams,start=match(e);counts['scheduled']+=1
  home=canon(teams['home']['team']['abbreviation']);away=canon(teams['away']['team']['abbreviation']);key='KXNBAGAME-26DEC01'+away+home
  if start.astimezone(PT).date()!=TARGET or e.get('status',{}).get('type',{}).get('state')!='pre' or len(evmap[key])!=1:
   excluded.append([e['id'],'target schedule/event mismatch']);continue
  event=evmap[key][0]
  if event.get('series_ticker')!='KXNBAGAME' or event.get('product_metadata',{}).get('competition_scope')!='Game':excluded.append([e['id'],'scope']);continue
  counts['matched_games']+=1
  for side in ('home','away'):
   team=canon(teams[side]['team']['abbreviation']);games=sorted(prior[team],key=lambda x:x['start'],reverse=True)
   if not games:excluded.append([e['id'],team,'no previous game in 3 days']);continue
   if len(games)>1 and games[0]['start']==games[1]['start']:excluded.append([e['id'],team,'ambiguous prior timestamp']);continue
   prev=games[0]
   if not prev['completed'] or prev['state']!='STATUS_FINAL':excluded.append([e['id'],team,'latest previous game not final']);continue
   try:
    if not str(prev['score']).isdigit() or not str(prev['opp_score']).isdigit():raise ValueError('score')
    margin=int(prev['score'])-int(prev['opp_score'])
    if margin==0:raise ValueError('tied final')
   except ValueError:excluded.append([e['id'],team,'missing or invalid score']);continue
   factors=[];period=prev['period']
   if isinstance(period,int) and not isinstance(period,bool) and period>4:factors.append('A')
   elif not isinstance(period,int) or isinstance(period,bool) or period<4:excluded.append([e['id'],team,'unknown overtime status'])
   if margin>=15:factors.append('B')
   if margin<=-15:factors.append('C')
   if not factors:continue
   for factor in factors:eligible[factor]+=1
   markets=[m for m in event.get('markets',[]) if m.get('ticker')==key+'-'+team]
   if len(markets)!=1:excluded.append([e['id'],team,'market identity']);continue
   m=markets[0];sub=m.get('yes_sub_title','');team_info=teams[side]['team'];primary=m.get('rules_primary','');secondary=m.get('rules_secondary','')
   names={team_info.get(k,'').casefold() for k in ('location','name','displayName','shortDisplayName')}
   if sub.casefold() not in names or m.get('title')!=sub+' wins' or not primary.startswith('If '+sub+' wins ') or 'official final result' not in secondary or not secondary or m.get('market_type')!='binary' or m.get('status')!='active':excluded.append([e['id'],team,'winner identity or terms']);continue
   if m['ticker'] not in books:excluded.append([e['id'],team,'missing book']);continue
   rec,book=books[m['ticker']]
   if ts(rec['end_utc'])>start-dt.timedelta(minutes=60):excluded.append([e['id'],team,'late book']);continue
   ob=book.get('orderbook_fp',{});best={}
   for name in ('yes_dollars','no_dollars'):
    try:
     levels=[(float(v[0]),float(v[1])) for v in ob.get(name,[]) if math.isfinite(float(v[0])) and math.isfinite(float(v[1])) and 0<float(v[0])<1 and float(v[1])>0]
     price=max(x[0] for x in levels);best[name]=(price,sum(sz for p,sz in levels if p==price))
    except (ValueError,TypeError,IndexError):pass
   if len(best)==2 and best['yes_dollars'][0]+best['no_dollars'][0]>1+1e-9:excluded.append([e['id'],team,'crossed book']);continue
   for direction,opposite in (('YES','no_dollars'),('NO','yes_dollars')):
    if opposite not in best or best[opposite][1]<1:excluded.append([e['id'],team,direction,'missing depth']);continue
    ask=round(1-best[opposite][0],8);depth=best[opposite][1]
    if not 0<ask<1:excluded.append([e['id'],team,direction,'invalid ask']);continue
    for factor in factors:
     rows.append({'factor':factor,'direction':direction,'espn_game_id':str(e['id']),'target_date':str(TARGET),'start_utc':start.isoformat(),'team':team,'home':home,'away':away,'previous_game_id':prev['id'],'previous_start_utc':prev['start'].isoformat(),'previous_margin':margin,'previous_period':period,'ticker':m['ticker'],'subtitle':sub,'rules_primary':primary,'rules_secondary':secondary,'ask':ask,'depth':depth,'fee_proxy':.07*ask*(1-ask),'stress_ask':round(ask+.01,8) if ask+.01<1 else None,'book_start_utc':rec['start_utc'],'book_end_utc':rec['end_utc'],'book_sha256':rec['sha256']})
 out={'counts':dict(counts),'eligible_factor_teams':dict(eligible),'slots':{f+'-'+d:sum(x['factor']==f and x['direction']==d for x in rows) for f in 'ABC' for d in ('YES','NO')},'rows':rows,'exclusions':excluded,'receipt_sha256':hashlib.sha256((P/'receipt.json.gz').read_bytes()).hexdigest()}
 with (P/'cohort_v2.json').open('x') as f:json.dump(out,f,indent=2,sort_keys=True,allow_nan=False);f.write('\n')
 print(json.dumps({'counts':out['counts'],'eligible':dict(eligible),'slots':out['slots'],'games':len(set(x['espn_game_id'] for x in rows)),'excluded':excluded}))
if __name__=='__main__':main()
