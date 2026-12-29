#!/usr/bin/env python3
import base64,collections,datetime as dt,gzip,hashlib,json,math,re,urllib.parse
from pathlib import Path
from zoneinfo import ZoneInfo
P=Path(__file__).resolve().parent; PT=ZoneInfo('America/Los_Angeles'); TARGET=dt.date(2026,12,1)
ALIASES={'NY':'NYK','GS':'GSW','UTAH':'UTA','NO':'NOP','SA':'SAS','WSH':'WAS'}
def canon(x):return ALIASES.get(x,x)
def ts(x):return dt.datetime.fromisoformat(x.replace('Z','+00:00'))
def dec(r):
 raw=base64.b64decode(r['body_b64'],validate=True)
 if hashlib.sha256(raw).hexdigest()!=r['sha256']:raise ValueError('receipt hash mismatch')
 return json.loads(raw)
def teams(e):
 c=e['competitions'][0];t={v['homeAway']:v for v in c['competitors']}
 if set(t)!={'home','away'}:raise ValueError('bad team identity')
 return t

def minutes(raw):
 s=str(raw)
 if re.fullmatch(r'\d+',s):return float(s)
 if re.fullmatch(r'\d+:\d\d',s):
  a,b=map(int,s.split(':'))
  if b<60:return a+b/60
 raise ValueError('bad minutes')
def starters(b,team_id):
 blocks=[x for x in b.get('boxscore',{}).get('players',[]) if str(x.get('team',{}).get('id'))==str(team_id)]
 if len(blocks)!=1:raise ValueError('ambiguous team box')
 stat=blocks[0].get('statistics',[])
 if len(stat)!=1:raise ValueError('ambiguous stats')
 idx=stat[0].get('names',[]).index('MIN'); aa=[x for x in stat[0].get('athletes',[]) if x.get('starter') is True]
 if len(aa)!=5:raise ValueError('not five starters')
 res=[]
 for a in aa:
  x=minutes(a['stats'][idx]);ath=a['athlete']
  if x<0 or x>70 or not ath.get('id'):raise ValueError('invalid minutes')
  res.append({'athlete_id':str(ath['id']),'name':ath.get('displayName'),'minutes':x,'source_minutes':a['stats'][idx]})
 if len({x['athlete_id'] for x in res})!=5:raise ValueError('duplicate athlete')
 return res

def main():
 data=json.load(gzip.open(P/'receipt.json.gz','rt'))
 if data['protocol_sha256']!=hashlib.sha256((P/'PREREG.md').read_bytes()).hexdigest() or data['errors'] or not data['pagination_complete']:raise ValueError('incomplete receipt')
 schedules={};summaries={};events=[];books={}
 for r in data['receipts']:
  b=dec(r);u=r['url'];q=urllib.parse.parse_qs(urllib.parse.urlparse(u).query)
  if 'scoreboard?' in u:schedules[q['dates'][0]]=b['events']
  elif '/summary?' in u:summaries[q['event'][0]]=b
  elif '/events?' in u:events.extend(b['events'])
  elif '/orderbook?' in u:books[u.split('/markets/')[1].split('/orderbook')[0]]=(r,b)
 if set(schedules)!={'20261128','20261129','20261130','20261201'}:raise ValueError('incomplete schedule')
 prior=collections.defaultdict(list)
 for day in ('20261128','20261129','20261130'):
  for e in schedules[day]:
   start=ts(e['date']); t=teams(e)
   if start.astimezone(PT).date() not in {TARGET-dt.timedelta(days=i) for i in (1,2,3)}:continue
   for side in ('home','away'):
    ident=str(t[side]['team']['id']);status=e.get('status',{}).get('type',{})
    prior[ident].append({'id':str(e['id']),'start':start,'completed':status.get('completed') is True and status.get('name')=='STATUS_FINAL'})
 evmap=collections.defaultdict(list)
 for e in events:
  if '26DEC01' in e.get('event_ticker',''):evmap[e['event_ticker']].append(e)
 rows=[];excluded=[];counts=collections.Counter();features=[]
 for e in schedules['20261201']:
  counts['scheduled']+=1;t=teams(e);start=ts(e['date']);away=canon(t['away']['team']['abbreviation']);home=canon(t['home']['team']['abbreviation']);key='KXNBATOTAL-26DEC01'+away+home
  if start.astimezone(PT).date()!=TARGET or e.get('status',{}).get('type',{}).get('state')!='pre' or len(evmap[key])!=1:
   excluded.append([str(e['id']),'target schedule/event mismatch']);continue
  ev=evmap[key][0]
  if ev.get('series_ticker')!='KXNBATOTAL' or ev.get('product_metadata',{}).get('competition_scope')!='Point Total':excluded.append([str(e['id']),'bad event scope']);continue
  counts['matched']+=1; workload={};error=None
  for side in ('away','home'):
   team=t[side]['team'];tid=str(team['id']);games=sorted(prior[tid],key=lambda x:x['start'],reverse=True)
   if not games or (len(games)>1 and games[0]['start']==games[1]['start']) or not games[0]['completed']:error=f'{side} no unambiguous final previous game';break
   prev=games[0]
   try:players=starters(summaries[prev['id']],tid)
   except (KeyError,ValueError,IndexError,TypeError) as ex:error=f'{side} invalid starters: {ex}';break
   workload[side]={'team':canon(team['abbreviation']),'team_id':tid,'previous_game_id':prev['id'],'previous_start_utc':prev['start'].isoformat(),'starters':players,'starter_minutes':sum(x['minutes'] for x in players)}
  if error:excluded.append([str(e['id']),error]);continue
  a=workload['away']['starter_minutes'];h=workload['home']['starter_minutes'];flags={'A':max(a,h)>=170,'B':min(a,h)<=145,'C':min(a,h)>=165}
  features.append({'game_id':str(e['id']),'away':away,'home':home,'workload':workload,'flags':flags})
  if not any(flags.values()):continue
  candidates=[]
  for m in ev.get('markets',[]):
   ticker=m.get('ticker','');primary=m.get('rules_primary','');secondary=m.get('rules_secondary','');z=m.get('floor_strike')
   if m.get('status')!='active' or m.get('market_type')!='binary' or m.get('strike_type')!='greater' or not isinstance(z,(float,int)) or z%1!=.5:continue
   if m.get('title')!=f'Full Game: Over {z} points scored' or not primary.startswith(f'If over {z} total points are scored in the ') or 'official final result' not in secondary:continue
   if ticker not in books:continue
   rec,body=books[ticker]
   if ts(rec['end_utc'])>start-dt.timedelta(minutes=60):continue
   book=body.get('orderbook_fp',{}); best={}
   for n in ('yes_dollars','no_dollars'):
    try:
     levels=[(float(v[0]),float(v[1])) for v in book.get(n,[]) if math.isfinite(float(v[0])) and math.isfinite(float(v[1])) and 0<float(v[0])<1 and float(v[1])>0]
     price=max(p for p,_ in levels); best[n]=(price,sum(size for p,size in levels if p==price))
    except (ValueError,TypeError,IndexError):pass
   if len(best)!=2 or min(v[1] for v in best.values())<1 or sum(v[0] for v in best.values())>1+1e-9:continue
   ya=round(1-best['no_dollars'][0],8);na=round(1-best['yes_dollars'][0],8)
   if not 0<ya<1 or not 0<na<1:continue
   candidates.append({'ticker':ticker,'threshold':z,'yes_ask':ya,'no_ask':na,'yes_depth':best['no_dollars'][1],'no_depth':best['yes_dollars'][1],'book_start_utc':rec['start_utc'],'book_end_utc':rec['end_utc'],'book_sha256':rec['sha256'],'rules_primary':primary,'rules_secondary':secondary})
  if not candidates:excluded.append([str(e['id']),'no eligible priced total rung']);continue
  best=min(candidates,key=lambda x:(round(abs(x['yes_ask']-.5),8),x['ticker'])); mid=(best['yes_ask']+1-best['no_ask'])/2
  rows.append({'game_id':str(e['id']),'away':away,'home':home,'start_utc':start.isoformat(),'workload':workload,'flags':flags,'eligible_rungs':len(candidates),'market':best,'midpoint':mid,'forecast_minus':max(.01,min(.99,mid-.03)),'forecast_plus':max(.01,min(.99,mid+.03))})
 out={'scheduled':counts['scheduled'],'matched':counts['matched'],'feature_games':len(features),'features':features,'rows':rows,'excluded':excluded,'slots':{f+'-'+d:sum(r['flags'][f] for r in rows) for f in 'ABC' for d in ('YES','NO')},'receipt_sha256':hashlib.sha256((P/'receipt.json.gz').read_bytes()).hexdigest(),'terms_sha256':hashlib.sha256((P/'BASKETBALLTOTALS.pdf').read_bytes()).hexdigest()}
 with (P/'cohort.json').open('x') as f:json.dump(out,f,indent=2,sort_keys=True,allow_nan=False);f.write('\n')
 print(json.dumps({'scheduled':out['scheduled'],'matched':out['matched'],'feature_games':len(features),'priced_games':len(rows),'slots':out['slots'],'excluded':excluded}))
if __name__=='__main__':main()
