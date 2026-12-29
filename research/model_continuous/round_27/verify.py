#!/usr/bin/env python3
import collections,gzip,hashlib,json,math,pathlib
import numpy as np
from scipy.special import expit
R=pathlib.Path('/workspace/master-betting'); O=R/'research/model_continuous/round_27'; src=R/'research/model_continuous/round_25/cohort.json.gz'
z=json.loads((O/'results.json').read_text()); raw=src.read_bytes(); assert hashlib.sha256(raw).hexdigest()==z['source_sha256']; x=json.loads(gzip.decompress(raw)); saved=json.load(gzip.open(O/'test_pairs.json.gz','rt'))
leg={(v['date'],v['ticker'],v['side']):v for v in x['legs']}; assert len(leg)==len(x['legs'])==5156
assert len(x['pairs'])==13520 and len(saved)==4842
cats=z['counts']['categories']; assert cats==sorted(cats) and len(cats)==20
rows=[]
for pair in x['pairs']:
 a,b=[leg[tuple(pair[k])] for k in ('a','b')]; assert a['date']==b['date']==pair['date'] and a['game']==b['game']==pair['game'] and a['player']==b['player']==pair['player'] and {a['side'],b['side']}=={'yes','no'} and a['series']!=b['series']
 yes,no=(a,b) if a['side']=='yes' else (b,a); zy=(yes['p']-yes['ask'])/.1; zn=(no['p']-no['ask'])/.1
 def lg(p):
  p=max(.001,min(.999,p));return math.log(p/(1-p))
 feat=np.array([lg(yes['p']),lg(no['p']),zy,zn,zy*zn]); cat=yes['series']+'|'+no['series']; target=yes['y']*no['y']; assert target==pair['y']
 rows.append((pair,yes,no,feat,cat,target))
tr=[r for r in rows if r[0]['date'] in ('2026-11-23','2026-11-24','2026-11-25')]; te=[r for r in rows if r[0]['date']=='2026-11-27']; assert len(tr)==8678 and len(te)==len(saved) and len(tr)+len(te)==len(rows)
np.testing.assert_equal(sorted({r[4] for r in tr}),cats)
def design(sample,n,model):
 f=np.stack([r[3][:n] for r in sample]); v=(f-np.array(model['mean']))/np.array(model['scale']); d=np.zeros((len(sample),len(cats)))
 for i,r in enumerate(sample):
  if r[4] in cats:d[i,cats.index(r[4])]=1
 return np.concatenate((v,d),axis=1)
for modelname,n in [('baseline',4),('challenger',5)]:
 m=z['model'][modelname]; assert m['converged']; t=design(tr,n,m); v=design(te,n,m); coef=np.array(m['coefficients'][0]); intercept=m['intercept'][0]; y=np.array([r[5] for r in tr]); p=expit(t@coef+intercept)
 # Gradient of summed penalized logistic likelihood: fixed C=.01; intercept unpenalized.
 grad=t.T@(p-y)+coef/.01; assert max(abs(grad))<1.0 and abs(sum(p-y))<1.0,(modelname,max(abs(grad)),sum(p-y))
 predicted=expit(v@coef+intercept)
 np.testing.assert_allclose(predicted,[r[modelname] for r in saved],rtol=1e-12,atol=1e-12)
 for original,out in zip(te,saved):
  assert original[0]['game']==out['game'] and original[0]['date']==out['date'] and original[5]==out['y'] and original[4]==out['category']
  np.testing.assert_allclose(original[3],out['features'],rtol=1e-12,atol=1e-12)
  assert (out['yes'][0],out['yes'][1],out['yes'][2])==(original[1]['date'],original[1]['ticker'],original[1]['side'])
  assert (out['no'][0],out['no'][1],out['no'][2])==(original[2]['date'],original[2]['ticker'],original[2]['side'])
def l(p,y):
 p=max(.001,min(.999,p));return -(y*math.log(p)+(1-y)*math.log1p(-p))
def delta(r):return ((r['p']-r['y'])**2-(r['ask']-r['y'])**2,l(r['p'],r['y'])-l(r['ask'],r['y']))
def ci(grouped,seed):
 arr=np.array(list(grouped.values()),dtype=float); idx=np.random.default_rng(seed).integers(0,len(arr),(10000,len(arr))); t=arr[idx].sum(axis=1);return np.quantile(t[:,1:]/t[:,0,None],[.025,.975],axis=0).T
def checklegs(name,rr,group,seed):
 q=z['legs'][name]; assert q['n']==len(rr) and q['games']==len(set(r['game'] for r in rr)) and q['dates']==len(set(r['date'] for r in rr)) and q['hits']==sum(r['y'] for r in rr)
 np.testing.assert_allclose([q['mean_p'],q['mean_ask'],q['brier_delta'],q['ll_delta']],[np.mean([r['p'] for r in rr]),np.mean([r['ask'] for r in rr]),*np.mean([delta(r) for r in rr],axis=0)],atol=1e-12)
 g=collections.defaultdict(lambda:np.zeros(3))
 for r in rr:g[r[group]]+=np.array([1,*delta(r)])
 np.testing.assert_allclose(q['ci'],ci(g,seed),atol=1e-12)
checklegs('pooled',x['legs'],'date',2702);checklegs('train',[r for r in x['legs'] if r['date']!='2026-11-27'],'date',2702);checklegs('test',[r for r in x['legs'] if r['date']=='2026-11-27'],'game',2703)
q=z['test_pairs']; assert q['hits']==sum(r['y'] for r in saved)==2502 and q['games']==len({r['game'] for r in saved})==11 and q['player_games']==len({(r['game'],leg[tuple(r['yes'])]['player']) for r in saved})==142
g=collections.defaultdict(lambda:np.zeros(3)); bv=[];cv=[];bl=[];cl=[]
for r in saved:
 y=r['y'];a=r['baseline'];b=r['challenger'];bv.append((a-y)**2);cv.append((b-y)**2);bl.append(l(a,y));cl.append(l(b,y));g[r['game']]+=np.array([1,cv[-1]-bv[-1],cl[-1]-bl[-1]])
np.testing.assert_allclose([q['baseline_brier'],q['challenger_brier'],q['baseline_ll'],q['challenger_ll'],q['brier_delta'],q['ll_delta']],[np.mean(bv),np.mean(cv),np.mean(bl),np.mean(cl),np.mean(np.array(cv)-bv),np.mean(np.array(cl)-bl)],atol=1e-12)
np.testing.assert_allclose(q['game_ci'],ci(g,2701),atol=1e-12)
print('Verified source hash, all pair keys/features, chronology, fitted gradients and predictions, leg/pair scores and clustered intervals.')
