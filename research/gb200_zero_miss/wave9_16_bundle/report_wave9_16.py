import json, csv, collections, statistics
from pathlib import Path
B = Path("/workspace/master-betting/research/gb200_zero_miss")
c = json.loads((B/"outputs/wave9_16_checkpoint.json").read_text())
jobs = json.loads((B/"bundle/gb200_wave9_16.json").read_text())["jobs"]
done, failed = set(c["done"]), set(c["failed"])
sport = collections.defaultdict(collections.Counter)
wave = collections.defaultdict(collections.Counter)
timing = collections.defaultdict(list)
totals = collections.Counter()
by = {k: collections.defaultdict(collections.Counter) for k in ("sport","theme","wave")}
cands = collections.Counter()
real = {}
t2 = collections.defaultdict(lambda: [0, 0.0, 0])
missing = []
for j in jobs:
    n=j["name"]; a=j["args"]; th=a[1]; sp=a[3]; w=a[5]
    st = "done" if n in done else "failed" if n in failed else "pending"
    sport[sp][st]+=1; wave[w][st]+=1
    r=c["results"].get(n) or {}
    if st=="done":
        prov="runpod" if r.get("batch_id","").startswith("fa499f8b") else "agent37"
        timing[(sp,prov)].append((r.get("job_seconds"),r.get("runtime_seconds"),n))
    p=B/"outputs/wave9_16"/n/f"summary_{n}.json"
    if not p.exists():
        missing.append(n); continue
    s=json.loads(p.read_text())
    for k in ("variants_tested","variants_disc_pass","variants_bh_pass","candidates"):
        v=s.get(k) or 0
        totals[k]+=v
        by["sport"][sp][k]+=v; by["theme"][th][k]+=v; by["wave"][w][k]+=v
    lp=B/"outputs/wave9_16"/n/f"ledger_{n}.csv"
    if lp.exists():
        with open(lp,newline="") as f:
            for row in csv.DictReader(f):
                if th=="T2":
                    try:
                        t=int(float(row["tickets"]))
                        if t:
                            x=t2[(row["src"])]
                            x[0]+=t
                    except Exception: pass
                if row.get("candidate")=="True":
                    cands[(th,row.get("src"))]+=1
                    if row.get("src") in ("kalshi85_95","real"):
                        key=(sp,th,row.get("src"),row.get("cell"))
                        real.setdefault(key,{"waves":[],"row":row})["waves"].append(int(w))
print("checkpoint",c["counts"],"missing",missing,"retried",c.get("retried"))
print("by sport",{k:dict(v) for k,v in sport.items()})
print("by wave",{k:dict(v) for k,v in sorted(wave.items(),key=lambda x:int(x[0]))})
for k,v in sorted(timing.items()):
    js=[x[0] for x in v if x[0] is not None]; rt=[x[1] for x in v if x[1] is not None]
    mx=max(v,key=lambda x:x[0] or 0)
    print("timing",k,"n",len(v),"job min/med/max",[round(min(js),1),round(statistics.median(js),1),round(max(js),1)] if js else None,"slowest",mx[2],"total min/med/max",[round(min(rt),1),round(statistics.median(rt),1),round(max(rt),1)] if rt else None)
print("totals",dict(totals))
for k,v in by.items():
 print(k,{kk:dict(vv) for kk,vv in sorted(v.items())})
print("candidates by theme/src",dict(sorted(cands.items(),key=str)))
print("real/kalshi unique candidates",len(real))
for key,v in list(real.items())[:8]:
 row=v["row"]
 print(key,"waves",v["waves"],{k:row[k] for k in ("n_conf","hit_conf","price_conf","conf_edge","brier_gain_vs_raw","p_conf") if k in row})
