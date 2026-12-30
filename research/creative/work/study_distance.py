import sys; sys.path.insert(0,'research/creative/work')
from common import *
S=load()
B=S[(S.price>=0.80)&(S.price<=0.97)&S.mtype.str.startswith('prop')].copy()
B['adist']=B.dist_rungs.abs()
def run(lean_col, lg):
    d=B[(B.league==lg)&B[lean_col].notna()&(B[lean_col]!=0)].copy()
    sgn=np.sign(d[lean_col])
    d['aligned']=(np.where(d.dir=='over',1,-1)==sgn)
    # lean strength in z units if available else raw
    z=d[lean_col+'_z'] if lean_col+'_z' in d else d[lean_col]
    d['strength']=pd.cut(z.abs(), [-0.001,0.25,0.6,1.0,99], labels=['weak<0.25sd','mid0.25-0.6','strong0.6-1','very strong>1'])
    d['pband']=pd.cut(d.price,[0.80,0.85,0.90,0.95,0.9701], right=False, labels=['80-85','85-90','90-95','95-97'])
    d['distb']=pd.cut(d.adist,[-0.1,1,2,3,99], labels=['<=1 rung','2','3','4+'])
    print(f'\n===== {lg} lean={lean_col} : hit/price/gap by alignment x lean strength x price band =====')
    for (st,pb),dd in d.groupby(['strength','pband'], observed=True):
        a=dd[dd.aligned]; o=dd[~dd.aligned]
        if len(a)<15 or len(o)<15: continue
        sa=cluster_stats(a); so=cluster_stats(o); df=diff_cluster(a,o)
        print(f'{st:14} {pb:6} aligned n={sa["n"]:4d} hit={sa["hit"]:.3f} pr={sa["price"]:.3f} gap={sa["gap"]:+.3f} | opposed n={so["n"]:4d} hit={so["hit"]:.3f} pr={so["price"]:.3f} gap={so["gap"]:+.3f} | diff {df["diff"]:+.3f} p={df["p"]:.2f}')
    print(f'--- {lg} {lean_col}: by distance from main line (price 0.85-0.95) ---')
    d2=d[(d.price>=0.85)&(d.price<=0.95)]
    for (st,db),dd in d2.groupby(['strength','distb'], observed=True):
        a=dd[dd.aligned]; o=dd[~dd.aligned]
        if len(a)<15 and len(o)<15: continue
        sa=cluster_stats(a) if len(a) else {'n':0}; so=cluster_stats(o) if len(o) else {'n':0}
        f=lambda s: f"n={s['n']:4d} hit={s['hit']:.3f} gap={s['gap']:+.3f}" if s['n'] else 'n=0'
        print(f'{st:14} dist {str(db):8} aligned {f(sa)} | opposed {f(so)}')
for lg in ['nba','nfl','nhl']:
    run('lean_model', lg)
run('lean_base','nba')
