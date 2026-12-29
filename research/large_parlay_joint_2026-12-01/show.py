import json
R=json.load(open('results.json'))
f=lambda t: '%.4f [%.4f, %.4f]'%tuple(t) if isinstance(t,(list,tuple)) and len(t)==3 else str(t)
print('INVENTORY',R['inventory']); print('M',R['M'])
for nm in ['test','barred_exposed_descriptive']:
    s=R[nm]; print('\n=====',nm,s['n_combos'],s['n_days'],s['counts_by_type'])
    print('LEG',{k:(f(v) if isinstance(v,list) else v) for k,v in s['leg_level'].items()})
    for scope in ['all','large_k>=5','small_k<5']:
        print('--',scope)
        for a,v in s['joint'][scope].items():
            print(a,'n',v['n'],'hits',v['hits'],'sumq %.2f'%v['sum_q'],'calib',f(v['calib_ratio']),'dBrier',f(v['brier_diff_vs_base']),'dLL',f(v['ll_diff_vs_base']))
    print('FLAGS')
    for a in ['B0D1','B1D1','B2D1','B0D2','B2D2','B1D0','B2D0']:
        for k,v in s['flags'][a].items():
            if v['n_flagged']: print(a,k,{x:(f(y) if isinstance(y,list) else (round(y,4) if isinstance(y,float) else y)) for x,y in v.items()})
