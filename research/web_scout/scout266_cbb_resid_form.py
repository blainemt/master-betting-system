# scout266: CBB team-level serial correlation of residuals vs the close. Does a team's mean total residual (and ATS residual)
# over its previous 5 games (same season) predict the next game's residual? Tests whether closing totals under-adjust to recent scoring form.
# read-only, exploratory. Uses data/cbb/games.parquet + closing_lines.parquet (priority-deduped close).
import pandas as pd, numpy as np
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
g=pd.read_parquet('data/cbb/games.parquet'); g=g[g.final==True].copy(); g['t']=pd.to_datetime(g.start_utc,utc=True)
cl=pd.read_parquet('data/cbb/closing_lines.parquet').dropna(subset=['total','home_spread']).sort_values('priority').drop_duplicates('game_id')
d=g.merge(cl[['game_id','total','home_spread']],on='game_id')
d['tr']=d.home_score+d.away_score-d.total; d['mr']=d.home_score-d.away_score+d.home_spread
long=pd.concat([d[['game_id','season','t','home_id','tr','mr']].rename(columns={'home_id':'team'}),
                d[['game_id','season','t','away_id','tr','mr']].rename(columns={'away_id':'team'}).assign(mr=lambda x:-x.mr)]).sort_values('t')
grp=long.groupby(['season','team'])
long['tr5']=grp.tr.transform(lambda s:s.shift(1).rolling(5,min_periods=5).mean())
long['mr5']=grp.mr.transform(lambda s:s.shift(1).rolling(5,min_periods=5).mean())
f=long.set_index(['game_id','team'])
d['h_tr5']=[f.tr5.get((a,b),np.nan) for a,b in zip(d.game_id,d.home_id)]; d['a_tr5']=[f.tr5.get((a,b),np.nan) for a,b in zip(d.game_id,d.away_id)]
d['h_mr5']=[f.mr5.get((a,b),np.nan) for a,b in zip(d.game_id,d.home_id)]; d['a_mr5']=[f.mr5.get((a,b),np.nan) for a,b in zip(d.game_id,d.away_id)]
d=d.dropna(subset=['h_tr5','a_tr5','h_mr5','a_mr5'])
d['form_t']=d.h_tr5+d.a_tr5  # combined recent over-form of both teams (pts per game vs close)
d['form_m']=d.h_mr5-d.a_mr5  # home recent ATS form minus away
P('games with both teams having 5 prior closed games in season:',len(d))
def ols(x,y):
    X=np.c_[np.ones(len(x)),x]; b=np.linalg.lstsq(X,y,rcond=None)[0]; r=y-X@b
    se=np.sqrt(np.sum(r**2)/(len(y)-2)/np.sum((x-x.mean())**2)); return b[1],se
for name,x in (('train <=2025',d[d.season<=2025]),('holdout 2026+',d[d.season>=2026])):
    P(f'== {name} n={len(x)}')
    b,se=ols(x.form_t.values,x.tr.values); P(f'  total resid on combined 5-game over-form: slope {b:+.4f} (se {se:.4f})')
    b,se=ols(x.form_m.values,x.mr.values); P(f'  ATS resid on 5-game ATS-form diff: slope {b:+.4f} (se {se:.4f})')
    q=pd.qcut(x.form_t,5,labels=False)
    for k in range(5):
        y=x[q==k]; P(f'  over-form quintile {k}: form {y.form_t.mean():+6.2f} n={len(y):5d} next total resid {y.tr.mean():+5.2f} (se {y.tr.std()/np.sqrt(len(y)):.2f}) under+10 holds {100*(y.tr<10).mean():5.1f}% over-10 holds {100*(y.tr>-10).mean():5.1f}%')
    q=pd.qcut(x.form_m,5,labels=False)
    for k in range(5):
        y=x[q==k]; P(f'  ATS-form quintile {k}: form {y.form_m.mean():+6.2f} n={len(y):5d} next home ATS resid {y.mr.mean():+5.2f} (se {y.mr.std()/np.sqrt(len(y)):.2f})')
open('research/web_scout/scout266_cbb_resid_form.out.txt','w').write('\n'.join(out)+'\n')
