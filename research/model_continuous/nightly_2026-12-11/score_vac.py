#!/usr/bin/env python3
"""Score frozen vacated-usage shift (prereg c675370b7, coefs 1f5d75514) on held-out 2026-27 and Kalshi tracker NBA props. Read-only."""
import json,unicodedata,re,numpy as np,pandas as pd
from scipy.stats import norm
from vac_feat import build,STATS
FZ=json.load(open('frozen_vacated.json'))['fits'];B={s:FZ[s]['b'] for s in STATS}
X=pd.read_csv('nba2627_box.csv.gz',dtype={'gid':str,'pid':str})
X['season']=2026;A=X[X['min'].fillna(0)>0].copy()
for c in ['pts','reb','ast','tpm','fga','fta','tov']:A[c]=A[c].fillna(0)
G=X[['gid','date','team','season']].drop_duplicates(['gid','team'])
F=build(A,G);F['gid']=F.gid.astype(str);F['pid']=F.pid.astype(str)
def boot(d,col,unit='gid',seed=20261211):
    t=d.groupby(unit)[col].agg(['sum','count']);s,n=t['sum'].to_numpy(),t['count'].to_numpy();v=float(s.sum()/n.sum())
    i=np.random.default_rng(seed).integers(0,len(n),(10000,len(n)));bb=s[i].sum(1)/n[i].sum(1)
    p=min(1.,float((2*min((bb<=0).sum(),(bb>=0).sum())+1)/10001));return dict(value=round(v,6),ci95=np.quantile(bb,[.025,.975]).round(6).tolist(),p=round(p,5),n=int(n.sum()),clusters=len(n))
out={'heldout_2026_27':{},'kalshi':{},'kalshi_ask':{},'secondary':{}}
for s in STATS:
    r=F['y_'+s]-F['m_'+s];sh=B[s]*F.V*F['m_'+s];F['d_'+s]=(r-sh)**2-r**2
    out['heldout_2026_27'][s]=boot(F,'d_'+s);out['heldout_2026_27'][s]['mean_resid_when_V>0']=round(float(r[F.V>0].mean()),4);out['heldout_2026_27'][s]['mean_shift_when_V>0']=round(float(sh[F.V>0].mean()),4)
    out['secondary']['heldout_V>0|'+s]=boot(F[F.V>0],'d_'+s)
# Kalshi tracker rows
H=pd.read_csv('health_rows_last.csv.gz');H=H[(H.sport=='nba')&(H.date>='2026-12-03')]
meta={}
for l in open('/workspace/master-betting/research/forward_tracker/log.jsonl'):
    if '"nba"' not in l:continue
    r=json.loads(l);meta[r['ticker']]=(r['player'],str(r['game_id']),float(r['threshold']),r['market'])
def nm(x):x=unicodedata.normalize('NFKD',x).encode('ascii','ignore').decode().lower();x=re.sub(r'\b(jr|sr|ii|iii|iv)\b','',x);return re.sub(r'[^a-z]','',x)
X['k']=X.name.map(nm);pidmap={(g,k):p for g,k,p in zip(X.gid,X.k,X.pid)}
Fi=F.set_index(['gid','pid'])
SM={'player_points':'pts','player_rebounds':'reb','player_assists':'ast','player_threes':'tpm'};FL={'pts':3,'reb':1.5,'ast':1.2,'tpm':.8}
rows=[];miss=0
for r in H.itertuples():
    pl,gid,thr,mk=meta[r.ticker];s=SM[mk];pid=pidmap.get((gid,nm(pl)))
    if pid is None or (gid,pid) not in Fi.index:miss+=1;continue
    f=Fi.loc[(gid,pid)];sig=max(f['sd_'+s],FL[s]) if f['sd_'+s]==f['sd_'+s] else FL[s];shift=B[s]*f.V*f['m_'+s];sg=1 if r.side=='yes' else -1
    adj=lambda p:float(np.clip(norm.cdf(norm.ppf(np.clip(p,.001,.999))+sg*shift/sig),.001,.999))
    rows.append(dict(date=r.date,gid=gid,stat=s,side=r.side,y=r.y,p=r.p,ask=r.ask,p2=adj(r.p),a2=adj(r.ask),V=f.V,shift=shift))
K=pd.DataFrame(rows);K.to_csv('vac_kalshi_rows.csv.gz',index=False,compression='gzip')
def ll(y,p):p=np.clip(p,.001,.999);return -y*np.log(p)-(1-y)*np.log1p(-p)
K['bp']=(K.p2-K.y)**2-(K.p-K.y)**2;K['ba']=(K.a2-K.y)**2-(K.ask-K.y)**2;K['lp']=ll(K.y,K.p2)-ll(K.y,K.p);K['la']=ll(K.y,K.a2)-ll(K.y,K.ask)
out['kalshi_match']=dict(matched=len(K),unmatched=miss,games=int(K.gid.nunique()),dates=sorted(K.date.unique()),V_gt0_share=round(float((K.V>0).mean()),3),mean_abs_dp=round(float((K.p2-K.p).abs().mean()),5))
for s in STATS:
    z=K[K.stat==s];out['kalshi'][s]=boot(z,'bp');out['kalshi_ask'][s]=boot(z,'ba')
    out['secondary']['kalshi_LL|'+s]=boot(z,'lp');out['secondary']['kalshi_ask_LL|'+s]=boot(z,'la');out['secondary']['kalshi_V>0|'+s]=boot(z[z.V>0],'bp')
    # directional diagnostic: does outcome beat ask more when shift is large & favourable?
tests=[(f'{g}|{s}',out[g][s]['p']) for g in ('heldout_2026_27','kalshi','kalshi_ask') for s in STATS]
o=sorted(range(12),key=lambda i:tests[i][1]);run=0;adj={}
for rk,i in enumerate(o):run=max(run,(12-rk)*tests[i][1]);adj[tests[i][0]]=round(min(1.,run),4)
out['holm']=adj
json.dump(out,open('vac_results.json','w'),indent=1);print(json.dumps({k:out[k] for k in ('kalshi_match','heldout_2026_27','kalshi','kalshi_ask','holm')},indent=0))
