# scout330: NFL player props in divisional games (first vs second meeting). Over-side hit minus no-vig p, modal lines,
# consensus across books per player-market-game. 2023-25 (2026 season not on disk). read-only, exploratory.
import pandas as pd, numpy as np
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
DIV=[['BUF','MIA','NE','NYJ'],['BAL','CIN','CLE','PIT'],['HOU','IND','JAX','TEN'],['DEN','KC','LV','LAC'],
     ['DAL','NYG','PHI','WAS'],['CHI','DET','GB','MIN'],['ATL','CAR','NO','TB'],['ARI','LA','SF','SEA']]
dv={t:i for i,ds in enumerate(DIV) for t in ds}; dv.update({'LAR':7,'OAK':3,'SD':3,'STL':7})
q=pd.read_pickle('data/engine/quotes_nfl.pkl'); q=q[q.modal==True]
c=q.groupby(['gid','market','pid','line'],as_index=False).agg(p=('p_over_nv','mean'),y=('y','first'),season=('season','first'),date=('date','first'))
c=c[(c.p>0.05)&(c.p<0.95)]
pt=c.gid.str.split('_',expand=True); c['wk']=pt[1].astype(int); c['away']=pt[2]; c['home']=pt[3]
unk=set(c.away.map(dv).isna()[c.away.map(dv).isna()].index)
c['isdiv']=c.away.map(dv)==c.home.map(dv)
# meeting number within season for divisional pairs
g=c[['gid','season','wk','away','home']].drop_duplicates()
g['pair']=g.apply(lambda r:'-'.join(sorted([r.away,r.home])),axis=1)
g=g.sort_values('wk'); g['meet']=g.groupby(['season','pair']).cumcount()+1
c=c.merge(g[['gid','meet']],on='gid')
c['e']=c.y-c.p
P('unmapped teams:', sorted(set(c.away[c.away.map(dv).isna()])|set(c.home[c.home.map(dv).isna()])))
P(f'legs n={len(c)}, games {c.gid.nunique()}, divisional games {c[c.isdiv].gid.nunique()}')
def rep(x,lbl):
    # game-clustered se
    gm=x.groupby('gid').e.agg(['sum','size']); se=np.sqrt(((gm['sum']-gm['size']*x.e.mean())**2).sum())/len(x)
    P(f'   {lbl:34s} n={len(x):6d} games {x.gid.nunique():4d} over hit-p {x.e.mean():+.4f} (cl se {se:.4f})')
P('== pooled 2023-25')
rep(c[~c.isdiv],'non-divisional'); rep(c[c.isdiv],'divisional'); rep(c[c.isdiv&(c.meet==1)],'  div 1st meeting'); rep(c[c.isdiv&(c.meet==2)],'  div 2nd meeting (rematch)')
P('== by season (div minus non)')
for s in sorted(c.season.unique()):
    x=c[c.season==s]; rep(x[~x.isdiv],f'{s} non-div'); rep(x[x.isdiv],f'{s} div'); rep(x[x.isdiv&(x.meet==2)],f'{s} div rematch')
P('== by market')
for m in sorted(c.market.unique()):
    x=c[c.market==m]; rep(x[~x.isdiv],f'{m} non-div'); rep(x[x.isdiv],f'{m} div'); rep(x[x.isdiv&(x.meet==2)],f'{m} div rematch')
P('== high-p legs (p>=0.70 either side): side hit minus side p')
c['sp']=np.where(c.p>=0.5,c.p,1-c.p); c['sy']=np.where(c.p>=0.5,c.y,1-c.y); h=c[c.sp>=0.70].copy(); h['e']=h.sy-h.sp
rep(h[~h.isdiv],'p>=0.70 non-div'); rep(h[h.isdiv],'p>=0.70 div'); rep(h[h.isdiv&(h.meet==2)],'p>=0.70 div rematch')
open('research/web_scout/scout330_nfl_divisional_props.out.txt','w').write('\n'.join(out)+'\n')
