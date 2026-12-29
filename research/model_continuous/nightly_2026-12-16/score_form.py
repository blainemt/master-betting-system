#!/usr/bin/env python3
"""Score frozen recent-form shift (prereg c84b07572, coefs fdb048a6a) on held-out 2026-27 and Kalshi tracker NBA props. Read-only."""
import json,unicodedata,re,numpy as np,pandas as pd
from scipy.stats import norm
from form_feat import build,STATS
FZ=json.load(open('frozen_form.json'))['fits']
X=pd.read_csv('nba2627_box.csv.gz',dtype={'gid':str,'pid':str});X['season']=2026
A=X[X['min'].fillna(0)>0].copy()
for c in ['pts','reb','ast','tpm']:A[c]=A[c].fillna(0)
F=build(A);F['gid']=F.gid.astype(str);F['pid']=F.pid.astype(str)
def sh(f,s,part='both'):
    z=FZ[s];h=z['h'];mf=z['c_MF']*f[f'MF{h}_{s}'];rf=z['c_RF']*f[f'RF{h}_{s}']
    return mf+rf if part=='both' else (mf if part=='MF' else rf)
def boot(d,col,unit='gid',seed=20261216):
    t=d.groupby(unit)[col].agg(['sum','count']);s,n=t['sum'].to_numpy(),t['count'].to_numpy();v=float(s.sum()/n.sum())
    i=np.random.default_rng(seed).integers(0,len(n),(10000,len(n)));bb=s[i].sum(1)/n[i].sum(1)
    p=min(1.,float((2*min((bb<=0).sum(),(bb>=0).sum())+1)/10001));return dict(value=round(v,6),ci95=np.quantile(bb,[.025,.975]).round(6).tolist(),p=round(p,5),n=int(n.sum()),clusters=len(n))
out={'heldout_2026_27':{},'kalshi':{},'kalshi_ask':{},'secondary':{}}
for s in STATS:
    r=F['y_'+s];d=sh(F,s);F['d_'+s]=(r-d)**2-r**2
    out['heldout_2026_27'][s]=boot(F,'d_'+s);out['heldout_2026_27'][s]['corr_shift_resid']=round(float(np.corrcoef(d,r)[0,1]),4)
H=pd.read_csv('health_rows_last.csv.gz');H=H[(H.sport=='nba')&(H.date>='2026-12-03')]
meta={}
for l in open('/workspace/master-betting/research/forward_tracker/log.jsonl'):
    if '"nba"' not in l:continue
    r=json.loads(l);meta[r['ticker']]=(r['player'],str(r['game_id']),float(r['threshold']),r['market'])
def nm(x):x=unicodedata.normalize('NFKD',x).encode('ascii','ignore').decode().lower();x=re.sub(r'\b(jr|sr|ii|iii|iv)\b','',x);return re.sub(r'[^a-z]','',x)
X['k']=X.name.map(nm);pidmap={(g,k):p for g,k,p in zip(X.gid,X.k,X.pid)}
Fi=F.set_index(['gid','pid'])
SM={'player_points':'pts','player_rebounds':'reb','player_assists':'ast','player_threes':'tpm'};FL={'pts':3,'reb':1.5,'ast':1.2,'tpm':.8}
rows=[];miss={'no_pid':0,'not_eligible':0}
for r in H.itertuples():
    pl,gid,thr,mk=meta[r.ticker];s=SM[mk];pid=pidmap.get((gid,nm(pl)))
    if pid is None:miss['no_pid']+=1;continue
    if (gid,pid) not in Fi.index:miss['not_eligible']+=1;continue
    f=Fi.loc[(gid,pid)];sig=max(f['sd_'+s],FL[s]) if f['sd_'+s]==f['sd_'+s] else FL[s];sg=1 if r.side=='yes' else -1
    row=dict(date=r.date,gid=gid,stat=s,side=r.side,y=r.y,p=r.p,ask=r.ask,sig=sig,sg=sg)
    for part in ('both','MF','RF'):row['sh_'+part]=float(sh(f,s,part))
    rows.append(row)
K=pd.DataFrame(rows)
def adj(p,z):return np.clip(norm.cdf(norm.ppf(np.clip(p,.001,.999))+z),.001,.999)
for part in ('both','MF','RF'):K['z_'+part]=K.sg*K['sh_'+part]/K.sig
K['p2']=adj(K.p,K.z_both);K['a2']=adj(K.ask,K.z_both);K['aMF']=adj(K.ask,K.z_MF);K['aRF']=adj(K.ask,K.z_RF)
K.to_csv('form_kalshi_rows.csv.gz',index=False,compression='gzip')
def ll(y,p):p=np.clip(p,.001,.999);return -y*np.log(p)-(1-y)*np.log1p(-p)
K['bp']=(K.p2-K.y)**2-(K.p-K.y)**2;K['ba']=(K.a2-K.y)**2-(K.ask-K.y)**2;K['lp']=ll(K.y,K.p2)-ll(K.y,K.p);K['la']=ll(K.y,K.a2)-ll(K.y,K.ask)
K['baMF']=(K.aMF-K.y)**2-(K.ask-K.y)**2;K['baRF']=(K.aRF-K.y)**2-(K.ask-K.y)**2
out['kalshi_match']=dict(matched=len(K),unmatched=miss,games=int(K.gid.nunique()),dates=sorted(K.date.unique()),mean_abs_dp_ask=round(float((K.a2-K.ask).abs().mean()),5),mean_abs_z=round(float(K.z_both.abs().mean()),4))
def slope(d,zc):
    # two-sided slope of (y-ask) on z, game-cluster bootstrap
    g=d.gid.unique();idx={k:np.where(d.gid.to_numpy()==k)[0] for k in g};z=d[zc].to_numpy();e=(d.y-d.ask).to_numpy()
    def b(ii):zz=z[ii];return float(((zz-zz.mean())*(e[ii]-e[ii].mean())).sum()/((zz-zz.mean())**2).sum())
    pt=b(np.arange(len(d)));rng=np.random.default_rng(20261216);bs=[]
    for _ in range(4000):
        ii=np.concatenate([idx[k] for k in rng.choice(g,len(g))]);bs.append(b(ii))
    bs=np.array(bs);return dict(slope=round(pt,5),ci95=np.quantile(bs,[.025,.975]).round(5).tolist(),p=round(min(1,2*min((bs<=0).mean(),(bs>=0).mean())+1/4001),4),n=len(d))
for s in STATS:
    z=K[K.stat==s];out['kalshi'][s]=boot(z,'bp');out['kalshi_ask'][s]=boot(z,'ba')
    for c in ('lp','la','baMF','baRF'):out['secondary'][f'{c}|{s}']=boot(z,c)
for part in ('both','MF','RF'):out['secondary'][f'slope_y_minus_ask_on_z_{part}|all']=slope(K,'z_'+part)
qMF=K.sh_MF.abs().quantile(.75);qRF=K.sh_RF.abs().quantile(.75)
out['secondary']['role_change_|MF|top25|ask']=boot(K[K.sh_MF.abs()>=qMF],'ba');out['secondary']['streak_|RF|top25|ask']=boot(K[K.sh_RF.abs()>=qRF],'ba')
out['secondary']['slope_RF_on_streak_top25']=slope(K[K.sh_RF.abs()>=qRF],'z_RF');out['secondary']['slope_MF_on_role_top25']=slope(K[K.sh_MF.abs()>=qMF],'z_MF')
tests=[(f'{g}|{s}',out[g][s]['p']) for g in ('heldout_2026_27','kalshi','kalshi_ask') for s in STATS]
o=sorted(range(12),key=lambda i:tests[i][1]);run=0;hadj={}
for rk,i in enumerate(o):run=max(run,(12-rk)*tests[i][1]);hadj[tests[i][0]]=round(min(1.,run),4)
out['holm']=hadj
json.dump(out,open('form_results.json','w'),indent=1);print(json.dumps(out,indent=0))
