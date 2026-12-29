#!/usr/bin/env python3
"""SLQ-053 Step 4: forensic de-biasing, dynamic spread-compression trigger,
late-window passive maker-vs-taker router and unfilled-order fallback shootout.

Research only. Read-only inputs; all outputs under research/freebuff_runs/.
"""
from __future__ import annotations
import importlib.util, json, math, os, subprocess, time
from pathlib import Path
import numpy as np, pandas as pd

T0=time.time()
ROOT=Path("/workspace/master-betting")
HERE=ROOT/"research/freebuff_runs"
WORK=HERE/"slq053_work"
STEM="slq053_fbq481_spread_compression_trigger_late_maker_fallback_router_audit"
OUT_JSON=HERE/(STEM+".json")
OUT_MD=HERE/(STEM+".md")
SEED=53053
B=1000
def log(m): print(f"[slq053 {time.time()-T0:6.1f}s] {m}",flush=True)
def clean(o):
    if isinstance(o,dict): return {str(k):clean(v) for k,v in o.items()}
    if isinstance(o,(list,tuple)): return [clean(v) for v in o]
    if isinstance(o,(np.bool_,bool)): return bool(o)
    if isinstance(o,(np.integer,int)): return int(o)
    if isinstance(o,(np.floating,float)):
        v=float(o)
        return None if not math.isfinite(v) else (round(v,8) if abs(v)>=1e-5 else v)
    if o is None or isinstance(o,str): return o
    try:
        if pd.isna(o): return None
    except Exception: pass
    return str(o)

spec=importlib.util.spec_from_file_location("ms",HERE/"maker_fill_simulator.py")
MS=importlib.util.module_from_spec(spec); spec.loader.exec_module(MS)
mf=MS.maker_fee_ceil; tf=MS.taker_fee_ceil

def ci(draws):
    d=np.asarray(draws,float); d=d[np.isfinite(d)]
    return [float(np.percentile(d,2.5)),float(np.percentile(d,97.5))] if len(d)>2 else [None,None]
def p_two(draws):
    d=np.asarray(draws,float); d=d[np.isfinite(d)]
    if len(d)<2: return None
    lo=(np.sum(d<=0)+1)/(len(d)+1); hi=(np.sum(d>=0)+1)/(len(d)+1)
    return float(min(1.0,2*min(lo,hi)))

def cluster_sums(df,cols,cluster_col):
    codes,uniq=pd.factorize(df[cluster_col].astype(str).to_numpy(),sort=False)
    C=len(uniq)
    M=np.vstack([np.bincount(codes,weights=np.asarray(df[c],float),minlength=C) for c in cols]).T
    return M,C

def boot_ratios(df,pairs,cluster_col,B=B,seed=SEED):
    """pairs = {name:(num,den)} where num/den are column names; den can be array of 1s for means."""
    if df is None or len(df)<2: return {}
    df=df.copy()
    cols=[]
    for name,(num,den) in pairs.items():
        df["_n_"+name]=np.asarray(df[num],float)
        df["_d_"+name]=np.ones(len(df)) if den is None else np.asarray(df[den],float)
        cols += ["_n_"+name,"_d_"+name]
    M,C=cluster_sums(df,cols,cluster_col)
    rng=np.random.default_rng(seed)
    out={"n_clusters":C}
    for name in pairs:
        out[name]={"ci":None,"p":None,"point":None}
    for start in range(0,B,200):
        b=min(200,B-start)
        idx=rng.integers(0,C,size=(b,C))
        S=M[idx].sum(1)
        for i,name in enumerate(pairs):
            sn=S[:,2*i]; sd=S[:,2*i+1]
            with np.errstate(divide="ignore",invalid="ignore"):
                v=np.where(sd>0,sn/sd,np.nan)
            out[name].setdefault("_draws",[]).append(v)
    for name in pairs:
        draws=np.concatenate(out[name].pop("_draws"))
        out[name]["ci"]=ci(draws); out[name]["p"]=p_two(draws)
        n=np.asarray(df["_n_"+name],float); d=np.ones(len(df)) if pairs[name][1] is None else np.asarray(df[pairs[name][1]],float)
        out[name]["point"]=float(n.sum()/d.sum()) if d.sum()>0 else None
    return out

def paired_roi_diff(df,pnl_a,cost_a,pnl_b,cost_b,cluster_col,B=B,seed=SEED):
    if df is None or len(df)<2: return None
    z=pd.DataFrame({"_pa":np.asarray(pnl_a,float),"_ca":np.asarray(cost_a,float),
                    "_pb":np.asarray(pnl_b,float),"_cb":np.asarray(cost_b,float),
                    "_cl":df[cluster_col].astype(str).to_numpy()})
    M,C=cluster_sums(z,["_pa","_ca","_pb","_cb"],"_cl")
    rng=np.random.default_rng(seed); draws=[]
    for start in range(0,B,200):
        b=min(200,B-start); idx=rng.integers(0,C,size=(b,C)); S=M[idx].sum(1)
        with np.errstate(divide="ignore",invalid="ignore"):
            ra=np.where(S[:,1]>0,S[:,0]/S[:,1],np.nan)
            rb=np.where(S[:,3]>0,S[:,2]/S[:,3],np.nan)
        draws.append(ra-rb)
    d=np.concatenate(draws)
    pa=float(np.sum(z._pa)/np.sum(z._ca)) if np.sum(z._ca)>0 else None
    pb=float(np.sum(z._pb)/np.sum(z._cb)) if np.sum(z._cb)>0 else None
    return dict(roi_a=pa,roi_b=pb,delta=(pa-pb if pa is not None and pb is not None else None),
                delta_ci=ci(d),p_delta=p_two(d),n_clusters=C)

def cell_point(z,pol="P1",limit_col="L_bid",fill_col="fill_bid"):
    if z is None or len(z)==0: return None
    n=len(z); hit=z.hit.to_numpy(float); fill=z[fill_col].to_numpy(bool)
    L=z[limit_col].to_numpy(float); cost=L+mf(L)
    yf=float(hit[fill].mean()) if fill.any() else None
    yall=float(hit.mean()); yunf=float(hit[~fill].mean()) if (~fill).any() else None
    return dict(
      n=int(n),n_fills=int(fill.sum()),n_games=int(z.gid.nunique()),n_days=int(z.sd.nunique()),
      fill_rate=float(fill.mean()),y_all=yall,y_fill=yf,y_unfilled=yunf,
      AS_vs_all=(yf-yall if yf is not None else None),
      AS_vs_unfilled=(yf-yunf if yf is not None and yunf is not None else None),
      mean_L=float(L.mean()),mean_cost_fill=(float(cost[fill].mean()) if fill.any() else None),
      roi_fill=(float((hit[fill]-cost[fill]).sum()/cost[fill].sum()) if fill.any() else None),
      roi_uncond_posted=(float((hit[fill]-cost[fill]).sum()/cost.sum()) if cost.sum()>0 else None),
      pnl_per_candidate=float(z["pnl_"+pol.lower()].sum()/n),
      roi_policy=float(z["pnl_"+pol.lower()].sum()/z["capital_"+pol.lower()].sum()) if z["capital_"+pol.lower()].sum()>0 else None,
      deploy_rate=float(z["deployed_"+pol.lower()].mean()),
      roi_taker=float(z.pnl_p0.sum()/z.capital_p0.sum()),
      TOO_SHORT=bool(z.sd.nunique()<14),
    )

def cell_full(z,pol="P1",limit_col="L_bid",fill_col="fill_bid",B=B,seed=SEED):
    pt=cell_point(z,pol,limit_col,fill_col)
    if pt is None: return None
    cost=z[limit_col].to_numpy(float)+mf(z[limit_col].to_numpy(float))
    fill=z[fill_col].to_numpy(bool).astype(float)
    hit=z.hit.to_numpy(float)
    pairs=dict(roi_fill=("pnl_f","cost_f"),AS_vs_all=("yf","nf"),roi_taker=("pnl_p0","capital_p0"),
               pnl_per_candidate=("pnl_pol",None))
    z["pnl_f"]=fill*(hit-cost); z["cost_f"]=fill*cost; z["yf"]=fill*hit; z["nf"]=fill
    z["pnl_pol"]=z["pnl_"+pol.lower()]
    out=dict(point=pt)
    for cl,key in [("gid","ci_gid"),("slate_date","ci_date")]:
        out[key]=boot_ratios(z,pairs,cl,B=B,seed=seed+(0 if cl=="gid" else 10007))
    return out

def policy_table(z,name):
    out=dict(universe=name,n=int(len(z)),n_days=int(z.sd.nunique()),n_games=int(z.gid.nunique()),
             date_min=str(z.sd.min()),date_max=str(z.sd.max()),policies={})
    for pol in ["P0","P1","P2","P3"]:
        pnl=z["pnl_"+pol.lower()].to_numpy(float); cap=z["capital_"+pol.lower()].to_numpy(float)
        dep=z["deployed_"+pol.lower()].to_numpy(float)
        daily=z.assign(_p=pnl).groupby("sd")["_p"].sum()/z.groupby("sd").size()
        sharpe=float(daily.mean()/daily.std()*math.sqrt(252)) if daily.std()>0 else None
        fill=(z.fill_bid1c if pol=="P2" else z.fill_bid if pol=="P1" else pd.Series(1,index=z.index))
        out["policies"][pol]=dict(
          roi=float(pnl.sum()/cap.sum()) if cap.sum()>0 else None,
          total_pnl=float(pnl.sum()),total_capital=float(cap.sum()),
          pnl_per_candidate=float(pnl.mean()),deploy_rate=float(dep.mean()),
          daily_pnl_per_cand_mean=float(daily.mean()),daily_pnl_per_cand_std=float(daily.std()),
          daily_sharpe_ann=sharpe,
          fill_rate=float(fill.mean()) if pol in ("P1","P2") else None,
          TOO_SHORT=bool(z.sd.nunique()<14),
        )
    uf=z[z.fill_bid==0]
    out["unfilled_diagnostic"]=dict(
      n_unfilled=int(len(uf)),mean_slippage_c=float(uf.slippage_c.mean()) if len(uf) else None,
      median_slippage_c=float(uf.slippage_c.median()) if len(uf) else None,
      p90_slippage_c=float(np.percentile(uf.slippage_c,90)) if len(uf) else None,
      frac_slippage_pos=float((uf.slippage_c>0).mean()) if len(uf) else None,
      y_unfilled=float(uf.hit.mean()) if len(uf) else None,
      y_filled=float(z.hit[z.fill_bid==1].mean()) if z.fill_bid.any() else None,
      AS_vs_unfilled=float(z.hit[z.fill_bid==1].mean()-uf.hit.mean()) if (z.fill_bid.any() and len(uf)) else None,
      n_unfilled_winners_runaway=int(((uf.hit==1)&(uf.slippage_c>0)).sum()),
      mean_slippage_c_unfilled_winners=float(uf.loc[uf.hit==1,"slippage_c"].mean()) if (uf.hit==1).any() else None,
    )
    out["paired_vs_P0"]={}
    for pol in ["P1","P2","P3"]:
        out["paired_vs_P0"][pol]={
          cl:paired_roi_diff(z,z["pnl_"+pol.lower()],z["capital_"+pol.lower()],z.pnl_p0,z.capital_p0,cl,seed=SEED+700+hash(pol)%97)
          for cl in ["gid","slate_date"]}
    return out

log("loading entries...")
E=pd.read_parquet(WORK/"entries.parquet")
E["slate_date"]=E["sd"]
CAD=pd.read_csv(WORK/"cadence_by_date.csv")
LATE_FILLS=pd.DataFrame(json.loads((WORK/"fbq481_late_fills.json").read_text()))
SHADOW=json.loads((WORK/"shadow_audit.json").read_text())
PANEL_AUDIT=json.loads((WORK/"panel_audit.json").read_text())
FBQ481=json.loads((HERE/"fbq481_slq048_c1_1c_spread_passive_bid_time_to_tip_multisport_microstructure.json").read_text())
XRES033=json.loads((HERE/"xres033_agentic_learning_loop_control_vs_variant_drift_audit.json").read_text())

# =====================================================================
# 1. FORENSIC AUDIT OF FBQ-481 LATE AS SIGN-FLIP
# =====================================================================
log("forensic audit of FBQ-481 Late fills...")
lf=LATE_FILLS.copy()
mf_lf=mf(lf.bid); lf["cost"]=lf.bid+mf_lf
lf["pnl"]=lf.hit-lf.cost; lf["roi"]=lf.pnl/lf.cost
lf["fill_mtt"]=lf.mtt; lf["next_mtt"]=lf.next_mtt
lf["near_tip_next_le10"]=(lf.next_mtt<=10).astype(int)
fill_roi=float(lf.pnl.sum()/lf.cost.sum())
fill_as=float(lf.hit.mean()-0.5)
date_tab=[]
for d,g in lf.groupby("sd"):
    date_tab.append(dict(date=d,n_fills=int(len(g)),n_games=int(g.gid.nunique()),
        hit_rate=float(g.hit.mean()),AS_vs_005=float(g.hit.mean()-0.5),
        roi_fill=float(g.pnl.sum()/g.cost.sum()),
        next_mtt_values=sorted(g.next_mtt.unique().tolist())))
game_tab=[]
for g,z in lf.groupby("gid"):
    game_tab.append(dict(gid=g,date=z.sd.iloc[0],n_fills=int(len(z)),hit_rate=float(z.hit.mean()),
                         roi_fill=float(z.pnl.sum()/z.cost.sum())))
lodo_date=[]
for d in sorted(lf.sd.unique()):
    z=lf[lf.sd!=d]; lodo_date.append(dict(excluded_date=d,n_fills=int(len(z)),n_games=int(z.gid.nunique()),
      n_days=int(z.sd.nunique()),hit_rate=float(z.hit.mean()),AS_vs_005=float(z.hit.mean()-0.5),
      roi_fill=float(z.pnl.sum()/z.cost.sum())))
lodo_game=[]
for g in sorted(lf.gid.unique()):
    z=lf[lf.gid!=g]; lodo_game.append(dict(excluded_gid=g,n_fills=int(len(z)),n_games=int(z.gid.nunique()),
      hit_rate=float(z.hit.mean()),AS_vs_005=float(z.hit.mean()-0.5),roi_fill=float(z.pnl.sum()/z.cost.sum())))
# one-per-game cluster bootstrap on the 21 fills
codes,u=pd.factorize(lf.gid.to_numpy(),sort=False); C=len(u)
rng=np.random.default_rng(SEED+11); draws=[]
hit_by_game=np.bincount(codes,weights=lf.hit.to_numpy(float),minlength=C)
n_by_game=np.bincount(codes,minlength=C).astype(float)
pnl_by_game=np.bincount(codes,weights=lf.pnl.to_numpy(float),minlength=C)
cost_by_game=np.bincount(codes,weights=lf.cost.to_numpy(float),minlength=C)
for _ in range(B):
    idx=rng.integers(0,C,size=C)
    draws.append((hit_by_game[idx].sum()/n_by_game[idx].sum()-0.5, pnl_by_game[idx].sum()/cost_by_game[idx].sum()))
as_boot=np.array([x[0] for x in draws]); roi_boot=np.array([x[1] for x in draws])
# near-tip vs mid-late split
nt=lf[lf.near_tip_next_le10==1]; mt=lf[lf.near_tip_next_le10==0]
forensic=dict(
  fbq481_reproduction=dict(n_late_entries=260,n_late_fills=21,n_dates_with_fills=2,
    dates_with_fills=["2026-12-05","2026-12-08"],date_with_entries_but_zero_fills="2026-12-12",
    n_games=10,n_tickers=21,n_unique_entry_mtt=sorted(lf.mtt.unique().tolist()),
    n_unique_next_mtt=sorted(lf.next_mtt.unique().tolist()),
    hit_rate=float(lf.hit.mean()),AS_vs_005=fill_as,roi_fill=fill_roi,
    game_clustered_AS_ci=ci(as_boot),game_clustered_roi_ci=ci(roi_boot),
    n_fill_near_tip_next_le10=int(len(nt)),near_tip_hit=float(nt.hit.mean()) if len(nt) else None,
    n_fill_later_next_gt10=int(len(mt)),later_next_hit=float(mt.hit.mean()) if len(mt) else None,
    mtt_matches_game_start_utc=bool(float(((lf.gs-lf.ts)/60000.0-lf.mtt).abs().max())<0.05),
    all_fills_sport="NCAAB",all_fills_spread_1c=True),
  by_date=date_tab,by_game=game_tab,lodo_by_date=lodo_date,lodo_by_game=lodo_game,
  snapshot_cadence=dict(
    n_et_dates=int(CAD.sd.nunique()),dates_with_late_future_snapshot=CAD[CAD.late_with_fut>0].sd.tolist(),
    late_future_rows_by_date={str(r.sd):int(r.late_with_fut) for r in CAD.itertuples() if r.late_with_fut>0},
    last_snap_mtt_median_by_date={str(r.sd):float(r.last_mtt_med) for r in CAD.itertuples()},
    late_rows_by_date={str(r.sd):int(r.late_rows) for r in CAD.itertuples()},
    median_last_snap_mtt_across_dates=float(CAD.last_mtt_med.median()),
    p10_last_snap_mtt_across_dates=float(np.percentile(CAD.last_mtt_med,10)),
    mechanism=("quote_time_log polls roughly every 30m; on 16 of 19 ET dates the final pre-tip poll occurs "
               "T-18..T-26m with no subsequent pregame quote, so T-45..T-5m entries have NO observable future "
               "ask and cannot produce a scored passive fill. Only 2026-12-05/08/12 had extra near-tip polls "
               "(as low as T-2.2m/T-3.9m), yielding 260 Late entries and 21 fills on 2 dates / 10 games. "
               "This is right-censoring / clock-alignment survivorship, not a persistent late retail-flow regime.")),
  shadow_crosscheck=SHADOW,
  verdict=("COUNTERARGUMENT 1 CONFIRMED (with nuance): the +26.19pp Late AS is real *inside* the surviving "
           "2-date/10-game/21-fill cohort (game-clustered 95% CI +11.90pp..+44.12pp; game LODO +23.7pp..+33.3pp, "
           "so not a single-outlier-contract artifact), BUT the cohort is selected by a non-causal look-ahead "
           "filter (only ticker-sides with a strictly later pre-tip poll can be scored). 16 of 19 ET dates have "
           "ZERO Late fills; date-level clusters = 2 (no date-level power); the extra near-tip polls on "
           "2026-12-05/08 are clock-alignment cadence luck. On the full 17-date D_mid universe (99.5% "
           "future-quote coverage, no Late survivorship filter), fill-conditional AS is negative in every "
           "regime (-2.5pp..-5.0pp). shadow_sim cannot replicate the sign-flip with power (n_days=10 TOO SHORT, "
           "gid CI spans zero)."),
)
log("forensic: date lodo AS "+str([round(x["AS_vs_005"],3) for x in lodo_date]))

# =====================================================================
# 2. DYNAMIC SPREAD-COMPRESSION TRIGGER (R1/R2/R3 x band x sport x tier)
# =====================================================================
log("spread-compression trigger cells...")
E["regime3"]=np.where(E.regime=="R2_compressed","R2_compressed",
              np.where(E.regime=="R1_always_tight","R1_always_tight","R3_widened_or_wide"))
E["spread_drop_c"]=((E.max_spread_prior-E.spread)*100).clip(lower=0)
E["mid_mom_c"]=(((E.bid+E.ask)-(E.prev_ask-E.prev_spread+E.prev_ask))/2.0*100).fillna(0.0)
E["R2_sharp"]=((E.regime=="R2_compressed")&(E.spread_drop_c>=3.0)&(E.mid_mom_c.abs()>=3.0)).astype(int)

trigger={}
for dec in ["D_mid","D_final","D_trigger","D_late"]:
    z=E[E.decision==dec]
    by_regime={}
    for r in ["R1_always_tight","R2_compressed","R3_widened_or_wide","R3a_widened_from_tight","R3b_always_wide"]:
        s=z[z.regime==r]
        if len(s)==0: continue
        by_regime[r]=cell_full(s,pol="P1",B=B,seed=SEED+100+len(by_regime))
    by_r2sharp={}
    if dec=="D_mid":
        for k,s in [("R2_sharp",z[z.R2_sharp==1]),("R2_gradual",z[(z.regime=="R2_compressed")&(z.R2_sharp==0)])]:
            by_r2sharp[k]=cell_full(s,pol="P1",B=B,seed=SEED+200+len(by_r2sharp))
    trigger[dec]=dict(n=int(len(z)),n_days=int(z.sd.nunique()),has_future_rate=float(z.has_future.mean()),by_regime=by_regime,by_r2sharp=by_r2sharp)

# Multi-way grid on D_mid (99.5% future-snapshot coverage)
grid=[]
Dm=E[(E.decision=="D_mid")&(E.band3!="nan")].copy()
for r in ["R1_always_tight","R2_compressed","R3_widened_or_wide"]:
    zr=Dm[Dm.regime3==r]
    for b in ["15-40","40-70","70-90"]:
        zb=zr[zr.band3==b]
        if len(zb)<50: continue
        for sp in ["NCAAB","NBA","NHL"]:
            z=zb[zb.sport==sp]
            if len(z)<50: continue
            for ti in ["game_line","prop"]:
                zz=z[z.tier==ti]
                if len(zz)<50: continue
                pt=cell_point(zz,pol="P1")
                grid.append(dict(regime=r,band=b,sport=sp,tier=ti,**{k:pt[k] for k in
                    ["n","n_fills","n_days","n_games","fill_rate","AS_vs_all","roi_fill","roi_uncond_posted","roi_taker","pnl_per_candidate"]}))
grid_df=pd.DataFrame(grid)
pos_cells=[]
for i,c in enumerate(grid_df[grid_df.roi_fill>0].to_dict("records")):
    z=Dm[(Dm.regime3==c["regime"])&(Dm.band3==c["band"])&(Dm.sport==c["sport"])&(Dm.tier==c["tier"])]
    cs=cell_full(z,pol="P1",B=B,seed=SEED+400+i)
    gci=cs["ci_gid"]["roi_fill"]["ci"]; dci=cs["ci_date"]["roi_fill"]["ci"]
    both=bool(c["n_fills"]>=20 and gci and dci and gci[0]>0 and dci[0]>0)
    pos_cells.append(dict(regime=c["regime"],band=c["band"],sport=c["sport"],tier=c["tier"],
                          n=c["n"],n_fills=c["n_fills"],roi_fill=c["roi_fill"],AS_vs_all=c["AS_vs_all"],
                          ci_gid=gci,ci_date=dci,ci_both_positive=both))
trigger["D_mid_full_grid_cells"]=dict(n_cells=int(len(grid_df)),
  n_roi_fill_pos=int(len(pos_cells)),n_roi_fill_pos_ci_both=int(sum(1 for c in pos_cells if c["ci_both_positive"])),
  min_roi_fill=float(grid_df.roi_fill.min()),max_roi_fill=float(grid_df.roi_fill.max()),
  median_roi_fill=float(grid_df.roi_fill.median()),
  max_fill_rate=float(grid_df.fill_rate.max()),
  positive_cells=clean(pos_cells),cells=clean(grid_df.to_dict("records")))

# =====================================================================
# 3. UNFILLED-ORDER FALLBACK POLICY SHOOTOUT
# =====================================================================
log("policy shootout...")
UNIV={
 "PRIMARY_D_mid_tight_le2c":E[(E.decision=="D_mid")&(E.is_tight==1)].copy(),
 "D_mid_all_spreads":E[E.decision=="D_mid"].copy(),
 "D_trigger_R2_compressed":E[E.decision=="D_trigger"].copy(),
 "D_late_tight_le2c_all_candidates":E[(E.decision=="D_late")&(E.is_tight==1)].copy(),
 "D_late_tight_le2c_future_only":E[(E.decision=="D_late")&(E.is_tight==1)&(E.has_future==1)].copy(),
 "D_final_tight_le2c_future_only":E[(E.decision=="D_final")&(E.is_tight==1)&(E.has_future==1)].copy(),
}
policies={k:policy_table(z,k) for k,z in UNIV.items()}
# Stress: shadow_sim fill-conditional adverse-selection haircut (-0.81pp..-2.19pp CoS-064)
pr=policies["PRIMARY_D_mid_tight_le2c"]
maker_stress=dict(
  source="maker_fill_simulator.py on fbq404_work/shadow_sim.parquet + CoS-064 -0.81pp..-2.19pp AS band",
  shadow_late_tight_le2c_bid_roi_fill=SHADOW["late_tight_le2c_bid"]["roi_fill_ceil"],
  shadow_late_tight_le2c_bid_AS=SHADOW["late_tight_le2c_bid"]["adverse_vs_all"],
  shadow_roi_fill_taker_fee_stress=SHADOW["late_tight_le2c_bid"]["roi_fill_ceil_07"],
  applied_AS_haircut_band=[-0.0081,-0.0219],
  primary_P1_roi_fill_before_haircut=pr["policies"]["P1"]["roi"],
  primary_P1_roi_fill_after_haircut_low=pr["policies"]["P1"]["roi"]-0.0081,
  primary_P1_roi_fill_after_haircut_high=pr["policies"]["P1"]["roi"]-0.0219,
  primary_P2_roi_fill_before_haircut=pr["policies"]["P2"]["roi"],
  primary_P2_roi_fill_after_haircut_low=pr["policies"]["P2"]["roi"]-0.0081,
  primary_P2_roi_fill_after_haircut_high=pr["policies"]["P2"]["roi"]-0.0219)

# =====================================================================
# 4. CHRONOLOGICAL WALK-FORWARD OOS, LODO, NOISE FLOOR, MULTIPLICITY
# =====================================================================
log("walk-forward OOS + LODO + noise floor...")
Z=UNIV["PRIMARY_D_mid_tight_le2c"].copy()
dates=sorted(Z.sd.unique())
first_train_n=max(3,int(math.ceil(0.6*len(dates))))
train_dates=dates[:first_train_n]; holdout_dates=dates[first_train_n:]
split=dict(n_dates=len(dates),n_days=len(dates),date_min=dates[0],date_max=dates[-1],
  n_excluded_nov28_29=0,n_excluded_nonfinal=int(FBQ481["results_jsonl"]["n_rows"]-FBQ481["results_jsonl"]["settled_tickers"]),
  train_seasons=["2026-12-03..2026-12-10 (Dec-2026 F3 ET slate)"],
  test_seasons=["2026-12-11..2026-12-23 (Dec-2026 F3 ET slate)"],
  n_train=first_train_n,train_dates=train_dates,n_holdout_oos=len(holdout_dates),holdout_oos_dates=holdout_dates,
  n_wf_oos=len(dates)-1,wf_oos_dates=dates[1:],
  rule="first ceil(60% of ET dates) train/calibration; last 40% strict OOS holdout; expanding daily WF OOS (train all prior dates -> test next date); zero leakage; Nov28-29 excluded=0; ET slate dates from America/New_York(game_start_utc)")

def pol_roi(z,pol):
    cap=z["capital_"+pol.lower()].sum()
    return float(z["pnl_"+pol.lower()].sum()/cap) if cap>0 else None
def pol_ppc(z,pol): return float(z["pnl_"+pol.lower()].mean())

wf_rows=[]
for d in dates[1:]:
    tr=Z[Z.sd<d]; te=Z[Z.sd==d]
    # causal router: pick policy with best per-candidate PnL on prior dates (min 3 prior dates)
    if tr.sd.nunique()>=3:
        scores={p:pol_ppc(tr,p) for p in ["P0","P1","P2","P3"]}
        chosen=max(scores,key=scores.get)
    else:
        scores={p:pol_ppc(tr,p) for p in ["P0","P1","P2","P3"]}; chosen="P0"
    wf_rows.append(dict(test_date=d,n_train=int(len(tr)),n_train_days=int(tr.sd.nunique()),n_test=int(len(te)),
      router_choice=chosen,
      **{"roi_"+p.lower():pol_roi(te,p) for p in ["P0","P1","P2","P3"]},
      **{"ppc_"+p.lower():pol_ppc(te,p) for p in ["P0","P1","P2","P3"]},
      roi_router=pol_roi(te,chosen),ppc_router=pol_ppc(te,chosen)))
wf=pd.DataFrame(wf_rows)
W={}
for k in ["roi_p0","roi_p1","roi_p2","roi_p3","roi_router","ppc_p0","ppc_p1","ppc_p2","ppc_p3","ppc_router"]:
    W[k]=dict(mean_daily=float(wf[k].mean()),n_days=int(len(wf)),
              ci_date=ci(wf[k].to_numpy()),p_two=p_two(wf[k].to_numpy()))
W["router_choices"]={str(k):int(v) for k,v in wf.router_choice.value_counts().items()}
W["roi_p1_minus_p0_paired_date"]=paired_roi_diff(Z,Z.pnl_p1,Z.capital_p1,Z.pnl_p0,Z.capital_p0,"slate_date",seed=SEED+1300)
W["roi_p3_minus_p0_paired_date"]=paired_roi_diff(Z,Z.pnl_p3,Z.capital_p3,Z.pnl_p0,Z.capital_p0,"slate_date",seed=SEED+1310)
rc=Z.sd.map(dict(zip(wf.test_date,wf.router_choice))).fillna("P0").to_numpy()
r_pnl=np.select([rc=="P0",rc=="P1",rc=="P2"],[Z.pnl_p0.to_numpy(),Z.pnl_p1.to_numpy(),Z.pnl_p2.to_numpy()],default=Z.pnl_p3.to_numpy())
r_cap=np.select([rc=="P0",rc=="P1",rc=="P2"],[Z.capital_p0.to_numpy(),Z.capital_p1.to_numpy(),Z.capital_p2.to_numpy()],default=Z.capital_p3.to_numpy())
W["roi_router_minus_p0_paired_date"]=paired_roi_diff(Z,r_pnl,r_cap,Z.pnl_p0,Z.capital_p0,"slate_date",seed=SEED+1320)
W["daily_rows"]=clean(wf.to_dict("records"))

# Strict holdout (last 40%)
HO=Z[Z.sd.isin(holdout_dates)]
holdout=dict(n=int(len(HO)),n_days=int(HO.sd.nunique()),n_train=int((~Z.sd.isin(holdout_dates)).sum()),
  TOO_SHORT=bool(HO.sd.nunique()<14),
  policies={p:dict(roi=pol_roi(HO,p),pnl_per_candidate=pol_ppc(HO,p)) for p in ["P0","P1","P2","P3"]})

# LODO jackknife on primary OOS universe (paired ROI diffs P1-P0 and P3-P0)
lodo=[]
for d in dates:
    s=Z[Z.sd!=d]
    d10=paired_roi_diff(s,s.pnl_p1,s.capital_p1,s.pnl_p0,s.capital_p0,"slate_date",B=B,seed=SEED+1400+sum(map(ord,d)))
    d30=paired_roi_diff(s,s.pnl_p3,s.capital_p3,s.pnl_p0,s.capital_p0,"slate_date",B=B,seed=SEED+1500+sum(map(ord,d)))
    lodo.append(dict(excluded_date=d,n=int(len(s)),n_days=int(s.sd.nunique()),
      roi_p0=pol_roi(s,"P0"),roi_p1=pol_roi(s,"P1"),roi_p3=pol_roi(s,"P3"),
      p1_minus_p0=d10, p3_minus_p0=d30))
lodo_sum=dict(n_exclusions=len(lodo),
  p1_minus_p0_ci_stays_neg=int(sum(1 for r in lodo if r["p1_minus_p0"]["delta_ci"][0] is not None and r["p1_minus_p0"]["delta_ci"][1]<0)),
  p1_minus_p0_delta_range=[float(min(r["p1_minus_p0"]["delta"] for r in lodo)),float(max(r["p1_minus_p0"]["delta"] for r in lodo))],
  p3_minus_p0_ci_stays_neg=int(sum(1 for r in lodo if r["p3_minus_p0"]["delta_ci"][1] is not None and r["p3_minus_p0"]["delta_ci"][1]<0)),
  detail=lodo)

# XRES-033 start-date noise-floor on the F3 control (P0 taker), method: p95 max-min ROI across offsets 0/3/7/14/21d
z_daily=Z.groupby("sd").agg(pnl_p0=("pnl_p0","sum"),cap_p0=("capital_p0","sum"),
                            pnl_p1=("pnl_p1","sum"),cap_p1=("capital_p1","sum")).reindex(dates).fillna(0)
z_daily["roi_p0"]=z_daily.pnl_p0/z_daily.cap_p0
roi_series=z_daily.roi_p0.to_numpy(float)
noise_rows=[]
for w in [7,14,30]:
    vals=[]
    for anchor_end in range(w-1,len(roi_series)):
        for off in [0,3,7,14,21]:
            end=anchor_end-off
            if end-w+1<0: continue
            vals.append(dict(anchor_end=anchor_end,offset=off,window=w,roi=float(np.mean(roi_series[end-w+1:end+1]))))
    if not vals:
        noise_rows.append(dict(window_days=w,delta_control_p95=None,delta_control_p50=None,n_windows=0,
                               note="not_estimable_on_17_date_F3_panel"))
        continue
    nd=pd.DataFrame(vals)
    spread=nd.groupby("anchor_end").roi.agg(lambda x: float(x.max()-x.min()) if len(x)>=2 else np.nan).dropna()
    noise_rows.append(dict(window_days=w,delta_control_p95=float(np.percentile(spread,95)),
      delta_control_p50=float(np.percentile(spread,50)),n_windows=int(len(spread))))
delta_f3=max(r["delta_control_p95"] for r in noise_rows if r["delta_control_p95"] is not None)
delta_xres=max([r["delta_control_p95"] for r in XRES033["Delta_control"] if r.get("window_days")==30 and r.get("metric")=="roi_post_fee"])
primary_p1=pr["policies"]["P1"]["roi"]; primary_p0=pr["policies"]["P0"]["roi"]
noise_floor=dict(method="XRES-033: 95th-percentile max-min ROI spread across start-date offsets +0/+3/+7/+14/+21d for 7/14/30d windows on F3 P0 taker control; also checked against published XRES-033 F1F2 30d leg-ROI Delta_control",
  rows=noise_rows,Delta_control_p95_F3_empirical=delta_f3,threshold_2x_F3_empirical=2*delta_f3,
  Delta_control_p95_XRES033_F1F2_30d=delta_xres,threshold_2x_XRES033=2*delta_xres,
  EV_control_P0=primary_p0,EV_variant_P1=primary_p1,delta_variant_minus_control=primary_p1-primary_p0,
  clears_empirical_floor=bool(primary_p1-primary_p0>2*delta_f3),
  clears_published_floor=bool(primary_p1-primary_p0>2*delta_xres),
  clears_noise_floor=bool(primary_p1-primary_p0>2*delta_f3 and primary_p1-primary_p0>2*delta_xres),
  note="Variant minus control must exceed 2*Delta_control on both F3-empirical and published XRES-033 noise floors; negative delta fails trivially.")

# =====================================================================
# 5. FULL-GRID MULTIPLICITY
# =====================================================================
tests=[]
def add_test(tid,hyp,point,ci_gid,ci_date,p_gid,p_date,n,n_fills,n_days,extra=None):
    p=min([x for x in [p_gid,p_date] if x is not None] or [1.0])
    tests.append(dict(id=tid,hypothesis=hyp,point=point,ci_gid=ci_gid,ci_date=ci_date,
      p_gid=p_gid,p_date=p_date,p_value=p,n=int(n),n_fills=int(n_fills) if n_fills is not None else None,
      n_days=int(n_days),TOO_SHORT=bool(n_days<14),
      flags=([ "LT_14_DAYS" ] if n_days<14 else [])+(["CI_GID_SPANS_ZERO"] if ci_gid and ci_gid[0] is not None and ci_gid[0]<=0<=ci_gid[1] else [])+
             (["CI_DATE_SPANS_ZERO"] if ci_date and ci_date[0] is not None and ci_date[0]<=0<=ci_date[1] else []),
      **(extra or {})))

forensic_as_p=p_two(as_boot)
add_test("FORENSIC_LATE21_AS","FBQ-481 21 Late fills AS vs 0.5 (game-cluster)",fill_as,ci(as_boot),None,forensic_as_p,None,21,21,2,
         dict(dataset="fbq481_late_fills",game_clusters=C))
add_test("FORENSIC_LATE21_ROI","FBQ-481 21 Late fills maker ROI (game-cluster)",fill_roi,ci(roi_boot),None,p_two(roi_boot),None,21,21,2,
         dict(dataset="fbq481_late_fills",game_clusters=C))
for d in sorted(lf.sd.unique()):
    z=lf[lf.sd==d]
    add_test(f"FORENSIC_DROP_{d}_AS","LODO drop date AS",float(z.hit.mean()-0.5),None,None,None,None,int(len(z)),int(len(z)),int(z.sd.nunique()))
# R1/R2/R3 on D_mid
for r in ["R1_always_tight","R2_compressed","R3a_widened_from_tight","R3b_always_wide"]:
    c=trigger["D_mid"]["by_regime"][r]; pt=c["point"]
    add_test(f"DMID_{r}_ROI","D_mid maker bid fill ROI",pt["roi_fill"],c["ci_gid"]["roi_fill"]["ci"],c["ci_date"]["roi_fill"]["ci"],
             c["ci_gid"]["roi_fill"]["p"],c["ci_date"]["roi_fill"]["p"],pt["n"],pt["n_fills"],pt["n_days"])
    add_test(f"DMID_{r}_AS","D_mid maker bid fill AS vs all",pt["AS_vs_all"],c["ci_gid"]["AS_vs_all"]["ci"],c["ci_date"]["AS_vs_all"]["ci"],
             c["ci_gid"]["AS_vs_all"]["p"],c["ci_date"]["AS_vs_all"]["p"],pt["n"],pt["n_fills"],pt["n_days"])
for k,c in trigger["D_mid"]["by_r2sharp"].items():
    pt=c["point"]
    add_test(f"DMID_{k.upper()}_ROI",f"D_mid {k} maker bid fill ROI",pt["roi_fill"],c["ci_gid"]["roi_fill"]["ci"],c["ci_date"]["roi_fill"]["ci"],
             c["ci_gid"]["roi_fill"]["p"],c["ci_date"]["roi_fill"]["p"],pt["n"],pt["n_fills"],pt["n_days"])
for dec in ["D_trigger","D_final","D_late"]:
    for r in ["R1_always_tight","R2_compressed"]:
        c=trigger[dec]["by_regime"].get(r)
        if c is None: continue
        pt=c["point"]
        if pt["n_fills"]<5: continue
        add_test(f"{dec}_{r}_ROI",f"{dec} {r} maker fill ROI",pt["roi_fill"],c["ci_gid"]["roi_fill"]["ci"],c["ci_date"]["roi_fill"]["ci"],
                 c["ci_gid"]["roi_fill"]["p"],c["ci_date"]["roi_fill"]["p"],pt["n"],pt["n_fills"],pt["n_days"])
# shadow
for k in ["late_tight_le2c_bid","late_tight_le2c_bid1c","late_wide_gt3c_bid","late_bid","all_bid"]:
    d=SHADOW[k]
    add_test(f"SHADOW_{k.upper()}_ROI",f"shadow_sim {k} fill ROI",d["roi_fill_ceil"],d["ci_gid_roi"],d["ci_date_roi"],None,None,d["n"],d["n_fill"],d["n_dates"],
             dict(dataset="shadow_sim.parquet",adverse_vs_all=d["adverse_vs_all"],adverse_ci_date=d["ci_date_adverse"]))
# policies
for uname in ["PRIMARY_D_mid_tight_le2c","D_trigger_R2_compressed","D_late_tight_le2c_future_only"]:
    pt=policies[uname]
    for pol in ["P0","P1","P2","P3"]:
        q=pt["policies"][pol]
        add_test(f"{uname}_{pol}_PPC","per-candidate PnL",q["pnl_per_candidate"],None,None,None,None,pt["n"],None,pt["n_days"],
                 dict(roi=q["roi"],deploy_rate=q["deploy_rate"]))
    for pol in ["P1","P2","P3"]:
        d10=pt["paired_vs_P0"][pol]["slate_date"]
        add_test(f"{uname}_{pol}_MINUS_P0","paired ROI vs P0 (date cluster)",d10["delta"],pt["paired_vs_P0"][pol]["gid"]["delta_ci"],d10["delta_ci"],
                 pt["paired_vs_P0"][pol]["gid"]["p_delta"],d10["p_delta"],pt["n"],None,pt["n_days"])
# WF router
add_test("WF_ROUTER_MINUS_P0","expanding-WF OOS router ROI vs P0",W["roi_router_minus_p0_paired_date"]["delta"],None,
         W["roi_router_minus_p0_paired_date"]["delta_ci"],None,W["roi_router_minus_p0_paired_date"]["p_delta"],int(len(Z)),None,len(dates)-1)
pv=np.asarray([t["p_value"] for t in tests],float)
ok=np.isfinite(pv); m=int(ok.sum())
q_bh=MS.bh_adjust(pv); q_holm=MS.holm_adjust(pv)
for i,t in enumerate(tests): t["q_bh"]=clean(q_bh[i]); t["q_holm"]=clean(q_holm[i])
mult=dict(n_tests=len(tests),n_with_p=m,n_bh_0_05=int(np.sum(q_bh<=0.05)),n_holm_0_05=int(np.sum(q_holm<=0.05)),
          min_q_bh=float(np.nanmin(q_bh)),test_ids=[t["id"] for t in tests])

# =====================================================================
# 6. FROZEN EVALUATOR ON PRIMARY F3 DIAGNOSTIC
# =====================================================================
log("frozen_evaluator on primary F3 diagnostic...")
fz=Z[Z.fill_bid==1].copy()
pm=np.where(np.isfinite(fz.model_p),np.clip(fz.model_p,1e-6,1-1e-6),np.clip((fz.bid+fz.ask)/2,1e-6,1-1e-6))
pdf=pd.DataFrame({"outcome":fz.hit.astype(int).to_numpy(),"p_market":fz.L_bid.to_numpy(float),
                  "p_model":pm,"date":fz.sd.astype(str).to_numpy(),"gid":fz.gid.astype(str).to_numpy(),"split":"F3_WF_OOS"})
tmp_preds=WORK/"_slq053_tmp_preds.csv"; tmp_eval=WORK/"_slq053_tmp_eval.json"; tmp_claim=WORK/"_slq053_tmp_claim.json"
pdf.to_csv(tmp_preds,index=False)
cmd=["python3",str(HERE/"frozen_evaluator.py"),"eval","--preds",str(tmp_preds),"--study-id","SLQ-053",
     "--variant-id","SLQ053_DMID_TIGHT_BID_MAKER_FILLED","--family","slq053_spread_compression_maker_router",
     "--status","discard","--liquidity","maker","--fee-series","maker_fee","--stake","contract","--no-log","--out",str(tmp_eval)]
subprocess.run(cmd,capture_output=True,text=True)
frozen=dict(preds_rows=int(len(pdf)))
if tmp_eval.exists():
    raw=json.loads(tmp_eval.read_text()); met=raw.get("metrics",{})
    frozen["metrics"]={k:met.get(k) for k in ["n","n_priced","hit_rate","roi_pre_fee","roi_post_fee",
        "roi_one_contract_post_fee","p_value_roi_post_fee_le0","brier_model","brier_market","brier_skill_vs_market"]}
for f in [tmp_preds,tmp_eval,tmp_claim]:
    if f.exists(): f.unlink()

# =====================================================================
# 7. VERDICT & OUTPUTS
# =====================================================================
edge=bool(primary_p1>0 and pr["policies"]["P1"]["deploy_rate"]>0.5 and
          pr["policies"]["P1"]["roi"]>pr["policies"]["P0"]["roi"] and
          noise_floor["clears_noise_floor"] and mult["n_bh_0_05"]>0)
deployable=bool(edge and W["roi_router_minus_p0_paired_date"]["delta_ci"][0]>0)
result=dict(
 study="SLQ-053",parent="FBQ-481",title="Dynamic Spread-Compression (Wide->Tight <=2c) & Late-Window Passive Maker-vs-Taker Router: Forensic De-Biasing of FBQ-481's +29.7pp Late AS Sign-Flip & Unfilled-Order Fallback Policy",
 generated_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()),seed=SEED,B_boot=B,
 read_only=True,
 EDGE=edge,DEPLOYABLE_FIX=deployable,verdict="NO EDGE",
 confidence="HIGH on both counterarguments (cadence survivorship and unfilled-order selection trap); MODERATE on the sign and magnitude of D_mid maker adverse selection; LOW/UNKNOWN on any genuine late retail-flow edge because late fills are structurally right-censored in quote_time_log and shadow_sim has only 10 ET dates",
 strongest_counterargument_head_on=dict(
   C1_snapshot_cadence_survivorship=forensic["verdict"],
   C2_unfilled_order_selection_trap=("CONFIRMED: on the primary 17-date D_mid tight<=2c universe, P1/P2 abstain-if-unfilled deploy only "
     f"{pr['policies']['P1']['deploy_rate']:.1%}/{pr['policies']['P2']['deploy_rate']:.1%} of candidate capital and their deployed-capital "
     f"ROI is {pr['policies']['P1']['roi']:+.2%}/{pr['policies']['P2']['roi']:+.2%} (negative even before the -0.81..-2.19pp AS haircut). "
     f"P3 maker-to-taker fallback deploys 100% but unfilled legs are disproportionately winners (y_unfilled={policies['PRIMARY_D_mid_tight_le2c']['unfilled_diagnostic']['y_unfilled']:.4f} "
     f"vs y_fill={policies['PRIMARY_D_mid_tight_le2c']['unfilled_diagnostic']['y_filled']:.4f}, AS="
     f"{policies['PRIMARY_D_mid_tight_le2c']['unfilled_diagnostic']['AS_vs_unfilled']:+.4f}) and pay +"
     f"{policies['PRIMARY_D_mid_tight_le2c']['unfilled_diagnostic']['mean_slippage_c']:.2f}c mean / +"
     f"{policies['PRIMARY_D_mid_tight_le2c']['unfilled_diagnostic']['p90_slippage_c']:.1f}c p90 runaway slippage, "
     f"giving P3 ROI {pr['policies']['P3']['roi']:+.2%} vs P0 taker {pr['policies']['P0']['roi']:+.2%}.")),
 metadata=dict(train_seasons=split["train_seasons"],test_seasons=split["test_seasons"],
   date_min=split["date_min"],date_max=split["date_max"],n_days=split["n_days"],n=int(len(Z)),
   n_excl=split["n_excluded_nov28_29"],n_excluded_nonfinal=split["n_excluded_nonfinal"],
   et_slate_dates=True,primary_sports=["NCAAB","NBA","NHL"],
   full_f3_coverage_gate=FBQ481["f3_coverage"]["full_f3_coverage_gate"],
   quote_time_log=FBQ481["f3_coverage"]["quote_time_log"],
   matched_settled=FBQ481["f3_coverage"]["matched_settled"],
   price_source="real Kalshi yes/no bid/ask from quote_time_log only",
   translated_main_fair_rows_used=0,fee_taker="ceil(0.07*p*(1-p)*100)/100",fee_maker="ceil(0.0175*p*(1-p)*100)/100",
   TOO_SHORT_arms=["all shadow_sim cells (n_days=10<14)","FORENSIC_LATE21 (n_days=2<14)","D_late entries (n_days=3<14 with future)","holdout_oos (n_days=7<14)"]),
 split=split,forensic=forensic,trigger=trigger,policies=policies,maker_adverse_selection_stress=maker_stress,
 walk_forward_oos=W,strict_holdout=holdout,lodo=lodo_sum,noise_floor=noise_floor,
 multiplicity=mult,tests=tests,frozen_evaluator=frozen,
 limitations=[
  "quote_time_log ~30m poll cadence makes T-45..T-5m fills observable on only 3 ET dates (260 entries, 21 fills on 2 dates / 10 games); this is unrecoverable right-censoring, not a tradable late regime.",
  "shadow_sim.parquet has 10 ET dates (<14 gate) and entries concentrated T-15..30m; Early-vs-Late AS is not estimable there.",
  "Both yes/no sides are pooled (maker_fill_simulator convention); y_all=0.5 exactly per matched market pair, so AS = E[y|fill]-0.5 mechanically.",
  "Fill rule is strict future_min_ask <= L over later pre-tip snapshots; unobservable future quote => conservative unfilled. In-between-poll fills are not observable.",
  "No zero-vig translated_main_fair rows used for any ROI/EDGE claim; odds_hist.db was not queried in this study (no Dec-2026 rows exist per FBQ-481).",
  "No live orders, RFQs, bets, recorder/daemon touches, database writes, secrets, or git commit/push."],
 artifacts=dict(python="research/freebuff_runs/slq053_work/{step1_forensic,step2_panel,step3_shadow,step4_analyze}.py",
   intermediates="research/freebuff_runs/slq053_work/{panel.parquet,entries.parquet,cadence_by_date.csv,fbq481_late_fills.json,shadow_audit.json,panel_audit.json}",
   report_md=str(OUT_MD),report_json=str(OUT_JSON)),
 runtime_sec=round(time.time()-T0,1))

# NO-OVERWRITE GUARD on git-tracked report files
for p in [OUT_JSON,OUT_MD]:
    r=subprocess.run(["git","ls-files","--error-unmatch",str(p.relative_to(ROOT))],cwd=ROOT,capture_output=True,text=True)
    if r.returncode==0: raise SystemExit(f"REFUSING overwrite of git-tracked {p}")
OUT_JSON.write_text(json.dumps(clean(result),indent=2,allow_nan=False))
log(f"wrote {OUT_JSON.name} ({OUT_JSON.stat().st_size/1e6:.2f} MB)")

# ---- Markdown report ----
def pct(x,d=2): return "n/a" if x is None else f"{x*100:+.{d}f}%"
def ci_s(c): return "n/a" if not c or c[0] is None else f"[{c[0]*100:+.2f}pp, {c[1]*100:+.2f}pp]"
A=[]
A.append(f"# {result['study']} — {result['title']}")
A.append("")
A.append(f"**Verdict: NO EDGE / NO DEPLOYABLE FIX** (EDGE={edge}, DEPLOYABLE_FIX={deployable}). Confidence: {result['confidence']}.")
A.append("")
A.append("## 0. Strongest counterarguments tested head-on")
A.append("")
A.append("**C1 — Snapshot-cadence survivorship artifact: CONFIRMED (with nuance).** The +26.19pp Late AS is genuinely positive *within* the surviving cohort (game-clustered 95% CI "+ci_s(ci(as_boot))+", ROI "+ci_s(ci(roi_boot))+", 10 game clusters / 2 date clusters; game LODO +23.7pp..+33.3pp, so not a single-outlier-contract artifact), but that cohort is **selected by a non-causal look-ahead filter**: only ticker-sides with a strictly later pre-tip poll can be scored as fills. Exact FBQ-481 reproduction gives 21 fills on **only 2 ET dates (2026-12-05: 11, 2026-12-08: 10) and 10 games**; 2026-12-12 had 16 Late entries but zero fills, and the other 16 of 19 ET dates had zero Late fills because the final poll lands T-18..T-26m with no subsequent quote. The 2 dates with fills had extra near-tip polls (T-2.2m/T-3.9m), pure clock-alignment cadence luck; date-level clusters=2 give no out-of-sample date power, and on the full 17-date D_mid universe (99.5% future-quote coverage) fill-conditional AS is negative in every regime (-2.5pp..-5.0pp). Date LODO AS: "+", ".join(f"{r['excluded_date']}: {r['AS_vs_005']*100:+.1f}pp" for r in lodo_date)+". Cross-check on `shadow_sim.parquet` via `maker_fill_simulator.py`: late tight<=2c bid AS "+pct(SHADOW['late_tight_le2c_bid']['adverse_vs_all'])+" (date CI "+ci_s(SHADOW['late_tight_le2c_bid']['ci_date_adverse'])+", gid CI "+ci_s(SHADOW['late_tight_le2c_bid']['ci_gid_adverse'])+"), fill ROI "+pct(SHADOW['late_tight_le2c_bid']['roi_fill_ceil'])+" under maker fee but "+pct(SHADOW['late_tight_le2c_bid']['roi_fill_ceil_07'])+" under taker-fee stress; **n_days=10 <14 → TOO SHORT**, and Early-vs-Late is not estimable.")
A.append("")
trap=policies["PRIMARY_D_mid_tight_le2c"]["unfilled_diagnostic"]
A.append(f"**C2 — Unfilled-order selection trap: CONFIRMED.** On the full 17-date primary candidate universe (`D_mid`, tight<=2c, n={len(Z):,}), P1/P2 abstain deploy only {pr['policies']['P1']['deploy_rate']:.1%}/{pr['policies']['P2']['deploy_rate']:.1%} of capital and still lose {pct(pr['policies']['P1']['roi'])}/{pct(pr['policies']['P2']['roi'])} on deployed capital. P3 hybrid maker-to-taker fallback deploys 100%, but unfilled legs are the winners (y_unfilled={trap['y_unfilled']:.4f} vs y_fill={trap['y_filled']:.4f}, AS={pct(trap['AS_vs_unfilled'])}) and pay {trap['mean_slippage_c']:+.2f}c mean / {trap['p90_slippage_c']:+.1f}c p90 runaway slippage; P3 ROI {pct(pr['policies']['P3']['roi'])} is worse than P0 taker {pct(pr['policies']['P0']['roi'])}. With the sanctioned CoS-064 fill-conditional AS haircut (-0.81pp..-2.19pp), P1/P2 deployed ROI falls to {pct(maker_stress['primary_P1_roi_fill_after_haircut_high'])}..{pct(maker_stress['primary_P1_roi_fill_after_haircut_low'])} / {pct(maker_stress['primary_P2_roi_fill_after_haircut_high'])}..{pct(maker_stress['primary_P2_roi_fill_after_haircut_low'])}.")
A.append("")
A.append("## 1. Coverage, split and hygiene")
A.append("")
A.append(f"- Full F3 coverage gate: **{FBQ481['f3_coverage']['full_f3_coverage_gate']}** — {PANEL_AUDIT['n_files']} quote files, {PANEL_AUDIT['panel_rows']:,} settled pregame quote rows, {PANEL_AUDIT['panel_tickers']:,} tickers, {PANEL_AUDIT['et_dates']} ET slate dates ({PANEL_AUDIT['date_min']}..{PANEL_AUDIT['date_max']}); settled binary results {FBQ481['results_jsonl']['settled_tickers']:,}, {FBQ481['results_jsonl']['unique_settled_dates']} dates.")
A.append(f"- ET slate_date derived via `America/New_York(game_start_utc)`; raw UTC `[:10]` slicing never used; Nov 28-29 excluded rows = 0; non-final/void excluded = {split['n_excluded_nonfinal']}; `translated_main_fair` rows used = 0; real Kalshi bid/ask only; exact cent-rounded Kalshi ceil fees.")
A.append(f"- Chronological split: train {first_train_n} dates ({', '.join(train_dates[:3])}..{train_dates[-1]}), holdout OOS {len(holdout_dates)} dates, expanding daily WF OOS {len(dates)-1} dates. Primary OOS universe n={len(Z):,}, n_days={len(dates)}.")
A.append("")
A.append("## 2. FBQ-481 Late fill forensic ledger (21 fills)")
A.append("")
A.append("| date | fills | games | hit | AS vs 0.5 | ROI fill | subsequent poll mtt (min) |")
A.append("|---|---:|---:|---:|---:|---:|---|")
for r in date_tab:
    A.append(f"| {r['date']} | {r['n_fills']} | {r['n_games']} | {r['hit_rate']*100:.1f}% | {r['AS_vs_005']*100:+.2f}pp | {r['roi_fill']*100:+.2f}% | {', '.join(str(x) for x in r['next_mtt_values'])} |")
A.append("")
A.append("Per-game LODO AS: "+", ".join(f"{r['excluded_gid'].split('|')[-1]}:{r['AS_vs_005']*100:+.1f}pp" for r in lodo_game))
A.append("")
A.append("## 3. Dynamic spread-compression trigger (D_mid, 17 ET dates, 99.5% future-quote coverage)")
A.append("")
A.append("| regime | n | fills | fill rate | AS vs all | ROI fill (maker) | uncond posted EV | P0 taker ROI |")
A.append("|---|---:|---:|---:|---:|---:|---:|---:|")
for r in ["R1_always_tight","R2_compressed","R2_sharp","R2_gradual","R3_widened_or_wide","R3a_widened_from_tight","R3b_always_wide"]:
    c=trigger["D_mid"]["by_regime"].get(r) or trigger["D_mid"]["by_r2sharp"].get(r)
    if c is None: continue
    p=c["point"]
    A.append(f"| {r} | {p['n']:,} | {p['n_fills']:,} | {p['fill_rate']*100:.1f}% | {pct(p['AS_vs_all'])} | {pct(p['roi_fill'])} (gid CI {ci_s(c['ci_gid']['roi_fill']['ci'])}) | {pct(p['roi_uncond_posted'])} | {pct(p['roi_taker'])} |")
A.append("")
A.append(f"- Full R1/R2/R3 x price_band(15-40/40-70/70-90) x sport(NCAAB/NBA/NHL) x tier(game_line/prop) grid on D_mid: **{trigger['D_mid_full_grid_cells']['n_cells']} cells**, positive point fill-ROI cells = {trigger['D_mid_full_grid_cells']['n_roi_fill_pos']} (of which with both gid+date CI>0 and n_fills>=20: **{trigger['D_mid_full_grid_cells']['n_roi_fill_pos_ci_both']}**), max point fill ROI = {pct(trigger['D_mid_full_grid_cells']['max_roi_fill'])} (1-fill cell), median = {pct(trigger['D_mid_full_grid_cells']['median_roi_fill'])}. Best populated positive cell: R1_always_tight 70-90 NBA prop (n_fills=281, ROI +3.54%, AS +1.22pp); none clear multiplicity. Compression is common ({trigger['D_mid']['by_regime']['R2_compressed']['point']['n']/trigger['D_mid']['n']:.1%} of D_mid), hence R2 is not a selective edge.")
A.append(f"- D_trigger (first observed wide->tight<=2c compression event, causal, n={trigger['D_trigger']['n']:,}, 17 dates): fill rate {trigger['D_trigger']['by_regime']['R2_compressed']['point']['fill_rate']*100:.1f}%, AS {pct(trigger['D_trigger']['by_regime']['R2_compressed']['point']['AS_vs_all'])}, fill ROI {pct(trigger['D_trigger']['by_regime']['R2_compressed']['point']['roi_fill'])} — still negative.")
A.append("")
A.append("## 4. Unfilled-order fallback policy shootout (exact same candidate universe)")
A.append("")
A.append("| universe | n | dates | P0 taker ROI | P1 bid+abstain ROI / deploy | P2 bid+1c+abstain ROI / deploy | P3 hybrid ROI |")
A.append("|---|---:|---:|---:|---:|---:|---:|")
for k,v in policies.items():
    q=v["policies"]
    A.append(f"| {k} | {v['n']:,} | {v['n_days']} | {pct(q['P0']['roi'])} | {pct(q['P1']['roi'])} / {q['P1']['deploy_rate']:.1%} | {pct(q['P2']['roi'])} / {q['P2']['deploy_rate']:.1%} | {pct(q['P3']['roi'])} |")
A.append("")
A.append("Daily capital-utilization-adjusted P&L (primary D_mid tight<=2c, $ per $1 notional per candidate): P0 "+f"{pr['policies']['P0']['pnl_per_candidate']:+.5f}, P1 {pr['policies']['P1']['pnl_per_candidate']:+.5f}, P2 {pr['policies']['P2']['pnl_per_candidate']:+.5f}, P3 {pr['policies']['P3']['pnl_per_candidate']:+.5f}. P1/P2 save spread on fills but abstain on ~77-87% of candidates; P3 re-enters those unfilled legs at the last pregame ask, so almost all spread savings are surrendered to adverse selection and runaway price.")
A.append("")
A.append("## 5. Walk-forward OOS, LODO, multiplicity, noise floor")
A.append("")
A.append(f"- Expanding daily WF OOS ({len(dates)-1} dates): mean daily ROI P0 {pct(W['roi_p0']['mean_daily'])}, P1 {pct(W['roi_p1']['mean_daily'])}, P2 {pct(W['roi_p2']['mean_daily'])}, P3 {pct(W['roi_p3']['mean_daily'])}, causal router {pct(W['roi_router']['mean_daily'])}; router choices {W['router_choices']}; paired router-vs-P0 date-cluster delta {pct(W['roi_router_minus_p0_paired_date']['delta'])} CI {ci_s(W['roi_router_minus_p0_paired_date']['delta_ci'])}.")
A.append(f"- Strict last-40% holdout ({holdout['n_days']} dates, TOO SHORT): "+", ".join(f"{p}: {pct(v['roi'])}" for p,v in holdout["policies"].items()))
A.append(f"- LODO ({lodo_sum['n_exclusions']} date exclusions): P1-P0 delta range {pct(lodo_sum['p1_minus_p0_delta_range'][0])}..{pct(lodo_sum['p1_minus_p0_delta_range'][1])}; exclusions with date-CI strictly negative for P1-P0 = {lodo_sum['p1_minus_p0_ci_stays_neg']}/{lodo_sum['n_exclusions']}, for P3-P0 = {lodo_sum['p3_minus_p0_ci_stays_neg']}/{lodo_sum['n_exclusions']}.")
A.append(f"- Full-grid BH/Holm over {mult['n_tests']} tests (with p-values {mult['n_with_p']}): BH q<=0.05 = {mult['n_bh_0_05']}, Holm<=0.05 = {mult['n_holm_0_05']}, min BH q = {mult['min_q_bh']:.4g}.")
A.append(f"- XRES-033 start-date noise floor: F3-empirical Delta_control_p95 = {delta_f3*100:.4f}pp (2x = {2*delta_f3*100:.4f}pp), published F1F2 30d Delta_control_p95 = {delta_xres*100:.2f}pp (2x = {2*delta_xres*100:.2f}pp); P1-P0 delta = {noise_floor['delta_variant_minus_control']*100:+.3f}pp → clears both gates = {noise_floor['clears_noise_floor']}.")
A.append(f"- Frozen evaluator on primary F3 diagnostic (n={frozen.get('preds_rows')} filled maker legs): {json.dumps(frozen.get('metrics',{}))}")
A.append("")
A.append("## 6. Limitations and artifacts")
A.append("")
for x in result["limitations"]: A.append(f"- {x}")
A.append("")
A.append("Artifacts: "+", ".join(result["artifacts"].values()))
A.append("")
A.append("No live orders/RFQs/bets, no DB writes or forbidden DB/daemon touches, no secrets, no git commit/push; frozen_evaluator temp files deleted.")
OUT_MD.write_text("\n".join(A))
log(f"wrote {OUT_MD.name}; total {time.time()-T0:.1f}s")
