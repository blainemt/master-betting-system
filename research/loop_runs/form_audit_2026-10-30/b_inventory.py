"""Read-only provenance inventory, including sources not independent of primary replay."""
import json,hashlib
from pathlib import Path
from collections import Counter
import pandas as pd
from b_features import ROOT,readonly
OUT=Path(__file__).resolve().parent

def main():
 files={}
 for p in [ROOT/'models/registry.py',ROOT/'models/nba.py',ROOT/'models/v2/runtime.py',ROOT/'engine/cal_blend.py',ROOT/'models/pick_tracking.py',ROOT/'models/accuracy/audit.py',ROOT/'models/accuracy/served_a2.py',ROOT/'models/projection_v4/panels.py',ROOT/'models/projection_v4/fit.py',ROOT/'models/nba_coefficients.json',ROOT/'data/iteration/cal_blend_v1.json',ROOT/'research/accuracy_audit/results.json',ROOT/'research/accuracy_audit/results_a2.json',ROOT/'data/iteration/projection_v4.json',ROOT/'data/iteration/pick_scorecard.json']:
  if p.exists():files[str(p.relative_to(ROOT))]=dict(bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest())
 panels={}
 for rel in ['models/v2/nba/features.py','models/v2/nba/predict_daily.py','models/v2/nba/results.json','models/v2/market/p0.py']:
  p=ROOT/rel
  if p.exists():files[rel]=dict(bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest())
 for p in (ROOT/'data/projection_cache').glob('nba_*scored.pkl'):
  d=pd.read_pickle(p);panels[p.name]=dict(rows=len(d),dates=[str(d.date.min()),str(d.date.max())],games=int(d.gid.nunique()))
 dbs={}
 with readonly('master.db') as c:
  for t,q in {'nba_picks':"select result,count(*) n from pick_log where league='nba' group by result",'nba_forecasts':"select model,count(*) n from forecasts where league='nba' and y is not null group by model",'list_grades':"select result,count(*) n from list_grades group by result",'settlements':"select count(*) n from pick_settlement"}.items():dbs[t]=[dict(r) for r in c.execute(q)]
 post={}
 for p in (ROOT/'research/postmortems/final_2026-10-29_work').glob('*.json'):
  d=json.loads(p.read_text());post[p.name]=dict(keys=list(d) if isinstance(d,dict) else None,bytes=p.stat().st_size)
 (OUT/'B_source_inventory.json').write_text(json.dumps(dict(files=files,projection_panels=panels,databases=dbs,postmortems=post,interpretation='pick_tracking/pick_settlement is settlement/close diagnostics over pick_log, not independent new model forecasts. Accuracy and projection_v4 reports reuse historical boxes/contracts; those games train earlier-only corrections, and available actual-line C1 rows are scored separately. Frozen-list rows, forecast_v1/v2 and primary pick_log are separate correlated cohorts; never pooled to inflate primary evidence. Postmortem boards overlap pick_log; no current-season game/player outcome is promoted into pregame input.'),indent=2))
if __name__=='__main__':main()
