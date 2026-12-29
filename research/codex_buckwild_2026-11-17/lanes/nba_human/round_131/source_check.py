#!/usr/bin/env python3
"""Post-hoc one-game official-box check; not a representative sample."""
from pathlib import Path
import hashlib,json
import pandas as pd
p=Path(__file__).resolve().parent
source=p.parents[1]/'nba_sims/round_50/game_logs_2022-23.parquet'
d=pd.read_parquet(source,columns=['game_id','game_date','team','opponent','home','player_name','minutes'])
d=d[(d.game_id.astype(str)=='0022200011') & (d.team=='CHA')].copy()
# Official scorer's final NBA box at the URL below, visitor minutes, manually transcribed.
official={'Gordon Hayward':'28:54','P.J. Washington':'29:51','Mason Plumlee':'22:14','Kelly Oubre Jr.':'22:38','Terry Rozier':'29:43','Jalen McDaniels':'23:20','Nick Richards':'21:26','Dennis Smith Jr.':'21:11','Cody Martin':'00:56','JT Thor':'08:01','James Bouknight':'14:26','Mark Williams':'04:20','Bryce McGowens':'04:20','Theo Maledon':'04:20','Kai Jones':'04:20'}
assert len(d)==14 and d.player_name.is_unique
assert all(x in official for x in d.player_name)
assert all(float(row.minutes)==int(official[row.player_name].split(':')[0]) for row in d.itertuples())
assert set(official)-set(d.player_name)=={'Cody Martin'}
r={'scope':'Post-hoc one-game manual transcription; not an exhaustive schedule/clock audit','game_id':'0022200011','source_url':'https://statsdmz.nba.com/pdfs/20221019/20221019_CHASAS.pdf','official_date':'2022-10-19','official_home':'San Antonio Spurs','official_away':'Charlotte Hornets','source_home_codes':sorted(d.opponent.unique().tolist()),'source_away_codes':sorted(d.team.unique().tolist()),'official_appearing_charlotte_players':len(official),'source_rows':len(d),'source_minute_sum':float(d.minutes.sum()),'official_team_minutes':'240:00','source_rows_equal_floor_of_official_minutes':int(len(d)),'official_appearance_missing_from_source':{'Cody Martin':'00:56'},'manual_values':official,'source_box_sha256':hashlib.sha256(source.read_bytes()).hexdigest()}
(p/'source_check.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r,indent=2))
