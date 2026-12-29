# scout259: CBB totals at the book close: (a) does over/under juice at the posted total predict the total residual?
# (b) does cross-book disagreement on the total (and spread) predict a wider residual sd (fatter tails for cushion legs)? read-only, exploratory
import pandas as pd, numpy as np
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
imp=lambda o: np.where(o<0,-o/(-o+100),100/(o+100))
ab=pd.read_parquet('data/cbb/closing_all_books.parquet')
P('phases',ab.phase.value_counts().to_dict())
g=pd.read_parquet('data/cbb/games.parquet'); g=g[g.final==True][['game_id','home_score','away_score']]
# (a) juice on the single close line per game
cl=pd.read_parquet('data/cbb/closing_lines.parquet').dropna(subset=['total','over_odds','under_odds']).sort_values('priority').drop_duplicates('game_id')
d=cl.merge(g,on='game_id'); d=d[(d.over_odds.abs()>=100)&(d.under_odds.abs()>=100)]
po,pu=imp(d.over_odds.values),imp(d.under_odds.values); d['pov']=po/(po+pu)
d['tr']=d.home_score+d.away_score-d.total
P('(a) games',len(d),'| pov sd',round(d.pov.std(),4))
for name,x in (('train <=2025',d[d.season<=2025]),('holdout 2026+',d[d.season>=2026])):
    P(f'== {name} n={len(x)}')
    for lbl,m in (('over juiced (pov>=0.52)',x.pov>=0.52),('balanced (0.48-0.52)',(x.pov>0.48)&(x.pov<0.52)),('under juiced (pov<=0.48)',x.pov<=0.48)):
        y=x[m]; nz=y[y.tr!=0]
        if len(y)<50: P(f'  {lbl:26s} n={len(y)} (too few)'); continue
        P(f'  {lbl:26s} n={len(y):5d} mean total resid {y.tr.mean():+5.2f} (se {y.tr.std()/np.sqrt(len(y)):.2f}) over% {100*(nz.tr>0).mean():5.1f} | under total+12 holds {100*(y.tr<12).mean():5.1f}% over total-12 holds {100*(y.tr>-12).mean():5.1f}%')
    P(f'  slope total resid on (pov-0.5): {np.polyfit(x.pov-0.5,x.tr,1)[0]:+.1f} pts per unit prob')
# (b) cross-book dispersion
a=ab.dropna(subset=['total','home_spread'])
a=a[a.phase.astype(str).str.contains('close',case=False)]
s=a.groupby('game_id').agg(nb=('book','nunique'),tsd=('total','std'),trng=('total',lambda v:v.max()-v.min()),tmed=('total','median'),ssd=('home_spread','std'),srng=('home_spread',lambda v:v.max()-v.min()),smed=('home_spread','median'),season=('season','first')).reset_index()
s=s[s.nb>=4].merge(g,on='game_id')
s['tr']=s.home_score+s.away_score-s.tmed; s['mr']=s.home_score-s.away_score+s.smed
P('(b) games with >=4 close books:',len(s),'seasons',sorted(s.season.unique().tolist()),'| total range p50/p90',s.trng.quantile([.5,.9]).round(2).tolist(),'| spread range p50/p90',s.srng.quantile([.5,.9]).round(2).tolist())
for name,x in (('train <=2025',s[s.season<=2025]),('holdout 2026+',s[s.season>=2026])):
    if len(x)<200: P(f'== {name} n={len(x)} (too few)'); continue
    P(f'== {name} n={len(x)}')
    for lbl,m in (('total books agree (range<=0.5)',x.trng<=0.5),('total range 1-1.5',(x.trng>0.5)&(x.trng<=1.5)),('total range >=2',x.trng>=2)):
        y=x[m]
        if len(y)<50: P(f'  {lbl:32s} n={len(y)} (too few)'); continue
        P(f'  {lbl:32s} n={len(y):5d} total resid mean {y.tr.mean():+5.2f} sd {y.tr.std():5.2f} | |resid|<12 {100*(y.tr.abs()<12).mean():5.1f}%')
    for lbl,m in (('spread books agree (range<=0.5)',x.srng<=0.5),('spread range 1-1.5',(x.srng>0.5)&(x.srng<=1.5)),('spread range >=2',x.srng>=2)):
        y=x[m]
        if len(y)<50: P(f'  {lbl:32s} n={len(y)} (too few)'); continue
        P(f'  {lbl:32s} n={len(y):5d} margin resid sd {y.mr.std():5.2f} | |resid|<8 {100*(y.mr.abs()<8).mean():5.1f}%')
open('research/web_scout/scout259_cbb_total_juice_dispersion.out.txt','w').write('\n'.join(out)+'\n')
# (c) follow-up: juice in finer bins (train/holdout), and dispersion controlled for total level and split by season half
d2=d.copy()
for name,x in (('train <=2025',d2[d2.season<=2025]),('holdout 2026+',d2[d2.season>=2026])):
    P(f'(c) juice bins {name}:',x.groupby(pd.cut(x.pov,[0,0.49,0.499,0.501,0.51,1]),observed=True).tr.agg(['size','mean','std']).round(2).to_dict('index'))
gd=pd.read_parquet('data/cbb/games.parquet')[['game_id','start_utc']]
s2=s.merge(gd,on='game_id'); s2['late']=pd.to_datetime(s2.start_utc,utc=True).dt.month.isin([1,2,3,4])
s2['tb']=pd.qcut(s2.tmed,3,labels=['low total','mid total','high total'])
s2['agree']=np.where(s2.trng<=0.5,'agree<=0.5',np.where(s2.trng>=2,'range>=2','range1-1.5'))
P('(c) total resid sd by total tercile x book agreement (2024 season only):')
P(s2.groupby(['tb','agree'],observed=True).tr.agg(['size','std']).round(2).to_string())
P('(c) by season half (Nov-Dec vs Jan-Apr):')
P(s2.groupby(['late','agree'],observed=True).tr.agg(['size','std',lambda v:(100*(v<12)).mean(),lambda v:(100*(v>-12)).mean()]).round(2).rename(columns={'<lambda_0>':'under+12 holds %','<lambda_1>':'over-12 holds %'}).to_string())
