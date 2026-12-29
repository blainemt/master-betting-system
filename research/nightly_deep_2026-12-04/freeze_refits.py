import json,hashlib
from pathlib import Path
import numpy as np,pandas as pd
R=Path(__file__).resolve().parents[2];O=Path(__file__).resolve().parent
src=O/'analysis_results.json';z=json.loads(src.read_text());fits=z['fits']
# College and prop fits without new eligible training data are not refrozen.
old=json.loads((R/'research/nightly_deep_2026-12-02/frozen_refits.json').read_text())['fits']
old.update(json.loads((R/'research/nightly_deep_2026-12-03/frozen_refits.json').read_text())['fits'])
kept={};unchanged={}
for k,v in fits.items():
 oldv=old.get(k,{})
 if v.get('n')==oldv.get('n') and v.get('games')==oldv.get('games') and all(v.get(z)==oldv.get(z) for z in ('w','intercept','slope')):
  unchanged[k]={'n':v.get('n'),'games':v.get('games'),'reason':'identical fit and population'}
 else: kept[k]=v
for k in old:
 if k.startswith(('cbb|','cfb|')):unchanged[k]={'n':old[k]['n'],'games':old[k]['games'],'reason':'no authenticated new training replay located; source through Nov 27 absent'}
out={'fitted_through_pt':'2026-12-03','fits':kept,'unchanged_not_refrozen':unchanged,'input_sha256':{str(src.relative_to(R)):hashlib.sha256(src.read_bytes()).hexdigest()},'input_details':z['inputs_sha256'],'limitations':'Game lines reconstructed retrospectively; no same-data promotion; prop and college unchanged.'}
(O/'frozen_refits.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n');print(json.dumps(out,indent=2))
