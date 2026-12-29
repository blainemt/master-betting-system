# scout221: season-phase (player game index) vs prop calibration, read-only, exploratory
import pandas as pd, numpy as np
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
cfg={'quotes_nhl':{'player_shots_on_goal':1.0,'player_points':None},
     'quotes_nfl':{'player_receptions':1.0,'player_reception_yds':None,'player_rush_yds':None}}
for f,mk in cfg.items():
    q=pd.read_pickle(f'data/engine/{f}.pkl'); q=q[q.modal]
    for m,step in mk.items():
        d=q[q.market==m].groupby(['pid','gid','date','season'],as_index=False).agg(line=('line','median'),actual=('actual','first'),y=('y','first'),p=('p_over_nv','mean'))
        d=d.sort_values('date'); d['gi']=d.groupby(['pid','season']).cumcount()+1
        # season-level date rank for NFL weeks
        d['phase']=pd.cut(d.gi,[0,3,8,1000],labels=['g1-3','g4-8','g9+']) if 'nfl' in f else pd.cut(d.gi,[0,5,15,1000],labels=['g1-5','g6-15','g16+'])
        P('==',f,m,'n',len(d))
        for s,ds in d.groupby('season'):
            row=[]
            for ph,dp in ds.groupby('phase',observed=True):
                r=dp.y-dp.p; row.append(f'{ph}: main resid {r.mean()*100:+.2f}pp (se {r.std()/np.sqrt(len(r))*100:.2f}, n={len(r)})')
            P(' ',s,' | '.join(row))
        # pooled
        for ph,dp in d.groupby('phase',observed=True):
            r=dp.y-dp.p; P('  pooled',ph,f'main resid {r.mean()*100:+.2f}pp se {r.std()/np.sqrt(len(r))*100:.2f} n={len(r)}')
        # model-free floor rung: P(actual >= line - step + 0.5... ) i.e. one step below main line, by phase within same line
        if step:
            d['floor_hit']=(d.actual>=d.line-step+0.5-0.5).astype(int)  # e.g. line 2.5 -> actual>=2 ; rung 1.5
            d['floor_hit']=(d.actual>d.line-step).astype(int)
            for ln,dl in d.groupby('line'):
                if len(dl)<400: continue
                late=dl[dl.phase==dl.phase.cat.categories[-1]].floor_hit.mean()
                row=[]
                for ph,dp in dl.groupby('phase',observed=True):
                    row.append(f'{ph} {dp.floor_hit.mean()*100:.1f}% (n={len(dp)})')
                P(f'  rung {ln-step} under main {ln}:',' | '.join(row))
open('research/web_scout/scout221_season_phase_props.out.txt','w').write('\n'.join(out)+'\n')
