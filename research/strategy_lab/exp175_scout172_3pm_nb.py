# Exp 175: scout-172 shrunk-NB 3PM floors on 2026-27 holdout. Read-only; fetches public ESPN API.
import json, os, time, datetime as dt, urllib.request, concurrent.futures as cf
import numpy as np, pandas as pd
from scipy.stats import poisson, nbinom
OUT='research/strategy_lab'; CACHE='/workspace/strategy_lab_cache/exp175_espn_nba'; os.makedirs(CACHE,exist_ok=True)
def get(url, path):
    if os.path.exists(path): return json.load(open(path))
    for i in range(4):
        try:
            d=json.load(urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=30)); json.dump(d,open(path,'w')); return d
        except Exception as e: time.sleep(2+i*3); err=e
    raise err
ev=[]
d0=dt.date(2026,10,20)
while d0<=dt.date(2026,12,2):
    s=d0.strftime('%Y%m%d'); sb=get(f'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={s}',f'{CACHE}/sb_{s}.json')
    for e in sb.get('events',[]):
        st=e['competitions'][0]['status']['type']
        if st.get('completed') and e.get('season',{}).get('type',2) in (2,): ev.append((e['id'],str(d0)))
    d0+=dt.timedelta(days=1)
print('final regular-season events', len(ev))
def summ(x):
    gid,date=x; return gid,date,get(f'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event={gid}',f'{CACHE}/sum_{gid}.json')
rows=[]
with cf.ThreadPoolExecutor(6) as ex:
    for gid,date,d in ex.map(summ,ev):
        for tm in d.get('boxscore',{}).get('players',[]):
            for st in tm.get('statistics',[]):
                keys=st.get('keys') or st.get('names'); 
                for a in st.get('athletes',[]):
                    pid=int(a['athlete']['id']); stats=a.get('stats') or []
                    dnp=1 if (a.get('didNotPlay') or not stats) else 0
                    r={'gid':int(gid),'pid':pid,'date':date,'dnp':dnp,'min':np.nan,'tpm':np.nan,'tpa':np.nan,'season':2026}
                    if not dnp:
                        kv=dict(zip(keys,stats))
                        try:
                            r['min']=float(kv.get('minutes',0) or 0)
                            k3=[k for k in kv if k.startswith('threePointFieldGoalsMade')][0]
                            m_,a_=kv[k3].split('-'); r['tpm']=float(m_); r['tpa']=float(a_)
                        except Exception: r['dnp']=1
                        if r['dnp']==0 and r['min']==0: r['dnp']=1
                    rows.append(r)
new=pd.DataFrame(rows).drop_duplicates(['gid','pid'])
print('2026-27 player rows', len(new), 'played', int((new.dnp==0).sum()), 'games', new.gid.nunique(), 'dates', new.date.nunique())
old=pd.read_pickle('data/nba_factors/player_features.pkl')
old=old[old.season<2026][['gid','pid','date','dnp','min','tpm','tpa','season']]
old['date']=old.date.astype(str)
old['pid']=old.pid.astype(str).astype(int); old['gid']=old.gid.astype(str).astype(int)  # fix: pkl ids are strings; without this 2026 rows did not chain to history
df=pd.concat([old,new]).sort_values(['pid','date','gid']).reset_index(drop=True)
g=df[df.dnp==0].copy(); gb=g.groupby('pid')
g['n_prior']=gb.cumcount()
g['p_3pa10']=gb['tpa'].transform(lambda s: s.shift(1).rolling(10,min_periods=10).mean())
g['tpa_exp']=gb['tpa'].transform(lambda s: s.shift(1).expanding().mean())
g['min_ewm10']=gb['min'].transform(lambda s: s.shift(1).ewm(halflife=5).mean())
cm=gb['tpm'].transform(lambda s: s.shift(1).cumsum()).fillna(0); ca=gb['tpa'].transform(lambda s: s.shift(1).cumsum()).fillna(0)
g['p_3p_long']=(cm+200*0.362)/(ca+200)
# sanity vs file on 2025
chk=pd.read_pickle('data/nba_factors/player_features.pkl'); chk=chk[(chk.season==2025)&(chk.dnp==0)][['gid','pid','min_ewm10','p_3pa10','p_3p_long']].astype({'gid':str,'pid':str}).astype({'gid':int,'pid':int})
mm=g.merge(chk,on=['gid','pid'],suffixes=('','_f'))
for c in ['min_ewm10','p_3pa10','p_3p_long']:
    x=mm[[c,c+'_f']].dropna(); print('feature check 2025',c,'MAE',round((x[c]-x[c+'_f']).abs().mean(),4),'n',len(x))
s=g[(g.season==2026)&(g.min_ewm10>=28)&(g.n_prior>=10)&g.p_3pa10.notna()].copy()
print('holdout rows', len(s), 'players', s.pid.nunique(), 'dates', s.date.nunique(), s.date.min(), s.date.max())
lam0=(s.p_3pa10*s.p_3p_long).values; lam1=((0.594*s.p_3pa10+0.414*s.tpa_exp)*s.p_3p_long).values
lam1=np.maximum(lam1,1e-9); lam0=np.maximum(lam0,1e-9)
r=lam1/(1.163-1); pnb=r/(r+lam1)
P={('naive',1):1-poisson.cdf(0,lam0),('naive',2):1-poisson.cdf(1,lam0),('nb',1):1-nbinom.cdf(0,r,pnb),('nb',2):1-nbinom.cdf(1,r,pnb)}
Y={1:(s.tpm>=1).values.astype(float),2:(s.tpm>=2).values.astype(float)}
dates=s.date.values; ud=np.unique(dates); idx={d:np.where(dates==d)[0] for d in ud}
rng=np.random.default_rng(175); B=[np.concatenate([idx[d] for d in rng.choice(ud,len(ud))]) for _ in range(2000)]
def ll(p,y): p=np.clip(p,1e-6,1-1e-6); return -(y*np.log(p)+(1-y)*np.log(1-p))
res={}
for k in [1,2]:
    for mdl in ['naive','nb']:
        p=P[(mdl,k)]; y=Y[k]
        for thr in [0.80,0.90]:
            m=p>=thr
            if m.sum()==0: continue
            gap=p[m].mean()-y[m].mean()
            bs=[ (p[b][m[b]].mean()-y[b][m[b]].mean()) for b in B if m[b].sum()>0]
            res[f'{mdl}_k{k}_p>={thr}']=dict(n=int(m.sum()),pred=round(float(p[m].mean()),4),real=round(float(y[m].mean()),4),gap_pp=round(100*gap,2),gap_ci_pp=[round(100*float(np.percentile(bs,2.5)),2),round(100*float(np.percentile(bs,97.5)),2)])
    d=ll(P[('nb',k)],Y[k])-ll(P[('naive',k)],Y[k])
    bs=[d[b].mean() for b in B]
    res[f'logloss_k{k}']=dict(naive=round(float(ll(P[('naive',k)],Y[k]).mean()),5),nb=round(float(ll(P[('nb',k)],Y[k]).mean()),5),diff_nb_minus_naive=round(float(d.mean()),5),ci=[round(float(np.percentile(bs,2.5)),5),round(float(np.percentile(bs,97.5)),5)])
# high-volume subgroup as in scout claim
hv=s.p_3pa10.values>=7
for k in [1,2]:
    res[f'hv7+_k{k}']=dict(n=int(hv.sum()),real=round(float(Y[k][hv].mean()),4),naive=round(float(P[('naive',k)][hv].mean()),4),nb=round(float(P[('nb',k)][hv].mean()),4))
k1=res['nb_k1_p>=0.8']; K1=abs(k1['gap_pp'])>1.5
K2=not(res['logloss_k1']['diff_nb_minus_naive']<0 and res['logloss_k2']['diff_nb_minus_naive']<0)
res['K1_kill']=bool(K1); res['K2_kill']=bool(K2); res['VERDICT']='KILLED' if (K1 or K2) else 'SURVIVES (calibration only; not a betting edge)'
res['meta']=dict(rows=len(s),dates=int(len(ud)),start=str(s.date.min()),end=str(s.date.max()))
json.dump(res,open(OUT+'/exp175_scout172_results.json','w'),indent=1)
print(json.dumps(res,indent=1))
