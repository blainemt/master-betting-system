"""Run the existing NFL daily recipe, redirecting outputs to this task only.

No retraining, price-as-probability, shared forecast writes, or cache writes.
Current schedule/injury evidence comes from sources.py's small fresh receipt.
"""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
import hashlib
import json
from pathlib import Path
import resource
import runpy
import sys
sys.dont_write_bytecode=True
ROOT=Path('/workspace/master-betting')
BASE=ROOT/'research/codex_nov5_best_mix'
sys.path[:0]=[str(ROOT/'models/v2/nfl'),str(ROOT)]
resource.setrlimit(resource.RLIMIT_AS,(1500*1024**2,1500*1024**2))

class MemoryPath:
    def __init__(self,name,payload):self.name=name;self.payload=payload
    def read_text(self):return json.dumps(self.payload)
    def relative_to(self,root):return Path('research/codex_nov5_best_mix/public_evidence.json')

def main():
    evidence=json.loads((BASE/'public_evidence.json').read_text())
    scope=runpy.run_path(str(ROOT/'models/v2/nfl/predict_daily.py'))
    import v4_context
    def read_only_cache(name,url):
        if name.startswith('scoreboard_'):
            day=name.split('_')[1].replace('-','')
            return MemoryPath(name,evidence['nfl'][day]['payload'])
        if name.startswith('injuries_current_'):
            d=evidence['nfl']['injuries']['payload']
            return MemoryPath(name,dict(d,injuries=[dict(t,displayName=t['team']) for t in d['injuries']]))
        path=v4_context.CACHE/name
        return path if path.exists() else None
    v4_context.cached_get=read_only_cache
    g=scope['main'].__globals__
    data,games=g['load_current']()
    g['load_current']=lambda:(data.copy(),games.copy())
    g['cached_get']=read_only_cache
    def output(result):
        for p in result['players'].values():
            inp=p.pop('inputs',{})
            p['role_model_inputs']={k:inp.get(k) for k in ('snap_pct_L3','snap_pct_L8','target_share','form_L3','form_L5')}
            for m in p['markets'].values():
                m.pop('inputs',None)
                receipt=m.get('serving_receipt',{})
                receipt['features']={k:v for k,v in receipt.get('features',{}).items() if k in
                    ('snap3','attempts3','carries3','targets3','history_n')}
                m['serving_receipt']=receipt
            p['markets'].pop('targets6',None)
        result['context_sources']={k:{kk:vv for kk,vv in v.items() if kk not in ('cache',)} for k,v in result['context_sources'].items()}
        raw=json.dumps(result,separators=(',',':'),allow_nan=False)+'\n'
        if len(raw)>1_800_000:raise RuntimeError('Refusing oversized forecast receipt')
        path=BASE/f"forecast_nfl_{result['date']}.json"
        with path.open('x') as f:f.write(raw)
        return path
    g['write_forecast']=output
    for day in ('2026-11-08','2026-11-09'):
        sys.argv=['predict_daily.py','--date',day]
        scope['main']()
    print('Existing NFL recipe completed; max RSS KB',resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,flush=True)

if __name__=='__main__':main()
