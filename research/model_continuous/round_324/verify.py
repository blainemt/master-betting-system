#!/usr/bin/env python3
import collections,hashlib,json,math
from pathlib import Path
import numpy as np
D=Path('research/model_continuous/round_324'); src=Path('research/model_continuous/round_210/rows.jsonl'); upstream=Path('research/model_continuous/round_208/rows.jsonl')
read=lambda p:[json.loads(x) for x in p.read_text().splitlines()]
a=read(src);b=read(D/'rows.jsonl');u=read(upstream);res=json.loads((D/'results.json').read_text());assert len(a)==len(b)==res['scored']==res['source_count']==77
u_index={(r['ticker'],r['side'],r['game_date'],str(r['player_id'])):r for r in u}; assert len(u_index)==len(u)
losses={k:[] for k in ('p','ask','control','plus','minus')};days=set();games=set();nonzero=0
for srcrow,row in zip(a,b):
 for k in ('ticker','side','game','game_date','player_id','p','ask','hit','prior_games','qualifying_out','attempts','assists_by_scorer','assists_total','assists_to_qualifying','unmatched_out','ambiguous_out'):assert srcrow[k]==row[k]
 key=(row['ticker'],row['side'],row['game_date'],str(row['player_id']));old=u_index[key]
 for k in ('p','ask','hit','game','team','opponent'):assert srcrow[k]==old[k]
 histories={str(h[1]):h[0] for h in old['player_history']}; assert len(row['prior_games'])==len(set(row['prior_games']))>=5
 assert all(i in histories and histories[i]<row['game_date'] for i in row['prior_games'])
 x=row['assists_to_qualifying']/row['assists_total'];shot=sum(row['attempts'][i] for i in row['qualifying_out'].values()); z=min(1.,shot/(20*len(row['prior_games']))); assert sum(row['assists_by_scorer'].values())==row['assists_total'];assert sum(row['assists_by_scorer'].get(i,0) for i in row['qualifying_out'].values())==row['assists_to_qualifying'];assert len(set(row['qualifying_out'].values()))==len(row['qualifying_out'])
 assert math.isclose(row['x'],x,abs_tol=1e-14) and math.isclose(row['z'],z,abs_tol=1e-14) and shot==row['shot_attempts']
 sign=1 if row['side']=='yes' else -1;v=math.log(row['p']/(1-row['p']))+sign*.2*(x+z)
 for k,j in [('control',0),('plus',1),('minus',-1)]:assert math.isclose(row[k],1/(1+math.exp(-v-j*sign*.4*x*z)),abs_tol=1e-14)
 y=row['hit']
 for k in losses:
  p=row[k];q=max(.001,min(.999,p));losses[k].append(((p-y)**2,-math.log(q if y else 1-q)))
 nonzero+=x*z>0;days.add(row['game_date']);games.add(row['game'])
assert (len(games),len(days),sum(r['hit'] for r in b),nonzero)==(res['games'],res['dates'],res['hits'],res['nonzero_interaction'])
for k in losses:
 for pos,field in [(0,'brier'),(1,'logloss')]: assert math.isclose(sum(r[pos] for r in losses[k])/len(b),res['metrics'][k][field],abs_tol=1e-12)
 assert math.isclose(sum(r[k] for r in b)/len(b),res['metrics'][k]['mean'],abs_tol=1e-12)
groups={g:[i for i,r in enumerate(b) if r['game']==g] for g in sorted(games)}; rng=np.random.default_rng(324); names=sorted(games); boots=[]
for _ in range(5000):
 selected=rng.integers(0,len(names),len(names));boots.append([ix for j in selected for ix in groups[names[j]]])
for label,record in res['paired'].items():
 l,r=label.split('-');d=np.array(losses[l])-np.array(losses[r]);avg=d.mean(axis=0);ci=np.percentile([d[ix].mean(axis=0) for ix in boots],[2.5,97.5],axis=0)
 for j,k in enumerate(('brier','logloss')):assert abs(avg[j]-record[k])<1e-12 and np.allclose(ci[:,j],record[k+'_ci'],atol=1e-12,rtol=0)
for f,h in res['inputs_sha256'].items():assert hashlib.sha256(Path(f).read_bytes()).hexdigest()==h
out={'source_rows':len(a),'upstream_rows':len(u),'matched_rows':len(b),'games':len(games),'dates':len(days),'nonzero_interaction':nonzero,'bootstrap_draws':len(boots),'verified':'saved-source joins, prior dates, counts, transformations, scores, paired intervals and input hashes','limitations':'Does not independently verify official report parsing, underlying historical assists or attempts, quote timing, settlements, fills, or receipt times.'};(D/'verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
