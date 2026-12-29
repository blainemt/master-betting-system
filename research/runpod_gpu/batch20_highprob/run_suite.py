#!/usr/bin/env python3
import os, subprocess, sys, shutil, json
from pathlib import Path
import pandas as pd

root=Path('/root/batch20')
d=pd.read_parquet(root/'legs.parquet')
assert (d.date<='2026-12-26').all()
assert ((d.cost-d.ask)<.02).all()
suite=root/'suite'
suite.mkdir(exist_ok=True)
groups=[('CORE',['NBA','NFL','NHL']),('ALL',['NBA','NFL','NHL','NCAAB','NCAAF','MLB']),
('NBA',['NBA']),('NFL',['NFL']),('NHL',['NHL']),('NCAAB',['NCAAB']),('NCAAF',['NCAAF'])]
summary=[]
for name,sports in groups:
 w=suite/name
 w.mkdir(exist_ok=True)
 d[d.sport.isin(sports)].to_parquet(w/'legs.parquet',index=False)
 s=(root/'run_gpu_batch20.py').read_text()
 s=s.replace('for seed in range(3):','for seed in range(5):')
 s=s.replace('cuts=[dates[int(len(dates)*q)] for q in [.4,.55,.7,.85]]','cuts=[dates[int(len(dates)*q)] for q in [.3,.4,.5,.6,.7,.8,.9]]')
 s=s.replace('for _ in range(127):','for _ in range(511):')
 s=s.replace('sims=4096','sims=16384')
 (w/'run_gpu_batch20.py').write_text(s)
 print('START',name,int(d.sport.isin(sports).sum()),flush=True)
 r=subprocess.run([sys.executable,'-u','run_gpu_batch20.py'],cwd=w)
 print('END',name,'rc',r.returncode,flush=True)
 summary.append(dict(group=name,returncode=r.returncode))
 (suite/'summary.json').write_text(json.dumps(summary,indent=2))
print('SUITE_DONE',flush=True)
