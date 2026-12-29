
from pathlib import Path
import json
F=Path('/workspace/master-betting/research/agent37_fleet')
p=F/'jobs/afl14_worker.py'
s=p.read_text()
a="def nfl_predictions(mk):"
assert a in s
s=s.replace(a,"def nfl_predictions(mk,earliest=False):",1)
a="""def market_base(sp,mk=None):
 Q=books(sp)
 if mk is not None:Q=Q[Q.market==mk]
 O=Q[Q.phase=='open'];C=Q[Q.phase=='close']
 return Q,O,C"""
assert a in s
s=s.replace(a,a+"""
EARLIEST=False
""",1)
# Use a separate implementation only around NFL by temporarily... avoid global mutation.
s=s.replace("""
EARLIEST=False
""","""
EARLIEST=False
_market_base=market_base
def market_base(sp,mk=None):
 Q,O,C=_market_base(sp,mk)
 if EARLIEST and sp=='NFL':O=Q[Q.phase=='open_earliest']
 return Q,O,C
""",1)

a=""" cov=[]
 for season,g in P.groupby('season'):"""
assert a in s
insert=""" if mode in ['best','consensus']:
  global EARLIEST
  saved_folds=len(FOLDS)
  EARLIEST=True
  try:PE,OE,_=nfl_predictions(mk,True)
  finally:EARLIEST=False
  del FOLDS[saved_folds:]
  offers_e=OE if mode=='best' else consensus(OE)
  for th in [.02,.04,.06]:
   ZE=model_bets(PE,offers_e,'NFL',mk,th)
   for per,mask in periods(ZE):
    if per in ['2020-2026','2022-2026']:
     record(ZE[mask],'T1',f'NFL|{mk}|{mode}|earliest_lookahead',f'edge>{th:.2f}|{per}','NFL',mk)
 cov=[]
 for season,g in P.groupby('season'):"""
s=s.replace(a,insert,1)

# Kalshi: if the earliest snapshot lacked a sharp book, use the first multi-book snapshot.
a=""" R=sharp(O) if reference=='sharp' else consensus(O)
 if not len(R):return pd.DataFrame()"""
assert a in s
s=s.replace(a,""" R=sharp(O) if reference=='sharp' else consensus(O)
 if reference=='sharp':
  U=Q[(Q.phase=='open_multi')&(Q.source!='espn_recorded_untimestamped')]
  RU=sharp(U)
  if len(RU):
   have=set(zip(R.sport,R.gid,R.market))
   RU=RU[[x not in have for x in zip(RU.sport,RU.gid,RU.market)]]
   R=pd.concat([R,RU],ignore_index=True)
 if not len(R):return pd.DataFrame()""",1)
p.write_text(s)

p=F/'jobs/afl14_inputs/preregistration.json'
d=json.load(open(p))
d['nfl_opening_amendment']="Before evaluating AFL-14, NFL primary opening lines were defined as the earliest two-sided snapshot between 192 and 6 hours before kickoff, matching the requested weekly Tuesday/Wednesday snapshots. Earliest unrestricted snapshots are retained as a sensitivity test."
json.dump(d,open(p,'w'),indent=1)

p=F/'jobs/afl14_aggregate.py'
s=p.read_text()
a="An opening line is the earliest observed two-sided snapshot at least six hours before the scheduled start."
assert a in s
s=s.replace(a,"For NFL, the primary opening line is the earliest two-sided snapshot within 192 hours and at least six hours before kickoff; unrestricted earliest snapshots are logged as sensitivity tests. For other sports, an opening line is the earliest observed two-sided snapshot at least six hours before the scheduled start.",1)
a="md+=['','### NFL probability accuracy'"
assert a in s
s=s.replace(a,"""md+=['','### NFL sensitivity — earliest observed snapshot, including lookahead lines','']+H
for r in rows:
 if r['track']=='T1' and 'earliest_lookahead' in r['family']:
  md.append(line(r['hypothesis'],r))
md+=['','### NFL probability accuracy'""",1)
p.write_text(s)
