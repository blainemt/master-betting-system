#!/usr/bin/env python3
"""Descriptive post-game overtime split of previously scored clock replays."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
root=Path('research/model_continuous/round_142')
rows=pd.read_csv('research/model_continuous/round_125/live_clock_rows.csv.gz',dtype={'gid':str},usecols=['gid','p_clock','p_ignore','y'])
games=rows.gid.unique()
classes={}
for gid in games:
 d=json.loads((Path('data/nba_factors/summary_slim')/(gid+'.json')).read_text())
 periods=[p.get('p') for p in d['plays'] if isinstance(p.get('p'),int)]
 assert periods and max(periods)>=4
 classes[gid]=max(periods)>4
rows['ot']=rows.gid.map(classes)
y=rows.y.to_numpy(); pc=rows.p_clock.to_numpy(); pi=rows.p_ignore.to_numpy()
rows['bd']=(pc-y)**2-(pi-y)**2
pc=np.clip(pc,.001,.999); pi=np.clip(pi,.001,.999)
rows['ld']=(-y*np.log(pc)-(1-y)*np.log1p(-pc))-(-y*np.log(pi)-(1-y)*np.log1p(-pi))
def stats(frame):
 return {'n':len(frame),'games':int(frame.gid.nunique()),'hits':int(frame.y.sum()),'brier_clock_minus_ignore':float(frame.bd.mean()),'ll_clock_minus_ignore':float(frame.ld.mean())}
out={'method':'Classify saved PBP by maximum recorded period; split already-scored rows. Overtime is known only after the game.','n_ask':0,'all':stats(rows),'regulation_only':stats(rows[~rows.ot]),'overtime':stats(rows[rows.ot])}
for field in ('brier_clock_minus_ignore','ll_clock_minus_ignore'):
 weighted=sum(out[k]['n']*out[k][field] for k in ('regulation_only','overtime'))/out['all']['n']
 assert abs(weighted-out['all'][field])<1e-12
 baseline=json.loads(Path('research/model_continuous/round_125/live_clock_results.json').read_text())['overall'][field]
 assert abs(baseline-out['all'][field])<1e-10
(root/'overtime_audit.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
