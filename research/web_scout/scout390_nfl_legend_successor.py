
import pandas as pd, numpy as np
g=pd.read_csv('/workspace/master-betting/data/raw/nfl_games.csv')
g=g[g.game_type=='REG'].dropna(subset=['home_score','spread_line','home_coach','away_coach']).copy()
g['hcov']=(g.home_score-g.away_score)-g.spread_line
H=pd.DataFrame({'season':g.season,'week':g.week,'team':g.home_team,'coach':g.home_coach,'cov':g.hcov})
A=pd.DataFrame({'season':g.season,'week':g.week,'team':g.away_team,'coach':g.away_coach,'cov':-g.hcov})
T=pd.concat([H,A]).sort_values(['team','season','week']).reset_index(drop=True)
# season-level head coach = coach of last game of season
last=T.groupby(['team','season']).tail(1)[['team','season','coach']].rename(columns={'coach':'end_coach'})
first=T.groupby(['team','season']).head(1)[['team','season','coach']].rename(columns={'coach':'start_coach'})
S=first.merge(last,on=['team','season']).sort_values(['team','season'])
# tenure of previous season's end coach: count consecutive seasons that coach was start coach through prev season
rows=[]
for t,d in S.groupby('team'):
    d=d.reset_index(drop=True)
    for i in range(1,len(d)):
        prev=d.loc[i-1]
        if d.loc[i,'start_coach']!=prev.end_coach:
            ten=0; j=i-1
            while j>=0 and d.loc[j,'end_coach']==prev.end_coach: ten+=1; j-=1
            rows.append((t,d.loc[i,'season'],d.loc[i,'start_coach'],prev.end_coach,ten))
C=pd.DataFrame(rows,columns=['team','season','new','old','old_tenure'])
C=C[C.season>=2002]  # need tenure history from 1999
M=T.merge(C,on=['team','season'])
for lab,m in [('old tenure>=8',M.old_tenure>=8),('old tenure 4-7',(M.old_tenure>=4)&(M.old_tenure<8)),('old tenure<=3',M.old_tenure<=3)]:
    for wl,wm in [('wk1-4',M.week<=4),('wk5-9',(M.week>=5)&(M.week<=9)),('wk10+',M.week>=10)]:
        d=M[m&wm]; print(f"{lab:15s} {wl:6s} n={len(d):4d} ATS={d['cov'].mean():+.2f} se={d['cov'].std()/np.sqrt(max(1,len(d))):.2f} cover%={(d['cov']>0).mean():.3f}")
print(C[C.old_tenure>=8].sort_values('season').to_string(index=False))

