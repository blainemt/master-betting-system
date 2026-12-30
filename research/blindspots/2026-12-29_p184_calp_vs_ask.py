import json,collections,statistics as st
rows=[]
with open("data/real_kalshi_combos.jsonl") as fh:
    for i,l in enumerate(fh,1):
        if i<2473: continue
        d=json.loads(l)
        if d.get("event")!="combo_fill" or not str(d.get("tag","")).startswith("D29_OPEN"): continue
        for g in d["legs"]: rows.append((d["tag"],g))
print("legs",len(rows))
src=collections.Counter((g.get("cal_source"),g.get("prob_source"),g.get("model_source"),g.get("model_method"),g.get("cal_version")) for _,g in rows)
for k,n in src.most_common(8): print(n,k)
diff=collections.defaultdict(list); raw=collections.defaultdict(list)
for _,g in rows:
    a=g.get("side_ask"); c=g.get("cal_p")
    if a is None or c is None: continue
    key=("PROT" if g.get("protected") else "non")+"|"+g.get("side","")+"|"+("%.2f"%(int(a*20)/20))
    diff[key].append(c-a)
    if g.get("raw_model_p") is not None: raw[key].append(g["raw_model_p"]-a)
for k in sorted(diff): print(k,"n",len(diff[k]),"mean cal-ask %.4f"%st.mean(diff[k]),"max|d| %.4f"%max(abs(x) for x in diff[k]), "raw-ask n",len(raw[k]), ("%.4f"%st.mean(raw[k])) if raw[k] else "")
ex=[g for _,g in rows if g.get("protected")][:3]
for g in ex: print({k:g.get(k) for k in ("ticker","side_ask","raw_model_p","model_p","cal_p","best_p","rank_p","sharp_p","model_mean","model_generated","cal_source","prob_source","model_source","cal_version")})
