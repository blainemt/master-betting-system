"""Rebuild the NFL feature frame with the variant core (unpatched copy or patched copy). Mirrors v3_runner.setup + p0_train.
usage: python3 build_features.py unpatched|patched"""
import sys,time
from pathlib import Path
V=sys.argv[1];HERE=Path(__file__).resolve().parent;ROOT=Path('/workspace/master-betting')
sys.path[:0]=[str(HERE/V),str(ROOT/'models/v2/market'),str(ROOT/'models/v2/nfl'),str(ROOT)]
import pandas as pd
import core,v3_features as vf
from p0 import nfl_opportunity
assert core.__file__.startswith(str(HERE/V)),core.__file__
t=time.time();d,g=core.load();print(V,'loaded',len(d),time.time()-t,flush=True)
d.to_pickle(HERE/'work'/f'd_{V}.pkl')
fr=core.build(d,g);print('built',len(fr),time.time()-t,flush=True)
fr=vf.enrich(fr,d,g);print('enriched',time.time()-t,flush=True)
df=nfl_opportunity(fr,d);df.to_pickle(HERE/'work'/f'features_{V}.pkl');print('done',df.shape,time.time()-t,flush=True)
