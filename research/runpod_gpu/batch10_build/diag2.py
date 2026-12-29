
import sys, numpy as np, pandas as pd
sys.argv=['x']
exec(open('/root/batch10/run_gpu_batch10.py').read().split('def main(')[0])
import torch
dev=torch.device('cuda')
P=load_panels('/root/batch10/data')
panels={k:add_history_features(v) for k,v in P.items()}
raw, legs, pm, names = load_real('/root/batch10/data')
legs = map_legs_to_players(legs, panels)
s=pd.read_parquet('/root/batch10/smoke_out/scored_prop_legs.parquet')
nb=panels['NBA']
lut={(r.date,str(r.pid)):r for r in nb.itertuples(index=False)}
rows=[]
for r in s[s.sport=='NBA'].itertuples(index=False):
    b=lut.get((r.date,str(r.pid)))
    if b is None: continue
    st=r.stat
    act = (b.pts+b.reb+b.ast) if st=='pra' else getattr(b, st, np.nan)
    rows.append(dict(stat=st, prot=r.protected, thr=r.thr, hit=r.hit, sim=r.p_sim_played, ask=r.ask, actual=act, mins=b.minutes, played=b.played, m10=b.min_mean10, mean_st=getattr(b,'mean_'+st, np.nan) if st!='pra' else np.nan))
d=pd.DataFrame(rows)
d['box_yes']=np.where(d.played==1, (d.actual>=d.thr).astype(float), np.nan)
print(d.groupby(['stat','prot']).agg(n=('hit','size'),hit=('hit','mean'),box_yes=('box_yes','mean'),sim=('sim','mean'),ask=('ask','mean'),thr=('thr','median'),actual=('actual','mean'),mean_st=('mean_st','mean'),mins=('mins','mean'),m10=('m10','mean')).to_string())
print(d[d.box_yes.notna() & d.hit.notna()].assign(agree=lambda x: x.box_yes==x.hit).groupby('prot').agree.mean())
print(nb[nb.src=='nba_box'].groupby('played').minutes.describe().to_string())
