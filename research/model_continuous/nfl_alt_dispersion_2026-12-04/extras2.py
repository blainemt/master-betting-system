# post hoc descriptive cuts (NOT preregistered, not Holm-adjusted): distance-pooled gaps and a haircut grid
import sys,json; sys.path.insert(0,'.'); sys.path.insert(0,'research/model_continuous/nfl_alt_dispersion_2026-12-04')
import numpy as np,pandas as pd
D='research/model_continuous/nfl_alt_dispersion_2026-12-04/'
exec(open(D+'score.py').read().split("RES={'F1'")[0])
out={}
Ap=A0[A0.asrc=='box']
for mk in MKS:
    for arm in ARMS[mk]:
        a=syn_legs(Ap,mk,arm); h=a[a.pm>=.8]
        cuts=({'off1':h.off==1,'off2-3':h.off.isin([2,3]),'off4':h.off==4} if mk=='player_receptions' else {'off<=10':h.off<=10,'off15-20':h.off.isin([15,20]),'off>=25':h.off>=25})
        for nm,m in cuts.items(): out[f'{mk}|{arm}|{nm}']=gapcell(h[m])
        # haircut grid: legs whose p - c still >= .80 : hit - (p - c)
        for c in (0.02,0.03,0.04,0.05):
            z=h[h.pm-c>=.8]; 
            if len(z): 
                zz=z.assign(e=z.y-(z.pm-c)); zz['one']=1.0; s=cluster_stat(zz,'e','one'); out[f'{mk}|{arm}|haircut{c}']=dict(n=len(z),p_after=float((z.pm-c).mean()),hit=float(z.y.mean()),gap=s['pt'],lo=s['lo'],hi=s['hi'])
json.dump(out,open(D+'extras2.json','w'),indent=1,default=float)
for k,v in out.items():
    if 'haircut' in k and ('LIVE' in k or 'BUCK-3' in k or 'REC_NB' in k): print(k,{a:round(b,4) if isinstance(b,float) else b for a,b in v.items()})
    elif 'haircut' not in k: print(k,{a:round(b,4) if isinstance(b,float) else b for a,b in v.items() if a in('n','games','p','hit','gap','lo','hi')})
