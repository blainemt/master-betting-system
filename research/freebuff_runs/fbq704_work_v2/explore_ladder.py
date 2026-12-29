import pandas as pd, numpy as np, json, re, unicodedata, math, duckdb
from scipy.stats import nbinom
from scipy.optimize import minimize_scalar
# ---------- helpers ----------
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
# ---------- data ----------
box=pd.read_parquet("research/freebuff_runs/fbq704_work_v2/nba_box_2026.parquet")
box["slate_date"]=box["slate_date"].astype(str); box["pk"]=box["player"].map(norm_name)
box=box[box["min"]>0].sort_values(["pk","slate_date","gid"]).reset_index(drop=True)
for st in ["tpm","ast","stl","blk"]:
    box[f"prior_{st}"]=np.nan
    for pk,g in box.groupby("pk",sort=False):
        vals=g[st].to_numpy(float); dates=g["slate_date"].to_numpy(); means=np.full(len(g),np.nan)
        for i in range(len(g)):
            m=dates[:i]<dates[i]
            if m.sum()>0: means[i]=vals[:i][m][-20:].mean()
        box.loc[g.index,f"prior_{st}"]=means
# historical NB2 alpha for tpm/ast
con=duckdb.connect()
hist=con.execute("SELECT gid,stat,player,actual,mean_stat FROM read_parquet('research/freebuff_runs/fs_nba_base.parquet') WHERE stat IN ('tpm','ast') AND actual IS NOT NULL AND min>0 AND mean_stat IS NOT NULL").df()
hist["pk"]=hist["player"].map(norm_name)
params={}
for st in ["tpm","ast"]:
    z=hist[hist.stat==st]
    params[st]=dict(alpha=fit_alpha(z.actual,z.mean_stat.clip(lower=0.05)), mean=float(z.actual.mean()), mu_mean=float(z.mean_stat.mean()))
    print("param",st,params[st])
for st in ["stl","blk"]:
    z=box[(box.slate_date<="2026-11-30") & box[f"prior_{st}"].notna()]
    params[st]=dict(alpha=fit_alpha(z[st],z[f"prior_{st}"].clip(lower=0.05)), mean=float(z[st].mean()), mu_mean=float(z[f"prior_{st}"].mean()))
    print("param",st,params[st])
# F3
f3=pd.read_parquet("research/freebuff_runs/fbq704_work_v2/f3_legs.parquet")
f3["pk"]=f3.player.map(norm_name); f3["N"]=np.round(f3.line+0.5)
f3["p"]=f3.p_side; f3["ask"]=f3.ask_side
# merge box prior means for low-count stats
for st in ["tpm","ast","stl","blk"]:
    tmp=box[["slate_date","pk",f"prior_{st}"]].drop_duplicates(["slate_date","pk"]).rename(columns={f"prior_{st}":f"mu_{st}"})
    f3=f3.merge(tmp,on=["slate_date","pk"] if False else None, left_on=["sd","pk"], right_on=["slate_date","pk"], how="left", suffixes=("","_tmp"))
    # if merge created duplicate columns drop
    f3=f3.drop(columns=[c for c in f3.columns if c.endswith("_tmp")],errors="ignore")
    # careful: merge on both keys requires same names; above left_on/right_on keeps right key slate_date
    if "slate_date" in f3.columns: f3=f3.drop(columns=["slate_date"])
    f3[f"mu_{st}"]=f3[f"mu_{st}"].fillna(params[st]["mu_mean"])
# map stat for low-count
f3["stat"]=f3.series.map({"KXNBA3PT":"tpm","KXNBAAST":"ast"})
f3["Peq"]=0.0
for st in ["tpm","ast"]:
    m=(f3.stat==st) & f3.N.notna() & (f3.side=="no")
    f3.loc[m,"Peq"]=pmf_nb(f3.loc[m,"N"].astype(float), f3.loc[m,f"mu_{st}"], params[st]["alpha"])
# penalty adj
tau=0.10
f3["p_pen"]=np.where((f3.side=="no") & f3.series.isin(["KXNBA3PT","KXNBAAST"]) & (f3.Peq>=tau),
                     np.clip(f3.p-f3.Peq,0.01,0.99), f3.p)
print("Peq stats", f3[f3.series.isin(["KXNBA3PT","KXNBAAST"]) & (f3.side=="no")].Peq.describe().to_dict())
print("dates",sorted(f3.sd.unique()))

# ---------- portfolio evaluation ----------
B=100.0; STAKE=5.0; T=4

def ticket_mult(legs):
    return float(np.prod(1.0/np.asarray(legs["ask"],float)))
def ticket_J(legs, pcol="p"):
    return float(np.prod(np.asarray(legs[pcol],float)))

def eval_portfolio(tickets, pcol="p", B=100.0, stake=5.0):
    # tickets list of DataFrames; exact independent-leg P(ge1) and E[log wealth] using inclusion-exclusion / enumeration
    T=len(tickets)
    Js=[ticket_J(t,pcol) for t in tickets]
    mults=[ticket_mult(t) for t in tickets]
    # exact P all tickets in subset win = product of p over union of legs (unique ticker ids)
    # build union maps
    leg_sets=[set(t["ticker"].tolist()) for t in tickets]
    allp={}
    for t in tickets:
        for r in t.itertuples(): allp[r.ticker]=getattr(r,pcol)
    def p_allwin(S):
        if not S: return 1.0
        u=set()
        for idx in S: u |= leg_sets[idx]
        pr=1.0
        for tk in u: pr*=allp[tk]
        return pr
    # P(at least one)
    p_ge1=0.0
    for mask in range(1,1<<T):
        S=[i for i in range(T) if mask>>i & 1]
        p_ge1 += ((-1)**(len(S)+1))*p_allwin(S)
    # exact distribution of win subsets W via inclusion-exclusion over losing set
    from itertools import combinations
    probs={}
    for mask in range(1<<T):
        W=[i for i in range(T) if mask>>i & 1]
        L=[i for i in range(T) if not (mask>>i & 1)]
        pr=0.0
        for r in range(len(L)+1):
            for A in combinations(L,r):
                pr += ((-1)**r)*p_allwin(W+list(A))
        probs[tuple(W)]=pr
    # expected log wealth of final bankroll after paying all stakes; if ticket wins payout=stake*mult
    elw=0.0
    for W,pr in probs.items():
        if pr<=0: continue
        wealth=B - stake*T + sum(stake*mults[i] for i in W)
        if wealth<=0: wealth=1e-9
        elw += pr*math.log(wealth)
    # expected ROI: sum J*mult / T -1 (gross of fee)
    exp_roi=float(np.mean([j*m for j,m in zip(Js,mults)])-1.0)
    return dict(p_ge1=p_ge1, elw=elw, exp_roi=exp_roi, Js=Js, mults=mults)

def build_baseline(cand, Ks=[10,15,20,25]):
    c=cand.sort_values(["p","ask"],ascending=[False,True])
    tickets=[c.head(K).copy() for K in Ks]
    return tickets

def build_capped(cand, Ks=[10,15,20,25], M=2, max_legs_game=2, max_game_tickets=2, pcol="p", beta=0.01):
    # candidate arrays
    c=cand.reset_index(drop=True)
    n=len(c)
    p=c[pcol].to_numpy(float); ask=c["ask"].to_numpy(float); mult=1.0/ask
    gid=c["gid"].astype(str).to_numpy(); player=c["player"].fillna("").astype(str).to_numpy()
    ticker=c["ticker"].astype(str).to_numpy()
    # ticket state
    t_leg_idx=[[] for _ in Ks]
    t_J=[0.0]*len(Ks); t_mult=[1.0]*len(Ks)
    t_n=[0]*len(Ks)
    leg_ticket_count=np.zeros(n,dtype=int)
    game_ticket_sets=[set() for _ in Ks]  # per ticket set of gids
    game_ticket_count={}  # gid -> set of ticket indices
    def obj(P_ge1, Js, mults):
        return P_ge1 + beta*np.mean([j*math.log(max(1.0,m)) for j,m in zip(Js,mults)])
    # current objective
    def current_pge1(Js):
        return 1.0 - np.prod([1.0-j for j in Js])
    for t in range(len(Ks)):
        K=Ks[t]
        # sets for constraints of ticket t
        used=set()
        game_legs={}
        player_used=set()
        for _ in range(K):
            # mask candidates feasible
            feasible= np.ones(n,dtype=bool)
            feasible &= ~np.isin(np.arange(n), list(used))
            feasible &= leg_ticket_count < M
            # game ticket exposure: if gid already on ticket t, not increment; else require len(game_ticket_count[gid]) < max_game_tickets
            # build per-candidate bool
            gt_ok=np.array([ (gid[i] in game_ticket_sets[t]) or (len(game_ticket_count.get(gid[i],set()))<max_game_tickets) for i in range(n)])
            feasible &= gt_ok
            # game legs per ticket
            gl_ok=np.array([game_legs.get(gid[i],0) < max_legs_game for i in range(n)])
            feasible &= gl_ok
            # player cap: 1 per player per ticket (if player nonempty)
            pl_ok=np.array([ (player[i]=="" or player[i] not in player_used) for i in range(n)])
            feasible &= pl_ok
            if not feasible.any():
                raise RuntimeError(f"no feasible legs slate, ticket {t}")
            # evaluate objective for each feasible candidate if added to ticket t
            prod_other=1.0
            for s in range(len(Ks)):
                if s!=t: prod_other *= (1.0-t_J[s])
            J_new=np.where(t_n[t]==0, p[feasible], t_J[t]*p[feasible])
            P_new=1.0 - prod_other*(1.0-J_new)
            mult_new=t_mult[t]*mult[feasible]
            # approximate objective term: replace J_t,mult_t
            Js_rep=[J_new if s==t else np.full(len(J_new),t_J[s]) for s in range(len(Ks))]
            ms_rep=[mult_new if s==t else np.full(len(mult_new),t_mult[s]) for s in range(len(Ks))]
            lw_term=np.mean([Js_rep[s]*np.log(np.maximum(1.0,ms_rep[s])) for s in range(len(Ks))],axis=0)
            score=P_new + beta*lw_term
            # choose max score, tie break high p
            f_idx=np.where(feasible)[0]
            best=f_idx[np.argmax(score)]
            # apply
            used.add(best); t_leg_idx[t].append(best)
            leg_ticket_count[best]+=1
            g=gid[best]
            game_legs[g]=game_legs.get(g,0)+1
            if g not in game_ticket_sets[t]:
                game_ticket_sets[t].add(g)
                game_ticket_count.setdefault(g,set()).add(t)
            if player[best]: player_used.add(player[best])
            if t_n[t]==0: t_J[t]=p[best]
            else: t_J[t]*=p[best]
            t_mult[t]*=mult[best]; t_n[t]+=1
    return [c.iloc[t_leg_idx[t]].copy() for t in range(len(Ks))]

# run one slate first
for sd in ["2026-12-03","2026-12-25"]:
    cand=f3[(f3.sd==sd) & (f3.p>=0.75) & (f3.ask>=0.50)].copy()
    print("\n=== slate",sd,"cand",len(cand),"p>=0.8",(cand.p>=0.8).sum())
    for strat in ["baseline","capped_M1","capped_M2","capped_pen_M2"]:
        if strat=="baseline": tickets=build_baseline(cand)
        elif strat=="capped_M1": tickets=build_capped(cand,M=1)
        elif strat=="capped_M2": tickets=build_capped(cand,M=2)
        else: tickets=build_capped(cand,M=2,pcol="p_pen")
        # structural max kill
        from collections import Counter
        cnt=Counter()
        for t in tickets: cnt.update(t.ticker.tolist())
        maxkill=max(cnt.values()) if cnt else 0
        pcol="p_pen" if "pen" in strat else "p"
        ev=eval_portfolio(tickets,pcol=pcol)
        # realized
        tk_hits=[int(t.hit.all()) for t in tickets]
        mults=ev["mults"]
        payout=sum(5.0*m for h,m in zip(tk_hits,mults) if h)
        pnl=payout-5.0*len(tickets)
        # killer realized
        miss_kill={}
        for t,h in zip(tickets,tk_hits):
            if not h:
                for r in t.itertuples():
                    if r.hit==0: miss_kill[r.ticker]=miss_kill.get(r.ticker,0)+1
        print(f"{strat:14s} P_ge1={ev['p_ge1']:.4f} E[logW]={ev['elw']:.4f} expROI={ev['exp_roi']:.3f} maxkill={maxkill} realized_hits={tk_hits} pnl={pnl:.2f} realized_maxkill={max(miss_kill.values()) if miss_kill else 0}")
        print("   ticket sizes",[len(t) for t in tickets],"top legs:",tickets[0].head(3)[["ticker","side","p","ask","hit"]].to_dict("records"))
