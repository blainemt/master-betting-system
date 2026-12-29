import pandas as pd, numpy as np
from math import erf, sqrt
d=pd.read_csv('data/raw/nfl_games.csv',usecols=['season','game_type','total','total_line','result'])
d=d[(d.game_type=='REG')&d.total.notna()&d.total_line.notna()].copy()
d['r']=d.total-d.total_line
d['era']=np.where(d.season<=2020,'2006-20','2021-26')
Phi=lambda z:0.5*(1+np.vectorize(erf)(z/sqrt(2)))
print('n by era',d.groupby('era').size().to_dict())
print('resid mean/sd by era'); print(d.groupby('era').r.agg(['mean','std','count']).round(3))
d['lb']=pd.cut(d.total_line,[0,40,43.5,47,99],labels=['<=40','40.5-43.5','44-47','>47'])
print('resid sd by era x line bucket'); print(d.groupby(['era','lb'],observed=True).r.agg(['mean','std','count']).round(2))
tr=d[d.era=='2006-20']; te=d[d.era=='2021-26']
sd0=tr.r.std()
b,a=np.polyfit(tr.total_line,np.abs(tr.r-tr.r.mean()),1)
k=np.sqrt(np.pi/2)
print('const sd train %.3f; MAD-fit sd = %.3f*(%.4f + %.5f*line)'%(sd0,k,a,b))
def legs(df):
  out=[]
  for c in np.arange(5.5,16,1.0):
    for side in ['over','under']:
      if side=='over': hit=(df.total>df.total_line-c); z=c
      else: hit=(df.total<df.total_line+c); z=c
      out.append(pd.DataFrame({'c':c,'side':side,'line':df.total_line.values,'hit':hit.values.astype(float),'z':z}))
  return pd.concat(out)
for name,df in [('2006-20',tr),('2021-26',te)]:
  L=legs(df)
  L['p_const']=Phi(L.z/sd0)
  sdl=k*(a+b*L.line); L['p_lin']=Phi(L.z/sdl)
  print('\n==',name)
  g=L.groupby(['side','c']).agg(hit=('hit','mean'),p_const=('p_const','mean'),n=('hit','size')).round(3)
  print(g.to_string())
  band=L[(L.p_const>=0.78)&(L.p_const<=0.90)]
  for lb,sub in band.groupby(pd.cut(band.line,[0,40,43.5,47,99]),observed=True):
    print('band0.78-0.90 line',lb,'n',len(sub),'hit',round(sub.hit.mean(),4),'p_const',round(sub.p_const.mean(),4),'p_lin',round(sub.p_lin.mean(),4))
  for col in ['p_const','p_lin']:
    p=L[col].clip(1e-4,1-1e-4); print(col,'brier',round(((p-L.hit)**2).mean(),5),'logloss',round(-(L.hit*np.log(p)+(1-L.hit)*np.log(1-p)).mean(),5))

print('\n== shape check')
from scipy.stats import skew
for name,df in [('2006-20',tr),('2021-26',te)]:
  r=df.r; np_=(r!=0)
  print(name,'mean %.3f median %.2f skew %.3f P(over|no push) %.4f n %d'%(r.mean(),r.median(),skew(r),(r[np_]>0).mean(),np_.sum()))
  for c in [10.5,11.5,12.5,13.5]:
    print('  c',c,'over',round((df.total>df.total_line-c).mean(),4),'under',round((df.total<df.total_line+c).mean(),4),
      'shifted-normal(mu=train mean) over',round(float(Phi((c+tr.r.mean())/sd0)),4),'under',round(float(Phi((c-tr.r.mean())/sd0)),4),
      'train-empirical over',round(float((tr.r>-c).mean()),4),'under',round(float((tr.r<c).mean()),4))
  print('  by season mean resid',df.groupby('season').r.mean().round(2).to_dict())

