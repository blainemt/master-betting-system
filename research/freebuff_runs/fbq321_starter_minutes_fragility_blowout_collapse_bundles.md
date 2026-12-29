# FBQ-321: Starter-Minutes-Fragility Conditioned Blowout Collapse Bundles

- Generated: 2026-12-23T08:05:44-0800 | seed=3212026 | B=1000
- Read-only sources: `fs_nba_base.parquet`, `fs_parlay_legs.parquet`, `fbq189_games_clean.csv`, `rfq_fills.csv`, `data/real_kalshi_combos.jsonl`, `fs_parlay_forward_legs.parquet`. No SQLite opened.
- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; Nov 28-29 excluded; zero train/test gid overlap asserted.
- RFQ haircut: observed h_emp=0.9660 (tax 1.0351x); H grid [0.85, 0.9, 0.966]; primary H=0.9660; combo price = ask_prod / H.
- Fragility strictly causal (prior games, W=10, min=3 apps): conditioning on the bundle's lead scorer, starter `f_min_mean >= 33`, `f_min_sd`, `blowout_min_drop`; z-index with train-fold stats; high/low split at train-fold median; cells n>=8 evaluated.
- Bundles: k2_ats (Underdog ATS loss + Scorer PTS NO), k2_ml (Underdog ML loss + Scorer PTS NO), k3 (Underdog ATS loss + PG AST NO + Scorer PTS NO).
- Spread strata: moderate 5 <= |hs| < 10; heavy |hs| >= 10.

## Primary F1/F2 results by family, stratum, fragility group

| Family | Stratum | Group | Fold | n | games | obs q | L | super | ROI_t H.85 | ROI_t H.90 | ROI_t H.966 | taker CI gid / date (H.966) | maker H.966 | h_crit |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|
| k2_ats | moderate | high_frag | F1 | 32 | 32 | 0.2500 | 0.9927 | 1.0664 | -0.2860 | -0.2465 | -0.1948 | [-0.694,0.307] / [-0.696,0.310] | -0.1680 | 1.2200 |
| k2_ats | moderate | high_frag | F2 | 18 | 18 | 0.2778 | 1.1111 | 1.1555 | -0.1980 | -0.1537 | -0.0956 | [-0.817,0.625] / [-0.641,0.632] | -0.0652 | 1.0761 |
| k2_ats | moderate | low_frag | F1 | 39 | 39 | 0.3590 | 1.4185 | 1.3778 | 0.0217 | 0.0782 | 0.1522 | [-0.348,0.651] / [-0.328,0.648] | 0.1904 | 0.8309 |
| k2_ats | moderate | low_frag | F2 | 34 | 34 | 0.2353 | 0.9332 | 0.9391 | -0.3265 | -0.2893 | -0.2405 | [-0.622,0.237] / [-0.641,0.182] | -0.2152 | 1.3003 |
| k2_ats | heavy | high_frag | F1 | 19 | 19 | 0.3158 | 1.2572 | 1.2169 | -0.0973 | -0.0474 | 0.0179 | [-0.660,0.703] / [-0.646,0.689] | 0.0518 | 0.9479 |
| k2_ats | heavy | high_frag | F2 | 9 | 9 | 0.2222 | 0.8369 | 1.0166 | -0.3692 | -0.3344 | -0.2887 | [-1.000,0.735] / [-1.000,0.764] | -0.2651 | 1.3968 |
| k2_ats | heavy | low_frag | F1 | 15 | 15 | 0.2000 | 0.7879 | 0.8872 | -0.4332 | -0.4019 | -0.3608 | [-0.796,0.318] / [-0.791,0.294] | -0.3397 | 1.5662 |
| k2_ats | heavy | low_frag | F2 | 12 | 12 | 0.1667 | 0.6392 | 0.9349 | -0.5236 | -0.4972 | -0.4627 | [-1.000,0.352] / [-1.000,0.335] | -0.4448 | 1.7894 |
| k2_ml | moderate | high_frag | F1 | 32 | 32 | 0.2812 | 0.7756 | 0.8459 | -0.4233 | -0.3909 | -0.3483 | [-0.707,0.002] / [-0.713,0.044] | -0.3328 | 1.5217 |
| k2_ml | moderate | high_frag | F2 | 18 | 18 | 0.3333 | 0.9324 | 0.9290 | -0.3074 | -0.2684 | -0.2173 | [-0.730,0.277] / [-0.731,0.308] | -0.1985 | 1.2513 |
| k2_ml | moderate | low_frag | F1 | 39 | 39 | 0.4359 | 1.1958 | 1.1779 | -0.1098 | -0.0597 | 0.0061 | [-0.352,0.371] / [-0.348,0.379] | 0.0298 | 0.9599 |
| k2_ml | moderate | low_frag | F2 | 34 | 34 | 0.4118 | 1.1519 | 1.0929 | -0.1439 | -0.0957 | -0.0325 | [-0.442,0.374] / [-0.425,0.374] | -0.0093 | 1.0002 |
| k2_ml | heavy | high_frag | F1 | 19 | 19 | 0.5263 | 1.2348 | 1.1944 | -0.0729 | -0.0204 | 0.0485 | [-0.370,0.471] / [-0.409,0.483] | 0.0699 | 0.9195 |
| k2_ml | heavy | high_frag | F2 | 9 | 9 | 0.3333 | 0.7573 | 0.8308 | -0.4296 | -0.3973 | -0.3548 | [-0.790,0.306] / [-0.791,0.309] | -0.3421 | 1.5311 |
| k2_ml | heavy | low_frag | F1 | 15 | 15 | 0.4000 | 0.9239 | 0.9286 | -0.3050 | -0.2656 | -0.2139 | [-0.736,0.321] / [-0.739,0.322] | -0.1981 | 1.2427 |
| k2_ml | heavy | low_frag | F2 | 12 | 12 | 0.2500 | 0.5927 | 0.7672 | -0.5549 | -0.5297 | -0.4966 | [-1.000,-0.003] / [-1.000,0.005] | -0.4862 | 2.0016 |
| k3 | moderate | high_frag | F1 | 32 | 32 | 0.1562 | 1.2131 | 1.1990 | -0.2039 | -0.1527 | -0.0775 | [-0.814,0.688] / [-0.795,0.659] | -0.0706 | 1.0444 |
| k3 | moderate | high_frag | F2 | 18 | 18 | 0.2222 | 1.7567 | 1.6670 | 0.1583 | 0.2281 | 0.3413 | [-0.672,1.688] / [-0.672,1.724] | 0.3458 | 0.7410 |
| k3 | moderate | low_frag | F1 | 39 | 39 | 0.2564 | 2.0491 | 1.8770 | 0.3476 | 0.4406 | 0.5548 | [-0.217,1.368] / [-0.207,1.366] | 0.5645 | 0.6288 |
| k3 | moderate | low_frag | F2 | 34 | 34 | 0.1176 | 0.9236 | 0.9516 | -0.3921 | -0.3511 | -0.2976 | [-0.827,0.407] / [-0.820,0.299] | -0.2926 | 1.4027 |
| k3 | heavy | high_frag | F1 | 19 | 19 | 0.2105 | 1.6828 | 1.3977 | 0.0984 | 0.1777 | 0.2733 | [-0.687,1.540] / [-0.662,1.264] | 0.2814 | 0.7758 |
| k3 | heavy | high_frag | F2 | 9 | 9 | 0.2222 | 1.6922 | 1.8611 | 0.1624 | 0.2324 | 0.3415 | [-1.000,2.228] / [-1.000,2.255] | 0.3506 | 0.7342 |
| k3 | heavy | low_frag | F1 | 15 | 15 | 0.0667 | 0.5325 | 0.6832 | -0.6506 | -0.6290 | -0.5977 | [-1.000,0.261] / [-1.000,0.252] | -0.5945 | 2.6319 |
| k3 | heavy | low_frag | F2 | 12 | 12 | 0.1667 | 1.3160 | 2.0255 | -0.1059 | -0.0397 | 0.0310 | [-1.000,1.655] / [-1.000,1.610] | 0.0363 | 0.9400 |

## High-fragility minus low-fragility (full stratum universe, H=0.966)

| Family | Stratum | Fold | n high | n low | lift high | lift low | rho_t high | rho_t low | diff ROI_t | diff ROI CI gid / date | p gid / p date | diff lift | q_BH diff ROI (min) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|
| k2_ats | moderate | F1 | 32 | 39 | 0.9927 | 1.4185 | -0.1948 | 0.1522 | -0.3470 | [-1.031,0.341] / [-1.041,0.399] | 0.8401598401598401 / 0.8301698301698301 | -0.4258 | 0.9612922288978627 |
| k2_ats | moderate | F2 | 18 | 34 | 1.1111 | 0.9332 | -0.0956 | -0.2405 | 0.1449 | [-0.661,0.925] / [-0.662,0.951] | 0.3876123876123876 / 0.3726273726273726 | 0.1779 | 0.9247894962180677 |
| k2_ats | heavy | F1 | 19 | 15 | 1.2572 | 0.7879 | 0.0179 | -0.3608 | 0.3788 | [-0.627,1.338] / [-0.682,1.244] | 0.22577422577422576 / 0.22677322677322678 | 0.4693 | 0.9247894962180677 |
| k2_ats | heavy | F2 | 9 | 12 | 0.8369 | 0.6392 | -0.2887 | -0.4627 | 0.1741 | [-0.914,1.340] / [-0.928,1.478] | 0.3676323676323676 / 0.4175824175824176 | 0.1978 | 0.9247894962180677 |
| k2_ml | moderate | F1 | 32 | 39 | 0.7756 | 1.1958 | -0.3483 | 0.0061 | -0.3544 | [-0.870,0.168] / [-0.852,0.179] | 0.9050949050949051 / 0.9170829170829171 | -0.4202 | 0.9708148993863279 |
| k2_ml | moderate | F2 | 18 | 34 | 0.9324 | 1.1519 | -0.2173 | -0.0325 | -0.1847 | [-0.856,0.470] / [-0.747,0.485] | 0.7162837162837162 / 0.6943056943056943 | -0.2194 | 0.9612922288978627 |
| k2_ml | heavy | F1 | 19 | 15 | 1.2348 | 0.9239 | 0.0485 | -0.2139 | 0.2624 | [-0.397,0.907] / [-0.463,0.918] | 0.21678321678321677 / 0.2547452547452547 | 0.3109 | 0.9247894962180677 |
| k2_ml | heavy | F2 | 9 | 12 | 0.7573 | 0.5927 | -0.3548 | -0.4966 | 0.1418 | [-0.626,0.920] / [-0.714,0.974] | 0.36563436563436563 / 0.3706293706293706 | 0.1646 | 0.9247894962180677 |
| k3 | moderate | F1 | 32 | 39 | 1.2131 | 2.0491 | -0.0775 | 0.5548 | -0.6323 | [-1.713,0.457] / [-1.763,0.501] | 0.8681318681318682 / 0.8511488511488512 | -0.8360 | 0.9612922288978627 |
| k3 | moderate | F2 | 18 | 34 | 1.7567 | 0.9236 | 0.3413 | -0.2976 | 0.6389 | [-0.679,2.157] / [-0.547,2.086] | 0.1928071928071928 / 0.17382617382617382 | 0.8331 | 0.9247894962180677 |
| k3 | heavy | F1 | 19 | 15 | 1.6828 | 0.5325 | 0.2733 | -0.5977 | 0.8710 | [-0.487,2.209] / [-0.567,2.109] | 0.12487512487512488 / 0.0989010989010989 | 1.1503 | 0.9247894962180677 |
| k3 | heavy | F2 | 9 | 12 | 1.6922 | 1.3160 | 0.3415 | 0.0310 | 0.3106 | [-1.815,2.276] / [-1.821,2.482] | 0.4025974025974026 / 0.36663336663336665 | 0.3762 | 0.9247894962180677 |

## F3 Dec-2026 zero-refit sanity (secondary)

- n: 52
- games: 52
- lift: 0.9407322648909439
- roi_taker_h_obs: -0.08129793296445924
- note: NBA Dec-2026 forward schema has no team field and no spread/ML leg; gid-level prop-pair proxy sanity only (PG AST NO x Scorer PTS NO).

## Multiplicity and gate

- Tests in full family: 240; BH q<=0.05: 0; Holm p<=0.05: 0; min BH q=0.9247894962180677; min Holm p=1.0.
- EDGE passing cells: none.
- DEPLOYABLE FIX cells: none.
- Verdict: **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False).

## Notes
- EDGE gate: positive post-fee taker ROI in both F1 and F2, both gid- and date-clustered 95% CI > 0, and BH q<=0.05 on the full test family.
- DEPLOYABLE FIX gate: high-frag minus low-frag OOS ROI improvement positive in both folds, both cluster CIs > 0, and BH q<=0.05.
- Super-additivity ratio = lift / geometric mean of marginal lifts.
- No prediction dumps written; only this JSON/MD report and script.
- No SQLite opened, no live endpoints, no bets, no credentials, no git push.
