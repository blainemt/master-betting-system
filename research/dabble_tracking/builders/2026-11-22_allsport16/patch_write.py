
import re
s=open('write.py').read()
s=re.sub(r"title='Nov 20[^']*'", "title='Nov 22 Daily best Dabble 16 — all sports pooled (NBA/NHL/NFL; NFL 10 AM games already started), highest Dabble no-vig, full board'", s)
a=s.index("            '(today: 5 NBA"); b=s.index("'dropped any player")
s=s[:a]+"            '(today: 7 NBA, 4-5 NHL pregame, NFL late window 1:05/1:25 PM + SNF 5:20 PM; NFL 10 AM games already started and excluded; 0 CFB). 2026-11-22 nba/nhl/nfl model files exist; model_p available only for DD/TD proxy and pmf markets (none for NFL sacks). Recent NBA participation via ESPN gamelogs (participation.json). Pool = both sides of every open, displayed, two-sided full-game player market the nightly grader can settle; period/alt markets excluded. Every player matched uniquely to the ESPN roster of one of the two teams; '\n            "+s[b:]
s=s.replace("(same caps as Nov 20)","(same caps as Nov 21)")
a=s.index("    limitations=["); b=s.index("    legs=legs,games=games)")
s=s[:a]+"""    limitations=['UNVALIDATED: probabilities are Dabble public no-vig only, not calibrated. 12 NFL sacks Less legs have no model cross-check (no sacks model).',
        'Mix: 12 NFL sacks Less 0.5, 3 NBA double-double Less 0.5, 1 NBA triple-double Less 0.5. NHL legs ranked below cutoff.',
        'Same-game stacks: 3 legs each in NYJ@LAC, JAX@NYG, LV@DEN, MIN vs SF. Sacks-Less legs in one game correlate (game script / pass volume); independence joint is approximate and likely optimistic.',
        'NFL inactives not out at build (posted ~90 min before kickoff); a defender ruled inactive would usually void that leg — recheck before placing.',
        'NY on a back-to-back (Brunson played last night) per ESPN gamelog.',
        'Board decimals 1.10-1.18 suggest reduced multipliers; real app badges unverified — read the betslip.'],
"""+s[b:]
open('write.py','w').write(s)
