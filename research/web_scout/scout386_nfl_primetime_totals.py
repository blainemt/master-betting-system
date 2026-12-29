
import pandas as pd, numpy as np
g=pd.read_csv('/workspace/master-betting/data/raw/nfl_games.csv')
g=g[(g.game_type=='REG')&(g.season>=2006)].dropna(subset=['home_score','total_line','spread_line']).copy()
g['tres']=g.home_score+g.away_score-g.total_line
g['hr']=pd.to_numeric(g.gametime.str[:2],errors='coerce')
g['slot']=np.select([g.weekday=='Thursday',g.weekday=='Monday',(g.weekday=='Sunday')&(g.hr>=19)],['TNF','MNF','SNF'],'other')
g['era']=np.select([g.season<=2015,g.season<=2020],['2006-15','2016-20'],'2021-26')
for era,d in g.groupby('era'):
    for slot,s in d.groupby('slot'):
        n=len(s); m=s.tres.mean(); se=s.tres.std()/np.sqrt(n)
        print(f"{era} {slot:5s} n={n:4d} totres={m:+.2f} se={se:.2f} under%={(s.tres<0).mean():.3f} meanTotal={s.total_line.mean():.1f}")
# alt-total cushion: P(final < line+7) i.e. 'under line+7' leg, primetime vs other
for era,d in g.groupby('era'):
    for lab,s in [('prime',d[d.slot!='other']),('other',d[d.slot=='other'])]:
        print(era,lab,'P(under line+7.5)=%.3f P(over line-7.5)=%.3f n=%d'%(((s.tres<7.5).mean()),((s.tres>-7.5).mean()),len(s)))


print('--- pooled MNF+SNF vs other')
g['pm']=g.slot.isin(['MNF','SNF'])
for lab,(lo,hi) in {'2016-25':(2016,2025),'2026 so far':(2026,2026),'2006-15':(2006,2015)}.items():
    d=g[(g.season>=lo)&(g.season<=hi)]
    a=d[d.pm]; b=d[~d.pm & (d.slot=='other')]
    diff=a.tres.mean()-b.tres.mean(); se=np.sqrt(a.tres.var()/len(a)+b.tres.var()/len(b))
    for c in [3.5,7.5,10.5]:
        pa=(a.tres>-c).mean(); pb=(b.tres>-c).mean(); sep=np.sqrt(pa*(1-pa)/len(a)+pb*(1-pb)/len(b))
        ua=(a.tres<c).mean(); ub=(b.tres<c).mean()
        print(f"{lab} cushion {c}: over(line-c) prime {pa:.3f} other {pb:.3f} gap {pa-pb:+.3f} se {sep:.3f} | under(line+c) prime {ua:.3f} other {ub:.3f}")
    print(f"{lab} n_prime={len(a)} n_other={len(b)} totres prime {a.tres.mean():+.2f} other {b.tres.mean():+.2f} diff {diff:+.2f} se {se:.2f}; seasons where prime<other: {sum(1 for s,x in d.groupby('season') if x[x.pm].tres.mean()<x[(~x.pm)&(x.slot=='other')].tres.mean())}/{d.season.nunique()}")

