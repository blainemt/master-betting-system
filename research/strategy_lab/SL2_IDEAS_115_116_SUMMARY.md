# SL-2 (Ideas Bot run 35): IDEA-115 / 116, DESCRIPTIVE (2026-12-01, ~10:18–10:35 PT)
No new prereg. No frozen prereg edited. Paper and read-only, no network. Nov 28–29 shown separately and never used.
Candle definitions = Exp 78: t6 = last hourly candle ending ≤ S−6h; t24 ≤ S−24h; open = first post-open candle; last = last ending ≤ start.
d = r(early) − r(last); outcomes cancel, so d is fee-adjusted price drift. r = (y − a − 0.07a(1−a))·100. Game- and (IDEA-115) day-clustered bootstrap, B 2000.

## IDEA-115: paired early-vs-last on the other 5 college series (exp80_idea115_series_paired.py / exp80_idea115_results.json)
Main band = early ask ≥ 0.85 (the Exp 78 discovery band). Confirmation series: NCAAMB GAME/SPREAD, NCAAF GAME/SPREAD/TOTAL.
**NCAAMB TOTAL is the discovery cell, not an independent confirmation.** Multiplicity: 5 series × 3 horizons = 15 tests on the main band.
Win rule (per horizon): CI upper < 0 in 3+ of the 5 confirmation series.

### 0.85+ band, confirmation series (excl. Nov 28–29)

| Series | Horizon | n sides | games | days (window) | d [game CI] | day CI | Both win? |
|---|---|---|---|---|---|---|---|
| NCAAMB GAME | t6 | 2,759 | 1,590 | 162 (2025-11-03..2026-11-27) | +0.01 [−0.04, +0.06] | [−0.05, +0.07] | no |
| NCAAMB SPREAD | t6 | 80 | 70 | 28 (2025-11-08..2026-11-27) | −2.51 [−5.27, −0.57] | [−5.57, −0.60] | **yes** |
| NCAAF GAME | t6 | 507 | 374 | 31 (2026-08-27..2026-11-27) | −0.08 [−0.19, +0.02] | [−0.23, +0.06] | no |
| NCAAF SPREAD | t6 | 191 | 135 | 41 (2026-08-29..2026-11-27) | −0.21 [−0.41, −0.02] | [−0.46, −0.00] | no (day upper rounds to 0) |
| NCAAF TOTAL | t6 | 164 | 111 | 41 (2026-08-29..2026-11-27) | −0.26 [−0.68, +0.04] | [−0.68, +0.06] | no |
| NCAAMB GAME | t24 | 1,417 | 974 | 157 | −0.82 [−1.16, −0.52] | [−1.24, −0.44] | **yes** |
| NCAAMB SPREAD | t24 | 7 | 6 | 4 (TOO SHORT) | −0.53 [−1.52, +0.94] | [−1.31, −0.15] | no |
| NCAAF GAME | t24 | 398 | 298 | 30 | −0.16 [−0.35, +0.03] | [−0.39, +0.04] | no |
| NCAAF SPREAD | t24 | 60 | 51 | 20 (2026-09-05..2026-11-27) | −0.31 [−0.62, −0.02] | [−0.55, −0.15] | **yes** |
| NCAAF TOTAL | t24 | 18 | 17 | 11 (TOO SHORT) | +0.57 [−0.50, +2.00] | [−0.56, +2.70] | no |
| NCAAMB GAME | open | 879 | 526 | 119 | −20.99 [−22.96, −19.08] | [−25.12, −16.93] | **yes** |
| NCAAMB SPREAD | open | 33 | 27 | 14 | −7.42 [−12.25, −3.81] | [−11.19, −4.10] | **yes** |
| NCAAF GAME | open | 80 | 42 | 11 (TOO SHORT) | −36.22 [−39.30, −32.39] | [−39.33, −29.20] | **yes** |
| NCAAF SPREAD | open | 23 | 22 | 17 | −19.28 [−29.02, −9.89] | [−30.35, −10.28] | **yes** |
| NCAAF TOTAL | open | 11 | 10 | 8 (TOO SHORT) | −16.63 [−28.33, −4.34] | [−31.02, −5.29] | **yes** |

Win tally (0.85+ only, discovery series excluded):
- t6: 1 of 5 (both clusterings); 2 of 5 game-only. **Rule not met.**
- t24: 2 of 5 both; 3 of 5 day-only, but one of those three is n = 7, TOO SHORT. **Rule not met under the conservative (both) reading.**
- open: 5 of 5. **Rule met**, but this is a different effect: opening 0.85+ asks are far from the close (NCAAMB GAME: mean ask 0.941 at open vs 0.729 at last, hit 0.724). That is opening-price discovery / stale first prints, not the 6-hour timing edge Exp 78 found.

Discovery cell, for comparison only (same pairs as Exp 78, seed 115): NCAAMB TOTAL t6 0.85+ n 57, 43 games, 17 days, d −1.43 [−3.70, −0.14] game / [−4.25, −0.07] day. Still negative; not a new test.

Signal vs beats-the-price (examples, 0.85+ t6): NCAAMB SPREAD hit 0.850 vs early ask 0.911 and last 0.885, r(t6) −6.65 vs r(last) −4.14. NCAAMB GAME is flat (hit 0.929 vs ask 0.929 at both horizons).

Other bands, t6 (brief): mid-price 0.50–0.85 often has a small negative d that clears 0 (NCAAMB GAME −0.27 [−0.34, −0.19]; NCAAF SPREAD −0.09; NCAAF TOTAL −0.10; NCAAMB SPREAD −0.20). NCAAF GAME is ~0 in every t6 band. These are ~0.1–0.3 pt effects, not the −1.43 discovery cell.

**Verdict:** the 0.85+ t6 finding does not generalize. Only NCAAMB SPREAD reproduces it among the five series. The open-vs-last 0.85+ rule formally wins 5 of 5, but the size (−7 to −36 pts) is stale opening quotes, not a reason to delay a t6-priced 0.85+ bet. Confidence moderate on “t6 0.85+ does not carry over”; high that open 0.85+ quotes mean-revert toward last.

## IDEA-116: in-play vs pregame game-line legs (exp81_idea116_inplay.py / exp81_idea116_results.json)
Primary = Exp 77's 39 in-play 5–50x game-line legs. CLV is not used in-play. Win = game-clustered CI on (r_in-play − r_pregame) has upper < 0.

- **In-play, 5–50x game lines:** n 39, 37 games, 9 tickets, 9 days (2026-03-31..2026-11-02), **TOO SHORT**.
  Hit 0.667 vs ask 0.687 (signal −2.05 pp). **r −3.41 [−17.41, +9.99], CI width 27.4 pts.**
- **Pregame, same band:** n 322, 207 games, 30 days (2025-11-26..2026-11-15). Hit 0.724 vs ask 0.754 (signal −3.05 pp). r −4.26 [−10.92, +2.48], width 13.4.
- **Gap (in-play minus pregame): +0.85 [−14.11, +16.74], width 30.9 pts. Win rule not met.** In-play is slightly better, but the interval is consistent with a large loss or a large gain.
- Pooled bands (45 in-play legs, 10 days, TOO SHORT): r −5.81 [−18.07, +6.70] vs pregame −3.92; gap −1.90 [−16.06, +12.62], width 28.7. Still no win.
- Player-prop control, 5–50x (45 in-play legs, 3 days): r +0.44 vs pregame −0.87; gap +1.31 [−11.07, +13.07].
- Nov 28–29 (shown only): 1 in-play game-line leg, hit.

Tickets with a started leg at placed_at (Exp 77 scored set only: settled <5x and 5–50x, the tickets with a kickoff join; 50–300x / 300x+ were not scored):
- 82 tickets scored; 13 excluding barred had at least one started leg (1 more on a barred night).
- 3 of those 13 are field-labeled deliberate live (in_game=True, ticket_name contains 'live', or an in-game/live-experiment note). 10 are not labeled live.
- Of the 39 in-play 5–50x game-line legs, **none** come from a labeled-live ticket. They sit on 9 unlabeled tickets, mostly historical spring KXMVESPORTSMULTIGAMEEXTENDED parlays. The only labeled-live ticket with started game-line legs is the <5x C5 ticket (6 legs, 2026-10-29).
- Whole book, fields only (kickoff not known outside Exp 77): 10 labeled-live tickets, including the Nov 29 `live40plus` and `live500x` tickets (barred night) and five 2026-10-21 live-snipe notes.

**Verdict:** no evidence that in-play game-line legs are worse than pregame ones, and no power to say they are the same. CI width ~31 pts on the gap. Confidence low. Report only; no builder change.
