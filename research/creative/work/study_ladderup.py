import sys; sys.path.insert(0,'research/creative/work')
from common import *
S=load()
S=S[S.mtype.str.startswith('prop')].copy()
S['secure']=S.min_l5>=28
res=[]
for floor in [0.85, 0.90]:
  for lg in ['nba','nfl','nhl']:
    d=S[(S.league==lg)&(S.price>=floor)&(S.price<=0.98)]
    for side in ['yes','no']:
        ds=d[d.side==side]
        if len(ds)<20: continue
        # per group: lowest threshold rung in band vs highest threshold rung in band
        lo=ds.sort_values('k').groupby('grp').head(1)
        hi=ds.sort_values('k').groupby('grp').tail(1)
        multi=lo.grp[lo.set_index('grp').k.values != hi.set_index('grp').k.values]
        lo2=lo[lo.grp.isin(multi)]; hi2=hi[hi.grp.isin(multi)]
        for lab,a,b in [('all',lo,hi),('multi-rung groups',lo2,hi2)]:
            if len(b)<10: continue
            sb=cluster_stats(b); sa=cluster_stats(a)
            # paired difference
            m=a.merge(b, on='grp', suffixes=('_lo','_hi'))
            pd_=((m.win_hi.astype(float)-m.price_hi)-(m.win_lo.astype(float)-m.price_lo))
            print(f'floor {floor} {lg} {side.upper():3} {lab:18} lowest-thr n={sa["n"]} hit={sa["hit"]:.3f} pr={sa["price"]:.3f} gap={sa["gap"]:+.3f} | highest-thr n={sb["n"]} hit={sb["hit"]:.3f} pr={sb["price"]:.3f} gap={sb["gap"]:+.3f} | paired gap diff(high-low) {pd_.mean():+.3f} hit hi {m.win_hi.mean():.3f} lo {m.win_lo.mean():.3f}')
        if lg=='nba':
            for sec in [True, False]:
                a=lo2[lo2.secure==sec]; b=hi2[hi2.secure==sec]
                m=a.merge(b,on='grp',suffixes=('_lo','_hi'))
                if len(m)<10: continue
                pd_=((m.win_hi.astype(float)-m.price_hi)-(m.win_lo.astype(float)-m.price_lo))
                print(f'      secure={sec}: groups={len(m)} lowest hit={m.win_lo.mean():.3f} pr={m.price_lo.mean():.3f} | highest hit={m.win_hi.mean():.3f} pr={m.price_hi.mean():.3f} | paired gap diff {pd_.mean():+.3f}')
