import sys, json; sys.path.insert(0,'research/creative/work')
from common import *
S=load()
LO,HI=0.85,0.95
B=S[(S.price>=LO)&(S.price<=HI)].copy()
B['shape2']=np.where(B.side=='yes','YES_low' if True else '', '')
B['shape2']=np.select([(B.side=='yes')&(B.k<B.k_main),(B.side=='yes')&(B.k>=B.k_main),(B.side=='no')&(B.k>B.k_main),(B.side=='no')&(B.k<=B.k_main)],
                      ['YES_low','YES_main/high','NO_high','NO_main/low'],'other')
ledger=[]
out={}
print('=== A. Shape comparison at 0.85-0.95 ask (all ladder rungs, pre-holdout slates) ===')
rows=[]
for (lg,mt),d in B.groupby(['league','mtype']):
    for sh in ['YES_low','NO_high','YES_main/high','NO_main/low']:
        dd=d[d.shape2==sh]
        if len(dd)<10: continue
        st=cluster_stats(dd); st.update(league=lg, mtype=mt, shape=sh); rows.append(st)
    a=d[d.shape2=='YES_low']; b=d[d.shape2=='NO_high']
    if len(a)>=10 and len(b)>=10:
        df=diff_cluster(b,a); df.update(league=lg, mtype=mt, shape='DIFF NO_high - YES_low'); rows.append(df)
R=pd.DataFrame(rows)
for r in R.itertuples():
    if r.shape.startswith('DIFF'):
        print(f'{r.league:4} {r.mtype:12} {r.shape:26} diff={r.diff:+.3f} [{r.lo:+.3f},{r.hi:+.3f}] p={r.p:.3f}')
    else:
        print(f'{r.league:4} {r.mtype:12} {r.shape:26} n={int(r.n):4d} hit={r.hit:.3f} price={r.price:.3f} gap={r.gap:+.3f} [{r.lo:+.3f},{r.hi:+.3f}]')
R.to_csv('research/creative/work/shape_by_market.csv', index=False)

print('\n=== pooled props / game lines ===')
B['kind']=np.where(B.mtype.str.startswith('prop'),'prop','gameline')
for (lg,kd),d in B.groupby(['league','kind']):
    a=d[d.shape2=='YES_low']; b=d[d.shape2=='NO_high']
    print(lg,kd,'YES_low',fmt(cluster_stats(a)),'| NO_high',fmt(cluster_stats(b)), '| diff', {k:round(v,4) for k,v in diff_cluster(b,a).items()} if len(a) and len(b) else '')
