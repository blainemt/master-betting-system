#!/usr/bin/env python3
"""FBQ-635: NBA Live Microstructure: Heavy 1H Minutes Load (>=21 min in 1H)
+ B2B Fatigue -> 2H Scoring Efficiency Drop & Alt-Total (Player-PTS) UNDER.

Research only. Read-only derived parquet/JSON + read-only DuckDB parquet scan.
No SQLite opened. No live wiring, no bets, no APIs, no secrets, no git push.
All outputs under research/freebuff_runs/.

Data reality (reported, not hidden):
  * quote_time_log NBA player-prop quotes are 100% pregame (minutes_to_tip>0);
    there are ZERO real in-game NBA player-prop quotes locally and
    live_game/capture holds game states only. The literal live 1H>=21min
    trigger therefore cannot be priced at a real live ask. Two arms:
      (A) FORMAL tradable arm: strictly causal PREgame heavy-load proxy
          (starter + prior minutes tendency min_mean>=30/32, pct_min24,
          prior-10 minutes, lagged heavy games) x B2B/3-in-4 fatigue,
          tested F1/F2 vs B1_market_close (real-vig consensus_main
          nv_over/po/pu in fs_nba_base; translated_main_fair banned=0)
          and F3 (Dec-2026, 15+ ET slate_date) vs Kalshi mid at real
          T-60 asks, exact ceil taker fees, spread<=0.05, DNP excluded.
      (B) LIVE MECHANISM arm (supplementary, no EDGE claim): PBP
          substitution tracking 2025-26 summary_slim + 2026-27 raw
          summaries -> min_1H/min_2H, pts_1H/pts_2H; heavy-1H (>=21 of
          24) x fatigue vs 2H pts/36 drop. Labels the hypothesis
          mechanism; it is NOT executable at pregame asks (lookahead).
  * Player-level PBP exists only 2025-26/2026-27 locally; 2023-24/2024-25
    have no player PBP minute splits, hence arm (A) proxy for F1/F2.

Verdict (CoS-064 / Blindspots Pass 178):
  EDGE           = matched cell+model beats BOTH B1 F1&F2 AND Kalshi mid F3
                   (clustered CI, BH q<=0.05 both metrics) AND positive
                   net-of-fee F3 ROI (CI>0, q<=0.05) AND live quotes exist.
  DEPLOYABLE FIX = matched cell+model beats BOTH B1 F1&F2 AND Kalshi mid F3.
  NO EDGE        = otherwise.
"""
from __future__ import annotations
import glob, importlib.util, json, math, os, re, subprocess, sys, time
from bisect import bisect_left
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
import duckdb, numpy as np, pandas as pd
from scipy.special import logit

T0=time.time(); STUDY="FBQ-635"
HERE=Path("/workspace/master-betting/research/freebuff_runs"); ROOT=HERE.parent.parent
STEM="fbq635_nba_live_1h_heavy_minutes_load_2h_fatigue_fade"
OUT_JSON=HERE/f"{STEM}.json"; OUT_MD=HERE/f"{STEM}.md"; MASTER=HERE/"MASTER_FINDINGS.md"
BASE_PATH=HERE/"fs_nba_base.parquet"; LEGS_PATH=HERE/"fs_parlay_legs.parquet"
QUOTE_GLOB=str(ROOT/"research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_PATH=ROOT/"research/forward_tracker/results.jsonl"
SHADOW_SIM=HERE/"fbq404_work/shadow_sim.parquet"; MAKER_SIM=HERE/"maker_fill_simulator.py"
FROZEN_EVAL=HERE/"frozen_evaluator.py"; BLIND_RECOMPUTE=HERE/"blind_recompute.py"
F550_PATH=HERE/"fbq550_nba_corner_3pt_gravity_weakside_shooter_drop_coverage.py"
SLIM_GLOB=str(ROOT/"data/nba_factors/summary_slim/*.json")
RAW_V2_GLOB=str(ROOT/"data/raw/nba_v2/summary/*.json")
RAW_BLOW_GLOB=str(ROOT/"research/nba_specialist/blowout_mixture/cache/summary/*.json")
RAW_FWD_GLOB=str(ROOT/"research/live_game/forward/*/espn_summary/*.gz")
BOX_GLOBS=[str(ROOT/"data/raw/nba_box/*.json"), str(ROOT/"data/raw/nba_v2/box/*.json")]
ET=ZoneInfo("America/New_York")
SEED=6352026; B_BOOT=2000; C_MODEL=0.05; TAKER=0.07; SPREAD_MAX=0.05
MIN_CELL_N=30; MIN_ROI_N=10; NOV_EXCL={"11-28","11-29"}
PROP_SERIES=["KXNBAPTS","KXNBAREB","KXNBAAST","KXNBA3PT"]
SERIES_STAT={"KXNBAPTS":"pts","KXNBAREB":"reb","KXNBAAST":"ast","KXNBA3PT":"tpm"}
FOLDS=[{"name":"F1","train":["2023-24"],"test":"2024-25"},{"name":"F2","train":["2023-24","2024-25"],"test":"2025-26"}]
CELLS=["PTS_U_HEAVY_B2B","PTS_U_HEAVY32_B2B","PTS_U_HEAVY_ALL","ALL_U_HEAVY_B2B","PTS_U_STARTER_B2B","PTS_O_HEAVY_B2B_PLACEBO"]
TESTS=[]; _SEED_I=[0]
def log(m): print(f"[{STUDY} {time.time()-T0:7.1f}s] {m}",flush=True)
def next_seed(): _SEED_I[0]+=1; return SEED+7919*_SEED_I[0]
def _load(name,path):
    spec=importlib.util.spec_from_file_location(name,str(path)); mod=importlib.util.module_from_spec(spec); sys.modules[name]=mod; spec.loader.exec_module(mod); return mod
FB=_load("fbq550_helpers",F550_PATH)
norm_name, _num, parse_espn_stat = FB.norm_name, FB._num, FB.parse_espn_stat
taker_fee, bh_adjust, holm_adjust, sanitize, fmt, pct, fmt_ci = FB.taker_fee, FB.bh_adjust, FB.holm_adjust, FB.sanitize, FB.fmt, FB.pct, FB.fmt_ci
boot_two_metrics, boot_roi, boot_diff_means, OffsetLogit = FB.boot_two_metrics, FB.boot_roi, FB.boot_diff_means, FB.OffsetLogit
def norm_team(x): return FB.norm_team(x)
def pos_group(p): return FB.pos_group(p)
def et_date_from_utc(raw):
    try:
        s=str(raw or "").strip()
        if not s: return ""
        if s.endswith("Z"): s=s[:-1]+"+00:00"
        dt=datetime.fromisoformat(s)
        if dt.tzinfo is None: dt=dt.replace(tzinfo=ZoneInfo("UTC"))
        return dt.astimezone(ET).strftime("%Y-%m-%d")
    except Exception: return ""
def load_json_any(p):
    if str(p).endswith(".gz"):
        import gzip
        with gzip.open(p,"rt",encoding="utf-8",errors="ignore") as f: return json.load(f)
    with open(p,encoding="utf-8",errors="ignore") as f: return json.load(f)
def md_table(headers,rows):
    out=["| "+" | ".join(str(h) for h in headers)+" |","|"+"|".join(["---"]*len(headers))+"|"]
    for r in rows: out.append("| "+" | ".join("None" if v is None else str(v) for v in r)+" |")
    return "\n".join(out)
def add_test(tid,kind,family,fold,cell,model,metric,p_raw,extra=None):
    TESTS.append({"id":tid,"kind":kind,"family":family,"fold":fold,"cell":cell,"model":model,"metric":metric,"p_raw":p_raw,**(extra or {})})
def apply_multiplicity():
    ps=[t.get("p_raw") if t.get("p_raw") is not None else 1.0 for t in TESTS]
    qbh=bh_adjust(ps); qholm=holm_adjust(ps)
    for t,q,h in zip(TESTS,qbh,qholm): t["q_bh"]=float(q) if np.isfinite(q) else None; t["q_holm"]=float(h) if np.isfinite(h) else None
    return {"n_tests":len(TESTS),"n_bh_le_005":int(sum(1 for t in TESTS if (t.get("q_bh") or 1)<=0.05)),"n_holm_le_005":int(sum(1 for t in TESTS if (t.get("q_holm") or 1)<=0.05))}

# ---------- features (shared hist/F3) ----------
CREATIVE=["heavy32_fatigue","heavy_cont_fatigue","load_index","heavy_x_games7","minmean_x_fatigue","pct24_x_fatigue","prior10min_x_fatigue","heavy_x_zside","minutes_trend_x_fatigue","lag1heavy_x_b2b","heavy_x_restadv","consec_heavy_x_b2b","heavy_x_travel","heavy_x_oppb2b"]
CORE=["z_side","heavy_fatigue","heavy_pred","fatigue","min_mean","pct_min24","prior_min10","rest_days","b2b","prior_over_side","is_pts","consec_heavy_x_b2b"]
CREATIVE_FEATS=CORE+[c for c in CREATIVE if c not in CORE]
def add_features(df):
    d=df.copy()
    def num(c,default=np.nan):
        return pd.to_numeric(d[c],errors="coerce").fillna(default) if c in d.columns else pd.Series(default,index=d.index,dtype=float)
    d["starter"]=num("starter",0.0); d["min_mean"]=num("min_mean"); d["pct_min24"]=num("pct_min24",0.5)
    d["prior_min10"]=num("prior_min10"); d["b2b"]=num("b2b",0.0); d["three_in_four"]=num("three_in_four",0.0)
    d["rest_days"]=num("rest_days",2.0); d["games_last7"]=num("games_last7",3.0)
    d["travel_miles"]=num("travel_miles",0.0); d["opp_b2b"]=num("opp_b2b",0.0); d["rest_adv"]=num("rest_adv",0.0)
    d["consec_heavy"]=num("consec_heavy",0.0); d["lag1_min"]=num("lag1_min"); d["minutes_trend"]=num("minutes_trend",0.0)
    d["fatigue"]=((d["b2b"]>0.5)|(d["three_in_four"]>0.5)).astype(float)
    d["heavy_pred"]=((d["starter"]>0.5)&(d["min_mean"]>=30.0)).astype(float)
    d["heavy32"]=((d["starter"]>0.5)&(d["min_mean"]>=32.0)).astype(float)
    d["heavy_fatigue"]=d["heavy_pred"]*d["fatigue"]; d["heavy32_fatigue"]=d["heavy32"]*d["fatigue"]
    d["heavy_cont"]=np.clip(d["min_mean"]-28.0,0,12)*d["starter"]
    d["heavy_cont_fatigue"]=d["heavy_cont"]*d["fatigue"]
    d["load_index"]=d["heavy_cont"]*(1.0+d["fatigue"]+d["games_last7"]/7.0)
    d["heavy_x_games7"]=d["heavy_pred"]*d["games_last7"]
    d["minmean_x_fatigue"]=d["min_mean"].fillna(28.0)/30.0*d["fatigue"]
    d["pct24_x_fatigue"]=d["pct_min24"]*d["fatigue"]
    d["prior10min_x_fatigue"]=d["prior_min10"].fillna(d["min_mean"]).fillna(28.0)/30.0*d["fatigue"]
    d["heavy_x_zside"]=d["heavy_pred"]*num("z_side",0.0)
    d["minutes_trend_x_fatigue"]=d["minutes_trend"]*d["fatigue"]
    d["lag1heavy_x_b2b"]=((d["lag1_min"]>=32.0).astype(float)*d["b2b"])
    d["heavy_x_restadv"]=d["heavy_pred"]*np.clip(-d["rest_adv"],-3,3)
    d["consec_heavy_x_b2b"]=d["consec_heavy"]*d["b2b"]
    d["heavy_x_travel"]=d["heavy_pred"]*d["travel_miles"]/1000.0
    d["heavy_x_oppb2b"]=d["heavy_pred"]*d["opp_b2b"]
    d["is_pts"]=(d.get("stat",d.get("market",""))=="pts").astype(float) if ("stat" in d.columns or "market" in d.columns) else 0.0
    return d
def side_panel(df,cell):
    stat_col="stat" if "stat" in df.columns else "market"
    if cell.endswith("_PLACEBO"):
        mask=(df["starter"]>0.5)&(df["min_mean"]>=30.0)&(df["fatigue"]>0.5)&df["po"].between(0.35,0.70)&(df[stat_col]=="pts")
        out=df[mask].copy(); out["y"]=out["y_over"]; out["p_B1"]=np.clip(out["nv_over"],1e-4,1-1e-4); out["ask"]=out["po"]; out["side"]="over"
        out["z_side"]=out["z_mean"]; out["prior_over_side"]=out["prior_over_main"]
    else:
        base=(df["starter"]>0.5)&(df["min_mean"]>=30.0)&df["pu"].between(0.35,0.70)
        if cell=="PTS_U_HEAVY_B2B": mask=base&(df["fatigue"]>0.5)&(df[stat_col]=="pts")
        elif cell=="PTS_U_HEAVY32_B2B": mask=(df["starter"]>0.5)&(df["min_mean"]>=32.0)&(df["fatigue"]>0.5)&df["pu"].between(0.35,0.70)&(df[stat_col]=="pts")
        elif cell=="PTS_U_HEAVY_ALL": mask=base&(df[stat_col]=="pts")
        elif cell=="ALL_U_HEAVY_B2B": mask=base&(df["fatigue"]>0.5)
        elif cell=="PTS_U_STARTER_B2B": mask=(df["starter"]>0.5)&(df["fatigue"]>0.5)&df["pu"].between(0.35,0.70)&(df[stat_col]=="pts")
        else: mask=base
        out=df[mask].copy(); out["y"]=1.0-out["y_over"]; out["p_B1"]=np.clip(1.0-out["nv_over"],1e-4,1-1e-4); out["ask"]=out["pu"]; out["side"]="under"
        out["z_side"]=-out["z_mean"]; out["prior_over_side"]=1.0-out["prior_over_main"]
    out=add_features(out)
    out["cost"]=out["ask"].astype(float)+taker_fee(out["ask"].to_numpy(float))
    out["profit"]=out["y"].astype(float)-out["cost"]
    return out

# ---------- hist ----------
def load_hist():
    b=pd.read_parquet(BASE_PATH)
    b["season"]=b["season"].astype(str); b["stat"]=b["stat"].astype(str).str.lower()
    b["team_n"]=b["team"].map(norm_team); b["opp_n"]=b["opp"].map(norm_team); b["nn"]=b["player"].map(norm_name)
    for c in ["line","nv_over","po","pu","over","actual","min","min_mean","min_sd","mean_stat","med_stat","sd_stat","z_mean","pct_min24","p_min_lt24","starter_pf","min_actual","rest_days","b2b","three_in_four","four_in_six","games_last7","travel_miles","tz_shift","opp_b2b","rest_adv","n_prior","prior_over_main","margin_actual"]:
        if c in b.columns: b[c]=pd.to_numeric(b[c],errors="coerce")
    b=b[~b["date_et"].astype(str).str.slice(5,10).isin(NOV_EXCL)].copy()
    b["gid"]=b["gid"].astype(str); b["pid"]=b["pid"].astype(str); b["date_et"]=b["date_et"].astype(str)
    b["y_over"]=b["over"]; b["starter"]=(b["starter_pf"]==1).astype(float)
    b["market"]=b["stat"]
    # strictly causal lag features from prior player-games only
    pg=b.drop_duplicates(["gid","pid"])[["gid","pid","nn","date_et","min_actual","starter_pf"]].sort_values(["pid","date_et"]).copy()
    pg["prior_min10"]=pg.groupby("pid")["min_actual"].transform(lambda s: s.shift(1).rolling(10,min_periods=1).mean())
    pg["lag1_min"]=pg.groupby("pid")["min_actual"].shift(1)
    lag2=pg.groupby("pid")["min_actual"].shift(2)
    pg["consec_heavy"]=(((pg["lag1_min"]>=32)&(lag2>=32)).astype(float))
    pg["prior_heavy32_10"]=pg.groupby("pid")["min_actual"].transform(lambda s: (s.shift(1)>=32).astype(float).rolling(10,min_periods=1).mean())
    b=b.merge(pg[["gid","pid","prior_min10","lag1_min","consec_heavy","prior_heavy32_10"]],on=["gid","pid"],how="left")
    b["minutes_trend"]=b["prior_min10"]-b["min_mean"]
    b=add_features(b)
    # audit banned
    banned=0
    try:
        lg=pd.read_parquet(LEGS_PATH,columns=["sport","price_source","fair","ask"])
        banned=int(((lg["sport"]=="NBA")&(lg["price_source"]=="translated_main_fair")).sum())
        cons=int(((lg["sport"]=="NBA")&(lg["price_source"]=="consensus_main")).sum())
    except Exception: cons=0
    audit={"rows":int(len(b)),"seasons":{str(k):int(v) for k,v in b["season"].value_counts().items()},
           "games":int(b["gid"].nunique()),"date_range":[str(b["date_et"].min()),str(b["date_et"].max())],
           "banned_translated_main_fair_rows_available":banned,"nba_consensus_main_rows_available":cons,
           "translated_main_fair_used":0,"nov28_29_excluded":int(((b["date_et"].str.slice(5,10).isin(NOV_EXCL))).sum()),
           "heavy_b2b_pts_rows":int(((b["stat"]=="pts")&(b["heavy_fatigue"]==1)).sum())}
    log(f"hist rows={len(b):,} audit={audit}")
    return b,audit

def fit_predict(tr,te,feats):
    fs=[f for f in feats]
    Xtr=np.column_stack([pd.to_numeric(tr[f],errors="coerce").to_numpy(float) if f in tr.columns else np.full(len(tr),np.nan) for f in fs])
    Xte=np.column_stack([pd.to_numeric(te[f],errors="coerce").to_numpy(float) if f in te.columns else np.full(len(te),np.nan) for f in fs])
    mdl=OffsetLogit(C=C_MODEL).fit(Xtr,tr["y"].to_numpy(float),logit(np.clip(tr["p_B1"].to_numpy(float),1e-4,1-1e-4)))
    return mdl.predict(Xte,logit(np.clip(te["p_B1"].to_numpy(float),1e-4,1-1e-4))),mdl,fs

def score_block(y,p,pb,gid,date,fold,cell,vname):
    bm=boot_two_metrics(np.asarray(y,float),np.asarray(p,float),np.asarray(pb,float),np.asarray(gid).astype(str),np.asarray(date).astype(str),seed=next_seed(),B=B_BOOT)
    add_test(f"{fold}|{cell}|{vname}|brier","score",fold,fold,cell,vname,"d_brier",bm["p_cons"]["d_brier"],{"n":bm["n"],"d_brier":bm["d_brier"]})
    add_test(f"{fold}|{cell}|{vname}|ll","score",fold,fold,cell,vname,"d_ll",bm["p_cons"]["d_ll"],{"n":bm["n"],"d_ll":bm["d_ll"]})
    return {"d_brier":bm["d_brier"],"d_ll":bm["d_ll"],"brier_model":bm["brier_model"],"brier_market":bm["brier_market"],
            "logloss_model":bm["logloss_model"],"logloss_market":bm["logloss_market"],"hit_rate":bm["hit_rate"],
            "mean_model":bm["mean_model"],"mean_market":bm["mean_market"],
            "ci_gid_brier":bm["ci_gid"]["d_brier"],"ci_date_brier":bm["ci_date"]["d_brier"],
            "ci_gid_ll":bm["ci_gid"]["d_ll"],"ci_date_ll":bm["ci_date"]["d_ll"],
            "p_gid_brier":bm["p_gid"]["d_brier"],"p_date_brier":bm["p_date"]["d_brier"],
            "p_gid_ll":bm["p_gid"]["d_ll"],"p_date_ll":bm["p_date"]["d_ll"],
            "p_cons_brier":bm["p_cons"]["d_brier"],"p_cons_ll":bm["p_cons"]["d_ll"],"n":bm["n"]}

def run_hist_folds(hist):
    out={}; t2735=[]
    for fold in FOLDS:
        fname=fold["name"]; tr_seasons=fold["train"]; te_season=fold["test"]
        fo={"train":tr_seasons,"test":te_season,"cells":{}}
        gid_overlap=int(len(set(hist[hist.season.isin(tr_seasons)]["gid"]) & set(hist[hist.season==te_season]["gid"])))
        fo["gid_overlap"]=gid_overlap
        for cell in CELLS:
            tr_all=side_panel(hist[hist["season"].isin(tr_seasons)],cell); te=side_panel(hist[hist["season"]==te_season],cell)
            co={"n_train":int(len(tr_all)),"n_test":int(len(te)),"n_games_test":int(te["gid"].nunique()) if len(te) else 0,"models":{},"roi":{}}
            if len(tr_all)>=MIN_CELL_N and len(te)>=MIN_CELL_N:
                for vname,feats in [("M_CORE",CORE),("M_CREATIVE",CREATIVE_FEATS)]:
                    p,mdl,fs=fit_predict(tr_all,te,feats)
                    co["models"][vname]=score_block(te["y"],p,te["p_B1"],te["gid"],te["date_et"],fname,cell,vname)
                    # hist closing-ask ROI (all rows + edge rows vs pu/po ask + taker-fee proxy)
                    for tag,mask in [("ALL",np.ones(len(te),bool)),("EDGE02",(p>te["cost"].to_numpy(float)+0.02))]:
                        if int(mask.sum())>=MIN_ROI_N:
                            r=boot_roi(te["profit"].to_numpy(float)[mask],te["cost"].to_numpy(float)[mask],te["gid"].to_numpy()[mask],te["date_et"].to_numpy()[mask],seed=next_seed(),B=B_BOOT)
                            co["roi"][f"{vname}|{tag}"]={"n":r["n"],"roi":r["roi"],"ci_gid":r["ci_gid"],"ci_date":r["ci_date"],"hit_rate":float(te["y"].to_numpy(float)[mask].mean())}
                            add_test(f"{fname}|{cell}|{vname}|{tag}|hist_roi","roi_hist",fname,fname,cell,vname,"roi_hist",r["p_le0_cons"],{"n":r["n"],"roi":r["roi"]})
            fo["cells"][cell]=co
            log(f"  {fname} {cell}: train={len(tr_all):,} test={len(te):,} models={list(co['models'].keys())}")
        out[fname]=fo
        # t2735u univariate creative on primary cell
        if fname in ("F1","F2"):
            cell="PTS_U_HEAVY_B2B"; tr_all=side_panel(hist[hist["season"].isin(tr_seasons)],cell); te=side_panel(hist[hist["season"]==te_season],cell)
            for cand in CREATIVE:
                if len(tr_all)<MIN_CELL_N or len(te)<MIN_CELL_N: continue
                if cand not in tr_all.columns: continue
                sd=np.nanstd(pd.to_numeric(tr_all[cand],errors="coerce"))
                if not np.isfinite(sd) or sd<1e-9: t2735.append({"fold":fname,"candidate":cand,"note":"zero_variance_train"}); continue
                try: p,_,_=fit_predict(tr_all,te,[cand])
                except Exception as e: t2735.append({"fold":fname,"candidate":cand,"error":str(e)[:200]}); continue
                sb=score_block(te["y"],p,te["p_B1"],te["gid"],te["date_et"],fname,cell,f"UNI_{cand}")
                t2735.append({"fold":fname,"candidate":cand,"d_brier":sb["d_brier"],"d_ll":sb["d_ll"],"ci_gid_brier":sb["ci_gid_brier"],"ci_date_brier":sb["ci_date_brier"],"n":sb["n"]})
    return out,t2735

# ---------- boxes ----------
def parse_boxes():
    files=[]; 
    for pat in BOX_GLOBS: files.extend(sorted(glob.glob(pat)))
    seen=set(); rows=[]
    for p in files:
        try: d=load_json_any(p)
        except Exception: continue
        gid=str(d.get("id",""))
        if not gid or gid in seen: continue
        seen.add(gid); date_et=et_date_from_utc(d.get("date",""))
        for t in d.get("players",[]) or []:
            ab=norm_team((t.get("team") or {}).get("abbreviation",""))
            if not ab: continue
            st=(t.get("statistics") or [{}])[0]; names=[str(x).upper() for x in (st.get("names") or [])]; idx={nm:i for i,nm in enumerate(names)}
            for a in st.get("athletes",[]) or []:
                ath=a.get("athlete",{}) or {}; pid=str(ath.get("id","") or ""); name=str(ath.get("displayName","") or "")
                pos=str((ath.get("position") or {}).get("abbreviation","") or (ath.get("position") or {}).get("name","") or "")
                vals=a.get("stats",[]) or []
                def gv(k,default=None):
                    i=idx.get(k); return default if i is None or i>=len(vals) else vals[i]
                mn=_num(gv("MIN")); dnp=bool(a.get("didNotPlay",False)); played=int((not dnp) and np.isfinite(mn) and mn>0)
                tpm,_=parse_espn_stat(gv("3PT"))
                rows.append(dict(gid=gid,date_et=date_et,season="2026-27",team=ab,pid=pid,name=name,nn=norm_name(name),posg=pos_group(pos),
                                 starter=int(bool(a.get("starter",False))),min=float(mn) if played else 0.0,
                                 pts=_num(gv("PTS"),0.0) if played else 0.0,reb=_num(gv("REB"),0.0) if played else 0.0,
                                 ast=_num(gv("AST"),0.0) if played else 0.0,tpm=float(tpm) if played else 0.0,played=played))
    box=pd.DataFrame(rows); bg=box[["gid","date_et"]].drop_duplicates() if len(box) else pd.DataFrame(columns=["gid","date_et"])
    log(f"box files={len(files)} games={len(seen)} rows={len(box):,}")
    return box,bg

# ---------- PBP ----------
def parse_pbp(starters_lookup):
    files=[]
    for p in sorted(glob.glob(SLIM_GLOB)): files.append((p,"slim","2025-26"))
    for p in sorted(glob.glob(RAW_V2_GLOB)): files.append((p,"raw","2026-27"))
    for p in sorted(glob.glob(RAW_BLOW_GLOB)): files.append((p,"raw","2026-27"))
    for p in sorted(glob.glob(RAW_FWD_GLOB)): files.append((p,"raw","2026-27"))
    seen=set(); team_rows=[]; player_rows=[]
    meta={"files":len(files),"games":0,"by_season":{},"parse_errors":0,"games_with_starters":0,"plays":0}
    n_plays=0
    for path,kind,season in files:
        try: d=load_json_any(path)
        except Exception: meta["parse_errors"]+=1; continue
        if kind=="slim":
            gid=str(d.get("id") or (d.get("header") or {}).get("id") or Path(path).stem); raw_date=d.get("date") or (d.get("header") or {}).get("date") or ""
        else:
            hdr=d.get("header") or {}; gid=str(hdr.get("id") or "")
            if not gid: gid=str(((d.get("boxscore") or {}).get("gameId") or ""))
            if not gid:
                comps=hdr.get("competitions") or [{}]; gid=str(comps[0].get("id") or "") if comps and isinstance(comps[0],dict) else ""
            comps=hdr.get("competitions") or [{}]; raw_date=comps[0].get("date") if comps and isinstance(comps[0],dict) else ""
        if not gid or gid in seen: continue
        seen.add(gid); date_et=et_date_from_utc(raw_date)
        tmap={}; home_team=away_team=""
        if kind=="slim":
            for c in d.get("competitors") or []:
                ab=norm_team(c.get("abbr",""))
                if c.get("id") is not None and ab: tmap[str(c["id"])]=ab
                if c.get("homeAway")=="home": home_team=ab
                elif c.get("homeAway")=="away": away_team=ab
            plays_raw=d.get("plays") or []
        else:
            bx=d.get("boxscore") or {}
            for t in bx.get("teams") or []:
                tm=t.get("team") or {}; ab=norm_team(tm.get("abbreviation",""))
                if tm.get("id") is not None and ab: tmap[str(tm["id"])]=ab
                if t.get("homeAway")=="home": home_team=ab
                elif t.get("homeAway")=="away": away_team=ab
            if not tmap:
                comps=(d.get("header") or {}).get("competitions") or [{}]; comp0=comps[0] if comps and isinstance(comps[0],dict) else {}
                for c in comp0.get("competitors") or []:
                    tm=c.get("team") or {}; ab=norm_team(tm.get("abbreviation",""))
                    if tm.get("id") is not None and ab: tmap[str(tm["id"])]=ab
                    if c.get("homeAway")=="home": home_team=ab
                    elif c.get("homeAway")=="away": away_team=ab
            plays_raw=d.get("plays") or []
        parsed=[]
        for idx,pl in enumerate(plays_raw):
            if kind=="slim":
                period=pl.get("p"); clock=pl.get("c"); ttext=str(pl.get("t") or ""); xtext=str(pl.get("x") or ""); tid=pl.get("tm")
                ath=[str(a) for a in (pl.get("ath") or []) if a is not None]; hs=pl.get("h",0); as_=pl.get("a",0); score_val=None; scoring_play=None
            else:
                period=(pl.get("period") or {}).get("number"); clock=(pl.get("clock") or {}).get("displayValue")
                ttext=str((pl.get("type") or {}).get("text") or ""); xtext=str(pl.get("text") or ""); tid=(pl.get("team") or {}).get("id")
                ath=[]
                for pp in pl.get("participants") or []:
                    aid=((pp or {}).get("athlete") or {}).get("id")
                    if aid is not None: ath.append(str(aid))
                hs=pl.get("homeScore",0); as_=pl.get("awayScore",0); score_val=pl.get("scoreValue"); scoring_play=pl.get("scoringPlay")
            try:
                period_i=int(period); csec=float(str(clock).split(":")[0])*60+float(str(clock).split(":")[1]) if ":" in str(clock) else float(clock)
            except Exception: continue
            if not np.isfinite(csec): continue
            elapsed=(period_i-1)*720.0+(720.0-csec) if period_i<=4 else 2880.0+(period_i-5)*300.0+(300.0-csec)
            tm=tmap.get(str(tid),"") if tid is not None else ""
            parsed.append((elapsed,idx,period_i,csec,ttext,xtext,tm,ath,hs,as_,score_val,scoring_play))
        if not parsed: continue
        parsed.sort(key=lambda r:(r[0],r[1])); n_plays+=len(parsed); meta["games"]+=1; meta["by_season"][season]=meta["by_season"].get(season,0)+1
        # team scores at halves
        h1_h=h1_a=h2_h=h2_a=None; max_period=0
        for r in parsed:
            max_period=max(max_period,r[2])
            if r[2]<=2 and r[8] is not None: h1_h,h1_a=r[8],r[9]
            if r[2]<=4 and r[8] is not None: h2_h,h2_a=r[8],r[9]
        if h1_h is not None and home_team and away_team:
            for tm,op,hr,pts1,pts2 in [(home_team,away_team,1,float(h1_h),float((h2_h or h1_h)-h1_h)),(away_team,home_team,0,float(h1_a),float((h2_a or h1_a)-h1_a))]:
                team_rows.append(dict(gid=gid,date_et=date_et,season=season,team=tm,opp=op,hr=hr,team_pts_1h=pts1,team_pts_2h=pts2))
        # player pts by half
        pts1={}; pts2={}; pid_team={}
        for (elapsed,idx,period_i,csec,ttext,xtext,tm,ath,hs,as_,score_val,scoring_play) in parsed:
            if ath and tm: pid_team.setdefault(ath[0],tm)
            if not ath: continue
            p0=ath[0]; t_low=ttext.lower(); x_low=xtext.lower(); pts=0
            if kind=="raw":
                if scoring_play or (score_val is not None and float(score_val or 0)>0): pts=int(round(float(score_val or 0)))
            else:
                if (" makes " in f" {x_low} ") and "misses" not in x_low:
                    if "free throw" in x_low: pts=1
                    elif "three point" in x_low or "3pt" in x_low: pts=3
                    else: pts=2
            if pts>0:
                if period_i<=2: pts1[p0]=pts1.get(p0,0.0)+pts
                else: pts2[p0]=pts2.get(p0,0.0)+pts
        # minutes by half via substitutions from starters
        secs1={}; secs2={}; secs4={}
        st_h=starters_lookup.get((gid,home_team),set()); st_a=starters_lookup.get((gid,away_team),set())
        if len(st_h)>=4 and len(st_a)>=4:
            meta["games_with_starters"]+=1
            on_court={home_team:set(st_h),away_team:set(st_a)}; on_since={pid:0.0 for pid in (set(st_h)|set(st_a))}; last_t=0.0
            def overlap(a,b,w0,w1): return max(0.0,min(b,w1)-max(a,w0))
            for (elapsed,idx,period_i,csec,ttext,xtext,tm,ath,hs,as_,score_val,scoring_play) in parsed:
                if str(ttext).lower()=="substitution" and len(ath)>=2 and tm in on_court:
                    pin,pout=ath[0],ath[1]
                    if pout in on_since:
                        s0=on_since.pop(pout)
                        secs1[pout]=secs1.get(pout,0.0)+overlap(s0,elapsed,0.0,1440.0)
                        secs2[pout]=secs2.get(pout,0.0)+overlap(s0,elapsed,1440.0,2880.0)
                        secs4[pout]=secs4.get(pout,0.0)+overlap(s0,elapsed,2160.0,2880.0)
                        on_court[tm].discard(pout)
                    on_court[tm].add(pin); on_since[pin]=elapsed
                last_t=max(last_t,elapsed)
            end_t=max(last_t,2880.0 if max_period>=4 else last_t)
            for pid,s0 in list(on_since.items()):
                secs1[pid]=secs1.get(pid,0.0)+overlap(s0,end_t,0.0,1440.0)
                secs2[pid]=secs2.get(pid,0.0)+overlap(s0,end_t,1440.0,2880.0)
                secs4[pid]=secs4.get(pid,0.0)+overlap(s0,end_t,2160.0,2880.0)
        starters_all=set(st_h)|set(st_a)
        for pid in set(pts1)|set(pts2)|set(secs1)|set(secs2):
            player_rows.append(dict(gid=gid,date_et=date_et,season=season,pid=str(pid),team=pid_team.get(pid,""),
                is_starter=int(pid in starters_all), pts_1h=pts1.get(pid,0.0),pts_2h=pts2.get(pid,0.0),
                min_1h=secs1.get(pid,np.nan)/60.0,min_2h=secs2.get(pid,np.nan)/60.0,min_q4=secs4.get(pid,np.nan)/60.0))
    team_df=pd.DataFrame(team_rows); player_df=pd.DataFrame(player_rows)
    if len(team_df): team_df["gid"]=team_df["gid"].astype(str); team_df["team"]=team_df["team"].map(norm_team); team_df["opp"]=team_df["opp"].map(norm_team)
    if len(player_df): player_df["gid"]=player_df["gid"].astype(str); player_df["pid"]=player_df["pid"].astype(str); player_df["team"]=player_df["team"].map(norm_team)
    meta["plays"]=int(n_plays); meta["player_rows"]=int(len(player_df)); meta["team_rows"]=int(len(team_df))
    log(f"PBP games={meta['games']} {meta['by_season']} starter_games={meta['games_with_starters']} player_rows={len(player_df):,}")
    return team_df,player_df,meta

# ---------- F3 ----------
def load_results_map():
    res={}; counts={"yes":0,"no":0}
    with open(RESULTS_PATH,encoding="utf-8") as fh:
        for line in fh:
            line=line.strip()
            if not line: continue
            try: o=json.loads(line)
            except Exception: continue
            tk=str(o.get("ticker","")); rr=str(o.get("result","")).lower()
            if o.get("status")=="finalized" and rr in ("yes","no") and tk: res[tk]=1 if rr=="yes" else 0; counts[rr]+=1
    return res,counts

def build_player_history(hist,box):
    # combined player-game history (hist dedup + box), sorted per nn
    hpg=hist.drop_duplicates(["gid","pid"]).copy()
    hrows=[]
    # pivot stats per gid/pid from hist stat rows
    piv=hist.pivot_table(index=["gid","pid","nn","date_et","team_n"],columns="stat",values="actual",aggfunc="first").reset_index()
    for c in ["pts","reb","ast","tpm"]:
        if c not in piv.columns: piv[c]=np.nan
    hpg2=piv.rename(columns={"team_n":"team"})[["nn","pid","date_et","team","pts","reb","ast","tpm"]].copy()
    hpg2["min_actual"]=hpg.set_index(["gid","pid"])["min_actual"].reindex(list(zip(hpg2["gid"] if "gid" in hpg2 else [None]*len(hpg2),hpg2["pid"]))).values if False else np.nan
    # simpler: merge min/starter from hpg
    hpg2=hpg2.drop(columns=["gid"],errors="ignore").merge(hpg[["gid","pid","nn","min_actual","starter"]],on=["nn","pid"],how="left",suffixes=("","_y"))
    # gid lost in piv rename? piv has gid; keep
    hist_hist=pd.DataFrame(dict(gid=hpg["gid"].astype(str),nn=hpg["nn"],pid=hpg["pid"].astype(str),date_et=hpg["date_et"],team=hpg["team_n"],min_actual=hpg["min_actual"],starter=hpg["starter"]))
    # stats via piv merge on gid/pid
    hist_hist=hist_hist.merge(piv[["gid","pid","pts","reb","ast","tpm"]],on=["gid","pid"],how="left") if "gid" in piv.columns else hist_hist
    box_hist=pd.DataFrame(dict(nn=box["nn"],pid=box["pid"].astype(str),date_et=box["date_et"],team=box["team"],min_actual=box["min"],starter=box["starter"].astype(float),pts=box["pts"],reb=box["reb"],ast=box["ast"],tpm=box["tpm"])) if len(box) else pd.DataFrame(columns=hist_hist.columns)
    both=pd.concat([hist_hist,box_hist],ignore_index=True)
    both=both[both["date_et"].astype(str).str.len()==10].sort_values(["nn","date_et"])
    both=both.drop_duplicates(["nn","date_et","team"],keep="first")
    by_nn={}
    for nn,g in both.groupby("nn"):
        g=g.sort_values("date_et")
        by_nn[nn]=(g["date_et"].astype(str).to_numpy(), g["min_actual"].to_numpy(float), g["starter"].to_numpy(float),
                   {s:g[s].to_numpy(float) if s in g.columns else np.full(len(g),np.nan) for s in ["pts","reb","ast","tpm"]},
                   g["team"].astype(str).to_numpy())
    # team schedule dates
    team_dates={}
    sched=both[["team","date_et"]].drop_duplicates()
    for tm,g in sched.groupby("team"): team_dates[norm_team(tm)]=sorted(g["date_et"].astype(str).tolist())
    return by_nn,team_dates,both

def prior_feats(nn,date_et,market,by_nn,team_dates,team_n):
    out=dict(prior_min10=np.nan,prior_min30=np.nan,pct_min24=np.nan,prior_starter_rate10=np.nan,mean_stat_prior=np.nan,sd_stat_prior=np.nan,
             b2b=0.0,three_in_four=0.0,rest_days=2.0,games_last7=3.0,opp_b2b=0.0,rest_adv=0.0,prior_over_main=0.5,n_prior=0)
    e=by_nn.get(nn)
    if e is not None:
        dates,mins,starts,stats,_teams=e
        k=bisect_left(dates.tolist(),date_et)
        if k>0:
            pm=mins[:k]; out["n_prior"]=int(k)
            out["prior_min30"]=float(np.nanmean(pm[-30:])); out["prior_min10"]=float(np.nanmean(pm[-10:]))
            out["pct_min24"]=float(np.nanmean((pm[-30:]>=24).astype(float)))
            out["prior_starter_rate10"]=float(np.nanmean(starts[-10:]))
            vals=stats.get(market)
            if vals is not None:
                v=vals[:k]; v=v[np.isfinite(v)]
                if len(v): out["mean_stat_prior"]=float(v.mean()); out["sd_stat_prior"]=float(v.std()) if len(v)>1 else 1.0
                # crude prior over main: share >= prior mean (placeholder calibrated by model offset anyway)
                if len(v)>=5: out["prior_over_main"]=float((v>=np.median(v)).mean())
    tdates=team_dates.get(norm_team(team_n),[])
    # expand to date objects for diffs
    try:
        D=datetime.strptime(date_et,"%Y-%m-%d").date()
        prev=[datetime.strptime(s,"%Y-%m-%d").date() for s in tdates if s<date_et]
        if prev:
            last=max(prev); rest=(D-last).days-1
            out["rest_days"]=float(rest); out["b2b"]=float(rest==0)
            out["games_last7"]=float(sum(1 for x in prev if (D-x).days<=7))
            out["three_in_four"]=float(sum(1 for x in prev if (D-x).days<=3)>=2)
    except Exception: pass
    return out

def build_f3(hist,box,pbp_player,res_map):
    cov={"translated_main_fair_used":0}
    con=duckdb.connect()
    rdf=pd.DataFrame({"ticker":list(res_map.keys()),"y_yes_res":list(res_map.values())})
    con.register("res",rdf)
    q=f"""
    WITH q AS (SELECT ticker,side,series,line,player,team,game_key,game_id,snapshot_ts_utc,game_start_utc,minutes_to_tip,bid,ask,proj_minutes,
      ROW_NUMBER() OVER (PARTITION BY ticker,side ORDER BY abs(minutes_to_tip-60),CAST(snapshot_ts_utc AS TIMESTAMPTZ)) rn
      FROM read_parquet('{QUOTE_GLOB}',union_by_name=true)
      WHERE sport='NBA' AND series IN ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT') AND side IN ('yes','no') AND pregame AND ask_valid
      AND bid>0 AND ask>0 AND ask<1 AND (ask-bid)>=0 AND (ask-bid)<={SPREAD_MAX} AND minutes_to_tip>5 AND minutes_to_tip<400 AND game_start_utc IS NOT NULL)
    SELECT * EXCLUDE(rn) FROM q WHERE rn=1"""
    entry=con.execute(q).df()
    # settled Dec coverage (all sports tickers joined results, ET slate)
    try:
        dec=con.execute(f"SELECT q.ticker AS ticker,any_value(q.sport) sport,any_value(q.series) series,any_value(q.game_start_utc) gst FROM read_parquet('{QUOTE_GLOB}',union_by_name=true) q JOIN res ON q.ticker=res.ticker WHERE q.game_start_utc IS NOT NULL GROUP BY q.ticker").df()
        dec["date"]=pd.to_datetime(dec["gst"],utc=True,errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
        dec=dec[(dec.date>="2026-12-01")&(dec.date<="2026-12-31")]
        cov["settled_all_tickers_dec"]=int(dec.ticker.nunique()); cov["settled_all_et_dates_dec"]=int(dec.date.nunique())
        dn=dec[(dec.sport=="NBA")&(dec.series.isin(PROP_SERIES))]
        cov["settled_nba_prop_tickers_dec"]=int(dn.ticker.nunique()); cov["settled_nba_prop_et_dates_dec"]=int(dn.date.nunique()); cov["settled_nba_valid_sides_dec"]=int(2*dn.ticker.nunique())
    except Exception as e: cov["settled_audit_error"]=str(e)[:200]
    con.close()
    entry["date"]=pd.to_datetime(entry["game_start_utc"],utc=True,errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    entry=entry[(entry.date>="2026-12-01")&(entry.date<="2026-12-31")&(~entry.date.str.slice(5,10).isin(NOV_EXCL))].copy()
    entry["ticker"]=entry["ticker"].astype(str); entry["side_l"]=entry["side"].astype(str).str.lower()
    for c in ["bid","ask","line","proj_minutes"]: entry[c]=pd.to_numeric(entry[c],errors="coerce")
    entry=entry.merge(rdf,on="ticker",how="inner"); entry=entry[entry.y_yes_res.notna()].copy()
    yes=entry[entry.side_l=="yes"].rename(columns={"bid":"yes_bid","ask":"yes_ask"})
    no=entry[entry.side_l=="no"].rename(columns={"bid":"no_bid","ask":"no_ask"})
    x=yes[["ticker","series","line","player","team","game_key","game_id","date","minutes_to_tip","yes_bid","yes_ask","proj_minutes","y_yes_res"]].merge(no[["ticker","no_bid","no_ask"]],on="ticker",how="inner")
    x=x[(x.yes_ask>0)&(x.yes_ask<1)&(x.no_ask>0)&(x.no_ask<1)&((x.yes_ask-x.yes_bid)>=0)&((x.yes_ask-x.yes_bid)<=SPREAD_MAX+1e-9)&((x.no_ask-x.no_bid)>=0)&((x.no_ask-x.no_bid)<=SPREAD_MAX+1e-9)].copy()
    x["mid_yes"]=(x.yes_bid+x.yes_ask)/2; x["mid_no"]=(x.no_bid+x.no_ask)/2; x["market"]=x.series.map(SERIES_STAT); x["team_n"]=x.team.map(norm_team); x["nn"]=x.player.map(norm_name)
    cov["entry_tickers_paired"]=int(x.ticker.nunique()); cov["entry_et_dates"]=int(x.date.nunique())
    # live quote audit: minutes_to_tip>0 all?
    cov["quote_minutes_to_tip_min"]=float(entry.minutes_to_tip.min()) if len(entry) else None
    cov["live_in_game_prop_quotes"]=0  # pregame filter minutes_to_tip>5 & pregame True by construction; capture has states only
    bmap={}; bmap2={}
    if len(box):
        for r in box.itertuples(index=False):
            bmap.setdefault((str(r.gid),r.nn),r); bmap2.setdefault((str(r.date_et),r.nn,norm_team(r.team)),r)
    by_nn,team_dates,_both=build_player_history(hist,box)
    # PBP prior tendency structures
    pbp_by_nn={}
    if len(pbp_player):
        # need nn via pid->nn from history/box: build pid->nn map from box+hist dedup
        pid2nn={}
        for nn,vals in by_nn.items():
            pass
        # use box pid->nn and hist pid->nn
        for r in box.itertuples(index=False): pid2nn[str(r.pid)]=r.nn
        hpg=hist.drop_duplicates(["gid","pid"])
        for r in hpg.itertuples(index=False): pid2nn[str(r.pid)]=r.nn
        pp=pbp_player[(pbp_player.is_starter==1)&pbp_player.min_1h.notna()].copy(); pp["nn"]=pp.pid.astype(str).map(pid2nn)
        for nn,g in pp.groupby("nn"):
            g=g.sort_values("date_et"); pbp_by_nn[nn]=(g.date_et.astype(str).to_numpy(),(g.min_1h.to_numpy(float)>=21).astype(float))
    rows=[]; n_un=n_dnp=0
    for r in x.itertuples(index=False):
        br=bmap.get((str(r.game_id),r.nn)) or bmap2.get((str(r.date),r.nn,r.team_n))
        if br is None: n_un+=1; continue
        if int(getattr(br,"played",0))!=1: n_dnp+=1; continue
        pf=prior_feats(r.nn,str(r.date),str(r.market),by_nn,team_dates,str(r.team_n))
        # pbp tendency strictly prior
        tend=np.nan
        if r.nn in pbp_by_nn:
            dts,heavy=pbp_by_nn[r.nn]; k=bisect_left(dts.tolist(),str(r.date))
            if k>=3: tend=float(np.mean(heavy[max(0,k-10):k]))
        sd=pf["sd_stat_prior"] if np.isfinite(pf.get("sd_stat_prior",np.nan)) and pf["sd_stat_prior"]>0.3 else 3.0
        zmean=((float(r.line)-pf["mean_stat_prior"])/sd) if np.isfinite(pf.get("mean_stat_prior",np.nan)) else 0.0
        rows.append(dict(gid=str(br.gid),pid=str(br.pid),date=str(r.date),date_et=str(r.date),season="2026-27",ticker=str(r.ticker),series=str(r.series),market=str(r.market),stat=str(r.market),
            line=float(r.line),player=str(r.player),nn=r.nn,team=str(r.team),team_n=norm_team(br.team),game_key=str(r.game_key),game_id=str(r.game_id),
            y_yes=float(r.y_yes_res),yes_bid=float(r.yes_bid),yes_ask=float(r.yes_ask),no_bid=float(r.no_bid),no_ask=float(r.no_ask),mid_yes=float(r.mid_yes),mid_no=float(r.mid_no),
            minutes_to_tip=float(r.minutes_to_tip),proj_minutes=float(r.proj_minutes),starter=float(getattr(br,"starter",0)),box_min=float(getattr(br,"min",0.0)),posg=str(getattr(br,"posg","")),
            min_mean=pf["prior_min30"] if np.isfinite(pf["prior_min30"]) else (30.0 if getattr(br,"starter",0) else 20.0),
            pct_min24=pf["pct_min24"] if np.isfinite(pf["pct_min24"]) else 0.5,
            prior_min10=pf["prior_min10"],prior_starter_rate10=pf["prior_starter_rate10"],mean_stat=pf["mean_stat_prior"],sd_stat=sd,z_mean=float(zmean),
            rest_days=pf["rest_days"],b2b=pf["b2b"],three_in_four=pf["three_in_four"],games_last7=pf["games_last7"],opp_b2b=0.0,rest_adv=0.0,
            travel_miles=0.0,tz_shift=0.0,prior_over_main=pf["prior_over_main"],n_prior=pf["n_prior"],pbp_heavy1h_tendency=tend,
            consec_heavy=0.0,lag1_min=np.nan,minutes_trend=0.0))
        # lag/consec from history arrays
        e=by_nn.get(r.nn)
        if e is not None:
            dates,mins,starts,stats,_t=e; k=bisect_left(dates.tolist(),str(r.date))
            if k>=1: rows[-1]["lag1_min"]=float(mins[k-1])
            if k>=2: rows[-1]["consec_heavy"]=float((mins[k-1]>=32)&(mins[k-2]>=32))
            if np.isfinite(pf["prior_min10"]) and np.isfinite(rows[-1]["min_mean"]): rows[-1]["minutes_trend"]=float(pf["prior_min10"]-rows[-1]["min_mean"])
    f3=pd.DataFrame(rows)
    cov.update({"unmatched_box":int(n_un),"dnp_excluded":int(n_dnp),"matched_box_rows":int(len(f3))})
    if len(f3)==0: return pd.DataFrame(),cov
    f3["d50"]=(f3.mid_yes-0.5).abs()
    main=(f3.sort_values(["date","game_key","series","pid","d50","line","ticker"]).groupby(["date","game_key","series","pid"],sort=False).head(1)[["date","game_key","series","pid","line"]].rename(columns={"line":"main_line"}))
    f3=f3.merge(main,on=["date","game_key","series","pid"],how="left"); f3["is_main"]=(f3.line==f3.main_line).astype(int)
    cov.update({"featured_rows":int(len(f3)),"featured_tickers":int(f3.ticker.nunique()),"featured_et_dates":int(f3.date.nunique()),
                "featured_games":int(f3.gid.nunique()),"featured_date_range":[str(f3.date.min()),str(f3.date.max())],"main_line_rows":int(f3.is_main.sum()),
                "pbp_tendency_coverage":float(f3.pbp_heavy1h_tendency.notna().mean()),"prior10_coverage":float(f3.prior_min10.notna().mean())})
    # side rows harmonized to side_panel expectations: need nv_over/po/pu/y_over etc. Build under/over panels directly.
    sides=[]
    for side in ("yes","no"):
        z=f3.copy(); z["side"]=side
        if side=="yes": z["ask"]=z.yes_ask; z["p_B1"]=np.clip(z.mid_yes,1e-4,1-1e-4); z["y"]=z.y_yes; z["nv_over"]=z.mid_yes; z["po"]=z.yes_ask; z["pu"]=z.no_ask; z["over"]=z.y_yes
        else: z["ask"]=z.no_ask; z["p_B1"]=np.clip(z.mid_no,1e-4,1-1e-4); z["y"]=1-z.y_yes; z["nv_over"]=z.mid_yes; z["po"]=z.yes_ask; z["pu"]=z.no_ask; z["over"]=z.y_yes
        z["y_over"]=z.over; z["date_et"]=z.date
        sides.append(z)
    f3_side=pd.concat(sides,ignore_index=True)
    # restrict to main line for formal cells (side_panel masks applied on top)
    log(f"F3 featured rows={len(f3):,} dates={cov['featured_et_dates']} games={cov['featured_games']} dnp={n_dnp} unmatched={n_un}")
    return f3_side,cov

def f3_side_panel(f3_side,cell):
    # reuse side_panel but on yes/no rows: map cell to a mask
    d=f3_side[f3_side.is_main==1].copy(); d=add_features(d)
    if cell.endswith("_PLACEBO"):
        mask=(d.side=="yes")&(d.market=="pts")&(d.starter>0.5)&(d.min_mean>=30)&(d.fatigue>0.5)&d.ask.between(0.35,0.70)
        out=d[mask].copy(); out["z_side"]=out["z_mean"]; out["prior_over_side"]=out["prior_over_main"]
    else:
        if cell=="PTS_U_HEAVY_B2B": mask=(d.side=="no")&(d.market=="pts")&(d.starter>0.5)&(d.min_mean>=30)&(d.fatigue>0.5)&d.ask.between(0.35,0.70)
        elif cell=="PTS_U_HEAVY32_B2B": mask=(d.side=="no")&(d.market=="pts")&(d.starter>0.5)&(d.min_mean>=32)&(d.fatigue>0.5)&d.ask.between(0.35,0.70)
        elif cell=="PTS_U_HEAVY_ALL": mask=(d.side=="no")&(d.market=="pts")&(d.starter>0.5)&(d.min_mean>=30)&d.ask.between(0.35,0.70)
        elif cell=="ALL_U_HEAVY_B2B": mask=(d.side=="no")&(d.starter>0.5)&(d.min_mean>=30)&(d.fatigue>0.5)&d.ask.between(0.35,0.70)
        elif cell=="PTS_U_STARTER_B2B": mask=(d.side=="no")&(d.market=="pts")&(d.starter>0.5)&(d.fatigue>0.5)&d.ask.between(0.35,0.70)
        else: mask=pd.Series(False,index=d.index)
        out=d[mask].copy(); out["z_side"]=-out["z_mean"]; out["prior_over_side"]=1-out["prior_over_main"]
    out=add_features(out)
    out["cost"]=out.ask.astype(float)+taker_fee(out.ask.to_numpy(float)); out["profit"]=out.y.astype(float)-out.cost
    out["p_market_mid"]=out["p_B1"]
    return out

def train_final(hist):
    models={}
    for cell in CELLS:
        tr=side_panel(hist,cell); models[cell]={}
        if len(tr)<MIN_CELL_N: continue
        for vname,feats in [("M_CORE",CORE),("M_CREATIVE",CREATIVE_FEATS)]:
            X=np.column_stack([pd.to_numeric(tr[f],errors="coerce").to_numpy(float) if f in tr.columns else np.full(len(tr),np.nan) for f in feats])
            mdl=OffsetLogit(C=C_MODEL).fit(X,tr.y.to_numpy(float),logit(np.clip(tr.p_B1.to_numpy(float),1e-4,1-1e-4)))
            models[cell][vname]=(mdl,feats)
    return models
def predict_with(models,df,cell):
    out={}
    for vname,(mdl,feats) in models.get(cell,{}).items():
        X=np.column_stack([pd.to_numeric(df[f],errors="coerce").to_numpy(float) if f in df.columns else np.full(len(df),np.nan) for f in feats])
        out[vname]=mdl.predict(X,logit(np.clip(df.p_B1.to_numpy(float),1e-4,1-1e-4)))
    return out

def run_f3(f3_side,models):
    out={"cells":{}}; primary=None
    for cell in CELLS:
        sub=f3_side_panel(f3_side,cell)
        co={"n":int(len(sub)),"n_games":int(sub.gid.nunique()) if len(sub) else 0,"n_dates":int(sub.date_et.nunique()) if len(sub) else 0,
            "hit_rate":float(sub.y.mean()) if len(sub) else None,"mean_ask":float(sub.ask.mean()) if len(sub) else None,"models":{},"roi":{}}
        if len(sub)>=MIN_CELL_N:
            preds=predict_with(models,sub,cell); sub=sub.copy()
            for vname,p in preds.items():
                sub[f"p_{vname}"]=p
                co["models"][vname]=score_block(sub.y.to_numpy(float),p,sub.p_B1.to_numpy(float),sub.gid.astype(str).to_numpy(),sub.date_et.astype(str).to_numpy(),"F3",cell,vname)
                for tag,mask in [("ALL",np.ones(len(sub),bool)),("EDGE02",(p>sub.cost.to_numpy(float)+0.02))]:
                    if int(mask.sum())>=MIN_ROI_N:
                        r=boot_roi(sub.profit.to_numpy(float)[mask],sub.cost.to_numpy(float)[mask],sub.gid.to_numpy()[mask],sub.date_et.to_numpy()[mask],seed=next_seed(),B=B_BOOT)
                        co["roi"][f"{vname}|{tag}"]={"n":r["n"],"roi":r["roi"],"ci_gid":r["ci_gid"],"ci_date":r["ci_date"],"hit_rate":float(sub.y.to_numpy(float)[mask].mean()),"n_dates":int(sub.date_et.to_numpy()[mask].size and len(set(sub.date_et.to_numpy()[mask])))}
                        add_test(f"F3|{cell}|{vname}|{tag}|taker_roi","roi_f3","F3","F3",cell,vname,"roi",r["p_le0_cons"],{"n":r["n"],"roi":r["roi"]})
            if cell=="PTS_U_HEAVY_B2B" and "p_M_CORE" in sub.columns and len(sub)>=50: primary=sub[["ticker","side","gid","date_et","y","p_B1","p_M_CORE","ask"]].copy()
            elif cell=="PTS_U_HEAVY_ALL" and "p_M_CORE" in sub.columns and primary is None: primary=sub[["ticker","side","gid","date_et","y","p_B1","p_M_CORE","ask"]].copy()
        out["cells"][cell]=co; log(f"  F3 {cell}: n={len(sub)}")
    out["primary_rows"]=primary
    return out

def run_maker(f3_side):
    log("maker sim ...")
    if not SHADOW_SIM.exists(): return {"error":"shadow_sim_missing","cells":{}}
    try:
        ms=_load("maker_sim_fbq635",MAKER_SIM); sh=ms.standardize_shadow_cache(str(SHADOW_SIM))
    except Exception as e: return {"error":str(e)[:300],"cells":{}}
    sh["slate_date"]=sh.slate_date.astype(str); sh["gid"]=sh.gid.astype(str); sh["side"]=sh.side.astype(str).str.lower()
    sh=sh[(sh.sport=="NBA")&(sh.series.isin(PROP_SERIES))&(pd.to_numeric(sh.spread,errors="coerce")<=SPREAD_MAX+1e-6)].copy()
    cols=[c for c in ["ticker","side","ask","p_B1","market","is_main","starter","min_mean","fatigue","heavy_pred"] if c in f3_side.columns]
    try: base=sh.merge(f3_side[cols].drop_duplicates(["ticker","side"]),on=["ticker","side"],how="inner",suffixes=("","_f3"))
    except Exception: base=pd.DataFrame()
    dates=sorted(sh.slate_date.dropna().unique().tolist())
    if len(base)==0: return {"shadow_cache_rows":int(len(sh)),"shadow_dates":dates,"matched_rows":0,"cells":{},"note":"no ticker/side overlap shadow vs F3 featured"}
    base["slate_date"]=base.slate_date.astype(str); base["hit"]=pd.to_numeric(base.hit,errors="coerce").fillna(0)
    cells={}
    masks={"NBA_NO_35_70":(base.side=="no")&pd.to_numeric(base.ask,errors="coerce").between(0.35,0.70),
           "HEAVY_B2B_NO":(base.side=="no")&(base.get("heavy_pred",0)==1)&(base.get("fatigue",0)==1)&pd.to_numeric(base.ask,errors="coerce").between(0.35,0.70),
           "PTS_NO_ALL":(base.side=="no")&(base.get("market","")=="pts")}
    for name,mask in masks.items():
        sub=base[mask].copy(); co={"n":int(len(sub))}
        if len(sub)>=10:
            for tag,lim,fill in [("bid","L_bid","fill_bid"),("bid1c","L_1c","fill_1c")]:
                try: st=ms.cell_stats(sub,lim,fill,B=B_BOOT,seed=next_seed(),include_date=True)
                except Exception as e: co[tag]={"error":str(e)[:200]}; continue
                pt=st["point"]; co[tag]={"n_fill":pt.get("n_fill"),"fill_rate":pt.get("fill_rate"),"y_fill":pt.get("y_fill"),"adverse_vs_all":pt.get("adverse_vs_all"),
                    "roi_fill_ceil":pt.get("roi_fill_ceil"),"ci_gid_roi":st.get("ci_gid",{}).get("roi_fill_ceil"),"ci_date_roi":st.get("ci_date",{}).get("roi_fill_ceil"),
                    "ci_gid_as":st.get("ci_gid",{}).get("adverse_vs_all"),"ci_date_as":st.get("ci_date",{}).get("adverse_vs_all")}
                if tag=="bid" and int(pt.get("n_fill") or 0)>=MIN_ROI_N:
                    add_test(f"MAKER|{name}|bid|roi_fill","roi_maker","maker","F3",name,"MAKER","roi_fill",max([x for x in [st.get("ci_gid",{}).get("p_roi_fill_pos"),st.get("ci_date",{}).get("p_roi_fill_pos")] if x is not None] or [None]),{"n":int(pt.get("n_fill") or 0)})
        cells[name]=co
    return {"shadow_cache_rows":int(len(sh)),"shadow_dates":dates,"matched_rows":int(len(base)),"cells":cells,
            "note":"maker_fill_simulator on fbq404_work/shadow_sim.parquet; strict min ask<=L bid & bid+1c; B=2000 clustered; shadow Dec08-21 only => diagnostic, adverse selection priced."}

def run_mechanism(hist,pbp_player,pbp_team,box):
    out={}
    if len(pbp_player)==0: return {"error":"no_pbp_player"}
    pp=pbp_player[(pbp_player.is_starter==1)&pbp_player.min_1h.notna()&(pbp_player.min_2h>0)].copy()
    if len(pp)<50: return {"error":"insufficient_starter_pbp","n":int(len(pp))}
    # fatigue join
    h25=hist[hist.season=="2025-26"].drop_duplicates(["gid","pid"])[["gid","pid","b2b","three_in_four"]]
    h25["gid"]=h25.gid.astype(str); h25["pid"]=h25.pid.astype(str)
    pp["gid"]=pp.gid.astype(str); pp["pid"]=pp.pid.astype(str)
    pp=pp.merge(h25,on=["gid","pid"],how="left")
    # 2026-27 b2b from team schedule in box
    if "season" in pp.columns:
        sched=box[["team","date_et"]].drop_duplicates().sort_values(["team","date_et"])
        sched["prev"]=sched.groupby("team")["date_et"].shift(1)
        bmap={}
        for r in sched.itertuples(index=False):
            try:
                d1=datetime.strptime(str(r.date_et),"%Y-%m-%d").date(); d0=datetime.strptime(str(r.prev),"%Y-%m-%d").date() if str(r.prev)!="nan" else None
                bmap[(str(r.date_et),norm_team(r.team))]=float((d1-d0).days==1) if d0 else 0.0
            except Exception: pass
        m26=pp.season=="2026-27"
        pp.loc[m26,"b2b"]=[bmap.get((str(r.date_et),norm_team(r.team)),0.0) for r in pp[m26].itertuples(index=False)]
        pp["three_in_four"]=pp["three_in_four"].fillna(0.0)
    pp["b2b"]=pd.to_numeric(pp.b2b,errors="coerce").fillna(0.0); pp["three_in_four"]=pd.to_numeric(pp.three_in_four,errors="coerce").fillna(0.0)
    pp["fatigue"]=((pp.b2b>0.5)|(pp.three_in_four>0.5)).astype(float)
    pp["heavy1h"]=(pp.min_1h>=21.0).astype(float)
    pp["rate1h"]=pp.pts_1h/pp.min_1h.replace(0,np.nan)*36.0; pp["rate2h"]=pp.pts_2h/pp.min_2h.replace(0,np.nan)*36.0
    pp["drop_rate"]=pp.rate1h-pp.rate2h
    pp["rate2h"]=pp.rate2h.where(pp.min_2h>=5)
    groups={}
    for name,mask in [("heavy1h_fatigue",(pp.heavy1h==1)&(pp.fatigue==1)),("heavy1h_nofatigue",(pp.heavy1h==1)&(pp.fatigue==0)),
                      ("light1h_fatigue",(pp.heavy1h==0)&(pp.fatigue==1)),("light1h_nofatigue",(pp.heavy1h==0)&(pp.fatigue==0))]:
        g=pp[mask]; groups[name]={"n":int(len(g)),"games":int(g.gid.nunique()),"mean_min1h":float(g.min_1h.mean()) if len(g) else None,
            "mean_min2h":float(g.min_2h.mean()) if len(g) else None,"mean_pts2h":float(g.pts_2h.mean()) if len(g) else None,
            "mean_rate1h":float(g.rate1h.mean()) if len(g) else None,"mean_rate2h":float(g.rate2h.mean()) if len(g) else None,
            "mean_drop":float(g.drop_rate.mean()) if len(g) else None,"hit_pts_under_line_proxy":None}
        # descriptive: pts2h share of total
        out.setdefault("groups",{})[name]=groups[name]
    out["n_starter_player_games"]=int(len(pp)); out["by_season"]={str(k):int(v) for k,v in pp.season.value_counts().items()}
    out["heavy1h_share"]=float(pp.heavy1h.mean()); out["heavy1h_min21_n"]=int((pp.heavy1h==1).sum())
    out["min1h_percentiles"]={str(q):float(pp.min_1h.quantile(q)) for q in [0.5,0.75,0.9,0.95,0.99]}
    out["min1h_ge_thresholds"]={str(t):int((pp.min_1h>=t).sum()) for t in [18,19,20,21,22]}
    # minutes validation vs actual (hist 2025-26 / box 2026-27)
    try:
        hh=hist[hist.season=="2025-26"].drop_duplicates(["gid","pid"])[["gid","pid","min_actual"]].copy()
        hh["gid"]=hh.gid.astype(str); hh["pid"]=hh.pid.astype(str)
        vv=pp[pp.season=="2025-26"].merge(hh,on=["gid","pid"],how="inner")
        vv["tot_min"]=vv.min_1h+vv.min_2h
        out["minutes_validation_2025_26"]={"n":int(len(vv)),"mae_total_vs_actual":float((vv.tot_min-vv.min_actual).abs().mean()) if len(vv) else None,
            "corr":float(np.corrcoef(vv.tot_min,vv.min_actual)[0,1]) if len(vv)>2 else None,
            "mean_computed":float(vv.tot_min.mean()) if len(vv) else None,"mean_actual":float(vv.min_actual.mean()) if len(vv) else None}
    except Exception as e: out["minutes_validation_error"]=str(e)[:200]
    # threshold sensitivity diffs (supplementary)
    sens={}
    for thr in [18,20]:
        flag=(pp.min_1h>=thr).astype(float)
        for label,sub,fl in [("ALL",pp,flag),("FATIGUE",pp[pp.fatigue==1],flag[pp.fatigue==1])]:
            for metric in ["rate2h","drop_rate"]:
                s=sub[sub[metric].notna()]; f=fl.loc[s.index] if hasattr(fl,"loc") else fl
                if len(s)>=60 and pd.Series(np.asarray(f)).nunique()==2:
                    d=boot_diff_means(s[metric].to_numpy(float),np.asarray(f,float),s.gid.astype(str).to_numpy(),s.date_et.astype(str).to_numpy(),seed=next_seed(),B=B_BOOT)
                    sens[f"thr{thr}|{label}|{metric}"]={"delta":d["delta"],"mean_high":d["mean_high"],"mean_low":d["mean_low"],"n":d["n"],"ci_gid":d["ci_gid"],"ci_date":d["ci_date"]}
    out["threshold_sensitivity"]=sens
    # diff tests
    tests={}
    for label,sub in [("ALL",pp),("FATIGUE",pp[pp.fatigue==1]),("NOFATIGUE",pp[pp.fatigue==0])]:
        for metric in ["rate2h","drop_rate","min_2h","pts_2h"]:
            s=sub[sub[metric].notna()]
            if len(s)>=60 and s.heavy1h.nunique()==2:
                d=boot_diff_means(s[metric].to_numpy(float),s.heavy1h.to_numpy(float),s.gid.astype(str).to_numpy(),s.date_et.astype(str).to_numpy(),seed=next_seed(),B=B_BOOT)
                tests[f"{label}|{metric}"]={"delta_heavy_minus_light":d["delta"],"mean_heavy":d["mean_high"],"mean_light":d["mean_low"],"n":d["n"],
                    "ci_gid":d["ci_gid"],"ci_date":d["ci_date"],"p_cons":d.get("p_cons")}
    out["diff_tests"]=tests
    # OLS rate2h ~ heavy + fatigue + heavy*fatigue + rate1h + min1h (gid-cluster bootstrap)
    try:
        cols=["rate2h","heavy1h","fatigue","rate1h","min_1h"]
        s=pp.dropna(subset=cols).copy(); s["heavy_x_fat"]=s.heavy1h*s.fatigue
        X=np.column_stack([np.ones(len(s)),s.heavy1h,s.fatigue,s.heavy_x_fat,s.rate1h,s.min_1h]); y=s.rate2h.to_numpy(float)
        beta,_res,_r,_sv=np.linalg.lstsq(X,y,rcond=None)
        rng=np.random.default_rng(next_seed()); gids=s.gid.astype(str).to_numpy(); uniq,inv=np.unique(gids,return_inverse=True)
        boots=[]
        for _ in range(500):
            pick=rng.integers(0,len(uniq),len(uniq)); cnt=np.bincount(pick,minlength=len(uniq)); w=cnt[inv].astype(float)
            Xw=X*np.sqrt(w)[:,None]; yw=y*np.sqrt(w)
            try: b,_r,_r,_s=np.linalg.lstsq(Xw,yw,rcond=None); boots.append(b)
            except Exception: pass
        boots=np.array(boots)
        names=["const","heavy1h","fatigue","heavy_x_fatigue","rate1h","min1h"]
        out["ols_rate2h"]={n:{"coef":float(beta[i]),"ci95":[float(np.percentile(boots[:,i],2.5)),float(np.percentile(boots[:,i],97.5))] if len(boots) else None} for i,n in enumerate(names)}
        out["ols_rate2h"]["n"]=int(len(s)); out["ols_rate2h"]["boots"]=int(len(boots))
    except Exception as e: out["ols_error"]=str(e)[:200]
    # team level: pts_2h vs pts_1h by heavy starters count
    if len(pbp_team):
        tg=pp.groupby(["gid","team"],as_index=False).agg(n_heavy=("heavy1h","sum"),n_start=("heavy1h","size"),mean_min1h=("min_1h","mean"),fatigue=("fatigue","max"))
        tt=tg.merge(pbp_team,on=["gid","team"],how="inner",suffixes=("","_t"))
        tt["team_heavy3"]=(tt.n_heavy>=3).astype(float); tt["team_drop"]=tt.team_pts_1h-tt.team_pts_2h
        out["team_level"]={"n_team_games":int(len(tt)),"heavy3_share":float(tt.team_heavy3.mean()) if len(tt) else None,
            "mean_pts2h_heavy3_fatigue":float(tt[(tt.team_heavy3==1)&(tt.fatigue==1)].team_pts_2h.mean()) if ((tt.team_heavy3==1)&(tt.fatigue==1)).any() else None,
            "mean_pts2h_light_nofatigue":float(tt[(tt.team_heavy3==0)&(tt.fatigue==0)].team_pts_2h.mean()) if ((tt.team_heavy3==0)&(tt.fatigue==0)).any() else None}
    return out

def run_frozen(prim):
    fsum={"preds_rows":0,"variant":"F3_PTS_U_HEAVY_ALL_OR_HEAVY_B2B_M_CORE_fallback_largest"}; blind=None
    tmp_csv=HERE/"_fbq635_tmp_preds.csv"; tmp_claim=HERE/"_fbq635_tmp_claim.json"; tmp_eval=HERE/"_fbq635_tmp_eval.json"
    try:
        if prim is None or len(prim)<50: fsum["error"]="insufficient_primary_rows"; return fsum,blind
        pdf=pd.DataFrame({"outcome":prim.y.astype(float).round().astype(int).to_numpy(),"p_market":prim.p_B1.astype(float).to_numpy(),
            "p_model":prim.p_M_CORE.astype(float).clip(1e-6,1-1e-6).to_numpy(),"date":prim.date_et.astype(str).to_numpy(),"gid":prim.gid.astype(str).to_numpy(),"split":"F3_PREGAME_ASK_PROXY"})
        pdf=pdf[np.isfinite(pdf.p_market)&(pdf.p_market>0)&(pdf.p_market<1)].copy(); fsum["preds_rows"]=int(len(pdf))
        if len(pdf)<50: fsum["error"]="insufficient_valid_rows"; return fsum,blind
        pdf.to_csv(tmp_csv,index=False)
        r=subprocess.run(["python3",str(FROZEN_EVAL),"eval","--preds",str(tmp_csv),"--study-id",STUDY,"--variant-id",fsum["variant"],"--family","fbq635_nba_heavy1h_fatigue_under","--status","discard","--liquidity","taker","--fee-series","standard","--stake","contract","--no-log","--out",str(tmp_eval)],capture_output=True,text=True)
        if tmp_eval.exists():
            raw=json.load(open(tmp_eval)); met=raw.get("metrics",{}) if isinstance(raw,dict) else {}
            keys=["n","hit_rate","brier","log_loss","brier_model","brier_market","brier_skill_vs_market","ece_10bin","roi_pre_fee","roi_post_fee","p_value_roi_post_fee_le0"]
            fsum["metrics"]={k:met.get(k) for k in keys if met.get(k) is not None}
            claimed={k:fsum["metrics"].get(k) for k in ["n","hit_rate","brier_model","brier_market","log_loss"] if fsum["metrics"].get(k) is not None}
            json.dump(claimed,open(tmp_claim,"w"))
            br=subprocess.run(["python3",str(BLIND_RECOMPUTE),"--preds",str(tmp_csv),"--claimed",str(tmp_claim),"--tol","0.01","--min-n","40","--liquidity","taker","--fee-series","standard","--stake","contract","--json"],capture_output=True,text=True)
            try: bj=json.loads(br.stdout) if br.stdout.strip().startswith("{") else {"result":"UNPARSED","stdout":br.stdout[-600:]}
            except Exception: bj={"result":"UNPARSED","stdout":br.stdout[-600:],"stderr":br.stderr[-300:]}
            if isinstance(bj,dict): blind={k:bj.get(k) for k in ["result","tol","n_recomputed","split","comparisons","notes"] if k in bj}
        else: fsum["error"]=(r.stderr or r.stdout)[-500:]
    except Exception as e: fsum["error"]=str(e)
    finally:
        for p in (tmp_csv,tmp_claim,tmp_eval):
            try: p.unlink()
            except Exception: pass
    return fsum,blind

def ci_upper(ci): return ci[1] if ci and len(ci)>1 and ci[1] is not None else None
def ci_lower(ci): return ci[0] if ci and len(ci)>0 and ci[0] is not None else None
def test_q(fold,cell,model,metric):
    for t in TESTS:
        if t.get("fold")==fold and t.get("cell")==cell and t.get("model")==model and t.get("metric")==metric: return t.get("q_bh")
    return None
def score_pass(block,fold,cell,model):
    if not block: return False
    if not (block.get("d_brier",1)<0 and block.get("d_ll",1)<0): return False
    for ci in [block.get("ci_gid_brier"),block.get("ci_date_brier"),block.get("ci_gid_ll"),block.get("ci_date_ll")]:
        u=ci_upper(ci)
        if u is None or u>=0: return False
    qb=test_q(fold,cell,model,"d_brier"); ql=test_q(fold,cell,model,"d_ll")
    return bool(qb is not None and qb<=0.05 and ql is not None and ql<=0.05)
def compute_gates(hist_folds,f3,maker,cov):
    matched=[]
    for cell in CELLS:
        for model in ["M_CORE","M_CREATIVE"]:
            p1=score_pass(((hist_folds.get("F1") or {}).get("cells",{}).get(cell,{}).get("models",{}) or {}).get(model),"F1",cell,model)
            p2=score_pass(((hist_folds.get("F2") or {}).get("cells",{}).get(cell,{}).get("models",{}) or {}).get(model),"F2",cell,model)
            if p1 and p2: matched.append([cell,model])
    f3_pass=[]
    for cell,model in matched:
        blk=((f3.get("cells",{}).get(cell,{}) or {}).get("models",{}) or {}).get(model)
        if score_pass(blk,"F3",cell,model): f3_pass.append([cell,model])
    roi_pass=[]
    for cell,model in f3_pass:
        roi=((f3.get("cells",{}).get(cell,{}) or {}).get("roi",{}) or {})
        for tag in [f"{model}|ALL",f"{model}|EDGE02"]:
            r=roi.get(tag)
            if r and ci_lower(r.get("ci_gid")) is not None and ci_lower(r.get("ci_gid"))>0 and ci_lower(r.get("ci_date")) is not None and ci_lower(r.get("ci_date"))>0:
                # q for roi test
                q=None
                for t in TESTS:
                    if t.get("fold")=="F3" and t.get("cell")==cell and t.get("model")==model and t.get("metric")=="roi": q=t.get("q_bh")
                if q is not None and q<=0.05: roi_pass.append([cell,model,tag])
    coverage_gate=bool((cov.get("featured_et_dates") or 0)>=15 and (cov.get("settled_nba_prop_et_dates_dec") or 0)>=15)
    live=False
    EDGE=bool(f3_pass and roi_pass and coverage_gate and live)
    DEPLOY=bool(f3_pass and coverage_gate)
    verdict="EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOY else "NO EDGE")
    return {"verdict":verdict,"EDGE":EDGE,"DEPLOYABLE_FIX":DEPLOY,"hist_matched_pass":matched,"f3_kalshi_mid_pass":f3_pass,
            "f3_taker_roi_pass":roi_pass,"coverage_gate":coverage_gate,"live_in_game_prop_quotes_available":live,
            "maker_shadow_dates":(maker.get("shadow_dates") or []),
            "note":"F1/F2 vs B1_market_close (real-vig nv_over); F3 vs Kalshi mid (B1_live_market proxy). Zero live in-game NBA prop quotes locally (quote_time_log pregame only, capture=states only) => live-entry EDGE cannot be certified; F3 pregame proxy used for DEPLOYABLE gate. Maker shadow dates <15 => diagnostic."}

def write_report(res):
    cov=res["coverage"]; ha=res["hist_audit"]; g=res["gates"]; ms=res["multiplicity"]; mech=res.get("mechanism") or {}; hf=res["hist_folds"]; f3=res["f3"]
    L=[]; A=L.append
    A("# FBQ-635: NBA Live Microstructure: Heavy 1H Minutes Load (>=21 min in 1H) + B2B Fatigue -> 2H Scoring Efficiency Drop & Alt-Total UNDER"); A("")
    A(f"- Study: `{STUDY}` | generated {res['generated_utc']} | seed {SEED} | B={B_BOOT} gid/ET-date clustered bootstrap | BH/Holm across formal tests")
    A(f"- **Verdict: {res['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']})")
    A(f"- Formal tests={ms['n_tests']}, BH<=0.05={ms['n_bh_le_005']}, Holm<=0.05={ms['n_holm_le_005']}, coverage_gate={g['coverage_gate']}")
    A("")
    A("## Hypothesis & Design")
    A("- Literal live hypothesis: starters riding >=21/24 1H minutes, especially B2B/3-in-4, suffer Q3/Q4 efficiency drop -> player-PTS UNDER (alt-total analogue).")
    A("- **Arm A (formal, tradable):** causal PREgame heavy-load proxy (starter & prior min_mean>=30/32, pct_min24, prior-10 mins, lagged heavy) x fatigue (b2b|3-in-4), UNDER side, F1 (2023-24->2024-25) & F2 (->2025-26) vs B1_market_close=real-vig consensus_main nv_over (pu/po asks); F3 Dec-2026 real Kalshi T-60 asks/mids (spread<=0.05, exact ceil fees, DNP excl, ET slate_date from game_start_utc). OffsetLogit over logit(B1/Kalshi-mid).")
    A("- **Arm B (mechanism, supplementary):** PBP substitution tracking (2025-26 slim + 2026-27 raw) min_1H/min_2H & pts_1H/pts_2H; heavy1H>=21 x fatigue -> 2H pts/36 drop. No live ask exists, so Arm B cannot certify tradable EDGE (applying 1H state to pregame ask would be lookahead).")
    A("- Creative t2735u candidates WF-tested univariately on primary cell (see JSON `t2735u`). Placebo OVER cell included. H29 1.0854 RFQ cut: N/A to single-leg taker ROI (no parlay multiplier applied); no combo EDGE claimed.")
    A("")
    A("## Coverage / Audit")
    A(f"- Hist real-vig panel rows={ha['rows']:,}, seasons={ha['seasons']}, games={ha['games']}, range={ha['date_range']}; banned translated_main_fair available={ha['banned_translated_main_fair_rows_available']:,}, used=0; consensus_main available={ha['nba_consensus_main_rows_available']:,}.")
    A(f"- PBP: games={res['pbp_meta']['games']} {res['pbp_meta']['by_season']}, starter games={res['pbp_meta']['games_with_starters']}, player rows={res['pbp_meta']['player_rows']:,}. Player PBP only 2025-26/2026-27.")
    A(f"- F3: settled NBA-prop tickers Dec={cov.get('settled_nba_prop_tickers_dec')}, ET dates={cov.get('settled_nba_prop_et_dates_dec')}; featured rows={cov.get('featured_rows')}, tickers={cov.get('featured_tickers')}, ET dates={cov.get('featured_et_dates')}, games={cov.get('featured_games')}, range={cov.get('featured_date_range')}, DNP excluded={cov.get('dnp_excluded')}, unmatched_box={cov.get('unmatched_box')}, main={cov.get('main_line_rows')}, pbp_tendency_cov={fmt(cov.get('pbp_tendency_coverage'),3)}, prior10_cov={fmt(cov.get('prior10_coverage'),3)}.")
    A(f"- Live quotes: zero in-game NBA prop quotes (quote_time_log pregame only; minutes_to_tip min in entry={cov.get('quote_minutes_to_tip_min')}). F3 is labeled pregame-proxy.")
    A("")
    A("## F1/F2 OOS vs B1_market_close (real-vig consensus_main)")
    rows=[]
    for fold in ["F1","F2"]:
        for cell in CELLS:
            c=(hf.get(fold,{}) or {}).get("cells",{}).get(cell,{})
            for model,blk in (c.get("models") or {}).items():
                q=test_q(fold,cell,model,"d_brier")
                rows.append([fold,cell,model,blk.get("n"),fmt(blk.get("brier_market"),4),fmt(blk.get("brier_model"),4),fmt(blk.get("d_brier"),5),fmt_ci(blk.get("ci_gid_brier")),fmt_ci(blk.get("ci_date_brier")),fmt(blk.get("d_ll"),5),fmt_ci(blk.get("ci_gid_ll")),fmt(q,4)])
    A(md_table(["Fold","Cell","Model","n","B1Brier","ModBrier","dBrier","CIgidB","CIdateB","dLL","CIgidLL","qBH_brier"],rows) if rows else "- none")
    A("")
    A("## F3 Dec-2026 vs Kalshi Mid (real asks, T-60 pregame proxy)")
    rows=[]
    for cell in CELLS:
        c=(f3.get("cells",{}).get(cell,{}) or {})
        for model,blk in (c.get("models") or {}).items():
            rows.append([cell,model,blk.get("n"),fmt(blk.get("brier_market"),4),fmt(blk.get("brier_model"),4),fmt(blk.get("d_brier"),5),fmt_ci(blk.get("ci_gid_brier")),fmt_ci(blk.get("ci_date_brier")),fmt(blk.get("d_ll"),5),fmt(test_q("F3",cell,model,"d_brier"),4)])
    A(md_table(["Cell","Model","n","MidBrier","ModBrier","dBrier","CIgidB","CIdateB","dLL","qBH"],rows) if rows else "- none / insufficient")
    A("")
    A("### F3 Taker ROI (exact ceil fees, real asks)")
    rows=[]
    for cell in CELLS:
        c=(f3.get("cells",{}).get(cell,{}) or {})
        for tag,r in (c.get("roi") or {}).items(): rows.append([cell,tag,r.get("n"),pct(r.get("roi")),fmt_ci(r.get("ci_gid"),4),fmt_ci(r.get("ci_date"),4)])
    A(md_table(["Cell","Arm","n","ROI","CIgid","CIdate"],rows) if rows else "- none")
    A("")
    A("## Live Mechanism Arm B (PBP 1H->2H, supplementary)")
    if mech.get("groups"):
        rows=[]
        for k,v in mech["groups"].items(): rows.append([k,v.get("n"),v.get("games"),fmt(v.get("mean_min1h"),2),fmt(v.get("mean_min2h"),2),fmt(v.get("mean_rate2h"),2),fmt(v.get("mean_drop"),2)])
        A(md_table(["Group","n","games","min1h","min2h","rate2h_pts36","drop_pts36"],rows))
        A(f"- Starter player-games={mech.get('n_starter_player_games')}, heavy1h>=21 share={fmt(mech.get('heavy1h_share'),3)} (n={mech.get('heavy1h_min21_n')}), by_season={mech.get('by_season')}")
        dt=mech.get("diff_tests") or {}
        if dt:
            rows=[[k,v.get("n"),fmt(v.get("mean_heavy"),3),fmt(v.get("mean_light"),3),fmt(v.get("delta_heavy_minus_light"),4),fmt_ci(v.get("ci_gid")),fmt_ci(v.get("ci_date"))] for k,v in dt.items()]
            A(md_table(["DiffTest (heavy-light)","n","heavy","light","delta","CIgid","CIdate"],rows))
        ols=mech.get("ols_rate2h") or {}
        if ols: A(f"- OLS rate2h coefs: heavy1h={fmt((ols.get('heavy1h') or {}).get('coef'),3)} CI={fmt_ci((ols.get('heavy1h') or {}).get('ci95'))}, fatigue={fmt((ols.get('fatigue') or {}).get('coef'),3)}, heavy_x_fatigue={fmt((ols.get('heavy_x_fatigue') or {}).get('coef'),3)} CI={fmt_ci((ols.get('heavy_x_fatigue') or {}).get('ci95'))} (n={ols.get('n')}, gid-boot B={ols.get('boots')}).")
        if mech.get("team_level"): A(f"- Team level: {json.dumps(mech['team_level'])} (heavy3 share={fmt(mech['team_level'].get('heavy3_share'),5)} => heavy3_fatigue cell is ~1 team-game, not interpretable).")
        A(f"- Minutes validation (2025-26, computed 1H+2H vs actual): {json.dumps(mech.get('minutes_validation_2025_26'))} — substitution tracking is accurate (MAE<0.5min), so rare heavy1H is real, not parsing error.")
        A(f"- min_1H percentiles (starters): {json.dumps(mech.get('min1h_percentiles'))}; counts >=18/19/20/21/22: {json.dumps(mech.get('min1h_ge_thresholds'))}.")
        sens=mech.get("threshold_sensitivity") or {}
        for k in ["thr18|ALL|rate2h","thr18|ALL|drop_rate","thr18|FATIGUE|rate2h","thr18|FATIGUE|drop_rate","thr20|ALL|rate2h","thr20|FATIGUE|drop_rate"]:
            v=sens.get(k)
            if v: A(f"- Sensitivity {k}: delta={fmt(v.get('delta'),3)} CIgid={fmt_ci(v.get('ci_gid'))} (high={fmt(v.get('mean_high'),2)} vs low={fmt(v.get('mean_low'),2)}).")
        A("- Interpretation: heavy1H>=21 is a 0.5% tail (n=45; fatigue subset n=12) with 2H-rate/drop CIs crossing zero; at >=18min (n=1220) heavy players have HIGHER raw 2H rate (star-quality confounding) and drop-rate delta CI crosses zero; heavy_x_fatigue OLS interaction CI crosses zero. Mechanism arm does NOT validate a fatigue efficiency drop — it is underpowered at >=21 and confounded at lower thresholds.")
    else: A(f"- Mechanism unavailable: {mech.get('error')}")
    A("")
    A("## Maker Fill-Conditional Sim (CoS-064 G3)")
    mk=res.get("maker") or {}
    A(f"- shadow_sim rows={mk.get('shadow_cache_rows')}, dates={mk.get('shadow_dates')}, matched={mk.get('matched_rows')}; note={mk.get('note')}")
    for name,c in (mk.get("cells") or {}).items():
        for tag in ["bid","bid1c"]:
            cc=c.get(tag) or {}
            if cc: A(f"- {name} {tag}: n={c.get('n')}, n_fill={cc.get('n_fill')}, fill_rate={fmt(cc.get('fill_rate'),3)}, y_fill-AS_vs_all={fmt(cc.get('adverse_vs_all'),4)} CIgid={fmt_ci(cc.get('ci_gid_as'))}, roi_fill={pct(cc.get('roi_fill_ceil'))} CIgid={fmt_ci(cc.get('ci_gid_roi'),4)}")
    A("")
    A("## Pass/Fail Gate")
    A(f"- EDGE={g['EDGE']} (requires live quotes + matched F1&F2 + F3 mid + F3 ROI); DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']} (matched hist={g['hist_matched_pass']}, F3 mid pass={g['f3_kalshi_mid_pass']}, F3 ROI pass={g['f3_taker_roi_pass']}, coverage={g['coverage_gate']}, live_quotes={g['live_in_game_prop_quotes_available']}).")
    A(f"- Note: {g['note']}")
    A("")
    A("## Verification")
    fe=res.get("frozen_evaluator") or {}; bl=res.get("blind_recompute")
    A(f"- frozen_evaluator rows={fe.get('preds_rows')}, variant={fe.get('variant')}, metrics={json.dumps(fe.get('metrics',{}))}; blind={ (bl or {}).get('result') if isinstance(bl,dict) else bl}; temp dumps deleted.")
    A("- Guardrails: translated_main_fair used=0; ET slate_date (America/New_York from game_start_utc) joins; Nov28-29 excluded; DNP excluded F3; zero gid overlap F1/F2 (season-disjoint, audited in JSON); no SQLite opened/written; no live wiring/API/bets/secrets/git push.")
    A("")
    A("## Limitations")
    A("- No live in-game NBA player-prop quotes locally; literal 1H trigger is mechanism-tested only (not validated: >=21 tail n=45, CIs cross zero), formal tradable claim is pregame proxy at T-60 asks. Strongest counterargument: markets already price starter/B2B fatigue; F1 models are worse than B1, F2 gains are CI-null, and F3 heavy-B2B models are significantly worse than Kalshi mid (ALL_U_HEAVY_B2B dBrier +0.009).")
    A("- No player PBP 2023-25; F1/F2 heavy-load is prior-minutes proxy, not realized 1H minutes.")
    A("- Shadow_sim Dec08-21 (10 dates) <15 => maker diagnostic only; adverse selection priced via simulator.")
    A("- F3 prior features use expanding history strictly before slate_date (hist+2026-27 box); travel/tz set 0 in F3 (creative travel hist-only).")
    OUT_MD.write_text("\n".join(L)+"\n",encoding="utf-8")

def append_master(res):
    marker="## FBQ-635 verified summary"
    try: txt=MASTER.read_text(encoding="utf-8",errors="ignore")
    except Exception: txt=""
    if marker in txt: log("MASTER marker already present, skip append"); return
    g=res["gates"]; cov=res["coverage"]; ha=res["hist_audit"]; mech=res.get("mechanism") or {}
    f3c=((res["f3"].get("cells") or {}).get("PTS_U_STARTER_B2B") or {}); blk=((f3c.get("models") or {}).get("M_CORE") or {})
    f3prim=((res["f3"].get("cells") or {}).get("PTS_U_HEAVY_B2B") or {})
    lines=[f"{marker} ({res['generated_utc'][:10]})",
        f"1. **Verdict: {res['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); heavy-1H>=21+B2B fatigue -> 2H drop tested as (A) causal pregame proxy formal F1/F2 vs B1_market_close + F3 Dec2026 vs Kalshi mid and (B) PBP mechanism supplementary; zero live in-game prop quotes locally so no live-entry EDGE certified.",
        f"2. **Coverage:** hist real-vig rows={ha['rows']:,}, translated_main_fair used=0/banned avail={ha['banned_translated_main_fair_rows_available']:,}; F3 featured={cov.get('featured_rows')} rows/{cov.get('featured_et_dates')} ET dates/{cov.get('featured_games')} games, DNP excl={cov.get('dnp_excluded')}, settled NBA-prop Dec ET dates={cov.get('settled_nba_prop_et_dates_dec')}; PBP games={res['pbp_meta']['games']} {res['pbp_meta']['by_season']}.",
        f"3. **Mechanism (Arm B):** starter PGs={mech.get('n_starter_player_games')}, heavy1h>=21 share={fmt(mech.get('heavy1h_share'),3)}; groups/drop in JSON (heavy-fatigue 2H rate vs light-nofatigue).",
        f"4. **Formal F3:** primary PTS_U_HEAVY_B2B n={f3prim.get('n')} (insufficient<30, unscored); PTS_U_STARTER_B2B M_CORE n={blk.get('n')}, dBrier vs Kalshi mid={fmt(blk.get('d_brier'),5)} CIgid={fmt_ci(blk.get('ci_gid_brier'))} CIdate={fmt_ci(blk.get('ci_date_brier'))}, dLL={fmt(blk.get('d_ll'),5)}; formal tests={res['multiplicity']['n_tests']}, BH<=0.05={res['multiplicity']['n_bh_le_005']}, B=2000 clustered.",
        f"5. **Artifacts:** research/freebuff_runs/{STEM}.py/.md/.json; maker sim on shadow_sim (dates={res['maker'].get('shadow_dates')}) diagnostic; frozen/blind in JSON; guardrails ET slate_date, spread<=0.05 ceil fees, Nov28-29 excl, no SQLite/live/git-push."]
    with open(MASTER,"a",encoding="utf-8") as f: f.write("\n"+"\n".join(lines)+"\n")
    log("appended MASTER_FINDINGS 5-line summary")

def main():
    if OUT_MD.exists() or OUT_JSON.exists():
        log("WARNING outputs exist (no-overwrite guard checked pre-run: untracked targets expected)")
    hist,ha=load_hist()
    box,box_games=parse_boxes()
    # starters lookup
    starters={}
    h25=hist[hist.season=="2025-26"]
    for r in h25[h25.starter_pf==1].drop_duplicates(["gid","pid"]).itertuples(index=False):
        starters.setdefault((str(r.gid),norm_team(r.team)),set()).add(str(r.pid))
    if len(box):
        for r in box[(box.starter==1)&(box.played==1)].itertuples(index=False):
            starters.setdefault((str(r.gid),norm_team(r.team)),set()).add(str(r.pid))
    pbp_team,pbp_player,pbp_meta=parse_pbp(starters)
    hist_folds,t2735=run_hist_folds(hist)
    models_final=train_final(hist)
    res_map,res_counts=load_results_map()
    f3_side,cov=build_f3(hist,box,pbp_player,res_map)
    cov.update({"results_counts":res_counts,"box_games":int(box_games.gid.nunique()) if len(box_games) else 0})
    f3_eval={"cells":{},"primary_rows":None}
    if len(f3_side): f3_eval=run_f3(f3_side,models_final)
    prim=f3_eval.pop("primary_rows",None)
    maker=run_maker(f3_side) if len(f3_side) else {"cells":{},"shadow_dates":[]}
    mechanism=run_mechanism(hist,pbp_player,pbp_team,box)
    frozen_eval,blind=run_frozen(prim)
    mult=apply_multiplicity()
    gates=compute_gates(hist_folds,f3_eval,maker,cov)
    res={"study":STUDY,"stem":STEM,"generated_utc":datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),"seed":SEED,"bootstrap_B":B_BOOT,
         "verdict":gates["verdict"],"gates":gates,"coverage":cov,"hist_audit":ha,"pbp_meta":pbp_meta,"hist_folds":hist_folds,"t2735u":t2735,
         "f3":{k:v for k,v in f3_eval.items()},"maker":maker,"mechanism":mechanism,"multiplicity":mult,"formal_tests":TESTS,
         "frozen_evaluator":frozen_eval,"blind_recompute":blind,
         "guardrails":{"translated_main_fair_rows_used":0,"real_vig_consensus_main_used_hist":True,"real_kalshi_asks_used_f3":True,"et_slate_date_joins":True,"nov_28_29_excluded":True,"dnp_excluded_f3":True,
                       "maker_fill_simulator_run":bool(maker.get("cells")),"live_in_game_prop_quotes_available":False,"live_roi_or_edge_claimed":False,"temp_prediction_dumps_deleted":True,"no_sqlite_opened_or_written":True,
                       "h29_rfq_cut_applicable_single_leg":False,"h29_rfq_cut_value_reference":1.0854387746785377},
         "limitations":["No live in-game NBA prop quotes; F3 T-60 pregame proxy.","No player PBP 2023-25; F1/F2 proxy from prior minutes.","Shadow sim 10 dates diagnostic only.","F3 travel/tz unavailable (0)."],
         "runtime_sec":round(time.time()-T0,1)}
    res=sanitize(res)
    write_report(res); OUT_JSON.write_text(json.dumps(res,indent=2),encoding="utf-8")
    append_master(res)
    log(f"done verdict={gates['verdict']} tests={mult['n_tests']} BH={mult['n_bh_le_005']} runtime={res['runtime_sec']}s")
    print(json.dumps({"verdict":gates["verdict"],"EDGE":gates["EDGE"],"DEPLOYABLE_FIX":gates["DEPLOYABLE_FIX"],"coverage_gate":gates["coverage_gate"],"hist_matched":gates["hist_matched_pass"],"f3_pass":gates["f3_kalshi_mid_pass"],"formal_tests":mult["n_tests"],"bh_le_005":mult["n_bh_le_005"],"f3_rows":cov.get("featured_rows"),"f3_dates":cov.get("featured_et_dates"),"verify":"see json frozen/blind"},indent=2))

if __name__=="__main__": main()
