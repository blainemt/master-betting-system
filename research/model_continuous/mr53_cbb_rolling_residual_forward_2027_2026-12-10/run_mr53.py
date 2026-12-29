import json,glob,numpy as np,pandas as pd
from scipy.stats import norm
SEED=20261210;B=2000;MINH=30;W=7
SH='research/cbb_track_2026-11-30/shadow/'
OUT='research/model_continuous/mr53_cbb_rolling_residual_forward_2027_2026-12-10/'
mr=json.load(open('research/model_continuous/mr51_cbb_rolling_night_residual_2026-12-10/results.json'))['fits']
F={s:mr[s] for s in ['2025','2026']}
COEF={'avg':{k:(F['2025'][k]+F['2026'][k])/2 for k in ['s','k2_7','k3_7']},
      'fit2025':{k:F['2025'][k] for k in ['s','k2_7','k3_7']},'fit2026':{k:F['2026'][k] for k in ['s','k2_7','k3_7']}}
# ---- forecasts
rows=[json.loads(l) for l in open(SH+'forecasts.jsonl')]
fc=pd.DataFrame(rows)
meta={'forecast_rows_total':len(fc)}
fc=fc[~fc.dry_run & fc.pacific_date.between('2026-12-01','2026-12-09')].copy()
meta['nondry_rows_dec1_9']=len(fc)
fc['obs']=pd.to_datetime(fc.observed_at,utc=True);fc['st']=pd.to_datetime(fc.start_utc,utc=True)
fc=fc[fc.obs<fc.st]
meta['rows_before_tip']=len(fc);
cnt=fc.groupby('game_id').size();meta['games_with_eligible_forecast']=int(len(cnt));meta['games_with_multiple_eligible']=int((cnt>1).sum());meta['max_forecasts_per_game']=int(cnt.max())
fc=fc.reset_index().sort_values(['game_id','obs','index']).groupby('game_id').tail(1).copy()
fc['night']=fc.st.dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d')
meta['night_vs_pacific_date_mismatch']=int((fc.night!=fc.pacific_date).sum())
# forecast ever existing (incl rows after tip only) for games with no pre-tip row
allg=pd.DataFrame(rows);allg=allg[~allg.dry_run&allg.pacific_date.between('2026-12-01','2026-12-09')]
meta['games_without_pretip_nondry_forecast']=int(len(set(allg.game_id)-set(fc.game_id)))
# ---- finals
ev={}
for p in sorted(glob.glob(SH+'scoreboards/scoreboard_cbb_*.json')):
    for e in json.load(open(p))['events']:
        c=e['competitions'][0];done=bool(c['status']['type']['completed'])
        try: sc={x['homeAway']:float(x['score']) for x in c['competitors']};ok=('home' in sc and 'away' in sc)
        except Exception: ok=False;sc={}
        rec=(done and ok,sc.get('home'),sc.get('away'),c['status']['type']['name'])
        k=int(e['id'])
        if k not in ev or (rec[0] and not ev[k][0]): ev[k]=rec
fc['fin']=fc.game_id.map(lambda g:ev.get(g,(False,))[0])
meta['forecast_games_no_scoreboard_event']=int((~fc.game_id.isin(ev.keys())).sum())
st=fc[~fc.fin].groupby(fc.game_id.map(lambda g:ev.get(g,(0,0,0,'NO_EVENT'))[3])).size();meta['not_scored_by_status']={k:int(v) for k,v in st.items()}
d=fc[fc.fin].copy()
d['a']=d.game_id.map(lambda g:ev[g][1]+ev[g][2])
d['e']=d.a-d.mean_total;d['e2']=d.a-d.v2_mean_total
d['wt']=1/d.sd_total**2
d=d.sort_values(['night','game_id']).reset_index(drop=True)
meta['n_games']=len(d);meta['n_nights']=int(d.night.nunique())
# ---- rolling feature (MR-51 roll_feature, single season)
def roll(df,col):
    n=df.groupby('night')[col].agg(['sum','count']).sort_index();ns=n['sum'].values;nc=n['count'].values
    cs=np.concatenate([[0],np.cumsum(ns)]);cc=np.concatenate([[0],np.cumsum(nc)]);val={};hist={}
    for i,nt in enumerate(n.index):
        lo=max(0,i-W);S=cs[i]-cs[lo];C=cc[i]-cc[lo]
        if C>=MINH: val[nt]=S/C;hist[nt]=True
        else: val[nt]=0.0;hist[nt]=False
    return df.night.map(val).values,df.night.map(hist).values.astype(bool)
d['x'],d['h']=roll(d,'e');d['x2'],d['h2']=roll(d,'e2')
def nll(a,mu,sd): return 0.5*np.log(2*np.pi*sd**2)+(a-mu)**2/(2*sd**2)
def crps(a,mu,sd):
    z=(a-mu)/sd;return sd*(z*(2*norm.cdf(z)-1)+2*norm.pdf(z)-1/np.sqrt(np.pi))
def arms(mt,x,h,P):
    return {'M0':mt,'M1':mt+P['s'],'M2_7':mt+P['k2_7']*np.where(h,x,0.0),'M3_7':mt+P['s']+P['k3_7']*np.where(h,x-P['s'],0.0)}
def boot(day,v):
    g=pd.DataFrame({'n':day,'v':v}).groupby('n').v.agg(['sum','count']).values
    r=np.random.default_rng(SEED);idx=r.integers(0,len(g),(B,len(g)))
    s=g[idx,0].sum(1)/g[idx,1].sum(1)
    return [float(g[:,0].sum()/g[:,1].sum())]+np.percentile(s,[2.5,97.5]).tolist()
a=d.a.values;sd=d.sd_total.values;night=d.night.values;h=d.h.values
res={'meta':meta,'coef':COEF}
def score(mt,x,hh,P,sub=None):
    M=arms(mt,x,hh,P);N={k:nll(a,v,sd) for k,v in M.items()};C={k:crps(a,v,sd) for k,v in M.items()}
    m=np.ones(len(a),bool) if sub is None else sub
    o={'mean_nll':{k:float(v[m].mean()) for k,v in N.items()}}
    for X in ['M1','M2_7','M3_7']:
        for Y in ['M0','M1']:
            if X==Y: continue
            o[f'nll_{X}_vs_{Y}']=boot(night[m],(N[Y]-N[X])[m])
            o[f'crps_{X}_vs_{Y}']=boot(night[m],(C[Y]-C[X])[m])
    return o
for nm,P in COEF.items():
    res['primary_mean_total_'+nm]=score(d.mean_total.values,d.x.values,d.h.values,P)
res['history_games_only_avg']=score(d.mean_total.values,d.x.values,d.h.values,COEF['avg'],sub=d.h.values)
res['v2_mean_total_descriptive_avg']=score(d.v2_mean_total.values,d.x2.values,d.h2.values,COEF['avg'])
# oracle (in-sample)
e=d.e.values;w=d.wt.values;x=np.where(d.h,d.x,0.0)
k_or=float((w*x*e).sum()/(w*x*x).sum());s_or=float((w*e).sum()/w.sum())
xs=np.where(d.h,d.x-s_or,0.0);k3_or=float((w*xs*(e-s_or)).sum()/(w*xs*xs).sum())
res['oracle_in_sample']={'k2_7':k_or,'s':s_or,'k3_7':k3_or,**score(d.mean_total.values,d.x.values,d.h.values,{'s':s_or,'k2_7':k_or,'k3_7':k3_or})}
# by night
bn=[]
for nt,g in d.groupby('night'):
    bn.append({'night':nt,'n':len(g),'mean_e':float(g.e.mean()),'sd_e':float(g.e.std()),'mean_e_v2':float(g.e2.mean()),'x_used':float(g.x.iloc[0]) if g.h.iloc[0] else None,'history':bool(g.h.iloc[0]),'mean_total_avg':float(g.mean_total.mean()),'mean_actual':float(g.a.mean())})
res['by_night']=bn
res['mean_e']={'all':float(d.e.mean()),'se_night_boot':boot(night,e)[1:],'v2':float(d.e2.mean()),'weighted':float((w*e).sum()/w.sum()),'std_game':float(d.e.std())}
# persistence: night-level lag-1 corr of mean e
nm_=pd.DataFrame(bn);res['night_lag1_corr_mean_e']=float(np.corrcoef(nm_.mean_e.values[1:],nm_.mean_e.values[:-1])[0,1]) if len(nm_)>2 else None
# Kalshi implied median
q=pd.DataFrame([json.loads(l) for l in open(SH+'quotes.jsonl') if '"family": "total"' in l])
q=q[~q.dry_run];q['obs']=pd.to_datetime(q.observed_at,utc=True);q['st']=pd.to_datetime(q.start_utc,utc=True);q=q[q.obs<q.st]
q=q.sort_values('obs').groupby('ticker').tail(1)
med={}
for gid,g in q.groupby('game_id'):
    g=g.dropna(subset=['floor_strike','mid']).sort_values('floor_strike');K=g.floor_strike.values;Mi=g.mid.values
    if len(K)<2 or not(Mi.max()>=0.5>=Mi.min()): continue
    # over-prob decreasing in strike; find bracket
    for i in range(len(K)-1):
        if Mi[i]>=0.5>=Mi[i+1]:
            med[gid]=float(K[i]+(Mi[i]-0.5)/(Mi[i]-Mi[i+1])*(K[i+1]-K[i]) if Mi[i]!=Mi[i+1] else (K[i]+K[i+1])/2);break
d['kmed']=d.game_id.map(med);ks=d.kmed.notna().values
kc={'n_games_with_implied_median':int(ks.sum())}
if ks.sum()>=100:
    Mm=arms(d.mean_total.values,d.x.values,d.h.values,COEF['avg']);Nk=nll(a,d.kmed.fillna(0).values,sd)
    kc['mean_nll']={'kalshi_median':float(Nk[ks].mean()),'M0':float(nll(a,Mm['M0'],sd)[ks].mean()),'M2_7':float(nll(a,Mm['M2_7'],sd)[ks].mean())}
    kc['mean_actual_minus_kalshi_median']=float((a-d.kmed.values)[ks].mean())
    kc['kmed_minus_M0_mean']=float((d.kmed.values-d.mean_total.values)[ks].mean())
    kc['M0_minus_kalshi_nll']=boot(night[ks],(nll(a,Mm['M0'],sd)-Nk)[ks])
    kc['M2_7_minus_kalshi_nll']=boot(night[ks],(nll(a,Mm['M2_7'],sd)-Nk)[ks])
else: kc['status']='unavailable (<100 games)'
res['kalshi_proxy_close']=kc
# verdict
p=res['primary_mean_total_avg']['nll_M2_7_vs_M0'];p1=res['primary_mean_total_avg']['nll_M2_7_vs_M1']
v='FORWARD SUPPORT' if p[0]>=0.001 else ('FAIL' if p[0]<=0 else 'INCONCLUSIVE')
res['verdict']={'label':v,'vs_M0':p,'vs_M1':p1,'ci_backed':bool(p[1]>0),'support_vs_M0_only_level_shift':bool(v=='FORWARD SUPPORT' and p1[0]<=0)}
json.dump(res,open(OUT+'results.json','w'),indent=1)
d[['game_id','night','a','mean_total','v2_mean_total','sd_total','e','x','h','start_utc','observed_at']].to_csv(OUT+'game_level.csv',index=False)
print(json.dumps(res,indent=1))
