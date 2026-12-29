# Scout 174 (read-only, exploratory): which book's near-close prop price is sharpest, and when one book disagrees with the rest, who is right?
import pandas as pd, numpy as np
def pw(a,b):
    # vectorized power de-vig via bisection
    lo=np.full(len(a),0.5); hi=np.full(len(a),3.0)
    for _ in range(50):
        m=(lo+hi)/2; f=a**m+b**m-1; lo=np.where(f>0,m,lo); hi=np.where(f>0,hi,m)
    return a**((lo+hi)/2)
for sp in ['nhl','nfl','nba']:
    q=pd.read_pickle(f'/workspace/master-betting/data/engine/quotes_{sp}.pkl')
    q=q[q.line.notna()&q.over_dec.notna()&q.under_dec.notna()&((q.line%1)!=0)].copy()
    q['p']=pw(1/q.over_dec.values,1/q.under_dec.values)
    k=['market','pid','gid','line']
    g=q.groupby(k)
    q['nb']=g.book.transform('nunique'); q=q[q.nb>=3].copy()
    g=q.groupby(k)
    q['loo']=(g.p.transform('sum')-q.p)/(q.nb-1)
    eps=1e-4
    ll=lambda p,y: -(y*np.log(np.clip(p,eps,1-eps))+(1-y)*np.log(np.clip(1-p,eps,1-eps)))
    q['ll_b']=ll(q.p,q.y); q['ll_c']=ll(q.loo,q.y)
    print(f'\n===== {sp.upper()} rows={len(q)} groups={q.groupby(k).ngroups} seasons={sorted(q.season.unique())}')
    t=q.groupby('book').agg(n=('y','size'),ll_book=('ll_b','mean'),ll_rest=('ll_c','mean'),vig=('over_dec',lambda s: np.nan))
    t['vig']=q.assign(v=1/q.over_dec+1/q.under_dec-1).groupby('book').v.mean()
    t['ll_diff_x1000']=1000*(t.ll_book-t.ll_rest)
    se=q.assign(d=q.ll_b-q.ll_c).groupby('book').d.agg(lambda s: 1000*s.std()/np.sqrt(len(s)))
    t['se_x1000']=se
    print('negative ll_diff = book beats leave-one-out consensus of the others')
    print(t[t.n>=500].sort_values('ll_diff_x1000').round(4).to_string())
    # disagreement: book off consensus by >=3pp
    q['dev']=q.p-q.loo
    for th in [0.03,0.05]:
        d=q[q.dev.abs()>=th]
        if len(d)==0: continue
        # who is right? fraction of outcomes on the outlier's side relative to consensus mean
        hit=d.y.mean(); pb=d.p.mean(); pc=d.loo.mean()
        # side-normalized: probability of the side the outlier favors more
        s=np.sign(d.dev); ys=np.where(s>0,d.y,1-d.y); pbs=np.where(s>0,d.p,1-d.p); pcs=np.where(s>0,d.loo,1-d.loo)
        w=pd.Series(ys).mean()
        print(f'|dev|>={th}: n={len(d)} on outlier-favored side: book p={pbs.mean():.4f} rest p={pcs.mean():.4f} hit={w:.4f}  -> share of gap captured by outlier={(w-pcs.mean())/(pbs.mean()-pcs.mean()):.2f}')
        print('   by book (n>=150):', {b:(len(x), round(((np.where(np.sign(x.dev)>0,x.y,1-x.y)).mean()-np.where(np.sign(x.dev)>0,x.loo,1-x.loo).mean())/((np.where(np.sign(x.dev)>0,x.p,1-x.p)).mean()-np.where(np.sign(x.dev)>0,x.loo,1-x.loo).mean()),2)) for b,x in d.groupby('book') if len(x)>=150})
