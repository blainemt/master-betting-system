#!/usr/bin/env python3
"""Equal-player aggregation of the already scored, unpriced historical replay."""
import csv, gzip, json, math, statistics
from pathlib import Path
from collections import defaultdict
src=Path('research/model_continuous/round_125/live_clock_rows.csv.gz')
out=Path('research/model_continuous/round_135/clock_players.json')
players=defaultdict(lambda:[0,0.,0.]); games=set(); dates=set(); rows=0
with gzip.open(src,'rt',newline='') as f:
 for r in csv.DictReader(f):
  c=float(r['p_clock']); i=float(r['p_ignore']); y=int(r['y'])
  def loss(p):
   p=max(.001,min(.999,p)); return -math.log(p if y else 1-p)
  a=players[r['pid']]; a[0]+=1; a[1]+=(c-y)**2-(i-y)**2; a[2]+=loss(c)-loss(i)
  games.add(r['gid']); dates.add(r['date']); rows+=1

def quantile(v,q):
 v=sorted(v); x=(len(v)-1)*q; lo=math.floor(x); hi=math.ceil(x); return v[lo]+(v[hi]-v[lo])*(x-lo)
def summarize(v):
 return {'negative':sum(x<0 for x in v),'zero':sum(x==0 for x in v),'positive':sum(x>0 for x in v),'equal_player_mean':statistics.fmean(v),'q25':quantile(v,.25),'median':quantile(v,.5),'q75':quantile(v,.75)}
d={'rows':rows,'players':len(players),'games':len(games),'dates':len(dates),'asks':0,'brier':summarize([a[1]/a[0] for a in players.values()]),'log_loss':summarize([a[2]/a[0] for a in players.values()]),'player_row_count':{'min':min(a[0] for a in players.values()),'median':statistics.median(a[0] for a in players.values()),'max':max(a[0] for a in players.values())},'description':'Player IDs weighted equally; player means pool all frozen markets, states and appearances; exposed replay, no new scores or asks.'}
out.write_text(json.dumps(d,indent=2)+'\n'); print(json.dumps(d,indent=2))
