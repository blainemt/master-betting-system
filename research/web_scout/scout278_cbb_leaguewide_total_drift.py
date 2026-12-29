# scout278: CBB analog of #126 with far more power. Does the league-wide trailing CBB total residual (final - book close, prior 3/7/14 days)
# predict the next day's residual? If yes, shift the #275/#276 anchor mean; if no, the leftover Dec 2026 under gap is noise. read-only, exploratory.
import numpy as np, pandas as pd
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
g=pd.read_parquet('data/cbb/games.parquet'); g=g[g.final==True].copy(); g['game_id']=g.game_id.astype(str)
cl=pd.read_parquet('data/cbb/closing_lines.parquet').dropna(subset=['total']).sort_values('priority').drop_duplicates('game_id'); cl['game_id']=cl.game_id.astype(str)
d=g.merge(cl[['game_id','total']],on='game_id')
d['r']=d.home_score+d.away_score-d.total
d['day']=pd.to_datetime(d.game_day if 'game_day' in d else d.start_utc).dt.normalize() if d.game_day.notna().all() else pd.to_datetime(d.start_utc).dt.tz_convert('America/New_York').dt.normalize()
d['day']=pd.to_datetime(d['day']).dt.tz_localize(None) if getattr(pd.to_datetime(d['day']).dt,'tz',None) is not None else pd.to_datetime(d['day'])
P('games with close by season:', d.groupby('season').size().to_dict())
day=d.groupby(['season','day']).agg(s=('r','sum'),n=('r','size')).reset_index().sort_values('day')
rows=[]
for sea,S in day.groupby('season'):
    S=S.set_index('day')
    for t in S.index:
        rec=dict(season=sea,day=t,y=S.loc[t,'s']/S.loc[t,'n'],n=S.loc[t,'n'])
        for w in (3,7,14):
            W=S[(S.index<t)&(S.index>=t-pd.Timedelta(days=w))]
            rec[f't{w}']=W.s.sum()/W.n.sum() if W.n.sum()>=40 else np.nan
            rec[f'n{w}']=W.n.sum()
        rows.append(rec)
R=pd.DataFrame(rows)
def wls(x,y,w):
    X=np.c_[np.ones(len(x)),x]; W=np.diag(w); b=np.linalg.solve(X.T@W@X,X.T@W@y); e=y-X@b
    # day-level obs: robust se with weights
    Bread=np.linalg.inv(X.T@W@X); meat=(X*(w*e)[:,None]).T@(X*(w*e)[:,None]); return b, np.sqrt(np.diag(Bread@meat@Bread))
for w in (3,7,14):
    P(f'== trailing {w} days (>=40 games in window): next-day mean resid on trailing mean resid, weighted by next-day games')
    for sea in sorted(R.season.unique())+['all']:
        Q=R[R[f't{w}'].notna()] if sea=='all' else R[(R.season==sea)&R[f't{w}'].notna()]
        if len(Q)<20: continue
        b,se=wls(Q[f't{w}'].values,Q.y.values,Q.n.values.astype(float))
        P(f'  season {sea}: days {len(Q):4d} games {int(Q.n.sum()):6d} slope {b[1]:+.3f} (se {se[1]:.3f}) intercept {b[0]:+.2f}')
# Also: games-level persistence across a season start (Nov-Dec only), which is our live window
Q=R[R.t7.notna()&(pd.to_datetime(R.day).dt.month.isin([11,12]))]
b,se=wls(Q.t7.values,Q.y.values,Q.n.values.astype(float)); P(f'== Nov-Dec only, trailing 7: days {len(Q)} slope {b[1]:+.3f} (se {se[1]:.3f})')
# extreme trailing weeks
for lo,hi in [(-99,-2),(-2,-1),(-1,1),(1,2),(2,99)]:
    Q=R[(R.t7>=lo)&(R.t7<hi)]
    if Q.n.sum()>=300: P(f'  trailing7 in [{lo},{hi}): days {len(Q):4d} games {int(Q.n.sum()):6d} next-day resid {np.average(Q.y,weights=Q.n):+.2f}')
cur=R[R.season==R.season.max()].tail(3); P('latest season, last 3 days:', cur[['day','y','n','t7','n7']].round(2).to_string(index=False))
open('research/web_scout/scout278_cbb_leaguewide_total_drift.out.txt','w').write('\n'.join(out)+'\n')
