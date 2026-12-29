import pandas as pd, numpy as np
c=pd.read_csv('../round_021/combos_markup.csv')
c['lM']=np.log(c.M); c['nhl']=c.sports.str.contains('KXNHL'); c['nba']=c.sports.str.contains('KXNBA'); c['g3']=c.ngames<=3
c['lpg']=c.n/c.ngames
print(len(c), 'with NHL',c.nhl.sum(),'NHL-only',(c.nhl&~c.nba).sum(),'ast',c.ast.sum(),'<=3 games',c.g3.sum(), 'NHL&<=3g',(c.nhl&c.g3).sum(), 'n>=40 & <=3g',((c.n>=40)&c.g3).sum())
X=np.column_stack([np.ones(len(c)),c.n,c.nhl.astype(float),c.g3.astype(float),c.lpg])
b,res,_,_=np.linalg.lstsq(X,c.lM,rcond=None)
r=c.lM-X@b; s2=(r**2).sum()/(len(c)-X.shape[1]); se=np.sqrt(np.diag(s2*np.linalg.inv(X.T@X)))
for nm,bb,ss in zip(['const','legs','hasNHL','<=3games','legs/game'],b,se): print(f'{nm:10s} {bb:+.4f} se {ss:.4f}')
for nm,g in c.groupby(['nhl','g3']): print('nhl',nm[0],'<=3g',nm[1],'n',len(g),'median M',round(g.M.median(),2),'median legs',g.n.median(),'median legs/game',round(g.lpg.median(),1))
hi=c[c.nhl&c.g3]; print(hi[['date','n','ngames','M','sports']].sort_values('n').tail(12).to_string(index=False))
