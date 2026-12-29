# Round 015 PREREG — same-game stacks of NBA points NO legs: joint hit vs product of prices (IDEA-355)
Written 2026-12-15 ~10:15 PM PT, before any joint-hit number was computed. Paper only.

## Why
OT736F is 28 NBA points NO legs on 3 games. If same-game points NO legs are positively correlated (a slow or low-scoring game sinks everyone), a stack hits more often than the product of its leg prices. That boost would only be usable if combo prices don't already charge for it.

## Data (frozen)
- A, Kalshi legs: round_014/rows_2026-12-03_2026-12-13.csv. NO legs with ask .80–.97, lead ≤ 4 h, ≥ 5 prior games. One leg per player-game: the rung with ask closest to 0.90 (ties go to the higher ask). Games with ≥ K eligible players.
- B, season box scores: round_014/box.jsonl (381 final 2026-27 regular-season games, Oct 20–Dec 14). A synthetic high-line NO for each player-game with ≥ 5 prior games and prior ppg ≥ 8: line T = smallest multiple of 5 that is ≥ ppg + 5, and NO hits if pts < T. Players with minutes > 0 only. This is the same "line well above average" structure as round 014 (median cushion +7.8).
- Both are EXPOSED. A uses the round 014 nights (already scored per leg). B has never been scored for this question, but it is historical, so it is not OOS. Nothing here is held out.

## Stacks (seed 15)
- K ∈ {3, 5, 8} in A. B adds K = 12 and splits stacks into SAME-TEAM (all from one team) and MIXED (both teams).
- SAME-GAME: up to 300 random K-subsets per game (all subsets if fewer). Games are weighted equally.
- CROSS-GAME control: 20,000 stacks of K legs from K different games (A: any cohort dates; B: any games). This is the independence baseline with the same marginal miscalibration.
- A metrics: R_ask = Σ joint hit / Σ Π ask and R_mid = Σ joint / Σ Π mid, over same-game stacks; the same for cross-game. BOOST = R_same / R_cross.
- B metrics: J_same / J_cross (raw joint hit rates; the leg mix is matched by drawing the cross-game legs from the same pool). Also Π-of-marginals check: J_same / mean Π (pooled leg-type rate).
- CIs: game-clustered bootstrap, 2,000 reps (resample games; cross-game stacks redrawn from the resampled games).

## Success / verdict
- SUPPORTED (exposed) if B BOOST ≥ 1.15 at K ≥ 8 with CI lower bound > 1.0 in BOTH season halves (Oct 20–Nov 16, Nov 17–Dec 14) AND A R_same/R_cross point estimate ≥ 1.0 at K = 8.
- FALSIFIED if B BOOST CI upper bound < 1.0 at K = 8 (same-game stacks hit less often than independent ones).
- Otherwise INCONCLUSIVE. No ticket change without a held-out test. A forward held-out (Dec 15–21 legs via run_r014.py rows, then this script) is frozen here.

## Combo price check (descriptive)
If real Kalshi combo fills with NBA points NO legs have leg asks recoverable from the forward_tracker log at or before placement: markup = fill price per contract / Π leg ask, against the maximum number of NO points legs on one game. Descriptive only, n reported.
