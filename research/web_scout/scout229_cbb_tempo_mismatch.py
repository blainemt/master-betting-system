# scout229: CBB tempo mismatch vs closing total residual; read-only, exploratory
import pandas as pd, numpy as np
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
cl=pd.read_parquet('data/cbb/closing_lines.parquet'); tt=cl.groupby('game_id',as_index=False).total.median()
g=pd.read_parquet('data/cbb/games.parquet'); g=g[(g.final==True)].copy()
g['t']=pd.to_datetime(g.start_utc,utc=True)
P('tempo non-null share',round(g.tempo.notna().mean(),3))
long=pd.concat([g[['game_id','t','season','home_id','tempo']].rename(columns={'home_id':'tid'}),g[['game_id','t','season','away_id','tempo']].rename(columns={'away_id':'tid'})]).sort_values('t')
long['ptempo']=long.groupby(['tid','season']).tempo.transform(lambda s:s.shift().expanding().mean())
long['pn']=long.groupby(['tid','season']).cumcount()
g=g.merge(long.rename(columns={'tid':'home_id','ptempo':'ht','pn':'hn'})[['game_id','home_id','ht','hn']],on=['game_id','home_id']).merge(long.rename(columns={'tid':'away_id','ptempo':'atp','pn':'an'})[['game_id','away_id','atp','an']],on=['game_id','away_id'])
d=g.merge(tt,on='game_id').dropna(subset=['total','ht','atp']); d=d[(d.hn>=5)&(d.an>=5)].copy()
d['res']=d.home_score+d.away_score-d.total
d['mis']=(d.ht-d.atp).abs(); d['avg']=(d.ht+d.atp)/2
P('games with both teams >=5 prior',len(d),'mismatch quantiles',d.mis.quantile([.33,.67,.9]).round(2).to_dict())
d['mb']=pd.qcut(d.mis,[0,.33,.67,.9,1],labels=['low','mid','high','top10%'])
for b,x in d.groupby('mb',observed=True):
    P(f'  mismatch {b}: n={len(x)} total resid {x.res.mean():+.2f} (se {x.res.std()/np.sqrt(len(x)):.2f}) sd {x.res.std():.2f} under% {(x.res<0).mean()*100:.1f} | by season '+', '.join(f'{s}:{xs.res.mean():+.2f}(n={len(xs)})' for s,xs in x.groupby('season')))
    P(f'     over-15 {(x.res>-15).mean()*100:.1f}% under+15 {(x.res<15).mean()*100:.1f}%')
# control for avg tempo: OLS res ~ mis + avg
X=np.column_stack([np.ones(len(d)),d.mis,d.avg-d.avg.mean()]); b=np.linalg.lstsq(X,d.res,rcond=None)[0]
e=d.res-X@b; se=np.sqrt(np.diag(np.linalg.inv(X.T@X))*e.var())
P(f'  OLS res = {b[0]:+.2f} + {b[1]:+.3f}*mismatch (se {se[1]:.3f}) + {b[2]:+.3f}*avg_tempo_centered (se {se[2]:.3f})')
for s,x in d.groupby('season'):
    X=np.column_stack([np.ones(len(x)),x.mis,x.avg-d.avg.mean()]); bb=np.linalg.lstsq(X,x.res,rcond=None)[0]; P(f'    {s}: mismatch coef {bb[1]:+.3f}, avg coef {bb[2]:+.3f}, n={len(x)}')
open('research/web_scout/scout229_cbb_tempo_mismatch.out.txt','w').write('\n'.join(out)+'\n')
