#!/usr/bin/env python3
import collections, hashlib, json, math
from pathlib import Path
import numpy as np
root=Path('/workspace/master-betting'); out=root/'research/model_continuous/round_325'
src=root/'research/model_continuous/round_210/rows.jsonl'
orig=[json.loads(l) for l in src.read_text().splitlines()]; saved=[json.loads(l) for l in (out/'rows.jsonl').read_text().splitlines()]; result=json.loads((out/'results.json').read_text())
assert hashlib.sha256(src.read_bytes()).hexdigest()==result['source_sha256']
assert hashlib.sha256((out/'PREREG.md').read_bytes()).hexdigest()==result['prereg_sha256']
assert len({(s['ticker'],s['side'],s['game_date']) for s in orig})==len(orig)
bykey={(s['ticker'],s['side'],s['game_date']):s for s in orig}; eligible=[]; reasons=collections.Counter()
for s in orig:
    def prob(v): return type(v) in (int,float) and math.isfinite(v) and 0<v<1
    if type(s['hit']) is not int or s['hit'] not in (0,1) or s['side'] not in ['yes','no'] or not all(prob(s[k]) for k in ['p','ask']): reasons['invalid_side_probability_or_hit']+=1; continue
    prior=s['prior_games']
    if len(set(prior))<5 or len(set(prior))!=len(prior): reasons['invalid_prior_games']+=1; continue
    if s['ambiguous_out'] or s['unmatched_out']: reasons['unmatched_or_ambiguous_out']+=1; continue
    names=s['out_names']; match=s['matched_out']; ids=list(match.values())
    if set(names)!=set(match) or len(set(ids))!=len(ids): reasons['nonunique_name_id_mapping']+=1; continue
    if any(i not in s['attempts'] or type(s['attempts'][i]) is not int or s['attempts'][i]<0 for i in ids): reasons['missing_or_invalid_attempt_count']+=1; continue
    eligible.append(s)
assert [(s['ticker'],s['side'],s['game_date']) for s in eligible]==[(r['ticker'],r['side'],r['game_date']) for r in saved]
reasons['included']=len(eligible); assert dict(reasons)==result['exclusions']
for row in saved:
    s=bykey[(row['ticker'],row['side'],row['game_date'])]; ids=list(s['matched_out'].values()); v=[s['attempts'][i] for i in ids]; total=sum(v)
    x=min(1.,total/(20*len(s['prior_games']))); z=min(len(ids),4)/4.; d=(1-sum((n/total)**2 for n in v)) if total else 0.
    assert row['attempts']=={i:s['attempts'][i] for i in ids}
    assert row['total_attempts']==total
    for k,w in [('x',x),('z',z),('dispersion',d),('interaction',x*d)]: assert abs(row[k]-w)<1e-12
    for k in ['p','ask','hit','game','matched_out','prior_games','report_utc','start_utc']: assert row[k]==s[k]
    sign=1 if row['side']=='yes' else -1
    p=row['p']; odds=p/(1-p); control=odds*math.exp(sign*(.2*x+.2*z))
    for k,m in [('control',0),('positive',1),('negative',-1)]:
        o=control*math.exp(sign*.4*x*d*m); assert abs(row[k]-o/(1+o))<1e-12
assert len(saved)==result['n'] and len(orig)==result['screened']
assert len({r['game'] for r in saved})==result['games'] and len({r['game_date'] for r in saved})==result['dates']
assert sum(r['hit'] for r in saved)==result['hits'] and sum(r['side']=='yes' for r in saved)==result['yes']
assert sum(r['interaction']>1e-12 for r in saved)==result['positive_interaction']
assert sum(r['dispersion']>1e-12 for r in saved)==result['positive_dispersion']
for name in ['p','ask','control','positive','negative']:
    b=[]; ll=[]
    for r in saved:
        p=r[name]; y=r['hit']; q=max(.001,min(.999,p)); b.append((p-y)**2); ll.append(-math.log(q if y else 1-q))
    for key,val in [('mean_p',sum(r[name] for r in saved)/len(saved)),('brier',sum(b)/len(b)),('log_loss',sum(ll)/len(ll))]: assert abs(result['scores'][name][key]-val)<1e-12
# Recompute the paired cluster bootstrap from individually indexed rows.
groups=sorted({r['game'] for r in saved}); gen=np.random.default_rng(325); samples=gen.integers(0,len(groups),(5000,len(groups)))
for pair, stats in result['differences'].items():
    left,right=pair.split('-'); per=[]
    for row in saved:
        def loss(name):
            p=row[name]; y=row['hit']; q=max(.001,min(.999,p)); return ((p-y)**2,-math.log(q if y else 1-q))
        a=loss(left); b=loss(right); per.append((a[0]-b[0],a[1]-b[1]))
    arr=np.array(per); assert np.allclose(np.mean(arr,axis=0),stats['mean'],rtol=0,atol=1e-12)
    bygame={g:[i for i,r in enumerate(saved) if r['game']==g] for g in groups}
    means=[]
    for ss in samples:
        indices=[i for j in ss for i in bygame[groups[j]]]; means.append(np.mean(arr[indices],axis=0))
    ci=np.quantile(means,[.025,.975],axis=0).T; assert np.allclose(ci,stats['ci95'],rtol=0,atol=1e-12)
print(json.dumps({'status':'passed','source_rows_checked':len(orig),'eligible_rows_checked':len(saved),'positive_interaction_games':len({r['game'] for r in saved if r['interaction']>1e-12}),'positive_interaction_dates':len({r['game_date'] for r in saved if r['interaction']>1e-12}),'bootstrap_draws':5000,'limitations':'Does not independently validate original source histories, report parsing, quotes, settlements or timing.'},indent=2))
