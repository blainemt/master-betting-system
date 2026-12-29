
import re
s=open('write.py').read()
s=re.sub(r"title='Nov 2\d[^']*'", "title='Nov 23 Daily best Dabble 16 — all sports pooled (NBA/NHL/NFL MNF; 0 CFB), highest Dabble no-vig, full board'", s)
a=s.index("            '(today:"); b=s.index("'dropped any player")
s=s[:a]+"            '(today: 10 NBA, 7 NHL, NFL MNF CIN@WSH 5:15 PM; 0 CFB; all pregame). 2026-11-23 model files used where present; model_p for DD/TD via independence proxy; none for NFL sacks. Recent NBA participation via ESPN gamelogs (participation.json). Pool = both sides of every open, displayed, two-sided full-game player market the nightly grader can settle; period/alt markets excluded. Every player matched uniquely to the ESPN roster of one of the two teams; '\n            "+s[b:]
s=s.replace("(same caps as Nov 21)","(same caps as Nov 22)")
a=s.index("    limitations=["); b=s.index("    legs=legs,games=games)")
s=s[:a]+"""    limitations=['UNVALIDATED: probabilities are Dabble public no-vig only, not calibrated. 3 NFL sacks Less legs have no model cross-check (no sacks model).',
        'Mix: 11 NBA double-double Less 0.5, 2 NBA triple-double Less 0.5, 3 NFL sacks Less 0.5. NHL legs ranked below cutoff.',
        'Same-game stacks: 3 legs each in PHX@NO and CIN@WSH; 2 each in BKN@MIN, MIL@TOR, LAC@HOU. Correlated; independence joint likely optimistic.',
        'NFL MNF inactives posted ~90 min before kickoff (~3:45 PM PT); recheck before placing.',
        'Darryn Peterson and Josh Giddey played last night (back-to-back) per ESPN gamelog; NBA injury reports update through the afternoon.',
        'Board decimals 1.10-1.19 suggest reduced multipliers; real app badges unverified — read the betslip.'],
"""+s[b:]
s=s.replace("# Daily best Dabble 16 — all sports (Nov 22)","# Daily best Dabble 16 — all sports (Nov 23)")
open('write.py','w').write(s)
