s=open('participation.py').read()
s=s.replace("for x in xs:\n  lg=x['league']; key","for x in xs:\n  if x['league'] not in SP: continue\n  lg=x['league']; key")
open('participation.py','w').write(s)
w=open('write.py').read()
a=w.index("(today: 4 NBA"); b=w.index("Recent participation verified")
w=w[:a]+"(today: 9 NBA, 0 NHL, 0 NFL, 3 CFB in window [ISU@UCF, CLEM@DUKE, ORE@MSU]; no NHL games on today's ESPN NHL scoreboard). NBA DD/TD Less checked against a raw independence proxy from production pts/reb/ast pmfs (nba_2026-11-20.json, built Nov 19 7:49 AM PT); no nhl/nfl 2026-11-20 model files. "+w[b:]
w=w.replace("Ranked by Dabble no-vig; max 1 leg/team, 2/game (opponents only), 1/player. With 1/team the greedy pick is the joint-maximizing set.","Ranked by Dabble no-vig; max 2 legs/team, 3/game, 1/player (Nov 20: relaxed from 1/team,2/game because 9 NBA games give only 18 slots and the best CFB leg was 70%; relaxed set raises joint from 6.3% to 10.0%). DD Less legs are not points props, so the one-points-prop-per-team rule is not triggered.")
w=w.replace("title='Nov 20 Daily best Dabble 16 — all sports pooled (NBA/NHL/NFL TNF/CFB board), highest Dabble no-vig, full board'","title='Nov 20 Daily best Dabble 16 — all sports pooled (NBA/CFB in window; no NHL/NFL today), highest Dabble no-vig, full board'")
a=w.index("limitations=["); b=w.index("legs=legs,games=games)")
w=w[:a]+"""limitations=['UNVALIDATED: probabilities are Dabble public no-vig only, not calibrated; calibration registry certifies nothing.',
        'All 16 legs are NBA double-double Less 0.5; model check is a raw independence proxy (uncalibrated). Darius Acuff Jr. proxy is ~9 pts BELOW market.',
        'Same-game stacks: 3 legs in TOR@DET, NO@OKC; 2 in IND@CLE, WSH@CHI, HOU@DEN; 2 per team for DET, NO, HOU. DD-Less legs are positively correlated via minutes/blowouts, so independence joint is approximate (likely conservative for all-hit).',
        'CFB best leg was 70% (Aiden Flora TD More); no NHL/NFL games today.',
        'Board decimals 1.10-1.27 suggest reduced multipliers; real app badges unverified — read the betslip.',
        'NBA injury statuses not final at build; many teams on a back-to-back (rest risk). A DNP usually voids a Dabble leg.'],
    """+w[b:]
open('write.py','w').write(w)
