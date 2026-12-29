import json, glob, os, pandas as pd, re
P="/workspace/master-betting/research/strategy_lab/leg_selection_grid_data/periods"
snaps=json.load(open(P+"/snapshots.json"))["snaps"]
rows=[]
for f in glob.glob(P+"/mk_*.json"):
    fam=os.path.basename(f)[3:-5]
    for m in json.load(open(f)):
        s=snaps.get(m["ticker"]); 
        if not s or m.get("result") not in ("yes","no"): continue
        c=s["c"]; 
        try: b=float(c["bid"]); a=float(c["ask"])
        except: continue
        rows.append(dict(family=fam, ticker=m["ticker"], event=m["event_ticker"], strike=m.get("floor_strike"),
            suffix=m["ticker"].split("-")[-1], bid=b, ask=a, y=int(m["result"]=="yes"), quote_ts=c["ts"], tip=s["T"], settle_ts=s["S"],
            close_time=m["close_time"], date=m["event_ticker"].split("-")[1][:7]))
d=pd.DataFrame(rows)
d["sport"]=d.family.str[2:5]
d["period"]=d.family.str.extract(r"KXN[BH][AL](\d[QHP])")[0]
d["mtype"]=d.family.str.replace(r"KXN[BH][AL]\d[QHP]","",regex=True).replace("","WINNER")
d["gamedate"]=pd.to_datetime("20"+d.date.str[:2]+d.date.str[2:5].str.title()+d.date.str[5:7],format="%Y%b%d")
d.to_parquet(os.path.dirname(__file__)+"/periods_dataset.parquet")
print(d.shape, d.groupby(["sport","period","mtype"]).size().to_string())
print("quote before tip:",(d.quote_ts<=d.tip).mean(), "spread dist", (d.ask-d.bid).describe().to_string())
print(d.gamedate.min(), d.gamedate.max())
