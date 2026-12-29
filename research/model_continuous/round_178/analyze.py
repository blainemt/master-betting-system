#!/usr/bin/env python3
import collections, hashlib, json, math, re, unicodedata
from pathlib import Path
import pandas as pd
D=Path(__file__).resolve().parent
src=D.parent/'round_173/cohort.json'; box=D.parents[1]/'ideas/data_dig/clean/nba_espn_player_box_2026-10-21_2026-11-30.parquet'
pairs=json.loads(src.read_text())['pairs']
f=pd.read_parquet(box,columns=['date_utc','game_id','team_abbr','athlete_name','completed','did_not_play','pts','reb','ast'],filters=[('date_utc','>=','2026-11-23'),('date_utc','<','2026-11-28T12:00Z')])
f['date']=pd.to_datetime(f.date_utc,utc=True).dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d')
alias={'GS':'GSW','NO':'NOP','NY':'NYK','SA':'SAS','UTAH':'UTA','WSH':'WAS'}
f['team']=f.team_abbr.map(lambda x:alias.get(x,x))
def norm(x): return ''.join(c for c in unicodedata.normalize('NFKD',str(x)).upper() if c.isascii() and c.isalpha())
def player(name):
 parts=str(name).split(); parts=[p for p in parts if norm(p) not in ('JR','SR','II','III','IV','V')]
 return norm(parts[0])[:1]+''.join(norm(p) for p in parts[1:]) if len(parts)>1 else ''
f['player_key']=f.athlete_name.map(player)
teams=f.groupby(['date','game_id']).team.agg(lambda x:sorted(set(x))).to_dict()
index=collections.defaultdict(list)
for r in f.to_dict('records'):
 ts=teams[(r['date'],r['game_id'])]
 if len(ts)==2: index[(r['date'],''.join(ts),r['team'],r['player_key'])].append(r)
def yy(x):return x['y'] if x['side']=='yes' else 1-x['y']
def pp(x):return x['p'] if x['side']=='yes' else 1-x['p']
counts=collections.Counter(); rows=[]
for r in pairs:
 date,game,ticker=r['key']; matchup=game.split('|')[1]; seg=re.sub(r'\d+$','',ticker); team=seg[:3]; player_key=seg[3:]
 # Game tickers encode both three-letter teams.
 if len(matchup)!=6:counts['bad_game']+=1;continue
 key=(date,''.join(sorted((matchup[:3],matchup[3:]))),team,player_key)
 cand=index.get(key,[])
 if len(cand)!=1:counts['no_or_ambiguous_box']+=1;continue
 b=cand[0]
 if not b['completed'] or b['did_not_play']:counts['not_final_or_dnp']+=1;continue
 try:
  stats={s:int(b[s]) for s in ('pts','reb','ast')}
  assert all(v>=0 and str(v)==str(b[s]).strip() for s,v in stats.items())
 except (ValueError,TypeError,AssertionError):counts['invalid_stats']+=1;continue
 c=stats[{'KXNBAPTS':'pts','KXNBAREB':'reb','KXNBAAST':'ast'}[r['series']]]; pra=sum(stats.values())
 if [int(c>=r['k']),int(c>=r['m']),int(pra>=r['m'])] != [yy(r['low']),yy(r['high']),yy(r['pra'])]:counts['grade_mismatch']+=1;continue
 x={'key':r['key'],'series':r['series'],'k':r['k'],'m':r['m'],'component':c,'other':pra-c,'interval':int(r['k']<=c<r['m']),'y':r['y'],'gap':pp(r['low'])-pp(r['high']),'ind':pp(r['low'])*(1-pp(r['pra'])),'low':r['low'],'high':r['high'],'pra':r['pra'],'box_game_id':b['game_id'],'box_name':b['athlete_name']}
 assert 0<=x['gap']<=1 and x['y']<=x['interval']
 rows.append(x);counts['matched']+=1
train=[x for x in rows if x['key'][0]<='2026-11-25']; test=[x for x in rows if x['key'][0]=='2026-11-27']
others=[x['other'] for x in train if x['interval']]; assert others and test
fraction=sum(x['y'] for x in train)/len(others)
for x in test:
 x['cap']=min(x['ind'],x['gap']);x['pooled']=min(x['ind'],x['gap']*fraction)
 x['allowance']=min(x['ind'],x['gap']*sum(sum(o<=x['m']-1-v for o in others)/len(others) for v in range(x['k'],x['m']))/(x['m']-x['k']))
def score(xs,field):
 n=len(xs); p=[x[field] for x in xs]; y=[x['y'] for x in xs]
 return {'n':n,'hits':sum(y),'mean':sum(p)/n,'brier':sum((a-b)**2 for a,b in zip(p,y))/n,'ll':sum(-b*math.log(max(.001,min(.999,a)))-(1-b)*math.log1p(-max(.001,min(.999,a))) for a,b in zip(p,y))/n}
def legs(xs):
 out={}
 for r in xs:
  for k in ('low','high','pra'):
   x=r[k]; key=(x['date'],x['ticker'],x['side'])
   if key in out:assert out[key]==x
   out[key]=x
 return list(out.values())
def counts_for(xs):return {'pairs':len(xs),'legs':len(legs(xs)),'games':len({(r['key'][0],r['key'][1]) for r in xs}),'player_games':len({tuple(r['key']) for r in xs}),'dates':sorted({r['key'][0] for r in xs}),'interval_hits':sum(x['interval'] for x in xs),'joint_hits':sum(x['y'] for x in xs)}
result={'sources':{'cohort_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'box_sha256':hashlib.sha256(box.read_bytes()).hexdigest()},'matching_counts':dict(counts),'train':counts_for(train),'test':counts_for(test),'conditional_fraction':fraction,'joint_scores':{k:score(test,k) for k in ('ind','cap','pooled','allowance')},'side_scores':{k:score(legs(test),k) for k in ('p','ask')},'series':dict(collections.Counter(x['series'] for x in test))}
(D/'cohort.json').write_text(json.dumps({'train':train,'test':test},separators=(',',':'))+'\n'); (D/'results.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
