import json, pandas as pd, os
H=os.path.dirname(os.path.abspath(__file__))
r=json.load(open(os.path.join(H,'results.json')))
T=pd.DataFrame([{k:v for k,v in c.items() if k!='bands'} for c in r['cells']])
fm=lambda x: f"{x:+.5f}"
for fam in ['B1','F1pre','F1or','F2','F3','COMB','P_F1pre','P_F2','P_F3']:
    for fold in ['2024-25','2025-26','pooled']:
        c=T[(T.family==fam)&(T.stat=='ALL')&(T.fold==fold)].iloc[0]
        b1 = c.family!='B1'
        print(fam,fold,c.n,c.games,'dB_mkt',fm(c.dbrier_vs_mkt),[round(x,5) for x in c.dbrier_vs_mkt_ci],'dLL_mkt',fm(c.dll_vs_mkt),
              'dB_B1',fm(c.dbrier_vs_B1) if b1 else '',[round(x,5) for x in c.dbrier_vs_B1_ci] if b1 else '','dLL_B1',fm(c.dll_vs_B1) if b1 else '','p',c.p_brier_vs_B1 if b1 else c.p_brier_vs_mkt)
print()
for fam,s in [('P_F2','pts'),('P_F3','tpm'),('F1pre','ast'),('R_F1pre','ast')]:
    for fold in ['2024-25','2025-26']:
        c=T[(T.family==fam)&(T.stat==s)&(T.fold==fold)].iloc[0]; print(fam,s,fold,fm(c.dbrier_vs_B1),fm(c.dll_vs_B1),fm(c.dbrier_vs_mkt))
print()
for c in r['cells']:
    if c['stat']=='ALL' and c['fold']=='pooled' and c['family'] in ('B1','COMB','F1pre'): print(c['family'],[(b['band'],b['n'],round(b['mean_p'],3),round(b['mean_mkt'],3),round(b['hit'],3)) for b in c['bands']])
S=pd.DataFrame(r['stat_model']); print(S.groupby('family')[['blend_w_model_trainfit','mae_proj','mae_line']].mean().round(4))
print(S[S.family.isin(['base','F1pre','F1or','F2','F3','COMB'])].pivot_table(index=['stat','fold'],columns='family',values='blend_w_model_trainfit').round(3))
print([ (c['fold'],c['coef']) for c in r['coefs'] if c['family']=='P_F3' and c['stat']=='tpm'])
print([ (c['stat'],c['fold'],c['coef']) for c in r['coefs'] if c['family']=='P_F2'])
