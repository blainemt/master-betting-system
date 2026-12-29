# Scout 190: read-only. Does the snapshot lead time (commence - snapshot_ts) of the main line change kalshi_alt NB alt-floor calibration? Also tip-time slot.
import json, pandas as pd, numpy as np
exec(open('research/web_scout/scout183_real_mainline_alt.py').read().split("tr=d[")[0])
qa=pd.read_pickle('data/engine/quotes_nba.pkl'); qa=qa[(qa.market=='player_points')&(qa.modal)].copy()
qa['lead_h']=(pd.to_datetime(qa.commence,utc=True)-pd.to_datetime(qa.snapshot_ts,utc=True)).dt.total_seconds()/3600
qa['tip_pt_h']=pd.to_datetime(qa.commence,utc=True).dt.tz_convert('America/Los_Angeles').dt.hour
ld=qa.groupby(['gid','pid']).agg(lead_h=('lead_h','median'),tip=('tip_pt_h','first')).reset_index()
print('lead_h quantiles',ld.lead_h.quantile([0,.05,.25,.5,.75,.95,1]).round(2).to_dict())
d=d.merge(ld,on=['gid','pid'],how='left')
P=json.load(open('models/lab/artifacts/kalshi_alt_dispersion.json'))['parameters']
art={k.split('|')[-1]:v['dispersion'] for k,v in P.items() if k.startswith('nba|PROP:player_points|')}
def rart(l): lo=int(l//10*10); return art.get(f'{lo}:{lo+10}')
t0=d[d.season>=2024].copy(); t0['r']=t0.line.map(rart); t0=t0[t0.r.notna()]
t0['mu']=[solve_mu(l,p,r) for l,p,r in zip(t0.line,t0.p,t0.r)]; t0=t0[t0.mu.notna()]
out=[]
for off in range(1,13):
    t=t0.copy(); t['thr']=np.floor(t.line)+1-off; t=t[t.thr>=1]; t['pm']=sf(t.thr.values,t.mu.values,t.r.values); t['y']=(t.actual>=t.thr).astype(int); out.append(t)
a=pd.concat(out); a=a[(a.pm>=0.80)&(a.pm<0.999)].copy()
a['g']=np.where(a.line<15,'role','star')
a['leadb']=pd.cut(a.lead_h,[-99,0.25,1,3,8,99],labels=['<15m','15m-1h','1-3h','3-8h','8h+'])
a['slot']=np.select([a.tip<=16,a.tip<=17],['early(<=4pm PT)','5pm PT'],'late(6pm+ PT)')
def tab(x,keys):
    rows=[]
    for k,gr in x.groupby(keys,observed=True):
        gg=gr.groupby('gid').apply(lambda z: pd.Series(dict(e=(z.y-z.pm).sum(),n=len(z))))
        gap=gg.e.sum()/gg.n.sum(); G=len(gg)
        se=np.sqrt(((gg.e-gap*gg.n)**2).sum())/gg.n.sum()*np.sqrt(G/(G-1)) if G>1 else np.nan
        rows.append(dict(key=k,n=len(gr),games=G,p=round(gr.pm.mean(),4),hit=round(gr.y.mean(),4),gap=round(gap,4),se=round(se,4)))
    return pd.DataFrame(rows).to_string(index=False)
print('\n== lead time x group'); print(tab(a,['leadb','g']))
print('\n== lead time x group by season'); print(tab(a,['season','leadb','g']))
print('\n== tip slot (PT) x group'); print(tab(a,['slot','g']))
