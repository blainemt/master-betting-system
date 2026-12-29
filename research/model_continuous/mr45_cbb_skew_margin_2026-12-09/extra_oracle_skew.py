# EXPLORATORY (not in PREREG): ceiling check. In-sample skew-normal fitted on the holdout |S|>=15 residuals vs in-sample Normal (NORACLE). Shows the most any skew could add on this holdout.
import sys,json; sys.argv=['x']
exec(open('run_mr45.py').read().split('# ---------- leg losses')[0])
exec('def legs'+open('run_mr45.py').read().split('def legs')[1].split('rng=np.random')[0])
EPS=1e-4
out={}
for sn,sm in (('ho_2026',d.season==2026),('ho_2027',d.season==2027),('ho_pooled',HO)):
    df=d[sm&(d.bk==2)]; r=df.R.values
    sk=SKN(r); nm=Norm(r.mean(),r.std(),'NORACLE')
    P1,Y=legs(df,sk); P0,_=legs(df,nm)
    dif=(ll(P1,Y)-ll(P0,Y)).mean(1)
    k=len(dif); idx=np.random.default_rng(SEED).integers(0,k,size=(B,k)); bs=dif[idx].mean(1)
    out[sn]=dict(n=k,shape=sk.a,loc=sk.loc,scale=sk.scale,est=float(dif.mean()),lo=float(np.percentile(bs,2.5)),hi=float(np.percentile(bs,97.5)),
      dog=float((ll(P1,Y)-ll(P0,Y))[:,8:].mean()))
print(json.dumps(out,indent=1)); json.dump(out,open('extra_oracle_skew.json','w'),indent=1)
r=json.load(open('results.json'))['perc']
for k,v in r.items():
    if k.startswith('SKN') and 'dog' in k: print(k,round(v['est'],4),round(v['lo'],4),round(v['hi'],4))
