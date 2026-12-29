import numpy as np, pandas as pd, math
from pathlib import Path
OUT=Path('/workspace/master-betting/research/freebuff_runs/_fbq711_work')
f3=pd.read_parquet(OUT/'f3_panel.parquet')
h=pd.read_parquet(OUT/'hist_panel.parquet')
f3['gst_dt']=pd.to_datetime(f3['gst'],utc=True)
f3['start_s']=(f3['gst_dt'] - pd.Timestamp('1970-01-01',tz='UTC')).dt.total_seconds()
print('F3 time span per date:')
sp=f3.groupby('date').start_s.agg(['min','max'])
print(((sp['max']-sp['min'])/3600).round(1).to_string())
# feasibility counts: dates with at least one pair gap>=2.5h and triple
def feas(d,gap=9000):
    games=d.drop_duplicates('game_key').sort_values('start_s')
    t=games.start_s.values
    if len(t)<2: return False,False
    pair=bool(np.max(t)-np.min(t)>=gap)
    tri=False
    for i in range(len(t)):
        j=np.searchsorted(t,t[i]+gap)
        if j<len(t):
            k=np.searchsorted(t,t[j]+gap)
            if k<len(t): tri=True;break
    return pair,tri
for nm,panel in [('F3',f3),('HIST',h)]:
    if nm=='F3':
        rs=[feas(g) for _,g in panel.groupby('date')]
        print('F3 rollover feasible dates pair/triple',sum(r[0] for r in rs),sum(r[1] for r in rs),'of',len(rs))
    print(nm,'legs/date', panel.groupby('date').size().describe()[['min','50%','max']].to_dict(),'dates',panel.date.nunique())

# helper: build bundles for delta_p on a given date and panel
def build_bundle(g, dp, hist=False, gap=9000, M=5, lam=0.25, total_cap=0.5):
    fair=np.clip(g.fair.values+dp, 1e-4, 1-1e-4)
    ask=g.ask.values; fee=g.fee.values; cost=g.cost.values; hit=g.hit.values.astype(float)
    k=np.maximum(0,(fair-cost)/np.maximum(1e-9,1-cost))
    out={'date':str(g.date.iloc[0]),'hit':hit,'fair':fair,'cost':cost}
    # singles: top M by k
    idx=np.argsort(-k)[:M]
    idx=idx[k[idx]>0]
    def sim_single(W):
        if len(idx)==0 or W<=0: return W,0.0,0.0
        kk=k[idx]; w=lam*kk
        w=np.minimum(w,0.20)
        s=w.sum()
        if s>total_cap and s>0: w=w*total_cap/s
        n=np.floor(w*W/cost[idx]).astype(int)
        if n.sum()==0: return W,0.0,0.0
        costt=float((n*cost[idx]).sum()); pay=float((n*hit[idx]).sum())
        return W-costt+pay,costt,pay
    # rollover best pair (K=2) and triple (K=3)
    def best_roll(K):
        gk=g['game_key'].values; ts=g['start_s'].values if 'start_s' in g.columns else None
        cand=np.where(fair>cost)[0]
        if len(cand)<K: return None
        cand=cand[np.argsort(-(fair[cand]/cost[cand]))][:40]
        best=None; bestscore=-1e9
        if K==2:
            for a_i in range(len(cand)):
                i=cand[a_i]
                for b_i in range(a_i+1,len(cand)):
                    j=cand[b_i]
                    if gk[i]==gk[j]: continue
                    if ts is not None:
                        if ts[j]<ts[i]: i2,j2=j,i
                        else: i2,j2=i,j
                        if ts[j2]<ts[i2]+gap: continue
                    sc=(fair[i]*fair[j])/(cost[i]*cost[j])
                    if sc>bestscore: bestscore=sc; best=(i,j)
        else:
            # greedy top triples from cand sorted; limit to 20
            c2=cand[:20]
            for a_i in range(len(c2)):
                for b_i in range(a_i+1,len(c2)):
                    for c_i in range(b_i+1,len(c2)):
                        ids=sorted([c2[a_i],c2[b_i],c2[c_i]], key=lambda z: ts[z] if ts is not None else z)
                        i,j,k3=ids
                        if len({gk[i],gk[j],gk[k3]})<3: continue
                        if ts is not None and (ts[j]<ts[i]+gap or ts[k3]<ts[j]+gap): continue
                        sc=(fair[i]*fair[j]*fair[k3])/(cost[i]*cost[j]*cost[k3])
                        if sc>bestscore: bestscore=sc; best=(i,j,k3)
        return best
    out['bundle_singles_idx']=idx
    for K in (2,3):
        out[f'roll{K}']=best_roll(K)
    # dabble mid 6 picks: fair in .35-.65 top edge
    band=(g.fair.values>=0.35)&(g.fair.values<=0.65)
    # exclude same player duplicate? keep simple
    cand=np.where(band & (fair>cost))[0]
    out['dab6_mid']=cand[np.argsort(-(fair[cand]-cost[cand]))][:6] if len(cand)>=6 else None
    cand2=np.where(fair>cost)[0]
    out['dab6_cliff']=cand2[np.argsort(-k[cand2])][:6] if len(cand2)>=6 else None
    return out

def roll_sim(W,S,cost,hit,legs,attr=0.0,rng=None):
    # legs tuple ordered; returns Wnext, cost_t, pay
    if legs is None or W<1: return W,0.0,0.0
    n1=0; ctot=0.0; pay=0.0
    # wave 1
    c1=cost[legs[0]]; n1=math.floor(S/c1)
    if n1<1: return W,0.0,0.0
    ctot+=n1*c1; pay+=n1*hit[legs[0]]
    if hit[legs[0]]<1: return W-ctot+pay,ctot,pay
    proceeds=S - n1*c1 + n1  # this wave's budget remainder + payout
    for li in legs[1:]:
        if attr>0 and rng is not None and rng.random()<attr:
            break
        c=cost[li]; nn=math.floor(proceeds/c)
        if nn<1: break
        ctot+=nn*c; pay+=nn*hit[li]; proceeds=proceeds - nn*c + nn*hit[li]
        if hit[li]<1: break
    return W-ctot+pay,ctot,pay

def dab_sim(W,S,ids,hit,fair_idx_cost_dummy,mult,shade=0.05):
    if ids is None or W<1: return W,0.0,0.0
    misses=int((hit[ids]<1).sum())
    m=mult.get(misses,0.0)*(1-shade)
    pay=S*m; S=min(S,int(math.floor(W))) if W>=1 else 0
    if S<1: return W,0.0,0.0
    pay=S*m
    return W-S+pay,S,pay

MULT6={0:25.0,1:1.5,2:0.4}
# structural expected logW per slate at fixed W grid for a sample of dates
rng=np.random.default_rng(711)
dates=sorted(f3.date.unique())
print('dates',len(dates))
# Build bundles for dp in [0,2,4,6,8]
for dp in [0.0,0.02,0.04,0.06,0.08]:
    bundles={d:build_bundle(f3[f3.date==d],dp) for d in dates}
    for lam in [0.25,1.0]:
        for W in [10,25,100,1000,10000,1000000]:
            # sample 3000 slates, for each sample draw outcomes from p=fair+dp
            es=[]; er2=[]; er3=[]; edm=[]; edc=[]; trades=0
            Nd=len(dates)
            for rep in range(2000):
                d=dates[int(rng.integers(0,Nd))]; b=bundles[d]
                u=rng.random(len(b['hit']))
                syn=(u < b['fair']).astype(float)
                # singles
                idx=b['bundle_singles_idx']; fair=b['fair']; cost=b['cost']
                if len(idx)==0: Wn=W
                else:
                    kk=np.maximum(0,(fair[idx]-cost[idx])/(1-cost[idx]))
                    w=np.minimum(lam*kk,0.20); s=w.sum()
                    if s>0.5: w=w*0.5/s
                    n=np.floor(w*W/cost[idx]).astype(int)
                    Wn=W-(n*cost[idx]).sum()+(n*syn[idx]).sum()
                es.append(math.log(max(Wn,1e-12)/W))
                # roll2
                Wn2,_,_=roll_sim(W,max(1,int(math.floor(0.10*W))),cost,syn,b['roll2'])
                er2.append(math.log(max(Wn2,1e-12)/W))
                Wn3,_,_=roll_sim(W,max(1,int(math.floor(0.10*W))),cost,syn,b['roll3'])
                er3.append(math.log(max(Wn3,1e-12)/W))
                S=max(1,int(math.floor(0.10*W)))
                if b['dab6_mid'] is None: Wdm=W
                else:
                    miss=int((syn[b['dab6_mid']]<1).sum()); Wdm=W-S+S*MULT6.get(miss,0)*0.95
                edm.append(math.log(max(Wdm,1e-12)/W))
                if b['dab6_cliff'] is None: Wdc=W
                else:
                    miss=int((syn[b['dab6_cliff']]<1).sum()); Wdc=W-S+S*MULT6.get(miss,0)*0.95
                edc.append(math.log(max(Wdc,1e-12)/W))
            print(f'dp={dp*100:.0f} lam={lam} W={W:>7}: singles={np.mean(es):+.5f} roll2={np.mean(er2):+.5f} roll3={np.mean(er3):+.5f} dabmid={np.mean(edm):+.5f} dabcliff={np.mean(edc):+.5f}')
