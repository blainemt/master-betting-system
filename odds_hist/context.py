"""Schedule-only context for the existing angle registry; no score/closing-total input."""
import json
from .pull import data_dir


def enrich(df,lg):
    import pandas as pd
    import numpy as np
    d=df.copy();root=data_dir()
    if lg=='nfl':
        g=pd.read_csv(root/'raw/nfl_games.csv').set_index('game_id')
        d['primetime']=d.game_id.map(g.gametime).fillna('').str[:2].isin(['20','21','22']).astype(float)
        d['divisional']=d.game_id.map(g.div_game)
        venue=d.game_id.map(g.home_team)
    else:
        venues={}
        if lg=='nba':
            for path in (root/'raw/nba_v2/scoreboard').glob('*.json'):
                for e in json.loads(path.read_text()).get('events',[]):
                    for c in e.get('competitions',[{}])[0].get('competitors',[]):
                        if c.get('homeAway')=='home':venues[str(e['id'])]=c.get('team',{}).get('abbreviation')
        else:
            for folder in ('nhl_box','nhl_v2/box'):
                for path in (root/'raw'/folder).glob('*.json'):
                    obj=json.loads(path.read_text());venues[str(obj['id'])]=obj.get('homeTeam',{}).get('abbrev')
        venue=d.gid.astype(str).map(venues)
    d['altitude']=np.where(venue.notna(),venue.isin(['DEN','UTA','UTAH','COL']).astype(float),np.nan)
    if lg in ('nba','nfl'):
        pid='pid' if lg=='nba' else 'player_id'
        group=[pid,'season']+(['market'] if lg=='nfl' else [])
        if not d.duplicated(group+['date']).any():
            z=d.sort_values(group+['date'])
            for stat in (['points','rebounds','assists','threes'] if lg=='nba' else ['y']):
                col='target_'+stat if lg=='nba' else 'y'
                g=z.groupby(group)[col]
                previous=g.transform(lambda x:x.shift().expanding().mean())
                recent=g.transform(lambda x:x.shift().rolling(3,min_periods=1).mean())
                d.loc[z.index,(stat+'_hot_cold' if lg=='nba' else 'hot_cold')]=recent-previous
    return d
