#!/usr/bin/env python3
import collections, hashlib, json, math, re, unicodedata
from pathlib import Path
import pandas as pd
D=Path(__file__).resolve().parent; root=D.parents[2]; base=D.parent
box=root/'research/ideas/data_dig/clean/nba_espn_player_box_2026-10-21_2026-11-30.parquet'
inj=root/'research/ideas/data_dig/clean/nba_official_injury_reports_2026-10-21_2026-11-30.parquet'
f178=base/'round_178/cohort.json'; f179=base/'round_179/cohort.json'; f181=base/'round_181/cohort.json'
B=pd.read_parquet(box); I=pd.read_parquet(inj); C=json.loads(f181.read_text()); rawtrain=[x for x in json.loads(f178.read_text())['train'] if x['interval']]; rawtest=json.loads(f179.read_text())['selected']
alias={'GS':'GSW','NO':'NOP','NY':'NYK','SA':'SAS','UTAH':'UTA','WSH':'WAS'}; B['team_norm']=B.team_abbr.replace(alias)
I=I[I.report_time_et.eq('01_00PM')].copy()
def norm(s):
 s=unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().lower()
 return re.sub('[^a-z0-9]','',s)
def official(s):
 if ',' in str(s):
  last,first=str(s).split(',',1);return norm(first+' '+last)
 return norm(s)
I['player_key']=I.player.map(official); I['matchup_key']=I.matchup.fillna('').str.replace('@','',regex=False)
G={(str(k[0]),k[1]):g for k,g in B.groupby(['game_id','team_norm'],sort=False)}
roles={tuple(x['key']):x['role'] for x in C['training']+C['rows']}
counts=collections.Counter()
def feature(x):
 role=roles.get(tuple(x['key']))
 if role is None or len(role['history'])!=5:return None,'history_lt5'
 team=role['team']; history=role['history']; attempts=collections.Counter(); names=collections.defaultdict(set); total=0
 for h in history:
  g=G.get((str(h['game_id']),team))
  if g is None or g.did_not_play.isna().any():return None,'history_invalid'
  a=g[g.did_not_play.eq(False)]
  if a.empty or a.athlete_id.isna().any() or a.athlete_id.duplicated().any():return None,'history_invalid'
  for z in a.itertuples():
   m=re.fullmatch(r'\s*(\d+)\s*-\s*(\d+)\s*',str(z.fg))
   if not m or int(m[1])>int(m[2]):return None,'history_invalid'
   v=int(m[2]); total+=v; attempts[str(z.athlete_id)]+=v; names[str(z.athlete_id)].add(norm(z.athlete_name))
 if total<=0:return None,'history_invalid'
 high={k for k,v in attempts.items() if k!=role['athlete_id'] and 5*v>=total}
 if any(len(names[k])!=1 for k in high):return None,'ambiguous_high_name'
 game=G.get((str(x['box_game_id']),team))
 if game is None or game.team_name.nunique()!=1 or game.date_utc.nunique()!=1:return None,'game_identity'
 start=pd.Timestamp(game.date_utc.iloc[0]); local=start.tz_convert('America/New_York')
 if local.strftime('%Y-%m-%d')!=x['key'][0] or (local.hour,local.minute)<=(13,0):return None,'tip_time'
 match=x['key'][1].split('|')[1]; teamname=game.team_name.iloc[0]
 report=I[(I.report_date==x['key'][0]) & (I.matchup_key==match) & (I.team==teamname)]
 if report.empty:return None,'no_report'
 # Ambiguous normalized names must never match to a high-volume teammate.
 name_to_ids=collections.defaultdict(set)
 for k,ns in names.items():
  for n in ns:name_to_ids[n].add(k)
 if any(len(name_to_ids[next(iter(names[k]))])!=1 for k in high):return None,'ambiguous_high_name'
 hnames={next(iter(names[k])) for k in high}; matched=report[report.player_key.isin(hnames)]
 if any(g.status.nunique()!=1 for _,g in matched.groupby('player_key')):return None,'ambiguous_status'
 outs=sorted(set(matched.loc[matched.status.eq('Out'),'player_key']))
 return {'role':role['role'],'flag':int(bool(outs)),'out_names':outs,'high_names':sorted(hnames),'total_fga':total,'target_start_et':local.isoformat(),'report_filename':str(report.filename.iloc[0]),'role_history_game_ids':[h['game_id'] for h in history]},None
train=[];test=[]
for label,src,dest in [('train',rawtrain,train),('test',rawtest,test)]:
 for x in src:
  f,err=feature(x)
  if err:counts[label+'_'+err]+=1
  else: counts[label+'_eligible']+=1;dest.append((x,f))
rows=[];sides={}
def score(rows,field):
 if not rows:return None
 p=[z[field] for z in rows]; y=[z['y'] for z in rows];q=[min(.999,max(.001,v)) for v in p];n=len(p)
 return {'n':n,'hits':sum(y),'mean':sum(p)/n,'brier':sum((a-b)**2 for a,b in zip(p,y))/n,'ll':sum(-b*math.log(a)-(1-b)*math.log1p(-a) for a,b in zip(q,y))/n}
if train:
 for x,f in test:
  ns=[x['low'],*x['intermediates'],x['high']];ks=[int(z['ticker'].rsplit('-',1)[1]) for z in ns];ps=[z['p'] if z['side']=='yes' else 1-z['p'] for z in ns];parts=[]
  for v in range(x['k'],x['m']):
   i=next(i for i in range(len(ks)-1) if ks[i]<=v<ks[i+1]); mass=(ps[i]-ps[i+1])/(ks[i+1]-ks[i]);t=x['m']-1-v
   same=[a for a,b in train if a['component']==v]; role=[a for a,b in train if a['component']==v and b['role']==f['role']]; group=[a for a,b in train if a['component']==v and b['role']==f['role'] and b['flag']==f['flag']]
   pool=sum(a['other']<=t for a,b in train)/len(train); comp=(sum(a['other']<=t for a in same)+10*pool)/(len(same)+10); rp=(sum(a['other']<=t for a in role)+10*comp)/(len(role)+10); cand=(sum(a['other']<=t for a in group)+10*rp)/(len(group)+10)
   parts.append({'v':v,'mass':mass,'allowance':t,'component':comp,'role':rp,'candidate':cand,'group_n':len(group)})
  row={'key':x['key'],'feature':f,'y':x['y'],'ind':x['ind'],'parts':parts}
  for k in ['component','role','candidate']:row[k]=min(x['ind'],sum(z['mass']*z[k] for z in parts))
  rows.append(row)
  for z in [x['low'],x['high'],x['pra'],*x['intermediates']]:
   k=(z['date'],z['ticker'],z['side'])
   if k in sides:assert sides[k]==z
   sides[k]=z
summary={'input_sha256':{str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [box,inj,f178,f179,f181]},'counts':dict(counts),'train':{'n':len(train),'games':len({tuple(x['key'][:2]) for x,f in train}),'dates':sorted({x['key'][0] for x,f in train}),'flags':dict(collections.Counter(str(f['flag']) for x,f in train))},'test':{'n':len(rows),'games':len({tuple(x['key'][:2]) for x in rows}),'player_games':len({tuple(x['key']) for x in rows}),'dates':sorted({x['key'][0] for x in rows}),'flags':dict(collections.Counter(str(x['feature']['flag']) for x in rows))},'joint':{k:score(rows,k) for k in ['ind','component','role','candidate']},'joint_by_flag':{str(f):{k:score([r for r in rows if r['feature']['flag']==f],k) for k in ['ind','component','role','candidate']} for f in (0,1)},'sides':{k:score(list(sides.values()),k) for k in ['p','ask']}}
(D/'cohort.json').write_text(json.dumps({'train':[{'key':x['key'],'component':x['component'],'other':x['other'],'feature':f} for x,f in train],'test':rows,'sides':list(sides.values())},separators=(',',':'))+'\n');(D/'results.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps(summary,indent=2))
