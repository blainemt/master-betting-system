#!/usr/bin/env python3
"""FBQ-1001: H1/H2 evaluation, movement to close, calibration & placebo on Kalshi Dec-2026 panel."""
import pandas as pd, numpy as np, json, math
from pathlib import Path
from scipy import stats
from scipy.optimize import minimize
from scipy.special import expit

ROOT=Path("/workspace/master-betting"); W=ROOT/"research/freebuff_runs/fbq1001_work"
SEED=100101; B=800
rng_global=np.random.default_rng(SEED)

P=pd.read_parquet(W/"panel_features.parquet")
P["et_date"]=P["et_date"].astype(str)
P["game_cluster"]=P["event_ticker"].astype(str)
P["fresh_state"]=np.where((P.max_age_min<=60)&(P.n_books>=5),"SYNC",np.where(P.max_age_min>120,"STALE","INTERMEDIATE"))
P["book_stale"]=((P.book_age_min>120)&(P.k_age_min<=60))
P["k_stale"]=((P.k_age_min>120)&(P.book_age_min<=60))
P["goal_move"]=np.where(P["div"]>0, P["move_mid"], -P["move_mid"])
P["profit"]=P["profit"].astype(float)

# ---------- generic inference helpers ----------
def roi_bootstrap(profit, capital, clusters, seed=SEED+1, B=B):
    d=np.asarray(profit,float); c=np.asarray(capital,float)
    codes,uniq=pd.factorize(pd.Series(np.asarray(clusters)).astype(str)); C=len(uniq)
    if len(d)<2 or C<2: return None,None,None
    num=np.bincount(codes,weights=d,minlength=C); den=np.bincount(codes,weights=c,minlength=C)
    rng=np.random.default_rng(seed); sb=np.empty(B)
    for i in range(B):
        idx=rng.integers(0,C,size=C); dn=den[idx].sum(); sb[i]=num[idx].sum()/dn if dn>0 else np.nan
    sb=sb[np.isfinite(sb)]
    if len(sb)==0: return None,None,None
    lo,hi=np.percentile(sb,[2.5,97.5]); p_le0=float((np.sum(sb<=0)+1)/(len(sb)+1))
    return float(lo),float(hi),p_le0

def cluster_boot_mean(d, clusters, seed=SEED+2, B=B):
    d=np.asarray(d,float); d=d[np.isfinite(d)]
    if len(d)<2: return None,None,None
    cl=np.asarray(clusters)[np.isfinite(np.asarray(d,float))] if len(clusters)==len(d) else None
    cl=pd.Series(np.asarray(clusters)).astype(str).values
    # re-mask using original arrays
    return None,None,None

def mean_ci(d, clusters, seed=SEED+2, B=B):
    d=np.asarray(d,float); mask=np.isfinite(d); d=d[mask]; cl=pd.Series(np.asarray(clusters)[mask]).astype(str).values
    if len(d)<2: return None,None,None,None,None,None
    codes,uniq=pd.factorize(cl); C=len(uniq)
    if C<2: return float(d.mean()),None,None,None,None,None
    sums=np.bincount(codes,weights=d,minlength=C); cnts=np.bincount(codes,minlength=C).astype(float)
    rng=np.random.default_rng(seed); sb=np.empty(B)
    for i in range(B):
        idx=rng.integers(0,C,size=C); sb[i]=sums[idx].sum()/cnts[idx].sum()
    lo,hi=np.percentile(sb,[2.5,97.5])
    # cluster-robust t (one-sample, two-sided) + one-sided p for >0
    mean=d.mean(); T=sums-cnts*mean; var=float(np.sum(T**2)*(C/(C-1.0))/(len(d)**2))
    if not np.isfinite(var) or var<=0:
        return float(mean),float(lo),float(hi),0.0,1.0,1.0
    se=math.sqrt(var); t=mean/se
    p_two=float(2*stats.t.sf(abs(t),df=max(C-1,1)))
    p_gt=float(stats.t.sf(t,df=max(C-1,1)))
    return float(mean),float(lo),float(hi),float(t),p_two,p_gt

def cluster_t_p(d, clusters):
    d=np.asarray(d,float); mask=np.isfinite(d); d=d[mask]; cl=pd.Series(np.asarray(clusters)[mask]).astype(str).values
    if len(d)<2: return None,None
    codes,uniq=pd.factorize(cl); C=len(uniq)
    if C<2: return None,None
    mean=d.mean(); sums=np.bincount(codes,weights=d,minlength=C); cnts=np.bincount(codes,minlength=C).astype(float)
    T=sums-cnts*mean; var=float(np.sum(T**2)*(C/(C-1.0))/(len(d)**2))
    if not np.isfinite(var) or var<=0: return 0.0,1.0
    t=mean/math.sqrt(var); p=float(2*stats.t.sf(abs(t),df=max(C-1,1)))
    return float(t),p

def add_cell(ledger, cid, d, family, kind="roi", extra=None):
    n=len(d)
    if n==0:
        ledger.append(dict(cell_id=cid, family=family, kind=kind, n=0, p_used=None, note="n=0"))
        return None
    dates=d.et_date.astype(str); games=d.game_cluster.astype(str)
    profit=d.profit.to_numpy(float); cap=d.ask.to_numpy(float)
    lo_d,hi_d,p_d=roi_bootstrap(profit,cap,dates,seed=SEED+11)
    lo_g,hi_g,p_g=roi_bootstrap(profit,cap,games,seed=SEED+12)
    p_used=max([x for x in [p_d,p_g] if x is not None]) if (p_d is not None or p_g is not None) else None
    roi_pre=float((d.hit.to_numpy(float)-cap).sum()/cap.sum()); roi_post=float(profit.sum()/cap.sum())
    gm=mean_ci(d.goal_move.to_numpy(float),dates,seed=SEED+13)
    gg=mean_ci(d.goal_move.to_numpy(float),games,seed=SEED+14)
    p_move=max([x for x in [gm[4],gg[4]] if x is not None]) if (gm[4] is not None or gg[4] is not None) else None
    rec=dict(cell_id=cid, family=family, kind=kind, n=int(n), n_dates=int(dates.nunique()), n_games=int(games.nunique()),
             hit=float(d.hit.mean()), avg_ask=float(cap.mean()), div_mean=float(d["div"].mean()),
             roi_pre=roi_pre, roi_post=roi_post,
             roi_ci_date=[lo_d,hi_d], roi_ci_game=[lo_g,hi_g], p_le0_date=p_d, p_le0_game=p_g, p_used=p_used,
             move_mean=float(d.goal_move.mean()), move_ci_date=[gm[1],gm[2]], move_ci_game=[gg[1],gg[2]],
             move_p_date=gm[4], move_p_game=gg[4], move_p_used=p_move,
             move_pos_share=float((d.goal_move>0).mean()))
    if extra: rec.update(extra)
    ledger.append(rec)
    return rec

ledger=[]
panel=P.copy()
# Primary eligibility: ask 0.50-0.99, settled already, offsets<=2, spread<=0.05
elig=panel[(panel.ask>=0.50)&(panel.ask<=0.99)].copy()
divpos=elig[elig["div"]>0].copy()

# ---------- H1 primary cells ----------
p1=divpos[divpos.fresh_state=="SYNC"]
p2=divpos[divpos.fresh_state=="STALE"]
c1=add_cell(ledger,"P1_SYNC_DIVPOS",p1,"H1_primary",extra={"sports":p1.sport.value_counts().to_dict(),"market_mix":p1.market.value_counts().to_dict()})
c2=add_cell(ledger,"P2_STALE_DIVPOS",p2,"H1_primary",extra={"sports":p2.sport.value_counts().to_dict(),"market_mix":p2.market.value_counts().to_dict()})
# difference P1-P2 by cluster bootstrap (dates & games)
def diff_boot(a,b,clusters_col,seed):
    a=np.asarray(a,float); b=np.asarray(b,float)
    if len(a)<2 or len(b)<2: return None,None,None
    A=pd.DataFrame({"p":a}); Bdf=pd.DataFrame({"p":b})
    # cluster sums for combined
    cl=np.concatenate([pd.Series(clusters_col[0]).astype(str).values, pd.Series(clusters_col[1]).astype(str).values])
    prof=np.concatenate([a,b]); side=np.concatenate([np.ones(len(a)),np.zeros(len(b))])
    codes,uniq=pd.factorize(cl); C=len(uniq)
    rng=np.random.default_rng(seed); out=np.empty(B)
    idx_all=[]
    for i in range(B):
        idx=rng.integers(0,C,size=C); m=np.isin(codes,idx)
        # weighted bootstrap: repeat clusters by count
        cnt=np.bincount(idx,minlength=C)
        w=cnt[codes]
        sa=np.sum(prof*(side==1)*w); ca=np.sum((side==1)*w)
        sb=np.sum(prof*(side==0)*w); cb=np.sum((side==0)*w)
        out[i]=(sa/ca if ca>0 else np.nan)-(sb/cb if cb>0 else np.nan)
    out=out[np.isfinite(out)]
    lo,hi=np.percentile(out,[2.5,97.5]); p=float((np.sum(out<=0)+1)/(len(out)+1))
    return float(lo),float(hi),p
diff_date=diff_boot(p1.profit.to_numpy()/p1.ask.to_numpy(), p2.profit.to_numpy()/p2.ask.to_numpy(),
                    [p1.et_date.values,p2.et_date.values],SEED+21)
diff_game=diff_boot(p1.profit.to_numpy()/p1.ask.to_numpy(), p2.profit.to_numpy()/p2.ask.to_numpy(),
                    [p1.game_cluster.values,p2.game_cluster.values],SEED+22)
# movement contrast sync vs stale (mean goal_move difference)
def mean_diff_boot(a,b,ca,cb,seed):
    a=np.asarray(a,float); b=np.asarray(b,float)
    a=a[np.isfinite(a)]; b=b[np.isfinite(b)]
    if len(a)<2 or len(b)<2: return None,None,None,None,None
    # simple Welch cluster t by date/game (use cluster_t on combined signed residual)
    # bootstrap clusters independently
    ca=pd.Series(ca).astype(str).values; cb=pd.Series(cb).astype(str).values
    rng=np.random.default_rng(seed)
    def boot(x,cl):
        codes,uniq=pd.factorize(cl); C=len(uniq); sums=np.bincount(codes,weights=x,minlength=C); cnts=np.bincount(codes,minlength=C).astype(float)
        out=[]
        for i in range(B):
            idx=rng.integers(0,C,size=C); out.append(sums[idx].sum()/cnts[idx].sum())
        return np.array(out)
    ba=boot(a,ca); bb=boot(b,cb); d=ba-bb
    lo,hi=np.percentile(d,[2.5,97.5]); p=float((np.sum(d<=0)+1)/(len(d)+1))
    ta,p_a=cluster_t_p(a,ca); tb,p_b=cluster_t_p(b,cb)
    return float(a.mean()-b.mean()),float(lo),float(hi),p,None
# use date and game clusters for movement diff
md_date=mean_diff_boot(p1.goal_move.values,p2.goal_move.values,p1.et_date.values,p2.et_date.values,SEED+23)
md_game=mean_diff_boot(p1.goal_move.values,p2.goal_move.values,p1.game_cluster.values,p2.game_cluster.values,SEED+24)
diff_rec=dict(cell_id="P1_MINUS_P2_DIFF",family="H1_primary",kind="contrast",n=len(p1)+len(p2),
              n_dates=int(pd.concat([p1.et_date,p2.et_date]).nunique()),n_games=int(pd.concat([p1.game_cluster,p2.game_cluster]).nunique()),
              roi_diff_date_ci=[diff_date[0],diff_date[1]],roi_diff_date_p=diff_date[2],
              roi_diff_game_ci=[diff_game[0],diff_game[1]],roi_diff_game_p=diff_game[2],
              roi_diff_p_used=max(diff_date[2],diff_game[2]) if diff_date[2] is not None and diff_game[2] is not None else None,
              move_diff_date=[md_date[0],md_date[1],md_date[2]] if md_date else None,
              move_diff_game=[md_game[0],md_game[1],md_game[2]] if md_game else None,
              p_used=None)
ledger.append(diff_rec)

# ---------- H1 secondary cells ----------
divneg=elig[elig["div"]<=0]
extra_cells=[
 ("DIVPOS_SYNC_AGEASYM_LE_NEG30", divpos[(divpos.fresh_state=="SYNC")&(divpos.age_asym_min<=-30)]),
 ("DIVPOS_SYNC_AGEASYM_MID", divpos[(divpos.fresh_state=="SYNC")&(divpos.age_asym_min>-30)&(divpos.age_asym_min<=30)]),
 ("DIVPOS_SYNC_AGEASYM_GT30", divpos[(divpos.fresh_state=="SYNC")&(divpos.age_asym_min>30)]),
 ("DIVPOS_SYNC_NB_LE10", divpos[(divpos.fresh_state=="SYNC")&(divpos.n_books<=10)]),
 ("DIVPOS_SYNC_NB_11_19", divpos[(divpos.fresh_state=="SYNC")&(divpos.n_books>10)&(divpos.n_books<20)]),
 ("DIVPOS_SYNC_NB_GE20", divpos[(divpos.fresh_state=="SYNC")&(divpos.n_books>=20)]),
 ("DIVPOS_BOOKSTALE", divpos[divpos.book_stale]),
 ("DIVPOS_KSTALE", divpos[divpos.k_stale]),
 ("DIVPOS_BOOKSTALE_SYNC_KSI", divpos[(divpos.book_stale)&(divpos.n_books>=5)]),
 ("DIVPOS_INTERMEDIATE", divpos[divpos.fresh_state=="INTERMEDIATE"]),
 ("DIVNEG_SYNC", divneg[divneg.fresh_state=="SYNC"]),
 ("DIVNEG_STALE", divneg[divneg.fresh_state=="STALE"]),
 ("ALL_ELIG_SYNC", elig[elig.fresh_state=="SYNC"]),
 ("ALL_ELIG_STALE", elig[elig.fresh_state=="STALE"]),
]
for cid,dd in extra_cells:
    add_cell(ledger,cid,dd,"H1_secondary")
# per sport primary cells
for sp in ["NBA","NFL","NHL","NCAAB"]:
    add_cell(ledger,f"H1_SYNC_DIVPOS_{sp}",p1[p1.sport==sp],"H1_sport")
    add_cell(ledger,f"H1_STALE_DIVPOS_{sp}",p2[p2.sport==sp],"H1_sport")
# ask band and offset sensitivities
pan=panel.copy()
panpos=pan[pan["div"]>0]
for cid,cond in [("DIVPOS_SYNC_ASK20_50",(panpos.fresh_state=="SYNC")&(panpos.ask>=0.20)&(panpos.ask<0.50)),
                 ("DIVPOS_SYNC_ASK50_80",(panpos.fresh_state=="SYNC")&(panpos.ask>=0.50)&(panpos.ask<0.80)),
                 ("DIVPOS_SYNC_ASK80_99",(panpos.fresh_state=="SYNC")&(panpos.ask>=0.80)&(panpos.ask<=0.99)),
                 ("DIVPOS_SYNC_ALLASK",(panpos.fresh_state=="SYNC")&(panpos.ask<=0.99)&(panpos.ask>=0.01)),
                 ("DIVPOS_SYNC_OFFSET_LE1",(panpos.fresh_state=="SYNC")&(panpos.offset_std.abs()<=1.0))]:
    dd=panpos[cond]
    dd=dd[(dd.ask>0)&(dd.ask<1)]
    add_cell(ledger,cid,dd,"H1_sensitivity")
for cid,cond in [("DIVPOS_STALE_ASK20_50",(panpos.fresh_state=="STALE")&(panpos.ask>=0.20)&(panpos.ask<0.50)),
                 ("DIVPOS_STALE_ASK50_80",(panpos.fresh_state=="STALE")&(panpos.ask>=0.50)&(panpos.ask<0.80)),
                 ("DIVPOS_STALE_ASK80_99",(panpos.fresh_state=="STALE")&(panpos.ask>=0.80)&(panpos.ask<=0.99)),
                 ("DIVPOS_STALE_OFFSET_LE1",(panpos.fresh_state=="STALE")&(panpos.offset_std.abs()<=1.0))]:
    add_cell(ledger,cid,panpos[cond],"H1_sensitivity")

# ---------- H2 thin vs liquid within sync/div>0, per sport ----------
for sp in ["NBA","NFL","NHL"]:
    s=divpos[(divpos.fresh_state=="SYNC")&(divpos.sport==sp)]
    add_cell(ledger,f"H2_SYNC_THIN_{sp}",s[s.n_books<=10],"H2")
    add_cell(ledger,f"H2_SYNC_LIQUID_{sp}",s[s.n_books>=20],"H2")
    st=divpos[(divpos.fresh_state=="STALE")&(divpos.sport==sp)]
    add_cell(ledger,f"H2_STALE_THIN_{sp}",st[st.n_books<=10],"H2")
    add_cell(ledger,f"H2_STALE_LIQUID_{sp}",st[st.n_books>=20],"H2")
    # thin-minus-liquid contrasts (ROI diff, date/game boot)
    thin=s[s.n_books<=10]; liq=s[s.n_books>=20]
    if len(thin)>=5 and len(liq)>=5:
        dd=diff_boot(thin.profit.to_numpy()/thin.ask.to_numpy(), liq.profit.to_numpy()/liq.ask.to_numpy(),
                     [thin.et_date.values,liq.et_date.values],SEED+31)
        dg=diff_boot(thin.profit.to_numpy()/thin.ask.to_numpy(), liq.profit.to_numpy()/liq.ask.to_numpy(),
                     [thin.game_cluster.values,liq.game_cluster.values],SEED+32)
        ledger.append(dict(cell_id=f"H2_THIN_MINUS_LIQUID_{sp}",family="H2",kind="contrast",
                           n=len(thin)+len(liq),n_dates=int(pd.concat([thin.et_date,liq.et_date]).nunique()),
                           n_games=int(pd.concat([thin.game_cluster,liq.game_cluster]).nunique()),
                           roi_diff_date_ci=[dd[0],dd[1]],roi_diff_date_p=dd[2],
                           roi_diff_game_ci=[dg[0],dg[1]],roi_diff_game_p=dg[2],
                           p_used=None))
s=divpos[divpos.fresh_state=="SYNC"]
add_cell(ledger,"H2_SYNC_THIN_POOLED",s[s.n_books<=10],"H2")
add_cell(ledger,"H2_SYNC_LIQUID_POOLED",s[s.n_books>=20],"H2")

# ---------- movement-to-close cells ----------
add_cell(ledger,"MOVE_SYNC_DIVPOS",p1,"movement",kind="movement")
add_cell(ledger,"MOVE_STALE_DIVPOS",p2,"movement",kind="movement")
# decimal rounding helper
def rnd(x, d=5):
    if x is None: return None
    try: return round(float(x), d)
    except Exception: return x

# ---------- Calibration / p_model ----------
FEATS=["logit_fair","logit_mid","div","log1p_nb","log1p_kage","log1p_bage","spread_ks"]
def logit(p):
    p=np.clip(np.asarray(p,float),1e-4,1-1e-4)
    return np.log(p/(1-p))
def build_X(d):
    cont=np.column_stack([
        logit(d.fair_sel), logit(d.entry_mid), d["div"], np.log1p(d.n_books),
        np.log1p(np.clip(d.k_age_min,0,None)), np.log1p(np.clip(d.book_age_min,0,None)), d.spread_ks,
    ])
    dm=np.column_stack([(d.market=="spread").astype(float),(d.market=="total").astype(float)])
    ds=np.column_stack([(d.sport==sp).astype(float) for sp in ["NHL","NFL","NCAAB"]])
    return cont, np.column_stack([dm,ds])

train=elig[elig.et_date<="2026-12-10"].copy()
test=elig[elig.et_date>="2026-12-11"].copy()
print("calib train/test rows",len(train),len(test),"train dates",train.et_date.nunique(),"test dates",test.et_date.nunique())
Ctr,Dtr=build_X(train); Cte,Dte=build_X(test); ytr=train.hit.to_numpy(float); yte=test.hit.to_numpy(float)
mu=Ctr.mean(0); sd=Ctr.std(0); sd[sd==0]=1.0
Xtr=np.column_stack([np.ones(len(train)), (Ctr-mu)/sd, Dtr])
Xte=np.column_stack([np.ones(len(test)), (Cte-mu)/sd, Dte])
def nllgrad(w):
    z=Xtr@w; p=expit(np.clip(z,-30,30)); eps=1e-9
    loss=-np.mean(ytr*np.log(p+eps)+(1-ytr)*np.log(1-p+eps))+1e-4*np.sum(w[1:]**2)
    grad=(Xtr.T@(p-ytr))/len(ytr) + 2e-4*w*(np.arange(len(w))>0)
    return loss, grad
w0=np.zeros(Xtr.shape[1])
res=minimize(nllgrad,w0,jac=True,method="L-BFGS-B",options={"maxiter":500})
w=res.x
test=test.copy(); train=train.copy()
test["p_model"]=expit(np.clip(Xte@w,-30,30))
train["p_model"]=expit(np.clip(Xtr@w,-30,30))
print("logit fit success",res.success,"iter",res.nit,"train brier",np.mean((train.p_model-train.hit)**2),"test brier",np.mean((test.p_model-test.hit)**2),"w_range",w.min().round(3),w.max().round(3))
test["p_b1"]=test.close_mid.astype(float)
test["p_mid"]=test.entry_mid.astype(float)
test["p_book"]=test.fair_sel.astype(float)
# clamp baselines
for c in ["p_b1","p_mid","p_book"]:
    test[c]=np.clip(test[c],1e-4,1-1e-4)
def loss_vec(p,y,kind):
    p=np.clip(np.asarray(p,float),1e-6,1-1e-6); y=np.asarray(y,float)
    return (p-y)**2 if kind=="brier" else -(y*np.log(p)+(1-y)*np.log(1-p))
cal={}
for kind in ["brier","logloss"]:
    lmod=loss_vec(test.p_model,test.hit,kind)
    for base_col,bname in [("p_b1","B1_market_close"),("p_mid","Kalshi_mid"),("p_book","book_fair")]:
        lb=loss_vec(test[base_col],test.hit,kind)
        delta=lmod-lb
        td=cluster_t_p(delta,test.et_date); tg=cluster_t_p(delta,test.game_cluster)
        md=mean_ci(delta,test.et_date,seed=SEED+41); mg=mean_ci(delta,test.game_cluster,seed=SEED+42)
        p_used=max([x for x in [td[1],tg[1]] if x is not None]) if (td[1] is not None or tg[1] is not None) else None
        rec=dict(cell_id=f"CAL_TEST_{kind}_model_vs_{bname}",family="calibration",kind="calibration",
                 n=int(len(test)),n_dates=int(test.et_date.nunique()),n_games=int(test.game_cluster.nunique()),
                 loss_model=float(lmod.mean()),loss_base=float(lb.mean()),mean_delta=float(delta.mean()),
                 ci_date=[md[1],md[2]],ci_game=[mg[1],mg[2]],p_date=td[1],p_game=tg[1],p_used=p_used)
        cal[rec["cell_id"]]=rec; ledger.append(rec)
# evaluate p_model on primary bet sample test (sync/div>0/ask50-99)
for name,sel in [("TEST_P1_SYNC_DIVPOS",test[(test.fresh_state=="SYNC")&(test["div"]>0)]),
                 ("TEST_P2_STALE_DIVPOS",test[(test.fresh_state=="STALE")&(test["div"]>0)])]:
    if len(sel)<2: continue
    for kind in ["brier","logloss"]:
        lmod=loss_vec(sel.p_model,sel.hit,kind); lmid=loss_vec(sel.p_mid,sel.hit,kind); lb1=loss_vec(sel.p_b1,sel.hit,kind)
        for bname,lb in [("Kalshi_mid",lmid),("B1_market_close",lb1)]:
            delta=lmod-lb
            td=cluster_t_p(delta,sel.et_date); tg=cluster_t_p(delta,sel.game_cluster)
            rec=dict(cell_id=f"CAL_{name}_{kind}_vs_{bname}",family="calibration",kind="calibration",
                     n=int(len(sel)),n_dates=int(sel.et_date.nunique()),n_games=int(sel.game_cluster.nunique()),
                     loss_model=float(lmod.mean()),loss_base=float(lb.mean()),mean_delta=float(delta.mean()),
                     p_date=td[1],p_game=tg[1],p_used=max([x for x in [td[1],tg[1]] if x is not None]) if (td[1] is not None or tg[1] is not None) else None)
            cal[rec["cell_id"]]=rec; ledger.append(rec)
# also calibration metrics for model/baselines on test
cal_summary=dict(model_brier=float(np.mean((test.p_model-test.hit)**2)),
                 brier_b1=float(np.mean((test.p_b1-test.hit)**2)),
                 brier_mid=float(np.mean((test.p_mid-test.hit)**2)),
                 brier_book=float(np.mean((test.p_book-test.hit)**2)),
                 model_logloss=float(np.mean(loss_vec(test.p_model,test.hit,"logloss"))),
                 logloss_b1=float(np.mean(loss_vec(test.p_b1,test.hit,"logloss"))),
                 logloss_mid=float(np.mean(loss_vec(test.p_mid,test.hit,"logloss"))),
                 logloss_book=float(np.mean(loss_vec(test.p_book,test.hit,"logloss"))),
                 test_n=int(len(test)), test_dates=int(test.et_date.nunique()),
                 train_n=int(len(train)), train_dates=int(train.et_date.nunique()),
                 coef=dict(zip(["intercept"]+FEATS+["mk_spread","mk_total","sp_NHL","sp_NFL","sp_NCAAB"], [float(x) for x in w])))

# ---------- placebo permutation for primary cells ----------
def placebo_roi(d,label,Bp=600,seed=SEED+51):
    if len(d)<10: return None
    d=d.reset_index(drop=True).copy(); d['_pos']=np.arange(len(d))
    rng=np.random.default_rng(seed)
    real_roi=float(d.profit.sum()/d.ask.sum())
    blocks=[np.asarray(g['_pos'].to_numpy(), dtype=int) for _,g in d.groupby([d.et_date.astype(str),d.sport,d.market],sort=True)]
    vals=d.fair_sel.to_numpy(float); ask=d.ask.to_numpy(float); hit=d.hit.to_numpy(float); fee=d.fee.to_numpy(float)
    fresh=d.fresh_state.to_numpy()
    ge=0; cnt=0; arr=[]
    for _ in range(Bp):
        fv=np.empty_like(vals)
        for idx in blocks:
            fv[idx]=rng.permutation(vals[idx])
        dv=fv-ask
        m=(dv>0)&(fresh==d.fresh_state.iloc[0])
        if m.sum()==0: continue
        prof=hit[m]-ask[m]-fee[m]
        r=prof.sum()/ask[m].sum(); arr.append(r); ge += (r>=real_roi); cnt+=1
    return dict(cell_id=label,real_roi_post=real_roi,p_perm=float((ge+1)/(cnt+1)) if cnt else None,
                placebo_mean_roi=float(np.mean(arr)) if arr else None,n_perm=cnt)
plac=[placebo_roi(p1,"P1_SYNC_DIVPOS"),placebo_roi(p2,"P2_STALE_DIVPOS")]
plac=[x for x in plac if x]

# ---------- save ----------
out=dict(panel_summary=dict(n_total=int(len(panel)),n_elig=int(len(elig)),n_divpos=int(len(divpos)),
          n_sync_divpos=int(len(p1)),n_stale_divpos=int(len(p2)),
          dates=sorted(panel.et_date.unique().tolist()),n_dates=int(panel.et_date.nunique()),
          sports=panel.sport.value_counts().to_dict(),
          fresh_counts=panel.fresh_state.value_counts().to_dict()),
         cells=ledger, calibration=cal, calibration_summary=cal_summary, placebo=plac,
         closure_dates=dict(test_dates=int(test.et_date.nunique()),test_n=int(len(test)),
                            train_dates=int(train.et_date.nunique()),train_n=int(len(train))))
json.dump(out,open(W/"panel_eval.json","w"),indent=2,default=str)
# print compact summary
print("\nPRIMARY CELLS:")
for rec in ledger:
    if rec["kind"]=="roi" and rec["family"] in ("H1_primary","H2","H1_sport"):
        print(rec["cell_id"],"n",rec["n"],"dates",rec.get("n_dates"),"hit",round(rec.get("hit",0),4),"ask",round(rec.get("avg_ask",0),3),
              "div",round(rec.get("div_mean",0),4),"roi_post",round(rec.get("roi_post",0),4),
              "CI_d",[round(x,4) if x is not None else None for x in rec.get("roi_ci_date",[None,None])],
              "CI_g",[round(x,4) if x is not None else None for x in rec.get("roi_ci_game",[None,None])],
              "p",round(rec.get("p_used"),4) if rec.get("p_used") is not None else None,
              "move",round(rec.get("move_mean",0),4),"move_p",round(rec.get("move_p_used"),4) if rec.get("move_p_used") is not None else None)
print("\nCAL SUMMARY:", json.dumps({k:(round(v,5) if isinstance(v,float) else v) for k,v in cal_summary.items() if k!="coef"},indent=1))
print("\nPLACEBO:",plac)
print("\nP1_MINUS_P2:",diff_rec)
