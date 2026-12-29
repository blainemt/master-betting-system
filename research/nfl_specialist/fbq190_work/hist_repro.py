import pandas as pd, numpy as np
R='/workspace/master-betting/research/freebuff_runs/'
nfl = pd.read_parquet(R+'fs_nfl_contracts_features.parquet', columns=['gid','pid','date','season','market','line','actual','y','over_decimal','under_decimal','modal','week'])
nfl = nfl[nfl['modal']==True].copy()
po = 1/nfl['over_decimal']; pu = 1/nfl['under_decimal']
nfl['p_over'] = po/(po+pu); nfl['hit_over'] = nfl['y'].astype(int)
nfl['date']=pd.to_datetime(nfl['date']).dt.date.astype(str)
nfl=nfl[~nfl['date'].str[5:10].isin(['11-28','11-29'])]
a=nfl[nfl.market=='player_receptions']; b=nfl[nfl.market=='player_reception_yds']
m=a.merge(b,on=['gid','pid'],suffixes=('_r','_y'))
print('dup check', m.duplicated(['gid','pid']).sum(), len(m))
rows=[]
for season in sorted(m.season_r.unique()):
    s=m[m.season_r==season]
    for pat in ['OO','UU']:
        if pat=='OO':
            pa,pb=s.p_over_r,s.p_over_y; ha,hb=s.hit_over_r,s.hit_over_y
        else:
            pa,pb=1-s.p_over_r,1-s.p_over_y; ha,hb=1-s.hit_over_r,1-s.hit_over_y
        prod=pa*pb; hit=ha*hb
        rows.append(dict(season=season,pat=pat,n=len(s),hit=hit.mean(),Eprod=prod.mean(),J_model=hit.mean()/prod.mean(),
            marg_a=ha.mean(),marg_b=hb.mean(),J_freq=hit.mean()/(ha.mean()*hb.mean()), push_or_eq=int(((s.actual_r==s.line_r)|(s.actual_y==s.line_y)).sum())))
print(pd.DataFrame(rows).round(4).to_string())
