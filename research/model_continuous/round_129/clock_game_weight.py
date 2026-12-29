#!/usr/bin/env python3
"""Sensitivity of already-scored replay to equal-game weighting; no new observations."""
import csv, gzip, json, math
from collections import defaultdict
from pathlib import Path
src=Path('research/model_continuous/round_125/live_clock_rows.csv.gz')
games=defaultdict(lambda:[0,0.,0.]); n=0
with gzip.open(src,'rt',newline='') as f:
 for r in csv.DictReader(f):
  a=float(r['p_clock']); b=float(r['p_ignore']); y=int(r['y']); aa=min(.999,max(.001,a)); bb=min(.999,max(.001,b))
  d=(a-y)**2-(b-y)**2; ll=-math.log(aa if y else 1-aa)+math.log(bb if y else 1-bb)
  v=games[r['gid']]; v[0]+=1; v[1]+=d; v[2]+=ll; n+=1
assert n==484280 and len(games)==1232
br=[v[1]/v[0] for v in games.values()]; ll=[v[2]/v[0] for v in games.values()]
out={'scope':'Previously scored historical NBA replay, exploratory equal-game sensitivity, not new observations; no Kalshi asks.', 'n':n,'games':len(games),'n_ask':0,'equal_game_mean_brier_difference':math.fsum(br)/len(br),'equal_game_mean_log_loss_difference':math.fsum(ll)/len(ll),'games_brier_clock_better':sum(x<0 for x in br),'games_brier_clock_worse':sum(x>0 for x in br),'games_brier_equal':sum(x==0 for x in br),'games_log_loss_clock_better':sum(x<0 for x in ll),'games_log_loss_clock_worse':sum(x>0 for x in ll),'games_log_loss_equal':sum(x==0 for x in ll),'smallest_rows_per_game':min(v[0] for v in games.values()),'largest_rows_per_game':max(v[0] for v in games.values())}
Path('research/model_continuous/round_129/clock_game_weight.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
