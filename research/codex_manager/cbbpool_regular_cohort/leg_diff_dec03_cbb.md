# Dec 3 CBB placed-leg diff: cohort all vs regular, cal_use min(ask, p_cal)

Analysis only — already-placed tickets are not cancelled or changed. Independent recompute from `research/cbb/regular_cohort.py` against the 62 CBB legs in `research/live_snipe/dec03_hp/placed_*.json`, joined to `cbbpool_all_cohort.json` (before) and `cbbpool.json` (after, committed in cd58628ca).

## Headline

- 62 placed CBB legs across 7 tickets (Bd, QDa, QNa, QPa, QRa, QVa, QXa). All 62 still join the pool snapshot.
- `p_cal_all < ask`: **22 / 62** (matches Blindspots 22/62).
- `p_cal_regular < ask`: **30 / 62** (Blindspots estimated 32/62 using a gap shortcut; exact re-bucket is 30/62).
- Old `cal_use` was the ask on every leg, so `cal_use/ask` was always 1.0 and CBB jumped the `score()` queue. After the change, **30** legs have `cal_use/ask < 1`.

By kind (mean p_cal all → regular):
- synthetic_alt_spread: n=28, below-ask 10 → 18, mean p_cal 0.859 → 0.812.
- moneyline: n=5, below-ask 0 → 0, mean p_cal 0.784 → 0.758.
- synthetic_alt_total: n=29, below-ask 12 → 12, mean p_cal 0.778 → 0.778.

## Floor impact on the same 62 legs (would-have-failed counts; tickets already placed)

| floor | fail on p_cal_all | fail on p_cal_regular | fail on cal_use=min(ask,p_cal) (live build5, cd58628ca) | extra drops from cal_use floor vs p_cal floor |
|---|---:|---:|---:|---:|
| 0.80 | 35 | 39 | 42 | 3 |
| 0.85 | 45 | 45 | 48 | 3 |

Recommended follow-up: keep the builder floor on `p_cal` (see `build5_floor_on_pcal.patch`). A floor on `cal_use` also drops every CBB leg whose ask is below FLOOR, even when regular-season p_cal is above it. That is stricter than the Blindspots request, which was about `score()` no longer being 1.0 when p_cal < ask.

## Ticket products of (p_cal_regular / ask) on spread + moneyline legs

Blindspots ballpark (gap shortcut): Bd .68, QDa .85, QNa 1.01, QPa 1.14, QRa .93, QVa .68, QXa .51.

| ticket | n CBB | n spread+ML | product p_reg/ask (spread+ML) | product cal_use_new/ask (all CBB) |
|---|---:|---:|---:|---:|
| Bd | 14 | 12 | 0.804 | 0.656 |
| QDa | 2 | 1 | 0.889 | 0.889 |
| QNa | 11 | 5 | 1.279 | 0.953 |
| QPa | 7 | 3 | 1.323 | 1.000 |
| QRa | 6 | 2 | 1.010 | 0.883 |
| QVa | 13 | 4 | 0.818 | 0.620 |
| QXa | 9 | 6 | 0.659 | 0.552 |

Exact re-bucket products are higher than the Blindspots shortcut (less harsh) because high-p NO spreads in the 95–100% bucket only move from ~.973 to ~.957, not down to the 80–85% regular rate of .734.

## Legs that flip from p_cal ≥ ask to p_cal < ask (regular cohort)

8 legs flip below the ask (all were synthetic_alt_spread).

| ticket | side | ask | p_cal_all | p_cal_regular | teams / line |
|---|---|---:|---:|---:|---|
| Bd | no | 0.88 | 0.910 | 0.866 | Grambling@Howard 22.5 |
| Bd | no | 0.88 | 0.910 | 0.866 | South Dakota@North Florida 12.5 |
| Bd | no | 0.88 | 0.910 | 0.866 | Northern Illinois@Green Bay 13.5 |
| Bd | no | 0.90 | 0.910 | 0.866 | UC Riverside@UC Irvine 23.5 |
| Bd | no | 0.91 | 0.910 | 0.866 | UT Rio Grande Valley@Nicholls 12.5 |
| QNa | no | 0.77 | 0.794 | 0.734 | South Dakota@North Florida 7.5 |
| QRa | no | 0.79 | 0.794 | 0.734 | Idaho@Northern Colorado 8.5 |
| QVa | no | 0.83 | 0.846 | 0.792 | UC Santa Barbara@Cal State Bakersfield 1.5 |

Full per-leg table: `leg_diff_dec03_cbb.csv` and `placed_cbb_legs_dec03_fixture.json`.

Bet Placer already dry-ran build5 on leftover NHL+CBB rungs after this change (`research/live_snipe/dec03_hp/cbb_regular_rerun.md`): no new ticket was buildable (posted 15–33x, under 80% of every target). This file does not rerun build5.
