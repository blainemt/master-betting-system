# scout221b: NHL calendar phase (Oct / Nov-Dec / Jan+) vs prop calibration, read-only, exploratory
import pandas as pd, numpy as np
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
q=pd.read_pickle('data/engine/quotes_nhl.pkl'); q=q[q.modal]
for m in ['player_shots_on_goal','player_points']:
    d=q[q.market==m].groupby(['pid','gid','date','season'],as_index=False).agg(line=('line','median'),actual=('actual','first'),y=('y','first'),p=('p_over_nv','mean'))
    mo=d.date.str[5:7].astype(int)
    d['phase']=np.where(mo==10,'Oct',np.where(mo>=11,'Nov-Dec','Jan-Apr'))
    P('==',m,'player-games',len(d))
    for s,ds in d.groupby('season'):
        P(' ',s,' | '.join(f'{ph}: {(dp.y-dp.p).mean()*100:+.2f}pp (se {(dp.y-dp.p).std()/np.sqrt(len(dp))*100:.2f}, n={len(dp)})' for ph,dp in ds.groupby('phase')))
    P('  pooled 2023-25:',' | '.join(f'{ph}: {(dp.y-dp.p).mean()*100:+.2f}pp (se {(dp.y-dp.p).std()/np.sqrt(len(dp))*100:.2f}, n={len(dp)})' for ph,dp in d[d.season<2026].groupby('phase')))
    if m=='player_shots_on_goal':
        for ln in [1.5,2.5,3.5]:
            dl=d[d.line==ln]
            P(f'  1-step-under rung ({ln-1}) hit, main {ln}, 2023-25 by phase:',' | '.join(f'{ph} {(dp.actual>ln-1).mean()*100:.1f}% (n={len(dp)}, mean main p {dp.p.mean()*100:.1f})' for ph,dp in dl[dl.season<2026].groupby('phase')))
            dd=dl[dl.season==2026]; P(f'    2026 Oct: {(dd.actual>ln-1).mean()*100:.1f}% (n={len(dd)})')
open('research/web_scout/scout221_season_phase_props.out.txt','a').write('\n# --- 221b NHL calendar phase ---\n'+'\n'.join(out)+'\n')
