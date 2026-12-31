import pandas as pd, numpy as np, json, shutil, glob
from pathlib import Path
src=Path('out_r2'); dst=Path('out_r2_clean')
if dst.exists(): shutil.rmtree(dst)
shutil.copytree(src,dst)

def bh(pvals):
    p=np.asarray(pvals,float); q=np.full(len(p),np.nan); ok=np.isfinite(p)
    if ok.sum()==0: return q
    idx=np.where(ok)[0]; ps=p[idx]; m=len(ps); order=np.argsort(ps)
    ranked=ps[order]*m/np.arange(1,m+1)
    ranked=np.minimum.accumulate(ranked[::-1])[::-1]
    out=np.empty(m); out[order]=np.clip(ranked,0,1); q[idx]=out; return q

# family-specific ledgers (exclude combined and holdout if any)
fams=['a_model_lodo_ledger.csv','a_model_wf4_ledger.csv','b_price_lodo_ledger.csv','b_price_wf4_ledger.csv',
      'c_kalshi85_lodo_ledger.csv','c_kalshi85_wf4_ledger.csv','c_kalshi85_bid_lodo_ledger.csv','c_kalshi85_mid_lodo_ledger.csv',
      'd_histfair_tb10_ledger.csv']
for f in fams:
    d=pd.read_csv(dst/f)
    d['p_cons_raw_orig']=d['p_cons_raw']
    # numerical no-op effects are not evidence
    m=(d['d_brier_vs_raw'].abs()<1e-8)&(d['p_cons_raw']<1)
    nfix=int(m.sum())
    d.loc[m,'p_cons_raw']=1.0
    d['bh_q_raw']=bh(d['p_cons_raw'].values)
    V=len(d); d['bonf05_raw']=d['p_cons_raw']<=0.05/V
    fam=d.family.iloc[0]
    if fam=='A_model':
        d['disc_candidate']=((d.bh_q_raw<=.10)&(d.bh_q_price<=.10)&(d.d_brier_vs_raw>1e-5)&(d.d_brier_vs_price>1e-5)
                             &d.fold_stable_price&d.fold_stable_raw&((d.unit_pos_frac_n10>=.60)|(d.unit_valid_n10==0)))
    else:
        d['disc_candidate']=((d.bh_q_raw<=.10)&(d.d_brier_vs_raw>1e-5)&d.fold_stable_raw
                             &((d.unit_pos_frac_n10>=.60)|(d.unit_valid_n10==0)))
    if nfix: print('corrected no-op rows in',f,nfix,d.loc[m,['slice','variant_id','d_brier_vs_raw']].to_dict('records'))
    d.to_csv(dst/f,index=False)

# screens
s=pd.read_csv(dst/'screens_band_discovery.csv')
sm=(s['dates']<2)&np.isfinite(s['p_cons_gap'])
print('screens single-date single-cluster p corrected:',sm.sum())
s.loc[sm,'p_cons_gap']=1.0
s['bh_q_gap']=bh(s['p_cons_gap'].values); V=len(s)
s['bonf05_gap']=s['p_cons_gap']<=0.05/V
s['disc_candidate']=((s.bh_q_gap<=.10)&(s.gap_hit_minus_price>0)&(s.n>=50)&(s.dates>=5)&(s.date_pos_frac_n3>=.60))
s.to_csv(dst/'screens_band_discovery.csv',index=False)

# combined global ledger
parts=[pd.read_csv(dst/f) for f in fams]+[s.rename(columns={'d_brier_vs_price':'d_brier_vs_price'})]
led=pd.concat(parts,ignore_index=True)
led['bh_q_global_raw']=bh(led['p_cons_raw'].values)
led['bh_q_global_price']=bh(led['p_cons_price'].values)
led.to_csv(dst/'variant_ledger_discovery.csv',index=False)

# summary update
smry=json.loads((dst/'discovery_summary_r2.json').read_text())
vc={}
for fam,g in led.groupby('family'):
    vc[fam]={'variants':int(g['variant_id'].nunique()) if 'variant_id' in g else 0,'tests':int(len(g)),
             'bh_pass_raw':int((pd.to_numeric(g.get('bh_q_raw'),errors='coerce')<=.10).sum()) if 'bh_q_raw' in g else 0,
             'bh_pass_price':int((pd.to_numeric(g.get('bh_q_price'),errors='coerce')<=.10).sum()) if 'bh_q_price' in g else 0,
             'bonf05_raw':int(pd.to_numeric(g.get('bonf05_raw'),errors='coerce').fillna(0).astype(bool).sum()) if 'bonf05_raw' in g else 0,
             'candidates':int((g.get('disc_candidate')==True).sum()) if 'disc_candidate' in g else 0}
smry['variant_counts']=vc
smry['total_variants']=int(sum(v['variants'] for k,v in vc.items() if k!='screens'))
smry['total_tests']=int(len(led))
smry['global_bh_raw_pass']=int((led.bh_q_global_raw<=.10).sum())
smry['global_bh_price_pass']=int((led.bh_q_global_price<=.10).sum())
top={}
for (fam,sch),g in led[~led.family.str.startswith('screens')].groupby(['family','scheme']):
    g2=g.sort_values('d_brier_vs_price',ascending=False).head(5)
    top[f'{fam}|{sch}']=g2[['slice','variant_id','n_eval','d_brier_vs_raw','d_brier_vs_price','p_cons_raw','p_cons_price','bh_q_raw','bh_q_price','fold_stable_raw','fold_stable_price','disc_candidate']].to_dict('records')
smry['top5_vs_price']=top
smry['candidate_variants']=led[led.disc_candidate==True][['family','scheme','slice','variant_id']].to_dict('records')
smry['screens_candidates']=s[s.disc_candidate==True][['source','rule']].to_dict('records')
smry['postprocess_note']='Numerically zero effects (|dBrier|<1e-8; fit_intercept_logit) and screens with <2 dates were assigned p=1.0; BH recomputed.'
(dst/'discovery_summary_r2.json').write_text(json.dumps(smry,indent=1,default=float))
print(json.dumps({k:smry[k] for k in ['variant_counts','total_variants','total_tests','global_bh_raw_pass','global_bh_price_pass','candidate_variants','screens_candidates']},indent=1,default=float))
