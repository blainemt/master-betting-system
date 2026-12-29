"""Build a historical, research-only NHL opponent-shots index (no roster/market feed)."""
from pathlib import Path
import pandas as pd
P=Path(__file__).resolve().parent
x=pd.read_csv(P.parent/'round_4/nhl_2021_2025_slice.csv.gz',dtype={'gid':str})
assert x.season.between(2021,2025).all()
h=x[x.side=='home'][['gid','game_date','team','sog']]
a=x[x.side=='away'][['gid','game_date','team','sog']]
g=h.merge(a,on=['gid','game_date'],suffixes=('_home','_away'),validate='one_to_one')
assert len(g)*2==len(x)
t=pd.concat([g[['gid','team_home','sog_away']].set_axis(['gid','team','allowed'],axis=1),g[['gid','team_away','sog_home']].set_axis(['gid','team','allowed'],axis=1)])
out=t.groupby('team',as_index=False).agg(games=('gid','size'),shots_allowed=('allowed','sum'))
out['mean_allowed']=out.shots_allowed/out.games
out['shrunk_factor']=((out.shots_allowed+600)/(out.games+20)/30).clip(.8,1.2)
out['latest_game_date']=g.game_date.max()
out['scope']='research_only_not_roster_not_ask_not_scorer_causation'
out.to_csv(P/'historical_opponent_index.csv',index=False,float_format='%.8f')
print(f'{len(out)} team codes; {len(g)} games; latest date {g.game_date.max()}')
