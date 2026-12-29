import collections, datetime, hashlib, json, math, re, unicodedata
from pathlib import Path
import numpy as np
import pandas as pd
D=Path('research/model_continuous/round_207')
P=Path('research/codex_buckwild_2026-11-17/lanes/fc_signals_allsports/round_136')
legs=Path('research/strategy_lab/real_legs_graded.json')
gamesfile=Path('research/ideas/data_dig/clean/nhl_games_2026-10-07_2026-11-30.parquet')
paths=sorted(P.glob('nhl_*_play-by-play.json'))
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for chunk in iter(lambda:f.read(1048576),b''):h.update(chunk)
 return h.hexdigest()
def norm(t):return {'TB':'TBL','LA':'LAK','NJ':'NJD','SJ':'SJS','UTAH':'UTA'}.get(t,t)
def name(s):return re.sub('[^A-Z]','',unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().upper())
def clock(p):
 try:
  m,s=map(int,p['timeInPeriod'].split(':'));return 60*m+s if 0<=s<60 else None
 except (KeyError,ValueError,TypeError):return None
history=[]; roster=collections.defaultdict(set); stats=collections.Counter()
for path in paths:
 j=json.loads(path.read_text());date=j.get('gameDate','');
 if date>='2026-11-29' or j.get('gameState') not in ('OFF','FINAL'):stats['archive_rejected']+=1;continue
 teams={int(j[k]['id']):norm(j[k]['abbrev']) for k in ('homeTeam','awayTeam')}
 for r in j.get('rosterSpots',[]):
  try:
   team=teams[r['teamId']]; ident=name(r['firstName']['default'][:1]+r['lastName']['default']);number=int(r['sweaterNumber']);pid=int(r['playerId'])
   roster[(team,ident,number)].add(pid)
  except (KeyError,ValueError,TypeError):stats['invalid_roster']+=1
 attempts=collections.Counter(); quickplayer=collections.Counter(); firstagainst=collections.Counter(); quickagainst=collections.Counter()
 plays=sorted(j.get('plays',[]),key=lambda x:x['sortOrder']);stats['archive_plays']+=len(plays)
 for i,p in enumerate(plays):
  typ=p.get('typeDescKey');d=p.get('details') or {};owner=d.get('eventOwnerTeamId');pid=d.get('shootingPlayerId') if typ!='goal' else d.get('scoringPlayerId');
  valid=owner in teams and isinstance(pid,int) and clock(p) is not None and p.get('periodDescriptor',{}).get('number') is not None
  if typ in ('shot-on-goal','missed-shot','goal'):
   if not valid:stats['invalid_attempts']+=1;continue
   attempts[pid]+=1
   if typ=='shot-on-goal':firstagainst[next(v for k,v in teams.items() if k!=owner)]+=1
   if i:
    q=plays[i-1];qd=q.get('details') or {}; t=clock(p);qt=clock(q)
    if q.get('typeDescKey')=='shot-on-goal' and qd.get('eventOwnerTeamId')==owner and isinstance(qd.get('shootingPlayerId'),int) and qt is not None and q.get('periodDescriptor',{}).get('number')==p.get('periodDescriptor',{}).get('number') and 0<=t-qt<=5:
     quickplayer[pid]+=1;quickagainst[next(v for k,v in teams.items() if k!=owner)]+=1
 history.append({'game_id':j['id'],'date':date,'attempts':dict(attempts),'quickplayer':dict(quickplayer),'firstagainst':dict(firstagainst),'quickagainst':dict(quickagainst)})
 stats['archive_games']+=1
stats['roster_keys']=len(roster)
games=pd.read_parquet(gamesfile,columns=['game_id','game_date_local','state','home_abbr','away_abbr']); games=games[(games.game_date_local<'2026-11-29')&games.state.isin(['OFF','FINAL'])].copy();games['home']=games.home_abbr.map(norm);games['away']=games.away_abbr.map(norm)
groups=collections.defaultdict(list)
for r in json.loads(legs.read_text()):
 if not r.get('ticker','').startswith('KXNHLPTS-') or str(r.get('date',''))>='2026-11-29':continue
 stats['source_rows']+=1
 if r.get('hit') not in (0,1) or r.get('side') not in ('yes','no') or not all(isinstance(v,(float,int)) and math.isfinite(v) and 0<=v<=1 for v in (r.get('p'),r.get('ask'))):stats['invalid_fields']+=1;continue
 groups[(r['date'],r['ticker'],r['side'])].append(r)
rows=[]
for key,rs in sorted(groups.items()):
 if len({(r['p'],r['ask'],r['hit']) for r in rs})!=1:stats['conflict_groups']+=1;continue
 stats['duplicates_removed']+=len(rs)-1;r=rs[0]
 try:
  _,event,player,rung=r['ticker'].split('-'); date=datetime.datetime.strptime(event[:7],'%y%b%d').date().isoformat(); matchup=event[7:]
 except (ValueError,IndexError):stats['invalid_ticker']+=1;continue
 gs=games[games.game_date_local==date]; candidates=[]
 for g in gs.itertuples():
  if not any(norm(matchup[:i])==g.away and norm(matchup[i:])==g.home for i in range(1,len(matchup))):continue
  for raw in (g.away_abbr,g.home_abbr):
   variants={raw, {'TBL':'TB','LAK':'LA','NJD':'NJ','SJS':'SJ','UTA':'UTAH'}.get(raw,raw)}
   for v in variants:
    if player.startswith(v):
     match=re.fullmatch(r'([A-Z]+)(\d+)',player[len(v):]);
     if match:candidates.append((int(g.game_id),g.home,g.away,norm(raw),match.group(1),int(match.group(2))))
 candidates=list(set(candidates))
 if len(candidates)!=1:stats['ambiguous_game_or_team']+=1;continue
 gid,home,away,team,ident,number=candidates[0];other=away if team==home else home
 ids=roster.get((team,ident,number),set())
 if len(ids)!=1:stats['missing_or_ambiguous_player']+=1;continue
 pid=next(iter(ids));hist=[h for h in history if h['date']<date];pa=sum(h['attempts'].get(pid,0) for h in hist);pq=sum(h['quickplayer'].get(pid,0) for h in hist);oa=sum(h['firstagainst'].get(other,0) for h in hist);oq=sum(h['quickagainst'].get(other,0) for h in hist)
 if pa<3 or oa<10:stats['insufficient_prior']+=1;continue
 x=((pq+1)/(pa+10)-.1)*((oq+1)/(oa+10)-.1); s=1 if r['side']=='yes' else -1
 row={k:r[k] for k in ('date','ticker','side','p','ask','hit')};row.update(game_id=gid,game_date=date,team=team,opponent=other,player_id=pid,prior_player_attempts=pa,prior_player_quick=pq,prior_opponent_first=oa,prior_opponent_quick=oq,prior_game_ids=[h['game_id'] for h in hist if h['attempts'].get(pid,0) or h['firstagainst'].get(other,0)],x=x,plus=float(np.clip(r['p']+s*.05*x,.001,.999)),minus=float(np.clip(r['p']-s*.05*x,.001,.999)));rows.append(row)
stats['unique_valid_groups']=len(groups);stats['eligible']=len(rows)
def scores(rows):
 if not rows:return {}
 y=np.array([r['hit'] for r in rows]);out={}
 for k in ('p','ask','plus','minus'):
  a=np.array([r[k] for r in rows]);c=np.clip(a,.001,.999);out[k]={'mean':float(a.mean()),'brier':float(np.mean((a-y)**2)),'log_loss':float(np.mean(-y*np.log(c)-(1-y)*np.log1p(-c)))}
 return out
ids=sorted({r['game_id'] for r in rows});out={'input_sha256':{str(p):sha(p) for p in [D/'PREREG.md',legs,gamesfile,*paths]},'counts':dict(stats),'games':len(ids),'dates':len({r['game_date'] for r in rows}),'hits':sum(r['hit'] for r in rows),'x_range':[min((r['x'] for r in rows),default=None),max((r['x'] for r in rows),default=None)],'scores':scores(rows),'history':history}
if len(ids)>=10:
 rng=np.random.default_rng(207);by={gid:[r for r in rows if r['game_id']==gid] for gid in ids};bs=collections.defaultdict(list)
 for _ in range(5000):
  z=scores([r for gid in rng.choice(ids,size=len(ids),replace=True) for r in by[gid]])
  for cand in ('plus','minus'):
   for ref in ('p','ask'):
    for metric in ('brier','log_loss'):bs[f'{cand}-{ref}-{metric}'].append(z[cand][metric]-z[ref][metric])
 out['bootstrap_95']={k:list(map(float,np.percentile(v,[2.5,97.5]))) for k,v in bs.items()}
(D/'rows.jsonl').write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in rows));(D/'results.json').write_text(json.dumps(out,sort_keys=True,indent=2)+'\n');print(json.dumps({k:v for k,v in out.items() if k not in ('history','input_sha256')},indent=2))
