#!/usr/bin/env python3
"""Multi-season pretraining followed by evaluation on real Kalshi 85-95c legs."""
import json,time,math
from pathlib import Path
import numpy as np,pandas as pd,torch
from torch import nn

assert torch.cuda.is_available()
dev=torch.device("cuda")
root=Path("/root/batch20")
out=root/"transfer";out.mkdir(exist_ok=True)
start=time.time()

def market(s):
 s=str(s).lower()
 for key,vals in {
 "3pm":["tpm","3pm","3pt","three"],"pts":["pts","points"],"reb":["reb","rebounds"],
 "ast":["ast","assists"],"spread":["spread"],"total":["total"],"ml":["ml","moneyline"],
 "passing":["passing","pass"],"receiving":["receiving","rec"],"rushing":["rushing","rush"]}.items():
  if s in vals:return key
 return "other"

hist=[]
for season in ["2024_25","2025_26"]:
 h=pd.read_parquet(root/f"fbq030_rows_{season}.parquet")
 h["date"]=h.date.astype(str).str[:10]
 h=h[(h.date<="2026-12-26") & h.ask.between(.85,.95) & h.y.isin([0,1])].copy()
 hist.append(pd.DataFrame(dict(date=h.date,sport=h.sport,family=h.market.map(market),
  side=h.side.str.lower(),ask=h.ask.astype(float),hit=h.y.astype(float),game=h.sport.astype(str)+":"+h.gid.astype(str))))
h=pd.concat(hist,ignore_index=True)
k=pd.read_parquet(root/"legs.parquet")
k=pd.DataFrame(dict(date=k.date,sport=k.sport,family=k.family.map(market),side=k.side.str.lower(),
 ask=k.ask.astype(float),hit=k.hit.astype(float),game=k.game,leg_type=k.leg_type))
assert h.date.max()<="2026-12-26" and k.date.max()<="2026-12-26"

sports=["NBA","NFL","NHL","NCAAB","NCAAF","MLB"]
families=["3pm","pts","reb","ast","spread","total","ml","passing","receiving","rushing","other"]
def X(d):
 a=d.ask.to_numpy(np.float32)
 cols=[a,np.log(a/(1-a)),d.side.eq("yes").to_numpy(float)]
 cols += [d.sport.eq(s).to_numpy(float) for s in sports]
 cols += [d.family.eq(f).to_numpy(float) for f in families]
 return np.stack(cols,axis=1).astype(np.float32)

def tensor(d):
 return torch.tensor(X(d),device=dev),torch.tensor(d.hit.to_numpy(np.float32),device=dev),torch.tensor(
  np.log(d.ask.to_numpy(np.float32)/(1-d.ask.to_numpy(np.float32))),device=dev)

class Net(nn.Module):
 def __init__(self,n):
  super().__init__()
  self.f=nn.Sequential(nn.Linear(n,128),nn.GELU(),nn.Dropout(.15),nn.Linear(128,128),nn.GELU(),nn.Dropout(.15),nn.Linear(128,1))
  nn.init.zeros_(self.f[-1].weight);nn.init.zeros_(self.f[-1].bias)
 def forward(self,x,o):return o+self.f(x).squeeze(-1)

def train(model,data,epochs,lr,seed):
 torch.manual_seed(seed)
 x,y,o=tensor(data)
 opt=torch.optim.AdamW(model.parameters(),lr=lr,weight_decay=.02)
 for ep in range(epochs):
  model.train()
  for ix in torch.randperm(len(data),device=dev).split(2048):
   opt.zero_grad(set_to_none=True)
   loss=nn.functional.binary_cross_entropy_with_logits(model(x[ix],o[ix]),y[ix])
   loss.backward();opt.step()
 model.eval()
 return model

rows=[];cal=[]
for cutoff,end in [("2026-10-01","2026-11-01"),("2026-11-01","2026-12-01"),("2026-12-01","2026-12-14"),("2026-12-14","2026-12-27")]:
 hp=h[h.date<cutoff]
 kt=k[k.date<cutoff]
 te=k[(k.date>=cutoff)&(k.date<end)].copy()
 if len(te)==0:continue
 predictions={n:[] for n in ["historical_only","historical_finetuned","kalshi_only"]}
 for seed in range(5):
  torch.manual_seed(seed)
  n=X(h.head(1)).shape[1]
  pre=train(Net(n).to(dev),hp,40,.0007,seed)
  fine=Net(n).to(dev);fine.load_state_dict(pre.state_dict())
  fine=train(fine,kt,8,.0002,seed+10)
  torch.manual_seed(seed+20)
  direct=train(Net(n).to(dev),kt,20,.0007,seed+20)
  with torch.no_grad():
   x,y,o=tensor(te)
   for name,m in [("historical_only",pre),("historical_finetuned",fine),("kalshi_only",direct)]:
    predictions[name].append(torch.sigmoid(m(x,o)).cpu().numpy())
  print(cutoff,"seed",seed,"elapsed",round(time.time()-start,1),flush=True)
 for name,ps in predictions.items():te[name]=np.mean(ps,axis=0)
 te["fold"]=cutoff
 cal.append(te)
 pd.concat(cal).to_parquet(out/"oos_predictions.parquet",index=False)

z=pd.concat(cal,ignore_index=True)
z["cost"]=z.ask+.07*z.ask*(1-z.ask)
z["profit"]=z.hit-z.cost
metrics={}
for name in ["historical_only","historical_finetuned","kalshi_only"]:
 metrics[name]=dict(brier=float(((z[name]-z.hit)**2).mean()),market_brier=float(((z.ask-z.hit)**2).mean()))
 for sport in ["ALL","NBA","NFL","NHL"]:
  for lo in [.85,.90]:
   for th in [0.,.01,.02,.03]:
    m=(z[name]-z.cost>=th)&(z.ask>=lo-1e-6)&~z.leg_type.eq("player_no")
    if sport!="ALL":m &= z.sport.eq(sport)
    q=z[m]
    r=dict(model=name,sport=sport,band_min=lo,threshold=th,n=int(len(q)))
    if len(q)>1:
     mu=float(q.profit.mean())
     g=(q.profit-mu).groupby(q.date).sum().to_numpy();nd=len(g)
     se=math.sqrt(nd/(nd-1)*np.square(g).sum())/len(q) if nd>1 else 0
     r.update(hit=float(q.hit.mean()),roi=float(q.profit.sum()/q.cost.sum()),t=float(mu/se) if se>0 else 0.,dates=nd)
    rows.append(r)
pd.DataFrame(rows).to_csv(out/"variants.csv",index=False)
with open(out/"multiple_testing_ledger.jsonl","w") as f:
 for i,r in enumerate(rows):f.write(json.dumps(dict(study="RUNPOD-BATCH20-TRANSFER",variant=i,**r))+chr(10))
report=dict(research_only=True,historical_rows=len(h),evaluation_rows=len(z),date_max=str(max(h.date.max(),z.date.max())),
 metrics=metrics,variants=len(rows),runtime_s=time.time()-start,
 note="Historical multi-season prices are sportsbook proxies used only for pretraining. Evaluation uses recorded Kalshi asks. Historical evaluation dates were examined in earlier research.")
(out/"report.json").write_text(json.dumps(report,indent=2))
(out/"DONE").write_text("done")
print("TRANSFER_DONE",json.dumps(report),flush=True)
