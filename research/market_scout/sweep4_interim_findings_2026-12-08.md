# Sweep 4 / 4b interim descriptive look: NCAAB coverage and time-to-tip drift (no ROI)

**Written:** Tuesday, December 8, 2026, ~2:00 PM PT. Rules: `prereg_2026-12-01_sweep4_ncaab.md` ("one interim descriptive look after Dec 7 PT: counts, coverage, no confirmation claims") and `prereg_2026-12-01_sweep4b_H4_drift_addendum.md` ("interim descriptive look after Dec 7 PT, counts and drift sizes only, no ROI"). Script: `sweep4_interim_look.py`; output: `sweep4_interim_results.json`. **No settlement, result, or ROI was read or computed.** Inputs read only: `research/ncaab/capture/quotes.jsonl` (771,600 rows through Dec 8 1:20 PM PT) and `data/cbb/games.parquet`. The event map was rebuilt with the capture's own `build_event_map.py` logic, with output redirected to scratch (the capture folder was not written).

## Coverage
- 496 event codes captured; 492 map to one ESPN game, 4 do not (no_schedule_match, 6,570 quote rows, dropped and counted).
- Games in the window that had tipped by the run: **326** (166 future or live, excluded). 15,335 markets; 13,029 have the close snapshot C (tip − 45 to − 2 min), 13,962 have the early snapshot E (tip − 8 to − 4 h), **12,589 have both**.
- Games with both snapshots by family: GAME 290, SPREAD/TOTAL 290, 1H 119, TEAM TOTAL 40. The H7/H8 confirmation look (after Dec 14 PT) will easily clear the ≥ 40-game sample bar on GAME and SPREAD/TOTAL. TEAM TOTAL is borderline.
- C-snapshot markets per game day: Dec 1 3,266 · Dec 2 2,675 · Dec 3 961 · Dec 4 808 · Dec 5 3,358 · Dec 6 1,299 · Dec 7 662. The capture is healthy and still running every 30 min.

## Drift E → C (YES mid, cents; descriptive)
| family | n | mean abs | median abs | share ≥ 3¢ | mean signed | close spread ≤ 2¢ |
|---|---|---|---|---|---|---|
| GAME | 580 | 0.90 | 1.0 | 7.1% | +0.03 | 100% |
| SPREAD/TOTAL | 8,736 | 1.65 | 1.0 | 17.0% | +0.05 | 73% |
| 1H | 2,073 | 3.43 | 1.5 | 28.6% | −0.47 | 56% |
| TEAM TOTAL | 1,200 | 6.04 | 2.5 | 45.3% | +3.11 | 31% |

- Markets that were wide at E (≥ 6¢) move far more: TEAM TOTAL 8.1¢ vs 1.6¢ narrow, 1H 4.6¢ vs 1.1¢, SPREAD/TOTAL 2.9¢ vs 1.4¢. Much of this is likely the mid of a thin book settling down, not information. That is a hunch to check at scoring.
- TEAM TOTAL YES mids rise **+3.1¢ on average** into tip (+4.7¢ for markets wide at E). This is the only family with a clear one-way drift. Whether it pays depends on the outcomes, which are not viewed until the Dec 14 look.
- Drift-follow rule D would trigger on 2,663 sides (≥ 3¢ moves). Its ROI is scored only after Dec 14 PT, as preregistered.

## What this does and does not say
Nothing here is an edge claim. Main moneylines barely move in the last 4–8 hours (under 1¢), so for NCAAB game lines, entering early vs late costs little either way. Team totals and first-half markets are thin early and reprice a lot. If there is an entry-timing effect, it is there. Confirmation scoring: after Dec 14 PT (H7, H8, H4); then a forward test Dec 15–28 before any handoff as a rule.

## Data note
`data/edge_watch/news_watch.db` quote capture is still stalled. `watch.log` shows `quote_changes=0` on every cycle through Dec 8, 1:52 PM PT; the last quote row is Dec 6, 8:58 PM PT. This was reported to Data Guardian on Dec 7. H10b forward scoring (due Dec 16) will be short of data unless capture resumes.
