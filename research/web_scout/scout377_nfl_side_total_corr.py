import pandas as pd, numpy as np
d=pd.read_csv('data/raw/nfl_games.csv',usecols=['season','game_type','result','total','total_line','spread_line','home_moneyline','away_moneyline'])
d=d[(d.game_type=='REG')&d.total.notna()&d.total_line.notna()&d.spread_line.notna()].copy()
# spread_line in nflverse = home expected margin (positive = home favored)
d['fav_home']=d.spread_line>0
d['sp']=d.spread_line.abs()
d['favm']=np.where(d.fav_home,d.result,-d.result)
d['ats']=d.favm-d.sp
d['tr']=d.total-d.total_line
d['era']=np.where(d.season<=2020,'1999-2020','2021-26')
d['sb']=pd.cut(d.sp,[-0.1,2.5,6.5,9.5,40],labels=['0-2.5','3-6.5','7-9.5','10+'])
print('corr(fav ATS resid, total resid) by era x spread bucket')
print(d.groupby(['era','sb'],observed=True).apply(lambda g:pd.Series({'n':len(g),'corr':round(g.ats.corr(g.tr),3)})).to_string())
print('\njoint vs independent for 80%-style legs: favorite wins (ML) AND over (line-11.5) / under (line+12.5)')
for era,g in d[d.sp>=6.5].groupby('era'):
  fw=g.favm>0; ov=g.total>g.total_line-11.5; un=g.total<g.total_line+12.5
  for nm,leg in [('over-11.5',ov),('under+12.5',un)]:
    j=(fw&leg).mean(); ind=fw.mean()*leg.mean()
    print(era,'sp>=6.5 n',len(g),'favwin',round(fw.mean(),4),nm,round(leg.mean(),4),'joint',round(j,4),'indep',round(ind,4),'diff',round(j-ind,4))
print('\nfav covers AND over at main line, sign agreement (no pushes)')
for era,g in d.groupby('era'):
  g=g[(g.ats!=0)&(g.tr!=0)]
  for sb,h in g.groupby('sb',observed=True):
    c=(h.ats>0); o=(h.tr>0)
    print(era,sb,'n',len(h),'P(cover&over)',round((c&o).mean(),4),'indep',round(c.mean()*o.mean(),4),'P(dog cover&under)',round(((~c)&(~o)).mean(),4),'indep',round((1-c.mean())*(1-o.mean()),4))
