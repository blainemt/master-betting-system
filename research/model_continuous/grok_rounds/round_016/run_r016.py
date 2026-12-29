#!/usr/bin/env python3
"""Round 016: NBA points NO vs ask by pregame game total. See PREREG.md."""
import json, collections, unicodedata, re, math, itertools
from pathlib import Path
import numpy as np, pandas as pd
H=Path(__file__).resolve().parent; R14=H.parent/'round_014'
ou=json.load(open(H/'ou.json')); rng=np.random.default_rng(16); B=4000; out=[]
def P(*a): s=' '.join(str(x) for x in a); print(s); out.append(s)
def boot(d,stat,B=B):
    gs=d.game.unique(); idx={g:np.where(d.game.values==g)[0] for g in gs}; v=[]
    for _ in range(B):
        s=rng.choice(gs,len(gs)); ii=np.concatenate([idx[g] for g in s]); v.append(stat(d.iloc[ii]))
    v=np.asarray(v,float); v=v[~np.isnan(v)];
    if not len(v): return (stat(d),np.nan,np.nan)
    return (stat(d),np.percentile(v,2.5),np.percentile(v,97.5))
def fmt(t,scale=100): return f'{t[0]*scale:+.2f} [{t[1]*scale:+.2f}, {t[2]*scale:+.2f}]'
# season O/U median (line only, no outcomes)
vals=[float(v['ou']) for v in ou.values() if v and v.get('ou') is not None]
MED=float(np.median(vals)); P(f'O/U n={len(vals)} median {MED} mean {np.mean(vals):.1f} q10/q90 {np.percentile(vals,[10,90]).round(1).tolist()}')
# A Kalshi
d=pd.read_csv(R14/'rows_2026-12-03_2026-12-13.csv')
d=d[(d.side=='no')&(d.ask>=.80)&(d.ask<=.97)&(d.lead_h<=4)&(d.n_prior>=5)].copy()
d['ou']=d.game.astype(str).map(lambda g: ou.get(g,{}).get('ou') if ou.get(g) else None).astype(float)
d['spread']=d.game.astype(str).map(lambda g: ou.get(g,{}).get('spread') if ou.get(g) else None).astype(float)
d['home']=d.game.astype(str).map(lambda g: (ou.get(g) or {}).get('home_abbr'))
d['away']=d.game.astype(str).map(lambda g: (ou.get(g) or {}).get('away_abbr'))
# team abbr in rows is like 'NO','SAC' - need map? player team column
d['team_abbr']=d.get('team',pd.Series(dtype=object)) if 'team' in d else None
# recover team from ticker: KXNBAPTS-...-TEAMPLAYER-T
def team_from_ticker(t):
    # last segment before hyphenated player code: TEAM then player
    # e.g. KXNBAPTS-26DEC13NOPSAC-NOPHJONES2-15 -> NOPHJONES2 starts with team abbr of variable length
    return None
# use ESPN ab from ou + match player history? Simpler: join box players by game+player
box={}
for ln in open(R14/'box.jsonl'):
    g=json.loads(ln); box[g['gid']]={p['name']:p['team'] for p in g['players']}
def pteam(r):
    m=box.get(str(int(r.game)) if str(r.game).isdigit() else str(r.game),{})
    # exact then fuzzy
    if r.player in m: return m[r.player]
    n=unicodedata.normalize('NFKD',r.player).encode('ascii','ignore').decode().lower()
    for k,v in m.items():
        if unicodedata.normalize('NFKD',k).encode('ascii','ignore').decode().lower()==n: return v
    return None
d['team']=d.apply(pteam,axis=1)
# implied team total: home_fav True means home is favorite, spread is home's line (neg if favored)
# ESPN: spread is home team's points handicap; negative = home favored. Team total = ou/2 - spread/2 for home, ou/2 + spread/2 for away.
def tt(r):
    if pd.isna(r.ou) or pd.isna(r.spread) or not r.team: return np.nan
    home=r.home; # spread is home points (neg if fav)
    if r.team==home: return r.ou/2 - r.spread/2
    if r.team==r.away: return r.ou/2 + r.spread/2
    return np.nan
d['tt']=d.apply(tt,axis=1)
d['r']=d.y-d.ask; d['rm']=d.y-d.mid; d['LOW']=d.ou<MED
P(f'A: {len(d)} legs / {d.game.nunique()} games; with O/U {d.ou.notna().sum()} / {d.ou.notna().groupby(d.game).any().sum() if False else d[d.ou.notna()].game.nunique()} games; O/U range {d.ou.min()}-{d.ou.max()}; LOW n={d.LOW.sum()} HIGH n={(~d.LOW).sum()}; unmatched team {d.team.isna().sum()}')
# H1
def mean_r(x): return x.r.mean()
def D(x):
    lo=x[x.LOW]; hi=x[~x.LOW]
    if not len(lo) or not len(hi): return np.nan
    return lo.r.mean()-hi.r.mean()
def slope(x):
    if x.ou.std()==0: return np.nan
    return np.polyfit(x.ou.values,x.r.values,1)[0]
def slope10(x): return slope(x)*10
# ask-band adjusted: residualize r on ask bands then slope on ou
bands=[(.80,.86),(.86,.92),(.92,.971)]
def slope_adj(x):
    y=np.array(x.r.values,dtype=float); m=np.zeros(len(x)); w=0
    for b0,b1 in bands:
        i=(x.ask.values>=b0)&(x.ask.values<b1)
        if i.sum(): y[i]=y[i]-y[i].mean()
    if x.ou.std()==0: return np.nan
    return np.polyfit(x.ou.values,y,1)[0]*10
for name,s in [('POOLED',d),('LOW',d[d.LOW]),('HIGH',d[~d.LOW])]:
    if len(s)<20: continue
    t=boot(s,mean_r); tm=boot(s,lambda x:x.rm.mean())
    P(f'{name}: {len(s)} legs/{s.game.nunique()} games; hit {s.y.mean():.3f} ask {s.ask.mean():.3f} ou med {s.ou.median():.1f}; y-ask {fmt(t)}pp; y-mid {fmt(tm)}pp')
tD=boot(d,D); tS=boot(d,slope10); tA=boot(d,slope_adj)
P(f'H1 D (LOW-HIGH y-ask) {fmt(tD)}pp'); P(f'H1b slope of y-ask per 10 O/U pts {fmt(tS)}pp; ask-band-adj {fmt(tA)}pp')
# by O/U tercile of season
qs=np.quantile(vals,[1/3,2/3]); d['ter']=pd.cut(d.ou,[-np.inf,qs[0],qs[1],np.inf],labels=['low','mid','high'])
P('| O/U tercile | n/games | hit | ask | y-ask pp | y-mid pp |'); P('|---|---|---|---|---|---|')
for t,s in d.groupby('ter',observed=True):
    P(f'| {t} (≤{qs[0]:.1f}/{qs[0]:.1f}–{qs[1]:.1f}/≥{qs[1]:.1f}) | {len(s)}/{s.game.nunique()} | {s.y.mean():.3f} | {s.ask.mean():.3f} | {s.r.mean()*100:+.1f} | {s.rm.mean()*100:+.1f} |')
# secondary: team total tercile
ttv=d.tt.dropna(); 
if len(ttv)>50:
    tq=np.quantile(ttv,[1/3,2/3]); d['tt_ter']=pd.cut(d.tt,[-np.inf,tq[0],tq[1],np.inf],labels=['low','mid','high'])
    P(f'team-total terciles at {tq.round(1).tolist()}')
    for t,s in d.dropna(subset=['tt']).groupby('tt_ter',observed=True):
        P(f'  tt {t}: n={len(s)}/{s.game.nunique()} hit {s.y.mean():.3f} ask {s.ask.mean():.3f} y-ask {s.r.mean()*100:+.1f}pp')
    def Dtt(x):
        lo=x[x.tt_ter=='low']; hi=x[x.tt_ter=='high']
        return lo.r.mean()-hi.r.mean() if len(lo) and len(hi) else np.nan
    P(f'  Dtt (low-high team total) {fmt(boot(d.dropna(subset=["tt"]),Dtt))}pp')
# ---------- B descriptive
def norm(s):
    s=unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().lower(); s=re.sub(r'[^a-z ]','',s); return ' '.join(s.split())
games=[json.loads(l) for l in open(R14/'box.jsonl')]; games.sort(key=lambda g:g['date'])
hist=collections.defaultdict(list); legsB=[]
for g in games:
    gd=g['date'][:10]; 
    for p in g['players']:
        try: mn=float(p['min']); pts=float(p['pts'])
        except: continue
        if p['dnp'] or mn<=0: continue
        h=hist[p['aid']]
        if len(h)>=5:
            ppg=np.mean(h)
            if ppg>=8:
                T=5*np.ceil((ppg+5)/5); legsB.append(dict(gid=g['gid'],date=gd,team=p['team'],y=float(pts<T),ou=(ou.get(g['gid']) or {}).get('ou')))
        hist[p['aid']].append(pts)
b=pd.DataFrame(legsB); b['ou']=b.ou.astype(float); b=b.dropna(subset=['ou']); b['LOW']=b.ou<MED
P(f'\nB: {len(b)} synth legs / {b.gid.nunique()} games; hit {b.y.mean():.3f}')
bq=np.quantile(vals,[1/3,2/3]); b['ter']=pd.cut(b.ou,[-np.inf,bq[0],bq[1],np.inf],labels=['low','mid','high'])
P('B hit by O/U tercile: '+', '.join(f'{k} {v:.3f} (n={len(s)})' for k,s in b.groupby('ter',observed=True) for v in [s.y.mean()]))
# same-game BOOST split by LOW/HIGH
NSUB=300; NCROSS=2000; NB=500
def subsets(n,K):
    if math.comb(n,K)<=NSUB: return [list(c) for c in itertools.combinations(range(n),K)]
    return [list(rng.choice(n,K,replace=False)) for _ in range(NSUB)]
def analyze(df,K,label):
    games=[dict(y=g.y.values.astype(float)) for _,g in df.groupby('gid')]
    sg=[]; 
    for g in games:
        n=len(g['y']);
        if n<K: sg.append(None); continue
        ss=np.array(subsets(n,K)); sg.append([g['y'][ss].prod(1).sum(),len(ss)])
    ok=[i for i,v in enumerate(sg) if v]
    if len(ok)<5: P(f'{label} K={K}: only {len(ok)} games'); return
    def J(sel,nc):
        A=np.array([sg[i] for i in sel]); jm=(A[:,0]/A[:,1]).mean()
        # cross
        m=len(sel); tot=0
        for _ in range(nc):
            pos=rng.choice(m,K,replace=False) if m>=K else None
            if pos is None: return jm,np.nan
            gi=[sel[p] for p in pos]; li=[rng.integers(len(games[x]['y'])) for x in gi]
            tot+=np.prod([games[x]['y'][l] for x,l in zip(gi,li)])
        return jm,tot/nc
    jm,jc=J(ok,NCROSS); boost=jm/jc if jc else np.nan
    bs=[]
    for _ in range(NB):
        draw=rng.integers(len(games),size=len(games)); s_ok=[i for i in draw if sg[i]]
        if len(s_ok)<max(5,K): continue
        jm_,jc_=J(s_ok,NCROSS//4)
        if jc_: bs.append(jm_/jc_)
    ci=(np.percentile(bs,2.5),np.percentile(bs,97.5)) if bs else (np.nan,np.nan)
    P(f'{label} K={K}: games {len(ok)}; J_same {jm:.4f} J_cross {jc:.4f}; BOOST {boost:.3f} [{ci[0]:.3f}, {ci[1]:.3f}]')
for lab,s in [('B ALL',b),('B LOW O/U',b[b.LOW]),('B HIGH O/U',b[~b.LOW])]:
    for K in (8,12): analyze(s,K,lab)
(H/'results.txt').write_text('\n'.join(out)+'\n')
