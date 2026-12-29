import collections, datetime as dt, glob, hashlib, json, math, re, unicodedata
from pathlib import Path
import numpy as np
import pandas as pd
R=Path('research/model_continuous/round_208')
L=Path('research/strategy_lab/real_legs_graded.json')
P=Path('data/nba_factors/player_features.pkl')
S=Path('data/nba_factors/summary_slim')
A=Path('data/nba_factors/athletes')
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
def norm(s):
 return re.sub('[^A-Z]','',unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().upper())
def team(s):return {'UTAH':'UTA','NO':'NOP','SA':'SAS','GS':'GSW','NY':'NYK','PHO':'PHX','WSH':'WAS'}.get(s,s)
def clock(s):
 try:
  if ':' not in str(s):
   v=float(s);return v if 0<=v<60 else None
  a,b=str(s).split(':');v=int(a)*60+float(b)
  return v if 0<=float(b)<60 else None
 except (TypeError,ValueError):return None
panel=pd.read_pickle(P)[['gid','pid','team','date','min']].copy()
panel['gid']=panel.gid.astype(str);panel['pid']=panel.pid.astype(str);panel['team']=panel.team.map(team)
panel['date']=pd.to_datetime(panel.date,errors='coerce').dt.strftime('%Y-%m-%d')
panel['min']=pd.to_numeric(panel['min'],errors='coerce')
panel=panel.dropna(subset=['date','min']);panel=panel[(panel['min']>0)&(panel.date<'2026-11-29')]
bygame={gid:g for gid,g in panel.groupby('gid')}; histories=[];stats=collections.Counter();used=[]
for path in sorted(S.glob('*.json')):
 gid=path.stem
 if gid not in bygame:continue
 b=bygame[gid]
 if b.date.nunique()!=1 or b.duplicated(['pid','team']).any():stats['bad_panel_game']+=1;continue
 j=json.loads(path.read_text()); cp=j.get('competitors',[])
 if len(cp)!=2 or len({str(c.get('id')) for c in cp})!=2:stats['bad_competitors']+=1;continue
 tids={str(c['id']):team(c['abbr']) for c in cp}; teams=set(tids.values())
 if len(teams)!=2 or not set(b.team).issubset(teams):stats['bad_teams']+=1;continue
 plays=j.get('plays',[]);lastp=0;lastsec=None;valid=bool(plays) and any(p.get('t')=='End Game' for p in plays)
 for p in plays:
  per=p.get('p');sec=clock(p.get('c'))
  if not isinstance(per,int) or sec is None or sec>(720 if per<=4 else 300) or per<lastp or (per==lastp and lastsec is not None and sec>lastsec):valid=False;break
  lastp=per;lastsec=sec
 if not valid:stats['bad_order_or_final']+=1;continue
 roster={(str(r.pid),r.team) for r in b.itertuples()};quick=collections.Counter();tquick=collections.Counter()
 for prev,cur in zip(plays,plays[1:]):
  typ=cur.get('t') or '';txt=(cur.get('x') or '').lower();pid=(cur.get('ath') or [None])[0]; t=tids.get(str(cur.get('tm')))
  if prev.get('t')!='Defensive Rebound' or t is None or tids.get(str(prev.get('tm')))!=t:continue
  if prev.get('p')!=cur.get('p') or not 0<=clock(prev.get('c'))-clock(cur.get('c'))<=8:continue
  if not any(x in typ.lower() for x in ('shot','jumper','layup','dunk','hook')) or 'free throw' in txt or not (' makes ' in txt or ' misses ' in txt):continue
  if (str(pid),t) not in roster:stats['quick_missing_roster']+=1;continue
  quick[str(pid)]+=1;tquick[t]+=1
 histories.append({'gid':gid,'date':b.date.iloc[0], 'teams':sorted(teams),'players':[(str(r.pid),r.team,float(r.min)) for r in b.itertuples()], 'player_quick':dict(quick),'team_quick':dict(tquick)})
 used.append(path);stats['history_games']+=1
ph=collections.defaultdict(list);th=collections.defaultdict(list)
for h in histories:
 for t in h['teams']:th[t].append((h['date'],h['gid'],h['team_quick'].get(t,0)))
 for pid,t,m in h['players']:ph[(pid,t)].append((h['date'],h['gid'],m,h['player_quick'].get(pid,0)))
names=collections.defaultdict(set);used_ath=[]
for pid,t in ph:
 path=A/(pid+'.json')
 if not path.exists():continue
 j=json.loads(path.read_text());parts=j.get('displayName','').split()
 if len(parts)<2:continue
 while len(parts)>2 and norm(parts[-1]) in ('JR','SR','II','III','IV','V'):parts.pop()
 k=norm(parts[0][:1]+''.join(parts[1:]));names[(t,k)].add(pid);used_ath.append(path)
validteams=set(th);groups=collections.defaultdict(list)
for r in json.loads(L.read_text()):
 if not r.get('ticker','').startswith('KXNBAPTS-') or str(r.get('date',''))>='2026-11-29':continue
 stats['source_rows']+=1
 if r.get('hit') not in (0,1) or r.get('side') not in ('yes','no') or not all(isinstance(v,(int,float)) and math.isfinite(v) and 0<=v<=1 for v in (r.get('p'),r.get('ask'))):stats['invalid_required']+=1;continue
 groups[(r['ticker'],r['side'])].append(r)
rows=[]
for key,items in sorted(groups.items()):
 if len({(r['p'],r['ask'],r['hit']) for r in items})!=1:stats['conflict_groups']+=1;continue
 stats['duplicates_removed']+=len(items)-1;r=items[0]
 try:
  _,event,subject,threshold=r['ticker'].split('-');date=dt.datetime.strptime(event[:7],'%y%b%d').date().isoformat();match=event[7:]
 except (ValueError,IndexError):stats['bad_ticker']+=1;continue
 if date>='2026-11-29':stats['bad_event_date']+=1;continue
 aliases={x:x for x in validteams};aliases.update({'GS':'GSW','NO':'NOP','NY':'NYK','PHO':'PHX','SA':'SAS','UTAH':'UTA','WSH':'WAS'})
 possibilities=set()
 for a,ta in aliases.items():
  for b,tb in aliases.items():
   if a+b==match and ta!=tb and ta in validteams and tb in validteams:
    for prefix,t,opp in [(a,ta,tb),(b,tb,ta)]:
     if subject.startswith(prefix):
      z=re.fullmatch('([A-Z]+)([0-9]+)',subject[len(prefix):])
      if z:possibilities.add((t,opp,z.group(1)))
 if len(possibilities)!=1:stats['ambiguous_teams']+=1;continue
 t,opp,name=next(iter(possibilities));ids=names.get((t,name),set())
 if len(ids)!=1:stats['ambiguous_player']+=1;continue
 pid=next(iter(ids));hp=sorted((x for x in ph[(pid,t)] if x[0]<date),reverse=True)[:20];ho=sorted((x for x in th[opp] if x[0]<date),reverse=True)[:20]
 if len(hp)<5 or len(ho)<5:stats['insufficient_history']+=1;continue
 player=sum(x[3] for x in hp)/sum(x[2] for x in hp);opponent=sum(x[2] for x in ho)/len(ho);x=player*opponent;s=1 if r['side']=='yes' else -1
 row={k:r[k] for k in ('ticker','side','p','ask','hit')};row.update(game=event,game_date=date,team=t,opponent=opp,player_id=pid,player_history=hp,opponent_history=ho,player_rate=player,opponent_rate=opponent,x=x,plus=float(np.clip(r['p']+s*.05*x,.001,.999)),minus=float(np.clip(r['p']-s*.05*x,.001,.999)));rows.append(row)
stats['valid_groups']=len(groups);stats['included']=len(rows)
def scores(z):
 if not z:return {}
 y=np.array([r['hit'] for r in z]);out={}
 for k in ('p','ask','plus','minus'):
  a=np.array([r[k] for r in z]);q=np.clip(a,.001,.999);out[k]={'mean':float(a.mean()),'brier':float(np.mean((a-y)**2)),'logloss':float(np.mean(-y*np.log(q)-(1-y)*np.log1p(-q)))}
 return out
ids=sorted({r['game'] for r in rows});ss=scores(rows)
out={'counts':dict(stats),'games':len(ids),'dates':len({r['game_date'] for r in rows}),'hits':sum(r['hit'] for r in rows),'feature_ranges':{k:[min((r[k] for r in rows),default=None),max((r[k] for r in rows),default=None)] for k in ('player_rate','opponent_rate','x')},'scores':ss,'hashes':{str(p):sha(p) for p in [R/'PREREG.md',L,P,*used,*set(used_ath)]}}
if len(ids)>=10:
 rng=np.random.default_rng(208);by={g:[r for r in rows if r['game']==g] for g in ids};boot=collections.defaultdict(list)
 for _ in range(5000):
  s=scores([r for g in rng.choice(ids,size=len(ids),replace=True) for r in by[g]])
  for c in ('plus','minus'):
   for ref in ('p','ask'):
    for m in ('brier','logloss'):boot[f'{c}-{ref}-{m}'].append(s[c][m]-s[ref][m])
 out['differences']={f'{c}-{ref}-{m}':{'mean':ss[c][m]-ss[ref][m],'ci95':list(map(float,np.percentile(boot[f'{c}-{ref}-{m}'],[2.5,97.5])))} for c in ('plus','minus') for ref in ('p','ask') for m in ('brier','logloss')}
(R/'rows.jsonl').write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in rows));(R/'results.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n');print(json.dumps({k:v for k,v in out.items() if k!='hashes'},indent=2))
