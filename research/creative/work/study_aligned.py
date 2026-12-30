import sys, json; sys.path.insert(0,'research/creative/work')
from common import *
S=load()
LO,HI=0.85,0.95
B=S[(S.price>=LO)&(S.price<=HI)].copy()
B=B[B.mtype.str.startswith('prop')]
res=[]
def run(B, lean_col, label, thr=0.0):
    d=B[B[lean_col].notna()].copy()
    d=d[d[lean_col].abs()>thr]
    sgn=np.sign(d[lean_col])
    d['is_aligned']=(np.where(d.dir=='over',1,-1)==sgn)
    return d
for lean_col in ['lean_model','lean_base','lean_book','lean_model_vs_book']:
    print(f'\n=== lean = {lean_col} ===')
    for (lg),d0 in B.groupby('league'):
        d=run(d0, lean_col, lean_col)
        if len(d)<30: continue
        a=d[d.is_aligned]; o=d[~d.is_aligned]
        df=diff_cluster(a,o) if len(a) and len(o) else {}
        print(f'{lg:4} aligned   {fmt(cluster_stats(a))}')
        print(f'{lg:4} opposed   {fmt(cluster_stats(o))}')
        if df: print(f'{lg:4} diff aligned-opposed {df["diff"]:+.3f} [{df["lo"]:+.3f},{df["hi"]:+.3f}] p={df["p"]:.3f}')
        for mt,dm in d.groupby('mtype'):
            a=dm[dm.is_aligned]; o=dm[~dm.is_aligned]
            if len(a)<10 or len(o)<10: continue
            df=diff_cluster(a,o)
            print(f'   {mt:12} aligned {fmt(cluster_stats(a))} | opposed {fmt(cluster_stats(o))} | diff {df["diff"]:+.3f} p={df["p"]:.3f}')
