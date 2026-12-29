#!/usr/bin/env python3
import collections, hashlib, json, math
from pathlib import Path
import numpy as np

ROOT = Path('/workspace/master-betting')
OUT = ROOT/'research/model_continuous/round_325'
SRC = ROOT/'research/model_continuous/round_210/rows.jsonl'
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def logit(p): return math.log(p/(1-p))
def sigmoid(v): return 1/(1+math.exp(-v))
def losses(p,y):
    q=min(.999,max(.001,p))
    return ((p-y)**2, -(y*math.log(q)+(1-y)*math.log(1-q)))
def validprob(x): return isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x) and 0<x<1
counts=collections.Counter(); rows=[]
for raw in SRC.read_text().splitlines():
    s=json.loads(raw); reason=None
    if s.get('hit') not in (0,1) or isinstance(s.get('hit'),bool) or s.get('side') not in ('yes','no') or not validprob(s.get('p')) or not validprob(s.get('ask')): reason='invalid_side_probability_or_hit'
    elif len(set(s['prior_games']))<5 or len(set(s['prior_games']))!=len(s['prior_games']): reason='invalid_prior_games'
    elif s['ambiguous_out'] or s['unmatched_out']: reason='unmatched_or_ambiguous_out'
    elif set(s['matched_out'])!=set(s['out_names']) or len(set(s['matched_out'].values()))!=len(s['matched_out']): reason='nonunique_name_id_mapping'
    else:
        ids=list(s['matched_out'].values()); attempts=s['attempts']
        if any(i not in attempts or isinstance(attempts[i],bool) or not isinstance(attempts[i],int) or attempts[i]<0 for i in ids): reason='missing_or_invalid_attempt_count'
    if reason:
        counts[reason]+=1; continue
    amounts=[attempts[i] for i in ids]; total=sum(amounts); n=len(s['prior_games'])
    x=min(1,total/(20*n)); z=min(len(ids),4)/4; d=1-sum((v/total)**2 for v in amounts) if total else 0
    sign=1 if s['side']=='yes' else -1
    base=logit(s['p'])+sign*(.2*x+.2*z)
    r={k:s[k] for k in ('ticker','side','game','game_date','hit','p','ask','prior_games','matched_out','report_files','report_utc','start_utc')}
    r.update(attempts={i:attempts[i] for i in ids},total_attempts=total,x=x,z=z,dispersion=d,interaction=x*d,control=sigmoid(base),positive=sigmoid(base+sign*.4*x*d),negative=sigmoid(base-sign*.4*x*d))
    rows.append(r)
counts['included']=len(rows)
with (OUT/'rows.jsonl').open('w') as f:
    for r in rows: f.write(json.dumps(r,sort_keys=True,allow_nan=False)+'\n')
res={'source':str(SRC.relative_to(ROOT)),'source_sha256':sha(SRC),'prereg_sha256':sha(OUT/'PREREG.md'),'exclusions':dict(counts),'screened':sum(counts.values()),'n':len(rows),'games':len({r['game'] for r in rows}),'dates':len({r['game_date'] for r in rows}),'hits':sum(r['hit'] for r in rows),'yes':sum(r['side']=='yes' for r in rows),'positive_dispersion':sum(r['dispersion']>1e-12 for r in rows),'positive_interaction':sum(r['interaction']>1e-12 for r in rows)}
if rows:
    for k in ('x','z','dispersion','interaction'): res[k+'_range']=[min(r[k] for r in rows),max(r[k] for r in rows)]
if res['positive_interaction']:
    keys=['p','ask','control','positive','negative']; a=np.array([[*losses(r[k],r['hit'])] for r in rows for k in keys]).reshape(len(rows),len(keys),2)
    res['scores']={k:{'mean_p':sum(r[k] for r in rows)/len(rows),'brier':float(a[:,i,0].mean()),'log_loss':float(a[:,i,1].mean())} for i,k in enumerate(keys)}
    comparisons=[('p','ask'),('positive','ask'),('negative','ask'),('positive','control'),('negative','control')]
    groups=sorted(set(r['game'] for r in rows)); inds=[np.array([i for i,r in enumerate(rows) if r['game']==g]) for g in groups]
    rng=np.random.default_rng(325); samples=rng.integers(0,len(groups),size=(5000,len(groups))) if len(groups)>=10 else []
    res['differences']={}
    for l,r in comparisons:
        diff=a[:,keys.index(l),:]-a[:,keys.index(r),:]; entry={'mean':diff.mean(axis=0).tolist()}
        if len(groups)>=10:
            draws=np.array([diff[np.concatenate([inds[j] for j in sample])].mean(axis=0) for sample in samples]); entry['ci95']=np.quantile(draws,[.025,.975],axis=0).T.tolist()
        res['differences'][l+'-'+r]=entry
(OUT/'results.json').write_text(json.dumps(res,indent=2,sort_keys=True,allow_nan=False)+'\n')
print(json.dumps(res,indent=2,sort_keys=True))
