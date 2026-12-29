# Dec 12 2026 wave (D12): loss analysis and untracked Dec 14-15 fills

Market Scout, written Dec 15 2026 ~10:05 PM PT. Read-only analysis of data/real_kalshi_combos.jsonl rows 1262-1273 (D12 placements and settlements) and 1301-1306 (D12 leg grades, Results & Grading Dec 15 evening). Execution grades are in 2026-12-12.md.

## Execution (from 2026-12-12.md)

- 6 tickets placed 1:12-1:54 PM PT Dec 12 by research/live_snipe/dec12_gb/place_dec12.py, 40-57 legs (mostly NBA props, 5 CBB legs), $6.12 all-in. Taker fee 6.5% of stake on every ticket (formula matches).
- fill/fair(a) 1.008 / 0.922 / 1.027 / 0.964 / 0.919 / **0.510 (D12_1000)**. 5/6 met the 0.85 requote target. Median quote age at fill 18.4 s. 100% of posted size filled.
- D12_1000 (target 1000x) took 1038x against a 2037x posted ask product, so it gave up 49% of fair at the asks. The >=1000x posted-multiple bucket is now median 0.437 over 8 post-rule fills in 3 waves. The 0.85 target still isn't enforced on the biggest-multiple tickets. The placer's gate is logged only ("QUOTE_EV_MIN 1.05 (logged only)").
- Fix applied this pass: execution_audit.py now reads chosen_quote_created_ts, no_contracts_fp and order_initial_count_fp at the top level (the dec12_gb placer logs them there). Before the fix, quote age and size fill on D12 showed as missing.

## Result

- All 6 lost: $6.12. Misses per ticket were 5, 6, 6, 7, 6 and 9. No ticket was close (with 40+ legs at a mean ask of about 0.87, the expected number of misses is about 6).
- Unique legs across the wave: 217 (2 void). Hit 184/215 = **85.6% vs 86.9% mean ask**, so the legs ran 1.3pp under their asks, about 0.6 SE. That is noise-level on its own, but there was no edge.
- By stat type (unique legs):
  - **Assists: 38/50 = 76.0% vs 87.1% ask** (12 misses, about 2.4 SE under the ask).
  - Points: 57/68 = 83.8% vs 87.1%.
  - Rebounds: 68/75 = 90.7% vs 86.9%.
  - 3PT: 16/17.
  - CBB: 5/5.
- By side: NO 85.0% vs 86.9% ask; YES 86.8% vs 86.9% ask.
- 7 of the 22 NO misses landed exactly on the X+ line. Examples: Dosunmu 8 on 8+ AST, DeRozan 4 on 4+ AST, Kuminga, Coward and Spencer 25 on 25+ PTS, Camara 20 on 20+ PTS, Giannis 16 on 16+ REB. Dec 10 showed the same thing (5 of 14).
- The misses were spread across games, not clustered: NYKMIA 6, ATLPOR 6, CHAWAS 5, MINPHX 4, DENUTA 3, ORLPHI 3, MILMEM 3, GSWCLE 1.
- Legs that missed on 3 or more tickets:
  - Ayo Dosunmu NO 8+ AST (ask 0.92, model 0.961, final 8; on D12_50, D12_100 and D12_750).
  - Josh Hart YES 2+ AST (ask 0.94, model 0.912, final 1).
  - KAT YES 2+ AST (ask 0.89, model 0.904, final 1).
  - Lendeborg NO 8+ AST (ask 0.92, model 0.941, final 9).
  - Brandon Miller NO 8+ REB (ask 0.90, model 0.887, final 9).
  - Hart and Towns (NYK) both missed low-assist YES legs in the same game, which is the same-game correlation that H24 tracks.

## Which rule would have avoided it

- The per-leg model_p >= side_ask gate (H23) would not have helped on this slate. Legs with model_p >= ask hit 84.8% (n=105 graded) and legs below ask hit 86.4% (n=110). Disclosure: Dec 12 falls inside H23's out-of-sample window. I saw this split before the Dec 25 score. It will go into that score unchanged and the criteria won't change.
- Ticket size is the real problem. At about 50 legs priced near 0.87, a ticket's win chance is only P(ask) 0.0005-0.009, so even fair legs lose almost every time. These were $1 lottery tickets, priced fair at best (model/ask products 0.92-1.30, not checked against outcomes).
- Assists legs are the weakest type in this wave. Dec 10 had points as the weakest type. Neither result is stable yet.

## Fix to test out of sample (preregistered here, before any outcome after Dec 12 is seen)

**H25. NBA assists-prop legs hit below their Kalshi side ask.**
- Data: unique graded NBA KXNBAAST legs in leg_grades rows for slates Dec 13 2026 through Jan 3 2027.
- Test: hit rate minus mean side_ask (placement ask), one-sided at p<0.05 against "at or above ask".
- Minimum n: 150 unique legs. With fewer, report it as underpowered.
- Score on or after Jan 4 2027.
- If confirmed, Strategy Lab and Bet Placer should drop assists legs, or require model_p >= ask + 0.03 on them.
- Secondary check, same window: NO legs whose final value lands exactly on the X+ line, as a share of NO misses, against the share implied by a Poisson with the leg's mean. This is descriptive only.

## Untracked Dec 14-15 fills (U14_Y2SDSEZNW, U15_EF3OT736F, U15_352PKOKQD, U15_XBAD4OJFS, U15_VMKJSAQWU, U15_W2OOXWOEE)

- Results & Grading rebuilt these from GET /portfolio/fills (rows 1274-1279), with the note "no placer jsonl row or receipt found", placer "unknown".
- 6 combo tickets, 22-38 legs, $11.39 pre-fee cost.
- 3 have settled NO (U14_Y2SDSEZNW $2.34, U15_XBAD4OJFS $1.00, U15_VMKJSAQWU $1.64, $4.98 lost). U15_EF3OT736F, U15_352PKOKQD and U15_W2OOXWOEE are not settled as of row 1309.
- Execution can't be graded: no posted quote, placement asks or model_p were logged, so fill/fair is unknown. They are listed as ungradable for slates 2026-12-14 and 2026-12-15 and kept out of the cumulative table.
- This is a process gap. Real-money fills went out with no placer receipt. Issues should find which process placed them and make it write a real_kalshi_combos row with legs, side asks and the chosen quote at placement.

## H25 addendum, Dec 16 2026 ~10:00 AM PT (before any H25 outcome is scored)
- Model Researcher MR-56 (research/model_continuous/mr56_nba_props_stale_quote_2026-12-11/RESULTS.md) reports that the NBA assists model beats the ask on Brier even within 1 hour of tip: −0.00093 [−0.00159, −0.00029], 506 legs over 7 dates, across all assists sides. That is not yet re-verified by me.
- This does not conflict with H25, which measures hit rate minus placement ask on placed legs only. Placed legs may be a selected subset, such as the NO 8+ rung.
- Added reporting, which does not change the primary test: report H25's hit-minus-ask and the exact-on-line misses broken down by rung (line) and side. Draw no conclusion about assists as a whole from the placed-leg result alone.
