#!/usr/bin/env python3
"""Batch 20: GPU walk-forward calibration and joint-tail optimization for 85-95c pregame legs."""
import os, json, time, math, hashlib
from pathlib import Path
import numpy as np, pandas as pd, torch
from torch import nn

assert torch.cuda.is_available(), "CUDA GPU required"
dev=torch.device("cuda")
torch.manual_seed(20); np.random.seed(20)
OUT=Path("artifacts"); OUT.mkdir(exist_ok=True)
start=time.time()
d=pd.read_parquet("legs.parquet")
assert (d.date<="2026-12-26").all()
d=d[d.ask.between(.85,.95)].sort_values(["date","game","ticker","side"]).reset_index(drop=True)
print("GPU",torch.cuda.get_device_name(0),"rows",len(d),"max_date",d.date.max(),flush=True)

num=["ask","bid","steam","pre_spread","starter_rate10","is_b2b","min_mean10","minutes_cv_last_10",
"floor_gap","prior_10g_hit_rate","injury_listed","lead_min","team_open","dominant","dominance"]
base=d[num].astype(float).to_numpy()
cats=[]
for c in ["sport","family","leg_type","side"]:
 cats.append(pd.get_dummies(d[c].astype(str),prefix=c,dtype=float).to_numpy())
C=np.concatenate(cats,axis=1)
y=d.hit.to_numpy(np.float32)
ask=d.ask.to_numpy(np.float32)
cost=d.cost.to_numpy(np.float32)

def features(train):
 a=base.copy()
 med=np.array([np.nanmedian(a[train,j]) if np.isfinite(a[train,j]).any() else 0 for j in range(a.shape[1])])
 miss=~np.isfinite(a)
 a=np.where(miss,med,a)
 mu=a[train].mean(0); sd=a[train].std(0);sd[sd<1e-6]=1
 a=np.clip((a-mu)/sd,-8,8)
 return np.concatenate([a,miss.astype(float),C],axis=1).astype(np.float32)

class Net(nn.Module):
 def __init__(self,n,h,drop):
  super().__init__()
  self.net=nn.Sequential(nn.Linear(n,h),nn.GELU(),nn.Dropout(drop),nn.Linear(h,h),nn.GELU(),nn.Dropout(drop),nn.Linear(h,1))
  nn.init.zeros_(self.net[-1].weight);nn.init.zeros_(self.net[-1].bias)
 def forward(self,x,offset):
  return offset+self.net(x).squeeze(-1)

configs=[
 dict(name="small_reg",h=64,drop=.10,wd=.01,lr=.001),
 dict(name="medium_reg",h=128,drop=.20,wd=.03,lr=.0007),
 dict(name="wide_reg",h=256,drop=.30,wd=.05,lr=.0005),
 dict(name="small_lowreg",h=64,drop=.00,wd=.001,lr=.001),
]
dates=np.array(sorted(d.date.unique()))
cuts=[dates[int(len(dates)*q)] for q in [.4,.55,.7,.85]]
preds={c["name"]:np.full(len(d),np.nan,np.float32) for c in configs}
ledger=[]

def save(name,obj):
 p=OUT/name;t=p.with_suffix(p.suffix+".tmp")
 t.write_text(json.dumps(obj,indent=2,allow_nan=False));os.replace(t,p)

def cluster(values,groups):
 values=np.asarray(values,float)
 if len(values)<2:return 0.,1.
 mu=values.mean()
 g=pd.Series(values-mu).groupby(np.asarray(groups)).sum().to_numpy()
 k=len(g)
 if k<2:return 0.,1.
 se=math.sqrt(k/(k-1)*np.square(g).sum())/len(values)
 t=mu/se if se>0 else 0.
 return float(t),float(.5*math.erfc(t/math.sqrt(2)))

def stats_single(mask):
 z=d.loc[mask]
 if len(z)==0:return dict(n=0,roi=None,t=0.,p=1.)
 tg,pg=cluster(z.profit,z.game);td,pd_=cluster(z.profit,z.date)
 return dict(n=int(len(z)),games=int(z.game.nunique()),dates=int(z.date.nunique()),
 hit=float(z.hit.mean()),ask=float(z.ask.mean()),roi=float(z.profit.sum()/z.cost.sum()),
 profit_usd=float(z.profit.sum()),t=float(min(tg,td)),p=float(max(pg,pd_)))

for fi,c0 in enumerate(cuts):
 end=cuts[fi+1] if fi+1<len(cuts) else "2026-12-27"
 tr=np.where(d.date.to_numpy()<c0)[0]
 te=np.where((d.date.to_numpy()>=c0)&(d.date.to_numpy()<end))[0]
 # Last 15% of training dates are an internal validation set for early stopping.
 td=np.array(sorted(d.date.iloc[tr].unique()))
 vc=td[max(1,int(len(td)*.85))]
 fit=tr[d.date.to_numpy()[tr]<vc]; val=tr[d.date.to_numpy()[tr]>=vc]
 mask=np.zeros(len(d),bool);mask[fit]=True
 X=torch.tensor(features(mask),device=dev)
 Y=torch.tensor(y,device=dev)
 A=torch.tensor(np.log(np.clip(ask,1e-4,1-1e-4)/(1-np.clip(ask,1e-4,1-1e-4))),device=dev)
 fit_t=torch.tensor(fit,device=dev);val_t=torch.tensor(val,device=dev);te_t=torch.tensor(te,device=dev)
 for ci,cfg in enumerate(configs):
  seed_preds=[]
  for seed in range(3):
   torch.manual_seed(1000+fi*100+ci*10+seed)
   model=Net(X.shape[1],cfg["h"],cfg["drop"]).to(dev)
   opt=torch.optim.AdamW(model.parameters(),lr=cfg["lr"],weight_decay=cfg["wd"])
   best=float("inf");best_state=None;bad=0
   for epoch in range(60):
    model.train()
    perm=fit_t[torch.randperm(len(fit_t),device=dev)]
    for ix in perm.split(4096):
     opt.zero_grad(set_to_none=True)
     loss=nn.functional.binary_cross_entropy_with_logits(model(X[ix],A[ix]),Y[ix])
     loss.backward();opt.step()
    model.eval()
    with torch.no_grad():
     vl=float(nn.functional.binary_cross_entropy_with_logits(model(X[val_t],A[val_t]),Y[val_t]))
    if vl<best-1e-6:
     best=vl;bad=0;best_state={k:v.detach().clone() for k,v in model.state_dict().items()}
    else:bad+=1
    if bad>=8:break
   model.load_state_dict(best_state);model.eval()
   with torch.no_grad():
    seed_preds.append(torch.sigmoid(model(X[te_t],A[te_t])).cpu().numpy())
   print(f"fold={fi+1}/{len(cuts)} config={cfg['name']} seed={seed} epochs={epoch+1} val={best:.5f} elapsed={time.time()-start:.1f}",flush=True)
  preds[cfg["name"]][te]=np.mean(seed_preds,axis=0)
  save("progress.json",dict(fold=fi+1,config=cfg["name"],elapsed_s=time.time()-start))
 del X,Y,A
 torch.cuda.empty_cache()

preds["ensemble"]=np.mean(np.stack([preds[c["name"]] for c in configs]),axis=0)
oos=np.isfinite(preds["ensemble"])
calibration={}
for name,p in preds.items():
 pp=np.clip(p[oos],1e-6,1-1e-6); yy=y[oos]
 calibration[name]=dict(brier=float(np.mean((pp-yy)**2)),
 logloss=float(-np.mean(yy*np.log(pp)+(1-yy)*np.log(1-pp))),
 market_brier=float(np.mean((ask[oos]-yy)**2)))

preferred=~d.leg_type.eq("player_no").to_numpy()
for name,p in preds.items():
 for band,lo in [("85_95",.85),("90_95",.90)]:
  for sport in ["ALL","NBA","NFL","NHL","CORE"]:
   sm=np.ones(len(d),bool) if sport=="ALL" else (d.sport.isin(["NBA","NFL","NHL"]).to_numpy() if sport=="CORE" else d.sport.eq(sport).to_numpy())
   for th in [0.,.01,.02,.03,.05]:
    mk=oos&preferred&sm&(ask>=lo-1e-6)&((p-cost)>=th)
    ledger.append(dict(kind="single",model=name,band=band,sport=sport,threshold=th,**stats_single(mk)))
save("calibration.json",calibration)
pd.DataFrame(ledger).to_csv(OUT/"single_variants.csv",index=False)

# Joint-tail Monte Carlo: shared daily factor plus independent leg noise.
# Estimate daily residual correlation only from earlier data is approximated by
# reporting fixed sensitivity scenarios; no scenario is fit to test outcomes.
def joint_prob(p,rho,sims=20000):
 # p: candidates x legs
 pt=torch.tensor(p,dtype=torch.float32,device=dev).clamp(1e-5,1-1e-5)
 if rho==0:return np.prod(p,axis=1)
 # Gaussian copula; positive common factor increases joint success probability,
 # while a negative dependence check is handled separately below.
 z=torch.special.ndtri(pt)
 out=[]
 for chunk in z.split(256):
  common=torch.randn((sims,1),device=dev)
  eps=torch.randn((sims,chunk.shape[1]),device=dev)
  latent=math.sqrt(rho)*common+math.sqrt(1-rho)*eps
  # Use a threshold convention where success occurs below the quantile.
  out.append((latent[None,:,:]<=chunk[:,None,:]).all(dim=2).float().mean(1).cpu().numpy())
 return np.concatenate(out)

RFQ={"empirical_small_0.862":.862,"empirical_dec_0.629":.629,"stress_0.40":.40}
ticket_rows=[]
p=preds["ensemble"]
for band,lo in [("85_95",.85),("90_95",.90)]:
 for pool in ["all_preferred","dominant","positive_edge"]:
  mk=oos&preferred&(ask>=lo-1e-6)
  if pool=="dominant":mk &= d.dominant.eq(1).to_numpy()
  if pool=="positive_edge":mk &= (p>cost)
  idx=np.where(mk)[0]
  for k in [3,5,8,12]:
   records=[]
   for date,g in d.iloc[idx].groupby("date",sort=True):
    gi=g.index.to_numpy()
    # Keep the highest predicted-edge leg per game.
    order=gi[np.argsort(-(p[gi]-cost[gi]))]
    seen=set(); chosen=[]
    for i in order:
     game=d.game.iat[i]
     if game not in seen:
      seen.add(game);chosen.append(i)
     if len(chosen)>=30:break
    if len(chosen)<k:continue
    ch=np.array(chosen)
    candidates=[ch[:k]]
    for _ in range(127):
     candidates.append(np.random.choice(ch,size=k,replace=False))
    cand=np.stack(candidates)
    jp=joint_prob(p[cand],.05,sims=4096)
    mult=1/np.prod(ask[cand],axis=1)
    # Select using predicted probabilities only, before observing outcomes.
    expected=jp*mult*.862-1
    best=int(np.argmax(expected))
    for policy,j in [("top_edge",0),("joint_optimized",best)]:
     legs=cand[j]
     records.append(dict(date=date,policy=policy,win=float(np.all(y[legs]==1)),
       mult=float(mult[j]),pred=float(jp[j]),expected=float(expected[j])))
   rec=pd.DataFrame(records)
   for policy in ["top_edge","joint_optimized","joint_optimized_positive"]:
    if len(rec):
     rr=rec[rec.policy.eq("top_edge" if policy=="top_edge" else "joint_optimized")]
     if policy=="joint_optimized_positive":rr=rr[rr.expected>0]
    else:rr=rec
    for label,ratio in RFQ.items():
     row=dict(kind="ticket",band=band,pool=pool,legs=k,policy=policy,rfq=label,n=int(len(rr)))
     if len(rr):
      ret=rr.win.to_numpy()*rr.mult.to_numpy()*ratio-1
      t,pv=cluster(ret,rr.date)
      row.update(hit=float(rr.win.mean()),roi=float(ret.mean()),profit_usd=float(2.5*ret.sum()),t=t,p=pv)
     else:row.update(hit=None,roi=None,profit_usd=0.,t=0.,p=1.)
     ticket_rows.append(row)
   print(f"tickets band={band} pool={pool} legs={k} records={len(records)} elapsed={time.time()-start:.1f}",flush=True)
   pd.DataFrame(ticket_rows).to_csv(OUT/"ticket_variants.csv",index=False)

# Joint-failure diagnostics on realized out-of-sample legs.
z=d.loc[oos,["date","game","sport","hit","ask"]].copy()
z["p"]=p[oos]
daily=z.groupby("date").agg(n=("hit","size"),actual=("hit","mean"),predicted=("p","mean"))
daily.to_csv(OUT/"daily_calibration.csv")

allrows=ledger+ticket_rows
ps=np.array([r["p"] for r in allrows]);order=np.argsort(ps);q=np.ones(len(ps));prev=1.
for rank in range(len(ps)-1,-1,-1):
 i=order[rank];prev=min(prev,ps[i]*len(ps)/(rank+1));q[i]=prev
for r,v in zip(allrows,q):
 r["bh_q"]=float(v)
 r["paper_candidate"]=bool(r["roi"] is not None and r["roi"]>0 and r["n"]>=50 and r["t"]>=3 and v<=.05)
with open(OUT/"multiple_testing_ledger.jsonl","w") as f:
 for i,r in enumerate(allrows):
  f.write(json.dumps(dict(study="RUNPOD-BATCH20",variant=i,**r))+chr(10))
predout=d.loc[oos,["sport","date","game","ticker","side","ask","hit"]].copy()
for name,pp in preds.items():predout[name]=pp[oos]
predout.to_parquet(OUT/"oos_predictions.parquet",index=False)
report=dict(batch=20,research_only=True,gpu=torch.cuda.get_device_name(0),rows=len(d),
 date_min=str(d.date.min()),date_max=str(d.date.max()),runtime_s=time.time()-start,
 calibration=calibration,variants=len(allrows),paper_candidates=sum(r["paper_candidate"] for r in allrows),
 notes=["Historical research dates only; earlier studies already examined these dates.",
 "RFQ pricing is an empirical approximation, not an actual quote for each simulated ticket.",
 "Daily slates combine quotes that may have been recorded at different times.",
 "No live changes or bets."])
save("report.json",report)
(OUT/"DONE").write_text("done\n")
print("DONE",json.dumps(report),flush=True)
