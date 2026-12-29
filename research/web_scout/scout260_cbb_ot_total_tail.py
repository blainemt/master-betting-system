# scout260: CBB overtime risk and total cushions. Close games go to OT more; OT adds points, fattening the total's right tail.
# Does the total-residual right tail (and under-cushion miss rate) depend on |close spread|? read-only, exploratory
import pandas as pd, numpy as np
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
cl=pd.read_parquet('data/cbb/closing_lines.parquet').dropna(subset=['total','home_spread']).sort_values('priority').drop_duplicates('game_id')
g=pd.read_parquet('data/cbb/games.parquet'); g=g[g.final==True]
d=g.merge(cl[['game_id','total','home_spread']],on='game_id')
d['ot']=d.periods>d.regulation_periods.fillna(2); d['tr']=d.home_score+d.away_score-d.total; d['S']=d.home_spread.abs()
d['sb']=pd.cut(d.S,[-0.1,2.5,5.5,9.5,14.5,60],labels=['0-2.5','3-5.5','6-9.5','10-14.5','15+'])
P('games',len(d),'OT rate',round(100*d.ot.mean(),2),'| mean total resid OT games',round(d[d.ot].tr.mean(),2),'non-OT',round(d[~d.ot].tr.mean(),2))
for name,x in (('train <=2025',d[d.season<=2025]),('holdout 2026+',d[d.season>=2026])):
    P(f'== {name} n={len(x)}')
    for b,y in x.groupby('sb',observed=True):
        P(f'  |spread| {b:8s} n={len(y):5d} OT {100*y.ot.mean():4.1f}% | total resid mean {y.tr.mean():+5.2f} sd {y.tr.std():5.2f} | under total+10 holds {100*(y.tr<10).mean():5.1f}% under+15 {100*(y.tr<15).mean():5.1f}% | over total-10 holds {100*(y.tr>-10).mean():5.1f}% over-15 {100*(y.tr>-15).mean():5.1f}%')
    a=x[x.S<=2.5]; c=x[x.S>=6]
    P(f'  under+10 gap (|spread|<=2.5 minus >=6): {100*((a.tr<10).mean()-(c.tr<10).mean()):+.1f} pp; over-10 gap {100*((a.tr>-10).mean()-(c.tr>-10).mean()):+.1f} pp')
    na=x[(x.S<=2.5)&~x.ot]; P(f'  |spread|<=2.5 excluding OT games: total resid mean {na.tr.mean():+5.2f} under+10 holds {100*(na.tr<10).mean():5.1f}% (n={len(na)})')
open('research/web_scout/scout260_cbb_ot_total_tail.out.txt','w').write('\n'.join(out)+'\n')
