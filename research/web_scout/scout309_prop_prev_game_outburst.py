import pandas as pd, numpy as np
# scout #309: does a player's previous-game outburst/dud vs his line predict this game's prop result vs the no-vig price? (exploratory)
F={'nba':['points','rebounds','assists','threes'],'nhl':['sog','points'],'nfl':['receiving_yards','receptions','rushing_yards']}
ds=[]
for sp,ms in F.items():
    for m in ms:
        d=pd.read_pickle(f'data/projection_cache/{sp}_{m}_scored.pkl')[['gid','pid','date','line','actual','y','market_p']].dropna(subset=['y','market_p','line','actual'])
        d['sp']=sp; d['mkt']=m; ds.append(d)
a=pd.concat(ds,ignore_index=True); a['date']=pd.to_datetime(a.date)
a=a.sort_values(['sp','mkt','pid','date']).drop_duplicates(['sp','mkt','pid','gid'])
g=a.groupby(['sp','mkt','pid'])
a['pl']=g.line.shift(); a['pa']=g.actual.shift(); a['pd']=g.date.shift()
gap=(a.date-a.pd).dt.days
a=a[(gap>0)&(gap<=(a.sp.map({'nba':10,'nhl':10,'nfl':16})))].copy()
a['ratio']=(a.pa+0.5)/(a.pl+0.5)
a['z']=(a.pa-a.pl)/np.sqrt(a.pl+1)
a['dl']=a.line-a.pl
a['season']=np.where(a.date.dt.month>=8,a.date.dt.year,a.date.dt.year-1)
def cse(x,col='r'):
    if len(x)<30: return f'n={len(x)}'
    gg=x.groupby('gid')[col].sum(); return f"{x[col].mean():+.4f} (se {np.sqrt((gg**2).sum())/len(x):.4f}, n={len(x)}, g {x.gid.nunique()})"
a['r']=a.y-a.market_p   # over side hit minus no-vig p
zb=pd.cut(a.z,[-99,-1.5,-0.75,0.75,1.5,2.5,99],labels=['dud<=-1.5','-1.5..-0.75','normal','+0.75..1.5','+1.5..2.5','outburst>2.5'])
a['zb']=zb
print('rows',len(a))
for sp in F:
    s=a[a.sp==sp]; print('==',sp,'over-side hit minus p by previous-game z (prev actual - prev line)/sqrt(prev line+1)')
    for k in zb.cat.categories: print('  ',k,cse(s[s.zb==k]))
    print('   line change after outburst>1.5: mean dl',round(s[s.z>1.5].dl.mean(),3),'| after dud<-0.75',round(s[s.z<-0.75].dl.mean(),3))
# per market, extremes
print('== per market: outburst (z>1.5) vs dud (z<-0.75) vs normal')
for (sp,m),s in a.groupby(['sp','mkt']):
    print('  ',sp,m,'| up',cse(s[s.z>1.5]),'| dud',cse(s[s.z<-0.75]),'| normal',cse(s[s.zb=='normal']))
print('== by season (z>1.5 minus normal)')
for (sp,yr),s in a.groupby(['sp','season']):
    print('  ',sp,yr,'up',cse(s[s.z>1.5]),'| normal',cse(s[s.zb=='normal']),'| dud',cse(s[s.z<-0.75]))
# high-p favoured side (the >=0.70 band): favoured side hit minus fav p
a['fp']=np.maximum(a.market_p,1-a.market_p); a['fov']=a.market_p>=0.5
a['fr']=np.where(a.fov,a.y-a.market_p,(1-a.y)-(1-a.market_p))
h=a[a.fp>=0.70]
print('== favoured side >=0.70, hit minus fav p')
for sp in F:
    s=h[h.sp==sp]
    for side,ss in [('fav over',s[s.fov]),('fav under',s[~s.fov])]:
        print('  ',sp,side,'| after up z>1.5',cse(ss[ss.z>1.5],'fr'),'| normal',cse(ss[ss.zb=='normal'],'fr'),'| after dud',cse(ss[ss.z<-0.75],'fr'))
# two-game streak: both previous games over-line by z>0.75
a['pz2']=a.groupby(['sp','mkt','pid']).z.shift()
print('== two straight big overs (z>0.75 both) vs two straight unders (z<-0.75 both)')
for sp in F:
    s=a[a.sp==sp]; print('  ',sp,'2x up',cse(s[(s.z>0.75)&(s.pz2>0.75)]),'| 2x down',cse(s[(s.z<-0.75)&(s.pz2<-0.75)]))

# follow-up: NBA z>2.5 outburst by season and market, and by whether the player's line was low (role players)
n=a[a.sp=='nba']
print('== NBA outburst z>2.5 by season / market / prev line level (minus normal in same cell)')
for yr,s in n.groupby('season'): print('  ',yr,'z>2.5',cse(s[s.z>2.5]),'| normal',cse(s[s.zb=='normal']))
for m,s in n.groupby('mkt'): print('  ',m,'z>2.5',cse(s[s.z>2.5]),'| normal',cse(s[s.zb=='normal']))
for lab,s in [('prev line<=median',n[n.pl<=n.groupby('mkt').pl.transform('median')]),('prev line>median',n[n.pl>n.groupby('mkt').pl.transform('median')])]: print('  ',lab,'z>2.5',cse(s[s.z>2.5]),'| normal',cse(s[s.zb=='normal']))
x=pd.concat([pd.read_pickle(f'data/projection_cache/nba_{m}_scored.pkl')[['gid','pid','starter','opportunity']].assign(mkt=m) for m in F['nba']]).drop_duplicates(['gid','pid','mkt'])
n=n.merge(x,on=['gid','pid','mkt'],how='left')
n['ps']=n.groupby(['mkt','pid']).starter.shift()
print('  starter now',cse(n[(n.z>2.5)&(n.starter==1)]),'| bench now',cse(n[(n.z>2.5)&(n.starter==0)]))
print('  line raised by >= 1 after z>2.5 (mkt pts/reb/ast) ',cse(n[(n.z>2.5)&(n.dl>=1)]),'| line raised <1',cse(n[(n.z>2.5)&(n.dl<1)]))


print('== NBA z>2.5 and line raised <1, by season')
for yr,s in n.groupby('season'): print('  ',yr,'raised<1',cse(s[(s.z>2.5)&(s.dl<1)]),'| raised>=1',cse(s[(s.z>2.5)&(s.dl>=1)]))

