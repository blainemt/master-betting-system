#!/usr/bin/env python3
"""Offline custody and row verification; do not inspect outcomes or report price results."""
import datetime as dt, gzip, hashlib, json, subprocess
from pathlib import Path
import selector as s
import capture_b as b
H=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(p):return json.loads(p.read_text())
def main():
 claim=load(H/'claim_b.json'); cohort=load(H/'cohort_b.json'); receipt=json.load(gzip.open(H/'receipt_b.json.gz','rt'))
 for f,h in claim['sha256'].items(): assert sha(H/f)==h
 assert cohort['receipt_sha256']==sha(H/'receipt_b.json.gz')
 assert receipt['prereg_sha256']==sha(H/'PREREG_B.md') and receipt['code_sha256']==sha(H/'capture_b.py') and receipt['selector_sha256']==sha(H/'selector.py')
 t=dt.datetime.fromisoformat(subprocess.check_output(['git','show','-s','--format=%cI','c1e64c1db'],text=True).strip())
 assert t<=dt.datetime.fromisoformat(claim['at_utc'])<=dt.datetime.fromisoformat(receipt['reads'][0]['start'])
 schedule=s.schedule(s.body(receipt['reads'][0])['events'],b.DATE)
 events=[]
 for r in receipt['reads'][1:]:events.extend(s.body(r)['events'])
 evmap=s.event_map(events,b.SERIES,b.DATE);cutoff=dt.datetime.fromisoformat(receipt['reads'][-1]['end'])
 ids=set();n=0
 for game in cohort['games']:
  ev=evmap[game['event']]; rr=s.rows(ev);names=sorted(rr);assert len(names)==2
  matches=[g for g in schedule if s.same_teams(names,g['teams'])]
  assert len(matches)==1 and matches[0]['id']==game['schedule_id'] and game['schedule_id'] not in ids
  assert matches[0]['start'].isoformat()==game['start'] and (matches[0]['start']-cutoff).total_seconds()>=95*60
  ids.add(game['schedule_id']); raw={m['ticker']:m for m in ev['markets']}
  for side in game['sides']:
   name=side['team'];assert name in names; other=next(x for x in names if x!=name)
   own=rr[name];opp=rr[other];om=raw[own['ticker']];pm=raw[opp['ticker']]
   assert side['own_yes_ticker']==own['ticker'] and side['opponent_no_ticker']==opp['ticker']
   assert side['own_yes_ask']==b.price(om,'yes_ask') and side['opponent_no_ask']==b.price(pm,'no_ask')
   assert side['own_yes_ask_size']==b.size(om,'yes_ask') and side['opponent_no_ask_size_from_yes_bid']==b.size(pm,'yes_bid')
   assert side['own_yes_ask_size']>0 and side['opponent_no_ask_size_from_yes_bid']>0
   assert abs(1-opp['bid']-side['opponent_no_ask'])<=0.000001
   assert side['forecast']==max(.01,min(.99,1-(opp['bid']+opp['ask'])/2))
   n+=1
 assert len(ids)==cohort['counts']['selected_games'] and n==cohort['counts']['selected_team_sides']
 result={'status':'PASS','verified_games':len(ids),'verified_team_sides':n,'receipt_sha256':sha(H/'receipt_b.json.gz'),'prereg_commit':'c1e64c1db','commit_time':t.isoformat(),'claim_time':claim['at_utc'],'limits':'Checks saved selected rows, not independent venue clock, freshness, event completeness, settlement, complementary-depth API semantics, or execution. No outcomes accessed.'}
 with (H/'verification.json').open('x') as f:json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
 print(json.dumps(result,sort_keys=True))
if __name__=='__main__':main()
