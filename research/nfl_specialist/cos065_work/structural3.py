import pandas as pd, numpy as np
P=pd.read_pickle('/tmp/cos065_panel2.pkl')
S=P[(P.prior_gp>=3)&P.played].copy()
S['indoor']=S.roof.isin(['dome','closed'])
S['wx']=np.where(S.indoor,'indoor',np.where(S.wind>=15,'outdoor wind>=15',np.where(S.wind.notna(),'outdoor wind<15','outdoor wind n/a')))
print('wind coverage outdoor:', S[~S.indoor].wind.notna().mean().round(3))
for pos,col,lc in [('QB','passing_yards','l_passing_yards'),('WR','receiving_yards','l_receiving_yards'),('TE','receiving_yards','l_receiving_yards'),('RB','rushing_yards','l_rushing_yards')]:
    X=S[(S.position==pos)&(S.l3_snap>=0.5)]
    for b,gg in X.groupby('wx'):
        print(pos,b,'n',len(gg),f'{col} mean {gg[col].mean():.1f} vs prior {gg[lc].mean():.1f}', 'below prior avg', f'{(gg[col]<gg[lc]).mean():.1%}', 'under 75% of prior avg', f'{(gg[col]<0.75*gg[lc]).mean():.1%}')
# discrete
print('\nDiscrete low-count floors (players with prior_gp>=3, played):')
for pos in ['WR','TE','RB']:
    X=S[S.position==pos]
    for lo,hi in [(1,2),(2,3),(3,4.5),(4.5,6),(6,99)]:
        gg=X[(X.l_targets>=lo)&(X.l_targets<hi)]
        if len(gg)==0: continue
        print(pos,f'prior tgt/g [{lo},{hi})','n',len(gg),'0 rec',f'{(gg.receptions==0).mean():.1%}','<=1 rec',f'{(gg.receptions<=1).mean():.1%}','<=2 rec',f'{(gg.receptions<=2).mean():.1%}')
X=S[S.position.isin(['RB','WR','TE','QB'])].copy()
X['td1']=(X.tds>=1)
X['tdb']=pd.cut(X.l_tds,[-0.01,0.1,0.25,0.5,0.8,5],labels=['<=0.10','0.10-0.25','0.25-0.50','0.50-0.80','>0.80'])
for (pos,b),gg in X.groupby(['position','tdb'],observed=True):
    print('TD',pos,b,'n',len(gg),'no TD',f'{(~gg.td1).mean():.1%}','scored TD',f'{gg.td1.mean():.1%}', 'mean prior TD/g', f'{gg.l_tds.mean():.2f}')
RB=S[S.position=='RB']
for lo,hi in [(0,5),(5,10),(10,15),(15,99)]:
    gg=RB[(RB.l_carries>=lo)&(RB.l_carries<hi)]
    print('RB',f'prior carries/g [{lo},{hi})','n',len(gg),'rush<10',f'{(gg.rushing_yards<10).mean():.1%}','rush<25',f'{(gg.rushing_yards<25).mean():.1%}','0 carries',f'{(gg.carries==0).mean():.1%}')
