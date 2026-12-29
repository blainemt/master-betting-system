# Pre-Flight audit, Dec 12 2026 slate (Results & Grading, written Dec 15 ~9:30 PM PT)

Tickets graded: 6 (D12_50, D12_100, D12_250, D12_500, D12_750, D12_1000), all settled NO, all graded_complete.

Sources: research/preflight/2026-12-12_D12_*_STAGED.md (all generated 1:06-1:07 PM PT), research/preflight/staged_D12_*.json, research/preflight/REJECT_LOG.jsonl (77 Dec 12 lines, all verdict CAUTION, none swapped), research/live_snipe/dec12_gb/PLACED_2026-12-12.md and placed_D12_*.json, leg_grades rows in data/real_kalshi_combos.jsonl.

What was actually checked:
- D12_50 was checked on the build it was placed from (staged 1:06 PM, placed 1:12 PM). 48 of its 51 placed legs are in the log; the 3 college legs are not.
- D12_100, D12_250, D12_500, D12_750 and D12_1000 were re-staged at 1:44 PM and placed 1:45-1:54 PM, and PLACED_2026-12-12.md says those placed builds were not re-run through Pre-Flight. Their 1:07 PM logs cover only part of the placed legs.
- No DROP or SWAP verdict appears in any Dec 12 log, and no REJECT_LOG line is a reject or swap.

## Counts (ticket-leg slots, 294 placed slots)
| verdict in the 1:07 PM log | hit | miss | void |
|---|---|---|---|
| PASS | 80 | 15 | 0 |
| CAUTION | 27 | 7 | 0 |
| not in that ticket's log | 146 | 17 | 2 |

- **False rejects** (rejected or swapped out, then hit): **0**. Nothing was rejected or swapped.
- **False passes** (passed Pre-Flight, then missed): **22 slots** (15 PASS, 7 CAUTION). CAUTION is a flag, not a block, and those legs were placed.
- Placed legs with no Pre-Flight verdict in their ticket's log: 165 slots, of which 17 missed.
- **UNVERIFIED checks**: 0. No PASS* verdict in the Dec 12 logs.
- **Tickets that skipped Pre-Flight on the placed build**: 5 of 6 (D12_100, D12_250, D12_500, D12_750, D12_1000). This is a build-process issue.

## Distinct legs (217 distinct legs: 184 hit, 31 miss, 2 void)
- Checked by Pre-Flight on at least one ticket: 119 distinct legs, 98 hit, **21 missed** (false passes).
- Never in a Pre-Flight log: 98 distinct legs, 86 hit, 10 miss, 2 void.

Distinct legs that passed (PASS or CAUTION) and missed:
- PASS: Ayo Dosunmu 8+ ast NO, Yaxel Lendeborg 8+ ast NO, Brandon Miller 8+ reb NO, Kingston Flemings 8+ ast NO, Jonathan Kuminga 25+ pts NO, Deni Avdija 10+ ast NO, Naz Reid 12+ reb NO, DeMar DeRozan 4+ ast NO, Cameron Johnson 4+ ast NO, Bam Adebayo 12+ reb NO, Cedric Coward 25+ pts NO, Sidy Cissoko 6+ reb NO, Cedric Coward 6+ ast NO, Onyeka Okongwu 20+ pts NO.
- CAUTION: Josh Hart 2+ ast YES, Karl-Anthony Towns 2+ ast YES, Josh Hart 5+ pts YES, Tyrese Maxey 2+ reb YES, Keyonte George 1+ threes YES, Grayson Allen 2+ ast YES, AJ Dybantsa 2+ ast YES.
