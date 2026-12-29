# 2-game NHL all-NO stack "edge" (r024-r033) is priced with a markup fitted on fills that contain none of those stacks

Pass 156, 2026-12-16 ~1:30 AM PT. Responsible: Model Researcher (owns the grok-round line), Strategy Lab (held-out arm), Codex Manager if re-run at scale. Confidence: moderate.

## Claim
- Rounds 024-033 converge on 2-game NHL all-NO HY stacks at real 250x/500x as the surviving paper edge. Round 032 reports G2 250x R_adj 3.57 [1.10, 6.50]; round 033's sensitivity gives 4.23 [1.41, 7.71].
- "Real" here means R / M, where M is the combo markup fitted in round 021/025/032 on 236 real fills.
- That fit has no support for this ticket shape:
  - All-NHL fills: 7 of 236.
  - All-NHL fills with 2 or fewer games: 3, all 2-3 leg spread, total or goal tickets at about 1.0x markup.
  - 2-game NHL player-prop NO stacks: 0.
  - Fills with an NHL PTS+AST same-player pair: 0 (round 032's own count).
- The only real NHL player-prop combos are 4 KXNHLPTS fills on Nov 28 (25-42 legs, 13 games). Their markups are 2.24, 2.72, 3.18 and 2.53, geo-mean 2.65.
- Round 032's G2 250x row implies M = 5.16 (raw R) / 3.57 (R_adj) = about 1.45.

## Re-derivation (from round_032/REPORT.md line 34 and round_021/combos_markup.csv)
- Raw G2 250x R is 5.16 [1.57, 9.42]. Dividing by the observed NHL-prop markup 2.65 instead of the fitted ~1.45 gives **1.95 [0.59, 3.56]**. The lower bound drops below 1.
- This is generous to the edge. The rounds' own concentration term (+0.029 per max-game leg, r032) says 2-game stacks cost more than the 13-game Nov 28 tickets, not less.
- The CI also rests on 5-12 hitting slates (r032 line 41), all on exposed Oct-Dec 14 data.

## Forking paths
- Rounds 022-034 were preregistered and scored in about 55 minutes (12:26-1:20 AM PT Dec 16), 13 rounds in a row. Each spec was chosen from the previous result:
  - drop TOP forwards
  - quiet games
  - goalie/B2B
  - blowup screen
  - 3/4-game spread
  - same-player pairs
  - side-split
  - floor term
- No family-wide correction is declared. The 2-game NHL arm is the survivor of roughly 40+ cells on the same exposed slates, so its nominal CI is not a 95% interval.

## Money at stake
- Nothing has been placed: every round says "no ticket change".
- If the 250x/500x NHL arm is promoted to $1+ tickets, the expected edge could be about 0, not +250%. Tickets at 250x+ also hit rarely, so a false edge burns stake for weeks before the ledger shows it.

## Concrete test
1. Before any promotion, get real Kalshi combo quotes for 5-10 actual 2-game NHL all-NO HY builds on the Dec 16-21 slates, using the placer's quote step only, with no fill. Record M = quoted price / product of leg asks.
2. If median M is at least 2.2, round 032's G2 250x lower bound falls below 1 and the arm stays INCONCLUSIVE.
3. Score the frozen held-out arm (round_023 freeze and addendum, round_029 FREEZE_R028_SEL) only at that quoted M, never at the fitted M.
4. State the number of looks (r022-r034 cells) in the held-out verdict.
