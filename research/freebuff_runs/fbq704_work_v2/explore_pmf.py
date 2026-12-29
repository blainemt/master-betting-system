import duckdb, pandas as pd, numpy as np, json, re, unicodedata, math
from scipy.stats import nbinom, norm
from scipy.optimize import minimize
from pathlib import Path
ET=None
def norm_name(s):
    s=unicodedata.normalize("NFKD",str(s)).encode("ascii","ignore").decode().lower()
    s=re.sub(r"[^a-z ]"," ",s); s=re.sub(r"\b(jr|sr|ii|iii|iv|v)\b"," ",s)
    return " ".join([t for t in s.split() if t])
def fit_nb2_alpha(y, mu):
    y=np.asarray(y,float); mu=np.clip(np.asarray(mu,float),0.02,None)
    def nll(loga):
        a=math.exp(np.clip(loga,-10,3)); r=1.0/a; p=r/(r+mu)
        return float(-np.sum(nbinom.logpmf(y,r,p)))
    res=minimize(lambda x: nll(x[0]), [math.log(0.3)], method="L-BFGS-B", bounds=[(-8,3)])
    return float(math.exp(res.x[0])), float(res.fun)
def fit_zinb(y, mu):
    y=np.asarray(y,float); mu=np.clip(np.asarray(mu,float),0.02,None)
    # params logalpha, logitpi
    def nll(th):
        a=math.exp(np.clip(th[0],-8,3)); r=1.0/a; p=r/(r+mu)
        pi=1.0/(1.0+math.exp(-np.clip(th[1],-10,10)))
        lp0=np.log(pi+(1-pi)*nbinom.pmf(0,r,p)+1e-300)
        lp=np.log(np.clip(1-pi,1e-9,1))*0 if False else None
        ll=np.where(y==0, lp0, np.log(np.clip(1-pi,1e-9,1))+nbinom.logpmf(np.maximum(y,1),r,p))
        return float(-np.sum(ll))
    y0=float(np.mean(y==0))
    # init pi from excess zeros over NB2 at sample mean
    mu0=float(np.mean(mu))
    a0=(np.var(y)-np.mean(y))/max(np.mean(y)**2,1e-6)
    a0=max(0.05,min(2.0,float(a0)))
    res=minimize(nll,[math.log(a0), -3.0], method="L-BFGS-B", bounds=[(-8,3),(-10,10)])
    a=math.exp(res.x[0]); pi=1/(1+math.exp(-res.x[1]))
    return float(a), float(pi)
def pmf_nb2(k, mu, a):
    mu=np.clip(np.asarray(mu,float),0.02,None); r=1.0/max(a,1e-6); p=r/(r+mu)
    return nbinom.pmf(k,r,p)
def pmf_zinb(k, mu, a, pi):
    mu=np.clip(np.asarray(mu,float),0.02,None); r=1.0/max(a,1e-6); p=r/(r+mu)
    k=np.asarray(k)
    out=(1-pi)*nbinom.pmf(k,r,p)
    out=np.where(k==0, pi+out, out)
    return out
def gauss_p_ge(k, mu, sd, cc=True):
    # P(X>=k) approx normal; continuity correction at k-0.5
    x=(k-0.5) if cc else k
    return 1-norm.cdf((x-mu)/np.clip(sd,1e-6,None))

# Load box 2026
box=pd.read_parquet("research/freebuff_runs/fbq704_work_v2/nba_box_2026.parquet")
box["slate_date"]=box["slate_date"].astype(str)
box["pk"]=box["player"].map(norm_name)
box=box[box["min"]>0].sort_values(["pk","slate_date","gid"]).reset_index(drop=True)
# causal prior mean last 20 games for each stat
for st in ["tpm","ast","stl","blk"]:
    box[f"prior_{st}"]=np.nan
    for pk,g in box.groupby("pk",sort=False):
        vals=g[st].to_numpy(float); dates=g["slate_date"].to_numpy()
        means=np.full(len(g),np.nan)
        for i in range(len(g)):
            # prior rows with strictly earlier slate_date
            m=dates[:i] < dates[i]
            if m.sum()>0:
                means[i]=vals[:i][m][-20:].mean()
        box.loc[g.index,f"prior_{st}"]=means
print("box n",len(box),"dates",box.slate_date.nunique())
for st in ["tpm","ast","stl","blk"]:
    z=box[box[f"prior_{st}"].notna()]
    print(st,"valid prior n",len(z),"mean",z[st].mean(),"var",z[st].var())

# Load historical NBA fs_nba_base for tpm/ast
con=duckdb.connect()
hist=con.execute("SELECT gid,date_et,season,stat,player,actual,mean_stat,min FROM read_parquet('research/freebuff_runs/fs_nba_base.parquet') WHERE stat IN ('tpm','ast') AND actual IS NOT NULL AND min>0 AND mean_stat IS NOT NULL").df()
hist["pk"]=hist["player"].map(norm_name); hist["date_et"]=hist["date_et"].astype(str)
# dedupe by gid+pk+stat
hist=hist.drop_duplicates(["gid","pk","stat"]).reset_index(drop=True)
print("hist n",len(hist), hist.groupby("stat").size().to_dict())
# fit family params on historical for tpm/ast using mean_stat as mu; also fit on box 2026 <= Nov30? 
params={}
for st in ["tpm","ast"]:
    z=hist[hist.stat==st].copy()
    z["mu"]=z["mean_stat"].clip(lower=0.05)
    alpha,_=fit_nb2_alpha(z["actual"],z["mu"])
    # zinb fit on sample for speed
    samp=z.sample(min(len(z),30000),random_state=1)
    a2,pi2=fit_zinb(samp["actual"],samp["mu"])
    params[st]=dict(alpha=alpha, zinb_alpha=a2, zinb_pi=pi2, n=len(z), mean=float(z.actual.mean()), mu_mean=float(z.mu.mean()))
    print("hist params",st,params[st])
for st in ["stl","blk"]:
    z=box[(box.slate_date<="2026-11-30") & box[f"prior_{st}"].notna()].copy()
    z["mu"]=z[f"prior_{st}"].clip(lower=0.05)
    alpha,_=fit_nb2_alpha(z["actual"] if "actual" in z else z[st], z["mu"])
    a2,pi2=fit_zinb(z[st],z["mu"])
    params[st]=dict(alpha=alpha, zinb_alpha=a2, zinb_pi=pi2, n=len(z), mean=float(z[st].mean()), mu_mean=float(z.mu.mean()))
    print("box params",st,params[st])
# For tpm/ast, also fit box earlier slates? combine hist + box <=2026-11-30 with prior_tpm/ast
# audit table on held-out: box 2026 dates >=2026-12-01 for all four; for tpm/ast use box prior means and hist-fit params
print("\n=== boundary audit OOS (box 2026-12-01..2026-12-25) ===")
for st,ks in [("tpm",[1,2,3,4]),("ast",[2,3,4,6]),("stl",[1,2,3,4]),("blk",[1,2,3])]:
    z=box[(box.slate_date>="2026-12-01") & box[f"prior_{st}"].notna()].copy()
    mu=z[f"prior_{st}"].clip(lower=0.05).to_numpy(float)
    # use hist params for tpm/ast; box <=Nov30 params for stl/blk
    p=params[st]
    y=z[st].to_numpy(float)
    print(f"-- {st} n={len(z)} mean={y.mean():.3f} var={y.var():.3f}")
    for k in ks:
        emp=float((y==k).mean())
        nb=float(np.mean(pmf_nb2(k,mu,p["alpha"])))
        zb=float(np.mean(pmf_zinb(k,mu,p["zinb_alpha"],p["zinb_pi"])))
        emp_ge=float((y>=k).mean())
        gcc=float(np.mean(gauss_p_ge(k,mu,np.sqrt(mu+params[st]["alpha"]*mu**2),True)))
        gnc=float(np.mean(gauss_p_ge(k,mu,np.sqrt(mu+params[st]["alpha"]*mu**2),False)))
        print(f"  k={k}: empP(X=k)={emp:.4f} nb2={nb:.4f} zinb={zb:.4f} | empP>=k={emp_ge:.4f} gaussCC={gcc:.4f} gaussNoCC={gnc:.4f}")

# Now F3 low-count NO legs from f3_legs.parquet
f3=pd.read_parquet("research/freebuff_runs/fbq704_work_v2/f3_legs.parquet")
f3["pk"]=f3.player.map(norm_name); f3["N"]=np.round(f3.line+0.5)
low=f3[f3.series.isin(["KXNBA3PT","KXNBAAST"]) & f3.line.notna() & (f3.side=="no")].copy()
low["stat"]=low.series.map({"KXNBA3PT":"tpm","KXNBAAST":"ast"})
# merge box prior means on sd+pk
for st in ["tpm","ast"]:
    tmp=box[["slate_date","pk",f"prior_{st}"]].drop_duplicates(["slate_date","pk"])
    low=low.merge(tmp,left_on=["sd","pk"],right_on=["slate_date","pk"],how="left")
# fallback family mean if missing
for st in ["tpm","ast"]:
    low[f"mu_{st}"]=low[f"prior_{st}"]
    low.loc[low[f"mu_{st}"].isna(),f"mu_{st}"]=params[st]["mu_mean"]
# compute P(X=N) and P(X>=N)
for st in ["tpm","ast"]:
    z=low[low.stat==st].copy()
    N=z["N"].astype(int).to_numpy(); mu=z[f"mu_{st}"].clip(lower=0.05).to_numpy(float)
    p=params[st]
    p_eq_nb=pmf_nb2(N,mu,p["alpha"])
    p_eq_zb=pmf_zinb(N,mu,p["zinb_alpha"],p["zinb_pi"])
    p_ge_nb=1-nbinom.cdf(N-1,1/p["alpha"], (1/p["alpha"])/((1/p["alpha"])+mu))
    # simpler: sum pmf >= N
    p_ge_nb=np.array([nbinom.sf(int(n)-1,1/p["alpha"], (1/p["alpha"])/((1/p["alpha"])+m)) for n,m in zip(N,mu)])
    p_no_exact=1-p_ge_nb
    p_raw=z["p_no_model"].to_numpy(float)
    hit=z["hit"].to_numpy(float)
    ask=z["ask_side"].to_numpy(float)
    print(f"\nNO legs {st} n={len(z)} hit={hit.mean():.4f} mean_p_raw={p_raw.mean():.4f} mean_Peq={p_eq_nb.mean():.4f} mean_P_no_exact={p_no_exact.mean():.4f} mean_ask={ask.mean():.4f}")
    # brier/logloss/ev raw vs penalties
    from scipy.special import expit
    def ev_after_fee(p, ask):
        fee=np.ceil(0.07*ask*(1-ask)*100-1e-12)/100
        return p*(1) - (ask+fee) # per contract
    for name,padj in [("raw",p_raw),
                      ("pen_nb2",np.clip(p_raw-p_eq_nb,1e-4,1-1e-4)),
                      ("pen_zinb",np.clip(p_raw-p_eq_zb,1e-4,1-1e-4)),
                      ("exact_nb2",np.clip(p_no_exact,1e-4,1-1e-4))]:
        brier=np.mean((padj-hit)**2); ll=-np.mean(hit*np.log(padj)+(1-hit)*np.log(1-padj))
        ev=np.mean(ev_after_fee(padj,ask))
        print(f"  {name}: brier={brier:.5f} logloss={ll:.5f} ev_per_$1={ev:.5f}")
    # threshold variants for pen_nb2
    for tau in [0.05,0.10,0.15,0.20]:
        padj=np.where(p_eq_nb>=tau,np.clip(p_raw-p_eq_nb,1e-4,1-1e-4),p_raw)
        brier=np.mean((padj-hit)**2); ll=-np.mean(hit*np.log(padj)+(1-hit)*np.log(1-padj))
        ev=np.mean(ev_after_fee(padj,ask))
        print(f"  pen_tau{tau}: n_pen={(p_eq_nb>=tau).sum()} brier={brier:.5f} ll={ll:.5f} ev={ev:.5f}")
