# EXPLORATORY (not in PREREG): does a symmetric wider sd beat N112 at |S|>=15 on the holdout? (same code path/bootstrap as run_mr45.py)
import sys,json; sys.argv=['x']
src=open('run_mr45.py').read()
exec(src.split('# ---------- leg losses')[0].replace("class EMP:","class EMP_:").replace("'EMP':EMP(r)","'EMP':None"))
exec('def legs'+src.split('def legs')[1].split('rng=np.random')[0]); EPS=1e-4
m=build(2)[0]; out={}
for sn,sm in (('ho_2026',d.season==2026),('ho_2027',d.season==2027),('ho_pooled',HO)):
    df=d[sm&(d.bk==2)]
    for a in ('NFIT','N125','N286'):
        P1,Y=legs(df,m[a]); P0,_=legs(df,m['N112'])
        for cn,cs in (('both',slice(0,16)),('dog',slice(8,16)),('fav',slice(0,8))):
            dif=(ll(P1,Y)-ll(P0,Y))[:,cs].mean(1); k=len(dif)
            bs=dif[np.random.default_rng(SEED).integers(0,k,size=(B,k))].mean(1)
            out[f'{sn}|{a}-N112|{cn}']=[round(float(dif.mean()),4),round(float(np.percentile(bs,2.5)),4),round(float(np.percentile(bs,97.5)),4)]
print(json.dumps(out,indent=0)); json.dump(out,open('extra_sd_widen.json','w'),indent=0)
