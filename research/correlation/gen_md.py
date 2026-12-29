import csv,json
M=list(csv.DictReader(open('missed_legs.csv')))
S=list(csv.DictReader(open('signal_tests_chrono.csv')))
S2=list(csv.DictReader(open('signal_tests.csv')))
C=json.load(open('concentration_by_day.json'))
CAP=json.load(open('cap_sim_rules.json'))
def nm(l): return l.replace('KX','',1)
o=[]
o.append('# Missed shared legs, signals, and concentration (Correlation Analyst, Dec 8 2026 PT)\n')
o.append('Paper analysis from local files only (`ticket_legs.csv`, Forward Tracker log, local ESPN/NHL box scores in `data/raw/nba_box` and `nhl_box`, `data/cbb/games.parquet`). Real tickets exist for slates placed Dec 1–4 and Dec 8 (66 tickets); there are no real tickets placed Dec 5–7, so the leg history here covers games Dec 2–4. Anything not in those files is marked unknown.\n')
o.append('## 1. The Dec 3 claim: verified\nEach of the six legs missed in every ticket that carried it: McDavid points 3+ NO 13 of 13, the other five 12 of 12.\n')
six=[m for m in M if int(m['tickets_sunk'])>=12]
o.append('| Leg | Tickets (all missed) | Model p / calibrated p / price at entry | Actual line | Most likely reason (from data) |\n|---|---|---|---|---|')
reasons={
 'EDMCMCDAVID97-3':'Ordinary variance: 3 points in 23.4 min TOI (5-game avg 25.3), exactly on the line. Ask drifted .87 -> .75 during the day (market moved toward YES); unknown what news drove it.',
 'UTAKGEORGE3-4':'Ordinary variance: 3 assists in 40 min (projected 35.0), one short of the line. No injury flag (tracker: "Not listed").',
 'PORSCISSOKO91-5':'Shooting variance: 2 points in 28 min (projected 27.2), 0 threes; no minutes problem.',
 'CHIIOKORO35-2':'Minutes shortfall: 18 min vs projected 27.2 (5-game avg 30.2), 0 rebounds. Cause unknown (final margin 12; this does not establish a blowout effect). Tracker injury field "Not listed".',
 'CHIPWILLIAMS44-2':'Low minutes plus one short: 14 min vs projected 19.6 (5-game avg 18.2), 1 rebound vs 2+. Cause of the short minutes unknown.',
 'NSHROREILLY90-2':'Scoring variance against a low-TOI role: 3 points in 14.7 min TOI (5-game avg 19.8), line was 2+ NO. Why TOI was low is unknown (no lineup data).'}
for m in six:
    key=[k for k in reasons if k in m['leg']][0]
    o.append(f"| {nm(m['leg'])} | {m['tickets_sunk']} of {m['tickets_carrying']} | {m['model_p']} / {m['cal_p']} / {m['price_implied']} | {m['stat_line']} | {reasons[key]} |")
o.append('\nFor all six, the raw model p was 3–12 points above the price, but the calibrated p was 1.5–3 points **below** the price (McDavid .745 vs .76, George .739 vs .76, Cissoko .72 vs .75, Okoro .749 vs .77, Williams .73 vs .75, O\'Reilly .725 vs .74). Calibrated, none of the six had an edge over its ask.\n')
o.append('This is not specific to the six: across the 982 unique ticket legs that have both a calibrated p and an entry price, calibrated p averaged 1.4 points below the ask and was below it for 78% of them; the 790 graded ones hit 0.829 vs 0.831 priced and 0.823 calibrated. Legs on these tickets were priced about fairly, so single legs carry no cushion and any multi-leg stack depends on concentration control.\n')
o.append('## 2. Every leg that sank 2+ real tickets (Dec 2–4 games)\n`price` = ticket side ask at entry; where a Dec 2 ticket did not log it, the tracker last pre-tip ask is used (marked unknown if neither exists). Reason text is limited to what the files show.\n')
o.append('| Leg | Sunk / carried | Model p | Cal p | Price | Stat line | Likely reason |\n|---|---|---|---|---|---|---|')
for m in M:
    o.append(f"| {nm(m['leg'])} | {m['tickets_sunk']}/{m['tickets_carrying']} | {m['model_p']} | {m['cal_p']} | {m['price_implied'] or 'unknown'} | {m['stat_line']} | {m['reason']} |")
o.append('\nPatterns visible in the table: (a) every missed NHL points NO leg finished exactly on the line or one above it (McDavid, O\'Reilly, Bourque, Dunn, Hutson, Snuggerud, Barzal, Cagnoni) with TOI from 14.5 to 24.1 minutes: outcome variance on thin margins, no pre-game signal identified; (b) six NCAAB total-over legs on Dec 4 (4 tickets each) all finished under their lines; across the whole Dec 4 slate the tracker\'s NCAAB total-YES legs hit 62 of 96 (0.646) vs 0.853 calibrated, a slate-wide same-direction miss; (c) four Dec 2 NBA assists YES legs at 2+ with model ~.57–.62 (calibrated .53–.60) missed together on 3 tickets, all with 0–1 assists in 20–33 min.\n')
o.append('## 3. Pre-game signals tested on the other graded legs\nUnit: unique graded NBA/NHL prop legs with tracker snapshots (3,209 legs). Metric: excess = actual hit rate minus the leg\'s calibrated p (negative = signal catches overrated legs). CIs resample games. Chronological split: fit Dec 2–4, test Dec 5–7. The Dec 3 case sits inside "fit".\n')
o.append('| Signal (flag) | Split | Flagged n / games | Excess hit vs cal_p (95% CI) |\n|---|---|---|---|')
for s in S: o.append(f"| {s['signal']} | {s['split']} | {s['n']} / {s['games']} | {s['excess']} ({s['lo']} to {s['hi']}) |")
o.append('\nVerdicts:\n- Raw model p minus ask >= 0.05 and ask fell >= 0.04 since the first snapshot fired on several of the six legs, but across all other legs they show no excess misses (about 0.00 to -0.04 with CIs covering 0, OOS +0.02/-0.00): they fit this one slate, not a pattern. Do not use as filters.\n- Last-5-games side rate <= 0.4 (player cleared our side in at most 2 of 5): fit +0.03 (not negative), test -0.13 [-0.23, -0.02], n 119 in 27 games; <= 0.2 test -0.39 on n = 30. Direction is inconsistent between fit and test, so it is a candidate for forward testing only. **It flagged none of the six** (their last-5 side rates were 0.6–1.0), so it would not have changed Dec 3.\n- NBA YES legs with projected minutes < 28: excess -0.06 (fit, 5 games) and -0.03 (test, 13 games, CI covers 0). Weak and from few games; it flags Cissoko, Williams and Okoro but not George or McDavid.\n- Net: no pre-game signal tested explains the six misses or reliably predicts misses elsewhere. Unknowns: lineup/rotation news, NHL projected TOI (tracker has none), opponent defense, and line-move cause were not available in the files.\n')
o.append('## 4. Shared-leg concentration\n`effective tickets` = n^2 / sum_ij (|legs_i ∩ legs_j| / min(|legs_i|,|legs_j|)); identical tickets count as 1.\n')
o.append('| Placed | Tickets | Distinct legs | Mean legs/ticket | Max tickets on one leg | Effective tickets | Max tickets killed by one miss |\n|---|---|---|---|---|---|---|')
for c in C: o.append(f"| {c['day']} | {c['tickets']} | {c['distinct_legs']} | {c['mean_legs']} | {c['max_tickets_per_leg']} | {c['n_eff']} | {c['max_killed_by_one_miss']} |")
o.append('\nDec 3 detail (30 tickets, all settled and lost): 16 tickets carried at least one of the six legs (11 carried all six, 1 carried three, 4 carried one); 14 carried none of the six and still lost to other misses; 26 of 30 had at least one miss outside the six. Only four tickets lost solely because of the six legs (PBa, QAa, RDa, RHa; 19–21 legs each, every other leg graded as a hit, posted multiples 132.9x, 144.3x, 146.0x, 168.1x; actual fill multiples may differ).\n')
o.append('Calibration check on the reused legs: Dec 3 legs on 6+ tickets hit 31 of 40 vs 32.3 expected from calibrated p; legs on 2+ tickets hit 93 of 105 vs 87.1 expected; all 709 tracker legs that day hit 0.817 vs 0.829 calibrated. The legs were not worse than priced; what made the day costly is that nine of the 40 reused legs missed, each in 6–13 tickets.\n')
o.append('### Proposed cap\n**At most 3 tickets per distinct leg per slate** (about 10% of a 30-ticket day). If the distinct-leg pool runs out, build fewer tickets or shorter tickets rather than reuse (the Dec 8 log records `REUSE=1: distinct-leg pool exhausted`). Simulation on the real Dec 1–8 tickets, keeping tickets in placement order and dropping any that would exceed the cap:\n')
o.append('| Day | Tickets placed | Kept at cap 3 | Effective tickets actual -> capped | Kept at cap 4 | Effective capped |\n|---|---|---|---|---|---|')
byk={}
for r in CAP: byk[(r['rule'],r['day'])]=r
for c in C:
    a=byk[('flat3',c['day'])]; b=byk[('flat4',c['day'])]
    o.append(f"| {c['day']} | {a['N']} | {a['kept']} | {a['n_eff_actual']} -> {a['n_eff_kept']} | {b['kept']} | {b['n_eff_kept']} |")
o.append('\nOn Dec 3 a cap of 3 keeps 17 of 30 tickets and raises effective tickets from 5.1 to 11.2; the worst single miss would kill 3 tickets instead of 13. A tiered cap by calibrated p (3 below .85, 5 for .85–.95, 8 at .95+) gives the same Dec 1–8 result. Limits: this is a drop-tickets simulation, a real builder would substitute legs; Dec 2 and Dec 8 were already at or below 3 per leg.\n')
o.append('## Data caveats\n- Box-score matching by jersey and name matched 2,719 of 3,521 tracker prop legs (the rest have no box in the local files or no unique match); 19 matches contradicted the graded result and were discarded; all six Dec 3 legs match their graded result.\n- Tracker `injury` is the NBA forecast status ("Not listed" for all six NBA legs); no NHL lineup, goalie or TOI projection exists in the tracker (`proj_min` is empty for NHL).\n- 58 settled tickets over about 5 slates: too small to say anything about edge.\n')
open('/workspace/master-betting/research/correlation/DIAGNOSIS.md','w').write('\n'.join(o))
print(len('\n'.join(o)))
