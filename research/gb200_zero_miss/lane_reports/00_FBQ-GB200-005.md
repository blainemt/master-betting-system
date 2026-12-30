# 00_FBQ-GB200-005 — GB-200 zero-miss (E_live_state) — NBA

**Lane:** 00_FBQ-GB200-005 (GB200-005, E_live_state, NBA only) · **Research only** (no bets/orders, no DB writes, no prod/model edits).

## Summary

- **Task:** from live game state (score margin, time remaining, period), find states where the leading side wins 97%+ and compare with any live prices available. NBA only; no cross-sport pooling.
- **Data (read-only derived extracts):** `research/gb200_zero_miss/inputs/live_states_preholdout.jsonl` (NBA snapshots, ET slate dates 2026-12-10..2026-12-27) plus `research/live_game/capture/2026-12-28.jsonl` and `2026-12-29.jsonl` (holdout, ET slate dates 2026-12-28..2026-12-29). 16,202 discovery states / 120 discovery games (16 ET slate dates); 2,042 holdout states / 13 holdout games (ET dates 2026-12-28, 2026-12-29). One NBA event (401910133) had no final and was dropped.
- **Method:** unit of analysis = **game-entry** (first in-game snapshot per game where the rule first becomes true), clustered by game (`event_id`) and by date. Leader at entry = side with the positive `margin_home`; `leader_won = sign(margin_home at entry) == sign(final_margin_home)`. `total_sec_remaining = (4-period)*720 + sec_remaining` for period<=4 (OT: `sec_remaining`). Discovery = slate date < 2026-12-28; holdout = slate date >= 2026-12-28 (scored once, untouched, not used for selection/tuning).
- **Baseline (P4 entry, first period-4 snapshot per game):** n=113 games, leader won 86.7% (98/113).
- **Verdict rule (frozen):** CONFIRMED iff discovery hit >=97%, holdout n >=10 and holdout hit >=97%; NOT CONFIRMED iff discovery hit >=97% but holdout hit <97% (with holdout n>=10); INCONCLUSIVE iff holdout n <10.
- **Verdict counts:** CONFIRMED = 2 (R3, R5), NOT CONFIRMED = 5 (R1, R2, R4, R10, R12), INCONCLUSIVE = 1 (R7).
- **Variant count: 129** (margin x time x period grid; ledger: `research/freebuff_runs/gb200_005_variant_ledger.csv`).

## Candidate filters (required table: sport, rule, discovery n / hit / price, fold stability, holdout n / hit / price, verdict)

| Sport | Rule | Discovery n / hit / price | Fold stability | Holdout n / hit / price | Verdict |
|---|---|---|---|---|---|
| NBA | R1: margin>=10 & sec_remain<=300 & period==4 | 75 / 75 (100.0%) / 0.8886 | F1 100.0% / F2 100.0% / F3 100.0% (min 100.0%) | 12 / 11 (91.7%) / 0.8972 | NOT CONFIRMED |
| NBA | R2: margin>=8 & sec_remain<=300 & period==4 | 79 / 79 (100.0%) / 0.8886 | F1 100.0% / F2 100.0% / F3 100.0% (min 100.0%) | 12 / 11 (91.7%) / 0.8972 | NOT CONFIRMED |
| NBA | R3: margin>=12 & sec_remain<=300 & period==4 | 65 / 65 (100.0%) / 0.8886 | F1 100.0% / F2 100.0% / F3 100.0% (min 100.0%) | 10 / 10 (100.0%) / 0.8972 | **CONFIRMED** |
| NBA | R4: margin>=15 & sec_remain<=360 & period==4 | 52 / 52 (100.0%) / 0.8926 | F1 100.0% / F2 100.0% / F3 100.0% (min 100.0%) | 10 / 9 (90.0%) / 0.8972 | NOT CONFIRMED |
| NBA | R5: margin>=10 & sec_remain<=180 & period==4 | 64 / 64 (100.0%) / 0.8886 | F1 100.0% / F2 100.0% / F3 100.0% (min 100.0%) | 11 / 11 (100.0%) / 0.8972 | **CONFIRMED** |
| NBA | R7: margin>=20 & sec_remain<=600 & period>=3 | 36 / 36 (100.0%) / 0.8926 | F1 100.0% / F2 100.0% / F3 100.0% (min 100.0%) | 5 / 5 (100.0%) / 0.8972 | **INCONCLUSIVE** (holdout n=5 <10) |
| NBA | R10: margin>=5 & sec_remain<=120 & period==4 | 88 / 86 (97.7%) / 0.8886 | F1 98.5% / F2 100.0% / F3 98.3% (min 98.3%) | 13 / 12 (92.3%) / 0.8972 | NOT CONFIRMED |
| NBA | R12: margin>=10 & sec_remain<=480 & period>=3 | 80 / 78 (97.5%) / 0.8886 | F1 95.8% / F2 100.0% / F3 100.0% (min 95.8%) | 12 / 11 (91.7%) / 0.8972 | NOT CONFIRMED |

`price` = mean real Kalshi leg price among legs placed on the entry dates of the rule (discovery: mean over legs with `placed_date` in the rule's entry dates; holdout: mean over holdout legs, 2026-12-28/29). Folds F1/F2/F3 = terciles of the discovery slate dates.

Rule detail (Wilson95 lower on discovery binomial; min per-date hit%):
- R1: n=75, hits=75, hit 100.0%, Wilson95 lower 0.951, min date hit 100.0%.
- R2: n=79, hits=79, hit 100.0%, Wilson95 lower 0.954, min date hit 100.0%.
- R3: n=65, hits=65, hit 100.0%, Wilson95 lower 0.944, min date hit 100.0%.
- R4: n=52, hits=52, hit 100.0%, Wilson95 lower 0.931, min date hit 100.0%.
- R5: n=64, hits=64, hit 100.0%, Wilson95 lower 0.943, min date hit 100.0%.
- R7: n=36, hits=36, hit 100.0%, Wilson95 lower 0.904, min date hit 100.0%.
- R10: n=88, hits=86, hit 97.7%, Wilson95 lower 0.921, min date hit 90.9%.
- R12: n=80, hits=78, hit 97.5%, Wilson95 lower 0.913, min date hit 85.7%.

## Baseline diagnostics (NBA, per-game entry)

- P4 entry baseline (first period-4 state per game): n=113 games, leader won 86.7% (98/113).
- By margin at P4 entry: 1-4 n=26 hit=65.4%; 5-7 n=15 hit=80.0%; 8-9 n=9 hit=77.8%; 10-14 n=18 hit=94.4%; 15-19 n=20 hit=100.0%; 20+ n=25 hit=100.0%.

## Live-price context (real distinct NBA legs; descriptive, NO ROI/edge claim)

- Discovery live NBA legs (real, pre-holdout): 540 legs, hit 84.6% overall (all live types).
- Holdout live NBA legs (2026-12-28): 17 legs, hits 15 (88.2%); prices 0.85-0.98; composition: team_total 10, alt_spread 5, moneyline 1, prop_reb 1.
- Real "game-level" live legs (live legs with mtype in {moneyline, spread, total}): discovery n=52, hit 80.8%, mean price 0.814; holdout n=6, hit 100%.
- No synthetic `translated_main_fair` (fair==ask) rows were used for any ROI/edge claim (CoS-064.1); no maker-priced ROI/EDGE is claimed for this lane.

## Multiple testing / validation

- Variants tested: **129** (logged in `research/freebuff_runs/gb200_005_variant_ledger.csv`).
- BH q=0.10 and Bonferroni(0.10) vs H0: leader-win rate <= 0.90 (one-sided binomial).
- R10 and R12 have min fold <97% and min per-date hit% <97%; they fail the fold/date-stability expectations. A finding that does not replicate across time folds or on the holdout is NOT CONFIRMED.

## Conclusion (honest)

- R3 (margin>=12 & sec_remain<=300 & period==4) and R5 (margin>=10 & sec_remain<=180 & period==4) are **CONFIRMED** on the holdout (10/10 and 11/11, 100%).
- R1, R2, R4, R10, R12 are **NOT CONFIRMED**: R1/R2 had 100% discovery but holdout hit 91.7%; R4 had 100% discovery but holdout hit 90.0%; R10/R12 had 97.5-97.7% discovery but holdout hit 92.3%/91.7%, all below the 97% bar.
- R7 is **INCONCLUSIVE**: discovery and holdout hit 100% but holdout n=5 (<10).
- Overall: no robust "zero-miss" 97%+ rule beyond R3/R5 on this sample; the strongest discovery-100% rules do not carry to the holdout.
