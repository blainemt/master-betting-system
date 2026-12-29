# Dabble results tracker — Oct 25–Nov 2, 2026

**No full-ticket wins can be verified.** All 15 reconstructed primary tickets have at least one losing leg. Blaine's statement that every delivered ticket was placed is the placement basis; missing platform receipts do not cause us to discard delivered slips. His recollection that two won cannot be reconciled to two all-leg wins from this archive.

The best reconstructed tickets are Oct 31 **13/16**, Nov 1 TD-safe **14/16**, and Nov 2 **14/16**. These qualify for partial Hedge returns under the standard table, not full wins. Actual shielded/boosted payouts and most stakes were not saved, so **cash profit and dollar ROI remain unknown**. The Oct 31 source explicitly estimates only **0.081x at 13/16** after shields, despite the unadjusted table paying 8x. Nov 1 TD-safe contains low-payout, heavily favored Less TDs; its 20x unadjusted scenario is not an estimate of its actual return. The two reported wins may refer to partial payouts or a submitted variant that differs from the saved delivery; this is an inference, not a verified reconciliation.

The search covered `research/`, `data/lists/`, `data/dabble_board/`, `data/iteration/` and available `codex_*` paths. The initial `rg -il dabble` inventory has 981 paths in [discovery_paths.txt](discovery_paths.txt). There are 24 retained manifests: 15 primary tickets, two morning revisions, one optional Kahuna variant, one ambiguous 20-candidate delivery, two ungrouped candidate sets, and three Oct 21 tickets outside the window. No separate Oct 25–27 delivery was recoverable. Board captures are quotes, not extra tickets. Empty/unavailable plan builders (including W35) and the Nov 3 policy-only `tomorrow_plan.json` contribute no slips.

**Overall accuracy:** primary ticket exposures **137/236 = 58.1%**, Wilson 95% **[51.7%, 64.2%]**, plus 1 void. Removing repeated exposure gives **117/189 = 61.9%**, Wilson **[54.8%, 68.5%]**, plus 1 void. Every primary pick has a result. The sole remaining unresolved pick is in the ambiguous Oct 29 candidate pool.

The W/L column means all active legs hit (W) or at least one lost (L). It does not mean cash profit. Hit/total drops DNPs and pushes. Payout columns below are **gross standard-table scenarios per $1**, with shields, boosts and correlation adjustments unknown. The local [payout JSON](../../data/dabble_payouts.json) agrees with the checked [Dabble payout-adjustment help page](https://help.dabblefantasy.com/en/articles/12124973-payout-calculations-for-voided-or-adjusted-picks). Removed legs reduce the ticket size; a ticket below two active legs refunds.

| Delivery date | Slip | Hits/active | W/L | Voids | Standard gross return/$1 | Source |
|---|---|---:|---|---:|---:|---|
| 2026-10-28 | 2026-10-28_less16 | 10/16 | L | 0 | 0.5x | [DABBLE_LESS_SLIP_SCORE.json](../../research/loop_runs/unders_less_wave24_2026-10-28/DABBLE_LESS_SLIP_SCORE.json) |
| 2026-10-29 | 2026-10-29_slip1 | 7/14 | L | 0 | 0x | [best20_2026-10-29.json](../../data/lists/best20_2026-10-29.json) |
| 2026-10-30 | 2026-10-30_3k15 | 7/15 | L | 0 | 0x | [DABBLE_3K_2026-10-30.md](../../research/live_snipe/oct30/DABBLE_3K_2026-10-30.md) |
| 2026-10-30 | 2026-10-30_3k16 | 7/16 | L | 0 | 0x | [DABBLE_3K16_2026-10-30.md](../../research/live_snipe/oct30/DABBLE_3K16_2026-10-30.md) |
| 2026-10-30 | 2026-10-30_7k | 8/16 | L | 0 | 0x | [DABBLE_7K_2026-10-30.md](../../research/live_snipe/oct30/DABBLE_7K_2026-10-30.md) |
| 2026-10-30 | 2026-10-30_kahuna | 7/16 | L | 0 | 0x | [DABBLE_KAHUNA_2026-10-30.md](../../research/live_snipe/oct30/DABBLE_KAHUNA_2026-10-30.md) |
| 2026-10-30 | 2026-10-30_last2 | 9/16 | L | 0 | 0x | [DABBLE_LAST2_2026-10-30.md](../../research/live_snipe/oct30/DABBLE_LAST2_2026-10-30.md) |
| 2026-10-30 | 2026-10-30_slip1 | 8/16 | L | 0 | 0x | [SLIPS_2026-10-30_final.md](../../research/live_snipe/oct30/SLIPS_2026-10-30_final.md) |
| 2026-10-30 | 2026-10-30_slip2 | 7/15 | L | 1 | 0x | [SLIPS_2026-10-30_final.md](../../research/live_snipe/oct30/SLIPS_2026-10-30_final.md) |
| 2026-10-30 | 2026-10-30_slip3 | 6/16 | L | 0 | 0x | [DABBLE_SLIP3_2026-10-30.md](../../research/live_snipe/oct30/DABBLE_SLIP3_2026-10-30.md) |
| 2026-10-31 | 2026-10-31_d16 | 13/16 | L | 0 | 8x | [slip.json](../../research/live_snipe/oct31/dabble16/slip.json) |
| 2026-11-01 | 2026-11-01_props16 | 10/16 | L | 0 | 0.5x | [dabble_props16_2026-11-01.md](../../data/lists/dabble_props16_2026-11-01.md) |
| 2026-11-01 | 2026-11-01_td_safe | 14/16 | L | 0 | 20x | [dabble_td16_2026-11-01.md](../../data/lists/dabble_td16_2026-11-01.md) |
| 2026-11-01 | 2026-11-01_td_scorer | 10/16 | L | 0 | 0.5x | [dabble_td16_2026-11-01.md](../../data/lists/dabble_td16_2026-11-01.md) |
| 2026-11-02 | 2026-11-02_d16 | 14/16 | L | 0 | 20x | [today_slips.json](../../research/codex_review_2026-11-02/today_slips.json) |

**The full-win list is empty.** To make the strongest tickets reviewable, their misses were:

- **2026-10-31_d16:** Trevor Moore less 2.5 shots_on_goal (actual 3.0); Brandon Miller less 3.5 assists (actual 5.0); Sam Malinski less 2.5 shots_on_goal (actual 3.0).
- **2026-11-01_td_safe:** Isaiah Williams less 0.5 anytime_td (actual 1.0); Dak Prescott less 0.5 rush_tds (actual 1.0).
- **2026-11-02_d16:** Toumani Camara less 4.5 rebounds (actual 5.0); Jonathan Kuminga less 6.5 rebounds (actual 10.0).

**More vs Less, unique delivered normal lines.** A normal line is the exact saved Dabble strike; a shield or boost on the same strike remains a normal line for accuracy. Duplicate tickets do not multiply N. Optional variants, replaced drafts, candidate pools and 1Q picks do not enter this primary full-game scorecard. TDs are shown explicitly because their hit rates and payout adjustments differ greatly from ordinary props.

The reference is **52.92% per leg for a standard 16-leg Hedge**, found by solving the full payout-weighted expected return, including all partial tiers. Standard All-In alternatives require **57.74% (2 legs)**, **55.03% (3)** and **54.07% (6)**. The summary JSON contains every size/mode. These benchmarks assume equal independent leg probabilities. A marginal hit rate above the benchmark does not prove the actual ticket was profitable, especially with shields or same-game correlation. “Above/below” means the entire marginal Wilson interval clears/falls below the 16-Hedge reference; “crosses” means it does not.

| Sport / stat | Less: hits/N; rate [Wilson 95%] | More: hits/N; rate [Wilson 95%] | Interval vs 52.92% |
|---|---|---|---|
| ALL / ALL | 101/166; 60.8% [53.3%, 67.9%] | 16/23; 69.6% [49.1%, 84.4%] | Less: above; More: crosses |
| NBA / ALL | 55/96; 57.3% [47.3%, 66.7%] | 6/7; 85.7% [48.7%, 97.4%] | Less: crosses; More: crosses |
| NBA / assists | 14/23; 60.9% [40.8%, 77.8%] | 1/1; 100.0% [20.7%, 100.0%] | Less: crosses; More: crosses |
| NBA / points | 8/10; 80.0% [49.0%, 94.3%] | 0/0; — | Less: crosses |
| NBA / points rebounds assists | 7/13; 53.8% [29.1%, 76.8%] | 0/0; — | Less: crosses |
| NBA / rebounds | 2/5; 40.0% [11.8%, 76.9%] | 2/2; 100.0% [34.2%, 100.0%] | Less: crosses; More: crosses |
| NBA / threes | 24/45; 53.3% [39.1%, 67.1%] | 3/4; 75.0% [30.1%, 95.4%] | Less: crosses; More: crosses |
| NFL / ALL | 17/22; 77.3% [56.6%, 89.9%] | 10/16; 62.5% [38.6%, 81.5%] | Less: above; More: crosses |
| NFL / anytime td | 9/10; 90.0% [59.6%, 98.2%] | 10/16; 62.5% [38.6%, 81.5%] | Less: above; More: crosses |
| NFL / receptions | 2/4; 50.0% [15.0%, 85.0%] | 0/0; — | Less: crosses |
| NFL / rush tds | 5/6; 83.3% [43.6%, 97.0%] | 0/0; — | Less: crosses |
| NFL / rush yds | 1/2; 50.0% [9.5%, 90.5%] | 0/0; — | Less: crosses |
| NHL / ALL | 29/48; 60.4% [46.3%, 73.0%] | 0/0; — | Less: crosses |
| NHL / points | 12/20; 60.0% [38.7%, 78.1%] | 0/0; — | Less: crosses |
| NHL / shots on goal | 17/28; 60.7% [42.4%, 76.4%] | 0/0; — | Less: crosses |

**Without TDs:** Less **87/150; 58.0% [50.0%, 65.6%]**; More **6/7; 85.7% [48.7%, 97.4%]**. The More sample is too small for a reliable side comparison.

**Best/worst delivered stat types:** among side/stat cells with N≥10, Less anytime TD is 9/10 (90%), and Less NBA points is 8/10 (80%); their Wilson lower bounds are 59.6% and 49.0%. The weakest N≥10 cells are NBA threes Less 24/45 (53.3%) and NBA PRA Less 7/13 (53.8%). Rebounds Less is only 2/5 (40%), too small for the ranked comparison. Removing legacy Less-TD picks materially lowers overall Less accuracy; no policy change follows from these small samples.

**Broader pick_log normal-line comparison.** These are archived displayed forecasts, not extra placed tickets. The first pregame capture is retained per venue/event/player/stat/strike/side, in the same Oct 25–Nov 2 event-date window. A Dabble record must have `line == dabble_line`. A Kalshi record must exactly match a Dabble normal-strike event/player/stat/line; integer alt floors or nearby lines are not substituted. Both directions may exist on the same underlying stat; they remain dependent observations. Grouped audit rows retain original pick-log IDs in the compressed file linked from the summary JSON.

**Dabble:** 6279/10756 settled; 534 void and 2724 unresolved; 102 distinct events represented. Unresolved observations are excluded from hit-rate denominators, and their absence can bias accuracy.

| Sport / stat | Less: hits/N; rate [Wilson 95%] | More: hits/N; rate [Wilson 95%] | Interval vs 52.92% |
|---|---|---|---|
| ALL / ALL | 4114/6534; 63.0% [61.8%, 64.1%] | 2165/4222; 51.3% [49.8%, 52.8%] | Less: above; More: below |
| NBA / ALL | 2822/4482; 63.0% [61.5%, 64.4%] | 1518/3087; 49.2% [47.4%, 50.9%] | Less: above; More: below |
| NBA / assists | 489/718; 68.1% [64.6%, 71.4%] | 188/370; 50.8% [45.7%, 55.9%] | Less: above; More: crosses |
| NBA / blocks | 45/66; 68.2% [56.2%, 78.2%] | 13/22; 59.1% [38.7%, 76.7%] | Less: above; More: crosses |
| NBA / points | 493/757; 65.1% [61.7%, 68.4%] | 215/471; 45.6% [41.2%, 50.2%] | Less: above; More: below |
| NBA / points assists | 156/267; 58.4% [52.4%, 64.2%] | 142/318; 44.7% [39.3%, 50.1%] | Less: crosses; More: below |
| NBA / points rebounds | 178/320; 55.6% [50.1%, 61.0%] | 195/418; 46.7% [41.9%, 51.4%] | Less: crosses; More: below |
| NBA / points rebounds assists | 462/740; 62.4% [58.9%, 65.8%] | 219/466; 47.0% [42.5%, 51.5%] | Less: above; More: below |
| NBA / rebounds | 473/741; 63.8% [60.3%, 67.2%] | 215/383; 56.1% [51.1%, 61.0%] | Less: above; More: crosses |
| NBA / rebounds assists | 137/244; 56.1% [49.9%, 62.2%] | 147/265; 55.5% [49.5%, 61.3%] | Less: crosses; More: crosses |
| NBA / steals | 71/109; 65.1% [55.8%, 73.4%] | 28/62; 45.2% [33.4%, 57.5%] | Less: above; More: crosses |
| NBA / threes | 318/520; 61.2% [56.9%, 65.2%] | 156/312; 50.0% [44.5%, 55.5%] | Less: above; More: crosses |
| NFL / ALL | 144/283; 50.9% [45.1%, 56.7%] | 168/287; 58.5% [52.8%, 64.1%] | Less: crosses; More: crosses |
| NFL / pass tds | 8/13; 61.5% [35.5%, 82.3%] | 9/14; 64.3% [38.8%, 83.7%] | Less: crosses; More: crosses |
| NFL / pass yds | 11/20; 55.0% [34.2%, 74.2%] | 11/23; 47.8% [29.2%, 67.0%] | Less: crosses; More: crosses |
| NFL / reception yds | 41/91; 45.1% [35.2%, 55.3%] | 69/116; 59.5% [50.4%, 68.0%] | Less: crosses; More: crosses |
| NFL / receptions | 59/109; 54.1% [44.8%, 63.2%] | 54/82; 65.9% [55.1%, 75.2%] | Less: crosses; More: above |
| NFL / rush yds | 25/50; 50.0% [36.6%, 63.4%] | 25/52; 48.1% [35.1%, 61.3%] | Less: crosses; More: crosses |
| NHL / ALL | 1148/1769; 64.9% [62.6%, 67.1%] | 479/848; 56.5% [53.1%, 59.8%] | Less: above; More: above |
| NHL / assists | 389/577; 67.4% [63.5%, 71.1%] | 55/102; 53.9% [44.3%, 63.3%] | Less: above; More: crosses |
| NHL / goals | 272/374; 72.7% [68.0%, 77.0%] | 2/9; 22.2% [6.3%, 54.7%] | Less: above; More: crosses |
| NHL / points | 50/81; 61.7% [50.8%, 71.6%] | 92/146; 63.0% [54.9%, 70.4%] | Less: crosses; More: above |
| NHL / saves | 15/22; 68.2% [47.3%, 83.6%] | 5/9; 55.6% [26.7%, 81.1%] | Less: crosses; More: crosses |
| NHL / shots on goal | 422/715; 59.0% [55.4%, 62.6%] | 325/582; 55.8% [51.8%, 59.8%] | Less: above; More: crosses |

**Kalshi:** 39/60 settled; 5 void and 19 unresolved; 30 distinct events represented. Unresolved observations are excluded from hit-rate denominators, and their absence can bias accuracy.

| Sport / stat | Less: hits/N; rate [Wilson 95%] | More: hits/N; rate [Wilson 95%] | Interval vs 52.92% |
|---|---|---|---|
| ALL / ALL | 34/49; 69.4% [55.5%, 80.5%] | 5/11; 45.5% [21.3%, 72.0%] | Less: above; More: crosses |
| NBA / ALL | 9/18; 50.0% [29.0%, 71.0%] | 5/10; 50.0% [23.7%, 76.3%] | Less: crosses; More: crosses |
| NBA / assists | 5/5; 100.0% [56.6%, 100.0%] | 1/1; 100.0% [20.7%, 100.0%] | Less: above; More: crosses |
| NBA / points | 0/1; 0.0% [0.0%, 79.3%] | 1/3; 33.3% [6.1%, 79.2%] | Less: crosses; More: crosses |
| NBA / points assists | 0/1; 0.0% [0.0%, 79.3%] | 0/0; — | Less: crosses |
| NBA / points rebounds | 0/1; 0.0% [0.0%, 79.3%] | 0/0; — | Less: crosses |
| NBA / rebounds | 0/1; 0.0% [0.0%, 79.3%] | 3/3; 100.0% [43.9%, 100.0%] | Less: crosses; More: crosses |
| NBA / rebounds assists | 0/0; — | 0/1; 0.0% [0.0%, 79.3%] | More: crosses |
| NBA / threes | 4/9; 44.4% [18.9%, 73.3%] | 0/2; 0.0% [0.0%, 65.8%] | Less: crosses; More: crosses |
| NFL / ALL | 0/1; 0.0% [0.0%, 79.3%] | 0/0; — | Less: crosses |
| NFL / receptions | 0/1; 0.0% [0.0%, 79.3%] | 0/0; — | Less: crosses |
| NHL / ALL | 25/30; 83.3% [66.4%, 92.7%] | 0/1; 0.0% [0.0%, 79.3%] | Less: above; More: crosses |
| NHL / assists | 1/1; 100.0% [20.7%, 100.0%] | 0/0; — | Less: crosses |
| NHL / goals | 24/28; 85.7% [68.5%, 94.3%] | 0/0; — | Less: above |
| NHL / points | 0/0; — | 0/1; 0.0% [0.0%, 79.3%] | More: crosses |
| NHL / shots on goal | 0/1; 0.0% [0.0%, 79.3%] | 0/0; — | Less: crosses |

In the larger Dabble display cohort, NBA assists Less **489/718 (68.1%; 64.6–71.4%)** and NHL goals Less **272/374 (72.7%; 68.0–77.0%)** have high descriptive rates. NBA points+assists More **142/318 (44.7%; 39.3–50.1%)** and NBA points More **215/471 (45.6%; 41.2–50.2%)** are among the weakest N≥100 cells. These are selected displayed cohorts over a few slates, not an out-of-sample proof of an exploitable betting edge. The Kalshi exact-normal sample is only 60 settled picks; its large NHL no-goal component cannot be generalized to normal NBA overs/unders or to all Kalshi wagers.

Wilson 95% intervals are the requested binomial intervals, not game-cluster or portfolio uncertainty. Same-game outcomes, opposite sides and shared players violate independence. Neither all displayed rows nor their positive-looking confidence bounds establish realized ROI. The report does not pool the delivered-ticket and displayed-forecast populations.

**Retained revisions, variants, candidate pools and earlier entries:**

| Date | Artifact | Cohort | Hits/active | Void | Unresolved | Ticket reconstruction |
|---|---|---|---:|---:|---:|---|
| 2026-10-21 | 2026-10-21_entry1 | pre_window | 12/16 | 0 | 0 | exact_delivered_top_legs |
| 2026-10-21 | 2026-10-21_entry2 | pre_window | 11/16 | 0 | 0 | exact_delivered_top_legs |
| 2026-10-21 | 2026-10-21_entry3 | pre_window | 12/16 | 0 | 0 | exact_delivered_top_legs |
| 2026-10-29 | 2026-10-29_initial_top20 | ungrouped_candidates | 9/20 | 0 | 0 | ranked_pool_not_ticket |
| 2026-10-29 | 2026-10-29_slip2 | ambiguous_delivery | 7/20 | 0 | 1 | submitted_subset_unknown_20_candidates |
| 2026-10-30 | 2026-10-30_1q_candidates | ungrouped_candidates | 5/18 | 0 | 0 | ticket_groupings_unknown |
| 2026-10-30 | 2026-10-30_kahuna_variant | offered_variant | 7/16 | 0 | 0 | exact_delivered_top_legs |
| 2026-10-30 | 2026-10-30_slip1_morning | archived_revision | 9/15 | 1 | 0 | exact_draft_top16 |
| 2026-10-30 | 2026-10-30_slip2_morning | archived_revision | 6/15 | 1 | 0 | exact_draft_top16 |

The Oct 29 slip-2 final JSON has **20 ranked candidates**, while Dabble's saved maximum is 16. The old postmortem calls all 20 “played”; it cannot establish the submitted subset. All 20 are retained and graded as a candidate pool, rather than silently discarding four. **Dejounte Murray (NO), Less 1.5 threes**, is absent from the exact final box and game roster; the summary injury status is Day-To-Day, which does not prove DNP. This pick remains unresolved. A known losing subset means any submitted 16 of these 20 would still contain losses, but exact ticket payout cannot be reconstructed. The earlier live-board check refers to a different revision; its stale Rantanen/Zion changes are not applied to the final JSON.

The Oct 29 original top20 is a distinct candidate pool, not another 20-leg entry. The Oct 30 morning slips and fewer-boosts Kahuna variant are preserved separately; their delivery as alternatives does not prove separate submissions or backup swaps. The 1Q file has **18 individual picks, 5/18 hit**; it gives no exact ticket grouping. Terrence Shannon was explicitly skipped. 1Q outcomes were recomputed from final play-by-play, including a full-game scoring reconciliation, and were excluded from full-game normal-line accuracy.

The Nov 1 TD-safe and TD-scorer versions include **George Holani** and **Jaxon Smith-Njigba** from CHI@SEA, actually played **Nov 2**. Both original delivery dates and true event dates remain in the ledger. This was a historical violation of the today-only instruction, not a void. The delivered Less-TD version also predates the current More-only TD policy. Devontez Walker, Brock Wright and Cody White have no summary box row; exact ESPN event rosters/statistics prove `gamesPlayed=1` and zero TDs. They are wins for Less, not inferred DNPs.

Three Oct 21 entries were retained as a pre-window appendix (12/16, 11/16, 12/16), because they have actual recorded stakes. None is a full win. Their moved-line/adjustment uncertainty prevents treating standard-table scenarios as real profit.

**Files and validation:**

- [Per-pick ledger](../../data/real_bets/dabble_ledger.csv): player/team/stat/line/More-Less, delivery/event dates, source, grade and evidence URL; revisions and candidate pools are labeled.
- [Slip summary and scorecards](../../data/real_bets/dabble_slips_summary.json): all slip results, empty full-winner list, partial-return scenarios, Wilson intervals, exact normal-line comparison and break-even tables.
- [Reusable grader](../dabble_tracking/grade_dabble.py), [usage](../dabble_tracking/README.md), [manifests](../dabble_tracking/slips/), [source hashes](source_manifest.json), and [final evidence manifest](../dabble_tracking/evidence/manifest.json).
- Nine settlement regression tests passed: missing players, nonfinals, explicit DNP, pushes/leg-count reduction, partial wins, unresolved payout suppression, refunds, quarter evidence, and payout benchmarks. `grade_dabble.py --check` reproduces both task-created output files without rewriting them.

The database was read only; no app/recorder restart, bets, push or deletions. Existing real-bet files and historical frozen lists were not edited. The two requested Dabble output paths were absent at task start and finalized as new task artifacts. Current-day Nov 3 list files changed concurrently outside this work and were not staged or reverted. Local commits contain only tracker files and their audit evidence. Actual Dabble submission IDs, final in-app payout ladders and backup swaps are the missing inputs needed to reconcile the two reported cash wins.
