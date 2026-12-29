import json,numpy as np,sys
sys.dont_write_bytecode=True
MY='/workspace/master-betting/research/model_continuous/mr48_dec09_scoring_2026-12-09/'
L=json.load(open(MY+'ladder_fits_dec09.json')); D=json.load(open(MY+'legs_scored.json'))
SEED=20261203;B=2000
def boot(v,g):
    v=np.asarray(v,float); gs=sorted(set(g)); 
    if len(gs)<3: return None
    gi={x:i for i,x in enumerate(gs)}; k=np.array([gi[x] for x in g]); S=np.bincount(k,weights=v,minlength=len(gs)); N=np.bincount(k,minlength=len(gs)).astype(float)
    idx=np.random.default_rng(SEED).integers(0,len(gs),(B,len(gs))); m=S[idx].sum(1)/N[idx].sum(1); return [round(float(np.percentile(m,2.5)),4),round(float(np.percentile(m,97.5)),4)]
res={}
for name,rows in (('S1',D['S1']),('S2 spread NO',[r for r in D['S2'] if r['side']=='no' and r['t'] in L]),('S3 band spread NO',[r for r in D['S3'] if r['side']=='no' and r.get('mkt')=='SPREAD' and 0.85<=r['ask']<0.95 and r['t'] in L])):
    rows=[r for r in rows if r['y'] is not None and r['t'] in L]
    y=np.array([r['y'] for r in rows],float); g=[r['game'] for r in rows]; a=np.array([r['ask'] for r in rows]); lad=np.array([L[r['t']]['p_ladder_no'] for r in rows]); mid=np.array([L[r['t']]['mid'] for r in rows])
    mp=np.array([r['model_p'] for r in rows],float)
    # model p: recorded pre (S1,S2) or anchored pool p (S3)
    if name.startswith('S3'): mp=np.array([r['p_anch_pool'] for r in rows],float)
    o=dict(n=len(rows),games=len(set(g)),hit=round(float(y.mean()),4),ask=round(float(a.mean()),4),mid=round(float(mid.mean()),4),ladder=round(float(lad.mean()),4),model_p=round(float(mp.mean()),4))
    for nm,p in (('hit-ladder',y-lad),('model-ladder',mp-lad),('ladder-ask',lad-a),('model-ask',mp-a)): o[nm]=[round(float(p.mean()),4),boot(p,g)]
    for nm,p in (('Brier model-ladder',(mp-y)**2-(lad-y)**2),('Brier ladder-ask',(lad-y)**2-(a-y)**2),('Brier model-ask',(mp-y)**2-(a-y)**2)): o[nm]=[round(float(p.mean()),4),boot(p,g)]
    res[name]=o
json.dump(res,open(MY+'ladder_compare.json','w'),indent=1)
for k,v in res.items(): print(k,json.dumps(v))
