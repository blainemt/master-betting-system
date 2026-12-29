import json, numpy as np, pandas as pd
R='/workspace/master-betting/research/model_continuous/'
d=pd.read_csv(R+'nightly_2026-12-09/health_tracker_rows_refreshed.csv.gz')
d=d[d.sport.isin(['ncaab','nhl'])][['date','sport','market','game','ticker','side','p','ask','y']]
x=pd.DataFrame(json.load(open(R+'grok_dec09_scoring/dec09_scored_rows.json'))); x['date']='2026-12-09'
df=pd.concat([d,x[d.columns]],ignore_index=True); df=df[(df.ask>=.8)&(df.ask<=.95)].copy(); df['game']=df.game.astype(str)
# game-level: mean over legs within game
g=df.groupby(['date','game']).agg(y=('y','mean'),ask=('ask','mean'),p=('p','mean'),n=('y','size')).reset_index()
per=g.groupby('date').agg(games=('game','size'),hit=('y','mean'),ask=('ask','mean'),p=('p','mean'))
per['z']=(per.hit-per.ask)/np.sqrt(per.ask*(1-per.ask)/per.games)
print(per.round(4)); print('mean z^2',(per.z**2).mean().round(2),'sum z',per.z.sum().round(2))
df['seg']=df.sport+'/'+df.market+'/'+df.side
t=df.groupby('seg').agg(n=('y','size'),games=('game','nunique'),hit=('y','mean'),ask=('ask','mean'),p=('p','mean'))
t['hit-ask']=t.hit-t.ask; print(t.round(3).sort_values('n',ascending=False))
t2=df.groupby(['date','seg']).agg(n=('y','size'),hit=('y','mean'),ask=('ask','mean')).reset_index(); t2['gap']=t2.hit-t2.ask
print(t2[t2.n>=30].round(3).to_string())
# ex Dec8/Dec5 sensitivity of Q1 not needed
out={'per_date':per.reset_index().to_dict('records'),'segments':t.reset_index().to_dict('records')}
json.dump(out,open('posthoc_results.json','w'),indent=1,default=float)
print('--- ask sub-bands (post hoc)')
rows=[]
for lo,hi in [(.80,.86),(.86,.90),(.90,.93),(.93,.9501)]:
    s=df[(df.ask>=lo)&(df.ask<hi)]
    gm=s.groupby(['date','game']).agg(y=('y','mean'),ask=('ask','mean')).reset_index()
    # game-clustered bootstrap CI of hit-ask over (date,game)
    rng=np.random.default_rng(20261209); yy=(gm.y-gm.ask).values; n=len(yy)
    bs=[yy[rng.integers(0,n,n)].mean() for _ in range(3000)]
    r=dict(band=f'{lo:.2f}-{hi:.2f}',legs=len(s),games=len(gm),hit=float(s.y.mean()),ask=float(s.ask.mean()),p=float(s.p.mean()),gap=float(s.y.mean()-s.ask.mean()),game_mean_gap=float(yy.mean()),ci=[float(np.percentile(bs,2.5)),float(np.percentile(bs,97.5))],
           per_date_gap={dt:round(float(g.y.mean()-g.ask.mean()),3) for dt,g in s.groupby('date') if len(g)>=15})
    rows.append(r); print(r)
json.dump(rows,open('posthoc_askbands.json','w'),indent=1)
