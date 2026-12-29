# Scout 175 (read-only, exploratory): when books hang different lines on the same player-game, is the price change per point of line (book slope) the same as the realized hit-rate change (outcome slope)?
import pandas as pd, numpy as np
def pw(a,b):
    lo=np.full(len(a),0.5); hi=np.full(len(a),3.0)
    for _ in range(50):
        m=(lo+hi)/2; f=a**m+b**m-1; lo=np.where(f>0,m,lo); hi=np.where(f>0,hi,m)
    return a**((lo+hi)/2)
for sp in ['nba','nfl']:
    q=pd.read_pickle(f'/workspace/master-betting/data/engine/quotes_{sp}.pkl')
    q=q[q.line.notna()&q.over_dec.notna()&q.under_dec.notna()&((q.line%1)!=0)].copy()
    q['p']=pw(1/q.over_dec.values,1/q.under_dec.values)
    c=q.groupby(['market','pid','gid','line','modal']).agg(p=('p','mean'),actual=('actual','first'),season=('season','first')).reset_index()
    m=c[c.modal].rename(columns={'line':'Lm','p':'pm'})[['market','pid','gid','Lm','pm','actual','season']]
    o=c[~c.modal].rename(columns={'line':'Lo','p':'po'})[['market','pid','gid','Lo','po']]
    j=m.merge(o,on=['market','pid','gid'])
    j['d']=j.Lo-j.Lm; j=j[j.d!=0]
    j['ym']=(j.actual>j.Lm).astype(int); j['yo']=(j.actual>j.Lo).astype(int)
    print(f'\n===== {sp.upper()} pairs={len(j)}')
    rows=[]
    for (mk,d),g in j.groupby(['market','d']):
        if len(g)<150: continue
        bs=(g.po-g.pm).mean(); rs=(g.yo-g.ym).mean(); se=(g.yo-g.ym).std()/np.sqrt(len(g))
        rows.append(dict(market=mk,line_gap=d,n=len(g),book_dp=round(bs,4),real_dp=round(rs,4),se=round(se,4),ratio=round(rs/bs,2) if bs!=0 else np.nan,
                         po=round(g.po.mean(),4),hit_o=round(g.yo.mean(),4),pm=round(g.pm.mean(),4),hit_m=round(g.ym.mean(),4)))
    print(pd.DataFrame(rows).to_string(index=False))
    # pooled per market, per point of line
    j['bs']=(j.po-j.pm)/j.d; j['rs']=(j.yo-j.ym)/j.d
    print(j.groupby('market').apply(lambda g: pd.Series(dict(n=len(g),book_dp_per_pt=round(g.bs.mean(),4),real_dp_per_pt=round(g.rs.mean(),4),se=round(g.rs.std()/np.sqrt(len(g)),4)))).to_string())
