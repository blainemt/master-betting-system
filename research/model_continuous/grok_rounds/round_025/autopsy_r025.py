#!/usr/bin/env python3
"""Round 025 autopsy (prereg section 'Failure autopsy'). run_r025.py filtered the autopsy to 1-game QS tickets, but no 1-game NHL ticket can reach 250x (built share 0.00), so it printed nothing. This re-runs the same autopsy on the 2-game QS tickets from tickets.csv. The exploratory part is labeled."""
import pandas as pd, numpy as np, collections, sqlite3
from pathlib import Path
H=Path(__file__).resolve().parent; MB=Path('/workspace/master-betting')
t=pd.read_csv(H/'tickets.csv'); GL=pd.read_csv(H/'games.csv',dtype={'gid':str})
GL['legR']=GL.ny/GL.sa; GL['nyes']=GL.n-GL.ny
L=[]
q=t[t.build=='QS'].copy()
L.append('## QS picks per date (2 quietest games by Q): every band built from them, outcome per game')
picks=q[q.ngames==2].drop_duplicates('date')[['date','gids']]
rows=[]
for r in picks.itertuples():
    for g in r.gids.split('|'):
        x=GL[GL.gid==g].iloc[0]; rows.append(dict(date=r.date,gid=g,match=x.match,line=x.line,E=x.E,P=x.P,G=x.G,goals=x.goals,n=x.n,nyes=x.nyes,legR=x.legR))
P=pd.DataFrame(rows)
hitd=q[q.ngames==2].groupby('date').hit.sum()
for r in P.itertuples():
    L.append(f'{r.date} {r.match:10s} total {r.line} E {r.E:.2f} pace {r.P:.2f} goals {r.goals:.0f} | pool legs {r.n} busted {r.nyes} legR {r.legR:.3f} | QS 2-game hits that date {int(hitd.get(r.date,0))}')
L.append(f'QS-picked games: n {len(P)}, mean goals {P.goals.mean():.2f}, mean busted legs/game {P.nyes.mean():.2f} of {P.n.mean():.1f}; all NHL games with lines: goals {GL.goals.mean():.2f}, busted {GL.nyes.mean():.2f} of {GL.n.mean():.1f}')
L.append(f'QS-picked games with 0-2 busted legs (stack-friendly): {int((P.nyes<=2).sum())} of {len(P)}; all games: {int((GL.nyes<=2).sum())} of {len(GL)}')
fc=collections.Counter(); bc=collections.Counter(); lc=collections.Counter(); nb=[]
for r in q[(q.hit==0)].itertuples():
    fams=r.bustfam.split(';') if isinstance(r.bustfam,str) else []
    nb.append(len(fams))
    for f in fams: fc[f]+=1
for r in q[q.hit==0].drop_duplicates(['date','gids','band']).itertuples():
    for l in (r.bustlegs.split(';') if isinstance(r.bustlegs,str) else []):
        lc[l]+=1; a=float(l.rsplit('[',1)[1].rstrip(']')); bc['.80-.88' if a<=.88 else '.88-.97']+=1
L.append(f'QS misses: {len(nb)} tickets, busted legs per missed ticket median {np.median(nb):.0f} (share with exactly 1 busted leg {np.mean(np.array(nb)==1):.3f}, <=2 {np.mean(np.array(nb)<=2):.3f})')
L.append(f'Busting legs by family (ticket-weighted): {dict(fc.most_common())}')
L.append(f'Busting legs by ask band (one count per date/game-set/band): {dict(bc)}')
L.append(f'Most frequent busting legs: {lc.most_common(15)}')
# NR hits: which dates/games cashed
L.append('## Where the random NHL stacks cashed (NR hits by date and game pair)')
nr=t[(t.build=='NR')&(t.hit==1)]
for (d,g),s in nr.groupby(['date','gids']):
    gs=g.split('|'); info='; '.join(f"{GL[GL.gid==x].match.iloc[0]} tot {GL[GL.gid==x].line.iloc[0]} E {GL[GL.gid==x].E.iloc[0]:.2f} goals {GL[GL.gid==x].goals.iloc[0]:.0f} busted {GL[GL.gid==x].nyes.iloc[0]}/{GL[GL.gid==x].n.iloc[0]}" for x in gs)
    L.append(f'{d} hits {len(s)} bands {sorted(s.band.unique().tolist())} | {info}')
# EXPLORATORY (not preregistered): what pregame facts separate stack-friendly games (busted share low) from the rest
L.append('## EXPLORATORY (not preregistered): pregame correlates of game-level busted-leg share')
c=sqlite3.connect(f'file:{MB}/data/game_lines.db?mode=ro',uri=True)
ml=pd.read_sql("select source_url,home_price,away_price from game_lines where sport='NHL' and market='moneyline' and is_open=1",c)
ml['gid']=ml.source_url.str.extract(r'event=(\d+)')[0]; ml=ml.drop_duplicates('gid')
def am(p): return np.where(p<0,-p/(-p+100),100/(p+100))
h=am(ml.home_price.values.astype(float)); a=am(ml.away_price.values.astype(float)); ml['fav']=np.maximum(h,a)/(h+a)
GL=GL.merge(ml[['gid','fav']],on='gid',how='left'); GL['bshare']=GL.nyes/GL.n; GL['meanask']=GL.sa/GL.n
for col in ['E','P','G','Q','fav','meanask','n','goals']:
    y=GL.dropna(subset=[col]); L.append(f'  Spearman({col}, busted share) {y[[col,"bshare"]].corr("spearman").iloc[0,1]:+.3f} (n {len(y)})')
txt='\n'.join(L); print(txt); (H/'autopsy.txt').write_text(txt+'\n')
