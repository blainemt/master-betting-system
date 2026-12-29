import json, glob, os
import pandas as pd, numpy as np
ROOT="/workspace/master-betting"
OUT="/workspace/master-betting/research/freebuff_runs/fbq833_work"
res={}

def pstat(p, date_col=None, extra_cols=None):
    try:
        df=pd.read_parquet(p)
    except Exception as e:
        return {"exists":os.path.exists(p),"error":str(e)}
    d={"exists":True,"rows":int(len(df)),"cols":list(df.columns)}
    if date_col and date_col in df.columns:
        s=pd.to_datetime(df[date_col],errors="coerce")
        d["date_min"]=str(s.min())[:10]; d["date_max"]=str(s.max())[:10]; d["n_dates"]=int(s.dt.date.nunique())
    if extra_cols:
        for c in extra_cols:
            if c in df.columns:
                try: d["nuniq_"+c]=int(df[c].nunique())
                except Exception: pass
    return d

W529=f"{ROOT}/research/freebuff_runs/fbq529_work"
W530=f"{ROOT}/research/freebuff_runs/fbq530_work"
res["fbq529"]={}
for f in sorted(glob.glob(f"{W529}/*.parquet")):
    res["fbq529"][os.path.basename(f)]=pstat(f, date_col=next((c for c in ["game_date","official_date","date"] if c),None), extra_cols=["season","game_pk","pitcher","batter"])
res["fbq529_sc_agg"]={}
for f in sorted(glob.glob(f"{W529}/sc_agg/*.parquet")):
    res["fbq529_sc_agg"][os.path.basename(f)]=pstat(f, date_col="game_date", extra_cols=["game_pk","pitcher","batter"])
res["fbq530"]={}
for f in sorted(glob.glob(f"{W530}/*.parquet")):
    df=pd.read_parquet(f, columns=None) if os.path.getsize(f)>0 else None
    d={"exists":True,"rows":int(len(df)),"cols":list(df.columns) if df is not None else []}
    for dc in ["game_date","official_date","date","season"]:
        if dc in d["cols"]:
            if dc=="season":
                d["seasons"]=sorted([str(x) for x in df[dc].dropna().unique().tolist()])[:10]
            else:
                s=pd.to_datetime(df[dc],errors="coerce")
                if s.notna().any():
                    d[dc+"_min"]=str(s.min())[:10]; d[dc+"_max"]=str(s.max())[:10]; d["n_dates"]=int(s.dt.date.nunique())
    res["fbq530"][os.path.basename(f)]=d

# fs_parlay_legs sport counts
p=f"{ROOT}/research/freebuff_runs/fs_parlay_legs.parquet"
if os.path.exists(p):
    df=pd.read_parquet(p, columns=["sport","market","price_source"])
    res["fs_parlay_legs"]={"exists":True,"rows":int(len(df)),
        "sports":df["sport"].value_counts().to_dict(),
        "mlb_rows":int((df["sport"].astype(str).str.upper()=="MLB").sum()),
        "price_sources":df["price_source"].astype(str).value_counts().head(10).to_dict()}
else:
    res["fs_parlay_legs"]={"exists":False}

# odds_hist.db read-only sport counts
import sqlite3
try:
    uri="file:"+f"{ROOT}/data/odds_hist.db?mode=ro"
    con=sqlite3.connect(uri, uri=True)
    cur=con.cursor()
    tabs=[r[0] for r in cur.execute("select name from sqlite_master where type='table'").fetchall()]
    res["odds_hist_db"]={"tables":tabs}
    for t in ["events","prop_lines"]:
        if t in tabs:
            cols=[r[1] for r in cur.execute(f"PRAGMA table_info({t})").fetchall()]
            res["odds_hist_db"][t+"_cols"]=cols
            n=cur.execute(f"select count(*) from {t}").fetchone()[0]
            res["odds_hist_db"][t+"_rows"]=int(n)
            if "sport" in cols:
                by=cur.execute(f"select sport, count(*) from {t} group by 1").fetchall()
                res["odds_hist_db"][t+"_by_sport"]={str(a):int(b) for a,b in by}
    con.close()
except Exception as e:
    res["odds_hist_db"]={"error":str(e)}

# odds_api_historical dirs
base=f"{ROOT}/data/odds_api_historical/event_odds"
res["odds_api_historical"]={"sport_dirs":sorted(os.listdir(base)) if os.path.isdir(base) else []}

# shadow_sim
sp=f"{ROOT}/research/freebuff_runs/fbq404_work/shadow_sim.parquet"
if os.path.exists(sp):
    df=pd.read_parquet(sp, columns=["sport"])
    res["shadow_sim"]={"exists":True,"rows":int(len(df)),"sports":df["sport"].astype(str).value_counts().to_dict()}
else:
    res["shadow_sim"]={"exists":False}

# mlb_specialist data dirs
md=f"{ROOT}/research/mlb_specialist/data"
inv={}
for sub in sorted(os.listdir(md)):
    full=os.path.join(md,sub)
    if os.path.isdir(full):
        files=[]
        for r,d,fs in os.walk(full):
            for f in fs: files.append(os.path.relpath(os.path.join(r,f), md))
        inv[sub]={"n_files":len(files),"files":files[:10]}
res["mlb_specialist_data"]=inv

json.dump(res, open(f"{OUT}/inventory_audit.json","w"), indent=1)
print(json.dumps({k:(v if k in ["fs_parlay_legs","odds_api_historical","shadow_sim","odds_hist_db"] else list(v.keys()) if isinstance(v,dict) else v) for k,v in res.items()}, indent=1)[:4000])
