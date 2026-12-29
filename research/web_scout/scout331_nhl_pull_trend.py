# scout330b -> scout331: first test of SCH-P10 (are NHL goalie pulls moving earlier and empty-net goals rising?).
# team_games.pkl per team-game: pull_secs (own goalie pulled seconds), en_gf/en_ga, gf/ga, ot/so. read-only, exploratory.
import pandas as pd, numpy as np
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
tg=pd.read_pickle('data/projection_cache/nhl_situ/team_games.pkl')
tg['reg_margin']=tg.gf-tg.ga
P('season | games | share team-games with pull | mean pull secs when pulled | median | share pulled >=120s | EN goals per game | games with ENG share | final |margin|>=2 share | goals/game')
for s,x in tg.groupby('season'):
    games=x.gid.nunique(); p=x[x.pull_secs>0]
    eng=x.groupby('gid').en_gf.sum()
    mg=x.groupby('gid').apply(lambda y:abs(y.gf.iloc[0]-y.ga.iloc[0]))
    P(f'{s} | {games} | {len(p)/len(x):.3f} | {p.pull_secs.mean():.1f} | {p.pull_secs.median():.0f} | {(p.pull_secs>=120).mean():.3f} | {eng.mean():.3f} | {(eng>0).mean():.3f} | {(mg>=2).mean():.3f} | {x.gf.sum()/games:.2f}')
# among non-OT games that the trailing team pulled: did the leader end up winning by 2+ ? and by pull length
P('== pulled team-games (regulation, not OT/SO): outcome by pull length')
r=tg[(tg.pull_secs>0)&(tg.ot!=True)&(tg.so!=True)]
r['bin']=pd.cut(r.pull_secs,[0,60,90,120,180,600],right=False)
for s in sorted(r.season.unique()):
    x=r[r.season==s]
    P(f'  season {s} n={len(x)}: pulled-team conceded EN {x.en_ga.gt(0).mean():.3f}, scored (any) while trailing -> lost by 1 {(x.reg_margin==-1).mean():.3f}, lost by 2+ {(x.reg_margin<=-2).mean():.3f}, tied/won {(x.reg_margin>=0).mean():.3f}')
P('  pooled by pull length (secs):')
for b,x in r.groupby('bin',observed=True):
    P(f'    {str(b):12s} n={len(x):5d} conceded EN {x.en_ga.gt(0).mean():.3f} lost by 2+ {(x.reg_margin<=-2).mean():.3f} came back (tie/win) {(x.reg_margin>=0).mean():.3f}')
# share of all 2+ goal wins that included an ENG
w=tg[tg.reg_margin>=2]
P('== share of 2+ goal wins that include >=1 ENG, by season: '+', '.join(f'{s} {g.en_gf.gt(0).mean():.3f} (n={len(g)})' for s,g in w.groupby('season')))
P('== wins by exactly 2 with an ENG (the -1.5 flips), share of all games: '+', '.join(f'{s} {((g.reg_margin==2)&(g.en_gf>0)).sum()/g.gid.nunique():.3f}' for s,g in tg.groupby('season')))
open('research/web_scout/scout331_nhl_pull_trend.out.txt','w').write('\n'.join(out)+'\n')
