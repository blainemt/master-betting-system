# Dec 26 2026 afternoon execution note (Kalshi Market Scout, 2:57 PM PT pass)

Source: research/execution_audit/2026-12-26.md (regenerated 2:57 PM PT by execution_audit.py, read-only). New since the 9:51 AM PT pass: combos rows 1912-1926 (15 fills) plus BOWL20_ML (Dec 25 10:45 PM PT, now counted on the Dec 26 slate). Slate total n=25, $116.16 staked, median fill/fair 0.881, 15/25 >= 0.85, $20.97 EV given up vs posted, 0 slippage vs maker quote, 100% of posted size filled, median quote age 10.9 s. All unsettled.

## New fills by wave
| wave | tickets | legs | fill/fair | read |
|---|---|---|---|---|
| Bet Placer W2 10:51-10:53 | D26W2_80_100X / 250X / 500X | 29 / 36 / 43 | 0.931 / 0.824 / 0.707 | 1/3 >= 0.85; cut grows with multiple |
| Bet Placer W2B 11:09-11:13 | F80_17X / F85_15X | 24 / 23 | 0.943 / 0.954 | 2/2 |
| Bet Placer W3 11:22-11:24 | 90_MAX / 80_MAX / 85_MAX | 27 / 32 / 39 | 0.953 / 0.889 / 0.863 | 3/3 |
| Bet Placer W4 12:44-12:45 | 100X / MAX99X | 41 / 41 | 0.845 / 0.864 | 1/2 (0.845 just under) |
| Bet Placer 13:55-13:56 | 80_50X / 85_50X | 35 / 34 | 0.895 / 0.892 | 2/2 |
| Grok Bot executor GB-141 14:16-14:20 | D26_PROT_250X / 500X / 1000X | 99 / 113 / 126 | 0.788 / 0.562 / 0.177 | 0/3; ~$7.16 EV given up on $14.72 |

D26_PROT_1000X: posted 6589x, filled at 1168x all-in (fill px $0.0008 on 5555.55 contracts). If legs are fair at their asks, that ticket is about -82% EV before any model edge.

## Cumulative post-rule (n=177, 47 waves)
By posted multiple: <25x 0.959 (n 26), 25-100x 0.731 (32), 100-300x 0.716 (33), 300-1000x 0.581 (40), >=1000x 0.263 (46, 0/42 settled won). Still no bucket at the n >= 147 floor bar, so no floor recommended (confidence: low per bucket). Same-day pattern holds across both placers: fill/fair falls as posted multiple and leg count rise; at 99+ legs the maker cut dominates.

## Actionable
1. Any placer (incl. Grok Bot executors): do not accept a fill/fair below 0.85 without a requote; the GB-141 PROT wave accepted 0.177-0.788.
2. For >=500x targets, prefer fewer, higher-ask legs (Bet Placer W3/W4 hit 0.86-0.95 at 27-41 legs, ~85-100x) over 100+ leg stacks; >=1000x posted is the worst bucket in every cut (median 0.263).
