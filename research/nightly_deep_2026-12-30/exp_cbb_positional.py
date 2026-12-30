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

STAT=["points","rebounds","turnovers"]
cols=["game_id","season","team_id","athlete_id","minutes"]+STAT+["athlete_position_abbreviation"]
PB=pd.concat([pd.read_parquet(I/f"player_box_{s}.parquet",columns=cols) for s in range(2023,2028)],ignore_index=True)
PB=PB[PB.athlete_id.notna()&PB.team_id.notna()].copy()
for c in ["minutes"]+STAT:
 PB[c]=pd.to_numeric(PB[c],errors="coerce").fillna(0)
PB=PB[PB.minutes>0].drop_duplicates(["game_id","team_id","athlete_id"])

def position(x):
 x=str(x).upper().strip()
 if x in ("G","PG","SG","G-F","PG-SG"): return 0
 if x in ("F","SF","PF","F-G","F-C"): return 1
 if x in ("C","C-F"): return 2
 return -1
PB["pos"]=PB.athlete_position_abbreviation.map(position)

CONT=["offense_points","opponent_defense","opponent_rebound_allow","opponent_turnover_force"]
NEW=["pos_points","pos_rebounds","pos_turnovers","pos_points_early","pos_rebounds_early","pos_turnovers_early"]
TF=CONT+NEW

def build(G,PB,return_state=False):
 pmap={}
 for (gid,tid),d in PB.groupby(["game_id","team_id"],sort=False):
  pmap[(int(gid),int(tid))]=[
   (int(a),float(m),np.array([p,r,t],float),int(pos))
   for a,m,p,r,t,pos in zip(d.athlete_id,d.minutes,d.points,d.rebounds,d.turnovers,d.pos)]

 # Arrays below are stat x position (G, F, C).
 league=np.array([[31.,32.,10.],[12.,15.,6.],[6.,4.5,1.5]])
 players={}
 offense={}; defense={}; rotation={}; ng=collections.Counter()
 elo=collections.defaultdict(lambda:1500.)
 out={}
 last_season=None

 def expected(t):
  o=offense.get(t)
  if o is None: return league.copy()
  return (o[1]+3*league)/(o[0]+3)

 def defstate(t):
  d=defense.get(t)
  if d is None: return np.zeros((3,3))
  return d[1]/(d[0]+5)

 def shares(t):
  h=rotation.get(t)
  if not h: return league/league.sum(axis=1,keepdims=True)
  mins=collections.defaultdict(float)
  for game in h:
   for a,m,pos in game: mins[a]+=m
  posmins={(a):pos for game in h for a,m,pos in game}
  v=np.zeros((3,3))
  rates=league.sum(axis=1)/200.
  for a,m in mins.items():
   pl=players.get(a)
   pos=pl["pos"] if pl is not None and pl["pos"]>=0 else posmins[a]
   if pos<0: continue
   rate=((pl["stats"]+60*rates)/(pl["minutes"]+60)) if pl is not None else rates
   v[:,pos]+=m*rate
  sh=league/league.sum(axis=1,keepdims=True)
  for k in range(3):
   if v[k].sum()>0: sh=sh.copy(); sh[k]=v[k]/v[k].sum()
  return sh

 def matchup(t,opp):
  ex=expected(t); ds=defstate(opp); sh=shares(t)
  ls=league/league.sum(axis=1,keepdims=True)
  overall=ds.sum(axis=1)
  scaled_def=overall/np.array([10.,5.,3.])
  diff=(sh*ds).sum(axis=1)-(ls*ds).sum(axis=1)
  diff=diff/np.array([10.,5.,3.])
  early=8/(8+min(ng[t],ng[opp]))
  return np.r_[(ex[0].sum()-73)/10,scaled_def[0],scaled_def[1],scaled_def[2],diff,diff*early]

 for day,dayg in G.groupby("game_day",sort=True):
  s=int(dayg.season.iloc[0])
  if s!=last_season:
   if last_season is not None:
    for t in list(elo): elo[t]=1500+.75*(elo[t]-1500)
    for d in (offense,defense):
     for t in d:
      d[t][0]*=.4; d[t][1]*=.4
    for pl in players.values():
     pl["minutes"]*=.6; pl["stats"]*=.6
   ng=collections.Counter()
   last_season=s

  updates=[]
  for r in dayg.itertuples(index=False):
   h=int(r.home_id); a=int(r.away_id); gid=int(r.game_id)
   ed=elo[h]-elo[a]+(0 if bool(r.neutral) else 70)
   out[gid]=(matchup(h,a),matchup(a,h),ed)
   exp=1/(1+10**(-ed/400))
   actual=1. if r.home_score>r.away_score else 0.
   updates.append((gid,h,a,20*(actual-exp)))

  # Compute every residual before updating any same-day state.
  box_updates=[]
  for gid,h,a,delta in updates:
   for t,opp in ((h,a),(a,h)):
    plrows=pmap.get((gid,t),[])
    if not plrows: continue
    v=np.zeros((3,3)); rot=[]
    for aid,m,st,pos in plrows:
     pp=players.get(aid)
     use=pp["pos"] if pp is not None and pp["pos"]>=0 else pos
     rot.append((aid,m,use))
     if use>=0: v[:,use]+=st
    box_updates.append((t,opp,v,rot,plrows))

  for gid,h,a,delta in updates:
   elo[h]+=delta; elo[a]-=delta
   ng[h]+=1; ng[a]+=1

  residual_updates=[]
  new_players=[]
  for t,opp,v,rot,plrows in box_updates:
   residual_updates.append((opp,v-expected(t)))
  for t,opp,v,rot,plrows in box_updates:
   o=offense.setdefault(t,[0.,np.zeros((3,3))])
   o[0]=.9*o[0]+1; o[1]=.9*o[1]+v
   rotation.setdefault(t,collections.deque(maxlen=5)).append(rot)
   league=.9999*league+.0001*v
   for aid,m,st,pos in plrows:
    pl=players.setdefault(aid,dict(pos=-1,minutes=0.,stats=np.zeros(3)))
    pl["minutes"]=.95*pl["minutes"]+m
    pl["stats"]=.95*pl["stats"]+st
    if pos>=0: pl["pos"]=pos
  for opp,res in residual_updates:
   d=defense.setdefault(opp,[0.,np.zeros((3,3))])
   d[0]=.95*d[0]+1; d[1]=.95*d[1]+res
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
for c in STAT:
 PB2[c]=PB2[c].astype(float)
 PB2.loc[pm,c]=PB2.loc[pm,c]*1.7+5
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
 n=len(CONT)
 if market=="total":
  v=hf+af
  base=[abs(ed)/100]
 else:
  v=hf-af
  base=[ed/100]
 return base+list(v[:n]),list(v[n:])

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

BASE=["market","elo"]+CONT
ALL=BASE+NEW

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
for market,d in hist.items():
 X=matrix(d.game_id,market,d.market_p)
 for test in (2025,2026,2027):
  tr=(d.season<test).to_numpy(); te=(d.season==test).to_numpy()
  if tr.sum()==0 or te.sum()==0: continue
  overlap=set(d.loc[tr,"game_id"])&set(d.loc[te,"game_id"])
  assert not overlap
  assert d.loc[tr,"game_day"].max()<d.loc[te,"game_day"].min()
  y=d.y.to_numpy()
  base=fit(X[tr],y[tr],BASE); chal=fit(X[tr],y[tr],ALL); mk=fit(X[tr],y[tr],["market"])
  gb=HistGradientBoostingClassifier(max_depth=3,max_iter=100,learning_rate=.05,min_samples_leaf=100,l2_regularization=10,random_state=20261230)
  gb.fit(X[tr],y[tr])
  z=pd.DataFrame(dict(gid=d.loc[te,"game_id"].astype(str).to_numpy(),date=d.loc[te,"game_day"].to_numpy(),
    season=test,y=y[te],raw=d.loc[te,"market_p"].to_numpy(),
    calibrated=predict(mk,X[te]),baseline=predict(base,X[te]),challenger=predict(chal,X[te]),
    boosting=gb.predict_proba(X[te])[:,1]))
  hist_preds[market].append(z)
  models[(market,test)]=(base,chal,mk)
  out["folds"].append(dict(market=market,test_season=test,train_n=int(tr.sum()),test_n=int(te.sum()),
    train_games=int(d.loc[tr,"game_id"].nunique()),test_games=int(d.loc[te,"game_id"].nunique()),gid_overlap=len(overlap),
    challenger_coef=dict(zip(ALL,chal["coef"]))))
  print(market,test,int(tr.sum()),int(te.sum()),flush=True)
 P=pd.concat(hist_preds[market],ignore_index=True)
 hist_preds[market]=P
 out["historical"][market]={}
 for s,z in list(P.groupby("season"))+[("pooled",P)]:
  out["historical"][market][str(s)]=dict(challenger_vs_baseline=score(z,"baseline","challenger"),
    challenger_vs_raw=score(z,"raw","challenger",False),
    boosting_vs_baseline=score(z,"boosting","baseline",full=(s=="pooled")))
 early=P[P.date.str[5:7].isin(["11","12"])]
 out["historical"][market]["nov_dec"]=dict(challenger_vs_baseline=score(early,"baseline","challenger",False))

# Real Kalshi contracts.
def key(x):
 if x is None or (isinstance(x,float) and np.isnan(x)): return ""
 x=str(x).lower().replace("saint ","st ").replace("state","st")
 return re.sub("[^a-z0-9]","",x)
GD={str(int(r.game_id)):r for r in G.itertuples(index=False)}
def names(g,side):
 return {key(getattr(g,side+"_"+n)) for n in ("name","display","abbr")}-{""}

K=pd.read_parquet(I/"kalshi_pregame_prices.parquet")
K=K[K.series.isin(["KXNCAAMBGAME","KXNCAAMBSPREAD","KXNCAAMBTOTAL"])&(K.horizon=="last")].copy()
krows=[]
for m in K.itertuples(index=False):
 gid=str(m.game_id)
 g=GD.get(gid)
 if g is None: counts["kalshi_no_final_game"]+=1; continue
 if g.game_day=="2026-11-29": counts["kalshi_excluded_nov29"]+=1; continue
 if m.result not in ("yes","no"): continue
 try:
  ce=pd.Timestamp(m.candle_end_utc); st=pd.Timestamp(g.start_utc)
  if ce.tzinfo is None: ce=ce.tz_localize("UTC")
  if ce>=st: counts["kalshi_posttip"]+=1; continue
 except Exception:
  counts["kalshi_bad_time"]+=1; continue
 bid=m.yes_bid; ask=m.yes_ask
 if not (pd.notna(bid) and pd.notna(ask) and 0<bid<=ask<1):
  counts["kalshi_bad_quote"]+=1; continue
 title=str(m.yes_sub_title)
 if m.series.endswith("TOTAL"):
  market="total"; direction=1
  if pd.isna(m.floor_strike) or not re.match(r"^Over\s+[\d.]+",title,re.I):
   counts["kalshi_unmapped"]+=1; continue
  expected=int(g.home_score+g.away_score>float(m.floor_strike))
 else:
  market="moneyline" if m.series.endswith("GAME") else "spread"
  team=title if market=="moneyline" else re.sub(r"\s+wins by\s+(?:over|more than)\s+[-\d.]+\s+points.*$","",title,flags=re.I)
  h=key(team) in names(g,"home"); a=key(team) in names(g,"away")
  if h==a:
   # Fallback to ticker suffix.
   suffix=str(m.ticker).split("-")[-1]
   code=re.sub(r"\d+$","",suffix) if market=="spread" else suffix
   h=key(code)==key(g.home_abbr); a=key(code)==key(g.away_abbr)
  if h==a:
   counts["kalshi_unmapped"]+=1; continue
  direction=1 if h else -1
  margin=(g.home_score-g.away_score)*direction
  if market=="moneyline": expected=int(margin>0)
  else:
   if pd.isna(m.floor_strike): counts["kalshi_unmapped"]+=1; continue
   expected=int(margin>float(m.floor_strike))
 y=int(m.result=="yes")
 if y!=expected:
  counts["kalshi_outcome_mismatch"]+=1; continue
 krows.append(dict(ticker=m.ticker,gid=gid,date=g.game_day,season=int(g.season),market=market,direction=direction,
   yes_bid=float(bid),yes_ask=float(ask),y=y,source="archive"))

# Add later forward-tracker CBB contracts not present in the archive.
seen={r["ticker"] for r in krows}
# Later captured real Kalshi quotes, with native binary Kalshi settlements.
if (I/"settled_last_pretip.parquet").exists():
 import gzip, urllib.request, urllib.parse, urllib.error, time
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
  if g is None or m.series not in series_map: continue
  if g.game_day=="2026-11-29" or m.ticker in seen: continue
  if m.ticker not in native_results: need.add(str(m.ticker))

 # Same native public settlement source, requested in batches of 60 tickers.
 ordered=sorted(need)
 batches=[ordered[i:i+60] for i in range(0,len(ordered),60)]

 def fetch(batch):
  got={}; ok=True
  for endpoint in ("markets",):
   todo=[t for t in batch if t not in got]
   if not todo: break
   q={"limit":1000,"tickers":",".join(todo)}
   url="https://api.elections.kalshi.com/trade-api/v2/"+endpoint+"?"+urllib.parse.urlencode(q)
   data=None
   for attempt in range(6):
    try:
     req=urllib.request.Request(url,headers={"User-Agent":"master-betting-research/1.0","Accept":"application/json"})
     with urllib.request.urlopen(req,timeout=30) as resp: data=json.loads(resp.read())
     break
    except urllib.error.HTTPError as e:
     if endpoint!="markets" and e.code in (400,404): break
     time.sleep(1+2*attempt)
    except Exception:
     time.sleep(1+2*attempt)
   if data is None:
    if endpoint=="markets": ok=False
    continue
   wanted=set(todo)
   for z in data.get("markets",[]):
    if z.get("ticker") in wanted and z.get("result") in ("yes","no") and z.get("status") in ("settled","finalized","determined"):
     got[z["ticker"]]=z["result"]
   time.sleep(.1)
  return ",".join(batch),got,ok

 fetched={}; failed=[]
 with ThreadPoolExecutor(max_workers=3) as pool:
  for ev,got,ok in pool.map(fetch,batches):
   if not ok: failed.append(ev)
   fetched.update(got)
 print("batched native fetch",len(need),"found",len(fetched),"failed batches",len(failed),flush=True)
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

kp=[]
native=[]
for market in ("moneyline","spread","total"):
 for s in (2025,2026,2027):
  d=KD[(KD.market==market)&(KD.season==s)].copy()
  if len(d)==0 or (market,s) not in models: continue
  X,cy,home=canonical(d,market)
  base,chal,mk=models[(market,s)]
  d["baseline"]=apply(base,X,home); d["challenger"]=apply(chal,X,home); d["calibrated"]=apply(mk,X,home)
  d["mid"]=(d.yes_bid+d.yes_ask)/2
  kp.append(d)
 tr=KD[(KD.market==market)&(KD.season==2026)]
 te=KD[(KD.market==market)&(KD.season==2027)].copy()
 if len(tr)>=100 and len(te)>0:
  assert not (set(tr.gid)&set(te.gid))
  X,cy,home=canonical(tr,market)
  w=1/tr.groupby("gid").gid.transform("count").to_numpy()
  b=fit(X,cy,BASE,w); c=fit(X,cy,ALL,w)
  X2,_,h2=canonical(te,market)
  te["baseline"]=apply(b,X2,h2); te["challenger"]=apply(c,X2,h2)
  native.append(te)

KP=pd.concat(kp,ignore_index=True)
def kreport(d,full=True):
 d=d.copy()
 d["mid"]=(d.yes_bid+d.yes_ask)/2
 return dict(first=str(d.date.min()),last=str(d.date.max()),
  challenger_vs_baseline=score(d,"baseline","challenger",full),
  challenger_vs_yes_ask=score(d,"yes_ask","challenger",full),
  baseline_vs_yes_ask=score(d,"yes_ask","baseline",False),
  challenger_vs_mid=score(d,"mid","challenger",False),
  roi_baseline=roi(d,"baseline"),roi_challenger=roi(d,"challenger"))

out["kalshi"]["pooled"]=kreport(KP)
for s,d in KP.groupby("season"):
 out["kalshi"][f"season_{s}"]=kreport(d)
for m,d in KP.groupby("market"):
 out["kalshi"][f"market_{m}"]=kreport(d)
for m,d in KP.groupby("source"):
 out["kalshi"][f"source_{m}"]=kreport(d,False)
if native:
 N=pd.concat(native,ignore_index=True)
 out["kalshi"]["native_2027"]=kreport(N)
 for m,d in N.groupby("market"):
  out["kalshi"][f"native_2027_{m}"]=kreport(d,False)

bands={}
for lo,hi in [(0,.2),(.2,.4),(.4,.6),(.6,.8),(1,1.01)]:
 pass
for lo,hi in [(0,.2),(.2,.4),(.4,.6),(.6,.8),(.8,1)]:
 d=KP[(KP.yes_ask>=lo)&(KP.yes_ask<hi)]
 if len(d):
  bands[f"{lo:.1f}-{hi:.1f}"]=dict(n=int(len(d)),games=int(d.gid.nunique()),hit=float(d.y.mean()),
   ask=float(d.yes_ask.mean()),baseline=float(d.baseline.mean()),challenger=float(d.challenger.mean()))
out["kalshi_price_bands"]=bands

primary={}
for m in ("moneyline","spread","total"):
 primary["historical_"+m]=out["historical"][m]["pooled"]["challenger_vs_baseline"]["dll"]["p"]
primary["kalshi_pooled"]=out["kalshi"]["pooled"]["challenger_vs_baseline"]["dll"]["p"]
order=sorted(primary,key=lambda k:primary[k])
holm={}; running=0
for i,k in enumerate(order):
 running=max(running,min(1,(len(order)-i)*primary[k]))
 holm[k]=running
out["primary_p"]=primary; out["holm"]=holm

gate={}
for m in ("moneyline","spread","total"):
 h=out["historical"][m]
 wins=sum(1 for s in ("2025","2026","2027") if s in h and h[s]["challenger_vs_baseline"]["dll"]["delta"]<0 and h[s]["challenger_vs_baseline"]["db"]["delta"]<0)
 p=h["pooled"]["challenger_vs_baseline"]
 gate[m]=dict(folds_improved_both=wins,pooled_improved_both=bool(p["dll"]["delta"]<0 and p["db"]["delta"]<0),holm_pass=bool(holm["historical_"+m]<.05))
k=out["kalshi"]["pooled"]
gate["kalshi"]=dict(
 beats_baseline=bool(k["challenger_vs_baseline"]["dll"]["delta"]<0 and k["challenger_vs_baseline"]["db"]["delta"]<0),
 beats_ask=bool(k["challenger_vs_yes_ask"]["dll"]["delta"]<0 and k["challenger_vs_yes_ask"]["db"]["delta"]<0),
 positive_roi=bool(k["roi_challenger"].get("roi") is not None and k["roi_challenger"]["roi"]>0))
out["gate"]=gate
out["shadow_candidates"]=[m for m in ("moneyline","spread","total") if gate[m]["folds_improved_both"]>=2 and gate[m]["pooled_improved_both"] and gate[m]["holm_pass"] and all(gate["kalshi"].values())]

# Feature coverage, by season.
cov={}
for s0,d in G[G.season>=2024].groupby("season"):
 arr=np.array([F[int(g)][0] for g in d.game_id]+[F[int(g)][1] for g in d.game_id])
 cov[str(s0)]=dict(games=int(len(d)),std={c:float(arr[:,TF.index(c)].std()) for c in TF},
   nonzero_matchup_share=float((np.abs(arr[:,TF.index("pos_points")])>1e-12).mean()))
out["feature_coverage"]=cov
out["counts"]=dict(counts)

season_games={int(s0):set(d.game_id.astype(int)) for s0,d in G.groupby("season")}
cross={}
for test in (2025,2026,2027):
 earlier=set().union(*[v for k,v in season_games.items() if k<test])
 cross[str(test)]=len(earlier & season_games.get(test,set()))
 assert cross[str(test)]==0
out["cross_season_gid_overlap"]=cross
recent=KP[KP.date>="2026-12-28"]
out["kalshi"]["dec28_29"]=kreport(recent,False) if len(recent) else {"n":0}

frozen=dict(live=False,trained_seasons=[2024,2025,2026],form="logistic on standardized features",models={})
for m in ("moneyline","spread","total"):
 if (m,2027) in models:
  b,c,mk=models[(m,2027)]
  frozen["models"][m]=dict(baseline=b,challenger=c,market=mk)
(O/"frozen_experiment.json").write_text(json.dumps(frozen,indent=1))
(O/"experiment_results.json").write_text(json.dumps(out,indent=1,default=str))
KP.to_csv(O/"kalshi_predictions.csv.gz",index=False,compression="gzip")
print(json.dumps(dict(counts=dict(counts),shadow_candidates=out["shadow_candidates"])),flush=True)
