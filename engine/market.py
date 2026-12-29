"""Pure quote transformations and frozen E3/E4 selectors."""
import numpy as np
import pandas as pd
from scipy.optimize import brentq
from models.lab.kalshi_alt import fair_probability, artifact, bucket

KEY=['event_id','market','pid','line']
PLAYER=['event_id','market','pid']


def no_vig(over,under,method='power'):
    """Fair over probability from decimal prices. Default 'power' (matches news_opp.power_devig and the rest of the
    code; proportional over-shrinks favorites/longshots). Pass method='proportional' only for legacy comparisons."""
    a,b=np.broadcast_arrays(1/np.asarray(over,float),1/np.asarray(under,float))
    if method=='proportional': return a/(a+b)
    if method!='power': raise ValueError(method)
    return np.array([x**brentq(lambda k:x**k+y**k-1,1e-8,1000) for x,y in zip(a.ravel(),b.ravel())]).reshape(a.shape)


def loo_consensus(group):
    """Return over probabilities indexed like group; own book never votes."""
    return pd.Series([group.loc[group.book!=b,'p_over_nv'].median() for b in group.book],index=group.index)


def median_prices(d):
    return d.groupby(KEY,as_index=False).agg(median_over=('over_dec','median'),median_under=('under_dec','median'))


def _finish(d,tau):
    if d.empty:
        return d.assign(side=pd.Series(dtype=bool),win=pd.Series(dtype=bool),price=pd.Series(dtype=float),edge=pd.Series(dtype=float),control_price=pd.Series(dtype=float))
    over=d.p_fair*d.over_dec-1; under=(1-d.p_fair)*d.under_dec-1
    d=d.copy(); d['side']=over>=under; d['edge']=np.maximum(over,under)
    d['price']=np.where(d.side,d.over_dec,d.under_dec)
    d['win']=d.y.eq(d.side.astype(int))
    d['control_price']=np.where(d.side,d.median_over,d.median_under)
    d['p_model']=np.where(d.side,d.p_fair,1-d.p_fair)
    d=d.loc[d.edge>=tau]
    return d.sort_values(['edge','book','line'],ascending=[False,True,True],kind='stable').drop_duplicates(PLAYER).reset_index(drop=True)


def outlier_bets(quotes_df,tau):
    d=quotes_df.copy()
    d=d.loc[np.isfinite(d.over_dec)&np.isfinite(d.under_dec)&(d.over_dec>1)&(d.under_dec>1)]
    if d.duplicated(KEY+['book']).any(): raise ValueError('duplicate book per contract')
    counts=d.groupby(KEY).book.transform('nunique'); d=d.loc[counts>=4].copy()
    # At each book rank the median after deleting that book's observation.
    fair=pd.Series(index=d.index,dtype=float)
    for _,g in d.groupby(KEY,sort=False):
        v=g.p_over_nv.to_numpy(); order=np.argsort(v,kind='stable'); n=len(v)
        rank=np.empty(n,int);rank[order]=np.arange(n)
        positions=[(n-2)//2,(n-1)//2]
        fair.loc[g.index]=sum(v[order[k+(rank<=k)]] for k in positions)/2
    d['p_fair']=fair
    d=d.merge(median_prices(d),on=KEY,how='left')
    return _finish(d,tau)


def offstrike_bets(quotes_df,tau,league=None):
    """Return (bets, coverage); missing artifact keys are counted per quote."""
    if league is None:
        if 'sport' not in quotes_df or quotes_df.sport.nunique()!=1: raise ValueError('league required')
        league=quotes_df.sport.iloc[0]
    d=quotes_df.loc[quotes_df.season>=2025].copy()
    params=artifact()['parameters']
    anchors=d.groupby(KEY,as_index=False).agg(n=('book','nunique'),p=('p_over_nv','median'))
    anchors['distance']=(anchors.p-.5).abs()
    anchors=anchors.sort_values(['n','distance','line'],ascending=[False,True,True]).drop_duplicates(PLAYER)
    anchors=anchors.loc[anchors.n>=3,PLAYER+['line','p']].rename(columns={'line':'main','p':'anchor_p'})
    c=d.merge(anchors,on=PLAYER)
    c=c.loc[(c.line!=c.main)&((c.line-c.main).abs()<=3)].copy()
    eligible=len(c)
    c['artifact_key']=[f'{league}|PROP:{m}|{bucket(l)}' for m,l in zip(c.market,c.main)]
    missing=int((~c.artifact_key.isin(params)).sum())
    c=c.loc[c.artifact_key.isin(params)].copy()
    fairs=[]
    for key,g in c.groupby(KEY,sort=False):
        r=g.iloc[0]
        p,_=fair_probability(league,'PROP:'+r.market,r.line,r.main,r.anchor_p,params[r.artifact_key]['dispersion'])
        fairs.append(dict(zip(KEY,key),p_fair=p))
    if fairs: c=c.merge(pd.DataFrame(fairs),on=KEY)
    c=c.merge(median_prices(c),on=KEY,how='left')
    return _finish(c,tau),dict(eligible_quotes=eligible,missing_dispersion_quotes=missing)
