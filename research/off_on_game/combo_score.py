import pandas as pd, numpy as np
T=pd.read_pickle('cache/tails.pkl')
Y=T[(T.base>=.80)&(T.base<=.97)].copy(); N=T[(T.base>=.03)&(T.base<=.20)].copy()
Y['score']=((Y.r20<Y.base-.10).astype(int)+(Y.starter_now==0).astype(int)+(Y.min_lt20_r10>=.3).astype(int)+(Y.l3<Y.k).astype(int)+((Y.starter_now==0)&(Y.starter_prev==1)).astype(int))
N['score']=((N.r20>N.base+.10).astype(int)+((N.starter_now==1)&(N.starter_prev==0)).astype(int)+(N.l3>=N.k-.5).astype(int)+(N.prev>=N.k).astype(int))
for nm,df,bust in [('YES low-line',Y,lambda z:1-z.y.mean()),('NO high-line',N,lambda z:z.y.mean())]:
    print(nm)
    for lab,s in [('TRAIN',[2023,2024]),('TEST',[2025])]:
        z=df[df.season.isin(s)]
        for sc,g in z.groupby(z.score.clip(upper=3)):
            eb=(1-g.base.mean()) if nm.startswith('YES') else g.base.mean()
            print(f'  {lab} score={sc}{"+" if sc==3 else ""}: n={len(g)} bust={bust(g):.3f} expected={eb:.3f} lift={bust(g)-eb:+.3f}')
    # safe pocket
    z=df[df.season==2025]
    safe=z[(z.r20>=.95)] if nm.startswith('YES') else z[z.r20==0]
    eb=(1-safe.base.mean()) if nm.startswith('YES') else safe.base.mean()
    print(f'  TEST safe pocket (own r20 {"≥0.95" if nm.startswith("YES") else "=0"}) n={len(safe)} bust={bust(safe):.3f} expected={eb:.3f}')
    # per-stat test lift for score>=2
    for st,g in z[z.score>=2].groupby('stat'):
        eb=(1-g.base.mean()) if nm.startswith('YES') else g.base.mean(); print(f'   TEST score>=2 {st}: n={len(g)} bust={bust(g):.3f} exp={eb:.3f}')
