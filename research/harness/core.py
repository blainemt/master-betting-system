"""Point-in-time audit, purged date splits, proper scores and promotion gates.

No venue clients, writable database connections, or production imports belong here.
"""
from dataclasses import dataclass, asdict
from statistics import NormalDist
import hashlib
import json
import math
import re

import numpy as np
import pandas as pd

BUCKETS = (0., .35, .50, .65, .75, .85, .90, .95, .97, .99, 1.000001)
FORBIDDEN = re.compile(r'(^|_)(actual|target|final|closing|close|played|realized|result|postgame|y)($|_)')


def utc(values):
    # pandas 3 may preserve categorical dtype in to_datetime. Comparisons
    # between independent timestamp dictionaries must use actual datetimes.
    return pd.to_datetime(values.astype(object), utc=True, errors='raise', format='mixed')


@dataclass(frozen=True)
class Feature:
    name: str
    source: str
    available_at: str
    transform: str
    market_input: bool = False


def audit(frame, features, *, pure=True, require_live=False):
    """Every predictor needs its own source, transform and availability column.

    A shared cutoff column is valid only when it is the MAX over ALL inputs to
    those predictors. Contract strikes are metadata; their timestamp may equal
    capture time. All other feature timestamps must strictly precede capture.
    """
    required = {'row_id','event_id','sport','market','side','captured_at',
                'start_at','label_end','label_known_at','y','evidence','line'}
    missing = required - set(frame.columns)
    if missing:
        raise ValueError(f'missing evidence columns: {sorted(missing)}')
    if frame.row_id.duplicated().any():
        raise ValueError('duplicate row_id: deduplicate snapshots before scoring')
    times = {c: utc(frame[c])
             for c in ('captured_at','start_at','label_end','label_known_at')}
    if any(t.isna().any() for t in times.values()):
        raise ValueError('missing timestamp')
    if not (times['captured_at'] < times['start_at']).all():
        raise ValueError('pregame replay contains late captures')
    if not (times['label_end'] >= times['start_at']).all():
        raise ValueError('label interval ends before event')
    if not (times['label_known_at'] >= times['label_end']).all():
        raise ValueError('label known before event ended')
    if not frame.y.isin([0, 1]).all():
        raise ValueError('push/void/unresolved outcomes need separate settlement handling')
    if require_live and not frame.evidence.eq('observed_audited').all():
        raise ValueError('research/reconstructed evidence cannot certify a live model')
    seen = set()
    for f in features:
        if f.name in seen or not f.source or not f.transform:
            raise ValueError('feature manifest incomplete or duplicate')
        seen.add(f.name)
        if FORBIDDEN.search(f.name) or FORBIDDEN.search(f.source) or FORBIDDEN.search(f.transform):
            # Historical outcomes must be explicitly lagged, with a timestamp.
            if not f.transform.startswith('strict_prior:'):
                raise ValueError(f'forbidden post-event feature {f.name}')
        if pure and f.market_input:
            raise ValueError(f'market predictor {f.name} in pure model')
        if f.name not in frame or f.available_at not in frame:
            raise ValueError(f'missing predictor/provenance {f.name}')
        available = utc(frame[f.available_at])
        if available.isna().any():
            raise ValueError(f'missing availability for {f.name}')
        valid = available.le(times['captured_at']) if f.name == 'line' else available.lt(times['captured_at'])
        if not valid.all():
            raise ValueError(f'future/unverifiable feature {f.name}: {int((~valid).sum())} rows')
        if not np.isfinite(frame[f.name].to_numpy(dtype=float)).all():
            raise ValueError(f'nonfinite predictor {f.name}')
    return {'rows':len(frame), 'features':[asdict(f) for f in features],
            'evidence':frame.evidence.value_counts().to_dict(), 'passed':True}


def date_splits(frame, test_start, test_end, *, gap_days=2):
    """Expanding training, then calibration, conformal, selection and test.

    Earlier dates are partitioned 60/15/12.5/12.5 by distinct observed dates.
    Purge label intervals/late label publication; impose a calendar embargo at
    EVERY boundary. No future training is allowed, so right-side embargo is
    enforced by discarding all dates at/after the next boundary. Whole events
    stay in one partition even if captures span midnight.
    """
    capture = utc(frame.captured_at)
    start = pd.Timestamp(test_start, tz='UTC')
    end = pd.Timestamp(test_end, tz='UTC')
    days = sorted(capture[capture < start].dt.strftime('%Y-%m-%d').unique())
    if len(days) < 35:
        raise ValueError('at least 35 earlier distinct dates required')
    cuts = [pd.Timestamp(days[int(len(days)*q)], tz='UTC') for q in (.60,.75,.875)] + [start,end]
    left = pd.Timestamp.min.tz_localize('UTC')
    known = utc(frame.label_known_at)
    label_end = utc(frame.label_end)
    gap = pd.Timedelta(days=gap_days)
    partitions = {}
    names = ('train','calibration','conformal','selection','test')
    # Assign an event by its FIRST capture. Repeated daily forecasts cannot put
    # the same underlying outcome in both training and evaluation.
    event_first = capture.groupby([frame.sport,frame.event_id]).transform('min')
    for name,right in zip(names,cuts):
        upper = right if name == 'test' else right-gap
        mask = (capture >= left) & (capture < upper) & (event_first >= left)
        if name != 'test':
            mask &= (known < upper) & (label_end < upper)
        partitions[name] = np.flatnonzero(mask.to_numpy())
        left = right
    groups = [set(zip(frame.iloc[ix].sport,frame.iloc[ix].event_id)) for ix in partitions.values()]
    for i,a in enumerate(groups):
        if any(a & b for b in groups[i+1:]):
            raise ValueError('event overlaps partitions')
    if any(len(ix) < 20 for ix in partitions.values()):
        raise ValueError('empty/small date partition; do not fall back to random splits')
    return partitions, {'test_start':test_start,'test_end':test_end,'gap_days':gap_days,
        'boundaries':[t.isoformat() for t in cuts],
        'partitions':{k:{'n':len(ix), 'first':str(capture.iloc[ix].min()),
                         'last':str(capture.iloc[ix].max()),
                         'last_label_known':str(known.iloc[ix].max())} for k,ix in partitions.items()}}


def wilson(wins, n, alpha=.05):
    if not n:
        return [None,None]
    z = NormalDist().inv_cdf(1-alpha/2)
    p = wins/n; den = 1+z*z/n
    mid = (p+z*z/(2*n))/den
    half = z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/den
    return [max(0.,mid-half),min(1.,mid+half)]


def losses(y,p):
    p=np.asarray(p,dtype=float)
    y=np.asarray(y,dtype=float)
    if (p.ndim!=1 or y.ndim!=1 or p.shape!=y.shape or not np.isfinite(p).all()
            or not ((p>=0)&(p<=1)).all() or not np.isin(y,[0,1]).all()):
        raise ValueError('invalid scoring arrays')
    p=np.clip(p,1e-6,1-1e-6)
    return -(y*np.log(p)+(1-y)*np.log1p(-p))


def scores(y,p):
    y=np.asarray(y);p=np.asarray(p)
    if not len(y):
        return {'n':0,'log_loss':None,'brier':None,'ece':None}
    ll=losses(y,p);ece=0.
    for lo,hi in zip(BUCKETS[:-1],BUCKETS[1:]):
        sel=(p>=lo)&(p<hi)
        if sel.any(): ece += sel.mean()*abs(float(y[sel].mean()-p[sel].mean()))
    return {'n':len(y),'log_loss':float(ll.mean()),'brier':float(np.mean((p-y)**2)), 'ece':float(ece)}


def block_ci(values, blocks, *, seed=4401, samples=1000):
    """Resample whole UTC slate dates, preserving same-game/rung dependence.

    Ratio-of-sums estimates the row-weighted mean (same estimand as scores).
    Bounded loop keeps bootstrap memory O(number of dates).
    """
    d=pd.DataFrame({'value':values,'block':blocks}).groupby('block').value.agg(['sum','count'])
    if len(d)<2:
        return [None,None]
    rng=np.random.default_rng(seed);s=d['sum'].to_numpy();n=d['count'].to_numpy()
    boot=np.empty(samples)
    for i in range(samples):
        ix=rng.integers(0,len(d),len(d));boot[i]=s[ix].sum()/n[ix].sum()
    return [float(np.quantile(boot,.025)),float(np.quantile(boot,.975))]


def reliability(frame, p, *, min_games=200, alpha=.05, comparisons=1):
    """Wilson N uses one deterministic contract per event per bucket.

    One event may appear in different buckets, never twice within one. Results
    on correlated games/dates remain descriptive; require live audit and the
    date-block lower bound too. Multiplicity-adjust Wilson limits.
    """
    d=frame[['row_id','event_id','sport','market','side','y','evidence','captured_at']].copy()
    d['p']=p;out=[]
    for lo,hi in zip(BUCKETS[:-1],BUCKETS[1:]):
        a=d[(d.p>=lo)&(d.p<hi)]
        if not len(a): continue
        u=a.sort_values('row_id').drop_duplicates(['sport','event_id'])
        n=len(u);claim=float(u.p.mean());wins=int(u.y.sum())
        interval=wilson(wins,n,alpha/max(1,comparisons))
        ci=block_ci(u.y.to_numpy()-u.p.to_numpy(),u.captured_at.str[:10].to_numpy(),samples=300)
        gate=n>=min_games and interval[0]>=claim-.02 and ci[0] is not None and ci[0]>=-.02
        out.append({'lo':lo,'hi':min(hi,1.),'contracts':len(a),'independent_event_n':n,
                    'mean_p':float(a.p.mean()),'hit_rate':float(a.y.mean()),
                    'event_mean_p':claim,'event_hit_rate':wins/n,'wilson':interval,
                    'gap_date_ci95':ci,'statistical_gate':bool(gate),
                    'certified':bool(gate and u.evidence.eq('observed_audited').all())})
    return out


def grouped_scores(frame,p):
    out=[]
    for key,ix in frame.groupby(['sport','market','side'],observed=True).indices.items():
        d=frame.iloc[ix];q=np.asarray(p)[ix]
        out.append({'sport':key[0],'market':key[1],'side':key[2],**scores(d.y,q),
                    'reliability':reliability(d,q,comparisons=len(BUCKETS)-1)})
    return out


def promotion_gate(*,audit_ok,paired_loss_ci,tail_certified,roi_ci,clv_ci,prospective):
    checks={'point_in_time_audit':audit_ok,'prospective_frozen_rule':prospective,
            'beats_incumbent_log_loss':paired_loss_ci[1] is not None and paired_loss_ci[1]<0,
            'certified_tail':tail_certified,
            'positive_net_roi':roi_ci[0] is not None and roi_ci[0]>0,
            'positive_clv':clv_ci[0] is not None and clv_ci[0]>0}
    return {'promoted':all(checks.values()),'checks':checks,
            'reasons':[k for k,v in checks.items() if not v]}


def write_json(path,value):
    # Immutable research output: never silently overwrite an old experiment.
    with path.open('x') as f:
        json.dump(value,f,indent=2,allow_nan=False,default=lambda x:x.item() if isinstance(x,np.generic) else str(x))
        f.write('\n')


def sha256(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()
