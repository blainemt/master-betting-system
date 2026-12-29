#!/usr/bin/env python3
"""Strictly as-of player stat forecasts. Research/shadow only; no betting wiring."""
import os
os.environ.setdefault('HF_HOME','/workspace/envs/hf_cache')
os.environ.setdefault('TOKENIZERS_PARALLELISM','false')
import numpy as np
from statsforecast.models import AutoETS, AutoTheta, AutoARIMA

QUANTILES=[.1,.2,.3,.4,.5,.6,.7,.8,.9]

def history_before(frame, pid, stat, date):
    """Require chronological date strings and exclude DNP rows when minutes exist."""
    rows=frame[(frame.pid.astype(str)==str(pid)) & (frame.date.astype(str)<str(date))]
    if 'opportunity' in rows: rows=rows[rows.opportunity>0]
    return rows.sort_values(['date','gid'])[stat].dropna().to_numpy(dtype=float)

def past_residuals(values):
    v=np.asarray(values,float)
    return np.array([v[i]-np.mean(v[max(0,i-10):i]) for i in range(5,len(v))],float)

def residual_probability(values, mean, k):
    e=past_residuals(values)
    if not len(e):
        v=np.asarray(values,float)
        return float(((v>=k).sum()+.5)/(len(v)+1)) if len(v) else None
    # Jeffreys smoothing prevents unjustified certainty with a small history.
    return float(((e+mean>=k).sum()+.5)/(len(e)+1))

def cdf_probability(quantiles,k):
    q=np.maximum.accumulate(np.asarray(quantiles,float))
    # Continuous model quantiles, with continuity correction for integer counts.
    # Quantiles do not identify either tail; truncate at 0.1 and 0.9.
    return float(np.clip(1-np.interp(k-.5,q,QUANTILES,left=.1,right=.9),.01,.99))

def classical(values,k):
    v=np.asarray(values,float); fallback=float(v[-10:].mean())
    means={}; probs={}
    for name,ctor in [('autoets',lambda:AutoETS(season_length=1,model='ZZZ')),('autotheta',lambda:AutoTheta(season_length=1)),('autoarima',lambda:AutoARIMA(season_length=1))]:
        try:
            if len(v)<10: raise ValueError('short series')
            mean=float(ctor().forecast(y=v,h=1)['mean'][0])
            if not np.isfinite(mean): raise ValueError('invalid mean')
        except Exception: mean=fallback
        means[name]=mean; probs[name]=residual_probability(v,mean,k)
    return means,probs

def chronos_batch(contexts, model_name, batch_size=32):
    import torch
    from chronos import BaseChronosPipeline
    torch.set_num_threads(min(4,os.cpu_count() or 1))
    pipe=BaseChronosPipeline.from_pretrained(model_name,device_map='cpu',local_files_only=True)
    out=[]
    for start in range(0,len(contexts),batch_size):
        x=[torch.tensor(v[-128:],dtype=torch.float32) for v in contexts[start:start+batch_size]]
        q,m=pipe.predict_quantiles(x,prediction_length=1,quantile_levels=QUANTILES)
        for a,b in zip(q,m):
            out.append((np.asarray(a.detach().cpu()).reshape(-1).tolist(),float(np.asarray(b.detach().cpu()).reshape(-1)[0])))
    return out
