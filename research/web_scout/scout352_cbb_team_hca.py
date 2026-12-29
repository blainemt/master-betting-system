# scout352: does team-specific CBB home-court advantage persist beyond the closing spread? (after van Bommel, Bornn, Chow-White & Gao arXiv 1909.04817). Read-only, exploratory.
import pandas as pd, numpy as np
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
g=pd.read_parquet('data/cbb/games.parquet'); c=pd.read_parquet('data/cbb/closing_lines.parquet')
c=c.sort_values('priority').drop_duplicates('game_id')
d=g.merge(c[['game_id','home_spread']],on='game_id')
d=d[(d.state=='post') if 'state' in d else True]
d=d.dropna(subset=['home_score','away_score','home_spread'])
d=d[d.neutral==False]
d['resid']=d.home_score-d.away_score+d.home_spread   # >0 home covered
P('non-neutral games with close:',len(d),d.groupby('season').size().to_dict())
# per team-season: home residual (as home) and road residual (as away, sign flipped so >0 = team beat close)
h=d.groupby(['season','home_id']).resid.agg(['mean','count']).rename(columns={'mean':'h','count':'nh'})
a=d.assign(r=-d.resid).groupby(['season','away_id']).r.agg(['mean','count']).rename(columns={'mean':'a','count':'na'})
h.index.names=['season','team']; a.index.names=['season','team']
t=h.join(a,how='inner'); t['hca']=t.h-t.a   # team's home-minus-road ATS edge
t=t[(t.nh>=8)&(t.na>=6)]
P('team-seasons with >=8 home and >=6 road games:',len(t))
# persistence: corr of hca(s-1) with hca(s), and of h(s-1) with h(s)
tt=t.reset_index(); prev=tt.copy(); prev['season']+=1
m=tt.merge(prev,on=['season','team'],suffixes=('','_prev'))
for s in sorted(m.season.unique()):
    x=m[m.season==s]
    P(f'season {s}: n={len(x)} corr(hca_prev,hca)={x.hca_prev.corr(x.hca):+.3f} corr(h_prev,h)={x.h_prev.corr(x.h):+.3f} corr(a_prev,a)={x.a_prev.corr(x.a):+.3f}')
# game-level test: home residual by prior-season team hca tercile (cutoffs from train seasons 2025-2026; 2027 = holdout)
d2=d.merge(prev[['season','team','hca','h']].rename(columns={'team':'home_id','hca':'hca_prev','h':'h_prev'}),on=['season','home_id'])
tr=d2[d2.season<2027]; q=tr.hca_prev.quantile([1/3,2/3]).values
P('tercile cutoffs (train):',np.round(q,2))
for nm,sub in [('TRAIN 2025-26',tr),('HOLDOUT 2027',d2[d2.season==2027])]:
    P('==',nm)
    for lab,f in [('low prior HCA',sub.hca_prev<q[0]),('mid',(sub.hca_prev>=q[0])&(sub.hca_prev<q[1])),('high prior HCA',sub.hca_prev>=q[1])]:
        x=sub[f]; cg=x.groupby('home_id').resid.sum()
        se=np.sqrt((cg**2).sum())/len(x) if len(x) else np.nan
        P(f'  {lab:16s} n={len(x):5d} teams={x.home_id.nunique():4d} home resid {x.resid.mean():+.2f} (team-cl se {se:.2f}) cover {100*(x.resid>0).mean():.1f}%')
    if len(sub)>50:
        b=np.polyfit(sub.hca_prev,sub.resid,1)[0]; P(f'  slope of home resid on prior hca: {b:+.3f}')
open('research/web_scout/scout352_cbb_team_hca.out.txt','w').write('\n'.join(out)+'\n')
