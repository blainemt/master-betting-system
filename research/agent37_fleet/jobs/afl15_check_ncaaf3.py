import pandas as pd,json,collections
from pathlib import Path
I=Path('/workspace/master-betting/research/agent37_fleet/jobs/afl15_inputs')
A=json.load(open(I/'team_aliases.json'))
print(list(A['abbr']['NCAAF'].items())[:10])
print(list(A['alias']['NCAAF'].items())[:15])
E=pd.read_parquet(I/'events.parquet');E=E[(E.sport=='NCAAF')&(E.game_date>='2026-08-01')]
print(E.game_date.min(),E.game_date.max(),E.gid.nunique())
C=pd.read_parquet(I/'canonical_tipoff_utc.parquet');C=C[(C.sport=='NCAAF')&(C.game_date>='2026-08-01')]
print(C[['game_key','game_date','canonical_tip']].tail(12).to_string())
for r in E.tail(8).itertuples():
 print(r.game_date,r.away_team,r.home_team,r.away,r.home,A['abbr']['NCAAF'].get(r.away),A['abbr']['NCAAF'].get(r.home),r.start)
