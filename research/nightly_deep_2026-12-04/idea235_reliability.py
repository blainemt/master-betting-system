#!/usr/bin/env python3
"""Chronological IDEA-235 isotonic reliability; fixed model fitted Dec 1–2."""
import json
from pathlib import Path
import numpy as np
from sklearn.isotonic import IsotonicRegression
O=Path(__file__).resolve().parent;t=json.loads((O/'ticket_results.json').read_text());rows=t['graded_unique'];train=[r for r in rows if r['date'] in ('2026-12-01','2026-12-02') and r['cal'] is not None];late=[r for r in rows if r['date']=='2026-12-03' and r['cal'] is not None];out={}
for method in ('cal','ask'):
 iso=IsotonicRegression(out_of_bounds='clip',y_min=.001,y_max=.999).fit([r[method] for r in train],[r['y'] for r in train]);out[method]={}
 for label,rr in [('train',train),('late',late)]:
  p=np.array([r[method] for r in rr]);y=np.array([r['y'] for r in rr]);q=iso.predict(p);a=[]
  for lo,hi in ((0,.7),(.7,.75),(.75,.8),(.8,.85),(.85,.9),(.9,1.001)):
   mask=(p>=lo)&(p<hi)
   if mask.any():a.append({'lo':lo,'hi':min(hi,1),'n':int(mask.sum()),'before_mean':float(p[mask].mean()),'after_mean':float(q[mask].mean()),'hit':float(y[mask].mean())})
  out[method][label]={'n':len(rr),'dates':sorted({r['date'] for r in rr}),'buckets':a}
(O/'idea235_reliability.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
