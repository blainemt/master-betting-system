"""Run the existing SAFE exact-contract scorer in an isolated destination.

Adds existing production PMF families. Prices remain value checks only.
"""
from pathlib import Path
import sys
sys.dont_write_bytecode=True
ROOT=Path('/workspace/master-betting')
sys.path.insert(0,str(ROOT))
from research.codex_nov4_mega import score_reused as score

score.CAP=score.BASE/'score_input'
extra={'KXNBA3PT':'player_threes','KXNBAPRA':'player_points_rebounds_assists',
       'KXNHLAST':'player_assists','KXNHLGOAL':'player_goals',
       'KXNHLSOG':'player_shots_on_goal','KXNHLSHOTS':'player_shots_on_goal'}
score.SERIES.update(extra)
for name in ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT'):
    score.SERIES[name+'PROT']=score.SERIES[name]
score.GAME_SERIES['KXNHLTEAMTOTAL']='TEAM_TOTAL'
if __name__=='__main__':score.main()
