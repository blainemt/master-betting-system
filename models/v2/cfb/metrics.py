"""Paired event-cluster scoring; directions share contracts, not sample size."""
import numpy as np
import pandas as pd

def reliability(y,p):
    y=np.asarray(y);p=np.asarray(p);bins=np.minimum((p*10).astype(int),9)
    out=[];ece=0.
    for i in range(10):
        mask=bins==i;n=int(mask.sum());pred=float(p[mask].mean()) if n else None;obs=float(y[mask].mean()) if n else None
        out.append(dict(lo=i/10,hi=(i+1)/10,n=n,pred=pred,obs=obs))
        if n:ece+=n/len(y)*abs(pred-obs)
    return {'ece':ece,'deciles':out}

def losses(y,p):
    p=np.clip(p,.001,.999);return np.column_stack(((p-y)**2,-y*np.log(p)-(1-y)*np.log1p(-p)))

def bootstrap(groups,diffs,draws=5000):
    groups=np.asarray(groups);diffs=np.asarray(diffs);diffs=diffs[:,None] if diffs.ndim==1 else diffs
    ids,ix=np.unique(groups,return_inverse=True);counts=np.bincount(ix);sums=np.column_stack([np.bincount(ix,weights=diffs[:,j]) for j in range(diffs.shape[1])])
    rng=np.random.default_rng(10302026);values=[]
    for start in range(0,draws,100):
        take=rng.integers(0,len(ids),(min(100,draws-start),len(ids)))
        values.append(sums[take].sum(axis=1)/counts[take].sum(axis=1)[:,None])
    lo,hi=np.quantile(np.concatenate(values),[.025,.975],axis=0)
    return [{'gain':float(diffs[:,j].mean()),'lo':float(lo[j]),'hi':float(hi[j])} for j in range(diffs.shape[1])]

def evaluate(frame):
    y=frame.y_binary.to_numpy(float);p=frame.p.to_numpy(float);b=frame.p_baseline.to_numpy(float)
    gains=bootstrap(frame.event,losses(y,b)-losses(y,p))
    result={'n':len(frame),'games':int(frame.event.nunique()),'dates':int(frame.date.nunique()),'date_min':frame.date.min(),'date_max':frame.date.max(),'brier_gain':gains[0],'ll_gain':gains[1], 'baseline_brier':float(losses(y,b)[:,0].mean()),'candidate_brier':float(losses(y,p)[:,0].mean()),'baseline_ll':float(losses(y,b)[:,1].mean()),'candidate_ll':float(losses(y,p)[:,1].mean())}
    result['brier']=result['candidate_brier'];result['logloss']=result['candidate_ll']
    for side in ['More','Less']:
        yy,pp,bb=(y,p,b) if side=='More' else (1-y,1-p,1-b)
        result[side]={'before':reliability(yy,bb),'after':reliability(yy,pp)}
        # All rows from each event retain their paired selection indicator/score contribution.
        nframe=frame[['event','date']].copy();nframe['y']=yy;nframe['p']=pp;nframe['b']=bb
        indices0=nframe.sort_values('b',ascending=False,kind='stable').groupby('date').head(20).index
        indices1=nframe.sort_values('p',ascending=False,kind='stable').groupby('date').head(20).index
        nframe['s0']=nframe.index.isin(indices0).astype(int);nframe['s1']=nframe.index.isin(indices1).astype(int)
        # Bootstrap ratios separately because a resampled game may change selected denominators.
        ag=nframe.assign(w0=nframe.y*nframe.s0,w1=nframe.y*nframe.s1).groupby('event')[['s0','s1','w0','w1']].sum().to_numpy()
        rng=np.random.default_rng(10302026);delta=[]
        for start in range(0,5000,100):
            a=ag[rng.integers(0,len(ag),(100,len(ag)))].sum(axis=1)
            valid=(a[:,0]>0)&(a[:,1]>0);delta.extend((a[valid,3]/a[valid,1]-a[valid,2]/a[valid,0]).tolist())
        ci=np.quantile(delta,[.025,.975])
        result[side]['top20']={'before':float(yy[nframe.s0.to_numpy()==1].mean()),'after':float(yy[nframe.s1.to_numpy()==1].mean()),'gain_ci':ci.tolist()}
    result['loss_pass']=all(g['lo']>0 for g in gains)
    return result
