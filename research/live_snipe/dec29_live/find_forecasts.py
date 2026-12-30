import os,time,re,json,collections
roots=['/workspace/master-betting','/cursor/stores/store-6276edd1-3afc-41b1-b4e6-6d65e05fccc6']
start=time.time()
keys=re.compile(rb'"(?:[a-zA-Z_]*(?:mean_margin|home_mean|away_mean|pred_margin|predicted_margin|p_home|home_win|model_total|pred_total|projected_total|predicted_total|pred_home|exp_home|expected_home|home_xg|home_goals_mean|model_margin|projected_margin|model_home|home_score_mean|fair_total|home_prob|forecast_margin|forecast_total|team_projected)[a-zA-Z_]*)"')
cutoff=time.mktime((2026,12,28,18,0,0,0,0,-1))
for root in roots:
 for dp,ds,fs in os.walk(root):
  ds[:]=[d for d in ds if d not in ['freebuff_runs','__pycache__','raw','history','dec29_live','node_modules','espn_cache','odds_cache','http_cache','.git','real_bets','scoreboards','prewarm_pool']]
  for f in fs:
   if not f.endswith(('.json','.jsonl','.csv','.parquet')):continue
   p=os.path.join(dp,f)
   try:
    st=os.stat(p)
    if st.st_mtime<cutoff or st.st_size>80_000_000:continue
    if f.endswith('.parquet'):
     import pyarrow.parquet as pq
     names=pq.read_schema(p).names
     data=json.dumps(names).encode().replace(b' ',b'')
    else:
     with open(p,'rb') as h:data=h.read()
    if b'2026-12-29' not in data and b'26DEC29' not in data and b'20261229' not in data and not f.endswith('.parquet'):continue
    ks=set(m.group().decode() for m in keys.finditer(data))
    if ks:print(p,st.st_size,sorted(ks)[:8],flush=True)
   except Exception:pass
  if time.time()-start>45:
   print('timeout');break
print('elapsed',round(time.time()-start,1))
