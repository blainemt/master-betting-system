# CAND-20261228-political-leanings-web3-betting-decoding-interplay - Political Leanings in Web3 Betting: Decoding the Interplay of Political and Profitable Motives

- **Discovered:** 2026-12-28 08:35 PST (cycle 5)
- **Source:** arxiv - https://arxiv.org/abs/2407.14844v1
- **Sniper score:** 6.60 / 10 (novelty 0.58, testability 0.99, parlay/1Q-1H relevance 0.40)
- **Authors / owner:** Hongzhou Chen, Xiaolin Duan, Abdulmotaleb El Saddik, Wei Cai
- **Published:** 2024-07-20T11:17:19Z
- **Status:** PENDING AUDIT - not backtested; do not treat as EDGE

## Signal
> Harnessing the transparent blockchain user behavior data, we construct the Political Betting Leaning Score (PBLS) to measure political leanings based on betting within Web3 prediction markets. Focusing on Polymarket and starting from the 2024 U.S. Presidential Election, we synthesize behaviors over 15,000 addresses across 4,500 events and 8,500 markets, capturing the intensity and direction of their political leanings by the PBLS. We validate the PBLS through internal consistency checks and external comparisons. We uncover relationships between our PBLS and betting behaviors through over 800 features capturing various behavioral aspects. A case study of the 2022 U.S. Senate election further 

## Why it was promoted
- Matched concepts: n/a
- Relevance hits: polymarket
- Testability hits: n/a
- Repo novelty: 0.58 (low token overlap with existing reports/candidates)

## Hypothesis stub
Test whether the signal in "Political Leanings in Web3 Betting: Decoding the Interplay of Political and Profitable Motives" (this concept) adds out-of-sample information beyond the closing no-vig consensus in the core-6 sports, with chronological folds and a proper scoring rule.

## Test plan (for Claude / Freebuff audit)
1. Read the full paper; confirm the dataset, formula, and out-of-sample protocol before any backtest.
2. Rebuild the signal from public play-by-play/box-score/odds derived panels (core-6 sports); never open protected DBs (master.db/pm.db/snapshots.db).
3. Use America/New_York (ET) slate-date joins on UTC game timestamps; require full multi-date F3 coverage.
4. Evaluate walk-forward out-of-sample: calibration/log loss first, then net ROI vs real-vig consensus and real Kalshi ask; never claim ROI from zero-vig translated_main_fair rows.
5. Report date-clustered bootstrap CIs and BH correction across variants; mark NO EDGE if the effect does not survive.

## Data needed
Public core-6 play-by-play, box scores, injury/lineup, and odds/Kalshi snapshots already in derived research parquets; no new paid feeds required for a first pass.

