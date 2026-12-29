# scout227: test #148 (holiday/exam layoff) and #144 (rest differential) on CBB closing spreads; read-only, exploratory
import pandas as pd, numpy as np
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
cl=pd.read_parquet('data/cbb/closing_lines.parquet')
sp=cl.groupby('game_id',as_index=False).home_spread.median()
g=pd.read_parquet('data/cbb/games.parquet'); g=g[g.final==True].copy()
g['t']=pd.to_datetime(g.start_utc,utc=True).dt.tz_convert('America/New_York').dt.normalize()
long=pd.concat([g[['game_id','t','home_id']].rename(columns={'home_id':'tid'}),g[['game_id','t','away_id']].rename(columns={'away_id':'tid'})]).sort_values('t')
long['rest']=long.groupby('tid').t.diff().dt.days
g=g.merge(long.rename(columns={'tid':'home_id','rest':'hrest'})[['game_id','home_id','hrest']],on=['game_id','home_id']).merge(long.rename(columns={'tid':'away_id','rest':'arest'})[['game_id','away_id','arest']],on=['game_id','away_id'])
d=g.merge(sp,on='game_id').dropna(subset=['home_spread'])
d['r']=(d.home_score-d.away_score)+d.home_spread   # home cover margin
md=d.t.dt.month*100+d.t.dt.day
d['holiday']=((md>=1218)|(md<=102))&(~d.neutral)
P('games',len(d))
def row(lbl,x):
    if len(x)<30: P(f'  {lbl}: n={len(x)} (too few)'); return
    P(f'  {lbl}: n={len(x)} home cover resid {x.r.mean():+.2f} (se {x.r.std()/np.sqrt(len(x)):.2f}) cover% {(x.r>0).mean()*100:.1f} | by season '+', '.join(f'{s}:{xs.r.mean():+.2f}(n={len(xs)})' for s,xs in x.groupby('season')))
nn=d[~d.neutral]
row('non-neutral all',nn)
row('holiday window Dec18-Jan2 home',nn[nn.holiday])
row('outside holiday',nn[~nn.holiday])
row('home rest>=7 (layoff), away rest<7',nn[(nn.hrest>=7)&(nn.arest<7)])
row('away rest>=7, home rest<7',nn[(nn.arest>=7)&(nn.hrest<7)])
row('home layoff in holiday window',nn[(nn.hrest>=7)&nn.holiday])
d['rdiff']=d.hrest.clip(upper=7)-d.arest.clip(upper=7)
row('home 2+ days more rest than away (both <=7 capped)',d[(d.rdiff>=2)&(~d.neutral)])
row('away 2+ days more rest',d[(d.rdiff<=-2)&(~d.neutral)])
row('away on 0-1 day rest, home 2+',d[(d.arest<=1)&(d.hrest>=2)])
row('home on 0-1 day rest, away 2+',d[(d.hrest<=1)&(d.arest>=2)])
open('research/web_scout/scout227_cbb_rest_holiday.out.txt','w').write('\n'.join(out)+'\n')
