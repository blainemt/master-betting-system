#!/usr/bin/env python3
import collections, hashlib, json, math, re, unicodedata
from pathlib import Path
import pandas as pd
D=Path(__file__).resolve().parent; root=D.parents[2]
c=json.loads((D/'cohort.json').read_text());result=json.loads((D/'results.json').read_text())
for p,h in result['input_sha256'].items():assert hashlib.sha256((root/p).read_bytes()).hexdigest()==h
box=pd.read_parquet(root/'research/ideas/data_dig/clean/nba_espn_player_box_2026-10-21_2026-11-30.parquet'); injury=pd.read_parquet(root/'research/ideas/data_dig/clean/nba_official_injury_reports_2026-10-21_2026-11-30.parquet')
previous=json.loads((D.parent/'round_181/cohort.json').read_text()); role={tuple(z['key']):z['role'] for z in previous['training']+previous['rows']}
test_source=json.loads((D.parent/'round_179/cohort.json').read_text())['selected']; train_source=[z for z in json.loads((D.parent/'round_178/cohort.json').read_text())['train'] if z['interval']]
def norm(s):return ''.join(ch for ch in unicodedata.normalize('NFKD',str(s)).lower() if ch.isascii() and ch.isalnum())
def ipname(s):
 parts=str(s).split(',',1);return norm((parts[1]+' '+parts[0]) if len(parts)==2 else s)
checks=0
for section in ('train','test'):
 for x in c[section]:
  f=x['feature']; r=role[tuple(x['key'])]; assert f['role']==r['role']; assert len(r['history'])==5
  totals=0; players=collections.Counter(); names=collections.defaultdict(set)
  for h in r['history']:
   team=box[(box.game_id.astype(str)==h['game_id']) & box.team_abbr.replace({'GS':'GSW','NO':'NOP','NY':'NYK','SA':'SAS','UTAH':'UTA','WSH':'WAS'}).eq(r['team'])]
   assert not team.did_not_play.isna().any()
   for z in team[team.did_not_play.eq(False)].itertuples():
    made,attempt=map(int,z.fg.split('-')); assert made<=attempt
    totals+=attempt;players[str(z.athlete_id)]+=attempt;names[str(z.athlete_id)].add(norm(z.athlete_name))
  high=sorted(next(iter(names[pid])) for pid,n in players.items() if pid!=r['athlete_id'] and n/totals>=.2)
  assert high==f['high_names'] and totals==f['total_fga']
  source=next(z for z in (train_source if section=='train' else test_source) if z['key']==x['key'])
  game=box[(box.game_id.astype(str)==str(source['box_game_id'])) & box.team_abbr.replace({'GS':'GSW','NO':'NOP','NY':'NYK','SA':'SAS','UTAH':'UTA','WSH':'WAS'}).eq(r['team'])]
  start=pd.Timestamp(game.date_utc.iloc[0]).tz_convert('America/New_York');assert start.isoformat()==f['target_start_et'] and start.hour>=13 and (start.hour>13 or start.minute>0)
  report=injury[(injury.report_date==x['key'][0]) & injury.report_time_et.eq('01_00PM') & injury.matchup.fillna('').str.replace('@','',regex=False).eq(x['key'][1].split('|')[1]) & injury.team.eq(game.team_name.iloc[0])]
  assert len(report)>0
  outs=sorted({ipname(z.player) for z in report.itertuples() if z.status=='Out' and ipname(z.player) in high})
  assert outs==f['out_names'] and bool(outs)==bool(f['flag'])
  checks+=1
train=c['train']; assert len(train)==result['train']['n']; assert len(c['test'])==result['test']['n']
assert all(x['feature']['flag']==0 for x in train+c['test'])
for x in c['test']:
 p=collections.defaultdict(float)
 for part in x['parts']:
  v=part['v']; t=part['allowance']; rr=x['feature']['role']; flag=x['feature']['flag']
  same=[z for z in train if z['component']==v];group=[z for z in same if z['feature']['role']==rr];sub=[z for z in group if z['feature']['flag']==flag]
  pool=sum(z['other']<=t for z in train)/len(train); comp=(sum(z['other']<=t for z in same)+10*pool)/(len(same)+10); rp=(sum(z['other']<=t for z in group)+10*comp)/(len(group)+10); cp=(sum(z['other']<=t for z in sub)+10*rp)/(len(sub)+10)
  for k,vv in [('component',comp),('role',rp),('candidate',cp)]: assert abs(part[k]-vv)<1e-12; p[k]+=part['mass']*vv
 for k,vv in p.items():assert abs(x[k]-min(x['ind'],vv))<1e-12
def calc(rows,key):
 ys=[x['y'] for x in rows]; ps=[x[key] for x in rows];cl=[max(.001,min(.999,p)) for p in ps]; n=len(rows)
 return {'n':n,'hits':sum(ys),'mean':sum(ps)/n,'brier':sum((p-y)**2 for p,y in zip(ps,ys))/n,'ll':sum(-y*math.log(p)-(1-y)*math.log1p(-p) for p,y in zip(cl,ys))/n}
for kind,rows,keys in [('joint',c['test'],['ind','component','role','candidate']),('sides',c['sides'],['p','ask'])]:
 for k in keys:
  for a,b in calc(rows,k).items(): assert abs(b-result[kind][k][a])<1e-12
assert len({(x['date'],x['ticker'],x['side']) for x in c['sides']})==len(c['sides'])
assert len({tuple(x['key'][:2]) for x in c['test']})==result['test']['games']
out={'passed':True,'eligible_features_independently_checked':checks,'flagged_training':sum(x['feature']['flag'] for x in train),'flagged_test':sum(x['feature']['flag'] for x in c['test']),'note':'Checks eligible feature reconstruction, hashes, conditional arithmetic and scores; does not establish report completeness, timing, source custody, contract terms, or independently rederive exclusions.'}
(D/'verification.json').write_text(json.dumps(out,indent=2)+'\n'); print(json.dumps(out,indent=2))
