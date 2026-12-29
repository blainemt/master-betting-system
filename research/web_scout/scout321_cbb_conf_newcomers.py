# scout321: CBB conference newcomers (team's conference differs from its previous season, from games.parquet conference
# columns). Are newcomers mispriced vs the close in their first conference season, especially early in conference play? read-only, exploratory.
import pandas as pd, numpy as np
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
cl=pd.read_parquet('data/cbb/closing_lines.parquet').dropna(subset=['home_spread']).sort_values('priority').drop_duplicates('game_id')
g=pd.read_parquet('data/cbb/games.parquet'); g=g[g.final==True]
# team conference per season (modal)
tc=pd.concat([g[['season','home_id','home_conference']].set_axis(['season','team','conf'],axis=1),g[['season','away_id','away_conference']].set_axis(['season','team','conf'],axis=1)]).dropna()
tc=tc.groupby(['season','team']).conf.agg(lambda s:s.mode().iloc[0]).reset_index()
prev=tc.assign(season=tc.season+1).rename(columns={'conf':'prev_conf'})
tc=tc.merge(prev,on=['season','team'],how='left')
tc['newcomer']=tc.prev_conf.notna()&(tc.prev_conf!=tc.conf)
nc=tc[tc.newcomer]
P('newcomer team-seasons by season:',nc.groupby('season').size().to_dict())
P('examples:',[f"{s}:{t} {a}->{b}" for s,t,a,b in nc[['season','team','prev_conf','conf']].head(12).itertuples(index=False)])
d=g.merge(cl[['game_id','home_spread','total']],on='game_id')
d=d[d.home_conference.notna()&(d.home_conference==d.away_conference)]  # conference games
d['t']=pd.to_datetime(d.start_utc,utc=True)
new=set(zip(nc.season,nc.team))
d['h_new']=[(s,t) in new for s,t in zip(d.season,d.home_id)]; d['a_new']=[(s,t) in new for s,t in zip(d.season,d.away_id)]
d['home_resid']=(d.home_score-d.away_score)+d.home_spread
d['tot_resid']=d.home_score+d.away_score-d.total
# conference-game index per team-season
d=d.sort_values('t')
rows=[]
for side,o in (('home','away'),('away','home')):
    x=d.assign(team=d[f'{side}_id'],opp_new=d[f'{o[0]}_new'],is_new=d[f'{side[0]}_new'],resid=np.where(side=='home',1,-1)*d.home_resid,spread=np.where(side=='home',1,-1)*d.home_spread)
    rows.append(x[['game_id','season','t','team','is_new','opp_new','resid','spread','tot_resid','neutral']])
R=pd.concat(rows).sort_values('t')
R['k']=R.groupby(['season','team']).cumcount()+1
def rep(x,lbl):
    if len(x)<40: P(f'    {lbl:44s} n={len(x)} (too few)'); return
    nz=x[x.resid!=0]
    P(f'    {lbl:44s} n={len(x):5d} resid {x.resid.mean():+5.2f} (se {x.resid.std()/np.sqrt(x.game_id.nunique()):.2f}) covers {100*(nz.resid>0).mean():5.1f}% mean spread {x.spread.mean():+5.1f}')
for name,sm in (('train 2025-26 seasons',R.season.isin([2025,2026])),('2027 so far',R.season==2027)):
    x=R[sm]; P(f'== {name} (team perspective, conference games only)')
    a=x[x.is_new&~x.opp_new]; b=x[~x.is_new&~x.opp_new]
    rep(a,'newcomer vs incumbent: all'); rep(a[a.k<=6],'newcomer, conf games 1-6'); rep(a[a.k>6],'newcomer, conf games 7+')
    rep(b[b.k<=6],'incumbent vs incumbent, games 1-6 (base)')
    rep(a[a.spread<0],'newcomer as underdog (spread>0 for team? see sign)') if False else None
    rep(a[a.spread>0],'newcomer when getting points'); rep(a[a.spread<0],'newcomer when laying points')
    tt=x[(x.is_new|x.opp_new)].drop_duplicates('game_id').dropna(subset=['tot_resid'])
    P(f'    totals in newcomer games: {tt.tot_resid.mean():+.2f} (se {tt.tot_resid.std()/np.sqrt(max(len(tt),1)):.2f}, n={len(tt)}) vs others {x[~(x.is_new|x.opp_new)].drop_duplicates("game_id").tot_resid.mean():+.2f}')
for s in [2025,2026]:
    a=R[(R.season==s)&R.is_new&~R.opp_new]; rep(a,f'season {s} newcomer vs incumbent')
open('research/web_scout/scout321_cbb_conf_newcomers.out.txt','w').write('\n'.join(out)+'\n')
P('== totals robustness: newcomer-vs-incumbent conference games vs incumbent-only, by season and phase')
G=R.drop_duplicates('game_id').copy()
G['anynew']=R.groupby('game_id').is_new.transform('max').reindex(G.index) if False else G.game_id.map(R.groupby('game_id').is_new.max())
G['kk']=G.game_id.map(R.groupby('game_id').k.min())
for s in [2024,2025,2026]:
    x=G[(G.season==s)].dropna(subset=['tot_resid'])
    a=x[x.anynew]; b=x[~x.anynew]
    if len(a)>=30: P(f'    season {s}: newcomer games {a.tot_resid.mean():+.2f} (se {a.tot_resid.std()/np.sqrt(len(a)):.2f}, n={len(a)}) vs others {b.tot_resid.mean():+.2f} (n={len(b)}) gap {a.tot_resid.mean()-b.tot_resid.mean():+.2f}')
x=G[G.season.isin([2024,2025,2026])].dropna(subset=['tot_resid'])
for lbl,m in (('conf games 1-6',x.kk<=6),('conf games 7+',x.kk>6)):
    a=x[m&x.anynew]; b=x[m&~x.anynew]
    P(f'    {lbl}: newcomer {a.tot_resid.mean():+.2f} (se {a.tot_resid.std()/np.sqrt(len(a)):.2f}, n={len(a)}) vs others {b.tot_resid.mean():+.2f} gap {a.tot_resid.mean()-b.tot_resid.mean():+.2f}')
P('2027 newcomer teams so far:',int(nc[nc.season==2027].shape[0]))
open('research/web_scout/scout321_cbb_conf_newcomers.out.txt','w').write('\n'.join(out)+'\n')
