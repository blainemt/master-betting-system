import json
r=json.load(open('results.json')); s=json.load(open('secondary.json')); AV=json.load(open('/workspace/master-betting/data/engine/availability_v1.json'))
c=r['cells']; L=r['legs']; P=r['parlays']
def f(x,d=3): return 'n/a' if x is None else (f'{x:.{d}f}' if isinstance(x,float) else str(x))
n,nh=c['nba|game'],c['nhl|game']
lines=["# Alt-ladder leg finder + alt-parlay builder: results (Nov 23, 2026, ~7:15 PM PT)","",
"Preregistration: PREREG.md (+3 amendments, all written before any TEST result). TRAIN slates Oct 21 - Nov 8, TEST slates Nov 9 - Nov 23, 2026. Data: 32k graded pregame Kalshi rungs (pick_log, last view >=15 min before start); 0.99/0.01 placeholder asks dropped.","",
"## Verdict",
"- **Nothing promoted.** No sport/family cell passed the preregistered test (ROI>0 at Bonferroni p<0.0083, Brier beats the ask, >=20 games). The live builder is wired but places nothing until a cell passes; every build is logged as SHADOW for forward testing.",
f"- **NBA injury adjustment: built, not promoted.** TEST log-loss change vs no adjustment {n['M2_minus_M1_ll']['mean']:+.5f} (game-clustered p={n['M2_minus_M1_ll']['p_one_sided']:.2f}). Fitted on 2023-25 boxes: each point of a missing rotation player's scoring moves his team's mean by {AV['nba']['a']:.3f} and the opponent's by {AV['nba']['b']:+.3f} (a 30-ppg star out = about 2.7 points of margin).",
f"- **NHL goalie adjustment: built, not promoted** (TEST log-loss change {nh['M2_minus_M1_ll']['mean']:+.5f}, p={nh['M2_minus_M1_ll']['p_one_sided']:.2f}, needed <0.05; the 2023-24 slope also had the wrong sign).",
f"- **Benter blend (TRAIN fit) puts essentially all weight on the Kalshi price** for game lines (model weight negative: nba {r['params']['blend']['nba|game'][1]:.2f}, nfl {r['params']['blend']['nfl|game'][1]:.2f}, nhl {r['params']['blend']['nhl|game'][1]:.2f}; price weight 1.28-1.49). Our game model adds no independent information beyond Kalshi's price right now.",
"","## TEST calibration by sport (rungs priced 75%+ by Kalshi)","| Cell | rungs | games | hit | Kalshi ask | calibrated Model % | Brier blend vs ask (all rungs) |","|---|---|---|---|---|---|---|"]
for k,v in c.items():
    a=v['ask75']; m=v['M3_blend_or_M4']
    lines.append(f"| {k} | {a['n']} | {a['games']} | {f(a['hit'])} | {f(a['ask'])} | {f(a['cal'])} | {f(m['brier'],4)} vs {f(m['ask_brier_same'],4)} |")
lines+=["","## TEST qualifying single legs (cal >= 75%, beats ask + fee + 1c; cost includes fee)","| Cell | legs | games | hit | cal | ask | ROI | 90% CI (game bootstrap) |","|---|---|---|---|---|---|---|---|"]
for k,v in L.items():
    if k.startswith('test'):
        ci=('%+.0f%% to %+.0f%%'%(v['ci90'][0]*100,v['ci90'][1]*100)) if v['ci90'] else 'n/a'
        lines.append(f"| {k[5:]} | {v['n']} | {v['games']} | {f(v['hit'])} | {f(v['cal'])} | {f(v['ask'])} | {v['roi']*100:+.1f}% | {ci} |")
lines+=["","## Alt-parlay builder backtest ($1 tickets, 4-7 legs, <=2 per game, games not reused)","| Split | fill | tickets | wins | legs hit | mean cal joint | mean mult | ROI |","|---|---|---|---|---|---|---|---|"]
for k,v in P.items():
    sp,fl=k.split('|'); lines.append(f"| {sp} | {fl[4:]} | {v['tickets']} | {v['wins']} | {v['legs_hit']} | {f(v['mean_cal_joint'])} | {f(v['mean_mult'],2)} | {v['roi']*100:+.0f}% |")
w=s['walk_forward_tickets_all']
lines+=["",f"Secondary expanding weekly walk-forward (Oct 28 - Nov 23, fill 0.9, not used for promotion): {w['tickets']} tickets, {w['wins']} wins, legs {w['legs_hit']}, ROI {w['roi']*100:+.0f}% (one 9.8x NBA win drives it; too few tickets to mean anything).",
"By sport mix (walk-forward): "+"; ".join(f"{k}: {v['wins']}/{v['tickets']} won, ROI {v['roi']*100:+.0f}%" for k,v in s['walk_forward_tickets_by_sport'].items()),
"","## What this means in plain words",
f"- On NBA nights the 75%+ alt rungs on Kalshi are *overpriced* in TEST: they hit {f(n['ask75']['hit'])} vs a {f(n['ask75']['ask'])} average ask ({n['ask75']['n']} rungs, {n['ask75']['games']} games). An honest finder therefore finds almost no NBA game legs ({L['test|nba|game']['n']} in two weeks). That is why NBA-only nights produce nothing, and the fix is not to lower the bar.",
f"- NFL game alts at 75%+ are *underpriced* in TEST (hit {f(c['nfl|game']['ask75']['hit'])} vs ask {f(c['nfl|game']['ask75']['ask'])}, {c['nfl|game']['ask75']['games']} games) and the finder's NFL legs went {round(L['test|nfl|game']['hit']*L['test|nfl|game']['n'])}/{L['test|nfl|game']['n']} (ROI {L['test|nfl|game']['roi']*100:+.0f}%). That replicates the earlier NFL pocket, but {L['test|nfl|game']['games']} games is below the 20-game bar, so it stays shadow until more Sundays come in.",
f"- NBA player floors looked underpriced in TRAIN (+3% ROI) but flipped in TEST ({f(L['test|nba|prop']['hit'])} hit vs {f(L['test|nba|prop']['cal'])} cal, ROI {L['test|nba|prop']['roi']*100:+.0f}%). Not stable.",
f"- NHL game alts: TEST legs {round(L['test|nhl|game']['hit']*L['test|nhl|game']['n'])}/{L['test|nhl|game']['n']}, ROI {L['test|nhl|game']['roi']*100:+.0f}% (CI spans zero).",
"- Same-game correlation measured on TRAIN is ~0 for game-game and game-prop pairs (rho "+json.dumps({k: round(v,3) for k,v in r['params']['rho'].items()})+"); the builder never credits negative correlation.",
"- Exploratory side-aware blend (home/away/over/under dummies, seen in pooled data) did NOT beat the ask on TEST; dropped.",
"- Tonight's (Nov 23) NBA board through the new builder: 1,272 rung-sides considered, 1 qualifying leg, so no ticket (research/bankroll_scaling/alt_builds/2026-11-23_nba_demo.json).",
"","Files: results.json, secondary.json, tickets.csv, legs.csv, rungs_scored.parquet, games.parquet; params data/engine/alt_ladder_v1.json, data/engine/availability_v1.json; code engine/alt_ladder.py, engine/availability.py, scripts/alt_parlay_build.py."]
open('RESULTS.md','w').write('\n'.join(lines)+'\n')
