# scout329: CBB team-level volatility. Do some teams' games have persistently wider total/margin residuals vs the close,
# and does a trailing team-volatility estimate move cushion-leg hit rates? Train 2024-26, holdout 2027. read-only, exploratory.
import pandas as pd, numpy as np
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
cl=pd.read_parquet('data/cbb/closing_lines.parquet').dropna(subset=['home_spread','total']).sort_values('priority').drop_duplicates('game_id')
g=pd.read_parquet('data/cbb/games.parquet'); g=g[g.final==True].copy()
d=g.merge(cl[['game_id','home_spread','total']],on='game_id')
d['t']=pd.to_datetime(d.start_utc,utc=True); d=d.sort_values('t')
d['tr']=d.home_score+d.away_score-d.total; d['mr']=(d.home_score-d.away_score)+d.home_spread
# long format per team
L=pd.concat([d[['game_id','season','t','home_id','tr','mr']].rename(columns={'home_id':'team'}),
             d[['game_id','season','t','away_id','tr','mr']].rename(columns={'away_id':'team'})])
L=L.sort_values(['team','t'])
# trailing (same season, prior games only) mean squared residual, shrunk to league with k games
K=10
for c in ('tr','mr'):
    L[c+'2']=L[c]**2
    grp=L.groupby(['team','season'])[c+'2']
    L[c+'_cs']=grp.cumsum()-L[c+'2']; L['n']=L.groupby(['team','season']).cumcount()
lg={s:(d[d.season==s].tr**2).mean() for s in d.season.unique()}; lgm={s:(d[d.season==s].mr**2).mean() for s in d.season.unique()}
L['tr_v']=(L.tr_cs+K*L.season.map(lg))/(L.n+K); L['mr_v']=(L.mr_cs+K*L.season.map(lgm))/(L.n+K)
# split-half persistence within team-season (odd vs even games, >=16 games)
L['half']=L.n%2
ps=L.groupby(['team','season','half']).agg(tsd=('tr','std'),msd=('mr','std'),k=('tr','size')).reset_index()
pv=ps.pivot_table(index=['team','season'],columns='half',values=['tsd','msd','k']).dropna()
pv=pv[(pv[('k',0)]>=8)&(pv[('k',1)]>=8)]
P(f'split-half (odd/even games) team-season sd corr: totals {np.corrcoef(pv[("tsd",0)],pv[("tsd",1)])[0,1]:+.3f}, margins {np.corrcoef(pv[("msd",0)],pv[("msd",1)])[0,1]:+.3f}, n team-seasons {len(pv)}')
ss=L.groupby(['team','season']).agg(tsd=('tr','std'),msd=('mr','std'),k=('tr','size')).reset_index(); ss=ss[ss.k>=15]
ss['nxt']=ss.season+1; m=ss.merge(ss,left_on=['team','nxt'],right_on=['team','season'],suffixes=('','_n'))
P(f'season-to-season team sd corr: totals {np.corrcoef(m.tsd,m.tsd_n)[0,1]:+.3f}, margins {np.corrcoef(m.msd,m.msd_n)[0,1]:+.3f}, n {len(m)}')
# game-level: predicted volatility = mean of the two teams' trailing shrunk var
h=L.rename(columns={'team':'x'})[['game_id','x','tr_v','mr_v','n']]
d=d.merge(h.rename(columns={'x':'home_id','tr_v':'htv','mr_v':'hmv','n':'hn'}),on=['game_id','home_id']).merge(h.rename(columns={'x':'away_id','tr_v':'atv','mr_v':'amv','n':'an'}),on=['game_id','away_id'])
d['pv_t']=np.sqrt((d.htv+d.atv)/2); d['pv_m']=np.sqrt((d.hmv+d.amv)/2)
d=d[(d.hn>=8)&(d.an>=8)]
act=d.home_score+d.away_score; mar=d.home_score-d.away_score
d['u10']=act<d.total+10; d['o10']=act>d.total-10
d['fav']=np.where(d.home_spread<0,mar+d.home_spread, -(mar+d.home_spread))  # fav cover margin vs close
d['dog10']=(-d.fav)<10   # dog +(spread+10)-ish cushion: fav doesn't cover by 10+
for lbl,s in (('train 2024-26',d[(d.season>=2024)&(d.season<=2026)]),('holdout 2027',d[d.season==2027])):
    P(f'== {lbl} n={len(s)}')
    s=s.copy(); s['qt']=pd.qcut(s.pv_t,3,labels=['low','mid','high']); s['qm']=pd.qcut(s.pv_m,3,labels=['low','mid','high'])
    for q,x in s.groupby('qt',observed=True):
        P(f'   totals vol {q:4s} n={len(x):5d} pred sd {x.pv_t.mean():5.2f} actual sd {x.tr.std():5.2f} | under close+10 {x.u10.mean():.3f} over close-10 {x.o10.mean():.3f} | both-side cushion avg {(x.u10.mean()+x.o10.mean())/2:.3f}')
    for q,x in s.groupby('qm',observed=True):
        P(f'   margin vol {q:4s} n={len(x):5d} pred sd {x.pv_m.mean():5.2f} actual sd {x.mr.std():5.2f} | dog +10 cushion {x.dog10.mean():.3f} fav -10 cushion... fav covers by 10+ {(x.fav>=10).mean():.3f}')
open('research/web_scout/scout329_cbb_team_volatility.out.txt','w').write('\n'.join(out)+'\n')
