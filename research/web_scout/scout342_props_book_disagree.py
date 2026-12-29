"""scout-2026-12-11-342: NBA props cross-book line disagreement. When off-modal books post a higher (lower) line than the modal line,
does the modal-line over beat (miss) its no-vig price? Read-only, exploratory. Files: data/projection_cache/nba_{points,rebounds,assists,threes}_scored.pkl"""
import pandas as pd, numpy as np
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
def se_g(q,col):
    gg=q.groupby('event_id')[col].sum(); return float(np.sqrt(len(gg)*gg.var(ddof=0))/len(q))
allm=[]
for m in ['points','rebounds','assists','threes']:
    x=pd.read_pickle(f'data/projection_cache/nba_{m}_scored.pkl')
    x['k']=x.event_id.astype(str)+'|'+x.pid.astype(str)
    w=x.groupby('k').apply(lambda g: pd.Series({'wl':np.average(g.line,weights=g.books),'nl':g.line.nunique(),'rng':g.line.max()-g.line.min(),'nb':g.books.sum()}))
    md=x[x.modal].drop_duplicates('k').merge(w,left_on='k',right_index=True)
    md['skw']=md.wl-md.line; md['rm']=md.y-md.market_p; md['mkt']=m
    md['season']=np.where(pd.to_datetime(md.date).dt.month>=9,pd.to_datetime(md.date).dt.year,pd.to_datetime(md.date).dt.year-1)
    allm.append(md)
d=pd.concat(allm)
d['grp']=np.select([d.nl<=1, d['skw']>=0.25, d['skw']<=-0.25],['one_line','others_higher','others_lower'],'balanced')
P('A. modal-line over: y - no-vig p by cross-book skew (event-clustered se), NBA 2023-26')
for m in ['points','rebounds','assists','threes','ALL']:
    q0=d if m=='ALL' else d[d.mkt==m]
    for k in ['one_line','balanced','others_higher','others_lower']:
        q=q0[q0.grp==k]
        if len(q)<50: continue
        P(f"  {m:8s} {k:13s} n {len(q):6d} y-mkt {q.rm.mean():+.4f} (se {se_g(q,'rm'):.4f}) mean skew {q['skw'].mean():+.2f} mu-line {(q.mu-q.line).mean():+.2f}")
P('B. ALL markets by season: others_higher minus others_lower gap')
for s in sorted(d.season.unique()):
    q=d[d.season==s]; h=q[q.grp=='others_higher']; l=q[q.grp=='others_lower']
    if len(h)>30 and len(l)>30: P(f"  {s}: higher {h.rm.mean():+.4f} (n {len(h)}) lower {l.rm.mean():+.4f} (n {len(l)}) gap {h.rm.mean()-l.rm.mean():+.4f}")
P('C. high-p region: modal over/under side with no-vig p>=0.70 for the chosen side')
d['p_side_over']=d.market_p
for k in ['others_higher','others_lower']:
    q=d[d.grp==k]
    ov=q[q.market_p>=0.70]; un=q[q.market_p<=0.30]
    P(f"  {k}: fav over n {len(ov)} hit-p {(ov.y-ov.market_p).mean() if len(ov) else float('nan'):+.4f} | fav under n {len(un)} hit-p {((1-un.y)-(1-un.market_p)).mean() if len(un) else float('nan'):+.4f}")
P('D. by |skew| size (ALL): direction-signed y-mkt (positive = moved toward the off-modal books)')
d['sgn']=np.sign(d['skw']); d['dirm']=d.rm*d.sgn
for lo,hi in [(0.25,0.5),(0.5,1.0),(1.0,99)]:
    q=d[(d['skw'].abs()>=lo)&(d['skw'].abs()<hi)]
    P(f"  |skew| {lo}-{hi}: n {len(q)} signed y-mkt {q.dirm.mean():+.4f} (se {se_g(q,'dirm'):.4f})")
open('research/web_scout/scout342_props_book_disagree.out.txt','w').write('\n'.join(out)+'\n')
