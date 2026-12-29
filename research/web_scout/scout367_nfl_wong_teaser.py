# scout367: Wong-teaser legs (6-pt teaser through 3 and 7) leg hit rates by era and total. Read-only, exploratory.
import math, pandas as pd, numpy as np
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
g=pd.read_csv('data/raw/nfl_games.csv',low_memory=False)
g=g[g.result.notna()&g.spread_line.notna()&(g.season>=2006)].copy()
# spread_line>0 means home favored by spread_line; result = home - away
rows=[]
for _,r in g.iterrows():
    for side in ('home','away'):
        sp = -r.spread_line if side=='home' else r.spread_line   # this side's handicap (neg = favorite)
        mar = r.result if side=='home' else -r.result
        rows.append(dict(season=r.season,week=r.week,gt=r.game_type,side=side,sp=sp,mar=mar,total=r.total_line,gid=r.game_id))
d=pd.DataFrame(rows)
d['teased']=d.sp+6
d['win']=(d.mar+d.teased>0).astype(float); d.loc[d.mar+d.teased==0,'win']=np.nan
fav=d[(d.sp<=-7.5)&(d.sp>=-8.5)]; dog=d[(d.sp>=1.5)&(d.sp<=2.5)]
def show(lab,h):
    h=h[h.win.notna()]
    if len(h)<25: return
    p=h.win.mean(); se=math.sqrt(p*(1-p)/len(h))
    P(f'{lab:40s} n={len(h):4d} leg hit {p:.3f} (se {se:.3f})')
P('Break-even per leg: 2-team 6-pt at -120 -> sqrt(120/220)=0.7385; 3-team at +160 -> (1/2.6)**(1/3)=0.7272')
for era,(a,b) in {'2006-15':(2006,2015),'2016-25':(2016,2025),'2023-26':(2023,2026)}.items():
    P(f'\n== {era}')
    f=fav[(fav.season>=a)&(fav.season<=b)]; u=dog[(dog.season>=a)&(dog.season<=b)]
    show('fav -7.5..-8.5 teased to -1.5..-2.5',f); show('dog +1.5..+2.5 teased to +7.5..+8.5',u)
    show(' both, total<=44',pd.concat([f,u])[lambda x:x.total<=44]); show(' both, total>=47.5',pd.concat([f,u])[lambda x:x.total>=47.5])
    show(' control: dog +3..+3.5 to +9..+9.5',d[(d.sp>=3)&(d.sp<=3.5)&(d.season>=a)&(d.season<=b)])
    show(' control: dog +4..+6 to +10..+12',d[(d.sp>=4)&(d.sp<=6)&(d.season>=a)&(d.season<=b)])
P('\n== margins 2016-25 vs 2006-15: share of games decided by exactly 3 or 7')
for era,(a,b) in {'2006-15':(2006,2015),'2016-25':(2016,2025),'2023-26':(2023,2026)}.items():
    x=g[(g.season>=a)&(g.season<=b)].result.abs()
    P(f'{era}: games {len(x)} |m|=3 {(x==3).mean():.3f} |m|=7 {(x==7).mean():.3f} |m| in 3..7 {((x>=3)&(x<=7)).mean():.3f}')
open('research/web_scout/scout367_nfl_wong_teaser.out.txt','w').write('\n'.join(out)+'\n')
