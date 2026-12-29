# Scout 189: read-only. Does cross-book DISAGREEMENT about a player's points line predict kalshi_alt NB alt-floor overconfidence?
# Same setup as scout188 (artifact NB fit 2023-24, modal near-close line, alts 1-12 below main, legs p>=0.80, 2024+2025 seasons).
import json, pandas as pd, numpy as np
exec(open('research/web_scout/scout183_real_mainline_alt.py').read().split("tr=d[")[0])
qa=pd.read_pickle('data/engine/quotes_nba.pkl'); qa=qa[qa.market=='player_points']
dis=qa.groupby(['gid','pid']).agg(nlines=('line','nunique'),lrange=('line',lambda s: s.max()-s.min())).reset_index()
qm=qa[qa.modal]; psd=qm.groupby(['gid','pid']).p_over_nv.std().rename('psd').reset_index()
d=d.merge(dis,on=['gid','pid'],how='left').merge(psd,on=['gid','pid'],how='left')
P=json.load(open('models/lab/artifacts/kalshi_alt_dispersion.json'))['parameters']
art={k.split('|')[-1]:v['dispersion'] for k,v in P.items() if k.startswith('nba|PROP:player_points|')}
def rart(l): lo=int(l//10*10); return art.get(f'{lo}:{lo+10}')
t0=d[d.season>=2024].copy(); t0['r']=t0.line.map(rart); t0=t0[t0.r.notna()]
t0['mu']=[solve_mu(l,p,r) for l,p,r in zip(t0.line,t0.p,t0.r)]; t0=t0[t0.mu.notna()]
out=[]
for off in range(1,13):
    t=t0.copy(); t['thr']=np.floor(t.line)+1-off; t=t[t.thr>=1]; t['pm']=sf(t.thr.values,t.mu.values,t.r.values); t['y']=(t.actual>=t.thr).astype(int); out.append(t)
a=pd.concat(out); a=a[(a.pm>=0.80)&(a.pm<0.999)].copy()
a['g']=np.where(a.line<15,'role','star')
a['lr']=np.where(a.lrange>=2,'range2+',np.where(a.lrange>=1,'range1','agree'))
a['books']=np.where(a.nb>=4,'4+','1-3')
a['psdb']=pd.qcut(a.psd.fillna(-1).rank(method='first'),3,labels=['psd_lo','psd_mid','psd_hi'])
def tab(x,keys):
    rows=[]
    for k,gr in x.groupby(keys,observed=True):
        gg=gr.groupby('gid').apply(lambda z: pd.Series(dict(e=(z.y-z.pm).sum(),n=len(z))))
        gap=gg.e.sum()/gg.n.sum(); G=len(gg)
        se=np.sqrt(((gg.e-gap*gg.n)**2).sum())/gg.n.sum()*np.sqrt(G/(G-1)) if G>1 else np.nan
        rows.append(dict(key=k,n=len(gr),games=G,p=round(gr.pm.mean(),4),hit=round(gr.y.mean(),4),gap=round(gap,4),se=round(se,4)))
    return pd.DataFrame(rows).to_string(index=False)
print('line range share',a.drop_duplicates(['gid','pid']).lr.value_counts(normalize=True).round(3).to_dict())
print('\n== line range (max-min across books) x group'); print(tab(a,['lr','g']))
print('\n== line range x group by season'); print(tab(a,['season','lr','g']))
print('\n== line range x group, books 4+ only'); print(tab(a[a.books=='4+'],['lr','g']))
print('\n== modal-line price sd tercile x group'); print(tab(a,['psdb','g']))
