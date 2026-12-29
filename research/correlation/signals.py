import csv,collections,numpy as np
rng=np.random.default_rng(11)
R=list(csv.DictReader(open('leg_diag.csv')))
def f(x):
    try: return float(x)
    except: return None
for r in R:
    r['game']=r['leg'].split('-')[1]; r['hit']=int(r['hit']); r['cal']=f(r['cal_p']); r['mp']=f(r['model_p']); r['a1']=f(r['ask_first']); r['a2']=f(r['ask_last'])
    r['gap']=None if r['mp'] is None or r['a2'] is None else r['mp']-r['a2']
    r['drop']=None if r['a1'] is None or r['a2'] is None or int(r['n_snaps'])<2 else r['a1']-r['a2']
    r['rec']=f(r['recent_side_rate']); r['pm']=f(r['proj_min']); r['nprev']=int(r['n_prev'])
    if r['actual']!='' and r['thr']!='':
        a=float(r['actual']);t=float(r['thr']);y=a>=t; exp=int(y if r['side']=='yes' else not y)
        if exp!=r['hit']: r['actual']=''; r['mins']=''
SIG={
 'A_model_minus_ask>=0.05':lambda r:r['gap'] is not None and r['gap']>=0.05,
 'A2_model_minus_ask>=0.08':lambda r:r['gap'] is not None and r['gap']>=0.08,
 'B_ask_fell>=0.04_since_first_snap':lambda r:r['drop'] is not None and r['drop']>=0.04,
 'B2_ask_fell>=0.06':lambda r:r['drop'] is not None and r['drop']>=0.06,
 'C_recent5_side_rate<=0.4':lambda r:r['rec'] is not None and r['nprev']>=4 and r['rec']<=0.4,
 'C2_recent5_side_rate<=0.2':lambda r:r['rec'] is not None and r['nprev']>=4 and r['rec']<=0.2,
 'D_NBA_YES_proj_min<28':lambda r:r['sport']=='nba' and r['side']=='yes' and r['pm'] is not None and r['pm']<28,
 'E_cal_p_below_model_p_by>=0.04':lambda r:r['cal'] is not None and r['mp'] is not None and r['mp']-r['cal']>=0.04,
}
def stat(rows):
    n=len(rows)
    if n==0: return None
    return n,sum(r['hit'] for r in rows),sum(r['cal'] for r in rows if r['cal'] is not None),sum(1 for r in rows if r['cal'] is not None)
def excess_ci(rows,B=1000):
    rows=[r for r in rows if r['cal'] is not None]
    if len(rows)<10: return None
    g=collections.defaultdict(lambda:[0,0.0,0]);
    for r in rows: s=g[r['game']]; s[0]+=r['hit']; s[1]+=r['cal']; s[2]+=1
    A=np.array(list(g.values())); k=len(A)
    est=(A[:,0].sum()-A[:,1].sum())/A[:,2].sum()
    idx=rng.integers(0,k,size=(B,k)); bs=[(A[i,0].sum()-A[i,1].sum())/A[i,2].sum() for i in idx]
    return est,np.percentile(bs,2.5),np.percentile(bs,97.5),k
out=[]
print('SIGNAL | split | flagged n (games) hit / expected(cal_p)  excess hit rate [CI] || unflagged n excess')
for nm,fn in SIG.items():
    for split,sel in [('ALL',lambda r:True),('Dec3(in-sample)',lambda r:r['date']=='2026-12-03'),('OOS(not Dec3)',lambda r:r['date']!='2026-12-03'),('OOS Dec4-7',lambda r:r['date']>='2026-12-04'),('Dec2',lambda r:r['date']=='2026-12-02')]:
        base=[r for r in R if sel(r) and r['n_snaps'] and r['cal'] is not None]
        fl=[r for r in base if fn(r)]; nf=[r for r in base if not fn(r)]
        e1=excess_ci(fl); e2=excess_ci(nf)
        if e1 is None: continue
        s1=stat(fl)
        row=dict(signal=nm,split=split,n_flag=len(fl),games_flag=e1[3],hit_flag=round(sum(r['hit'] for r in fl)/len(fl),3),exp_flag=round(s1[2]/s1[3],3),excess_flag=round(e1[0],3),lo=round(e1[1],3),hi=round(e1[2],3),
                 n_unflag=len(nf),excess_unflag=round(e2[0],3) if e2 else '',frac_flagged=round(len(fl)/len(base),3))
        out.append(row); print(row['signal'][:34].ljust(34),split.ljust(16),'n',row['n_flag'],'g',row['games_flag'],'hit',row['hit_flag'],'exp',row['exp_flag'],'excess',row['excess_flag'],f"[{row['lo']},{row['hi']}]",'unflag excess',row['excess_unflag'],'frac',row['frac_flagged'])
with open('signal_tests.csv','w',newline='') as fh:
    w=csv.DictWriter(fh,fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
print('\n== chronological fit/test: fit Dec2-4, test Dec5-7')
rows2=[]
for nm in ['C_recent5_side_rate<=0.4','C2_recent5_side_rate<=0.2','D_NBA_YES_proj_min<28','B_ask_fell>=0.04_since_first_snap','A_model_minus_ask>=0.05']:
    fn=SIG[nm]
    for split,sel in [('fit Dec2-4',lambda r:r['date']<='2026-12-04'),('test Dec5-7',lambda r:r['date']>='2026-12-05')]:
        base=[r for r in R if sel(r) and r['n_snaps'] and r['cal'] is not None]
        fl=[r for r in base if fn(r)]; e=excess_ci(fl)
        if e: 
            print(nm[:34].ljust(34),split.ljust(12),'n',len(fl),'g',e[3],'hit',round(sum(r['hit'] for r in fl)/len(fl),3),'excess',round(e[0],3),f'[{e[1]:.3f},{e[2]:.3f}]','flagged share',round(len(fl)/len(base),3))
            rows2.append(dict(signal=nm,split=split,n=len(fl),games=e[3],excess=round(e[0],3),lo=round(e[1],3),hi=round(e[2],3)))
        else: print(nm,split,'n too small',len(fl))
import csv as _c
with open('signal_tests_chrono.csv','w',newline='') as fh:
    w=_c.DictWriter(fh,fieldnames=['signal','split','n','games','excess','lo','hi']); w.writeheader(); w.writerows(rows2)
# does flag fire on the six Dec3 legs?
six=['EDMCMCDAVID97-3','NSHROREILLY90-2','SCISSOKO91-5','CHIPWILLIAMS44-2:yes','CHIIOKORO35-2:yes','UTAKGEORGE3-4:yes']
print('six legs flags:')
for r in R:
    if r['date']=='2026-12-03' and any(s in r['leg'] for s in six) and r['hit']==0 and r['n_snaps']:
        print(r['leg'][-28:],{k:bool(fn(r)) for k,fn in SIG.items() if k[0] in 'ABCD'})
