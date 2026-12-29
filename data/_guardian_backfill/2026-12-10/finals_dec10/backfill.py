import sys,json,os
sys.path.insert(0,'models')
import fetch_data as fd
from datetime import date
fd.RAW=os.path.abspath('data/_guardian_backfill/2026-12-10/finals_dec10')
sch=fd.get('https://api-web.nhle.com/v1/score/2026-12-10')
gids=[g['id'] for g in sch.get('games',[])]
print('nhl gids',gids)
print('nhl',{g:fd.nhl_one(g) for g in gids})
games=fd.nba_day(date(2026,12,10))
print('nba final',len(games))
print('nba',{g[0]:fd.nba_one(g) for g in games})
