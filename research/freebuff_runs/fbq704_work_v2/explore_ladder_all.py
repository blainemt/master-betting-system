import pandas as pd, numpy as np, math, re, unicodedata, json
from scipy.stats import nbinom
from scipy.optimize import minimize_scalar
from collections import Counter
import duckdb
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
def pmf_nb(k,mu,a):
    mu=np.clip(np.asarray(mu,float),0.05,None); r=1.0/max(a,1e-6); p=r/(r+mu)
    return nbinom.pmf(k,r,p)
# data prep
box=pd.read_parquet("research/freebuff_runs/fbq704_work_v2/nba_box_2026.parquet")
box["slate_date"]=box["slate_date"].astype(str); box["pk"]=box["player"].map(norm_name)
box=box[box["min"]>0].sort_values(["pk","slate_date","gid"]).reset_index(drop=True)
for st in ["tpm","ast"]:
    box[f"prior_{st}"]=np.nan
    for pk,g in box.groupby("pk",sort=False):
        vals=g[st].to_numpy(float); dates=g["slate_date"].to_numpy(); means=np.full(len(g),np.nan)
        for i in range(len(g)):
            m=dates[:i]<dates[i]
            if m.sum()>0: means[i]=vals[:i][m][-20:].mean()
        box.loc[g.index,f"prior_{st}"]=means
con=duckdb.connect()
hist=con.execute("SELECT gid,stat,player,actual,mean_stat FROM read_parquet('research/freebuff_runs/fs_nba_base.parquet') WHERE stat IN ('tpm','ast') AND actual IS NOT NULL AND min>0 AND mean_stat IS NOT NULL").df()
params={}
for st in ["tpm","ast"]:
    z=hist[hist.stat==st]
    params[st]=dict(alpha=fit_alpha(z.actual,z.mean_stat.clip(lower=0.05)), mu_mean=float(z.mean_stat.mean()))
f3=pd.read_parquet("research/freebuff_runs/fbq704_work_v2/f3_legs.parquet")
f3["pk"]=f3.player.map(norm_name); f3["N"]=np.round(f3.line+0.5)
f3["p"]=f3.p_side; f3["ask"]=f3.ask_side
for st in ["tpm","ast"]:
    tmp=box[["slate_date","pk",f"prior_{st}"]].drop_duplicates(["slate_date","pk"]).rename(columns={f"prior_{st}":f"mu_{st}"})
    f3=f3.merge(tmp,left_on=["sd","pk"],right_on=["slate_date","pk"],how="left").drop(columns=["slate_date"],errors="ignore")
    f3[f"mu_{st}"]=f3[f"mu_{st}"].fillna(params[st]["mu_mean"])
f3["stat"]=f3.series.map({"KXNBA3PT":"tpm","KXNBAAST":"ast"})
f3["Peq"]=0.0
for st in ["tpm","ast"]:
    m=(f3.stat==st)&f3.N.notna()&(f3.side=="no")
    f3.loc[m,"Peq"]=pmf_nb(f3.loc[m,"N"].astype(float),f3.loc[m,f"mu_{st}"],params[st]["alpha"])
tau=0.10
f3["p_pen"]=np.where((f3.side=="no")&f3.series.isin(["KXNBA3PT","KXNBAAST"])&(f3.Peq>=tau),np.clip(f3.p-f3.Peq,0.01,0.99),f3.p)
# candidates
cand_all=f3[(f3.p>=0.80)&(f3.ask>=0.80)&(f3.p<0.995)].copy()
print("cand total",len(cand_all),"dates",cand_all.sd.nunique())
print(cand_all.groupby("sd").size().to_string())

B=100.0; STAKE=5.0
def build_baseline(cand,Ks=[10,15,20,25]):
    c=cand.sort_values(["p","ask"],ascending=[False,True])
    return [c.head(K).copy() for K in Ks]

def build_capped(cand,Ks=[10,15,20,25],M=2,max_game_ticket_frac=0.40,max_game_slate_frac=0.25,pcol="p",beta=0.01):
    c=cand.reset_index(drop=True); n=len(c)
    p=c[pcol].to_numpy(float); ask=c["ask"].to_numpy(float); mult=1.0/ask
    gid=c["gid"].astype(str).to_numpy(); player=c["player"].fillna("").astype(str).to_numpy()
    t_leg_idx=[[] for _ in Ks]; t_J=[0.0]*len(Ks); t_mult=[1.0]*len(Ks); t_n=[0]*len(Ks)
    leg_ticket_count=np.zeros(n,dtype=int)
    slate_game={}
    total_slots=sum(Ks); max_slate_game=max(2,int(math.floor(max_game_slate_frac*total_slots)))
    for t in range(len(Ks)):
        K=Ks[t]; used=set(); game_legs={}; player_used=set()
        max_ticket_game=max(1,int(math.ceil(max_game_ticket_frac*K)))
        for _ in range(K):
            feasible=~np.isin(np.arange(n),list(used)) & (leg_ticket_count<M)
            gl_ok=np.array([game_legs.get(gid[i],0)<max_ticket_game for i in range(n)])
            sg_ok=np.array([slate_game.get(gid[i],0)<max_slate_game for i in range(n)])
            pl_ok=np.array([(player[i]=="" or player[i] not in player_used) for i in range(n)])
            feasible&=gl_ok&sg_ok&pl_ok
            if not feasible.any():
                feasible=~np.isin(np.arange(n),list(used)) & (leg_ticket_count<M)
                if not feasible.any():
                    raise RuntimeError(f"no feasible legs ticket {t} slate")
            prod_other=1.0
            for s in range(len(Ks)):
                if s!=t: prod_other*=(1.0-t_J[s])
            J_new=np.where(t_n[t]==0,p[feasible],t_J[t]*p[feasible])
            P_new=1.0-prod_other*(1.0-J_new)
            mult_new=t_mult[t]*mult[feasible]
            Js_rep=[J_new if s==t else np.full(len(J_new),t_J[s]) for s in range(len(Ks))]
            ms_rep=[mult_new if s==t else np.full(len(mult_new),t_mult[s]) for s in range(len(Ks))]
            lw_term=np.mean([Js_rep[s]*np.log(np.maximum(1.0,ms_rep[s])) for s in range(len(Ks))],axis=0)
            score=P_new+beta*lw_term
            f_idx=np.where(feasible)[0]; best=f_idx[np.argmax(score)]
            used.add(best); t_leg_idx[t].append(best); leg_ticket_count[best]+=1
            g=gid[best]; game_legs[g]=game_legs.get(g,0)+1; slate_game[g]=slate_game.get(g,0)+1
            if player[best]: player_used.add(player[best])
            if t_n[t]==0: t_J[t]=p[best]
            else: t_J[t]*=p[best]
            t_mult[t]*=mult[best]; t_n[t]+=1
    return [c.iloc[t_leg_idx[t]].copy() for t in range(len(Ks))]

def eval_portfolio(tickets,pcol="p",B=100.0,stake=5.0):
    T=len(tickets)
    mults=[float(np.prod(1.0/np.asarray(t["ask"],float))) for t in tickets]
    leg_sets=[set(t["ticker"].tolist()) for t in tickets]
    allp={}
    for t in tickets:
        for r in t.itertuples(): allp[r.ticker]=getattr(r,pcol)
    def p_allwin(S):
        if not S: return 1.0
        u=set()
        for idx in S: u|=leg_sets[idx]
        pr=1.0
        for tk in u: pr*=allp[tk]
        return pr
    p_ge1=0.0
    for mask in range(1,1<<T):
        S=[i for i in range(T) if mask>>i&1]
        p_ge1+=((-1)**(len(S)+1))*p_allwin(S)
    from itertools import combinations
    elw=0.0
    for mask in range(1<<T):
        W=[i for i in range(T) if mask>>i&1]; L=[i for i in range(T) if not(mask>>i&1)]
        pr=0.0
        for r in range(len(L)+1):
            for A in combinations(L,r): pr+=((-1)**r)*p_allwin(W+list(A))
        if pr<=0: continue
        wealth=B-stake*T+sum(stake*mults[i] for i in W)
        elw+=pr*math.log(max(wealth,1e-9))
    Js=[float(np.prod(np.asarray(t[pcol],float))) for t in tickets]
    exp_roi=float(np.mean([j*m for j,m in zip(Js,mults)])-1.0)
    return dict(p_ge1=p_ge1,elw=elw,exp_roi=exp_roi,mults=mults)

def run_strategy(cand,strat):
    if strat=="baseline": return build_baseline(cand)
    if strat=="capped_M1": return build_capped(cand,M=1)
    if strat=="capped_M2": return build_capped(cand,M=2)
    if strat=="capped_M3": return build_capped(cand,M=3)
    if strat=="capped_pen_M2": return build_capped(cand,M=2,pcol="p_pen")
    if strat=="capped_pen_M1": return build_capped(cand,M=1,pcol="p_pen")
    raise ValueError

strategies=["baseline","capped_M1","capped_M2","capped_M3","capped_pen_M1","capped_pen_M2"]
rows=[]
for sd,cand in cand_all.groupby("sd"):
    for strat in strategies:
        try:
            tickets=run_strategy(cand,strat)
        except Exception as e:
            print("FAIL",sd,strat,e); continue
        pcol="p_pen" if "pen" in strat else "p"
        ev=eval_portfolio(tickets,pcol=pcol)
        cnt=Counter()
        for t in tickets: cnt.update(t.ticker.tolist())
        maxkill=max(cnt.values()) if cnt else 0
        hits=[int(t.hit.all()) for t in tickets]
        mults=ev["mults"]
        payout=sum(5.0*m for h,m in zip(hits,mults) if h)
        pnl=payout-5.0*len(tickets)
        # after-fee combo fee per ticket: contracts=5/ask_joint, fee_per=ceil(.07*ask*(1-ask)*100)/100
        cost_fee=0.0
        for m in mults:
            ask_joint=1.0/m
            fee_pc=np.ceil(0.07*ask_joint*(1-ask_joint)*100-1e-12)/100
            cost_fee+=(5.0/ask_joint)*fee_pc
        pnl_fee=payout-5.0*len(tickets)-cost_fee
        rows.append(dict(sd=sd,strategy=strat,n_cand=len(cand),
            p_ge1=ev["p_ge1"],elw=ev["elw"],exp_roi=ev["exp_roi"],
            maxkill=maxkill, real_hit=float(any(hits)), n_hit=sum(hits),
            real_pnl=pnl, real_roi=pnl/(5.0*len(tickets)), real_pnl_fee=pnl_fee,
            real_roi_fee=pnl_fee/(5.0*len(tickets)+cost_fee),
            real_logw=math.log(max(100.0-stake_total(pnl),1e-9)) if False else 0.0,
            ticket_hits=json.dumps(hits)))
dfout=pd.DataFrame(rows)
def stake_total(x): return 0
# realized log wealth
dfout=dfout.drop(columns=["real_logw"])
# aggregate
print("\n=== aggregate means by strategy (18 slates) ===")
agg=dfout.groupby("strategy").agg(
    p_ge1=("p_ge1","mean"), elw=("elw","mean"), exp_roi=("exp_roi","mean"),
    maxkill=("maxkill","mean"), real_hit=("real_hit","mean"), n_hit=("n_hit","mean"),
    real_pnl=("real_pnl","mean"), real_roi=("real_roi","mean"),
    real_pnl_fee=("real_pnl_fee","mean"), real_roi_fee=("real_roi_fee","mean")).reset_index()
print(agg.to_string())
# pivots and lifts
piv=dfout.pivot(index="sd",columns="strategy",values=["p_ge1","elw","maxkill","real_hit","real_pnl","real_roi","real_roi_fee"])
for base,cap in [("baseline","capped_M1"),("baseline","capped_M2"),("baseline","capped_M3"),("baseline","capped_pen_M2")]:
    print(f"\n--- lift {cap} - {base} ---")
    for met in ["p_ge1","elw","real_hit","real_pnl","real_roi","real_roi_fee"]:
        d=(piv[met][cap]-piv[met][base]).dropna().to_numpy()
        # bootstrap slate
        rng=np.random.default_rng(704); Bb=5000; n=len(d)
        idx=rng.integers(0,n,size=(Bb,n)); draws=d[idx].mean(1)
        print(f" {met:12s} mean_lift={d.mean():+.5f} CI=[{np.percentile(draws,2.5):+.5f},{np.percentile(draws,97.5):+.5f}] p_gt0={np.mean(draws>0):.4f}")
    # maxkill reduction
    mk_base=piv["maxkill"][base].mean(); mk_cap=piv["maxkill"][cap].mean()
    print(f" maxkill base={mk_base:.2f} cap={mk_cap:.2f} reduction={1-mk_cap/mk_base:.2%}")
dfout.to_parquet("research/freebuff_runs/fbq704_work_v2/ladder_results_proto.parquet",index=False)
