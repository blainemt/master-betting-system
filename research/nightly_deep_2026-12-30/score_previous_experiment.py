#!/usr/bin/env python3
import os, json, re, collections, math
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier

I=Path(os.environ.get("AGENT37_INPUT_DIR","."))
O=Path(os.environ.get("AGENT37_OUTPUT_DIR","."))
counts=collections.Counter()

G=pd.read_parquet(I/"games.parquet")
G=G[G.final.fillna(False)&G.home_score.notna()&G.away_score.notna()].copy()
G["game_day"]=G.game_day.astype(str)
G=G[G.game_day<="2026-12-29"].drop_duplicates("game_id")
G=G.sort_values(["game_day","start_utc","game_id"]).reset_index(drop=True)

cols=["game_id","season","team_id","athlete_id","minutes","points","field_goals_made","field_goals_attempted",
 "free_throws_made","free_throws_attempted","offensive_rebounds","defensive_rebounds","steals","assists","blocks","fouls","turnovers"]
PB=pd.concat([pd.read_parquet(I/f"player_box_{s}.parquet",columns=cols) for s in range(2023,2028)],ignore_index=True)
PB=PB[PB.athlete_id.notna()&PB.team_id.notna()].copy()
for c in cols[4:]:
 PB[c]=pd.to_numeric(PB[c],errors="coerce").fillna(0)
PB=PB[PB.minutes>0].drop_duplicates(["game_id","team_id","athlete_id"])
PB["gs"]=(PB.points+.4*PB.field_goals_made-.7*PB.field_goals_attempted-.4*(PB.free_throws_attempted-PB.free_throws_made)
 +.7*PB.offensive_rebounds+.3*PB.defensive_rebounds+PB.steals+.7*PB.assists+.7*PB.blocks-.4*PB.fouls-PB.turnovers)

CONT=["transfer_share","returning_share"]
NEW=["transfer_contrib","returning_contrib","gap","transfer_early","returning_early","gap_early"]
TF=CONT+NEW

def build(G,PB):
 prev={}
 seasons=sorted(G.season.unique())
 for s in seasons:
  p=PB[PB.season==s]
  if len(p)==0: continue
  g=G[G.season==s]
  tm=collections.defaultdict(lambda:[0.,0])
  for r in g[["home_id","away_id","home_score","away_score"]].itertuples(index=False):
   m=float(r.home_score-r.away_score)
   tm[int(r.home_id)][0]+=m; tm[int(r.home_id)][1]+=1
   tm[int(r.away_id)][0]-=m; tm[int(r.away_id)][1]+=1
  agg=p.groupby("athlete_id")[["minutes","gs"]].sum()
  pt=p.groupby(["athlete_id","team_id"])["minutes"].sum().reset_index().sort_values(["athlete_id","minutes","team_id"],ascending=[True,False,True]).drop_duplicates("athlete_id").set_index("athlete_id")
  d={}
  for aid,mins,gs in zip(agg.index,agg.minutes,agg.gs):
   team=int(pt.at[aid,"team_id"])
   strength=tm[team][0]/(tm[team][1]+5) if team in tm else 0.
   val=(float(gs)*40+8*200)/(float(mins)+200)+.25*strength
   d[int(aid)]=(team,val)
  prev[int(s)+1]=d

 pmap={}
 for (gid,tid),d in PB.groupby(["game_id","team_id"],sort=False):
  pmap[(int(gid),int(tid))]=list(zip(d.athlete_id.astype("int64").tolist(),d.minutes.tolist(),d.gs.tolist()))

 elo=collections.defaultdict(lambda:1500.)
 hist={}; ng=collections.Counter(); cur={}
 out={}
 last_season=None
 for day,dayg in G.groupby("game_day",sort=True):
  s=int(dayg.season.iloc[0])
  if s!=last_season:
   if last_season is not None:
    for t in list(elo): elo[t]=1500+.75*(elo[t]-1500)
   hist={}; ng=collections.Counter(); cur={}
   last_season=s
  pv=prev.get(s,{})

  def teamfeat(t):
   h=hist.get(t)
   if not h: return np.zeros(len(TF))
   mins=collections.defaultdict(float)
   for game in h:
    for a,m in game.items(): mins[a]+=m
   total=sum(mins.values())
   if total<=0: return np.zeros(len(TF))
   ts=rs=tc=rc=gap=0.
   for a,m in mins.items():
    w=m/total
    if a in pv:
     ptm,val=pv[a]
     if ptm==t:
      rs+=w; rc+=w*(val-8)/10
     else:
      ts+=w; tc+=w*(val-8)/10
     cm,cg=cur.get(a,(0.,0.))
     now=(cg*40+8*100)/(cm+100)
     gap+=w*(val-now)/10
   early=8/(8+ng[t])
   return np.array([ts,rs,tc,rc,gap,tc*early,rc*early,gap*early])

  updates=[]
  for r in dayg.itertuples(index=False):
   h=int(r.home_id); a=int(r.away_id); gid=int(r.game_id)
   hf=teamfeat(h); af=teamfeat(a)
   ed=elo[h]-elo[a]+(0 if bool(r.neutral) else 70)
   out[gid]=(hf,af,ed)
   exp=1/(1+10**(-ed/400))
   actual=1. if r.home_score>r.away_score else 0.
   updates.append((gid,h,a,20*(actual-exp)))
  for gid,h,a,delta in updates:
   elo[h]+=delta; elo[a]-=delta
   for t in (h,a):
    players=pmap.get((gid,t),[])
    ng[t]+=1
    if players:
     hh=hist.setdefault(t,collections.deque(maxlen=5))
     hh.append({int(a_):float(m) for a_,m,_ in players})
     for a_,m,gs in players:
      cm,cg=cur.get(int(a_),(0.,0.))
      cur[int(a_)]=(cm+float(m),cg+float(gs))
 return out

F=build(G,PB)
print("features",len(F),flush=True)

# Perturb all outcomes on and after a cutoff; features through that cutoff must not change.
cutoff="2025-01-15"
G2=G.copy(); PB2=PB.copy()
future=set(G2.loc[G2.game_day>=cutoff,"game_id"].astype(int))
mask=G2.game_day>=cutoff
G2.loc[mask,["home_score","away_score"]]=G2.loc[mask,["away_score","home_score"]].to_numpy()+3
pm=PB2.game_id.isin(future)
PB2.loc[pm,"gs"]=PB2.loc[pm,"gs"]*1.7+5
F2=build(G2,PB2)
leak=0.
for r in G.loc[G.game_day<=cutoff,["game_id"]].itertuples(index=False):
 x=F[int(r.game_id)]; y=F2[int(r.game_id)]
 leak=max(leak,float(np.max(np.abs(x[0]-y[0]))),float(np.max(np.abs(x[1]-y[1]))),abs(float(x[2]-y[2])))
assert leak<1e-9,leak
del G2,PB2,F2
print("leakage",leak,flush=True)

def logit(p):
 p=np.clip(np.asarray(p,float),.001,.999)
 return np.log(p/(1-p))
def llv(y,p):
 p=np.clip(np.asarray(p,float),.001,.999); y=np.asarray(y,float)
 return -y*np.log(p)-(1-y)*np.log1p(-p)
def implied(o):
 o=pd.to_numeric(o,errors="coerce").astype(float)
 return np.where(o>0,100/(o+100),np.where(o<0,-o/(-o+100),np.nan))

def game_features(gid,market):
 hf,af,ed=F[int(gid)]
 if market=="total":
  v=hf+af
  base=[abs(ed)/100]
 else:
  v=hf-af
  base=[ed/100]
 return base+list(v[:2]),list(v[2:])

L=pd.read_parquet(I/"closing_lines.parquet").drop_duplicates("game_id")
H=G.merge(L,on="game_id",how="inner",suffixes=("","_line"))
H=H[(H.season>=2024)&(H.game_day!="2026-11-29")]

def novig(d,a,b,default=False):
 x=implied(d[a]); y=implied(d[b])
 if default:
  x=np.where(np.isfinite(x),x,.5); y=np.where(np.isfinite(y),y,.5)
 return x/(x+y)

hist={}
for market in ("moneyline","spread","total"):
 d=H.copy()
 if market=="moneyline":
  d["market_p"]=novig(d,"home_ml","away_ml")
  diff=d.home_score-d.away_score
 elif market=="spread":
  d=d[d.home_spread.notna()].copy()
  d["market_p"]=novig(d,"home_spread_odds","away_spread_odds",True)
  diff=d.home_score-d.away_score+d.home_spread
 else:
  d=d[d.total.notna()].copy()
  d["market_p"]=novig(d,"over_odds","under_odds",True)
  diff=d.home_score+d.away_score-d.total
 d=d[np.isfinite(d.market_p)&(diff!=0)].copy()
 d["y"]=(diff.loc[d.index]>0).astype(int)
 hist[market]=d.reset_index(drop=True)

def matrix(gids,market,mp):
 rows=[]
 for gid,p in zip(gids,mp):
  b,n=game_features(gid,market)
  rows.append([float(logit(p))]+b+n)
 return np.asarray(rows,float).reshape(-1,len(ALL))

def fit(X,y,cols,w=None):
 idx=[ALL.index(c) for c in cols]
 Z=X[:,idx]
 mu=Z.mean(0); sd=Z.std(0); sd[sd<1e-9]=1
 m=LogisticRegression(C=1,max_iter=2000)
 m.fit((Z-mu)/sd,y,sample_weight=w)
 return dict(cols=cols,mu=mu.tolist(),sd=sd.tolist(),coef=m.coef_[0].tolist(),intercept=float(m.intercept_[0]))

def predict(m,X):
 idx=[ALL.index(c) for c in m["cols"]]
 Z=(X[:,idx]-np.array(m["mu"]))/np.array(m["sd"])
 z=Z@np.array(m["coef"])+m["intercept"]
 return 1/(1+np.exp(-z))

def boot(d,v,cluster="gid",B=2000):
 v=np.asarray(v,float)
 g=pd.DataFrame({"g":np.asarray(d[cluster]).astype(str),"v":v}).groupby("g").v.agg(["sum","count"])
 point=float(v.mean())
 if len(g)<5: return dict(delta=point,ci=None,p=None)
 s=g["sum"].to_numpy(); n=g["count"].to_numpy()
 rng=np.random.default_rng(20261228)
 bs=[]
 for start in range(0,B,200):
  idx=rng.integers(0,len(g),(min(200,B-start),len(g)))
  bs.extend((s[idx].sum(1)/n[idx].sum(1)).tolist())
 bs=np.array(bs)
 # Centered two-sided bootstrap p-value.
 p=(1+np.sum(np.abs(bs-point)>=abs(point)))/(B+1)
 return dict(delta=point,ci=[float(x) for x in np.quantile(bs,[.025,.975])],p=float(p))

def score(d,a,b,full=True):
 if len(d)==0: return {"n":0}
 y=d.y.to_numpy(float); pa=d[a].to_numpy(float); pb=d[b].to_numpy(float)
 out=dict(n=int(len(d)),games=int(d.gid.nunique()),dates=int(d.date.nunique()),
  base_ll=float(llv(y,pa).mean()),chal_ll=float(llv(y,pb).mean()),
  base_brier=float(np.mean((pa-y)**2)),chal_brier=float(np.mean((pb-y)**2)))
 dl=llv(y,pb)-llv(y,pa); db=(pb-y)**2-(pa-y)**2
 if full:
  out.update(dll=boot(d,dl),db=boot(d,db),dll_date=boot(d,dl,"date"),db_date=boot(d,db,"date"))
 else:
  out.update(dll=dict(delta=float(dl.mean())),db=dict(delta=float(db.mean())))
 return out

out={"leakage_max_abs":leak,"historical":{},"folds":[],"kalshi":{}}
models={}
hist_preds={m:[] for m in hist}
BASE=["market","elo"]+CONT
ALL=BASE+NEW

# Real Kalshi contracts.
def key(x):
 if x is None or (isinstance(x,float) and np.isnan(x)): return ""
 x=str(x).lower().replace("saint ","st ").replace("state","st")
 return re.sub("[^a-z0-9]","",x)
GD={str(int(r.game_id)):r for r in G.itertuples(index=False)}
def names(g,side):
 return {key(getattr(g,side+"_"+n)) for n in ("name","display","abbr")}-{""}

K=pd.read_parquet(I/"kalshi_pregame_prices.parquet").iloc[0:0]
krows=[]

# Add later forward-tracker CBB contracts not present in the archive.
seen={r["ticker"] for r in krows}
# Later captured real Kalshi quotes, with native binary Kalshi settlements.
if (I/"settled_last_pretip.parquet").exists():
 import gzip, urllib.request, urllib.parse, time
 from concurrent.futures import ThreadPoolExecutor
 C=pd.read_parquet(I/"settled_last_pretip.parquet")
 native_results={}
 with gzip.open(I/"combined_results.jsonl.gz","rt") as f:
  for l in f:
   z=json.loads(l)
   if z.get("result") in ("yes","no") and z.get("status") in ("settled","finalized","determined"):
    native_results[z["ticker"]]=z["result"]
 need=set()
 series_map={"KXNCAAMBGAME":"moneyline","KXNCAAMBSPREAD":"spread","KXNCAAMBTOTAL":"total"}
 for m in C.itertuples(index=False):
  g=GD.get(str(m.game_id))
  if g is None or m.series not in series_map or not ("2026-12-28"<=g.game_day<="2026-12-29"): continue
  if g.game_day=="2026-11-29" or m.ticker in seen: continue
  if m.ticker not in native_results: need.add("-".join(str(m.ticker).split("-")[:2]))

 def fetch(ev):
  got={}; cursor=""
  for _ in range(5):
   q={"limit":1000,"event_ticker":ev}
   if cursor: q["cursor"]=cursor
   url="https://api.elections.kalshi.com/trade-api/v2/markets?"+urllib.parse.urlencode(q)
   data=None
   for attempt in range(6):
    try:
     req=urllib.request.Request(url,headers={"User-Agent":"master-betting-research/1.0","Accept":"application/json"})
     with urllib.request.urlopen(req,timeout=30) as resp: data=json.loads(resp.read())
     break
    except Exception:
     time.sleep(1+2*attempt)
   if data is None: return ev,got,False
   for z in data.get("markets",[]):
    if z.get("result") in ("yes","no") and z.get("status") in ("settled","finalized","determined"):
     got[z["ticker"]]=z["result"]
   cursor=data.get("cursor")
   if not cursor: break
  return ev,got,True

 fetched={}; failed=[]
 with ThreadPoolExecutor(max_workers=3) as pool:
  for ev,got,ok in pool.map(fetch,sorted(need)):
   if not ok: failed.append(ev)
   fetched.update(got)
 for k,v in fetched.items():
  native_results.setdefault(k,v)
 with gzip.open(O/"capture_native_results.jsonl.gz","wt") as f:
  for k,v in fetched.items():
   f.write(json.dumps(dict(ticker=k,result=v,status="settled"))+chr(10))
 (O/"capture_fetch_errors.json").write_text(json.dumps(failed))
 counts["capture_fetch_errors"]=len(failed)

 for m in C.itertuples(index=False):
  ticker=str(m.ticker); gid=str(m.game_id); g=GD.get(gid)
  if ticker in seen or g is None or m.series not in series_map: continue
  if g.game_day=="2026-11-29": continue
  if ticker not in native_results:
   counts["capture_no_native_settlement"]+=1; continue
  if pd.Timestamp(m.observed_at)>=pd.Timestamp(g.start_utc):
   counts["capture_posttip"]+=1; continue
  bid,ask=m.yb,m.ya
  if not (pd.notna(bid) and pd.notna(ask) and 0<bid<=ask<1):
   counts["capture_bad_quote"]+=1; continue
  market=series_map[m.series]
  if market=="total": direction=1
  elif m.side in (1,-1): direction=int(m.side)
  else:
   counts["capture_unmapped"]+=1; continue
  if market=="moneyline": expected=int((g.home_score-g.away_score)*direction>0)
  elif pd.isna(m.strike):
   counts["capture_unmapped"]+=1; continue
  elif market=="spread": expected=int((g.home_score-g.away_score)*direction>float(m.strike))
  else: expected=int(g.home_score+g.away_score>float(m.strike))
  y=int(native_results[ticker]=="yes")
  if y!=expected:
   counts["capture_outcome_mismatch"]+=1; continue
  krows.append(dict(ticker=ticker,gid=gid,date=g.game_day,season=int(g.season),market=market,direction=direction,
   yes_bid=float(bid),yes_ask=float(ask),y=y,source="capture"))
  seen.add(ticker)
 print("kalshi rows including capture",len(krows),flush=True)


if (I/"tracker_rows.csv.gz").exists():
 T=pd.read_csv(I/"tracker_rows.csv.gz",dtype={"game":str})
 T=T[(T.sport=="ncaab")&T.market.isin(["moneyline","spread","total"])]
 for m in T.itertuples(index=False):
  gid=str(m.game); g=GD.get(gid)
  if g is None or m.ticker in seen: continue
  if g.game_day=="2026-11-29": continue
  if pd.isna(m.bid) or not (0<m.bid<=m.ask<1): 
   counts["tracker_bad_quote"]+=1; continue
  market=m.market
  suffix=str(m.ticker).split("-")[-1]
  if market=="total":
   direction=1
   line=float(m.threshold) if pd.notna(m.threshold) else np.nan
   # Tracker threshold semantics are not assumed; use recorded outcome only after checking both conventions below.
   expected=None
  else:
   code=re.sub(r"\d+$","",suffix) if market=="spread" else suffix
   h=key(code)==key(g.home_abbr); a=key(code)==key(g.away_abbr)
   if h==a:
    counts["tracker_unmapped"]+=1; continue
   direction=1 if h else -1
  yes=int(m.y) if m.side=="yes" else 1-int(m.y)
  if market=="moneyline":
   expected=int((g.home_score-g.away_score)*direction>0)
  elif market=="spread":
   mm=re.search(r"(\d+)$",suffix)
   if not mm: counts["tracker_unmapped"]+=1; continue
   expected=int((g.home_score-g.away_score)*direction>float(mm.group(1))-.5)
  else:
   mm=re.search(r"(\d+)$",suffix)
   if not mm: counts["tracker_unmapped"]+=1; continue
   expected=int(g.home_score+g.away_score>float(mm.group(1))-.5)
  if yes!=expected:
   counts["tracker_outcome_mismatch"]+=1; continue
  if m.side=="yes": yb,ya=float(m.bid),float(m.ask)
  else: yb,ya=1-float(m.ask),1-float(m.bid)
  krows.append(dict(ticker=m.ticker,gid=gid,date=g.game_day,season=int(g.season),market=market,direction=direction,
    yes_bid=yb,yes_ask=ya,y=yes,source="tracker"))
  seen.add(m.ticker)

KD=pd.DataFrame(krows)
# One moneyline contract per game, preferring the home contract.
ml=KD[KD.market=="moneyline"].sort_values(["gid","direction","ticker"],ascending=[True,False,True]).drop_duplicates("gid")
KD=pd.concat([ml,KD[KD.market!="moneyline"]],ignore_index=True)
KD=KD[KD.season.isin([2025,2026,2027])].reset_index(drop=True)

def canonical(d,market):
 mid=(d.yes_bid.to_numpy()+d.yes_ask.to_numpy())/2
 home=d.direction.to_numpy()==1
 cp=np.where(home,mid,1-mid)
 cy=np.where(home,d.y.to_numpy(),1-d.y.to_numpy())
 return matrix(d.gid,market,cp),cy,home

def apply(model,X,home):
 p=predict(model,X)
 return np.where(home,p,1-p)

def fee(a): return np.ceil(np.round(.07*a*(1-a)*100,9))/100

def roi(d,col):
 if len(d)==0: return {"n":0}
 bets=[]
 for side in ("yes","no"):
  a=d.yes_ask.to_numpy() if side=="yes" else 1-d.yes_bid.to_numpy()
  p=d[col].to_numpy() if side=="yes" else 1-d[col].to_numpy()
  y=d.y.to_numpy() if side=="yes" else 1-d.y.to_numpy()
  cost=a+fee(a)
  sel=p>cost
  bets.append(pd.DataFrame(dict(gid=d.gid.to_numpy()[sel],date=d.date.to_numpy()[sel],cost=cost[sel],profit=(y-cost)[sel],y=y[sel])))
 b=pd.concat(bets,ignore_index=True)
 if len(b)==0: return dict(n=0,roi=None)
 out=dict(n=int(len(b)),games=int(b.gid.nunique()),cost=float(b.cost.sum()),profit=float(b.profit.sum()),
   roi=float(b.profit.sum()/b.cost.sum()),hit=float(b.y.mean()))
 for cl in ("gid","date"):
  g=b.groupby(cl)[["profit","cost"]].sum()
  if len(g)>=5:
   rng=np.random.default_rng(20261228); vals=[]
   pr=g.profit.to_numpy(); co=g.cost.to_numpy()
   for start in range(0,2000,200):
    idx=rng.integers(0,len(g),(200,len(g)))
    vals.extend((pr[idx].sum(1)/co[idx].sum(1)).tolist())
   out["ci_"+cl]=[float(x) for x in np.quantile(vals,[.025,.975])]
 return out


frozen=json.loads((I/"previous_frozen_experiment.json").read_text())
assert frozen["trained_seasons"]==[2024,2025,2026]
PG=pd.read_parquet(I/"previous_games.parquet")
PG=PG[PG.final.fillna(False)&PG.home_score.notna()&PG.away_score.notna()]
previous_ids=set(PG.loc[PG.game_day.astype(str)<="2026-12-27","game_id"].astype(str))

forward=[]
for market in ("moneyline","spread","total"):
 d=KD[(KD.market==market)&(KD.date>="2026-12-28")&(KD.date<="2026-12-29")].copy()
 if len(d)==0: continue
 overlap=set(d.gid.astype(str)) & previous_ids
 assert not overlap
 X,cy,home=canonical(d,market)
 m=frozen["models"][market]
 d["baseline"]=apply(m["baseline"],X,home)
 d["challenger"]=apply(m["challenger"],X,home)
 d["calibrated"]=apply(m["market"],X,home)
 forward.append(d)

out=dict(source="research/nightly_deep_2026-12-28/frozen_experiment.json",window=["2026-12-28","2026-12-29"],
 leakage_max_abs=leak,counts=dict(counts))
if forward:
 KPF=pd.concat(forward,ignore_index=True)
 assert not (set(KPF.gid.astype(str)) & previous_ids)
 out["gid_overlap"]=0
 def report(d):
  d=d.copy(); d["mid"]=(d.yes_bid+d.yes_ask)/2
  return dict(challenger_vs_baseline=score(d,"baseline","challenger"),
   challenger_vs_calibrated_market=score(d,"calibrated","challenger",False),
   challenger_vs_yes_ask=score(d,"yes_ask","challenger"),
   challenger_vs_mid=score(d,"mid","challenger",False),
   roi_baseline=roi(d,"baseline"),roi_challenger=roi(d,"challenger"))
 out["pooled"]=report(KPF)
 out["market"]={m:report(d) for m,d in KPF.groupby("market")}
 out["daily"]={str(m):report(d) for m,d in KPF.groupby("date")}
 KPF.to_csv(O/"previous_experiment_predictions.csv.gz",index=False,compression="gzip")
else:
 out["pooled"]={"n":0}; out["gid_overlap"]=0
(O/"previous_experiment_forward.json").write_text(json.dumps(out,indent=1,default=str))
print(json.dumps(dict(forward_contracts=sum(len(d) for d in forward),counts=dict(counts))))
