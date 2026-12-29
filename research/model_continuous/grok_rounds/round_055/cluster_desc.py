import pandas as pd, numpy as np, math
d=pd.read_csv('../round_017/rows_exposed.csv')
d=d[(d.series=='KXNBAPTS')&(d.date<='2026-12-14')&(d.status=='finalized')].drop_duplicates('ticker')
d=d[(d.no_ask>=.80)&(d.no_ask<=.97)&(d.k>=21)].copy()
d['player']=d.ticker.astype(str).str.rsplit('-',n=1).str[0]
rng=np.random.default_rng(55)
nb=0; obs=exp=0; blocks=[]
for dt,g in d.groupby('date'):
    if g.gid.nunique()<4: continue
    g=g.reset_index(drop=True)
    for di in range(200):
        o=rng.permutation(len(g)); seen=set(); ch=[]
        for j in o:
            if g.player.values[j] in seen: continue
            seen.add(g.player.values[j]); ch.append(j)
        ch=np.array(ch); ask=g.no_ask.values[ch]; la=-np.cumsum(np.log(ask))
        idx=np.where(la>=math.log(8))[0]
        if len(idx)==0 or la[idx[0]]>math.log(13): continue
        s=g.iloc[ch[:idx[0]+1]]
        for gid,gg in s.groupby('gid'):
            if len(gg)<2: continue
            nb+=1; a=int(gg.y.all()); e=gg.no_ask.prod(); obs+=a; exp+=e
            blocks.append((gid,len(gg),a,e))
B=pd.DataFrame(blocks,columns=['gid','n','all','e'])
print('multi-leg game blocks',nb,'all-hit obs',obs,'indep exp',round(exp,1),'ratio',round(obs/exp,3))
print(B.groupby('n').agg(blocks=('all','size'),obs=('all','mean'),exp=('e','mean')).round(3))
# game-level unique
U=B.groupby('gid').agg(allr=('all','mean'))
