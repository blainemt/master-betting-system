import re
s=open('write.py').read()
s=re.sub(r"title='Nov 2\d[^']*'", "title='Nov 24 Daily best Dabble 16 — all sports pooled (3 NBA, 1 NHL, 2 CFB MACtion; no NFL), highest Dabble no-vig, full board'", s)
a=s.index("            '(today:"); b=s.index("'dropped any player")
s=s[:a]+"            '(today: 3 NBA, 1 NHL, 2 CFB; no NFL; all pregame). 2026-11-24 NBA/NHL model files used; no NFL/CFB model; model_p for DD/TD via independence proxy. Recent NBA participation via ESPN gamelogs (participation.json). Pool = both sides of every open, displayed, two-sided full-game player market the nightly grader can settle; period/alt markets excluded. Every player matched uniquely to the ESPN roster of one of the two teams; '\n            "+s[b:]
s=s.replace("(same caps as Nov 22)","(caps relaxed for a thin 6-game slate: max 3 legs/team, 4/game, 1/player; at 3/game the 16th leg dropped to 55-65% CFB filler)")
s=s.replace("max 2 legs/team, 3/game, 1/player","")
a=s.index("    limitations=["); b=s.index("    legs=legs,games=games)")
s=s[:a]+"""    limitations=['UNVALIDATED: probabilities are Dabble public no-vig only, not calibrated. NHL assists/steals/blocks legs have no model cross-check.',
        'Thin slate (3 NBA, 1 NHL, 2 CFB): only 4 legs are 85%+; 12 legs sit at 67-78%, so the joint is low (~1.3% under independence).',
        'Same-game stacks: 4 legs each in DET@ORL, BOS@WSH, VGK@EDM, DAL@DEN. Correlated; independence joint is approximate.',
        'Back-to-backs: DAL, BOS, WSH, ORL (Franz Wagner) and Jamal Murray/DEN played Nov 23 per ESPN gamelogs; rest decisions can land late — recheck NBA injury reports before placing.',
        'Board decimals 1.14-1.50 are public reference prices; real app multipliers unverified — read the betslip.'],
"""+s[b:]
open('write.py','w').write(s)
