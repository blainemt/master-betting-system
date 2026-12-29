"""scout-2026-12-11-345: does the number of books posting a player prop (coverage breadth, an attention proxy) predict over/under bias vs the no-vig price?
Read-only, exploratory. projection_cache scored props NBA (4 markets) and NFL (3 markets); nb = total 'books' summed over all line rows per player-game."""
import pandas as pd, numpy as np, warnings
warnings.filterwarnings('ignore')
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
def se_g(q,col):
    gg=q.groupby('event_id')[col].sum(); return float(np.sqrt(len(gg)*gg.var(ddof=0))/len(q))
for sport,ms in [('nba',['points','rebounds','assists','threes']),('nfl',['receptions','receiving_yards','rushing_yards']),('nhl',['sog','points'])]:
    rows=[]
    for m in ms:
        x=pd.read_pickle(f'data/projection_cache/{sport}_{m}_scored.pkl')
        x['k']=x.event_id.astype(str)+'|'+x.pid.astype(str)
        nb=x.groupby('k').books.sum().rename('nbk')
        md=x[x.modal].drop_duplicates('k').merge(nb,left_on='k',right_index=True)
        md['rm']=md.y-md.market_p; md['mkt']=m
        md['season']=np.where(pd.to_datetime(md.date).dt.month>=8,pd.to_datetime(md.date).dt.year,pd.to_datetime(md.date).dt.year-1)
        md['nbb']=pd.cut(md.nbk,[0,1,2,4,6,99],labels=['1','2','3-4','5-6','7+'])
        rows.append(md)
    d=pd.concat(rows)
    P(f'== {sport.upper()} modal over y - no-vig p by total books posting (event-clustered se)')
    for b in ['1','2','3-4','5-6','7+']:
        q=d[d.nbb==b]
        if len(q)<50: P(f"  books {b}: n {len(q)}"); continue
        P(f"  books {b:4s} n {len(q):6d} y-mkt {q.rm.mean():+.4f} (se {se_g(q,'rm'):.4f}) mean |p-0.5| {(q.market_p-0.5).abs().mean():.3f} mu-line {(q.mu-q.line).mean():+.2f} starter {q.starter.mean() if 'starter' in q else float('nan'):.2f}")
    P('  by season (1-2 books minus 5+ books):')
    for s in sorted(d.season.unique()):
        q=d[d.season==s]; lo=q[q.nbk<=2]; hi=q[q.nbk>=5]
        if len(lo)>50 and len(hi)>50: P(f"   {s}: low {lo.rm.mean():+.4f} (n {len(lo)}) high {hi.rm.mean():+.4f} (n {len(hi)}) diff {lo.rm.mean()-hi.rm.mean():+.4f}")
    P('  by market (1-2 vs 5+):')
    for m in ms:
        q=d[d.mkt==m]; lo=q[q.nbk<=2]; hi=q[q.nbk>=5]
        if len(lo)>50 and len(hi)>50: P(f"   {m}: low {lo.rm.mean():+.4f} (n {len(lo)}, se {se_g(lo,'rm'):.4f}) high {hi.rm.mean():+.4f} (n {len(hi)}, se {se_g(hi,'rm'):.4f})")
open('research/web_scout/scout345_props_book_count.out.txt','w').write('\n'.join(out)+'\n')

P('== NHL high-p cut: side with no-vig p>=0.70 (either side), hit minus p, by books')
rows=[]
for m in ['sog','points']:
    x=pd.read_pickle(f'data/projection_cache/nhl_{m}_scored.pkl'); x['k']=x.event_id.astype(str)+'|'+x.pid.astype(str)
    nbk=x.groupby('k').books.sum().rename('nbk'); md=x[x.modal].drop_duplicates('k').merge(nbk,left_on='k',right_index=True); md['mkt']=m; rows.append(md)
d=pd.concat(rows)
d['pf']=np.maximum(d.market_p,1-d.market_p); d['hf']=np.where(d.market_p>=0.5,d.y,1-d.y); d['gap']=d.hf-d.pf
d['side']=np.where(d.market_p>=0.5,'over','under')
for lo in [0.70,0.80]:
    for nm,q0 in [('1-2 books',d[d.nbk<=2]),('3-4',d[(d.nbk>=3)&(d.nbk<=4)]),('5+',d[d.nbk>=5])]:
        q=q0[q0.pf>=lo]
        if len(q)<30: P(f"  p>={lo} {nm}: n {len(q)}"); continue
        P(f"  p>={lo} {nm:9s} n {len(q):5d} hit-p {q.gap.mean():+.4f} (se {se_g(q,'gap'):.4f}) under share {(q.side=='under').mean():.2f} mkts {q.mkt.value_counts().to_dict()}")
open('research/web_scout/scout345_props_book_count.out.txt','a').write('\n'.join(out[-8:])+'\n')
