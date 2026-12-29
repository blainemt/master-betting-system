
import os,pyarrow.parquet as pq,time
roots=['/workspace/master-betting/data','/workspace/master-betting/research']
out=[]
start=time.time()
for root in roots:
 for dp,dn,fn in os.walk(root):
  depth=dp[len(root):].count('/')
  dn[:]=[d for d in dn if not d.startswith('.') and d not in ['odds_api_historical','__pycache__','node_modules','grading','scoreboard','summary','box','pbp','nfl_pbp','nhl_pbp']]
  if depth>=3:dn[:]=[]
  for f in fn:
   if not f.endswith('.parquet'):continue
   p=os.path.join(dp,f)
   try:
    if os.path.getsize(p)>80_000_000:continue
    pf=pq.ParquetFile(p);cols=pf.schema_arrow.names
    s=set(cols)
    hs=s&{'home_score','hs','home_pts','home_points','home_goals','score_home','final_home','home_final'}
    if hs and pf.metadata.num_rows>=100:
     out.append((os.path.getmtime(p),p,pf.metadata.num_rows,os.path.getsize(p),cols))
   except Exception:pass
  if time.time()-start>40:break
for m,p,n,b,c in sorted(out,reverse=True)[:100]:
 print(time.strftime('%m-%d',time.localtime(m)),p.replace('/workspace/master-betting/',''),n,round(b/1e6,2),','.join(c[:35]))
print('total',len(out))
