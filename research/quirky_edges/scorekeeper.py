import pandas as pd, numpy as np, os, sys, json, math
sys.path.insert(0,'.'); from common import *
rows=[]
for y in [2022,2023,2024,2025]:
    sd=pd.read_csv(f'raw/pbp/shotdetail_{y}.csv',usecols=['GAME_ID','HTM','VTM']).drop_duplicates('GAME_ID').set_index('GAME_ID')
    d=pd.read_csv(f'raw/pbp/cdnnba_{y}.csv',usecols=['gameId','isFieldGoal','shotResult','assistPersonId','blockPersonId','teamTricode'],low_memory=False)
    d=d[(d.gameId//10000000==2)&(d.isFieldGoal==1)]
    d=d.join(sd,on='gameId',how='inner')
    d['vis']=d.teamTricode==d.VTM; d['made']=d.shotResult=='Made'; d['ast']=d.made&d.assistPersonId.notna(); d['blk']=d.blockPersonId.notna()
    g=d.groupby('HTM').agg(fgm=('made','sum'),ast=('ast','sum'),fga=('made','size'),blk=('blk','sum'))
    v=d[d.vis].groupby('HTM').agg(vfgm=('made','sum'),vast=('ast','sum'))
    g=g.join(v); g['season']=y
    g['ast_sh']=g.ast/g.fgm-(g.ast.sum()/g.fgm.sum()); g['blk_r']=g.blk/g.fga-(g.blk.sum()/g.fga.sum()); g['vast_sh']=g.vast/g.vfgm-(g.vast.sum()/g.vfgm.sum())
    rows.append(g.reset_index())
a=pd.concat(rows); a.to_csv('results/qs_arena_scorekeeper.csv',index=False)
out=[]
def corr(m, pairs):
    x=[];y=[]
    for s in pairs:
        p=a[a.season==s].set_index('HTM')[m]; q=a[a.season==s+1].set_index('HTM')[m]; j=p.index.intersection(q.index); x+=list(p[j]); y+=list(q[j])
    r=np.corrcoef(x,y)[0,1]; n=len(x); z=np.arctanh(r)*math.sqrt(n-3); return dict(n=n,r=round(r,3),p=math.erfc(abs(z)/math.sqrt(2)))
for t,m in [('QS1','ast_sh'),('QS2','blk_r'),('QS3','vast_sh')]:
    out.append(dict(test=t,era='PRIMARY',**corr(m,[2022,2023]))); out.append(dict(test=t,era='OOS_2025',**corr(m,[2024])))
o=pd.DataFrame(out); pr=o[o.era=='PRIMARY']; o.loc[pr.index,'q_bh_QSfamily']=bh(pr.p.values)
o.to_csv('results/qs_results.csv',index=False); print(o.to_string())
print(a[a.season==2025].sort_values('ast_sh')[['HTM','ast_sh','blk_r','vast_sh']].round(3).to_string())
