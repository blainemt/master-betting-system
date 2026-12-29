import pandas as pd, numpy as np, sys
sys.path.insert(0,'.'); import run_r024 as M
lines=['## EXPLORATORY markup sensitivity: concentration-aware fit from round_021 fills (exploratory, extrapolated far past data)',
'log M = 0.1614 + 0.0065 legs + 0.0396 hasNHL - 0.1627 [<=3 games] + 0.0246 legs/game  (236 fills; only 6 NHL fills in <=3 games, max 19 legs)']
for nm,f in [('tickets.csv','seed 24'),('seed_tickets.csv','seeds 2401-2410 pooled')]:
    t=pd.read_csv(f'{nm}')
    lm=0.1614+0.0065*t.legs+0.0396*((t.nANHL+t.nS1+t.nS2)>0)-0.1627*(t.ngames<=3)+0.0246*t.legs/t.ngames
    t['pay2']=np.minimum(np.exp(t.lask-lm),1000.0); t['imp2']=1/t.pay2; t['pnl2']=t.hit*t.pay2-1
    for b in ['CM','HY','HYA','HY1','HY2']:
        for band in [250,500,1000]:
            s=t[(t.build==b)&(t.band==band)]
            if len(s)==0: continue
            R1,c1=M.ratio(s,'hit','imp'); R2,c2=M.ratio(s,'hit','imp2')
            lines.append(f'{f} {b} {band}x: median extra markup x{np.exp(np.median(np.log(s.pay/s.pay2))):.2f}; R_adj primary {R1:.2f} [{c1[0]:.2f}, {c1[1]:.2f}] -> concentration-aware {R2:.2f} [{c2[0]:.2f}, {c2[1]:.2f}]; $1 P&L {s.pnl2.mean():+.2f}')
txt='\n'.join(lines); print(txt); open('explore_markup_sens.txt','w').write(txt+'\n')
