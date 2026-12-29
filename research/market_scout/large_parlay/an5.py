import json,statistics as st,random,collections
random.seed(20261201)
R=json.load(open('/workspace/scratch/market_scout_2026-12-01/large_parlay/scout/rounds3.json'))  # produced by build.py+an2.py
def bs(v,B=5000):
    o=sorted(st.median([random.choice(v) for _ in v]) for _ in range(B));return round(o[int(.025*B)],3),round(o[int(.975*B)],3)
for thr in (750,1000):
    rs=[r for r in R if r['q']>=thr];na=[r['pct_allin'] for r in rs];h=[r['hurdle_vs_ask'] for r in rs]
    print(thr,len(rs),collections.Counter(r['day'] for r in rs),'net PCT',round(st.median(na),3),bs(na),'hurdle vs ask',round(st.median(h),2),'max net PCT',round(max(na),3))
