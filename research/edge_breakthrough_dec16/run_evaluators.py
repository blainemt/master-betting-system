import glob, json, os, subprocess, pandas as pd
H=os.path.dirname(os.path.abspath(__file__)); FB="/workspace/master-betting/research/freebuff_runs"
# fill-conditioned maker preds from the real-trade audit
F=pd.read_parquet(H+"/m1_fill_audit_rows.parquet")
for cell,g in F[(F["mode"]=="touch")&(F.shade==0)&(F.window=="rest")&F.filled&(F.price>=0.01)].groupby("cell"):
    nm=cell.replace("|","_").replace("(","").replace("]","").replace(", ","-").replace(".","")
    g.assign(outcome=g.hit,p_market=g.price,p_model=g.price,fee_type="maker")[["outcome","date","gid","p_market","p_model","fee_type","ticker","fill_ts","quote_ts","tip"]].to_csv(H+f"/preds_m1_fillaudit_maker_{nm}.csv",index=False)
rows=[]
for f in sorted(glob.glob(H+"/preds_*.csv")):
    v=os.path.basename(f)[6:-4]; liq="maker" if "maker" in v else "taker"
    out=H+f"/eval/{v}.json"; os.makedirs(H+"/eval",exist_ok=True)
    r=subprocess.run(["python3",FB+"/frozen_evaluator.py","eval","--preds",f,"--study-id","EDGE-BRK-DEC16","--variant-id",v,"--family","edge_breakthrough_dec16",
        "--liquidity",liq,"--fee-series","standard","--status","discard","--out",out],capture_output=True,text=True)
    if r.returncode!=0 or not os.path.exists(out): rows.append(dict(variant=v,error=r.stderr[-300:])); continue
    m=json.load(open(out))["metrics"]
    def g(*ks):
        for k in ks:
            if k in m: return m[k]
    rows.append(dict(variant=v,liq=liq,n=m.get("n"),hit=g("hit_rate"),roi_post=g("roi_post_fee"),ci=g("roi_post_fee_ci95_cluster","roi_post_fee_ci95_bootstrap","roi_ci95_cluster"),
        p=g("p_value_roi_post_fee_le0"),bss=g("brier_skill_vs_market"),clusters=m.get("n_clusters")))
R=pd.DataFrame(rows); R.to_csv(H+"/frozen_eval_table.csv",index=False)
pd.set_option("display.width",250); pd.set_option("display.max_colwidth",60); print(R.to_string(index=False))
print(sorted(json.load(open(glob.glob(H+"/eval/*.json")[0]))["metrics"].keys()))
