#!/usr/bin/env python3
"""GPU sensitivity study: joint failures and RFQ pricing for 3-16 leg high-probability tickets."""
import json,time,math
from pathlib import Path
import numpy as np,pandas as pd,torch

assert torch.cuda.is_available()
dev=torch.device("cuda")
torch.manual_seed(21)
rng=np.random.default_rng(21)
root=Path("/root/batch20")
out=root/"joint_tail_followup";out.mkdir(exist_ok=True)
start=time.time()
rows=[]
for group in ["CORE","NBA","NFL","NHL","ALL"]:
 p=root/"suite"/group/"artifacts"/"oos_predictions.parquet"
 if not p.exists():
  print("missing",group,flush=True);continue
 d=pd.read_parquet(p)
 legs=pd.read_parquet(root/"legs.parquet",columns=["ticker","side","leg_type","dominant","cost"])
 d=d.merge(legs,on=["ticker","side"],how="left",validate="one_to_one")
 assert (d.date<="2026-12-26").all()
 d=d[~d.leg_type.eq("player_no")].copy()
 d["edge"]=d["small_reg"]-d["cost"]
 for band,lo in [("85_95",.85),("90_95",.90)]:
  for pool in ["all","dominant","positive_edge"]:
   z=d[d.ask>=lo-1e-6].copy()
   if pool=="dominant":z=z[z.dominant.eq(1)]
   if pool=="positive_edge":z=z[z.edge>0]
   z=z.sort_values(["date","edge"],ascending=[True,False]).drop_duplicates(["date","game"])
   for k in [3,5,8,12,16]:
    tickets=[]
    for date,g in z.groupby("date"):
     if len(g)<k:continue
     g=g.head(max(k,20))
     # One top-ranked ticket and several randomized tickets per day.
     tickets.append(g.head(k))
     for _ in range(3):
      tickets.append(g.iloc[rng.choice(len(g),size=k,replace=False)])
    if not tickets:continue
    P=np.stack([t.small_reg.to_numpy() for t in tickets]).astype(np.float32)
    A=np.stack([t.ask.to_numpy() for t in tickets]).astype(np.float32)
    W=np.array([float((t.hit==1).all()) for t in tickets],np.float32)
    D=np.array([t.date.iloc[0] for t in tickets])
    mult=1/np.prod(A,axis=1)
    for rho in [0.,.03,.10,.20]:
     probs=[]
     for off in range(0,len(P),128):
      pt=torch.tensor(P[off:off+128],device=dev).clamp(1e-5,1-1e-5)
      threshold=torch.special.ndtri(pt)
      sims=8192
      common=torch.randn((1,sims,1),device=dev)
      eps=torch.randn((len(pt),sims,k),device=dev)
      latent=math.sqrt(rho)*common+math.sqrt(1-rho)*eps
      probs.append((latent<=threshold[:,None,:]).all(2).float().mean(1).cpu().numpy())
     jp=np.concatenate(probs)
     for ratio in [.862,.629,.40]:
      expected=jp*mult*ratio-1
      for gate in [False,True]:
       m=expected>0 if gate else np.ones(len(P),bool)
       n=int(m.sum())
       r=dict(group=group,band=band,pool=pool,legs=k,rho=rho,rfq_ratio=ratio,positive_ev_gate=gate,n=n)
       if n:
        ret=W[m]*mult[m]*ratio-1
        mu=float(ret.mean())
        clusters=pd.Series(ret-mu).groupby(D[m]).sum().to_numpy()
        nd=len(clusters)
        se=math.sqrt(nd/(nd-1)*np.square(clusters).sum())/n if nd>1 else 0.
        r.update(predicted_hit=float(jp[m].mean()),actual_hit=float(W[m].mean()),
                 predicted_roi=float(expected[m].mean()),actual_roi=mu,
                 t=float(mu/se) if se>0 else 0.,dates=nd,
                 profit_usd=float(2.5*ret.sum()))
       rows.append(r)
   pd.DataFrame(rows).to_csv(out/"joint_tail_variants.csv",index=False)
   print(group,band,pool,k,"elapsed",round(time.time()-start,1),flush=True)

with open(out/"multiple_testing_ledger.jsonl","w") as f:
 for i,r in enumerate(rows):
  f.write(json.dumps(dict(study="RUNPOD-BATCH20-JOINT",variant=i,**r))+chr(10))
(out/"DONE").write_text(json.dumps(dict(variants=len(rows),runtime_s=time.time()-start,cutoff="2026-12-26",
 note="Research only. RFQ ratios are empirical approximations. Randomized tickets overlap.")))
print("FOLLOWUP_DONE",flush=True)
