#!/usr/bin/env python3
import os, json, tarfile, collections, math, re, unicodedata, warnings
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit

warnings.filterwarnings("ignore")
I=Path(os.environ.get("AGENT37_INPUT_DIR",".")); O=Path(os.environ.get("AGENT37_OUTPUT_DIR","."))
STATS={"player_points":"pts","player_rebounds":"reb","player_assists":"ast","player_threes":"tpm"}
MARKETS=list(STATS)
ALIAS={"GS":"GSW","NY":"NYK","SA":"SAS","NO":"NOP","UTAH":"UTA","WSH":"WAS","PHO":"PHX","BRK":"BKN","CHA":"CHA"}
def team(x):
    s=str(x).upper().strip()
    return ALIAS.get(s,s)
def norm(x):
    s=unicodedata.normalize("NFKD",str(x)).encode("ascii","ignore").decode().lower()
    s=re.sub(r"[^a-z ]","",s.replace("-"," "))
    return " ".join(t for t in s.split() if t not in ("jr","sr","ii","iii","iv"))
def logit(p):
    p=np.clip(np.asarray(p,float),1e-4,1-1e-4); return np.log(p/(1-p))
def llv(y,p):
    p=np.clip(np.asarray(p,float),1e-4,1-1e-4); y=np.asarray(y,float)
    return -y*np.log(p)-(1-y)*np.log(1-p)

class State:
    def __init__(self):
        self.defense=collections.defaultdict(lambda: {s:0.0 for s in STATS.values()})
        self.dn=collections.defaultdict(float)
        self.league={s:[0.0,0.0] for s in STATS.values()}
        self.players={}
    def league_avg(self,s):
        a,n=self.league[s]
        return a/n if n>0 else {"pts":110.,"reb":44.,"ast":26.,"tpm":12.}[s]
    def defval(self,opp,s):
        L=self.league_avg(s)
        return ((self.defense[opp][s]+5*L)/(self.dn[opp]+5))/L-1
    def pace(self,t):
        # total points scored is stored separately under key ("for", t)
        L=self.league_avg("pts")
        f=self.defense[("for",t)]["pts"]
        a=self.defense[t]["pts"]
        n=self.dn[t]
        return ((f+a+10*L)/(n+5))/(2*L)-1
    def features(self,pid,t,opp,s):
        d=self.defval(opp,s)
        pc=(self.pace(t)+self.pace(opp))/2
        h=self.players.get((pid,s))
        if h is None or h["n"]<5:
            return d,pc,0.0,0.0,0 if h is None else h["n"]
        bd=h["cd"]/(h["vd"]+h["w"]*0.0004+1e-9)
        bp=h["cp"]/(h["vp"]+h["w"]*0.0004+1e-9)
        shrink=h["n"]/(h["n"]+15)
        bd=float(np.clip(bd*shrink,-10,10)); bp=float(np.clip(bp*shrink,-10,10))
        return d,pc,bd*d,bp*pc,h["n"]
    def update_day(self,day):
        # Compute all player residuals from pre-day state, then update.
        updates=[]
        for r in day.itertuples(index=False):
            t=r.team; opp=r.opp; pid=r.pid
            for s in STATS.values():
                v=getattr(r,s)
                if not np.isfinite(v): continue
                updates.append((pid,s,float(v),self.defval(opp,s),(self.pace(t)+self.pace(opp))/2))
        for pid,s,v,d,pc in updates:
            k=(pid,s)
            h=self.players.get(k)
            if h is None:
                self.players[k]=dict(n=1,mean=v,w=0.,cd=0.,vd=0.,cp=0.,vp=0.)
                continue
            if h["n"]>=3:
                res=float(np.clip((v-h["mean"])/(max(h["mean"],0)+1.0),-3,3))
                lam=.96
                for a in ("w","cd","vd","cp","vp"): h[a]*=lam
                h["w"]+=1
                h["cd"]+=res*d; h["vd"]+=d*d
                h["cp"]+=res*pc; h["vp"]+=pc*pc
            alpha=max(.12,1/(h["n"]+1))
            h["mean"]=(1-alpha)*h["mean"]+alpha*v
            h["n"]+=1
        agg=day.groupby(["gid","team","opp"],as_index=False)[list(STATS.values())].sum(min_count=1)
        for r in agg.itertuples(index=False):
            t=r.team; opp=r.opp
            lam=.95
            for s in STATS.values():
                v=getattr(r,s)
                if not np.isfinite(v): v=self.league_avg(s)
                self.defense[opp][s]=lam*self.defense[opp][s]+v
                self.defense[("for",t)][s]=lam*self.defense[("for",t)][s]+v
                self.league[s][0]=.9995*self.league[s][0]+v
                self.league[s][1]=.9995*self.league[s][1]+1
            self.dn[opp]=lam*self.dn[opp]+1

def build(hist):
    st=State(); out=[]
    for date,day in hist.groupby("date",sort=True):
        for r in day.itertuples(index=False):
            for mk,s in STATS.items():
                f=st.features(r.pid,r.team,r.opp,s)
                out.append((r.gid,r.pid,mk,*f))
        st.update_day(day)
    F=pd.DataFrame(out,columns=["gid","pid","market","def_allow","pace","personal_def","personal_pace","prior_n"])
    return F,st

cols=["gid","pid","date_et","season","market","player","team","opp","h","a","nv_over","actual","min","pts","reb","ast","tpm",
      "hit_no_3","p_implied_no_3"]
raw=pd.read_parquet(I/"fs_nba_base.parquet",columns=cols)
raw["gid"]=raw.gid.astype(str); raw["pid"]=raw.pid.astype(str)
raw["date"]=pd.to_datetime(raw.date_et).dt.strftime("%Y-%m-%d")
raw=raw[raw.market.isin(MARKETS)].copy()
raw["team"]=raw.team.map(team); raw["opp"]=raw.opp.map(team)

H=raw.drop_duplicates(["gid","pid"])[["gid","pid","date","season","player","team","opp","min","pts","reb","ast","tpm"]].copy()
for s in ["min","pts","reb","ast","tpm"]: H[s]=pd.to_numeric(H[s],errors="coerce")

def parse_current():
    games={}
    for arc in ["nba_current.tar.gz","nba_current_extra.tar.gz"]:
        with tarfile.open(I/arc) as tf:
            for m in tf.getmembers():
                if not m.isfile() or not m.name.endswith(".json"): continue
                try: d=json.load(tf.extractfile(m))
                except Exception: continue
                if "header" in d:
                    comp=d.get("header",{}).get("competitions",[{}])[0]
                    if not comp.get("status",{}).get("type",{}).get("completed"): continue
                    gid=Path(m.name).stem.replace("espn_nba_","")
                    date=comp.get("date"); groups=d.get("boxscore",{}).get("players",[])
                else:
                    gid=str(d.get("id") or Path(m.name).stem); date=d.get("date"); groups=d.get("players",[])
                if not date or len(groups)!=2: continue
                ts=[team(g.get("team",{}).get("abbreviation","")) for g in groups]
                if not all(ts): continue
                et=pd.Timestamp(date).tz_convert("America/New_York").strftime("%Y-%m-%d")
                rows=[]
                for j,g in enumerate(groups):
                    for grp in g.get("statistics",[]):
                        labels=grp.get("labels") or grp.get("names") or []
                        ix={l:k for k,l in enumerate(labels)}
                        for a in grp.get("athletes",[]):
                            st=a.get("stats") or []
                            if not st or a.get("didNotPlay"): continue
                            def val(l):
                                try:
                                    v=str(st[ix[l]])
                                    if l=="3PT": v=v.split("-")[0]
                                    if l=="MIN" and ":" in v: v=v.split(":")[0]
                                    return float(v)
                                except Exception: return np.nan
                            mins=val("MIN")
                            if not np.isfinite(mins) or mins<=0: continue
                            ath=a.get("athlete",{})
                            rows.append(dict(gid=gid,pid=str(ath.get("id")),date=et,season="2026-27",
                                player=ath.get("displayName",""),team=ts[j],opp=ts[1-j],min=mins,
                                pts=val("PTS"),reb=val("REB"),ast=val("AST"),tpm=val("3PT")))
                if rows and gid not in games: games[gid]=rows
    return pd.DataFrame([r for rows in games.values() for r in rows])

C=parse_current()
# Map current ESPN ids to historical ids by normalized player name.
name_to_hist={}
for r in H[["pid","player"]].drop_duplicates().itertuples(index=False):
    name_to_hist[norm(r.player)]=r.pid
hist_ids=set(H.pid)
id_overlap=len(set(C.pid)&hist_ids)
mapping={}
for r in C[["pid","player"]].drop_duplicates().itertuples(index=False):
    n=norm(r.player)
    if n in name_to_hist: mapping[r.pid]=name_to_hist[n]
    elif r.pid in hist_ids: mapping[r.pid]=r.pid
    else: mapping[r.pid]="cur_"+r.pid
C["pid"]=C.pid.map(mapping)
C=C[~C.gid.isin(set(H.gid))].copy()
C=C[C.date>H.date.max()].copy()

ALL=pd.concat([H,C],ignore_index=True).sort_values(["date","gid","pid"]).reset_index(drop=True)
F,final_state=build(ALL)

# Leakage check: perturb all outcomes on and after a chosen date; features on that date and earlier must not change.
cut_dates=sorted(H.date.unique())
cut=cut_dates[min(len(cut_dates)-1,120)]
sub=ALL[ALL.date<=cut].copy()
pert=sub.copy()
mask=pert.date==cut
for s in STATS.values(): pert.loc[mask,s]=pert.loc[mask,s]*3+7
F1,_=build(sub); F2,_=build(pert)
fc=["def_allow","pace","personal_def","personal_pace"]
leak=float(np.max(np.abs(F1[fc].to_numpy()-F2[fc].to_numpy())))
assert leak==0.0, leak

D=raw.merge(F,on=["gid","pid","market"],how="left",validate="many_to_one")
D=D[D.nv_over.notna()&(D.nv_over>0)&(D.nv_over<1)&D.actual.notna()].copy()
D["y"]=(D.actual>0).astype(int) # replaced below
# Main-line outcome: recover from the original over column.
orig=pd.read_parquet(I/"fs_nba_base.parquet",columns=["gid","pid","market","over"])
orig["gid"]=orig.gid.astype(str); orig["pid"]=orig.pid.astype(str)
orig=orig.drop_duplicates(["gid","pid","market"])
D=D.drop(columns=["y"]).merge(orig,on=["gid","pid","market"],how="left",validate="many_to_one")
D=D[D.over.isin([0,1])].copy(); D["y"]=D.over.astype(int)
D=D.dropna(subset=fc).reset_index(drop=True)

def fit_offset(X,y,offset=None,l2=10.0):
    X=np.asarray(X,float); y=np.asarray(y,float)
    off=np.zeros(len(y)) if offset is None else np.asarray(offset,float)
    def fun(w):
        z=off+X@w
        loss=np.sum(np.logaddexp(0,z)-y*z)+.5*l2*np.sum(w[1:]**2)
        g=X.T@(expit(z)-y)+l2*np.r_[0,w[1:]]
        return loss,g
    return minimize(fun,np.zeros(X.shape[1]),jac=True,method="L-BFGS-B",options={"maxiter":300}).x

GEN=["def_allow","pace"]; PER=["personal_def","personal_pace"]
def scaler(tr):
    out={}
    for m in MARKETS:
        d=tr[tr.market==m]
        out[m]={}
        for c in fc:
            sd=float(d[c].std()) if len(d)>1 else 1.
            out[m][c]=[float(d[c].mean()) if len(d) else 0.,sd if sd>1e-12 else 1.]
    return out
def Z(d,sc,cs):
    a=np.zeros((len(d),len(cs)))
    for j,c in enumerate(cs):
        mu=d.market.map(lambda m:sc[m][c][0]).to_numpy(float)
        sd=d.market.map(lambda m:sc[m][c][1]).to_numpy(float)
        a[:,j]=np.clip((d[c].to_numpy(float)-mu)/sd,-4,4)
    return a
def design(d,sc,kind,pcol="nv_over"):
    base=[np.ones(len(d)),logit(d[pcol])]
    X=np.column_stack(base+[(d.market==m).to_numpy(float) for m in MARKETS[1:]])
    if kind=="market": return X
    X=np.column_stack([X,Z(d,sc,GEN)])
    if kind=="generic": return X
    # market-specific personalized coefficients
    p=Z(d,sc,PER)
    blocks=[]
    for m in MARKETS:
        blocks.append(p*(d.market==m).to_numpy(float)[:,None])
    return np.column_stack([X,*blocks])

def fit_models(tr,ycol="y",pcol="nv_over"):
    sc=scaler(tr); models={}
    for k in ["market","generic","personal"]:
        models[k]=fit_offset(design(tr,sc,k,pcol),tr[ycol].to_numpy(float))
    return sc,models
def predict(d,sc,models,pcol="nv_over"):
    return {k:expit(design(d,sc,k,pcol)@w) for k,w in models.items()}

def boot(d,v,cluster="gid",B=2000):
    v=np.asarray(v,float)
    g=pd.DataFrame({"g":d[cluster].astype(str).to_numpy(),"v":v}).groupby("g").v.agg(["sum","count"])
    point=float(v.mean())
    if len(g)<5: return dict(value=point,ci95=None,p=None,clusters=int(len(g)))
    s=g["sum"].to_numpy(); n=g["count"].to_numpy()
    rng=np.random.default_rng(20261227); bs=[]
    for start in range(0,B,200):
        idx=rng.integers(0,len(g),(min(200,B-start),len(g)))
        bs.append(s[idx].sum(1)/n[idx].sum(1))
    b=np.concatenate(bs)
    p=float(min(1.,(2*min((b<=0).sum(),(b>=0).sum())+2)/(B+1)))
    return dict(value=point,ci95=[float(x) for x in np.quantile(b,[.025,.975])],p=p,clusters=int(len(g)))

def compare(d,a,b,ycol="y",full=True):
    if len(d)==0: return {"n":0}
    y=d[ycol].to_numpy(float); pa=d[a].to_numpy(float); pb=d[b].to_numpy(float)
    dl=llv(y,pa)-llv(y,pb); db=(pa-y)**2-(pb-y)**2
    r=dict(n=int(len(d)),games=int(d.gid.nunique()),
           ll_a=float(llv(y,pa).mean()),ll_b=float(llv(y,pb).mean()),
           brier_a=float(((pa-y)**2).mean()),brier_b=float(((pb-y)**2).mean()),
           dll=float(dl.mean()),dbrier=float(db.mean()))
    if full:
        r.update(dll_game=boot(d,dl),dbrier_game=boot(d,db),dll_date=boot(d,dl,"date"))
    return r

seasons=sorted(D.season.astype(str).unique())
D["season"]=D.season.astype(str)
res={"coverage":dict(historical_rows=int(len(raw)),scored_rows=int(len(D)),
    seasons={str(k):int(v) for k,v in D.season.value_counts().sort_index().items()},
    historical_dates=[str(H.date.min()),str(H.date.max())],
    current_games=int(C.gid.nunique()),current_player_games=int(len(C)),
    current_dates=[str(C.date.min()),str(C.date.max())] if len(C) else None,
    current_historical_id_overlap=int(id_overlap)),
    "leakage_check":dict(date=cut,max_abs_diff=leak,passed=True)}

folds=[("2024-25",["2023-24"]),("2025-26",["2023-24","2024-25"])]
res["folds"]={}; pooled=[]; altpooled=[]
for test,train in folds:
    tr=D[D.season.isin(train)].copy(); te=D[D.season==test].copy()
    assert set(tr.gid).isdisjoint(set(te.gid))
    assert tr.date.max()<te.date.min()
    sc,models=fit_models(tr)
    for k,v in predict(te,sc,models).items(): te["market_cal" if k=="market" else k]=v
    res["folds"][test]=dict(train_n=int(len(tr)),
        personal_vs_generic=compare(te,"personal","generic"),
        personal_vs_market_cal=compare(te,"personal","market_cal"),
        personal_vs_raw_market=compare(te,"personal","nv_over",full=False),
        generic_vs_market_cal=compare(te,"generic","market_cal",full=False),
        by_market={m:compare(te[te.market==m],"personal","generic",full=False) for m in MARKETS},
        coefficients=models["personal"].tolist())
    pooled.append(te)

    atr=tr.dropna(subset=["hit_no_3","p_implied_no_3"]).copy()
    ate=te.dropna(subset=["hit_no_3","p_implied_no_3"]).copy()
    atr=atr[(atr.p_implied_no_3>0)&(atr.p_implied_no_3<1)]
    ate=ate[(ate.p_implied_no_3>0)&(ate.p_implied_no_3<1)].copy()
    asc,am=fit_models(atr,"hit_no_3","p_implied_no_3")
    for k,v in predict(ate,asc,am,"p_implied_no_3").items(): ate["market_cal" if k=="market" else k]=v
    res["folds"][test]["synthetic_no_alt_3"]=compare(ate,"personal","generic","hit_no_3",full=False)
    altpooled.append(ate)

P=pd.concat(pooled,ignore_index=True)
res["pooled"]=dict(personal_vs_generic=compare(P,"personal","generic"),
    personal_vs_market_cal=compare(P,"personal","market_cal"),
    personal_vs_raw_market=compare(P,"personal","nv_over"))
AP=pd.concat(altpooled,ignore_index=True)
res["pooled"]["synthetic_no_alt_3"]=compare(AP,"personal","generic","hit_no_3")

# Freeze on completed historical seasons only.
histD=D[D.season.isin(["2023-24","2024-25","2025-26"])].copy()
sc,models=fit_models(histD)

# Incremental personalized effect beyond generic matchup features, estimated on historical training data.
# Fit generic model first; then estimate only personalized coefficients as an offset correction.
# Use out-of-fold historical predictions so the correction is not fitted to in-sample residuals.
def correction_X(d):
    p=Z(d,sc,PER)
    return np.column_stack([np.zeros(len(d)),p]+[p[:,j]*(d.market==m).to_numpy(float) for m in MARKETS[1:] for j in range(2)])
# Simpler shared correction plus market deviations.
def corrX(d):
    p=Z(d,sc,PER)
    return np.column_stack([np.zeros(len(d)),p])
corr=fit_offset(corrX(P),P.y.to_numpy(float),offset=logit(P.generic),l2=10.)
# The personalized full model is the registered challenger. Transfer its difference from generic model.
def transfer_delta(d):
    pr=predict(d,sc,models,"nv_over")
    return logit(pr["personal"])-logit(pr["generic"])

frozen=dict(scaler=sc,models={k:v.tolist() for k,v in models.items()},
            correction=corr.tolist(),trained_seasons=["2023-24","2024-25","2025-26"],live=False)
(O/"frozen_experiment.json").write_text(json.dumps(frozen,indent=1))

# Current-season real Kalshi asks.
T=pd.read_csv(I/"tracker_rows.csv.gz",dtype={"game":str})
T=T[(T.sport=="nba")&T.market.isin(MARKETS)].copy()
curF=F[F.gid.isin(set(C.gid))].copy()
C2=C[["gid","pid","date","player","team","opp"]].merge(curF,on=["gid","pid"],how="left")
C2["nplayer"]=C2.player.map(norm)
T["nplayer"]=T.player.map(norm)
T["date_et"]=pd.to_datetime(T.tip,utc=True).dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
C2=C2.drop_duplicates(["nplayer","date","market"],keep=False)
K=T.merge(C2[["nplayer","date","market","gid","pid","prior_n"]+fc],left_on=["nplayer","date_et","market"],
          right_on=["nplayer","date","market"],how="inner",suffixes=("","_cur"))
res["kalshi_coverage"]=dict(tracker_nba=int(len(T)),matched=int(len(K)),
    matched_games=int(K.gid.nunique()),dates=sorted(K.date.unique().tolist()) if len(K) else [])

def roi(d,pcol):
    a=d.ask.to_numpy(float); y=d.y.to_numpy(float); p=d[pcol].to_numpy(float)
    cost=a+np.ceil(np.round(.07*a*(1-a)*100,9))/100
    sel=p>cost
    return dict(n=int(sel.sum()),games=int(d.loc[sel,"gid"].nunique()),
        roi=float((y[sel]-cost[sel]).sum()/cost[sel].sum()) if sel.any() else None,
        profit=float((y[sel]-cost[sel]).sum()))

def kreport(d):
    if len(d)==0:return {"n":0}
    return dict(n=int(len(d)),games=int(d.gid.nunique()),
        served_adjusted_vs_served=compare(d,"p_adj","p"),
        served_adjusted_vs_ask=compare(d,"p_adj","ask"),
        ask_adjusted_vs_ask=compare(d,"ask_adj","ask"),
        served_vs_ask=compare(d,"p","ask",full=False),
        roi={c:roi(d,c) for c in ["p","p_adj","ask_adj"]},
        mean_abs_delta_logit=float(np.abs(d.delta).mean()))

if len(K):
    K["nv_over"]=np.where(K.side=="yes",K.ask,1-K.ask)
    # Difference between challenger and generic depends only slightly on the anchor.
    K["delta_over"]=transfer_delta(K)
    K["delta"]=np.where(K.side=="yes",K.delta_over,-K.delta_over)
    K["p_adj"]=expit(logit(K.p)+K.delta)
    K["ask_adj"]=expit(logit(K.ask)+K.delta)
    res["kalshi"]={"all":kreport(K),"dec26":kreport(K[K.date=="2026-12-26"].copy()),
                   "before_dec26":kreport(K[K.date<"2026-12-26"].copy())}
    res["kalshi"]["by_market"]={m:dict(n=int((K.market==m).sum()),
        **({} if (K.market==m).sum()==0 else {
            "adjusted_vs_served":compare(K[K.market==m],"p_adj","p",full=False),
            "adjusted_vs_ask":compare(K[K.market==m],"p_adj","ask",full=False)})) for m in MARKETS}
    hi=K[(K.side=="no")&(K.ask>=.8)]
    res["kalshi"]["high_no_ask_ge_80"]=dict(n=int(len(hi)),
        adjusted_vs_served=compare(hi,"p_adj","p",full=False),
        adjusted_vs_ask=compare(hi,"p_adj","ask",full=False),
        roi_adjusted=roi(hi,"p_adj") if len(hi) else None)

# Registered primary family: two historical folds + pooled Kalshi adjusted served vs served + pooled Kalshi adjusted ask vs ask.
tests={}
for f in res["folds"]:
    tests["hist_"+f]=res["folds"][f]["personal_vs_generic"]["dll_game"]["p"]
if len(K):
    tests["kalshi_adjusted_vs_served"]=res["kalshi"]["all"]["served_adjusted_vs_served"]["dll_game"]["p"]
    tests["kalshi_adjusted_vs_ask"]=res["kalshi"]["all"]["ask_adjusted_vs_ask"]["dll_game"]["p"]
items=sorted([(k,1. if v is None else v) for k,v in tests.items()],key=lambda x:x[1])
holm={}; running=0.
for i,(k,p) in enumerate(items):
    running=max(running,min(1.,(len(items)-i)*p)); holm[k]=dict(p=p,holm=running)
res["holm"]=holm

def clean(x):
    if isinstance(x,dict): return {str(k):clean(v) for k,v in x.items()}
    if isinstance(x,list): return [clean(v) for v in x]
    if isinstance(x,(np.integer,)): return int(x)
    if isinstance(x,(np.floating,float)): return None if not np.isfinite(x) else float(x)
    return x
(O/"experiment_results.json").write_text(json.dumps(clean(res),indent=1))
print("done",json.dumps(clean(res["coverage"])))
