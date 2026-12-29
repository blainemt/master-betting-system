"""Ideas run 2026-10-29: T1 book-anchored NB floor pricing, T2 NHL no-goal from SOG line, T3 book Less bias map.
Read-only; cache from i_load.py. Train seasons 2023-24+2024-25, holdout 2025-26 (+Oct 2026 NHL). Game-cluster bootstrap."""
import pickle, json, math
from collections import defaultdict
from pathlib import Path
import numpy as np
from scipy.stats import nbinom, poisson
D=Path(__file__).parent
C=pickle.load((D/'cache_contracts.pkl').open('rb'))
rng=np.random.default_rng(1029)
def season(d): y,m=int(d[:4]),int(d[5:7]); return y if m>=8 else y-1
BANDS=[(.5,.6),(.6,.7),(.7,.8),(.8,.85),(.85,.9),(.9,.95),(.95,1.0001)]
def sf(k,mu,r):  # P(X>=k)
    if r is None: return poisson.sf(k-1,mu)
    return nbinom.sf(k-1,r,r/(r+mu))
def invert(line,p,r):
    line=np.atleast_1d(np.asarray(line,float)); p=np.atleast_1d(np.asarray(p,float))
    k=np.floor(line)+1
    lo=np.full(len(p),1e-3); hi=np.full(len(p),120.)
    for _ in range(40):
        mid=(lo+hi)/2; m=sf(k,mid,r)<p
        lo=np.where(m,mid,lo); hi=np.where(m,hi,mid)
    out=(lo+hi)/2
    return out if len(out)>1 else float(out[0])
def boot(diff,games,B=2000):
    g=np.array(games); u,inv=np.unique(g,return_inverse=True)
    s=np.bincount(inv,weights=diff); n=np.bincount(inv)
    ix=rng.integers(0,len(u),(B,len(u)))
    d=s[ix].sum(1)/n[ix].sum(1)
    return [float(np.quantile(d,.025)),float(np.quantile(d,.975))]
def rel(p,y,games):
    out=[]
    p=np.array(p);y=np.array(y);g=np.array(games)
    for lo,hi in BANDS:
        m=(p>=lo)&(p<hi)
        if m.sum()<20: continue
        ci=boot(y[m]-p[m],g[m],1000)
        out.append(dict(band=f'{lo:.2f}-{min(hi,1):.2f}',n=int(m.sum()),games=int(len(set(g[m]))),stated=round(float(p[m].mean()),4),hit=round(float(y[m].mean()),4),hit_minus_stated_ci=[round(x,4) for x in ci]))
    return out
R={}
# ---------------- T1 floors
FLOORS={'player_points':[10,15,20],'player_rebounds':[4,6,8],'player_assists':[2,4,6],'player_threes':[1,2,3],'player_shots_on_goal':[1,2,3],}
RGRID=[1,1.5,2,3,5,8,12,20,35,60,100,None]
def floor_rows(rows,market):
    out=[]
    for c in rows:
        if c['market']!=market or not (0.03<c['market_p']<0.97): continue
        for k in FLOORS[market]:
            if k<=math.floor(c['line']):  # strictly softer than main line
                out.append((c,k,int(c['actual']>=k)))
    return out
T1={}; RFIT={}
for sport in ['basketball_nba','icehockey_nhl']:
    for market in FLOORS:
        rows=[c for c in C[sport] if c['market']==market]
        if not rows: continue
        tr=[c for c in rows if season(c['date'])<=2024]; te=[c for c in rows if season(c['date'])>=2025]
        ftr=floor_rows(tr,market); fte=floor_rows(te,market)
        if len(ftr)<200 or len(fte)<200: continue
        # fit r on train (Brier on floor outcomes), coarse grid; cache inversion
        def preds(fr,r):
            L=np.array([c['line'] for c,_,_ in fr]); P=np.array([c['market_p'] for c,_,_ in fr]); Kf=np.array([k for _,k,_ in fr])
            mu=np.atleast_1d(invert(L,P,r)); return sf(Kf,mu,r)
        ytr=np.array([y for _,_,y in ftr])
        sub=ftr
        ysub=np.array([y for _,_,y in sub])
        scores={str(r):float(((preds(sub,r)-ysub)**2).mean()) for r in RGRID}
        rbest=min(RGRID,key=lambda r:scores[str(r)])
        RFIT[market]=rbest
        yte=np.array([y for _,_,y in fte]); gte=[c['event_id'] for c,_,_ in fte]
        pP=preds(fte,None); pN=preds(fte,rbest)
        bP=(pP-yte)**2; bN=(pN-yte)**2
        T1[market]=dict(train_contracts=len(tr),holdout_contracts=len(te),holdout_floor_rows=len(fte),holdout_games=len(set(gte)),r_grid_train_brier=scores,r_fit=rbest,
            brier_poisson=float(bP.mean()),brier_nb=float(bN.mean()),nb_gain=float((bP-bN).mean()),nb_gain_ci=boot(bP-bN,gte),
            rel_poisson=rel(pP,yte,gte),rel_nb=rel(pN,yte,gte))
        print(market,rbest,T1[market]['nb_gain'],T1[market]['nb_gain_ci'])
R['T1']=T1
# ---------------- T3 Less bias at main line (book no-vig under)
T3={}
for sport in ['basketball_nba','icehockey_nhl']:
    for market in sorted({c['market'] for c in C[sport]}):
        out={}
        for split,cond in [('train',lambda s:s<=2024),('holdout',lambda s:s>=2025)]:
            rows=[c for c in C[sport] if c['market']==market and cond(season(c['date']))]
            q=np.array([1-c['market_p'] for c in rows]); y=np.array([1-c['y'] for c in rows]); g=[c['event_id'] for c in rows]
            if len(rows)<100: continue
            allci=boot(y-q,g)
            out[split]=dict(n=len(rows),games=len(set(g)),under_nv=round(float(q.mean()),4),under_hit=round(float(y.mean()),4),excess_ci=[round(x,4) for x in allci],rel=rel(q,y,g),
               low_lines={str(L):dict(n=int(((np.array([c['line'] for c in rows])==L)).sum()),nv=round(float(q[np.array([c['line'] for c in rows])==L].mean()),4),hit=round(float(y[np.array([c['line'] for c in rows])==L].mean()),4)) for L in (0.5,1.5,2.5,3.5) if (np.array([c['line'] for c in rows])==L).sum()>=100})
        T3[f'{sport}|{market}']=out
        print(market,{k:(v['under_nv'],v['under_hit'],v['excess_ci']) for k,v in out.items()})
R['T3']=T3
# ---------------- T2 NHL no-goal
box=sorted(C['nhl_box'],key=lambda r:(r['start'],r['gid']))
cum=defaultdict(lambda:[0,0,0]); prior={}
bygame=defaultdict(list)
for r in box: bygame[(r['start'],r['gid'])].append(r)
for key in sorted(bygame):
    for r in bygame[key]: prior[(r['gid'],r['pid'])]=tuple(cum[r['pid']])
    for r in bygame[key]: c=cum[r['pid']]; c[0]+=r['goals']; c[1]+=r['sog']; c[2]+=1
goals={(r['gid'],r['pid']):r['goals'] for r in box}
tr_box=[r for r in box if season(r['date'])<=2024]
s0=sum(r['goals'] for r in tr_box)/sum(r['sog'] for r in tr_box); gpg0=sum(r['goals'] for r in tr_box)/len(tr_box)
K=200; KG=20; rS=RFIT.get('player_shots_on_goal')
rows=[]
for c in C['icehockey_nhl']:
    if c['market']!='player_shots_on_goal' or not (0.03<c['market_p']<0.97): continue
    k=(c['gid'],c['pid'])
    if k not in prior: continue
    G,S,N=prior[k]; sh=(G+K*s0)/(S+K)
    mu=invert(c['line'],c['market_p'],rS)
    p_book = (rS/(rS+mu*sh))**rS if rS else math.exp(-mu*sh)
    gpg=(G+KG*gpg0)/(N+KG); p_hist=math.exp(-gpg)
    rows.append(dict(season=season(c['date']),game=c['event_id'],y=int(goals[k]==0),p_book=p_book,p_hist=p_hist,p_flat=math.exp(-gpg0),line=c['line']))
T2={'s0_train':s0,'gpg0_train':gpg0,'K_shots':K,'K_games':KG,'r_sog':rS}
for split,cond in [('train',lambda s:s<=2024),('holdout',lambda s:s>=2025)]:
    z=[r for r in rows if cond(r['season'])]
    y=np.array([r['y'] for r in z]); g=[r['game'] for r in z]
    pb=np.array([r['p_book'] for r in z]); ph=np.array([r['p_hist'] for r in z]); pf=np.array([r['p_flat'] for r in z])
    T2[split]=dict(n=len(z),games=len(set(g)),no_goal_rate=float(y.mean()),brier_book=float(((pb-y)**2).mean()),brier_hist=float(((ph-y)**2).mean()),brier_flat=float(((pf-y)**2).mean()),
        gain_book_vs_hist=float((((ph-y)**2)-((pb-y)**2)).mean()),gain_book_vs_hist_ci=boot(((ph-y)**2)-((pb-y)**2),g),
        rel_book=rel(pb,y,g),rel_hist=rel(ph,y,g))
    print(split,{k:v for k,v in T2[split].items() if not k.startswith('rel')})
R['T2']=T2
json.dump(R,(D/'I_results.json').open('w'),indent=1,default=str)
