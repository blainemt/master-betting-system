import json, pandas as pd, numpy as np, os, subprocess, sys, datetime as dt
H=os.path.dirname(os.path.abspath(__file__)); FB="/workspace/master-betting/research/freebuff_runs"; sys.path.insert(0,H); from common import fee
j=json.load(open(H+"/kalshi_settled_scan.json")); d=pd.DataFrame(j["rows"]); d["y"]=(d.result=="yes").astype(int)
d=d[(d.yes_ask-d.yes_bid<=0.10)]
d["date"]=pd.to_datetime(d.ref_ts,unit="s").dt.strftime("%Y-%m-%d")
for nm,cat,lo,hi in (("sports_NO_40_50","sports",.4,.5),("weather_NO_50_60","weather",.5,.6)):
    x=d[d.cat==cat].copy(); x["p_market"]=1-x.yes_bid; x["outcome"]=1-x.y
    x=x[(x.p_market>lo)&(x.p_market<=hi)]
    x.assign(p_model=x.p_market,gid=x.event)[["outcome","date","gid","p_market","p_model","ticker","ref_ts","candle_ts","close_ts"]].to_csv(H+f"/preds_m5_taker_{nm}.csv",index=False)
    out=H+f"/eval/m5_taker_{nm}.json"
    subprocess.run(["python3",FB+"/frozen_evaluator.py","eval","--preds",H+f"/preds_m5_taker_{nm}.csv","--study-id","EDGE-BRK-DEC16","--variant-id","m5_taker_"+nm,"--family","edge_breakthrough_dec16","--liquidity","taker","--status","discard","--out",out],capture_output=True)
tops={"M1_maker_real_fills":"m1_fillaudit_maker_NBA_WINNER_YES_00-01","M1_maker_fullfill_ASSUMED":"m2_maker_fullfill_NBA_spread_YES_lt10",
      "M2_period_taker":"m2_taker_NHL_period_winner_YES_40_60","M3_ladder_taker":"m3_loo_taker_thr0","M3_ladder_maker_fullfill_ASSUMED":"m3_loo_maker_thr04_fullfill",
      "M4_fwd_real_ask_taker":"m1b_fwd_NBA_edge_pos","M4_fullseason_taker":"m4_S1_all_NO_structural","M5_settled_sports":"m5_taker_sports_NO_40_50","M5_settled_weather":"m5_taker_weather_NO_50_60"}
res={}
for av,v in tops.items():
    m=json.load(open(H+f"/eval/{v}.json"))["metrics"]
    claim={"n":m["n"],"hit_rate":m["hit_rate"],"roi_post_fee":m["roi_post_fee"],"brier":m["brier"]}
    cp=H+f"/eval/claimed_{v}.json"; json.dump(claim,open(cp,"w"))
    liq="maker" if "maker" in v else "taker"
    r=subprocess.run(["python3",FB+"/blind_recompute.py","--preds",H+f"/preds_{v}.csv","--claimed",cp,"--liquidity",liq,"--json"],capture_output=True,text=True)
    try: bj=json.loads(r.stdout)
    except Exception: bj={"raw":r.stdout[-400:],"err":r.stderr[-300:]}
    verdict="PROMOTE_OK" if r.returncode==0 else "PROMOTE_BLOCKED"
    # friction to zero: per-contract cents = avg(hit - price - fee)
    p=pd.read_csv(H+f"/preds_{v}.csv")
    rate=0.0 if liq=="maker" else 0.07
    edge_c=100*float(np.mean(p.outcome-p.p_market-fee(p.p_market,rate,1)))
    res[av]=dict(variant=v,n=m["n"],hit=m["hit_rate"],roi_post_fee=m["roi_post_fee"],ci95_cluster=m.get("roi_post_fee_boot95_cluster"),p=m["p_value_roi_post_fee_le0"],
        blind=verdict,blind_detail={k:bj.get(k) for k in ("verdict","gates","failed_gates","reasons") if isinstance(bj,dict) and k in bj},
        edge_cents_per_contract_after_fee=edge_c, friction_to_zero_cents=max(edge_c,0.0), friction_to_zero_pp_of_price=100*max(edge_c,0)/100/float(p.p_market.mean()))
    print(av, v, verdict, round(m["roi_post_fee"],4), m.get("roi_post_fee_boot95_cluster"), "edge c/contract", round(edge_c,2))
json.dump(res,open(H+"/top_candidates_blind.json","w"),indent=1,default=str)
# timestamp audits
F=pd.read_parquet(H+"/m1_fill_audit_rows.parquet")
w=F[(F.cell=="NBA|WINNER|YES|(0.0, 0.1]")&(F["mode"]=="touch")&(F.shade==0)&(F.window=="rest")&F.filled&(F.hit==1)].sort_values("price").head(1)
iso=lambda t: dt.datetime.fromtimestamp(float(t),dt.timezone(dt.timedelta(hours=-8))).strftime("%Y-%m-%d %H:%M:%S PT")
for r in w.itertuples(): print("AUDIT M1 biggest winner:",r.ticker,"price",r.price,"quote_ts",iso(r.quote_ts),"tip",iso(r.tip),"fill print",iso(r.fill_ts),"@",r.fill_print,"result YES; prints after quote",r.n_prints)
L=pd.read_parquet(H+"/periods_legs.parquet")
g=L[(L.sport=="NHL")&(L.mtype=="WINNER")&(L.side=="YES")&(L.band=="(0.4, 0.6]")&(L.hit==1)].sort_values("ask_s").head(1)
for r in g.itertuples(): print("AUDIT M2 biggest winner:",r.ticker,"ask",r.ask_s,"bid",r.bid_s,"quote",iso(r.quote_ts),"tip",iso(r.tip),"settle_ts",iso(r.settle_ts),"close_time",r.close_time,"result yes")
