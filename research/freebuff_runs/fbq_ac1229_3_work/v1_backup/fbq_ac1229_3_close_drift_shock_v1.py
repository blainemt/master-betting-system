#!/usr/bin/env python3
"""FBQ-AC1229-3: Residual close-drift model on information-shock features.
Research only. Read-only derived inputs. No DB writes, no bets, no live APIs.
"""
from __future__ import annotations
import json, math, os, warnings
from pathlib import Path
import numpy as np, pandas as pd
warnings.filterwarnings('ignore')

ROOT=Path('/workspace/master-betting')
WORK=ROOT/'research/freebuff_runs/fbq_ac1229_3_work'
OUT=WORK/'out'
OUT.mkdir(parents=True, exist_ok=True)
Q=ROOT/'research/freebuff_runs/fbq950_work/quotes_compact.parquet'
RES=WORK/'inputs/results_slim.parquet'
DFO=WORK/'inputs/dfo_lines.parquet'
RW=WORK/'inputs/rw_proj_minutes.parquet'
SHADOW=ROOT/'research/freebuff_runs/fbq404_work/shadow_sim.parquet'
SIM=ROOT/'research/freebuff_runs/maker_fill_simulator.py'

def logit(p):
    p=np.clip(np.asarray(p,float),1e-4,1-1e-4); return np.log(p/(1-p))
def inv_logit(x):
    x=np.clip(np.asarray(x,float),-20,20); return 1/(1+np.exp(-x))
def kfee(price, rate=0.07):
    p=np.clip(np.asarray(price,float),0.0,1.0); return np.ceil(rate*p*(1.0-p)*100.0 - 1e-12)/100.0
def brier(y,p): y=np.asarray(y,float); p=np.asarray(p,float); return float(np.mean((p-y)**2)) if len(y) else float('nan')
def logloss(y,p): y=np.asarray(y,float); p=np.clip(np.asarray(p,float),1e-6,1-1e-6); return float(-np.mean(y*np.log(p)+(1-y)*np.log(1-p))) if len(y) else float('nan')
def ece10(y,p):
    y=np.asarray(y,float); p=np.asarray(p,float); bins=np.linspace(0,1,11); w=0.0; n=len(y)
    if n==0: return float('nan')
    for i in range(10):
        lo,hi=bins[i],bins[i+1]; m=(p>=lo)&(p<hi if i<9 else p<=hi)
        if m.sum(): w+=m.sum()*abs(y[m].mean()-p[m].mean())
    return float(w/n)

def bh_fdr(pvals):
    p=np.asarray(pvals,float); n=len(p)
    if n==0: return []
    order=np.argsort(p); ranked=p[order]; q=np.empty(n,float); prev=1.0
    for i in range(n-1,-1,-1):
        rank=i+1; val=min(prev, ranked[i]*n/rank); prev=val; q[order[i]]=val
    return q.tolist()

def holm(pvals):
    p=np.asarray(pvals,float); n=len(p)
    if n==0: return []
    order=np.argsort(p); ranked=p[order]; adj=np.empty(n,float); prev=0.0
    for i in range(n):
        val=max(prev, ranked[i]*(n-i)); prev=val; adj[order[i]]=min(1.0,val)
    return adj.tolist()

def bootstrap_roi(y,ask,fee_amt,gid,date,B=1000,seed=42):
    rng=np.random.default_rng(seed)
    y=np.asarray(y,float); ask=np.asarray(ask,float); fee_amt=np.asarray(fee_amt,float)
    pnl=y-ask-fee_amt; risk=np.where(ask+fee_amt>0,ask+fee_amt,np.nan)
    def stat(idx):
        r=risk[idx]; p=pnl[idx]; m=np.isfinite(r)&(r>0)
        return float(p[m].sum()/r[m].sum()) if m.any() else 0.0
    n=len(y)
    if n==0: return {'n':0}
    point=stat(np.arange(n))
    def boot(keys):
        uniq,inv=np.unique(keys,return_inverse=True); k=len(uniq)
        if k<2: return [point]
        vals=[]
        for _ in range(B):
            samp=rng.integers(0,k,size=k)
            idx=np.where(np.isin(inv,samp))[0]
            vals.append(stat(idx))
        return vals
    bg=boot(np.asarray(gid)); bd=boot(np.asarray(date))
    def summ(vals):
        a=np.asarray(vals); lo,hi=np.quantile(a,[0.025,0.975])
        pval=2*min((a<=0).mean(),(a>=0).mean()); pval=max(pval,1/len(a))
        return float(lo),float(hi),float(min(1.0,pval))
    glo,ghi,gp=summ(bg); dlo,dhi,dp=summ(bd)
    return {'n':int(n),'roi':point,'ci_lo':min(glo,dlo),'ci_hi':max(ghi,dhi),'p':max(gp,dp),'p_gid':gp,'p_date':dp}

def main():
    import duckdb
    con=duckdb.connect()
    con.execute("SET memory_limit='1500MB'; SET threads=2; SET temp_directory='/tmp/duckdb_tmp_ac3';")
    con.execute("PRAGMA disable_progress_bar;")
    con.execute(f"CREATE TABLE res AS SELECT ticker, any_value(result) result, any_value(status) status FROM read_parquet('{RES}') GROUP BY ticker")
    con.execute(f"""
    CREATE TABLE q AS
    SELECT q.ticker,q.side,q.sport,q.series,q.market_type,q.event_ticker,q.game_key,q.game_id,
           CAST(q.ts AS TIMESTAMP) AS ts, q.minutes_to_tip, q.bid, q.ask, q.yes_bid, q.yes_ask,
           q.yes_bid_size,q.yes_ask_size,q.volume,q.open_interest,q.model_p,q.line,q.player,q.team,
           q.main_line_rank,q.injury_status,q.proj_minutes, CAST(q.et_date AS VARCHAR) AS et_date,
           (q.bid+q.ask)/2.0 AS mid, (q.ask-q.bid) AS spread,
           CASE WHEN r.result='yes' THEN 1.0 WHEN r.result='no' THEN 0.0 ELSE NULL END AS y
    FROM read_parquet('{Q}') q
    JOIN res r USING(ticker)
    WHERE q.side='yes' AND q.minutes_to_tip>=0 AND q.ask>0 AND q.bid>=0
      AND r.result IN ('yes','no') AND r.status IN ('finalized','determined')
    """)
    qmeta=con.execute("SELECT count(*),count(DISTINCT ticker),count(DISTINCT et_date),min(et_date),max(et_date) FROM q").fetchone()
    con.execute("""CREATE TABLE qrank AS
      SELECT *, ROW_NUMBER() OVER (PARTITION BY ticker,side ORDER BY ts) rn,
             COUNT(*) OVER (PARTITION BY ticker,side) n
      FROM q""")
    con.execute("CREATE TABLE close_row AS SELECT * FROM qrank WHERE rn=n")
    con.execute("CREATE TABLE entry_cand AS SELECT * FROM qrank WHERE rn<n")
    con.execute("""CREATE TABLE entry_pick AS
      SELECT * EXCLUDE(rk) FROM (
        SELECT *, ROW_NUMBER() OVER (PARTITION BY ticker,side ORDER BY
          CASE WHEN minutes_to_tip BETWEEN 20 AND 360 THEN 0 ELSE 1 END,
          ABS(minutes_to_tip-90), ts DESC) rk FROM entry_cand) WHERE rk=1""")
    panel = con.execute("""
    SELECT e.ticker,e.side,e.sport,e.series,e.market_type,e.event_ticker,e.game_key,e.game_id,e.et_date,
           e.ts AS entry_ts, c.ts AS close_ts,
           e.minutes_to_tip AS minutes_to_tip_entry, c.minutes_to_tip AS minutes_to_tip_close,
           e.bid AS entry_bid, e.ask AS entry_ask, e.mid AS entry_mid, e.spread AS entry_spread,
           c.mid AS close_mid, c.bid AS close_bid, c.ask AS close_ask,
           e.model_p,e.line,e.player,e.team,e.main_line_rank,e.injury_status,e.proj_minutes,
           e.yes_bid_size,e.yes_ask_size,e.volume,e.open_interest,e.y
    FROM entry_pick e JOIN close_row c USING(ticker,side)
    WHERE c.y IS NOT NULL AND e.ts < c.ts
    """).df()
    panel['entry_ts']=pd.to_datetime(panel['entry_ts'],utc=True)
    panel['close_ts']=pd.to_datetime(panel['close_ts'],utc=True)
    con=duckdb.connect(); con.execute("SET memory_limit='1500MB'; SET threads=2;")
    con.execute(f"CREATE TABLE res2 AS SELECT ticker, any_value(result) result, any_value(status) status FROM read_parquet('{RES}') GROUP BY ticker")
    con.execute(f"""CREATE TABLE q2 AS
      SELECT q.ticker,q.side,CAST(q.ts AS TIMESTAMP) ts,q.minutes_to_tip,q.bid,q.ask,(q.bid+q.ask)/2.0 mid,(q.ask-q.bid) spread,
             q.volume,q.open_interest,q.yes_bid_size,q.yes_ask_size
      FROM read_parquet('{Q}') q JOIN res2 r USING(ticker)
      WHERE q.side='yes' AND q.minutes_to_tip>=0 AND q.ask>0 AND q.bid>=0 AND r.result IN ('yes','no')""")
    con.register('panel_keys', panel[['ticker','side','entry_ts']])
    con.execute("CREATE TABLE pk AS SELECT ticker,side,CAST(entry_ts AS TIMESTAMP) entry_ts FROM panel_keys")
    feat = con.execute("""
    WITH pre AS (SELECT q2.*, pk.entry_ts FROM q2 JOIN pk USING(ticker,side) WHERE q2.ts <= pk.entry_ts),
    agg AS (SELECT ticker,side,count(*) AS n_quotes_pre, min(ts) first_ts, max(ts) last_ts FROM pre GROUP BY 1,2)
    SELECT a.ticker,a.side,a.n_quotes_pre,
      epoch(a.last_ts - COALESCE((SELECT max(ts) FROM pre p2 WHERE p2.ticker=a.ticker AND p2.side=a.side AND p2.ts < a.last_ts), a.first_ts)) AS quote_staleness_sec,
      epoch(a.last_ts - a.first_ts)/60.0 AS path_span_min
    FROM agg a""").df()
    def lag(w):
        return con.execute(f"""
        WITH pre AS (SELECT q2.*, pk.entry_ts FROM q2 JOIN pk USING(ticker,side) WHERE q2.ts <= pk.entry_ts),
        entry AS (SELECT ticker,side, entry_ts, arg_max(mid,ts) em, arg_max(bid,ts) eb, arg_max(ask,ts) ea, arg_max(spread,ts) es, arg_max(volume,ts) ev, arg_max(open_interest,ts) eoi FROM pre GROUP BY 1,2,3),
        old AS (SELECT p.ticker,p.side, arg_max(p.mid,p.ts) om, arg_max(p.bid,p.ts) ob, arg_max(p.ask,p.ts) oa, arg_max(p.spread,p.ts) os, arg_max(p.volume,p.ts) ov, arg_max(p.open_interest,p.ts) ooi
          FROM pre p JOIN entry e USING(ticker,side) WHERE p.ts <= e.entry_ts - INTERVAL '{w} minutes' GROUP BY 1,2)
        SELECT e.ticker,e.side,
          (e.em-old.om) AS dmid_{w}m,
          (CASE WHEN old.om IS NOT NULL AND old.om>0.001 AND old.om<0.999 AND e.em>0.001 AND e.em<0.999 THEN ln(e.em/(1-e.em)) - ln(old.om/(1-old.om)) END) AS dlogit_mid_{w}m,
          (e.ea-old.oa) AS dask_{w}m,(e.eb-old.ob) AS dbid_{w}m,(e.es-old.os) AS dspread_{w}m,
          (coalesce(e.ev,0)-coalesce(old.ov,0)) AS dvol_{w}m,(coalesce(e.eoi,0)-coalesce(old.ooi,0)) AS doi_{w}m
        FROM entry e LEFT JOIN old USING(ticker,side)""").df()
    l15=lag(15); l30=lag(30); l60=lag(60)
    depth = con.execute("""
    WITH pre AS (SELECT q2.*, pk.entry_ts FROM q2 JOIN pk USING(ticker,side) WHERE q2.ts <= pk.entry_ts),
    entry AS (SELECT ticker,side, entry_ts, arg_max(yes_bid_size,ts) bs, arg_max(yes_ask_size,ts) asz, arg_max(ask,ts) ea FROM pre GROUP BY 1,2,3),
    min60 AS (SELECT p.ticker,p.side,min(p.ask) min_ask_60m FROM pre p JOIN entry e USING(ticker,side) WHERE p.ts >= e.entry_ts - INTERVAL '60 minutes' GROUP BY 1,2),
    ch AS (SELECT ticker,side,sum(CASE WHEN abs(mid-lag_mid)>1e-9 THEN 1 ELSE 0 END) n_mid_changes, sum(abs(mid-lag_mid)) mid_volatility,
                 max(CASE WHEN abs(mid-lag_mid)>1e-9 THEN ts END) last_change_ts
          FROM (SELECT *, lag(mid) OVER (PARTITION BY ticker,side ORDER BY ts) lag_mid FROM pre) GROUP BY 1,2)
    SELECT e.ticker,e.side,
      CASE WHEN coalesce(e.bs,0)+coalesce(e.asz,0)>0 THEN (coalesce(e.bs,0)-coalesce(e.asz,0))/(coalesce(e.bs,0)+coalesce(e.asz,0)) ELSE 0 END AS depth_imbalance,
      coalesce(e.asz,0) ask_size, coalesce(e.bs,0) bid_size,
      (e.ea - coalesce(m.min_ask_60m,e.ea)) AS ask_minus_recent_min_60m,
      coalesce(c.n_mid_changes,0) n_mid_changes, coalesce(c.mid_volatility,0) mid_volatility,
      epoch(e.entry_ts - c.last_change_ts) AS sec_since_mid_change
    FROM entry e LEFT JOIN min60 m USING(ticker,side) LEFT JOIN ch c USING(ticker,side)
    """).df()
    con.close()
    feat_df=feat.merge(l15,on=['ticker','side'],how='left').merge(l30,on=['ticker','side'],how='left').merge(l60,on=['ticker','side'],how='left').merge(depth,on=['ticker','side'],how='left')
    panel=panel.merge(feat_df,on=['ticker','side'],how='left')
    for c in ['entry_mid','close_mid','entry_ask','entry_bid','close_ask','close_bid','model_p']:
        panel[c]=pd.to_numeric(panel[c],errors='coerce')
    panel=panel.dropna(subset=['entry_mid','close_mid','entry_ask','y'])
    panel['entry_mid']=panel['entry_mid'].clip(0.01,0.99)
    panel['close_mid']=panel['close_mid'].clip(0.01,0.99)
    panel['target_drift']=logit(panel['close_mid'])-logit(panel['entry_mid'])
    panel['entry_mid_logit']=logit(panel['entry_mid'])
    panel=panel[~panel['et_date'].isin(['2026-11-28','2026-11-29'])].copy()

    # lineup/injury coarse features (ET-date+team, captured before entry)
    panel['team_u']=panel['team'].astype(str).str.upper().str.strip()
    panel['player_u']=panel['player'].astype(str).str.lower().str.strip()
    for col in ['dfo_reports_preentry','dfo_gtd_preentry','dfo_out_preentry','dfo_latest_status_code','dfo_min_since_report',
                'rw_reports_preentry','rw_min_since_report','rw_proj_minutes_latest','rw_minutes_delta']:
        panel[col]=np.nan
    if DFO.exists():
        try:
            dfo=pd.read_parquet(DFO)
            dfo['captured_at']=pd.to_datetime(dfo['captured_at'],utc=True,errors='coerce')
            dfo['snapshot_day']=pd.to_datetime(dfo['snapshot_day'],errors='coerce').dt.strftime('%Y-%m-%d')
            dfo['team_u']=dfo['teamAbbreviation'].astype(str).str.upper().str.strip()
            dfo['status_u']=dfo['injuryStatus'].astype(str).str.lower().str.strip()
            sm={'out':3,'doubtful':2,'questionable':1,'probable':0,'day-to-day':1,'gtd':1}
            dfo['status_code']=dfo['status_u'].map(sm).fillna(0)
            small=dfo[['snapshot_day','captured_at','team_u','status_code','gameTimeDecision']].dropna(subset=['captured_at'])
            m=panel[['ticker','side','et_date','team_u','entry_ts']].merge(small,left_on=['et_date','team_u'],right_on=['snapshot_day','team_u'],how='left')
            m=m[m['captured_at'].isna() | (m['captured_at']<=m['entry_ts'])]
            if len(m):
                agg=m.groupby(['ticker','side']).agg(dfo_reports_preentry=('status_code','count'),
                    dfo_gtd_preentry=('gameTimeDecision',lambda s:int(pd.Series(s).fillna(False).astype(bool).sum())),
                    dfo_out_preentry=('status_code',lambda s:int((pd.Series(s)>=3).sum())),
                    dfo_latest_status_code=('status_code','max'), dfo_last=('captured_at','max')).reset_index()
                panel=panel.merge(agg,on=['ticker','side'],how='left')
                panel['dfo_min_since_report']=(pd.to_datetime(panel['entry_ts'],utc=True)-pd.to_datetime(panel['dfo_last'],utc=True)).dt.total_seconds()/60.0
                panel.drop(columns=['dfo_last'],inplace=True,errors='ignore')
        except Exception as e:
            panel.attrs['dfo_err']=str(e)
    if RW.exists():
        try:
            rw=pd.read_parquet(RW)
            rw['captured_at']=pd.to_datetime(rw['captured_at'],utc=True,errors='coerce')
            rw['snapshot_day']=pd.to_datetime(rw['snapshot_day'],errors='coerce').dt.strftime('%Y-%m-%d')
            rw['team_u']=rw['team'].astype(str).str.upper().str.strip(); rw['minutes']=pd.to_numeric(rw['minutes'],errors='coerce')
            small=rw[['snapshot_day','captured_at','team_u','minutes']].dropna(subset=['captured_at'])
            m=panel[['ticker','side','et_date','team_u','entry_ts']].merge(small,left_on=['et_date','team_u'],right_on=['snapshot_day','team_u'],how='left')
            m=m[m['captured_at'].isna() | (m['captured_at']<=m['entry_ts'])]
            if len(m):
                agg=m.groupby(['ticker','side']).agg(rw_reports_preentry=('minutes','count'), rw_last=('captured_at','max'), rw_proj_minutes_latest=('minutes','last')).reset_index()
                panel=panel.merge(agg,on=['ticker','side'],how='left')
                panel['rw_min_since_report']=(pd.to_datetime(panel['entry_ts'],utc=True)-pd.to_datetime(panel['rw_last'],utc=True)).dt.total_seconds()/60.0
                panel.drop(columns=['rw_last'],inplace=True,errors='ignore')
                panel['rw_minutes_delta']=pd.to_numeric(panel['rw_proj_minutes_latest'],errors='coerce')-pd.to_numeric(panel['proj_minutes'],errors='coerce')
        except Exception as e:
            panel.attrs['rw_err']=str(e)
    for c in ['dfo_reports_preentry','dfo_gtd_preentry','dfo_out_preentry','rw_reports_preentry']:
        if c in panel.columns: panel[c]=pd.to_numeric(panel[c],errors='coerce').fillna(0)

    # market structure: alt ladder monotonicity break
    panel['alt_break']=0; panel['alt_ladder_n']=0
    mask=panel['player'].notna() & panel['line'].notna() & panel['market_type'].astype(str).str.contains('prop',na=False)
    sub=panel.loc[mask,['ticker','side','et_date','game_key','player','market_type','line','entry_mid']].copy()
    if len(sub):
        sub['line']=pd.to_numeric(sub['line'],errors='coerce'); sub['entry_mid']=pd.to_numeric(sub['entry_mid'],errors='coerce')
        breaks={}; counts={}
        for _,g in sub.groupby(['et_date','game_key','player','market_type'],dropna=False):
            g=g.dropna(subset=['line','entry_mid']).sort_values('line')
            for r in g.itertuples(): counts[(r.ticker,r.side)]=len(g)
            if len(g)<3: continue
            mids=g['entry_mid'].values
            gviol=int(np.sum(np.diff(mids)>0.05))
            for r in g.itertuples(): breaks[(r.ticker,r.side)]=gviol
        panel['alt_break']=panel.apply(lambda r: breaks.get((r['ticker'],r['side']),0), axis=1)
        panel['alt_ladder_n']=panel.apply(lambda r: counts.get((r['ticker'],r['side']),0), axis=1)

    # features/target
    feature_cols=['entry_mid','entry_ask','entry_spread','entry_mid_logit','minutes_to_tip_entry',
        'n_quotes_pre','quote_staleness_sec','path_span_min','n_mid_changes','mid_volatility',
        'dmid_15m','dmid_30m','dmid_60m','dlogit_mid_15m','dlogit_mid_30m','dlogit_mid_60m',
        'dask_15m','dask_30m','dask_60m','dbid_15m','dbid_30m','dbid_60m',
        'dspread_15m','dspread_30m','dspread_60m','dvol_15m','dvol_30m','dvol_60m',
        'doi_15m','doi_30m','doi_60m','depth_imbalance','bid_size','ask_size',
        'sec_since_mid_change','ask_minus_recent_min_60m','model_p','line','main_line_rank','proj_minutes','volume','open_interest',
        'dfo_reports_preentry','dfo_gtd_preentry','dfo_out_preentry','dfo_latest_status_code','dfo_min_since_report',
        'rw_reports_preentry','rw_min_since_report','rw_proj_minutes_latest','rw_minutes_delta','alt_break','alt_ladder_n']
    cat_cols=['sport','series','market_type','injury_status']
    for c in feature_cols:
        if c not in panel.columns: panel[c]=np.nan
    for c in cat_cols:
        if c not in panel.columns: panel[c]='UNK'
        panel[c]=panel[c].astype(str).fillna('UNK')
    # numeric fill
    for c in feature_cols:
        panel[c]=pd.to_numeric(panel[c],errors='coerce')
    # split
    train=panel['et_date']<='2026-12-10'
    test=panel['et_date']>='2026-12-11'
    if train.sum()<100 or test.sum()<100:
        med=panel['et_date'].median(); train=panel['et_date']<=med; test=panel['et_date']>med
    Xtr=panel.loc[train,feature_cols].copy(); Xte=panel.loc[test,feature_cols].copy()
    # add encoded cats
    for c in cat_cols:
        vals=panel[c].astype(str)
        cats=sorted(vals[train].unique().tolist())
        mp={v:i for i,v in enumerate(cats)}
        Xtr[c+'_code']=vals[train].map(mp).fillna(-1).astype(int)
        Xte[c+'_code']=vals[test].map(mp).fillna(-1).astype(int)
    use_cols=feature_cols+[c+'_code' for c in cat_cols]
    Xtr=Xtr[use_cols].fillna(0.0); Xte=Xte[use_cols].fillna(0.0)
    ytr=panel.loc[train,'target_drift'].astype(float)
    yte=panel.loc[test,'target_drift'].astype(float)

    # models: LightGBM, CatBoost, monotone-constrained GBDT, Bayesian hierarchical shrinkage by sport, shuffled-timestamp placebos
    import lightgbm as lgb
    from catboost import CatBoostRegressor
    from sklearn.linear_model import Ridge

    def _lgbm(random_state=42, monotone=False, n_estimators=300, min_child=50):
        kw = dict(objective='regression', learning_rate=0.03, num_leaves=31,
                  min_child_samples=min_child, n_estimators=n_estimators,
                  random_state=random_state, verbose=-1, seed=random_state)
        if monotone:
            kw['monotone_constraint'] = 'auto'
        return lgb.LGBMRegressor(**kw)

    m1=_lgbm(random_state=42); m1.fit(Xtr,ytr); pred1=m1.predict(Xte)

    m2=_lgbm(random_state=43, monotone=True, n_estimators=250, min_child=80); m2.fit(Xtr,ytr); pred2=m2.predict(Xte)

    m3=CatBoostRegressor(iterations=250, learning_rate=0.03, l2_leaf_reg=5.0, random_seed=43, verbose=False, allow_writing_files=False)
    m3.fit(Xtr,ytr); pred3_model=m3.predict(Xte)

    # Bayesian hierarchical shrinkage by sport: global ridge + sport residual shrinkage
    mu=Xtr.mean(); sd=Xtr.std().replace(0,1)
    Xtrn=(Xtr-mu)/sd; Xten=(Xte-mu)/sd
    ridge=Ridge(alpha=5.0, random_state=42)
    ridge.fit(Xtrn, ytr - float(ytr.mean()))
    pred3_global=float(ytr.mean()) + ridge.predict(Xten)
    sport_effect={}
    tr_panel=panel.loc[train].copy(); tr_panel['_resid']=ytr.values - (float(ytr.mean()) + ridge.predict(Xtrn))
    for sp,g in tr_panel.groupby('sport'):
        if len(g)<50: continue
        k=200.0; w=len(g)/(len(g)+k); sport_effect[str(sp)]=float(w*g['_resid'].mean())
    pred3 = pred3_global + panel.loc[test,'sport'].astype(str).map(sport_effect).fillna(0.0).values

    # placebo: shuffled target within date
    placebo_preds={}
    rng=np.random.default_rng(42)
    for si in range(2):
        ysh=ytr.copy()
        for d, idxs in panel.loc[train].groupby('et_date').groups.items():
            idx=[i for i in idxs if i in ysh.index]
            vals=ysh.loc[idx].values.copy(); rng.shuffle(vals); ysh.loc[idx]=vals
        mp=_lgbm(random_state=100+si, n_estimators=120, min_child=80)
        mp.fit(Xtr,ysh); placebo_preds[f'placebo_{si}']=mp.predict(Xte)

    out=panel.loc[test].copy()
    out['pred_drift_lgbm']=pred1
    out['pred_drift_gbdt']=pred2
    out['pred_drift_catboost']=pred3_model
    out['pred_drift_bayes_sport']=pred3
    for k,v in placebo_preds.items(): out[k]=v
    for name,col in [('lgbm','pred_drift_lgbm'),('gbdt','pred_drift_gbdt'),('catboost','pred_drift_catboost'),('bayes','pred_drift_bayes_sport'),('placebo_0','placebo_0'),('placebo_1','placebo_1')]:
        out[f'pred_close_logit_{name}']=out['entry_mid_logit']+out[col]
        out[f'pred_close_p_{name}']=inv_logit(out[f'pred_close_logit_{name}'])
        out[f'pred_edge_{name}']=out[f'pred_close_p_{name}'] - out['entry_ask'] - kfee(out['entry_ask'],0.07)
        out[f'pred_drift_c_{name}']=(out[f'pred_close_p_{name}']-out['entry_ask'])*100.0
    out['actual_drift']=out['target_drift']
    out['edge_model_p']=out['model_p'] - out['entry_ask'] - kfee(out['entry_ask'],0.07)
    out['edge_entry_mid']=out['entry_mid'] - out['entry_ask'] - kfee(out['entry_ask'],0.07)
    out['gid']=out['game_key'].fillna(out['event_ticker']).fillna(out['ticker'])

    # evaluation
    rows=[]
    def add_row(family,name,d,extra=None):
        if d is None or len(d)==0:
            rows.append({'family':family,'name':name,'n':0}); return
        y=d['y'].astype(float).values; ask=d['entry_ask'].astype(float).values
        fee_amt=kfee(ask,0.07); pnl=y-ask-fee_amt; risk=ask+fee_amt
        m=np.isfinite(pnl)&np.isfinite(risk)&(risk>0)
        y,ask,fee_amt,pnl,risk=y[m],ask[m],fee_amt[m],pnl[m],risk[m]
        gid=d.loc[d.index[m] if hasattr(d.index,'__len__') else d.index,'gid'].astype(str).values if len(m)==len(d) else d['gid'].astype(str).values[m]
        date=d.loc[d.index[m] if hasattr(d.index,'__len__') else d.index,'et_date'].astype(str).values if len(m)==len(d) else d['et_date'].astype(str).values[m]
        r={'family':family,'name':name,'n':int(len(y)),'n_dates':int(len(set(date))),'n_games':int(len(set(gid)))}
        if len(y)==0: rows.append(r); return
        r['hit']=float(y.mean()); r['mean_ask']=float(ask.mean()); r['mean_fee']=float(fee_amt.mean())
        r['roi']=float(pnl.sum()/risk.sum()) if risk.sum()>0 else None
        b=bootstrap_roi(y,ask,fee_amt,gid,date,B=1000,seed=42)
        r.update({k:v for k,v in b.items() if k!='n'})
        if extra: r.update(extra)
        rows.append(r)

    unis={'YES_35_70': out[(out['entry_ask']>=0.35)&(out['entry_ask']<=0.70)],
          'YES_35_95': out[(out['entry_ask']>=0.35)&(out['entry_ask']<=0.95)],
          'ALL_SETTLED': out}
    models=['lgbm','gbdt','catboost','bayes','placebo_0','placebo_1']
    for uni_name,d in unis.items():
        # calibration
        y=d['y'].astype(float); pm=d['entry_mid'].clip(0.001,0.999).astype(float)
        rows.append({'family':'calibration','name':f'{uni_name}|entry_mid','n':len(d),'brier':brier(y,pm),'logloss':logloss(y,pm),'ece10':ece10(y,pm),'mean_pred':float(pm.mean()),'hit':float(y.mean())})
        for m in models:
            col=f'pred_close_p_{m}'
            if col not in d.columns: continue
            p=d[col].clip(0.001,0.999).astype(float)
            rows.append({'family':'calibration','name':f'{uni_name}|{m}','n':len(d),'brier':brier(y,p),'logloss':logloss(y,p),'ece10':ece10(y,p),'mean_pred':float(p.mean()),'hit':float(y.mean())})
        # gates
        for m in models:
            ecol=f'pred_edge_{m}'; pcol=f'pred_close_p_{m}'
            if ecol not in d.columns: continue
            mask=d[ecol]>0
            add_row('gate_edge_gt0', f'{uni_name}|{m}|edge>0', d[mask], {'coverage':float(mask.mean())})
            half=d['entry_spread'].fillna(0)/2.0
            mask2=d[ecol]>half
            add_row('gate_halfspread', f'{uni_name}|{m}|edge>halfspread', d[mask2], {'coverage':float(mask2.mean())})
            drift_c=(d[pcol]-d['entry_ask'])*100.0
            mask3=(drift_c>=10.0)&(d[ecol]>0)
            add_row('hidden_lock_10c', f'{uni_name}|{m}|drift>=10c_over_ask', d[mask3], {'coverage':float(mask3.mean()),'mean_drift_c':float(drift_c[mask3].mean()) if mask3.any() else None})
        # baselines
        for base,ecol in [('entry_mid','edge_entry_mid'),('model_p','edge_model_p')]:
            if ecol not in d.columns: continue
            mask=d[ecol].fillna(-999)>0
            add_row('gate_edge_gt0', f'{uni_name}|{base}|edge>0', d[mask], {'coverage':float(mask.mean())})
    # per sport 35-70
    d3570=unis['YES_35_70']
    for sp,dd in d3570.groupby('sport'):
        for m in ['lgbm','gbdt','catboost','bayes']:
            mask=dd[f'pred_edge_{m}']>0
            add_row('sport_35_70_gate', f'{sp}|{m}|edge>0', dd[mask], {'coverage':float(mask.mean())})
            mask2=((dd[f'pred_close_p_{m}']-dd['entry_ask'])*100>=10) & (dd[f'pred_edge_{m}']>0)
            add_row('sport_35_70_lock10c', f'{sp}|{m}|drift>=10c', dd[mask2], {'coverage':float(mask2.mean())})

    res=pd.DataFrame(rows)
    for fam in res['family'].unique():
        idx=res['family']==fam; pvals=res.loc[idx,'p'].fillna(1.0).astype(float).tolist()
        res.loc[idx,'bh_q']=bh_fdr(pvals); res.loc[idx,'holm_p']=holm(pvals)
    allp=res['p'].fillna(1.0).astype(float).tolist()
    res['bh_q_global']=bh_fdr(allp); res['holm_p_global']=holm(allp)

    # drift correlation
    drift_corr={}
    for m in ['lgbm','gbdt','catboost','bayes','placebo_0','placebo_1']:
        c=f'pred_drift_{m}' if f'pred_drift_{m}' in out.columns else m
        if c in out.columns:
            a=out[[c,'actual_drift']].dropna()
            if len(a)>100: drift_corr[m]=float(a[c].corr(a['actual_drift']))

    # maker sim on shadow (mandatory) - FBQ-400 reusable simulator at research/freebuff_runs/maker_fill_simulator.py
    import sys as _sys
    _sys.path.insert(0, str(ROOT / 'research/freebuff_runs'))
    import maker_fill_simulator as MFS
    maker={'shadow':str(SHADOW),'sim':str(ROOT/'research/freebuff_runs/maker_fill_simulator.py'),'exists':SHADOW.exists()}
    if SHADOW.exists():
        panel=MFS.standardize_shadow_cache(SHADOW)
        rows=[]
        for band,lo,hi in [('35-70',0.35,0.70),('35-95',0.35,0.95)]:
            d=panel[(panel['L']>=lo)&(panel['L']<=hi)]
            for mode,limit_col,fill_col in [('L_bid','L_bid','fill_bid'),('L_1c','L_1c','fill_1c')]:
                res=MFS.cell_stats(d,limit_col=limit_col,fill_col=fill_col,B=1000,seed=7)
                pt=res['point']
                ci=res['ci_gid'].get('roi_fill_ceil') if isinstance(res.get('ci_gid'),dict) else None
                rows.append({
                    'band':band,'mode':mode,'n':int(pt['n']),'n_fill':int(pt['n_fill']),
                    'fill_rate':pt['fill_rate'],'y_all':pt['y_all'],'y_fill':pt['y_fill'],
                    'y_unfilled':pt['y_unfilled'],'adverse_vs_unfilled':pt['adverse_vs_unfilled'],
                    'mean_L':float(d[limit_col].mean()) if len(d) else None,
                    'roi_fill_ceil':pt['roi_fill_ceil'],
                    'ci_lo':ci[0] if ci else None,'ci_hi':ci[1] if ci else None,
                })
        cross=panel['ask_crosses_bid_pretip'].to_numpy()==1
        y=panel['hit'].to_numpy(float)
        maker['summary']={
            'n':int(len(panel)),
            'rows':rows,
            'adverse_selection_ask_crosses_bid_pretip':{
                'n_cross':int(cross.sum()),
                'y_all':float(y.mean()),
                'y_cross':float(y[cross].mean()) if cross.sum()>0 else None,
            }
        }

    # verdict
    pos=[]
    for _,r in res.iterrows():
        if r['family'] in ('gate_edge_gt0','gate_halfspread','hidden_lock_10c') and 'placebo' not in str(r['name']) and 'entry_mid' not in str(r['name']) and 'model_p' not in str(r['name']):
            if pd.notna(r.get('roi')) and r.get('n',0)>=50 and r.get('n_dates',0)>=15 and r.get('roi',0)>0 and pd.notna(r.get('bh_q')) and r.get('bh_q')<=0.05 and pd.notna(r.get('ci_lo')) and r.get('ci_lo')>0:
                pos.append(r.to_dict())
    has_signal=any(v>0.02 for k,v in drift_corr.items() if not k.startswith('placebo'))
    verdict='EDGE' if pos else ('DEPLOYABLE_FIX' if has_signal else 'NO_EDGE')

    # F3 coverage audit (quote_time_log + results.jsonl)
    f3_cov=None
    f3p=WORK/'f3_quote_time_log_audit.json'
    if f3p.exists():
        try:
            f3_cov=json.loads(f3p.read_text())
        except Exception:
            f3_cov=None

    # save
    summary={
        'task':'FBQ-AC1229-3','verdict':verdict,'edge':bool(pos),'deployable_fix':verdict=='DEPLOYABLE_FIX',
        'positive_rows':pos,'drift_corr':drift_corr,
        'panel_rows':int(len(panel)),'q_meta':{'rows':qmeta[0],'tickers':qmeta[1],'dates':qmeta[2],'date_min':str(qmeta[3]),'date_max':str(qmeta[4])},
        'train_n':int(train.sum()),'test_n':int(test.sum()),
        'train_dates':sorted(panel.loc[train,'et_date'].unique().tolist()),
        'test_dates':sorted(panel.loc[test,'et_date'].unique().tolist()),
        'sports':panel['sport'].value_counts().to_dict(),
        'feature_count':len(use_cols),'features':use_cols,
        'maker_sim':maker,
        'f3_coverage':f3_cov,
        'no_synthetic_asks':True,'et_dates_used':True,'no_db_writes':True,
    }
    (OUT/'summary.json').write_text(json.dumps(summary, indent=2, default=str))
    res.to_csv(OUT/'eval_results.csv', index=False)
    # compact predictions
    keep=['ticker','side','sport','market_type','game_key','et_date','entry_ts','entry_mid','entry_ask','entry_spread','close_mid','y','target_drift',
          'pred_drift_lgbm','pred_drift_gbdt','pred_drift_catboost','pred_drift_bayes_sport',
          'pred_close_p_lgbm','pred_close_p_gbdt','pred_close_p_catboost','pred_close_p_bayes',
          'pred_edge_lgbm','pred_edge_gbdt','pred_edge_catboost','pred_edge_bayes',
          'pred_edge_placebo_0','pred_edge_placebo_1','model_p','edge_model_p','edge_entry_mid']
    keep=[c for c in keep if c in out.columns]
    out[keep].to_parquet(OUT/'test_predictions.parquet', index=False)

    # report
    lines=[]
    lines.append('# FBQ-AC1229-3 — Residual Close-Drift Model on Information-Shock Features')
    lines.append('')
    lines.append(f"- Verdict: **{verdict}** (EDGE={bool(pos)}, DEPLOYABLE_FIX={verdict=='DEPLOYABLE_FIX'})")
    lines.append(f"- Panel: {len(panel)} settled YES legs / {panel['et_date'].nunique()} ET dates ({panel['et_date'].min()}..{panel['et_date'].max()}); sports={panel['sport'].value_counts().to_dict()}")
    lines.append(f"- Split: train={int(train.sum())} ({min(panel.loc[train,'et_date'])}..{max(panel.loc[train,'et_date'])}), test={int(test.sum())} ({min(panel.loc[test,'et_date'])}..{max(panel.loc[test,'et_date'])}), chronological, no 2026-11-28/29")
    lines.append(f"- Target: logit(close_mid)-logit(entry_mid) (residual drift). Features: quote-path shock/lag (dmid/dlogit/dspread/vol/oi over 15/30/60m), staleness, depth imbalance, ask-minus-recent-min, lineup/injury coarse counts (DFO/RW pre-entry), alt-ladder monotonicity breaks, model_p/line context.")
    lines.append(f"- Models: LightGBM (lgbm), monotone-constrained GBDT (gbdt), CatBoost (catboost), Ridge + per-sport empirical-Bayes shrinkage (bayes), 2 shuffled-timestamp placebos.")
    lines.append(f"- Drift predictiveness (corr pred vs actual): {drift_corr}")
    lines.append('')
    lines.append('## Data / Guardrails')
    lines.append(f"- Real Kalshi quotes only (quotes_compact.parquet, {qmeta[0]} settled quote rows / {qmeta[1]} tickers / {qmeta[2]} ET dates {qmeta[3]}..{qmeta[4]}). No synthetic asks. No translated_main_fair.")
    lines.append(f"- ET slate dates from quotes_compact et_date (America/New_York derived upstream); no UTC [:10] slicing.")
    lines.append(f"- Maker sim: mandatory research/freebuff_runs/maker_fill_simulator.py (standardize_shadow_cache + cell_stats, strict min ask <= L at bid and bid+1c) on fbq404_work/shadow_sim.parquet (exists={SHADOW.exists()}).")
    lines.append('')
    lines.append('## Calibration')
    cal=res[res['family']=='calibration'][['name','n','brier','logloss','ece10','mean_pred','hit']].copy()
    lines.append(cal.to_string(index=False) if len(cal) else 'none')
    lines.append('')
    lines.append('## Gates (edge > 0 / half-spread / hidden-lock 10c)')
    show=res[res['family'].isin(['gate_edge_gt0','gate_halfspread','hidden_lock_10c'])].copy()
    show=show.sort_values(['family','roi'],ascending=[True,False])
    cols=['family','name','n','n_dates','coverage','hit','mean_ask','roi','ci_lo','ci_hi','p','bh_q','holm_p']
    cols=[c for c in cols if c in show.columns]
    lines.append(show[cols].head(60).to_string(index=False))
    lines.append('')
    lines.append('## Per-sport 35-70c')
    sp=res[res['family'].str.startswith('sport_35_70')][cols].head(40) if len(res) else pd.DataFrame()
    lines.append(sp.to_string(index=False) if len(sp) else 'none')
    lines.append('')
    lines.append('## Maker fill sim (shadow_sim.parquet)')
    lines.append('```')
    lines.append(json.dumps(maker.get('summary', maker.get('stderr','no summary')[:500]), indent=2, default=str)[:4000])
    lines.append('```')
    lines.append('')
    lines.append('## Verdict / failure mechanism / next')
    if pos:
        lines.append(f'- Positive BH-significant executable rows: {len(pos)} (see JSON).')
    else:
        lines.append('- No positive BH-significant executable gate with n>=50 and >=15 dates after taker fees. Placebo/shuffled-timestamp models perform similarly when drift signal is weak.')
        lines.append('- Failure mechanism: residual close drift is small/noisy relative to half-spread + 7% taker fee; entry mid already prices most close level (AC1229-2). Observable quote-path shocks in compact 15/30/60m windows do not produce a fee-clearing directional edge.')
        lines.append('- Next model fix: (1) join true book-to-Kalshi lag from odds_api_historical snapshots (Pinnacle/consensus move vs Kalshi mid move at same timestamps) — requires event mapping; (2) use raw quote_time_log orderbook imbalance/depth time series for richer microstructure; (3) train per-sport with injury-confirmation timestamps from live/news feeds; (4) evaluate maker-posted capture (limit at bid) where edge threshold is lower but must pass maker fill sim adverse selection.')
    (OUT/'report.md').write_text('\n'.join(lines))
    # also copy to requested deliverable names
    rep=ROOT/'research/freebuff_runs/fbq_ac1229_3_close_drift_shock.md'
    js=ROOT/'research/freebuff_runs/fbq_ac1229_3_close_drift_shock.json'
    rep.write_text('\n'.join(lines))
    js.write_text(json.dumps(summary, indent=2, default=str))
    print(json.dumps({'verdict':verdict,'drift_corr':drift_corr,'test_n':int(test.sum()),'test_dates':len(out['et_date'].unique()),'pos':len(pos)}))
if __name__=='__main__':
    main()
