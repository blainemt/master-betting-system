#!/usr/bin/env python3
"""Fixed displayed-size imbalance sensitivities on already scored paper sides."""
import collections, gzip, hashlib, json, math
from pathlib import Path
import numpy as np

D=Path('research/model_continuous/round_309')
SRC=Path('research/nightly_deep_2026-12-02/cbb_prereg_receipts.json.gz')
with gzip.open(SRC,'rt') as f: data=json.load(f)
quotes=collections.defaultdict(list)
for q in data['source_quote_rows']:
    quotes[(q.get('ticker'),q.get('side'))].append(q)
excluded=collections.Counter(); rows=[]; seen=set()
def finite(x):
    return isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x)
for g in data['graded']:
    if g.get('family') not in ('spread','total'):
        excluded['other_family']+=1;continue
    key=(g.get('ticker'),'yes')
    if key in seen: raise ValueError('duplicate graded ticker-side')
    seen.add(key)
    qs=quotes[key]
    if len(qs)!=1:
        excluded['missing_or_duplicate_quote']+=1;continue
    q=qs[0]; p=g.get('model'); a=g.get('ask'); y=g.get('y'); bid=q.get('yes_bid_size'); ask=q.get('yes_ask_size')
    if not (finite(p) and 0<p<1 and finite(a) and 0<a<1 and y in (0,1)):
        excluded['invalid_p_ask_or_y']+=1;continue
    if not (finite(bid) and finite(ask) and bid>=0 and ask>=0 and bid+ask>0):
        excluded['invalid_or_missing_size']+=1;continue
    if q.get('model_p')!=p or q.get('yes_ask')!=a or str(q.get('game_id'))!=g.get('game') or q.get('family')!=g['family']:
        raise ValueError('quote/grade mismatch '+str(key))
    m=data['native_markets'].get(key[0],{})
    if m.get('status') not in ('settled','finalized') or m.get('result') not in ('yes','no') or int(m['result']=='yes')!=y:
        raise ValueError('settlement mismatch '+str(key))
    imbalance=(bid-ask)/(bid+ask)
    def sig(v):return 1/(1+math.exp(-v))
    lp=math.log(p/(1-p))
    rows.append({'ticker':key[0],'game':g['game'],'family':g['family'],'date':g['date'],'y':y,'p':p,'ask':a,'bid_size':bid,'ask_size':ask,'imbalance':imbalance,'plus':sig(lp+.05*imbalance),'minus':sig(lp-.05*imbalance),'observed_at':g['observed_at'],'start_utc':g['start_utc'],'settlement_ts':g['settlement_ts']})
assert len(data['graded']) == len(rows)+sum(excluded.values())

def score(sub):
    games=sorted({r['game'] for r in sub}); y=np.array([r['y'] for r in sub]); metrics={}; losses={}
    for name in ['p','ask','plus','minus']:
        p=np.array([r[name] for r in sub]); v=np.clip(p,.001,.999)
        losses[name]=np.column_stack(((p-y)**2,-y*np.log(v)-(1-y)*np.log1p(-v)))
        metrics[name]={'brier':float(losses[name][:,0].mean()),'logloss':float(losses[name][:,1].mean())}
    rng=np.random.default_rng(309); group=[np.array([i for i,r in enumerate(sub) if r['game']==g]) for g in games]
    draws=[np.concatenate([group[j] for j in rng.integers(0,len(games),len(games))]) for _ in range(5000)] if len(games)>=10 else []
    pairs={}
    for a,b in [('p','ask'),('plus','p'),('minus','p'),('plus','ask'),('minus','ask')]:
        diff=losses[a]-losses[b]; means=diff.mean(axis=0); cis=np.quantile([diff[ix].mean(axis=0) for ix in draws],[.025,.975],axis=0) if draws else None
        pairs[a+'-'+b]={'brier':float(means[0]),'logloss':float(means[1]),'brier_ci':cis[:,0].tolist() if cis is not None else None,'logloss_ci':cis[:,1].tolist() if cis is not None else None}
    return {'n':len(sub),'games':len(games),'dates':len({r['date'] for r in sub}),'hits':int(sum(y)),'mean_p':float(np.mean([r['p'] for r in sub])),'mean_ask':float(np.mean([r['ask'] for r in sub])),'mean_imbalance':float(np.mean([r['imbalance'] for r in sub])),'imbalance_range':[min(r['imbalance'] for r in sub),max(r['imbalance'] for r in sub)],'metrics':metrics,'paired':pairs}
res={'prereg_commit':'2952f5e33','source_sha256':hashlib.sha256(SRC.read_bytes()).hexdigest(),'prereg_sha256':hashlib.sha256((D/'PREREG.md').read_bytes()).hexdigest(),'source_graded_n':len(data['graded']),'excluded':dict(excluded),'results':{}}
for family in ('all','spread','total'):
    sub=[r for r in rows if family=='all' or r['family']==family]
    if sub:res['results'][family]=score(sub)
(D/'rows.jsonl').write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in rows))
(D/'results.json').write_text(json.dumps(res,indent=2,sort_keys=True)+'\n')
print(json.dumps(res,indent=2))
