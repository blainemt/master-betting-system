# Scout 173 (read-only, exploratory): are high-probability NHL player-prop sides calibrated at the near-close no-vig price?
import pandas as pd, numpy as np
q=pd.read_pickle('/workspace/master-betting/data/engine/quotes_nhl.pkl')
print('rows',len(q),'markets',q.market.value_counts().to_dict(),'seasons',q.season.value_counts().sort_index().to_dict())
q=q[q.line.notna()&q.p_over_nv.notna()]
k=['market','pid','gid','line']
c=q.groupby(k).agg(p=('p_over_nv','mean'),y=('y','first'),actual=('actual','first'),season=('season','first'),nb=('book','nunique'),
  ov=('over_dec','median'),un=('under_dec','median')).reset_index()
# pushes impossible on .5 lines; keep half lines
c=c[(c.line%1)!=0]
rows=[]
for side in ['over','under']:
    d=c.copy()
    d['ps']=d.p if side=='over' else 1-d.p
    d['ys']=d.y if side=='over' else 1-d.y
    d['side']=side
    rows.append(d)
s=pd.concat(rows)
bins=[0.70,0.75,0.80,0.85,0.90,0.95,1.0]
s=s[s.ps>=0.70]
s['bin']=pd.cut(s.ps,bins,right=False)
def wil(k,n,z=1.96):
    if n==0: return (np.nan,np.nan)
    p=k/n; den=1+z*z/n; ce=(p+z*z/(2*n))/den; h=z*np.sqrt(p*(1-p)/n+z*z/(4*n*n))/den
    return ce-h,ce+h
def tab(df,by):
    out=[]
    for key,g in df.groupby(by,observed=True):
        n=len(g); k=g.ys.sum(); lo,hi=wil(k,n)
        out.append(dict(key=key,n=n,mean_p=round(g.ps.mean(),4),hit=round(k/n,4),gap_pp=round(100*(k/n-g.ps.mean()),2),ci=f"{lo:.3f}-{hi:.3f}"))
    return pd.DataFrame(out).to_string(index=False)
print('\n== all markets, by side x bin'); print(tab(s,['side','bin']))
print('\n== by market x side (p>=0.80)'); print(tab(s[s.ps>=0.80],['market','side','line']))
print('\n== by season x side (p>=0.80)'); print(tab(s[s.ps>=0.80],['season','side']))
print('\n== books>=3 only, p>=0.80, side'); print(tab(s[(s.ps>=0.80)&(s.nb>=3)],['side','bin']))
