import json,gzip
from pathlib import Path
import numpy as np,pandas as pd
O=Path(__file__).resolve().parent
with gzip.open(O/'cbb_prereg_receipts.json.gz','rt') as f:r=json.load(f)['graded']
x=pd.DataFrame(r);rng=np.random.default_rng(20261202);out={}
for fam,d in x.groupby('family'):
 y=d.y.to_numpy();p=np.clip(d.model.to_numpy(),.001,.999);a=np.clip(d.ask.to_numpy(),.001,.999);z=pd.DataFrame({'game':d.game,'b':(p-y)**2-(a-y)**2,'l':-y*np.log(p/a)-(1-y)*np.log((1-p)/(1-a))}).groupby('game').agg({'b':['sum','size'],'l':'sum'}).to_numpy();s=z.sum(0);b=z[rng.integers(0,len(z),(10000,len(z)))].sum(1);ci=np.quantile(b[:,[0,2]]/b[:,1,None],[.025,.975],axis=0).T.tolist();out[fam]={'n':len(d),'games':len(z),'brier':s[0]/s[1],'ll':s[2]/s[1],'game_ci95':ci}
(O/'shadow_health.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
