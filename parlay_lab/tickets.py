"""Disjoint historical tickets and explicitly assumed pricing."""
import json
import numpy as np
import pandas as pd
from scipy.special import ndtri,ndtr
from .data import ROOT,SEED
from .dependence import pair_type,bvnorm

def correlation(a,b,rhos):
    if a.sport!=b.sport:return 0.
    local=rhos.get(a.sport,rhos)
    r=local.get(pair_type(a,b),0.)
    return r*(1 if a.side==b.side else -1)

def select_tickets(pool,size,rule,rhos=None,dabble=False,research_override_rules=False,allow_longshot=False):
    from engine import parlay_rules
    rhos=rhos or {};g=pool.copy();out=[]
    if not dabble and not research_override_rules:
        g=g.loc[[parlay_rules.admit(dict(r, p=r.get("platt")))[0] for r in g.to_dict("records")]]
    active=any(any(float(x)!=0 for x in v.values()) if isinstance(v,dict) else float(v)!=0 for v in rhos.values())
    if rule=='C5' or dabble:g=g[g.kind=='MAIN']
    if rule=='C0':g=g[g.platt>=.70].sample(frac=1,random_state=SEED)
    else:g=g.sort_values('platt',ascending=False)
    used=set()
    for _ in range(3):
        chosen=[];keys=set();players=set();counts={}
        limit=1 if rule=='C2' else size
        for attempt in range(2 if rule=='C2' else 1):
            candidates=[a for a in g.itertuples() if a.Index not in used]
            if rule=='C3' and active:
                ordered=[];remaining=candidates.copy();rng=np.random.default_rng(SEED)
                # Genz sequential Gaussian integration, common random numbers.
                # Every eligible candidate is scored by its full Gaussian joint p.
                uniforms=rng.uniform(1e-8,1-1e-8,(256,size))
                while remaining and len(ordered)<size:
                    if not ordered:scores=np.array([a.platt for a in remaining])
                    else:
                        m=len(ordered);R=np.eye(m)
                        for i in range(m):
                            for j in range(i):R[i,j]=R[j,i]=correlation(ordered[i],ordered[j],rhos)
                        eig,vec=np.linalg.eigh(R);R=(vec*np.maximum(eig,1e-7))@vec.T;sd=np.sqrt(np.diag(R));R=R/sd[:,None]/sd[None,:]
                        L=np.linalg.cholesky(R);z=np.zeros((256,m));weight=np.ones(256)
                        thresholds=ndtri([a.platt for a in ordered])
                        for j in range(m):
                            cdf=ndtr((thresholds[j]-z[:,:j]@L[j,:j])/L[j,j]);weight*=cdf
                            z[:,j]=ndtri(np.clip(uniforms[:,j]*cdf,1e-12,1-1e-12))
                        latent=z@L.T
                        cross=np.array([[correlation(a,b,rhos) for b in ordered] for a in remaining])
                        beta=np.linalg.solve(R,cross.T).T;variance=1-np.sum(beta*cross,axis=1)
                        repair=variance<1e-7
                        if repair.any():
                            cross[repair]*=np.sqrt((1-1e-7)/np.maximum(1-variance[repair],1e-7))[:,None]
                            beta=np.linalg.solve(R,cross.T).T;variance=1-np.sum(beta*cross,axis=1)
                        scores=(weight[:,None]*ndtr((ndtri([a.platt for a in remaining])[None,:]-latent@beta.T)/np.sqrt(np.maximum(variance,1e-7))[None,:])).mean(axis=0)
                    if dabble and len(ordered)==size-1 and len(set(a.team for a in ordered))==1:
                        for j,a in enumerate(remaining):
                            if a.team==ordered[0].team:scores[j]=-np.inf
                    best=int(np.argmax(scores));row=remaining.pop(best);ordered.append(row)
                    remaining=[a for a in remaining if (a.sport,a.pid,a.market)!=(row.sport,row.pid,row.market) and (not dabble or a.pid!=row.pid)]
                candidates=ordered
            for row in candidates:
                key=(row.sport,row.pid,row.market)
                if row.Index in used or key in keys or (dabble and (row.sport,row.pid) in players):continue
                if not dabble and not research_override_rules:
                    if (row.sport,row.pid) in players or counts.get(row.game,0)>=2:continue
                if counts.get(row.game,0)>=limit:continue
                if dabble and len(chosen)==size-1 and len(set(a.team for a in chosen))==1 and row.team==chosen[0].team:continue
                if rule=='C4' and any(correlation(row,b,rhos)<-.03 for b in chosen):continue
                if rule=='C3' and chosen:
                    # Greedy pairwise Gaussian joint-probability gain is evaluated below.
                    pass
                chosen.append(row);keys.add(key);players.add((row.sport,row.pid));counts[row.game]=counts.get(row.game,0)+1
                if len(chosen)==size:break
            if len(chosen)==size:break
            limit=2
        if len(chosen)<size:break
        if dabble and len(set(r.team for r in chosen))<2:break
        if not dabble and not research_override_rules and parlay_rules.combo_reasons([dict(r._asdict(), p=getattr(r, 'platt', None)) for r in chosen]):
            break  # joint Model % < 10% or EV < 0 at the fitted quote markup: no ticket (rules are never relaxed)
        from engine.leg_floor import check_slip
        guarded = [dict(r._asdict(), model_probability=float(r.platt),
                        entry_mode='hedge' if dabble and size == 16 else 'all_in') for r in chosen]
        if check_slip(guarded, 'dabble' if dabble else 'kalshi', allow_longshot=allow_longshot):
            break
        used.update(r.Index for r in chosen);out.append(pd.DataFrame([r._asdict() for r in chosen]).drop(columns='Index'))
    return out

def joint(ticket,rhos,sims=20000):
    rows=list(ticket.itertuples());n=len(rows);R=np.eye(n)
    for i in range(n):
        for j in range(i):R[i,j]=R[j,i]=correlation(rows[i],rows[j],rhos)
    if np.array_equal(R,np.eye(n)):
        distribution=np.array([1.])
        for p in ticket.platt.to_numpy():distribution=np.convolve(distribution,[p,1-p])
        return float(ticket.platt.prod()),distribution,False
    vals,vec=np.linalg.eigh(R);adjusted=bool(vals.min()<1e-8);R=(vec*np.maximum(vals,1e-8))@vec.T;sd=np.sqrt(np.diag(R));R=R/sd[:,None]/sd[None,:]
    rng=np.random.default_rng(SEED);z=rng.standard_normal((sims,n))@np.linalg.cholesky(R).T
    misses=(z>ndtri(ticket.platt.to_numpy())).sum(1)
    return float(np.mean(misses==0)),np.bincount(misses,minlength=n+1)/sims,adjusted

def _simulate_serial(d,rho_by_season):
    payouts=json.loads((ROOT/'data/dabble_payouts.json').read_text());out=[]
    for slate,g in d.dropna(subset=['platt']).groupby('slate'):
        sport=g.sport.iloc[0] if g.sport.nunique()==1 else 'pooled';season=int(g.season.iloc[0]);rhos={league:rho_by_season.get((league,int(x.season.iloc[0])),{}) for league,x in g.groupby('sport')}
        for rule in ['C0','C1','C2','C3','C4','C5']:
            for size in [10,12,16]:
                for dabble in [False,True]:
                    for ticket in select_tickets(g,size,rule,rhos,dabble):
                        pc,miss,adjusted=joint(ticket,rhos);pi=float(ticket.platt.prod());hit=int(ticket.y.min());nmiss=int((1-ticket.y).sum())
                        base=dict(slate=slate,sport=sport,season=season,rule=rule,size=size,independent=pi,copula=pc,hit=hit,psd_adjusted=adjusted,rho_in_sample=False)
                        if dabble:
                            payout=payouts['all_in'][str(size)] if size<16 else payouts['hedge']['16']['0']
                            row=dict(base,pricing='P2',roi=hit*payout-1)
                            if size==16:
                                tiers=payouts['hedge']['16'];row['hedge_ev']=sum(miss[int(k)]*v for k,v in tiers.items())-1;row['hedge_roi']=tiers.get(str(nmiss),0)-1
                            out.append(row);continue
                        decimal=1.
                        for _,group in ticket.groupby('game'):
                            if len(group)>1:pj,_,_=joint(group,rhos);decimal*=.75/max(pj,1/20000)
                            else:
                                r=group.iloc[0];decimal*=r.decimal if r.kind=='MAIN' else .955/r.p
                        out.append(dict(base,pricing='P1',roi=hit*decimal-1))
                        ask=np.clip(ticket.p.to_numpy()+.01,0,1);cost=np.prod(ask+.07*ask*(1-ask));out.append(dict(base,pricing='P3',roi=hit/cost-1))
    return pd.DataFrame(out)


def _slate_job(task):
    frame,rhos=task
    return _simulate_serial(frame,rhos)


def simulate(d,rho_by_season,workers=2):
    """Independent slate jobs; ordered map preserves serial seed semantics."""
    if workers==1:return _simulate_serial(d,rho_by_season)
    from concurrent.futures import ProcessPoolExecutor
    import multiprocessing
    tasks=((g,rho_by_season) for _,g in d.dropna(subset=['platt']).groupby('slate'))
    out=[]
    with ProcessPoolExecutor(max_workers=workers,mp_context=multiprocessing.get_context('fork')) as pool:
        for i,result in enumerate(pool.map(_slate_job,tasks,chunksize=1),1):
            out.append(result)
            if i%50==0:print('Ticket slates completed',i,flush=True)
    return pd.concat(out,ignore_index=True) if out else pd.DataFrame()
