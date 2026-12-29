# Round 039 — why same-player pairs lose at 250x but win at 500x (ask level and role); what made Nov 9 and Dec 12 heavy pair-cashing nights; freeze of 3-game 500x pairs-first
Paper only. Prereg and freeze: PREREG.md and FREEZE_R038_PAIR_500.md, committed 17619561e (Dec 16 2:13 AM PT) before any round-039 build, split or signal-vs-outcome comparison. Code: run_r039.py (tickets; results_tickets.txt/json, run.log), run_r039_legs.py (leg-level splits and Part C; results_legs.txt/json, run_legs.log; two output-formatting fixes made after the first run crashed on a missing value, no analysis change), explore039.py (explore039.txt, post-hoc hits by date). tickets.csv and seed_tickets.csv local only. Markup: SMOOTH+KINK. No fetches, quotes, previews, orders, sells or messages; no recorder or capture touched; snapshots.db, master.db, odds_hist.db, pm.db not opened. Dec 15 and later not scored; no frozen rule scored.

## Counterargument first
- **The 3-game 500x pairs gain is mostly one slate.** Nov 9 had only 3 eligible games, so every 3-game draw that night used the same three games (PHI@VAN 4 goals, NYR@EDM 4, NYI@SJS 5, the lowest-scoring slate in the sample). Pairs-first cashed 77 tickets that night; tier-1-first cashed 0. Without Nov 9 the gain is still positive (leave-one-date-out min +$0.90), but much smaller than the headline.
- **2-game 250x could never catch a Nov 9.** On Nov 9 only 60 of 200 2-game 250x draws built, and none cashed in any arm. Part of "pairs lose at 250x, win at 500x" is which slates each shape could exploit, not just the pairs themselves.
- **No pregame signal predicts heavy pair-cashing games.** What makes them is low actual scoring, which isn't predictable from anything on disk.
- 6 primary comparisons: 1 SUPPORTED, 1 REFUTED, 4 INCONCLUSIVE.

## Part B-leg: every pair class co-cashes; low-ask pairs most
| pairs | n | co-cash lift [CI] | pair return R [CI] |
|---|---|---|---|
| all | 4,063 | 1.070 [1.060, 1.080] | 1.030 [1.009, 1.051] |
| LO (both NO asks ≤ .90) | 518 | 1.130 [1.096, 1.166] | 1.057 [1.003, 1.113] |
| HI (any leg > .90) | 3,545 | 1.062 [1.051, 1.072] | 1.027 [1.006, 1.047] |
| top-line (TOP) | 2,474 | 1.067 [1.056, 1.078] | 1.030 [1.006, 1.053] |
| PP defense (D_PP) | 892 | 1.093 [1.069, 1.120] | 1.051 [1.018, 1.083] |
| 2nd PP forwards (F_PP2) | 506 | 1.060 [1.038, 1.082] | 0.994 [0.944, 1.037] |
- Low-ask pairs co-cash the most, but there are few of them (13% of pairs). 87% of pairs have a high-ask rung, so "pairs first" is mostly "high-ask pairs first". Second-power-play forward pairs are priced right (R 0.99).

## Part B-tickets (seed 39, 43 dates, paired $1 P&L, both built, date-clustered 95%)
| shape | arm | hit rate (hits, dates) | R_adj [CI] |
|---|---|---|---|
| 2-game 250x | tier-1-first | 1.66% (58, 7) | 3.45 [0.63, 7.97] |
| 2-game 250x | all pairs | 1.46% (51, 6) | 3.06 [0.50, 7.14] |
| 2-game 250x | low-ask pairs | 1.58% (55, 6) | 3.27 [0.54, 7.63] |
| 2-game 250x | high-ask pairs | 1.32% (46, 5) | 2.77 [0.38, 6.63] |
| 2-game 250x | non-TOP pairs | 1.41% (49, 5) | 2.92 [0.37, 7.09] |
| 3-game 500x | tier-1-first | 0.55% (45, 7) | 2.23 [0.46, 4.65] |
| 3-game 500x | **all pairs** | **1.67% (138, 10)** | **6.99 [1.40, 15.53]** |
| 3-game 500x | low-ask pairs | 0.55% (45, 7) | 2.24 [0.50, 4.57] |
| 3-game 500x | high-ask pairs | 0.85% (70, 11) | 3.54 [1.33, 6.29] |
| 3-game 500x | non-TOP pairs | 0.46% (38, 7) | 1.91 [0.44, 3.83] |

| comparison | diff | call | seeds 3901–3905 | leave-one-date-out |
|---|---|---|---|---|
| 250x low-ask − tier-1 | −$0.16 [−0.46, +0.07] | INCONCLUSIVE | mixed | [−0.23, −0.05] |
| **250x high-ask − tier-1** | **−$0.69 [−1.38, −0.12]** | **REFUTED** | −0.47 to −1.14, 5/5 | [−0.73, −0.45] |
| **250x low-ask − high-ask** | **+$0.52 [+0.002, +1.18]** | **SUPPORTED** | +0.67 to +0.97, 5/5 | [+0.30, +0.55] |
| 500x low-ask − tier-1 | +$0.02 [−0.17, +0.22] | INCONCLUSIVE | mixed | flips |
| 500x high-ask − tier-1 | +$1.28 [−0.57, +3.77] | INCONCLUSIVE | +0.82 to +1.30, 5/5 | [+0.29, +1.72]; Nov 9 78% |
| 500x low-ask − high-ask | −$1.27 [−3.77, +0.50] | INCONCLUSIVE | −0.85 to −1.33, 5/5 | [−1.66, −0.27] |
Secondary: 250x all pairs −$0.41 [−0.90, −0.02] REFUTED (third time); 250x non-TOP pairs −$0.52 [−1.01, −0.10] REFUTED; **500x all pairs +$4.81 [+0.33, +13.20] SUPPORTED** (5/5 seeds, Nov 9 82%); 500x non-TOP pairs −$0.31 [−1.04, +0.21] INC (5/5 seeds negative).

**Why pairs lose at 250x and win at 500x:**
1. **It's the high-ask pairs.** At 250x, putting high-ask pairs first costs −$0.69 per $1, and low-ask pairs beat them by +$0.52. High-ask pair rungs (Leo Carlsson 3+ at .93, Geekie 2+ at .93) displace tier-1 legs and bust on loud nights, and at 250x there isn't a quiet whole-slate night to pay for that.
2. **At 500x the gain needs top-line pairs and a quiet slate.** Dropping TOP players' pairs kills it (−$0.31, all seeds negative). The gain also lives on the Nov 9 low-scoring slate, which only the 3-game shape could stack on every draw.
3. **Low-ask pairs are neutral at both bands** because there are too few to change most tickets (13.8 vs 13.5 pairs per ticket at 500x).

## Part C: heavy pair-cashing nights
- **Nov 9:** pair return 1.256, the highest of 50 dates; 3 games averaging 4.33 goals, the lowest-scoring slate in the sample. All three games cashed pairs at 1.24–1.27. Its pregame scoring proxy (slate BX 6.47) was ordinary.
- **Dec 12:** pair return 1.116 (rank 10/50), 13 games averaging 5.85 goals (13th lowest). Heavy because it is a big slate with several very quiet games: EDM@OTT 1 goal, WSH@COL 2, PIT@TBL 3 (pair returns 1.23–1.30). STL@DAL (12 goals) was the drag (0.84).
- **Signal tests (game level, 295 games with ≥ 3 pairs):**
  - **PRIMARY recent-5 scoring proxy (BX): ρ +0.029 [−0.085, +0.146], NO SIGNAL**; bottom third vs rest 0.989 [0.961, 1.017].
  - Goalie mismatch (MM): ρ −0.002 [−0.100, +0.100], NO SIGNAL.
  - Non-usual goalie or back-to-back (SEL): ρ −0.020 [−0.137, +0.097], NO SIGNAL (1.032 vs 1.028).
  - Date level, slate BX vs pair return: ρ −0.100 [−0.416, +0.241].
  - Outcome check (not pregame): actual goals vs pair return ρ −0.599 [−0.666, −0.525]; date level −0.557. Heavy pair-cashing nights are low-scoring nights; nothing pregame on disk sees them coming.

## Verdict
- **Pairs lose at 250x because almost all pairs carry a high-ask rung,** and high-ask pairs first cost −$0.69 [−1.38, −0.12] per $1 there. Low-ask pairs beat high-ask pairs by +$0.52 [+0.002, +1.18], but are too few to beat tier-1-first.
- **Pairs win at 3-game 500x (+$4.81 [+0.33, +13.20]) through top-line pairs on quiet slates,** mostly Nov 9, the lowest-scoring slate in the sample, which the 3-game shape stacked on every draw.
- **No pregame signal predicts heavy pair-cashing games or nights** (BX ρ +0.03, MM 0.00, SEL −0.02, all CIs across 0). They are just low-scoring nights (goals ρ −0.60).
- Frozen, not scored: 3-game 500x pairs-first (FREEZE_R038_PAIR_500.md).
- Confidence: moderate on the 250x mechanism (seed- and LOSO-stable, effect sizes clear); low-moderate on the 500x gain generalizing (one slate drives it); moderate that no pregame signal tested predicts quiet nights.

## Ticket building
No live change. Paper guidance: at 250x keep tier-1-first and don't add high-ask pairs; at 500x pairs-first is still the lead but is a bet on quiet slates; the frozen rule will tell.

## Held-out
Held-out scored: 0 slates. Promotions: 0. Frozen and waiting: round-028 SEL; round-036 3-game 1000x pairs; round-037 2-game 50x/100x pairs and 50x rollover; round-038 3-game 500x pairs.

## Next test
Round 040: re-run the 500x and 1000x pairs comparisons excluding slates with fewer than 4 eligible games (so no single 3-game slate gets stacked on every draw), and with a per-date cap on tickets. Then test a pairs arm restricted to top-line pairs with both rungs ≤ .93 at 500x. Separately, look for a quiet-night signal outside current data: closing game totals or goalie confirmations from free sources, to see whether a pregame low-total slate predicts pair cashing.

VERDICT_SUMMARY: pairs lose at 250x because 87% carry a high-ask rung — high-ask pairs first −$0.69 [−1.38, −0.12] REFUTED (5/5 seeds), low-ask − high-ask +$0.52 [+0.002, +1.18] SUPPORTED; low-ask pairs neutral (few); pairs win at 3-game 500x +$4.81 [+0.33, +13.20] via top-line pairs (non-TOP −$0.31) on quiet slates, Nov 9 (3 games, 4.33 goals, lowest slate) 82%; leg lift LO 1.130 vs HI 1.062; no pregame signal predicts heavy pair-cashing — BX ρ +0.029 [−0.085, +0.146], MM −0.002, SEL −0.020; actual goals ρ −0.599; 3-game 500x pairs frozen for Dec 16+; exposed only; no ticket change; confidence: moderate (250x mechanism, no signal), low-moderate (500x generalizing)
