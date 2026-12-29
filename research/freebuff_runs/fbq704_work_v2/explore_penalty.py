import pandas as pd, numpy as np, json, math, re, unicodedata, duckdb
from scipy.stats import nbinom, norm
from scipy.optimize import minimize_scalar
def norm_name(s):
    s=unicodedata.normalize("NFKD",str(s)).encode("ascii","ignore").decode().lower()
    s=re.sub(r"[^a-z ]"," ",s); s=re.sub(r"\b(jr|sr|ii|iii|iv|v)\b"," ",s)
    return " ".join([t for t in s.split() if t])
def fit_alpha(y,mu):
    y=np.asarray(y,float); mu=np.clip(np.asarray(mu,float),0.05,None)
    def nll(loga):
        a=math.exp(loga); r=1/a; p=r/(r+mu)
        return float(-np.sum(nbinom.logpmf(y,r,p)))
    res=minimize_scalar(nll,bounds=(math.log(1e-4),math.log(5.0)),method="bounded")
    return float(math.exp(res.x))
def fit_zinb(y,mu):
    y=np.asarray(y,float); mu=np.clip(np.asarray(mu,float),0.05,None)
    a=fit_alpha(y,mu)
    r=1.0/max(a,1e-6); p=r/(r+mu)
    def nll_pi(pi):
        lp0=np.log(pi+(1-pi)*nbinom.pmf(0,r,p)+1e-300)
        ll=np.where(y==0,lp0,np.log(max(1-pi,1e-9))+nbinom.logpmf(np.maximum(y,1),r,p))
        return float(-np.sum(ll))
    nll0=nll_pi(1e-9)
    if nll0==nll0 and np.min(nbinom.pmf(0,r,p))>0:
        res=minimize_scalar(lambda pi:nll_pi(pi),bounds=(1e-9,0.5),method="bounded")
        pi=float(res.x) if res.fun<nll0-1e-9 else 0.0
    else:
        pi=0.0
    return float(a), float(pi)
def pmf_nb(k,mu,a):
    mu=np.clip(np.asarray(mu,float),0.05,None); r=1.0/max(a,1e-6); p=r/(r+mu)
    return nbinom.pmf(k,r,p)
def pmf_zb(k,mu,a,pi):
    mu=np.clip(np.asarray(mu,float),0.05,None); r=1.0/max(a,1e-6); p=r/(r+mu)
    k=np.asarray(k); out=(1-pi)*nbinom.pmf(k,r,p); out=np.where(k==0,pi+out,out); return out
def p_ge(k,mu,a):
    mu=np.clip(np.asarray(mu,float),0.05,None); r=1.0/max(a,1e-6); p=r/(r+mu)
    return nbinom.sf(np.asarray(k)-1,r,p)
# NBA box
box=pd.read_parquet("research/freebuff_runs/fbq704_work_v2/nba_box_2026.parquet")
box["slate_date"]=box["slate_date"].astype(str); box["pk"]=box["player"].map(norm_name)
box=box[box["min"]>0].sort_values(["pk","slate_date","gid"]).reset_index(drop=True)
# per-player date series for prior lookup
series={}
for pk,g in box.groupby("pk",sort=False):
    g=g.sort_values("slate_date")
    dates=g["slate_date"].to_numpy(); vals={st:g[st].to_numpy(float) for st in ["tpm","ast","stl","blk","reb","pts"]}
    series[pk]=(dates,vals)
def prior_mean(pk,date,st,window=20,fallback=0.0):
    if pk not in series: return fallback
    dates,vals=series[pk]
    idx=np.searchsorted(dates,date,side="left")
    if idx<=0: return fallback
    v=vals[st][max(0,idx-window):idx]
    return float(v.mean()) if len(v)>0 else fallback
# Historical NBA params for tpm/ast/reb/pts
con=duckdb.connect()
hist=con.execute("SELECT gid,stat,player,actual,mean_stat FROM read_parquet('research/freebuff_runs/fs_nba_base.parquet') WHERE stat IN ('tpm','ast','reb','pts') AND actual IS NOT NULL AND min>0 AND mean_stat IS NOT NULL").df()
params={}
for st in ["tpm","ast","reb","pts"]:
    z=hist[hist.stat==st]
    a=fit_alpha(z.actual,z.mean_stat.clip(lower=0.05))
    # zinb fit sample
    samp=z.sample(min(len(z),20000),random_state=42)
    az,piz=fit_zinb(samp.actual,samp.mean_stat.clip(lower=0.05))
    params[st]=dict(alpha=a,zinb_alpha=az,zinb_pi=piz,mu_mean=float(z.mean_stat.mean()))
    print("NBA param",st,params[st])
# stl/blk params fit box <=2026-12-15
for st in ["stl","blk"]:
    rows=[]
    for pk,g in box.groupby("pk",sort=False):
        vals=g[st].to_numpy(float); dates=g["slate_date"].to_numpy()
        for i in range(len(g)):
            if dates[i]<="2026-12-15":
                m=dates[:i]<dates[i]
                if m.sum()>0: rows.append((vals[i],vals[:i][m][-20:].mean()))
    arr=np.array(rows); a=fit_alpha(arr[:,0],arr[:,1]); az,piz=fit_zinb(arr[:,0],arr[:,1])
    params[st]=dict(alpha=a,zinb_alpha=az,zinb_pi=piz,mu_mean=float(arr[:,1].mean()))
    print("NBA box param",st,params[st],"n",len(arr))
# F3 low-count legs
f3=pd.read_parquet("research/freebuff_runs/fbq704_work_v2/f3_legs.parquet")
f3["pk"]=f3.player.map(norm_name); f3["N"]=np.round(f3.line+0.5); f3["p"]=f3.p_side; f3["ask"]=f3.ask_side
f3["family"]=f3.series.map({"KXNBA3PT":"3PT","KXNBAAST":"AST","KXNBAREB":"REB","KXNBAPTS":"PTS"})
f3["stat"]=f3.series.map({"KXNBA3PT":"tpm","KXNBAAST":"ast","KXNBAREB":"reb","KXNBAPTS":"pts"})
f3["graded"]=True
rows=[]
sub=f3[f3.series.isin(["KXNBA3PT","KXNBAAST"]) & f3.line.notna() & (f3.side=="no")].copy()
sub["src"]="F3_quote_time_log"
for r in sub.itertuples():
    st=r.stat; mu=prior_mean(r.pk,r.sd,st,fallback=params[st]["mu_mean"]); N=int(r.N)
    peq=float(pmf_nb(N,mu,params[st]["alpha"])); peq_z=float(pmf_zb(N,mu,params[st]["zinb_alpha"],params[st]["zinb_pi"]))
    pexact=float(1-p_ge(N,mu,params[st]["alpha"]))
    rows.append(dict(src=r.src,slate_date=r.sd,gid=r.gid,ticker=r.ticker,side="no",family=r.family,stat=st,N=N,ask=r.ask,p_model=r.p_no_model,hit=r.hit,mu=mu,Peq_nb2=peq,Peq_zinb=peq_z,p_exact_no=pexact))
# Dec16 steals/blocks from fs_parlay_forward_legs
fwd=con.execute("SELECT * FROM read_parquet('research/freebuff_runs/fs_parlay_forward_legs.parquet') WHERE date='2026-12-16' AND market IN ('steals','blocks','steals_blocks')").df()
print("Dec16 fwd legs",len(fwd),fwd[["market","side","line","ask","hit","entity","f_p_model"]].head().to_string())
for r in fwd.itertuples():
    if str(r.side).lower()!="no": continue
    pk=norm_name(r.entity); date=str(r.date); N=int(round(r.line+0.5))
    st="stl" if r.market in ("steals","steals_blocks") else "blk"
    # for steals_blocks use stl proxy? skip? use stl for both? mark family separately
    fam="STL" if r.market=="steals" else ("BLK" if r.market=="blocks" else "STL+BLK")
    if st=="blk" and r.market=="steals_blocks": st="stl"
    mu=prior_mean(pk,date,st,fallback=params[st]["mu_mean"])
    peq=float(pmf_nb(N,mu,params[st]["alpha"])); peq_z=float(pmf_zb(N,mu,params[st]["zinb_alpha"],params[st]["zinb_pi"]))
    pexact=float(1-p_ge(N,mu,params[st]["alpha"]))
    rows.append(dict(src="fs_parlay_forward_legs",slate_date=date,gid=str(r.gid),ticker=str(r.ticker) if "ticker" in r._fields else str(r.gid),side="no",family=fam,stat=st,N=N,ask=float(r.ask),p_model=float(r.f_p_model) if pd.notna(r.f_p_model) else np.nan,hit=float(r.hit),mu=mu,Peq_nb2=peq,Peq_zinb=peq_z,p_exact_no=pexact))
# Dec25 tickets table from combo_fill + leg_grades + missed_final
allrows=[json.loads(l) for l in open("data/real_kalshi_combos.jsonl")]
lib=[r for r in allrows if r.get("row_type")=="leg_grades" and (str(r.get("tag","")).startswith("D25") or "20261225" in str(r.get("tag","")))]
by={}
for r in lib:
    t=r.get("tag")
    if t not in by or len(r.get("legs",[]))>len(by[t].get("legs",[])) or (r.get("graded_complete") and not by[t].get("graded_complete")): by[t]=r
# combo fill canonical legs
cf={}
for r in allrows:
    if r.get("legs") and (r.get("slate_date")=="2026-12-25" or str(r.get("tag","")).startswith("D25") or "20261225" in str(r.get("tag",""))):
        t=str(r.get("tag"))
        if t not in cf or len(r.get("legs",[]))>len(cf[t].get("legs",[])): cf[t]=r
# outcomes per ticket from leg_grades
lg_out={}
for t,r in by.items():
    d={}
    for L in r.get("legs",[]) or []:
        tk=L.get("market_ticker") or L.get("ticker"); side=str(L.get("side","")).lower()
        oc=str(L.get("outcome","")).lower()
        hit=None if oc=="void" else (1 if oc=="hit" else (0 if oc=="miss" else None))
        d[(tk,side)]=dict(hit=hit,outcome=oc,side_ask=L.get("side_ask") or L.get("ask"),model_p=L.get("p_cal") or L.get("model_p"),series=L.get("series"))
    lg_out[t]=d
# correction missed final
miss_final={}
for r in allrows:
    if r.get("missed_legs_final") is not None and (str(r.get("tag","")).startswith("D25") or "20261225" in str(r.get("tag",""))):
        t=r.get("tag")
        miss_final.setdefault(t,set()).update((m.get("ticker"),str(m.get("side","")).lower()) for m in (r["missed_legs_final"] or []))
# results map
res={}
for line in open("research/freebuff_tracker/results.jsonl") if False else open("research/forward_tracker/results.jsonl"):
    o=json.loads(line); res[str(o["ticker"])]=o.get("result")
# build D25 unique nonvoid table
d25=[]
for t,r in cf.items():
    legs=r.get("legs",[]) or []
    for L in legs:
        tk=L.get("ticker") or L.get("market_ticker"); side=str(L.get("side","")).lower()
        key=(tk,side)
        rec=lg_out.get(t,{}).get(key)
        hit=None; outcome=None
        if rec: hit=rec["hit"]; outcome=rec["outcome"]
        if key in miss_final.get(t,set()): hit=0
        if hit is None:
            rr=res.get(tk)
            if rr in ("yes","no"): hit=1 if (rr==side) else 0
        void = (res.get(tk)=="scalar") or (rec and rec["outcome"]=="void")
        if void: hit=None
        series=L.get("series"); ask=L.get("side_ask") or L.get("ask"); mp=L.get("p_cal") or L.get("model_p")
        d25.append(dict(tag=t,ticker=tk,side=side,series=series,side_ask=ask,model_p=mp,hit=hit,game=L.get("game"),player=L.get("player"),title=L.get("title")))
d25=pd.DataFrame(d25).drop_duplicates(["tag","ticker","side"])
print("D25 rows",len(d25),"nonvoid",d25.hit.notna().sum(),"miss",(d25.hit==0).sum(),"void",d25.hit.isna().sum(),"tags",d25.tag.nunique())
# add Dec25 DEC legs for steals/blocks/receptions NO with ask/model_p/hit nonnull
# map player from ticker/title
def extract_player(row):
    if row.get("player") and str(row.get("player")).strip(): return str(row.get("player"))
    ttl=str(row.get("title") or "")
    if ":" in ttl: return ttl.split(":")[0].strip()
    return ""
# For steals/blocks from d25, use game key; prior mean from box by pk+date
d25["pk"]=d25.apply(lambda r: norm_name(extract_player(r)),axis=1)
for r in d25.itertuples():
    if str(r.side).lower()!="no": continue
    ser=str(r.series)
    fam=None; st=None
    if ser=="KXNBASTL": fam="STL"; st="stl"
    elif ser=="KXNBABLK": fam="BLK"; st="blk"
    elif ser=="KXNFLREC": fam="REC"; st="rec"
    if fam is None: continue
    if pd.isna(r.side_ask) or pd.isna(r.model_p) or pd.isna(r.hit): continue
    N=int(round(r.N)) if hasattr(r,"N") else None
    # parse N from ticker suffix
    try: N=int(str(r.ticker).split("-")[-1])
    except: continue
    if st in ("stl","blk"):
        mu=prior_mean(r.pk,"2026-12-25",st,fallback=params[st]["mu_mean"])
        peq=float(pmf_nb(N,mu,params[st]["alpha"])); peq_z=float(pmf_zb(N,mu,params[st]["zinb_alpha"],params[st]["zinb_pi"])); pexact=float(1-p_ge(N,mu,params[st]["alpha"]))
    else:
        # football prior later; placeholder skip
        continue
    rows.append(dict(src="dec25_combo_legs",slate_date="2026-12-25",gid=str(r.game or r.ticker[:15]),ticker=r.ticker,side="no",family=fam,stat=st,N=N,ask=float(r.side_ask),p_model=float(r.model_p),hit=float(r.hit),mu=mu,Peq_nb2=peq,Peq_zinb=peq_z,p_exact_no=pexact))
out=pd.DataFrame(rows)
print("OOS low-count NO rows",len(out))
print(out.groupby(["src","family"]).agg(n=("hit","size"),hit=("hit","mean"),p=("p_model","mean"),ask=("ask","mean"),Peq=("Peq_nb2","mean")).to_string())
# evaluate metrics and bootstrap CI by gid
def boot_ci(delta,clusters,B=5000,seed=704):
    d=np.asarray(delta,float); ok=np.isfinite(d); d=d[ok]; cl=pd.Series(clusters).astype(str).to_numpy()[ok]
    codes,uniq=pd.factorize(cl); C=len(uniq)
    S=np.bincount(codes,weights=d,minlength=C); Nn=np.bincount(codes,minlength=C).astype(float)
    rng=np.random.default_rng(seed); idx=rng.integers(0,C,size=(B,C)); den=Nn[idx].sum(1)
    draws=np.where(den>0,S[idx].sum(1)/den,np.nan); draws=draws[np.isfinite(draws)]
    return float(np.percentile(draws,2.5)), float(np.percentile(draws,97.5)), float(np.mean(draws>0))
def fee_taker(ask): return np.ceil(0.07*np.asarray(ask,float)*(1-np.asarray(ask,float))*100-1e-12)/100
for scope,subdf in [("ALL",out),("3PT",out[out.family=="3PT"]),("AST",out[out.family=="AST"]),("STL+BLK",out[out.family.isin(["STL","BLK","STL+BLK"])])]:
    if len(subdf)<5: continue
    print(f"\n=== penalty eval {scope} n={len(subdf)} hits={subdf.hit.mean():.4f} games={subdf.gid.nunique()}")
    p=subdf.p_model.to_numpy(float); hit=subdf.hit.to_numpy(float); ask=subdf.ask.to_numpy(float); peq=subdf.Peq_nb2.to_numpy(float); peqz=subdf.Peq_zinb.to_numpy(float); pexact=subdf.p_exact_no.to_numpy(float)
    def metrics(pred):
        pred=np.clip(pred,1e-4,1-1e-4)
        brier=np.mean((pred-hit)**2); ll=-np.mean(hit*np.log(pred)+(1-hit)*np.log(1-pred))
        ev=np.mean(pred-(ask+fee_taker(ask)))
        return brier,ll,ev
    base=metrics(p)
    variants={"raw":p,"pen_nb2":p-peq,"pen_zinb":p-peqz,"exact_nb2":pexact}
    for tau in [0.05,0.10,0.15,0.20]:
        variants[f"pen_tau{tau}"]=np.where(peq>=tau,p-peq,p)
    for name,pred in variants.items():
        b,l,e=metrics(pred)
        # row-level improvements for bootstrap
        brier_i=(p-hit)**2-(np.clip(pred,1e-4,1-1e-4)-hit)**2
        ll_i=- (hit*np.log(np.clip(p,1e-4,1-1e-4))+(1-hit)*np.log(1-np.clip(p,1e-4,1-1e-4))) + (hit*np.log(np.clip(pred,1e-4,1-1e-4))+(1-hit)*np.log(1-np.clip(pred,1e-4,1-1e-4)))
        ev_i=(np.clip(pred,1e-4,1-1e-4)-(ask+fee_taker(ask))) - (p-(ask+fee_taker(ask)))
        ci_b=boot_ci(brier_i,subdf.gid); ci_l=boot_ci(ll_i,subdf.gid); ci_e=boot_ci(ev_i,subdf.gid)
        print(f" {name:12s} brier={b:.5f} ll={l:.5f} ev={e:+.5f} | dBrier {brier_i.mean():+.5f} CI[{ci_b[0]:+.5f},{ci_b[1]:+.5f}] p>0={ci_b[2]:.3f} | dLL {ll_i.mean():+.5f} CI[{ci_l[0]:+.5f},{ci_l[1]:+.5f}] | dEV {ev_i.mean():+.5f} CI[{ci_e[0]:+.5f},{ci_e[1]:+.5f}]")
