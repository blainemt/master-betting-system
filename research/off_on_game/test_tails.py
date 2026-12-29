# Tail (alt-line) test: does a granular pregame signal predict a low-line YES bust (0/1 games) or a high-line NO spike,
# beyond the market main line? Baseline = train-season empirical P(actual>=k | stat, main line, k).
import pandas as pd, numpy as np
m=pd.read_pickle('cache/hist_props.pkl'); pf=pd.read_pickle('cache/pf_roll.pkl')
# player-specific last-20 empirical rate at each k, computed from the game log (shifted, pregame)
K={'pts':range(5,41,5),'reb':range(1,15),'ast':range(1,13),'tpm':range(1,8)}
pf=pf.sort_values(['pid','date']); g=pf.groupby('pid')
for s,ks in K.items():
    sh=g[s].shift(1)
    for k in ks:
        pf[f'r20_{s}_{k}']=(sh>=k).astype(float).where(sh.notna()).groupby(pf.pid).rolling(20,min_periods=10).mean().reset_index(level=0,drop=True)
# minutes volatility and low-minute share
shm=g['min'].shift(1)
pf['min_sd10']=shm.groupby(pf.pid).rolling(10,min_periods=5).std().reset_index(level=0,drop=True)
pf['min_lt20_r10']=(shm<20).astype(float).where(shm.notna()).groupby(pf.pid).rolling(10,min_periods=5).mean().reset_index(level=0,drop=True)
keep=['pid','date']+[c for c in pf.columns if c.startswith('r20_')]+['min_lt20_r10']
m=m.merge(pf[keep],on=['pid','date'],how='left')
rows=[]
for s,ks in K.items():
    sub=m[m.stat==s]
    for k in ks:
        d=sub[['season','line','p_over','actual','min_l10','min_sd10','min_lt20_r10',f'r20_{s}_{k}',f'{s}_sd10',f'{s}_l10',f'{s}_prev',f'{s}_l3','b2b','home','vacated_min','t_net_rtg','ot_net_rtg','p_pf36','first_back','starter_now','starter_prev']].copy()
        d['k']=k; d['stat']=s; d['y']=(d.actual>=k).astype(int); d['r20']=d[f'r20_{s}_{k}']
        d['sd']=d[f'{s}_sd10']; d['l10']=d[f'{s}_l10']; d['prev']=d[f'{s}_prev']; d['l3']=d[f'{s}_l3']
        rows.append(d[['season','line','p_over','k','stat','y','r20','sd','l10','prev','l3','min_l10','min_sd10','min_lt20_r10','b2b','home','vacated_min','t_net_rtg','ot_net_rtg','p_pf36','first_back','starter_now','starter_prev']])
T=pd.concat(rows,ignore_index=True)
tr=T.season.isin([2023,2024])
# baseline from main line: P(y | stat,k,line, p_over bucket) in train
T['pob']=pd.cut(T.p_over,[0,.45,.55,1],labels=False)
base=T[tr].groupby(['stat','k','line','pob']).y.agg(['mean','size']).rename(columns={'mean':'base','size':'bn'}).reset_index()
T=T.merge(base,on=['stat','k','line','pob'],how='left'); T=T[T.bn>=30]
T['cv']=T.sd/T.l10.clip(lower=.5)
T['blow']=(T.t_net_rtg-T.ot_net_rtg).abs()
T.to_pickle('cache/tails.pkl')
te=T[T.season==2025]
print('baseline calibration in test:'); te2=te.copy(); te2['bb']=pd.cut(te2.base,[0,.05,.1,.2,.8,.9,.95,1]); print(te2.groupby('bb').agg(n=('y','size'),hit=('y','mean'),base=('base','mean')))
def report(zone,df,flags):
    out=[]
    for name,f in flags.items():
        for season,lab in [([2023,2024],'TRAIN'),([2025],'TEST')]:
            z=df[df.season.isin(season)]; ff=f(z).fillna(False).astype(bool)
            a,b=z[ff],z[~ff]
            if zone=='YES': # bust = y==0
                out.append(dict(zone=zone,flag=name,split=lab,n_flag=len(a),bust_flag=1-a.y.mean(),exp_bust_flag=1-a.base.mean(),n_rest=len(b),bust_rest=1-b.y.mean(),exp_bust_rest=1-b.base.mean()))
            else: # NO side bust = y==1 (spike)
                out.append(dict(zone=zone,flag=name,split=lab,n_flag=len(a),bust_flag=a.y.mean(),exp_bust_flag=a.base.mean(),n_rest=len(b),bust_rest=b.y.mean(),exp_bust_rest=b.base.mean()))
    return out
Y=T[(T.base>=.80)&(T.base<=.97)]   # low-line YES legs like 1+ 3PM, 2+ reb
N=T[(T.base>=.03)&(T.base<=.20)]   # high-line NO legs like 4+ 3PM NO, 30+ pts NO
fy={
 'own_r20_below_base-0.10': lambda z: z.r20<z.base-.10,
 'own_r20_below_0.75': lambda z: z.r20<.75,
 'own_r20_ge_0.95': lambda z: z.r20>=.95,
 'min_sd10_ge_7': lambda z: z.min_sd10>=7,
 'min_lt20_share_ge_0.3': lambda z: z.min_lt20_r10>=.3,
 'min_l10_lt_24': lambda z: z.min_l10<24,
 'cv_ge_0.7': lambda z: z.cv>=.7,
 'prev_game_below_k': lambda z: z.prev<z.k,
 'l3_below_k': lambda z: z.l3<z.k,
 'b2b': lambda z: z.b2b==1,
 'away': lambda z: z.home==0,
 'blowout_mismatch_ge_10': lambda z: z.blow>=10,
 'foul_prone_pf36_ge_4.5': lambda z: z.p_pf36>=4.5,
 'first_back': lambda z: z.first_back==1,
 'bench_now': lambda z: z.starter_now==0,
 'demoted_to_bench': lambda z: (z.starter_now==0)&(z.starter_prev==1),
 'teammates_out_ge_30min': lambda z: z.vacated_min>=30,
}
fn={
 'own_r20_above_base+0.10': lambda z: z.r20>z.base+.10,
 'own_r20_ge_0.25': lambda z: z.r20>=.25,
 'own_r20_eq_0': lambda z: z.r20==0,
 'cv_ge_0.5': lambda z: z.cv>=.5,
 'prev_game_ge_k': lambda z: z.prev>=z.k,
 'l3_ge_k-0.5': lambda z: z.l3>=z.k-.5,
 'teammates_out_ge_30min': lambda z: z.vacated_min>=30,
 'home': lambda z: z.home==1,
 'b2b': lambda z: z.b2b==1,
 'blowout_mismatch_ge_10': lambda z: z.blow>=10,
 'promoted_to_starter': lambda z: (z.starter_now==1)&(z.starter_prev==0),
 'min_sd10_ge_7': lambda z: z.min_sd10>=7,
}
o=pd.DataFrame(report('YES',Y,fy)+report('NO',N,fn)).round(3)
o['lift_flag']=(o.bust_flag-o.exp_bust_flag).round(3); o['lift_rest']=(o.bust_rest-o.exp_bust_rest).round(3)
o.to_csv('tail_signals.csv',index=False); print(o.to_string())
for z,df in [('YES',Y),('NO',N)]:
    print(z,'zone by stat (test):'); t=df[df.season==2025]; print(t.groupby('stat').agg(n=('y','size'),y=('y','mean'),base=('base','mean')))
