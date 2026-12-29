#!/usr/bin/env python3
import collections, gzip, hashlib, json, math, pathlib, warnings
import numpy as np
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import LogisticRegression

R = pathlib.Path('/workspace/master-betting')
O = R / 'research/model_continuous/round_27'
P = R / 'research/model_continuous/round_25/cohort.json.gz'
raw = P.read_bytes()
cohort = json.loads(gzip.decompress(raw))
legs = {tuple((r['date'],r['ticker'],r['side'])):r for r in cohort['legs']}
assert len(legs) == len(cohort['legs'])
train, test = [], []
for pair in cohort['pairs']:
    a, b = legs[tuple(pair['a'])], legs[tuple(pair['b'])]
    assert {a['side'],b['side']} == {'yes','no'}
    yes, no = (a,b) if a['side']=='yes' else (b,a)
    assert yes['date']==no['date']==pair['date'] and yes['game']==no['game']==pair['game']
    assert yes['player']==no['player']==pair['player'] and yes['series']!=no['series']
    assert yes['y']*no['y']==pair['y']
    zy=(yes['p']-yes['ask'])/.10; zn=(no['p']-no['ask'])/.10
    def logit(p):
        p=min(.999,max(.001,p)); return math.log(p/(1-p))
    row={'date':pair['date'],'game':pair['game'],'yes':pair['a'] if a['side']=='yes' else pair['b'], 'no':pair['b'] if b['side']=='no' else pair['a'], 'category':yes['series']+'|'+no['series'], 'features':[logit(yes['p']),logit(no['p']),zy,zn,zy*zn], 'y':pair['y']}
    if row['date'] in ('2026-11-23','2026-11-24','2026-11-25'): train.append(row)
    elif row['date']=='2026-11-27': test.append(row)
    else: raise ValueError('unexpected date '+row['date'])
assert train and test
categories=sorted({r['category'] for r in train}); cat_index={v:i for i,v in enumerate(categories)}
def fit(include_interaction):
    n=5 if include_interaction else 4
    tr=np.array([r['features'][:n] for r in train]); te=np.array([r['features'][:n] for r in test]); mu=tr.mean(axis=0); sd=tr.std(axis=0); sd[sd==0]=1
    def design(rows, values):
        cats=np.zeros((len(rows),len(categories)))
        for i,r in enumerate(rows):
            if r['category'] in cat_index: cats[i,cat_index[r['category']]]=1
        return np.concatenate(((values-mu)/sd,cats),axis=1)
    xtr=design(train,tr); xte=design(test,te)
    clf=LogisticRegression(C=.01,solver='lbfgs',max_iter=2000,fit_intercept=True)
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter('always',ConvergenceWarning); clf.fit(xtr,np.array([r['y'] for r in train])); conv=not any(issubclass(x.category,ConvergenceWarning) for x in w)
    return clf.predict_proba(xte)[:,1], {'mean':mu.tolist(),'scale':sd.tolist(),'intercept':clf.intercept_.tolist(),'coefficients':clf.coef_.tolist(),'iterations':clf.n_iter_.tolist(),'converged':conv}
base,bmodel=fit(False); chal,cmodel=fit(True)
for r,b,c in zip(test,base,chal): r['baseline']=float(b); r['challenger']=float(c)
def ll(p,y):
    p=np.clip(p,.001,.999); return -(y*np.log(p)+(1-y)*np.log1p(-p))
def cluster_ci(rows,group,delta,seed):
    groups=collections.defaultdict(lambda:[0.,0.,0.])
    for r in rows:
        x=groups[r[group]]; x[0]+=1; v=delta(r); x[1]+=v[0]; x[2]+=v[1]
    arr=np.array(list(groups.values())); rng=np.random.default_rng(seed); idx=rng.integers(0,len(arr),size=(10000,len(arr))); sample=arr[idx].sum(axis=1); means=sample[:,1:]/sample[:,0,None]
    return np.quantile(means,[.025,.975],axis=0).T.tolist()
def legdelta(r): return [(r['p']-r['y'])**2-(r['ask']-r['y'])**2,float(ll(r['p'],r['y'])-ll(r['ask'],r['y']))]
def legstats(rows,group,seed):
    n=len(rows); ds=np.array([legdelta(r) for r in rows]); ci=cluster_ci(rows,group,legdelta,seed)
    return {'n':n,'games':len({r['game'] for r in rows}),'dates':len({r['date'] for r in rows}),'hits':sum(r['y'] for r in rows),'mean_p':sum(r['p'] for r in rows)/n,'mean_ask':sum(r['ask'] for r in rows)/n,'brier_delta':float(ds[:,0].mean()),'ll_delta':float(ds[:,1].mean()),'cluster':group,'ci':ci}
def pairdelta(r):return [(r['challenger']-r['y'])**2-(r['baseline']-r['y'])**2,float(ll(r['challenger'],r['y'])-ll(r['baseline'],r['y']))]
def pairstats(rows):
    n=len(rows); d=np.array([pairdelta(r) for r in rows]); return {'n':n,'games':len({r['game'] for r in rows}),'player_games':len({(r['game'],legs[tuple(r['yes'])]['player']) for r in rows}),'hits':sum(r['y'] for r in rows),'mean_baseline':sum(r['baseline'] for r in rows)/n,'mean_challenger':sum(r['challenger'] for r in rows)/n,'baseline_brier':sum((r['baseline']-r['y'])**2 for r in rows)/n,'challenger_brier':sum((r['challenger']-r['y'])**2 for r in rows)/n,'baseline_ll':sum(ll(r['baseline'],r['y']) for r in rows)/n,'challenger_ll':sum(ll(r['challenger'],r['y']) for r in rows)/n,'brier_delta':float(d[:,0].mean()),'ll_delta':float(d[:,1].mean()),'game_ci':cluster_ci(rows,'game',pairdelta,2701)}
alllegs=list(legs.values()); trainlegs=[r for r in alllegs if r['date']!='2026-11-27']; testlegs=[r for r in alllegs if r['date']=='2026-11-27']
assert {tuple(r['yes']) for r in train+test}|{tuple(r['no']) for r in train+test}==set(legs)
out={'source_sha256':hashlib.sha256(raw).hexdigest(),'counts':{'training_pairs':len(train),'training_games':len({r['game'] for r in train}),'training_dates':len({r['date'] for r in train}),'test_unseen_category_pairs':sum(r['category'] not in cat_index for r in test),'categories':categories,'pair_dates':dict(collections.Counter(r['date'] for r in train+test))},'model':{'baseline':bmodel,'challenger':cmodel},'legs':{'pooled':legstats(alllegs,'date',2702),'train':legstats(trainlegs,'date',2702),'test':legstats(testlegs,'game',2703)},'test_pairs':pairstats(test)}
(O/'results.json').write_text(json.dumps(out,indent=2)+'\n')
with gzip.open(O/'test_pairs.json.gz','wt') as f:json.dump(test,f,separators=(',',':'))
print(json.dumps(out,indent=2))
