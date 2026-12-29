"""Build NBA game-level table (2022-23..2025-26 regular season) from shufinskiy CDN PBP mirror: half/quarter scores,
physical attack end by team & half, tip time, officials seen calling fouls, FTA by half. Output data/nba_games_pbp.parquet."""
import pandas as pd, numpy as np, os
H=os.path.dirname(os.path.abspath(__file__)); R=os.path.join(H,'raw','pbp'); os.makedirs(os.path.join(H,'data'),exist_ok=True)
cols=['gameId','period','actionType','subType','side','x','shotDistance','isFieldGoal','scoreHome','scoreAway','teamTricode','timeActual','officialId','shotResult','clock']
out=[]
for y in [2022,2023,2024,2025]:
    sd=pd.read_csv(f'{R}/shotdetail_{y}.csv',usecols=['GAME_ID','GAME_DATE','HTM','VTM']).drop_duplicates('GAME_ID').set_index('GAME_ID')
    d=pd.read_csv(f'{R}/cdnnba_{y}.csv',usecols=cols,low_memory=False)
    d=d[d.gameId//10000000==2]
    for gid,g in d.groupby('gameId'):
        if gid not in sd.index: continue
        meta=sd.loc[gid]; home,away=meta.HTM,meta.VTM
        g=g.sort_values(['period']).copy()
        ends={}
        endq=g.groupby('period')[['scoreHome','scoreAway']].max()
        if 4 not in endq.index or 2 not in endq.index: continue
        q=endq.astype(float)
        fga=g[(g.isFieldGoal==1)&(g.shotDistance<30)&g.side.notna()]
        rec=dict(game_id=gid,season=y,date=str(meta.GAME_DATE),home=home,away=away,
                 tip_utc=g.timeActual.dropna().min(), max_period=int(g.period.max()))
        for p in [1,2,3,4]:
            rec[f'h_q{p}']=q.loc[p,'scoreHome']-(q.loc[p-1,'scoreHome'] if p>1 else 0)
            rec[f'a_q{p}']=q.loc[p,'scoreAway']-(q.loc[p-1,'scoreAway'] if p>1 else 0)
        for half,ps in [(1,[1,2]),(2,[3,4])]:
            for tm,k in [(home,'h'),(away,'a')]:
                s=fga[(fga.teamTricode==tm)&fga.period.isin(ps)].side
                rec[f'{k}{half}_side']=s.mode().iloc[0] if len(s) else None
                rec[f'{k}{half}_sideagree']=(s==s.mode().iloc[0]).mean() if len(s) else np.nan
                ft=g[(g.actionType=='freethrow')&(g.teamTricode==tm)&g.period.isin(ps)]
                rec[f'{k}{half}_fta']=len(ft)
        offs=sorted(set(g.officialId.dropna().astype(int)))
        rec['officials']=','.join(map(str,offs)); rec['n_officials']=len(offs)
        rec['fouls']=int((g.actionType=='foul').sum())
        out.append(rec)
    print(y,len(out),flush=True)
df=pd.DataFrame(out)
df['h1']=df.h_q1+df.h_q2; df['a1']=df.a_q1+df.a_q2; df['h2']=df.h_q3+df.h_q4; df['a2']=df.a_q3+df.a_q4
df['tot1']=df.h1+df.a1; df['tot2']=df.h2+df.a2; df['D']=df.tot2-df.tot1
df.to_parquet(os.path.join(H,'data','nba_games_pbp.parquet')); print(df.shape); print(df.head(2).T)
