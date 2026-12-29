#!/usr/bin/env python3
"""Rerun leg_grades-based tail-shrink score.py scripts (a) unchanged [baseline reproduction] and (b) with saturated raw
model_p (p>=0.999 or p<=0.001) dropped at row-load time. Only ROOT/OUT paths and one inserted guard line differ from the originals.
PAPER / READ-ONLY on data. Output: <label>/{baseline,sat_excluded}/results.json"""
import re, subprocess, sys, json
from pathlib import Path
HERE=Path(__file__).resolve().parent
RES=Path('/workspace/master-betting/research/codex_buckwild_2026-11-17')
ROUNDS={'r1218':'round_1218','r1219':'round_1219','r1224':'round_1224','r1225':'round_1225','r1226':'round_1226','r1227':'round_1227',
 'r165_nba_micro':'lanes/nba_microstructure/round_165','r163_nba_micro':'lanes/nba_microstructure/round_163','r164_nba_maker':'lanes/nba_maker/round_164','r163_nfl_props':'lanes/nfl_props/round_163'}
ROOT='/workspace/master-betting'
def make(label,rel,variant):
    src=(RES/rel/'score.py').read_text()
    src=re.sub(r"^ROOT\s*=\s*Path\(__file__\)\.resolve\(\)\.parents\[\d\]",f"ROOT=Path('{ROOT}')",src,flags=re.M)
    assert f"ROOT=Path('{ROOT}')" in src,label
    lines=src.split('\n'); out=[]; ins=False
    for ln in lines:
        if variant=='sat_excluded' and not ins and re.match(r"\s*rows\.append\(",ln):
            ind=re.match(r"\s*",ln).group(0)
            out.append(f"{ind}if p>=.999 or p<=.001:")
            out.append(f"{ind}    globals().setdefault('_SAT',[0])[0]+=1; continue")
            ins=True
        out.append(ln)
    if variant=='sat_excluded':
        assert ins,label
        out.append("import json as _j; _j.dump({'saturated_rows_dropped':globals().get('_SAT',[0])[0]},open(str(__import__('pathlib').Path(__file__).resolve().parent/'sat_dropped.json'),'w'))")
    d=HERE/label/variant; d.mkdir(parents=True,exist_ok=True)
    (d/'score.py').write_text('\n'.join(out))
    import shutil
    for extra in (RES/rel).glob('PREREG.md'): shutil.copy(extra,d/extra.name)
    return d
if __name__=='__main__':
    only=sys.argv[1:] or list(ROUNDS)
    procs=[]
    for label in only:
        for v in ('baseline','sat_excluded'):
            d=make(label,ROUNDS[label],v)
            procs.append((label,v,subprocess.Popen([sys.executable,'-B',str(d/'score.py')],stdout=open(d/'score.out','w'),stderr=subprocess.STDOUT)))
    for label,v,p in procs: print(label,v,p.wait())
