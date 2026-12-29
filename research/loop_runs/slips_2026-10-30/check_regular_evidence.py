import json,sys
sys.dont_write_bytecode=True
from pathlib import Path
from collections import defaultdict
import numpy as np
OUT=Path(__file__).parent;ROOT=OUT.parents[2]
r=json.loads((ROOT/'research/loop_runs/moreless_2026-10-30/contracts.json').read_text());groups=defaultdict(list)
for v in r:
 if v['venue']!='Dabble' or v['league']!='nba' or v.get('nv') is None or not 0<v['p']-v['nv']<.15:continue
 groups[(v['side'],v['stat'])].append(v)
result={}
for k,rs in groups.items():
 events=sorted({r['event'] for r in rs});sums=np.array([sum(r['y']-r['nv'] for r in rs if r['event']==e) for e in events]);ns=np.array([sum(r['event']==e for r in rs) for e in events]);ix=np.random.default_rng(103030).integers(0,len(events),(5000,len(events)));ci=np.quantile(sums[ix].sum(1)/ns[ix].sum(1),[.025,.975]).tolist()
 x=dict(n=len(rs),games=len(events),edge_realized_vs_nv=sum(r['y']-r['nv'] for r in rs)/len(rs),game_ci95=ci,dates={d:dict(n=len(z:=[r for r in rs if r['slate']==d]),gain=sum(r['y']-r['nv'] for r in z)/len(z)) for d in sorted({r['slate'] for r in rs})},note='Fixed raw gap (0,15pp), all retained Dabble NBA types, descriptive archived NV may interpolate; not calibration promotion or actual-price ROI')
 result['|'.join(k)]=x
(OUT/'raw/regular_type_edge_diagnostic.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
