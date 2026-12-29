import pandas as pd, numpy as np, math
d=pd.read_csv('../round_017/rows_exposed.csv')
d=d[(d.series=='KXNBAPTS')&(d.date<='2026-12-14')&(d.status=='finalized')].drop_duplicates('ticker')
d=d[(d.no_ask>=.80)&(d.no_ask<=.97)&(d.k>=21)].copy()
d['player']=d.ticker.astype(str).str.rsplit('-',n=1).str[0]
rate=d.assign(b=1-d.y).groupby('player').b.mean()
rng=np.random.default_rng(55)
rows=[]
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
        emp=float(np.prod(1-s.player.map(rate).values))
        rows.append((dt,int(s.y.all()),float(s.no_ask.prod()),emp, int((s.y==0).sum())))
R=pd.DataFrame(rows,columns=['date','hit','prod','emp','busts'])
print(len(R), R[['hit','prod','emp']].mean().round(4))
print(R.busts.value_counts(normalize=True).sort_index().round(3).to_dict())
lam=(1-R['prod']).mean()*0+ ( -np.log(R['prod'])).mean()
print('mean -log prod', round(lam,3))
