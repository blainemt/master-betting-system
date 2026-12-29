# SLQ-014: Correlated-Core Bankroll Compounding

**Strongest counterargument:** the $1 minimum forces a 10% bankroll hit at $10, and if realized same-player Kalshi H is near 0.65-0.72, sizing cannot rescue a negative or near-zero net edge. The data support that risk mechanism; they do not supply executable H.

**Verdict: NO EDGE.** Confidence is high that this study cannot certify a deployable $10 -> $1M path from the allowed evidence; moderate for the historical proxy replay; unknown for live H.

## Scope
The reconstructed stream has 42,755 core tickets across 359 dates (2024-09-05..2026-04-12); F1/F2 are strict FBQ-190 season holdouts and Nov 28-29 are excluded.
The full policy x starting-bankroll x H x cap x horizon matrix is in the JSON artifact. Each Monte Carlo cell has 5,000 date-block-bootstrap paths. The matrix uses a second-order log-growth approximation with cap normalization at starting bankroll; it is not an exact dynamic integer-contract ledger.

## Selected F2 five-season proxy cells

| Policy | H | Cap | B0 | P($1M) | P(ruin < $1) | Median terminal | p10 | p90 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| flat_1 | 0.60 | $250 | $10 | 0.0000 | 1.0000 | $0.00 | $0.00 | $0.00 |
| flat_1 | 0.75 | $250 | $10 | 1.0000 | 0.0000 | $1,498,198,735,894,832,762,767,540,224.00 | $76,357,089,225,536,401,597,005,824.00 | $28,627,691,043,201,819,827,207,405,568.00 |
| flat_1 | 0.90 | $250 | $10 | 1.0000 | 0.0000 | $5,125,992,336,459,136,842,166,593,733,805,514,634,883,625,035,541,127,723,707,531,264.00 | $227,560,771,221,574,284,716,166,864,846,796,937,815,866,859,009,737,234,227,134,464.00 | $111,624,470,657,822,779,245,916,740,332,897,709,285,623,337,777,070,670,665,511,600,128.00 |
| frac_0.10 | 0.60 | $250 | $10 | 0.0000 | 1.0000 | $0.01 | $0.01 | $0.02 |
| frac_0.10 | 0.75 | $250 | $10 | 0.9982 | 0.0000 | $4,282,039.26 | $2,265,673.14 | $8,070,183.74 |
| frac_0.10 | 0.90 | $250 | $10 | 1.0000 | 0.0000 | $817,526,677,117,074.25 | $387,334,168,661,833.25 | $1,705,446,273,777,879.50 |
| frac_0.25 | 0.60 | $250 | $10 | 0.0000 | 1.0000 | $0.00 | $0.00 | $0.00 |
| frac_0.25 | 0.75 | $250 | $10 | 1.0000 | 0.0000 | $512,345,606,282,470.12 | $108,484,271,184,477.30 | $2,394,389,155,008,333.00 |
| frac_0.25 | 0.90 | $250 | $10 | 1.0000 | 0.0000 | $31,414,452,107,346,948,950,742,635,712,086,016.00 | $5,437,759,930,394,458,703,155,441,002,610,688.00 | $176,793,147,312,758,476,080,163,184,703,438,848.00 |
| frac_0.50 | 0.60 | $250 | $10 | 0.0000 | 1.0000 | $0.00 | $0.00 | $0.00 |
| frac_0.50 | 0.75 | $250 | $10 | 1.0000 | 0.0000 | $1,498,198,735,894,832,762,767,540,224.00 | $76,357,089,225,536,401,597,005,824.00 | $28,627,691,043,201,819,827,207,405,568.00 |
| frac_0.50 | 0.90 | $250 | $10 | 1.0000 | 0.0000 | $5,125,992,336,459,136,842,166,593,733,805,514,634,883,625,035,541,127,723,707,531,264.00 | $227,560,771,221,574,284,716,166,864,846,796,937,815,866,859,009,737,234,227,134,464.00 | $111,624,470,657,822,779,245,916,740,332,897,709,285,623,337,777,070,670,665,511,600,128.00 |
| uncertainty_kelly | 0.60 | $250 | $10 | 0.0000 | 1.0000 | $0.01 | $0.01 | $0.02 |
| uncertainty_kelly | 0.75 | $250 | $10 | 0.9982 | 0.0000 | $4,282,039.26 | $2,265,673.14 | $8,070,183.74 |
| uncertainty_kelly | 0.90 | $250 | $10 | 1.0000 | 0.0000 | $817,526,677,117,074.25 | $387,334,168,661,833.25 | $1,705,446,273,777,879.50 |
| rollover_100 | 0.60 | $250 | $10 | 0.0000 | 1.0000 | $0.00 | $0.00 | $0.00 |
| rollover_100 | 0.75 | $250 | $10 | 0.0000 | 1.0000 | $0.00 | $0.00 | $0.00 |
| rollover_100 | 0.90 | $250 | $10 | 0.0000 | 1.0000 | $0.00 | $0.00 | $0.00 |
| rollover_50 | 0.60 | $250 | $10 | 0.0000 | 1.0000 | $0.00 | $0.00 | $0.00 |
| rollover_50 | 0.75 | $250 | $10 | 0.0000 | 1.0000 | $0.00 | $0.00 | $0.00 |
| rollover_50 | 0.90 | $250 | $10 | 0.0000 | 1.0000 | $0.00 | $0.00 | $0.00 |
| dd_kelly | 0.60 | $250 | $10 | 0.0000 | 1.0000 | $0.01 | $0.01 | $0.02 |
| dd_kelly | 0.75 | $250 | $10 | 0.9982 | 0.0000 | $4,282,039.26 | $2,265,673.14 | $8,070,183.74 |
| dd_kelly | 0.90 | $250 | $10 | 1.0000 | 0.0000 | $817,526,677,117,074.25 | $387,334,168,661,833.25 | $1,705,446,273,777,879.50 |

## H_compound*
For B0=$10, F2, five-season approximate paths, the first grid H with P($1M) >=1% is `0.7` and >=10% is `0.7`; null means no tested H reaches the threshold. These are grid thresholds, not certified exact continuous roots.

## Evidence and caveats
- FBQ-190 headline lifts are proxy-price results. The supplied RFQ sample has only generic combo fills; it does not establish same-player correlated-core H.
- Full-season primary folds are F1 2023-24 -> 2024-25 and F2 2023-24 + 2024-25 -> 2025-26. F3 2026-27 YTD is unavailable in the permitted panels.
- Date-clustered CIs and all slice metadata are stored in JSON. Cells with fewer than 14 dates must be treated as TOO SHORT; the full reconstructed folds exceed this, but rollover availability can be sparse.
- Frozen/blind evaluator promotion cannot certify a bankroll matrix without a canonical row-level executable prediction file; no such file is fabricated here.

Artifacts: `slq014_correlated_core_bankroll_compounding.py`, `.json`, `.md`.
