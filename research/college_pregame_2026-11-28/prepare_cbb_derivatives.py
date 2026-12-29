#!/usr/bin/env python3
"""Reuse v1 normalized history; keep current-season updates in this work dir."""
import json
import pandas as pd
from pathlib import Path
from predict_shadow import cbb_panel
H=Path(__file__).resolve().parent
games,players,events=cbb_panel()
for k in ('home_conference','away_conference'):
    games[k]=pd.to_numeric(games[k],errors='coerce')
games.to_parquet(H/'cbb_games.parquet',index=False)
players.to_parquet(H/'cbb_participation.parquet',index=False)
c=games[games.season==2027];f=c[c.final]
print(json.dumps({'games':len(c),'finals':len(f),'valid_boxes':int(f.box_valid.sum()),'player_participation_rows':int(len(players[players.season==2027])),'first_final_day':str(f.game_day.min()),'last_final_day':str(f.game_day.max())},indent=2))
