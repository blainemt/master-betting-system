
import json,glob,numpy as np
rows=[]
for f in glob.glob('/workspace/master-betting/data/raw/nba_v2/summary/*.json'):
    try: d=json.load(open(f))
    except Exception: continue
    comp=d.get('header',{}).get('competitions',[{}])[0]
    if not comp.get('status',{}).get('type',{}).get('completed'): continue
    cs={c['homeAway']:c for c in comp.get('competitors',[])}
    pc=(d.get('pickcenter') or [{}])[0]
    if pc.get('overUnder') is None or 'home' not in cs: continue
    ls=len(cs['home'].get('linescores',[]) or [])
    per=comp.get('status',{}).get('period')
    tot=float(cs['home']['score'])+float(cs['away']['score'])
    rows.append((tot-pc['overUnder'],abs(pc.get('spread') or 0),(per or ls or 4)>4,pc['overUnder']))
R=np.array(rows,float); res,spr,ot,line=R.T
print('n',len(R),'OT games',int(ot.sum()),'OT rate %.3f'%ot.mean())
print('resid mean %+.2f median %+.1f sd %.2f skew %.2f'%(res.mean(),np.median(res),res.std(),((res-res.mean())**3).mean()/res.std()**3))
print('no-OT resid mean %+.2f sd %.2f; OT games resid mean %+.2f'%(res[~ot.astype(bool)].mean(),res[~ot.astype(bool)].std(),res[ot.astype(bool)].mean()))
for c in [10.5,14.5,18.5]:
    print(f"cushion {c}: over(line-c) {np.mean(res>-c):.3f}  under(line+c) {np.mean(res<c):.3f}  | normal(0,sd) {1-0.5*(1+__import__('math').erf(-c/res.std()/2**0.5)):.3f}")
for lab,m in [('|spr|<=4',spr<=4),('|spr|>=9',spr>=9)]:
    print(lab,'n',m.sum(),'OT rate %.3f'%ot[m].mean(),'resid %+.2f'%res[m].mean(),'under(line+14.5) %.3f over(line-14.5) %.3f'%(np.mean(res[m]<14.5),np.mean(res[m]>-14.5)))

