import json,numpy as np,pandas as pd
from math import erf
rng_seed=20261203;B=2000
c=pd.read_parquet('data/cbb/closing_lines.parquet').sort_values(['game_id','priority']).drop_duplicates('game_id')
g=pd.read_parquet('data/cbb/games.parquet')
m=g.merge(c[['game_id','book','total']].rename(columns={'total':'close'}),on='game_id')
n0=len(m)
m=m[m.final&m.home_score.notna()&m.away_score.notna()&m.close.notna()].copy()
m['actual']=m.home_score+m.away_score;m['r']=m.actual-m.close
md=m.game_day.str[5:].astype(str)
def binf(s):
    mo,d=int(s[:2]),int(s[3:])
    if mo==11: return 'N1' if d<=14 else 'N2'
    if mo==12: return 'D1' if d<=9 else 'D2'
    if mo==1:return 'J'
    if mo==2:return 'F'
    return 'M'
m['bin']=md.map(binf);m['ot']=m.periods>2
BINS=['N1','N2','D1','D2','J','F','M']
out={'n_joined':n0,'n_used':len(m)}
def boot_cluster(df,col='r',stat=None):
    # date clusters
    k=df.groupby(['season','game_day'])[col].agg(['sum','count']).values
    rng=np.random.default_rng(rng_seed);idx=rng.integers(0,len(k),(B,len(k)))
    s=k[idx,0].sum(1);n=k[idx,1].sum(1);v=s/n
    return np.percentile(v,[2.5,97.5]).tolist()
def boot_game(x):
    rng=np.random.default_rng(rng_seed);idx=rng.integers(0,len(x),(B,len(x)));v=x[idx].mean(1)
    return np.percentile(v,[2.5,97.5]).tolist()
tab=[]
for s in [2024,2025,2026,2027]:
    for b in BINS:
        d=m[(m.season==s)&(m.bin==b)]
        if len(d)==0: continue
        ci=boot_cluster(d)
        tab.append(dict(season=s,bin=b,n=len(d),dates=d.game_day.nunique(),mean=round(d.r.mean(),3),ci=[round(x,2) for x in ci],ot_share=round(d.ot.mean(),3)))
for b in BINS:
    d=m[(m.season<=2026)&(m.bin==b)]
    ci=boot_cluster(d);tab.append(dict(season='pooled24-26',bin=b,n=len(d),dates=len(d.groupby(['season','game_day'])),mean=round(d.r.mean(),3),ci=[round(x,2) for x in ci]))
out['bins']=tab
# D1 detail
d1={}
for s in [2024,2025,2026,2027]:
    d=m[(m.season==s)&(m.bin=='D1')];o=m[(m.season==s)&(m.bin!='D1')]
    e=dict(mean=d.r.mean(),game_ci=boot_game(d.r.values),other_mean=o.r.mean(),diff=d.r.mean()-o.r.mean(),nonOT_mean=d[~d.ot].r.mean(),n=len(d))
    for bk,nm in [('ESPN BET','espn'),('DraftKings','dk')]:
        x=d[d.book==bk];y=o[o.book==bk]
        e[nm+'_D1']=[len(x),x.r.mean() if len(x) else None];e[nm+'_other']=[len(y),y.r.mean() if len(y) else None]
    if s==2027:
        dd=d[~d.game_day.isin(['2026-12-04','2026-12-08'])];e['drop_dec4_dec8']=[len(dd),dd.r.mean()]
        e['daily']=d.groupby('game_day').r.agg(['count','mean']).round(2).reset_index().values.tolist()
    d1[s]=e
out['d1']=d1
out['book_mix']={int(s):m[m.season==s].book.value_counts().to_dict() for s in [2024,2025,2026,2027]}
out['ot_share']={int(s):float(m[m.season==s].ot.mean()) for s in [2024,2025,2026,2027]}
out['season_mean_r']={int(s):[float(m[m.season==s].r.mean()),float(m[m.season==s].r.std())] for s in [2024,2025,2026,2027]}
# held-out
def nll(a,mu,sd): return 0.5*np.log(2*np.pi*sd**2)+(a-mu)**2/(2*sd**2)
from scipy.stats import norm
def crps(a,mu,sd):
    z=(a-mu)/sd;return sd*(z*(2*norm.cdf(z)-1)+2*norm.pdf(z)-1/np.sqrt(np.pi))
def fit(tr):
    mu=tr.r.mean();off={}
    for b in BINS:
        t=tr[tr.bin==b];n=len(t)
        off[b]=mu+(n/(n+500))*((t.r.mean() if n else mu)-mu)
    sd0=np.sqrt((tr.r**2).mean());sd1=tr.r.std(ddof=0)
    sd2=np.sqrt(((tr.r-tr.bin.map(off))**2).mean())
    return mu,off,sd0,sd1,sd2
def score(tr,te):
    mu,off,sd0,sd1,sd2=fit(tr)
    te=te.copy();a=te.actual.values;cl=te.close.values;of=te.bin.map(off).values
    te['n0']=nll(a,cl,sd0);te['n1']=nll(a,cl+mu,sd1);te['n2']=nll(a,cl+of,sd2)
    te['c0']=crps(a,cl,sd0);te['c2']=crps(a,cl+of,sd2)
    return te,dict(mu=mu,off=off,sd0=sd0,sd1=sd1,sd2=sd2)
past=m[m.season.between(2024,2026)]
res=[];fits={}
for s in [2024,2025,2026]:
    te,f=score(past[past.season!=s],past[past.season==s]);res.append(te);fits[s]=f
R=pd.concat(res);R['d02']=R.n0-R.n2;R['d12']=R.n1-R.n2;R['d02c']=R.c0-R.c2;R['d01']=R.n0-R.n1
def summ(df):
    r={}
    for k in ['d02','d12','d01','d02c']:
        k2=df.groupby(['season','game_day'])[k].agg(['sum','count']).values
        rng=np.random.default_rng(rng_seed);idx=rng.integers(0,len(k2),(B,len(k2)));v=k2[idx,0].sum(1)/k2[idx,1].sum(1)
        r[k]=[float(df[k].mean())]+np.percentile(v,[2.5,97.5]).tolist()
    r['n']=len(df);return r
out['heldout_pooled']=summ(R)
out['heldout_by_season']={int(s):summ(R[R.season==s]) for s in [2024,2025,2026]}
out['fits']=fits
# D1 only subset of held-out
out['heldout_D1_only']=summ(R[R.bin=='D1'])
# forward 2027
te,f=score(past,m[m.season==2027]);te['d02']=te.n0-te.n2;te['d12']=te.n1-te.n2;te['d01']=te.n0-te.n1;te['d02c']=te.c0-te.c2
out['forward2027']=summ(te);out['forward2027_fit']=f
out['forward2027_noD1']=summ(te[te.bin!='D1'])
p=out['heldout_pooled'];ns=sum(out['heldout_by_season'][s]['d02'][0]>0 for s in out['heldout_by_season'])
out['decision']=dict(cond1=p['d02'][0]>=0.001,cond2=p['d12'][0]>=0.001,cond3_seasons_positive=int(ns),KEEP=bool(p['d02'][0]>=0.001 and p['d12'][0]>=0.001 and ns>=2),ci_lb_pos=bool(p['d02'][1]>0))
json.dump(out,open('research/model_continuous/mr50_cbb_week_of_season_total_2026-12-09/results.json','w'),indent=1,default=float)
print(json.dumps(out,indent=1,default=float))
