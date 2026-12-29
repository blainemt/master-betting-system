from pathlib import Path
p=Path('/workspace/master-betting/research/agent37_fleet/jobs/afl15_aggregate.py')
s=p.read_text()
def rep(a,b):
 global s
 assert a in s,a
 s=s.replace(a,b,1)
rep("R={};V={}", "R={};V={};SUPERSEDED=[]")
rep("""  if s in R:continue
  V[s]=v;""", """  if s in R:
   if b.name!='batch_retry4':continue
   for old in R[s]['ledger']:
    assert not old['primary']
    old=dict(old)
    old['hypothesis']=old['hypothesis']+f"|superseded_v4_shard_{s}"
    old['superseded']=True
    SUPERSEDED.append(old)
  V[s]=v;""")
rep("rows=[r for s in sorted(R) for r in R[s]['ledger']]",
    "rows=[r for s in sorted(R) for r in R[s]['ledger']]+SUPERSEDED")
rep("leg_table('Real-ticket high-probability legs'",
"""md+=['','The AFL-13 canonical tipoff file ends on December 25. For ticket games without a canonical tipoff, AFL-15 uses the earliest staged sportsbook start time. The following December 26 breakdown includes all recorded high-probability legs, including live and unknown-timing legs; closing values are retrospective diagnostics.']
table('December 26 high-probability legs: all timing, diagnostic',['Leg type','Group','Unique legs','Busts','Bust rate','Ask-implied bust rate'],
 [[g['leg_type'],g['group'],g['legs'],g['busts'],pct(g['bust_rate']),pct(g['expected_bust'])] for g in ts.get('dec26_all_timing_diagnostic',[]) if g['legs']])
leg_table('Real-ticket high-probability legs'""")
a=s.index("recommendation='AFL-16:");b=s.index("if promoted:")
s=s[:a]+"""recommendation='AFL-16: run a narrowly frozen paper study of a pre-placement veto when sharp sportsbook fair probability has moved at least 2 percentage points against a high-probability Kalshi leg, combined with a limit on same-player multi-stat legs, using only existing data through 2026-12-26. Expand timestamped player-prop sportsbook coverage and evaluate whole-ticket vetoes walk-forward by date with no game overlap.'
"""+s[b:]
p.write_text(s)
