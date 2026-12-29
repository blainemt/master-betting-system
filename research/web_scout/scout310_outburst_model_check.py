import pandas as pd, numpy as np
# scout #310: follow-up to #309 - does the projection model (nb/poisson/empirical p_over in projection_cache) already carry the post-outburst over lift?
M=['points','rebounds','assists','threes']
ds=[]
for m in M:
    d=pd.read_pickle(f'data/projection_cache/nba_{m}_scored.pkl')[['gid','pid','date','line','actual','y','market_p','mu','nb','poisson','empirical']].dropna(subset=['y','market_p','line','actual','nb'])
    d['mkt']=m; ds.append(d)
a=pd.concat(ds,ignore_index=True); a['date']=pd.to_datetime(a.date)
a=a.sort_values(['mkt','pid','date']).drop_duplicates(['mkt','pid','gid'])
print('nb range',a.nb.min(),a.nb.max(),'corr nb vs market_p',round(a[['nb','market_p']].corr().iloc[0,1],3))
g=a.groupby(['mkt','pid'])
a['pl']=g.line.shift(); a['pa']=g.actual.shift(); a['pd']=g.date.shift()
gap=(a.date-a.pd).dt.days; a=a[(gap>0)&(gap<=10)].copy()
a['z']=(a.pa-a.pl)/np.sqrt(a.pl+1); a['dl']=a.line-a.pl
a['season']=np.where(a.date.dt.month>=8,a.date.dt.year,a.date.dt.year-1)
def cse(x,col):
    if len(x)<30: return f'n={len(x)}'
    r=x.y-x[col]; gg=x.assign(r=r).groupby('gid').r.sum(); return f"{r.mean():+.4f} (se {np.sqrt((gg**2).sum())/len(x):.4f}, n={len(x)})"
cuts={'normal |z|<0.75':a[a.z.abs()<0.75],'z>2.5':a[a.z>2.5],'z>2.5 & dl<1':a[(a.z>2.5)&(a.dl<1)],'z>2.5 & dl>=1':a[(a.z>2.5)&(a.dl>=1)],'z>2.5 & dl<1 no threes':a[(a.z>2.5)&(a.dl<1)&(a.mkt!='threes')]}
for col in ['market_p','nb','poisson','empirical']:
    print('==',col,'(hit minus p_over)')
    for k,s in cuts.items(): print('  ',k,cse(s,col))
s=cuts['z>2.5 & dl<1 no threes']; n=cuts['normal |z|<0.75']
print('model minus market p_over: cut',round((s.nb-s.market_p).mean(),4),'| normal',round((n.nb-n.market_p).mean(),4))
print('mu - line: cut',round((s.mu-s.line).mean(),3),'| normal',round((n.mu-n.line).mean(),3))
for yr,ss in s.groupby('season'): print('  season',yr,'nb',cse(ss,'nb'),'| market',cse(ss,'market_p'))
# high-p model legs: model says p_over>=0.70 or <=0.30 in the cut
for lab,ss in [('nb>=0.70 over',s[s.nb>=0.70]),('nb<=0.30 (under fav)',s[s.nb<=0.30])]: print('  ',lab,cse(ss,'nb'))

print('== baseline: nb>=0.70 over legs in normal |z|<0.75 and all rows')
print('  normal nb>=0.70',cse(n[n.nb>=0.70],'nb'),'| all z>2.5 nb>=0.70',cse(a[(a.z>2.5)&(a.nb>=0.70)],'nb'),'| all rows nb>=0.70',cse(a[a.nb>=0.70],'nb'))
print('  normal nb>=0.80',cse(n[n.nb>=0.80],'nb'),'| all z>2.5 nb>=0.80',cse(a[(a.z>2.5)&(a.nb>=0.80)],'nb'))

