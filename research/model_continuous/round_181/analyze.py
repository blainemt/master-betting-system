#!/usr/bin/env python3
import collections, hashlib, json, math
from pathlib import Path
import pandas as pd
D=Path(__file__).resolve().parent
root=D.parents[2]
box=root/'research/ideas/data_dig/clean/nba_espn_player_box_2026-10-21_2026-11-30.parquet'
trainfile=D.parent/'round_178/cohort.json'; testfile=D.parent/'round_179/cohort.json'
cols=['date_utc','game_id','team_abbr','athlete_id','athlete_name','completed','did_not_play','ast']
f=pd.read_parquet(box,columns=cols,filters=[('date_utc','<','2026-11-28T12:00Z')])
f['date']=pd.to_datetime(f.date_utc,utc=True).dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d')
f['astnum']=pd.to_numeric(f.ast,errors='coerce')
alias={'GS':'GSW','NO':'NOP','NY':'NYK','SA':'SAS','UTAH':'UTA','WSH':'WAS'}
f['team']=f.team_abbr.replace(alias)
history=collections.defaultdict(list); identities=collections.defaultdict(list)
for (game,team),g in f.groupby(['game_id','team'],sort=False):
    for z in g.itertuples(): identities[(str(game),z.athlete_name,team)].append(str(z.athlete_id))
    active=g[g.did_not_play.eq(False)]
    if not g.completed.eq(True).all() or g.did_not_play.isna().any() or active.empty or active.athlete_id.isna().any() or active.athlete_id.duplicated().any(): continue
    a=active.astnum
    if a.isna().any() or (a<0).any() or (a%1!=0).any(): continue
    total=int(a.sum())
    if total<=0:continue
    for z in active.itertuples(): history[(team,str(z.athlete_id))].append({'date':z.date,'game_id':str(game),'player_ast':int(z.astnum),'team_ast':total})
def role(x):
    team=x['key'][2][:3]; ids=identities.get((str(x['box_game_id']),x['box_name'],team),[])
    if len(ids)!=1:return None,'identity'
    prior=sorted((h for h in history[(team,ids[0])] if h['date']<x['key'][0]),key=lambda h:(h['date'],h['game_id']))[-5:]
    if len(prior)<3:return None,'prior_games'
    pa=sum(h['player_ast'] for h in prior); ta=sum(h['team_ast'] for h in prior)
    return {'athlete_id':ids[0],'team':team,'history':prior,'player_ast':pa,'team_ast':ta,'share':pa/ta,'role':'high' if pa/ta>=.20 else 'low'},None
trainraw=[x for x in json.loads(trainfile.read_text())['train'] if x['interval']]
testraw=json.loads(testfile.read_text())['selected']
counts=collections.Counter(); train=[]; test=[]
for label,source,dest in [('train',trainraw,train),('test',testraw,test)]:
 for x in source:
    z,err=role(x)
    if err: counts[label+'_'+err]+=1;continue
    dest.append((x,z));counts[label+'_eligible']+=1
assert all(x['key'][0]<='2026-11-25' for x,z in train)
assert all(x['key'][0]=='2026-11-27' for x,z in test)
def score(xs,field):
 if not xs:return None
 n=len(xs);ys=[r['y'] for r in xs]; ps=[r[field] for r in xs]; cp=[min(.999,max(.001,p)) for p in ps]
 return {'n':n,'hits':sum(ys),'mean':sum(ps)/n,'brier':sum((p-y)**2 for p,y in zip(ps,ys))/n,'ll':sum(-y*math.log(p)-(1-y)*math.log1p(-p) for p,y in zip(cp,ys))/n}
rows=[]; sides={}
if train:
 for x,ro in test:
    parts=[]; nodes=[x['low'],*x['intermediates'],x['high']]; ks=[int(z['ticker'].rsplit('-',1)[1]) for z in nodes]; ps=[z['p'] if z['side']=='yes' else 1-z['p'] for z in nodes]
    for v in range(x['k'],x['m']):
      i=next(i for i in range(len(ks)-1) if ks[i]<=v<ks[i+1]); mass=(ps[i]-ps[i+1])/(ks[i+1]-ks[i]); t=x['m']-1-v
      same=[a for a,r in train if a['component']==v]; group=[a for a,r in train if a['component']==v and r['role']==ro['role']]
      pool=sum(a['other']<=t for a,r in train)/len(train); comp=(sum(a['other']<=t for a in same)+10*pool)/(len(same)+10); candidate=(sum(a['other']<=t for a in group)+10*comp)/(len(group)+10)
      parts.append({'v':v,'mass':mass,'allowance':t,'pool':pool,'component':comp,'role':candidate,'same_n':len(same),'group_n':len(group)})
    row={'key':x['key'],'series':x['series'],'role':ro,'y':x['y'],'ind':x['ind'],'parts':parts}
    for k in ['pool','component','role'] : row['role_p' if k=='role' else k]=min(x['ind'],sum(z['mass']*z[k] for z in parts))
    rows.append(row)
    for z in [x['low'],x['high'],x['pra'],*x['intermediates']]:
      key=(z['date'],z['ticker'],z['side'])
      if key in sides:assert sides[key]==z
      sides[key]=z
result={'hashes':{str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in (box,trainfile,testfile)},'counts':dict(counts),'training':{'interval_triads':len(train),'games':len({tuple(x['key'][:2]) for x,r in train}),'player_games':len({tuple(x['key']) for x,r in train}),'dates':sorted({x['key'][0] for x,r in train}),'roles':dict(collections.Counter(r['role'] for x,r in train))},'test':{'pairs':len(rows),'games':len({tuple(x['key'][:2]) for x in rows}),'player_games':len({tuple(x['key']) for x in rows}),'dates':sorted({x['key'][0] for x in rows}),'roles':dict(collections.Counter(x['role']['role'] for x in rows)),'series':dict(collections.Counter(x['series'] for x in rows)),'parts':sum(len(x['parts']) for x in rows),'parts_without_role_training':sum(z['group_n']==0 for x in rows for z in x['parts'])},'joint_scores':{k:score(rows,k) for k in ['ind','pool','component','role_p']},'side_scores':{k:score(list(sides.values()),k) for k in ['p','ask']}}
(D/'cohort.json').write_text(json.dumps({'training':[{'key':x['key'],'component':x['component'],'other':x['other'],'role':r} for x,r in train],'rows':rows,'sides':list(sides.values())},separators=(',',':'))+'\n')
(D/'results.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
