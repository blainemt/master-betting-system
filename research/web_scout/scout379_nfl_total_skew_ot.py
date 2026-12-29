import pandas as pd, numpy as np
from scipy.stats import skew
d=pd.read_csv('data/raw/nfl_games.csv',usecols=['season','game_type','result','total','total_line','spread_line','overtime'])
d=d[(d.game_type=='REG')&d.total.notna()&d.total_line.notna()&d.spread_line.notna()].copy()
d['r']=d.total-d.total_line; d['sp']=d.spread_line.abs()
d['era']=np.where(d.season<=2020,'1999-2020','2021-26')
print('OT rate by era',d.groupby('era').overtime.mean().round(4).to_dict())
d['sb']=pd.cut(d.sp,[-0.1,3,6.5,40],labels=['0-3','3.5-6.5','7+'])
d['tb']=pd.cut(d.total_line,[0,41,46,99],labels=['<=41','41.5-46','>46'])
def s(g):
  out={'n':len(g),'OT%':round(g.overtime.mean(),3),'skew':round(skew(g.r),3),'mean':round(g.r.mean(),2)}
  for c in [10.5,11.5,12.5]:
    o=(g.total>g.total_line-c).mean(); u=(g.total<g.total_line+c).mean()
    out[f'ov{c}']=round(o,3); out[f'un{c}']=round(u,3); out[f'gap{c}']=round(o-u,3)
  return pd.Series(out)
print('\nall vs no-OT'); 
for era,g in d.groupby('era'):
  print(era,'all',s(g).to_dict()); print(era,'noOT',s(g[g.overtime==0]).to_dict())
print('\nby spread bucket'); print(d.groupby(['era','sb'],observed=True).apply(s).to_string())
print('\nby total bucket'); print(d.groupby(['era','tb'],observed=True).apply(s).to_string())
