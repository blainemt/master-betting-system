# scout358: first on-disk test of #148 (CBB holiday-break layoffs). Closing lines (data/cbb/closing_lines.parquet) + finals (games.parquet). Read-only, exploratory.
import pandas as pd, numpy as np
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
g=pd.read_parquet('data/cbb/games.parquet'); g=g[g.final & g.home_score.notna()].copy()
g['t']=g.start_utc.dt.tz_convert('America/New_York')
long=pd.concat([g[['game_id','t','home_id']].rename(columns={'home_id':'tid'}),g[['game_id','t','away_id']].rename(columns={'away_id':'tid'})]).sort_values(['tid','t'])
long['rest']=long.groupby('tid').t.diff().dt.total_seconds()/86400
g=g.merge(long.rename(columns={'tid':'home_id','rest':'hr'})[['game_id','home_id','hr']],on=['game_id','home_id']).merge(long.rename(columns={'tid':'away_id','rest':'ar'})[['game_id','away_id','ar']],on=['game_id','away_id'])
c=pd.read_parquet('data/cbb/closing_lines.parquet')[['game_id','home_spread','total']].dropna()
d=g.merge(c,on='game_id'); d=d[d.season>=2024]
d['tres']=d.home_score+d.away_score-d.total; d['ats']=d.home_score-d.away_score+d.home_spread
d['h1share']=(d.home_h1+d.away_h1)/(d.home_score+d.away_score)
md=d.t.dt.month*100+d.t.dt.day
d['hol']=(md>=1226)|(md<=102)
d['mr']=np.minimum(d.hr,d.ar); d['xr']=np.maximum(d.hr,d.ar)
P('games with close + final, seasons 2024-26:',len(d),'| holiday window Dec26-Jan2:',int(d.hol.sum()))
def row(lab,q):
    if len(q)<30: return
    se=q.tres.std()/np.sqrt(len(q)); sa=q.ats.std()/np.sqrt(len(q))
    P(f"  {lab:38s} n {len(q):5d} total resid {q.tres.mean():+.2f} (se {se:.2f}) under {np.mean(q.tres<0):.3f} | home ATS resid {q.ats.mean():+.2f} (se {sa:.2f}) | H1 share {q.h1share.mean():.4f}")
row('all',d)
row('holiday, both rested >=5d',d[d.hol&(d.mr>=5)])
row('holiday, both rested >=7d',d[d.hol&(d.mr>=7)])
row('holiday, min rest <5d',d[d.hol&(d.mr<5)])
row('non-holiday, both rested >=5d',d[~d.hol&(d.mr>=5)&(d.mr<30)])
row('non-holiday, both rested >=7d',d[~d.hol&(d.mr>=7)&(d.mr<30)])
row('non-holiday, min rest <5d',d[~d.hol&(d.mr<5)])
P('By season, holiday & both rested >=5d:')
for s in (2024,2025,2026): row(f'  season {s}',d[d.hol&(d.mr>=5)&(d.season==s)])
P('Rest asymmetry in holiday window (one team >=5d, other <=3d): home rested vs away rested')
row('  holiday home rested, away <=3d',d[d.hol&(d.hr>=5)&(d.ar<=3)])
row('  holiday away rested, home <=3d',d[d.hol&(d.ar>=5)&(d.hr<=3)])
row('  non-hol home rested>=5, away <=3d',d[~d.hol&(d.hr>=5)&(d.hr<30)&(d.ar<=3)])
row('  non-hol away rested>=5, home <=3d',d[~d.hol&(d.ar>=5)&(d.ar<30)&(d.hr<=3)])
open('research/web_scout/scout358_cbb_holiday_layoff.out.txt','w').write('\n'.join(out)+'\n')
P('Home-court check, true home games only (neutral=False):')
h=d[~d.neutral]
row('  non-neutral all',h)
row('  non-neutral holiday Dec26-Jan2',h[h.hol])
row('  non-neutral holiday both rested >=5d',h[h.hol&(h.mr>=5)])
row('  non-neutral Dec 15-25 (exam/break)',h[(md.loc[h.index]>=1215)&(md.loc[h.index]<=1225)])
row('  non-neutral Feb',h[h.t.dt.month==2])
open('research/web_scout/scout358_cbb_holiday_layoff.out.txt','w').write('\n'.join(out)+'\n')
