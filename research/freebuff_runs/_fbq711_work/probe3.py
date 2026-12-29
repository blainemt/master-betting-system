import numpy as np, pandas as pd, math
from pathlib import Path
OUT=Path('/workspace/master-betting/research/freebuff_runs/_fbq711_work')
f3=pd.read_parquet(OUT/'f3_panel.parquet')
f3['gst_dt']=pd.to_datetime(f3['gst'],utc=True)
f3['start_s']=(f3['gst_dt']-pd.Timestamp('1970-01-01',tz='UTC')).dt.total_seconds()
dates=sorted(f3.date.unique())
GAP=9000
MULT6={0:25.0,1:1.5,2:0.4}
MULT8={0:50.0,1:5.0,2:1.5}

def ticket_elog(W, S, cost, p, legs, attr=0.0):
    # exact expectation for deterministic sequential rollover, independent legs, integer contracts
    if W<=0 or S<1: return 0.0
    c1=cost[legs[0]]; n1=math.floor(S/c1)
    if n1<1: return 0.0
    # branch leg1 miss
    out=[]
    def rec(li, Wcur, prob):
        if prob<=0: return
        if li>=len(legs):
            out.append((prob, math.log(Wcur/W))); return
        c=cost[legs[li]]; n=math.floor(S/c) if li==0 else math.floor(proceeds/c)
        # need proceeds at wave start = Wcur - (W - risk_budget?) hmm track wave budget separately
    # simpler recursive using wave budget B_wave starting S; wealth W; after each leg:
    def rec2(idx, B, Wcur, prob):
        if prob<=1e-12: return
        if idx==len(legs):
            out.append((prob, math.log(max(Wcur,1e-12)/W))); return
        c=cost[legs[idx]]; n=math.floor(B/c)
        if n<1:
            out.append((prob, math.log(max(Wcur,1e-12)/W))); return
        pl=p[legs[idx]]
        # miss
        rec2(idx+1, 0.0, Wcur - n*c, prob*(1-pl)) if False else None
        # if miss, cannot continue; wealth loses n*c from wave budget; B unspent remains in Wcur already? 
        # Accounting: Wcur includes B unspent (cash). Spending n*c reduces Wcur by n*c; payout n if hit increases Wcur by n.
        # On miss: final W = Wcur - n*c; cash remainder B - n*c stays in Wcur -> correct since we only subtract cost.
        out.append((prob*(1-pl), math.log(max(Wcur - n*c,1e-12)/W)))
        # hit: Wnext=Wcur - n*c + n; wave budget proceeds = B - n*c + n
        Bn = B - n*c + n
        rec2(idx+1, Bn, Wcur - n*c + n, prob*pl)
    rec2(0, float(S), float(W), 1.0)
    return sum(pr*lg for pr,lg in out)

def dab_elog(W,S,p,ids,mult,shade=0.05):
    if ids is None or W<=0 or S<1 or S>W: return 0.0
    ps=p[ids]
    # distribution of misses via DP
    dp=np.array([1.0])
    for q in ps:
        dp=np.convolve(dp,[1-q,q])  # index misses count
    el=0.0
    for m,prob in enumerate(dp):
        pay=S*mult.get(m,0.0)*(1-shade)
        el+=prob*math.log(max(W-S+pay,1e-12)/W)
    return el

def build_day(g, dp):
    fair=np.clip(g.fair.values+dp,1e-4,1-1e-4); cost=g.cost.values; hit=g.hit.values.astype(float)
    k=np.maximum(0,(fair-cost)/np.maximum(1e-9,1-cost))
    gk=g.game_key.values; ts=g.start_s.values
    positive=np.where(k>0)[0]
    top=positive[np.argsort(-k[positive])][:14]
    # singles top5
    s_idx=top[:5]
    def find_best(K,subset):
        best=None; bestE=0.0
        n=len(subset)
        if n<K: return None,0.0
        if K==2:
            for ai in range(n):
                i=subset[ai]
                for bi in range(ai+1,n):
                    j=subset[bi]
                    if gk[i]==gk[j]: continue
                    if ts[j]>=ts[i]+GAP: l1,l2=i,j
                    elif ts[i]>=ts[j]+GAP: l1,l2=j,i
                    else: continue
                    E=ticket_elog(10.0,1.0,cost,fair,(l1,l2))
                    if E>bestE: bestE=E; best=(l1,l2)
        else:
            sub=subset[:12]
            for ai in range(len(sub)):
                for bi in range(ai+1,len(sub)):
                    for ci in range(bi+1,len(sub)):
                        ids=sorted([sub[ai],sub[bi],sub[ci]], key=lambda z: ts[z])
                        i,j,l=ids
                        if len({gk[i],gk[j],gk[l]})<3: continue
                        if ts[j]<ts[i]+GAP or ts[l]<ts[j]+GAP: continue
                        E=ticket_elog(10.0,1.0,cost,fair,(i,j,l))
                        if E>bestE: bestE=E; best=(i,j,l)
        return best,bestE
    r2,e2=find_best(2,top)
    r3,e3=find_best(3,top)
    # dabble mid: fair 0.35-0.65, top k
    band=(fair>=0.35)&(fair<=0.65)&(k>0)
    bidx=np.where(band)[0]
    dmid=bidx[np.argsort(-k[bidx])][:6] if len(bidx)>=6 else None
    emid=dab_elog(10,1,fair,dmid,MULT6) if dmid is not None else 0.0
    d8=np.where(band)[0]
    dmid8=d8[np.argsort(-k[d8])][:8] if len(d8)>=8 else None
    emid8=dab_elog(10,1,fair,dmid8,MULT8) if dmid8 is not None else 0.0
    cliff=np.where(k>0)[0]; cliff=cliff[np.argsort(-k[cliff])][:6] if len(cliff)>=6 else None
    ecliff=dab_elog(10,1,fair,cliff,MULT6) if cliff is not None else 0.0
    return dict(fair=fair,cost=cost,hit=hit,k=k,s_idx=s_idx,r2=r2,r3=r3,e2=e2,e3=e3,dmid=dmid,emid=emid,dmid8=dmid8,emid8=emid8,ecliff=ecliff,top=top)

def sim_roll(W,S,cost,syn,legs):
    if legs is None or W<=0 or S<1: return W
    n=math.floor(S/cost[legs[0]])
    if n<1: return W
    Wn=W - n*cost[legs[0]] + n*syn[legs[0]]
    if syn[legs[0]]<1: return Wn
    B=S - n*cost[legs[0]] + n
    for li in legs[1:]:
        nn=math.floor(B/cost[li])
        if nn<1: break
        Wn=Wn - nn*cost[li] + nn*syn[li]
        B=B - nn*cost[li] + nn*syn[li]
        if syn[li]<1: break
    return Wn

rng=np.random.default_rng(7)
for dp in [0.0,0.02,0.04,0.06,0.08]:
    bundles={}
    for d in dates:
        bundles[d]=build_day(f3[f3.date==d],dp)
    ed=[np.mean([b['dmid'] is not None and b['emid']>0 for b in bundles.values()])]
    # selection quality summary
    print(f"dp={dp*100:.0f} days roll2>0 {np.mean([bundles[d]['e2']>0 for d in dates]):.2f} roll3>0 {np.mean([bundles[d]['e3']>0 for d in dates]):.2f} dabmid>0 {np.mean([bundles[d]['emid']>0 for d in dates]):.2f} dab8>0 {np.mean([bundles[d]['emid8']>0 for d in dates]):.2f}")
    for W in [10,25,50,100,1000,10000,1e6]:
        vals={k:[] for k in ['s25','s100','r2','r3','dm','d8','dc']}
        for rep in range(4000):
            d=dates[int(rng.integers(0,len(dates)))]; b=bundles[d]
            syn=(rng.random(len(b['hit']))<b['fair']).astype(float)
            # singles lam .25 and 1.0
            for tag,lam in [('s25',0.25),('s100',1.0)]:
                idx=b['s_idx']
                if len(idx)==0 or W<=0: Wn=W
                else:
                    kk=b['k'][idx]; w=np.minimum(lam*kk,0.20); ss=w.sum()
                    if ss>0.5: w=w*0.5/ss
                    n=np.floor(w*W/b['cost'][idx]).astype(int)
                    Wn=W-(n*b['cost'][idx]).sum()+(n*syn[idx]).sum()
                vals[tag].append(math.log(max(Wn,1e-12)/W))
            S=max(1,int(math.floor(0.10*W))) if W>=1 else 0
            if b['e2']>0:
                Wn=sim_roll(W,S,b['cost'],syn,b['r2'])
            else: Wn=W
            vals['r2'].append(math.log(max(Wn,1e-12)/W))
            if b['e3']>0:
                Wn=sim_roll(W,S,b['cost'],syn,b['r3'])
            else: Wn=W
            vals['r3'].append(math.log(max(Wn,1e-12)/W))
            # dabble mid if elog>0
            for tag,ids,e,mult in [('dm',b['dmid'],b['emid'],MULT6),('d8',b['dmid8'],b['emid8'],MULT8)]:
                if ids is None or e<=0 or S<1: Wn=W
                else:
                    miss=int((syn[ids]<1).sum()); Wn=W-S+S*mult.get(miss,0)*0.95
                vals[tag].append(math.log(max(Wn,1e-12)/W))
            vals['dc'].append(0)
        print(f"  W={W:>8.0f}: s.25={np.mean(vals['s25']):+.5f} s1={np.mean(vals['s100']):+.5f} r2={np.mean(vals['r2']):+.5f} r3={np.mean(vals['r3']):+.5f} d6mid={np.mean(vals['dm']):+.5f} d8mid={np.mean(vals['d8']):+.5f}")
