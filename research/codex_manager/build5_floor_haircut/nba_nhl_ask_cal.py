"""Experimental settled ask-bin calibration; not approved for live use."""
import json
from pathlib import Path
TABLE=json.loads(Path(__file__).with_name('nba_nhl_ask_cal_table.json').read_text())
FAMILIES={'KXNBA3PT': 'player_threes', 'KXNBAPTS': 'player_points', 'KXNBAREB': 'player_rebounds', 'KXNBAAST': 'player_assists', 'KXNBAPRA': 'player_points_rebounds_assists', 'KXNHLPTS': 'player_points'}
def lookup(lg, series, side, ask):
    family=FAMILIES[series]
    b=str(min(19,max(0,int(float(ask)*20+1e-9))))
    p=ask*.973 if lg=='nba' and side=='yes' else ask-(.105 if lg=='nhl' and side=='no' and ask>=.90 else .015)
    for cells,key in zip(TABLE,(f'{side}|{b}',f'{lg}|{side}|{b}',f'{lg}|{family}|{side}|{b}')):
        n,s=cells.get(key,(0,0)); p=(s+200*p)/(n+200)
    return p
