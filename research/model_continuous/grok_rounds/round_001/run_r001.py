import json, random, math, gzip
import numpy as np, pandas as pd
R='/workspace/master-betting/research/model_continuous/'
d=pd.read_csv(R+'nightly_2026-12-09/health_tracker_rows_refreshed.csv.gz')
d=d[d.sport.isin(['ncaab','nhl'])][['date','sport','market','game','ticker','side','p','ask','y']]
x=pd.DataFrame(json.load(open(R+'grok_dec09_scoring/dec09_scored_rows.json')))
x['date']='2026-12-09'; x['y']=x['y']; x=x[['date','sport','market','game','ticker','side','p','ask','y']]
df=pd.concat([d,x],ignore_index=True)
df=df[(df.ask>=.80)&(df.ask<=.95)].dropna(subset=['p','ask','y']).copy()
df['game']=df['game'].astype(str)
dates=sorted(df.date.unique()); print(dates)
rng=np.random.default_rng(20261209)
out={'dates':dates,'per_date':{}}
def pick(g,col,asc=False):
    g=g.sort_values([col,'ticker'],ascending=[asc,True]); return g.iloc[0]
for K in (12,16):
    for dt in dates:
        g=df[df.date==dt]; games=sorted(g.game.unique())
        rec={'K':K,'date':dt,'n_games':len(games),'n_legs':len(g)}
        if len(games)<K: rec['skipped']=True; out['per_date'][f'{K}|{dt}']=rec; continue
        # rules: best leg per game then top K by score
        g=g.assign(gap=g.p-g.ask)
        for rule,col,filt in (('R_ask','ask',None),('R_model','p',None),('R_gap','gap','gap>0')):
            gg=g.query(filt) if filt else g
            if gg.game.nunique()<K: rec[rule]=None; continue
            best=gg.sort_values([col,'ticker'],ascending=[False,True]).groupby('game',as_index=False).head(1)
            t=best.sort_values([col,'ticker'],ascending=[False,True]).head(K)
            rec[rule]=dict(misses=int((1-t.y).sum()),exp_miss_ask=float((1-t.ask).sum()),exp_miss_p=float((1-t.p).sum()),prod_ask=float(t.ask.prod()),prod_p=float(t.p.prod()),all_hit=int(t.y.min()==1),hit_share=float(t.y.mean()))
        # random
        by={k:v for k,v in g.groupby('game')}
        gl=list(by)
        N=4000; allhit=0; pa=[];pp=[];ms=[]
        arrs={k:(v.ask.values,v.p.values,v.y.values) for k,v in by.items()}
        for _ in range(N):
            ks=rng.choice(len(gl),K,replace=False); a=1.0;p=1.0;m=0;va=0.0
            for ki in ks:
                A,P,Y=arrs[gl[ki]]; j=rng.integers(len(A)); a*=A[j];p*=P[j];m+=1-Y[j];va+=A[j]*(1-A[j])
            allhit+= (m==0); pa.append(a);pp.append(p);ms.append((m,va))
        ms=np.array(ms)
        rec['R_rand']=dict(F_real=allhit/N,F_ask=float(np.mean(pa)),F_p=float(np.mean(pp)),mean_misses=float(ms[:,0].mean()),exp_miss_ask=float(np.mean([0])) ,var_miss=float(ms[:,0].var()),var_indep=float(ms[:,1].mean()))
        rec['R_rand']['exp_miss_ask']=float(g.assign(m=1-g.ask).m.mean()*K)
        rec['R_rand']['exp_miss_p']=float((1-g.p).mean()*K)
        out['per_date'][f'{K}|{dt}']=rec
# aggregate with date bootstrap
def boot(vals,B=5000,seed=20261209,f=np.mean):
    vals=np.array(vals,float); r=np.random.default_rng(seed); n=len(vals)
    bs=[f(vals[r.integers(0,n,n)]) for _ in range(B)]; return float(f(vals)),[float(np.percentile(bs,2.5)),float(np.percentile(bs,97.5))]
agg={}
for K in (12,16):
    recs=[v for k,v in out['per_date'].items() if v['K']==K and not v.get('skipped')]
    rr=[v['R_rand'] for v in recs]
    a={'dates_used':len(recs)}
    a['F_real'],a['F_real_ci']=boot([r['F_real'] for r in rr])
    a['F_ask'],a['F_ask_ci']=boot([r['F_ask'] for r in rr]); a['F_p'],a['F_p_ci']=boot([r['F_p'] for r in rr])
    # ratio of pooled means with date bootstrap
    fr=np.array([r['F_real'] for r in rr]);fa=np.array([r['F_ask'] for r in rr]);fp=np.array([r['F_p'] for r in rr])
    rg=np.random.default_rng(20261209); n=len(rr)
    rs=[];rp=[]
    for _ in range(5000):
        i=rg.integers(0,n,n); rs.append(fr[i].mean()/fa[i].mean()); rp.append(fr[i].mean()/fp[i].mean())
    a['ratio_real_over_ask']=float(fr.mean()/fa.mean()); a['ratio_ci']=[float(np.percentile(rs,2.5)),float(np.percentile(rs,97.5))]
    a['ratio_real_over_p']=float(fr.mean()/fp.mean()); a['ratio_p_ci']=[float(np.percentile(rp,2.5)),float(np.percentile(rp,97.5))]
    dr=np.array([r['var_miss']/r['var_indep'] for r in rr]); a['dispersion_ratio'],a['dispersion_ci']=boot(dr)
    a['miss_minus_exp_ask_rand'],a['miss_minus_exp_ask_rand_ci']=boot([r['mean_misses']-r['exp_miss_ask'] for r in rr])
    a['miss_minus_exp_p_rand'],a['miss_minus_exp_p_rand_ci']=boot([r['mean_misses']-r['exp_miss_p'] for r in rr])
    a['per_date_F']=[(v['date'],round(v['R_rand']['F_real'],4),round(v['R_rand']['F_ask'],4),round(v['R_rand']['F_p'],4),v['n_games']) for v in recs]
    for rule in ('R_ask','R_model','R_gap'):
        rs_=[v[rule] for v in recs if v.get(rule)]
        if rs_:
            a[rule]=dict(n_tickets=len(rs_),all_hit=sum(r['all_hit'] for r in rs_),hit_share=float(np.mean([r['hit_share'] for r in rs_])),mean_prod_ask=float(np.mean([r['prod_ask'] for r in rs_])),mean_prod_p=float(np.mean([r['prod_p'] for r in rs_])),
              miss_minus_exp_ask=boot([r['misses']-r['exp_miss_ask'] for r in rs_]),miss_minus_exp_p=boot([r['misses']-r['exp_miss_p'] for r in rs_]),misses=[r['misses'] for r in rs_])
    agg[K]=a
# Q4 12 vs 16 difference in ratio on common dates
common=[dt for dt in dates if not out['per_date'][f'12|{dt}'].get('skipped') and not out['per_date'][f'16|{dt}'].get('skipped')]
r12=np.array([out['per_date'][f'12|{dt}']['R_rand']['F_real']/out['per_date'][f'12|{dt}']['R_rand']['F_ask'] for dt in common])
r16=np.array([out['per_date'][f'16|{dt}']['R_rand']['F_real']/out['per_date'][f'16|{dt}']['R_rand']['F_ask'] for dt in common])
agg['Q4_ratio12_minus_ratio16']=boot(r12-r16)
out['agg']={str(k):v for k,v in agg.items()} if False else {str(k):v for k,v in agg.items() if k in (12,16)}
out['agg']['Q4_ratio12_minus_ratio16']=agg['Q4_ratio12_minus_ratio16']
json.dump(out,open('results.json','w'),indent=1,default=float)
print(json.dumps(out['agg'],indent=1,default=float))
