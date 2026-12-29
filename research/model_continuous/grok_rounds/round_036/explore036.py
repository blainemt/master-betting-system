# EXPLORATORY (post-hoc): hit dates by arm, leave-one-date-out on G3 PAIR − BASE, build rate of G2 in round 031 vs here
import pandas as pd, numpy as np
t=pd.read_csv('tickets.csv'); g3=t[t.build=='G3']
for arm in ['BASE','LOW','PAIR']:
    s=g3[(g3.arm==arm)&(g3.hit==1)]; print(arm,'hits by date',s.groupby('date').size().to_dict())
x=g3[g3.arm=='PAIR'].set_index(['date','draw']).pnl; y=g3[g3.arm=='BASE'].set_index(['date','draw']).pnl
w=pd.concat([x,y],axis=1,keys=['a','b'],join='inner').reset_index(); w['d']=w.a-w.b
lo=[(d_,w[w.date!=d_].d.mean()) for d_ in sorted(w.date.unique())]; v=np.array([z[1] for z in lo])
print('LOSO PAIR-BASE base %+.3f min %+.3f (drop %s) max %+.3f'%(w.d.mean(),v.min(),lo[int(v.argmin())][0],v.max()))
top=w.groupby('date').d.sum().sort_values(ascending=False); print('top dates by d sum',top.head(4).round(1).to_dict())
for k in (1,2):
    dd=set(top.index[:k]); print('drop top',k,'dates: diff %+.3f'%w[~w.date.isin(dd)].d.mean())
r31=pd.read_csv('../round_031/tickets.csv'); print('round031 G2@1000 tickets',(r31.arm=='G2@1000').sum(),'legs',r31[r31.arm=='G2@1000'].legs.mean().round(1),'G3@1000 legs',r31[r31.arm=='G3@1000'].legs.mean().round(1))
s=g3[g3.arm=='PAIR']; b=g3[g3.arm=='BASE']; print('G3 PAIR npairs mean %.1f vs BASE %.1f; legs %.1f vs %.1f'%(s.npairs.mean(),b.npairs.mean(),s.legs.mean(),b.legs.mean()))
