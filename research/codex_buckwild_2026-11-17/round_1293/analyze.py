import itertools,json,math,random,statistics
from pathlib import Path
p=Path(__file__).resolve().parent
s=json.loads((p/'verified_delta.json').read_text())['scores']
assert s and {x['game_id'] for x in s} <= {'401920811','401911460','401917556'}
ll=lambda prob,y: -math.log(prob if y else 1-prob)
def calc(rows):
 n=len(rows); avg=lambda x:sum(x)/n
 return {'n':n,'hits':sum(x['y'] for x in rows),'model_p':avg([x['model_p'] for x in rows]),'ask':avg([x['ask'] for x in rows]),'hit_minus_p':avg([x['y']-x['model_p'] for x in rows]),'model_brier':avg([(x['model_p']-x['y'])**2 for x in rows]),'ask_brier':avg([(x['ask']-x['y'])**2 for x in rows]),'model_logloss':avg([ll(x['model_p'],x['y']) for x in rows]),'ask_logloss':avg([ll(x['ask'],x['y']) for x in rows]),'paper_outlay':sum(x['ask']+.02 for x in rows),'paper_pnl':sum(x['y']-x['ask']-.02 for x in rows)}
diffs={ 'brier':[(x['model_p']-x['y'])**2-(x['ask']-x['y'])**2 for x in s], 'logloss':[ll(x['model_p'],x['y'])-ll(x['ask'],x['y']) for x in s]}
raw={k:sum(abs(sum(v*z for v,z in zip(d,sign)))>=abs(sum(d))-1e-12 for sign in itertools.product((-1,1),repeat=len(d)))/2**len(d) for k,d in diffs.items()}
order=sorted(raw,key=raw.get); adj={}; running=0
for rank,k in enumerate(order):
 running=max(running,min(1,(len(order)-rank)*raw[k]));adj[k]=running
rng=random.Random(20261201); boot={k:[] for k in diffs}
for i in range(2000):
 inds=[rng.randrange(len(s)) for _ in s]
 for k,d in diffs.items():boot[k].append(sum(d[j] for j in inds)/len(inds))
intervals={k:[sorted(v)[49],sorted(v)[1949]] for k,v in boot.items()} if len(s)>1 else None
r={'all':calc(s),'buckets':{b:calc([x for x in s if x['bucket']==b]) for b in ('<70','70-90','>90') if any(x['bucket']==b for x in s)},'holm_p':adj,'game_bootstrap_95_descriptive':intervals,'games':[x['game_id'] for x in s]}
(p/'analysis.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r,indent=2))
