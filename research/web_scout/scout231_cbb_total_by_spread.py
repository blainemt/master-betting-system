# scout231: CBB total-residual sd/mean by conference vs non-con and |spread| (total cushions); read-only, exploratory
import pandas as pd, numpy as np
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
cl=pd.read_parquet('data/cbb/closing_lines.parquet')
agg=cl.groupby('game_id',as_index=False).agg(home_spread=('home_spread','median'),total=('total','median'))
g=pd.read_parquet('data/cbb/games.parquet'); g=g[g.final==True]
d=g.merge(agg,on='game_id').dropna(subset=['home_spread','total'])
d['t']=(d.home_score+d.away_score)-d.total
d['conf']=(d.home_conference==d.away_conference)&d.home_conference.notna()
d['neu']=d.neutral.fillna(False).astype(bool)
d['grp']=np.where(d.conf,'conference',np.where(d.neu,'noncon-neutral','noncon-home'))
d['sb']=pd.cut(d.home_spread.abs(),[-0.1,5,10,15,20,60],labels=['0-5','5-10','10-15','15-20','20+'])
P('games',len(d),'pooled total-resid sd',round(d.t.std(),2),'mean',round(d.t.mean(),2))
for per,x0 in [('all',d),('holdout 2026-27',d[d.season>=2026])]:
    P('== '+per)
    for (gname,b),x in x0.groupby(['grp','sb'],observed=True):
        if len(x)<80: continue
        P(f'  {gname} |sp| {b} n={len(x)} sd {x.t.std():.2f} mean {x.t.mean():+.2f} (se {x.t.std()/np.sqrt(len(x)):.2f}) over(t-15) {(x.t>-15).mean()*100:.1f}% under(t+15) {(x.t<15).mean()*100:.1f}%')
tr=d[d.season<=2025]
fit=np.polyfit(tr.home_spread.abs(),tr.t,1); P(f'train mean total-resid = {fit[1]:+.2f} + {fit[0]:+.3f}*|spread|')
for s,x in d.groupby('season'):
    f=np.polyfit(x.home_spread.abs(),x.t,1); P(f'  season {s} n={len(x)} slope {f[0]:+.3f} int {f[1]:+.2f}')
open('research/web_scout/scout231_cbb_total_by_spread.out.txt','w').write('\n'.join(out)+'\n')
