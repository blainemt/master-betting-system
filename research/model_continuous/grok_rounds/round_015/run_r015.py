#!/usr/bin/env python3
"""Round 015: same-game stacks of NBA points NO legs, joint hit vs product (IDEA-355). See PREREG.md."""
import json, collections, unicodedata, re, sys
from datetime import datetime, timedelta
from pathlib import Path
import numpy as np, pandas as pd
H=Path(__file__).resolve().parent; R14=H.parent/'round_014'
rng=np.random.default_rng(15); NB=1000; NSUB=300; NCROSS=4000
rowsfile=sys.argv[1] if len(sys.argv)>1 else str(R14/'rows_2026-12-03_2026-12-13.csv')
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
def subsets(n,K):
    import itertools, math
    if math.comb(n,K)<=NSUB: return [list(c) for c in itertools.combinations(range(n),K)]
    return [list(rng.choice(n,K,replace=False)) for _ in range(NSUB)]
def same_game_sums(games,K,cols):
    # games: list of dict col->array; returns per-game arrays of [sum joint, sum prod col1.., count]
    res=[]
    for g in games:
        n=len(g['y'])
        if n<K: res.append(None); continue
        ss=np.array(subsets(n,K)); J=g['y'][ss].prod(1).sum()
        res.append([J]+[g[c][ss].prod(1).sum() for c in cols]+[len(ss)])
    return res
def cross_sums(games,gidx,K,cols,n):
    # draw n stacks from K distinct positions in gidx (list of game indices)
    m=len(gidx); tot=np.zeros(1+len(cols))
    pos=np.argsort(rng.random((n,m)),axis=1)[:,:K] if m<=400 else np.array([rng.choice(m,K,replace=False) for _ in range(n)])
    lens=np.array([len(games[gidx[p]]['y']) for p in range(m)])
    for s in range(n):
        gi=[gidx[p] for p in pos[s]]; li=[rng.integers(len(games[x]['y'])) for x in gi]
        tot[0]+=np.prod([games[x]['y'][l] for x,l in zip(gi,li)])
        for j,c in enumerate(cols): tot[1+j]+=np.prod([games[x][c][l] for x,l in zip(gi,li)])
    return tot/n
def analyze(games,K,cols,label):
    sg=same_game_sums(games,K,cols); ok=[i for i,v in enumerate(sg) if v is not None]
    if len(ok)<5: P(f'{label} K={K}: only {len(ok)} games with >= {K} legs'); return None
    def stat(sel_same,sel_all,ncross):
        A=np.array([sg[i] for i in sel_same]); w=1/A[:,-1:]  # equal game weight
        jm=(A[:,0:1]*w).mean(); pm=[(A[:,1+j:2+j]*w).mean() for j in range(len(cols))]
        cr=cross_sums(games,sel_all,K,cols,ncross)
        return jm,pm,cr
    jm,pm,cr=stat(ok,list(range(len(games))),NCROSS*3)
    pt=dict(J_same=jm,J_cross=cr[0],boost_raw=jm/cr[0] if cr[0] else np.nan)
    for j,c in enumerate(cols): pt[f'R_same_{c}']=jm/pm[j]; pt[f'R_cross_{c}']=cr[0]/cr[1+j]; pt[f'BOOST_{c}']=(jm/pm[j])/(cr[0]/cr[1+j]) if cr[0] else np.nan
    bs=collections.defaultdict(list); G=len(games)
    for b in range(NB):
        draw=rng.integers(G,size=G); s_ok=[i for i in draw if sg[i] is not None]
        if len(s_ok)<3: continue
        jm_,pm_,cr_=stat(s_ok,list(draw),NCROSS//4)
        if cr_[0]>0: bs['boost_raw'].append(jm_/cr_[0])
        for j,c in enumerate(cols):
            bs[f'R_same_{c}'].append(jm_/pm_[j])
            if cr_[0]>0: bs[f'BOOST_{c}'].append((jm_/pm_[j])/(cr_[0]/cr_[1+j]))
    ci={k:(np.percentile(v,2.5),np.percentile(v,97.5)) for k,v in bs.items()}
    s=f'{label} K={K}: games {len(ok)}; J_same {jm:.4f} J_cross {cr[0]:.4f}; raw same/cross {pt["boost_raw"]:.3f} [{ci["boost_raw"][0]:.3f}, {ci["boost_raw"][1]:.3f}]'
    for c in cols: s+=f'; {c}: R_same {pt["R_same_"+c]:.3f} [{ci["R_same_"+c][0]:.3f}, {ci["R_same_"+c][1]:.3f}], R_cross {pt["R_cross_"+c]:.3f}, BOOST {pt["BOOST_"+c]:.3f} [{ci["BOOST_"+c][0]:.3f}, {ci["BOOST_"+c][1]:.3f}]'
    P(s); pt['ci']=ci; pt['games']=len(ok); return pt
RES={}
# ---------- A: Kalshi legs
d=pd.read_csv(rowsfile)
d=d[(d.side=='no')&(d.ask>=.80)&(d.ask<=.97)&(d.lead_h<=4)&(d.n_prior>=5)].copy()
d['dist']=(d.ask-.90).abs(); d=d.sort_values(['dist','ask'],ascending=[True,False]).drop_duplicates(['game','player'])
d['mid']=d['mid'].fillna(d.ask)
gA=[dict(y=g.y.values.astype(float),ask=g.ask.values,mid=g.mid.values) for _,g in d.groupby('game')]
P(f'A: {len(d)} one-per-player legs, {len(gA)} games, {d.date.nunique()} dates; players per game median {np.median([len(g["y"]) for g in gA])}, games with >=8: {sum(len(g["y"])>=8 for g in gA)}; hit {d.y.mean():.3f} ask {d.ask.mean():.3f} mid {d.mid.mean():.3f}')
for K in (3,5,8): RES[f'A_K{K}']=analyze(gA,K,['ask','mid'],'A Kalshi')
# ---------- B: season box
def norm(s):
    s=unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().lower(); s=re.sub(r'[^a-z ]','',s); return ' '.join(s.split())
games=[json.loads(l) for l in open(R14/'box.jsonl')]; games.sort(key=lambda g:g['date'])
hist=collections.defaultdict(list); legsB=[]
for g in games:
    gd=g['date'][:10]; cur=[]
    for p in g['players']:
        try: mn=float(p['min']); pts=float(p['pts'])
        except (TypeError,ValueError): continue
        if p['dnp'] or mn<=0: continue
        h=hist[p['aid']]
        if len(h)>=5:
            ppg=np.mean(h)
            if ppg>=8:
                T=5*np.ceil((ppg+5)/5); cur.append(dict(gid=g['gid'],date=gd,team=p['team'],y=float(pts<T),c=T-ppg))
        hist[p['aid']].append(pts)
    legsB+=cur
b=pd.DataFrame(legsB)
P(f'\nB: {len(b)} synthetic high-line NO legs, {b.gid.nunique()} games; hit {b.y.mean():.3f}; cushion median {b.c.median():.1f}; legs/game median {b.groupby("gid").size().median()}')
def bgames(df,team_mode):
    out=[]
    for gid,g in df.groupby('gid'):
        if team_mode=='SAMETEAM':
            for t,gt in g.groupby('team'): out.append(dict(y=gt.y.values,base=np.full(len(gt),df.y.mean())))
        else: out.append(dict(y=g.y.values,base=np.full(len(g),df.y.mean())))
    return out
for half,sel in [('ALL',b),('H1 Oct20-Nov16',b[b.date<='2026-11-16']),('H2 Nov17-Dec14',b[b.date>'2026-11-16'])]:
    for mode in ('MIXED','SAMETEAM'):
        gB=bgames(sel,mode)
        for K in ((3,5,8,12) if mode=='MIXED' else (3,5)):
            RES[f'B_{half}_{mode}_K{K}']=analyze(gB,K,['base'],f'B {half} {mode}')
# game-total link: realized game total vs share of NO hits (descriptive)
gt=collections.defaultdict(float)
for g in games:
    gt[g['gid']]=sum(float(p['pts']) for p in g['players'] if str(p['pts']).replace('.','',1).isdigit())
b['gtot']=b.gid.map(gt); q=pd.qcut(b.gtot,4,labels=['low','2','3','high'])
P('NO hit rate by realized game-total quartile: '+', '.join(f'{k} {v:.3f}' for k,v in b.groupby(q,observed=True).y.mean().items()))
(H/'results.txt').write_text('\n'.join(out)+'\n')
json.dump({k:({kk:(list(vv) if isinstance(vv,tuple) else ({a:list(bb) for a,bb in vv.items()} if isinstance(vv,dict) else vv)) for kk,vv in v.items()} if v else None) for k,v in RES.items()},open(H/'results.json','w'),default=float,indent=1)
