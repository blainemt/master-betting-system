#!/usr/bin/env python3
"""Preregistered exposed-slice book-drift diagnostic; no order execution."""
from pathlib import Path
from datetime import datetime, timezone
import hashlib, json, math
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.stats import binomtest

D = Path(__file__).resolve().parent
qp = D.parent / 'round_1/discovery_quotes.parquet'
sp = D.parent / 'round_14/discovery_slice.csv.gz'
H = {'6h': 360, '2h': 120, '60m': 60, '15m': 15}
RULES = ('mid', 'mid-1c', 'mid-2c', 'bid+1c')

def sha(p):
    h = hashlib.sha256()
    with p.open('rb') as f:
        for block in iter(lambda: f.read(1048576), b''): h.update(block)
    return h.hexdigest()

lo = datetime(2026, 11, 17, 8, tzinfo=timezone.utc)
hi = datetime(2026, 11, 20, 8, tzinfo=timezone.utc)
q = pq.read_table(qp, columns=['id','ticker','game','time','tip','yes_bid','yes_ask','yes_ask_size'], filters=[('tip','>=',lo),('tip','<',hi)]).to_pandas()
q = q.sort_values(['ticker','time','id']).drop_duplicates(['ticker','time'], keep='last')
x = pd.read_csv(sp, dtype={'game':str})
x = x[x.date.isin(['2026-11-17','2026-11-18','2026-11-19']) & x.side.eq('yes')].copy()
assert not x.duplicated(['ticker','side','horizon','rule']).any()
qs = {t:g for t,g in q.groupby('ticker',sort=False)}
rows = []
errors = {}
def err(k): errors[k] = errors.get(k,0)+1
for v in x.itertuples(index=False):
    g=qs.get(v.ticker)
    if g is None: err('no_quotes'); continue
    if g.game.nunique()!=1 or str(g.game.iloc[0])!=str(v.game) or g.tip.nunique()!=1: err('game_tip'); continue
    tip = pd.Timestamp(g.tip.iloc[0]); target=tip-pd.Timedelta(minutes=H[v.horizon]); expiry=tip-pd.Timedelta(seconds=60)
    t = pd.DatetimeIndex(g.time).as_unit("ns").asi8 / 1e9
    tar=target.timestamp(); end=expiry.timestamp(); i=int(np.searchsorted(t,tar,side='right')-1)
    if i<0: err('no_initial');continue
    age=tar-t[i]
    if not 0<=age<=1800: err('age');continue
    bid=float(g.yes_bid.iloc[i]); ask=float(g.yes_ask.iloc[i])
    if not (np.isfinite(bid) and np.isfinite(ask) and 0<=bid<=ask<=1): err('invalid_initial_book');continue
    mid=(bid+ask)/2
    price=math.floor(({'mid':mid,'mid-1c':mid-.01,'mid-2c':mid-.02,'bid+1c':bid+.01}[v.rule]+1e-9)*100)/100
    if not (np.isclose(mid,v.mid,atol=1e-8) and np.isclose(ask,v.ask,atol=1e-8) and np.isclose(price,v.price,atol=1e-8)): err('price_mismatch');continue
    j=int(np.searchsorted(t,tar,side='right'))
    next_ask=None; delay=None
    if j>=len(t): reason='no_next'
    else:
        delay=float(t[j]-tar)
        if t[j]>=end: reason='post_expiry'
        elif delay>900: reason='late_over_15m'
        else:
            a=float(g.yes_ask.iloc[j]); depth=float(g.yes_ask_size.iloc[j])
            if not(np.isfinite(a) and 0<=a<=1 and np.isfinite(depth) and depth>0): reason='invalid_next_ask_or_depth'
            else: reason='comparable'; next_ask=a
    rows.append(dict(ticker=v.ticker,game=str(v.game),date=v.date,horizon=v.horizon,rule=v.rule,age=float(age),initial_ask=ask,price=price,reason=reason,next_ask=next_ask,delay=delay))
z=pd.DataFrame(rows)
assert len(z)>0 and not z.duplicated(['ticker','horizon','rule']).any()
# Cross-rule copies must agree on the actual initial and next observation.
for c in ('game','date','age','initial_ask','reason','next_ask','delay'):
    assert z.groupby(['ticker','horizon'])[c].nunique(dropna=False).max()<=1, c
u=z.drop_duplicates(['ticker','horizon']).copy()
rng=np.random.default_rng(130)
horizons=[]
for horizon in H:
    w=u[u.horizon.eq(horizon)]; c=w[w.reason.eq('comparable')].copy()
    r={'horizon':horizon,'n':int(len(w)),'games':int(w.game.nunique()),'reasons':{str(k):int(v) for k,v in w.reason.value_counts().items()},'comparable':int(len(c)),'comparable_games':int(c.game.nunique()),'p':1.0,'tested':False}
    if len(c):
        c['drift_cents']=(c.next_ask-c.initial_ask)*100
        a=c.drift_cents.to_numpy(); gm=c.groupby('game').drift_cents.mean().to_numpy()
        nz=gm[np.abs(gm)>1e-8]
        r.update(mean_cents=float(np.mean(a)), median_cents=float(np.median(a)), game_mean_cents=float(np.mean(gm)), rising=int((a>1e-8).sum()), falling=int((a< -1e-8).sum()), unchanged=int((np.abs(a)<=1e-8).sum()), initial_age_median_sec=float(c.age.median()), delay_median_sec=float(c.delay.median()), delay_max_sec=float(c.delay.max()), nonzero_games=int(len(nz)), ci95_cents=None)
        if len(gm)>=5:
            ix=rng.integers(0,len(gm),size=(10000,len(gm)));r['ci95_cents']=np.quantile(gm[ix].mean(axis=1),[.025,.975]).tolist()
        if len(nz)>=5:
            r['tested']=True; r['p']=float(binomtest(int((nz>0).sum()),len(nz),.5).pvalue)
    horizons.append(r)
ps=np.array([r['p'] for r in horizons]); m=len(ps); ix=np.argsort(ps,kind='stable')
for method,factor in [('bh',1),('by',sum(1/i for i in range(1,m+1)))]:
    qq=np.empty(m);qq[ix]=np.minimum(1,np.minimum.accumulate((ps[ix]*m*factor/np.arange(1,m+1))[::-1])[::-1])
    for r,v in zip(horizons,qq):r[method+'_q']=float(v)
cells=[]
for horizon in H:
    for rule in RULES:
        w=z[(z.horizon==horizon)&(z.rule==rule)]
        cell={'side':'yes','horizon':horizon,'rule':rule,'n':len(w)}
        for name,add in [('base',0),('stress',.01)]:
            p=w.price+add; valid=(p>=.01-1e-9)&(p<=.99+1e-9); comp=valid&w.reason.eq('comparable'); init=valid&(p>=w.initial_ask-1e-9); later=comp&(p>=w.next_ask-1e-9)
            cell[name]={'valid':int(valid.sum()),'initial_marketable':int(init.sum()),'comparable_valid':int(comp.sum()),'later_marketable':int(later.sum()),'initial_passive_later_marketable':int((later&~init).sum()),'initial_marketable_later_passive':int((comp&init&~later).sum())}
        cells.append(cell)
out={'prereg_commit':'7b52431ee','source_sha256':{'quotes':sha(qp),'decisions':sha(sp)},'quote_rows':len(q),'source_decisions':len(x),'reconstructed_rules':len(z),'unique_decisions':len(u),'games':int(u.game.nunique()),'errors':errors,'family_slots':4,'tests_run':sum(r['tested'] for r in horizons),'economic_slots':32,'economic_tests_run':0,'bootstrap_draws':10000,'seed':130,'horizons':horizons,'cells':cells}
(D/'results.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
print(json.dumps(out,indent=2,allow_nan=False))
