import re
s=open('write.py').read()
s=re.sub(r"title='Nov 2\d[^']*'", "title='Nov 25 Daily best Dabble 16 — all sports pooled (9 NBA, 14 NHL, 1 NFL; no CFB today), highest Dabble no-vig, full board'", s)
a=s.index("            '(today:"); b=s.index("'dropped any player")
s=s[:a]+"            '(today: 9 NBA, 14 NHL, 1 NFL GB@LAR; no CFB on ESPN today; all pregame). 2026-11-25 NBA/NHL/NFL model files used; no model for NFL sacks; model_p for DD via independence proxy. Recent NBA participation via ESPN gamelogs (participation.json). Pool = both sides of every open, displayed, two-sided full-game player market the nightly grader can settle; period/alt markets excluded. Every player matched uniquely to the ESPN roster of one of the two teams; '\n            "+s[b:]
s=s.replace("(caps relaxed for a thin 6-game slate: max 3 legs/team, 4/game, 1/player; at 3/game the 16th leg dropped to 55-65% CFB filler)","(caps: max 3 legs/team, 4/game, 1/player; all same-game stacks are same-direction Less legs, which correlate positively)")
a=s.index("    limitations=["); b=s.index("    legs=legs,games=games)")
s=s[:a]+"""    limitations=['UNVALIDATED: probabilities are Dabble public no-vig only, not calibrated. NFL sacks legs have no model cross-check.',
        '13 of 16 legs are NBA Less 0.5 double-doubles; 3 are GB defenders Less 0.5 sacks (same team, same game).',
        'Same-game stacks: 4 legs BKN@MIL, 3 MIA@PHI, 3 GB@LAR, 2 MIN@OKC, 2 LAC@MEM. Correlated; independence joint is approximate.',
        'Jaylen Brown (PHI) and Ty Jerome (MEM) only recently returned per ESPN gamelogs; recheck NBA injury reports before placing.',
        'Board decimals 1.10-1.24 are public reference prices; several legs likely carry shield/reduced multipliers in the app; real app multipliers unverified — read the betslip.'],
"""+s[b:]
open('write.py','w').write(s)
