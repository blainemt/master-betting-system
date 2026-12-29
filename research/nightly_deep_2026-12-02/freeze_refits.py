import json,hashlib
from pathlib import Path
import numpy as np,pandas as pd
R=Path(__file__).resolve().parents[2];O=Path(__file__).resolve().parent
src=O/'analysis_results.json';z=json.loads(src.read_text());fits=z['fits'];p=R/'research/college_pregame_2026-11-28/replay_2026_rows.parquet';x=pd.read_parquet(p);x=x[(x.phase=='replay_2026')&x.sport.isin(['cbb','cfb'])&x.family.isin(['spread','total','winner'])].copy();x['date']=pd.to_datetime(x.start_utc,utc=True).dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d');x=x[(x.date<='2026-12-01')&x.y.isin([0,1])&(x.ask>0)&(x.ask<1)&x.model.notna()]
for (s,m),d in x.groupby(['sport','family']):
 a=d.ask.to_numpy();y=d.y.to_numpy();p0=np.where(d.model.to_numpy()>=.95,a,d.model.to_numpy());weights=np.linspace(0,1,101);loss=[]
 for w in weights:
  q=np.clip(a+w*(p0-a),.001,.999);loss.append(float(np.mean(-y*np.log(q)-(1-y)*np.log1p(-q))))
 fits[s+'|'+m]={'w':float(weights[np.argmin(loss)]),'n':len(d),'games':int(d.game_id.nunique()),'last_date':str(d.date.max()),'form':'q=ask+w*(capped_model-ask), model>=.95 -> ask','source':'exposed college replay; no current cbb/cfb cal_prob cell'}
out={'fitted_through_pt':'2026-12-01','fits':fits,'input_sha256':{str(src.relative_to(R)):hashlib.sha256(src.read_bytes()).hexdigest(),str(p.relative_to(R)):hashlib.sha256(p.read_bytes()).hexdigest()},'input_details':z['inputs_sha256'],'limitations':'Game-line models reconstructed retrospectively; prop paper training ends Nov29; college replay ends Nov27; no same-data evidence for promotion.'};(O/'frozen_refits.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n');print(json.dumps({k:{q:v for q,v in d.items() if q in ('w','n','games','last_date','intercept','slope')} for k,d in fits.items()},indent=2))
