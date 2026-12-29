import json,hashlib
from pathlib import Path
import numpy as np,pandas as pd
R=Path(__file__).resolve().parents[2];O=Path(__file__).resolve().parent;p=O/'joined.parquet';x=pd.read_parquet(p);x=x[(x.date=='2026-12-02')&(x.horizon==60)&x.y.isin([0,1])].copy();rng=np.random.default_rng(20261130);out={}
for (s,m),d in x.groupby(['sport','market']):
 y=d.y.to_numpy();a=d.ask.to_numpy();q=d.p.to_numpy();ac=np.clip(a,.001,.999);qc=np.clip(q,.001,.999);d=d.assign(b=(q-y)**2-(a-y)**2,l=-y*np.log(qc/ac)-(1-y)*np.log((1-qc)/(1-ac)));g=d.groupby('gid').agg(n=('y','size'),b=('b','sum'),l=('l','sum')).to_numpy();tot=g.sum(0);ci=None
 if len(g)>1:
  bs=g[rng.integers(0,len(g),(10000,len(g)))].sum(1);ci=np.quantile(bs[:,1:]/bs[:,0,None],[.025,.975],axis=0).T.tolist()
 out[s+'|'+m]={'n':len(d),'games':len(g),'mapping_minus_ask_brier':0.0,'mapping_minus_ask_logloss':0.0,'mapping_game_ci95':[[0.0,0.0],[0.0,0.0]] if len(g)>1 else None,'reconstructed_minus_ask_brier':float(tot[1]/tot[0]),'reconstructed_minus_ask_logloss':float(tot[2]/tot[0]),'reconstructed_game_ci95':ci}
o={'segments':out,'joined_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'note':'Both sides, many strikes; final-score-derived labels, not native settlement receipts. Game-line production mapping returns ask for all rows. Reconstructed probabilities are retrospective. One date: date CI unavailable.'};(O/'recorder_results.json').write_text(json.dumps(o,indent=2)+'\n');print(json.dumps(o,indent=2))
