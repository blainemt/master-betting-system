"""Secondary, exploratory (PREREG section 8/10): rebounds, PLAIN vs MIX (frozen fit_params_reb.json), void treatment (b) only. Not in Holm."""
import json, os, numpy as np, pandas as pd
from mixlib import *
from boxlib import box, stats, D
rng=np.random.default_rng(20261203); B=2000
fp=json.load(open(f'{D}/fit_params_reb.json')); d,c=fp['d'],fp['c']; rr=art_r('player_rebounds')
P=pd.read_pickle(f'{D}/pin_rt_raw.pkl'); P=P[P.market=='PROP:player_rebounds'].copy()
ev=pd.read_pickle(f'{D}/anchors_F_snapshot.pkl')[['event_id','start']].drop_duplicates('event_id'); P=P.merge(ev,on='event_id')
P['ts']=pd.to_datetime(P.fetched_at,utc=True,format='ISO8601'); P['lead_h']=(pd.to_datetime(P.start,utc=True)-P.ts).dt.total_seconds()/3600; P=P[P.lead_h>=0]
pb=lambda a: 100/(a+100) if a>0 else -a/(100-a)
rows=[]
for (e,s,pl),g in P.groupby(['event_id','slot','player']):
    if g.line.nunique()!=1: continue
    o=g[g.selection=='over']; u=g[g.selection=='under']
    if len(o)!=1 or len(u)!=1: continue
    a,b=pb(o.price.iloc[0]),pb(u.price.iloc[0]); rows.append(dict(event_id=e,slot=s,player=pl,line=g.line.iloc[0],p=a/(a+b),lead_h=g.lead_h.iloc[0]))
A=pd.DataFrame(rows).sort_values('lead_h').groupby(['event_id','player'],as_index=False).head(1)
A=A[(A.line%1==.5)&A.p.between(.02,.98)].copy(); A['r']=A.line.map(rr); A=A[A.r.notna()].copy()
st=[]
for e,pl in zip(A.event_id,A.player):
    b=box(e); st.append(('nobox',{}) if b is None else stats(b,pl))
A['astat']=[s[0] for s in st]; A['reb']=[s[1].get('reb',np.nan) for s in st]; A['gid']=A.event_id
print('reb anchors',len(A),'games',A.gid.nunique(),A.astat.value_counts().to_dict())
A=A[A.astat=='ok'].reset_index(drop=True)
mu0=solve(A.line.values,A.p.values,A.r.values,0,1); mum=solve(A.line.values,A.p.values,A.r.values,d,c)
parts=[]
for off in range(1,13):
    t=A.copy(); t['mu0']=mu0; t['mum']=mum; t['k']=np.floor(t.line)+1-off; t=t[t.k>=1]
    t['p_plain']=nsf(t.k.values,t.mu0.values,t.r.values); t['p_mix']=msf(t.k.values,t.mum.values,t.r.values,d,c); parts.append(t)
L=pd.concat(parts); L['y']=(L.reb>=L.k).astype(float)
U=L[L.p_plain.between(.5,.999,inclusive='neither')&L.p_mix.between(.5,.999,inclusive='neither')].copy()
def gb(x,fn):
    G=x.groupby('gid').apply(fn); return G
def boot_ratio(num,den):
    n=len(num); idx=rng.integers(n,size=(B,n)); v=num.values[idx].sum(1)/np.maximum(den.values[idx].sum(1),1e-12); return v
out={'fit':fp,'nU':len(U),'games':int(U.gid.nunique())}
print('fit',fp,'U',len(U))
y=U.y
for a in ['plain','mix']: out[f'brier_{a}']=float(((U['p_'+a]-y)**2).mean()); out[f'll_{a}']=float((-(y*np.log(U['p_'+a])+(1-y)*np.log(1-U['p_'+a]))).mean())
U['dsq']=(U.p_mix-y)**2-(U.p_plain-y)**2; g=U.groupby('gid').agg(s=('dsq','sum'),n=('dsq','size')); v=boot_ratio(g.s,g.n); out['dBrier_mix_plain']=dict(diff=float(g.s.sum()/g.n.sum()),lo=float(np.percentile(v,2.5)),hi=float(np.percentile(v,97.5)))
print('Brier',{a:round(out[f'brier_{a}'],5) for a in ['plain','mix']},'dBrier mix-plain',out['dBrier_mix_plain'])
for a in ['plain','mix']:
    for nm,m in [('all',U['p_'+a]>=.8),('80-90',U['p_'+a].between(.8,.9,inclusive='left')),('90-95',U['p_'+a].between(.9,.95,inclusive='left')),('95+',U['p_'+a]>=.95)]:
        x=U[m].copy(); x['e']=x.y-x['p_'+a]; g=x.groupby('gid').agg(e=('e','sum'),n=('e','size')); v=boot_ratio(g.e,g.n)
        out[f'gap|{a}|{nm}']=dict(n=int(len(x)),games=int(len(g)),p=float(x['p_'+a].mean()),hit=float(x.y.mean()),gap=float(g.e.sum()/g.n.sum()),lo=float(np.percentile(v,2.5)),hi=float(np.percentile(v,97.5)))
        print(a,nm,{k:round(vv,4) if isinstance(vv,float) else vv for k,vv in out[f'gap|{a}|{nm}'].items()})
json.dump(out,open(f'{D}/results_reb.json','w'),indent=1)
