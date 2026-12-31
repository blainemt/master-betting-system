import json, collections, re
rows=[json.loads(l) for l in open("research/ops/redteam/leg_grades_latest.jsonl")]
legs={}
for r in rows:
    for L in r["legs"]:
        k=(L["market_ticker"], L["side"])
        legs.setdefault(k, {"L":L, "tickets":[], "tags":[]})
        legs[k]["tickets"].append(r["ticker"]); legs[k]["tags"].append(r.get("tag"))
print("distinct leg-sides", len(legs))
def date_of(t):
    m=re.search(r"-(\d\d)([A-Z]{3})(\d\d)", t)
    if not m: return None
    mon={"JAN":1,"FEB":2,"MAR":3,"APR":4,"MAY":5,"JUN":6,"JUL":7,"AUG":8,"SEP":9,"OCT":10,"NOV":11,"DEC":12}[m.group(2)]
    return f"20{m.group(1)}-{mon:02d}-{int(m.group(3)):02d}"
def band(p):
    if p is None: return "none"
    for lo,hi in [(0,.5),(.5,.6),(.6,.7),(.7,.75),(.75,.8),(.8,.85),(.85,.9),(.9,.95),(.95,1.01)]:
        if lo<=p<hi: return f"{lo:.2f}-{hi:.2f}"
for field in ["model_p","p_cal","p_adj","cal_use","side_ask"]:
  for period in ["all","since_1223"]:
    agg=collections.defaultdict(lambda:[0,0,0.0])
    for k,v in legs.items():
        L=v["L"]
        if L["outcome"] not in ("hit","miss"): continue
        d=date_of(L["market_ticker"]) or ""
        if period=="since_1223" and d<"2026-12-23": continue
        p=L.get(field)
        b=band(p)
        a=agg[b]; a[0]+= L["outcome"]=="hit"; a[1]+=1
        if p is not None: a[2]+=p
    print(f"== {field} {period}")
    for b in sorted(agg):
        h,n,s=agg[b]
        print(f"  {b}: n={n} hit={h} rate={h/n:.3f} mean_pred={s/n if b!='none' else float('nan'):.3f}")
