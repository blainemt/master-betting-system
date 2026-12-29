# scout327: CBB cross-book disagreement on closing totals/spreads (ESPN core odds, data/cbb/closing_all_books.parquet).
# Does book dispersion flag noisier games (cushion legs) or point to which book is right? read-only, exploratory.
import pandas as pd, numpy as np
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
a=pd.read_parquet('data/cbb/closing_all_books.parquet')
a=a[~a.book.str.contains('Live|accuscore',case=False)]
a=a.drop_duplicates(['game_id','book'],keep='last')
g=pd.read_parquet('data/cbb/games.parquet'); g=g[g.final==True][['game_id','season','home_score','away_score']]
def build(col):
    x=a.dropna(subset=[col])
    agg=x.groupby('game_id')[col].agg(['median','mean','min','max','count']).reset_index()
    agg=agg[agg['count']>=4]
    agg['rng']=agg['max']-agg['min']; agg['sk']=agg['mean']-agg['median']
    d=agg.merge(g,on='game_id')
    return d,x
P('books per game >=4 required; train = season<=2026, holdout = 2027 (2026-27 to date)')
d,x=build('total'); d['act']=d.home_score+d.away_score; d['r']=d.act-d['median']
dk=x[x.book=='DraftKings'][['game_id','total']].rename(columns={'total':'dk'}); d=d.merge(dk,on='game_id',how='left'); d['dkdev']=d.dk-d['median']
P('seasons with >=4 books: '+str(sorted(d.season.unique())))
for lbl,s in (('train',d[d.season<=2026]),):
    P(f'== TOTALS {lbl} n={len(s)} range mean {s.rng.mean():.2f}, share rng>=2: {(s.rng>=2).mean():.3f}')
    for lo,hi in ((0,0.5),(0.5,1.5),(1.5,3),(3,99)):
        q=s[(s.rng>=lo)&(s.rng<hi)]
        if len(q)<40: P(f'   rng [{lo},{hi}) n={len(q)} too few'); continue
        se=q.r.std()/np.sqrt(len(q))
        P(f'   rng [{lo},{hi}) n={len(q):5d} resid {q.r.mean():+5.2f} (se {se:.2f}) |resid| {q.r.abs().mean():5.2f} sd {q.r.std():5.2f} under med+10 {(q.act<q["median"]+10).mean():.3f} over med-10 {(q.act>q["median"]-10).mean():.3f}')
    for ss in sorted(s.season.unique()):
        q=s[(s.season==ss)&(s.rng>=3)]; o=s[(s.season==ss)&(s.rng<3)]
        if len(q)>=30: P(f'   season {ss}: rng>=3 n={len(q)} resid {q.r.mean():+5.2f} (se {q.r.std()/np.sqrt(len(q)):.2f}) vs rng<3 {o.r.mean():+5.2f}; resid vs max-book {(q.act-q["max"]).mean():+5.2f} vs min-book {(q.act-q["min"]).mean():+5.2f}')
    q=s[s.rng>=3]; P(f'   rng>=3 by close level: total<140 {q[q["median"]<140].r.mean():+5.2f} (n={(q["median"]<140).sum()}), 140-155 {q[(q["median"]>=140)&(q["median"]<155)].r.mean():+5.2f} (n={((q["median"]>=140)&(q["median"]<155)).sum()}), >=155 {q[q["median"]>=155].r.mean():+5.2f} (n={(q["median"]>=155).sum()})')
    s2=s.merge(pd.read_parquet('data/cbb/games.parquet')[['game_id','start_utc']],on='game_id'); mo=pd.to_datetime(s2.start_utc,utc=True).dt.month
    for nm,msk in (('Nov-Dec',mo.isin([11,12])),('Jan-Apr',mo.isin([1,2,3,4]))):
        q=s2[msk&(s2.rng>=3)]; o=s2[msk&(s2.rng<3)]
        P(f'   {nm}: rng>=3 n={len(q)} resid {q.r.mean():+5.2f} (se {q.r.std()/np.sqrt(max(len(q),1)):.2f}) under med+10 {(q.act<q["median"]+10).mean():.3f} | rng<3 n={len(o)} resid {o.r.mean():+5.2f} under med+10 {(o.act<o["median"]+10).mean():.3f}')
    m=s.dropna(subset=['sk'])
    b=np.polyfit(m.sk,m.r,1)[0] if m.sk.std()>0 else np.nan
    P(f'   slope resid on (mean-median) {b:+.2f}; corr {np.corrcoef(m.sk,m.r)[0,1]:+.3f}')
    m=s.dropna(subset=['dkdev']); m=m[m.dkdev!=0]
    if len(m)>40:
        se=np.sqrt(np.mean((m.r*np.sign(m.dkdev))**2)/len(m))
        P(f'   DK off median n={len(m)}: resid * sign(DK-median) mean {np.mean(m.r*np.sign(m.dkdev)):+.2f} (se~{se:.2f}) [+ = truth on DK side]')
# spreads
d,x=build('home_spread'); d['m']=d.home_score-d.away_score; d['r']=d.m+d['median']
for lbl,s in (('train',d[d.season<=2026]),):
    P(f'== SPREADS {lbl} n={len(s)} range mean {s.rng.mean():.2f}')
    for lo,hi in ((0,0.5),(0.5,1.5),(1.5,99)):
        q=s[(s.rng>=lo)&(s.rng<hi)]
        if len(q)<40: P(f'   rng [{lo},{hi}) n={len(q)} too few'); continue
        P(f'   rng [{lo},{hi}) n={len(q):5d} home ATS resid {q.r.mean():+5.2f} (se {q.r.std()/np.sqrt(len(q)):.2f}) sd {q.r.std():5.2f}')
    m=s
    P(f'   slope ATS resid on (mean-median spread) {np.polyfit(m.sk,m.r,1)[0]:+.2f}; corr {np.corrcoef(m.sk,m.r)[0,1]:+.3f}')
open('research/web_scout/scout327_cbb_book_dispersion.out.txt','w').write('\n'.join(out)+'\n')
