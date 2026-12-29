# Dec 3 2026 missed-leg autopsy (Results & Grading, written Dec 8 2026 PT)

North star: every ticket should win. A missed leg is a selection miss, and this report treats each one that way: which leg missed, what the final stat was, and which model rule would have kept it out.

## Bottom line

- **30 Kalshi combo tickets settled on Dec 3 (PT). All 30 lost.** Stake was $31.4636 and pnl was −$31.4636 (from the settlement rows; the regrade rows copy those values and are not summed).
- **61 distinct legs missed at least once.** 11 of them each killed 4 or more tickets (the "top misses"). The 11 top misses account for 102 of the 153 missed-leg entries across the 30 tickets.
- **16 of the 30 tickets lost only to the top-11 legs.** The other 14 had at least one missed leg outside the top 11. Fixing only the top legs would not have saved those 14.
- **Every one of the 11 top misses had a raw `model_p` at or above its ask, but 10 of the 11 had a calibrated `cal_use` at or below its ask.** The one exception is Bourque, at +0.005 over a 0.88 NO ask. The floor gate for NBA/NHL legs was `p_adj >= model_floor`, so none of these legs had to show an edge over the market after calibration. That is the selection failure these legs share.
- **Reuse made it worse.** 17 of the 30 placed files carry `reuse: true` with the note "REUSE=1: distinct-leg pool exhausted for this cell, legs reused from filled tickets". Those 17 were all placed between 2:56 and 4:29 PM PT.

Confidence: **high** on the counts, leg sides, asks, Kalshi results and ESPN final stats. **Moderate** on the causes. The box scores show what happened but not why (for example, why Okoro played 18 minutes). **Low** on whether any proposed fix works out of sample. None of the fixes has been backtested here.

## Sources and checks

| Check | Result |
|---|---|
| Final-regrade rows (`is_correction` true, `ref_id` ends `_final_regrade`, source `results_grading_final_regrade_20261203`) for tickets settled Dec 3 PT | 30 rows, 30 distinct tags |
| Original settlement rows for the same 30 tickets | 30, all `won` false |
| Placed files `research/live_snipe/dec03_hp/placed_<TAG>.json` | 30, same 30 tags |
| Placed-file legs vs public Kalshi `mve_selected_legs` for each combo ticker | 30 of 30 identical (ticker and side); leg counts also match regrade `n_legs` |
| `side_ask` in the regrade `missed_legs_final` vs placed-file `side_ask` | 153 of 153 missed-leg entries match |
| Every missed leg in the regrade rows is one of its ticket's Kalshi legs | yes, 0 exceptions |
| Every distinct leg (390) re-checked against public Kalshi market `result` | 328 hit, 61 missed, 1 void (`KXNHLPTS-26DEC03SJNYR-NYRPDOROFEYEV16-2` NO, scalar/Cancelled, in IBa and QRa). 0 contradictions with the regrade rows |
| Final stats | ESPN summary API `summary?event=<id>` for 401892851 (WSH@EDM), 401892849 (CHI@NSH), 401892852 (DAL@SEA), 401910087 (CLE@CHI), 401910089 (UTAH@POR), 401917378 (UCSB@CSUB) |

Direction note: on Kalshi, "X: 3+ points" resolves YES if the player records 3 or more points. A NO leg on it is a bet that the player records **fewer than** 3 points. All the NHL "points NO" legs below lost because the player reached the line.

## Step 1–2: tally of missed legs (Dec 3 tickets)

Ask = `side_ask` for the leg's side. `model_p` is the raw model probability in the placed file. `cal_use` is the calibrated/haircut probability the placed file used.

| # | Leg (Kalshi ticker) | Side | Side ask | model_p | p_adj | cal_use | Missed / appeared | Tickets missed |
|---|---|---|---|---|---|---|---|---|
| 1 | KXNHLPTS-26DEC03WSHEDM-EDMCMCDAVID97-3 (McDavid 3+ pts) | NO | 0.75 (0.76 in QNa) | 0.8767 | 0.8379 | 0.735 (0.745 in QNa) | **13 / 13** | IBa, QNa, VCa, WAa, VAa, TFa, RHa, RFa, TDa, PBa, RDa, RBa, QAa |
| 2 | KXNHLPTS-26DEC03CHINSH-NSHROREILLY90-2 (O'Reilly 2+ pts) | NO | 0.74 | 0.7983 | 0.7650 | 0.7250 | **12 / 12** | GFa, VCa, WAa, VAa, TFa, RHa, RFa, TDa, PBa, RDa, RBa, QAa |
| 3 | KXNBAPTS-26DEC03UTAPOR-PORSCISSOKO91-5 (Cissoko 5+ pts) | YES | 0.75 | 0.8213 | 0.7911 | 0.7200 | **12 / 12** | HAa, VCa, WAa, VAa, TFa, RHa, RFa, TDa, PBa, RDa, RBa, QAa |
| 4 | KXNBAREB-26DEC03CLECHI-CHIPWILLIAMS44-2 (P. Williams 2+ reb) | YES | 0.74–0.75 | 0.7872 | 0.7582 | 0.7298 | **12 / 12** | HAa, VCa, WAa, VAa, TFa, RHa, RFa, TDa, PBa, RDa, RBa, QAa |
| 5 | KXNBAREB-26DEC03CLECHI-CHIIOKORO35-2 (Okoro 2+ reb) | YES | 0.76–0.78 | 0.8294 | 0.7988 | 0.7492 | **12 / 12** | HAa, VCa, WAa, VAa, TFa, RHa, RFa, TDa, PBa, RDa, RBa, QAa |
| 6 | KXNBAAST-26DEC03UTAPOR-UTAKGEORGE3-4 (Keyonte George 4+ ast) | YES | 0.75–0.76 | 0.7928 | 0.7636 | 0.7395 | **12 / 12** | GJa, VCa, WAa, VAa, TFa, RHa, RFa, TDa, PBa, RDa, RBa, QAa |
| 7 | KXNBAREB-26DEC03UTAPOR-UTAABAILEY19-8 (A. Bailey 8+ reb) | NO | 0.80 | 0.8015 | 0.7716 | 0.7850 | **8 / 8** | GJa, VCa, WAa, VAa, TFa, RFa, TDa, RBa |
| 8 | KXNHLPTS-26DEC03CHINSH-NSHMBOURQUE22-2 (Bourque 2+ pts) | NO | 0.88 | 0.8979 | 0.8582 | 0.8650 | **6 / 6** | GCa, SAa, MAa, MGa, MFa, JAa |
| 9 | KXNHLPTS-26DEC03DALSEA-SEAVDUNN29-2 (V. Dunn 2+ pts) | NO | 0.88 | 0.9186 | 0.8512 | 0.8650 | **6 / 6** | GCa, SAa, MAa, MGa, MFa, JAa |
| 10 | KXNCAAMBGAME-26DEC03UCSBCSB-UCSB (UC Santa Barbara ML) | YES | 0.80–0.81 | 0.8764 | 0.8144 / 0.8416 | 0.80–0.81 | **5 / 5** | IBa, VCa, WAa, VAa, QXa |
| 11 | KXNHLPTS-26DEC03WSHEDM-WSHCHUTSON44-2 (C. Hutson 2+ pts) | NO | 0.82 | 0.8871 | 0.8478 | 0.8050 | **4 / 4** | QRa, VCa, WAa, VAa |
| 12 | KXNCAAMBTOTAL-26DEC03SDAKUNF-148 (S. Dakota@N. Florida over 147.5) | YES | 0.82 | 0.8594 | 0.8798–0.8804 | 0.82 | 2 / 2 | IBa, QDa |
| 13–61 | 49 more distinct legs, each missed on 1 ticket | mixed | — | — | — | — | 1 / … | see "Ticket-level view" below |

The "appeared in" counts come from the Kalshi `mve_selected_legs` of each combo, which match the placed files exactly.

### Assistant Coach's claimed counts: all confirmed

| Claim | Verified | Verdict |
|---|---|---|
| McDavid PTS 3+ NO: 13/13 | 13 missed / 13 appeared, side NO, Kalshi result YES (McDavid 3 pts) | **Right** |
| O'Reilly 2+ NO: 12/12 | 12 / 12, NO, Kalshi YES (3 pts) | **Right** |
| Cissoko 5+ YES: 12/12 | 12 / 12, YES, Kalshi NO (2 pts) | **Right** |
| P. Williams REB 2+ YES: 12/12 | 12 / 12, YES, Kalshi NO (1 reb) | **Right** |
| Okoro REB 2+ YES: 12/12 | 12 / 12, YES, Kalshi NO (0 reb) | **Right** |
| K. George AST 4+ YES: 12/12 | 12 / 12, YES, Kalshi NO (3 ast). This is **Keyonte** George (Utah), ticker `UTAKGEORGE3-4`. Kyshawn George (Washington, `WASKGEORGE18-6` AST 6+ NO) is a different leg that missed on 1 ticket (GFa) | **Right**, with the name clarified |
| A. Bailey REB 8+ NO: 8/8 | 8 / 8, NO, Kalshi YES (8 reb) | **Right** |
| Bourque 2+ NO: 6/6 | 6 / 6, NO, Kalshi YES (2 pts) | **Right** |
| V. Dunn 2+ NO: 6/6 | 6 / 6, NO, Kalshi YES (2 pts) | **Right** |

Coach's list leaves out two more legs that each killed 4 or more tickets: **UC Santa Barbara ML YES (5/5)** and **Cole Hutson 2+ points NO (4/4)**.

## Step 3: top misses, actual stats, cause, fix to test

All final stats are from the ESPN box scores. "Cause" names only what the box score shows. Anything else is marked unknown.

| Leg | Side | Side ask | Misses / app. | Actual final stat | model_p vs ask | Cause (verified from box score) | Fix to test |
|---|---|---|---|---|---|---|---|
| McDavid 3+ pts | NO | 0.75–0.76 | 13/13 | 1 G + 2 A = **3 pts**, TOI 23:25 | 0.8767 vs 0.75 → model above ask; cal_use 0.735 below | Reached exactly 3. EDM beat WSH 4–2 (periods 0-0, 1-1, 3-1). Why the model gave NO 0.877 is unknown | **No NO on a superstar scorer's points line of 3+ unless calibrated p beats the ask by a set margin**, plus cap reuse (below). Separately, require `cal_use > side_ask` for every leg |
| O'Reilly 2+ pts | NO | 0.74 | 12/12 | 0 G + 3 A = **3 pts**, TOI 14:39 (PP 4:02) | 0.7983 vs 0.74; cal_use 0.725 below | All 3 points were assists in a NSH 6–0 win over CHI. All 4 NSH points-NO legs on our tickets missed (O'Reilly 3, Stamkos 3, Bourque 2, Marchessault 2) | **Team-scoring cap on NHL points-NO legs**: limit the number of same-team NO legs and the tickets they sit on; add a team-offense adjustment for points-NO legs. Test on graded NHL points-NO history |
| Cissoko 5+ pts | YES | 0.75 | 12/12 | **2 pts**, 0-5 FG (0-4 3PT), 28 min, starter | 0.8213 vs 0.75; cal_use 0.720 below | Played 28 minutes but shot 0-5. POR beat UTA 118–109 (periods POR 13/40/33/32, UTA 23/29/24/33) | **Shot-based check for low-line points YES**: require a minimum projected FGA / usage; reject when calibrated p ≤ ask |
| P. Williams 2+ reb | YES | 0.74–0.75 | 12/12 | **1 reb**, 14 min, off bench | 0.7872 vs 0.75; cal_use 0.7298 below | Low minutes. Cause of the short minutes unknown. The game was not a blowout (CLE won 116–104; CLE led after every quarter: 26-23, 58-54, 85-78) | **Minutes floor for NBA rebound YES legs** (projected minutes, recent-minutes trend, starter flag); reject when calibrated p ≤ ask |
| Okoro 2+ reb | YES | 0.76–0.78 | 12/12 | **0 reb**, 18 min, starter | 0.8294 vs 0.77; cal_use 0.7492 below | Starter played only 18 minutes. Cause unknown. CHI actually outrebounded CLE 49–46, so a team rebounding shortage does not explain it | **Minutes floor for NBA rebound YES legs**; reject when calibrated p ≤ ask |
| Keyonte George 4+ ast | YES | 0.75–0.76 | 12/12 | **3 ast**, 40 min | 0.7928 vs 0.76; cal_use 0.7395 below | One short in a full 40 minutes. UTA had 21 team assists | No verified stat-based cause. The one verified failure is selection: calibrated p (0.7395) was below the ask (0.75–0.76). **Require `cal_use > side_ask`** |
| A. Bailey 8+ reb | NO | 0.80 | 8/8 | **8 reb** (2 OR, 6 DR), 38 min | 0.8015 vs 0.80 (+0.0015); cal_use 0.785 below | Landed exactly on the line in 38 minutes. UTA was outrebounded 52–34 by POR | **Avoid NO legs whose line sits at the player's typical rebound level**; require a calibrated edge over the ask |
| Bourque 2+ pts | NO | 0.88 | 6/6 | 0 G + 2 A = **2 pts**, TOI 14:31 (PP 3:47) | 0.8979 vs 0.88; cal_use 0.865 **below** | Both points were assists in a NSH 6–0 win | Team-scoring cap on NHL points-NO legs; require `cal_use > side_ask` |
| V. Dunn 2+ pts | NO | 0.88 | 6/6 | 0 G + 2 A = **2 pts**, TOI 21:08 | 0.9186 vs 0.88; cal_use 0.865 below | Two assists in SEA 4–3 over DAL. model_p (0.9186) was well above p_adj (0.8512) | Require `cal_use > side_ask`; test whether raw model_p is overconfident on defenseman points-NO |
| UC Santa Barbara ML | YES | 0.80–0.81 | 5/5 | **UCSB 67, CSUB 72** (halves 32-32, 35-40) | 0.8764 vs 0.80–0.81; cal_use 0.80–0.81 ≤ ask | UCSB lost. ESPN team stats: UCSB 42% FG, 6-20 3PT; CSUB 53% FG, 48 points in the paint. `injury_at_entry`: "NCAAB: no injury feed in model" | Require `cal_use > side_ask` for CBB moneylines; add a CBB injury/availability check (currently none) |
| C. Hutson 2+ pts | NO | 0.82 | 4/4 | 1 G + 1 A = **2 pts**, TOI 24:03 (PP 4:59) | 0.8871 vs 0.82; cal_use 0.805 below | Defenseman with nearly 5 minutes of PP time reached 2 | Test a PP-time input for NHL defenseman points-NO legs; require `cal_use > side_ask` |

### What the model numbers show

- **Raw model above the market, calibrated below it.** On all 11 top misses, raw `model_p` was at or above the side ask. For 10 of 11, the calibrated `cal_use` was below the ask (Bourque: model_p 0.8979 vs ask 0.88, cal_use 0.865). Across all 389 distinct graded Dec 3 legs (void excluded), `cal_use` was below the side ask for 327 and above it for 4.
- **Caveat on `cal_use`.** `research/live_snipe/dec03_hp/floor_rule_label_note.md` says that for NBA/NHL, `cal_use` is "a policy haircut, not a fitted calibration" (YES 0.973×ask, NO ask−0.015, NHL NO ask−0.105 at ask≥0.90). So `cal_use ≤ ask` is partly built in for NHL/NBA legs. The floor gate for NBA/NHL legs was `p_adj >= model_floor`. **The selection failure is that no leg had to beat the market price after calibration.**
- **Reuse.** 17 of 30 placed files have `reuse: true` ("distinct-leg pool exhausted for this cell, legs reused from filled tickets"), all placed 2:56–4:29 PM PT. The 11 tickets that carried all six of Coach's six legs (VCa, WAa, VAa, TFa, RHa, RFa, TDa, PBa, RDa, RBa, QAa) were all placed between 4:00 and 4:29 PM PT.

### Fixes to test (for Loss Autopsy and Model Researcher)

1. **Calibrated-edge gate:** accept a leg only if `cal_use > side_ask` (plus fee). On Dec 3 this would have removed 10 of the 11 top misses on `cal_use`. Whether it removes more winners than losers has to be tested on graded history before it is adopted.
2. **Per-leg ticket cap:** at most 2 tickets per distinct leg per slate. When the distinct-leg pool runs out, build fewer or shorter tickets instead of reusing (`REUSE=1`). Correlation Analyst's `research/correlation/DIAGNOSIS.md` proposes a cap of 3 and simulated 17 of 30 Dec 3 tickets kept; I have not re-run that simulation.
3. **NBA minutes floor for low-line rebound/points YES legs** (Okoro 18 min, P. Williams 14 min). Test using projected minutes or recent-minutes trend.
4. **NHL points-NO team-scoring adjustment and same-team cap** (all 4 NSH points-NO legs missed in a 6–0 NSH win), plus a check on superstar scorers' points NO (McDavid).
5. **CBB moneylines:** there is no injury feed in the model (`injury_at_entry` for UCSB). Test adding one.

## Ticket-level view (all 30 Dec 3 tickets, placed order)

"Of the six" = Coach's six legs (McDavid, O'Reilly, Cissoko, P. Williams, Okoro, K. George). "Top 11" = all legs that killed 4 or more tickets.

| # | Ticket | Placed (PT) | Legs | Missed legs | Of the six carried | Of the six missed | Of top 11 carried | Of top 11 missed | Missed legs outside top 11 |
|---|---|---|---|---|---|---|---|---|---|
| 1 | Bd | 10:21 | 53 | 3 | 0 | 0 | 0 | 0 | NCAAMBSPREAD-26DEC03MONTNAU-MONT16 NO; NHLPTS-26DEC03SJNYR-NYRWCUYLLE50-2 NO; NHLPTS-26DEC03SJNYR-SJAWENNBERG21-2 NO |
| 2 | QDa | 10:26 | 2 | 1 | 0 | 0 | 0 | 0 | NCAAMBTOTAL-26DEC03SDAKUNF-148 YES |
| 3 | QNa | 10:31 | 22 | 5 | 1 | 1 | 1 | 1 | NCAAMBSPREAD-26DEC03JMUELON-ELON6 NO; NCAAMBSPREAD-26DEC03SDAKUNF-SDAK8 NO; NHLPTS-26DEC03SJNYR-NYRJMILLER8-2 NO; NHLPTS-26DEC03SJNYR-NYRMZIBANEJAD93-2 NO |
| 4 | QPa | 10:33 | 15 | 4 | 0 | 0 | 0 | 0 | NCAAMBSPREAD-26DEC03JMUELON-ELON2 NO; NHLPTS-26DEC03NYIPHI-NYITDEANGELO77-1 NO; NHLPTS-26DEC03SJNYR-NYRETOLVANEN17-1 NO; NHLPTS-26DEC03SJNYR-NYRSDURZI5-1 NO |
| 5 | QRa | 10:33 | 24 | 2 | 0 | 0 | 1 | 1 | NHLPTS-26DEC03SJNYR-NYRAFOX23-2 NO |
| 6 | QVa | 10:40 | 26 | 6 | 0 | 0 | 0 | 0 | NCAAMBGAME-26DEC03JMUELON-JMU YES; NCAAMBSPREAD-26DEC03IDSTSUU-IDST8 NO; NCAAMBSPREAD-26DEC03UCSBCSB-CSB2 NO; NHLPTS-26DEC03CBJCAR-CARKMILLER19-1 NO; NHLPTS-26DEC03NJOTT-NJJHUGHES86-2 NO; NHLPTS-26DEC03WSHEDM-EDMEBOUCHARD2-2 NO |
| 7 | QXa | 10:42 | 24 | 2 | 0 | 0 | 1 | 1 | NCAAMBSPREAD-26DEC03MONTNAU-MONT11 NO |
| 8 | GAa | 12:58 | 37 | 6 | 0 | 0 | 0 | 0 | NCAAMBSPREAD-26DEC03IDSTSUU-IDST13 NO; NCAAMBSPREAD-26DEC03UVULBSU-LBSU7 NO; NCAAMBTOTAL-26DEC03BINGLMC-124 YES; NHLPTS-26DEC03CBJCAR-CBJKJOHNSON91-2 NO; NHLPTS-26DEC03NJOTT-NJAGRITSYUK81-2 NO; NHLPTS-26DEC03WSHEDM-EDMVPODKOLZIN92-2 NO |
| 9 | GCa | 13:09 | 32 | 4 | 0 | 0 | 2 | 2 | NCAAMBTOTAL-26DEC03BINGLMC-129 YES; NHLPTS-26DEC03CHINSH-NSHJMARCHESSAULT81-2 NO |
| 10 | GFa | 13:10 | 17 | 5 | 1 | 1 | 1 | 1 | NBA3PT-26DEC03WASMIA-MIAPLARSSON9-1 YES; NBAAST-26DEC03WASMIA-WASKGEORGE18-6 NO; NBAPTS-26DEC03WASMIA-WASTJOHNSON12-10 NO; NHLPTS-26DEC03CHINSH-NSHSSTAMKOS91-2 NO |
| 11 | GJa | 13:12 | 39 | 9 | 1 | 1 | 2 | 2 | NBA3PT-26DEC03WASMIA-MIARCONWELL4-3 NO; NBAAST-26DEC03WASMIA-MIABADEBAYO13-6 NO; NBAPTS-26DEC03WASMIA-WASADYBANTSA4-25 NO; NBAPTS-26DEC03WASMIA-WASASARR20-5 YES; NBAREB-26DEC03WASMIA-MIABADEBAYO13-12 NO; NCAAMBGAME-26DEC03CBUUCSD-UCSD YES; NCAAMBSPREAD-26DEC03WRSTMILW-WRST17 NO |
| 12 | HAa | 14:51 | 27 | 9 | 3 | 3 | 3 | 3 | NBAAST-26DEC03WASMIA-MIADMITCHELL2-12 NO; NBAREB-26DEC03CLECHI-CHIBHIELD8-6 NO; NBAREB-26DEC03WASMIA-MIABPORTIS95-8 NO; NBAREB-26DEC03WASMIA-WASADAVIS23-14 NO; NBAREB-26DEC03WASMIA-WASBCOULIBALY0-2 YES; NCAAMBTOTAL-26DEC03SDAKUNF-150 YES |
| 13 | HCa | 14:52 | 33 | 5 | 0 | 0 | 0 | 0 | NBA3PT-26DEC03UTAPOR-PORSHENDERSON00-4 NO; NBAAST-26DEC03CLECHI-CHIJGIDDEY3-6 YES; NBAPTS-26DEC03UTAPOR-PORSHENDERSON00-20 NO; NBAPTS-26DEC03WASMIA-WASKGEORGE18-25 NO; NBAREB-26DEC03UTAPOR-UTABSENSABAUGH28-2 YES |
| 14 | IBa | 14:56 | 36 | 3 | 1 | 1 | 2 | 2 | NCAAMBTOTAL-26DEC03SDAKUNF-148 YES |
| 15 | JAa | 15:09 | 33 | 2 | 0 | 0 | 2 | 2 | none |
| 16 | MAa | 15:52 | 39 | 2 | 0 | 0 | 2 | 2 | none |
| 17 | MFa | 15:57 | 38 | 2 | 0 | 0 | 2 | 2 | none |
| 18 | MGa | 15:57 | 37 | 2 | 0 | 0 | 2 | 2 | none |
| 19 | PBa | 16:00 | 21 | 6 | 6 | 6 | 6 | 6 | none |
| 20 | QAa | 16:03 | 20 | 6 | 6 | 6 | 6 | 6 | none |
| 21 | RBa | 16:06 | 22 | 7 | 6 | 6 | 7 | 7 | none |
| 22 | RDa | 16:07 | 19 | 6 | 6 | 6 | 6 | 6 | none |
| 23 | RFa | 16:08 | 22 | 7 | 6 | 6 | 7 | 7 | none |
| 24 | RHa | 16:10 | 20 | 6 | 6 | 6 | 6 | 6 | none |
| 25 | SAa | 16:10 | 34 | 2 | 0 | 0 | 2 | 2 | none |
| 26 | TDa | 16:15 | 20 | 7 | 6 | 6 | 7 | 7 | none |
| 27 | TFa | 16:16 | 20 | 7 | 6 | 6 | 7 | 7 | none |
| 28 | VAa | 16:22 | 38 | 9 | 6 | 6 | 9 | 9 | none |
| 29 | VCa | 16:25 | 36 | 9 | 6 | 6 | 9 | 9 | none |
| 30 | WAa | 16:29 | 38 | 9 | 6 | 6 | 9 | 9 | none |

Reading it: 16 tickets (JAa through WAa, rows 15–30) had no missed leg outside the top 11. The 14 morning and early-afternoon tickets (rows 1–14) all had 1 to 7 missed legs outside the top 11. Their causes were not checked in this pass (unknown). IBa and QRa each also had one voided leg (Dorofeyev), which counts as neither hit nor miss.

## Unknowns

- Why Okoro (starter, 18 min) and P. Williams (14 min) played short minutes: unknown. No injury flag was logged at entry (both "not listed" on the official NBA PDF, ESPN and snapshot).
- Why the model's raw `model_p` was above the market on legs that missed: not diagnosed here.
- Pre-game injury/lineup status for NHL players: the placed files say "no official NHL feed; goalie/lineup not independently confirmed".
- Correlation Analyst's note that the McDavid NO ask "drifted .87 -> .75 during the day": not verified here. In the placed files, McDavid's `side_ask` was 0.76 at 10:31 AM PT (QNa) and 0.75 from 2:56 PM PT on.

## For Loss Autopsy and Model Researcher

The 11 top misses, with their actual stats and the fixes above, should go to Loss Autopsy and Model Researcher. Main asks: (1) test a calibrated-edge gate (`cal_use > side_ask`) on graded history; (2) test a per-leg ticket cap of 2; (3) test an NBA minutes floor for low-line YES props; (4) test an NHL points-NO same-team cap and a superstar check; (5) grade the 49 single-ticket missed legs the same way.
