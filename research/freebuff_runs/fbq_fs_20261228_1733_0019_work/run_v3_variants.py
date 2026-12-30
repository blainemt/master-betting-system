#!/usr/bin/env python3
"""V60-V80 walk-forward/static variants for FBQ-FS-20261228-1733-0019 (game_lines_spread_total).
Research only. Reads existing entry_panel.parquet (read-only). No synthetic asks. No maker ROI.
"""
import json, math, os
import numpy as np
import pandas as pd
WORK=os.path.dirname(os.path.abspath(__file__))
PANEL=os.path.join(WORK,'entry_panel.parquet')
OUT_JSON=os.path.join(WORK,'refill','variant_results_v3.json')
OUT_CSV=os.path.join(WORK,'refill','variant_ledger_v3.csv')
B=500; SEED=20261228; rng=np.random.default_rng(SEED)

def bh_holm(pvals, ids):
    m=len(pvals); order=np.argsort(pvals); q=np.empty(m); prev=1.0
    for rank in range(m,0,-1):
        idx=order[rank-1]; val=min(prev,pvals[idx]*m/rank); q[idx]=val; prev=val
    ph=np.empty(m); prevh=0.0
    for k,idx in enumerate(order,start=1):
        val=max(prevh,pvals[idx]*(m-k+1)); ph[idx]=min(1.0,val); prevh=ph[idx]
    return {ids[i]:float(q[i]) for i in range(m)}, {ids[i]:float(ph[i]) for i in range(m)}

def cluster_stats(roi_arr, cluster_arr):
    df=pd.DataFrame({'roi':roi_arr,'c':cluster_arr}); g=df.groupby('c')['roi']
    sums=g.sum().values.astype(float); ns=g.count().values.astype(float); k=len(sums); N=len(df); mean=float(np.mean(roi_arr))
    if k<2: return mean,None,None,None
    vc=(k/(k-1))*np.sum((sums-ns*mean)**2)/(N**2)
    if vc<=0: return mean,None,None,None
    se=math.sqrt(vc); t=mean/se; p=2*(1-0.5*(1+math.erf(abs(t)/math.sqrt(2))))
    clusters=g.sum().index.values; grp={c:df.loc[df['c']==c,'roi'].values for c in clusters}; means=[]
    for _ in range(B):
        samp=rng.choice(clusters,size=k,replace=True); means.append(float(np.mean(np.concatenate([grp[c] for c in samp]))))
    lo,hi=np.quantile(means,[0.025,0.975]); return mean,float(t),float(p),[float(lo),float(hi)]

def eval_rows(sub, side, rule, kind, note, fit_params=None):
    res={'variant_id':None,'family':'game_lines_spread_total','study':'FBQ-FS-20261228-1733-0019-v3','kind':kind,'side':side,'rule':rule,'fit_params':fit_params or {},'sample':'entry_panel.parquet','note':note}
    if len(sub)==0:
        res.update({'n':0,'games':0,'dates':0,'ask':None,'hit':None,'overpricing':None,'fee':None,'roi':None,'cluster_t_date':None,'cluster_t_game':None,'roi_boot95_date':None,'p_value':None,'n_late':0,'dates_late':0,'roi_late':None,'cluster_t_date_late':None}); return res
    y=sub['y'].values.astype(float)
    if side=='YES': ask=sub['yes_ask'].values.astype(float); win=y; over=ask-y
    else: ask=sub['no_ask'].values.astype(float); win=1-y; over=ask-(1-y)
    fee=np.ceil(0.07*ask*(1-ask)*100)/100; roi_net=(win-ask-fee)/ask
    mean,t_date,p_date,boot=cluster_stats(roi_net, sub['sd'].values)
    df_g=pd.DataFrame({'roi':roi_net,'c':sub['game_key'].values}); g=df_g.groupby('c')['roi']; sums=g.sum().values.astype(float); ns=g.count().values.astype(float); k=len(sums); N=len(df_g)
    t_game=float(mean/math.sqrt((k/(k-1))*np.sum((sums-ns*mean)**2)/(N**2))) if k>=2 and (k/(k-1))*np.sum((sums-ns*mean)**2)/(N**2)>0 else None
    udates=sorted(sub['sd'].unique()); late_dates=set(udates[-5:]) if len(udates)>=5 else set(udates); late=sub[sub['sd'].isin(late_dates)]
    if len(late)>0:
        yL=late['y'].values.astype(float)
        if side=='YES': askL=late['yes_ask'].values.astype(float); winL=yL
        else: askL=late['no_ask'].values.astype(float); winL=1-yL
        feeL=np.ceil(0.07*askL*(1-askL)*100)/100; roiL=(winL-askL-feeL)/askL
        meanL,tL,_,_=cluster_stats(roiL, late['sd'].values); roi_late,n_late,dates_late,t_date_late=float(meanL),len(late),len(late_dates),tL
    else: roi_late=n_late=dates_late=t_date_late=None
    res.update({'n':int(len(sub)),'games':int(sub['game_key'].nunique()),'dates':int(sub['sd'].nunique()),'ask':float(np.mean(ask)),'hit':float(np.mean(win)),'overpricing':float(np.mean(over)),'fee':float(np.mean(fee)),'roi':float(mean),'cluster_t_date':t_date,'cluster_t_game':t_game,'roi_boot95_date':boot,'p_value':p_date,'n_late':n_late,'dates_late':dates_late,'roi_late':roi_late,'cluster_t_date_late':t_date_late})
    return res

def walk_forward_gate(df, mask, side, min_prior_obs=30, min_prior_dates=2):
    cand=df[mask].copy()
    if len(cand)==0: return cand
    keep_idx=[]
    for d in sorted(cand['sd'].unique()):
        prior=cand[cand['sd']<d]
        if prior['sd'].nunique()<min_prior_dates or len(prior)<min_prior_obs: continue
        y=prior['y'].values.astype(float)
        if side=='YES': ask=prior['yes_ask'].values.astype(float); win=y
        else: ask=prior['no_ask'].values.astype(float); win=1-y
        fee=np.ceil(0.07*ask*(1-ask)*100)/100; roi_net=(win-ask-fee)/ask
        if np.mean(roi_net)>0: keep_idx.extend(cand[cand['sd']==d].index.tolist())
    return df.loc[keep_idx]

def main():
    df=pd.read_parquet(PANEL); df=df[df['y'].notna()].copy(); df=df[df['sd']<='2026-12-26'].copy()
    for c in ['yes_ask','no_ask','yes_bid','no_bid','y','depth','sigma_ratio','model_p_hist']:
        if c in df.columns: df[c]=pd.to_numeric(df[c],errors='coerce')
    df=df[(df['yes_ask']>0)&(df['yes_ask']<1)&(df['no_ask']>0)&(df['no_ask']<1)].copy()
    variants=[]; 
    def add(vid,sub,side,rule,kind,note,fit_params=None):
        r=eval_rows(sub,side,rule,kind,note,fit_params); r['variant_id']=vid; variants.append(r)
        print(vid,'n=',r['n'],'roi=',None if r['roi'] is None else round(r['roi'],4),'t=',None if r['cluster_t_date'] is None else round(r['cluster_t_date'],3)); return r
    base=(df['market_type']=='spread')&(df['bucket']=='near')&(df['depth']==1)
    add('V60',walk_forward_gate(df,base,'NO',30,2),'NO','near & spread & depth==1; WF prior-ROI gate (min 30 obs,2 dates)','walk_forward','inverse adjacent near spread NO; WF gate',{'min_prior_obs':30,'min_prior_dates':2})
    base=(df['market_type']=='spread')&(df['bucket']=='near')&(df['depth'].between(2,5))
    add('V61',walk_forward_gate(df,base,'NO',30,2),'NO','near & spread & depth 2..5; WF prior-ROI gate','walk_forward','inverse deeper near spread NO; WF gate',{'min_prior_obs':30,'min_prior_dates':2})
    base=(df['market_type']=='total')&(df['bucket']=='near')&(df['depth']==1)
    add('V62',walk_forward_gate(df,base,'NO',30,2),'NO','near & total & depth==1; WF prior-ROI gate','walk_forward','inverse adjacent near total NO; WF gate',{'min_prior_obs':30,'min_prior_dates':2})
    base=(df['market_type']=='total')&(df['bucket']=='near')&(df['depth'].between(2,5))
    add('V63',walk_forward_gate(df,base,'NO',30,2),'NO','near & total & depth 2..5; WF prior-ROI gate','walk_forward','inverse deeper near total NO; WF gate',{'min_prior_obs':30,'min_prior_dates':2})
    base=(df['bucket']=='near')&(df['market_type'].isin(['spread','total']))&(df['depth']>=1)
    add('V64',walk_forward_gate(df,base,'NO',50,2),'NO','near & spread+total & depth>=1; WF prior-ROI gate (min 50 obs)','walk_forward','meta WF gate on near NO',{'min_prior_obs':50,'min_prior_dates':2})
    add('V65',df[(df['market_type']=='spread')&(df['bucket']=='near')&(df['depth']==1)&(df['no_ask'].between(0.15,0.85))],'NO','near & spread & depth==1 & no_ask in [0.15,0.85]','static','adjacent spread near NO exclude extremes',{})
    add('V66',df[(df['market_type']=='spread')&(df['bucket']=='near')&(df['depth']==1)&(df['no_ask']<=0.40)],'NO','near & spread & depth==1 & no_ask<=0.40','static','cheap NO adjacent spread near',{})
    add('V67',df[(df['market_type']=='spread')&(df['bucket']=='near')&(df['depth']==1)&(df['no_ask']>=0.60)],'NO','near & spread & depth==1 & no_ask>=0.60','static','expensive NO adjacent spread near',{})
    add('V68',df[(df['market_type']=='spread')&(df['bucket']=='main')],'NO','main & spread NO (inverse of V01)','static','inverse main spread YES',{})
    add('V69',df[(df['market_type']=='total')&(df['bucket']=='main')],'NO','main & total NO (inverse of V02)','static','inverse main total YES',{})
    base=(df['market_type']=='spread')&(df['bucket']=='near')&(df['depth']==1)
    add('V70',walk_forward_gate(df,base,'NO',60,3),'NO','near & spread & depth==1; WF prior-ROI gate (min 60 obs,3 dates)','walk_forward','stricter WF gate adjacent spread near NO',{'min_prior_obs':60,'min_prior_dates':3})
    m=df[(df['market_type']=='spread')&(df['bucket']=='near')&(df['model_p_hist'].notna())].copy(); m=m.assign(no_edge=(1-m['model_p_hist'])-m['no_ask'])
    add('V71',m[m['no_edge']>=0.02],'NO','near spread & (1-model_p_hist-no_ask)>=0.02','static','model NO edge>=0.02 diagnostic',{'edge_thresh':0.02})
    add('V72',m[m['no_edge']>=0.05],'NO','near spread & (1-model_p_hist-no_ask)>=0.05','static','model NO edge>=0.05 diagnostic',{'edge_thresh':0.05})
    base=(df['market_type']=='spread')&(df['bucket']=='near')&(df['model_p_hist'].notna())&(((1-df['model_p_hist'])-df['no_ask'])>=0.02)
    add('V73',walk_forward_gate(df,base,'NO',20,2),'NO','near spread & model NO edge>=0.02; WF prior-ROI gate','walk_forward','WF-gated model NO edge near spread',{'edge_thresh':0.02,'min_prior_obs':20})
    add('V74',df[(df['market_type']=='spread')&(df['bucket']=='near')&(df['sport']=='NCAAB')],'NO','near & spread & NCAAB only NO','static','sport-specific near spread inverse',{})
    add('V75',df[(df['market_type']=='spread')&(df['bucket']=='near')&(df['sport']=='NBA')],'NO','near & spread & NBA only NO','static','sport-specific near spread inverse',{})
    add('V76',df[(df['market_type']=='spread')&(df['bucket']=='near')&(df['depth']==1)],'YES','near & spread & depth==1 YES (control)','static','control for V56/V60',{})
    base=(df['market_type']=='spread')&(df['bucket']=='near')&(df['depth']==1)&(df['sport']=='NCAAB')
    add('V77',walk_forward_gate(df,base,'NO',20,2),'NO','near & spread & depth==1 & NCAAB; WF prior-ROI gate','walk_forward','sport-specific WF inverse adjacent rung',{'min_prior_obs':20,'min_prior_dates':2})
    base=(df['market_type']=='spread')&(df['bucket']=='near')&(df['depth']==1)&(df['sigma_ratio'].notna())&(df['sigma_ratio']<=0.90)
    add('V78',walk_forward_gate(df,base,'YES',20,2),'YES','near spread depth==1 & sigma_ratio<=0.90; WF prior-ROI gate (tau=0.10 pre-reg)','walk_forward','tight ladder YES WF gated',{'tau':0.10,'min_prior_obs':20})
    add('V79',df[(df['market_type']=='total')&(df['bucket']=='near')&(df['depth']==1)],'NO','near & total & depth==1 NO','static','inverse adjacent near total rung',{})
    add('V80',df[(df['market_type']=='total')&(df['bucket']=='near')&(df['depth']==1)],'YES','near & total & depth==1 YES (control)','static','control for V79',{})
    valid=[(v['variant_id'],v['p_value']) for v in variants if v.get('p_value') is not None]
    if valid:
        ids=[x[0] for x in valid]; pvals=np.array([x[1] for x in valid],dtype=float); qbh,pholm=bh_holm(pvals,ids)
        for v in variants: v['q_value_bh']=qbh.get(v['variant_id']); v['p_value_holm']=pholm.get(v['variant_id'])
    for v in variants:
        roi=v.get('roi'); t=v.get('cluster_t_date'); q=v.get('q_value_bh')
        if roi is None or t is None or q is None or v['n']<30: v['verdict']='INSUFFICIENT' if v['n']<30 else 'NO EDGE'
        elif roi>0 and t>=3.0 and q<0.05: v['verdict']='PROMOTE_CANDIDATE'
        elif q<0.05 and roi is not None and roi<0: v['verdict']='NEGATIVE (BH-sig)'
        elif roi is not None and roi>0: v['verdict']='POSITIVE but not significant'
        else: v['verdict']='NO EDGE'
    os.makedirs(os.path.join(WORK,'refill'),exist_ok=True)
    with open(OUT_JSON,'w') as f: json.dump(variants,f,indent=2)
    rows=[{'variant_id':v['variant_id'],'family':v['family'],'kind':v['kind'],'side':v['side'],'rule':v['rule'],'n':v['n'],'games':v['games'],'dates':v['dates'],'ask_mean':v['ask'],'hit':v['hit'],'fee_mean':v['fee'],'roi_net':v['roi'],'cluster_t_date':v['cluster_t_date'],'p_value':v['p_value'],'q_bh':v['q_value_bh'],'p_holm':v['p_value_holm'],'roi_late':v['roi_late'],'n_late':v['n_late'],'verdict':v['verdict'],'note':v['note']} for v in variants]
    pd.DataFrame(rows).to_csv(OUT_CSV,index=False)
    pos=[v for v in variants if (v.get('roi') or 0)>0 and v['n']>=30]; sig=[v for v in variants if v.get('q_value_bh') is not None and v['q_value_bh']<0.05]; promo=[v for v in variants if v['verdict']=='PROMOTE_CANDIDATE']
    print('TOTAL',len(variants),'POS',len(pos),'BH_SIG',len(sig),'PROMO',len(promo))

if __name__=='__main__': main()
