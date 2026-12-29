import collections,datetime,hashlib,json,re
from pathlib import Path
from zoneinfo import ZoneInfo
D=Path('research/model_continuous/round_335');src=[json.loads(x) for x in (D.parent/'round_321/rows.jsonl').open()];res=json.loads((D/'results.json').read_text());support=[json.loads(x) for x in (D/'support.jsonl').open()]
for p,h in res['inputs_sha256'].items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h
aliases={'UTAH':'UTA','NO':'NOP','SA':'SAS','GS':'GSW','NY':'NYK','PHO':'PHX','WSH':'WAS'}
def alias(s):return aliases.get(s,s)
def sec(s):
 t=str(s).split(':');return float(t[0]) if len(t)==1 else int(t[0])*60+float(t[1])
def terminal(e):
 t=str(e.get('t','')).lower();d=str(e.get('x','')).lower()
 return 'free throw' in t or any(q in t for q in ('rebound','turnover','foul')) or (any(q in t for q in ('shot','jumper','layup','dunk','hook','tip shot')) and (' makes ' in d or ' misses ' in d))
cache={};counts=collections.Counter()
def get(gid):
 if gid in cache:return cache[gid]
 j=json.loads((Path('data/nba_factors/summary_slim')/(gid+'.json')).read_text());assert str(j['id'])==gid
 day=datetime.datetime.fromisoformat(j['date'].replace('Z','+00:00')).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat();teams={str(c['id']):alias(c['abbr']) for c in j['competitors']};assert len(teams)==2 and len(set(teams.values()))==2
 periods=collections.defaultdict(list)
 for e in j['plays']:
  t=sec(e['c']);assert isinstance(e['p'],int) and e['p']>=1 and 0<=t<=(720 if e['p']<=4 else 300);periods[e['p']].append(e)
 assert periods and all(all(sec(a['c'])>=sec(b['c']) for a,b in zip(es,es[1:])) for es in periods.values())
 seq=[]
 for plays in periods.values():
  parsed={}
  for i,e in enumerate(plays):
   if 'free throw' not in str(e.get('t','')).lower():continue
   d=str(e.get('x','')).lower();m=re.search(r'free throw\s+(\d+)\s+of\s+(\d+)',d);team=teams.get(str(e.get('tm')));ath=e.get('ath');made=1 if ' makes ' in d else 0 if ' misses ' in d else None
   if not m or not team or not isinstance(ath,list) or len(ath)!=1 or made is None or not 1<=int(m.group(1))<=int(m.group(2)):counts['unparseable_free_throws']+=1;continue
   parsed[i]=(int(m.group(1)),int(m.group(2)),str(ath[0]),team,made);counts['recognized_attempts']+=1
  for i,a in parsed.items():
   if a[4]:continue
   team=a[3];defense=next(v for v in teams.values() if v!=team);nxt=next((k for k in range(i+1,len(plays)) if terminal(plays[k])),None)
   if a[:2]==(1,2) and nxt is not None and sec(plays[i]['c'])==sec(plays[nxt]['c']) and nxt in parsed:
    b=parsed[nxt]
    if b[:2]==(2,2) and b[2:4]==a[2:4]:
     flag=any(sec(e['c'])==sec(plays[i]['c']) and str(e.get('t','')).lower()=='substitution' and teams.get(str(e.get('tm')))==defense for e in plays[i+1:nxt]);seq.append(('pair',defense,flag));counts['eligible_pairs']+=1
   if a[0]==a[1]:
    flag=nxt is not None and 'rebound' in str(plays[nxt].get('t','')).lower() and teams.get(str(plays[nxt].get('tm')))==team;seq.append(('miss_final',team,flag));counts['missed_finals']+=1
 cache[gid]=(day,set(teams.values()),seq);return cache[gid]
reconstructed=[];ex=collections.Counter()
for r in src:
 assert r['game_date']<'2026-11-29' and r['side'] in ('yes','no') and r['hit'] in (0,1) and 0<r['p']<1 and 0<r['ask']<1
 histories=[]
 for key,team in [('player_history',alias(r['team'])),('opponent_history',alias(r['opponent']))]:
  h=[];seen=set()
  for v in r[key]:
   gid=str(v['game_id']);assert v['date']<r['game_date'] and gid not in seen;seen.add(gid);day,ts,seq=get(gid);assert day==v['date'] and team in ts
   rel=[x for x in seq if x[0]==('miss_final' if key=='player_history' else 'pair') and x[1]==team];h.append((len(rel),sum(x[2] for x in rel)))
  histories.append(h)
 a,b=histories
 if len(a)<5 or len(b)<5:ex['insufficient_games']+=1;continue
 zd=sum(x[0] for x in a);zn=sum(x[1] for x in a);xd=sum(x[0] for x in b);xn=sum(x[1] for x in b);reconstructed.append(dict(ticker=r['ticker'],side=r['side'],game=r['game'],xd=xd,xn=xn,zd=zd,zn=zn))
 if xd<10 or zd<10:ex['insufficient_opportunities']+=1
 else:raise AssertionError('unexpected qualified side')
assert support==reconstructed and dict(ex)==res['exclusions'] and dict(counts)==res['history_problems'] and len(cache)==res['unique_historical_games'] and len(src)==res['source'] and res['scored']==0
assert res['support']=={'sides_defense_ge_10':sum(r['xd']>=10 for r in support),'sides_player_ge_10':sum(r['zd']>=10 for r in support)}
out={'source_sides':len(src),'qualified':0,'historical_games':len(cache),'hashes':len(res['inputs_sha256']),'reconstruction':'pass','limit':'Event feed completeness, team and rebound semantics, and prequote custody are not independently authenticated.'};(D/'verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out))
