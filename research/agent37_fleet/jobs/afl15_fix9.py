from pathlib import Path
p=Path('/workspace/master-betting/research/agent37_fleet/jobs/afl15_aggregate.py')
s=p.read_text()
a="md+=['','## Promotion'"
assert a in s
b="""limitations=[
 'NCAAF shard 23 produced no tests: its 17,044 selected Kalshi legs had no matched sportsbook spread. Canonical NCAAF Kalshi games in the recent data end in September 2026, while recent staged NCAAF sportsbook events begin October 27, 2026.',
 'Circa and Bookmaker had too few matching quotes for a meaningful anchor comparison. Caesars is represented by William Hill US; no separate Caesars or ESPN Bet totals bets qualified at the 3% threshold.',
 'Ten reconstructed tickets record losses greater than their recorded stakes, totaling USD 45.92 beyond those stakes. Reported ticket dollars retain the source values.',
 'The ledger retains 239 superseded exploratory tests from the earlier ticket run; the four ticket shards were rerun to recover December 26 timing using staged sportsbook start times.'
]
md+=['','## Limitations','']+['- '+x for x in limitations]
md+=['','## Promotion'"""
s=s.replace(a,b,1)
s=s.replace("details={str(s):R[s]['details'] for s in sorted(R)},recommendation=recommendation","details={str(s):R[s]['details'] for s in sorted(R)},limitations=limitations,recommendation=recommendation")
p.write_text(s)
