"""scout-2026-12-11-343: boundary test of #342 (cross-book prop line skew) on NHL (sog, points) and NFL (rec yds, receptions, rush yds).
Read-only, exploratory. skew = book-weighted mean line minus modal line; thresholds 0.25 (counts) or 2.0 (yards)."""
import pandas as pd, numpy as np, warnings
warnings.filterwarnings('ignore')
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
def se_g(q,col):
    gg=q.groupby('event_id')[col].sum(); return float(np.sqrt(len(gg)*gg.var(ddof=0))/len(q))
for sport,mk in [('nhl',[('sog',0.25),('points',0.25)]),('nfl',[('receptions',0.25),('receiving_yards',2.0),('rushing_yards',2.0)])]:
    rows=[]
    for m,th in mk:
        x=pd.read_pickle(f'data/projection_cache/{sport}_{m}_scored.pkl')
        if 'books' not in x or 'modal' not in x: P(sport,m,'no books/modal cols'); continue
        x['k']=x.event_id.astype(str)+'|'+x.pid.astype(str)
        x['bl']=x.line*x.books
        w=x.groupby('k').agg(bl=('bl','sum'),nb=('books','sum'),nl=('line','nunique'))
        w['wl']=w.bl/w.nb
        md=x[x.modal].drop_duplicates('k').merge(w[['wl','nl']],left_on='k',right_index=True)
        md['skw']=md.wl-md.line; md['rm']=md.y-md.market_p; md['mkt']=m
        md['grp']=np.select([md.nl<=1, md.skw>=th, md.skw<=-th],['one_line','others_higher','others_lower'],'balanced')
        md['season']=np.where(pd.to_datetime(md.date).dt.month>=8,pd.to_datetime(md.date).dt.year,pd.to_datetime(md.date).dt.year-1)
        rows.append(md)
    d=pd.concat(rows)
    P(f'== {sport.upper()} modal-line over y - no-vig p by skew (event-clustered se); dates {d.date.min()} to {d.date.max()}')
    for m in [z for z,_ in mk]+['ALL']:
        q0=d if m=='ALL' else d[d.mkt==m]
        for k in ['one_line','balanced','others_higher','others_lower']:
            q=q0[q0.grp==k]
            if len(q)<40: P(f"  {m:15s} {k:13s} n {len(q)}"); continue
            P(f"  {m:15s} {k:13s} n {len(q):6d} y-mkt {q.rm.mean():+.4f} (se {se_g(q,'rm'):.4f}) skew {q.skw.mean():+.2f} mu-line {(q.mu-q.line).mean():+.2f}")
    for s in sorted(d.season.unique()):
        q=d[d.season==s]; h=q[q.grp=='others_higher']; l=q[q.grp=='others_lower']
        if len(h)>30 and len(l)>30: P(f"  season {s}: higher {h.rm.mean():+.4f} (n {len(h)}) lower {l.rm.mean():+.4f} (n {len(l)}) gap {h.rm.mean()-l.rm.mean():+.4f}")
    hp=d[(d.grp!='one_line')]
    fu=hp[hp.market_p<=0.25]; fo=hp[hp.market_p>=0.75]
    P(f"  high-p rows among skewed/balanced: fav under n {len(fu)}, fav over n {len(fo)}")
    for k in ['others_higher','others_lower']:
        q=fu[fu.grp==k]
        if len(q)>=30: P(f"   fav-under {k}: n {len(q)} under hit - p {((1-q.y)-(1-q.market_p)).mean():+.4f} (se {se_g(q,'rm'):.4f})")
open('research/web_scout/scout343_props_skew_nhl_nfl.out.txt','w').write('\n'.join(out)+'\n')
