import numpy as np, pandas as pd, math
from pathlib import Path
OUT=Path('/workspace/master-betting/research/freebuff_runs/_fbq711_work')
f3=pd.read_parquet(OUT/'f3_panel.parquet'); hist=pd.read_parquet(OUT/'hist_panel.parquet')
f3['gst_dt']=pd.to_datetime(f3['gst'],utc=True)
f3['start_s']=(f3['gst_dt']-pd.Timestamp('1970-01-01',tz='UTC')).dt.total_seconds()
hist['start_s']=np.nan; hist['game_key']=hist['gid'].astype(str); hist['gst_dt']=pd.NaT
MULT6={0:25.0,1:1.5,2:0.4}; MULT8={0:50.0,1:5.0,2:1.5}; GAP=9000

def ticket_elog(W,S,cost,p,legs):
    out=[]
    def rec(idx,B,Wcur,prob):
        if prob<=1e-12: return
        if idx==len(legs):
            out.append((prob,math.log(max(Wcur,1e-12)/W))); return
        c=cost[legs[idx]]; n=math.floor(B/c)
        if n<1:
            out.append((prob,math.log(max(Wcur,1e-12)/W))); return
        pl=p[legs[idx]]
        out.append((prob*(1-pl),math.log(max(Wcur-n*c,1e-12)/W)))
        rec(idx+1, B-n*c+n, Wcur-n*c+n, prob*pl)
    rec(0,float(S),float(W),1.0)
    return sum(pr*lg for pr,lg in out)

def dab_elog(W,S,p,ids,mult,shade=0.05):
    if ids is None or len(ids)==0 or W<=0 or S<1 or S>W: return 0.0
    dp=np.array([1.0])
    for q in p[ids]: dp=np.convolve(dp,[1-q,q])
    return sum(prob*math.log(max(W-S+S*mult.get(m,0.0)*(1-shade),1e-12)/W) for m,prob in enumerate(dp))

def build_bundle(g,dp,ask_max,is_f3,refW=10.0):
    fair=np.clip(g.fair.values+dp,1e-4,1-1e-4); cost=g.cost.values; hit=g.hit.values.astype(float)
    k=np.maximum(0,(fair-cost)/np.maximum(1e-9,1-cost))
    ok=(k>0)&(g.ask.values<=ask_max)
    gk=g.game_key.values; ts=g.start_s.values if is_f3 else np.arange(len(g),dtype=float)
    cand=np.where(ok)[0]
    top=cand[np.argsort(-k[cand])][:14]
    s_idx=top[:5]
    def best_roll(K):
        best=None; bestE=0.0
        sub=top
        if K==2:
            for ai in range(len(sub)):
                i=sub[ai]
                for bi in range(ai+1,len(sub)):
                    j=sub[bi]
                    if gk[i]==gk[j]: continue
                    if is_f3:
                        if ts[j]>=ts[i]+GAP: a,b=i,j
                        elif ts[i]>=ts[j]+GAP: a,b=j,i
                        else: continue
                        E=ticket_elog(refW,1.0,cost,fair,(a,b))
                        if E>bestE: bestE=E; best=(a,b)
                    else:
                        E1=ticket_elog(refW,1.0,cost,fair,(i,j)); E2=ticket_elog(refW,1.0,cost,fair,(j,i))
                        E,bb=(E1,(i,j)) if E1>=E2 else (E2,(j,i))
                        if E>bestE: bestE=E; best=bb
        else:
            sub=top[:10]
            for ai in range(len(sub)):
                for bi in range(ai+1,len(sub)):
                    for ci in range(bi+1,len(sub)):
                        ids=[sub[ai],sub[bi],sub[ci]]
                        if len({gk[z] for z in ids})<3: continue
                        if is_f3:
                            ids=sorted(ids,key=lambda z: ts[z])
                            if ts[ids[1]]<ts[ids[0]]+GAP or ts[ids[2]]<ts[ids[1]]+GAP: continue
                            E=ticket_elog(refW,1.0,cost,fair,tuple(ids))
                            if E>bestE: bestE=E; best=tuple(ids)
                        else:
                            import itertools
                            for perm in itertools.permutations(ids):
                                E=ticket_elog(refW,1.0,cost,fair,perm)
                                if E>bestE: bestE=E; best=perm
        return best,bestE
    r2,e2=best_roll(2); r3,e3=best_roll(3)
    band=(g.fair.values>=0.35)&(g.fair.values<=0.65)&(k>0)
    bi=np.where(band)[0]
    dmid=bi[np.argsort(-k[bi])][:6] if len(bi)>=6 else None
    emid=dab_elog(refW,1,fair,dmid,MULT6) if dmid is not None else 0.0
    # cliff dabble: band 0.75-0.92 top kelly
    band2=(g.fair.values>=0.75)&(g.fair.values<=0.92)&(k>0)
    b2=np.where(band2)[0]
    dcliff=b2[np.argsort(-k[b2])][:6] if len(b2)>=6 else None
    ecliff=dab_elog(refW,1,fair,dcliff,MULT6) if dcliff is not None else 0.0
    return dict(fair=fair,cost=cost,hit=hit,k=k,s_idx=s_idx,r2=r2,e2=e2,r3=r3,e3=e3,dmid=dmid,emid=emid,dcliff=dcliff,ecliff=ecliff)

def run_curve(panel,name,ask_max,is_f3,dp_list,W_list,nrep=3000):
    rng=np.random.default_rng(711)
    dates=sorted(panel.date.unique().astype(str))
    for dp in dp_list:
        bundles={d:build_bundle(panel[panel.date.astype(str)==d],dp,ask_max,is_f3) for d in dates}
        print(f'--- {name} dp={dp*100:.0f}pp ask<={ask_max} | tickets>0: r2={np.mean([bundles[d]["e2"]>0 for d in dates]):.2f} r3={np.mean([bundles[d]["e3"]>0 for d in dates]):.2f} dmid={np.mean([bundles[d]["emid"]>0 for d in dates]):.2f} dcliff={np.mean([bundles[d]["ecliff"]>0 for d in dates]):.2f}')
        for W in W_list:
            out={k:[] for k in ['s25','s50','s100','r2','r3','dm','dc']}
            for rep in range(nrep):
                d=dates[int(rng.integers(0,len(dates)))]; b=bundles[d]
                syn=(rng.random(len(b['hit']))<b['fair']).astype(float)
                for tag,lam in [('s25',0.25),('s50',0.5),('s100',1.0)]:
                    idx=b['s_idx']
                    if len(idx)==0:
                        Wn=W
                    else:
                        w=lam*b['k'][idx]; ss=w.sum()
                        if ss>0.95: w=w*0.95/ss
                        n=np.floor(w*W/b['cost'][idx]).astype(int)
                        Wn=W-(n*b['cost'][idx]).sum()+(n*syn[idx]).sum()
                    out[tag].append(math.log(max(Wn,1e-12)/W))
                S=max(1,int(math.floor(0.10*W))) if W>=1 else 0
                for tag,tkey,ekey in [('r2','r2','e2'),('r3','r3','e3')]:
                    if b[ekey]<=0 or b[tkey] is None or S<1: Wn=W
                    else:
                        legs=b[tkey]; n1=math.floor(S/b['cost'][legs[0]])
                        if n1<1: Wn=W
                        else:
                            W1=W-n1*b['cost'][legs[0]]+n1*syn[legs[0]]
                            if syn[legs[0]]<1: Wn=W1
                            else:
                                B=S-n1*b['cost'][legs[0]]+n1
                                Wn=W1
                                for li in legs[1:]:
                                    nn=math.floor(B/b['cost'][li])
                                    if nn<1: break
                                    Wn=Wn-nn*b['cost'][li]+nn*syn[li]
                                    B=B-nn*b['cost'][li]+nn*syn[li]
                                    if syn[li]<1: break
                    out[tag].append(math.log(max(Wn,1e-12)/W))
                for tag,ids,e,mult in [('dm',b['dmid'],b['emid'],MULT6),('dc',b['dcliff'],b['ecliff'],MULT6)]:
                    if ids is None or e<=0 or S<1: Wn=W
                    else:
                        miss=int((syn[ids]<1).sum()); Wn=W-S+S*mult.get(miss,0.0)*0.95
                    out[tag].append(math.log(max(Wn,1e-12)/W))
            print(f'  W={W:>7.0f}: s25={np.mean(out["s25"]):+.5f} s50={np.mean(out["s50"]):+.5f} s100={np.mean(out["s100"]):+.5f} r2={np.mean(out["r2"]):+.5f} r3={np.mean(out["r3"]):+.5f} dm={np.mean(out["dm"]):+.5f} dc={np.mean(out["dc"]):+.5f}')

run_curve(f3,'F3',0.92,True,[0.0,0.04,0.06,0.08],[10,25,100,1000,100000],nrep=1500)
run_curve(hist,'HIST',0.92,False,[0.0,0.04,0.06,0.08],[10,25,100,1000,100000],nrep=1000)
