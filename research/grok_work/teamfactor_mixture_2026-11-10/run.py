# Same-team latent factor: constant-rho one-factor Gaussian vs variance-mixture factor, scored on
# 3-leg distinct-player same-team "all hit" tickets (paper only). LOGO over Nov 5 + Nov 9 (10 games).
# PRE-STATED SUCCESS: mixture beats constant-rho on pooled held-out ticket logloss with game-clustered
# 95% CI excluding 0 AND wins >=7/10 games. Params then refit on all 10 games and FROZEN for Nov 10.
import json, math, random, re, itertools, sys
import numpy as np
from scipy.stats import norm
sys.path.insert(0,'../sameteam_logo_2026-11-10')
import os; cwd=os.getcwd(); os.chdir('../sameteam_logo_2026-11-10'); exec(open('base.py').read()); os.chdir(cwd)
rows=[r for r in train_menu+test_menu if r["side"]=="yes" and r["event_id"]]
def pkey(r): return re.sub(r'\d+$','',r["ticker"].split('-')[2])
GH_x,GH_w=np.polynomial.hermite_e.hermegauss(40); GH_w=GH_w/GH_w.sum()
def p_all(ps, rho, scale=1.0):
    # one-factor: X_i = sqrt(rho)*s*Z + sqrt(1-rho)*e ; hit if X_i > thr ; s = factor scale
    if rho<=0: return float(np.prod(ps))
    t=norm.ppf(1-np.clip(ps,1e-6,1-1e-6))
    a=math.sqrt(rho)*scale; b=math.sqrt(1-rho)
    pr=np.prod(norm.sf((t[:,None]-a*GH_x[None,:])/b),axis=0)
    return float((pr*GH_w).sum())
def model_p(ps,th):
    kind=th[0]
    if kind=='ind': return float(np.prod(ps))
    if kind=='const': return p_all(ps,th[1])
    _,rho,w,s=th  # mixture: with prob w the team-game factor has scale s (hot/cold game), else scale ~0
    return (1-w)*p_all(ps,rho,0.0001)+w*p_all(ps,rho,s)
def tickets(g_rows, rng, k=3, cap=150):
    out=[]
    by_team={}
    for r in g_rows: by_team.setdefault(r["team"],[]).append(r)
    for tm,items in by_team.items():
        byp={}
        for r in items: byp.setdefault(pkey(r),[]).append(r)
        players=list(byp)
        if len(players)<k: continue
        combos=list(itertools.combinations(players,k)); rng.shuffle(combos)
        for c in combos[:cap]:
            legs=[rng.choice(byp[p]) for p in c]
            out.append((np.array([clip(l["p_model"]) for l in legs]), int(all(l["y"]==1 for l in legs))))
    return out
def ll(tks,th):
    s=0
    for ps,y in tks:
        p=min(max(model_p(ps,th),1e-6),1-1e-6); s-= y*math.log(p)+(1-y)*math.log(1-p)
    return s/len(tks)
CONST=[('const',r) for r in (0.02,0.05,0.08,0.12,0.16,0.2,0.25,0.3)]
MIX=[('mix',r,w,s) for r in (0.1,0.2,0.3,0.4) for w in (0.15,0.3,0.5) for s in (1.5,2.0,2.5)]
rng=random.Random(11)
games=sorted({r["event_id"] for r in rows})
T={g:tickets([r for r in rows if r["event_id"]==g],rng) for g in games}
per=[]
for g in games:
    if not T[g]: continue
    tr=[t for h in games if h!=g for t in T[h]]
    bc=min(CONST,key=lambda th:ll(tr,th)); bm=min(MIX,key=lambda th:ll(tr,th))
    te=T[g]
    per.append(dict(game=g,n=len(te),hit=sum(y for _,y in te)/len(te),ind=ll(te,('ind',)),const=ll(te,bc),mix=ll(te,bm),bc=bc,bm=bm,
       p_ind=float(np.mean([model_p(p,('ind',)) for p,_ in te])),p_const=float(np.mean([model_p(p,bc) for p,_ in te])),p_mix=float(np.mean([model_p(p,bm) for p,_ in te]))))
    print(g,len(te),round(per[-1]['hit'],3),round(per[-1]['p_ind'],3),round(per[-1]['p_const'],3),round(per[-1]['p_mix'],3),'| ll',round(per[-1]['ind'],4),round(per[-1]['const'],4),round(per[-1]['mix'],4),bc,bm,flush=True)
N=sum(p['n'] for p in per)
pool=lambda k:sum(p[k]*p['n'] for p in per)/N
d=[(p['mix']-p['const'],p['n']) for p in per]
bs=[]
for _ in range(4000):
    s=[random.choice(d) for _ in d]; bs.append(sum(a*n for a,n in s)/sum(n for _,n in s))
bs.sort(); ci=(bs[100],bs[3899])
wins=sum(a<0 for a,_ in d)
allt=[t for g in games for t in T[g]]
fc=min(CONST,key=lambda th:ll(allt,th)); fm=min(MIX,key=lambda th:ll(allt,th))
res=dict(games=len(per),tickets=N,ll_ind=pool('ind'),ll_const=pool('const'),ll_mix=pool('mix'),delta_mix_minus_const=pool('mix')-pool('const'),ci95=ci,wins=wins,
  delta_const_minus_ind=pool('const')-pool('ind'),hit=pool('hit'),p_ind=pool('p_ind'),p_const=pool('p_const'),p_mix=pool('p_mix'),
  success=bool(pool('mix')<pool('const') and ci[1]<0 and wins>=7),FROZEN_for_nov10=dict(const=fc,mix=fm),per_game=per)
print(json.dumps({k:v for k,v in res.items() if k!='per_game'},indent=1,default=str))
json.dump(res,open('result.json','w'),indent=1,default=str)
