#!/usr/bin/env python3
"""FBQ-720: residual-over-market model families and causal rho weighting.

Research-only reproducible analysis. Reads local parquet/JSONL inputs, never
opens SQLite, makes no network/API calls, and writes only FBQ-720 artifacts in
research/freebuff_runs. Historical prices are real-vig sources only; the F3
panel uses real Kalshi asks and UTC->America/New_York ET slate dates.
"""
from __future__ import annotations

import glob
import json
import math
import subprocess
import sys
import warnings
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.preprocessing import SplineTransformer, StandardScaler
import torch
from torch import nn
from torch.utils.data import DataLoader, TensorDataset

warnings.filterwarnings("ignore")
ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research/freebuff_runs"
STEM = "fbq720_fbq696_c1_residual_tabular_resnet_mlp_vs_monotonic_gbdt_corr_deweighted_ensemble"
LEGS = OUT / "fs_parlay_legs.parquet"
QDIR = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
ET = ZoneInfo("America/New_York")
SEED = 720696
B = 2000
EPS = 1e-5
HIST_SOURCES = {"consensus_main", "book_contract", "book_game_contract"}
F3_SERIES = {
    "KXNCAAMBTOTAL": ("NCAAB", "team_total"),
    "KXNCAAMBSPREAD": ("NCAAB", "team_spread"),
    "KXNCAAMBGAME": ("NCAAB", "moneyline"),
}
FOLDS = {
    "F1": ({"2023-24"}, "2024-25"),
    "F2": ({"2023-24", "2024-25"}, "2025-26"),
}
NUM_FEATURES = ["market_logit", "market_width", "log_abs_line", "fee_ceil", "logit_sq"]
CAT_FEATURES = ["sport", "market_type"]
FEATURES = NUM_FEATURES + CAT_FEATURES
MODEL_NAMES = ["resnet_mlp", "mono_gbdt", "spline_logit"]
_BOOT_COUNTS = {}


def note(msg: str) -> None:
    print(msg, flush=True)


def safe(v):
    if isinstance(v, dict):
        return {str(k): safe(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [safe(x) for x in v]
    if isinstance(v, (np.integer, int)):
        return int(v)
    if isinstance(v, (np.floating, float)):
        return float(v) if math.isfinite(float(v)) else None
    if isinstance(v, (np.bool_, bool)):
        return bool(v)
    return v


def fee_ceil(p, rate=0.07):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def verify_targets():
    targets = [OUT / f"{STEM}.py", OUT / f"{STEM}.json", OUT / f"{STEM}.md",
               OUT / f"{STEM}_preds.csv", OUT / f"{STEM}_findings.md"]
    tracked = []
    for p in targets:
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", str(p.relative_to(ROOT))],
                           capture_output=True, text=True)
        if r.returncode == 0:
            tracked.append(str(p))
    if tracked:
        raise RuntimeError("no-overwrite guard: tracked output target(s): " + ", ".join(tracked))


def read_historical():
    """Use only historical real-vig rows. translated_main_fair is never read."""
    con = duckdb.connect()
    q = f"""
      SELECT CAST(leg_id AS VARCHAR) leg_id, sport, season,
             CAST(date AS VARCHAR) date, CAST(gid AS VARCHAR) gid,
             market, line, ask, fair, hit, price_source,
             count(*) OVER (PARTITION BY sport, gid) c_legs_game
      FROM read_parquet('{LEGS}')
      WHERE price_source IN ('consensus_main','book_contract','book_game_contract')
        AND side='YES' AND hit IN (0,1)
        AND fair > 0.005 AND fair < 0.995
        AND ask > 0.005 AND ask < 0.995 AND line IS NOT NULL
        AND substr(CAST(date AS VARCHAR),6,5) NOT IN ('11-28','11-29')
    """
    d = con.execute(q).df()
    con.close()
    d["date"] = d.date.astype(str)
    d["gid"] = d.gid.astype(str)
    d["y"] = d.hit.astype(float)
    d["p_market"] = d.fair.astype(float)
    d["market_width"] = np.maximum(d.ask.astype(float) - d.p_market, 0.0)
    d["market_logit"] = logit(np.clip(d.p_market, EPS, 1-EPS))
    d["log_abs_line"] = np.log1p(np.abs(d.line.astype(float)))
    d["fee_ceil"] = fee_ceil(d.p_market)
    d["logit_sq"] = d.market_logit ** 2
    d["market_type"] = np.where(d.sport.eq("NCAAB") &
        d.market.astype(str).str.contains("total|spread|moneyline|game", case=False),
        "team", "prop")
    # Causal candidates: real-vig offer gap, game-level market breadth, and
    # nonlinear market-strength curvature. They are defined from close data.
    d["c_ask_gap"] = (d.ask.astype(float) - d.p_market) * np.abs(d.market_logit)
    d["c_game_breadth"] = np.log1p(d.c_legs_game.astype(float))
    d["c_market_curvature"] = d.market_logit ** 3
    d = d.replace([np.inf, -np.inf], np.nan).dropna(subset=["y", "p_market", "line"])
    audit = {
        "rows": len(d), "seasons": d.groupby("season").size().to_dict(),
        "sources": d.groupby("price_source").size().to_dict(),
        "sports": d.groupby("sport").size().to_dict(),
        "translated_main_fair_used": 0,
        "banned_source_rows_available_not_loaded": None,
        "nov_28_29_excluded": True,
        "date_range": [d.date.min(), d.date.max()],
        "f1_f2_gid_overlap": {},
    }
    for name, (tr_seasons, te_season) in FOLDS.items():
        tr = d[d.season.isin(tr_seasons)]
        te = d[d.season.eq(te_season)]
        overlap = set(tr.gid) & set(te.gid)
        audit["f1_f2_gid_overlap"][name] = len(overlap)
    return d.reset_index(drop=True), audit


def audit_f3_coverage(con):
    files = sorted(glob.glob(str(QDIR / "*.parquet")))
    if not files:
        raise RuntimeError("quote_time_log parquet files not found")
    farr = "[" + ",".join("'" + p.replace("'", "''") + "'" for p in files) + "]"
    q = f"""
      SELECT count(*) rows, count(DISTINCT ticker) legs,
             count(DISTINCT CAST(timezone('America/New_York',
                 CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
             min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) min_et,
             max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) max_et
      FROM read_parquet({farr}, union_by_name=true)
    """
    qcov = con.execute(q).df().iloc[0].to_dict()
    res_tickers = set()
    results_rows = 0
    binary_rows = 0
    with RESULTS.open("r", encoding="utf-8") as fh:
        for line in fh:
            try:
                obj = json.loads(line)
            except Exception:
                continue
            ticker = str(obj.get("ticker", ""))
            if not ticker:
                continue
            results_rows += 1
            if obj.get("status") == "finalized" and str(obj.get("result", "")).lower() in ("yes", "no"):
                binary_rows += 1
                res_tickers.add(ticker)
    con.register("settled", pd.DataFrame({"ticker": sorted(res_tickers)}))
    joined = con.execute(f"""
       SELECT count(DISTINCT q.ticker) settled_tickers,
              count(DISTINCT CAST(timezone('America/New_York',
                 CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE)) settled_et_dates
       FROM read_parquet({farr}, union_by_name=true) q JOIN settled s USING(ticker)
    """).df().iloc[0].to_dict()
    return {
        "quote_files": len(files), "quote_rows": int(qcov["rows"]),
        "quote_unique_tickers": int(qcov["legs"]), "quote_et_dates": int(qcov["et_dates"]),
        "quote_et_min": str(qcov["min_et"]), "quote_et_max": str(qcov["max_et"]),
        "results_rows": results_rows, "finalized_binary_results": binary_rows,
        "settled_quote_tickers": int(joined["settled_tickers"]),
        "settled_quote_et_dates": int(joined["settled_et_dates"]),
        "coverage_gate_15_dates_23k_legs": bool(int(joined["settled_et_dates"]) >= 15 and int(joined["settled_tickers"]) >= 23000),
        "date_definition": "game_start_utc converted to America/New_York before slate_date grouping",
    }


def build_f3(con):
    """Team-market panel only: avoids player DNP/scalar-void ambiguity."""
    files = sorted(glob.glob(str(QDIR / "*.parquet")))
    farr = "[" + ",".join("'" + p.replace("'", "''") + "'" for p in files) + "]"
    res = {}
    with RESULTS.open("r", encoding="utf-8") as fh:
        for line in fh:
            try:
                obj = json.loads(line)
            except Exception:
                continue
            ticker = str(obj.get("ticker", ""))
            result = str(obj.get("result", "")).lower()
            if ticker and obj.get("status") == "finalized" and result in ("yes", "no"):
                res[ticker] = int(result == "yes")
    con.register("result_panel", pd.DataFrame({"ticker": list(res), "y": list(res.values())}))
    series_sql = ",".join("'" + s + "'" for s in F3_SERIES)
    q = f"""
      WITH raw AS (
        SELECT ticker, series, sport, game_key gid, side, bid, ask, line,
          CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) slate_date,
          row_number() OVER (PARTITION BY ticker, side ORDER BY abs(minutes_to_tip-60), snapshot_ts_utc) rn
        FROM read_parquet({farr}, union_by_name=true)
        WHERE series IN ({series_sql}) AND pregame AND ask_valid
          AND minutes_to_tip BETWEEN 5 AND 240 AND game_start_utc IS NOT NULL
      )
      SELECT * EXCLUDE(rn) FROM raw WHERE rn=1
    """
    quotes = con.execute(q).df()
    quotes["ticker"] = quotes.ticker.astype(str)
    yes = quotes[quotes.side.astype(str).str.lower().eq("yes")].copy()
    no = quotes[quotes.side.astype(str).str.lower().eq("no")].copy()
    yes = yes.rename(columns={"bid":"yb","ask":"ya"})
    no = no[["ticker","bid","ask"]].rename(columns={"bid":"nb","ask":"na"})
    d = yes.merge(no, on="ticker", how="inner").merge(pd.DataFrame({"ticker":list(res),"y":list(res.values())}), on="ticker", how="inner")
    for c in ["yb","ya","nb","na","line"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d["spr_yes"] = d.ya-d.yb
    d["spr_no"] = d.na-d.nb
    d = d[(d.ya>0)&(d.ya<1)&(d.na>0)&(d.na<1)&(d.yb>=0)&(d.nb>=0)&
          (d.spr_yes>=0)&(d.spr_yes<=0.05+1e-9)&(d.spr_no>=0)&(d.spr_no<=0.05+1e-9)].copy()
    d["date"] = pd.to_datetime(d.slate_date).dt.strftime("%Y-%m-%d")
    d = d[(d.date >= "2026-12-01") & (d.date <= "2026-12-31") &
          ~d.date.str[5:].isin(["11-28","11-29"])].copy()
    # Paired-side Kalshi mid and executable ask inputs. Fair baseline is not
    # synthesized from translated bookmaker columns; all prices are venue quotes.
    d["p_market"] = ((d.yb+d.ya)/2.0 + 1.0-(d.nb+d.na)/2.0)/2.0
    d["market_width"] = ((d.spr_yes+d.spr_no)/2.0).clip(lower=0)
    d["market_logit"] = logit(np.clip(d.p_market, EPS, 1-EPS))
    d["log_abs_line"] = np.log1p(np.abs(d.line.fillna(0)))
    d["fee_ceil"] = fee_ceil(d.p_market)
    d["logit_sq"] = d.market_logit**2
    d["market_type"] = "team"
    d["gid"] = d.gid.astype(str)
    d["yes_ask"] = d.ya
    d["no_ask"] = d.na
    d["yes_edge"] = d.y-d.yes_ask-fee_ceil(d.yes_ask)
    d["no_edge"] = (1-d.y)-d.no_ask-fee_ceil(d.no_ask)
    d["trade_yes"] = d.yes_edge >= d.no_edge
    d["trade_edge"] = np.maximum(d.yes_edge,d.no_edge)
    d["trade_ask"] = np.where(d.trade_yes,d.yes_ask,d.no_ask)
    d["trade_hit"] = np.where(d.trade_yes,d.y,1-d.y)
    d["trade_fee"] = fee_ceil(d.trade_ask)
    d["profit"] = d.trade_hit-d.trade_ask-d.trade_fee
    d["cost"] = d.trade_ask+d.trade_fee
    return d.reset_index(drop=True)


def encode(df, scaler=None, cats=None, medians=None, fit=False):
    xnum = df[NUM_FEATURES].astype(float).replace([np.inf,-np.inf],np.nan)
    med = xnum.median().fillna(0.0) if fit or medians is None else pd.Series(medians).reindex(NUM_FEATURES).fillna(0.0)
    xnum = xnum.fillna(med).to_numpy(np.float32)
    if fit:
        scaler = StandardScaler().fit(xnum)
        cats = {}
        for c in CAT_FEATURES:
            vals = sorted(set(df[c].fillna("unknown").astype(str)) | {"unknown"})
            cats[c] = {v:i for i,v in enumerate(vals)}
    xnum = scaler.transform(xnum).astype(np.float32)
    xcat = []
    for c in CAT_FEATURES:
        mp = cats[c]
        ix = df[c].fillna("unknown").astype(str).map(lambda v:mp.get(v,mp.get("unknown",0))).to_numpy(int)
        mat = np.zeros((len(ix),len(mp)),dtype=np.float32)
        if len(ix): mat[np.arange(len(ix)),ix]=1.0
        xcat.append(mat)
    x = np.column_stack([xnum,*xcat]).astype(np.float32)
    return x, scaler, cats, med.to_dict()


class ResidualNet(nn.Module):
    def __init__(self, n):
        super().__init__()
        self.inp=nn.Linear(n,32)
        self.norm=nn.LayerNorm(32)
        self.h1=nn.Linear(32,32)
        self.h2=nn.Linear(32,32)
        self.drop=nn.Dropout(0.15)
        self.out=nn.Linear(32,1)
        nn.init.zeros_(self.out.weight); nn.init.zeros_(self.out.bias)
    def forward(self,x):
        h=torch.nn.functional.silu(self.norm(self.inp(x)))
        z=self.drop(torch.nn.functional.silu(self.h1(h)))
        h=torch.nn.functional.silu(self.h2(z)+h)
        return self.out(self.drop(h)).squeeze(-1)


def torch_fit_predict(xtr,ytr,offtr,xv,yv,offv,xt,offt,epochs=None,seed=SEED):
    torch.manual_seed(seed); torch.set_num_threads(1)
    model=ResidualNet(xtr.shape[1]); opt=torch.optim.AdamW(model.parameters(),lr=8e-4,weight_decay=2e-3)
    lossf=nn.BCEWithLogitsLoss()
    a=torch.tensor(xtr); b=torch.tensor(ytr,dtype=torch.float32); c=torch.tensor(offtr,dtype=torch.float32)
    loader=DataLoader(TensorDataset(a,b,c),batch_size=16384,shuffle=True,num_workers=0,
                      generator=torch.Generator().manual_seed(seed))
    vx=torch.tensor(xv); vy=torch.tensor(yv,dtype=torch.float32); vo=torch.tensor(offv,dtype=torch.float32)
    best=1e9; best_state=None; best_ep=epochs or 1; stale=0; max_ep=epochs or 20
    for ep in range(1,max_ep+1):
        model.train()
        for xb,yb,ob in loader:
            opt.zero_grad(set_to_none=True); z=model(xb); loss=lossf(z+ob,yb)
            loss.backward(); torch.nn.utils.clip_grad_norm_(model.parameters(),1.0); opt.step()
        if epochs is not None:
            continue
        model.eval()
        with torch.no_grad(): val=float(lossf(model(vx)+vo,vy))
        if val < best-1e-5:
            best=val; best_ep=ep; best_state={k:v.detach().clone() for k,v in model.state_dict().items()}; stale=0
        else:
            stale+=1
            if stale>=6 and epochs is None: break
    if best_state is not None: model.load_state_dict(best_state)
    model.eval()
    with torch.no_grad(): pv=expit(model(torch.tensor(xv)).numpy()+offv); pt=expit(model(torch.tensor(xt)).numpy()+offt)
    return np.clip(pv,EPS,1-EPS),np.clip(pt,EPS,1-EPS),best_ep


def fit_spline(xtr,ytr,offtr,xv,yv,offv,xt):
    sp=SplineTransformer(n_knots=7,degree=3,knots="quantile",include_bias=False)
    btr=sp.fit_transform(xtr[:,0:1])
    bv=sp.transform(xv[:,0:1]); bt=sp.transform(xt[:,0:1])
    # Add modest non-market context, with strict L2 regularization.
    btr=np.column_stack([btr,xtr[:,1:4]])
    bv=np.column_stack([bv,xv[:,1:4]])
    bt=np.column_stack([bt,xt[:,1:4]])
    def objective(beta):
        z=offtr+btr@beta
        return np.mean(np.logaddexp(0,z)-ytr*z)+0.05*np.dot(beta,beta)
    r=minimize(objective,np.zeros(btr.shape[1]),method="L-BFGS-B",options={"maxiter":180,"ftol":1e-8})
    pv=expit(offv+bv@r.x)
    return np.clip(pv,EPS,1-EPS),r.x,sp


def fit_gbdt(xtr,ytr,ptr,xv,yv,pv_base,xt,pt_base,seed):
    # Additive residual target in market-logit space; monotonic increase of the
    # residual correction with market logit preserves a nondecreasing score.
    smooth_y=np.where(ytr>0.5,0.98,0.02)
    target=logit(smooth_y)-logit(np.clip(ptr,EPS,1-EPS))
    mono=[1]+[0]*(xtr.shape[1]-1)
    max_iter=12
    m=HistGradientBoostingRegressor(max_iter=max_iter,learning_rate=0.05,max_leaf_nodes=7,
          min_samples_leaf=300,l2_regularization=8.0,max_bins=63,monotonic_cst=mono,
          early_stopping=False,random_state=seed)
    m.fit(xtr,target)
    offv=logit(np.clip(pv_base,EPS,1-EPS)); offt=logit(np.clip(pt_base,EPS,1-EPS))
    best_loss=np.inf; best_iter=1; best_val=None; best_test=None
    for it,pv_resid in enumerate(m.staged_predict(xv),start=1):
        q=np.clip(expit(offv+pv_resid),EPS,1-EPS)
        ll=float(np.mean(-(yv*np.log(q)+(1-yv)*np.log(1-q))))
        if ll<best_loss:
            best_loss=ll; best_iter=it; best_val=q
    for it,pt_resid in enumerate(m.staged_predict(xt),start=1):
        if it==best_iter:
            best_test=np.clip(expit(offt+pt_resid),EPS,1-EPS)
            break
    return best_val,best_test,best_iter


def logloss(y,p):
    p=np.clip(np.asarray(p,float),EPS,1-EPS); y=np.asarray(y,float)
    return -(y*np.log(p)+(1-y)*np.log(1-p))


def cluster_boot(values,cluster,b=B,seed=SEED,ratio_cost=None):
    v=np.asarray(values,float); cl=np.asarray(cluster).astype(str)
    codes,uniq=pd.factorize(cl,sort=False); k=len(uniq)
    if k<2 or len(v)==0: return {"ci":[None,None],"p":None,"clusters":k}
    vs=np.bincount(codes,weights=v,minlength=k)
    cs=np.bincount(codes,weights=np.ones(len(v)) if ratio_cost is None else np.asarray(ratio_cost,float),minlength=k)
    # Reuse multinomial cluster-bootstrap weights for all contrasts sharing the
    # same ordered cluster vector. Matrix multiplication avoids repeated
    # B-by-cluster index-gather loops while retaining B=2000 resamples.
    key=(len(cl),k,hash(pd.util.hash_pandas_object(pd.Series(cl),index=False).values.tobytes()))
    counts=_BOOT_COUNTS.get(key)
    if counts is None:
        rng=np.random.default_rng(seed)
        counts=rng.multinomial(k,np.full(k,1.0/k),size=b).astype(np.uint16)
        _BOOT_COUNTS[key]=counts
    draws=(counts @ vs)/(counts @ cs).clip(min=1e-12)
    draws=draws[np.isfinite(draws)]
    return {"ci":[float(np.quantile(draws,.025)),float(np.quantile(draws,.975))],
            "p":float(min(1,2*min((np.sum(draws<=0)+1)/(len(draws)+1),(np.sum(draws>=0)+1)/(len(draws)+1)))),
            "clusters":k}


def metric_comparison(y,p,base,gid,date,seed):
    y=np.asarray(y,float); p=np.clip(np.asarray(p,float),EPS,1-EPS); base=np.clip(np.asarray(base,float),EPS,1-EPS)
    db=(p-y)**2-(base-y)**2
    dl=logloss(y,p)-logloss(y,base)
    out={"n":len(y),"brier":float(np.mean((p-y)**2)),"base_brier":float(np.mean((base-y)**2)),
         "d_brier":float(db.mean()),"logloss":float(logloss(y,p).mean()),"base_logloss":float(logloss(y,base).mean()),
         "d_logloss":float(dl.mean()),"gid_clusters":len(pd.unique(gid)),"date_clusters":len(pd.unique(date))}
    for metric,vals in [("brier",db),("logloss",dl)]:
        out[metric+"_gid_boot"]=cluster_boot(vals,gid,seed=seed+11)
        out[metric+"_date_boot"]=cluster_boot(vals,date,seed=seed+29)
        out[metric+"_p_raw"]=max(x["p"] for x in [out[metric+"_gid_boot"],out[metric+"_date_boot"]] if x["p"] is not None) if out[metric+"_gid_boot"]["p"] is not None else None
    return out


def rho_weights(preds,y):
    names=list(preds); errors=np.column_stack([np.asarray(preds[n])-y for n in names])
    corr=np.corrcoef(errors,rowvar=False)
    if len(names)==1: corr=np.array([[1.]])
    corr=np.nan_to_num(corr,nan=0.0)
    penalties=[]
    for i in range(len(names)):
        penalties.append(1+sum(abs(corr[i,j]) for j in range(len(names)) if j!=i))
    raw=1/np.asarray(penalties)
    w=raw/raw.sum()
    return dict(zip(names,w.tolist())),{names[i]:{names[j]:float(corr[i,j]) for j in range(len(names))} for i in range(len(names))}


def chronological_split(train):
    # Split by sorted dates, keeping all game rows of a date together.
    dates=sorted(train.date.unique())
    cut=max(1,int(len(dates)*0.82))
    val_dates=set(dates[cut:])
    tr=train[~train.date.isin(val_dates)]
    va=train[train.date.isin(val_dates)]
    if len(tr)<100 or len(va)<100: raise RuntimeError("insufficient train/temporal-validation rows")
    return tr,va


def fit_models(train,val,test,seed):
    # Categorical maps/scaler are fit on the earlier chronological training slice.
    xtr,sc,cats,med=encode(train,fit=True); xv,_,_,_=encode(val,sc,cats,med); xt,_,_,_=encode(test,sc,cats,med)
    yt=train.y.to_numpy(float); yv=val.y.to_numpy(float); offtr=logit(np.clip(train.p_market.to_numpy(float),EPS,1-EPS)); offv=logit(np.clip(val.p_market.to_numpy(float),EPS,1-EPS)); offt=logit(np.clip(test.p_market.to_numpy(float),EPS,1-EPS))
    ptr=train.p_market.to_numpy(float); pv_base=val.p_market.to_numpy(float); pt_base=test.p_market.to_numpy(float)
    out_val={}; out_test={}; info={}
    note(f"    MLP fit n={len(train):,} val={len(val):,}")
    vnet,tnet,ep=torch_fit_predict(xtr,yt,offtr,xv,yv,offv,xt,offt,seed=seed)
    out_val["resnet_mlp"]=vnet; out_test["resnet_mlp"]=tnet; info["resnet_mlp"]={"best_epoch":ep,"dropout":0.15,"weight_decay":0.002}
    # Select boosting round on the chronological validation tail.
    note("    monotonic GBDT temporal early-stop")
    gval,gtest,git=fit_gbdt(xtr,yt,ptr,xv,yv,pv_base,xt,pt_base,seed+1)
    out_val["mono_gbdt"]=gval
    out_test["mono_gbdt"]=gtest
    info["mono_gbdt"]={"iterations":git,"max_leaf_nodes":7,"min_samples_leaf":300,"l2":8.0,"monotone_market_logit":1}
    note("    spline-logit fit")
    sval,sbeta,spline=fit_spline(xtr,yt,offtr,xv,yv,offv,xt)
    # Refit spline model on all chronological training rows, retaining the
    # training-fitted knot map/scaling; no validation or test labels enter.
    def sp_design(x,sp): return np.column_stack([sp.transform(x[:,0:1]),x[:,1:4]])
    btr=sp_design(xtr,spline)
    def obj(beta): return np.mean(np.logaddexp(0,offtr+btr@beta)-yt*(offtr+btr@beta))+.05*np.dot(beta,beta)
    sr=minimize(obj,sbeta,method="L-BFGS-B",options={"maxiter":180})
    bv=sp_design(xv,spline); bt=sp_design(xt,spline)
    out_val["spline_logit"]=np.clip(expit(offv+bv@sr.x),EPS,1-EPS)
    out_test["spline_logit"]=np.clip(expit(offt+bt@sr.x),EPS,1-EPS)
    info["spline_logit"]={"knots":7,"degree":3,"l2":.05,"converged":bool(sr.success)}
    w,corr=rho_weights(out_val,yv)
    ens_val=sum(w[k]*out_val[k] for k in MODEL_NAMES)
    ens_test=sum(w[k]*out_test[k] for k in MODEL_NAMES)
    return out_val,out_test,ens_val,ens_test,w,corr,info,{"scaler":sc,"cats":cats,"medians":med}


def fit_full_history_for_f3(hist,f3,seed):
    """Select stopping counts on a historical temporal split, then refit all seasons."""
    fit,val=chronological_split(hist)
    # This obtains iteration/epoch choices from a strictly historical split.
    xfit,sc,cats,med=encode(fit,fit=True)
    xval,_,_,_=encode(val,sc,cats,med)
    yfit=fit.y.to_numpy(float); yv=val.y.to_numpy(float)
    off_fit=logit(np.clip(fit.p_market.to_numpy(float),EPS,1-EPS)); offv=logit(np.clip(val.p_market.to_numpy(float),EPS,1-EPS))
    xfv,_,_,_=encode(f3,sc,cats,med)
    off_f3=logit(np.clip(f3.p_market.to_numpy(float),EPS,1-EPS))
    _,_,best_ep=torch_fit_predict(xfit,yfit,off_fit,xval,yv,offv,xval,offv,seed=seed)
    _,_,best_iter=fit_gbdt(xfit,yfit,fit.p_market.to_numpy(float),xval,yv,val.p_market.to_numpy(float),xval,val.p_market.to_numpy(float),seed+1)
    _,beta,spline=fit_spline(xfit,yfit,off_fit,xval,yv,offv,xfv)
    # Refit scaler/category maps and every family on all historical seasons.
    xall,sc_all,cats_all,med_all=encode(hist,fit=True)
    xf3,_,_,_=encode(f3,sc_all,cats_all,med_all)
    yall=hist.y.to_numpy(float); pall=np.clip(hist.p_market.to_numpy(float),EPS,1-EPS)
    oall=logit(pall); of3=logit(np.clip(f3.p_market.to_numpy(float),EPS,1-EPS))
    _,pnet,used_ep=torch_fit_predict(xall,yall,oall,xf3,np.zeros(len(f3)),of3,xf3,of3,epochs=best_ep,seed=seed)
    # Residual GBDT has fixed iterations selected before full-history refit.
    smooth=np.where(yall>.5,.98,.02); target=logit(smooth)-oall
    gm=HistGradientBoostingRegressor(max_iter=best_iter,learning_rate=.05,max_leaf_nodes=7,min_samples_leaf=300,l2_regularization=8.0,
        max_bins=63,monotonic_cst=[1]+[0]*(xall.shape[1]-1),early_stopping=False,random_state=seed+1).fit(xall,target)
    pg=expit(of3+gm.predict(xf3))
    # Refit spline basis coefficients on all eligible historical rows.
    sp=SplineTransformer(n_knots=7,degree=3,knots="quantile",include_bias=False)
    ba=sp.fit_transform(xall[:,0:1]); bf=sp.transform(xf3[:,0:1])
    ba=np.column_stack([ba,xall[:,1:4]]); bf=np.column_stack([bf,xf3[:,1:4]])
    def obj(b):
        z=oall+ba@b
        return np.mean(np.logaddexp(0,z)-yall*z)+.05*np.dot(b,b)
    sr=minimize(obj,np.zeros(ba.shape[1]),method="L-BFGS-B",options={"maxiter":180})
    ps=expit(of3+bf@sr.x)
    info={"mlp_epochs_from_temporal_validation":best_ep,"gbdt_iterations_from_temporal_validation":best_iter,
          "spline_converged":bool(sr.success),"fit_rows_all_historical_seasons":len(hist)}
    return {"resnet_mlp":np.clip(pnet,EPS,1-EPS),"mono_gbdt":np.clip(pg,EPS,1-EPS),"spline_logit":np.clip(ps,EPS,1-EPS)},info


def candidate_prediction(train,val,test,candidate):
    # Offset-regularized one-variable correction; validation is strictly later
    # than the fit slice. Column existence is checked and NaNs imputed train-only.
    med=float(pd.to_numeric(train[candidate],errors="coerce").median())
    a=pd.to_numeric(train[candidate],errors="coerce").fillna(med).to_numpy(float)[:,None]
    b=pd.to_numeric(val[candidate],errors="coerce").fillna(med).to_numpy(float)[:,None]
    c=pd.to_numeric(test[candidate],errors="coerce").fillna(med).to_numpy(float)[:,None]
    scale=float(np.std(a)) or 1.0; a=a/scale; b=b/scale; c=c/scale
    o=logit(np.clip(train.p_market.to_numpy(float),EPS,1-EPS)); ov=logit(np.clip(val.p_market.to_numpy(float),EPS,1-EPS)); ot=logit(np.clip(test.p_market.to_numpy(float),EPS,1-EPS))
    y=train.y.to_numpy(float)
    def fun(beta):
        z=o+a[:,0]*beta[0]
        return np.mean(np.logaddexp(0,z)-y*z)+2.0*beta[0]**2
    r=minimize(fun,np.zeros(1),method="L-BFGS-B")
    return np.clip(expit(ov+b[:,0]*r.x[0]),EPS,1-EPS),np.clip(expit(ot+c[:,0]*r.x[0]),EPS,1-EPS),{"beta":float(r.x[0]),"scale":scale}


def f3_trade_eval(d,pred):
    edge_yes=pred-d.yes_ask.to_numpy(float)-fee_ceil(d.yes_ask)
    edge_no=1-pred-d.no_ask.to_numpy(float)-fee_ceil(d.no_ask)
    choose=edge_yes>=edge_no
    edge=np.maximum(edge_yes,edge_no)
    mask=edge>=0.01
    x=d.loc[mask]
    if not len(x): return {"trades":0,"et_dates":0,"roi":None,"ci_gid":None,"ci_date":None}
    ask=np.where(choose[mask],x.yes_ask.to_numpy(float),x.no_ask.to_numpy(float))
    hit=np.where(choose[mask],x.y.to_numpy(float),1-x.y.to_numpy(float))
    fee=fee_ceil(ask); profit=hit-ask-fee; cost=ask+fee
    gid=cluster_boot(profit,x.gid,seed=SEED+701,ratio_cost=cost)
    date=cluster_boot(profit,x.date,seed=SEED+709,ratio_cost=cost)
    return {"trades":len(x),"et_dates":int(x.date.nunique()),"games":int(x.gid.nunique()),
            "roi":float(profit.sum()/cost.sum()),"ci_gid":gid["ci"],"ci_date":date["ci"],
            "p_raw":max(v["p"] for v in [gid,date] if v["p"] is not None),"edge_threshold":0.01,
            "fee":"ceil(0.07*p*(1-p)*100)/100","price_source":"real Kalshi yes/no asks"}


def bh_holm(records):
    valid=[r for r in records if r.get("p_raw") is not None]
    if not valid: return
    p=np.asarray([r["p_raw"] for r in valid],float); n=len(p); order=np.argsort(p)
    q=np.empty(n); q_sorted=np.minimum.accumulate((p[order]*n/np.arange(1,n+1))[::-1])[::-1]; q[order]=np.clip(q_sorted,0,1)
    h=np.empty(n); run=0.
    for rank,idx in enumerate(order): run=max(run,min(1.,(n-rank)*p[idx])); h[idx]=run
    for i,r in enumerate(valid): r["q_bh_global"]=float(q[i]); r["p_holm_global"]=float(h[i])


def main():
    verify_targets()
    note("FBQ-720: loading derived real-vig historical panel and auditing full F3 coverage")
    hist,hist_audit=read_historical()
    con=duckdb.connect()
    coverage=audit_f3_coverage(con)
    f3=build_f3(con)
    con.close()
    note(f"historical_rows={len(hist):,}; F3 team rows={len(f3):,}; full F3 ET dates={coverage['quote_et_dates']} legs={coverage['quote_unique_tickers']:,}")
    predictions=[]; metrics={}; tests=[]; fold_audit={}; weights_for_f3=None
    for fold,(seasons,test_season) in FOLDS.items():
        note(f"starting {fold} expanding WF")
        train_all=hist[hist.season.isin(seasons)].copy()
        test=hist[hist.season.eq(test_season)].copy()
        if set(train_all.gid)&set(test.gid): raise RuntimeError(f"gid leakage in {fold}")
        train,val=chronological_split(train_all)
        vpred,tpred,ev,et,w,corr,info,_=fit_models(train,val,test,SEED+int(fold[-1]))
        fold_audit[fold]={"train_rows":len(train_all),"temporal_fit_rows":len(train),"temporal_val_rows":len(val),
            "test_rows":len(test),"train_seasons":sorted(seasons),"test_season":test_season,
            "gid_overlap":0,"val_end":val.date.max(),"test_start":test.date.min(),"rho_weights":w,
            "validation_error_corr":corr,"model_info":info}
        model_preds={**tpred,"rho_deweighted_ensemble":et}
        note(f"    {fold} scoring {len(model_preds)} model arms")
        for name,p in model_preds.items():
            m=metric_comparison(test.y.to_numpy(float),p,test.p_market.to_numpy(float),test.gid.to_numpy(),test.date.to_numpy(),SEED+100*int(fold[-1])+len(name))
            metrics[f"{fold}:{name}:vs_real_vig_B1_market_close"]=m
            for metric in ["brier","logloss"]:
                tests.append({"key":f"{fold}:{name}:d_{metric}","p_raw":m[f"{metric}_p_raw"],"fold":fold,"family":name,"metric":metric,"d":m[f"d_{'brier' if metric=='brier' else 'logloss'}"]})
            if name == "rho_deweighted_ensemble":
                predictions.append(pd.DataFrame({"p_model":p,"p_market":test.p_market.to_numpy(float),"outcome":test.y.to_numpy(float),"date":test.date.to_numpy(),"gid":test.gid.to_numpy(),"fold":fold,"model":name,"price_source":"real_vig_close"}))
        # Direct head-to-head comparisons test whether rho weighting improves
        # over each component family, not only over the market baseline.
        for name in MODEL_NAMES:
            hm=metric_comparison(test.y.to_numpy(float),et,tpred[name],test.gid.to_numpy(),test.date.to_numpy(),SEED+300+int(fold[-1])+len(name))
            hkey=f"{fold}:rho_deweighted_ensemble:vs_{name}"
            metrics[hkey]=hm
            for metric in ["brier","logloss"]:
                tests.append({"key":f"{hkey}:d_{metric}","p_raw":hm[f"{metric}_p_raw"],"fold":fold,"family":f"ensemble_vs_{name}","metric":metric,"d":hm[f"d_{metric}"]})
        # Candidate variable screen: fit in early training, assess each WF test.
        for cname in ["c_ask_gap","c_game_breadth","c_market_curvature"]:
            pv,pt,ci=candidate_prediction(train,val,test,cname)
            m=metric_comparison(test.y.to_numpy(float),pt,test.p_market.to_numpy(float),test.gid.to_numpy(),test.date.to_numpy(),SEED+500+int(fold[-1])+len(cname))
            key=f"{fold}:candidate:{cname}"
            metrics[key]={**m,"coefficient":ci["beta"],"features":"single causal candidate; market-logit offset","p_adjustment_pending":True}
            for metric in ["brier","logloss"]:
                tests.append({"key":f"{key}:d_{metric}","p_raw":m[f"{metric}_p_raw"],"fold":fold,"family":f"candidate:{cname}","metric":metric,"d":m[f"d_{metric}"]})
        note(f"completed {fold} OOS metrics")
        if fold=="F2": weights_for_f3=w
    if len(f3):
        # zero-refit final fitting uses all eligible historical real-vig rows;
        # rho weights were estimated on F2's strictly chronological validation.
        full_train,full_val=chronological_split(hist)
        # Temporal val exists only for selecting iterations; F3 is untouched.
        f3pred,info3=fit_full_history_for_f3(hist,f3,SEED+720)
        wf=weights_for_f3 or w3
        p_ens=sum(wf[k]*f3pred[k] for k in MODEL_NAMES)
        m_mid=metric_comparison(f3.y.to_numpy(float),p_ens,f3.p_market.to_numpy(float),f3.gid.to_numpy(),f3.date.to_numpy(),SEED+740)
        metrics["F3:rho_deweighted_ensemble:vs_Kalshi_mid"]={**m_mid,"model_fit":"historical through 2025-26; zero-refit on Dec-2026","rho_weights_from":"F2 temporal validation"}
        for metric in ["brier","logloss"]:
            tests.append({"key":f"F3:ensemble:d_{metric}","p_raw":m_mid[f"{metric}_p_raw"],"fold":"F3","family":"rho_deweighted_ensemble","metric":metric,"d":m_mid[f"d_{metric}"]})
        # Compare probability calibration to the paired-side ask midpoint only
        # as a descriptive quote benchmark, not an ROI claim.
        ask_mid=((f3.yes_ask.to_numpy(float)+(1-f3.no_ask.to_numpy(float)))/2)
        metrics["F3:rho_deweighted_ensemble:vs_Kalshi_ask_implied"]=metric_comparison(f3.y.to_numpy(float),p_ens,ask_mid,f3.gid.to_numpy(),f3.date.to_numpy(),SEED+741)
        f3roi=f3_trade_eval(f3,p_ens)
        metrics["F3:rho_deweighted_ensemble:real_ask_taker_roi"]=f3roi
        if f3roi.get("p_raw") is not None:
            tests.append({"key":"F3:ensemble:taker_roi","p_raw":f3roi["p_raw"],"fold":"F3","family":"rho_deweighted_ensemble","metric":"roi","d":f3roi["roi"]})
        fold_audit["F3"]={"rows":len(f3),"ET_dates":int(f3.date.nunique()),"games":int(f3.gid.nunique()),
            "series":f3.series.value_counts().to_dict(),"full_final_fit_info":info3,"rho_weights":wf,
            "validation_rho_matrix":fold_audit.get("F2",{}).get("validation_error_corr"),
            "rho_validation_source":"F2 chronological validation","DNP_filter":"team-only series; player props excluded"}
        predictions.append(pd.DataFrame({"p_model":p_ens,"p_market":f3.p_market.to_numpy(float),"outcome":f3.y.to_numpy(float),"date":f3.date.to_numpy(),"gid":f3.gid.to_numpy(),"fold":"F3","model":"rho_deweighted_ensemble","price_source":"real_kalshi_mid"}))
    bh_holm(tests)
    for t in tests:
        if t["key"].startswith("F3:ensemble:") and t["key"].endswith(("d_brier","d_logloss")):
            metrics["F3:rho_deweighted_ensemble:vs_Kalshi_mid"][t["metric"]+"_q_bh_global"]=t.get("q_bh_global")
            metrics["F3:rho_deweighted_ensemble:vs_Kalshi_mid"][t["metric"]+"_p_holm_global"]=t.get("p_holm_global")
    # Creative candidate tests carry global adjusted p values in metrics.
    for t in tests:
        if t["family"].startswith("candidate:"):
            metrics[f"{t['fold']}:{t['family']}"][f"{t['metric']}_q_bh_global"]=t.get("q_bh_global")
            metrics[f"{t['fold']}:{t['family']}"][f"{t['metric']}_p_holm_global"]=t.get("p_holm_global")
    hist_both_baselines=False # historical Kalshi mid does not exist in local quote_time_log.
    f3_gate=coverage["coverage_gate_15_dates_23k_legs"]
    roi=metrics.get("F3:rho_deweighted_ensemble:real_ask_taker_roi",{})
    f3_brier=metrics.get("F3:rho_deweighted_ensemble:vs_Kalshi_mid",{})
    model_q=f3_brier.get("brier_q_bh_global")
    roi_ci=roi.get("ci_date") or [None,None]
    pass_edge=bool(hist_both_baselines and f3_gate and model_q is not None and model_q<=.05 and
                   f3_brier.get("d_brier",0)<0 and roi_ci[0] is not None and roi_ci[0]>0)
    verdict="EDGE" if pass_edge else "NO EDGE"
    result={"study_id":"FBQ-720","verdict":verdict,"seed":SEED,"bootstrap_reps":B,
        "data":{"historical":hist_audit,"f3_global_coverage":coverage,"f3_scored_panel":fold_audit.get("F3",{}),
                "historical_dual_baseline_available":hist_both_baselines,
                "historical_baseline_limitation":"No 2023-26 Kalshi mid series; F1/F2 scores are vs real-vig B1_market_close only."},
        "folds":fold_audit,"metrics":metrics,"multiplicity":{"n_formal_tests":len(tests),"method":"global Benjamini-Hochberg and Holm over all registered model/candidate fold-metric tests","tests":tests},
        "guardrails":{"translated_main_fair_used":0,"historical_real_vig_sources":sorted(HIST_SOURCES),
          "F3_real_kalshi_asks_only_for_ROI":True,"exact_taker_fee":"ceil(0.07*p*(1-p)*100)/100",
          "F3_spread_max":0.05,"player_props_excluded_from_F3_to_avoid_DNP":True,"quote_dates_are_ET":True,
          "all_sqlite_opened":False,"maker_roi_claim":False,"synthetic_ask_roi_claim":False},
        "promotion_gate":{"historical_dual_baseline_pass":hist_both_baselines,"F3_coverage_pass":f3_gate,
          "F3_BH_q_le_0.05":bool(model_q is not None and model_q<=.05),"F3_post_fee_ROI_date_CI_lower_gt_zero":bool(roi_ci[0] is not None and roi_ci[0]>0),
          "EDGE":pass_edge}}
    result=safe(result)
    pred=pd.concat(predictions,ignore_index=True) if predictions else pd.DataFrame(columns=["p_model","p_market","outcome","date","gid"])
    # Output requested compact five-column CSV, but keep fold/model tags in JSON
    # metrics metadata; predictions remain a strict per-row audit table.
    pred[["p_model","p_market","outcome","date","gid"]].to_csv(OUT/f"{STEM}_preds.csv",index=False)
    (OUT/f"{STEM}.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    write_report(result)
    note(json.dumps({"verdict":verdict,"hist_rows":hist_audit["rows"],"F1_rows":metrics.get("F1:rho_deweighted_ensemble:vs_real_vig_B1_market_close",{}).get("n"),
        "F2_rows":metrics.get("F2:rho_deweighted_ensemble:vs_real_vig_B1_market_close",{}).get("n"),"F3_rows":len(f3),
        "F3_dates":coverage["quote_et_dates"],"F3_global_coverage":coverage["coverage_gate_15_dates_23k_legs"],"tests":len(tests),"predictions":len(pred)}))


def write_report(r):
    m=r["metrics"]; data=r["data"]; f3=m.get("F3:rho_deweighted_ensemble:vs_Kalshi_mid",{}); roi=m.get("F3:rho_deweighted_ensemble:real_ask_taker_roi",{})
    f1=m.get("F1:rho_deweighted_ensemble:vs_real_vig_B1_market_close",{}); f2=m.get("F2:rho_deweighted_ensemble:vs_real_vig_B1_market_close",{})
    def fmt(x,n=6): return "n/a" if x is None else f"{x:.{n}f}"
    lines=[f"# FBQ-720: Residual-over-market model families with rho-deweighted blending","",
      f"**Verdict: {r['verdict']}**. The pre-registered promotion bar is not met.","",
      "## Design and guardrails","",
      "- Historical panel: `fs_parlay_legs.parquet`, YES-side only, real-vig `consensus_main`, `book_contract`, and `book_game_contract`; `translated_main_fair` was never loaded. F1 trains 2023-24 and tests 2024-25; F2 trains 2023-24..2024-25 and tests 2025-26. Nov 28-29 are excluded; zero gid overlap is asserted.",
      "- Three residual-over-market-logit families: dropout/weight-decayed tabular ResNet MLP; shallow L2 HistGradientBoosting residual model with a monotonic market-logit constraint; L2 spline-logit correction. MLP epochs and GBDT boosting rounds use a chronological tail validation split; spline shrinkage is fixed L2.",
      "- Blend weights are computed solely from temporal-validation pairwise error correlations: inverse (1 + sum absolute pairwise rho), normalized to sum to one. No test outcomes enter weights.",
      "- Global multiplicity correction applies BH and Holm across registered family, candidate-variable, fold, and Brier/log-loss tests.",
      "- F3 is zero-refit on Dec-2026 NCAAB team markets only, avoiding player DNP ambiguity. Quotes are real paired Kalshi yes/no bids/asks, both side spreads <= 5c, and ET slate date is derived from `game_start_utc` in America/New_York. Taker fees are exact ceil fees.",
      "- Maker ROI was not claimed; no maker-priced outcome is presented.","",
      "## Coverage and historical limitation","",
      f"- Historical eligible rows: {data['historical']['rows']:,}; source counts: `{data['historical']['sources']}`; seasons: `{data['historical']['seasons']}`.",
      f"- Full F3 quote log: {data['f3_global_coverage']['quote_unique_tickers']:,} tickers over {data['f3_global_coverage']['quote_et_dates']} ET dates; {data['f3_global_coverage']['settled_quote_tickers']:,} joined finalized tickers over {data['f3_global_coverage']['settled_quote_et_dates']} ET dates; finalized binary results={data['f3_global_coverage']['finalized_binary_results']:,}; gate (15+ joined ET dates, 23k+ joined tickers): **{data['f3_global_coverage']['coverage_gate_15_dates_23k_legs']}**.",
      f"- Scored F3 team panel: {data.get('f3_scored_panel',{}).get('rows',0):,} paired real-ask contracts over {data.get('f3_scored_panel',{}).get('ET_dates',0)} ET dates.",
      "- Historical Kalshi-mid series is unavailable locally; thus F1/F2 comparisons are vs B1_market_close only and cannot certify the requested historical dual baseline.","",
      "## Primary walk-forward results","",
      "Negative dBrier/dLogLoss favors the residual rho blend against the baseline. CIs are 2,000-replicate cluster bootstrap intervals shown separately for game and date.","",
      "| Fold | n | dBrier | gid 95% CI | date 95% CI | dLogLoss | baseline |",
      "|---|---:|---:|---:|---:|---:|---|",
      f"| F1 | {f1.get('n',0):,} | {fmt(f1.get('d_brier'))} | {f1.get('brier_gid_boot',{}).get('ci')} | {f1.get('brier_date_boot',{}).get('ci')} | {fmt(f1.get('d_logloss'))} | real-vig B1_market_close |",
      f"| F2 | {f2.get('n',0):,} | {fmt(f2.get('d_brier'))} | {f2.get('brier_gid_boot',{}).get('ci')} | {f2.get('brier_date_boot',{}).get('ci')} | {fmt(f2.get('d_logloss'))} | real-vig B1_market_close |",
      f"| F3 | {f3.get('n',0):,} | {fmt(f3.get('d_brier'))} | {f3.get('brier_gid_boot',{}).get('ci')} | {f3.get('brier_date_boot',{}).get('ci')} | {fmt(f3.get('d_logloss'))} | Kalshi mid |","",
      "Detailed individual-family/candidate metrics, rho matrices, and multiplicity-adjusted p-values are in the JSON artifact.","",
      "## F3 executable ask check","",
      f"- Real-ask 1c-edge taker selection: n={roi.get('trades',0):,}, {roi.get('et_dates',0)} ET dates, post-fee ROI={fmt(roi.get('roi'),4)}, game-cluster CI={roi.get('ci_gid')}, date-cluster CI={roi.get('ci_date')}.",
      "- ROI uses the selected yes or no ask and `ceil(0.07*p*(1-p)*100)/100`; no synthetic fair-as-ask rows enter.","",
      "## Creative candidate variables","",
      "Three pregame candidates were tested under each fixed WF fold: (real-vig ask-minus-fair) × absolute market logit, log game market breadth, and signed cubic market logit. Each was fitted as a one-variable, L2-regularized residual correction on the temporal training slice; all fold/metric p-values enter global BH and Holm. No candidate is promoted absent multiplicity-adjusted OOS improvement.","",
      "## Counterargument and decision","",
      "Strongest counterargument: models may merely relearn market calibration or exploit season-specific structure, while apparent model gains do not translate to executable edge. The fixed chronological folds, temporal-only rho estimation, both game/date clustered intervals, global multiplicity correction, real-vig close baseline, and real Kalshi ask/fee evaluation directly test this. The requested F1/F2 dual baseline cannot be verified because historical Kalshi mid data is absent.",
      f"**Decision: {r['verdict']}**. Promotion fails closed: historical dual-baseline availability={r['promotion_gate']['historical_dual_baseline_pass']}; full F3 coverage={r['promotion_gate']['F3_coverage_pass']}; F3 ensemble BH q<=0.05={r['promotion_gate']['F3_BH_q_le_0.05']}; positive date-clustered post-fee ROI lower CI={r['promotion_gate']['F3_post_fee_ROI_date_CI_lower_gt_zero']}.","",
      "## Artifacts","",
      f"- Reproducible script: `{STEM}.py`",
      f"- Metrics and audit: `{STEM}.json`",
      f"- Per-row OOS predictions: `{STEM}_preds.csv` (columns: p_model, p_market, outcome, date, gid)",
      f"- Verified five-line finding: `{STEM}_findings.md`",
      "- `MASTER_FINDINGS.md` is git-tracked and was preserved under the no-modification guard.",""]
    (OUT/f"{STEM}.md").write_text("\n".join(lines),encoding="utf-8")
    finding=[f"1. OOS metric: F1 dBrier {fmt(f1.get('d_brier'))} vs real-vig B1; F2 dBrier {fmt(f2.get('d_brier'))}; F3 dBrier {fmt(f3.get('d_brier'))} vs Kalshi mid.",
      f"2. Clustered 95% CI: F1 game/date {f1.get('brier_gid_boot',{}).get('ci')} / {f1.get('brier_date_boot',{}).get('ci')}; F2 game/date {f2.get('brier_gid_boot',{}).get('ci')} / {f2.get('brier_date_boot',{}).get('ci')}.",
      "3. Mechanism: temporal validation error-rho inverse redundancy weights combine a residual ResNet MLP, monotonic GBDT, and spline-logit; no test outcomes determine weights.",
      f"4. Verdict: {r['verdict']}; historical Kalshi-mid baseline unavailable, so strict F1/F2 dual-baseline certification fails closed.",
      f"5. Artifacts: `{STEM}.py`, `{STEM}.json`, `{STEM}.md`, `{STEM}_preds.csv`; F3 joined coverage {data['f3_global_coverage']['settled_quote_tickers']:,} finalized tickers/{data['f3_global_coverage']['settled_quote_et_dates']} ET dates; real asks and exact ceil fees only."]
    (OUT/f"{STEM}_findings.md").write_text("\n".join(finding)+"\n",encoding="utf-8")


if __name__ == "__main__":
    main()
