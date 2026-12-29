import os,json,csv
from pathlib import Path
import pandas as pd,numpy as np,pyarrow.parquet as pq
IN=Path(os.environ['AGENT37_INPUT_DIR']);OUT=Path(os.environ['AGENT37_OUTPUT_DIR'])
res={}
for p in sorted(IN.rglob('*')):
 if not p.is_file():continue
 if p.suffix=='.parquet':
  f=pq.ParquetFile(p);cols=f.schema_arrow.names
  dc=next((c for c in ['game_date','date_et','date','date_max','gameday'] if c in cols),None)
  info=dict(rows=f.metadata.num_rows,columns={x.name:str(x.type) for x in f.schema_arrow})
  d=pd.read_parquet(p)
  if dc:
   v=d[dc].astype(str).str[:10]
   d=d[(v<='2026-12-26')&v.str.match(r'^\d{4}-')]
   info['date_range']=[str(d[dc].min()),str(d[dc].max())]
  info['sample']=json.loads(d.tail(2).to_json(orient='records',date_format='iso',default_handler=str))
  for c in ['sport','family','leg_type','side','timing','pregame','tipoff_source','season','season_label']:
   if c in d:info[c+'_counts']={str(k):int(v) for k,v in d[c].value_counts(dropna=False).head(35).items()}
  if 'player' in d and 'leg_type' in d:
   info['prop_samples']=json.loads(d[d.leg_type.astype(str).str.startswith('player')].groupby('sport').head(2).to_json(orient='records',date_format='iso',default_handler=str))
  res[p.name]=info
 elif p.suffix=='.csv':
  with open(p) as f:
   rd=csv.reader(f);res[p.name]=dict(columns=next(rd))
 elif p.suffix=='.json':
  x=json.load(open(p))
  res[p.name]={k:(str(v)[:1500]) for k,v in x.items()} if isinstance(x,dict) else str(x)[:1000]
(OUT/'inspection.json').write_text(json.dumps(res,indent=2,default=str))
print('done',len(res))
